"""
Companion Mini-Tank Asset Builder (5 rigged modular GLB exports in /assets/companions/).
Built to match the user's reference sheet in our exact 70/30 stylized-realistic beveled style:
  1. companion_t1_m5_stuart.glb       (Tier 1: M5 Stuart — olive-drab WWII light tank)
  2. companion_t2_m60_patton.glb       (Tier 2: M60 Patton — forest/camo Cold War medium tank)
  3. companion_t3_m1_abrams_1984.glb   (Tier 3: 1984 M1 Abrams — angular olive-drab MBT)
  4. companion_t4a_abramsx.glb         (Tier 4A: AbramsX — stealth matte grey-blue + cyan stripe + rear missile pod)
  5. companion_t4b_ultimate_bradley.glb (Tier 4B: Ultimate Bradley — olive M3A3 + 25mm + left 2x TOW + right 4x Stinger)

Normalized cleanly so each tank sits at Z = 0, faces +Y forward (Godot -Z),
and measures ~1.22m long so it reads clearly as a companion mini-tank beside 1.45m player tanks!
"""

import math
import os
import bpy
import numpy as np
from mathutils import Vector, Euler
import tank_common as tc
import build_props as bp

COMP_DIR = os.path.join(tc.ROOT_DIR, "assets", "companions")
COMP_BLEND_DIR = os.path.join(tc.ROOT_DIR, "assets", "blend", "companions")
os.makedirs(COMP_DIR, exist_ok=True)
os.makedirs(COMP_BLEND_DIR, exist_ok=True)


def _normalize_root_length(root, target_len=1.24):
    """Scale root uniformly so total world Y length ~ target_len and bottom sits cleanly at Z = 0."""
    bpy.context.view_layer.update()
    meshes = [o for o in bpy.data.collections["Tank"].objects if o.type == 'MESH']
    if not meshes:
        return
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    for m in meshes:
        for corner in m.bound_box:
            wc = m.matrix_world @ Vector(corner)
            min_v.x = min(min_v.x, wc.x); min_v.y = min(min_v.y, wc.y); min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x); max_v.y = max(max_v.y, wc.y); max_v.z = max(max_v.z, wc.z)
    span_y = max(0.1, max_v.y - min_v.y)
    sf = target_len / span_y
    root.scale = (sf, sf, sf)
    root.location.z = -min_v.z * sf
    bpy.context.view_layer.update()


def _export_comp(name, root):
    _normalize_root_length(root, target_len=1.24)
    col = tc.get_or_create_collection("Tank")
    blend_path = os.path.join(COMP_BLEND_DIR, f"{name}.blend")
    glb_path = os.path.join(COMP_DIR, f"{name}.glb")
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    bpy.ops.object.select_all(action='DESELECT')
    for o in col.objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=glb_path, export_format='GLB', use_selection=True,
        export_yup=True, export_apply=False, export_texcoords=True,
        export_normals=True, export_materials='EXPORT', export_image_format='AUTO',
    )
    meshes = [o for o in col.objects if o.type == 'MESH']
    tris = sum(sum(max(0, len(p.vertices) - 2) for p in m.data.polygons) for m in meshes)
    return {"asset": name, "glb": glb_path, "tris": tris,
            "kb": round(os.path.getsize(glb_path) / 1024.0, 1)}


def _star_tex():
    h = w = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    px, py = (xx - 0.5) * 2.0, (0.5 - yy) * 2.0
    # Crisp 5-pointed star polygon via winding test
    verts = []
    for k in range(10):
        a = math.pi * 0.5 + k * math.pi / 5.0
        r = 0.78 if k % 2 == 0 else 0.31
        verts.append((math.cos(a) * r, math.sin(a) * r))
    inside = np.zeros((h, w), dtype=bool)
    n = len(verts)
    for i in range(n):
        x1, y1 = verts[i]
        x2, y2 = verts[(i + 1) % n]
        cond = ((y1 > py) != (y2 > py)) & (px < (x2 - x1) * (py - y1) / ((y2 - y1) + 1e-8) + x1)
        inside ^= cond
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[..., :3] = np.array([0.97, 0.97, 0.95], dtype=np.float32)
    rgba[..., 3] = inside.astype(np.float32)
    return tc._save_rgba_png("tex_comp_star", rgba, colorspace='sRGB')


def _camo_mat(name="C_PattonCamo"):
    h = w = 512
    n1 = tc._value_noise(h, w, 64, 801)
    n2 = tc._value_noise(h, w, 32, 802)
    olive = np.array([0.33, 0.39, 0.23], dtype=np.float32)
    dark = np.array([0.16, 0.18, 0.13], dtype=np.float32)
    tan = np.array([0.48, 0.44, 0.28], dtype=np.float32)
    rgb = np.where(n1[..., None] > 0.58, dark, olive)
    rgb = np.where(n2[..., None] > 0.68, tan, rgb)
    alpha = np.ones((h, w, 1), dtype=np.float32)
    img = tc._save_rgba_png("tex_comp_patton_camo", np.concatenate([rgb, alpha], axis=-1), colorspace='sRGB')
    return tc.make_image_mat(name, img, metallic=0.18, roughness=0.52)


def _mats():
    return {
        "od": tc.make_paint_mat("C_OD", (0.37, 0.41, 0.26), metallic=0.18, roughness=0.48, grime=0.08, seed=701),
        "od_dark": tc.make_paint_mat("C_ODDark", (0.25, 0.28, 0.18), metallic=0.22, roughness=0.52, grime=0.08, seed=702),
        "camo": _camo_mat(),
        "stealth": tc.make_paint_mat("C_Stealth", (0.50, 0.54, 0.58), metallic=0.28, roughness=0.38, grime=0.04, seed=703),
        "stealth_dark": tc.make_paint_mat("C_StealthDark", (0.20, 0.22, 0.25), metallic=0.36, roughness=0.40, grime=0.04, seed=704),
        "track": tc.make_metal_mat("C_Track", (0.14, 0.14, 0.15), metallic=0.52, roughness=0.68, seed=705),
        "steel": tc.make_metal_mat("C_Steel", (0.24, 0.26, 0.29), metallic=0.80, roughness=0.36, seed=706),
        "bag": tc.make_paint_mat("C_Bag", (0.56, 0.49, 0.34), metallic=0.0, roughness=0.85, grime=0.06, seed=707, panel_lines=False),
        "cyan": tc.make_emissive_mat("C_CyanStripe", (0.16, 0.80, 0.96), strength=1.2, base_rgb=(0.14, 0.72, 0.90), roughness=0.28),
        "amber": tc.make_emissive_mat("C_Amber", (1.0, 0.72, 0.18), strength=1.4, base_rgb=(0.95, 0.68, 0.14)),
        "red_lens": tc.make_emissive_mat("C_RedLens", (0.95, 0.16, 0.12), strength=1.2, base_rgb=(0.88, 0.14, 0.10)),
        "star": tc.make_image_mat("C_StarDecal", _star_tex(), metallic=0.0, roughness=0.45, alpha_clip=True),
    }


def _add_tracks(parent, width_x, track_w, track_len, wheel_r, wheel_count, mat_track, mat_wheel):
    for sx in (-1, 1):
        px = sx * width_x
        tc.add_box(f"Track_{sx}", (track_w, track_len, wheel_r * 1.9), loc=(px, 0, wheel_r * 1.05),
                   mat=mat_track, parent=parent, bevel=0.04)
        for i in range(wheel_count):
            u = -0.5 + i / float(max(1, wheel_count - 1))
            wy = u * (track_len * 0.78)
            tc.add_cyl_x(f"Whl_{sx}_{i}", wheel_r * 0.85, track_w + 0.04, loc=(px, wy, wheel_r * 0.9),
                         segs=14, mat=mat_wheel, parent=parent, bevel=0.01)


# ---------------------------------------------------------------------------
# 1. Tier 1 — M5 Stuart
# ---------------------------------------------------------------------------
def build_t1_m5_stuart():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("companion_t1_m5_stuart", (0, 0, 0))
    hull = tc.make_empty("Hull", (0, 0, 0), parent=root)
    _add_tracks(hull, 0.72, 0.28, 2.02, 0.22, 4, M["track"], M["od_dark"])
    tc.add_box("H_Main", (1.26, 1.98, 0.62), loc=(0, 0, 0.56), mat=M["od"], parent=hull, bevel=0.05)
    tc.add_box("H_Nose", (1.18, 0.44, 0.36), loc=(0, 1.02, 0.44), rot=(math.radians(32), 0, 0), mat=M["od"], parent=hull, bevel=0.03)
    tc.add_cyl_x("H_Roll", 0.14, 0.92, loc=(0, 0.98, 0.66), segs=12, mat=M["bag"], parent=hull, bevel=0.02)
    tc.add_cyl("H_Ant", 0.016, 1.05, loc=(-0.48, -0.78, 1.25), segs=8, mat=M["steel"], parent=hull)

    tur = tc.make_empty("Turret", (0, 0.14, 0.88), parent=hull)
    tc.add_cyl("T_Ring", 0.48, 0.44, loc=(0, 0, 0.22), segs=16, mat=M["od"], parent=tur, bevel=0.05)
    tc.add_box("T_Bustle", (0.76, 0.50, 0.36), loc=(0, -0.26, 0.22), mat=M["od"], parent=tur, bevel=0.04)
    tc.add_cyl("T_Hatch", 0.20, 0.10, loc=(0.14, -0.06, 0.47), segs=14, mat=M["od_dark"], parent=tur, bevel=0.02)
    tc.add_cyl_y("T_MG", 0.032, 0.52, loc=(-0.36, -0.04, 0.56), segs=10, mat=M["steel"], parent=tur)
    # White star decals on turret sides
    tc.add_decal_quad("T_StarL", 0.34, 0.34, (-0.50, 0.0, 0.24), (0, math.pi * 0.5, 0), M["star"], parent=tur)
    tc.add_decal_quad("T_StarR", 0.34, 0.34, (0.50, 0.0, 0.24), (0, -math.pi * 0.5, 0), M["star"], parent=tur)

    bar = tc.make_empty("Barrel", (0, 0.42, 0.24), parent=tur)
    tc.add_box("B_Mantlet", (0.42, 0.22, 0.24), loc=(0, 0.04, 0), mat=M["od_dark"], parent=bar, bevel=0.03)
    tc.add_cyl_y("B_Tube", 0.058, 0.96, loc=(0, 0.52, 0), segs=14, mat=M["steel"], parent=bar, bevel=0.01)
    tc.make_empty("Muzzle", (0, 1.02, 0), parent=bar)
    return _export_comp("companion_t1_m5_stuart", root), bp._render_prop_thumb("companion_t1_m5_stuart")


# ---------------------------------------------------------------------------
# 2. Tier 2 — M60 Patton
# ---------------------------------------------------------------------------
def build_t2_m60_patton():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("companion_t2_m60_patton", (0, 0, 0))
    hull = tc.make_empty("Hull", (0, 0, 0), parent=root)
    _add_tracks(hull, 0.86, 0.32, 2.38, 0.23, 6, M["track"], M["od_dark"])
    tc.add_box("H_Main", (1.48, 2.30, 0.54), loc=(0, 0, 0.54), mat=M["camo"], parent=hull, bevel=0.06)
    tc.add_box("H_Beak", (1.38, 0.58, 0.34), loc=(0, 1.18, 0.46), rot=(math.radians(24), 0, 0), mat=M["camo"], parent=hull, bevel=0.04)
    for sx in (-0.86, 0.86):
        tc.add_box(f"H_Fend_{sx:.1f}", (0.34, 2.40, 0.08), loc=(sx, 0, 0.56), mat=M["camo"], parent=hull, bevel=0.02)

    tur = tc.make_empty("Turret", (0, 0.10, 0.82), parent=hull)
    tc.add_sphere("T_Cast", 0.68, loc=(0, -0.04, 0.28), scale=(1.05, 1.24, 0.58), mat=M["camo"], parent=tur, segs=18, rings=10)
    tc.add_box("T_Rack", (0.98, 0.42, 0.32), loc=(0, -0.92, 0.30), mat=M["steel"], parent=tur, bevel=0.02)
    tc.add_cyl("T_Cupola", 0.24, 0.22, loc=(0.24, -0.10, 0.68), segs=14, mat=M["camo"], parent=tur, bevel=0.03)
    tc.add_cyl_y("T_MG50", 0.034, 0.56, loc=(0.24, 0.26, 0.78), segs=10, mat=M["steel"], parent=tur)
    tc.add_cyl("T_Ant", 0.016, 1.18, loc=(-0.44, -0.78, 0.92), segs=8, mat=M["steel"], parent=tur)

    bar = tc.make_empty("Barrel", (0, 0.72, 0.30), parent=tur)
    tc.add_box("B_Mant", (0.52, 0.24, 0.32), loc=(0, 0, 0), mat=M["camo"], parent=bar, bevel=0.03)
    tc.add_cyl_y("B_Tube", 0.075, 1.62, loc=(0, 0.82, 0), segs=16, mat=M["camo"], parent=bar, bevel=0.01)
    tc.add_cyl_y("B_Fume", 0.105, 0.28, loc=(0, 0.78, 0), segs=16, mat=M["steel"], parent=bar, bevel=0.01)
    tc.make_empty("Muzzle", (0, 1.66, 0), parent=bar)
    return _export_comp("companion_t2_m60_patton", root), bp._render_prop_thumb("companion_t2_m60_patton")


# ---------------------------------------------------------------------------
# 3. Tier 3 — 1984 M1 Abrams
# ---------------------------------------------------------------------------
def build_t3_m1_abrams_1984():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("companion_t3_m1_abrams_1984", (0, 0, 0))
    hull = tc.make_empty("Hull", (0, 0, 0), parent=root)
    _add_tracks(hull, 0.94, 0.34, 2.66, 0.22, 7, M["track"], M["od_dark"])
    tc.add_box("H_Main", (1.68, 2.60, 0.50), loc=(0, 0, 0.52), mat=M["od"], parent=hull, bevel=0.04)
    tc.add_box("H_Glacis", (1.66, 0.68, 0.28), loc=(0, 1.24, 0.44), rot=(math.radians(18), 0, 0), mat=M["od"], parent=hull, bevel=0.03)
    for sx in (-1.02, 1.02):
        tc.add_box(f"H_Skirt_{sx:.1f}", (0.14, 2.52, 0.40), loc=(sx, 0.0, 0.48), mat=M["od"], parent=hull, bevel=0.02)

    tur = tc.make_empty("Turret", (0, 0.10, 0.78), parent=hull)
    tc.add_box("T_Core", (1.60, 1.88, 0.44), loc=(0, -0.22, 0.22), mat=M["od"], parent=tur, bevel=0.04)
    for sx in (-1, 1):
        tc.add_box(f"T_Cheek_{sx}", (0.58, 0.72, 0.42), loc=(sx * 0.52, 0.68, 0.22),
                   rot=(0, 0, math.radians(sx * 18)), mat=M["od"], parent=tur, bevel=0.03)
        tc.add_cyl_y(f"T_Smoke_{sx}", 0.10, 0.20, loc=(sx * 0.84, 0.36, 0.28), segs=12, mat=M["steel"], parent=tur)
    tc.add_box("T_BustleRack", (1.36, 0.46, 0.28), loc=(0, -1.28, 0.32), mat=M["steel"], parent=tur, bevel=0.02)
    tc.add_cyl("T_Ant1", 0.016, 1.15, loc=(-0.56, -0.92, 0.92), segs=8, mat=M["steel"], parent=tur)
    tc.add_cyl("T_Ant2", 0.016, 1.02, loc=(0.56, -0.92, 0.86), segs=8, mat=M["steel"], parent=tur)

    bar = tc.make_empty("Barrel", (0, 0.88, 0.24), parent=tur)
    tc.add_box("B_Mant", (0.44, 0.28, 0.34), loc=(0, 0.02, 0), mat=M["od_dark"], parent=bar, bevel=0.03)
    tc.add_cyl_y("B_Tube", 0.08, 1.84, loc=(0, 0.94, 0), segs=16, mat=M["od"], parent=bar, bevel=0.01)
    tc.add_cyl_y("B_Fume", 0.115, 0.30, loc=(0, 0.90, 0), segs=16, mat=M["od_dark"], parent=bar, bevel=0.01)
    tc.make_empty("Muzzle", (0, 1.88, 0), parent=bar)
    return _export_comp("companion_t3_m1_abrams_1984", root), bp._render_prop_thumb("companion_t3_m1_abrams_1984")


# ---------------------------------------------------------------------------
# 4. Tier 4A — AbramsX (Heavy Stealth MBT + Rear 2-Missile Pod + RWS)
# ---------------------------------------------------------------------------
def build_t4a_abramsx():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("companion_t4a_abramsx", (0, 0, 0))
    hull = tc.make_empty("Hull", (0, 0, 0), parent=root)
    _add_tracks(hull, 0.96, 0.34, 2.74, 0.22, 7, M["track"], M["stealth_dark"])
    tc.add_box("H_Main", (1.72, 2.68, 0.48), loc=(0, 0, 0.50), mat=M["stealth"], parent=hull, bevel=0.04)
    tc.add_box("H_Glacis", (1.70, 0.72, 0.26), loc=(0, 1.28, 0.42), rot=(math.radians(16), 0, 0), mat=M["stealth"], parent=hull, bevel=0.03)
    for sx in (-1.04, 1.04):
        tc.add_box(f"H_Skirt_{sx:.1f}", (0.16, 2.60, 0.38), loc=(sx, 0.0, 0.46), mat=M["stealth_dark"], parent=hull, bevel=0.025)
        tc.add_box(f"H_Cyan_{sx:.1f}", (0.04, 1.95, 0.08), loc=(sx * 1.07, 0.16, 0.58), mat=M["cyan"], parent=hull, bevel=0.006)

    tur = tc.make_empty("Turret", (0, 0.12, 0.74), parent=hull)
    tc.add_box("T_Core", (1.64, 2.04, 0.42), loc=(0, -0.18, 0.22), mat=M["stealth"], parent=tur, bevel=0.04)
    for sx in (-1, 1):
        tc.add_box(f"T_Cheek_{sx}", (0.64, 0.76, 0.40), loc=(sx * 0.50, 0.78, 0.22),
                   rot=(0, 0, math.radians(-sx * 28)), mat=M["stealth"], parent=tur, bevel=0.03)
    # Dual armored optic sensor pods + central roof RWS autocannon
    for sx in (-0.42, 0.42):
        tc.add_cyl(f"T_Optic_{sx:.1f}", 0.14, 0.28, loc=(sx, 0.28, 0.56), segs=14, mat=M["stealth"], parent=tur, bevel=0.02)
        tc.add_cyl_y(f"T_Lens_{sx:.1f}", 0.06, 0.10, loc=(sx, 0.42, 0.56), segs=12, mat=M["cyan"], parent=tur)
    rws = tc.make_empty("T_RWS", (0.0, -0.10, 0.58), parent=tur)
    tc.add_box("RWS_Base", (0.30, 0.34, 0.22), loc=(0, 0, 0.10), mat=M["stealth_dark"], parent=rws, bevel=0.02)
    tc.add_cyl_y("RWS_Gun", 0.036, 0.56, loc=(0, 0.36, 0.14), segs=10, mat=M["steel"], parent=rws)
    # Tilted REAR 2-MISSILE LAUNCH POD mounted on turret bustle!
    pod = tc.make_empty("RearMissilePod", (0.48, -0.96, 0.68), rot=(math.radians(28), 0, 0), parent=tur)
    tc.add_box("MP_Box", (0.52, 0.66, 0.34), loc=(0, 0, 0), mat=M["stealth_dark"], parent=pod, bevel=0.03)
    for tx in (-0.13, 0.13):
        tc.add_cyl_y(f"MP_Tube_{tx:.2f}", 0.09, 0.70, loc=(tx, 0.02, 0.0), segs=14, mat=M["red_lens"], parent=pod)

    bar = tc.make_empty("Barrel", (0, 0.96, 0.22), parent=tur)
    tc.add_box("B_Mant", (0.46, 0.30, 0.30), loc=(0, 0.02, 0), mat=M["stealth_dark"], parent=bar, bevel=0.03)
    tc.add_cyl_y("B_Tube", 0.088, 1.98, loc=(0, 1.02, 0), segs=16, mat=M["stealth"], parent=bar, bevel=0.01)
    tc.add_cyl_y("B_Brake", 0.125, 0.34, loc=(0, 1.94, 0), segs=16, mat=M["stealth_dark"], parent=bar, bevel=0.016)
    tc.make_empty("Muzzle", (0, 2.14, 0), parent=bar)
    return _export_comp("companion_t4a_abramsx", root), bp._render_prop_thumb("companion_t4a_abramsx")


# ---------------------------------------------------------------------------
# 5. Tier 4B — Ultimate Bradley (25mm + Left 2x TOW + Right 4x Stinger)
# ---------------------------------------------------------------------------
def build_t4b_ultimate_bradley():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("companion_t4b_ultimate_bradley", (0, 0, 0))
    hull = tc.make_empty("Hull", (0, 0, 0), parent=root)
    _add_tracks(hull, 0.88, 0.30, 2.40, 0.22, 6, M["track"], M["od_dark"])
    tc.add_box("H_Main", (1.60, 2.34, 0.72), loc=(0, 0, 0.66), mat=M["od"], parent=hull, bevel=0.05)
    tc.add_box("H_Front", (1.56, 0.56, 0.42), loc=(0, 1.18, 0.52), rot=(math.radians(32), 0, 0), mat=M["od"], parent=hull, bevel=0.04)
    for sx in (-0.88, 0.88):
        tc.add_box(f"H_Armor_{sx:.1f}", (0.14, 2.16, 0.46), loc=(sx, -0.02, 0.60), mat=M["od_dark"], parent=hull, bevel=0.02)
    tc.add_decal_quad("H_StarL", 0.32, 0.32, (-0.96, 0.0, 0.64), (0, math.pi * 0.5, 0), M["star"], parent=hull)
    tc.add_decal_quad("H_StarR", 0.32, 0.32, (0.96, 0.0, 0.64), (0, -math.pi * 0.5, 0), M["star"], parent=hull)

    tur = tc.make_empty("Turret", (0, 0.06, 1.02), parent=hull)
    tc.add_box("T_Box", (1.16, 1.18, 0.52), loc=(0, 0, 0.26), mat=M["od"], parent=tur, bevel=0.04)
    tc.add_cyl("T_Ant", 0.016, 1.18, loc=(-0.48, -0.46, 0.96), segs=8, mat=M["steel"], parent=tur)

    # LEFT Turret Cheek: 2-Round Boxy TOW Anti-Armor Launcher Pod!
    tow = tc.make_empty("TowPodLeft", (-0.82, 0.04, 0.32), parent=tur)
    tc.add_box("TOW_Box", (0.44, 0.82, 0.38), loc=(0, 0, 0), mat=M["od"], parent=tow, bevel=0.03)
    for ox in (-0.11, 0.11):
        tc.add_cyl_y(f"TOW_Tube_{ox:.2f}", 0.08, 0.86, loc=(ox, 0.02, 0.0), segs=14, mat=M["amber"], parent=tow)

    # RIGHT Turret Cheek: 4-Round Cylindrical FIM-92 Stinger Missile Pod!
    stng = tc.make_empty("StingerPodRight", (0.82, 0.02, 0.34), rot=(math.radians(14), 0, 0), parent=tur)
    tc.add_box("ST_Frame", (0.46, 0.72, 0.44), loc=(0, 0, 0), mat=M["od_dark"], parent=stng, bevel=0.025)
    for ox in (-0.12, 0.12):
        for oz in (-0.11, 0.11):
            tc.add_cyl_y(f"ST_Tube_{ox:.2f}_{oz:.2f}", 0.072, 0.80, loc=(ox, 0.02, oz), segs=12, mat=M["red_lens"], parent=stng)

    bar = tc.make_empty("Barrel", (0, 0.58, 0.24), parent=tur)
    tc.add_box("B_Mant", (0.34, 0.20, 0.24), loc=(0, 0, 0), mat=M["od_dark"], parent=bar, bevel=0.025)
    tc.add_cyl_y("B_Bushmaster", 0.048, 1.38, loc=(0, 0.68, 0), segs=14, mat=M["steel"], parent=bar, bevel=0.008)
    tc.make_empty("Muzzle", (0, 1.38, 0), parent=bar)
    return _export_comp("companion_t4b_ultimate_bradley", root), bp._render_prop_thumb("companion_t4b_ultimate_bradley")


def build_all_companions():
    jobs = [
        build_t1_m5_stuart,
        build_t2_m60_patton,
        build_t3_m1_abrams_1984,
        build_t4a_abramsx,
        build_t4b_ultimate_bradley,
    ]
    stats, thumbs = [], []
    for fn in jobs:
        st, th = fn()
        stats.append(st)
        thumbs.append(th)
    sheet = bp._stitch_grid(thumbs, cols=3, out_name="companion_sheet.png", tile_sz=384)
    return {"companions": stats, "sheet": sheet}
