"""
Builders for the 3 Scout Tanks:
  4. NINJA
  5. SPECTRE
  6. BOOMER

Every tank faces +Y in Blender (+X right, +Z up, treads on Z=0).
Hierarchy: Hull -> Turret -> Barrel -> Muzzle / VFX_*.
"""

import math
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
import tank_common as tc


# Helper: sharp cyan double-chevron (>>) texture for Spectre turret fairings
def _get_chevron_decal_tex():
    name = "tex_spectre_chevrons"
    existing = tc.bpy.data.images.get(name)
    if existing is not None:
        return existing
    h = w = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    # Two forward-pointing chevrons (along +X = forward on side panel)
    mask = np.zeros((h, w), dtype=np.float32)
    dist_y = np.abs(yy - 0.5)
    for cx in (0.34, 0.62):
        # Chevron apex points toward +X
        edge = cx - dist_y * 0.58
        band = (np.abs(xx - edge) < 0.075) & (yy > 0.16) & (yy < 0.84)
        mask = np.maximum(mask, band.astype(np.float32))
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    rgb[:] = np.array((0.18, 0.86, 1.0), dtype=np.float32)
    alpha = mask[..., None]
    return tc._save_rgba_png(name, np.concatenate([rgb, alpha], axis=-1))


# ===========================================================================
# 4. NINJA (Scout)
# ===========================================================================

def build_ninja(render=True):
    tc.clear_scene()
    m_charcoal = tc.make_paint_mat("Mat_Ninja_Charcoal", (0.20, 0.22, 0.27), metallic=0.28, roughness=0.44, grime=0.16, seed=41)
    m_black = tc.make_paint_mat("Mat_Ninja_Black", (0.11, 0.12, 0.15), metallic=0.26, roughness=0.52, grime=0.16, seed=42)
    m_purple = tc.make_paint_mat("Mat_Ninja_Purple", (0.52, 0.26, 0.78), metallic=0.16, roughness=0.48, grime=0.14, seed=43)
    m_purple_cloth = tc.make_paint_mat("Mat_Ninja_Cloth", (0.56, 0.30, 0.84), metallic=0.02, roughness=0.72, grime=0.12, seed=44)
    m_barrel = tc.make_metal_mat("Mat_Ninja_Barrel", (0.26, 0.28, 0.32), metallic=0.80, roughness=0.34, seed=45)
    m_cream = tc.make_metal_mat("Mat_Ninja_CreamTip", (0.82, 0.78, 0.66), metallic=0.68, roughness=0.32, seed=46)
    m_track = tc.make_rubber_mat("Mat_Ninja_Track", (0.12, 0.12, 0.14), roughness=0.84)
    m_lamp = tc.make_emissive_mat("Mat_Ninja_Lamp", (0.98, 0.94, 0.78), strength=3.0)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # 5 dark road wheels/side
    for side, sx in (("L", -0.82), ("R", 0.82)):
        tc.build_track_side(f"Hull_Track_{side}", sx, -1.28, 1.28,
                            track_width=0.36, track_height=0.50, n_road_wheels=5,
                            wheel_mat=m_charcoal, hub_mat=m_purple, track_mat=m_track,
                            parent=hull, front_raise=0.18, rear_raise=0.18)

    # Low sleek charcoal hull
    hull_pts = [
        (-1.24, 0.26), (-1.26, 0.66), (-1.08, 0.78),
        (0.72, 0.78), (1.28, 0.52), (1.16, 0.24), (-0.98, 0.22)
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.36, mat=m_charcoal, parent=hull, bevel=0.03)
    # Purple lower glacis trim strips
    for side, sx in (("L", -0.44), ("R", 0.44)):
        tc.add_box(f"Hull_GlacisTrim_{side}", (0.18, 0.14, 0.30), loc=(sx, 1.20, 0.40),
                   rot=(math.radians(20), 0, 0), mat=m_purple, parent=hull, bevel=0.015)

    # Sleek fenders with purple trim & rear stowage
    for side, sx in (("L", -0.82), ("R", 0.82)):
        tc.add_box(f"Hull_Fender_{side}", (0.42, 2.48, 0.07), loc=(sx, 0.0, 0.70),
                   mat=m_black, parent=hull, bevel=0.018)
        tc.add_box(f"Hull_FenderTrim_{side}", (0.44, 0.08, 0.09), loc=(sx, 1.24, 0.65),
                   rot=(math.radians(-30), 0, 0), mat=m_purple, parent=hull, bevel=0.012)
        tc.add_box(f"Hull_FenderLip_{side}", (0.42, 0.24, 0.07), loc=(sx, 1.22, 0.62),
                   rot=(math.radians(-38), 0, 0), mat=m_charcoal, parent=hull, bevel=0.015)
        tc.add_box(f"Hull_Skirt_{side}", (0.06, 2.12, 0.24), loc=(sx + (0.19 if sx > 0 else -0.19), 0.0, 0.56),
                   mat=m_charcoal, parent=hull, bevel=0.015)
        tc.add_box(f"Hull_SideTrim_{side}", (0.07, 1.65, 0.055), loc=(sx + (0.20 if sx > 0 else -0.20), 0.02, 0.67),
                   mat=m_purple, parent=hull, bevel=0.008)
        tc.add_box(f"Hull_RearStow_{side}", (0.26, 0.54, 0.16), loc=(sx * 0.90, -0.78, 0.80),
                   mat=m_black, parent=hull, bevel=0.018)
        tc.add_headlight(f"Hull_Headlight_{side}", (sx * 0.88, 1.12, 0.78), m_charcoal, m_lamp, parent=hull, scale=0.85, square=True)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sx * 0.52, -1.25, 0.44), m_barrel, parent=hull, facing=-1.0)

    # Rear vents
    tc.add_vent_grille("Hull_RearGrille", (0.78, 0.48, 0.05), (0, -0.92, 0.80),
                       frame_mat=m_black, slat_mat=m_charcoal, slats=6, parent=hull)

    tc.make_empty("VFX_Track_L", (-0.82, -1.08, 0.07), parent=hull)
    tc.make_empty("VFX_Track_R", (0.82, -1.08, 0.07), parent=hull)

    # ---------------- TURRET (Compact Rounded Charcoal + Purple Headband & Tails) ----------------
    turret = tc.make_empty("Turret", (0, -0.04, 0.78), parent=hull)
    tc.add_cyl("Turret_Ring", 0.54, 0.07, loc=(0, 0, 0.02), mat=m_black, parent=turret, segs=24)

    def hex_oval(rx, ry, z, rear_ext=0.14):
        pts = []
        segs = 10
        angles = [0, 36, 72, 108, 144, 180, 216, 252, 288, 324]
        for deg in angles:
            a = math.radians(deg)
            x = math.cos(a) * rx
            y = math.sin(a) * ry
            if y < 0:
                y -= rear_ext * (abs(math.sin(a)) ** 1.2)
            pts.append((x, y, z))
        return pts

    rings = [
        hex_oval(0.56, 0.58, 0.04, 0.14),
        hex_oval(0.60, 0.62, 0.24, 0.18),
        hex_oval(0.50, 0.52, 0.48, 0.14),
        hex_oval(0.40, 0.40, 0.56, 0.10),
    ]
    tc.add_lofted_poly("Turret_Body", rings, mat=m_charcoal, parent=turret, bevel=0.028, smooth=False)
    tc.add_hatch("Turret_Hatch", (0.04, -0.14, 0.56), radius=0.19, height=0.055,
                 mat=m_charcoal, rim_mat=m_black, parent=turret)
    tc.add_antenna("Turret_Antenna", (-0.34, -0.36, 0.50), height=0.64, mat=m_barrel, parent=turret)

    # Signature Purple Headband wrapping tightly around turret + knot + 2 fluttering tails
    hb_pts = hex_oval(0.565, 0.585, 0.36, 0.165)
    hb_pts.append(hb_pts[0])
    # Wrap cleanly around the sloped waist as a ribbon tube
    tc.add_pipe("Turret_Headband", hb_pts, radius=0.046, mat=m_purple_cloth, parent=turret)
    tc.add_sphere("Turret_HeadbandKnot", 0.095, loc=(0.0, -0.74, 0.35), scale=(1.2, 0.85, 0.9),
                  mat=m_purple_cloth, parent=turret)

    # Two dynamic fluttering ribbon tails (extruded curved flat strips)
    def add_ribbon(name, spine_pts, half_w=0.065):
        bm = bmesh.new()
        rings_r = []
        for i, p in enumerate(spine_pts):
            t = i / (len(spine_pts) - 1)
            w = half_w * (1.0 - 0.18 * t)
            v_top = bm.verts.new((p[0], p[1], p[2] + w))
            v_bot = bm.verts.new((p[0], p[1], p[2] - w))
            rings_r.append((v_top, v_bot))
        for i in range(len(rings_r) - 1):
            t0, b0 = rings_r[i]
            t1, b1 = rings_r[i + 1]
            bm.faces.new([t0, b0, b1, t1])
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.026)
        tc.finalize_bmesh(name, bm, mat=m_purple_cloth, parent=turret, bevel=0.006, smooth=True)

    add_ribbon("Turret_Tail_Upper",
               [(0.0, -0.72, 0.38), (0.04, -0.94, 0.45), (0.08, -1.16, 0.42),
                (0.02, -1.38, 0.48), (-0.02, -1.52, 0.46)], half_w=0.062)
    add_ribbon("Turret_Tail_Lower",
               [(0.0, -0.72, 0.33), (-0.05, -0.92, 0.28), (-0.12, -1.14, 0.22),
                (-0.08, -1.34, 0.18), (-0.02, -1.46, 0.22)], half_w=0.056)

    # ---------------- BARREL (Long Slender + Cream Tip + Triangular Blade Sight) ----------------
    barrel = tc.make_empty("Barrel", (0, 0.56, 0.28), parent=turret)
    tc.add_box("Barrel_Mantlet", (0.36, 0.20, 0.26), loc=(0, 0.02, 0), mat=m_purple, parent=barrel, bevel=0.035)
    tc.add_cyl_y("Barrel_Collar", 0.095, 0.18, loc=(0, 0.14, 0), mat=m_barrel, parent=barrel, segs=18, bevel=0.01)
    tc.add_cyl_y("Barrel_Tube", 0.058, 1.38, loc=(0, 0.22, 0), mat=m_barrel, parent=barrel, segs=20, offset_fwd=True, bevel=0.005)
    # Pale cream/silver muzzle tip
    tc.add_cyl_y("Barrel_CreamTip", 0.072, 0.28, loc=(0, 1.54, 0), mat=m_cream, parent=barrel, segs=20, offset_fwd=True, bevel=0.010, radius2=0.064)
    tc.add_cyl_y("Barrel_Bore", 0.044, 0.06, loc=(0, 1.80, 0), mat=m_black, parent=barrel, segs=14, bevel=0.0)
    # Signature triangular blade front sight on top of muzzle tip
    sight_pts = [(1.58, 0.060), (1.72, 0.060), (1.70, 0.165), (1.64, 0.165)]
    tc.add_extruded_profile_x("Barrel_BladeSight", sight_pts, 0.036, mat=m_cream, parent=barrel, bevel=0.006)
    tc.make_empty("Muzzle", (0, 1.84, 0), parent=barrel)

    stats = tc.save_and_export("Ninja")
    if render:
        stats["preview"] = tc.render_tank_sheet("Ninja")
    return stats


# ===========================================================================
# 5. SPECTRE (Scout) — Quad-Track Sci-Fi Railgun
# ===========================================================================

def build_spectre(render=True):
    tc.clear_scene()
    m_white = tc.make_paint_mat("Mat_Spectre_White", (0.85, 0.89, 0.94), metallic=0.22, roughness=0.34, grime=0.10, seed=51)
    m_blue = tc.make_paint_mat("Mat_Spectre_Blue", (0.18, 0.56, 0.86), metallic=0.34, roughness=0.32, grime=0.12, seed=52)
    m_navy = tc.make_paint_mat("Mat_Spectre_Navy", (0.20, 0.25, 0.34), metallic=0.45, roughness=0.40, grime=0.14, seed=53)
    m_cyan = tc.make_emissive_mat("Mat_Spectre_Cyan", (0.18, 0.88, 1.0), strength=5.0, base_rgb=(0.45, 0.96, 1.0))
    m_track = tc.make_rubber_mat("Mat_Spectre_Track", (0.13, 0.14, 0.16), roughness=0.80)
    chev_img = _get_chevron_decal_tex()
    m_chev = tc.make_image_mat("Mat_Spectre_Chev", chev_img, metallic=0.1, roughness=0.2, alpha_clip=True)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # Signature SPLIT QUAD-TRACK SYSTEM (2 short pods per side = 4 pods total!)
    for side, sx in (("L", -0.92), ("R", 0.92)):
        for tag, y0, y1 in (("F", 0.14, 1.24), ("R", -1.24, -0.14)):
            tc.build_track_side(f"Hull_Pod_{side}_{tag}", sx, y0, y1,
                                track_width=0.38, track_height=0.46, n_road_wheels=2,
                                wheel_mat=m_navy, hub_mat=m_blue, track_mat=m_track,
                                parent=hull, front_raise=0.10, rear_raise=0.10, n_links=22)
            # Beveled electric-blue armored fender hood over each pod
            yc = (y0 + y1) * 0.5
            hood_pts = [
                (y0 - 0.04, 0.36), (y0 + 0.14, 0.68),
                (y1 - 0.14, 0.68), (y1 + 0.04, 0.36),
                (y1 - 0.08, 0.56), (y0 + 0.08, 0.56),
            ]
            tc.add_extruded_profile_x(f"Hull_PodHood_{side}_{tag}", hood_pts, 0.44,
                                      loc=(sx, 0, 0), mat=m_blue, parent=hull, bevel=0.022)
            # Diagonal dark vent slots on outer fender face
            ox = sx + (0.225 if sx > 0 else -0.225)
            for vy in (yc - 0.14, yc + 0.06):
                tc.add_box(f"Hull_PodVent_{side}_{tag}_{vy:.2f}", (0.03, 0.07, 0.17),
                           loc=(ox, vy, 0.54), rot=(math.radians(-28), 0, 0),
                           mat=m_navy, parent=hull, bevel=0.004)

    # Central angular ice-white chassis connecting the 4 track pods
    hull_pts = [
        (-1.12, 0.32), (-1.18, 0.72), (-0.98, 0.90),
        (0.46, 0.90), (1.16, 0.58), (1.02, 0.28), (-0.96, 0.28)
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.38, mat=m_white, parent=hull, bevel=0.035)
    # Recessed front navy chin armor
    tc.add_box("Hull_FrontChin", (1.02, 0.18, 0.28), loc=(0, 1.06, 0.42),
               rot=(math.radians(16), 0, 0), mat=m_navy, parent=hull, bevel=0.02)
    # 3 dark horizontal intake slits on front white glacis
    for ix in (-0.24, 0.0, 0.24):
        tc.add_box(f"Hull_FrontSlot_{ix:.2f}", (0.07, 0.05, 0.12), loc=(ix, 0.94, 0.72),
                   rot=(math.radians(-58), 0, 0), mat=m_navy, parent=hull, bevel=0.005)
    # Connecting structural axles between L/R pods
    for ay in (-0.68, 0.68):
        tc.add_box(f"Hull_Axle_{ay:.2f}", (1.84, 0.32, 0.20), loc=(0, ay, 0.38),
                   mat=m_navy, parent=hull, bevel=0.018)
    # Rear twin cyan glowing thruster lights & vent grilles
    for side, sx in (("L", -0.34), ("R", 0.34)):
        tc.add_vent_grille(f"Hull_RearGrille_{side}", (0.38, 0.30, 0.05), (sx, -0.96, 0.91),
                           frame_mat=m_navy, slat_mat=m_white, slats=4, parent=hull)
        for lx in (-0.09, 0.09):
            tc.add_cyl_y(f"Hull_RearLight_{side}_{lx:.2f}", 0.045, 0.05, loc=(sx + lx, -1.16, 0.52),
                         mat=m_cyan, parent=hull, segs=12, bevel=0.006)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sx, -1.16, 0.36), m_navy, parent=hull, facing=-1.0)

    tc.make_empty("VFX_Track_L", (-0.92, -1.04, 0.07), parent=hull)
    tc.make_empty("VFX_Track_R", (0.92, -1.04, 0.07), parent=hull)

    # ---------------- TURRET (Low Swept-Back White/Blue + Flared Fairings) ----------------
    turret = tc.make_empty("Turret", (0, -0.06, 0.90), parent=hull)
    tc.add_cyl("Turret_Ring", 0.58, 0.08, loc=(0, 0, 0.03), mat=m_navy, parent=turret, segs=24)

    # Central blue swept turret core
    t_bot = [(-0.56, -0.78, 0.06), (0.56, -0.78, 0.06), (0.52, 0.58, 0.06), (-0.52, 0.58, 0.06)]
    t_mid = [(-0.58, -0.74, 0.28), (0.58, -0.74, 0.28), (0.48, 0.54, 0.28), (-0.48, 0.54, 0.28)]
    t_top = [(-0.42, -0.58, 0.52), (0.42, -0.58, 0.52), (0.34, 0.38, 0.48), (-0.34, 0.38, 0.48)]
    tc.add_lofted_poly("Turret_Core", [t_bot, t_mid, t_top], mat=m_blue, parent=turret, bevel=0.028)

    # Rear white boxy bustle plate
    tc.add_box("Turret_RearPlate", (0.64, 0.14, 0.28), loc=(0, -0.74, 0.28),
               mat=m_white, parent=turret, bevel=0.025)

    # Flared white side fairings with DOUBLE CYAN CHEVRONS (>>) & 3 diagonal vents
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        f_pts = [
            (-0.62, 0.14), (-0.56, 0.36), (0.46, 0.36),
            (0.64, 0.18), (0.42, 0.06), (-0.56, 0.06)
        ]
        tc.add_extruded_profile_x(f"Turret_Fairing_{side}", f_pts, 0.28,
                                  loc=(sgn * 0.62, 0, 0.02), mat=m_white, parent=turret, bevel=0.028)
        # 3 diagonal dark vents near rear of fairing
        for vi in range(3):
            vy = -0.22 - vi * 0.11
            tc.add_box(f"Turret_FairingVent_{side}_{vi}", (0.03, 0.055, 0.14),
                       loc=(sgn * 0.76, vy, 0.22), rot=(math.radians(-24), 0, 0),
                       mat=m_navy, parent=turret, bevel=0.004)
        # Double cyan chevron decal near front of fairing
        rot_z = -math.pi * 0.5 if sgn > 0 else math.pi * 0.5
        tc.add_decal_quad(f"Turret_Chevron_{side}", 0.34, 0.22,
                          (sgn * 0.768, 0.26, 0.24), (0, 0, rot_z), m_chev, parent=turret)

    # Raised rear-RIGHT (+X) optical sensor pod with twin glowing cyan lenses
    tc.add_box("Turret_OpticBase", (0.24, 0.24, 0.12), loc=(0.24, -0.22, 0.54),
               mat=m_navy, parent=turret, bevel=0.015)
    tc.add_box("Turret_OpticPod", (0.28, 0.32, 0.20), loc=(0.24, -0.20, 0.66),
               mat=m_blue, parent=turret, bevel=0.025)
    tc.add_cyl_y("Turret_OpticLensBig", 0.062, 0.04, loc=(0.28, -0.04, 0.66),
                 mat=m_cyan, parent=turret, segs=16, bevel=0.005)
    tc.add_cyl_y("Turret_OpticLensSmall", 0.032, 0.04, loc=(0.17, -0.04, 0.66),
                 mat=m_cyan, parent=turret, segs=12, bevel=0.004)

    # Thin rear-LEFT (-X) antenna with round glowing blue tip
    tc.add_antenna("Turret_Antenna", (-0.30, -0.44, 0.48), height=0.58,
                   mat=m_navy, tip_mat=m_cyan, parent=turret, tilt=(math.radians(-6), 0, 0))

    # ---------------- BARREL (Boxy White/Blue Railgun + Cyan Rectangular Muzzle) ----------------
    barrel = tc.make_empty("Barrel", (0, 0.42, 0.27), parent=turret)
    tc.add_box("Barrel_Housing", (0.38, 1.08, 0.24), loc=(0, 0.54, 0.0),
               mat=m_white, parent=barrel, bevel=0.030)
    # Recessed cyan side rail glow channels
    for sgn in (-1.0, 1.0):
        tc.add_box(f"Barrel_GlowStrip_{sgn:.0f}", (0.03, 0.92, 0.045),
                   loc=(sgn * 0.185, 0.62, 0.0), mat=m_cyan, parent=barrel, bevel=0.004)
    # Top blue shroud spine
    tc.add_box("Barrel_TopSpine", (0.24, 0.56, 0.09), loc=(0, 0.28, 0.14),
               mat=m_blue, parent=barrel, bevel=0.02)
    # Chunky rectangular muzzle collar + glowing cyan rectangular bore rim
    tc.add_box("Barrel_MuzzleBody", (0.42, 0.34, 0.28), loc=(0, 1.18, 0.0),
               mat=m_blue, parent=barrel, bevel=0.028)
    tc.add_box("Barrel_MuzzleCyan", (0.30, 0.06, 0.17), loc=(0, 1.34, 0.0),
               mat=m_cyan, parent=barrel, bevel=0.015)
    tc.add_box("Barrel_MuzzleBore", (0.21, 0.07, 0.10), loc=(0, 1.35, 0.0),
               mat=m_navy, parent=barrel, bevel=0.008)
    tc.make_empty("Muzzle", (0, 1.39, 0.0), parent=barrel)

    stats = tc.save_and_export("Spectre")
    if render:
        stats["preview"] = tc.render_tank_sheet("Spectre")
    return stats


# ===========================================================================
# 6. BOOMER (Scout) — Disc Launcher + Striped Boomerang Fin
# ===========================================================================

def build_boomer(render=True):
    tc.clear_scene()
    m_red = tc.make_paint_mat("Mat_Boomer_Red", (0.82, 0.16, 0.14), metallic=0.22, roughness=0.42, grime=0.16, seed=61)
    m_dark_red = tc.make_paint_mat("Mat_Boomer_DarkRed", (0.50, 0.10, 0.10), metallic=0.24, roughness=0.46, grime=0.18, seed=62)
    m_yellow = tc.make_paint_mat("Mat_Boomer_Yellow", (0.95, 0.78, 0.18), metallic=0.20, roughness=0.38, grime=0.14, seed=63)
    m_dark = tc.make_metal_mat("Mat_Boomer_Dark", (0.16, 0.17, 0.19), metallic=0.78, roughness=0.40, seed=64)
    m_track = tc.make_rubber_mat("Mat_Boomer_Track", (0.14, 0.13, 0.14), roughness=0.84)
    m_lamp = tc.make_emissive_mat("Mat_Boomer_Lamp", (1.0, 0.94, 0.72), strength=3.0)
    boom_tex = tc.get_boomerang_stripe_tex()
    m_boom = tc.make_image_mat("Mat_Boomer_Fin", boom_tex, metallic=0.18, roughness=0.36)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # 5 red road wheels/side
    for side, sx in (("L", -0.82), ("R", 0.82)):
        tc.build_track_side(f"Hull_Track_{side}", sx, -1.24, 1.24,
                            track_width=0.38, track_height=0.52, n_road_wheels=5,
                            wheel_mat=m_red, hub_mat=m_yellow, track_mat=m_track,
                            parent=hull, front_raise=0.19, rear_raise=0.19)

    # Chunky compact red hull
    hull_pts = [
        (-1.20, 0.26), (-1.22, 0.72), (-1.04, 0.86),
        (0.76, 0.86), (1.24, 0.56), (1.14, 0.26), (-0.98, 0.22)
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.36, mat=m_red, parent=hull, bevel=0.032)

    # Yellow front bumper trims & side fenders/stowage
    for side, sx in (("L", -0.82), ("R", 0.82)):
        tc.add_box(f"Hull_Fender_{side}", (0.44, 2.40, 0.08), loc=(sx, 0.0, 0.74),
                   mat=m_red, parent=hull, bevel=0.02)
        tc.add_box(f"Hull_FrontMudguard_{side}", (0.45, 0.26, 0.085), loc=(sx, 1.18, 0.66),
                   rot=(math.radians(-38), 0, 0), mat=m_yellow, parent=hull, bevel=0.015)
        tc.add_box(f"Hull_FrontStripe_{side}", (0.12, 0.08, 0.28), loc=(sx * 0.60, 1.18, 0.50),
                   rot=(math.radians(16), 0, 0), mat=m_yellow, parent=hull, bevel=0.012)
        tc.add_box(f"Hull_SideSkirt_{side}", (0.06, 2.02, 0.26), loc=(sx + (0.20 if sx > 0 else -0.20), 0.0, 0.58),
                   mat=m_dark_red, parent=hull, bevel=0.015)
        tc.add_box(f"Hull_SideStow_{side}", (0.26, 0.54, 0.16), loc=(sx * 0.90, -0.58, 0.86),
                   mat=m_yellow, parent=hull, bevel=0.02)
        tc.add_headlight(f"Hull_Headlight_{side}", (sx * 0.88, 1.06, 0.84), m_red, m_lamp, parent=hull, scale=0.95)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sx * 0.50, -1.22, 0.46), m_dark, parent=hull, facing=-1.0)

    # Rear radiator grilles
    for side, sx in (("L", -0.32), ("R", 0.32)):
        tc.add_vent_grille(f"Hull_RearGrille_{side}", (0.46, 0.42, 0.05), (sx, -0.92, 0.88),
                           frame_mat=m_dark, slat_mat=m_dark_red, slats=5, parent=hull)

    tc.make_empty("VFX_Track_L", (-0.82, -1.04, 0.07), parent=hull)
    tc.make_empty("VFX_Track_R", (0.82, -1.04, 0.07), parent=hull)

    # ---------------- TURRET (Rounded Red + Striped Boomerang Fin) ----------------
    turret = tc.make_empty("Turret", (0, -0.02, 0.86), parent=hull)
    tc.add_cyl("Turret_Ring", 0.56, 0.08, loc=(0, 0, 0.03), mat=m_dark_red, parent=turret, segs=24)

    def facet_ring(rx, ry, z, rear_ext=0.14):
        pts = []
        for i in range(20):
            a = 2.0 * math.pi * i / 20
            x = math.cos(a) * rx
            y = math.sin(a) * ry
            if y < 0:
                y -= rear_ext * (abs(math.sin(a)) ** 1.2)
            pts.append((x, y, z))
        return pts

    rings = [
        facet_ring(0.58, 0.58, 0.06, 0.14),
        facet_ring(0.62, 0.62, 0.28, 0.18),
        facet_ring(0.50, 0.50, 0.56, 0.14),
        facet_ring(0.38, 0.38, 0.64, 0.10),
    ]
    tc.add_lofted_poly("Turret_Body", rings, mat=m_red, parent=turret, bevel=0.025, smooth=True)
    tc.add_hatch("Turret_Hatch", (0, -0.10, 0.64), radius=0.21, height=0.06,
                 mat=m_red, rim_mat=m_dark_red, parent=turret)
    tc.add_antenna("Turret_Antenna", (-0.34, -0.34, 0.56), height=0.58, mat=m_dark, parent=turret)

    # Signature CURVED RED-AND-YELLOW STRIPED BOOMERANG FIN mounted vertically at rear
    bm_fin = bmesh.new()
    n_arc = 19
    fin_rings = []
    for i in range(n_arc):
        t = (i / (n_arc - 1)) * 2.0 - 1.0  # -1 (bottom tip) .. 0 (center elbow) .. +1 (top tip)
        # V-curved boomerang spine in YZ plane leaning back & sweeping high
        y_c = -0.68 - (1.0 - t * t) * 0.16 - abs(t) * 0.42
        z_c = 0.62 + t * 0.54 + (1.0 - t * t) * 0.0
        # Slight upward tilt so upper blade reaches higher than lower blade
        y_c += -0.12 * max(0.0, t)
        chord = 0.15 * (1.0 - 0.52 * (t * t))
        thick = 0.048 * (1.0 - 0.45 * (t * t))
        v0 = bm_fin.verts.new((-thick, y_c - chord * 0.5, z_c))
        v1 = bm_fin.verts.new((thick, y_c - chord * 0.5, z_c))
        v2 = bm_fin.verts.new((thick, y_c + chord * 0.5, z_c))
        v3 = bm_fin.verts.new((-thick, y_c + chord * 0.5, z_c))
        fin_rings.append((v0, v1, v2, v3, i / (n_arc - 1)))
    uv_layer = bm_fin.loops.layers.uv.verify()
    for i in range(n_arc - 1):
        a = fin_rings[i]
        b = fin_rings[i + 1]
        for k in range(4):
            kn = (k + 1) % 4
            f = bm_fin.faces.new([a[k], a[kn], b[kn], b[k]])
            vs = [a[4], a[4], b[4], b[4]]
            for loop, vv in zip(f.loops, vs):
                loop[uv_layer].uv = (0.5, vv)
    bm_fin.faces.new([fin_rings[0][3], fin_rings[0][2], fin_rings[0][1], fin_rings[0][0]])
    bm_fin.faces.new([fin_rings[-1][0], fin_rings[-1][1], fin_rings[-1][2], fin_rings[-1][3]])
    mesh_fin = tc.bpy.data.meshes.new("Turret_BoomerangFin")
    bm_fin.to_mesh(mesh_fin)
    bm_fin.free()
    for p in mesh_fin.polygons:
        p.use_smooth = True
    obj_fin = tc.bpy.data.objects.new("Turret_BoomerangFin", mesh_fin)
    obj_fin.data.materials.append(m_boom)
    tc.link_obj(obj_fin, "Tank")
    tc.parent_local(obj_fin, turret)

    # Support mount bracket solidly connecting boomerang fin elbow to turret rear
    tc.add_box("Turret_FinPost", (0.14, 0.42, 0.15), loc=(0, -0.72, 0.49),
               rot=(math.radians(32), 0, 0), mat=m_dark_red, parent=turret, bevel=0.015)

    # ---------------- BARREL (Wide Flat Oval Disc Launcher — NO round barrel!) ----------------
    barrel = tc.make_empty("Barrel", (0, 0.48, 0.34), parent=turret)
    # Chunky yellow outer oval housing
    tc.add_cyl("Barrel_DiscBody", 0.36, 0.22, loc=(0, 0.34, 0.0),
               mat=m_yellow, parent=barrel, segs=28, bevel=0.032, smooth=True)
    # Wide flat front lip extending smoothly from turret
    tc.add_box("Barrel_Bridge", (0.62, 0.46, 0.20), loc=(0, 0.14, 0.0),
               mat=m_yellow, parent=barrel, bevel=0.035)
    # Red top & bottom recessed cap discs
    tc.add_cyl("Barrel_TopCap", 0.26, 0.06, loc=(0, 0.34, 0.11),
               mat=m_red, parent=barrel, segs=24, bevel=0.016, smooth=True)
    tc.add_box("Barrel_TopStrap", (0.20, 0.42, 0.05), loc=(0, 0.12, 0.11),
               mat=m_yellow, parent=barrel, bevel=0.012)
    tc.add_cyl("Barrel_BotCap", 0.26, 0.05, loc=(0, 0.34, -0.11),
               mat=m_red, parent=barrel, segs=24, bevel=0.014, smooth=True)
    # Dark horizontal launch slot clearly visible across front of yellow oval rim
    tc.add_box("Barrel_LaunchSlot", (0.48, 0.09, 0.074), loc=(0, 0.688, 0.0),
               mat=m_dark, parent=barrel, bevel=0.010)
    tc.make_empty("Muzzle", (0, 0.74, 0.0), parent=barrel)

    stats = tc.save_and_export("Boomer")
    if render:
        stats["preview"] = tc.render_tank_sheet("Boomer")
    return stats
