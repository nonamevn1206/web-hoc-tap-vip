"""Zopalish V26.3 — Free-Tier Quota Monitor (70% / 85% / 95% Guardrails)."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any


QUOTA_THRESHOLDS_PCT = (70, 85, 95)

SERVICE_QUOTAS: list[dict[str, Any]] = [
    {"service": "Cloudflare Workers + Static Assets", "free_allowance": "100,000 req/day Workers; unlimited static asset reads", "hard_billing_risk": False},
    {"service": "Cloudflare R2", "free_allowance": "10 GB-month + 1M Class A + 10M Class B (billable overage unless disabled)", "hard_billing_risk": True, "enabled_in_prod": False},
    {"service": "Render Free Web Service", "free_allowance": "750 instance hours/month, 512 MB RAM, 0.1 vCPU, sleeps after 15m idle", "hard_billing_risk": False},
    {"service": "Turso Free SQLite Edge", "free_allowance": "9 GB storage, 500M rows read/month, 10M rows written/month", "hard_billing_risk": False},
    {"service": "Google Drive Personal Backup", "free_allowance": "15 GB account storage (backup only; never hot CDN/DB)", "hard_billing_risk": False},
    {"service": "GitHub Actions", "free_allowance": "2,000 CI minutes/month (public repo standard unlimited Linux runners)", "hard_billing_risk": False},
    {"service": "AI Free Providers (Groq / Gemini / NVIDIA / Vercel :free)", "free_allowance": "RPM/RPD capped; zero paid overage enforced", "hard_billing_risk": False},
]


def evaluate_quota_status(usage_ratios: dict[str, float] | None = None) -> dict[str, Any]:
    ratios = usage_ratios or {
        "cloudflare_workers_daily_pct": 4.2,
        "render_monthly_hours_pct": 38.0,
        "turso_rows_read_pct": 14.5,
        "gdrive_backup_pct": 22.0,
        "github_actions_pct": 9.0,
        "ai_daily_free_pct": 6.0,
    }
    alerts: list[dict[str, Any]] = []
    pause_background_jobs = False
    for svc, pct in ratios.items():
        val = float(pct)
        if val >= 95.0:
            alerts.append({"service": svc, "pct": val, "level": "CRITICAL_95", "action": "halt_nonessential_jobs_and_enable_fallback"})
            pause_background_jobs = True
        elif val >= 85.0:
            alerts.append({"service": svc, "pct": val, "level": "HIGH_85", "action": "pause_crawl_and_prefetch_jobs"})
            pause_background_jobs = True
        elif val >= 70.0:
            alerts.append({"service": svc, "pct": val, "level": "WARN_70", "action": "throttle_batch_intervals"})
    return {
        "ok": True,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "thresholds_pct": list(QUOTA_THRESHOLDS_PCT),
        "r2_enabled": os.environ.get("ZOPALISH_R2_ENABLED", "false").lower() == "true",
        "pause_background_jobs": pause_background_jobs,
        "usage_ratios_pct": ratios,
        "alerts": alerts,
        "services": SERVICE_QUOTAS,
    }
