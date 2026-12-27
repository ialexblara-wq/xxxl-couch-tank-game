"""
Batch-generator for ALL missing *_cracked and *_rubble destructible prop variants (19 GLBs).
Matches our exact 70/30 stylized-realistic beveled style, 512x512 clean PBR maps,
and bottom-center (Z = 0) 1m grid origin!

Generated variants:
  - wall_concrete_corner_{cracked, rubble}
  - sandbag_barricade_cracked
  - czech_hedgehog_cracked
  - chain_link_fence_cracked
  - pallet_stack_cracked
  - roadblock_gate_arm_cracked
  - crate_metal_ammo_{cracked, rubble}
  - crate_wood_supply_{cracked, rubble}
  - barrel_fuel_red_{cracked, rubble}
  - barrel_acid_green_{cracked, rubble}
  - forklift_parked_{cracked, rubble}
  - fuel_storage_tank_{cracked, rubble}
"""

import math
import bpy
from mathutils import Vector, Matrix, Euler
import tank_common as tc
import build_props as bp
import build_props_expansion as bpe
import build_props_final as bpf


# ---------------------------------------------------------------------------
# 1. wall_concrete_corner (cracked + rubble)
# ---------------------------------------------------------------------------

def build_wall_concrete_corner_cracked():
    tc.clear_scene(); M = bp._mats(); r = tc.make_empty("wall_concrete_corner_cracked", (0, 0, 0))
    tc.add_box("CB_X", (1.24, 0.56, 0.14), loc=(0.34, -0.50, 0.07), mat=M["conc_dark"], parent=r, bevel=0.02)
    tc.add_box("CB_Y", (0.56, 1.24, 0.14), loc=(-0.50, 0.34, 0.07), mat=M["conc_dark"], parent=r, bevel=0.02)
    tc.add_box("C_BodyX", (0.98, 0.44, 0.68), loc=(0.44, -0.50, 0.48), rot=(0, math.radians(3), 0), mat=M["conc"], parent=r, bevel=0.028)
    tc.add_box("C_BodyY", (0.44, 0.96, 0.64), loc=(-0.50, 0.45, 0.46), rot=(math.radians(-4), 0, 0), mat=M["conc"], parent=r, bevel=0.028)
    # Chipped corner stump + exposed rebar
    tc.add_box("C_Stump", (0.54, 0.54, 0.52), loc=(-0.50, -0.50, 0.26), mat=M["conc_dark"], parent=r, bevel=0.03)
    for ox, oy, oz in ((-0.36, -0.44, 0.58), (-0.44, -0.34, 0.66), (-0.28, -0.52, 0.48)):
        tc.add_cyl(f"C_Reb_{ox:.2f}", 0.018, 0.42, loc=(ox, oy, oz), rot=(math.radians(18), math.radians(-14), 0), mat=M["steel_dark"], parent=r, segs=8)
    tc.add_box("C_CapX", (0.94, 0.52, 0.13), loc=(0.46, -0.50, 0.87), rot=(0, math.radians(5), 0), mat=M["conc_dark"], parent=r, bevel=0.025)
    tc.add_box("C_CapY", (0.52, 0.90, 0.13), loc=(-0.50, 0.48, 0.83), rot=(math.radians(-5), 0, 0), mat=M["conc_dark"], parent=r, bevel=0.025)
    tc.add_box("C_HazX", (0.92, 0.032, 0.13), loc=(0.44, -0.735, 0.26), mat=M["hazard"], parent=r, bevel=0.005)
    tc.add_box("C_HazY", (0.032, 0.90, 0.13), loc=(-0.735, 0.45, 0.26), mat=M["hazard"], parent=r, bevel=0.005)
    return bp._export_prop("wall_concrete_corner_cracked"), bp._render_prop_thumb("wall_concrete_corner_cracked")


def build_wall_concrete_corner_rubble():
    tc.clear_scene(); M = bp._mats(); r = tc.make_empty("wall_concrete_corner_rubble", (0, 0, 0))
    tc.add_sphere("CR_Mound", 0.55, loc=(-0.18, -0.18, 0.02), scale=(1.55, 1.55, 0.24), mat=M["dirt"], parent=r)
    for i, (cx, cy, sx, sy, sz, rz, mt) in enumerate([
        (-0.48, -0.48, 0.54, 0.54, 0.26, 12, M["conc_dark"]),
        (0.32, -0.50, 0.58, 0.36, 0.20, -18, M["conc"]),
        (-0.50, 0.34, 0.36, 0.56, 0.22, 24, M["conc"]),
        (0.68, -0.34, 0.32, 0.24, 0.14, 38, M["hazard"]),
        (-0.30, 0.68, 0.28, 0.22, 0.14, -32, M["conc_dark"]),
    ]):
        tc.add_box(f"CR_Chunk_{i}", (sx, sy, sz), loc=(cx, cy, sz * 0.45),
                   rot=(math.radians(8), math.radians(-6), math.radians(rz)), mat=mt, parent=r, bevel=0.025)
    return bp._export_prop("wall_concrete_corner_rubble"), bp._render_prop_thumb("wall_concrete_corner_rubble")


# ---------------------------------------------------------------------------
# 2. Missing _cracked states for existing 2-state props
# ---------------------------------------------------------------------------

def build_sandbag_barricade_cracked():
    tc.clear_scene(); M = bp._mats(); r = tc.make_empty("sandbag_barricade_cracked", (0, 0, 0))
    tc.add_sphere("SB_Spill", 0.36, loc=(0.0, 0.18, 0.02), scale=(1.65, 0.9, 0.20), mat=M["dirt"], parent=r)
    # Breached center missing upper bags, tilted side stacks
    bags = [
        (-0.76, -0.10, 0.10, 0.0, 0.0, 0.30, M["bag"]),
        (-0.40, 0.02, 0.10, 0.06, 0.0, 0.14, M["bag_dark"]),
        (0.40, 0.02, 0.10, -0.05, 0.0, -0.18, M["bag_dark"]),
        (0.76, -0.10, 0.10, 0.0, 0.0, -0.32, M["bag"]),
        (-0.62, -0.06, 0.26, 0.10, 0.08, 0.25, M["bag_dark"]),
        (0.62, -0.04, 0.26, -0.10, -0.08, -0.22, M["bag"]),
        (-0.68, -0.08, 0.42, 0.16, 0.12, 0.42, M["bag"]),
        (0.66, -0.06, 0.40, -0.12, -0.18, -0.36, M["bag_dark"]),
        (-0.04, 0.28, 0.09, 0.12, 0.14, 0.52, M["bag"]),
    ]
    for i, (x, y, z, rx, ry, rz, mt) in enumerate(bags):
        b = tc.add_sphere(f"SBC_{i}", 0.22, loc=(x, y, z), scale=(1.18, 0.94, 0.50), segs=12, rings=8, mat=mt, parent=r)
        b.rotation_euler = Euler((rx, ry, rz), 'XYZ')
    return bp._export_prop("sandbag_barricade_cracked"), bp._render_prop_thumb("sandbag_barricade_cracked")


def build_czech_hedgehog_cracked():
    tc.clear_scene(); M = bpe._ext_mats(); r = tc.make_empty("czech_hedgehog_cracked", (0, 0, 0))
    angles = [
        ((0, 0, 0.48), (math.radians(48), math.radians(6), math.radians(10)), 1.38),
        ((0.06, -0.04, 0.44), (math.radians(30), math.radians(-12), math.radians(126)), 1.24),
        ((-0.05, 0.05, 0.46), (math.radians(42), math.radians(10), math.radians(235)), 1.16),
    ]
    for i, (loc, rot, ln) in enumerate(angles):
        bpe._make_ibeam(f"HC_Beam_{i}", ln, 0.16, 0.18, M["gunmetal"], r, loc=loc, rot=rot)
        rm = Euler(rot, 'XYZ').to_matrix()
        tip = Vector(loc) + (rm @ Vector((0, 0.54, 0)))
        tc.add_box(f"HC_Tip_{i}", (0.17, 0.17, 0.19), loc=tuple(tip), rot=rot, mat=M["hazard"], parent=r, bevel=0.008)
    tc.add_box("HC_Hub", (0.28, 0.28, 0.26), loc=(0, 0, 0.46), rot=(0.12, -0.08, 0.15), mat=M["steel_dark"], parent=r, bevel=0.02)
    return bp._export_prop("czech_hedgehog_cracked"), bp._render_prop_thumb("czech_hedgehog_cracked")


def build_chain_link_fence_cracked():
    tc.clear_scene(); M = bpe._ext_mats(); r = tc.make_empty("chain_link_fence_cracked", (0, 0, 0))
    for sx, tilt in ((-0.94, -8), (0.0, 14), (0.94, 4)):
        tc.add_box(f"FC_Foot_{sx:.2f}", (0.20, 0.22, 0.14), loc=(sx, 0, 0.07), mat=M["conc_dark"], parent=r, bevel=0.016)
        tc.add_cyl(f"FC_Post_{sx:.2f}", 0.042, 0.88, loc=(sx, 0.04 if sx == 0 else 0, 0.52),
                   rot=(math.radians(tilt), 0, math.radians(tilt * 0.4)), segs=12, mat=M["steel"], parent=r)
    tc.add_cyl_x("FC_TopRail_L", 0.032, 0.96, loc=(-0.48, 0.04, 0.88), segs=10, mat=M["steel"], parent=r)
    tc.add_cyl_x("FC_TopRail_R", 0.032, 0.96, loc=(0.48, 0.06, 0.72), segs=10, mat=M["steel"], parent=r)
    tc.add_decal_quad("FC_Mesh_L", 0.92, 0.72, (-0.48, 0.04, 0.52), (math.radians(10), 0, 0), M["chainlink"], parent=r)
    tc.add_decal_quad("FC_Mesh_LB", 0.92, 0.72, (-0.48, 0.03, 0.52), (math.radians(-10), 0, math.pi), M["chainlink"], parent=r)
    tc.add_decal_quad("FC_Mesh_R", 0.92, 0.56, (0.48, 0.12, 0.42), (math.radians(-28), 0, 0), M["chainlink"], parent=r)
    return bp._export_prop("chain_link_fence_cracked"), bp._render_prop_thumb("chain_link_fence_cracked")


def build_pallet_stack_cracked():
    tc.clear_scene(); M = bpf._fin_mats(); r = tc.make_empty("pallet_stack_cracked", (0, 0, 0))
    for sx in (-0.38, 0.0, 0.38):
        tc.add_box(f"PC_Rail_{sx:.2f}", (0.12, 0.96, 0.08), loc=(sx, 0, 0.04), mat=M["wood_dark"], parent=r, bevel=0.008)
    for sy in (-0.34, 0.0, 0.34):
        tc.add_box(f"PC_Slat_{sy:.2f}", (0.94, 0.16, 0.04), loc=(0, sy, 0.10), rot=(0, 0, math.radians(4 if sy == 0 else -3)), mat=M["wood"], parent=r, bevel=0.006)
    tc.add_box("PC_BoxA", (0.50, 0.50, 0.42), loc=(-0.20, -0.10, 0.34), rot=(0.06, -0.10, 0.24), mat=M["cardboard"], parent=r, bevel=0.018)
    tc.add_box("PC_BoxB", (0.42, 0.44, 0.34), loc=(0.28, 0.18, 0.28), rot=(-0.10, 0.12, -0.35), mat=M["olive"], parent=r, bevel=0.018)
    return bp._export_prop("pallet_stack_cracked"), bp._render_prop_thumb("pallet_stack_cracked")


def build_roadblock_gate_arm_cracked():
    tc.clear_scene(); M = bpf._fin_mats(); r = tc.make_empty("roadblock_gate_arm_cracked", (0, 0, 0))
    tc.add_box("GC_Pad", (0.64, 0.64, 0.12), loc=(-0.72, 0, 0.06), mat=M["conc_dark"], parent=r, bevel=0.02)
    tc.add_box("GC_Box", (0.44, 0.44, 0.90), loc=(-0.72, 0, 0.57), rot=(0, math.radians(5), 0), mat=M["yellow"], parent=r, bevel=0.028)
    tc.add_box("GC_Pivot", (0.18, 0.54, 0.22), loc=(-0.72, 0, 0.86), mat=M["steel_dark"], parent=r, bevel=0.015)
    # Bent half-hanging striped arm anchored flush to the hinge pivot at (-0.72, 0.28, 0.86)
    ang = math.radians(28)
    piv = Vector((-0.72, 0.28, 0.86))
    arm_ctr = piv + Vector((0.84 * math.cos(ang), 0.0, -0.84 * math.sin(ang)))
    cw_ctr = piv + Vector((-0.14 * math.cos(ang), 0.0, 0.14 * math.sin(ang)))
    tc.add_box("GC_ArmBent", (1.68, 0.07, 0.13), loc=tuple(arm_ctr), rot=(0, ang, 0), mat=M["rw_gate"], parent=r, bevel=0.01)
    tc.add_box("GC_Counterweight", (0.30, 0.10, 0.16), loc=tuple(cw_ctr), rot=(0, ang, 0), mat=M["steel_dark"], parent=r, bevel=0.012)
    return bp._export_prop("roadblock_gate_arm_cracked"), bp._render_prop_thumb("roadblock_gate_arm_cracked")


# ---------------------------------------------------------------------------
# 3. Crates (metal ammo + wood supply) — cracked + rubble
# ---------------------------------------------------------------------------

def build_crate_metal_ammo_cracked():
    tc.clear_scene(); M = bp._mats(); r = tc.make_empty("crate_metal_ammo_cracked", (0, 0, 0))
    tc.add_box("CM_Body", (0.90, 0.90, 0.68), loc=(0, 0, 0.34), rot=(0.05, -0.06, 0.04), mat=M["olive"], parent=r, bevel=0.03)
    # Skewed ajar lid cracked open
    tc.add_box("CM_Lid", (0.96, 0.96, 0.13), loc=(0.08, 0.06, 0.74), rot=(0.14, -0.18, 0.22), mat=M["olive"], parent=r, bevel=0.024)
    for sx in (-1, 1):
        for sy in (-1, 1):
            tc.add_box(f"CM_C_{sx}_{sy}", (0.13, 0.13, 0.74), loc=(sx * 0.41, sy * 0.41, 0.37), mat=M["steel_dark"], parent=r, bevel=0.012)
    return bp._export_prop("crate_metal_ammo_cracked"), bp._render_prop_thumb("crate_metal_ammo_cracked")


def build_crate_metal_ammo_rubble():
    tc.clear_scene(); M = bp._mats(); r = tc.make_empty("crate_metal_ammo_rubble", (0, 0, 0))
    tc.add_box("CMR_Lid", (0.88, 0.76, 0.08), loc=(0.12, 0.08, 0.06), rot=(0.06, -0.08, 0.38), mat=M["olive"], parent=r, bevel=0.02)
    tc.add_box("CMR_Side", (0.72, 0.10, 0.46), loc=(-0.22, -0.18, 0.08), rot=(math.radians(78), 0, -0.45), mat=M["olive"], parent=r, bevel=0.016)
    tc.add_box("CMR_Corner", (0.16, 0.66, 0.16), loc=(0.32, -0.26, 0.08), rot=(0, 0.12, 0.72), mat=M["steel_dark"], parent=r, bevel=0.01)
    return bp._export_prop("crate_metal_ammo_rubble"), bp._render_prop_thumb("crate_metal_ammo_rubble")


def build_crate_wood_supply_cracked():
    tc.clear_scene(); M = bp._mats(); r = tc.make_empty("crate_wood_supply_cracked", (0, 0, 0))
    tc.add_box("CW_Core", (0.86, 0.86, 0.76), loc=(0, 0, 0.38), rot=(-0.05, 0.08, -0.04), mat=M["wood"], parent=r, bevel=0.018)
    tc.add_box("CW_Lid", (0.88, 0.46, 0.08), loc=(-0.08, 0.22, 0.82), rot=(0.24, -0.12, 0.18), mat=M["wood_dark"], parent=r, bevel=0.01)
    for sx in (-0.42, 0.42):
        for sy in (-0.42, 0.42):
            tc.add_box(f"CW_Post_{sx:.1f}_{sy:.1f}", (0.12, 0.12, 0.84), loc=(sx, sy, 0.42), mat=M["wood_dark"], parent=r, bevel=0.012)
    tc.add_box("CW_Splinter", (0.68, 0.08, 0.08), loc=(0.24, -0.46, 0.16), rot=(0, 0.32, -0.4), mat=M["wood"], parent=r, bevel=0.008)
    return bp._export_prop("crate_wood_supply_cracked"), bp._render_prop_thumb("crate_wood_supply_cracked")


def build_crate_wood_supply_rubble():
    tc.clear_scene(); M = bp._mats(); r = tc.make_empty("crate_wood_supply_rubble", (0, 0, 0))
    for i, (loc, rot, sz, mt) in enumerate([
        ((-0.18, 0.14, 0.04), (0, 0, 0.36), (0.84, 0.18, 0.05), M["wood"]),
        ((0.20, -0.16, 0.04), (0.04, 0, -0.52), (0.76, 0.16, 0.05), M["wood_dark"]),
        ((0.02, 0.02, 0.09), (0.14, -0.10, 0.82), (0.68, 0.18, 0.05), M["wood"]),
        ((-0.34, -0.22, 0.06), (0, 0, 0.18), (0.16, 0.16, 0.10), M["steel_dark"]),
    ]):
        tc.add_box(f"CWR_{i}", sz, loc=loc, rot=rot, mat=mt, parent=r, bevel=0.01)
    return bp._export_prop("crate_wood_supply_rubble"), bp._render_prop_thumb("crate_wood_supply_rubble")


# ---------------------------------------------------------------------------
# 4. Explosive Barrels (fuel red + acid green) — cracked + rubble
# ---------------------------------------------------------------------------

def build_barrel_fuel_red_cracked():
    tc.clear_scene(); M = bp._mats(); r = tc.make_empty("barrel_fuel_red_cracked", (0, 0, 0))
    m_fuel = tc.make_emissive_mat("Mat_FuelLeakOrange", (1.0, 0.34, 0.04), strength=1.8, base_rgb=(0.90, 0.24, 0.03), roughness=0.22)
    ctr = Vector((0.04, 0, 0.46))
    rot = (0.08, -0.12, 0.0)
    rm = Euler(rot, 'XYZ').to_matrix()
    tc.add_cyl("FRC_Body", 0.34, 0.90, loc=tuple(ctr), rot=rot, mat=M["red"], parent=r, segs=24, bevel=0.022)
    tc.add_cyl("FRC_Band", 0.352, 0.22, loc=tuple(ctr), rot=rot, mat=M["gold"], parent=r, segs=24, bevel=0.01)
    for dz in (-0.38, 0.18, 0.43):
        rloc = ctr + (rm @ Vector((0, 0, dz)))
        tc.add_cyl(f"FRC_Rib_{dz:+.2f}", 0.362, 0.048, loc=tuple(rloc), rot=rot, mat=M["steel_dark"], parent=r, segs=24)
    # Glowing orange-red fuel leak puddle at base + scorch smear
    tc.add_sphere("FRC_LeakOuter", 0.40, loc=(0.24, 0.20, 0.014), scale=(1.25, 0.95, 0.06), mat=M["steel_dark"], parent=r)
    tc.add_sphere("FRC_Leak", 0.32, loc=(0.24, 0.20, 0.022), scale=(1.15, 0.85, 0.08), mat=m_fuel, parent=r)
    return bp._export_prop("barrel_fuel_red_cracked"), bp._render_prop_thumb("barrel_fuel_red_cracked")


def build_barrel_fuel_red_rubble():
    tc.clear_scene(); M = bp._mats(); r = tc.make_empty("barrel_fuel_red_rubble", (0, 0, 0))
    tc.add_sphere("FRR_Scorch", 0.46, loc=(0, 0, 0.015), scale=(1.3, 1.15, 0.08), mat=M["steel_dark"], parent=r)
    tc.add_cyl("FRR_Shell", 0.32, 0.56, loc=(0.08, 0.06, 0.18), rot=(math.radians(78), 0.18, 0.42), mat=M["red"], parent=r, segs=20, bevel=0.02)
    tc.add_cyl("FRR_Band", 0.33, 0.14, loc=(0.08, 0.06, 0.18), rot=(math.radians(78), 0.18, 0.42), mat=M["gold"], parent=r, segs=20)
    tc.add_cyl("FRR_Lid", 0.31, 0.05, loc=(-0.38, -0.26, 0.04), rot=(0.08, -0.10, 0.3), mat=M["steel_dark"], parent=r, segs=18)
    return bp._export_prop("barrel_fuel_red_rubble"), bp._render_prop_thumb("barrel_fuel_red_rubble")


def build_barrel_acid_green_cracked():
    tc.clear_scene(); M = bp._mats(); r = tc.make_empty("barrel_acid_green_cracked", (0, 0, 0))
    ctr = Vector((-0.03, 0, 0.46))
    rot = (-0.08, 0.10, 0.0)
    rm = Euler(rot, 'XYZ').to_matrix()
    tc.add_cyl("AGC_Body", 0.34, 0.90, loc=tuple(ctr), rot=rot, mat=M["steel"], parent=r, segs=24, bevel=0.022)
    tc.add_cyl("AGC_Glow", 0.354, 0.24, loc=tuple(ctr), rot=rot, mat=M["acid"], parent=r, segs=24)
    for dz in (-0.38, 0.18, 0.43):
        rloc = ctr + (rm @ Vector((0, 0, dz)))
        tc.add_cyl(f"AGC_Band_{dz:+.2f}", 0.362, 0.05, loc=tuple(rloc), rot=rot, mat=M["steel_dark"], parent=r, segs=24)
    tc.add_sphere("AGC_Pool", 0.46, loc=(0.18, 0.22, 0.016), scale=(1.25, 1.0, 0.08), mat=M["acid"], parent=r)
    return bp._export_prop("barrel_acid_green_cracked"), bp._render_prop_thumb("barrel_acid_green_cracked")


def build_barrel_acid_green_rubble():
    tc.clear_scene(); M = bp._mats(); r = tc.make_empty("barrel_acid_green_rubble", (0, 0, 0))
    tc.add_sphere("AGR_Pool", 0.60, loc=(0, 0, 0.018), scale=(1.25, 1.15, 0.08), mat=M["acid"], parent=r)
    tc.add_cyl("AGR_Shell", 0.32, 0.56, loc=(-0.08, -0.04, 0.18), rot=(math.radians(82), -0.16, -0.52), mat=M["steel"], parent=r, segs=20, bevel=0.02)
    tc.add_cyl("AGR_Cap", 0.18, 0.07, loc=(0.38, 0.24, 0.05), mat=M["acid"], parent=r, segs=16)
    return bp._export_prop("barrel_acid_green_rubble"), bp._render_prop_thumb("barrel_acid_green_rubble")


# ---------------------------------------------------------------------------
# 5. Destructible Heavy Props (forklift_parked + fuel_storage_tank) — cracked + rubble
# ---------------------------------------------------------------------------

def build_forklift_parked_cracked():
    tc.clear_scene(); M = bpf._fin_mats(); r = tc.make_empty("forklift_parked_cracked", (0, 0, 0))
    for sx in (-0.42, 0.42):
        tc.add_cyl_x(f"FKC_WF_{sx:.2f}", 0.22, 0.16, loc=(sx, 0.30, 0.21), segs=16, mat=M["tire"], parent=r)
        tc.add_cyl_x(f"FKC_WR_{sx:.2f}", 0.17, 0.14, loc=(sx, -0.44, 0.16), segs=14, mat=M["tire"], parent=r)
    tc.add_box("FKC_Body", (0.78, 0.96, 0.54), loc=(0, -0.14, 0.44), rot=(0.06, -0.10, 0), mat=M["mustard"], parent=r, bevel=0.04)
    tc.add_box("FKC_Roof", (0.74, 0.68, 0.06), loc=(0.08, -0.14, 1.32), rot=(0.14, 0.16, 0.12), mat=M["steel_dark"], parent=r, bevel=0.012)
    for sx in (-0.24, 0.24):
        tc.add_box(f"FKC_Mast_{sx:.2f}", (0.08, 0.09, 1.44), loc=(sx, 0.48, 0.78), rot=(math.radians(12), 0, 0), mat=M["gunmetal"], parent=r, bevel=0.01)
        tc.add_box(f"FKC_Tine_{sx:.2f}", (0.10, 0.76, 0.045), loc=(sx, 0.86, 0.14), rot=(0, 0, math.radians(8 if sx > 0 else -5)), mat=M["steel"], parent=r, bevel=0.008)
    return bp._export_prop("forklift_parked_cracked"), bp._render_prop_thumb("forklift_parked_cracked")


def build_forklift_parked_rubble():
    tc.clear_scene(); M = bpf._fin_mats(); r = tc.make_empty("forklift_parked_rubble", (0, 0, 0))
    tc.add_sphere("FKR_Scorch", 0.68, loc=(0, 0, 0.018), scale=(1.15, 1.35, 0.08), mat=M["steel_dark"], parent=r)
    tc.add_box("FKR_Frame", (0.78, 0.88, 0.30), loc=(0, -0.12, 0.18), rot=(0.10, -0.18, 0.28), mat=M["gunmetal"], parent=r, bevel=0.03)
    tc.add_box("FKR_Cage", (0.68, 0.62, 0.07), loc=(0.24, 0.16, 0.22), rot=(0.28, -0.22, -0.45), mat=M["steel_dark"], parent=r, bevel=0.015)
    tc.add_cyl("FKR_Tire", 0.21, 0.15, loc=(-0.54, 0.28, 0.10), rot=(0.08, 0.12, 0.32), segs=16, mat=M["tire"], parent=r)
    tc.add_box("FKR_Tine", (0.10, 0.76, 0.045), loc=(0.34, -0.46, 0.05), rot=(0, 0, 0.78), mat=M["steel"], parent=r, bevel=0.008)
    return bp._export_prop("forklift_parked_rubble"), bp._render_prop_thumb("forklift_parked_rubble")


def build_fuel_storage_tank_cracked():
    tc.clear_scene(); M = bpe._ext_mats(); r = tc.make_empty("fuel_storage_tank_cracked", (0, 0, 0))
    tc.add_box("FSC_Pad", (2.96, 1.46, 0.14), loc=(0, 0, 0.07), mat=M["conc_dark"], parent=r, bevel=0.025)
    for sx in (-0.86, 0.86):
        tc.add_box(f"FSC_Cradle_{sx:.2f}", (0.28, 1.20, 0.50), loc=(sx, 0, 0.38), rot=(0, 0.08 if sx > 0 else -0.06, 0), mat=M["gunmetal"], parent=r, bevel=0.025)
    tc.add_cyl("FSC_Body", 0.55, 2.34, loc=(0, 0, 0.90), rot=(0.04, math.pi * 0.5 + 0.06, 0), segs=24, mat=M["white"], parent=r, bevel=0.03)
    tc.add_cyl("FSC_RedBand", 0.562, 0.44, loc=(0, 0, 0.90), rot=(0.04, math.pi * 0.5 + 0.06, 0), segs=24, mat=M["red"], parent=r)
    tc.add_sphere("FSC_Scorch", 0.44, loc=(0.24, 0.44, 0.92), scale=(0.9, 0.35, 0.65), mat=M["steel_dark"], parent=r)
    tc.add_sphere("FSC_Glow", 0.30, loc=(0.26, 0.52, 0.90), scale=(0.75, 0.25, 0.42), mat=M["amber"], parent=r)
    return bp._export_prop("fuel_storage_tank_cracked"), bp._render_prop_thumb("fuel_storage_tank_cracked")


def build_fuel_storage_tank_rubble():
    tc.clear_scene(); M = bpe._ext_mats(); r = tc.make_empty("fuel_storage_tank_rubble", (0, 0, 0))
    tc.add_box("FSR_Pad", (2.96, 1.46, 0.14), loc=(0, 0, 0.07), mat=M["conc_dark"], parent=r, bevel=0.025)
    tc.add_sphere("FSR_Scorch", 0.92, loc=(0, 0, 0.14), scale=(1.45, 0.72, 0.08), mat=M["steel_dark"], parent=r)
    # Collapsed torn half-shells on concrete pad
    tc.add_cyl("FSR_ShellL", 0.48, 1.05, loc=(-0.72, 0.08, 0.34), rot=(0.14, math.pi * 0.5 + 0.22, -0.24), segs=20, mat=M["white"], parent=r, bevel=0.02)
    tc.add_cyl("FSR_ShellR", 0.46, 0.96, loc=(0.76, -0.10, 0.32), rot=(-0.12, math.pi * 0.5 - 0.24, 0.28), segs=20, mat=M["white"], parent=r, bevel=0.02)
    tc.add_box("FSR_RedScrap", (0.58, 0.44, 0.12), loc=(0.04, 0.18, 0.22), rot=(0.22, -0.16, 0.48), mat=M["red"], parent=r, bevel=0.02)
    return bp._export_prop("fuel_storage_tank_rubble"), bp._render_prop_thumb("fuel_storage_tank_rubble")


def build_all_missing_variants():
    jobs = [
        build_wall_concrete_corner_cracked, build_wall_concrete_corner_rubble,
        build_sandbag_barricade_cracked, build_czech_hedgehog_cracked,
        build_chain_link_fence_cracked, build_pallet_stack_cracked,
        build_roadblock_gate_arm_cracked,
        build_crate_metal_ammo_cracked, build_crate_metal_ammo_rubble,
        build_crate_wood_supply_cracked, build_crate_wood_supply_rubble,
        build_barrel_fuel_red_cracked, build_barrel_fuel_red_rubble,
        build_barrel_acid_green_cracked, build_barrel_acid_green_rubble,
        build_forklift_parked_cracked, build_forklift_parked_rubble,
        build_fuel_storage_tank_cracked, build_fuel_storage_tank_rubble,
    ]
    stats, thumbs = [], []
    for fn in jobs:
        st, th = fn()
        stats.append(st)
        thumbs.append(th)

    s1 = bp._stitch_grid(thumbs[:10], cols=5, out_name="dmg_variants_sheet_1.png", tile_sz=384)
    s2 = bp._stitch_grid(thumbs[10:], cols=5, out_name="dmg_variants_sheet_2.png", tile_sz=384)
    return {"variants": stats, "sheets": [s1, s2]}
