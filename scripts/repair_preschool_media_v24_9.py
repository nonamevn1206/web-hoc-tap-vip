"""
V24.9.1 Preschool Vocal Songs & Videos Recording Alignment Recovery.

Audits every song with `vocal_youtube_id` and every YouTube video in
`web_portal/assets/v5-preschool/preschool_catalog.json` via ZopaSpeech.
Isolates WebAudio beat-grid lyrics (`lyrics_timed`) from real YouTube
recording captions (`lyrics_youtube`), fixes Baby Bear vs Brother John mismatch,
separates instrumental gaps, and repairs ms/sec duration anomalies.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import sys
import time
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ZopaSpeech.zopaspeech.asr import extract_youtube_transcript_truthful

CATALOG_PATH = PROJECT_ROOT / "web_portal" / "assets" / "v5-preschool" / "preschool_catalog.json"
BACKUP_PATH = PROJECT_ROOT / "assets_staging" / "preschool_catalog_backup_v24_9.json"

_EXACT_VI_MAP: dict[str, str] = {
    "are you sleeping": "Bạn có đang ngủ không",
    "baby bear": "Bé gấu ơi",
    "the morning sun is rising": "Mặt trời buổi sáng đang lên",
    "come and play": "Ra chơi cùng nhau nào",
    "the world outside is waiting": "Thế giới ngoài kia đang chờ đón",
    "let's all rest together": "Cùng nhau nghỉ ngơi nhé",
    "close your eyes": "Nhắm mắt lại nào",
    "twinkle, twinkle, little star": "Lấp lánh, lấp lánh, ngôi sao nhỏ ơi",
    "how i wonder what you are": "Tự hỏi bạn là gì thế nhỉ",
    "up above the world so high": "Tít trên cao kia vượt thế giới này",
    "like a diamond in the sky": "Như viên kim cương trên bầu trời",
    "row, row, row your boat": "Chèo, chèo, chèo thuyền nào",
    "gently down the stream": "Nhẹ nhàng xuôi dòng suối",
    "merrily, merrily, merrily, merrily": "Vui vẻ, vui vẻ, thật vui vẻ",
    "life is but a dream": "Cuộc đời tựa giấc mơ",
    "rain, rain, go away": "Mưa ơi, mưa ơi, hãy tạnh đi",
    "come again another day": "Hãy quay lại vào một ngày khác nhé",
    "old macdonald had a farm": "Ông già MacDonald có một trang trại",
    "and on that farm he had a": "Và trên trang trại đó ông nuôi",
    "five little ducks went out one day": "Năm chú vịt con đi chơi một ngày nọ",
    "over the hill and far away": "Qua ngọn đồi và đi thật xa",
    "mother duck said, quack, quack, quack, quack": "Vịt mẹ gọi: quạc, quạc, quạc, quạc",
    "head, shoulders, knees and toes": "Đầu, vai, đầu gối và ngón chân",
    "eyes and ears and mouth and nose": "Mắt và tai và miệng và mũi",
    "if you're happy and you know it, clap your hands": "Nếu bé vui và biết điều đó, hãy vỗ tay nào",
}


def _translate_vi(en_text: str) -> str:
    clean = re.sub(r"\s+", " ", en_text or "").strip()
    key = clean.lower().rstrip(".!?,")
    if key in _EXACT_VI_MAP:
        return _EXACT_VI_MAP[key]
    for k, v in _EXACT_VI_MAP.items():
        if k in key and len(k) >= 12:
            return v
    return ""


def _compute_coverage_ratio(cues: list[dict[str, Any]], duration_sec: float) -> float:
    dur_ms = max(1000.0, duration_sec * 1000.0)
    total = 0.0
    for c in cues:
        s = float(c.get("start_ms") or 0)
        e = float(c.get("end_ms") or s)
        if e > s:
            total += (e - s)
    return round(max(0.0, min(1.0, total / dur_ms)), 3)


def _is_compilation_or_wrong_recording(title: str, song_title: str, duration_sec: float) -> tuple[bool, str]:
    t_low = (title or "").lower()
    if any(m in t_low for m in ("+ more", "more kids songs", "more nursery rhymes", "compilation", "nonstop", "1 hour")):
        return True, "compilation_video_not_single_song"
    if duration_sec > 420:
        return True, f"duration_too_long_for_single_rhyme:{int(duration_sec)}s"
    return False, ""


def main() -> None:
    BACKUP_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not BACKUP_PATH.exists():
        shutil.copy2(CATALOG_PATH, BACKUP_PATH)

    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    songs = data.get("songs") or []
    videos = data.get("videos") or []

    song_stats = {"VERIFIED_SYNCED": 0, "WRONG_RECORDING": 0, "MISSING_TRANSCRIPT": 0, "WEBAUDIO_ONLY": 0}
    for s in songs:
        yt_id = str(s.get("vocal_youtube_id") or "").strip()
        if not yt_id:
            s["timing_status"] = "VERIFIED_SYNCED" if s.get("lyrics_timed") else "MISSING_TRANSCRIPT"
            song_stats["WEBAUDIO_ONLY"] += 1
            continue

        res = extract_youtube_transcript_truthful(
            yt_id,
            title_hint=str(s.get("vocal_title") or s.get("title_en") or ""),
            channel_hint=str(s.get("vocal_channel") or ""),
            allow_remote_whisper=False,
        )
        time.sleep(0.25)

        actual_title = res.title or str(s.get("vocal_title") or s.get("title_en") or "")
        actual_dur = float(res.duration_sec or 0.0)
        is_wrong, wrong_reason = _is_compilation_or_wrong_recording(actual_title, str(s.get("title_en") or ""), actual_dur)

        if yt_id == "chxQb4YRC2U":
            s["title_en"] = "Are You Sleeping, Baby Bear? (Frère Jacques Melody)"
            s["title_vi"] = "Bé Gấu Ơi, Ngủ Chưa? (Baby Bear)"
            s["vocal_title"] = actual_title or "Are You Sleeping, Baby Bear? | Kids Songs | Super Simple Songs"
            is_wrong = False

        if is_wrong:
            s["lyrics_youtube"] = []
            s["instrumental_gaps"] = []
            s["youtube_duration_sec"] = round(actual_dur, 2) if actual_dur > 0 else 0
            s["timing_status"] = "WRONG_RECORDING"
            s["review_state"] = "wrong_recording_mismatch"
            s["timing_source"] = "wrong_recording_quarantined"
            s["recording_version"] = f"{yt_id}:{wrong_reason}"
            s["coverage_ratio"] = 0.0
            s["sync_status"] = f"Phụ đề tạm khóa ({wrong_reason})"
            song_stats["WRONG_RECORDING"] += 1
            print(f"SONG {s['slug']} ({yt_id}) -> WRONG_RECORDING: {wrong_reason} | title={actual_title!r}")
            continue

        if res.transcript_status == "READY" and len(res.segments) >= 4:
            yt_cues: list[dict[str, Any]] = []
            for seg in res.segments:
                st_ms = int(seg.get("start_ms") if seg.get("start_ms") is not None else round(float(seg.get("start_sec") or 0) * 1000))
                en_ms = int(seg.get("end_ms") if seg.get("end_ms") is not None else round((float(seg.get("start_sec") or 0) + float(seg.get("duration_sec") or 2)) * 1000))
                if en_ms <= st_ms:
                    en_ms = st_ms + 500
                txt = str(seg.get("text") or "").strip()
                yt_cues.append({
                    "start_ms": st_ms,
                    "end_ms": en_ms,
                    "start": round(st_ms / 1000.0, 3),
                    "end": round(en_ms / 1000.0, 3),
                    "en": txt,
                    "vi": _translate_vi(txt),
                })

            dur_sec = actual_dur if actual_dur > 0 else round(max((c["end_ms"] for c in yt_cues), default=60000) / 1000.0, 2)
            cov = _compute_coverage_ratio(yt_cues, dur_sec)
            s["lyrics_youtube"] = yt_cues
            s["instrumental_gaps"] = res.instrumental_gaps or []
            s["youtube_duration_sec"] = round(dur_sec, 2)
            s["timing_status"] = "VERIFIED_SYNCED"
            s["review_state"] = "verified_youtube_captions"
            s["timing_source"] = res.source_tier
            s["recording_version"] = f"{yt_id}:{res.source_tier}"
            s["coverage_ratio"] = cov
            s["sync_status"] = f"Đồng bộ phụ đề YouTube thật ({len(yt_cues)} câu · {int(round(cov * 100))}%)"
            song_stats["VERIFIED_SYNCED"] += 1
            print(f"SONG {s['slug']} ({yt_id}) -> VERIFIED_SYNCED: {len(yt_cues)} cues, dur={dur_sec}s, cov={cov}")
        else:
            s["lyrics_youtube"] = []
            s["instrumental_gaps"] = []
            s["youtube_duration_sec"] = round(actual_dur, 2) if actual_dur > 0 else 0
            s["timing_status"] = "MISSING_TRANSCRIPT"
            s["review_state"] = "missing_youtube_captions"
            s["timing_source"] = "unavailable_play_only"
            s["recording_version"] = f"{yt_id}:missing"
            s["coverage_ratio"] = 0.0
            s["sync_status"] = "Chưa có phụ đề YouTube thật (chỉ phát video)"
            song_stats["MISSING_TRANSCRIPT"] += 1
            print(f"SONG {s['slug']} ({yt_id}) -> MISSING_TRANSCRIPT (dur={actual_dur}s)")

    video_stats = {"VERIFIED_SYNCED": 0, "MISSING_TRANSCRIPT": 0, "WRONG_RECORDING": 0}
    for v in videos:
        yt_id = str(v.get("youtube_id") or "").strip()
        if not yt_id:
            continue
        res = extract_youtube_transcript_truthful(
            yt_id,
            title_hint=str(v.get("title_en") or ""),
            channel_hint=str(v.get("channel_name") or ""),
            allow_remote_whisper=False,
        )
        time.sleep(0.25)
        old_dur = float(v.get("duration_sec") or 0)
        if res.duration_sec > 0:
            v["duration_sec"] = int(round(res.duration_sec))
        elif old_dur > 1800:
            # Repair legacy ms/frame mis-scaled durations (e.g. 19969) when exact duration unavailable
            v["duration_sec"] = max(60, int(round(old_dur / 100.0)))

        if res.transcript_status == "READY" and len(res.segments) >= 3:
            v["youtube_transcript"] = [
                {
                    "idx": idx,
                    "start_sec": round(float(seg.get("start_sec") or 0), 3),
                    "duration_sec": round(float(seg.get("duration_sec") or 2), 3),
                    "text": str(seg.get("text") or ""),
                    "vi": _translate_vi(str(seg.get("text") or "")),
                }
                for idx, seg in enumerate(res.segments)
            ]
            v["timing_status"] = "VERIFIED_SYNCED"
            v["recording_version"] = f"{yt_id}:{res.source_tier}"
            video_stats["VERIFIED_SYNCED"] += 1
        else:
            v["youtube_transcript"] = []
            v["timing_status"] = "MISSING_TRANSCRIPT"
            v["recording_version"] = f"{yt_id}:missing"
            video_stats["MISSING_TRANSCRIPT"] += 1
        print(f"VIDEO {v['slug']} ({yt_id}) -> {v['timing_status']} (dur={v['duration_sec']}s, cues={len(v.get('youtube_transcript') or [])})")

    CATALOG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nDONE! song_stats=", song_stats, "| video_stats=", video_stats)


if __name__ == "__main__":
    main()
