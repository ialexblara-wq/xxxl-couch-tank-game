"""
Build 4 bespoke 85/15 realistic landmark .glb models for the XXXXL map reworks:
  1. wooden_bridge_span.glb      (Forest creek crossing)
  2. lumber_stack_pile.glb       (Forest sawmill timber cover)
  3. outpost_central_bastion.glb (Outpost central octagonal bunker + comms dish tower)
  4. railyard_brick_shed.glb     (Railyard ruined brick locomotive shed w/ open bays & steel trusses)
"""

import math
import os
import random
import bpy
import bmesh
from mathutils import Matrix, Vector

OUT_DIR = r"C:\Users\ialex\.gemini\antigravity\scratch\tank_game_3d\godot_project\assets\xxxxl_landmarks"
PREV_DIR = r"C:\Users\ialex\.gemini\antigravity\brain\9cc34bb7-e67f-4619-8d22-a913345dec50\prop_previews"
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(PREV_DIR, exist_ok=True)


def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m, do_unlink=True)
    for mat in list(bpy.data.materials): bpy.data.materials.remove(mat, do_unlink=True)
    for c in list(bpy.data.cameras): bpy.data.cameras.remove(c, do_unlink=True)
    for l in list(bpy.data.lights): bpy.data.lights.remove(l, do_unlink=True)


def make_mat(name, color, roughness=0.88, metallic=0.0, emission=None, em_str=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    # Subtle procedural noise bump for close-up realism without muddying silhouette
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 9.0
    ns.inputs["Detail"].default_value = 6.0
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.14
    bp.inputs["Distance"].default_value = 0.04
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    nt.links.new(ns.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = em_str
    return m


def add_box(name, loc, size, mat, rot=(0, 0, 0), bevel=0.03):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        mod = o.modifiers.new("Bev", 'BEVEL')
        mod.width = min(bevel, min(size) * 0.25)
        mod.segments = 2
        bpy.ops.object.modifier_apply(modifier=mod.name)
    o.data.materials.append(mat)
    return o


def add_cyl(name, loc, radius, depth, mat, rot=(0, 0, 0), segs=12, top_r=None):
    if top_r is None:
        top_r = radius
    bpy.ops.mesh.primitive_cone_add(vertices=segs, radius1=radius, radius2=top_r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    return o


def finish_export(name):
    objs = [o for o in bpy.data.objects if o.type == 'MESH']
    bpy.context.view_layer.update()
    mn_z = min((o.matrix_world @ Vector(c)).z for o in objs for c in o.bound_box)
    for o in objs:
        o.location.z -= mn_z
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    out_p = os.path.join(OUT_DIR, name + ".glb")
    bpy.ops.export_scene.gltf(
        filepath=out_p, export_format='GLB', use_selection=True,
        export_yup=True, export_apply=True, export_materials='EXPORT',
    )
    return {"file": name + ".glb", "mb": round(os.path.getsize(out_p)/(1024*1024), 2)}


def build_wooden_bridge():
    clear()
    wood_dk = make_mat("WoodDark", (0.21, 0.16, 0.11), 0.92)
    wood_md = make_mat("WoodMid", (0.31, 0.24, 0.16), 0.90)
    iron = make_mat("RustIron", (0.20, 0.17, 0.15), 0.56, 0.78)
    # 6.8m long x 4.0m wide tank bridge, ultra-low smooth drive-over deck (0.20m thick)
    for y in (-1.65, -0.55, 0.55, 1.65):
        add_box(f"Stringer_{y:.1f}", (0, y, 0.06), (6.8, 0.28, 0.12), wood_dk, bevel=0.02)
    # Planks across deck
    rng = random.Random(101)
    for i in range(22):
        px = -3.15 + i * 0.30
        c = wood_md if i % 3 != 0 else wood_dk
        add_box(f"Plank_{i}", (px, 0, 0.15 + rng.uniform(-0.006, 0.006)), (0.26, 3.85, 0.06), c, bevel=0.01)
    # Low tapered end approach ramps so tanks roll smoothly without catching
    add_box("Ramp_W", (-3.55, 0, 0.07), (0.72, 3.88, 0.08), wood_dk, rot=(0, -0.18, 0), bevel=0.01)
    add_box("Ramp_E", (3.55, 0, 0.07), (0.72, 3.88, 0.08), wood_dk, rot=(0, 0.18, 0), bevel=0.01)
    # Side guard timbers + bolted iron posts & low horizontal rail
    for sy in (-1.92, 1.92):
        add_box(f"Curb_{sy:.1f}", (0, sy, 0.28), (6.7, 0.22, 0.22), wood_dk, bevel=0.02)
        add_box(f"Rail_{sy:.1f}", (0, sy, 0.72), (6.5, 0.10, 0.10), wood_md, bevel=0.01)
        for px in (-3.0, -1.5, 0.0, 1.5, 3.0):
            add_box(f"Post_{sy:.1f}_{px:.1f}", (px, sy, 0.56), (0.15, 0.15, 0.72), wood_dk, bevel=0.015)
            add_box(f"Strap_{sy:.1f}_{px:.1f}", (px, sy, 0.28), (0.18, 0.25, 0.06), iron, bevel=0.005)
    return finish_export("wooden_bridge_span")


def build_lumber_stack():
    clear()
    bark = make_mat("LogBark", (0.24, 0.17, 0.11), 0.94)
    endwood = make_mat("LogEnd", (0.48, 0.37, 0.24), 0.88)
    plank = make_mat("SawnPlank", (0.44, 0.33, 0.20), 0.89)
    iron = make_mat("IronStrap", (0.16, 0.16, 0.17), 0.55, 0.82)
    # Bottom dunnage skids
    for sx in (-1.1, 0.0, 1.1):
        add_box(f"Skid_{sx:.1f}", (sx, 0.0, 0.07), (0.18, 1.48, 0.14), bark, bevel=0.02)
    # Pyramid of chunky rough-bark cut logs
    rows = [(0.26, [-0.54, -0.18, 0.18, 0.54]), (0.56, [-0.36, 0.0, 0.36]), (0.86, [-0.18, 0.18])]
    idx = 0
    for z, ys in rows:
        for y in ys:
            idx += 1
            lg = add_cyl(f"Log_{idx}", (0.0, y, z), 0.175, 3.25 + (idx % 3) * 0.12, bark, rot=(0, math.pi * 0.5, 0), segs=10)
            # Light end-grain cap discs
            for sx in (-1.64, 1.64):
                add_cyl(f"Cap_{idx}_{sx:.1f}", (sx, y, z), 0.15, 0.04, endwood, rot=(0, math.pi * 0.5, 0), segs=10)
    # Iron binding straps + small side stack of sawn planks
    for bx in (-0.95, 0.95):
        add_box(f"Strap_{bx:.1f}", (bx, 0.0, 0.52), (0.08, 1.54, 0.78), iron, bevel=0.01)
    for k in range(3):
        add_box(f"PlankTop_{k}", (0.0, 0.0, 1.07 + k * 0.065), (2.7, 0.55 - k * 0.05, 0.05), plank, rot=(0, 0, 0.04 * (k - 1)), bevel=0.01)
    return finish_export("lumber_stack_pile")


def build_outpost_central_bastion():
    clear()
    conc = make_mat("BastionConc", (0.44, 0.41, 0.36), 0.91)
    conc_dk = make_mat("BastionConcDk", (0.31, 0.29, 0.25), 0.93)
    steel = make_mat("TowerSteel", (0.28, 0.29, 0.30), 0.48, 0.80)
    dish_w = make_mat("DishWhite", (0.70, 0.69, 0.66), 0.62, 0.15)
    dark_slit = make_mat("SlitDark", (0.04, 0.04, 0.05), 0.95)
    red_em = make_mat("BeaconRed", (1.0, 0.14, 0.08), 0.3, 0.0, emission=(1.0, 0.16, 0.08), em_str=4.5)
    sand = make_mat("BastionSand", (0.52, 0.46, 0.35), 0.95)

    # Heavy octagonal concrete plinth base + angled bastion wings (10m footprint, camera-friendly height)
    add_cyl("OctBase", (0, 0, 0.65), 4.6, 1.3, conc_dk, segs=8, top_r=4.25)
    add_cyl("OctRoof", (0, 0, 1.38), 4.0, 0.28, conc, segs=8, top_r=3.8)
    for i in range(4):
        ang = i * math.pi * 0.5 + math.pi * 0.25
        wx = math.cos(ang) * 3.85
        wy = math.sin(ang) * 3.85
        add_box(f"Wing_{i}", (wx, wy, 0.72), (2.7, 2.2, 1.44), conc, rot=(0, 0, ang), bevel=0.06)
        add_box(f"Slit_{i}", (wx * 1.33, wy * 1.33, 0.92), (0.35, 1.55, 0.26), dark_slit, rot=(0, 0, ang), bevel=0.01)
        add_box(f"RoofTrim_{i}", (wx, wy, 1.50), (2.82, 2.32, 0.18), conc_dk, rot=(0, 0, ang), bevel=0.03)
    # Central armored radio room atop bunker
    add_box("RadioRoom", (0, 0, 2.25), (3.4, 3.4, 1.6), conc, bevel=0.06)
    add_box("RadioRoof", (0, 0, 3.12), (3.7, 3.7, 0.22), conc_dk, bevel=0.04)
    add_box("BlastDoor", (0, -1.72, 2.1), (1.05, 0.16, 1.25), steel, bevel=0.02)
    # Sandbag parapet edging along roof corners
    for i in range(8):
        ang = i * math.pi * 0.25
        sx = math.cos(ang) * 3.25
        sy = math.sin(ang) * 3.25
        add_box(f"Parapet_{i}", (sx, sy, 1.68), (1.15, 0.42, 0.36), sand, rot=(0, 0, ang + math.pi * 0.5), bevel=0.08)

    # Tall tapered 4-leg lattice steel radio mast (peaks around 9.2m)
    legs = [(-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)]
    top_legs = [(-0.24, -0.24), (0.24, -0.24), (0.24, 0.24), (-0.24, 0.24)]
    for li in range(4):
        p0 = Vector((legs[li][0], legs[li][1], 3.2))
        p1 = Vector((top_legs[li][0], top_legs[li][1], 8.9))
        mid = (p0 + p1) * 0.5
        d = p1 - p0
        rot_q = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_euler()
        add_cyl(f"MastLeg_{li}", mid, 0.08, d.length, steel, rot=rot_q, segs=6)
    # Horizontal cross rings
    for h_frac in (0.18, 0.40, 0.62, 0.84):
        hz = 3.2 + h_frac * 5.7
        hw = 0.75 * (1.0 - h_frac) + 0.24 * h_frac
        for s in range(4):
            a = (0, hw, hz) if s == 0 else (0, -hw, hz) if s == 1 else (hw, 0, hz) if s == 2 else (-hw, 0, hz)
            sz = (hw * 2.0, 0.07, 0.07) if s < 2 else (0.07, hw * 2.0, 0.07)
            add_box(f"Ring_{h_frac:.2f}_{s}", a, sz, steel, bevel=0.01)
    # Twin white radar dishes + aviation beacon tip
    add_cyl("Dish_A", (0.72, -0.15, 7.1), 0.78, 0.22, dish_w, rot=(0.2, 1.35, -0.2), segs=16, top_r=0.22)
    add_cyl("Dish_B", (-0.65, 0.35, 6.2), 0.62, 0.18, dish_w, rot=(-0.2, -1.25, 0.3), segs=16, top_r=0.18)
    add_cyl("AntennaTip", (0, 0, 9.65), 0.05, 1.5, steel, segs=6)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.14, location=(0, 0, 10.45))
    bc = bpy.context.active_object; bc.name = "AviationBeacon"; bc.data.materials.append(red_em)
    return finish_export("outpost_central_bastion")


def build_railyard_brick_shed():
    clear()
    brick = make_mat("ShedBrick", (0.43, 0.21, 0.15), 0.91)
    brick_dk = make_mat("ShedBrickDk", (0.28, 0.14, 0.10), 0.94)
    steel_rust = make_mat("TrussRust", (0.24, 0.15, 0.11), 0.54, 0.76)
    roof_tin = make_mat("RoofTin", (0.31, 0.30, 0.29), 0.64, 0.62)
    conc = make_mat("FloorConc", (0.38, 0.37, 0.34), 0.92)
    rubble = make_mat("BrickRubble", (0.39, 0.20, 0.14), 0.95)

    # 15.6m long (X) x 9.6m wide (Y) ruined red-brick train shed — OPEN drive-through ends!
    # Low weathered floor plinth rails slip cleanly through
    add_box("FloorSlab", (0, 0, 0.04), (15.6, 9.8, 0.08), conc, bevel=0.02)

    # Side walls with blown-out holes & arched window sills (continuous connected brick!)
    for sy_sign in (-1.0, 1.0):
        sy = sy_sign * 4.65
        # Continuous lower brick wall knee-height skirt (so corners never float with vertical slits)
        add_box(f"LowSkirtL_{sy_sign:.0f}", (-4.2, sy, 0.72), (7.2, 0.50, 1.44), brick, bevel=0.04)
        add_box(f"LowSkirtR_{sy_sign:.0f}", (4.4, sy, 0.72), (6.8, 0.50, 1.44), brick, bevel=0.04)
        # Upper piers framing open industrial arched windows
        for px, pw, ph in [(-6.3, 2.6, 4.2), (-2.6, 1.8, 4.0), (1.0, 2.0, 2.7 if sy_sign < 0 else 4.1), (4.6, 2.6, 4.2), (7.0, 1.6, 3.6)]:
            add_box(f"WallPier_{sy_sign:.0f}_{px:.1f}", (px, sy, ph * 0.5), (pw, 0.48, ph), brick, bevel=0.04)
        # Continuous top eave beam linking upper piers (broken on SW blown-out breach!)
        if sy_sign > 0:
            add_box("TopEave_N", (0.0, sy, 4.05), (15.6, 0.56, 0.48), brick_dk, bevel=0.03)
        else:
            add_box("TopEave_SW", (-4.8, sy, 4.05), (5.8, 0.56, 0.48), brick_dk, bevel=0.03)
            add_box("TopEave_SE", (5.2, sy, 4.05), (5.0, 0.56, 0.48), brick_dk, bevel=0.03)
        # Dark stone base plinth
        add_box(f"PlinthBase_{sy_sign:.0f}", (0.0, sy, 0.25), (15.8, 0.60, 0.50), brick_dk, bevel=0.03)
        # Brick pilasters
        for px in (-7.4, -3.9, 0.0, 3.9, 7.4):
            add_box(f"Pilaster_{sy_sign:.0f}_{px:.1f}", (px, sy, 2.25), (0.68, 0.76, 4.5), brick_dk, bevel=0.04)

    # End facade gables with 2 wide OPEN drive-through locomotive arches (X = ±7.55)
    for sx_sign in (-1.0, 1.0):
        sx = sx_sign * 7.55
        # Outer piers + center pier leaving two generous 3.4m-wide open bays!
        for py in (-4.4, 0.0, 4.4):
            add_box(f"EndPier_{sx_sign:.0f}_{py:.1f}", (sx, py, 2.45), (0.58, 1.05, 4.9), brick, bevel=0.04)
        # Upper lintel beam spanning bays (clearance = 3.55m — tanks fit easily!)
        add_box(f"Lintel_{sx_sign:.0f}", (sx, 0.0, 4.15), (0.56, 9.6, 1.15), brick, bevel=0.04)
        # Pitched brick gable peak
        add_box(f"GableMid_{sx_sign:.0f}", (sx, 0.0, 5.05), (0.54, 5.4, 0.95), brick_dk, bevel=0.04)
        add_box(f"GableTop_{sx_sign:.0f}", (sx, 0.0, 5.65), (0.52, 2.4, 0.65), brick, bevel=0.03)

    # Exposed rusted steel pitched roof trusses (iconic Image #3 silhouette!)
    for tx in (-5.6, -2.8, 0.0, 2.8, 5.6):
        add_box(f"TieBeam_{tx:.1f}", (tx, 0.0, 4.35), (0.20, 9.4, 0.22), steel_rust, bevel=0.02)
        add_box(f"RafL_{tx:.1f}", (tx, -2.38, 5.18), (0.22, 5.1, 0.20), steel_rust, rot=(0.34, 0, 0), bevel=0.02)
        add_box(f"RafR_{tx:.1f}", (tx, 2.38, 5.18), (0.22, 5.1, 0.20), steel_rust, rot=(-0.34, 0, 0), bevel=0.02)
        add_box(f"KingPost_{tx:.1f}", (tx, 0.0, 5.18), (0.16, 0.16, 1.65), steel_rust, bevel=0.01)

    # Partial torn corrugated iron roof sheets (leaving huge open blasted middle to see tanks inside!)
    for rx, ry, rw, rd, rr in [
        (4.6, -2.4, 4.8, 4.6, 0.34),
        (4.6, 2.4, 4.8, 4.6, -0.34),
        (-5.2, 2.4, 3.6, 4.5, -0.34),
        (0.8, 2.5, 2.6, 4.2, -0.34),
    ]:
        add_box(f"RoofSheet_{rx:.1f}_{ry:.1f}", (rx, ry, 5.34), (rw, rd, 0.10), roof_tin, rot=(rr, 0, 0), bevel=0.01)

    # Dramatic brick rubble mounds spilling out of the blasted South-West side wall!
    rng = random.Random(303)
    for i in range(28):
        rx = rng.uniform(-1.2, 2.8)
        ry = rng.uniform(-6.1, -3.9)
        rz = rng.uniform(0.10, 0.55)
        add_box(f"Rub_{i}", (rx, ry, rz), (rng.uniform(0.28, 0.85), rng.uniform(0.26, 0.72), rng.uniform(0.20, 0.45)),
                rubble if i % 2 == 0 else brick_dk,
                rot=(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 3.14)), bevel=0.02)
    return finish_export("railyard_brick_shed")


def render_sheet():
    clear()
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.30, 0.34, 0.38, 1.0)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 1.1
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -0.02))
    bpy.ops.object.light_add(type='SUN', location=(10, -14, 18))
    bpy.context.active_object.data.energy = 3.2
    bpy.context.active_object.rotation_euler = (math.radians(46), math.radians(10), math.radians(32))
    names = ["wooden_bridge_span", "lumber_stack_pile", "outpost_central_bastion", "railyard_brick_shed"]
    pos = [(-5.5, 4.5), (5.5, 4.5), (-5.5, -4.5), (5.5, -4.5)]
    for nm, (cx, cy) in zip(names, pos):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_DIR, nm + ".glb"))
        added = [o for o in bpy.data.objects if o not in before]
        meshes = [o for o in added if o.type == 'MESH']
        roots = [o for o in added if o.parent is None or o.parent not in added]
        bpy.context.view_layer.update()
        mn = Vector((1e9, 1e9, 1e9)); mx = Vector((-1e9, -1e9, -1e9))
        for m in meshes:
            for co in m.bound_box:
                wc = m.matrix_world @ Vector(co)
                mn.x = min(mn.x, wc.x); mn.y = min(mn.y, wc.y); mn.z = min(mn.z, wc.z)
                mx.x = max(mx.x, wc.x); mx.y = max(mx.y, wc.y); mx.z = max(mx.z, wc.z)
        fit = 6.5 / max(mx.x - mn.x, mx.y - mn.y, mx.z - mn.z, 0.01)
        mid = Vector(((mn.x + mx.x) * 0.5, (mn.y + mx.y) * 0.5, mn.z))
        for rt in roots:
            rt.scale = rt.scale * fit
            rt.location = (rt.location - mid) * fit + Vector((cx, cy, 0.0))
    bpy.ops.object.camera_add(location=(0, -24.5, 16.5))
    cam = bpy.context.active_object; cam.data.lens = 35; cam.rotation_euler = (math.radians(52), 0, 0)
    scene.camera = cam
    out_p = os.path.join(PREV_DIR, "xxxxl_landmarks_sheet.png")
    scene.render.filepath = out_p
    bpy.ops.render.render(write_still=True)
    clear()
    return out_p


def main():
    res = {
        "wooden_bridge_span": build_wooden_bridge(),
        "lumber_stack_pile": build_lumber_stack(),
        "outpost_central_bastion": build_outpost_central_bastion(),
        "railyard_brick_shed": build_railyard_brick_shed(),
    }
    res["preview"] = render_sheet()
    return res


if __name__ == "__main__":
    print(main())
