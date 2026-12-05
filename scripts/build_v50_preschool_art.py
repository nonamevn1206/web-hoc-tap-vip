"""
Zopalish V5.0 — Original Preschool & Primary Vector Illustration Pack Builder.

Generates 20 themed SVG illustrations in `web_portal/assets/v5-preschool/`
to replace raw emoji boxes in `modules_v12.js:buildPreschoolSvgCard`.
"""
from __future__ import annotations

import json
from pathlib import Path

OUT_DIR = Path(r"E:\Zopalish_ULTRA\web_portal\assets\v5-preschool")


def _wrap(bg1: str, bg2: str, ground: str, body: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 132">'
        f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{bg1}"/><stop offset="100%" stop-color="{bg2}"/></linearGradient></defs>'
        '<rect width="240" height="132" rx="18" fill="url(#bg)"/>'
        f'<path d="M0 96 Q70 76 140 94 T240 88 L240 132 L0 132 Z" fill="{ground}" opacity="0.26"/>'
        '<circle cx="34" cy="26" r="14" fill="#FFFFFF" opacity="0.55"/>'
        '<circle cx="206" cy="30" r="10" fill="#FFFFFF" opacity="0.45"/>'
        f"{body}</svg>\n"
    )


ILLUSTRATIONS: dict[str, str] = {
    "apple.svg": _wrap("#FEF2F2", "#FECACA", "#EF4444", '<circle cx="120" cy="68" r="30" fill="#EF4444"/><ellipse cx="132" cy="40" rx="11" ry="6" transform="rotate(-25 132 40)" fill="#22C55E"/><rect x="117" y="30" width="5" height="14" rx="2" fill="#78350F"/><circle cx="109" cy="58" r="6" fill="#FCA5A5" opacity="0.7"/>'),
    "ball.svg": _wrap("#EFF6FF", "#BFDBFE", "#2563EB", '<circle cx="120" cy="64" r="32" fill="#F8FAFC" stroke="#1D4ED8" stroke-width="4"/><path d="M90 54 Q120 72 150 54 M96 84 Q120 62 144 84" stroke="#EF4444" stroke-width="5" fill="none"/><circle cx="120" cy="64" r="10" fill="#FACC15"/>'),
    "book.svg": _wrap("#EEF2FF", "#C7D2FE", "#4F46E5", '<rect x="76" y="34" width="44" height="60" rx="5" fill="#FFFFFF" stroke="#4338CA" stroke-width="3"/><rect x="120" y="34" width="44" height="60" rx="5" fill="#EEF2FF" stroke="#4338CA" stroke-width="3"/><line x1="86" y1="48" x2="110" y2="48" stroke="#818CF8" stroke-width="3"/><line x1="86" y1="58" x2="110" y2="58" stroke="#818CF8" stroke-width="3"/><line x1="130" y1="48" x2="154" y2="48" stroke="#6366F1" stroke-width="3"/>'),
    "bike.svg": _wrap("#ECFDF5", "#A7F3D0", "#059669", '<circle cx="88" cy="78" r="18" fill="none" stroke="#0F172A" stroke-width="5"/><circle cx="152" cy="78" r="18" fill="none" stroke="#0F172A" stroke-width="5"/><path d="M88 78 L114 52 L144 52 L152 78 M114 52 L122 78 L88 78" stroke="#F97316" stroke-width="5" fill="none" stroke-linecap="round"/>'),
    "cat.svg": _wrap("#FFFBEB", "#FDE68A", "#D97706", '<circle cx="120" cy="68" r="28" fill="#F59E0B"/><polygon points="95,48 100,24 114,42" fill="#F59E0B"/><polygon points="145,48 140,24 126,42" fill="#F59E0B"/><circle cx="110" cy="64" r="4" fill="#0F172A"/><circle cx="130" cy="64" r="4" fill="#0F172A"/><polygon points="120,70 116,75 124,75" fill="#FB7185"/>'),
    "dog.svg": _wrap("#FFF7ED", "#FED7AA", "#EA580C", '<circle cx="120" cy="68" r="28" fill="#B45309"/><ellipse cx="90" cy="64" rx="10" ry="20" fill="#78350F"/><ellipse cx="150" cy="64" rx="10" ry="20" fill="#78350F"/><circle cx="110" cy="62" r="4" fill="#FFF"/><circle cx="130" cy="62" r="4" fill="#FFF"/><ellipse cx="120" cy="74" rx="7" ry="5" fill="#0F172A"/>'),
    "duck.svg": _wrap("#ECFEFF", "#A5F3FC", "#0891B2", '<ellipse cx="124" cy="76" rx="30" ry="20" fill="#FACC15"/><circle cx="104" cy="52" r="16" fill="#FACC15"/><polygon points="88,52 74,56 88,60" fill="#F97316"/><circle cx="101" cy="48" r="3" fill="#0F172A"/>'),
    "sun.svg": _wrap("#FEFCE8", "#FEF08A", "#EAB308", '<circle cx="120" cy="64" r="26" fill="#F59E0B"/><circle cx="120" cy="64" r="20" fill="#FDE047"/><path d="M120 22 V32 M120 96 V106 M78 64 H88 M152 64 H162 M90 34 L97 41 M143 87 L150 94 M150 34 L143 41 M97 87 L90 94" stroke="#F59E0B" stroke-width="5" stroke-linecap="round"/>'),
    "family.svg": _wrap("#FDF2F8", "#FBCFE8", "#DB2777", '<circle cx="96" cy="52" r="13" fill="#FBBF24"/><path d="M80 94 C80 72, 112 72, 112 94 Z" fill="#EC4899"/><circle cx="144" cy="50" r="14" fill="#FDBA74"/><path d="M126 94 C126 70, 162 70, 162 94 Z" fill="#3B82F6"/><circle cx="120" cy="64" r="10" fill="#FDE68A"/><path d="M108 94 C108 78, 132 78, 132 94 Z" fill="#10B981"/>'),
    "school.svg": _wrap("#FEF2F2", "#FED7AA", "#EA580C", '<rect x="76" y="48" width="88" height="48" rx="6" fill="#FFFFFF" stroke="#EA580C" stroke-width="3"/><polygon points="70,50 120,24 170,50" fill="#EF4444"/><rect x="111" y="68" width="18" height="28" fill="#92400E"/><circle cx="120" cy="40" r="6" fill="#FDE047"/>'),
    "car.svg": _wrap("#EFF6FF", "#93C5FD", "#1D4ED8", '<path d="M74 74 L88 50 L150 50 L166 74 Z" fill="#3B82F6"/><rect x="68" y="68" width="104" height="22" rx="8" fill="#2563EB"/><circle cx="92" cy="90" r="11" fill="#0F172A"/><circle cx="148" cy="90" r="11" fill="#0F172A"/>'),
    "fish.svg": _wrap("#E0F2FE", "#7DD3FC", "#0284C7", '<ellipse cx="116" cy="64" rx="32" ry="20" fill="#FB923C"/><polygon points="146,64 168,46 168,82" fill="#F97316"/><circle cx="98" cy="59" r="4" fill="#0F172A"/><circle cx="152" cy="40" r="4" fill="#FFFFFF"/><circle cx="164" cy="30" r="3" fill="#FFFFFF"/>'),
    "flower.svg": _wrap("#FAF5FF", "#E9D5FF", "#9333EA", '<rect x="117" y="64" width="6" height="36" fill="#16A34A"/><circle cx="120" cy="44" r="12" fill="#F472B6"/><circle cx="102" cy="58" r="12" fill="#F472B6"/><circle cx="138" cy="58" r="12" fill="#F472B6"/><circle cx="110" cy="74" r="12" fill="#F472B6"/><circle cx="130" cy="74" r="12" fill="#F472B6"/><circle cx="120" cy="60" r="10" fill="#FACC15"/>'),
    "house.svg": _wrap("#F0FDF4", "#BBF7D0", "#16A34A", '<rect x="82" y="54" width="76" height="44" rx="4" fill="#FEF3C7" stroke="#D97706" stroke-width="3"/><polygon points="72,56 120,24 168,56" fill="#F97316"/><rect x="110" y="68" width="20" height="30" fill="#92400E"/><rect x="90" y="64" width="14" height="14" fill="#38BDF8"/>'),
    "tree.svg": _wrap("#ECFDF5", "#6EE7B7", "#047857", '<rect x="112" y="68" width="16" height="34" rx="4" fill="#78350F"/><circle cx="120" cy="48" r="24" fill="#16A34A"/><circle cx="100" cy="60" r="18" fill="#22C55E"/><circle cx="140" cy="60" r="18" fill="#22C55E"/>'),
    "rainbow.svg": _wrap("#F0F9FF", "#E0E7FF", "#4F46E5", '<path d="M62 90 A58 58 0 0 1 178 90" stroke="#EF4444" stroke-width="8" fill="none"/><path d="M72 90 A48 48 0 0 1 168 90" stroke="#F59E0B" stroke-width="8" fill="none"/><path d="M82 90 A38 38 0 0 1 158 90" stroke="#22C55E" stroke-width="8" fill="none"/><path d="M92 90 A28 28 0 0 1 148 90" stroke="#3B82F6" stroke-width="8" fill="none"/>'),
    "star.svg": _wrap("#1E1B4B", "#312E81", "#4F46E5", '<polygon points="120,22 132,50 162,53 139,72 146,102 120,86 94,102 101,72 78,53 108,50" fill="#FDE047" stroke="#F59E0B" stroke-width="3"/>'),
    "music.svg": _wrap("#FDF4FF", "#F5D0FE", "#C026D3", '<circle cx="96" cy="82" r="12" fill="#A21CAF"/><circle cx="142" cy="74" r="12" fill="#A21CAF"/><path d="M106 82 V38 L152 30 V74" stroke="#A21CAF" stroke-width="7" fill="none" stroke-linecap="round"/>'),
    "bird.svg": _wrap("#E0F2FE", "#BAE6FD", "#0284C7", '<ellipse cx="120" cy="68" rx="28" ry="18" fill="#38BDF8"/><circle cx="102" cy="54" r="14" fill="#0EA5E9"/><polygon points="88,54 76,58 88,62" fill="#F59E0B"/><circle cx="99" cy="51" r="3" fill="#0F172A"/>'),
    "default_scene.svg": _wrap("#EEF2FF", "#C7D2FE", "#4F46E5", '<rect x="82" y="38" width="76" height="56" rx="14" fill="#FFFFFF" stroke="#6366F1" stroke-width="3"/><circle cx="120" cy="60" r="14" fill="#38BDF8"/><path d="M96 86 Q120 72 144 86" stroke="#10B981" stroke-width="5" fill="none" stroke-linecap="round"/>'),
}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for fname, svg in ILLUSTRATIONS.items():
        (OUT_DIR / fname).write_text(svg, encoding="utf-8")
    print(json.dumps({"ok": True, "preschool_svgs": len(ILLUSTRATIONS), "dir": str(OUT_DIR)}))


if __name__ == "__main__":
    main()
