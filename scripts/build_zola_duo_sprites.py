"""Slice, border-flood-fill alpha-matte, decontaminate & align all 12 Duolingo-grade Chibi Saola sprites."""
from __future__ import annotations

import shutil
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(r"E:\Zopalish_ULTRA")
SRC_A = Path(r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\saola_chibi_sprite_sheet_3x2_v2_1796802336694.jpg")
SRC_B = Path(r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\saola_chibi_spritesheet_6poses_v2_1796802352522.jpg")

ARCHIVE_DIR = ROOT / "art" / "zola-studio" / "source"
QA_PATH = ROOT / "art" / "zola-studio" / "qa" / "zola_duo_sprites_alpha_check.png"
OUT_DIR = ROOT / "frontend_next" / "public" / "assets" / "zola" / "duo"

SHEET_A_NAMES = [
    ["idle", "blink", "wave"],
    ["dance", "read", "sleep"],
]
SHEET_B_NAMES = [
    ["playball", "listen", "think"],
    ["encourage", "talk", "star"],
]

# Consistent height/baseline rules so idle <-> blink <-> talk swap with zero jitter
TARGET_CANVAS = 512
GROUND_BASELINE_Y = 484
STAND_POSES = {"idle", "blink", "talk", "wave", "listen", "think", "encourage"}
ACTION_CONFIG = {
    "sleep": {"target_h": 270, "bottom": 484},
    "read": {"target_h": 410, "bottom": 484},
    "playball": {"target_h": 415, "bottom": 484},
    "dance": {"target_h": 420, "bottom": 470},
    "star": {"target_h": 420, "bottom": 470},
}


def find_grid_splits(rgb: np.ndarray, expected_cols: int = 3, expected_rows: int = 2) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Locate pure-white gutter rows/cols cleanly between cells so zero horns/paws clip."""
    h, w, _ = rgb.shape
    non_white = (rgb.min(axis=2) < 238)

    def split_axis(occupancy: np.ndarray, count: int, total_len: int) -> list[tuple[int, int]]:
        bounds: list[tuple[int, int]] = []
        step = total_len / count
        prev_cut = 0
        for i in range(1, count):
            center = int(round(i * step))
            lo = max(prev_cut + 20, center - int(step * 0.22))
            hi = min(total_len - 20, center + int(step * 0.22))
            window = occupancy[lo:hi]
            # Pick center of cleanest empty white gutter in window
            min_val = int(window.min())
            candidates = np.where(window <= min_val + 1)[0]
            cut = int(lo + np.median(candidates)) if len(candidates) else center
            bounds.append((prev_cut, cut))
            prev_cut = cut
        bounds.append((prev_cut, total_len))
        return bounds

    row_occ = non_white.sum(axis=1)
    row_ranges = split_axis(row_occ, expected_rows, h)
    # Use overall column occupancy per row or global
    col_occ = non_white.sum(axis=0)
    col_ranges = split_axis(col_occ, expected_cols, w)
    return col_ranges, row_ranges


def border_flood_remove_white(cell_rgb: np.ndarray) -> Image.Image:
    """Remove exterior white background via border-seeded BFS + RGB white-halo decontamination."""
    h, w, _ = cell_rgb.shape
    r = cell_rgb[:, :, 0].astype(np.int16)
    g = cell_rgb[:, :, 1].astype(np.int16)
    b = cell_rgb[:, :, 2].astype(np.int16)

    min_c = np.minimum(np.minimum(r, g), b)
    max_c = np.maximum(np.maximum(r, g), b)
    chroma = max_c - min_c
    lum = (r + g + b) / 3.0

    # Candidate exterior background: bright near-white with low saturation
    is_bg_cand = (min_c >= 224) & (chroma <= 28)

    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()

    # Seed strictly from outer 1px frame
    for x in range(w):
        for y in (0, h - 1):
            if is_bg_cand[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    for y in range(1, h - 1):
        for x in (0, w - 1):
            if is_bg_cand[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    alpha = np.where(visited, 0.0, 255.0).astype(np.float32)

    # Identify 1..2px transition fringe touching exterior background and soften + decontaminate white bleed
    bg_float = visited.astype(np.float32)
    dilated_1 = np.zeros_like(visited)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            shifted = np.roll(np.roll(visited, dy, axis=0), dx, axis=1)
            dilated_1 |= shifted
    fringe_1 = dilated_1 & (~visited)

    dilated_2 = np.zeros_like(visited)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            shifted = np.roll(np.roll(dilated_1, dy, axis=0), dx, axis=1)
            dilated_2 |= shifted
    fringe_2 = dilated_2 & (~dilated_1)

    rgb_out = cell_rgb.astype(np.float32).copy()

    # Smooth feather on brightest near-white outer fringe pixels so dark ink outline looks razor clean
    bright_fringe_1 = fringe_1 & (lum > 185) & (chroma < 38)
    edge_opacity_1 = np.clip((252.0 - lum) / 72.0, 0.12, 0.92)
    alpha[bright_fringe_1] = edge_opacity_1[bright_fringe_1] * 255.0

    bright_fringe_2 = fringe_2 & (lum > 228) & (chroma < 28)
    edge_opacity_2 = np.clip((254.0 - lum) / 48.0, 0.45, 0.98)
    alpha[bright_fringe_2] = edge_opacity_2[bright_fringe_2] * 255.0

    # Decontaminate semi-transparent fringe pixels (remove pre-multiplied #FFFFFF backdrop spill)
    a_norm = alpha / 255.0
    semi = (a_norm > 0.04) & (a_norm < 0.98)
    for c in range(3):
        ch = rgb_out[:, :, c]
        decontam = (ch - (1.0 - a_norm) * 255.0) / np.maximum(a_norm, 0.18)
        ch[semi] = np.clip(decontam[semi], 0.0, 255.0)

    # Zero out RGB in fully transparent background for clean compression
    rgb_out[alpha < 1.0] = 0.0
    rgba = np.dstack([rgb_out.astype(np.uint8), np.clip(alpha, 0, 255).astype(np.uint8)])
    return Image.fromarray(rgba, mode="RGBA")


def align_on_square(cutout: Image.Image, pose_name: str, ref_box: dict[str, int] | None = None) -> tuple[Image.Image, dict[str, int]]:
    """Trim tiny noise & align consistently onto 512x512 RGBA canvas."""
    arr = np.array(cutout)
    # Strip tiny stray specs with alpha < 16 when finding tight bounding box
    mask = arr[:, :, 3] >= 24
    ys, xs = np.where(mask)
    if len(ys) == 0:
        raise RuntimeError(f"Empty cutout for {pose_name}")
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    tight = cutout.crop((x0, y0, x1, y1))

    tw, th = tight.size
    if pose_name in STAND_POSES:
        target_h = 430
        bottom = GROUND_BASELINE_Y
    else:
        cfg = ACTION_CONFIG[pose_name]
        target_h = cfg["target_h"]
        bottom = cfg["bottom"]

    scale = min(target_h / th, 444.0 / tw)
    nw = max(1, int(round(tw * scale)))
    nh = max(1, int(round(th * scale)))
    resized = tight.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (TARGET_CANVAS, TARGET_CANVAS), (0, 0, 0, 0))
    px = (TARGET_CANVAS - nw) // 2
    py = max(12, bottom - nh)
    canvas.alpha_composite(resized, (px, py))
    return canvas, {"w": nw, "h": nh, "x": px, "y": py}


def main() -> int:
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_PATH.parent.mkdir(parents=True, exist_ok=True)

    shutil.copy2(SRC_A, ARCHIVE_DIR / "zola_duo_sheet_a.jpg")
    shutil.copy2(SRC_B, ARCHIVE_DIR / "zola_duo_sheet_b.jpg")

    all_tiles: list[tuple[str, Image.Image]] = []

    for sheet_path, grid_names in [(SRC_A, SHEET_A_NAMES), (SRC_B, SHEET_B_NAMES)]:
        im = Image.open(sheet_path).convert("RGB")
        rgb = np.array(im)
        col_ranges, row_ranges = find_grid_splits(rgb, expected_cols=3, expected_rows=2)
        for r_idx, (y0, y1) in enumerate(row_ranges):
            for c_idx, (x0, x1) in enumerate(col_ranges):
                pose_name = grid_names[r_idx][c_idx]
                cell = rgb[y0:y1, x0:x1]
                cut = border_flood_remove_white(cell)
                aligned, box = align_on_square(cut, pose_name)
                webp_out = OUT_DIR / f"zola_duo_{pose_name}.webp"
                aligned.save(webp_out, "WEBP", quality=92, method=6)
                all_tiles.append((pose_name, aligned))
                print(f"Exported {pose_name:10s} -> {webp_out.name} ({webp_out.stat().st_size} B) box={box}")

    # Render dark-emerald checkerboard QA proof sheet (4x3 grid of 256x256)
    tile_sz = 256
    qa = Image.new("RGB", (tile_sz * 4, tile_sz * 3), (12, 42, 34))
    draw = ImageDraw.Draw(qa)
    for gy in range(0, qa.height, 24):
        for gx in range(0, qa.width, 24):
            if ((gx // 24) + (gy // 24)) % 2 == 0:
                draw.rectangle([gx, gy, gx + 23, gy + 23], fill=(18, 60, 48))

    for idx, (pose_name, aligned) in enumerate(all_tiles):
        r, c = divmod(idx, 4)
        thumb = aligned.resize((tile_sz, tile_sz), Image.Resampling.LANCZOS)
        qa.paste(thumb, (c * tile_sz, r * tile_sz), thumb)
        draw.text((c * tile_sz + 10, r * tile_sz + 8), pose_name.upper(), fill=(209, 250, 229))

    qa.save(QA_PATH, "PNG")
    print(f"QA checkerboard saved -> {QA_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
