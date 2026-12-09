"""Slice, align facing, RGB-bleed, optical-flow interpolate (24-frame 6x4 grids + 12-frame blink), and pack WebPs."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = Path(r"E:\Zopalish_ULTRA")
BRAIN = Path(r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f")

ARCHIVE_DIR = ROOT / "art" / "zola-studio" / "source"
CEL_OUT_DIR = ROOT / "frontend_next" / "public" / "assets" / "zola" / "cel"
OBSOLETE_RIG_DIR = ROOT / "frontend_next" / "public" / "assets" / "zola" / "rig"
OBSOLETE_MANIFEST = ROOT / "frontend_next" / "src" / "lib" / "zolaRigManifest.ts"
QA_CHECK_PNG = ROOT / "art" / "zola-studio" / "qa" / "zola_cel_24fps_check.png"

BRAIN_SHEETS = {
    "idle": BRAIN / "saola_idle_spritesheet_final_1796808983130.jpg",
    "dance": BRAIN / "saola_celebration_jump_spritesheet_v2_1796808937916.jpg",
    "wave": BRAIN / "saola_wave_hello_spritesheet_v3_1796808960710.jpg",
    "read": BRAIN / "saola_storybook_reading_spritesheet_clean_1796808950324.jpg",
    "listen": BRAIN / "saola_music_spritesheet_final_1796808996799.jpg",
    "playball": BRAIN / "saola_playball_spritesheet_v2_1796808965937.jpg",
    "sleep": BRAIN / "saola_sleeping_spritesheet_v2_1796808964761.jpg",
}

# Mobile WebView GPU texture-safe tile size: 6 cols x 4 rows = 1920x1280 (well under 4096px)
FRAME_W = 320
FRAME_H = 320
GROUND_Y = 300

# All 7 actions unified to 3/4-left facing (`idle` original art faces 3/4-right -> flip_x=True)
ACTION_CFG = {
    "idle": {
        "target_h": 278,
        "preserve_jump_arc": False,
        "flip_x": True,
        "seq": [0, 1, 2, 3, 2, 1],
        "fps_frac": "4",
        "prefix": 2,
        "target_frames": 24,
        "cyclic": True,
        "cols": 6,
        "rows": 4,
    },
    "dance": {
        "target_h": 266,
        "preserve_jump_arc": False,
        "flip_x": False,
        "seq": [0, 1, 2, 3, 2, 1, 0, 5],
        "fps_frac": "3",
        "prefix": 2,
        "target_frames": 24,
        "cyclic": True,
        "cols": 6,
        "rows": 4,
    },
    "wave": {
        "target_h": 278,
        "preserve_jump_arc": False,
        "flip_x": False,
        "seq": [5, 0, 1, 3, 4, 3, 1, 0],
        "fps_frac": "3",
        "prefix": 2,
        "target_frames": 24,
        "cyclic": True,
        "cols": 6,
        "rows": 4,
    },
    "read": {
        "target_h": 270,
        "preserve_jump_arc": False,
        "flip_x": False,
        "seq": [0, 1, 2, 3, 4, 5, 4, 3, 2, 1],
        "fps_frac": "12/5",
        "prefix": 5,
        "target_frames": 24,
        "cyclic": True,
        "cols": 6,
        "rows": 4,
    },
    "listen": {
        "target_h": 278,
        "preserve_jump_arc": False,
        "flip_x": False,
        "seq": [0, 5, 3, 2, 4, 1, 4, 2],
        "fps_frac": "3",
        "prefix": 2,
        "target_frames": 24,
        "cyclic": True,
        "cols": 6,
        "rows": 4,
    },
    "playball": {
        "target_h": 276,
        "preserve_jump_arc": False,
        "flip_x": False,
        "seq": [5, 0, 1, 3, 4, 3, 1, 0],
        "fps_frac": "3",
        "prefix": 2,
        "target_frames": 24,
        "cyclic": True,
        "cols": 6,
        "rows": 4,
    },
    "sleep": {
        "target_h": 184,
        "preserve_jump_arc": False,
        "flip_x": False,
        "seq": [0, 1, 2, 3, 4, 5, 4, 3, 2, 1],
        "fps_frac": "12/5",
        "prefix": 5,
        "target_frames": 24,
        "cyclic": True,
        "cols": 6,
        "rows": 4,
    },
}


def resolve_source_sheet(action: str) -> Path:
    archived = ARCHIVE_DIR / f"zola_cel_{action}.jpg"
    if archived.is_file():
        return archived
    brain_src = BRAIN_SHEETS[action]
    if brain_src.is_file():
        shutil.copy2(brain_src, archived)
        return archived
    raise FileNotFoundError(f"Missing generated sheet for {action}: {archived} / {brain_src}")


def find_grid_splits(
    rgb: np.ndarray, expected_cols: int = 3, expected_rows: int = 2
) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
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


def extract_6_canonical_frames(action: str, cfg: dict) -> list[Image.Image]:
    """Extract, baseline-stabilize, and optionally flip horizontal facing into 6 FRAME_W x FRAME_H RGBA frames."""
    src_path = resolve_source_sheet(action)
    rgb = np.array(Image.open(src_path).convert("RGB"))
    col_ranges, row_ranges = find_grid_splits(rgb, expected_cols=3, expected_rows=2)

    raw_frames: list[tuple[Image.Image, int, int, float]] = []
    for r_idx, (y0, y1) in enumerate(row_ranges):
        cell_h = y1 - y0
        for c_idx, (x0, x1) in enumerate(col_ranges):
            cut = border_flood_remove_white(rgb[y0:y1, x0:x1])
            if cfg.get("flip_x"):
                cut = cut.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            arr = np.array(cut)
            ys, xs = np.where(arr[:, :, 3] >= 24)
            if len(ys) == 0:
                raise RuntimeError(f"Empty frame in {action} r={r_idx} c={c_idx}")
            fy0, fy1 = int(ys.min()), int(ys.max()) + 1
            fx0, fx1 = int(xs.min()), int(xs.max()) + 1
            tight = cut.crop((fx0, fy0, fx1, fy1))
            rel_bottom_norm = (cell_h - fy1) / max(1.0, float(cell_h))
            raw_frames.append((tight, tight.width, tight.height, rel_bottom_norm))

    median_h = float(np.median([h for _, _, h, _ in raw_frames]))
    max_w = float(max(w for _, w, _, _ in raw_frames))
    scale = min(cfg["target_h"] / median_h, (FRAME_W - 24.0) / max_w)
    min_rel_bottom = min(rb for _, _, _, rb in raw_frames)

    frames_out: list[Image.Image] = []
    for tight, tw, th, rel_b in raw_frames:
        nw = max(1, int(round(tw * scale)))
        nh = max(1, int(round(th * scale)))
        if nh > FRAME_H - 16:
            s2 = (FRAME_H - 16) / nh
            nw = max(1, int(round(nw * s2)))
            nh = max(1, int(round(nh * s2)))
        resized = tight.resize((nw, nh), Image.Resampling.LANCZOS)

        lift_px = 0
        if cfg["preserve_jump_arc"]:
            lift_px = int(round(max(0.0, (rel_b - min_rel_bottom)) * 184.0))
            lift_px = min(lift_px, max(0, GROUND_Y - nh - 8))

        canvas = Image.new("RGBA", (FRAME_W, FRAME_H), (0, 0, 0, 0))
        px = (FRAME_W - nw) // 2
        py = max(6, GROUND_Y - lift_px - nh)
        canvas.alpha_composite(resized, (px, py))
        frames_out.append(canvas)

    return frames_out


def bleed_rgb_into_transparent(rgba_img: Image.Image) -> tuple[Image.Image, Image.Image]:
    """Propagate nearest foreground RGB into transparent pixels so optical flow never creates halos."""
    arr = np.array(rgba_img, dtype=np.uint8)
    alpha = arr[:, :, 3]
    opaque_mask = alpha >= 32
    if not opaque_mask.any():
        return Image.fromarray(arr[:, :, :3], mode="RGB"), Image.fromarray(alpha, mode="L")
    _, nearest_idx = ndimage.distance_transform_edt(~opaque_mask, return_indices=True)
    bled_rgb = arr[:, :, :3][nearest_idx[0], nearest_idx[1]]
    return Image.fromarray(bled_rgb, mode="RGB"), Image.fromarray(alpha, mode="L")


def interpolate_sequence_ffmpeg(
    keyframes: list[Image.Image],
    seq_indices: list[int],
    fps_frac: str,
    prefix: int,
    target_frames: int,
    cyclic: bool = True,
) -> list[Image.Image]:
    """Run motion-compensated optical flow (minterpolate) on RGB and Alpha passes cleanly."""
    if cyclic:
        pre = [seq_indices[(i - prefix) % len(seq_indices)] for i in range(prefix)]
        post = [seq_indices[i % len(seq_indices)] for i in range(3)]
        full_indices = pre + seq_indices + post
    else:
        # Non-cyclic one-shot sequence (e.g., blink): repeat endpoints safely so prefix aligns cleanly
        pre = [seq_indices[0]] * prefix
        post = [seq_indices[-1]] * 2
        full_indices = pre + seq_indices + post

    num, den = (int(x) for x in fps_frac.split("/")) if "/" in fps_frac else (int(fps_frac), 1)
    start_out_idx = (prefix * num) // den

    with tempfile.TemporaryDirectory(prefix="zola_flow_") as tmp_str:
        tmp = Path(tmp_str)
        rgb_in = tmp / "rgb_in"
        alpha_in = tmp / "alpha_in"
        rgb_out = tmp / "rgb_out"
        alpha_out = tmp / "alpha_out"
        for d in (rgb_in, alpha_in, rgb_out, alpha_out):
            d.mkdir(parents=True, exist_ok=True)

        for idx, kf_idx in enumerate(full_indices):
            bled_rgb, alpha_l = bleed_rgb_into_transparent(keyframes[kf_idx])
            bled_rgb.save(rgb_in / f"{idx:03d}.png")
            alpha_l.save(alpha_in / f"{idx:03d}.png")

        vf_flow = f"minterpolate=fps={fps_frac}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=none"
        for src_dir, dst_dir in ((rgb_in, rgb_out), (alpha_in, alpha_out)):
            cmd = [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-framerate",
                "1",
                "-start_number",
                "0",
                "-i",
                str(src_dir / "%03d.png"),
                "-vf",
                vf_flow,
                str(dst_dir / "%04d.png"),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode != 0:
                raise RuntimeError(f"ffmpeg minterpolate failed: {res.stderr}")

        rgb_files = sorted(rgb_out.glob("*.png"))
        alpha_files = sorted(alpha_out.glob("*.png"))
        assert len(rgb_files) == len(alpha_files), "RGB/Alpha interpolated frame count mismatch"
        end_idx = start_out_idx + target_frames
        assert end_idx <= len(rgb_files), (
            f"Not enough interpolated frames: need {end_idx}, got {len(rgb_files)}"
        )

        out_frames: list[Image.Image] = []
        for fi in range(start_out_idx, end_idx):
            rgb_arr = np.array(Image.open(rgb_files[fi]).convert("RGB"), dtype=np.uint8)
            a_arr = np.array(Image.open(alpha_files[fi]).convert("L"), dtype=np.uint8)
            # Crisp edge cleanup: suppress tiny bilinear/optical ghosting under alpha=14
            a_arr = np.where(a_arr < 14, 0, a_arr).astype(np.uint8)
            rgba_arr = np.dstack([rgb_arr, a_arr])
            rgba_arr[a_arr == 0] = 0
            out_frames.append(Image.fromarray(rgba_arr, mode="RGBA"))

        return out_frames


def pack_grid_webp(frames: list[Image.Image], cols: int, rows: int, out_path: Path) -> None:
    grid = Image.new("RGBA", (FRAME_W * cols, FRAME_H * rows), (0, 0, 0, 0))
    for i, fr in enumerate(frames):
        r, c = divmod(i, cols)
        grid.alpha_composite(fr, (c * FRAME_W, r * FRAME_H))
    grid.save(out_path, "WEBP", quality=84, method=6)


def main() -> int:
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    CEL_OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_CHECK_PNG.parent.mkdir(parents=True, exist_ok=True)

    if OBSOLETE_RIG_DIR.exists():
        shutil.rmtree(OBSOLETE_RIG_DIR)
        print("Removed obsolete rig dir ->", OBSOLETE_RIG_DIR)
    if OBSOLETE_MANIFEST.exists():
        OBSOLETE_MANIFEST.unlink()
        print("Removed obsolete manifest ->", OBSOLETE_MANIFEST)

    qa_rows: list[tuple[str, list[Image.Image]]] = []
    idle_keyframes: list[Image.Image] | None = None

    for action, cfg in ACTION_CFG.items():
        keyframes = extract_6_canonical_frames(action, cfg)
        if action == "idle":
            idle_keyframes = keyframes
        smooth_frames = interpolate_sequence_ffmpeg(
            keyframes=keyframes,
            seq_indices=cfg["seq"],
            fps_frac=cfg["fps_frac"],
            prefix=cfg["prefix"],
            target_frames=cfg["target_frames"],
            cyclic=cfg["cyclic"],
        )
        out_webp = CEL_OUT_DIR / f"zola_cel_{action}.webp"
        pack_grid_webp(smooth_frames, cfg["cols"], cfg["rows"], out_webp)
        qa_rows.append((action, smooth_frames))
        print(
            f"Packed 24f grid {action:8s} -> {out_webp.name} "
            f"({cfg['cols']}x{cfg['rows']} @ {FRAME_W}x{FRAME_H}, {out_webp.stat().st_size} B)"
        )

    assert idle_keyframes is not None
    # Smooth 12-frame eyelid blink derived from oriented-aligned idle frames [0, 4, 5, 4, 0]
    blink_frames = interpolate_sequence_ffmpeg(
        keyframes=idle_keyframes,
        seq_indices=[0, 4, 5, 4, 0],
        fps_frac="3",
        prefix=1,
        target_frames=12,
        cyclic=False,
    )
    blink_webp = CEL_OUT_DIR / "zola_cel_blink.webp"
    pack_grid_webp(blink_frames, 6, 2, blink_webp)
    qa_rows.append(("blink", blink_frames))
    print(f"Packed 12f grid {'blink':8s} -> {blink_webp.name} (6x2 @ {FRAME_W}x{FRAME_H}, {blink_webp.stat().st_size} B)")

    # Render QA contact sheet sampling 8 evenly spaced frames per action on dark emerald checkerboard
    sample_cols = 8
    tile = 160
    qa = Image.new("RGB", (tile * sample_cols, tile * len(qa_rows)), (14, 46, 37))
    qd = ImageDraw.Draw(qa)
    for gy in range(0, qa.height, 20):
        for gx in range(0, qa.width, 20):
            if ((gx // 20) + (gy // 20)) % 2 == 0:
                qd.rectangle([gx, gy, gx + 19, gy + 19], fill=(20, 66, 53))

    for r_idx, (action, frames) in enumerate(qa_rows):
        base_y = r_idx * tile + int(GROUND_Y * (tile / FRAME_H))
        qd.line([(0, base_y), (qa.width, base_y)], fill=(52, 211, 153), width=1)
        step = max(1, len(frames) // sample_cols)
        sample_indices = [min(len(frames) - 1, i * step) for i in range(sample_cols)]
        for c_idx, f_idx in enumerate(sample_indices):
            th = frames[f_idx].resize((tile, tile), Image.Resampling.LANCZOS)
            qa.paste(th, (c_idx * tile, r_idx * tile), th)
        qd.text((6, r_idx * tile + 4), f"{action.upper()} ({len(frames)}f)", fill=(254, 240, 138))

    qa.save(QA_CHECK_PNG, "PNG")
    print("QA 24f/12f contact sheet saved ->", QA_CHECK_PNG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
