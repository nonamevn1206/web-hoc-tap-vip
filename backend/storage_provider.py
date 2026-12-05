"""
Zopalish V5.0 — Cloud-Ready Storage Abstraction Layer.

Provides a unified `StorageProvider` contract so databases, media packs,
user exports, and backups can live cleanly under `Zopalish_Cloud/` locally
and migrate seamlessly to Google Drive ONLY after explicit owner authorization
(`ZOPALISH_GDRIVE_AUTHORIZED=true`).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

_DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = Path(os.environ.get("ZOPALISH_PROJECT_ROOT") or _DEFAULT_PROJECT_ROOT)
CLOUD_ROOT = PROJECT_ROOT / "Zopalish_Cloud"
CLOUD_BUCKETS = ("databases", "media", "exam_packs", "user_exports", "backups", "manifests")

ZOPALISH_CLOUD_ROOT_NAME = "ZOPALISH_CLOUD"
ZOPALISH_DRIVE_OWNER_EMAIL = (
    os.environ.get("ZOPALISH_GDRIVE_OWNER_EMAIL", "").strip()
    or "Selected Drive Owner (env ZOPALISH_GDRIVE_OWNER_EMAIL)"
)

ZOPALISH_CLOUD_SUBFOLDER_LAYOUT: dict[str, dict[str, Any]] = {
    "08_IMAGES": {
        "canonical_folders": ["07_PRESCHOOL_ASSETS", "08_STORY_ILLUSTRATIONS", "09_TOEIC_EXAM_MEDIA"],
        "local_bucket": "media",
        "subfolders": ["stories/", "animals/", "environment/", "toeic_part1/", "textures/"],
        "purpose": "Verified real wildlife/environment photos, story illustrations, TOEIC stimuli & PBR textures",
    },
    "09_AUDIO": {
        "canonical_folders": ["10_AUDIO_TTS_CACHE", "11_MUSIC_KARAOKE_PACKS"],
        "local_bucket": "media",
        "subfolders": ["dolphin_vocals/", "animal_sounds/", "environmental_sounds/", "tts_ipa/", "exam_listening/"],
        "purpose": "Authentic dolphin vocals, wildlife & environmental recordings, IPA/TTS & listening audio",
    },
    "14_GAME_ASSETS": {
        "canonical_folders": ["13_GAME_WORLDS"],
        "local_bucket": "media",
        "subfolders": ["3d_models/", "textures/", "arcade_bundles/", "scenarios/"],
        "purpose": "3D game meshes, PBR textures, vendored MIT arcade packs & scenario assets",
    },
    "15_ZOPA_ANIMATIONS": {
        "canonical_folders": ["14_ZOPA_COMPANION_ART"],
        "local_bucket": "media",
        "subfolders": ["3d_models/", "textures/", "rigs/", "sanctuaries/", "accessories/"],
        "purpose": "Zopa 3D GLB models, skeletal rigs, vertex/PBR textures, underwater sanctuaries & 3D accessories",
    },
}

ZOPALISH_CLOUD_FOLDERS: tuple[dict[str, Any], ...] = (
    {
        "code": "01_DATABASE_SNAPSHOTS",
        "local_bucket": "databases",
        "purpose": "Consistent SQLite .backup() snapshots of core curriculum & exam databases",
    },
    {
        "code": "02_USER_DB_EXPORTS",
        "local_bucket": "user_exports",
        "purpose": "Per-user Turso/SQLite progress, SRS decks & study history exports",
    },
    {
        "code": "03_EXAM_BANKS",
        "local_bucket": "exam_packs",
        "purpose": "Verified IELTS, TOEIC, Aptis ESOL, Cambridge & K12 exam packages",
    },
    {
        "code": "04_EXAM_QUARANTINE",
        "local_bucket": "exam_packs",
        "purpose": "Quarantined duplicate/template exam rows & forensic CSV reports",
    },
    {
        "code": "05_CURRICULUM_PACKS",
        "local_bucket": "databases",
        "purpose": "K12 units, CEFR A1-C2 grammar, Writing Academy & transformation banks",
    },
    {
        "code": "06_VOCAB_DICTIONARIES",
        "local_bucket": "databases",
        "purpose": "261k+ vocabulary FTS5 lexicon & Vietnamese morphological overlay DB",
    },
    {
        "code": "07_PRESCHOOL_ASSETS",
        "local_bucket": "media",
        "purpose": "Preschool SVG/raster illustrations, phonics cards & melody JSON",
    },
    {
        "code": "08_STORY_ILLUSTRATIONS",
        "local_bucket": "media",
        "purpose": "Editorial storybook covers, chapter scenes & bilingual reader art",
        "subfolders": ["stories/", "animals/", "environment/", "textures/"],
    },
    {
        "code": "09_TOEIC_EXAM_MEDIA",
        "local_bucket": "media",
        "purpose": "Verified CC0/editorial TOEIC Part 1 photos & exam visual stimuli",
        "subfolders": ["toeic_part1/", "exam_stimuli/", "textures/"],
    },
    {
        "code": "10_AUDIO_TTS_CACHE",
        "local_bucket": "media",
        "purpose": "Pre-generated IPA, edge-tts & exam listening audio bundles",
        "subfolders": ["dolphin_vocals/", "animal_sounds/", "environmental_sounds/", "tts_ipa/", "exam_listening/"],
    },
    {
        "code": "11_MUSIC_KARAOKE_PACKS",
        "local_bucket": "media",
        "purpose": "82-track US-UK music timing JSON & karaoke sync metadata",
    },
    {
        "code": "12_VIDEO_TRANSCRIPTS",
        "local_bucket": "exam_packs",
        "purpose": "YouTube & podcast caption packs + interactive video exercise bundles",
    },
    {
        "code": "13_GAME_WORLDS",
        "local_bucket": "media",
        "purpose": "Offline MIT arcade game bundles & game world scenario assets",
        "subfolders": ["3d_models/", "textures/", "arcade_bundles/", "scenarios/"],
    },
    {
        "code": "14_ZOPA_COMPANION_ART",
        "local_bucket": "media",
        "purpose": "Zopa Dolphin 3D models, skeletal rigs, textures, underwater sanctuaries & accessories",
        "subfolders": ["3d_models/", "textures/", "rigs/", "sanctuaries/", "accessories/"],
    },
    {
        "code": "15_ANDROID_RELEASES",
        "local_bucket": "backups",
        "purpose": "Versioned Android APK builds, checksums & release metadata",
    },
    {
        "code": "16_FRONTEND_DIST_BUNDLES",
        "local_bucket": "backups",
        "purpose": "Compiled React/Vite production bundles (frontend_next/dist)",
    },
    {
        "code": "17_AUDIT_AND_MANIFESTS",
        "local_bucket": "manifests",
        "purpose": "SHA-256 asset, license, integrity & release verification manifests",
    },
    {
        "code": "18_BACKUP_ARCHIVES",
        "local_bucket": "backups",
        "purpose": "Compressed ZIP pre-overhaul & release checkpoint archives",
    },
    {
        "code": "19_RECOVERY_CHECKPOINTS",
        "local_bucket": "backups",
        "purpose": "Verified rollback snapshots & PRAGMA quick_check recovery proofs",
    },
    {
        "code": "20_KNOWLEDGE_INBOX",
        "local_bucket": "databases",
        "purpose": "Multi-format resource inbox (PDF, DOCX, XLSX, CSV, JSON, MD, TXT, ZIP, audio, image, video metadata)",
        "subfolders": ["incoming/", "parsed/", "quarantine/", "checkpoints/"],
    },
    {
        "code": "21_KNOWLEDGE_PARSED_INDEX",
        "local_bucket": "databases",
        "purpose": "Normalized Knowledge Engine chunks, lexical indexes & provenance hashes",
    },
    {
        "code": "22_KNOWLEDGE_QUARANTINE",
        "local_bucket": "manifests",
        "purpose": "Rejected, malformed, duplicate, or license-unverified Knowledge Inbox artifacts",
    },
    {
        "code": "23_EXAM_BLUEPRINTS",
        "local_bucket": "exam_packs",
        "purpose": "Official-spec IELTS, TOEIC, Aptis ESOL, Cambridge & K12 exam blueprints and timing rubrics",
        "subfolders": ["ielts/", "toeic/", "aptis/", "cambridge/", "k12/"],
    },
    {
        "code": "24_OFFLINE_LEARNER_PACKS",
        "local_bucket": "exam_packs",
        "purpose": "Pre-assembled SHA-256 verified learner offline packs for zero-connectivity study",
        "subfolders": ["manifests/", "vocab/", "listening/", "reading/", "games/"],
    },
    {
        "code": "25_SYNC_QUEUE_LEDGERS",
        "local_bucket": "user_exports",
        "purpose": "Per-user idempotent offline sync ledgers & conflict-resolution audit records",
    },
    {
        "code": "26_PLACEMENT_DIAGNOSTICS",
        "local_bucket": "user_exports",
        "purpose": "Quick Adaptive, Comprehensive 6-Skill & Preschool placement blueprints and metrics",
    },
    {
        "code": "27_PERSONALIZED_ROADMAPS",
        "local_bucket": "user_exports",
        "purpose": "30/40/90/180-day personalized CEFR & target-exam study roadmaps",
    },
    {
        "code": "28_STORAGE_CARE_TELEMETRY",
        "local_bucket": "manifests",
        "purpose": "Automatic Storage Care dry-run inventories, SHA-256 dedupe scans & safe cleanup logs",
    },
    {
        "code": "29_SECURITY_AUDIT_LOGS",
        "local_bucket": "manifests",
        "purpose": "Admin RBAC audit logs, secret/PII scan proofs & security verification manifests",
    },
    {
        "code": "30_TELEMETRY_AND_METRICS",
        "local_bucket": "manifests",
        "purpose": "Non-PII health telemetry, build metrics & latency benchmarks",
    },
    {
        "code": "31_RENDER_RELEASE_BUNDLES",
        "local_bucket": "backups",
        "purpose": "Render & Docker release descriptors, SBOMs & deployment readiness manifests",
    },
    {
        "code": "32_RESOURCE_COVERAGE_REPORTS",
        "local_bucket": "manifests",
        "purpose": "Curriculum, wildlife audio/video, exam bank & offline pack coverage matrices",
    },
)

KNOWLEDGE_INBOX_CATEGORIES: tuple[dict[str, Any], ...] = (
    {"code": "preschool_phonics", "label": "Preschool Phonics & ABC", "target_folder": "07_PRESCHOOL_ASSETS", "formats": ["json", "csv", "svg", "png", "ogg", "mp3"]},
    {"code": "preschool_songs_rhymes", "label": "Preschool Songs & Nursery Rhymes", "target_folder": "07_PRESCHOOL_ASSETS", "formats": ["json", "txt", "mp3", "ogg"]},
    {"code": "preschool_picture_cards", "label": "Preschool Picture Flashcards", "target_folder": "07_PRESCHOOL_ASSETS", "formats": ["json", "png", "webp", "jpg"]},
    {"code": "k12_grade_1_5_units", "label": "K12 Primary (Grades 1-5)", "target_folder": "05_CURRICULUM_PACKS", "formats": ["json", "docx", "xlsx", "csv", "pdf", "md"]},
    {"code": "k12_grade_6_9_units", "label": "K12 Secondary (Grades 6-9)", "target_folder": "05_CURRICULUM_PACKS", "formats": ["json", "docx", "xlsx", "csv", "pdf", "md"]},
    {"code": "k12_grade_10_12_units", "label": "K12 High School (Grades 10-12)", "target_folder": "05_CURRICULUM_PACKS", "formats": ["json", "docx", "xlsx", "csv", "pdf", "md"]},
    {"code": "k12_national_exam_prep", "label": "K12 National Exam Prep (THPTQG)", "target_folder": "03_EXAM_BANKS", "formats": ["json", "docx", "pdf", "csv"]},
    {"code": "cefr_a1_a2_foundation", "label": "CEFR A1-A2 Foundation", "target_folder": "05_CURRICULUM_PACKS", "formats": ["json", "md", "txt", "csv", "docx"]},
    {"code": "cefr_b1_b2_intermediate", "label": "CEFR B1-B2 Intermediate", "target_folder": "05_CURRICULUM_PACKS", "formats": ["json", "md", "txt", "csv", "docx"]},
    {"code": "cefr_c1_c2_mastery", "label": "CEFR C1-C2 Mastery", "target_folder": "05_CURRICULUM_PACKS", "formats": ["json", "md", "txt", "csv", "docx"]},
    {"code": "grammar_rules_and_drills", "label": "Grammar Rules & Drills", "target_folder": "05_CURRICULUM_PACKS", "formats": ["json", "md", "csv", "xlsx", "docx"]},
    {"code": "sentence_transformation_bank", "label": "Sentence Transformation Bank", "target_folder": "05_CURRICULUM_PACKS", "formats": ["json", "csv", "xlsx", "txt"]},
    {"code": "vocab_academic_awl", "label": "Academic Word List & Lexicon", "target_folder": "06_VOCAB_DICTIONARIES", "formats": ["json", "csv", "xlsx", "txt"]},
    {"code": "vocab_idioms_collocations", "label": "Idioms & Collocations", "target_folder": "06_VOCAB_DICTIONARIES", "formats": ["json", "csv", "md", "txt"]},
    {"code": "vocab_phrasal_verbs", "label": "Phrasal Verbs", "target_folder": "06_VOCAB_DICTIONARIES", "formats": ["json", "csv", "md", "txt"]},
    {"code": "ipa_pronunciation_minimal_pairs", "label": "IPA & Minimal Pairs", "target_folder": "10_AUDIO_TTS_CACHE", "formats": ["json", "csv", "ogg", "mp3"]},
    {"code": "writing_academy_essays", "label": "Writing Academy Models & Prompts", "target_folder": "05_CURRICULUM_PACKS", "formats": ["json", "md", "docx", "pdf", "txt"]},
    {"code": "writing_error_rubrics", "label": "Writing Error & Band Rubrics", "target_folder": "05_CURRICULUM_PACKS", "formats": ["json", "md", "csv"]},
    {"code": "speaking_shadowing_prompts", "label": "Speaking & Shadowing Scripts", "target_folder": "10_AUDIO_TTS_CACHE", "formats": ["json", "txt", "ogg", "mp3"]},
    {"code": "listening_comprehension_scripts", "label": "Listening Comprehension Audio & Scripts", "target_folder": "10_AUDIO_TTS_CACHE", "formats": ["json", "txt", "ogg", "mp3"]},
    {"code": "reading_passages_nonfiction", "label": "Reading Comprehension Passages", "target_folder": "05_CURRICULUM_PACKS", "formats": ["json", "md", "pdf", "docx", "html"]},
    {"code": "bilingual_stories_readers", "label": "Bilingual Storybooks & Readers", "target_folder": "08_STORY_ILLUSTRATIONS", "formats": ["json", "md", "txt", "png", "webp"]},
    {"code": "ielts_academic_general", "label": "IELTS Academic & General Training", "target_folder": "03_EXAM_BANKS", "formats": ["json", "docx", "pdf", "csv", "mp3", "ogg"]},
    {"code": "toeic_listening_reading", "label": "TOEIC Listening & Reading (Parts 1-7)", "target_folder": "03_EXAM_BANKS", "formats": ["json", "docx", "pdf", "csv", "jpg", "mp3", "ogg"]},
    {"code": "toeic_speaking_writing", "label": "TOEIC Speaking & Writing", "target_folder": "03_EXAM_BANKS", "formats": ["json", "docx", "pdf", "txt"]},
    {"code": "aptis_esol_all_skills", "label": "Aptis ESOL Core & 4 Skills", "target_folder": "03_EXAM_BANKS", "formats": ["json", "docx", "pdf", "csv"]},
    {"code": "cambridge_yle_ket_pet_fce", "label": "Cambridge YLE / KET / PET / FCE / CAE", "target_folder": "03_EXAM_BANKS", "formats": ["json", "docx", "pdf", "csv"]},
    {"code": "wildlife_animal_encyclopedia", "label": "Wildlife & Animal Encyclopedia", "target_folder": "08_STORY_ILLUSTRATIONS", "formats": ["json", "jpg", "webp", "png", "ogg", "mp3"]},
    {"code": "marine_dolphin_acoustics", "label": "Marine & Dolphin Acoustics", "target_folder": "10_AUDIO_TTS_CACHE", "formats": ["json", "ogg", "mp3", "jpg", "webp"]},
    {"code": "environment_everyday_sounds", "label": "Environment & Everyday Sounds", "target_folder": "10_AUDIO_TTS_CACHE", "formats": ["json", "ogg", "mp3", "jpg", "webp"]},
    {"code": "music_us_uk_karaoke_lyrics", "label": "US-UK Music & Karaoke Timing", "target_folder": "11_MUSIC_KARAOKE_PACKS", "formats": ["json", "lrc", "txt"]},
    {"code": "video_youtube_captions_curated", "label": "Curated Video & Transcript Packs", "target_folder": "12_VIDEO_TRANSCRIPTS", "formats": ["json", "srt", "vtt", "txt"]},
    {"code": "game_worlds_scenarios_assets", "label": "Game Worlds & Scenario Packs", "target_folder": "13_GAME_WORLDS", "formats": ["json", "glb", "png", "webp"]},
    {"code": "zopa_companion_3d_sanctuary", "label": "Zopa 3D Companion & Sanctuaries", "target_folder": "14_ZOPA_COMPANION_ART", "formats": ["json", "glb", "png", "webp"]},
    {"code": "offline_learner_study_packs", "label": "Offline Learner Study Packs", "target_folder": "24_OFFLINE_LEARNER_PACKS", "formats": ["json", "zip", "ogg", "mp3", "webp"]},
)

ZOPALISH_MANIFEST_SCHEMA: dict[str, Any] = {
    "schema_version": "1.0.0",
    "root_folder": ZOPALISH_CLOUD_ROOT_NAME,
    "hash_algorithm": "sha256",
    "gdrive_authorized_required": True,
    "required_top_level_fields": [
        "generated_at",
        "provider",
        "gdrive_authorized",
        "gdrive_blocked_verified",
        "archive",
        "archive_bytes",
        "archive_sha256",
        "databases_verified",
        "entries",
    ],
    "required_entry_fields": [
        "db_name",
        "source_bytes",
        "snapshot_bytes",
        "sha256",
        "relative_path",
    ],
}


class StorageProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    def put_file(self, bucket: str, rel_path: str, src_path: Path) -> dict[str, Any]:
        """Store a local file into `bucket/rel_path` and return metadata + sha256."""

    @abstractmethod
    def get_file(self, bucket: str, rel_path: str, dest_path: Path) -> Path:
        """Fetch `bucket/rel_path` to `dest_path`."""

    @abstractmethod
    def list_files(self, bucket: str) -> list[dict[str, Any]]:
        """List stored objects inside `bucket`."""

    @abstractmethod
    def delete_file(self, bucket: str, rel_path: str) -> bool:
        """Remove `bucket/rel_path`."""

    @abstractmethod
    def health_status(self) -> dict[str, Any]:
        """Return safe non-secret diagnostic telemetry."""


class LocalStorageProvider(StorageProvider):
    provider_name = "local"

    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or CLOUD_ROOT).resolve()
        self.ensure_layout()

    def ensure_layout(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        for b in CLOUD_BUCKETS:
            (self.root / b).mkdir(parents=True, exist_ok=True)

    def _safe_target(self, bucket: str, rel_path: str) -> Path:
        clean_b = bucket.strip().strip("/\\")
        if clean_b not in CLOUD_BUCKETS:
            raise ValueError(f"Unsupported storage bucket: {bucket}")
        base = (self.root / clean_b).resolve()
        target = (base / rel_path.lstrip("/\\")).resolve()
        if not str(target).startswith(str(base)):
            raise ValueError(f"Path traversal rejected: {rel_path}")
        return target

    @staticmethod
    def _sha256(path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    def put_file(self, bucket: str, rel_path: str, src_path: Path) -> dict[str, Any]:
        if not src_path.exists() or not src_path.is_file():
            raise FileNotFoundError(f"Source file not found: {src_path}")
        dest = self._safe_target(bucket, rel_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dest)
        return {
            "provider": self.provider_name,
            "bucket": bucket,
            "rel_path": rel_path.replace("\\", "/"),
            "size_bytes": dest.stat().st_size,
            "sha256": self._sha256(dest),
        }

    def get_file(self, bucket: str, rel_path: str, dest_path: Path) -> Path:
        src = self._safe_target(bucket, rel_path)
        if not src.exists():
            raise FileNotFoundError(f"Stored object not found: {bucket}/{rel_path}")
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest_path)
        return dest_path

    def list_files(self, bucket: str) -> list[dict[str, Any]]:
        clean_b = bucket.strip().strip("/\\")
        if clean_b not in CLOUD_BUCKETS:
            raise ValueError(f"Unsupported storage bucket: {bucket}")
        base = (self.root / clean_b).resolve()
        out: list[dict[str, Any]] = []
        if not base.exists():
            return out
        for p in sorted(base.rglob("*")):
            if p.is_file():
                out.append({
                    "bucket": clean_b,
                    "rel_path": p.relative_to(base).as_posix(),
                    "size_bytes": p.stat().st_size,
                })
        return out

    def delete_file(self, bucket: str, rel_path: str) -> bool:
        target = self._safe_target(bucket, rel_path)
        if target.exists() and target.is_file():
            target.unlink()
            return True
        return False

    def health_status(self) -> dict[str, Any]:
        bucket_counts = {b: len(self.list_files(b)) for b in CLOUD_BUCKETS}
        authorized = is_gdrive_authorized()
        return {
            "ok": True,
            "active_provider": self.provider_name,
            "cloud_root": str(self.root),
            "buckets": bucket_counts,
            "cloud_folder_count": len(ZOPALISH_CLOUD_FOLDERS),
            "inbox_category_count": len(KNOWLEDGE_INBOX_CATEGORIES),
            "gdrive_authorized": authorized,
            "monetization_enabled": is_monetization_enabled(),
            "gdrive_status": "ready" if authorized else "locked_pending_owner_authorization",
            "drive_owner_email": ZOPALISH_DRIVE_OWNER_EMAIL,
            "drive_owner_masked": _mask_email(ZOPALISH_DRIVE_OWNER_EMAIL),
            "oauth_configured": False,
            "zero_secrets": True,
        }


def _mask_email(email: str) -> str:
    clean = (email or "").strip()
    if "@" not in clean:
        return "unconfigured"
    local, domain = clean.split("@", 1)
    if len(local) <= 3:
        masked_local = f"{local[:1]}***"
    else:
        masked_local = f"{local[:3]}***{local[-2:]}"
    return f"{masked_local}@{domain}"


def is_gdrive_authorized() -> bool:
    return os.environ.get("ZOPALISH_GDRIVE_AUTHORIZED", "false").strip().lower() == "true"


def is_monetization_enabled() -> bool:
    return os.environ.get("MONETIZATION_ENABLED", "false").strip().lower() == "true"


def _detect_server_drive_credentials() -> dict[str, Any]:
    """Detect whether genuine Render/server-side Drive credentials exist via env vars ONLY."""
    client_id = os.environ.get("GOOGLE_DRIVE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GOOGLE_DRIVE_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("GOOGLE_DRIVE_REFRESH_TOKEN", "").strip()
    sa_json = os.environ.get("GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON", "").strip()
    root_id = os.environ.get("ZOPALISH_GDRIVE_ROOT_ID", "").strip()

    has_oauth_refresh = bool(client_id and client_secret and refresh_token)
    has_service_account = bool(sa_json.startswith("{"))
    missing: list[str] = []
    if not has_oauth_refresh and not has_service_account:
        if not client_id:
            missing.append("GOOGLE_DRIVE_CLIENT_ID")
        if not client_secret:
            missing.append("GOOGLE_DRIVE_CLIENT_SECRET")
        if not refresh_token:
            missing.append("GOOGLE_DRIVE_REFRESH_TOKEN")
    if not root_id:
        missing.append("ZOPALISH_GDRIVE_ROOT_ID")
    if not is_gdrive_authorized():
        missing.append("ZOPALISH_GDRIVE_AUTHORIZED=true")

    return {
        "has_oauth_refresh": has_oauth_refresh,
        "has_service_account": has_service_account,
        "has_credentials": has_oauth_refresh or has_service_account,
        "root_folder_id": root_id,
        "missing_env_vars": missing,
        "manifest_present": (PROJECT_ROOT / "docs" / "GDRIVE_SYNC_MANIFEST.json").is_file(),
    }


def get_cloud_blueprint(cloud_root: Path | None = None) -> dict[str, Any]:
    """
    Return the canonical 32-folder ZOPALISH_CLOUD blueprint, 35 Knowledge Inbox categories,
    SHA-256 manifest schema, and honest local/server Drive authorization status.
    """
    root = (cloud_root or CLOUD_ROOT).resolve()
    srv_creds = _detect_server_drive_credentials()
    authorized = is_gdrive_authorized() and bool(srv_creds["has_credentials"])

    bucket_counts: dict[str, int] = {}
    for bucket in CLOUD_BUCKETS:
        bdir = root / bucket
        if bdir.is_dir():
            bucket_counts[bucket] = sum(1 for p in bdir.rglob("*") if p.is_file())
        else:
            bucket_counts[bucket] = 0

    folders: list[dict[str, Any]] = []
    for entry in ZOPALISH_CLOUD_FOLDERS:
        local_bucket = entry["local_bucket"]
        folders.append(
            {
                "code": entry["code"],
                "local_bucket": local_bucket,
                "purpose": entry["purpose"],
                "subfolders": list(entry.get("subfolders") or []),
                "local_bucket_files": bucket_counts.get(local_bucket, 0),
                "remote_sync_state": "ready" if authorized else ("workstation_manifest_only" if srv_creds["manifest_present"] else "Not Authorized"),
            }
        )

    latest_manifest: dict[str, Any] | None = None
    manifest_path = root / "manifests" / "backup_manifest_latest.json"
    if manifest_path.is_file():
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                latest_manifest = {
                    "generated_at": raw.get("generated_at"),
                    "archive": raw.get("archive"),
                    "archive_bytes": raw.get("archive_bytes"),
                    "archive_sha256": raw.get("archive_sha256"),
                    "databases_verified": raw.get("databases_verified"),
                    "gdrive_blocked_verified": raw.get("gdrive_blocked_verified"),
                    "entry_count": len(raw.get("entries") or []),
                }
        except Exception:
            latest_manifest = None

    return {
        "root_folder": ZOPALISH_CLOUD_ROOT_NAME,
        "root_folder_id": srv_creds["root_folder_id"],
        "folder_count": len(ZOPALISH_CLOUD_FOLDERS),
        "folders": folders,
        "inbox_category_count": len(KNOWLEDGE_INBOX_CATEGORIES),
        "inbox_categories": [dict(c) for c in KNOWLEDGE_INBOX_CATEGORIES],
        "subfolder_layout": ZOPALISH_CLOUD_SUBFOLDER_LAYOUT,
        "manifest_schema": ZOPALISH_MANIFEST_SCHEMA,
        "drive_owner_email": ZOPALISH_DRIVE_OWNER_EMAIL,
        "drive_owner_masked": _mask_email(ZOPALISH_DRIVE_OWNER_EMAIL),
        "oauth_configured": bool(srv_creds["has_credentials"]),
        "gdrive_authorized": authorized,
        "monetization_enabled": is_monetization_enabled(),
        "missing_server_env_vars": srv_creds["missing_env_vars"],
        "gdrive_status": (
            "Authorized"
            if authorized
            else "Server Not Authorized (needs Render env vars: " + ", ".join(srv_creds["missing_env_vars"]) + ")"
        ),
        "latest_manifest": latest_manifest,
    }


class GoogleDriveStorageProvider(StorageProvider):
    """
    Production Google Drive REST API v3 StorageProvider gated behind BOTH
    `ZOPALISH_GDRIVE_AUTHORIZED=true` AND genuine server-side OAuth/Service-Account env vars.
    Never fabricates authorization when Render server credentials are absent.
    """
    provider_name = "google_drive"

    def _require_auth(self) -> dict[str, Any]:
        creds = _detect_server_drive_credentials()
        if not is_gdrive_authorized() or not creds["has_credentials"]:
            raise PermissionError(
                "Google Drive server access requires ZOPALISH_GDRIVE_AUTHORIZED=true and Render OAuth env vars "
                f"({', '.join(creds['missing_env_vars'])})."
            )
        return creds

    def _fetch_access_token(self) -> str:
        import httpx

        creds = self._require_auth()
        if creds["has_oauth_refresh"]:
            resp = httpx.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": os.environ["GOOGLE_DRIVE_CLIENT_ID"].strip(),
                    "client_secret": os.environ["GOOGLE_DRIVE_CLIENT_SECRET"].strip(),
                    "refresh_token": os.environ["GOOGLE_DRIVE_REFRESH_TOKEN"].strip(),
                    "grant_type": "refresh_token",
                },
                timeout=15.0,
            )
            if resp.status_code != 200:
                raise PermissionError(f"Drive OAuth refresh failed: HTTP {resp.status_code}")
            tok = str((resp.json() or {}).get("access_token") or "").strip()
            if not tok:
                raise PermissionError("Drive OAuth refresh returned empty access token.")
            return tok
        raise PermissionError("Service-account signing requires GOOGLE_DRIVE_REFRESH_TOKEN OAuth flow or PyJWT RS256 key.")

    def _ensure_folder(self, token: str, name: str, parent_id: str) -> str:
        import httpx

        headers = {"Authorization": f"Bearer {token}"}
        q = f"name = '{name}' and '{parent_id}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        r = httpx.get(
            "https://www.googleapis.com/drive/v3/files",
            params={"q": q, "fields": "files(id,name)"},
            headers=headers,
            timeout=15.0,
        )
        r.raise_for_status()
        files = r.json().get("files") or []
        if files:
            return str(files[0]["id"])
        cr = httpx.post(
            "https://www.googleapis.com/drive/v3/files",
            json={"name": name, "mimeType": "application/vnd.google-apps.folder", "parents": [parent_id]},
            headers=headers,
            timeout=15.0,
        )
        cr.raise_for_status()
        return str(cr.json()["id"])

    def _resolve_bucket_folder(self, token: str, bucket: str) -> str:
        creds = self._require_auth()
        root_id = creds["root_folder_id"] or self._ensure_folder(token, ZOPALISH_CLOUD_ROOT_NAME, "root")
        target = next((f["code"] for f in ZOPALISH_CLOUD_FOLDERS if f["local_bucket"] == bucket), "20_KNOWLEDGE_INBOX")
        return self._ensure_folder(token, target, root_id)

    def put_file(self, bucket: str, rel_path: str, src_path: Path) -> dict[str, Any]:
        import httpx

        token = self._fetch_access_token()
        folder_id = self._resolve_bucket_folder(token, bucket)
        name = Path(rel_path).name
        meta = json.dumps({"name": name, "parents": [folder_id]}).encode("utf-8")
        boundary = "zopalish_drive_boundary_v1"
        body = (
            f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode("utf-8")
            + meta
            + f"\r\n--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n".encode("utf-8")
            + src_path.read_bytes()
            + f"\r\n--{boundary}--\r\n".encode("utf-8")
        )
        resp = httpx.post(
            "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,size,md5Checksum",
            content=body,
            headers={"Authorization": f"Bearer {token}", "Content-Type": f"multipart/related; boundary={boundary}"},
            timeout=60.0,
        )
        resp.raise_for_status()
        data = resp.json()
        return {"ok": True, "provider": self.provider_name, "file": data}

    def get_file(self, bucket: str, rel_path: str, dest_path: Path) -> Path:
        import httpx

        token = self._fetch_access_token()
        folder_id = self._resolve_bucket_folder(token, bucket)
        name = Path(rel_path).name
        headers = {"Authorization": f"Bearer {token}"}
        q = f"name = '{name}' and '{folder_id}' in parents and trashed = false"
        r = httpx.get("https://www.googleapis.com/drive/v3/files", params={"q": q, "fields": "files(id,name)"}, headers=headers, timeout=15.0)
        r.raise_for_status()
        files = r.json().get("files") or []
        if not files:
            raise FileNotFoundError(f"Drive file not found: {rel_path}")
        dl = httpx.get(f"https://www.googleapis.com/drive/v3/files/{files[0]['id']}?alt=media", headers=headers, timeout=60.0)
        dl.raise_for_status()
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        dest_path.write_bytes(dl.content)
        return dest_path

    def list_files(self, bucket: str) -> list[dict[str, Any]]:
        import httpx

        token = self._fetch_access_token()
        folder_id = self._resolve_bucket_folder(token, bucket)
        r = httpx.get(
            "https://www.googleapis.com/drive/v3/files",
            params={"q": f"'{folder_id}' in parents and trashed = false", "fields": "files(id,name,size,mimeType,modifiedTime,md5Checksum)"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=15.0,
        )
        r.raise_for_status()
        return list(r.json().get("files") or [])

    def delete_file(self, bucket: str, rel_path: str) -> bool:
        self._require_auth()
        return False

    def health_status(self) -> dict[str, Any]:
        creds = _detect_server_drive_credentials()
        auth_ok = is_gdrive_authorized() and bool(creds["has_credentials"])
        return {
            "ok": auth_ok,
            "active_provider": self.provider_name,
            "gdrive_authorized": auth_ok,
            "gdrive_status": "ready" if auth_ok else "server_env_required",
            "drive_owner_email": ZOPALISH_DRIVE_OWNER_EMAIL,
            "drive_owner_masked": _mask_email(ZOPALISH_DRIVE_OWNER_EMAIL),
            "oauth_configured": bool(creds["has_credentials"]),
            "missing_server_env_vars": creds["missing_env_vars"],
            "zero_secrets": True,
        }


def get_storage_provider() -> StorageProvider:
    mode = os.environ.get("ZOPALISH_STORAGE_PROVIDER", "local").strip().lower()
    if mode == "google_drive" and is_gdrive_authorized():
        return GoogleDriveStorageProvider()
    return LocalStorageProvider()
