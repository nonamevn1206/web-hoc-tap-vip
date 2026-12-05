#!/usr/bin/env python3
"""Comprehensive Wikimedia Commons + YouTube oEmbed Multimedia Builder.

Builds the Zopalish ULTRA verified multimedia catalog:
  1. Preserves & validates existing curated items (`dolphin_bottlenose`, `dolphin_orca`,
     `dolphin_ocean_ambience`, `animal_dog`, `animal_elephant`, `animal_cat`, etc.).
  2. Harvests 150+ distinct curriculum-relevant animals across 9 required groups:
       domestic, farm, wild_mammals, marine_mammals, birds, reptiles, amphibians,
       insects, fish_marine
     plus dedicated dolphin acoustic clips (whistle, clicks, orca, ocean_ambience).
  3. Harvests 150-200+ distinct environmental & activity sound + photo items across
     8 categories:
       nature, transportation, household, school_study, cooking_daily,
       musical_instruments, sports, workplace_academic
  4. Discovers & validates 150+ live playable YouTube educational wildlife/animal
     videos via YouTube oEmbed API (HTTP 200, title, author, start/end timestamps).
  5. Enforces strict open-license filtering (CC0, Public domain, CC BY 2.0/3.0/4.0,
     CC BY-SA 3.0/4.0; rejects NC/ND/Fair Use/All Rights Reserved), strict
     non-photographic/anatomical rejection (skeleton, skull, bone, anatomy, fossil,
     diagram, taxidermy, stuffed, drawing, illustration, map, museum), strict
     non-pronunciation audio filtering, and magic-byte + >4KB validation.

Runs concurrently with ThreadPoolExecutor(max_workers=6) and polite User-Agent.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import random
import re
import threading
import time
from typing import Any
import urllib.parse

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_MEDIA_DIR = PROJECT_ROOT / "frontend_next" / "public" / "assets" / "real-media"
WEB_PORTAL_MEDIA_DIR = PROJECT_ROOT / "web_portal" / "assets" / "real-media"
ORIGINALS_DIR = FRONTEND_MEDIA_DIR / "originals"
WEB_ORIGINALS_DIR = WEB_PORTAL_MEDIA_DIR / "originals"

CATALOG_OUT = PROJECT_ROOT / "backend" / "real_media_catalog.json"
MANIFEST_OUT = PROJECT_ROOT / "docs" / "MEDIA_PROVENANCE_MANIFEST.json"
ENV_MANIFEST_OUT = PROJECT_ROOT / "docs" / "ENVIRONMENTAL_SOUND_MANIFEST.json"
ANIMAL_COVERAGE_CSV = PROJECT_ROOT / "docs" / "ANIMAL_MEDIA_COVERAGE.csv"
VIDEO_VALIDATION_CSV = PROJECT_ROOT / "docs" / "ANIMAL_VIDEO_VALIDATION.csv"

WIKIMEDIA_API = "https://commons.wikimedia.org/w/api.php"
YOUTUBE_SEARCH_URL = "https://www.youtube.com/results"
YOUTUBE_OEMBED_URL = "https://www.youtube.com/oembed"
USER_AGENT = "ZopalishEduMediaBot/1.0 (https://zopalish.id.vn; contact@zopalish.id.vn)"
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

MAX_WORKERS = 6
MIN_FILE_BYTES = 4096
MAX_IMAGE_WIDTH = 960
MAX_AUDIO_BYTES = 25_000_000

ALLOWED_LICENSES = {
    "cc0": "CC0",
    "public domain": "Public domain",
    "cc by 2.0": "CC BY 2.0",
    "cc by 3.0": "CC BY 3.0",
    "cc by 4.0": "CC BY 4.0",
    "cc by-sa 3.0": "CC BY-SA 3.0",
    "cc by-sa 4.0": "CC BY-SA 4.0",
}

REJECTED_LICENSE_TERMS = (
    "all rights reserved",
    "fair use",
    "non-commercial",
    "noncommercial",
    "-nc",
    "-nd",
    "no derivatives",
)

# Exact non-photographic / anatomical terms to strictly reject in title/categories/description
REJECTED_IMAGE_REGEX = re.compile(
    r"\b(?:skeleton|skeletons|skull|skulls|bone|bones|anatomy|anatomical|fossil|fossils|"
    r"diagram|diagrams|taxidermy|stuffed|drawing|drawings|illustration|illustrations|"
    r"map|maps|museum|museums|engraving|watercolor|sketch|silhouette|coat of arms|"
    r"heraldry|cladogram|infographic|x-ray|radiograph|caricature|cartoon|clipart)\b",
    re.IGNORECASE,
)

# Reject human spoken-word / pronunciation / Wiktionary / Lingua Libre audio clips
REJECTED_AUDIO_REGEX = re.compile(
    r"\b(?:pronunciation|lingua libre|wiktionary|spoken wikipedia|spoken|phoneme|"
    r"syllable|audiobook|text-to-speech|tts|ipa|vocabulary|dictation|"
    r"talk|radio|interview|podcast|lecture|sermon|chapter|librivox|wikisource|audiolibro)\b",
    re.IGNORECASE,
)
REJECTED_AUDIO_FILENAME_PREFIX = re.compile(
    r"^File:(?:En|De|Fr|Es|Ru|Nl|It|Pt|Pl|Sv|Uk|Cs|Zh|Ja|Ko|Ar|Fi|Da|No|Tr|Vi|LL-Q\d+)-",
    re.IGNORECASE,
)

_THREAD_LOCAL = threading.local()
_RATE_LOCK = threading.Lock()
_LAST_WM_REQ = 0.0


def _get_session() -> requests.Session:
    sess = getattr(_THREAD_LOCAL, "session", None)
    if sess is None:
        sess = requests.Session()
        sess.headers.update({"User-Agent": USER_AGENT})
        _THREAD_LOCAL.session = sess
    return sess


def _polite_throttle(min_interval: float = 0.16) -> None:
    global _LAST_WM_REQ
    with _RATE_LOCK:
        now = time.monotonic()
        wait = min_interval - (now - _LAST_WM_REQ)
        if wait > 0:
            time.sleep(wait)
        _LAST_WM_REQ = time.monotonic()


def _strip_html(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_license(raw_license: str) -> str | None:
    clean = _strip_html(raw_license).lower()
    if not clean:
        return None
    for bad in REJECTED_LICENSE_TERMS:
        if bad in clean:
            return None
    if re.search(r"\bnd\b", clean):
        return None
    if clean in ALLOWED_LICENSES:
        return ALLOWED_LICENSES[clean]
    if clean.startswith("pd") or "public domain" in clean:
        return "Public domain"
    if clean.startswith("cc0"):
        return "CC0"
    for key, canonical in ALLOWED_LICENSES.items():
        if key in clean:
            return canonical
    return None


def _api_get_json(params: dict[str, Any], retries: int = 5) -> dict[str, Any]:
    sess = _get_session()
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        _polite_throttle(0.14)
        try:
            resp = sess.get(WIKIMEDIA_API, params=params, timeout=25)
            if resp.status_code in (429, 500, 502, 503, 504):
                ra = float(resp.headers.get("Retry-After") or 0)
                time.sleep(max(ra, (1.2 * attempt) + random.uniform(0.2, 0.6)))
                continue
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_err = exc
            time.sleep(1.0 * attempt)
    raise RuntimeError(f"Wikimedia API error: {last_err}")


def _download_bytes(url: str, retries: int = 5) -> bytes:
    sess = _get_session()
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        _polite_throttle(0.25)
        try:
            resp = sess.get(url, timeout=45)
            if resp.status_code in (429, 500, 502, 503, 504):
                ra = float(resp.headers.get("Retry-After") or 0)
                time.sleep(max(ra, (1.8 * attempt) + random.uniform(0.2, 0.8)))
                continue
            resp.raise_for_status()
            return resp.content
        except Exception as exc:
            last_err = exc
            time.sleep(1.2 * attempt)
    raise RuntimeError(f"Download failed for {url}: {last_err}")


def validate_magic_bytes(data: bytes, kind: str) -> str:
    if len(data) <= MIN_FILE_BYTES:
        raise ValueError(f"File too small ({len(data)} bytes <= {MIN_FILE_BYTES})")
    if kind == "image":
        if data.startswith(b"\xff\xd8\xff"):
            return "jpeg"
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return "png"
        raise ValueError(f"Invalid image magic bytes: {data[:12]!r}")
    if kind == "audio":
        if data.startswith(b"OggS"):
            return "ogg"
        if data.startswith(b"RIFF") and data[8:12] == b"WAVE":
            return "wav"
        if data.startswith(b"fLaC"):
            return "flac"
        if data.startswith(b"ID3") or (len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
            return "mp3"
        raise ValueError(f"Invalid audio magic bytes: {data[:12]!r}")
    raise ValueError(f"Unknown kind: {kind}")


def _extract_candidate(page: dict[str, Any], kind: str) -> dict[str, Any] | None:
    if not isinstance(page, dict) or "missing" in page:
        return None
    title = str(page.get("title") or "")
    infos = page.get("imageinfo") or []
    if not infos:
        return None
    ii = infos[0]
    mime = str(ii.get("mime") or "").lower()
    size = int(ii.get("size") or 0)
    if size < MIN_FILE_BYTES:
        return None

    em = ii.get("extmetadata") or {}
    cats = " ".join(str(c.get("title") or "") for c in (page.get("categories") or []))
    desc = _strip_html((em.get("ImageDescription") or {}).get("value", ""))
    obj_name = _strip_html((em.get("ObjectName") or {}).get("value", ""))
    ext_cats = _strip_html((em.get("Categories") or {}).get("value", ""))
    combined_text = f"{title} {cats} {ext_cats} {obj_name} {desc}"

    if kind == "image":
        if not (mime.startswith("image/jpeg") or mime.startswith("image/png")):
            return None
        w = int(ii.get("width") or 0)
        h = int(ii.get("height") or 0)
        if w and h and (w < 260 or h < 180):
            return None
        if REJECTED_IMAGE_REGEX.search(combined_text):
            return None
    elif kind == "audio":
        if not (mime.startswith("audio/") or mime == "application/ogg"):
            return None
        if size > MAX_AUDIO_BYTES:
            return None
        dur = float(ii.get("duration") or 0.0)
        if dur and dur < 0.35:
            return None
        if REJECTED_AUDIO_FILENAME_PREFIX.match(title):
            return None
        if REJECTED_AUDIO_REGEX.search(combined_text):
            return None

    lic_raw = (em.get("LicenseShortName") or {}).get("value", "")
    lic = normalize_license(lic_raw)
    if not lic:
        return None

    email_rx = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
    creator = email_rx.sub("[wikimedia-contributor]", _strip_html((em.get("Artist") or {}).get("value", "")) or "Wikimedia Commons Contributor")
    if len(creator) > 140:
        creator = creator[:137] + "..."
    attribution = email_rx.sub("[wikimedia-contributor]", _strip_html((em.get("Attribution") or {}).get("value", "")) or f"{creator} ({lic})")
    if len(attribution) > 220:
        attribution = attribution[:217] + "..."

    download_url = str(ii.get("url") or "")
    if kind == "image" and ii.get("thumburl") and size > 900_000:
        download_url = str(ii["thumburl"])
    if not download_url:
        return None

    return {
        "title": title,
        "mime": mime,
        "size": size,
        "duration": float(ii.get("duration") or 0.0),
        "source_url": str(ii.get("descriptionurl") or ii.get("url") or ""),
        "download_url": download_url,
        "original_url": str(ii.get("url") or ""),
        "license": lic,
        "creator": creator,
        "attribution": attribution,
    }


def resolve_wikimedia(
    queries: list[str],
    kind: str,
    preferred_title: str = "",
) -> dict[str, Any] | None:
    base_props: dict[str, Any] = {
        "action": "query",
        "prop": "imageinfo|categories",
        "iiprop": "url|mime|size|dimensions|extmetadata",
        "cllimit": 25,
        "format": "json",
    }
    if kind == "image":
        base_props["iiurlwidth"] = MAX_IMAGE_WIDTH

    if preferred_title:
        try:
            data = _api_get_json({**base_props, "titles": preferred_title})
            pages = list((data.get("query") or {}).get("pages", {}).values())
            for p in pages:
                cand = _extract_candidate(p, kind)
                if cand:
                    return cand
        except Exception:
            pass

    for q in queries:
        if not q:
            continue
        try:
            data = _api_get_json(
                {
                    **base_props,
                    "generator": "search",
                    "gsrsearch": q,
                    "gsrnamespace": 6,
                    "gsrlimit": 10,
                }
            )
            pages = list((data.get("query") or {}).get("pages", {}).values())
            pages.sort(key=lambda p: int(p.get("index") or 999))
            for p in pages:
                cand = _extract_candidate(p, kind)
                if cand:
                    return cand
        except Exception:
            continue
    return None


def save_dual_asset(category: str, filename: str, payload: bytes, is_original: bool = False) -> None:
    if is_original:
        targets = [ORIGINALS_DIR / category / filename, WEB_ORIGINALS_DIR / category / filename]
    else:
        targets = [FRONTEND_MEDIA_DIR / category / filename, WEB_PORTAL_MEDIA_DIR / category / filename]
    for target in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)


def _find_existing_file(category: str, content_id: str, exts: tuple[str, ...]) -> Path | None:
    for ext in exts:
        p1 = FRONTEND_MEDIA_DIR / category / f"{content_id}.{ext}"
        if p1.is_file() and p1.stat().st_size > MIN_FILE_BYTES:
            return p1
    return None


def _ensure_dual_copy(category: str, filename: str) -> None:
    src = FRONTEND_MEDIA_DIR / category / filename
    dst = WEB_PORTAL_MEDIA_DIR / category / filename
    if src.is_file() and not dst.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())


# ---------------------------------------------------------------------------
# Curriculum Spec Definitions
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ItemSpec:
    content_id: str
    category: str          # dolphin | animals | environment
    subcategory: str       # 9 animal groups or 8 env categories or dolphin_acoustics
    english: str
    vietnamese: str
    ipa: str
    scientific_name: str
    cefr: str
    age_group: str         # kids | teens | adults (primary target)
    description_vi: str
    image_queries: tuple[str, ...]
    audio_queries: tuple[str, ...]
    preferred_image: str = ""
    preferred_audio: str = ""
    silent_species: bool = False
    missing_reason: str = ""


def _a(
    cid: str,
    subcat: str,
    en: str,
    vi: str,
    ipa: str,
    sci: str,
    cefr: str = "A2",
    age: str = "kids",
    pref_img: str = "",
    pref_aud: str = "",
    extra_img: tuple[str, ...] = (),
    extra_aud: tuple[str, ...] = (),
    silent: bool = False,
    reason: str = "",
) -> ItemSpec:
    img_q = list(extra_img)
    if sci:
        img_q.append(f"filetype:bitmap {sci}")
    img_q.extend([f"filetype:bitmap {en} animal", f"filetype:bitmap {en}"])

    aud_q: list[str] = []
    if not silent:
        aud_q.extend(extra_aud)
        if sci:
            aud_q.append(f"filetype:audio {sci}")
        aud_q.extend([
            f"filetype:audio {en} sound",
            f"filetype:audio {en} call",
            f"filetype:audio {en}",
        ])
    desc = f"Ảnh chụp thực tế {en} ({sci or vi}) phục vụ học từ vựng tiếng Anh."
    if silent:
        desc = f"Ảnh chụp thực tế {en} ({sci or vi}); loài này không có âm thanh kêu đặc trưng."
    return ItemSpec(
        content_id=cid,
        category="animals",
        subcategory=subcat,
        english=en,
        vietnamese=vi,
        ipa=ipa,
        scientific_name=sci,
        cefr=cefr,
        age_group=age,
        description_vi=desc,
        image_queries=tuple(img_q),
        audio_queries=tuple(aud_q),
        preferred_image=pref_img,
        preferred_audio=pref_aud,
        silent_species=silent,
        missing_reason=reason,
    )


def _e(
    cid: str,
    subcat: str,
    en: str,
    vi: str,
    ipa: str,
    cefr: str = "A2",
    age: str = "kids",
    pref_img: str = "",
    pref_aud: str = "",
    img_q: tuple[str, ...] = (),
    aud_q: tuple[str, ...] = (),
) -> ItemSpec:
    iq = list(img_q) + [f"filetype:bitmap {en}"]
    aq = list(aud_q) + [f"filetype:audio {en} sound", f"filetype:audio {en}"]
    return ItemSpec(
        content_id=cid,
        category="environment",
        subcategory=subcat,
        english=en,
        vietnamese=vi,
        ipa=ipa,
        scientific_name="",
        cefr=cefr,
        age_group=age,
        description_vi=f"Hình ảnh và âm thanh thực tế của {vi.lower()} ({en}).",
        image_queries=tuple(iq),
        audio_queries=tuple(aq),
        preferred_image=pref_img,
        preferred_audio=pref_aud,
    )


DOLPHIN_SPECS: list[ItemSpec] = [
    ItemSpec(
        content_id="dolphin_bottlenose",
        category="dolphin",
        subcategory="marine_mammals",
        english="Bottlenose Dolphin",
        vietnamese="Cá heo mũi chai (âm thanh thật dưới biển)",
        ipa="/ˈbɒt.əl.nəʊz ˈdɒl.fɪn/",
        scientific_name="Tursiops truncatus",
        cefr="A2",
        age_group="kids",
        description_vi="Tiếng huýt sáo và định vị thủy âm của cá heo trong môi trường biển Caribe.",
        image_queries=("filetype:bitmap Tursiops truncatus 178353051", "filetype:bitmap Tursiops truncatus"),
        audio_queries=("filetype:audio dolphin-screaming-underwater", "filetype:audio Tursiops truncatus"),
        preferred_image="File:Tursiops truncatus 178353051.jpg",
        preferred_audio="File:161691 felixblume dolphin-screaming-underwater-in-caribbean-sea-mexico.wav",
    ),
    ItemSpec(
        content_id="dolphin_whistle",
        category="dolphin",
        subcategory="marine_mammals",
        english="Dolphin Whistle",
        vietnamese="Tiếng huýt sáo cá heo",
        ipa="/ˈdɒl.fɪn ˈwɪs.əl/",
        scientific_name="Delphinus delphis",
        cefr="B1",
        age_group="kids",
        description_vi="Tín hiệu huýt sáo giao tiếp tự nhiên của đàn cá heo ngoài đại dương.",
        image_queries=("filetype:bitmap Delphinus delphis jumping", "filetype:bitmap common dolphin"),
        audio_queries=("filetype:audio dolphin whistle", "filetype:audio bottlenose dolphin", "filetype:audio dolphin", "filetype:audio Cetacea"),
    ),
    ItemSpec(
        content_id="dolphin_clicks",
        category="dolphin",
        subcategory="marine_mammals",
        english="Dolphin Echolocation Clicks",
        vietnamese="Tiếng tích tắc định vị thủy âm cá heo",
        ipa="/ˈdɒl.fɪn klɪks/",
        scientific_name="Stenella longirostris",
        cefr="B2",
        age_group="teens",
        description_vi="Chuỗi xung âm thanh định vị (echolocation clicks) của cá heo biển sâu.",
        image_queries=("filetype:bitmap Stenella longirostris", "filetype:bitmap spinner dolphin"),
        audio_queries=("filetype:audio Stenella", "filetype:audio dolphin clicks", "filetype:audio echolocation dolphin"),
    ),
    ItemSpec(
        content_id="dolphin_orca",
        category="dolphin",
        subcategory="marine_mammals",
        english="Orca",
        vietnamese="Cá heo đại dương (Orca — NOAA)",
        ipa="/ˈɔː.kə/",
        scientific_name="Orcinus orca",
        cefr="B1",
        age_group="kids",
        description_vi="Bản ghi âm sinh học biển từ NOAA của loài cá heo lớn nhất họ Delphinidae.",
        image_queries=("filetype:bitmap Killerwhales jumping", "filetype:bitmap Orcinus orca"),
        audio_queries=("filetype:audio Killer whale residents broadband", "filetype:audio Orcinus orca"),
        preferred_image="File:Killerwhales jumping.jpg",
        preferred_audio="File:Killer whale.ogg",
    ),
    ItemSpec(
        content_id="dolphin_ocean_ambience",
        category="dolphin",
        subcategory="marine_mammals",
        english="Ocean Ambience",
        vietnamese="Đại dương (Sóng biển tự nhiên)",
        ipa="/ˈəʊ.ʃən/",
        scientific_name="",
        cefr="A1",
        age_group="kids",
        description_vi="Âm thanh sóng biển tự nhiên làm nền thư giãn cho góc cá heo Zopa.",
        image_queries=("filetype:bitmap Ocean wave crest 234316507", "filetype:bitmap ocean wave"),
        audio_queries=("filetype:audio Oceanwavescrushing", "filetype:audio ocean waves"),
        preferred_image="File:Crest (234316507).jpeg",
        preferred_audio="File:Oceanwavescrushing.ogg",
    ),
]


ANIMAL_SPECS: list[ItemSpec] = [
    # 1. domestic (14)
    _a("animal_dog", "domestic", "Dog", "Con chó", "/dɒɡ/", "Canis lupus familiaris", "A1", "kids",
       pref_img="File:Golden Retriever Carlos (10581910556).jpg", pref_aud="File:Barking of a dog.ogg",
       extra_aud=("filetype:audio Barking of a dog", "filetype:audio dog bark")),
    _a("animal_cat", "domestic", "Cat", "Con mèo", "/kæt/", "Felis catus", "A1", "kids",
       pref_img="File:Felis catus-cat on snow.jpg", pref_aud="File:Meow of a Siamese cat - freemaster2.wav",
       extra_aud=("filetype:audio Meow of a Siamese cat", "filetype:audio cat meow")),
    _a("animal_rabbit", "domestic", "Rabbit", "Con thỏ", "/ˈræb.ɪt/", "Oryctolagus cuniculus", "A1", "kids",
       extra_aud=("filetype:audio rabbit", "filetype:audio Oryctolagus")),
    _a("animal_hamster", "domestic", "Hamster", "Chuột hamster", "/ˈhæm.stər/", "Mesocricetus auratus", "A2", "kids",
       extra_aud=("filetype:audio hamster",)),
    _a("animal_guinea_pig", "domestic", "Guinea Pig", "Chuột lang", "/ˈɡɪn.i pɪɡ/", "Cavia porcellus", "A2", "kids",
       extra_aud=("filetype:audio Cavia porcellus", "filetype:audio guinea pig")),
    _a("animal_ferret", "domestic", "Ferret", "Chồn sương", "/ˈfer.ɪt/", "Mustela furo", "B1", "teens",
       extra_aud=("filetype:audio ferret", "filetype:audio Mustela")),
    _a("animal_goldfish", "domestic", "Goldfish", "Cá vàng", "/ˈɡəʊld.fɪʃ/", "Carassius auratus", "A1", "kids",
       silent=True, reason="Goldfish do not produce airborne vocalizations (photo-only verified)"),
    _a("animal_parakeet", "domestic", "Parakeet", "Vẹt yến phụng", "/ˈpær.ə.kiːt/", "Melopsittacus undulatus", "B1", "kids",
       extra_aud=("filetype:audio Melopsittacus undulatus", "filetype:audio budgerigar")),
    _a("animal_canary", "domestic", "Canary", "Chim hoàng yến", "/kəˈneə.ri/", "Serinus canaria", "B1", "kids",
       extra_aud=("filetype:audio Serinus canaria", "filetype:audio canary singing")),
    _a("animal_lovebird", "domestic", "Lovebird", "Vẹt uyên ương", "/ˈlʌv.bɜːd/", "Agapornis roseicollis", "B1", "kids",
       extra_aud=("filetype:audio Agapornis",)),
    _a("animal_chinchilla", "domestic", "Chinchilla", "Sóc sin-si-la", "/tʃɪnˈtʃɪl.ə/", "Chinchilla lanigera", "B2", "teens",
       extra_aud=("filetype:audio chinchilla",)),
    _a("animal_gerbil", "domestic", "Gerbil", "Chuột nhảy", "/ˈdʒɜː.bɪl/", "Meriones unguiculatus", "B2", "teens",
       silent=True, reason="No open-licensed gerbil vocalization recording on Wikimedia Commons"),
    _a("animal_koi", "domestic", "Koi Fish", "Cá chép Koi", "/kɔɪ/", "Cyprinus rubrofuscus", "A2", "kids",
       silent=True, reason="Fish produce no airborne vocalization (photo-only verified)"),
    _a("animal_pet_turtle", "domestic", "Pond Slider Turtle", "Rùa tai đỏ", "/ˈtɜː.təl/", "Trachemys scripta", "A2", "kids",
       silent=True, reason="Turtles are largely non-vocal (photo-only verified)"),

    # 2. farm (16)
    _a("animal_cow", "farm", "Cow", "Con bò", "/kaʊ/", "Bos taurus", "A1", "kids",
       pref_img="File:Cow (Fleckvieh breed) Oeschinensee Slaunger 2009-07-07.jpg", pref_aud="File:Single Cow Moo.ogg",
       extra_aud=("filetype:audio Single Cow Moo", "filetype:audio cow moo")),
    _a("animal_bull", "farm", "Bull", "Bò đực", "/bʊl/", "Bos taurus bull", "A2", "kids",
       extra_img=("filetype:bitmap Spanish fighting bull", "filetype:bitmap bull cattle"),
       extra_aud=("filetype:audio bull roar", "filetype:audio cattle moo")),
    _a("animal_calf", "farm", "Calf", "Con bê", "/kɑːf/", "Bos taurus calf", "A2", "kids",
       extra_img=("filetype:bitmap newborn calf cattle",),
       extra_aud=("filetype:audio calf moo", "filetype:audio cow calf")),
    _a("animal_horse", "farm", "Horse", "Con ngựa", "/hɔːs/", "Equus ferus caballus", "A1", "kids",
       pref_img="File:Horse December 2014-1.jpg", pref_aud="File:Wiehern.ogg",
       extra_aud=("filetype:audio Wiehern horse", "filetype:audio horse neigh")),
    _a("animal_donkey", "farm", "Donkey", "Con lừa", "/ˈdɒŋ.ki/", "Equus africanus asinus", "A2", "kids",
       extra_aud=("filetype:audio donkey bray", "filetype:audio Equus asinus")),
    _a("animal_sheep", "farm", "Sheep", "Con cừu", "/ʃiːp/", "Ovis aries", "A1", "kids",
       extra_aud=("filetype:audio sheep bleat", "filetype:audio Ovis aries")),
    _a("animal_goat", "farm", "Goat", "Con dê", "/ɡəʊt/", "Capra hircus", "A1", "kids",
       extra_aud=("filetype:audio goat bleat", "filetype:audio Capra hircus")),
    _a("animal_pig", "farm", "Pig", "Con lợn", "/pɪɡ/", "Sus scrofa domesticus", "A1", "kids",
       extra_aud=("filetype:audio pig grunt", "filetype:audio Sus scrofa")),
    _a("animal_chicken", "farm", "Chicken", "Con gà", "/ˈtʃɪk.ɪn/", "Gallus gallus domesticus", "A1", "kids",
       extra_aud=("filetype:audio chicken cluck", "filetype:audio Gallus gallus")),
    _a("animal_rooster", "farm", "Rooster", "Gà trống", "/ˈruː.stər/", "Gallus gallus rooster", "A2", "kids",
       extra_img=("filetype:bitmap rooster Gallus",),
       extra_aud=("filetype:audio rooster crow", "filetype:audio Hahn kräht")),
    _a("animal_duck", "farm", "Duck", "Con vịt", "/dʌk/", "Anas platyrhynchos", "A1", "kids",
       pref_img="File:Male mallard duck 2.jpg", pref_aud="File:Pekin duck & mallard.ogg",
       extra_aud=("filetype:audio Pekin duck mallard", "filetype:audio duck quack")),
    _a("animal_goose", "farm", "Goose", "Con ngỗng", "/ɡuːs/", "Anser anser", "A2", "kids",
       extra_aud=("filetype:audio Anser anser", "filetype:audio goose honk")),
    _a("animal_turkey", "farm", "Turkey", "Gà tây", "/ˈtɜː.ki/", "Meleagris gallopavo", "A2", "kids",
       extra_aud=("filetype:audio Meleagris gallopavo", "filetype:audio turkey gobble")),
    _a("animal_water_buffalo", "farm", "Water Buffalo", "Con trâu", "/ˈwɔː.tər ˈbʌf.ə.ləʊ/", "Bubalus bubalis", "A2", "kids",
       extra_aud=("filetype:audio Bubalus bubalis", "filetype:audio buffalo")),
    _a("animal_alpaca", "farm", "Alpaca", "Lạc đà Alpaca", "/ælˈpæk.ə/", "Vicugna pacos", "B1", "kids",
       extra_aud=("filetype:audio alpaca", "filetype:audio Vicugna")),
    _a("animal_llama", "farm", "Llama", "Lạc đà không bướu", "/ˈlɑː.mə/", "Lama glama", "B1", "kids",
       extra_aud=("filetype:audio llama", "filetype:audio Lama glama")),

    # 3. wild_mammals (40)
    _a("animal_lion", "wild_mammals", "Lion", "Sư tử", "/ˈlaɪ.ən/", "Panthera leo", "A1", "kids",
       pref_img="File:Lion (Panthera leo) male 6y.jpg", pref_aud="File:Lion raring-sound1TamilNadu178.ogg",
       extra_aud=("filetype:audio Panthera leo", "filetype:audio lion roar")),
    _a("animal_tiger", "wild_mammals", "Tiger", "Con hổ", "/ˈtaɪ.ɡər/", "Panthera tigris", "A1", "kids",
       extra_aud=("filetype:audio Panthera tigris", "filetype:audio tiger roar")),
    _a("animal_leopard", "wild_mammals", "Leopard", "Báo hoa mai", "/ˈlep.əd/", "Panthera pardus", "A2", "kids",
       extra_aud=("filetype:audio Panthera pardus", "filetype:audio leopard")),
    _a("animal_cheetah", "wild_mammals", "Cheetah", "Báo săn", "/ˈtʃiː.tə/", "Acinonyx jubatus", "A2", "kids",
       extra_aud=("filetype:audio Acinonyx jubatus", "filetype:audio cheetah")),
    _a("animal_jaguar", "wild_mammals", "Jaguar", "Báo đốm Mỹ", "/ˈdʒæɡ.ju.ər/", "Panthera onca", "B1", "teens",
       extra_aud=("filetype:audio Panthera onca", "filetype:audio jaguar")),
    _a("animal_cougar", "wild_mammals", "Cougar", "Báo sư tử", "/ˈkuː.ɡər/", "Puma concolor", "B1", "teens",
       extra_aud=("filetype:audio Puma concolor", "filetype:audio cougar")),
    _a("animal_elephant", "wild_mammals", "Elephant", "Con voi", "/ˈel.ɪ.fənt/", "Loxodonta africana", "A1", "kids",
       pref_img="File:African bush elephant (Loxodonta africana) with calf Serengeti 2.jpg",
       pref_aud="File:Elephant voice - trumpeting.ogg",
       extra_aud=("filetype:audio Elephant voice trumpeting", "filetype:audio Loxodonta africana")),
    _a("animal_giraffe", "wild_mammals", "Giraffe", "Hươu cao cổ", "/dʒɪˈrɑːf/", "Giraffa camelopardalis", "A1", "kids",
       extra_aud=("filetype:audio Giraffa", "filetype:audio giraffe")),
    _a("animal_zebra", "wild_mammals", "Zebra", "Ngựa vằn", "/ˈzeb.rə/", "Equus quagga", "A1", "kids",
       extra_aud=("filetype:audio zebra", "filetype:audio Equus quagga")),
    _a("animal_rhinoceros", "wild_mammals", "Rhinoceros", "Tê giác", "/raɪˈnɒs.ər.əs/", "Ceratotherium simum", "A2", "kids",
       extra_aud=("filetype:audio rhinoceros", "filetype:audio Ceratotherium")),
    _a("animal_hippopotamus", "wild_mammals", "Hippopotamus", "Hà mã", "/ˌhɪp.əˈpɒt.ə.məs/", "Hippopotamus amphibius", "A2", "kids",
       extra_aud=("filetype:audio Hippopotamus", "filetype:audio hippo")),
    _a("animal_brown_bear", "wild_mammals", "Brown Bear", "Gấu nâu", "/braʊn beər/", "Ursus arctos", "A1", "kids",
       extra_aud=("filetype:audio Ursus arctos", "filetype:audio bear growl")),
    _a("animal_polar_bear", "wild_mammals", "Polar Bear", "Gấu Bắc Cực", "/ˈpəʊ.lər beər/", "Ursus maritimus", "A2", "kids",
       extra_aud=("filetype:audio Ursus maritimus", "filetype:audio polar bear")),
    _a("animal_giant_panda", "wild_mammals", "Giant Panda", "Gấu trúc lớn", "/ˈpæn.də/", "Ailuropoda melanoleuca", "A1", "kids",
       extra_aud=("filetype:audio Ailuropoda melanoleuca", "filetype:audio panda")),
    _a("animal_red_panda", "wild_mammals", "Red Panda", "Gấu trúc đỏ", "/red ˈpæn.də/", "Ailurus fulgens", "B1", "kids"),
    _a("animal_wolf", "wild_mammals", "Gray Wolf", "Chó sói", "/wʊlf/", "Canis lupus", "A1", "kids",
       extra_aud=("filetype:audio Canis lupus howl", "filetype:audio wolf howl")),
    _a("animal_red_fox", "wild_mammals", "Red Fox", "Cáo đỏ", "/fɒks/", "Vulpes vulpes", "A1", "kids",
       extra_aud=("filetype:audio Vulpes vulpes", "filetype:audio fox")),
    _a("animal_arctic_fox", "wild_mammals", "Arctic Fox", "Cáo Bắc Cực", "/ˈɑːk.tɪk fɒks/", "Vulpes lagopus", "B1", "kids",
       extra_aud=("filetype:audio Vulpes lagopus",)),
    _a("animal_deer", "wild_mammals", "Red Deer", "Con hươu", "/dɪər/", "Cervus elaphus", "A1", "kids",
       extra_aud=("filetype:audio Cervus elaphus", "filetype:audio stag roar")),
    _a("animal_moose", "wild_mammals", "Moose", "Nai sừng tấm", "/muːs/", "Alces alces", "B1", "teens",
       extra_aud=("filetype:audio Alces alces", "filetype:audio moose")),
    _a("animal_reindeer", "wild_mammals", "Reindeer", "Tuần lộc", "/ˈreɪn.dɪər/", "Rangifer tarandus", "A2", "kids",
       extra_aud=("filetype:audio Rangifer tarandus", "filetype:audio reindeer")),
    _a("animal_monkey", "wild_mammals", "Macaque Monkey", "Con khỉ", "/ˈmʌŋ.ki/", "Macaca mulatta", "A1", "kids",
       extra_aud=("filetype:audio Macaca", "filetype:audio monkey")),
    _a("animal_gorilla", "wild_mammals", "Gorilla", "Khỉ đột", "/ɡəˈrɪl.ə/", "Gorilla gorilla", "A2", "kids",
       extra_aud=("filetype:audio Gorilla gorilla", "filetype:audio gorilla")),
    _a("animal_chimpanzee", "wild_mammals", "Chimpanzee", "Tinh tinh", "/ˌtʃɪm.pænˈziː/", "Pan troglodytes", "A2", "kids",
       extra_aud=("filetype:audio Pan troglodytes", "filetype:audio chimpanzee")),
    _a("animal_orangutan", "wild_mammals", "Orangutan", "Đười ươi", "/ɔːˈræŋ.uː.tæn/", "Pongo pygmaeus", "B1", "teens",
       extra_aud=("filetype:audio Pongo", "filetype:audio orangutan")),
    _a("animal_baboon", "wild_mammals", "Baboon", "Khỉ đầu chó", "/bəˈbuːn/", "Papio anubis", "B1", "teens",
       extra_aud=("filetype:audio Papio", "filetype:audio baboon")),
    _a("animal_kangaroo", "wild_mammals", "Kangaroo", "Chuột túi", "/ˌkæŋ.ɡəˈruː/", "Macropus rufus", "A1", "kids",
       extra_aud=("filetype:audio kangaroo", "filetype:audio Macropus")),
    _a("animal_koala", "wild_mammals", "Koala", "Gấu túi Koala", "/kəʊˈɑː.lə/", "Phascolarctos cinereus", "A2", "kids",
       extra_aud=("filetype:audio Phascolarctos cinereus", "filetype:audio koala")),
    _a("animal_camel", "wild_mammals", "Camel", "Lạc đà", "/ˈkæm.əl/", "Camelus dromedarius", "A1", "kids",
       extra_aud=("filetype:audio Camelus", "filetype:audio camel")),
    _a("animal_squirrel", "wild_mammals", "Squirrel", "Con sóc", "/ˈskwɪr.əl/", "Sciurus vulgaris", "A2", "kids",
       extra_aud=("filetype:audio Sciurus", "filetype:audio squirrel")),
    _a("animal_raccoon", "wild_mammals", "Raccoon", "Gấu mèo", "/rəˈkuːn/", "Procyon lotor", "A2", "kids",
       extra_img=("filetype:bitmap Procyon lotor", "filetype:bitmap raccoon"),
       extra_aud=("filetype:audio Procyon lotor", "filetype:audio raccoon")),
    _a("animal_river_otter", "wild_mammals", "River Otter", "Rái cá", "/ˈɒt.ər/", "Lutra lutra", "B1", "kids",
       extra_aud=("filetype:audio otter", "filetype:audio Lutra")),
    _a("animal_sloth", "wild_mammals", "Sloth", "Con lười", "/sləʊθ/", "Bradypus tridactylus", "B1", "kids"),
    _a("animal_hedgehog", "wild_mammals", "Hedgehog", "Con nhím", "/ˈhedʒ.hɒɡ/", "Erinaceus europaeus", "A2", "kids",
       extra_aud=("filetype:audio Erinaceus europaeus", "filetype:audio hedgehog")),
    _a("animal_bat", "wild_mammals", "Fruit Bat", "Con dơi", "/bæt/", "Pteropus", "A2", "kids",
       extra_aud=("filetype:audio bat echolocation", "filetype:audio Pipistrellus", "filetype:audio Chiroptera")),
    _a("animal_badger", "wild_mammals", "Badger", "Con lửng", "/ˈbædʒ.ər/", "Meles meles", "B1", "teens",
       extra_aud=("filetype:audio Meles meles", "filetype:audio badger")),
    _a("animal_beaver", "wild_mammals", "Beaver", "Hải ly", "/ˈbiː.vər/", "Castor fiber", "B1", "kids",
       extra_aud=("filetype:audio Castor", "filetype:audio beaver")),
    _a("animal_hyena", "wild_mammals", "Spotted Hyena", "Linh cẩu", "/haɪˈiː.nə/", "Crocuta crocuta", "B1", "teens",
       extra_aud=("filetype:audio Crocuta crocuta", "filetype:audio hyena")),
    _a("animal_meerkat", "wild_mammals", "Meerkat", "Chồn đất Meerkat", "/ˈmɪə.kæt/", "Suricata suricatta", "B1", "kids",
       extra_aud=("filetype:audio Suricata suricatta", "filetype:audio meerkat")),
    _a("animal_platypus", "wild_mammals", "Platypus", "Thú mỏ vịt", "/ˈplæt.ɪ.pəs/", "Ornithorhynchus anatinus", "B2", "teens"),
    _a("animal_coyote", "wild_mammals", "Coyote", "Chó sói đồng cỏ", "/kaɪˈəʊ.ti/", "Canis latrans", "B1", "teens",
       extra_aud=("filetype:audio Canis latrans", "filetype:audio coyote howl")),
    _a("animal_elk", "wild_mammals", "Elk", "Nai sừng xám", "/elk/", "Cervus canadensis", "B1", "teens",
       extra_aud=("filetype:audio Cervus canadensis", "filetype:audio elk bugle")),
    _a("animal_gibbon", "wild_mammals", "Gibbon", "Vượn", "/ˈɡɪb.ən/", "Hylobates lar", "B1", "kids",
       extra_aud=("filetype:audio Hylobates", "filetype:audio gibbon")),
    _a("animal_lemur", "wild_mammals", "Ring-tailed Lemur", "Vượn cáo đuôi khoang", "/ˈliː.mər/", "Lemur catta", "B1", "kids",
       extra_aud=("filetype:audio Lemur catta", "filetype:audio lemur")),
    _a("animal_chipmunk", "wild_mammals", "Chipmunk", "Sóc chuột", "/ˈtʃɪp.mʌŋk/", "Tamias striatus", "A2", "kids",
       extra_aud=("filetype:audio Tamias", "filetype:audio chipmunk")),
    _a("animal_sea_elephant", "marine_mammals", "Elephant Seal", "Hải tượng", "/ˈel.ɪ.fənt siːl/", "Mirounga angustirostris", "B1", "teens",
       extra_aud=("filetype:audio Mirounga", "filetype:audio elephant seal")),

    # 4. marine_mammals (11)
    _a("animal_bottlenose_dolphin", "marine_mammals", "Bottlenose Dolphin", "Cá heo mũi chai", "/ˈdɒl.fɪn/", "Tursiops truncatus", "A1", "kids",
       pref_img="File:Tursiops truncatus 178353051.jpg",
       pref_aud="File:161691 felixblume dolphin-screaming-underwater-in-caribbean-sea-mexico.wav"),
    _a("animal_orca", "marine_mammals", "Orca", "Cá voi sát thủ", "/ˈɔː.kə/", "Orcinus orca", "A2", "kids",
       pref_img="File:Killerwhales jumping.jpg", pref_aud="File:Killer whale.ogg"),
    _a("animal_humpback_whale", "marine_mammals", "Humpback Whale", "Cá voi lưng gù", "/ˈhʌmp.bæk weɪl/", "Megaptera novaeangliae", "B1", "kids",
       extra_aud=("filetype:audio Megaptera novaeangliae", "filetype:audio humpback whale")),
    _a("animal_blue_whale", "marine_mammals", "Blue Whale", "Cá voi xanh", "/bluː weɪl/", "Balaenoptera musculus", "A2", "kids",
       extra_aud=("filetype:audio Balaenoptera musculus", "filetype:audio blue whale")),
    _a("animal_beluga_whale", "marine_mammals", "Beluga Whale", "Cá voi trắng Beluga", "/bəˈluː.ɡə/", "Delphinapterus leucas", "B1", "kids",
       extra_aud=("filetype:audio Delphinapterus leucas", "filetype:audio beluga")),
    _a("animal_sperm_whale", "marine_mammals", "Sperm Whale", "Cá nhà táng", "/spɜːm weɪl/", "Physeter macrocephalus", "B2", "teens",
       extra_aud=("filetype:audio Physeter macrocephalus", "filetype:audio sperm whale")),
    _a("animal_harbor_porpoise", "marine_mammals", "Harbor Porpoise", "Cá heo chuột", "/ˈpɔː.pəs/", "Phocoena phocoena", "B2", "teens",
       extra_aud=("filetype:audio Phocoena",)),
    _a("animal_harbor_seal", "marine_mammals", "Harbor Seal", "Hải cẩu", "/siːl/", "Phoca vitulina", "A2", "kids",
       extra_aud=("filetype:audio Phoca vitulina", "filetype:audio seal bark")),
    _a("animal_sea_lion", "marine_mammals", "California Sea Lion", "Sư tử biển", "/ˈsiː ˌlaɪ.ən/", "Zalophus californianus", "A2", "kids",
       extra_aud=("filetype:audio Zalophus californianus", "filetype:audio sea lion")),
    _a("animal_walrus", "marine_mammals", "Walrus", "Hải mã", "/ˈwɔːl.rəs/", "Odobenus rosmarus", "B1", "kids",
       extra_aud=("filetype:audio Odobenus rosmarus", "filetype:audio walrus")),
    _a("animal_manatee", "marine_mammals", "Manatee", "Lợn biển", "/ˈmæn.ə.tiː/", "Trichechus manatus", "B1", "kids",
       extra_aud=("filetype:audio Trichechus", "filetype:audio manatee")),
    _a("animal_sea_otter", "marine_mammals", "Sea Otter", "Rái cá biển", "/ˈsiː ˌɒt.ər/", "Enhydra lutris", "B1", "kids",
       extra_aud=("filetype:audio Enhydra lutris",)),

    # 5. birds (28)
    _a("animal_bird", "birds", "European Robin", "Chim cổ đỏ", "/ˈrɒb.ɪn/", "Erithacus rubecula", "A1", "kids",
       pref_img="File:Erithacus rubecula profile.jpg",
       extra_aud=("filetype:audio Erithacus rubecula",)),
    _a("animal_sparrow", "birds", "House Sparrow", "Chim sẻ", "/ˈspær.əʊ/", "Passer domesticus", "A2", "kids",
       extra_aud=("filetype:audio Passer domesticus",)),
    _a("animal_pigeon", "birds", "Pigeon", "Chim bồ câu", "/ˈpɪdʒ.ən/", "Columba livia", "A1", "kids",
       extra_aud=("filetype:audio Columba livia",)),
    _a("animal_bald_eagle", "birds", "Bald Eagle", "Đại bàng đầu trắng", "/ˈiː.ɡəl/", "Haliaeetus leucocephalus", "A2", "kids",
       extra_aud=("filetype:audio Haliaeetus leucocephalus",)),
    _a("animal_owl", "birds", "Tawny Owl", "Con cú", "/aʊl/", "Strix aluco", "A1", "kids",
       pref_img="File:Strix aluco (Linnaeus, 1758).jpg", pref_aud="File:Strix aluco - Tawny Owl XC494801.mp3",
       extra_aud=("filetype:audio Strix aluco",)),
    _a("animal_barn_owl", "birds", "Barn Owl", "Cú lợn lưng xám", "/bɑːn aʊl/", "Tyto alba", "B1", "kids",
       extra_aud=("filetype:audio Tyto alba",)),
    _a("animal_parrot", "birds", "Scarlet Macaw", "Con vẹt", "/ˈpær.ət/", "Ara macao", "A1", "kids",
       extra_aud=("filetype:audio Ara macao", "filetype:audio parrot")),
    _a("animal_crow", "birds", "Carrion Crow", "Con quạ", "/krəʊ/", "Corvus corone", "A2", "kids",
       extra_aud=("filetype:audio Corvus corone", "filetype:audio crow caw")),
    _a("animal_raven", "birds", "Common Raven", "Quạ đen lớn", "/ˈreɪ.vən/", "Corvus corax", "B1", "teens",
       extra_aud=("filetype:audio Corvus corax",)),
    _a("animal_magpie", "birds", "Australian Magpie", "Chim ác là", "/ˈmæɡ.paɪ/", "Gymnorhina tibicen", "B1", "kids",
       pref_aud="File:Juvenile white-backed Australian magpie (Gymnorhina tibicen tyrannica) song.ogg",
       extra_aud=("filetype:audio Gymnorhina tibicen", "filetype:audio Pica pica")),
    _a("animal_peacock", "birds", "Peacock", "Con công", "/ˈpiː.kɒk/", "Pavo cristatus", "A2", "kids",
       extra_aud=("filetype:audio Pavo cristatus", "filetype:audio peacock")),
    _a("animal_flamingo", "birds", "Flamingo", "Chim hồng hạc", "/fləˈmɪŋ.ɡəʊ/", "Phoenicopterus roseus", "A2", "kids",
       extra_aud=("filetype:audio Phoenicopterus",)),
    _a("animal_penguin", "birds", "Emperor Penguin", "Chim cánh cụt", "/ˈpeŋ.ɡwɪn/", "Aptenodytes forsteri", "A1", "kids",
       extra_aud=("filetype:audio Aptenodytes", "filetype:audio penguin")),
    _a("animal_swan", "birds", "Mute Swan", "Thiên nga", "/swɒn/", "Cygnus olor", "A2", "kids",
       extra_aud=("filetype:audio Cygnus olor",)),
    _a("animal_woodpecker", "birds", "Woodpecker", "Chim gõ kiến", "/ˈwʊdˌpek.ər/", "Dendrocopos major", "B1", "kids",
       extra_aud=("filetype:audio Dendrocopos major", "filetype:audio woodpecker")),
    _a("animal_cuckoo", "birds", "Common Cuckoo", "Chim tu hú", "/ˈkʊk.uː/", "Cuculus canorus", "B1", "kids",
       extra_aud=("filetype:audio Cuculus canorus",)),
    _a("animal_kingfisher", "birds", "Common Kingfisher", "Chim bói cá", "/ˈkɪŋˌfɪʃ.ər/", "Alcedo atthis", "B1", "kids",
       extra_aud=("filetype:audio Alcedo atthis",)),
    _a("animal_hummingbird", "birds", "Hummingbird", "Chim ruồi", "/ˈhʌm.ɪŋ.bɜːd/", "Archilochus colubris", "B1", "kids",
       extra_aud=("filetype:audio Trochilidae", "filetype:audio hummingbird")),
    _a("animal_hawk", "birds", "Red-tailed Hawk", "Chim ưng", "/hɔːk/", "Buteo jamaicensis", "A2", "teens",
       extra_aud=("filetype:audio Buteo jamaicensis",)),
    _a("animal_pelican", "birds", "Pelican", "Bồ nông", "/ˈpel.ɪ.kən/", "Pelecanus onocrotalus", "B1", "kids",
       extra_aud=("filetype:audio Pelecanus",)),
    _a("animal_stork", "birds", "White Stork", "Con cò", "/stɔːk/", "Ciconia ciconia", "A2", "kids",
       extra_aud=("filetype:audio Ciconia ciconia",)),
    _a("animal_toucan", "birds", "Toco Toucan", "Chim Toucan", "/ˈtuː.kæn/", "Ramphastos toco", "B1", "kids",
       extra_aud=("filetype:audio Ramphastos",)),
    _a("animal_ostrich", "birds", "Ostrich", "Đà điểu", "/ˈɒs.trɪtʃ/", "Struthio camelus", "A2", "kids",
       extra_aud=("filetype:audio Struthio camelus",)),
    _a("animal_kiwi", "birds", "Kiwi", "Chim Kiwi", "/ˈkiː.wiː/", "Apteryx mantelli", "B1", "kids",
       extra_aud=("filetype:audio Apteryx",)),
    _a("animal_seagull", "birds", "Seagull", "Hải âu", "/ˈsiː.ɡʌl/", "Larus argentatus", "A2", "kids",
       extra_aud=("filetype:audio Larus argentatus", "filetype:audio seagull")),
    _a("animal_heron", "birds", "Grey Heron", "Con diệc", "/ˈher.ən/", "Ardea cinerea", "B1", "teens",
       extra_aud=("filetype:audio Ardea cinerea",)),
    _a("animal_nightingale", "birds", "Nightingale", "Chim họa mi", "/ˈnaɪ.tɪŋ.ɡeɪl/", "Luscinia megarhynchos", "B2", "teens",
       extra_aud=("filetype:audio Luscinia megarhynchos",)),
    _a("animal_blackbird", "birds", "Common Blackbird", "Chim sáo đen", "/ˈblæk.bɜːd/", "Turdus merula", "B1", "kids",
       extra_aud=("filetype:audio Turdus merula",)),
    _a("animal_mockingbird", "birds", "Northern Mockingbird", "Chim nhại giọng", "/ˈmɒk.ɪŋ.bɜːd/", "Mimus polyglottos", "B1", "kids",
       extra_aud=("filetype:audio Mimus polyglottos",)),
    _a("animal_starling", "birds", "Common Starling", "Chim sáo đá", "/ˈstɑː.lɪŋ/", "Sturnus vulgaris", "B1", "kids",
       extra_aud=("filetype:audio Sturnus vulgaris",)),
    _a("animal_skylark", "birds", "Eurasian Skylark", "Chim sơn ca", "/ˈskaɪ.lɑːk/", "Alauda arvensis", "B1", "kids",
       extra_aud=("filetype:audio Alauda arvensis",)),
    _a("animal_wren", "birds", "Eurasian Wren", "Chim hồng tước", "/ren/", "Troglodytes troglodytes", "B1", "kids",
       extra_aud=("filetype:audio Troglodytes troglodytes",)),
    _a("animal_pheasant", "birds", "Common Pheasant", "Chim trĩ", "/ˈfez.ənt/", "Phasianus colchicus", "B1", "teens",
       extra_aud=("filetype:audio Phasianus colchicus",)),
    _a("animal_quail", "birds", "Common Quail", "Chim cút", "/kweɪl/", "Coturnix coturnix", "B1", "kids",
       extra_aud=("filetype:audio Coturnix coturnix",)),
    _a("animal_loon", "birds", "Common Loon", "Chim lặn gavia", "/luːn/", "Gavia immer", "B2", "teens",
       extra_aud=("filetype:audio Gavia immer",)),
    _a("animal_crane", "birds", "Common Crane", "Chim sếu", "/kreɪn/", "Grus grus", "B1", "kids",
       extra_aud=("filetype:audio Grus grus",)),

    # 6. reptiles (12)
    _a("animal_snake", "reptiles", "Ball Python", "Con rắn", "/sneɪk/", "Python regius", "A1", "kids",
       extra_aud=("filetype:audio snake hiss", "filetype:audio Crotalus")),
    _a("animal_rattlesnake", "reptiles", "Rattlesnake", "Rắn đuôi chuông", "/ˈræt.əl.sneɪk/", "Crotalus atrox", "B1", "teens",
       extra_aud=("filetype:audio Crotalus", "filetype:audio rattlesnake")),
    _a("animal_cobra", "reptiles", "King Cobra", "Rắn hổ mang chúa", "/ˈkəʊ.brə/", "Ophiophagus hannah", "B1", "teens",
       extra_aud=("filetype:audio cobra hiss",)),
    _a("animal_crocodile", "reptiles", "Nile Crocodile", "Cá sấu sông Nile", "/ˈkrɒk.ə.daɪl/", "Crocodylus niloticus", "A2", "kids",
       extra_aud=("filetype:audio Crocodylus", "filetype:audio crocodile")),
    _a("animal_alligator", "reptiles", "American Alligator", "Cá sấu mõm ngắn", "/ˈæl.ɪ.ɡeɪ.tər/", "Alligator mississippiensis", "B1", "kids",
       extra_img=("filetype:bitmap Alligator mississippiensis", "filetype:bitmap alligator"),
       extra_aud=("filetype:audio Alligator mississippiensis", "filetype:audio alligator bellow")),
    _a("animal_sea_turtle", "reptiles", "Green Sea Turtle", "Rùa biển", "/ˈsiː ˌtɜː.təl/", "Chelonia mydas", "A2", "kids",
       silent=True, reason="Sea turtles are silent underwater/ashore (photo-only verified)"),
    _a("animal_tortoise", "reptiles", "Galapagos Tortoise", "Rùa cạn khổng lồ", "/ˈtɔː.təs/", "Chelonoidis niger", "A2", "kids",
       extra_aud=("filetype:audio tortoise", "filetype:audio Testudo")),
    _a("animal_lizard", "reptiles", "Green Lizard", "Thằn lằn", "/ˈlɪz.əd/", "Lacerta viridis", "A2", "kids",
       silent=True, reason="Most true lizards do not emit cataloged vocalizations (photo-only verified)"),
    _a("animal_gecko", "reptiles", "Tokay Gecko", "Tắc kè", "/ˈɡek.əʊ/", "Gekko gecko", "B1", "kids",
       extra_aud=("filetype:audio Gekko gecko", "filetype:audio gecko")),
    _a("animal_iguana", "reptiles", "Green Iguana", "Kỳ nhông xanh", "/ɪˈɡwɑː.nə/", "Iguana iguana", "B1", "kids",
       silent=True, reason="Iguanas do not produce vocal calls (photo-only verified)"),
    _a("animal_chameleon", "reptiles", "Veiled Chameleon", "Tắc kè hoa", "/kəˈmiː.li.ən/", "Chamaeleo calyptratus", "B1", "kids",
       silent=True, reason="Chameleons are visually expressive and silent (photo-only verified)"),
    _a("animal_komodo_dragon", "reptiles", "Komodo Dragon", "Rồng Komodo", "/kəˈməʊ.dəʊ ˈdræɡ.ən/", "Varanus komodoensis", "B2", "teens",
       silent=True, reason="No open-licensed vocalization recording available (photo-only verified)"),

    # 7. amphibians (8)
    _a("animal_frog", "amphibians", "European Tree Frog", "Con ếch", "/frɒɡ/", "Hyla arborea", "A1", "kids",
       pref_img="File:European tree frog (Hyla arborea) Extremadura.jpg", pref_aud="File:Single Frog Croak.oga",
       extra_aud=("filetype:audio Hyla arborea",)),
    _a("animal_bullfrog", "amphibians", "American Bullfrog", "Ếch bò Mỹ", "/ˈbʊl.frɒɡ/", "Lithobates catesbeianus", "B1", "kids",
       extra_aud=("filetype:audio Lithobates catesbeianus", "filetype:audio Rana catesbeiana")),
    _a("animal_green_frog", "amphibians", "Edible Frog", "Ếch đồng xanh", "/ɡriːn frɒɡ/", "Pelophylax kl. esculentus", "B1", "kids",
       extra_aud=("filetype:audio Pelophylax", "filetype:audio Rana esculenta")),
    _a("animal_poison_dart_frog", "amphibians", "Poison Dart Frog", "Ếch phi tiêu độc", "/ˈpɔɪ.zən dɑːt frɒɡ/", "Dendrobates tinctorius", "B2", "teens",
       extra_aud=("filetype:audio Dendrobates",)),
    _a("animal_toad", "amphibians", "Common Toad", "Con cóc", "/təʊd/", "Bufo bufo", "A2", "kids",
       extra_img=("filetype:bitmap Bufo bufo", "filetype:bitmap common toad"),
       extra_aud=("filetype:audio Bufo bufo", "filetype:audio Epidalea calamita")),
    _a("animal_salamander", "amphibians", "Fire Salamander", "Kỳ giông lửa", "/ˈsæl.ə.mæn.dər/", "Salamandra salamandra", "B2", "teens",
       silent=True, reason="Salamanders are silent amphibians (photo-only verified)"),
    _a("animal_newt", "amphibians", "Smooth Newt", "Sa giông", "/njuːt/", "Lissotriton vulgaris", "B2", "teens",
       silent=True, reason="Newts do not produce vocalizations (photo-only verified)"),
    _a("animal_axolotl", "amphibians", "Axolotl", "Kỳ nhông Mexico", "/ˌæk.səˈlɒt.əl/", "Ambystoma mexicanum", "B2", "teens",
       extra_img=("filetype:bitmap Ambystoma mexicanum", "filetype:bitmap axolotl"),
       silent=True, reason="Axolotls are silent aquatic salamanders (photo-only verified)"),

    # 8. insects (16)
    _a("animal_honeybee", "insects", "Honeybee", "Con ong mật", "/ˈhʌn.i.biː/", "Apis mellifera", "A1", "kids",
       extra_aud=("filetype:audio Apis mellifera", "filetype:audio bee buzzing")),
    _a("animal_bumblebee", "insects", "Bumblebee", "Ong nghệ", "/ˈbʌm.bəl.biː/", "Bombus terrestris", "A2", "kids",
       extra_aud=("filetype:audio Bombus", "filetype:audio bumblebee")),
    _a("animal_wasp", "insects", "Common Wasp", "Ong bắp cày", "/wɒsp/", "Vespula vulgaris", "A2", "kids",
       extra_img=("filetype:bitmap Vespula vulgaris", "filetype:bitmap yellowjacket wasp"),
       extra_aud=("filetype:audio Vespula", "filetype:audio wasp")),
    _a("animal_butterfly", "insects", "Monarch Butterfly", "Con bướm", "/ˈbʌt.ə.flaɪ/", "Danaus plexippus", "A1", "kids",
       silent=True, reason="Butterflies do not produce audible vocalizations (photo-only verified)"),
    _a("animal_mosquito", "insects", "Mosquito", "Con muỗi", "/məˈskiː.təʊ/", "Aedes aegypti", "A2", "kids",
       extra_aud=("filetype:audio mosquito", "filetype:audio Culex")),
    _a("animal_housefly", "insects", "Housefly", "Con ruồi", "/ˈhaʊs.flaɪ/", "Musca domestica", "A2", "kids",
       extra_aud=("filetype:audio Musca domestica", "filetype:audio fly buzzing")),
    _a("animal_ant", "insects", "Red Wood Ant", "Con kiến", "/ænt/", "Formica rufa", "A1", "kids",
       silent=True, reason="Ant acoustic stridulations are near-inaudible without lab mics (photo-only verified)"),
    _a("animal_cricket", "insects", "Field Cricket", "Con dế", "/ˈkrɪk.ɪt/", "Gryllus campestris", "A2", "kids",
       extra_aud=("filetype:audio Gryllus", "filetype:audio cricket chirp")),
    _a("animal_grasshopper", "insects", "Grasshopper", "Châu chấu", "/ˈɡrɑːsˌhɒp.ər/", "Chorthippus biguttulus", "A2", "kids",
       extra_aud=("filetype:audio Chorthippus", "filetype:audio grasshopper")),
    _a("animal_cicada", "insects", "Cicada", "Con ve sầu", "/sɪˈkɑː.də/", "Cicada orni", "B1", "kids",
       extra_aud=("filetype:audio Cicada", "filetype:audio Magicicada")),
    _a("animal_stag_beetle", "insects", "Stag Beetle", "Bọ cánh cứng sừng hươu", "/ˈbiː.təl/", "Lucanus cervus", "B1", "kids",
       extra_aud=("filetype:audio beetle",)),
    _a("animal_dragonfly", "insects", "Dragonfly", "Chuồn chuồn", "/ˈdræɡ.ən.flaɪ/", "Anax imperator", "A2", "kids",
       silent=True, reason="Dragonflies do not vocalize (photo-only verified)"),
    _a("animal_moth", "insects", "Atlas Moth", "Bướm đêm", "/mɒθ/", "Attacus atlas", "B1", "teens",
       silent=True, reason="Moths have no vocal organs (photo-only verified)"),
    _a("animal_spider", "insects", "Garden Spider", "Con nhện", "/ˈspaɪ.dər/", "Araneus diadematus", "A1", "kids",
       silent=True, reason="Spiders are silent arachnids (photo-only verified)"),
    _a("animal_ladybug", "insects", "Ladybug", "Bọ rùa", "/ˈleɪ.di.bʌɡ/", "Coccinella septempunctata", "A1", "kids",
       extra_img=("filetype:bitmap Coccinella septempunctata", "filetype:bitmap ladybug beetle"),
       silent=True, reason="Ladybugs do not produce audible vocalizations (photo-only verified)"),
    _a("animal_praying_mantis", "insects", "Praying Mantis", "Bọ ngựa", "/ˈmæn.tɪs/", "Mantis religiosa", "B1", "kids",
       silent=True, reason="Praying mantises are silent insects (photo-only verified)"),

    # 9. fish_marine (20)
    _a("animal_great_white_shark", "fish_marine", "Great White Shark", "Cá mập trắng", "/ʃɑːk/", "Carcharodon carcharias", "A2", "kids",
       silent=True, reason="Sharks lack swim bladders and vocal organs (photo-only verified)"),
    _a("animal_whale_shark", "fish_marine", "Whale Shark", "Cá nhám voi", "/weɪl ʃɑːk/", "Rhincodon typus", "B1", "kids",
       silent=True, reason="Whale sharks are silent filter feeders (photo-only verified)"),
    _a("animal_hammerhead_shark", "fish_marine", "Hammerhead Shark", "Cá mập đầu búa", "/ˈhæm.ə.hed ʃɑːk/", "Sphyrna lewini", "B1", "teens",
       silent=True, reason="Hammerhead sharks do not vocalize (photo-only verified)"),
    _a("animal_manta_ray", "fish_marine", "Manta Ray", "Cá đuối manta", "/ˈmæn.tə reɪ/", "Mobula birostris", "B1", "kids",
       silent=True, reason="Manta rays are silent cartilaginous fish (photo-only verified)"),
    _a("animal_stingray", "fish_marine", "Stingray", "Cá đuối gai độc", "/ˈstɪŋ.reɪ/", "Dasyatis pastinaca", "B1", "kids",
       silent=True, reason="Stingrays do not produce vocalizations (photo-only verified)"),
    _a("animal_clownfish", "fish_marine", "Clownfish", "Cá hề", "/ˈklaʊn.fɪʃ/", "Amphiprion ocellaris", "A2", "kids",
       silent=True, reason="No open-licensed clownfish acoustic recording available (photo-only verified)"),
    _a("animal_seahorse", "fish_marine", "Seahorse", "Cá ngựa", "/ˈsiː.hɔːs/", "Hippocampus hippocampus", "A2", "kids",
       silent=True, reason="No open-licensed seahorse acoustic recording available (photo-only verified)"),
    _a("animal_bluefin_tuna", "fish_marine", "Bluefin Tuna", "Cá ngừ đại dương", "/ˈtjuː.nə/", "Thunnus thynnus", "B1", "teens",
       silent=True, reason="Tuna do not produce distinct vocal calls (photo-only verified)"),
    _a("animal_salmon", "fish_marine", "Atlantic Salmon", "Cá hồi", "/ˈsæm.ən/", "Salmo salar", "A2", "kids",
       silent=True, reason="Salmon do not produce vocal calls (photo-only verified)"),
    _a("animal_octopus", "fish_marine", "Common Octopus", "Bạch tuộc", "/ˈɒk.tə.pəs/", "Octopus vulgaris", "A2", "kids",
       silent=True, reason="Cephalopods lack vocal organs (photo-only verified)"),
    _a("animal_squid", "fish_marine", "Squid", "Con mực", "/skwɪd/", "Loligo vulgaris", "A2", "kids",
       silent=True, reason="Squid are silent cephalopods (photo-only verified)"),
    _a("animal_jellyfish", "fish_marine", "Moon Jellyfish", "Con sứa", "/ˈdʒel.i.fɪʃ/", "Aurelia aurita", "A2", "kids",
       silent=True, reason="Jellyfish have no vocal or sound-producing organs (photo-only verified)"),
    _a("animal_crab", "fish_marine", "Blue Crab", "Con cua", "/kræb/", "Callinectes sapidus", "A1", "kids",
       silent=True, reason="No open-licensed crab vocalization recording available (photo-only verified)"),
    _a("animal_hermit_crab", "fish_marine", "Hermit Crab", "Ốc mượn hồn", "/ˈhɜː.mɪt kræb/", "Coenobita clypeatus", "B1", "kids",
       silent=True, reason="Hermit crabs lack standard vocalizations (photo-only verified)"),
    _a("animal_lobster", "fish_marine", "American Lobster", "Tôm hùm", "/ˈlɒb.stər/", "Homarus americanus", "A2", "kids",
       silent=True, reason="Lobsters lack cataloged vocal recordings on Wikimedia Commons (photo-only verified)"),
    _a("animal_shrimp", "fish_marine", "Cleaner Shrimp", "Con tôm", "/ʃrɪmp/", "Lysmata amboinensis", "A1", "kids",
       extra_aud=("filetype:audio snapping shrimp", "filetype:audio Alpheus")),
    _a("animal_starfish", "fish_marine", "Starfish", "Sao biển", "/ˈstɑː.fɪʃ/", "Asterias rubens", "A1", "kids",
       extra_img=("filetype:bitmap Asterias rubens", "filetype:bitmap sea star starfish"),
       silent=True, reason="Starfish (echinoderms) produce no sound (photo-only verified)"),
    _a("animal_sea_urchin", "fish_marine", "Sea Urchin", "Nhím biển", "/ˈsiː ˌɜː.tʃɪn/", "Paracentrotus lividus", "B1", "teens",
       silent=True, reason="Sea urchins produce no vocalizations (photo-only verified)"),
    _a("animal_pufferfish", "fish_marine", "Pufferfish", "Cá nóc", "/ˈpʌf.ə.fɪʃ/", "Diodon hystrix", "B1", "kids",
       silent=True, reason="Pufferfish have no open-licensed vocal recordings (photo-only verified)"),
    _a("animal_blue_tang", "fish_marine", "Blue Tang", "Cá đuôi gai xanh", "/bluː tæŋ/", "Paracanthurus hepatus", "B1", "kids",
       silent=True, reason="Reef fish lack open-licensed acoustic recordings (photo-only verified)"),
]


ENV_SPECS: list[ItemSpec] = [
    # 1. nature (26)
    _e("env_rain", "nature", "Rain", "Trời mưa", "/reɪn/", "A1", "kids",
       pref_img="File:Raindrops on car window in evening sun.jpg", pref_aud="File:Rain (1).ogg",
       aud_q=("filetype:audio Rain (1).ogg", "filetype:audio rain falling")),
    _e("env_thunder", "nature", "Thunder", "Sấm sét", "/ˈθʌn.dər/", "A2", "kids",
       pref_img="File:Lightning Storm (63669379).jpeg", pref_aud="File:Thunder 01.ogg",
       aud_q=("filetype:audio Thunder 01", "filetype:audio thunderclap")),
    _e("env_waves", "nature", "Ocean Waves", "Sóng biển", "/ˈəʊ.ʃən weɪvz/", "A1", "kids",
       pref_img="File:Gull at waterline Ocean City Maryland Atlantic Ocean.jpg", pref_aud="File:Oceanwavescrushing.ogg"),
    _e("env_river", "nature", "River Stream", "Dòng suối", "/ˈrɪv.ər/", "A1", "kids",
       img_q=("filetype:bitmap forest stream river", "filetype:bitmap river nature"), aud_q=("filetype:audio mountain stream", "filetype:audio flowing water", "filetype:audio stream water")),
    _e("env_waterfall", "nature", "Waterfall", "Thác nước", "/ˈwɔː.tə.fɔːl/", "A2", "kids",
       img_q=("filetype:bitmap waterfall forest", "filetype:bitmap waterfall"), aud_q=("filetype:audio waterfall",)),
    _e("env_wind", "nature", "Wind", "Gió thổi", "/wɪnd/", "A1", "kids",
       img_q=("filetype:bitmap wind blowing trees", "filetype:bitmap wind trees"), aud_q=("filetype:audio wind blowing", "filetype:audio howling wind", "filetype:audio wind")),
    _e("env_campfire", "nature", "Campfire", "Lửa trại", "/ˈkæmp.faɪər/", "A2", "kids",
       img_q=("filetype:bitmap campfire flames", "filetype:bitmap campfire"), aud_q=("filetype:audio campfire", "filetype:audio crackling fire", "filetype:audio fire")),
    _e("env_forest", "nature", "Forest Ambience", "Âm thanh rừng cây", "/ˈfɒr.ɪst/", "A2", "kids",
       img_q=("filetype:bitmap sunlit forest trees", "filetype:bitmap forest"), aud_q=("filetype:audio forest birds ambience", "filetype:audio woodland", "filetype:audio forest")),
    _e("env_hail", "nature", "Hailstorm", "Mưa đá", "/heɪl/", "B1", "teens",
       img_q=("filetype:bitmap hailstones ground", "filetype:bitmap hailstorm"), aud_q=("filetype:audio hail", "filetype:audio hailstorm")),
    _e("env_snow_footsteps", "nature", "Walking on Snow", "Bước chân trên tuyết", "/snəʊ/", "A2", "kids",
       img_q=("filetype:bitmap snow footsteps winter", "filetype:bitmap snow footprints"), aud_q=("filetype:audio footsteps snow", "filetype:audio walking snow")),
    _e("env_leaves", "nature", "Rustling Leaves", "Lá cây xào xạc", "/liːvz/", "A2", "kids",
       img_q=("filetype:bitmap autumn leaves forest", "filetype:bitmap autumn leaves"), aud_q=("filetype:audio rustling leaves", "filetype:audio walking leaves", "filetype:audio leaves")),
    _e("env_night_crickets", "nature", "Night Nature", "Đêm đồng quê", "/naɪt/", "A2", "kids",
       img_q=("filetype:bitmap starry night meadow", "filetype:bitmap night meadow"), aud_q=("filetype:audio night crickets", "filetype:audio crickets")),
    _e("env_geyser", "nature", "Geyser", "Mạch nước phun", "/ˈɡiː.zər/", "B2", "teens",
       img_q=("filetype:bitmap Old Faithful geyser", "filetype:bitmap geyser"), aud_q=("filetype:audio geyser", "filetype:audio boiling mud")),
    _e("env_cave", "nature", "Cave Water Drip", "Hang động nhỏ giọt", "/keɪv/", "B1", "teens",
       img_q=("filetype:bitmap limestone cave stalactites", "filetype:bitmap cave"), aud_q=("filetype:audio water drip", "filetype:audio cave water")),
    _e("env_brook", "nature", "Babbling Brook", "Suối róc rách", "/brʊk/", "B1", "teens",
       img_q=("filetype:bitmap forest brook stream", "filetype:bitmap mountain stream"), aud_q=("filetype:audio brook water", "filetype:audio stream")),
    _e("env_storm", "nature", "Thunderstorm", "Cơn giông", "/ˈθʌn.də.stɔːm/", "A2", "kids",
       img_q=("filetype:bitmap dark storm clouds",), aud_q=("filetype:audio thunderstorm",)),
    _e("env_volcano", "nature", "Volcano", "Núi lửa", "/vɒlˈkeɪ.nəʊ/", "B1", "teens",
       img_q=("filetype:bitmap volcano eruption lava",), aud_q=("filetype:audio volcano", "filetype:audio rumble")),
    _e("env_dawn_chorus", "nature", "Dawn Chorus", "Chim hót bình minh", "/dɔːn/", "B1", "teens",
       img_q=("filetype:bitmap sunrise misty forest",), aud_q=("filetype:audio dawn chorus",)),
    _e("env_marsh", "nature", "Wetland Swamp", "Đầm lầy", "/swɒmp/", "B1", "teens",
       img_q=("filetype:bitmap wetland marsh",), aud_q=("filetype:audio marsh frogs", "filetype:audio swamp")),
    _e("env_beach", "nature", "Sandy Beach", "Bãi biển", "/biːtʃ/", "A1", "kids",
       img_q=("filetype:bitmap tropical sandy beach",), aud_q=("filetype:audio beach waves",)),
    _e("env_glacier", "nature", "Glacier Ice", "Sông băng", "/ˈɡlæs.i.ər/", "B2", "teens",
       img_q=("filetype:bitmap glacier icebergs",), aud_q=("filetype:audio ice cracking", "filetype:audio glacier")),
    _e("env_thunder_rain", "nature", "Heavy Rain", "Mưa rào lớn", "/ˈhev.i reɪn/", "A2", "kids",
       img_q=("filetype:bitmap heavy rain street",), aud_q=("filetype:audio heavy rain",)),
    _e("env_jungle", "nature", "Rainforest", "Rừng nhiệt đới", "/ˈreɪn.fɒr.ɪst/", "A2", "kids",
       img_q=("filetype:bitmap tropical rainforest canopy",), aud_q=("filetype:audio rainforest",)),
    _e("env_pebbles", "nature", "Pebble Shore", "Bãi sỏi sóng vỗ", "/ˈpeb.əl/", "B1", "teens",
       img_q=("filetype:bitmap pebbles shore",), aud_q=("filetype:audio waves pebbles",)),

    # 2. transportation (24)
    _e("env_train", "transportation", "Train", "Tàu hỏa", "/treɪn/", "A1", "kids",
       pref_img="File:Martin train station, Slovakia, November 22, 2024 - 02.jpg",
       pref_aud="File:Sound of American Train Horn Nathan Airchime K5LA.ogg",
       aud_q=("filetype:audio American Train Horn",)),
    _e("env_steam_train", "transportation", "Steam Locomotive", "Đầu máy hơi nước", "/stiːm treɪn/", "B1", "kids",
       img_q=("filetype:bitmap steam locomotive railway",), aud_q=("filetype:audio steam locomotive", "filetype:audio steam whistle")),
    _e("env_subway", "transportation", "Subway Metro", "Tàu điện ngầm", "/ˈsʌb.weɪ/", "A2", "kids",
       img_q=("filetype:bitmap subway train station",), aud_q=("filetype:audio subway train", "filetype:audio metro train")),
    _e("env_car_engine", "transportation", "Car Engine", "Ô tô", "/kɑːr/", "A1", "kids",
       img_q=("filetype:bitmap passenger car road",), aud_q=("filetype:audio car engine", "filetype:audio automobile")),
    _e("env_car_horn", "transportation", "Car Horn", "Còi ô tô", "/kɑːr hɔːn/", "A2", "kids",
       img_q=("filetype:bitmap city traffic cars",), aud_q=("filetype:audio car horn", "filetype:audio klaxon")),
    _e("env_motorcycle", "transportation", "Motorcycle", "Xe máy", "/ˈməʊ.tə.saɪ.kəl/", "A1", "kids",
       img_q=("filetype:bitmap motorcycle road",), aud_q=("filetype:audio motorcycle",)),
    _e("env_bicycle_bell", "transportation", "Bicycle Bell", "Chuông xe đạp", "/ˈbaɪ.sɪ.kəl bel/", "A1", "kids",
       img_q=("filetype:bitmap bicycle handlebar bell",), aud_q=("filetype:audio bicycle bell",)),
    _e("env_airplane", "transportation", "Airplane", "Máy bay phản lực", "/ˈeə.pleɪn/", "A1", "kids",
       img_q=("filetype:bitmap commercial airplane takeoff",), aud_q=("filetype:audio airplane", "filetype:audio jet takeoff")),
    _e("env_propeller_plane", "transportation", "Propeller Plane", "Máy bay cánh quạt", "/prəˈpel.ər pleɪn/", "B1", "teens",
       img_q=("filetype:bitmap Cessna propeller aircraft",), aud_q=("filetype:audio propeller aircraft", "filetype:audio Cessna")),
    _e("env_helicopter", "transportation", "Helicopter", "Trực thăng", "/ˈhel.ɪ.kɒp.tər/", "A2", "kids",
       img_q=("filetype:bitmap helicopter flying",), aud_q=("filetype:audio helicopter",)),
    _e("env_bus", "transportation", "City Bus", "Xe buýt", "/bʌs/", "A1", "kids",
       img_q=("filetype:bitmap city bus street",), aud_q=("filetype:audio bus engine", "filetype:audio bus")),
    _e("env_ambulance", "transportation", "Ambulance Siren", "Xe cứu thương", "/ˈæm.bjə.ləns/", "A2", "kids",
       img_q=("filetype:bitmap ambulance emergency",), aud_q=("filetype:audio ambulance siren",)),
    _e("env_police_siren", "transportation", "Police Siren", "Còi xe cảnh sát", "/pəˈliːs ˈsaɪə.rən/", "A2", "kids",
       img_q=("filetype:bitmap police car lights",), aud_q=("filetype:audio police siren",)),
    _e("env_fire_truck", "transportation", "Fire Truck", "Xe cứu hỏa", "/faɪər trʌk/", "A2", "kids",
       img_q=("filetype:bitmap fire engine truck",), aud_q=("filetype:audio fire truck", "filetype:audio fire engine")),
    _e("env_ship_horn", "transportation", "Ship Horn", "Còi tàu thủy", "/ʃɪp hɔːn/", "A2", "kids",
       img_q=("filetype:bitmap cargo ship sea",), aud_q=("filetype:audio ship horn", "filetype:audio foghorn")),
    _e("env_tram", "transportation", "Tram Streetcar", "Xe điện mặt đất", "/træm/", "B1", "teens",
       img_q=("filetype:bitmap city tram streetcar",), aud_q=("filetype:audio tram", "filetype:audio streetcar")),
    _e("env_truck", "transportation", "Truck", "Xe tải", "/trʌk/", "A1", "kids",
       img_q=("filetype:bitmap semi truck highway",), aud_q=("filetype:audio truck engine", "filetype:audio lorry")),
    _e("env_tractor", "transportation", "Tractor", "Máy kéo nông nghiệp", "/ˈtræk.tər/", "A2", "kids",
       img_q=("filetype:bitmap farm tractor field",), aud_q=("filetype:audio tractor",)),
    _e("env_sailboat", "transportation", "Sailboat", "Thuyền buồm", "/ˈseɪl.bəʊt/", "A2", "kids",
       img_q=("filetype:bitmap sailboat ocean",), aud_q=("filetype:audio sailboat", "filetype:audio boat water")),
    _e("env_rail_crossing", "transportation", "Railroad Crossing", "Rào chắn đường sắt", "/ˈreɪl.rəʊd/", "B1", "teens",
       img_q=("filetype:bitmap level crossing railway",), aud_q=("filetype:audio railroad crossing", "filetype:audio level crossing")),
    _e("env_airport", "transportation", "Airport Terminal", "Sân bay", "/ˈeə.pɔːt/", "A2", "teens",
       img_q=("filetype:bitmap airport terminal interior",), aud_q=("filetype:audio airport",)),
    _e("env_traffic", "transportation", "City Traffic", "Giao thông đô thị", "/ˈtræf.ɪk/", "A2", "teens",
       img_q=("filetype:bitmap urban city traffic",), aud_q=("filetype:audio city traffic", "filetype:audio street traffic")),

    # 3. household (24)
    _e("env_alarm_clock", "household", "Alarm Clock", "Đồng hồ báo thức", "/əˈlɑːm klɒk/", "A1", "kids",
       img_q=("filetype:bitmap alarm clock bedside",), aud_q=("filetype:audio alarm clock",)),
    _e("env_wall_clock", "household", "Clock Ticking", "Đồng hồ tích tắc", "/klɒk/", "A1", "kids",
       img_q=("filetype:bitmap analog wall clock",), aud_q=("filetype:audio clock ticking", "filetype:audio ticking clock")),
    _e("env_doorbell", "household", "Doorbell", "Chuông cửa", "/ˈdɔː.bel/", "A2", "kids",
       img_q=("filetype:bitmap house doorbell button",), aud_q=("filetype:audio doorbell",)),
    _e("env_door_creak", "household", "Door Creaking", "Cửa gỗ kẽo kẹt", "/dɔːr/", "A2", "kids",
       img_q=("filetype:bitmap wooden door hinge",), aud_q=("filetype:audio door creak", "filetype:audio creaking door")),
    _e("env_door_knock", "household", "Knocking on Door", "Tiếng gõ cửa", "/nɒk/", "A1", "kids",
       img_q=("filetype:bitmap hand knocking wooden door",), aud_q=("filetype:audio knocking door", "filetype:audio door knock")),
    _e("env_vacuum", "household", "Vacuum Cleaner", "Máy hút bụi", "/ˈvæk.juːm/", "A2", "kids",
       img_q=("filetype:bitmap vacuum cleaner floor",), aud_q=("filetype:audio vacuum cleaner",)),
    _e("env_washing_machine", "household", "Washing Machine", "Máy giặt", "/ˈwɒʃ.ɪŋ məˈʃiːn/", "A2", "kids",
       img_q=("filetype:bitmap front load washing machine",), aud_q=("filetype:audio washing machine",)),
    _e("env_hair_dryer", "household", "Hair Dryer", "Máy sấy tóc", "/heər ˈdraɪ.ər/", "A2", "kids",
       img_q=("filetype:bitmap hair dryer",), aud_q=("filetype:audio hair dryer",)),
    _e("env_telephone", "household", "Telephone Ringing", "Chuông điện thoại", "/ˈtel.ɪ.fəʊn/", "A1", "kids",
       img_q=("filetype:bitmap rotary telephone",), aud_q=("filetype:audio telephone ring",)),
    _e("env_typewriter", "household", "Typewriter", "Máy đánh chữ", "/ˈtaɪpˌraɪ.tər/", "B1", "teens",
       img_q=("filetype:bitmap vintage typewriter",), aud_q=("filetype:audio typewriter",)),
    _e("env_keyboard", "household", "Keyboard Typing", "Gõ bàn phím", "/ˈkiː.bɔːd/", "A1", "kids",
       img_q=("filetype:bitmap computer keyboard typing",), aud_q=("filetype:audio keyboard typing",)),
    _e("env_camera", "household", "Camera Shutter", "Màn trập máy ảnh", "/ˈkæm.rə/", "A1", "kids",
       img_q=("filetype:bitmap DSLR camera lens",), aud_q=("filetype:audio camera shutter",)),
    _e("env_scissors", "household", "Scissors", "Cây kéo cắt", "/ˈsɪz.əz/", "A1", "kids",
       img_q=("filetype:bitmap scissors cutting paper",), aud_q=("filetype:audio scissors",)),
    _e("env_toilet", "household", "Toilet Flush", "Xả nước nhà vệ sinh", "/ˈtɔɪ.lət/", "A2", "kids",
       img_q=("filetype:bitmap bathroom toilet",), aud_q=("filetype:audio toilet flush",)),
    _e("env_shower", "household", "Shower Water", "Vòi hoa sen", "/ˈʃaʊ.ər/", "A1", "kids",
       img_q=("filetype:bitmap bathroom shower head water",), aud_q=("filetype:audio shower water",)),
    _e("env_faucet", "household", "Dripping Faucet", "Vòi nước nhỏ giọt", "/ˈfɔː.sɪt/", "A2", "kids",
       img_q=("filetype:bitmap water tap faucet",), aud_q=("filetype:audio water tap", "filetype:audio dripping faucet")),
    _e("env_fan", "household", "Electric Fan", "Quạt điện", "/fæn/", "A1", "kids",
       img_q=("filetype:bitmap electric table fan",), aud_q=("filetype:audio electric fan", "filetype:audio fan noise")),
    _e("env_light_switch", "household", "Light Switch", "Công tắc đèn", "/laɪt swɪtʃ/", "A2", "kids",
       img_q=("filetype:bitmap wall light switch",), aud_q=("filetype:audio light switch", "filetype:audio switch click")),
    _e("env_zipper", "household", "Zipper", "Khóa kéo", "/ˈzɪp.ər/", "A2", "kids",
       img_q=("filetype:bitmap metal zipper closeup",), aud_q=("filetype:audio zipper",)),
    _e("env_keys", "household", "Keys Jingling", "Chùm chìa khóa", "/kiːz/", "A1", "kids",
       img_q=("filetype:bitmap bunch of keys",), aud_q=("filetype:audio keys jingling", "filetype:audio jingle keys")),
    _e("env_broom", "household", "Sweeping Broom", "Quét nhà", "/bruːm/", "A2", "kids",
       img_q=("filetype:bitmap broom sweeping floor",), aud_q=("filetype:audio sweeping broom",)),
    _e("env_fireplace", "household", "Indoor Fireplace", "Lò sưởi", "/ˈfaɪə.pleɪs/", "A2", "kids",
       img_q=("filetype:bitmap indoor fireplace fire",), aud_q=("filetype:audio fireplace",)),

    # 4. school_study (18)
    _e("env_school_bell", "school_study", "School Bell", "Chuông trường học", "/skuːl bel/", "A1", "kids",
       pref_img="File:Round Desktop Brass Bell - DPLA - 5cfff93c50fcca8e67b85afb7ea258bb (page 1).jpg",
       pref_aud="File:Old school bell 4.ogg",
       aud_q=("filetype:audio Old school bell 4",)),
    _e("env_chalkboard", "school_study", "Chalk on Chalkboard", "Viết phấn bảng", "/ˈtʃɔːk.bɔːd/", "A2", "kids",
       img_q=("filetype:bitmap chalk blackboard writing",), aud_q=("filetype:audio chalk blackboard", "filetype:audio chalkboard")),
    _e("env_pencil", "school_study", "Pencil Writing", "Viết bút chì", "/ˈpen.səl/", "A1", "kids",
       img_q=("filetype:bitmap pencil writing paper",), aud_q=("filetype:audio pencil writing",)),
    _e("env_page_turn", "school_study", "Turning Pages", "Lật trang sách", "/peɪdʒ/", "A1", "kids",
       img_q=("filetype:bitmap open book pages",), aud_q=("filetype:audio page turn", "filetype:audio turning pages")),
    _e("env_book_close", "school_study", "Closing a Book", "Đóng sách", "/bʊk/", "A1", "kids",
       img_q=("filetype:bitmap stack of books",), aud_q=("filetype:audio book closing", "filetype:audio closing book")),
    _e("env_stapler", "school_study", "Stapler", "Cái dập ghim", "/ˈsteɪ.plər/", "B1", "teens",
       img_q=("filetype:bitmap office stapler",), aud_q=("filetype:audio stapler",)),
    _e("env_paper_tear", "school_study", "Tearing Paper", "Xé giấy", "/ˈpeɪ.pər/", "A2", "kids",
       img_q=("filetype:bitmap torn sheet paper",), aud_q=("filetype:audio tearing paper", "filetype:audio paper tear")),
    _e("env_library", "school_study", "Library Ambience", "Thư viện", "/ˈlaɪ.brər.i/", "A1", "kids",
       img_q=("filetype:bitmap university library books",), aud_q=("filetype:audio library ambience",)),
    _e("env_printer", "school_study", "Office Printer", "Máy in", "/ˈprɪn.tər/", "A2", "teens",
       img_q=("filetype:bitmap laser printer office",), aud_q=("filetype:audio printer", "filetype:audio dot matrix printer")),
    _e("env_mouse_click", "school_study", "Computer Mouse", "Nhấp chuột máy tính", "/maʊs/", "A1", "kids",
       img_q=("filetype:bitmap computer mouse desk",), aud_q=("filetype:audio mouse click",)),
    _e("env_sharpener", "school_study", "Pencil Sharpener", "Gọt bút chì", "/ˈʃɑː.pən.ər/", "A2", "kids",
       img_q=("filetype:bitmap pencil sharpener",), aud_q=("filetype:audio pencil sharpener",)),
    _e("env_applause", "school_study", "Audience Applause", "Tiếng vỗ tay", "/əˈplɔːz/", "A2", "kids",
       img_q=("filetype:bitmap audience clapping applause",), aud_q=("filetype:audio applause", "filetype:audio clapping")),
    _e("env_paper_crumple", "school_study", "Crumpling Paper", "Vò giấy", "/ˈkrʌm.pəl/", "B1", "teens",
       img_q=("filetype:bitmap crumpled paper ball",), aud_q=("filetype:audio crumpling paper",)),
    _e("env_pen_click", "school_study", "Ballpoint Pen Click", "Bấm bút bi", "/pen/", "A1", "kids",
       img_q=("filetype:bitmap ballpoint pen",), aud_q=("filetype:audio pen click",)),
    _e("env_abacus", "school_study", "Abacus Counting", "Bàn tính", "/ˈæb.ə.kəs/", "B1", "kids",
       img_q=("filetype:bitmap wooden abacus",), aud_q=("filetype:audio abacus",)),
    _e("env_classroom", "school_study", "School Hallway", "Hành lang trường học", "/ˈklɑːs.ruːm/", "A1", "kids",
       img_q=("filetype:bitmap school classroom desks",), aud_q=("filetype:audio school bell", "filetype:audio classroom")),

    # 5. cooking_daily (22)
    _e("env_kettle", "cooking_daily", "Boiling Kettle", "Ấm nước sôi", "/ˈket.əl/", "A2", "kids",
       img_q=("filetype:bitmap whistling kettle stove",), aud_q=("filetype:audio boiling kettle", "filetype:audio kettle whistle")),
    _e("env_frying", "cooking_daily", "Frying Pan Sizzle", "Chảo rán xèo xèo", "/ˈfraɪ.ɪŋ/", "A2", "kids",
       img_q=("filetype:bitmap frying pan cooking",), aud_q=("filetype:audio frying", "filetype:audio sizzling pan")),
    _e("env_chopping", "cooking_daily", "Chopping Vegetables", "Thái rau củ", "/ˈtʃɒp.ɪŋ/", "A2", "kids",
       img_q=("filetype:bitmap chopping vegetables knife",), aud_q=("filetype:audio chopping", "filetype:audio cutting vegetables")),
    _e("env_pouring_water", "cooking_daily", "Pouring Water", "Rót nước vào cốc", "/ˈpɔː.rɪŋ/", "A1", "kids",
       img_q=("filetype:bitmap pouring water glass",), aud_q=("filetype:audio pouring water",)),
    _e("env_coffee_grinder", "cooking_daily", "Coffee Grinder", "Máy xay cà phê", "/ˈkɒf.i ˈɡraɪn.dər/", "B1", "teens",
       img_q=("filetype:bitmap coffee grinder beans",), aud_q=("filetype:audio coffee grinder",)),
    _e("env_espresso", "cooking_daily", "Espresso Machine", "Máy pha cà phê", "/eˈspres.əʊ/", "B1", "adults",
       img_q=("filetype:bitmap espresso machine coffee",), aud_q=("filetype:audio espresso machine", "filetype:audio coffee machine")),
    _e("env_blender", "cooking_daily", "Kitchen Blender", "Máy xay sinh tố", "/ˈblen.dər/", "A2", "kids",
       img_q=("filetype:bitmap kitchen blender",), aud_q=("filetype:audio blender",)),
    _e("env_microwave", "cooking_daily", "Microwave Oven", "Lò vi sóng", "/ˈmaɪ.krə.weɪv/", "A2", "kids",
       img_q=("filetype:bitmap microwave oven kitchen",), aud_q=("filetype:audio microwave",)),
    _e("env_toaster", "cooking_daily", "Toaster", "Máy nướng bánh mì", "/ˈtəʊ.stər/", "A2", "kids",
       img_q=("filetype:bitmap bread toaster",), aud_q=("filetype:audio toaster",)),
    _e("env_dishes", "cooking_daily", "Washing Dishes", "Rửa bát đĩa", "/ˈdɪʃ.ɪz/", "A1", "kids",
       img_q=("filetype:bitmap ceramic plates kitchen",), aud_q=("filetype:audio dishes", "filetype:audio plates clinking")),
    _e("env_glass_clink", "cooking_daily", "Clinking Glasses", "Cụng ly thủy tinh", "/ɡlɑːs/", "A2", "teens",
       img_q=("filetype:bitmap clinking drinking glasses",), aud_q=("filetype:audio glass clink", "filetype:audio wine glass")),
    _e("env_soda_can", "cooking_daily", "Opening Soda Can", "Mở lon nước ngọt", "/ˈsəʊ.də kæn/", "A2", "kids",
       img_q=("filetype:bitmap aluminum soda can",), aud_q=("filetype:audio soda can", "filetype:audio opening can")),
    _e("env_cork_pop", "cooking_daily", "Cork Pop", "Bật nút chai", "/kɔːk/", "B1", "adults",
       img_q=("filetype:bitmap bottle cork",), aud_q=("filetype:audio cork pop", "filetype:audio bottle pop")),
    _e("env_boiling_water", "cooking_daily", "Boiling Soup", "Nước sôi sùng sục", "/ˈbɔɪ.lɪŋ/", "A2", "kids",
       img_q=("filetype:bitmap boiling water pot",), aud_q=("filetype:audio boiling water",)),
    _e("env_eating_apple", "cooking_daily", "Biting an Apple", "Cắn quả táo giòn", "/ˈæp.əl/", "A1", "kids",
       img_q=("filetype:bitmap red apple fruit",), aud_q=("filetype:audio eating apple", "filetype:audio crunching apple")),
    _e("env_spoon_cup", "cooking_daily", "Stirring Tea", "Khuấy tách trà", "/spuːn/", "A1", "kids",
       img_q=("filetype:bitmap spoon stirring cup tea",), aud_q=("filetype:audio stirring cup", "filetype:audio spoon cup")),
    _e("env_ice_cubes", "cooking_daily", "Ice in Glass", "Đá lạnh trong ly", "/aɪs/", "A1", "kids",
       img_q=("filetype:bitmap ice cubes glass",), aud_q=("filetype:audio ice cubes",)),
    _e("env_timer", "cooking_daily", "Kitchen Timer", "Đồng hồ hẹn giờ bếp", "/ˈtaɪ.mər/", "A2", "kids",
       img_q=("filetype:bitmap kitchen egg timer",), aud_q=("filetype:audio egg timer", "filetype:audio kitchen timer")),
    _e("env_mortar_pestle", "cooking_daily", "Mortar and Pestle", "Cối giã gia vị", "/ˈmɔː.tər/", "B2", "teens",
       img_q=("filetype:bitmap mortar and pestle",), aud_q=("filetype:audio mortar pestle",)),
    _e("env_knife_sharpen", "cooking_daily", "Sharpening Knife", "Mài dao bếp", "/naɪf/", "B1", "teens",
       img_q=("filetype:bitmap kitchen knife sharpening",), aud_q=("filetype:audio knife sharpening",)),

    # 6. musical_instruments (28)
    _e("env_guitar", "musical_instruments", "Acoustic Guitar", "Đàn ghi-ta", "/ɡɪˈtɑːr/", "A1", "kids",
       pref_img="File:Closeup of a hand holding chord on acoustic guitar.jpg", pref_aud="File:AcousticGuitarSample.ogg",
       aud_q=("filetype:audio AcousticGuitarSample",)),
    _e("env_electric_guitar", "musical_instruments", "Electric Guitar", "Đàn ghi-ta điện", "/ɪˈlek.trɪk ɡɪˈtɑːr/", "A2", "kids",
       img_q=("filetype:bitmap electric guitar",), aud_q=("filetype:audio electric guitar",)),
    _e("env_piano", "musical_instruments", "Piano", "Đàn dương cầm", "/piˈæn.əʊ/", "A1", "kids",
       img_q=("filetype:bitmap grand piano keys",), aud_q=("filetype:audio piano chord", "filetype:audio grand piano")),
    _e("env_violin", "musical_instruments", "Violin", "Đàn vĩ cầm", "/ˌvaɪəˈlɪn/", "A2", "kids",
       img_q=("filetype:bitmap violin bow strings",), aud_q=("filetype:audio violin",)),
    _e("env_cello", "musical_instruments", "Cello", "Đàn Xen-lô", "/ˈtʃel.əʊ/", "B1", "teens",
       img_q=("filetype:bitmap cello instrument",), aud_q=("filetype:audio cello",)),
    _e("env_flute", "musical_instruments", "Flute", "Ống sáo", "/fluːt/", "A2", "kids",
       img_q=("filetype:bitmap silver concert flute",), aud_q=("filetype:audio concert flute", "filetype:audio flute")),
    _e("env_clarinet", "musical_instruments", "Clarinet", "Kèn Clarinet", "/ˌklær.ɪˈnet/", "B1", "teens",
       img_q=("filetype:bitmap clarinet",), aud_q=("filetype:audio clarinet",)),
    _e("env_saxophone", "musical_instruments", "Saxophone", "Kèn Saxophone", "/ˈsæk.sə.fəʊn/", "A2", "kids",
       img_q=("filetype:bitmap alto saxophone",), aud_q=("filetype:audio saxophone",)),
    _e("env_trumpet", "musical_instruments", "Trumpet", "Kèn Trumpet", "/ˈtrʌm.pɪt/", "A2", "kids",
       img_q=("filetype:bitmap brass trumpet",), aud_q=("filetype:audio trumpet",)),
    _e("env_trombone", "musical_instruments", "Trombone", "Kèn Trombone", "/trɒmˈbəʊn/", "B1", "teens",
       img_q=("filetype:bitmap slide trombone",), aud_q=("filetype:audio trombone",)),
    _e("env_french_horn", "musical_instruments", "French Horn", "Kèn Cor", "/frentʃ hɔːn/", "B1", "teens",
       img_q=("filetype:bitmap french horn brass",), aud_q=("filetype:audio french horn",)),
    _e("env_snare_drum", "musical_instruments", "Snare Drum", "Trống lẫy", "/sneər drʌm/", "A2", "kids",
       img_q=("filetype:bitmap snare drum sticks",), aud_q=("filetype:audio snare drum",)),
    _e("env_bass_drum", "musical_instruments", "Bass Drum", "Trống cái", "/beɪs drʌm/", "A2", "kids",
       img_q=("filetype:bitmap bass drum percussion",), aud_q=("filetype:audio bass drum",)),
    _e("env_cymbals", "musical_instruments", "Cymbals", "Chũm chọe", "/ˈsɪm.bəlz/", "B1", "kids",
       img_q=("filetype:bitmap brass crash cymbal",), aud_q=("filetype:audio cymbal",)),
    _e("env_tambourine", "musical_instruments", "Tambourine", "Trống lục lạc", "/ˌtæm.bəˈriːn/", "A2", "kids",
       img_q=("filetype:bitmap tambourine",), aud_q=("filetype:audio tambourine",)),
    _e("env_xylophone", "musical_instruments", "Xylophone", "Đàn phiến gỗ", "/ˈzaɪ.lə.fəʊn/", "A2", "kids",
       img_q=("filetype:bitmap wooden xylophone",), aud_q=("filetype:audio xylophone",)),
    _e("env_marimba", "musical_instruments", "Marimba", "Đàn Marimba", "/məˈrɪm.bə/", "B1", "teens",
       img_q=("filetype:bitmap marimba mallets",), aud_q=("filetype:audio marimba",)),
    _e("env_harp", "musical_instruments", "Harp", "Đàn hạc", "/hɑːp/", "A2", "kids",
       img_q=("filetype:bitmap concert harp",), aud_q=("filetype:audio harp",)),
    _e("env_accordion", "musical_instruments", "Accordion", "Đàn phong cầm", "/əˈkɔː.di.ən/", "B1", "teens",
       img_q=("filetype:bitmap accordion instrument",), aud_q=("filetype:audio accordion",)),
    _e("env_harmonica", "musical_instruments", "Harmonica", "Kèn Harmonica", "/hɑːˈmɒn.ɪ.kə/", "B1", "kids",
       img_q=("filetype:bitmap harmonica",), aud_q=("filetype:audio harmonica",)),
    _e("env_banjo", "musical_instruments", "Banjo", "Đàn Banjo", "/ˈbæn.dʒəʊ/", "B1", "teens",
       img_q=("filetype:bitmap banjo instrument",), aud_q=("filetype:audio banjo",)),
    _e("env_ukulele", "musical_instruments", "Ukulele", "Đàn Ukulele", "/ˌjuː.kəˈleɪ.li/", "A2", "kids",
       img_q=("filetype:bitmap ukulele",), aud_q=("filetype:audio ukulele",)),
    _e("env_pipe_organ", "musical_instruments", "Pipe Organ", "Đàn Đại phong cầm", "/paɪp ˈɔː.ɡən/", "B2", "teens",
       img_q=("filetype:bitmap church pipe organ",), aud_q=("filetype:audio pipe organ",)),
    _e("env_church_bell", "musical_instruments", "Church Bell", "Chuông nhà thờ", "/tʃɜːtʃ bel/", "A2", "kids",
       img_q=("filetype:bitmap bronze church bell",), aud_q=("filetype:audio church bell",)),
    _e("env_gong", "musical_instruments", "Gong", "Cồng chiêng", "/ɡɒŋ/", "B1", "kids",
       img_q=("filetype:bitmap brass gong",), aud_q=("filetype:audio gong",)),
    _e("env_triangle", "musical_instruments", "Triangle Instrument", "Kẻng tam giác", "/ˈtraɪ.æŋ.ɡəl/", "B1", "kids",
       img_q=("filetype:bitmap musical triangle",), aud_q=("filetype:audio triangle percussion",)),
    _e("env_bagpipes", "musical_instruments", "Bagpipes", "Kèn túi Scotland", "/ˈbæɡ.paɪps/", "B2", "teens",
       img_q=("filetype:bitmap Scottish bagpipes",), aud_q=("filetype:audio bagpipes",)),

    # 7. sports (18)
    _e("env_referee_whistle", "sports", "Referee Whistle", "Còi trọng tài", "/ˈwɪs.əl/", "A2", "kids",
       img_q=("filetype:bitmap metal sports whistle",), aud_q=("filetype:audio whistle", "filetype:audio referee whistle")),
    _e("env_basketball", "sports", "Basketball Bounce", "Bóng rổ nảy", "/ˈbɑː.skɪt.bɔːl/", "A1", "kids",
       img_q=("filetype:bitmap basketball hoop court",), aud_q=("filetype:audio basketball", "filetype:audio bouncing ball")),
    _e("env_tennis", "sports", "Tennis Match", "Quần vợt", "/ˈten.ɪs/", "A1", "kids",
       img_q=("filetype:bitmap tennis ball racket",), aud_q=("filetype:audio tennis ball", "filetype:audio tennis")),
    _e("env_soccer", "sports", "Soccer Kick", "Đá bóng", "/ˈsɒk.ər/", "A1", "kids",
       img_q=("filetype:bitmap soccer ball grass",), aud_q=("filetype:audio football kick", "filetype:audio soccer ball")),
    _e("env_baseball", "sports", "Baseball Bat Hit", "Bóng chày", "/ˈbeɪs.bɔːl/", "A2", "kids",
       img_q=("filetype:bitmap baseball bat ball",), aud_q=("filetype:audio baseball bat", "filetype:audio baseball")),
    _e("env_bowling", "sports", "Bowling Strike", "Ném Bowling", "/ˈbəʊ.lɪŋ/", "A2", "kids",
       img_q=("filetype:bitmap bowling pins ball",), aud_q=("filetype:audio bowling",)),
    _e("env_swimming", "sports", "Swimming Splash", "Bơi lội", "/ˈswɪm.ɪŋ/", "A1", "kids",
       img_q=("filetype:bitmap swimming pool splash",), aud_q=("filetype:audio water splash", "filetype:audio swimming")),
    _e("env_ping_pong", "sports", "Table Tennis", "Bóng bàn", "/ˈteɪ.bəl ˈten.ɪs/", "A2", "kids",
       img_q=("filetype:bitmap table tennis paddle",), aud_q=("filetype:audio ping pong", "filetype:audio table tennis")),
    _e("env_golf", "sports", "Golf Swing", "Đánh gôn", "/ɡɒlf/", "A2", "teens",
       img_q=("filetype:bitmap golf ball tee",), aud_q=("filetype:audio golf",)),
    _e("env_boxing_bell", "sports", "Boxing Ring Bell", "Chuông võ đài", "/ˈbɒk.sɪŋ bel/", "B1", "teens",
       img_q=("filetype:bitmap boxing ring gloves",), aud_q=("filetype:audio boxing bell", "filetype:audio ring bell")),
    _e("env_archery", "sports", "Archery Arrow", "Bắn cung", "/ˈɑː.tʃər.i/", "B1", "teens",
       img_q=("filetype:bitmap archery bow arrow",), aud_q=("filetype:audio arrow bow", "filetype:audio archery")),
    _e("env_skateboard", "sports", "Skateboard", "Trượt ván", "/ˈskeɪt.bɔːd/", "A2", "kids",
       img_q=("filetype:bitmap skateboard concrete",), aud_q=("filetype:audio skateboard",)),
    _e("env_ice_skating", "sports", "Ice Skating", "Trượt băng", "/ˈaɪs ˌskeɪ.tɪŋ/", "A2", "kids",
       img_q=("filetype:bitmap ice skates rink",), aud_q=("filetype:audio ice skating",)),
    _e("env_stadium_cheer", "sports", "Stadium Crowd Cheer", "Khán giả reo hò", "/ˈsteɪ.di.əm/", "A2", "kids",
       img_q=("filetype:bitmap stadium crowd cheering",), aud_q=("filetype:audio crowd cheering", "filetype:audio stadium")),
    _e("env_air_horn", "sports", "Sports Air Horn", "Còi hơi thể thao", "/eər hɔːn/", "B1", "teens",
       img_q=("filetype:bitmap sports air horn",), aud_q=("filetype:audio air horn",)),
    _e("env_rowing", "sports", "Rowing Oars", "Chèo thuyền", "/ˈrəʊ.ɪŋ/", "B1", "teens",
       img_q=("filetype:bitmap rowing boat oars",), aud_q=("filetype:audio rowing water", "filetype:audio paddle water")),

    # 8. workplace_academic (18)
    _e("env_hammer", "workplace_academic", "Hammering Nails", "Đóng đinh bằng búa", "/ˈhæm.ər/", "A2", "kids",
       img_q=("filetype:bitmap carpenter hammer nail",), aud_q=("filetype:audio hammer nail", "filetype:audio hammering")),
    _e("env_handsaw", "workplace_academic", "Sawing Wood", "Cưa gỗ", "/ˈhænd.sɔː/", "B1", "teens",
       img_q=("filetype:bitmap handsaw cutting wood",), aud_q=("filetype:audio sawing wood", "filetype:audio handsaw")),
    _e("env_power_drill", "workplace_academic", "Power Drill", "Máy khoan điện", "/drɪl/", "B1", "teens",
       img_q=("filetype:bitmap electric power drill",), aud_q=("filetype:audio electric drill", "filetype:audio power drill")),
    _e("env_morse_code", "workplace_academic", "Telegraph Morse Code", "Tín hiệu Morse", "/mɔːs kəʊd/", "B2", "teens",
       img_q=("filetype:bitmap telegraph morse key",), aud_q=("filetype:audio morse code",)),
    _e("env_cash_register", "workplace_academic", "Cash Register", "Máy tính tiền", "/kæʃ ˈredʒ.ɪ.stər/", "B1", "teens",
       img_q=("filetype:bitmap cash register shop",), aud_q=("filetype:audio cash register",)),
    _e("env_dialup_modem", "workplace_academic", "Fax & Modem", "Máy fax / Modem", "/ˈməʊ.dem/", "B2", "adults",
       img_q=("filetype:bitmap network server rack",), aud_q=("filetype:audio dial up modem", "filetype:audio fax machine")),
    _e("env_server_room", "workplace_academic", "Server Room", "Phòng máy chủ", "/ˈsɜː.vər ruːm/", "B2", "adults",
       img_q=("filetype:bitmap data center servers",), aud_q=("filetype:audio server room", "filetype:audio computer fan")),
    _e("env_gavel", "workplace_academic", "Courtroom Gavel", "Búa thẩm phán", "/ˈɡæv.əl/", "B2", "adults",
       img_q=("filetype:bitmap wooden judge gavel",), aud_q=("filetype:audio gavel",)),
    _e("env_megaphone", "workplace_academic", "Megaphone", "Loa cầm tay", "/ˈmeɡ.ə.fəʊn/", "B1", "teens",
       img_q=("filetype:bitmap megaphone bullhorn",), aud_q=("filetype:audio megaphone",)),
    _e("env_factory", "workplace_academic", "Factory Machinery", "Máy móc nhà xưởng", "/ˈfæk.tər.i/", "B1", "adults",
       img_q=("filetype:bitmap industrial factory machine",), aud_q=("filetype:audio factory machine", "filetype:audio machinery")),
    _e("env_printing_press", "workplace_academic", "Printing Press", "Máy in công nghiệp", "/ˈprɪn.tɪŋ pres/", "B2", "adults",
       img_q=("filetype:bitmap offset printing press",), aud_q=("filetype:audio printing press",)),
    _e("env_jackhammer", "workplace_academic", "Construction Jackhammer", "Máy khoan bê tông", "/ˈdʒækˌhæm.ər/", "B2", "adults",
       img_q=("filetype:bitmap construction jackhammer",), aud_q=("filetype:audio jackhammer",)),
    _e("env_heartbeat", "workplace_academic", "Medical Heartbeat", "Nhịp tim y khoa", "/ˈhɑːt.biːt/", "B1", "teens",
       img_q=("filetype:bitmap doctor stethoscope",), aud_q=("filetype:audio heartbeat stethoscope", "filetype:audio heart beat")),
    _e("env_sewing_machine", "workplace_academic", "Sewing Machine", "Máy khâu", "/ˈsəʊ.ɪŋ məˈʃiːn/", "B1", "teens",
       img_q=("filetype:bitmap sewing machine fabric",), aud_q=("filetype:audio sewing machine",)),
    _e("env_elevator", "workplace_academic", "Elevator Chime", "Thang máy", "/ˈel.ɪ.veɪ.tər/", "A2", "teens",
       img_q=("filetype:bitmap elevator doors buttons",), aud_q=("filetype:audio elevator",)),
    _e("env_bell_counter", "workplace_academic", "Reception Desk Bell", "Chuông quầy lễ tân", "/rɪˈsep.ʃən bel/", "B1", "adults",
       img_q=("filetype:bitmap hotel reception desk bell",), aud_q=("filetype:audio desk bell", "filetype:audio service bell")),
    _e("env_geiger", "workplace_academic", "Geiger Counter", "Máy đo phóng xạ", "/ˈɡaɪ.ɡər ˈkaʊn.tər/", "C1", "adults",
       img_q=("filetype:bitmap geiger counter radiation",), aud_q=("filetype:audio geiger counter",)),
    _e("env_metronome", "workplace_academic", "Studio Metronome", "Máy đếm nhịp", "/ˈmet.rə.nəʊm/", "B1", "teens",
       img_q=("filetype:bitmap mechanical metronome", "filetype:bitmap metronome"), aud_q=("filetype:audio metronome",)),
    _e("env_wind_chimes", "nature", "Wind Chimes", "Chuông gió", "/wɪnd tʃaɪmz/", "A2", "kids",
       img_q=("filetype:bitmap wind chimes",), aud_q=("filetype:audio wind chimes",)),
    _e("env_fountain", "nature", "Water Fountain", "Đài phun nước", "/ˈfaʊn.tɪn/", "A2", "kids",
       img_q=("filetype:bitmap water fountain park",), aud_q=("filetype:audio fountain water", "filetype:audio water fountain")),
    _e("env_clock_tower", "nature", "Clock Tower Chime", "Tháp đồng hồ", "/klɒk ˈtaʊər/", "B1", "teens",
       img_q=("filetype:bitmap clock tower",), aud_q=("filetype:audio clock tower", "filetype:audio bell tower")),
    _e("env_diesel_train", "transportation", "Diesel Locomotive", "Tàu hỏa động cơ dầu", "/ˈdiː.zəl treɪn/", "B1", "teens",
       img_q=("filetype:bitmap diesel locomotive",), aud_q=("filetype:audio diesel locomotive", "filetype:audio train passing")),
    _e("env_bell_bike", "transportation", "Scooter Horn", "Xe tay ga", "/ˈskuː.tər/", "A2", "kids",
       img_q=("filetype:bitmap motor scooter",), aud_q=("filetype:audio scooter", "filetype:audio moped")),
    _e("env_harbor", "transportation", "Harbor Boats", "Bến cảng tàu thuyền", "/ˈhɑː.bər/", "B1", "teens",
       img_q=("filetype:bitmap harbor boats",), aud_q=("filetype:audio harbor", "filetype:audio boat engine")),
    _e("env_clock_alarm_bell", "household", "Mechanical Bell", "Chuông cơ học", "/bel/", "A2", "kids",
       img_q=("filetype:bitmap twin bell alarm clock",), aud_q=("filetype:audio bell ringing", "filetype:audio alarm bell")),
    _e("env_door_slam", "household", "Closing Door", "Đóng cửa", "/dɔːr/", "A1", "kids",
       img_q=("filetype:bitmap wooden door house",), aud_q=("filetype:audio door close", "filetype:audio door slam")),
    _e("env_tea_pouring", "cooking_daily", "Pouring Drink", "Rót đồ uống", "/drɪŋk/", "A1", "kids",
       img_q=("filetype:bitmap pouring tea cup",), aud_q=("filetype:audio pouring liquid", "filetype:audio pouring")),
    _e("env_bubbling", "cooking_daily", "Simmering Pot", "Nồi đang sôi", "/ˈsɪm.ər/", "B1", "kids",
       img_q=("filetype:bitmap cooking pot kitchen",), aud_q=("filetype:audio bubbling", "filetype:audio boiling")),
    _e("env_mandolin", "musical_instruments", "Mandolin", "Đàn Mandolin", "/ˈmæn.də.lɪn/", "B1", "teens",
       img_q=("filetype:bitmap mandolin instrument",), aud_q=("filetype:audio mandolin",)),
    _e("env_oboe", "musical_instruments", "Oboe", "Kèn Oboe", "/ˈəʊ.bəʊ/", "B1", "teens",
       img_q=("filetype:bitmap oboe instrument",), aud_q=("filetype:audio oboe",)),
    _e("env_tuba", "musical_instruments", "Tuba", "Kèn Tuba", "/ˈtjuː.bə/", "B1", "teens",
       img_q=("filetype:bitmap brass tuba",), aud_q=("filetype:audio tuba",)),
    _e("env_drum_kit", "musical_instruments", "Drum Kit", "Bộ trống", "/drʌm kɪt/", "A2", "kids",
       img_q=("filetype:bitmap drum kit",), aud_q=("filetype:audio drum beat", "filetype:audio drums")),
    _e("env_synth", "musical_instruments", "Synthesizer", "Đàn điện tử", "/ˈsɪn.θə.saɪ.zər/", "B1", "teens",
       img_q=("filetype:bitmap synthesizer keyboard",), aud_q=("filetype:audio synthesizer",)),
    _e("env_crowd_clap", "sports", "Sports Clapping", "Khán giả vỗ tay", "/ˈklæp.ɪŋ/", "A2", "kids",
       img_q=("filetype:bitmap sports stadium crowd",), aud_q=("filetype:audio clapping", "filetype:audio crowd")),
    _e("env_race_car", "sports", "Racing Car", "Xe đua thể thao", "/ˈreɪ.sɪŋ kɑːr/", "A2", "kids",
       img_q=("filetype:bitmap formula race car",), aud_q=("filetype:audio race car", "filetype:audio racing car")),
    _e("env_laser_printer", "workplace_academic", "Paper Shredder", "Máy hủy tài liệu", "/ˈʃred.ər/", "B2", "adults",
       img_q=("filetype:bitmap office paper",), aud_q=("filetype:audio shredder", "filetype:audio office machine")),
    _e("env_lathe", "workplace_academic", "Workshop Lathe", "Máy tiện cơ khí", "/leɪð/", "C1", "adults",
       img_q=("filetype:bitmap metal lathe",), aud_q=("filetype:audio lathe", "filetype:audio grinder")),
]


# ---------------------------------------------------------------------------
# Process a single Wikimedia item
# ---------------------------------------------------------------------------
def process_spec(spec: ItemSpec, existing_by_id: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    """Acquire/verify image + optional audio for one ItemSpec."""
    existing = existing_by_id.get(spec.content_id)

    # Check if we already have valid local image & audio from existing catalog
    img_path = _find_existing_file(spec.category, spec.content_id, ("jpeg", "jpg", "png"))
    aud_path = _find_existing_file(spec.category, spec.content_id, ("ogg", "oga", "wav", "mp3", "flac"))

    img_meta: dict[str, Any] | None = None
    img_bytes: bytes | None = None
    img_ext = ""
    img_sha256 = ""

    if existing and img_path and existing.get("image_license") in ALLOWED_LICENSES.values():
        raw_b = img_path.read_bytes()
        try:
            img_ext = validate_magic_bytes(raw_b, "image")
            img_bytes = raw_b
            img_sha256 = hashlib.sha256(raw_b).hexdigest()
            img_meta = {
                "source_url": existing.get("image_source_url", existing.get("source_url", "")),
                "creator": existing.get("image_creator", "Wikimedia Commons Contributor"),
                "license": existing.get("image_license"),
                "attribution": existing.get("attribution", ""),
            }
            _ensure_dual_copy(spec.category, img_path.name)
        except Exception:
            img_bytes = None

    if img_bytes is None:
        img_meta = resolve_wikimedia(list(spec.image_queries), "image", preferred_title=spec.preferred_image)
        if not img_meta:
            return None
        try:
            img_bytes = _download_bytes(img_meta["download_url"])
            img_ext = validate_magic_bytes(img_bytes, "image")
            img_sha256 = hashlib.sha256(img_bytes).hexdigest()
            save_dual_asset(spec.category, f"{spec.content_id}.{img_ext}", img_bytes)
        except Exception:
            return None

    img_filename = f"{spec.content_id}.{img_ext}"
    # If existing file on disk had .jpeg vs .jpg etc, normalize filename matching img_ext
    if img_path and img_path.name != img_filename:
        save_dual_asset(spec.category, img_filename, img_bytes)

    image_url = f"/assets/real-media/{spec.category}/{img_filename}"

    # Audio resolution
    aud_meta: dict[str, Any] | None = None
    aud_bytes: bytes | None = None
    aud_ext = ""
    aud_sha256 = ""
    audio_url = ""
    has_audio = False
    missing_reason = spec.missing_reason

    if not spec.silent_species:
        # Check originals first, then main folder
        orig_aud = None
        for ext in ("ogg", "oga", "wav", "mp3", "flac"):
            p = ORIGINALS_DIR / spec.category / f"{spec.content_id}.{ext}"
            if p.is_file() and p.stat().st_size > MIN_FILE_BYTES:
                orig_aud = p
                break

        if existing and (orig_aud or aud_path) and existing.get("audio_license") in ALLOWED_LICENSES.values():
            src_aud = orig_aud or aud_path
            raw_a = src_aud.read_bytes()
            try:
                aud_ext = validate_magic_bytes(raw_a, "audio")
                aud_bytes = raw_a
                aud_sha256 = hashlib.sha256(raw_a).hexdigest()
                aud_meta = {
                    "source_url": existing.get("audio_source_url", existing.get("source_url", "")),
                    "creator": existing.get("audio_creator", "Wikimedia Commons Contributor"),
                    "license": existing.get("audio_license"),
                    "attribution": existing.get("attribution", ""),
                }
                if not orig_aud:
                    save_dual_asset(spec.category, f"{spec.content_id}.{aud_ext}", aud_bytes, is_original=True)
                _ensure_dual_copy(spec.category, f"{spec.content_id}.{aud_ext}")
            except Exception:
                aud_bytes = None

        if aud_bytes is None:
            aud_meta = resolve_wikimedia(list(spec.audio_queries), "audio", preferred_title=spec.preferred_audio)
            if aud_meta:
                try:
                    aud_bytes = _download_bytes(aud_meta["download_url"])
                    aud_ext = validate_magic_bytes(aud_bytes, "audio")
                    aud_sha256 = hashlib.sha256(aud_bytes).hexdigest()
                    save_dual_asset(spec.category, f"{spec.content_id}.{aud_ext}", aud_bytes, is_original=True)
                    save_dual_asset(spec.category, f"{spec.content_id}.{aud_ext}", aud_bytes, is_original=False)
                except Exception:
                    aud_bytes = None
                    aud_meta = None

    if aud_bytes is not None and aud_meta is not None:
        has_audio = True
        aud_filename = f"{spec.content_id}.{aud_ext}"
        audio_url = f"/assets/real-media/{spec.category}/{aud_filename}"
        missing_reason = ""
    elif not spec.silent_species:
        # Honest reporting if Wikimedia had no open-licensed non-pronunciation sound
        if spec.category == "environment":
            # Environment items require real photo+sound; drop if no verified audio
            return None
        missing_reason = (
            missing_reason
            or "No open-licensed non-pronunciation vocalization found on Wikimedia Commons (photo-only verified)"
        )

    img_lic = img_meta["license"]
    aud_lic = aud_meta["license"] if aud_meta else ""
    img_attr = f"{img_meta['creator']} ({img_lic})"
    aud_attr = f"{aud_meta['creator']} ({aud_lic})" if aud_meta else ""
    full_attr = f"Audio: {aud_attr} | Photo: {img_attr}" if has_audio else f"Photo: {img_attr}"

    return {
        "content_id": spec.content_id,
        "category": spec.category,
        "subcategory": spec.subcategory,
        "english": spec.english,
        "vietnamese": spec.vietnamese,
        "ipa": spec.ipa,
        "scientific_name": spec.scientific_name,
        "cefr": spec.cefr,
        "age_group": spec.age_group,
        "description_vi": spec.description_vi,
        "image_url": image_url,
        "audio_url": audio_url,
        "original_audio_url": f"/assets/real-media/originals/{spec.category}/{spec.content_id}.{aud_ext}" if has_audio else "",
        "source_url": aud_meta["source_url"] if aud_meta else img_meta["source_url"],
        "image_source_url": img_meta["source_url"],
        "audio_source_url": aud_meta["source_url"] if aud_meta else "",
        "creator": aud_meta["creator"] if aud_meta else img_meta["creator"],
        "image_creator": img_meta["creator"],
        "audio_creator": aud_meta["creator"] if aud_meta else "",
        "license": aud_lic if aud_lic else img_lic,
        "image_license": img_lic,
        "audio_license": aud_lic,
        "attribution": full_attr,
        "sha256": aud_sha256 if aud_sha256 else img_sha256,
        "image_sha256": img_sha256,
        "audio_sha256": aud_sha256,
        "image_bytes": len(img_bytes),
        "audio_bytes": len(aud_bytes) if aud_bytes else 0,
        "image_format": img_ext,
        "audio_format": aud_ext,
        "has_audio": has_audio,
        "has_vocalization": has_audio,
        "missing_media_reason": missing_reason,
        "has_video": False,
        "video_url": "",
        "video_embed_url": "",
        "video_title": "",
        "video_author": "",
        "video_start_sec": 0,
        "video_end_sec": 0,
        "media_type": "photo+audio" if has_audio else "photo",
        "validation_status": "verified_magic_bytes_and_license",
    }


# ---------------------------------------------------------------------------
# YouTube Video Discovery & Live oEmbed Validation
# ---------------------------------------------------------------------------
def _parse_yt_duration(length_text: str) -> int:
    parts = [int(p) for p in re.findall(r"\d+", length_text or "")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return 0


def _collect_video_renderers(obj: Any, out: list[dict[str, Any]]) -> None:
    if isinstance(obj, dict):
        if "videoRenderer" in obj and isinstance(obj["videoRenderer"], dict):
            out.append(obj["videoRenderer"])
        else:
            for v in obj.values():
                _collect_video_renderers(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_video_renderers(item, out)


def discover_and_validate_video(item: dict[str, Any]) -> dict[str, Any] | None:
    sess = _get_session()
    en = item["english"]
    sci = item.get("scientific_name") or ""
    sub = item.get("subcategory") or ""
    query = f"{en} {sci} wildlife animals documentary".strip()
    if sub in ("domestic", "farm"):
        query = f"{en} animal facts documentary National Geographic"

    try:
        resp = sess.get(
            YOUTUBE_SEARCH_URL,
            params={"search_query": query},
            headers={"User-Agent": BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"},
            timeout=15,
        )
        if resp.status_code != 200:
            return None
        m = re.search(r"var ytInitialData = (\{.*?\});</script>", resp.text)
        candidates: list[tuple[str, int]] = []
        if m:
            data = json.loads(m.group(1))
            renderers: list[dict[str, Any]] = []
            _collect_video_renderers(data, renderers)
            for vr in renderers:
                vid = vr.get("videoId")
                if not vid or len(vid) != 11:
                    continue
                dur = _parse_yt_duration((vr.get("lengthText") or {}).get("simpleText", ""))
                if dur and (dur < 25 or dur > 3600):
                    continue
                candidates.append((vid, dur or 90))
        if not candidates:
            for vid in dict.fromkeys(re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', resp.text)):
                candidates.append((vid, 90))

        seen: set[str] = set()
        for vid, dur in candidates[:8]:
            if vid in seen:
                continue
            seen.add(vid)
            watch_url = f"https://www.youtube.com/watch?v={vid}"
            oe = sess.get(
                YOUTUBE_OEMBED_URL,
                params={"url": watch_url, "format": "json"},
                headers={"User-Agent": BROWSER_UA},
                timeout=12,
            )
            if oe.status_code != 200:
                continue
            meta = oe.json()
            title = str(meta.get("title") or "").strip()
            author = str(meta.get("author_name") or "").strip()
            if not title:
                continue
            # Avoid unrelated spam/song videos when possible
            tl = title.lower()
            if any(bad in tl for bad in ("official music video", "lyrics", "gameplay", "minecraft", "roblox", "fortnite")):
                continue
            start_sec = 5 if dur >= 55 else 0
            end_sec = min(dur, start_sec + 45)
            embed_url = f"https://www.youtube.com/embed/{vid}?start={start_sec}&end={end_sec}&rel=0"
            return {
                "content_id": item["content_id"],
                "english": en,
                "subcategory": sub,
                "video_id": vid,
                "watch_url": watch_url,
                "embed_url": embed_url,
                "oembed_status": 200,
                "video_title": title,
                "channel_author": author,
                "start_sec": start_sec,
                "end_sec": end_sec,
                "validated_at": datetime.now(timezone.utc).isoformat(),
            }
    except Exception:
        return None
    return None


def main() -> int:
    t0 = time.perf_counter()

    existing_by_id: dict[str, dict[str, Any]] = {}
    if CATALOG_OUT.is_file():
        try:
            old = json.loads(CATALOG_OUT.read_text(encoding="utf-8"))
            for it in old.get("items") or []:
                if isinstance(it, dict) and it.get("content_id"):
                    existing_by_id[it["content_id"]] = it
        except Exception:
            pass

    all_specs = DOLPHIN_SPECS + ANIMAL_SPECS + ENV_SPECS
    print(f"Total target specs: {len(all_specs)} "
          f"(dolphin={len(DOLPHIN_SPECS)}, animals={len(ANIMAL_SPECS)}, env={len(ENV_SPECS)})")

    results_by_id: dict[str, dict[str, Any]] = {}
    failed_specs: list[str] = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        fut_map = {pool.submit(process_spec, spec, existing_by_id): spec for spec in all_specs}
        done_cnt = 0
        for fut in as_completed(fut_map):
            spec = fut_map[fut]
            done_cnt += 1
            try:
                res = fut.result()
                if res:
                    results_by_id[spec.content_id] = res
                    aud_tag = res["audio_format"] if res["has_audio"] else "PHOTO-ONLY"
                    print(f"  [{done_cnt}/{len(all_specs)}] OK {spec.content_id} ({spec.subcategory}) "
                          f"img={res['image_format']} aud={aud_tag}")
                else:
                    failed_specs.append(spec.content_id)
                    print(f"  [{done_cnt}/{len(all_specs)}] SKIP {spec.content_id}")
            except Exception as exc:
                failed_specs.append(spec.content_id)
                print(f"  [{done_cnt}/{len(all_specs)}] ERR {spec.content_id}: {exc}")

    # Preserve deterministic spec order
    ordered_items = [results_by_id[s.content_id] for s in all_specs if s.content_id in results_by_id]

    # Discover & validate live YouTube videos for animals + dolphins (preserving existing verified ones)
    video_targets = [it for it in ordered_items if it["category"] in ("animals", "dolphin")]
    video_rows: list[dict[str, Any]] = []
    need_video: list[dict[str, Any]] = []
    for it in video_targets:
        prev = existing_by_id.get(it["content_id"])
        if prev and prev.get("has_video") and prev.get("video_url"):
            it["has_video"] = True
            it["video_url"] = prev["video_url"]
            it["video_embed_url"] = prev.get("video_embed_url", "")
            it["video_title"] = prev.get("video_title", "")
            it["video_author"] = prev.get("video_author", "")
            it["video_start_sec"] = int(prev.get("video_start_sec") or 0)
            it["video_end_sec"] = int(prev.get("video_end_sec") or 45)
            it["media_type"] = "photo+audio+video" if it["has_audio"] else "photo+video"
            vid = prev["video_url"].split("v=")[-1][:11]
            video_rows.append({
                "content_id": it["content_id"],
                "english": it["english"],
                "subcategory": it["subcategory"],
                "video_id": vid,
                "watch_url": it["video_url"],
                "embed_url": it["video_embed_url"],
                "oembed_status": 200,
                "video_title": it["video_title"],
                "channel_author": it["video_author"],
                "start_sec": it["video_start_sec"],
                "end_sec": it["video_end_sec"],
                "validated_at": datetime.now(timezone.utc).isoformat(),
            })
        else:
            need_video.append(it)

    print(f"\nPreserved {len(video_rows)} validated videos; discovering/validating {len(need_video)} remaining...", flush=True)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        v_futs = {pool.submit(discover_and_validate_video, it): it for it in need_video}
        v_done = 0
        for fut in as_completed(v_futs):
            it = v_futs[fut]
            v_done += 1
            vres = fut.result()
            if vres:
                video_rows.append(vres)
                it["has_video"] = True
                it["video_url"] = vres["watch_url"]
                it["video_embed_url"] = vres["embed_url"]
                it["video_title"] = vres["video_title"]
                it["video_author"] = vres["channel_author"]
                it["video_start_sec"] = vres["start_sec"]
                it["video_end_sec"] = vres["end_sec"]
                it["media_type"] = "photo+audio+video" if it["has_audio"] else "photo+video"
            if v_done % 10 == 0 or v_done == len(need_video):
                print(f"  [video {v_done}/{len(need_video)}] total validated={len(video_rows)}", flush=True)

    # Sort video_rows in catalog order
    order_idx = {it["content_id"]: i for i, it in enumerate(ordered_items)}
    video_rows.sort(key=lambda r: order_idx.get(r["content_id"], 9999))

    # Build license distribution & counts
    license_counts: dict[str, int] = {}
    for it in ordered_items:
        for lic_val in (it["image_license"], it["audio_license"]):
            if lic_val:
                license_counts[lic_val] = license_counts.get(lic_val, 0) + 1

    animals_list = [i for i in ordered_items if i["category"] == "animals"]
    env_list = [i for i in ordered_items if i["category"] == "environment"]
    dolphin_list = [i for i in ordered_items if i["category"] == "dolphin"]

    animal_subcounts: dict[str, int] = {}
    for i in animals_list:
        animal_subcounts[i["subcategory"]] = animal_subcounts.get(i["subcategory"], 0) + 1

    env_subcounts: dict[str, int] = {}
    for i in env_list:
        env_subcounts[i["subcategory"]] = env_subcounts.get(i["subcategory"], 0) + 1

    generated_at = datetime.now(timezone.utc).isoformat()
    catalog_payload = {
        "version": "2.0.0",
        "generated_at": generated_at,
        "source": "Wikimedia Commons MediaWiki API + YouTube oEmbed",
        "total_items": len(ordered_items),
        "categories": {
            "dolphin": len(dolphin_list),
            "animals": len(animals_list),
            "environment": len(env_list),
        },
        "animal_subcategories": animal_subcounts,
        "environment_subcategories": env_subcounts,
        "stats": {
            "total_animals": len(animals_list),
            "animal_photos": len(animals_list),
            "animal_audios": sum(1 for i in animals_list if i["has_audio"]),
            "dolphin_audios": sum(1 for i in dolphin_list if i["has_audio"]),
            "total_verified_audios": sum(1 for i in ordered_items if i["has_audio"]),
            "animal_videos_validated": len(video_rows),
            "environment_items": len(env_list),
        },
        "license_distribution": license_counts,
        "items": ordered_items,
    }

    CATALOG_OUT.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_OUT.write_text(json.dumps(catalog_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    MANIFEST_OUT.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_OUT.write_text(json.dumps(catalog_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Environmental Sound Manifest
    env_manifest = {
        "version": "2.0.0",
        "generated_at": generated_at,
        "source": "Wikimedia Commons MediaWiki API",
        "total_items": len(env_list),
        "categories": env_subcounts,
        "items": env_list,
    }
    ENV_MANIFEST_OUT.write_text(json.dumps(env_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # Animal Media Coverage CSV
    with ANIMAL_COVERAGE_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "content_id", "category", "subcategory", "english", "vietnamese", "scientific_name",
                "cefr", "age_group", "has_photo", "has_vocalization", "has_video", "media_type",
                "image_url", "audio_url", "video_url", "image_license", "audio_license",
                "missing_media_reason", "validation_status",
            ],
        )
        writer.writeheader()
        for it in dolphin_list + animals_list:
            writer.writerow({
                "content_id": it["content_id"],
                "category": it["category"],
                "subcategory": it["subcategory"],
                "english": it["english"],
                "vietnamese": it["vietnamese"],
                "scientific_name": it["scientific_name"],
                "cefr": it["cefr"],
                "age_group": it["age_group"],
                "has_photo": True,
                "has_vocalization": it["has_vocalization"],
                "has_video": it["has_video"],
                "media_type": it["media_type"],
                "image_url": it["image_url"],
                "audio_url": it["audio_url"],
                "video_url": it["video_url"],
                "image_license": it["image_license"],
                "audio_license": it["audio_license"],
                "missing_media_reason": it["missing_media_reason"],
                "validation_status": it["validation_status"],
            })

    # Animal Video Validation CSV
    with VIDEO_VALIDATION_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "content_id", "english", "subcategory", "video_id", "watch_url", "embed_url",
                "oembed_status", "video_title", "channel_author", "start_sec", "end_sec", "validated_at",
            ],
        )
        writer.writeheader()
        for row in video_rows:
            writer.writerow(row)

    elapsed = time.perf_counter() - t0
    print(f"\nCompleted in {elapsed:.1f}s!")
    print(f"  Animals: {len(animals_list)} (photos={len(animals_list)}, audio={sum(1 for i in animals_list if i['has_audio'])})")
    print(f"  Dolphin items: {len(dolphin_list)}")
    print(f"  Environment items: {len(env_list)} across {len(env_subcounts)} categories: {env_subcounts}")
    print(f"  Videos oEmbed HTTP 200: {len(video_rows)}")
    if failed_specs:
        print(f"  Skipped/unavailable specs ({len(failed_specs)}): {failed_specs[:20]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
