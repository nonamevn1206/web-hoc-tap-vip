"""Procedural High-Poly Articulated 3D ZOLA Saola GLB Generator.

Builds E:\\Zopalish_ULTRA\\art\\zola-studio\\exports\\3d\\zola_saola_3d.glb
and E:\\Zopalish_ULTRA\\frontend_next\\public\\assets\\zola\\zola_saola_3d.glb
with smooth spline-lofted anatomical geometry, linear-calibrated PBR colors,
true Saola white facial spots/brow stripes, twin swept unbranched ringed horns,
emerald Forest Scholar bandana + golden leaf clasp, and hierarchical rig nodes:
Root -> BodyGroup -> (Torso, TailGroup, LegFL, LegFR, LegBL, LegBR, ScarfGroup(ScarfTail, GoldClasp),
                     NeckGroup -> HeadGroup(EarL, EarR, HornL, HornR, EyeL, EyeR, EyelidL, EyelidR, JawGroup))
plus toggleable BeachBall & BookProp.
"""
from __future__ import annotations

from array import array
import json
import math
import shutil
import struct
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUT_STUDIO_GLB = ROOT / "art" / "zola-studio" / "exports" / "3d" / "zola_saola_3d.glb"
OUT_PUBLIC_GLB = ROOT / "frontend_next" / "public" / "assets" / "zola" / "zola_saola_3d.glb"

MeshData = tuple[
    list[tuple[float, float, float]],
    list[tuple[float, float, float]],
    list[tuple[float, float, float]],
    list[int],
]


def hex_to_linear(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    vals = []
    for k in (0, 2, 4):
        c = int(h[k : k + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (vals[0], vals[1], vals[2])


def lerp_col(
    a: tuple[float, float, float], b: tuple[float, float, float], w: float
) -> tuple[float, float, float]:
    w = max(0.0, min(1.0, w))
    return (
        a[0] * (1.0 - w) + b[0] * w,
        a[1] * (1.0 - w) + b[1] * w,
        a[2] * (1.0 - w) + b[2] * w,
    )


# Locked ZOLA Concept A Forest Scholar Palette
COL_FUR_MAIN = hex_to_linear("#8D4B28")
COL_FUR_WARM = hex_to_linear("#A65B33")
COL_FUR_DARK = hex_to_linear("#4B2616")
COL_SPINE = hex_to_linear("#351A0E")
COL_CREAM = hex_to_linear("#F4E7D4")
COL_SPOT_WHITE = hex_to_linear("#FBF8F1")
COL_EAR_INNER = hex_to_linear("#E8C4B0")
COL_HORN_BASE = hex_to_linear("#2E2825")
COL_HORN_TIP = hex_to_linear("#1A1716")
COL_HOOF = hex_to_linear("#262120")
COL_NOSE = hex_to_linear("#221C1C")
COL_MOUTH = hex_to_linear("#5C1D24")
COL_TONGUE = hex_to_linear("#F47280")
COL_EYE_DARK = hex_to_linear("#120D0B")
COL_EYE_IRIS = hex_to_linear("#92400E")
COL_EYE_IRIS_HI = hex_to_linear("#D97706")
COL_WHITE = hex_to_linear("#FFFFFF")
COL_SCARF_GREEN = hex_to_linear("#208162")
COL_SCARF_TRIM = hex_to_linear("#34D399")
COL_BROW_ACCENT = hex_to_linear("#F6F3EA")
COL_GOLD = hex_to_linear("#EAB308")
COL_GOLD_DEEP = hex_to_linear("#B45309")
COL_BALL_EMERALD = hex_to_linear("#10B981")


def compute_smooth_normals(
    pos: list[tuple[float, float, float]], idx: list[int]
) -> list[tuple[float, float, float]]:
    n_verts = len(pos)
    nx = [0.0] * n_verts
    ny = [0.0] * n_verts
    nz = [0.0] * n_verts
    for k in range(0, len(idx), 3):
        i0, i1, i2 = idx[k], idx[k + 1], idx[k + 2]
        x0, y0, z0 = pos[i0]
        x1, y1, z1 = pos[i1]
        x2, y2, z2 = pos[i2]
        ax, ay, az = x1 - x0, y1 - y0, z1 - z0
        bx, by, bz = x2 - x0, y2 - y0, z2 - z0
        fx = ay * bz - az * by
        fy = az * bx - ax * bz
        fz = ax * by - ay * bx
        nx[i0] += fx; ny[i0] += fy; nz[i0] += fz
        nx[i1] += fx; ny[i1] += fy; nz[i1] += fz
        nx[i2] += fx; ny[i2] += fy; nz[i2] += fz
    out: list[tuple[float, float, float]] = []
    for i in range(n_verts):
        lx, ly, lz = nx[i], ny[i], nz[i]
        ln = math.sqrt(lx * lx + ly * ly + lz * lz)
        out.append((0.0, 1.0, 0.0) if ln < 1e-8 else (lx / ln, ly / ln, lz / ln))
    return out


def make_grid_indices(
    nu: int, nv: int, wrap_u: bool = False, wrap_v: bool = True, flip: bool = False
) -> list[int]:
    idx: list[int] = []
    u_end = nu if wrap_u else (nu - 1)
    v_end = nv if wrap_v else (nv - 1)
    for i in range(u_end):
        i_next = (i + 1) % nu
        for j in range(v_end):
            j_next = (j + 1) % nv
            a, b, c, d = i * nv + j, i_next * nv + j, i_next * nv + j_next, i * nv + j_next
            if flip:
                idx.extend((a, c, b, a, d, c))
            else:
                idx.extend((a, b, c, a, c, d))
    return idx


def shift_mesh(m: MeshData, dx: float = 0.0, dy: float = 0.0, dz: float = 0.0) -> MeshData:
    pos, nrm, col, idx = m
    return ([(p[0] + dx, p[1] + dy, p[2] + dz) for p in pos], nrm, col, idx)


def rot_x_mesh(m: MeshData, ang: float) -> MeshData:
    pos, nrm, col, idx = m
    ca, sa = math.cos(ang), math.sin(ang)
    return (
        [(p[0], p[1] * ca - p[2] * sa, p[1] * sa + p[2] * ca) for p in pos],
        [(n[0], n[1] * ca - n[2] * sa, n[1] * sa + n[2] * ca) for n in nrm],
        col,
        idx,
    )


def rot_y_mesh(m: MeshData, ang: float) -> MeshData:
    pos, nrm, col, idx = m
    ca, sa = math.cos(ang), math.sin(ang)
    return (
        [(p[0] * ca + p[2] * sa, p[1], -p[0] * sa + p[2] * ca) for p in pos],
        [(n[0] * ca + n[2] * sa, n[1], -n[0] * sa + n[2] * ca) for n in nrm],
        col,
        idx,
    )


def rot_z_mesh(m: MeshData, ang: float) -> MeshData:
    pos, nrm, col, idx = m
    ca, sa = math.cos(ang), math.sin(ang)
    return (
        [(p[0] * ca - p[1] * sa, p[0] * sa + p[1] * ca, p[2]) for p in pos],
        [(n[0] * ca - n[1] * sa, n[0] * sa + n[1] * ca, n[2]) for n in nrm],
        col,
        idx,
    )


def merge_primitives(parts: list[MeshData]) -> MeshData:
    ap, an, ac, ai = [], [], [], []
    off = 0
    for p, n, c, idx in parts:
        ap.extend(p)
        an.extend(n)
        ac.extend(c)
        ai.extend([i + off for i in idx])
        off += len(p)
    return ap, an, ac, ai


def make_sphere(
    rx: float,
    ry: float,
    rz: float,
    color: tuple[float, float, float],
    nu: int = 18,
    nv: int = 24,
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> MeshData:
    pos = []
    for i in range(nu):
        u = math.pi * i / (nu - 1)
        su, cu = math.sin(u), math.cos(u)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            pos.append((
                rx * su * math.cos(v) + center[0],
                ry * cu + center[1],
                rz * su * math.sin(v) + center[2],
            ))
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), [color] * len(pos), idx


def make_eyelid(rx: float, ry: float, rz: float, color: tuple[float, float, float]) -> MeshData:
    nu, nv = 12, 22
    pos = []
    for i in range(nu):
        u = (math.pi * 0.55) * i / (nu - 1)
        su, cu = math.sin(u), math.cos(u)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            pos.append((rx * su * math.cos(v), ry * cu, rz * su * math.sin(v)))
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), [color] * len(pos), idx


def make_rounded_box(
    hx: float, hy: float, hz: float, color: tuple[float, float, float], nu: int = 14, nv: int = 18
) -> MeshData:
    def spow(val: float, p: float) -> float:
        return (1.0 if val >= 0 else -1.0) * (abs(val) ** p)

    pos = []
    for i in range(nu):
        u = math.pi * i / (nu - 1)
        su, cu = math.sin(u), math.cos(u)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            pos.append((
                hx * spow(su * math.cos(v), 0.55),
                hy * spow(cu, 0.55),
                hz * spow(su * math.sin(v), 0.55),
            ))
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), [color] * len(pos), idx


def make_saola_torso() -> MeshData:
    """Spline-lofted quadruped Saola barrel from z=-0.42 (rump) to z=+0.38 (chest)."""
    nu, nv = 42, 42
    pos: list[tuple[float, float, float]] = []
    col: list[tuple[float, float, float]] = []
    for i in range(nu):
        t = i / (nu - 1)  # 0 = rear rump (-0.42), 1 = front chest (+0.38)
        cz = -0.42 + 0.80 * t
        # Natural quadruped barrel silhouette: slightly fuller haunches & deep chest, gentle waist
        cap = math.sin(math.pi * min(0.999, max(0.001, t))) ** 0.45
        if t < 0.04:
            cap = max(0.03, (t / 0.04) ** 0.55 * 0.25)
        elif t > 0.96:
            cap = max(0.03, ((1.0 - t) / 0.04) ** 0.55 * 0.25)

        rx = (0.21 + 0.045 * math.sin(math.pi * t) - 0.02 * math.sin(2.0 * math.pi * t)) * cap
        ry = (0.21 + 0.055 * (t ** 1.1) + 0.025 * math.sin(2.0 * math.pi * t)) * cap
        cy = 0.02 + 0.04 * math.sin(math.pi * t) + 0.03 * (t ** 1.5)

        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            sx = math.sin(v)
            sy = math.cos(v)  # +1 top spine, -1 belly
            px = rx * sx
            py = cy + ry * sy
            pos.append((px, py, cz))

            # Color shading: dark dorsal stripe on top, warm chestnut flank, cream belly & rump patch
            c = COL_FUR_MAIN
            if sy > 0.72 and abs(sx) < 0.38 and 0.08 < t < 0.92:
                spine_w = max(0.0, (sy - 0.72) / 0.28) * (1.0 - abs(sx) / 0.38)
                c = lerp_col(c, COL_SPINE, spine_w * 0.85)
            if sy < -0.35:
                belly_w = max(0.0, (-sy - 0.35) / 0.65)
                c = lerp_col(c, COL_CREAM, belly_w * 0.82)
            # Distinctive pale rump patch around t < 0.20 on lower-back/buttocks
            if t < 0.22 and abs(sx) < 0.65 and sy < 0.55:
                rump_w = (1.0 - t / 0.22) * (1.0 - abs(sx) / 0.65)
                c = lerp_col(c, COL_CREAM, max(0.0, min(1.0, rump_w * 0.9)))
            col.append(c)

    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), col, idx


def make_saola_neck() -> MeshData:
    """Graceful curved neck anchored at (0,0,0) rising up-forward to (0, 0.34, +0.16)."""
    nu, nv = 24, 32
    pos, col = [], []
    for i in range(nu):
        t = i / (nu - 1)
        cy = 0.34 * t
        cz = 0.16 * (t ** 1.15)
        rx = 0.145 * (1.0 - 0.26 * t)
        rz = 0.165 * (1.0 - 0.28 * t)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            sx, sz = math.sin(v), math.cos(v)  # sz=+1 front throat
            pos.append((rx * sx, cy, cz + rz * sz))
            c = COL_FUR_MAIN
            if sz > 0.52 and abs(sx) < 0.55:
                throat_w = ((sz - 0.52) / 0.48) * (1.0 - abs(sx) / 0.55)
                c = lerp_col(c, COL_CREAM, throat_w * 0.85)
            elif sz < -0.75:
                c = lerp_col(c, COL_SPINE, 0.55)
            col.append(c)
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), col, idx


def make_saola_head() -> MeshData:
    """Expressive chibi Saola head facing +Z with tapered muzzle, nasal bridge, white cheek spots & brow flashes."""
    nu, nv = 46, 54
    pos, col = [], []
    for i in range(nu):
        u = math.pi * i / (nu - 1)
        su, cu = math.sin(u), math.cos(u)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            sx = su * math.sin(v)
            sy = cu
            sz = su * math.cos(v)

            # Broad expressive chibi cranium + plump cheeks, gracefully tapering forward into muzzle (+Z)
            rx = 0.195 * (1.0 + 0.12 * math.exp(-((sy + 0.15) ** 2) / 0.18))
            ry = 0.185
            rz = 0.205
            x = rx * sx
            y = ry * sy
            z = rz * sz

            if sz > 0.0:
                snout_mask = math.exp(-((sx / 0.62) ** 2 + ((sy + 0.18) / 0.42) ** 2))
                z += 0.16 * snout_mask * (sz ** 0.9)
                x *= 1.0 - 0.34 * max(0.0, sz - 0.25) * math.exp(-((sy + 0.15) / 0.55) ** 2)
                y -= 0.045 * snout_mask * sz

            pos.append((x, y, z))

            # Fur & crisp Saola facial pattern coloring
            c = COL_FUR_MAIN
            # Dark brown muzzle nasal bridge
            if sz > 0.25 and abs(sx) < 0.34 and -0.18 < sy < 0.42:
                bridge_w = min(1.0, (sz - 0.25) / 0.45) * (1.0 - abs(sx) / 0.34)
                c = lerp_col(c, COL_FUR_DARK, bridge_w * 0.85)
            # Soft white lower chin / muzzle lip
            if sz > 0.45 and sy < -0.22:
                c = lerp_col(c, COL_CREAM, min(1.0, (-sy - 0.22) / 0.35) * 0.85)
            # Swept eyebrow white/cream flash above each eye
            brow_dist = ((abs(sx) - 0.34) / 0.18) ** 2 + ((sy - 0.36 - 0.08 * (abs(sx) - 0.25)) / 0.11) ** 2 + ((sz - 0.66) / 0.22) ** 2
            if brow_dist < 1.0:
                c = lerp_col(c, COL_BROW_ACCENT, max(0.0, 1.0 - brow_dist) ** 0.55)
            # Three crisp Saola white cheek spots (under-eye + mid-cheek + jaw dot)
            for cx, cy_s, cz_s, r2 in (
                (0.56, -0.05, 0.56, 0.14),
                (0.68, -0.20, 0.42, 0.13),
                (0.50, -0.32, 0.60, 0.11),
            ):
                d = ((abs(sx) - cx) ** 2 + (sy - cy_s) ** 2 + (sz - cz_s) ** 2) / (r2 ** 2)
                if d < 1.0:
                    c = lerp_col(c, COL_SPOT_WHITE, max(0.0, 1.0 - d) ** 0.45)
            col.append(c)

    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), col, idx


def make_saola_horn(side: float) -> MeshData:
    """Sleek unbranched slightly-swept-back dark ringed horn rising from crown (length ~0.50)."""
    nu, nv = 28, 18
    pos, col = [], []
    for i in range(nu):
        t = i / (nu - 1)
        r = 0.036 * ((1.0 - 0.82 * t) ** 0.85)
        # Subtle natural annulation ridges on lower 70% of horn
        if t < 0.72:
            r *= 1.0 + 0.065 * math.sin(t * math.pi * 18.0)
        cx = side * (0.048 * t + 0.015 * (t ** 2))
        cy = 0.47 * t
        cz = -0.17 * (t ** 1.38)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            pos.append((cx + r * math.cos(v), cy, cz + r * math.sin(v)))
            col.append(lerp_col(COL_HORN_BASE, COL_HORN_TIP, t))
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), col, idx


def make_saola_ear(side: float) -> MeshData:
    """Cupped outward-tilted Saola ear with chestnut back & warm cream inner concavity."""
    nu, nv = 16, 22
    pos, col = [], []
    for i in range(nu):
        s = i / (nu - 1)
        w = 0.065 * math.sin(math.pi * min(0.98, 0.16 + 0.80 * s))
        thick = 0.022 * (1.0 - 0.55 * s)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            # +cos(v) faces forward/inner ear
            px = side * (0.16 * s)
            py = w * math.sin(v) + 0.05 * s
            pz = thick * math.cos(v) - 0.025 * (s ** 1.3)
            pos.append((px, py, pz))
            c = COL_EAR_INNER if (math.cos(v) > 0.22 and 0.15 < s < 0.85) else COL_FUR_MAIN
            col.append(c)
    idx = make_grid_indices(nu, nv, flip=(side < 0))
    return pos, compute_smooth_normals(pos, idx), col, idx


def make_saola_leg(length: float = 0.50, is_hind: bool = False) -> MeshData:
    """Spline-lofted leg anchored at top hip/shoulder (y=0) down to hoof sole (y=-length)."""
    nu, nv = 22, 20
    pos, col = [], []
    for i in range(nu):
        t = i / (nu - 1)  # 0=hip/shoulder, 1=hoof floor
        cy = -length * t
        cz = (-0.04 * math.sin(math.pi * t) if is_hind else 0.015 * math.sin(math.pi * t))
        # Taper from muscular thigh/shoulder -> slender lower leg -> slight hoof flare
        if t < 0.45:
            r = 0.072 * (1.0 - 0.44 * (t / 0.45)) * (1.12 if is_hind else 1.0)
        elif t < 0.86:
            r = 0.040 * (1.0 - 0.12 * ((t - 0.45) / 0.41))
        else:
            r = 0.036 + 0.014 * ((t - 0.86) / 0.14)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            px = r * math.cos(v)
            pz = cz + r * 1.12 * math.sin(v)
            pos.append((px, cy, pz))
            if t > 0.86:
                c = COL_HOOF
            elif t > 0.72:
                c = lerp_col(COL_FUR_DARK, COL_HOOF, (t - 0.72) / 0.14)
            elif t > 0.55:
                c = lerp_col(COL_FUR_MAIN, COL_FUR_DARK, (t - 0.55) / 0.17)
            else:
                c = COL_FUR_MAIN
            col.append(c)
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), col, idx


def make_saola_tail() -> MeshData:
    """Drooping chestnut tail transitioning into a fluffy dark charcoal brush tip."""
    nu, nv = 18, 16
    pos, col = [], []
    for i in range(nu):
        t = i / (nu - 1)
        r = 0.028 * (1.0 + 0.38 * math.sin(math.pi * min(0.95, t * 1.15))) * (1.0 - 0.55 * (t ** 2))
        r = max(0.008, r)
        cy = -0.22 * t
        cz = -0.09 * math.sin(t * 1.2)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            pos.append((r * math.cos(v), cy, cz + r * math.sin(v)))
            col.append(lerp_col(COL_FUR_MAIN, COL_HORN_TIP, max(0.0, (t - 0.42) / 0.58)))
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), col, idx


def make_scholar_bandana() -> MeshData:
    """Emerald green Forest Scholar bandana collar + front chest triangle bib + leaf trim."""
    parts: list[MeshData] = []
    # 1. Sculpted neck collar wrap (snugly fitted around arched neck)
    nu, nv = 34, 14
    pos, col = [], []
    for i in range(nu):
        u = 2.0 * math.pi * i / nu
        cu, su = math.cos(u), math.sin(u)
        drop_y = -0.045 * max(0.0, su) ** 1.4
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            maj_x, maj_z = 0.135, 0.145
            min_r = 0.032
            px = (maj_x + min_r * math.cos(v)) * cu
            py = drop_y + min_r * math.sin(v) * 1.1
            pz = (maj_z + min_r * math.cos(v)) * su
            pos.append((px, py, pz))
            col.append(COL_SCARF_TRIM if math.sin(v) < -0.6 else COL_SCARF_GREEN)
    idx = make_grid_indices(nu, nv, wrap_u=True, wrap_v=True)
    parts.append((pos, compute_smooth_normals(pos, idx), col, idx))

    # 2. Front pointed scholar bib fitted neatly against chest brisket
    bib = shift_mesh(rot_x_mesh(make_rounded_box(0.105, 0.105, 0.022, COL_SCARF_GREEN), -0.45), dy=-0.075, dz=0.142)
    bib_trim = shift_mesh(rot_x_mesh(make_rounded_box(0.112, 0.020, 0.024, COL_SCARF_TRIM), -0.45), dy=-0.125, dz=0.165)
    parts.extend([bib, bib_trim])
    return merge_primitives(parts)


def make_scarf_tail() -> MeshData:
    """Twin knotted bandana ribbon tails fluttering behind neck."""
    parts = []
    for sgn in (-1.0, 1.0):
        t_mesh = shift_mesh(rot_z_mesh(make_rounded_box(0.08, 0.022, 0.014, COL_SCARF_GREEN), sgn * 0.28), dx=sgn * 0.075, dy=0.025)
        parts.append(t_mesh)
    knot = make_sphere(0.032, 0.028, 0.028, COL_SCARF_TRIM, 10, 12)
    parts.append(knot)
    return merge_primitives(parts)


def make_play_ball(r: float = 0.18) -> MeshData:
    nu, nv = 18, 26
    pos, col = [], []
    for i in range(nu):
        u = math.pi * i / (nu - 1)
        su, cu = math.sin(u), math.cos(u)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            pos.append((r * su * math.cos(v), r * cu, r * su * math.sin(v)))
            band = int((v / (2.0 * math.pi)) * 6.0) % 3
            if abs(cu) > 0.84:
                c = COL_WHITE
            elif band == 0:
                c = COL_BALL_EMERALD
            elif band == 1:
                c = COL_GOLD
            else:
                c = COL_SCARF_GREEN
            col.append(c)
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), col, idx


def quat_from_euler(rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> list[float]:
    cx, sx = math.cos(rx * 0.5), math.sin(rx * 0.5)
    cy, sy = math.cos(ry * 0.5), math.sin(ry * 0.5)
    cz, sz = math.cos(rz * 0.5), math.sin(rz * 0.5)
    return [
        sx * cy * cz - cx * sy * sz,
        cx * sy * cz + sx * cy * sz,
        cx * cy * sz - sx * sy * cz,
        cx * cy * cz + sx * sy * sz,
    ]


class GLBBuilder:
    def __init__(self) -> None:
        self.nodes: list[dict[str, Any]] = []
        self.meshes: list[dict[str, Any]] = []
        self.materials: list[dict[str, Any]] = []
        self.accessors: list[dict[str, Any]] = []
        self.buffer_views: list[dict[str, Any]] = []
        self.bin_buf = bytearray()

    def add_material(
        self,
        name: str,
        roughness: float = 0.5,
        metallic: float = 0.05,
        emissive: tuple[float, float, float] = (0.0, 0.0, 0.0),
        double_sided: bool = False,
    ) -> int:
        mat: dict[str, Any] = {
            "name": name,
            "pbrMetallicRoughness": {
                "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                "metallicFactor": metallic,
                "roughnessFactor": roughness,
            },
            "doubleSided": double_sided,
        }
        if any(emissive):
            mat["emissiveFactor"] = list(emissive)
        self.materials.append(mat)
        return len(self.materials) - 1

    def _append_bytes(self, raw: bytes, target: int) -> int:
        while len(self.bin_buf) % 4 != 0:
            self.bin_buf.append(0)
        offset = len(self.bin_buf)
        self.bin_buf.extend(raw)
        bv_idx = len(self.buffer_views)
        self.buffer_views.append(
            {"buffer": 0, "byteOffset": offset, "byteLength": len(raw), "target": target}
        )
        return bv_idx

    def add_mesh(self, name: str, data: MeshData, mat_idx: int) -> int:
        pos, nrm, col, idx = data
        p_arr, n_arr, c_arr, i_arr = array("f"), array("f"), array("f"), array("I", idx)
        min_x = min_y = min_z = 1e9
        max_x = max_y = max_z = -1e9
        for px, py, pz in pos:
            p_arr.extend((px, py, pz))
            if px < min_x: min_x = px
            if py < min_y: min_y = py
            if pz < min_z: min_z = pz
            if px > max_x: max_x = px
            if py > max_y: max_y = py
            if pz > max_z: max_z = pz
        for nx, ny, nz in nrm:
            n_arr.extend((nx, ny, nz))
        for cx, cy, cz in col:
            c_arr.extend((cx, cy, cz))

        p_bv = self._append_bytes(p_arr.tobytes(), 34962)
        n_bv = self._append_bytes(n_arr.tobytes(), 34962)
        c_bv = self._append_bytes(c_arr.tobytes(), 34962)
        i_bv = self._append_bytes(i_arr.tobytes(), 34963)

        p_acc = len(self.accessors)
        self.accessors.append({"bufferView": p_bv, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": [min_x, min_y, min_z], "max": [max_x, max_y, max_z]})
        n_acc = len(self.accessors)
        self.accessors.append({"bufferView": n_bv, "componentType": 5126, "count": len(nrm), "type": "VEC3"})
        c_acc = len(self.accessors)
        self.accessors.append({"bufferView": c_bv, "componentType": 5126, "count": len(col), "type": "VEC3"})
        i_acc = len(self.accessors)
        self.accessors.append({"bufferView": i_bv, "componentType": 5125, "count": len(idx), "type": "SCALAR"})

        m_idx = len(self.meshes)
        self.meshes.append(
            {
                "name": name,
                "primitives": [
                    {
                        "attributes": {"POSITION": p_acc, "NORMAL": n_acc, "COLOR_0": c_acc},
                        "indices": i_acc,
                        "material": mat_idx,
                    }
                ],
            }
        )
        return m_idx

    def add_node(
        self,
        name: str,
        mesh_idx: int | None = None,
        translation: tuple[float, float, float] = (0.0, 0.0, 0.0),
        rotation: list[float] | None = None,
        scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
        children: list[int] | None = None,
    ) -> int:
        nd: dict[str, Any] = {"name": name}
        if mesh_idx is not None: nd["mesh"] = mesh_idx
        if any(translation): nd["translation"] = [float(v) for v in translation]
        if rotation is not None: nd["rotation"] = rotation
        if scale != (1.0, 1.0, 1.0): nd["scale"] = [float(v) for v in scale]
        if children: nd["children"] = children
        idx = len(self.nodes)
        self.nodes.append(nd)
        return idx

    def write_glb(self, path: Path, root_node: int) -> int:
        while len(self.bin_buf) % 4 != 0:
            self.bin_buf.append(0)
        gltf = {
            "asset": {"version": "2.0", "generator": "Zopalish ZOLA Saola 3D Sculptor"},
            "scene": 0,
            "scenes": [{"name": "ZolaSaolaScene", "nodes": [root_node]}],
            "nodes": self.nodes,
            "meshes": self.meshes,
            "materials": self.materials,
            "accessors": self.accessors,
            "bufferViews": self.buffer_views,
            "buffers": [{"byteLength": len(self.bin_buf)}],
        }
        j_bytes = bytearray(json.dumps(gltf, separators=(",", ":")).encode("utf-8"))
        while len(j_bytes) % 4 != 0:
            j_bytes.extend(b" ")
        total_len = 12 + 8 + len(j_bytes) + 8 + len(self.bin_buf)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, total_len))
            f.write(struct.pack("<II", len(j_bytes), 0x4E4F534A))
            f.write(j_bytes)
            f.write(struct.pack("<II", len(self.bin_buf), 0x004E4942))
            f.write(self.bin_buf)
        return path.stat().st_size


def main() -> int:
    b = GLBBuilder()
    mat_fur = b.add_material("ZolaSaolaFur", roughness=0.62, metallic=0.03)
    mat_horn = b.add_material("ZolaSaolaHorn", roughness=0.38, metallic=0.08)
    mat_eye = b.add_material("ZolaGlossyEye", roughness=0.06, metallic=0.14)
    mat_fabric = b.add_material("ZolaScholarScarf", roughness=0.52, metallic=0.04)
    mat_gold = b.add_material("ZolaGoldClasp", roughness=0.22, metallic=0.72, emissive=(0.14, 0.09, 0.01))
    mat_white_emit = b.add_material("ZolaEyeGlint", roughness=0.05, metallic=0.0, emissive=(0.55, 0.55, 0.55))

    # Head assembly (sleek recessed mouth/chin so profile silhouette is crisp)
    head_mesh = b.add_mesh("SaolaHeadMesh", make_saola_head(), mat_fur)
    nose_mesh = b.add_mesh("SaolaNoseMesh", make_sphere(0.040, 0.028, 0.030, COL_NOSE, 12, 14, (0.0, -0.052, 0.345)), mat_horn)
    mouth_mesh = b.add_mesh("SaolaMouthMesh", make_sphere(0.042, 0.012, 0.016, COL_MOUTH, 10, 12, (0.0, -0.082, 0.255)), mat_fabric)
    jaw_mesh = b.add_mesh("SaolaJawMesh", merge_primitives([
        make_sphere(0.044, 0.016, 0.036, COL_CREAM, 12, 14, (0.0, -0.010, 0.015)),
        make_sphere(0.024, 0.008, 0.016, COL_TONGUE, 10, 12, (0.0, 0.003, 0.016)),
    ]), mat_fur)
    jaw_node = b.add_node("JawGroup", jaw_mesh, (0.0, -0.086, 0.220), quat_from_euler(rx=0.06))

    def build_eye(side: float) -> int:
        rim = make_sphere(0.042, 0.046, 0.032, COL_EYE_DARK, 14, 18)
        iris = make_sphere(0.033, 0.036, 0.024, COL_EYE_IRIS, 12, 16, (0.0, -0.002, 0.012))
        pupil = make_sphere(0.022, 0.026, 0.018, COL_EYE_DARK, 10, 14, (0.0, 0.002, 0.022))
        glint1 = make_sphere(0.011, 0.012, 0.008, COL_WHITE, 8, 10, (-side * 0.011, 0.014, 0.032))
        glint2 = make_sphere(0.006, 0.006, 0.005, COL_WHITE, 8, 10, (side * 0.009, -0.011, 0.030))
        em = b.add_mesh(f"EyeCore_{side}", merge_primitives([rim, iris, pupil]), mat_eye)
        gm = b.add_mesh(f"EyeGlint_{side}", merge_primitives([glint1, glint2]), mat_white_emit)
        return b.add_node(
            f"Eye{'L' if side > 0 else 'R'}",
            translation=(side * 0.112, 0.028, 0.145),
            rotation=quat_from_euler(rx=-0.05, ry=side * 0.42),
            children=[b.add_node(f"EyeCoreN_{side}", em), b.add_node(f"EyeGlintN_{side}", gm)],
        )

    eye_l = build_eye(1.0)
    eye_r = build_eye(-1.0)

    lid_mesh = b.add_mesh("SaolaEyelid", make_eyelid(0.046, 0.050, 0.036, COL_FUR_MAIN), mat_fur)
    eyelid_l = b.add_node("EyelidL", lid_mesh, (0.112, 0.032, 0.145), quat_from_euler(rx=-1.38, ry=0.42))
    eyelid_r = b.add_node("EyelidR", lid_mesh, (-0.112, 0.032, 0.145), quat_from_euler(rx=-1.38, ry=-0.42))

    ear_l = b.add_node("EarL", b.add_mesh("EarLMesh", make_saola_ear(1.0), mat_fur), (0.13, 0.09, -0.02), quat_from_euler(0.1, -0.25, 0.25))
    ear_r = b.add_node("EarR", b.add_mesh("EarRMesh", make_saola_ear(-1.0), mat_fur), (-0.13, 0.09, -0.02), quat_from_euler(0.1, 0.25, -0.25))

    horn_l = b.add_node("HornL", b.add_mesh("HornLMesh", make_saola_horn(1.0), mat_horn), (0.055, 0.155, -0.015), quat_from_euler(rx=-0.12))
    horn_r = b.add_node("HornR", b.add_mesh("HornRMesh", make_saola_horn(-1.0), mat_horn), (-0.055, 0.155, -0.015), quat_from_euler(rx=-0.12))

    head_group = b.add_node(
        "HeadGroup",
        translation=(0.0, 0.34, 0.16),
        children=[
            b.add_node("HeadSkinN", head_mesh),
            b.add_node("NoseN", nose_mesh),
            b.add_node("MouthN", mouth_mesh),
            jaw_node,
            eye_l, eye_r, eyelid_l, eyelid_r,
            ear_l, ear_r, horn_l, horn_r,
        ],
    )

    neck_mesh = b.add_mesh("SaolaNeckMesh", make_saola_neck(), mat_fur)
    neck_group = b.add_node(
        "NeckGroup",
        translation=(0.0, 0.62, 0.22),
        children=[b.add_node("NeckSkinN", neck_mesh), head_group],
    )

    # Emerald Scholar Bandana + Gold Leaf Clasp + Scarf Tail (angled cleanly with neck)
    scarf_mesh = b.add_mesh("ScholarScarfMesh", make_scholar_bandana(), mat_fabric)
    clasp_mesh = b.add_mesh("GoldLeafClaspMesh", make_sphere(0.028, 0.038, 0.014, COL_GOLD, 12, 14), mat_gold)
    clasp_node = b.add_node("GoldLeafClasp", clasp_mesh, (0.035, -0.045, 0.160), quat_from_euler(-0.35, 0.15, -0.35))
    scarf_tail_node = b.add_node("ScarfTail", b.add_mesh("ScarfTailMesh", make_scarf_tail(), mat_fabric), (0.0, 0.03, -0.145), quat_from_euler(-0.25, 0.0, 0.0))
    scarf_group = b.add_node("ScarfGroup", translation=(0.0, 0.72, 0.27), rotation=quat_from_euler(rx=0.22), children=[b.add_node("ScarfBodyN", scarf_mesh), clasp_node, scarf_tail_node])

    # Torso & Legs (standing cleanly at y = 0.0)
    torso_node = b.add_node("TorsoSkin", b.add_mesh("SaolaTorsoMesh", make_saola_torso(), mat_fur), (0.0, 0.56, 0.0))
    tail_node = b.add_node("TailGroup", b.add_mesh("SaolaTailMesh", make_saola_tail(), mat_fur), (0.0, 0.60, -0.40), quat_from_euler(rx=-0.18))

    leg_f_mesh = b.add_mesh("LegFrontMesh", make_saola_leg(0.50, False), mat_fur)
    leg_b_mesh = b.add_mesh("LegHindMesh", make_saola_leg(0.51, True), mat_fur)
    leg_fl = b.add_node("LegFL", leg_f_mesh, (0.125, 0.50, 0.24))
    leg_fr = b.add_node("LegFR", leg_f_mesh, (-0.125, 0.50, 0.24))
    leg_bl = b.add_node("LegBL", leg_b_mesh, (0.135, 0.51, -0.26))
    leg_br = b.add_node("LegBR", leg_b_mesh, (-0.135, 0.51, -0.26))

    body_group = b.add_node(
        "BodyGroup",
        children=[torso_node, neck_group, scarf_group, tail_node, leg_fl, leg_fr, leg_bl, leg_br],
    )

    # Toggleable 3D Props (Emerald Play Ball & Open Study Book)
    ball_node = b.add_node("BeachBall", b.add_mesh("BallMesh", make_play_ball(0.16), mat_fabric), (0.58, 0.16, 0.36))
    book_parts = merge_primitives([
        make_rounded_box(0.18, 0.025, 0.14, COL_SCARF_GREEN),
        shift_mesh(make_rounded_box(0.16, 0.030, 0.12, COL_CREAM), dy=0.01),
        shift_mesh(make_rounded_box(0.035, 0.008, 0.035, COL_GOLD), dy=0.042, dz=0.04),
    ])
    book_node = b.add_node("BookProp", b.add_mesh("BookMesh", book_parts, mat_fabric), (0.0, 0.52, 0.68), quat_from_euler(rx=0.32))

    root_node = b.add_node("Root", children=[body_group, ball_node, book_node])

    size_bytes = b.write_glb(OUT_STUDIO_GLB, root_node)
    OUT_PUBLIC_GLB.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUT_STUDIO_GLB, OUT_PUBLIC_GLB)
    total_v = sum(a["count"] for a in b.accessors if a["type"] == "VEC3") // 2
    print(f"Built ZOLA Saola 3D GLB: {OUT_PUBLIC_GLB} ({size_bytes} bytes, vertices={total_v}, nodes={len(b.nodes)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
