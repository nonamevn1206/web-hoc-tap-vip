"""
Zopalish ULTRA — Fast Delta Verification Suite:
  1. Single Official Root Domain Routing (/ at root, /app-assets/, /sw.js, /manifest.json, /next/* -> 302 /)
  2. Complete Auth, Logout, Guest Separation, Session Security, Rate Limiting & Admin RBAC
  3. Genuine OCR Pipeline, English Lemma + Phrasal Verb Matching & Isolated Document Structure Analysis
  4. Storage Care Safe Temp Cleanup & Honest Google Drive Server Status Reporting
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import uuid
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import ai_engine, auto_storage_care, server  # noqa: E402


async def _create_temp_admin() -> tuple[str, str]:
    if not server.cloud_db._initialized:
        await server.cloud_db.init()
    uid = f"adm_delta_{uuid.uuid4().hex[:8]}"
    await server.cloud_db.execute(
        """
        INSERT OR REPLACE INTO users (id, username, email, password_hash, display_name, role, plan, cefr_level, xp, streak_days)
        VALUES (?, ?, ?, ?, 'Delta Admin', 'admin', 'pro', 'C1', 100, 3)
        """,
        (uid, uid, f"{uid}@example.local", "$2b$12$dummyHash0000000000000000000000000000000000000000"),
    )
    tok = server._create_jwt(uid, uid, "admin")
    return uid, tok


def run_suite() -> dict:
    server._LOGIN_FAIL_BUCKETS.clear()

    with TestClient(server.app) as client:
        # 1. Single Official Root Domain Routing
        r_root = client.get("/")
        assert r_root.status_code == 200, f"GET / status={r_root.status_code}"
        root_html = r_root.text
        assert "/app-assets/" in root_html, "Root HTML missing /app-assets/"
        assert "/next/assets/" not in root_html and '"/next/' not in root_html, "Root HTML still references /next/"

        r_manifest = client.get("/manifest.json")
        assert r_manifest.status_code == 200, f"manifest status={r_manifest.status_code}"
        manifest = r_manifest.json()
        assert manifest.get("start_url") == "/", f"manifest start_url={manifest.get('start_url')}"

        r_sw = client.get("/sw.js")
        assert r_sw.status_code == 200 and "zopalish-root-v2" in r_sw.text, "Root sw.js mismatch"

        r_next = client.get("/next/", follow_redirects=False)
        assert r_next.status_code == 302 and r_next.headers.get("location") == "/", (
            f"/next/ redirect={r_next.status_code} loc={r_next.headers.get('location')}"
        )

        r_next_q = client.get("/next/vocab?tab=ocr", follow_redirects=False)
        assert r_next_q.status_code == 302 and r_next_q.headers.get("location") == "/?tab=ocr", (
            f"/next/vocab?tab=ocr redirect={r_next_q.status_code} loc={r_next_q.headers.get('location')}"
        )

        # 2. Signed-out vs Guest vs Registered Auth Lifecycle
        r_me_clean = client.get("/api/auth/me")
        assert r_me_clean.status_code == 200
        me_clean = r_me_clean.json()
        assert me_clean.get("auth_state") == "SIGNED_OUT" and me_clean.get("user") is None, me_clean

        r_guest = client.post("/api/auth/guest")
        assert r_guest.status_code == 200
        guest_json = r_guest.json()
        assert guest_json.get("auth_state") == "GUEST", guest_json
        assert guest_json["user"]["display_name"] == "Khách — Chưa đăng nhập", guest_json
        assert "user_g_" not in json.dumps(guest_json, ensure_ascii=False), f"Raw user_g_ leaked: {guest_json}"

        r_me_guest = client.get("/api/auth/me")
        assert r_me_guest.status_code == 200
        me_guest = r_me_guest.json()
        assert me_guest.get("auth_state") == "GUEST" and me_guest.get("is_guest") is True, me_guest
        assert "user_g_" not in json.dumps(me_guest, ensure_ascii=False), f"Raw user_g_ leaked in /me: {me_guest}"

        # Register real user
        uname = f"delta_u_{uuid.uuid4().hex[:8]}"
        email = f"{uname}@example.local"
        pw1 = "ZopaDelta!2026"
        r_reg = client.post(
            "/api/auth/register",
            json={
                "username": uname,
                "email": email,
                "password": pw1,
                "display_name": "Delta Learner",
                "target_exam": "IELTS",
            },
        )
        assert r_reg.status_code == 200, f"register failed: {r_reg.text}"
        reg_data = r_reg.json()
        tok1 = reg_data["token"]
        uid = reg_data["user"]["id"]
        assert reg_data.get("auth_state") == "AUTHENTICATED_USER"
        set_cookie_hdr = " ".join(r_reg.headers.get_list("set-cookie"))
        assert "zopa_auth=" in set_cookie_hdr and "httponly" in set_cookie_hdr.lower(), (
            f"Missing HttpOnly zopa_auth cookie: {set_cookie_hdr}"
        )

        # Authenticated protected endpoints work
        r_note = client.post(
            "/api/notes",
            headers={"Authorization": f"Bearer {tok1}"},
            json={"word_or_title": "dolphin", "content": "Delta note test", "tags": "ocr"},
        )
        assert r_note.status_code == 200, f"create note failed: {r_note.text}"

        # Logout revokes JWT & sets signed-out cookie
        r_out = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {tok1}"})
        assert r_out.status_code == 200 and r_out.json().get("auth_state") == "SIGNED_OUT"

        r_me_after_out = client.get("/api/auth/me")
        assert r_me_after_out.status_code == 200
        assert r_me_after_out.json().get("auth_state") == "SIGNED_OUT", r_me_after_out.json()

        # Reusing revoked Bearer JWT MUST return 401
        r_revoked_notes = client.get("/api/notes", headers={"Authorization": f"Bearer {tok1}"})
        assert r_revoked_notes.status_code == 401, f"Revoked token /api/notes={r_revoked_notes.status_code}"

        r_revoked_srs = client.get("/api/srs/decks", headers={"Authorization": f"Bearer {tok1}"})
        assert r_revoked_srs.status_code == 401, f"Revoked token /api/srs/decks={r_revoked_srs.status_code}"

        # Wrong password -> 401 and sliding window rate limit -> 429
        r_bad = client.post("/api/auth/login", json={"username": uname, "password": "wrong-password"})
        assert r_bad.status_code == 401, f"Wrong password expected 401, got {r_bad.status_code}"

        rl_uname = f"rl_u_{uuid.uuid4().hex[:6]}"
        statuses = []
        for _ in range(14):
            resp = client.post("/api/auth/login", json={"username": rl_uname, "password": "bad"})
            statuses.append(resp.status_code)
        assert 429 in statuses, f"Expected 429 rate limit after repeated bad logins, got {statuses}"

        # Login with valid password -> Change password -> Old token revoked
        r_login = client.post("/api/auth/login", json={"username": email, "password": pw1})
        assert r_login.status_code == 200, f"Email login failed: {r_login.text}"
        tok2 = r_login.json()["token"]

        pw2 = "NewDelta!2026"
        r_chpw = client.post(
            "/api/auth/change-password",
            headers={"Authorization": f"Bearer {tok2}"},
            json={"current_password": pw1, "new_password": pw2},
        )
        assert r_chpw.status_code == 200 and r_chpw.json().get("token"), f"change-password={r_chpw.text}"
        tok3 = r_chpw.json()["token"]
        assert client.get("/api/notes", headers={"Authorization": f"Bearer {tok2}"}).status_code == 401
        assert client.get("/api/notes", headers={"Authorization": f"Bearer {tok3}"}).status_code == 200

        # Non-admin blocked from /api/admin/*
        r_non_adm = client.get("/api/admin/knowledge/drive-status", headers={"Authorization": f"Bearer {tok3}"})
        assert r_non_adm.status_code in (401, 403), f"Expected 401/403 for non-admin, got {r_non_adm.status_code}"

        # 3. Genuine OCR & Lemma / Phrasal Verb Analyzer
        r_ocr = client.post(
            "/api/ocr/scan",
            data={"extracted_text": "She looked after the dolphins carefully every morning."},
        )
        assert r_ocr.status_code == 200, f"OCR scan failed: {r_ocr.text}"
        ocr_payload = r_ocr.json()
        matched_words = [str(m.get("word", "")).lower() for m in ocr_payload.get("matched_vocab", [])]
        assert "look after" in matched_words, f"Expected phrasal verb 'look after', got {matched_words}"
        assert any(w in matched_words for w in ("dolphin", "dolphins")), f"Expected dolphin match, got {matched_words}"

        # No bogus ASCII binary scraping when tesseract CLI is absent
        with mock.patch("shutil.which", return_value=None):
            fake_png = b"\x89PNG\r\n\x1a\nFAKE_HEADER_BYTES_DO_NOT_SCRAPE_ME_XYZ"
            r_no_tess = client.post(
                "/api/ocr/scan",
                files={"file": ("test.png", fake_png, "image/png")},
            )
            assert r_no_tess.status_code == 200, r_no_tess.text
            res_no_tess = r_no_tess.json()
            assert res_no_tess.get("ocr_mode") == "tesseract_unavailable" or res_no_tess.get("ocr_engine") == "tesseract_unavailable", res_no_tess
            assert res_no_tess.get("extracted_text", "") == "", (
                f"Scraped binary junk instead of empty text: {res_no_tess}"
            )

        r_doc = client.post(
            "/api/ocr/analyze-document",
            json={"text": "Marine biologists protect ocean habitats. Dolphins communicate using echolocation."},
        )
        assert r_doc.status_code == 200, f"analyze-document failed: {r_doc.text}"
        doc_json = r_doc.json()
        assert doc_json.get("sentence_count", 0) >= 2 and doc_json.get("word_count", 0) >= 8, doc_json

        # 4. Storage Care Safe Temp Cleanup + Admin Drive Status
        import anyio

        admin_id, adm_tok = anyio.run(_create_temp_admin)
        r_drv = client.get("/api/admin/knowledge/drive-status", headers={"Authorization": f"Bearer {adm_tok}"})
        assert r_drv.status_code == 200, f"drive-status failed: {r_drv.text}"
        drv_json = r_drv.json()
        assert "oauth_configured" in drv_json and "missing_server_env_vars" in drv_json and drv_json.get("zero_secrets") is True, drv_json

        # Put disposable temp file inside auto_storage_care temp folder & verify cleanup keeps user DB
        tmp_probe = PROJECT_ROOT / "data" / "tmp" / f"delta_dispose_{uuid.uuid4().hex[:6]}.tmp"
        tmp_probe.parent.mkdir(parents=True, exist_ok=True)
        tmp_probe.write_bytes(b"disposable-cache-bytes")
        old_mtime = 1_600_000_000
        os.utime(tmp_probe, (old_mtime, old_mtime))

        r_clean = client.post(
            "/api/admin/storage-care/run",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={"dry_run": False},
        )
        assert r_clean.status_code == 200, f"storage-care run failed: {r_clean.text}"
        assert (PROJECT_ROOT / "data" / "omni_english.db").exists(), "Core vocab DB missing after cleanup!"

        # Check user note still survives
        r_notes_still = client.get("/api/notes", headers={"Authorization": f"Bearer {tok3}"})
        assert r_notes_still.status_code == 200 and len(r_notes_still.json().get("notes", [])) >= 1

    return {
        "ok": True,
        "uid_tested": uid,
        "admin_tested": admin_id,
        "ocr_matched_count": len(matched_words),
        "drive_status": drv_json,
    }


if __name__ == "__main__":
    out = run_suite()
    print(json.dumps(out, ensure_ascii=False, indent=2))
