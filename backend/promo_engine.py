"""
OmniEnglish AI — Promotional Engine, Holiday Calendar, Personal Lucky Box,
14-Day Global Trial & 3-Tier Access Guard (Free / Pro / ProMax).
"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

VN_TZ = timezone(timedelta(hours=7))

TIER_RANK: dict[str, int] = {
    "free": 0,
    "pro": 1,
    "promax": 2,
}

FEATURE_TIER_MATRIX: dict[str, str] = {
    # Free tier
    "vocab_lookup": "free",
    "ipa_studio": "free",
    "youtube_basic": "free",
    "stories_podcasts": "free",
    "srs_local": "free",
    "ai_clinic_basic": "free",
    "exam_daily_limited": "free",
    "k12_basic": "free",
    # Pro tier
    "exam_unlimited": "pro",
    "ai_writing_unlimited": "pro",
    "ai_speaking_unlimited": "pro",
    "lumix_voice": "pro",
    "srs_cloud_sync": "pro",
    "study_guides_pro": "pro",
    "ielts_bootcamp": "pro",
    # ProMax tier
    "classroom_teacher": "promax",
    "docx_pdf_ai_grading": "promax",
    "lumix_ultra_low_latency": "promax",
    "forecast_vault_vip": "promax",
    "battle_1v1_unlimited": "promax",
    "mentor_1v1": "promax",
}

_LUCKY_WEIGHTS: list[tuple[int, dict[str, Any]]] = [
    (
        5,
        {
            "kind": "trial",
            "trial_plan": "promax",
            "trial_days": 30,
            "discount_pct": 0,
            "rarity": "mythic",
            "badge": "SIÊU HIẾM 5%",
            "title_vi": "Hộp Quà Huyền Thoại: 30 Ngày Zopalish ProMax Miễn Phí",
        },
    ),
    (
        10,
        {
            "kind": "trial",
            "trial_plan": "pro",
            "trial_days": 20,
            "discount_pct": 0,
            "rarity": "legendary",
            "badge": "HIẾM 10%",
            "title_vi": "Hộp Quà Vàng: 20 Ngày Zopalish Pro Miễn Phí",
        },
    ),
    (
        15,
        {
            "kind": "discount",
            "trial_plan": "",
            "trial_days": 0,
            "discount_pct": 75,
            "rarity": "epic",
            "badge": "CỰC PHẨM 15%",
            "title_vi": "Voucher Giảm 75% Khi Nâng Cấp Pro / ProMax",
        },
    ),
    (
        32,
        {
            "kind": "discount",
            "trial_plan": "",
            "trial_days": 0,
            "discount_pct": 50,
            "rarity": "rare",
            "badge": "ƯU ĐÃI 32%",
            "title_vi": "Voucher Giảm 50% Khi Nâng Cấp Pro / ProMax",
        },
    ),
    (
        38,
        {
            "kind": "discount",
            "trial_plan": "",
            "trial_days": 0,
            "discount_pct": 30,
            "rarity": "common",
            "badge": "QUÀ TẶNG 38%",
            "title_vi": "Voucher Giảm 30% Khi Nâng Cấp Pro / ProMax",
        },
    ),
]


def now_vn() -> datetime:
    """Return current datetime in Vietnam timezone (UTC+7)."""
    return datetime.now(VN_TZ)


def iso_utc(dt: datetime | None = None) -> str:
    """Format a datetime as UTC ISO-8601 string with trailing Z."""
    if dt is None:
        target = datetime.now(timezone.utc)
    elif dt.tzinfo is None:
        target = dt.replace(tzinfo=timezone.utc)
    else:
        target = dt.astimezone(timezone.utc)
    return target.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso(raw: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp string into an aware UTC datetime."""
    if not raw:
        return None
    s = str(raw).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _as_vn(dt: datetime | None) -> datetime:
    if dt is None:
        return now_vn()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=VN_TZ)
    return dt.astimezone(VN_TZ)


def _as_utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_active_holiday_promos(cfg: dict[str, Any] | None = None, dt: datetime | None = None) -> list[dict[str, Any]]:
    """Return active Vietnam/International holiday promos for the given VN date."""
    cfg_d = cfg or {}
    disabled = {str(x).strip().upper() for x in (cfg_d.get("disabled_holiday_codes") or []) if str(x).strip()}
    vn_dt = _as_vn(dt)
    m, d = vn_dt.month, vn_dt.day

    promos: list[dict[str, Any]] = []

    def _add(
        code: str,
        title_vi: str,
        kind: str = "discount",
        discount_pct: int = 0,
        trial_plan: str = "",
        trial_days: int = 0,
        badge: str = "LỄ HỘI",
    ) -> None:
        if code in disabled:
            return
        promos.append(
            {
                "code": code,
                "title_vi": title_vi,
                "kind": kind,
                "discount_pct": discount_pct,
                "trial_plan": trial_plan,
                "trial_days": trial_days,
                "badge": badge,
                "source": "holiday",
            }
        )

    if m == d:
        _add("SIEUSALE", f"Siêu Sale Ngày Đôi {d}/{m} — Giảm 75%", "discount", 75, badge=f"SALE {d}/{m}")

    if m == 12 and 20 <= d <= 27:
        _add("XMAS75", "Giáng Sinh An Lành — Giảm 75% Mọi Gói", "discount", 75, badge="NOEL 75%")
        _add("NOELPRO20", "Quà Giáng Sinh — 20 Ngày Zopalish Pro Miễn Phí", "trial", 0, "pro", 20, badge="FREE 20 NGÀY")

    if (m == 12 and d >= 28) or (m == 1 and d <= 5):
        _add("NEWYEAR", "Chào Năm Mới — Giảm 75% Nâng Cấp", "discount", 75, badge="NEW YEAR 75%")

    if (m == 1 and d >= 15) or (m == 2 and d <= 22):
        _add("LIXITET", "Lì Xì Tết Nguyên Đán — Giảm 75%", "discount", 75, badge="TẾT 75%")

    if m == 3 and 6 <= d <= 10:
        _add("WOMEN50", "Quốc Tế Phụ Nữ 8/3 — Giảm 50%", "discount", 50, badge="8/3 -50%")

    if (m == 4 and d >= 28) or (m == 5 and d <= 3):
        _add("DAILE75", "Đại Lễ 30/4 - 1/5 — Giảm 75%", "discount", 75, badge="ĐẠI LỄ 75%")

    if m == 6 and 1 <= d <= 15:
        _add("VUOTVUIMON", "Tiếp Sức Mùa Thi Vượt Vũ Môn — Giảm 50%", "discount", 50, badge="MÙA THI 50%")

    if (m == 8 and d >= 29) or (m == 9 and d <= 5):
        _add("KHAIGIANG75", "Mừng Quốc Khánh & Khai Giảng — Giảm 75%", "discount", 75, badge="2/9 -75%")

    if m == 10 and 18 <= d <= 22:
        _add("PHUNUVN50", "Ngày Phụ Nữ Việt Nam 20/10 — Giảm 50%", "discount", 50, badge="20/10 -50%")

    if m == 11 and 17 <= d <= 22:
        _add("NHAGIAO30", "Tri Ân Nhà Giáo Việt Nam 20/11 — Giảm 30%", "discount", 30, badge="20/11 -30%")

    return promos


def is_global_trial_active(cfg: dict[str, Any] | None, now: datetime | None = None) -> bool:
    """Check whether the 14-day global trial (or legacy ProMax trial toggle) is active."""
    cfg_d = cfg or {}
    now_utc = _as_utc(now)

    if "global_trial_enabled" in cfg_d:
        if not bool(cfg_d.get("global_trial_enabled")):
            return False
        start_dt = parse_iso(cfg_d.get("global_trial_start"))
        end_dt = parse_iso(cfg_d.get("global_trial_end"))
        days = max(1, int(cfg_d.get("global_trial_days") or 14))
        if start_dt and not end_dt:
            end_dt = start_dt + timedelta(days=days)
        if start_dt and now_utc < start_dt:
            return False
        return end_dt is not None and now_utc < end_dt

    return False


def get_global_trial_info(cfg: dict[str, Any] | None, now: datetime | None = None) -> dict[str, Any]:
    """Return structured metadata for the active global trial window."""
    cfg_d = cfg or {}
    now_utc = _as_utc(now)
    active = is_global_trial_active(cfg_d, now_utc)
    days = max(1, int(cfg_d.get("global_trial_days") or 14))
    start_dt = parse_iso(cfg_d.get("global_trial_start"))
    end_dt = parse_iso(cfg_d.get("global_trial_end"))
    if start_dt and not end_dt:
        end_dt = start_dt + timedelta(days=days)
    remaining_hours = 0.0
    if active and end_dt:
        remaining_hours = max(0.0, round((end_dt - now_utc).total_seconds() / 3600.0, 1))
    return {
        "active": active,
        "enabled": active,
        "days": days,
        "start": iso_utc(start_dt) if start_dt else None,
        "end": iso_utc(end_dt) if end_dt else None,
        "ends_at": iso_utc(end_dt) if end_dt else None,
        "remaining_hours": remaining_hours,
        "remaining_days": round(remaining_hours / 24.0, 1) if remaining_hours else (days if active and not end_dt else 0),
    }


def resolve_effective_plan(
    user: dict[str, Any] | None,
    cfg: dict[str, Any] | None,
    now: datetime | None = None,
) -> tuple[str, dict[str, Any]]:
    """Compute effective tier ('free'|'pro'|'promax') and provenance metadata."""
    u = user or {}
    cfg_d = cfg or {}
    now_utc = _as_utc(now)
    uid = str(u.get("id") or "guest")
    role = str(u.get("role") or "student").lower()
    base_plan = str(u.get("plan") or "free").lower()
    if base_plan not in TIER_RANK:
        base_plan = "free"

    global_info = get_global_trial_info(cfg_d, now_utc)

    if role == "admin":
        return "promax", {
            "source": "admin",
            "base_plan": base_plan,
            "expires_at": None,
            "global_trial_active": global_info["active"],
            "label_vi": "Quản trị viên (ProMax Vĩnh Viễn)",
        }

    best_plan = base_plan
    source = "base_plan"
    expires_iso: str | None = None

    expiries = cfg_d.get("user_plan_expiries") or {}
    if isinstance(expiries, dict) and uid in expiries:
        entry = expiries.get(uid)
        exp_plan = "pro"
        exp_dt: datetime | None = None
        exp_src = "personal_trial"
        if isinstance(entry, dict):
            cand_p = str(entry.get("plan") or "pro").lower()
            exp_plan = cand_p if cand_p in TIER_RANK else "pro"
            exp_dt = parse_iso(entry.get("expires_at"))
            exp_src = str(entry.get("source") or "personal_trial")
        elif isinstance(entry, str):
            exp_dt = parse_iso(entry)
        if exp_dt and exp_dt > now_utc:
            if TIER_RANK.get(exp_plan, 0) >= TIER_RANK.get(best_plan, 0):
                best_plan = exp_plan
                source = exp_src
                expires_iso = iso_utc(exp_dt)

    if global_info["active"] and TIER_RANK["promax"] > TIER_RANK.get(best_plan, 0):
        best_plan = "promax"
        source = "global_trial"
        expires_iso = global_info["end"]

    label_map = {
        "base_plan": f"Gói {best_plan.upper()} hiện tại",
        "global_trial": f"Dùng thử toàn hệ thống {global_info['days']} ngày (ProMax)",
        "personal_trial": f"Dùng thử đặc quyền {best_plan.upper()}",
        "admin_grant": f"Admin cấp trải nghiệm {best_plan.upper()}",
    }
    return best_plan, {
        "source": source,
        "base_plan": base_plan,
        "expires_at": expires_iso,
        "global_trial_active": global_info["active"],
        "label_vi": label_map.get(source, f"Gói {best_plan.upper()}"),
    }


def _pick_weighted_lucky_prize() -> dict[str, Any]:
    roll = secrets.randbelow(100)
    acc = 0
    for weight, prize in _LUCKY_WEIGHTS:
        acc += weight
        if roll < acc:
            return dict(prize)
    return dict(_LUCKY_WEIGHTS[-1][1])


def get_or_roll_personal_lucky_voucher(
    uid: str,
    cfg: dict[str, Any],
    force_reroll: bool = False,
    now: datetime | None = None,
) -> tuple[dict[str, Any], bool]:
    """
    Get existing valid 48h personal lucky voucher for `uid`, or roll a new one
    strictly bound to `owner_uid == uid`.
    """
    now_utc = _as_utc(now)
    vouchers = cfg.setdefault("personal_vouchers", {})
    if not isinstance(vouchers, dict):
        vouchers = {}
        cfg["personal_vouchers"] = vouchers

    existing = vouchers.get(uid)
    if isinstance(existing, dict) and existing.get("owner_uid") == uid and not force_reroll:
        exp_dt = parse_iso(existing.get("expires_at"))
        if exp_dt and exp_dt > now_utc:
            return existing, False

    prize = _pick_weighted_lucky_prize()
    code = f"BOX{secrets.token_hex(3).upper()}"
    voucher: dict[str, Any] = {
        "code": code,
        "owner_uid": uid,
        "kind": prize["kind"],
        "discount_pct": int(prize["discount_pct"]),
        "trial_plan": prize["trial_plan"],
        "trial_days": int(prize["trial_days"]),
        "rarity": prize["rarity"],
        "badge": prize["badge"],
        "title_vi": prize["title_vi"],
        "created_at": iso_utc(now_utc),
        "expires_at": iso_utc(now_utc + timedelta(hours=48)),
        "used": False,
        "used_at": None,
    }
    vouchers[uid] = voucher
    return voucher, True


def evaluate_promo_code(
    code: str,
    uid: str,
    cfg: dict[str, Any] | None,
    target_plan: str = "pro",
    now: datetime | None = None,
) -> dict[str, Any]:
    """Validate personal lucky vouchers, holiday promos, custom promos, and legacy promo_codes."""
    cfg_d = cfg or {}
    now_utc = _as_utc(now)
    code_up = (code or "").strip().upper()
    plan_norm = "promax" if str(target_plan).strip().lower() == "promax" else "pro"

    if not code_up:
        return {
            "valid": False,
            "code": "",
            "kind": "none",
            "discount_pct": 0,
            "trial_plan": "",
            "trial_days": 0,
            "source": "",
            "message_vi": "",
        }

    # 1. Personal Lucky Box vouchers (strictly owner-bound)
    vouchers = cfg_d.get("personal_vouchers") or {}
    if isinstance(vouchers, dict):
        for v_owner, v in vouchers.items():
            if not isinstance(v, dict):
                continue
            if str(v.get("code") or "").strip().upper() == code_up:
                owner = str(v.get("owner_uid") or v_owner)
                if owner != uid:
                    return {
                        "valid": False,
                        "code": code_up,
                        "kind": "none",
                        "discount_pct": 0,
                        "trial_plan": "",
                        "trial_days": 0,
                        "source": "personal_lucky",
                        "message_vi": "Mã hộp quà cá nhân này thuộc về tài khoản khác, không thể dùng chéo.",
                    }
                if v.get("used"):
                    return {
                        "valid": False,
                        "code": code_up,
                        "kind": "none",
                        "discount_pct": 0,
                        "trial_plan": "",
                        "trial_days": 0,
                        "source": "personal_lucky",
                        "message_vi": "Mã hộp quà cá nhân này đã được sử dụng.",
                    }
                exp_dt = parse_iso(v.get("expires_at"))
                if exp_dt and exp_dt <= now_utc:
                    return {
                        "valid": False,
                        "code": code_up,
                        "kind": "none",
                        "discount_pct": 0,
                        "trial_plan": "",
                        "trial_days": 0,
                        "source": "personal_lucky",
                        "message_vi": "Mã hộp quà cá nhân đã hết hạn 48 giờ. Hãy quay hộp quà mới!",
                    }
                kind = str(v.get("kind") or "discount")
                pct = int(v.get("discount_pct") or 0)
                t_plan = str(v.get("trial_plan") or "")
                t_days = int(v.get("trial_days") or 0)
                msg = (
                    f"Áp dụng hộp quà cá nhân: Miễn phí {t_days} ngày {t_plan.upper()}!"
                    if kind == "trial"
                    else f"Áp dụng hộp quà cá nhân {code_up}: Giảm {pct}%!"
                )
                return {
                    "valid": True,
                    "code": code_up,
                    "kind": kind,
                    "discount_pct": pct,
                    "trial_plan": t_plan,
                    "trial_days": t_days,
                    "source": "personal_lucky",
                    "message_vi": msg,
                }

    # 2. Auto-holiday promos
    for hp in get_active_holiday_promos(cfg_d, now_utc):
        if hp["code"] == code_up:
            kind = hp["kind"]
            pct = int(hp.get("discount_pct") or 0)
            t_plan = str(hp.get("trial_plan") or "")
            t_days = int(hp.get("trial_days") or 0)
            msg = (
                f"Ưu đãi mùa lễ {code_up}: Nhận {t_days} ngày {t_plan.upper()} miễn phí!"
                if kind == "trial"
                else f"Ưu đãi mùa lễ {code_up}: Giảm {pct}% học phí!"
            )
            return {
                "valid": True,
                "code": code_up,
                "kind": kind,
                "discount_pct": pct,
                "trial_plan": t_plan,
                "trial_days": t_days,
                "source": "holiday",
                "message_vi": msg,
            }

    # 3. Admin custom promos
    custom_raw = cfg_d.get("custom_promos") or {}
    custom_entry: dict[str, Any] | None = None
    if isinstance(custom_raw, dict):
        cand = custom_raw.get(code_up)
        if isinstance(cand, dict):
            custom_entry = cand
    elif isinstance(custom_raw, list):
        for item in custom_raw:
            if isinstance(item, dict) and str(item.get("code") or "").strip().upper() == code_up:
                custom_entry = item
                break

    if custom_entry is not None:
        if not bool(custom_entry.get("enabled", True)):
            return {
                "valid": False,
                "code": code_up,
                "kind": "none",
                "discount_pct": 0,
                "trial_plan": "",
                "trial_days": 0,
                "source": "custom_promo",
                "message_vi": f"Mã ưu đãi {code_up} hiện đang tạm khóa.",
            }
        exp_dt = parse_iso(custom_entry.get("expires_at"))
        if exp_dt and exp_dt <= now_utc:
            return {
                "valid": False,
                "code": code_up,
                "kind": "none",
                "discount_pct": 0,
                "trial_plan": "",
                "trial_days": 0,
                "source": "custom_promo",
                "message_vi": f"Mã ưu đãi {code_up} đã hết hạn.",
            }
        applies_to = custom_entry.get("applies_to")
        if isinstance(applies_to, list) and applies_to and plan_norm not in [str(x).lower() for x in applies_to]:
            return {
                "valid": False,
                "code": code_up,
                "kind": "none",
                "discount_pct": 0,
                "trial_plan": "",
                "trial_days": 0,
                "source": "custom_promo",
                "message_vi": f"Mã {code_up} không áp dụng cho gói {plan_norm.upper()}.",
            }
        kind = str(custom_entry.get("kind") or "discount")
        pct = max(0, min(100, int(custom_entry.get("discount_pct") or 0)))
        t_plan = str(custom_entry.get("trial_plan") or "pro").lower()
        t_days = max(0, int(custom_entry.get("trial_days") or 0))
        msg = (
            f"Mã {code_up}: Mở khóa {t_days} ngày {t_plan.upper()} miễn phí!"
            if kind == "trial"
            else f"Áp dụng mã {code_up}: Giảm {pct}%!"
        )
        return {
            "valid": True,
            "code": code_up,
            "kind": kind,
            "discount_pct": pct,
            "trial_plan": t_plan if kind == "trial" else "",
            "trial_days": t_days if kind == "trial" else 0,
            "source": "custom_promo",
            "message_vi": msg,
        }

    # 4. Legacy promo_codes dict {CODE: pct}
    promo_map = cfg_d.get("promo_codes") or {}
    if isinstance(promo_map, dict) and code_up in promo_map:
        pct = max(0, min(100, int(promo_map.get(code_up) or 0)))
        return {
            "valid": True,
            "code": code_up,
            "kind": "discount",
            "discount_pct": pct,
            "trial_plan": "",
            "trial_days": 0,
            "source": "promo_codes",
            "message_vi": f"Áp dụng mã {code_up}: Giảm {pct}%!",
        }

    return {
        "valid": False,
        "code": code_up,
        "kind": "none",
        "discount_pct": 0,
        "trial_plan": "",
        "trial_days": 0,
        "source": "",
        "message_vi": f"Mã ưu đãi '{code_up}' không hợp lệ hoặc chưa đến thời gian áp dụng.",
    }


def check_tier_permission(effective_plan: str, feature: str) -> dict[str, Any]:
    """Evaluate Free / Pro / ProMax permission matrix for a given feature."""
    eff = str(effective_plan or "free").strip().lower()
    if eff not in TIER_RANK:
        eff = "free"
    feat = str(feature or "").strip().lower()
    required = FEATURE_TIER_MATRIX.get(feat)
    if required is None:
        if feat.startswith("promax"):
            required = "promax"
        elif feat.startswith("pro"):
            required = "pro"
        else:
            required = "free"

    allowed = TIER_RANK[eff] >= TIER_RANK[required]
    reason_vi = (
        f"Đã mở khóa tính năng '{feat}' với gói {eff.upper()}."
        if allowed
        else f"Tính năng '{feat}' yêu cầu gói Zopalish {required.upper()} trở lên (hiện tại: {eff.upper()})."
    )
    return {
        "ok": True,
        "allowed": allowed,
        "feature": feat,
        "effective_plan": eff,
        "required_plan": required,
        "reason_vi": reason_vi,
    }
