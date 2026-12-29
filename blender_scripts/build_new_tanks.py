"""
Build 2 brand-new, hyper-detailed real-world-inspired tanks (85/15 realistic-stylized):
  11. TITAN  (Destroyer 12 HP) — T-90M Proryv / Merkava Mk.4M heavy MBT w/ Relikt ERA bricks,
                                 Trophy APS radar panels, glowing crimson Shtora eyes,
                                 rear slat cage armor, external fuel drums, 125mm thermal-shroud barrel.
  12. GEPARD (Infantry 10 HP)  — Flakpanzer Gepard Twin-35mm SPAAG w/ dual external Oerlikon KDA pods,
                                 front parabolic tracking radar dish, spinning rear search radar mast
                                 (node named 'RadarDish' so Godot spins it 360° live!), 7 road wheels/side.

Exports directly into godot_project/assets/tanks/{titan,gepard}.glb
AND renders 2x2 preview turnaround sheets into assets/previews/{titan,gepard}_sheet.png.
"""

import math
import os
import sys
import shutil
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
import tank_common as tc

GODOT_TANKS_DIR = os.path.join(tc.ROOT_DIR, "godot_project", "assets", "tanks")
os.makedirs(GODOT_TANKS_DIR, exist_ok=True)


def _add_rivet_row(name_prefix, pts, radius, mat, parent):
    bm = bmesh.new()
    for p in pts:
        m = Matrix.Translation(p)
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=radius, matrix=m)
    tc.finalize_bmesh(name_prefix, bm, mat=mat, parent=parent, bevel=0.0, smooth=True)


def _add_slat_rack(name, center, width, height, depth, count, bar_thick, mat, parent, rot=(0, 0, 0)):
    """Build a crisp welded metal slat-cage armor grille (horizontal bars + vertical uprights)."""
    bm = bmesh.new()
    xform_root = Matrix.Translation(center) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    for i in range(count):
        zf = -height * 0.5 + (height / max(1, count - 1)) * i
        m = xform_root @ Matrix.Translation((0, 0, zf)) @ Matrix.Diagonal((width, depth, bar_thick, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    for k in (-0.48, -0.16, 0.16, 0.48):
        m = xform_root @ Matrix.Translation((width * k, 0, 0)) @ Matrix.Diagonal((bar_thick * 1.15, depth * 1.35, height + bar_thick, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    tc.finalize_bmesh(name, bm, mat=mat, parent=parent, bevel=0.004, smooth=False)


def _add_smoke_pod(prefix, base_loc, yaw_deg, tubes, mat_body, mat_cap, parent):
    """Build a multi-tube angled smoke grenade launcher bank."""
    bm_t = bmesh.new()
    bm_c = bmesh.new()
    base = Vector(base_loc)
    yaw_m = Matrix.Rotation(math.radians(yaw_deg), 4, 'Z')
    for i in range(tubes):
        row = i // 2
        col = i % 2
        pitch = math.radians(28 + row * 12)
        fan = math.radians((col - 0.5) * 16 + (row - 1) * 8)
        m = (
            Matrix.Translation(base)
            @ yaw_m
            @ Matrix.Translation(((col - 0.5) * 0.10, row * 0.05, row * 0.07))
            @ Matrix.Rotation(fan, 4, 'Z')
            @ Matrix.Rotation(pitch, 4, 'X')
        )
        bmesh.ops.create_cone(bm_t, cap_ends=True, cap_tris=False, segments=10,
                              radius1=0.038, radius2=0.038, depth=0.22, matrix=m)
        mc = m @ Matrix.Translation((0, 0, 0.115))
        bmesh.ops.create_cone(bm_c, cap_ends=True, cap_tris=False, segments=10,
                              radius1=0.041, radius2=0.039, depth=0.025, matrix=mc)
    tc.finalize_bmesh(f"{prefix}_Tubes", bm_t, mat=mat_body, parent=parent, bevel=0.003, smooth=True)
    tc.finalize_bmesh(f"{prefix}_Caps", bm_c, mat=mat_cap, parent=parent, bevel=0.002, smooth=True)


def _copy_export_to_godot(slug):
    src = os.path.join(tc.MODELS_DIR, f"{slug}.glb")
    dst = os.path.join(GODOT_TANKS_DIR, f"{slug}.glb")
    shutil.copy2(src, dst)
    return dst, round(os.path.getsize(dst) / 1024.0, 1)


# ===========================================================================
# 11. TITAN — Heavy MBT (T-90M Proryv / Merkava Mk.4M inspired)
# ===========================================================================

def build_titan(render=True):
    tc.clear_scene()
    m_armor = tc.make_paint_mat("Mat_Titan_Armor", (0.24, 0.27, 0.22), metallic=0.26, roughness=0.48, grime=0.20, seed=111)
    m_era = tc.make_paint_mat("Mat_Titan_ERA", (0.31, 0.34, 0.26), metallic=0.22, roughness=0.52, grime=0.18, seed=112)
    m_dark = tc.make_paint_mat("Mat_Titan_Dark", (0.16, 0.17, 0.16), metallic=0.35, roughness=0.56, grime=0.22, seed=113)
    m_steel = tc.make_metal_mat("Mat_Titan_Steel", (0.27, 0.29, 0.31), metallic=0.86, roughness=0.32, seed=114)
    m_bronze = tc.make_metal_mat("Mat_Titan_Bronze", (0.64, 0.49, 0.24), metallic=0.84, roughness=0.34, seed=115)
    m_rubber = tc.make_rubber_mat("Mat_Titan_Rubber", (0.11, 0.11, 0.12), roughness=0.84)
    m_track = tc.make_rubber_mat("Mat_Titan_Track", (0.13, 0.12, 0.11), roughness=0.86)
    m_shtora = tc.make_emissive_mat("Mat_Titan_ShtoraRed", (0.95, 0.05, 0.03), strength=3.8)
    m_aps_cyan = tc.make_emissive_mat("Mat_Titan_APSCyan", (0.18, 0.88, 1.0), strength=4.2)
    m_lamp = tc.make_emissive_mat("Mat_Titan_Lamp", (1.0, 0.94, 0.78), strength=3.4)
    m_hazard = tc.make_image_mat("Mat_Titan_Hazard", tc.get_hazard_stripe_tex(freq=7.0), metallic=0.15, roughness=0.50)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # 6 dual steel road wheels per side + chunky grouser tracks
    for side, sx in (("L", -0.94), ("R", 0.94)):
        tc.build_track_side(f"Hull_Track_{side}", sx, -1.66, 1.62,
                            track_width=0.40, track_height=0.52, n_road_wheels=6,
                            wheel_mat=m_dark, hub_mat=m_bronze, track_mat=m_track,
                            parent=hull, front_raise=0.17, rear_raise=0.19, n_links=46)

    # Low wide heavily sloped MBT hull chassis
    hull_pts = [
        (-1.66, 0.30), (-1.70, 0.82), (0.86, 0.82),
        (1.78, 0.44), (1.58, 0.24), (-1.42, 0.24),
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.50, mat=m_armor, parent=hull, bevel=0.028)

    # Glacis reactive armor (Relikt wedge bricks) across front slope
    bm_gl = bmesh.new()
    for row in range(2):
        for col in range(5):
            bx = -0.56 + col * 0.28
            by = 1.08 + row * 0.31
            bz = 0.77 - row * 0.13
            m = (Matrix.Translation((bx, by, bz))
                 @ Matrix.Rotation(math.radians(-22), 4, 'X')
                 @ Matrix.Diagonal((0.25, 0.27, 0.085, 1.0)))
            bmesh.ops.create_cube(bm_gl, size=1.0, matrix=m)
    tc.finalize_bmesh("Hull_GlacisERA", bm_gl, mat=m_era, parent=hull, bevel=0.012, smooth=False)

    # Lower glacis dozer-like applique plate + hazard stripe edge trim + tow hooks
    tc.add_box("Hull_LowerGlacisPlate", (1.44, 0.08, 0.24), loc=(0, 1.72, 0.36),
               rot=(math.radians(38), 0, 0), mat=m_steel, parent=hull, bevel=0.014)
    tc.add_box("Hull_FrontTrim", (1.48, 0.05, 0.055), loc=(0, 1.77, 0.47),
               mat=m_hazard, parent=hull, bevel=0.008)
    for side, sx in (("L", -1.0), ("R", 1.0)):
        tc.add_tow_hook(f"Hull_TowF_{side}", (sx * 0.56, 1.70, 0.34), m_steel, parent=hull, facing=1.0)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sx * 0.56, -1.72, 0.44), m_steel, parent=hull, facing=-1.0)
        # Armored rubber side skirts + 6 heavy Relikt ERA side bricks per flank
        tc.add_box(f"Hull_Fender_{side}", (0.44, 3.24, 0.075), loc=(sx * 0.94, -0.02, 0.72),
                   mat=m_armor, parent=hull, bevel=0.018)
        tc.add_box(f"Hull_Skirt_{side}", (0.075, 2.86, 0.36), loc=(sx * 1.15, -0.02, 0.53),
                   mat=m_rubber, parent=hull, bevel=0.014)
        bm_se = bmesh.new()
        for k in range(6):
            by = -1.10 + k * 0.46
            m = Matrix.Translation((sx * 1.21, by, 0.58)) @ Matrix.Diagonal((0.085, 0.40, 0.26, 1.0))
            bmesh.ops.create_cube(bm_se, size=1.0, matrix=m)
        tc.finalize_bmesh(f"Hull_SideERA_{side}", bm_se, mat=m_era, parent=hull, bevel=0.014, smooth=False)
        # Front mudflap & armored headlight box
        tc.add_box(f"Hull_Mudflap_{side}", (0.44, 0.24, 0.06), loc=(sx * 0.94, 1.62, 0.62),
                   rot=(math.radians(-38), 0, 0), mat=m_dark, parent=hull, bevel=0.012)
        tc.add_headlight(f"Hull_Lamp_{side}", (sx * 0.88, 1.54, 0.78), m_dark, m_lamp, parent=hull, scale=1.0)
        # Rear slat cage flank wraps
        _add_slat_rack(f"Hull_SlatSide_{side}", (sx * 1.18, -1.46, 0.66), 0.50, 0.34, 0.025, 4, 0.022,
                       m_steel, hull, rot=(0, 0, math.pi * 0.5))

    # Driver hatch + triple periscope strip
    tc.add_box("Hull_DriverHatch", (0.46, 0.34, 0.07), loc=(0.0, 0.82, 0.85), mat=m_dark, parent=hull, bevel=0.012)
    for k in (-0.14, 0.0, 0.14):
        tc.add_box(f"Hull_Peri_{k:.2f}", (0.09, 0.08, 0.06), loc=(k, 0.96, 0.87), mat=m_aps_cyan, parent=hull, bevel=0.006)

    # Rear engine deck louvers + twin armored fuel drums + rear slat cage
    tc.add_vent_grille("Hull_EngineLouver_L", (0.62, 0.68, 0.05), (-0.36, -1.16, 0.84),
                       frame_mat=m_dark, slat_mat=m_steel, slats=8, parent=hull)
    tc.add_vent_grille("Hull_EngineLouver_R", (0.62, 0.68, 0.05), (0.36, -1.16, 0.84),
                       frame_mat=m_dark, slat_mat=m_steel, slats=8, parent=hull)
    for side, sx in (("L", -0.44), ("R", 0.44)):
        tc.add_cyl_x(f"Hull_FuelDrum_{side}", 0.165, 0.68, loc=(sx, -1.66, 0.86),
                     mat=m_era, parent=hull, segs=18, bevel=0.014)
        for bx in (-0.22, 0.22):
            tc.add_cyl_x(f"Hull_FuelBand_{side}_{bx:.2f}", 0.174, 0.04, loc=(sx + bx, -1.66, 0.86),
                         mat=m_bronze, parent=hull, segs=18)
            tc.add_box(f"Hull_FuelBracket_{side}_{bx:.2f}", (0.04, 0.22, 0.14), loc=(sx + bx, -1.60, 0.78),
                       mat=m_dark, parent=hull, bevel=0.005)
    _add_slat_rack("Hull_RearSlat", (0, -1.76, 0.56), 1.54, 0.34, 0.025, 4, 0.022, m_steel, hull)

    # Rivet strips along hull fenders
    rivets = []
    for sx in (-1.10, 1.10):
        for k in range(8):
            rivets.append((sx, -1.32 + k * 0.38, 0.76))
    _add_rivet_row("Hull_Rivets", rivets, 0.020, m_bronze, hull)

    tc.make_empty("VFX_Track_L", (-0.94, -1.42, 0.08), parent=hull)
    tc.make_empty("VFX_Track_R", (0.94, -1.42, 0.08), parent=hull)

    # ---------------- TURRET (Low wide composite wedge + ERA + Trophy APS + Shtora!) ----------------
    turret = tc.make_empty("Turret", (0, 0.06, 0.82), parent=hull)
    tc.add_cyl("Turret_Ring", 0.76, 0.08, loc=(0, 0, 0.04), mat=m_dark, parent=turret, segs=32)

    t_bot = [
        (-0.82, -0.96, 0.06), (0.82, -0.96, 0.06), (1.02, -0.10, 0.06),
        (0.68, 0.86, 0.06), (-0.68, 0.86, 0.06), (-1.02, -0.10, 0.06),
    ]
    t_mid = [
        (-0.84, -0.98, 0.34), (0.84, -0.98, 0.34), (1.04, -0.08, 0.34),
        (0.70, 0.84, 0.34), (-0.70, 0.84, 0.34), (-1.04, -0.08, 0.34),
    ]
    t_top = [
        (-0.68, -0.82, 0.64), (0.68, -0.82, 0.64), (0.78, -0.06, 0.64),
        (0.48, 0.62, 0.64), (-0.48, 0.62, 0.64), (-0.78, -0.06, 0.64),
    ]
    tc.add_lofted_poly("Turret_Body", [t_bot, t_mid, t_top], mat=m_armor, parent=turret, bevel=0.032)

    # Signature angled Relikt wedge cheeks (T-90M Arrowhead!)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_box(f"Turret_CheekERA_{side}", (0.62, 0.14, 0.42),
                   loc=(sgn * 0.56, 0.68, 0.34),
                   rot=(math.radians(-14), 0, math.radians(-sgn * 34)),
                   mat=m_era, parent=turret, bevel=0.022)
        tc.add_box(f"Turret_CheekStrip_{side}", (0.64, 0.16, 0.055),
                   loc=(sgn * 0.56, 0.69, 0.52),
                   rot=(math.radians(-14), 0, math.radians(-sgn * 34)),
                   mat=m_bronze, parent=turret, bevel=0.008)

        # Signature GLOWING CRIMSON SHTORA-1 IR DAZZLER EYES flanking mantlet!
        tc.add_box(f"Turret_ShtoraHousing_{side}", (0.28, 0.22, 0.22),
                   loc=(sgn * 0.46, 0.80, 0.34), mat=m_dark, parent=turret, bevel=0.018)
        tc.add_cyl_y(f"Turret_ShtoraBezel_{side}", 0.088, 0.05,
                     loc=(sgn * 0.46, 0.90, 0.34), mat=m_steel, parent=turret, segs=20, bevel=0.006)
        tc.add_cyl_y(f"Turret_ShtoraEye_{side}", 0.068, 0.03,
                     loc=(sgn * 0.46, 0.92, 0.34), mat=m_shtora, parent=turret, segs=20)
        tc.make_empty(f"VFX_Eye_{side}", (sgn * 0.46, 0.96, 0.34), parent=turret)

        # Trophy APS flat radar panels angled outward on turret cheeks!
        tc.add_box(f"Turret_APS_{side}", (0.14, 0.34, 0.28),
                   loc=(sgn * 0.98, 0.10, 0.40),
                   rot=(0, math.radians(sgn * 14), math.radians(-sgn * 18)),
                   mat=m_dark, parent=turret, bevel=0.016)
        tc.add_box(f"Turret_APSPad_{side}", (0.04, 0.24, 0.18),
                   loc=(sgn * 1.05, 0.11, 0.40),
                   rot=(0, math.radians(sgn * 14), math.radians(-sgn * 18)),
                   mat=m_aps_cyan, parent=turret, bevel=0.006)

        # 6-tube smoke grenade launcher bank
        _add_smoke_pod(f"Turret_Smoke_{side}", (sgn * 0.90, 0.38, 0.42),
                       -sgn * 22.0, 6, m_dark, m_bronze, turret)

    # Rear bustle ammo rack with blast panels + surrounding slat cage
    tc.add_box("Turret_Bustle", (1.28, 0.56, 0.42), loc=(0, -1.16, 0.38),
               mat=m_era, parent=turret, bevel=0.025)
    for k in (-0.34, 0.34):
        tc.add_box(f"Turret_BlastPanel_{k:.2f}", (0.48, 0.38, 0.04),
                   loc=(k, -1.16, 0.60), mat=m_dark, parent=turret, bevel=0.008)
    _add_slat_rack("Turret_BustleSlat", (0, -1.48, 0.36), 1.38, 0.32, 0.025, 4, 0.020, m_steel, turret)

    # Commander CROWS remote weapon station (roof right) + CITV thermal sight (roof left)
    tc.add_cyl("Turret_CmdCupola", 0.26, 0.14, loc=(0.30, -0.22, 0.68), mat=m_dark, parent=turret, segs=20, bevel=0.012)
    tc.add_box("Turret_CROWSBase", (0.20, 0.26, 0.22), loc=(0.32, -0.18, 0.85), mat=m_dark, parent=turret, bevel=0.012)
    tc.add_cyl_y("Turret_CROWSGun", 0.026, 0.56, loc=(0.32, 0.18, 0.89), mat=m_steel, parent=turret, segs=10)
    tc.add_box("Turret_CROWSAmmobox", (0.10, 0.18, 0.12), loc=(0.44, -0.14, 0.86), mat=m_bronze, parent=turret, bevel=0.008)

    tc.add_cyl("Turret_CITVMast", 0.12, 0.24, loc=(-0.38, -0.12, 0.72), mat=m_dark, parent=turret, segs=16)
    tc.add_box("Turret_CITVHead", (0.22, 0.20, 0.18), loc=(-0.38, -0.10, 0.88), mat=m_era, parent=turret, bevel=0.014)
    tc.add_box("Turret_CITVLens", (0.12, 0.04, 0.08), loc=(-0.38, 0.0, 0.88), mat=m_aps_cyan, parent=turret, bevel=0.004)

    # Twin long whip antennas + APS dome node
    for side, sx in (("L", -0.62), ("R", 0.62)):
        tc.add_cyl(f"Turret_AntBase_{side}", 0.036, 0.12, loc=(sx, -1.28, 0.64), mat=m_dark, parent=turret, segs=10)
        tc.add_cyl(f"Turret_Ant_{side}", 0.010, 1.05, loc=(sx, -1.28, 1.18), mat=m_steel, parent=turret, segs=8)
    tc.make_empty("VFX_APS", (0, 0, 0.55), parent=turret)

    # ---------------- BARREL (125mm Smoothbore w/ Thermal Shroud + Bore Evacuator!) ----------------
    barrel = tc.make_empty("Barrel", (0, 0.76, 0.34), parent=turret)
    tc.add_box("Barrel_Mantlet", (0.46, 0.30, 0.34), loc=(0, 0.04, 0.0), mat=m_dark, parent=barrel, bevel=0.025)
    tc.add_cyl_y("Barrel_Root", 0.115, 0.56, loc=(0, 0.42, 0.0), mat=m_steel, parent=barrel, segs=20, bevel=0.008)
    tc.add_cyl_y("Barrel_Shroud1", 0.092, 1.05, loc=(0, 1.12, 0.0), mat=m_armor, parent=barrel, segs=20, bevel=0.006)
    tc.add_cyl_y("Barrel_Evacuator", 0.132, 0.52, loc=(0, 1.54, 0.0), mat=m_era, parent=barrel, segs=24, bevel=0.016)
    for by in (1.30, 1.78):
        tc.add_cyl_y(f"Barrel_Clamp_{by:.2f}", 0.138, 0.038, loc=(0, by, 0.0), mat=m_bronze, parent=barrel, segs=24)
    tc.add_cyl_y("Barrel_TipTube", 0.082, 0.88, loc=(0, 2.22, 0.0), mat=m_steel, parent=barrel, segs=20, bevel=0.006)
    tc.add_cyl_y("Barrel_MuzzleCollar", 0.102, 0.16, loc=(0, 2.66, 0.0), mat=m_dark, parent=barrel, segs=20, bevel=0.008)
    tc.add_box("Barrel_MRS", (0.04, 0.06, 0.12), loc=(0, 2.60, 0.11), mat=m_bronze, parent=barrel, bevel=0.004)
    tc.make_empty("Muzzle", (0, 2.76, 0.0), parent=barrel)

    stats = tc.save_and_export("TITAN")
    dst, g_kb = _copy_export_to_godot("titan")
    stats["godot_glb"] = dst
    stats["godot_kb"] = g_kb
    if render:
        stats["preview"] = tc.render_tank_sheet("TITAN")
    return stats


# ===========================================================================
# 12. GEPARD — Flakpanzer Gepard Twin-35mm SPAAG
# ===========================================================================

def _build_oerlikon_pod(side, sx, mat_armor, mat_dark, mat_steel, mat_brass, mat_glow, parent):
    """Build one external side-mounted 35mm Oerlikon KDA autocannon pod."""
    # Heavy trunnion drum swivel
    tc.add_cyl_x(f"Barrel_Trunnion_{side}", 0.19, 0.24, loc=(sx * 0.88, 0.0, 0.0),
                 mat=mat_dark, parent=parent, segs=20, bevel=0.014)
    # Armored gun housing box + cooling vents
    tc.add_box(f"Barrel_Pod_{side}", (0.28, 0.92, 0.30), loc=(sx * 1.06, 0.16, 0.0),
               mat=mat_armor, parent=parent, bevel=0.022)
    tc.add_box(f"Barrel_Chute_{side}", (0.14, 0.38, 0.12), loc=(sx * 0.98, -0.18, -0.16),
               mat=mat_brass, parent=parent, bevel=0.008)
    # Long fluted 35mm autocannon barrel + cooling jacket + muzzle velocity radar + flash hider!
    tc.add_cyl_y(f"Barrel_Jacket_{side}", 0.078, 0.88, loc=(sx * 1.06, 0.96, 0.02),
                 mat=mat_dark, parent=parent, segs=18, bevel=0.008)
    for k in range(4):
        tc.add_cyl_y(f"Barrel_Fin_{side}_{k}", 0.092, 0.032, loc=(sx * 1.06, 0.70 + k * 0.18, 0.02),
                     mat=mat_steel, parent=parent, segs=18)
    tc.add_cyl_y(f"Barrel_Tube_{side}", 0.054, 1.38, loc=(sx * 1.06, 1.98, 0.02),
                 mat=mat_steel, parent=parent, segs=16, bevel=0.004)
    tc.add_cyl_y(f"Barrel_Brake_{side}", 0.070, 0.22, loc=(sx * 1.06, 2.66, 0.02),
                 mat=mat_dark, parent=parent, segs=16, bevel=0.006)
    tc.add_box(f"Barrel_VelRadar_{side}", (0.06, 0.14, 0.11), loc=(sx * 1.06, 2.50, 0.10),
               mat=mat_glow, parent=parent, bevel=0.006)
    tc.make_empty(f"Muzzle_{side}", (sx * 1.06, 2.78, 0.02), parent=parent)


def _build_parabolic_dish(name, center, width, height, depth, segs, mat_dish, mat_frame, mat_glow, parent, facing_y=1.0):
    """Build a crisp curved parabolic radar dish + tripod feed horn."""
    bm = bmesh.new()
    verts_grid = []
    for iy in range(5):
        v = (iy / 4.0) * 2.0 - 1.0
        row = []
        for ix in range(segs):
            u = (ix / float(segs - 1)) * 2.0 - 1.0
            x = u * width * 0.5
            z = v * height * 0.5
            y = -facing_y * (depth * (1.0 - (u * u * 0.72 + v * v * 0.28)))
            row.append(bm.verts.new((center[0] + x, center[1] + y, center[2] + z)))
        verts_grid.append(row)
    for iy in range(4):
        for ix in range(segs - 1):
            bm.faces.new([verts_grid[iy][ix], verts_grid[iy][ix + 1],
                          verts_grid[iy + 1][ix + 1], verts_grid[iy + 1][ix]])
    # Solidify slightly so dish reads from both front and rear projector angles
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.042)
    tc.finalize_bmesh(name, bm, mat=mat_dish, parent=parent, bevel=0.004, smooth=True)
    # Center feed horn bar
    tc.add_box(f"{name}_HornArm", (0.06, depth * 1.45, 0.06),
               loc=(center[0], center[1] + facing_y * depth * 0.55, center[2]),
               mat=mat_frame, parent=parent, bevel=0.005)
    tc.add_box(f"{name}_HornGlow", (width * 0.22, 0.07, 0.09),
               loc=(center[0], center[1] + facing_y * depth * 1.15, center[2]),
               mat=mat_glow, parent=parent, bevel=0.006)


def build_gepard(render=True):
    tc.clear_scene()
    m_slate = tc.make_paint_mat("Mat_Gep_Slate", (0.28, 0.34, 0.37), metallic=0.24, roughness=0.46, grime=0.18, seed=121)
    m_dark = tc.make_paint_mat("Mat_Gep_Dark", (0.15, 0.18, 0.21), metallic=0.35, roughness=0.52, grime=0.20, seed=122)
    m_light = tc.make_paint_mat("Mat_Gep_Light", (0.48, 0.53, 0.56), metallic=0.20, roughness=0.50, grime=0.14, seed=123)
    m_steel = tc.make_metal_mat("Mat_Gep_Steel", (0.31, 0.34, 0.38), metallic=0.86, roughness=0.30, seed=124)
    m_brass = tc.make_metal_mat("Mat_Gep_Brass", (0.72, 0.56, 0.24), metallic=0.85, roughness=0.34, seed=125)
    m_track = tc.make_rubber_mat("Mat_Gep_Track", (0.13, 0.13, 0.14), roughness=0.86)
    m_cyan = tc.make_emissive_mat("Mat_Gep_RadarCyan", (0.14, 0.88, 1.0), strength=5.0)
    m_amber = tc.make_emissive_mat("Mat_Gep_Amber", (1.0, 0.68, 0.12), strength=5.5)
    m_lamp = tc.make_emissive_mat("Mat_Gep_Lamp", (1.0, 0.96, 0.84), strength=3.2)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # 7 smaller Leopard-1 road wheels per side (authentic Gepard undercarriage!)
    for side, sx in (("L", -0.92), ("R", 0.92)):
        tc.build_track_side(f"Hull_Track_{side}", sx, -1.68, 1.62,
                            track_width=0.36, track_height=0.48, n_road_wheels=7,
                            wheel_mat=m_dark, hub_mat=m_light, track_mat=m_track,
                            parent=hull, front_raise=0.16, rear_raise=0.18, n_links=46)

    # Sleek Leopard-1 sloped armored hull
    hull_pts = [
        (-1.68, 0.28), (-1.72, 0.78), (0.76, 0.78),
        (1.74, 0.44), (1.56, 0.24), (-1.46, 0.24),
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.48, mat=m_slate, parent=hull, bevel=0.028)

    # Side skirts w/ vertical panel seams + armored fenders + headlights + rear exhaust vents
    for side, sx in (("L", -1.0), ("R", 1.0)):
        tc.add_box(f"Hull_Fender_{side}", (0.42, 3.26, 0.065), loc=(sx * 0.92, -0.02, 0.70),
                   mat=m_slate, parent=hull, bevel=0.016)
        tc.add_box(f"Hull_Skirt_{side}", (0.06, 2.98, 0.28), loc=(sx * 1.13, -0.02, 0.54),
                   mat=m_light, parent=hull, bevel=0.012)
        for k in range(5):
            tc.add_box(f"Hull_SkirtRib_{side}_{k}", (0.02, 0.04, 0.26), loc=(sx * 1.165, -1.12 + k * 0.56, 0.54),
                       mat=m_dark, parent=hull, bevel=0.004)
        tc.add_headlight(f"Hull_Lamp_{side}", (sx * 0.86, 1.54, 0.76), m_dark, m_lamp, parent=hull, scale=0.95)
        tc.add_tow_hook(f"Hull_TowF_{side}", (sx * 0.54, 1.66, 0.34), m_steel, parent=hull, facing=1.0)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sx * 0.54, -1.72, 0.44), m_steel, parent=hull, facing=-1.0)
        tc.add_vent_grille(f"Hull_SideExhaust_{side}", (0.08, 0.74, 0.20), (sx * 0.78, -1.08, 0.70),
                           frame_mat=m_dark, slat_mat=m_steel, slats=6, parent=hull)

    # Rear engine deck grilles + auxiliary APU hump + amber strobe pole
    tc.add_vent_grille("Hull_DeckGrille_L", (0.58, 0.72, 0.045), (-0.34, -1.18, 0.80),
                       frame_mat=m_dark, slat_mat=m_steel, slats=8, parent=hull)
    tc.add_vent_grille("Hull_DeckGrille_R", (0.58, 0.72, 0.045), (0.34, -1.18, 0.80),
                       frame_mat=m_dark, slat_mat=m_steel, slats=8, parent=hull)
    tc.add_box("Hull_APU", (0.48, 0.38, 0.14), loc=(-0.44, 0.90, 0.80), mat=m_dark, parent=hull, bevel=0.014)
    tc.add_cyl("Hull_BeaconPole", 0.022, 0.54, loc=(-0.64, -1.56, 1.04), mat=m_steel, parent=hull, segs=10)
    tc.add_cyl("Hull_BeaconLens", 0.055, 0.11, loc=(-0.64, -1.56, 1.32), mat=m_amber, parent=hull, segs=16)

    tc.make_empty("VFX_Track_L", (-0.92, -1.42, 0.08), parent=hull)
    tc.make_empty("VFX_Track_R", (0.92, -1.42, 0.08), parent=hull)

    # ---------------- TURRET (Wide sleek SPAAG turret w/ twin external cannons & 2 radar dishes!) ----------------
    turret = tc.make_empty("Turret", (0, 0.08, 0.78), parent=hull)
    tc.add_cyl("Turret_Ring", 0.78, 0.08, loc=(0, 0, 0.04), mat=m_dark, parent=turret, segs=32)

    t_bot = [
        (-0.80, -0.88, 0.06), (0.80, -0.88, 0.06), (0.88, -0.05, 0.06),
        (0.62, 0.72, 0.06), (-0.62, 0.72, 0.06), (-0.88, -0.05, 0.06),
    ]
    t_mid = [
        (-0.82, -0.90, 0.38), (0.82, -0.90, 0.38), (0.90, -0.04, 0.38),
        (0.58, 0.68, 0.38), (-0.58, 0.68, 0.38), (-0.90, -0.04, 0.38),
    ]
    t_top = [
        (-0.68, -0.78, 0.68), (0.68, -0.78, 0.68), (0.72, -0.04, 0.68),
        (0.46, 0.50, 0.68), (-0.46, 0.50, 0.68), (-0.72, -0.04, 0.68),
    ]
    tc.add_lofted_poly("Turret_Body", [t_bot, t_mid, t_top], mat=m_slate, parent=turret, bevel=0.03)

    # Signature FRONT Tracking Radar Dish (mounted cleanly on turret nose!)
    tc.add_cyl_y("Turret_TrackRadarMount", 0.24, 0.28, loc=(0, 0.62, 0.36), mat=m_dark, parent=turret, segs=24, bevel=0.014)
    _build_parabolic_dish("Turret_TrackDish", (0, 0.80, 0.36), 0.56, 0.52, 0.16, 12,
                          m_light, m_dark, m_cyan, turret, facing_y=1.0)

    # Twin optical periscopes + hatches + smoke grenade pods
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_cyl(f"Turret_Hatch_{side}", 0.20, 0.08, loc=(sgn * 0.34, -0.10, 0.72), mat=m_dark, parent=turret, segs=18)
        tc.add_box(f"Turret_Optic_{side}", (0.14, 0.16, 0.14), loc=(sgn * 0.38, 0.28, 0.74), mat=m_dark, parent=turret, bevel=0.010)
        tc.add_box(f"Turret_OpticLens_{side}", (0.09, 0.03, 0.07), loc=(sgn * 0.38, 0.36, 0.74), mat=m_cyan, parent=turret, bevel=0.004)
        _add_smoke_pod(f"Turret_Smoke_{side}", (sgn * 0.78, 0.42, 0.36), -sgn * 18.0, 4, m_dark, m_light, turret)
        tc.add_box(f"Turret_BustleTrim_{side}", (0.16, 0.50, 0.26), loc=(sgn * 0.74, -0.58, 0.42),
                   mat=m_light, parent=turret, bevel=0.014)

    # Signature REAR S-Band Search Radar Mast + Dish — named 'RadarDish' so Godot rotates it 360° LIVE!
    radar = tc.make_empty("RadarDish", (0, -0.66, 0.68), parent=turret)
    tc.add_cyl("RadarDish_Base", 0.22, 0.16, loc=(0, 0, 0.08), mat=m_dark, parent=radar, segs=20, bevel=0.012)
    tc.add_box("RadarDish_Mast", (0.14, 0.16, 0.58), loc=(0, -0.02, 0.40), mat=m_slate, parent=radar, bevel=0.012)
    tc.add_cyl("RadarDish_Hub", 0.13, 0.14, loc=(0, 0.0, 0.72), mat=m_dark, parent=radar, segs=18)
    _build_parabolic_dish("RadarDish_Arc", (0, 0.10, 0.78), 1.38, 0.40, 0.20, 14,
                          m_light, m_dark, m_cyan, radar, facing_y=1.0)
    for rx in (-0.42, 0.0, 0.42):
        tc.add_box(f"RadarDish_Rib_{rx:.2f}", (0.06, 0.14, 0.34), loc=(rx, 0.0, 0.78),
                   mat=m_dark, parent=radar, bevel=0.006)
    # Amber top aircraft warning tip light on mast
    tc.add_cyl("RadarDish_TipLight", 0.04, 0.07, loc=(0, 0.0, 1.02), mat=m_amber, parent=radar, segs=12)

    # ---------------- BARREL (Twin external 35mm Oerlikon KDA autocannon pods!) ----------------
    barrel = tc.make_empty("Barrel", (0, 0.02, 0.40), parent=turret)
    _build_oerlikon_pod("L", -1.0, m_slate, m_dark, m_steel, m_brass, m_cyan, barrel)
    _build_oerlikon_pod("R", 1.0, m_slate, m_dark, m_steel, m_brass, m_cyan, barrel)
    # Center Muzzle fallback right between twin 35mm barrels
    tc.make_empty("Muzzle", (0, 2.78, 0.02), parent=barrel)

    stats = tc.save_and_export("GEPARD")
    dst, g_kb = _copy_export_to_godot("gepard")
    stats["godot_glb"] = dst
    stats["godot_kb"] = g_kb
    if render:
        stats["preview"] = tc.render_tank_sheet("GEPARD")
    return stats


def main():
    r1 = build_titan(render=True)
    r2 = build_gepard(render=True)
    print("TITAN:", r1)
    print("GEPARD:", r2)
    return {"titan": r1, "gepard": r2}


if __name__ == "__main__":
    main()
