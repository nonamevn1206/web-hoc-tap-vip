"""V17 Stage 2 Automated Verification: Complete CEFR Pre-A1..C2 Matrix, Adaptive Path & Zopa AI V3 Tools."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.server import app  # noqa: E402


def main() -> int:
    with TestClient(app) as client:
        r_mat = client.get("/api/v17/cefr/matrix")
        assert r_mat.status_code == 200, r_mat.text
        mat = r_mat.json()
        bands = mat.get("bands") or []
        assert [b["cefr"] for b in bands] == ["PRE-A1", "A1", "A2", "B1", "B2", "C1", "C2"]
        for b in bands:
            assert b["vocab"] > 0 or b["grammar"] > 0 or b["reading"] > 0, f"Empty band {b}"
            assert b["speaking"] > 0 and b["writing"] >= 0 and b["assessments"] >= 0

        r_path = client.get("/api/v17/cefr/adaptive-path")
        assert r_path.status_code == 200 and len(r_path.json().get("recommended_steps") or []) == 5

        # Verify AI Tutor V3 invokes real tools (vocab lookup + exam bank lookup + citations)
        r_ai = client.post(
            "/api/ai/tutor",
            json={
                "question": "Explain vocabulary sustainable and IELTS writing passive voice",
                "cefr": "B2",
                "screen_context": {"view": "writing"},
            },
        )
        assert r_ai.status_code == 200, r_ai.text
        d_ai = r_ai.json()
        tools = d_ai.get("tools_used") or []
        assert "hybrid_rag_fts5" in tools
        assert "tool_lookup_vocab" in tools or "tool_find_exam_set" in tools, f"Expected real V3 tools in {tools}"
        assert len(d_ai.get("citations") or []) >= 1

        print(
            json.dumps(
                {
                    "ok": True,
                    "cefr_bands": len(bands),
                    "certifications": mat.get("certifications"),
                    "tools_used": tools,
                },
                ensure_ascii=False,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
