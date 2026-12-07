"""Procedural High-Poly Pixar-Chibi Volumetric 3D Zopa Dolphin GLB Generator (Refined V25.8).

Builds E:\\Zopalish_ULTRA\\frontend_next\\public\\assets\\zopa\\zopa_dolphin_3d.glb (glTF 2.0 binary)
with pure Python stdlib parametric sculpting, crisp non-blurry geometric mouth cavity,
clean layered Pixar eyes, bold golden Star 'Z' medallion, rounded paddle flippers,
fitted graduation cap + tassel, and toggleable BeachBall / BookProp.
"""
from __future__ import annotations

from array import array
import json
import math
import struct
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUT_GLB = ROOT / "frontend_next" / "public" / "assets" / "zopa" / "zopa_dolphin_3d.glb"


def hex_to_linear(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    vals = []
    for k in (0, 2, 4):
        c = int(h[k:k + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (vals[0], vals[1], vals[2])


COL_SKIN_TOP = hex_to_linear("#2DC0F5")
COL_SKIN_MID = hex_to_linear("#18A4E6")
COL_SKIN_BRIGHT = hex_to_linear("#6EE0FF")
COL_BELLY = hex_to_linear("#FFF8F0")
COL_BLUSH = hex_to_linear("#FDA4AF")
COL_MOUTH_IN = hex_to_linear("#881337")
COL_TONGUE = hex_to_linear("#FB7185")
COL_EYE_DARK = hex_to_linear("#071326")
COL_EYE_IRIS = hex_to_linear("#2563EB")
COL_EYE_IRIS_HI = hex_to_linear("#38BDF8")
COL_WHITE = hex_to_linear("#FFFFFF")
COL_CAP_DARK = hex_to_linear("#1E3A8A")
COL_CAP_TOP = hex_to_linear("#284BB8")
COL_GOLD = hex_to_linear("#FACC15")
COL_GOLD_DEEP = hex_to_linear("#D97706")
COL_SCARF_BLUE = hex_to_linear("#1D4ED8")
COL_SCARF_STRIPE = hex_to_linear("#38BDF8")
COL_CORAL = hex_to_linear("#FB7185")


def lerp_col(a: tuple[float, float, float], b: tuple[float, float, float], w: float) -> tuple[float, float, float]:
    w = 0.0 if w < 0.0 else (1.0 if w > 1.0 else w)
    return (a[0] * (1.0 - w) + b[0] * w, a[1] * (1.0 - w) + b[1] * w, a[2] * (1.0 - w) + b[2] * w)


MeshData = tuple[list[tuple[float, float, float]], list[tuple[float, float, float]], list[tuple[float, float, float]], list[int]]


def compute_smooth_normals(pos: list[tuple[float, float, float]], idx: list[int]) -> list[tuple[float, float, float]]:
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


def make_grid_indices(nu: int, nv: int, wrap_u: bool = False, wrap_v: bool = True, flip: bool = False) -> list[int]:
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
    ap: list[tuple[float, float, float]] = []
    an: list[tuple[float, float, float]] = []
    ac: list[tuple[float, float, float]] = []
    ai: list[int] = []
    off = 0
    for p, n, c, idx in parts:
        ap.extend(p)
        an.extend(n)
        ac.extend(c)
        ai.extend([i + off for i in idx])
        off += len(p)
    return ap, an, ac, ai


def make_sphere(rx: float, ry: float, rz: float, color: tuple[float, float, float],
                nu: int = 20, nv: int = 28, center: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> MeshData:
    pos: list[tuple[float, float, float]] = []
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
    nu, nv = 12, 24
    pos: list[tuple[float, float, float]] = []
    for i in range(nu):
        u = (math.pi * 0.54) * i / (nu - 1)
        su, cu = math.sin(u), math.cos(u)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            pos.append((rx * su * math.cos(v), ry * cu, rz * su * math.sin(v)))
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), [color] * len(pos), idx


def make_chibi_head_and_snout() -> MeshData:
    """Clean plush sky-blue dolphin head dome with cream cheeks & smooth upturned rostrum (no blurry paint)."""
    nu, nv = 46, 58
    pos: list[tuple[float, float, float]] = []
    col: list[tuple[float, float, float]] = []
    for i in range(nu):
        u = math.pi * i / (nu - 1)
        su, cu = math.sin(u), math.cos(u)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            sx, sy, sz = su * math.sin(v), cu, su * math.cos(v)

            rx = 0.61 * (1.0 + 0.07 * math.exp(-((sy + 0.14) ** 2) / 0.18))
            x = rx * sx
            y = 0.53 * sy
            z = 0.55 * sz

            # Cute upturned dolphin upper beak facing +Z
            if sz > 0.0:
                snout = math.exp(-((sx / 0.34) ** 2 + ((sy + 0.12) / 0.21) ** 2)) * sz
                z += 0.20 * (snout ** 1.15)
                y += 0.055 * snout
            # Chubby cheeks
            cheek = math.exp(-(((abs(sx) - 0.55) / 0.24) ** 2 + ((sy + 0.18) / 0.22) ** 2 + ((sz - 0.35) / 0.45) ** 2))
            x += (1.0 if sx >= 0 else -1.0) * 0.05 * cheek
            z += 0.028 * cheek

            pos.append((x, y, z))

            # Clean crisp gradient from bright sky-blue crown to soft cream lower face
            crown_w = max(0.0, min(1.0, (y - 0.14) / 0.36))
            c = lerp_col(COL_SKIN_TOP, COL_SKIN_BRIGHT, 0.32 * crown_w)
            chin_curve = -0.19 + 0.10 * math.exp(-((x / 0.32) ** 2))
            belly_w = max(0.0, min(1.0, (chin_curve - y) / 0.055)) * max(0.0, min(1.0, (z + 0.18) / 0.24))
            c = lerp_col(c, COL_BELLY, belly_w)
            col.append(c)

    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), col, idx


def make_chibi_body() -> MeshData:
    nu, nv = 34, 44
    pos: list[tuple[float, float, float]] = []
    col: list[tuple[float, float, float]] = []
    for i in range(nu):
        t = i / (nu - 1)
        rad_x = 0.42 * (1.0 - 0.72 * (t ** 1.45)) + 0.07 * math.sin(math.pi * t)
        rad_z = 0.40 * (1.0 - 0.68 * (t ** 1.4)) + 0.08 * math.sin(math.pi * t)
        cy = 0.08 - 0.72 * t
        cz = -0.02 - 0.16 * (t ** 1.65) - 0.05 * math.sin(math.pi * t)
        cap = (0.72 + 7.0 * t) if t < 0.04 else ((1.0 - 12.0 * (t - 0.96)) if t > 0.96 else 1.0)
        cap = max(0.02, cap)
        y_norm = (cy + 0.64) / 0.72
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            px = rad_x * math.sin(v) * cap
            pz = cz + rad_z * math.cos(v) * cap
            pos.append((px, cy, pz))
            front_cos = math.cos(v)
            belly_w = max(0.0, min(1.0, (front_cos - 0.10) / 0.24)) * max(0.32, min(1.0, 1.0 - abs(y_norm - 0.45) * 0.45))
            col.append(lerp_col(COL_SKIN_MID, COL_BELLY, belly_w))
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), col, idx


def make_paddle_fin(length: float, width: float, thick: float, sweep_z: float = -0.10,
                    arch_y: float = 0.04, color: tuple[float, float, float] = COL_SKIN_TOP,
                    mirror_x: bool = False) -> MeshData:
    """Cute rounded plush dolphin paddle fin extending outward along +X (or -X when mirrored)."""
    nu, nv = 20, 26
    pos: list[tuple[float, float, float]] = []
    for i in range(nu):
        s = i / (nu - 1)
        # Round bulbous chibi paddle profile (wide around s=0.65, softly rounded tip at s=1.0)
        envelope = math.sqrt(max(0.0, 1.0 - ((s - 0.45) / 0.57) ** 2)) if s < 0.98 else 0.12
        chord = width * (0.55 + 0.65 * math.sin(math.pi * min(0.98, 0.22 + 0.72 * s))) * (0.95 if s < 0.85 else envelope)
        t_prof = thick * (0.65 + 0.45 * math.sin(math.pi * s)) * (0.9 if s < 0.85 else envelope)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            px = (-1.0 if mirror_x else 1.0) * (length * s)
            py = t_prof * math.sin(v) + arch_y * (s ** 1.3)
            pz = chord * math.cos(v) + sweep_z * (s ** 1.4)
            pos.append((px, py, pz))
    idx = make_grid_indices(nu, nv, flip=mirror_x)
    return pos, compute_smooth_normals(pos, idx), [color] * len(pos), idx


def make_dorsal_fin() -> MeshData:
    nu, nv = 16, 22
    pos: list[tuple[float, float, float]] = []
    for i in range(nu):
        s = i / (nu - 1)
        chord = 0.22 * (1.0 - 0.68 * s) * math.sin(math.pi * min(0.99, 0.2 + 0.76 * s))
        thick = 0.068 * (1.0 - 0.72 * s)
        tip = max(0.08, math.sqrt(max(0.01, (1.0 - s) / 0.12))) if s > 0.88 else 1.0
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            pos.append((
                thick * math.sin(v) * tip,
                0.32 * s + 0.04 * math.sin(math.pi * s),
                chord * math.cos(v) * tip - 0.20 * (s ** 1.45),
            ))
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), [COL_SKIN_TOP] * len(pos), idx


def make_tail_flukes() -> MeshData:
    parts: list[MeshData] = []
    for sign in (-1.0, 1.0):
        nu, nv = 16, 22
        pos: list[tuple[float, float, float]] = []
        for i in range(nu):
            s = i / (nu - 1)
            chord = 0.19 * (0.65 + 0.55 * math.sin(math.pi * min(0.98, 0.2 + 0.75 * s)))
            thick = 0.048 * (1.0 - 0.62 * s)
            tip = max(0.10, math.sqrt(max(0.01, (1.0 - s) / 0.14))) if s > 0.86 else 1.0
            for j in range(nv):
                v = 2.0 * math.pi * j / nv
                pos.append((
                    sign * (0.35 * s + 0.02),
                    thick * math.sin(v) * tip + 0.07 * (s ** 1.3),
                    chord * math.cos(v) * tip - 0.19 * (s ** 1.4),
                ))
        idx = make_grid_indices(nu, nv, flip=(sign < 0))
        parts.append((pos, compute_smooth_normals(pos, idx), [COL_SKIN_TOP] * len(pos), idx))
    return merge_primitives(parts)


def make_torus(major_r: float, minor_r: float, color: tuple[float, float, float], scale_y: float = 1.0,
               nu: int = 34, nv: int = 14) -> MeshData:
    pos: list[tuple[float, float, float]] = []
    for i in range(nu):
        u = 2.0 * math.pi * i / nu
        cu, su = math.cos(u), math.sin(u)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            pos.append(((major_r + minor_r * math.cos(v)) * cu, minor_r * math.sin(v) * scale_y, (major_r + minor_r * math.cos(v)) * su))
    idx = make_grid_indices(nu, nv, wrap_u=True, wrap_v=True)
    return pos, compute_smooth_normals(pos, idx), [color] * len(pos), idx


def make_rounded_box(hx: float, hy: float, hz: float, color: tuple[float, float, float],
                     nu: int = 16, nv: int = 20) -> MeshData:
    def spow(val: float, p: float) -> float:
        return (1.0 if val >= 0 else -1.0) * (abs(val) ** p)
    pos: list[tuple[float, float, float]] = []
    for i in range(nu):
        u = math.pi * i / (nu - 1)
        su, cu = math.sin(u), math.cos(u)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            pos.append((hx * spow(su, 0.28) * spow(math.cos(v), 0.28), hy * spow(cu, 0.28), hz * spow(su, 0.28) * spow(math.sin(v), 0.28)))
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), [color] * len(pos), idx


def make_plump_star(outer_r: float = 0.135, inner_r: float = 0.072, thick: float = 0.036,
                    color: tuple[float, float, float] = COL_GOLD) -> MeshData:
    n_pts = 10
    verts: list[tuple[float, float, float]] = [(0.0, 0.0, thick), (0.0, 0.0, -thick)]
    cols: list[tuple[float, float, float]] = [color, color]
    for k in range(n_pts):
        ang = math.pi / 2 + k * math.pi / 5
        r = outer_r if k % 2 == 0 else inner_r
        px, py = r * math.cos(ang), r * math.sin(ang)
        verts.extend(((px, py, thick * 0.25), (px, py, -thick * 0.25)))
        c_edge = color if k % 2 == 0 else COL_GOLD_DEEP
        cols.extend((c_edge, c_edge))
    idx: list[int] = []
    for k in range(n_pts):
        kn = (k + 1) % n_pts
        f0, b0, f1, b1 = 2 + 2 * k, 3 + 2 * k, 2 + 2 * kn, 3 + 2 * kn
        idx.extend((0, f0, f1, 1, b1, b0, f0, b0, b1, f0, b1, f1))
    return verts, compute_smooth_normals(verts, idx), cols, idx


def make_beach_ball(radius: float = 0.23) -> MeshData:
    nu, nv = 20, 30
    pos: list[tuple[float, float, float]] = []
    col: list[tuple[float, float, float]] = []
    palette = [COL_SKIN_TOP, COL_WHITE, COL_GOLD, COL_WHITE, COL_CORAL, COL_WHITE]
    for i in range(nu):
        u = math.pi * i / (nu - 1)
        su, cu = math.sin(u), math.cos(u)
        pole = (u < 0.38) or (u > math.pi - 0.38)
        for j in range(nv):
            v = 2.0 * math.pi * j / nv
            pos.append((radius * su * math.cos(v), radius * cu, radius * su * math.sin(v)))
            col.append(COL_GOLD if pole else palette[int((v / (2.0 * math.pi)) * 6) % 6])
    idx = make_grid_indices(nu, nv)
    return pos, compute_smooth_normals(pos, idx), col, idx


def quat_from_euler(rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> list[float]:
    cx, sx = math.cos(rx * 0.5), math.sin(rx * 0.5)
    cy, sy = math.cos(ry * 0.5), math.sin(ry * 0.5)
    cz, sz = math.cos(rz * 0.5), math.sin(rz * 0.5)
    return [
        float(sx * cy * cz - cx * sy * sz),
        float(cx * sy * cz + sx * cy * sz),
        float(cx * cy * sz - sx * sy * cz),
        float(cx * cy * cz + sx * sy * sz),
    ]


class GLBBuilder:
    def __init__(self) -> None:
        self.bin_buf = bytearray()
        self.buffer_views: list[dict[str, Any]] = []
        self.accessors: list[dict[str, Any]] = []
        self.meshes: list[dict[str, Any]] = []
        self.nodes: list[dict[str, Any]] = []
        self.materials: list[dict[str, Any]] = []

    def add_material(self, name: str, roughness: float = 0.30, metallic: float = 0.04,
                     emissive: tuple[float, float, float] = (0.0, 0.0, 0.0), double_sided: bool = True) -> int:
        mat: dict[str, Any] = {
            "name": name,
            "pbrMetallicRoughness": {"baseColorFactor": [1.0, 1.0, 1.0, 1.0], "metallicFactor": metallic, "roughnessFactor": roughness},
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
        self.buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(raw), "target": target})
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

        p_acc = len(self.accessors); self.accessors.append({"bufferView": p_bv, "componentType": 5126, "count": len(pos), "type": "VEC3", "min": [min_x, min_y, min_z], "max": [max_x, max_y, max_z]})
        n_acc = len(self.accessors); self.accessors.append({"bufferView": n_bv, "componentType": 5126, "count": len(nrm), "type": "VEC3"})
        c_acc = len(self.accessors); self.accessors.append({"bufferView": c_bv, "componentType": 5126, "count": len(col), "type": "VEC3"})
        i_acc = len(self.accessors); self.accessors.append({"bufferView": i_bv, "componentType": 5125, "count": len(idx), "type": "SCALAR"})

        m_idx = len(self.meshes)
        self.meshes.append({"name": name, "primitives": [{"attributes": {"POSITION": p_acc, "NORMAL": n_acc, "COLOR_0": c_acc}, "indices": i_acc, "material": mat_idx}]})
        return m_idx

    def add_node(self, name: str, mesh_idx: int | None = None,
                 translation: tuple[float, float, float] = (0.0, 0.0, 0.0),
                 rotation: list[float] | None = None,
                 scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
                 children: list[int] | None = None) -> int:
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
        while len(self.bin_buf) % 4 != 0: self.bin_buf.append(0)
        gltf = {
            "asset": {"version": "2.0", "generator": "Zopalish Zopa-3D Chibi Sculptor V25.8"},
            "scene": 0, "scenes": [{"name": "ZopaScene", "nodes": [root_node]}],
            "nodes": self.nodes, "meshes": self.meshes, "materials": self.materials,
            "accessors": self.accessors, "bufferViews": self.buffer_views, "buffers": [{"byteLength": len(self.bin_buf)}],
        }
        j_bytes = bytearray(json.dumps(gltf, separators=(",", ":")).encode("utf-8"))
        while len(j_bytes) % 4 != 0: j_bytes.extend(b" ")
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
    mat_skin = b.add_material("ZopaGlossySkin", roughness=0.26, metallic=0.04)
    mat_eye = b.add_material("ZopaGlossyEye", roughness=0.04, metallic=0.12)
    mat_fabric = b.add_material("ZopaCapScarf", roughness=0.44, metallic=0.04)
    mat_gold = b.add_material("ZopaGold", roughness=0.22, metallic=0.72, emissive=(0.14, 0.09, 0.01))
    mat_white_emit = b.add_material("ZopaHighlight", roughness=0.05, metallic=0.0, emissive=(0.55, 0.55, 0.55))

    head_mesh = b.add_mesh("HeadMesh", make_chibi_head_and_snout(), mat_skin)

    # Crisp concave smiling inner-mouth tucked behind upper rostrum (never bulging outward)
    mouth_inner = make_sphere(0.142, 0.062, 0.055, COL_MOUTH_IN, 14, 18, (0.0, -0.215, 0.455))
    mouth_cavity_mesh = b.add_mesh("MouthCavityMesh", mouth_inner, mat_fabric)
    mouth_cavity_node = b.add_node("MouthCavity", mouth_cavity_mesh)

    # Tucked articulated lower jaw & cute tongue snugly recessed beneath smile curve
    jaw_chin = make_sphere(0.142, 0.052, 0.105, COL_BELLY, 14, 18, (0.0, -0.018, 0.045))
    jaw_tongue = make_sphere(0.098, 0.036, 0.072, COL_TONGUE, 12, 14, (0.0, 0.014, 0.048))
    jaw_mesh = b.add_mesh("JawMesh", merge_primitives([jaw_chin, jaw_tongue]), mat_skin)
    jaw_node = b.add_node("JawGroup", jaw_mesh, (0.0, -0.238, 0.418), quat_from_euler(rx=0.14))

    # Big joyful Pixar Eyes (clean outer obsidian rim surrounding sapphire iris & twin catchlights)
    def build_eye(side: float) -> int:
        rim = make_sphere(0.132, 0.155, 0.082, COL_EYE_DARK, 18, 22, (0.0, 0.0, 0.0))
        iris = make_sphere(0.104, 0.120, 0.066, COL_EYE_IRIS, 16, 20, (0.0, -0.004, 0.028))
        pupil = make_sphere(0.072, 0.088, 0.058, COL_EYE_DARK, 14, 18, (0.0, 0.006, 0.048))
        glint1 = make_sphere(0.036, 0.040, 0.026, COL_WHITE, 10, 12, (-side * 0.034, 0.052, 0.094))
        glint2 = make_sphere(0.017, 0.019, 0.014, COL_WHITE, 8, 10, (side * 0.030, -0.042, 0.088))
        eye_main = b.add_mesh(f"EyeCore_{side}", merge_primitives([rim, iris, pupil]), mat_eye)
        glint_m = b.add_mesh(f"EyeGlint_{side}", merge_primitives([glint1, glint2]), mat_white_emit)
        return b.add_node(
            f"Eye{'L' if side > 0 else 'R'}",
            translation=(side * 0.245, 0.045, 0.488),
            rotation=quat_from_euler(rx=-0.06, ry=side * 0.24),
            children=[b.add_node(f"EyeCoreN_{side}", eye_main), b.add_node(f"EyeGlintN_{side}", glint_m)],
        )

    eye_l = build_eye(1.0)
    eye_r = build_eye(-1.0)

    lid_mesh = b.add_mesh("EyelidShell", make_eyelid(0.142, 0.165, 0.095, COL_SKIN_TOP), mat_skin)
    eyelid_l = b.add_node("EyelidL", lid_mesh, (0.245, 0.055, 0.488), quat_from_euler(rx=-1.38, ry=0.24))
    eyelid_r = b.add_node("EyelidR", lid_mesh, (-0.245, 0.055, 0.488), quat_from_euler(rx=-1.38, ry=-0.24))

    # Happy friendly curved eyebrows (raised toward center, gently arched outward)
    brow_mesh = b.add_mesh("EyebrowArc", make_sphere(0.064, 0.014, 0.020, COL_CAP_DARK, 10, 14), mat_fabric)
    brow_l = b.add_node("BrowL", brow_mesh, (0.24, 0.238, 0.492), quat_from_euler(0.1, 0.24, -0.16))
    brow_r = b.add_node("BrowR", brow_mesh, (-0.24, 0.238, 0.492), quat_from_euler(0.1, -0.24, 0.16))

    cheek_mesh = b.add_mesh("CheekBlush", make_sphere(0.105, 0.064, 0.036, COL_BLUSH, 12, 16), mat_skin)
    cheek_l = b.add_node("CheekL", cheek_mesh, (0.37, -0.11, 0.455), quat_from_euler(0.12, 0.45))
    cheek_r = b.add_node("CheekR", cheek_mesh, (-0.37, -0.11, 0.455), quat_from_euler(0.12, -0.45))

    # Seated graduation cap slightly snugger so cap + tassel always remain 100% in frame
    cap_skull = make_sphere(0.30, 0.15, 0.30, COL_CAP_DARK, 14, 22, (0.0, -0.04, 0.0))
    cap_board = shift_mesh(make_rounded_box(0.42, 0.038, 0.42, COL_CAP_TOP), dy=0.105)
    cap_btn = make_sphere(0.044, 0.026, 0.044, COL_GOLD, 10, 12, (0.0, 0.145, 0.0))
    cap_mesh = b.add_mesh("CapMesh", merge_primitives([cap_skull, cap_board, cap_btn]), mat_fabric)

    tassel_cord = make_sphere(0.020, 0.14, 0.020, COL_GOLD, 8, 10, (0.0, -0.12, 0.0))
    tassel_bell = make_sphere(0.044, 0.088, 0.044, COL_GOLD_DEEP, 10, 14, (0.0, -0.26, 0.0))
    tassel_mesh = b.add_mesh("TasselMesh", merge_primitives([tassel_cord, tassel_bell]), mat_gold)
    tassel_node = b.add_node("Tassel", tassel_mesh, (0.40, 0.095, 0.10), quat_from_euler(rz=0.16))
    cap_node = b.add_node("CapGroup", cap_mesh, (0.07, 0.50, -0.02), quat_from_euler(-0.08, 0.28, -0.16), children=[tassel_node])

    head_group = b.add_node(
        "HeadGroup", translation=(0.0, 0.42, 0.04),
        children=[
            b.add_node("HeadSkinNode", head_mesh),
            mouth_cavity_node, jaw_node,
            eye_l, eye_r, eyelid_l, eyelid_r, brow_l, brow_r, cheek_l, cheek_r, cap_node,
        ],
    )

    torso_mesh = b.add_mesh("BodyMesh", make_chibi_body(), mat_skin)
    torso_node = b.add_node("BodySkinNode", torso_mesh)
    dorsal_mesh = b.add_mesh("DorsalMesh", make_dorsal_fin(), mat_skin)
    dorsal_node = b.add_node("DorsalFin", dorsal_mesh, (0.0, 0.02, -0.39), quat_from_euler(rx=-0.45))

    fin_r_mesh = b.add_mesh("FinRMesh", make_paddle_fin(0.42, 0.16, 0.072, -0.08, 0.04, mirror_x=False), mat_skin)
    fin_l_mesh = b.add_mesh("FinLMesh", make_paddle_fin(0.42, 0.16, 0.072, -0.08, 0.04, mirror_x=True), mat_skin)
    fin_l = b.add_node("FinL", fin_l_mesh, (-0.37, -0.08, 0.08), quat_from_euler(0.15, 0.22, 0.32))
    fin_r = b.add_node("FinR", fin_r_mesh, (0.37, -0.08, 0.08), quat_from_euler(0.15, -0.22, -0.32))

    tail_mesh = b.add_mesh("TailMesh", make_tail_flukes(), mat_skin)
    tail_node = b.add_node("TailGroup", tail_mesh, (0.0, -0.62, -0.22), quat_from_euler(rx=-0.42))

    scarf_ring = make_torus(0.36, 0.075, COL_SCARF_BLUE, 1.32)
    scarf_stripe = make_torus(0.39, 0.030, COL_SCARF_STRIPE, 1.15)
    scarf_mesh = b.add_mesh("ScarfMesh", merge_primitives([scarf_ring, scarf_stripe]), mat_fabric)
    scarf_tail_mesh = b.add_mesh("ScarfTailMesh", make_paddle_fin(0.34, 0.11, 0.032, -0.22, -0.04, COL_SCARF_BLUE), mat_fabric)
    scarf_tail_node = b.add_node("ScarfTail", scarf_tail_mesh, (0.29, -0.04, 0.04), quat_from_euler(0.2, -0.45, -0.28))

    # Golden Star Medallion + crisp 3-bar embossed 'Z' badge
    star_mesh = b.add_mesh("StarMedallionMesh", make_plump_star(0.14, 0.074, 0.038, COL_GOLD), mat_gold)
    z_top = shift_mesh(make_rounded_box(0.038, 0.009, 0.014, COL_WHITE), dy=0.028, dz=0.036)
    z_diag = shift_mesh(rot_z_mesh(make_rounded_box(0.044, 0.0085, 0.014, COL_WHITE), 0.78), dz=0.036)
    z_bot = shift_mesh(make_rounded_box(0.038, 0.009, 0.014, COL_WHITE), dy=-0.028, dz=0.036)
    z_mesh = b.add_mesh("StarZMesh", merge_primitives([z_top, z_diag, z_bot]), mat_white_emit)
    star_node = b.add_node("StarMedallion", star_mesh, (0.0, -0.055, 0.415), quat_from_euler(rx=-0.10), children=[b.add_node("StarZBadge", z_mesh)])
    scarf_group = b.add_node("ScarfGroup", translation=(0.0, 0.02, 0.03), children=[b.add_node("ScarfCollar", scarf_mesh), scarf_tail_node, star_node])

    ball_mesh = b.add_mesh("BeachBallMesh", make_beach_ball(0.22), mat_skin)
    ball_node = b.add_node("BeachBall", ball_mesh, (0.86, -0.52, 0.38))

    book_cover = make_rounded_box(0.24, 0.28, 0.038, COL_SCARF_BLUE)
    book_pages = shift_mesh(make_rounded_box(0.20, 0.24, 0.050, COL_BELLY), dx=0.02, dz=0.012)
    book_z = shift_mesh(make_rounded_box(0.055, 0.055, 0.012, COL_GOLD), dy=-0.12, dz=0.044)
    book_mesh = b.add_mesh("BookPropMesh", merge_primitives([book_cover, book_pages, book_z]), mat_fabric)
    book_node = b.add_node("BookProp", book_mesh, (-0.16, -0.18, 0.50), quat_from_euler(-0.28, 0.22, 0.14))

    body_group = b.add_node("BodyGroup", translation=(0.0, 0.06, 0.0), children=[torso_node, dorsal_node, fin_l, fin_r, tail_node, scarf_group, head_group])
    root_node = b.add_node("Root", children=[body_group, ball_node, book_node])

    size_bytes = b.write_glb(OUT_GLB, root_node)
    total_v = sum(a["count"] for a in b.accessors if a["type"] == "VEC3") // 3
    print(f"WROTE {OUT_GLB} ({size_bytes / 1024:.1f} KiB, vertices={total_v})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
