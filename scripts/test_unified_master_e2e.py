"""
Zopalish ULTRA — Unified Master End-to-End Verification Suite.

Verifies all unified architecture guarantees via FastAPI `TestClient`:
  (a) Zero quarantined semantic-mismatch animal audio served on `/api/media/real-library`
  (b) Knowledge Engine multi-format ingest + crash checkpoint resume with 0 duplicates
  (c) Exam Blueprint official specs & duplicate check
  (d) Offline Pack SHA-256 verification & assembled local practice
  (e) 2-user (`A`/`B`) sync idempotency, conflict preservation (`server_newer_preserved`),
      and zero cross-user leakage
  (f) Storage Care preserves pending sync + protected records & 32-folder Cloud Blueprint
  (g) Admin RBAC `401`/`403` enforcement on `/api/admin/knowledge/*` & `/api/admin/storage-care/*`
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from starlette.routing import Mount

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Direct imports of all required unified modules
from backend import (  # noqa: E402
    auto_storage_care,
    exam_blueprint_engine,
    knowledge_engine,
    offline_pack_engine,
    real_media_routes,
    server,
    storage_provider,
    sync_queue_routes,
)


def _mount_router_before_static(app: Any, router: Any) -> None:
    """Mount router in `server.app` ahead of any root StaticFiles catch-all mount."""
    existing_paths = {getattr(r, "path", "") for r in app.router.routes}
    router_paths = {getattr(r, "path", "") for r in router.routes if getattr(r, "path", "")}
    if not router_paths.issubset(existing_paths):
        app.include_router(router)
    non_root = [r for r in app.router.routes if not (isinstance(r, Mount) and r.path == "")]
    root_mounts = [r for r in app.router.routes if isinstance(r, Mount) and r.path == ""]
    app.router.routes[:] = non_root + root_mounts


async def _seed_test_users() -> tuple[str, str, str, str]:
    """Ensure test admin, student, user_a, user_b exist in `server.cloud_db`."""
    if not server.cloud_db._initialized:
        await server.cloud_db.init()

    admin_id = f"e2e_admin_{uuid.uuid4().hex[:8]}"
    student_id = f"e2e_student_{uuid.uuid4().hex[:8]}"
    user_a_id = f"e2e_sync_a_{uuid.uuid4().hex[:8]}"
    user_b_id = f"e2e_sync_b_{uuid.uuid4().hex[:8]}"

    users = [
        (admin_id, admin_id, f"{admin_id}@example.local", "E2E Admin", "admin"),
        (student_id, student_id, f"{student_id}@example.local", "E2E Student", "student"),
        (user_a_id, user_a_id, f"{user_a_id}@example.local", "E2E User A", "student"),
        (user_b_id, user_b_id, f"{user_b_id}@example.local", "E2E User B", "student"),
    ]
    pw_hash = "$2b$12$e2eDummyHashNotUsedForLogin00000000000000000000000000"
    for uid, uname, email, dname, role in users:
        await server.cloud_db.execute(
            """
            INSERT OR REPLACE INTO users (id, username, email, password_hash, display_name, role, plan, cefr_level, xp, streak_days)
            VALUES (?, ?, ?, ?, ?, ?, 'free', 'B1', 0, 1)
            """,
            (uid, uname, email, pw_hash, dname, role),
        )
    return admin_id, student_id, user_a_id, user_b_id


def run_suite() -> dict[str, Any]:
    # Wire any modular routers not yet permanently mounted in server.py ahead of StaticFiles
    for mod in (
        knowledge_engine,
        exam_blueprint_engine,
        offline_pack_engine,
        sync_queue_routes,
        auto_storage_care,
        real_media_routes,
    ):
        _mount_router_before_static(server.app, mod.router)

    # Isolate KnowledgeEngine DB to a temporary directory so production data stays clean
    tmp_dir = Path(tempfile.mkdtemp(prefix="zopa_e2e_ke_"))
    orig_engine = knowledge_engine._DEFAULT_ENGINE
    knowledge_engine._DEFAULT_ENGINE = knowledge_engine.KnowledgeEngine(db_path=tmp_dir / "ke_e2e.sqlite")

    results: dict[str, Any] = {}
    try:
        with TestClient(server.app) as client:
            admin_id, student_id, user_a_id, user_b_id = client.portal.call(_seed_test_users)
            admin_tok = server._create_jwt(admin_id, admin_id)
            student_tok = server._create_jwt(student_id, student_id)
            user_a_tok = server._create_jwt(user_a_id, user_a_id)
            user_b_tok = server._create_jwt(user_b_id, user_b_id)

            h_admin = {"Authorization": f"Bearer {admin_tok}"}
            h_student = {"Authorization": f"Bearer {student_tok}", "X-User-Role": "admin"}
            h_a = {"Authorization": f"Bearer {user_a_tok}"}
            h_b = {"Authorization": f"Bearer {user_b_tok}"}

            # ------------------------------------------------------------------
            # (a) Zero quarantined semantic-mismatch animal audio served
            # ------------------------------------------------------------------
            cov_res = client.get("/api/media/coverage-summary")
            assert cov_res.status_code == 200, cov_res.text
            cov = cov_res.json()
            quarantined_ids = set(cov.get("quarantined_ids") or [])
            assert cov.get("audibly_reviewed_count") == 0, cov

            lib_res = client.get("/api/media/real-library", params={"limit": 500})
            assert lib_res.status_code == 200, lib_res.text
            lib_items = lib_res.json().get("items") or []
            assert len(lib_items) > 0
            quarantined_leaks = [
                it["content_id"]
                for it in lib_items
                if (
                    it.get("content_id") in quarantined_ids
                    or it.get("audio_verification_status") == "quarantined_semantic_mismatch"
                )
                and (bool(it.get("has_audio")) or bool(it.get("audio_url")))
            ]
            assert len(quarantined_leaks) == 0, f"Quarantined audio leaked: {quarantined_leaks}"
            results["a_media_quarantine"] = {
                "passed": True,
                "total_library_items": len(lib_items),
                "quarantined_ids_count": len(quarantined_ids),
                "leaked_audio_count": len(quarantined_leaks),
            }

            # ------------------------------------------------------------------
            # (b) Knowledge Engine multi-format ingest + crash checkpoint resume (0 duplicates)
            # ------------------------------------------------------------------
            multi_formats = [
                ("grammar_b2.md", "# B2 Conditionals\nMixed conditionals express unreal past conditions with present results.", "grammar_rules_and_drills"),
                ("vocab_pack.csv", "word,pos,meaning_vi,cefr\nresilient,adj,kien cuong,B2\nmeticulous,adj,ti mi,C1", "vocab_academic_awl"),
                ("ielts_notes.json", json.dumps({"topic": "Academic Writing Task 2", "cefr": "B2", "tips": ["Cohesion", "Lexical resource"]}), "ielts_academic_general"),
                ("listening_tip.txt", "Always predict part of speech before listening to gap-fill items.", "listening_comprehension_scripts"),
            ]
            ingested_ids = []
            for fname, text, cat in multi_formats:
                r_ing = client.post(
                    "/api/admin/knowledge/ingest",
                    headers=h_admin,
                    json={"filename": fname, "content_text": text, "category": cat, "cefr": "B2"},
                )
                assert r_ing.status_code == 200, r_ing.text
                d_ing = r_ing.json()
                assert d_ing["job"]["state"] == "PUBLISHED", d_ing
                ingested_ids.append(d_ing["job"]["job_id"])

            # Crash mid-INDEXING + checkpoint resume -> 0 duplicates
            crash_key = f"crash_idem_{uuid.uuid4().hex[:8]}"
            crash_text = (
                "Paragraph 1: IELTS Academic reading strategies include skimming for gist, scanning for specific dates and names, "
                "and identifying writer claims accurately across complex academic passages.\n\n"
                "Paragraph 2: True/False/Not Given items require distinguishing between statements that contradict the passage "
                "versus statements whose information is absent from the text.\n\n"
                "Paragraph 3: Summary completion rewards noticing lexical paraphrasing, passive voice shifts, and collocations "
                "across paragraphs while staying strictly within the stated word limit."
            )
            r_crash = client.post(
                "/api/admin/knowledge/ingest",
                headers=h_admin,
                json={
                    "filename": "crash_recovery_doc.md",
                    "content_text": crash_text,
                    "category": "reading_passages_nonfiction",
                    "cefr": "B2",
                    "idempotency_key": crash_key,
                    "simulate_crash_at_stage": "INDEXING",
                },
            )
            assert r_crash.status_code == 200, r_crash.text
            d_crash = r_crash.json()
            crashed_job_id = d_crash["job"]["job_id"]
            assert d_crash["job"]["state"] == "RETRY_PENDING", d_crash

            r_resumed = client.post(
                f"/api/admin/knowledge/jobs/{crashed_job_id}/resume",
                headers=h_admin,
            )
            assert r_resumed.status_code == 200, r_resumed.text
            d_resumed = r_resumed.json()
            assert d_resumed["job"]["state"] == "PUBLISHED", d_resumed

            sum_before = client.get("/api/admin/knowledge/intelligence/summary", headers=h_admin).json()
            chunks_before = sum_before["knowledge_queue"]["total_chunks"]

            # Re-submit identical idempotency key -> 0 duplicate chunks added
            r_dup_ing = client.post(
                "/api/admin/knowledge/ingest",
                headers=h_admin,
                json={
                    "filename": "crash_recovery_doc.md",
                    "content_text": crash_text,
                    "category": "reading_passages_nonfiction",
                    "cefr": "B2",
                    "idempotency_key": crash_key,
                },
            )
            assert r_dup_ing.status_code == 200, r_dup_ing.text
            sum_after = client.get("/api/admin/knowledge/intelligence/summary", headers=h_admin).json()
            chunks_after = sum_after["knowledge_queue"]["total_chunks"]
            assert chunks_after == chunks_before, (chunks_before, chunks_after)

            results["b_knowledge_ingest_recovery"] = {
                "passed": True,
                "formats_ingested": len(multi_formats),
                "crashed_job_id": crashed_job_id,
                "resumed_state": d_resumed["job"]["state"],
                "chunks_before_reingest": chunks_before,
                "chunks_after_reingest": chunks_after,
                "duplicates_added": chunks_after - chunks_before,
            }

            # ------------------------------------------------------------------
            # (c) Exam Blueprint official specs & duplicate check
            # ------------------------------------------------------------------
            r_bps = client.get("/api/admin/knowledge/blueprints", headers=h_admin)
            assert r_bps.status_code == 200, r_bps.text
            bps = r_bps.json()
            assert bps["total_blueprints"] == 11, bps

            r_gen = client.post(
                "/api/admin/knowledge/generate-exam",
                headers=h_admin,
                json={
                    "blueprint_id": "IELTS_AC",
                    "mode": "source_grounded_mock",
                    "cefr": "B2",
                    "topic": "Environment & Education",
                    "question_count": 8,
                },
            )
            assert r_gen.status_code == 200, r_gen.text
            exam_obj = r_gen.json()["exam"]
            assert exam_obj["blueprint_id"] == "IELTS_AC"
            assert exam_obj["is_official_exam"] is False
            assert exam_obj["duplicate_check"]["passed"] is True
            assert len(exam_obj["questions"]) > 0

            # Explicit duplicate-stem rejection check
            dup_res = exam_blueprint_engine.check_question_duplicates(
                [
                    {"question": "Choose the best synonym for resilient in academic writing.", "answer": "A"},
                    {"question": "Choose the best synonym for resilient in academic writing.", "answer": "B"},
                ]
            )
            assert dup_res["passed"] is False and dup_res["exact_duplicates"] == 1 and dup_res["unique_ratio"] == 0.5, dup_res

            results["c_exam_blueprint"] = {
                "passed": True,
                "total_blueprints": bps["total_blueprints"],
                "generated_questions": len(exam_obj["questions"]),
                "duplicate_check_passed": exam_obj["duplicate_check"]["passed"],
                "exact_dup_rejected": dup_res["exact_duplicates"],
            }

            # ------------------------------------------------------------------
            # (d) Offline Pack SHA-256 & assembled local practice
            # ------------------------------------------------------------------
            r_packs = client.get("/api/offline/packs")
            assert r_packs.status_code == 200, r_packs.text
            packs_data = r_packs.json()
            assert packs_data["youtube_embeds_online_only"] is True
            assert len(packs_data["packs"]) >= 10
            first_pack = next(
                (p for p in packs_data["packs"] if p.get("item_count", 0) > 0),
                packs_data["packs"][0],
            )
            assert first_pack["size_bytes"] > 0 and len(first_pack["sha256"]) == 64

            r_detail = client.get(f"/api/offline/packs/{first_pack['pack_id']}")
            assert r_detail.status_code == 200, r_detail.text
            pack_detail = r_detail.json()["pack"]
            core_for_hash = {
                k: v
                for k, v in pack_detail.items()
                if k not in ("sha256", "size_bytes", "offline_ready")
            }
            computed_sha = hashlib.sha256(
                json.dumps(core_for_hash, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            assert computed_sha == first_pack["sha256"], (computed_sha, first_pack["sha256"])

            r_asm = client.post(
                "/api/offline/assemble-exam",
                json={"exam_family": "IELTS", "cefr": "B2", "question_count": 5},
            )
            assert r_asm.status_code == 200, r_asm.text
            asm_exam = r_asm.json()["exam"]
            assert asm_exam["offline_assembled"] is True
            assert asm_exam["is_official_exam"] is False
            assert asm_exam["youtube_embeds_online_only"] is True
            assert len(asm_exam["sha256"]) == 64

            results["d_offline_packs"] = {
                "passed": True,
                "total_packs": packs_data["total_packs"],
                "verified_pack_id": first_pack["pack_id"],
                "sha256_matched": True,
                "assembled_questions": len(asm_exam["questions"]),
            }

            # ------------------------------------------------------------------
            # (e) 2-user (A/B) sync idempotency, conflict preservation, zero cross-user leakage
            # ------------------------------------------------------------------
            # User A writes T1, then T2, then stale T_mid -> server_newer_preserved (both saved!)
            # Also attempts to spoof user_id=user_b_id in JSON body -> must stay user_a_id!
            s1 = client.post(
                "/api/sync/batch",
                headers=h_a,
                json={
                    "user_id": user_b_id,
                    "operations": [
                        {
                            "idempotency_key": "e2e_idem_1",
                            "entity_type": "srs_card",
                            "entity_id": "card_resilient",
                            "op_type": "upsert",
                            "client_updated_at": "2026-12-05T10:00:00Z",
                            "client_version": 1,
                            "payload": {"ease": 2.5, "reps": 1},
                            "user_id": user_b_id,
                        }
                    ],
                },
            )
            assert s1.status_code == 200 and s1.json()["user_id"] == user_a_id
            assert s1.json()["applied_count"] == 1

            # Duplicate idempotency key -> duplicate_ignored
            s1_dup = client.post(
                "/api/sync/batch",
                headers=h_a,
                json={
                    "operations": [
                        {
                            "idempotency_key": "e2e_idem_1",
                            "entity_type": "srs_card",
                            "entity_id": "card_resilient",
                            "client_updated_at": "2026-12-05T10:00:00Z",
                            "payload": {"ease": 2.5, "reps": 1},
                        }
                    ]
                },
            )
            assert s1_dup.status_code == 200
            assert s1_dup.json()["duplicate_ignored_count"] == 1
            assert s1_dup.json()["results"][0]["status"] == "duplicate_ignored"

            # Newer server update at 12:00Z
            s2 = client.post(
                "/api/sync/batch",
                headers=h_a,
                json={
                    "operations": [
                        {
                            "idempotency_key": "e2e_idem_2_newer",
                            "entity_type": "srs_card",
                            "entity_id": "card_resilient",
                            "client_updated_at": "2026-12-05T12:00:00Z",
                            "payload": {"ease": 2.8, "reps": 3},
                        }
                    ]
                },
            )
            assert s2.status_code == 200 and s2.json()["applied_count"] == 1

            # Stale offline edit at 11:00Z -> server_newer_preserved & both archived
            s3 = client.post(
                "/api/sync/batch",
                headers=h_a,
                json={
                    "operations": [
                        {
                            "idempotency_key": "e2e_idem_3_stale",
                            "entity_type": "srs_card",
                            "entity_id": "card_resilient",
                            "client_updated_at": "2026-12-05T11:00:00Z",
                            "payload": {"ease": 2.1, "reps": 2},
                        }
                    ]
                },
            )
            assert s3.status_code == 200
            d3 = s3.json()
            assert d3["conflict_preserved_count"] == 1
            assert d3["results"][0]["status"] == "server_newer_preserved"
            assert d3["results"][0]["preserved_both"] is True
            assert d3["results"][0]["server_payload"]["reps"] == 3

            # User B sends same idempotency_key & entity_id -> isolated completely
            sb = client.post(
                "/api/sync/batch",
                headers=h_b,
                json={
                    "operations": [
                        {
                            "idempotency_key": "e2e_idem_1",
                            "entity_type": "srs_card",
                            "entity_id": "card_resilient",
                            "client_updated_at": "2026-12-05T10:15:00Z",
                            "payload": {"ease": 1.9, "reps": 99},
                        }
                    ]
                },
            )
            assert sb.status_code == 200 and sb.json()["user_id"] == user_b_id
            assert sb.json()["applied_count"] == 1

            st_a = client.get("/api/sync/status", headers=h_a).json()
            st_b = client.get("/api/sync/status", headers=h_b).json()
            assert st_a["counts"]["archived_conflicts"] >= 1
            assert st_b["counts"]["archived_conflicts"] == 0
            assert st_a["records"][0]["payload"]["reps"] == 3
            assert st_b["records"][0]["payload"]["reps"] == 99

            results["e_sync_isolation_conflicts"] = {
                "passed": True,
                "spoofed_user_id_blocked": True,
                "duplicate_ignored": True,
                "server_newer_preserved": True,
                "both_payloads_archived": True,
                "cross_user_leakage": 0,
            }

            # ------------------------------------------------------------------
            # (f) Storage Care preserves pending sync + protected records & 32-folder Cloud Blueprint
            # ------------------------------------------------------------------
            assert len(storage_provider.ZOPALISH_CLOUD_FOLDERS) == 32
            assert storage_provider.ZOPALISH_CLOUD_FOLDERS[0]["code"] == "01_DATABASE_SNAPSHOTS"
            assert storage_provider.ZOPALISH_CLOUD_FOLDERS[-1]["code"] == "32_RESOURCE_COVERAGE_REPORTS"
            assert len(storage_provider.KNOWLEDGE_INBOX_CATEGORIES) == 35
            assert storage_provider.is_gdrive_authorized() is False
            assert storage_provider.is_monetization_enabled() is False

            sc_status = client.get("/api/admin/storage-care/status", headers=h_admin)
            assert sc_status.status_code == 200, sc_status.text
            sc_data = sc_status.json()
            cat_map = {c["id"]: c["disposition"] for c in sc_data["categories"]}
            assert cat_map["PENDING_SYNC_DATA"] == "PRESERVE"
            assert cat_map["USER_OFFLINE_DOWNLOADS"] == "PRESERVE"
            assert cat_map["PERSISTENT_USER_DATA"] == "PRESERVE"

            # Verify browser storageCare.ts preserves zopa_pending_sync_* and zopa_offline_*
            sc_ts = (PROJECT_ROOT / "frontend_next" / "src" / "lib" / "storageCare.ts").read_text(encoding="utf-8")
            assert "'zopa_pending_sync_'" in sc_ts and "'zopa_offline_'" in sc_ts

            results["f_storage_care_and_cloud"] = {
                "passed": True,
                "cloud_folders": len(storage_provider.ZOPALISH_CLOUD_FOLDERS),
                "inbox_categories": len(storage_provider.KNOWLEDGE_INBOX_CATEGORIES),
                "gdrive_authorized": storage_provider.is_gdrive_authorized(),
                "monetization_enabled": storage_provider.is_monetization_enabled(),
                "pending_sync_disposition": cat_map["PENDING_SYNC_DATA"],
                "offline_downloads_disposition": cat_map["USER_OFFLINE_DOWNLOADS"],
            }

            # ------------------------------------------------------------------
            # (g) Admin RBAC 401/403 on /api/admin/knowledge/* & /api/admin/storage-care/*
            # ------------------------------------------------------------------
            protected_endpoints = [
                ("GET", "/api/admin/knowledge/inbox"),
                ("POST", "/api/admin/knowledge/sync-now"),
                ("GET", "/api/admin/knowledge/intelligence/summary"),
                ("GET", "/api/admin/knowledge/blueprints"),
                ("POST", "/api/admin/knowledge/generate-exam"),
                ("GET", "/api/admin/storage-care/status"),
                ("POST", "/api/admin/storage-care/dry-run"),
                ("POST", "/api/admin/storage-care/run"),
            ]
            rbac_checks = []
            for method, path in protected_endpoints:
                r_anon = client.request(method, path)
                assert r_anon.status_code == 401, f"{method} {path} anon -> {r_anon.status_code}"
                r_stud = client.request(method, path, headers=h_student)
                assert r_stud.status_code == 403, f"{method} {path} student -> {r_stud.status_code}"
                rbac_checks.append({"method": method, "path": path, "anon": 401, "student": 403})

            results["g_admin_rbac"] = {
                "passed": True,
                "endpoints_verified": len(rbac_checks),
                "checks": rbac_checks,
            }

        return {"ok": True, "summary": results}
    finally:
        knowledge_engine._DEFAULT_ENGINE = orig_engine
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    report = run_suite()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print("UNIFIED_MASTER_E2E_ALL_PASSED")
