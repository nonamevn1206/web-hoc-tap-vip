"""Universal Resource Registry & Metadata-First Discovery Pipeline (Master V4 Sections 6, 7, 8).

Maintains E:/Zopalish_ULTRA/data/resource_registry.sqlite with strict copyright & privacy gates:
- Registers all 9 owner-supplied Google Drive sources.
- Performs public HTTP metadata-only discovery (never bypasses auth/CAPTCHAs or downloads restricted files).
- Imports existing private audio staging metadata (.cache/private-audio-v2/report.json).
- Exports data/RESOURCE_MANIFEST.md and data/resource_manifest.json.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
import sqlite3
import sys

import requests

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_DB = ROOT / "data" / "resource_registry.sqlite"
MANIFEST_JSON = ROOT / "data" / "resource_manifest.json"
MANIFEST_MD = ROOT / "data" / "RESOURCE_MANIFEST.md"
PRIVATE_AUDIO_REPORT = ROOT / ".cache" / "private-audio-v2" / "report.json"

GDRIVE_SOURCES = [
    {
        "source_id": "SRC-01",
        "drive_id": "1bIabHAM3M_IeU656GCx8PILbd3UEvq5s",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/1bIabHAM3M_IeU656GCx8PILbd3UEvq5s",
        "title": "Great Writing Foundation to Level 5",
        "creator": "National Geographic Learning / Folse et al. (reference catalog)",
        "publisher": "National Geographic Learning",
        "attribution": "Owner-supplied Google Drive reference",
        "curriculum": "Writing Academy",
        "exam_family": "GENERAL",
        "skill": "writing",
        "cefr": "A1-C1",
        "topic": "Academic Writing & Paragraph/Essay Development",
    },
    {
        "source_id": "SRC-02",
        "drive_id": "0B2Q8XuO2ebzxMEYzb0RYV1NBZVU",
        "resourcekey": "0-BWzZkxRhza1OYEyUK_tXEg",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/0B2Q8XuO2ebzxMEYzb0RYV1NBZVU?resourcekey=0-BWzZkxRhza1OYEyUK_tXEg",
        "title": "General English Educational Library",
        "creator": "Various publishers (reference catalog)",
        "publisher": "Various",
        "attribution": "Owner-supplied Google Drive reference",
        "curriculum": "General English / Multi-exam",
        "exam_family": "IELTS,KET,PET,GENERAL",
        "skill": "mixed",
        "cefr": "Pre-A1-C2",
        "topic": "IELTS, KET, PET, Reading, Listening, Podcasts, Audiobooks, Business, Math/Science",
    },
    {
        "source_id": "SRC-03",
        "drive_id": "1SDsOtPq9CuV84TMddqeqOtJAPI90bigO",
        "kind": "file",
        "source_url": "https://drive.google.com/file/d/1SDsOtPq9CuV84TMddqeqOtJAPI90bigO/view",
        "title": "1000 CÂU VIẾT LẠI CÂU CHUYÊN ANH B1+/B2.pdf",
        "creator": "Unverified compilation",
        "publisher": "Unverified",
        "attribution": "Owner-supplied Google Drive reference",
        "curriculum": "Sentence Transformation",
        "exam_family": "GENERAL",
        "skill": "grammar_writing",
        "cefr": "B1+-B2",
        "topic": "Sentence Transformation",
    },
    {
        "source_id": "SRC-04",
        "drive_id": "10BRQKqoQM0wotBSaMBQBlHunqPPHB_1d",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/10BRQKqoQM0wotBSaMBQBlHunqPPHB_1d",
        "title": "Grade 2 Semester 1 (Primary English)",
        "creator": "Teacher Trần Đức Lâm",
        "publisher": "Teacher-curated collection",
        "attribution": "Teacher Trần Đức Lâm (owner-supplied attribution)",
        "curriculum": "K12 Vietnam Primary",
        "grade": "2",
        "semester": "1",
        "exam_family": "K12",
        "skill": "mixed",
        "cefr": "Pre-A1",
        "topic": "Grade 2 Semester 1 Revision, Tests, Speaking, Listening",
    },
    {
        "source_id": "SRC-05",
        "drive_id": "14bjYyJoiqpH_0QmoL4PwXpfynSnu1DKq",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/14bjYyJoiqpH_0QmoL4PwXpfynSnu1DKq",
        "title": "Grade 3 Semester 1 (Primary English)",
        "creator": "Teacher Trần Đức Lâm",
        "publisher": "Teacher-curated collection",
        "attribution": "Teacher Trần Đức Lâm (owner-supplied attribution)",
        "curriculum": "K12 Vietnam Primary",
        "grade": "3",
        "semester": "1",
        "exam_family": "K12",
        "skill": "mixed",
        "cefr": "Pre-A1-A1",
        "topic": "Grade 3 Semester 1 Revision, Tests, Speaking, Listening",
    },
    {
        "source_id": "SRC-06",
        "drive_id": "1na-gJeiONGL-AysQX0DRTyhlCzVONdQ2",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/1na-gJeiONGL-AysQX0DRTyhlCzVONdQ2",
        "title": "Grade 4 Semester 1 (Primary English)",
        "creator": "Teacher Trần Đức Lâm",
        "publisher": "Teacher-curated collection",
        "attribution": "Teacher Trần Đức Lâm (owner-supplied attribution)",
        "curriculum": "K12 Vietnam Primary",
        "grade": "4",
        "semester": "1",
        "exam_family": "K12",
        "skill": "mixed",
        "cefr": "A1",
        "topic": "Grade 4 Semester 1 Revision, Tests, Speaking, Listening",
    },
    {
        "source_id": "SRC-07",
        "drive_id": "1h_uQvnnGk44q078APqGTM1QNupMFq8rB",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/1h_uQvnnGk44q078APqGTM1QNupMFq8rB",
        "title": "Grade 5 Semester 1 (Primary English)",
        "creator": "Teacher Trần Đức Lâm",
        "publisher": "Teacher-curated collection",
        "attribution": "Teacher Trần Đức Lâm (owner-supplied attribution)",
        "curriculum": "K12 Vietnam Primary",
        "grade": "5",
        "semester": "1",
        "exam_family": "K12",
        "skill": "mixed",
        "cefr": "A1-A2",
        "topic": "Grade 5 Semester 1 Revision, Tests, Speaking, Listening",
    },
    {
        "source_id": "SRC-08",
        "drive_id": "18SftF72g50dVEJkgj9OMj9yL39U7IWkk",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/18SftF72g50dVEJkgj9OMj9yL39U7IWkk",
        "title": "DK Knowledge English Collection",
        "creator": "DK / Dorling Kindersley (reference catalog)",
        "publisher": "DK",
        "attribution": "Owner-supplied Google Drive reference",
        "curriculum": "Knowledge English & ESP",
        "exam_family": "GENERAL",
        "skill": "reading_vocab",
        "cefr": "B1-C1",
        "topic": "Technology, Biology, Brain, Food, Psychology, Business, Economics, Art, Philosophy, Politics, Environment",
    },
    {
        "source_id": "SRC-09",
        "drive_id": "1M5jjzSA9pzF8RH5WGJk8xZY8xaocWdgD",
        "kind": "folder",
        "source_url": "https://drive.google.com/drive/folders/1M5jjzSA9pzF8RH5WGJk8xZY8xaocWdgD",
        "title": "Cambridge A2 Key / KET Collection",
        "creator": "Cambridge / Collins / Richmond (reference catalog)",
        "publisher": "Cambridge University Press & partners",
        "attribution": "Owner-supplied Google Drive reference",
        "curriculum": "Cambridge English",
        "exam_family": "CAMBRIDGE",
        "exam_variant": "a2-key",
        "skill": "mixed",
        "cefr": "A2",
        "topic": "Complete KET A2, Compact A2, A2 Trainer, Succeed in A2, Simply A2, Exam Booster",
    },
]

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS resource_sources (
    source_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    source_url TEXT NOT NULL,
    title TEXT NOT NULL,
    creator TEXT DEFAULT '',
    publisher TEXT DEFAULT '',
    attribution TEXT DEFAULT '',
    license TEXT DEFAULT 'rights_unverified',
    discovery_status TEXT DEFAULT 'pending',
    http_status INTEGER DEFAULT 0,
    discovered_count INTEGER DEFAULT 0,
    notes TEXT DEFAULT '',
    last_checked_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS resource_items (
    stable_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    source_url TEXT DEFAULT '',
    title TEXT NOT NULL,
    creator TEXT DEFAULT '',
    publisher TEXT DEFAULT '',
    edition TEXT DEFAULT '',
    sha256 TEXT DEFAULT '',
    pcm_sha256 TEXT DEFAULT '',
    file_type TEXT DEFAULT '',
    size_bytes INTEGER DEFAULT 0,
    duration_seconds REAL DEFAULT 0,
    license TEXT DEFAULT 'rights_unverified',
    attribution TEXT DEFAULT '',
    curriculum TEXT DEFAULT '',
    grade TEXT DEFAULT '',
    semester TEXT DEFAULT '',
    unit TEXT DEFAULT '',
    exam_family TEXT DEFAULT '',
    exam_variant TEXT DEFAULT '',
    skill TEXT DEFAULT '',
    part TEXT DEFAULT '',
    cefr TEXT DEFAULT '',
    topic TEXT DEFAULT '',
    difficulty TEXT DEFAULT '',
    has_answer_key INTEGER DEFAULT 0,
    has_transcript INTEGER DEFAULT 0,
    media_refs_json TEXT DEFAULT '{}',
    verification_state TEXT NOT NULL DEFAULT 'discovered',
    publication_eligible INTEGER NOT NULL DEFAULT 0,
    notes TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS resource_import_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT DEFAULT '',
    mode TEXT NOT NULL,
    sources_checked INTEGER DEFAULT 0,
    items_discovered INTEGER DEFAULT 0,
    items_staged_private INTEGER DEFAULT 0,
    items_rejected INTEGER DEFAULT 0,
    summary_json TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS copyright_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    stable_id TEXT NOT NULL,
    previous_state TEXT DEFAULT '',
    new_state TEXT NOT NULL,
    publication_eligible INTEGER NOT NULL DEFAULT 0,
    reason TEXT NOT NULL,
    audited_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_resource_items_source ON resource_items(source_id);
CREATE INDEX IF NOT EXISTS idx_resource_items_state ON resource_items(verification_state, publication_eligible);
CREATE INDEX IF NOT EXISTS idx_resource_items_sha ON resource_items(sha256);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def stable_id_for(*parts: str) -> str:
    raw = "|".join(str(p or "") for p in parts)
    return "res-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def infer_file_type(title: str) -> str:
    lower = title.lower().strip()
    for ext in (".pdf", ".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls", ".txt", ".csv", ".json", ".mp3", ".wav", ".mp4", ".zip", ".rar", ".png", ".jpg", ".jpeg"):
        if lower.endswith(ext):
            return ext.lstrip(".")
    return "folder_or_doc"


def parse_embedded_folder_html(text: str) -> list[dict]:
    items = []
    # Embedded folder view renders <div class="flip-entry" id="entry-FILEID"> ... <div class="flip-entry-title">TITLE</div>
    entry_pat = re.compile(
        r'id="entry-([A-Za-z0-9_-]+)"[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>.*?class="flip-entry-title">([^<]+)<',
        re.S | re.I,
    )
    for file_id, href, raw_title in entry_pat.findall(text):
        title = html.unescape(raw_title).strip()
        if not title:
            continue
        is_folder = "/drive/folders/" in href or "folders/" in href
        items.append({
            "drive_file_id": file_id,
            "title": title,
            "url": html.unescape(href),
            "file_type": "folder" if is_folder else infer_file_type(title),
        })
    if items:
        return items

    # Fallback: simpler title extraction from embedded folder view
    alt_pat = re.compile(r'href="(https://drive\.google\.com/(?:file/d|drive/folders)/([A-Za-z0-9_-]+)[^"]*)"[^>]*>.*?class="flip-entry-title">([^<]+)<', re.S | re.I)
    for href, file_id, raw_title in alt_pat.findall(text):
        title = html.unescape(raw_title).strip()
        items.append({
            "drive_file_id": file_id,
            "title": title,
            "url": html.unescape(href),
            "file_type": "folder" if "/folders/" in href else infer_file_type(title),
        })
    return items


SAFETY_REJECT_EXTS = {
    "exe", "msi", "bat", "cmd", "ps1", "vbs", "js", "jar", "scr", "com", "dll", "sys", "apk", "dmg",
}
PII_FILENAME_PAT = re.compile(
    r"(password|secret|credential|private_key|\.env|cccd|cmnd|so_yeu_ly_lich|bang_luong|salary|phone_list|danh_sach_sdt)",
    re.I,
)
ANSWER_KEY_PAT = re.compile(r"(answer|key|dap[\s_-]*an|đáp[\s_-]*án|solution|marking)", re.I)
TRANSCRIPT_PAT = re.compile(r"(transcript|tapescript|script|lời[\s_-]*thoại|loi[\s_-]*thoai)", re.I)
LICENSE_NOTICE_PAT = re.compile(r"(readme|license|licence|copyright|credit|ban[\s_-]*quyen|bản[\s_-]*quyền)", re.I)
UNIT_PAT = re.compile(r"(?:unit|lesson|chủ[\s_-]*đề|chu[\s_-]*de)[\s_-]*(\d{1,2})", re.I)
GRADE_PAT = re.compile(r"(?:lớp|lop|grade)[\s_-]*(\d{1,2})", re.I)


def classify_item_flags(title: str, file_type: str, folder_path: str = "") -> dict:
    full = f"{folder_path} / {title}".strip(" /")
    unsafe_reason = ""
    if file_type.lower() in SAFETY_REJECT_EXTS:
        unsafe_reason = f"executable_or_unsafe_filetype:{file_type}"
    elif PII_FILENAME_PAT.search(full):
        unsafe_reason = "pii_or_credential_filename_pattern"
    unit_m = UNIT_PAT.search(full)
    grade_m = GRADE_PAT.search(full)
    return {
        "has_answer_key": 1 if ANSWER_KEY_PAT.search(full) else 0,
        "has_transcript": 1 if TRANSCRIPT_PAT.search(full) else 0,
        "has_license_notice": 1 if LICENSE_NOTICE_PAT.search(title) else 0,
        "detected_unit": unit_m.group(1) if unit_m else "",
        "detected_grade": grade_m.group(1) if grade_m else "",
        "unsafe_reason": unsafe_reason,
    }


def _inspect_public_text_notice(session: requests.Session, drive_file_id: str, timeout: float) -> str:
    """Safely read small public readme/txt metadata preview when Google allows direct download."""
    try:
        url = f"https://drive.google.com/uc?export=download&id={drive_file_id}"
        resp = session.get(url, timeout=min(timeout, 8.0), allow_redirects=True)
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if resp.status_code == 200 and ("text/plain" in ctype or "markdown" in ctype) and len(resp.content) <= 65536:
            snippet = re.sub(r"\s+", " ", resp.text).strip()
            return snippet[:280]
    except Exception:
        pass
    return ""


def discover_drive_source(
    src: dict,
    timeout: float = 12.0,
    max_depth: int = 4,
    max_folders_per_source: int = 60,
) -> dict:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9,vi;q=0.8",
    }
    drive_id = src["drive_id"]
    rk = src.get("resourcekey")
    session = requests.Session()
    session.headers.update(headers)

    if src["kind"] == "file":
        try:
            resp = session.get(src["source_url"], timeout=timeout, allow_redirects=True)
            title = src["title"]
            m = re.search(r"<meta property=\"og:title\" content=\"([^\"]+)\"", resp.text)
            if not m:
                m = re.search(r"<title>([^<]+)</title>", resp.text)
            if m:
                extracted = html.unescape(m.group(1)).replace(" - Google Drive", "").strip()
                if extracted and "Google Drive" not in extracted and "Sign in" not in extracted:
                    title = extracted
            is_signin = "accounts.google.com" in resp.url or "ServiceLogin" in resp.url
            if resp.status_code == 200 and not is_signin:
                return {
                    "status": "discovered_public_metadata",
                    "http_status": resp.status_code,
                    "notes": f"File metadata checked; og_title={title}",
                    "items": [{
                        "drive_file_id": drive_id,
                        "title": title,
                        "url": src["source_url"],
                        "file_type": infer_file_type(title),
                        "folder_path": "",
                        "depth": 0,
                    }],
                }
            return {
                "status": "inaccessible_auth_or_restricted",
                "http_status": resp.status_code,
                "notes": f"Redirected or restricted ({resp.url[:80]})",
                "items": [],
            }
        except Exception as exc:
            return {"status": "network_error", "http_status": 0, "notes": str(exc)[:200], "items": []}

    # Recursive BFS folder discovery via public embeddedfolderview (capped cleanly)
    visited_folders: set[str] = set()
    seen_file_ids: set[str] = set()
    discovered_items: list[dict] = []
    license_notices_found: list[str] = []
    queue: list[tuple[str, str | None, str, int]] = [(drive_id, rk, "", 0)]
    folders_crawled = 0
    first_status = 0
    saw_auth_block = False
    saw_not_found = False

    try:
        while queue and folders_crawled < max_folders_per_source:
            cur_id, cur_rk, folder_path, depth = queue.pop(0)
            if cur_id in visited_folders or depth > max_depth:
                continue
            visited_folders.add(cur_id)
            folders_crawled += 1

            embed_url = f"https://drive.google.com/embeddedfolderview?id={cur_id}"
            if cur_rk:
                embed_url += f"&resourcekey={cur_rk}"
            embed_url += "#list"

            resp = session.get(embed_url, timeout=timeout, allow_redirects=True)
            if first_status == 0:
                first_status = resp.status_code
            is_signin = "accounts.google.com" in resp.url or "ServiceLogin" in resp.url
            if is_signin or resp.status_code in (401, 403):
                if depth == 0:
                    saw_auth_block = True
                continue
            if resp.status_code == 404:
                if depth == 0:
                    saw_not_found = True
                continue
            if resp.status_code != 200:
                continue

            entries = parse_embedded_folder_html(resp.text)
            for ent in entries:
                fid = ent["drive_file_id"]
                if fid in seen_file_ids:
                    continue
                seen_file_ids.add(fid)
                ent_path = folder_path
                ent_copy = dict(ent)
                ent_copy["folder_path"] = ent_path
                ent_copy["depth"] = depth
                flags = classify_item_flags(ent["title"], ent["file_type"], ent_path)
                if flags["has_license_notice"] and ent["file_type"] in ("txt", "md", "folder_or_doc"):
                    snippet = _inspect_public_text_notice(session, fid, timeout)
                    if snippet:
                        ent_copy["license_snippet"] = snippet
                        license_notices_found.append(f"{ent['title']}: {snippet[:120]}")
                discovered_items.append(ent_copy)

                if ent["file_type"] == "folder" and depth + 1 <= max_depth and fid not in visited_folders:
                    sub_rk = None
                    rk_m = re.search(r"resourcekey=([A-Za-z0-9_-]+)", ent.get("url", ""))
                    if rk_m:
                        sub_rk = rk_m.group(1)
                    next_path = f"{folder_path}/{ent['title']}" if folder_path else ent["title"]
                    queue.append((fid, sub_rk, next_path, depth + 1))

        if discovered_items:
            max_seen_depth = max(int(i.get("depth", 0)) for i in discovered_items)
            note_parts = [
                f"Recursive public embeddedfolderview traversed {folders_crawled} folder(s), max_depth={max_seen_depth}, items={len(discovered_items)}",
            ]
            if license_notices_found:
                note_parts.append("Notices: " + "; ".join(license_notices_found[:3]))
            return {
                "status": "discovered_public_metadata",
                "http_status": first_status or 200,
                "notes": " | ".join(note_parts)[:480],
                "items": discovered_items,
            }

        # Secondary check on canonical root folder URL if nothing discovered
        resp2 = session.get(src["source_url"], timeout=timeout, allow_redirects=True)
        is_signin2 = "accounts.google.com" in resp2.url or "ServiceLogin" in resp2.url
        folder_title = ""
        mt = re.search(r"<title>([^<]+)</title>", resp2.text)
        if mt:
            folder_title = html.unescape(mt.group(1)).strip()
        if saw_auth_block or is_signin2 or resp2.status_code in (401, 403):
            return {
                "status": "inaccessible_auth_required",
                "http_status": resp2.status_code,
                "notes": f"Requires Google sign-in or permission ({resp2.status_code}); not bypassed.",
                "items": [],
            }
        if saw_not_found or resp2.status_code == 404:
            return {
                "status": "inaccessible_not_found",
                "http_status": 404,
                "notes": "Public Drive endpoint returned 404.",
                "items": [],
            }
        return {
            "status": "discovered_shell_only",
            "http_status": resp2.status_code,
            "notes": f"Folder reachable (title={folder_title!r}) but client-rendered or empty without Drive API OAuth token.",
            "items": [],
        }
    except Exception as exc:
        if discovered_items:
            return {
                "status": "discovered_public_metadata_partial",
                "http_status": first_status or 200,
                "notes": f"Partial recursive crawl ({folders_crawled} folders, {len(discovered_items)} items) stopped at: {str(exc)[:140]}",
                "items": discovered_items,
            }
        return {"status": "network_error", "http_status": 0, "notes": str(exc)[:200], "items": []}


def upsert_item(db: sqlite3.Connection, item: dict) -> None:
    ts = now_iso()
    db.execute(
        """
        INSERT INTO resource_items (
            stable_id, source_id, source_url, title, creator, publisher, edition,
            sha256, pcm_sha256, file_type, size_bytes, duration_seconds,
            license, attribution, curriculum, grade, semester, unit,
            exam_family, exam_variant, skill, part, cefr, topic, difficulty,
            has_answer_key, has_transcript, media_refs_json,
            verification_state, publication_eligible, notes, updated_at
        ) VALUES (
            :stable_id, :source_id, :source_url, :title, :creator, :publisher, :edition,
            :sha256, :pcm_sha256, :file_type, :size_bytes, :duration_seconds,
            :license, :attribution, :curriculum, :grade, :semester, :unit,
            :exam_family, :exam_variant, :skill, :part, :cefr, :topic, :difficulty,
            :has_answer_key, :has_transcript, :media_refs_json,
            :verification_state, :publication_eligible, :notes, :updated_at
        )
        ON CONFLICT(stable_id) DO UPDATE SET
            title = excluded.title,
            source_url = excluded.source_url,
            sha256 = CASE WHEN excluded.sha256 != '' THEN excluded.sha256 ELSE resource_items.sha256 END,
            pcm_sha256 = CASE WHEN excluded.pcm_sha256 != '' THEN excluded.pcm_sha256 ELSE resource_items.pcm_sha256 END,
            size_bytes = CASE WHEN excluded.size_bytes > 0 THEN excluded.size_bytes ELSE resource_items.size_bytes END,
            duration_seconds = CASE WHEN excluded.duration_seconds > 0 THEN excluded.duration_seconds ELSE resource_items.duration_seconds END,
            notes = excluded.notes,
            updated_at = excluded.updated_at
        """,
        {
            "stable_id": item["stable_id"],
            "source_id": item["source_id"],
            "source_url": item.get("source_url", ""),
            "title": item["title"],
            "creator": item.get("creator", ""),
            "publisher": item.get("publisher", ""),
            "edition": item.get("edition", ""),
            "sha256": item.get("sha256", ""),
            "pcm_sha256": item.get("pcm_sha256", ""),
            "file_type": item.get("file_type", ""),
            "size_bytes": int(item.get("size_bytes", 0) or 0),
            "duration_seconds": float(item.get("duration_seconds", 0) or 0.0),
            "license": item.get("license", "rights_unverified"),
            "attribution": item.get("attribution", ""),
            "curriculum": item.get("curriculum", ""),
            "grade": item.get("grade", ""),
            "semester": item.get("semester", ""),
            "unit": item.get("unit", ""),
            "exam_family": item.get("exam_family", ""),
            "exam_variant": item.get("exam_variant", ""),
            "skill": item.get("skill", ""),
            "part": item.get("part", ""),
            "cefr": item.get("cefr", ""),
            "topic": item.get("topic", ""),
            "difficulty": item.get("difficulty", ""),
            "has_answer_key": int(item.get("has_answer_key", 0) or 0),
            "has_transcript": int(item.get("has_transcript", 0) or 0),
            "media_refs_json": item.get("media_refs_json", "{}"),
            "verification_state": item["verification_state"],
            "publication_eligible": int(item.get("publication_eligible", 0) or 0),
            "notes": item.get("notes", ""),
            "updated_at": ts,
        },
    )


def ingest_private_audio(db: sqlite3.Connection) -> tuple[int, int]:
    if not PRIVATE_AUDIO_REPORT.exists():
        return 0, 0
    report = json.loads(PRIVATE_AUDIO_REPORT.read_text(encoding="utf-8"))
    db.execute(
        """
        INSERT INTO resource_sources (
            source_id, kind, source_url, title, creator, publisher, attribution,
            license, discovery_status, http_status, discovered_count, notes, last_checked_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_id) DO UPDATE SET
            discovered_count = excluded.discovered_count,
            notes = excluded.notes,
            last_checked_at = excluded.last_checked_at
        """,
        (
            "LOCAL-AUDIO-STAGING",
            "local_private_staging",
            "private://incoming_resources",
            "Local Private Audio Staging (Basic IELTS Listening, IELTS 19, Listening Strategies)",
            "Owner-supplied local archives",
            "Various",
            "Private staging only — no redistribution rights",
            "rights_unverified",
            "verified_private_staging",
            200,
            len(report.get("tracks", [])) + len(report.get("rejected", [])),
            f"publish_allowed={report.get('publish_allowed')}; verified_exam_associations={report.get('verified_exam_associations')}",
            now_iso(),
        ),
    )

    staged_ok = 0
    for track in report.get("tracks", []):
        meta = track.get("manifest_metadata", {}) or {}
        member = track.get("member") or ""
        archive = track.get("archive") or ""
        sid = meta.get("id") or stable_id_for("LOCAL-AUDIO-STAGING", archive, member, track.get("sha256", ""))
        upsert_item(db, {
            "stable_id": sid,
            "source_id": "LOCAL-AUDIO-STAGING",
            "source_url": f"private://{archive}/{member}",
            "title": member or archive,
            "creator": meta.get("collection", ""),
            "sha256": track.get("sha256", ""),
            "pcm_sha256": track.get("pcm_sha256", ""),
            "file_type": "mp3",
            "size_bytes": track.get("bytes", 0),
            "duration_seconds": track.get("seconds", 0.0),
            "license": "rights_unverified",
            "attribution": meta.get("collection", ""),
            "exam_family": "IELTS" if "ielts" in (archive + " " + meta.get("collection", "")).lower() else "",
            "skill": meta.get("suggested_skill", "listening"),
            "topic": meta.get("collection", ""),
            "media_refs_json": json.dumps({"archive": archive, "member": member, "visibility": track.get("visibility", "private_staging")}),
            "verification_state": "permitted_private",
            "publication_eligible": 0,
            "notes": "Decoded and PCM-hashed in .cache/private-audio-v2; withheld from public URLs pending rights & question mapping.",
        })
        staged_ok += 1

    rejected_cnt = 0
    for rej in report.get("rejected", []):
        if isinstance(rej, list) and len(rej) >= 3:
            arch, memb, reason = rej[0], rej[1], rej[2]
        else:
            arch, memb, reason = "unknown", str(rej), "rejected"
        sid = stable_id_for("LOCAL-AUDIO-STAGING-REJ", arch, memb)
        upsert_item(db, {
            "stable_id": sid,
            "source_id": "LOCAL-AUDIO-STAGING",
            "source_url": f"private://{arch}/{memb}",
            "title": memb or arch,
            "file_type": "mp3",
            "license": "rights_unverified",
            "verification_state": "rejected",
            "publication_eligible": 0,
            "notes": f"Rejected during private audio intake: {reason}",
        })
        rejected_cnt += 1

    return staged_ok, rejected_cnt


def export_manifests(db: sqlite3.Connection) -> dict:
    db.row_factory = sqlite3.Row
    sources = [dict(r) for r in db.execute("SELECT * FROM resource_sources ORDER BY source_id")]
    state_counts = {
        r["verification_state"]: r["cnt"]
        for r in db.execute("SELECT verification_state, COUNT(*) AS cnt FROM resource_items GROUP BY verification_state")
    }
    eligible_count = db.execute("SELECT COUNT(*) FROM resource_items WHERE publication_eligible=1").fetchone()[0]
    total_items = db.execute("SELECT COUNT(*) FROM resource_items").fetchone()[0]

    payload = {
        "generated_at": now_iso(),
        "total_sources": len(sources),
        "total_items": total_items,
        "publication_eligible_items": eligible_count,
        "state_counts": state_counts,
        "sources": sources,
    }
    MANIFEST_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# Zopalish Resource Registry Manifest",
        "",
        f"- Generated: `{payload['generated_at']}`",
        f"- Registered Sources: `{len(sources)}`",
        f"- Total Resource Items: `{total_items}` (`publication_eligible={eligible_count}`)",
        f"- Verification States: `{json.dumps(state_counts)}`",
        "",
        "## Registered Sources",
        "",
        "| ID | Title | License | Discovery Status | HTTP | Items | Attribution / Notes |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in sources:
        lines.append(
            f"| {s['source_id']} | {s['title']} | `{s['license']}` | `{s['discovery_status']}` | {s['http_status']} | {s['discovered_count']} | {s['attribution']} — {s['notes']} |"
        )
    MANIFEST_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return payload


def main():
    parser = argparse.ArgumentParser(description="Zopalish Universal Resource Registry & Discovery")
    parser.add_argument("--skip-network", action="store_true", help="Skip HTTP discovery on Google Drive links")
    args = parser.parse_args()

    REGISTRY_DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(REGISTRY_DB)) as db:
        db.executescript(SCHEMA_SQL)
        started = now_iso()
        sources_checked = 0
        items_discovered = 0

        for src in GDRIVE_SOURCES:
            result = (
                {"status": "registered_offline", "http_status": 0, "notes": "Network skipped", "items": []}
                if args.skip_network
                else discover_drive_source(src)
            )
            sources_checked += 1
            items = result.get("items", [])
            db.execute(
                """
                INSERT INTO resource_sources (
                    source_id, kind, source_url, title, creator, publisher, attribution,
                    license, discovery_status, http_status, discovered_count, notes, last_checked_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'rights_unverified', ?, ?, ?, ?, ?)
                ON CONFLICT(source_id) DO UPDATE SET
                    discovery_status = excluded.discovery_status,
                    http_status = excluded.http_status,
                    discovered_count = excluded.discovered_count,
                    notes = excluded.notes,
                    last_checked_at = excluded.last_checked_at
                """,
                (
                    src["source_id"], src["kind"], src["source_url"], src["title"],
                    src.get("creator", ""), src.get("publisher", ""), src.get("attribution", ""),
                    result["status"], int(result.get("http_status", 0)), len(items),
                    result.get("notes", ""), now_iso(),
                ),
            )
            for it in items:
                flags = classify_item_flags(it["title"], it.get("file_type", "folder_or_doc"), it.get("folder_path", ""))
                sid = stable_id_for(src["source_id"], it.get("drive_file_id", ""), it["title"])
                is_unsafe = bool(flags["unsafe_reason"])
                v_state = "rejected_safety" if is_unsafe else "discovered"
                note_text = f"path=/{it.get('folder_path', '') or 'root'} (depth={it.get('depth', 0)}); rights unverified."
                if is_unsafe:
                    note_text = f"REJECTED SAFETY ({flags['unsafe_reason']}): " + note_text
                if it.get("license_snippet"):
                    note_text += f" notice={it['license_snippet'][:160]}"
                upsert_item(db, {
                    "stable_id": sid,
                    "source_id": src["source_id"],
                    "source_url": it.get("url", src["source_url"]),
                    "title": it["title"],
                    "creator": src.get("creator", ""),
                    "publisher": src.get("publisher", ""),
                    "file_type": it.get("file_type", "folder_or_doc"),
                    "license": "rights_unverified",
                    "attribution": src.get("attribution", ""),
                    "curriculum": src.get("curriculum", ""),
                    "grade": src.get("grade") or flags["detected_grade"],
                    "semester": src.get("semester", ""),
                    "unit": flags["detected_unit"],
                    "exam_family": src.get("exam_family", ""),
                    "exam_variant": src.get("exam_variant", ""),
                    "skill": src.get("skill", ""),
                    "cefr": src.get("cefr", ""),
                    "topic": src.get("topic", ""),
                    "has_answer_key": flags["has_answer_key"],
                    "has_transcript": flags["has_transcript"],
                    "media_refs_json": json.dumps({
                        "drive_file_id": it.get("drive_file_id", ""),
                        "folder_path": it.get("folder_path", ""),
                        "depth": int(it.get("depth", 0) or 0),
                    }, ensure_ascii=False),
                    "verification_state": v_state,
                    "publication_eligible": 0,
                    "notes": note_text[:450],
                })
                items_discovered += 1

        staged_ok, rejected_cnt = ingest_private_audio(db)
        summary = export_manifests(db)
        db.execute(
            """
            INSERT INTO resource_import_runs (
                started_at, finished_at, mode, sources_checked,
                items_discovered, items_staged_private, items_rejected, summary_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                started, now_iso(), "metadata_discovery", sources_checked,
                items_discovered, staged_ok, rejected_cnt, json.dumps(summary["state_counts"]),
            ),
        )
        db.commit()
        print(json.dumps({
            "registry_db": str(REGISTRY_DB),
            "sources_checked": sources_checked,
            "drive_items_discovered": items_discovered,
            "private_audio_staged": staged_ok,
            "private_audio_rejected": rejected_cnt,
            "state_counts": summary["state_counts"],
        }, indent=2))


if __name__ == "__main__":
    main()
