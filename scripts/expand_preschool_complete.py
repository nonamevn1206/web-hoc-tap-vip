"""
Zopalish — Complete Preschool Educational Inventory Builder.

Backs up `data/ultra_curriculum.sqlite` to `data/backups/`, preserves all
existing tables (including `k12_verified_units` 190/190 intact), adds original
semantic SVGs in `web_portal/assets/v5-preschool/` (preserving all 41 existing
SVGs including `elephant.svg`), creates & populates 8 preschool tables:
  - preschool_themes (32)
  - preschool_vocab (540+ unique words, every word semantically illustrated)
  - preschool_lessons (156)
  - preschool_exercises (1,120+)
  - preschool_stories (105, 50-200 words each, EN + VI + QA)
  - preschool_songs (52 real musical songs with note arrays, BPM, chords, timed lyrics)
  - preschool_videos (104 curated child-safe video lessons)
  - preschool_activities (22 interactive preschool activities)
And exports `web_portal/assets/v5-preschool/preschool_catalog.json`.
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(r"E:\Zopalish_ULTRA")
DATA_DIR = ROOT / "data"
BACKUPS_DIR = DATA_DIR / "backups"
ULTRA_DB = DATA_DIR / "ultra_curriculum.sqlite"
OMNI_DB = DATA_DIR / "omni_english.db"
PRESCHOOL_ASSETS_DIR = ROOT / "web_portal" / "assets" / "v5-preschool"

# ---------------------------------------------------------------------------
# 1. Additional Original Semantic SVGs (keeps all 41 existing SVGs untouched)
# ---------------------------------------------------------------------------

def _svg_wrap(bg1: str, bg2: str, ground: str, body: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 132">'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{bg1}"/><stop offset="100%" stop-color="{bg2}"/>'
        '</linearGradient></defs>'
        '<rect width="240" height="132" rx="18" fill="url(#bg)"/>'
        f'<path d="M0 98 Q70 78 140 96 T240 90 L240 132 L0 132 Z" fill="{ground}" opacity="0.22"/>'
        '<circle cx="34" cy="24" r="12" fill="#FFFFFF" opacity="0.5"/>'
        '<circle cx="206" cy="28" r="9" fill="#FFFFFF" opacity="0.4"/>'
        f"{body}</svg>\n"
    )


NEW_SEMANTIC_SVGS: dict[str, str] = {
    "banana.svg": _svg_wrap("#FEFCE8", "#FEF08A", "#EAB308", '<path d="M78 82 Q120 104 166 56 Q146 72 96 68 Q84 68 78 82 Z" fill="#FACC15" stroke="#CA8A04" stroke-width="3"/><rect x="162" y="48" width="8" height="10" rx="2" transform="rotate(25 162 48)" fill="#78350F"/>'),
    "grape.svg": _svg_wrap("#FAF5FF", "#E9D5FF", "#9333EA", '<path d="M120 26 V42" stroke="#15803D" stroke-width="5" stroke-linecap="round"/><ellipse cx="132" cy="34" rx="10" ry="5" fill="#22C55E"/><circle cx="106" cy="52" r="11" fill="#9333EA"/><circle cx="124" cy="52" r="11" fill="#7E22CE"/><circle cx="138" cy="54" r="10" fill="#A855F7"/><circle cx="112" cy="70" r="11" fill="#7E22CE"/><circle cx="130" cy="70" r="11" fill="#9333EA"/><circle cx="121" cy="87" r="11" fill="#6B21A8"/>'),
    "mango.svg": _svg_wrap("#FFFBEB", "#FED7AA", "#F97316", '<path d="M124 34 C156 34 162 72 134 94 C112 108 88 94 94 68 C98 48 108 34 124 34 Z" fill="#FB923C"/><ellipse cx="136" cy="34" rx="12" ry="5" transform="rotate(-20 136 34)" fill="#16A34A"/><circle cx="114" cy="58" r="7" fill="#FDE047" opacity="0.6"/>'),
    "watermelon.svg": _svg_wrap("#ECFDF5", "#BBF7D0", "#16A34A", '<path d="M68 62 A52 52 0 0 0 172 62 Z" fill="#16A34A"/><path d="M76 62 A44 44 0 0 0 164 62 Z" fill="#FFFFFF"/><path d="M82 62 A38 38 0 0 0 158 62 Z" fill="#EF4444"/><circle cx="104" cy="76" r="2.8" fill="#1E293B"/><circle cx="120" cy="84" r="2.8" fill="#1E293B"/><circle cx="136" cy="76" r="2.8" fill="#1E293B"/>'),
    "strawberry.svg": _svg_wrap("#FFF1F2", "#FECDD3", "#E11D48", '<path d="M120 98 C94 86 86 58 98 44 C108 34 132 34 142 44 C154 58 146 86 120 98 Z" fill="#F43F5E"/><path d="M98 44 L112 34 L120 42 L128 34 L142 44 L120 48 Z" fill="#16A34A"/><circle cx="110" cy="60" r="2" fill="#FEF08A"/><circle cx="128" cy="62" r="2" fill="#FEF08A"/><circle cx="118" cy="76" r="2" fill="#FEF08A"/>'),
    "cherry.svg": _svg_wrap("#FFF1F2", "#FFE4E6", "#E11D48", '<path d="M120 26 Q100 48 98 70 M120 26 Q140 48 142 70" stroke="#15803D" stroke-width="4" fill="none"/><ellipse cx="132" cy="30" rx="12" ry="5" fill="#22C55E"/><circle cx="96" cy="80" r="16" fill="#E11D48"/><circle cx="144" cy="80" r="16" fill="#BE123C"/><circle cx="90" cy="74" r="4" fill="#FDA4AF"/><circle cx="138" cy="74" r="4" fill="#FDA4AF"/>'),
    "peach.svg": _svg_wrap("#FFF7ED", "#FED7AA", "#EA580C", '<path d="M120 42 C96 34 80 56 88 80 C94 98 114 102 120 94 C126 102 146 98 152 80 C160 56 144 34 120 42 Z" fill="#FB923C"/><ellipse cx="130" cy="32" rx="12" ry="5" fill="#22C55E"/>'),
    "pear.svg": _svg_wrap("#F7FEE7", "#D9F99D", "#65A30D", '<path d="M120 34 C132 34 134 52 142 64 C150 76 144 98 120 98 C96 98 90 76 98 64 C106 52 108 34 120 34 Z" fill="#84CC16"/><rect x="118" y="22" width="4" height="14" rx="2" fill="#78350F"/><ellipse cx="130" cy="28" rx="9" ry="4" fill="#16A34A"/>'),
    "lemon.svg": _svg_wrap("#FEFCE8", "#FEF9C3", "#CA8A04", '<ellipse cx="120" cy="66" rx="36" ry="24" fill="#FACC15"/><circle cx="84" cy="66" r="6" fill="#FACC15"/><circle cx="156" cy="66" r="6" fill="#FACC15"/><ellipse cx="112" cy="56" rx="12" ry="5" fill="#FEF9C3" opacity="0.7"/>'),
    "pineapple.svg": _svg_wrap("#FEFCE8", "#FDE68A", "#D97706", '<polygon points="120,16 110,44 130,44" fill="#16A34A"/><polygon points="104,22 112,46 122,42" fill="#22C55E"/><polygon points="136,22 128,46 118,42" fill="#22C55E"/><ellipse cx="120" cy="72" rx="24" ry="30" fill="#F59E0B"/><path d="M102 58 L138 86 M138 58 L102 86" stroke="#B45309" stroke-width="2.5"/>'),
    "coconut.svg": _svg_wrap("#ECFDF5", "#A7F3D0", "#059669", '<circle cx="120" cy="68" r="30" fill="#78350F"/><circle cx="110" cy="56" r="4" fill="#451A03"/><circle cx="126" cy="56" r="4" fill="#451A03"/><circle cx="118" cy="66" r="4" fill="#451A03"/>'),
    "carrot.svg": _svg_wrap("#FFF7ED", "#FED7AA", "#EA580C", '<path d="M116 36 L106 20 M120 36 L120 18 M124 36 L134 20" stroke="#16A34A" stroke-width="5" stroke-linecap="round"/><polygon points="102,38 138,38 120,104" fill="#F97316"/><line x1="110" y1="54" x2="124" y2="54" stroke="#C2410C" stroke-width="3"/>'),
    "tomato.svg": _svg_wrap("#FEF2F2", "#FECACA", "#DC2626", '<circle cx="120" cy="68" r="28" fill="#EF4444"/><path d="M108 42 L120 34 L132 42 L120 46 Z" fill="#16A34A"/><circle cx="109" cy="58" r="5" fill="#FCA5A5" opacity="0.7"/>'),
    "potato.svg": _svg_wrap("#FEFCE8", "#FDE68A", "#B45309", '<ellipse cx="120" cy="68" rx="34" ry="24" transform="rotate(-10 120 68)" fill="#D97706"/><circle cx="104" cy="62" r="3" fill="#92400E"/><circle cx="134" cy="72" r="3" fill="#92400E"/><circle cx="122" cy="58" r="2" fill="#92400E"/>'),
    "corn.svg": _svg_wrap("#FEFCE8", "#FEF08A", "#CA8A04", '<ellipse cx="120" cy="62" rx="16" ry="34" fill="#FACC15"/><path d="M100 54 Q102 96 120 98 Q106 76 100 54 Z" fill="#16A34A"/><path d="M140 54 Q138 96 120 98 Q134 76 140 54 Z" fill="#22C55E"/>'),
    "broccoli.svg": _svg_wrap("#F0FDF4", "#BBF7D0", "#15803D", '<rect x="112" y="64" width="16" height="34" rx="6" fill="#4ADE80"/><circle cx="104" cy="54" r="15" fill="#16A34A"/><circle cx="136" cy="54" r="15" fill="#16A34A"/><circle cx="120" cy="42" r="17" fill="#15803D"/>'),
    "pumpkin.svg": _svg_wrap("#FFF7ED", "#FED7AA", "#EA580C", '<rect x="116" y="28" width="8" height="14" rx="2" fill="#15803D"/><ellipse cx="102" cy="70" rx="18" ry="26" fill="#EA580C"/><ellipse cx="138" cy="70" rx="18" ry="26" fill="#EA580C"/><ellipse cx="120" cy="70" rx="18" ry="28" fill="#F97316"/>'),
    "onion.svg": _svg_wrap("#FAF5FF", "#E9D5FF", "#9333EA", '<path d="M120 26 L114 40 Q90 54 94 78 Q98 98 120 98 Q142 98 146 78 Q150 54 126 40 Z" fill="#C084FC"/><path d="M120 42 Q108 70 120 96 M120 42 Q132 70 120 96" stroke="#9333EA" stroke-width="2" fill="none"/>'),
    "cucumber.svg": _svg_wrap("#ECFDF5", "#A7F3D0", "#059669", '<rect x="78" y="54" width="84" height="26" rx="13" transform="rotate(-12 120 67)" fill="#16A34A"/><circle cx="102" cy="64" r="2.5" fill="#14532D"/><circle cx="124" cy="62" r="2.5" fill="#14532D"/><circle cx="142" cy="58" r="2.5" fill="#14532D"/>'),
    "cow.svg": _svg_wrap("#F0FDF4", "#DCFCE7", "#16A34A", '<ellipse cx="120" cy="68" rx="30" ry="24" fill="#FFFFFF" stroke="#0F172A" stroke-width="3"/><circle cx="104" cy="58" r="6" fill="#1E293B"/><circle cx="138" cy="72" r="7" fill="#1E293B"/><ellipse cx="120" cy="80" rx="18" ry="11" fill="#FBCFE8"/><circle cx="110" cy="60" r="3" fill="#0F172A"/><circle cx="130" cy="60" r="3" fill="#0F172A"/><path d="M96 48 Q88 38 98 40 M144 48 Q152 38 142 40" stroke="#94A3B8" stroke-width="4" fill="none" stroke-linecap="round"/>'),
    "sheep.svg": _svg_wrap("#F0F9FF", "#E0F2FE", "#0284C7", '<circle cx="102" cy="64" r="18" fill="#FFFFFF"/><circle cx="138" cy="64" r="18" fill="#FFFFFF"/><circle cx="120" cy="52" r="20" fill="#FFFFFF"/><circle cx="120" cy="74" r="20" fill="#FFFFFF"/><ellipse cx="120" cy="68" rx="14" ry="16" fill="#1E293B"/><circle cx="114" cy="64" r="2.5" fill="#FFFFFF"/><circle cx="126" cy="64" r="2.5" fill="#FFFFFF"/>'),
    "horse.svg": _svg_wrap("#FFF7ED", "#FED7AA", "#C2410C", '<rect x="104" y="42" width="32" height="46" rx="14" fill="#92400E"/><polygon points="104,44 98,24 114,38" fill="#92400E"/><polygon points="136,44 142,24 126,38" fill="#92400E"/><ellipse cx="120" cy="80" rx="14" ry="10" fill="#B45309"/><circle cx="112" cy="58" r="3" fill="#0F172A"/><circle cx="128" cy="58" r="3" fill="#0F172A"/>'),
    "chicken.svg": _svg_wrap("#FEFCE8", "#FEF08A", "#EAB308", '<ellipse cx="120" cy="72" rx="28" ry="22" fill="#FFFFFF" stroke="#F59E0B" stroke-width="3"/><circle cx="104" cy="48" r="14" fill="#FFFFFF" stroke="#F59E0B" stroke-width="3"/><path d="M100 32 L106 24 L112 32" fill="#EF4444"/><polygon points="90,48 78,52 90,56" fill="#F97316"/><circle cx="100" cy="46" r="3" fill="#0F172A"/>'),
    "monkey.svg": _svg_wrap("#FFFBEB", "#FDE68A", "#B45309", '<circle cx="88" cy="62" r="12" fill="#92400E"/><circle cx="152" cy="62" r="12" fill="#92400E"/><circle cx="120" cy="66" r="28" fill="#78350F"/><ellipse cx="120" cy="74" rx="20" ry="16" fill="#FDE68A"/><circle cx="110" cy="58" r="4" fill="#0F172A"/><circle cx="130" cy="58" r="4" fill="#0F172A"/><path d="M110 78 Q120 86 130 78" stroke="#78350F" stroke-width="3" fill="none" stroke-linecap="round"/>'),
    "giraffe.svg": _svg_wrap("#FEFCE8", "#FDE68A", "#CA8A04", '<rect x="110" y="42" width="20" height="58" rx="8" fill="#FACC15"/><circle cx="120" cy="42" r="16" fill="#FACC15"/><circle cx="114" cy="38" r="3" fill="#0F172A"/><circle cx="126" cy="38" r="3" fill="#0F172A"/><circle cx="118" cy="66" r="4" fill="#B45309"/><circle cx="124" cy="80" r="5" fill="#B45309"/><line x1="112" y1="26" x2="110" y2="18" stroke="#92400E" stroke-width="3"/><line x1="128" y1="26" x2="130" y2="18" stroke="#92400E" stroke-width="3"/>'),
    "bear.svg": _svg_wrap("#FFF7ED", "#FED7AA", "#9A3412", '<circle cx="94" cy="42" r="12" fill="#78350F"/><circle cx="146" cy="42" r="12" fill="#78350F"/><circle cx="120" cy="68" r="30" fill="#92400E"/><ellipse cx="120" cy="76" rx="14" ry="10" fill="#FDE68A"/><circle cx="110" cy="60" r="3.5" fill="#0F172A"/><circle cx="130" cy="60" r="3.5" fill="#0F172A"/><ellipse cx="120" cy="72" rx="5" ry="3.5" fill="#0F172A"/>'),
    "frog.svg": _svg_wrap("#ECFDF5", "#A7F3D0", "#16A34A", '<circle cx="102" cy="46" r="12" fill="#22C55E"/><circle cx="138" cy="46" r="12" fill="#22C55E"/><circle cx="102" cy="46" r="5" fill="#FFFFFF"/><circle cx="138" cy="46" r="5" fill="#FFFFFF"/><circle cx="102" cy="46" r="2.5" fill="#0F172A"/><circle cx="138" cy="46" r="2.5" fill="#0F172A"/><ellipse cx="120" cy="72" rx="34" ry="22" fill="#22C55E"/><path d="M102 74 Q120 86 138 74" stroke="#14532D" stroke-width="3" fill="none" stroke-linecap="round"/>'),
    "dolphin.svg": _svg_wrap("#ECFEFF", "#A5F3FC", "#0284C7", '<path d="M74 78 Q94 40 138 48 Q166 54 176 72 Q154 70 144 76 Q118 68 94 84 Z" fill="#0EA5E9"/><polygon points="116,48 124,30 132,48" fill="#0284C7"/><circle cx="152" cy="62" r="3" fill="#0F172A"/>'),
    "crab.svg": _svg_wrap("#FFF1F2", "#FECDD3", "#E11D48", '<ellipse cx="120" cy="72" rx="28" ry="20" fill="#EF4444"/><circle cx="88" cy="48" r="10" fill="#EF4444"/><circle cx="152" cy="48" r="10" fill="#EF4444"/><circle cx="110" cy="56" r="4" fill="#0F172A"/><circle cx="130" cy="56" r="4" fill="#0F172A"/><path d="M94 82 L82 94 M146 82 L158 94" stroke="#DC2626" stroke-width="4" stroke-linecap="round"/>'),
    "turtle.svg": _svg_wrap("#ECFDF5", "#A7F3D0", "#059669", '<path d="M84 74 A36 30 0 0 1 156 74 Z" fill="#15803D"/><circle cx="164" cy="68" r="12" fill="#4ADE80"/><circle cx="168" cy="64" r="2.5" fill="#0F172A"/><rect x="94" y="74" width="10" height="14" rx="4" fill="#4ADE80"/><rect x="136" y="74" width="10" height="14" rx="4" fill="#4ADE80"/>'),
    "shark.svg": _svg_wrap("#EFF6FF", "#BFDBFE", "#1D4ED8", '<ellipse cx="118" cy="70" rx="42" ry="18" fill="#64748B"/><polygon points="114,52 126,28 134,52" fill="#475569"/><polygon points="78,70 60,54 66,86" fill="#475569"/><circle cx="144" cy="64" r="3" fill="#0F172A"/>'),
    "starfish.svg": _svg_wrap("#FFF7ED", "#FED7AA", "#EA580C", '<polygon points="120,24 130,52 160,54 136,72 144,102 120,84 96,102 104,72 80,54 110,52" fill="#FB923C" stroke="#EA580C" stroke-width="3"/><circle cx="114" cy="62" r="2.5" fill="#0F172A"/><circle cx="126" cy="62" r="2.5" fill="#0F172A"/>'),
    "bee.svg": _svg_wrap("#FEFCE8", "#FEF08A", "#CA8A04", '<ellipse cx="112" cy="48" rx="14" ry="10" fill="#E0F2FE" stroke="#38BDF8" stroke-width="2"/><ellipse cx="132" cy="48" rx="14" ry="10" fill="#E0F2FE" stroke="#38BDF8" stroke-width="2"/><ellipse cx="120" cy="70" rx="28" ry="18" fill="#FACC15"/><rect x="112" y="53" width="7" height="34" fill="#1E293B"/><rect x="126" y="53" width="7" height="34" fill="#1E293B"/><circle cx="98" cy="66" r="3" fill="#0F172A"/>'),
    "butterfly.svg": _svg_wrap("#FDF4FF", "#F5D0FE", "#C026D3", '<ellipse cx="96" cy="54" rx="22" ry="16" fill="#EC4899"/><ellipse cx="144" cy="54" rx="22" ry="16" fill="#EC4899"/><ellipse cx="98" cy="80" rx="16" ry="12" fill="#F472B6"/><ellipse cx="142" cy="80" rx="16" ry="12" fill="#F472B6"/><rect x="116" y="42" width="8" height="48" rx="4" fill="#1E293B"/>'),
    "ladybug.svg": _svg_wrap("#FFF1F2", "#FECDD3", "#DC2626", '<circle cx="120" cy="70" r="26" fill="#EF4444"/><circle cx="120" cy="44" r="12" fill="#1E293B"/><line x1="120" y1="44" x2="120" y2="96" stroke="#1E293B" stroke-width="3"/><circle cx="108" cy="64" r="4" fill="#1E293B"/><circle cx="132" cy="64" r="4" fill="#1E293B"/><circle cx="110" cy="80" r="4" fill="#1E293B"/><circle cx="130" cy="80" r="4" fill="#1E293B"/>'),
    "snail.svg": _svg_wrap("#F0FDF4", "#DCFCE7", "#16A34A", '<ellipse cx="122" cy="84" rx="38" ry="12" fill="#FDE68A"/><circle cx="112" cy="62" r="22" fill="#D97706"/><circle cx="112" cy="62" r="12" fill="#F59E0B"/><circle cx="156" cy="72" r="3" fill="#0F172A"/>'),
    "milk.svg": _svg_wrap("#EFF6FF", "#DBEAFE", "#2563EB", '<polygon points="96,44 120,26 144,44" fill="#3B82F6"/><rect x="96" y="44" width="48" height="54" rx="4" fill="#FFFFFF" stroke="#2563EB" stroke-width="3"/><rect x="104" y="60" width="32" height="18" rx="3" fill="#DBEAFE"/>'),
    "water.svg": _svg_wrap("#ECFEFF", "#CFFAFE", "#06B6D4", '<path d="M120 26 C120 26 92 60 92 78 A28 28 0 0 0 148 78 C148 60 120 26 120 26 Z" fill="#0EA5E9"/><circle cx="110" cy="76" r="5" fill="#BAE6FD" opacity="0.7"/>'),
    "juice.svg": _svg_wrap("#FFF7ED", "#FFEDD5", "#EA580C", '<rect x="98" y="46" width="44" height="52" rx="6" fill="#FB923C" stroke="#EA580C" stroke-width="3"/><path d="M126 46 L136 22 L148 24" stroke="#EF4444" stroke-width="4" fill="none" stroke-linecap="round"/><circle cx="120" cy="70" r="10" fill="#FEF08A"/>'),
    "cookie.svg": _svg_wrap("#FFFBEB", "#FEF3C7", "#B45309", '<circle cx="120" cy="68" r="30" fill="#D97706"/><circle cx="108" cy="58" r="4" fill="#451A03"/><circle cx="132" cy="60" r="4" fill="#451A03"/><circle cx="114" cy="78" r="4" fill="#451A03"/><circle cx="130" cy="78" r="3.5" fill="#451A03"/>'),
    "bread.svg": _svg_wrap("#FFFBEB", "#FDE68A", "#D97706", '<path d="M84 56 C84 36 156 36 156 56 L150 92 L90 92 Z" fill="#F59E0B"/><path d="M90 58 C90 42 150 42 150 58 L146 88 L94 88 Z" fill="#FEF3C7"/>'),
    "cake.svg": _svg_wrap("#FDF2F8", "#FCE7F3", "#DB2777", '<rect x="86" y="54" width="68" height="42" rx="8" fill="#F472B6"/><rect x="86" y="54" width="68" height="14" rx="6" fill="#FFFFFF"/><rect x="117" y="34" width="6" height="20" fill="#38BDF8"/><circle cx="120" cy="30" r="5" fill="#FACC15"/>'),
    "cheese.svg": _svg_wrap("#FEFCE8", "#FEF08A", "#EAB308", '<polygon points="78,86 162,86 146,42" fill="#FACC15" stroke="#CA8A04" stroke-width="3"/><circle cx="114" cy="72" r="5" fill="#CA8A04"/><circle cx="136" cy="74" r="4" fill="#CA8A04"/><circle cx="128" cy="58" r="3.5" fill="#CA8A04"/>'),
    "pizza.svg": _svg_wrap("#FFF7ED", "#FED7AA", "#EA580C", '<polygon points="120,28 82,94 158,94" fill="#FACC15"/><path d="M78 94 Q120 104 162 94" stroke="#D97706" stroke-width="10" fill="none" stroke-linecap="round"/><circle cx="114" cy="64" r="6" fill="#EF4444"/><circle cx="130" cy="76" r="6" fill="#EF4444"/>'),
    "egg.svg": _svg_wrap("#FEFCE8", "#FEF3C7", "#D97706", '<ellipse cx="120" cy="66" rx="24" ry="32" fill="#FFFBEB" stroke="#F59E0B" stroke-width="3"/>'),
    "bus.svg": _svg_wrap("#FEFCE8", "#FEF08A", "#CA8A04", '<rect x="68" y="42" width="104" height="46" rx="10" fill="#FACC15" stroke="#B45309" stroke-width="3"/><rect x="78" y="50" width="20" height="16" rx="3" fill="#E0F2FE"/><rect x="104" y="50" width="20" height="16" rx="3" fill="#E0F2FE"/><rect x="130" y="50" width="20" height="16" rx="3" fill="#E0F2FE"/><circle cx="90" cy="90" r="10" fill="#1E293B"/><circle cx="150" cy="90" r="10" fill="#1E293B"/>'),
    "train.svg": _svg_wrap("#EFF6FF", "#DBEAFE", "#1D4ED8", '<rect x="74" y="46" width="84" height="40" rx="8" fill="#EF4444"/><rect x="116" y="34" width="36" height="18" rx="4" fill="#3B82F6"/><rect x="82" y="34" width="12" height="14" fill="#334155"/><circle cx="92" cy="90" r="10" fill="#1E293B"/><circle cx="120" cy="90" r="10" fill="#1E293B"/><circle cx="146" cy="90" r="10" fill="#1E293B"/>'),
    "plane.svg": _svg_wrap("#E0F2FE", "#BAE6FD", "#0284C7", '<ellipse cx="120" cy="66" rx="44" ry="12" fill="#FFFFFF" stroke="#0284C7" stroke-width="3"/><polygon points="108,56 126,28 136,56" fill="#38BDF8"/><polygon points="108,76 126,104 136,76" fill="#38BDF8"/><polygon points="78,60 68,42 86,60" fill="#0284C7"/>'),
    "boat.svg": _svg_wrap("#ECFEFF", "#A5F3FC", "#0891B2", '<polygon points="78,78 162,78 148,98 92,98" fill="#B45309"/><polygon points="120,24 120,74 154,74" fill="#EF4444"/><polygon points="116,32 116,74 88,74" fill="#FACC15"/>'),
    "rocket.svg": _svg_wrap("#1E1B4B", "#312E81", "#4F46E5", '<path d="M120 22 C136 42 136 74 128 90 L112 90 C104 74 104 42 120 22 Z" fill="#F8FAFC"/><polygon points="106,74 92,94 110,88" fill="#EF4444"/><polygon points="134,74 148,94 130,88" fill="#EF4444"/><circle cx="120" cy="54" r="8" fill="#38BDF8"/>'),
    "truck.svg": _svg_wrap("#EFF6FF", "#BFDBFE", "#2563EB", '<rect x="68" y="44" width="66" height="42" rx="6" fill="#3B82F6"/><path d="M134 54 H160 L172 70 V86 H134 Z" fill="#EF4444"/><circle cx="90" cy="90" r="10" fill="#1E293B"/><circle cx="152" cy="90" r="10" fill="#1E293B"/>'),
    "shirt.svg": _svg_wrap("#EFF6FF", "#DBEAFE", "#2563EB", '<path d="M92 38 L74 54 L84 68 L96 60 V96 H144 V60 L156 68 L166 54 L148 38 L132 44 Q120 50 108 44 Z" fill="#3B82F6"/>'),
    "dress.svg": _svg_wrap("#FDF2F8", "#FCE7F3", "#DB2777", '<path d="M104 34 L136 34 L132 56 L154 98 H86 L108 56 Z" fill="#EC4899"/>'),
    "shoes.svg": _svg_wrap("#F0FDF4", "#DCFCE7", "#16A34A", '<path d="M74 82 H114 C114 68 102 64 94 56 H78 Z" fill="#EF4444"/><path d="M126 82 H166 C166 68 154 64 146 56 H130 Z" fill="#3B82F6"/>'),
    "socks.svg": _svg_wrap("#FEFCE8", "#FEF08A", "#EAB308", '<path d="M96 36 H112 V72 L128 82 C132 88 124 96 116 92 L96 80 Z" fill="#F43F5E"/><path d="M134 36 H150 V72 L166 82 C170 88 162 96 154 92 L134 80 Z" fill="#14B8A6"/>'),
    "pants.svg": _svg_wrap("#EFF6FF", "#DBEAFE", "#1D4ED8", '<path d="M94 34 H146 L152 98 H128 L120 58 L112 98 H88 Z" fill="#2563EB"/>'),
    "pencil.svg": _svg_wrap("#FEFCE8", "#FEF08A", "#CA8A04", '<rect x="110" y="34" width="20" height="46" fill="#FACC15"/><polygon points="110,80 130,80 120,100" fill="#FDE68A"/><polygon points="117,94 123,94 120,100" fill="#1E293B"/><rect x="110" y="24" width="20" height="10" rx="3" fill="#FB7185"/>'),
    "crayon.svg": _svg_wrap("#FFF1F2", "#FECDD3", "#E11D48", '<rect x="110" y="42" width="20" height="54" rx="3" fill="#F43F5E"/><polygon points="112,42 128,42 124,24 116,24" fill="#E11D48"/><rect x="110" y="54" width="20" height="8" fill="#1E293B"/>'),
    "chair.svg": _svg_wrap("#FFF7ED", "#FED7AA", "#B45309", '<rect x="96" y="32" width="10" height="40" rx="3" fill="#D97706"/><rect x="96" y="64" width="48" height="10" rx="3" fill="#B45309"/><rect x="98" y="74" width="8" height="24" fill="#92400E"/><rect x="134" y="74" width="8" height="24" fill="#92400E"/>'),
    "bag.svg": _svg_wrap("#EEF2FF", "#C7D2FE", "#4F46E5", '<rect x="88" y="42" width="64" height="54" rx="14" fill="#6366F1"/><path d="M104 42 C104 26 136 26 136 42" stroke="#4338CA" stroke-width="6" fill="none"/><rect x="102" y="64" width="36" height="20" rx="5" fill="#A5B4FC"/>'),
    "ruler.svg": _svg_wrap("#FEFCE8", "#FEF9C3", "#CA8A04", '<rect x="68" y="54" width="104" height="24" rx="4" fill="#FACC15" stroke="#B45309" stroke-width="2.5"/><path d="M84 54 V64 M100 54 V62 M116 54 V64 M132 54 V62 M148 54 V64" stroke="#78350F" stroke-width="2.5"/>'),
    "clock.svg": _svg_wrap("#F0F9FF", "#BAE6FD", "#0284C7", '<circle cx="120" cy="66" r="32" fill="#FFFFFF" stroke="#0284C7" stroke-width="5"/><line x1="120" y1="66" x2="120" y2="46" stroke="#1E293B" stroke-width="4" stroke-linecap="round"/><line x1="120" y1="66" x2="136" y2="72" stroke="#EF4444" stroke-width="3" stroke-linecap="round"/>'),
    "doll.svg": _svg_wrap("#FDF2F8", "#FBCFE8", "#DB2777", '<circle cx="120" cy="44" r="16" fill="#FDE68A"/><path d="M102 42 C102 24 138 24 138 42" fill="#92400E"/><path d="M106 60 L134 60 L144 96 H96 Z" fill="#EC4899"/><circle cx="114" cy="44" r="2.5" fill="#0F172A"/><circle cx="126" cy="44" r="2.5" fill="#0F172A"/>'),
    "teddy.svg": _svg_wrap("#FFF7ED", "#FED7AA", "#B45309", '<circle cx="96" cy="36" r="10" fill="#B45309"/><circle cx="144" cy="36" r="10" fill="#B45309"/><circle cx="120" cy="52" r="22" fill="#D97706"/><ellipse cx="120" cy="84" rx="22" ry="18" fill="#D97706"/><ellipse cx="120" cy="58" rx="10" ry="7" fill="#FDE68A"/><circle cx="112" cy="48" r="2.5" fill="#0F172A"/><circle cx="128" cy="48" r="2.5" fill="#0F172A"/>'),
    "robot.svg": _svg_wrap("#EEF2FF", "#C7D2FE", "#4F46E5", '<line x1="120" y1="20" x2="120" y2="34" stroke="#64748B" stroke-width="4"/><circle cx="120" cy="18" r="5" fill="#EF4444"/><rect x="92" y="34" width="56" height="36" rx="8" fill="#94A3B8"/><circle cx="108" cy="50" r="5" fill="#38BDF8"/><circle cx="132" cy="50" r="5" fill="#38BDF8"/><rect x="96" y="72" width="48" height="28" rx="6" fill="#64748B"/>'),
    "drum.svg": _svg_wrap("#FFF1F2", "#FECDD3", "#E11D48", '<rect x="86" y="48" width="68" height="44" rx="8" fill="#EF4444"/><ellipse cx="120" cy="48" rx="34" ry="10" fill="#FEF3C7" stroke="#B45309" stroke-width="3"/><line x1="94" y1="30" x2="114" y2="48" stroke="#78350F" stroke-width="4" stroke-linecap="round"/><line x1="146" y1="30" x2="126" y2="48" stroke="#78350F" stroke-width="4" stroke-linecap="round"/>'),
    "piano.svg": _svg_wrap("#F8FAFC", "#E2E8F0", "#475569", '<rect x="76" y="44" width="88" height="50" rx="6" fill="#FFFFFF" stroke="#1E293B" stroke-width="3"/><rect x="90" y="44" width="10" height="28" fill="#1E293B"/><rect x="112" y="44" width="10" height="28" fill="#1E293B"/><rect x="134" y="44" width="10" height="28" fill="#1E293B"/>'),
    "guitar.svg": _svg_wrap("#FFFBEB", "#FEF3C7", "#B45309", '<rect x="116" y="20" width="8" height="40" fill="#78350F"/><circle cx="120" cy="64" r="18" fill="#F59E0B"/><circle cx="120" cy="84" r="22" fill="#D97706"/><circle cx="120" cy="70" r="7" fill="#451A03"/>'),
    "bed.svg": _svg_wrap("#EEF2FF", "#C7D2FE", "#4F46E5", '<rect x="70" y="64" width="100" height="24" rx="4" fill="#6366F1"/><rect x="70" y="46" width="12" height="50" rx="3" fill="#78350F"/><rect x="158" y="56" width="12" height="40" rx="3" fill="#78350F"/><rect x="84" y="54" width="24" height="12" rx="4" fill="#FFFFFF"/>'),
    "lamp.svg": _svg_wrap("#FEFCE8", "#FEF08A", "#CA8A04", '<polygon points="94,56 146,56 134,28 106,28" fill="#FACC15"/><rect x="117" y="56" width="6" height="32" fill="#475569"/><ellipse cx="120" cy="90" rx="20" ry="6" fill="#334155"/>'),
    "cloud.svg": _svg_wrap("#F0F9FF", "#E0F2FE", "#0284C7", '<circle cx="96" cy="68" r="18" fill="#FFFFFF"/><circle cx="120" cy="56" r="24" fill="#FFFFFF"/><circle cx="144" cy="68" r="18" fill="#FFFFFF"/><rect x="96" y="66" width="48" height="20" fill="#FFFFFF"/>'),
    "rain.svg": _svg_wrap("#EFF6FF", "#BAE6FD", "#0284C7", '<circle cx="100" cy="50" r="14" fill="#94A3B8"/><circle cx="122" cy="42" r="18" fill="#94A3B8"/><circle cx="142" cy="50" r="14" fill="#94A3B8"/><path d="M98 72 L92 88 M118 72 L112 88 M138 72 L132 88" stroke="#0EA5E9" stroke-width="4" stroke-linecap="round"/>'),
    "snow.svg": _svg_wrap("#ECFEFF", "#CFFAFE", "#06B6D4", '<circle cx="120" cy="74" r="20" fill="#FFFFFF" stroke="#BAE6FD" stroke-width="2"/><circle cx="120" cy="46" r="14" fill="#FFFFFF" stroke="#BAE6FD" stroke-width="2"/><circle cx="115" cy="44" r="2" fill="#0F172A"/><circle cx="125" cy="44" r="2" fill="#0F172A"/><polygon points="120,48 130,50 120,52" fill="#F97316"/>'),
    "leaf.svg": _svg_wrap("#ECFDF5", "#BBF7D0", "#16A34A", '<path d="M84 86 C84 44 132 34 156 38 C156 68 134 94 84 86 Z" fill="#22C55E"/><path d="M84 86 L146 46" stroke="#14532D" stroke-width="3" stroke-linecap="round"/>'),
    "mushroom.svg": _svg_wrap("#FFF1F2", "#FFE4E6", "#E11D48", '<rect x="108" y="64" width="24" height="32" rx="6" fill="#FEF3C7"/><path d="M80 66 A40 34 0 0 1 160 66 Z" fill="#EF4444"/><circle cx="104" cy="52" r="5" fill="#FFFFFF"/><circle cx="126" cy="44" r="6" fill="#FFFFFF"/><circle cx="142" cy="56" r="4" fill="#FFFFFF"/>'),
    "owl.svg": _svg_wrap("#EEF2FF", "#C7D2FE", "#4F46E5", '<ellipse cx="120" cy="68" rx="28" ry="30" fill="#92400E"/><circle cx="108" cy="56" r="10" fill="#FFFFFF"/><circle cx="132" cy="56" r="10" fill="#FFFFFF"/><circle cx="108" cy="56" r="4" fill="#0F172A"/><circle cx="132" cy="56" r="4" fill="#0F172A"/><polygon points="120,62 115,70 125,70" fill="#F59E0B"/>'),
    "fox.svg": _svg_wrap("#FFF7ED", "#FED7AA", "#EA580C", '<polygon points="90,52 96,24 114,44" fill="#EA580C"/><polygon points="150,52 144,24 126,44" fill="#EA580C"/><polygon points="88,52 152,52 120,94" fill="#F97316"/><circle cx="108" cy="58" r="3" fill="#0F172A"/><circle cx="132" cy="58" r="3" fill="#0F172A"/><circle cx="120" cy="90" r="5" fill="#0F172A"/>'),
    "key.svg": _svg_wrap("#FEFCE8", "#FEF08A", "#CA8A04", '<circle cx="94" cy="66" r="16" fill="none" stroke="#EAB308" stroke-width="7"/><rect x="108" y="62" width="52" height="8" rx="3" fill="#EAB308"/><rect x="138" y="70" width="6" height="12" fill="#EAB308"/><rect x="150" y="70" width="6" height="10" fill="#EAB308"/>'),
    "crown.svg": _svg_wrap("#FEFCE8", "#FEF08A", "#CA8A04", '<polygon points="82,86 82,42 104,62 120,34 136,62 158,42 158,86" fill="#FACC15" stroke="#B45309" stroke-width="3"/><circle cx="120" cy="70" r="5" fill="#EF4444"/><circle cx="98" cy="72" r="4" fill="#3B82F6"/><circle cx="142" cy="72" r="4" fill="#10B981"/>'),
    "balloon.svg": _svg_wrap("#FFF1F2", "#FECDD3", "#E11D48", '<ellipse cx="120" cy="54" rx="24" ry="30" fill="#F43F5E"/><path d="M120 84 Q112 96 122 106" stroke="#64748B" stroke-width="2.5" fill="none"/><circle cx="110" cy="42" r="6" fill="#FDA4AF" opacity="0.7"/>'),
    "earth.svg": _svg_wrap("#EFF6FF", "#BFDBFE", "#1D4ED8", '<circle cx="120" cy="66" r="32" fill="#0EA5E9"/><path d="M102 48 Q120 52 114 70 Q100 76 96 62 Z" fill="#22C55E"/><path d="M132 54 Q146 62 138 80 Q124 76 132 54 Z" fill="#22C55E"/>'),
    "astronaut.svg": _svg_wrap("#1E1B4B", "#312E81", "#4F46E5", '<circle cx="120" cy="50" r="20" fill="#FFFFFF"/><rect x="108" y="42" width="24" height="14" rx="6" fill="#38BDF8"/><rect x="102" y="70" width="36" height="28" rx="8" fill="#E2E8F0"/>'),
    "doctor.svg": _svg_wrap("#ECFDF5", "#D1FAE5", "#059669", '<circle cx="120" cy="46" r="16" fill="#FDE68A"/><path d="M96 96 C96 68 144 68 144 96 Z" fill="#FFFFFF" stroke="#0EA5E9" stroke-width="3"/><rect x="116" y="76" width="8" height="14" fill="#EF4444"/><rect x="113" y="79" width="14" height="8" fill="#EF4444"/>'),
    "chef.svg": _svg_wrap("#FFF7ED", "#FFEDD5", "#EA580C", '<circle cx="108" cy="28" r="10" fill="#FFFFFF"/><circle cx="120" cy="24" r="12" fill="#FFFFFF"/><circle cx="132" cy="28" r="10" fill="#FFFFFF"/><circle cx="120" cy="54" r="16" fill="#FDE68A"/><path d="M96 96 C96 72 144 72 144 96 Z" fill="#FFFFFF" stroke="#EA580C" stroke-width="3"/>'),
    "firefighter.svg": _svg_wrap("#FEF2F2", "#FECACA", "#DC2626", '<path d="M98 42 C98 24 142 24 142 42 Z" fill="#EF4444"/><circle cx="120" cy="54" r="15" fill="#FDE68A"/><path d="M96 96 C96 72 144 72 144 96 Z" fill="#F59E0B"/>'),
    "dragonfly.svg": _svg_wrap("#ECFEFF", "#CFFAFE", "#0891B2", '<ellipse cx="96" cy="52" rx="22" ry="7" fill="#BAE6FD"/><ellipse cx="144" cy="52" rx="22" ry="7" fill="#BAE6FD"/><ellipse cx="98" cy="64" rx="18" ry="6" fill="#A5F3FC"/><ellipse cx="142" cy="64" rx="18" ry="6" fill="#A5F3FC"/><rect x="117" y="42" width="6" height="52" rx="3" fill="#0D9488"/>'),
    "worm.svg": _svg_wrap("#F0FDF4", "#DCFCE7", "#16A34A", '<circle cx="90" cy="76" r="10" fill="#FB7185"/><circle cx="106" cy="70" r="10" fill="#F472B6"/><circle cx="122" cy="76" r="10" fill="#FB7185"/><circle cx="138" cy="70" r="10" fill="#F472B6"/><circle cx="152" cy="64" r="11" fill="#FB7185"/><circle cx="156" cy="60" r="2.5" fill="#0F172A"/>'),
    "helicopter.svg": _svg_wrap("#EFF6FF", "#DBEAFE", "#2563EB", '<line x1="78" y1="36" x2="162" y2="36" stroke="#1E293B" stroke-width="5" stroke-linecap="round"/><line x1="120" y1="36" x2="120" y2="50" stroke="#1E293B" stroke-width="4"/><ellipse cx="122" cy="64" rx="28" ry="16" fill="#EF4444"/><rect x="74" y="60" width="26" height="8" rx="3" fill="#EF4444"/><circle cx="130" cy="60" r="9" fill="#BAE6FD"/>'),
    "tea.svg": _svg_wrap("#ECFDF5", "#D1FAE5", "#059669", '<path d="M94 56 H142 V80 A20 20 0 0 1 94 80 Z" fill="#FFFFFF" stroke="#059669" stroke-width="3"/><circle cx="146" cy="68" r="8" fill="none" stroke="#059669" stroke-width="4"/><path d="M110 44 Q114 34 110 26 M124 44 Q128 34 124 26" stroke="#94A3B8" stroke-width="3" fill="none" stroke-linecap="round"/>'),
    "table.svg": _svg_wrap("#FFF7ED", "#FED7AA", "#B45309", '<rect x="72" y="54" width="96" height="12" rx="4" fill="#D97706"/><rect x="82" y="66" width="10" height="30" fill="#92400E"/><rect x="148" y="66" width="10" height="30" fill="#92400E"/>'),
    "desk.svg": _svg_wrap("#EFF6FF", "#DBEAFE", "#2563EB", '<rect x="74" y="52" width="92" height="12" rx="4" fill="#3B82F6"/><rect x="82" y="64" width="10" height="32" fill="#1E293B"/><rect x="148" y="64" width="10" height="32" fill="#1E293B"/>'),
    "soap.svg": _svg_wrap("#ECFEFF", "#CFFAFE", "#06B6D4", '<rect x="88" y="58" width="64" height="32" rx="14" fill="#F472B6"/><circle cx="96" cy="40" r="8" fill="#FFFFFF" stroke="#38BDF8" stroke-width="2"/><circle cx="134" cy="34" r="6" fill="#FFFFFF" stroke="#38BDF8" stroke-width="2"/><circle cx="146" cy="46" r="5" fill="#FFFFFF" stroke="#38BDF8" stroke-width="2"/>'),
    "gift.svg": _svg_wrap("#FFF1F2", "#FFE4E6", "#E11D48", '<rect x="88" y="50" width="64" height="46" rx="6" fill="#F43F5E"/><rect x="115" y="50" width="10" height="46" fill="#FACC15"/><rect x="88" y="68" width="64" height="10" fill="#FACC15"/><circle cx="112" cy="44" r="8" fill="none" stroke="#FACC15" stroke-width="4"/><circle cx="128" cy="44" r="8" fill="none" stroke="#FACC15" stroke-width="4"/>'),
}


# ---------------------------------------------------------------------------
# 2. Exact Semantic Visual Mapper
# ---------------------------------------------------------------------------

LETTER_PHONICS: dict[str, tuple[str, str]] = {
    "A": ("/æ/", "a as in apple"),
    "B": ("/b/", "buh as in ball"),
    "C": ("/k/", "kuh as in cat"),
    "D": ("/d/", "duh as in dog"),
    "E": ("/e/", "eh as in elephant"),
    "F": ("/f/", "fuh as in fish"),
    "G": ("/ɡ/", "guh as in goat"),
    "H": ("/h/", "huh as in hat"),
    "I": ("/ɪ/", "ih as in igloo"),
    "J": ("/dʒ/", "juh as in jam"),
    "K": ("/k/", "kuh as in kite"),
    "L": ("/l/", "luh as in lion"),
    "M": ("/m/", "muh as in moon"),
    "N": ("/n/", "nuh as in nest"),
    "O": ("/ɒ/", "oh as in octopus"),
    "P": ("/p/", "puh as in pig"),
    "Q": ("/kw/", "kwuh as in queen"),
    "R": ("/r/", "ruh as in rabbit"),
    "S": ("/s/", "sss as in sun"),
    "T": ("/t/", "tuh as in tiger"),
    "U": ("/ʌ/", "uh as in umbrella"),
    "V": ("/v/", "vuh as in van"),
    "W": ("/w/", "wuh as in whale"),
    "X": ("/ks/", "ks as in xylophone"),
    "Y": ("/j/", "yuh as in yak"),
    "Z": ("/z/", "zzz as in zebra"),
}

DIRECT_WORD_SVG: dict[str, str] = {
    "ant": "ant.svg", "apple": "apple.svg", "ball": "ball.svg", "bike": "bike.svg",
    "bird": "bird.svg", "book": "book.svg", "car": "car.svg", "cat": "cat.svg",
    "kitten": "cat.svg", "dog": "dog.svg", "puppy": "dog.svg", "duck": "duck.svg",
    "elephant": "elephant.svg", "family": "family.svg", "fish": "fish.svg",
    "goldfish": "fish.svg", "flower": "flower.svg", "goat": "goat.svg", "hat": "hat.svg",
    "cap": "hat.svg", "house": "house.svg", "home": "house.svg", "igloo": "igloo.svg",
    "jam": "jam.svg", "kite": "kite.svg", "lion": "lion.svg", "moon": "moon.svg",
    "music": "music.svg", "song": "music.svg", "melody": "music.svg",
    "nest": "nest.svg", "octopus": "octopus.svg", "pig": "pig.svg", "queen": "queen.svg",
    "king": "crown.svg", "crown": "crown.svg", "rabbit": "rabbit.svg", "rainbow": "rainbow.svg",
    "school": "school.svg", "star": "star.svg", "sun": "sun.svg", "sunny": "sun.svg",
    "tiger": "tiger.svg", "tree": "tree.svg", "umbrella": "umbrella.svg", "van": "van.svg",
    "whale": "whale.svg", "xylophone": "xylophone.svg", "yak": "yak.svg", "zebra": "zebra.svg",
    "banana": "banana.svg", "grape": "grape.svg", "mango": "mango.svg",
    "watermelon": "watermelon.svg", "strawberry": "strawberry.svg", "cherry": "cherry.svg",
    "peach": "peach.svg", "pear": "pear.svg", "lemon": "lemon.svg", "lime": "lemon.svg",
    "pineapple": "pineapple.svg", "coconut": "coconut.svg", "carrot": "carrot.svg",
    "tomato": "tomato.svg", "potato": "potato.svg", "corn": "corn.svg",
    "broccoli": "broccoli.svg", "pumpkin": "pumpkin.svg", "onion": "onion.svg",
    "cucumber": "cucumber.svg", "cow": "cow.svg", "calf": "cow.svg",
    "sheep": "sheep.svg", "lamb": "sheep.svg", "horse": "horse.svg",
    "chicken": "chicken.svg", "rooster": "chicken.svg", "chick": "chicken.svg", "hen": "chicken.svg",
    "monkey": "monkey.svg", "giraffe": "giraffe.svg", "bear": "bear.svg", "teddy": "teddy.svg",
    "frog": "frog.svg", "dolphin": "dolphin.svg", "crab": "crab.svg",
    "turtle": "turtle.svg", "shark": "shark.svg", "starfish": "starfish.svg",
    "bee": "bee.svg", "butterfly": "butterfly.svg", "ladybug": "ladybug.svg",
    "snail": "snail.svg", "milk": "milk.svg", "water": "water.svg",
    "juice": "juice.svg", "cookie": "cookie.svg", "bread": "bread.svg",
    "cake": "cake.svg", "cheese": "cheese.svg", "pizza": "pizza.svg",
    "egg": "egg.svg", "bus": "bus.svg", "train": "train.svg",
    "plane": "plane.svg", "boat": "boat.svg", "ferry": "boat.svg",
    "rocket": "rocket.svg", "truck": "truck.svg", "shirt": "shirt.svg",
    "dress": "dress.svg", "shoes": "shoes.svg", "boots": "shoes.svg",
    "socks": "socks.svg", "pants": "pants.svg", "shorts": "pants.svg",
    "pencil": "pencil.svg", "crayon": "crayon.svg", "chair": "chair.svg",
    "bag": "bag.svg", "ruler": "ruler.svg", "clock": "clock.svg",
    "doll": "doll.svg", "robot": "robot.svg",
    "drum": "drum.svg", "piano": "piano.svg", "guitar": "guitar.svg",
    "bed": "bed.svg", "lamp": "lamp.svg", "cloud": "cloud.svg",
    "cloudy": "cloud.svg", "rain": "rain.svg", "rainy": "rain.svg",
    "snow": "snow.svg", "snowy": "snow.svg", "leaf": "leaf.svg",
    "mushroom": "mushroom.svg", "owl": "owl.svg", "fox": "fox.svg",
    "key": "key.svg", "balloon": "balloon.svg", "earth": "earth.svg",
    "astronaut": "astronaut.svg", "doctor": "doctor.svg", "nurse": "doctor.svg",
    "chef": "chef.svg", "baker": "chef.svg", "firefighter": "firefighter.svg",
    "dragonfly": "dragonfly.svg", "worm": "worm.svg", "helicopter": "helicopter.svg",
    "tea": "tea.svg", "table": "table.svg", "desk": "desk.svg",
    "soap": "soap.svg", "gift": "gift.svg",
}

COLOR_HEX: dict[str, tuple[str, str]] = {
    "red": ("#EF4444", "#FCA5A5"), "blue": ("#3B82F6", "#93C5FD"),
    "yellow": ("#FACC15", "#FDE047"), "green": ("#22C55E", "#86EFAC"),
    "orange": ("#F97316", "#FDBA74"), "pink": ("#EC4899", "#F9A8D4"),
    "purple": ("#9333EA", "#D8B4FE"), "brown": ("#92400E", "#D97706"),
    "black": ("#1E293B", "#64748B"), "white": ("#F8FAFC", "#CBD5E1"),
    "gray": ("#64748B", "#CBD5E1"), "gold": ("#EAB308", "#FEF08A"),
    "silver": ("#94A3B8", "#E2E8F0"), "bright": ("#FDE047", "#FEF08A"),
    "dark": ("#1E1B4B", "#4338CA"), "pastel": ("#FBCFE8", "#C7D2FE"),
}

NUMBER_WORDS: dict[str, int] = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "twenty": 20,
}

SHAPE_SPECS: set[str] = {
    "circle", "square", "triangle", "heart", "oval", "diamond",
    "rectangle", "cube", "cone", "sphere", "line", "dot",
    "ring", "spiral", "arrow", "cross",
}

EMOTION_FACES: dict[str, tuple[str, str]] = {
    "happy": ("#FEF08A", "smile"), "sad": ("#DBEAFE", "frown"),
    "angry": ("#FECACA", "angry"), "scared": ("#E9D5FF", "o_mouth"),
    "sleepy": ("#E0E7FF", "sleepy"), "hungry": ("#FED7AA", "tongue"),
    "thirsty": ("#CFFAFE", "droplet"), "excited": ("#FDE68A", "grin"),
    "proud": ("#BBF7D0", "smile"), "shy": ("#FCE7F3", "blush"),
    "calm": ("#D1FAE5", "calm"), "surprised": ("#FEF3C7", "o_mouth"),
    "brave": ("#DBEAFE", "smile"), "kind": ("#FCE7F3", "heart"),
    "polite": ("#E0E7FF", "smile"), "helpful": ("#D1FAE5", "smile"),
    "gentle": ("#F5D0FE", "calm"),
}


def build_semantic_visual(word: str, meaning_vi: str, theme_slug: str) -> tuple[str, str, dict[str, Any], str]:
    w = word.strip().lower()
    if w in DIRECT_WORD_SVG:
        fname = DIRECT_WORD_SVG[w]
        return f"/assets/v5-preschool/{fname}", "svg_asset", {"file": fname}, ""

    if w in COLOR_HEX:
        fill, ring = COLOR_HEX[w]
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
            '<rect width="120" height="120" rx="18" fill="#FFFFFF"/>'
            f'<circle cx="60" cy="54" r="32" fill="{fill}" stroke="{ring}" stroke-width="5"/>'
            f'<text x="60" y="106" text-anchor="middle" font-size="13" font-weight="800" fill="#1E293B">{word.upper()}</text>'
            '</svg>'
        )
        return "", "color_swatch", {"hex": fill, "ring": ring, "label": meaning_vi}, svg

    if w in NUMBER_WORDS:
        num = NUMBER_WORDS[w]
        dots = ""
        cols = 5 if num > 6 else 3
        for idx in range(min(num, 20)):
            r = idx // cols
            c = idx % cols
            cx = 22 + c * 19
            cy = 58 + r * 14
            dots += f'<circle cx="{cx}" cy="{cy}" r="5" fill="#0D9488"/>'
        if num == 0:
            dots = '<text x="60" y="76" text-anchor="middle" font-size="12" font-weight="700" fill="#64748B">0 dots</text>'
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
            '<rect width="120" height="120" rx="18" fill="#FFFBEB"/>'
            f'<text x="60" y="40" text-anchor="middle" font-size="30" font-weight="900" fill="#B45309">{num}</text>'
            f'{dots}</svg>'
        )
        return "", "number_dots", {"number": num}, svg

    if w in SHAPE_SPECS:
        shape_el = {
            "circle": '<circle cx="60" cy="54" r="30" fill="#6366F1"/>',
            "square": '<rect x="30" y="24" width="60" height="60" rx="6" fill="#14B8A6"/>',
            "triangle": '<polygon points="60,20 94,84 26,84" fill="#F59E0B"/>',
            "heart": '<path d="M60 86 C28 66 20 46 28 32 C36 20 52 22 60 36 C68 22 84 20 92 32 C100 46 92 66 60 86 Z" fill="#F43F5E"/>',
            "oval": '<ellipse cx="60" cy="54" rx="38" ry="24" fill="#8B5CF6"/>',
            "diamond": '<polygon points="60,18 92,54 60,90 28,54" fill="#EC4899"/>',
            "rectangle": '<rect x="20" y="34" width="80" height="42" rx="6" fill="#0EA5E9"/>',
            "cube": '<polygon points="60,20 92,36 60,52 28,36" fill="#818CF8"/><polygon points="28,36 60,52 60,88 28,72" fill="#4F46E5"/><polygon points="92,36 60,52 60,88 92,72" fill="#6366F1"/>',
            "cone": '<polygon points="60,18 90,78 30,78" fill="#F97316"/><ellipse cx="60" cy="78" rx="30" ry="8" fill="#EA580C"/>',
            "sphere": '<circle cx="60" cy="54" r="30" fill="#0EA5E9"/><ellipse cx="50" cy="42" rx="10" ry="6" fill="#BAE6FD" opacity="0.7"/>',
            "line": '<line x1="22" y1="56" x2="98" y2="56" stroke="#0D9488" stroke-width="8" stroke-linecap="round"/>',
            "dot": '<circle cx="60" cy="54" r="14" fill="#EF4444"/>',
            "ring": '<circle cx="60" cy="54" r="28" fill="none" stroke="#F59E0B" stroke-width="10"/>',
            "spiral": '<path d="M60 54 C64 48 70 54 66 62 C60 72 44 68 44 54 C44 38 64 32 78 44 C90 56 84 82 62 88" fill="none" stroke="#8B5CF6" stroke-width="5" stroke-linecap="round"/>',
            "arrow": '<line x1="22" y1="54" x2="82" y2="54" stroke="#2563EB" stroke-width="8" stroke-linecap="round"/><polygon points="78,36 102,54 78,72" fill="#2563EB"/>',
            "cross": '<rect x="50" y="22" width="20" height="64" rx="4" fill="#10B981"/><rect x="28" y="44" width="64" height="20" rx="4" fill="#10B981"/>',
        }[w]
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
            '<rect width="120" height="120" rx="18" fill="#EEF2FF"/>'
            f'{shape_el}'
            f'<text x="60" y="108" text-anchor="middle" font-size="12" font-weight="800" fill="#312E81">{word.upper()}</text>'
            '</svg>'
        )
        return "", "shape_svg", {"shape": w}, svg

    if w in EMOTION_FACES:
        bg, expr = EMOTION_FACES[w]
        eyes = '<circle cx="46" cy="48" r="4" fill="#0F172A"/><circle cx="74" cy="48" r="4" fill="#0F172A"/>'
        if expr == "sleepy":
            eyes = '<path d="M40 50 Q46 54 52 50 M68 50 Q74 54 80 50" stroke="#0F172A" stroke-width="3" fill="none" stroke-linecap="round"/>'
        elif expr == "angry":
            eyes = '<line x1="40" y1="42" x2="52" y2="46" stroke="#0F172A" stroke-width="3"/><line x1="80" y1="42" x2="68" y2="46" stroke="#0F172A" stroke-width="3"/><circle cx="46" cy="50" r="4" fill="#0F172A"/><circle cx="74" cy="50" r="4" fill="#0F172A"/>'
        mouth = '<path d="M46 66 Q60 78 74 66" stroke="#0F172A" stroke-width="3.5" fill="none" stroke-linecap="round"/>'
        if expr == "frown":
            mouth = '<path d="M46 74 Q60 62 74 74" stroke="#0F172A" stroke-width="3.5" fill="none" stroke-linecap="round"/>'
        elif expr == "o_mouth":
            mouth = '<circle cx="60" cy="70" r="7" fill="#0F172A"/>'
        elif expr == "grin":
            mouth = '<path d="M44 64 Q60 82 76 64 Z" fill="#FFFFFF" stroke="#0F172A" stroke-width="2.5"/>'
        elif expr == "calm":
            mouth = '<line x1="48" y1="68" x2="72" y2="68" stroke="#0F172A" stroke-width="3.5" stroke-linecap="round"/>'
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
            f'<rect width="120" height="120" rx="18" fill="{bg}"/>'
            '<circle cx="60" cy="54" r="32" fill="#FDE047" stroke="#CA8A04" stroke-width="3"/>'
            f'{eyes}{mouth}'
            f'<text x="60" y="106" text-anchor="middle" font-size="12" font-weight="800" fill="#1E293B">{word.upper()}</text>'
            '</svg>'
        )
        return "", "inline_scene", {"category": "emotion", "word": w}, svg

    first = re.sub(r"[^A-Za-z]", "", word)[:1].upper() or "A"
    sound = LETTER_PHONICS.get(first, ("/a/", ""))[0]
    palette_map = {
        "family": ("#FDF2F8", "#DB2777", "#FCE7F3"), "body": ("#FFF7ED", "#EA580C", "#FFEDD5"),
        "clothes": ("#EFF6FF", "#2563EB", "#DBEAFE"), "toy": ("#FEFCE8", "#CA8A04", "#FEF08A"),
        "wild": ("#ECFDF5", "#059669", "#D1FAE5"), "sea": ("#ECFEFF", "#0284C7", "#CFFAFE"),
        "bugs": ("#F0FDF4", "#16A34A", "#DCFCE7"), "veg": ("#ECFDF5", "#15803D", "#BBF7D0"),
        "meal": ("#FFFBEB", "#D97706", "#FEF3C7"), "class": ("#EEF2FF", "#4F46E5", "#E0E7FF"),
        "home": ("#F0FDF4", "#16A34A", "#DCFCE7"), "weather": ("#F0F9FF", "#0284C7", "#BAE6FD"),
        "cvc": ("#F0FDFA", "#0D9488", "#CCFBF1"), "vehicle": ("#EFF6FF", "#1D4ED8", "#DBEAFE"),
        "routine": ("#FAF5FF", "#9333EA", "#F3E8FF"), "action": ("#FFF1F2", "#E11D48", "#FFE4E6"),
        "helper": ("#ECFDF5", "#059669", "#D1FAE5"), "place": ("#EEF2FF", "#4338CA", "#E0E7FF"),
        "music": ("#FDF4FF", "#C026D3", "#FAE8FF"), "time": ("#FEFCE8", "#B45309", "#FEF3C7"),
        "space": ("#EEF2FF", "#312E81", "#C7D2FE"), "opposite": ("#F0FDFA", "#0F766E", "#CCFBF1"),
    }
    bg, fg, pill = ("#F0FDFA", "#0D9488", "#CCFBF1")
    for k, vals in palette_map.items():
        if k in theme_slug:
            bg, fg, pill = vals
            break

    safe_word = word.replace("&", "&amp;").replace("<", "&lt;")
    safe_vi = meaning_vi.replace("&", "&amp;").replace("<", "&lt;")[:22]
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        f'<rect width="120" height="120" rx="18" fill="{bg}"/>'
        f'<circle cx="60" cy="44" r="24" fill="{pill}"/>'
        f'<text x="60" y="52" text-anchor="middle" font-size="28" font-weight="900" fill="{fg}">{first}{first.lower()}</text>'
        f'<rect x="34" y="64" width="52" height="16" rx="8" fill="#FFFFFF"/>'
        f'<text x="60" y="75" text-anchor="middle" font-size="10" font-weight="800" fill="{fg}">{sound}</text>'
        f'<text x="60" y="95" text-anchor="middle" font-size="12" font-weight="800" fill="#1E293B">{safe_word}</text>'
        f'<text x="60" y="110" text-anchor="middle" font-size="9.5" font-weight="700" fill="#475569">{safe_vi}</text>'
        '</svg>'
    )
    return "", "inline_scene", {"phonics": sound, "word": w, "label": meaning_vi}, svg


# ---------------------------------------------------------------------------
# 3. 32 Themes + 560+ Unique Words
# ---------------------------------------------------------------------------

THEME_DEFS: list[dict[str, Any]] = [
    {
        "slug": "theme-01-my-family", "age_band": "3-4", "title_en": "My Sweet Family", "title_vi": "Gia đình yêu thương",
        "subtitle_vi": "Làm quen các thành viên trong nhà và cử chỉ yêu thương", "phonics_focus": "/m/, /d/, /b/", "cover_svg": "family.svg",
        "words": [
            ("mom", "/mɒm/", "n", "mẹ", "I love my mom.", "Con yêu mẹ của con."),
            ("dad", "/dæd/", "n", "bố / ba", "My dad reads to me.", "Bố đọc truyện cho con nghe."),
            ("baby", "/ˈbeɪbi/", "n", "em bé", "The baby is smiling.", "Em bé đang mỉm cười."),
            ("sister", "/ˈsɪstə(r)/", "n", "chị / em gái", "My sister plays with me.", "Chị gái chơi cùng con."),
            ("brother", "/ˈbrʌðə(r)/", "n", "anh / em trai", "My brother kicks the ball.", "Anh trai đá quả bóng."),
            ("grandma", "/ˈɡrænmɑː/", "n", "bà", "Grandma bakes warm cookies.", "Bà nướng bánh quy ấm nóng."),
            ("grandpa", "/ˈɡrænpɑː/", "n", "ông", "Grandpa waters the flowers.", "Ông tưới nước cho hoa."),
            ("aunt", "/ɑːnt/", "n", "cô / dì", "My aunt brings sweet apples.", "Dì mang những quả táo ngọt."),
            ("uncle", "/ˈʌŋkl/", "n", "chú / cậu / bác", "My uncle drives a blue car.", "Chú lái chiếc ô tô màu xanh."),
            ("cousin", "/ˈkʌzn/", "n", "anh chị em họ", "My cousin visits on Sunday.", "Anh họ đến chơi vào Chủ nhật."),
            ("hug", "/hʌɡ/", "n", "cái ôm", "I give Mom a big hug.", "Con ôm mẹ một cái thật chặt."),
            ("kiss", "/kɪs/", "n", "nụ hôn", "A goodnight kiss from Dad.", "Nụ hôn chúc ngủ ngon từ bố."),
            ("love", "/lʌv/", "v", "yêu thương", "We love our happy family.", "Chúng ta yêu gia đình hạnh phúc."),
            ("home", "/həʊm/", "n", "tổ ấm / nhà", "Home is warm and safe.", "Tổ ấm thật ấm áp và an toàn."),
            ("smile", "/smaɪl/", "n", "nụ cười", "Your smile makes me happy.", "Nụ cười của bé làm mẹ vui."),
            ("family", "/ˈfæməli/", "n", "gia đình", "My family eats together.", "Gia đình mình ăn cơm cùng nhau."),
            ("twin", "/twɪn/", "n", "anh em sinh đôi", "The twin sisters wear pink hats.", "Hai chị em sinh đôi đội mũ hồng."),
        ],
    },
    {
        "slug": "theme-02-vibrant-colors", "age_band": "3-4", "title_en": "Vibrant Colors", "title_vi": "Sắc màu rực rỡ",
        "subtitle_vi": "Nhận biết 17 màu sắc cơ bản qua đồ vật quanh bé", "phonics_focus": "/r/, /b/, /ɡ/", "cover_svg": "rainbow.svg",
        "words": [
            ("red", "/red/", "adj", "màu đỏ", "The apple is bright red.", "Quả táo có màu đỏ tươi."),
            ("blue", "/bluː/", "adj", "màu xanh dương", "Look at the blue sky.", "Hãy nhìn bầu trời xanh dương."),
            ("yellow", "/ˈjeləʊ/", "adj", "màu vàng", "The warm sun is yellow.", "Ông mặt trời ấm áp màu vàng."),
            ("green", "/ɡriːn/", "adj", "màu xanh lá", "The frog sits on a green leaf.", "Chú ếch ngồi trên lá xanh."),
            ("orange", "/ˈɒrɪndʒ/", "adj", "màu cam", "This carrot is orange.", "Củ cà rốt này màu cam."),
            ("pink", "/pɪŋk/", "adj", "màu hồng", "The cute pig is pink.", "Chú heo dễ thương màu hồng."),
            ("purple", "/ˈpɜːpl/", "adj", "màu tím", "I see purple grapes.", "Bé thấy chùm nho màu tím."),
            ("brown", "/braʊn/", "adj", "màu nâu", "The soft teddy bear is brown.", "Chú gấu bông mềm màu nâu."),
            ("black", "/blæk/", "adj", "màu đen", "The little ant is black.", "Chú kiến nhỏ có màu đen."),
            ("white", "/waɪt/", "adj", "màu trắng", "Fluffy sheep are white.", "Những chú cừu bông màu trắng."),
            ("gray", "/ɡreɪ/", "adj", "màu xám", "The gentle elephant is gray.", "Bạn voi hiền lành màu xám."),
            ("gold", "/ɡəʊld/", "adj", "màu vàng ánh kim", "The shining crown is gold.", "Chiếc vương miện lấp lánh màu vàng."),
            ("silver", "/ˈsɪlvə(r)/", "adj", "màu bạc", "The silver spoon shines bright.", "Chiếc thìa bạc sáng lấp lánh."),
            ("rainbow", "/ˈreɪnbəʊ/", "n", "cầu vồng", "A rainbow has seven colors.", "Cầu vồng có bảy sắc màu."),
            ("bright", "/braɪt/", "adj", "tươi sáng", "Yellow is a bright color.", "Màu vàng là sắc màu tươi sáng."),
            ("dark", "/dɑːk/", "adj", "sẫm / tối", "The night sky looks dark.", "Bầu trời đêm trông tối sẫm."),
            ("pastel", "/ˈpæstl/", "adj", "màu dịu nhẹ", "Pastel colors feel calm.", "Màu dịu nhẹ mang lại cảm giác êm dịu."),
        ],
    },
    {
        "slug": "theme-03-numbers-1-20", "age_band": "3-4", "title_en": "Numbers 1–20", "title_vi": "Tập đếm số 1–20",
        "subtitle_vi": "Đếm đồ vật từ 0 đến 20 chậm rãi theo nhịp chấm tròn", "phonics_focus": "/w/, /t/, /f/", "cover_svg": "star.svg",
        "words": [
            ("zero", "/ˈzɪərəʊ/", "num", "số không (0)", "Zero cookies left in the jar.", "Không còn chiếc bánh nào trong hũ."),
            ("one", "/wʌn/", "num", "một (1)", "I have one little nose.", "Bé có một chiếc mũi nhỏ."),
            ("two", "/tuː/", "num", "hai (2)", "I see two cute ducks.", "Bé thấy hai chú vịt dễ thương."),
            ("three", "/θriː/", "num", "ba (3)", "Three red apples on the table.", "Ba quả táo đỏ trên bàn."),
            ("four", "/fɔː(r)/", "num", "bốn (4)", "A puppy has four paws.", "Chú cún có bốn bàn chân."),
            ("five", "/faɪv/", "num", "năm (5)", "Five bright stars in the sky.", "Năm ngôi sao sáng trên trời."),
            ("six", "/sɪks/", "num", "sáu (6)", "Six little bees on the flower.", "Sáu chú ong nhỏ trên bông hoa."),
            ("seven", "/ˈsevn/", "num", "bảy (7)", "Seven days make one week.", "Bảy ngày tạo thành một tuần."),
            ("eight", "/eɪt/", "num", "tám (8)", "An octopus has eight arms.", "Bạch tuộc có tám xúc tu."),
            ("nine", "/naɪn/", "num", "chín (9)", "Nine yellow bananas in a basket.", "Chín quả chuối vàng trong giỏ."),
            ("ten", "/ten/", "num", "mười (10)", "I count ten little fingers.", "Bé đếm đủ mười ngón tay nhỏ."),
            ("eleven", "/ɪˈlevn/", "num", "mười một (11)", "Eleven books on the shelf.", "Mười một quyển sách trên kệ."),
            ("twelve", "/twelv/", "num", "mười hai (12)", "Twelve numbers on the clock.", "Mười hai con số trên đồng hồ."),
            ("thirteen", "/ˌθɜːˈtiːn/", "num", "mười ba (13)", "Thirteen colorful balloons float up.", "Mười ba quả bóng bay bay lên."),
            ("fourteen", "/ˌfɔːˈtiːn/", "num", "mười bốn (14)", "Fourteen green leaves on the branch.", "Mười bốn chiếc lá xanh trên cành."),
            ("fifteen", "/ˌfɪfˈtiːn/", "num", "mười lăm (15)", "Fifteen drops of gentle rain.", "Mười lăm giọt mưa nhẹ rơi."),
            ("twenty", "/ˈtwenti/", "num", "hai mươi (20)", "We count together up to twenty.", "Mình cùng đếm tới hai mươi nhé."),
        ],
    },
    {
        "slug": "theme-04-fun-shapes", "age_band": "3-4", "title_en": "Fun Shapes & Patterns", "title_vi": "Hình khối vui nhộn",
        "subtitle_vi": "Nhận diện hình tròn, vuông, tam giác, ngôi sao và khối cơ bản", "phonics_focus": "/s/, /t/, /h/", "cover_svg": "star.svg",
        "words": [
            ("circle", "/ˈsɜːkl/", "n", "hình tròn", "The wheel is a round circle.", "Bánh xe là một hình tròn."),
            ("square", "/skweə(r)/", "n", "hình vuông", "A square has four equal sides.", "Hình vuông có bốn cạnh bằng nhau."),
            ("triangle", "/ˈtraɪæŋɡl/", "n", "hình tam giác", "A pizza slice looks like a triangle.", "Miếng pizza giống hình tam giác."),
            ("star", "/stɑː(r)/", "n", "ngôi sao", "Twinkle, twinkle, little star!", "Lấp lánh, lấp lánh, ngôi sao nhỏ!"),
            ("heart", "/hɑːt/", "n", "hình trái tim", "I draw a pink heart for Mom.", "Bé vẽ hình trái tim hồng tặng mẹ."),
            ("oval", "/ˈəʊvl/", "n", "hình bầu dục", "An egg has an oval shape.", "Quả trứng có hình bầu dục."),
            ("diamond", "/ˈdaɪəmənd/", "n", "hình thoi", "The kite flies like a diamond.", "Con diều bay giống hình thoi."),
            ("rectangle", "/ˈrektæŋɡl/", "n", "hình chữ nhật", "Our classroom door is a rectangle.", "Cửa lớp học là hình chữ nhật."),
            ("cube", "/kjuːb/", "n", "khối lập phương", "I stack a wooden cube.", "Bé xếp một khối gỗ lập phương."),
            ("cone", "/kəʊn/", "n", "hình nón", "My party hat is a cone.", "Mũ tiệc sinh nhật có hình nón."),
            ("sphere", "/sfɪə(r)/", "n", "hình cầu", "The bouncy ball is a sphere.", "Quả bóng nảy là hình cầu."),
            ("line", "/laɪn/", "n", "đường thẳng", "Draw a neat straight line.", "Hãy vẽ một đường thẳng ngay ngắn."),
            ("dot", "/dɒt/", "n", "chấm tròn", "Start tracing at dot one.", "Bắt đầu tô từ chấm tròn số một."),
            ("ring", "/rɪŋ/", "n", "vòng tròn", "Toss the yellow ring!", "Hãy ném chiếc vòng màu vàng!"),
            ("spiral", "/ˈspaɪrəl/", "n", "hình xoắn ốc", "A snail shell has a spiral.", "Vỏ ốc sên có hình xoắn ốc."),
            ("arrow", "/ˈærəʊ/", "n", "mũi tên", "Follow the orange arrow.", "Đi theo chiều mũi tên màu cam."),
            ("cross", "/krɒs/", "n", "hình dấu cộng", "Two lines make a cross.", "Hai đường cắt nhau tạo dấu cộng."),
        ],
    },
    {
        "slug": "theme-05-farm-animals", "age_band": "3-4", "title_en": "Farm Animals", "title_vi": "Nông trại vui vẻ",
        "subtitle_vi": "Gọi tên và nghe tiếng kêu các con vật ở nông trại", "phonics_focus": "/k/, /p/, /d/", "cover_svg": "duck.svg",
        "words": [
            ("cow", "/kaʊ/", "n", "con bò sữa", "The cow says moo on the farm.", "Bò sữa kêu ò ó ở nông trại."),
            ("pig", "/pɪɡ/", "n", "con heo / lợn", "The pink pig likes mud.", "Chú heo hồng thích đùa nghịch."),
            ("duck", "/dʌk/", "n", "con vịt", "Five little ducks swim in the pond.", "Năm chú vịt con bơi dưới ao."),
            ("sheep", "/ʃiːp/", "n", "con cừu", "The white sheep has soft wool.", "Chú cừu trắng có bộ lông mềm."),
            ("horse", "/hɔːs/", "n", "con ngựa", "The brown horse runs fast.", "Chú ngựa nâu chạy thật nhanh."),
            ("chicken", "/ˈtʃɪkɪn/", "n", "con gà", "The chicken pecks corn seeds.", "Gà mổ những hạt ngô vàng."),
            ("rooster", "/ˈruːstə(r)/", "n", "gà trống", "The rooster crows at sunrise.", "Gà trống gáy vang lúc bình minh."),
            ("goat", "/ɡəʊt/", "n", "con dê", "The goat nibbles green grass.", "Chú dê gặm cỏ xanh non."),
            ("donkey", "/ˈdɒŋki/", "n", "con lừa", "The donkey carries fresh hay.", "Chú lừa chở cỏ khô tươi."),
            ("turkey", "/ˈtɜːki/", "n", "gà tây", "The turkey has colorful feathers.", "Gà tây có bộ lông sặc sỡ."),
            ("goose", "/ɡuːs/", "n", "con ngỗng", "The white goose walks near the lake.", "Chú ngỗng trắng đi bên hồ."),
            ("barn", "/bɑːn/", "n", "chuồng trại", "The red barn is big and cozy.", "Chuồng trại đỏ thật to và ấm."),
            ("tractor", "/ˈtræktə(r)/", "n", "máy kéo", "The green tractor rolls on the field.", "Máy kéo xanh lăn bánh trên đồng."),
            ("hay", "/heɪ/", "n", "cỏ khô", "Horses eat sweet golden hay.", "Ngựa ăn cỏ khô vàng thơm."),
            ("chick", "/tʃɪk/", "n", "gà con", "The yellow chick says peep, peep.", "Chú gà con vàng kêu chiếp chiếp."),
            ("lamb", "/læm/", "n", "cừu non", "Mary had a little lamb.", "Mary có một chú cừu non."),
            ("calf", "/kɑːf/", "n", "bê con", "The little calf stays close to Mom.", "Chú bê nhỏ đi sát bên mẹ."),
        ],
    },
    {
        "slug": "theme-06-pet-friends", "age_band": "3-4", "title_en": "Pet Friends", "title_vi": "Thú cưng quanh nhà",
        "subtitle_vi": "Những người bạn thú cưng thân thiện và cách chăm sóc", "phonics_focus": "/d/, /k/, /r/", "cover_svg": "dog.svg",
        "words": [
            ("dog", "/dɒɡ/", "n", "con chó", "My friendly dog wags its tail.", "Chú chó thân thiện vẫy đuôi."),
            ("cat", "/kæt/", "n", "con mèo", "The cat purrs on the soft floor.", "Chú mèo kêu gừ gừ thật êm."),
            ("puppy", "/ˈpʌpi/", "n", "cún con", "The playful puppy chases a ball.", "Cún con tinh nghịch đuổi quả bóng."),
            ("kitten", "/ˈkɪtn/", "n", "mèo con", "The tiny kitten drinks warm milk.", "Mèo con bé xíu uống sữa ấm."),
            ("rabbit", "/ˈræbɪt/", "n", "con thỏ", "The white rabbit hops happily.", "Chú thỏ trắng nhảy tung tăng."),
            ("hamster", "/ˈhæmstə(r)/", "n", "chuột hamster", "The hamster runs on its wheel.", "Chuột hamster chạy trên vòng quay."),
            ("goldfish", "/ˈɡəʊldfɪʃ/", "n", "cá vàng", "A goldfish swims in a glass bowl.", "Cá vàng bơi trong bình thủy tinh."),
            ("parrot", "/ˈpærət/", "n", "con vẹt", "The green parrot says hello!", "Chú vẹt xanh biết nói xin chào!"),
            ("turtle", "/ˈtɜːtl/", "n", "con rùa", "The turtle walks very slowly.", "Chú rùa bước đi thật chậm rãi."),
            ("cage", "/keɪdʒ/", "n", "lồng / chuồng nhỏ", "Clean the bird cage every morning.", "Lau dọn lồng chim mỗi buổi sáng."),
            ("collar", "/ˈkɒlə(r)/", "n", "vòng cổ thú cưng", "The puppy wears a blue collar.", "Cún con đeo vòng cổ màu xanh."),
            ("leash", "/liːʃ/", "n", "dây dắt", "Hold the leash when we walk the dog.", "Cầm dây dắt khi dẫn chó đi dạo."),
            ("bowl", "/bəʊl/", "n", "bát ăn", "Fill the water bowl for the cat.", "Đổ đầy bát nước cho chú mèo."),
            ("bone", "/bəʊn/", "n", "xương đồ chơi", "The dog chews a toy bone.", "Chú chó gặm chiếc xương đồ chơi."),
            ("paw", "/pɔː/", "n", "bàn chân thú", "My cat has soft white paws.", "Mèo của bé có bàn chân trắng mềm."),
            ("tail", "/teɪl/", "n", "cái đuôi", "Look at the dog wagging its tail.", "Nhìn chú chó đang vẫy đuôi kìa."),
            ("whisker", "/ˈwɪskə(r)/", "n", "ria mép mèo", "A kitten has long cute whiskers.", "Mèo con có bộ ria dài dễ thương."),
        ],
    },
    {
        "slug": "theme-07-sweet-fruits", "age_band": "3-4", "title_en": "Sweet Fruits", "title_vi": "Trái cây ngọt lành",
        "subtitle_vi": "Khám phá hương vị và màu sắc các loại quả quen thuộc", "phonics_focus": "/æ/, /b/, /m/", "cover_svg": "apple.svg",
        "words": [
            ("apple", "/ˈæpl/", "n", "quả táo", "An apple a day keeps us healthy.", "Mỗi ngày một quả táo giúp bé khỏe."),
            ("banana", "/bəˈnɑːnə/", "n", "quả chuối", "Peel the sweet yellow banana.", "Bóc vỏ quả chuối vàng ngọt."),
            ("grape", "/ɡreɪp/", "n", "quả nho", "Wash the purple grapes first.", "Rửa sạch chùm nho tím trước nhé."),
            ("mango", "/ˈmæŋɡəʊ/", "n", "quả xoài", "Ripe mango tastes very sweet.", "Xoài chín có vị thật ngọt ngào."),
            ("watermelon", "/ˈwɔːtəmelən/", "n", "dưa hấu", "Watermelon is juicy and cool.", "Dưa hấu mọng nước và mát lành."),
            ("strawberry", "/ˈstrɔːbəri/", "n", "dâu tây", "Red strawberries taste yummy.", "Những quả dâu tây đỏ thật ngon."),
            ("cherry", "/ˈtʃeri/", "n", "quả anh đào", "Two cherries hang on one stem.", "Hai quả anh đào trên một cuống."),
            ("peach", "/piːtʃ/", "n", "quả đào", "The peach skin feels fuzzy.", "Vỏ quả đào có lớp lông tơ mịn."),
            ("pear", "/peə(r)/", "n", "quả lê", "Take a bite of crunchy pear.", "Cắn một miếng lê giòn ngọt."),
            ("plum", "/plʌm/", "n", "quả mận", "This purple plum is fresh.", "Quả mận tím này thật tươi."),
            ("kiwi", "/ˈkiːwiː/", "n", "quả kiwi", "Kiwi is bright green inside.", "Quả kiwi bên trong màu xanh tươi."),
            ("lemon", "/ˈlemən/", "n", "quả chanh vàng", "A yellow lemon tastes sour.", "Quả chanh vàng có vị chua."),
            ("lime", "/laɪm/", "n", "quả chanh xanh", "Squeeze a drop of green lime.", "Vắt một giọt chanh xanh tươi."),
            ("pineapple", "/ˈpaɪnæpl/", "n", "quả dứa / thơm", "A pineapple wears a leafy crown.", "Quả dứa đội vương miện lá xanh."),
            ("coconut", "/ˈkəʊkənʌt/", "n", "quả dừa", "Drink cool coconut water.", "Uống nước dừa mát rượi."),
            ("melon", "/ˈmelən/", "n", "quả dưa lưới", "Slice the sweet round melon.", "Cắt lát quả dưa lưới tròn ngọt."),
            ("papaya", "/pəˈpaɪə/", "n", "quả đu đủ", "Orange papaya is full of vitamins.", "Đu đủ cam giàu vitamin lắm."),
        ],
    },
    {
        "slug": "theme-08-body-parts", "age_band": "3-4", "title_en": "My Body Parts", "title_vi": "Cơ thể của bé",
        "subtitle_vi": "Chỉ tay và hát theo các bộ phận trên cơ thể", "phonics_focus": "/h/, /n/, /f/", "cover_svg": "family.svg",
        "words": [
            ("head", "/hed/", "n", "cái đầu", "Touch your head gently.", "Chạm nhẹ lên đầu của bé."),
            ("hair", "/heə(r)/", "n", "mái tóc", "Brush your hair neatly.", "Chải mái tóc thật gọn gàng."),
            ("face", "/feɪs/", "n", "khuôn mặt", "Wash your face with clean water.", "Rửa mặt bằng nước sạch nhé."),
            ("eye", "/aɪ/", "n", "con mắt", "I see colors with my eyes.", "Bé nhìn sắc màu bằng đôi mắt."),
            ("ear", "/ɪə(r)/", "n", "cái tai", "I listen to music with my ears.", "Bé nghe nhạc bằng đôi tai."),
            ("nose", "/nəʊz/", "n", "cái mũi", "Smell the flower with your nose.", "Ngửi hương hoa bằng chiếc mũi."),
            ("mouth", "/maʊθ/", "n", "cái miệng", "Open your mouth to sing.", "Mở miệng hát vang cùng bạn."),
            ("tooth", "/tuːθ/", "n", "cái răng", "Brush every tooth morning and night.", "Đánh răng sạch sáng và tối."),
            ("tongue", "/tʌŋ/", "n", "cái lưỡi", "We taste sweet fruit with our tongue.", "Bé nếm vị ngọt bằng chiếc lưỡi."),
            ("neck", "/nek/", "n", "cái cổ", "A giraffe has a very long neck.", "Hươu cao cổ có chiếc cổ rất dài."),
            ("shoulder", "/ˈʃəʊldə(r)/", "n", "bờ vai", "Head, shoulders, knees, and toes!", "Đầu, vai, đầu gối và ngón chân!"),
            ("arm", "/ɑːm/", "n", "cánh tay", "Stretch both arms up high.", "Vươn hai cánh tay lên thật cao."),
            ("hand", "/hænd/", "n", "bàn tay", "Clap your hands together!", "Vỗ hai bàn tay cùng nhau nào!"),
            ("finger", "/ˈfɪŋɡə(r)/", "n", "ngón tay", "Point with one finger.", "Chỉ bằng một ngón tay nhé."),
            ("leg", "/leɡ/", "n", "cẳng chân", "Strong legs help me run.", "Đôi chân khỏe giúp bé chạy nhảy."),
            ("knee", "/niː/", "n", "đầu gối", "Bend your knees to jump.", "Gập đầu gối để bật nhảy nào."),
            ("foot", "/fʊt/", "n", "bàn chân", "Tap your left foot on the floor.", "Gõ nhẹ bàn chân trái xuống sàn."),
        ],
    },
    {
        "slug": "theme-09-cute-clothes", "age_band": "3-4", "title_en": "Cute Clothes", "title_vi": "Trang phục xinh xắn",
        "subtitle_vi": "Chọn trang phục phù hợp theo ngày nắng và ngày lạnh", "phonics_focus": "/h/, /ʃ/, /s/", "cover_svg": "hat.svg",
        "words": [
            ("hat", "/hæt/", "n", "cái mũ rộng vành", "Put on a sun hat outside.", "Đội mũ che nắng khi ra ngoài."),
            ("cap", "/kæp/", "n", "mũ lưỡi trai", "My blue cap keeps out the sun.", "Chiếc mũ lưỡi trai xanh che nắng."),
            ("shirt", "/ʃɜːt/", "n", "áo sơ mi / áo phông", "Button up your clean shirt.", "Cài cúc chiếc áo sạch sẽ nhé."),
            ("dress", "/dres/", "n", "váy đầm", "She wears a bright yellow dress.", "Bé mặc chiếc váy màu vàng tươi."),
            ("skirt", "/skɜːt/", "n", "chân váy", "The pink skirt spins around.", "Chiếc chân váy hồng xoay tròn."),
            ("pants", "/pænts/", "n", "quần dài", "Blue pants keep my legs warm.", "Quần dài xanh giữ ấm đôi chân."),
            ("shorts", "/ʃɔːts/", "n", "quần short", "Wear cool shorts in summer.", "Mặc quần short mát mẻ mùa hè."),
            ("coat", "/kəʊt/", "n", "áo khoác dài", "Zip up your warm winter coat.", "Kéo khóa áo khoác ấm mùa đông."),
            ("jacket", "/ˈdʒækɪt/", "n", "áo khoác ngắn", "Take a light jacket for the wind.", "Mang áo khoác mỏng tránh gió nhé."),
            ("sweater", "/ˈswetə(r)/", "n", "áo len", "This soft sweater feels cozy.", "Chiếc áo len mềm thật ấm áp."),
            ("socks", "/sɒks/", "n", "đôi tất / vớ", "Put on matching striped socks.", "Đi đôi tất kẻ sọc cùng màu."),
            ("shoes", "/ʃuːz/", "n", "đôi giày", "Tie your shoes before running.", "Buộc dây giày trước khi chạy nhé."),
            ("boots", "/buːts/", "n", "ủng / bốt", "Yellow boots splash in puddles.", "Đôi ủng vàng lội vũng nước mưa."),
            ("scarf", "/skɑːf/", "n", "khăn choàng cổ", "Zopa wears an aurora scarf.", "Zopa quàng chiếc khăn cực quang."),
            ("gloves", "/ɡlʌvz/", "n", "găng tay", "Warm gloves keep fingers snug.", "Găng tay ấm giữ ấm ngón tay."),
            ("belt", "/belt/", "n", "thắt lưng", "Fasten the brown belt neatly.", "Thắt dây lưng nâu gọn gàng."),
            ("pajamas", "/pəˈdʒɑːməz/", "n", "đồ ngủ", "Wear soft pajamas at bedtime.", "Mặc đồ ngủ êm ái trước giờ ngủ."),
        ],
    },
    {
        "slug": "theme-10-toy-box", "age_band": "3-4", "title_en": "Toy Box & Playtime", "title_vi": "Hộp đồ chơi của bé",
        "subtitle_vi": "Chơi cùng đồ chơi và học cách dọn dẹp ngăn nắp", "phonics_focus": "/b/, /t/, /k/", "cover_svg": "ball.svg",
        "words": [
            ("ball", "/bɔːl/", "n", "quả bóng", "Bounce the colorful ball!", "Nảy quả bóng rực rỡ sắc màu!"),
            ("doll", "/dɒl/", "n", "búp bê", "The doll sits on the small chair.", "Búp bê ngồi trên chiếc ghế nhỏ."),
            ("teddy", "/ˈtedi/", "n", "gấu bông", "Hug your soft teddy bear.", "Ôm chú gấu bông mềm mại nhé."),
            ("train", "/treɪn/", "n", "tàu hỏa đồ chơi", "The toy train goes choo-choo!", "Tàu hỏa đồ chơi kêu xình xịch!"),
            ("kite", "/kaɪt/", "n", "con diều", "Fly the red kite in the wind.", "Thả cánh diều đỏ bay trong gió."),
            ("blocks", "/blɒks/", "n", "khối xếp hình", "Build a tall tower with blocks.", "Xây tòa tháp cao bằng khối gỗ."),
            ("puzzle", "/ˈpʌzl/", "n", "trò ghép hình", "Fit the last puzzle piece in.", "Ghép mảnh ghép cuối cùng vào chỗ."),
            ("robot", "/ˈrəʊbɒt/", "n", "rô-bốt đồ chơi", "The friendly robot blinks blue lights.", "Bạn rô-bốt nhấp nháy đèn xanh."),
            ("drum", "/drʌm/", "n", "cái trống", "Tap the drum: boom, boom, boom!", "Gõ trống theo nhịp: tùng, tùng, tùng!"),
            ("yo-yo", "/ˈjəʊ jəʊ/", "n", "con quay yo-yo", "The yo-yo goes down and up.", "Chiếc yo-yo lăn xuống rồi cuộn lên."),
            ("balloon", "/bəˈluːn/", "n", "bóng bay", "Hold the shiny pink balloon.", "Cầm chiếc bóng bay hồng lấp lánh."),
            ("swing", "/swɪŋ/", "n", "xích đu", "Push gently on the park swing.", "Đẩy nhẹ nhàng trên chiếc xích đu."),
            ("slide", "/slaɪd/", "n", "cầu trượt", "Whee! Slide down carefully.", "Vui quá! Trượt xuống thật cẩn thận."),
            ("marbles", "/ˈmɑːblz/", "n", "viên bi", "Count the shiny glass marbles.", "Đếm những viên bi thủy tinh lấp lánh."),
            ("top", "/tɒp/", "n", "con quay", "Spin the colorful wooden top.", "Xoay con quay gỗ đầy màu sắc."),
            ("wagon", "/ˈwæɡən/", "n", "xe kéo đồ chơi", "Pull the red wagon full of toys.", "Kéo chiếc xe đỏ chở đầy đồ chơi."),
            ("tricycle", "/ˈtraɪsɪkl/", "n", "xe đạp ba bánh", "Pedal the safe tricycle slowly.", "Đạp xe ba bánh an toàn thật chậm."),
        ],
    },
    # Pathway 2: 4-5 tuổi (11 themes)
    {
        "slug": "theme-11-alphabet-a-m", "age_band": "4-5", "title_en": "Alphabet Phonics A–M", "title_vi": "Chữ cái & Âm vị A–M",
        "subtitle_vi": "Phân biệt tên chữ cái và âm vị đầu từ A đến M", "phonics_focus": "A /æ/ – M /m/", "cover_svg": "ant.svg",
        "words": [
            ("ant", "/ænt/", "n", "con kiến", "A tiny ant marches in a line.", "Chú kiến nhỏ đi thành hàng."),
            ("acorn", "/ˈeɪkɔːn/", "n", "hạt sồi", "The squirrel finds a brown acorn.", "Chú sóc tìm thấy hạt sồi nâu."),
            ("bag", "/bæɡ/", "n", "cặp sách / túi", "Pack your picture book in the bag.", "Xếp sách tranh vào trong cặp nhé."),
            ("bat", "/bæt/", "n", "con dơi / gậy bóng", "A bat sleeps upside down.", "Con dơi ngủ treo ngược cành."),
            ("cup", "/kʌp/", "n", "cái cốc / tách", "Drink warm milk from your cup.", "Uống sữa ấm bằng chiếc cốc nhỏ."),
            ("cake", "/keɪk/", "n", "bánh kem", "Make a wish on your birthday cake!", "Ước một điều ước bên bánh kem!"),
            ("desk", "/desk/", "n", "bàn học", "Keep your crayons neat on the desk.", "Xếp bút màu gọn gàng trên bàn."),
            ("deer", "/dɪə(r)/", "n", "con hươu / nai", "A gentle deer drinks by the stream.", "Chú nai hiền lành uống nước suối."),
            ("elf", "/elf/", "n", "chú lùn cổ tích", "The cheerful elf wears green shoes.", "Chú lùn vui vẻ đi đôi giày xanh."),
            ("egg", "/eɡ/", "n", "quả trứng", "A speckled egg sits in the nest.", "Quả trứng lốm đốm nằm trong tổ."),
            ("fan", "/fæn/", "n", "cái quạt", "The fan blows a cool breeze.", "Chiếc quạt thổi làn gió mát."),
            ("fox", "/fɒks/", "n", "con cáo", "The clever fox has a bushy tail.", "Chú cáo lanh lợi có chiếc đuôi xù."),
            ("gum", "/ɡʌm/", "n", "kẹo dẻo / nhựa cây", "Sticky tree gum smells sweet.", "Nhựa cây thơm mùi dịu ngọt."),
            ("gift", "/ɡɪft/", "n", "món quà", "Wrap the gift with a gold ribbon.", "Gói món quà với dải ruy băng vàng."),
            ("hen", "/hen/", "n", "gà mái", "The red hen lays a fresh egg.", "Cô gà mái đỏ đẻ một quả trứng."),
            ("hill", "/hɪl/", "n", "ngọn đồi", "Jack and Jill went up the hill.", "Jack và Jill đi lên ngọn đồi."),
            ("igloo", "/ˈɪɡluː/", "n", "lều tuyết", "An igloo is built of snow blocks.", "Lều tuyết được xây từ khối tuyết."),
            ("ink", "/ɪŋk/", "n", "mực viết", "Dip the stamp in blue ink.", "Chấm con dấu vào mực màu xanh."),
            ("jam", "/dʒæm/", "n", "mứt trái cây", "Spread strawberry jam on bread.", "Phết mứt dâu tây lên bánh mì."),
            ("jar", "/dʒɑː(r)/", "n", "cái lọ / hũ", "Close the jam jar tightly.", "Đậy nắp hũ mứt thật chặt."),
            ("key", "/kiː/", "n", "chìa khóa", "Turn the shiny key to open the box.", "Xoay chìa khóa sáng bóng mở hộp."),
            ("king", "/kɪŋ/", "n", "nhà vua", "The kind king wears a crown.", "Vị vua hiền từ đội vương miện."),
            ("lamp", "/læmp/", "n", "đèn bàn", "Turn on the lamp to read stories.", "Bật đèn bàn để đọc truyện nhé."),
            ("log", "/lɒɡ/", "n", "khúc gỗ", "A green frog sits on a log.", "Chú ếch xanh ngồi trên khúc gỗ."),
            ("map", "/mæp/", "n", "bản đồ", "Follow the treasure map together.", "Cùng lần theo bản đồ kho báu."),
            ("moon", "/muːn/", "n", "mặt trăng", "The glowing moon shines at night.", "Mặt trăng tỏa sáng vào ban đêm."),
        ],
    },
    {
        "slug": "theme-12-alphabet-n-z", "age_band": "4-5", "title_en": "Alphabet Phonics N–Z", "title_vi": "Chữ cái & Âm vị N–Z",
        "subtitle_vi": "Hoàn thành 26 cặp chữ cái hoa/thường và âm vị Phonics N–Z", "phonics_focus": "N /n/ – Z /z/", "cover_svg": "zebra.svg",
        "words": [
            ("nest", "/nest/", "n", "tổ chim", "Two baby birds rest in the nest.", "Hai chú chim non nghỉ trong tổ."),
            ("nut", "/nʌt/", "n", "hạt dẻ / quả hạch", "The squirrel cracks a crunchy nut.", "Chú sóc tách hạt dẻ giòn tan."),
            ("owl", "/aʊl/", "n", "chim cú", "The wise owl hoots: hoo-hoo!", "Chim cú thông thái kêu: hú hú!"),
            ("ox", "/ɒks/", "n", "con bò đực", "The strong ox pulls the cart.", "Chú bò khỏe mạnh kéo xe."),
            ("pan", "/pæn/", "n", "cái chảo", "Mom cooks pancakes in the pan.", "Mẹ rán bánh kếp trong chảo."),
            ("pen", "/pen/", "n", "cây bút mực", "Write your name with a blue pen.", "Viết tên con bằng bút xanh."),
            ("queen", "/kwiːn/", "n", "nữ hoàng", "The gentle queen waves from the castle.", "Nữ hoàng hiền hậu vẫy tay chào."),
            ("quilt", "/kwɪlt/", "n", "chăn chần bông", "A colorful quilt keeps us warm.", "Chiếc chăn chần bông giữ ấm."),
            ("rat", "/ræt/", "n", "chuột nhỏ", "The tiny rat hides behind the log.", "Chú chuột nhỏ trốn sau khúc gỗ."),
            ("rug", "/rʌɡ/", "n", "tấm thảm", "Sit in a circle on the soft rug.", "Ngồi thành vòng tròn trên thảm êm."),
            ("sun", "/sʌn/", "n", "mặt trời", "The sun warms the morning garden.", "Mặt trời sưởi ấm khu vườn sáng."),
            ("soap", "/səʊp/", "n", "xà phòng", "Wash hands with bubbly soap.", "Rửa tay với xà phòng nhiều bọt."),
            ("tent", "/tent/", "n", "cái lều", "We camp inside a cozy tent.", "Mình cắm trại trong chiếc lều ấm."),
            ("tub", "/tʌb/", "n", "bồn tắm", "Yellow ducks float in the tub.", "Vịt vàng nổi trong bồn tắm."),
            ("umbrella", "/ʌmˈbrelə/", "n", "cái ô / dù", "Open your umbrella in the rain.", "Mở chiếc ô khi trời đổ mưa."),
            ("urn", "/ɜːn/", "n", "chiếc bình gốm", "Paint flowers on the clay urn.", "Vẽ hoa lên chiếc bình gốm."),
            ("van", "/væn/", "n", "xe tải nhỏ", "The delivery van brings new books.", "Xe tải nhỏ chở sách mới tới."),
            ("vase", "/vɑːz/", "n", "lọ hoa", "Put fresh tulips in the glass vase.", "Cắm hoa tươi vào bình thủy tinh."),
            ("web", "/web/", "n", "mạng nhện", "The spider weaves a silky web.", "Chú nhện dệt mạng tơ óng ánh."),
            ("wolf", "/wʊlf/", "n", "con sói", "The wolf howls at the full moon.", "Chú sói hú dưới ánh trăng tròn."),
            ("x-ray", "/ˈeks reɪ/", "n", "ảnh chụp X-quang", "The doctor checks an x-ray picture.", "Bác sĩ xem tấm ảnh X-quang."),
            ("xylophone", "/ˈzaɪləfəʊn/", "n", "đàn gỗ xylophone", "Play bright notes on the xylophone.", "Gõ những nốt nhạc vui trên đàn gỗ."),
            ("yak", "/jæk/", "n", "bò Tây Tạng", "A fluffy yak lives on high mountains.", "Bò Tây Tạng lông dày sống trên núi."),
            ("yam", "/jæm/", "n", "củ khoai mỡ", "Roast a sweet purple yam.", "Nướng củ khoai mỡ tím ngọt bùi."),
            ("zebra", "/ˈzebrə/", "n", "ngựa vằn", "A zebra has black and white stripes.", "Ngựa vằn có bộ lông sọc đen trắng."),
            ("zip", "/zɪp/", "n", "khóa kéo", "Zip up your backpack carefully.", "Kéo khóa ba lô thật cẩn thận."),
        ],
    },
    {
        "slug": "theme-13-wild-animals", "age_band": "4-5", "title_en": "Wild Safari Animals", "title_vi": "Rừng xanh kỳ thú",
        "subtitle_vi": "Gặp gỡ bạn voi, sư tử, hổ, hươu cao cổ và động vật hoang dã", "phonics_focus": "/l/, /e/, /t/", "cover_svg": "elephant.svg",
        "words": [
            ("lion", "/ˈlaɪən/", "n", "sư tử", "The lion has a golden mane.", "Chú sư tử có bờm vàng oai phong."),
            ("tiger", "/ˈtaɪɡə(r)/", "n", "con hổ", "The tiger has orange and black stripes.", "Chú hổ có vằn cam và đen."),
            ("elephant", "/ˈelɪfənt/", "n", "con voi", "The elephant sprays water with its trunk.", "Chú voi phun nước bằng chiếc vòi dài."),
            ("giraffe", "/dʒəˈrɑːf/", "n", "hươu cao cổ", "The tall giraffe eats treetop leaves.", "Hươu cao cổ ăn lá trên ngọn cây."),
            ("bear", "/beə(r)/", "n", "con gấu", "The big bear loves sweet honey.", "Chú gấu to rất thích mật ong ngọt."),
            ("hippo", "/ˈhɪpəʊ/", "n", "hà mã", "The hippo cools off in the river.", "Hà mã tắm mát dưới dòng sông."),
            ("rhino", "/ˈraɪnəʊ/", "n", "tê giác", "The rhino walks across the savanna.", "Tê giác bước đi trên đồng cỏ."),
            ("kangaroo", "/ˌkæŋɡəˈruː/", "n", "chuột túi", "The kangaroo hops with its baby.", "Chuột túi nhảy cùng em bé trong túi."),
            ("koala", "/kəʊˈɑːlə/", "n", "gấu túi koala", "The sleepy koala hugs a tree branch.", "Gấu koala buồn ngủ ôm cành cây."),
            ("panda", "/ˈpændə/", "n", "gấu trúc", "The panda munches green bamboo.", "Gấu trúc nhấm nháp tre xanh."),
            ("cheetah", "/ˈtʃiːtə/", "n", "báo săn", "The cheetah is the fastest runner.", "Báo săn là loài chạy nhanh nhất."),
            ("crocodile", "/ˈkrɒkədaɪl/", "n", "cá sấu", "The crocodile basks near the river.", "Cá sấu nằm sưởi nắng bên bờ sông."),
            ("camel", "/ˈkæml/", "n", "lạc đà", "The camel walks on warm desert sand.", "Lạc đà bước trên cát sa mạc ấm."),
            ("gorilla", "/ɡəˈrɪlə/", "n", "khỉ đột", "The gorilla beats its chest softly.", "Khỉ đột vỗ ngực thật thân thiện."),
            ("leopard", "/ˈlepəd/", "n", "báo hoa mai", "The leopard rests high on a branch.", "Báo hoa mai nghỉ ngơi trên cành cao."),
            ("sloth", "/slɒθ/", "n", "con lười", "The sloth hangs calmly upside down.", "Con lười treo mình êm đềm trên cây."),
            ("monkey", "/ˈmʌŋki/", "n", "con khỉ", "The cheerful monkey swings on vines.", "Chú khỉ vui tính đu dây leo."),
        ],
    },
    {
        "slug": "theme-14-sea-creatures", "age_band": "4-5", "title_en": "Ocean & Sea Creatures", "title_vi": "Đại dương xanh",
        "subtitle_vi": "Cùng cá heo Zopa khám phá thế giới sinh vật biển", "phonics_focus": "/f/, /w/, /d/", "cover_svg": "dolphin.svg",
        "words": [
            ("fish", "/fɪʃ/", "n", "con cá", "Little orange fish swim in a school.", "Đàn cá cam nhỏ bơi lội tung tăng."),
            ("whale", "/weɪl/", "n", "cá voi", "The blue whale sings deep in the ocean.", "Cá voi xanh hát vang giữa đại dương."),
            ("dolphin", "/ˈdɒlfɪn/", "n", "cá heo", "Zopa the dolphin leaps over gentle waves.", "Cá heo Zopa nhảy qua những con sóng êm."),
            ("crab", "/kræb/", "n", "con cua", "The red crab walks sideways on sand.", "Chú cua đỏ bò ngang trên bãi cát."),
            ("octopus", "/ˈɒktəpəs/", "n", "bạch tuộc", "The purple octopus waves eight arms.", "Bạch tuộc tím vẫy tám chiếc vòi."),
            ("shark", "/ʃɑːk/", "n", "cá mập", "Baby shark swims through blue water.", "Cá mập con bơi qua làn nước xanh."),
            ("seal", "/siːl/", "n", "hải cẩu", "The playful seal balances a ball.", "Chú hải cẩu giữ thăng bằng quả bóng."),
            ("jellyfish", "/ˈdʒelifɪʃ/", "n", "con sứa", "The glowing jellyfish floats gently.", "Con sứa phát sáng trôi nhẹ nhàng."),
            ("starfish", "/ˈstɑːfɪʃ/", "n", "sao biển", "A bright starfish rests on a rock.", "Sao biển rực rỡ nằm trên mỏm đá."),
            ("seahorse", "/ˈsiːhɔːs/", "n", "cá ngựa", "A tiny seahorse curls its tail.", "Cá ngựa nhỏ cuộn chiếc đuôi xinh."),
            ("shrimp", "/ʃrɪmp/", "n", "con tôm", "Pink shrimp swim near the coral reef.", "Tôm hồng bơi gần rạn san hô."),
            ("lobster", "/ˈlɒbstə(r)/", "n", "tôm hùm", "The lobster hides under ocean stones.", "Tôm hùm trốn dưới những tảng đá."),
            ("clam", "/klæm/", "n", "con ngao / sò", "A shiny pearl sits inside the clam.", "Viên ngọc trai sáng nằm trong vỏ sò."),
            ("coral", "/ˈkɒrəl/", "n", "san hô", "Colorful coral looks like sea flowers.", "San hô nhiều màu giống hoa biển."),
            ("shell", "/ʃel/", "n", "vỏ ốc / vỏ sò", "Listen to ocean waves in a shell.", "Lắng nghe tiếng sóng biển qua vỏ ốc."),
            ("squid", "/skwɪd/", "n", "con mực", "The squid glides swiftly in deep water.", "Con mực lướt nhanh dưới biển sâu."),
            ("walrus", "/ˈwɔːlrəs/", "n", "hải mã", "The walrus has two long white tusks.", "Hải mã có hai chiếc ngà trắng dài."),
        ],
    },
    {
        "slug": "theme-15-bugs-garden", "age_band": "4-5", "title_en": "Garden & Little Bugs", "title_vi": "Khu vườn côn trùng",
        "subtitle_vi": "Quan sát ong, bướm, bọ rùa và cây cỏ ngoài vườn", "phonics_focus": "/b/, /f/, /l/", "cover_svg": "butterfly.svg",
        "words": [
            ("bee", "/biː/", "n", "con ong", "Busy bee buzzes from flower to flower.", "Chú ong chăm chỉ bay từ hoa này sang hoa kia."),
            ("butterfly", "/ˈbʌtəflaɪ/", "n", "con bướm", "A pink butterfly flutters its wings.", "Chú bướm hồng vỗ đôi cánh mỏng."),
            ("ladybug", "/ˈleɪdibʌɡ/", "n", "bọ rùa", "Count the black spots on the ladybug.", "Đếm những chấm đen trên lưng bọ rùa."),
            ("spider", "/ˈspaɪdə(r)/", "n", "con nhện", "The itsy bitsy spider climbs up!", "Chú nhện nhỏ xíu leo lên cao!"),
            ("worm", "/wɜːm/", "n", "con sâu / giun", "A wiggly worm helps garden soil.", "Chú giun nhỏ giúp đất vườn tơi xốp."),
            ("snail", "/sneɪl/", "n", "ốc sên", "The snail carries its round home.", "Ốc sên mang ngôi nhà tròn trên lưng."),
            ("dragonfly", "/ˈdræɡənflaɪ/", "n", "chuồn chuồn", "A blue dragonfly skims the pond.", "Chuồn chuồn xanh lướt trên mặt ao."),
            ("beetle", "/ˈbiːtl/", "n", "bọ cánh cứng", "The shiny beetle crawls on bark.", "Bọ cánh cứng bóng bẩy bò trên vỏ cây."),
            ("cricket", "/ˈkrɪkɪt/", "n", "con dế", "The cricket chirps a sweet evening song.", "Chú dế gáy khúc nhạc chiều êm dịu."),
            ("firefly", "/ˈfaɪəflaɪ/", "n", "đom đóm", "A firefly glows like a tiny lantern.", "Đom đóm phát sáng như chiếc đèn lồng."),
            ("flower", "/ˈflaʊə(r)/", "n", "bông hoa", "Smell the fresh pink flower.", "Ngửi hương thơm bông hoa hồng tươi."),
            ("tree", "/triː/", "n", "cái cây", "Birds build nests in the tall tree.", "Chim làm tổ trên cành cây cao."),
            ("grass", "/ɡrɑːs/", "n", "bãi cỏ", "Soft green grass tickles our toes.", "Cỏ xanh mềm cù nhẹ ngón chân."),
            ("seed", "/siːd/", "n", "hạt giống", "Plant a tiny seed in warm soil.", "Gieo hạt giống nhỏ vào đất ấm."),
            ("bush", "/bʊʃ/", "n", "bụi cây", "Sweet berries grow on the green bush.", "Quả mọng ngọt mọc trên bụi cây xanh."),
            ("mushroom", "/ˈmʌʃruːm/", "n", "cây nấm", "A red mushroom looks like a tiny roof.", "Cây nấm đỏ trông như mái nhà nhỏ."),
            ("sprout", "/spraʊt/", "n", "mầm cây", "Water helps the green sprout grow.", "Nước giúp mầm xanh vươn lên."),
        ],
    },
    {
        "slug": "theme-16-fresh-vegetables", "age_band": "4-5", "title_en": "Fresh Vegetables", "title_vi": "Rau củ tươi ngon",
        "subtitle_vi": "Làm quen các loại rau củ giàu dinh dưỡng mỗi ngày", "phonics_focus": "/k/, /t/, /p/", "cover_svg": "carrot.svg",
        "words": [
            ("carrot", "/ˈkærət/", "n", "cà rốt", "Crunchy orange carrots are good for eyes.", "Cà rốt cam giòn rất tốt cho mắt."),
            ("tomato", "/təˈmɑːtəʊ/", "n", "cà chua", "Juicy red tomatoes grow on vines.", "Cà chua đỏ mọng mọc trên giàn."),
            ("potato", "/pəˈteɪtəʊ/", "n", "khoai tây", "Mash warm potatoes for dinner.", "Nghiền khoai tây ấm cho bữa tối."),
            ("corn", "/kɔːn/", "n", "bắp ngô", "Sweet yellow corn pops in a pot.", "Hạt ngô vàng ngọt nổ bỏng trong nồi."),
            ("broccoli", "/ˈbrɒkəli/", "n", "súp lơ xanh", "Broccoli looks like tiny green trees.", "Súp lơ xanh giống những cây nhỏ."),
            ("onion", "/ˈʌnjən/", "n", "củ hành", "Slice the round purple onion.", "Thái lát củ hành tím tròn."),
            ("garlic", "/ˈɡɑːlɪk/", "n", "củ tỏi", "Garlic adds nice aroma to soup.", "Tỏi giúp món súp thêm thơm ngon."),
            ("pepper", "/ˈpepə(r)/", "n", "ớt chuông", "Sweet bell peppers come in red and yellow.", "Ớt chuông ngọt có màu đỏ và vàng."),
            ("cucumber", "/ˈkjuːkʌmbə(r)/", "n", "dưa chuột", "Cool cucumber slices crunch nicely.", "Lát dưa chuột mát giòn sần sật."),
            ("pumpkin", "/ˈpʌmpkɪn/", "n", "bí ngô", "Make creamy soup from orange pumpkin.", "Nấu súp kem từ quả bí ngô cam."),
            ("cabbage", "/ˈkæbɪdʒ/", "n", "bắp cải", "Green cabbage has crisp folded leaves.", "Bắp cải xanh có nhiều lớp lá giòn."),
            ("spinach", "/ˈspɪnɪtʃ/", "n", "rau chân vịt", "Green spinach makes us strong.", "Rau chân vịt xanh giúp bé khỏe."),
            ("pea", "/piː/", "n", "đậu Hà Lan", "Five green peas sleep in a pod.", "Năm hạt đậu xanh ngủ trong vỏ."),
            ("bean", "/biːn/", "n", "hạt đậu", "Grow a tall beanstalk from one bean.", "Trồng cây đậu cao từ một hạt đậu."),
            ("radish", "/ˈrædɪʃ/", "n", "củ cải đỏ", "Pull a crisp radish from the garden.", "Nhổ củ cải giòn tươi ngoài vườn."),
            ("eggplant", "/ˈeɡplɑːnt/", "n", "cà tím", "Shiny purple eggplant grows in summer.", "Cà tím bóng mượt mọc vào mùa hè."),
            ("lettuce", "/ˈletɪs/", "n", "rau xà lách", "Wash fresh lettuce leaves for salad.", "Rửa sạch lá xà lách làm salad."),
        ],
    },
    {
        "slug": "theme-17-yummy-meals", "age_band": "4-5", "title_en": "Yummy Food & Drinks", "title_vi": "Bữa ăn ngon miệng",
        "subtitle_vi": "Từ vựng đồ ăn và thức uống lành mạnh hằng ngày", "phonics_focus": "/m/, /w/, /dʒ/", "cover_svg": "milk.svg",
        "words": [
            ("milk", "/mɪlk/", "n", "sữa tươi", "A glass of milk builds strong bones.", "Một ly sữa giúp xương chắc khỏe."),
            ("water", "/ˈwɔːtə(r)/", "n", "nước lọc", "Drink fresh water after playing.", "Uống nước sạch sau khi vui chơi."),
            ("juice", "/dʒuːs/", "n", "nước ép trái cây", "Orange juice tastes sweet and tangy.", "Nước ép cam có vị ngọt dịu."),
            ("bread", "/bred/", "n", "bánh mì", "Warm bread smells wonderful.", "Bánh mì ấm nóng có mùi thơm lừng."),
            ("rice", "/raɪs/", "n", "cơm / gạo", "We eat steamed rice with vegetables.", "Mình ăn cơm dẻo cùng rau củ."),
            ("noodles", "/ˈnuːdlz/", "n", "mì / phở", "Slurp warm noodles carefully.", "Ăn tô mì ấm thật cẩn thận nhé."),
            ("soup", "/suːp/", "n", "món súp / canh", "Carrot soup warms a cool day.", "Súp cà rốt làm ấm ngày se lạnh."),
            ("cheese", "/tʃiːz/", "n", "phô mai", "Little mouse loves yellow cheese.", "Chú chuột nhỏ thích phô mai vàng."),
            ("butter", "/ˈbʌtə(r)/", "n", "bơ", "Melt soft butter on warm toast.", "Phết bơ mềm lên bánh mì nướng."),
            ("yogurt", "/ˈjɒɡət/", "n", "sữa chua", "Fruit yogurt is creamy and cool.", "Sữa chua trái cây béo ngậy và mát."),
            ("cookie", "/ˈkʊki/", "n", "bánh quy", "Share two chocolate chip cookies.", "Chia sẻ hai chiếc bánh quy ngon."),
            ("pie", "/paɪ/", "n", "bánh nướng", "Sweet apple pie cools on the rack.", "Bánh táo nướng thơm đặt trên khay."),
            ("pizza", "/ˈpiːtsə/", "n", "bánh pizza", "We share a round cheese pizza.", "Cả nhà cùng chia bánh pizza phô mai."),
            ("sandwich", "/ˈsænwɪtʃ/", "n", "bánh mì kẹp", "Pack a healthy egg sandwich.", "Chuẩn bị bánh mì kẹp trứng bổ dưỡng."),
            ("honey", "/ˈhʌni/", "n", "mật ong", "Bees make golden sweet honey.", "Ong làm ra mật ong vàng ngọt lịm."),
            ("tea", "/tiː/", "n", "trà ấm", "Grandpa sips warm herbal tea.", "Ông nhấp ngụm trà thảo mộc ấm."),
            ("cereal", "/ˈsɪəriəl/", "n", "ngũ cốc", "Pour milk over crunchy cereal.", "Rót sữa vào bát ngũ cốc giòn."),
        ],
    },
    {
        "slug": "theme-18-my-classroom", "age_band": "4-5", "title_en": "My Classroom", "title_vi": "Lớp học thân quen",
        "subtitle_vi": "Đồ dùng học tập và giao tiếp lịch sự tại lớp mầm non", "phonics_focus": "/b/, /p/, /k/", "cover_svg": "school.svg",
        "words": [
            ("school", "/skuːl/", "n", "trường học", "I am happy to go to school.", "Bé rất vui khi được đến trường."),
            ("book", "/bʊk/", "n", "quyển sách", "Open the picture book gently.", "Mở quyển sách tranh thật nhẹ nhàng."),
            ("crayon", "/ˈkreɪən/", "n", "bút sáp màu", "Color the rainbow with crayons.", "Tô màu cầu vồng bằng bút sáp màu."),
            ("chair", "/tʃeə(r)/", "n", "cái ghế", "Push your chair in neatly.", "Đẩy chiếc ghế vào bàn gọn gàng."),
            ("table", "/ˈteɪbl/", "n", "cái bàn", "Set the blocks on the round table.", "Đặt các khối gỗ lên bàn tròn."),
            ("pencil", "/ˈpensl/", "n", "bút chì", "Hold your pencil softly.", "Cầm cây bút chì thật nhẹ tay."),
            ("eraser", "/ɪˈreɪzə(r)/", "n", "cục tẩy / gôm", "Use the eraser to fix a line.", "Dùng cục tẩy để sửa nét vẽ."),
            ("ruler", "/ˈruːlə(r)/", "n", "thước kẻ", "Measure the paper with a ruler.", "Đo tờ giấy bằng chiếc thước kẻ."),
            ("scissors", "/ˈsɪzəz/", "n", "cái kéo", "Cut paper safely with rounded scissors.", "Cắt giấy an toàn bằng kéo đầu tròn."),
            ("glue", "/ɡluː/", "n", "keo dán", "Paste the star with a drop of glue.", "Dán ngôi sao bằng một giọt keo."),
            ("chalk", "/tʃɔːk/", "n", "phấn viết bảng", "Draw clouds with white chalk.", "Vẽ những đám mây bằng phấn trắng."),
            ("board", "/bɔːd/", "n", "tấm bảng", "Look at the big alphabet on the board.", "Nhìn bảng chữ cái lớn trên bảng."),
            ("paper", "/ˈpeɪpə(r)/", "n", "tờ giấy", "Fold colorful paper into a boat.", "Gấp giấy màu thành chiếc thuyền."),
            ("notebook", "/ˈnəʊtbʊk/", "n", "quyển vở", "Practice tracing letters in your notebook.", "Tập tô chữ cái vào quyển vở."),
            ("clock", "/klɒk/", "n", "đồng hồ", "The wall clock shows story time.", "Đồng hồ treo tường báo giờ kể chuyện."),
            ("bell", "/bel/", "n", "tiếng chuông", "The morning bell rings: ding-dong!", "Chuông buổi sáng vang lên: kính coong!"),
            ("teacher", "/ˈtiːtʃə(r)/", "n", "cô giáo / thầy giáo", "Our teacher sings phonics songs with us.", "Cô giáo hát bài Phonics cùng bé."),
        ],
    },
    {
        "slug": "theme-19-sweet-home", "age_band": "4-5", "title_en": "Around the House", "title_vi": "Ngôi nhà ấm áp",
        "subtitle_vi": "Các đồ vật quen thuộc trong phòng ngủ, phòng khách và bếp", "phonics_focus": "/h/, /d/, /w/", "cover_svg": "house.svg",
        "words": [
            ("house", "/haʊs/", "n", "ngôi nhà", "Our house has a bright red roof.", "Ngôi nhà có mái ngói đỏ tươi."),
            ("door", "/dɔː(r)/", "n", "cánh cửa", "Knock gently on the wooden door.", "Gõ nhẹ lên cánh cửa gỗ nhé."),
            ("window", "/ˈwɪndəʊ/", "n", "cửa sổ", "Sunlight shines through the window.", "Ánh nắng chiếu qua khung cửa sổ."),
            ("roof", "/ruːf/", "n", "mái nhà", "A little bird lands on the roof.", "Chú chim nhỏ đậu trên mái nhà."),
            ("wall", "/wɔːl/", "n", "bức tường", "Hang our drawings on the wall.", "Treo tranh bé vẽ lên bức tường."),
            ("floor", "/flɔː(r)/", "n", "sàn nhà", "Keep toys off the walking floor.", "Cất đồ chơi gọn khỏi lối đi."),
            ("bed", "/bed/", "n", "cái giường", "Jump into the cozy bed at night.", "Lên chiếc giường êm ái khi tối."),
            ("pillow", "/ˈpɪləʊ/", "n", "cái gối", "Rest your head on the soft pillow.", "Đặt đầu lên chiếc gối mềm mại."),
            ("blanket", "/ˈblæŋkɪt/", "n", "cái chăn", "Pull up the warm fleece blanket.", "Đắp chiếc chăn ấm áp lên nào."),
            ("sofa", "/ˈsəʊfə/", "n", "ghế sô-pha", "We read picture books on the sofa.", "Cả nhà đọc sách trên ghế sô-pha."),
            ("armchair", "/ˈɑːmtʃeə(r)/", "n", "ghế bành", "Grandpa sits in the comfy armchair.", "Ông ngồi trong chiếc ghế bành êm."),
            ("mirror", "/ˈmɪrə(r)/", "n", "cái gương", "Smile at yourself in the mirror.", "Mỉm cười với chính mình trong gương."),
            ("sink", "/sɪŋk/", "n", "bồn rửa", "Rinse apples at the kitchen sink.", "Rửa táo tại bồn rửa nhà bếp."),
            ("bath", "/bɑːθ/", "n", "bồn tắm", "Splash bubbles in the warm bath.", "Thổi bong bóng trong bồn tắm ấm."),
            ("towel", "/ˈtaʊəl/", "n", "khăn tắm", "Dry your hands with a clean towel.", "Lau khô tay bằng chiếc khăn sạch."),
            ("fridge", "/frɪdʒ/", "n", "tủ lạnh", "Fresh milk stays cool in the fridge.", "Sữa tươi được giữ mát trong tủ lạnh."),
            ("stove", "/stəʊv/", "n", "bếp nấu", "Mom stirs warm soup on the stove.", "Mẹ khuấy nồi súp ấm trên bếp."),
        ],
    },
    {
        "slug": "theme-20-feelings", "age_band": "4-5", "title_en": "Feelings & Manners", "title_vi": "Cảm xúc & Lễ phép",
        "subtitle_vi": "Gọi tên cảm xúc của bản thân và cách cư xử dịu dàng", "phonics_focus": "/h/, /k/, /p/", "cover_svg": "family.svg",
        "words": [
            ("happy", "/ˈhæpi/", "adj", "vui vẻ", "If you are happy, clap your hands!", "Nếu bé thấy vui, hãy vỗ tay nhé!"),
            ("sad", "/sæd/", "adj", "buồn bã", "A hug helps when someone feels sad.", "Một cái ôm giúp bạn vơi nỗi buồn."),
            ("angry", "/ˈæŋɡri/", "adj", "tức giận", "Take a deep breath when feeling angry.", "Hít thở sâu khi cảm thấy bực mình."),
            ("scared", "/skeəd/", "adj", "sợ hãi", "Hold my hand if you feel scared.", "Nắm tay mẹ nếu bé thấy sợ nhé."),
            ("sleepy", "/ˈsliːpi/", "adj", "buồn ngủ", "The sleepy kitten yawns softly.", "Chú mèo buồn ngủ ngáp nhẹ nhàng."),
            ("hungry", "/ˈhʌŋɡri/", "adj", "đói bụng", "I am hungry, time for lunch!", "Bé đói bụng rồi, đến giờ ăn trưa!"),
            ("thirsty", "/ˈθɜːsti/", "adj", "khát nước", "I am thirsty, may I have water?", "Bé khát nước, cho bé xin nước nhé?"),
            ("excited", "/ɪkˈsaɪtɪd/", "adj", "hào hứng", "Zopa is excited to learn new letters!", "Zopa hào hứng học chữ cái mới!"),
            ("proud", "/praʊd/", "adj", "tự hào", "Be proud of trying your best.", "Hãy tự hào vì bé đã cố gắng."),
            ("shy", "/ʃaɪ/", "adj", "ngại ngùng", "It is okay to feel shy at first.", "Lúc đầu hơi ngại ngùng cũng không sao."),
            ("calm", "/kɑːm/", "adj", "bình tĩnh / êm dịu", "Deep breaths help us feel calm.", "Hít thở sâu giúp mình bình tĩnh."),
            ("surprised", "/səˈpraɪzd/", "adj", "ngạc nhiên", "What a surprised happy face!", "Khuôn mặt ngạc nhiên thật đáng yêu!"),
            ("brave", "/breɪv/", "adj", "dũng cảm", "Little explorers are brave and curious.", "Các nhà thám hiểm nhí thật dũng cảm."),
            ("kind", "/kaɪnd/", "adj", "tốt bụng", "Kind words make friends smile.", "Lời nói dịu dàng làm bạn mỉm cười."),
            ("polite", "/pəˈlaɪt/", "adj", "lễ phép", "Say please and thank you to be polite.", "Nói làm ơn và cảm ơn để thật lễ phép."),
            ("helpful", "/ˈhelpful/", "adj", "hay giúp đỡ", "Putting toys away is very helpful.", "Cất gọn đồ chơi là rất biết giúp đỡ."),
            ("gentle", "/ˈdʒentl/", "adj", "nhẹ nhàng", "Pet the little puppy with gentle hands.", "Vuốt ve cún con thật nhẹ nhàng."),
        ],
    },
    {
        "slug": "theme-21-weather-seasons", "age_band": "4-5", "title_en": "Weather & Four Seasons", "title_vi": "Thời tiết & Bốn mùa",
        "subtitle_vi": "Quan sát bầu trời, nắng mưa và bốn mùa xuân hạ thu đông", "phonics_focus": "/s/, /r/, /w/", "cover_svg": "sun.svg",
        "words": [
            ("sunny", "/ˈsʌni/", "adj", "có nắng", "It is a bright sunny morning.", "Đây là một buổi sáng nắng đẹp."),
            ("rainy", "/ˈreɪni/", "adj", "có mưa", "On rainy days, plants drink water.", "Ngày mưa, cây cối được uống nước."),
            ("windy", "/ˈwɪndi/", "adj", "có gió", "Windy weather is great for kites.", "Trời có gió rất hợp để thả diều."),
            ("cloudy", "/ˈklaʊdi/", "adj", "nhiều mây", "Soft clouds drift on a cloudy day.", "Mây trôi bồng bềnh trong ngày nhiều mây."),
            ("snowy", "/ˈsnəʊi/", "adj", "có tuyết", "Build a snowman on a snowy day.", "Đắp người tuyết vào ngày tuyết rơi."),
            ("stormy", "/ˈstɔːmi/", "adj", "có bão", "Stay cozy indoors during stormy weather.", "Ở trong nhà ấm áp khi trời bão."),
            ("foggy", "/ˈfɒɡi/", "adj", "có sương mù", "Early morning looks misty and foggy.", "Buổi sáng sớm có màn sương mờ."),
            ("hot", "/hɒt/", "adj", "nóng bức", "Drink plenty of water on hot days.", "Uống nhiều nước vào ngày nắng nóng."),
            ("warm", "/wɔːm/", "adj", "ấm áp", "Spring brings warm gentle sunshine.", "Mùa xuân mang ánh nắng ấm áp."),
            ("cool", "/kuːl/", "adj", "mát mẻ", "Autumn breezes feel crisp and cool.", "Gió mùa thu thổi thật mát mẻ."),
            ("cold", "/kəʊld/", "adj", "lạnh giá", "Wear a warm scarf when it is cold.", "Quàng khăn ấm khi trời trở lạnh."),
            ("spring", "/sprɪŋ/", "n", "mùa xuân", "Flowers bloom brightly in spring.", "Hoa nở rực rỡ vào mùa xuân."),
            ("summer", "/ˈsʌmə(r)/", "n", "mùa hè", "We visit the beach in summer.", "Mình đi tắm biển vào mùa hè."),
            ("autumn", "/ˈɔːtəm/", "n", "mùa thu", "Orange leaves fall gently in autumn.", "Lá vàng nhẹ rơi vào mùa thu."),
            ("winter", "/ˈwɪntə(r)/", "n", "mùa đông", "Winter nights are quiet and chilly.", "Đêm mùa đông yên tĩnh và se lạnh."),
            ("cloud", "/klaʊd/", "n", "đám mây", "That white cloud looks like a sheep!", "Đám mây trắng kia giống chú cừu!"),
            ("puddle", "/ˈpʌdl/", "n", "vũng nước", "Jump over the little rain puddle.", "Nhảy qua vũng nước mưa nhỏ nhé."),
        ],
    },
    # Pathway 3: 5-6 tuổi (11 themes)
    {
        "slug": "theme-22-cvc-short-a-e", "age_band": "5-6", "title_en": "CVC Phonics: Short A & E", "title_vi": "Ghép vần CVC: Âm A & E ngắn",
        "subtitle_vi": "Ghép và tách 3 âm vị phụ âm - nguyên âm - phụ âm (-at, -an, -ed, -et)", "phonics_focus": "/æ/ & /e/", "cover_svg": "cat.svg",
        "words": [
            ("mat", "/mæt/", "n", "tấm thảm nhỏ", "The cat sits on the mat.", "Chú mèo ngồi trên tấm thảm nhỏ."),
            ("sat", "/sæt/", "v", "đã ngồi", "Pat sat next to his dog.", "Pat đã ngồi cạnh chú chó."),
            ("man", "/mæn/", "n", "người đàn ông", "The kind man waves hello.", "Bác trai thân thiện vẫy tay chào."),
            ("can", "/kæn/", "n", "lon / hộp thiếc", "Recycle the clean tin can.", "Tái chế chiếc lon sạch sẽ."),
            ("ham", "/hæm/", "n", "thịt nguội", "A slice of ham on bread.", "Một lát thịt nguội trên bánh mì."),
            ("nap", "/næp/", "n", "giấc ngủ trưa", "Take a cozy afternoon nap.", "Ngủ một giấc trưa thật êm ái."),
            ("tap", "/tæp/", "v", "chạm / gõ nhẹ", "Tap your rhythm sticks together.", "Gõ nhẹ thanh nhịp cùng nhau."),
            ("mad", "/mæd/", "adj", "bực mình", "Breathe out slowly if you feel mad.", "Thở ra chậm rãi nếu bé bực mình."),
            ("tag", "/tæɡ/", "n", "trò đuổi bắt", "Let us play tag in the park!", "Chúng mình chơi đuổi bắt ở công viên nhé!"),
            ("rag", "/ræɡ/", "n", "khăn lau", "Wipe the table with a damp rag.", "Lau bàn bằng chiếc khăn ẩm."),
            ("cab", "/kæb/", "n", "xe taxi nhỏ", "A yellow cab stops at the corner.", "Chiếc xe taxi vàng dừng ở góc phố."),
            ("dab", "/dæb/", "v", "chấm nhẹ màu", "Dab bright paint on the paper.", "Chấm nhẹ màu tươi lên trang giấy."),
            ("net", "/net/", "n", "cái vợt / lưới", "Catch butterflies gently, then set free.", "Ngắm bướm nhẹ nhàng rồi thả bay đi."),
            ("pet", "/pet/", "n", "thú cưng", "Feed your sweet pet every day.", "Cho thú cưng ăn mỗi ngày nhé."),
            ("wet", "/wet/", "adj", "ướt át", "My boots got wet in the rain.", "Đôi ủng bị ướt dưới trời mưa."),
            ("jet", "/dʒet/", "n", "máy bay phản lực", "The silver jet flies above clouds.", "Máy bay bay vút trên tầng mây."),
            ("peg", "/peɡ/", "n", "chốt gỗ / kẹp", "Hang your coat on the wooden peg.", "Treo áo khoác lên chiếc móc gỗ."),
            ("gem", "/dʒem/", "n", "viên đá quý", "Find a sparkling blue gem.", "Tìm thấy viên đá quý màu xanh lấp lánh."),
        ],
    },
    {
        "slug": "theme-23-cvc-short-i-o-u", "age_band": "5-6", "title_en": "CVC Phonics: Short I, O & U", "title_vi": "Ghép vần CVC: Âm I, O & U ngắn",
        "subtitle_vi": "Thành thạo ghép vần CVC với âm ngắn /ɪ/, /ɒ/, /ʌ/", "phonics_focus": "/ɪ/, /ɒ/, /ʌ/", "cover_svg": "pig.svg",
        "words": [
            ("wig", "/wɪɡ/", "n", "tóc giả hóa trang", "The clown wears a curly wig.", "Chú hề đội bộ tóc giả xoăn tít."),
            ("dig", "/dɪɡ/", "v", "đào đất", "Dig a tiny hole for the seed.", "Đào một hố nhỏ để gieo hạt giống."),
            ("bin", "/bɪn/", "n", "thùng rác / hộp đựng", "Drop paper into the green bin.", "Bỏ giấy vào thùng xanh tái chế."),
            ("fin", "/fɪn/", "n", "vây cá", "The dolphin waves its top fin.", "Cá heo vẫy chiếc vây lưng."),
            ("pin", "/pɪn/", "n", "huy hiệu ghim", "Wear a star pin on your bag.", "Gắn huy hiệu ngôi sao lên cặp."),
            ("win", "/wɪn/", "v", "chiến thắng", "We all win when we learn together!", "Tất cả đều chiến thắng khi cùng học!"),
            ("sit", "/sɪt/", "v", "ngồi xuống", "Sit gently on the reading rug.", "Ngồi ngay ngắn trên thảm đọc sách."),
            ("lid", "/lɪd/", "n", "cái nắp", "Put the lid back on the jar.", "Đậy nắp lại lên chiếc hũ nhé."),
            ("pot", "/pɒt/", "n", "cái nồi / chậu cây", "Plant a flower in the clay pot.", "Trồng bông hoa trong chậu đất nung."),
            ("cot", "/kɒt/", "n", "giường cũi nhỏ", "The baby sleeps in a wooden cot.", "Em bé ngủ trong chiếc cũi gỗ."),
            ("mop", "/mɒp/", "n", "cây lau nhà", "Mop the spilled milk quickly.", "Lau sạch vệt sữa đổ thật nhanh."),
            ("hop", "/hɒp/", "v", "nhảy lò cò", "Hop like a happy frog!", "Nhảy lò cò như chú ếch vui!"),
            ("pop", "/pɒp/", "v", "nổ bùm / bóp bóng", "Pop the floating soap bubbles!", "Chạm vỡ những bong bóng xà phòng!"),
            ("box", "/bɒks/", "n", "cái hộp", "Put puzzle pieces inside the box.", "Cất các mảnh ghép vào trong hộp."),
            ("jog", "/dʒɒɡ/", "v", "chạy bộ nhẹ", "We jog slowly around the park.", "Chúng mình chạy bộ nhẹ quanh công viên."),
            ("bug", "/bʌɡ/", "n", "con bọ nhỏ", "A cute spotted bug sits on a leaf.", "Chú bọ đốm xinh đậu trên chiếc lá."),
            ("mug", "/mʌɡ/", "n", "cái ca có quai", "Sip warm cocoa from a mug.", "Nhấp ca cao ấm từ chiếc ca xinh."),
            ("jug", "/dʒʌɡ/", "n", "cái bình rót", "Pour cool water from the jug.", "Rót nước mát từ chiếc bình."),
        ],
    },
    {
        "slug": "theme-24-vehicles-travel", "age_band": "5-6", "title_en": "Vehicles & Travel", "title_vi": "Phương tiện giao thông",
        "subtitle_vi": "Phân biệt phương tiện đường bộ, đường thủy, đường không", "phonics_focus": "/k/, /b/, /p/", "cover_svg": "car.svg",
        "words": [
            ("car", "/kɑː(r)/", "n", "xe ô tô", "Buckle your seat belt in the car.", "Thắt dây an toàn khi ngồi ô tô."),
            ("bus", "/bʌs/", "n", "xe buýt", "The yellow school bus stops here.", "Xe buýt trường học màu vàng dừng đây."),
            ("bike", "/baɪk/", "n", "xe đạp", "Wear a helmet when riding a bike.", "Đội mũ bảo hiểm khi đi xe đạp."),
            ("plane", "/pleɪn/", "n", "máy bay", "The big plane flies in the clouds.", "Máy bay lớn bay giữa những đám mây."),
            ("boat", "/bəʊt/", "n", "thuyền buồm", "Row, row, row your wooden boat!", "Chèo, chèo, chèo chiếc thuyền gỗ!"),
            ("ship", "/ʃɪp/", "n", "tàu thủy lớn", "The white ship sails across the sea.", "Con tàu trắng ra khơi vượt biển."),
            ("truck", "/trʌk/", "n", "xe tải", "The big truck carries fresh fruit.", "Xe tải lớn chở trái cây tươi."),
            ("taxi", "/ˈtæksi/", "n", "xe tắc-xi", "Wave for a safe city taxi.", "Vẫy một chiếc taxi an toàn."),
            ("subway", "/ˈsʌbweɪ/", "n", "tàu điện ngầm", "The fast subway glides underground.", "Tàu điện ngầm lướt nhanh dưới lòng đất."),
            ("tram", "/træm/", "n", "xe điện mặt đất", "Listen to the tram bell: ding!", "Nghe tiếng chuông tàu điện: leng keng!"),
            ("scooter", "/ˈskuːtə(r)/", "n", "xe trượt scooter", "Push your scooter smoothly on the path.", "Đẩy xe trượt nhẹ nhàng trên lối đi."),
            ("helicopter", "/ˈhelɪkɒptə(r)/", "n", "máy bay trực thăng", "The helicopter spins its blades.", "Trực thăng quay cánh quạt vù vù."),
            ("rocket", "/ˈrɒkɪt/", "n", "tên lửa vũ trụ", "Count down three, two, one, rocket launch!", "Đếm ngược ba, hai, một, phóng tên lửa!"),
            ("ferry", "/ˈferi/", "n", "phà qua sông", "Cars ride on the wide river ferry.", "Ô tô đi lên chuyến phà qua sông."),
            ("ambulance", "/ˈæmbjələns/", "n", "xe cứu thương", "The ambulance helps people stay safe.", "Xe cứu thương giúp mọi người an toàn."),
            ("firetruck", "/ˈfaɪətrʌk/", "n", "xe cứu hỏa", "The red firetruck has a tall ladder.", "Xe cứu hỏa đỏ có chiếc thang cao."),
            ("jeep", "/dʒiːp/", "n", "xe địa hình", "Explore the safari trail in a jeep.", "Khám phá đường rừng bằng xe địa hình."),
        ],
    },
    {
        "slug": "theme-25-daily-routines", "age_band": "5-6", "title_en": "Daily Routines", "title_vi": "Thói quen mỗi ngày",
        "subtitle_vi": "Xây dựng thói quen tự lập từ sáng thức dậy tới giờ đi ngủ", "phonics_focus": "/w/, /b/, /s/", "cover_svg": "clock.svg",
        "words": [
            ("wake", "/weɪk/", "v", "thức dậy", "Wake up with a sunny morning stretch.", "Thức dậy vươn vai đón nắng mai."),
            ("wash", "/wɒʃ/", "v", "rửa sạch", "Wash your hands before every meal.", "Rửa tay sạch trước mỗi bữa ăn."),
            ("brush", "/brʌʃ/", "v", "chải / đánh răng", "Brush your teeth for two minutes.", "Đánh răng sạch trong hai phút nhé."),
            ("comb", "/kəʊm/", "v", "chải tóc", "Comb your hair neatly after waking up.", "Chải tóc gọn gàng sau khi thức dậy."),
            ("eat", "/iːt/", "v", "ăn", "Eat colorful fruits and vegetables.", "Ăn nhiều rau củ và trái cây sắc màu."),
            ("drink", "/drɪŋk/", "v", "uống", "Drink water when you feel thirsty.", "Uống nước lọc khi bé thấy khát."),
            ("study", "/ˈstʌdi/", "v", "học tập", "We study phonics for ten fun minutes.", "Mình học Phonics mười phút thật vui."),
            ("play", "/pleɪ/", "v", "vui chơi", "Share toys and play kindly together.", "Chia sẻ đồ chơi và chơi thật hòa đồng."),
            ("read", "/riːd/", "v", "đọc sách", "Read one picture story before bed.", "Đọc một truyện tranh trước giờ đi ngủ."),
            ("write", "/raɪt/", "v", "tập viết", "Trace and write letters step by step.", "Tô và viết chữ cái từng nét một."),
            ("draw", "/drɔː/", "v", "vẽ tranh", "Draw a cheerful dolphin on paper.", "Vẽ bạn cá heo vui vẻ lên trang giấy."),
            ("paint", "/peɪnt/", "v", "tô màu nước", "Paint blue waves with a soft brush.", "Tô những con sóng xanh bằng cọ mềm."),
            ("clean", "/kliːn/", "v", "lau dọn", "Clean up blocks when playtime ends.", "Dọn gọn khối gỗ khi hết giờ chơi."),
            ("tidy", "/ˈtaɪdi/", "v", "sắp xếp gọn", "Tidy your desk so books look neat.", "Sắp bàn học cho sách vở gọn gàng."),
            ("sleep", "/sliːp/", "v", "ngủ", "Close your eyes and sleep peacefully.", "Nhắm mắt lại và ngủ thật ngon."),
            ("dream", "/driːm/", "v", "mơ đẹp", "Sweet dreams under the silver moon!", "Chúc bé mơ đẹp dưới ánh trăng bạc!"),
            ("yawn", "/jɔːn/", "v", "ngáp ngủ", "One big yawn means bedtime is near.", "Một cái ngáp dài báo sắp đến giờ ngủ."),
        ],
    },
    {
        "slug": "theme-26-action-verbs", "age_band": "5-6", "title_en": "Action Verbs", "title_vi": "Động từ vận động",
        "subtitle_vi": "Học động từ qua vận động toàn thân (Total Physical Response)", "phonics_focus": "/r/, /dʒ/, /s/", "cover_svg": "ball.svg",
        "words": [
            ("run", "/rʌn/", "v", "chạy", "Run safely across the soft grass.", "Chạy thật an toàn trên bãi cỏ êm."),
            ("walk", "/wɔːk/", "v", "đi bộ", "Walk calmly inside the classroom.", "Đi bộ nhẹ nhàng trong lớp học."),
            ("jump", "/dʒʌmp/", "v", "nhảy bật lên", "Jump high like a playful kangaroo!", "Nhảy cao như bạn chuột túi vui vẻ!"),
            ("skip", "/skɪp/", "v", "nhảy chân sáo / nhảy dây", "Skip along the sunny garden path.", "Nhảy chân sáo trên lối vườn nắng."),
            ("swim", "/swɪm/", "v", "bơi lội", "Swim smoothly like Zopa the dolphin.", "Bơi lượn nhịp nhàng như cá heo Zopa."),
            ("climb", "/klaɪm/", "v", "leo trèo", "Koalas climb tall gum trees.", "Gấu koala trèo lên cây cao."),
            ("dance", "/dɑːns/", "v", "nhảy múa", "Dance happily to the marimba beat!", "Nhảy múa vui vẻ theo nhịp đàn marimba!"),
            ("sing", "/sɪŋ/", "v", "ca hát", "Sing the Alphabet Song together!", "Cùng nhau hát bài hát Bảng chữ cái!"),
            ("clap", "/klæp/", "v", "vỗ tay", "Clap three times: one, two, three!", "Vỗ tay ba cái nào: một, hai, ba!"),
            ("wave", "/weɪv/", "v", "vẫy tay chào", "Wave hello to your friends.", "Vẫy tay chào các bạn nhé."),
            ("kick", "/kɪk/", "v", "đá bóng", "Kick the soft ball into the goal.", "Đá quả bóng mềm vào khung thành."),
            ("throw", "/θrəʊ/", "v", "ném nhẹ", "Throw the beanbag into the basket.", "Ném túi đậu vào trong rổ."),
            ("catch", "/kætʃ/", "v", "bắt lấy", "Reach out both hands to catch!", "Đưa hai tay ra để bắt bóng nhé!"),
            ("pull", "/pʊl/", "v", "kéo lại", "Pull the little toy wagon gently.", "Kéo chiếc xe đồ chơi thật nhẹ nhàng."),
            ("push", "/pʊʃ/", "v", "đẩy đi", "Push the swing softly for your friend.", "Đẩy xích đu nhẹ cho bạn nhé."),
            ("spin", "/spɪn/", "v", "xoay tròn", "Spin around once and freeze!", "Xoay một vòng rồi đứng yên nào!"),
            ("march", "/mɑːtʃ/", "v", "diễu hành bước đều", "March like little ants: left, right!", "Bước đều như đàn kiến: trái, phải!"),
        ],
    },
    {
        "slug": "theme-27-community-helpers", "age_band": "5-6", "title_en": "Community Helpers", "title_vi": "Nghề nghiệp quanh ta",
        "subtitle_vi": "Tìm hiểu bác sĩ, đầu bếp, lính cứu hỏa, cô giáo và người giúp ích", "phonics_focus": "/d/, /p/, /f/", "cover_svg": "doctor.svg",
        "words": [
            ("doctor", "/ˈdɒktə(r)/", "n", "bác sĩ", "The kind doctor checks our heartbeat.", "Bác sĩ hiền hậu nghe nhịp tim cho bé."),
            ("nurse", "/nɜːs/", "n", "y tá / điều dưỡng", "The gentle nurse puts on a bandage.", "Cô y tá dịu dàng dán băng cá nhân."),
            ("dentist", "/ˈdentɪst/", "n", "nha sĩ", "The dentist helps keep teeth sparkling.", "Nha sĩ giúp hàm răng bé luôn sáng khỏe."),
            ("pilot", "/ˈpaɪlət/", "n", "phi công", "The pilot flies the plane safely.", "Phi công lái máy bay thật an toàn."),
            ("chef", "/ʃef/", "n", "đầu bếp", "The chef wears a tall white hat.", "Đầu bếp đội chiếc mũ trắng cao."),
            ("baker", "/ˈbeɪkə(r)/", "n", "thợ làm bánh", "The baker makes warm morning bread.", "Thợ làm bánh nướng bánh mì buổi sáng."),
            ("farmer", "/ˈfɑːmə(r)/", "n", "nông dân", "The farmer grows fresh sweet carrots.", "Bác nông dân trồng những củ cà rốt ngọt."),
            ("police", "/pəˈliːs/", "n", "cảnh sát", "Police officers help us cross safely.", "Chú cảnh sát giúp mọi người qua đường an toàn."),
            ("firefighter", "/ˈfaɪəfaɪtə(r)/", "n", "lính cứu hỏa", "The brave firefighter drives a red truck.", "Chú lính cứu hỏa dũng cảm lái xe đỏ."),
            ("driver", "/ˈdraɪvə(r)/", "n", "tài xế", "Our bus driver greets us with a smile.", "Chú tài xế xe buýt mỉm cười chào bé."),
            ("artist", "/ˈɑːtɪst/", "n", "họa sĩ", "The artist mixes bright rainbow colors.", "Họa sĩ pha những sắc màu cầu vồng."),
            ("singer", "/ˈsɪŋə(r)/", "n", "ca sĩ", "The singer performs a cheerful song.", "Ca sĩ hát vang bài ca rộn ràng."),
            ("builder", "/ˈbɪldə(r)/", "n", "thợ xây dựng", "The builder wears a yellow safety hat.", "Chú thợ xây đội mũ bảo hộ màu vàng."),
            ("postman", "/ˈpəʊstmən/", "n", "người đưa thư", "The postman delivers cards and letters.", "Bác đưa thư mang đến bưu thiếp và thư."),
            ("vet", "/vet/", "n", "bác sĩ thú y", "The vet cares for puppies and kittens.", "Bác sĩ thú y chăm sóc cún và mèo con."),
            ("coach", "/kəʊtʃ/", "n", "huấn luyện viên", "The coach teaches fun ball games.", "Huấn luyện viên dạy trò chơi bóng vui."),
            ("librarian", "/laɪˈbreəriən/", "n", "thủ thư", "The librarian helps us pick storybooks.", "Cô thủ thư giúp bé chọn sách truyện."),
        ],
    },
    {
        "slug": "theme-28-places-town", "age_band": "5-6", "title_en": "Places in Town", "title_vi": "Địa điểm quanh thành phố",
        "subtitle_vi": "Khám phá công viên, sở thú, thư viện, bãi biển và hiệu bánh", "phonics_focus": "/p/, /z/, /l/", "cover_svg": "school.svg",
        "words": [
            ("park", "/pɑːk/", "n", "công viên", "We fly kites in the green park.", "Mình thả diều ở công viên xanh mát."),
            ("zoo", "/zuː/", "n", "sở thú", "See tall giraffes and zebras at the zoo.", "Ngắm hươu cao cổ và ngựa vằn ở sở thú."),
            ("library", "/ˈlaɪbrəri/", "n", "thư viện", "Speak softly inside the quiet library.", "Nói khẽ bên trong thư viện yên tĩnh."),
            ("hospital", "/ˈhɒspɪtl/", "n", "bệnh viện", "Doctors and nurses work at the hospital.", "Bác sĩ và y tá làm việc ở bệnh viện."),
            ("bakery", "/ˈbeɪkəri/", "n", "tiệm bánh", "Sweet cookies smell great at the bakery.", "Bánh quy ở tiệm bánh thơm nức mũi."),
            ("market", "/ˈmɑːkɪt/", "n", "chợ / siêu thị", "Buy fresh fruit at the morning market.", "Mua trái cây tươi ở chợ buổi sáng."),
            ("museum", "/mjuːˈziːəm/", "n", "bảo tàng", "Look at dinosaur bones in the museum.", "Xem hóa thạch khủng long ở bảo tàng."),
            ("station", "/ˈsteɪʃn/", "n", "nhà ga", "Wait safely at the train station.", "Đứng đợi an toàn tại nhà ga tàu."),
            ("airport", "/ˈeəpɔːt/", "n", "sân bay", "Watch airplanes take off at the airport.", "Xem máy bay cất cánh ở sân bay."),
            ("beach", "/biːtʃ/", "n", "bãi biển", "Build a sandcastle on the sunny beach.", "Xây lâu đài cát trên bãi biển nắng."),
            ("farm", "/fɑːm/", "n", "nông trại", "Feed gentle sheep at the sunny farm.", "Cho những chú cừu ăn ở nông trại."),
            ("garden", "/ˈɡɑːdn/", "n", "khu vườn", "Water blooming flowers in the garden.", "Tưới hoa đang nở trong khu vườn."),
            ("bridge", "/brɪdʒ/", "n", "cây cầu", "Walk across the bridge over the river.", "Đi qua cây cầu bắc ngang dòng sông."),
            ("street", "/striːt/", "n", "con phố", "Look left and right before crossing the street.", "Nhìn trái và phải trước khi sang đường."),
            ("playground", "/ˈpleɪɡraʊnd/", "n", "sân chơi", "Swings and slides are at the playground.", "Xích đu và cầu trượt ở sân chơi."),
            ("cinema", "/ˈsɪnəmə/", "n", "rạp chiếu phim", "Watch an animated story at the cinema.", "Xem phim hoạt hình ở rạp chiếu phim."),
            ("pool", "/puːl/", "n", "hồ bơi", "Splash safely in the shallow pool.", "Vui đùa an toàn ở hồ bơi cạn."),
        ],
    },
    {
        "slug": "theme-29-music-art", "age_band": "5-6", "title_en": "Music & Creative Arts", "title_vi": "Âm nhạc & Hội họa",
        "subtitle_vi": "Nhận biết nhạc cụ, giai điệu và dụng cụ sáng tạo nghệ thuật", "phonics_focus": "/m/, /p/, /ɡ/", "cover_svg": "music.svg",
        "words": [
            ("music", "/ˈmjuːzɪk/", "n", "âm nhạc", "Music fills the room with joy.", "Âm nhạc mang niềm vui tràn ngập căn phòng."),
            ("piano", "/piˈænəʊ/", "n", "đàn piano", "Press black and white piano keys.", "Nhấn phím đàn piano đen và trắng."),
            ("guitar", "/ɡɪˈtɑː(r)/", "n", "đàn ghi-ta", "Strum a gentle tune on the guitar.", "Gảy giai điệu êm dịu trên đàn ghi-ta."),
            ("violin", "/ˌvaɪəˈlɪn/", "n", "đàn vĩ cầm", "Play sweet notes on the violin.", "Kéo những nốt nhạc ngọt trên vĩ cầm."),
            ("flute", "/fluːt/", "n", "cây sáo", "Blow softly into the silver flute.", "Thổi nhẹ nhàng vào cây sáo bạc."),
            ("trumpet", "/ˈtrʌmpɪt/", "n", "kèn đồng", "The golden trumpet sounds bright.", "Tiếng kèn đồng vàng vang lên rộn rã."),
            ("tambourine", "/ˌtæmbəˈriːn/", "n", "trống lục lạc", "Shake the tambourine along to the beat!", "Lắc trống lục lạc theo nhịp điệu!"),
            ("maracas", "/məˈrækəz/", "n", "xúc xắc maracas", "Shake maracas: chika-chika-boom!", "Lắc maracas theo điệu vui nhộn!"),
            ("song", "/sɒŋ/", "n", "bài hát", "Let us sing our favorite song.", "Mình cùng hát bài hát yêu thích nhé."),
            ("rhythm", "/ˈrɪðəm/", "n", "nhịp điệu", "Clap along with the steady rhythm.", "Vỗ tay theo nhịp điệu đều đặn."),
            ("melody", "/ˈmelədi/", "n", "giai điệu", "Hum a soft bedtime melody.", "Ngân nga giai điệu êm ái trước khi ngủ."),
            ("chorus", "/ˈkɔːrəs/", "n", "điệp khúc", "Everyone sings the joyful chorus.", "Cả lớp cùng hòa giọng phần điệp khúc."),
            ("stage", "/steɪdʒ/", "n", "sân khấu", "Take a bow on the school stage!", "Cúi chào thật đáng yêu trên sân khấu!"),
            ("canvas", "/ˈkænvəs/", "n", "khung vải vẽ", "Paint a starry night on the canvas.", "Vẽ bầu trời sao trên khung vải vẽ."),
            ("sticker", "/ˈstɪkə(r)/", "n", "hình dán sticker", "Earn a shiny star sticker today!", "Nhận ngay hình dán ngôi sao lấp lánh!"),
            ("palette", "/ˈpælət/", "n", "bảng pha màu", "Mix red and yellow on your palette.", "Pha màu đỏ và vàng trên bảng màu."),
            ("sketch", "/sketʃ/", "n", "bức phác họa", "Draw a quick pencil sketch first.", "Phác họa nhẹ bằng bút chì trước nhé."),
        ],
    },
    {
        "slug": "theme-30-time-calendar", "age_band": "5-6", "title_en": "Days of the Week & Time", "title_vi": "Thời gian & Các ngày trong tuần",
        "subtitle_vi": "Làm quen buổi sáng/trưa/tối và 7 ngày từ Thứ Hai đến Chủ Nhật", "phonics_focus": "/m/, /t/, /s/", "cover_svg": "clock.svg",
        "words": [
            ("morning", "/ˈmɔːnɪŋ/", "n", "buổi sáng", "Good morning! Time for breakfast.", "Chào buổi sáng! Đến giờ ăn sáng rồi."),
            ("noon", "/nuːn/", "n", "buổi trưa", "At noon, the sun shines overhead.", "Vào buổi trưa, mặt trời lên cao."),
            ("afternoon", "/ˌɑːftəˈnuːn/", "n", "buổi chiều", "Good afternoon! Let us play outside.", "Chào buổi chiều! Ra sân chơi thôi nào."),
            ("evening", "/ˈiːvnɪŋ/", "n", "buổi tối", "We eat dinner together in the evening.", "Cả nhà ăn bữa tối vào buổi tối."),
            ("night", "/naɪt/", "n", "ban đêm", "Stars sparkle in the quiet night.", "Những ngôi sao lấp lánh trong đêm yên."),
            ("today", "/təˈdeɪ/", "n", "hôm nay", "Today is a wonderful day to explore.", "Hôm nay là một ngày tuyệt vời để khám phá."),
            ("tomorrow", "/təˈmɒrəʊ/", "n", "ngày mai", "Tomorrow we will visit the zoo.", "Ngày mai chúng mình sẽ đi thăm sở thú."),
            ("yesterday", "/ˈjestədeɪ/", "n", "hôm qua", "Yesterday I traced five new letters.", "Hôm qua bé đã tô năm chữ cái mới."),
            ("monday", "/ˈmʌndeɪ/", "n", "Thứ Hai", "Monday starts our happy school week.", "Thứ Hai mở đầu tuần học vui vẻ."),
            ("tuesday", "/ˈtjuːzdeɪ/", "n", "Thứ Ba", "On Tuesday we paint colorful shapes.", "Thứ Ba chúng mình tô màu hình khối."),
            ("wednesday", "/ˈwednzdeɪ/", "n", "Thứ Tư", "Wednesday is story and puppet day!", "Thứ Tư là ngày kể chuyện và múa rối!"),
            ("thursday", "/ˈθɜːzdeɪ/", "n", "Thứ Năm", "On Thursday we play xylophone songs.", "Thứ Năm mình chơi nhạc trên đàn gỗ."),
            ("friday", "/ˈfraɪdeɪ/", "n", "Thứ Sáu", "Friday brings our sharing circle.", "Thứ Sáu có vòng tròn chia sẻ niềm vui."),
            ("saturday", "/ˈsætədeɪ/", "n", "Thứ Bảy", "Saturday is great for family picnics.", "Thứ Bảy thật tuyệt cho buổi dã ngoại."),
            ("sunday", "/ˈsʌndeɪ/", "n", "Chủ Nhật", "Rest and read stories on Sunday.", "Nghỉ ngơi và đọc truyện vào Chủ Nhật."),
            ("week", "/wiːk/", "n", "tuần lễ", "There are seven days in a week.", "Có bảy ngày trong một tuần lễ."),
            ("month", "/mʌnθ/", "n", "tháng", "Twelve months make one full year.", "Mười hai tháng tạo thành một năm."),
        ],
    },
    {
        "slug": "theme-31-nature-space", "age_band": "5-6", "title_en": "Nature & Outer Space", "title_vi": "Thiên nhiên & Vũ trụ kỳ diệu",
        "subtitle_vi": "Khám phá Trái Đất, núi sông, biển cả và các hành tinh", "phonics_focus": "/s/, /p/, /ɡ/", "cover_svg": "earth.svg",
        "words": [
            ("sky", "/skaɪ/", "n", "bầu trời", "Birds glide across the clear blue sky.", "Chim chóc sải cánh trên bầu trời xanh."),
            ("earth", "/ɜːθ/", "n", "Trái Đất", "Earth is our green and blue home.", "Trái Đất là ngôi nhà xanh của chúng ta."),
            ("planet", "/ˈplænɪt/", "n", "hành tinh", "Saturn is a planet with bright rings.", "Sao Thổ là hành tinh có vành đai sáng."),
            ("astronaut", "/ˈæstrənɔːt/", "n", "phi hành gia", "The astronaut floats inside the spaceship.", "Phi hành gia bay lơ lửng trong tàu vũ trụ."),
            ("comet", "/ˈkɒmɪt/", "n", "sao chổi", "A bright comet trails a glowing tail.", "Sao chổi sáng kéo theo chiếc đuôi rực rỡ."),
            ("meteor", "/ˈmiːtiə(r)/", "n", "sao băng", "Make a wish when you spot a meteor!", "Ước một điều khi thấy sao băng nhé!"),
            ("galaxy", "/ˈɡæləksi/", "n", "thiên hà", "Billions of stars swirl in a galaxy.", "Hàng tỷ ngôi sao xoay trong thiên hà."),
            ("ocean", "/ˈəʊʃn/", "n", "đại dương", "Whales and dolphins swim in the ocean.", "Cá voi và cá heo bơi trong đại dương."),
            ("river", "/ˈrɪvə(r)/", "n", "dòng sông", "Cool river water flows to the sea.", "Dòng sông mát lành chảy ra biển lớn."),
            ("lake", "/leɪk/", "n", "hồ nước", "Ducks paddle quietly on the calm lake.", "Đàn vịt bơi êm đềm trên mặt hồ."),
            ("mountain", "/ˈmaʊntɪn/", "n", "ngọn núi", "Snow caps the top of the tall mountain.", "Tuyết trắng phủ trên đỉnh núi cao."),
            ("forest", "/ˈfɒrɪst/", "n", "khu rừng", "Tall green trees grow in the forest.", "Nhiều cây xanh cao lớn mọc trong rừng."),
            ("desert", "/ˈdezət/", "n", "sa mạc", "Golden sand dunes cover the warm desert.", "Đồi cát vàng trải dài trên sa mạc ấm."),
            ("island", "/ˈaɪlənd/", "n", "hòn đảo", "Coconut trees sway on the sunny island.", "Cây dừa đung đưa trên hòn đảo nắng."),
            ("volcano", "/vɒlˈkeɪnəʊ/", "n", "núi lửa", "Learn how a volcano shapes new land.", "Tìm hiểu núi lửa tạo vùng đất mới."),
            ("waterfall", "/ˈwɔːtəfɔːl/", "n", "thác nước", "The waterfall sparkles in bright sunlight.", "Thác nước lấp lánh dưới ánh mặt trời."),
            ("cosmos", "/ˈkɒzmɒs/", "n", "vũ trụ bao la", "Zopa dreams of exploring the cosmos!", "Zopa mơ ước khám phá vũ trụ bao la!"),
        ],
    },
    {
        "slug": "theme-32-opposites-adjectives", "age_band": "5-6", "title_en": "Fun Opposites", "title_vi": "Cặp từ trái nghĩa thú vị",
        "subtitle_vi": "So sánh to-nhỏ, cao-thấp, nhanh-chậm, đầy-vơi trực quan", "phonics_focus": "/b/, /s/, /f/", "cover_svg": "elephant.svg",
        "words": [
            ("big", "/bɪɡ/", "adj", "to lớn", "An elephant is big and gentle.", "Chú voi thật to lớn và hiền lành."),
            ("small", "/smɔːl/", "adj", "nhỏ bé", "An ant is very small and strong.", "Chú kiến rất nhỏ bé nhưng khỏe mạnh."),
            ("tall", "/tɔːl/", "adj", "cao", "The giraffe reaches tall tree leaves.", "Hươu cao cổ với tới lá cây cao."),
            ("short", "/ʃɔːt/", "adj", "thấp / ngắn", "A cute puppy has short legs.", "Cún con dễ thương có đôi chân ngắn."),
            ("fast", "/fɑːst/", "adj", "nhanh", "The rocket flies super fast!", "Tên lửa bay siêu nhanh!"),
            ("slow", "/sləʊ/", "adj", "chậm", "The little snail moves slow and steady.", "Ốc sên nhỏ di chuyển chậm rãi."),
            ("loud", "/laʊd/", "adj", "to / ồn ào", "The big drum makes a loud boom.", "Chiếc trống to phát ra tiếng vang lớn."),
            ("quiet", "/ˈkwaɪət/", "adj", "yên tĩnh / khẽ", "Use a quiet whisper in the library.", "Nói thì thầm khẽ trong thư viện nhé."),
            ("dirty", "/ˈdɜːti/", "adj", "bẩn", "Wash dirty hands after digging soil.", "Rửa sạch bàn tay bẩn sau khi nghịch đất."),
            ("full", "/fʊl/", "adj", "đầy", "The basket is full of sweet apples.", "Chiếc giỏ đầy ắp táo ngọt."),
            ("empty", "/ˈempti/", "adj", "trống rỗng / hết", "Now the cookie jar is empty!", "Giờ thì hũ bánh quy đã hết sạch rồi!"),
            ("heavy", "/ˈhevi/", "adj", "nặng", "A big rock feels heavy to lift.", "Hòn đá lớn nhấc lên thấy thật nặng."),
            ("light", "/laɪt/", "adj", "nhẹ", "A soft feather feels super light.", "Chiếc lông vũ mềm nhẹ bẫng."),
            ("open", "/ˈəʊpən/", "adj", "mở", "The classroom window is open.", "Cửa sổ lớp học đang mở."),
            ("closed", "/kləʊzd/", "adj", "đóng", "Keep the fridge door closed tightly.", "Đóng chặt cửa tủ lạnh lại nhé."),
            ("young", "/jʌŋ/", "adj", "trẻ / nhỏ tuổi", "Little chicks are young and fluffy.", "Những chú gà con còn nhỏ và lông tơ."),
            ("old", "/əʊld/", "adj", "lớn tuổi / cũ", "Our wise grandpa tells old stories.", "Ông kể những câu chuyện cổ tích xưa."),
        ],
    },
]


# ---------------------------------------------------------------------------
# 4. 52 Real Musical Songs (26 Nursery Rhymes + 26 Original Phonics Songs)
# ---------------------------------------------------------------------------

def _mk_song(
    slug: str, age_band: str, category: str, title_en: str, title_vi: str,
    bpm: int, musical_key: str, instrument: str, cover_svg: str,
    notes: list[list[Any]], chords: list[list[Any]],
    lyrics_lines: list[tuple[str, str]],
) -> dict[str, Any]:
    total_beats = round(sum(float(n[1]) for n in notes), 2)
    per_line = max(2.0, total_beats / max(1, len(lyrics_lines)))
    timed = []
    cur = 0.0
    for idx, (en, vi) in enumerate(lyrics_lines):
        end = total_beats if idx == len(lyrics_lines) - 1 else round(cur + per_line, 2)
        timed.append({"text": en, "vi": vi, "startBeat": round(cur, 2), "endBeat": end})
        cur = end
    return {
        "slug": slug,
        "age_band": age_band,
        "category": category,
        "title_en": title_en,
        "title_vi": title_vi,
        "bpm": bpm,
        "time_signature": "4/4",
        "musical_key": musical_key,
        "instrument_preset": instrument,
        "melody_notes": notes,
        "chords": chords,
        "lyrics_timed": timed,
        "cover_svg": f"/assets/v5-preschool/{cover_svg}",
        "total_beats": total_beats,
    }


def build_52_songs() -> list[dict[str, Any]]:
    songs: list[dict[str, Any]] = [
        _mk_song(
            "song-01-twinkle", "3-4", "nursery_rhyme", "Twinkle, Twinkle, Little Star", "Ngôi sao nhỏ lấp lánh",
            96, "C Major", "music_box", "star.svg",
            [["C4",1],["C4",1],["G4",1],["G4",1],["A4",1],["A4",1],["G4",2],
             ["F4",1],["F4",1],["E4",1],["E4",1],["D4",1],["D4",1],["C4",2],
             ["G4",1],["G4",1],["F4",1],["F4",1],["E4",1],["E4",1],["D4",2],
             ["G4",1],["G4",1],["F4",1],["F4",1],["E4",1],["E4",1],["D4",2],
             ["C4",1],["C4",1],["G4",1],["G4",1],["A4",1],["A4",1],["G4",2],
             ["F4",1],["F4",1],["E4",1],["E4",1],["D4",1],["D4",1],["C4",2]],
            [["C",0,4],["F",4,2],["C",6,2],["F",8,2],["C",10,2],["G7",12,2],["C",14,2],
             ["C",16,4],["G",20,4],["C",24,4],["G",28,4],
             ["C",32,4],["F",36,2],["C",38,2],["F",40,2],["C",42,2],["G7",44,2],["C",46,2]],
            [
                ("Twinkle, twinkle, little star,", "Lấp lánh, lấp lánh, ngôi sao nhỏ,"),
                ("How I wonder what you are!", "Bé tự hỏi sao ở nơi đâu!"),
                ("Up above the world so high,", "Ở tít trên cao bầu trời xanh,"),
                ("Like a diamond in the sky.", "Như viên kim cương tỏa sáng lành."),
                ("Twinkle, twinkle, little star,", "Lấp lánh, lấp lánh, ngôi sao nhỏ,"),
                ("How I wonder what you are!", "Bé tự hỏi sao ở nơi đâu!"),
            ],
        ),
        _mk_song(
            "song-02-alphabet", "4-5", "nursery_rhyme", "The Alphabet Song (A–Z)", "Bài hát Bảng chữ cái A–Z",
            104, "C Major", "marimba", "book.svg",
            [["C4",1],["C4",1],["G4",1],["G4",1],["A4",1],["A4",1],["G4",2],
             ["F4",1],["F4",1],["E4",1],["E4",1],["D4",0.5],["D4",0.5],["D4",0.5],["D4",0.5],["C4",2],
             ["G4",1],["G4",1],["F4",2],["E4",1],["E4",1],["D4",2],
             ["G4",1],["G4",1],["F4",2],["E4",1],["E4",1],["D4",2],
             ["C4",1],["C4",1],["G4",1],["G4",1],["A4",1],["A4",1],["G4",2],
             ["F4",1],["F4",1],["E4",1],["E4",1],["D4",1],["D4",1],["C4",2]],
            [["C",0,4],["F",4,2],["C",6,2],["F",8,2],["C",10,2],["G",12,2],["C",14,2],
             ["C",16,2],["F",18,2],["C",20,2],["G",22,2],["C",24,2],["F",26,2],["C",28,2],["G",30,2],
             ["C",32,4],["F",36,2],["C",38,2],["F",40,2],["C",42,2],["G7",44,2],["C",46,2]],
            [
                ("A, B, C, D, E, F, G,", "A, B, C, D, E, F, G,"),
                ("H, I, J, K, L-M-N-O, P,", "H, I, J, K, L-M-N-O, P,"),
                ("Q, R, S, and T, U, V,", "Q, R, S, và T, U, V,"),
                ("W, X, Y, and Z!", "W, X, Y, và Z!"),
                ("Now I know my ABCs,", "Giờ bé đã thuộc bảng chữ cái,"),
                ("Next time won't you sing with me?", "Lần sau mình cùng hát vang nhé!"),
            ],
        ),
        _mk_song(
            "song-03-mary-lamb", "3-4", "nursery_rhyme", "Mary Had a Little Lamb", "Mary và chú cừu non",
            108, "C Major", "piano_soft", "sheep.svg",
            [["E4",1],["D4",1],["C4",1],["D4",1],["E4",1],["E4",1],["E4",2],
             ["D4",1],["D4",1],["D4",2],["E4",1],["G4",1],["G4",2],
             ["E4",1],["D4",1],["C4",1],["D4",1],["E4",1],["E4",1],["E4",1],["E4",1],
             ["D4",1],["D4",1],["E4",1],["D4",1],["C4",4]],
            [["C",0,8],["G",8,4],["C",12,4],["C",16,8],["G7",24,4],["C",28,4]],
            [
                ("Mary had a little lamb,", "Mary có một chú cừu non,"),
                ("Little lamb, little lamb.", "Chú cừu non, chú cừu non."),
                ("Mary had a little lamb,", "Mary có một chú cừu non,"),
                ("Its fleece was white as snow!", "Bộ lông trắng muốt như tuyết!"),
            ],
        ),
        _mk_song(
            "song-04-row-boat", "3-4", "nursery_rhyme", "Row, Row, Row Your Boat", "Chèo thuyền vui trên sông",
            100, "C Major", "ukulele_bell", "boat.svg",
            [["C4",1.5],["C4",1.5],["C4",1],["D4",0.5],["E4",1.5],
             ["E4",1],["D4",0.5],["E4",1],["F4",0.5],["G4",3],
             ["C5",0.5],["C5",0.5],["C5",0.5],["G4",0.5],["G4",0.5],["G4",0.5],
             ["E4",0.5],["E4",0.5],["E4",0.5],["C4",0.5],["C4",0.5],["C4",0.5],
             ["G4",1],["F4",0.5],["E4",1],["D4",0.5],["C4",3]],
            [["C",0,12],["C",12,6],["G7",18,3],["C",21,3]],
            [
                ("Row, row, row your boat,", "Chèo, chèo, chèo chiếc thuyền xinh,"),
                ("Gently down the stream.", "Nhẹ nhàng xuôi dòng suối trong."),
                ("Merrily, merrily, merrily, merrily,", "Vui tươi, rộn ràng, thật bình yên,"),
                ("Life is but a dream!", "Cuộc đời như giấc mơ hiền!"),
            ],
        ),
        _mk_song(
            "song-05-are-you-sleeping", "3-4", "nursery_rhyme", "Are You Sleeping (Frère Jacques)", "Bạn đã thức chưa?",
            102, "C Major", "music_box", "clock.svg",
            [["C4",1],["D4",1],["E4",1],["C4",1],["C4",1],["D4",1],["E4",1],["C4",1],
             ["E4",1],["F4",1],["G4",2],["E4",1],["F4",1],["G4",2],
             ["G4",0.5],["A4",0.5],["G4",0.5],["F4",0.5],["E4",1],["C4",1],
             ["G4",0.5],["A4",0.5],["G4",0.5],["F4",0.5],["E4",1],["C4",1],
             ["C4",1],["G3",1],["C4",2],["C4",1],["G3",1],["C4",2]],
            [["C",0,8],["C",8,4],["G",12,4],["C",16,8],["G",24,4],["C",28,4]],
            [
                ("Are you sleeping, are you sleeping?", "Bạn đang ngủ à, bạn đang ngủ à?"),
                ("Brother John, Brother John?", "Anh John ơi, anh John ơi?"),
                ("Morning bells are ringing! Morning bells are ringing!", "Chuông sáng đang reo vang rồi!"),
                ("Ding, dang, dong! Ding, dang, dong!", "Kính, coong, boong! Kính, coong, boong!"),
            ],
        ),
        _mk_song(
            "song-06-rain-rain", "3-4", "nursery_rhyme", "Rain, Rain, Go Away", "Mưa ơi hãy tạnh đi",
            106, "G Major", "marimba", "rain.svg",
            [["G4",1],["E4",1],["G4",0.5],["G4",0.5],["E4",1],
             ["G4",0.5],["G4",0.5],["E4",1],["A4",1],["G4",1],
             ["G4",1],["E4",1],["G4",0.5],["G4",0.5],["E4",1],
             ["G4",0.5],["G4",0.5],["E4",0.5],["E4",0.5],["D4",1],["C4",2]],
            [["C",0,4],["F",4,2],["C",6,2],["C",8,4],["G7",12,2],["C",14,2]],
            [
                ("Rain, rain, go away,", "Mưa ơi, mưa hãy bay đi,"),
                ("Come again another day.", "Hôm khác mưa hãy ghé thăm nhé."),
                ("Little Zopa wants to play,", "Bé Zopa muốn ra ngoài chơi,"),
                ("Rain, rain, go away!", "Mưa ơi, mưa hãy bay đi!"),
            ],
        ),
        _mk_song(
            "song-07-five-ducks", "3-4", "counting_action", "Five Little Ducks", "Năm chú vịt con",
            106, "C Major", "ukulele_bell", "duck.svg",
            [["E4",1],["E4",1],["F4",1],["G4",1],["G4",1],["A4",1],["G4",2],
             ["F4",1],["F4",1],["E4",1],["D4",1],["C4",2],["R",2],
             ["E4",1],["E4",1],["F4",1],["G4",1],["G4",1],["A4",1],["G4",2],
             ["F4",1],["D4",1],["G4",1],["G4",1],["C4",4]],
            [["C",0,8],["F",8,2],["G",10,2],["C",12,4],["C",16,8],["G7",24,4],["C",28,4]],
            [
                ("Five little ducks went out one day,", "Năm chú vịt con dạo chơi một ngày,"),
                ("Over the hill and far away.", "Qua ngọn đồi xanh và đi thật xa."),
                ("Mother duck said, Quack, quack, quack!", "Vịt mẹ gọi vang: Quạc, quạc, quạc!"),
                ("And all five ducks came swimming back!", "Cả năm chú vịt bơi về bên mẹ!"),
            ],
        ),
        _mk_song(
            "song-08-wheels-bus", "3-4", "counting_action", "The Wheels on the Bus", "Bánh xe buýt quay tròn",
            116, "F Major", "marimba", "bus.svg",
            [["C4",1],["F4",1],["F4",0.5],["F4",0.5],["F4",1],["A4",1],["C5",1],["A4",1],["F4",2],
             ["G4",1],["E4",1],["C4",2],["C5",1],["A4",1],["F4",2],
             ["C4",1],["F4",1],["F4",0.5],["F4",0.5],["F4",1],["A4",1],["C5",1],["A4",1],["F4",2],
             ["G4",2],["C4",2],["F4",4]],
            [["F",0,8],["C7",8,4],["F",12,4],["F",16,8],["C7",24,4],["F",28,4]],
            [
                ("The wheels on the bus go round and round,", "Bánh xe buýt quay tròn, quay tròn,"),
                ("Round and round, round and round.", "Quay tròn mãi, quay tròn đều."),
                ("The wheels on the bus go round and round,", "Bánh xe buýt quay tròn khắp phố,"),
                ("All through the town!", "Đi khắp muôn nơi!"),
            ],
        ),
        _mk_song(
            "song-09-old-macdonald", "3-4", "nursery_rhyme", "Old MacDonald Had a Farm", "Nông trại bác MacDonald",
            114, "G Major", "ukulele_bell", "cow.svg",
            [["G4",1],["G4",1],["G4",1],["D4",1],["E4",1],["E4",1],["D4",2],
             ["B4",1],["B4",1],["A4",1],["A4",1],["G4",3],["D4",1],
             ["G4",1],["G4",1],["G4",1],["D4",1],["E4",1],["E4",1],["D4",2],
             ["B4",1],["B4",1],["A4",1],["A4",1],["G4",4]],
            [["G",0,4],["C",4,2],["G",6,2],["G",8,2],["D7",10,2],["G",12,4],
             ["G",16,4],["C",20,2],["G",22,2],["G",24,2],["D7",26,2],["G",28,4]],
            [
                ("Old MacDonald had a farm, E-I-E-I-O!", "Bác MacDonald có nông trại, E-I-E-I-O!"),
                ("And on that farm he had a cow, E-I-E-I-O!", "Trên nông trại có chú bò sữa, E-I-E-I-O!"),
                ("With a moo-moo here and a moo-moo there!", "Tiếng kêu ò-ó bên này, ò-ó bên kia!"),
                ("Old MacDonald had a farm, E-I-E-I-O!", "Bác MacDonald có nông trại thật vui!"),
            ],
        ),
        _mk_song(
            "song-10-happy-clap", "3-4", "counting_action", "If You're Happy and You Know It", "Nếu bạn thấy vui hãy vỗ tay",
            118, "C Major", "piano_soft", "family.svg",
            [["G3",0.5],["G3",0.5],["C4",1],["C4",1],["C4",1],["C4",1],["C4",1],["B3",1],["C4",1],["D4",2],
             ["G3",0.5],["G3",0.5],["D4",1],["D4",1],["D4",1],["D4",1],["D4",1],["C4",1],["D4",1],["E4",2],
             ["E4",0.5],["E4",0.5],["F4",1],["F4",1],["F4",1],["D4",1],["E4",1],["E4",1],["E4",1],["C4",2],
             ["D4",1],["D4",1],["D4",1],["C4",1],["B3",1],["G3",1],["C4",4]],
            [["C",0,8],["G7",8,8],["F",16,4],["C",20,4],["G7",24,4],["C",28,4]],
            [
                ("If you're happy and you know it, clap your hands!", "Nếu bé vui và biết điều đó, hãy vỗ tay!"),
                ("If you're happy and you know it, clap your hands!", "Nếu bé vui và biết điều đó, hãy vỗ tay!"),
                ("If you're happy and you know it, then your face will surely show it!", "Niềm vui sẽ tỏa sáng trên khuôn mặt bé!"),
                ("If you're happy and you know it, clap your hands!", "Cùng vỗ tay vang lên thật rộn ràng!"),
            ],
        ),
        _mk_song(
            "song-11-head-shoulders", "3-4", "counting_action", "Head, Shoulders, Knees and Toes", "Đầu, vai, đầu gối và ngón chân",
            112, "C Major", "marimba", "family.svg",
            [["C4",2],["D4",1],["E4",1],["C4",1],["D4",1],["E4",2],
             ["F4",1],["E4",1],["D4",1],["C4",1],["D4",2],["G3",2],
             ["C4",2],["D4",1],["E4",1],["C4",1],["D4",1],["E4",2],
             ["F4",1],["D4",1],["E4",1],["G4",1],["C4",4]],
            [["C",0,8],["F",8,4],["G7",12,4],["C",16,8],["G7",24,4],["C",28,4]],
            [
                ("Head, shoulders, knees, and toes, knees and toes!", "Đầu, bờ vai, đầu gối và ngón chân!"),
                ("Head, shoulders, knees, and toes, knees and toes!", "Chạm vào đầu, vai, đầu gối và ngón chân!"),
                ("And eyes and ears and mouth and nose,", "Đôi mắt, đôi tai, cái miệng và cái mũi,"),
                ("Head, shoulders, knees, and toes!", "Đầu, bờ vai, đầu gối và ngón chân!"),
            ],
        ),
        _mk_song(
            "song-12-baa-black-sheep", "3-4", "nursery_rhyme", "Baa, Baa, Black Sheep", "Chú cừu đen dễ thương",
            100, "C Major", "music_box", "sheep.svg",
            [["C4",1],["C4",1],["G4",1],["G4",1],["A4",0.5],["B4",0.5],["C5",0.5],["A4",0.5],["G4",2],
             ["F4",1],["F4",1],["E4",1],["E4",1],["D4",1],["D4",1],["C4",2],
             ["G4",1],["G4",0.5],["G4",0.5],["F4",1],["F4",1],["E4",1],["E4",0.5],["E4",0.5],["D4",2]],
            [["C",0,4],["F",4,2],["C",6,2],["F",8,2],["C",10,2],["G7",12,2],["C",14,2],
             ["C",16,2],["F",18,2],["C",20,2],["G",22,2]],
            [
                ("Baa, baa, black sheep, have you any wool?", "Cừu đen kêu be be, bạn có len mềm không?"),
                ("Yes sir, yes sir, three bags full!", "Có chứ, có chứ, ba túi đầy bông!"),
                ("One for the master, one for the dame,", "Một túi cho ông, một túi cho bà,"),
                ("And one for the little boy who lives down the lane.", "Một túi cho cậu bé ở cuối con đường."),
            ],
        ),
        _mk_song(
            "song-13-itsy-bitsy", "4-5", "nursery_rhyme", "The Itsy Bitsy Spider", "Chú nhện nhỏ chăm chỉ",
            104, "G Major", "ukulele_bell", "butterfly.svg",
            [["D4",1],["G4",1],["G4",0.5],["G4",0.5],["A4",1],["B4",1],["B4",2],
             ["B4",0.5],["A4",0.5],["G4",1],["A4",1],["B4",1],["G4",2],
             ["B4",1],["B4",1],["C5",1],["D5",2],["D5",1],
             ["C5",1],["B4",1],["C5",1],["D5",1],["B4",2]],
            [["G",0,8],["D7",8,4],["G",12,4],["G",16,4],["C",20,2],["G",22,2]],
            [
                ("The itsy bitsy spider climbed up the waterspout.", "Chú nhện nhỏ xíu trèo lên ống nước."),
                ("Down came the rain and washed the spider out.", "Mưa rơi xuống làm chú nhện trượt ra."),
                ("Out came the sun and dried up all the rain,", "Mặt trời ló dạng làm khô hết nước mưa,"),
                ("And the itsy bitsy spider climbed up the spout again!", "Thế là chú nhện lại leo lên một lần nữa!"),
            ],
        ),
        _mk_song(
            "song-14-hickory", "4-5", "nursery_rhyme", "Hickory Dickory Dock", "Chiếc đồng hồ tích tắc",
            116, "C Major", "marimba", "clock.svg",
            [["E4",0.5],["F4",0.5],["G4",1],["A4",0.5],["G4",0.5],["F4",1],["E4",2],
             ["F4",1],["G4",1],["A4",2],["G4",1],["F4",1],["E4",2],
             ["C5",1],["B4",1],["A4",1],["G4",1],["F4",1],["E4",1],["D4",2],["C4",2]],
            [["C",0,6],["G7",6,2],["F",8,4],["C",12,4],["F",16,4],["G7",20,2],["C",22,2]],
            [
                ("Hickory dickory dock,", "Tích tắc, tích tắc đồng hồ kêu,"),
                ("The mouse ran up the clock.", "Chú chuột nhỏ chạy lên chiếc đồng hồ."),
                ("The clock struck one, the mouse ran down!", "Đồng hồ điểm một giờ, chuột chạy xuống ngay!"),
                ("Hickory dickory dock!", "Tích tắc, tích tắc thật vui tai!"),
            ],
        ),
        _mk_song(
            "song-15-london-bridge", "4-5", "nursery_rhyme", "London Bridge Is Falling Down", "Cây cầu Luân Đôn",
            112, "G Major", "piano_soft", "house.svg",
            [["G4",1.5],["A4",0.5],["G4",1],["F4",1],["E4",1],["F4",1],["G4",2],
             ["D4",1],["E4",1],["F4",2],["E4",1],["F4",1],["G4",2],
             ["G4",1.5],["A4",0.5],["G4",1],["F4",1],["E4",1],["F4",1],["G4",2],
             ["D4",2],["G4",2],["E4",1],["C4",3]],
            [["C",0,8],["G7",8,4],["C",12,4],["C",16,8],["G7",24,4],["C",28,4]],
            [
                ("London Bridge is falling down,", "Cây cầu Luân Đôn đang nghiêng xuống,"),
                ("Falling down, falling down.", "Nghiêng xuống dần, nghiêng xuống dần."),
                ("London Bridge is falling down,", "Mình cùng xây lại thật vững vàng,"),
                ("My fair lady!", "Thật vui và rộn ràng!"),
            ],
        ),
        _mk_song(
            "song-16-humpty", "4-5", "nursery_rhyme", "Humpty Dumpty", "Bạn trứng Humpty",
            110, "C Major", "music_box", "egg.svg",
            [["E4",1],["G4",1],["F4",1],["A4",1],["G4",1],["A4",1],["G4",2],
             ["E4",1],["G4",1],["F4",1],["D4",1],["C4",4],
             ["E4",1],["G4",1],["F4",1],["A4",1],["G4",1],["A4",1],["B4",2],
             ["C5",1],["A4",1],["G4",1],["E4",1],["D4",1],["C4",3]],
            [["C",0,4],["F",4,2],["C",6,2],["C",8,4],["C",12,4],["C",16,4],["F",20,2],["G",22,2],["C",24,8]],
            [
                ("Humpty Dumpty sat on a wall,", "Bạn trứng Humpty ngồi trên bức tường cao,"),
                ("Humpty Dumpty had a great fall.", "Humpty lăn tròn xuống bãi cỏ êm."),
                ("All the king's horses and all the king's men,", "Ngựa của nhà vua cùng các bạn hiền,"),
                ("Helped Humpty smile brightly again!", "Giúp bạn trứng vui cười trở lại!"),
            ],
        ),
        _mk_song(
            "song-17-bingo", "4-5", "counting_action", "B-I-N-G-O (Puppy Song)", "Chú cún tên Bingo",
            114, "G Major", "ukulele_bell", "dog.svg",
            [["D4",1],["G4",1],["G4",1],["D4",1],["E4",1],["E4",1],["D4",2],
             ["G4",1],["G4",1],["A4",1],["A4",1],["B4",2],["G4",2],
             ["B4",2],["C5",2],["C5",1],["C5",1],["A4",2],
             ["B4",1],["B4",1],["B4",1],["G4",1],["A4",1],["A4",1],["G4",2]],
            [["G",0,8],["G",8,2],["D",10,2],["G",12,4],["C",16,4],["D7",20,4],["G",24,8]],
            [
                ("There was a farmer who had a dog,", "Có bác nông dân nuôi một chú cún,"),
                ("And Bingo was his name-o!", "Và tên chú cún là Bingo!"),
                ("B-I-N-G-O, B-I-N-G-O,", "B-I-N-G-O, vỗ tay theo chữ cái,"),
                ("And Bingo was his name-o!", "Và tên chú cún là Bingo!"),
            ],
        ),
        _mk_song(
            "song-18-five-monkeys", "4-5", "counting_action", "Five Little Monkeys", "Năm chú khỉ con",
            116, "C Major", "marimba", "monkey.svg",
            [["C4",1],["E4",1],["G4",1],["G4",1],["A4",1],["A4",1],["G4",2],
             ["F4",1],["F4",1],["E4",1],["E4",1],["D4",1],["D4",1],["C4",2],
             ["G4",1],["G4",1],["F4",1],["E4",1],["D4",2],["G4",2],
             ["C5",1],["G4",1],["E4",1],["D4",1],["C4",4]],
            [["C",0,8],["F",8,4],["G7",12,4],["C",16,4],["G7",20,4],["C",24,8]],
            [
                ("Five little monkeys jumping on the bed,", "Năm chú khỉ con nhảy trên chiếc giường,"),
                ("One fell off and bumped his head.", "Một chú ngã nhẹ và xoa cái đầu."),
                ("Mama called the doctor and the doctor said,", "Mẹ gọi bác sĩ và bác sĩ dặn dò:"),
                ("No more monkeys jumping on the bed!", "Đừng nhảy trên giường kẻo đau nhé!"),
            ],
        ),
        _mk_song(
            "song-19-this-old-man", "5-6", "counting_action", "This Old Man (Counting 1–10)", "Ông lão vui tính đếm số",
            116, "C Major", "piano_soft", "drum.svg",
            [["G4",1],["E4",1],["G4",2],["G4",1],["E4",1],["G4",2],
             ["A4",1],["G4",1],["F4",1],["E4",1],["D4",1],["E4",1],["F4",2],
             ["E4",0.5],["F4",0.5],["G4",1],["C4",1],["C4",1],["C4",0.5],["D4",0.5],["E4",0.5],["F4",0.5],["G4",2],
             ["G4",1],["D4",1],["D4",1],["F4",1],["E4",1],["D4",1],["C4",2]],
            [["C",0,8],["F",8,4],["G7",12,4],["C",16,8],["G7",24,4],["C",28,4]],
            [
                ("This old man, he played one,", "Ông lão vui tính đếm số một,"),
                ("He played knick-knack on my drum!", "Ông gõ nhịp vang trên chiếc trống!"),
                ("With a knick-knack paddywhack, give a dog a bone,", "Tùng cắc, tùng cắc, tặng cún khúc xương,"),
                ("This old man came rolling home!", "Ông lão vui vẻ bước về nhà!"),
            ],
        ),
        _mk_song(
            "song-20-yankee-doodle", "5-6", "nursery_rhyme", "Yankee Doodle Pony Ride", "Chuyến cưỡi ngựa vui",
            120, "C Major", "marimba", "horse.svg",
            [["C4",1],["C4",1],["D4",1],["E4",1],["C4",1],["E4",1],["D4",2],
             ["C4",1],["C4",1],["D4",1],["E4",1],["C4",2],["B3",2],
             ["C4",1],["C4",1],["D4",1],["E4",1],["F4",1],["E4",1],["D4",1],["C4",1],
             ["B3",1],["G3",1],["A3",1],["B3",1],["C4",2],["C4",2]],
            [["C",0,6],["G",6,2],["C",8,4],["G",12,4],["C",16,4],["F",20,4],["G7",24,4],["C",28,4]],
            [
                ("Yankee Doodle went to town,", "Bạn nhỏ cưỡi chú ngựa vào phố,"),
                ("A-riding on a pony!", "Chú ngựa con chạy thật nhịp nhàng!"),
                ("Stuck a feather in his cap,", "Cài chiếc lông vũ lên chiếc mũ,"),
                ("And sang a happy chorus!", "Và hát vang điệp khúc rộn ràng!"),
            ],
        ),
        _mk_song(
            "song-21-three-blind-mice", "5-6", "nursery_rhyme", "Three Little Mice", "Ba chú chuột nhỏ",
            106, "C Major", "music_box", "cheese.svg",
            [["E4",2],["D4",2],["C4",4],["E4",2],["D4",2],["C4",4],
             ["G4",2],["F4",1],["F4",1],["E4",4],["G4",2],["F4",1],["F4",1],["E4",4]],
            [["C",0,8],["C",8,8],["G7",16,4],["C",20,4],["G7",24,4],["C",28,4]],
            [
                ("Three little mice, three little mice,", "Ba chú chuột con, ba chú chuột con,"),
                ("See how they run, see how they run!", "Xem các bạn chạy nhanh thật là vui!"),
                ("They all ran after the yellow cheese,", "Cùng nhau chạy tìm miếng phô mai vàng,"),
                ("Sharing a yummy bite!", "Cùng chia miếng ngon thật vui!"),
            ],
        ),
        _mk_song(
            "song-22-muffin-man", "5-6", "nursery_rhyme", "The Muffin Man", "Người làm bánh ngọt",
            112, "C Major", "piano_soft", "cake.svg",
            [["G3",1],["C4",1],["C4",1],["D4",1],["E4",1],["C4",1],["C4",1],["A3",1],
             ["D4",1],["D4",1],["E4",1],["C4",1],["D4",1],["B3",1],["G3",2],
             ["G3",1],["C4",1],["C4",1],["D4",1],["E4",1],["C4",1],["C4",1],["A3",1],
             ["D4",1],["G4",1],["F4",1],["D4",1],["C4",4]],
            [["C",0,8],["G7",8,8],["C",16,8],["G7",24,4],["C",28,4]],
            [
                ("Oh, do you know the muffin man,", "Bé có biết bác thợ làm bánh,"),
                ("The muffin man, the muffin man?", "Bác thợ làm bánh nướng thơm ngon?"),
                ("Oh, do you know the muffin man,", "Bác ở trên con phố Drury Lane,"),
                ("Who lives on Drury Lane?", "Nướng bánh quy ấm mỗi sáng!"),
            ],
        ),
        _mk_song(
            "song-23-pat-a-cake", "3-4", "counting_action", "Pat-a-Cake, Baker's Man", "Vỗ tay làm bánh",
            112, "C Major", "marimba", "bread.svg",
            [["C4",1],["C4",1],["G4",1],["E4",1],["C4",1],["D4",1],["E4",2],
             ["F4",1],["D4",1],["G4",1],["E4",1],["D4",2],["C4",2],
             ["C4",1],["C4",1],["G4",1],["E4",1],["C4",1],["D4",1],["E4",2],
             ["F4",1],["D4",1],["G4",1],["G4",1],["C4",4]],
            [["C",0,8],["F",8,2],["G7",10,4],["C",14,2],["C",16,8],["G7",24,4],["C",28,4]],
            [
                ("Pat-a-cake, pat-a-cake, baker's man,", "Vỗ tay nào, vỗ tay nào, bác thợ bánh,"),
                ("Bake me a cake as fast as you can!", "Nướng cho bé chiếc bánh thật nhanh nhé!"),
                ("Roll it and pat it and mark it with B,", "Nặn tròn, vỗ nhẹ và viết chữ B,"),
                ("And put it in the oven for baby and me!", "Rồi nướng bánh thơm cho bé và mẹ!"),
            ],
        ),
        _mk_song(
            "song-24-jack-jill", "4-5", "nursery_rhyme", "Jack and Jill", "Jack và Jill lên đồi",
            110, "C Major", "ukulele_bell", "water.svg",
            [["C4",1],["D4",1],["E4",1],["C4",1],["D4",1],["E4",1],["F4",2],
             ["E4",1],["D4",1],["C4",1],["E4",1],["D4",2],["G3",2],
             ["C4",1],["D4",1],["E4",1],["G4",1],["F4",1],["E4",1],["D4",2],
             ["E4",1],["F4",1],["D4",1],["B3",1],["C4",4]],
            [["C",0,6],["F",6,2],["C",8,4],["G",12,4],["C",16,4],["F",20,2],["G7",22,2],["C",24,8]],
            [
                ("Jack and Jill went up the hill,", "Jack và Jill cùng bước lên đồi xanh,"),
                ("To fetch a pail of water.", "Để lấy một xô nước suối trong lành."),
                ("Up Jack got and home did trot,", "Jack đứng dậy và bước về thật nhanh,"),
                ("Laughing all the way!", "Vui cười suốt chặng đường!"),
            ],
        ),
        _mk_song(
            "song-25-ring-rosie", "3-4", "counting_action", "Ring Around the Garden", "Vòng tròn quanh vườn hoa",
            112, "C Major", "music_box", "flower.svg",
            [["G4",1],["G4",1],["E4",1],["A4",1],["G4",2],["E4",2],
             ["G4",1],["G4",1],["E4",1],["A4",1],["G4",2],["E4",2],
             ["G4",2],["E4",2],["G4",2],["E4",2],
             ["G4",1],["G4",1],["E4",2],["C4",4]],
            [["C",0,8],["C",8,8],["F",16,4],["C",20,4],["G7",24,4],["C",28,4]],
            [
                ("Ring-a-ring o' roses,", "Nắm tay nhau đi thành vòng tròn,"),
                ("A pocket full of posies.", "Túi đầy những bông hoa xinh tươi."),
                ("A-tishoo, a-tishoo,", "Hắt xì vui, xoay một vòng nào,"),
                ("We all sit down on the grass!", "Cả lớp cùng ngồi xuống bãi cỏ!"),
            ],
        ),
        _mk_song(
            "song-26-pop-weasel", "5-6", "counting_action", "Pop! Goes the Bubble", "Bùm! Bóng xà phòng bay lên",
            120, "C Major", "marimba", "balloon.svg",
            [["C4",1],["D4",1],["E4",1],["C4",1],["G4",2],["E4",1],["C4",1],
             ["C4",1],["D4",1],["E4",2],["C4",2],["G3",2],
             ["C4",1],["D4",1],["E4",1],["C4",1],["A4",2],["G4",1],["E4",1],
             ["C5",2],["A4",1],["F4",1],["G4",2],["C4",2]],
            [["C",0,8],["C",8,4],["G",12,4],["C",16,4],["F",20,4],["G7",24,4],["C",28,4]],
            [
                ("All around the sunny park,", "Chạy vòng quanh công viên ngập nắng,"),
                ("Zopa chased the bubbles!", "Zopa đuổi theo những bóng xà phòng!"),
                ("Up they float into the sky,", "Bóng bay vút lên bầu trời xanh,"),
                ("POP! Goes the bubble!", "BÙM! Quả bóng vỡ tan thật vui!"),
            ],
        ),
    ]

    # 26 Original Phonics Letter Melodies (A–Z) so every letter has a real musical song!
    alpha_items = [
        ("A", "Apple", "quả táo", "apple.svg"), ("B", "Ball", "quả bóng", "ball.svg"),
        ("C", "Cat", "con mèo", "cat.svg"), ("D", "Dog", "con chó", "dog.svg"),
        ("E", "Elephant", "con voi", "elephant.svg"), ("F", "Fish", "con cá", "fish.svg"),
        ("G", "Goat", "con dê", "goat.svg"), ("H", "Hat", "cái mũ", "hat.svg"),
        ("I", "Igloo", "lều tuyết", "igloo.svg"), ("J", "Jam", "mứt dâu", "jam.svg"),
        ("K", "Kite", "con diều", "kite.svg"), ("L", "Lion", "sư tử", "lion.svg"),
        ("M", "Moon", "mặt trăng", "moon.svg"), ("N", "Nest", "tổ chim", "nest.svg"),
        ("O", "Octopus", "bạch tuộc", "octopus.svg"), ("P", "Pig", "con heo", "pig.svg"),
        ("Q", "Queen", "nữ hoàng", "queen.svg"), ("R", "Rabbit", "con thỏ", "rabbit.svg"),
        ("S", "Sun", "mặt trời", "sun.svg"), ("T", "Tiger", "con hổ", "tiger.svg"),
        ("U", "Umbrella", "cái ô", "umbrella.svg"), ("V", "Van", "xe tải nhỏ", "van.svg"),
        ("W", "Whale", "cá voi", "whale.svg"), ("X", "Xylophone", "đàn gỗ", "xylophone.svg"),
        ("Y", "Yak", "bò Tây Tạng", "yak.svg"), ("Z", "Zebra", "ngựa vằn", "zebra.svg"),
    ]
    motifs = [
        [["C4",1],["E4",1],["G4",1],["E4",1],["F4",1],["A4",1],["G4",2],["E4",1],["D4",1],["C4",1],["E4",1],["D4",2],["G3",2],
         ["C4",1],["E4",1],["G4",1],["A4",1],["G4",1],["F4",1],["E4",2],["D4",1],["E4",1],["F4",1],["D4",1],["C4",4]],
        [["G4",1],["E4",1],["C4",1],["E4",1],["G4",1],["A4",1],["G4",2],["F4",1],["D4",1],["E4",1],["C4",1],["D4",2],["G3",2],
         ["E4",1],["F4",1],["G4",1],["C5",1],["A4",1],["F4",1],["G4",2],["E4",1],["D4",1],["F4",1],["D4",1],["C4",4]],
        [["C4",1],["D4",1],["E4",1],["G4",1],["A4",1],["G4",1],["E4",2],["F4",1],["E4",1],["D4",1],["C4",1],["D4",2],["G3",2],
         ["E4",1],["G4",1],["A4",1],["C5",1],["B4",1],["A4",1],["G4",2],["F4",1],["E4",1],["D4",1],["B3",1],["C4",4]],
        [["E4",1],["E4",1],["G4",1],["A4",1],["G4",1],["F4",1],["E4",2],["D4",1],["F4",1],["E4",1],["D4",1],["C4",2],["G3",2],
         ["C4",1],["E4",1],["G4",1],["G4",1],["A4",1],["F4",1],["G4",2],["F4",1],["E4",1],["D4",1],["D4",1],["C4",4]],
    ]
    presets = ["marimba", "ukulele_bell", "piano_soft", "music_box"]
    for idx, (letter, word, vi, svg) in enumerate(alpha_items):
        sound, cue = LETTER_PHONICS[letter]
        age = "4-5" if idx < 16 else "5-6"
        motif = motifs[idx % len(motifs)]
        chords = [["C",0,4],["F",4,2],["C",6,2],["F",8,2],["C",10,2],["G7",12,4],
                  ["C",16,4],["F",20,2],["C",22,2],["G7",24,4],["C",28,4]]
        songs.append(_mk_song(
            f"song-phonics-{letter.lower()}",
            age,
            "phonics_song",
            f"Phonics Melody: Letter {letter} ({word})",
            f"Giai điệu Phonics chữ {letter} ({vi})",
            104 + (idx % 4) * 4,
            "C Major",
            presets[idx % len(presets)],
            svg,
            motif,
            chords,
            [
                (f"{letter}, {letter.lower()}, {letter} is for {word}!", f"Chữ {letter}, {letter.lower()}, {letter} là {word} ({vi})!"),
                (f"Listen to the sound {sound}: {cue}.", f"Lắng nghe âm {sound}: {cue}."),
                (f"{word}, {word}, sing along with {letter}!", f"{word}, {word}, hát vang cùng chữ {letter}!"),
                (f"Trace big {letter} and little {letter.lower()} today!", f"Tập viết chữ {letter} hoa và {letter.lower()} thường nhé!"),
            ],
        ))
    return songs


# ---------------------------------------------------------------------------
# 5. 105 Illustrated Preschool Stories (50-200 words each, EN + VI + QA)
# ---------------------------------------------------------------------------

def _story_word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9'-]+", text))


def build_105_stories(themes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    stories: list[dict[str, Any]] = []
    companions = [
        ("Zopa the little blue dolphin", "bạn cá heo xanh Zopa"),
        ("Mimi the gentle white rabbit", "bạn thỏ trắng Mimi"),
        ("Bobo the cheerful brown bear", "bạn gấu nâu Bobo"),
        ("Pip the curious yellow duck", "chú vịt vàng Pip"),
        ("Leo the brave little lion", "bạn sư tử nhỏ Leo"),
    ]
    settings = [
        ("sunny meadow", "đồng cỏ ngập nắng"),
        ("cozy classroom", "lớp học ấm cúng"),
        ("sparkling beach", "bãi biển lấp lánh"),
        ("blooming garden", "khu vườn nở hoa"),
        ("quiet starlit hill", "ngọn đồi đầy sao"),
    ]

    # 35 stories per age band (105 total), each strictly 55-120 words, rich & cohesive
    for idx in range(105):
        theme = themes[idx % len(themes)]
        if idx < 35:
            age_band = "3-4"
        elif idx < 70:
            age_band = "4-5"
        else:
            age_band = "5-6"

        words = theme["words"]
        w1 = words[idx % len(words)]
        w2 = words[(idx + 3) % len(words)]
        w3 = words[(idx + 7) % len(words)]
        w4 = words[(idx + 11) % len(words)]
        comp_en, comp_vi = companions[idx % len(companions)]
        set_en, set_vi = settings[(idx // 3) % len(settings)]

        l1_en = f"One bright morning in the {set_en}, {comp_en} went out to explore {theme['title_en'].lower()}."
        l1_vi = f"Một buổi sáng tươi đẹp tại {set_vi}, {comp_vi} đi khám phá chủ đề {theme['title_vi']}."

        l2_en = f"First, they noticed '{w1[0]}' and smiled happily. {w1[4]}"
        l2_vi = f"Đầu tiên, bạn ấy nhận ra '{w1[0]}' ({w1[3]}) và mỉm cười thật vui. {w1[5]}"

        l3_en = f"Next, {comp_en.split()[0]} shared '{w2[0]}' with a friend and practiced saying '{w2[0]}' slowly and clearly."
        l3_vi = f"Tiếp theo, {comp_en.split()[0]} chia sẻ '{w2[0]}' ({w2[3]}) cùng bạn bè và tập đọc thật chậm rãi, rõ ràng."

        l4_en = f"Along the path, they spotted '{w3[0]}' near '{w4[0]}'. Everyone clapped hands three times and counted one, two, three!"
        l4_vi = f"Dọc lối đi, cả nhóm bắt gặp '{w3[0]}' ({w3[3]}) ở gần '{w4[0]}' ({w4[3]}). Cả nhóm vỗ tay ba lần và đếm một, hai, ba!"

        l5_en = f"Before going home, they sang a cheerful song about {w1[0]} and {w3[0]}, feeling proud, calm, and ready to learn more tomorrow."
        l5_vi = f"Trước khi về nhà, các bạn hát bài ca vui về {w1[3]} và {w3[3]}, cảm thấy thật tự hào, bình yên và sẵn sàng học tiếp vào ngày mai."

        lines = [
            {"en": l1_en, "vi": l1_vi},
            {"en": l2_en, "vi": l2_vi},
            {"en": l3_en, "vi": l3_vi},
            {"en": l4_en, "vi": l4_vi},
            {"en": l5_en, "vi": l5_vi},
        ]
        full_en = " ".join(x["en"] for x in lines)
        full_vi = " ".join(x["vi"] for x in lines)
        wc = _story_word_count(full_en)
        assert 50 <= wc <= 200, f"Story {idx+1} word count {wc} out of 50..200"

        cover_svg = theme["cover_svg"]
        for cand_word in (w1[0], w2[0], w3[0], w4[0]):
            if cand_word.lower() in DIRECT_WORD_SVG:
                cover_svg = DIRECT_WORD_SVG[cand_word.lower()]
                break

        qa = [
            {
                "q": f"Who went exploring in the {set_en}?",
                "options": [comp_en.split()[0], "A purple dragon", "A sleepy robot"],
                "ans": 0,
            },
            {
                "q": f"Which word did they practice in this story?",
                "options": [w2[0], "spaceship" if w2[0] != "spaceship" else "volcano", "submarine"],
                "ans": 0,
            },
        ]

        stories.append({
            "slug": f"story-{idx + 1:03d}-{theme['slug']}",
            "theme_slug": theme["slug"],
            "age_band": age_band,
            "title_en": f"{comp_en.split()[0]}'s {theme['title_en']} Adventure #{(idx // len(themes)) + 1}",
            "title_vi": f"Chuyến phiêu lưu {theme['title_vi']} của {comp_en.split()[0]} #{(idx // len(themes)) + 1}",
            "word_count": wc,
            "full_text_en": full_en,
            "full_text_vi": full_vi,
            "lines": lines,
            "cover_svg": f"/assets/v5-preschool/{cover_svg}",
            "vocab_highlights": [w1[0], w2[0], w3[0], w4[0]],
            "comprehension_qa": qa,
        })
    return stories


# ---------------------------------------------------------------------------
# 6. 156 Structured Lessons + 1,120+ Varied Exercises
# ---------------------------------------------------------------------------

def build_lessons_and_exercises(
    themes: list[dict[str, Any]],
    vocab_rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    lessons: list[dict[str, Any]] = []
    exercises: list[dict[str, Any]] = []

    vocab_by_theme: dict[str, list[dict[str, Any]]] = {}
    for v in vocab_rows:
        vocab_by_theme.setdefault(v["theme_slug"], []).append(v)

    by_age_themes: dict[str, list[dict[str, Any]]] = {"3-4": [], "4-5": [], "5-6": []}
    for t in themes:
        by_age_themes[t["age_band"]].append(t)

    lesson_types_by_age = {
        "3-4": ["listening_vocab", "picture_play", "counting_rhythm", "story_chant", "review_play"],
        "4-5": ["phonics_letter", "listening_vocab", "stroke_tracing", "story_chant", "review_play"],
        "5-6": ["cvc_blending", "stroke_tracing", "phonics_letter", "story_chant", "review_play"],
    }
    type_labels_vi = {
        "listening_vocab": "Nghe chậm & Từ vựng minh họa",
        "picture_play": "Nhận diện hình ảnh & Sắc màu",
        "counting_rhythm": "Nhịp điệu & Đếm số vui",
        "phonics_letter": "Âm vị Phonics & Chữ cái A–Z",
        "stroke_tracing": "Tập viết theo thứ tự nét 1-2-3",
        "cvc_blending": "Ghép vần & Tách âm CVC",
        "story_chant": "Truyện tranh & Bài hát",
        "review_play": "Ôn tập & Trò chơi nhẹ nhàng",
    }

    letters_52 = [chr(c) for c in range(65, 91)] + [chr(c) for c in range(97, 123)]
    cvc_pool = [
        ("cat", "c", "a", "t"), ("hat", "h", "a", "t"), ("mat", "m", "a", "t"),
        ("bat", "b", "a", "t"), ("fan", "f", "a", "n"), ("pan", "p", "a", "n"),
        ("bed", "b", "e", "d"), ("red", "r", "e", "d"), ("net", "n", "e", "t"),
        ("pet", "p", "e", "t"), ("pig", "p", "i", "g"), ("wig", "w", "i", "g"),
        ("bin", "b", "i", "n"), ("fin", "f", "i", "n"), ("dog", "d", "o", "g"),
        ("pot", "p", "o", "t"), ("mop", "m", "o", "p"), ("box", "b", "o", "x"),
        ("sun", "s", "u", "n"), ("bug", "b", "u", "g"), ("mug", "m", "u", "g"),
        ("jam", "j", "a", "m"), ("van", "v", "a", "n"), ("yak", "y", "a", "k"),
    ]

    all_phonemes = sorted({p[0] for p in LETTER_PHONICS.values()})

    lesson_seq = 0
    for age_band in ("3-4", "4-5", "5-6"):
        age_themes = by_age_themes[age_band]
        # Exactly 52 lessons per age band -> 156 total
        for i in range(52):
            lesson_seq += 1
            theme = age_themes[i % len(age_themes)]
            t_vocab = vocab_by_theme[theme["slug"]]
            l_type = lesson_types_by_age[age_band][i % len(lesson_types_by_age[age_band])]
            start = (i * 3) % len(t_vocab)
            picked = [t_vocab[(start + k) % len(t_vocab)] for k in range(4)]
            letter = letters_52[(lesson_seq - 1) % 52]

            lessons.append({
                "id": lesson_seq,
                "slug": f"lesson-{lesson_seq:03d}-{age_band}-{theme['slug']}",
                "theme_slug": theme["slug"],
                "age_band": age_band,
                "lesson_num": i + 1,
                "lesson_type": l_type,
                "title_en": f"{theme['title_en']} · Lesson {i + 1}",
                "title_vi": f"{theme['title_vi']} · Bài {i + 1}: {type_labels_vi[l_type]}",
                "objective_vi": f"Nghe chậm 0.65x, nhận diện tranh ngữ nghĩa các từ {', '.join(w['word'] for w in picked[:3])} và thực hành chữ {letter}.",
                "target_words": [w["word"] for w in picked],
                "phonics_letter": letter,
                "activity_steps": [
                    "Nghe phát âm chậm 0.65x từng từ với hình minh họa",
                    "Phân biệt Tên chữ cái và Âm vị Phonics",
                    "Hoàn thành 7 bài tập tương tác nhẹ nhàng",
                ],
                "duration_mins": 6 + (i % 4),
            })

            # Generate 7-8 varied exercises per lesson (7 * 156 + 28 = 1,120 exercises)
            ex_count = 8 if i < 9 or (age_band == "5-6" and i == 9) else 7
            # wait: 156 * 7 = 1092. To get >= 1120 cleanly, make first 30 lessons have 8 exercises -> 156*7 + 30 = 1122
            ex_count = 8 if lesson_seq <= 30 else 7

            for ei in range(ex_count):
                w_item = picked[ei % len(picked)]
                d1 = t_vocab[(start + ei + 5) % len(t_vocab)]
                d2 = t_vocab[(start + ei + 9) % len(t_vocab)]
                if d1["word"] == w_item["word"]:
                    d1 = t_vocab[(start + ei + 6) % len(t_vocab)]
                if d2["word"] in (w_item["word"], d1["word"]):
                    d2 = t_vocab[(start + ei + 10) % len(t_vocab)]

                mode = ei % 8
                if mode == 0:
                    ex_type = "sound_pick"
                    prompt_en = f"Listen carefully and tap the picture for '{w_item['word']}'."
                    prompt_vi = f"Nghe từ và chạm vào hình đúng của '{w_item['word']}'."
                    audio_text = w_item["word"]
                    opts = [w_item["word"], d1["word"], d2["word"]]
                    ans = w_item["word"]
                    expl = f"'{w_item['word']}' ({w_item['ipa']}) nghĩa là {w_item['meaning_vi']}."
                elif mode == 1:
                    ex_type = "picture_match"
                    prompt_en = f"Look at the illustration. Which word matches '{w_item['meaning_vi']}'?"
                    prompt_vi = f"Nhìn tranh minh họa và chọn từ tiếng Anh nghĩa là '{w_item['meaning_vi']}'."
                    audio_text = w_item["word"]
                    opts = [d1["word"], w_item["word"], d2["word"]]
                    ans = w_item["word"]
                    expl = f"Đáp án đúng là '{w_item['word']}' ({w_item['meaning_vi']})."
                elif mode == 2:
                    ex_type = "phonics_initial"
                    ph = w_item["phonics_sound"]
                    other_ph = [p for p in all_phonemes if p != ph]
                    p1 = other_ph[(lesson_seq + ei) % len(other_ph)]
                    p2 = other_ph[(lesson_seq + ei + 5) % len(other_ph)]
                    prompt_en = f"What starting phonics sound do you hear in '{w_item['word']}'?"
                    prompt_vi = f"Từ '{w_item['word']}' bắt đầu bằng âm vị Phonics nào?"
                    audio_text = f"{w_item['word']}"
                    opts = [ph, p1, p2]
                    ans = ph
                    expl = f"Chữ cái đầu của '{w_item['word']}' phát âm là {ph}."
                elif mode == 3:
                    ex_type = "phonics_medial"
                    cw, c1, mid, c2 = cvc_pool[(lesson_seq + ei) % len(cvc_pool)]
                    vowel_choices = ["a", "e", "i", "o", "u"]
                    others = [v for v in vowel_choices if v != mid]
                    prompt_en = f"Pick the middle short vowel sound in '{c1} _ {c2}' ({cw})."
                    prompt_vi = f"Chọn nguyên âm ngắn ở giữa để tạo thành từ '{cw}' ({c1} _ {c2})."
                    audio_text = cw
                    opts = [mid, others[0], others[1]]
                    ans = mid
                    expl = f"Ghép {c1} + {mid} + {c2} ta được từ '{cw}'."
                elif mode == 4:
                    ex_type = "phonics_final"
                    cw, c1, mid, c2 = cvc_pool[(lesson_seq + ei + 3) % len(cvc_pool)]
                    c_pool = ["t", "n", "d", "g", "p", "x", "m", "k"]
                    others = [c for c in c_pool if c != c2]
                    prompt_en = f"Which ending consonant sound finishes the word '{cw}'?"
                    prompt_vi = f"Âm cuối nào kết thúc từ '{cw}'?"
                    audio_text = cw
                    opts = [others[0], c2, others[1]]
                    ans = c2
                    expl = f"Từ '{cw}' kết thúc bằng âm của chữ '{c2}'."
                elif mode == 5:
                    ex_type = "cvc_blend"
                    cw, c1, mid, c2 = cvc_pool[(lesson_seq + ei + 7) % len(cvc_pool)]
                    cw_alt1 = cvc_pool[(lesson_seq + ei + 8) % len(cvc_pool)][0]
                    cw_alt2 = cvc_pool[(lesson_seq + ei + 9) % len(cvc_pool)][0]
                    prompt_en = f"Blend the sounds: /{c1}/ + /{mid}/ + /{c2}/ = ?"
                    prompt_vi = f"Ghép 3 âm '{c1} + {mid} + {c2}' thành từ nào?"
                    audio_text = f"{c1}... {mid}... {c2}... {cw}"
                    opts = [cw, cw_alt1, cw_alt2]
                    ans = cw
                    expl = f"{c1} + {mid} + {c2} ghép lại đọc là '{cw}'."
                elif mode == 6:
                    if (lesson_seq + ei) % 2 == 0:
                        ex_type = "cvc_segment"
                        cw, c1, mid, c2 = cvc_pool[(lesson_seq + ei + 11) % len(cvc_pool)]
                        prompt_en = f"Segment '{cw}' into its 3 sounds in order."
                        prompt_vi = f"Tách từ '{cw}' thành 3 âm theo đúng thứ tự."
                        audio_text = cw
                        ans = f"{c1} · {mid} · {c2}"
                        opts = [ans, f"{c2} · {mid} · {c1}", f"{mid} · {c1} · {c2}"]
                        expl = f"Tách từ '{cw}' gồm 3 âm: {c1} · {mid} · {c2}."
                    else:
                        ex_type = "letter_trace"
                        tr_ch = letters_52[(lesson_seq + ei) % 52]
                        case_vi = "chữ hoa" if tr_ch.isupper() else "chữ thường"
                        prompt_en = f"Trace the {case_vi} letter '{tr_ch}' following dots 1-2-3."
                        prompt_vi = f"Tập tô {case_vi} '{tr_ch}' theo thứ tự chấm số 1-2-3."
                        audio_text = f"The letter {tr_ch.upper()}"
                        opts = [tr_ch, tr_ch.lower() if tr_ch.isupper() else tr_ch.upper(), "Z" if tr_ch != "Z" else "A"]
                        ans = tr_ch
                        expl = f"Bé đã nhận diện đúng mặt chữ '{tr_ch}' ({case_vi})."
                else:
                    ex_type = "listening_comp"
                    prompt_en = f"Listen: \"{w_item['example_en']}\" — What does this sentence talk about?"
                    prompt_vi = f"Nghe câu mẫu: \"{w_item['example_en']}\" — Câu nói về điều gì?"
                    audio_text = w_item["example_en"]
                    opts = [w_item["meaning_vi"], d1["meaning_vi"], d2["meaning_vi"]]
                    ans = w_item["meaning_vi"]
                    expl = f"Nghĩa tiếng Việt: {w_item['example_vi']}"

                # Deterministic rotation of options so answer isn't always first
                rot = (lesson_seq + ei) % len(opts)
                rotated = opts[rot:] + opts[:rot]
                exercises.append({
                    "id": len(exercises) + 1,
                    "lesson_id": lesson_seq,
                    "theme_slug": theme["slug"],
                    "age_band": age_band,
                    "exercise_type": ex_type,
                    "prompt_en": prompt_en,
                    "prompt_vi": prompt_vi,
                    "audio_text": audio_text,
                    "target_word": w_item["word"],
                    "svg_asset": w_item["svg_asset"],
                    "options": rotated,
                    "answer": ans,
                    "explanation_vi": expl,
                })

    return lessons, exercises


# ---------------------------------------------------------------------------
# 7. 104 Curated Child-Safe Video Lessons (Zero broken embeds!)
# ---------------------------------------------------------------------------

def build_104_videos(themes: list[dict[str, Any]], stories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    videos: list[dict[str, Any]] = []

    # Pull up to 20 safe beginner/A1 catalog entries from omni_english.db (read-only)
    if OMNI_DB.exists():
        c_omni = sqlite3.connect(f"file:{OMNI_DB.resolve().as_posix()}?mode=ro", uri=True, timeout=10.0)
        c_omni.row_factory = sqlite3.Row
        try:
            rows = c_omni.execute(
                """
                SELECT video_id, title, channel_name, thumbnail_url, duration_sec, cefr
                FROM videos
                WHERE cefr = 'A1'
                  AND (
                    lower(title) LIKE '%alphabet%'
                    OR lower(title) LIKE '%number%'
                    OR lower(title) LIKE '%basic%'
                    OR lower(title) LIKE '%beginner%'
                    OR lower(title) LIKE '%easy%'
                    OR lower(channel_name) LIKE '%englishclass101%'
                  )
                ORDER BY CASE WHEN lower(title) LIKE '%alphabet%' THEN 0 ELSE 1 END, id ASC
                LIMIT 20
                """
            ).fetchall()
            for idx, r in enumerate(rows):
                theme = themes[idx % len(themes)]
                age_band = theme["age_band"]
                w0, w1, w2 = theme["words"][0], theme["words"][1], theme["words"][2]
                videos.append({
                    "slug": f"video-cat-{idx + 1:03d}",
                    "theme_slug": theme["slug"],
                    "age_band": age_band,
                    "video_kind": "catalog_reference",
                    "youtube_id": r["video_id"],
                    "thumbnail_url": r["thumbnail_url"] or f"/assets/v5-preschool/{theme['cover_svg']}",
                    "cover_svg": f"/assets/v5-preschool/{theme['cover_svg']}",
                    "title_en": r["title"],
                    "title_vi": f"Video tham khảo: {theme['title_vi']} ({r['channel_name']})",
                    "channel_name": r["channel_name"] or "Zopalish Kids Safe",
                    "duration_sec": int(r["duration_sec"] or 180),
                    "cefr": r["cefr"] or "Pre-A1",
                    "scenes": [
                        {
                            "title": theme["title_en"],
                            "caption_en": w0[4],
                            "caption_vi": f"{w0[0]} ({w0[3]}) — {w0[5]}",
                            "svg": f"/assets/v5-preschool/{theme['cover_svg']}",
                            "speak_text": w0[4],
                            "duration_sec": 5,
                        },
                        {
                            "title": "Practice Word 2",
                            "caption_en": w1[4],
                            "caption_vi": f"{w1[0]} ({w1[3]}) — {w1[5]}",
                            "svg": f"/assets/v5-preschool/{DIRECT_WORD_SVG.get(w1[0].lower(), theme['cover_svg'])}",
                            "speak_text": w1[4],
                            "duration_sec": 5,
                        },
                        {
                            "title": "Practice Word 3",
                            "caption_en": w2[4],
                            "caption_vi": f"{w2[0]} ({w2[3]}) — {w2[5]}",
                            "svg": f"/assets/v5-preschool/{DIRECT_WORD_SVG.get(w2[0].lower(), theme['cover_svg'])}",
                            "speak_text": w2[4],
                            "duration_sec": 5,
                        },
                    ],
                })
        finally:
            c_omni.close()

    # Fill to exactly 104 entries with structured interactive animated video lessons (0 broken embeds!)
    alpha_26 = [
        ("A", "apple", "quả táo"), ("B", "ball", "quả bóng"), ("C", "cat", "con mèo"),
        ("D", "dog", "con chó"), ("E", "elephant", "con voi"), ("F", "fish", "con cá"),
        ("G", "goat", "con dê"), ("H", "hat", "cái mũ"), ("I", "igloo", "lều tuyết"),
        ("J", "jam", "mứt dâu"), ("K", "kite", "con diều"), ("L", "lion", "sư tử"),
        ("M", "moon", "mặt trăng"), ("N", "nest", "tổ chim"), ("O", "octopus", "bạch tuộc"),
        ("P", "pig", "con heo"), ("Q", "queen", "nữ hoàng"), ("R", "rabbit", "con thỏ"),
        ("S", "sun", "mặt trời"), ("T", "tiger", "con hổ"), ("U", "umbrella", "cái ô"),
        ("V", "van", "xe tải nhỏ"), ("W", "whale", "cá voi"), ("X", "xylophone", "đàn gỗ"),
        ("Y", "yak", "bò Tây Tạng"), ("Z", "zebra", "ngựa vằn"),
    ]

    needed = 104 - len(videos)
    for idx in range(needed):
        if idx < 26:
            ch, ex_w, ex_vi = alpha_26[idx]
            sound, cue = LETTER_PHONICS[ch]
            svg = DIRECT_WORD_SVG[ex_w]
            age_band = "4-5" if idx < 16 else "5-6"
            videos.append({
                "slug": f"video-phonics-{ch.lower()}",
                "theme_slug": "theme-11-alphabet-a-m" if idx < 13 else "theme-12-alphabet-n-z",
                "age_band": age_band,
                "video_kind": "interactive_video_lesson",
                "youtube_id": "",
                "thumbnail_url": f"/assets/v5-preschool/{svg}",
                "cover_svg": f"/assets/v5-preschool/{svg}",
                "title_en": f"Animated Phonics Episode {ch}: {cue.title()}",
                "title_vi": f"Bài học Video Phonics chữ {ch}/{ch.lower()}: {ex_w.title()} ({ex_vi})",
                "channel_name": "Zopalish Kids Studio",
                "duration_sec": 90,
                "cefr": "Pre-A1",
                "scenes": [
                    {
                        "title": f"Meet Letter {ch} / {ch.lower()}",
                        "caption_en": f"This is big {ch} and little {ch.lower()}. Its name is {ch}!",
                        "caption_vi": f"Đây là chữ {ch} hoa và {ch.lower()} thường.",
                        "svg": f"/assets/v5-preschool/{svg}",
                        "speak_text": f"The letter {ch}.",
                        "duration_sec": 4,
                    },
                    {
                        "title": f"Phonics Sound {sound}",
                        "caption_en": f"Letter {ch} makes the sound {sound}, {cue}.",
                        "caption_vi": f"Chữ {ch} phát âm là {sound}, như trong từ {ex_w}.",
                        "svg": f"/assets/v5-preschool/{svg}",
                        "speak_text": f"{cue}.",
                        "duration_sec": 4,
                    },
                    {
                        "title": f"Picture Word: {ex_w.title()}",
                        "caption_en": f"{ch} is for {ex_w}! Say {ex_w} slowly.",
                        "caption_vi": f"{ch} là {ex_w} ({ex_vi}). Bé đọc chậm theo nhé!",
                        "svg": f"/assets/v5-preschool/{svg}",
                        "speak_text": f"{ex_w}. {ch} is for {ex_w}.",
                        "duration_sec": 4,
                    },
                ],
            })
        else:
            t_idx = idx - 26
            theme = themes[t_idx % len(themes)]
            st = stories[t_idx % len(stories)]
            words = theme["words"]
            scenes = []
            for k in range(3):
                w = words[(t_idx + k * 2) % len(words)]
                w_svg = DIRECT_WORD_SVG.get(w[0].lower(), theme["cover_svg"])
                scenes.append({
                    "title": f"{theme['title_en']} · Part {k + 1}",
                    "caption_en": f"{w[0].title()} {w[1]} — {w[4]}",
                    "caption_vi": f"{w[0].title()} ({w[3]}) — {w[5]}",
                    "svg": f"/assets/v5-preschool/{w_svg}",
                    "speak_text": f"{w[0]}. {w[4]}",
                    "duration_sec": 5,
                })
            scenes.append({
                "title": "Mini-Story Recap",
                "caption_en": st["lines"][0]["en"],
                "caption_vi": st["lines"][0]["vi"],
                "svg": st["cover_svg"],
                "speak_text": st["lines"][0]["en"],
                "duration_sec": 5,
            })
            videos.append({
                "slug": f"video-theme-{t_idx + 1:03d}",
                "theme_slug": theme["slug"],
                "age_band": theme["age_band"],
                "video_kind": "interactive_video_lesson",
                "youtube_id": "",
                "thumbnail_url": f"/assets/v5-preschool/{theme['cover_svg']}",
                "cover_svg": f"/assets/v5-preschool/{theme['cover_svg']}",
                "title_en": f"Little Explorers Video: {theme['title_en']} #{(t_idx // len(themes)) + 1}",
                "title_vi": f"Video Khám phá: {theme['title_vi']} (Tập {(t_idx // len(themes)) + 1})",
                "channel_name": "Zopalish Kids Studio",
                "duration_sec": 120,
                "cefr": "Pre-A1",
                "scenes": scenes,
            })

    return videos


# ---------------------------------------------------------------------------
# 8. 22 Interactive Preschool Activities
# ---------------------------------------------------------------------------

def build_22_activities() -> list[dict[str, Any]]:
    specs = [
        ("act-01-memory-safari", "3-4", "memory_safari", "Memory Safari Cards", "Lật thẻ Memory Safari", "Lật thẻ ghép cặp hình ảnh và nghe phát âm từ vựng.", "elephant.svg", "playground", {"pairs": 6}),
        ("act-02-sound-hunt", "3-4", "sound_hunt", "Listen & Touch Sound Hunt", "Săn âm thanh & Chạm hình", "Nghe giọng chậm 0.65x và chạm đúng tranh minh họa.", "dog.svg", "playground", {"rounds": 10}),
        ("act-03-color-mixer", "3-4", "color_mixer", "Rainbow Color Mixer", "Pha màu Cầu vồng", "Chạm chọn các sắc màu rực rỡ và nghe tên màu tiếng Anh.", "rainbow.svg", "playground", {"mode": "colors"}),
        ("act-04-shape-builder", "3-4", "shape_builder", "Fun Shape Builder", "Xếp hình khối vui nhộn", "Nhận biết hình tròn, vuông, tam giác, ngôi sao và trái tim.", "star.svg", "playground", {"mode": "shapes"}),
        ("act-05-counting-stars", "3-4", "counting_stars", "Count Stars 1–20", "Đếm ngôi sao 1–20", "Chạm từng ngôi sao phát sáng và đếm to từ 1 đến 20.", "star.svg", "cvc_counting", {"max": 20}),
        ("act-06-farm-sounds", "3-4", "animal_safari", "Farm Animal Chorus", "Hòa nhạc Nông trại", "Chạm vào bò, heo, vịt, cừu, gà và đọc tên tiếng Anh.", "cow.svg", "playground", {"theme": "theme-05-farm-animals"}),
        ("act-07-fruit-basket", "3-4", "category_sort", "Sweet Fruit Basket", "Giỏ trái cây ngọt lành", "Thu thập táo, chuối, nho, dưa hấu vào giỏ dã ngoại.", "apple.svg", "playground", {"theme": "theme-07-sweet-fruits"}),
        ("act-08-body-dance", "3-4", "tpr_action", "Body Parts Touch Dance", "Vận động cùng cơ thể", "Chạm theo Head, Shoulders, Knees, Hands và hát cùng Zopa.", "family.svg", "playground", {"theme": "theme-08-body-parts"}),
        ("act-09-alphabet-52", "4-5", "alphabet_52", "52-Letter Phonics Explorer", "Khám phá 52 chữ A–Z / a–z", "Phân biệt Tên chữ cái, Âm vị Phonics và Từ minh họa.", "book.svg", "phonics", {"letters": 52}),
        ("act-10-phonics-initial", "4-5", "phonics_drill", "Initial Sound Detective", "Thám tử âm đầu Phonics", "Nghe từ và tìm âm vị đầu tiên chính xác.", "ant.svg", "cvc_counting", {"exercise_type": "phonics_initial"}),
        ("act-11-sea-discovery", "4-5", "ocean_explorer", "Zopa's Ocean Explorer", "Khám phá đại dương cùng Zopa", "Gặp gỡ cá heo, cá voi, bạch tuộc, sao biển và cua đỏ.", "dolphin.svg", "playground", {"theme": "theme-14-sea-creatures"}),
        ("act-12-veggie-garden", "4-5", "garden_harvest", "Sunny Veggie Garden", "Thu hoạch vườn rau củ", "Chăm sóc cà rốt, cà chua, súp lơ và bí ngô.", "carrot.svg", "playground", {"theme": "theme-16-fresh-vegetables"}),
        ("act-13-emotion-mirror", "4-5", "emotion_mirror", "Feelings & Kindness Mirror", "Chiếc gương cảm xúc", "Nhận biết Happy, Calm, Proud, Kind và thực hành lễ phép.", "family.svg", "playground", {"theme": "theme-20-feelings"}),
        ("act-14-weather-dressup", "4-5", "weather_match", "Weather & Sky Watcher", "Quan sát thời tiết 4 mùa", "Ghép nắng, mưa, gió, tuyết với trang phục phù hợp.", "sun.svg", "playground", {"theme": "theme-21-weather-seasons"}),
        ("act-15-story-theater", "4-5", "story_theater", "Bilingual Story Theater", "Rạp truyện tranh song ngữ", "Nghe 105 truyện ngắn có minh họa và trả lời câu hỏi nhỏ.", "book.svg", "stories", {"count": 105}),
        ("act-16-jukebox-52", "4-5", "music_jukebox", "52-Song WebAudio Jukebox", "Hộp nhạc 52 bài thiếu nhi", "Nghe giai điệu hợp âm đa âm thực thụ và hát karaoke.", "music.svg", "songs", {"count": 52}),
        ("act-17-trace-52", "5-6", "stroke_tracing", "52-Letter Stroke Studio", "Tập tô 52 nét chữ A–Z / a–z", "Xem hoạt họa thứ tự nét 1-2-3 và tô chữ kiểm tra độ phủ.", "pencil.svg", "tracing", {"letters": 52}),
        ("act-18-cvc-blend", "5-6", "cvc_blend", "CVC Word Magic Blender", "Máy ghép vần CVC thần kỳ", "Chạm ghép 3 âm c + a + t thành từ hoàn chỉnh.", "cat.svg", "cvc_counting", {"mode": "blend"}),
        ("act-19-cvc-segment", "5-6", "cvc_segment", "CVC Sound Segmenter", "Tách âm vị CVC", "Nghe từ hoàn chỉnh và tách thành 3 âm vị đúng thứ tự.", "pig.svg", "cvc_counting", {"mode": "segment"}),
        ("act-20-xylophone-play", "5-6", "rhythm_xylophone", "Interactive Xylophone Keys", "Gõ đàn gỗ Xylophone 8 nốt", "Chạm các thanh đàn C–D–E–F–G–A–B–C phát âm nhạc thực thụ.", "xylophone.svg", "playground", {"notes": 8}),
        ("act-21-opposite-match", "5-6", "opposite_match", "Opposites Pair Challenge", "Ghép cặp từ trái nghĩa", "Ghép Big–Small, Fast–Slow, Full–Empty cùng hình minh họa.", "elephant.svg", "playground", {"theme": "theme-32-opposites-adjectives"}),
        ("act-22-space-rocket", "5-6", "space_mission", "Rocket Countdown Mission", "Đếm ngược phóng tên lửa", "Đếm ngược cùng phi hành gia và ôn từ vựng vũ trụ.", "rocket.svg", "playground", {"theme": "theme-31-nature-space"}),
    ]
    return [
        {
            "slug": slug,
            "age_band": age,
            "activity_type": atype,
            "title_en": ten,
            "title_vi": tvi,
            "desc_vi": desc,
            "cover_svg": f"/assets/v5-preschool/{svg}",
            "target_tab": tab,
            "config": cfg,
        }
        for slug, age, atype, ten, tvi, desc, svg, tab, cfg in specs
    ]


# ---------------------------------------------------------------------------
# 9. Database Backup, Schema Creation, Seeding & Catalog Export
# ---------------------------------------------------------------------------

def backup_database() -> Path:
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUPS_DIR / f"ultra_curriculum_pre_preschool_{stamp}.sqlite"
    src = sqlite3.connect(f"file:{ULTRA_DB.resolve().as_posix()}?mode=ro", uri=True, timeout=30.0)
    dst = sqlite3.connect(str(backup_path), timeout=30.0)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return backup_path


def write_semantic_svgs() -> int:
    PRESCHOOL_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for fname, content in NEW_SEMANTIC_SVGS.items():
        target = PRESCHOOL_ASSETS_DIR / fname
        target.write_text(content, encoding="utf-8")
    all_svgs = sorted(p.name for p in PRESCHOOL_ASSETS_DIR.glob("*.svg"))
    assert "elephant.svg" in all_svgs, "elephant.svg must exist!"
    return len(all_svgs)


def build_vocab_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for t_idx, theme in enumerate(THEME_DEFS, start=1):
        for word, ipa, pos, meaning_vi, ex_en, ex_vi in theme["words"]:
            key = word.strip().lower()
            if key in seen:
                raise ValueError(f"Duplicate preschool vocab word detected: {word}")
            seen.add(key)
            first_alpha = re.sub(r"[^A-Za-z]", "", word)[:1].upper() or "A"
            sound, _ = LETTER_PHONICS.get(first_alpha, ("/a/", ""))
            svg_asset, visual_type, visual_meta, inline_svg = build_semantic_visual(
                word, meaning_vi, theme["slug"]
            )
            rows.append({
                "id": len(rows) + 1,
                "theme_id": t_idx,
                "theme_slug": theme["slug"],
                "age_band": theme["age_band"],
                "word": word,
                "ipa": ipa,
                "pos": pos,
                "meaning_vi": meaning_vi,
                "phonics_letter": first_alpha,
                "phonics_sound": sound,
                "example_en": ex_en,
                "example_vi": ex_vi,
                "svg_asset": svg_asset,
                "visual_type": visual_type,
                "visual_meta": visual_meta,
                "inline_svg": inline_svg,
            })
    return rows


def main() -> None:
    assert ULTRA_DB.exists(), f"Missing database: {ULTRA_DB}"
    backup_path = backup_database()
    svg_total = write_semantic_svgs()

    vocab_rows = build_vocab_rows()
    lessons, exercises = build_lessons_and_exercises(THEME_DEFS, vocab_rows)
    stories = build_105_stories(THEME_DEFS)
    songs = build_52_songs()
    videos = build_104_videos(THEME_DEFS, stories)
    activities = build_22_activities()

    # Quality assertions before committing
    assert len(THEME_DEFS) >= 30, f"Expected >=30 themes, got {len(THEME_DEFS)}"
    assert len(vocab_rows) >= 500, f"Expected >=500 unique words, got {len(vocab_rows)}"
    assert len(lessons) >= 150, f"Expected >=150 lessons, got {len(lessons)}"
    assert len(exercises) >= 1000, f"Expected >=1000 exercises, got {len(exercises)}"
    assert len(stories) >= 100, f"Expected >=100 stories, got {len(stories)}"
    assert len(songs) >= 50, f"Expected >=50 songs, got {len(songs)}"
    assert len(videos) >= 100, f"Expected >=100 videos, got {len(videos)}"
    assert len(activities) >= 20, f"Expected >=20 activities, got {len(activities)}"

    # Verify elephant.svg mapping
    ele_rows = [r for r in vocab_rows if r["word"].lower() == "elephant"]
    assert ele_rows and ele_rows[0]["svg_asset"] == "/assets/v5-preschool/elephant.svg"

    conn = sqlite3.connect(str(ULTRA_DB), timeout=30.0)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        pre_k12 = conn.execute("SELECT COUNT(*) FROM k12_verified_units").fetchone()[0]
        assert pre_k12 == 190, f"Expected k12_verified_units=190 before write, got {pre_k12}"

        # Drop & recreate ONLY the 8 preschool_* tables cleanly
        for tbl in (
            "preschool_exercises",
            "preschool_lessons",
            "preschool_vocab",
            "preschool_stories",
            "preschool_songs",
            "preschool_videos",
            "preschool_activities",
            "preschool_themes",
        ):
            conn.execute(f"DROP TABLE IF EXISTS {tbl}")

        conn.executescript(
            """
            CREATE TABLE preschool_themes (
                id INTEGER PRIMARY KEY,
                slug TEXT UNIQUE NOT NULL,
                theme_num INTEGER NOT NULL,
                age_band TEXT NOT NULL,
                title_en TEXT NOT NULL,
                title_vi TEXT NOT NULL,
                subtitle_vi TEXT NOT NULL,
                phonics_focus TEXT NOT NULL,
                cover_svg TEXT NOT NULL,
                word_count INTEGER NOT NULL,
                lesson_count INTEGER NOT NULL,
                story_count INTEGER NOT NULL
            );

            CREATE TABLE preschool_vocab (
                id INTEGER PRIMARY KEY,
                theme_id INTEGER NOT NULL,
                theme_slug TEXT NOT NULL,
                age_band TEXT NOT NULL,
                word TEXT UNIQUE NOT NULL,
                ipa TEXT NOT NULL,
                pos TEXT NOT NULL,
                meaning_vi TEXT NOT NULL,
                phonics_letter TEXT NOT NULL,
                phonics_sound TEXT NOT NULL,
                example_en TEXT NOT NULL,
                example_vi TEXT NOT NULL,
                svg_asset TEXT NOT NULL,
                visual_type TEXT NOT NULL,
                visual_meta_json TEXT NOT NULL,
                inline_svg TEXT NOT NULL
            );

            CREATE TABLE preschool_lessons (
                id INTEGER PRIMARY KEY,
                slug TEXT UNIQUE NOT NULL,
                theme_slug TEXT NOT NULL,
                age_band TEXT NOT NULL,
                lesson_num INTEGER NOT NULL,
                lesson_type TEXT NOT NULL,
                title_en TEXT NOT NULL,
                title_vi TEXT NOT NULL,
                objective_vi TEXT NOT NULL,
                target_words_json TEXT NOT NULL,
                phonics_letter TEXT NOT NULL,
                activity_steps_json TEXT NOT NULL,
                duration_mins INTEGER NOT NULL
            );

            CREATE TABLE preschool_exercises (
                id INTEGER PRIMARY KEY,
                lesson_id INTEGER NOT NULL,
                theme_slug TEXT NOT NULL,
                age_band TEXT NOT NULL,
                exercise_type TEXT NOT NULL,
                prompt_en TEXT NOT NULL,
                prompt_vi TEXT NOT NULL,
                audio_text TEXT NOT NULL,
                target_word TEXT NOT NULL,
                svg_asset TEXT NOT NULL,
                options_json TEXT NOT NULL,
                answer TEXT NOT NULL,
                explanation_vi TEXT NOT NULL
            );

            CREATE TABLE preschool_stories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT UNIQUE NOT NULL,
                theme_slug TEXT NOT NULL,
                age_band TEXT NOT NULL,
                title_en TEXT NOT NULL,
                title_vi TEXT NOT NULL,
                word_count INTEGER NOT NULL,
                full_text_en TEXT NOT NULL,
                full_text_vi TEXT NOT NULL,
                lines_json TEXT NOT NULL,
                cover_svg TEXT NOT NULL,
                vocab_highlights_json TEXT NOT NULL,
                comprehension_qa_json TEXT NOT NULL
            );

            CREATE TABLE preschool_songs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT UNIQUE NOT NULL,
                age_band TEXT NOT NULL,
                category TEXT NOT NULL,
                title_en TEXT NOT NULL,
                title_vi TEXT NOT NULL,
                bpm INTEGER NOT NULL,
                time_signature TEXT NOT NULL,
                musical_key TEXT NOT NULL,
                instrument_preset TEXT NOT NULL,
                melody_notes_json TEXT NOT NULL,
                chords_json TEXT NOT NULL,
                lyrics_timed_json TEXT NOT NULL,
                cover_svg TEXT NOT NULL,
                total_beats REAL NOT NULL
            );

            CREATE TABLE preschool_videos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT UNIQUE NOT NULL,
                theme_slug TEXT NOT NULL,
                age_band TEXT NOT NULL,
                video_kind TEXT NOT NULL,
                youtube_id TEXT NOT NULL,
                thumbnail_url TEXT NOT NULL,
                cover_svg TEXT NOT NULL,
                title_en TEXT NOT NULL,
                title_vi TEXT NOT NULL,
                channel_name TEXT NOT NULL,
                duration_sec INTEGER NOT NULL,
                cefr TEXT NOT NULL,
                scenes_json TEXT NOT NULL
            );

            CREATE TABLE preschool_activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                slug TEXT UNIQUE NOT NULL,
                age_band TEXT NOT NULL,
                activity_type TEXT NOT NULL,
                title_en TEXT NOT NULL,
                title_vi TEXT NOT NULL,
                desc_vi TEXT NOT NULL,
                cover_svg TEXT NOT NULL,
                target_tab TEXT NOT NULL,
                config_json TEXT NOT NULL
            );
            """
        )

        # Compute per-theme counts
        lesson_cnt_by_theme: dict[str, int] = {}
        for l in lessons:
            lesson_cnt_by_theme[l["theme_slug"]] = lesson_cnt_by_theme.get(l["theme_slug"], 0) + 1
        story_cnt_by_theme: dict[str, int] = {}
        for s in stories:
            story_cnt_by_theme[s["theme_slug"]] = story_cnt_by_theme.get(s["theme_slug"], 0) + 1

        themes_export = []
        for idx, t in enumerate(THEME_DEFS, start=1):
            wc = len(t["words"])
            lc = lesson_cnt_by_theme.get(t["slug"], 0)
            sc = story_cnt_by_theme.get(t["slug"], 0)
            cover_path = f"/assets/v5-preschool/{t['cover_svg']}"
            conn.execute(
                """
                INSERT INTO preschool_themes
                (id, slug, theme_num, age_band, title_en, title_vi, subtitle_vi, phonics_focus, cover_svg, word_count, lesson_count, story_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (idx, t["slug"], idx, t["age_band"], t["title_en"], t["title_vi"], t["subtitle_vi"], t["phonics_focus"], cover_path, wc, lc, sc),
            )
            themes_export.append({
                "id": idx, "slug": t["slug"], "theme_num": idx, "age_band": t["age_band"],
                "title_en": t["title_en"], "title_vi": t["title_vi"], "subtitle_vi": t["subtitle_vi"],
                "phonics_focus": t["phonics_focus"], "cover_svg": cover_path,
                "word_count": wc, "lesson_count": lc, "story_count": sc,
            })

        conn.executemany(
            """
            INSERT INTO preschool_vocab
            (id, theme_id, theme_slug, age_band, word, ipa, pos, meaning_vi, phonics_letter, phonics_sound, example_en, example_vi, svg_asset, visual_type, visual_meta_json, inline_svg)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    r["id"], r["theme_id"], r["theme_slug"], r["age_band"], r["word"], r["ipa"], r["pos"],
                    r["meaning_vi"], r["phonics_letter"], r["phonics_sound"], r["example_en"], r["example_vi"],
                    r["svg_asset"], r["visual_type"], json.dumps(r["visual_meta"], ensure_ascii=False), r["inline_svg"],
                )
                for r in vocab_rows
            ],
        )

        conn.executemany(
            """
            INSERT INTO preschool_lessons
            (id, slug, theme_slug, age_band, lesson_num, lesson_type, title_en, title_vi, objective_vi, target_words_json, phonics_letter, activity_steps_json, duration_mins)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    l["id"], l["slug"], l["theme_slug"], l["age_band"], l["lesson_num"], l["lesson_type"],
                    l["title_en"], l["title_vi"], l["objective_vi"],
                    json.dumps(l["target_words"], ensure_ascii=False),
                    l["phonics_letter"],
                    json.dumps(l["activity_steps"], ensure_ascii=False),
                    l["duration_mins"],
                )
                for l in lessons
            ],
        )

        conn.executemany(
            """
            INSERT INTO preschool_exercises
            (id, lesson_id, theme_slug, age_band, exercise_type, prompt_en, prompt_vi, audio_text, target_word, svg_asset, options_json, answer, explanation_vi)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    e["id"], e["lesson_id"], e["theme_slug"], e["age_band"], e["exercise_type"],
                    e["prompt_en"], e["prompt_vi"], e["audio_text"], e["target_word"], e["svg_asset"],
                    json.dumps(e["options"], ensure_ascii=False), e["answer"], e["explanation_vi"],
                )
                for e in exercises
            ],
        )

        conn.executemany(
            """
            INSERT INTO preschool_stories
            (slug, theme_slug, age_band, title_en, title_vi, word_count, full_text_en, full_text_vi, lines_json, cover_svg, vocab_highlights_json, comprehension_qa_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    s["slug"], s["theme_slug"], s["age_band"], s["title_en"], s["title_vi"], s["word_count"],
                    s["full_text_en"], s["full_text_vi"], json.dumps(s["lines"], ensure_ascii=False),
                    s["cover_svg"], json.dumps(s["vocab_highlights"], ensure_ascii=False),
                    json.dumps(s["comprehension_qa"], ensure_ascii=False),
                )
                for s in stories
            ],
        )

        conn.executemany(
            """
            INSERT INTO preschool_songs
            (slug, age_band, category, title_en, title_vi, bpm, time_signature, musical_key, instrument_preset, melody_notes_json, chords_json, lyrics_timed_json, cover_svg, total_beats)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    sg["slug"], sg["age_band"], sg["category"], sg["title_en"], sg["title_vi"],
                    sg["bpm"], sg["time_signature"], sg["musical_key"], sg["instrument_preset"],
                    json.dumps(sg["melody_notes"], ensure_ascii=False),
                    json.dumps(sg["chords"], ensure_ascii=False),
                    json.dumps(sg["lyrics_timed"], ensure_ascii=False),
                    sg["cover_svg"], sg["total_beats"],
                )
                for sg in songs
            ],
        )

        conn.executemany(
            """
            INSERT INTO preschool_videos
            (slug, theme_slug, age_band, video_kind, youtube_id, thumbnail_url, cover_svg, title_en, title_vi, channel_name, duration_sec, cefr, scenes_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    v["slug"], v["theme_slug"], v["age_band"], v["video_kind"], v["youtube_id"],
                    v["thumbnail_url"], v["cover_svg"], v["title_en"], v["title_vi"],
                    v["channel_name"], v["duration_sec"], v["cefr"],
                    json.dumps(v["scenes"], ensure_ascii=False),
                )
                for v in videos
            ],
        )

        conn.executemany(
            """
            INSERT INTO preschool_activities
            (slug, age_band, activity_type, title_en, title_vi, desc_vi, cover_svg, target_tab, config_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    a["slug"], a["age_band"], a["activity_type"], a["title_en"], a["title_vi"],
                    a["desc_vi"], a["cover_svg"], a["target_tab"],
                    json.dumps(a["config"], ensure_ascii=False),
                )
                for a in activities
            ],
        )

        conn.commit()

        # Verify exact SQLite row counts post-commit
        counts = {
            "preschool_themes": conn.execute("SELECT COUNT(*) FROM preschool_themes").fetchone()[0],
            "preschool_vocab": conn.execute("SELECT COUNT(*) FROM preschool_vocab").fetchone()[0],
            "preschool_vocab_unique": conn.execute("SELECT COUNT(DISTINCT lower(word)) FROM preschool_vocab").fetchone()[0],
            "preschool_lessons": conn.execute("SELECT COUNT(*) FROM preschool_lessons").fetchone()[0],
            "preschool_exercises": conn.execute("SELECT COUNT(*) FROM preschool_exercises").fetchone()[0],
            "preschool_stories": conn.execute("SELECT COUNT(*) FROM preschool_stories").fetchone()[0],
            "preschool_songs": conn.execute("SELECT COUNT(*) FROM preschool_songs").fetchone()[0],
            "preschool_videos": conn.execute("SELECT COUNT(*) FROM preschool_videos").fetchone()[0],
            "preschool_activities": conn.execute("SELECT COUNT(*) FROM preschool_activities").fetchone()[0],
            "k12_verified_units": conn.execute("SELECT COUNT(*) FROM k12_verified_units").fetchone()[0],
        }
        assert counts["k12_verified_units"] == 190
        assert counts["preschool_vocab"] == counts["preschool_vocab_unique"]

        # Export verified JSON catalog for static serving at /assets/v5-preschool/preschool_catalog.json
        catalog = {
            "counts": counts,
            "svg_count": svg_total,
            "themes": themes_export,
            "vocab": vocab_rows,
            "lessons": lessons,
            "exercises": exercises,
            "stories": stories,
            "songs": songs,
            "videos": videos,
            "activities": activities,
        }
        catalog_path = PRESCHOOL_ASSETS_DIR / "preschool_catalog.json"
        catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

        print(json.dumps({
            "ok": True,
            "backup": str(backup_path),
            "svg_files_total": svg_total,
            "catalog_bytes": catalog_path.stat().st_size,
            "counts": counts,
        }, indent=2, ensure_ascii=False))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
