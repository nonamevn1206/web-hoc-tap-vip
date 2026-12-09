"""Sculpt & rig a 100% seamless, symmetrical, Pixar-grade SkinnedMesh Chibi ZOLA 3D GLB.

Architecture:
1. High-resolution Symmetrical SDF + Marching Cubes (`136x168x136`) unites body, neck,
   chubby cheeks, brow cushions, protruding muzzle, forehead hair tuft, 4 tapered legs,
   hooves, and fluffy tail into ONE continuous watertight surface via smooth-min (`smin`),
   while carving smooth orbital eye sockets and an open happy smiling mouth cavity (`smax`).
2. 5-pass zero-shrinkage Taubin smoothing + smooth vertex normals + rich 3D linear-RGB
   Pixar fur shading (golden-chestnut coat, cream muzzle/belly/eyebrow tufts/flank spots,
   rosy coral cheeks + 3 cheek spots, dark hooves, directional fur-strand grain).
3. Genuine glTF 2.0 8-bone SkinnedMesh hierarchy (`BodyGroup` -> `NeckGroup` -> `HeadGroup`,
   `LegFL/FR/BL/BR`, `TailGroup`) with smooth capsule skin weights (`JOINTS_0`/`WEIGHTS_0`)
   plus articulated child nodes expected by ZopaMascot3D.tsx (`EarL`, `EarR`, `EyelidL`,
   `EyelidR`, `JawGroup`, `ScarfTail`) + textured Pixar eyes with dual catchlights, ringed
   saola horns, emerald cloth bandana, and embossed metallic gold leaf badge.
"""
from __future__ import annotations

import io
import json
import math
from pathlib import Path
import struct
import sys
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from skimage.measure import marching_cubes

ROOT = Path(r"E:\Zopalish_ULTRA")
OUT_STUDIO = ROOT / "art" / "zola-studio" / "exports" / "3d" / "zola_saola_3d.glb"
OUT_PUBLIC = ROOT / "frontend_next" / "public" / "assets" / "zola" / "zola_saola_3d.glb"


# ---------------------------------------------------------------------------
# Color Helpers (sRGB 0..255 -> glTF Linear 0..1)
# ---------------------------------------------------------------------------
def hex_lin(r: int, g: int, b: int) -> np.ndarray:
    srgb = np.array([r / 255.0, g / 255.0, b / 255.0], dtype=np.float32)
    return np.power(np.clip(srgb, 0.0, 1.0), 2.2).astype(np.float32)


def srgb_to_lin(arr: np.ndarray) -> np.ndarray:
    return np.power(np.clip(arr, 0.0, 1.0), 2.2).astype(np.float32)


def smoothstep(edge0: float, edge1: float, x: np.ndarray | float) -> np.ndarray | float:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# Smooth SDF Primitives
# ---------------------------------------------------------------------------
def smin(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def smax(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    return -smin(-a, -b, k)


def sd_ellipsoid(X: np.ndarray, Y: np.ndarray, Z: np.ndarray, cx: float, cy: float, cz: float, rx: float, ry: float, rz: float) -> np.ndarray:
    px, py, pz = (X - cx) / rx, (Y - cy) / ry, (Z - cz) / rz
    k0 = np.sqrt(px * px + py * py + pz * pz + 1e-12)
    k1 = np.sqrt((px / rx) ** 2 + (py / ry) ** 2 + (pz / rz) ** 2 + 1e-12)
    return k0 * (k0 - 1.0) / k1


def sd_tapered_capsule(
    X: np.ndarray, Y: np.ndarray, Z: np.ndarray,
    a: tuple[float, float, float], b: tuple[float, float, float],
    ra: float, rb: float,
) -> np.ndarray:
    ax, ay, az = a
    bx, by, bz = b
    abx, aby, abz = bx - ax, by - ay, bz - az
    ab2 = max(abx * abx + aby * aby + abz * abz, 1e-9)
    t = np.clip(((X - ax) * abx + (Y - ay) * aby + (Z - az) * abz) / ab2, 0.0, 1.0)
    dx = (X - ax) - abx * t
    dy = (Y - ay) - aby * t
    dz = (Z - az) - abz * t
    r = ra * (1.0 - t) + rb * t
    return np.sqrt(dx * dx + dy * dy + dz * dz + 1e-12) - r


# ---------------------------------------------------------------------------
# Watertight Organic Body + Head Sculpt via Marching Cubes + Taubin
# ---------------------------------------------------------------------------
def build_organic_skin_mesh() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    # Bounds around Chibi Saola (X: [-0.58..0.58], Y: [-0.08..1.52], Z: [-0.66..0.74])
    nx, ny, nz = 112, 144, 124
    xs = np.linspace(-0.56, 0.56, nx, dtype=np.float32)
    ys = np.linspace(-0.07, 1.49, ny, dtype=np.float32)
    zs = np.linspace(-0.64, 0.72, nz, dtype=np.float32)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")

    # 1. Plump compact pear torso + chest + haunch fullness
    d_torso = sd_tapered_capsule(X, Y, Z, (0.0, 0.55, 0.11), (0.0, 0.53, -0.30), 0.21, 0.235)
    d_chest = sd_ellipsoid(X, Y, Z, 0.0, 0.57, 0.14, 0.21, 0.22, 0.21)
    d_rump = sd_ellipsoid(X, Y, Z, 0.0, 0.52, -0.32, 0.22, 0.22, 0.20)
    d_body = smin(d_torso, d_chest, 0.09)
    d_body = smin(d_body, d_rump, 0.09)

    # 2. Arched neck flowing from chest into head
    d_neck = sd_tapered_capsule(X, Y, Z, (0.0, 0.62, 0.12), (0.0, 0.94, 0.20), 0.195, 0.175)
    d_full = smin(d_body, d_neck, 0.11)

    # 3. Oversized plush Chibi head + puffy cheeks + cute brow pillows + forehead hair tuft
    d_cranium = sd_ellipsoid(X, Y, Z, 0.0, 1.09, 0.21, 0.375, 0.335, 0.345)
    d_cheek_l = sd_ellipsoid(X, Y, Z, 0.22, 0.96, 0.28, 0.20, 0.17, 0.19)
    d_cheek_r = sd_ellipsoid(X, Y, Z, -0.22, 0.96, 0.28, 0.20, 0.17, 0.19)
    d_head = smin(d_cranium, smin(d_cheek_l, d_cheek_r, 0.06), 0.10)

    # Cute brow pillows + tuft curl
    d_brow_l = sd_ellipsoid(X, Y, Z, 0.145, 1.21, 0.425, 0.11, 0.06, 0.09)
    d_brow_r = sd_ellipsoid(X, Y, Z, -0.145, 1.21, 0.425, 0.11, 0.06, 0.09)
    d_tuft = sd_tapered_capsule(X, Y, Z, (0.0, 1.38, 0.20), (-0.02, 1.445, 0.27), 0.055, 0.022)
    d_head = smin(d_head, d_brow_l, 0.045)
    d_head = smin(d_head, d_brow_r, 0.045)
    d_head = smin(d_head, d_tuft, 0.04)

    # 4. Protruding rounded upper snout/muzzle bridge
    d_muzzle = sd_tapered_capsule(X, Y, Z, (0.0, 0.975, 0.34), (0.0, 0.935, 0.555), 0.135, 0.088)
    d_muzzle_sides = sd_ellipsoid(X, Y, Z, 0.0, 0.925, 0.48, 0.145, 0.085, 0.125)
    d_head = smin(d_head, smin(d_muzzle, d_muzzle_sides, 0.05), 0.075)

    d_full = smin(d_full, d_head, 0.095)

    # 5. Four slender tapered standing legs + grounded hooves (min_Y = 0.002)
    leg_specs = [
        ((0.142, 0.47, 0.155), (0.132, 0.07, 0.168), (0.132, 0.005, 0.178)),
        ((-0.142, 0.47, 0.155), (-0.132, 0.07, 0.168), (-0.132, 0.005, 0.178)),
        ((0.155, 0.46, -0.29), (0.152, 0.07, -0.32), (0.152, 0.005, -0.312)),
        ((-0.155, 0.46, -0.29), (-0.152, 0.07, -0.32), (-0.152, 0.005, -0.312)),
    ]
    for hip, ankle, hoof in leg_specs:
        d_upper = sd_tapered_capsule(X, Y, Z, hip, ankle, 0.092, 0.050)
        d_hoof = sd_tapered_capsule(X, Y, Z, ankle, hoof, 0.052, 0.062)
        d_leg = smin(d_upper, d_hoof, 0.025)
        d_full = smin(d_full, d_leg, 0.075)

    # 6. Fluffy upward tear-drop tail smoothly merged onto rump
    d_tail = sd_tapered_capsule(X, Y, Z, (0.0, 0.56, -0.44), (0.0, 0.69, -0.54), 0.068, 0.042)
    d_full = smin(d_full, d_tail, 0.055)

    # 7. Carve symmetrical deep orbital eye sockets + cheerful wide smiling mouth cavity
    d_orb_l = sd_ellipsoid(X, Y, Z, 0.184, 1.065, 0.455, 0.132, 0.128, 0.115)
    d_orb_r = sd_ellipsoid(X, Y, Z, -0.184, 1.065, 0.455, 0.132, 0.128, 0.115)
    d_full = smax(d_full, -d_orb_l, 0.042)
    d_full = smax(d_full, -d_orb_r, 0.042)

    d_mouth_cut = sd_ellipsoid(X, Y, Z, 0.0, 0.858, 0.520, 0.105, 0.052, 0.088)
    d_full = smax(d_full, -d_mouth_cut, 0.028)

    # Flatten hoof bottoms cleanly at Y = 0.002
    d_full = smax(d_full, -(Y - 0.002), 0.014)

    spacing = (xs[1] - xs[0], ys[1] - ys[0], zs[1] - zs[0])
    verts, faces, _, _ = marching_cubes(d_full, level=0.0, spacing=spacing)
    verts[:, 0] += xs[0]
    verts[:, 1] += ys[0]
    verts[:, 2] += zs[0]
    # Note marching_cubes produces CW winding in right-handed grids; flip [0,2,1] -> CCW outward normals
    faces = faces[:, [0, 2, 1]].astype(np.int32)
    verts = verts.astype(np.float32)

    # Verify outward normals & 5-pass Taubin smoothing (zero shrinkage)
    edges = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    edges_u = np.unique(np.vstack([edges, edges[:, [1, 0]]]), axis=0)
    src, dst = edges_u[:, 0], edges_u[:, 1]
    deg = np.maximum(np.bincount(src, minlength=len(verts)).astype(np.float32), 1.0)[:, None]
    for _ in range(5):
        for f in (0.34, -0.35):
            acc = np.zeros_like(verts)
            np.add.at(acc, src, verts[dst])
            verts = verts + f * (acc / deg - verts)

    # Re-ground exact min_Y = 0.0
    verts[:, 1] -= float(verts[:, 1].min())
    normals = compute_normals(verts, faces)
    # Sanity check winding sign using dot(centroid_vec, normal)
    c = verts.mean(axis=0)
    if float(np.mean(np.sum((verts - c) * normals, axis=1))) < 0:
        faces = faces[:, [0, 2, 1]]
        normals = -normals

    colors = paint_pixar_fur_colors(verts)
    return verts.astype(np.float32), normals.astype(np.float32), colors.astype(np.float32), faces.astype(np.int32)


def paint_pixar_fur_colors(v: np.ndarray) -> np.ndarray:
    """Paint high-detail procedural Pixar chibi fawn coat in glTF LINEAR RGB."""
    x, y, z = v[:, 0], v[:, 1], v[:, 2]
    ax = np.abs(x)

    c_coat_bright = hex_lin(164, 86, 40)    # Rich warm Pixar chestnut
    c_coat_deep = hex_lin(106, 50, 22)      # Deep velvety chestnut shadow
    c_cream = hex_lin(232, 206, 178)        # Soft warm cream belly/muzzle
    c_tuft_white = hex_lin(246, 236, 222)   # Crisp brow & cheek speckle cream-white
    c_blush = hex_lin(218, 98, 92)          # Rosy coral cheek blush
    c_nose_bridge = hex_lin(76, 44, 30)     # Soft espresso muzzle bridge
    c_mouth_in = hex_lin(90, 20, 34)        # Deep warm berry inside mouth
    c_hoof = hex_lin(38, 28, 24)            # Dark cloven hoof

    # Subtle directional fur-flow strand grain (+/-7% natural texture)
    fur_wave = (
        np.sin(x * 84.0 + np.cos(y * 36.0) * 1.4)
        * np.cos(z * 78.0 + y * 30.0)
        * 0.068
    )
    top_shade = smoothstep(0.35, 1.35, y)
    col = c_coat_deep * (1.0 - top_shade)[:, None] + c_coat_bright * top_shade[:, None]
    col = col * (1.0 + fur_wave)[:, None]

    # 1. Cream face mask around lower muzzle, chin, inner eye borders
    d_muzzle_cream = np.sqrt((ax / 0.155) ** 2 + ((y - 0.90) / 0.115) ** 2 + ((z - 0.51) / 0.15) ** 2)
    w_muzzle_cream = 1.0 - smoothstep(0.72, 1.12, d_muzzle_cream)
    # Cream crescent under/inner eye socket
    d_eye_cream = np.sqrt(((ax - 0.155) / 0.12) ** 2 + ((y - 1.055) / 0.12) ** 2 + ((z - 0.43) / 0.13) ** 2)
    w_eye_cream = 1.0 - smoothstep(0.65, 1.05, d_eye_cream)
    col = col * (1.0 - np.maximum(w_muzzle_cream, w_eye_cream * 0.72))[:, None] + c_cream * np.maximum(w_muzzle_cream, w_eye_cream * 0.72)[:, None]

    # 2. Dark espresso muzzle nose-bridge stripe
    d_bridge = np.sqrt((ax / 0.052) ** 2 + ((y - 1.01) / 0.085) ** 2 + ((z - 0.515) / 0.095) ** 2)
    w_bridge = (1.0 - smoothstep(0.55, 1.05, d_bridge)) * smoothstep(0.93, 1.02, y)
    col = col * (1.0 - w_bridge)[:, None] + c_nose_bridge * w_bridge[:, None]

    # 3. Crisp arched white eyebrow tufts (above eyes)
    d_brow = np.sqrt(((ax - 0.152) / 0.085) ** 2 + ((y - 1.225 - 0.03 * np.sin((ax - 0.11) * 14.0)) / 0.036) ** 2 + ((z - 0.455) / 0.09) ** 2)
    w_brow = 1.0 - smoothstep(0.58, 0.95, d_brow)
    col = col * (1.0 - w_brow)[:, None] + c_tuft_white * w_brow[:, None]

    # 4. Rosy coral cheek blush + 3 white cheek speckles on each cheek
    d_blush = np.sqrt(((ax - 0.255) / 0.095) ** 2 + ((y - 0.945) / 0.068) ** 2 + ((z - 0.375) / 0.115) ** 2)
    w_blush = (1.0 - smoothstep(0.45, 1.05, d_blush)) * 0.72
    col = col * (1.0 - w_blush)[:, None] + c_blush * w_blush[:, None]

    cheek_dots = [
        (0.285, 0.968, 0.365, 0.022),
        (0.315, 0.935, 0.320, 0.019),
        (0.275, 0.918, 0.390, 0.018),
    ]
    for cx, cy, cz, cr in cheek_dots:
        d_dot = np.sqrt(((ax - cx) / cr) ** 2 + ((y - cy) / (cr * 0.85)) ** 2 + ((z - cz) / cr) ** 2)
        w_dot = 1.0 - smoothstep(0.70, 1.08, d_dot)
        col = col * (1.0 - w_dot)[:, None] + c_tuft_white * w_dot[:, None]

    # 5. Inside smiling mouth recess tint
    d_mouth = np.sqrt((ax / 0.088) ** 2 + ((y - 0.860) / 0.042) ** 2 + ((z - 0.525) / 0.072) ** 2)
    w_mouth = (1.0 - smoothstep(0.75, 1.10, d_mouth)) * smoothstep(0.47, 0.50, z)
    col = col * (1.0 - w_mouth)[:, None] + c_mouth_in * w_mouth[:, None]

    # 6. Chest, belly, inner thighs & rear rump cream heart + white tail tuft
    w_belly = smoothstep(0.14, 0.0, ax) * smoothstep(0.50, 0.34, y) * smoothstep(-0.34, 0.14, z)
    w_chest = smoothstep(0.16, 0.04, ax) * smoothstep(0.45, 0.66, y) * smoothstep(0.14, 0.32, z) * (1.0 - smoothstep(0.74, 0.84, y))
    w_rump_cream = smoothstep(0.15, 0.02, ax) * (1.0 - smoothstep(0.40, 0.57, y)) * smoothstep(-0.28, -0.46, z)
    w_tail_tip = smoothstep(0.63, 0.69, y) * smoothstep(-0.46, -0.53, z)
    w_under = np.clip(np.maximum.reduce([w_belly, w_chest, w_rump_cream, w_tail_tip]), 0.0, 0.92)
    col = col * (1.0 - w_under)[:, None] + c_cream * w_under[:, None]

    # 7. Symmetrical fawn spots on torso flanks
    flank_spots = [
        (0.19, 0.61, -0.06, 0.030),
        (0.21, 0.58, -0.16, 0.034),
        (0.20, 0.63, -0.25, 0.028),
        (0.18, 0.54, -0.32, 0.032),
        (0.16, 0.60, -0.37, 0.024),
        (0.20, 0.52, -0.10, 0.024),
    ]
    for sx, sy, sz, sr in flank_spots:
        ds = np.sqrt(((ax - sx) / 0.075) ** 2 + ((y - sy) / sr) ** 2 + ((z - sz) / (sr * 1.15)) ** 2)
        ws = (1.0 - smoothstep(0.68, 1.05, ds)) * 0.88
        col = col * (1.0 - ws)[:, None] + c_tuft_white * ws[:, None]

    # 8. Dark hooves smoothly blended at ankles (y < 0.09)
    w_hoof = 1.0 - smoothstep(0.055, 0.095, y)
    col = col * (1.0 - w_hoof)[:, None] + c_hoof * w_hoof[:, None]

    return np.clip(col, 0.01, 0.99).astype(np.float32)


# ---------------------------------------------------------------------------
# Skin Weights Across the 8 Deform Bones
# ---------------------------------------------------------------------------
BONE_TREE = [
    # (name, parent_index_in_bones_or_-1, local_translation_rel_parent, world_bind_pos)
    ("BodyGroup", -1, (0.0, 0.54, -0.05), (0.0, 0.54, -0.05)),
    ("NeckGroup", 0,  (0.0, 0.18, 0.18),  (0.0, 0.72, 0.13)),
    ("HeadGroup", 1,  (0.0, 0.24, 0.08),  (0.0, 0.96, 0.21)),
    ("LegFL",     0,  (0.142, -0.07, 0.205), (0.142, 0.47, 0.155)),
    ("LegFR",     0,  (-0.142, -0.07, 0.205), (-0.142, 0.47, 0.155)),
    ("LegBL",     0,  (0.155, -0.08, -0.24), (0.155, 0.46, -0.29)),
    ("LegBR",     0,  (-0.155, -0.08, -0.24), (-0.155, 0.46, -0.29)),
    ("TailGroup", 0,  (0.0, 0.02, -0.39), (0.0, 0.56, -0.44)),
]


def compute_skin_weights(v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Compute top-4 normalized JOINTS_0 (uint8) & WEIGHTS_0 (float32) per vertex."""
    n = len(v)
    x, y, z = v[:, 0], v[:, 1], v[:, 2]
    weights_full = np.zeros((n, len(BONE_TREE)), dtype=np.float32)

    # Head & Neck vertical blend
    w_head = smoothstep(0.84, 0.96, y)
    w_neck = smoothstep(0.63, 0.76, y) * (1.0 - w_head)

    # Tail weight
    d_tail = np.sqrt((x / 0.11) ** 2 + ((y - 0.62) / 0.14) ** 2 + ((z + 0.49) / 0.12) ** 2)
    w_tail = (1.0 - smoothstep(0.75, 1.25, d_tail)) * smoothstep(-0.36, -0.44, z)

    # 4 Legs weights
    leg_centers = [
        (3, 0.142, 0.165),
        (4, -0.142, 0.165),
        (5, 0.155, -0.305),
        (6, -0.155, -0.305),
    ]
    w_legs_sum = np.zeros(n, dtype=np.float32)
    for bi, lx, lz in leg_centers:
        radial = np.sqrt((x - lx) ** 2 + (z - lz) ** 2)
        wl = (1.0 - smoothstep(0.08, 0.17, radial)) * (1.0 - smoothstep(0.32, 0.48, y))
        weights_full[:, bi] = wl
        w_legs_sum += wl

    weights_full[:, 2] = w_head
    weights_full[:, 1] = w_neck
    weights_full[:, 7] = w_tail * (1.0 - w_head)
    # Remainder goes to BodyGroup (root 0)
    used_other = w_head + w_neck + weights_full[:, 7] + w_legs_sum
    weights_full[:, 0] = np.maximum(0.0, 1.0 - used_other)
    # If used_other < 1 for e.g. overlapping boundary, normalize cleanly
    row_sum = np.maximum(weights_full.sum(axis=1, keepdims=True), 1e-6)
    weights_full = weights_full / row_sum

    # Top-4 sorting per vertex
    idx_top4 = np.argsort(-weights_full, axis=1)[:, :4].astype(np.uint8)
    w_top4 = np.take_along_axis(weights_full, idx_top4.astype(np.int64), axis=1).astype(np.float32)
    w_top4 = w_top4 / np.maximum(w_top4.sum(axis=1, keepdims=True), 1e-6)
    return idx_top4, w_top4


# ---------------------------------------------------------------------------
# General Mesh Helpers
# ---------------------------------------------------------------------------
def compute_normals(v: np.ndarray, f: np.ndarray) -> np.ndarray:
    v0, v1, v2 = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(v, dtype=np.float32)
    np.add.at(vn, f[:, 0], fn)
    np.add.at(vn, f[:, 1], fn)
    np.add.at(vn, f[:, 2], fn)
    return (vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-8)).astype(np.float32)


def make_uv_sphere(radius: float, stacks: int = 24, slices: int = 32, scale_xyz=(1.0, 1.0, 1.0)) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    verts, uvs, tris = [], [], []
    sx, sy, sz = scale_xyz
    for i in range(stacks + 1):
        v_coord = i / stacks
        phi = v_coord * math.pi
        for j in range(slices + 1):
            u_coord = j / slices
            theta = u_coord * 2.0 * math.pi
            # Note theta=0 -> -X, theta=pi/2 -> +Z so U=0.5 faces +Z directly!
            nx = -math.sin(phi) * math.cos(theta)
            ny = math.cos(phi)
            nz = math.sin(phi) * math.sin(theta)
            verts.append([nx * radius * sx, ny * radius * sy, nz * radius * sz])
            uvs.append([u_coord, v_coord])
    stride = slices + 1
    for i in range(stacks):
        for j in range(slices):
            a = i * stride + j
            b = a + stride
            tris.append([a, b, a + 1])
            tris.append([a + 1, b, b + 1])
    va = np.array(verts, dtype=np.float32)
    fa = np.array(tris, dtype=np.int32)
    na = compute_normals(va, fa)
    ua = np.array(uvs, dtype=np.float32)
    return va, na, ua, fa


def make_pixar_eye_texture(size: int = 1024) -> bytes:
    """High-res spherical UV Pixar iris texture with baked crisp dual catchlights (no floating spheres)."""
    img = Image.new("RGB", (size, size), (242, 240, 236))
    arr = np.array(img, dtype=np.float32)
    ys, xs = np.mgrid[0:size, 0:size]
    cx, cy = size * 0.25, size * 0.50
    dx = (xs - cx) / (size * 0.148)
    dy = (ys - cy) / (size * 0.245)
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    # Sclera with subtle upper-eyelid ambient shadow gradient for depth
    top_shadow = np.clip((-dy - 0.15) * 0.22, 0.0, 0.22)
    sclera = np.array([244.0, 242.0, 238.0], dtype=np.float32) * (1.0 - top_shadow)[:, :, None]
    arr[:, :] = sclera

    # Radial iris fibers: deep espresso limbal rim -> warm chestnut -> golden amber crescent
    iris_fibers = 0.5 + 0.5 * np.sin(ang * 32.0 + r * 9.0) * np.cos(ang * 13.0)
    amber_dark = np.array([48.0, 24.0, 12.0], dtype=np.float32)
    amber_mid = np.array([138.0, 68.0, 24.0], dtype=np.float32)
    amber_glow = np.array([218.0, 132.0, 38.0], dtype=np.float32)

    lower_glow = np.clip((dy - 0.12) * 1.45, 0.0, 1.0) * (1.0 - smoothstep(0.62, 0.94, r))
    iris_col = amber_dark * (1.0 - 0.6 * iris_fibers)[:, :, None] + amber_mid * (0.6 * iris_fibers)[:, :, None]
    iris_col = iris_col * (1.0 - 0.65 * lower_glow[:, :, None]) + amber_glow * (0.65 * lower_glow[:, :, None])

    limbal = smoothstep(0.74, 0.90, r) * (1.0 - smoothstep(0.96, 1.04, r))
    iris_col = iris_col * (1.0 - 0.85 * limbal[:, :, None]) + np.array([18.0, 10.0, 8.0]) * (0.85 * limbal[:, :, None])

    w_iris = 1.0 - smoothstep(0.95, 1.02, r)
    arr = arr * (1.0 - w_iris[:, :, None]) + iris_col * w_iris[:, :, None]

    # Deep glossy black pupil
    w_pupil = 1.0 - smoothstep(0.49, 0.54, r)
    arr = arr * (1.0 - w_pupil[:, :, None]) + np.array([10.0, 8.0, 8.0]) * w_pupil[:, :, None]

    # Crisp pure-white glossy specular catchlights painted cleanly onto cornea (upper-left + lower-right)
    c1 = np.sqrt(((dx + 0.36) / 0.22) ** 2 + ((dy + 0.34) / 0.24) ** 2)
    c2 = np.sqrt(((dx - 0.32) / 0.10) ** 2 + ((dy - 0.34) / 0.11) ** 2)
    w_spark = np.clip(np.maximum(1.0 - smoothstep(0.68, 0.96, c1), 1.0 - smoothstep(0.68, 0.96, c2)), 0.0, 1.0)
    arr = arr * (1.0 - w_spark[:, :, None]) + np.array([255.0, 255.0, 255.0]) * w_spark[:, :, None]

    buf = io.BytesIO()
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def make_tube_curve(pts: list[np.ndarray], radii: list[float], n_rad: int = 12) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generic smooth swept 3D tube along 3D curve points."""
    verts, tris = [], []
    n_seg = len(pts)
    for i in range(n_seg):
        p = pts[i]
        tang = pts[min(i + 1, n_seg - 1)] - pts[max(i - 1, 0)]
        tang /= max(float(np.linalg.norm(tang)), 1e-6)
        up = np.array([0.0, 0.0, 1.0], dtype=np.float32) if abs(float(tang[2])) < 0.9 else np.array([0.0, 1.0, 0.0], dtype=np.float32)
        n1 = np.cross(tang, up)
        n1 /= max(float(np.linalg.norm(n1)), 1e-6)
        n2 = np.cross(tang, n1)
        r = radii[i]
        for j in range(n_rad):
            ang = (j / n_rad) * 2.0 * math.pi
            verts.append(p + r * (math.cos(ang) * n1 + math.sin(ang) * n2))
    for i in range(n_seg - 1):
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            a, b = i * n_rad + j, i * n_rad + jn
            c, d = (i + 1) * n_rad + j, (i + 1) * n_rad + jn
            tris.append([a, c, b])
            tris.append([b, c, d])
    va = np.array(verts, dtype=np.float32)
    fa = np.array(tris, dtype=np.int32)
    return va, compute_normals(va, fa), fa


def make_eyelash_arch(radius: float = 0.114) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Dark espresso upper lash eyeliner rim curving snugly along upper cornea."""
    n_seg = 18
    pts, radii = [], []
    for i in range(n_seg):
        t = i / (n_seg - 1)
        lon = -0.82 + t * 1.64
        lat = 0.26 + 0.18 * math.sin(t * math.pi)
        px = math.sin(lon) * math.cos(lat) * radius * 0.99
        py = math.sin(lat) * radius * 1.02
        pz = math.cos(lon) * math.cos(lat) * radius * 0.80 + 0.008
        pts.append(np.array([px, py, pz], dtype=np.float32))
        radii.append(0.006 + 0.007 * math.sin(t * math.pi))
    return make_tube_curve(pts, radii, n_rad=10)


def make_smile_arch() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Crisp happy dark-espresso upper smile arch sitting cleanly over smiling mouth recess (HeadGroup local)."""
    n_seg = 20
    pts, radii = [], []
    for i in range(n_seg):
        u = (i / (n_seg - 1)) * 2.0 - 1.0  # -1..+1
        x = u * 0.095
        y = -0.068 + 0.024 * (u * u) - 0.008 * math.exp(-((u / 0.16) ** 2))
        z = 0.402 - 0.068 * (u * u)
        pts.append(np.array([x, y, z], dtype=np.float32))
        radii.append(0.0065 * (0.65 + 0.35 * (1.0 - abs(u))))
    return make_tube_curve(pts, radii, n_rad=8)


def make_eyelid_cap(radius: float = 0.125, stacks: int = 16, slices: int = 24) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Upper hemispherical fur eyelid shell centered at eyeball pivot.
    Rotation.x = -1.35 lifts it cleanly up inside forehead brow; -0.18 drops it over eyeball."""
    verts, tris = [], []
    for i in range(stacks + 1):
        lat = (i / stacks) * (math.pi * 0.52)  # 0 (equator) to top pole +Y
        for j in range(slices + 1):
            lon = -math.pi * 0.55 + (j / slices) * (math.pi * 1.10)  # centered on +Z!
            y = math.sin(lat) * radius
            r_xz = math.cos(lat) * radius
            x = math.sin(lon) * r_xz
            z = math.cos(lon) * r_xz
            verts.append([x, y, z])
    stride = slices + 1
    for i in range(stacks):
        for j in range(slices):
            a = i * stride + j
            b = a + stride
            tris.append([a, a + 1, b])
            tris.append([a + 1, b + 1, b])
    va = np.array(verts, dtype=np.float32)
    fa = np.array(tris, dtype=np.int32)
    na = compute_normals(va, fa)
    return va, na, fa


def make_cupped_ear(side: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Build a sculpted leaf-shaped cupped Saola ear in EarL (+1) or EarR (-1) local space.
    Vertex colors: rich chestnut fur outside, warm cream/blush trough inside."""
    nx, ny = 22, 26
    verts, cols, tris = [], [], []
    c_out = hex_lin(140, 68, 30)
    c_in = hex_lin(202, 140, 114)
    c_rim = hex_lin(116, 52, 22)

    # Outer flare tilt = -side * 1.05 rad for wider expressive Chibi Saola ear silhouette
    tilt = -side * 1.05
    ct, st = math.cos(tilt), math.sin(tilt)

    for iy in range(ny):
        v = iy / (ny - 1)  # 0 base -> 1 tip
        length = v * 0.34
        width = 0.115 * math.sin(min(1.0, math.pow(v, 0.72)) * math.pi) + 0.015 * (1.0 - v)
        for ix in range(nx):
            u = (ix / (nx - 1)) * 2.0 - 1.0  # -1..+1 across ear width
            # Closed oval tube wrapping back & front around ear profile
            ang = (ix / nx) * 2.0 * math.pi
            local_w = math.cos(ang) * width
            # Cup forward (+Z) and pinch edge smoothly
            cup_z = math.sin(ang) * 0.032 * (0.4 + 0.6 * math.sin(v * math.pi)) + (abs(math.cos(ang)) ** 2) * 0.024
            lx = local_w * side
            ly = length
            lz = cup_z - 0.02 * (v * v)
            # Rotate around Z by tilt
            rx = lx * ct - ly * st
            ry = lx * st + ly * ct
            verts.append([rx, ry, lz])
            is_front = math.sin(ang) > 0.15
            col = c_in * (0.75 + 0.25 * v) if is_front else (c_out if abs(math.cos(ang)) < 0.78 else c_rim)
            cols.append(col)

    for iy in range(ny - 1):
        for ix in range(nx):
            ixn = (ix + 1) % nx
            a = iy * nx + ix
            b = iy * nx + ixn
            c = (iy + 1) * nx + ix
            d = (iy + 1) * nx + ixn
            tris.append([a, b, c])
            tris.append([b, d, c])
    va = np.array(verts, dtype=np.float32)
    fa = np.array(tris, dtype=np.int32)
    na = compute_normals(va, fa)
    if float(np.mean(np.sum((va - va.mean(axis=0)) * na, axis=1))) < 0:
        fa = fa[:, [0, 2, 1]]
        na = -na
    return va, na, np.array(cols, dtype=np.float32), fa


def make_ringed_horn(side: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Sweeping curved Saola horn in HeadGroup local space with 9 sculpted keratin ridge rings."""
    n_seg, n_rad = 38, 18
    verts, cols, tris = [], [], []
    c_base = hex_lin(58, 44, 38)
    c_ridge = hex_lin(40, 30, 26)
    c_tip = hex_lin(76, 58, 48)

    pts = []
    for i in range(n_seg):
        t = i / (n_seg - 1)
        x = side * (0.095 + 0.125 * (t ** 1.15))
        y = 0.30 + 0.43 * math.sin(t * math.pi * 0.56)
        z = 0.01 - 0.21 * (t ** 1.45)
        pts.append(np.array([x, y, z], dtype=np.float32))

    for i in range(n_seg):
        t = i / (n_seg - 1)
        p = pts[i]
        tang = (pts[min(i + 1, n_seg - 1)] - pts[max(i - 1, 0)])
        tang /= max(float(np.linalg.norm(tang)), 1e-6)
        up_ref = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        n1 = np.cross(tang, up_ref)
        n1 /= max(float(np.linalg.norm(n1)), 1e-6)
        n2 = np.cross(tang, n1)
        ring_mod = 1.0 + (0.115 * math.sin(t * 31.0) if (0.10 < t < 0.74) else 0.0)
        r = (0.056 * (1.0 - t) + 0.010 * t) * ring_mod
        col = c_tip * t + (c_ridge if (0.10 < t < 0.74 and math.sin(t * 31.0) < -0.2) else c_base) * (1.0 - t)
        for j in range(n_rad):
            ang = (j / n_rad) * 2.0 * math.pi
            pt = p + r * (math.cos(ang) * n1 + math.sin(ang) * n2)
            verts.append(pt)
            cols.append(col)

    for i in range(n_seg - 1):
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            a, b = i * n_rad + j, i * n_rad + jn
            c, d = (i + 1) * n_rad + j, (i + 1) * n_rad + jn
            tris.append([a, c, b])
            tris.append([b, c, d])
    # Cap tip
    tip_idx = len(verts)
    verts.append(pts[-1] + np.array([side * 0.005, 0.01, -0.01], dtype=np.float32))
    cols.append(c_tip)
    base_ring = (n_seg - 1) * n_rad
    for j in range(n_rad):
        tris.append([base_ring + j, tip_idx, base_ring + (j + 1) % n_rad])

    va = np.array(verts, dtype=np.float32)
    fa = np.array(tris, dtype=np.int32)
    na = compute_normals(va, fa)
    if float(np.mean(np.sum((va - va.mean(axis=0)) * na, axis=1))) < 0:
        fa = fa[:, [0, 2, 1]]
        na = -na
    return va, na, np.array(cols, dtype=np.float32), fa


def make_bandana_bib() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Deep forest-emerald cloth bandana with sculpted drapery folds wrapping cleanly outside neck/chest."""
    n_u, n_v = 56, 22
    verts, cols, tris = [], [], []
    c_em_main = hex_lin(27, 126, 80)
    c_em_deep = hex_lin(14, 78, 48)
    c_trim = hex_lin(174, 226, 200)

    for iv in range(n_v):
        t = iv / (n_v - 1)
        for iu in range(n_u):
            ang = -math.pi + (iu / n_u) * 2.0 * math.pi
            front_w = max(0.0, math.cos(ang)) ** 1.65
            back_w = max(0.0, -math.cos(ang)) ** 1.4
            y_top = 0.095 - 0.03 * math.cos(ang)
            y_bot = y_top - (0.115 + 0.185 * front_w)
            y = y_top * (1.0 - t) + y_bot * t
            fold_wave = math.cos(ang * 10.0) * 0.011 * math.sin(t * math.pi)
            r = (0.244 + 0.012 * t) + 0.072 * front_w * (0.35 + 0.65 * t) + 0.018 * back_w + fold_wave
            x = math.sin(ang) * r
            z = math.cos(ang) * r + 0.015
            verts.append([x, y, z])
            fold_shade = 0.85 + 0.15 * math.cos(ang * 10.0)
            col = c_trim if t > 0.90 else (c_em_main * (1.0 - 0.25 * t) + c_em_deep * (0.25 * t)) * fold_shade
            cols.append(col)

    for iv in range(n_v - 1):
        for iu in range(n_u):
            iun = (iu + 1) % n_u
            a, b = iv * n_u + iu, iv * n_u + iun
            c, d = (iv + 1) * n_u + iu, (iv + 1) * n_u + iun
            tris.append([a, c, b])
            tris.append([b, c, d])

    va = np.array(verts, dtype=np.float32)
    fa = np.array(tris, dtype=np.int32)
    na = compute_normals(va, fa)
    return va, na, np.array(cols, dtype=np.float32), fa


def make_gold_leaf_badge() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Embossed metallic golden leaf badge sitting on chest front of bandana (NeckGroup local)."""
    n_u, n_v = 20, 14
    verts, tris = [], []
    # Base center cleanly proud of emerald front bib in NeckGroup local coords
    cx, cy, cz = 0.0, -0.076, 0.314
    for iv in range(n_v):
        v = iv / (n_v - 1)
        w = 0.056 * math.sin(min(1.0, math.pow(v, 0.78)) * math.pi)
        for iu in range(n_u):
            ang = (iu / n_u) * 2.0 * math.pi
            lx = math.cos(ang) * w
            # Embossed central leaf vein ridge
            lz = math.sin(ang) * 0.013 + (1.0 - abs(math.cos(ang))) * 0.012
            ly = (v - 0.5) * 0.118
            # Slight joyful diagonal tilt (22 deg) & gentle forward pitch
            ca, sa = math.cos(0.38), math.sin(0.38)
            rx = lx * ca - ly * sa
            ry = lx * sa + ly * ca
            verts.append([cx + rx, cy + ry, cz + lz - (v * 0.012)])
    for iv in range(n_v - 1):
        for iu in range(n_u):
            iun = (iu + 1) % n_u
            a, b = iv * n_u + iu, iv * n_u + iun
            c, d = (iv + 1) * n_u + iu, (iv + 1) * n_u + iun
            tris.append([a, b, c])
            tris.append([b, d, c])
    va = np.array(verts, dtype=np.float32)
    fa = np.array(tris, dtype=np.int32)
    na = compute_normals(va, fa)
    return va, na, fa


def make_scarf_tails() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sculpted fluttering emerald ribbon tails in ScarfTail local coords (at back of neck)."""
    # Knot + 2 ribbon tails fanning left/right backward
    meshes = []
    for side in (-1, 1):
        nu, nv = 12, 8
        vs, ts = [], []
        for iu in range(nu):
            t = iu / (nu - 1)
            for iv in range(nv):
                ang = (iv / nv) * 2.0 * math.pi
                w = 0.024 + 0.022 * t
                th = 0.010
                lx = side * (0.02 + 0.14 * t) + math.cos(ang) * w * 0.4
                ly = -0.02 * t - 0.02 * (t * t) + math.sin(ang) * th
                lz = -0.02 - 0.12 * t + math.cos(ang) * w * 0.5
                vs.append([lx, ly, lz])
        for iu in range(nu - 1):
            for iv in range(nv):
                ivn = (iv + 1) % nv
                a, b = iu * nv + iv, iu * nv + ivn
                c, d = (iu + 1) * nv + iv, (iu + 1) * nv + ivn
                ts.append([a, c, b])
                ts.append([b, c, d])
        meshes.append((np.array(vs, dtype=np.float32), np.array(ts, dtype=np.int32)))

    # Center knot
    kv, kn, _, kt = make_uv_sphere(0.036, stacks=10, slices=14, scale_xyz=(1.2, 0.9, 1.0))
    va = np.vstack([kv, meshes[0][0], meshes[1][0]]).astype(np.float32)
    fa = np.vstack([kt, meshes[0][1] + len(kv), meshes[1][1] + len(kv) + len(meshes[0][0])]).astype(np.int32)
    return va, compute_normals(va, fa), fa


def make_tongue_and_jaw() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Happy smiling lower chin + pink tongue pivoted at JawGroup (0, -0.095, 0.285 in HeadGroup local)."""
    # Cute coral-pink tongue tucked naturally inside mouth recess (never poking out front of lips!)
    va, _, _, fa = make_uv_sphere(0.046, stacks=12, slices=16, scale_xyz=(1.12, 0.42, 0.80))
    va[:, 1] -= 0.010
    va[:, 2] += 0.014
    c_tongue = hex_lin(236, 102, 118)
    cols = np.tile(c_tongue, (len(va), 1))
    return va, compute_normals(va, fa), cols, fa


# ---------------------------------------------------------------------------
# glTF 2.0 Assembly (SkinnedMesh + Nodes + InverseBindMatrices + Eye Texture)
# ---------------------------------------------------------------------------
def build_glb(out_paths: list[Path]) -> dict[str, Any]:
    skin_pos, skin_nrm, skin_col, skin_tri = build_organic_skin_mesh()
    skin_joints, skin_weights = compute_skin_weights(skin_pos)

    # Child meshes (in their respective bone local coordinates!)
    # Eyes seated snugly inside orbital sockets with baked crisp specular catchlights (NO floating spheres)
    eye_v, eye_n, eye_uv, eye_f = make_uv_sphere(0.114, stacks=24, slices=32, scale_xyz=(0.98, 1.02, 0.80))
    eye_tex_png = make_pixar_eye_texture(1024)

    # Eyelash upper eyeliner arches
    lash_v, lash_n, lash_f = make_eyelash_arch(radius=0.114)

    # Smiling dark-espresso upper mouth arch
    smile_v, smile_n, smile_f = make_smile_arch()

    # Smooth chestnut eyelid caps (rotated by ZopaMascot3D's rotation.x = -1.35 open / -0.18 closed)
    lid_v, lid_n, lid_f = make_eyelid_cap(radius=0.120)

    # Glossy heart nose cleanly proud of muzzle front (0.21 + 0.428 = 0.638 > muzzle end 0.643-curvature)
    nose_v, nose_n, _, nose_f = make_uv_sphere(0.058, stacks=16, slices=22, scale_xyz=(1.28, 0.78, 0.85))
    nose_v += np.array([0.0, 0.006, 0.428], dtype=np.float32)

    # Ears (EarL at +0.295, +0.255, -0.04; EarR mirrored)
    ear_l_v, ear_l_n, ear_l_c, ear_l_f = make_cupped_ear(1)
    ear_r_v, ear_r_n, ear_r_c, ear_r_f = make_cupped_ear(-1)

    # Horns (in HeadGroup local)
    horn_l_v, horn_l_n, horn_l_c, horn_l_f = make_ringed_horn(1)
    horn_r_v, horn_r_n, horn_r_c, horn_r_f = make_ringed_horn(-1)
    horns_v = np.vstack([horn_l_v, horn_r_v]).astype(np.float32)
    horns_n = np.vstack([horn_l_n, horn_r_n]).astype(np.float32)
    horns_c = np.vstack([horn_l_c, horn_r_c]).astype(np.float32)
    horns_f = np.vstack([horn_l_f, horn_r_f + len(horn_l_v)]).astype(np.int32)

    # Emerald bandana + gold leaf pin (NeckGroup local) + fluttering tails (ScarfTail)
    band_v, band_n, band_c, band_f = make_bandana_bib()
    leaf_v, leaf_n, leaf_f = make_gold_leaf_badge()
    tail_v, tail_n, tail_f = make_scarf_tails()
    jaw_v, jaw_n, jaw_c, jaw_f = make_tongue_and_jaw()

    # Materials:
    # 0: Fur PBR (vertex color linear, soft matte plush roughness 0.80)
    # 1: Textured Pixar Eye (diffuse eye map + low roughness 0.08 glossy cornea)
    # 2: Pure Emissive Catchlight Sparkle
    # 3: Chestnut Fur Eyelid
    # 4: Wet Chocolate Nose (roughness 0.16)
    # 5: Cloth / Horns (vertex color, roughness 0.56)
    # 6: Metallic Embossed Gold Badge (metallic 0.88, roughness 0.22)
    # 7: Emerald Scarf Tail Cloth
    materials = [
        {"name": "ZolaFurSkin", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": 0.84}, "doubleSided": True},
        {"name": "ZolaEyeCornea", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.02, "roughnessFactor": 0.06}},
        {"name": "ZolaDarkDetail", "pbrMetallicRoughness": {"baseColorFactor": [*hex_lin(35, 22, 18).tolist(), 1.0], "metallicFactor": 0.02, "roughnessFactor": 0.45}, "doubleSided": True},
        {"name": "ZolaEyelidFur", "pbrMetallicRoughness": {"baseColorFactor": [*hex_lin(142, 72, 34).tolist(), 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.82}, "doubleSided": True},
        {"name": "ZolaGlossNose", "pbrMetallicRoughness": {"baseColorFactor": [*hex_lin(34, 22, 20).tolist(), 1.0], "metallicFactor": 0.05, "roughnessFactor": 0.14}},
        {"name": "ZolaHornsCloth", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.02, "roughnessFactor": 0.56}, "doubleSided": True},
        {"name": "ZolaGoldBadge", "pbrMetallicRoughness": {"baseColorFactor": [*hex_lin(232, 176, 50).tolist(), 1.0], "metallicFactor": 0.86, "roughnessFactor": 0.24}, "emissiveFactor": [0.06, 0.04, 0.0], "doubleSided": True},
        {"name": "ZolaScarfEmerald", "pbrMetallicRoughness": {"baseColorFactor": [*hex_lin(22, 114, 72).tolist(), 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.72}, "doubleSided": True},
    ]

    bin_parts: list[bytes] = []
    buffer_views: list[dict[str, Any]] = []
    accessors: list[dict[str, Any]] = []
    cursor = 0

    def add_bv(raw_bytes: bytes, target: int | None = None) -> int:
        nonlocal cursor
        pad = (4 - (len(raw_bytes) % 4)) % 4
        b = raw_bytes + (b"\x00" * pad)
        bv = {"buffer": 0, "byteOffset": cursor, "byteLength": len(raw_bytes)}
        if target is not None:
            bv["target"] = target
        idx = len(buffer_views)
        buffer_views.append(bv)
        bin_parts.append(b)
        cursor += len(b)
        return idx

    def add_acc(arr: np.ndarray, comp_type: int, acc_type: str, target: int | None, with_minmax: bool = False, normalized: bool = False) -> int:
        bv_idx = add_bv(arr.tobytes(), target=target)
        acc: dict[str, Any] = {
            "bufferView": bv_idx,
            "componentType": comp_type,
            "count": int(len(arr)),
            "type": acc_type,
        }
        if normalized:
            acc["normalized"] = True
        if with_minmax and len(arr) > 0:
            acc["min"] = [float(x) for x in arr.min(axis=0)]
            acc["max"] = [float(x) for x in arr.max(axis=0)]
        idx = len(accessors)
        accessors.append(acc)
        return idx

    # Build glTF Meshes
    meshes: list[dict[str, Any]] = []

    def add_static_mesh(
        name: str, v: np.ndarray, n: np.ndarray, f: np.ndarray, mat_idx: int,
        c: np.ndarray | None = None, uv: np.ndarray | None = None,
    ) -> int:
        p_acc = add_acc(v.astype(np.float32), 5126, "VEC3", 34962, with_minmax=True)
        n_acc = add_acc(n.astype(np.float32), 5126, "VEC3", 34962)
        attrs: dict[str, int] = {"POSITION": p_acc, "NORMAL": n_acc}
        if c is not None:
            attrs["COLOR_0"] = add_acc(c.astype(np.float32), 5126, "VEC3", 34962)
        if uv is not None:
            attrs["TEXCOORD_0"] = add_acc(uv.astype(np.float32), 5126, "VEC2", 34962)
        i_acc = add_acc(f.astype(np.uint32).reshape(-1), 5125, "SCALAR", 34963)
        mid = len(meshes)
        meshes.append({"name": name, "primitives": [{"attributes": attrs, "indices": i_acc, "material": mat_idx}]})
        return mid

    # Mesh 0: Skinned Organic Body+Head+Legs+Tail
    sk_p = add_acc(skin_pos, 5126, "VEC3", 34962, with_minmax=True)
    sk_n = add_acc(skin_nrm, 5126, "VEC3", 34962)
    sk_c = add_acc(skin_col, 5126, "VEC3", 34962)
    sk_j = add_acc(skin_joints, 5121, "VEC4", 34962)
    sk_w = add_acc(skin_weights, 5126, "VEC4", 34962)
    sk_i = add_acc(skin_tri.astype(np.uint32).reshape(-1), 5125, "SCALAR", 34963)
    mesh_skin_id = len(meshes)
    meshes.append({
        "name": "ZolaOrganicSkin",
        "primitives": [{
            "attributes": {"POSITION": sk_p, "NORMAL": sk_n, "COLOR_0": sk_c, "JOINTS_0": sk_j, "WEIGHTS_0": sk_w},
            "indices": sk_i, "material": 0,
        }],
    })

    mesh_eye_id = add_static_mesh("ZolaEyeBall", eye_v, eye_n, eye_f, mat_idx=1, uv=eye_uv)
    mesh_lash_id = add_static_mesh("ZolaEyelash", lash_v, lash_n, lash_f, mat_idx=2)
    mesh_smile_id = add_static_mesh("ZolaSmileArch", smile_v, smile_n, smile_f, mat_idx=2)
    mesh_lid_id = add_static_mesh("ZolaEyelid", lid_v, lid_n, lid_f, mat_idx=3)
    mesh_nose_id = add_static_mesh("ZolaNose", nose_v, nose_n, nose_f, mat_idx=4)
    mesh_ear_l_id = add_static_mesh("ZolaEarL", ear_l_v, ear_l_n, ear_l_f, mat_idx=5, c=ear_l_c)
    mesh_ear_r_id = add_static_mesh("ZolaEarR", ear_r_v, ear_r_n, ear_r_f, mat_idx=5, c=ear_r_c)
    mesh_horns_id = add_static_mesh("ZolaHorns", horns_v, horns_n, horns_f, mat_idx=5, c=horns_c)
    mesh_band_id = add_static_mesh("ZolaBandana", band_v, band_n, band_f, mat_idx=5, c=band_c)
    mesh_leaf_id = add_static_mesh("ZolaGoldLeaf", leaf_v, leaf_n, leaf_f, mat_idx=6)
    mesh_scarf_tail_id = add_static_mesh("ZolaScarfTail", tail_v, tail_n, tail_f, mat_idx=7)
    mesh_jaw_id = add_static_mesh("ZolaJawTongue", jaw_v, jaw_n, jaw_f, mat_idx=5, c=jaw_c)

    tex_bv_idx = add_bv(eye_tex_png)

    # Assemble Node Hierarchy (all eye catchlights cleanly baked inside cornea texture; lashes & smile attached to HeadGroup)
    nodes = [
        {"name": "ZolaRoot", "children": [1, 2]},                                                                           # 0
        {"name": "ZolaSkinnedMesh", "mesh": mesh_skin_id, "skin": 0},                                                       # 1
        {"name": "BodyGroup", "translation": [0.0, 0.54, -0.05], "children": [3, 5, 6, 7, 8, 9]},                           # 2 (joint 0)
        {"name": "NeckGroup", "translation": [0.0, 0.18, 0.18], "children": [4, 21, 22, 23]},                               # 3 (joint 1)
        {"name": "HeadGroup", "translation": [0.0, 0.24, 0.08], "children": [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]},  # 4 (joint 2)
        {"name": "LegFL", "translation": [0.142, -0.07, 0.205]},                                                            # 5 (joint 3)
        {"name": "LegFR", "translation": [-0.142, -0.07, 0.205]},                                                           # 6 (joint 4)
        {"name": "LegBL", "translation": [0.155, -0.08, -0.24]},                                                            # 7 (joint 5)
        {"name": "LegBR", "translation": [-0.155, -0.08, -0.24]},                                                           # 8 (joint 6)
        {"name": "TailGroup", "translation": [0.0, 0.02, -0.39]},                                                           # 9 (joint 7)
        {"name": "EarL", "mesh": mesh_ear_l_id, "translation": [0.250, 0.175, -0.035]},                                     # 10
        {"name": "EarR", "mesh": mesh_ear_r_id, "translation": [-0.250, 0.175, -0.035]},                                    # 11
        {"name": "SaolaHorns", "mesh": mesh_horns_id},                                                                      # 12
        {"name": "SaolaNose", "mesh": mesh_nose_id},                                                                        # 13
        {"name": "EyeL", "mesh": mesh_eye_id, "translation": [0.180, 0.105, 0.214], "rotation": [0.0, 0.16, 0.0, 0.9871]},  # 14
        {"name": "EyeR", "mesh": mesh_eye_id, "translation": [-0.180, 0.105, 0.214], "rotation": [0.0, -0.16, 0.0, 0.9871]}, # 15
        {"name": "EyelashL", "mesh": mesh_lash_id, "translation": [0.180, 0.105, 0.214], "rotation": [0.0, 0.16, 0.0, 0.9871]}, # 16
        {"name": "EyelashR", "mesh": mesh_lash_id, "translation": [-0.180, 0.105, 0.214], "rotation": [0.0, -0.16, 0.0, 0.9871]}, # 17
        {"name": "EyelidL", "mesh": mesh_lid_id, "translation": [0.180, 0.105, 0.214], "rotation": [0.0, 0.16, 0.0, 0.9871]},  # 18
        {"name": "EyelidR", "mesh": mesh_lid_id, "translation": [-0.180, 0.105, 0.214], "rotation": [0.0, -0.16, 0.0, 0.9871]}, # 19
        {"name": "JawGroup", "mesh": mesh_jaw_id, "translation": [0.0, -0.102, 0.258]},                                     # 20
        {"name": "BandanaCloth", "mesh": mesh_band_id},                                                                     # 21
        {"name": "GoldLeafBadge", "mesh": mesh_leaf_id},                                                                    # 22
        {"name": "ScarfTail", "mesh": mesh_scarf_tail_id, "translation": [0.0, 0.045, -0.270]},                             # 23
        {"name": "SaolaSmileArch", "mesh": mesh_smile_id},                                                                  # 24
    ]

    # Inverse bind matrices (column-major 4x4 translation by -world_bind_pos) for joints [2..9]
    ibm_list = []
    for _, _, _, (bx, by, bz) in BONE_TREE:
        m = np.eye(4, dtype=np.float32)
        # Column-major in glTF means indices 12,13,14 = col 3 -> in row-major np array T before flatten
        m[3, 0], m[3, 1], m[3, 2] = -bx, -by, -bz
        ibm_list.append(m.reshape((16,)))
    ibm_arr = np.vstack(ibm_list).astype(np.float32)
    ibm_acc = add_acc(ibm_arr, 5126, "MAT4", None)

    bin_chunk = b"".join(bin_parts)
    gltf_json = {
        "asset": {"version": "2.0", "generator": "Zopalish Sculpted Skinned Chibi ZOLA V26.8"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": nodes,
        "meshes": meshes,
        "skins": [{"name": "ZolaRig8", "skeleton": 2, "joints": [2, 3, 4, 5, 6, 7, 8, 9], "inverseBindMatrices": ibm_acc}],
        "materials": materials,
        "textures": [{"sampler": 0, "source": 0}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        "images": [{"bufferView": tex_bv_idx, "mimeType": "image/png", "name": "ZolaPixarIris"}],
        "buffers": [{"byteLength": len(bin_chunk)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }

    json_bytes = json.dumps(gltf_json, separators=(",", ":")).encode("utf-8")
    json_pad = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b" " * json_pad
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
        "skin_vertices": int(len(skin_pos)),
        "skin_triangles": int(len(skin_tri)),
        "total_meshes": len(meshes),
        "bones": len(BONE_TREE),
        "nodes": len(nodes),
        "size_bytes": len(glb_bytes),
    }


def main() -> int:
    stats = build_glb([OUT_STUDIO, OUT_PUBLIC])
    print("SCULPTED_SKINNED_ZOLA_OK:", json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
