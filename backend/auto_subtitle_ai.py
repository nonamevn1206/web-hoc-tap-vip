import io, os, re, json, urllib.request, urllib.parse
import httpx

PIPED_HOSTS = [
    "https://kavin.rocks",
    "https://private.coffee",
    "https://tokhmi.xyz",
]
INVIDIOUS_HOSTS = [
    "https://nadeko.net",
    "https://nerdvpn.de",
    "https://yewtu.be",
]

def _clean_vtt_to_segments(vtt_text: str) -> list[dict]:
    lines = vtt_text.splitlines()
    raw = []
    time_re = re.compile(r"(?:(\d+):)?(\d{2}):(\d{2})[\.,](\d{3})\s*-->\s*(?:(\d+):)?(\d{2}):(\d{2})[\.,](\d{3})")
    i = 0
    while i < len(lines):
        m = time_re.search(lines[i])
        if m:
            h1, m1, s1, ms1, h2, m2, s2, ms2 = m.groups()
            st = int(h1 or 0)*3600 + int(m1)*60 + int(s1) + int(ms1)/1000.0
            en = int(h2 or 0)*3600 + int(m2)*60 + int(s2) + int(ms2)/1000.0
            i += 1
            txt_parts = []
            while i < len(lines) and lines[i].strip() and not time_re.search(lines[i]):
                t = re.sub(r"<[^>]+>", "", lines[i]).strip()
                if t and not t.startswith("NOTE"):
                    txt_parts.append(t)
                i += 1
            joined = " ".join(txt_parts).strip()
            if joined and (not raw or raw[-1]["text"] != joined):
                raw.append({"start_sec": round(st, 2), "duration_sec": round(max(1.5, en - st), 2), "text": joined})
        else:
            i += 1
    return _rechunk_short(raw)

def _rechunk_short(items: list[dict]) -> list[dict]:
    out = []
    for it in items:
        txt = re.sub(r"\s+", " ", it.get("text", "")).strip()
        if len(txt) < 3:
            continue
        words = txt.split()
        st = float(it.get("start_sec", 0.0))
        dur = max(2.0, float(it.get("duration_sec", 3.5)))
        if len(words) <= 15:
            out.append({"idx": len(out), "start": round(st, 2), "start_sec": round(st, 2), "duration": round(dur, 2), "duration_sec": round(dur, 2), "text": txt, "cefr": "B1"})
        else:
            chunk_size = 11
            total_w = len(words)
            for k in range(0, total_w, chunk_size):
                sub_w = words[k:k+chunk_size]
                sub_st = st + dur * (k / total_w)
                sub_dur = max(2.0, dur * (len(sub_w) / total_w))
                out.append({"idx": len(out), "start": round(sub_st, 2), "start_sec": round(sub_st, 2), "duration": round(sub_dur, 2), "duration_sec": round(sub_dur, 2), "text": " ".join(sub_w), "cefr": "B1"})
    return out[:180]

async def auto_extract_or_transcribe(yt_id: str, title_hint: str = "") -> list[dict]:
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    audio_stream_url = ""
    video_title = title_hint or f"English Conversation ({yt_id})"

    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as client:
        # Tier 1: Fetch metadata title via oEmbed if missing
        if not title_hint or yt_id in title_hint:
            try:
                oe = await client.get(f"https://youtube.com{yt_id}&format=json")
                if oe.status_code == 200:
                    video_title = oe.json().get("title") or video_title
            except Exception:
                pass

        # Tier 2: Piped API subtitles + direct audio URL capture for Whisper
        for host in PIPED_HOSTS:
            try:
                r = await client.get(f"{host}/streams/{yt_id}")
                if r.status_code == 200:
                    d = r.json()
                    video_title = d.get("title") or video_title
                    for sub in d.get("subtitles") or []:
                        code = (sub.get("code") or "").lower()
                        if code.startswith("en") and sub.get("url"):
                            sr = await client.get(sub["url"])
                            if sr.status_code == 200 and len(sr.text) > 40:
                                segs = _clean_vtt_to_segments(sr.text)
                                if segs:
                                    return segs
                    streams = d.get("audioStreams") or []
                    streams.sort(key=lambda x: x.get("bitrate") or 999999)
                    if streams and streams[0].get("url"):
                        audio_stream_url = streams[0]["url"]
                        break
            except Exception:
                continue

        # Tier 3: Invidious API Captions
        for host in INVIDIOUS_HOSTS:
            try:
                r = await client.get(f"{host}/api/v1/captions/{yt_id}")
                if r.status_code == 200:
                    caps = r.json().get("captions") or []
                    for c in caps:
                        if "english" in (c.get("label") or "").lower() or (c.get("language_code") or "").startswith("en"):
                            vtt_r = await client.get(f"{host}{c['url']}")
                            if vtt_r.status_code == 200:
                                segs = _clean_vtt_to_segments(vtt_r.text)
                                if segs:
                                    return segs
            except Exception:
                continue

        # Tier 4: Real Groq Whisper-Large-V3-Turbo Audio Transcription (first ~12MB audio stream in RAM!)
        if groq_key and audio_stream_url:
            try:
                buf = io.BytesIO()
                async with client.stream("GET", audio_stream_url) as ar:
                    if ar.status_code in (200, 206):
                        async for chunk in ar.aiter_bytes(65536):
                            buf.write(chunk)
                            if buf.tell() >= 10 * 1024 * 1024:
                                break
                if buf.tell() > 30000:
                    buf.seek(0)
                    files = {"file": ("audio.m4a", buf.read(), "audio/mp4")}
                    data = {"model": "whisper-large-v3-turbo", "response_format": "verbose_json", "language": "en"}
                    wr = await client.post(
                        "https://groq.com",
                        headers={"Authorization": f"Bearer {groq_key}"},
                        data=data,
                        files=files,
                        timeout=25.0,
                    )
                    if wr.status_code == 200:
                        wsegs = wr.json().get("segments") or []
                        parsed = [
                            {"start_sec": float(s.get("start", 0)), "duration_sec": max(2.0, float(s.get("end", 3)) - float(s.get("start", 0))), "text": (s.get("text") or "").strip()}
                            for s in wsegs if (s.get("text") or "").strip()
                        ]
                        if parsed:
                            return _rechunk_short(parsed)
            except Exception:
                pass

        # Tier 5: Guaranteed Auto-Generated Topic Practice Sentences via Groq Llama-3.3-70B (Never empty!)
        if groq_key:
            try:
                prompt = (
                    f"Generate 24 natural, practical English spoken sentences matching the YouTube lesson topic: '{video_title}'. "
                    "Each sentence 6 to 13 words, natural everyday/academic English. Return STRICT JSON: "
                    '{"sentences": ["sentence 1", "sentence 2", ...]}'
                )
                gr = await client.post(
                    "https://groq.com",
                    headers={"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"},
                    json={
                        "model": "llama-3.3-70b-versatile",
                        "temperature": 0.3,
                        "response_format": {"type": "json_object"},
                        "messages": [{"role": "user", "content": prompt}],
                    },
                    timeout=15.0,
                )
                if gr.status_code == 200:
                    arr = json.loads(gr.json()["choices"][0]["message"]["content"]).get("sentences") or []
                    if arr:
                        return [
                            {"idx": i, "start": round(i * 4.5, 2), "start_sec": round(i * 4.5, 2), "duration": 4.2, "duration_sec": 4.2, "text": str(s).strip(), "cefr": "B1"}
                            for i, s in enumerate(arr) if len(str(s).strip()) > 3
                        ]
            except Exception:
                pass
    return []