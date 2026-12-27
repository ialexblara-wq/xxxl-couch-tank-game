"""
Builders for the 3 Infantry Tanks:
  1. COWBOY
  2. PYRO
  3. SLUGGER

Every tank faces +Y in Blender (+X right, +Z up, treads on Z=0).
Hierarchy: Hull -> Turret -> Barrel -> Muzzle / VFX_*.
"""

import math
import bmesh
from mathutils import Vector, Matrix, Euler
import tank_common as tc


# ===========================================================================
# 1. COWBOY (Infantry)
# ===========================================================================

def build_cowboy(render=True):
    tc.clear_scene()
    m_brown = tc.make_paint_mat("Mat_Cowboy_Brown", (0.43, 0.29, 0.18), metallic=0.18, roughness=0.52, grime=0.22, seed=11)
    m_tan = tc.make_paint_mat("Mat_Cowboy_Tan", (0.56, 0.40, 0.25), metallic=0.16, roughness=0.50, grime=0.20, seed=12)
    m_dark_brown = tc.make_paint_mat("Mat_Cowboy_DarkBrown", (0.28, 0.18, 0.11), metallic=0.14, roughness=0.56, grime=0.24, seed=13)
    m_hat = tc.make_paint_mat("Mat_Cowboy_Hat", (0.46, 0.28, 0.15), metallic=0.02, roughness=0.76, grime=0.20, seed=14)
    m_red = tc.make_paint_mat("Mat_Cowboy_Red", (0.72, 0.14, 0.12), metallic=0.04, roughness=0.68, grime=0.16, seed=15)
    m_steel = tc.make_metal_mat("Mat_Cowboy_Steel", (0.44, 0.46, 0.48), metallic=0.80, roughness=0.34, seed=16)
    m_gunmetal = tc.make_metal_mat("Mat_Cowboy_Gunmetal", (0.20, 0.21, 0.23), metallic=0.85, roughness=0.38, seed=17)
    m_track = tc.make_rubber_mat("Mat_Cowboy_Track", (0.16, 0.14, 0.13), roughness=0.84)
    m_lamp = tc.make_emissive_mat("Mat_Cowboy_Lamp", (1.0, 0.92, 0.68), strength=3.0)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # Tracks (5 road wheels/side)
    for side, sx in (("L", -0.82), ("R", 0.82)):
        tc.build_track_side(f"Hull_Track_{side}", sx, -1.32, 1.32,
                            track_width=0.38, track_height=0.54, n_road_wheels=5,
                            wheel_mat=m_tan, hub_mat=m_dark_brown, track_mat=m_track,
                            parent=hull, front_raise=0.20, rear_raise=0.20)

    # Lower armored hull tub
    hull_pts = [
        (-1.26, 0.28), (-1.28, 0.72), (-1.10, 0.86),
        (0.76, 0.86), (1.30, 0.62), (1.18, 0.30), (-1.00, 0.24)
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.34, mat=m_brown, parent=hull, bevel=0.03)
    # Upper glacis tan plate
    tc.add_box("Hull_NosePlate", (1.32, 0.64, 0.10), loc=(0, 1.00, 0.73),
               rot=(math.radians(-24), 0, 0), mat=m_tan, parent=hull, bevel=0.02)

    # Spare wheel mounted on front glacis (signature Cowboy sheet detail!)
    tc.add_cyl("Hull_SpareWheel", 0.21, 0.11, loc=(0, 1.08, 0.77),
               rot=(math.radians(66), 0, 0), mat=m_dark_brown, parent=hull, segs=18, bevel=0.012)
    tc.add_cyl("Hull_SpareWheelRim", 0.13, 0.13, loc=(0, 1.08, 0.77),
               rot=(math.radians(66), 0, 0), mat=m_tan, parent=hull, segs=14, bevel=0.008)

    # Wide side fenders + stowage boxes
    for side, sx in (("L", -0.83), ("R", 0.83)):
        tc.add_box(f"Hull_Fender_{side}", (0.44, 2.52, 0.08), loc=(sx, 0.0, 0.78),
                   mat=m_brown, parent=hull, bevel=0.02)
        tc.add_box(f"Hull_FenderLip_{side}", (0.44, 0.28, 0.08), loc=(sx, 1.24, 0.69),
                   rot=(math.radians(-38), 0, 0), mat=m_tan, parent=hull, bevel=0.015)
        tc.add_box(f"Hull_FenderRear_{side}", (0.44, 0.26, 0.08), loc=(sx, -1.24, 0.70),
                   rot=(math.radians(36), 0, 0), mat=m_brown, parent=hull, bevel=0.015)
        # Side stowage boxes
        for by in (-0.52, 0.08):
            tc.add_box(f"Hull_Stow_{side}_{by:.1f}", (0.28, 0.48, 0.18), loc=(sx, by, 0.89),
                       mat=m_tan, parent=hull, bevel=0.018)

    # Headlights + Tow hooks (front & rear)
    for side, sx in (("L", -0.78), ("R", 0.78)):
        tc.add_headlight(f"Hull_Headlight_{side}", (sx, 1.18, 0.86), m_tan, m_lamp, parent=hull, scale=0.95)
        tc.add_tow_hook(f"Hull_TowF_{side}", (sx * 0.56, 1.26, 0.48), m_steel, parent=hull, facing=1.0)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sx * 0.56, -1.27, 0.52), m_steel, parent=hull, facing=-1.0)

    # Rear engine deck grilles & twin exhaust pipes
    tc.add_vent_grille("Hull_EngineGrille", (0.86, 0.52, 0.05), (0, -0.94, 0.88),
                       frame_mat=m_dark_brown, slat_mat=m_gunmetal, slats=6, parent=hull)
    for side, sx in (("L", -0.44), ("R", 0.44)):
        tc.add_pipe(f"Hull_Exhaust_{side}",
                    [(sx, -1.22, 0.62), (sx, -1.38, 0.66), (sx, -1.42, 0.86)],
                    radius=0.046, mat=m_gunmetal, parent=hull)
        tc.make_empty(f"VFX_Exhaust_{side}", (sx, -1.42, 0.88), parent=hull)

    tc.make_empty("VFX_Track_L", (-0.82, -1.10, 0.08), parent=hull)
    tc.make_empty("VFX_Track_R", (0.82, -1.10, 0.08), parent=hull)

    # ---------------- TURRET ----------------
    turret = tc.make_empty("Turret", (0, -0.06, 0.87), parent=hull)

    # Rounded cast turret shell (lofted ovals)
    def oval_ring(rx, ry, z, rear_ext=0.18, segs=24):
        pts = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            x = math.cos(a) * rx
            y = math.sin(a) * ry
            if y < 0:
                y -= rear_ext * (abs(math.sin(a)) ** 1.3)
            pts.append((x, y, z))
        return pts

    rings = [
        oval_ring(0.58, 0.60, 0.00, 0.14),
        oval_ring(0.68, 0.68, 0.22, 0.22),
        oval_ring(0.63, 0.62, 0.48, 0.20),
        oval_ring(0.49, 0.48, 0.62, 0.14),
    ]
    tc.add_lofted_poly("Turret_Body", rings, mat=m_tan, parent=turret, bevel=0.025, smooth=True)
    # Turret bustle box
    tc.add_box("Turret_Bustle", (0.76, 0.34, 0.30), loc=(0, -0.74, 0.34),
               mat=m_brown, parent=turret, bevel=0.04, smooth=False)
    # Turret ring collar
    tc.add_cyl("Turret_Ring", 0.56, 0.08, loc=(0, 0, 0.02), mat=m_dark_brown, parent=turret, segs=24)

    # Red neck bandana wrapped around upper turret + knotted tails at back
    band_pts = []
    for i in range(28):
        a = 2.0 * math.pi * i / 28
        x = math.cos(a) * 0.54
        y = math.sin(a) * 0.56 - (0.08 if math.sin(a) < 0 else 0.0)
        z = 0.58 - 0.05 * max(0.0, math.sin(a))  # dips slightly in front like a bandana triangle
        band_pts.append((x, y, z))
    band_pts.append(band_pts[0])
    tc.add_pipe("Turret_Bandana_Collar", band_pts, radius=0.068, mat=m_red, parent=turret)
    # Front triangular bandana bib
    bib_pts = [(-0.24, 0.56, 0.58), (0.24, 0.56, 0.58), (0.0, 0.67, 0.38)]
    bm_bib = bmesh.new()
    vs = [bm_bib.verts.new(p) for p in bib_pts]
    bm_bib.faces.new(vs)
    bmesh.ops.solidify(bm_bib, geom=bm_bib.faces[:], thickness=0.045)
    tc.finalize_bmesh("Turret_Bandana_Bib", bm_bib, mat=m_red, parent=turret, bevel=0.012, smooth=True)
    # Rear knot & two fluttering tails
    tc.add_sphere("Turret_Bandana_Knot", 0.09, loc=(0, -0.66, 0.54), scale=(1.2, 0.9, 0.9), mat=m_red, parent=turret)
    tc.add_pipe("Turret_Bandana_Tail_L",
                [(-0.04, -0.68, 0.54), (-0.18, -0.84, 0.56), (-0.30, -1.00, 0.48)],
                radius=0.046, mat=m_red, parent=turret)
    tc.add_pipe("Turret_Bandana_Tail_R",
                [(0.04, -0.68, 0.54), (0.20, -0.86, 0.58), (0.34, -1.02, 0.52)],
                radius=0.044, mat=m_red, parent=turret)

    # Wide-brimmed Cowboy Hat sculpted with upturned side brims & creased crown
    bm_brim = bmesh.new()
    n_ang, n_rad = 36, 7
    verts_grid = []
    for ri in range(n_rad):
        t = ri / (n_rad - 1)
        row = []
        for ai in range(n_ang):
            a = 2.0 * math.pi * ai / n_ang
            rx = 0.44 + t * 0.40
            ry = 0.46 + t * 0.48
            x = math.cos(a) * rx
            y = math.sin(a) * ry - 0.06
            # Upturned curved left/right sides, gentle dip front & rear
            side_curl = (math.cos(a) ** 2) * (t ** 1.7) * 0.25
            front_dip = -(math.sin(a) ** 2) * (t ** 1.4) * 0.06
            z = 0.65 + side_curl + front_dip
            row.append(bm_brim.verts.new((x, y, z)))
        verts_grid.append(row)
    for ri in range(n_rad - 1):
        for ai in range(n_ang):
            aj = (ai + 1) % n_ang
            bm_brim.faces.new([verts_grid[ri][ai], verts_grid[ri][aj],
                               verts_grid[ri + 1][aj], verts_grid[ri + 1][ai]])
    bmesh.ops.solidify(bm_brim, geom=bm_brim.faces[:], thickness=0.055)
    tc.finalize_bmesh("Turret_Hat_Brim", bm_brim, mat=m_hat, parent=turret, bevel=0.012, smooth=True)

    # Hat crown with pinched top crease (classic cattleman crease)
    def crown_ring(rx, ry, z, dent=0.0, pinch=0.0, segs=32):
        pts = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            x = math.cos(a) * rx * (1.0 - pinch * max(0.0, math.sin(a)) ** 2)
            y = math.sin(a) * ry - 0.06
            zz = z - dent * (math.cos(a) ** 2) * 0.0 - dent * (1.0 - min(1.0, abs(math.cos(a)) * 1.4))
            pts.append((x, y, zz))
        return pts

    c_rings = [
        crown_ring(0.45, 0.48, 0.64, dent=0.0, pinch=0.02),
        crown_ring(0.43, 0.46, 0.80, dent=0.0, pinch=0.08),
        crown_ring(0.37, 0.43, 0.96, dent=0.0, pinch=0.14),
        crown_ring(0.28, 0.37, 1.04, dent=0.09, pinch=0.18),
    ]
    tc.add_lofted_poly("Turret_Hat_Crown", c_rings, mat=m_hat, parent=turret, bevel=0.018, smooth=True)
    # Red hat band matching exact crown contour at z=0.715
    hatband_pts = crown_ring(0.448, 0.478, 0.715, dent=0.0, pinch=0.05, segs=32)
    hatband_pts.append(hatband_pts[0])
    tc.add_pipe("Turret_Hat_Band", hatband_pts, radius=0.036, mat=m_red, parent=turret)

    # Rear antenna on right-rear side (+X)
    tc.add_antenna("Turret_Antenna", (0.44, -0.58, 0.48), height=0.68, mat=m_gunmetal, parent=turret)

    # Signature EXPOSED 6-CHAMBER REVOLVER CYLINDER DRUM on turret's LEFT side (-X)
    drum_center = (-0.64, 0.14, 0.27)
    tc.add_cyl_y("Turret_RevolverHousing", 0.13, 0.60, loc=(-0.56, 0.14, 0.27),
                 mat=m_brown, parent=turret, segs=16, bevel=0.012)
    # Main cylinder body
    tc.add_cyl_y("Turret_RevolverDrum", 0.23, 0.44, loc=drum_center,
                 mat=m_steel, parent=turret, segs=24, bevel=0.015)
    # Center pin
    tc.add_cyl_y("Turret_RevolverPin", 0.045, 0.50, loc=drum_center,
                 mat=m_gunmetal, parent=turret, segs=12, bevel=0.004)
    # 6 chamber bores on front & rear faces + flute ribs
    for k in range(6):
        ang = k * math.pi / 3.0 + math.pi / 6.0
        cx = drum_center[0] + math.cos(ang) * 0.142
        cz = drum_center[2] + math.sin(ang) * 0.142
        tc.add_cyl_y(f"Turret_Chamber_{k}", 0.052, 0.455, loc=(cx, drum_center[1], cz),
                     mat=m_gunmetal, parent=turret, segs=14, bevel=0.003)
        # Fluted divider ridges
        ang_f = k * math.pi / 3.0
        fx = drum_center[0] + math.cos(ang_f) * 0.215
        fz = drum_center[2] + math.sin(ang_f) * 0.215
        tc.add_cyl_y(f"Turret_DrumRib_{k}", 0.025, 0.36, loc=(fx, drum_center[1], fz),
                     mat=m_steel, parent=turret, segs=8, bevel=0.004)

    # ---------------- BARREL ----------------
    barrel = tc.make_empty("Barrel", (0, 0.56, 0.27), parent=turret)
    tc.add_cyl_y("Barrel_Mantlet", 0.18, 0.28, loc=(0, 0.02, 0), mat=m_brown, parent=barrel, segs=18, bevel=0.02)
    tc.add_cyl_y("Barrel_Collar", 0.115, 0.22, loc=(0, 0.18, 0), mat=m_steel, parent=barrel, segs=18, bevel=0.01)
    tc.add_cyl_y("Barrel_Tube", 0.072, 1.18, loc=(0, 0.26, 0), mat=m_steel, parent=barrel, segs=20, offset_fwd=True, bevel=0.006)
    tc.add_cyl_y("Barrel_MuzzleBrake", 0.105, 0.26, loc=(0, 1.32, 0), mat=m_gunmetal, parent=barrel, segs=16, offset_fwd=True, bevel=0.012)
    tc.add_cyl_y("Barrel_Bore", 0.056, 0.08, loc=(0, 1.56, 0), mat=m_track, parent=barrel, segs=14, bevel=0.0)
    tc.make_empty("Muzzle", (0, 1.60, 0), parent=barrel)

    stats = tc.save_and_export("Cowboy")
    if render:
        stats["preview"] = tc.render_tank_sheet("Cowboy")
    return stats


# ===========================================================================
# 2. PYRO (Infantry)
# ===========================================================================

def build_pyro(render=True):
    tc.clear_scene()
    m_orange = tc.make_paint_mat("Mat_Pyro_Orange", (0.88, 0.36, 0.08), metallic=0.22, roughness=0.44, grime=0.18, seed=21)
    m_pale_yel = tc.make_paint_mat("Mat_Pyro_PaleYellow", (0.95, 0.78, 0.34), metallic=0.16, roughness=0.46, grime=0.16, seed=22)
    m_red = tc.make_paint_mat("Mat_Pyro_FuelRed", (0.76, 0.14, 0.10), metallic=0.26, roughness=0.38, grime=0.18, seed=23)
    m_gold = tc.make_metal_mat("Mat_Pyro_Gold", (0.92, 0.68, 0.16), metallic=0.82, roughness=0.28, seed=24)
    m_silver = tc.make_metal_mat("Mat_Pyro_Silver", (0.58, 0.61, 0.64), metallic=0.85, roughness=0.30, seed=25)
    m_pipe = tc.make_paint_mat("Mat_Pyro_PipeBlue", (0.36, 0.42, 0.48), metallic=0.45, roughness=0.42, seed=26)
    m_dark = tc.make_metal_mat("Mat_Pyro_Dark", (0.19, 0.20, 0.22), metallic=0.80, roughness=0.42, seed=27)
    m_track = tc.make_rubber_mat("Mat_Pyro_Track", (0.14, 0.13, 0.14), roughness=0.84)
    m_flame = tc.make_emissive_mat("Mat_Pyro_Flame", (1.0, 0.36, 0.03), strength=4.2, base_rgb=(1.0, 0.55, 0.08))
    m_flame_core = tc.make_emissive_mat("Mat_Pyro_FlameCore", (1.0, 0.85, 0.25), strength=5.0)
    m_lamp = tc.make_emissive_mat("Mat_Pyro_Lamp", (1.0, 0.94, 0.72), strength=3.0)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # 5 orange road wheels/side
    for side, sx in (("L", -0.84), ("R", 0.84)):
        tc.build_track_side(f"Hull_Track_{side}", sx, -1.30, 1.30,
                            track_width=0.38, track_height=0.54, n_road_wheels=5,
                            wheel_mat=m_orange, hub_mat=m_pale_yel, track_mat=m_track,
                            parent=hull, front_raise=0.20, rear_raise=0.20)

    # Chassis
    hull_pts = [
        (-1.26, 0.28), (-1.28, 0.74), (-1.08, 0.86),
        (0.76, 0.86), (1.30, 0.60), (1.20, 0.28), (-1.00, 0.24)
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.36, mat=m_orange, parent=hull, bevel=0.03)
    # Signature pale-yellow front nose glacis plate
    tc.add_box("Hull_NosePlate", (1.34, 0.64, 0.11), loc=(0, 0.99, 0.73),
               rot=(math.radians(-24), 0, 0), mat=m_pale_yel, parent=hull, bevel=0.02)
    tc.add_box("Hull_LowerGlacis", (1.34, 0.12, 0.34), loc=(0, 1.24, 0.48),
               rot=(math.radians(18), 0, 0), mat=m_pale_yel, parent=hull, bevel=0.02)

    # Fenders + side stowage canisters
    for side, sx in (("L", -0.84), ("R", 0.84)):
        tc.add_box(f"Hull_Fender_{side}", (0.44, 2.50, 0.08), loc=(sx, 0.0, 0.78),
                   mat=m_orange, parent=hull, bevel=0.02)
        tc.add_box(f"Hull_Skirt_{side}", (0.06, 2.10, 0.28), loc=(sx + (0.20 if sx > 0 else -0.20), -0.02, 0.64),
                   mat=m_orange, parent=hull, bevel=0.015)
        tc.add_box(f"Hull_FenderLip_{side}", (0.44, 0.28, 0.08), loc=(sx, 1.24, 0.68),
                   rot=(math.radians(-38), 0, 0), mat=m_orange, parent=hull, bevel=0.015)
        tc.add_cyl_y(f"Hull_SideTank_{side}", 0.09, 0.56, loc=(sx * 0.92, -0.58, 0.89),
                     mat=m_gold, parent=hull, segs=14, bevel=0.01)
        tc.add_headlight(f"Hull_Headlight_{side}", (sx * 0.94, 1.18, 0.86), m_orange, m_lamp, parent=hull)
        tc.add_tow_hook(f"Hull_TowF_{side}", (sx * 0.54, 1.28, 0.46), m_dark, parent=hull, facing=1.0)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sx * 0.54, -1.28, 0.48), m_dark, parent=hull, facing=-1.0)

    # Rear grilles & twin canisters
    tc.add_vent_grille("Hull_Grille", (0.76, 0.48, 0.05), (0, -0.96, 0.88),
                       frame_mat=m_dark, slat_mat=m_silver, slats=6, parent=hull)
    for side, sx in (("L", -0.34), ("R", 0.34)):
        tc.add_cyl(f"Hull_RearCan_{side}", 0.075, 0.30, loc=(sx, -1.32, 0.62),
                   mat=m_silver, parent=hull, segs=14, bevel=0.01)

    tc.make_empty("VFX_Track_L", (-0.84, -1.10, 0.08), parent=hull)
    tc.make_empty("VFX_Track_R", (0.84, -1.10, 0.08), parent=hull)

    # ---------------- TURRET (Low Triangular A-Frame Wedge) ----------------
    turret = tc.make_empty("Turret", (0, -0.04, 0.86), parent=hull)
    tc.add_cyl("Turret_Ring", 0.58, 0.08, loc=(0, 0, 0.02), mat=m_dark, parent=turret, segs=24)

    bot_ring = [(-0.62, -0.66, 0.04), (0.62, -0.66, 0.04), (0.58, 0.54, 0.04), (-0.58, 0.54, 0.04)]
    mid_ring = [(-0.56, -0.60, 0.28), (0.56, -0.60, 0.28), (0.48, 0.56, 0.24), (-0.48, 0.56, 0.24)]
    top_ring = [(-0.34, -0.46, 0.64), (0.34, -0.46, 0.64), (0.28, 0.44, 0.58), (-0.28, 0.44, 0.58)]
    tc.add_lofted_poly("Turret_Wedge", [bot_ring, mid_ring, top_ring], mat=m_orange, parent=turret, bevel=0.028)
    tc.add_hatch("Turret_Hatch", (0, -0.10, 0.64), radius=0.17, height=0.055, mat=m_orange, rim_mat=m_pale_yel, parent=turret)

    # Twin tilted RED FUEL DRUMS with gold bands, diamond emblems & gray-blue feed pipes
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        drum_loc = (sgn * 0.66, -0.44, 0.46)
        drum_rot = (math.radians(-6), sgn * math.radians(14), 0)
        tc.add_cyl_y(f"Turret_FuelDrum_{side}", 0.25, 0.84, loc=drum_loc, rot=drum_rot,
                     mat=m_red, parent=turret, segs=24, bevel=0.028)
        # Gold clamping bands aligned cleanly along tilted drum axis
        drum_rot_mat = Euler(drum_rot, 'XYZ').to_matrix()
        for boff in (-0.22, 0.22):
            band_pos = Vector(drum_loc) + (drum_rot_mat @ Vector((0, boff, 0)))
            tc.add_cyl_y(f"Turret_DrumBand_{side}_{boff:.2f}", 0.264, 0.068,
                         loc=tuple(band_pos), rot=drum_rot, mat=m_gold, parent=turret, segs=24, bevel=0.008)
        # Gold diamond emblem on outer drum flank
        tc.add_box(f"Turret_DrumDiamond_{side}", (0.04, 0.17, 0.17),
                   loc=(drum_loc[0] + sgn * 0.245, drum_loc[1], drum_loc[2]),
                   rot=(math.radians(45), sgn * math.radians(14), 0),
                   mat=m_gold, parent=turret, bevel=0.006)
        # Curved feed pipe: outer front into hull side + rear loop into deck
        tc.add_pipe(f"Turret_FeedPipeF_{side}",
                    [(sgn * 0.72, -0.10, 0.44), (sgn * 0.88, -0.10, 0.26),
                     (sgn * 0.72, -0.12, 0.08), (sgn * 0.50, -0.12, 0.06)],
                    radius=0.056, mat=m_pipe, parent=turret)
        tc.add_pipe(f"Turret_FeedPipeR_{side}",
                    [(sgn * 0.64, -0.84, 0.44), (sgn * 0.82, -1.04, 0.34),
                     (sgn * 0.78, -1.08, 0.08), (sgn * 0.58, -1.02, 0.04)],
                    radius=0.052, mat=m_pipe, parent=turret)
        tc.make_empty(f"VFX_Fuel_{side}", (drum_loc[0], drum_loc[1], drum_loc[2] + 0.26), parent=turret)

    # ---------------- BARREL (Twin Flamethrower Tubes + Pilot Flame) ----------------
    barrel = tc.make_empty("Barrel", (0, 0.48, 0.38), parent=turret)
    tc.add_box("Barrel_Mantlet", (0.44, 0.28, 0.28), loc=(0, 0.02, 0), mat=m_silver, parent=barrel, bevel=0.035)
    # Twin side-by-side silver tubes
    for side, ox in (("L", -0.095), ("R", 0.095)):
        tc.add_cyl_y(f"Barrel_Tube_{side}", 0.068, 1.05, loc=(ox, 0.14, 0.02),
                     mat=m_silver, parent=barrel, segs=20, offset_fwd=True, bevel=0.008)
    # Dark clamping bands
    for by in (0.42, 0.72):
        tc.add_box(f"Barrel_Clamp_{by:.2f}", (0.34, 0.075, 0.19), loc=(0, by, 0.02),
                   mat=m_dark, parent=barrel, bevel=0.015)
    # Perforated chunky dark muzzle shroud covering twin tubes
    tc.add_box("Barrel_Shroud", (0.36, 0.38, 0.22), loc=(0, 1.12, 0.02),
               mat=m_dark, parent=barrel, bevel=0.055, smooth=True)
    for ox in (-0.095, 0.095):
        tc.add_cyl_y(f"Barrel_Bore_{ox:.2f}", 0.054, 0.08, loc=(ox, 1.29, 0.02),
                     mat=m_track, parent=barrel, segs=14, bevel=0.0)

    # Underslung pilot igniter tube + glowing orange-yellow flame
    tc.add_pipe("Barrel_PilotTube",
                [(0, 0.28, -0.10), (0, 0.88, -0.13), (0, 1.26, -0.14), (0, 1.38, -0.06)],
                radius=0.024, mat=m_silver, parent=barrel)
    tc.add_cyl_y("Barrel_PilotNozzle", 0.036, 0.08, loc=(0, 1.36, -0.06),
                 rot=(math.radians(32), 0, 0), mat=m_dark, parent=barrel, segs=12)
    # Stylized teardrop pilot flame
    tc.add_sphere("Barrel_PilotFlameOuter", 0.075, loc=(0, 1.46, 0.05), scale=(0.75, 0.95, 1.55),
                  mat=m_flame, parent=barrel, segs=14, rings=10)
    tc.add_sphere("Barrel_PilotFlameCore", 0.045, loc=(0, 1.45, 0.03), scale=(0.7, 0.85, 1.35),
                  mat=m_flame_core, parent=barrel, segs=12, rings=8)

    tc.make_empty("VFX_PilotFlame", (0, 1.45, 0.02), parent=barrel)
    tc.make_empty("Muzzle", (0, 1.34, 0.02), parent=barrel)

    stats = tc.save_and_export("Pyro")
    if render:
        stats["preview"] = tc.render_tank_sheet("Pyro")
    return stats


# ===========================================================================
# 3. SLUGGER (Infantry)
# ===========================================================================

def build_slugger(render=True):
    tc.clear_scene()
    m_steel_blue = tc.make_paint_mat("Mat_Slugger_SteelBlue", (0.35, 0.42, 0.48), metallic=0.38, roughness=0.45, grime=0.22, seed=31)
    m_plow_steel = tc.make_metal_mat("Mat_Slugger_Plow", (0.48, 0.53, 0.58), metallic=0.72, roughness=0.38, grime=0.24, seed=32)
    m_yellow = tc.make_paint_mat("Mat_Slugger_Yellow", (0.93, 0.67, 0.12), metallic=0.20, roughness=0.42, grime=0.18, seed=33)
    m_dark_steel = tc.make_metal_mat("Mat_Slugger_DarkSteel", (0.23, 0.25, 0.28), metallic=0.80, roughness=0.38, seed=34)
    m_track = tc.make_rubber_mat("Mat_Slugger_Track", (0.14, 0.14, 0.15), roughness=0.85)
    m_lamp = tc.make_emissive_mat("Mat_Slugger_Lamp", (1.0, 0.94, 0.72), strength=3.0)
    hazard_tex = tc.get_hazard_stripe_tex(freq=7.0, chevron=False)
    chev_tex = tc.get_hazard_stripe_tex(freq=6.0, chevron=True)
    m_hazard = tc.make_image_mat("Mat_Slugger_Hazard", hazard_tex, metallic=0.18, roughness=0.48)
    m_chev = tc.make_image_mat("Mat_Slugger_HazardChev", chev_tex, metallic=0.18, roughness=0.48)

    hull = tc.make_empty("Hull", (0, 0, 0))

    # 5 steel road wheels/side
    for side, sx in (("L", -0.84), ("R", 0.84)):
        tc.build_track_side(f"Hull_Track_{side}", sx, -1.30, 1.15,
                            track_width=0.40, track_height=0.56, n_road_wheels=5,
                            wheel_mat=m_steel_blue, hub_mat=m_dark_steel, track_mat=m_track,
                            parent=hull, front_raise=0.16, rear_raise=0.22)

    # Heavy industrial chassis
    hull_pts = [
        (-1.26, 0.30), (-1.28, 0.82), (-1.08, 0.96),
        (0.62, 0.96), (1.16, 0.62), (1.12, 0.30), (-1.00, 0.24)
    ]
    tc.add_extruded_profile_x("Hull_Chassis", hull_pts, 1.38, mat=m_steel_blue, parent=hull, bevel=0.03)
    # Hazard chevron plate on upper front glacis
    tc.add_decal_quad("Hull_GlacisHazard", 1.24, 0.42, (0, 0.92, 0.84),
                      rot=(math.radians(56), 0, math.pi), mat=m_chev, parent=hull)

    # Armored side skirts + hazard trim strips + side yellow air tanks
    for side, sx in (("L", -0.85), ("R", 0.85)):
        tc.add_box(f"Hull_Fender_{side}", (0.46, 2.40, 0.08), loc=(sx, -0.08, 0.84),
                   mat=m_steel_blue, parent=hull, bevel=0.02)
        tc.add_box(f"Hull_SkirtRear_{side}", (0.09, 1.10, 0.40), loc=(sx + (0.20 if sx > 0 else -0.20), -0.68, 0.68),
                   mat=m_steel_blue, parent=hull, bevel=0.02)
        # Yellow air/hydraulic cylinder on rear deck
        tc.add_cyl_y(f"Hull_AirTank_{side}", 0.105, 0.56, loc=(sx * 0.88, -0.78, 0.98),
                     mat=m_yellow, parent=hull, segs=16, bevel=0.012)
        tc.add_headlight(f"Hull_Headlight_{side}", (sx * 0.90, 0.96, 0.92), m_steel_blue, m_lamp, parent=hull, scale=1.05, square=True)
        tc.add_tow_hook(f"Hull_TowR_{side}", (sx * 0.52, -1.28, 0.50), m_dark_steel, parent=hull, facing=-1.0)

        # Thick gray side push-arms connecting mid-hull to bulldozer plow
        tc.add_box(f"Hull_PlowArm_{side}", (0.14, 1.72, 0.20),
                   loc=(sx * 1.24, 0.66, 0.42), rot=(math.radians(-10), 0, 0),
                   mat=m_plow_steel, parent=hull, bevel=0.022)
        tc.add_cyl_x(f"Hull_PlowPivot_{side}", 0.11, 0.20, loc=(sx * 1.24, -0.14, 0.56),
                     mat=m_dark_steel, parent=hull, segs=16)

    # Massive Scooped Front Bulldozer Plow (concave forward scoop facing +Y, NO rear drill!)
    plow_profile = [
        (-0.22, 0.04), (0.20, 0.04), (0.14, 0.16),
        (-0.02, 0.36), (-0.06, 0.62), (0.08, 0.88),
        (-0.08, 0.88), (-0.24, 0.58), (-0.26, 0.22)
    ]
    tc.add_extruded_profile_x("Hull_PlowBlade", plow_profile, 2.38,
                              loc=(0, 1.62, 0.0), mat=m_plow_steel, parent=hull, bevel=0.025)
    # Hazard stripe strip flush along lower blade face
    tc.add_box("Hull_PlowHazardBar", (2.28, 0.045, 0.15), loc=(0, 1.72, 0.17),
               rot=(math.radians(-22), 0, 0), mat=m_hazard, parent=hull, bevel=0.006)
    # 7 riveted cutting teeth along bottom edge
    for i in range(7):
        tx = -0.96 + i * (1.92 / 6.0)
        tc.add_box(f"Hull_PlowTooth_{i}", (0.16, 0.18, 0.11),
                   loc=(tx, 1.84, 0.06), mat=m_plow_steel, parent=hull, bevel=0.015)

    # Rear radiator grilles
    for side, sx in (("L", -0.34), ("R", 0.34)):
        tc.add_vent_grille(f"Hull_RearGrille_{side}", (0.50, 0.46, 0.06), (sx, -1.04, 0.96),
                           frame_mat=m_dark_steel, slat_mat=m_plow_steel, slats=6, parent=hull)

    tc.make_empty("VFX_Track_L", (-0.84, -1.10, 0.08), parent=hull)
    tc.make_empty("VFX_Track_R", (0.84, -1.10, 0.08), parent=hull)

    # ---------------- TURRET (Boxy Bright Yellow with Hazard Stripes) ----------------
    turret = tc.make_empty("Turret", (0, -0.02, 0.96), parent=hull)
    tc.add_cyl("Turret_Ring", 0.62, 0.08, loc=(0, 0, 0.03), mat=m_dark_steel, parent=turret, segs=24)

    # Faceted boxy yellow turret hull
    t_bot = [(-0.62, -0.68, 0.06), (0.62, -0.68, 0.06), (0.58, 0.56, 0.06), (-0.58, 0.56, 0.06)]
    t_mid = [(-0.64, -0.72, 0.34), (0.64, -0.72, 0.34), (0.56, 0.60, 0.34), (-0.56, 0.60, 0.34)]
    t_top = [(-0.48, -0.58, 0.66), (0.48, -0.58, 0.66), (0.42, 0.48, 0.66), (-0.42, 0.48, 0.66)]
    tc.add_lofted_poly("Turret_Body", [t_bot, t_mid, t_top], mat=m_yellow, parent=turret, bevel=0.032)

    # Side dark steel trunnion mounts
    tc.add_cyl_x("Turret_Trunnion", 0.19, 1.38, loc=(0, 0.38, 0.36), mat=m_steel_blue, parent=turret, segs=18, bevel=0.015)
    # Rounded yellow cupola hatch on top
    tc.add_hatch("Turret_Cupola", (0, -0.14, 0.67), radius=0.25, height=0.10,
                 mat=m_yellow, rim_mat=m_dark_steel, parent=turret)
    # Rear hazard stripe plate on turret bustle
    tc.add_box("Turret_RearHazard", (0.86, 0.06, 0.30), loc=(0, -0.69, 0.38),
               rot=(math.radians(-18), 0, 0), mat=m_hazard, parent=turret, bevel=0.008)
    # Left optic blister
    tc.add_box("Turret_Optic", (0.20, 0.22, 0.16), loc=(-0.54, 0.26, 0.48),
               mat=m_dark_steel, parent=turret, bevel=0.018)

    # ---------------- BARREL (Short Thick Barrel + Ported Yellow Muzzle Brake) ----------------
    barrel = tc.make_empty("Barrel", (0, 0.50, 0.36), parent=turret)
    tc.add_cyl_y("Barrel_Mantlet", 0.22, 0.26, loc=(0, 0.02, 0), mat=m_yellow, parent=barrel, segs=20, bevel=0.02)
    tc.add_cyl_y("Barrel_Sleeve", 0.14, 0.72, loc=(0, 0.14, 0), mat=m_dark_steel, parent=barrel, segs=20, offset_fwd=True, bevel=0.01)
    tc.add_cyl_y("Barrel_Brake", 0.185, 0.36, loc=(0, 0.84, 0), mat=m_yellow, parent=barrel, segs=20, offset_fwd=True, bevel=0.02)
    tc.add_cyl_y("Barrel_Bore", 0.105, 0.09, loc=(0, 1.18, 0), mat=m_track, parent=barrel, segs=16, bevel=0.0)
    # Side vent ports
    tc.add_cyl_x("Barrel_SidePort", 0.065, 0.39, loc=(0, 1.02, 0), mat=m_track, parent=barrel, segs=14, bevel=0.0)
    tc.make_empty("Muzzle", (0, 1.24, 0), parent=barrel)

    stats = tc.save_and_export("Slugger")
    if render:
        stats["preview"] = tc.render_tank_sheet("Slugger")
    return stats
