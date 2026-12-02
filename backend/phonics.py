"""
OmniEnglish AI — Deterministic English Syllabifier, Phonics Analyzer & 44-IPA Articulatory Dataset.
Zero external runtime dependencies; fast enough to index 261,470+ words in seconds.
"""
from __future__ import annotations

import re
import sys
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Grapheme-to-phonics rules (ordered longest-first for greedy matching)
PHONICS_RULES: list[tuple[str, str, str]] = [
    ("ation", "/eɪʃən/", "Hậu tố danh từ '-ation' (trọng âm rơi ngay trước nó)"),
    ("tion", "/ʃən/", "Tổ hợp 'tion' đọc là /ʃən/ (không đọc 'ti-ơn')"),
    ("sion", "/ʒən/|/ʃən/", "Tổ hợp 'sion' đọc là /ʒən/ (sau nguyên âm) hoặc /ʃən/"),
    ("tial", "/ʃəl/", "Tổ hợp 'tial' đọc là /ʃəl/"),
    ("cial", "/ʃəl/", "Tổ hợp 'cial' đọc là /ʃəl/"),
    ("cious", "/ʃəs/", "Hậu tố '-cious' đọc là /ʃəs/"),
    ("tious", "/ʃəs/", "Hậu tố '-tious' đọc là /ʃəs/"),
    ("ough", "/oʊ/|/uː/|/ɔː/|/ʌf/", "Cụm biến âm kinh điển 'ough' (though, through, thought, tough)"),
    ("augh", "/ɔː/|/æf/", "Cụm 'augh' thường đọc /ɔː/ (caught) hoặc /æf/ (laugh)"),
    ("eigh", "/eɪ/", "Cụm 'eigh' đọc là nguyên âm đôi /eɪ/ (eight, weight)"),
    ("igh", "/aɪ/", "Cụm 'igh' có gh câm, đọc /aɪ/ (high, night)"),
    ("kn", "/n/", "Âm câm 'k' đứng đầu trước 'n' (know, knife)"),
    ("wr", "/r/", "Âm câm 'w' đứng đầu trước 'r' (write, wrong)"),
    ("mb", "/m/", "Âm câm 'b' sau 'm' ở cuối từ (climb, thumb)"),
    ("gn", "/n/", "Âm câm 'g' trước 'n' (sign, design)"),
    ("ph", "/f/", "Chữ ghép 'ph' đọc thành âm /f/ (phone, graph)"),
    ("sh", "/ʃ/", "Chữ ghép 'sh' chu môi đẩy hơi vô thanh /ʃ/"),
    ("ch", "/tʃ/", "Chữ ghép 'ch' bật hơi /tʃ/ (hoặc /k/ trong từ gốc Hy Lạp)"),
    ("th", "/θ/|/ð/", "Chữ ghép 'th' đặt đầu lưỡi giữa hai hàm răng"),
    ("ng", "/ŋ/", "Âm mũi 'ng' gốc lưỡi chạm ngạc mềm /ŋ/"),
    ("wh", "/w/", "Chữ ghép 'wh' tròn môi /w/ (hoặc /h/ trước o)"),
    ("qu", "/kw/", "Tổ hợp 'qu' luôn đọc thành /kw/ (quick, quality)"),
    ("ck", "/k/", "Âm cuối 'ck' đọc gọn là /k/ sau nguyên âm ngắn"),
    ("ee", "/iː/", "Nguyên âm đôi chữ 'ee' kéo dài /iː/"),
    ("ea", "/iː/|/e/", "Cặp nguyên âm 'ea' thường đọc /iː/ (team) hoặc /e/ (bread)"),
    ("oo", "/uː/|/ʊ/", "Cặp 'oo' đọc /uː/ dài (moon) hoặc /ʊ/ ngắn (book)"),
    ("ou", "/aʊ/|/ʌ/", "Cặp 'ou' thường đọc /aʊ/ (house) hoặc /ʌ/ (young)"),
    ("ow", "/aʊ/|/oʊ/", "Cặp 'ow' đọc /aʊ/ (now) hoặc /oʊ/ (snow)"),
    ("ai", "/eɪ/", "Cặp nguyên âm 'ai' đọc /eɪ/ (rain, train)"),
    ("ay", "/eɪ/", "Đuôi 'ay' đọc /eɪ/ (day, stay)"),
    ("oi", "/ɔɪ/", "Cặp 'oi' đọc /ɔɪ/ (coin, voice)"),
    ("oy", "/ɔɪ/", "Đuôi 'oy' đọc /ɔɪ/ (boy, enjoy)"),
    ("au", "/ɔː/", "Cặp 'au' đọc /ɔː/ (cause, author)"),
    ("aw", "/ɔː/", "Cặp 'aw' đọc /ɔː/ (law, draw)"),
    ("ar", "/ɑːr/", "Nguyên âm kết hợp 'r': 'ar' đọc /ɑːr/"),
    ("or", "/ɔːr/", "Nguyên âm kết hợp 'r': 'or' đọc /ɔːr/"),
    ("er", "/ɜːr/|/ər/", "Âm 'er' đọc /ɜːr/ (nhấn) hoặc /ər/ (không nhấn)"),
    ("ir", "/ɜːr/", "Âm 'ir' đọc /ɜːr/ cong lưỡi nhẹ (bird, first)"),
    ("ur", "/ɜːr/", "Âm 'ur' đọc /ɜːr/ (turn, nurse)"),
    ("al", "/ɔːl/|/əl/", "Vần 'al' (all, walk, international)"),
]

_PHONICS_REGEX = re.compile(
    "(" + "|".join(re.escape(p[0]) for p in PHONICS_RULES) + ")",
    flags=re.IGNORECASE,
)
_PHONICS_MAP: dict[str, tuple[str, str]] = {p[0]: (p[1], p[2]) for p in PHONICS_RULES}

_KNOWN_SYLLABLES: dict[str, tuple[list[str], int]] = {
    "international": (["in", "ter", "na", "tion", "al"], 2),
    "pronunciation": (["pro", "nun", "ci", "a", "tion"], 3),
    "vocabulary": (["vo", "cab", "u", "lar", "y"], 1),
    "communication": (["com", "mu", "ni", "ca", "tion"], 3),
    "university": (["u", "ni", "ver", "si", "ty"], 2),
    "infrastructure": (["in", "fra", "struc", "ture"], 0),
    "sustainability": (["sus", "tain", "a", "bil", "i", "ty"], 3),
    "entrepreneur": (["en", "tre", "pre", "neur"], 3),
    "environment": (["en", "vi", "ron", "ment"], 1),
    "technology": (["tech", "nol", "o", "gy"], 1),
    "information": (["in", "for", "ma", "tion"], 2),
    "opportunity": (["op", "por", "tu", "ni", "ty"], 2),
    "accommodation": (["ac", "com", "mo", "da", "tion"], 3),
    "responsibility": (["re", "spon", "si", "bil", "i", "ty"], 3),
    "procurement": (["pro", "cure", "ment"], 1),
    "reimburse": (["re", "im", "burse"], 2),
    "itinerary": (["i", "tin", "er", "ar", "y"], 1),
    "discrepancy": (["dis", "crep", "an", "cy"], 1),
    "beautiful": (["beau", "ti", "ful"], 0),
    "important": (["im", "por", "tant"], 1),
    "different": (["dif", "fer", "ent"], 0),
    "chocolate": (["choc", "o", "late"], 0),
    "comfortable": (["com", "fort", "a", "ble"], 0),
    "vegetable": (["veg", "e", "ta", "ble"], 0),
    "Wednesday": (["Wednes", "day"], 0),
    "wednesday": (["wednes", "day"], 0),
    "february": (["feb", "ru", "ar", "y"], 0),
    "necessary": (["nec", "es", "sar", "y"], 0),
    "business": (["busi", "ness"], 0),
    "language": (["lan", "guage"], 0),
    "example": (["ex", "am", "ple"], 1),
    "knowledge": (["knowl", "edge"], 0),
    "experience": (["ex", "pe", "ri", "ence"], 1),
    "development": (["de", "vel", "op", "ment"], 1),
    "government": (["gov", "ern", "ment"], 0),
    "education": (["ed", "u", "ca", "tion"], 2),
    "organization": (["or", "gan", "i", "za", "tion"], 3),
    "relationship": (["re", "la", "tion", "ship"], 1),
    "particular": (["par", "tic", "u", "lar"], 1),
    "especially": (["es", "pe", "cial", "ly"], 1),
    "determine": (["de", "ter", "mine"], 1),
    "algorithm": (["al", "go", "rithm"], 0),
    "architecture": (["ar", "chi", "tec", "ture"], 0),
    "schedule": (["sched", "ule"], 0),
}

_PREFIXES = (
    "inter", "super", "trans", "under", "over", "anti", "auto", "semi", "multi",
    "pre", "pro", "con", "com", "dis", "mis", "non", "sub", "un", "re", "in", "im", "ex", "de",
)
_SUFFIXES = (
    "ation", "ition", "ution", "ment", "ness", "able", "ible", "tion", "sion",
    "ance", "ence", "ship", "hood", "less", "full", "ious", "eous", "ical",
    "ity", "ive", "ous", "ize", "ise", "ful", "ing", "est", "ism", "ist", "ary", "ory",
)
_ONSETS = {
    "bl", "br", "ch", "cl", "cr", "dr", "dw", "fl", "fr", "gh", "gl", "gr",
    "kn", "ph", "pl", "pr", "qu", "sc", "sh", "sk", "sl", "sm", "sn", "sp",
    "st", "sw", "th", "tr", "tw", "wh", "wr", "sch", "scr", "shr", "spl",
    "spr", "squ", "str", "thr",
}
_VOWELS = set("aeiouy")


def _split_core_syllables(core: str) -> list[str]:
    if not core:
        return []
    n = len(core)
    if n <= 3:
        return [core]

    # Locate vowel clusters (syllable nuclei)
    nuclei: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if core[i] in _VOWELS:
            start = i
            while i < n and core[i] in _VOWELS:
                # Split rare hiatus like 'ia', 'io', 'ua', 'eo' unless standard digraph
                pair = core[i - 1 : i + 1] if i > start else ""
                if i > start and pair in ("ia", "io", "iu", "ua", "uo", "eo"):
                    break
                i += 1
            nuclei.append((start, i))
        else:
            i += 1

    if not nuclei:
        return [core]

    # Drop trailing silent 'e' nucleus if word has >1 nucleus and ends in consonant+'e'
    if len(nuclei) > 1:
        last_s, last_e = nuclei[-1]
        if last_e == n and last_e - last_s == 1 and core[last_s] == "e":
            if last_s >= 2 and core[last_s - 1] not in ("l",) and core[last_s - 2 : last_s] != "bl":
                nuclei.pop()
            elif last_s >= 2 and core[last_s - 1] == "l" and core[last_s - 2] in _VOWELS:
                nuclei.pop()

    if len(nuclei) <= 1:
        return [core]

    cuts: list[int] = [0]
    for idx in range(len(nuclei) - 1):
        c_start = nuclei[idx][1]
        c_end = nuclei[idx + 1][0]
        c_len = c_end - c_start
        if c_len == 0:
            cuts.append(c_start)
        elif c_len == 1:
            cuts.append(c_start)
        elif c_len == 2:
            cluster = core[c_start:c_end].lower()
            if cluster in _ONSETS:
                cuts.append(c_start)
            else:
                cuts.append(c_start + 1)
        else:
            cluster2 = core[c_end - 2 : c_end].lower()
            if cluster2 in _ONSETS:
                cuts.append(c_end - 2)
            else:
                cuts.append(c_start + 1)
    cuts.append(n)

    parts = [core[cuts[k] : cuts[k + 1]] for k in range(len(cuts) - 1)]
    return [p for p in parts if p]


def _estimate_stress_index(syllables: list[str], word_lower: str) -> int:
    n = len(syllables)
    if n <= 1:
        return 0
    if word_lower.endswith(("tion", "sion", "ic", "ics", "ical", "ial", "ian", "ious", "eous")):
        return max(0, n - 2)
    if word_lower.endswith(("ity", "ety", "graphy", "logy", "nomy", "metry")):
        return max(0, n - 3)
    if word_lower.endswith(("ee", "eer", "ese", "ette", "ique", "eur")):
        return n - 1
    if syllables[0].lower() in ("a", "be", "de", "re", "con", "com", "ex", "in", "im", "pro", "pre", "un", "dis"):
        if n == 2:
            return 1
        if n >= 3:
            return 1
    return 0


def syllabify_word(word: str) -> tuple[str, list[str], int]:
    """Return (hyphenated_syllables, syllables_list, primary_stress_index)."""
    clean = re.sub(r"[^A-Za-z]", "", word or "")
    if not clean:
        return (word or "", [word] if word else [], 0)
    low = clean.lower()
    if low in _KNOWN_SYLLABLES:
        syls, stress = _KNOWN_SYLLABLES[low]
        return ("-".join(syls), list(syls), stress)

    if " " in (word or "").strip():
        tokens = [t for t in re.split(r"\s+", word.strip()) if t]
        all_syls: list[str] = []
        for t in tokens:
            _, s_list, _ = syllabify_word(t)
            all_syls.extend(s_list)
        return ("-".join(all_syls), all_syls, 0)

    prefix_parts: list[str] = []
    suffix_parts: list[str] = []
    stem = clean

    for pref in _PREFIXES:
        if len(stem) > len(pref) + 3 and stem.lower().startswith(pref):
            # Ensure stem still starts with a reasonable syllable or vowel/consonant
            prefix_parts.append(stem[: len(pref)])
            stem = stem[len(pref) :]
            break

    for suf in _SUFFIXES:
        if len(stem) > len(suf) + 2 and stem.lower().endswith(suf):
            suffix_parts.insert(0, stem[-len(suf) :])
            stem = stem[: -len(suf)]
            break

    core_syls = _split_core_syllables(stem)
    syls = [*prefix_parts, *core_syls, *suffix_parts]
    if not syls:
        syls = [clean]
    stress = _estimate_stress_index(syls, low)
    return ("-".join(syls), syls, stress)


def build_phonics_breakdown(word: str) -> str:
    """Fast compact phonics annotation string for database storage."""
    clean = re.sub(r"[^A-Za-z\s-]", "", word or "").strip()
    if not clean:
        return ""
    tokens = _PHONICS_REGEX.split(clean)
    out: list[str] = []
    for tok in tokens:
        if not tok:
            continue
        low = tok.lower()
        if low in _PHONICS_MAP:
            snd = _PHONICS_MAP[low][0].split("|")[0]
            out.append(f"[{tok}:{snd}]")
        else:
            out.append(tok)
    joined = " ".join(out)
    # Detect magic-e pattern if word ends with V + C + e
    if re.search(r"[aeiou][^aeiouwxy]e$", clean.lower()) and len(clean) >= 4:
        joined += " (Magic-E)"
    return joined


def quick_syllables_and_phonics(word: str) -> tuple[str, str]:
    """Fast helper used during 261k bulk vocabulary import."""
    syl_str, _, _ = syllabify_word(word)
    phon = build_phonics_breakdown(word)
    return syl_str, phon


def analyze_word_phonics(word: str) -> dict[str, Any]:
    """Full structured breakdown for /api/ipa/breakdown/{word}."""
    clean = (word or "").strip()
    syl_str, syls, stress_idx = syllabify_word(clean)
    phon_str = build_phonics_breakdown(clean)

    chunks: list[dict[str, str]] = []
    pos = 0
    low = clean.lower()
    for m in _PHONICS_REGEX.finditer(low):
        if m.start() > pos:
            plain = clean[pos : m.start()]
            chunks.append(
                {
                    "grapheme": plain,
                    "sound": f"/{plain.lower()}/",
                    "rule_vi": "Âm chữ cái cơ bản",
                    "highlight": False,
                }
            )
        g = clean[m.start() : m.end()]
        snd, rule_vi = _PHONICS_MAP[m.group(0).lower()]
        chunks.append(
            {
                "grapheme": g,
                "sound": snd.split("|")[0],
                "rule_vi": rule_vi,
                "highlight": True,
            }
        )
        pos = m.end()
    if pos < len(clean):
        tail = clean[pos:]
        chunks.append(
            {
                "grapheme": tail,
                "sound": f"/{tail.lower()}/",
                "rule_vi": "Âm chữ cái cơ bản",
                "highlight": False,
            }
        )

    if re.search(r"[aeiou][^aeiouwxy]e$", low) and len(low) >= 4:
        chunks.append(
            {
                "grapheme": "V+C+e",
                "sound": "Long Vowel",
                "rule_vi": "Quy tắc Magic-E: 'e' cuối câm kéo dài nguyên âm đứng trước thành âm tên chữ cái.",
                "highlight": True,
            }
        )

    stressed_display = " · ".join(
        f"ˈ{s.upper()}" if i == stress_idx else s.lower() for i, s in enumerate(syls)
    )

    return {
        "word": clean,
        "syllables": syl_str,
        "syllable_list": syls,
        "syllable_count": len(syls),
        "stress_index": stress_idx,
        "stressed_display": stressed_display,
        "phonics_breakdown": phon_str,
        "chunks": chunks,
    }


def _build_mouth_svg(symbol: str, category: str, tongue_x: int, tongue_y: int, voiced: bool, lip_mode: str = "neutral") -> str:
    """Generate a crisp articulatory sagittal cross-section SVG for an IPA phoneme."""
    accent = "#38BDF8" if category == "monophthong" else ("#A78BFA" if category == "diphthong" else "#34D399")
    lip_rx = 7 if lip_mode == "rounded" else (11 if lip_mode == "spread" else 9)
    lip_ry = 12 if lip_mode == "rounded" else 8
    vocal_wave = (
        '<path d="M58 122 Q64 117 70 122 T82 122" fill="none" stroke="#F43F5E" stroke-width="2.4" stroke-linecap="round"/>'
        '<text x="88" y="126" font-size="9" fill="#FDA4AF" font-family="sans-serif">Rung dây thanh</text>'
        if voiced
        else '<line x1="58" y1="122" x2="82" y2="122" stroke="#64748B" stroke-width="2" stroke-dasharray="3 3"/>'
        '<text x="88" y="126" font-size="9" fill="#94A3B8" font-family="sans-serif">Vô thanh (không rung)</text>'
    )
    # Tongue arch curve anchored around (tongue_x, tongue_y)
    ctrl_x = tongue_x
    ctrl_y = max(34, tongue_y - 18)
    return (
        f'<svg viewBox="0 0 180 140" xmlns="http://www.w3.org/2000/svg" class="w-full h-36 rounded-xl bg-slate-950/60 border border-white/10">'
        # Upper palate & teeth
        '<path d="M28 52 Q36 30 78 26 Q122 24 142 54" fill="none" stroke="#94A3B8" stroke-width="2.5" stroke-linecap="round"/>'
        # Alveolar ridge & upper teeth
        '<rect x="30" y="50" width="7" height="11" rx="2" fill="#E2E8F0"/>'
        # Lower jaw & teeth
        '<path d="M30 88 Q75 104 134 94" fill="none" stroke="#64748B" stroke-width="2"/>'
        '<rect x="32" y="76" width="7" height="10" rx="2" fill="#CBD5E1"/>'
        # Lips indicator
        f'<ellipse cx="20" cy="66" rx="{lip_rx}" ry="{lip_ry}" fill="none" stroke="{accent}" stroke-width="2.2"/>'
        # Tongue body
        f'<path d="M40 84 Q{ctrl_x} {ctrl_y} 126 88" fill="none" stroke="{accent}" stroke-width="4" stroke-linecap="round"/>'
        f'<circle cx="{tongue_x}" cy="{tongue_y}" r="5.5" fill="{accent}" stroke="#0F172A" stroke-width="1.5"/>'
        # Symbol badge
        f'<text x="148" y="28" text-anchor="middle" font-size="18" font-weight="700" fill="{accent}" font-family="monospace">{symbol}</text>'
        f'{vocal_wave}'
        '</svg>'
    )


# Verified BBC Learning English "The Sounds of English" YouTube video IDs for all 44 IPA phonemes
IPA_YOUTUBE_IDS: dict[str, str] = {
    "/iː/": "RZmGzSb-6OM",
    "/ɪ/": "TNFKG0yvDx4",
    "/ʊ/": "eJ7dM_LU9t4",
    "/uː/": "mnKEGLuEzV4",
    "/e/": "hLN1cdSTDo8",
    "/ə/": "wg0P0oYkniE",
    "/ɜː/": "zSJJWHymEPw",
    "/ɔː/": "KHllC40_u1Q",
    "/æ/": "qVhaIHk88a8",
    "/ʌ/": "PZwKFFp7V50",
    "/ɑː/": "uDHMuMQdBNw",
    "/ɒ/": "MAk-XtHsyzM",
    "/ɪə/": "vC0h4S0YPJc",
    "/eɪ/": "5FMPlqlFt9g",
    "/ʊə/": "nHSqluHrD-U",
    "/ɔɪ/": "lFRrEI85IcM",
    "/əʊ/": "r1BRCG0P9C8",
    "/eə/": "0J7-5maJJIk",
    "/aɪ/": "Hb8COxAtl14",
    "/aʊ/": "9WDnVMQIaTs",
    "/p/": "AZRREr7DqqM",
    "/b/": "yP7aCKO6bTE",
    "/t/": "0T1QYByMxrs",
    "/d/": "qA5ZYC89oso",
    "/tʃ/": "PykxZ5kkrjs",
    "/dʒ/": "0IeQmGdo7gQ",
    "/k/": "d1jyIpAmLe8",
    "/g/": "9eAqj9EfeK0",
    "/f/": "vE12RFyH-hY",
    "/v/": "mO04G0v5a_c",
    "/θ/": "b4Aj3k65HSo",
    "/ð/": "tu1t3Fn5Lw8",
    "/s/": "QtH3vRXmvvo",
    "/z/": "o1ZvmX80t7Q",
    "/ʃ/": "NF92RdZC6wE",
    "/ʒ/": "bTxeAiBF61I",
    "/m/": "0Te4Us8Tsv8",
    "/n/": "qkgucMjv4T0",
    "/ŋ/": "rgWse3tloTw",
    "/h/": "DM_gN6imoC8",
    "/l/": "CwWLgmMk0Z0",
    "/r/": "Lxuo14hjP_8",
    "/w/": "HzhPB1hXG-o",
    "/j/": "_Fi9E6Yw-qg",
}


def get_44_ipa_phonemes() -> list[dict[str, Any]]:
    """Complete 44-sound British/General English IPA dataset (12 Monophthongs, 8 Diphthongs, 24 Consonants)."""
    raw: list[tuple[str, str, str, int, int, bool, str, str, list[str], list[list[str]], list[str]]] = [
        # --- 12 MONOPHTHONGS ---
        ("/iː/", "monophthong", "Nguyên âm dài iː (Cười dài)", 64, 44, True, "spread",
         "Khóe miệng kéo ngang như mỉm cười, đầu lưỡi nâng cao sát ngạc cứng, giữ âm dài và căng.",
         ["ee (see)", "ea (eat)", "ie (piece)", "e_e (these)"], [["sheep", "ship"], ["seat", "sit"], ["leave", "live"]],
         ["sheep", "meet", "teacher", "believe"]),
        ("/ɪ/", "monophthong", "Nguyên âm ngắn ɪ (Thả lỏng)", 72, 52, True, "neutral",
         "Môi và lưỡi thả lỏng hoàn toàn, hạ lưỡi thấp hơn /iː/, phát âm gọn và dứt khoát.",
         ["i (sit)", "y (gym)", "ui (build)", "e (pretty)"], [["ship", "sheep"], ["bit", "beat"], ["live", "leave"]],
         ["ship", "sit", "busy", "system"]),
        ("/ʊ/", "monophthong", "Nguyên âm ngắn ʊ (U ngắn thả lỏng)", 108, 52, True, "rounded",
         "Môi hơi chu nhẹ nhưng không căng, gốc lưỡi nâng vừa phải về phía sau, phát âm nhanh.",
         ["oo (book)", "u (put)", "oul (could)"], [["pull", "pool"], ["full", "fool"], ["look", "Luke"]],
         ["book", "good", "put", "could"]),
        ("/uː/", "monophthong", "Nguyên âm dài uː (U dài tròn môi)", 118, 42, True, "rounded",
         "Chu tròn môi rõ rệt như thổi sáo, gốc lưỡi nâng cao sát ngạc mềm, giữ hơi dài.",
         ["oo (moon)", "ue (blue)", "ew (new)", "ou (group)"], [["pool", "pull"], ["fool", "full"], ["suit", "soot"]],
         ["moon", "food", "blue", "through"]),
        ("/e/", "monophthong", "Nguyên âm ngắn e (E mở vừa)", 66, 62, True, "spread",
         "Miệng mở vừa, đầu lưỡi chạm nhẹ răng dưới, đọc gọn hơn chữ 'e' tiếng Việt một chút.",
         ["e (bed)", "ea (head)", "ai (said)"], [["pen", "pan"], ["men", "man"], ["bed", "bad"]],
         ["bed", "head", "friend", "many"]),
        ("/ə/", "monophthong", "Âm Schwa ə (Âm lười không nhấn)", 88, 66, True, "neutral",
         "Âm phổ biến nhất tiếng Anh! Môi lưỡi hoàn toàn thư giãn, phát âm cực nhẹ như 'ơ' lướt.",
         ["a (about)", "e (taken)", "o (today)", "er (teacher)"], [["affect", "effect"], ["carrot", "caret"]],
         ["about", "teacher", "banana", "support"]),
        ("/ɜː/", "monophthong", "Nguyên âm dài ɜː (Ơ dài căng lưỡi)", 88, 62, True, "neutral",
         "Môi mở vừa tự nhiên, thân lưỡi nâng giữa khoang miệng (US hơi cong đầu lưỡi), kéo dài âm.",
         ["ir (bird)", "ur (turn)", "er (her)", "wor (work)"], [["bird", "bed"], ["walk", "work"], ["burn", "born"]],
         ["bird", "work", "learn", "journey"]),
        ("/ɔː/", "monophthong", "Nguyên âm dài ɔː (O tròn môi dài)", 114, 62, True, "rounded",
         "Khẩu hình tròn vừa, gốc lưỡi hạ thấp về sau, giữ âm sâu và dài.",
         ["or (for)", "aw (saw)", "au (cause)", "al (talk)", "augh (caught)"], [["caught", "cot"], ["port", "pot"], ["short", "shot"]],
         ["door", "thought", "water", "law"]),
        ("/æ/", "monophthong", "Nguyên âm bẹt æ (A-E mở rộng)", 68, 78, True, "spread",
         "Hạ hàm dưới sâu, kéo nhẹ khóe miệng sang hai bên, lưỡi nằm thấp sát sàn miệng.",
         ["a (cat, black, plan)"], [["bad", "bed"], ["man", "men"], ["hat", "heart"]],
         ["cat", "apple", "camera", "academic"]),
        ("/ʌ/", "monophthong", "Nguyên âm ngắn ʌ (Âm Á ngắn)", 92, 74, True, "neutral",
         "Miệng mở tự nhiên, lưỡi đặt ở giữa thấp, bật âm ngắn gọn giữa 'ă' và 'ơ'.",
         ["u (cup)", "o (love)", "ou (young)", "oo (blood)"], [["cut", "cat"], ["luck", "lock"], ["cup", "cap"]],
         ["cup", "love", "country", "enough"]),
        ("/ɑː/", "monophthong", "Nguyên âm dài ɑː (A sâu mở hàm)", 110, 82, True, "neutral",
         "Mở rộng hàm dưới như khi bác sĩ khám họng, lưỡi hạ thấp ra sau, kéo dài âm.",
         ["ar (car)", "a (father)", "al (calm)", "ear (heart)"], [["heart", "hat"], ["cart", "cut"], ["calm", "come"]],
         ["car", "father", "heart", "example"]),
        ("/ɒ/", "monophthong", "Nguyên âm ngắn ɒ (O ngắn Anh-Anh)", 114, 78, True, "rounded",
         "Môi hơi tròn nhẹ, hàm dưới hạ xuống, phát âm 'o' rất ngắn và gọn.",
         ["o (hot)", "a (what, watch)", "au (because)"], [["cot", "caught"], ["not", "naught"], ["box", "books"]],
         ["hot", "clock", "watch", "possible"]),

        # --- 8 DIPHTHONGS ---
        ("/ɪə/", "diphthong", "Nguyên âm đôi ɪə (I-ơ)", 74, 54, True, "neutral",
         "Bắt đầu ở vị trí âm ngắn /ɪ/ rồi trượt nhẹ lưỡi về âm lười /ə/ ở giữa miệng.",
         ["ear (near)", "eer (beer)", "ere (here)", "ier (pier)"], [["beer", "bear"], ["here", "hair"], ["fear", "fair"]],
         ["near", "here", "career", "idea"]),
        ("/eɪ/", "diphthong", "Nguyên âm đôi eɪ (Ê-i)", 70, 58, True, "spread",
         "Bắt đầu từ âm /e/ rõ rồi khép nhẹ hàm nâng lưỡi về /ɪ/ (không đọc thành 'ây' cứng).",
         ["a_e (make)", "ai (rain)", "ay (day)", "eigh (eight)"], [["late", "let"], ["pain", "pen"], ["mate", "mat"]],
         ["make", "rain", "eight", "education"]),
        ("/ʊə/", "diphthong", "Nguyên âm đôi ʊə (U-ơ)", 106, 54, True, "rounded",
         "Môi tròn nhẹ ở âm /ʊ/ rồi thả lỏng mở dần về âm trung tâm /ə/.",
         ["oor (poor)", "our (tour)", "ure (pure)"], [["tour", "tore"], ["poor", "pour"]],
         ["tour", "pure", "cure", "secure"]),
        ("/ɔɪ/", "diphthong", "Nguyên âm đôi ɔɪ (O-i)", 108, 60, True, "rounded",
         "Tròn môi bắt đầu ở /ɔː/ rồi kéo nhanh khóe miệng sang /ɪ/.",
         ["oi (coin)", "oy (boy)"], [["boy", "buy"], ["oil", "all"], ["voice", "vice"]],
         ["boy", "coin", "choice", "enjoy"]),
        ("/əʊ/", "diphthong", "Nguyên âm đôi əʊ (Ơ-u)", 94, 62, True, "rounded",
         "Bắt đầu thư giãn ở /ə/ (hoặc /o/ trong US /oʊ/) rồi chu tròn môi dần về /ʊ/.",
         ["o_e (home)", "oa (boat)", "ow (know)", "oe (toe)"], [["coat", "caught"], ["low", "law"], ["so", "saw"]],
         ["home", "boat", "know", "although"]),
        ("/eə/", "diphthong", "Nguyên âm đôi eə (E-ơ)", 72, 66, True, "neutral",
         "Mở miệng ở /e/ sau đó thả lỏng hàm và lưỡi trượt về âm lười /ə/.",
         ["air (hair)", "are (care)", "ear (wear)", "ere (there)"], [["hair", "here"], ["bear", "beer"], ["fair", "fear"]],
         ["hair", "care", "where", "compare"]),
        ("/aɪ/", "diphthong", "Nguyên âm đôi aɪ (A-i)", 88, 72, True, "neutral",
         "Mở hàm rộng ở âm /a/ rồi khép hàm nhanh nâng lưỡi về /ɪ/.",
         ["i_e (time)", "igh (high)", "y (sky)", "ie (tie)"], [["bike", "back"], ["fine", "fun"], ["buy", "boy"]],
         ["time", "high", "fly", "library"]),
        ("/aʊ/", "diphthong", "Nguyên âm đôi aʊ (A-u)", 92, 74, True, "rounded",
         "Mở rộng miệng ở /a/ sau đó chu tròn môi dần lên âm /ʊ/.",
         ["ou (house)", "ow (now)"], [["town", "tone"], ["loud", "load"], ["now", "no"]],
         ["house", "now", "about", "mountain"]),

        # --- 24 CONSONANTS ---
        ("/p/", "consonant", "Âm môi bật vô thanh /p/", 26, 66, False, "neutral",
         "Mím chặt hai môi, nén hơi trong khoang miệng rồi bật mạnh ra ngoài; KHÔNG rung cổ họng.",
         ["p (pen)", "pp (happy)"], [["pat", "bat"], ["pear", "bear"], ["cap", "cab"]],
         ["pen", "happy", "paper", "stop"]),
        ("/b/", "consonant", "Âm môi bật hữu thanh /b/", 26, 66, True, "neutral",
         "Khẩu hình giống /p/ nhưng cổ họng rung mạnh khi bật môi, ít hơi bật hơn /p/.",
         ["b (bad)", "bb (rubber)"], [["bat", "pat"], ["back", "pack"], ["robe", "rope"]],
         ["book", "rubber", "about", "job"]),
        ("/t/", "consonant", "Âm đầu lưỡi bật vô thanh /t/", 42, 50, False, "neutral",
         "Đầu lưỡi ấn vào gờ lợi trên (sau răng cửa), nén hơi rồi bật dứt khoát; không rung cổ.",
         ["t (tea)", "tt (better)", "ed (worked)"], [["tie", "die"], ["coat", "code"], ["cart", "card"]],
         ["tea", "better", "worked", "student"]),
        ("/d/", "consonant", "Âm đầu lưỡi bật hữu thanh /d/", 42, 50, True, "neutral",
         "Vị trí giống /t/ nhưng rung dây thanh quản rõ rệt khi thả lưỡi.",
         ["d (day)", "dd (ladder)", "ed (played)"], [["die", "tie"], ["bed", "bet"], ["ride", "right"]],
         ["day", "ladder", "played", "decide"]),
        ("/tʃ/", "consonant", "Âm tắc-xát vô thanh /tʃ/", 54, 48, False, "rounded",
         "Hơi chu môi, mặt lưỡi trước chạm ngạc cứng rồi bật hơi xì gọn như 'ch' mạnh.",
         ["ch (chair)", "tch (watch)", "tu (nature)"], [["cheap", "jeep"], ["chin", "gin"], ["batch", "badge"]],
         ["chair", "watch", "nature", "teacher"]),
        ("/dʒ/", "consonant", "Âm tắc-xát hữu thanh /dʒ/", 54, 48, True, "rounded",
         "Chu môi giống /tʃ/ nhưng rung thanh quản mạnh tạo âm đục chắc.",
         ["j (job)", "g (gem)", "dge (bridge)", "du (gradual)"], [["jeep", "cheap"], ["gin", "chin"], ["age", "aitch"]],
         ["job", "bridge", "general", "language"]),
        ("/k/", "consonant", "Âm ngạc mềm bật vô thanh /k/", 110, 48, False, "neutral",
         "Gốc lưỡi nâng chạm ngạc mềm, chặn hơi rồi bật ra không rung cổ.",
         ["k (key)", "c (cat)", "ck (back)", "ch (school)", "qu (/kw/)"], [["coat", "goat"], ["back", "bag"], ["came", "game"]],
         ["key", "cat", "school", "technique"]),
        ("/g/", "consonant", "Âm ngạc mềm bật hữu thanh /g/", 110, 48, True, "neutral",
         "Gốc lưỡi chạm ngạc mềm như /k/ nhưng bật ra kèm rung thanh quản.",
         ["g (go)", "gg (egg)", "gh (ghost)", "gu (guide)"], [["goat", "coat"], ["bag", "back"], ["gold", "cold"]],
         ["go", "egg", "guide", "program"]),
        ("/f/", "consonant", "Âm răng-môi xát vô thanh /f/", 30, 68, False, "neutral",
         "Răng cửa trên chạm nhẹ vào lòng môi dưới, thổi luồng hơi ma sát đều, không rung cổ.",
         ["f (fan)", "ff (coffee)", "ph (phone)", "gh (laugh)"], [["fan", "van"], ["leaf", "leave"], ["fine", "vine"]],
         ["fan", "coffee", "phone", "enough"]),
        ("/v/", "consonant", "Âm răng-môi xát hữu thanh /v/", 30, 68, True, "neutral",
         "Răng trên chạm nhẹ môi dưới y hệt /f/, thổi hơi đồng thời làm rung môi và cổ họng.",
         ["v (van)", "f (of)"], [["van", "fan"], ["leave", "leaf"], ["very", "berry"]],
         ["van", "voice", "seven", "improve"]),
        ("/θ/", "consonant", "Âm thè lưỡi vô thanh /θ/", 34, 62, False, "neutral",
         "Đặt nhẹ đầu lưỡi thò ra giữa hai hàm răng trên-dưới, thổi gió êm không rung cổ (KHÔNG đọc thành 'thờ').",
         ["th (think, both, healthy)"], [["think", "sink"], ["three", "tree"], ["bath", "bat"]],
         ["think", "three", "month", "author"]),
        ("/ð/", "consonant", "Âm thè lưỡi hữu thanh /ð/", 34, 62, True, "neutral",
         "Đặt đầu lưỡi giữa hai hàm răng như /θ/ nhưng giữ cổ họng rung khi đẩy hơi (KHÔNG đọc 'đờ/zờ').",
         ["th (this, that, mother, breathe)"], [["they", "day"], ["then", "zen"], ["breathe", "breeze"]],
         ["this", "mother", "weather", "although"]),
        ("/s/", "consonant", "Âm xát lợi vô thanh /s/", 46, 56, False, "spread",
         "Hai hàm răng khép hờ, đầu lưỡi gần chạm lợi trên, thổi luồng gió sắc bén 'xì' không rung cổ.",
         ["s (sun)", "ss (class)", "c (city)", "sc (science)"], [["sip", "zip"], ["rice", "rise"], ["bus", "buzz"]],
         ["sun", "city", "science", "process"]),
        ("/z/", "consonant", "Âm xát lợi hữu thanh /z/", 46, 56, True, "spread",
         "Khẩu hình giống hệt /s/ nhưng rung dây thanh liên tục như tiếng ong kêu.",
         ["z (zoo)", "zz (buzz)", "s (is, roses)", "x (exam)"], [["zoo", "sue"], ["prize", "price"], ["eyes", "ice"]],
         ["zoo", "music", "always", "organize"]),
        ("/ʃ/", "consonant", "Âm chu môi xì vô thanh /ʃ/", 58, 50, False, "rounded",
         "Chu tròn môi rõ về phía trước, nâng mặt lưỡi gần ngạc, đẩy luồng hơi êm như 'suỵt!'.",
         ["sh (she)", "ti (nation)", "ci (special)", "ss (pressure)", "ch (machine)"], [["she", "see"], ["shoe", "sue"], ["crash", "class"]],
         ["she", "nation", "special", "machine"]),
        ("/ʒ/", "consonant", "Âm chu môi xì hữu thanh /ʒ/", 58, 50, True, "rounded",
         "Chu môi giống /ʃ/ nhưng rung thanh quản tạo âm mềm ấm (thường nằm giữa từ).",
         ["si (vision, decision)", "su (measure, pleasure)", "ge (garage)"], [["vision", "fission"], ["measure", "mesher"]],
         ["vision", "measure", "decision", "usually"]),
        ("/m/", "consonant", "Âm mũi hai môi /m/", 26, 66, True, "neutral",
         "Khép kín hai môi tự nhiên và đẩy luồng hơi rung qua khoang mũi.",
         ["m (man)", "mm (summer)", "mb (climb)", "mn (autumn)"], [["mad", "bad"], ["sum", "sun"], ["mice", "nice"]],
         ["man", "summer", "climb", "autumn"]),
        ("/n/", "consonant", "Âm mũi đầu lưỡi /n/", 44, 50, True, "neutral",
         "Đầu lưỡi áp sát gờ lợi trên chặn đường miệng, đẩy âm rung qua mũi.",
         ["n (no)", "nn (funny)", "kn (know)", "gn (sign)"], [["no", "know"], ["sun", "sung"], ["thin", "thing"]],
         ["no", "know", "design", "channel"]),
        ("/ŋ/", "consonant", "Âm mũi ngạc mềm /ŋ/", 112, 48, True, "neutral",
         "Gốc lưỡi nâng chạm ngạc mềm (vị trí của /g/) nhưng đẩy toàn bộ âm vang qua mũi.",
         ["ng (sing)", "n+k (think)", "n+c (uncle)"], [["sing", "sin"], ["wing", "win"], ["bang", "ban"]],
         ["sing", "English", "think", "morning"]),
        ("/h/", "consonant", "Âm xát thanh hầu /h/", 124, 92, False, "neutral",
         "Miệng mở chuẩn bị cho nguyên âm kế tiếp, đẩy luồng hơi nhẹ từ cổ họng ra ngoài.",
         ["h (hat)", "wh (who, whole)"], [["hat", "at"], ["heat", "eat"], ["hold", "old"]],
         ["hat", "behind", "who", "history"]),
        ("/l/", "consonant", "Âm bên đầu lưỡi /l/", 44, 48, True, "neutral",
         "Đầu lưỡi chạm chắc gờ lợi trên để hơi thoát ra hai bên rìa lưỡi (Dark L cuối từ nâng nhẹ gốc lưỡi).",
         ["l (leg)", "ll (bell)", "le (table)"], [["light", "right"], ["bell", "bear"], ["fly", "fry"]],
         ["light", "bell", "table", "vocabulary"]),
        ("/r/", "consonant", "Âm tiếp cận cong lưỡi /r/", 66, 52, True, "rounded",
         "Đầu lưỡi uốn nhẹ lên sau gờ lợi KHÔNG chạm vòm miệng, môi hơi chu nhẹ (khác 'r' rung tiếng Việt).",
         ["r (red)", "rr (sorry)", "wr (write)", "rh (rhythm)"], [["right", "light"], ["road", "load"], ["pray", "play"]],
         ["red", "write", "sorry", "environment"]),
        ("/w/", "consonant", "Bán nguyên âm tròn môi /w/", 24, 64, True, "rounded",
         "Chu tròn môi nhỏ như sắp đọc /uː/ rồi mở nhanh sang nguyên âm sau.",
         ["w (we)", "wh (what)", "qu (quick)", "o (one)"], [["west", "vest"], ["wine", "vine"], ["wet", "vet"]],
         ["we", "what", "quick", "language"]),
        ("/j/", "consonant", "Bán nguyên âm ngạc cứng /j/", 66, 46, True, "spread",
         "Nâng phần giữa lưỡi sát ngạc cứng như /iː/ rồi trượt nhanh sang nguyên âm kế tiếp (giống âm 'd/gi' mềm).",
         ["y (yes)", "u (use, university)", "ew (few)"], [["yes", "jess"], ["yet", "jet"], ["year", "ear"]],
         ["yes", "use", "student", "million"]),
    ]

    result: list[dict[str, Any]] = []
    for symbol, ptype, name_vi, tx, ty, voiced, lip, guide_vi, patterns, pairs, examples in raw:
        result.append(
            {
                "symbol": symbol,
                "type": ptype,
                "name_vi": name_vi,
                "mouth_diagram_svg": _build_mouth_svg(symbol, ptype, tx, ty, voiced, lip),
                "tongue_lip_guide_vi": guide_vi,
                "spelling_patterns": patterns,
                "minimal_pairs": pairs,
                "example_words": examples,
                "youtube_video_id": IPA_YOUTUBE_IDS.get(symbol, "QxQUapA-2w4"),
            }
        )
    return result
