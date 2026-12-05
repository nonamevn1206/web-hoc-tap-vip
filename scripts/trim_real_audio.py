#!/usr/bin/env python3
"""Intelligent Acoustic Onset/Decay Audio Trimmer & Loudness Normalizer.

Uses `ffmpeg-static` (`frontend_next/node_modules/ffmpeg-static/ffmpeg.exe`) to:
  1. Preserve raw backups in `real-media/originals/` (both frontend_next & web_portal).
  2. Decode every audio clip to 16 kHz mono PCM WAV.
  3. Analyze 50 ms RMS energy envelope to locate natural vocalization onset & decay
     (-24 dB relative threshold + 150 ms lead-in + 250 ms decay margin, bounded 1.5s-10s).
  4. Apply 30 ms fade-in, 80 ms fade-out, and EBU R128 loudnorm (`I=-16:TP=-1.5`).
  5. Verify zero digital clipping on decoded output (re-applying soft limiter if needed).
  6. Export `.ogg` / `.mp3` mirrored to both:
       - `frontend_next/public/assets/real-media/<category>/`
       - `web_portal/assets/real-media/<category>/`
  7. Update `backend/real_media_catalog.json`, `docs/MEDIA_PROVENANCE_MANIFEST.json`,
     `docs/ENVIRONMENTAL_SOUND_MANIFEST.json`, `docs/ANIMAL_MEDIA_COVERAGE.csv`, and
     log exact measurements in `docs/ANIMAL_AUDIO_TRIMMING_REPORT.csv` with
     `audibly_reviewed=false`.
"""
from __future__ import annotations

import array
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from typing import Any
import wave

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_MEDIA_DIR = PROJECT_ROOT / "frontend_next" / "public" / "assets" / "real-media"
WEB_PORTAL_MEDIA_DIR = PROJECT_ROOT / "web_portal" / "assets" / "real-media"
ORIGINALS_DIR = FRONTEND_MEDIA_DIR / "originals"
WEB_ORIGINALS_DIR = WEB_PORTAL_MEDIA_DIR / "originals"

CATALOG_PATH = PROJECT_ROOT / "backend" / "real_media_catalog.json"
MANIFEST_PATH = PROJECT_ROOT / "docs" / "MEDIA_PROVENANCE_MANIFEST.json"
ENV_MANIFEST_PATH = PROJECT_ROOT / "docs" / "ENVIRONMENTAL_SOUND_MANIFEST.json"
ANIMAL_COVERAGE_CSV = PROJECT_ROOT / "docs" / "ANIMAL_MEDIA_COVERAGE.csv"
TRIM_REPORT_CSV = PROJECT_ROOT / "docs" / "ANIMAL_AUDIO_TRIMMING_REPORT.csv"

FFMPEG_STATIC = PROJECT_ROOT / "frontend_next" / "node_modules" / "ffmpeg-static" / "ffmpeg.exe"
SAMPLE_RATE = 16000
WINDOW_MS = 50
WINDOW_SAMPLES = int(SAMPLE_RATE * WINDOW_MS / 1000)  # 800 samples
MIN_CLIP_SEC = 1.5
MAX_CLIP_SEC = 10.0
REL_THRESHOLD_DB = 24.0
LEAD_IN_SEC = 0.150
DECAY_MARGIN_SEC = 0.250
MAX_WORKERS = 4


def get_ffmpeg_bin() -> Path:
    if FFMPEG_STATIC.is_file():
        return FFMPEG_STATIC
    found = shutil.which("ffmpeg")
    if found:
        return Path(found)
    raise FileNotFoundError(f"ffmpeg-static binary not found at {FFMPEG_STATIC}")


def decode_pcm16(ffmpeg_bin: Path, src_path: Path, dst_wav: Path) -> None:
    cmd = [
        str(ffmpeg_bin),
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(src_path),
        "-ac",
        "1",
        "-ar",
        str(SAMPLE_RATE),
        "-c:a",
        "pcm_s16le",
        str(dst_wav),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not dst_wav.is_file():
        raise RuntimeError(f"ffmpeg decode failed for {src_path.name}: {res.stderr.strip()}")


def read_wav_samples(wav_path: Path) -> tuple[array.array, float]:
    with wave.open(str(wav_path), "rb") as wf:
        n_frames = wf.getnframes()
        rate = wf.getframerate()
        raw = wf.readframes(n_frames)
    samples = array.array("h")
    samples.frombytes(raw)
    duration = len(samples) / float(rate or SAMPLE_RATE)
    return samples, duration


def analyze_rms_envelope(samples: array.array, duration: float) -> tuple[float, float, float]:
    """Return (trim_start_sec, trim_end_sec, peak_rms_db) from 50ms RMS envelope."""
    n = len(samples)
    if n == 0 or duration <= 0.0:
        return 0.0, 0.0, -96.0

    win_dbs: list[float] = []
    win_energies: list[float] = []
    for start in range(0, n, WINDOW_SAMPLES):
        chunk = samples[start : start + WINDOW_SAMPLES]
        if not chunk:
            continue
        sq = sum(s * s for s in chunk)
        mean_sq = sq / float(len(chunk))
        rms = math.sqrt(mean_sq)
        db = 20.0 * math.log10(rms / 32768.0) if rms > 0.0 else -96.0
        win_dbs.append(db)
        win_energies.append(sq)

    if not win_dbs:
        return 0.0, min(duration, MAX_CLIP_SEC), -96.0

    peak_rms_db = max(win_dbs)
    peak_idx = win_dbs.index(peak_rms_db)
    thresh_db = peak_rms_db - REL_THRESHOLD_DB

    active = [i for i, db in enumerate(win_dbs) if db >= thresh_db]
    if not active:
        active = [peak_idx]

    # Group active windows separated by <= 1.0s (20 windows) into clusters
    clusters: list[list[int]] = [[active[0]]]
    for idx in active[1:]:
        if idx - clusters[-1][-1] <= 20:
            clusters[-1].append(idx)
        else:
            clusters.append([idx])

    # Choose the cluster with the highest total energy (natural vocalization focus)
    best_cluster = max(clusters, key=lambda c: sum(win_energies[i] for i in c))
    onset_sec = best_cluster[0] * (WINDOW_MS / 1000.0)
    decay_sec = min(duration, (best_cluster[-1] + 1) * (WINDOW_MS / 1000.0))

    start_sec = max(0.0, onset_sec - LEAD_IN_SEC)
    end_sec = min(duration, decay_sec + DECAY_MARGIN_SEC)

    span = end_sec - start_sec
    if span > MAX_CLIP_SEC:
        # Anchor 10s window around the peak energy inside best_cluster
        cluster_peak_idx = max(best_cluster, key=lambda i: win_energies[i])
        peak_time = (cluster_peak_idx + 0.5) * (WINDOW_MS / 1000.0)
        start_sec = max(0.0, min(peak_time - (MAX_CLIP_SEC * 0.4), duration - MAX_CLIP_SEC))
        end_sec = min(duration, start_sec + MAX_CLIP_SEC)
    elif span < MIN_CLIP_SEC and duration > MIN_CLIP_SEC:
        deficit = MIN_CLIP_SEC - span
        expand_left = min(start_sec, deficit * 0.4)
        start_sec -= expand_left
        end_sec = min(duration, end_sec + (deficit - expand_left))
        if end_sec - start_sec < MIN_CLIP_SEC:
            start_sec = max(0.0, end_sec - MIN_CLIP_SEC)
    elif duration <= MIN_CLIP_SEC:
        start_sec = 0.0
        end_sec = duration

    return round(start_sec, 3), round(end_sec, 3), round(peak_rms_db, 2)


def measure_wav_stats(wav_path: Path) -> tuple[float, float, bool]:
    samples, _ = read_wav_samples(wav_path)
    if not samples:
        return -96.0, -96.0, False
    max_abs = max(abs(s) for s in samples)
    mean_sq = sum(s * s for s in samples) / float(len(samples))
    rms = math.sqrt(mean_sq)
    rms_db = 20.0 * math.log10(rms / 32768.0) if rms > 0.0 else -96.0
    peak_db = 20.0 * math.log10(max_abs / 32768.0) if max_abs > 0 else -96.0
    clipped = max_abs >= 32767
    return round(rms_db, 2), round(peak_db, 2), clipped


def _find_original(category: str, content_id: str) -> Path | None:
    for ext in ("wav", "flac", "ogg", "oga", "mp3"):
        p = ORIGINALS_DIR / category / f"{content_id}.{ext}"
        if p.is_file() and p.stat().st_size > 0:
            return p
    return None


def _find_current(category: str, content_id: str) -> Path | None:
    for ext in ("ogg", "oga", "mp3", "wav", "flac"):
        p = FRONTEND_MEDIA_DIR / category / f"{content_id}.{ext}"
        if p.is_file() and p.stat().st_size > 0:
            return p
    return None


def process_audio_item(ffmpeg_bin: Path, item: dict[str, Any]) -> dict[str, Any]:
    cid = item["content_id"]
    cat = item["category"]
    subcat = item.get("subcategory", "")
    en = item.get("english", "")

    orig_path = _find_original(cat, cid)
    if orig_path is None:
        curr = _find_current(cat, cid)
        if curr is None:
            raise FileNotFoundError(f"Missing audio file for {cid}")
        orig_path = ORIGINALS_DIR / cat / curr.name
        orig_path.parent.mkdir(parents=True, exist_ok=True)
        orig_path.write_bytes(curr.read_bytes())

    # Mirror original backup into web_portal/assets/real-media/originals/
    web_orig = WEB_ORIGINALS_DIR / cat / orig_path.name
    if not web_orig.is_file():
        web_orig.parent.mkdir(parents=True, exist_ok=True)
        web_orig.write_bytes(orig_path.read_bytes())

    out_ext = "mp3" if orig_path.suffix.lower() == ".mp3" else "ogg"
    out_filename = f"{cid}.{out_ext}"

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        orig_wav = tmp / "orig.wav"
        decode_pcm16(ffmpeg_bin, orig_path, orig_wav)
        samples, orig_dur = read_wav_samples(orig_wav)
        trim_start, trim_end, peak_rms_db = analyze_rms_envelope(samples, orig_dur)
        trimmed_dur = max(0.2, trim_end - trim_start)
        fade_out_st = max(0.0, trimmed_dur - 0.080)

        out_tmp = tmp / out_filename
        for limiter_level in (None, 0.83, 0.72):
            af_parts = [
                f"atrim=start={trim_start:.3f}:end={trim_end:.3f}",
                "asetpts=PTS-STARTPTS",
                "afade=t=in:st=0:d=0.030",
                f"afade=t=out:st={fade_out_st:.3f}:d=0.080",
                "loudnorm=I=-16:TP=-1.5:LRA=11",
            ]
            if limiter_level is not None:
                af_parts.append(f"alimiter=limit={limiter_level}:attack=5:release=50")
                af_parts.append(f"volume={limiter_level + 0.08:.2f}")
            af = ",".join(af_parts)

            codec_args = (
                ["-c:a", "libmp3lame", "-q:a", "3"]
                if out_ext == "mp3"
                else ["-c:a", "libvorbis", "-q:a", "5"]
            )
            cmd = [
                str(ffmpeg_bin),
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(orig_path),
                "-vn",
                "-af",
                af,
                *codec_args,
                str(out_tmp),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if res.returncode != 0 or not out_tmp.is_file():
                raise RuntimeError(f"ffmpeg trim failed for {cid}: {res.stderr.strip()}")

            verify_wav = tmp / "verify.wav"
            decode_pcm16(ffmpeg_bin, out_tmp, verify_wav)
            out_rms_db, out_peak_db, clipped = measure_wav_stats(verify_wav)
            if not clipped:
                break

        payload = out_tmp.read_bytes()

    # Clean up old extension files (e.g. raw .wav/.flac/.oga replaced by .ogg)
    for base in (FRONTEND_MEDIA_DIR, WEB_PORTAL_MEDIA_DIR):
        cat_dir = base / cat
        cat_dir.mkdir(parents=True, exist_ok=True)
        for old_ext in ("wav", "flac", "oga", "ogg", "mp3"):
            old_p = cat_dir / f"{cid}.{old_ext}"
            if old_p.is_file() and old_p.name != out_filename:
                old_p.unlink()
        (cat_dir / out_filename).write_bytes(payload)

    sha256_hex = hashlib.sha256(payload).hexdigest()
    new_audio_url = f"/assets/real-media/{cat}/{out_filename}"
    orig_rel_url = f"/assets/real-media/originals/{cat}/{orig_path.name}"

    return {
        "content_id": cid,
        "audio_url": new_audio_url,
        "original_audio_url": orig_rel_url,
        "audio_bytes": len(payload),
        "audio_sha256": sha256_hex,
        "audio_format": out_ext,
        "audio_duration_sec": round(trimmed_dur, 3),
        "report": {
            "content_id": cid,
            "category": cat,
            "subcategory": subcat,
            "english": en,
            "original_file": orig_rel_url,
            "trimmed_file": new_audio_url,
            "original_duration_sec": round(orig_dur, 3),
            "trim_start_sec": trim_start,
            "trim_end_sec": trim_end,
            "trimmed_duration_sec": round(trimmed_dur, 3),
            "peak_rms_db": peak_rms_db,
            "output_rms_db": out_rms_db,
            "output_peak_db": out_peak_db,
            "clipped": str(clipped).lower(),
            "audibly_reviewed": "false",
            "status": "trimmed_loudnorm_verified",
        },
    }


def main() -> int:
    t0 = time.perf_counter()
    ffmpeg_bin = get_ffmpeg_bin()
    print(f"Using ffmpeg binary: {ffmpeg_bin}")

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = catalog.get("items") or []
    audio_items = [it for it in items if it.get("has_audio") and it.get("audio_url")]
    print(f"Trimming & normalizing {len(audio_items)} audio clips...")

    updates_by_id: dict[str, dict[str, Any]] = {}
    reports: list[dict[str, Any]] = []
    errors: list[str] = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futs = {pool.submit(process_audio_item, ffmpeg_bin, it): it for it in audio_items}
        done = 0
        for fut in as_completed(futs):
            it = futs[fut]
            done += 1
            try:
                res = fut.result()
                updates_by_id[it["content_id"]] = res
                reports.append(res["report"])
                if done % 25 == 0 or done == len(audio_items):
                    print(f"  [{done}/{len(audio_items)}] trimmed {it['content_id']} "
                          f"({res['report']['original_duration_sec']}s -> {res['report']['trimmed_duration_sec']}s, "
                          f"peak={res['report']['output_peak_db']}dB)")
            except Exception as exc:
                errors.append(f"{it['content_id']}: {exc}")
                print(f"  ERR {it['content_id']}: {exc}")

    # Apply updated audio URLs, checksums, formats, byte sizes to catalog & manifests
    for it in items:
        upd = updates_by_id.get(it["content_id"])
        if upd:
            it["audio_url"] = upd["audio_url"]
            it["original_audio_url"] = upd["original_audio_url"]
            it["audio_bytes"] = upd["audio_bytes"]
            it["audio_sha256"] = upd["audio_sha256"]
            it["sha256"] = upd["audio_sha256"]
            it["audio_format"] = upd["audio_format"]
            it["audio_duration_sec"] = upd["audio_duration_sec"]

    serialized = json.dumps(catalog, ensure_ascii=False, indent=2)
    CATALOG_PATH.write_text(serialized, encoding="utf-8")
    MANIFEST_PATH.write_text(serialized, encoding="utf-8")

    if ENV_MANIFEST_PATH.is_file():
        env_man = json.loads(ENV_MANIFEST_PATH.read_text(encoding="utf-8"))
        env_man["items"] = [it for it in items if it.get("category") == "environment"]
        ENV_MANIFEST_PATH.write_text(json.dumps(env_man, ensure_ascii=False, indent=2), encoding="utf-8")

    # Sync audio_url in ANIMAL_MEDIA_COVERAGE.csv
    if ANIMAL_COVERAGE_CSV.is_file():
        with ANIMAL_COVERAGE_CSV.open("r", encoding="utf-8") as f:
            reader = list(csv.DictReader(f))
            fieldnames = reader[0].keys() if reader else []
        if reader and fieldnames:
            for row in reader:
                upd = updates_by_id.get(row["content_id"])
                if upd:
                    row["audio_url"] = upd["audio_url"]
            with ANIMAL_COVERAGE_CSV.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(fieldnames))
                writer.writeheader()
                writer.writerows(reader)

    # Sort reports in catalog order
    order_idx = {it["content_id"]: idx for idx, it in enumerate(items)}
    reports.sort(key=lambda r: order_idx.get(r["content_id"], 9999))

    with TRIM_REPORT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "content_id", "category", "subcategory", "english", "original_file", "trimmed_file",
                "original_duration_sec", "trim_start_sec", "trim_end_sec", "trimmed_duration_sec",
                "peak_rms_db", "output_rms_db", "output_peak_db", "clipped", "audibly_reviewed", "status",
            ],
        )
        writer.writeheader()
        writer.writerows(reports)

    clipped_cnt = sum(1 for r in reports if r["clipped"] == "true")
    elapsed = time.perf_counter() - t0
    print(f"\nTrimming finished in {elapsed:.1f}s! Processed={len(reports)}, clipped={clipped_cnt}, errors={len(errors)}")
    if errors:
        print("Errors:", errors[:10])
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
