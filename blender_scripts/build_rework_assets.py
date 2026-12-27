"""
High-Action Super & Ultra Rework — 12 New Blender 5.3.1 .GLB Models.
Exports into:
  C:\\Users\\ialex\\.gemini\\antigravity\\scratch\\tank_game_3d\\assets\\projectiles\\
Matches exact 70/30 stylized-realistic beveled art style:
  - Clean solid colors + crisp PBR maps, light bevels, zero muddy noise
  - Projectiles face +Y forward in Blender -> -Z forward in Godot 4
  - Grounded props sit at Z = 0.0 (bottom-center origin)
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import tank_common as tc
import build_props as bp
import build_phase2_assets as bp2


def _add_crescent_blade(name, outer_r, inner_r, arc_deg, thickness, segs, mat, parent):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    tc.link_obj(obj, "Tank")
    bm = bmesh.new()
    half_rad = math.radians(arc_deg * 0.5)
    top_outer, top_inner, bot_outer, bot_inner = [], [], [], []
    for i in range(segs + 1):
        u = i / float(segs)
        ang = -half_rad + u * 2.0 * half_rad
        # Taper thickness and width cleanly at both tips
        taper = math.sin(u * math.pi)
        ro = outer_r
        ri = inner_r + (outer_r - inner_r) * (1.0 - taper) * 0.78
        hz = max(0.008, thickness * 0.5 * (0.25 + 0.75 * taper))
        cx, sy = math.sin(ang), math.cos(ang)
        top_outer.append(bm.verts.new((cx * ro, sy * ro, hz * 0.35)))
        bot_outer.append(bm.verts.new((cx * ro, sy * ro, -hz * 0.35)))
        top_inner.append(bm.verts.new((cx * ri, sy * ri, hz)))
        bot_inner.append(bm.verts.new((cx * ri, sy * ri, -hz)))
    for i in range(segs):
        bm.faces.new((top_inner[i], top_outer[i], top_outer[i + 1], top_inner[i + 1]))
        bm.faces.new((bot_outer[i], bot_inner[i], bot_inner[i + 1], bot_outer[i + 1]))
        bm.faces.new((top_outer[i], bot_outer[i], bot_outer[i + 1], top_outer[i + 1]))
        bm.faces.new((bot_inner[i], top_inner[i], top_inner[i + 1], bot_inner[i + 1]))
    bm.faces.new((bot_inner[0], bot_outer[0], top_outer[0], top_inner[0]))
    bm.faces.new((top_inner[-1], top_outer[-1], bot_outer[-1], bot_inner[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    if parent is not None:
        tc.parent_local(obj, parent)
    return obj


def _add_torus(name, major_r, minor_r, loc=(0, 0, 0), rot=(0, 0, 0), maj_segs=28, min_segs=10, mat=None, parent=None):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_r, minor_radius=minor_r,
        major_segments=maj_segs, minor_segments=min_segs,
        location=loc, rotation=rot,
    )
    obj = bpy.context.active_object
    obj.name = name
    tc.link_obj(obj, "Tank")
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        tc.parent_local(obj, parent)
    return obj


def _add_ico(name, radius, subdiv=1, loc=(0, 0, 0), mat=None, parent=None):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdiv, radius=radius, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    tc.link_obj(obj, "Tank")
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        tc.parent_local(obj, parent)
    return obj


# ---------------------------------------------------------------------------
# 1. brass_shell_casing
# ---------------------------------------------------------------------------
def build_brass_shell_casing():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("brass_shell_casing", (0, 0, 0))
    tc.add_cyl_y("BC_Body", 0.068, 0.24, loc=(0, 0, 0), mat=M["brass"], parent=r, segs=18, bevel=0.006)
    tc.add_cyl_y("BC_Rim", 0.082, 0.032, loc=(0, -0.115, 0), mat=M["brass"], parent=r, segs=18, bevel=0.005)
    tc.add_cyl_y("BC_Primer", 0.028, 0.016, loc=(0, -0.132, 0), mat=M["copper"], parent=r, segs=12)
    tc.add_cyl_y("BC_Hollow", 0.052, 0.03, loc=(0, 0.115, 0), mat=M["gunmetal"], parent=r, segs=14)
    return bp2._export_p2("brass_shell_casing"), bp._render_prop_thumb("brass_shell_casing")


# ---------------------------------------------------------------------------
# 2. golden_revolver_slug
# ---------------------------------------------------------------------------
def build_golden_revolver_slug():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("golden_revolver_slug", (0, 0, 0))
    tc.add_cyl_y("GS_Rim", 0.165, 0.05, loc=(0, -0.26, 0), mat=M["brass"], parent=r, segs=22, bevel=0.008)
    tc.add_cyl_y("GS_Case", 0.145, 0.34, loc=(0, -0.07, 0), mat=M["brass"], parent=r, segs=22, bevel=0.012)
    tc.add_cyl_y("GS_GlowBand", 0.156, 0.085, loc=(0, 0.07, 0), mat=M["glow_gold"], parent=r, segs=22, bevel=0.006)
    tc.add_cyl_y("GS_Tip", 0.142, 0.30, loc=(0, 0.25, 0), radius2=0.045, mat=M["glow_gold"], parent=r, segs=22, bevel=0.010)
    return bp2._export_p2("golden_revolver_slug"), bp._render_prop_thumb("golden_revolver_slug")


# ---------------------------------------------------------------------------
# 3. fire_tornado_core
# ---------------------------------------------------------------------------
def build_fire_tornado_core():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("fire_tornado_core", (0, 0, 0))
    m_org = tc.make_emissive_mat("RW_FireOrg", (0.98, 0.30, 0.03), strength=1.25, base_rgb=(0.94, 0.26, 0.02), roughness=0.32)
    m_deep = tc.make_emissive_mat("RW_FireDeep", (0.85, 0.12, 0.02), strength=0.95, base_rgb=(0.78, 0.10, 0.02), roughness=0.36)
    m_yel = tc.make_emissive_mat("RW_FireYel", (1.0, 0.68, 0.08), strength=1.35, base_rgb=(0.98, 0.62, 0.05), roughness=0.30)
    layers = [
        (0.24, 0.42, 0.10, m_deep),
        (0.56, 0.62, 0.12, m_org),
        (0.92, 0.84, 0.14, m_yel),
        (1.30, 1.06, 0.15, m_deep),
        (1.70, 1.24, 0.16, m_org),
        (2.08, 1.38, 0.14, m_yel),
    ]
    for i, (z, rad, thick, mt) in enumerate(layers):
        _add_torus(f"FT_Ring_{i}", rad, thick, loc=(0, 0, z),
                   rot=(math.radians(6 if i % 2 == 0 else -6), math.radians(5), i * 0.6),
                   maj_segs=24, min_segs=8, mat=mt, parent=r)
    tc.add_cyl("FT_Core", 0.28, 2.0, loc=(0, 0, 1.02), radius2=0.82, mat=m_org, parent=r, segs=18)
    for i in range(4):
        ang = i * math.pi * 0.5
        tc.add_box(f"FT_Fin_{i}", (0.14, 0.42, 1.85),
                   loc=(math.cos(ang) * 0.72, math.sin(ang) * 0.72, 1.08),
                   rot=(math.radians(16), math.radians(-12), ang + 0.55),
                   mat=m_deep, parent=r, bevel=0.02)
    return bp2._export_p2("fire_tornado_core"), bp._render_prop_thumb("fire_tornado_core")


# ---------------------------------------------------------------------------
# 4. ram_shock_plow (+Y forward)
# ---------------------------------------------------------------------------
def build_ram_shock_plow():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("ram_shock_plow", (0, 0, 0))
    # Armored wedge frame + glowing chevron bars
    tc.add_box("RP_Center", (1.28, 0.28, 0.62), loc=(0, 0.18, 0.34), rot=(math.radians(18), 0, 0), mat=M["gunmetal"], parent=r, bevel=0.03)
    for sx in (-1, 1):
        tc.add_box(f"RP_Wing_{sx}", (0.64, 0.24, 0.58),
                   loc=(sx * 0.80, 0.02, 0.34),
                   rot=(math.radians(16), 0, math.radians(-sx * 28)),
                   mat=M["yellow"], parent=r, bevel=0.026)
        tc.add_box(f"RP_Strut_{sx}", (0.14, 0.56, 0.14), loc=(sx * 0.58, -0.18, 0.32), mat=M["tungsten"], parent=r, bevel=0.015)
        tc.add_box(f"RP_GlowChev_{sx}", (0.62, 0.06, 0.14),
                   loc=(sx * 0.32, 0.32, 0.38),
                   rot=(math.radians(18), math.radians(-sx * 18), math.radians(-sx * 16)),
                   mat=M["glow_gold"], parent=r, bevel=0.01)
    tc.add_box("RP_HazBar", (1.26, 0.06, 0.16), loc=(0, 0.27, 0.16), rot=(math.radians(18), 0, 0), mat=M["hazard"], parent=r, bevel=0.008)
    for i in range(5):
        tx = -0.68 + i * 0.34
        tc.add_box(f"RP_Tooth_{i}", (0.12, 0.24, 0.12), loc=(tx, 0.32, 0.10), mat=M["chrome"], parent=r, bevel=0.012)
    return bp2._export_p2("ram_shock_plow"), bp._render_prop_thumb("ram_shock_plow")


# ---------------------------------------------------------------------------
# 5. katana_arc_mesh (+Y forward sweeping crescent blade)
# ---------------------------------------------------------------------------
def build_katana_arc_mesh():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("katana_arc_mesh", (0, 0, 0))
    m_outer = tc.make_emissive_mat("RW_SlashOuter", (0.58, 0.18, 0.96), strength=1.25, base_rgb=(0.48, 0.14, 0.86), roughness=0.22)
    m_core = tc.make_emissive_mat("RW_SlashCore", (0.94, 0.82, 1.0), strength=2.2, base_rgb=(0.92, 0.80, 1.0), roughness=0.14)
    _add_crescent_blade("KA_Outer", 1.85, 1.12, 142, 0.13, 24, m_outer, r)
    _add_crescent_blade("KA_Core", 1.88, 1.56, 128, 0.08, 24, m_core, r)
    return bp2._export_p2("katana_arc_mesh"), bp._render_prop_thumb("katana_arc_mesh")


# ---------------------------------------------------------------------------
# 6. lightning_orb_core
# ---------------------------------------------------------------------------
def build_lightning_orb_core():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("lightning_orb_core", (0, 0, 0))
    _add_ico("LO_Core", 0.44, subdiv=2, loc=(0, 0, 0), mat=M["glow_cyan"], parent=r)
    _add_torus("LO_RingA", 0.62, 0.055, loc=(0, 0, 0), rot=(math.radians(52), math.radians(20), 0), maj_segs=28, min_segs=10, mat=M["chrome"], parent=r)
    _add_torus("LO_RingB", 0.72, 0.048, loc=(0, 0, 0), rot=(math.radians(-46), math.radians(64), 0), maj_segs=28, min_segs=10, mat=M["tungsten"], parent=r)
    for i in range(4):
        a = i * math.pi * 0.5
        _add_ico(f"LO_Node_{i}", 0.09, subdiv=1, loc=(math.cos(a) * 0.64, math.sin(a) * 0.64, 0), mat=M["glow_cyan"], parent=r)
    return bp2._export_p2("lightning_orb_core"), bp._render_prop_thumb("lightning_orb_core")


# ---------------------------------------------------------------------------
# 7. sawblade_cyclone_disc
# ---------------------------------------------------------------------------
def build_sawblade_cyclone_disc():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("sawblade_cyclone_disc", (0, 0, 0))
    m_ring = tc.make_emissive_mat("RW_SawOrg", (1.0, 0.42, 0.06), strength=1.2, base_rgb=(0.95, 0.36, 0.04))
    m_tooth = tc.make_emissive_mat("RW_SawGold", (1.0, 0.72, 0.12), strength=0.85, base_rgb=(0.96, 0.66, 0.10))
    tc.add_cyl("SB_Disc", 0.56, 0.075, loc=(0, 0, 0), mat=M["chrome"], parent=r, segs=24, bevel=0.012)
    tc.add_cyl("SB_Ring", 0.42, 0.09, loc=(0, 0, 0), mat=m_ring, parent=r, segs=24, bevel=0.01)
    tc.add_cyl("SB_Hub", 0.19, 0.14, loc=(0, 0, 0), mat=M["gunmetal"], parent=r, segs=18, bevel=0.015)
    for i in range(12):
        ang = i * (2.0 * math.pi / 12.0)
        cx, cy = math.cos(ang) * 0.53, math.sin(ang) * 0.53
        tc.add_box(f"SB_Tooth_{i}", (0.24, 0.12, 0.055), loc=(cx, cy, 0),
                   rot=(0, 0, ang + 0.52), mat=m_tooth, parent=r, bevel=0.008)
    return bp2._export_p2("sawblade_cyclone_disc"), bp._render_prop_thumb("sawblade_cyclone_disc")


# ---------------------------------------------------------------------------
# 8. cluster_mortar_shell
# ---------------------------------------------------------------------------
def build_cluster_mortar_shell():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("cluster_mortar_shell", (0, 0, 0))
    tc.add_cyl_y("CM_Core", 0.18, 0.46, loc=(0, 0, 0), mat=M["olive"], parent=r, segs=20, bevel=0.018)
    tc.add_cyl_y("CM_Haz", 0.195, 0.12, loc=(0, 0.02, 0), mat=M["hazard"], parent=r, segs=20, bevel=0.006)
    tc.add_cyl_y("CM_Nose", 0.185, 0.22, loc=(0, 0.30, 0), radius2=0.055, mat=M["red"], parent=r, segs=20, bevel=0.01)
    # Hinged split petal panels hinting at mid-air burst
    for i in range(4):
        ang = i * math.pi * 0.5
        tc.add_box(f"CM_Petal_{i}", (0.05, 0.26, 0.18),
                   loc=(math.cos(ang) * 0.22, 0.12, math.sin(ang) * 0.22),
                   rot=(0, ang, math.radians(-18)), mat=M["gunmetal"], parent=r, bevel=0.008)
    bp2._add_fins_y("CM_Fin", 4, -0.30, 0.14, 0.14, 0.18, 0.024, M["tungsten"], r)
    return bp2._export_p2("cluster_mortar_shell"), bp._render_prop_thumb("cluster_mortar_shell")


# ---------------------------------------------------------------------------
# 9. micro_grenade_frag
# ---------------------------------------------------------------------------
def build_micro_grenade_frag():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("micro_grenade_frag", (0, 0, 0))
    tc.add_sphere("MG_Body", 0.20, loc=(0, 0, 0.22), scale=(1.0, 1.0, 1.12), mat=M["yellow"], parent=r, segs=18, rings=12)
    tc.add_cyl("MG_Band", 0.215, 0.10, loc=(0, 0, 0.22), mat=M["red"], parent=r, segs=18, bevel=0.006)
    tc.add_cyl("MG_Fuse", 0.075, 0.12, loc=(0, 0, 0.45), mat=M["gunmetal"], parent=r, segs=14, bevel=0.008)
    tc.add_cyl("MG_Glow", 0.055, 0.04, loc=(0, 0, 0.52), mat=M["glow_red"], parent=r, segs=12)
    return bp2._export_p2("micro_grenade_frag"), bp._render_prop_thumb("micro_grenade_frag")


# ---------------------------------------------------------------------------
# 10. mini_nuke_warhead
# ---------------------------------------------------------------------------
def build_mini_nuke_warhead():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("mini_nuke_warhead", (0, 0, 0))
    tc.add_sphere("MN_Belly", 0.32, loc=(0, 0.04, 0), scale=(1.0, 1.48, 1.0), mat=M["olive"], parent=r, segs=24, rings=14)
    tc.add_cyl_y("MN_GlowA", 0.325, 0.09, loc=(0, 0.12, 0), mat=M["glow_green"], parent=r, segs=24, bevel=0.006)
    tc.add_cyl_y("MN_GlowB", 0.305, 0.08, loc=(0, -0.10, 0), mat=M["glow_green"], parent=r, segs=24, bevel=0.006)
    tc.add_cyl_y("MN_Collar", 0.24, 0.11, loc=(0, 0.36, 0), mat=M["hazard"], parent=r, segs=22, bevel=0.008)
    tc.add_cyl_y("MN_Tip", 0.12, 0.14, loc=(0, 0.46, 0), radius2=0.04, mat=M["gunmetal"], parent=r, segs=18, bevel=0.008)
    bp2._add_fins_y("MN_Fin", 4, -0.34, 0.16, 0.22, 0.28, 0.032, M["yellow"], r)
    return bp2._export_p2("mini_nuke_warhead"), bp._render_prop_thumb("mini_nuke_warhead")


# ---------------------------------------------------------------------------
# 11. mushroom_cloud_stylized (bottom-center Z = 0)
# ---------------------------------------------------------------------------
def build_mushroom_cloud_stylized():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("mushroom_cloud_stylized", (0, 0, 0))
    m_org = tc.make_emissive_mat("RW_NukeOrg", (0.94, 0.28, 0.04), strength=0.90, base_rgb=(0.90, 0.24, 0.03), roughness=0.45)
    m_cream = tc.make_emissive_mat("RW_NukeCream", (1.0, 0.78, 0.24), strength=1.10, base_rgb=(0.96, 0.72, 0.20), roughness=0.42)
    m_green = tc.make_emissive_mat("RW_NukeGreen", (0.34, 0.92, 0.14), strength=1.35, base_rgb=(0.30, 0.88, 0.12), roughness=0.32)
    m_base = tc.make_paint_mat("RW_NukeSmoke", (0.82, 0.78, 0.68), metallic=0.0, roughness=0.82, grime=0.06, seed=555, panel_lines=False)
    _add_torus("MC_BaseRing", 1.25, 0.20, loc=(0, 0, 0.20), maj_segs=28, min_segs=10, mat=m_base, parent=r)
    tc.add_cyl("MC_Stem", 0.64, 1.85, loc=(0, 0, 1.00), radius2=0.38, mat=m_org, parent=r, segs=20, bevel=0.04)
    _add_torus("MC_StemRing", 0.66, 0.13, loc=(0, 0, 1.48), maj_segs=24, min_segs=8, mat=m_green, parent=r)
    tc.add_sphere("MC_Cap", 1.28, loc=(0, 0, 2.28), scale=(1.22, 1.22, 0.62), mat=m_org, parent=r, segs=24, rings=14)
    tc.add_sphere("MC_CapTop", 0.94, loc=(0, 0, 2.66), scale=(1.06, 1.06, 0.56), mat=m_cream, parent=r, segs=20, rings=12)
    return bp2._export_p2("mushroom_cloud_stylized"), bp._render_prop_thumb("mushroom_cloud_stylized")


# ---------------------------------------------------------------------------
# 12. acid_canister_bio (grounded Z = 0)
# ---------------------------------------------------------------------------
def build_acid_canister_bio():
    tc.clear_scene(); M = bp2._p2_mats(); r = tc.make_empty("acid_canister_bio", (0, 0, 0))
    tc.add_cyl("AC_BotCap", 0.24, 0.12, loc=(0, 0, 0.06), mat=M["gunmetal"], parent=r, segs=20, bevel=0.015)
    tc.add_cyl("AC_Acid", 0.18, 0.44, loc=(0, 0, 0.34), mat=M["glow_green"], parent=r, segs=20)
    tc.add_cyl("AC_Glass", 0.215, 0.46, loc=(0, 0, 0.34), mat=M["glass"], parent=r, segs=20)
    tc.add_cyl("AC_Haz", 0.23, 0.09, loc=(0, 0, 0.34), mat=M["hazard"], parent=r, segs=20, bevel=0.005)
    tc.add_cyl("AC_TopCap", 0.24, 0.12, loc=(0, 0, 0.62), mat=M["gunmetal"], parent=r, segs=20, bevel=0.015)
    for i in range(4):
        a = i * math.pi * 0.5
        tc.add_cyl(f"AC_Rib_{i}", 0.022, 0.56, loc=(math.cos(a) * 0.232, math.sin(a) * 0.232, 0.34), mat=M["chrome"], parent=r, segs=8)
    tc.add_cyl("AC_Nozzle", 0.08, 0.08, loc=(0, 0, 0.72), mat=M["red"], parent=r, segs=14, bevel=0.006)
    return bp2._export_p2("acid_canister_bio"), bp._render_prop_thumb("acid_canister_bio")


def build_all_rework_assets():
    jobs = [
        build_brass_shell_casing,
        build_golden_revolver_slug,
        build_fire_tornado_core,
        build_ram_shock_plow,
        build_katana_arc_mesh,
        build_lightning_orb_core,
        build_sawblade_cyclone_disc,
        build_cluster_mortar_shell,
        build_micro_grenade_frag,
        build_mini_nuke_warhead,
        build_mushroom_cloud_stylized,
        build_acid_canister_bio,
    ]
    stats, thumbs = [], []
    for fn in jobs:
        st, th = fn()
        stats.append(st)
        thumbs.append(th)

    s1 = bp._stitch_grid(thumbs[:6], cols=3, out_name="rework_sheet_1.png", tile_sz=384)
    s2 = bp._stitch_grid(thumbs[6:], cols=3, out_name="rework_sheet_2.png", tile_sz=384)
    return {"assets": stats, "sheets": [s1, s2]}
