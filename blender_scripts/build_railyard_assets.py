"""
Builds 6 bespoke 85/15 realistic .glb assets for Map 3: RAIL YARD
Exported into godot_project/assets/props/railyard/, all grounded cleanly at Z = 0.0:
  1. rail_boxcar_wreck.glb    — rusted derelict corrugated boxcar w/ ajar sliding door, bogies, roof walk
  2. rail_gondola_open.glb    — open-top rusted steel cargo gondola w/ interior ribs, scrap pile & trucks
  3. rail_track_segment.glb   — low-profile 4m timber-tie steel rail track segment (drive-over)
  4. dragons_teeth_row.glb    — 4 weathered concrete pyramidal anti-tank dragon's teeth
  5. concrete_bridge_span.glb — wide ramped concrete trench overpass bridge w/ steel side curbs
  6. scrub_bush_cluster.glb   — dry olive/straw battlefield scrub tufts for outer rim
"""

import os
import math
import random
import bpy
import bmesh
from mathutils import Vector, Euler

try:
    import numpy as np
    HAS_NP = True
except Exception:
    HAS_NP = False

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'godot_project', 'assets', 'props', 'railyard')
PREV_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'previews')
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(PREV_DIR, exist_ok=True)


def clear_scene():
    for col in (bpy.data.objects, bpy.data.meshes, bpy.data.materials,
                bpy.data.images, bpy.data.lights, bpy.data.cameras):
        for item in list(col):
            col.remove(item, do_unlink=True)


def make_mat(name, color, metallic=0.08, roughness=0.78):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25 if metallic < 0.5 else 0.50
    return mat


def palette():
    return {
        "rust_body": make_mat("Mat_RY_RustBody", (0.28, 0.135, 0.085), 0.28, 0.80),
        "rust_dark": make_mat("Mat_RY_RustDark", (0.16, 0.082, 0.055), 0.36, 0.82),
        "iron": make_mat("Mat_RY_Iron", (0.09, 0.092, 0.098), 0.78, 0.46),
        "steel_rail": make_mat("Mat_RY_SteelRail", (0.34, 0.35, 0.36), 0.88, 0.32),
        "timber": make_mat("Mat_RY_Timber", (0.17, 0.125, 0.085), 0.0, 0.90),
        "gravel": make_mat("Mat_RY_Gravel", (0.24, 0.22, 0.19), 0.0, 0.94),
        "concrete": make_mat("Mat_RY_Concrete", (0.42, 0.41, 0.38), 0.0, 0.88),
        "concrete_dk": make_mat("Mat_RY_ConcreteDk", (0.26, 0.25, 0.23), 0.0, 0.90),
        "coal": make_mat("Mat_RY_Coal", (0.055, 0.052, 0.050), 0.08, 0.92),
        "ochre": make_mat("Mat_RY_Ochre", (0.50, 0.36, 0.10), 0.08, 0.70),
        "pit": make_mat("Mat_RY_Pit", (0.04, 0.036, 0.032), 0.0, 0.96),
        "scrub_olive": make_mat("Mat_RY_ScrubOlive", (0.24, 0.24, 0.13), 0.0, 0.88),
        "scrub_dry": make_mat("Mat_RY_ScrubDry", (0.36, 0.30, 0.17), 0.0, 0.90),
        "wood_bark": make_mat("Mat_RY_Bark", (0.18, 0.13, 0.09), 0.0, 0.92),
    }


class Builder:
    def __init__(self, name):
        self.name = name
        self._batches = {}

    def _bm(self, mat):
        if mat.name not in self._batches:
            self._batches[mat.name] = (bmesh.new(), mat)
        return self._batches[mat.name][0]

    def _merge(self, mat, tmp):
        dst = self._bm(mat)
        vmap = {v.index: dst.verts.new(v.co) for v in tmp.verts}
        for f in tmp.faces:
            try:
                dst.faces.new([vmap[v.index] for v in f.verts])
            except ValueError:
                pass

    def box(self, mat, loc, size, rot=(0, 0, 0), bevel=0.008):
        tmp = bmesh.new()
        bmesh.ops.create_cube(tmp, size=1.0)
        bmesh.ops.scale(tmp, vec=Vector(size), verts=tmp.verts)
        eff = min(bevel, min(size) * 0.20)
        if bevel > 0.0 and eff >= 0.002:
            bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=eff, segments=1,
                            affect='EDGES', clamp_overlap=True, profile=0.5)
        if rot[0] or rot[1] or rot[2]:
            bmesh.ops.transform(tmp, matrix=Euler(rot, 'XYZ').to_matrix().to_4x4(), verts=tmp.verts)
        bmesh.ops.translate(tmp, vec=Vector(loc), verts=tmp.verts)
        self._merge(mat, tmp)
        tmp.free()

    def cyl(self, mat, loc, r, depth, segs=12, rot=(0, 0, 0), r2=None):
        tmp = bmesh.new()
        rad2 = r if r2 is None else r2
        bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=segs,
                              radius1=r, radius2=rad2, depth=depth)
        if rot[0] or rot[1] or rot[2]:
            bmesh.ops.transform(tmp, matrix=Euler(rot, 'XYZ').to_matrix().to_4x4(), verts=tmp.verts)
        bmesh.ops.translate(tmp, vec=Vector(loc), verts=tmp.verts)
        self._merge(mat, tmp)
        tmp.free()

    def rod(self, mat, p1, p2, r, segs=8):
        v1, v2 = Vector(p1), Vector(p2)
        dv = v2 - v1
        if dv.length < 0.003:
            return
        q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
        tmp = bmesh.new()
        bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=segs,
                              radius1=r, radius2=r, depth=dv.length)
        bmesh.ops.transform(tmp, matrix=q.to_matrix().to_4x4(), verts=tmp.verts)
        bmesh.ops.translate(tmp, vec=(v1 + v2) * 0.5, verts=tmp.verts)
        self._merge(mat, tmp)
        tmp.free()

    def finalize_and_export(self, filename):
        objs = []
        for mname, (bm, mat) in self._batches.items():
            if len(bm.verts) == 0:
                bm.free()
                continue
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            me = bpy.data.meshes.new(f"{self.name}_{mname}")
            bm.to_mesh(me)
            bm.free()
            for p in me.polygons:
                p.use_smooth = True
            obj = bpy.data.objects.new(me.name, me)
            bpy.context.collection.objects.link(obj)
            obj.data.materials.append(mat)
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            es = obj.modifiers.new("_RYSplit", type='EDGE_SPLIT')
            es.use_edge_angle = True
            es.split_angle = math.radians(42.0)
            try:
                bpy.ops.object.modifier_apply(modifier=es.name)
            except Exception:
                pass
            objs.append(obj)
        self._batches.clear()

        # Ground exactly Z = 0
        bpy.context.view_layer.update()
        min_z = min((o.matrix_world @ Vector(c)).z for o in objs for c in o.bound_box)
        if abs(min_z) > 0.002:
            for o in objs:
                o.location.z -= min_z
            bpy.context.view_layer.update()

        bpy.ops.object.select_all(action='SELECT')
        out_p = os.path.join(OUT_DIR, filename)
        bpy.ops.export_scene.gltf(
            filepath=out_p, export_format='GLB', use_selection=True,
            export_yup=True, export_apply=False, export_texcoords=True,
            export_normals=True, export_materials='EXPORT', export_image_format='AUTO',
        )
        return out_p


def _add_bogie(b, p, x_ctr, gauge=1.18):
    # 4 flanged iron wheels + axles + side truck frames resting cleanly at Z=0
    wr = 0.23
    for ox in (-0.42, 0.42):
        b.cyl(p["iron"], (x_ctr + ox, 0.0, wr), 0.045, gauge + 0.16, segs=10, rot=(math.pi * 0.5, 0, 0))
        for sy in (-1, 1):
            b.cyl(p["steel_rail"], (x_ctr + ox, sy * gauge * 0.5, wr), wr, 0.085, segs=16, rot=(math.pi * 0.5, 0, 0))
            b.cyl(p["iron"], (x_ctr + ox, sy * (gauge * 0.5 - 0.045), wr), wr * 1.12, 0.025, segs=16, rot=(math.pi * 0.5, 0, 0))
    for sy in (-1, 1):
        b.box(p["iron"], (x_ctr, sy * (gauge * 0.5 + 0.08), wr + 0.02), (1.16, 0.09, 0.18), bevel=0.008)
        b.box(p["rust_dark"], (x_ctr, sy * (gauge * 0.5 + 0.08), wr + 0.14), (0.34, 0.11, 0.10), bevel=0.006)


def _add_couplers(b, p, half_l, z=0.52):
    for sx in (-1, 1):
        b.box(p["iron"], (sx * (half_l + 0.08), 0.0, z), (0.18, 0.90, 0.14), bevel=0.008)
        for sy in (-0.34, 0.34):
            b.cyl(p["iron"], (sx * (half_l + 0.24), sy, z), 0.055, 0.20, segs=10, rot=(0, math.pi * 0.5, 0))
            b.cyl(p["steel_rail"], (sx * (half_l + 0.34), sy, z), 0.088, 0.036, segs=12, rot=(0, math.pi * 0.5, 0))


def build_boxcar():
    clear_scene()
    p = palette()
    b = Builder("RailBoxcar")
    L, W, floor_z, body_h = 5.0, 1.92, 0.56, 1.56
    # Bogies & heavy underframe
    _add_bogie(b, p, -1.55)
    _add_bogie(b, p, 1.55)
    b.box(p["iron"], (0.0, 0.0, floor_z - 0.07), (L + 0.16, W * 0.94, 0.16), bevel=0.010)
    _add_couplers(b, p, L * 0.5, z=floor_z - 0.04)

    # Boxcar main hull + corrugated side vertical stiffening ribs
    b.box(p["rust_body"], (0.0, 0.0, floor_z + body_h * 0.5), (L, W, body_h), bevel=0.014)
    for k in range(11):
        xx = -L * 0.45 + k * (L * 0.90 / 10.0)
        if abs(xx) < 0.62:
            continue
        for sy in (-1, 1):
            b.box(p["rust_dark"], (xx, sy * (W * 0.5 + 0.025), floor_z + body_h * 0.5),
                  (0.065, 0.055, body_h * 0.94), bevel=0.005)
    # Recessed dark interior doorway opening + ajar sliding door!
    for sy in (-1, 1):
        b.box(p["pit"], (0.0, sy * (W * 0.5 + 0.006), floor_z + body_h * 0.48), (1.06, 0.03, body_h * 0.88), bevel=0.004)
        # Upper/lower door guide rails
        b.box(p["iron"], (0.35, sy * (W * 0.5 + 0.048), floor_z + body_h - 0.04), (2.25, 0.06, 0.06), bevel=0.004)
        b.box(p["iron"], (0.35, sy * (W * 0.5 + 0.048), floor_z + 0.04), (2.25, 0.06, 0.06), bevel=0.004)
        # Sliding door slightly ajar (+0.52m offset on front side)
        dx = 0.52 if sy == -1 else 0.18
        b.box(p["rust_dark"], (dx, sy * (W * 0.5 + 0.062), floor_z + body_h * 0.48), (1.08, 0.055, body_h * 0.86), bevel=0.008)
        b.box(p["iron"], (dx - 0.44, sy * (W * 0.5 + 0.095), floor_z + body_h * 0.44), (0.045, 0.035, 0.28), bevel=0.003)

    # Arched sheet-metal roof + riveted seam ribs + timber roof catwalk
    b.box(p["rust_dark"], (0.0, 0.0, floor_z + body_h + 0.06), (L + 0.14, W + 0.12, 0.12), bevel=0.025)
    b.box(p["rust_body"], (0.0, 0.0, floor_z + body_h + 0.14), (L + 0.10, W * 0.72, 0.08), bevel=0.022)
    for k in range(9):
        xx = -L * 0.42 + k * (L * 0.84 / 8.0)
        b.box(p["iron"], (xx, 0.0, floor_z + body_h + 0.125), (0.05, W + 0.14, 0.04), bevel=0.004)
    for sy in (-0.18, 0.0, 0.18):
        b.box(p["timber"], (0.0, sy, floor_z + body_h + 0.20), (L + 0.18, 0.14, 0.035), bevel=0.003)

    # End ladders & grab irons
    for sx in (-1, 1):
        ex = sx * (L * 0.5 + 0.05)
        for ry in (-0.68, -0.34):
            b.rod(p["iron"], (ex, ry, floor_z), (ex, ry, floor_z + body_h + 0.05), 0.014, segs=6)
        for i in range(6):
            zz = floor_z + 0.16 + i * 0.25
            b.rod(p["iron"], (ex, -0.68, zz), (ex, -0.34, zz), 0.011, segs=6)
        # Handbrake wheel on +X end
        if sx == 1:
            b.cyl(p["iron"], (ex + 0.05, 0.45, floor_z + 0.85), 0.18, 0.028, segs=12, rot=(0, math.pi * 0.5, 0))
    return b.finalize_and_export("rail_boxcar_wreck.glb")


def build_gondola():
    clear_scene()
    p = palette()
    b = Builder("RailGondola")
    L, W, floor_z, wall_h, wt = 4.6, 1.88, 0.56, 0.94, 0.11
    _add_bogie(b, p, -1.42)
    _add_bogie(b, p, 1.42)
    b.box(p["iron"], (0.0, 0.0, floor_z - 0.07), (L + 0.12, W * 0.94, 0.16), bevel=0.010)
    _add_couplers(b, p, L * 0.5, z=floor_z - 0.04)

    # Hollow floor + 4 thick rusted steel walls + flared rim lip
    b.box(p["timber"], (0.0, 0.0, floor_z + 0.06), (L - wt, W - wt, 0.12), bevel=0.008)
    for sy in (-1, 1):
        b.box(p["rust_body"], (0.0, sy * (W * 0.5 - wt * 0.5), floor_z + wall_h * 0.5), (L, wt, wall_h), bevel=0.008)
        b.box(p["rust_dark"], (0.0, sy * (W * 0.5), floor_z + wall_h + 0.02), (L + 0.08, 0.18, 0.065), bevel=0.006)
        for k in range(8):
            xx = -L * 0.44 + k * (L * 0.88 / 7.0)
            b.box(p["rust_dark"], (xx, sy * (W * 0.5 + 0.03), floor_z + wall_h * 0.5),
                  (0.07, 0.06, wall_h * 0.96), bevel=0.005)
    for sx in (-1, 1):
        b.box(p["rust_body"], (sx * (L * 0.5 - wt * 0.5), 0.0, floor_z + wall_h * 0.5), (wt, W, wall_h), bevel=0.008)
        b.box(p["rust_dark"], (sx * (L * 0.5), 0.0, floor_z + wall_h + 0.02), (0.18, W + 0.08, 0.065), bevel=0.006)

    # Scattered coal/debris heap inside one end for realism
    rng = random.Random(42)
    for i in range(9):
        cx = rng.uniform(-1.7, 0.4)
        cy = rng.uniform(-0.52, 0.52)
        sr = rng.uniform(0.28, 0.52)
        b.cyl(p["coal"], (cx, cy, floor_z + 0.22 + rng.uniform(0.0, 0.18)), sr, rng.uniform(0.26, 0.42), segs=7, r2=sr * 0.45)
    # Rusted steel I-beam scrap lying diagonally inside
    b.box(p["iron"], (0.95, 0.12, floor_z + 0.28), (1.7, 0.18, 0.14), rot=(0.06, -0.14, 0.28), bevel=0.006)
    return b.finalize_and_export("rail_gondola_open.glb")


def build_track_segment():
    clear_scene()
    p = palette()
    b = Builder("RailTrack")
    L = 4.0
    gauge = 1.18
    # Low ballast bed
    b.box(p["gravel"], (0.0, 0.0, 0.020), (L, 1.88, 0.040), bevel=0.014)
    # 8 weathered timber sleepers
    for i in range(8):
        xx = -L * 0.5 + 0.25 + i * (L / 8.0)
        b.box(p["timber"], (xx, 0.0, 0.052), (0.19, 1.62, 0.055), bevel=0.005)
        for sy in (-1, 1):
            b.box(p["iron"], (xx, sy * gauge * 0.5, 0.082), (0.20, 0.14, 0.016), bevel=0.002)
    # Twin brushed steel rails
    for sy in (-1, 1):
        b.box(p["rust_dark"], (0.0, sy * gauge * 0.5, 0.105), (L + 0.02, 0.082, 0.044), bevel=0.004)
        b.box(p["steel_rail"], (0.0, sy * gauge * 0.5, 0.132), (L + 0.02, 0.062, 0.024), bevel=0.004)
    return b.finalize_and_export("rail_track_segment.glb")


def build_dragons_teeth():
    clear_scene()
    p = palette()
    b = Builder("DragonsTeeth")
    # Continuous rough concrete footing strip + 4 slightly varied pyramidal anti-tank teeth
    b.box(p["concrete_dk"], (0.0, 0.0, 0.055), (4.2, 0.92, 0.11), bevel=0.016)
    rng = random.Random(7)
    for i, xx in enumerate((-1.56, -0.52, 0.52, 1.56)):
        h = 0.78 + rng.uniform(-0.06, 0.08)
        rz = rng.uniform(-0.08, 0.08)
        tmp = bmesh.new()
        bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=4,
                              radius1=0.46, radius2=0.14, depth=h)
        bmesh.ops.transform(tmp, matrix=Euler((0, 0, math.pi * 0.25 + rz), 'XYZ').to_matrix().to_4x4(), verts=tmp.verts)
        bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=0.022, segments=1,
                        affect='EDGES', clamp_overlap=True, profile=0.5)
        bmesh.ops.translate(tmp, vec=Vector((xx, rng.uniform(-0.03, 0.03), 0.10 + h * 0.5)), verts=tmp.verts)
        b._merge(p["concrete"], tmp)
        tmp.free()
        # Subtle rebar tie stub peeking from base
        b.rod(p["rust_dark"], (xx - 0.30, -0.32, 0.09), (xx - 0.34, -0.44, 0.12), 0.013, segs=6)
    return b.finalize_and_export("dragons_teeth_row.glb")


def build_concrete_bridge():
    clear_scene()
    p = palette()
    b = Builder("ConcreteBridge")
    # Dark shallow recessed ditch pit underneath + wide flat deck + sloped approach ramps so tanks glide across!
    L_deck, W, H = 3.2, 3.0, 0.28
    b.box(p["pit"], (0.0, 0.0, 0.015), (L_deck * 0.90, W + 1.4, 0.03), bevel=0.002)
    # Concrete abutment walls flanking the ditch
    for sx in (-1, 1):
        b.box(p["concrete_dk"], (sx * (L_deck * 0.46), 0.0, H * 0.5), (0.36, W + 0.32, H), bevel=0.012)
        # Sloped approach ramp wedge so tanks roll right over!
        tmp = bmesh.new()
        v = [
            tmp.verts.new((0.0, -W * 0.5, 0.0)),
            tmp.verts.new((0.0, W * 0.5, 0.0)),
            tmp.verts.new((0.0, W * 0.5, H)),
            tmp.verts.new((0.0, -W * 0.5, H)),
            tmp.verts.new((sx * 1.15, -W * 0.5, 0.0)),
            tmp.verts.new((sx * 1.15, W * 0.5, 0.0)),
            tmp.verts.new((sx * 1.15, W * 0.5, 0.035)),
            tmp.verts.new((sx * 1.15, -W * 0.5, 0.035)),
        ]
        for face in [(0,1,2,3),(4,7,6,5),(0,4,5,1),(3,2,6,7),(0,3,7,4),(1,5,6,2)]:
            tmp.faces.new([v[i] for i in face])
        bmesh.ops.translate(tmp, vec=Vector((sx * (L_deck * 0.5), 0.0, 0.0)), verts=tmp.verts)
        b._merge(p["concrete"], tmp)
        tmp.free()

    # Main bridge deck slab + weathered steel expansion strips
    b.box(p["concrete"], (0.0, 0.0, H - 0.06), (L_deck, W, 0.12), bevel=0.012)
    for sx in (-1.35, 1.35):
        b.box(p["iron"], (sx, 0.0, H + 0.006), (0.09, W * 0.96, 0.018), bevel=0.002)

    # Low concrete & steel side curbs + short hazard bollards (keeps driving lane wide & open!)
    for sy in (-1, 1):
        b.box(p["concrete_dk"], (0.0, sy * (W * 0.5 - 0.14), H + 0.09), (L_deck + 0.16, 0.24, 0.18), bevel=0.010)
        for sx in (-1.3, -0.45, 0.45, 1.3):
            b.box(p["iron"], (sx, sy * (W * 0.5 - 0.14), H + 0.29), (0.06, 0.06, 0.24), bevel=0.005)
        b.rod(p["iron"], (-1.35, sy * (W * 0.5 - 0.14), H + 0.36), (1.35, sy * (W * 0.5 - 0.14), H + 0.36), 0.022, segs=8)
        for sx in (-1.45, 1.45):
            b.box(p["ochre"], (sx, sy * (W * 0.5 - 0.14), H + 0.10), (0.14, 0.26, 0.08), bevel=0.004)
    return b.finalize_and_export("concrete_bridge_span.glb")


def build_scrub_bush():
    clear_scene()
    p = palette()
    b = Builder("ScrubBush")
    rng = random.Random(19)
    # Dense organic tuft of narrow curved dry olive & straw grass blades + low woody stems
    for i in range(44):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        dist = rng.uniform(0.0, 0.56)
        h = rng.uniform(0.22, 0.62)
        droop = rng.uniform(0.18, 0.42)
        bx, by = math.cos(ang) * dist, math.sin(ang) * dist
        mat = p["scrub_olive"] if i % 3 != 0 else p["scrub_dry"]
        tmp = bmesh.new()
        w0 = rng.uniform(0.030, 0.052)
        # 3-segment curved blade that arcs outward gracefully
        r0l = tmp.verts.new((-w0, 0.0, 0.0))
        r0r = tmp.verts.new((w0, 0.0, 0.0))
        r1l = tmp.verts.new((-w0 * 0.80, droop * 0.25, h * 0.36))
        r1r = tmp.verts.new((w0 * 0.80, droop * 0.25, h * 0.36))
        r2l = tmp.verts.new((-w0 * 0.45, droop * 0.68, h * 0.72))
        r2r = tmp.verts.new((w0 * 0.45, droop * 0.68, h * 0.72))
        tip = tmp.verts.new((0.0, droop * 1.15, h * 0.94))
        tmp.faces.new([r0l, r0r, r1r, r1l])
        tmp.faces.new([r1l, r1r, r2r, r2l])
        tmp.faces.new([r2l, r2r, tip])
        rm = Euler((rng.uniform(0.08, 0.30), rng.uniform(-0.15, 0.15), ang), 'XYZ').to_matrix().to_4x4()
        bmesh.ops.transform(tmp, matrix=rm, verts=tmp.verts)
        bmesh.ops.translate(tmp, vec=Vector((bx, by, 0.0)), verts=tmp.verts)
        b._merge(mat, tmp)
        tmp.free()
    # Low branching woody twigs inside clump base
    for i in range(7):
        a = i * (2.0 * math.pi / 7.0) + 0.15
        b.rod(p["wood_bark"], (0.0, 0.0, 0.02), (math.cos(a) * 0.28, math.sin(a) * 0.28, 0.22), 0.016, segs=6)
    return b.finalize_and_export("scrub_bush_cluster.glb")


def render_preview():
    files = [
        "rail_boxcar_wreck.glb",
        "rail_gondola_open.glb",
        "rail_track_segment.glb",
        "dragons_teeth_row.glb",
        "concrete_bridge_span.glb",
        "scrub_bush_cluster.glb",
    ]
    cw, ch, cols, rows = 460, 360, 3, 2
    canvas = np.full((rows * ch, cols * cw, 4), 0.72, dtype=np.float32)
    canvas[:, :, 3] = 1.0
    for idx, fn in enumerate(files):
        clear_scene()
        bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_DIR, fn))
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(c) for o in bpy.data.objects if o.type == 'MESH' for c in o.bound_box]
        mn = Vector((min(q.x for q in pts), min(q.y for q in pts), min(q.z for q in pts)))
        mx = Vector((max(q.x for q in pts), max(q.y for q in pts), max(q.z for q in pts)))
        ctr = (mn + mx) * 0.5
        span = max(mx.x - mn.x, mx.y - mn.y, mx.z - mn.z, 1.0)

        bpy.ops.mesh.primitive_plane_add(size=span * 6.0, location=(ctr.x, ctr.y, 0.0))
        gp = bpy.context.active_object
        gp.data.materials.append(make_mat("_Floor", (0.74, 0.76, 0.78), 0.0, 0.92))

        world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
        bpy.context.scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.68, 0.71, 0.75, 1.0)
            bg.inputs[1].default_value = 0.85

        sun_d = bpy.data.lights.new("Sun", 'SUN')
        sun_d.energy = 3.2
        sun_o = bpy.data.objects.new("Sun", sun_d)
        sun_o.rotation_euler = (math.radians(48), math.radians(12), math.radians(32))
        bpy.context.collection.objects.link(sun_o)

        fill_d = bpy.data.lights.new("Fill", 'AREA')
        fill_d.energy = 90.0 * max(1.0, span * 0.4)
        fill_d.size = span * 2.5
        fill_o = bpy.data.objects.new("Fill", fill_d)
        fill_o.location = ctr + Vector((-span * 1.3, -span * 1.2, span * 1.4))
        fill_o.rotation_euler = (ctr - fill_o.location).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(fill_o)

        cd = bpy.data.cameras.new("Cam")
        cd.lens = 42.0
        co = bpy.data.objects.new("Cam", cd)
        dist = span * 1.65
        co.location = ctr + Vector((dist * 0.78, -dist * 0.86, dist * 0.56))
        co.rotation_euler = (ctr - co.location).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(co)
        bpy.context.scene.camera = co

        sc = bpy.context.scene
        sc.render.engine = 'BLENDER_EEVEE'
        sc.render.resolution_x = cw
        sc.render.resolution_y = ch
        sc.view_settings.view_transform = 'AgX'
        sc.view_settings.look = 'AgX - Medium High Contrast'
        sc.render.image_settings.file_format = 'PNG'
        tmp = os.path.join(PREV_DIR, f"_ry_tmp_{idx}.png")
        sc.render.filepath = tmp
        bpy.ops.render.render(write_still=True)

        img = bpy.data.images.load(tmp)
        px = np.empty(cw * ch * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        tile = px.reshape((ch, cw, 4))
        bpy.data.images.remove(img)
        try:
            os.remove(tmp)
        except Exception:
            pass

        r_idx = rows - 1 - (idx // cols)
        c_idx = idx % cols
        canvas[r_idx * ch:(r_idx + 1) * ch, c_idx * cw:(c_idx + 1) * cw, :] = tile

    out_p = os.path.join(PREV_DIR, "railyard_assets_sheet.png")
    out_img = bpy.data.images.new("_ry_sheet", width=cols * cw, height=rows * ch, alpha=True)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_p
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    return out_p


def run_all():
    built = [
        build_boxcar(),
        build_gondola(),
        build_track_segment(),
        build_dragons_teeth(),
        build_concrete_bridge(),
        build_scrub_bush(),
    ]
    sheet = render_preview()
    return {"built": built, "preview": sheet}
