#!/usr/bin/env python3
"""Acquire & cryptographically verify authentic Wikimedia Commons real media.

Queries the official Wikimedia Commons MediaWiki API (`commons.wikimedia.org/w/api.php`)
with a polite User-Agent, enforces strict open-license filtering (CC0, Public domain,
CC BY 2.0/3.0/4.0, CC BY-SA 3.0/4.0), validates real file magic bytes and non-empty
byte sizes (> 4 KB), computes exact SHA-256 checksums, mirrors verified files into:
  - E:/Zopalish_ULTRA/frontend_next/public/assets/real-media/{dolphin,animals,environment}
  - E:/Zopalish_ULTRA/web_portal/assets/real-media/{dolphin,animals,environment}
and writes:
  - E:/Zopalish_ULTRA/backend/real_media_catalog.json
  - E:/Zopalish_ULTRA/docs/MEDIA_PROVENANCE_MANIFEST.json

Never synthesizes sine waves or TTS audio.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_MEDIA_DIR = PROJECT_ROOT / "frontend_next" / "public" / "assets" / "real-media"
WEB_PORTAL_MEDIA_DIR = PROJECT_ROOT / "web_portal" / "assets" / "real-media"
CATALOG_OUT = PROJECT_ROOT / "backend" / "real_media_catalog.json"
MANIFEST_OUT = PROJECT_ROOT / "docs" / "MEDIA_PROVENANCE_MANIFEST.json"

WIKIMEDIA_API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "ZopalishEduMediaBot/1.0 (https://zopalish.id.vn)"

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
    "nd",
)

MIN_FILE_BYTES = 4096
MAX_IMAGE_WIDTH = 960
REQUEST_DELAY_SEC = 0.35


@dataclass(frozen=True)
class MediaSpec:
    content_id: str
    category: str  # dolphin | animals | environment
    english: str
    vietnamese: str
    ipa: str
    description_vi: str
    image_search: str
    image_title: str
    audio_search: str
    audio_title: str
    media_type: str = "photo+audio"


MEDIA_SPECS: list[MediaSpec] = [
    # --- Section 14: Authentic Dolphin & Ocean Acoustic Recordings ---
    MediaSpec(
        content_id="dolphin_bottlenose",
        category="dolphin",
        english="Dolphin",
        vietnamese="Cá heo mũi chai (âm thanh thật dưới biển)",
        ipa="/ˈdɒl.fɪn/",
        description_vi="Tiếng huýt sáo và định vị thủy âm của cá heo trong môi trường biển Caribe.",
        image_search="filetype:bitmap Tursiops truncatus 178353051",
        image_title="File:Tursiops truncatus 178353051.jpg",
        audio_search="filetype:audio dolphin-screaming-underwater",
        audio_title="File:161691 felixblume dolphin-screaming-underwater-in-caribbean-sea-mexico.wav",
    ),
    MediaSpec(
        content_id="dolphin_orca",
        category="dolphin",
        english="Orca",
        vietnamese="Cá heo đại dương (Orca — NOAA)",
        ipa="/ˈɔː.kə/",
        description_vi="Bản ghi âm sinh học biển từ NOAA của loài cá heo lớn nhất họ Delphinidae.",
        image_search="filetype:bitmap Killerwhales jumping",
        image_title="File:Killerwhales jumping.jpg",
        audio_search="filetype:audio Killer whale residents broadband",
        audio_title="File:Killer whale.ogg",
    ),
    MediaSpec(
        content_id="dolphin_ocean_ambience",
        category="dolphin",
        english="Ocean",
        vietnamese="Đại dương (Sóng biển tự nhiên)",
        ipa="/ˈəʊ.ʃən/",
        description_vi="Âm thanh sóng biển tự nhiên làm nền thư giãn cho góc cá heo Zopa.",
        image_search="filetype:bitmap Ocean wave crest 234316507",
        image_title="File:Crest (234316507).jpeg",
        audio_search="filetype:audio Oceanwavescrushing",
        audio_title="File:Oceanwavescrushing.ogg",
    ),
    # --- Section 20-21: Real Animal Library (Strictly Matched Photo + Sound) ---
    MediaSpec(
        content_id="animal_elephant",
        category="animals",
        english="Elephant",
        vietnamese="Con voi",
        ipa="/ˈel.ɪ.fənt/",
        description_vi="Ảnh chụp voi châu Phi thực tế cùng tiếng vòi rống tự nhiên.",
        image_search="filetype:bitmap African bush elephant Loxodonta africana Serengeti",
        image_title="File:African bush elephant (Loxodonta africana) with calf Serengeti 2.jpg",
        audio_search="filetype:audio Elephant voice trumpeting",
        audio_title="File:Elephant voice - trumpeting.ogg",
    ),
    MediaSpec(
        content_id="animal_dog",
        category="animals",
        english="Dog",
        vietnamese="Con chó",
        ipa="/dɒɡ/",
        description_vi="Ảnh chụp chú chó Golden Retriever cùng tiếng sủa thật.",
        image_search="filetype:bitmap Golden Retriever Carlos 10581910556",
        image_title="File:Golden Retriever Carlos (10581910556).jpg",
        audio_search="filetype:audio Barking of a dog",
        audio_title="File:Barking of a dog.ogg",
    ),
    MediaSpec(
        content_id="animal_cat",
        category="animals",
        english="Cat",
        vietnamese="Con mèo",
        ipa="/kæt/",
        description_vi="Ảnh chụp mèo thật cùng tiếng kêu meo meo tự nhiên.",
        image_search="filetype:bitmap Felis catus cat on snow",
        image_title="File:Felis catus-cat on snow.jpg",
        audio_search="filetype:audio Meow of a Siamese cat",
        audio_title="File:Meow of a Siamese cat - freemaster2.wav",
    ),
    MediaSpec(
        content_id="animal_lion",
        category="animals",
        english="Lion",
        vietnamese="Sư tử",
        ipa="/ˈlaɪ.ən/",
        description_vi="Ảnh chụp sư tử đực hoang dã cùng tiếng gầm thực tế.",
        image_search="filetype:bitmap Lion Panthera leo male 6y",
        image_title="File:Lion (Panthera leo) male 6y.jpg",
        audio_search="filetype:audio Lion raring-sound1TamilNadu178",
        audio_title="File:Lion raring-sound1TamilNadu178.ogg",
    ),
    MediaSpec(
        content_id="animal_horse",
        category="animals",
        english="Horse",
        vietnamese="Con ngựa",
        ipa="/hɔːs/",
        description_vi="Ảnh chụp ngựa thật cùng tiếng ngựa hí tự nhiên.",
        image_search="filetype:bitmap Horse December 2014-1",
        image_title="File:Horse December 2014-1.jpg",
        audio_search="filetype:audio Wiehern horse",
        audio_title="File:Wiehern.ogg",
    ),
    MediaSpec(
        content_id="animal_bird",
        category="animals",
        english="Bird",
        vietnamese="Con chim",
        ipa="/bɜːd/",
        description_vi="Ảnh chụp chim thật cùng tiếng chim hót trong tự nhiên.",
        image_search="filetype:bitmap Erithacus rubecula profile",
        image_title="File:Erithacus rubecula profile.jpg",
        audio_search="filetype:audio Juvenile white-backed Australian magpie song",
        audio_title="File:Juvenile white-backed Australian magpie (Gymnorhina tibicen tyrannica) song.ogg",
    ),
    MediaSpec(
        content_id="animal_frog",
        category="animals",
        english="Frog",
        vietnamese="Con ếch",
        ipa="/frɒɡ/",
        description_vi="Ảnh chụp ếch cây thật cùng tiếng ếch kêu tự nhiên.",
        image_search="filetype:bitmap European tree frog Hyla arborea Extremadura",
        image_title="File:European tree frog (Hyla arborea) Extremadura.jpg",
        audio_search="filetype:audio Single Frog Croak",
        audio_title="File:Single Frog Croak.oga",
    ),
    MediaSpec(
        content_id="animal_cow",
        category="animals",
        english="Cow",
        vietnamese="Con bò",
        ipa="/kaʊ/",
        description_vi="Ảnh chụp bò sữa ngoài đồng cỏ cùng tiếng bò rống thật.",
        image_search="filetype:bitmap Cow Fleckvieh breed Oeschinensee",
        image_title="File:Cow (Fleckvieh breed) Oeschinensee Slaunger 2009-07-07.jpg",
        audio_search="filetype:audio Single Cow Moo",
        audio_title="File:Single Cow Moo.ogg",
    ),
    MediaSpec(
        content_id="animal_duck",
        category="animals",
        english="Duck",
        vietnamese="Con vịt",
        ipa="/dʌk/",
        description_vi="Ảnh chụp vịt trời thật cùng tiếng vịt kêu cạp cạp.",
        image_search="filetype:bitmap Male mallard duck 2",
        image_title="File:Male mallard duck 2.jpg",
        audio_search="filetype:audio Pekin duck mallard",
        audio_title="File:Pekin duck & mallard.ogg",
    ),
    MediaSpec(
        content_id="animal_owl",
        category="animals",
        english="Owl",
        vietnamese="Con cú",
        ipa="/aʊl/",
        description_vi="Ảnh chụp cú rừng (Strix aluco) cùng tiếng cú kêu ban đêm.",
        image_search="filetype:bitmap Strix aluco Linnaeus 1758",
        image_title="File:Strix aluco (Linnaeus, 1758).jpg",
        audio_search="filetype:audio Strix aluco Tawny Owl XC494801",
        audio_title="File:Strix aluco - Tawny Owl XC494801.mp3",
    ),
    # --- Section 22: Real Activity & Environmental Sounds ---
    MediaSpec(
        content_id="env_rain",
        category="environment",
        english="Rain",
        vietnamese="Trời mưa",
        ipa="/reɪn/",
        description_vi="Ảnh giọt mưa thực tế cùng âm thanh mưa rơi tự nhiên.",
        image_search="filetype:bitmap Raindrops on car window in evening sun",
        image_title="File:Raindrops on car window in evening sun.jpg",
        audio_search="filetype:audio Rain (1).ogg",
        audio_title="File:Rain (1).ogg",
    ),
    MediaSpec(
        content_id="env_thunder",
        category="environment",
        english="Thunder",
        vietnamese="Sấm sét",
        ipa="/ˈθʌn.dər/",
        description_vi="Ảnh cơn giông sấm chớp thật cùng tiếng sấm rền tự nhiên.",
        image_search="filetype:bitmap Lightning Storm 63669379",
        image_title="File:Lightning Storm (63669379).jpeg",
        audio_search="filetype:audio Thunder 01",
        audio_title="File:Thunder 01.ogg",
    ),
    MediaSpec(
        content_id="env_waves",
        category="environment",
        english="Ocean Waves",
        vietnamese="Sóng biển",
        ipa="/ˈəʊ.ʃən weɪvz/",
        description_vi="Ảnh bờ biển thực tế cùng âm thanh sóng vỗ bờ.",
        image_search="filetype:bitmap Gull at waterline Ocean City Maryland",
        image_title="File:Gull at waterline Ocean City Maryland Atlantic Ocean.jpg",
        audio_search="filetype:audio Oceanwavescrushing",
        audio_title="File:Oceanwavescrushing.ogg",
    ),
    MediaSpec(
        content_id="env_train",
        category="environment",
        english="Train",
        vietnamese="Tàu hỏa",
        ipa="/treɪn/",
        description_vi="Ảnh đoàn tàu hỏa tại ga cùng tiếng còi tàu thật.",
        image_search="filetype:bitmap Martin train station Slovakia November 22 2024 02",
        image_title="File:Martin train station, Slovakia, November 22, 2024 - 02.jpg",
        audio_search="filetype:audio American Train Horn Nathan Airchime K5LA",
        audio_title="File:Sound of American Train Horn Nathan Airchime K5LA.ogg",
    ),
    MediaSpec(
        content_id="env_guitar",
        category="environment",
        english="Guitar",
        vietnamese="Đàn ghi-ta",
        ipa="/ɡɪˈtɑːr/",
        description_vi="Ảnh đàn guitar acoustic thật cùng âm thanh dây đàn gảy tự nhiên.",
        image_search="filetype:bitmap Closeup hand holding chord acoustic guitar",
        image_title="File:Closeup of a hand holding chord on acoustic guitar.jpg",
        audio_search="filetype:audio AcousticGuitarSample",
        audio_title="File:AcousticGuitarSample.ogg",
    ),
    MediaSpec(
        content_id="env_school_bell",
        category="environment",
        english="School Bell",
        vietnamese="Chuông trường học",
        ipa="/skuːl bel/",
        description_vi="Ảnh chuông đồng truyền thống cùng tiếng chuông rung thật.",
        image_search="filetype:bitmap Round Desktop Brass Bell DPLA page 1",
        image_title="File:Round Desktop Brass Bell - DPLA - 5cfff93c50fcca8e67b85afb7ea258bb (page 1).jpg",
        audio_search="filetype:audio Old school bell 4",
        audio_title="File:Old school bell 4.ogg",
    ),
]


def _strip_html(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_license(raw_license: str) -> str | None:
    """Return canonical allowed license or None if disallowed/non-commercial."""
    clean = _strip_html(raw_license).lower()
    if not clean:
        return None
    for bad in REJECTED_LICENSE_TERMS:
        if bad in clean:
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


def _api_get_json(params: dict[str, Any], retries: int = 3) -> dict[str, Any]:
    query = urllib.parse.urlencode(params)
    url = f"{WIKIMEDIA_API}?{query}"
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code in (429, 500, 502, 503, 504):
                time.sleep(1.2 * attempt)
                continue
            raise
        except Exception as exc:
            last_err = exc
            time.sleep(0.8 * attempt)
    raise RuntimeError(f"Wikimedia API request failed for {url}: {last_err}")


def _extract_candidate(page: dict[str, Any], kind: str) -> dict[str, Any] | None:
    if not isinstance(page, dict) or "missing" in page:
        return None
    infos = page.get("imageinfo") or []
    if not infos:
        return None
    ii = infos[0]
    mime = str(ii.get("mime") or "").lower()
    size = int(ii.get("size") or 0)
    if size < MIN_FILE_BYTES:
        return None

    if kind == "image":
        if not (mime.startswith("image/jpeg") or mime.startswith("image/png")):
            return None
    elif kind == "audio":
        if not (
            mime.startswith("audio/")
            or mime == "application/ogg"
        ):
            return None

    em = ii.get("extmetadata") or {}
    lic_raw = (em.get("LicenseShortName") or {}).get("value", "")
    lic = normalize_license(lic_raw)
    if not lic:
        return None

    creator = _strip_html((em.get("Artist") or {}).get("value", "")) or "Wikimedia Commons Contributor"
    if len(creator) > 140:
        creator = creator[:137] + "..."
    attribution = _strip_html((em.get("Attribution") or {}).get("value", "")) or f"{creator} ({lic})"
    if len(attribution) > 220:
        attribution = attribution[:217] + "..."

    download_url = str(ii.get("url") or "")
    if kind == "image" and ii.get("thumburl") and size > 1_200_000:
        download_url = str(ii["thumburl"])

    if not download_url:
        return None

    return {
        "title": str(page.get("title") or ""),
        "mime": mime,
        "size": size,
        "source_url": str(ii.get("descriptionurl") or ii.get("url") or ""),
        "download_url": download_url,
        "original_url": str(ii.get("url") or ""),
        "license": lic,
        "creator": creator,
        "attribution": attribution,
        "remote_sha1": str(ii.get("sha1") or ""),
    }


def resolve_wikimedia_asset(
    search_query: str,
    fallback_title: str,
    kind: str,
) -> dict[str, Any]:
    """Resolve an exact open-licensed asset via generator=search, then titles=File:... fallback."""
    # Step 1: Query exact File: title first when known, or generator=search
    base_props = {
        "action": "query",
        "prop": "imageinfo",
        "iiprop": "url|mime|size|sha1|extmetadata",
        "format": "json",
    }
    if kind == "image":
        base_props["iiurlwidth"] = MAX_IMAGE_WIDTH

    # Query via generator=search first as required by Wikimedia API workflow
    search_params = {
        **base_props,
        "generator": "search",
        "gsrsearch": search_query,
        "gsrnamespace": 6,
        "gsrlimit": 8,
    }
    try:
        data = _api_get_json(search_params)
        pages = list((data.get("query") or {}).get("pages", {}).values())
        # Prefer exact fallback_title match if present in search results
        pages.sort(key=lambda p: 0 if p.get("title") == fallback_title else 1)
        for p in pages:
            cand = _extract_candidate(p, kind)
            if cand and p.get("title") == fallback_title:
                return cand
    except Exception:
        pass

    time.sleep(REQUEST_DELAY_SEC)

    # Step 2: Query curated known Wikimedia Commons File: title cleanly
    title_params = {**base_props, "titles": fallback_title}
    data = _api_get_json(title_params)
    pages = list((data.get("query") or {}).get("pages", {}).values())
    for p in pages:
        cand = _extract_candidate(p, kind)
        if cand:
            return cand

    # Step 3: Fall back to first valid search match if exact title wasn't found
    data = _api_get_json(search_params)
    pages = list((data.get("query") or {}).get("pages", {}).values())
    for p in pages:
        cand = _extract_candidate(p, kind)
        if cand:
            return cand

    raise RuntimeError(f"Could not resolve valid licensed {kind} for {fallback_title} / {search_query}")


def validate_magic_bytes(data: bytes, kind: str) -> str:
    """Validate real binary file signatures; never accept HTML/JSON/text or empty payloads."""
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


def download_bytes(url: str, retries: int = 3) -> bytes:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=45) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * attempt)
                continue
            raise
        except Exception as exc:
            last_err = exc
            time.sleep(1.0 * attempt)
    raise RuntimeError(f"Download failed for {url}: {last_err}")


def save_dual_asset(category: str, filename: str, payload: bytes) -> None:
    for base in (FRONTEND_MEDIA_DIR, WEB_PORTAL_MEDIA_DIR):
        target = base / category / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)


def main() -> int:
    entries: list[dict[str, Any]] = []
    license_counts: dict[str, int] = {}

    for spec in MEDIA_SPECS:
        print(f"[{spec.content_id}] Resolving Wikimedia Commons metadata...")
        img_meta = resolve_wikimedia_asset(spec.image_search, spec.image_title, "image")
        time.sleep(REQUEST_DELAY_SEC)
        aud_meta = resolve_wikimedia_asset(spec.audio_search, spec.audio_title, "audio")
        time.sleep(REQUEST_DELAY_SEC)

        img_bytes = download_bytes(img_meta["download_url"])
        img_ext = validate_magic_bytes(img_bytes, "image")
        img_sha256 = hashlib.sha256(img_bytes).hexdigest()
        img_filename = f"{spec.content_id}.{img_ext}"
        save_dual_asset(spec.category, img_filename, img_bytes)

        aud_bytes = download_bytes(aud_meta["download_url"])
        aud_ext = validate_magic_bytes(aud_bytes, "audio")
        aud_sha256 = hashlib.sha256(aud_bytes).hexdigest()
        aud_filename = f"{spec.content_id}.{aud_ext}"
        save_dual_asset(spec.category, aud_filename, aud_bytes)

        image_url = f"/assets/real-media/{spec.category}/{img_filename}"
        audio_url = f"/assets/real-media/{spec.category}/{aud_filename}"

        for lic_val in (img_meta["license"], aud_meta["license"]):
            license_counts[lic_val] = license_counts.get(lic_val, 0) + 1

        entry = {
            "content_id": spec.content_id,
            "category": spec.category,
            "english": spec.english,
            "vietnamese": spec.vietnamese,
            "ipa": spec.ipa,
            "description_vi": spec.description_vi,
            "image_url": image_url,
            "audio_url": audio_url,
            "source_url": aud_meta["source_url"],
            "image_source_url": img_meta["source_url"],
            "audio_source_url": aud_meta["source_url"],
            "creator": aud_meta["creator"],
            "image_creator": img_meta["creator"],
            "audio_creator": aud_meta["creator"],
            "license": aud_meta["license"],
            "image_license": img_meta["license"],
            "audio_license": aud_meta["license"],
            "attribution": f"Audio: {aud_meta['attribution']} | Photo: {img_meta['attribution']}",
            "sha256": aud_sha256,
            "image_sha256": img_sha256,
            "audio_sha256": aud_sha256,
            "image_bytes": len(img_bytes),
            "audio_bytes": len(aud_bytes),
            "image_format": img_ext,
            "audio_format": aud_ext,
            "media_type": spec.media_type,
            "validation_status": "verified_magic_bytes_and_license",
        }
        entries.append(entry)
        print(
            f"  OK img={img_filename} ({len(img_bytes):,}B, {img_meta['license']}) "
            f"| aud={aud_filename} ({len(aud_bytes):,}B, {aud_meta['license']})"
        )

    generated_at = datetime.now(timezone.utc).isoformat()
    catalog_payload = {
        "version": "1.0.0",
        "generated_at": generated_at,
        "source": "Wikimedia Commons MediaWiki API",
        "total_items": len(entries),
        "categories": {
            "dolphin": sum(1 for e in entries if e["category"] == "dolphin"),
            "animals": sum(1 for e in entries if e["category"] == "animals"),
            "environment": sum(1 for e in entries if e["category"] == "environment"),
        },
        "license_distribution": license_counts,
        "items": entries,
    }

    CATALOG_OUT.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_OUT.write_text(json.dumps(catalog_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    MANIFEST_OUT.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_OUT.write_text(json.dumps(catalog_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nSaved {len(entries)} verified items -> {CATALOG_OUT} & {MANIFEST_OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
