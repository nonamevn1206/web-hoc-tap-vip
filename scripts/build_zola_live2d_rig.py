"""Decompose 1024x1024 master Chibi Saola & painted props into seamless Live2D rigged WebP layers + TS manifest."""
from __future__ import annotations

import json
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(r"E:\Zopalish_ULTRA")
MASTER_SRC = Path(r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\saola_chibi_fullbody_ref_1796788692986.jpg")
DUO_DIR = ROOT / "frontend_next" / "public" / "assets" / "zola" / "duo"
RIG_OUT_DIR = ROOT / "frontend_next" / "public" / "assets" / "zola" / "rig"
MANIFEST_TS = ROOT / "frontend_next" / "src" / "lib" / "zolaRigManifest.ts"
QA_CHECK_PNG = ROOT / "art" / "zola-studio" / "qa" / "zola_live2d_parts_check.png"


def border_flood_remove_white(rgb: np.ndarray) -> np.ndarray:
    """Return spotless 1024x1024 RGBA array with zero white halos and intact interior whites."""
    h, w, _ = rgb.shape
    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1].astype(np.int16)
    b = rgb[:, :, 2].astype(np.int16)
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

    rgb_out = rgb.astype(np.float32).copy()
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
    return np.dstack([rgb_out.astype(np.uint8), np.clip(alpha, 0, 255).astype(np.uint8)])


def poly_mask(shape: tuple[int, int], pts: list[tuple[int, int]], blur: float = 0.0) -> np.ndarray:
    im = Image.new("L", (shape[1], shape[0]), 0)
    ImageDraw.Draw(im).polygon(pts, fill=255)
    if blur > 0:
        im = im.filter(ImageFilter.GaussianBlur(radius=blur))
    return np.array(im, dtype=np.float32) / 255.0


def ellipse_mask(shape: tuple[int, int], cx: float, cy: float, rx: float, ry: float, blur: float = 0.0) -> np.ndarray:
    yy, xx = np.ogrid[: shape[0], : shape[1]]
    dist = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    m = (dist <= 1.0).astype(np.float32)
    if blur > 0:
        im = Image.fromarray((m * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=blur))
        return np.array(im, dtype=np.float32) / 255.0
    return m


def inpaint_region(rgba: np.ndarray, hole_mask: np.ndarray, feather_px: float = 1.5, bias_color: np.ndarray | None = None, bias_weight: float = 0.0) -> np.ndarray:
    """Nearest-valid-neighbor distance fill + soft Gaussian texture blend inside masked hole."""
    out = rgba.copy()
    valid = (rgba[:, :, 3] > 200) & (~hole_mask)
    if not valid.any():
        return out
    _, indices = ndimage.distance_transform_edt(~valid, return_indices=True)
    filled = out[:, :, :3].copy()
    filled[hole_mask] = out[indices[0][hole_mask], indices[1][hole_mask], :3]

    # Smooth the filled area so fur/cream gradient looks velvety natural
    smooth = filled.astype(np.float32)
    for c in range(3):
        smooth[:, :, c] = np.array(
            Image.fromarray(filled[:, :, c], mode="L").filter(ImageFilter.GaussianBlur(radius=3.5)),
            dtype=np.float32,
        )
    if bias_color is not None and bias_weight > 0:
        smooth = smooth * (1.0 - bias_weight) + bias_color * bias_weight

    blend = hole_mask.astype(np.float32)
    if feather_px > 0:
        blend = np.array(
            Image.fromarray((blend * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=feather_px)),
            dtype=np.float32,
        ) / 255.0
    blend = np.clip(blend, 0.0, 1.0)[:, :, None]

    orig_rgb = out[:, :, :3].astype(np.float32)
    out[:, :, :3] = np.clip(orig_rgb * (1.0 - blend) + smooth * blend, 0, 255).astype(np.uint8)
    return out


def keep_largest_component(rgba: np.ndarray, min_area: int = 400) -> np.ndarray:
    """Strip tiny disconnected mask specks so floating pixel artifacts never appear when rotating bones."""
    out = rgba.copy()
    mask = out[:, :, 3] > 20
    lbl, n = ndimage.label(mask)
    if n <= 1:
        return out
    counts = np.bincount(lbl.ravel())
    keep = np.zeros(n + 1, dtype=bool)
    max_id = int(np.argmax(counts[1:])) + 1 if n >= 1 else 0
    for i in range(1, n + 1):
        if i == max_id or counts[i] >= min_area:
            keep[i] = True
    drop = ~keep[lbl]
    out[drop, 3] = 0
    return out


def save_cropped_part(rgba: np.ndarray, out_path: Path, pad: int = 8, filter_islands: bool = True) -> dict[str, int]:
    """Crop part tight to non-transparent pixels, save WebP, and return 1024x1024 placement box."""
    clean = keep_largest_component(rgba, min_area=1800) if filter_islands else rgba
    ys, xs = np.where(clean[:, :, 3] > 6)
    if len(ys) == 0:
        raise RuntimeError(f"Empty layer for {out_path.name}")
    x0 = max(0, int(xs.min()) - pad)
    y0 = max(0, int(ys.min()) - pad)
    x1 = min(clean.shape[1], int(xs.max()) + 1 + pad)
    y1 = min(clean.shape[0], int(ys.max()) + 1 + pad)
    crop = Image.fromarray(clean[y0:y1, x0:x1], mode="RGBA")
    crop.save(out_path, "WEBP", quality=93, method=6)
    return {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}


def build_iris_cutout(master: np.ndarray, cx: float, cy: float, rx: float, ry: float) -> tuple[np.ndarray, np.ndarray]:
    """Return (iris_rgba_1024, inner_socket_mask) cleanly isolating glossy iris + pupil + catchlights."""
    yy, xx = np.ogrid[:1024, :1024]
    dist = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    iris_alpha = np.clip((1.03 - dist) / 0.14, 0.0, 1.0)
    iris_rgba = master.copy()
    iris_rgba[:, :, 3] = np.clip(master[:, :, 3].astype(np.float32) * iris_alpha, 0, 255).astype(np.uint8)
    socket_mask = dist <= 1.02
    return iris_rgba, socket_mask


def extract_prop_clean(duo_name: str, mask_fn, pad: int = 6) -> Image.Image:
    im = Image.open(DUO_DIR / f"zola_duo_{duo_name}.webp").convert("RGBA")
    arr = np.array(im)
    m = mask_fn(arr)
    arr[:, :, 3] = np.clip(arr[:, :, 3].astype(np.float32) * m, 0, 255).astype(np.uint8)
    ys, xs = np.where(arr[:, :, 3] > 16)
    x0 = max(0, int(xs.min()) - pad)
    y0 = max(0, int(ys.min()) - pad)
    x1 = min(arr.shape[1], int(xs.max()) + 1 + pad)
    y1 = min(arr.shape[0], int(ys.max()) + 1 + pad)
    return Image.fromarray(arr[y0:y1, x0:x1], mode="RGBA")


def main() -> int:
    RIG_OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_CHECK_PNG.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_TS.parent.mkdir(parents=True, exist_ok=True)

    master_rgb = np.array(Image.open(MASTER_SRC).convert("RGB"))
    master = border_flood_remove_white(master_rgb)
    H, W = master.shape[:2]

    # Exact green bandana segmentation so collar stays crisp between head and torso
    r_m = master[:, :, 0].astype(np.int16)
    g_m = master[:, :, 1].astype(np.int16)
    b_m = master[:, :, 2].astype(np.int16)
    is_green = (master[:, :, 3] > 80) & (g_m - r_m > 18) & (g_m - b_m > 6) & (g_m > 68)
    is_green = ndimage.binary_closing(is_green, structure=np.ones((5, 5)))

    parts_meta: dict[str, dict[str, int]] = {}

    # 1. TAIL (extends root softly under rump contour to x=686 so no gap when wagging)
    tail_mask = poly_mask((H, W), [(686, 540), (805, 495), (805, 645), (690, 628)], blur=3.0)
    tail_layer = master.copy()
    tail_layer[:, :, 3] = (tail_layer[:, :, 3].astype(np.float32) * tail_mask).astype(np.uint8)
    parts_meta["tail"] = save_cropped_part(tail_layer, RIG_OUT_DIR / "rig_tail.webp")

    # 2. SCARF RIBBON TAILS (sticking out behind right side of neck knot x >= 564)
    ribbon_mask = poly_mask((H, W), [(562, 542), (585, 512), (682, 500), (682, 610), (576, 598), (558, 566)], blur=2.5)
    ribbon_layer = master.copy()
    ribbon_layer[:, :, 3] = (ribbon_layer[:, :, 3].astype(np.float32) * ribbon_mask).astype(np.uint8)
    parts_meta["scarf_ribbon"] = save_cropped_part(ribbon_layer, RIG_OUT_DIR / "rig_scarf_ribbon.webp")

    # 3. FRONT PAW (viewer's left front leg, shoulder pivot ~(422, 722))
    paw_mask = poly_mask((H, W), [(352, 702), (464, 705), (468, 860), (458, 962), (350, 962)], blur=4.0)
    # Feather top shoulder edge nicely
    yy_p = np.arange(H)[:, None]
    shoulder_fade = np.clip((yy_p - 696) / 36.0, 0.0, 1.0)
    paw_mask = paw_mask * shoulder_fade
    paw_layer = master.copy()
    paw_layer[:, :, 3] = (paw_layer[:, :, 3].astype(np.float32) * paw_mask).astype(np.uint8)
    parts_meta["paw_front"] = save_cropped_part(paw_layer, RIG_OUT_DIR / "rig_paw_front.webp")

    # 4. EARS (left & right cupped ears with 14px roots tucked behind rig_head)
    ear_l_mask = poly_mask((H, W), [(205, 165), (355, 250), (344, 344), (212, 315)], blur=3.0)
    ear_l_layer = master.copy()
    ear_l_layer[:, :, 3] = (ear_l_layer[:, :, 3].astype(np.float32) * ear_l_mask).astype(np.uint8)
    parts_meta["ear_left"] = save_cropped_part(ear_l_layer, RIG_OUT_DIR / "rig_ear_left.webp")

    ear_r_mask = poly_mask((H, W), [(592, 256), (765, 175), (765, 325), (602, 355)], blur=3.0)
    ear_r_layer = master.copy()
    ear_r_layer[:, :, 3] = (ear_r_layer[:, :, 3].astype(np.float32) * ear_r_mask).astype(np.uint8)
    parts_meta["ear_right"] = save_cropped_part(ear_r_layer, RIG_OUT_DIR / "rig_ear_right.webp")

    # 5. TORSO (strictly excludes head above neck collar; inpaints tail/ribbon/paw removal cleanly)
    # Collar upper boundary path (slightly below head chin seam so torso stays safely behind bandana/head)
    neck_cut_mask = poly_mask((H, W), [(200, 0), (820, 0), (820, 520), (580, 525), (545, 545), (448, 575), (360, 545), (200, 520)], blur=2.5)
    torso_layer = master.copy()
    # Keep green collar pixels even if above curve, remove everything else in neck_cut_mask
    keep_torso = np.maximum(1.0 - neck_cut_mask, is_green.astype(np.float32))
    torso_layer[:, :, 3] = (torso_layer[:, :, 3].astype(np.float32) * keep_torso).astype(np.uint8)

    # Erase protruding tail cleanly along diagonal rump curve & ribbon cleanly from torso (zero horizontal notch!)
    yy, xx = np.ogrid[:H, :W]
    erase_tail_on_torso = poly_mask((H, W), [(708, 520), (805, 495), (805, 622), (724, 622)], blur=1.5) > 0.35
    erase_ribbon_on_torso = poly_mask((H, W), [(578, 500), (685, 495), (685, 610), (582, 598)], blur=1.5) > 0.35
    torso_layer[erase_tail_on_torso | erase_ribbon_on_torso, 3] = 0

    # Cleanly remove front paw below curved chest line so shoulder reveals a smooth curved chest when paw lifts!
    paw_erase = poly_mask((H, W), [(352, 742), (402, 772), (464, 782), (464, 965), (352, 965)], blur=2.2) > 0.35
    torso_layer[paw_erase, 3] = 0
    # Softly paint natural cream chest transition behind where shoulder root lifted
    chest_hole = poly_mask((H, W), [(372, 712), (455, 715), (455, 780), (398, 768)], blur=2.0) > 0.4
    chest_sample = np.array([232.0, 212.0, 188.0])
    torso_layer = inpaint_region(torso_layer, chest_hole & (torso_layer[:, :, 3] > 20), feather_px=2.2, bias_color=chest_sample, bias_weight=0.25)
    parts_meta["torso"] = save_cropped_part(torso_layer, RIG_OUT_DIR / "rig_torso.webp")

    # 6. HEAD (everything above collar curve, minus ears, PLUS cleaned sclera sockets + closed-smile chin!)
    # Head bottom edge extends smoothly behind the emerald bandana (~12px under upper green rim)
    below_chin = poly_mask((H, W), [(200, 560), (362, 558), (446, 582), (546, 558), (620, 540), (850, 540), (850, 1024), (200, 1024)], blur=2.5)
    # Subtract green bandana pixels from head cleanly so bandana never moves stiffly when head tilts?
    # Wait: keeping chin tucked cleanly RIGHT AT the bandana rim (is_green pixels removed cleanly where below chin)
    head_keep = (1.0 - below_chin) * (1.0 - np.where(is_green & (yy > 530), 1.0, 0.0))
    # Subtract left & right ears cleanly along head fur contour so ears sit cleanly BEHIND head
    head_ear_cut_l = poly_mask((H, W), [(185, 155), (334, 240), (324, 342), (185, 325)], blur=2.2)
    head_ear_cut_r = poly_mask((H, W), [(608, 250), (785, 165), (785, 340), (616, 360)], blur=2.2)
    head_keep = head_keep * (1.0 - head_ear_cut_l) * (1.0 - head_ear_cut_r)

    head_layer = master.copy()
    head_layer[:, :, 3] = (head_layer[:, :, 3].astype(np.float32) * head_keep).astype(np.uint8)

    # Smooth any tiny green bandana fringe right under chin with warm cream/chestnut chin fur!
    chin_band_overlap = (head_layer[:, :, 3] > 20) & (g_m - r_m > 10) & (yy > 525) & (yy < 582)
    if chin_band_overlap.any():
        head_layer = inpaint_region(head_layer, chin_band_overlap, feather_px=1.8, bias_color=np.array([236.0, 214.0, 190.0]), bias_weight=0.4)

    # 6a. Eye Irises & Cleaned Sclera Eye Sockets!
    # Measured precisely from master + landmarks.png:
    # Left eye inner iris center: (335, 381), iris radius ~(26, 31)
    # Right eye inner iris center: (518, 392), iris radius ~(34, 35)
    eye_l_cx, eye_l_cy, eye_l_rx, eye_l_ry = 335.0, 381.0, 26.5, 31.5
    eye_r_cx, eye_r_cy, eye_r_rx, eye_r_ry = 518.0, 392.0, 34.5, 35.5

    iris_l_rgba, mask_iris_l = build_iris_cutout(master, eye_l_cx, eye_l_cy, eye_l_rx, eye_l_ry)
    iris_r_rgba, mask_iris_r = build_iris_cutout(master, eye_r_cx, eye_r_cy, eye_r_rx, eye_r_ry)
    parts_meta["iris_left"] = save_cropped_part(iris_l_rgba, RIG_OUT_DIR / "rig_iris_left.webp", pad=2)
    parts_meta["iris_right"] = save_cropped_part(iris_r_rgba, RIG_OUT_DIR / "rig_iris_right.webp", pad=2)

    # Replace dark iris pixels inside eye socket on rig_head with clean warm-white eye sclera shading
    # (preserving the outer white ring & dark lash ring of rig_head!)
    sclera_fill_l = ellipse_mask((H, W), eye_l_cx, eye_l_cy, eye_l_rx + 1.5, eye_l_ry + 1.5, blur=1.5) > 0.4
    sclera_fill_r = ellipse_mask((H, W), eye_r_cx, eye_r_cy, eye_r_rx + 1.5, eye_r_ry + 1.5, blur=1.5) > 0.4
    # Fill sclera using luminous cream-white with faint upper eyelid ambient shadow
    for fill_m, cy_e, ry_e in [(sclera_fill_l, eye_l_cy, eye_l_ry), (sclera_fill_r, eye_r_cy, eye_r_ry)]:
        grad_y = np.clip((yy - (cy_e - ry_e)) / (2.0 * ry_e), 0.0, 1.0)
        # Subtle shadow near upper lash line -> bright luminous white sclera center
        shade_rgb = np.zeros((H, W, 3), dtype=np.float32)
        shade_rgb[:, :, 0] = 228.0 + 25.0 * np.sin(np.clip(grad_y * 1.15, 0.0, 1.0) * np.pi * 0.65)
        shade_rgb[:, :, 1] = 216.0 + 34.0 * np.sin(np.clip(grad_y * 1.15, 0.0, 1.0) * np.pi * 0.65)
        shade_rgb[:, :, 2] = 208.0 + 38.0 * np.sin(np.clip(grad_y * 1.15, 0.0, 1.0) * np.pi * 0.65)
        blend_e = ndimage.gaussian_filter(fill_m.astype(np.float32), sigma=1.4)[:, :, None]
        head_layer[:, :, :3] = np.clip(
            head_layer[:, :, :3].astype(np.float32) * (1.0 - blend_e) + shade_rgb * blend_e, 0, 255
        ).astype(np.uint8)

    # 6b. Mouth Open Overlay + Neutral Smile Inpaint on rig_head
    # Dark interior + pink tongue fits cleanly inside (x: 372..448, y: 486..534)
    mouth_hole = (
        (xx >= 373) & (xx <= 447) & (yy >= 488) & (yy <= 533)
        & (
            (master[:, :, 0] < 215)
            & ((master[:, :, 0].astype(int) - master[:, :, 2].astype(int) > 15) | (master[:, :, 0] < 130))
        )
    )
    # Expand 3px to catch anti-aliased lip border while keeping upper smile crease crisp
    mouth_hole = ndimage.binary_dilation(mouth_hole, structure=np.ones((5, 5))) & (yy >= 489)
    mouth_alpha = ndimage.gaussian_filter(mouth_hole.astype(np.float32), sigma=1.6)
    mouth_layer = master.copy()
    mouth_layer[:, :, 3] = np.clip(mouth_alpha * 255.0, 0, 255).astype(np.uint8)
    parts_meta["mouth_open"] = save_cropped_part(mouth_layer, RIG_OUT_DIR / "rig_mouth_open.webp", pad=2)

    # Clean warm cream muzzle fill when mouth closes (sampling pure lower cream chin, zero pink tongue bleed)
    chin_patch = master[536:548, 402:428, :3].astype(np.float32)
    chin_sample = np.maximum(np.median(chin_patch.reshape(-1, 3), axis=0), np.array([242.0, 228.0, 210.0]))
    head_layer = inpaint_region(head_layer, mouth_hole, feather_px=1.0, bias_color=chin_sample, bias_weight=0.82)
    parts_meta["head"] = save_cropped_part(head_layer, RIG_OUT_DIR / "rig_head.webp")

    # 7. REAL PAINTED PROPS FROM V27.2 SPRITES
    # Headphones (top green headband + cups from listen.webp above y=236)
    hp_im = extract_prop_clean(
        "listen",
        lambda a: (np.arange(512)[:, None] < 232) & (a[:, :, 1].astype(int) - a[:, :, 0].astype(int) > 12),
    )
    hp_im.save(RIG_OUT_DIR / "rig_headphones.webp", "WEBP", quality=92, method=6)

    # Book (colorful illustrated storybook from read.webp x=130..360, y=288..472 excluding brown hooves)
    book_im = extract_prop_clean(
        "read",
        lambda a: (
            (np.arange(512)[:, None] >= 286)
            & (np.arange(512)[:, None] <= 474)
            & (np.arange(512)[None, :] >= 125)
            & (np.arange(512)[None, :] <= 362)
            & (
                (a[:, :, 2].astype(int) >= a[:, :, 0].astype(int) - 18)
                | (a[:, :, 1] > 185)
            )
        ),
    )
    book_im.save(RIG_OUT_DIR / "rig_book.webp", "WEBP", quality=92, method=6)

    # Ball (circular emerald/mint beach ball from playball.webp bottom-right)
    ball_src = np.array(Image.open(DUO_DIR / "zola_duo_playball.webp").convert("RGBA"))
    by_b, bx_b = np.ogrid[:512, :512]
    ball_green = (ball_src[:, :, 3] > 100) & (ball_src[:, :, 1].astype(int) - ball_src[:, :, 0].astype(int) > 16) & (bx_b > 315) & (by_b > 375)
    y_bs, x_bs = np.where(ball_green)
    bcx = float(x_bs.min() + x_bs.max()) / 2.0
    bcy = float(y_bs.min() + y_bs.max()) / 2.0
    br = float(max(x_bs.max() - x_bs.min(), y_bs.max() - y_bs.min())) / 2.0
    ball_dist = np.sqrt((bx_b - bcx) ** 2 + (by_b - bcy) ** 2)
    ball_src[:, :, 3] = np.clip((br + 1.0 - ball_dist) / 2.0 * 255.0, 0, 255).astype(np.uint8)
    bx0, by0 = max(0, int(bcx - br - 3)), max(0, int(bcy - br - 3))
    bx1, by1 = min(512, int(bcx + br + 4)), min(512, int(bcy + br + 4))
    Image.fromarray(ball_src[by0:by1, bx0:bx1], mode="RGBA").save(RIG_OUT_DIR / "rig_ball.webp", "WEBP", quality=92, method=6)

    # Eye socket outer clip ellipses (slightly larger than iris so iris glides freely across sclera!)
    manifest = {
        "canvas": 1024,
        "pivots": {
            "root": [490, 938],
            "tail": [712, 588],
            "scarf_ribbon": [574, 550],
            "paw_front": [422, 722],
            "head": [456, 548],
            "ear_left": [326, 290],
            "ear_right": [612, 296],
            "mouth": [408, 488],
        },
        "eyes": {
            "left": {"cx": 337, "cy": 382, "rx": 40, "ry": 44, "rot": -6},
            "right": {"cx": 521, "cy": 394, "rx": 49, "ry": 47, "rot": 4},
        },
        "parts": parts_meta,
    }

    # Write typed TypeScript manifest
    ts_src = (
        "// Auto-generated by scripts/build_zola_live2d_rig.py — DO NOT EDIT MANUALLY\n"
        f"export const ZOLA_RIG_MANIFEST = {json.dumps(manifest, indent=2)} as const;\n"
    )
    MANIFEST_TS.write_text(ts_src, encoding="utf-8")

    # Build Visual QA Inspection Image:
    # Left 2x4 tiles: extracted layers on emerald checkerboard
    # Right Top: Rest Composite Reassembly | Right Bottom: Articulated Pose Composite (look right, tilt +10, ears up, paw wave)
    qa = Image.new("RGB", (1400, 780), (14, 46, 37))
    qd = ImageDraw.Draw(qa)
    for gy in range(0, 780, 24):
        for gx in range(0, 1400, 24):
            if ((gx // 24) + (gy // 24)) % 2 == 0:
                qd.rectangle([gx, gy, gx + 23, gy + 23], fill=(20, 66, 53))

    preview_files = [
        ("HEAD (CLEAN EYES+SMILE)", RIG_OUT_DIR / "rig_head.webp"),
        ("TORSO", RIG_OUT_DIR / "rig_torso.webp"),
        ("EAR L", RIG_OUT_DIR / "rig_ear_left.webp"),
        ("EAR R", RIG_OUT_DIR / "rig_ear_right.webp"),
        ("PAW FRONT", RIG_OUT_DIR / "rig_paw_front.webp"),
        ("TAIL + RIBBON", RIG_OUT_DIR / "rig_tail.webp"),
        ("IRISES + MOUTH", RIG_OUT_DIR / "rig_iris_right.webp"),
        ("PROPS (BALL)", RIG_OUT_DIR / "rig_ball.webp"),
    ]
    for idx, (label, fp) in enumerate(preview_files):
        r, c = divmod(idx, 2)
        im_p = Image.open(fp).convert("RGBA")
        im_p.thumbnail((175, 175), Image.Resampling.LANCZOS)
        ox, oy = c * 195 + (195 - im_p.width) // 2, r * 195 + (195 - im_p.height) // 2
        qa.paste(im_p, (ox, oy), im_p)
        qd.text((c * 195 + 8, r * 195 + 6), label, fill=(209, 250, 229))

    def render_composite(look_dx: float, head_deg: float, paw_deg: float, tail_deg: float, ear_deg: float, mouth_sy: float) -> Image.Image:
        c_im = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))

        def place_part(name: str, angle: float = 0.0, piv: tuple[int, int] = (512, 512), scale_y: float = 1.0, offset: tuple[float, float] = (0, 0)) -> Image.Image:
            meta = parts_meta[name]
            p_im = Image.open(RIG_OUT_DIR / f"rig_{name}.webp").convert("RGBA")
            if scale_y != 1.0:
                nh = max(1, int(round(p_im.height * scale_y)))
                p_im = p_im.resize((p_im.width, nh), Image.Resampling.BICUBIC)
            full = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
            full.alpha_composite(p_im, (meta["x"] + int(offset[0]), meta["y"] + int(offset[1])))
            if angle != 0.0:
                full = full.rotate(angle, resample=Image.Resampling.BICUBIC, center=piv)
            return full

        # Body group
        c_im.alpha_composite(place_part("tail", tail_deg, tuple(manifest["pivots"]["tail"])))
        c_im.alpha_composite(place_part("scarf_ribbon", tail_deg * 0.5, tuple(manifest["pivots"]["scarf_ribbon"])))
        c_im.alpha_composite(place_part("torso"))
        c_im.alpha_composite(place_part("paw_front", paw_deg, tuple(manifest["pivots"]["paw_front"])))

        # Head group rotated together
        h_grp = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        h_grp.alpha_composite(place_part("ear_left", ear_deg, tuple(manifest["pivots"]["ear_left"])))
        h_grp.alpha_composite(place_part("ear_right", -ear_deg, tuple(manifest["pivots"]["ear_right"])))
        h_grp.alpha_composite(place_part("head"))
        h_grp.alpha_composite(place_part("iris_left", offset=(look_dx, 0)))
        h_grp.alpha_composite(place_part("iris_right", offset=(look_dx, 0)))
        if mouth_sy > 0.05:
            h_grp.alpha_composite(place_part("mouth_open", scale_y=mouth_sy))
        h_grp = h_grp.rotate(head_deg, resample=Image.Resampling.BICUBIC, center=tuple(manifest["pivots"]["head"]))
        c_im.alpha_composite(h_grp)
        return c_im

    comp_rest = render_composite(0, 0, 0, 0, 0, 1.0).resize((470, 470), Image.Resampling.LANCZOS)
    comp_pose = render_composite(14, -10, -34, -20, -14, 0.0).resize((470, 470), Image.Resampling.LANCZOS)

    qa.paste(comp_rest, (410, 150), comp_rest)
    qd.text((430, 118), "RE-ASSEMBLED REST (OPEN MOUTH, ZERO SEAMS)", fill=(254, 240, 138))

    qa.paste(comp_pose, (905, 150), comp_pose)
    qd.text((915, 118), "ARTICULATED BONES (LOOK RIGHT, TILT, PAW UP, SMILE)", fill=(167, 243, 208))

    qa.save(QA_CHECK_PNG, "PNG")
    print("Built all Live2D rig textures ->", RIG_OUT_DIR)
    print("Manifest written ->", MANIFEST_TS)
    print("QA check saved ->", QA_CHECK_PNG)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
