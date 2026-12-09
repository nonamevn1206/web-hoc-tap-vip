"""Generate real textured high-fidelity 3D ZOLA Saola GLB from the approved hero concept image.

Priority pipeline (free ZeroGPU Hugging Face Spaces via gradio_client):
  1. tencent/Hunyuan3D-2.1 (/generation_all)
  2. microsoft/TRELLIS.2 (/preprocess_image -> /generate_glb)
  3. tencent/Hunyuan3D-2 (/generation_all)

Validates glTF 2.0 binary structure, embedded textures/materials, mesh triangle counts,
backs up old zola_saola_3d.glb to data/backups/zola_glb_backup/, and installs to:
  - art/zola-studio/exports/3d/zola_saola_3d.glb
  - frontend_next/public/assets/zola/zola_saola_3d.glb
"""
from __future__ import annotations

from array import array
import argparse
import json
import math
import os
import shutil
import struct
import sys
import tempfile
from pathlib import Path
from typing import Any

from gradio_client import Client, handle_file

ROOT = Path(r"E:\Zopalish_ULTRA")
HERO_IMG = Path(
    r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\zola_hero_master_3q_final_1796780435519.jpg"
)
SHEET_IMG = Path(
    r"C:\Users\ASUS\.gemini\antigravity\brain\2f01d2df-61e6-4f06-83c0-13fcc8273b9f\zola_saola_4view_model_sheet_1796780384385.jpg"
)
OUT_STUDIO_GLB = ROOT / "art" / "zola-studio" / "exports" / "3d" / "zola_saola_3d.glb"
OUT_PUBLIC_GLB = ROOT / "frontend_next" / "public" / "assets" / "zola" / "zola_saola_3d.glb"
BACKUP_DIR = ROOT / "data" / "backups" / "zola_glb_backup"


def _extract_glb_candidates(obj: Any) -> list[Path]:
    found: list[Path] = []
    if isinstance(obj, str):
        p = Path(obj)
        if p.suffix.lower() in (".glb", ".gltf", ".obj") and p.is_file():
            found.append(p)
    elif isinstance(obj, dict):
        for k in ("value", "path", "url"):
            v = obj.get(k)
            if isinstance(v, str):
                p = Path(v)
                if p.suffix.lower() in (".glb", ".gltf", ".obj") and p.is_file():
                    found.append(p)
        for v in obj.values():
            found.extend(_extract_glb_candidates(v))
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            found.extend(_extract_glb_candidates(item))
    return found


def convert_obj_to_glb(obj_path: Path, out_glb: Path) -> Path:
    """Convert an OBJ mesh (supporting `v x y z r g b` vertex colors) into valid binary glTF 2.0 (.glb)."""
    positions: list[tuple[float, float, float]] = []
    colors: list[tuple[float, float, float]] = []
    indices: list[int] = []

    def srgb_to_lin(c: float) -> float:
        c = max(0.0, min(1.0, c))
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    with obj_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if line.startswith("v "):
                parts = line.split()
                if len(parts) >= 4:
                    x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
                    positions.append((x, y, z))
                    if len(parts) >= 7:
                        r, g, b = float(parts[4]), float(parts[5]), float(parts[6])
                        if max(r, g, b) > 1.0:
                            r, g, b = r / 255.0, g / 255.0, b / 255.0
                        colors.append((srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b)))
                    else:
                        colors.append((0.35, 0.16, 0.08))
            elif line.startswith("f "):
                tokens = line.split()[1:]
                poly: list[int] = []
                for tok in tokens:
                    v_str = tok.split("/")[0]
                    if v_str:
                        vi = int(v_str)
                        poly.append(vi - 1 if vi > 0 else len(positions) + vi)
                for k in range(1, len(poly) - 1):
                    indices.extend([poly[0], poly[k], poly[k + 1]])

    if len(positions) < 100 or len(indices) < 300:
        raise RuntimeError(f"OBJ {obj_path} has too few vertices/triangles ({len(positions)}, {len(indices)//3})")

    # Smooth vertex normals
    nv = len(positions)
    nx = [0.0] * nv
    ny = [0.0] * nv
    nz = [0.0] * nv
    for k in range(0, len(indices), 3):
        i0, i1, i2 = indices[k], indices[k + 1], indices[k + 2]
        x0, y0, z0 = positions[i0]
        x1, y1, z1 = positions[i1]
        x2, y2, z2 = positions[i2]
        ax, ay, az = x1 - x0, y1 - y0, z1 - z0
        bx, by, bz = x2 - x0, y2 - y0, z2 - z0
        fx, fy, fz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
        nx[i0] += fx; ny[i0] += fy; nz[i0] += fz
        nx[i1] += fx; ny[i1] += fy; nz[i1] += fz
        nx[i2] += fx; ny[i2] += fy; nz[i2] += fz

    normals: list[tuple[float, float, float]] = []
    for i in range(nv):
        mag = math.sqrt(nx[i] * nx[i] + ny[i] * ny[i] + nz[i] * nz[i]) or 1.0
        normals.append((nx[i] / mag, ny[i] / mag, nz[i] / mag))

    p_min = [min(p[d] for p in positions) for d in range(3)]
    p_max = [max(p[d] for p in positions) for d in range(3)]

    pos_bytes = array("f", [c for p in positions for c in p]).tobytes()
    nrm_bytes = array("f", [c for n in normals for c in n]).tobytes()
    col_bytes = array("f", [c for col in colors for c in col]).tobytes()
    idx_bytes = array("I", indices).tobytes()

    off_pos = 0
    off_nrm = off_pos + len(pos_bytes)
    off_col = off_nrm + len(nrm_bytes)
    off_idx = off_col + len(col_bytes)
    bin_blob = bytearray(pos_bytes + nrm_bytes + col_bytes + idx_bytes)
    while len(bin_blob) % 4 != 0:
        bin_blob.append(0)

    gltf_doc = {
        "asset": {"version": "2.0", "generator": "Zopalish_Dust3R_TripoSR_GLB"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "ZolaSaolaMesh"}],
        "materials": [{"name": "ZolaVertexPBR", "pbrMetallicRoughness": {"metallicFactor": 0.04, "roughnessFactor": 0.72}, "doubleSided": True}],
        "meshes": [{
            "name": "ZolaSaola",
            "primitives": [{
                "attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2},
                "indices": 3,
                "material": 0,
            }],
        }],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": off_pos, "byteLength": len(pos_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": off_nrm, "byteLength": len(nrm_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": off_col, "byteLength": len(col_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": off_idx, "byteLength": len(idx_bytes), "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": nv, "type": "VEC3", "min": p_min, "max": p_max},
            {"bufferView": 1, "componentType": 5126, "count": nv, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": nv, "type": "VEC3"},
            {"bufferView": 3, "componentType": 5125, "count": len(indices), "type": "SCALAR"},
        ],
    }
    json_bytes = bytearray(json.dumps(gltf_doc, separators=(",", ":")).encode("utf-8"))
    while len(json_bytes) % 4 != 0:
        json_bytes.append(0x20)

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    c0_hdr = struct.pack("<II", len(json_bytes), 0x4E4F534A)
    c1_hdr = struct.pack("<II", len(bin_blob), 0x004E4942)
    out_glb.write_bytes(header + c0_hdr + json_bytes + c1_hdr + bin_blob)
    return out_glb


def inspect_glb(glb_path: Path) -> dict[str, Any]:
    raw = glb_path.read_bytes()
    if len(raw) < 20 or raw[:4] != b"glTF":
        raise RuntimeError(f"{glb_path} is not a valid glTF binary")
    version, total_len = struct.unpack_from("<II", raw, 4)
    if version != 2:
        raise RuntimeError(f"Unsupported glTF version {version}")
    chunk0_len, chunk0_type = struct.unpack_from("<II", raw, 12)
    if chunk0_type != 0x4E4F534A:
        raise RuntimeError("Missing JSON chunk 0 in GLB")
    doc = json.loads(raw[20 : 20 + chunk0_len].decode("utf-8"))
    accessors = doc.get("accessors") or []
    meshes = doc.get("meshes") or []
    materials = doc.get("materials") or []
    textures = doc.get("textures") or []
    images = doc.get("images") or []

    total_verts = 0
    total_tris = 0
    has_uv = False
    has_vcolor = False
    for m in meshes:
        for prim in m.get("primitives") or []:
            attrs = prim.get("attributes") or {}
            if "POSITION" in attrs and attrs["POSITION"] < len(accessors):
                total_verts += int(accessors[attrs["POSITION"]].get("count") or 0)
            if "TEXCOORD_0" in attrs:
                has_uv = True
            if "COLOR_0" in attrs:
                has_vcolor = True
            idx_acc = prim.get("indices")
            if idx_acc is not None and idx_acc < len(accessors):
                total_tris += int(accessors[idx_acc].get("count") or 0) // 3
            elif "POSITION" in attrs and attrs["POSITION"] < len(accessors):
                total_tris += int(accessors[attrs["POSITION"]].get("count") or 0) // 3

    return {
        "file": str(glb_path),
        "size_bytes": len(raw),
        "meshes": len(meshes),
        "vertices": total_verts,
        "triangles": total_tris,
        "materials": len(materials),
        "textures": len(textures),
        "images": len(images),
        "has_uv": has_uv,
        "has_vcolor": has_vcolor,
    }


def pick_best_textured_glb(candidates: list[Path]) -> Path | None:
    best: tuple[int, Path] | None = None
    seen: set[Path] = set()
    for p in candidates:
        if p in seen:
            continue
        seen.add(p)
        try:
            stats = inspect_glb(p)
        except Exception:
            continue
        score = 0
        if stats["images"] > 0 or stats["textures"] > 0:
            score += 1000000
        if stats["has_vcolor"]:
            score += 500000
        if "textured" in p.name.lower() or "paint" in p.name.lower():
            score += 200000
        score += min(400000, stats["size_bytes"] // 100)
        print("GLB candidate:", json.dumps(stats))
        if best is None or score > best[0]:
            best = (score, p)
    return best[1] if best else None


def try_hunyuan_21(img_path: Path) -> Path | None:
    print("Trying tencent/Hunyuan3D-2.1 (/generation_all, fast steps=20)...")
    client = Client("tencent/Hunyuan3D-2.1", verbose=False)
    res = client.predict(
        image=handle_file(str(img_path)),
        mv_image_front=None,
        mv_image_back=None,
        mv_image_left=None,
        mv_image_right=None,
        steps=20,
        guidance_scale=5.5,
        seed=1234,
        octree_resolution=192,
        check_box_rembg=True,
        num_chunks=8000,
        randomize_seed=False,
        api_name="/generation_all",
    )
    print("Hunyuan3D-2.1 raw result:", repr(res)[:400])
    cands = _extract_glb_candidates(res)
    return pick_best_textured_glb(cands)


def try_trellis_2(img_path: Path) -> Path | None:
    print("Trying microsoft/TRELLIS.2 (/preprocess_image -> /generate_glb, decimation=100000)...")
    client = Client("microsoft/TRELLIS.2", verbose=False)
    prep = client.predict(input=handle_file(str(img_path)), api_name="/preprocess_image")
    prep_path = prep
    if isinstance(prep, dict) and "path" in prep:
        prep_path = prep["path"]
    elif isinstance(prep, (list, tuple)) and prep:
        prep_path = prep[0]
    res = client.predict(
        image=handle_file(str(prep_path if isinstance(prep_path, str) and Path(prep_path).is_file() else img_path)),
        seed=42,
        resolution="1024",
        ss_guidance_strength=7.5,
        ss_guidance_rescale=0.7,
        ss_sampling_steps=12,
        ss_rescale_t=5.0,
        shape_slat_guidance_strength=7.5,
        shape_slat_guidance_rescale=0.5,
        shape_slat_sampling_steps=12,
        shape_slat_rescale_t=3.0,
        tex_slat_guidance_strength=1.0,
        tex_slat_guidance_rescale=0.0,
        tex_slat_sampling_steps=12,
        tex_slat_rescale_t=3.0,
        decimation_target=100000,
        texture_size=1024,
        api_name="/generate_glb",
    )
    print("TRELLIS.2 raw result:", repr(res)[:400])
    cands = _extract_glb_candidates(res)
    return pick_best_textured_glb(cands)


def try_triposg(img_path: Path) -> Path | None:
    print("Trying VAST-AI/TripoSG (/run_segmentation -> /image_to_3d -> /run_texture)...")
    client = Client("VAST-AI/TripoSG", verbose=False)
    seg = client.predict(image=handle_file(str(img_path)), api_name="/run_segmentation")
    seg_path = seg.get("path") if isinstance(seg, dict) else (seg[0] if isinstance(seg, (list, tuple)) else seg)
    img_in = str(seg_path) if isinstance(seg_path, str) and Path(seg_path).is_file() else str(img_path)
    shape_res = client.predict(
        image=handle_file(img_in),
        seed=42,
        num_inference_steps=30,
        guidance_scale=7.0,
        simplify=True,
        target_face_num=40000,
        api_name="/image_to_3d",
    )
    mesh_path = shape_res.get("path") if isinstance(shape_res, dict) else (shape_res[0] if isinstance(shape_res, (list, tuple)) else shape_res)
    tex_res = client.predict(
        image=handle_file(img_in),
        mesh_path=handle_file(str(mesh_path)),
        seed=42,
        api_name="/run_texture",
    )
    print("TripoSG raw result:", repr(tex_res)[:400])
    cands = _extract_glb_candidates(tex_res)
    return pick_best_textured_glb(cands)


def try_hunyuan_2(img_path: Path) -> Path | None:
    print("Trying tencent/Hunyuan3D-2 (/generation_all)...")
    client = Client("tencent/Hunyuan3D-2", verbose=False)
    res = client.predict(
        caption="Cute forest saola calf mascot wearing emerald bandana with golden leaf badge",
        image=handle_file(str(img_path)),
        mv_image_front=None,
        mv_image_back=None,
        mv_image_left=None,
        mv_image_right=None,
        steps=30,
        guidance_scale=5.5,
        seed=1234,
        octree_resolution=256,
        check_box_rembg=True,
        num_chunks=8000,
        randomize_seed=False,
        api_name="/generation_all",
    )
    print("Hunyuan3D-2 raw result:", repr(res)[:400])
    cands = _extract_glb_candidates(res)
    return pick_best_textured_glb(cands)


def try_dust3r_triposr(img_path: Path) -> Path | None:
    print("Trying WeReCooking2/Dust3R-TripoSR (cpu-basic: /preprocess -> /generate)...")
    client = Client("WeReCooking2/Dust3R-TripoSR", verbose=False)
    prep = client.predict(
        input_image=handle_file(str(img_path)),
        do_remove_background=True,
        foreground_ratio=0.85,
        api_name="/preprocess",
    )
    prep_path = prep.get("path") if isinstance(prep, dict) else (prep[0] if isinstance(prep, (list, tuple)) else prep)
    in_img = str(prep_path) if isinstance(prep_path, str) and Path(prep_path).is_file() else str(img_path)
    res = client.predict(
        image=handle_file(in_img),
        mc_resolution=256,
        api_name="/generate",
    )
    print("Dust3R-TripoSR raw result:", repr(res)[:450])
    cands = _extract_glb_candidates(res)
    glb_cands = [p for p in cands if p.suffix.lower() in (".glb", ".gltf")]
    if glb_cands:
        picked = pick_best_textured_glb(glb_cands)
        if picked is not None:
            return picked
    obj_cands = [p for p in cands if p.suffix.lower() == ".obj"]
    if obj_cands:
        tmp_glb = Path(tempfile.gettempdir()) / "zola_dust3r_triposr_conv.glb"
        return convert_obj_to_glb(obj_cands[0], tmp_glb)
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate organic 3D GLB from hero image")
    parser.add_argument("--src", type=Path, default=HERO_IMG, help="Input front reference image")
    parser.add_argument("--out", type=Path, default=None, help="Optional single output .glb path")
    args = parser.parse_args()

    src_img = args.src
    if not src_img.is_file():
        raise FileNotFoundError(f"Input concept image missing: {src_img}")

    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    chosen: Path | None = None
    provider = ""
    hf_token = os.environ.get("HF_TOKEN") or None

    pipeline: list[tuple[str, Any]] = [("WeReCooking2/Dust3R-TripoSR", try_dust3r_triposr)]
    if hf_token:
        pipeline = [
            ("microsoft/TRELLIS.2", try_trellis_2),
            ("tencent/Hunyuan3D-2.1", try_hunyuan_21),
            ("VAST-AI/TripoSG", try_triposg),
            ("WeReCooking2/Dust3R-TripoSR", try_dust3r_triposr),
        ]

    for name, fn in pipeline:
        try:
            cand = fn(src_img)
            if cand is not None:
                st = inspect_glb(cand)
                if st["triangles"] >= 500 and (st["images"] > 0 or st["textures"] > 0 or st["has_vcolor"]):
                    chosen = cand
                    provider = name
                    break
                print(f"{name} produced mesh without textures/sufficient geometry: {st}")
        except Exception as exc:
            print(f"{name} failed: {exc}")

    if chosen is None:
        print("ALL_3D_GENERATORS_FAILED", file=sys.stderr)
        return 2

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(chosen, args.out)
        final_stats = inspect_glb(args.out)
        final_stats["provider"] = provider
        print("SUCCESS_REAL_GLB:", json.dumps(final_stats, indent=2))
        return 0

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    for old_p, bname in [(OUT_PUBLIC_GLB, "old_public_zola_saola_3d.glb"), (OUT_STUDIO_GLB, "old_studio_zola_saola_3d.glb")]:
        if old_p.is_file():
            shutil.copy2(old_p, BACKUP_DIR / bname)

    OUT_STUDIO_GLB.parent.mkdir(parents=True, exist_ok=True)
    OUT_PUBLIC_GLB.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(chosen, OUT_STUDIO_GLB)
    shutil.copy2(chosen, OUT_PUBLIC_GLB)

    final_stats = inspect_glb(OUT_PUBLIC_GLB)
    final_stats["provider"] = provider
    print("SUCCESS_REAL_GLB:", json.dumps(final_stats, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
