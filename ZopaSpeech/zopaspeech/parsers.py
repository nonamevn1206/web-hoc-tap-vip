"""Real SRT, VTT, LRC, JSON, and TXT subtitle parsers — zero fabricated timestamps."""
from __future__ import annotations

from dataclasses import dataclass, field
import html
import json
import re
from typing import Any

_PLACEHOLDER_PATTERNS = (
    re.compile(r"click\s+words\s+or\s+paste\s+lyrics", re.I),
    re.compile(r"bạn\s+có\s+thể\s+dán\s+lời\s+bài\s+hát", re.I),
    re.compile(r"hiện\s+chưa\s+có\s+phụ\s+đề\s+tiếng\s+anh", re.I),
    re.compile(r"generate\s+interactive\s+fill-?in\s+blanks", re.I),
    re.compile(r"^listening\s+to\s+.+\s+—\s+", re.I),
    re.compile(r"hướng\s+dẫn\s+sử\s+dụng", re.I),
)

_SRT_TIME_RE = re.compile(
    r"(?:(\d{1,3}):)?(\d{1,2}):(\d{2})[.,](\d{1,3})\s*-->\s*(?:(\d{1,3}):)?(\d{1,2}):(\d{2})[.,](\d{1,3})"
)
_VTT_WORD_TS_RE = re.compile(r"<(\d{1,2}:)?(\d{2}):(\d{2})[.,](\d{1,3})>")
_LRC_TAG_RE = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.,](\d{1,3}))?\]")


@dataclass
class SubtitleParseResult:
    format: str
    segments: list[dict[str, Any]] = field(default_factory=list)
    has_timestamps: bool = False
    has_word_timestamps: bool = False
    total_duration_sec: float = 0.0
    status: str = "EMPTY"  # READY | UNTIMED_TEXT | INVALID_PLACEHOLDER | EMPTY
    notice: str = ""


def _to_sec(h: str | None, m: str, s: str, ms: str) -> float:
    ms_val = int(ms.ljust(3, "0")[:3])
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + ms_val / 1000.0


def _clean_caption_text(raw: str) -> str:
    txt = html.unescape(raw or "")
    txt = re.sub(r"<\d{1,2}:?\d{2}:\d{2}[.,]\d{1,3}>", " ", txt)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def is_placeholder_transcript(segments: Any, title: str = "") -> bool:
    """Detect legacy fake 1-line placeholders or title-echo transcripts."""
    if isinstance(segments, dict):
        segments = segments.get("lines") or segments.get("segments") or segments.get("lyrics") or []
    if not segments or not isinstance(segments, list):
        return True
    texts = [
        (str(s.get("text") or s.get("en") or "") if isinstance(s, dict) else str(s)).strip()
        for s in segments
    ]
    texts = [t for t in texts if t]
    if not texts:
        return True
    joined = " ".join(texts)
    for pat in _PLACEHOLDER_PATTERNS:
        if pat.search(joined):
            return True
    if len(texts) == 1:
        norm_line = re.sub(r"[^a-z0-9]+", " ", texts[0].lower()).strip()
        norm_title = re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()
        if norm_title and (norm_line == norm_title or norm_line.startswith(f"listening to {norm_title}")):
            return True
    return False


def parse_srt_or_vtt(raw_text: str) -> SubtitleParseResult:
    text = (raw_text or "").lstrip("\ufeff").strip()
    if not text:
        return SubtitleParseResult(format="vtt" if "WEBVTT" in raw_text else "srt", status="EMPTY")
    fmt = "vtt" if text.upper().startswith("WEBVTT") else "srt"
    lines = text.splitlines()
    segments: list[dict[str, Any]] = []
    any_words = False
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        m = _SRT_TIME_RE.search(line)
        if not m:
            i += 1
            continue
        st = _to_sec(m.group(1), m.group(2), m.group(3), m.group(4))
        en = _to_sec(m.group(5), m.group(6), m.group(7), m.group(8))
        i += 1
        cue_raw: list[str] = []
        while i < len(lines) and lines[i].strip() and not _SRT_TIME_RE.search(lines[i]):
            ln = lines[i].strip()
            if ln.startswith(("NOTE", "STYLE", "REGION")):
                break
            cue_raw.append(ln)
            i += 1
        joined_raw = " ".join(cue_raw)
        words: list[dict[str, Any]] = []
        if _VTT_WORD_TS_RE.search(joined_raw):
            # Extract real inline VTT karaoke word timings if present
            tokens = re.split(r"(<\d{1,2}:?\d{2}:\d{2}[.,]\d{1,3}>)", joined_raw)
            cur_t = st
            for tok in tokens:
                wm = _VTT_WORD_TS_RE.fullmatch(tok.strip())
                if wm:
                    h_part = wm.group(1).rstrip(":") if wm.group(1) else None
                    cur_t = _to_sec(h_part, wm.group(2), wm.group(3), wm.group(4))
                else:
                    wtxt = _clean_caption_text(tok)
                    for w in wtxt.split():
                        words.append({"word": w, "start_sec": round(cur_t, 3), "end_sec": round(max(cur_t + 0.15, en), 3)})
            if words:
                for k in range(len(words) - 1):
                    words[k]["end_sec"] = max(round(words[k]["start_sec"] + 0.05, 3), words[k + 1]["start_sec"])
                any_words = True
        clean = _clean_caption_text(joined_raw)
        if not clean or clean.startswith("[Music]") and len(clean) <= 8:
            continue
        dur = max(0.35, round(en - st, 3)) if en > st else 2.5
        if segments and segments[-1]["text"] == clean and abs(segments[-1]["start_sec"] - st) < 0.8:
            segments[-1]["duration_sec"] = round(max(segments[-1]["duration_sec"], (st + dur) - segments[-1]["start_sec"]), 3)
            segments[-1]["duration"] = segments[-1]["duration_sec"]
            continue
        seg = {
            "idx": len(segments),
            "start": round(st, 3),
            "start_sec": round(st, 3),
            "duration": dur,
            "duration_sec": dur,
            "end_sec": round(st + dur, 3),
            "text": clean,
        }
        if words:
            seg["words"] = words
        segments.append(seg)

    if not segments:
        return SubtitleParseResult(format=fmt, status="EMPTY")
    if is_placeholder_transcript(segments):
        return SubtitleParseResult(format=fmt, status="INVALID_PLACEHOLDER", notice="Rejected placeholder subtitle text.")
    total_dur = max(s["end_sec"] for s in segments)
    return SubtitleParseResult(
        format=fmt,
        segments=segments,
        has_timestamps=True,
        has_word_timestamps=any_words,
        total_duration_sec=round(total_dur, 3),
        status="READY",
    )


def parse_lrc(raw_text: str) -> SubtitleParseResult:
    lines = (raw_text or "").lstrip("\ufeff").splitlines()
    timed: list[tuple[float, str]] = []
    for raw_line in lines:
        tags = list(_LRC_TAG_RE.finditer(raw_line))
        if not tags:
            continue
        lyric_txt = _clean_caption_text(_LRC_TAG_RE.sub("", raw_line))
        if not lyric_txt:
            continue
        for m in tags:
            mins = int(m.group(1))
            secs = int(m.group(2))
            frac = m.group(3) or "0"
            frac_sec = int(frac) / (100.0 if len(frac) == 2 else 1000.0 if len(frac) == 3 else 10.0)
            t = mins * 60.0 + secs + frac_sec
            timed.append((t, lyric_txt))
    timed.sort(key=lambda x: x[0])
    segments: list[dict[str, Any]] = []
    for idx, (st, txt) in enumerate(timed):
        next_st = timed[idx + 1][0] if idx + 1 < len(timed) else (st + 3.5)
        dur = max(0.5, min(18.0, round(next_st - st, 3) if next_st > st else 3.5))
        segments.append({
            "idx": idx,
            "start": round(st, 3),
            "start_sec": round(st, 3),
            "duration": dur,
            "duration_sec": dur,
            "end_sec": round(st + dur, 3),
            "text": txt,
        })
    if not segments:
        return SubtitleParseResult(format="lrc", status="EMPTY")
    if is_placeholder_transcript(segments):
        return SubtitleParseResult(format="lrc", status="INVALID_PLACEHOLDER", notice="Rejected placeholder LRC text.")
    return SubtitleParseResult(
        format="lrc",
        segments=segments,
        has_timestamps=True,
        has_word_timestamps=False,
        total_duration_sec=round(max(s["end_sec"] for s in segments), 3),
        status="READY",
    )


def parse_json_transcript(raw_text: str) -> SubtitleParseResult:
    try:
        data = json.loads((raw_text or "").lstrip("\ufeff"))
    except Exception:
        return SubtitleParseResult(format="json", status="EMPTY", notice="Invalid JSON transcript")

    segments: list[dict[str, Any]] = []
    any_words = False
    has_ts = False

    # YouTube json3 format
    if isinstance(data, dict) and isinstance(data.get("events"), list):
        for ev in data["events"]:
            if not isinstance(ev, dict):
                continue
            segs = ev.get("segs") or []
            if not segs:
                continue
            t0_ms = float(ev.get("tStartMs") or 0.0)
            dur_ms = max(400.0, float(ev.get("dDurationMs") or 2500.0))
            words: list[dict[str, Any]] = []
            parts: list[str] = []
            for sg in segs:
                if not isinstance(sg, dict):
                    continue
                utf8 = str(sg.get("utf8") or "").replace("\n", " ")
                parts.append(utf8)
                clean_w = utf8.strip()
                if clean_w and sg.get("tOffsetMs") is not None:
                    wst = (t0_ms + float(sg.get("tOffsetMs") or 0.0)) / 1000.0
                    words.append({"word": clean_w, "start_sec": round(wst, 3), "end_sec": round(wst + 0.25, 3)})
            text = _clean_caption_text("".join(parts))
            if not text:
                continue
            if words:
                for k in range(len(words) - 1):
                    words[k]["end_sec"] = max(round(words[k]["start_sec"] + 0.05, 3), words[k + 1]["start_sec"])
                words[-1]["end_sec"] = max(words[-1]["end_sec"], round((t0_ms + dur_ms) / 1000.0, 3))
                any_words = True
            has_ts = True
            st = round(t0_ms / 1000.0, 3)
            dur = round(dur_ms / 1000.0, 3)
            item: dict[str, Any] = {
                "idx": len(segments),
                "start": st,
                "start_sec": st,
                "duration": dur,
                "duration_sec": dur,
                "end_sec": round(st + dur, 3),
                "text": text,
            }
            if words:
                item["words"] = words
            segments.append(item)
    else:
        rows = data if isinstance(data, list) else (data.get("segments") or data.get("lyrics") or data.get("lines") or [])
        if isinstance(rows, list):
            for idx, r in enumerate(rows):
                if not isinstance(r, dict):
                    continue
                text = _clean_caption_text(str(r.get("text") or r.get("en") or ""))
                if not text:
                    continue
                raw_st = r.get("start_sec") if r.get("start_sec") is not None else r.get("start")
                if raw_st is None and r.get("start_ms") is not None:
                    raw_st = float(r["start_ms"]) / 1000.0
                if raw_st is None:
                    continue
                has_ts = True
                st = round(float(raw_st), 3)
                raw_dur = r.get("duration_sec") if r.get("duration_sec") is not None else r.get("duration")
                if raw_dur is None and r.get("end_sec") is not None:
                    raw_dur = max(0.35, float(r["end_sec"]) - st)
                elif raw_dur is None and r.get("end_ms") is not None:
                    raw_dur = max(0.35, float(r["end_ms"]) / 1000.0 - st)
                dur = max(0.35, round(float(raw_dur or 3.0), 3))
                seg_item: dict[str, Any] = {
                    "idx": len(segments),
                    "start": st,
                    "start_sec": st,
                    "duration": dur,
                    "duration_sec": dur,
                    "end_sec": round(st + dur, 3),
                    "text": text,
                }
                if r.get("vi"):
                    seg_item["vi"] = str(r["vi"]).strip()
                if isinstance(r.get("words"), list) and r["words"]:
                    seg_item["words"] = r["words"]
                    any_words = True
                segments.append(seg_item)

    if not segments:
        return SubtitleParseResult(format="json", status="EMPTY")
    if is_placeholder_transcript(segments):
        return SubtitleParseResult(format="json", status="INVALID_PLACEHOLDER", notice="Rejected placeholder JSON text.")
    return SubtitleParseResult(
        format="json",
        segments=segments,
        has_timestamps=has_ts,
        has_word_timestamps=any_words,
        total_duration_sec=round(max(s["end_sec"] for s in segments), 3) if has_ts else 0.0,
        status="READY" if has_ts else "UNTIMED_TEXT",
    )


def parse_subtitle_payload(raw_text: str, filename_or_ext: str = "") -> SubtitleParseResult:
    """Auto-detect and parse SRT, VTT, LRC, JSON, or untimed TXT cleanly without fake timestamps."""
    text = (raw_text or "").lstrip("\ufeff").strip()
    if not text:
        return SubtitleParseResult(format="txt", status="EMPTY")
    hint = (filename_or_ext or "").lower()
    if hint.endswith(".lrc") or _LRC_TAG_RE.match(text) or (_LRC_TAG_RE.search(text) and not hint.endswith(".json")):
        res = parse_lrc(text)
        if res.segments or hint.endswith(".lrc"):
            return res
    if hint.endswith(".json") or text.startswith(("{", "[")):
        return parse_json_transcript(text)
    if hint.endswith((".srt", ".vtt")) or "WEBVTT" in text[:32].upper() or _SRT_TIME_RE.search(text[:2000]):
        return parse_srt_or_vtt(text)

    # Untimed TXT: explicitly DO NOT invent fake start_sec/duration timestamps!
    lines = [_clean_caption_text(ln) for ln in text.splitlines() if _clean_caption_text(ln)]
    if not lines:
        return SubtitleParseResult(format="txt", status="EMPTY")
    segments = [
        {"idx": i, "start": None, "start_sec": None, "duration": None, "duration_sec": None, "text": ln}
        for i, ln in enumerate(lines)
    ]
    if is_placeholder_transcript(segments):
        return SubtitleParseResult(format="txt", status="INVALID_PLACEHOLDER", notice="Rejected placeholder TXT content.")
    return SubtitleParseResult(
        format="txt",
        segments=segments,
        has_timestamps=False,
        has_word_timestamps=False,
        total_duration_sec=0.0,
        status="UNTIMED_TEXT",
        notice="Plain text transcript lacks timestamps; attach SRT/VTT/LRC or run speech alignment before karaoke sync.",
    )
