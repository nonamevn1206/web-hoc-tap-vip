"""Slice, border-flood-fill alpha-matte, baseline-stabilize & pack all 7 Nano Banana 6-frame cel sheets into 2304x384 WebP strips."""
from __future__ import annotations

import shutil
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = Path(r"E:\Zopalish_ULTRA")
BRAIN = Path(r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f")

SHEETS = {
    "idle": BRAIN / "saola_idle_spritesheet_final_1796808983130.jpg",
    "dance": BRAIN / "saola_celebration_jump_spritesheet_v2_1796808937916.jpg",
    "wave": BRAIN / "saola_wave_hello_spritesheet_v3_1796808960710.jpg",
    "read": BRAIN / "saola_storybook_reading_spritesheet_clean_1796808950324.jpg",
    "listen": BRAIN / "saola_music_spritesheet_final_1796808996799.jpg",
    "playball": BRAIN / "saola_playball_spritesheet_v2_1796808965937.jpg",
    "sleep": BRAIN / "saola_sleeping_spritesheet_v2_1796808964761.jpg",
}

ARCHIVE_DIR = ROOT / "art" / "zola-studio" / "source"
CEL_OUT_DIR = ROOT / "frontend_next" / "public" / "assets" / "zola" / "cel"
OBSOLETE_RIG_DIR = ROOT / "frontend_next" / "public" / "assets" / "zola" / "rig"
OBSOLETE_MANIFEST = ROOT / "frontend_next" / "src" / "lib" / "zolaRigManifest.ts"
QA_CHECK_PNG = ROOT / "art" / "zola-studio" / "qa" / "zola_cel_strips_check.png"

FRAME_W = 384
FRAME_H = 384
GROUND_Y = 360

ACTION_CFG = {
    "idle": {"target_h": 334, "preserve_jump_arc": False},
    "dance": {"target_h": 318, "preserve_jump_arc": True},
    "wave": {"target_h": 334, "preserve_jump_arc": False},
    "read": {"target_h": 324, "preserve_jump_arc": False},
    "listen": {"target_h": 334, "preserve_jump_arc": False},
    "playball": {"target_h": 332, "preserve_jump_arc": True},
    "sleep": {"target_h": 218, "preserve_jump_arc": False},
}


def find_grid_splits(rgb: np.ndarray, expected_cols: int = 3, expected_rows: int = 2) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Locate pure-white gutter rows/cols cleanly between frames so zero horns/paws clip."""
    h, w, _ = rgb.shape
    non_white = rgb.min(axis=2) < 236

    def split_axis(occupancy: np.ndarray, count: int, total_len: int) -> list[tuple[int, int]]:
        bounds: list[tuple[int, int]] = []
        step = total_len / count
        prev_cut = 0
        for i in range(1, count):
            center = int(round(i * step))
            lo = max(prev_cut + 20, center - int(step * 0.24))
            hi = min(total_len - 20, center + int(step * 0.24))
            window = occupancy[lo:hi]
            min_val = int(window.min())
            candidates = np.where(window <= min_val + 2)[0]
            cut = int(lo + np.median(candidates)) if len(candidates) else center
            bounds.append((prev_cut, cut))
            prev_cut = cut
        bounds.append((prev_cut, total_len))
        return bounds

    row_ranges = split_axis(non_white.sum(axis=1), expected_rows, h)
    col_ranges = split_axis(non_white.sum(axis=0), expected_cols, w)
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

    is_bg_cand = (min_c >= 224) & (chroma <= 28)
    visited = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()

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
    dilated_1 = ndimage.binary_dilation(visited, structure=np.ones((3, 3)))
    fringe_1 = dilated_1 & (~visited)
    dilated_2 = ndimage.binary_dilation(dilated_1, structure=np.ones((3, 3)))
    fringe_2 = dilated_2 & (~dilated_1)

    rgb_out = cell_rgb.astype(np.float32).copy()
    bright_1 = fringe_1 & (lum > 185) & (chroma < 38)
    alpha[bright_1] = np.clip((252.0 - lum[bright_1]) / 72.0, 0.12, 0.92) * 255.0
    bright_2 = fringe_2 & (lum > 228) & (chroma < 28)
    alpha[bright_2] = np.clip((254.0 - lum[bright_2]) / 48.0, 0.45, 0.98) * 255.0

    a_norm = alpha / 255.0
    semi = (a_norm > 0.04) & (a_norm < 0.98)
    for c in range(3):
        ch = rgb_out[:, :, c]
        decontam = (ch - (1.0 - a_norm) * 255.0) / np.maximum(a_norm, 0.18)
        ch[semi] = np.clip(decontam[semi], 0.0, 255.0)

    rgb_out[alpha < 1.0] = 0.0
    rgba = np.dstack([rgb_out.astype(np.uint8), np.clip(alpha, 0, 255).astype(np.uint8)])
    return Image.fromarray(rgba, mode="RGBA")


def main() -> int:
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    CEL_OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_CHECK_PNG.parent.mkdir(parents=True, exist_ok=True)

    # Remove obsolete scissor-sliced Live2D rig files & TS manifest cleanly
    if OBSOLETE_RIG_DIR.exists():
        shutil.rmtree(OBSOLETE_RIG_DIR)
        print("Removed obsolete rig dir ->", OBSOLETE_RIG_DIR)
    if OBSOLETE_MANIFEST.exists():
        OBSOLETE_MANIFEST.unlink()
        print("Removed obsolete manifest ->", OBSOLETE_MANIFEST)

    qa_rows: list[tuple[str, list[Image.Image]]] = []

    for action, src_path in SHEETS.items():
        if not src_path.is_file():
            raise FileNotFoundError(f"Missing generated sheet for {action}: {src_path}")
        shutil.copy2(src_path, ARCHIVE_DIR / f"zola_cel_{action}.jpg")

        rgb = np.array(Image.open(src_path).convert("RGB"))
        col_ranges, row_ranges = find_grid_splits(rgb, expected_cols=3, expected_rows=2)

        raw_frames: list[tuple[Image.Image, int, int, float]] = []
        for r_idx, (y0, y1) in enumerate(row_ranges):
            cell_h = y1 - y0
            for c_idx, (x0, x1) in enumerate(col_ranges):
                cut = border_flood_remove_white(rgb[y0:y1, x0:x1])
                arr = np.array(cut)
                ys, xs = np.where(arr[:, :, 3] >= 24)
                if len(ys) == 0:
                    raise RuntimeError(f"Empty frame in {action} r={r_idx} c={c_idx}")
                fy0, fy1 = int(ys.min()), int(ys.max()) + 1
                fx0, fx1 = int(xs.min()), int(xs.max()) + 1
                tight = cut.crop((fx0, fy0, fx1, fy1))
                # Relative distance above row bottom edge so jumping arcs stay real
                rel_bottom_norm = (cell_h - fy1) / max(1.0, float(cell_h))
                raw_frames.append((tight, tight.width, tight.height, rel_bottom_norm))

        cfg = ACTION_CFG[action]
        median_h = float(np.median([h for _, _, h, _ in raw_frames]))
        max_w = float(max(w for _, w, _, _ in raw_frames))
        scale = min(cfg["target_h"] / median_h, 356.0 / max_w)

        strip = Image.new("RGBA", (FRAME_W * 6, FRAME_H), (0, 0, 0, 0))
        frame_imgs: list[Image.Image] = []
        min_rel_bottom = min(rb for _, _, _, rb in raw_frames)

        for f_idx, (tight, tw, th, rel_b) in enumerate(raw_frames):
            nw = max(1, int(round(tw * scale)))
            nh = max(1, int(round(th * scale)))
            # Safety cap so tall frames never exceed 368px height
            if nh > FRAME_H - 18:
                s2 = (FRAME_H - 18) / nh
                nw = max(1, int(round(nw * s2)))
                nh = max(1, int(round(nh * s2)))
            resized = tight.resize((nw, nh), Image.Resampling.LANCZOS)

            lift_px = 0
            if cfg["preserve_jump_arc"]:
                lift_px = int(round(max(0.0, (rel_b - min_rel_bottom)) * 220.0))
                lift_px = min(lift_px, max(0, GROUND_Y - nh - 8))

            px = f_idx * FRAME_W + (FRAME_W - nw) // 2
            py = max(8, GROUND_Y - lift_px - nh)
            strip.alpha_composite(resized, (px, py))

            thumb_frame = Image.new("RGBA", (FRAME_W, FRAME_H), (0, 0, 0, 0))
            thumb_frame.alpha_composite(resized, ((FRAME_W - nw) // 2, py))
            frame_imgs.append(thumb_frame)

        out_webp = CEL_OUT_DIR / f"zola_cel_{action}.webp"
        strip.save(out_webp, "WEBP", quality=90, method=6)
        qa_rows.append((action, frame_imgs))
        print(f"Packed cel strip {action:8s} -> {out_webp.name} ({out_webp.stat().st_size} B) scale={scale:.3f}")

    # Render full 7x6 (42 frames!) dark-emerald checkerboard QA proof image
    tile = 192
    qa = Image.new("RGB", (tile * 6, tile * len(qa_rows)), (14, 46, 37))
    qd = ImageDraw.Draw(qa)
    for gy in range(0, qa.height, 24):
        for gx in range(0, qa.width, 24):
            if ((gx // 24) + (gy // 24)) % 2 == 0:
                qd.rectangle([gx, gy, gx + 23, gy + 23], fill=(20, 66, 53))

    for r_idx, (action, frames) in enumerate(qa_rows):
        base_y = r_idx * tile + int(GROUND_Y * (tile / FRAME_H))
        qd.line([(0, base_y), (qa.width, base_y)], fill=(52, 211, 153), width=1)
        for f_idx, fr in enumerate(frames):
            th = fr.resize((tile, tile), Image.Resampling.LANCZOS)
            qa.paste(th, (f_idx * tile, r_idx * tile), th)
        qd.text((8, r_idx * tile + 6), f"{action.upper()} (6f)", fill=(254, 240, 138))

    qa.save(QA_CHECK_PNG, "PNG")
    print("QA 42-frame check saved ->", QA_CHECK_PNG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
