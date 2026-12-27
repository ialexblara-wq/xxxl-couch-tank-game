"""
Builders for the 4 Destroyer Tanks:
  7. ARTILLERY (M109 / AS-90 SPG)
  8. ATOMIC (No-turret hinged nuclear cannon + cyan radiation shield)
  9. TOXIC (Wedge turret + side vial launchers + rear glass acid vat)
 10. BURSTER (TOS-1 8-tube 2x4 rocket pod on hinged lifting arm)

Every tank faces +Y in Blender (+X right, +Z up, treads on Z=0).
Hierarchy: Hull -> Turret -> Barrel -> Muzzle / VFX_*.
"""

import math
import bmesh
from mathutils import Vector, Matrix, Euler
import tank_common as tc


# ===========================================================================
# 7. ARTILLERY (Destroyer — M109 / AS-90 SPG)
# ===========================================================================

def build_artillery(render=True):
    tc.clear_scene()
    m_olive = tc.make_paint_mat("Mat_Art_Olive", (0.44, 0.47, 0.30), metallic=0.18, roughness=0.56, grime=0.22, seed=71)
    m_olive_dark = tc.make_paint_mat("Mat_Art_OliveDark", (0.31, 0.34, 0.21), metallic=0.20, roughness=0.60, grime=0.24, seed=72)
    m_steel = tc.make_metal_mat("Mat_Art_Steel", (0.28, 0.30, 0.26), metallic=0.80, roughness=0.40, seed=73)
    m_rubber = tc.make_rubber_mat("Mat_Art_Boot", (0.16, 0.16, 0.15), roughness=0.78)
    m_track = tc.make_rubber_mat("Mat_Art_Track", (0.14, 0.14, 0.13), roughness=0.86)
    m_lamp = tc.make_emissive_mat("Mat_Art_Lamp", (1.0, 0.94, 0.72), strength=3.0)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # 6 olive road wheels/side (longest chassis!)
    for side, sx in (("L", -0.90), ("R", 0.90)):
        tc.build_track_side(f"Hull_Track_{side}", sx, -1.62, 1.56,
                            track_width=0.38, track_height=0.52, n_road_wheels=6,
                            wheel_mat=m_olive, hub_mat=m_olive_dark, track_mat=m_track,
                            parent=hull, front_raise=0.18, rear_raise=0.20, n_links=44)

    # Low wide sloped SPG hull
    hull_pts = [
        (-1.60, 0.28), (-1.62, 0.88), (0.58, 0.88),
        (1.56, 0.58), (1.42, 0.26), (-1.38, 0.24)
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.48, mat=m_olive, parent=hull, bevel=0.03)

    # Fenders, side stowage tubes, headlights, tow hooks
    for side, sx in (("L", -0.90), ("R", 0.90)):
        tc.add_box(f"Hull_Fender_{side}", (0.44, 3.04, 0.08), loc=(sx, -0.04, 0.78),
                   mat=m_olive, parent=hull, bevel=0.02)
        tc.add_box(f"Hull_FenderLip_{side}", (0.44, 0.30, 0.08), loc=(sx, 1.48, 0.68),
                   rot=(math.radians(-38), 0, 0), mat=m_olive_dark, parent=hull, bevel=0.015)
        tc.add_cyl_y(f"Hull_SideTube_{side}", 0.068, 1.38, loc=(sx * 1.12, -0.18, 0.84),
                     mat=m_olive_dark, parent=hull, segs=12, bevel=0.008)
        tc.add_headlight(f"Hull_Headlight_{side}", (sx * 0.94, 1.40, 0.80), m_olive, m_lamp, parent=hull, scale=0.9)
        tc.add_tow_hook(f"Hull_TowF_{side}", (sx * 0.58, 1.50, 0.44), m_steel, parent=hull, facing=1.0)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sx * 0.62, -1.62, 0.44), m_steel, parent=hull, facing=-1.0)

    # Engine deck grilles on front deck (M109 layout!)
    tc.add_vent_grille("Hull_DeckGrille_L", (0.56, 0.62, 0.045), (-0.40, 0.68, 0.88),
                       frame_mat=m_olive_dark, slat_mat=m_steel, slats=7, parent=hull)
    tc.add_vent_grille("Hull_DeckGrille_R", (0.52, 0.46, 0.045), (0.38, 0.82, 0.84),
                       rot=(math.radians(-14), 0, 0), frame_mat=m_olive_dark, slat_mat=m_steel, slats=5, parent=hull)

    # Signature FRONT A-FRAME TRAVEL LOCK supporting the long 155mm barrel
    tc.add_pipe("Hull_TravelLock_L",
                [(-0.22, 1.38, 0.64), (-0.12, 1.38, 1.02), (-0.08, 1.38, 1.24)],
                radius=0.036, mat=m_olive_dark, parent=hull)
    tc.add_pipe("Hull_TravelLock_R",
                [(0.22, 1.38, 0.64), (0.12, 1.38, 1.02), (0.08, 1.38, 1.24)],
                radius=0.036, mat=m_olive_dark, parent=hull)
    tc.add_box("Hull_TravelLockCradle", (0.28, 0.16, 0.10), loc=(0, 1.38, 1.25),
               mat=m_steel, parent=hull, bevel=0.015)

    # Rear crew door panel & lights
    tc.add_box("Hull_RearDoor", (0.64, 0.06, 0.48), loc=(-0.10, -1.62, 0.56),
               mat=m_olive_dark, parent=hull, bevel=0.015)

    tc.make_empty("VFX_Track_L", (-0.90, -1.36, 0.08), parent=hull)
    tc.make_empty("VFX_Track_R", (0.90, -1.36, 0.08), parent=hull)

    # ---------------- TURRET (Massive Rear-Mounted Boxy SPG Turret) ----------------
    turret = tc.make_empty("Turret", (0, -0.58, 0.88), parent=hull)
    tc.add_cyl("Turret_Ring", 0.72, 0.08, loc=(0, 0, 0.03), mat=m_olive_dark, parent=turret, segs=28)

    t_bot = [(-0.84, -0.96, 0.06), (0.84, -0.96, 0.06), (0.76, 0.68, 0.06), (-0.76, 0.68, 0.06)]
    t_mid = [(-0.84, -0.96, 0.44), (0.84, -0.96, 0.44), (0.72, 0.66, 0.44), (-0.72, 0.66, 0.44)]
    t_top = [(-0.68, -0.84, 0.88), (0.68, -0.84, 0.88), (0.58, 0.52, 0.88), (-0.58, 0.52, 0.88)]
    tc.add_lofted_poly("Turret_Body", [t_bot, t_mid, t_top], mat=m_olive, parent=turret, bevel=0.032)

    # Rear bustle stowage boxes + double doors
    tc.add_box("Turret_RearDoors", (0.92, 0.08, 0.56), loc=(0, -0.95, 0.48),
               mat=m_olive_dark, parent=turret, bevel=0.015)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_box(f"Turret_StowBox_{side}", (0.20, 0.52, 0.36),
                   loc=(sgn * 0.86, -0.46, 0.44), mat=m_olive_dark, parent=turret, bevel=0.02)
    tc.add_box("Turret_RearBasket", (0.48, 0.24, 0.32), loc=(0.46, -1.02, 0.44),
               mat=m_olive_dark, parent=turret, bevel=0.018)

    # Commander hatch + gunner sight box + tall rear-left antenna
    tc.add_hatch("Turret_Hatch_L", (-0.28, -0.18, 0.90), radius=0.22, height=0.08,
                 mat=m_olive, rim_mat=m_olive_dark, parent=turret)
    tc.add_hatch("Turret_Hatch_R", (0.30, 0.16, 0.90), radius=0.18, height=0.06,
                 mat=m_olive, rim_mat=m_olive_dark, parent=turret)
    tc.add_box("Turret_Periscope", (0.20, 0.20, 0.18), loc=(0.32, 0.34, 0.98),
               mat=m_olive_dark, parent=turret, bevel=0.015)
    tc.add_antenna("Turret_Antenna", (-0.54, -0.74, 0.88), height=0.92, mat=m_steel, parent=turret)

    # Smoke grenade launchers on right-front turret cheek (+X)
    for row in range(2):
        for col in range(3):
            tc.add_cyl_y(f"Turret_Smoke_{row}_{col}", 0.036, 0.16,
                         loc=(0.76, 0.38 - col * 0.06, 0.54 + row * 0.08),
                         rot=(math.radians(26), math.radians(-20), math.radians(-25)),
                         mat=m_steel, parent=turret, segs=10, bevel=0.004)

    # ---------------- BARREL (Longest 155mm Howitzer + Ribbed Boot + Fume Extractor + Slotted Brake) ----------------
    barrel = tc.make_empty("Barrel", (0, 0.62, 0.46), parent=turret)
    tc.add_box("Barrel_Mantlet", (0.48, 0.34, 0.44), loc=(0, 0.04, 0), mat=m_olive_dark, parent=barrel, bevel=0.035)
    # Ribbed recoil boot (stack of dark rubber bellows rings)
    for ri in range(8):
        ry = 0.22 + ri * 0.072
        rad = 0.155 if ri % 2 == 0 else 0.125
        tc.add_cyl_y(f"Barrel_BootRib_{ri}", rad, 0.068, loc=(0, ry, 0),
                     mat=m_rubber, parent=barrel, segs=18, bevel=0.008)
    # Rear tube + mid fume extractor + forward tube
    tc.add_cyl_y("Barrel_TubeRear", 0.095, 0.56, loc=(0, 0.78, 0),
                 mat=m_olive, parent=barrel, segs=20, offset_fwd=True, bevel=0.006)
    tc.add_cyl_y("Barrel_FumeExtractor", 0.145, 0.44, loc=(0, 1.24, 0),
                 mat=m_olive, parent=barrel, segs=22, offset_fwd=True, bevel=0.020)
    tc.add_cyl_y("Barrel_TubeFwd", 0.088, 1.22, loc=(0, 1.66, 0),
                 mat=m_olive, parent=barrel, segs=20, offset_fwd=True, bevel=0.006)
    # Heavy slotted double-baffle muzzle brake
    tc.add_box("Barrel_BrakeBody", (0.28, 0.42, 0.22), loc=(0, 3.04, 0),
               mat=m_steel, parent=barrel, bevel=0.028)
    for py in (2.94, 3.12):
        tc.add_box(f"Barrel_BrakePort_{py:.2f}", (0.30, 0.10, 0.12), loc=(0, py, 0),
                   mat=m_track, parent=barrel, bevel=0.008)
    tc.add_cyl_y("Barrel_Bore", 0.072, 0.08, loc=(0, 3.23, 0), mat=m_track, parent=barrel, segs=16, bevel=0.0)
    tc.make_empty("Muzzle", (0, 3.28, 0), parent=barrel)

    stats = tc.save_and_export("Artillery")
    if render:
        stats["preview"] = tc.render_tank_sheet("Artillery")
    return stats


# ===========================================================================
# 8. ATOMIC (Destroyer — No-Turret Hinged Nuke Cannon + Cyan Ram Shield)
# ===========================================================================

def build_atomic(render=True):
    tc.clear_scene()
    m_lime = tc.make_paint_mat("Mat_Atom_Lime", (0.52, 0.72, 0.18), metallic=0.22, roughness=0.42, grime=0.18, seed=81)
    m_lime_dark = tc.make_paint_mat("Mat_Atom_LimeDark", (0.34, 0.48, 0.14), metallic=0.24, roughness=0.48, grime=0.20, seed=82)
    m_cyan_steel = tc.make_paint_mat("Mat_Atom_Shield", (0.30, 0.54, 0.68), metallic=0.46, roughness=0.38, grime=0.20, seed=83)
    m_teal_track = tc.make_paint_mat("Mat_Atom_Teal", (0.19, 0.30, 0.30), metallic=0.32, roughness=0.58, grime=0.22, seed=84)
    m_brass = tc.make_metal_mat("Mat_Atom_Brass", (0.76, 0.62, 0.24), metallic=0.80, roughness=0.32, seed=85)
    m_silver = tc.make_metal_mat("Mat_Atom_Silver", (0.74, 0.78, 0.82), metallic=0.84, roughness=0.28, seed=86)
    m_core_glow = tc.make_emissive_mat("Mat_Atom_CoreBlue", (0.10, 0.56, 1.0), strength=1.8, base_rgb=(0.14, 0.62, 1.0))
    m_green_glow = tc.make_emissive_mat("Mat_Atom_AuraGreen", (0.38, 0.95, 0.12), strength=1.45, base_rgb=(0.42, 0.96, 0.14))
    m_yellow_lamp = tc.make_emissive_mat("Mat_Atom_Lamp", (1.0, 0.78, 0.08), strength=1.6, base_rgb=(1.0, 0.82, 0.12))
    m_track = tc.make_rubber_mat("Mat_Atom_Track", (0.14, 0.19, 0.18), roughness=0.84)
    tref_tex = tc.get_trefoil_tex()
    m_tref = tc.make_image_mat("Mat_Atom_Trefoil", tref_tex, metallic=0.1, roughness=0.35, alpha_clip=True)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # 4 dark teal road wheels/side
    for side, sx in (("L", -0.88), ("R", 0.88)):
        tc.build_track_side(f"Hull_Track_{side}", sx, -1.36, 1.24,
                            track_width=0.40, track_height=0.54, n_road_wheels=4,
                            wheel_mat=m_teal_track, hub_mat=m_lime, track_mat=m_track,
                            parent=hull, front_raise=0.18, rear_raise=0.22, n_links=36)

    # Blocky bright lime-green heavy chassis
    hull_pts = [
        (-1.32, 0.28), (-1.36, 0.84), (-1.14, 0.98),
        (0.66, 0.98), (1.16, 0.64), (1.10, 0.28), (-1.04, 0.24)
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.44, mat=m_lime, parent=hull, bevel=0.035)

    # Thick armored side hull slabs with 3 horizontal dark vents
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_box(f"Hull_SideArmor_{side}", (0.44, 2.38, 0.44),
                   loc=(sgn * 0.88, -0.08, 0.78), mat=m_lime, parent=hull, bevel=0.03)
        for vi in range(3):
            tc.add_box(f"Hull_SideVent_{side}_{vi}", (0.04, 0.48, 0.055),
                       loc=(sgn * 1.105, -0.18, 0.66 + vi * 0.11),
                       mat=m_teal_track, parent=hull, bevel=0.006)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sgn * 0.56, -1.36, 0.48), m_teal_track, parent=hull, facing=-1.0)

    # Wide Heavy CYAN-BLUE BULLDOZER RAM/SHIELD across front + twin yellow dome lights + RADIATION TREFOIL
    shield_pts = [
        (-0.22, 0.16), (0.30, 0.16), (0.14, 0.82),
        (-0.18, 0.96), (-0.42, 0.96), (-0.36, 0.56)
    ]
    tc.add_extruded_profile_x("Hull_RadShield", shield_pts, 2.26,
                              loc=(0, 1.24, 0.0), mat=m_cyan_steel, parent=hull, bevel=0.032)
    # Recessed darker center panel (matched exactly to shield slope!)
    # Shield front goes from (y=0.30, z=0.16) to (y=0.14, z=0.82) -> atan2(0.16, 0.66) = ~13.6 deg tilting back
    tc.add_box("Hull_ShieldRecess", (1.36, 0.05, 0.56), loc=(0, 1.465, 0.49),
               rot=(math.radians(13.6), 0, 0), mat=m_teal_track, parent=hull, bevel=0.014)
    # Sharp yellow Radiation Trefoil decal sitting cleanly 1cm proud of recessed panel along same slope
    tc.add_decal_quad("Hull_TrefoilDecal", 0.50, 0.50, (0, 1.500, 0.495),
                      rot=(math.radians(13.6), 0, 0), mat=m_tref, parent=hull)
    # 2 yellow dome marker lights atop the shield shoulders
    for side, sx in (("L", -0.82), ("R", 0.82)):
        tc.add_box(f"Hull_MarkerBase_{side}", (0.24, 0.22, 0.12), loc=(sx, 1.12, 0.96),
                   mat=m_cyan_steel, parent=hull, bevel=0.02)
        tc.add_sphere(f"Hull_MarkerDome_{side}", 0.095, loc=(sx, 1.14, 1.06),
                      mat=m_yellow_lamp, parent=hull, segs=16, rings=10)

    # Rear pressure bottles + deck grilles
    for side, sx in (("L", -0.34), ("R", 0.34)):
        tc.add_vent_grille(f"Hull_DeckGrille_{side}", (0.48, 0.34, 0.05), (sx, -1.04, 1.00),
                           frame_mat=m_teal_track, slat_mat=m_lime_dark, slats=5, parent=hull)
    for bx in (-0.42, -0.26):
        tc.add_cyl(f"Hull_RearBottle_{bx:.2f}", 0.065, 0.28, loc=(bx, -1.36, 0.68),
                   mat=m_teal_track, parent=hull, segs=12, bevel=0.01)

    tc.make_empty("VFX_Track_L", (-0.88, -1.16, 0.08), parent=hull)
    tc.make_empty("VFX_Track_R", (0.88, -1.16, 0.08), parent=hull)

    # ---------------- TURRET (No traditional turret — fixed rear hinge stanchions!) ----------------
    turret = tc.make_empty("Turret", (0, -0.38, 1.00), parent=hull)
    tc.add_box("Turret_BasePlate", (1.24, 1.32, 0.14), loc=(0, 0.10, 0.06),
               mat=m_lime_dark, parent=turret, bevel=0.025)

    stanchion_pts = [(-0.42, 0.06), (0.42, 0.06), (0.20, 0.72), (-0.20, 0.72)]
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_extruded_profile_x(f"Turret_Stanchion_{side}", stanchion_pts, 0.20,
                                  loc=(sgn * 0.56, -0.02, 0.02), mat=m_lime, parent=turret, bevel=0.025)
        tc.add_cyl_x(f"Turret_HingePin_{side}", 0.16, 0.28, loc=(sgn * 0.58, 0.0, 0.58),
                     mat=m_brass, parent=turret, segs=18, bevel=0.015)

    # ---------------- BARREL (Oversized Cylindrical Nuclear Cannon!) ----------------
    barrel = tc.make_empty("Barrel", (0, 0.0, 0.58), parent=turret)

    # Rear cylindrical reactor chamber + blue glowing rear end cap
    tc.add_cyl_y("Barrel_RearChamber", 0.36, 0.76, loc=(0, -0.22, 0.0),
                 mat=m_lime, parent=barrel, segs=28, bevel=0.032)
    tc.add_cyl_y("Barrel_RearCap", 0.28, 0.14, loc=(0, -0.66, 0.0),
                 mat=m_cyan_steel, parent=barrel, segs=24, bevel=0.022)
    tc.add_cyl_y("Barrel_RearCoreGlow", 0.20, 0.06, loc=(0, -0.73, 0.0),
                 mat=m_core_glow, parent=barrel, segs=20, bevel=0.01)

    # Wide lime-green flanged collar with soft glowing green inner ring
    tc.add_cyl_y("Barrel_Flange", 0.49, 0.22, loc=(0, 0.24, 0.0),
                 mat=m_lime, parent=barrel, segs=28, bevel=0.035)
    tc.add_cyl_y("Barrel_GlowRing", 0.45, 0.08, loc=(0, 0.36, 0.0),
                 mat=m_green_glow, parent=barrel, segs=28, bevel=0.01)

    # Twin curved blue cooling tubes linking rear chamber & mid collar
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_pipe(f"Barrel_CoolTube_{side}",
                    [(sgn * 0.42, -0.44, -0.10), (sgn * 0.50, -0.24, -0.26),
                     (sgn * 0.48, 0.16, -0.22), (sgn * 0.40, 0.26, -0.06)],
                    radius=0.052, mat=m_cyan_steel, parent=barrel)

    # Forward green housing + recessed blue reactor window + taper
    tc.add_cyl_y("Barrel_MidBody", 0.35, 0.84, loc=(0, 0.78, 0.0),
                 mat=m_lime, parent=barrel, segs=28, bevel=0.030)
    tc.add_box("Barrel_ReactorWindow", (0.28, 0.44, 0.30), loc=(0, 0.78, 0.20),
               mat=m_core_glow, parent=barrel, bevel=0.025)
    tc.add_box("Barrel_WindowFrame", (0.34, 0.52, 0.12), loc=(0, 0.78, 0.08),
               mat=m_cyan_steel, parent=barrel, bevel=0.015)

    # Tapered metallic transition into heavy silver-white slotted muzzle tip
    tc.add_cyl_y("Barrel_Taper", 0.28, 0.44, loc=(0, 1.38, 0.0),
                 mat=m_silver, parent=barrel, segs=24, radius2=0.19, bevel=0.018)
    tc.add_cyl_y("Barrel_SlottedMuzzle", 0.23, 0.70, loc=(0, 1.90, 0.0),
                 mat=m_silver, parent=barrel, segs=24, bevel=0.025)
    # 4 elongated dark slots around the muzzle tip
    for k in range(4):
        ang = k * math.pi * 0.5
        sx = math.cos(ang) * 0.22
        sz = math.sin(ang) * 0.22
        tc.add_box(f"Barrel_Slot_{k}", (0.075, 0.42, 0.075),
                   loc=(sx, 1.92, sz), rot=(0, ang, 0),
                   mat=m_teal_track, parent=barrel, bevel=0.008)
    tc.add_cyl_y("Barrel_Bore", 0.145, 0.08, loc=(0, 2.23, 0.0),
                 mat=m_track, parent=barrel, segs=20, bevel=0.0)

    tc.make_empty("VFX_ReactorGlow", (0, 0.78, 0.28), parent=barrel)
    tc.make_empty("Muzzle", (0, 2.28, 0.0), parent=barrel)

    stats = tc.save_and_export("Atomic")
    if render:
        stats["preview"] = tc.render_tank_sheet("Atomic")
    return stats


# ===========================================================================
# 9. TOXIC (Destroyer — Sloped Wedge + Vial Launchers + Rear Glass Acid Vat)
# ===========================================================================

def build_toxic(render=True):
    tc.clear_scene()
    m_red_orange = tc.make_paint_mat("Mat_Tox_RedOrange", (0.78, 0.29, 0.16), metallic=0.22, roughness=0.46, grime=0.20, seed=91)
    m_dark_rust = tc.make_paint_mat("Mat_Tox_DarkRust", (0.50, 0.18, 0.11), metallic=0.24, roughness=0.52, grime=0.24, seed=92)
    m_purple_steel = tc.make_paint_mat("Mat_Tox_PurpleSteel", (0.31, 0.26, 0.34), metallic=0.55, roughness=0.44, grime=0.18, seed=93)
    m_silver = tc.make_metal_mat("Mat_Tox_Silver", (0.76, 0.78, 0.78), metallic=0.72, roughness=0.30, seed=94)
    m_acid = tc.make_emissive_mat("Mat_Tox_Acid", (0.28, 0.96, 0.10), strength=1.15, base_rgb=(0.24, 0.90, 0.08))
    m_glass = tc.make_glass_mat("Mat_Tox_Glass", (0.72, 0.96, 0.88), alpha=0.30, roughness=0.06)
    m_valve_red = tc.make_paint_mat("Mat_Tox_ValveRed", (0.82, 0.16, 0.12), metallic=0.32, roughness=0.34, seed=95)
    m_track = tc.make_rubber_mat("Mat_Tox_Track", (0.20, 0.16, 0.22), roughness=0.82)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # 5 dark purple-tinted steel road wheels/side
    for side, sx in (("L", -0.88), ("R", 0.88)):
        tc.build_track_side(f"Hull_Track_{side}", sx, -1.46, 1.42,
                            track_width=0.40, track_height=0.54, n_road_wheels=5,
                            wheel_mat=m_purple_steel, hub_mat=m_red_orange, track_mat=m_track,
                            parent=hull, front_raise=0.19, rear_raise=0.22, n_links=40)

    # Forward-leaning red-orange hull
    hull_pts = [
        (-1.42, 0.28), (-1.46, 0.84), (0.64, 0.86),
        (1.42, 0.56), (1.28, 0.26), (-1.18, 0.24)
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.42, mat=m_red_orange, parent=hull, bevel=0.032)

    # Riveted armored side skirts + fenders
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_box(f"Hull_Fender_{side}", (0.44, 2.76, 0.08), loc=(sgn * 0.88, -0.02, 0.78),
                   mat=m_red_orange, parent=hull, bevel=0.02)
        tc.add_box(f"Hull_Skirt_{side}", (0.08, 2.48, 0.30), loc=(sgn * 1.09, -0.02, 0.62),
                   mat=m_red_orange, parent=hull, bevel=0.018)
        tc.add_box(f"Hull_FenderLip_{side}", (0.44, 0.32, 0.08), loc=(sgn * 0.88, 1.38, 0.68),
                   rot=(math.radians(-38), 0, 0), mat=m_red_orange, parent=hull, bevel=0.015)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sgn * 0.54, -1.46, 0.48), m_purple_steel, parent=hull, facing=-1.0)
        tc.add_box(f"Hull_RearBox_{side}", (0.30, 0.62, 0.20), loc=(sgn * 0.86, -0.94, 0.90),
                   mat=m_dark_rust, parent=hull, bevel=0.02)

    tc.add_vent_grille("Hull_RearGrille", (0.58, 0.06, 0.28), (0, -1.46, 0.62),
                       rot=(math.radians(90), 0, 0), frame_mat=m_dark_rust, slat_mat=m_purple_steel, slats=4, parent=hull)

    tc.make_empty("VFX_Track_L", (-0.88, -1.24, 0.08), parent=hull)
    tc.make_empty("VFX_Track_R", (0.88, -1.24, 0.08), parent=hull)

    # ---------------- TURRET (Tall Sloped Wedge + Side Vial Launchers + Towering Acid Vat!) ----------------
    turret = tc.make_empty("Turret", (0, -0.10, 0.86), parent=hull)
    tc.add_cyl("Turret_Ring", 0.64, 0.08, loc=(0, 0, 0.03), mat=m_dark_rust, parent=turret, segs=24)

    # Tall sharply sloped red-orange wedge turret (forward of vat)
    w_bot = [(-0.72, -0.32, 0.06), (0.72, -0.32, 0.06), (0.64, 0.68, 0.06), (-0.64, 0.68, 0.06)]
    w_top = [(-0.46, -0.24, 0.88), (0.46, -0.24, 0.88), (0.38, 0.56, 0.88), (-0.38, 0.56, 0.88)]
    tc.add_lofted_poly("Turret_Wedge", [w_bot, w_top], mat=m_red_orange, parent=turret, bevel=0.035)
    # 3 diagonal side vent slots on each turret flank
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        for vi in range(3):
            tc.add_box(f"Turret_Vent_{side}_{vi}", (0.04, 0.048, 0.14),
                       loc=(sgn * 0.62, 0.02 + vi * 0.10, 0.30), rot=(math.radians(-18), 0, 0),
                       mat=m_dark_rust, parent=turret, bevel=0.004)

    # Twin side stubby silver vial-launcher mini-cannons with neon-green glass sleeves
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_box(f"Turret_VialMount_{side}", (0.20, 0.28, 0.22), loc=(sgn * 0.58, 0.16, 0.56),
                   mat=m_red_orange, parent=turret, bevel=0.02)
        tc.add_cyl_y(f"Turret_VialSleeve_{side}", 0.105, 0.34, loc=(sgn * 0.72, 0.08, 0.56),
                     mat=m_acid, parent=turret, segs=18, bevel=0.01)
        tc.add_cyl_y(f"Turret_VialGlass_{side}", 0.118, 0.32, loc=(sgn * 0.72, 0.08, 0.56),
                     mat=m_glass, parent=turret, segs=18, bevel=0.01)
        tc.add_cyl_y(f"Turret_VialBarrel_{side}", 0.088, 0.44, loc=(sgn * 0.72, 0.46, 0.56),
                     mat=m_silver, parent=turret, segs=18, bevel=0.012)
        tc.add_cyl_y(f"Turret_VialBore_{side}", 0.056, 0.06, loc=(sgn * 0.72, 0.68, 0.56),
                     mat=m_track, parent=turret, segs=14, bevel=0.0)
        tc.make_empty(f"VFX_Vial_{side}", (sgn * 0.72, 0.72, 0.56), parent=turret)

    # TOWERING REAR PRESSURIZED CYLINDRICAL GLASS ACID VAT
    vat_y = -0.92
    tc.add_cyl("Turret_VatBase", 0.56, 0.16, loc=(0, vat_y, 0.08), mat=m_silver, parent=turret, segs=28, bevel=0.02)
    # Bubbling neon-green acid fill inside (about 60% full)
    tc.add_cyl("Turret_AcidLiquid", 0.46, 0.62, loc=(0, vat_y, 0.47), mat=m_acid, parent=turret, segs=28, bevel=0.02)
    # Outer glass cylinder wall
    tc.add_cyl("Turret_VatGlass", 0.52, 0.92, loc=(0, vat_y, 0.62), mat=m_glass, parent=turret, segs=32, bevel=0.02)
    # Upper silver collar ring + rivets
    tc.add_cyl("Turret_VatCollar", 0.55, 0.12, loc=(0, vat_y, 1.08), mat=m_silver, parent=turret, segs=28, bevel=0.018)
    # Glass dome top lid
    tc.add_sphere("Turret_VatDome", 0.49, loc=(0, vat_y, 1.08), scale=(1.0, 1.0, 0.68),
                  mat=m_glass, parent=turret, segs=28, rings=14)
    # Red valve handwheel on top of dome
    tc.add_cyl("Turret_ValveStem", 0.055, 0.22, loc=(0, vat_y, 1.44), mat=m_silver, parent=turret, segs=12)
    # Wheel rim via pipe loop
    w_pts = [(math.cos(a) * 0.24, vat_y + math.sin(a) * 0.24, 1.54) for a in [2 * math.pi * i / 18 for i in range(19)]]
    tc.add_pipe("Turret_ValveRim", w_pts, radius=0.032, mat=m_valve_red, parent=turret)
    for k in range(4):
        ang = k * math.pi * 0.5
        tc.add_pipe(f"Turret_ValveSpoke_{k}",
                    [(0, vat_y, 1.54), (math.cos(ang) * 0.23, vat_y + math.sin(ang) * 0.23, 1.54)],
                    radius=0.024, mat=m_valve_red, parent=turret)

    # Twin curved white/silver feed pipes looping out of vat sides into deck
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_pipe(f"Turret_VatPipe_{side}",
                    [(sgn * 0.48, vat_y - 0.18, 0.66), (sgn * 0.72, vat_y - 0.36, 0.58),
                     (sgn * 0.66, vat_y - 0.42, 0.18), (sgn * 0.44, vat_y - 0.30, 0.08)],
                    radius=0.072, mat=m_silver, parent=turret)

    tc.make_empty("VFX_Steam_L", (-0.52, vat_y, 1.12), parent=turret)
    tc.make_empty("VFX_Steam_R", (0.52, vat_y, 1.12), parent=turret)

    # ---------------- BARREL (Stepped White/Silver + Neon-Green Acid Tube) ----------------
    barrel = tc.make_empty("Barrel", (0, 0.58, 0.50), parent=turret)
    tc.add_box("Barrel_Mantlet", (0.42, 0.30, 0.40), loc=(0, 0.04, 0), mat=m_silver, parent=barrel, bevel=0.035)
    tc.add_cyl_y("Barrel_RearStep", 0.145, 0.72, loc=(0, 0.18, 0), mat=m_silver, parent=barrel, segs=22, offset_fwd=True, bevel=0.015)
    tc.add_cyl_y("Barrel_MidCollar", 0.165, 0.14, loc=(0, 0.86, 0), mat=m_silver, parent=barrel, segs=22, offset_fwd=True, bevel=0.015)
    tc.add_cyl_y("Barrel_FwdTube", 0.118, 0.58, loc=(0, 0.98, 0), mat=m_silver, parent=barrel, segs=22, offset_fwd=True, bevel=0.012)
    tc.add_cyl_y("Barrel_MuzzleRing", 0.132, 0.24, loc=(0, 1.50, 0), mat=m_purple_steel, parent=barrel, segs=22, offset_fwd=True, bevel=0.014)
    tc.add_cyl_y("Barrel_Bore", 0.088, 0.08, loc=(0, 1.72, 0), mat=m_track, parent=barrel, segs=18, bevel=0.0)
    # Neon-green translucent acid feed tube along the barrel's LEFT side (-X)
    tc.add_pipe("Barrel_AcidTube",
                [(-0.22, 0.14, 0.08), (-0.19, 0.62, 0.08), (-0.18, 1.24, 0.06), (-0.12, 1.38, 0.04)],
                radius=0.042, mat=m_acid, parent=barrel)
    tc.make_empty("Muzzle", (0, 1.76, 0), parent=barrel)

    stats = tc.save_and_export("Toxic")
    if render:
        stats["preview"] = tc.render_tank_sheet("Toxic")
    return stats


# ===========================================================================
# 10. BURSTER (Destroyer — TOS-1 8-Tube 2x4 Rocket Pod on Hinged Arm)
# ===========================================================================

def build_burster(render=True):
    tc.clear_scene()
    m_lime_yel = tc.make_paint_mat("Mat_Burst_LimeYel", (0.68, 0.72, 0.22), metallic=0.20, roughness=0.46, grime=0.20, seed=101)
    m_dark_yel = tc.make_paint_mat("Mat_Burst_DarkYel", (0.48, 0.52, 0.16), metallic=0.22, roughness=0.52, grime=0.22, seed=102)
    m_ped_green = tc.make_paint_mat("Mat_Burst_PedGreen", (0.24, 0.36, 0.26), metallic=0.26, roughness=0.48, grime=0.18, seed=103)
    m_steel = tc.make_metal_mat("Mat_Burst_Steel", (0.28, 0.29, 0.30), metallic=0.78, roughness=0.42, seed=104)
    m_track = tc.make_rubber_mat("Mat_Burst_Track", (0.18, 0.16, 0.20), roughness=0.84)
    m_lamp = tc.make_emissive_mat("Mat_Burst_Lamp", (1.0, 0.94, 0.72), strength=3.0)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # 6 lime-yellow road wheels/side
    for side, sx in (("L", -0.92), ("R", 0.92)):
        tc.build_track_side(f"Hull_Track_{side}", sx, -1.56, 1.56,
                            track_width=0.40, track_height=0.54, n_road_wheels=6,
                            wheel_mat=m_lime_yel, hub_mat=m_dark_yel, track_mat=m_track,
                            parent=hull, front_raise=0.20, rear_raise=0.22, n_links=44)

    # Wide low-slung boxy TOS-1 Buratino chassis
    hull_pts = [
        (-1.52, 0.28), (-1.56, 0.80), (-1.34, 0.90),
        (0.76, 0.90), (1.50, 0.62), (1.40, 0.26), (-1.28, 0.24)
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.50, mat=m_lime_yel, parent=hull, bevel=0.032)

    # Paneled armored side skirts + fenders + front square headlights + brush guard
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_box(f"Hull_Fender_{side}", (0.46, 3.00, 0.08), loc=(sgn * 0.92, 0.0, 0.78),
                   mat=m_lime_yel, parent=hull, bevel=0.022)
        tc.add_box(f"Hull_Skirt_{side}", (0.08, 2.74, 0.28), loc=(sgn * 1.15, 0.0, 0.64),
                   mat=m_lime_yel, parent=hull, bevel=0.02)
        tc.add_box(f"Hull_FenderLip_{side}", (0.46, 0.30, 0.08), loc=(sgn * 0.92, 1.48, 0.68),
                   rot=(math.radians(-38), 0, 0), mat=m_dark_yel, parent=hull, bevel=0.015)
        tc.add_headlight(f"Hull_Headlight_{side}", (sgn * 0.56, 1.38, 0.72), m_dark_yel, m_lamp, parent=hull, scale=0.95, square=True)
        tc.add_tow_hook(f"Hull_TowF_{side}", (sgn * 0.48, 1.48, 0.46), m_dark_yel, parent=hull, facing=1.0)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sgn * 0.56, -1.54, 0.46), m_dark_yel, parent=hull, facing=-1.0)
        tc.add_vent_grille(f"Hull_RearGrille_{side}", (0.56, 0.54, 0.05), (sgn * 0.38, -1.16, 0.92),
                           frame_mat=m_dark_yel, slat_mat=m_steel, slats=6, parent=hull)

    # Curved front brush guard bar
    tc.add_pipe("Hull_FrontGuard",
                [(-0.62, 1.32, 0.78), (0.0, 1.48, 0.68), (0.62, 1.32, 0.78)],
                radius=0.036, mat=m_dark_yel, parent=hull)
    # Tall rear-left (-X) vertical antenna on hull deck
    tc.add_antenna("Hull_Antenna", (-0.82, -1.32, 0.88), height=1.28, mat=m_steel, parent=hull)

    tc.make_empty("VFX_Track_L", (-0.92, -1.32, 0.08), parent=hull)
    tc.make_empty("VFX_Track_R", (0.92, -1.32, 0.08), parent=hull)

    # ---------------- TURRET (Compact Dark Forest-Green Pedestal) ----------------
    turret = tc.make_empty("Turret", (0, -0.10, 0.90), parent=hull)
    p_bot = [(-0.64, -0.66, 0.0), (0.64, -0.66, 0.0), (0.60, 0.56, 0.0), (-0.60, 0.56, 0.0)]
    p_top = [(-0.52, -0.54, 0.34), (0.52, -0.54, 0.34), (0.48, 0.44, 0.34), (-0.48, 0.44, 0.34)]
    tc.add_lofted_poly("Turret_Pedestal", [p_bot, p_top], mat=m_ped_green, parent=turret, bevel=0.025)
    # Side pivot hubs where hinged lifting arms anchor
    tc.add_cyl_x("Turret_ArmAxle", 0.16, 1.38, loc=(0, 0.06, 0.28), mat=m_lime_yel, parent=turret, segs=18, bevel=0.015)

    # ---------------- BARREL (Hinged Lifting Arms + Massive 8-Tube 2x4 Rocket Pod) ----------------
    # Pivot placed cleanly at the pedestal hinge axle so rotating X pitches pod smoothly up to 50° for Air Volley!
    barrel = tc.make_empty("Barrel", (0, 0.06, 0.28), parent=turret)

    # Twin lime-yellow hinged hydraulic lifting arms sweeping up to pod cradle
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_box(f"Barrel_LiftArm_{side}", (0.14, 0.94, 0.24),
                   loc=(sgn * 0.72, -0.22, 0.36), rot=(math.radians(-38), 0, 0),
                   mat=m_lime_yel, parent=barrel, bevel=0.022)
        tc.add_cyl_x(f"Barrel_ArmPivot_{side}", 0.11, 0.20, loc=(sgn * 0.72, -0.56, 0.66),
                     mat=m_dark_yel, parent=barrel, segs=16, bevel=0.01)

    # Massive boxy chamfered lime-yellow 8-tube rocket pod
    pod_z = 0.78
    pod_y = -0.10
    tc.add_box("Barrel_PodShell", (1.38, 1.56, 0.74), loc=(0, pod_y, pod_z),
               mat=m_lime_yel, parent=barrel, bevel=0.075)
    # Side louver vent plates
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        tc.add_box(f"Barrel_PodPanel_{side}", (0.04, 0.62, 0.42),
                   loc=(sgn * 0.69, pod_y + 0.34, pod_z), mat=m_dark_yel, parent=barrel, bevel=0.01)
    # Top grab handles
    for hx in (-0.42, 0.42):
        for hy in (pod_y - 0.38, pod_y + 0.38):
            tc.add_pipe(f"Barrel_Handle_{hx:.1f}_{hy:.1f}",
                        [(hx - 0.08, hy, pod_z + 0.36), (hx - 0.08, hy, pod_z + 0.45),
                         (hx + 0.08, hy, pod_z + 0.45), (hx + 0.08, hy, pod_z + 0.36)],
                        radius=0.022, mat=m_dark_yel, parent=barrel)

    # Signature X-braced rear blast plate
    tc.add_box("Barrel_RearDoor", (1.16, 0.06, 0.56), loc=(0, pod_y - 0.78, pod_z),
               mat=m_dark_yel, parent=barrel, bevel=0.015)
    for ang in (math.radians(26), math.radians(-26)):
        tc.add_box(f"Barrel_RearX_{ang:.2f}", (1.12, 0.06, 0.09), loc=(0, pod_y - 0.80, pod_z),
                   rot=(0, ang, 0), mat=m_lime_yel, parent=barrel, bevel=0.01)

    # 8 dark circular launch tubes in a crisp 2 rows × 4 columns grid!
    tube_idx = 0
    for row in range(2):
        tz = pod_z + (0.165 if row == 0 else -0.165)
        for col in range(4):
            tx = -0.465 + col * 0.31
            tc.add_cyl_y(f"Barrel_TubeRim_{tube_idx}", 0.132, 0.10, loc=(tx, pod_y + 0.77, tz),
                         mat=m_dark_yel, parent=barrel, segs=20, bevel=0.01)
            tc.add_cyl_y(f"Barrel_TubeBore_{tube_idx}", 0.106, 0.12, loc=(tx, pod_y + 0.785, tz),
                         mat=m_track, parent=barrel, segs=18, bevel=0.0)
            tc.make_empty(f"VFX_Muzzle_{tube_idx}", (tx, pod_y + 0.86, tz), parent=barrel)
            tube_idx += 1

    tc.make_empty("Muzzle", (0, pod_y + 0.88, pod_z), parent=barrel)

    stats = tc.save_and_export("Burster")
    if render:
        stats["preview"] = tc.render_tank_sheet("Burster")
    return stats
