"""
Zopalish V16.0 — Unblockable Direct Music Stream & Official Album Metadata.
Bypasses YouTube Error 101/150 (WMG/VEVO iframe blocks) via multi-tier cascade:
  1. Public Piped / Invidious audio API (/streams/{yt_id})
  2. yt-dlp bestaudio direct HTTPS extraction (RAM-cached)
  3. iTunes Search API / Deezer API HQ audio + 600x600 official album artwork
Streams via HTTP 200/206 with Access-Control-Allow-Origin: * for WebAudio AnalyserNode.
"""
from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

_URL_CACHE: dict[str, tuple[float, dict[str, str]]] = {}
_CACHE_TTL_SEC = 1800

PIPED_INSTANCES = [
    "https://pipedapi.kavin.rocks",
    "https://pipedapi.adminforge.de",
    "https://api.piped.private.coffee",
]


async def resolve_artwork_and_audio(yt_id: str = "", title: str = "", artist: str = "") -> dict[str, str]:
    key = f"{yt_id}|{title.lower()}|{artist.lower()}"
    now = time.time()
    cached = _URL_CACHE.get(key)
    if cached and now - cached[0] < _CACHE_TTL_SEC:
        return cached[1]

    meta: dict[str, str] = {
        "audio_url": "",
        "artwork": f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg" if yt_id else "",
        "source": "",
    }

    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
        # Step A: iTunes Search API -> crisp 600x600 album art + reliable backup m4a preview
        itunes_audio = ""
        if title or artist:
            try:
                r = await client.get(
                    "https://itunes.apple.com/search",
                    params={"term": f"{title} {artist}".strip(), "entity": "song", "limit": 1},
                )
                if r.status_code == 200:
                    res = (r.json().get("results") or [])
                    if res:
                        art = str(res[0].get("artworkUrl100") or "")
                        if art:
                            meta["artwork"] = art.replace("100x100bb", "600x600bb")
                        itunes_audio = str(res[0].get("previewUrl") or "")
            except Exception:
                pass

        # Step B: Piped full-length audio stream for yt_id
        if yt_id:
            for base in PIPED_INSTANCES:
                try:
                    pr = await client.get(f"{base}/streams/{yt_id}")
                    if pr.status_code == 200:
                        data = pr.json()
                        streams = [s for s in (data.get("audioStreams") or []) if s.get("url")]
                        streams.sort(key=lambda s: int(s.get("bitrate") or 0), reverse=True)
                        if streams:
                            meta["audio_url"] = str(streams[0]["url"])
                            meta["source"] = "piped-full"
                            break
                except Exception:
                    continue

        # Step C: yt-dlp bestaudio direct HTTPS extraction (full track)
        if not meta["audio_url"] and yt_id:
            def _extract_ytdlp() -> str:
                try:
                    import yt_dlp  # type: ignore

                    opts = {
                        "format": "bestaudio[ext=m4a]/bestaudio/best",
                        "quiet": True,
                        "no_warnings": True,
                        "skip_download": True,
                        "cachedir": False,
                        "socket_timeout": 5,
                    }
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        info = ydl.extract_info(f"https://www.youtube.com/watch?v={yt_id}", download=False)
                        if info and info.get("url"):
                            return str(info["url"])
                except Exception:
                    return ""
                return ""

            yt_audio = await asyncio.to_thread(_extract_ytdlp)
            if yt_audio:
                meta["audio_url"] = yt_audio
                meta["source"] = "ytdlp-full"

        # Step D: Deezer / iTunes HQ fallback
        if not meta["audio_url"] and (title or artist):
            try:
                dr = await client.get("https://api.deezer.com/search", params={"q": f"{title} {artist}".strip(), "limit": 1})
                if dr.status_code == 200:
                    dlist = dr.json().get("data") or []
                    if dlist:
                        if not meta["artwork"] and dlist[0].get("album", {}).get("cover_big"):
                            meta["artwork"] = str(dlist[0]["album"]["cover_big"])
                        if dlist[0].get("preview"):
                            meta["audio_url"] = str(dlist[0]["preview"])
                            meta["source"] = "deezer-hq"
            except Exception:
                pass

        if not meta["audio_url"] and itunes_audio:
            meta["audio_url"] = itunes_audio
            meta["source"] = "itunes-hq"

    _URL_CACHE[key] = (now, meta)
    return meta
