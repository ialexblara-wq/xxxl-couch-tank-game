"""
28 Destruction-State Variants (_cracked & _rubble) for the 25-Asset Expansion Pack.
Does NOT touch or overwrite ANY of the 25 intact base .glb files!

  - 12 Full 3-State Cover Props -> 24 files (_cracked.glb + _rubble.glb)
  - 4 Fast-Break / Reactive Hazard Props -> 4 files (_rubble.glb ONLY)
  - Total: 28 new GLBs exported into assets/props/expansion/
"""

import math
import os
import bpy
from mathutils import Vector
import tank_common as tc
import build_props as bp
import build_props_expansion_25 as e25


def _torus(name, maj, min_r, loc, rot, mat, parent):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=maj,
        minor_radius=min_r,
        major_segments=18,
        minor_segments=8,
        location=loc,
        rotation=rot,
    )
    obj = bpy.context.active_object
    obj.name = name
    tc.link_obj(obj, "Tank")
    obj.data.materials.append(mat)
    tc.parent_keep(obj, parent)
    return obj


def _charred_mats():
    M = e25._mats()
    M["charred"] = tc.make_paint_mat("Mat_E25_Charred", (0.14, 0.13, 0.12), metallic=0.35, roughness=0.88, grime=0.14, seed=601, panel_lines=False)
    M["rebar"] = tc.make_paint_mat("Mat_E25_Rebar", (0.34, 0.22, 0.16), metallic=0.72, roughness=0.52, grime=0.10, seed=602, panel_lines=False)
    return M


def _rubble_chunks(prefix, pts, mat, parent):
    for i, (x, y, z, sx, sy, sz, rx, ry, rz) in enumerate(pts):
        tc.add_box(f"{prefix}_{i}", (sx, sy, sz), loc=(x, y, z), rot=(math.radians(rx), math.radians(ry), math.radians(rz)), mat=mat, parent=parent, bevel=0.02)


# ---------------------------------------------------------------------------
# 1. toxic_vat_large (_cracked & _rubble)
# ---------------------------------------------------------------------------

def build_toxic_vat_large_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("toxic_vat_large_cracked", (0, 0, 0))
    tc.add_cyl("VatC_Base", 0.96, 0.22, loc=(0, 0, 0.11), segs=24, mat=M["conc_dk"], parent=root, bevel=0.03)
    tc.add_cyl("VatC_Tank", 0.80, 1.30, loc=(0.03, 0, 0.84), rot=(math.radians(3), math.radians(-4), 0), segs=24, mat=M["toxic_body"], parent=root, bevel=0.025)
    for hz, tilt in [(0.42, 4), (0.86, -9), (1.30, 7)]:
        tc.add_cyl(f"VatC_Hoop_{hz:.2f}", 0.85, 0.08, loc=(0.03, 0, hz), rot=(math.radians(tilt), math.radians(tilt * 0.6), 0), segs=24, mat=M["steel_dk"], parent=root, bevel=0.012)
    tc.add_cyl("VatC_Rim", 0.88, 0.14, loc=(0.05, 0, 1.46), rot=(math.radians(4), math.radians(-4), 0), segs=24, mat=M["steel"], parent=root, bevel=0.02)
    tc.add_cyl("VatC_Sludge", 0.78, 0.10, loc=(0.05, 0, 1.52), rot=(math.radians(4), math.radians(-4), 0), segs=24, mat=M["toxic_glow"], parent=root)
    # Glowing leaking fracture running down front side
    tc.add_box("VatC_Crack1", (0.14, 0.12, 0.86), loc=(0.24, -0.76, 0.78), rot=(0, 0, math.radians(-10)), mat=M["toxic_bub"], parent=root)
    tc.add_box("VatC_Crack2", (0.12, 0.12, 0.62), loc=(-0.18, 0.75, 0.62), rot=(0, 0, math.radians(14)), mat=M["toxic_glow"], parent=root)
    tc.add_cyl("VatC_LeakPool", 0.56, 0.04, loc=(0.35, -0.82, 0.02), segs=16, mat=M["toxic_glow"], parent=root)
    return e25._export_exp("toxic_vat_large_cracked"), e25._thumb("toxic_vat_large_cracked")


def build_toxic_vat_large_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("toxic_vat_large_rubble", (0, 0, 0))
    tc.add_cyl("VatR_Pool", 0.96, 0.04, loc=(0, 0, 0.02), segs=20, mat=M["toxic_glow"], parent=root)
    _rubble_chunks("VatR_Rim", [
        (-0.52, -0.22, 0.12, 0.62, 0.36, 0.22, 8, -12, 24),
        (0.48, 0.30, 0.11, 0.56, 0.32, 0.20, -10, 9, -32),
        (0.28, -0.58, 0.10, 0.44, 0.28, 0.18, 12, 8, 56),
        (-0.24, 0.58, 0.11, 0.48, 0.28, 0.18, -8, -6, 18),
    ], M["conc_dk"], root)
    _torus("VatR_Hoop1", 0.74, 0.045, (-0.12, 0.08, 0.16), (math.radians(18), math.radians(12), 0), M["steel_dk"], root)
    _torus("VatR_Hoop2", 0.68, 0.045, (0.24, -0.18, 0.14), (math.radians(-14), math.radians(22), math.radians(35)), M["steel"], root)
    tc.add_box("VatR_Wall", (0.85, 0.55, 0.12), loc=(0.1, 0.15, 0.18), rot=(math.radians(16), math.radians(-18), math.radians(28)), mat=M["toxic_body"], parent=root, bevel=0.02)
    return e25._export_exp("toxic_vat_large_rubble"), e25._thumb("toxic_vat_large_rubble")


# ---------------------------------------------------------------------------
# 2. toxic_pipe_elbow (_cracked & _rubble)
# ---------------------------------------------------------------------------

def build_toxic_pipe_elbow_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("toxic_pipe_elbow_cracked", (0, 0, 0))
    tc.add_box("PC_ChockL", (0.55, 1.15, 0.24), loc=(-0.45, 0, 0.12), mat=M["conc_dk"], parent=root, bevel=0.025)
    tc.add_box("PC_ChockR", (0.55, 1.15, 0.24), loc=(0.45, 0, 0.12), mat=M["conc_dk"], parent=root, bevel=0.025)
    tc.add_cyl("PC_SegA", 0.44, 1.26, loc=(-0.42, 0.0, 0.58), rot=(math.radians(6), math.radians(96), 0), segs=20, mat=M["rust"], parent=root, bevel=0.02)
    tc.add_sphere("PC_Hub", 0.47, loc=(0.24, 0.0, 0.58), segs=16, rings=10, mat=M["rust"], parent=root)
    tc.add_cyl("PC_SegB", 0.44, 1.00, loc=(0.26, -0.50, 0.56), rot=(math.radians(94), 0, math.radians(-8)), segs=20, mat=M["rust"], parent=root, bevel=0.02)
    tc.add_box("PC_OozeSlit", (0.14, 0.48, 0.12), loc=(0.06, -0.10, 0.96), rot=(0, 0, math.radians(32)), mat=M["toxic_glow"], parent=root)
    tc.add_cyl("PC_DripPool", 0.42, 0.04, loc=(0.08, -0.68, 0.02), segs=14, mat=M["toxic_glow"], parent=root)
    return e25._export_exp("toxic_pipe_elbow_cracked"), e25._thumb("toxic_pipe_elbow_cracked")


def build_toxic_pipe_elbow_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("toxic_pipe_elbow_rubble", (0, 0, 0))
    tc.add_cyl("PR_Pool", 0.72, 0.035, loc=(0.05, -0.15, 0.02), segs=16, mat=M["toxic_glow"], parent=root)
    tc.add_cyl("PR_Seg1", 0.36, 0.88, loc=(-0.44, 0.12, 0.22), rot=(math.radians(82), math.radians(14), math.radians(32)), segs=16, mat=M["rust"], parent=root, bevel=0.02)
    tc.add_cyl("PR_Seg2", 0.34, 0.72, loc=(0.42, -0.24, 0.20), rot=(math.radians(78), math.radians(-16), math.radians(-48)), segs=16, mat=M["rust"], parent=root, bevel=0.02)
    _torus("PR_Flange", 0.42, 0.055, (-0.12, -0.36, 0.12), (math.radians(84), 0, math.radians(24)), M["steel_dk"], root)
    _rubble_chunks("PR_Ch", [(-0.52, -0.34, 0.10, 0.42, 0.32, 0.18, 12, -8, 18), (0.36, 0.36, 0.10, 0.40, 0.28, 0.16, -9, 12, -28)], M["conc_dk"], root)
    return e25._export_exp("toxic_pipe_elbow_rubble"), e25._thumb("toxic_pipe_elbow_rubble")


# ---------------------------------------------------------------------------
# 3. toxic_filter_vent (_cracked & _rubble)
# ---------------------------------------------------------------------------

def build_toxic_filter_vent_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("toxic_filter_vent_cracked", (0, 0, 0))
    tc.add_box("VC_Body", (1.62, 1.24, 1.26), loc=(0, 0, 0.63), rot=(math.radians(2), math.radians(-3), 0), mat=M["conc"], parent=root, bevel=0.04)
    tc.add_box("VC_Cap", (1.72, 1.34, 0.16), loc=(0.06, 0.02, 1.30), rot=(math.radians(4), math.radians(-5), math.radians(2)), mat=M["conc_dk"], parent=root, bevel=0.03)
    tc.add_box("VC_Glow", (1.30, 1.29, 0.78), loc=(0, 0, 0.66), mat=M["toxic_glow"], parent=root)
    for lz, yaw in [(0.38, -8), (0.56, 12), (0.74, -14), (0.92, 6)]:
        tc.add_box(f"VC_Lv_{lz:.2f}", (1.34, 1.44, 0.075), loc=(0.02, 0, lz), rot=(math.radians(22), math.radians(yaw), 0), mat=M["steel_dk"], parent=root, bevel=0.008)
    _rubble_chunks("VC_Spall", [(0.62, -0.58, 0.10, 0.34, 0.28, 0.18, 12, -16, 22), (-0.68, 0.42, 0.09, 0.30, 0.26, 0.16, -8, 10, -18)], M["conc_dk"], root)
    return e25._export_exp("toxic_filter_vent_cracked"), e25._thumb("toxic_filter_vent_cracked")


def build_toxic_filter_vent_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("toxic_filter_vent_rubble", (0, 0, 0))
    _rubble_chunks("VR_Ck", [
        (-0.42, -0.18, 0.16, 0.72, 0.56, 0.30, 8, -12, 22),
        (0.44, 0.22, 0.14, 0.66, 0.52, 0.26, -12, 9, -34),
        (0.18, -0.44, 0.12, 0.48, 0.38, 0.22, 14, 10, 48),
        (-0.28, 0.44, 0.11, 0.46, 0.34, 0.20, -6, -14, -16),
    ], M["conc"], root)
    tc.add_box("VR_Grille", (1.12, 0.86, 0.06), loc=(0.08, -0.05, 0.22), rot=(math.radians(16), math.radians(-12), math.radians(24)), mat=M["steel_dk"], parent=root)
    tc.add_cyl("VR_Glow", 0.58, 0.035, loc=(0, 0, 0.02), segs=16, mat=M["toxic_glow"], parent=root)
    return e25._export_exp("toxic_filter_vent_rubble"), e25._thumb("toxic_filter_vent_rubble")


# ---------------------------------------------------------------------------
# 4. toxic_cracked_slab (_cracked & _rubble)
# ---------------------------------------------------------------------------

def build_toxic_cracked_slab_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("toxic_cracked_slab_cracked", (0, 0, 0))
    tc.add_box("SC_Base", (1.85, 1.30, 0.22), loc=(0, 0, 0.11), mat=M["dirt"], parent=root, bevel=0.03)
    tc.add_box("SC_HalfL", (0.86, 1.10, 0.30), loc=(-0.44, 0.04, 0.28), rot=(math.radians(18), math.radians(-14), math.radians(8)), mat=M["asphalt"], parent=root, bevel=0.03)
    tc.add_box("SC_HalfR", (0.84, 1.06, 0.28), loc=(0.44, -0.04, 0.24), rot=(math.radians(14), math.radians(16), math.radians(-12)), mat=M["asphalt"], parent=root, bevel=0.03)
    tc.add_box("SC_Gap", (0.14, 0.85, 0.06), loc=(0.0, 0.0, 0.18), mat=M["toxic_glow"], parent=root)
    return e25._export_exp("toxic_cracked_slab_cracked"), e25._thumb("toxic_cracked_slab_cracked")


def build_toxic_cracked_slab_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("toxic_cracked_slab_rubble", (0, 0, 0))
    _rubble_chunks("SR_Ck", [
        (-0.56, -0.18, 0.09, 0.62, 0.44, 0.16, 6, -9, 18),
        (0.46, 0.24, 0.08, 0.56, 0.42, 0.14, -8, 12, -26),
        (0.12, -0.34, 0.08, 0.46, 0.34, 0.14, 10, 8, 38),
        (-0.22, 0.34, 0.07, 0.44, 0.32, 0.12, -6, -8, -14),
    ], M["asphalt"], root)
    return e25._export_exp("toxic_cracked_slab_rubble"), e25._thumb("toxic_cracked_slab_rubble")


# ---------------------------------------------------------------------------
# 5. fortress_bunker_wall (_cracked & _rubble)
# ---------------------------------------------------------------------------

def build_fortress_bunker_wall_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("fortress_bunker_wall_cracked", (0, 0, 0))
    tc.add_box("FWC_Base", (2.40, 0.88, 0.34), loc=(0, 0, 0.17), mat=M["conc_dk"], parent=root, bevel=0.03)
    tc.add_box("FWC_LowL", (1.16, 0.72, 0.60), loc=(-0.56, 0, 0.60), rot=(0, math.radians(-3), 0), mat=M["conc"], parent=root, bevel=0.03)
    tc.add_box("FWC_LowR", (1.06, 0.72, 0.54), loc=(0.60, 0.02, 0.57), rot=(math.radians(3), math.radians(5), math.radians(-4)), mat=M["conc"], parent=root, bevel=0.03)
    tc.add_box("FWC_PierL", (0.62, 0.70, 0.34), loc=(-0.82, 0, 1.06), mat=M["conc"], parent=root, bevel=0.025)
    tc.add_box("FWC_Top", (2.10, 0.82, 0.28), loc=(-0.10, 0.02, 1.32), rot=(math.radians(4), math.radians(-6), 0), mat=M["conc_dk"], parent=root, bevel=0.03)
    tc.add_box("FWC_Stripe", (2.30, 0.90, 0.12), loc=(0, 0, 0.10), mat=M["stripe_yb"], parent=root)
    for rx in (-0.18, 0.08, 0.32):
        tc.add_cyl(f"FWC_Reb_{rx:.2f}", 0.024, 0.52, loc=(rx, -0.05, 1.04), rot=(math.radians(12), math.radians(-18), 0), segs=6, mat=M["rebar"], parent=root)
    return e25._export_exp("fortress_bunker_wall_cracked"), e25._thumb("fortress_bunker_wall_cracked")


def build_fortress_bunker_wall_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("fortress_bunker_wall_rubble", (0, 0, 0))
    _rubble_chunks("FWR_Ck", [
        (-0.74, -0.06, 0.14, 0.86, 0.64, 0.26, 8, -10, 16),
        (0.06, 0.08, 0.18, 0.78, 0.68, 0.32, -6, 12, -18),
        (0.76, -0.10, 0.12, 0.72, 0.56, 0.22, 12, 8, 28),
        (-0.18, -0.34, 0.09, 0.48, 0.34, 0.16, 14, -12, 42),
    ], M["conc"], root)
    for rx, ry, rz in [(-0.42, 0.04, 18), (0.12, -0.12, -26), (0.58, 0.10, 34)]:
        tc.add_cyl(f"FWR_Reb_{rx:.2f}", 0.024, 0.46, loc=(rx, ry, 0.26), rot=(math.radians(rz), math.radians(24), 0), segs=6, mat=M["rebar"], parent=root)
    return e25._export_exp("fortress_bunker_wall_rubble"), e25._thumb("fortress_bunker_wall_rubble")


# ---------------------------------------------------------------------------
# 6. fortress_corner_bastion (_cracked & _rubble)
# ---------------------------------------------------------------------------

def build_fortress_corner_bastion_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("fortress_corner_bastion_cracked", (0, 0, 0))
    tc.add_box("CBC_LegX", (1.84, 0.72, 1.32), loc=(0.0, -0.58, 0.66), rot=(math.radians(-3), math.radians(4), 0), mat=M["conc"], parent=root, bevel=0.04)
    tc.add_box("CBC_LegY", (0.72, 1.78, 1.24), loc=(-0.58, 0.0, 0.62), rot=(math.radians(4), math.radians(-3), 0), mat=M["conc"], parent=root, bevel=0.04)
    tc.add_box("CBC_CapX", (1.68, 0.76, 0.16), loc=(-0.08, -0.58, 1.38), rot=(math.radians(-4), math.radians(6), 0), mat=M["steel_dk"], parent=root, bevel=0.02)
    tc.add_box("CBC_Trim", (0.80, 0.80, 1.38), loc=(-0.58, -0.58, 0.69), mat=M["conc_dk"], parent=root, bevel=0.04)
    _rubble_chunks("CBC_Sp", [(0.74, -0.22, 0.12, 0.42, 0.34, 0.22, 12, -16, 26), (-0.18, 0.78, 0.11, 0.38, 0.32, 0.20, -10, 12, -32)], M["conc_dk"], root)
    return e25._export_exp("fortress_corner_bastion_cracked"), e25._thumb("fortress_corner_bastion_cracked")


def build_fortress_corner_bastion_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("fortress_corner_bastion_rubble", (0, 0, 0))
    _rubble_chunks("CBR_Ck", [
        (-0.56, -0.56, 0.16, 0.82, 0.80, 0.30, 6, -8, 12),
        (0.26, -0.58, 0.12, 0.74, 0.56, 0.22, -8, 12, -20),
        (-0.58, 0.26, 0.12, 0.56, 0.74, 0.22, 10, -12, 18),
        (0.08, -0.08, 0.09, 0.44, 0.38, 0.16, 12, 10, 38),
    ], M["conc"], root)
    return e25._export_exp("fortress_corner_bastion_rubble"), e25._thumb("fortress_corner_bastion_rubble")


# ---------------------------------------------------------------------------
# 7. fortress_hesco_barrier (_cracked & _rubble)
# ---------------------------------------------------------------------------

def build_fortress_hesco_barrier_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("fortress_hesco_barrier_cracked", (0, 0, 0))
    tc.add_box("HC_DirtL", (0.98, 1.04, 0.94), loc=(-0.54, -0.04, 0.47), rot=(math.radians(5), math.radians(-4), 0), mat=M["dirt"], parent=root, bevel=0.05)
    tc.add_box("HC_DirtR", (1.06, 1.12, 0.82), loc=(0.56, 0.04, 0.41), rot=(math.radians(-6), math.radians(8), 0), mat=M["dirt"], parent=root, bevel=0.06)
    tc.add_box("HC_Spill", (0.86, 0.62, 0.22), loc=(0.64, -0.56, 0.11), rot=(0, 0, math.radians(-16)), mat=M["dirt"], parent=root, bevel=0.04)
    for sx in (-0.54, 0.54):
        for hz, tilt in [(0.24, 6), (0.64, -10)]:
            tc.add_box(f"HC_Wire_{sx:.1f}_{hz:.2f}", (1.04, 1.04, 0.035), loc=(sx, 0, hz), rot=(math.radians(tilt), 0, math.radians(-tilt)), mat=M["wire"], parent=root)
    return e25._export_exp("fortress_hesco_barrier_cracked"), e25._thumb("fortress_hesco_barrier_cracked")


def build_fortress_hesco_barrier_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("fortress_hesco_barrier_rubble", (0, 0, 0))
    tc.add_cyl("HR_MoundL", 0.78, 0.28, loc=(-0.48, 0, 0.14), segs=12, mat=M["dirt"], parent=root, radius2=0.42, bevel=0.04)
    tc.add_cyl("HR_MoundR", 0.82, 0.24, loc=(0.48, 0.04, 0.12), segs=12, mat=M["dirt"], parent=root, radius2=0.44, bevel=0.04)
    tc.add_box("HR_Wire1", (1.68, 0.74, 0.04), loc=(-0.05, 0.02, 0.16), rot=(math.radians(14), math.radians(-10), math.radians(12)), mat=M["wire"], parent=root)
    tc.add_box("HR_Wire2", (1.12, 0.58, 0.035), loc=(0.34, -0.18, 0.12), rot=(math.radians(-12), math.radians(16), math.radians(-22)), mat=M["wire"], parent=root)
    return e25._export_exp("fortress_hesco_barrier_rubble"), e25._thumb("fortress_hesco_barrier_rubble")


# ---------------------------------------------------------------------------
# 8. foundry_steel_i_beam (_cracked & _rubble)
# ---------------------------------------------------------------------------

def _one_ibeam(name, length, loc, rot, mat, flange_mat, parent):
    grp = tc.make_empty(name, loc, rot, parent=parent)
    tc.add_box(f"{name}_W", (length, 0.14, 0.36), loc=(0, 0, 0), mat=mat, parent=grp, bevel=0.015)
    tc.add_box(f"{name}_B", (length + 0.02, 0.40, 0.08), loc=(0, 0, -0.19), mat=flange_mat, parent=grp, bevel=0.01)
    tc.add_box(f"{name}_T", (length + 0.02, 0.40, 0.08), loc=(0, 0, 0.19), mat=flange_mat, parent=grp, bevel=0.01)


def build_foundry_steel_i_beam_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("foundry_steel_i_beam_cracked", (0, 0, 0))
    _one_ibeam("IBC_0", 2.25, (-0.08, -0.26, 0.24), (0, 0, math.radians(12)), M["steel_dk"], M["steel"], root)
    _one_ibeam("IBC_1", 2.20, (0.14, 0.32, 0.24), (0, math.radians(6), math.radians(-18)), M["rust"], M["steel"], root)
    _one_ibeam("IBC_2", 1.75, (-0.22, 0.04, 0.62), (math.radians(8), math.radians(-14), math.radians(28)), M["steel_dk"], M["steel"], root)
    return e25._export_exp("foundry_steel_i_beam_cracked"), e25._thumb("foundry_steel_i_beam_cracked")


def build_foundry_steel_i_beam_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("foundry_steel_i_beam_rubble", (0, 0, 0))
    _one_ibeam("IBR_0", 1.25, (-0.42, -0.22, 0.18), (math.radians(18), math.radians(8), math.radians(26)), M["steel_dk"], M["steel"], root)
    _one_ibeam("IBR_1", 1.15, (0.48, 0.24, 0.16), (math.radians(-14), math.radians(-12), math.radians(-38)), M["rust"], M["steel"], root)
    _one_ibeam("IBR_2", 0.92, (0.14, -0.34, 0.14), (math.radians(78), 0, math.radians(18)), M["steel_dk"], M["steel"], root)
    return e25._export_exp("foundry_steel_i_beam_rubble"), e25._thumb("foundry_steel_i_beam_rubble")


# ---------------------------------------------------------------------------
# 9. harbor_container_half (_cracked & _rubble)
# ---------------------------------------------------------------------------

def build_harbor_container_half_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("harbor_container_half_cracked", (0, 0, 0))
    tc.add_box("HCC_Body", (1.96, 1.42, 1.38), loc=(0, 0, 0.69), rot=(math.radians(4), math.radians(-5), math.radians(2)), mat=M["corrug_blue"], parent=root, bevel=0.03)
    tc.add_box("HCC_Stripe", (1.98, 1.44, 0.14), loc=(0, 0, 1.18), rot=(math.radians(4), math.radians(-5), math.radians(2)), mat=M["white"], parent=root)
    # Popped-open bent cargo door
    tc.add_box("HCC_Door", (0.10, 0.72, 1.28), loc=(1.12, -0.44, 0.66), rot=(math.radians(6), math.radians(14), math.radians(-42)), mat=M["slate_blue"], parent=root, bevel=0.02)
    tc.add_box("HCC_Dent", (0.72, 0.16, 0.56), loc=(-0.22, -0.68, 0.68), mat=M["charred"], parent=root)
    return e25._export_exp("harbor_container_half_cracked"), e25._thumb("harbor_container_half_cracked")


def build_harbor_container_half_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("harbor_container_half_rubble", (0, 0, 0))
    tc.add_box("HCR_Base", (1.98, 1.40, 0.16), loc=(0, 0, 0.08), mat=M["steel_dk"], parent=root, bevel=0.02)
    tc.add_box("HCR_Sheet1", (1.72, 0.96, 0.09), loc=(-0.12, -0.14, 0.22), rot=(math.radians(12), math.radians(-8), math.radians(14)), mat=M["corrug_blue"], parent=root, bevel=0.015)
    tc.add_box("HCR_Sheet2", (1.28, 0.74, 0.08), loc=(0.34, 0.26, 0.20), rot=(math.radians(-14), math.radians(12), math.radians(-26)), mat=M["slate_blue"], parent=root, bevel=0.015)
    tc.add_box("HCR_Beam", (1.94, 0.12, 0.12), loc=(0.06, -0.42, 0.24), rot=(0, math.radians(8), math.radians(16)), mat=M["steel_dk"], parent=root)
    return e25._export_exp("harbor_container_half_rubble"), e25._thumb("harbor_container_half_rubble")


# ---------------------------------------------------------------------------
# 10. harbor_rope_spool (_cracked & _rubble)
# ---------------------------------------------------------------------------

def build_harbor_rope_spool_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("harbor_rope_spool_cracked", (0, 0, 0))
    tc.add_cyl("RSC_FL", 0.68, 0.12, loc=(-0.42, 0, 0.64), rot=(math.radians(8), math.radians(96), 0), segs=22, mat=M["wood"], parent=root, bevel=0.02)
    tc.add_cyl("RSC_FR", 0.62, 0.12, loc=(0.44, 0.06, 0.62), rot=(math.radians(-12), math.radians(82), math.radians(10)), segs=22, mat=M["wood"], parent=root, bevel=0.02)
    tc.add_cyl("RSC_Core", 0.54, 0.74, loc=(0, 0, 0.64), rot=(0, math.radians(90), 0), segs=20, mat=M["cable_blk"], parent=root)
    _torus("RSC_Loose1", 0.62, 0.055, (0.48, -0.34, 0.08), (0, 0, 0), M["cable_blk"], root)
    _torus("RSC_Loose2", 0.48, 0.05, (-0.36, -0.44, 0.07), (math.radians(6), math.radians(-8), 0), M["cable_blk"], root)
    return e25._export_exp("harbor_rope_spool_cracked"), e25._thumb("harbor_rope_spool_cracked")


def build_harbor_rope_spool_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("harbor_rope_spool_rubble", (0, 0, 0))
    _rubble_chunks("RSR_Wood", [
        (-0.34, -0.14, 0.06, 0.88, 0.34, 0.09, 6, -8, 22),
        (0.28, 0.22, 0.07, 0.78, 0.30, 0.09, -8, 12, -34),
        (0.08, -0.36, 0.06, 0.62, 0.22, 0.08, 10, 8, 48),
    ], M["wood"], root)
    _torus("RSR_C1", 0.58, 0.055, (0, 0, 0.12), (math.radians(10), math.radians(-6), 0), M["cable_blk"], root)
    _torus("RSR_C2", 0.44, 0.05, (0.24, -0.16, 0.16), (math.radians(-16), math.radians(14), 0), M["cable_blk"], root)
    return e25._export_exp("harbor_rope_spool_rubble"), e25._thumb("harbor_rope_spool_rubble")


# ---------------------------------------------------------------------------
# 11. harbor_crate_steel (_cracked & _rubble)
# ---------------------------------------------------------------------------

def build_harbor_crate_steel_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("harbor_crate_steel_cracked", (0, 0, 0))
    tc.add_box("SCC_Body", (1.22, 1.08, 0.90), loc=(0, 0, 0.45), rot=(math.radians(4), math.radians(-4), math.radians(3)), mat=M["slate_blue"], parent=root, bevel=0.03)
    tc.add_box("SCC_Lid", (1.26, 1.12, 0.12), loc=(0.10, -0.06, 0.94), rot=(math.radians(10), math.radians(-12), math.radians(14)), mat=M["steel_dk"], parent=root, bevel=0.02)
    tc.add_box("SCC_Band", (1.26, 1.12, 0.10), loc=(0, 0, 0.46), rot=(math.radians(4), math.radians(-4), 0), mat=M["steel_dk"], parent=root)
    return e25._export_exp("harbor_crate_steel_cracked"), e25._thumb("harbor_crate_steel_cracked")


def build_harbor_crate_steel_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("harbor_crate_steel_rubble", (0, 0, 0))
    _rubble_chunks("SCR_Pan", [
        (-0.28, -0.14, 0.08, 0.92, 0.72, 0.10, 8, -10, 18),
        (0.32, 0.20, 0.07, 0.84, 0.64, 0.09, -10, 12, -28),
        (0.06, -0.34, 0.10, 0.56, 0.42, 0.12, 16, 8, 42),
    ], M["slate_blue"], root)
    tc.add_box("SCR_Lid", (1.02, 0.82, 0.07), loc=(0.04, 0.02, 0.16), rot=(math.radians(12), math.radians(-8), math.radians(32)), mat=M["steel_dk"], parent=root)
    return e25._export_exp("harbor_crate_steel_rubble"), e25._thumb("harbor_crate_steel_rubble")


# ---------------------------------------------------------------------------
# 12. fortress_razor_coil (_cracked & _rubble)
# ---------------------------------------------------------------------------

def build_fortress_razor_coil_cracked():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("fortress_razor_coil_cracked", (0, 0, 0))
    tc.add_cyl("RzC_StL", 0.04, 0.88, loc=(-0.86, 0, 0.42), rot=(math.radians(14), math.radians(-18), 0), segs=8, mat=M["steel_dk"], parent=root)
    tc.add_cyl("RzC_StR", 0.04, 0.84, loc=(0.86, 0, 0.38), rot=(math.radians(-12), math.radians(22), 0), segs=8, mat=M["steel_dk"], parent=root)
    for i in range(6):
        x = -0.76 + i * 0.30
        _torus(f"RzC_Lp_{i}", 0.31, 0.026, (x, 0.06 if i % 2 == 0 else -0.08, 0.24),
               (math.radians(28 if i % 2 == 0 else -24), math.radians(64), math.radians(26)), M["wire"], root)
    return e25._export_exp("fortress_razor_coil_cracked"), e25._thumb("fortress_razor_coil_cracked")


def build_fortress_razor_coil_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("fortress_razor_coil_rubble", (0, 0, 0))
    for i in range(5):
        x = -0.62 + i * 0.31
        _torus(f"RzR_Lp_{i}", 0.30, 0.024, (x, (-0.12 if i % 2 == 0 else 0.14), 0.04),
               (math.radians(8 if i % 2 == 0 else -7), math.radians(6 * (i - 2)), math.radians(28 * i)), M["wire"], root)
    tc.add_cyl("RzR_Stake", 0.036, 0.78, loc=(-0.22, 0.24, 0.05), rot=(math.radians(86), 0, math.radians(22)), segs=8, mat=M["steel_dk"], parent=root)
    return e25._export_exp("fortress_razor_coil_rubble"), e25._thumb("fortress_razor_coil_rubble")


# ---------------------------------------------------------------------------
# Fast-Break & Reactive Hazard Props (_rubble ONLY — 4 files)
# ---------------------------------------------------------------------------

def build_toxic_barrel_cluster_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("toxic_barrel_cluster_rubble", (0, 0, 0))
    tc.add_cyl("TDR_Pool", 0.88, 0.035, loc=(0, 0, 0.02), segs=18, mat=M["toxic_glow"], parent=root)
    for idx, (x, y, yaw) in enumerate([(-0.36, -0.18, 28), (0.34, 0.16, -42), (0.04, 0.38, 12)]):
        tc.add_cyl(f"TDR_D_{idx}", 0.26, 0.78, loc=(x, y, 0.20), rot=(math.radians(84), math.radians(10 if idx % 2 == 0 else -8), math.radians(yaw)), segs=16, mat=M["toxic_body"], parent=root, bevel=0.015)
        tc.add_cyl(f"TDR_B_{idx}", 0.272, 0.16, loc=(x, y, 0.20), rot=(math.radians(84), math.radians(10 if idx % 2 == 0 else -8), math.radians(yaw)), segs=16, mat=M["stripe_gb"], parent=root)
    return e25._export_exp("toxic_barrel_cluster_rubble"), e25._thumb("toxic_barrel_cluster_rubble")


def build_toxic_warning_sign_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("toxic_warning_sign_rubble", (0, 0, 0))
    tc.add_cyl("SnR_Base", 0.28, 0.14, loc=(-0.18, 0.06, 0.07), segs=10, mat=M["conc_dk"], parent=root, bevel=0.02)
    tc.add_cyl("SnR_Stub", 0.05, 0.34, loc=(-0.18, 0.06, 0.22), rot=(math.radians(18), math.radians(-16), 0), segs=8, mat=M["steel_dk"], parent=root)
    tc.add_box("SnR_Back", (0.76, 0.70, 0.06), loc=(0.24, -0.06, 0.06), rot=(math.radians(8), math.radians(-10), math.radians(28)), mat=M["steel_dk"], parent=root, bevel=0.01)
    tc.add_box("SnR_Face", (0.72, 0.66, 0.03), loc=(0.24, -0.06, 0.098), rot=(math.radians(8), math.radians(-10), math.radians(28)), mat=M["bio_sign"], parent=root)
    return e25._export_exp("toxic_warning_sign_rubble"), e25._thumb("toxic_warning_sign_rubble")


def build_hazard_gas_tank_tall_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("hazard_gas_tank_tall_rubble", (0, 0, 0))
    tc.add_cyl("GTR_Scorch", 0.74, 0.03, loc=(0, 0, 0.015), segs=16, mat=M["charred"], parent=root)
    tc.add_cyl("GTR_Base", 0.42, 0.16, loc=(0, 0, 0.08), segs=16, mat=M["charred"], parent=root, bevel=0.02)
    tc.add_cyl("GTR_Shell", 0.32, 0.86, loc=(0.26, -0.14, 0.22), rot=(math.radians(82), math.radians(14), math.radians(-32)), segs=16, mat=M["hazard_red"], parent=root, bevel=0.02)
    tc.add_cyl("GTR_Band", 0.33, 0.16, loc=(0.26, -0.14, 0.22), rot=(math.radians(82), math.radians(14), math.radians(-32)), segs=16, mat=M["stripe_yb"], parent=root)
    _rubble_chunks("GTR_Ch", [(-0.34, 0.24, 0.06, 0.28, 0.22, 0.10, 14, -18, 28), (-0.18, -0.36, 0.05, 0.24, 0.18, 0.08, -10, 12, -42)], M["charred"], root)
    return e25._export_exp("hazard_gas_tank_tall_rubble"), e25._thumb("hazard_gas_tank_tall_rubble")


def build_hazard_fuel_pallet_rubble():
    tc.clear_scene(); M = _charred_mats()
    root = tc.make_empty("hazard_fuel_pallet_rubble", (0, 0, 0))
    tc.add_box("FPR_Scorch", (1.42, 1.42, 0.04), loc=(0, 0, 0.02), mat=M["charred"], parent=root)
    _rubble_chunks("FPR_W", [
        (-0.32, -0.22, 0.06, 0.88, 0.20, 0.07, 4, -6, 18),
        (0.28, 0.18, 0.07, 0.78, 0.20, 0.07, -6, 8, -26),
        (0.08, -0.34, 0.06, 0.68, 0.18, 0.07, 6, 4, 42),
    ], M["charred"], root)
    for idx, (x, y, yaw) in enumerate([(-0.34, 0.24, 22), (0.34, -0.20, -36), (0.14, 0.34, 62)]):
        tc.add_box(f"FPR_Can_{idx}", (0.38, 0.32, 0.18), loc=(x, y, 0.14), rot=(math.radians(14), math.radians(-18), math.radians(yaw)), mat=M["hazard_red"] if idx < 2 else M["charred"], parent=root, bevel=0.02)
    return e25._export_exp("hazard_fuel_pallet_rubble"), e25._thumb("hazard_fuel_pallet_rubble")


def build_all_28_variants():
    jobs = [
        build_toxic_vat_large_cracked, build_toxic_vat_large_rubble,
        build_toxic_pipe_elbow_cracked, build_toxic_pipe_elbow_rubble,
        build_toxic_filter_vent_cracked, build_toxic_filter_vent_rubble,
        build_toxic_cracked_slab_cracked, build_toxic_cracked_slab_rubble,
        build_fortress_bunker_wall_cracked, build_fortress_bunker_wall_rubble,
        build_fortress_corner_bastion_cracked, build_fortress_corner_bastion_rubble,
        build_fortress_hesco_barrier_cracked, build_fortress_hesco_barrier_rubble,
        build_foundry_steel_i_beam_cracked, build_foundry_steel_i_beam_rubble,
        build_harbor_container_half_cracked, build_harbor_container_half_rubble,
        build_harbor_rope_spool_cracked, build_harbor_rope_spool_rubble,
        build_harbor_crate_steel_cracked, build_harbor_crate_steel_rubble,
        build_fortress_razor_coil_cracked, build_fortress_razor_coil_rubble,
        build_toxic_barrel_cluster_rubble, build_toxic_warning_sign_rubble,
        build_hazard_gas_tank_tall_rubble, build_hazard_fuel_pallet_rubble,
    ]
    stats, thumbs = [], []
    for fn in jobs:
        st, th = fn()
        stats.append(st)
        thumbs.append(th)

    s1 = bp._stitch_grid(thumbs[:8], cols=4, out_name="exp25_var_sheet_1.png", tile_sz=320)
    s2 = bp._stitch_grid(thumbs[8:16], cols=4, out_name="exp25_var_sheet_2.png", tile_sz=320)
    s3 = bp._stitch_grid(thumbs[16:24], cols=4, out_name="exp25_var_sheet_3.png", tile_sz=320)
    s4 = bp._stitch_grid(thumbs[24:], cols=4, out_name="exp25_var_sheet_4.png", tile_sz=320)
    return {"count": len(stats), "sheets": [s1, s2, s3, s4]}
