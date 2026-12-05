"""
Zopalish V19.2 — Studio-Grade Pixar Zopa Mascot Generator in Blender 4.2.9 LTS.
Builds a single seamless organic Catmull-Clark subdivided dolphin mesh faithful to
zopa-official-concept.jpg, authors Pixar PBR materials, 10-bone Armature Rig,
6 NLA animations, 5 sculpted/PBR accessories, exports staging GLB, renders
4 high-resolution angles + MP4 turntable/animation showcase video.
Does NOT overwrite production web/3D assets.
"""
from __future__ import annotations

import math
import os
import shutil
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

STAGING_DIR = Path(r"E:\Zopalish_ULTRA\assets_staging")
RENDERS_DIR = STAGING_DIR / "renders"
GLB_OUT = STAGING_DIR / "zopa_v19_2_candidate.glb"
VIDEO_OUT = STAGING_DIR / "zopa_v19_2_preview.mp4"


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_bsdf_input(bsdf, names: list[str], value) -> None:
    for n in names:
        if n in bsdf.inputs:
            bsdf.inputs[n].default_value = value
            return


def make_pbr_mat(
    name: str,
    color: tuple[float, float, float, float],
    roughness: float = 0.3,
    metallic: float = 0.0,
    coat: float = 0.0,
    subsurface: float = 0.0,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    set_bsdf_input(bsdf, ["Base Color"], color)
    set_bsdf_input(bsdf, ["Roughness"], roughness)
    set_bsdf_input(bsdf, ["Metallic"], metallic)
    set_bsdf_input(bsdf, ["Coat Weight", "Clearcoat"], coat)
    set_bsdf_input(bsdf, ["Coat Roughness", "Clearcoat Roughness"], 0.14)
    set_bsdf_input(bsdf, ["Subsurface Weight", "Subsurface"], subsurface)
    if emission is not None:
        set_bsdf_input(bsdf, ["Emission Color", "Emission"], emission)
        set_bsdf_input(bsdf, ["Emission Strength"], emission_strength)
    return mat


def make_body_vertex_pbr_mat():
    """Smooth sky-blue to warm-cream belly + rosy cheek shader driven by Color Attribute."""
    mat = bpy.data.materials.new("Zopa_Skin_PBR")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "ZopaSkinColor"
    nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    set_bsdf_input(bsdf, ["Roughness"], 0.25)
    set_bsdf_input(bsdf, ["Coat Weight", "Clearcoat"], 0.42)
    set_bsdf_input(bsdf, ["Coat Roughness", "Clearcoat Roughness"], 0.14)
    set_bsdf_input(bsdf, ["Subsurface Weight", "Subsurface"], 0.14)
    set_bsdf_input(bsdf, ["Specular IOR Level"], 0.58)
    return mat


def make_iris_pbr_mat():
    """Deep royal-blue to bright cyan Pixar eye iris radial gradient."""
    mat = bpy.data.materials.new("Zopa_Iris_PBR")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.04, 0.24, 0.72, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.015, 0.05, 0.22, 1.0)
    nt.links.new(tex_coord.outputs["Object"], grad.inputs["Vector"])
    nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    set_bsdf_input(bsdf, ["Roughness"], 0.06)
    set_bsdf_input(bsdf, ["Coat Weight", "Clearcoat"], 1.0)
    return mat


def _loft_rings(bm, rings, close_start=True, close_end=True):
    """Create connected quad rings without seams."""
    created_rings = []
    for ring in rings:
        created_rings.append([bm.verts.new(v) for v in ring])
    n_seg = len(created_rings[0])
    for r_idx in range(len(created_rings) - 1):
        r0 = created_rings[r_idx]
        r1 = created_rings[r_idx + 1]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
    if close_start:
        c0 = bm.verts.new(sum((Vector(v.co) for v in created_rings[0]), Vector()) / n_seg)
        r0 = created_rings[0]
        for i in range(n_seg):
            bm.faces.new((c0, r0[(i + 1) % n_seg], r0[i]))
    if close_end:
        c1 = bm.verts.new(sum((Vector(v.co) for v in created_rings[-1]), Vector()) / n_seg)
        rl = created_rings[-1]
        for i in range(n_seg):
            bm.faces.new((c1, rl[i], rl[(i + 1) % n_seg]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return created_rings


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0))) if edge1 != edge0 else 0.0
    return t * t * (3.0 - 2.0 * t)


def build_seamless_dolphin_body() -> bpy.types.Object:
    """
    Build a chubby, adorable, single-mesh stylized Pixar dolphin sculpted around
    Y-forward = -Y (facing camera at Y < 0), Z-up, matching zopa-official-concept.jpg proportions:
    big expressive round head, short cute rounded snout, plump tummy, swept flippers,
    curved dorsal fin, and swept crescent tail flukes.
    """
    bm = bmesh.new()
    n_seg = 36

    # Spine stations from top-forehead down to tail peduncle:
    # (center_y, center_z, pitch_deg, rx_width, ry_front, ry_back, cheek_puff)
    stations = [
        (-0.02, 1.76, -15.0, 0.16, 0.15, 0.15, 0.0),   # crown top
        (-0.04, 1.68, -8.0,  0.35, 0.31, 0.32, 0.0),   # upper dome
        (-0.06, 1.54, 0.0,   0.46, 0.42, 0.40, 0.02),  # brow level
        (-0.07, 1.40, 3.0,   0.51, 0.47, 0.42, 0.05),  # eyes / upper cheek
        (-0.07, 1.33, 5.0,   0.50, 0.46, 0.41, 0.06),  # snout peak level
        (-0.06, 1.25, 6.0,   0.46, 0.43, 0.38, 0.05),  # smile recess / jaw
        (-0.02, 1.13, 8.0,   0.37, 0.34, 0.33, 0.0),   # neck / scarf collar
        (0.02,  0.96, 10.0,  0.39, 0.37, 0.35, 0.0),   # chubby chest
        (0.05,  0.76, 14.0,  0.36, 0.34, 0.33, 0.0),   # mid torso
        (0.11,  0.56, 22.0,  0.28, 0.26, 0.27, 0.0),   # lower belly curve
        (0.19,  0.38, 32.0,  0.19, 0.17, 0.18, 0.0),   # tail taper
        (0.28,  0.24, 42.0,  0.12, 0.11, 0.12, 0.0),   # tail peduncle
        (0.36,  0.14, 48.0,  0.09, 0.06, 0.07, 0.0),   # fluke base
    ]

    rings = []
    for cy, cz, pitch, rx, ry_f, ry_b, puff in stations:
        rot = Matrix.Rotation(math.radians(pitch), 4, "X")
        ring = []
        for i in range(n_seg):
            ang = (2.0 * math.pi * i) / n_seg
            ca = math.cos(ang)  # +1 right, -1 left
            sa = math.sin(ang)  # -1 is front (-Y), +1 is back (+Y)
            ry = ry_f if sa < 0 else ry_b
            lx = ca * rx
            ly = sa * ry
            # Cute cheek puff on lower front sides
            if puff > 0 and sa < 0.15:
                lx *= 1.0 + puff * (abs(ca) ** 1.4) * max(0.0, -sa + 0.3)
            # Rounded short cute Pixar rostrum/upper-lip bump (Z~1.32..1.40) + generous happy D-smile recess (Z~1.21..1.30)
            if 1.19 <= cz <= 1.41 and sa < -0.32 and abs(ca) < 0.64:
                lip_x = math.exp(-((ca / 0.34) ** 2))
                front_w = max(0.0, (-sa - 0.32) / 0.68) ** 1.1
                if 1.32 <= cz <= 1.40:
                    peak_z = math.exp(-(((cz - 1.355) / 0.042) ** 2))
                    ly -= 0.088 * lip_x * front_w * peak_z
                elif 1.20 <= cz < 1.31:
                    # Deep happy D-shaped open mouth pocket with uplifted smile corners
                    mouth_x = math.exp(-((ca / 0.30) ** 2))
                    pocket_z = math.exp(-(((cz - 1.255) / 0.045) ** 2))
                    ly += 0.072 * mouth_x * front_w * pocket_z
            p_local = rot @ Vector((lx, ly, 0.0))
            ring.append((p_local.x, cy + p_local.y, cz + p_local.z))
        rings.append(ring)

    _loft_rings(bm, rings, close_start=True, close_end=True)

    # Helper to blend sculpted organic appendages seamlessly with voxel/boolean-free Subsurf
    mesh = bpy.data.meshes.new("ZopaBodyMesh")
    bm.to_mesh(mesh)
    bm.free()

    body = bpy.data.objects.new("ZopaBody", mesh)
    bpy.context.collection.objects.link(body)
    # Apply initial Catmull-Clark Subsurf to body BEFORE boolean/remesh so zero coarse ring bands remain!
    bpy.context.view_layer.objects.active = body
    sub_init = body.modifiers.new("PreSub", "SUBSURF")
    sub_init.levels = 2
    sub_init.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="PreSub")

    # Sculpt Flippers, Dorsal Fin & Crescent Tail Flukes via clean organic lofted sub-meshes
    # joined cleanly or sculpted out? Let's extrude/union via Exact Boolean + Voxel Remesh -> Smooth!
    # Wait: Voxel Remesh merges head/body + flippers + dorsal + flukes into ONE SINGLE WATERPROOF
    # SEAMLESS PIXAR MESH with zero intersections or primitive seams!!
    def make_loft_part(name: str, part_rings: list[list[tuple[float, float, float]]]):
        pbm = bmesh.new()
        _loft_rings(pbm, part_rings, close_start=True, close_end=True)
        pm = bpy.data.meshes.new(name + "_m")
        pbm.to_mesh(pm)
        pbm.free()
        po = bpy.data.objects.new(name, pm)
        bpy.context.collection.objects.link(po)
        return po

    def ellipse_ring(cx, cy, cz, rx, ry, rz_tilt, yaw_deg=0.0, n=20):
        m = Matrix.Rotation(math.radians(yaw_deg), 4, "Z") @ Matrix.Rotation(math.radians(rz_tilt), 4, "Y")
        out = []
        for i in range(n):
            a = 2.0 * math.pi * i / n
            v = m @ Vector((math.cos(a) * rx, math.sin(a) * ry, 0.0))
            out.append((cx + v.x, cy + v.y, cz + v.z))
        return out

    # Left & Right organic flippers (sweeping cheerfully outwards & slightly up)
    fin_parts = []
    for side in (-1.0, 1.0):
        f_rings = [
            ellipse_ring(side * 0.28, -0.02, 0.96, 0.09, 0.14, side * 12, side * 10, n=20),
            ellipse_ring(side * 0.44, -0.05, 0.99, 0.11, 0.13, side * 20, side * 14, n=20),
            ellipse_ring(side * 0.60, -0.05, 1.04, 0.10, 0.10, side * 26, side * 18, n=20),
            ellipse_ring(side * 0.72, -0.02, 1.09, 0.06, 0.06, side * 30, side * 22, n=20),
            ellipse_ring(side * 0.78, 0.02,  1.12, 0.025, 0.025, side * 32, side * 25, n=20),
        ]
        # Note: rotate X so ellipse spans horizontal-ish flipper blade smoothly
        bm_f = bmesh.new()
        n_f = 20
        f_pts = []
        for k, (fx, fy, fz, rad_w, rad_t, up_tilt) in enumerate([
            (side * 0.25, -0.01, 0.95, 0.13, 0.075, 15.0),
            (side * 0.42, -0.04, 0.99, 0.14, 0.065, 20.0),
            (side * 0.58, -0.05, 1.04, 0.115, 0.048, 22.0),
            (side * 0.70, -0.02, 1.09, 0.070, 0.030, 18.0),
            (side * 0.76, 0.02,  1.12, 0.025, 0.015, 12.0),
        ]):
            rot_f = Matrix.Rotation(math.radians(-side * up_tilt), 4, "Y") @ Matrix.Rotation(math.radians(side * 12), 4, "Z")
            r_pts = []
            for i in range(n_f):
                a = 2.0 * math.pi * i / n_f
                # cross-section in Y (chord width) and Z (thickness) extending along X
                v = rot_f @ Vector((0.0, math.cos(a) * rad_w, math.sin(a) * rad_t))
                r_pts.append((fx + v.x, fy + v.y, fz + v.z))
            f_pts.append(r_pts)
        _loft_rings(bm_f, f_pts, True, True)
        fm = bpy.data.meshes.new(f"Fin_{side}_m")
        bm_f.to_mesh(fm); bm_f.free()
        fo = bpy.data.objects.new(f"Fin_{side}", fm)
        bpy.context.collection.objects.link(fo)
        fin_parts.append(fo)

    # Dorsal fin extending smoothly backward/upward (+Y/+Z) deeply rooted with thick organic profile (zero neck pinch)
    bm_d = bmesh.new()
    d_pts = []
    for dy, dz, half_h, half_x in [
        (0.16, 0.86, 0.18, 0.095),
        (0.32, 0.92, 0.16, 0.082),
        (0.45, 0.99, 0.125, 0.062),
        (0.55, 1.06, 0.080, 0.038),
        (0.61, 1.11, 0.038, 0.018),
    ]:
        r = []
        for i in range(18):
            a = 2.0 * math.pi * i / 18
            # vertical chord height along Z, thickness along X, swept smoothly out along +Y
            r.append((math.cos(a) * half_x, dy, dz + math.sin(a) * half_h))
        d_pts.append(r)
    _loft_rings(bm_d, d_pts, True, True)
    dm = bpy.data.meshes.new("Dorsal_m"); bm_d.to_mesh(dm); bm_d.free()
    dorsal = bpy.data.objects.new("Dorsal", dm)
    bpy.context.collection.objects.link(dorsal)

    # Crescent Tail Flukes (symmetric plump organic paddles)
    fluke_parts = []
    for side in (-1.0, 1.0):
        bm_t = bmesh.new()
        t_pts = []
        for k, (tx, ty, tz, rw_y, rt_z, roll) in enumerate([
            (side * 0.03, 0.34, 0.14, 0.082, 0.052, side * -12),
            (side * 0.16, 0.40, 0.11, 0.125, 0.048, side * -18),
            (side * 0.30, 0.47, 0.08, 0.110, 0.038, side * -24),
            (side * 0.39, 0.54, 0.07, 0.052, 0.022, side * -28),
        ]):
            rot_t = Matrix.Rotation(math.radians(roll), 4, "Y") @ Matrix.Rotation(math.radians(side * -18), 4, "Z")
            r = []
            for i in range(18):
                a = 2.0 * math.pi * i / 18
                v = rot_t @ Vector((0.0, math.cos(a) * rw_y, math.sin(a) * rt_z))
                r.append((tx + v.x, ty + v.y, tz + v.z))
            t_pts.append(r)
        _loft_rings(bm_t, t_pts, True, True)
        tm = bpy.data.meshes.new(f"Fluke_{side}_m"); bm_t.to_mesh(tm); bm_t.free()
        to = bpy.data.objects.new(f"Fluke_{side}", tm)
        bpy.context.collection.objects.link(to)
        fluke_parts.append(to)

    # Smooth flippers, dorsal, and flukes before Boolean union
    for app_obj in fin_parts + [dorsal] + fluke_parts:
        bpy.context.view_layer.objects.active = app_obj
        sb = app_obj.modifiers.new("PreSub", "SUBSURF")
        sb.levels = 1
        sb.render_levels = 1
        bpy.ops.object.modifier_apply(modifier="PreSub")

    # Boolean Union everything -> Finer Voxel Remesh (0.012m) -> Smooth -> Decimate -> Catmull-Clark Subsurf!
    # This gives buttery-smooth Pixar silhouette with zero polygon facets or ragged fin edges.
    bpy.context.view_layer.objects.active = body
    for p in fin_parts + [dorsal] + fluke_parts:
        mod = body.modifiers.new(name=f"Union_{p.name}", type="BOOLEAN")
        mod.operation = "UNION"
        mod.solver = "EXACT"
        mod.object = p
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(p, do_unlink=True)

    rem = body.modifiers.new("Remesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.012
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier="Remesh")

    sm = body.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.55
    sm.iterations = 7
    bpy.ops.object.modifier_apply(modifier="Smooth")

    dec = body.modifiers.new("Decimate", "DECIMATE")
    dec.ratio = 0.35
    bpy.ops.object.modifier_apply(modifier="Decimate")

    sub = body.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 1
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    for poly in body.data.polygons:
        poly.use_smooth = True

    # Paint Pixar Vertex Colors directly onto ZopaSkinColor attribute:
    # Sky blue dorsal/crown -> smooth blend to warm cream face/chin/belly + rosy cheeks!
    color_attr = body.data.color_attributes.new(name="ZopaSkinColor", type="BYTE_COLOR", domain="CORNER")
    blue_col = Vector((0.20, 0.72, 0.99))
    belly_col = Vector((1.00, 0.95, 0.92))
    cheek_col = Vector((1.00, 0.54, 0.65))
    mouth_col = Vector((0.55, 0.16, 0.22))

    verts = body.data.vertices
    for poly in body.data.polygons:
        for loop_idx in poly.loop_indices:
            v = verts[body.data.loops[loop_idx].vertex_index].co
            # Belly factor: front-facing (-Y) and lower-face/belly
            # Below snout (z < 1.33) in front -> cream; torso front y < 0.0 -> cream; sides -> smooth blend
            belly_y_thresh = -0.02 if v.z < 1.15 else (0.04 if v.z < 1.34 else -0.25)
            side_fade = _smoothstep(0.38, 0.18, abs(v.x))
            front_fade = _smoothstep(belly_y_thresh + 0.12, belly_y_thresh - 0.12, v.y)
            if v.z < 0.26:
                front_fade *= _smoothstep(0.20, 0.34, v.z)
            # Keep crown above forehead sky-blue
            if v.z > 1.35:
                front_fade *= _smoothstep(1.42, 1.30, v.z)
            w_belly = max(0.0, min(1.0, front_fade * side_fade))
            col = blue_col.lerp(belly_col, w_belly)

            # Soft rosy pink cheeks on front-left & front-right cheek puffs
            for sx in (-0.30, 0.30):
                d_cheek = math.sqrt((v.x - sx) ** 2 + (v.y + 0.36) ** 2 + (v.z - 1.29) ** 2)
                if d_cheek < 0.15:
                    cw = _smoothstep(0.15, 0.03, d_cheek) * 0.72
                    col = col.lerp(cheek_col, cw)

            # Warm coral mouth interior (clear open cheerful Pixar grin)
            smile_arc_z = 1.252 + 0.22 * (v.x * v.x)
            d_mouth = math.sqrt((v.x / 0.19) ** 2 + ((v.y + 0.42) / 0.13) ** 2 + ((v.z - smile_arc_z) / 0.062) ** 2)
            if d_mouth < 1.0:
                col = col.lerp(mouth_col, _smoothstep(1.0, 0.42, d_mouth) * 0.95)

            color_attr.data[loop_idx].color = (col.x, col.y, col.z, 1.0)

    body.data.materials.append(make_body_vertex_pbr_mat())
    return body


def add_sculpted_eyes_and_brows(body: bpy.types.Object, rig: bpy.types.Object | None = None):
    """Add crisp multi-layer Pixar eyes (sclera, sapphire iris, pupil, star speculars) + brows."""
    sclera_mat = make_pbr_mat("Zopa_Sclera", (0.98, 0.99, 1.0, 1.0), roughness=0.08, coat=0.9)
    iris_mat = make_iris_pbr_mat()
    pupil_mat = make_pbr_mat("Zopa_Pupil", (0.015, 0.025, 0.07, 1.0), roughness=0.04, coat=1.0)
    catch_mat = make_pbr_mat(
        "Zopa_Catchlight",
        (1.0, 1.0, 1.0, 1.0),
        roughness=0.05,
        emission=(1.0, 1.0, 1.0, 1.0),
        emission_strength=1.1,
    )
    brow_mat = make_pbr_mat("Zopa_Brow", (0.06, 0.13, 0.32, 1.0), roughness=0.35)
    tongue_mat = make_pbr_mat("Zopa_Tongue", (0.96, 0.45, 0.50, 1.0), roughness=0.35, subsurface=0.25)

    created = []
    for side in (-1.0, 1.0):
        ex, ey, ez = side * 0.225, -0.408, 1.435
        yaw = side * math.radians(18)
        pitch = math.radians(-5)  # Negative X rot raises -Y eye vector upward -> joyful direct gaze!
        eye_rot = Euler((pitch, 0.0, yaw), "XYZ").to_matrix()

        # Sclera dome nested snugly into head contour
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, radius=0.122, location=(ex, ey, ez))
        scl = bpy.context.active_object
        scl.name = f"EyeSclera_{'L' if side > 0 else 'R'}"
        scl.scale = (0.96, 0.54, 1.12)
        scl.rotation_euler = (pitch, 0.0, yaw)
        scl.data.materials.append(sclera_mat)
        for p in scl.data.polygons: p.use_smooth = True
        created.append(scl)

        # Large lively sapphire Iris centered cheerfully
        dir_vec = eye_rot @ Vector((-side * 0.008, -0.015, 0.004))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.102, location=Vector((ex, ey, ez)) + dir_vec)
        ir = bpy.context.active_object
        ir.name = f"EyeIris_{'L' if side > 0 else 'R'}"
        ir.scale = (0.95, 0.54, 1.08)
        ir.rotation_euler = (pitch, 0.0, yaw)
        ir.data.materials.append(iris_mat)
        for p in ir.data.polygons: p.use_smooth = True
        created.append(ir)

        # Pupil sitting flush just 2mm proud of iris
        p_vec = eye_rot @ Vector((-side * 0.010, -0.045, 0.006))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=0.062, location=Vector((ex, ey, ez)) + p_vec)
        pup = bpy.context.active_object
        pup.name = f"EyePupil_{'L' if side > 0 else 'R'}"
        pup.scale = (0.92, 0.40, 1.04)
        pup.rotation_euler = (pitch, 0.0, yaw)
        pup.data.materials.append(pupil_mat)
        for p in pup.data.polygons: p.use_smooth = True
        created.append(pup)

        # Dual Pixar specular catchlights flattened flush onto eye surface
        for c_off, cr in [(Vector((0.020, -0.058, 0.038)), 0.025), (Vector((-0.026, -0.060, -0.014)), 0.012)]:
            c_world = Vector((ex, ey, ez)) + (eye_rot @ c_off)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=cr, location=c_world)
            cl = bpy.context.active_object
            cl.name = f"EyeCatch_{'L' if side > 0 else 'R'}"
            cl.scale = (1.0, 0.45, 1.0)
            cl.rotation_euler = (pitch, 0.0, yaw)
            cl.data.materials.append(catch_mat)
            for p in cl.data.polygons: p.use_smooth = True
            created.append(cl)

        # Happy gently-arched eyebrow (higher inner arch -> friendly expressive warmth, zero scowl)
        curve_data = bpy.data.curves.new(f"Brow_{side}", type="CURVE")
        curve_data.dimensions = "3D"
        curve_data.bevel_depth = 0.010
        curve_data.bevel_resolution = 4
        sp = curve_data.splines.new("BEZIER")
        sp.bezier_points.add(2)
        pts = [
            Vector((side * 0.145, -0.428, 1.590)),
            Vector((side * 0.225, -0.415, 1.608)),
            Vector((side * 0.305, -0.375, 1.568)),
        ]
        for idx, pt in enumerate(pts):
            bp = sp.bezier_points[idx]
            bp.co = pt
            bp.handle_left_type = "AUTO"
            bp.handle_right_type = "AUTO"
        brow_obj = bpy.data.objects.new(f"Brow_{'L' if side > 0 else 'R'}", curve_data)
        bpy.context.collection.objects.link(brow_obj)
        bpy.context.view_layer.objects.active = brow_obj
        brow_obj.select_set(True)
        bpy.ops.object.convert(target="MESH")
        brow_obj.data.materials.append(brow_mat)
        brow_obj.select_set(False)
        created.append(brow_obj)

    # Soft smiling tongue clearly visible inside happy mouth grin
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=14, radius=0.088, location=(0.0, -0.415, 1.258))
    tng = bpy.context.active_object
    tng.name = "ZopaTongue"
    tng.scale = (1.25, 0.65, 0.48)
    tng.rotation_euler = (math.radians(15), 0.0, 0.0)
    tng.data.materials.append(tongue_mat)
    for p in tng.data.polygons: p.use_smooth = True
    created.append(tng)
    return created


def build_accessories() -> dict[str, list[bpy.types.Object]]:
    """Create 5 detailed subdivided PBR accessories faithful to Zopa concept sheet."""
    navy_mat = make_pbr_mat("Acc_NavyFabric", (0.16, 0.25, 0.52, 1.0), roughness=0.52, coat=0.12)
    gold_mat = make_pbr_mat("Acc_Gold", (0.98, 0.74, 0.16, 1.0), roughness=0.26, metallic=0.35, coat=0.4)
    royal_mat = make_pbr_mat("Acc_ScarfRoyal", (0.08, 0.34, 0.82, 1.0), roughness=0.45, coat=0.15)
    aqua_mat = make_pbr_mat("Acc_ScarfWave", (0.18, 0.82, 0.96, 1.0), roughness=0.38)
    white_mat = make_pbr_mat("Acc_WhiteTrim", (0.98, 0.99, 1.0, 1.0), roughness=0.25)
    pink_mat = make_pbr_mat("Acc_BallPink", (0.96, 0.34, 0.54, 1.0), roughness=0.22, coat=0.6)
    book_blue = make_pbr_mat("Acc_BookBlue", (0.18, 0.42, 0.84, 1.0), roughness=0.38, coat=0.25)
    cream_pages = make_pbr_mat("Acc_PagesCream", (0.98, 0.95, 0.88, 1.0), roughness=0.65)
    cyan_glow = make_pbr_mat("Acc_ZBadge", (0.99, 0.99, 1.0, 1.0), roughness=0.2, emission=(0.95, 0.98, 1.0, 1.0), emission_strength=0.35)

    acc: dict[str, list[bpy.types.Object]] = {}

    # 1. Graduation Cap (Crown dome + beveled square board + gold button & draped tassel inside frame)
    cap_objs = []
    cap_tilt = Euler((math.radians(8), math.radians(-14), math.radians(6)), "XYZ")
    cap_rot_m = cap_tilt.to_matrix()
    cap_pivot = Vector((-0.07, -0.02, 1.72))

    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.24, depth=0.16, location=cap_pivot)
    crown = bpy.context.active_object
    crown.name = "acc_grad_cap_crown"
    crown.rotation_euler = cap_tilt
    bev = crown.modifiers.new("Bevel", "BEVEL"); bev.width = 0.03; bev.segments = 3
    bpy.ops.object.modifier_apply(modifier="Bevel")
    crown.data.materials.append(navy_mat)
    for p in crown.data.polygons: p.use_smooth = True
    cap_objs.append(crown)

    board_loc = cap_pivot + (cap_rot_m @ Vector((0.0, 0.0, 0.095)))
    bpy.ops.mesh.primitive_cube_add(size=0.46, location=board_loc)
    board = bpy.context.active_object
    board.name = "acc_grad_cap_board"
    board.scale = (1.0, 1.0, 0.085)
    board.rotation_euler = Euler((math.radians(8), math.radians(-14), math.radians(42)), "XYZ")
    bpy.ops.object.transform_apply(scale=True)
    bev2 = board.modifiers.new("Bevel", "BEVEL"); bev2.width = 0.018; bev2.segments = 4
    bpy.ops.object.modifier_apply(modifier="Bevel")
    board.data.materials.append(navy_mat)
    for p in board.data.polygons: p.use_smooth = True
    cap_objs.append(board)

    btn_loc = board_loc + (cap_rot_m @ Vector((0.0, 0.0, 0.026)))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.026, location=btn_loc)
    btn = bpy.context.active_object
    btn.name = "acc_grad_cap_button"
    btn.data.materials.append(gold_mat)
    for p in btn.data.polygons: p.use_smooth = True
    cap_objs.append(btn)

    # Draped golden tassel cord strictly clear of cheek contour (hanging completely free at -X=-0.56, -Y=-0.16)
    edge_pt = board_loc + (cap_rot_m @ Vector((-0.34, -0.05, 0.008)))
    drape_mid = board_loc + (cap_rot_m @ Vector((-0.47, -0.10, -0.08)))
    tassel_top = board_loc + (cap_rot_m @ Vector((-0.51, -0.12, -0.18)))
    t_curve = bpy.data.curves.new("TasselCord", type="CURVE")
    t_curve.dimensions = "3D"; t_curve.bevel_depth = 0.011; t_curve.bevel_resolution = 4
    sp = t_curve.splines.new("BEZIER"); sp.bezier_points.add(3)
    for idx, pt in enumerate([btn_loc, edge_pt, drape_mid, tassel_top]):
        sp.bezier_points[idx].co = pt
        sp.bezier_points[idx].handle_left_type = "AUTO"
        sp.bezier_points[idx].handle_right_type = "AUTO"
    cord = bpy.data.objects.new("acc_grad_cap_cord", t_curve)
    bpy.context.collection.objects.link(cord)
    bpy.context.view_layer.objects.active = cord
    cord.select_set(True); bpy.ops.object.convert(target="MESH"); cord.select_set(False)
    cord.data.materials.append(gold_mat)
    cap_objs.append(cord)

    # Flared tassel fringe bell hanging cleanly OUTSIDE temple silhouette
    bell_loc = tassel_top + Vector((0.0, 0.0, -0.068))
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.056, radius2=0.020, depth=0.125, location=bell_loc)
    bell = bpy.context.active_object
    bell.name = "acc_grad_cap_tassel"
    bell.rotation_euler = (0.0, math.radians(-8), 0.0)
    sub_t = bell.modifiers.new("Sub", "SUBSURF"); sub_t.levels = 2
    bpy.ops.object.modifier_apply(modifier="Sub")
    bell.data.materials.append(gold_mat)
    for p in bell.data.polygons: p.use_smooth = True
    cap_objs.append(bell)
    acc["acc_grad_cap"] = cap_objs

    # 2. Blue Ocean-Wave Scarf + Puffy Star "Z" Medallion (conformal painted wave stripe on bib, zero floating hoop)
    scarf_objs = []
    c_wrap = bpy.data.curves.new("ScarfCollar", type="CURVE")
    c_wrap.dimensions = "3D"; c_wrap.bevel_depth = 0.048; c_wrap.bevel_resolution = 5
    sp_w = c_wrap.splines.new("NURBS"); sp_w.points.add(7); sp_w.use_cyclic_u = True
    for i in range(8):
        a = 2.0 * math.pi * i / 8
        rx = 0.37 if abs(math.cos(a)) > 0.4 else 0.35
        ry = 0.33
        z_dip = -0.050 if math.sin(a) < -0.3 else 0.015
        sp_w.points[i].co = (math.cos(a) * rx, math.sin(a) * ry, 1.135 + z_dip, 1.0)
    collar = bpy.data.objects.new("acc_star_scarf_collar", c_wrap)
    bpy.context.collection.objects.link(collar)
    bpy.context.view_layer.objects.active = collar
    collar.select_set(True); bpy.ops.object.convert(target="MESH"); collar.select_set(False)
    collar.data.materials.append(royal_mat)
    for p in collar.data.polygons: p.use_smooth = True
    scarf_objs.append(collar)

    # Draped chest bib curving smoothly onto plump chest with multi-material ocean-wave stripes
    bm_bib = bmesh.new()
    v_top_l = bm_bib.verts.new((-0.24, -0.31, 1.11))
    v_top_m = bm_bib.verts.new((0.0, -0.38, 1.08))
    v_top_r = bm_bib.verts.new((0.24, -0.31, 1.11))
    v_mid_l = bm_bib.verts.new((-0.14, -0.375, 0.96))
    v_mid_c = bm_bib.verts.new((0.0, -0.395, 0.96))
    v_mid_r = bm_bib.verts.new((0.14, -0.375, 0.96))
    v_low_l = bm_bib.verts.new((-0.075, -0.385, 0.89))
    v_low_c = bm_bib.verts.new((0.0, -0.395, 0.885))
    v_low_r = bm_bib.verts.new((0.075, -0.385, 0.89))
    v_tip = bm_bib.verts.new((0.0, -0.385, 0.81))
    bm_bib.faces.new((v_top_l, v_top_m, v_mid_c, v_mid_l))
    bm_bib.faces.new((v_top_m, v_top_r, v_mid_r, v_mid_c))
    f_w1 = bm_bib.faces.new((v_mid_l, v_mid_c, v_low_c, v_low_l))
    f_w2 = bm_bib.faces.new((v_mid_c, v_mid_r, v_low_r, v_low_c))
    bm_bib.faces.new((v_low_l, v_low_c, v_tip))
    bm_bib.faces.new((v_low_c, v_low_r, v_tip))
    bm_bib.normal_update()
    bib_m = bpy.data.meshes.new("Bib_m"); bm_bib.to_mesh(bib_m); bm_bib.free()
    bib = bpy.data.objects.new("acc_star_scarf_bib", bib_m)
    bpy.context.collection.objects.link(bib)
    bib.data.materials.append(royal_mat)
    bib.data.materials.append(aqua_mat)
    # Mark middle wave band faces (indices 2, 3) with aqua_mat BEFORE Subsurf + Solidify so waves curve organically!
    for f_idx in (2, 3):
        bib.data.polygons[f_idx].material_index = 1
    sol = bib.modifiers.new("Solid", "SOLIDIFY"); sol.thickness = 0.022
    sub_b = bib.modifiers.new("Sub", "SUBSURF"); sub_b.levels = 2
    bpy.context.view_layer.objects.active = bib
    bpy.ops.object.modifier_apply(modifier="Solid")
    bpy.ops.object.modifier_apply(modifier="Sub")
    for p in bib.data.polygons: p.use_smooth = True
    scarf_objs.append(bib)

    # Puffy 5-point Star Medallion + "Z" badge lowered clearly onto scarf bib below chin
    bm_star = bmesh.new()
    c_f = bm_star.verts.new((0.0, -0.028, 0.0))
    c_b = bm_star.verts.new((0.0, 0.022, 0.0))
    ring_s = []
    for i in range(10):
        ang = math.radians(90 + i * 36)
        rad = 0.088 if i % 2 == 0 else 0.046
        ring_s.append(bm_star.verts.new((math.cos(ang) * rad, 0.0, math.sin(ang) * rad)))
    for i in range(10):
        ni = (i + 1) % 10
        bm_star.faces.new((c_f, ring_s[ni], ring_s[i]))
        bm_star.faces.new((c_b, ring_s[i], ring_s[ni]))
    sm_m = bpy.data.meshes.new("Star_m"); bm_star.to_mesh(sm_m); bm_star.free()
    star = bpy.data.objects.new("acc_star_scarf_badge", sm_m)
    star.location = (0.0, -0.405, 1.035)
    bpy.context.collection.objects.link(star)
    bpy.context.view_layer.objects.active = star
    sub_st = star.modifiers.new("Sub", "SUBSURF"); sub_st.levels = 2
    bpy.ops.object.modifier_apply(modifier="Sub")
    star.data.materials.append(gold_mat)
    for p in star.data.polygons: p.use_smooth = True
    scarf_objs.append(star)

    bpy.ops.object.text_add(location=(-0.024, -0.433, 1.008))
    z_txt = bpy.context.active_object
    z_txt.data.body = "Z"
    z_txt.data.size = 0.075
    z_txt.data.extrude = 0.008
    z_txt.rotation_euler = (math.radians(90), 0.0, 0.0)
    z_txt.name = "acc_star_scarf_Z"
    bpy.ops.object.convert(target="MESH")
    z_txt.data.materials.append(white_mat)
    scarf_objs.append(z_txt)
    acc["acc_star_scarf"] = scarf_objs

    # 3. Beach Ball accessory (clear of tail fluke, clean striped panels & white poles)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=24, radius=0.22, location=(-0.78, -0.34, 0.56))
    ball = bpy.context.active_object
    ball.name = "acc_beach_ball"
    for bm_mat in (white_mat, gold_mat, pink_mat, royal_mat):
        ball.data.materials.append(bm_mat)
    # Assign 6-panel striped colors neatly by longitude & crisp polar cap threshold
    for poly in ball.data.polygons:
        c = poly.center
        if abs(c.z) > 0.168:
            poly.material_index = 0
        else:
            ang = math.degrees(math.atan2(c.y, c.x)) % 360.0
            sector = int(ang // 60)
            poly.material_index = [1, 0, 2, 0, 3, 0][sector]
        poly.use_smooth = True
    acc["acc_beach_ball"] = [ball]

    # 4. Open Book accessory (Study buddy pose accessory positioned neatly below flippers)
    bk_objs = []
    bk_center = Vector((0.0, -0.58, 0.86))
    for side in (-1.0, 1.0):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=bk_center + Vector((side * 0.14, 0.0, 0.0)))
        cov = bpy.context.active_object
        cov.name = f"acc_open_book_cov_{side}"
        cov.scale = (0.26, 0.34, 0.018)
        cov.rotation_euler = (math.radians(-30), math.radians(side * 18), 0.0)
        bpy.ops.object.transform_apply(scale=True)
        cov.data.materials.append(book_blue)
        bk_objs.append(cov)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=bk_center + Vector((side * 0.135, 0.012, 0.018)))
        pg = bpy.context.active_object
        pg.name = f"acc_open_book_pg_{side}"
        pg.scale = (0.23, 0.31, 0.032)
        pg.rotation_euler = (math.radians(-30), math.radians(side * 18), 0.0)
        bpy.ops.object.transform_apply(scale=True)
        pg.data.materials.append(cream_pages)
        bk_objs.append(pg)
    acc["acc_open_book"] = bk_objs

    # 5. Star Headphones accessory (wide arch completely clear of crown dome)
    hp_objs = []
    hp_curve = bpy.data.curves.new("HPBand", type="CURVE")
    hp_curve.dimensions = "3D"; hp_curve.bevel_depth = 0.026; hp_curve.bevel_resolution = 5
    sp_h = hp_curve.splines.new("BEZIER"); sp_h.bezier_points.add(4)
    hp_pts = [
        Vector((-0.52, -0.04, 1.41)),
        Vector((-0.44, -0.04, 1.72)),
        Vector((0.0, -0.04, 1.88)),
        Vector((0.44, -0.04, 1.72)),
        Vector((0.52, -0.04, 1.41)),
    ]
    for idx, pt in enumerate(hp_pts):
        sp_h.bezier_points[idx].co = pt
        sp_h.bezier_points[idx].handle_left_type = "AUTO"
        sp_h.bezier_points[idx].handle_right_type = "AUTO"
    hp_band = bpy.data.objects.new("acc_star_headphones_band", hp_curve)
    bpy.context.collection.objects.link(hp_band)
    bpy.context.view_layer.objects.active = hp_band
    hp_band.select_set(True); bpy.ops.object.convert(target="MESH"); hp_band.select_set(False)
    hp_band.data.materials.append(navy_mat)
    hp_objs.append(hp_band)

    for side in (-1.0, 1.0):
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.115, depth=0.070, location=(side * 0.53, -0.04, 1.41))
        cup = bpy.context.active_object
        cup.name = f"acc_star_headphones_cup_{side}"
        cup.rotation_euler = (0.0, math.radians(90), 0.0)
        bev_c = cup.modifiers.new("Bevel", "BEVEL"); bev_c.width = 0.015; bev_c.segments = 3
        bpy.ops.object.modifier_apply(modifier="Bevel")
        cup.data.materials.append(aqua_mat)
        for p in cup.data.polygons: p.use_smooth = True
        hp_objs.append(cup)
    acc["acc_star_headphones"] = hp_objs

    return acc


def build_armature_and_rig(body: bpy.types.Object, eyes: list[bpy.types.Object], acc: dict[str, list[bpy.types.Object]]) -> bpy.types.Object:
    """Create 10-bone Armature Rig and skin body + parent eyes & 5 accessories."""
    bpy.ops.object.armature_add(enter_editmode=True, location=(0.0, 0.0, 0.0))
    rig = bpy.context.active_object
    rig.name = "ZopaRig"
    eb = rig.data.edit_bones
    eb.remove(eb[0])

    def add_bone(name, head, tail, parent_name=None, connect=False):
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent_name:
            b.parent = eb[parent_name]
            b.use_connect = connect
        return b

    add_bone("root",   (0.0, 0.0, 0.0),   (0.0, 0.0, 0.25))
    add_bone("spine",  (0.0, 0.02, 0.72), (0.0, 0.0, 1.08), "root")
    add_bone("chest",  (0.0, 0.0, 1.08),  (0.0, -0.03, 1.24), "spine", True)
    add_bone("head",   (0.0, -0.03, 1.24),(0.0, -0.04, 1.72), "chest", True)
    add_bone("tail_1", (0.0, 0.05, 0.72), (0.0, 0.16, 0.44), "spine")
    add_bone("tail_2", (0.0, 0.16, 0.44), (0.0, 0.28, 0.22), "tail_1", True)
    add_bone("fluke",  (0.0, 0.28, 0.22), (0.0, 0.42, 0.10), "tail_2", True)
    add_bone("fin_L",  (0.28, -0.01, 0.96),(0.72, -0.02, 1.10), "chest")
    add_bone("fin_R",  (-0.28, -0.01, 0.96),(-0.72, -0.02, 1.10), "chest")
    add_bone("tassel", (-0.34, -0.08, 1.80),(-0.46, -0.15, 1.56), "head")

    bpy.ops.object.mode_set(mode="OBJECT")

    # Skin ZopaBody cleanly with Automatic Weights
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    def parent_to_bone(objs, bone_name):
        for o in objs:
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            rig.select_set(True)
            bpy.context.view_layer.objects.active = rig
            rig.data.bones.active = rig.data.bones[bone_name]
            bpy.ops.object.parent_set(type="BONE_RELATIVE")

    parent_to_bone(eyes, "head")
    parent_to_bone(acc["acc_grad_cap"], "head")
    parent_to_bone(acc["acc_star_scarf"], "chest")
    parent_to_bone(acc["acc_beach_ball"], "root")
    parent_to_bone(acc["acc_open_book"], "chest")
    parent_to_bone(acc["acc_star_headphones"], "head")
    return rig


def _set_bone_rot(pb, rx=0.0, ry=0.0, rz=0.0, loc=(0.0, 0.0, 0.0)):
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
    pb.location = Vector(loc)


def author_6_animations(rig: bpy.types.Object) -> None:
    """Create 6 named GLB NLA animation clips on ZopaRig."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="POSE")
    rig.animation_data_create()

    def build_action(name: str, length: int, pose_fn):
        act = bpy.data.actions.new(name=name)
        rig.animation_data.action = act
        for f in range(1, length + 1):
            t = (f - 1) / float(max(1, length - 1))
            for pb in rig.pose.bones:
                _set_bone_rot(pb)
            pose_fn(rig.pose.bones, t)
            for pb in rig.pose.bones:
                pb.keyframe_insert(data_path="rotation_euler", frame=f)
                if pb.name in ("root", "spine"):
                    pb.keyframe_insert(data_path="location", frame=f)
        # Push to NLA track for glTF multi-clip export
        track = rig.animation_data.nla_tracks.new()
        track.name = name
        strip = track.strips.new(name, 1, act)
        strip.action_frame_end = length
        rig.animation_data.action = None

    def p_idle(pb, t):
        s = math.sin(t * 2 * math.pi)
        c = math.cos(t * 2 * math.pi)
        _set_bone_rot(pb["root"], loc=(0, 0, 0.04 * s))
        _set_bone_rot(pb["head"], rx=3.5 * s, rz=4.0 * c)
        _set_bone_rot(pb["fin_L"], rz=6.0 * s, ry=-4.0 * c)
        _set_bone_rot(pb["fin_R"], rz=-6.0 * s, ry=4.0 * c)
        _set_bone_rot(pb["tail_1"], rx=5.0 * s)
        _set_bone_rot(pb["fluke"], rx=7.0 * c)
        _set_bone_rot(pb["tassel"], rx=4.0 * c, ry=5.0 * s)

    def p_swim(pb, t):
        s = math.sin(t * 2 * math.pi)
        s2 = math.sin((t - 0.18) * 2 * math.pi)
        _set_bone_rot(pb["root"], rx=-8.0, loc=(0, 0, 0.06 * s))
        _set_bone_rot(pb["spine"], rx=8.0 * s)
        _set_bone_rot(pb["tail_1"], rx=16.0 * s2)
        _set_bone_rot(pb["tail_2"], rx=18.0 * math.sin((t - 0.35) * 2 * math.pi))
        _set_bone_rot(pb["fluke"], rx=22.0 * math.sin((t - 0.5) * 2 * math.pi))
        _set_bone_rot(pb["fin_L"], ry=-18.0 * s, rz=12.0 * math.cos(t * 2 * math.pi))
        _set_bone_rot(pb["fin_R"], ry=18.0 * s, rz=-12.0 * math.cos(t * 2 * math.pi))

    def p_happy_jump(pb, t):
        arc = math.sin(t * math.pi)
        wig = math.sin(t * 4 * math.pi)
        _set_bone_rot(pb["root"], rz=12.0 * math.sin(t * 2 * math.pi), loc=(0, 0, 0.28 * arc))
        _set_bone_rot(pb["head"], rx=-10.0 * arc)
        _set_bone_rot(pb["fin_L"], ry=-26.0 * arc, rz=14.0 * wig)
        _set_bone_rot(pb["fin_R"], ry=26.0 * arc, rz=-14.0 * wig)
        _set_bone_rot(pb["tail_1"], rx=-16.0 * arc)
        _set_bone_rot(pb["tassel"], rx=18.0 * arc, ry=14.0 * wig)

    def p_wave_greet(pb, t):
        s = math.sin(t * 2 * math.pi)
        w = math.sin(t * 4 * math.pi)
        _set_bone_rot(pb["head"], rz=-10.0, ry=8.0 * s)
        _set_bone_rot(pb["fin_R"], ry=34.0, rz=22.0 * w)
        _set_bone_rot(pb["fin_L"], rz=-5.0 * s)

    def p_study_nod(pb, t):
        s = math.sin(t * 4 * math.pi)
        _set_bone_rot(pb["head"], rx=9.0 + 7.0 * s)
        _set_bone_rot(pb["chest"], rx=6.0)
        _set_bone_rot(pb["fin_L"], rz=-18.0, ry=14.0)
        _set_bone_rot(pb["fin_R"], rz=18.0, ry=-14.0)
        _set_bone_rot(pb["tassel"], rx=6.0 * s)

    def p_sleep_float(pb, t):
        s = math.sin(t * 2 * math.pi)
        _set_bone_rot(pb["root"], rx=10.0, loc=(0, 0, 0.03 * s))
        _set_bone_rot(pb["head"], rx=14.0 + 2.0 * s, rz=6.0)
        _set_bone_rot(pb["fin_L"], ry=16.0)
        _set_bone_rot(pb["fin_R"], ry=-16.0)
        _set_bone_rot(pb["tail_1"], rx=6.0 * s)

    build_action("idle", 48, p_idle)
    build_action("swim", 40, p_swim)
    build_action("happy_jump", 48, p_happy_jump)
    build_action("wave_greet", 40, p_wave_greet)
    build_action("study_nod", 44, p_study_nod)
    build_action("sleep_float", 60, p_sleep_float)
    bpy.ops.object.mode_set(mode="OBJECT")


def setup_studio_lighting_and_render(rig: bpy.types.Object, acc: dict[str, list[bpy.types.Object]]) -> None:
    """Configure Pixar studio lighting, export staging GLB, render 4 angles + 5-accessory showcase + MP4 video."""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x = 1024
    sc.render.resolution_y = 1024
    sc.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("ZopaStudioWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.06, 0.14, 0.30, 1.0)
    bg.inputs[1].default_value = 1.1

    # Soft key + cool sky fill + warm rim studio lights
    bpy.ops.object.light_add(type="AREA", location=(2.6, -3.0, 3.2))
    k = bpy.context.active_object; k.data.energy = 260; k.data.size = 2.4; k.data.color = (1.0, 0.97, 0.94)
    bpy.ops.object.light_add(type="AREA", location=(-2.8, -1.8, 1.9))
    f = bpy.context.active_object; f.data.energy = 140; f.data.size = 3.0; f.data.color = (0.68, 0.86, 1.0)
    bpy.ops.object.light_add(type="AREA", location=(0.2, 2.8, 2.5))
    r = bpy.context.active_object; r.data.energy = 210; r.data.size = 2.2; r.data.color = (0.80, 0.93, 1.0)

    # Export staging GLB with ALL 5 accessories + ALL 6 NLA clips before toggling default render visibility
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(GLB_OUT),
        export_format="GLB",
        export_animations=True,
        export_nla_strips=True,
        export_apply=False,
    )
    print(f"GLB_EXPORTED={GLB_OUT} bytes={GLB_OUT.stat().st_size}")

    # Default official concept presentation: grad_cap + star_scarf visible, others hidden for clean 4-angle inspection
    for key in ("acc_beach_ball", "acc_open_book", "acc_star_headphones"):
        for o in acc[key]:
            o.hide_render = True

    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    sc.camera = cam
    cam.data.lens = 50.0
    target = Vector((0.0, 0.0, 1.02))

    angles = [
        ("zopa_front.png", (0.0, -3.1, 1.15)),
        ("zopa_side.png", (3.1, 0.0, 1.10)),
        ("zopa_back.png", (0.0, 3.1, 1.15)),
        ("zopa_3quarter.png", (-2.15, -2.35, 1.32)),
    ]
    sc.render.image_settings.file_format = "PNG"
    for fname, loc in angles:
        cam.location = Vector(loc)
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        out_p = RENDERS_DIR / fname
        sc.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)

    # 5th showcase still showing ALL 5 accessories together (cap/scarf + ball + book + headphones)
    for key in ("acc_beach_ball", "acc_open_book", "acc_star_headphones"):
        for o in acc[key]:
            o.hide_render = False
    for o in acc["acc_grad_cap"]:
        o.hide_render = True  # avoid overlapping headband & cap in 5-accessory showcase, or keep tilted ball+book+headphones clear
    cam.location = Vector((-2.25, -2.55, 1.32))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(RENDERS_DIR / "zopa_accessories_showcase.png")
    bpy.ops.render.render(write_still=True)

    # Restore official concept outfit (grad_cap + star_scarf) for smooth turntable + swim/jump preview MP4
    for o in acc["acc_grad_cap"]:
        o.hide_render = False
    for key in ("acc_open_book", "acc_star_headphones"):
        for o in acc[key]:
            o.hide_render = True

    # Animate camera turntable & happy bounce across 144 frames @ 24fps (6.0s crisp 720p MP4)
    sc.render.resolution_x = 720
    sc.render.resolution_y = 720
    sc.frame_start = 1
    sc.frame_end = 144
    sc.render.fps = 24
    sc.render.image_settings.file_format = "FFMPEG"
    sc.render.ffmpeg.format = "MPEG4"
    sc.render.ffmpeg.codec = "H264"
    sc.render.ffmpeg.constant_rate_factor = "MEDIUM"
    sc.render.filepath = str(VIDEO_OUT)

    # Enable "happy_jump" / "swim" subtle motion + smooth 360 camera orbit
    act = bpy.data.actions.get("happy_jump")
    if act:
        rig.animation_data.action = act
    for fr in range(1, 145):
        ang = ((fr - 1) / 144.0) * 2.0 * math.pi - math.pi / 2.0
        dist = 3.05
        cam.location = Vector((math.cos(ang) * dist, math.sin(ang) * dist, 1.18 + 0.14 * math.sin(ang * 2)))
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert(data_path="location", frame=fr)
        cam.keyframe_insert(data_path="rotation_euler", frame=fr)

    bpy.ops.render.render(animation=True)
    print(f"VIDEO_EXPORTED={VIDEO_OUT} bytes={VIDEO_OUT.stat().st_size}")


def main() -> None:
    clear_scene()
    body = build_seamless_dolphin_body()
    eyes = add_sculpted_eyes_and_brows(body)
    acc = build_accessories()
    rig = build_armature_and_rig(body, eyes, acc)
    author_6_animations(rig)
    setup_studio_lighting_and_render(rig, acc)


if __name__ == "__main__":
    main()
