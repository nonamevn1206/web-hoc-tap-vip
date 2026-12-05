"""Private audio intake. Filesystem destinations are generated locally from hashes."""
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "incoming_resources"
STAGE = ROOT / ".cache/private-audio-v2"
MAX_BYTES = 160 * 1024**2


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe_member(name):
    return (name and not re.search(r'[\\:*?\[\]\x00-\x1f]', name)
            and not name.startswith(("/", "-")) and ".." not in PurePosixPath(name).parts)


@contextmanager
def audio_stream(archive, name, bundle):
    if not safe_member(name):
        raise ValueError("unsafe member name")
    if bundle:
        entry = bundle.getinfo(name)
        if entry.flag_bits & 1 or entry.file_size > MAX_BYTES or stat.S_ISLNK(entry.external_attr >> 16):
            raise ValueError("oversize, linked or encrypted member")
        with bundle.open(entry) as stream:
            yield stream
    else:
        # stdout only. The archive never supplies a filesystem destination.
        with subprocess.Popen(["tar", "-xOf", str(archive), "--", name], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as proc:
            try:
                yield proc.stdout
            finally:
                proc.stdout.close()
                if proc.wait() != 0:
                    raise ValueError("RAR member extraction failed")


def transfer(stream, dest):
    h, size, crc = hashlib.sha256(), 0, 0
    while block := stream.read(1024**2):
        size += len(block)
        if size > MAX_BYTES:
            raise ValueError("oversize member")
        dest.write(block)
        h.update(block)
        crc = zlib.crc32(block, crc)
    return h.hexdigest(), size, f"{crc:08x}"


def decode(ffmpeg, path):
    # Hash all decoded mono PCM at a fixed rate. This detects identical decoded
    # signals and ignores tag differences. Lossy re-encodes can still differ.
    args = [ffmpeg, "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe",
            "-f", "mp3", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"]
    h, size = hashlib.sha256(), 0
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        while block := proc.stdout.read(1024**2):
            size += len(block)
            h.update(block)
        if proc.wait() or not size:
            raise ValueError("MP3 decode failed")
    return h.hexdigest(), size / 16000


def main():
    manifest = json.loads((SOURCE / "Zopalish_Audio_Import_Manifest.json").read_text(encoding="utf-8-sig"))
    records = manifest["audio_records"]
    by_path = {(r["source_file"], r["archive_member"]): r for r in records if r.get("archive_member")}
    by_hash = {r["sha256"]: r for r in records if r.get("sha256") and not r.get("archive_member")}
    declared = {r["filename"]: r["sha256"] for r in manifest["source_files"]}
    ffmpeg = shutil.which("ffmpeg") or next(iter((ROOT / ".cache/v2-audio-tools").glob("imageio_ffmpeg/binaries/ffmpeg*.exe")), None)
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required for decode verification")
    assets = STAGE / "objects"
    assets.mkdir(parents=True, exist_ok=True)
    report = dict(publish_allowed=False, verified_exam_associations=0, archives=[], tracks=[], rejected=[])
    with closing(sqlite3.connect(STAGE / "intake.sqlite")) as db:
        db.execute("CREATE TABLE IF NOT EXISTS verified (archive TEXT, member TEXT, sha TEXT, pcm TEXT, seconds REAL, crc TEXT, PRIMARY KEY(archive, member))")
        archives = sorted(p for p in SOURCE.iterdir() if p.suffix.lower() in {".rar",".zip"})
        for archive in archives:
            ah = digest(archive)
            report["archives"].append(dict(name=archive.name, sha256=ah, manifest_hash=declared.get(archive.name)))
            if declared.get(archive.name, ah) != ah:
                report["rejected"].append([archive.name, "", "archive hash mismatch"])
                continue
            bundle = zipfile.ZipFile(archive) if archive.suffix.lower() == ".zip" else None
            try:
                names = bundle.namelist() if bundle else subprocess.check_output(["tar","-tf",str(archive)],text=True).splitlines()
                for name in sorted(n for n in names if n.lower().endswith(".mp3")):
                    temp = None
                    try:
                        if names.count(name) != 1 or not safe_member(name):
                            raise ValueError("ambiguous or unsafe member")
                        row = db.execute("SELECT sha,pcm,seconds,crc FROM verified WHERE archive=? AND member=?", (ah,name)).fetchone()
                        if row and (assets / (row[0]+".mp3")).is_file() and digest(assets / (row[0]+".mp3")) == row[0]:
                            sha, pcm, seconds, crc = row
                            size = (assets / (sha+".mp3")).stat().st_size
                        else:
                            with tempfile.NamedTemporaryFile(dir=STAGE,delete=False) as dest:
                                temp = Path(dest.name)
                                with audio_stream(archive,name,bundle) as stream:
                                    sha,size,crc = transfer(stream,dest)
                            pcm,seconds = decode(ffmpeg,temp)
                        record = by_path.get((archive.name,name)) or by_hash.get(sha) or {}
                        if (record.get("sha256",sha) != sha or record.get("bytes",size) != size
                                or record.get("archive_crc32",crc).lower() != crc):
                            raise ValueError("manifest content mismatch")
                        obj = assets / (sha+".mp3")
                        if temp:
                            os.replace(temp,obj)
                            db.execute("INSERT OR REPLACE INTO verified VALUES (?,?,?,?,?,?)",(ah,name,sha,pcm,seconds,crc))
                            db.commit()
                        report["tracks"].append(dict(archive=archive.name,member=name,sha256=sha,pcm_sha256=pcm,
                            bytes=size,seconds=seconds,manifest_metadata=record,license="unverified",visibility="private_staging"))
                    except (ValueError,OSError,RuntimeError,zipfile.BadZipFile) as exc:
                        report["rejected"].append([archive.name,name,str(exc)])
                    finally:
                        if temp: temp.unlink(missing_ok=True)
            finally:
                if bundle: bundle.close()
    tracks = report["tracks"]
    matched = {t["manifest_metadata"].get("id") for t in tracks}
    report["missing_manifest_ids"] = sorted(r["id"] for r in records if r["id"] not in matched)
    report["counts"] = dict(decoded=len(tracks),unique_bytes=len({t["sha256"] for t in tracks}),
                            unique_pcm=len({t["pcm_sha256"] for t in tracks}),unlisted=sum(not t["manifest_metadata"] for t in tracks),
                            rejected=len(report["rejected"]),missing=len(report["missing_manifest_ids"]))
    tmp = STAGE / "report.tmp"
    tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    os.replace(tmp,STAGE / "report.json")
    print(json.dumps(report["counts"]))


if __name__ == "__main__":
    main()
