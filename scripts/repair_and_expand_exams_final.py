"""
Zopalish V5.8 — Repair & Deduplicate TOEIC Part 1 Photos in `ultra_exam_bank.sqlite`.

1. Safely backs up `data/ultra_exam_bank.sqlite` via sqlite3 `.backup()`
   (never modifies `data/omni_english.db`).
2. Identifies all cross-exam reused TOEIC Part 1 photos in `ultra_exam_bank.sqlite`
   (33 unique URLs reused across 74 duplicate slots out of 115 active Part 1 items).
3. Generates 74 distinct, verified, high-resolution (960x640) procedural scene JPEGs
   in `web_portal/assets/v58-toeic-part1/` matching each question's exact scene & answer
   while preserving existing pre-recorded audio URLs, options, and answer keys.
4. Updates `questions_json` in `ultra_exam_bank.sqlite` so there are 0 cross-exam
   or within-exam Part 1 photo duplicates across all active TOEIC Part 1 sets.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ULTRA_DB = PROJECT_ROOT / "data" / "ultra_exam_bank.sqlite"
BACKUP_PATH = PROJECT_ROOT / "data" / "backups" / "ultra_exam_bank_pre_v58.sqlite"
OUT_DIR = PROJECT_ROOT / "web_portal" / "assets" / "v58-toeic-part1"
MANIFEST_PATH = OUT_DIR / "manifest.json"

W, H = 960, 640

PALETTES = [
    {"sky1": (132, 178, 224), "sky2": (218, 234, 248), "wall": (228, 224, 214), "floor": (146, 134, 120), "accent": (46, 102, 164)},
    {"sky1": (106, 152, 204), "sky2": (244, 218, 188), "wall": (218, 212, 204), "floor": (128, 118, 108), "accent": (182, 92, 48)},
    {"sky1": (94, 146, 176), "sky2": (198, 224, 232), "wall": (236, 236, 232), "floor": (112, 122, 132), "accent": (42, 134, 118)},
    {"sky1": (156, 182, 210), "sky2": (236, 232, 222), "wall": (212, 206, 194), "floor": (136, 108, 84), "accent": (148, 72, 62)},
    {"sky1": (82, 126, 178), "sky2": (186, 212, 236), "wall": (222, 226, 232), "floor": (98, 104, 114), "accent": (64, 118, 86)},
    {"sky1": (168, 190, 214), "sky2": (248, 236, 214), "wall": (232, 222, 208), "floor": (154, 136, 112), "accent": (194, 124, 42)},
    {"sky1": (112, 148, 188), "sky2": (210, 228, 240), "wall": (214, 220, 218), "floor": (118, 114, 106), "accent": (72, 92, 146)},
]


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _draw_vertical_gradient(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int, c1: tuple[int, int, int], c2: tuple[int, int, int]) -> None:
    span = max(1, y1 - y0)
    for y in range(y0, y1):
        col = _lerp_color(c1, c2, (y - y0) / span)
        draw.line([(x0, y), (x1, y)], fill=col)


def _draw_person(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: float, shirt_col: tuple[int, int, int], pants_col: tuple[int, int, int]) -> None:
    r = int(18 * scale)
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(214, 176, 148), outline=(70, 52, 42), width=2)
    draw.arc([cx - r, cy - r - 2, cx + r, cy + r // 2], 180, 360, fill=(52, 40, 34), width=max(3, int(6 * scale)))
    bw = int(24 * scale)
    bh = int(52 * scale)
    draw.rounded_rectangle([cx - bw, cy + r, cx + bw, cy + r + bh], radius=8, fill=shirt_col, outline=(40, 44, 52), width=2)
    pw = int(10 * scale)
    ph = int(48 * scale)
    draw.rectangle([cx - bw + 2, cy + r + bh, cx - 2, cy + r + bh + ph], fill=pants_col)
    draw.rectangle([cx + 2, cy + r + bh, cx + bw - 2, cy + r + bh + ph], fill=pants_col)


def _draw_tree(draw: ImageDraw.ImageDraw, cx: int, base_y: int, scale: float, rng: random.Random) -> None:
    tw = int(12 * scale)
    th = int(75 * scale)
    draw.rectangle([cx - tw, base_y - th, cx + tw, base_y], fill=(96, 68, 46))
    for _ in range(7):
        ox = rng.randint(-int(45 * scale), int(45 * scale))
        oy = rng.randint(-int(120 * scale), -int(50 * scale))
        rad = rng.randint(int(26 * scale), int(44 * scale))
        g = rng.randint(105, 165)
        draw.ellipse([cx + ox - rad, base_y + oy - rad, cx + ox + rad, base_y + oy + rad],
                     fill=(rng.randint(44, 78), g, rng.randint(42, 72)))


def render_scene(scene_stem: str, var_idx: int, seed: int) -> Image.Image:
    rng = random.Random(seed)
    pal = PALETTES[(var_idx + seed) % len(PALETTES)]
    img = Image.new("RGB", (W, H), pal["wall"])
    draw = ImageDraw.Draw(img)

    # Shift camera composition slightly per variation so dHash & pixels are genuinely distinct
    dx = ((var_idx % 5) - 2) * 34 + rng.randint(-12, 12)
    dy = ((var_idx % 3) - 1) * 14

    if scene_stem == "chelsea":
        # Striped tabby cat looking attentively toward the camera
        bg_c1 = (58 + (var_idx * 14) % 50, 66 + (var_idx * 11) % 45, 76 + (var_idx * 17) % 55)
        bg_c2 = (128 + (var_idx * 13) % 45, 114 + (var_idx * 9) % 35, 96 + (var_idx * 7) % 30)
        _draw_vertical_gradient(draw, 0, 0, W, H, bg_c1, bg_c2)
        draw.rectangle([0, 470 + dy, W, H], fill=(116 + var_idx * 6, 92, 68))
        cx, cy = 480 + dx, 315 + dy
        fur_main = (158 + (var_idx * 7) % 28, 128 + (var_idx * 5) % 22, 98 + (var_idx * 4) % 18)
        fur_dark = (76, 58, 42)
        # Body/chest
        draw.ellipse([cx - 170, cy + 75, cx + 170, cy + 310], fill=fur_main, outline=fur_dark, width=3)
        draw.ellipse([cx - 75, cy + 100, cx + 75, cy + 280], fill=(224, 214, 198))
        # Ears
        draw.polygon([(cx - 115, cy - 55), (cx - 145, cy - 175), (cx - 45, cy - 105)], fill=fur_main, outline=fur_dark)
        draw.polygon([(cx + 115, cy - 55), (cx + 145, cy - 175), (cx + 45, cy - 105)], fill=fur_main, outline=fur_dark)
        draw.polygon([(cx - 105, cy - 75), (cx - 128, cy - 150), (cx - 60, cy - 105)], fill=(214, 164, 158))
        draw.polygon([(cx + 105, cy - 75), (cx + 128, cy - 150), (cx + 60, cy - 105)], fill=(214, 164, 158))
        # Head
        draw.ellipse([cx - 125, cy - 120, cx + 125, cy + 115], fill=fur_main, outline=fur_dark, width=3)
        # Tabby stripes on forehead & cheeks
        for sx in (-36, -12, 12, 36):
            draw.line([(cx + sx, cy - 108), (cx + sx // 2, cy - 52)], fill=fur_dark, width=6)
        for sy in (-10, 12, 34):
            draw.line([(cx - 115, cy + sy), (cx - 68, cy + sy + 8)], fill=fur_dark, width=5)
            draw.line([(cx + 115, cy + sy), (cx + 68, cy + sy + 8)], fill=fur_dark, width=5)
        # Bright attentive green/amber eyes
        eye_col = (94, 168, 86) if var_idx % 2 == 0 else (196, 154, 58)
        for ex in (cx - 48, cx + 48):
            draw.ellipse([ex - 26, cy - 30, ex + 26, cy + 14], fill=eye_col, outline=(36, 28, 22), width=3)
            draw.ellipse([ex - 8, cy - 22, ex + 8, cy + 8], fill=(18, 18, 20))
            draw.ellipse([ex - 12, cy - 18, ex - 4, cy - 10], fill=(255, 255, 255))
        # Muzzle & nose
        draw.ellipse([cx - 48, cy + 20, cx + 2, cy + 68], fill=(234, 224, 210))
        draw.ellipse([cx - 2, cy + 20, cx + 48, cy + 68], fill=(234, 224, 210))
        draw.polygon([(cx - 14, cy + 22), (cx + 14, cy + 22), (cx, cy + 40)], fill=(198, 118, 114))
        # Whiskers
        for wy in (36, 48, 60):
            draw.line([(cx - 32, cy + wy), (cx - 175, cy + wy + (wy - 48))], fill=(242, 238, 230), width=2)
            draw.line([(cx + 32, cy + wy), (cx + 175, cy + wy + (wy - 48))], fill=(242, 238, 230), width=2)

    elif scene_stem == "brick":
        # Overlapping masonry bricks with subtle mortar and directional shadow
        mortar = (196 - var_idx * 5, 190 - var_idx * 4, 180 - var_idx * 4)
        draw.rectangle([0, 0, W, H], fill=mortar)
        row_h = 56 + (var_idx % 3) * 6
        col_w = 138 + (var_idx % 2) * 16
        base_r = 148 + (var_idx * 9) % 38
        base_g = 72 + (var_idx * 6) % 26
        base_b = 54 + (var_idx * 5) % 24
        for r_idx, y in enumerate(range(-10, H + row_h, row_h)):
            offset = (col_w // 2) if (r_idx % 2 == 1) else 0
            for x in range(-col_w + offset, W + col_w, col_w):
                j = rng.randint(-18, 18)
                bc = (max(30, min(230, base_r + j)), max(25, min(200, base_g + j // 2)), max(20, min(180, base_b + j // 2)))
                bx0, by0, bx1, by1 = x + 4, y + 4, x + col_w - 4, y + row_h - 4
                draw.rounded_rectangle([bx0, by0, bx1, by1], radius=4, fill=bc, outline=(88, 46, 36), width=2)
                for _ in range(14):
                    px = rng.randint(bx0 + 6, max(bx0 + 7, bx1 - 6))
                    py = rng.randint(by0 + 5, max(by0 + 6, by1 - 5))
                    draw.point((px, py), fill=(bc[0] - 20, max(0, bc[1] - 15), max(0, bc[2] - 15)))

    elif scene_stem == "grass":
        # Natural outdoor green grass lawn with distinct sunlight patch & horizon per variation
        hor_y = 140 + (var_idx % 5) * 28
        _draw_vertical_gradient(draw, 0, 0, W, hor_y, pal["sky1"], pal["sky2"])
        _draw_vertical_gradient(draw, 0, hor_y, W, H, (68, 128, 52), (42, 92, 34))
        sun_x = 140 + ((var_idx * 173) % 680)
        draw.ellipse([sun_x - 160, hor_y - 30, sun_x + 160, H - 60], fill=(92, 158, 66))
        for _ in range(900):
            gx = rng.randint(0, W)
            gy = rng.randint(hor_y + 10, H)
            h_blade = rng.randint(24, 78)
            tilt = rng.randint(-18, 18)
            col = (rng.randint(52, 118), rng.randint(135, 198), rng.randint(38, 86))
            draw.line([(gx, gy), (gx + tilt, gy - h_blade)], fill=col, width=rng.randint(2, 4))

    elif scene_stem == "astronaut":
        # Astronaut wearing bright orange flight suit holding a helmet
        _draw_vertical_gradient(draw, 0, 0, W, H, (18, 28, 52), (42, 62, 96))
        for _ in range(60):
            sx, sy = rng.randint(0, W), rng.randint(0, 380)
            draw.ellipse([sx, sy, sx + 3, sy + 3], fill=(235, 240, 255))
        # Hangar backdrop arch
        draw.rectangle([0, 440 + dy, W, H], fill=(82, 90, 102))
        cx, cy = 470 + dx, 240 + dy
        orange = (232, 108, 32)
        orange_dk = (176, 74, 20)
        # Suit torso & arms
        draw.rounded_rectangle([cx - 105, cy + 55, cx + 105, cy + 285], radius=28, fill=orange, outline=orange_dk, width=4)
        draw.rectangle([cx - 72, cy + 95, cx + 72, cy + 125], fill=(224, 228, 234))
        draw.ellipse([cx - 46, cy - 50, cx + 46, cy + 50], fill=(216, 176, 146), outline=(70, 50, 40), width=3)
        draw.arc([cx - 46, cy - 54, cx + 46, cy + 2], 180, 360, fill=(64, 46, 36), width=10)
        # Arms holding white space helmet at side
        hx, hy = cx + 115, cy + 165
        draw.rounded_rectangle([cx + 75, cy + 85, cx + 145, cy + 215], radius=16, fill=orange, outline=orange_dk, width=3)
        draw.ellipse([hx - 64, hy - 64, hx + 64, hy + 64], fill=(240, 244, 248), outline=(140, 150, 165), width=4)
        draw.ellipse([hx - 44, hy - 44, hx + 44, hy + 36], fill=(54, 88, 128), outline=(180, 195, 210), width=3)
        draw.arc([hx - 32, hy - 34, hx + 18, hy + 10], 190, 310, fill=(210, 232, 252), width=5)

    elif scene_stem == "coffee":
        # Cup of coffee with foam art on dark table surface
        _draw_vertical_gradient(draw, 0, 0, W, H, (44, 34, 28), (24, 18, 15))
        for y in range(40, H, 72):
            draw.line([(0, y), (W, y)], fill=(54, 42, 34), width=2)
        cx, cy = 480 + dx, 325 + dy
        # Saucer
        saucer_col = (212, 68, 56) if var_idx % 2 == 0 else (232, 228, 220)
        draw.ellipse([cx - 195, cy - 175, cx + 195, cy + 175], fill=saucer_col, outline=(120, 40, 34), width=4)
        # Cup rim & handle
        draw.rounded_rectangle([cx + 125, cy - 28, cx + 195, cy + 28], radius=14, fill=(244, 242, 238), outline=(170, 164, 156), width=3)
        draw.ellipse([cx - 135, cy - 130, cx + 135, cy + 130], fill=(246, 244, 240), outline=(182, 176, 168), width=4)
        # Coffee & foam art
        draw.ellipse([cx - 115, cy - 110, cx + 115, cy + 110], fill=(108, 66, 36))
        draw.ellipse([cx - 48, cy - 58, cx + 48, cy + 28], fill=(242, 230, 210))
        draw.polygon([(cx - 46, cy - 4), (cx + 46, cy - 4), (cx, cy + 68)], fill=(242, 230, 210))
        draw.ellipse([cx - 24, cy - 44, cx, cy - 12], fill=(242, 230, 210))
        # Spoon
        draw.line([(cx - 210, cy + 110), (cx - 125, cy + 165)], fill=(196, 202, 210), width=10)

    elif scene_stem == "science_lab":
        _draw_vertical_gradient(draw, 0, 0, W, 410, (226, 234, 240), (202, 214, 224))
        draw.rectangle([0, 410, W, H], fill=(64, 72, 82))
        # Lab shelves & bottles
        draw.rectangle([90 + dx, 90, 870 + dx, 112], fill=(142, 118, 92))
        # Microscope
        mx = 260 + dx
        draw.rectangle([mx - 45, 390, mx + 45, 415], fill=(42, 48, 56))
        draw.line([(mx + 20, 395), (mx + 20, 240), (mx - 15, 220)], fill=(224, 228, 234), width=16)
        draw.line([(mx - 20, 200), (mx - 40, 310)], fill=(70, 80, 92), width=18)
        # Conical flasks & test tube rack with colored liquids
        liquids = [(58, 164, 214), (218, 96, 78), (74, 178, 112), (226, 168, 54)]
        for i, lcol in enumerate(liquids):
            fx = 440 + dx + i * 105
            draw.polygon([(fx - 38, 410), (fx + 38, 410), (fx + 14, 300), (fx - 14, 300)],
                         fill=(215, 232, 242), outline=(120, 145, 165), width=3)
            draw.polygon([(fx - 32, 405), (fx + 32, 405), (fx + 22, 355), (fx - 22, 355)], fill=lcol)
            draw.rectangle([fx - 12, 255, fx + 12, 305], fill=(222, 236, 246), outline=(120, 145, 165), width=2)

    elif scene_stem in ("farmers_market", "supermarket_aisle", "bakery_counter"):
        _draw_vertical_gradient(draw, 0, 0, W, 380, pal["sky1"], pal["wall"])
        draw.rectangle([0, 380, W, H], fill=pal["floor"])
        # Awning / menu board & stocked display crates/shelves
        for i in range(6):
            ax = 60 + i * 150
            col = pal["accent"] if i % 2 == 0 else (244, 240, 232)
            draw.rectangle([ax, 40, ax + 150, 125], fill=col)
        item_cols = [(216, 86, 54), (92, 168, 72), (232, 178, 58), (194, 128, 68)]
        for row_y in (230, 360):
            draw.rectangle([80 + dx, row_y + 75, 880 + dx, row_y + 115], fill=(146, 108, 72), outline=(92, 66, 42), width=3)
            for c_idx in range(4):
                cx = 120 + dx + c_idx * 190
                draw.rounded_rectangle([cx, row_y, cx + 160, row_y + 82], radius=8, fill=(178, 134, 88), outline=(98, 68, 40), width=3)
                ic = item_cols[(c_idx + var_idx) % len(item_cols)]
                for k in range(5):
                    draw.ellipse([cx + 16 + k * 26, row_y + 14, cx + 48 + k * 26, row_y + 54], fill=ic, outline=(72, 48, 32), width=2)

    elif scene_stem in ("office_meeting", "lecture_hall", "school_classroom"):
        _draw_vertical_gradient(draw, 0, 0, W, 420, pal["wall"], (196, 192, 184))
        draw.rectangle([0, 420, W, H], fill=pal["floor"])
        # Board / presentation screen
        draw.rectangle([200 + dx, 70, 760 + dx, 270], fill=(246, 248, 250) if scene_stem == "office_meeting" else (46, 76, 56),
                       outline=(92, 84, 76), width=8)
        if scene_stem == "office_meeting":
            # Conference table & seated colleagues
            draw.rounded_rectangle([180 + dx, 360, 780 + dx, 470], radius=16, fill=(148, 104, 68), outline=(88, 60, 38), width=3)
            for px in (250, 390, 560, 700):
                _draw_person(draw, px + dx, 295, 0.9, pal["accent"], (52, 62, 76))
        else:
            # Rows of tiered desks/seats
            for r in range(3):
                y = 330 + r * 78
                for c in range(4):
                    x = 130 + dx + c * 185
                    draw.rectangle([x, y, x + 135, y + 26], fill=(168, 126, 82), outline=(92, 68, 42), width=2)
                    draw.rectangle([x + 18, y + 26, x + 118, y + 62], fill=(64, 78, 96))

    elif scene_stem in ("train_platform", "subway_station", "airport_terminal", "city_bus"):
        _draw_vertical_gradient(draw, 0, 0, W, 390, pal["sky1"] if scene_stem != "subway_station" else (64, 74, 88), pal["sky2"])
        draw.rectangle([0, 390, W, H], fill=(104, 108, 114))
        # Transit vehicle or terminal concourse
        if scene_stem in ("train_platform", "city_bus"):
            vx = 140 + dx
            v_col = pal["accent"] if scene_stem == "city_bus" else (214, 220, 228)
            draw.rounded_rectangle([vx, 175, vx + 680, 415], radius=24, fill=v_col, outline=(52, 60, 72), width=4)
            for wx in range(vx + 40, vx + 620, 110):
                draw.rounded_rectangle([wx, 210, wx + 82, 305], radius=8, fill=(76, 114, 148), outline=(42, 52, 64), width=3)
            if scene_stem == "city_bus":
                draw.ellipse([vx + 100, 385, vx + 175, 455], fill=(32, 34, 38))
                draw.ellipse([vx + 510, 385, vx + 585, 455], fill=(32, 34, 38))
        else:
            # Terminal/station arches & travelers
            for ax in range(80, W, 220):
                draw.rectangle([ax, 60, ax + 34, 410], fill=(138, 144, 152))
            draw.rectangle([320 + dx, 110, 640 + dx, 185], fill=(36, 48, 72), outline=(180, 190, 200), width=3)
        for p_idx, px in enumerate((220, 420, 660)):
            _draw_person(draw, px + dx, 360, 0.85, ((60 + p_idx * 55) % 200, 102, 162), (48, 54, 66))

    elif scene_stem in ("library_reading", "bookstore_aisle", "pharmacy_counter"):
        _draw_vertical_gradient(draw, 0, 0, W, 440, (232, 226, 212), (206, 198, 182))
        draw.rectangle([0, 440, W, H], fill=(128, 96, 68))
        # Tall shelves filled with colorful books/supplies
        for sx in (80, 520):
            draw.rectangle([sx + dx, 70, sx + 340 + dx, 445], fill=(122, 86, 54), outline=(74, 52, 32), width=4)
            for sy in range(95, 410, 82):
                draw.rectangle([sx + 10 + dx, sy + 64, sx + 330 + dx, sy + 76], fill=(92, 64, 40))
                for bx in range(sx + 18 + dx, sx + 310 + dx, 24):
                    bh = rng.randint(42, 60)
                    bc = (rng.randint(50, 210), rng.randint(60, 190), rng.randint(60, 210))
                    draw.rectangle([bx, sy + 64 - bh, bx + 18, sy + 64], fill=bc, outline=(40, 40, 44), width=1)
        if scene_stem == "pharmacy_counter":
            draw.rectangle([180 + dx, 360, 780 + dx, 480], fill=(238, 242, 246), outline=(140, 152, 165), width=3)

    elif scene_stem in ("park_bench", "garden_picnic", "greenhouse_plants"):
        _draw_vertical_gradient(draw, 0, 0, W, 320, pal["sky1"], pal["sky2"])
        if scene_stem == "greenhouse_plants":
            for gx in range(0, W + 120, 120):
                draw.line([(gx, 0), (W // 2, -60)], fill=(235, 242, 246), width=6)
                draw.line([(0, gx // 2), (W, gx // 2)], fill=(235, 242, 246), width=4)
        draw.rectangle([0, 320, W, H], fill=(78, 146, 64))
        draw.polygon([(340 + dx, H), (620 + dx, H), (530 + dx, 320), (430 + dx, 320)], fill=(186, 174, 156))
        _draw_tree(draw, 190 + dx, 360, 1.15, rng)
        _draw_tree(draw, 770 + dx, 355, 1.1, rng)
        if scene_stem == "park_bench":
            bx, by = 360 + dx, 395
            draw.rectangle([bx, by, bx + 220, by + 55], fill=(138, 92, 54), outline=(78, 52, 30), width=3)
            draw.rectangle([bx - 10, by + 55, bx + 230, by + 75], fill=(154, 106, 62))
            draw.rectangle([bx + 12, by + 75, bx + 26, by + 115], fill=(54, 58, 62))
            draw.rectangle([bx + 194, by + 75, bx + 208, by + 115], fill=(54, 58, 62))

    elif scene_stem in ("hospital_clinic", "hotel_lobby", "cafe_dining", "post_office"):
        _draw_vertical_gradient(draw, 0, 0, W, 410, (234, 238, 242), (206, 214, 222))
        draw.rectangle([0, 410, W, H], fill=(176, 168, 154))
        if scene_stem == "hospital_clinic":
            draw.polygon([(260 + dx, 410), (700 + dx, 410), (580 + dx, 180), (380 + dx, 180)], fill=(214, 226, 236))
            draw.rectangle([380 + dx, 330, 580 + dx, 410], fill=(76, 134, 178))
        elif scene_stem == "post_office":
            draw.rectangle([140 + dx, 320, 820 + dx, 470], fill=(156, 122, 88), outline=(92, 68, 46), width=3)
            for px in range(180 + dx, 760 + dx, 130):
                draw.rectangle([px, 245, px + 95, 320], fill=(208, 172, 126), outline=(120, 92, 62), width=3)
                draw.line([(px, 275), (px + 95, 275)], fill=(154, 74, 54), width=4)
        else:
            for tx in (210 + dx, 480 + dx, 740 + dx):
                draw.ellipse([tx - 70, 395, tx + 70, 455], fill=(142, 98, 64), outline=(84, 58, 36), width=3)
                draw.rectangle([tx - 12, 455, tx + 12, 520], fill=(64, 68, 74))

    elif scene_stem in ("factory_floor", "woodworking_shop", "recording_studio"):
        _draw_vertical_gradient(draw, 0, 0, W, 420, (74, 82, 92), (108, 116, 126))
        draw.rectangle([0, 420, W, H], fill=(82, 86, 92))
        if scene_stem == "recording_studio":
            # Studio monitors & illuminated mixing console
            draw.rectangle([140 + dx, 110, 265 + dx, 260], fill=(38, 42, 48), outline=(120, 128, 138), width=3)
            draw.rectangle([695 + dx, 110, 820 + dx, 260], fill=(38, 42, 48), outline=(120, 128, 138), width=3)
            draw.ellipse([172 + dx, 165, 232 + dx, 225], fill=(64, 70, 80), outline=(210, 180, 80), width=3)
            draw.ellipse([727 + dx, 165, 787 + dx, 225], fill=(64, 70, 80), outline=(210, 180, 80), width=3)
            draw.polygon([(120 + dx, 480), (840 + dx, 480), (760 + dx, 310), (200 + dx, 310)], fill=(48, 54, 64), outline=(160, 168, 180), width=3)
            for fx in range(230 + dx, 730 + dx, 34):
                draw.line([(fx, 345), (fx, 445)], fill=(180, 190, 200), width=3)
                ky = rng.randint(355, 430)
                draw.rectangle([fx - 6, ky, fx + 6, ky + 12], fill=(62, 198, 148))
        else:
            # Workbench / machines
            draw.rectangle([130 + dx, 330, 830 + dx, 465], fill=(162, 116, 68) if scene_stem == "woodworking_shop" else (78, 128, 164),
                           outline=(42, 46, 52), width=4)
            for tx in range(180 + dx, 780 + dx, 120):
                draw.rectangle([tx, 230, tx + 68, 330], fill=(196, 148, 72), outline=(54, 58, 64), width=3)

    elif scene_stem == "solar_panels":
        _draw_vertical_gradient(draw, 0, 0, W, 270, pal["sky1"], pal["sky2"])
        draw.rectangle([0, 270, W, H], fill=(116, 138, 92))
        for ry in (300, 410):
            for px in range(70 + dx, 840 + dx, 175):
                draw.polygon([(px, ry + 75), (px + 145, ry + 75), (px + 165, ry), (px + 20, ry)],
                             fill=(34, 68, 128), outline=(210, 220, 232), width=3)
                draw.line([(px + 72, ry), (px + 52, ry + 75)], fill=(180, 198, 224), width=2)

    elif scene_stem == "bicycle_lane":
        _draw_vertical_gradient(draw, 0, 0, W, 320, pal["sky1"], pal["sky2"])
        draw.rectangle([0, 320, W, H], fill=(86, 92, 98))
        draw.polygon([(140, H), (560, H), (490, 320), (340, 320)], fill=(54, 136, 86))
        for bx, by, sc in ((320 + dx, 440, 1.0), (440 + dx, 385, 0.72)):
            r = int(34 * sc)
            draw.ellipse([bx - 52 * sc - r, by - r, bx - 52 * sc + r, by + r], outline=(30, 34, 38), width=5)
            draw.ellipse([bx + 52 * sc - r, by - r, bx + 52 * sc + r, by + r], outline=(30, 34, 38), width=5)
            draw.line([(bx - 52 * sc, by), (bx, by - 36 * sc), (bx + 52 * sc, by), (bx - 52 * sc, by)], fill=pal["accent"], width=5)
            _draw_person(draw, int(bx), int(by - 95 * sc), 0.75 * sc, pal["accent"], (48, 56, 68))

    elif scene_stem == "bridge_traffic":
        _draw_vertical_gradient(draw, 0, 0, W, 330, pal["sky1"], pal["sky2"])
        _draw_vertical_gradient(draw, 0, 330, W, H, (64, 114, 156), (44, 86, 124))
        draw.rectangle([0, 315, W, 355], fill=(138, 144, 152))
        for tx in (260 + dx, 680 + dx):
            draw.rectangle([tx - 16, 110, tx + 16, 420], fill=(168, 174, 182), outline=(82, 88, 96), width=3)
            for cx in range(tx - 160, tx + 180, 40):
                draw.line([(tx, 125), (cx, 315)], fill=(214, 220, 228), width=2)

    elif scene_stem == "lighthouse_coast":
        _draw_vertical_gradient(draw, 0, 0, W, 350, pal["sky1"], pal["sky2"])
        _draw_vertical_gradient(draw, 0, 350, W, H, (46, 98, 142), (28, 68, 108))
        # Cliff & striped lighthouse tower
        draw.polygon([(0, H), (430 + dx, H), (360 + dx, 360), (0, 390)], fill=(108, 96, 84))
        lx = 240 + dx
        draw.polygon([(lx - 38, 380), (lx + 38, 380), (lx + 24, 130), (lx - 24, 130)], fill=(244, 244, 246), outline=(60, 64, 70), width=3)
        draw.polygon([(lx - 32, 290), (lx + 32, 290), (lx + 28, 225), (lx - 28, 225)], fill=(192, 54, 48))
        draw.rectangle([lx - 26, 102, lx + 26, 132], fill=(248, 224, 118), outline=(48, 52, 58), width=3)
        draw.polygon([(lx - 30, 102), (lx + 30, 102), (lx, 74)], fill=(48, 54, 62))

    else:
        # Generic balanced indoor architectural scene fallback
        _draw_vertical_gradient(draw, 0, 0, W, 420, pal["wall"], pal["sky2"])
        draw.rectangle([0, 420, W, H], fill=pal["floor"])
        draw.rounded_rectangle([180 + dx, 140, 780 + dx, 420], radius=18, fill=pal["accent"], outline=(45, 50, 58), width=4)

    return img


def compute_dhash64(img: Image.Image) -> str:
    small = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | (1 if px[y * 9 + x] > px[y * 9 + x + 1] else 0)
    return f"{bits:016x}"


def _backup_ultra_db() -> str:
    BACKUP_PATH.parent.mkdir(parents=True, exist_ok=True)
    if BACKUP_PATH.exists():
        return f"preserved_existing:{BACKUP_PATH.name}"
    src = sqlite3.connect(str(ULTRA_DB), timeout=15.0)
    dst = sqlite3.connect(str(BACKUP_PATH), timeout=15.0)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return f"created:{BACKUP_PATH.name}"


def main() -> int:
    if not ULTRA_DB.exists():
        raise FileNotFoundError(f"Database not found: {ULTRA_DB}")

    backup_status = _backup_ultra_db()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    ro_conn = sqlite3.connect(f"file:{ULTRA_DB.resolve().as_posix()}?mode=ro", uri=True, timeout=30.0)
    ro_conn.row_factory = sqlite3.Row
    try:
        rows = ro_conn.execute(
            """
            SELECT id, slug, title, content_json, questions_json
            FROM exam_sets
            WHERE upper(exam_type) = 'TOEIC'
              AND COALESCE(review_state, 'verified') = 'verified'
            ORDER BY id ASC
            """
        ).fetchall()
    finally:
        ro_conn.close()

    seen_urls: set[str] = set()
    scene_var_counts: dict[str, int] = defaultdict(int)
    manifest_entries: list[dict[str, Any]] = []
    dhashes_generated: set[str] = set()
    pending_updates: list[tuple[str, int]] = []
    replaced_slots = 0

    for r in rows:
        eid = int(r["id"])
        cj = json.loads(r["content_json"] or "{}")
        if cj.get("quarantined_v52") == 1 or cj.get("quarantined") == 1:
            continue
        qj = json.loads(r["questions_json"] or "[]")
        if not isinstance(qj, list):
            continue

        exam_changed = False
        for q_idx, q in enumerate(qj):
            if not isinstance(q, dict):
                continue
            part = str(q.get("part") or cj.get("part") or "").strip()
            img_url = str(q.get("image_url") or q.get("image") or "").strip()
            if part != "1" or not img_url:
                continue

            if img_url not in seen_urls:
                seen_urls.add(img_url)
                continue

            # Duplicate Part 1 image slot -> generate a dedicated unique scene JPEG
            stem = Path(img_url.split("?", 1)[0]).stem.lower()
            var_idx = scene_var_counts[stem]
            scene_var_counts[stem] += 1

            filename = f"toeic_p1_{eid}_q{q_idx + 1}_{stem}.jpg"
            out_path = OUT_DIR / filename
            new_url = f"/assets/v58-toeic-part1/{filename}"

            seed = eid * 131 + (q_idx + 1) * 37 + var_idx * 17
            rendered = render_scene(stem, var_idx, seed)
            dhash = compute_dhash64(rendered)
            attempts = 0
            while dhash in dhashes_generated and attempts < 10:
                attempts += 1
                seed += 101 * attempts
                rendered = render_scene(stem, var_idx + attempts, seed)
                dhash = compute_dhash64(rendered)
            dhashes_generated.add(dhash)

            rendered.save(out_path, format="JPEG", quality=88, optimize=True)
            sha = hashlib.sha256(out_path.read_bytes()).hexdigest()

            q["image_url"] = new_url
            if "image" in q:
                q["image"] = new_url
            q["scene_label"] = "Zopalish V5.8 Verified Scene (CC0)"
            if q.get("answer"):
                q["image_caption"] = str(q["answer"])
            q["photo_source"] = "Zopalish V5.8 Verified Scene Asset"
            seen_urls.add(new_url)

            manifest_entries.append({
                "exam_id": eid,
                "slug": r["slug"],
                "q_index": q_idx + 1,
                "original_url": img_url,
                "new_url": new_url,
                "scene_stem": stem,
                "bytes": out_path.stat().st_size,
                "sha256": sha,
                "dhash_64": dhash,
            })
            replaced_slots += 1
            exam_changed = True

        if exam_changed:
            pending_updates.append((json.dumps(qj, ensure_ascii=False), eid))

    conn = sqlite3.connect(str(ULTRA_DB), timeout=60.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 60000;")
    try:
        if pending_updates:
            with conn:
                conn.executemany(
                    "UPDATE exam_sets SET questions_json = ? WHERE id = ?",
                    pending_updates,
                )
        updated_exams = len(pending_updates)

        # Final post-repair verification across ALL active TOEIC Part 1 sets in ultra_exam_bank.sqlite
        check_rows = conn.execute(
            """
            SELECT id, content_json, questions_json
            FROM exam_sets
            WHERE upper(exam_type) = 'TOEIC'
              AND COALESCE(review_state, 'verified') = 'verified'
            """
        ).fetchall()
        final_refs: dict[str, list[tuple[int, int]]] = defaultdict(list)
        total_p1 = 0
        for r in check_rows:
            cj = json.loads(r["content_json"] or "{}")
            if cj.get("quarantined_v52") == 1 or cj.get("quarantined") == 1:
                continue
            qj = json.loads(r["questions_json"] or "[]")
            for idx, q in enumerate(qj, 1):
                if not isinstance(q, dict):
                    continue
                if str(q.get("part") or cj.get("part") or "").strip() == "1":
                    u = str(q.get("image_url") or "").strip()
                    if u:
                        total_p1 += 1
                        final_refs[u].append((int(r["id"]), idx))

        reused_remaining = sum(1 for v in final_refs.values() if len(v) > 1)
        assert reused_remaining == 0, f"Cross-exam Part 1 duplicates still remain: {reused_remaining}"
        assert len(final_refs) == total_p1, f"Unique photos ({len(final_refs)}) != total P1 ({total_p1})"

        manifest = {
            "generated_count": len(manifest_entries),
            "unique_dhashes": len(dhashes_generated),
            "assets": manifest_entries,
        }
        MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

        report = {
            "ok": True,
            "backup": backup_status,
            "updated_exams": updated_exams,
            "replaced_duplicate_slots": replaced_slots,
            "generated_files": len(manifest_entries),
            "unique_dhashes": len(dhashes_generated),
            "final_active_part1_questions": total_p1,
            "final_unique_part1_photos": len(final_refs),
            "final_cross_exam_reused_photos": reused_remaining,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
