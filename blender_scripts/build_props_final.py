"""
Modular Arena Prop Kit — FINAL EXPANSION (20 New Props, 22 GLB exports).
Completes the 44-asset arena prop kit (51 total GLBs in /assets/props/).

Exports all GLBs into:
  C:\\Users\\ialex\\.gemini\\antigravity\\scratch\\tank_game_3d\\assets\\props\\
"""

import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
import tank_common as tc
import build_props as bp
import build_props_expansion as bpe


# ---------------------------------------------------------------------------
# Specialized Final-Expansion Decal Textures
# ---------------------------------------------------------------------------

def _get_red_white_stripe_tex():
    name = "tex_prop_redwhite_gate"
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    h = w = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    mask = ((np.floor((xx + yy * 0.35) * 8.0) % 2) == 0).astype(np.float32)
    red = np.array((0.86, 0.14, 0.12), dtype=np.float32)
    wht = np.array((0.94, 0.94, 0.92), dtype=np.float32)
    rgb = red * mask[..., None] + wht * (1.0 - mask[..., None])
    alpha = np.ones((h, w, 1), dtype=np.float32)
    return tc._save_rgba_png(name, np.concatenate([rgb, alpha], axis=-1), colorspace='sRGB')


def _get_repair_pad_tex():
    name = "tex_prop_repair_pad"
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    h = w = 512
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    cx, cy = xx - 0.5, yy - 0.5
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    rgb[:] = np.array((0.18, 0.24, 0.25), dtype=np.float32)
    teal = np.array((0.18, 0.86, 0.56), dtype=np.float32)
    wht = np.array((0.88, 0.94, 0.92), dtype=np.float32)
    r = np.sqrt(cx * cx + cy * cy)
    ang = (np.degrees(np.arctan2(cy, cx)) + 360.0) % 360.0
    ring = (r > 0.36) & (r < 0.44) & ((np.floor(ang / 20.0) % 2) == 0)
    rgb[ring] = teal
    inner = (r > 0.30) & (r < 0.32)
    rgb[inner] = wht
    # Bold medical/repair cross centered
    cross = ((np.abs(cx) < 0.065) & (np.abs(cy) < 0.19)) | ((np.abs(cy) < 0.065) & (np.abs(cx) < 0.19))
    rgb[cross] = teal
    alpha = np.ones((h, w, 1), dtype=np.float32)
    return tc._save_rgba_png(name, np.concatenate([rgb, alpha], axis=-1), colorspace='sRGB')


def _get_mine_sign_tex():
    name = "tex_prop_mine_sign"
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    h = w = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    # Inverted Y so apex points up
    y = 1.0 - yy
    x = xx - 0.5
    tri_out = (y > 0.12) & (y < 0.88) & (np.abs(x) < (0.88 - y) * 0.58)
    tri_in = (y > 0.19) & (y < 0.77) & (np.abs(x) < (0.77 - y) * 0.53)
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    yel = np.array((0.96, 0.78, 0.12), dtype=np.float32)
    blk = np.array((0.10, 0.11, 0.12), dtype=np.float32)
    rgb[:] = blk
    rgb[tri_in] = yel
    # Exclamation / mine dot symbol inside triangle
    bar = (np.abs(x) < 0.045) & (y > 0.36) & (y < 0.62)
    dot = (np.sqrt(x * x + (y - 0.27) ** 2) < 0.048)
    rgb[bar | dot] = blk
    alpha = tri_out.astype(np.float32)[..., None]
    return tc._save_rgba_png(name, np.concatenate([rgb, alpha], axis=-1), colorspace='sRGB')


def _fin_mats():
    M = bpe._ext_mats()
    M.update({
        "rust_orange": bp._make_corrugated_mat("Mat_Fin_RustOrange", (0.72, 0.31, 0.16), ribs=18),
        "rust_flat": tc.make_paint_mat("Mat_Fin_RustFlat", (0.56, 0.24, 0.13), metallic=0.32, roughness=0.48, grime=0.14, seed=401),
        "pipe_red": tc.make_paint_mat("Mat_Fin_PipeRed", (0.80, 0.18, 0.14), metallic=0.30, roughness=0.36, grime=0.08, seed=402, panel_lines=False),
        "pipe_blue": tc.make_paint_mat("Mat_Fin_PipeBlue", (0.18, 0.50, 0.80), metallic=0.30, roughness=0.36, grime=0.08, seed=403, panel_lines=False),
        "pipe_yel": tc.make_paint_mat("Mat_Fin_PipeYel", (0.94, 0.74, 0.14), metallic=0.30, roughness=0.36, grime=0.08, seed=404, panel_lines=False),
        "water_blue": tc.make_paint_mat("Mat_Fin_WaterBlue", (0.58, 0.73, 0.82), metallic=0.22, roughness=0.42, grime=0.10, seed=405),
        "cardboard": tc.make_paint_mat("Mat_Fin_Cardboard", (0.68, 0.52, 0.34), metallic=0.0, roughness=0.82, grime=0.12, seed=406, panel_lines=False),
        "ceramic": tc.make_paint_mat("Mat_Fin_Ceramic", (0.84, 0.86, 0.88), metallic=0.05, roughness=0.22, grime=0.04, seed=407, panel_lines=False),
        "shrub": tc.make_paint_mat("Mat_Fin_Shrub", (0.28, 0.52, 0.24), metallic=0.0, roughness=0.78, grime=0.14, seed=408, panel_lines=False),
        "shrub_lt": tc.make_paint_mat("Mat_Fin_ShrubLt", (0.38, 0.62, 0.26), metallic=0.0, roughness=0.76, grime=0.12, seed=409, panel_lines=False),
        "teal_led": tc.make_emissive_mat("Mat_Fin_TealLed", (0.16, 0.94, 0.60), strength=3.0),
        "rw_gate": tc.make_image_mat("Mat_Fin_RWGate", _get_red_white_stripe_tex(), metallic=0.16, roughness=0.40),
        "repair_pad": tc.make_image_mat("Mat_Fin_RepairPad", _get_repair_pad_tex(), metallic=0.15, roughness=0.56),
        "mine_sign": tc.make_image_mat("Mat_Fin_MineSign", _get_mine_sign_tex(), metallic=0.12, roughness=0.38, alpha_clip=True),
        "pit_black": tc.make_paint_mat("Mat_Fin_PitBlack", (0.04, 0.045, 0.05), metallic=0.1, roughness=0.95, grime=0.0, seed=410, panel_lines=False),
    })
    return M


def _make_hollow_tube_x(name, outer_r, inner_r, length, segs, mat, parent, loc=(0, 0, 0)):
    bm = bmesh.new()
    hx = length * 0.5
    rings_oL, rings_oR, rings_iL, rings_iR = [], [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        cy, cz = math.cos(a), math.sin(a)
        rings_oL.append(bm.verts.new((-hx, cy * outer_r, cz * outer_r)))
        rings_oR.append(bm.verts.new((hx, cy * outer_r, cz * outer_r)))
        rings_iL.append(bm.verts.new((-hx, cy * inner_r, cz * inner_r)))
        rings_iR.append(bm.verts.new((hx, cy * inner_r, cz * inner_r)))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new([rings_oL[i], rings_oR[i], rings_oR[j], rings_oL[j]])
        bm.faces.new([rings_iL[j], rings_iR[j], rings_iR[i], rings_iL[i]])
        bm.faces.new([rings_oL[j], rings_iL[j], rings_iL[i], rings_oL[i]])
        bm.faces.new([rings_oR[i], rings_iR[i], rings_iR[j], rings_oR[j]])
    return tc.finalize_bmesh(name, bm, mat=mat, parent=parent, loc=loc, bevel=0.012, smooth=True)


# ---------------------------------------------------------------------------
# A. Heavy Cover, Tunnels & Unique Geometry (5 Props)
# ---------------------------------------------------------------------------

def build_shipping_container_open():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("shipping_container_open", (0, 0, 0))
    # Hollow 3x1.5 rust-orange corrugated container with double doors swung wide open at +X end
    tc.add_box("OpenCont_Floor", (2.96, 1.46, 0.10), loc=(0, 0, 0.05), mat=M["gunmetal"], parent=root, bevel=0.015)
    tc.add_box("OpenCont_Roof", (2.96, 1.46, 0.10), loc=(0, 0, 1.45), mat=M["rust_flat"], parent=root, bevel=0.018)
    tc.add_box("OpenCont_Back", (0.10, 1.44, 1.38), loc=(-1.43, 0, 0.74), mat=M["rust_orange"], parent=root, bevel=0.015)
    for sgn in (-1, 1):
        tc.add_box(f"OpenCont_Wall_{sgn}", (2.92, 0.09, 1.38), loc=(0, sgn * 0.68, 0.74),
                   mat=M["rust_orange"], parent=root, bevel=0.015)
        for sx in (-1.45, 1.45):
            tc.add_box(f"OpenCont_Post_{sx:.1f}_{sgn}", (0.12, 0.12, 1.46), loc=(sx, sgn * 0.70, 0.73),
                       mat=M["rust_flat"], parent=root, bevel=0.012)
            for sz in (0.08, 1.42):
                tc.add_box(f"OpenCont_Cast_{sx:.1f}_{sgn}_{sz:.1f}", (0.16, 0.16, 0.16), loc=(sx, sgn * 0.70, sz),
                           mat=M["gunmetal"], parent=root, bevel=0.01)
    # Swung-open double rear doors (+X end, angled back outward ~130 deg)
    for sgn in (-1, 1):
        ang = sgn * math.radians(125)
        hinge = Vector((1.48, sgn * 0.68, 0.74))
        center = hinge + (Matrix.Rotation(ang, 3, 'Z') @ Vector((0, -sgn * 0.34, 0)))
        tc.add_box(f"OpenCont_Door_{sgn}", (0.07, 0.68, 1.32), loc=tuple(center),
                   rot=(0, 0, ang), mat=M["rust_flat"], parent=root, bevel=0.012)
    return bp._export_prop("shipping_container_open"), bp._render_prop_thumb("shipping_container_open")


def build_concrete_arch_pipe():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("concrete_arch_pipe", (0, 0, 0))
    # 2x1.5 horizontal thick hollow concrete drainage culvert on chock blocks
    for sy in (-0.52, 0.52):
        tc.add_box(f"Pipe_Chock_{sy:.2f}", (1.84, 0.24, 0.22), loc=(0, sy, 0.11),
                   mat=M["conc_dark"], parent=root, bevel=0.02)
        tc.add_box(f"Pipe_Haz_{sy:.2f}", (0.34, 0.04, 0.12), loc=(0.68, sy + (0.125 if sy > 0 else -0.125), 0.12),
                   mat=M["hazard"], parent=root, bevel=0.005)
    _make_hollow_tube_x("Pipe_Tube", 0.66, 0.50, 2.00, 28, M["conc"], root, loc=(0, 0, 0.68))
    for sx in (-0.98, 0.98):
        _make_hollow_tube_x(f"Pipe_Rim_{sx:.2f}", 0.74, 0.50, 0.14, 28, M["conc_dark"], root, loc=(sx, 0, 0.68))
    return bp._export_prop("concrete_arch_pipe"), bp._render_prop_thumb("concrete_arch_pipe")


def build_curved_bastion_wall():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("curved_bastion_wall", (0, 0, 0))
    # Smooth 90° quarter-circle concrete corner wall (2x2 footprint)
    def arc_wall(name, r_in, r_out, z0, z1, mat, segs=18):
        bm = bmesh.new()
        ox, oy = -0.92, -0.92
        rings = []
        for i in range(segs + 1):
            a = (math.pi * 0.5) * i / segs
            ca, sa = math.cos(a), math.sin(a)
            v0 = bm.verts.new((ox + ca * r_in, oy + sa * r_in, z0))
            v1 = bm.verts.new((ox + ca * r_out, oy + sa * r_out, z0))
            v2 = bm.verts.new((ox + ca * r_out, oy + sa * r_out, z1))
            v3 = bm.verts.new((ox + ca * r_in, oy + sa * r_in, z1))
            rings.append((v0, v1, v2, v3))
        for i in range(segs):
            a0, a1 = rings[i], rings[i + 1]
            for k in range(4):
                kn = (k + 1) % 4
                bm.faces.new([a0[k], a0[kn], a1[kn], a1[k]])
        bm.faces.new([rings[0][3], rings[0][2], rings[0][1], rings[0][0]])
        bm.faces.new([rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]])
        return tc.finalize_bmesh(name, bm, mat=mat, parent=root, bevel=0.018, smooth=True)

    arc_wall("Bastion_Base", 1.24, 1.88, 0.0, 0.16, M["conc_dark"])
    arc_wall("Bastion_Body", 1.32, 1.80, 0.16, 0.94, M["conc"])
    arc_wall("Bastion_Cap", 1.26, 1.86, 0.94, 1.08, M["steel_dark"])
    # Subtle steel rivets along top cap arc
    rpts = [(-0.92 + math.cos(a) * 1.56, -0.92 + math.sin(a) * 1.56, 1.09)
            for a in [math.pi * 0.5 * i / 6 for i in range(7)]]
    tc.add_rivets("Bastion_Bolts", rpts, radius=0.020, mat=M["steel"], parent=root)
    return bp._export_prop("curved_bastion_wall"), bp._render_prop_thumb("curved_bastion_wall")


def build_tank_trap_ramp():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("tank_trap_ramp", (0, 0, 0))
    # Low 2x2 wedge embankment block with yellow side chevrons & tread ribs
    prof = [(-1.00, 0.0), (1.00, 0.0), (1.00, 0.08), (-0.72, 0.68), (-1.00, 0.68)]
    tc.add_extruded_profile_x("Ramp_Body", prof, 1.96, mat=M["conc"], parent=root, bevel=0.025)
    # Tread traction ribs across sloped face
    slope_ang = math.atan2(0.60, 1.72)
    for i in range(6):
        t = (i + 0.5) / 6.0
        ry = -0.72 + t * 1.72
        rz = 0.68 - t * 0.60 + 0.022
        tc.add_box(f"Ramp_Rib_{i}", (1.76, 0.06, 0.036), loc=(0, ry, rz),
                   rot=(-slope_ang, 0, 0), mat=M["steel_dark"], parent=root, bevel=0.005)
    # Yellow side hazard trim strips
    for sgn in (-1, 1):
        tc.add_box(f"Ramp_Haz_{sgn}", (0.04, 1.88, 0.14), loc=(sgn * 0.99, 0.0, 0.09),
                   mat=M["hazard"], parent=root, bevel=0.006)
    return bp._export_prop("tank_trap_ramp"), bp._render_prop_thumb("tank_trap_ramp")


def build_perimeter_blast_wall():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("perimeter_blast_wall", (0, 0, 0))
    # Tall 3x2 fortress boundary wall with vertical buttresses & hazard base
    tc.add_box("PWall_Base", (3.00, 0.88, 0.22), loc=(0, 0, 0.11), mat=M["conc_dark"], parent=root, bevel=0.025)
    tc.add_box("PWall_Body", (2.98, 0.56, 1.56), loc=(0, 0, 1.00), mat=M["conc"], parent=root, bevel=0.03)
    tc.add_box("PWall_Cap", (3.02, 0.72, 0.22), loc=(0, 0, 1.89), mat=M["steel_dark"], parent=root, bevel=0.035)
    # Heavy vertical buttress ribs
    for bx in (-1.12, 0.0, 1.12):
        rib = [(-0.44, 0.22), (0.44, 0.22), (0.30, 1.78), (-0.30, 1.78)]
        tc.add_extruded_profile_x(f"PWall_Buttress_{bx:.2f}", rib, 0.28, loc=(bx, 0, 0),
                                  mat=M["conc_dark"], parent=root, bevel=0.022)
    for sgn in (-1, 1):
        tc.add_box(f"PWall_Haz_{sgn}", (2.92, 0.035, 0.18), loc=(0, sgn * 0.295, 0.34),
                   mat=M["hazard"], parent=root, bevel=0.005)
    return bp._export_prop("perimeter_blast_wall"), bp._render_prop_thumb("perimeter_blast_wall")


# ---------------------------------------------------------------------------
# B. Map Landmarks & Overhead Structures (5 Props)
# ---------------------------------------------------------------------------

def build_pipe_rack_bridge():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("pipe_rack_bridge", (0, 0, 0))
    # Overhead pipe manifold spanning 3-tile clear gap (tanks drive freely underneath!)
    for sgn in (-1, 1):
        lx = sgn * 1.92
        tc.add_box(f"Rack_Foot_{sgn}", (0.56, 1.12, 0.24), loc=(lx, 0, 0.12), mat=M["conc_dark"], parent=root, bevel=0.025)
        tc.add_box(f"Rack_Col_{sgn}", (0.32, 0.86, 2.28), loc=(lx, 0, 1.38), mat=M["gunmetal"], parent=root, bevel=0.025)
        tc.add_box(f"Rack_Haz_{sgn}", (0.35, 0.90, 0.24), loc=(lx, 0, 0.38), mat=M["hazard"], parent=root, bevel=0.01)
    # Cross truss gantry beam at Z=2.48
    tc.add_box("Rack_CrossBeam", (4.20, 0.98, 0.16), loc=(0, 0, 2.48), mat=M["steel_dark"], parent=root, bevel=0.018)
    # 3 color-coded industrial pipes running across top
    for py, pm, tag in ((-0.28, M["pipe_red"], "Red"), (0.0, M["pipe_yel"], "Yel"), (0.28, M["pipe_blue"], "Blue")):
        tc.add_cyl_x(f"Rack_Pipe_{tag}", 0.105, 4.30, loc=(0, py, 2.68), segs=18, mat=pm, parent=root, bevel=0.008)
        for bx in (-1.20, 0.0, 1.20):
            tc.add_cyl_x(f"Rack_Flange_{tag}_{bx:.1f}", 0.135, 0.07, loc=(bx, py, 2.68), segs=18, mat=M["steel_dark"], parent=root)
    return bp._export_prop("pipe_rack_bridge"), bp._render_prop_thumb("pipe_rack_bridge")


def build_comms_tower_mast():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("comms_tower_mast", (0, 0, 0))
    # 1x1 footprint tall slim lattice radio mast w/ 2 small relays & red aviation tip
    tc.add_box("Mast_Pad", (1.00, 1.00, 0.16), loc=(0, 0, 0.08), mat=M["conc_dark"], parent=root, bevel=0.025)
    # Tapered 4-leg lattice legs
    for sx in (-1, 1):
        for sy in (-1, 1):
            tc.add_pipe(f"Mast_Leg_{sx}_{sy}",
                        [(sx * 0.34, sy * 0.34, 0.16), (sx * 0.12, sy * 0.12, 3.60)],
                        radius=0.028, mat=M["gunmetal"], parent=root)
    # Horizontal cross rings every ~0.8m
    for zi in range(5):
        t = zi / 4.0
        z = 0.72 + t * 2.68
        hw = 0.30 * (1.0 - t * 0.58)
        tc.add_box(f"Mast_Ring_{zi}", (hw * 2.0, hw * 2.0, 0.045), loc=(0, 0, z), mat=M["steel"], parent=root, bevel=0.006)
    # 2 small relay dish/boxes + red aviation beacon at apex
    tc.add_cyl_y("Mast_Dish", 0.24, 0.08, loc=(0, 0.24, 2.52), mat=M["white"], parent=root, segs=18, bevel=0.01)
    tc.add_box("Mast_RelayBox", (0.24, 0.16, 0.28), loc=(0.24, -0.10, 1.88), mat=M["olive"], parent=root, bevel=0.015)
    tc.add_cyl("Mast_Spire", 0.022, 0.54, loc=(0, 0, 3.84), mat=M["steel"], parent=root, segs=10)
    tc.add_sphere("Mast_Beacon", 0.068, loc=(0, 0, 4.14), mat=M["red_glow"], parent=root)
    return bp._export_prop("comms_tower_mast"), bp._render_prop_thumb("comms_tower_mast")


def build_transformer_station():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("transformer_station", (0, 0, 0))
    # 2x1.5 muted gray electrical substation
    tc.add_box("Trans_Pad", (1.96, 1.46, 0.16), loc=(0, 0, 0.08), mat=M["conc_dark"], parent=root, bevel=0.025)
    tc.add_box("Trans_Body", (1.42, 0.96, 1.18), loc=(0, 0, 0.75), mat=M["steel"], parent=root, bevel=0.03)
    # Cooling fin banks on front & rear
    for sgn in (-1, 1):
        for fx in range(6):
            x = -0.48 + fx * 0.19
            tc.add_box(f"Trans_Fin_{sgn}_{fx}", (0.045, 0.16, 0.88), loc=(x, sgn * 0.54, 0.72),
                       mat=M["gunmetal"], parent=root, bevel=0.005)
    # Bolted hazard placard + amber LED on side
    tc.add_box("Trans_HazPlate", (0.04, 0.42, 0.24), loc=(0.725, 0, 0.88), mat=M["hazard"], parent=root, bevel=0.005)
    tc.add_box("Trans_LED", (0.04, 0.10, 0.08), loc=(0.725, 0.26, 1.16), mat=M["amber"], parent=root, bevel=0.005)
    # 3 ceramic insulator bushings on roof
    for bx in (-0.38, 0.0, 0.38):
        tc.add_cyl(f"Trans_BushBase_{bx:.2f}", 0.09, 0.10, loc=(bx, 0, 1.38), mat=M["steel_dark"], parent=root, segs=12)
        tc.add_cyl(f"Trans_Bush_{bx:.2f}", 0.065, 0.38, loc=(bx, 0, 1.60), mat=M["ceramic"], parent=root, segs=14, radius2=0.045, bevel=0.008)
        tc.add_cyl(f"Trans_BushCap_{bx:.2f}", 0.042, 0.06, loc=(bx, 0, 1.81), mat=M["gold"], parent=root, segs=12)
    return bp._export_prop("transformer_station"), bp._render_prop_thumb("transformer_station")


def build_forklift_parked():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("forklift_parked", (0, 0, 0))
    # Compact stylized 1.5x1 yellow/black forklift
    for sx in (-0.42, 0.42):
        tc.add_cyl_x(f"Fork_WheelF_{sx:.2f}", 0.22, 0.16, loc=(sx, 0.30, 0.22), segs=18, mat=M["tire"], parent=root)
        tc.add_cyl_x(f"Fork_RimF_{sx:.2f}", 0.11, 0.175, loc=(sx, 0.30, 0.22), segs=14, mat=M["yellow"], parent=root)
        tc.add_cyl_x(f"Fork_WheelR_{sx:.2f}", 0.17, 0.14, loc=(sx, -0.44, 0.17), segs=16, mat=M["tire"], parent=root)
        tc.add_cyl_x(f"Fork_RimR_{sx:.2f}", 0.085, 0.155, loc=(sx, -0.44, 0.17), segs=12, mat=M["yellow"], parent=root)
    # Counterweight yellow body & dark seat
    tc.add_box("Fork_Body", (0.78, 0.96, 0.56), loc=(0, -0.14, 0.46), mat=M["yellow"], parent=root, bevel=0.045)
    tc.add_box("Fork_Weight", (0.80, 0.28, 0.52), loc=(0, -0.58, 0.48), mat=M["steel_dark"], parent=root, bevel=0.04)
    tc.add_box("Fork_Seat", (0.34, 0.32, 0.12), loc=(0, -0.12, 0.80), mat=M["tire"], parent=root, bevel=0.02)
    # Rollover cage (4 slim steel pillars + roof)
    for sx in (-0.34, 0.34):
        for sy in (-0.42, 0.18):
            tc.add_cyl(f"Fork_Post_{sx:.2f}_{sy:.2f}", 0.028, 0.72, loc=(sx, sy, 1.08), mat=M["steel_dark"], parent=root, segs=8)
    tc.add_box("Fork_Roof", (0.74, 0.68, 0.06), loc=(0, -0.12, 1.44), mat=M["steel_dark"], parent=root, bevel=0.012)
    # Raised front mast + steel forks
    for sx in (-0.24, 0.24):
        tc.add_box(f"Fork_Mast_{sx:.2f}", (0.08, 0.09, 1.56), loc=(sx, 0.46, 0.84), mat=M["gunmetal"], parent=root, bevel=0.01)
        tc.add_box(f"Fork_Tine_{sx:.2f}", (0.10, 0.78, 0.045), loc=(sx, 0.86, 0.16), mat=M["steel"], parent=root, bevel=0.008)
    tc.add_box("Fork_Carriage", (0.64, 0.06, 0.30), loc=(0, 0.50, 0.28), mat=M["steel_dark"], parent=root, bevel=0.01)
    return bp._export_prop("forklift_parked"), bp._render_prop_thumb("forklift_parked")


def build_crane_gantry_leg():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("crane_gantry_leg", (0, 0, 0))
    # Heavy 2x2 yellow/gray portal-crane support pillar w/ gussets & caution striping
    tc.add_box("Crane_Base", (1.96, 1.96, 0.24), loc=(0, 0, 0.12), mat=M["conc_dark"], parent=root, bevel=0.03)
    tc.add_box("Crane_FootPlate", (1.56, 1.56, 0.12), loc=(0, 0, 0.30), mat=M["steel_dark"], parent=root, bevel=0.02)
    tc.add_box("Crane_HazCollar", (1.26, 1.26, 0.28), loc=(0, 0, 0.50), mat=M["hazard"], parent=root, bevel=0.02)
    tc.add_box("Crane_Pillar", (0.96, 0.96, 2.50), loc=(0, 0, 1.88), mat=M["mustard"], parent=root, bevel=0.045)
    # 4 angled steel gusset ribs
    for rot_z in (0, math.pi * 0.5, math.pi, -math.pi * 0.5):
        rm = Matrix.Rotation(rot_z, 4, 'Z')
        p = rm @ Vector((0, 0.60, 0.72))
        tc.add_box(f"Crane_Gusset_{rot_z:.1f}", (0.14, 0.44, 0.92), loc=tuple(p),
                   rot=(math.radians(-18), 0, rot_z), mat=M["gunmetal"], parent=root, bevel=0.015)
    # Heavy top girder flange cap
    tc.add_box("Crane_TopCap", (1.44, 1.44, 0.28), loc=(0, 0, 3.24), mat=M["gunmetal"], parent=root, bevel=0.03)
    return bp._export_prop("crane_gantry_leg"), bp._render_prop_thumb("crane_gantry_leg")


# ---------------------------------------------------------------------------
# C. Tactical Barriers & Destructible Cover (4 Props -> 6 GLBs)
# ---------------------------------------------------------------------------

def build_pallet_stack_intact():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("pallet_stack_intact", (0, 0, 0))
    # 1x1 stacked wooden pallets + strapped cardboard/olive cargo boxes
    for pz in (0.0, 0.14):
        for sx in (-0.38, 0.0, 0.38):
            tc.add_box(f"Pallet_Rail_{pz:.2f}_{sx:.2f}", (0.12, 0.96, 0.08), loc=(sx, 0, pz + 0.04),
                       mat=M["wood_dark"], parent=root, bevel=0.008)
        for sy in (-0.36, -0.12, 0.12, 0.36):
            tc.add_box(f"Pallet_Slat_{pz:.2f}_{sy:.2f}", (0.96, 0.16, 0.04), loc=(0, sy, pz + 0.10),
                       mat=M["wood"], parent=root, bevel=0.006)
    tc.add_box("Cargo_Box_A", (0.50, 0.50, 0.42), loc=(-0.18, -0.14, 0.47), mat=M["cardboard"], parent=root, bevel=0.018)
    tc.add_box("Cargo_Box_B", (0.42, 0.44, 0.36), loc=(0.24, 0.18, 0.44), mat=M["olive"], parent=root, bevel=0.018)
    tc.add_box("Cargo_Box_C", (0.38, 0.38, 0.30), loc=(-0.16, -0.12, 0.83),
               rot=(0, 0, math.radians(14)), mat=M["cardboard"], parent=root, bevel=0.016)
    return bp._export_prop("pallet_stack_intact"), bp._render_prop_thumb("pallet_stack_intact")


def build_pallet_stack_rubble():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("pallet_stack_rubble", (0, 0, 0))
    # Scattered broken pallet slats & tipped boxes
    for i, (loc, rot, sz, mt) in enumerate([
        ((-0.24, 0.16, 0.04), (0, 0, 0.4), (0.78, 0.14, 0.04), M["wood"]),
        ((0.20, -0.22, 0.04), (0, 0.08, -0.6), (0.72, 0.14, 0.04), M["wood_dark"]),
        ((0.18, 0.14, 0.14), (0.18, -0.22, 0.35), (0.44, 0.42, 0.28), M["cardboard"]),
        ((-0.26, -0.16, 0.12), (-0.16, 0.14, -0.52), (0.38, 0.36, 0.24), M["olive"]),
    ]):
        tc.add_box(f"PalRub_{i}", sz, loc=loc, rot=rot, mat=mt, parent=root, bevel=0.012)
    return bp._export_prop("pallet_stack_rubble"), bp._render_prop_thumb("pallet_stack_rubble")


def build_cable_spool_giant():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("cable_spool_giant", (0, 0, 0))
    # 1.5x1 giant upright wooden/steel cable drum wound w/ matte-black cable + chocks
    for sx in (-0.36, 0.36):
        tc.add_cyl_x(f"Spool_Flange_{sx:.2f}", 0.62, 0.09, loc=(sx, 0, 0.62), segs=24, mat=M["wood"], parent=root, bevel=0.016)
        tc.add_cyl_x(f"Spool_Rim_{sx:.2f}", 0.635, 0.04, loc=(sx, 0, 0.62), segs=24, mat=M["steel_dark"], parent=root, bevel=0.008)
    tc.add_cyl_x("Spool_Cable", 0.50, 0.62, loc=(0, 0, 0.62), segs=24, mat=M["tire"], parent=root, bevel=0.02)
    tc.add_cyl_x("Spool_Axle", 0.14, 0.88, loc=(0, 0, 0.62), segs=16, mat=M["steel_dark"], parent=root, bevel=0.01)
    # Wooden wheel chocks at base
    for sy in (-0.42, 0.42):
        tc.add_box(f"Spool_Chock_{sy:.2f}", (0.94, 0.16, 0.14), loc=(0, sy, 0.07),
                   mat=M["yellow"], parent=root, bevel=0.015)
    return bp._export_prop("cable_spool_giant"), bp._render_prop_thumb("cable_spool_giant")


def build_concrete_planter_box():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("concrete_planter_box", (0, 0, 0))
    # 2x1 brutalist concrete street planter w/ dark soil & chunky stylized shrubs
    tc.add_box("Planter_Shell", (1.96, 0.96, 0.54), loc=(0, 0, 0.27), mat=M["conc"], parent=root, bevel=0.03)
    tc.add_box("Planter_Rim", (2.02, 1.02, 0.10), loc=(0, 0, 0.58), mat=M["conc_dark"], parent=root, bevel=0.025)
    tc.add_box("Planter_Soil", (1.72, 0.72, 0.08), loc=(0, 0, 0.59), mat=M["dirt"], parent=root, bevel=0.01)
    # Stylized chunky low-poly green/desert shrubs
    shrubs = [
        (-0.52, 0.02, 0.78, (0.36, 0.34, 0.30), M["shrub"]),
        (-0.26, -0.14, 0.70, (0.24, 0.24, 0.22), M["shrub_lt"]),
        (0.42, 0.04, 0.80, (0.38, 0.34, 0.32), M["shrub"]),
        (0.18, 0.14, 0.70, (0.24, 0.22, 0.22), M["shrub_lt"]),
    ]
    for i, (sx, sy, sz, sc, mt) in enumerate(shrubs):
        tc.add_sphere(f"Planter_Shrub_{i}", 1.0, loc=(sx, sy, sz), scale=sc, segs=10, rings=7, mat=mt, parent=root, smooth=False)
    return bp._export_prop("concrete_planter_box"), bp._render_prop_thumb("concrete_planter_box")


def build_roadblock_gate_arm_intact():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("roadblock_gate_arm_intact", (0, 0, 0))
    # 2 tiles wide: yellow steel control box at left + red/white striped lift-gate arm slightly raised
    tc.add_box("Gate_Pad", (0.64, 0.64, 0.12), loc=(-0.72, 0, 0.06), mat=M["conc_dark"], parent=root, bevel=0.02)
    tc.add_box("Gate_Box", (0.44, 0.44, 0.92), loc=(-0.72, 0, 0.58), mat=M["yellow"], parent=root, bevel=0.028)
    tc.add_box("Gate_Pivot", (0.18, 0.52, 0.22), loc=(-0.72, 0, 0.88), mat=M["steel_dark"], parent=root, bevel=0.015)
    tc.add_box("Gate_Arm", (1.88, 0.07, 0.13), loc=(0.24, 0.28, 1.08),
               rot=(0, math.radians(-14), 0), mat=M["rw_gate"], parent=root, bevel=0.01)
    tc.add_box("Gate_Counterweight", (0.34, 0.10, 0.16), loc=(-0.86, 0.28, 0.82),
               rot=(0, math.radians(-14), 0), mat=M["steel_dark"], parent=root, bevel=0.012)
    return bp._export_prop("roadblock_gate_arm_intact"), bp._render_prop_thumb("roadblock_gate_arm_intact")


def build_roadblock_gate_arm_rubble():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("roadblock_gate_arm_rubble", (0, 0, 0))
    tc.add_box("GateR_Pad", (0.64, 0.64, 0.12), loc=(-0.72, 0, 0.06), mat=M["conc_dark"], parent=root, bevel=0.02)
    tc.add_box("GateR_Box", (0.44, 0.44, 0.88), loc=(-0.72, 0, 0.56), rot=(0, math.radians(6), 0),
               mat=M["yellow"], parent=root, bevel=0.028)
    # Snapped arm resting flat on ground
    tc.add_box("GateR_ArmBroken", (1.42, 0.08, 0.13), loc=(0.30, 0.22, 0.065),
               rot=(math.radians(82), 0, math.radians(-14)), mat=M["rw_gate"], parent=root, bevel=0.01)
    return bp._export_prop("roadblock_gate_arm_rubble"), bp._render_prop_thumb("roadblock_gate_arm_rubble")


# ---------------------------------------------------------------------------
# D. Interactive Pads & Arena Storytelling Details (4 Props)
# ---------------------------------------------------------------------------

def build_repair_bay_pad():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("repair_bay_pad", (0, 0, 0))
    # 2x2 flat octagonal dark-steel & teal/green repair pad (mirrors supply_drop_pad!)
    tc.add_cyl("Rep_Base", 1.06, 0.12, loc=(0, 0, 0.06), segs=8, mat=M["steel_dark"], parent=root, bevel=0.025, smooth=False)
    tc.add_cyl("Rep_Trim", 0.96, 0.04, loc=(0, 0, 0.13), segs=8, mat=M["olive"], parent=root, bevel=0.01, smooth=False)
    tc.add_decal_quad("Rep_DeckGraphic", 1.48, 1.48, (0, 0, 0.155),
                      (math.radians(-90), 0, 0), M["repair_pad"], parent=root)
    for i in range(4):
        ang = math.radians(45 + i * 90)
        lx, ly = math.cos(ang) * 0.88, math.sin(ang) * 0.88
        tc.add_box(f"Rep_LedBase_{i}", (0.16, 0.16, 0.05), loc=(lx, ly, 0.135),
                   rot=(0, 0, ang), mat=M["steel_dark"], parent=root, bevel=0.006)
        tc.add_box(f"Rep_Led_{i}", (0.10, 0.10, 0.04), loc=(lx, ly, 0.152),
                   rot=(0, 0, ang), mat=M["teal_led"], parent=root, bevel=0.005)
    return bp._export_prop("repair_bay_pad"), bp._render_prop_thumb("repair_bay_pad")


def build_hazard_floor_grate():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("hazard_floor_grate", (0, 0, 0))
    # 2x2 flat recessed industrial steel floor grate w/ dark pit depth & yellow border
    tc.add_box("Grate_Pit", (1.74, 1.74, 0.04), loc=(0, 0, 0.02), mat=M["pit_black"], parent=root, bevel=0.0)
    for sgn in (-1, 1):
        tc.add_box(f"Grate_BorderX_{sgn}", (2.00, 0.14, 0.09), loc=(0, sgn * 0.93, 0.045), mat=M["hazard"], parent=root, bevel=0.01)
        tc.add_box(f"Grate_BorderY_{sgn}", (0.14, 1.72, 0.09), loc=(sgn * 0.93, 0, 0.045), mat=M["hazard"], parent=root, bevel=0.01)
    for i in range(9):
        p = -0.72 + i * 0.18
        tc.add_box(f"Grate_BarX_{i}", (1.72, 0.05, 0.05), loc=(0, p, 0.06), mat=M["gunmetal"], parent=root, bevel=0.004)
    for i in range(3):
        p = -0.44 + i * 0.44
        tc.add_box(f"Grate_BarY_{i}", (0.06, 1.72, 0.06), loc=(p, 0, 0.058), mat=M["steel"], parent=root, bevel=0.004)
    return bp._export_prop("hazard_floor_grate"), bp._render_prop_thumb("hazard_floor_grate")


def build_mine_field_sign():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("mine_field_sign", (0, 0, 0))
    # 0.5x0.5 bolted steel warning tripod/placard w/ crisp yellow/black triangle
    tc.add_box("Sign_Base", (0.44, 0.44, 0.10), loc=(0, 0, 0.05), mat=M["conc_dark"], parent=root, bevel=0.016)
    tc.add_cyl("Sign_Post", 0.032, 0.72, loc=(0, 0, 0.44), mat=M["steel_dark"], parent=root, segs=10)
    tc.add_decal_quad("Sign_Tri_F", 0.48, 0.46, (0, 0.016, 0.76), (0, 0, 0), M["mine_sign"], parent=root)
    tc.add_decal_quad("Sign_Tri_B", 0.48, 0.46, (0, -0.016, 0.76), (0, 0, math.pi), M["mine_sign"], parent=root)
    tc.add_box("Sign_Mount", (0.12, 0.032, 0.24), loc=(0, 0, 0.68), mat=M["steel_dark"], parent=root, bevel=0.005)
    return bp._export_prop("mine_field_sign"), bp._render_prop_thumb("mine_field_sign")


def build_floodlight_tower_quad():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("floodlight_tower_quad", (0, 0, 0))
    # 1x1 sturdy tripod/base industrial rig w/ 4 angled warm-white emissive stadium light boxes
    tc.add_box("Flood_Base", (0.86, 0.86, 0.14), loc=(0, 0, 0.07), mat=M["conc_dark"], parent=root, bevel=0.022)
    tc.add_cyl("Flood_Mast", 0.075, 2.74, loc=(0, 0, 1.50), mat=M["gunmetal"], parent=root, segs=14, radius2=0.055)
    for rot_z in (0, math.pi * 0.5, math.pi, -math.pi * 0.5):
        rm = Matrix.Rotation(rot_z, 4, 'Z')
        p = rm @ Vector((0, 0.24, 0.62))
        tc.add_box(f"Flood_Brace_{rot_z:.1f}", (0.06, 0.06, 1.05), loc=tuple(p),
                   rot=(math.radians(24), 0, rot_z), mat=M["steel_dark"], parent=root, bevel=0.006)
    tc.add_box("Flood_CrossBar", (0.88, 0.16, 0.12), loc=(0, 0, 2.86), mat=M["steel_dark"], parent=root, bevel=0.014)
    for lx in (-0.34, 0.34):
        for sgn in (-1, 1):
            tc.add_box(f"Flood_Head_{lx:.2f}_{sgn}", (0.28, 0.16, 0.20),
                       loc=(lx, sgn * 0.16, 2.98), rot=(sgn * math.radians(-22), 0, 0),
                       mat=M["steel_dark"], parent=root, bevel=0.016)
            tc.add_box(f"Flood_Lens_{lx:.2f}_{sgn}", (0.22, 0.04, 0.14),
                       loc=(lx, sgn * 0.24, 2.95), rot=(sgn * math.radians(-22), 0, 0),
                       mat=M["lamp"], parent=root, bevel=0.005)
    return bp._export_prop("floodlight_tower_quad"), bp._render_prop_thumb("floodlight_tower_quad")


# ---------------------------------------------------------------------------
# E. Vehicle Wrecks & Outpost Props (2 Props)
# ---------------------------------------------------------------------------

def build_cargo_flatbed_wreck():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("cargo_flatbed_wreck", (0, 0, 0))
    # 3x1.5 low stripped armored flatbed trailer bed + tires + strapped scrap crate
    for sx in (-1.02, -0.46, 0.94):
        for sy in (-0.64, 0.64):
            tc.add_cyl_y(f"Flat_Tire_{sx:.2f}_{sy:.2f}", 0.24, 0.18, loc=(sx, sy, 0.24),
                         segs=18, mat=M["tire"], parent=root, bevel=0.012)
            tc.add_cyl_y(f"Flat_Hub_{sx:.2f}_{sy:.2f}", 0.11, 0.20, loc=(sx, sy, 0.24),
                         segs=12, mat=M["rust_flat"], parent=root, bevel=0.008)
    tc.add_box("Flat_Deck", (2.92, 1.38, 0.16), loc=(0, 0, 0.42), mat=M["gunmetal"], parent=root, bevel=0.025)
    tc.add_box("Flat_Headboard", (0.14, 1.38, 0.56), loc=(1.38, 0, 0.74), mat=M["rust_flat"], parent=root, bevel=0.02)
    tc.add_box("Flat_ScrapCrate", (0.96, 0.88, 0.62), loc=(-0.28, 0.04, 0.80),
               rot=(0, 0, math.radians(-8)), mat=M["olive"], parent=root, bevel=0.028)
    tc.add_box("Flat_Strap", (1.02, 0.08, 0.68), loc=(-0.28, 0.04, 0.80),
               rot=(0, 0, math.radians(-8)), mat=M["yellow"], parent=root, bevel=0.008)
    return bp._export_prop("cargo_flatbed_wreck"), bp._render_prop_thumb("cargo_flatbed_wreck")


def build_water_tank_tower():
    tc.clear_scene()
    M = _fin_mats()
    root = tc.make_empty("water_tank_tower", (0, 0, 0))
    # 2x2 light-blue/gray cylindrical water tank on short cross-braced steel legs w/ side ladder
    tc.add_box("Water_Pad", (1.96, 1.96, 0.14), loc=(0, 0, 0.07), mat=M["conc_dark"], parent=root, bevel=0.025)
    for sx in (-0.64, 0.64):
        for sy in (-0.64, 0.64):
            tc.add_box(f"Water_Leg_{sx:.2f}_{sy:.2f}", (0.14, 0.14, 1.54), loc=(sx, sy, 0.90),
                       mat=M["gunmetal"], parent=root, bevel=0.015)
    for rot_z in (0, math.pi * 0.5, math.pi, -math.pi * 0.5):
        rm = Matrix.Rotation(rot_z, 4, 'Z')
        for tilt in (math.radians(42), math.radians(-42)):
            p = rm @ Vector((0, 0.64, 0.88))
            tc.add_box(f"Water_Brace_{rot_z:.1f}_{tilt:.2f}", (1.60, 0.055, 0.065), loc=tuple(p),
                       rot=(0, tilt, rot_z), mat=M["steel"], parent=root, bevel=0.006)
    tc.add_box("Water_Deck", (1.66, 1.66, 0.12), loc=(0, 0, 1.70), mat=M["steel_dark"], parent=root, bevel=0.02)
    tc.add_cyl("Water_Tank", 0.72, 1.24, loc=(0, 0, 2.38), segs=28, mat=M["water_blue"], parent=root, bevel=0.03)
    tc.add_cyl("Water_RoofCone", 0.76, 0.28, loc=(0, 0, 3.12), segs=28, mat=M["steel_dark"], parent=root, radius2=0.14, bevel=0.015)
    # Side vertical ladder
    for lx in (-0.18, 0.18):
        tc.add_cyl(f"Water_Rail_{lx:.2f}", 0.022, 2.50, loc=(lx, 0.86, 1.40), mat=M["yellow"], parent=root, segs=8)
    for ri in range(8):
        tc.add_cyl_x(f"Water_Rung_{ri}", 0.018, 0.36, loc=(0, 0.86, 0.42 + ri * 0.30), mat=M["yellow"], parent=root, segs=8)
    return bp._export_prop("water_tank_tower"), bp._render_prop_thumb("water_tank_tower")


def build_final_pack():
    jobs = [
        build_shipping_container_open,
        build_concrete_arch_pipe,
        build_curved_bastion_wall,
        build_tank_trap_ramp,
        build_perimeter_blast_wall,
        build_pipe_rack_bridge,
        build_comms_tower_mast,
        build_transformer_station,
        build_forklift_parked,
        build_crane_gantry_leg,
        build_pallet_stack_intact,
        build_pallet_stack_rubble,
        build_cable_spool_giant,
        build_concrete_planter_box,
        build_roadblock_gate_arm_intact,
        build_roadblock_gate_arm_rubble,
        build_repair_bay_pad,
        build_hazard_floor_grate,
        build_mine_field_sign,
        build_floodlight_tower_quad,
        build_cargo_flatbed_wreck,
        build_water_tank_tower,
    ]
    stats, thumbs = [], []
    for fn in jobs:
        st, th = fn()
        stats.append(st)
        thumbs.append(th)

    s1 = bp._stitch_grid(thumbs[:6], cols=3, out_name="props_fin_sheet_1.png", tile_sz=384)
    s2 = bp._stitch_grid(thumbs[6:12], cols=3, out_name="props_fin_sheet_2.png", tile_sz=384)
    s3 = bp._stitch_grid(thumbs[12:18], cols=3, out_name="props_fin_sheet_3.png", tile_sz=384)
    s4 = bp._stitch_grid(thumbs[18:], cols=2, out_name="props_fin_sheet_4.png", tile_sz=384)
    return {"props": stats, "sheets": [s1, s2, s3, s4]}
