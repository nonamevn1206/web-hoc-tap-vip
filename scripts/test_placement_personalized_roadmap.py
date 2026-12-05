"""Focused integration & per-user isolation tests for Placement & Personalized Roadmaps."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import placement_adaptive  # noqa: E402

BASE_URL = os.environ.get("ZOPALISH_TEST_BASE_URL", "http://127.0.0.1:8089")


def request_json(
    path: str,
    method: str = "GET",
    payload: dict | None = None,
    token: str | None = None,
) -> tuple[int, dict]:
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{BASE_URL}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(body)
        except Exception:
            return exc.code, {"raw": body}


def register_user(prefix: str) -> tuple[str, dict]:
    uid = uuid.uuid4().hex[:8]
    code, res = request_json(
        "/api/auth/register",
        method="POST",
        payload={
            "username": f"{prefix}_{uid}",
            "password": "StrongTestPassword!123",
            "display_name": f"{prefix}_{uid}",
        },
    )
    assert code == 200 and res.get("token"), f"register failed: {code} {res}"
    return str(res["token"]), res.get("user") or {}


def main() -> int:
    # 0. Question bank structural validation
    bank_stats = placement_adaptive.validate_question_bank()
    assert bank_stats["ok"] is True and bank_stats["adaptive_total"] >= 36
    assert bank_stats["preschool_total"] == 6

    # 1. Unassessed guest & newly registered users MUST start with cefr_level == "" (never 'B1')
    code_g, me_g = request_json("/api/auth/me")
    assert code_g == 200 and (me_g.get("user") or {}).get("cefr_level") == "", (
        f"Unassessed guest leaked CEFR: {me_g}"
    )

    tok_a, user_a0 = register_user("place_a")
    tok_b, user_b0 = register_user("place_b")
    tok_pre, user_pre0 = register_user("place_pre")
    assert user_a0.get("cefr_level") == "", f"New user A should be unassessed: {user_a0}"
    assert user_b0.get("cefr_level") == "", f"New user B should be unassessed: {user_b0}"
    assert user_pre0.get("cefr_level") == "", f"New preschool user should be unassessed: {user_pre0}"

    # 2. Adaptive placement (IELTS/adult -> starts at B1; school -> starts at A1; zero spoilers; capped at B2)
    code_s_school, s_school = request_json(
        "/api/placement/adaptive/start",
        method="POST",
        payload={"pathway": "personalized_adaptive", "age_group": "secondary", "goal": "school", "question_count": 10},
        token=tok_b,
    )
    assert code_s_school == 200 and s_school.get("starting_cefr") == "A1", f"school start wrong: {s_school}"

    code_s, start_res = request_json(
        "/api/placement/adaptive/start",
        method="POST",
        payload={"pathway": "adaptive_quick", "age_group": "adult", "goal": "ielts", "question_count": 10},
        token=tok_a,
    )
    assert code_s == 200 and start_res.get("starting_cefr") == "B1", f"IELTS start wrong: {start_res}"
    sid = start_res["session_id"]
    cur_q = start_res["question"]
    assert "answer_index" not in cur_q and "correct_index" not in cur_q and "explanation_vi" not in cur_q

    # Verify User B cannot answer or finish User A's session
    code_hijack, _ = request_json(
        "/api/placement/adaptive/answer",
        method="POST",
        payload={"session_id": sid, "question_id": cur_q["id"], "answer_index": 0},
        token=tok_b,
    )
    assert code_hijack == 404, f"Cross-user session hijack should 404, got {code_hijack}"

    # Answer all 10 questions correctly using internal bank lookup to test ceiling cap at B2
    seen_qids: list[str] = []
    by_id = {q["id"]: q for q in placement_adaptive.ADAPTIVE_QUESTION_BANK}
    for step_idx in range(10):
        qid = cur_q["id"]
        assert qid not in seen_qids, f"Duplicate adaptive question id: {qid}"
        seen_qids.append(qid)
        correct_idx = by_id[qid]["answer_index"]
        code_ans, ans_res = request_json(
            "/api/placement/adaptive/answer",
            method="POST",
            payload={"session_id": sid, "question_id": qid, "answer_index": correct_idx},
            token=tok_a,
        )
        assert code_ans == 200 and ans_res.get("ok") is True, f"answer step {step_idx} failed: {code_ans} {ans_res}"
        # Zero spoilers check
        assert "correct_index" not in ans_res and "is_correct" not in ans_res and "explanation_vi" not in ans_res
        if step_idx < 9:
            assert ans_res.get("completed") is False and ans_res.get("question") is not None
            cur_q = ans_res["question"]
            assert "answer_index" not in cur_q and "correct_index" not in cur_q
        else:
            assert ans_res.get("completed") is True and ans_res.get("ready_to_finish") is True

    code_fin, fin_res = request_json(
        "/api/placement/adaptive/finish",
        method="POST",
        payload={"session_id": sid},
        token=tok_a,
    )
    assert code_fin == 200 and fin_res.get("ok") is True, f"adaptive finish failed: {code_fin} {fin_res}"
    # Short adaptive quiz MUST cap overall CEFR at B2 (never C1/C2!)
    assert fin_res.get("display_cefr") == "B2" and fin_res.get("overall_cefr") == "B2", f"B2 cap violated: {fin_res}"
    assert fin_res.get("certified_cefr") is False
    assert fin_res["skills"]["writing"]["status"] == "unassessed"
    assert fin_res["skills"]["speaking"]["status"] == "unassessed"
    for core_sk in ("vocabulary", "grammar", "reading", "listening"):
        assert fin_res["skills"][core_sk]["status"] == "assessed"
    assert fin_res.get("confidence") in ("low", "medium", "high")
    assert fin_res.get("limitations_vi") and len(fin_res.get("strengths", [])) >= 1

    # 3. Preschool Readiness flow (NO adult CEFR assigned!)
    code_pre_start, pre_start = request_json(
        "/api/placement/adaptive/start",
        method="POST",
        payload={"pathway": "personalized", "age_group": "preschool", "goal": "general"},
        token=tok_pre,
    )
    assert code_pre_start == 200 and pre_start.get("mode") == "preschool_readiness"
    assert pre_start.get("certified_cefr") is False and len(pre_start.get("items", [])) == 6
    assert all(it.get("speech_rate") == 0.65 and it.get("emoji") for it in pre_start["items"])

    pre_ans = {it["id"]: 0 for it in pre_start["items"]}
    code_pre_sub, pre_sub = request_json(
        "/api/placement/preschool/submit",
        method="POST",
        payload={"answers": pre_ans},
        token=tok_pre,
    )
    assert code_pre_sub == 200 and pre_sub.get("ok") is True
    assert pre_sub.get("certified_cefr") is False and pre_sub.get("cefr_level") == ""
    assert pre_sub.get("readiness_badge")
    _, me_pre = request_json("/api/auth/me", token=tok_pre)
    assert (me_pre.get("user") or {}).get("cefr_level") == "", (
        f"Preschool readiness must NOT assign adult CEFR: {me_pre}"
    )

    # 4. Draft Autosave / Resume + Full 4-Skill/6-Skill Placement + Draft Cleanup
    draft_payload = {
        "listening_answers": {"pl_l1": 1, "pl_l2": 2},
        "reading_answers": {"pl_r1": 1},
        "writing_task1": "Draft note",
        "active_tab": "reading",
    }
    code_dp, dp_res = request_json("/api/placement/draft", method="POST", payload=draft_payload, token=tok_a)
    assert code_dp == 200 and dp_res.get("ok") is True
    code_dg, dg_res = request_json("/api/placement/draft", token=tok_a)
    assert code_dg == 200 and (dg_res.get("draft") or {}).get("active_tab") == "reading"
    # User B must NOT see User A's draft
    _, dg_b = request_json("/api/placement/draft", token=tok_b)
    assert dg_b.get("draft") is None, f"Draft leaked to User B: {dg_b}"

    # Legacy Quick Placement backwards compatibility check
    code, qs_res = request_json("/api/placement/questions?count=10", token=tok_a)
    assert code == 200 and len(qs_res.get("questions", [])) == 10, f"quick qs failed: {code} {qs_res}"
    quick_answers = {q["id"]: 1 for q in qs_res["questions"]}
    code, sub_res = request_json("/api/placement/submit", method="POST", payload={"answers": quick_answers}, token=tok_a)
    assert code == 200 and sub_res.get("ok") is True, f"quick submit failed: {code} {sub_res}"
    assert sub_res.get("cefr_level") in {"PRE-A1", "A1", "A2", "B1", "B2", "C1", "C2"}
    assert len(sub_res.get("personalized_roadmap", {}).get("days", [])) == 30

    # Full 4-Skill/6-Skill Placement
    code, f4_paper = request_json("/api/placement/full-4skills", token=tok_a)
    assert code == 200 and len(f4_paper.get("listening_parts", [])) == 4
    assert len(f4_paper.get("reading_passages", [])) == 3
    l_ans = {q["id"]: 0 for part in f4_paper["listening_parts"] for q in part["questions"]}
    r_ans = {q["id"]: 0 for rp in f4_paper["reading_passages"] for q in rp["questions"]}
    code, f4_sub = request_json(
        "/api/placement/full-4skills/submit",
        method="POST",
        payload={
            "listening_answers": l_ans,
            "reading_answers": r_ans,
            "writing_task1": "Dear library manager, please extend quiet reading hours until 9 p.m. for students preparing exams. Thank you.",
            "writing_task2": "Although AI translators are fast, deep fluency allows authentic cross-cultural thinking, nuanced persuasion, and lasting career growth.",
            "speaking_responses": {
                "pl_s1": "Hello, I enjoy reading and practicing listening every morning.",
                "pl_s2": "Learning spoken English improved my confidence at university.",
                "pl_s3": "Human teachers inspire curiosity that software cannot replicate.",
            },
            "elapsed_sec": 95,
        },
        token=tok_a,
    )
    assert code == 200 and f4_sub.get("ok") is True, f"full4 submit failed: {code} {f4_sub}"
    assert f4_sub.get("overall_cefr") in {"A1", "A2", "B1", "B2", "C1", "C2"}
    assert f4_sub.get("weakest_skill") in {"listening", "reading", "writing", "speaking"}
    assert "vocabulary" in f4_sub["skills"] and "grammar" in f4_sub["skills"]
    assert f4_sub.get("limitations_vi")
    # Draft cleared after full submission
    _, dg_after = request_json("/api/placement/draft", token=tok_a)
    assert dg_after.get("draft") is None

    # 5. Per-User Latest & Chronological History Isolation
    code_a, lat_a = request_json("/api/placement/latest", token=tok_a)
    code_b, lat_b = request_json("/api/placement/latest", token=tok_b)
    assert code_a == 200 and lat_a.get("placement") is not None and lat_a["placement"]["mode"] == "full_4skills"
    assert code_b == 200 and lat_b.get("placement") is None, f"User B leaked User A placement: {lat_b}"

    code_ha, hist_a = request_json("/api/placement/history", token=tok_a)
    code_hb, hist_b = request_json("/api/placement/history", token=tok_b)
    assert code_ha == 200 and hist_a.get("count", 0) >= 3, f"Expected >=3 history items for A: {hist_a}"
    assert code_hb == 200 and hist_b.get("count") == 0, f"User B leaked User A history: {hist_b}"

    # 6. Selectable plan_days (40/90/180) + Real Learning Signals + Toggle > Day 30
    # Seed 1 SRS card for User A to verify real learning_signals pickup
    request_json("/api/srs/add", method="POST", payload={"word": "ubiquitous"}, token=tok_a)

    code, cust_a90 = request_json(
        "/api/roadmap/personalized",
        method="POST",
        payload={
            "cefr_level": "B2",
            "target_exam": "TOEIC",
            "daily_minutes": 45,
            "weakest_skill": "reading",
            "age_group": "adult",
            "plan_days": 90,
        },
        token=tok_a,
    )
    assert code == 200 and cust_a90.get("ok") is True
    assert len(cust_a90.get("roadmap", [])) == 90
    assert cust_a90["personalized_config"]["plan_days"] == 90
    assert cust_a90["personalized_config"]["target_exam"] == "TOEIC"
    assert cust_a90["personalized_config"]["daily_minutes"] == 45
    assert cust_a90["personalized_config"]["weakest_skill"] == "reading"
    assert cust_a90["roadmap"][0]["estimated_minutes"] == 45
    sig = cust_a90["personalized_config"].get("learning_signals") or {}
    assert sig.get("srs_total_cards", 0) >= 1, f"Expected real SRS signal in roadmap config: {sig}"

    # Verify User B gets untouched default 30-day plan with is_assessed=False
    code_b, plan_b = request_json("/api/roadmap/personalized", token=tok_b)
    assert code_b == 200 and len(plan_b.get("roadmap", [])) == 30
    assert plan_b["personalized_config"]["daily_minutes"] == 30
    assert plan_b["personalized_config"]["is_assessed"] is False
    assert plan_b["personalized_config"]["cefr_level"] == ""

    # Toggle Day 1 & Day 45 (> 30!) for User A only
    code_t1, tog_a1 = request_json("/api/roadmap/1/toggle", method="POST", payload={}, token=tok_a)
    code_t45, tog_a45 = request_json("/api/roadmap/45/toggle", method="POST", payload={}, token=tok_a)
    assert code_t1 == 200 and tog_a1["day"]["completed"] == 1
    assert code_t45 == 200 and tog_a45["day"]["completed"] == 1
    _, rm_a = request_json("/api/roadmap/personalized", token=tok_a)
    _, rm_b = request_json("/api/roadmap/personalized", token=tok_b)
    assert rm_a["completed"] == 2 and rm_b["completed"] == 0

    print("PLACEMENT_AND_PERSONALIZED_ROADMAP_OK (all adaptive, preschool, 6-skill, history, draft, multi-horizon & isolation checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
