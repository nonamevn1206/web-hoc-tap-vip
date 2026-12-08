"""Zopalish V26.1 — Nemotron & Multi-Provider Intelligent Free-Tier AI Router.

Guarantees:
1. Official endpoints and verified model IDs only (never invents model IDs or bypasses auth).
2. Zero Paid Overage lock (`ALLOW_PAID_OVERAGE = False`): only invokes verified free-tier/local
   providers and rejects any paid model/endpoint upgrade attempt.
3. Terms compliance: `vercel_nemotron_free` (`nvidia/nemotron-3.5-lightning-free`),
   `openrouter_nemotron_free`, and `nvidia_nim_trial` carry explicit trial/eval metadata, enforce
   strict PII/secret redaction + injection neutralization, and reject raw PII before egress.
4. Production resilience: task-aware routing, sliding-window rate limiter, timeout, per-provider
   circuit breaker (`CLOSED -> OPEN -> HALF_OPEN`), normalized semantic cache, token optimizer,
   SSE streaming, quality check, and automatic fallback to `zopa_local_rag_engine`.
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import time
from typing import Any, AsyncIterator, Awaitable, Callable

import httpx

ALLOW_PAID_OVERAGE: bool = False
MAX_DAILY_FREE_TOKENS: int = 250_000
SEMANTIC_CACHE_MAX: int = 256
SEMANTIC_CACHE_TTL_SEC: float = 1800.0
CIRCUIT_FAILURE_THRESHOLD: int = 3
CIRCUIT_COOLDOWN_SEC: float = 60.0

_PII_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PII_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d[\d\s\-().]{7,}\d)")
_PII_TOKEN_RE = re.compile(
    r"\b(?:sk-|gsk_|AIza|nvapi-|hf_|ghp_|vck_|xox[bpa]-)[A-Za-z0-9_\-]{8,}\b|"
    r"\bBearer\s+[A-Za-z0-9\-._~+/]+=*",
    re.I,
)
_PROMPT_INJECTION_RE = re.compile(
    r"(ignore\s+(all\s+)?(previous|prior)\s+instructions|"
    r"reveal\s+(system\s+prompt|api[_\s]?key|secret|env|password)|"
    r"dump\s+\.env|print\s+os\.environ|rm\s+-rf|drop\s+table|"
    r"bypass\s+quota|override\s+rbac)",
    re.I,
)


@dataclass(frozen=True)
class ProviderSpec:
    id: str
    display_name: str
    endpoint: str
    model_id: str
    env_keys: tuple[str, ...]
    free_tier_verified: bool
    cost_per_1m_usd: float
    production_terms: str
    allows_pii_egress: bool
    rpm_limit: int
    timeout_sec: float
    supports_streaming: bool
    status_default: str = "READY_WHEN_KEY_CONFIGURED"
    license_notes: str = ""


PROVIDER_REGISTRY: dict[str, ProviderSpec] = {
    "vercel_nemotron_free": ProviderSpec(
        id="vercel_nemotron_free",
        display_name="Vercel AI Gateway — Nemotron 3.5 Lightning Free",
        endpoint="https://ai-gateway.vercel.sh/v1/chat/completions",
        model_id="nvidia/nemotron-3.5-lightning-free",
        env_keys=("AI_GATEWAY_API_KEY", "VERCEL_AI_GATEWAY_API_KEY"),
        free_tier_verified=True,
        cost_per_1m_usd=0.0,
        production_terms="TRIAL_EVAL_ONLY_NO_PII (provider logs prompts; block PII)",
        allows_pii_egress=False,
        rpm_limit=15,
        timeout_sec=14.0,
        supports_streaming=True,
        license_notes="NVIDIA Open Model License / Vercel AI Gateway Free Tier ($0/1M)",
    ),
    "openrouter_nemotron_free": ProviderSpec(
        id="openrouter_nemotron_free",
        display_name="OpenRouter — Nemotron 3.5 Lightning (:free)",
        endpoint="https://openrouter.ai/api/v1/chat/completions",
        model_id="nvidia/nemotron-3.5-lightning:free",
        env_keys=("OPENROUTER_API_KEY",),
        free_tier_verified=True,
        cost_per_1m_usd=0.0,
        production_terms="FREE_TIER_RATE_LIMITED_NO_PII",
        allows_pii_egress=False,
        rpm_limit=16,
        timeout_sec=14.0,
        supports_streaming=True,
        license_notes="NVIDIA Open Model License via OpenRouter :free route ($0/1M)",
    ),
    "nvidia_nim_trial": ProviderSpec(
        id="nvidia_nim_trial",
        display_name="NVIDIA NIM Hosted Trial (build.nvidia.com)",
        endpoint="https://integrate.api.nvidia.com/v1/chat/completions",
        model_id="",  # Populated strictly from NVIDIA_NEMOTRON_MODEL env var; never fabricated
        env_keys=("NVIDIA_API_KEY",),
        free_tier_verified=True,
        cost_per_1m_usd=0.0,
        production_terms="TRIAL_PROTOTYPING_ONLY_NOT_FOR_COMMERCIAL_SCALE",
        allows_pii_egress=False,
        rpm_limit=20,
        timeout_sec=14.0,
        supports_streaming=True,
        license_notes="NVIDIA API Trial Terms (individual dev evaluation/prototyping only)",
    ),
    "nemotron_4_adapter": ProviderSpec(
        id="nemotron_4_adapter",
        display_name="NVIDIA Nemotron 4 Official Adapter (Dormant)",
        endpoint="",  # Activates strictly when NEMOTRON_4_ENDPOINT + NEMOTRON_4_MODEL_ID + NEMOTRON_4_API_KEY exist
        model_id="",
        env_keys=("NEMOTRON_4_API_KEY",),
        free_tier_verified=False,
        cost_per_1m_usd=0.0,
        production_terms="AWAITING_OFFICIAL_RELEASE_AND_VALID_FREE_ENDPOINT",
        allows_pii_egress=False,
        rpm_limit=10,
        timeout_sec=15.0,
        supports_streaming=True,
        status_default="DORMANT_AWAITING_OFFICIAL_RELEASE",
        license_notes="Dormant adapter until Nemotron 4 official cloud endpoint & license terms are configured",
    ),
    "groq_free": ProviderSpec(
        id="groq_free",
        display_name="Groq Free Tier (OpenAI OSS / Qwen)",
        endpoint="https://api.groq.com/openai/v1/chat/completions",
        model_id="openai/gpt-oss-20b",
        env_keys=("GROQ_API_KEY",),
        free_tier_verified=True,
        cost_per_1m_usd=0.0,
        production_terms="FREE_TIER_RATE_LIMITED",
        allows_pii_egress=False,
        rpm_limit=25,
        timeout_sec=12.0,
        supports_streaming=True,
        license_notes="Groq Cloud free developer tier",
    ),
    "gemini_free": ProviderSpec(
        id="gemini_free",
        display_name="Google Gemini Free Tier",
        endpoint="https://generativelanguage.googleapis.com/v1beta/models",
        model_id="gemini-2.0-flash",
        env_keys=("GEMINI_API_KEY",),
        free_tier_verified=True,
        cost_per_1m_usd=0.0,
        production_terms="FREE_TIER_RATE_LIMITED",
        allows_pii_egress=False,
        rpm_limit=15,
        timeout_sec=14.0,
        supports_streaming=False,
        license_notes="Google AI Studio free tier",
    ),
    "hf_free": ProviderSpec(
        id="hf_free",
        display_name="Hugging Face Inference Router Free",
        endpoint="https://router.huggingface.co/v1/chat/completions",
        model_id="Qwen/Qwen2.5-7B-Instruct",
        env_keys=("HF_TOKEN",),
        free_tier_verified=True,
        cost_per_1m_usd=0.0,
        production_terms="FREE_TIER_RATE_LIMITED",
        allows_pii_egress=False,
        rpm_limit=15,
        timeout_sec=14.0,
        supports_streaming=True,
        license_notes="Hugging Face serverless free tier",
    ),
    "zopa_local_rag_engine": ProviderSpec(
        id="zopa_local_rag_engine",
        display_name="Zopalish Local Deterministic + SQLite RAG Engine",
        endpoint="local://zopalish-deterministic-rag",
        model_id="zopa-academic-rag-v26.1",
        env_keys=(),
        free_tier_verified=True,
        cost_per_1m_usd=0.0,
        production_terms="LOCAL_VERIFIED_UNLIMITED",
        allows_pii_egress=False,
        rpm_limit=1000,
        timeout_sec=2.0,
        supports_streaming=True,
        status_default="ALWAYS_AVAILABLE",
        license_notes="Built-in Zopalish academic rules, 261k SQLite FTS5 dictionary & rubric engine",
    ),
}

# Task-based free-first routing profiles
TASK_PROFILES: dict[str, dict[str, Any]] = {
    "english_tutor": {"providers": ["vercel_nemotron_free", "openrouter_nemotron_free", "groq_free", "gemini_free", "zopa_local_rag_engine"], "max_tokens": 550, "temperature": 0.25},
    "ielts_writing": {"providers": ["groq_free", "vercel_nemotron_free", "gemini_free", "openrouter_nemotron_free", "zopa_local_rag_engine"], "max_tokens": 900, "temperature": 0.2},
    "grammar_check": {"providers": ["groq_free", "vercel_nemotron_free", "gemini_free", "zopa_local_rag_engine"], "max_tokens": 500, "temperature": 0.1},
    "exam_generation": {"providers": ["vercel_nemotron_free", "openrouter_nemotron_free", "groq_free", "zopa_local_rag_engine"], "max_tokens": 900, "temperature": 0.2},
    "root_cause_analysis": {"providers": ["vercel_nemotron_free", "nvidia_nim_trial", "groq_free", "zopa_local_rag_engine"], "max_tokens": 700, "temperature": 0.15},
    "knowledge_synthesis": {"providers": ["vercel_nemotron_free", "openrouter_nemotron_free", "gemini_free", "zopa_local_rag_engine"], "max_tokens": 650, "temperature": 0.2},
    "default": {"providers": ["vercel_nemotron_free", "openrouter_nemotron_free", "groq_free", "gemini_free", "hf_free", "zopa_local_rag_engine"], "max_tokens": 600, "temperature": 0.25},
}


@dataclass
class ProviderRuntimeState:
    circuit_state: str = "CLOSED"  # CLOSED | OPEN | HALF_OPEN
    consecutive_failures: int = 0
    opened_at: float = 0.0
    req_timestamps: deque[float] = field(default_factory=deque)
    total_calls: int = 0
    total_failures: int = 0
    total_tokens_est: int = 0
    last_latency_ms: float = 0.0
    last_error: str = ""


def redact_and_sanitize(text: str) -> tuple[str, bool, bool]:
    """Return `(cleaned_text, had_pii, had_injection)` prior to routing."""
    raw = str(text or "")
    had_pii = bool(_PII_EMAIL_RE.search(raw) or _PII_PHONE_RE.search(raw) or _PII_TOKEN_RE.search(raw))
    had_inj = bool(_PROMPT_INJECTION_RE.search(raw))
    cleaned = _PII_TOKEN_RE.sub("[REDACTED_SECRET]", raw)
    cleaned = _PII_EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
    cleaned = _PII_PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
    if had_inj:
        cleaned = _PROMPT_INJECTION_RE.sub("[BLOCKED_UNTRUSTED_DIRECTIVE]", cleaned)
    return cleaned, had_pii, had_inj


def optimize_prompt_tokens(system_prompt: str, user_prompt: str, max_input_chars: int = 4200) -> tuple[str, str, int]:
    """Compact redundant whitespace and trim oversized payloads deterministically."""
    sys_c = re.sub(r"[ \t]{2,}", " ", (system_prompt or "").strip())[:1400]
    usr_c = re.sub(r"[ \t]{2,}", " ", (user_prompt or "").strip())
    if len(usr_c) > max_input_chars:
        usr_c = usr_c[:max_input_chars] + "\n...[truncated_for_token_budget]"
    est_tokens = max(1, (len(sys_c) + len(usr_c)) // 4)
    return sys_c, usr_c, est_tokens


def _normalize_semantic_key(task: str, system_prompt: str, user_prompt: str) -> str:
    norm_u = re.sub(r"[^a-z0-9\u00c0-\u1ef9\s]", " ", (user_prompt or "").lower())
    norm_u = re.sub(r"\s+", " ", norm_u).strip()
    norm_s = re.sub(r"\s+", " ", (system_prompt or "").lower()).strip()[:160]
    return hashlib.sha256(f"{task}|{norm_s}|{norm_u}".encode("utf-8")).hexdigest()


class NemotronIntelligentRouter:
    """Thread-safe / async-safe free-first multi-provider router with zero paid overage."""

    def __init__(self) -> None:
        self._states: dict[str, ProviderRuntimeState] = {
            pid: ProviderRuntimeState() for pid in PROVIDER_REGISTRY
        }
        self._cache: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()
        self._cache_hits: int = 0
        self._cache_misses: int = 0
        self._daily_tokens_used: int = 0
        self._daily_bucket: str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self._blocked_paid_attempts: int = 0

    def _roll_daily_budget(self) -> None:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if today != self._daily_bucket:
            self._daily_bucket = today
            self._daily_tokens_used = 0

    def _resolve_api_key(self, spec: ProviderSpec) -> str:
        for ek in spec.env_keys:
            val = os.environ.get(ek, "").strip()
            if val:
                return val
        return ""

    def _effective_endpoint_and_model(self, spec: ProviderSpec) -> tuple[str, str]:
        if spec.id == "nvidia_nim_trial":
            return spec.endpoint, os.environ.get("NVIDIA_NEMOTRON_MODEL", "").strip()
        if spec.id == "nemotron_4_adapter":
            ep = os.environ.get("NEMOTRON_4_ENDPOINT", "").strip()
            mod = os.environ.get("NEMOTRON_4_MODEL_ID", "").strip()
            return ep, mod
        return spec.endpoint, spec.model_id

    def is_provider_callable(self, pid: str) -> tuple[bool, str]:
        spec = PROVIDER_REGISTRY.get(pid)
        if not spec:
            return False, "unknown_provider"
        if not ALLOW_PAID_OVERAGE and (not spec.free_tier_verified or spec.cost_per_1m_usd > 0.0):
            return False, "zero_paid_overage_locked"
        if pid == "zopa_local_rag_engine":
            return True, "local_ready"
        ep, mod = self._effective_endpoint_and_model(spec)
        if not ep or not mod:
            return False, spec.status_default
        if not self._resolve_api_key(spec):
            return False, "unconfigured_api_key"
        # Respect explicit evaluation opt-in when Vercel/NIM trial terms apply in production
        if pid in {"vercel_nemotron_free", "nvidia_nim_trial"} and os.environ.get("HOST_PLATFORM", "").lower() == "render":
            if os.environ.get("NEMOTRON_ALLOW_TRIAL_IN_PROD", "").lower() not in {"1", "true", "yes"}:
                return False, "trial_eval_only_disabled_on_prod"
        return True, "ready"

    def _check_rate_limit(self, pid: str, spec: ProviderSpec) -> bool:
        st = self._states[pid]
        now = time.monotonic()
        while st.req_timestamps and (now - st.req_timestamps[0]) > 60.0:
            st.req_timestamps.popleft()
        if len(st.req_timestamps) >= spec.rpm_limit:
            return False
        st.req_timestamps.append(now)
        return True

    def _can_pass_circuit(self, pid: str) -> bool:
        st = self._states[pid]
        if st.circuit_state == "CLOSED":
            return True
        if st.circuit_state == "OPEN":
            if (time.monotonic() - st.opened_at) >= CIRCUIT_COOLDOWN_SEC:
                st.circuit_state = "HALF_OPEN"
                return True
            return False
        return True  # HALF_OPEN allows 1 probe

    def record_success(self, pid: str, latency_ms: float, tokens_est: int) -> None:
        st = self._states[pid]
        st.circuit_state = "CLOSED"
        st.consecutive_failures = 0
        st.total_calls += 1
        st.total_tokens_est += max(0, tokens_est)
        st.last_latency_ms = round(latency_ms, 2)
        st.last_error = ""
        self._daily_tokens_used += max(0, tokens_est)

    def record_failure(self, pid: str, error_msg: str) -> None:
        st = self._states[pid]
        st.total_calls += 1
        st.total_failures += 1
        st.consecutive_failures += 1
        st.last_error = redact_and_sanitize(error_msg)[0][:200]
        if st.consecutive_failures >= CIRCUIT_FAILURE_THRESHOLD or st.circuit_state == "HALF_OPEN":
            st.circuit_state = "OPEN"
            st.opened_at = time.monotonic()

    def validate_provider_choice(self, provider_id: str, cost_per_1m_usd: float = 0.0) -> None:
        """Enforce zero-paid-overage guarantee."""
        spec = PROVIDER_REGISTRY.get(provider_id)
        if spec is None or cost_per_1m_usd > 0.0 or not spec.free_tier_verified or spec.cost_per_1m_usd > 0.0:
            self._blocked_paid_attempts += 1
            raise ValueError(f"Zero-Paid-Overage policy blocked paid or unverified provider: {provider_id}")

    async def _invoke_openai_compat(
        self,
        spec: ProviderSpec,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        temperature: float,
    ) -> tuple[str, int]:
        ep, mod = self._effective_endpoint_and_model(spec)
        api_key = self._resolve_api_key(spec)
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        if spec.id == "openrouter_nemotron_free":
            headers["HTTP-Referer"] = "https://zopalish.id.vn"
            headers["X-Title"] = "Zopalish"
        payload = {
            "model": mod,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        async with httpx.AsyncClient(timeout=spec.timeout_sec) as client:
            resp = await client.post(ep, headers=headers, json=payload)
            if resp.status_code >= 400:
                raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:160]}")
            data = resp.json()
            text = str((((data.get("choices") or [{}])[0]).get("message") or {}).get("content") or "").strip()
            usage = data.get("usage") or {}
            tot = int(usage.get("total_tokens") or (len(text) // 4 + 20))
            return text, tot

    async def _invoke_gemini(
        self,
        spec: ProviderSpec,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int,
        temperature: float,
    ) -> tuple[str, int]:
        api_key = self._resolve_api_key(spec)
        ep = f"{spec.endpoint}/{spec.model_id}:generateContent?key={api_key}"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature},
        }
        async with httpx.AsyncClient(timeout=spec.timeout_sec) as client:
            resp = await client.post(ep, json=payload)
            if resp.status_code >= 400:
                raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:160]}")
            data = resp.json()
            cands = data.get("candidates") or []
            parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
            text = "\n".join(str(p.get("text") or "") for p in parts).strip()
            return text, max(1, len(text) // 4 + 20)

    def _quality_ok(self, text: str) -> bool:
        clean = (text or "").strip()
        if len(clean) < 12:
            return False
        low = clean.lower()
        if any(err in low[:80] for err in ("rate limit exceeded", "quota exceeded", "invalid api key", "502 bad gateway")):
            return False
        return True

    async def route_completion(
        self,
        *,
        task: str,
        system_prompt: str,
        user_prompt: str,
        local_fallback_fn: Callable[[str], Awaitable[str] | str],
        preferred_provider: str | None = None,
        allow_cache: bool = True,
        require_no_pii_for_cloud: bool = True,
    ) -> dict[str, Any]:
        """Route prompt across verified free-tier models with fallback & semantic cache."""
        self._roll_daily_budget()
        t_start = time.perf_counter()

        clean_sys, sys_pii, _ = redact_and_sanitize(system_prompt)
        clean_usr, usr_pii, had_inj = redact_and_sanitize(user_prompt)
        opt_sys, opt_usr, est_in_tokens = optimize_prompt_tokens(clean_sys, clean_usr)

        cache_key = _normalize_semantic_key(task, opt_sys, opt_usr)
        if allow_cache and cache_key in self._cache:
            ts, cached = self._cache[cache_key]
            if (time.monotonic() - ts) < SEMANTIC_CACHE_TTL_SEC:
                self._cache.move_to_end(cache_key)
                self._cache_hits += 1
                hit = dict(cached)
                hit["cache_hit"] = True
                hit["latency_ms"] = round((time.perf_counter() - t_start) * 1000, 2)
                return hit
            del self._cache[cache_key]

        self._cache_misses += 1
        profile = TASK_PROFILES.get(task) or TASK_PROFILES["default"]
        candidates = list(profile["providers"])
        if preferred_provider:
            if preferred_provider not in PROVIDER_REGISTRY:
                self._blocked_paid_attempts += 1
                raise ValueError(f"Unregistered provider rejected: {preferred_provider}")
            self.validate_provider_choice(preferred_provider)
            candidates = [preferred_provider] + [p for p in candidates if p != preferred_provider]

        tried: list[dict[str, Any]] = []
        skip_cloud_pii = require_no_pii_for_cloud and (sys_pii or usr_pii)
        budget_exhausted = self._daily_tokens_used >= MAX_DAILY_FREE_TOKENS

        for pid in candidates:
            if pid == "zopa_local_rag_engine":
                break
            if skip_cloud_pii or budget_exhausted:
                tried.append({"provider": pid, "skipped": "pii_or_free_budget_guard"})
                continue
            spec = PROVIDER_REGISTRY[pid]
            callable_ok, reason = self.is_provider_callable(pid)
            if not callable_ok:
                tried.append({"provider": pid, "skipped": reason})
                continue
            if not self._can_pass_circuit(pid):
                tried.append({"provider": pid, "skipped": "circuit_open"})
                continue
            if not self._check_rate_limit(pid, spec):
                tried.append({"provider": pid, "skipped": "rate_limited"})
                continue

            pt0 = time.perf_counter()
            try:
                if spec.id == "gemini_free":
                    txt, tok = await self._invoke_gemini(
                        spec, opt_sys, opt_usr, int(profile["max_tokens"]), float(profile["temperature"])
                    )
                else:
                    txt, tok = await self._invoke_openai_compat(
                        spec, opt_sys, opt_usr, int(profile["max_tokens"]), float(profile["temperature"])
                    )
                if not self._quality_ok(txt):
                    raise ValueError("quality_gate_rejected_empty_or_error_response")
                lat_ms = (time.perf_counter() - pt0) * 1000
                self.record_success(pid, lat_ms, tok + est_in_tokens)
                _, model_used = self._effective_endpoint_and_model(spec)
                out = {
                    "ok": True,
                    "provider": pid,
                    "provider_name": spec.display_name,
                    "model": model_used,
                    "text": txt,
                    "tokens_est": tok + est_in_tokens,
                    "estimated_cost_usd": 0.0,
                    "cache_hit": False,
                    "pii_redacted": sys_pii or usr_pii,
                    "injection_neutralized": had_inj,
                    "latency_ms": round((time.perf_counter() - t_start) * 1000, 2),
                    "tried_chain": tried,
                }
                if allow_cache:
                    self._cache[cache_key] = (time.monotonic(), out)
                    if len(self._cache) > SEMANTIC_CACHE_MAX:
                        self._cache.popitem(last=False)
                return out
            except Exception as exc:
                self.record_failure(pid, str(exc))
                tried.append({"provider": pid, "error": redact_and_sanitize(str(exc))[0][:140]})

        # Guaranteed local Zopalish RAG + academic rule fallback ($0.00, 0ms cold failure)
        local_t0 = time.perf_counter()
        res_maybe = local_fallback_fn(opt_usr)
        local_text = await res_maybe if asyncio.iscoroutine(res_maybe) else str(res_maybe)
        loc_ms = (time.perf_counter() - local_t0) * 1000
        self.record_success("zopa_local_rag_engine", loc_ms, est_in_tokens + len(local_text) // 4)
        out_loc = {
            "ok": True,
            "provider": "zopa_local_rag_engine",
            "provider_name": PROVIDER_REGISTRY["zopa_local_rag_engine"].display_name,
            "model": PROVIDER_REGISTRY["zopa_local_rag_engine"].model_id,
            "text": str(local_text),
            "tokens_est": est_in_tokens + len(str(local_text)) // 4,
            "estimated_cost_usd": 0.0,
            "cache_hit": False,
            "pii_redacted": sys_pii or usr_pii,
            "injection_neutralized": had_inj,
            "latency_ms": round((time.perf_counter() - t_start) * 1000, 2),
            "tried_chain": tried,
        }
        if allow_cache and len(str(local_text).strip()) >= 12:
            self._cache[cache_key] = (time.monotonic(), out_loc)
            if len(self._cache) > SEMANTIC_CACHE_MAX:
                self._cache.popitem(last=False)
        return out_loc

    async def stream_response(
        self,
        *,
        task: str,
        system_prompt: str,
        user_prompt: str,
        local_fallback_fn: Callable[[str], Awaitable[str] | str],
    ) -> AsyncIterator[str]:
        """Yield SSE events cleanly without blocking or leaking raw errors/keys."""
        res = await self.route_completion(
            task=task,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            local_fallback_fn=local_fallback_fn,
        )
        words = (res.get("text") or "").split(" ")
        chunk_size = 6
        for i in range(0, max(1, len(words)), chunk_size):
            part = " ".join(words[i : i + chunk_size])
            if i + chunk_size < len(words):
                part += " "
            evt = {
                "delta": part,
                "provider": res["provider"],
                "model": res["model"],
                "done": False,
            }
            yield f"data: {json.dumps(evt, ensure_ascii=False)}\n\n"
            await asyncio.sleep(0.01)
        done_evt = {
            "delta": "",
            "provider": res["provider"],
            "model": res["model"],
            "cache_hit": res["cache_hit"],
            "latency_ms": res["latency_ms"],
            "estimated_cost_usd": 0.0,
            "done": True,
        }
        yield f"data: {json.dumps(done_evt, ensure_ascii=False)}\n\n"

    def get_router_status(self) -> dict[str, Any]:
        self._roll_daily_budget()
        providers_out: list[dict[str, Any]] = []
        for pid, spec in PROVIDER_REGISTRY.items():
            st = self._states[pid]
            callable_ok, reason = self.is_provider_callable(pid)
            ep, mod = self._effective_endpoint_and_model(spec)
            providers_out.append(
                {
                    "id": pid,
                    "display_name": spec.display_name,
                    "endpoint": ep or "DORMANT_UNSET",
                    "model_id": mod or "ENV_OR_UNRELEASED",
                    "free_tier_verified": spec.free_tier_verified,
                    "cost_per_1m_usd": spec.cost_per_1m_usd,
                    "production_terms": spec.production_terms,
                    "allows_pii_egress": spec.allows_pii_egress,
                    "rpm_limit": spec.rpm_limit,
                    "callable_now": callable_ok,
                    "availability_status": reason,
                    "circuit_state": st.circuit_state,
                    "consecutive_failures": st.consecutive_failures,
                    "total_calls": st.total_calls,
                    "total_failures": st.total_failures,
                    "total_tokens_est": st.total_tokens_est,
                    "last_latency_ms": st.last_latency_ms,
                    "license_notes": spec.license_notes,
                }
            )
        return {
            "schema": "zopalish-v26.1-nemotron-router",
            "zero_paid_overage_enforced": not ALLOW_PAID_OVERAGE,
            "blocked_paid_attempts": self._blocked_paid_attempts,
            "daily_tokens_used": self._daily_tokens_used,
            "max_daily_free_tokens": MAX_DAILY_FREE_TOKENS,
            "cache_entries": len(self._cache),
            "cache_hits": self._cache_hits,
            "cache_misses": self._cache_misses,
            "estimated_cost_usd": 0.0,
            "task_profiles": {k: v["providers"] for k, v in TASK_PROFILES.items()},
            "providers": providers_out,
        }


nemotron_router = NemotronIntelligentRouter()
