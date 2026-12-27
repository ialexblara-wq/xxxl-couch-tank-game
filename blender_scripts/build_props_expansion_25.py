"""
25 New Modular Arena Assets (Expansion Pack 2) — Blender 5.3 -> Godot 4.8.
4 themed sets:
  1. Toxic Wasteland Set (8 GLBs)
  2. Fortress / Outpost Set (7 GLBs)
  3. Foundry / Hazards Set (5 GLBs)
  4. Harbor / Lane Set (5 GLBs)

Exports directly into:
  C:\\Users\\ialex\\.gemini\\antigravity\\scratch\\tank_game_3d\\assets\\props\\expansion\\
And renders 4 contact sheets into assets/previews/exp25_sheet_{1..4}.png.

Standards:
  - 1 Blender unit = 1 meter, forward down -Y, bottom-center origin at Z = 0
  - Principled BSDF only (clean solid matte base colors, crisp seams, minimal rivets, emissive accents)
  - Binary .glb with export_yup=True, export_apply=True, export_materials='EXPORT'
  - Lightweight -colonly collision boxes for Godot 4 glTF auto-collision on static import
"""

import math
import os
import bpy
import numpy as np
from mathutils import Vector, Euler
import tank_common as tc
import build_props as bp

EXP_DIR = os.path.join(tc.ROOT_DIR, "assets", "props", "expansion")
EXP_BLEND_DIR = os.path.join(tc.ROOT_DIR, "assets", "blend", "props_expansion")
os.makedirs(EXP_DIR, exist_ok=True)
os.makedirs(EXP_BLEND_DIR, exist_ok=True)


def _bio_sign_tex():
    name = "tex_exp25_biohazard_sign"
    ex = bpy.data.images.get(name)
    if ex is not None:
        return ex
    h = w = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    y = 1.0 - yy
    x = xx - 0.5
    tri_out = (y > 0.10) & (y < 0.90) & (np.abs(x) < (0.90 - y) * 0.58)
    tri_in = (y > 0.17) & (y < 0.80) & (np.abs(x) < (0.80 - y) * 0.53)
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    yel = np.array((0.96, 0.80, 0.12), dtype=np.float32)
    blk = np.array((0.09, 0.10, 0.11), dtype=np.float32)
    rgb[:] = blk
    rgb[tri_in] = yel
    # Stylized 3-ring biohazard trefoil emblem
    cx, cy = 0.0, 0.42
    center_cut = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) < 0.055
    lobe = np.zeros((h, w), dtype=bool)
    for ang_deg in (90, 210, 330):
        a = math.radians(ang_deg)
        lx, ly = cx + math.cos(a) * 0.095, cy + math.sin(a) * 0.095
        d = np.sqrt((x - lx) ** 2 + (y - ly) ** 2)
        lobe |= (d < 0.095) & (d > 0.036)
    rgb[lobe & (~center_cut)] = blk
    rgb[np.sqrt((x - cx) ** 2 + (y - cy) ** 2) < 0.025] = blk
    alpha = tri_out.astype(np.float32)[..., None]
    return tc._save_rgba_png(name, np.concatenate([rgb, alpha], axis=-1), colorspace='sRGB')


def _hazard_stripe_tex(name, col_a, col_b, bands=8):
    ex = bpy.data.images.get(name)
    if ex is not None:
        return ex
    h = w = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    mask = ((np.floor((xx + yy) * bands) % 2) == 0).astype(np.float32)
    a = np.array(col_a, dtype=np.float32)
    b = np.array(col_b, dtype=np.float32)
    rgb = a * mask[..., None] + b * (1.0 - mask[..., None])
    alpha = np.ones((h, w, 1), dtype=np.float32)
    return tc._save_rgba_png(name, np.concatenate([rgb, alpha], axis=-1), colorspace='sRGB')


def _mats():
    return {
        "conc": tc.make_paint_mat("Mat_E25_Conc", (0.56, 0.57, 0.58), metallic=0.05, roughness=0.80, grime=0.10, seed=501),
        "conc_dk": tc.make_paint_mat("Mat_E25_ConcDk", (0.36, 0.37, 0.39), metallic=0.08, roughness=0.84, grime=0.12, seed=502),
        "asphalt": tc.make_paint_mat("Mat_E25_Asphalt", (0.24, 0.25, 0.27), metallic=0.04, roughness=0.88, grime=0.14, seed=503),
        "steel": tc.make_paint_mat("Mat_E25_Steel", (0.44, 0.48, 0.52), metallic=0.72, roughness=0.38, grime=0.08, seed=504),
        "steel_dk": tc.make_paint_mat("Mat_E25_SteelDk", (0.22, 0.24, 0.28), metallic=0.78, roughness=0.36, grime=0.08, seed=505),
        "cast_iron": tc.make_paint_mat("Mat_E25_Iron", (0.14, 0.15, 0.17), metallic=0.82, roughness=0.42, grime=0.10, seed=506, panel_lines=False),
        "rust": tc.make_paint_mat("Mat_E25_Rust", (0.52, 0.26, 0.15), metallic=0.30, roughness=0.58, grime=0.16, seed=507),
        "toxic_body": tc.make_paint_mat("Mat_E25_ToxicBody", (0.22, 0.42, 0.26), metallic=0.35, roughness=0.44, grime=0.10, seed=508),
        "toxic_glow": tc.make_emissive_mat("Mat_E25_ToxicGlow", (0.24, 0.96, 0.28), strength=2.6),
        "toxic_bub": tc.make_emissive_mat("Mat_E25_ToxicBub", (0.52, 1.0, 0.36), strength=3.0),
        "hazard_red": tc.make_paint_mat("Mat_E25_HazRed", (0.82, 0.15, 0.12), metallic=0.28, roughness=0.38, grime=0.06, seed=509),
        "hazard_yel": tc.make_paint_mat("Mat_E25_HazYel", (0.95, 0.78, 0.12), metallic=0.18, roughness=0.40, grime=0.06, seed=510, panel_lines=False),
        "white": tc.make_paint_mat("Mat_E25_White", (0.90, 0.91, 0.92), metallic=0.10, roughness=0.42, grime=0.05, seed=511),
        "slate_blue": tc.make_paint_mat("Mat_E25_SlateBlue", (0.22, 0.36, 0.50), metallic=0.42, roughness=0.42, grime=0.08, seed=512),
        "corrug_blue": bp._make_corrugated_mat("Mat_E25_CorrugBlue", (0.24, 0.38, 0.54), ribs=14),
        "wood": bp._make_wood_mat("Mat_E25_Wood", (0.56, 0.39, 0.22), planks=5),
        "wood_dk": tc.make_paint_mat("Mat_E25_WoodDk", (0.38, 0.25, 0.14), metallic=0.02, roughness=0.78, grime=0.10, seed=513, panel_lines=False),
        "dirt": tc.make_paint_mat("Mat_E25_Dirt", (0.52, 0.42, 0.29), metallic=0.0, roughness=0.92, grime=0.14, seed=514, panel_lines=False),
        "wire": tc.make_paint_mat("Mat_E25_Wire", (0.62, 0.65, 0.68), metallic=0.80, roughness=0.34, grime=0.04, seed=515, panel_lines=False),
        "lava_glow": tc.make_emissive_mat("Mat_E25_LavaGlow", (1.0, 0.42, 0.06), strength=3.4),
        "beacon_cyan": tc.make_emissive_mat("Mat_E25_BeaconCyan", (0.18, 0.88, 1.0), strength=3.2),
        "beacon_red": tc.make_emissive_mat("Mat_E25_BeaconRed", (1.0, 0.18, 0.16), strength=3.2),
        "stripe_yb": tc.make_image_mat("Mat_E25_StripeYB", _hazard_stripe_tex("tex_e25_yb", (0.95, 0.78, 0.10), (0.10, 0.11, 0.12)), metallic=0.15, roughness=0.42),
        "stripe_gb": tc.make_image_mat("Mat_E25_StripeGB", _hazard_stripe_tex("tex_e25_gb", (0.28, 0.90, 0.28), (0.10, 0.14, 0.10)), metallic=0.15, roughness=0.42),
        "stripe_rw": tc.make_image_mat("Mat_E25_StripeRW", _hazard_stripe_tex("tex_e25_rw", (0.86, 0.16, 0.14), (0.92, 0.92, 0.90), 6), metallic=0.15, roughness=0.40),
        "bio_sign": tc.make_image_mat("Mat_E25_BioSign", _bio_sign_tex(), metallic=0.15, roughness=0.36, alpha_clip=True),
        "cable_blk": tc.make_paint_mat("Mat_E25_CableBlk", (0.12, 0.13, 0.14), metallic=0.22, roughness=0.68, grime=0.06, seed=516, panel_lines=False),
    }


def _add_col_box(name, size, loc, parent):
    """Adds a lightweight Godot 4 glTF -colonly collision proxy box (not rendered in game)."""
    mesh = tc.add_box(f"{name}-colonly", size, loc=loc, mat=None, parent=parent, bevel=0.0)
    mesh.display_type = 'WIRE'
    mesh.hide_render = True
    return mesh


def _ground_and_apply(root):
    col = tc.get_or_create_collection("Tank")
    meshes = [o for o in col.objects if o.type == 'MESH' and not o.name.endswith("-colonly")]
    if not meshes:
        return
    min_z = min(min((o.matrix_world @ Vector(c)).z for c in o.bound_box) for o in meshes)
    if abs(min_z) > 1e-4:
        for o in col.objects:
            if o.parent is None:
                o.location.z -= min_z
    bpy.context.view_layer.update()


def _export_exp(name):
    col = tc.get_or_create_collection("Tank")
    _ground_and_apply(None)
    blend_path = os.path.join(EXP_BLEND_DIR, f"{name}.blend")
    glb_path = os.path.join(EXP_DIR, f"{name}.glb")
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    bpy.ops.object.select_all(action='DESELECT')
    for o in col.objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
    )
    vis = [o for o in col.objects if o.type == 'MESH' and not o.name.endswith("-colonly")]
    tris = sum(sum(max(0, len(p.vertices) - 2) for p in m.data.polygons) for m in vis)
    return {"prop": name, "glb": glb_path, "meshes": len(vis), "tris": tris,
            "kb": round(os.path.getsize(glb_path) / 1024.0, 1)}


def _thumb(name):
    return bp._render_prop_thumb(name, size=320)


# ===========================================================================
# 1. TOXIC WASTELAND SET (8 GLBs)
# ===========================================================================

def build_toxic_vat_large():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("toxic_vat_large", (0, 0, 0))
    tc.add_cyl("Vat_Base", 0.96, 0.22, loc=(0, 0, 0.11), segs=24, mat=M["conc_dk"], parent=root, bevel=0.03)
    tc.add_cyl("Vat_Tank", 0.80, 1.32, loc=(0, 0, 0.86), segs=24, mat=M["toxic_body"], parent=root, bevel=0.025)
    for hz in (0.40, 0.88, 1.34):
        tc.add_cyl(f"Vat_Hoop_{hz:.2f}", 0.85, 0.08, loc=(0, 0, hz), segs=24, mat=M["steel_dk"], parent=root, bevel=0.012)
    tc.add_cyl("Vat_Rim", 0.88, 0.14, loc=(0, 0, 1.48), segs=24, mat=M["steel"], parent=root, bevel=0.02)
    tc.add_cyl("Vat_Sludge", 0.78, 0.10, loc=(0, 0, 1.54), segs=24, mat=M["toxic_glow"], parent=root)
    for i, (bx, by, br) in enumerate([(0.22, 0.16, 0.13), (-0.28, -0.10, 0.17), (0.04, -0.32, 0.10), (-0.08, 0.28, 0.12)]):
        tc.add_sphere(f"Vat_Bub_{i}", br, loc=(bx, by, 1.60), segs=12, rings=8, mat=M["toxic_bub"], parent=root)
    tc.add_cyl("Vat_Gauge", 0.08, 0.88, loc=(0.86, 0.0, 0.88), segs=10, mat=M["toxic_glow"], parent=root)
    _add_col_box("Vat_Col", (1.80, 1.80, 1.62), (0, 0, 0.81), root)
    return _export_exp("toxic_vat_large"), _thumb("toxic_vat_large")


def build_toxic_barrel_cluster():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("toxic_barrel_cluster", (0, 0, 0))
    positions = [(-0.34, -0.22), (0.34, -0.22), (0.0, 0.34)]
    for idx, (px, py) in enumerate(positions):
        tc.add_cyl(f"TD_{idx}_Body", 0.30, 0.96, loc=(px, py, 0.48), segs=18, mat=M["toxic_body"], parent=root, bevel=0.02)
        tc.add_cyl(f"TD_{idx}_Band", 0.312, 0.22, loc=(px, py, 0.48), segs=18, mat=M["stripe_gb"], parent=root)
        for rz in (0.12, 0.84):
            tc.add_cyl(f"TD_{idx}_Rib_{rz:.2f}", 0.32, 0.045, loc=(px, py, rz), segs=18, mat=M["steel_dk"], parent=root)
        tc.add_cyl(f"TD_{idx}_Cap", 0.10, 0.06, loc=(px + 0.08, py, 0.98), segs=10, mat=M["toxic_glow"], parent=root)
    tc.add_cyl("TD_Strap", 0.72, 0.09, loc=(0, 0.0, 0.56), segs=20, mat=M["steel_dk"], parent=root, bevel=0.01)
    _add_col_box("TD_Col", (1.32, 1.24, 1.0), (0, 0.04, 0.50), root)
    return _export_exp("toxic_barrel_cluster"), _thumb("toxic_barrel_cluster")


def build_toxic_pipe_elbow():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("toxic_pipe_elbow", (0, 0, 0))
    tc.add_box("Pipe_ChockL", (0.55, 1.15, 0.24), loc=(-0.45, 0, 0.12), mat=M["conc_dk"], parent=root, bevel=0.025)
    tc.add_box("Pipe_ChockR", (0.55, 1.15, 0.24), loc=(0.45, 0, 0.12), mat=M["conc_dk"], parent=root, bevel=0.025)
    # Angled L-bend built from two overlapping beveled cylinders + corner hub
    tc.add_cyl("Pipe_SegA", 0.44, 1.30, loc=(-0.42, 0.0, 0.62), rot=(0, math.radians(90), 0), segs=20, mat=M["rust"], parent=root, bevel=0.02)
    tc.add_sphere("Pipe_Hub", 0.48, loc=(0.24, 0.0, 0.62), segs=16, rings=10, mat=M["rust"], parent=root)
    tc.add_cyl("Pipe_SegB", 0.44, 1.05, loc=(0.24, -0.52, 0.62), rot=(math.radians(90), 0, 0), segs=20, mat=M["rust"], parent=root, bevel=0.02)
    tc.add_cyl("Pipe_FlangeA", 0.54, 0.10, loc=(-1.04, 0.0, 0.62), rot=(0, math.radians(90), 0), segs=20, mat=M["steel_dk"], parent=root, bevel=0.015)
    tc.add_cyl("Pipe_FlangeB", 0.54, 0.10, loc=(0.24, -1.02, 0.62), rot=(math.radians(90), 0, 0), segs=20, mat=M["steel_dk"], parent=root, bevel=0.015)
    tc.add_cyl("Pipe_Ooze", 0.34, 0.05, loc=(0.24, -1.06, 0.62), rot=(math.radians(90), 0, 0), segs=16, mat=M["toxic_glow"], parent=root)
    _add_col_box("Pipe_Col", (1.92, 1.55, 1.12), (-0.12, -0.24, 0.56), root)
    return _export_exp("toxic_pipe_elbow"), _thumb("toxic_pipe_elbow")


def build_toxic_grate_bridge():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("toxic_grate_bridge", (0, 0, 0))
    # Flat floor-pad steel grating bridge (driveable!)
    tc.add_box("Br_Deck", (2.8, 2.0, 0.10), loc=(0, 0, 0.05), mat=M["steel_dk"], parent=root, bevel=0.015)
    for x in np.linspace(-1.15, 1.15, 9):
        tc.add_box(f"Br_Bar_{x:.2f}", (0.09, 1.84, 0.04), loc=(float(x), 0, 0.115), mat=M["steel"], parent=root, bevel=0.005)
    for sy in (-0.94, 0.94):
        tc.add_box(f"Br_Curb_{sy:.2f}", (2.86, 0.16, 0.18), loc=(0, sy, 0.09), mat=M["stripe_yb"], parent=root, bevel=0.015)
    tc.add_box("Br_UnderGlow", (2.2, 1.4, 0.02), loc=(0, 0, 0.02), mat=M["toxic_glow"], parent=root)
    return _export_exp("toxic_grate_bridge"), _thumb("toxic_grate_bridge")


def build_toxic_sludge_pool_rim():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("toxic_sludge_pool_rim", (0, 0, 0))
    # Low cracked concrete pit border with glowing green inner lip (driveable edge/floor pad)
    tc.add_cyl("Pool_Sludge", 1.12, 0.04, loc=(0, 0, 0.02), segs=22, mat=M["toxic_glow"], parent=root)
    for i in range(12):
        a = i * math.tau / 12.0
        px, py = math.cos(a) * 1.16, math.sin(a) * 1.16
        h_var = 0.22 + (0.08 if i % 3 == 0 else 0.0)
        tc.add_box(f"Pool_Rim_{i}", (0.64, 0.30, h_var), loc=(px, py, h_var * 0.5),
                   rot=(0, 0, a + math.pi * 0.5), mat=M["conc"] if i % 2 == 0 else M["conc_dk"], parent=root, bevel=0.025)
    for i, (bx, by) in enumerate([(0.3, 0.25), (-0.42, -0.18), (0.06, -0.52)]):
        tc.add_sphere(f"Pool_Bub_{i}", 0.11, loc=(bx, by, 0.06), segs=10, rings=8, mat=M["toxic_bub"], parent=root)
    return _export_exp("toxic_sludge_pool_rim"), _thumb("toxic_sludge_pool_rim")


def build_toxic_warning_sign():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("toxic_warning_sign", (0, 0, 0))
    tc.add_cyl("Sign_Base", 0.30, 0.16, loc=(0, 0, 0.08), segs=10, mat=M["conc_dk"], parent=root, bevel=0.02)
    tc.add_cyl("Sign_Post", 0.055, 1.38, loc=(0.03, 0.0, 0.78), rot=(math.radians(5), math.radians(-8), 0), segs=10, mat=M["steel_dk"], parent=root)
    tc.add_box("Sign_Back", (0.76, 0.06, 0.70), loc=(0.10, 0.0, 1.30), rot=(math.radians(6), math.radians(-10), math.radians(4)), mat=M["steel_dk"], parent=root, bevel=0.01)
    tc.add_box("Sign_FaceF", (0.72, 0.025, 0.66), loc=(0.10, -0.042, 1.30), rot=(math.radians(6), math.radians(-10), math.radians(4)), mat=M["bio_sign"], parent=root)
    tc.add_box("Sign_FaceB", (0.72, 0.025, 0.66), loc=(0.10, 0.042, 1.30), rot=(math.radians(6), math.radians(-10), math.radians(4)), mat=M["bio_sign"], parent=root)
    _add_col_box("Sign_Col", (0.55, 0.55, 1.45), (0, 0, 0.72), root)
    return _export_exp("toxic_warning_sign"), _thumb("toxic_warning_sign")


def build_toxic_filter_vent():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("toxic_filter_vent", (0, 0, 0))
    tc.add_box("Vent_Body", (1.65, 1.25, 1.32), loc=(0, 0, 0.66), mat=M["conc"], parent=root, bevel=0.04)
    tc.add_box("Vent_Cap", (1.78, 1.38, 0.16), loc=(0, 0, 1.36), mat=M["conc_dk"], parent=root, bevel=0.03)
    tc.add_box("Vent_GlowCore", (1.30, 1.29, 0.78), loc=(0, 0, 0.68), mat=M["toxic_glow"], parent=root)
    for lz in (0.38, 0.56, 0.74, 0.92):
        tc.add_box(f"Vent_Louver_{lz:.2f}", (1.36, 1.44, 0.075), loc=(0, 0, lz), rot=(math.radians(20), 0, 0), mat=M["steel_dk"], parent=root, bevel=0.008)
    _add_col_box("Vent_Col", (1.75, 1.35, 1.44), (0, 0, 0.72), root)
    return _export_exp("toxic_filter_vent"), _thumb("toxic_filter_vent")


def build_toxic_cracked_slab():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("toxic_cracked_slab", (0, 0, 0))
    tc.add_box("Slab_Base", (1.85, 1.30, 0.24), loc=(0, 0, 0.12), mat=M["dirt"], parent=root, bevel=0.03)
    tc.add_box("Slab_Main", (1.72, 1.15, 0.34), loc=(-0.05, 0.02, 0.31), rot=(math.radians(20), math.radians(-4), math.radians(4)), mat=M["asphalt"], parent=root, bevel=0.035)
    tc.add_box("Slab_Shard", (0.78, 0.62, 0.22), loc=(0.55, -0.22, 0.22), rot=(math.radians(-14), math.radians(18), math.radians(-22)), mat=M["conc_dk"], parent=root, bevel=0.025)
    _add_col_box("Slab_Col", (1.85, 1.30, 0.90), (0, 0, 0.45), root)
    return _export_exp("toxic_cracked_slab"), _thumb("toxic_cracked_slab")


# ===========================================================================
# 2. FORTRESS / OUTPOST SET (7 GLBs)
# ===========================================================================

def build_fortress_bunker_wall():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("fortress_bunker_wall", (0, 0, 0))
    tc.add_box("FW_Base", (2.40, 0.88, 0.34), loc=(0, 0, 0.17), mat=M["conc_dk"], parent=root, bevel=0.03)
    tc.add_box("FW_Low", (2.30, 0.72, 0.62), loc=(0, 0, 0.62), mat=M["conc"], parent=root, bevel=0.035)
    # Recessed armored firing slit between low and top cap
    for sx in (-0.82, 0.82):
        tc.add_box(f"FW_Pier_{sx:.2f}", (0.66, 0.72, 0.34), loc=(sx, 0, 1.08), mat=M["conc"], parent=root, bevel=0.025)
    tc.add_box("FW_Top", (2.40, 0.86, 0.34), loc=(0, 0, 1.40), mat=M["conc_dk"], parent=root, bevel=0.04)
    tc.add_box("FW_Stripe", (2.34, 0.90, 0.12), loc=(0, 0, 0.10), mat=M["stripe_yb"], parent=root)
    _add_col_box("FW_Col", (2.40, 0.88, 1.56), (0, 0, 0.78), root)
    return _export_exp("fortress_bunker_wall"), _thumb("fortress_bunker_wall")


def build_fortress_corner_bastion():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("fortress_corner_bastion", (0, 0, 0))
    tc.add_box("CB_LegX", (1.90, 0.72, 1.40), loc=(0.0, -0.58, 0.70), mat=M["conc"], parent=root, bevel=0.04)
    tc.add_box("CB_LegY", (0.72, 1.90, 1.40), loc=(-0.58, 0.0, 0.70), mat=M["conc"], parent=root, bevel=0.04)
    tc.add_box("CB_CapX", (1.98, 0.80, 0.16), loc=(0.0, -0.58, 1.46), mat=M["steel_dk"], parent=root, bevel=0.025)
    tc.add_box("CB_CapY", (0.80, 1.98, 0.16), loc=(-0.58, 0.0, 1.46), mat=M["steel_dk"], parent=root, bevel=0.025)
    tc.add_box("CB_Trim", (0.82, 0.82, 1.50), loc=(-0.58, -0.58, 0.75), mat=M["conc_dk"], parent=root, bevel=0.04)
    _add_col_box("CB_ColX", (1.92, 0.76, 1.54), (0.0, -0.58, 0.77), root)
    _add_col_box("CB_ColY", (0.76, 1.92, 1.54), (-0.58, 0.0, 0.77), root)
    return _export_exp("fortress_corner_bastion"), _thumb("fortress_corner_bastion")


def build_fortress_gate_barrier():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("fortress_gate_barrier", (0, 0, 0))
    for sx in (-1.35, 1.35):
        tc.add_box(f"GB_Post_{sx:.2f}", (0.44, 0.68, 1.68), loc=(sx, 0, 0.84), mat=M["conc_dk"], parent=root, bevel=0.03)
        tc.add_box(f"GB_Lamp_{sx:.2f}", (0.20, 0.20, 0.16), loc=(sx, 0, 1.76), mat=M["beacon_red"], parent=root, bevel=0.02)
    tc.add_box("GB_Gate", (2.30, 0.28, 1.24), loc=(0, 0, 0.76), mat=M["steel_dk"], parent=root, bevel=0.02)
    for rx in (-0.8, 0.0, 0.8):
        tc.add_box(f"GB_Rib_{rx:.1f}", (0.14, 0.34, 1.28), loc=(rx, 0, 0.76), mat=M["steel"], parent=root, bevel=0.01)
    tc.add_box("GB_Stripe", (2.28, 0.32, 0.24), loc=(0, 0, 0.82), mat=M["stripe_yb"], parent=root)
    _add_col_box("GB_Col", (3.12, 0.68, 1.68), (0, 0, 0.84), root)
    return _export_exp("fortress_gate_barrier"), _thumb("fortress_gate_barrier")


def build_fortress_watchtower_base():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("fortress_watchtower_base", (0, 0, 0))
    tc.add_box("WT_Plinth", (1.96, 1.96, 0.36), loc=(0, 0, 0.18), mat=M["conc_dk"], parent=root, bevel=0.04)
    tc.add_box("WT_Body", (1.58, 1.58, 1.02), loc=(0, 0, 0.84), mat=M["conc"], parent=root, bevel=0.04)
    tc.add_box("WT_Top", (1.72, 1.72, 0.20), loc=(0, 0, 1.44), mat=M["steel_dk"], parent=root, bevel=0.025)
    for sx in (-0.72, 0.72):
        for sy in (-0.72, 0.72):
            tc.add_box(f"WT_Corner_{sx:.1f}_{sy:.1f}", (0.28, 0.28, 0.32), loc=(sx, sy, 1.68), mat=M["steel"], parent=root, bevel=0.02)
    tc.add_box("WT_Door", (0.58, 0.12, 0.76), loc=(0, -0.80, 0.68), mat=M["steel_dk"], parent=root, bevel=0.015)
    _add_col_box("WT_Col", (1.96, 1.96, 1.62), (0, 0, 0.81), root)
    return _export_exp("fortress_watchtower_base"), _thumb("fortress_watchtower_base")


def build_fortress_hesco_barrier():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("fortress_hesco_barrier", (0, 0, 0))
    # Two adjacent wire-mesh dirt-filled cube cells
    for sx in (-0.54, 0.54):
        tc.add_box(f"Hesco_Dirt_{sx:.2f}", (0.98, 0.96, 1.06), loc=(sx, 0, 0.53), mat=M["dirt"], parent=root, bevel=0.04)
        for rx in (-0.50, 0.50):
            for ry in (-0.49, 0.49):
                tc.add_cyl(f"Hesco_Post_{sx:.2f}_{rx:.1f}_{ry:.1f}", 0.032, 1.12, loc=(sx + rx, ry, 0.56), segs=8, mat=M["wire"], parent=root)
        for hz in (0.22, 0.56, 0.90):
            tc.add_box(f"Hesco_Wire_{sx:.2f}_{hz:.2f}", (1.03, 1.01, 0.035), loc=(sx, 0, hz), mat=M["wire"], parent=root)
    _add_col_box("Hesco_Col", (2.10, 1.02, 1.10), (0, 0, 0.55), root)
    return _export_exp("fortress_hesco_barrier"), _thumb("fortress_hesco_barrier")


def build_fortress_command_beacon():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("fortress_command_beacon", (0, 0, 0))
    tc.add_cyl("Cmd_Pad", 1.25, 0.14, loc=(0, 0, 0.07), segs=8, mat=M["conc_dk"], parent=root, bevel=0.025)
    tc.add_cyl("Cmd_GlowRing", 1.08, 0.06, loc=(0, 0, 0.15), segs=24, mat=M["beacon_cyan"], parent=root)
    tc.add_cyl("Cmd_CorePad", 0.92, 0.07, loc=(0, 0, 0.16), segs=24, mat=M["steel_dk"], parent=root)
    tc.add_box("Cmd_Term", (0.58, 0.46, 1.18), loc=(0, 0, 0.72), mat=M["steel"], parent=root, bevel=0.03)
    tc.add_box("Cmd_Screen", (0.44, 0.08, 0.36), loc=(0, -0.24, 0.96), mat=M["beacon_cyan"], parent=root)
    tc.add_cyl("Cmd_Mast", 0.06, 0.52, loc=(0, 0, 1.54), segs=10, mat=M["steel_dk"], parent=root)
    tc.add_sphere("Cmd_Orb", 0.14, loc=(0, 0, 1.84), segs=12, rings=8, mat=M["beacon_cyan"], parent=root)
    _add_col_box("Cmd_Col", (0.68, 0.56, 1.65), (0, 0, 0.82), root)
    return _export_exp("fortress_command_beacon"), _thumb("fortress_command_beacon")


def build_fortress_razor_coil():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("fortress_razor_coil", (0, 0, 0))
    for sx in (-0.88, 0.88):
        tc.add_cyl(f"Rz_Stake_{sx:.2f}", 0.04, 0.92, loc=(sx, 0, 0.46), segs=8, mat=M["steel_dk"], parent=root)
    for i in range(7):
        x = -0.82 + i * 0.27
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.33,
            minor_radius=0.028,
            major_segments=20,
            minor_segments=8,
            location=(x, 0.0, 0.36),
            rotation=(0.0, math.radians(76), math.radians(20 if i % 2 == 0 else -20)),
        )
        loop = bpy.context.active_object
        loop.name = f"Rz_Loop_{i}"
        tc.link_obj(loop, "Tank")
        loop.data.materials.append(M["wire"])
        tc.parent_keep(loop, root)
    _add_col_box("Rz_Col", (1.98, 0.78, 0.78), (0, 0, 0.39), root)
    return _export_exp("fortress_razor_coil"), _thumb("fortress_razor_coil")


# ===========================================================================
# 3. FOUNDRY / HAZARDS SET (5 GLBs)
# ===========================================================================

def build_hazard_gas_tank_tall():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("hazard_gas_tank_tall", (0, 0, 0))
    tc.add_cyl("GT_Base", 0.42, 0.14, loc=(0, 0, 0.07), segs=18, mat=M["steel_dk"], parent=root, bevel=0.02)
    tc.add_cyl("GT_Body", 0.34, 1.28, loc=(0, 0, 0.76), segs=20, mat=M["hazard_red"], parent=root, bevel=0.03)
    tc.add_sphere("GT_Dome", 0.34, loc=(0, 0, 1.38), segs=20, rings=10, mat=M["hazard_red"], parent=root)
    tc.add_cyl("GT_Stripe", 0.352, 0.18, loc=(0, 0, 0.96), segs=20, mat=M["stripe_yb"], parent=root)
    tc.add_cyl("GT_Neck", 0.12, 0.18, loc=(0, 0, 1.72), segs=12, mat=M["steel"], parent=root)
    tc.add_cyl("GT_Valve", 0.16, 0.06, loc=(0, 0, 1.84), segs=12, mat=M["hazard_yel"], parent=root)
    _add_col_box("GT_Col", (0.82, 0.82, 1.82), (0, 0, 0.91), root)
    return _export_exp("hazard_gas_tank_tall"), _thumb("hazard_gas_tank_tall")


def build_hazard_fuel_pallet():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("hazard_fuel_pallet", (0, 0, 0))
    tc.add_box("FP_Pallet", (1.28, 1.28, 0.14), loc=(0, 0, 0.07), mat=M["wood"], parent=root, bevel=0.015)
    for sx in (-0.30, 0.30):
        for sy in (-0.30, 0.30):
            tc.add_box(f"FP_Can_{sx:.1f}_{sy:.1f}", (0.42, 0.42, 0.72), loc=(sx, sy, 0.50), mat=M["hazard_red"], parent=root, bevel=0.03)
            tc.add_box(f"FP_Cap_{sx:.1f}_{sy:.1f}", (0.14, 0.14, 0.10), loc=(sx + 0.08, sy, 0.90), mat=M["hazard_yel"], parent=root, bevel=0.01)
    tc.add_box("FP_Strap", (0.98, 0.98, 0.09), loc=(0, 0, 0.54), mat=M["steel_dk"], parent=root)
    _add_col_box("FP_Col", (1.28, 1.28, 0.95), (0, 0, 0.48), root)
    return _export_exp("hazard_fuel_pallet"), _thumb("hazard_fuel_pallet")


def build_foundry_conveyor_strip():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("foundry_conveyor_strip", (0, 0, 0))
    # Low industrial floor-pad roller strip
    tc.add_box("Conv_Frame", (2.6, 1.20, 0.10), loc=(0, 0, 0.05), mat=M["steel_dk"], parent=root, bevel=0.015)
    for rx in np.linspace(-1.08, 1.08, 8):
        tc.add_cyl(f"Conv_Roll_{rx:.2f}", 0.075, 0.96, loc=(float(rx), 0, 0.11), rot=(math.radians(90), 0, 0), segs=12, mat=M["steel"], parent=root)
    for sy in (-0.54, 0.54):
        tc.add_box(f"Conv_Rail_{sy:.2f}", (2.64, 0.12, 0.18), loc=(0, sy, 0.09), mat=M["stripe_yb"], parent=root, bevel=0.015)
    return _export_exp("foundry_conveyor_strip"), _thumb("foundry_conveyor_strip")


def build_foundry_slag_cauldron():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("foundry_slag_cauldron", (0, 0, 0))
    tc.add_cyl("Slag_Base", 0.96, 0.24, loc=(0, 0, 0.12), segs=20, mat=M["conc_dk"], parent=root, bevel=0.03)
    tc.add_cyl("Slag_Pot", 0.88, 1.06, loc=(0, 0, 0.72), segs=20, mat=M["cast_iron"], parent=root, radius2=0.72, bevel=0.03)
    tc.add_cyl("Slag_Rim", 0.94, 0.14, loc=(0, 0, 1.24), segs=20, mat=M["steel_dk"], parent=root, bevel=0.02)
    tc.add_cyl("Slag_Lava", 0.80, 0.08, loc=(0, 0, 1.32), segs=20, mat=M["lava_glow"], parent=root)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.84,
        minor_radius=0.075,
        major_segments=24,
        minor_segments=10,
        location=(0, 0, 1.33),
    )
    lip = bpy.context.active_object
    lip.name = "Slag_Lip"
    tc.link_obj(lip, "Tank")
    lip.data.materials.append(M["cast_iron"])
    tc.parent_keep(lip, root)
    for sx in (-0.98, 0.98):
        tc.add_box(f"Slag_Lug_{sx:.2f}", (0.20, 0.24, 0.34), loc=(sx, 0, 0.94), mat=M["steel"], parent=root, bevel=0.02)
    _add_col_box("Slag_Col", (1.92, 1.88, 1.36), (0, 0, 0.68), root)
    return _export_exp("foundry_slag_cauldron"), _thumb("foundry_slag_cauldron")


def build_foundry_steel_i_beam():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("foundry_steel_i_beam", (0, 0, 0))
    # Stacked pair + angled top thick steel I-beams
    for idx, (lx, ly, lz, ryaw) in enumerate([(-0.04, -0.26, 0.24, 4), (0.04, 0.28, 0.24, -6), (0.0, 0.0, 0.70, 11)]):
        grp = tc.make_empty(f"IB_{idx}", (lx, ly, lz), (0, 0, math.radians(ryaw)), parent=root)
        tc.add_box(f"IB_{idx}_Web", (2.35, 0.14, 0.38), loc=(0, 0, 0), mat=M["rust"] if idx == 1 else M["steel_dk"], parent=grp, bevel=0.015)
        tc.add_box(f"IB_{idx}_Bot", (2.38, 0.42, 0.08), loc=(0, 0, -0.20), mat=M["steel"], parent=grp, bevel=0.01)
        tc.add_box(f"IB_{idx}_Top", (2.38, 0.42, 0.08), loc=(0, 0, 0.20), mat=M["steel"], parent=grp, bevel=0.01)
    _add_col_box("IB_Col", (2.42, 1.02, 0.98), (0, 0, 0.49), root)
    return _export_exp("foundry_steel_i_beam"), _thumb("foundry_steel_i_beam")


# ===========================================================================
# 4. HARBOR / LANE SET (5 GLBs)
# ===========================================================================

def build_harbor_container_half():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("harbor_container_half", (0, 0, 0))
    tc.add_box("HC_Body", (2.00, 1.44, 1.46), loc=(0, 0, 0.73), mat=M["corrug_blue"], parent=root, bevel=0.03)
    for sx in (-0.98, 0.98):
        for sy in (-0.70, 0.70):
            tc.add_box(f"HC_Post_{sx:.1f}_{sy:.1f}", (0.14, 0.14, 1.50), loc=(sx, sy, 0.75), mat=M["steel_dk"], parent=root, bevel=0.015)
    tc.add_box("HC_Stripe", (2.02, 1.46, 0.14), loc=(0, 0, 1.24), mat=M["white"], parent=root)
    _add_col_box("HC_Col", (2.08, 1.52, 1.50), (0, 0, 0.75), root)
    return _export_exp("harbor_container_half"), _thumb("harbor_container_half")


def build_harbor_cargo_bollard():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("harbor_cargo_bollard", (0, 0, 0))
    tc.add_box("Bol_Plate", (0.92, 0.62, 0.14), loc=(0, 0, 0.07), mat=M["conc_dk"], parent=root, bevel=0.025)
    tc.add_cyl("Bol_Stem", 0.22, 0.68, loc=(0, 0, 0.46), segs=16, mat=M["cast_iron"], parent=root, radius2=0.18, bevel=0.02)
    tc.add_cyl("Bol_Cap", 0.28, 0.14, loc=(0, 0, 0.84), segs=16, mat=M["cast_iron"], parent=root, bevel=0.03)
    tc.add_cyl("Bol_Band", 0.23, 0.10, loc=(0, 0, 0.66), segs=16, mat=M["hazard_yel"], parent=root)
    _add_col_box("Bol_Col", (0.92, 0.66, 0.92), (0, 0, 0.46), root)
    return _export_exp("harbor_cargo_bollard"), _thumb("harbor_cargo_bollard")


def build_harbor_rope_spool():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("harbor_rope_spool", (0, 0, 0))
    for sx in (-0.42, 0.42):
        tc.add_cyl(f"RS_Flange_{sx:.2f}", 0.70, 0.12, loc=(sx, 0, 0.70), rot=(0, math.radians(90), 0), segs=22, mat=M["wood"], parent=root, bevel=0.025)
    tc.add_cyl("RS_Core", 0.56, 0.74, loc=(0, 0, 0.70), rot=(0, math.radians(90), 0), segs=20, mat=M["cable_blk"], parent=root)
    tc.add_cyl("RS_Hub", 0.18, 1.02, loc=(0, 0, 0.70), rot=(0, math.radians(90), 0), segs=12, mat=M["steel_dk"], parent=root)
    for sy in (-0.48, 0.48):
        tc.add_box(f"RS_Chock_{sy:.2f}", (0.86, 0.22, 0.18), loc=(0, sy, 0.09), mat=M["wood_dk"], parent=root, bevel=0.02)
    _add_col_box("RS_Col", (1.04, 1.40, 1.40), (0, 0, 0.70), root)
    return _export_exp("harbor_rope_spool"), _thumb("harbor_rope_spool")


def build_harbor_buoy_beacon():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("harbor_buoy_beacon", (0, 0, 0))
    tc.add_cyl("Buoy_Base", 0.62, 0.34, loc=(0, 0, 0.17), segs=18, mat=M["hazard_red"], parent=root, bevel=0.03)
    tc.add_cyl("Buoy_Mid", 0.46, 0.48, loc=(0, 0, 0.56), segs=18, mat=M["stripe_rw"], parent=root, radius2=0.34, bevel=0.02)
    tc.add_cyl("Buoy_Tower", 0.26, 0.66, loc=(0, 0, 1.12), segs=12, mat=M["hazard_red"], parent=root, radius2=0.14)
    tc.add_sphere("Buoy_Light", 0.14, loc=(0, 0, 1.54), segs=12, rings=8, mat=M["beacon_red"], parent=root)
    _add_col_box("Buoy_Col", (1.20, 1.20, 1.62), (0, 0, 0.81), root)
    return _export_exp("harbor_buoy_beacon"), _thumb("harbor_buoy_beacon")


def build_harbor_crate_steel():
    tc.clear_scene(); M = _mats()
    root = tc.make_empty("harbor_crate_steel", (0, 0, 0))
    tc.add_box("SC_Body", (1.24, 1.10, 0.96), loc=(0, 0, 0.48), mat=M["slate_blue"], parent=root, bevel=0.035)
    tc.add_box("SC_Lid", (1.30, 1.16, 0.12), loc=(0, 0, 0.98), mat=M["steel_dk"], parent=root, bevel=0.02)
    for sx in (-0.60, 0.60):
        for sy in (-0.53, 0.53):
            tc.add_box(f"SC_Br_{sx:.1f}_{sy:.1f}", (0.14, 0.14, 0.98), loc=(sx, sy, 0.49), mat=M["steel"], parent=root, bevel=0.015)
    tc.add_box("SC_Band", (1.28, 1.14, 0.12), loc=(0, 0, 0.48), mat=M["steel_dk"], parent=root)
    _add_col_box("SC_Col", (1.30, 1.16, 1.04), (0, 0, 0.52), root)
    return _export_exp("harbor_crate_steel"), _thumb("harbor_crate_steel")


def build_all_25():
    jobs = [
        # Toxic Wasteland (8)
        build_toxic_vat_large,
        build_toxic_barrel_cluster,
        build_toxic_pipe_elbow,
        build_toxic_grate_bridge,
        build_toxic_sludge_pool_rim,
        build_toxic_warning_sign,
        build_toxic_filter_vent,
        build_toxic_cracked_slab,
        # Fortress / Outpost (7)
        build_fortress_bunker_wall,
        build_fortress_corner_bastion,
        build_fortress_gate_barrier,
        build_fortress_watchtower_base,
        build_fortress_hesco_barrier,
        build_fortress_command_beacon,
        build_fortress_razor_coil,
        # Foundry / Hazards (5)
        build_hazard_gas_tank_tall,
        build_hazard_fuel_pallet,
        build_foundry_conveyor_strip,
        build_foundry_slag_cauldron,
        build_foundry_steel_i_beam,
        # Harbor / Lane (5)
        build_harbor_container_half,
        build_harbor_cargo_bollard,
        build_harbor_rope_spool,
        build_harbor_buoy_beacon,
        build_harbor_crate_steel,
    ]
    stats, thumbs = [], []
    for fn in jobs:
        st, th = fn()
        stats.append(st)
        thumbs.append(th)

    s1 = bp._stitch_grid(thumbs[:8], cols=4, out_name="exp25_sheet_1.png", tile_sz=320)
    s2 = bp._stitch_grid(thumbs[8:15], cols=4, out_name="exp25_sheet_2.png", tile_sz=320)
    s3 = bp._stitch_grid(thumbs[15:20], cols=3, out_name="exp25_sheet_3.png", tile_sz=320)
    s4 = bp._stitch_grid(thumbs[20:], cols=3, out_name="exp25_sheet_4.png", tile_sz=320)
    return {"count": len(stats), "props": stats, "sheets": [s1, s2, s3, s4]}
