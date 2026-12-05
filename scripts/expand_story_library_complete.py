"""
Zopalish Aurora — Complete Long-Form Illustrated Story Library & Artwork Builder.

1. Backs up `data/omni_english.db` via `sqlite3.Connection.backup()` before any edits.
2. Generates cohesive, semantic original SVG book covers & multi-scene chapter
   illustrations inside `web_portal/assets/story-covers/` (zero placeholder clones,
   zero clock images on Walden).
3. Enriches all 56 public-domain classics (`pg-*`) in `omni_english.db.storybooks`
   from verified Project Gutenberg / GITenberg full-text files cached in
   `.cache/gutenberg_texts/`, stripping all Gutenberg headers/footers/TOCs,
   splitting into genuine chapters with authentic titles, Vietnamese study synopses,
   semantic scene SVGs, and text-grounded 3-option comprehension quizzes.
4. Upgrades the 6 `a1-story-*` graded readers (`220-420w`) and adds 8 `Preschool`
   mini-stories (`70-185w`) + 6 `A2 Short Stories` (`550-1,150w`).
5. Strictly preserves `data/ultra_curriculum.sqlite.v5_verified_stories` (12 rows)
   so `educational_quality_gate.py --strict` continues to pass cleanly.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any

ROOT = Path(r"E:\Zopalish_ULTRA")
OMNI_DB = ROOT / "data" / "omni_english.db"
BACKUP_DIR = ROOT / "data" / "backups"
CACHE_DIR = ROOT / ".cache" / "gutenberg_texts"
COVERS_DIR = ROOT / "web_portal" / "assets" / "story-covers"

# ---------------------------------------------------------------------------
# 1. Semantic Original SVG Art Generator (Covers + 3+ Multi-Scene Illustrations)
# ---------------------------------------------------------------------------

def _svg_wrap(width: int, height: int, bg_a: str, bg_b: str, body: str, uid: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">'
        f'<defs>'
        f'<linearGradient id="bg_{uid}" x1="0%" y1="0%" x2="100%" y2="100%">'
        f'<stop offset="0%" stop-color="{bg_a}"/><stop offset="100%" stop-color="{bg_b}"/>'
        f'</linearGradient>'
        f'<radialGradient id="glow_{uid}" cx="50%" cy="35%" r="55%">'
        f'<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.34"/>'
        f'<stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>'
        f'</radialGradient>'
        f'</defs>'
        f'<rect width="{width}" height="{height}" rx="20" fill="url(#bg_{uid})"/>'
        f'<rect width="{width}" height="{height}" rx="20" fill="url(#glow_{uid})"/>'
        f'{body}'
        f'</svg>'
    )


def _scene_walden(variant: int, cover: bool) -> str:
    h = 800 if cover else 450
    y_off = 170 if cover else 0
    if variant == 0:  # Woodland cabin by calm Walden Pond
        body = f"""
        <circle cx="470" cy="{95+y_off//3}" r="42" fill="#FEF08A" opacity="0.88"/>
        <path d="M0 {250+y_off} Q150 {195+y_off} 320 {245+y_off} T600 {230+y_off} L600 {h} L0 {h} Z" fill="#14532D"/>
        <path d="M0 {300+y_off} L600 {300+y_off} L600 {h} L0 {h} Z" fill="#0F4C5C" opacity="0.92"/>
        <ellipse cx="300" cy="{370+y_off}" rx="240" ry="26" fill="#38BDF8" opacity="0.22"/>
        <polygon points="85,{265+y_off} 115,{150+y_off} 145,{265+y_off}" fill="#064E3B"/>
        <polygon points="125,{268+y_off} 160,{130+y_off} 195,{268+y_off}" fill="#047857"/>
        <polygon points="445,{265+y_off} 485,{140+y_off} 525,{265+y_off}" fill="#064E3B"/>
        <rect x="240" y="{205+y_off}" width="110" height="72" rx="4" fill="#78350F"/>
        <polygon points="228,{208+y_off} 295,{158+y_off} 362,{208+y_off}" fill="#451A03"/>
        <rect x="282" y="{232+y_off}" width="24" height="45" fill="#451A03"/>
        <rect x="315" y="{222+y_off}" width="22" height="22" rx="2" fill="#FDE047"/>
        <rect x="260" y="{162+y_off}" width="12" height="26" fill="#57534E"/>
        <circle cx="266" cy="{148+y_off}" r="8" fill="#E2E8F0" opacity="0.5"/>
        """
        return _svg_wrap(600, h, "#A7F3D0", "#065F46", body, f"walden_{variant}_{cover}")
    if variant == 1:  # Sunbeams in pine forest & bean-field
        body = f"""
        <polygon points="120,0 260,0 380,{h} 40,{h}" fill="#FEF9C3" opacity="0.18"/>
        <polygon points="340,0 480,0 590,{h} 250,{h}" fill="#FEF08A" opacity="0.14"/>
        <rect x="70" y="60" width="22" height="{h-60}" fill="#451A03"/>
        <rect x="190" y="30" width="28" height="{h-30}" fill="#78350F"/>
        <rect x="430" y="45" width="24" height="{h-45}" fill="#451A03"/>
        <rect x="520" y="80" width="18" height="{h-80}" fill="#78350F"/>
        <path d="M0 {h-95} Q160 {h-130} 320 {h-95} T600 {h-105} L600 {h} L0 {h} Z" fill="#15803D"/>
        <circle cx="150" cy="{h-70}" r="14" fill="#4ADE80"/>
        <circle cx="290" cy="{h-60}" r="16" fill="#22C55E"/>
        <circle cx="460" cy="{h-72}" r="14" fill="#4ADE80"/>
        """
        return _svg_wrap(600, h, "#ECFDF5", "#047857", body, f"walden_{variant}_{cover}")
    # Variant 2: Autumn shore, canoe & misty mountains
    body = f"""
    <polygon points="0,{260+y_off//2} 190,{120+y_off//2} 370,{260+y_off//2}" fill="#0F766E" opacity="0.55"/>
    <polygon points="240,{260+y_off//2} 430,{105+y_off//2} 600,{260+y_off//2}" fill="#115E59" opacity="0.65"/>
    <rect y="{250+y_off//2}" width="600" height="{h}" fill="#0E7490" opacity="0.82"/>
    <path d="M180 {310+y_off//2} Q300 {348+y_off//2} 420 {310+y_off//2} L395 {326+y_off//2} Q300 {356+y_off//2} 205 {326+y_off//2} Z" fill="#92400E"/>
    <line x1="275" y1="{282+y_off//2}" x2="320" y2="{342+y_off//2}" stroke="#FDE68A" stroke-width="4" stroke-linecap="round"/>
    <circle cx="110" cy="{225+y_off//2}" r="36" fill="#F97316" opacity="0.88"/>
    <circle cx="505" cy="{215+y_off//2}" r="42" fill="#EA580C" opacity="0.86"/>
    """
    return _svg_wrap(600, h, "#FFEDD5", "#134E4A", body, f"walden_{variant}_{cover}")


def _scene_sherlock(variant: int, cover: bool) -> str:
    h = 800 if cover else 450
    y = 170 if cover else 0
    if variant == 0:  # Baker Street fog lamp & magnifying glass
        body = f"""
        <rect x="65" y="{140+y}" width="110" height="{h}" fill="#1E293B"/>
        <rect x="430" y="{115+y}" width="130" height="{h}" fill="#0F172A"/>
        <rect x="195" y="{180+y}" width="210" height="{h}" fill="#1E293B" opacity="0.78"/>
        <rect x="294" y="{120+y}" width="12" height="{h}" fill="#334155"/>
        <circle cx="300" cy="{115+y}" r="34" fill="#FDE047" opacity="0.35"/>
        <polygon points="282,{112+y} 318,{112+y} 310,{136+y} 290,{136+y}" fill="#FEF08A"/>
        <circle cx="330" cy="{255+y}" r="64" fill="#E0F2FE" fill-opacity="0.22" stroke="#F59E0B" stroke-width="10"/>
        <line x1="378" y1="{303+y}" x2="445" y2="{370+y}" stroke="#78350F" stroke-width="16" stroke-linecap="round"/>
        <path d="M0 {340+y} Q160 {310+y} 330 {340+y} T600 {330+y} L600 {h} L0 {h} Z" fill="#94A3B8" opacity="0.24"/>
        """
        return _svg_wrap(600, h, "#1E293B", "#020617", body, f"sherlock_{variant}_{cover}")
    if variant == 1:  # Victorian study hearth, violin & clues
        body = f"""
        <rect x="180" y="{155+y}" width="240" height="220" rx="12" fill="#451A03"/>
        <path d="M235 {375+y} Q300 {235+y} 365 {375+y} Z" fill="#F97316" opacity="0.9"/>
        <path d="M265 {375+y} Q300 {275+y} 335 {375+y} Z" fill="#FACC15"/>
        <rect x="95" y="{265+y}" width="410" height="22" rx="6" fill="#78350F"/>
        <ellipse cx="145" cy="{220+y}" rx="28" ry="42" fill="#B45309"/>
        <rect x="141" y="{145+y}" width="8" height="65" fill="#451A03"/>
        <rect x="405" y="{215+y}" width="70" height="46" rx="4" fill="#FEF3C7" transform="rotate(-8 405 {215+y})"/>
        """
        return _svg_wrap(600, h, "#312E81", "#0F172A", body, f"sherlock_{variant}_{cover}")
    # Variant 2: Baskerville moors & hound silhouette under full moon
    body = f"""
    <circle cx="465" cy="{95+y//2}" r="52" fill="#FEF9C3" opacity="0.92"/>
    <path d="M0 {280+y} Q150 {210+y} 310 {270+y} T600 {245+y} L600 {h} L0 {h} Z" fill="#1E1B4B"/>
    <path d="M0 {335+y} Q210 {295+y} 400 {340+y} T600 {325+y} L600 {h} L0 {h} Z" fill="#0F172A"/>
    <circle cx="240" cy="{295+y}" r="12" fill="#FDE047" opacity="0.7"/>
    <path d="M90 {310+y} Q150 {270+y} 210 {308+y}" stroke="#CBD5E1" stroke-width="5" fill="none" opacity="0.35"/>
    """
    return _svg_wrap(600, h, "#0F172A", "#312E81", body, f"sherlock_{variant}_{cover}")


def _scene_alice(variant: int, cover: bool) -> str:
    h = 800 if cover else 450
    y = 170 if cover else 0
    if variant == 0:  # White rabbit & enchanted keyhole garden
        body = f"""
        <circle cx="300" cy="{225+y}" r="120" fill="#F5F3FF" opacity="0.22"/>
        <path d="M250 {390+y} L272 {245+y} A52 52 0 1 1 328 {245+y} L350 {390+y} Z" fill="#1E1B4B" stroke="#FBBF24" stroke-width="6"/>
        <ellipse cx="290" cy="{185+y}" rx="12" ry="38" fill="#FFFFFF" transform="rotate(-12 290 {185+y})"/>
        <ellipse cx="316" cy="{182+y}" rx="12" ry="38" fill="#FFFFFF" transform="rotate(10 316 {182+y})"/>
        <circle cx="302" cy="{232+y}" r="28" fill="#FFFFFF"/>
        <circle cx="255" cy="{258+y}" r="18" fill="#FDE047" stroke="#D97706" stroke-width="4"/>
        <line x1="255" y1="{258+y}" x2="255" y2="{246+y}" stroke="#1E293B" stroke-width="2.5"/>
        <line x1="255" y1="{258+y}" x2="265" y2="{258+y}" stroke="#1E293B" stroke-width="2.5"/>
        <circle cx="120" cy="{120+y}" r="16" fill="#F472B6" opacity="0.65"/>
        <circle cx="485" cy="{140+y}" r="22" fill="#34D399" opacity="0.6"/>
        """
        return _svg_wrap(600, h, "#A855F7", "#312E81", body, f"alice_{variant}_{cover}")
    if variant == 1:  # Giant mushrooms & tea party cups
        body = f"""
        <rect x="135" y="{245+y}" width="32" height="120" rx="10" fill="#FEF3C7"/>
        <path d="M70 {250+y} Q150 {155+y} 230 {250+y} Z" fill="#F43F5E"/>
        <circle cx="125" cy="{215+y}" r="12" fill="#FFF"/>
        <circle cx="170" cy="{225+y}" r="9" fill="#FFF"/>
        <rect x="425" y="{220+y}" width="38" height="145" rx="12" fill="#FEF3C7"/>
        <path d="M350 {230+y} Q444 {125+y} 538 {230+y} Z" fill="#06B6D4"/>
        <circle cx="420" cy="{185+y}" r="14" fill="#FEF08A"/>
        <rect x="235" y="{310+y}" width="130" height="46" rx="10" fill="#7C3AED"/>
        <ellipse cx="300" cy="{310+y}" rx="65" ry="14" fill="#C4B5FD"/>
        <rect x="282" y="{274+y}" width="36" height="32" rx="6" fill="#FDE68A"/>
        """
        return _svg_wrap(600, h, "#EC4899", "#4C1D95", body, f"alice_{variant}_{cover}")
    # Variant 2: Checkered Looking-Glass crown & rose garden
    body = f"""
    <rect x="100" y="{310+y}" width="80" height="50" fill="#F8FAFC" opacity="0.85"/>
    <rect x="180" y="{310+y}" width="80" height="50" fill="#1E293B" opacity="0.85"/>
    <rect x="260" y="{310+y}" width="80" height="50" fill="#F8FAFC" opacity="0.85"/>
    <rect x="340" y="{310+y}" width="80" height="50" fill="#1E293B" opacity="0.85"/>
    <rect x="420" y="{310+y}" width="80" height="50" fill="#F8FAFC" opacity="0.85"/>
    <polygon points="220,{265+y} 245,{175+y} 275,{220+y} 300,{155+y} 325,{220+y} 355,{175+y} 380,{265+y}" fill="#FBBF24" stroke="#F59E0B" stroke-width="4"/>
    <circle cx="145" cy="{150+y}" r="26" fill="#FB7185"/>
    <circle cx="455" cy="{165+y}" r="24" fill="#FB7185"/>
    """
    return _svg_wrap(600, h, "#6366F1", "#1E1B4B", body, f"alice_{variant}_{cover}")


def _scene_anne(variant: int, cover: bool) -> str:
    h = 800 if cover else 450
    y = 170 if cover else 0
    if variant == 0:  # Sunlit green-gabled orchard farmhouse
        body = f"""
        <circle cx="480" cy="{95+y//3}" r="45" fill="#FDE047"/>
        <path d="M0 {280+y} Q190 {235+y} 370 {275+y} T600 {260+y} L600 {h} L0 {h} Z" fill="#4ADE80"/>
        <rect x="195" y="{190+y}" width="210" height="125" rx="6" fill="#F8FAFC"/>
        <polygon points="180,{195+y} 300,{115+y} 420,{195+y}" fill="#15803D"/>
        <polygon points="255,{195+y} 300,{135+y} 345,{195+y}" fill="#FFFFFF"/>
        <rect x="282" y="{248+y}" width="36" height="67" fill="#92400E"/>
        <rect x="220" y="{220+y}" width="34" height="36" fill="#38BDF8"/>
        <rect x="346" y="{220+y}" width="34" height="36" fill="#38BDF8"/>
        <circle cx="110" cy="{235+y}" r="46" fill="#FBCFE8"/>
        <circle cx="490" cy="{245+y}" r="42" fill="#FBCFE8"/>
        """
        return _svg_wrap(600, h, "#BAE6FD", "#16A34A", body, f"anne_{variant}_{cover}")
    if variant == 1:  # Lake of Shining Waters & blossom trees
        body = f"""
        <path d="M0 {250+y} L600 {250+y} L600 {h} L0 {h} Z" fill="#0284C7"/>
        <ellipse cx="300" cy="{330+y}" rx="190" ry="18" fill="#BAE6FD" opacity="0.5"/>
        <circle cx="120" cy="{180+y}" r="58" fill="#F9A8D4"/>
        <circle cx="170" cy="{165+y}" r="45" fill="#FBCFE8"/>
        <rect x="132" y="{215+y}" width="18" height="90" fill="#78350F"/>
        <path d="M355 {290+y} L445 {290+y} L428 {314+y} L372 {314+y} Z" fill="#B45309"/>
        """
        return _svg_wrap(600, h, "#FEF9C3", "#0EA5E9", body, f"anne_{variant}_{cover}")
    # Variant 2: Straw hat, wildflower lane & slate
    body = f"""
    <path d="M0 {310+y} Q250 {260+y} 600 {300+y} L600 {h} L0 {h} Z" fill="#22C55E"/>
    <ellipse cx="300" cy="{265+y}" rx="145" ry="38" fill="#FDE68A" stroke="#D97706" stroke-width="4"/>
    <path d="M225 {255+y} Q300 {165+y} 375 {255+y} Z" fill="#FCD34D"/>
    <path d="M225 {245+y} Q300 {260+y} 375 {245+y}" stroke="#E11D48" stroke-width="10" fill="none"/>
    <circle cx="135" cy="{335+y}" r="14" fill="#FB7185"/>
    <circle cx="465" cy="{345+y}" r="14" fill="#A855F7"/>
    """
    return _svg_wrap(600, h, "#ECFDF5", "#F59E0B", body, f"anne_{variant}_{cover}")


def _scene_treasure(variant: int, cover: bool) -> str:
    h = 800 if cover else 450
    y = 170 if cover else 0
    if variant == 0:  # Tall ship & brass compass
        body = f"""
        <circle cx="470" cy="{95+y//3}" r="42" fill="#FDE047"/>
        <rect y="{270+y}" width="600" height="{h}" fill="#0369A1"/>
        <path d="M165 {278+y} L415 {278+y} L380 {335+y} L195 {335+y} Z" fill="#78350F"/>
        <rect x="284" y="{105+y}" width="10" height="175" fill="#451A03"/>
        <polygon points="294,{115+y} 294,{250+y} 395,{220+y}" fill="#FEF3C7"/>
        <polygon points="282,{130+y} 282,{245+y} 195,{225+y}" fill="#FFFBEB"/>
        <circle cx="115" cy="{155+y}" r="48" fill="#FEF3C7" stroke="#D97706" stroke-width="7"/>
        <polygon points="115,{120+y} 126,{155+y} 115,{190+y} 104,{155+y}" fill="#DC2626"/>
        """
        return _svg_wrap(600, h, "#38BDF8", "#1E3A8A", body, f"treasure_{variant}_{cover}")
    if variant == 1:  # Parchment treasure map & spyglass
        body = f"""
        <rect x="95" y="{95+y}" width="410" height="270" rx="16" fill="#FEF3C7" stroke="#B45309" stroke-width="6"/>
        <path d="M150 {280+y} Q240 {175+y} 320 {235+y} T440 {160+y}" stroke="#92400E" stroke-width="5" stroke-dasharray="10 8" fill="none"/>
        <line x1="425" y1="{145+y}" x2="455" y2="{175+y}" stroke="#DC2626" stroke-width="8" stroke-linecap="round"/>
        <line x1="455" y1="{145+y}" x2="425" y2="{175+y}" stroke="#DC2626" stroke-width="8" stroke-linecap="round"/>
        <rect x="135" y="{310+y}" width="170" height="26" rx="8" fill="#D97706"/>
        """
        return _svg_wrap(600, h, "#F59E0B", "#78350F", body, f"treasure_{variant}_{cover}")
    # Variant 2: Tropical cove & chest of gold
    body = f"""
    <rect y="{265+y}" width="600" height="{h}" fill="#0284C7"/>
    <path d="M0 {295+y} Q220 {250+y} 420 {310+y} L600 {300+y} L600 {h} L0 {h} Z" fill="#FDE68A"/>
    <rect x="235" y="{250+y}" width="130" height="82" rx="10" fill="#78350F" stroke="#F59E0B" stroke-width="5"/>
    <rect x="235" y="{245+y}" width="130" height="22" rx="6" fill="#FACC15"/>
    <circle cx="300" cy="{285+y}" r="10" fill="#FDE047"/>
    """
    return _svg_wrap(600, h, "#22D3EE", "#0F766E", body, f"treasure_{variant}_{cover}")


def _scene_nautilus(variant: int, cover: bool) -> str:
    h = 800 if cover else 450
    y = 170 if cover else 0
    if variant == 0:  # Nautilus porthole & glowing sea creatures
        body = f"""
        <circle cx="300" cy="{225+y}" r="145" fill="#0C4A6E" stroke="#D97706" stroke-width="18"/>
        <circle cx="300" cy="{225+y}" r="120" fill="#0284C7" opacity="0.6"/>
        <path d="M210 {245+y} Q300 {185+y} 385 {245+y} Q300 {275+y} 210 {245+y}" fill="#22D3EE" opacity="0.8"/>
        <circle cx="245" cy="{175+y}" r="12" fill="#A5F3FC" opacity="0.7"/>
        <circle cx="355" cy="{155+y}" r="8" fill="#A5F3FC" opacity="0.6"/>
        <path d="M195 {305+y} Q240 {275+y} 285 {315+y} T395 {300+y}" stroke="#34D399" stroke-width="7" fill="none"/>
        """
        return _svg_wrap(600, h, "#0F172A", "#0369A1", body, f"nautilus_{variant}_{cover}")
    if variant == 1:  # Submarine hull & coral trench
        body = f"""
        <ellipse cx="300" cy="{210+y}" rx="175" ry="52" fill="#334155" stroke="#F59E0B" stroke-width="5"/>
        <rect x="265" y="{135+y}" width="70" height="36" rx="8" fill="#475569"/>
        <circle cx="235" cy="{210+y}" r="14" fill="#38BDF8"/>
        <circle cx="300" cy="{210+y}" r="14" fill="#FDE047"/>
        <circle cx="365" cy="{210+y}" r="14" fill="#38BDF8"/>
        <path d="M0 {340+y} Q150 {280+y} 310 {350+y} T600 {325+y} L600 {h} L0 {h} Z" fill="#1E1B4B"/>
        """
        return _svg_wrap(600, h, "#082F49", "#1E1B4B", body, f"nautilus_{variant}_{cover}")
    # Variant 2: Volcanic crystal cavern (Journey to the Centre of the Earth)
    body = f"""
    <polygon points="90,{h} 145,{170+y} 200,{h}" fill="#A855F7" opacity="0.78"/>
    <polygon points="220,{h} 295,{110+y} 365,{h}" fill="#38BDF8" opacity="0.82"/>
    <polygon points="395,{h} 465,{155+y} 535,{h}" fill="#2DD4BF" opacity="0.75"/>
    <circle cx="300" cy="{115+y//2}" r="36" fill="#FDE047" opacity="0.45"/>
    """
    return _svg_wrap(600, h, "#1E1B4B", "#0F172A", body, f"nautilus_{variant}_{cover}")


def _scene_generic_theme(theme: str, variant: int, cover: bool) -> str:
    """Rich multi-variant vector scenes for every remaining literary & learner category."""
    h = 800 if cover else 450
    y = 170 if cover else 0

    palettes = {
        "oz": ("#34D399", "#065F46", "#FACC15", "#10B981"),
        "peterpan": ("#1E1B4B", "#0F172A", "#FDE047", "#38BDF8"),
        "jungle": ("#15803D", "#052E16", "#FBBF24", "#4ADE80"),
        "christmas": ("#1E3A8A", "#0F172A", "#F97316", "#FDE68A"),
        "timemachine": ("#312E81", "#0F172A", "#22D3EE", "#F59E0B"),
        "gothic": ("#3B0764", "#090D16", "#E11D48", "#CBD5E1"),
        "austen": ("#FBCFE8", "#831843", "#FDE68A", "#FB7185"),
        "philosophy": ("#E0E7FF", "#312E81", "#F59E0B", "#818CF8"),
        "aroundworld": ("#0284C7", "#1E293B", "#FBBF24", "#34D399"),
        "fables": ("#FDE68A", "#78350F", "#F43F5E", "#10B981"),
        "preschool": ("#BAE6FD", "#7DD3FC", "#FDE047", "#22C55E"),
        "a1": ("#FEF3C7", "#6EE7B7", "#3B82F6", "#F59E0B"),
        "a2": ("#C7D2FE", "#1E293B", "#FBBF24", "#38BDF8"),
    }
    bg_a, bg_b, acc1, acc2 = palettes.get(theme, ("#E0E7FF", "#312E81", "#F59E0B", "#38BDF8"))

    if theme == "oz":
        if variant == 0:
            body = f"""
            <path d="M180 {h} Q280 {260+y} 300 {180+y} Q320 {260+y} 420 {h} Z" fill="#FACC15"/>
            <rect x="255" y="{75+y//2}" width="26" height="115" fill="#10B981"/>
            <rect x="288" y="{45+y//2}" width="32" height="145" fill="#059669"/>
            <rect x="326" y="{85+y//2}" width="24" height="105" fill="#34D399"/>
            <path d="M0 {220+y} Q150 {180+y} 300 {220+y} T600 {210+y} L600 {h} L0 {h} Z" fill="#16A34A" opacity="0.45"/>
            """
        elif variant == 1:
            body = f"""
            <ellipse cx="300" cy="{155+y//2}" rx="72" ry="88" fill="#F43F5E"/>
            <ellipse cx="300" cy="{155+y//2}" rx="36" ry="88" fill="#FDE047"/>
            <rect x="278" y="{275+y//2}" width="44" height="32" rx="6" fill="#78350F"/>
            <path d="M0 {340+y} Q300 {290+y} 600 {340+y} L600 {h} L0 {h} Z" fill="#DC2626" opacity="0.65"/>
            """
        else:
            body = f"""
            <path d="M80 {300+y} A220 220 0 0 1 520 {300+y}" stroke="#F43F5E" stroke-width="14" fill="none"/>
            <path d="M105 {300+y} A195 195 0 0 1 495 {300+y}" stroke="#FACC15" stroke-width="14" fill="none"/>
            <path d="M130 {300+y} A170 170 0 0 1 470 {300+y}" stroke="#34D399" stroke-width="14" fill="none"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    if theme == "peterpan":
        if variant == 0:
            body = f"""
            <circle cx="465" cy="{95+y//3}" r="48" fill="#FEF9C3"/>
            <rect x="80" y="{230+y}" width="85" height="{h}" fill="#0F172A"/>
            <rect x="235" y="{140+y}" width="65" height="{h}" fill="#1E293B"/>
            <polygon points="235,{140+y} 267,{75+y} 300,{140+y}" fill="#334155"/>
            <circle cx="267" cy="{180+y}" r="16" fill="#FDE047"/>
            <circle cx="150" cy="{110+y}" r="4" fill="#FEF08A"/>
            <circle cx="380" cy="{85+y}" r="5" fill="#38BDF8"/>
            <circle cx="520" cy="{165+y}" r="4" fill="#FEF08A"/>
            """
        elif variant == 1:
            body = f"""
            <rect y="{270+y}" width="600" height="{h}" fill="#0284C7" opacity="0.7"/>
            <path d="M170 {275+y} L430 {275+y} L390 {330+y} L210 {330+y} Z" fill="#451A03"/>
            <polygon points="300,{120+y} 300,{270+y} 390,{230+y}" fill="#E11D48"/>
            """
        else:
            body = f"""
            <circle cx="300" cy="{185+y}" r="95" fill="#15803D"/>
            <rect x="270" y="{255+y}" width="60" height="{h}" fill="#78350F"/>
            <circle cx="300" cy="{195+y}" r="18" fill="#FDE047"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    if theme == "jungle":
        if variant == 0:
            body = f"""
            <circle cx="300" cy="{130+y//2}" r="60" fill="#FEF08A" opacity="0.9"/>
            <path d="M0 {270+y} Q150 {210+y} 300 {270+y} T600 {260+y} L600 {h} L0 {h} Z" fill="#064E3B"/>
            <path d="M70 0 Q105 {160+y} 80 {340+y}" stroke="#14532D" stroke-width="14" fill="none"/>
            <path d="M510 0 Q475 {160+y} 505 {340+y}" stroke="#14532D" stroke-width="14" fill="none"/>
            """
        elif variant == 1:
            body = f"""
            <polygon points="40,{h} 180,{155+y} 320,{h}" fill="#CBD5E1"/>
            <polygon points="260,{h} 430,{125+y} 590,{h}" fill="#E2E8F0"/>
            <path d="M60 {90+y//2} Q260 {30+y//2} 540 {110+y//2}" stroke="#34D399" stroke-width="24" fill="none" opacity="0.5"/>
            """
        else:
            body = f"""
            <rect x="110" y="{140+y}" width="380" height="210" rx="22" fill="#064E3B" opacity="0.8"/>
            <circle cx="300" cy="{245+y}" r="58" fill="#FBBF24"/>
            <polygon points="270,{205+y} 285,{165+y} 300,{200+y}" fill="#FBBF24"/>
            <polygon points="330,{205+y} 315,{165+y} 300,{200+y}" fill="#FBBF24"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    if theme == "christmas":
        if variant == 0:
            body = f"""
            <rect x="130" y="{165+y}" width="340" height="190" rx="10" fill="#1E293B"/>
            <rect x="210" y="{205+y}" width="72" height="82" fill="#FDE047"/>
            <rect x="318" y="{205+y}" width="72" height="82" fill="#FDE047"/>
            <path d="M0 {345+y} L600 {345+y} L600 {h} L0 {h} Z" fill="#F8FAFC"/>
            <circle cx="120" cy="{90+y}" r="6" fill="#FFF"/>
            <circle cx="260" cy="{65+y}" r="5" fill="#FFF"/>
            <circle cx="440" cy="{115+y}" r="7" fill="#FFF"/>
            """
        elif variant == 1:
            body = f"""
            <circle cx="300" cy="{220+y}" r="92" fill="none" stroke="#16A34A" stroke-width="28"/>
            <circle cx="240" cy="{155+y}" r="10" fill="#DC2626"/>
            <circle cx="360" cy="{155+y}" r="10" fill="#DC2626"/>
            <circle cx="300" cy="{310+y}" r="12" fill="#DC2626"/>
            """
        else:
            body = f"""
            <path d="M235 {285+y} Q300 {140+y} 365 {285+y} Z" fill="#FBBF24"/>
            <circle cx="300" cy="{295+y}" r="16" fill="#D97706"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    if theme == "timemachine":
        if variant == 0:
            body = f"""
            <circle cx="300" cy="{225+y}" r="115" fill="none" stroke="#F59E0B" stroke-width="10"/>
            <circle cx="300" cy="{225+y}" r="78" fill="#22D3EE" fill-opacity="0.22" stroke="#38BDF8" stroke-width="6"/>
            <polygon points="300,{165+y} 348,{225+y} 300,{285+y} 252,{225+y}" fill="#A5F3FC" opacity="0.85"/>
            """
        elif variant == 1:
            body = f"""
            <path d="M0 {310+y} L600 {310+y} L600 {h} L0 {h} Z" fill="#1E293B"/>
            <circle cx="300" cy="{145+y}" r="42" fill="#F43F5E"/>
            <line x1="275" y1="{180+y}" x2="210" y2="{340+y}" stroke="#94A3B8" stroke-width="8"/>
            <line x1="300" y1="{185+y}" x2="300" y2="{345+y}" stroke="#94A3B8" stroke-width="8"/>
            <line x1="325" y1="{180+y}" x2="390" y2="{340+y}" stroke="#94A3B8" stroke-width="8"/>
            """
        else:
            body = f"""
            <circle cx="180" cy="{160+y}" r="60" fill="#22D3EE" opacity="0.35"/>
            <circle cx="420" cy="{250+y}" r="85" fill="#818CF8" opacity="0.35"/>
            <circle cx="300" cy="{210+y}" r="14" fill="#FDE047"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    if theme == "gothic":
        if variant == 0:
            body = f"""
            <circle cx="470" cy="{95+y//3}" r="46" fill="#F1F5F9"/>
            <rect x="200" y="{175+y}" width="200" height="{h}" fill="#0F172A"/>
            <polygon points="200,{175+y} 230,{95+y} 260,{175+y}" fill="#1E1B4B"/>
            <polygon points="340,{175+y} 370,{85+y} 400,{175+y}" fill="#1E1B4B"/>
            <rect x="285" y="{245+y}" width="30" height="55" rx="15" fill="#E11D48"/>
            """
        elif variant == 1:
            body = f"""
            <polyline points="260,{40+y//2} 310,{140+y} 275,{155+y} 340,{265+y}" stroke="#FDE047" stroke-width="9" fill="none" stroke-linecap="round"/>
            <rect x="220" y="{255+y}" width="160" height="{h}" fill="#1E293B"/>
            """
        else:
            body = f"""
            <rect x="195" y="{115+y}" width="210" height="250" rx="12" fill="#451A03" stroke="#FBBF24" stroke-width="8"/>
            <circle cx="300" cy="{220+y}" r="52" fill="#E2E8F0" opacity="0.8"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    if theme == "austen":
        if variant == 0:
            body = f"""
            <rect x="130" y="{180+y}" width="340" height="150" rx="8" fill="#FFF1F2"/>
            <polygon points="115,{180+y} 300,{105+y} 485,{180+y}" fill="#9F1239"/>
            <rect x="275" y="{250+y}" width="50" height="80" rx="25" fill="#FDE68A"/>
            <circle cx="110" cy="{295+y}" r="24" fill="#FB7185"/>
            <circle cx="490" cy="{295+y}" r="24" fill="#FB7185"/>
            """
        elif variant == 1:
            body = f"""
            <circle cx="300" cy="{225+y}" r="110" fill="#15803D"/>
            <path d="M265 {335+y} L265 {210+y} A35 35 0 0 1 335 {210+y} L335 {335+y} Z" fill="#78350F" stroke="#FDE68A" stroke-width="5"/>
            <circle cx="220" cy="{180+y}" r="14" fill="#FB7185"/>
            <circle cx="380" cy="{185+y}" r="14" fill="#F472B6"/>
            """
        else:
            body = f"""
            <rect x="160" y="{150+y}" width="280" height="190" rx="14" fill="#FFFBEB"/>
            <line x1="300" y1="{150+y}" x2="300" y2="{340+y}" stroke="#D97706" stroke-width="4"/>
            <circle cx="230" cy="{235+y}" r="30" fill="#FB7185" opacity="0.65"/>
            <circle cx="370" cy="{235+y}" r="30" fill="#38BDF8" opacity="0.65"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    if theme == "philosophy":
        if variant == 0:
            body = f"""
            <polygon points="120,{145+y} 300,{85+y} 480,{145+y}" fill="#F8FAFC"/>
            <rect x="145" y="{145+y}" width="24" height="180" fill="#E2E8F0"/>
            <rect x="235" y="{145+y}" width="24" height="180" fill="#E2E8F0"/>
            <rect x="340" y="{145+y}" width="24" height="180" fill="#E2E8F0"/>
            <rect x="430" y="{145+y}" width="24" height="180" fill="#E2E8F0"/>
            <rect x="120" y="{325+y}" width="360" height="22" fill="#CBD5E1"/>
            """
        elif variant == 1:
            body = f"""
            <rect x="140" y="{155+y}" width="155" height="185" rx="8" fill="#FFFBEB"/>
            <rect x="305" y="{155+y}" width="155" height="185" rx="8" fill="#FEF3C7"/>
            <line x1="165" y1="{200+y}" x2="270" y2="{200+y}" stroke="#64748B" stroke-width="5"/>
            <line x1="165" y1="{235+y}" x2="270" y2="{235+y}" stroke="#64748B" stroke-width="5"/>
            <line x1="330" y1="{200+y}" x2="435" y2="{200+y}" stroke="#64748B" stroke-width="5"/>
            """
        else:
            body = f"""
            <circle cx="300" cy="{220+y}" r="96" fill="#FDE68A" opacity="0.85"/>
            <path d="M0 {310+y} Q200 {270+y} 400 {310+y} T600 {300+y} L600 {h} L0 {h} Z" fill="#15803D"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    if theme == "aroundworld":
        if variant == 0:
            body = f"""
            <circle cx="300" cy="{215+y}" r="110" fill="#0EA5E9" stroke="#FBBF24" stroke-width="8"/>
            <ellipse cx="300" cy="{215+y}" rx="55" ry="110" fill="none" stroke="#BAE6FD" stroke-width="4"/>
            <line x1="190" y1="{215+y}" x2="410" y2="{215+y}" stroke="#BAE6FD" stroke-width="4"/>
            <ellipse cx="300" cy="{215+y}" rx="145" ry="38" fill="none" stroke="#FDE047" stroke-width="5" stroke-dasharray="10 8"/>
            """
        elif variant == 1:
            body = f"""
            <rect x="115" y="{215+y}" width="250" height="75" rx="12" fill="#1E293B"/>
            <rect x="365" y="{190+y}" width="95" height="100" rx="10" fill="#B91C1C"/>
            <circle cx="170" cy="{305+y}" r="22" fill="#F59E0B"/>
            <circle cx="300" cy="{305+y}" r="22" fill="#F59E0B"/>
            <circle cx="410" cy="{305+y}" r="22" fill="#F59E0B"/>
            """
        else:
            body = f"""
            <rect y="{275+y}" width="600" height="{h}" fill="#0284C7"/>
            <path d="M160 {285+y} Q300 {230+y} 440 {285+y} Z" fill="#FDE68A"/>
            <path d="M300 {250+y} Q325 {170+y} 375 {155+y}" stroke="#15803D" stroke-width="10" fill="none"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    if theme == "fables":
        if variant == 0:
            body = f"""
            <circle cx="300" cy="{155+y}" r="45" fill="#FDE047"/>
            <path d="M235 {340+y} L275 {200+y} L325 {200+y} L365 {340+y} Z" fill="#F59E0B"/>
            <path d="M160 {165+y} Q225 {115+y} 275 {165+y}" stroke="#38BDF8" stroke-width="10" fill="none" stroke-linecap="round"/>
            """
        elif variant == 1:
            body = f"""
            <path d="M0 {290+y} Q190 {240+y} 380 {290+y} T600 {275+y} L600 {h} L0 {h} Z" fill="#15803D"/>
            <polygon points="210,{280+y} 265,{180+y} 320,{280+y}" fill="#EA580C"/>
            <circle cx="265" cy="{220+y}" r="24" fill="#FB923C"/>
            """
        else:
            body = f"""
            <rect x="190" y="{175+y}" width="220" height="165" rx="18" fill="#E0F2FE" stroke="#38BDF8" stroke-width="6"/>
            <polygon points="175,{180+y} 300,{95+y} 425,{180+y}" fill="#7DD3FC"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    if theme == "preschool":
        if variant == 0:
            body = f"""
            <circle cx="485" cy="{95+y//3}" r="44" fill="#FDE047"/>
            <path d="M0 {300+y} Q180 {255+y} 360 {300+y} T600 {290+y} L600 {h} L0 {h} Z" fill="#4ADE80"/>
            <ellipse cx="260" cy="{240+y}" rx="48" ry="34" fill="#FACC15"/>
            <circle cx="308" cy="{220+y}" r="24" fill="#FACC15"/>
            <polygon points="330,{220+y} 348,{226+y} 330,{232+y}" fill="#F97316"/>
            <circle cx="314" cy="{214+y}" r="4" fill="#0F172A"/>
            """
        elif variant == 1:
            body = f"""
            <circle cx="140" cy="{115+y//2}" r="36" fill="#FFFFFF" opacity="0.85"/>
            <path d="M90 {275+y} A210 210 0 0 1 510 {275+y}" stroke="#FB7185" stroke-width="18" fill="none"/>
            <path d="M115 {275+y} A185 185 0 0 1 485 {275+y}" stroke="#FBBF24" stroke-width="18" fill="none"/>
            <path d="M140 {275+y} A160 160 0 0 1 460 {275+y}" stroke="#34D399" stroke-width="18" fill="none"/>
            """
        else:
            body = f"""
            <rect x="175" y="{205+y}" width="250" height="105" rx="22" fill="#EF4444"/>
            <rect x="200" y="{225+y}" width="54" height="44" rx="8" fill="#BAE6FD"/>
            <rect x="275" y="{225+y}" width="54" height="44" rx="8" fill="#BAE6FD"/>
            <circle cx="220" cy="{320+y}" r="24" fill="#1E293B"/>
            <circle cx="380" cy="{320+y}" r="24" fill="#1E293B"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    if theme == "a1":
        if variant == 0:
            body = f"""
            <path d="M0 {295+y} Q200 {255+y} 420 {295+y} T600 {285+y} L600 {h} L0 {h} Z" fill="#22C55E"/>
            <rect x="220" y="{185+y}" width="160" height="135" rx="28" fill="#EF4444"/>
            <rect x="245" y="{240+y}" width="110" height="58" rx="12" fill="#FCA5A5"/>
            <path d="M265 {185+y} A35 35 0 0 1 335 {185+y}" stroke="#991B1B" stroke-width="10" fill="none"/>
            """
        elif variant == 1:
            body = f"""
            <path d="M0 {295+y} L600 {295+y} L600 {h} L0 {h} Z" fill="#34D399"/>
            <rect x="175" y="{245+y}" width="250" height="95" rx="10" fill="#FB7185"/>
            <rect x="215" y="{245+y}" width="45" height="95" fill="#FFFFFF" opacity="0.6"/>
            <rect x="335" y="{245+y}" width="45" height="95" fill="#FFFFFF" opacity="0.6"/>
            <circle cx="300" cy="{155+y}" r="42" fill="#FDE047"/>
            """
        else:
            body = f"""
            <rect x="160" y="{165+y}" width="280" height="175" rx="16" fill="#FEF3C7" stroke="#D97706" stroke-width="6"/>
            <rect x="200" y="{215+y}" width="90" height="80" rx="8" fill="#F59E0B" opacity="0.45"/>
            <rect x="320" y="{215+y}" width="80" height="125" rx="6" fill="#92400E"/>
            """
        return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")

    # Default / a2
    if variant == 0:
        body = f"""
        <rect y="{270+y}" width="600" height="{h}" fill="#1E3A8A"/>
        <ellipse cx="220" cy="{295+y}" rx="48" ry="18" fill="#92400E"/>
        <rect x="208" y="{242+y}" width="24" height="34" rx="6" fill="#FACC15"/>
        <ellipse cx="395" cy="{310+y}" rx="44" ry="16" fill="#78350F"/>
        <rect x="384" y="{260+y}" width="22" height="32" rx="6" fill="#FB923C"/>
        <circle cx="485" cy="{100+y//2}" r="38" fill="#FEF9C3"/>
        """
    elif variant == 1:
        body = f"""
        <circle cx="205" cy="{275+y}" r="46" fill="none" stroke="#F8FAFC" stroke-width="8"/>
        <circle cx="395" cy="{275+y}" r="46" fill="none" stroke="#F8FAFC" stroke-width="8"/>
        <line x1="205" y1="{275+y}" x2="290" y2="{210+y}" stroke="#38BDF8" stroke-width="8"/>
        <line x1="290" y1="{210+y}" x2="395" y2="{275+y}" stroke="#38BDF8" stroke-width="8"/>
        <line x1="290" y1="{210+y}" x2="265" y2="{275+y}" stroke="#38BDF8" stroke-width="8"/>
        """
    else:
        body = f"""
        <rect x="245" y="{145+y}" width="110" height="190" rx="14" fill="#F8FAFC"/>
        <polygon points="225,{155+y} 300,{95+y} 375,{155+y}" fill="#DC2626"/>
        <circle cx="300" cy="{190+y}" r="24" fill="#FDE047"/>
        """
    return _svg_wrap(600, h, bg_a, bg_b, body, f"{theme}_{variant}_{cover}")


THEME_GENERATORS = {
    "walden": _scene_walden,
    "sherlock": _scene_sherlock,
    "alice": _scene_alice,
    "anne": _scene_anne,
    "treasure": _scene_treasure,
    "nautilus": _scene_nautilus,
}


def generate_all_story_covers() -> dict[str, list[str]]:
    """Create semantic SVG covers + 3 scene illustrations per theme in web_portal/assets/story-covers/."""
    COVERS_DIR.mkdir(parents=True, exist_ok=True)
    themes = [
        "walden", "sherlock", "alice", "anne", "treasure", "nautilus",
        "oz", "peterpan", "jungle", "christmas", "timemachine", "gothic",
        "austen", "philosophy", "aroundworld", "fables", "preschool", "a1", "a2",
    ]
    manifest: dict[str, list[str]] = {}
    for th in themes:
        gen = THEME_GENERATORS.get(th)
        cover_svg = gen(0, True) if gen else _scene_generic_theme(th, 0, True)
        cover_path = COVERS_DIR / f"{th}_cover.svg"
        cover_path.write_text(cover_svg, encoding="utf-8")

        scenes: list[str] = []
        for idx in range(3):
            sc_svg = gen(idx, False) if gen else _scene_generic_theme(th, idx, False)
            sc_name = f"{th}_scene_{idx+1}.svg"
            (COVERS_DIR / sc_name).write_text(sc_svg, encoding="utf-8")
            scenes.append(f"/assets/story-covers/{sc_name}")
        manifest[th] = [f"/assets/story-covers/{th}_cover.svg", *scenes]
    return manifest


def resolve_theme_for_slug(slug: str, category: str) -> str:
    s = slug.lower()
    if "walden" in s:
        return "walden"
    if "sherlock" in s or "scarlet" in s or "baskerville" in s or "sign-of-the-four" in s:
        return "sherlock"
    if "alice" in s or "looking-glass" in s:
        return "alice"
    if "anne-of-green" in s:
        return "anne"
    if "treasure-island" in s:
        return "treasure"
    if "twenty-thousand" in s or "centre-of-the-earth" in s:
        return "nautilus"
    if "wizard-of-oz" in s:
        return "oz"
    if "peter-pan" in s:
        return "peterpan"
    if "jungle-book" in s or "call-of-the-wild" in s or "white-fang" in s:
        return "jungle"
    if "christmas-carol" in s:
        return "christmas"
    if "time-machine" in s or "invisible-man" in s or "war-of-the-worlds" in s or "space-and-time" in s:
        return "timemachine"
    if "dracula" in s or "frankenstein" in s or "dorian" in s or "jekyll" in s or "poe" in s or "screw" in s:
        return "gothic"
    if "pride" in s or "emma" in s or "jane-eyre" in s or "wuthering" in s or "little-women" in s or "secret-garden" in s or "great-expectations" in s or "yellow-wallpaper" in s:
        return "austen"
    if "meditations" in s or "republic" in s or "leviathan" in s or "leaves-of-grass" in s:
        return "philosophy"
    if "eighty-days" in s or "robinson" in s or "gulliver" in s:
        return "aroundworld"
    if "preschool" in s:
        return "preschool"
    if "a1-story" in s or "a1" in category.lower():
        return "a1"
    if "a2-story" in s:
        return "a2"
    return "fables"


# ---------------------------------------------------------------------------
# 2. Authentic Project Gutenberg Text Cleaner & Real Chapter Splitter
# ---------------------------------------------------------------------------

def _strip_gutenberg_envelope(raw: str) -> str:
    m1 = re.search(r"\*\*\*\s*START OF (?:THE|THIS) PROJECT GUTENBERG[^\n]*\n", raw, re.I)
    m2 = re.search(r"\*\*\*\s*END OF (?:THE|THIS) PROJECT GUTENBERG", raw, re.I)
    body = raw[m1.end() if m1 else 0 : m2.start() if m2 else len(raw)]
    # Remove transcriber notes / produced by / illustrations markers / drop-cap pipes
    body = re.sub(r"\[Illustration[^\]]*\]", "", body, flags=re.I)
    body = re.sub(r"^\s*Produced by[^\n]*\n?", "", body, flags=re.I | re.M)
    body = re.sub(r"^\s*Transcriber'?s Note:[\s\S]{0,600}?\n\n", "", body, flags=re.I)
    body = re.sub(r"(?m)^\s*\|+", "", body)
    return body.replace("\r\n", "\n")


def _clean_prose_block(text: str) -> str:
    # Unwrap hard line wraps inside paragraphs while preserving paragraph breaks
    paras = re.split(r"\n\s*\n+", text.strip())
    cleaned_paras: list[str] = []
    for p in paras:
        line = re.sub(r"\s+", " ", p).strip()
        if not line:
            continue
        if re.match(r"^(?:Page\s+\d+|CONTENTS|TABLE OF CONTENTS|INDEX|FOOTNOTES?)$", line, re.I):
            continue
        if len(line) < 3:
            continue
        line = line.replace("_", "").lstrip("|")
        cleaned_paras.append(line)
    return "\n\n".join(cleaned_paras)


def _split_into_real_chapters(body: str, fallback_title: str) -> list[tuple[str, str]]:
    """Split authentic public-domain work into real chapters, skipping TOCs."""
    lines = body.split("\n")
    pat_chapter = re.compile(
        r"^(?:"
        r"(?:CHAPTER|Chapter|ADVENTURE|Adventure|STAVE|Stave|BOOK|Book|PART|Part|LETTER|Letter|ACT|Act|STORY|Story)\s+[IVXLCDM0-9]+(?:[.:—\-\s]+.*)?|"
        r"[IVXLCDM]{1,6}\.\s+[A-Z][A-Za-z0-9'\-,\s:;?!]+|"
        r"(?:FABLE|Fable)\s+[IVXLCDM0-9]+.*|"
        r"(?:Economy|Where I Lived, and What I Lived For|Reading|Sounds|Solitude|Visitors|The Bean-Field|The Village|The Ponds|Baker Farm|Higher Laws|Brute Neighbors|House-Warming|Former Inhabitants and Winter Visitors|Winter Animals|The Pond in Winter|Spring|Conclusion)"
        r")$"
    )
    markers: list[tuple[int, str, int]] = []
    for i, raw_line in enumerate(lines):
        s = raw_line.strip()
        if not s or len(s) > 95:
            continue
        if pat_chapter.match(s):
            title_full = s
            body_start = i + 1
            if len(s) <= 22:
                # Look ahead up to 2 non-empty lines for chapter subtitle (e.g. "CHAPTER I\n\nA SHIFTING REEF")
                for offset in (1, 2):
                    if i + offset < len(lines):
                        nxt = lines[i + offset].strip()
                        if nxt:
                            if len(nxt) <= 75 and not nxt.endswith(".") and not pat_chapter.match(nxt):
                                title_full = f"{s} — {nxt.title() if nxt.isupper() else nxt}"
                                body_start = i + offset + 1
                            break
            markers.append((i, re.sub(r"\s{2,}", " ", title_full), body_start))

    sections: list[tuple[str, str]] = []
    for idx, (start_line, heading, body_start) in enumerate(markers):
        end_line = markers[idx + 1][0] if idx + 1 < len(markers) else len(lines)
        chunk = "\n".join(lines[body_start:end_line])
        prose = _clean_prose_block(chunk)
        # Skip if TOC table/list leaked before actual prose
        if re.match(r"^(?:I|II|III|IV|V|CHAPTER|PART)\b[\s\S]{0,400}\b(?:II|III|IV|V|VI)\.", prose):
            continue
        wc = len(prose.split())
        if wc >= 180:
            sections.append((heading, prose))

    # Fallback if a work uses plain paragraph breaks or essays without standard headings
    if len(sections) < 2:
        full_prose = _clean_prose_block(body)
        paras = [p for p in full_prose.split("\n\n") if len(p.split()) >= 15]
        # Skip leading frontmatter/TOC paragraphs if any
        start_idx = 0
        for pi, p in enumerate(paras[:15]):
            if len(p.split()) >= 45 and not re.search(r"\bCONTENTS\b|Project Gutenberg", p, re.I):
                start_idx = pi
                break
        paras = paras[start_idx:]
        sections = []
        cur_chunk: list[str] = []
        cur_wc = 0
        part_num = 1
        for p in paras:
            cur_chunk.append(p)
            cur_wc += len(p.split())
            if cur_wc >= 950:
                sections.append((f"Part {part_num} — {fallback_title}", "\n\n".join(cur_chunk)))
                cur_chunk = []
                cur_wc = 0
                part_num += 1
        if cur_chunk and (cur_wc >= 180 or not sections):
            sections.append((f"Part {part_num} — {fallback_title}", "\n\n".join(cur_chunk)))

    return sections


def _trim_chapter_at_sentence(prose: str, max_words: int) -> str:
    words = prose.split()
    if len(words) <= max_words:
        return prose
    # Keep paragraphs up to max_words, ending cleanly on paragraph or sentence boundary
    paras = prose.split("\n\n")
    out: list[str] = []
    count = 0
    for p in paras:
        pw = len(p.split())
        if count + pw <= max_words:
            out.append(p)
            count += pw
        else:
            if count < int(max_words * 0.6):
                # Trim cleanly on sentence boundary
                sents = re.split(r"(?<=[.!?])\s+", p)
                kept: list[str] = []
                for s in sents:
                    sw = len(s.split())
                    if count + sw <= max_words:
                        kept.append(s)
                        count += sw
                    else:
                        break
                if kept:
                    out.append(" ".join(kept))
            break
    return "\n\n".join(out) if out else " ".join(words[:max_words])


def _make_chapter_quiz(title: str, prose: str, ch_num: int) -> dict[str, Any]:
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", prose) if len(s.strip()) >= 30]
    first_sent = sents[0] if sents else prose[:180]
    # Extract a distinctive content keyword (>=6 letters, not capitalized proper spam)
    candidates = re.findall(r"\b[a-z]{6,13}\b", first_sent)
    stopwords = {"before", "during", "through", "between", "without", "because", "however", "another", "nothing", "something", "himself", "herself", "thought", "around", "always", "little"}
    picked = next((w for w in candidates if w not in stopwords), None)
    if not picked:
        all_cand = re.findall(r"\b[a-z]{6,12}\b", prose[:600])
        picked = next((w for w in all_cand if w not in stopwords), "journey")
    distractors = [w for w in ["submarine", "observatory", "parliament", "lighthouse", "cathedral", "symphony"] if w != picked][:2]
    options = sorted([picked, distractors[0], distractors[1]])
    ans_idx = options.index(picked)
    return {
        "question_vi": f"Chương {ch_num} ({title}): Từ vựng nào xuất hiện trong đoạn mở đầu của chương này?",
        "options": options,
        "answer_idx": ans_idx,
        "explanation_vi": f"Từ \"{picked}\" xuất hiện ngay trong phần mở đầu của {title}.",
    }


# ---------------------------------------------------------------------------
# 3. Book Metadata Catalog (CEFR, Category, Vietnamese Title, Edition)
# ---------------------------------------------------------------------------

PG_CONFIG: dict[str, dict[str, Any]] = {
    # B1 Chapter Books (target ~2,200 - 4,800 words across 4-8 real chapters)
    "pg-11-alice-s-adventures-in-wonderland": {"cefr": "B1", "cat": "Fantasy & Adventure", "max_ch": 6, "max_w": 4400, "edition": "Abridged"},
    "pg-16-peter-pan": {"cefr": "B1", "cat": "Fantasy & Adventure", "max_ch": 6, "max_w": 4500, "edition": "Abridged"},
    "pg-55-the-wonderful-wizard-of-oz": {"cefr": "B1", "cat": "Fantasy & Adventure", "max_ch": 7, "max_w": 4600, "edition": "Abridged"},
    "pg-45-anne-of-green-gables": {"cefr": "B1", "cat": "Classic Novels", "max_ch": 6, "max_w": 4500, "edition": "Abridged"},
    "pg-113-the-secret-garden": {"cefr": "B1", "cat": "Classic Novels", "max_ch": 6, "max_w": 4400, "edition": "Abridged"},
    "pg-289-the-wind-in-the-willows": {"cefr": "B1", "cat": "Fables & Fairy Tales", "max_ch": 5, "max_w": 4300, "edition": "Abridged"},
    "pg-2781-just-so-stories": {"cefr": "B1", "cat": "Fables & Fairy Tales", "max_ch": 5, "max_w": 4200, "edition": "Abridged"},
    "pg-1597-hans-christian-andersen-s-fairy-tales": {"cefr": "B1", "cat": "Fables & Fairy Tales", "max_ch": 5, "max_w": 4200, "edition": "Abridged"},
    "pg-2591-grimms-fairy-tales": {"cefr": "B1", "cat": "Fables & Fairy Tales", "max_ch": 6, "max_w": 4400, "edition": "Abridged"},
    "pg-11339-aesop-s-fables-jones-translation": {"cefr": "A2", "cat": "A2 Short Stories", "max_ch": 3, "max_w": 1350, "edition": "Abridged"},

    # B2 Novels & Classics (target ~5,000 - 14,500 words across 6-12 real chapters)
    "pg-120-treasure-island": {"cefr": "B2", "cat": "Fantasy & Adventure", "max_ch": 10, "max_w": 11500, "edition": "Abridged"},
    "pg-103-around-the-world-in-eighty-days": {"cefr": "B2", "cat": "Fantasy & Adventure", "max_ch": 10, "max_w": 10500, "edition": "Abridged"},
    "pg-35-the-time-machine": {"cefr": "B2", "cat": "Sci-Fi & Gothic", "max_ch": 10, "max_w": 12000, "edition": "Abridged"},
    "pg-236-the-jungle-book": {"cefr": "B2", "cat": "Fantasy & Adventure", "max_ch": 7, "max_w": 9500, "edition": "Abridged"},
    "pg-46-a-christmas-carol": {"cefr": "B2", "cat": "Classic Novels", "max_ch": 5, "max_w": 14000, "edition": "Original"},
    "pg-164-twenty-thousand-leagues-under-the-seas": {"cefr": "B2", "cat": "Sci-Fi & Gothic", "max_ch": 10, "max_w": 11000, "edition": "Abridged"},
    "pg-5230-the-invisible-man": {"cefr": "B2", "cat": "Sci-Fi & Gothic", "max_ch": 10, "max_w": 10500, "edition": "Abridged"},
    "pg-215-the-call-of-the-wild": {"cefr": "B2", "cat": "Fantasy & Adventure", "max_ch": 7, "max_w": 13500, "edition": "Original"},
    "pg-910-white-fang": {"cefr": "B2", "cat": "Fantasy & Adventure", "max_ch": 8, "max_w": 10000, "edition": "Abridged"},
    "pg-521-robinson-crusoe": {"cefr": "B2", "cat": "Fantasy & Adventure", "max_ch": 8, "max_w": 11000, "edition": "Abridged"},
    "pg-829-gulliver-s-travels": {"cefr": "B2", "cat": "Fantasy & Adventure", "max_ch": 8, "max_w": 10000, "edition": "Abridged"},
    "pg-244-a-study-in-scarlet": {"cefr": "B2", "cat": "Detective & Mystery", "max_ch": 8, "max_w": 10500, "edition": "Abridged"},
    "pg-2097-the-sign-of-the-four": {"cefr": "B2", "cat": "Detective & Mystery", "max_ch": 8, "max_w": 10500, "edition": "Abridged"},
    "pg-18857-a-journey-to-the-centre-of-the-earth": {"cefr": "B2", "cat": "Sci-Fi & Gothic", "max_ch": 9, "max_w": 10000, "edition": "Abridged"},
    "pg-12-through-the-looking-glass": {"cefr": "B2", "cat": "Fantasy & Adventure", "max_ch": 7, "max_w": 9000, "edition": "Abridged"},
    "pg-902-the-happy-prince-and-other-tales": {"cefr": "B2", "cat": "Fables & Fairy Tales", "max_ch": 6, "max_w": 9000, "edition": "Original"},
    "pg-27761-the-gift-of-the-magi-o-henry-stories": {"cefr": "B2", "cat": "Classic Novels", "max_ch": 6, "max_w": 7500, "edition": "Abridged"},
    "pg-1952-the-yellow-wallpaper": {"cefr": "B2", "cat": "Classic Novels", "max_ch": 4, "max_w": 6000, "edition": "Original"},
    "pg-514-little-women": {"cefr": "B2", "cat": "Classic Novels", "max_ch": 8, "max_w": 10500, "edition": "Abridged"},
    "pg-76-adventures-of-huckleberry-finn": {"cefr": "B2", "cat": "Classic Novels", "max_ch": 8, "max_w": 10500, "edition": "Abridged"},
    "pg-74-the-adventures-of-tom-sawyer": {"cefr": "B2", "cat": "Fantasy & Adventure", "max_ch": 8, "max_w": 10500, "edition": "Abridged"},
    "pg-166-tales-of-space-and-time": {"cefr": "B2", "cat": "Classic Novels", "max_ch": 8, "max_w": 9500, "edition": "Abridged", "title_override": "Summer (Classic Edition)", "title_vi_override": "Mùa Hè (Edith Wharton)"},
}
# All remaining C1/C2 classics get 10-14 substantial chapters totaling 12,000 - 22,000+ words!


# ---------------------------------------------------------------------------
# 4. Curated Preschool (50-200w), A1 Graded Readers (200-600w), A2 Short Stories (500-1500w)
# ---------------------------------------------------------------------------

CURATED_STORIES: list[dict[str, Any]] = [
    # ---- PRESCHOOL (8 stories, 75-175 words each, multi-chapter with semantic SVGs) ----
    {
        "slug": "preschool-01-sunny-duckling",
        "title": "Pip the Sunny Duckling",
        "title_vi": "Vịt Con Pip Trên Hồ Nắng",
        "cefr": "A1",
        "category": "Preschool",
        "cover_emoji": "🐥",
        "summary_vi": "Truyện mầm non ngắn giúp bé học từ vựng thiên nhiên, màu sắc và động vật quanh hồ nước.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "By the Blue Pond",
                "en": "Pip is a small yellow duck. He wakes up by the blue pond. The warm sun shines in the sky. Pip sees one green frog on a big leaf.",
                "vi": "Pip là một chú vịt nhỏ màu vàng. Cậu thức dậy bên hồ nước xanh biếc. Mặt trời ấm áp tỏa sáng trên bầu trời. Pip nhìn thấy một chú ếch xanh trên chiếc lá lớn.",
                "quiz": {"question_vi": "Chú vịt Pip có màu gì?", "options": ["Màu vàng", "Màu tím", "Màu đen"], "answer_idx": 0, "explanation_vi": "Câu đầu tiên viết: 'Pip is a small yellow duck.'"},
            },
            {
                "chapter": 2,
                "title": "Splash and Smile",
                "en": "Pip jumps into the cool water. Splash, splash! He swims with Mama Duck and three little fish. They play together until lunchtime.",
                "vi": "Pip nhảy tùm xuống làn nước mát. Tủm, tủm! Cậu bơi cùng Mẹ Vịt và ba chú cá nhỏ. Cả nhà cùng chơi đùa cho tới giờ ăn trưa.",
                "quiz": {"question_vi": "Pip bơi cùng ai dưới nước?", "options": ["Mẹ Vịt và ba chú cá nhỏ", "Một chú sư tử", "Một chiếc tàu hỏa"], "answer_idx": 0, "explanation_vi": "'He swims with Mama Duck and three little fish.'"},
            },
            {
                "chapter": 3,
                "title": "Nap in Soft Grass",
                "en": "After swimming, Pip shakes his tiny yellow feathers dry. He sits beside Mama Duck in the soft green grass and eats sweet berries. Soon his eyes close gently under the sunny sky. What a happy pond day!",
                "vi": "Sau khi bơi xong, Pip rũ khô bộ lông vàng nhỏ xíu. Cậu ngồi cạnh Mẹ Vịt trên bãi cỏ xanh êm và ăn những quả mọng ngọt lành. Chẳng mấy chốc đôi mắt cậu khép lại dịu dàng dưới bầu trời nắng ấm. Một ngày bên hồ thật vui!",
                "quiz": {"question_vi": "Pip ăn gì sau khi bơi xong?", "options": ["Những quả mọng ngọt", "Bánh mì nướng", "Cà rốt đỏ"], "answer_idx": 0, "explanation_vi": "'He sits beside Mama Duck... and eats sweet berries.'"},
            },
        ],
    },
    {
        "slug": "preschool-02-rainbow-kite",
        "title": "Milo's Rainbow Kite",
        "title_vi": "Cánh Diều Cầu Vồng Của Milo",
        "cefr": "A1",
        "category": "Preschool",
        "cover_emoji": "🌈",
        "summary_vi": "Bé Milo tập đếm bảy sắc cầu vồng và thả diều trên bãi cỏ xanh cùng bạn thỏ trắng.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "Seven Bright Colors",
                "en": "Milo holds a big rainbow kite. It has red, yellow, green, and blue stripes. White Bunny claps her hands. Let us fly it on the hill!",
                "vi": "Milo cầm một chiếc diều cầu vồng lớn. Diều có các sọc đỏ, vàng, xanh lá và xanh dương. Thỏ Trắng vỗ tay reo mừng. Chúng mình cùng thả diều trên đồi nhé!",
                "quiz": {"question_vi": "Bạn nào đi thả diều cùng Milo?", "options": ["Thỏ Trắng", "Gấu Nâu", "Cá Voi Xanh"], "answer_idx": 0, "explanation_vi": "'White Bunny claps her hands.'"},
            },
            {
                "chapter": 2,
                "title": "Up in the Clouds",
                "en": "A soft wind blows across the grass. Up, up goes the kite! It dances near a fluffy white cloud. Milo and Bunny wave happily.",
                "vi": "Làn gió nhẹ thổi qua bãi cỏ. Cánh diều bay cao, cao mãi! Nó nhảy múa gần đám mây trắng xốp. Milo và Thỏ vẫy tay thật vui.",
                "quiz": {"question_vi": "Cánh diều bay gần vật gì trên trời?", "options": ["Đám mây trắng xốp", "Ngọn hải đăng", "Tàu ngầm"], "answer_idx": 0, "explanation_vi": "'It dances near a fluffy white cloud.'"},
            },
            {
                "chapter": 3,
                "title": "Home Before Dinner",
                "en": "Two little blue birds fly past the bright kite tail. Milo pulls the white string gently and brings the kite down safely. He gives Bunny a big hug and carries his rainbow kite home before dinner.",
                "vi": "Hai chú chim xanh nhỏ bay ngang qua chiếc đuôi diều rực rỡ. Milo nhẹ nhàng kéo sợi dây trắng và thu diều xuống an toàn. Cậu ôm Thỏ thật chặt rồi mang cánh diều cầu vồng về nhà trước bữa tối.",
                "quiz": {"question_vi": "Bạn chim bay ngang qua đuôi diều có màu gì?", "options": ["Màu xanh dương", "Màu đen", "Màu xám"], "answer_idx": 0, "explanation_vi": "'Two little blue birds fly past the bright kite tail.'"},
            },
        ],
    },
    {
        "slug": "preschool-03-little-red-train",
        "title": "Choo-Choo Red Train",
        "title_vi": "Đoàn Tàu Đỏ Tí Hon",
        "cefr": "A1",
        "category": "Preschool",
        "cover_emoji": "🚂",
        "summary_vi": "Truyện mầm non về đoàn tàu đỏ chở trái cây tươi qua các ga nhỏ vui nhộn.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "Leaving Apple Station",
                "en": "Choo-choo! The little red train rolls down the track. It carries sweet red apples and round oranges. Every wheel sings click-clack, click-clack.",
                "vi": "Xình xịch! Đoàn tàu đỏ tí hon lăn bánh trên đường ray. Tàu chở những quả táo đỏ ngọt lịm và cam tròn mọng. Từng bánh xe hát vang lạch cạch, lạch cạch.",
                "quiz": {"question_vi": "Đoàn tàu đỏ chở theo gì?", "options": ["Táo đỏ và cam tròn", "Đồ chơi gỗ và sách", "Tuyết trắng"], "answer_idx": 0, "explanation_vi": "'It carries sweet red apples and round oranges.'"},
            },
            {
                "chapter": 2,
                "title": "Hello at Bear Town",
                "en": "The train stops at Bear Town. Baby Bear picks up a basket of apples. Thank you, Red Train! See you tomorrow morning!",
                "vi": "Đoàn tàu dừng lại ở Thị Trấn Gấu. Gấu Con đón lấy giỏ táo. Cảm ơn Tàu Đỏ nhé! Hẹn gặp lại vào sáng mai!",
                "quiz": {"question_vi": "Ai là người nhận giỏ táo ở ga cuối?", "options": ["Gấu Con", "Voi Con", "Sư Tử"], "answer_idx": 0, "explanation_vi": "'Baby Bear picks up a basket of apples.'"},
            },
            {
                "chapter": 3,
                "title": "Sleepy Train Shed",
                "en": "When evening comes, the little red train puffs softly back to its cozy brick shed. The kind driver wipes every shiny brass bell clean. Now the red train rests quietly until sunrise.",
                "vi": "Khi buổi tối đến, đoàn tàu đỏ tí hon xình xịch quay về nhà kho gạch ấm áp. Bác lái tàu hiền hậu lau sạch từng chiếc chuông đồng sáng bóng. Giờ đây tàu đỏ nghỉ ngơi êm đềm chờ bình minh.",
                "quiz": {"question_vi": "Buổi tối đoàn tàu đỏ quay về đâu?", "options": ["Nhà kho gạch ấm áp", "Bãi biển đầy cát", "Đỉnh núi tuyết"], "answer_idx": 0, "explanation_vi": "'...puffs softly back to its cozy brick shed.'"},
            },
        ],
    },
    {
        "slug": "preschool-04-sleepy-moon-bear",
        "title": "Goodnight, Moon Bear",
        "title_vi": "Chúc Ngủ Ngon, Gấu Mặt Trăng",
        "cefr": "A1",
        "category": "Preschool",
        "cover_emoji": "🌙",
        "summary_vi": "Câu chuyện ru ngủ dịu dàng giúp bé làm quen với từ vựng buổi tối và ngôi sao.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "Stars in the Window",
                "en": "Night falls softly over the forest. Big Moon smiles outside the window. Little Bear brushes his teeth and puts on soft blue pajamas.",
                "vi": "Màn đêm buông xuống thật êm trên khu rừng. Mặt Trăng lớn mỉm cười ngoài khung cửa sổ. Gấu Nhỏ đánh răng rồi mặc bộ đồ ngủ xanh dịu êm.",
                "quiz": {"question_vi": "Gấu Nhỏ làm gì trước khi mặc đồ ngủ?", "options": ["Đánh răng", "Chạy bộ ngoài vườn", "Tưới cây"], "answer_idx": 0, "explanation_vi": "'Little Bear brushes his teeth...'"},
            },
            {
                "chapter": 2,
                "title": "Counting Five Stars",
                "en": "One, two, three, four, five bright stars twinkle above. Mama Bear reads a short poem. Goodnight moon, goodnight stars, sweet dreams!",
                "vi": "Một, hai, ba, bốn, năm ngôi sao sáng lấp lánh trên cao. Gấu Mẹ đọc một bài thơ ngắn. Chúc mặt trăng ngủ ngon, chúc các vì sao ngủ ngon, mơ đẹp nhé!",
                "quiz": {"question_vi": "Gấu Nhỏ đếm được bao nhiêu ngôi sao sáng?", "options": ["Năm ngôi sao", "Mười ngôi sao", "Hai ngôi sao"], "answer_idx": 0, "explanation_vi": "'One, two, three, four, five bright stars twinkle above.'"},
            },
            {
                "chapter": 3,
                "title": "Soft Warm Blanket",
                "en": "Mama Bear tucks the soft yellow blanket around Little Bear's shoulders. Outside, the quiet silver moon watches over every sleeping tree in the forest. Little Bear yawns softly and drifts into happy dreams.",
                "vi": "Gấu Mẹ đắp chiếc chăn vàng mềm mại lên vai Gấu Nhỏ. Bên ngoài, vầng trăng bạc yên tĩnh trông nom từng tán cây đang say ngủ trong rừng. Gấu Nhỏ khẽ ngáp rồi chìm vào những giấc mơ ngọt ngào.",
                "quiz": {"question_vi": "Chiếc chăn của Gấu Nhỏ có màu gì?", "options": ["Màu vàng mềm mại", "Màu xanh lá", "Màu tím đậm"], "answer_idx": 0, "explanation_vi": "'Mama Bear tucks the soft yellow blanket around Little Bear's shoulders.'"},
            },
        ],
    },
    {
        "slug": "preschool-05-apple-picnic",
        "title": "Five Apples for Picnic",
        "title_vi": "Năm Quả Táo Cho Buổi Dã Ngoại",
        "cefr": "A1",
        "category": "Preschool",
        "cover_emoji": "🍎",
        "summary_vi": "Bé tập đếm từ 1 đến 5 và học thói quen chia sẻ hoa quả cùng bạn bè.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "Counting the Basket",
                "en": "Lina packs five crisp apples into a wicker basket. One for Lina, one for Leo, one for Cat, one for Dog, and one for Bird!",
                "vi": "Lina xếp năm quả táo giòn vào giỏ mây. Một quả cho Lina, một cho Leo, một cho Mèo, một cho Chó và một cho Chim nhỏ!",
                "quiz": {"question_vi": "Trong giỏ mây có tất cả bao nhiêu quả táo?", "options": ["Năm quả táo", "Ba quả táo", "Bảy quả táo"], "answer_idx": 0, "explanation_vi": "'Lina packs five crisp apples into a wicker basket.'"},
            },
            {
                "chapter": 2,
                "title": "Under the Oak Tree",
                "en": "They sit on a sunny blanket under a tall oak tree. Crunch, crunch! Apples taste so sweet when friends share together.",
                "vi": "Các bạn ngồi trên tấm thảm nắng dưới gốc cây sồi cao. Rộp, rộp! Táo ngọt lịm hơn hẳn khi bạn bè cùng chia sẻ với nhau.",
                "quiz": {"question_vi": "Các bạn ngồi dưới tán cây gì?", "options": ["Cây sồi cao", "Cây dừa biển", "Cây thông tuyết"], "answer_idx": 0, "explanation_vi": "'They sit on a sunny blanket under a tall oak tree.'"},
            },
            {
                "chapter": 3,
                "title": "Singing a Picnic Song",
                "en": "After eating, Bird sings a sweet tune from a green branch. Dog wags his happy brown tail and Cat stretches in the warm sun. Lina and Leo pack the basket neatly and wave goodbye to the park.",
                "vi": "Sau khi ăn xong, Chim nhỏ hát vang giai điệu ngọt ngào từ cành cây xanh. Chó vẫy chiếc đuôi nâu vui vẻ và Mèo vươn vai dưới nắng ấm. Lina và Leo xếp gọn giỏ mây rồi vẫy tay chào tạm biệt công viên.",
                "quiz": {"question_vi": "Bạn nào hát trên cành cây xanh sau bữa ăn?", "options": ["Chim nhỏ", "Chó nâu", "Thỏ trắng"], "answer_idx": 0, "explanation_vi": "'After eating, Bird sings a sweet tune from a green branch.'"},
            },
        ],
    },
    {
        "slug": "preschool-06-ocean-whale",
        "title": "Bloop the Blue Whale",
        "title_vi": "Cá Voi Xanh Bloop Tinh Nghịch",
        "cefr": "A1",
        "category": "Preschool",
        "cover_emoji": "🐳",
        "summary_vi": "Khám phá đại dương xanh cùng chú cá voi Bloop thân thiện và đàn sao biển.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "A Happy Splash",
                "en": "Deep in the clear blue sea lives Bloop the friendly whale. He blows a tall water fountain high into the air. Whoosh!",
                "vi": "Sâu trong làn nước biển xanh trong có chú cá voi Bloop thân thiện. Cậu phun một cột nước cao vút lên không trung. Ào!",
                "quiz": {"question_vi": "Cá voi Bloop làm gì trên mặt biển?", "options": ["Phun cột nước cao lên không trung", "Lái xe đạp", "Xây lâu đài tuyết"], "answer_idx": 0, "explanation_vi": "'He blows a tall water fountain high into the air.'"},
            },
            {
                "chapter": 2,
                "title": "Starfish Friends",
                "en": "Two orange starfish wave from a coral rock. Bloop sings a gentle ocean song. All the baby fish clap their tiny fins.",
                "vi": "Hai chú sao biển màu cam vẫy chào từ tảng san hô. Bloop hát một khúc ca đại dương êm dịu. Đàn cá con vỗ vây thích thú.",
                "quiz": {"question_vi": "Bạn sao biển có màu gì?", "options": ["Màu cam", "Màu đen", "Màu xám"], "answer_idx": 0, "explanation_vi": "'Two orange starfish wave from a coral rock.'"},
            },
            {
                "chapter": 3,
                "title": "Moonlight on the Waves",
                "en": "At sunset, golden sparkles dance across the calm blue waves. Bloop dives gently down to a soft sandy sea bed beside a smiling sea turtle. Goodnight, ocean friends, see you in the morning sun!",
                "vi": "Lúc hoàng hôn, những tia sáng vàng lấp lánh nhảy múa trên ngọn sóng xanh êm. Bloop lặn nhẹ xuống bãi cát mềm dưới đáy biển cạnh chú rùa biển đang mỉm cười. Chúc ngủ ngon các bạn đại dương, hẹn gặp lại dưới nắng mai!",
                "quiz": {"question_vi": "Dưới đáy biển cát mềm, Bloop gặp ai?", "options": ["Chú rùa biển đang mỉm cười", "Một chú sư tử", "Một chú voi xám"], "answer_idx": 0, "explanation_vi": "'...beside a smiling sea turtle.'"},
            },
        ],
    },
    {
        "slug": "preschool-07-butterfly-garden",
        "title": "Bella the Blue Butterfly",
        "title_vi": "Cô Bướm Xanh Bella",
        "cefr": "A1",
        "category": "Preschool",
        "cover_emoji": "🦋",
        "summary_vi": "Bé theo chân bướm xanh Bella đi thăm các bông hoa rực rỡ trong khu vườn buổi sáng.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "Morning Dew",
                "en": "Bella opens her bright blue wings in the morning sun. She flies softly from a pink rose to a yellow sunflower. Hello, flower friends!",
                "vi": "Bella mở đôi cánh xanh rực rỡ dưới nắng mai. Cô bay nhẹ nhàng từ bông hồng phấn sang hoa hướng dương vàng. Chào các bạn hoa nhé!",
                "quiz": {"question_vi": "Đôi cánh của Bella màu gì?", "options": ["Màu xanh dương rực rỡ", "Màu nâu đất", "Màu bạc"], "answer_idx": 0, "explanation_vi": "'Bella opens her bright blue wings in the morning sun.'"},
            },
            {
                "chapter": 2,
                "title": "Honeybee Dance",
                "en": "A busy little bee buzzes beside Bella. Buzz, buzz! Together they drink sweet nectar and dance in the warm garden breeze.",
                "vi": "Một chú ong chăm chỉ vo ve bên cạnh Bella. Vo ve, vo ve! Cả hai cùng uống mật ngọt và nhảy múa trong làn gió vườn ấm áp.",
                "quiz": {"question_vi": "Ai nhảy múa cùng Bella trong vườn?", "options": ["Chú ong chăm chỉ", "Chú mèo mướp", "Chú cá vàng"], "answer_idx": 0, "explanation_vi": "'A busy little bee buzzes beside Bella.'"},
            },
            {
                "chapter": 3,
                "title": "Resting on a Daisy",
                "en": "When the afternoon sun grows gentle, Bella folds her pretty blue wings softly. She rests on a white daisy petal and watches fluffy clouds float by. Tomorrow brings even more bright flowers to visit.",
                "vi": "Khi nắng chiều dịu lại, Bella khép nhẹ đôi cánh xanh xinh xắn. Cô nghỉ ngơi trên cánh hoa cúc trắng và ngắm những đám mây xốp trôi qua. Ngày mai sẽ có thêm thật nhiều bông hoa rực rỡ để ghé thăm.",
                "quiz": {"question_vi": "Cuối buổi chiều Bella nghỉ ngơi trên bông hoa gì?", "options": ["Hoa cúc trắng", "Hoa sen hồng", "Hoa xương rồng"], "answer_idx": 0, "explanation_vi": "'She rests on a white daisy petal...'"},
            },
        ],
    },
    {
        "slug": "preschool-08-elephant-umbrella",
        "title": "Eli Elephant's Big Umbrella",
        "title_vi": "Chiếc Ô Lớn Của Voi Con Eli",
        "cefr": "A1",
        "category": "Preschool",
        "cover_emoji": "🐘",
        "summary_vi": "Câu chuyện ấm áp về chú voi Eli dùng chiếc ô màu đỏ che mưa cho các bạn nhỏ trong rừng.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "Raindrops on Leaves",
                "en": "Pitter-patter! Warm rain starts to fall on the forest path. Eli the little gray elephant opens his big red umbrella.",
                "vi": "Tí tách! Cơn mưa ấm bắt đầu rơi trên lối nhỏ trong rừng. Voi xám nhỏ Eli mở chiếc ô lớn màu đỏ của mình ra.",
                "quiz": {"question_vi": "Chiếc ô của voi Eli có màu gì?", "options": ["Màu đỏ", "Màu xanh lá", "Màu trắng"], "answer_idx": 0, "explanation_vi": "'Eli the little gray elephant opens his big red umbrella.'"},
            },
            {
                "chapter": 2,
                "title": "Room for Everyone",
                "en": "A wet squirrel and two tiny birds hop under Eli's umbrella. There is plenty of dry space for all friends! Sharing keeps everyone smiling.",
                "vi": "Một bạn sóc ướt sũng và hai chú chim nhỏ nhảy vào dưới chiếc ô của Eli. Chỗ khô ráo rộng rãi cho tất cả bạn bè! Chia sẻ khiến ai cũng mỉm cười.",
                "quiz": {"question_vi": "Những bạn nào cùng trú mưa dưới ô với Eli?", "options": ["Bạn sóc và hai chú chim nhỏ", "Bạn hổ và cá sấu", "Bạn ngựa vằn"], "answer_idx": 0, "explanation_vi": "'A wet squirrel and two tiny birds hop under Eli's umbrella.'"},
            },
            {
                "chapter": 3,
                "title": "Puddles and Giggles",
                "en": "Soon the rain stops and bright golden sunbeams peek through the green leaves. Eli folds his red umbrella and splashes gently in a tiny clear puddle. Squirrel and the birds wave thank-you and sing happily!",
                "vi": "Chẳng mấy chốc mưa tạnh và những tia nắng vàng rực ló qua tán lá xanh. Eli gập chiếc ô đỏ lại rồi khẽ giẫm nhẹ vào vũng nước trong veo. Bạn sóc và các chú chim vẫy tay cảm ơn và hát vang vui vẻ!",
                "quiz": {"question_vi": "Sau khi mưa tạnh, Eli làm gì với chiếc ô đỏ?", "options": ["Gập chiếc ô đỏ lại và đùa vui bên vũng nước", "Ném chiếc ô lên ngọn cây", "Tặng ô cho cá vàng"], "answer_idx": 0, "explanation_vi": "'Eli folds his red umbrella and splashes gently in a tiny clear puddle.'"},
            },
        ],
    },

    # ---- A2 SHORT STORIES (6 stories, 580-1,050 words each, multi-chapter with semantic SVGs) ----
    {
        "slug": "a2-story-01-lantern-boats",
        "title": "Lantern Boats on Perfume River",
        "title_vi": "Đèn Hoa Đăng Trên Sông Hương",
        "cefr": "A2",
        "category": "A2 Short Stories",
        "cover_emoji": "🏮",
        "summary_vi": "Truyện ngắn trình độ A2 về Minh và em gái thả hoa đăng bên bờ sông Hương vào đêm rằm mùa thu.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "Folding Paper Petals",
                "en": "On the fourteenth evening of the lunar month, the air along Perfume River felt cool and gentle. Minh sat on the wooden porch with his younger sister An, folding bright paper lotus lanterns. Each lantern held a small yellow candle inside a cup of folded petals. Grandpa showed them how to crease the edges neatly so the paper boat would float steadily on calm water without tipping over. By six o'clock, six glowing pink and gold lanterns sat lined up in a bamboo basket beside the front door. Street lamps began to shimmer across the river surface while bicycles rang cheerful bells along the avenue. An carefully carried her favorite peach-colored lantern as the family walked down the stone steps toward the quiet boat dock.",
                "vi": "Vào buổi tối ngày mười bốn âm lịch, không khí dọc bờ sông Hương thật mát mẻ và dịu êm. Minh ngồi trên hiên gỗ cùng em gái An gấp những chiếc đèn hoa đăng giấy rực rỡ. Mỗi chiếc đèn có một ngọn nến vàng nhỏ đặt trong đài hoa xếp cánh. Ông nội chỉ hai anh em cách miết gọn các nếp gấp để thuyền giấy nổi vững vàng trên mặt nước êm mà không bị nghiêng đổ. Đến sáu giờ tối, sáu chiếc đèn hồng và vàng đã xếp ngay ngắn trong giỏ tre cạnh cửa trước. Đèn đường bắt đầu lấp lánh trên mặt sông trong khi tiếng chuông xe đạp leng keng vui tai dọc đại lộ. An cẩn thận ôm chiếc đèn màu hồng đào yêu thích khi cả nhà bước xuống bậc đá ra bến thuyền yên tĩnh.",
                "quiz": {"question_vi": "Ông nội dạy Minh và An làm gì để đèn hoa đăng nổi vững trên nước?", "options": ["Miết gọn các nếp gấp giấy", "Buộc thêm viên đá nặng ở đáy", "Dùng keo nhựa dán kín cả mặt trên"], "answer_idx": 0, "explanation_vi": "'Grandpa showed them how to crease the edges neatly so the paper boat would float steadily...'"},
            },
            {
                "chapter": 2,
                "title": "Drifting Wishes at Dusk",
                "en": "At the edge of the river, families gathered softly to light small candles from one another's flames. An whispered a wish for her grandmother's health before setting her peach lantern onto the dark, glassy current. At first, the little boat bobbed gently near the mossy steps, as if saying goodbye. Then a soft evening breeze guided it out toward the middle of the river, where dozens of warm orange lights already drifted like fallen stars. Minh launched his golden lantern right beside hers, watching the twin reflections stretch across the water. From a wooden sampan nearby, a soft folk melody drifted across the quiet dusk, making everyone pause and listen with peaceful smiles.",
                "vi": "Bên mép sông, các gia đình khẽ tụ họp truyền lửa thắp sáng những ngọn nến nhỏ cho nhau. An thì thầm lời chúc sức khỏe cho bà trước khi thả chiếc đèn hồng đào xuống dòng nước sẫm lặng như gương. Ban đầu, chiếc thuyền nhỏ bập bềnh nhẹ gần bậc đá rêu phong như muốn chào tạm biệt. Rồi làn gió tối dịu dàng dẫn nó trôi ra giữa dòng sông, nơi hàng chục đốm sáng cam ấm áp đang trôi như những vì sao sa. Minh thả chiếc đèn vàng ngay cạnh đèn của em, ngắm bóng đôi ánh sáng trải dài trên mặt nước. Từ chiếc thuyền gỗ gần đó, một giai điệu dân ca êm ái ngân vang trong hoàng hôn tĩnh lặng, khiến mọi người đều dừng lại lắng nghe với nụ cười bình yên.",
                "quiz": {"question_vi": "An đã ước điều gì trước khi thả chiếc đèn hoa đăng?", "options": ["Ước cho bà luôn mạnh khỏe", "Ước có một chiếc xe đạp đua mới", "Ước trời đổ cơn mưa thật to"], "answer_idx": 0, "explanation_vi": "'An whispered a wish for her grandmother's health...'"},
            },
            {
                "chapter": 3,
                "title": "Warm Tea After the Festival",
                "en": "On the walk back home, the family stopped at a small corner stall for warm ginger tea and sesame sweets. Minh noticed a tourist couple looking confused at a paper street map under the yellow streetlight. Stepping forward politely, Minh explained in clear English how to cross Truong Tien Bridge to reach the night market. The visitors thanked him warmly and praised his friendly smile. As they walked under the old flame trees toward home, An asked Minh to teach her three new English words about rivers and stars. Minh realized that learning English was like lighting another small lantern—it helped him share the warmth of his hometown with travelers from far away.",
                "vi": "Trên đường đi bộ về nhà, cả gia đình ghé quán góc phố uống trà gừng nóng và ăn kẹo mè xửng. Minh nhận thấy một cặp du khách đang bối rối nhìn tấm bản đồ giấy dưới ánh đèn đường vàng. Mạnh dạn bước tới lịch sự, Minh giải thích bằng tiếng Anh rõ ràng cách đi qua cầu Trường Tiền để tới chợ đêm. Hai vị khách cảm ơn rối rít và khen nụ cười thân thiện của cậu. Khi bước dưới hàng phượng vĩ cổ thụ về nhà, An xin anh dạy thêm ba từ tiếng Anh mới về dòng sông và những vì sao. Minh nhận ra học tiếng Anh cũng giống như thắp lên một chiếc đèn lồng nhỏ nữa — giúp cậu sẻ chia hơi ấm quê hương với những người bạn phương xa.",
                "quiz": {"question_vi": "Minh đã giúp hai vị du khách việc gì trên đường về?", "options": ["Chỉ đường qua cầu Trường Tiền tới chợ đêm bằng tiếng Anh", "Bán cho họ một chiếc giỏ tre", "Sửa giúp chiếc xe máy bị hỏng"], "answer_idx": 0, "explanation_vi": "'Minh explained in clear English how to cross Truong Tien Bridge to reach the night market.'"},
            },
            {
                "chapter": 4,
                "title": "Postcards Under the Reading Lamp",
                "en": "Later that night, before going to sleep, Minh opened his wooden study desk and took out a blue fountain pen. Inside his travel notebook, he sketched the curved river dock, the glowing lotus lanterns, and the two smiling visitors holding their paper map. Beside the drawing, he wrote a short paragraph in English describing how quiet autumn air carries both music and lantern light across the water. An leaned over his shoulder and traced the words 'lantern', 'reflection', and 'hospitality' slowly aloud. Both children agreed that next year they would fold twelve extra paper boats so cousins visiting from Saigon could join the peaceful river tradition together. Outside, the silver moon reflected softly on the garden pond as the whole street drifted into quiet rest.",
                "vi": "Đêm muộn hôm ấy, trước khi đi ngủ, Minh mở bàn học gỗ và lấy cây bút máy màu xanh. Trong cuốn sổ tay du lịch, cậu phác họa bến thuyền cong, những chiếc đèn hoa đăng rực rỡ và hai vị khách mỉm cười cầm bản đồ giấy. Bên cạnh bức vẽ, cậu viết một đoạn văn ngắn bằng tiếng Anh miêu tả làn gió thu êm ả mang theo cả tiếng nhạc lẫn ánh đèn trên mặt nước. An nghiêng vai đọc khẽ từng từ 'lantern', 'reflection' và 'hospitality'. Hai anh em thống nhất năm sau sẽ gấp thêm mười hai chiếc thuyền giấy để các anh chị em họ từ Sài Gòn ra chơi cùng tham gia truyền thống yên bình bên sông. Ngoài kia, vầng trăng bạc soi bóng dịu dàng xuống ao vườn khi cả con phố chìm vào giấc ngủ bình yên.",
                "quiz": {"question_vi": "Minh và An dự định làm gì vào lễ hội năm sau?", "options": ["Gấp thêm mười hai chiếc đèn giấy cho các anh chị em họ", "Mua một chiếc tàu cao tốc lớn", "Chuyển hẳn sang thành phố khác"], "answer_idx": 0, "explanation_vi": "'...next year they would fold twelve extra paper boats so cousins visiting from Saigon could join...'"},
            },
            {
                "chapter": 5,
                "title": "Morning Sunlight on the Pier",
                "en": "At seven o'clock the next morning, Minh cycled past the river pier on his way to school. The water looked crystal blue under the early sun, and river sweepers in conical hats had already collected stray wax cups cleanly into woven baskets. Looking across the quiet current toward Truong Tien Bridge, Minh felt proud of a town that kept its beauty both during celebrations and in ordinary daylight. At English club that afternoon, he read his lantern story aloud to twenty classmates, inspiring three friends to write their own neighborhood stories next week.",
                "vi": "Bảy giờ sáng hôm sau, Minh đạp xe ngang qua bến sông trên đường tới trường. Mặt nước xanh trong vắt dưới nắng sớm, và các cô chú vệ sinh đội nón lá đã thu dọn sạch sẽ những vỏ nến lạc vào sọt đan. Nhìn sang dòng nước êm ả hướng về cầu Trường Tiền, Minh thấy tự hào về thành phố giữ gìn nét đẹp cả trong đêm hội lẫn ngày thường. Chiều hôm đó tại câu lạc bộ tiếng Anh, cậu đọc to câu chuyện hoa đăng cho hai mươi bạn cùng lớp, truyền cảm hứng để ba người bạn nữa bắt tay viết chuyện quê hương vào tuần tới.",
                "quiz": {"question_vi": "Câu chuyện của Minh tại câu lạc bộ tiếng Anh đã truyền cảm hứng gì?", "options": ["Ba người bạn quyết định viết câu chuyện về khu phố của mình", "Cả lớp nghỉ học để đi câu cá", "Mọi người ngừng viết nhật ký giấy"], "answer_idx": 0, "explanation_vi": "'...inspiring three friends to write their own neighborhood stories next week.'"},
            },
        ],
    },
    {
        "slug": "a2-story-02-old-bicycle-shop",
        "title": "The Old Bicycle Shop on Elm Lane",
        "title_vi": "Tiệm Xe Đạp Cũ Trên Phố Elm",
        "cefr": "A2",
        "category": "A2 Short Stories",
        "cover_emoji": "🚲",
        "summary_vi": "Hai anh em Tom và Mai cùng bác thợ sửa xe khôi phục chiếc xe đạp cổ màu xanh ngọc bị bỏ quên trong kho.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "Dust Behind the Workbench",
                "en": "Every Saturday morning, Uncle Binh opened the wooden shutters of his tiny bicycle repair shop on Elm Lane. Inside, silver bells, brass pumps, and coiled inner tubes hung neatly along the brick walls. While sweeping behind the old oak workbench, Mai spotted a dusty turquoise bicycle frame leaning against a wooden crate. Its leather seat was cracked and its chain looked stiff with rust, yet the curved handlebars still shone faintly under the morning skylight. Uncle Binh smiled and told Mai that the bike had belonged to a retired postman twenty years ago. With patience and careful cleaning, he said, that forgotten frame could ride smoothly through the neighborhood again.",
                "vi": "Mỗi sáng thứ Bảy, chú Bình lại mở cánh cửa chớp gỗ của tiệm sửa xe đạp nhỏ trên phố Elm. Bên trong, chuông bạc, bơm đồng và những cuộn săm xe được treo ngăn nắp dọc bức tường gạch. Khi quét dọn phía sau bàn thợ gỗ sồi cũ, Mai phát hiện một khung xe đạp màu xanh ngọc phủ bụi dựa vào thùng gỗ. Yên da đã nứt và dây xích cứng vì gỉ sét, nhưng tay lái cong vẫn ánh lên nhẹ nhàng dưới ô cửa sổ trời buổi sáng. Chú Bình mỉm cười kể với Mai rằng chiếc xe từng thuộc về một bác đưa thư về hưu từ hai mươi năm trước. Chú nói nếu kiên nhẫn lau chùi cẩn thận, chiếc khung bị lãng quên ấy có thể lăn bánh êm ru khắp khu phố một lần nữa.",
                "quiz": {"question_vi": "Chiếc xe đạp cổ màu xanh ngọc từng thuộc về ai?", "options": ["Một bác đưa thư đã nghỉ hưu", "Một vận động viên bơi lội", "Một họa sĩ đường phố"], "answer_idx": 0, "explanation_vi": "'...the bike had belonged to a retired postman twenty years ago.'"},
            },
            {
                "chapter": 2,
                "title": "Polishing Spokes and Tuning Brakes",
                "en": "For three weekends, Mai and her brother Tom helped Uncle Binh bring the turquoise bicycle back to life. First, they washed away layers of dry dust with warm soapy water and brushed every steel spoke until it sparkled. Next, Uncle Binh taught Tom how to oil the chain links and replace the worn rubber brake pads so the wheels stopped safely on wet pavement. Mai stitched a simple canvas basket to the front handlebars and polished the round silver bell with a soft cloth. When they finally pumped air into the fresh tires, the bicycle stood tall and proud beside the shop door, looking ready for a hundred sunny journeys.",
                "vi": "Suốt ba dịp cuối tuần, Mai và anh trai Tom giúp chú Bình hồi sinh chiếc xe đạp xanh ngọc. Trước tiên, hai anh em rửa sạch lớp bụi khô bằng nước xà phòng ấm và chà từng nan hoa thép cho tới khi sáng bóng. Tiếp theo, chú Bình dạy Tom cách tra dầu mắt xích và thay má phanh cao su mới để bánh xe dừng an toàn trên mặt đường ướt. Mai khâu thêm chiếc giỏ vải bạt đơn giản gắn lên ghi-đông trước và đánh bóng chiếc chuông bạc tròn bằng khăn mềm. Khi bơm căng đôi lốp mới, chiếc xe đạp đứng hiên ngang đầy kiêu hãnh bên cửa tiệm, sẵn sàng cho hàng trăm chuyến đi đầy nắng.",
                "quiz": {"question_vi": "Tom đã học được kỹ năng sửa xe nào từ chú Bình?", "options": ["Tra dầu mắt xích và thay má phanh an toàn", "Sơn lại toàn bộ mặt đường phố", "Đúc khung xe bằng nhôm nóng chảy"], "answer_idx": 0, "explanation_vi": "'Uncle Binh taught Tom how to oil the chain links and replace the worn rubber brake pads...'"},
            },
            {
                "chapter": 3,
                "title": "A Surprise Ride Down the Lane",
                "en": "On Sunday afternoon, Uncle Binh invited Mr. Loc, the retired postman, to visit the shop for tea. When the elderly man stepped inside and saw his old turquoise bicycle gleaming under the lamp, his eyes filled with joyful surprise. He tapped the silver bell once—ring-ring!—and laughed as if twenty years had vanished in a second. Together they walked the bike out onto Elm Lane, where Mr. Loc rode slowly past the bakery and flower stalls while neighbors waved from their porches. Mai and Tom learned that repairing old things with care preserves precious memories better than throwing them away.",
                "vi": "Chiều Chủ nhật, chú Bình mời bác Lộc, người đưa thư về hưu năm xưa, ghé tiệm uống trà. Khi ông bước vào và nhìn thấy chiếc xe đạp xanh ngọc cũ sáng bóng dưới ánh đèn, đôi mắt ông tràn ngập niềm vui bất ngờ. Ông gõ nhẹ vào chiếc chuông bạc một tiếng — leng keng! — và bật cười như thể hai mươi năm vừa tan biến trong tích tắc. Mọi người cùng dắt xe ra phố Elm, nơi bác Lộc thong thả đạp qua tiệm bánh và sạp hoa trong tiếng vẫy chào của hàng xóm bên hiên. Mai và Tom hiểu rằng việc chăm chút sửa chữa đồ cũ giúp lưu giữ những ký ức quý giá tốt hơn nhiều so với việc vứt bỏ chúng.",
                "quiz": {"question_vi": "Phản ứng của bác Lộc khi thấy lại chiếc xe đạp cũ là gì?", "options": ["Vui sướng bất ngờ và bấm chuông thử đạp qua phố", "Từ chối nhận lại xe vì sợ nặng", "Đem bán ngay cho cửa hàng sắt vụn"], "answer_idx": 0, "explanation_vi": "'...his eyes filled with joyful surprise. He tapped the silver bell once... and rode slowly past the bakery...'"},
            },
            {
                "chapter": 4,
                "title": "The Saturday Fix-It Corner",
                "en": "Following that cheerful Sunday ride, neighbors began stopping by Uncle Binh's shop not only with broken bicycles, but also with squeaky scooters and wobbly garden wheelbarrows. Seeing how helpful Tom and Mai had become, Uncle Binh set aside a bright wooden corner shelf labeled 'Community Fix-It Tools' with spare reflectors, tire patches, and small wrenches. Every second Saturday, teenagers from Elm Lane gathered to learn basic bike safety, check tire pressure, and oil rusty chains before riding to school. Mai painted a neat blue sign in English and Vietnamese reading 'Repair, Reuse, Ride Safely!' above the workshop window.",
                "vi": "Sau chuyến đạp xe vui vẻ chiều Chủ nhật đó, hàng xóm bắt đầu ghé tiệm chú Bình không chỉ với xe đạp hỏng mà cả xe trượt phát tiếng kêu hay xe cút kít làm vườn bị lung lay. Thấy Tom và Mai ngày càng khéo tay, chú Bình dành riêng một góc kệ gỗ sáng sủa dán nhãn 'Dụng cụ sửa chữa cộng đồng' với đèn phản quang dự phòng, miếng vá săm và cờ lê nhỏ. Cứ hai tuần một lần vào thứ Bảy, các bạn thiếu niên trên phố Elm lại tụ họp học an toàn xe đạp, kiểm tra áp suất lốp và tra dầu xích trước khi đi học. Mai vẽ một tấm biển xanh gọn gàng song ngữ Anh-Việt ghi 'Sửa chữa, Tái sử dụng, Lái xe An toàn!' phía trên cửa sổ xưởng.",
                "quiz": {"question_vi": "Mai đã vẽ khẩu hiệu gì trên tấm biển phía trên cửa sổ xưởng?", "options": ["Repair, Reuse, Ride Safely!", "Buy New Bikes Only!", "No Bicycles Allowed!"], "answer_idx": 0, "explanation_vi": "'Mai painted a neat blue sign... reading Repair, Reuse, Ride Safely!'"},
            },
            {
                "chapter": 5,
                "title": "Morning Errands by Canvas Basket",
                "en": "Every Tuesday and Thursday morning thereafter, neighbors could spot Mr. Loc pedaling gently along Elm Lane on the turquoise bicycle, carrying fresh vegetables and library books inside Mai's stitched canvas basket. Whenever he passed the repair shop, he rang the silver bell twice as a friendly salute to Uncle Binh, Tom, and Mai. What had once sat forgotten behind dusty crates now brought fresh energy, exercise, and neighborly warmth to the entire street. Even on rainy afternoons, Mai stopped by the workbench to practice English tool names and record helpful maintenance tips in a neat blue binder for young riders across Elm Lane.",
                "vi": "Mỗi sáng thứ Ba và thứ Năm sau đó, hàng xóm đều thấy bác Lộc thong thả đạp chiếc xe xanh ngọc dọc phố Elm, chở rau tươi và sách thư viện trong chiếc giỏ vải bạt do Mai khâu. Mỗi khi đi ngang qua tiệm sửa xe, bác lại bấm chuông bạc hai tiếng như lời chào thân ái gửi tới chú Bình, Tom và Mai. Thứ từng bị bỏ quên sau những thùng gỗ bụi bặm nay mang lại sức sống, niềm rèn luyện và tình làng nghĩa xóm ấm áp cho cả con phố. Ngay cả những buổi chiều mưa, Mai vẫn ghé bàn thợ luyện tên dụng cụ bằng tiếng Anh và ghi lại các mẹo bảo dưỡng hữu ích vào tập hồ sơ xanh gọn gàng cho các bạn nhỏ trên phố Elm.",
                "quiz": {"question_vi": "Bác Lộc thường bấm chuông bạc mấy tiếng khi đạp xe ngang tiệm?", "options": ["Hai tiếng", "Mười tiếng", "Không bấm tiếng nào"], "answer_idx": 0, "explanation_vi": "'...he rang the silver bell twice as a friendly salute...'"},
            },
        ],
    },
    {
        "slug": "a2-story-03-kyoto-postcard",
        "title": "A Winter Postcard from Kyoto",
        "title_vi": "Tấm Bưu Thiếp Mùa Đông Từ Kyoto",
        "cefr": "A2",
        "category": "A2 Short Stories",
        "cover_emoji": "⛩️",
        "summary_vi": "Linh nhận được tấm bưu thiếp mùa đông từ người bạn Nhật Bản và tìm hiểu nét đẹp văn hóa trao đổi thư tay.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "Snow on Wooden Bridges",
                "en": "One chilly Monday in December, Linh checked the blue mailbox beside her apartment gate and found a thick cream envelope stamped with cherry blossoms. Inside was a winter postcard from Kenji, a pen pal she had met through an international school club in autumn. The photograph showed a quiet wooden bridge dusted with fresh white snow beside a red shrine gate. On the back, Kenji wrote in neat blue ink about drinking hot roasted green tea after walking home from school. Even though the winter wind felt brisk outside, reading his warm description of snowy rooftops made Linh feel as if she were standing right beside him in Kyoto.",
                "vi": "Một ngày thứ Hai se lạnh tháng Mười Hai, Linh kiểm tra hòm thư xanh cạnh cổng khu chung cư và thấy một phong bì kem dày có tem hoa anh đào. Bên trong là tấm bưu thiếp mùa đông từ Kenji, người bạn qua thư mà cô quen qua câu lạc bộ trường học quốc tế hồi mùa thu. Bức ảnh chụp cây cầu gỗ yên tĩnh phủ tuyết trắng mịn bên cổng đền đỏ. Mặt sau, Kenji viết bằng nét mực xanh ngay ngắn về việc uống trà xanh rang nóng sau giờ tan học về nhà. Dù gió mùa đông ngoài trời khá lạnh, đọc những dòng miêu tả ấm áp về mái nhà phủ tuyết khiến Linh có cảm giác như đang đứng ngay cạnh bạn ở Kyoto.",
                "quiz": {"question_vi": "Hình ảnh trên tấm bưu thiếp của Kenji chụp cảnh gì?", "options": ["Cây cầu gỗ phủ tuyết bên cổng đền đỏ", "Bãi biển mùa hè đầy dừa xanh", "Nhà ga tàu điện ngầm đông đúc"], "answer_idx": 0, "explanation_vi": "'The photograph showed a quiet wooden bridge dusted with fresh white snow beside a red shrine gate.'"},
            },
            {
                "chapter": 2,
                "title": "Choosing Stamps for Hanoi",
                "en": "Excited to reply, Linh spent Saturday morning visiting the central post office near Hoan Kiem Lake. She browsed a tray of colorful postcards showing bamboo groves, conical hats, and morning mist over calm lotus ponds. Finally, she chose a painting of the red Huc Bridge glowing under autumn sunlight. Sitting at a wooden desk in the quiet post hall, Linh drafted three careful paragraphs in English describing pho noodle soup, winter kumquat trees, and her favorite weekend bookshop. Selecting two bright bird stamps at the counter, she pressed them onto the corner of the card and dropped it into the international mail slot.",
                "vi": "Hào hứng hồi âm, Linh dành sáng thứ Bảy ghé bưu điện trung tâm gần hồ Hoàn Kiếm. Cô xem qua khay bưu thiếp rực rỡ in hình lũy tre, nón lá và sương sớm trên đầm sen tĩnh lặng. Cuối cùng, cô chọn bức tranh cầu Thê Húc đỏ rực dưới ánh nắng thu. Ngồi tại chiếc bàn gỗ trong sảnh bưu điện yên ắng, Linh nắn nót viết ba đoạn tiếng Anh kể về phở nóng, cây quất mùa đông và hiệu sách cuối tuần yêu thích. Chọn hai con tem hình chim nhỏ tại quầy, cô dán lên góc thiệp rồi thả vào khe thư quốc tế.",
                "quiz": {"question_vi": "Linh đã chọn tấm bưu thiếp in hình cảnh nào để gửi lại?", "options": ["Cầu Thê Húc đỏ dưới nắng thu", "Đỉnh núi Phú Sĩ phủ tuyết", "Tháp đồng hồ Big Ben"], "answer_idx": 0, "explanation_vi": "'Finally, she chose a painting of the red Huc Bridge glowing under autumn sunlight.'"},
            },
            {
                "chapter": 3,
                "title": "Bridges Across Miles",
                "en": "Two weeks later, a short email arrived from Kenji confirming that the Hanoi postcard had landed safely in his family's mailbox. His younger sister loved the golden Huc Bridge illustration so much that she pinned it beside her study desk. Kenji suggested exchanging one handwritten card every season so both could practice English while learning about each other's daily seasons. Linh smiled as she opened her notebook to mark Spring on her calendar. Unlike instant text messages that disappear in seconds, a paper postcard holds time, effort, and friendship in your hands.",
                "vi": "Hai tuần sau, một email ngắn từ Kenji gửi tới xác nhận tấm bưu thiếp Hà Nội đã nằm gọn trong hòm thư nhà cậu. Em gái Kenji thích bức tranh cầu Thê Húc vàng rực tới mức ghim ngay cạnh bàn học. Kenji đề xuất mỗi mùa hai bạn trao đổi một tấm thiệp viết tay để cùng luyện tiếng Anh và tìm hiểu nhịp sống từng mùa của nhau. Linh mỉm cười mở sổ tay đánh dấu lịch cho mùa Xuân. Khác với những tin nhắn tức thời trôi qua trong vài giây, một tấm bưu thiếp giấy lưu giữ trọn vẹn thời gian, tâm huyết và tình bạn trong lòng bàn tay.",
                "quiz": {"question_vi": "Hai bạn thống nhất trao đổi thiệp viết tay với tần suất thế nào?", "options": ["Mỗi mùa một tấm thiệp viết tay", "Mỗi giờ gửi một lá thư", "Chỉ gửi một lần duy nhất"], "answer_idx": 0, "explanation_vi": "'Kenji suggested exchanging one handwritten card every season...'"},
            },
            {
                "chapter": 4,
                "title": "Spring Blossoms and Cultural Notes",
                "en": "When March arrived with soft spring drizzle, a second thick envelope reached Linh's mailbox—this time painted with pale pink cherry petals along a quiet Kyoto canal. Inside, Kenji enclosed a small pressed maple leaf from autumn and asked how Vietnamese families prepare banh chung for Lunar New Year. Linh spent Sunday afternoon photographing small bamboo strips, green dong leaves, and her grandmother's brass pot, then translated each cooking step clearly into English. Writing to a real friend abroad pushed her to look up accurate cooking verbs like 'soak', 'wrap', 'simmer', and 'tie' that she had never practiced in class.",
                "vi": "Khi tháng Ba về cùng làn mưa xuân dịu nhẹ, phong bì dày thứ hai đã tới hòm thư nhà Linh — lần này in hình cánh hoa anh đào hồng nhạt dọc con kênh yên tĩnh ở Kyoto. Bên trong, Kenji kẹp một chiếc lá phong ép từ mùa thu và hỏi gia đình Việt Nam chuẩn bị bánh chưng dịp Tết Nguyên Đán như thế nào. Linh dành chiều Chủ nhật chụp ảnh những lạt tre nhỏ, lá dong xanh và chiếc nồi đồng của bà ngoại, rồi dịch từng bước nấu ăn sang tiếng Anh thật rõ ràng. Viết thư cho một người bạn thực sự ở nước ngoài thôi thúc cô tra cứu chính xác các động từ nấu nướng như 'soak', 'wrap', 'simmer' và 'tie' mà cô chưa từng thực hành trên lớp.",
                "quiz": {"question_vi": "Kenji đã kẹp món quà kỷ niệm gì bên trong lá thư mùa xuân?", "options": ["Một chiếc lá phong ép từ mùa thu", "Một đồng xu bạc cổ", "Một chiếc vé tàu hỏa"], "answer_idx": 0, "explanation_vi": "'Kenji enclosed a small pressed maple leaf from autumn...'"},
            },
            {
                "chapter": 5,
                "title": "A Wooden Box of Memories",
                "en": "By the end of the school year, Linh kept a cedar box on her bookshelf filled with four colorful postcards, stamped envelopes, and a hand-drawn map comparing Hanoi's Old Quarter with Kyoto's wooden streets. Her English teacher invited Linh to display the postcard exchange on International Culture Day, showing younger students how everyday words can build real bridges between distant cities. Before summer holidays began, Linh wrote one final joyful card inviting Kenji and his family to visit Vietnam someday, walk around Hoan Kiem Lake at dawn, and taste fresh lotus tea under shady green banyan trees.",
                "vi": "Đến cuối năm học, Linh cất trên giá sách một chiếc hộp gỗ tuyết tùng đầy bốn tấm bưu thiếp rực rỡ, những phong bì có tem và tấm bản đồ vẽ tay so sánh Phố Cổ Hà Nội với những con đường gỗ ở Kyoto. Cô giáo tiếng Anh mời Linh trưng bày bộ sưu tập bưu thiếp trong Ngày Hội Văn Hóa Quốc Tế, giúp các em lớp dưới thấy ngôn từ giản dị hàng ngày có thể xây nên những nhịp cầu thực sự nối liền các thành phố xa xôi. Trước kỳ nghỉ hè, Linh viết thêm một tấm thiệp vui tươi mời Kenji và gia đình một ngày nào đó tới thăm Việt Nam, dạo quanh hồ Hoàn Kiếm lúc bình minh và thưởng thức trà sen tươi dưới bóng đa xanh râm mát.",
                "quiz": {"question_vi": "Linh đã trưng bày bộ sưu tập bưu thiếp vào dịp nào ở trường?", "options": ["Ngày Hội Văn Hóa Quốc Tế", "Lễ bế giảng thể thao", "Kỳ thi toán học"], "answer_idx": 0, "explanation_vi": "'Her English teacher invited Linh to display the postcard exchange on International Culture Day...'"},
            },
        ],
    },
    {
        "slug": "a2-story-04-lighthouse-cat",
        "title": "The Lighthouse Keeper's Striped Cat",
        "title_vi": "Chú Mèo Vằn Trên Ngọn Hải Đăng",
        "cefr": "A2",
        "category": "A2 Short Stories",
        "cover_emoji": "🗼",
        "summary_vi": "Câu chuyện về ông Thomas gác hải đăng và chú mèo thông minh Barnaby giúp tàu cá tìm đường qua sương mù.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "Climbing Ninety Spiral Steps",
                "en": "Every afternoon before sunset, Mr. Thomas climbed ninety spiral stone steps inside Graycliff Lighthouse, followed closely by his orange striped cat, Barnaby. From the round glass room at the top, they could see fishing boats heading home across the silver bay. Barnaby loved curling up on a folded wool blanket beside the brass telescope while Mr. Thomas polished the giant curved glass lens. Keeping the beacon spotless was serious work, because even a thin coat of salt spray could dim the rotating beam during stormy nights. When the first evening star appeared, Mr. Thomas switched on the warm golden lamp and watched its beam sweep steadily over the dark waves.",
                "vi": "Mỗi buổi chiều trước hoàng hôn, ông Thomas đều leo chín mươi bậc thang đá xoắn ốc bên trong ngọn hải đăng Vách Xám, theo sát sau là chú mèo vằn cam Barnaby. Từ căn phòng kính tròn trên đỉnh tháp, họ có thể nhìn thấy những chiếc thuyền đánh cá trở về qua vịnh bạc. Barnaby thích cuộn tròn trên tấm chăn len gấp gọn cạnh ống nhòm đồng trong lúc ông Thomas lau bóng thấu kính thủy tinh cong khổng lồ. Giữ cho ngọn đèn không tì vết là công việc nghiêm túc, vì chỉ một lớp bụi muối mỏng cũng có thể làm mờ luồng sáng xoay trong đêm bão. Khi ngôi sao đầu tiên xuất hiện, ông Thomas bật ngọn đèn vàng ấm và ngắm tia sáng quét đều đặn qua những con sóng tối.",
                "quiz": {"question_vi": "Vì sao ông Thomas phải lau sạch thấu kính thủy tinh mỗi ngày?", "options": ["Vì lớp bụi muối biển có thể làm mờ ánh đèn hải đăng", "Vì kính hay bị đóng băng vào mùa hè", "Vì chim hải âu thích mổ vào đèn"], "answer_idx": 0, "explanation_vi": "'...even a thin coat of salt spray could dim the rotating beam during stormy nights.'"},
            },
            {
                "chapter": 2,
                "title": "A Foggy Night and a Brass Bell",
                "en": "One Tuesday evening in November, thick sea fog rolled over Graycliff faster than anyone expected. Mr. Thomas heard the distant engine of a small fishing boat circling uncertainly near the hidden rocks below the cliff. Even with the bright rotating lamp, heavy mist muffled the light near the shoreline. Suddenly, Barnaby hopped onto the window ledge and pawed gently at the heavy bronze fog bell hanging outside the rail. Remembering the emergency bell, Mr. Thomas pulled the rope firmly—clang, clang, clang! Guided by the clear metallic echoes through the mist, the fishing captain steered safely away from the rocks into the calm harbor channel.",
                "vi": "Một tối thứ Ba tháng Mười Một, màn sương mù biển dày đặc ập tới Vách Xám nhanh hơn dự đoán. Ông Thomas nghe tiếng động cơ xa xa của một chiếc thuyền cá nhỏ đang đi vòng vèo đầy lúng túng gần bãi đá ngầm dưới chân vách núi. Dù đèn xoay vẫn sáng rực, lớp sương dày đã làm dịu hẳn ánh sáng sát bờ. Bỗng nhiên, Barnaby nhảy lên bậu cửa sổ và khẽ gõ chân vào chiếc chuông đồng báo sương treo ngoài lan can. Sực nhớ tới chiếc chuông khẩn cấp, ông Thomas kéo mạnh sợi dây — keng, keng, keng! Nhờ tiếng chuông đồng vang rõ xuyên qua màn sương, thuyền trưởng đã lái tàu tránh xa bãi đá an toàn tiến vào luồng cảng êm ả.",
                "quiz": {"question_vi": "Điều gì đã giúp thuyền trưởng định hướng tránh bãi đá ngầm trong sương mù?", "options": ["Tiếng chuông đồng báo sương vang rõ từ hải đăng", "Ánh sáng pháo hoa từ thị trấn", "Tín hiệu điện thoại vệ tinh"], "answer_idx": 0, "explanation_vi": "'Guided by the clear metallic echoes through the mist, the fishing captain steered safely away...'"},
            },
            {
                "chapter": 3,
                "title": "Fresh Fish and Morning Gratitude",
                "en": "At sunrise, the heavy autumn fog lifted cleanly off the turquoise bay, leaving tiny droplets sparkling along the whitewashed lighthouse rail. Down at the stone pier, Captain Minh tied his wooden fishing boat beside the dock and walked up the winding path carrying a wicker basket of silver mackerel and warm honey bread. When Mr. Thomas opened the heavy oak door, Captain Minh shook his hand warmly and thanked both the keeper and his clever striped cat for guiding the crew safely past the reef. Barnaby purred proudly as he accepted a small dish of steamed fish beside the warm stove.",
                "vi": "Lúc bình minh, màn sương mùa thu dày đặc tan hẳn khỏi vịnh xanh ngọc, để lại những giọt sương lấp lánh dọc lan can hải đăng quét vôi trắng. Dưới bến đá, thuyền trưởng Minh buộc chiếc thuyền gỗ vào cầu tàu rồi bước lên con đường uốn lượn, tay xách giỏ mây đầy cá thu bạc và bánh mì mật ong nóng hổi. Khi ông Thomas mở cánh cửa gỗ sồi nặng nề, thuyền trưởng Minh bắt tay nồng hậu và cảm ơn cả người gác đèn lẫn chú mèo vằn thông minh đã dẫn đường cho thủy thủ đoàn vượt qua bãi đá ngầm an toàn. Barnaby kêu gừ gừ đầy kiêu hãnh khi đón nhận đĩa cá hấp nhỏ bên bếp lò ấm áp.",
                "quiz": {"question_vi": "Thuyền trưởng Minh đã mang gì lên cảm ơn ông Thomas và mèo Barnaby?", "options": ["Giỏ cá thu bạc và bánh mì mật ong nóng", "Một chiếc la bàn mới", "Hai cuộn dây thừng lớn"], "answer_idx": 0, "explanation_vi": "'...carrying a wicker basket of silver mackerel and warm honey bread.'"},
            },
            {
                "chapter": 4,
                "title": "Logbooks and Steady Watch",
                "en": "That evening, Mr. Thomas dipped his pen into dark blue ink and recorded the foggy rescue carefully inside the leather-bound lighthouse logbook: wind direction, fog density, bell rings, and safe harbor arrival. Beside his neat notes, he added a playful sketch of Barnaby sitting proudly near the bronze bell. Years later, young visitors touring Graycliff Lighthouse still loved hearing the story of the alert striped cat who knew that paying attention to small sounds can protect entire crews at sea.",
                "vi": "Tối hôm đó, ông Thomas chấm bút vào lọ mực xanh thẫm và ghi chép cẩn thận vụ cứu hộ trong sương mù vào cuốn nhật ký hải đăng bọc da: hướng gió, độ dày sương mù, hồi chuông báo động và giờ tàu cập cảng an toàn. Bên cạnh những dòng chữ ngay ngắn, ông vẽ thêm bức phác họa vui nhộn cảnh Barnaby ngồi oai vệ bên chiếc chuông đồng. Nhiều năm sau, các bạn nhỏ tới tham quan hải đăng Vách Xám vẫn thích nghe kể câu chuyện về chú mèo vằn nhanh trí hiểu rằng lắng nghe từng âm thanh nhỏ có thể bảo vệ cả đoàn thuyền trên biển.",
                "quiz": {"question_vi": "Ông Thomas đã ghi lại sự việc vào đâu vào buổi tối?", "options": ["Cuốn nhật ký hải đăng bọc da", "Tờ báo thể thao tuần", "Tấm bản đồ du lịch"], "answer_idx": 0, "explanation_vi": "'...recorded the foggy rescue carefully inside the leather-bound lighthouse logbook...'"},
            },
            {
                "chapter": 5,
                "title": "Sunlight Over Graycliff",
                "en": "Through winter storms and calm spring mornings, Mr. Thomas and Barnaby kept watch together atop the white stone tower. Every passing sailor knew that whenever sea fog crept across the cliffs, both the rotating golden lamp and the bronze bell stood ready to guide them safely home. For his calm courage, local fishermen crafted a tiny silver collar tag for Barnaby engraved with the words 'First Mate of Graycliff'. Sitting proudly on the sunlit window sill above the sparkling sea, the striped cat watched sails glide peacefully toward harbor while silver seagulls circled joyfully above the warm granite rocks.",
                "vi": "Qua những cơn bão mùa đông và buổi sáng mùa xuân êm ả, ông Thomas cùng Barnaby vẫn sát cánh canh gác trên đỉnh tháp đá trắng. Mọi thủy thủ đi ngang đều biết rằng bất cứ khi nào sương mù biển tràn qua vách đá, cả ngọn đèn vàng xoay lẫn chiếc chuông đồng đều sẵn sàng dẫn họ về nhà an toàn. Để tri ân sự dũng cảm bình tĩnh ấy, ngư dân địa phương đã chạm cho Barnaby một thẻ vòng cổ bạc nhỏ khắc dòng chữ 'Thuyền phó của Vách Xám'. Ngồi kiêu hãnh trên bậu cửa sổ đầy nắng phía trên mặt biển lấp lánh, chú mèo vằn ngắm nhìn những cánh buồm lướt êm vào bến cảng trong khi đàn hải âu bạc chao liệng vui tươi trên những ghềnh đá hoa cương ấm áp.",
                "quiz": {"question_vi": "Ngư dân địa phương đã tặng mèo Barnaby món quà gì?", "options": ["Thẻ vòng cổ bạc nhỏ khắc chữ First Mate of Graycliff", "Một chiếc thuyền gỗ lớn", "Chiếc mũ thủy thủ màu đỏ"], "answer_idx": 0, "explanation_vi": "'...local fishermen crafted a tiny silver collar tag for Barnaby...'"},
            },
        ],
    },
    {
        "slug": "a2-story-05-clockmaker-bird",
        "title": "The Clockmaker's Wooden Songbird",
        "title_vi": "Chú Chim Gỗ Của Người Thợ Đồng Hồ",
        "cefr": "A2",
        "category": "A2 Short Stories",
        "cover_emoji": "🐦",
        "summary_vi": "Bé Claire giúp ông nội tìm lại chiếc lò xo bị thất lạc để chú chim gỗ trên đồng hồ cất tiếng hót trở lại.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "Silence on the Shelf",
                "en": "In Grandpa's workshop, dozens of wooden wall clocks ticked softly like gentle raindrops. Claire's favorite was a carved walnut clock with a tiny painted bluebird perched behind two wooden doors. Every hour on the hour, the doors used to pop open so the little bird could sing three cheerful notes. Lately, however, the bird had stayed silent behind closed doors. Grandpa explained that a tiny brass spring inside the music box had worn out after forty years of faithful service. Replacing it meant searching carefully through boxes of miniature springs, gears, and polished screws sorted inside wooden drawers.",
                "vi": "Trong xưởng của ông nội, hàng chục chiếc đồng hồ gỗ treo tường tích tắc khe khẽ như tiếng mưa rơi dịu nhẹ. Chiếc Claire yêu thích nhất là đồng hồ gỗ óc chó chạm khắc có chú chim xanh nhỏ sơn màu đậu sau hai cánh cửa gỗ. Cứ đúng tròn giờ, cánh cửa lại bật mở để chú chim nhỏ hót ba nốt nhạc vui tươi. Tuy nhiên gần đây, chú chim cứ im lìm sau cánh cửa đóng kín. Ông nội giải thích một chiếc lò xo đồng tí hon bên trong hộp nhạc đã mòn sau bốn mươi năm làm việc bền bỉ. Để thay thế nó, hai ông cháu cần tỉ mỉ tìm trong các hộp lò xo siêu nhỏ, bánh răng và ốc vít đánh bóng xếp trong ngăn kéo gỗ.",
                "quiz": {"question_vi": "Vì sao chú chim gỗ trên đồng hồ không cất tiếng hót nữa?", "options": ["Một chiếc lò xo đồng nhỏ bên trong hộp nhạc đã bị mòn", "Gỗ óc chó bị ngấm nước mưa", "Cánh cửa đồng hồ bị khóa bằng chìa sắt"], "answer_idx": 0, "explanation_vi": "'Grandpa explained that a tiny brass spring inside the music box had worn out...'"},
            },
            {
                "chapter": 2,
                "title": "Three Clear Notes",
                "en": "Claire placed her magnifying glass over the velvet tray and sorted springs by size and shine. Twenty minutes later, she spotted a bright copper-colored coil that matched the worn sample down to the millimeter. Using steady tweezers, Grandpa slipped the new spring into place and tightened two tiny brass screws. At three o'clock sharp, Claire held her breath as the minute hand touched twelve. Click! Both wooden doors swung open, and the little bluebird leaned forward to sing three crystal-clear notes across the workshop. Grandpa clapped softly and let Claire wind the chain with her own hands.",
                "vi": "Claire đặt chiếc kính lúp lên khay nhung và phân loại từng chiếc lò xo theo kích cỡ và độ sáng. Hai mươi phút sau, cô bé tìm thấy một cuộn dây màu đồng sáng khớp từng milimet với mẫu cũ bị mòn. Dùng nhíp thật vững tay, ông nội lắp chiếc lò xo mới vào vị trí và siết nhẹ hai con ốc đồng tí hon. Đúng ba giờ chiều, Claire nín thở nhìn kim phút chạm số mười hai. Tách! Hai cánh cửa gỗ bật mở, chú chim xanh nhỏ nghiêng mình cất lên ba nốt nhạc trong veo vang khắp xưởng. Ông nội khẽ vỗ tay và để Claire tự tay lên dây cót cho đồng hồ.",
                "quiz": {"question_vi": "Claire đã tìm thấy linh kiện phù hợp bằng dụng cụ nào?", "options": ["Kính lúp đặt trên khay nhung", "Kính hiển vi điện tử", "Nam châm công nghiệp lớn"], "answer_idx": 0, "explanation_vi": "'Claire placed her magnifying glass over the velvet tray and sorted springs...'"},
            },
            {
                "chapter": 3,
                "title": "Polishing Carved Walnut Wings",
                "en": "Before returning the walnut clock to its sunny spot beside the front window, Grandpa showed Claire how to brush fine dust from the carved maple leaves and wooden bird wings using a soft camel-hair brush. He explained how old-fashioned craftsmen shaped every tiny feather by hand so the songbird looked alive even when resting inside its little house. Claire carefully wiped the round enamel clock face with a dry linen cloth until the black Roman numerals shone sharply. Watching the brass pendulum swing left and right with calm precision made the entire wooden room feel peaceful and timeless.",
                "vi": "Trước khi đặt lại chiếc đồng hồ gỗ óc chó về vị trí đầy nắng cạnh cửa sổ trước, ông nội chỉ cho Claire cách quét sạch bụi mịn khỏi những chiếc lá phong chạm khắc và đôi cánh chim gỗ bằng chiếc cọ lông mềm. Ông giảng giải các nghệ nhân xưa đã đục đẽo từng sợi lông vũ nhỏ bằng tay thế nào để chú chim hót trông sống động ngay cả khi nằm nghỉ trong ngôi nhà gỗ nhỏ. Claire cẩn thận lau mặt đồng hồ men tròn bằng khăn vải lanh khô cho tới khi các chữ số La Mã đen hiện rõ sắc nét. Ngắm quả lắc đồng đung đưa qua lại với nhịp điệu chính xác êm ả khiến cả căn phòng gỗ trở nên bình yên và vượt thời gian.",
                "quiz": {"question_vi": "Claire đã dùng vật gì để lau sáng mặt đồng hồ men tròn?", "options": ["Khăn vải lanh khô", "Giấy nhám thô", "Nước xà phòng đặc"], "answer_idx": 0, "explanation_vi": "'Claire carefully wiped the round enamel clock face with a dry linen cloth...'"},
            },
            {
                "chapter": 4,
                "title": "A Small Apprentice's Notebook",
                "en": "From that Saturday onward, Claire kept a small green workshop notebook where she drew diagrams of springs, gears, and pendulums alongside their English names. Whenever neighbors brought antique desk clocks or music boxes that had stopped playing, Claire proudly helped inspect the tiny mechanisms beside Grandpa's bench. She discovered that patience and careful observation can bring silent melodies back to life.",
                "vi": "Từ thứ Bảy hôm ấy trở đi, Claire giữ một cuốn sổ tay xưởng màu xanh nhỏ, nơi cô bé vẽ sơ đồ lò xo, bánh răng và con lắc kèm theo tên gọi tiếng Anh của chúng. Mỗi khi hàng xóm mang tới đồng hồ để bàn cổ hoặc hộp nhạc bị ngừng chạy, Claire lại đầy tự hào cùng ông kiểm tra từng cơ cấu tí hon bên bàn thợ. Cô bé khám phá ra rằng sự kiên nhẫn và quan sát tỉ mỉ có thể đánh thức những giai điệu tưởng chừng đã ngủ yên.",
                "quiz": {"question_vi": "Claire vẽ những gì vào cuốn sổ tay màu xanh của mình?", "options": ["Sơ đồ lò xo, bánh răng và con lắc kèm từ tiếng Anh", "Bản đồ kho báu ngoài biển", "Thực đơn nhà hàng"], "answer_idx": 0, "explanation_vi": "'...where she drew diagrams of springs, gears, and pendulums alongside their English names.'"},
            },
            {
                "chapter": 5,
                "title": "Chimes for the Town Exhibition",
                "en": "In autumn, the town cultural hall hosted a weekend craft fair celebrating traditional woodworkers, weavers, and clockmakers. Grandpa brought the restored walnut songbird clock and placed it on a velvet table beneath warm spotlights. Whenever visitors gathered around at the top of the hour, Claire gently explained in both English and Vietnamese how the tiny copper spring powered the wooden bluebird's cheerful song. Children cheered each time the little carved doors popped open, and Grandpa beamed proudly beside his thoughtful granddaughter. At closing time, the museum director even invited Grandpa and Claire to teach a Saturday youth workshop on caring for heirloom timepieces, keeping traditional craftsmanship alive for another generation of curious learners.",
                "vi": "Vào mùa thu, nhà văn hóa thị trấn tổ chức hội chợ thủ công cuối tuần tôn vinh các nghệ nhân mộc, thợ dệt và thợ đồng hồ truyền thống. Ông nội mang chiếc đồng hồ chim hót gỗ óc chó đã phục hồi tới đặt trên bàn nhung dưới ánh đèn ấm. Mỗi khi khách tham quan quây quần vào thời khắc tròn giờ, Claire nhẹ nhàng giới thiệu bằng cả tiếng Anh lẫn tiếng Việt cách chiếc lò xo đồng tí hon truyền lực cho khúc hát vui tươi của chú chim xanh gỗ. Các em nhỏ reo vui mỗi lần cánh cửa chạm khắc bật mở, còn ông nội mỉm cười đầy tự hào bên cô cháu gái chu đáo. Khi hội chợ bế mạc, giám đốc bảo tàng còn mời hai ông cháu mở lớp hướng dẫn cuối tuần cho thiếu niên về cách gìn giữ đồng hồ gia truyền, tiếp nối nghề thủ công truyền thống cho thế hệ trẻ ham học hỏi.",
                "quiz": {"question_vi": "Claire đã làm gì tại hội chợ thủ công mùa thu?", "options": ["Giới thiệu bằng tiếng Anh và tiếng Việt cơ chế hoạt động của đồng hồ chim hót", "Bán toàn bộ đồng hồ cũ lấy tiền mặt", "Vẽ tranh phong cảnh ngoài công viên"], "answer_idx": 0, "explanation_vi": "'Claire gently explained in both English and Vietnamese how the tiny copper spring powered the wooden bluebird...'"},
            },
        ],
    },
    {
        "slug": "a2-story-06-community-library",
        "title": "The Weekend Book Cart",
        "title_vi": "Xe Sách Cuối Tuần Ở Công Viên",
        "cefr": "A2",
        "category": "A2 Short Stories",
        "cover_emoji": "📖",
        "summary_vi": "Học sinh lớp 7 tổ chức xe sách lưu động miễn phí tại công viên cuối tuần và kết nối bạn đọc mọi lứa tuổi.",
        "edition": "Original",
        "chapters": [
            {
                "chapter": 1,
                "title": "A Cart Painted Sky Blue",
                "en": "Every Sunday morning at eight o'clock, four classmates rolled a sky-blue wooden book cart into Central Park. Inside the three shelves sat picture books, bilingual English readers, nature guides, and simple cookbooks donated by families across town. The students spread two woven mats on the grass beside the shady banyan tree so younger children could sit comfortably while reading aloud. Anyone who lived nearby could borrow a book for one week simply by writing their first name and phone number in a green notebook. Within a single month, the tiny outdoor library grew from forty books to more than two hundred lively stories.",
                "vi": "Mỗi sáng Chủ nhật lúc tám giờ, bốn bạn học sinh cùng đẩy một xe sách gỗ sơn màu xanh da trời vào Công viên Trung tâm. Trên ba tầng kệ xếp đầy sách tranh, truyện song ngữ tiếng Anh, cẩm nang thiên nhiên và sách dạy nấu ăn đơn giản do các gia đình trong thị trấn quyên góp. Nhóm học sinh trải hai tấm chiếu dệt trên thảm cỏ bên gốc đa râm mát để các em nhỏ ngồi đọc to thoải mái. Bất kỳ ai sống gần đó đều có thể mượn sách trong một tuần chỉ bằng cách ghi tên và số điện thoại vào cuốn sổ xanh. Chỉ trong vòng một tháng, thư viện ngoài trời nhỏ bé đã phát triển từ bốn mươi cuốn lên hơn hai trăm câu chuyện sinh động.",
                "quiz": {"question_vi": "Người dân cần làm gì để mượn sách tại xe sách công viên?", "options": ["Ghi tên và số điện thoại vào cuốn sổ xanh", "Đóng phí thành viên hàng tháng", "Nộp lại hộ chiếu gốc"], "answer_idx": 0, "explanation_vi": "'...simply by writing their first name and phone number in a green notebook.'"},
            },
            {
                "chapter": 2,
                "title": "Stories Shared Under Shade",
                "en": "What surprised the students most was how warmly neighbors of every age joined the Sunday reading circle. A retired geography teacher brought a globe to show children where rivers begin, while a young baker shared warm sesame buns with volunteers after morning shifts. Even shy readers soon raised their hands to read short English dialogues aloud with cheerful confidence. As dusk settled softly over the park benches, the students wheeled their sky-blue cart back to the school gate, already planning next Sunday's story theme about ocean explorers and starry skies.",
                "vi": "Điều khiến nhóm học sinh ngạc nhiên nhất là hàng xóm ở mọi lứa tuổi đều nhiệt tình tham gia vòng tròn đọc sách Chủ nhật. Một thầy giáo dạy địa lý về hưu mang theo quả địa cầu để chỉ cho các em nhỏ nơi khởi nguồn các dòng sông, còn bác thợ làm bánh trẻ tặng bánh vừng nóng cho tình nguyện viên sau ca sáng. Ngay cả những bạn từng nhút nhát cũng sớm giơ tay đọc to các đoạn hội thoại tiếng Anh ngắn đầy tự tin. Khi hoàng hôn dịu dàng buông xuống các băng ghế công viên, cả nhóm đẩy chiếc xe xanh da trời về cổng trường, hào hứng lên kế hoạch chủ đề tuần tới về các nhà thám hiểm đại dương và bầu trời đầy sao.",
                "quiz": {"question_vi": "Thầy giáo địa lý về hưu đã mang gì tới vòng tròn đọc sách?", "options": ["Một quả địa cầu", "Một bộ trống jazz", "Một chiếc máy ảnh phim"], "answer_idx": 0, "explanation_vi": "'A retired geography teacher brought a globe to show children where rivers begin...'"},
            },
            {
                "chapter": 3,
                "title": "Rainy Shelter and Book Repairs",
                "en": "During one breezy morning in October, dark clouds drifted suddenly across Central Park right as twenty children gathered around the reading mats. Quickly, the four student organizers rolled the sky-blue cart beneath the wide wooden gazebo near the lotus pond. Nobody wanted to stop reading, so they turned the sudden shower into a cozy 'Book Doctor Workshop'. Using clear tape, cardstock corners, and colorful bookmarks, young readers helped mend loose storybook spines and wrote short encouraging notes inside the front covers for the next borrower to discover.",
                "vi": "Vào một buổi sáng tháng Mười nhiều gió, mây đen bất ngờ kéo ngang Công viên Trung tâm đúng lúc hai mươi em nhỏ đang quây quần quanh tấm chiếu đọc sách. Nhanh trí, bốn bạn học sinh tổ chức liền đẩy chiếc xe xanh da trời vào dưới mái đình gỗ rộng gần đầm sen. Không ai muốn dừng đọc, vì thế cả nhóm biến cơn mưa rào bất chợt thành 'Xưởng Bác Sĩ Sách' ấm cúng. Dùng băng keo trong, bìa cứng bọc góc và kẹp sách rực rỡ, các độc giả nhí cùng dán lại gáy truyện bị bung và viết những lời nhắn cổ vũ ngắn bên trong bìa đầu cho người mượn tiếp theo.",
                "quiz": {"question_vi": "Khi trời bất ngờ đổ mưa, nhóm học sinh đã chuyển xe sách vào đâu?", "options": ["Dưới mái đình gỗ gần đầm sen", "Vào siêu thị trung tâm", "Ra trạm xăng gần đó"], "answer_idx": 0, "explanation_vi": "'...rolled the sky-blue cart beneath the wide wooden gazebo near the lotus pond.'"},
            },
            {
                "chapter": 4,
                "title": "A Shelf That Connects a Town",
                "en": "By winter break, the green borrower notebook held more than three hundred signatures, and nearly every borrowed book returned right on time with a small sticky note sharing a favorite sentence. Parents thanked the four seventh-graders for turning ordinary Sunday mornings into warm community gatherings filled with curiosity, English practice, and shared laughter beneath the park trees.",
                "vi": "Đến kỳ nghỉ đông, cuốn sổ mượn sách màu xanh đã có hơn ba trăm chữ ký, và hầu như cuốn sách nào cũng được trả đúng hẹn kèm theo một tờ giấy nhớ nhỏ chia sẻ câu văn tâm đắc. Các bậc phụ huynh cảm ơn bốn bạn học sinh lớp 7 vì đã biến những sáng Chủ nhật bình thường thành buổi sum họp cộng đồng ấm áp đầy tò mò khám phá, thực hành tiếng Anh và tiếng cười dưới tán cây công viên.",
                "quiz": {"question_vi": "Người mượn thường kẹp thêm gì khi trả lại sách?", "options": ["Giấy nhớ nhỏ chia sẻ câu văn yêu thích", "Tiền phạt quá hạn", "Một chiếc thìa gỗ"], "answer_idx": 0, "explanation_vi": "'...returned right on time with a small sticky note sharing a favorite sentence.'"},
            },
            {
                "chapter": 5,
                "title": "Passing the Key to Younger Readers",
                "en": "When spring arrived and the four friends prepared for eighth grade, they invited three sixth-grade students to join the Sunday book cart team. Together they cleaned the sky-blue shelves, organized colorful bilingual picture cards, and added a new shelf for audio-paired graded readers so beginners could listen and read simultaneously. Watching younger children trace English words happily on the grass proved that one thoughtful weekend idea can keep growing year after year across an entire neighborhood. Every Sunday morning, the gentle sound of turning pages and cheerful voices filled Central Park beneath the spreading green branches, reminding everyone that shared stories build lasting friendships across every age.",
                "vi": "Khi mùa xuân đến và bốn người bạn chuẩn bị lên lớp tám, họ mời thêm ba học sinh lớp sáu tham gia đội xe sách Chủ nhật. Cả nhóm cùng lau sạch các ngăn kệ xanh da trời, sắp xếp thẻ tranh song ngữ rực rỡ và bổ sung thêm một ngăn dành cho sách đọc phân cấp có âm thanh để người mới học vừa nghe vừa đọc cùng lúc. Nhìn các em nhỏ vui vẻ dò từng chữ tiếng Anh trên bãi cỏ chứng minh rằng một ý tưởng cuối tuần tử tế có thể tiếp tục lan tỏa năm này qua năm khác khắp cả khu phố. Mỗi sáng Chủ nhật, tiếng lật trang khẽ khàng và giọng đọc vui tươi lại ngập tràn Công viên Trung tâm dưới những tán lá xanh rợp bóng, nhắc nhở mọi người rằng những câu chuyện sẻ chia luôn vun đắp tình bạn bền lâu qua mọi lứa tuổi.",
                "quiz": {"question_vi": "Nhóm học sinh đã bổ sung thêm ngăn sách mới nào vào mùa xuân?", "options": ["Ngăn sách đọc phân cấp có âm thanh cho người mới học", "Ngăn sách nấu ăn chuyên nghiệp", "Ngăn truyện trinh thám kinh dị"], "answer_idx": 0, "explanation_vi": "'...added a new shelf for audio-paired graded readers so beginners could listen and read simultaneously.'"},
            },
        ],
    },
]

# Upgrade the 6 legacy `a1-story-01` .. `a1-story-06` into rich 3-chapter A1 Graded Readers (240-340 words each)
A1_READER_UPGRADES: dict[str, dict[str, Any]] = {
    "a1-story-01": {
        "category": "A1 Graded Readers",
        "title_vi": "Ngày Đầu Tiên Của Mina Ở Trường Sunshine",
        "summary_vi": "Truyện đọc phân cấp A1 kể về ngày đầu tiên đi học của Mina, làm quen bạn mới và giờ vẽ tranh.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Packing the Red Backpack",
                "en": "Mina wakes up early at seven o'clock on Monday morning. She washes her face, brushes her teeth, and puts on a clean blue uniform. On her desk, she packs a blue pen, a yellow ruler, and two crisp notebooks into her red backpack. Downstairs in the bright kitchen, her mother makes warm bread and fresh milk for breakfast. 'Have a great first day at Sunshine School, Mina!' says Mom with a warm hug.",
                "vi": "Mina thức dậy sớm lúc bảy giờ sáng thứ Hai. Cô bé rửa mặt, đánh răng và mặc bộ đồng phục xanh sạch sẽ. Trên bàn học, em xếp một cây bút xanh, một cây thước vàng và hai quyển vở mới tinh vào chiếc ba lô đỏ. Dưới căn bếp sáng sủa, mẹ chuẩn bị bánh mì nóng và sữa tươi cho bữa sáng. 'Chúc Mina ngày đầu ở trường Sunshine thật vui nhé!' mẹ nói cùng một cái ôm ấm áp.",
                "quiz": {"question_vi": "Mina đã xếp những gì vào ba lô đỏ?", "options": ["Bút xanh, thước vàng và hai quyển vở", "Quả bóng đá và mũ len", "Hộp cơm trưa và ô che mưa"], "answer_idx": 0, "explanation_vi": "'...a blue pen, a yellow ruler, and two crisp notebooks into her red backpack.'"},
            },
            {
                "chapter": 2,
                "title": "New Friends in Room 102",
                "en": "At school, a tall green tree shades the sunny playground. Mina walks into Classroom 102 and meets her kind teacher, Miss Lan. Miss Lan smiles and introduces Mina to Leo, a friendly boy sitting by the window. Leo shares his box of colored pencils during morning art class. Mina draws a sunny house with red flowers, and Leo draws a fast blue rocket.",
                "vi": "Tại trường, một cây xanh cao tỏa bóng mát xuống sân chơi đầy nắng. Mina bước vào Phòng học 102 và gặp cô giáo hiền hậu, cô Lan. Cô Lan mỉm cười giới thiệu Mina với Leo, cậu bạn thân thiện ngồi cạnh cửa sổ. Leo chia sẻ hộp bút chì màu với Mina trong tiết mỹ thuật buổi sáng. Mina vẽ ngôi nhà đầy nắng với hoa đỏ, còn Leo vẽ một chiếc tên lửa xanh bay nhanh.",
                "quiz": {"question_vi": "Bạn ngồi cạnh cửa sổ đã chia sẻ gì với Mina?", "options": ["Hộp bút chì màu", "Chiếc bánh quy sô-cô-la", "Quyển truyện tranh"], "answer_idx": 0, "explanation_vi": "'Leo shares his box of colored pencils during morning art class.'"},
            },
            {
                "chapter": 3,
                "title": "Songs Before Going Home",
                "en": "After lunch, the whole class sings a cheerful English greeting song together. Mina learns three new words: 'library', 'notebook', and 'classmate'. When the bell rings at four o'clock, Mom waits happily by the school gate. Mina shows Mom her flower drawing and smiles brightly. School feels warm, safe, and full of happy surprises.",
                "vi": "Sau bữa trưa, cả lớp cùng hát một bài hát chào hỏi tiếng Anh vui nhộn. Mina học thêm ba từ mới: 'library', 'notebook' và 'classmate'. Khi chuông tan học reo lúc bốn giờ, mẹ vui vẻ đứng đợi ở cổng trường. Mina khoe với mẹ bức tranh hoa và mỉm cười rạng rỡ. Ngôi trường thật ấm áp, an toàn và đầy những điều bất ngờ vui vẻ.",
                "quiz": {"question_vi": "Buổi chiều tan học, Mina khoe với mẹ điều gì?", "options": ["Bức tranh vẽ ngôi nhà và hoa", "Chiếc cúp thể thao", "Một chú mèo con"], "answer_idx": 0, "explanation_vi": "'Mina shows Mom her flower drawing and smiles brightly.'"},
            },
            {
                "chapter": 4,
                "title": "Evening Story at Home",
                "en": "At home in the evening, Mina sets her red backpack neatly beside her wooden desk. She tells her little brother about Miss Lan, friendly Leo, and the sunny playground tree. Before bedtime, Mom hangs the bright flower picture on the kitchen wall so everyone can admire Mina's very first school memory.",
                "vi": "Buổi tối ở nhà, Mina đặt chiếc ba lô đỏ ngay ngắn cạnh bàn học gỗ. Cô bé kể cho em trai nghe về cô Lan, bạn Leo thân thiện và cái cây xanh trên sân chơi đầy nắng. Trước giờ đi ngủ, mẹ treo bức tranh hoa rực rỡ lên tường bếp để cả nhà cùng ngắm kỷ niệm ngày đầu đi học của Mina.",
                "quiz": {"question_vi": "Mẹ đã treo bức tranh của Mina ở đâu?", "options": ["Trên tường nhà bếp", "Ngoài cổng trường", "Trong tủ quần áo"], "answer_idx": 0, "explanation_vi": "'Mom hangs the bright flower picture on the kitchen wall...'"},
            },
        ],
    },
    "a1-story-02": {
        "category": "A1 Graded Readers",
        "title_vi": "Buổi Dã Ngoại Ở Công Viên Xanh",
        "summary_vi": "Gia đình Ben cùng trải thảm dã ngoại, đá bóng và ngắm vịt bơi trên hồ Công viên Xanh.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Under the Shady Oak",
                "en": "On Sunday morning, the sky above Green Park is clear and bright blue. Ben and his family carry a big picnic basket down the grassy path. Dad spreads a red-and-white blanket under a tall oak tree. Mom opens crisp cheese sandwiches, sweet strawberries, and cool bottles of orange juice. Everything smells fresh in the gentle park breeze.",
                "vi": "Sáng Chủ nhật, bầu trời trên Công viên Xanh trong vắt và xanh biếc. Ben cùng gia đình xách giỏ dã ngoại lớn đi dọc lối cỏ. Bố trải tấm thảm kẻ ca-rô đỏ trắng dưới gốc cây sồi cao. Mẹ mở bánh mì kẹp phô mai giòn, dâu tây ngọt và nước cam mát lạnh. Mọi thứ đều thơm mát trong làn gió công viên dịu nhẹ.",
                "quiz": {"question_vi": "Tấm thảm dã ngoại của gia đình Ben có màu gì?", "options": ["Đỏ và trắng", "Xanh dương và đen", "Vàng và tím"], "answer_idx": 0, "explanation_vi": "'Dad spreads a red-and-white blanket under a tall oak tree.'"},
            },
            {
                "chapter": 2,
                "title": "Ducks and a Soccer Ball",
                "en": "After lunch, Ben and his little sister Anna walk to the sparkling lake. They count seven white ducks swimming slowly behind their mother. Then Dad kicks a black-and-white soccer ball across the soft green lawn. Ben runs fast and passes the ball back to Anna. Laughing together under the sunshine makes Sunday feel wonderful.",
                "vi": "Sau bữa trưa, Ben và em gái nhỏ Anna đi dạo ra hồ nước lấp lánh. Hai anh em đếm được bảy chú vịt trắng đang bơi chầm chậm phía sau vịt mẹ. Rồi bố sút quả bóng đá trắng đen qua bãi cỏ xanh êm. Ben chạy nhanh và chuyền bóng lại cho Anna. Cùng nhau cười vang dưới ánh nắng khiến ngày Chủ nhật thật tuyệt vời.",
                "quiz": {"question_vi": "Hai anh em đếm được bao nhiêu chú vịt trắng trên hồ?", "options": ["Bảy chú vịt", "Ba chú vịt", "Mười hai chú vịt"], "answer_idx": 0, "explanation_vi": "'They count seven white ducks swimming slowly...'"},
            },
            {
                "chapter": 3,
                "title": "Packing Clean Before Sunset",
                "en": "At five o'clock, soft golden light paints the tops of the park trees. Ben helps collect all empty wrappers and bottles into a clean paper bag. Mom checks the blanket so nothing is left behind on the grass. Walking home with rosy cheeks, Anna already asks when they can return to Green Park next month.",
                "vi": "Lúc năm giờ chiều, ánh nắng vàng dịu nhuộm ấm ngọn cây công viên. Ben giúp thu gom toàn bộ vỏ gói và chai rỗng vào túi giấy sạch. Mẹ kiểm tra lại tấm thảm để không bỏ sót gì trên bãi cỏ. Trên đường về nhà với đôi má hồng, Anna đã hỏi tháng sau khi nào cả nhà lại đi Công viên Xanh nữa.",
                "quiz": {"question_vi": "Trước khi về nhà, Ben đã làm gì để giữ sạch công viên?", "options": ["Thu gom vỏ gói và chai rỗng vào túi giấy", "Tưới nước cho bãi cỏ", "Xếp lại ghế đá"], "answer_idx": 0, "explanation_vi": "'Ben helps collect all empty wrappers and bottles into a clean paper bag.'"},
            },
            {
                "chapter": 4,
                "title": "Sweet Photos in the Album",
                "en": "Back home, Dad prints three cheerful picnic photos showing Ben kicking the soccer ball, Anna waving at the white ducks, and Mom smiling under the shady oak. Ben writes 'Sunday at Green Park' neatly below each picture in his English diary. Fresh air and family time are the best weekend gifts.",
                "vi": "Về tới nhà, bố in ba tấm ảnh dã ngoại tươi vui chụp cảnh Ben sút bóng đá, Anna vẫy chào đàn vịt trắng và mẹ mỉm cười dưới gốc sồi mát. Ben viết nắn nót dòng chữ 'Sunday at Green Park' bên dưới mỗi tấm ảnh trong nhật ký tiếng Anh của mình. Không khí trong lành và thời gian bên gia đình là món quà cuối tuần tuyệt nhất.",
                "quiz": {"question_vi": "Ben đã viết gì dưới những tấm ảnh dã ngoại trong nhật ký?", "options": ["Sunday at Green Park", "Rainy Day at School", "Breakfast at the Bakery"], "answer_idx": 0, "explanation_vi": "'Ben writes Sunday at Green Park neatly below each picture...'"},
            },
        ],
    },
    "a1-story-03": {
        "category": "A1 Graded Readers",
        "title_vi": "Thợ Làm Bánh Nhỏ Trên Phố Sồi",
        "summary_vi": "Cậu bé Sam phụ giúp bố nướng bánh mì sừng bò và phục vụ những vị khách thân thiện.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Warm Ovens at Six O'Clock",
                "en": "Every Saturday at six in the morning, Oak Street Bakery fills with the sweet smell of warm butter. Young Sam ties on a clean white apron and helps his father dust the wooden table with soft white flour. Together they shape twenty golden croissants and twelve round loaves of bread. Through the front glass window, early birds hop along the quiet sidewalk.",
                "vi": "Mỗi thứ Bảy lúc sáu giờ sáng, tiệm bánh Phố Sồi lại ngập tràn hương thơm ngọt ngào của bơ ấm. Cậu bé Sam buộc chiếc tạp dề trắng tinh và giúp bố rắc bột mì mịn lên bàn gỗ. Hai bố con cùng nặn hai mươi chiếc bánh sừng bò vàng ươm và mười hai ổ bánh mì tròn. Qua khung kính cửa trước, những chú chim sớm nhảy nhót trên vỉa hè yên tĩnh.",
                "quiz": {"question_vi": "Hai bố con Sam đã nặn bao nhiêu chiếc bánh sừng bò?", "options": ["Hai mươi chiếc", "Năm chiếc", "Một trăm chiếc"], "answer_idx": 0, "explanation_vi": "'Together they shape twenty golden croissants...'"},
            },
            {
                "chapter": 2,
                "title": "Smiles at the Counter",
                "en": "At seven o'clock, Dad flips the door sign from 'Closed' to 'Open'. Friendly neighbors walk in for fresh morning rolls and hot coffee. Sam carefully places warm pastries into brown paper bags and counts change accurately. Mrs. Green buys two blueberry muffins and praises Sam's polite 'Good morning, have a lovely day!'",
                "vi": "Đúng bảy giờ, bố lật tấm biển cửa từ 'Đóng cửa' sang 'Mở cửa'. Hàng xóm thân thiện bước vào mua bánh mì sáng nóng hổi và cà phê thơm. Sam cẩn thận xếp bánh ngọt ấm vào túi giấy nâu và đếm tiền thối thật chính xác. Bà Green mua hai chiếc bánh muffin việt quất và khen câu chào 'Chào buổi sáng, chúc bà một ngày tốt lành!' thật lễ phép của Sam.",
                "quiz": {"question_vi": "Bà Green đã mua loại bánh gì tại tiệm?", "options": ["Hai chiếc bánh muffin việt quất", "Một chiếc bánh kem dâu lớn", "Mười chiếc bánh quy mặn"], "answer_idx": 0, "explanation_vi": "'Mrs. Green buys two blueberry muffins...'"},
            },
            {
                "chapter": 3,
                "title": "A Sweet Chocolate Treat",
                "en": "By midday, almost every shelf in the glass case is empty. Dad wipes the counter clean and pours two cups of warm cocoa. He hands Sam a small chocolate tart decorated with a fresh strawberry on top. Hard work in the morning makes resting in the afternoon taste twice as sweet.",
                "vi": "Đến trưa, hầu như mọi khay bánh trong tủ kính đều đã bán hết. Bố lau sạch quầy và rót hai tách ca cao nóng. Ông đưa cho Sam một chiếc bánh tart sô-cô-la nhỏ trang trí dâu tây tươi bên trên. Làm việc chăm chỉ buổi sáng khiến giờ nghỉ ngơi buổi chiều ngọt ngào hơn gấp đôi.",
                "quiz": {"question_vi": "Bố đã thưởng cho Sam món gì vào buổi trưa?", "options": ["Bánh tart sô-cô-la có dâu tây và ca cao nóng", "Một đôi giày trượt patin", "Một quyển từ điển mới"], "answer_idx": 0, "explanation_vi": "'He hands Sam a small chocolate tart decorated with a fresh strawberry on top.'"},
            },
            {
                "chapter": 4,
                "title": "Recipe for Next Saturday",
                "en": "Before locking the shop door, Sam draws a cheerful new chalk sign reading 'Fresh Apple Pies Tomorrow!' Dad smiles and lets Sam measure two cups of cinnamon and sugar into a jar for morning. Helping out at Oak Street Bakery teaches Sam both kindness and simple math every single weekend.",
                "vi": "Trước khi khóa cửa tiệm, Sam vẽ tấm bảng phấn vui nhộn ghi dòng chữ 'Ngày mai có bánh táo tươi!'. Bố mỉm cười và để Sam tự đong hai cốc bột quế và đường vào hũ chuẩn bị cho sáng hôm sau. Phụ giúp ở tiệm bánh Phố Sồi dạy Sam cả lòng tốt lẫn tính toán nhẹ nhàng mỗi cuối tuần.",
                "quiz": {"question_vi": "Sam đã viết dòng chữ gì lên bảng phấn trước khi đóng cửa?", "options": ["Fresh Apple Pies Tomorrow!", "Free Ice Cream Today!", "Closed Until Winter!"], "answer_idx": 0, "explanation_vi": "'Sam draws a cheerful new chalk sign reading Fresh Apple Pies Tomorrow!'"},
            },
        ],
    },
    "a1-story-04": {
        "category": "A1 Graded Readers",
        "title_vi": "Chiếc Mũ Xanh Của Tớ Đâu Rồi?",
        "summary_vi": "Câu chuyện vui giúp bé học giới từ chỉ vị trí (under, on, beside, behind) khi tìm chiếc mũ xanh.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Looking Under the Sofa",
                "en": "Tom wants to ride his bike to the park, but he cannot find his favorite blue hat. First, he looks under the living room sofa. No hat there—only two red toy cars and a gray sock! Next, he checks on top of the kitchen table, beside the bowl of yellow bananas. Still no blue hat anywhere!",
                "vi": "Tom muốn đạp xe ra công viên, nhưng cậu không tìm thấy chiếc mũ xanh yêu thích đâu cả. Đầu tiên, cậu ngó xuống dưới ghế sofa phòng khách. Không có mũ ở đó — chỉ thấy hai ô tô đồ chơi đỏ và một chiếc tất xám! Tiếp theo, cậu kiểm tra trên bàn bếp, bên cạnh bát chuối vàng. Vẫn không thấy chiếc mũ xanh đâu!",
                "quiz": {"question_vi": "Tom đã tìm thấy gì dưới ghế sofa?", "options": ["Hai ô tô đồ chơi đỏ và một chiếc tất xám", "Một chú thỏ trắng", "Chiếc chìa khóa xe đạp"], "answer_idx": 0, "explanation_vi": "'...only two red toy cars and a gray sock!'"},
            },
            {
                "chapter": 2,
                "title": "Behind the Bedroom Door",
                "en": "Tom runs upstairs to check his bedroom carefully. He opens the wooden closet and peeks behind the blue curtain. Suddenly, he hears a tiny 'woof!' coming from the hallway corner. His playful puppy, Toby, is sitting quietly inside a round laundry basket. Look what Toby is hugging tightly between his paws!",
                "vi": "Tom chạy lên lầu kiểm tra phòng ngủ thật kỹ. Cậu mở tủ gỗ và ngó ra sau tấm rèm xanh. Bỗng nhiên, cậu nghe tiếng 'gâu!' khe khẽ phát ra từ góc hành lang. Chú cún tinh nghịch Toby đang ngồi im trong chiếc giỏ đựng đồ giặt tròn. Hãy xem Toby đang ôm chặt thứ gì giữa hai chân trước kìa!",
                "quiz": {"question_vi": "Chú cún Toby đang ngồi ở đâu?", "options": ["Bên trong chiếc giỏ đựng đồ giặt tròn", "Trên mái nhà", "Ngoài sân bóng rổ"], "answer_idx": 0, "explanation_vi": "'...Toby, is sitting quietly inside a round laundry basket.'"},
            },
            {
                "chapter": 3,
                "title": "A Silly Puppy Helper",
                "en": "There sits the missing blue hat right on top of Toby's furry head! Tom laughs loudly and pets Toby's soft ears gently. 'You look very funny in my hat, Toby!' says Tom. He puts his hat back on, clips his helmet safely for biking, and gives Toby a crunchy dog biscuit before heading out.",
                "vi": "Chiếc mũ xanh bị thất lạc đang nằm ngay trên đỉnh đầu đầy lông của Toby! Tom bật cười thành tiếng và vuốt nhẹ đôi tai mềm của chú cún. 'Cậu đội mũ của tớ trông buồn cười quá Toby ơi!' Tom nói. Cậu lấy lại mũ, đội mũ bảo hiểm an toàn để đạp xe và thưởng cho Toby một miếng bánh giòn trước khi ra ngoài.",
                "quiz": {"question_vi": "Cuối cùng chiếc mũ xanh được tìm thấy ở đâu?", "options": ["Ngay trên đầu của chú cún Toby", "Trong tủ lạnh", "Ngoài công viên"], "answer_idx": 0, "explanation_vi": "'There sits the missing blue hat right on top of Toby's furry head!'"},
            },
            {
                "chapter": 4,
                "title": "A Hook Beside the Door",
                "en": "When Tom returns from the park in the afternoon, he puts a small wooden hook on the hallway wall right next to the front door. Now his blue hat hangs high and neat where everyone can see it easily. Toby sits cheerfully below the hook, waiting for their next sunny walk together.",
                "vi": "Khi Tom đạp xe từ công viên về vào buổi chiều, cậu gắn một chiếc móc gỗ nhỏ lên tường hành lang ngay cạnh cửa trước. Bây giờ chiếc mũ xanh được treo cao và gọn gàng để ai cũng dễ dàng nhìn thấy. Toby ngồi vẫy đuôi vui vẻ ngay bên dưới chiếc móc, chờ buổi đi dạo đầy nắng tiếp theo cùng cậu chủ.",
                "quiz": {"question_vi": "Tom đã làm gì để lần sau không bị mất mũ nữa?", "options": ["Gắn một chiếc móc gỗ nhỏ cạnh cửa trước", "Giấu mũ dưới gầm giường", "Tặng mũ cho bạn hàng xóm"], "answer_idx": 0, "explanation_vi": "'...he puts a small wooden hook on the hallway wall right next to the front door.'"},
            },
        ],
    },
    "a1-story-05": {
        "category": "A1 Graded Readers",
        "title_vi": "Ngày Mưa Ở Sở Thú",
        "summary_vi": "Trời bất ngờ đổ mưa khi Lily thăm sở thú, nhưng các bạn động vật lại có cách trú mưa thật đáng yêu.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Polka-Dot Umbrellas",
                "en": "Lily visits the city zoo on Saturday morning wearing yellow rain boots. Around ten o'clock, gray clouds gather and soft raindrops begin to fall. Lily opens her bright polka-dot umbrella and walks slowly toward the elephant house. Even in the rain, the green zoo gardens look shiny and clean.",
                "vi": "Lily đi thăm sở thú thành phố vào sáng thứ Bảy với đôi ủng đi mưa màu vàng. Khoảng mười giờ, mây xám kéo đến và những hạt mưa nhẹ bắt đầu rơi. Lily mở chiếc ô chấm bi rực rỡ và thong thả đi về phía nhà voi. Ngay cả dưới cơn mưa, những khu vườn xanh trong sở thú vẫn trông thật tươi mới và sạch sẽ.",
                "quiz": {"question_vi": "Lily đi đôi ủng màu gì tới sở thú?", "options": ["Màu vàng", "Màu đen", "Màu hồng"], "answer_idx": 0, "explanation_vi": "'Lily visits the city zoo... wearing yellow rain boots.'"},
            },
            {
                "chapter": 2,
                "title": "Giraffes, Elephants, and Seals",
                "en": "Near the tall wooden shelter, two gentle giraffes munch fresh green leaves high above the fence. Beside the pool, three playful gray seals splash happily in the cool rain—they do not mind getting wet at all! Meanwhile, a big friendly elephant sprays water gently across his dusty back like a natural shower.",
                "vi": "Gần mái che gỗ cao, hai chú hươu cao cổ hiền lành đang nhai lá xanh tươi phía trên hàng rào. Bên hồ nước, ba chú hải cẩu xám tinh nghịch tung tăng nô đùa dưới mưa mát — chúng chẳng ngại bị ướt chút nào! Trong khi đó, chú voi lớn thân thiện vẩy vòi phun nước nhẹ lên tấm lưng đầy bụi như đang tắm vòi sen tự nhiên.",
                "quiz": {"question_vi": "Những con vật nào thích thú nô đùa trong nước mưa?", "options": ["Ba chú hải cẩu xám và chú voi lớn", "Sư tử và báo gấm", "Đàn chim cánh cụt trong lồng kính"], "answer_idx": 0, "explanation_vi": "Đoạn văn miêu tả hải cẩu tung tăng dưới mưa và voi phun nước tắm mát."},
            },
            {
                "chapter": 3,
                "title": "A Rainbow Over the Gate",
                "en": "By lunchtime, the rain stops and bright sunshine warms the stone pathways. A wide seven-color rainbow arches gracefully right above the main zoo gate. Lily buys a small postcard of a baby elephant at the gift shop. Visiting the zoo on a rainy morning turned out to be full of magic!",
                "vi": "Đến giờ ăn trưa, cơn mưa tạnh hẳn và ánh nắng ấm áp hong khô những lối đi lát đá. Một chiếc cầu vồng bảy sắc rực rỡ uốn cong duyên dáng ngay phía trên cổng chính sở thú. Lily mua một tấm bưu thiếp hình voi con tại cửa hàng lưu niệm. Hóa ra chuyến thăm sở thú vào buổi sáng mưa lại tràn đầy điều kỳ diệu!",
                "quiz": {"question_vi": "Lily đã mua món quà lưu niệm gì khi mưa tạnh?", "options": ["Tấm bưu thiếp hình voi con", "Mũ bóng chày", "Hộp màu nước"], "answer_idx": 0, "explanation_vi": "'Lily buys a small postcard of a baby elephant at the gift shop.'"},
            },
            {
                "chapter": 4,
                "title": "Drawing the Rainy Zoo",
                "en": "That afternoon, Lily draws a colorful picture of the zoo in her sketchbook: gray seals splashing in puddles, tall giraffes under a green roof, and the seven-color rainbow over the gate. She writes five English animal words beside her drawing and promises to visit again next spring with her friends.",
                "vi": "Chiều hôm đó, Lily vẽ một bức tranh đầy màu sắc về sở thú vào cuốn sổ phác thảo: những chú hải cẩu xám tung tăng trong vũng nước, hươu cao cổ dưới mái che xanh và cầu vồng bảy sắc trên cổng. Cô bé viết năm từ tiếng Anh chỉ tên con vật bên cạnh bức vẽ và hứa sẽ quay lại vào mùa xuân tới cùng bạn bè.",
                "quiz": {"question_vi": "Lily đã viết gì bên cạnh bức tranh sở thú của mình?", "options": ["Năm từ tiếng Anh chỉ tên con vật", "Công thức làm bánh mì", "Số điện thoại nhà bạn"], "answer_idx": 0, "explanation_vi": "'She writes five English animal words beside her drawing...'"},
            },
        ],
    },
    "a1-story-06": {
        "category": "A1 Graded Readers",
        "title_vi": "Khu Vườn Nhỏ Của Bà",
        "summary_vi": "Bé Mai cùng bà ngoại trồng cà chua bi, tưới hoa hồng và học cách kiên nhẫn chăm sóc thiên nhiên.",
        "chapters": [
            {
                "chapter": 1,
                "title": "Watering the Tomato Plants",
                "en": "Behind Grandma's cozy wooden house lies a sunny garden full of vegetables and flowers. Every morning at eight, Grandma and Mia carry two small blue watering cans down the brick path. They water bright red tomatoes, curly green lettuce, and tall yellow sunflowers. Mia loves counting shiny ladybugs resting quietly on wide green leaves.",
                "vi": "Phía sau ngôi nhà gỗ ấm cúng của bà là khu vườn đầy nắng ngập tràn rau xanh và hoa tươi. Mỗi sáng lúc tám giờ, bà và bé Mia xách hai chiếc bình tưới nhỏ màu xanh đi dọc lối gạch. Hai bà cháu tưới cho những khóm cà chua đỏ mọng, xà lách xanh xoăn và hoa hướng dương vàng cao vút. Mia thích đếm những chú bọ rùa cánh bóng đậu yên trên tàu lá xanh.",
                "quiz": {"question_vi": "Hai bà cháu tưới cây bằng vật gì mỗi sáng?", "options": ["Hai chiếc bình tưới nhỏ màu xanh", "Vòi rồng cứu hỏa", "Chiếc xô sắt lớn"], "answer_idx": 0, "explanation_vi": "'Grandma and Mia carry two small blue watering cans...'"},
            },
            {
                "chapter": 2,
                "title": "Planting Mint Seeds",
                "en": "Today Grandma teaches Mia how to plant fresh mint seeds inside a clay pot. First, Mia scoops soft dark soil with a tiny hand trowel. Next, she drops five tiny seeds into gentle holes and pats the earth softly. 'Plants need water, sunlight, and patience every single day,' Grandma reminds her with a gentle smile.",
                "vi": "Hôm nay bà dạy Mia cách gieo hạt bạc hà tươi vào một chiếc chậu đất nung. Đầu tiên, Mia xúc đất đen tơi xốp bằng chiếc xẻng làm vườn nhỏ xíu. Tiếp theo, em thả năm hạt giống bé nhỏ vào hố nông rồi vỗ nhẹ mặt đất. 'Cây cối cần nước, ánh nắng và sự kiên nhẫn mỗi ngày con nhé,' bà nhắc với nụ cười hiền hậu.",
                "quiz": {"question_vi": "Theo lời bà, cây cối cần ba điều gì mỗi ngày?", "options": ["Nước, ánh nắng và sự kiên nhẫn", "Bóng tối, gió bão và cát khô", "Đèn neon và nước đá"], "answer_idx": 0, "explanation_vi": "'Plants need water, sunlight, and patience every single day...'"},
            },
            {
                "chapter": 3,
                "title": "Fresh Salad for Dinner",
                "en": "Before dinner, Mia helps pick six ripe cherry tomatoes and a handful of crisp lettuce leaves. Grandma washes them clean and mixes a fresh garden salad with sweet olive oil. Everyone around the dinner table agrees that vegetables from Grandma's tiny garden taste better than any store in town!",
                "vi": "Trước bữa tối, Mia giúp hái sáu quả cà chua bi chín mọng và một nắm lá xà lách giòn. Bà rửa sạch rồi trộn đĩa salad vườn tươi ngon với dầu ô liu dịu ngọt. Cả nhà quây quần bên bàn ăn đều đồng ý rằng rau củ từ khu vườn nhỏ của bà ngon hơn bất kỳ cửa hàng nào trong thị trấn!",
                "quiz": {"question_vi": "Mia đã hái gì trong vườn để làm món salad bữa tối?", "options": ["Sáu quả cà chua bi và lá xà lách", "Khoai tây và bí đỏ", "Táo xanh và nho tím"], "answer_idx": 0, "explanation_vi": "'Mia helps pick six ripe cherry tomatoes and a handful of crisp lettuce leaves.'"},
            },
            {
                "chapter": 4,
                "title": "Tiny Green Sprouts",
                "en": "Two weeks later, tiny green mint leaves pop up cheerfully inside Mia's clay pot! Mia claps her hands and measures how tall the little stems grow each Monday morning. Grandma smiles and gives Mia a small wooden label painted 'Mia's Mint' to place proudly in the sunny garden bed.",
                "vi": "Hai tuần sau, những lá bạc hà xanh non nhú lên đầy sức sống trong chiếc chậu đất nung của Mia! Cô bé vỗ tay reo mừng và đo xem thân cây nhỏ cao thêm bao nhiêu mỗi sáng thứ Hai. Bà mỉm cười tặng Mia tấm thẻ gỗ nhỏ sơn chữ 'Bạc hà của Mia' để cắm đầy tự hào trên luống vườn ngập nắng.",
                "quiz": {"question_vi": "Sau hai tuần, điều gì xuất hiện trong chậu đất nung của Mia?", "options": ["Những lá bạc hà xanh non nhú lên", "Một cây táo lớn", "Một bông hoa hồng đỏ"], "answer_idx": 0, "explanation_vi": "'Two weeks later, tiny green mint leaves pop up cheerfully inside Mia's clay pot!'"},
            },
        ],
    },
}


def build_and_expand() -> dict[str, Any]:
    if not OMNI_DB.exists():
        raise FileNotFoundError(f"Database not found: {OMNI_DB}")

    # 1. Backup omni_english.db first
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"omni_english_pre_stories_{ts}.sqlite"
    src = sqlite3.connect(str(OMNI_DB), timeout=30.0)
    dst = sqlite3.connect(str(backup_path), timeout=30.0)
    src.backup(dst)
    dst.close()
    src.close()

    # 2. Generate all semantic SVG covers & scene illustrations
    art_manifest = generate_all_story_covers()

    # 3. Open DB for clean enrichment
    conn = sqlite3.connect(str(OMNI_DB), timeout=30.0)
    conn.row_factory = sqlite3.Row

    updated_pg = 0
    updated_a1 = 0
    inserted_curated = 0

    existing_rows = conn.execute("SELECT * FROM storybooks ORDER BY id ASC").fetchall()
    for row in existing_rows:
        sid = int(row["id"])
        slug = str(row["slug"])
        title = str(row["title"])
        title_vi = str(row["title_vi"] or "")
        cefr = str(row["cefr"] or "B2").upper()
        cat = str(row["category"] or "Classic")
        emoji = str(row["cover_emoji"] or "📖")
        summary_vi = str(row["summary_vi"] or "")

        theme = resolve_theme_for_slug(slug, cat)
        cover_and_scenes = art_manifest[theme]
        scenes_only = cover_and_scenes[1:]

        if slug in A1_READER_UPGRADES:
            up = A1_READER_UPGRADES[slug]
            chapters = []
            total_w = 0
            for ci, ch in enumerate(up["chapters"]):
                wc = len(ch["en"].split())
                total_w += wc
                sc_url = scenes_only[ci % len(scenes_only)]
                chapters.append({
                    **ch,
                    "scene_svg": sc_url,
                    "artwork_url": sc_url,
                    "edition": "Original",
                })
            conn.execute(
                """
                UPDATE storybooks
                SET title_vi = ?, cefr = 'A1', category = ?, summary_vi = ?,
                    chapters_json = ?, word_count = ?
                WHERE id = ?
                """,
                (
                    up["title_vi"],
                    up["category"],
                    up["summary_vi"],
                    json.dumps(chapters, ensure_ascii=False),
                    total_w,
                    sid,
                ),
            )
            updated_a1 += 1
            continue

        if slug.startswith("pg-"):
            m = re.match(r"pg-(\d+)-", slug)
            pg_id = m.group(1) if m else ""
            txt_path = CACHE_DIR / f"pg_{pg_id}.txt"
            if not txt_path.exists():
                continue

            raw_txt = txt_path.read_text(encoding="utf-8", errors="ignore")
            body = _strip_gutenberg_envelope(raw_txt)
            raw_chapters = _split_into_real_chapters(body, title)

            cfg = PG_CONFIG.get(slug)
            if cfg:
                new_cefr = cfg["cefr"]
                new_cat = cfg["cat"]
                max_ch = int(cfg["max_ch"])
                max_w = int(cfg["max_w"])
                edition = cfg["edition"]
                if "title_override" in cfg:
                    title = cfg["title_override"]
                if "title_vi_override" in cfg:
                    title_vi = cfg["title_vi_override"]
            else:
                # C1 / C2 substantial classics: 8-14 real chapters, 11,000-22,000+ words
                new_cefr = cefr if cefr in ("C1", "C2") else "C1"
                if "sherlock" in slug or "poe" in slug or "screw" in slug or "jekyll" in slug:
                    new_cat = "Detective & Mystery"
                elif "dracula" in slug or "frankenstein" in slug or "war-of-the-worlds" in slug:
                    new_cat = "Sci-Fi & Gothic"
                elif "walden" in slug or "meditations" in slug or "republic" in slug or "leviathan" in slug or "leaves-of-grass" in slug:
                    new_cat = "Philosophy & Literature"
                else:
                    new_cat = "Classic Novels"
                max_ch = 12
                max_w = 18500
                edition = "Abridged" if len(raw_chapters) > max_ch else "Original"

            # Select chapters cleanly within max_ch & max_w without cutting sentences
            selected: list[tuple[str, str]] = []
            running_w = 0
            per_ch_cap = max(450, min(2600, max_w // max(1, min(max_ch, len(raw_chapters)))))
            for ch_heading, ch_prose in raw_chapters[:max_ch]:
                trimmed = _trim_chapter_at_sentence(ch_prose, per_ch_cap)
                wc = len(trimmed.split())
                if wc < 150:
                    continue
                if running_w + wc > max_w and len(selected) >= 3:
                    break
                selected.append((ch_heading, trimmed))
                running_w += wc

            # Ensure C1-C2 books reach substantial length (>=6,500 words) if book has more chapters
            if new_cefr in ("C1", "C2") and running_w < 7500 and len(raw_chapters) > len(selected):
                for ch_heading, ch_prose in raw_chapters[len(selected) : len(selected) + 6]:
                    trimmed = _trim_chapter_at_sentence(ch_prose, 2200)
                    if len(trimmed.split()) >= 150:
                        selected.append((ch_heading, trimmed))
                        running_w += len(trimmed.split())
                    if running_w >= 9500:
                        break

            # Special clean edition check if full novel fit inside selected
            if len(selected) == len(raw_chapters) and running_w >= 4000:
                edition = "Original"

            chapters_out: list[dict[str, Any]] = []
            total_words = 0
            for ci, (ch_head, ch_prose) in enumerate(selected, start=1):
                wc = len(ch_prose.split())
                total_words += wc
                sc_url = scenes_only[(ci - 1) % len(scenes_only)]
                clean_head = re.sub(r"\s+", " ", ch_head).strip()
                vi_guide = (
                    f"Chương {ci}: {clean_head} ({wc:,} từ nguyên bản tiếng Anh — "
                    f"nhấp vào bất kỳ từ nào để tra từ điển, nghe phát âm UK/US và lưu vào SRS)."
                )
                chapters_out.append({
                    "chapter": ci,
                    "title": clean_head,
                    "scene_svg": sc_url,
                    "artwork_url": sc_url,
                    "en": ch_prose,
                    "vi": vi_guide,
                    "edition": edition,
                    "quiz": _make_chapter_quiz(clean_head, ch_prose, ci),
                })

            if chapters_out:
                clean_sum = re.sub(r"\[[^\]]+\]", "", summary_vi).strip()
                if not clean_sum:
                    clean_sum = f"Tác phẩm kinh điển tiếng Anh trình độ {new_cefr} ({len(chapters_out)} chương, {total_words:,} từ)."
                conn.execute(
                    """
                    UPDATE storybooks
                    SET title = ?, title_vi = ?, cefr = ?, category = ?,
                        summary_vi = ?, chapters_json = ?, word_count = ?
                    WHERE id = ?
                    """,
                    (
                        title,
                        title_vi,
                        new_cefr,
                        new_cat,
                        clean_sum,
                        json.dumps(chapters_out, ensure_ascii=False),
                        total_words,
                        sid,
                    ),
                )
                updated_pg += 1

    # 4. Insert / upsert curated Preschool & A2 Short Stories
    for item in CURATED_STORIES:
        slug = item["slug"]
        theme = resolve_theme_for_slug(slug, item["category"])
        scenes_only = art_manifest[theme][1:]
        chapters_out = []
        total_w = 0
        for ci, ch in enumerate(item["chapters"]):
            wc = len(ch["en"].split())
            total_w += wc
            sc_url = scenes_only[ci % len(scenes_only)]
            chapters_out.append({
                **ch,
                "scene_svg": sc_url,
                "artwork_url": sc_url,
                "edition": item.get("edition", "Original"),
            })

        existing = conn.execute("SELECT id FROM storybooks WHERE slug = ?", (slug,)).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE storybooks
                SET title = ?, title_vi = ?, cefr = ?, category = ?, cover_emoji = ?,
                    summary_vi = ?, chapters_json = ?, word_count = ?
                WHERE id = ?
                """,
                (
                    item["title"],
                    item["title_vi"],
                    item["cefr"],
                    item["category"],
                    item["cover_emoji"],
                    item["summary_vi"],
                    json.dumps(chapters_out, ensure_ascii=False),
                    total_w,
                    int(existing["id"]),
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO storybooks (slug, title, title_vi, cefr, category, cover_emoji, summary_vi, chapters_json, word_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    slug,
                    item["title"],
                    item["title_vi"],
                    item["cefr"],
                    item["category"],
                    item["cover_emoji"],
                    item["summary_vi"],
                    json.dumps(chapters_out, ensure_ascii=False),
                    total_w,
                ),
            )
            inserted_curated += 1

    conn.commit()

    # Gather exact stats
    total_storybooks = conn.execute("SELECT COUNT(*) FROM storybooks").fetchone()[0]
    total_words_all = conn.execute("SELECT COALESCE(SUM(word_count), 0) FROM storybooks").fetchone()[0]
    by_cat = [
        {"category": r[0], "count": r[1], "words": r[2]}
        for r in conn.execute(
            "SELECT category, COUNT(*), COALESCE(SUM(word_count),0) FROM storybooks GROUP BY category ORDER BY COUNT(*) DESC"
        ).fetchall()
    ]
    by_cefr = [
        {"cefr": r[0], "count": r[1], "words": r[2]}
        for r in conn.execute(
            "SELECT cefr, COUNT(*), COALESCE(SUM(word_count),0) FROM storybooks GROUP BY cefr ORDER BY cefr ASC"
        ).fetchall()
    ]
    walden_check = dict(
        conn.execute("SELECT id, slug, title, cefr, category, word_count FROM storybooks WHERE slug='pg-205-walden'").fetchone()
    )
    conn.close()

    svg_files = sorted(p.name for p in COVERS_DIR.glob("*.svg"))
    return {
        "backup_path": str(backup_path),
        "svg_files_count": len(svg_files),
        "updated_pg": updated_pg,
        "updated_a1": updated_a1,
        "inserted_curated": inserted_curated,
        "storybooks_total": total_storybooks,
        "storybooks_total_words": total_words_all,
        "by_category": by_cat,
        "by_cefr": by_cefr,
        "walden": walden_check,
    }


if __name__ == "__main__":
    summary = build_and_expand()
    print(json.dumps(summary, indent=2, ensure_ascii=False))
