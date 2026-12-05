"""
Live Production Verification against https://zopalish.id.vn/ (local dev servers OFF).
Tests single-root routing, Turso auth/logout/JWT-revocation/account-isolation,
and real OCR lemmatization + document analysis without modifying core content.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
import httpx

BASE_URL = os.environ.get("ZOPALISH_LIVE_URL", "https://zopalish.id.vn").rstrip("/")


def run_live() -> dict:
    out: dict = {"base_url": BASE_URL}
    with httpx.Client(base_url=BASE_URL, timeout=25.0) as client:
        # 1. Health & Version
        r_health = client.get("/health")
        assert r_health.status_code == 200, f"/health -> {r_health.status_code} {r_health.text}"
        health = r_health.json()
        assert health.get("version") == "15.2.0-arcade", health
        assert health.get("release_tag") == "UNIFIED-ROOT-AUTH-OCR-ARCADE-20261205", health
        assert health.get("cloud_backend") == "turso", health
        out["health"] = health

        for svg_name in ("shield.svg", "star.svg", "gem.svg"):
            r_svg = client.get(f"/assets/arcade/{svg_name}")
            assert r_svg.status_code == 200 and "<svg" in r_svg.text, f"/assets/arcade/{svg_name} -> {r_svg.status_code}"

        for m_id in ("arcade_memory", "arcade_sentence", "arcade_spelling", "arcade_listening"):
            r_rnd = client.get(f"/api/games/round?mode={m_id}&cefr=B1&count=6")
            assert r_rnd.status_code == 200 and len(r_rnd.json().get("items", [])) >= 4, f"{m_id} round failed"
        out["arcade_live_api_ok"] = True

        r_ready = client.get("/health/ready")
        assert r_ready.status_code == 200 and r_ready.json().get("ready") is True, r_ready.text

        # 2. Single Root Domain Routing
        r_root = client.get("/")
        assert r_root.status_code == 200 and "/app-assets/" in r_root.text, "Root / missing /app-assets/"
        assert "/next/assets/" not in r_root.text and '"/next/' not in r_root.text, "Root HTML still references /next/"
        assert client.get("/manifest.json").json().get("start_url") == "/"
        assert "zopalish-root-v2" in client.get("/sw.js").text

        r_next = client.get("/next/", follow_redirects=False)
        assert r_next.status_code == 302 and r_next.headers.get("location") == "/", (
            f"/next/ -> {r_next.status_code} loc={r_next.headers.get('location')}"
        )
        r_next_q = client.get("/next/vocab?tab=ocr", follow_redirects=False)
        assert r_next_q.status_code == 302 and r_next_q.headers.get("location") == "/?tab=ocr", (
            f"/next/vocab?tab=ocr -> {r_next_q.status_code} loc={r_next_q.headers.get('location')}"
        )
        out["routing_ok"] = True

        # 3. Clean Signed-Out -> Guest -> Register A -> Note -> Logout -> Revoked JWT 401 -> Relogin A -> Register B Isolation
        me0 = client.get("/api/auth/me").json()
        assert me0.get("auth_state") == "SIGNED_OUT" and me0.get("user") is None, me0

        g_res = client.post("/api/auth/guest").json()
        assert g_res.get("auth_state") == "GUEST"
        assert g_res["user"]["display_name"] == "Khách — Chưa đăng nhập"
        assert "user_g_" not in json.dumps(g_res, ensure_ascii=False)

        u1 = f"live_a_{uuid.uuid4().hex[:8]}"
        pw1 = "LiveProd!2026"
        reg1 = client.post(
            "/api/auth/register",
            json={"username": u1, "email": f"{u1}@example.invalid", "password": pw1, "display_name": "Live User A"},
        )
        assert reg1.status_code == 200, reg1.text
        tok1 = reg1.json()["token"]

        unique_note = f"LiveNote_{uuid.uuid4().hex[:8]}"
        r_note = client.post(
            "/api/notes",
            headers={"Authorization": f"Bearer {tok1}"},
            json={"word_or_title": unique_note, "content": "dolphin ocean live test", "tags": "live"},
        )
        assert r_note.status_code == 200, r_note.text

        # Logout revokes JWT & sets signed-out cookie
        r_out = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {tok1}"})
        assert r_out.status_code == 200 and r_out.json().get("auth_state") == "SIGNED_OUT"
        assert client.get("/api/auth/me").json().get("auth_state") == "SIGNED_OUT"
        assert client.get("/api/notes", headers={"Authorization": f"Bearer {tok1}"}).status_code == 401
        assert client.get("/api/srs/decks", headers={"Authorization": f"Bearer {tok1}"}).status_code == 401

        # Wrong password -> 401
        assert client.post("/api/auth/login", json={"username": u1, "password": "bad"}).status_code == 401

        # Relogin User A preserves note on Turso
        r_in1 = client.post("/api/auth/login", json={"username": u1, "password": pw1})
        assert r_in1.status_code == 200
        tok1_re = r_in1.json()["token"]
        notes1 = client.get("/api/notes", headers={"Authorization": f"Bearer {tok1_re}"}).json().get("notes", [])
        assert any(n.get("word_or_title") == unique_note for n in notes1), notes1

        # User B isolation + Admin RBAC
        client.post("/api/auth/logout", headers={"Authorization": f"Bearer {tok1_re}"})
        u2 = f"live_b_{uuid.uuid4().hex[:8]}"
        reg2 = client.post(
            "/api/auth/register",
            json={"username": u2, "email": f"{u2}@example.invalid", "password": pw1, "display_name": "Live User B"},
        )
        assert reg2.status_code == 200
        tok2 = reg2.json()["token"]
        notes2 = client.get("/api/notes", headers={"Authorization": f"Bearer {tok2}"}).json().get("notes", [])
        assert not any(n.get("word_or_title") == unique_note for n in notes2), "Cross-user note leakage!"
        assert client.get("/api/admin/knowledge/drive-status", headers={"Authorization": f"Bearer {tok2}"}).status_code in (401, 403)
        r_g1 = client.post(
            "/api/games/complete",
            headers={"Authorization": f"Bearer {tok1_re}"},
            json={"mode": "arcade_memory", "score": 140, "correct": 4, "total": 4, "max_combo": 4, "cefr": "B1", "duration_sec": 30},
        )
        assert r_g1.status_code == 200 and int(r_g1.json()["profile"]["xp"]) > 0, r_g1.text
        out["auth_turso_isolation_ok"] = True

        # 4. Real OCR & Lemma Endpoint on Live Render
        r_ocr = client.post(
            "/api/ocr/scan",
            data={"extracted_text": "She looked after the dolphins carefully every morning."},
        )
        assert r_ocr.status_code == 200, r_ocr.text
        ocr_words = [str(m.get("word", "")).lower() for m in r_ocr.json().get("matched_vocab", [])]
        assert "look after" in ocr_words, ocr_words
        assert any(w in ocr_words for w in ("dolphin", "dolphins")), ocr_words

        r_doc = client.post(
            "/api/ocr/analyze-document",
            json={"text": "Marine biologists protect ocean habitats. Dolphins communicate underwater."},
        )
        assert r_doc.status_code == 200 and r_doc.json().get("sentence_count", 0) >= 2, r_doc.text
        out["ocr_ok"] = True
        out["ocr_words_sample"] = ocr_words[:8]

    return {"ok": True, **out}


if __name__ == "__main__":
    print(json.dumps(run_live(), ensure_ascii=False, indent=2))
