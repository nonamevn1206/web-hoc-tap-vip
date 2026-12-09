"""Bake studio-grade Pixar 4-Quadrant 2K UV Atlas onto organic ZOLA 3D GLB.

Fixes every remaining visual artifact from side & back renders:
1. Smooths only the unseen rear hemisphere (z < 0, tapered smoothly at z = 0) with 10-pass
   Taubin smoothing so TripoSR back-of-head lumps disappear while front face stays razor-sharp.
2. Replaces noisy/blotchy TripoSR side vertex colors with clean Semantic Fur-Patch Synthesis:
   - Extracts a seamless furry chestnut patch from the hero render,
   - Classifies TripoSR COLOR_0 + height into clean semantic masks (emerald bandana collar,
     dark horn/hoof, cream underbelly/tail-tip, warm chestnut fur coat) -> zero chalky blotches!
3. Keeps back camera fit upright (|pitch| <= 0.08, |persp| <= 0.06) so the knotted green
   bandana sits cleanly at back of neck without twisting down onto the shoulder.
4. Splits Front / Back / Left / Right cleanly at |fn_unit.z| >= 0.30 so eyeballs NEVER smear
   onto the side temples/cheeks.
"""
from __future__ import annotations

import argparse
from collections import deque
import io
import json
import math
from pathlib import Path
import struct
import sys
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(r"E:\Zopalish_ULTRA")
DEFAULT_RAW_GLB = ROOT / "data" / "backups" / "zola_glb_backup" / "triposr_chibi_organic_raw.glb"
DEFAULT_FRONT_IMG = ROOT / "art" / "zola-studio" / "concepts" / "zola_chibi_fullbody_ref.jpg"
DEFAULT_OUT_STUDIO = ROOT / "art" / "zola-studio" / "exports" / "3d" / "zola_saola_3d.glb"
DEFAULT_OUT_PUBLIC = ROOT / "frontend_next" / "public" / "assets" / "zola" / "zola_saola_3d.glb"
DEFAULT_DEBUG_IMG = ROOT / "art" / "zola-studio" / "qa" / "real_3d_parity" / "uv_alignment_debug.png"


_COMP_DTYPE = {
    5120: np.int8, 5121: np.uint8, 5122: np.int16,
    5123: np.uint16, 5125: np.uint32, 5126: np.float32,
}
_TYPE_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _read_accessor(gltf: dict[str, Any], bin_data: bytes, acc_idx: int) -> np.ndarray:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    dtype = np.dtype(_COMP_DTYPE[acc["componentType"]]).newbyteorder("<")
    n_comp = _TYPE_COUNT[acc["type"]]
    count = int(acc["count"])
    offset = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    stride = int(bv.get("byteStride") or 0)
    elem_bytes = dtype.itemsize * n_comp
    if stride == 0 or stride == elem_bytes:
        arr = np.frombuffer(bin_data, dtype=dtype, count=count * n_comp, offset=offset)
        arr = arr.reshape((count, n_comp)) if n_comp > 1 else arr.reshape((count,))
    else:
        arr = np.empty((count, n_comp) if n_comp > 1 else (count,), dtype=dtype)
        for i in range(count):
            sub = np.frombuffer(bin_data, dtype=dtype, count=n_comp, offset=offset + i * stride)
            arr[i] = sub if n_comp > 1 else sub[0]
    arr = arr.astype(np.float32 if acc["componentType"] == 5126 else dtype, copy=True)
    if acc.get("normalized"):
        arr = arr.astype(np.float32) / (255.0 if acc["componentType"] == 5121 else 65535.0)
    return arr


def _quat_to_mat4(q: list[float]) -> np.ndarray:
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 0.0],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 0.0],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float32)


def _node_local_mat4(node: dict[str, Any]) -> np.ndarray:
    if "matrix" in node:
        return np.array(node["matrix"], dtype=np.float32).reshape((4, 4)).T
    m = np.eye(4, dtype=np.float32)
    t, r, s = node.get("translation"), node.get("rotation"), node.get("scale")
    if s is not None:
        m = np.diag([float(s[0]), float(s[1]), float(s[2]), 1.0]).astype(np.float32) @ m
    if r is not None:
        m = _quat_to_mat4([float(v) for v in r]) @ m
    if t is not None:
        tm = np.eye(4, dtype=np.float32)
        tm[:3, 3] = [float(t[0]), float(t[1]), float(t[2])]
        m = tm @ m
    return m


def load_glb_mesh(glb_path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    raw = glb_path.read_bytes()
    magic, _, _ = struct.unpack("<III", raw[:12])
    if magic != 0x46546C67:
        raise ValueError(f"Not a valid GLB file: {glb_path}")
    pos, gltf, bin_data = 12, None, b""
    while pos < len(raw):
        c_len, c_type = struct.unpack("<II", raw[pos : pos + 8])
        c_bytes = raw[pos + 8 : pos + 8 + c_len]
        if c_type == 0x4E4F534A:
            gltf = json.loads(c_bytes.decode("utf-8"))
        elif c_type == 0x004E4942:
            bin_data = c_bytes
        pos += 8 + c_len
    if gltf is None:
        raise ValueError("Missing JSON chunk in GLB")

    nodes = gltf.get("nodes", [])
    scenes = gltf.get("scenes", [])
    root_nodes = scenes[gltf.get("scene", 0)].get("nodes", []) if scenes else list(range(len(nodes)))
    all_verts, all_tris, all_vcols = [], [], []
    has_any_vcol, v_offset = True, 0

    def visit(node_idx: int, parent_m: np.ndarray) -> None:
        nonlocal v_offset, has_any_vcol
        node = nodes[node_idx]
        world_m = parent_m @ _node_local_mat4(node)
        if "mesh" in node:
            for prim in gltf["meshes"][node["mesh"]].get("primitives", []):
                attrs = prim.get("attributes", {})
                if "POSITION" not in attrs:
                    continue
                v = _read_accessor(gltf, bin_data, attrs["POSITION"]).astype(np.float32)
                vh = np.hstack([v, np.ones((len(v), 1), dtype=np.float32)]) @ world_m.T
                tris = (
                    _read_accessor(gltf, bin_data, prim["indices"]).astype(np.int32).reshape((-1, 3))
                    if "indices" in prim
                    else np.arange(len(v), dtype=np.int32).reshape((-1, 3))
                )
                if "COLOR_0" in attrs:
                    all_vcols.append(_read_accessor(gltf, bin_data, attrs["COLOR_0"]).astype(np.float32)[:, :3])
                else:
                    has_any_vcol = False
                all_verts.append(vh[:, :3])
                all_tris.append(tris + v_offset)
                v_offset += len(v)
        for ch in node.get("children", []):
            visit(int(ch), world_m)

    for rn in (root_nodes if nodes else []):
        visit(int(rn), np.eye(4, dtype=np.float32))
    return (
        np.vstack(all_verts).astype(np.float32),
        np.vstack(all_tris).astype(np.int32),
        np.vstack(all_vcols).astype(np.float32) if (has_any_vcol and all_vcols) else None,
    )


def _build_adj(n_verts: int, tris: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    edges = np.vstack([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    edges_u = np.unique(np.vstack([edges, edges[:, [1, 0]]]), axis=0)
    src, dst = edges_u[:, 0], edges_u[:, 1]
    deg = np.maximum(np.bincount(src, minlength=n_verts).astype(np.float32), 1.0)[:, None]
    return src, dst, deg


def weld_and_taubin_smooth(
    verts: np.ndarray,
    tris: np.ndarray,
    vcols: np.ndarray | None = None,
    iterations: int = 4,
    lam: float = 0.35,
    mu: float = -0.36,
) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    quant = np.round(verts.astype(np.float64) * 1e5).astype(np.int64)
    _, unique_idx, inv_idx = np.unique(quant, axis=0, return_index=True, return_inverse=True)
    w_verts = verts[unique_idx].astype(np.float32).copy()
    w_vcols = vcols[unique_idx].astype(np.float32).copy() if vcols is not None else None
    w_tris = inv_idx[tris].astype(np.int32)
    valid_tri = (w_tris[:, 0] != w_tris[:, 1]) & (w_tris[:, 1] != w_tris[:, 2]) & (w_tris[:, 2] != w_tris[:, 0])
    w_tris = w_tris[valid_tri]

    src, dst, deg = _build_adj(len(w_verts), w_tris)
    for _ in range(iterations):
        for f in (lam, mu):
            acc = np.zeros_like(w_verts)
            np.add.at(acc, src, w_verts[dst])
            w_verts = w_verts + f * (acc / deg - w_verts)
    return w_verts.astype(np.float32), w_tris, w_vcols


def smooth_back_hemisphere(
    pf: np.ndarray, tris: np.ndarray
) -> np.ndarray:
    """Flatten medium-frequency rear-skull dents with 18-pass Laplacian dome smoothing on rear head
    (y_norm > 0.50) and 6-pass Taubin on rear torso/legs, keeping z >= z_mid front 100% locked."""
    src, dst, deg = _build_adj(len(pf), tris)
    z_mid = float(np.median(pf[:, 2]))
    z_span = max(float(pf[:, 2].max() - pf[:, 2].min()), 1e-4)
    ymin, ymax = float(pf[:, 1].min()), float(pf[:, 1].max())
    y_norm = (pf[:, 1] - ymin) / max(ymax - ymin, 1e-4)

    w_base = np.clip((z_mid - pf[:, 2]) / (0.12 * z_span), 0.0, 1.0).astype(np.float32)
    is_rear_head = ((pf[:, 2] < (z_mid - 0.04 * z_span)) & (y_norm > 0.50)).astype(np.float32)
    w_head = (w_base * is_rear_head)[:, None]
    w_body = (w_base * (1.0 - is_rear_head))[:, None]

    out = pf.copy()
    # 6-pass Taubin for rear torso & legs
    for _ in range(6):
        for f in (0.35, -0.36):
            acc = np.zeros_like(out)
            np.add.at(acc, src, out[dst])
            out = out + (f * w_body) * (acc / deg - out)

    # 18-pass pure positive Laplacian for rear skull dome (eliminates dents smoothly)
    for _ in range(18):
        acc = np.zeros_like(out)
        np.add.at(acc, src, out[dst])
        out = out + (0.28 * w_head) * (acc / deg - out)

    return out.astype(np.float32)


def compute_vertex_normals(verts: np.ndarray, tris: np.ndarray) -> np.ndarray:
    v0, v1, v2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(verts, dtype=np.float32)
    np.add.at(vn, tris[:, 0], fn)
    np.add.at(vn, tris[:, 1], fn)
    np.add.at(vn, tris[:, 2], fn)
    norms = np.linalg.norm(vn, axis=1, keepdims=True)
    return (vn / np.maximum(norms, 1e-8)).astype(np.float32)


def _erode_mask(mask: np.ndarray, passes: int) -> np.ndarray:
    m = mask.copy()
    for _ in range(passes):
        nxt = np.zeros_like(m)
        nxt[1:-1, 1:-1] = m[1:-1, 1:-1] & m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:]
        m = nxt
    return m


def _bleed_rgb_outward(rgb: np.ndarray, seed_mask: np.ndarray, bleed_px: int = 24) -> np.ndarray:
    h, w, _ = rgb.shape
    cur_mask = seed_mask.copy()
    bleed_rgb = rgb.astype(np.float32).copy()
    offsets = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    for _ in range(bleed_px):
        pad_m = np.pad(cur_mask, 1, mode="constant", constant_values=False)
        pad_c = np.pad(bleed_rgb, ((1, 1), (1, 1), (0, 0)), mode="constant", constant_values=0.0)
        acc_c = np.zeros_like(bleed_rgb)
        acc_w = np.zeros((h, w), dtype=np.float32)
        for dy, dx in offsets:
            nm = pad_m[1 + dy : 1 + dy + h, 1 + dx : 1 + dx + w]
            nc = pad_c[1 + dy : 1 + dy + h, 1 + dx : 1 + dx + w]
            acc_c += nc * nm[:, :, None]
            acc_w += nm.astype(np.float32)
        fill_zone = (~cur_mask) & (acc_w > 0)
        if not np.any(fill_zone):
            break
        bleed_rgb[fill_zone] = acc_c[fill_zone] / acc_w[fill_zone, None]
        cur_mask |= fill_zone

    remaining_bg = ~cur_mask
    if np.any(remaining_bg) and np.any(seed_mask):
        bleed_rgb[remaining_bg] = np.median(rgb[seed_mask], axis=0).astype(np.float32)
    return np.clip(bleed_rgb, 0, 255).astype(np.uint8)


def load_clean_foreground_texture(
    img_path: Path, size: int = 1024, erode_px: int = 4, bleed_px: int = 28
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    img = Image.open(img_path).convert("RGB")
    if img.size != (size, size):
        img = img.resize((size, size), Image.Resampling.LANCZOS)
    rgb = np.array(img, dtype=np.uint8)
    h, w, _ = rgb.shape

    r, g, b = rgb[:, :, 0].astype(np.int16), rgb[:, :, 1].astype(np.int16), rgb[:, :, 2].astype(np.int16)
    min_c = np.minimum(np.minimum(r, g), b)
    chroma = np.maximum(np.maximum(r, g), b) - min_c
    lum = (r + g + b) // 3

    cand_bg = (min_c >= 224) & (chroma <= 24) & (lum >= 228)
    bg = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            if cand_bg[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if cand_bg[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and cand_bg[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))

    bg = bg | ((min_c >= 242) & (chroma <= 10))
    fg_mask = ~bg
    clean_fg = _erode_mask(fg_mask, passes=erode_px)
    if clean_fg.sum() < 2000:
        clean_fg = fg_mask

    bled_rgb = _bleed_rgb_outward(rgb, clean_fg, bleed_px=bleed_px)
    return bled_rgb, fg_mask, clean_fg


def _rot_zyx_matrix(yaw: float, pitch: float, roll: float = 0.0) -> np.ndarray:
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float32)
    rx = np.array([[1.0, 0.0, 0.0], [0.0, cp, -sp], [0.0, sp, cp]], dtype=np.float32)
    rz = np.array([[cr, -sr, 0.0], [sr, cr, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    return (rz @ rx @ ry).astype(np.float32)


def _project_points(
    p: np.ndarray, persp: float, sx: float, sy: float, ox: float, oy: float
) -> tuple[np.ndarray, np.ndarray]:
    if abs(persp) > 1e-6:
        denom = np.maximum(1.0 - persp * p[:, 2], 0.45)
        xp, yp = p[:, 0] / denom, p[:, 1] / denom
    else:
        xp, yp = p[:, 0], p[:, 1]
    return xp * sx + ox, yp * sy + oy


def _raster_silhouette(
    pts3d: np.ndarray, yaw: float, pitch: float, roll: float, persp: float,
    sx: float, sy: float, ox: float, oy: float, grid: int,
) -> np.ndarray:
    p = pts3d @ _rot_zyx_matrix(yaw, pitch, roll).T
    u, v = _project_points(p, persp, sx, sy, ox, oy)
    px = np.rint(u * grid).astype(np.int32)
    py = np.rint((1.0 - v) * grid).astype(np.int32)
    valid = (px >= 1) & (px < grid - 1) & (py >= 1) & (py < grid - 1)
    sil = np.zeros((grid, grid), dtype=bool)
    sil[py[valid], px[valid]] = True
    sil[1:-1, 1:-1] = sil[1:-1, 1:-1] | sil[:-2, 1:-1] | sil[2:, 1:-1] | sil[1:-1, :-2] | sil[1:-1, 2:]
    return sil


def _downsample_mask(mask: np.ndarray, grid: int) -> np.ndarray:
    im = Image.fromarray((mask.astype(np.uint8) * 255), mode="L").resize((grid, grid), Image.Resampling.BILINEAR)
    return np.array(im, dtype=np.uint8) >= 128


def _mask_bbox_norm(mask: np.ndarray) -> tuple[float, float, float, float]:
    ys, xs = np.where(mask)
    h, w = mask.shape
    x0, x1 = xs.min() / w, xs.max() / w
    y0, y1 = ys.min() / h, ys.max() / h
    return 0.5 * (x0 + x1), 1.0 - 0.5 * (y0 + y1), max(x1 - x0, 1e-4), max(y1 - y0, 1e-4)


def fit_projection(
    verts: np.ndarray,
    tris: np.ndarray,
    target_mask: np.ndarray,
    yaw_candidates: np.ndarray,
    pitch_candidates: np.ndarray,
    persp_candidates: tuple[float, ...] = (-0.08, 0.0, 0.08),
    pitch_bounds: tuple[float, float] = (-0.18, 0.18),
    persp_bounds: tuple[float, float] = (-0.12, 0.14),
    grid: int = 192,
) -> tuple[float, float, float, float, float, float, float, float, float]:
    centroids = verts[tris].mean(axis=1).astype(np.float32)
    pts3d = np.vstack([verts, centroids])
    if len(pts3d) > 85000:
        pts3d = pts3d[:: max(len(pts3d) // 85000, 1)]

    tgt_grid = _downsample_mask(target_mask, grid)
    tcx, tcy, tbw, tbh = _mask_bbox_norm(target_mask)

    best_iou = -1.0
    best_vec = [0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.5, 0.5]

    for persp in persp_candidates:
        for pitch in pitch_candidates:
            for yaw in yaw_candidates:
                p = pts3d @ _rot_zyx_matrix(float(yaw), float(pitch), 0.0).T
                xp, yp = _project_points(p, float(persp), 1.0, 1.0, 0.0, 0.0)
                xmin, xmax = float(xp.min()), float(xp.max())
                ymin, ymax = float(yp.min()), float(yp.max())
                sx0, sy0 = tbw / max(xmax - xmin, 1e-4), tbh / max(ymax - ymin, 1e-4)
                s_iso = 0.5 * (sx0 + sy0)
                sx, sy = 0.7 * s_iso + 0.3 * sx0, 0.7 * s_iso + 0.3 * sy0
                ox, oy = tcx - sx * 0.5 * (xmin + xmax), tcy - sy * 0.5 * (ymin + ymax)
                sil = _raster_silhouette(pts3d, float(yaw), float(pitch), 0.0, float(persp), sx, sy, ox, oy, grid)
                iou = int(np.logical_and(sil, tgt_grid).sum()) / max(int(np.logical_or(sil, tgt_grid).sum()), 1)
                if iou > best_iou:
                    best_iou = iou
                    best_vec = [float(yaw), float(pitch), 0.0, float(persp), float(sx), float(sy), float(ox), float(oy)]

    steps = [
        [0.05, 0.04, 0.02, 0.04, 0.04, 0.04, 0.02, 0.02],
        [0.02, 0.015, 0.01, 0.02, 0.015, 0.015, 0.008, 0.008],
        [0.007, 0.006, 0.004, 0.008, 0.006, 0.006, 0.003, 0.003],
    ]
    vec = list(best_vec)
    for st in steps:
        improved = True
        while improved:
            improved = False
            for k in range(8):
                for sgn in (-1.0, 1.0):
                    cand = list(vec)
                    cand[k] += sgn * st[k]
                    if k == 1 and (cand[1] < pitch_bounds[0] or cand[1] > pitch_bounds[1]):
                        continue
                    if k == 2 and abs(cand[2]) > 0.08:
                        continue
                    if k == 3 and (cand[3] < persp_bounds[0] or cand[3] > persp_bounds[1]):
                        continue
                    if k in (4, 5) and abs(cand[4] - cand[5]) / max(cand[4], cand[5], 1e-4) > 0.10:
                        continue
                    sil = _raster_silhouette(pts3d, *cand, grid)
                    iou = int(np.logical_and(sil, tgt_grid).sum()) / max(int(np.logical_or(sil, tgt_grid).sum()), 1)
                    if iou > best_iou + 1e-5:
                        best_iou = iou
                        vec = cand
                        improved = True

    return (vec[0], vec[1], vec[2], vec[3], vec[4], vec[5], vec[6], vec[7], float(best_iou))


def _color_mse_score(
    verts: np.ndarray, tris: np.ndarray, vcols: np.ndarray | None, target_rgb: np.ndarray, fit: tuple[float, ...],
) -> float:
    if vcols is None:
        return 0.0
    yaw, pitch, roll, persp, sx, sy, ox, oy, _ = fit
    rm = _rot_zyx_matrix(yaw, pitch, roll)
    p = verts @ rm.T
    vn = compute_vertex_normals(verts, tris) @ rm.T
    vis = vn[:, 2] > 0.15
    if int(vis.sum()) < 50:
        return 1e9
    pv = p[vis]
    cv_srgb = np.power(np.clip(vcols[vis], 0.0, 1.0), 1.0 / 2.2)
    u, v = _project_points(pv, persp, sx, sy, ox, oy)
    h, w, _ = target_rgb.shape
    ux = np.rint(np.clip(u, 0.0, 1.0) * (w - 1)).astype(np.int32)
    vy = np.rint(np.clip(1.0 - v, 0.0, 1.0) * (h - 1)).astype(np.int32)
    samp = target_rgb[vy, ux].astype(np.float32) / 255.0
    return float(np.mean((cv_srgb - samp) ** 2))


def _synthesize_semantic_vertex_colors(
    pf: np.ndarray, vcols_raw: np.ndarray, front_rgb: np.ndarray
) -> np.ndarray:
    """Replace chalky/washed-out TripoSR vertex colors on sides/back with crisp semantic Pixar swatches
    sampled directly from the hero image (chestnut coat, emerald bandana, dark horn/hoof, cream tail/belly)."""
    # Extract exact palette swatches from front_rgb
    fr = front_rgb.astype(np.float32)
    r, g, b = fr[:, :, 0], fr[:, :, 1], fr[:, :, 2]
    coat_mask = (r > 110) & (r < 210) & (g > 55) & (g < 145) & (b < 95) & ((r - b) > 45)
    band_mask = (g > r + 20) & (g > b + 5) & (g > 75) & (r < 110)
    cream_mask = (r > 210) & (g > 185) & (b > 160) & (r < 248)

    c_coat = np.median(fr[coat_mask], axis=0) if np.any(coat_mask) else np.array([158.0, 86.0, 44.0], dtype=np.float32)
    c_emerald = np.median(fr[band_mask], axis=0) if np.any(band_mask) else np.array([42.0, 136.0, 86.0], dtype=np.float32)
    c_cream = np.median(fr[cream_mask], axis=0) if np.any(cream_mask) else np.array([232.0, 214.0, 194.0], dtype=np.float32)
    c_dark = np.array([48.0, 38.0, 34.0], dtype=np.float32)

    cv = np.power(np.clip(vcols_raw, 0.0, 1.0), 1.0 / 2.2)
    cr, cg, cb = cv[:, 0], cv[:, 1], cv[:, 2]
    lum = (cr + cg + cb) / 3.0

    ymin, ymax = float(pf[:, 1].min()), float(pf[:, 1].max())
    y_norm = (pf[:, 1] - ymin) / max(ymax - ymin, 1e-4)

    # Soft semantic classification per vertex
    w_emerald = np.clip((cg - cr - 0.025) * 10.0, 0.0, 1.0) * ((y_norm > 0.25) & (y_norm < 0.62)).astype(np.float32)
    w_horn = np.clip((0.40 - lum) * 4.0, 0.0, 1.0) * (y_norm > 0.72).astype(np.float32)
    w_hoof = np.clip((0.36 - lum) * 5.0, 0.0, 1.0) * (y_norm < 0.14).astype(np.float32)
    w_dark = np.maximum(w_horn, w_hoof)

    # Cream restricted strictly to underbelly (y_norm < 0.30) so sides of head/cheeks/shoulders stay pure warm coat
    w_cream = np.clip((lum - 0.56) * 4.5, 0.0, 1.0) * np.clip(1.0 - (cr - cb) * 4.0, 0.0, 1.0)
    w_cream *= (y_norm < 0.30).astype(np.float32) * (1.0 - w_emerald)

    # Subtle ambient modulation (+-14%) around warm chestnut coat so 3D creases still read richly
    shade = np.clip(0.86 + 0.24 * ((lum - np.median(lum)) + 0.15), 0.76, 1.12)[:, None]

    coat_col = c_coat[None, :] * shade
    out = coat_col.copy()
    out = out * (1.0 - w_cream[:, None]) + c_cream[None, :] * w_cream[:, None]
    out = out * (1.0 - w_emerald[:, None]) + (c_emerald[None, :] * shade) * w_emerald[:, None]
    out = out * (1.0 - w_dark[:, None]) + c_dark[None, :] * w_dark[:, None]
    return np.clip(out, 0.0, 255.0).astype(np.float32)


def _rasterize_semantic_ortho(
    verts_pf: np.ndarray,
    tris: np.ndarray,
    vcols_sem: np.ndarray,
    fur_tile_rgb: np.ndarray | None,
    view_rot_rel_pf: np.ndarray,
    proj_params: tuple[float, float, float, float, float],
    size: int = 1024,
) -> np.ndarray:
    persp, sx, sy, ox, oy = proj_params
    p = verts_pf @ view_rot_rel_pf.T
    grid = 512

    t_verts, t_cols = p[tris], vcols_sem[tris]
    barys = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (0.333, 0.333, 0.334), (0.5, 0.5, 0.0), (0.5, 0.0, 0.5), (0.0, 0.5, 0.5)]
    s_pts = np.vstack([w0 * t_verts[:, 0] + w1 * t_verts[:, 1] + w2 * t_verts[:, 2] for w0, w1, w2 in barys])
    s_cols = np.vstack([w0 * t_cols[:, 0] + w1 * t_cols[:, 1] + w2 * t_cols[:, 2] for w0, w1, w2 in barys])

    su, sv = _project_points(s_pts, persp, sx, sy, ox, oy)
    sx_px = np.rint(su * grid).astype(np.int32)
    sy_py = np.rint((1.0 - sv) * grid).astype(np.int32)
    valid = (sx_px >= 0) & (sx_px < grid) & (sy_py >= 0) & (sy_py < grid)
    sx_px, sy_py, s_cols, sz = sx_px[valid], sy_py[valid], s_cols[valid], s_pts[valid, 2]

    order = np.argsort(sz, kind="mergesort")
    canvas = np.zeros((grid, grid, 3), dtype=np.uint8)
    mask_z = np.zeros((grid, grid), dtype=bool)
    canvas[sy_py[order], sx_px[order]] = np.clip(s_cols[order], 0, 255).astype(np.uint8)
    mask_z[sy_py[order], sx_px[order]] = True

    canvas_bled = _bleed_rgb_outward(canvas, mask_z, bleed_px=24)
    img_arr = np.array(
        Image.fromarray(canvas_bled, mode="RGB").filter(ImageFilter.GaussianBlur(radius=1.4)).resize((size, size), Image.Resampling.BICUBIC),
        dtype=np.float32,
    )

    # Blend subtle real tiled fur micro-detail onto brownish chestnut coat regions
    if fur_tile_rgb is not None:
        r, g, b = img_arr[:, :, 0], img_arr[:, :, 1], img_arr[:, :, 2]
        is_brown = np.clip((r - b - 30.0) / 40.0, 0.0, 1.0) * np.clip((185.0 - g) / 50.0, 0.0, 1.0)
        tile_arr = np.array(Image.fromarray(fur_tile_rgb).resize((size, size), Image.Resampling.BILINEAR), dtype=np.float32)
        tile_detail = tile_arr - tile_arr.mean(axis=(0, 1), keepdims=True)
        img_arr = np.clip(img_arr + 0.55 * is_brown[:, :, None] * tile_detail, 0.0, 255.0)

    return np.clip(img_arr, 0, 255).astype(np.uint8)


def _feather_ref_with_fallback(ref_rgb: np.ndarray, ref_clean_fg: np.ndarray, fallback_rgb: np.ndarray) -> np.ndarray:
    alpha_img = Image.fromarray((ref_clean_fg.astype(np.uint8) * 255), mode="L").filter(ImageFilter.GaussianBlur(radius=4.5))
    alpha = (np.array(alpha_img, dtype=np.float32) / 255.0)[:, :, None]
    alpha[ref_clean_fg] = 1.0
    return np.clip(alpha * ref_rgb.astype(np.float32) + (1.0 - alpha) * fallback_rgb.astype(np.float32), 0, 255).astype(np.uint8)


def save_debug_overlay(
    out_path: Path, verts: np.ndarray, tris: np.ndarray,
    front_rgb: np.ndarray, front_mask: np.ndarray, front_fit: tuple[float, ...],
    back_rgb: np.ndarray, back_mask: np.ndarray, back_fit: tuple[float, ...],
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    centroids = verts[tris].mean(axis=1).astype(np.float32)
    pts3d = np.vstack([verts, centroids])
    panel = 512

    def make_pair(rgb: np.ndarray, mask: np.ndarray, fit: tuple[float, ...], label: str) -> Image.Image:
        yaw, pitch, roll, persp, sx, sy, ox, oy, iou = fit
        sil = _raster_silhouette(pts3d, yaw, pitch, roll, persp, sx, sy, ox, oy, panel)
        tgt = _downsample_mask(mask, panel)
        edge = np.zeros_like(sil)
        edge[1:-1, 1:-1] = sil[1:-1, 1:-1] & (~(sil[:-2, 1:-1] & sil[2:, 1:-1] & sil[1:-1, :-2] & sil[1:-1, 2:]))
        arr = np.array(Image.fromarray(rgb, mode="RGB").resize((panel, panel), Image.Resampling.BILINEAR), dtype=np.uint8)
        comp = np.zeros((panel, panel, 3), dtype=np.uint8)
        comp[sil & tgt] = [50, 210, 120]
        comp[sil & (~tgt)] = [250, 200, 40]
        comp[tgt & (~sil)] = [240, 60, 70]
        over = arr.copy()
        over[edge] = [0, 255, 255]
        left, right = Image.fromarray(over, mode="RGB"), Image.fromarray(comp, mode="RGB")
        ImageDraw.Draw(left).text((12, 12), f"{label} Texture + Contour", fill=(255, 255, 255))
        ImageDraw.Draw(right).text((12, 12), f"{label} IoU={iou:.3f}", fill=(255, 255, 255))
        row = Image.new("RGB", (panel * 2, panel))
        row.paste(left, (0, 0))
        row.paste(right, (panel, 0))
        return row

    canvas = Image.new("RGB", (panel * 2, panel * 2))
    canvas.paste(make_pair(front_rgb, front_mask, front_fit, "FRONT"), (0, 0))
    canvas.paste(make_pair(back_rgb, back_mask, back_fit, "BACK"), (0, panel))
    canvas.save(out_path)


def build_quadrant_glb(
    pf: np.ndarray,
    verts_raw: np.ndarray,
    tris: np.ndarray,
    vcols_sem: np.ndarray,
    fur_tile: np.ndarray | None,
    front_rgb: np.ndarray,
    front_fit: tuple[float, ...],
    back_rgb: np.ndarray,
    back_fit: tuple[float, ...],
    out_paths: list[Path],
) -> dict[str, Any]:
    smooth_vn = compute_vertex_normals(pf, tris)

    f_yaw, f_pitch, f_roll, f_persp, f_sx, f_sy, f_ox, f_oy, f_iou = front_fit
    b_yaw, b_pitch, b_roll, b_persp, b_sx, b_sy, b_ox, b_oy, b_iou = back_fit
    rm_f = _rot_zyx_matrix(f_yaw, f_pitch, f_roll)
    rm_b = _rot_zyx_matrix(b_yaw, b_pitch, b_roll)
    pb = verts_raw @ rm_b.T

    rm_left = _rot_zyx_matrix(-math.pi / 2.0, 0.0, 0.0)
    rm_right = _rot_zyx_matrix(+math.pi / 2.0, 0.0, 0.0)
    pl = pf @ rm_left.T
    pr = pf @ rm_right.T

    def fit_ortho_box(p_pts: np.ndarray) -> tuple[float, float, float, float, float]:
        xmin, xmax = float(p_pts[:, 0].min()), float(p_pts[:, 0].max())
        ymin, ymax = float(p_pts[:, 1].min()), float(p_pts[:, 1].max())
        s = 0.86 / max(xmax - xmin, ymax - ymin, 1e-4)
        return (0.0, s, s, 0.5 - s * 0.5 * (xmin + xmax), 0.5 - s * 0.5 * (ymin + ymax))

    l_proj = fit_ortho_box(pl)
    r_proj = fit_ortho_box(pr)

    left_rgb = _rasterize_semantic_ortho(pf, tris, vcols_sem, fur_tile, rm_left, l_proj, size=1024)
    right_rgb = _rasterize_semantic_ortho(pf, tris, vcols_sem, fur_tile, rm_right, r_proj, size=1024)

    atlas = Image.new("RGB", (2048, 2048))
    atlas.paste(Image.fromarray(front_rgb, mode="RGB").resize((1024, 1024), Image.Resampling.LANCZOS), (0, 0))
    atlas.paste(Image.fromarray(back_rgb, mode="RGB").resize((1024, 1024), Image.Resampling.LANCZOS), (1024, 0))
    atlas.paste(Image.fromarray(left_rgb, mode="RGB").resize((1024, 1024), Image.Resampling.LANCZOS), (0, 1024))
    atlas.paste(Image.fromarray(right_rgb, mode="RGB").resize((1024, 1024), Image.Resampling.LANCZOS), (1024, 1024))

    tex_buf = io.BytesIO()
    atlas.save(tex_buf, format="JPEG", quality=93, optimize=True)
    tex_bytes = tex_buf.getvalue()

    # Diffused smooth vertex-normal quadrant assignment (eliminates jagged camo side patchwork)
    src, dst, deg = _build_adj(len(pf), tris)
    vn_diff = smooth_vn.copy()
    for _ in range(14):
        acc = np.zeros_like(vn_diff)
        np.add.at(acc, src, vn_diff[dst])
        blended = 0.45 * vn_diff + 0.55 * (acc / deg)
        vn_diff = (blended / np.maximum(np.linalg.norm(blended, axis=1, keepdims=True), 1e-8)).astype(np.float32)

    tri_nd = (vn_diff[tris[:, 0]] + vn_diff[tris[:, 1]] + vn_diff[tris[:, 2]]) / 3.0
    tri_nd = tri_nd / np.maximum(np.linalg.norm(tri_nd, axis=1, keepdims=True), 1e-12)

    q_front = tri_nd[:, 2] >= 0.40
    q_back = tri_nd[:, 2] <= -0.40
    q_left = (~q_front) & (~q_back) & (tri_nd[:, 0] < 0.0)
    q_right = (~q_front) & (~q_back) & (tri_nd[:, 0] >= 0.0)

    v_oriented = pf.astype(np.float32).copy()
    vmin, vmax = v_oriented.min(axis=0), v_oriented.max(axis=0)
    scale = 1.65 / max(float(vmax[1] - vmin[1]), 1e-4)
    cx, cz = 0.5 * float(vmin[0] + vmax[0]), 0.5 * float(vmin[2] + vmax[2])
    v_oriented[:, 0] = (v_oriented[:, 0] - cx) * scale
    v_oriented[:, 1] = (v_oriented[:, 1] - float(vmin[1])) * scale
    v_oriented[:, 2] = (v_oriented[:, 2] - cz) * scale

    def to_quad(u_local: np.ndarray, v_local_up: np.ndarray, qx: float, qy: float) -> np.ndarray:
        u = np.clip(u_local, 0.006, 0.994) * 0.488 + 0.006 + qx
        v = np.clip(1.0 - v_local_up, 0.006, 0.994) * 0.488 + 0.006 + qy
        return np.stack([u, v], axis=1).astype(np.float32)

    fu, fv = _project_points(pf, f_persp, f_sx, f_sy, f_ox, f_oy)
    bu, bv = _project_points(pb, b_persp, b_sx, b_sy, b_ox, b_oy)
    lu, lv = _project_points(pl, *l_proj)
    ru, rv = _project_points(pr, *r_proj)

    uv_quads = [
        (q_front, to_quad(fu, fv, 0.0, 0.0)),
        (q_back,  to_quad(bu, bv, 0.5, 0.0)),
        (q_left,  to_quad(lu, lv, 0.0, 0.5)),
        (q_right, to_quad(ru, rv, 0.5, 0.5)),
    ]

    pos_parts, nrm_parts, uv_parts, tri_parts = [], [], [], []
    vert_cursor, counts = 0, []
    for mask_q, uv_arr in uv_quads:
        q_tris = tris[mask_q]
        counts.append(int(len(q_tris)))
        if len(q_tris) == 0:
            continue
        used = np.unique(q_tris)
        remap = np.full(len(v_oriented), -1, dtype=np.int32)
        remap[used] = np.arange(vert_cursor, vert_cursor + len(used), dtype=np.int32)
        pos_parts.append(v_oriented[used])
        nrm_parts.append(smooth_vn[used])
        uv_parts.append(uv_arr[used])
        tri_parts.append(remap[q_tris])
        vert_cursor += len(used)

    out_pos = np.vstack(pos_parts).astype(np.float32)
    out_nrm = np.vstack(nrm_parts).astype(np.float32)
    out_uv = np.vstack(uv_parts).astype(np.float32)
    out_tris = np.vstack(tri_parts).astype(np.uint32).reshape(-1)
    pos_bytes, nrm_bytes, uv_bytes, idx_bytes = out_pos.tobytes(), out_nrm.tobytes(), out_uv.tobytes(), out_tris.tobytes()

    def pad4(b: bytes, fill: bytes = b"\x00") -> bytes:
        return b + fill * ((4 - (len(b) % 4)) % 4)

    off_pos = 0
    off_nrm = len(pos_bytes)
    off_uv = off_nrm + len(nrm_bytes)
    off_idx = off_uv + len(uv_bytes)
    off_tex = off_idx + len(idx_bytes)
    bin_chunk = pad4(pos_bytes + nrm_bytes + uv_bytes + idx_bytes + tex_bytes, b"\x00")

    pmin, pmax = [float(x) for x in out_pos.min(axis=0)], [float(x) for x in out_pos.max(axis=0)]
    v_count, i_count = len(out_pos), len(out_tris)

    gltf_json = {
        "asset": {"version": "2.0", "generator": "Zopalish 4-Quadrant Semantic UV Baker V26.3"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "ZolaSaola", "mesh": 0}],
        "meshes": [{"name": "ZolaSaolaMesh", "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3, "material": 0}]}],
        "materials": [{"name": "ZolaPBR", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0, "roughnessFactor": 0.85}, "doubleSided": True}],
        "textures": [{"sampler": 0, "source": 0}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        "images": [{"bufferView": 4, "mimeType": "image/jpeg", "name": "ZolaQuadAtlas2K"}],
        "buffers": [{"byteLength": len(bin_chunk)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": off_pos, "byteLength": len(pos_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": off_nrm, "byteLength": len(nrm_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": off_uv, "byteLength": len(uv_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": off_idx, "byteLength": len(idx_bytes), "target": 34963},
            {"buffer": 0, "byteOffset": off_tex, "byteLength": len(tex_bytes)},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": v_count, "type": "VEC3", "min": pmin, "max": pmax},
            {"bufferView": 1, "componentType": 5126, "count": v_count, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": v_count, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5125, "count": i_count, "type": "SCALAR"},
        ],
    }
    json_bytes = pad4(json.dumps(gltf_json, separators=(",", ":")).encode("utf-8"), b" ")
    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_chunk)
    glb_bytes = (
        struct.pack("<III", 0x46546C67, 2, total_len)
        + struct.pack("<II", len(json_bytes), 0x4E4F534A)
        + json_bytes
        + struct.pack("<II", len(bin_chunk), 0x004E4942)
        + bin_chunk
    )
    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(glb_bytes)

    return {
        "vertices": int(v_count), "triangles": int(i_count // 3),
        "quadrant_tris": {"front": counts[0], "back": counts[1], "left": counts[2], "right": counts[3]},
        "front_iou": round(f_iou, 4), "back_iou": round(b_iou, 4),
        "atlas_size": "2048x2048", "size_bytes": len(glb_bytes),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Bake 4-Quadrant Semantic 2K UV Texture onto organic 3D ZOLA GLB")
    parser.add_argument("--raw-glb", type=Path, default=DEFAULT_RAW_GLB)
    parser.add_argument("--front-img", type=Path, default=DEFAULT_FRONT_IMG)
    parser.add_argument("--back-img", type=Path, default=None)
    parser.add_argument("--debug-img", type=Path, default=DEFAULT_DEBUG_IMG)
    parser.add_argument("--out", type=Path, nargs="*", default=[DEFAULT_OUT_STUDIO, DEFAULT_OUT_PUBLIC])
    args = parser.parse_args()

    verts, tris, vcols = load_glb_mesh(args.raw_glb)
    verts, tris, vcols = weld_and_taubin_smooth(verts, tris, vcols=vcols, iterations=4, lam=0.35, mu=-0.36)
    if vcols is None:
        vcols = np.full((len(verts), 3), 0.5, dtype=np.float32)

    front_rgb_bled, front_mask, front_clean = load_clean_foreground_texture(args.front_img, size=1024, erode_px=4, bleed_px=28)

    yaws_all = np.linspace(0.0, 2.0 * math.pi, 72, endpoint=False)
    pitches_front = np.array([-0.14, 0.0, 0.12], dtype=np.float32)
    front_fit = fit_projection(
        verts, tris, front_mask, yaws_all, pitches_front,
        persp_candidates=(-0.08, 0.0, 0.08), pitch_bounds=(-0.18, 0.18), persp_bounds=(-0.12, 0.14), grid=192,
    )
    flip_yaws = np.linspace(front_fit[0] + math.pi - 0.25, front_fit[0] + math.pi + 0.25, 11)
    flip_fit = fit_projection(verts, tris, front_mask, flip_yaws, pitches_front, persp_candidates=(-0.08, 0.0, 0.08), pitch_bounds=(-0.18, 0.18), persp_bounds=(-0.12, 0.14), grid=192)
    if flip_fit[8] >= front_fit[8] - 0.03 and _color_mse_score(verts, tris, vcols, front_rgb_bled, flip_fit) < _color_mse_score(verts, tris, vcols, front_rgb_bled, front_fit) * 0.85:
        front_fit = flip_fit
    print(f"FRONT FIT: yaw={front_fit[0]:.3f}, pitch={front_fit[1]:.3f}, persp={front_fit[3]:.3f}, IoU={front_fit[8]:.4f}")

    rm_f = _rot_zyx_matrix(front_fit[0], front_fit[1], front_fit[2])
    pf = smooth_back_hemisphere(verts @ rm_f.T, tris)
    vcols_sem = _synthesize_semantic_vertex_colors(pf, vcols, front_rgb_bled)

    f_fallback = _rasterize_semantic_ortho(
        pf, tris, vcols_sem, None, np.eye(3, dtype=np.float32),
        (front_fit[3], front_fit[4], front_fit[5], front_fit[6], front_fit[7]), size=1024,
    )
    front_final = _feather_ref_with_fallback(front_rgb_bled, front_clean, f_fallback)

    fur_tile = None
    if args.back_img is not None and args.back_img.is_file():
        back_rgb_bled, back_mask, back_clean = load_clean_foreground_texture(args.back_img, size=1024, erode_px=4, bleed_px=28)
        # Sample clean tileable fur patch from back of head [y 360..470, x 430..570]
        patch = Image.fromarray(back_rgb_bled[360:470, 430:570], mode="RGB").resize((256, 256), Image.Resampling.BICUBIC)
        fur_tile = np.tile(np.array(patch, dtype=np.uint8), (4, 4, 1))

        yaws_back = np.linspace(front_fit[0] + math.pi - 0.12, front_fit[0] + math.pi + 0.12, 11)
        pitches_back = np.array([-0.06, 0.0, 0.06], dtype=np.float32)
        back_fit = fit_projection(
            verts, tris, back_mask, yaws_back, pitches_back,
            persp_candidates=(-0.04, 0.0, 0.04), pitch_bounds=(-0.08, 0.08), persp_bounds=(-0.06, 0.06), grid=192,
        )
        print(f"BACK FIT: yaw={back_fit[0]:.3f}, pitch={back_fit[1]:.3f}, persp={back_fit[3]:.3f}, IoU={back_fit[8]:.4f}")
        rm_b = _rot_zyx_matrix(back_fit[0], back_fit[1], back_fit[2])
        b_rel_pf = rm_b @ rm_f.T
        b_fallback = _rasterize_semantic_ortho(
            pf, tris, vcols_sem, fur_tile, b_rel_pf,
            (back_fit[3], back_fit[4], back_fit[5], back_fit[6], back_fit[7]), size=1024,
        )
        back_final = _feather_ref_with_fallback(back_rgb_bled, back_clean, b_fallback)
    else:
        back_final = front_final[:, ::-1, :].copy()
        back_mask = front_mask[:, ::-1].copy()
        back_fit = (front_fit[0] + math.pi, -front_fit[1], -front_fit[2], front_fit[3], front_fit[4], front_fit[5], 1.0 - front_fit[6], front_fit[7], front_fit[8])

    save_debug_overlay(args.debug_img, verts, tris, front_final, front_mask, front_fit, back_final, back_mask, back_fit)
    stats = build_quadrant_glb(pf, verts, tris, vcols_sem, fur_tile, front_final, front_fit, back_final, back_fit, list(args.out))
    print("BAKE_UV_GLB_OK:", json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
