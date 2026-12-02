from __future__ import annotations
import hashlib, random, secrets
from datetime import datetime, timedelta, timezone
from typing import Any

VN_TZ = timezone(timedelta(hours=7))

def now_vn() -> datetime:
    return datetime.now(VN_TZ)

def detect_auto_holiday_promos(dt: datetime | None = None) -> list[dict[str, Any]]:
    d = dt or now_vn()
    m, day, y = d.month, d.day, d.year
    events: list[dict[str, Any]] = []

    # 1. Ngày Đôi Siêu Sale hàng tháng (1/1, 2/2 ... 10/10, 11/11, 12/12 - mở trước 3 ngày đến hết ngày đôi + 1)
    if abs(day - m) <= 2 or (m == 12 and 1 <= day <= 13):
        code = f"SIEUSALE{m:02d}{m:02d}"
        pct = 75 if m in (11, 12) else 50
        end_d = min(28, m + 1 if m < 12 else 13)
        events.append({
            "code": code,
            "type": "discount",
            "discount_pct": pct,
            "trial_plan": "",
            "trial_days": 0,
            "badge": f"🔥 SIÊU SALE {m:02d}/{m:02d}",
            "title": f"Đại Tiệc Ngày Đôi {m:02d}/{m:02d} — Giảm sốc {pct}%!",
            "expires_at": f"{y}-{m:02d}-{end_d:02d}T23:59:59+07:00",
            "auto_holiday": True,
        })

    # 2. Giáng Sinh & Lễ Hội Cuối Năm (14/12 -> 27/12)
    if m == 12 and 14 <= day <= 27:
        events.extend([
            {
                "code": f"XMAS75",
                "type": "discount",
                "discount_pct": 75,
                "trial_plan": "",
                "trial_days": 0,
                "badge": "🎄 GIÁNG SINH AN LÀNH",
                "title": "Ưu đãi mùa Giáng Sinh — Sale 75% nâng cấp Pro & ProMax",
                "expires_at": f"{y}-12-27T23:59:59+07:00",
                "auto_holiday": True,
            },
            {
                "code": "NOELPRO20",
                "type": "trial",
                "discount_pct": 100,
                "trial_plan": "pro",
                "trial_days": 20,
                "badge": "🎁 QUÀ GIÁNG SINH",
                "title": "Tặng miễn phí 20 ngày trải nghiệm Zopalish Pro",
                "expires_at": f"{y}-12-26T23:59:59+07:00",
                "auto_holiday": True,
            },
        ])

    # 3. Tết Dương Lịch (28/12 -> 05/01)
    if (m == 12 and day >= 28) or (m == 1 and day <= 5):
        ny = y + 1 if m == 12 else y
        events.append({
            "code": f"NEWYEAR{ny}",
            "type": "trial",
            "discount_pct": 100,
            "trial_plan": "promax",
            "trial_days": 30,
            "badge": "🎆 CHÀO NĂM MỚI",
            "title": f"Lì xì đầu năm {ny}: Mở khóa 1 tháng ProMax hoặc Sale 75%",
            "expires_at": f"{ny}-01-05T23:59:59+07:00",
            "auto_holiday": True,
        })

    # 4. Tết Nguyên Đán / Mùa Xuân (20/01 -> 20/02)
    if (m == 1 and day >= 20) or (m == 2 and day <= 20):
        events.append({
            "code": f"LIXITET{y}",
            "type": "discount",
            "discount_pct": 75,
            "trial_plan": "",
            "trial_days": 0,
            "badge": "🧧 LÌ XÌ TẾT VIỆT",
            "title": "Khai bút đầu xuân — Lì xì giảm 75% học tiếng Anh cả năm",
            "expires_at": f"{y}-02-20T23:59:59+07:00",
            "auto_holiday": True,
        })

    # 5. Quốc tế Phụ nữ 8/3, Đại lễ 30/4-1/5, Mùa thi THPT Tháng 6, Quốc khánh 2/9 & Khai giảng 5/9, 20/10, Nhà giáo 20/11
    special_windows = [
        (3, 5, 10, "WOMEN50", "discount", 50, "", 0, "🌸 MỪNG 8/3", "Ưu đãi ngày Quốc tế Phụ nữ — Giảm 50%"),
        (4, 27, 30, "DAILE75", "discount", 75, "", 0, "🇻🇳 ĐẠI LỄ 30/4 - 1/5", "Mừng Đại lễ Giải phóng — Sale lớn 75%"),
        (5, 1, 4, "DAILE75", "discount", 75, "", 0, "🇻🇳 ĐẠI LỄ 30/4 - 1/5", "Mừng Đại lễ 30/4 - 1/5 — Sale lớn 75%"),
        (6, 1, 30, "VUOTVUIMON", "trial", 100, "pro", 20, "🎓 TIẾP SỨC MÙA THI", "Tiếp sức mùa thi THPT & IELTS — Tặng 20 ngày Pro"),
        (9, 1, 8, "KHAIGIANG75", "discount", 75, "", 0, "🇻🇳 QUỐC KHÁNH 2/9 & KHAI GIẢNG", "Mùa tựu trường rực rỡ — Giảm 75% toàn sàn"),
        (10, 18, 22, "PHUNUVN50", "discount", 50, "", 0, "💐 MỪNG 20/10", "Tri ân Phụ nữ Việt Nam — Giảm ngay 50%"),
        (11, 17, 23, "NHAGIAO30", "trial", 100, "promax", 30, "👩‍🏫 TRI ÂN 20/11", "Mừng ngày Nhà giáo Việt Nam — Tặng 1 tháng ProMax"),
    ]
    for sm, sd1, sd2, scode, stype, spct, splan, sdays, sbadge, stitle in special_windows:
        if m == sm and sd1 <= day <= sd2:
            events.append({
                "code": scode,
                "type": stype,
                "discount_pct": spct,
                "trial_plan": splan,
                "trial_days": sdays,
                "badge": sbadge,
                "title": stitle,
                "expires_at": f"{y}-{sm:02d}-{sd2:02d}T23:59:59+07:00",
                "auto_holiday": True,
            })
    return events

def parse_iso_vn(ts: str | None) -> datetime | None:
    if not ts:
        return None
    s = str(ts).strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=VN_TZ)
        return dt.astimezone(VN_TZ)
    except Exception:
        return None

def is_global_trial_active(cfg: dict[str, Any]) -> tuple[bool, str]:
    enabled = bool(cfg.get("free_trial_promax_enabled", True))
    ends_at = str(cfg.get("free_trial_ends_at") or "").strip()
    if not ends_at:
        # Mặc định cài sẵn đúng 14 ngày (2 tuần) tính từ lần khởi chạy hiện tại
        default_end = (now_vn() + timedelta(days=14)).strftime("%Y-%m-%dT23:59:59+07:00")
        cfg["free_trial_ends_at"] = default_end
        ends_at = default_end
    if not enabled:
        return False, ends_at
    dt_end = parse_iso_vn(ends_at)
    if dt_end and now_vn() > dt_end:
        return False, ends_at
    return True, ends_at

def resolve_effective_plan(user_row: dict[str, Any] | None, cfg: dict[str, Any]) -> dict[str, Any]:
    global_on, global_ends = is_global_trial_active(cfg)
    if not user_row:
        eff = "promax" if global_on else "free"
        return {"effective_plan": eff, "raw_plan": "free", "plan_expires_at": global_ends if global_on else "", "via_global_trial": global_on}

    role = str(user_row.get("role") or "student").lower()
    if role == "admin":
        return {"effective_plan": "promax", "raw_plan": "promax", "plan_expires_at": "", "via_global_trial": False}

    raw_plan = str(user_row.get("plan") or "free").lower()
    user_exp_map = cfg.get("user_plan_expiries") or {}
    uid = str(user_row.get("id") or "")
    u_exp_str = str(user_row.get("plan_expires_at") or user_exp_map.get(uid) or "").strip()
    if raw_plan in ("pro", "promax") and u_exp_str:
        dt_u = parse_iso_vn(u_exp_str)
        if dt_u and now_vn() > dt_u:
            raw_plan = "free"
            u_exp_str = ""

    if global_on and raw_plan != "promax":
        return {"effective_plan": "promax", "raw_plan": raw_plan, "plan_expires_at": global_ends, "via_global_trial": True}
    return {"effective_plan": raw_plan, "raw_plan": raw_plan, "plan_expires_at": u_exp_str, "via_global_trial": False}

def get_or_roll_personal_lucky_voucher(uid: str, cfg: dict[str, Any]) -> dict[str, Any]:
    uid_clean = (uid or "guest").strip()
    vault = cfg.setdefault("personal_vouchers", {})
    existing = vault.get(uid_clean)
    now = now_vn()
    if existing:
        exp_dt = parse_iso_vn(existing.get("expires_at"))
        if exp_dt and now <= exp_dt and not existing.get("redeemed"):
            return existing

    # Quay thưởng ngẫu nhiên riêng cho từng tài khoản (gắn chặt user_id, tài khoản khác không dùng ké được!)
    rng = random.SystemRandom()
    roll = rng.random() * 100.0
    suffix = hashlib.sha1(f"{uid_clean}-{now.strftime('%Y%W')}-{secrets.token_hex(2)}".encode()).hexdigest()[:5].upper()

    if roll < 5.0:
        # 5% Nổ Hũ Độc Đắc: 1 tháng ProMax miễn phí
        reward = {"type": "trial", "discount_pct": 100, "trial_plan": "promax", "trial_days": 30, "rarity": "LEGENDARY 💎", "label_vi": "NỔ HŨ ĐỘC ĐẮC: Tặng 1 tháng Full ProMax miễn phí!"}
        prefix = "JACKPOT"
    elif roll < 15.0:
        # 10% Siêu Hên: 20 ngày Pro miễn phí
        reward = {"type": "trial", "discount_pct": 100, "trial_plan": "pro", "trial_days": 20, "rarity": "EPIC 🔥", "label_vi": "SIÊU MAY MẮN: Tặng 20 ngày trải nghiệm Zopalish Pro!"}
        prefix = "PRO20"
    elif roll < 30.0:
        # 15% Giảm sâu 75%
        reward = {"type": "discount", "discount_pct": 75, "trial_plan": "", "trial_days": 0, "rarity": "EPIC 🌟", "label_vi": "NHÂN PHẨM ĐỈNH CAO: Giảm sốc 75% gói Pro / ProMax!"}
        prefix = "LUCKY75"
    elif roll < 62.0:
        # 32% Giảm 50%
        reward = {"type": "discount", "discount_pct": 50, "trial_plan": "", "trial_days": 0, "rarity": "RARE ✨", "label_vi": "QUÀ TẶNG MAY MẮN: Giảm ngay 50% nâng cấp tài khoản!"}
        prefix = "LUCKY50"
    else:
        # 38% Giảm 30%
        reward = {"type": "discount", "discount_pct": 30, "trial_plan": "", "trial_days": 0, "rarity": "GIFT 🎁", "label_vi": "MÃ ƯU ĐÃI RIÊNG: Giảm 30% dành riêng cho tài khoản của bạn!"}
        prefix = "ZOPA30"

    voucher = {
        "code": f"{prefix}-{suffix}",
        "owner_uid": uid_clean,
        "created_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%S+07:00"),
        "redeemed": False,
        **reward,
    }
    vault[uid_clean] = voucher
    return voucher

def evaluate_promo_code(code_raw: str, uid: str, cfg: dict[str, Any]) -> dict[str, Any]:
    code = (code_raw or "").strip().upper()
    if not code:
        return {"valid": False, "reason_vi": ""}
    now = now_vn()

    # 1. Kiểm tra mã ngẫu nhiên cá nhân của từng tài khoản
    for owner_id, pv in (cfg.get("personal_vouchers") or {}).items():
        if str(pv.get("code") or "").upper() == code:
            if owner_id != uid:
                return {"valid": False, "reason_vi": "⛔ Mã may mắn này thuộc sở hữu độc quyền của tài khoản khác!"}
            if pv.get("redeemed"):
                return {"valid": False, "reason_vi": "Mã may mắn này bạn đã sử dụng rồi!"}
            exp_dt = parse_iso_vn(pv.get("expires_at"))
            if exp_dt and now > exp_dt:
                return {"valid": False, "reason_vi": "Mã may mắn 48h đã hết hạn!"}
            return {"valid": True, "source": "personal", **pv}

    # 2. Kiểm tra mã nâng cao có hẹn giờ do Admin tạo (admin_promos_v2)
    for ap in (cfg.get("admin_promos_v2") or []):
        if str(ap.get("code") or "").upper() == code:
            exp_dt = parse_iso_vn(ap.get("expires_at"))
            if exp_dt and now > exp_dt:
                return {"valid": False, "reason_vi": "Mã khuyến mãi này đã hết thời gian hiệu lực!"}
            max_u = int(ap.get("max_uses") or 0)
            used_u = int(ap.get("used_count") or 0)
            if max_u > 0 and used_u >= max_u:
                return {"valid": False, "reason_vi": "Mã khuyến mãi này đã hết lượt sử dụng!"}
            return {"valid": True, "source": "admin_v2", **ap}

    # 3. Kiểm tra mã Tự động Ngày Lễ trong năm
    for hp in detect_auto_holiday_promos(now):
        if hp["code"].upper() == code:
            return {"valid": True, "source": "holiday", **hp}

    # 4. Tương thích bảng promo_codes đơn giản cũ
    legacy = (cfg.get("promo_codes") or {}).get(code)
    if legacy:
        return {"valid": True, "source": "legacy", "code": code, "type": "discount", "discount_pct": int(legacy), "trial_plan": "", "trial_days": 0}

    return {"valid": False, "reason_vi": "Mã ưu đãi không tồn tại hoặc đã hết hạn!"}


FEATURE_TIER_REQUIREMENTS = {
    "exam_full_cbt": "pro",
    "ai_redpen_unlimited": "pro",
    "lumix_voice_unlimited": "pro",
    "classroom_teacher_ai": "promax",
    "arena_1v1_vip": "promax",
}


def check_tier_permission(effective_plan: str, feature_key: str) -> tuple[bool, str]:
    rank = {"free": 0, "pro": 1, "promax": 2}
    req = FEATURE_TIER_REQUIREMENTS.get(feature_key, "free")
    if rank.get(effective_plan, 0) >= rank.get(req, 0):
        return True, ""
    need_name = "Zopalish ProMax" if req == "promax" else "Zopalish Pro"
    return False, f"Tính năng này dành riêng cho thành viên gói {need_name}. Hãy nâng cấp hoặc săn Mã May Mắn để mở khóa ngay!"
