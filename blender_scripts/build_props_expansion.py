"""
Modular Arena Prop Kit — Expansion Pack (10 New Props, 12 GLB exports).
Matches existing 14-piece kit and polished 10-tank art direction:
  - Clean solid base colors (~65% less mottled noise)
  - Synchronized 512x512 PBR maps (BaseColor, Roughness, Normal, Metallic, Emission)
  - Light beveled edges, crisp dark seams, small consistent 3D rivets/bolts
  - Origin (0, 0, 0) strictly at bottom-center (Z = 0) on a 1m / 1-tile grid

Exports all GLBs into:
  C:\\Users\\ialex\\.gemini\\antigravity\\scratch\\tank_game_3d\\assets\\props\\
"""

import math
import os
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
import tank_common as tc
import build_props as bp


# ---------------------------------------------------------------------------
# Specialized Expansion Textures (Chain-link alpha grid, Supply chevron pad)
# ---------------------------------------------------------------------------

def _get_chainlink_tex():
    name = "tex_prop_chainlink"
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    h = w = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    freq = 10.0
    d1 = np.abs(((xx + yy) * freq) % 1.0 - 0.5)
    d2 = np.abs(((xx - yy) * freq) % 1.0 - 0.5)
    wire = ((d1 > 0.40) | (d2 > 0.40)).astype(np.float32)
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    rgb[:] = np.array((0.46, 0.50, 0.54), dtype=np.float32)
    return tc._save_rgba_png(name, np.concatenate([rgb, wire[..., None]], axis=-1), colorspace='sRGB')


def _get_supply_pad_tex():
    name = "tex_prop_supply_pad"
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    h = w = 512
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    cx, cy = xx - 0.5, yy - 0.5
    # Crisp dark slate octagon interior
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    rgb[:] = np.array((0.24, 0.27, 0.30), dtype=np.float32)
    yel = np.array((0.96, 0.78, 0.14), dtype=np.float32)
    wht = np.array((0.88, 0.90, 0.92), dtype=np.float32)
    # Dashed hazard ring around perimeter
    r = np.sqrt(cx * cx + cy * cy)
    ang = (np.degrees(np.arctan2(cy, cx)) + 360.0) % 360.0
    ring = (r > 0.36) & (r < 0.44) & ((np.floor(ang / 18.0) % 2) == 0)
    rgb[ring] = yel
    # Thin white inner circle
    inner = (r > 0.30) & (r < 0.32)
    rgb[inner] = wht
    # Bold painted supply double-chevron / ammo arrow centered
    for cy_off in (-0.06, 0.09):
        edge = (0.04 + cy_off) - np.abs(cx) * 0.85
        chev = (np.abs(cy - edge) < 0.042) & (np.abs(cx) < 0.18)
        rgb[chev] = yel
    alpha = np.ones((h, w, 1), dtype=np.float32)
    return tc._save_rgba_png(name, np.concatenate([rgb, alpha], axis=-1), colorspace='sRGB')


def _get_container_stencil_tex():
    name = "tex_prop_container_stencil"
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    h = w = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    rgb[:] = np.array((0.92, 0.94, 0.95), dtype=np.float32)
    # Crisp horizontal industrial barcode/stripe bands
    stripe = (((yy > 0.18) & (yy < 0.32)) | ((yy > 0.68) & (yy < 0.82))).astype(np.float32)
    blk = (((xx > 0.10) & (xx < 0.44)) | ((xx > 0.56) & (xx < 0.88))).astype(np.float32)
    alpha = (stripe * blk)[..., None]
    return tc._save_rgba_png(name, np.concatenate([rgb, alpha], axis=-1), colorspace='sRGB')


def _ext_mats():
    M = bp._mats()
    M.update({
        "white": tc.make_paint_mat("Mat_Exp_White", (0.86, 0.88, 0.89), metallic=0.14, roughness=0.40, grime=0.10, seed=301),
        "slate_blue": bp._make_corrugated_mat("Mat_Exp_SlateBlue", (0.24, 0.39, 0.54), ribs=18),
        "slate_flat": tc.make_paint_mat("Mat_Exp_SlateFlat", (0.22, 0.36, 0.50), metallic=0.35, roughness=0.42, grime=0.10, seed=302),
        "mustard": tc.make_paint_mat("Mat_Exp_Mustard", (0.82, 0.62, 0.16), metallic=0.18, roughness=0.44, grime=0.12, seed=303),
        "gunmetal": tc.make_metal_mat("Mat_Exp_Gunmetal", (0.24, 0.26, 0.28), metallic=0.82, roughness=0.38, seed=304),
        "tire": tc.make_rubber_mat("Mat_Exp_Tire", (0.11, 0.11, 0.12), roughness=0.88),
        "glass_tint": tc.make_glass_mat("Mat_Exp_TintGlass", (0.30, 0.52, 0.62), alpha=0.48, roughness=0.08),
        "amber": tc.make_emissive_mat("Mat_Exp_Amber", (1.0, 0.62, 0.08), strength=3.4),
        "led_cyan": tc.make_emissive_mat("Mat_Exp_LedCyan", (0.18, 0.90, 1.0), strength=3.2),
        "led_green": tc.make_emissive_mat("Mat_Exp_LedGreen", (0.26, 0.98, 0.34), strength=3.2),
        "chainlink": tc.make_image_mat("Mat_Exp_ChainLink", _get_chainlink_tex(), metallic=0.65, roughness=0.36, alpha_clip=True),
        "supply_pad": tc.make_image_mat("Mat_Exp_SupplyPad", _get_supply_pad_tex(), metallic=0.15, roughness=0.58),
        "stencil": tc.make_image_mat("Mat_Exp_Stencil", _get_container_stencil_tex(), metallic=0.10, roughness=0.48, alpha_clip=True),
    })
    return M


def _make_ibeam(name, length, width, depth, mat, parent, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Build a crisp gunmetal I-beam aligned along local Y axis."""
    bm = bmesh.new()
    fl_t = depth * 0.18
    web_t = width * 0.26
    parts = [
        ((width, length, fl_t), (0, 0, (depth - fl_t) * 0.5)),
        ((width, length, fl_t), (0, 0, -(depth - fl_t) * 0.5)),
        ((web_t, length, depth - fl_t * 2.0), (0, 0, 0)),
    ]
    for (sx, sy, sz), (ox, oy, oz) in parts:
        bmesh.ops.create_cube(
            bm, size=1.0,
            matrix=Matrix.Translation((ox, oy, oz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
        )
    return tc.finalize_bmesh(name, bm, mat=mat, parent=parent, loc=loc, rot=rot, bevel=0.008, smooth=False)


def _add_tire(name, outer_r, inner_r, width, loc, rot, mat, parent):
    """Chunky tractor tire built from torus-like profile with tread ribs."""
    bm = bmesh.new()
    segs, prof = 22, 10
    mid_r = (outer_r + inner_r) * 0.5
    tube_rx = width * 0.5
    tube_rr = (outer_r - inner_r) * 0.5
    rings = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        rib = 0.022 if (i % 2 == 0) else 0.0
        ring = []
        for j in range(prof):
            b = 2.0 * math.pi * j / prof
            rad = mid_r + math.cos(b) * (tube_rr + (rib if math.cos(b) > 0.25 else 0.0))
            zz = math.sin(b) * tube_rx
            ring.append(bm.verts.new((ca * rad, sa * rad, zz)))
        rings.append(ring)
    for i in range(segs):
        r0, r1 = rings[i], rings[(i + 1) % segs]
        for j in range(prof):
            jn = (j + 1) % prof
            bm.faces.new([r0[j], r1[j], r1[jn], r0[jn]])
    return tc.finalize_bmesh(name, bm, mat=mat, parent=parent, loc=loc, rot=rot, bevel=0.0, smooth=True)


# ---------------------------------------------------------------------------
# A. Industrial Infrastructure & Map Landmarks (4 Props)
# ---------------------------------------------------------------------------

def build_fuel_storage_tank():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("fuel_storage_tank", (0, 0, 0))
    # 3x1.5 tiles horizontal white/light-gray silo on 2 dark steel cradle supports
    tc.add_box("Silo_Pad", (2.96, 1.46, 0.14), loc=(0, 0, 0.07), mat=M["conc_dark"], parent=root, bevel=0.025)
    for sx in (-0.86, 0.86):
        tc.add_box(f"Silo_Cradle_{sx:.2f}", (0.28, 1.20, 0.56), loc=(sx, 0, 0.42),
                   mat=M["gunmetal"], parent=root, bevel=0.025)
        tc.add_box(f"Silo_Strap_{sx:.2f}", (0.14, 1.28, 0.10), loc=(sx, 0, 0.94),
                   mat=M["steel_dark"], parent=root, bevel=0.01)
    # Main horizontal cylinder along X
    tc.add_cyl_x("Silo_Body", 0.56, 2.38, loc=(0, 0, 0.98), segs=28, mat=M["white"], parent=root, bevel=0.03)
    for sx in (-1.19, 1.19):
        tc.add_sphere(f"Silo_EndCap_{sx:.1f}", 0.56, loc=(sx, 0, 0.98), scale=(0.36, 1.0, 1.0),
                      segs=24, rings=12, mat=M["white"], parent=root)
    # Bold red hazard stripe center band + steel clamping bands
    tc.add_cyl_x("Silo_RedBand", 0.572, 0.46, loc=(0, 0, 0.98), segs=28, mat=M["red"], parent=root, bevel=0.01)
    for bx in (-0.86, -0.25, 0.25, 0.86):
        tc.add_cyl_x(f"Silo_Ring_{bx:.2f}", 0.578, 0.06, loc=(bx, 0, 0.98), segs=28, mat=M["steel_dark"], parent=root, bevel=0.006)
    # Top inspection hatch & rivets
    tc.add_hatch("Silo_TopHatch", (0, 0, 1.56), radius=0.18, height=0.06, mat=M["steel"], rim_mat=M["steel_dark"], parent=root)
    # Side valve pipe + red handwheel + pressure gauge
    tc.add_pipe("Silo_ValvePipe", [(1.24, 0.0, 0.78), (1.40, 0.0, 0.78), (1.40, 0.0, 0.26)],
                radius=0.045, mat=M["steel"], parent=root)
    w_pts = [(1.40 + math.cos(a) * 0.13, -0.11, 0.56 + math.sin(a) * 0.13) for a in [2 * math.pi * i / 14 for i in range(15)]]
    tc.add_pipe("Silo_Handwheel", w_pts, radius=0.018, mat=M["red"], parent=root)
    tc.add_cyl_y("Silo_Gauge", 0.085, 0.06, loc=(0.56, 0.58, 1.06), segs=16, mat=M["steel_dark"], parent=root, bevel=0.008)
    tc.add_cyl_y("Silo_GaugeFace", 0.066, 0.02, loc=(0.56, 0.61, 1.06), segs=16, mat=M["white"], parent=root, bevel=0.002)
    return bp._export_prop("fuel_storage_tank"), bp._render_prop_thumb("fuel_storage_tank")


def build_shipping_container():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("shipping_container", (0, 0, 0))
    # 3x1.5 tiles slate-blue corrugated steel cargo container (~1.5m tall)
    tc.add_box("Cont_Body", (2.94, 1.44, 1.38), loc=(0, 0, 0.74), mat=M["slate_blue"], parent=root, bevel=0.02)
    # Corner beams & 8 casting blocks
    for sx in (-1.45, 1.45):
        for sy in (-0.70, 0.70):
            tc.add_box(f"Cont_Post_{sx:.1f}_{sy:.1f}", (0.12, 0.12, 1.46), loc=(sx, sy, 0.73),
                       mat=M["slate_flat"], parent=root, bevel=0.015)
            for sz in (0.08, 1.42):
                tc.add_box(f"Cont_Cast_{sx:.1f}_{sy:.1f}_{sz:.1f}", (0.16, 0.16, 0.16), loc=(sx, sy, sz),
                           mat=M["gunmetal"], parent=root, bevel=0.012)
    # Top/bottom longitudinal steel rails
    for sy in (-0.70, 0.70):
        for sz in (0.06, 1.44):
            tc.add_box(f"Cont_Rail_{sy:.1f}_{sz:.1f}", (2.92, 0.12, 0.11), loc=(0, sy, sz),
                       mat=M["slate_flat"], parent=root, bevel=0.012)
    # Roof corrugation ribs
    tc.add_box("Cont_Roof", (2.86, 1.36, 0.06), loc=(0, 0, 1.45), mat=M["slate_flat"], parent=root, bevel=0.01)
    # White industrial stencil stripes on both long sides
    for sgn in (-1, 1):
        tc.add_decal_quad(f"Cont_Stencil_{sgn}", 2.20, 0.42, (0, sgn * 0.728, 0.92),
                          (0, 0, 0 if sgn > 0 else math.pi), M["stencil"], parent=root)
    # End cargo double-door lock bars (+X end)
    for dy in (-0.28, -0.10, 0.10, 0.28):
        tc.add_cyl(f"Cont_DoorBar_{dy:.2f}", 0.020, 1.24, loc=(1.495, dy, 0.74), segs=10, mat=M["steel"], parent=root, bevel=0.002)
    return bp._export_prop("shipping_container"), bp._render_prop_thumb("shipping_container")


def build_guard_booth():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("guard_booth", (0, 0, 0))
    # 1.5x1.5 tiles armored checkpoint kiosk
    tc.add_box("Booth_Base", (1.50, 1.50, 0.14), loc=(0, 0, 0.07), mat=M["steel_dark"], parent=root, bevel=0.025)
    tc.add_box("Booth_LowerWall", (1.28, 1.28, 0.92), loc=(0, 0, 0.60), mat=M["conc"], parent=root, bevel=0.028)
    tc.add_box("Booth_HazBand", (1.30, 1.30, 0.14), loc=(0, 0, 0.30), mat=M["hazard"], parent=root, bevel=0.01)
    # Recessed tinted glass wrap-around window + 4 corner mullions
    tc.add_box("Booth_Window", (1.18, 1.18, 0.56), loc=(0, 0, 1.34), mat=M["glass_tint"], parent=root, bevel=0.015)
    for sx in (-0.58, 0.58):
        for sy in (-0.58, 0.58):
            tc.add_box(f"Booth_Mullion_{sx:.1f}_{sy:.1f}", (0.14, 0.14, 0.60), loc=(sx, sy, 1.34),
                       mat=M["steel_dark"], parent=root, bevel=0.012)
    # Sloped overhanging roof + amber beacon light
    r_bot = [(-0.84, -0.84, 1.62), (0.84, -0.84, 1.62), (0.84, 0.84, 1.62), (-0.84, 0.84, 1.62)]
    r_top = [(-0.70, -0.70, 1.88), (0.70, -0.70, 1.88), (0.70, 0.70, 1.88), (-0.70, 0.70, 1.88)]
    tc.add_lofted_poly("Booth_Roof", [r_bot, r_top], mat=M["gunmetal"], parent=root, bevel=0.03)
    tc.add_cyl("Booth_BeaconBase", 0.10, 0.08, loc=(0.34, 0.34, 1.92), mat=M["steel_dark"], parent=root, segs=14)
    tc.add_sphere("Booth_Beacon", 0.085, loc=(0.34, 0.34, 2.02), scale=(1.0, 1.0, 1.25), mat=M["amber"], parent=root)
    return bp._export_prop("guard_booth"), bp._render_prop_thumb("guard_booth")


def build_watchtower_base():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("watchtower_base", (0, 0, 0))
    # 2x2 tiles sturdy steel lookout tower
    tc.add_box("Tower_Pad", (2.00, 2.00, 0.14), loc=(0, 0, 0.07), mat=M["conc_dark"], parent=root, bevel=0.025)
    # 4 corner steel legs
    for sx in (-0.78, 0.78):
        for sy in (-0.78, 0.78):
            tc.add_box(f"Tower_Leg_{sx:.1f}_{sy:.1f}", (0.16, 0.16, 1.92), loc=(sx, sy, 1.08),
                       mat=M["gunmetal"], parent=root, bevel=0.015)
            tc.add_box(f"Tower_Foot_{sx:.1f}_{sy:.1f}", (0.28, 0.28, 0.08), loc=(sx, sy, 0.18),
                       mat=M["steel_dark"], parent=root, bevel=0.01)
    # Cross-bracing X-struts on all 4 sides
    for rot_z in (0, math.pi * 0.5, math.pi, -math.pi * 0.5):
        rm = Matrix.Rotation(rot_z, 4, 'Z')
        for tilt in (math.radians(44), math.radians(-44)):
            p = rm @ Vector((0, 0.78, 1.04))
            tc.add_box(f"Tower_Brace_{rot_z:.1f}_{tilt:.2f}", (1.92, 0.06, 0.07), loc=tuple(p),
                       rot=(0, tilt, rot_z), mat=M["steel"], parent=root, bevel=0.008)
    # Grated upper platform + low armored half-wall railing
    tc.add_box("Tower_Deck", (1.96, 1.96, 0.16), loc=(0, 0, 2.06), mat=M["steel_dark"], parent=root, bevel=0.022)
    tc.add_vent_grille("Tower_Grate", (1.56, 1.56, 0.04), (0, 0, 2.15),
                       frame_mat=M["steel_dark"], slat_mat=M["steel"], slats=10, parent=root)
    for sgn in (-1, 1):
        tc.add_box(f"Tower_RailX_{sgn}", (1.94, 0.10, 0.52), loc=(0, sgn * 0.92, 2.40), mat=M["olive"], parent=root, bevel=0.016)
        tc.add_box(f"Tower_RailY_{sgn}", (0.10, 1.84, 0.52), loc=(sgn * 0.92, 0, 2.40), mat=M["olive"], parent=root, bevel=0.016)
    # Spotlight mount on front-right corner
    tc.add_cyl("Tower_SpotPost", 0.045, 0.42, loc=(0.74, 0.74, 2.74), mat=M["gunmetal"], parent=root, segs=10)
    tc.add_cyl_y("Tower_SpotHead", 0.13, 0.24, loc=(0.74, 0.80, 2.98), rot=(math.radians(-18), 0, math.radians(-22)),
                 mat=M["steel_dark"], parent=root, segs=16, bevel=0.012)
    tc.add_cyl_y("Tower_SpotLens", 0.10, 0.04, loc=(0.78, 0.91, 2.94), rot=(math.radians(-18), 0, math.radians(-22)),
                 mat=M["lamp"], parent=root, segs=14, bevel=0.005)
    return bp._export_prop("watchtower_base"), bp._render_prop_thumb("watchtower_base")


# ---------------------------------------------------------------------------
# B. Tactical Cover & Battlefield Obstacles (3 Props -> 5 GLBs)
# ---------------------------------------------------------------------------

def build_czech_hedgehog_intact():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("czech_hedgehog_intact", (0, 0, 0))
    # 1x1 tile 3 riveted gunmetal I-beams crossed at center with hazard tips
    angles = [
        (math.radians(36), 0, math.radians(0)),
        (math.radians(36), 0, math.radians(120)),
        (math.radians(36), 0, math.radians(240)),
    ]
    for i, rot in enumerate(angles):
        _make_ibeam(f"Hedge_Beam_{i}", 1.48, 0.16, 0.18, M["gunmetal"], root, loc=(0, 0, 0.56), rot=rot)
        rm = Euler(rot, 'XYZ').to_matrix()
        for end_sgn in (-1, 1):
            tip = Vector((0, 0, 0.56)) + (rm @ Vector((0, end_sgn * 0.66, 0)))
            tc.add_box(f"Hedge_Tip_{i}_{end_sgn}", (0.17, 0.18, 0.19), loc=tuple(tip), rot=rot,
                       mat=M["hazard"], parent=root, bevel=0.008)
    # Center bolted gusset plate
    tc.add_box("Hedge_Hub", (0.28, 0.28, 0.28), loc=(0, 0, 0.56), mat=M["steel_dark"], parent=root, bevel=0.02)
    return bp._export_prop("czech_hedgehog_intact"), bp._render_prop_thumb("czech_hedgehog_intact")


def build_czech_hedgehog_rubble():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("czech_hedgehog_rubble", (0, 0, 0))
    # Bent scrap beams resting flat on ground so tanks drive smoothly over
    scraps = [
        ((-0.18, 0.08, 0.09), (0, math.radians(8), math.radians(28)), 1.05),
        ((0.24, -0.14, 0.10), (math.radians(6), math.radians(-10), math.radians(-42)), 0.88),
        ((-0.08, -0.22, 0.08), (0, math.radians(4), math.radians(82)), 0.72),
    ]
    for i, (loc, rot, ln) in enumerate(scraps):
        _make_ibeam(f"HedgeRubble_{i}", ln, 0.16, 0.16, M["gunmetal"], root, loc=loc, rot=rot)
    tc.add_box("HedgeRubble_Tip", (0.17, 0.18, 0.18), loc=(-0.56, 0.26, 0.09),
               rot=(0, 0, math.radians(28)), mat=M["hazard"], parent=root, bevel=0.008)
    return bp._export_prop("czech_hedgehog_rubble"), bp._render_prop_thumb("czech_hedgehog_rubble")


def build_chain_link_fence_intact():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("chain_link_fence_intact", (0, 0, 0))
    # 2 tiles wide x 1 tile tall security fence with concrete footing posts & see-through mesh
    for sx in (-0.94, 0.0, 0.94):
        tc.add_box(f"Fence_Foot_{sx:.2f}", (0.20, 0.22, 0.14), loc=(sx, 0, 0.07),
                   mat=M["conc_dark"], parent=root, bevel=0.016)
        tc.add_cyl(f"Fence_Post_{sx:.2f}", 0.042, 0.94, loc=(sx, 0, 0.57), segs=12,
                   mat=M["steel"], parent=root, bevel=0.004)
        tc.add_sphere(f"Fence_Cap_{sx:.2f}", 0.052, loc=(sx, 0, 1.05), scale=(1, 1, 0.65),
                      mat=M["steel_dark"], parent=root)
    tc.add_cyl_x("Fence_TopRail", 0.032, 1.92, loc=(0, 0, 0.98), segs=12, mat=M["steel"], parent=root)
    tc.add_cyl_x("Fence_BotRail", 0.026, 1.92, loc=(0, 0, 0.18), segs=10, mat=M["steel"], parent=root)
    # Alpha-cutout diamond grid mesh panel
    tc.add_decal_quad("Fence_Mesh_F", 1.88, 0.78, (0, 0.0, 0.58), (0, 0, 0), M["chainlink"], parent=root)
    tc.add_decal_quad("Fence_Mesh_B", 1.88, 0.78, (0, -0.004, 0.58), (0, 0, math.pi), M["chainlink"], parent=root)
    return bp._export_prop("chain_link_fence_intact"), bp._render_prop_thumb("chain_link_fence_intact")


def build_chain_link_fence_rubble():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("chain_link_fence_rubble", (0, 0, 0))
    # Crushed concrete footings + fallen bent top rail + crumpled mesh on ground
    for sx in (-0.94, 0.94):
        tc.add_box(f"FenceR_Foot_{sx:.2f}", (0.20, 0.22, 0.14), loc=(sx, 0, 0.07),
                   mat=M["conc_dark"], parent=root, bevel=0.016)
    tc.add_cyl_x("FenceR_FallenRail", 0.032, 1.84, loc=(0, 0.24, 0.06), segs=10, mat=M["steel"], parent=root)
    tc.add_cyl("FenceR_BentPost", 0.040, 0.72, loc=(-0.90, 0.18, 0.14),
               rot=(math.radians(74), 0, math.radians(-16)), segs=10, mat=M["steel"], parent=root)
    tc.add_decal_quad("FenceR_MeshFlat", 1.72, 0.56, (0.04, 0.16, 0.035),
                      (math.radians(-86), 0, math.radians(6)), M["chainlink"], parent=root)
    return bp._export_prop("chain_link_fence_rubble"), bp._render_prop_thumb("chain_link_fence_rubble")


def build_tire_stack_barrier():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("tire_stack_barrier", (0, 0, 0))
    # 1.5x1 tile curb pad + 5 chunky matte-black tractor tires stacked & strapped
    tc.add_box("Tire_Pad", (1.56, 0.96, 0.10), loc=(0, 0, 0.05), mat=M["conc_dark"], parent=root, bevel=0.02)
    tires = [
        ((-0.40, 0.0, 0.24), (0, 0, 0)),
        ((0.40, 0.0, 0.24), (0, 0, 0.3)),
        ((-0.36, 0.04, 0.52), (0.06, -0.05, 0.4)),
        ((0.36, -0.04, 0.52), (-0.05, 0.06, 0.1)),
        ((0.0, 0.0, 0.78), (0.04, 0.03, 0.5)),
    ]
    for i, (loc, rot) in enumerate(tires):
        _add_tire(f"Tire_{i}", 0.37, 0.18, 0.27, loc, rot, M["tire"], root)
    # Slim yellow steel retention straps hugging outside edges of both tire stacks
    for sx in (-0.40, 0.40):
        tc.add_box(f"Tire_Strap_{sx:.2f}", (0.06, 0.78, 0.58), loc=(sx, 0, 0.39),
                   mat=M["yellow"], parent=root, bevel=0.008)
        tc.add_box(f"Tire_StrapCut_{sx:.2f}", (0.08, 0.62, 0.48), loc=(sx, 0, 0.39),
                   mat=M["tire"], parent=root, bevel=0.006)
    return bp._export_prop("tire_stack_barrier"), bp._render_prop_thumb("tire_stack_barrier")


# ---------------------------------------------------------------------------
# C. Interactive / Dynamic Arena Props (3 Props)
# ---------------------------------------------------------------------------

def build_supply_drop_pad():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("supply_drop_pad", (0, 0, 0))
    # 2x2 tiles flat octagonal resupply pad with recessed corner LEDs & chevron stencil
    tc.add_cyl("Pad_Base", 1.06, 0.12, loc=(0, 0, 0.06), segs=8, mat=M["conc_dark"], parent=root, bevel=0.025, smooth=False)
    tc.add_cyl("Pad_Trim", 0.96, 0.04, loc=(0, 0, 0.13), segs=8, mat=M["steel_dark"], parent=root, bevel=0.01, smooth=False)
    # Top decal plate cleanly mapped [0..1]
    tc.add_decal_quad("Pad_DeckGraphic", 1.48, 1.48, (0, 0, 0.155),
                      (math.radians(-90), 0, 0), M["supply_pad"], parent=root)
    # 4 recessed corner LED indicator beacons
    for i in range(4):
        ang = math.radians(45 + i * 90)
        lx, ly = math.cos(ang) * 0.88, math.sin(ang) * 0.88
        tc.add_box(f"Pad_LedBase_{i}", (0.16, 0.16, 0.05), loc=(lx, ly, 0.135),
                   rot=(0, 0, ang), mat=M["steel_dark"], parent=root, bevel=0.006)
        tc.add_box(f"Pad_Led_{i}", (0.10, 0.10, 0.04), loc=(lx, ly, 0.152),
                   rot=(0, 0, ang), mat=M["led_cyan"], parent=root, bevel=0.005)
    return bp._export_prop("supply_drop_pad"), bp._render_prop_thumb("supply_drop_pad")


def build_generator_unit():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("generator_unit", (0, 0, 0))
    # 2x1 tile muted mustard-yellow & gunmetal backup generator
    tc.add_box("Gen_Skid", (1.96, 0.96, 0.14), loc=(0, 0, 0.07), mat=M["gunmetal"], parent=root, bevel=0.022)
    tc.add_box("Gen_Body", (1.76, 0.84, 0.88), loc=(-0.02, 0, 0.58), mat=M["mustard"], parent=root, bevel=0.032)
    tc.add_box("Gen_Roof", (1.84, 0.90, 0.10), loc=(-0.02, 0, 1.06), mat=M["gunmetal"], parent=root, bevel=0.022)
    # Louvered side vents + riveted service door + green power indicator
    for sgn in (-1, 1):
        for vi in range(4):
            tc.add_box(f"Gen_Louver_{sgn}_{vi}", (0.58, 0.04, 0.05), loc=(-0.44, sgn * 0.425, 0.40 + vi * 0.12),
                       mat=M["steel_dark"], parent=root, bevel=0.004)
        tc.add_box(f"Gen_Door_{sgn}", (0.64, 0.04, 0.62), loc=(0.38, sgn * 0.425, 0.58),
                   mat=M["gunmetal"], parent=root, bevel=0.01)
    tc.add_rivets("Gen_DoorBolts",
                  [(0.12, 0.45, 0.82), (0.64, 0.45, 0.82), (0.12, 0.45, 0.34), (0.64, 0.45, 0.34)],
                  radius=0.015, mat=M["steel"], parent=root)
    # Glowing green power indicator LED on control panel
    tc.add_box("Gen_PowerLED", (0.12, 0.04, 0.08), loc=(0.56, 0.448, 0.78), mat=M["led_green"], parent=root, bevel=0.006)
    # Exhaust stack + muffler
    tc.add_cyl("Gen_Muffler", 0.11, 0.42, loc=(-0.54, 0.0, 1.24), rot=(0, math.pi * 0.5, 0),
               mat=M["steel_dark"], parent=root, segs=16, bevel=0.012)
    tc.add_cyl("Gen_Stack", 0.048, 0.44, loc=(-0.72, 0.0, 1.46), mat=M["steel"], parent=root, segs=12)
    return bp._export_prop("generator_unit"), bp._render_prop_thumb("generator_unit")


def build_dumpster_industrial():
    tc.clear_scene()
    M = _ext_mats()
    root = tc.make_empty("dumpster_industrial", (0, 0, 0))
    # 2x1 tile dark olive-green sloped-lid waste dumpster with casters & ajar hinged lid
    for sx in (-0.78, 0.78):
        for sy in (-0.34, 0.34):
            tc.add_cyl_x(f"Dump_Wheel_{sx:.2f}_{sy:.2f}", 0.085, 0.07, loc=(sx, sy, 0.085),
                         segs=14, mat=M["tire"], parent=root, bevel=0.008)
            tc.add_box(f"Dump_Fork_{sx:.2f}_{sy:.2f}", (0.10, 0.10, 0.10), loc=(sx, sy, 0.16),
                       mat=M["steel_dark"], parent=root, bevel=0.008)
    # Sloped body (higher at rear -Y, lower at front +Y)
    prof = [(-0.48, 0.18), (0.48, 0.18), (0.50, 0.90), (-0.48, 1.12)]
    tc.add_extruded_profile_x("Dump_Body", prof, 1.92, mat=M["olive"], parent=root, bevel=0.025)
    # Ribbed horizontal reinforcement rails on front & rear + fork pockets on sides
    for sz in (0.40, 0.70):
        tc.add_box(f"Dump_RibF_{sz:.2f}", (1.96, 0.05, 0.08), loc=(0, 0.495, sz), mat=M["steel_dark"], parent=root, bevel=0.008)
        tc.add_box(f"Dump_RibR_{sz:.2f}", (1.96, 0.05, 0.08), loc=(0, -0.495, sz), mat=M["steel_dark"], parent=root, bevel=0.008)
    for sgn in (-1, 1):
        tc.add_box(f"Dump_Pocket_{sgn}", (0.08, 0.24, 0.16), loc=(sgn * 0.98, 0.0, 0.56),
                   mat=M["steel_dark"], parent=root, bevel=0.01)
    # Hinged dark steel lids (left closed along slope, right slightly ajar!)
    tc.add_box("Dump_Lid_L", (0.93, 1.02, 0.07), loc=(-0.47, 0.02, 1.05),
               rot=(math.radians(-12.5), 0, 0), mat=M["steel_dark"], parent=root, bevel=0.016)
    tc.add_box("Dump_Lid_R", (0.93, 1.02, 0.07), loc=(0.47, 0.0, 1.16),
               rot=(math.radians(-26), 0, 0), mat=M["steel_dark"], parent=root, bevel=0.016)
    return bp._export_prop("dumpster_industrial"), bp._render_prop_thumb("dumpster_industrial")


def build_expansion_pack():
    jobs = [
        build_fuel_storage_tank,
        build_shipping_container,
        build_guard_booth,
        build_watchtower_base,
        build_czech_hedgehog_intact,
        build_czech_hedgehog_rubble,
        build_chain_link_fence_intact,
        build_chain_link_fence_rubble,
        build_tire_stack_barrier,
        build_supply_drop_pad,
        build_generator_unit,
        build_dumpster_industrial,
    ]
    stats, thumbs = [], []
    for fn in jobs:
        st, th = fn()
        stats.append(st)
        thumbs.append(th)

    sheet1 = bp._stitch_grid(thumbs[:6], cols=3, out_name="props_exp_sheet_1.png", tile_sz=384)
    sheet2 = bp._stitch_grid(thumbs[6:], cols=3, out_name="props_exp_sheet_2.png", tile_sz=384)
    return {"props": stats, "sheets": [sheet1, sheet2]}
