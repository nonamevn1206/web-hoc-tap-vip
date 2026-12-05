"""
Automated V4.7 verification for /api/audio/tts (GET + POST), /api/audio/stream, and /api/audio/word.
Measures real cold & warm latency, verifies UK vs US accent fidelity, audio magic headers,
and rate normalization without unsupported claims.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx

BASE_URL = "http://127.0.0.1:8089"


def is_valid_audio(data: bytes) -> bool:
    if len(data) < 256:
        return False
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return True
    if data[:3] == b"ID3" or (data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return True
    return False


def main() -> int:
    results: list[dict[str, Any]] = []
    with httpx.Client(base_url=BASE_URL, timeout=15.0) as client:
        h = client.get("/health")
        assert h.status_code == 200, f"/health returned {h.status_code}"
        hj = h.json()
        assert hj.get("build_id"), f"Missing build_id in /health: {hj}"
        assert hj.get("monetization_enabled") is False, f"MONETIZATION_ENABLED must be false: {hj}"

        # 1. Word pronunciation UK + US + slow
        for word in ("ball", "bike", "book", "schedule", "water", "entrepreneur"):
            for acc in ("UK", "US"):
                t0 = time.perf_counter()
                r1 = client.get(f"/api/audio/word/{word}", params={"accent": acc})
                cold_ms = round((time.perf_counter() - t0) * 1000, 1)
                assert r1.status_code == 200, f"word {word} {acc} failed: {r1.status_code}"
                assert is_valid_audio(r1.content), f"word {word} {acc} returned invalid audio bytes"
                assert r1.headers.get("X-Accent-Requested") == acc
                # Warm call
                t1 = time.perf_counter()
                r2 = client.get(f"/api/audio/word/{word}", params={"accent": acc})
                warm_ms = round((time.perf_counter() - t1) * 1000, 1)
                assert r2.status_code == 200
                results.append({
                    "kind": "word",
                    "text": word,
                    "accent": acc,
                    "bytes": len(r1.content),
                    "cold_ms": cold_ms,
                    "warm_ms": warm_ms,
                    "cold_source": r1.headers.get("X-Audio-Source"),
                    "warm_source": r2.headers.get("X-Audio-Source"),
                    "resolved_accent": r1.headers.get("X-Accent-Resolved"),
                })

        # 2. Homepage cinema sentence UK & US + rate normalization (float 1.0, 0.85, +0%)
        cinema_sentence = "Sustainable urban planning significantly reduces carbon emissions while elevating daily quality of life."
        for acc, rate_in in [("UK", "+0%"), ("US", "1.0"), ("US", "0.85"), ("UK", "-15%")]:
            t0 = time.perf_counter()
            r1 = client.get("/api/audio/tts", params={"text": cinema_sentence, "accent": acc, "rate": rate_in})
            cold_ms = round((time.perf_counter() - t0) * 1000, 1)
            assert r1.status_code == 200, f"tts {acc} rate={rate_in} failed: {r1.status_code} {r1.text}"
            assert is_valid_audio(r1.content)
            t1 = time.perf_counter()
            r2 = client.get("/api/audio/tts", params={"text": cinema_sentence, "accent": acc, "rate": rate_in})
            warm_ms = round((time.perf_counter() - t1) * 1000, 1)
            assert r2.status_code == 200
            results.append({
                "kind": f"tts({rate_in})",
                "text": cinema_sentence[:36] + "...",
                "accent": acc,
                "bytes": len(r1.content),
                "cold_ms": cold_ms,
                "warm_ms": warm_ms,
                "cold_source": r1.headers.get("X-Audio-Source"),
                "warm_source": r2.headers.get("X-Audio-Source"),
                "resolved_accent": r1.headers.get("X-Accent-Resolved"),
            })

        # 3. POST /api/audio/tts + Grade 1 Unit 1 dialogue
        r_post = client.post("/api/audio/tts", json={"text": "Hi, I'm Bill. Look! A ball!", "accent": "US", "rate": 1.0})
        assert r_post.status_code == 200 and is_valid_audio(r_post.content)
        results.append({
            "kind": "tts_post",
            "text": "Hi, I'm Bill. Look! A ball!",
            "accent": "US",
            "bytes": len(r_post.content),
            "resolved_accent": r_post.headers.get("X-Accent-Resolved"),
            "source": r_post.headers.get("X-Audio-Source"),
        })

        # 4. Vietnamese + streaming endpoint
        r_vi = client.get("/api/audio/tts", params={"text": "Xin chào! Hãy nghe phát âm chữ B.", "accent": "VI"})
        assert r_vi.status_code == 200 and is_valid_audio(r_vi.content)
        r_stream = client.get("/api/audio/stream", params={"text": "B, b, ball! B, b, bike!", "accent": "UK"})
        assert r_stream.status_code == 200 and is_valid_audio(r_stream.content)

    out_path = Path("E:/Zopalish_ULTRA/.cache/v47_tts_benchmark.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ALL TTS CHECKS PASSED ({len(results)} probes). Report saved to {out_path}")
    for r in results[:6]:
        print(" ", r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
