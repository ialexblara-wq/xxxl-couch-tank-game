"""
Phase 2 3D Asset Builder (25 GLB exports in /assets/projectiles/):
  A. 6 Standard & Special Ammo Projectiles
  B. 3 Arena Pickups (ammo, repair, ultra cell)
  C. 16 Tank-Specific Super & Ultra Props

Matches the exact polished 70/30 stylized-realistic tank & prop art direction:
  - Clean solid colors + 512x512 synchronized PBR maps (BaseColor, Roughness, Normal, Metallic, Emission)
  - Projectiles oriented along +Y forward in Blender -> -Z forward in Godot 4!
  - Grounded props/pickups sit cleanly at Z = 0.0 (centered on X/Y).
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import tank_common as tc
import build_props as bp

PROJ_DIR = os.path.join(tc.ROOT_DIR, "assets", "projectiles")
PROJ_BLEND_DIR = os.path.join(tc.ROOT_DIR, "assets", "blend", "projectiles")
os.makedirs(PROJ_DIR, exist_ok=True)
os.makedirs(PROJ_BLEND_DIR, exist_ok=True)


def _export_p2(name):
    col = tc.get_or_create_collection("Tank")
    blend_path = os.path.join(PROJ_BLEND_DIR, f"{name}.blend")
    glb_path = os.path.join(PROJ_DIR, f"{name}.glb")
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


def _p2_mats():
    haz = tc.get_hazard_stripe_tex(freq=7.0, chevron=False)
    return {
        "brass": tc.make_metal_mat("P2_Brass", (0.86, 0.67, 0.22), metallic=0.88, roughness=0.26, seed=501),
        "copper": tc.make_metal_mat("P2_Copper", (0.82, 0.42, 0.18), metallic=0.86, roughness=0.28, seed=502),
        "chrome": tc.make_metal_mat("P2_Chrome", (0.84, 0.87, 0.90), metallic=0.92, roughness=0.18, seed=503),
        "tungsten": tc.make_metal_mat("P2_Tungsten", (0.34, 0.37, 0.41), metallic=0.88, roughness=0.30, seed=504),
        "gunmetal": tc.make_metal_mat("P2_Gunmetal", (0.18, 0.20, 0.23), metallic=0.82, roughness=0.38, seed=505),
        "olive": tc.make_paint_mat("P2_Olive", (0.40, 0.44, 0.26), metallic=0.20, roughness=0.46, grime=0.10, seed=506),
        "red": tc.make_paint_mat("P2_Red", (0.82, 0.15, 0.12), metallic=0.22, roughness=0.38, grime=0.08, seed=507, panel_lines=False),
        "yellow": tc.make_paint_mat("P2_Yellow", (0.95, 0.76, 0.14), metallic=0.20, roughness=0.38, grime=0.08, seed=508, panel_lines=False),
        "white": tc.make_paint_mat("P2_White", (0.90, 0.92, 0.94), metallic=0.12, roughness=0.34, grime=0.06, seed=509, panel_lines=False),
        "teal": tc.make_paint_mat("P2_Teal", (0.14, 0.76, 0.62), metallic=0.22, roughness=0.34, grime=0.06, seed=510, panel_lines=False),
        "black": tc.make_paint_mat("P2_Black", (0.12, 0.13, 0.15), metallic=0.30, roughness=0.44, grime=0.06, seed=511, panel_lines=False),
        "hazard": tc.make_image_mat("P2_Hazard", haz, metallic=0.18, roughness=0.40),
        "glass": tc.make_glass_mat("P2_Glass", (0.76, 0.98, 0.88), alpha=0.34, roughness=0.06),
        "glow_cyan": tc.make_emissive_mat("P2_GlowCyan", (0.18, 0.90, 1.0), strength=3.6),
        "glow_orange": tc.make_emissive_mat("P2_GlowOrange", (1.0, 0.44, 0.08), strength=3.6),
        "glow_gold": tc.make_emissive_mat("P2_GlowGold", (1.0, 0.80, 0.16), strength=3.2),
        "glow_purple": tc.make_emissive_mat("P2_GlowPurple", (0.68, 0.28, 1.0), strength=3.8),
        "glow_green": tc.make_emissive_mat("P2_GlowGreen", (0.30, 0.98, 0.14), strength=2.4),
        "glow_red": tc.make_emissive_mat("P2_GlowRed", (1.0, 0.14, 0.12), strength=3.8),
    }


def _add_fins_y(prefix, count, y_pos, inner_r, fin_h, fin_len, thick, mat, parent):
    for i in range(count):
        ang = i * (2.0 * math.pi / count)
        cx = math.cos(ang) * (inner_r + fin_h * 0.45)
        cz = math.sin(ang) * (inner_r + fin_h * 0.45)
        tc.add_box(f"{prefix}_{i}", (fin_h, fin_len, thick), loc=(cx, y_pos, cz),
                   rot=(0, ang, 0), mat=mat, parent=parent, bevel=0.004)


# ---------------------------------------------------------------------------
# A. Standard & Special Ammo Projectiles (6)
# ---------------------------------------------------------------------------

def build_proj_standard_shell():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("proj_standard_shell", (0, 0, 0))
    tc.add_cyl_y("Shell_Casing", 0.14, 0.36, loc=(0, -0.10, 0), mat=M["brass"], parent=r, segs=20, bevel=0.014)
    tc.add_cyl_y("Shell_Band", 0.148, 0.08, loc=(0, 0.06, 0), mat=M["gunmetal"], parent=r, segs=20, bevel=0.006)
    tc.add_cyl_y("Shell_Nose", 0.14, 0.30, loc=(0, 0.23, 0), mat=M["gunmetal"], parent=r, segs=20, radius2=0.03, bevel=0.008)
    tc.add_cyl_y("Shell_Base", 0.152, 0.04, loc=(0, -0.28, 0), mat=M["brass"], parent=r, segs=20, bevel=0.005)
    return _export_p2("proj_standard_shell"), bp._render_prop_thumb("proj_standard_shell")

def build_proj_ap_slug():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("proj_ap_slug", (0, 0, 0))
    tc.add_cyl_y("AP_Body", 0.075, 0.72, loc=(0, -0.02, 0), mat=M["tungsten"], parent=r, segs=18, bevel=0.006)
    tc.add_cyl_y("AP_Tracer", 0.080, 0.12, loc=(0, -0.24, 0), mat=M["glow_cyan"], parent=r, segs=18, bevel=0.004)
    tc.add_cyl_y("AP_Tip", 0.075, 0.30, loc=(0, 0.49, 0), mat=M["chrome"], parent=r, segs=18, radius2=0.010, bevel=0.004)
    _add_fins_y("AP_Fin", 4, -0.32, 0.065, 0.13, 0.18, 0.020, M["gunmetal"], r)
    return _export_p2("proj_ap_slug"), bp._render_prop_thumb("proj_ap_slug")

def build_proj_shrapnel_cluster():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("proj_shrapnel_cluster", (0, 0, 0))
    tc.add_cyl_y("Flak_Body", 0.16, 0.50, loc=(0, 0, 0), mat=M["gunmetal"], parent=r, segs=22, bevel=0.016)
    for ry in (-0.18, 0.0, 0.18):
        tc.add_cyl_y(f"Flak_Rib_{ry:.2f}", 0.175, 0.05, loc=(0, ry, 0), mat=M["tungsten"], parent=r, segs=22, bevel=0.006)
    tc.add_cyl_y("Flak_RedBand", 0.168, 0.11, loc=(0, 0.09, 0), mat=M["red"], parent=r, segs=22, bevel=0.005)
    tc.add_cyl_y("Flak_Cap", 0.15, 0.14, loc=(0, 0.30, 0), mat=M["red"], parent=r, segs=20, radius2=0.07, bevel=0.01)
    return _export_p2("proj_shrapnel_cluster"), bp._render_prop_thumb("proj_shrapnel_cluster")

def build_proj_thermite_canister():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("proj_thermite_canister", (0, 0, 0))
    tc.add_cyl_y("Therm_Core", 0.13, 0.42, loc=(0, 0, 0), mat=M["glow_orange"], parent=r, segs=20, bevel=0.01)
    for cy in (-0.22, 0.22):
        tc.add_cyl_y(f"Therm_Cap_{cy:.2f}", 0.16, 0.10, loc=(0, cy, 0), mat=M["copper"], parent=r, segs=20, bevel=0.014)
    for i in range(4):
        a = i * math.pi * 0.5
        tc.add_cyl_y(f"Therm_Cage_{i}", 0.018, 0.46, loc=(math.cos(a) * 0.155, 0, math.sin(a) * 0.155),
                     mat=M["gunmetal"], parent=r, segs=8, bevel=0.0)
    return _export_p2("proj_thermite_canister"), bp._render_prop_thumb("proj_thermite_canister")

def build_proj_breacher_heavy():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("proj_breacher_heavy", (0, 0, 0))
    tc.add_cyl_y("Br_Body", 0.22, 0.46, loc=(0, -0.06, 0), mat=M["olive"], parent=r, segs=24, bevel=0.022)
    tc.add_cyl_y("Br_HazBand", 0.228, 0.14, loc=(0, 0.02, 0), mat=M["hazard"], parent=r, segs=24, bevel=0.008)
    tc.add_cyl_y("Br_Nose", 0.21, 0.24, loc=(0, 0.28, 0), mat=M["yellow"], parent=r, segs=24, radius2=0.09, bevel=0.016)
    tc.add_cyl_y("Br_Fuse", 0.06, 0.08, loc=(0, 0.42, 0), mat=M["gunmetal"], parent=r, segs=12)
    return _export_p2("proj_breacher_heavy"), bp._render_prop_thumb("proj_breacher_heavy")

def build_proj_ricochet_disc():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("proj_ricochet_disc", (0, 0, 0))
    tc.add_cyl("Disc_Body", 0.28, 0.09, loc=(0, 0, 0), mat=M["chrome"], parent=r, segs=28, bevel=0.022)
    tc.add_cyl("Disc_Rim", 0.30, 0.045, loc=(0, 0, 0), mat=M["glow_gold"], parent=r, segs=28, bevel=0.008)
    tc.add_cyl("Disc_Core", 0.13, 0.12, loc=(0, 0, 0), mat=M["brass"], parent=r, segs=20, bevel=0.012)
    return _export_p2("proj_ricochet_disc"), bp._render_prop_thumb("proj_ricochet_disc")


# ---------------------------------------------------------------------------
# B. Arena Pickups & Interactive Drops (3)
# ---------------------------------------------------------------------------

def build_pickup_special_ammo():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("pickup_special_ammo", (0, 0, 0))
    tc.add_box("Ammo_Body", (0.76, 0.50, 0.46), loc=(0, 0, 0.26), mat=M["olive"], parent=r, bevel=0.032)
    tc.add_box("Ammo_Lid", (0.80, 0.54, 0.10), loc=(0, 0, 0.52), mat=M["gunmetal"], parent=r, bevel=0.02)
    tc.add_box("Ammo_GlowBand", (0.79, 0.53, 0.08), loc=(0, 0, 0.30), mat=M["glow_gold"], parent=r, bevel=0.008)
    tc.add_box("Ammo_Handle", (0.30, 0.08, 0.10), loc=(0, 0, 0.61), mat=M["brass"], parent=r, bevel=0.012)
    for sx in (-0.28, 0.28):
        tc.add_box(f"Ammo_Latch_{sx:.2f}", (0.09, 0.56, 0.16), loc=(sx, 0, 0.46), mat=M["brass"], parent=r, bevel=0.008)
    return _export_p2("pickup_special_ammo"), bp._render_prop_thumb("pickup_special_ammo")

def build_pickup_repair_kit():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("pickup_repair_kit", (0, 0, 0))
    tc.add_box("Rep_Body", (0.74, 0.52, 0.42), loc=(0, 0, 0.24), mat=M["white"], parent=r, bevel=0.04)
    tc.add_box("Rep_Trim", (0.78, 0.56, 0.09), loc=(0, 0, 0.46), mat=M["teal"], parent=r, bevel=0.018)
    tc.add_box("Rep_Handle", (0.32, 0.09, 0.10), loc=(0, 0, 0.54), mat=M["teal"], parent=r, bevel=0.012)
    # Raised cross emblem on top & sides
    for sz, sx, sy in ((0.515, 0.28, 0.09), (0.515, 0.09, 0.28)):
        tc.add_box(f"Rep_CrossT_{sx:.2f}", (sx, sy, 0.03), loc=(0, 0, sz), mat=M["teal"], parent=r, bevel=0.005)
    for sgn in (-1, 1):
        tc.add_box(f"Rep_CrossFA_{sgn}", (0.22, 0.04, 0.07), loc=(0, sgn * 0.268, 0.25), mat=M["teal"], parent=r, bevel=0.004)
        tc.add_box(f"Rep_CrossFB_{sgn}", (0.07, 0.04, 0.22), loc=(0, sgn * 0.268, 0.25), mat=M["teal"], parent=r, bevel=0.004)
    return _export_p2("pickup_repair_kit"), bp._render_prop_thumb("pickup_repair_kit")

def build_pickup_ultra_cell():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("pickup_ultra_cell", (0, 0, 0))
    tc.add_cyl("Cell_Base", 0.28, 0.12, loc=(0, 0, 0.06), mat=M["gunmetal"], parent=r, segs=20, bevel=0.018)
    tc.add_cyl("Cell_Core", 0.21, 0.50, loc=(0, 0, 0.36), mat=M["glow_purple"], parent=r, segs=20, bevel=0.012)
    tc.add_cyl("Cell_Glass", 0.25, 0.48, loc=(0, 0, 0.36), mat=M["glass"], parent=r, segs=24, bevel=0.012)
    tc.add_cyl("Cell_Top", 0.28, 0.12, loc=(0, 0, 0.65), mat=M["gunmetal"], parent=r, segs=20, bevel=0.018)
    for i in range(3):
        a = i * 2.0 * math.pi / 3.0
        tc.add_cyl(f"Cell_Rib_{i}", 0.030, 0.56, loc=(math.cos(a) * 0.25, math.sin(a) * 0.25, 0.36),
                   mat=M["chrome"], parent=r, segs=8)
    return _export_p2("pickup_ultra_cell"), bp._render_prop_thumb("pickup_ultra_cell")


# ---------------------------------------------------------------------------
# C. Tank-Specific Super & Ultra Props (16)
# ---------------------------------------------------------------------------

def build_prop_dynamite_bundle():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_dynamite_bundle", (0, 0, 0))
    for i in range(5):
        a = i * 2.0 * math.pi / 5.0
        tc.add_cyl_y(f"Dyn_Stick_{i}", 0.065, 0.56, loc=(math.cos(a) * 0.08, 0, math.sin(a) * 0.08),
                     mat=M["red"], parent=r, segs=12, bevel=0.008)
    tc.add_cyl_y("Dyn_Center", 0.065, 0.56, loc=(0, 0, 0), mat=M["red"], parent=r, segs=12, bevel=0.008)
    for sy in (-0.14, 0.14):
        tc.add_cyl_y(f"Dyn_Band_{sy:.2f}", 0.158, 0.055, loc=(0, sy, 0), mat=M["black"], parent=r, segs=18)
    tc.add_cyl_y("Dyn_Cap", 0.13, 0.06, loc=(0, 0.29, 0), mat=M["brass"], parent=r, segs=16)
    tc.add_pipe("Dyn_Fuse", [(0, 0.32, 0), (0.04, 0.44, 0.04), (0.10, 0.50, 0.0)], radius=0.014, mat=M["yellow"], parent=r)
    tc.add_sphere("Dyn_Spark", 0.042, loc=(0.10, 0.50, 0.0), mat=M["glow_orange"], parent=r)
    return _export_p2("prop_dynamite_bundle"), bp._render_prop_thumb("prop_dynamite_bundle")

def build_prop_revolver_cylinder_slug():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_revolver_cylinder_slug", (0, 0, 0))
    tc.add_cyl_y("Rev_Case", 0.16, 0.52, loc=(0, -0.10, 0), mat=M["brass"], parent=r, segs=24, bevel=0.015)
    tc.add_cyl_y("Rev_Rim", 0.185, 0.05, loc=(0, -0.36, 0), mat=M["glow_gold"], parent=r, segs=24, bevel=0.008)
    tc.add_cyl_y("Rev_Bullet", 0.152, 0.34, loc=(0, 0.30, 0), mat=M["glow_gold"], parent=r, segs=24, radius2=0.05, bevel=0.018)
    return _export_p2("prop_revolver_cylinder_slug"), bp._render_prop_thumb("prop_revolver_cylinder_slug")

def build_prop_napalm_canister():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_napalm_canister", (0, 0, 0))
    tc.add_cyl("Nap_Tank", 0.22, 0.62, loc=(0, 0, 0.34), mat=M["red"], parent=r, segs=24, bevel=0.025)
    tc.add_cyl("Nap_Band", 0.23, 0.16, loc=(0, 0, 0.34), mat=M["yellow"], parent=r, segs=24, bevel=0.008)
    tc.add_cyl("Nap_Collar", 0.14, 0.08, loc=(0, 0, 0.68), mat=M["gunmetal"], parent=r, segs=18)
    tc.add_pipe("Nap_Nozzle", [(0, 0, 0.70), (0, 0.10, 0.84), (0, 0.30, 0.84)], radius=0.036, mat=M["brass"], parent=r)
    tc.add_sphere("Nap_Glow", 0.055, loc=(0, 0.32, 0.84), mat=M["glow_orange"], parent=r)
    return _export_p2("prop_napalm_canister"), bp._render_prop_thumb("prop_napalm_canister")

def build_prop_fire_mine():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_fire_mine", (0, 0, 0))
    tc.add_cyl("FM_Body", 0.38, 0.12, loc=(0, 0, 0.06), mat=M["red"], parent=r, segs=24, bevel=0.022)
    tc.add_cyl("FM_Ring", 0.28, 0.05, loc=(0, 0, 0.13), mat=M["gunmetal"], parent=r, segs=24, bevel=0.01)
    tc.add_cyl("FM_Core", 0.14, 0.06, loc=(0, 0, 0.145), mat=M["glow_orange"], parent=r, segs=20, bevel=0.01)
    return _export_p2("prop_fire_mine"), bp._render_prop_thumb("prop_fire_mine")

def build_prop_shuriken_giant():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_shuriken_giant", (0, 0, 0))
    tc.add_cyl("Shur_Hub", 0.16, 0.07, loc=(0, 0, 0), mat=M["gunmetal"], parent=r, segs=16, bevel=0.01)
    tc.add_cyl("Shur_Eye", 0.075, 0.08, loc=(0, 0, 0), mat=M["glow_purple"], parent=r, segs=16)
    for i in range(4):
        ang = i * math.pi * 0.5
        bm = bmesh.new()
        pts = [(0.08, -0.06), (0.50, 0.0), (0.12, 0.12)]
        rm = Matrix.Rotation(ang, 4, 'Z')
        v_bot = [bm.verts.new(rm @ Vector((x, y, -0.025))) for (x, y) in pts]
        v_top = [bm.verts.new(rm @ Vector((x, y, 0.025))) for (x, y) in pts]
        bm.faces.new(list(reversed(v_bot))); bm.faces.new(v_top)
        for k in range(3):
            kn = (k + 1) % 3
            bm.faces.new([v_bot[k], v_bot[kn], v_top[kn], v_top[k]])
        tc.finalize_bmesh(f"Shur_Blade_{i}", bm, mat=M["tungsten"], parent=r, bevel=0.004)
        # Thin glowing purple leading edge strip
        p0 = rm @ Vector((0.18, 0.09, 0))
        p1 = rm @ Vector((0.48, 0.01, 0))
        tc.add_pipe(f"Shur_Edge_{i}", [tuple(p0), tuple(p1)], radius=0.013, mat=M["glow_purple"], parent=r)
    return _export_p2("prop_shuriken_giant"), bp._render_prop_thumb("prop_shuriken_giant")

def build_prop_smoke_bomb():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_smoke_bomb", (0, 0, 0))
    tc.add_cyl("Smk_Body", 0.18, 0.52, loc=(0, 0, 0.28), mat=M["tungsten"], parent=r, segs=22, bevel=0.02)
    for sz in (0.14, 0.42):
        tc.add_cyl(f"Smk_Band_{sz:.2f}", 0.19, 0.07, loc=(0, 0, sz), mat=M["black"], parent=r, segs=22)
    tc.add_cyl("Smk_Cap", 0.12, 0.09, loc=(0, 0, 0.56), mat=M["glow_purple"], parent=r, segs=18)
    return _export_p2("prop_smoke_bomb"), bp._render_prop_thumb("prop_smoke_bomb")

def build_prop_emp_mine():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_emp_mine", (0, 0, 0))
    tc.add_cyl("EMP_Base", 0.40, 0.10, loc=(0, 0, 0.05), mat=M["black"], parent=r, segs=24, bevel=0.02)
    tc.add_sphere("EMP_Dome", 0.30, loc=(0, 0, 0.08), scale=(1, 1, 0.58), mat=M["gunmetal"], parent=r, segs=24, rings=12)
    ring_pts = [(math.cos(a) * 0.33, math.sin(a) * 0.33, 0.115) for a in [2 * math.pi * i / 24 for i in range(25)]]
    tc.add_pipe("EMP_Ring", ring_pts, radius=0.028, mat=M["glow_cyan"], parent=r)
    tc.add_sphere("EMP_Eye", 0.08, loc=(0, 0, 0.24), mat=M["glow_cyan"], parent=r)
    return _export_p2("prop_emp_mine"), bp._render_prop_thumb("prop_emp_mine")

def build_prop_rail_lance():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_rail_lance", (0, 0, 0))
    tc.add_cyl_y("Lance_Core", 0.055, 1.48, loc=(0, 0, 0), mat=M["glow_cyan"], parent=r, segs=16, bevel=0.006)
    for ox in (-0.09, 0.09):
        tc.add_cyl_y(f"Lance_Rail_{ox:.2f}", 0.024, 1.12, loc=(ox, -0.06, 0), mat=M["white"], parent=r, segs=12)
    tc.add_cyl_y("Lance_Tip", 0.08, 0.36, loc=(0, 0.88, 0), mat=M["glow_cyan"], parent=r, segs=16, radius2=0.008)
    return _export_p2("prop_rail_lance"), bp._render_prop_thumb("prop_rail_lance")

def build_prop_mortar_shell():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_mortar_shell", (0, 0, 0))
    tc.add_sphere("Mort_Body", 0.21, loc=(0, 0.06, 0), scale=(1.0, 1.75, 1.0), mat=M["olive"], parent=r, segs=22, rings=14)
    tc.add_cyl_y("Mort_Tip", 0.11, 0.18, loc=(0, 0.38, 0), mat=M["red"], parent=r, segs=18, radius2=0.03)
    tc.add_cyl_y("Mort_Tail", 0.085, 0.34, loc=(0, -0.34, 0), mat=M["gunmetal"], parent=r, segs=16)
    _add_fins_y("Mort_Fin", 4, -0.42, 0.075, 0.14, 0.20, 0.022, M["gunmetal"], r)
    return _export_p2("prop_mortar_shell"), bp._render_prop_thumb("prop_mortar_shell")

def build_prop_nuke_warhead():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_nuke_warhead", (0, 0, 0))
    tc.add_sphere("Nuke_Body", 0.28, loc=(0, 0.08, 0), scale=(1.0, 1.55, 1.0), mat=M["yellow"], parent=r, segs=26, rings=16)
    tc.add_cyl_y("Nuke_Band", 0.284, 0.18, loc=(0, 0.06, 0), mat=M["black"], parent=r, segs=26)
    tc.add_cyl_y("Nuke_Nose", 0.18, 0.14, loc=(0, 0.44, 0), mat=M["glow_green"], parent=r, segs=22, radius2=0.08)
    tc.add_cyl_y("Nuke_Tail", 0.14, 0.36, loc=(0, -0.36, 0), mat=M["black"], parent=r, segs=20)
    _add_fins_y("Nuke_Fin", 4, -0.44, 0.11, 0.19, 0.24, 0.026, M["black"], r)
    return _export_p2("prop_nuke_warhead"), bp._render_prop_thumb("prop_nuke_warhead")

def build_prop_rad_zone_beaker():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_rad_zone_beaker", (0, 0, 0))
    tc.add_cyl("Rad_Base", 0.32, 0.10, loc=(0, 0, 0.05), mat=M["gunmetal"], parent=r, segs=20, bevel=0.015)
    tc.add_cyl("Rad_Fill", 0.24, 0.30, loc=(0, 0, 0.24), mat=M["glow_green"], parent=r, segs=22)
    tc.add_cyl("Rad_Glass", 0.27, 0.38, loc=(0, 0, 0.28), mat=M["glass"], parent=r, segs=24)
    tc.add_cyl("Rad_Cap", 0.22, 0.08, loc=(0, 0, 0.48), mat=M["hazard"], parent=r, segs=20)
    return _export_p2("prop_rad_zone_beaker"), bp._render_prop_thumb("prop_rad_zone_beaker")

def build_prop_boomerang_disc():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_boomerang_disc", (0, 0, 0))
    tc.add_cyl("Boom_Hub", 0.16, 0.08, loc=(0, 0, 0), mat=M["chrome"], parent=r, segs=20, bevel=0.012)
    for sgn in (-1, 1):
        pts = [(sgn * 0.12, 0.0, 0.0), (sgn * 0.38, 0.20, 0.0), (sgn * 0.56, 0.04, 0.0)]
        tc.add_pipe(f"Boom_Blade_{sgn}", pts, radius=0.062, mat=M["yellow"], parent=r)
        tc.add_pipe(f"Boom_Tip_{sgn}", [(sgn * 0.48, 0.11, 0.0), (sgn * 0.60, 0.01, 0.0)],
                    radius=0.055, mat=M["glow_orange"], parent=r)
    return _export_p2("prop_boomerang_disc"), bp._render_prop_thumb("prop_boomerang_disc")

def build_prop_battering_ram_fist():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_battering_ram_fist", (0, 0, 0))
    tc.add_box("Ram_Block", (0.72, 0.52, 0.48), loc=(0, 0, 0.26), mat=M["tungsten"], parent=r, bevel=0.045)
    tc.add_box("Ram_Face", (0.80, 0.16, 0.52), loc=(0, 0.28, 0.26), mat=M["hazard"], parent=r, bevel=0.025)
    for sx in (-0.24, 0.0, 0.24):
        tc.add_box(f"Ram_Knuckle_{sx:.2f}", (0.16, 0.12, 0.34), loc=(sx, 0.38, 0.26), mat=M["yellow"], parent=r, bevel=0.02)
    return _export_p2("prop_battering_ram_fist"), bp._render_prop_thumb("prop_battering_ram_fist")

def build_prop_acid_glob_pod():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_acid_glob_pod", (0, 0, 0))
    tc.add_sphere("Acid_Core", 0.26, loc=(0, 0, 0.28), mat=M["glow_green"], parent=r, segs=22, rings=14)
    tc.add_sphere("Acid_Shell", 0.30, loc=(0, 0, 0.28), mat=M["glass"], parent=r, segs=24, rings=16)
    for oz in (0.06, 0.50):
        tc.add_cyl(f"Acid_Cap_{oz:.2f}", 0.18, 0.09, loc=(0, 0, oz), mat=M["gunmetal"], parent=r, segs=18)
    return _export_p2("prop_acid_glob_pod"), bp._render_prop_thumb("prop_acid_glob_pod")

def build_proj_air_volley_missile():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("proj_air_volley_missile", (0, 0, 0))
    tc.add_cyl_y("AV_Body", 0.095, 0.78, loc=(0, -0.02, 0), mat=M["white"], parent=r, segs=20, bevel=0.008)
    tc.add_cyl_y("AV_Band", 0.100, 0.12, loc=(0, 0.18, 0), mat=M["red"], parent=r, segs=20)
    tc.add_cyl_y("AV_Nose", 0.095, 0.28, loc=(0, 0.50, 0), mat=M["red"], parent=r, segs=20, radius2=0.015)
    tc.add_cyl_y("AV_Exhaust", 0.072, 0.08, loc=(0, -0.44, 0), mat=M["glow_orange"], parent=r, segs=16)
    _add_fins_y("AV_Fin", 4, -0.34, 0.085, 0.15, 0.22, 0.022, M["black"], r)
    return _export_p2("proj_air_volley_missile"), bp._render_prop_thumb("proj_air_volley_missile")

def build_prop_target_flare():
    tc.clear_scene(); M = _p2_mats(); r = tc.make_empty("prop_target_flare", (0, 0, 0))
    tc.add_cyl("Flare_Spike", 0.055, 0.58, loc=(0, 0, 0.29), mat=M["red"], parent=r, segs=16, radius2=0.075)
    tc.add_cyl("Flare_Base", 0.18, 0.06, loc=(0, 0, 0.03), mat=M["gunmetal"], parent=r, segs=16)
    tc.add_cyl("Flare_Band", 0.078, 0.08, loc=(0, 0, 0.42), mat=M["white"], parent=r, segs=16)
    tc.add_sphere("Flare_Tip", 0.095, loc=(0, 0, 0.62), mat=M["glow_red"], parent=r)
    return _export_p2("prop_target_flare"), bp._render_prop_thumb("prop_target_flare")


def build_all_phase2():
    jobs = [
        build_proj_standard_shell, build_proj_ap_slug, build_proj_shrapnel_cluster,
        build_proj_thermite_canister, build_proj_breacher_heavy, build_proj_ricochet_disc,
        build_pickup_special_ammo, build_pickup_repair_kit, build_pickup_ultra_cell,
        build_prop_dynamite_bundle, build_prop_revolver_cylinder_slug,
        build_prop_napalm_canister, build_prop_fire_mine,
        build_prop_shuriken_giant, build_prop_smoke_bomb,
        build_prop_emp_mine, build_prop_rail_lance,
        build_prop_mortar_shell, build_prop_nuke_warhead,
        build_prop_rad_zone_beaker, build_prop_boomerang_disc,
        build_prop_battering_ram_fist, build_prop_acid_glob_pod,
        build_proj_air_volley_missile, build_prop_target_flare,
    ]
    stats, thumbs = [], []
    for fn in jobs:
        st, th = fn()
        stats.append(st)
        thumbs.append(th)

    s1 = bp._stitch_grid(thumbs[:9], cols=3, out_name="p2_sheet_1.png", tile_sz=384)
    s2 = bp._stitch_grid(thumbs[9:18], cols=3, out_name="p2_sheet_2.png", tile_sz=384)
    s3 = bp._stitch_grid(thumbs[18:], cols=4, out_name="p2_sheet_3.png", tile_sz=384)
    return {"assets": stats, "sheets": [s1, s2, s3]}
