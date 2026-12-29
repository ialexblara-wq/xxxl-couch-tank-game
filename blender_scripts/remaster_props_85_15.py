"""
Individual 85/15 Realism Remaster Pass for ALL 69 Arena Prop Families (123 .glb files).
  1. Fixes floating expansion props by grounding every prop exactly to Z = 0.0 (preserving -colonly).
  2. Desaturates & grounds all painted/plastic prop materials to 85/15 matte PBR realism
     (matching the tank detail pass; leaves emissives, decals, glass, and bare metal crisp).
  3. Adds bespoke, prop-specific 3D architectural/industrial/military hardware sub-assemblies
     snapped accurately to each prop's exact measured post-grounding bounding box.
  4. Renders crisp contact sheets covering ALL 69 remastered intact props for visual QA.

Always reads from clean pre-remaster backup so re-runs are 100% idempotent.
"""

import tempfile
import os
import math
import bpy
import bmesh
from mathutils import Vector, Euler

try:
    import numpy as np
    HAS_NP = True
except Exception:
    HAS_NP = False

SRC_PRE_DIR = os.path.join(tempfile.gettempdir(), 'scratch', 'props_pre_remaster')
DST_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'godot_project', 'assets', 'props')
PREV_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'previews')
os.makedirs(PREV_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Scene, Grounding & Material Tuning
# ---------------------------------------------------------------------------

def clear_scene():
    for col in (bpy.data.objects, bpy.data.meshes, bpy.data.materials,
                bpy.data.images, bpy.data.lights, bpy.data.cameras):
        for item in list(col):
            col.remove(item, do_unlink=True)


def _desat_rgb(rgb, sat_mult, val_mult):
    r, g, b = rgb[0], rgb[1], rgb[2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return (
        max(0.0, min(1.0, (lum + (r - lum) * sat_mult) * val_mult)),
        max(0.0, min(1.0, (lum + (g - lum) * sat_mult) * val_mult)),
        max(0.0, min(1.0, (lum + (b - lum) * sat_mult) * val_mult)),
    )


def _desat_image(img, sat_mult, val_mult):
    if img is None or img.size[0] == 0 or img.size[1] == 0:
        return
    n = img.size[0] * img.size[1] * 4
    if HAS_NP:
        arr = np.empty(n, dtype=np.float32)
        img.pixels.foreach_get(arr)
        rgba = arr.reshape((-1, 4))
        rgb = rgba[:, :3]
        lum = (0.2126 * rgb[:, 0] + 0.7152 * rgb[:, 1] + 0.0722 * rgb[:, 2])[:, None]
        rgba[:, :3] = np.clip((lum + (rgb - lum) * sat_mult) * val_mult, 0.0, 1.0)
        img.pixels.foreach_set(rgba.ravel())
    else:
        px = list(img.pixels)
        for i in range(0, len(px), 4):
            r, g, b = _desat_rgb((px[i], px[i+1], px[i+2]), sat_mult, val_mult)
            px[i], px[i+1], px[i+2] = r, g, b
        img.pixels.foreach_set(px)
    img.update()
    try:
        img.pack()
    except Exception:
        pass


def tune_prop_materials():
    """Grounds all painted/plastic surfaces to 85/15 matte weathered military realism."""
    seen_imgs = set()
    for mat in bpy.data.materials:
        ml = mat.name.lower()
        if any(k in ml for k in ("emiss", "glow", "lamp", "light", "led", "molten", "slag",
                                 "lava", "acid", "sludge", "toxic_glow", "beacon", "glass",
                                 "sign_face", "decal", "fence_mesh", "screen")):
            continue
        if not mat.use_nodes or not mat.node_tree:
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf is None:
            continue
        # Check if emissive strength already makes this a glowing part
        if "Emission Strength" in bsdf.inputs and bsdf.inputs["Emission Strength"].default_value > 0.4:
            continue

        met = bsdf.inputs["Metallic"].default_value if "Metallic" in bsdf.inputs else 0.0
        # Subtle realism desaturation: calm toy-bright yellow/red/blue/green paint while keeping identity
        sat_m = 0.72 if met < 0.45 else 0.86
        val_m = 0.82 if met < 0.45 else 0.88
        bc_inp = bsdf.inputs.get("Base Color")
        if bc_inp is not None:
            if bc_inp.is_linked:
                src = bc_inp.links[0].from_node
                if src.type == 'TEX_IMAGE' and src.image is not None and src.image.name not in seen_imgs:
                    seen_imgs.add(src.image.name)
                    _desat_image(src.image, sat_m, val_m)
            else:
                v = bc_inp.default_value
                nr, ng, nb = _desat_rgb((v[0], v[1], v[2]), sat_m, val_m)
                bc_inp.default_value = (nr, ng, nb, v[3])

        r_inp = bsdf.inputs.get("Roughness")
        if r_inp is not None and not r_inp.is_linked:
            if met < 0.45:
                r_inp.default_value = max(r_inp.default_value, 0.70)
            else:
                r_inp.default_value = max(0.30, min(r_inp.default_value, 0.52))
        sp_inp = bsdf.inputs.get("Specular IOR Level")
        if sp_inp is not None and met < 0.45:
            sp_inp.default_value = min(sp_inp.default_value, 0.24)


def make_mat(name, color, metallic=0.1, roughness=0.72):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.26 if metallic < 0.5 else 0.48
    return mat


def make_palette():
    return {
        "gunmetal": make_mat("Mat_PR_Gunmetal", (0.12, 0.125, 0.135), 0.78, 0.42),
        "darksteel": make_mat("Mat_PR_DarkSteel", (0.068, 0.072, 0.078), 0.72, 0.48),
        "steel": make_mat("Mat_PR_Steel", (0.29, 0.30, 0.31), 0.85, 0.34),
        "chrome": make_mat("Mat_PR_Chrome", (0.56, 0.58, 0.60), 0.96, 0.20),
        "rust": make_mat("Mat_PR_Rust", (0.25, 0.125, 0.075), 0.32, 0.78),
        "brass": make_mat("Mat_PR_Brass", (0.50, 0.38, 0.16), 0.86, 0.36),
        "copper": make_mat("Mat_PR_Copper", (0.40, 0.22, 0.12), 0.80, 0.40),
        "concrete_dk": make_mat("Mat_PR_ConcreteDk", (0.25, 0.25, 0.24), 0.0, 0.88),
        "wood_dk": make_mat("Mat_PR_WoodDk", (0.22, 0.15, 0.095), 0.0, 0.84),
        "rubber": make_mat("Mat_PR_Rubber", (0.048, 0.048, 0.052), 0.0, 0.90),
        "olive": make_mat("Mat_PR_Olive", (0.19, 0.21, 0.14), 0.08, 0.74),
        "ochre": make_mat("Mat_PR_Ochre", (0.52, 0.38, 0.10), 0.10, 0.68),
        "recess": make_mat("Mat_PR_Recess", (0.025, 0.026, 0.030), 0.15, 0.88),
        "dial": make_mat("Mat_PR_GaugeDial", (0.72, 0.70, 0.62), 0.0, 0.48),
        "red_cap": make_mat("Mat_PR_RedCap", (0.42, 0.09, 0.07), 0.08, 0.58),
    }


def ground_scene_to_z0():
    """Shifts all top-level objects down/up by -min_z of visible meshes (fixes floating expansion props!)."""
    bpy.context.view_layer.update()
    pts_z = []
    for o in bpy.data.objects:
        if o.type == 'MESH' and not o.name.lower().endswith("-colonly"):
            pts_z.extend([(o.matrix_world @ Vector(c)).z for c in o.bound_box])
    if not pts_z:
        return 0.0
    min_z = min(pts_z)
    if abs(min_z) > 0.008:
        dz = -min_z
        for o in bpy.data.objects:
            if o.parent is None:
                o.location.z += dz
        bpy.context.view_layer.update()
        return dz
    return 0.0


def get_bounds():
    bpy.context.view_layer.update()
    pts = []
    for o in bpy.data.objects:
        if o.type == 'MESH' and not o.name.lower().endswith("-colonly"):
            pts.extend([o.matrix_world @ Vector(c) for c in o.bound_box])
    if not pts:
        return Vector((0, 0, 0)), Vector((0, 0, 0)), Vector((1, 1, 1))
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx, mx - mn


# ---------------------------------------------------------------------------
# Batched Prop Detail Geometry Builder
# ---------------------------------------------------------------------------

class PropDetailer:
    def __init__(self, prop_key, pal):
        self.prop_key = prop_key
        self.pal = pal
        self._batches = {}

    def _bm(self, mat):
        if mat.name not in self._batches:
            self._batches[mat.name] = (bmesh.new(), mat)
        return self._batches[mat.name][0]

    def _merge(self, mat, src):
        dst = self._bm(mat)
        vmap = {v.index: dst.verts.new(v.co) for v in src.verts}
        for f in src.faces:
            try:
                dst.faces.new([vmap[v.index] for v in f.verts])
            except ValueError:
                pass

    def box(self, mat, loc, size, rot=(0, 0, 0), bevel=0.006):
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

    def cyl(self, mat, loc, r, depth, segs=12, rot=(0, 0, 0)):
        tmp = bmesh.new()
        bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=segs,
                              radius1=r, radius2=r, depth=depth)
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
        mid = (v1 + v2) * 0.5
        q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
        tmp = bmesh.new()
        bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=segs,
                              radius1=r, radius2=r, depth=dv.length)
        bmesh.ops.transform(tmp, matrix=q.to_matrix().to_4x4(), verts=tmp.verts)
        bmesh.ops.translate(tmp, vec=mid, verts=tmp.verts)
        self._merge(mat, tmp)
        tmp.free()

    def tube(self, mat, pts, r, segs=7):
        for i in range(len(pts) - 1):
            self.rod(mat, pts[i], pts[i+1], r, segs=segs)

    def bolts_line(self, mat, p1, p2, count, sz=0.028):
        v1, v2 = Vector(p1), Vector(p2)
        for i in range(count):
            t = 0.5 if count == 1 else i / (count - 1)
            self.box(mat, v1.lerp(v2, t), (sz, sz, sz), bevel=0.002)

    def finalize(self):
        added = 0
        for mname, (bm, mat) in self._batches.items():
            if len(bm.verts) == 0:
                bm.free()
                continue
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            me = bpy.data.meshes.new(f"PR_{self.prop_key}_{mname}")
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
            es = obj.modifiers.new("_PRSplit", type='EDGE_SPLIT')
            es.use_edge_angle = True
            es.split_angle = math.radians(42.0)
            try:
                bpy.ops.object.modifier_apply(modifier=es.name)
            except Exception:
                pass
            added += 1
        self._batches.clear()
        return added


# ---------------------------------------------------------------------------
# Reusable Architectural / Industrial Sub-Assemblies
# ---------------------------------------------------------------------------

def add_base_anchors(d, mn, mx, inset=0.06, pad_h=0.045, pad_w=0.14):
    """4 heavy bolted steel baseplate anchor brackets seated flush at Z=0."""
    m, b = d.pal["darksteel"], d.pal["steel"]
    for sx in (mn.x + inset, mx.x - inset):
        for sy in (mn.y + inset, mx.y - inset):
            d.box(m, (sx, sy, pad_h * 0.5), (pad_w, pad_w, pad_h), bevel=0.004)
            d.cyl(b, (sx, sy, pad_h + 0.012), 0.020, 0.024, segs=6)


def add_lifting_lugs(d, xs, y, z, r=0.045):
    """Cast steel crane lifting eyes mounted on top edge of heavy concrete/steel props."""
    for x in xs:
        d.cyl(d.pal["gunmetal"], (x, y, z + r * 0.65), r, 0.028, segs=10, rot=(0, math.pi * 0.5, 0))
        d.box(d.pal["darksteel"], (x, y, z + 0.008), (r * 1.4, r * 2.1, 0.024), bevel=0.003)


def add_corner_angles(d, mn, mx, z0, z1, thick=0.032, arm=0.11, mat=None):
    """Reinforced steel corner angle protectors running vertically."""
    m = mat if mat is not None else d.pal["gunmetal"]
    h = z1 - z0
    zc = (z0 + z1) * 0.5
    for sx, ox in ((mn.x, 1), (mx.x, -1)):
        for sy, oy in ((mn.y, 1), (mx.y, -1)):
            d.box(m, (sx + ox * arm * 0.4, sy + oy * 0.004, zc), (arm, thick, h), bevel=0.004)
            d.box(m, (sx + ox * 0.004, sy + oy * arm * 0.4, zc), (thick, arm, h), bevel=0.004)


def add_caged_ladder(d, x, y, z0, z1, width=0.34, out_dir=-1, with_cage=True):
    """Industrial steel service ladder with rungs and optional safety cage."""
    m = d.pal["gunmetal"]
    hw = width * 0.5
    # Rails
    for sx in (-hw, hw):
        d.rod(m, (x + sx, y, z0), (x + sx, y, z1), 0.014, segs=6)
    # Rungs
    steps = max(4, int((z1 - z0) / 0.28))
    for i in range(steps):
        zz = z0 + 0.22 + (z1 - z0 - 0.34) * (i / max(1, steps - 1))
        d.rod(d.pal["steel"], (x - hw, y, zz), (x + hw, y, zz), 0.011, segs=6)
    if with_cage and (z1 - z0) > 1.4:
        cr = 0.24
        for zz in (z0 + 1.0, (z0 + z1) * 0.55, z1 - 0.12):
            pts = []
            for k in range(7):
                a = math.pi * (k / 6.0)
                pts.append((x + math.cos(a) * cr, y + out_dir * (0.06 + math.sin(a) * cr), zz))
            d.tube(d.pal["darksteel"], pts, 0.011, segs=6)
        for sx in (-cr, 0.0, cr):
            yy = y + out_dir * (0.06 + (cr if sx == 0.0 else 0.0))
            d.rod(d.pal["darksteel"], (x + sx, yy, z0 + 1.0), (x + sx, yy, z1 - 0.12), 0.010, segs=6)


def add_roof_hvac(d, x, y, z, w=0.58, depth=0.46, h=0.26):
    """Armored industrial rooftop HVAC unit with fan shroud & conduit."""
    d.box(d.pal["gunmetal"], (x, y, z + h * 0.5), (w, depth, h), bevel=0.010)
    d.cyl(d.pal["darksteel"], (x - w * 0.2, y, z + h + 0.03), 0.13, 0.06, segs=12)
    d.cyl(d.pal["recess"], (x - w * 0.2, y, z + h + 0.062), 0.105, 0.014, segs=12)
    for k in range(3):
        d.box(d.pal["recess"], (x + w * 0.22, y - depth * 0.505, z + 0.06 + k * 0.06),
              (w * 0.34, 0.014, 0.025), bevel=0.001)


def add_valve_wheel(d, loc, r=0.075, rot=(0, 0, 0), mat=None):
    m = mat if mat is not None else d.pal["red_cap"]
    # 8-segment ring
    rm = Euler(rot, 'XYZ').to_matrix()
    ctr = Vector(loc)
    pts = []
    for i in range(10):
        a = i * (2.0 * math.pi / 10.0)
        pts.append(ctr + rm @ Vector((math.cos(a) * r, math.sin(a) * r, 0.0)))
    for i in range(10):
        d.rod(m, pts[i], pts[(i + 1) % 10], 0.011, segs=6)
    d.rod(m, ctr + rm @ Vector((-r, 0, 0)), ctr + rm @ Vector((r, 0, 0)), 0.009, segs=6)
    d.rod(m, ctr + rm @ Vector((0, -r, 0)), ctr + rm @ Vector((0, r, 0)), 0.009, segs=6)


def add_gauge(d, loc, rot=(0, 0, 0), r=0.042):
    d.cyl(d.pal["brass"], loc, r, 0.022, segs=12, rot=rot)
    off = Euler(rot, 'XYZ').to_matrix() @ Vector((0, 0, 0.012))
    d.cyl(d.pal["dial"], Vector(loc) + off, r * 0.78, 0.008, segs=12, rot=rot)


def add_drum_details(d, cx, cy, z0, z1, r, count_bungs=2, add_gauge_side=False):
    """Chime rim rings, recessed bung caps, vent spigot, and bolted strap flange on industrial drums."""
    for zz in (z0 + 0.025, z1 - 0.025):
        d.cyl(d.pal["darksteel"], (cx, cy, zz), r * 1.03, 0.032, segs=20)
    # Recessed bung caps on lid
    d.cyl(d.pal["brass"], (cx + r * 0.42, cy + r * 0.15, z1 + 0.012), 0.036, 0.024, segs=10)
    if count_bungs >= 2:
        d.cyl(d.pal["gunmetal"], (cx - r * 0.40, cy - r * 0.18, z1 + 0.010), 0.024, 0.020, segs=10)
    # Side spigot / drain tap or pressure gauge
    if add_gauge_side:
        add_gauge(d, (cx + r + 0.02, cy, z0 + (z1 - z0) * 0.72), rot=(0, math.pi * 0.5, 0), r=0.044)
        d.box(d.pal["darksteel"], (cx + r * 0.96, cy, z0 + (z1 - z0) * 0.72), (0.045, 0.045, 0.045), bevel=0.003)


def add_ratchet_strap(d, mn, mx, pos_v, axis='X', thickness=0.022):
    """Industrial cargo strap + metal ratchet buckle wrapping tightly over a pallet/stack."""
    m, b = d.pal["darksteel"], d.pal["steel"]
    if axis == 'X':
        w = mx.x - mn.x + 0.015
        cx = (mn.x + mx.x) * 0.5
        d.box(m, (cx, pos_v, mx.z + 0.008), (w, thickness, 0.016), bevel=0.002)
        d.box(m, (mn.x - 0.006, pos_v, (mn.z + mx.z) * 0.5), (0.014, thickness, mx.z - mn.z), bevel=0.002)
        d.box(m, (mx.x + 0.006, pos_v, (mn.z + mx.z) * 0.5), (0.014, thickness, mx.z - mn.z), bevel=0.002)
        d.box(b, (cx + w * 0.15, pos_v, mx.z + 0.022), (0.08, 0.045, 0.028), bevel=0.003)
    else:
        dep = mx.y - mn.y + 0.015
        cy = (mn.y + mx.y) * 0.5
        d.box(m, (pos_v, cy, mx.z + 0.008), (thickness, dep, 0.016), bevel=0.002)
        d.box(m, (pos_v, mn.y - 0.006, (mn.z + mx.z) * 0.5), (thickness, 0.014, mx.z - mn.z), bevel=0.002)
        d.box(m, (pos_v, mx.y + 0.006, (mn.z + mx.z) * 0.5), (thickness, 0.014, mx.z - mn.z), bevel=0.002)
        d.box(b, (pos_v, cy + dep * 0.15, mx.z + 0.022), (0.045, 0.08, 0.028), bevel=0.003)


def add_junction_box(d, loc, rot_z=0.0, size=(0.18, 0.10, 0.24)):
    """Industrial wall-mounted steel breaker box with latch & conduit stub."""
    d.box(d.pal["gunmetal"], loc, size, rot=(0, 0, rot_z), bevel=0.006)
    rm = Euler((0, 0, rot_z), 'XYZ').to_matrix()
    d.box(d.pal["ochre"], Vector(loc) + rm @ Vector((0, size[1] * 0.52, 0.03)),
          (size[0] * 0.45, 0.012, size[2] * 0.28), rot=(0, 0, rot_z), bevel=0.001)
    d.rod(d.pal["darksteel"], Vector(loc) + Vector((0, 0, -size[2] * 0.5)),
          Vector(loc) + Vector((0, 0, -size[2] * 0.5 - 0.35)), 0.014, segs=6)


def add_roof_railings(d, mn, mx, z, margin=0.06, h=0.22):
    m = d.pal["darksteel"]
    x0, x1 = mn.x + margin, mx.x - margin
    y0, y1 = mn.y + margin, mx.y - margin
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        d.rod(m, (a[0], a[1], z + h), (b[0], b[1], z + h), 0.012, segs=6)
        d.rod(m, (a[0], a[1], z + h * 0.5), (b[0], b[1], z + h * 0.5), 0.009, segs=6)
        d.rod(m, (a[0], a[1], z), (a[0], a[1], z + h), 0.014, segs=6)


def add_crate_hardware(d, mn, mx):
    """Heavy corner gussets, carry handles, recessed lid latches & bottom skid rails."""
    add_corner_angles(d, mn, mx, mn.z + 0.04, mx.z - 0.02, thick=0.024, arm=0.10, mat=d.pal["darksteel"])
    cx, cy = (mn.x + mx.x) * 0.5, (mn.y + mx.y) * 0.5
    sz_x, sz_y, sz_z = mx.x - mn.x, mx.y - mn.y, mx.z - mn.z
    # Front/rear padlock hasp latches
    for sy, oy in ((mn.y, -1), (mx.y, 1)):
        for ox in (-sz_x * 0.24, sz_x * 0.24):
            d.box(d.pal["steel"], (cx + ox, sy + oy * 0.012, mx.z - 0.14), (0.055, 0.024, 0.11), bevel=0.003)
    # Side carry handles
    for sx, ox in ((mn.x, -1), (mx.x, 1)):
        d.rod(d.pal["gunmetal"], (sx + ox * 0.026, cy - 0.10, cx * 0 + (mn.z + mx.z) * 0.55),
              (sx + ox * 0.026, cy + 0.10, (mn.z + mx.z) * 0.55), 0.012, segs=6)
    # Top stiffening rib
    d.box(d.pal["gunmetal"], (cx, cy, mx.z + 0.012), (sz_x * 0.78, 0.055, 0.024), bevel=0.003)


# ---------------------------------------------------------------------------
# Per-Prop Individual Bespoke Remaster Dispatch (ALL 69 Families!)
# ---------------------------------------------------------------------------

def apply_bespoke_prop_detail(key, d, mn, mx, sz):
    cx, cy = (mn.x + mx.x) * 0.5, (mn.y + mx.y) * 0.5
    p = d.pal

    # === CONCRETE WALLS, BARRIERS & FORTIFICATIONS ===
    if key in ("wall_concrete_straight_intact", "wall_concrete_straight"):
        add_base_anchors(d, mn, mx, inset=0.14, pad_h=0.06, pad_w=0.18)
        add_lifting_lugs(d, [cx - 0.62, cx + 0.62], cy, mx.z, r=0.042)
        for sx in (-0.36, 0.36):
            d.box(p["darksteel"], (cx + sx, mn.y - 0.01, mx.z * 0.52), (0.036, 0.03, mx.z * 0.86), bevel=0.003)
            d.box(p["darksteel"], (cx + sx, mx.y + 0.01, mx.z * 0.52), (0.036, 0.03, mx.z * 0.86), bevel=0.003)
        # drainage weep holes along base
        for sx in (-0.65, 0.0, 0.65):
            d.box(p["recess"], (cx + sx, mn.y - 0.004, 0.14), (0.10, 0.02, 0.07), bevel=0.002)
            d.box(p["recess"], (cx + sx, mx.y + 0.004, 0.14), (0.10, 0.02, 0.07), bevel=0.002)

    elif key == "wall_concrete_corner":
        # Outer L corner is around (-0.72, -0.72); arms run +X (to 0.95) and +Y (to 0.95)
        for ax, ay in ((0.84, -0.50), (-0.50, 0.84), (-0.64, -0.64)):
            d.box(p["darksteel"], (ax, ay, 0.03), (0.18, 0.18, 0.06), bevel=0.004)
            d.cyl(p["steel"], (ax, ay, 0.072), 0.020, 0.024, segs=6)
        add_lifting_lugs(d, [0.42], -0.50, mx.z, r=0.042)
        add_lifting_lugs(d, [-0.50], 0.42, mx.z, r=0.042)
        d.box(p["gunmetal"], (-0.71, -0.71, mx.z * 0.5), (0.11, 0.11, mx.z * 0.94), bevel=0.006)
        d.bolts_line(p["steel"], (-0.77, -0.71, 0.18), (-0.77, -0.71, mx.z - 0.18), 4, 0.024)

    elif key == "jersey_barrier":
        # End steel coupling hooks + forklift slot recesses + lifting eyes
        for sx, ox in ((mn.x, -1), (mx.x, 1)):
            d.box(p["gunmetal"], (sx + ox * 0.024, cy, 0.34), (0.048, 0.14, 0.18), bevel=0.004)
            d.cyl(p["steel"], (sx + ox * 0.036, cy, 0.34), 0.028, 0.22, segs=8)
        add_lifting_lugs(d, [cx - 0.38, cx + 0.38], cy, mx.z, r=0.036)
        for sx in (-0.34, 0.34):
            d.box(p["recess"], (cx + sx, mn.y + 0.02, 0.08), (0.18, 0.10, 0.09), bevel=0.002)
            d.box(p["recess"], (cx + sx, mx.y - 0.02, 0.08), (0.18, 0.10, 0.09), bevel=0.002)

    elif key == "curved_bastion_wall":
        # Bolted baseplates & top cap flange lugs hugging the curved arc (no empty-corner anchors!)
        for i in range(5):
            ang = math.radians(10 + i * 17.5)
            rx = mn.x + math.cos(ang) * (sz.x * 0.80)
            ry = mn.y + math.sin(ang) * (sz.y * 0.80)
            d.box(p["gunmetal"], (rx, ry, mx.z + 0.015), (0.12, 0.09, 0.045), rot=(0, 0, ang), bevel=0.005)
            if i in (0, 2, 4):
                bx = mn.x + math.cos(ang) * (sz.x * 0.86)
                by = mn.y + math.sin(ang) * (sz.y * 0.86)
                d.box(p["darksteel"], (bx, by, 0.03), (0.14, 0.14, 0.06), rot=(0, 0, ang), bevel=0.004)
        add_lifting_lugs(d, [cx - 0.25], cy - 0.25, mx.z, r=0.040)

    elif key == "perimeter_blast_wall":
        # Heavy tie-down buttress foot flanges, top steel coping cap & lifting eyes + conduit pipe
        add_base_anchors(d, mn, mx, inset=0.22, pad_h=0.08, pad_w=0.22)
        d.box(p["gunmetal"], (cx, cy, mx.z + 0.022), (sz.x - 0.06, sz.y * 0.66, 0.052), bevel=0.008)
        add_lifting_lugs(d, [cx - 0.9, cx, cx + 0.9], cy, mx.z + 0.048, r=0.044)
        for sx in (-1.0, 1.0):
            d.rod(p["darksteel"], (cx + sx, mx.y - 0.06, 0.15), (cx + sx, mx.y - 0.06, mx.z - 0.12), 0.020, segs=8)
            d.rod(p["darksteel"], (cx + sx, mn.y + 0.06, 0.15), (cx + sx, mn.y + 0.06, mx.z - 0.12), 0.020, segs=8)

    elif key == "fortress_bunker_wall":
        add_base_anchors(d, mn, mx, inset=0.14, pad_h=0.07, pad_w=0.20)
        # Armored steel frame trim around firing slit + top blast coping + lifting eyes
        d.box(p["gunmetal"], (cx, mn.y + 0.02, mx.z * 0.60), (sz.x * 0.56, 0.06, 0.05), bevel=0.005)
        d.box(p["gunmetal"], (cx, mx.y - 0.02, mx.z * 0.60), (sz.x * 0.56, 0.06, 0.05), bevel=0.005)
        d.box(p["darksteel"], (cx, cy, mx.z + 0.02), (sz.x * 0.96, sz.y * 0.72, 0.045), bevel=0.006)
        add_lifting_lugs(d, [cx - 0.72, cx + 0.72], cy, mx.z + 0.04, r=0.040)
        # Exposed steel reinforcement tie bars flanking wall faces
        for sx in (-0.98, 0.98):
            d.box(p["darksteel"], (cx + sx, mn.y + 0.02, mx.z * 0.45), (0.08, 0.06, mx.z * 0.75), bevel=0.004)

    elif key == "fortress_corner_bastion":
        # L-arms lie on X[-0.95..0.95, Y-0.94..-0.22] and Y[-0.95..0.95, X-0.94..-0.22], cap top Z=1.54
        for ax, ay in ((0.80, -0.58), (-0.58, 0.80), (-0.82, -0.82)):
            d.box(p["darksteel"], (ax, ay, 0.035), (0.18, 0.18, 0.07), bevel=0.004)
            d.cyl(p["steel"], (ax, ay, 0.08), 0.022, 0.024, segs=6)
        d.box(p["gunmetal"], (0.0, -0.58, 1.56), (1.84, 0.64, 0.045), bevel=0.006)
        d.box(p["gunmetal"], (-0.58, 0.0, 1.56), (0.64, 1.84, 0.045), bevel=0.006)
        add_lifting_lugs(d, [0.46], -0.58, 1.58, r=0.040)
        add_lifting_lugs(d, [-0.58], 0.46, 1.58, r=0.040)

    elif key == "tank_trap_ramp":
        # Slope descends from -Y (Z=0.68) down to +Y (Z=0.22); add base anchors & bolted top edge cap + lifting lugs
        add_base_anchors(d, mn, mx, inset=0.12, pad_h=0.05, pad_w=0.16)
        d.box(p["gunmetal"], (cx, -0.84, 0.69), (sz.x * 0.92, 0.14, 0.045), bevel=0.005)
        add_lifting_lugs(d, [cx - 0.56, cx + 0.56], -0.84, 0.70, r=0.036)
        for sx in (-0.98, 0.98):
            d.box(p["darksteel"], (cx + sx, 0.0, 0.24), (0.045, sz.y * 0.94, 0.10), bevel=0.004)

    elif key == "toxic_cracked_slab":
        # Protruding rusted bent rebar rods jutting from fracture edges + anchor plates
        for i, (rx, ry, rz, dx, dy) in enumerate([
            (mn.x + 0.22, cy - 0.12, 0.34, -0.22, 0.05),
            (cx, mx.y - 0.10, 0.48, 0.04, 0.22),
            (mx.x - 0.24, cy + 0.10, 0.28, 0.24, -0.06),
            (cx - 0.32, mn.y + 0.14, 0.24, -0.06, -0.20),
        ]):
            d.rod(p["rust"], (rx, ry, rz), (rx + dx, ry + dy, rz + 0.08), 0.014, segs=6)
        d.box(p["darksteel"], (cx + 0.18, cy, mx.z - 0.12), (0.14, 0.14, 0.035), bevel=0.003)

    # === SOFT / TACTICAL BARRICADES, WIRE & GATES ===
    elif key == "sandbag_barricade_intact":
        # Driven steel star-pickets / timber stakes bracing rear face + draped camo tie cord
        for sx in (-0.82, -0.28, 0.28, 0.82):
            d.rod(p["rust"], (cx + sx, mx.y - 0.06, 0.0), (cx + sx, mx.y - 0.04, mx.z + 0.08), 0.022, segs=6)
            d.box(p["wood_dk"], (cx + sx, mx.y - 0.02, mx.z * 0.48), (0.045, 0.032, mx.z * 0.85), bevel=0.003)
        # Heavy wooden plank duckboard edge along bottom rear
        d.box(p["wood_dk"], (cx, mx.y + 0.02, 0.035), (sz.x * 0.82, 0.11, 0.055), bevel=0.004)

    elif key == "fortress_hesco_barrier":
        # Welded steel corner coil hinges + vertical drive-in rebar pickets + top cross-ties
        for sx in (mn.x + 0.04, cx, mx.x - 0.04):
            for sy in (mn.y + 0.04, mx.y - 0.04):
                d.rod(p["darksteel"], (sx, sy, 0.0), (sx, sy, mx.z + 0.06), 0.022, segs=6)
        # Top wire lip clamping straps
        for sx in (-0.54, 0.54):
            d.box(p["gunmetal"], (cx + sx, cy, mx.z + 0.012), (sz.x * 0.45, 0.042, 0.026), bevel=0.003)
            d.box(p["gunmetal"], (cx + sx, cy, mx.z + 0.012), (0.042, sz.y * 0.90, 0.026), bevel=0.003)

    elif key == "tire_stack_barrier":
        # Corner anchor plates on Tire_Pad (Z=0.10) + steel tie-down clamps locking yellow straps to curb
        add_base_anchors(d, Vector((-0.78, -0.48, 0.0)), Vector((0.78, 0.48, 0.10)), inset=0.10, pad_h=0.115, pad_w=0.14)
        for sx in (-0.40, 0.40):
            for sy in (-0.40, 0.40):
                d.box(p["gunmetal"], (sx, sy, 0.125), (0.11, 0.075, 0.06), bevel=0.004)
                d.cyl(p["steel"], (sx, sy, 0.16), 0.018, 0.022, segs=6)

    elif key == "czech_hedgehog_intact":
        # Heavy central bolted gusset flange plates locking the 3 steel I-beams + oversized rivets
        d.box(p["gunmetal"], (cx, cy, (mn.z + mx.z) * 0.5), (0.28, 0.28, 0.28), rot=(0.45, 0.35, 0.2), bevel=0.008)
        d.bolts_line(p["steel"], (cx - 0.12, cy - 0.15, (mn.z + mx.z) * 0.5 - 0.08),
                     (cx + 0.12, cy - 0.15, (mn.z + mx.z) * 0.5 + 0.08), 3, 0.028)
        d.bolts_line(p["steel"], (cx - 0.12, cy + 0.15, (mn.z + mx.z) * 0.5 - 0.08),
                     (cx + 0.12, cy + 0.15, (mn.z + mx.z) * 0.5 + 0.08), 3, 0.028)

    elif key == "fortress_razor_coil":
        # Driven angled X steel pickets anchoring razor coils into ground + tension wire
        for sx in (-0.82, 0.0, 0.82):
            d.rod(p["rust"], (cx + sx, mn.y + 0.08, 0.0), (cx + sx, mx.y - 0.08, mx.z * 0.88), 0.018, segs=6)
            d.rod(p["rust"], (cx + sx, mx.y - 0.08, 0.0), (cx + sx, mn.y + 0.08, mx.z * 0.88), 0.018, segs=6)
        d.rod(p["darksteel"], (mn.x + 0.06, cy, 0.12), (mx.x - 0.06, cy, 0.12), 0.012, segs=6)

    elif key == "chain_link_fence_intact":
        # Post flange anchor bolts + steel tension brace diagonals + top barb-wire arm caps
        for sx in (mn.x + 0.08, mx.x - 0.08):
            d.box(p["darksteel"], (sx, cy, 0.025), (0.18, 0.22, 0.05), bevel=0.004)
            d.cyl(p["steel"], (sx, cy, mx.z + 0.015), 0.042, 0.032, segs=8)
            d.rod(p["gunmetal"], (sx, cy, mx.z), (sx, cy + 0.10, mx.z + 0.12), 0.012, segs=6)
        d.rod(p["darksteel"], (mn.x + 0.08, cy + 0.10, mx.z + 0.12), (mx.x - 0.08, cy + 0.10, mx.z + 0.12), 0.008, segs=6)

    elif key == "roadblock_gate_arm_intact":
        # Base anchors ONLY under yellow control box (X[-1.04..-0.60]), not under empty raised arm air!
        for ax in (-0.98, -0.66):
            for ay in (-0.24, 0.24):
                d.box(p["darksteel"], (ax, ay, 0.025), (0.11, 0.11, 0.05), bevel=0.004)
                d.cyl(p["steel"], (ax, ay, 0.060), 0.016, 0.020, segs=6)
        d.box(p["gunmetal"], (mn.x + 0.24, cy, 0.56), (0.18, 0.34, 0.24), bevel=0.008)
        d.cyl(p["ochre"], (mn.x + 0.24, cy, 0.94), 0.065, 0.12, segs=12)
        add_junction_box(d, (mn.x + 0.10, mn.y - 0.05, 0.52), rot_z=math.pi, size=(0.14, 0.08, 0.20))

    # === BUILDINGS & HEAVY LANDMARKS ===
    elif key == "bunker_small":
        add_base_anchors(d, mn, mx, inset=0.18, pad_h=0.08, pad_w=0.22)
        add_roof_hvac(d, cx - 0.48, cy + 0.32, mx.z, w=0.56, depth=0.44, h=0.24)
        add_caged_ladder(d, mx.x + 0.05, cy, 0.0, mx.z + 0.18, width=0.34, out_dir=1, with_cage=False)
        # Roof comms whip antenna + blast-slit rain brow hoods + exterior ammo crate
        d.cyl(p["darksteel"], (cx + 0.72, cy - 0.58, mx.z + 0.06), 0.055, 0.12, segs=10)
        d.rod(p["steel"], (cx + 0.72, cy - 0.58, mx.z + 0.10), (cx + 0.72, cy - 0.58, mx.z + 1.05), 0.012, segs=6)
        d.box(p["gunmetal"], (cx, mn.y - 0.05, mx.z * 0.62), (1.42, 0.12, 0.06), bevel=0.006)
        d.box(p["olive"], (mn.x + 0.55, mx.y + 0.18, 0.22), (0.48, 0.30, 0.38), bevel=0.008)

    elif key == "depot_building":
        # Exact body bbox: X[-1.92..1.92], Y[-1.42..1.42], RoofDeck Z=2.56 (bollards extend Y+1.95!)
        d_mn, d_mx = Vector((-1.92, -1.42, 0.0)), Vector((1.92, 1.42, 2.56))
        add_base_anchors(d, d_mn, d_mx, inset=0.16, pad_h=0.08, pad_w=0.22)
        add_roof_hvac(d, 0.85, -0.35, 2.56, w=0.68, depth=0.52, h=0.30)
        add_caged_ladder(d, -1.96, -0.45, 0.0, 2.66, width=0.36, out_dir=-1, with_cage=True)
        add_junction_box(d, (1.96, 0.45, 1.12), rot_z=-math.pi * 0.5, size=(0.24, 0.12, 0.34))
        for sy in (-1.45, 1.45):
            d.box(p["darksteel"], (0.0, sy, 2.50), (3.88, 0.09, 0.09), bevel=0.006)
        d.cyl(p["gunmetal"], (1.36, 0.82, 2.98), 0.11, 0.90, segs=12)
        d.cyl(p["darksteel"], (1.36, 0.82, 3.44), 0.14, 0.08, segs=12)

    elif key == "guard_booth":
        add_base_anchors(d, mn, mx, inset=0.10, pad_h=0.06, pad_w=0.16)
        add_roof_hvac(d, cx - 0.24, cy - 0.18, mx.z, w=0.38, depth=0.34, h=0.18)
        add_junction_box(d, (mx.x - 0.04, cy, 0.96), rot_z=-math.pi * 0.5, size=(0.18, 0.10, 0.24))
        # Corner rain-drain downspouts
        for sx in (mn.x + 0.12, mx.x - 0.12):
            d.rod(p["darksteel"], (sx, mn.y + 0.12, 0.04), (sx, mn.y + 0.12, mx.z - 0.18), 0.018, segs=8)

    elif key in ("watchtower_base", "fortress_watchtower_base"):
        add_base_anchors(d, mn, mx, inset=0.12, pad_h=0.08, pad_w=0.22)
        add_caged_ladder(d, cx, mn.y + 0.08, 0.0, mx.z - 0.15, width=0.34, out_dir=-1, with_cage=False)
        # Gusset plates at leg tops + corner comms antenna + spotlight hood bracket
        for sx in (mn.x + 0.14, mx.x - 0.14):
            for sy in (mn.y + 0.14, mx.y - 0.14):
                d.box(p["gunmetal"], (sx, sy, mx.z - 0.55), (0.14, 0.14, 0.12), bevel=0.005)
        d.rod(p["steel"], (mx.x - 0.18, mx.y - 0.18, mx.z - 0.1), (mx.x - 0.18, mx.y - 0.18, mx.z + 0.95), 0.012, segs=6)
        add_junction_box(d, (mn.x + 0.22, mn.y + 0.18, 0.95), rot_z=math.pi, size=(0.18, 0.10, 0.24))

    elif key == "fortress_gate_barrier":
        add_base_anchors(d, mn, mx, inset=0.14, pad_h=0.08, pad_w=0.22)
        # Heavy hydraulic lock rams on both piers + overhead cable tray + warning beacons
        for sx in (-1.18, 1.18):
            d.cyl(p["gunmetal"], (cx + sx, cy, mx.z * 0.45), 0.068, 0.72, segs=12)
            d.cyl(p["chrome"], (cx + sx, cy, mx.z * 0.72), 0.038, 0.36, segs=10)
            d.cyl(p["ochre"], (cx + sx, cy, mx.z + 0.06), 0.06, 0.12, segs=10)
        d.box(p["darksteel"], (cx, cy, mx.z + 0.025), (sz.x * 0.92, 0.18, 0.055), bevel=0.006)

    elif key == "fortress_command_beacon":
        # Octagonal base — place 4 anchor tabs radially along perimeter (r=0.98)
        for i in range(4):
            a = i * math.pi * 0.5
            bx, by = cx + math.cos(a) * 0.98, cy + math.sin(a) * 0.98
            d.box(p["darksteel"], (bx, by, 0.035), (0.16, 0.16, 0.07), rot=(0, 0, a), bevel=0.005)
            d.cyl(p["steel"], (bx, by, 0.082), 0.020, 0.024, segs=6)
        for i in range(4):
            a = i * math.pi * 0.5 + math.pi * 0.25
            d.rod(p["gunmetal"], (cx + math.cos(a) * 0.78, cy + math.sin(a) * 0.78, 0.16),
                  (cx + math.cos(a) * 0.36, cy + math.sin(a) * 0.36, mx.z - 0.32), 0.032, segs=8)
        add_junction_box(d, (cx + 0.52, cy, 0.58), rot_z=-math.pi * 0.5, size=(0.24, 0.16, 0.32))
        d.rod(p["steel"], (cx - 0.42, cy - 0.42, 0.25), (cx - 0.42, cy - 0.42, mx.z + 0.42), 0.012, segs=6)

    elif key == "pillar_structural":
        add_base_anchors(d, mn, mx, inset=0.08, pad_h=0.08, pad_w=0.18)
        add_corner_angles(d, mn, mx, 0.12, mx.z - 0.08, thick=0.034, arm=0.12, mat=p["darksteel"])
        add_junction_box(d, (cx, mn.y - 0.04, 1.18), rot_z=math.pi, size=(0.20, 0.10, 0.28))
        d.box(p["gunmetal"], (cx, cy, mx.z + 0.02), (sz.x * 1.06, sz.y * 1.06, 0.06), bevel=0.006)

    elif key == "water_tank_tower":
        add_base_anchors(d, mn, mx, inset=0.14, pad_h=0.08, pad_w=0.22)
        add_caged_ladder(d, mn.x + 0.14, cy, 0.0, 1.78, width=0.34, out_dir=-1, with_cage=True)
        d.cyl(p["gunmetal"], (cx, cy, 0.88), 0.095, 1.76, segs=12)
        add_valve_wheel(d, (cx + 0.12, cy, 0.92), r=0.095, rot=(0, math.pi * 0.5, 0))
        # Snug square safety railing mounted cleanly on Water_Deck edges (Z=1.76, +/-0.80)
        add_roof_railings(d, Vector((-0.80, -0.80, 0)), Vector((0.80, 0.80, 0)), 1.76, margin=0.0, h=0.24)

    elif key == "crane_gantry_leg":
        add_base_anchors(d, mn, mx, inset=0.14, pad_h=0.09, pad_w=0.26)
        add_caged_ladder(d, mx.x - 0.08, cy, 0.0, mx.z - 0.18, width=0.36, out_dir=1, with_cage=True)
        add_junction_box(d, (mn.x + 0.10, cy, 1.24), rot_z=math.pi * 0.5, size=(0.26, 0.12, 0.38))
        # Structural steel top bearing plate & hydraulic bumper pads
        d.box(p["gunmetal"], (cx, cy, mx.z + 0.03), (sz.x * 0.92, sz.y * 0.92, 0.08), bevel=0.008)

    # === BRIDGES, PIPES & INFRASTRUCTURE ===
    elif key == "pipe_rack_bridge":
        # Bolted circular flange collars + valve wheel + gauge + leg baseplates (open span kept clear!)
        for sx in (-1.3, -0.45, 0.45, 1.3):
            for oy in (-0.28, 0.0, 0.28):
                d.cyl(p["darksteel"], (cx + sx, cy + oy, mx.z - 0.30), 0.16, 0.055, segs=14, rot=(0, math.pi * 0.5, 0))
        add_valve_wheel(d, (cx - 0.9, cy + 0.36, mx.z - 0.28), r=0.10, rot=(math.pi * 0.5, 0, 0))
        add_gauge(d, (cx + 0.9, cy + 0.36, mx.z - 0.24), rot=(math.pi * 0.5, 0, 0), r=0.055)
        for sx in (mn.x + 0.18, mx.x - 0.18):
            d.box(p["darksteel"], (sx, cy, 0.04), (0.64, sz.y + 0.08, 0.08), bevel=0.006)

    elif key == "concrete_arch_pipe":
        # Steel chock wedges + bolted lifting lugs + flanged rim bolts (drive-through opening clear!)
        for sx in (mn.x + 0.35, mx.x - 0.35):
            for sy in (mn.y + 0.14, mx.y - 0.14):
                d.box(p["gunmetal"], (sx, sy, 0.12), (0.28, 0.18, 0.24), bevel=0.008)
        add_lifting_lugs(d, [cx - 0.55, cx + 0.55], cy, mx.z - 0.01, r=0.045)

    elif key == "toxic_grate_bridge":
        # Side curb steel toe-boards + corner bolted anchor plates + mid gussets
        for sy in (mn.y + 0.04, mx.y - 0.04):
            d.box(p["gunmetal"], (cx, sy, mx.z + 0.045), (sz.x * 0.98, 0.075, 0.095), bevel=0.006)
        add_base_anchors(d, mn, mx, inset=0.10, pad_h=0.05, pad_w=0.16)

    elif key == "toxic_pipe_elbow":
        # Bolted steel pipe flange rings + drainage valve wheel + ground support cradle
        d.box(p["concrete_dk"], (cx, cy, 0.10), (sz.x * 0.52, sz.y * 0.52, 0.20), bevel=0.008)
        d.cyl(p["darksteel"], (cx + 0.32, cy, mx.z * 0.45), 0.34, 0.06, segs=16, rot=(0, math.pi * 0.5, 0))
        add_valve_wheel(d, (cx - 0.38, cy, mx.z * 0.65), r=0.10, rot=(0, math.pi * 0.5, 0))
        add_gauge(d, (cx, mn.y + 0.25, mx.z * 0.58), rot=(math.pi * 0.5, 0, 0), r=0.050)

    elif key == "toxic_filter_vent":
        add_base_anchors(d, mn, mx, inset=0.12, pad_h=0.06, pad_w=0.18)
        # Overhead rain-hood louver cowl + braided side bypass duct + gauge
        d.box(p["gunmetal"], (cx, cy, mx.z + 0.04), (sz.x * 0.94, sz.y * 0.94, 0.08), bevel=0.008)
        d.tube(p["copper"], [
            (mx.x - 0.08, cy, mx.z * 0.72),
            (mx.x + 0.10, cy, mx.z * 0.72),
            (mx.x + 0.10, cy, 0.18),
            (mx.x - 0.06, cy, 0.18),
        ], 0.032, segs=8)
        add_gauge(d, (mn.x - 0.02, cy, mx.z * 0.55), rot=(0, -math.pi * 0.5, 0), r=0.052)

    elif key == "toxic_sludge_pool_rim":
        # Heavy outer rim clamp brackets, warning strobe posts & steel grating bridge cleat
        for i in range(8):
            a = i * (2.0 * math.pi / 8.0)
            rx = cx + math.cos(a) * (sz.x * 0.48)
            ry = cy + math.sin(a) * (sz.y * 0.48)
            d.box(p["darksteel"], (rx, ry, mx.z * 0.52), (0.14, 0.12, mx.z * 0.92), rot=(0, 0, a), bevel=0.006)
        add_gauge(d, (cx + sz.x * 0.45, cy, mx.z + 0.06), rot=(0, 0, 0), r=0.048)

    elif key == "transformer_station":
        add_base_anchors(d, mn, mx, inset=0.12, pad_h=0.07, pad_w=0.18)
        add_junction_box(d, (mx.x + 0.03, cy, 0.85), rot_z=-math.pi * 0.5, size=(0.24, 0.12, 0.36))
        # Oil conservator expansion drum on top + bus-bar cross-wires
        d.cyl(p["gunmetal"], (cx, cy - 0.32, mx.z + 0.14), 0.16, 0.88, segs=14, rot=(0, math.pi * 0.5, 0))
        d.rod(p["copper"], (cx - 0.45, cy + 0.22, mx.z - 0.05), (cx + 0.45, cy + 0.22, mx.z - 0.05), 0.018, segs=8)
        add_gauge(d, (cx - 0.46, cy - 0.32, mx.z + 0.14), rot=(0, -math.pi * 0.5, 0), r=0.052)

    elif key == "comms_tower_mast":
        add_base_anchors(d, mn, mx, inset=0.08, pad_h=0.06, pad_w=0.16)
        add_junction_box(d, (cx, mn.y + 0.18, 0.72), rot_z=math.pi, size=(0.22, 0.12, 0.32))
        # Coaxial cable tray climbing mast + mid microwave drum shroud
        d.rod(p["rubber"], (cx + 0.08, cy + 0.08, 0.2), (cx + 0.08, cy + 0.08, mx.z - 0.4), 0.018, segs=6)
        d.cyl(p["gunmetal"], (cx - 0.18, cy, mx.z * 0.68), 0.14, 0.16, segs=12, rot=(0, math.pi * 0.5, 0))

    elif key == "radar_dish_pad":
        add_base_anchors(d, mn, mx, inset=0.10, pad_h=0.06, pad_w=0.16)
        add_junction_box(d, (mn.x + 0.24, cy, 0.64), rot_z=math.pi * 0.5, size=(0.22, 0.12, 0.28))
        # Azimuth motor gearbox & cable loop
        d.cyl(p["darksteel"], (cx, cy, 0.56), 0.22, 0.18, segs=14)
        d.tube(p["rubber"], [(cx + 0.22, cy, 0.45), (cx + 0.34, cy, 0.32), (cx + 0.34, cy, 0.08)], 0.020, segs=6)

    elif key == "streetlamp_industrial":
        # Concrete footing bolt flange, electrical access hatch, junction box & hood braces
        d.box(p["darksteel"], (cx, mn.y + 0.12 if sz.y > 0.8 else cy, 0.06), (0.34, 0.34, 0.12), bevel=0.008)
        for ox, oy in ((-0.12, -0.12), (0.12, -0.12), (-0.12, 0.12), (0.12, 0.12)):
            d.cyl(p["steel"], (cx + ox, (mn.y + 0.38 if sz.y > 0.8 else cy) + oy, 0.13), 0.020, 0.028, segs=6)
        add_junction_box(d, (cx, 0.0 - 0.10, 0.92), rot_z=math.pi, size=(0.14, 0.08, 0.22))

    elif key == "floodlight_tower_quad":
        add_base_anchors(d, mn, mx, inset=0.08, pad_h=0.06, pad_w=0.14)
        add_junction_box(d, (cx, cy - 0.14, 0.95), rot_z=math.pi, size=(0.18, 0.10, 0.26))
        # Cross support collar + armored cable whip up mast
        d.cyl(p["gunmetal"], (cx, cy, mx.z - 0.42), 0.10, 0.10, segs=12)
        d.rod(p["rubber"], (cx + 0.06, cy, 0.3), (cx + 0.06, cy, mx.z - 0.38), 0.015, segs=6)

    # === CONTAINERS, VEHICLES & INDUSTRIAL MACHINES ===
    elif key in ("shipping_container", "harbor_container_half"):
        # Corner twist-lock castings, vertical door locking bars, breather vents & roof ribs
        add_corner_angles(d, mn, mx, 0.02, mx.z - 0.02, thick=0.036, arm=0.11, mat=p["darksteel"])
        for ox in (-0.36, -0.12, 0.12, 0.36):
            d.rod(p["steel"], (mx.x + 0.024, cy + ox, 0.14), (mx.x + 0.024, cy + ox, mx.z - 0.14), 0.016, segs=8)
            d.box(p["gunmetal"], (mx.x + 0.034, cy + ox, 0.56), (0.04, 0.10, 0.04), bevel=0.003)
        # Side breather vents
        for sx in (mn.x + 0.26, mx.x - 0.26):
            d.box(p["recess"], (sx, mn.y - 0.006, mx.z - 0.22), (0.14, 0.018, 0.10), bevel=0.002)

    elif key == "shipping_container_open":
        # Exact main container body (X[-1.48..1.48], Y[-0.73..0.73]), leaving swung-open doors untouched!
        c_mn, c_mx = Vector((-1.48, -0.73, 0.0)), Vector((1.48, 0.73, 1.50))
        add_corner_angles(d, c_mn, c_mx, 0.02, 1.48, thick=0.034, arm=0.10, mat=p["darksteel"])
        for sx in (-1.0, -0.25, 0.55):
            d.box(p["gunmetal"], (sx, 0.0, 1.516), (0.07, 1.32, 0.032), bevel=0.004)
        d.box(p["recess"], (-1.488, 0.0, 1.25), (0.02, 0.22, 0.12), bevel=0.002)

    elif key == "cargo_flatbed_wreck":
        # Side stake pockets, axle housings, buckled cargo chains & spare wheel rim under deck
        for sx in (-1.05, -0.35, 0.35, 1.05):
            for sy in (mn.y + 0.02, mx.y - 0.02):
                d.box(p["rust"], (cx + sx, sy, 0.52), (0.09, 0.09, 0.24), bevel=0.004)
        for sx in (-0.82, 0.82):
            d.cyl(p["darksteel"], (cx + sx, cy, 0.26), 0.065, sz.y * 0.96, segs=10, rot=(math.pi * 0.5, 0, 0))
        d.tube(p["gunmetal"], [(cx - 0.6, mn.y + 0.2, mx.z + 0.02), (cx, cy, mx.z - 0.08), (cx + 0.6, mx.y - 0.2, mx.z + 0.02)], 0.018, segs=6)

    elif key == "forklift_parked":
        # Hydraulic mast lift piston, rear exhaust stack, counterweight bumper & side mirrors
        d.cyl(p["gunmetal"], (cx, cy + 0.46, 0.68), 0.048, 0.82, segs=10)
        d.cyl(p["chrome"], (cx, cy + 0.46, 1.18), 0.028, 0.44, segs=10)
        d.cyl(p["darksteel"], (cx + 0.34, mn.y + 0.12, 1.02), 0.036, 0.62, segs=10)
        d.box(p["darksteel"], (cx, mn.y + 0.02, 0.42), (sz.x * 0.92, 0.10, 0.18), bevel=0.006)
        for sx in (-0.42, 0.42):
            d.box(p["gunmetal"], (cx + sx, cy + 0.26, 1.24), (0.05, 0.10, 0.14), bevel=0.004)

    elif key == "dumpster_industrial":
        # Side fork pocket lift channels, rear lid hinge knuckles flush on Dump_Body lip (Z=1.08), drain plug
        for sy in (mn.y - 0.015, mx.y + 0.015):
            d.box(p["darksteel"], (cx, sy, 0.56), (sz.x * 0.90, 0.055, 0.12), bevel=0.004)
        for sx in (-0.64, 0.64):
            d.box(p["gunmetal"], (sx, -0.485, 1.095), (0.085, 0.07, 0.11), bevel=0.004)
        d.cyl(p["brass"], (mx.x + 0.010, cy, 0.24), 0.032, 0.035, segs=8, rot=(0, math.pi * 0.5, 0))

    elif key == "generator_unit":
        # Exact Gen_Roof top is Z=1.11 (mx.z=1.68 was the exhaust stack!)
        add_base_anchors(d, Vector((-0.92, -0.44, 0.0)), Vector((0.88, 0.44, 1.11)), inset=0.10, pad_h=0.06, pad_w=0.16)
        add_junction_box(d, (0.89, 0.0, 0.78), rot_z=-math.pi * 0.5, size=(0.24, 0.12, 0.34))
        add_gauge(d, (0.36, -0.435, 0.84), rot=(math.pi * 0.5, 0, 0), r=0.050)
        d.cyl(p["brass"], (0.60, 0.16, 1.135), 0.048, 0.045, segs=10)
        d.cyl(p["darksteel"], (-0.42, 0.0, 1.13), 0.088, 0.04, segs=12)

    # === CRATES, DRUMS, HAZARDS, SPOOLS & TANKS ===
    elif key in ("crate_metal_ammo", "crate_wood_supply", "harbor_crate_steel"):
        add_crate_hardware(d, mn, mx)

    elif key == "pallet_stack":
        add_ratchet_strap(d, mn, mx, cx - 0.22, axis='Y', thickness=0.022)
        add_ratchet_strap(d, mn, mx, cx + 0.22, axis='Y', thickness=0.022)
        add_corner_angles(d, mn, mx, 0.18, mx.z - 0.02, thick=0.018, arm=0.075, mat=p["wood_dk"])

    elif key in ("cable_spool_giant", "harbor_rope_spool"):
        # Wooden wheel chock wedges + bolted steel axle hub flanges + rim bolt circle
        for sx in (mn.x + 0.04, mx.x - 0.04):
            d.cyl(p["gunmetal"], (sx, cy, mx.z * 0.5), 0.16, 0.048, segs=14, rot=(0, math.pi * 0.5, 0))
            d.cyl(p["steel"], (sx, cy, mx.z * 0.5), 0.068, 0.072, segs=10, rot=(0, math.pi * 0.5, 0))
        for sy in (mn.y + 0.14, mx.y - 0.14):
            d.box(p["wood_dk"], (cx, sy, 0.065), (sz.x * 0.88, 0.18, 0.13), bevel=0.008)

    elif key == "barrel_fuel_red":
        add_drum_details(d, cx, cy, 0.0, mx.z, 0.365, count_bungs=2, add_gauge_side=False)
        d.cyl(p["darksteel"], (cx + 0.35, cy, 0.62), 0.022, 0.12, segs=8, rot=(0, math.pi * 0.5, 0))

    elif key == "barrel_acid_green":
        # Center strictly at (0, 0) ignoring the side leak puddle!
        add_drum_details(d, 0.0, 0.0, 0.0, mx.z, 0.365, count_bungs=2, add_gauge_side=True)

    elif key == "toxic_barrel_cluster":
        # Heavy steel binding strap encircling all 3 drums + hazard lifting bar + top valve
        for zz in (0.34, 0.68):
            d.cyl(p["darksteel"], (cx, cy, zz), max(sz.x, sz.y) * 0.46, 0.040, segs=18)
        d.box(p["gunmetal"], (cx, cy, mx.z + 0.02), (0.68, 0.10, 0.04), bevel=0.004)
        add_gauge(d, (cx, mn.y + 0.05, 0.72), rot=(math.pi * 0.5, 0, 0), r=0.050)

    elif key == "toxic_vat_large":
        # 6-post steel protective roll-cage + radial base anchor tabs (no floating square corners!)
        vr = max(sz.x, sz.y) * 0.495
        for i in range(6):
            a = i * (2.0 * math.pi / 6.0)
            px, py = cx + math.cos(a) * vr, cy + math.sin(a) * vr
            d.rod(p["darksteel"], (px, py, 0.06), (px, py, mx.z - 0.16), 0.024, segs=8)
            d.box(p["darksteel"], (px, py, 0.04), (0.14, 0.14, 0.08), rot=(0, 0, a), bevel=0.004)
        for zz in (0.55, 1.15):
            for i in range(18):
                a0, a1 = i * math.pi / 9.0, (i + 1) * math.pi / 9.0
                d.rod(p["gunmetal"], (cx + math.cos(a0) * vr, cy + math.sin(a0) * vr, zz),
                      (cx + math.cos(a1) * vr, cy + math.sin(a1) * vr, zz), 0.016, segs=6)
        add_gauge(d, (cx + vr + 0.02, cy, 0.92), rot=(0, math.pi * 0.5, 0), r=0.068)
        add_valve_wheel(d, (cx - vr - 0.05, cy, 0.85), r=0.11, rot=(0, math.pi * 0.5, 0))

    elif key == "hazard_gas_tank_tall":
        # Heavy protective valve bonnet cage + brass regulator gauge + floor anchor ring
        d.cyl(p["darksteel"], (cx, cy, 0.04), sz.x * 0.52, 0.08, segs=16)
        for i in range(4):
            a = i * math.pi * 0.5 + 0.4
            px, py = cx + math.cos(a) * 0.18, cy + math.sin(a) * 0.18
            d.rod(p["gunmetal"], (px, py, mx.z - 0.44), (px, py, mx.z + 0.04), 0.015, segs=6)
        d.cyl(p["darksteel"], (cx, cy, mx.z + 0.04), 0.19, 0.032, segs=14)
        add_gauge(d, (cx + 0.12, cy, mx.z - 0.22), rot=(0, math.pi * 0.5, 0), r=0.048)

    elif key == "hazard_fuel_pallet":
        # Tight straps hugging actual fuel cans below tall filler caps
        p_mn = Vector((mn.x + 0.06, mn.y + 0.06, 0.06))
        p_mx = Vector((mx.x - 0.06, mx.y - 0.06, mx.z - 0.08))
        add_ratchet_strap(d, p_mn, p_mx, cx - 0.24, axis='Y', thickness=0.024)
        add_ratchet_strap(d, p_mn, p_mx, cx + 0.24, axis='Y', thickness=0.024)
        for sx in (-0.28, 0.28):
            for sy in (-0.28, 0.28):
                d.cyl(p["brass"], (cx + sx, cy + sy, mx.z - 0.01), 0.030, 0.026, segs=8)

    elif key == "fuel_storage_tank":
        add_base_anchors(d, mn, mx, inset=0.18, pad_h=0.07, pad_w=0.22)
        add_caged_ladder(d, cx - 0.65, mn.y - 0.02, 0.0, mx.z + 0.04, width=0.34, out_dir=-1, with_cage=False)
        # Top steel catwalk grate + safety relief valve + side manifold valve wheel
        d.box(p["darksteel"], (cx, cy, mx.z + 0.02), (sz.x * 0.72, 0.44, 0.04), bevel=0.004)
        add_roof_railings(d, Vector((cx - sz.x * 0.34, cy - 0.20, 0)), Vector((cx + sz.x * 0.34, cy + 0.20, 0)),
                          mx.z + 0.04, margin=0.0, h=0.24)
        add_valve_wheel(d, (mx.x + 0.04, cy, 0.72), r=0.11, rot=(0, math.pi * 0.5, 0))
        add_gauge(d, (mx.x + 0.02, cy + 0.18, 0.92), rot=(0, math.pi * 0.5, 0), r=0.056)

    elif key == "foundry_slag_cauldron":
        # Radial base anchor tabs hugging round cauldron base (no floating square corners!)
        for i in range(4):
            a = i * math.pi * 0.5 + math.pi * 0.25
            bx, by = cx + math.cos(a) * 0.78, cy + math.sin(a) * 0.78
            d.box(p["darksteel"], (bx, by, 0.04), (0.16, 0.16, 0.08), rot=(0, 0, a), bevel=0.005)
        for sx, ox in ((mn.x + 0.14, -1), (mx.x - 0.14, 1)):
            d.cyl(p["gunmetal"], (sx + ox * 0.06, cy, mx.z * 0.62), 0.18, 0.10, segs=16, rot=(0, math.pi * 0.5, 0))
            d.cyl(p["steel"], (sx + ox * 0.12, cy, mx.z * 0.62), 0.08, 0.14, segs=12, rot=(0, math.pi * 0.5, 0))
        add_valve_wheel(d, (mx.x - 0.02, cy, mx.z * 0.48), r=0.14, rot=(0, math.pi * 0.5, 0))

    elif key == "foundry_steel_i_beam":
        b_mn = Vector((mn.x + 0.06, mn.y + 0.12, 0.05))
        b_mx = Vector((mx.x - 0.06, mx.y - 0.12, mx.z - 0.06))
        for sx in (-0.72, 0.72):
            d.box(p["wood_dk"], (cx + sx, cy, 0.045), (0.14, sz.y * 0.88, 0.09), bevel=0.006)
            add_ratchet_strap(d, b_mn, b_mx, cx + sx, axis='Y', thickness=0.026)

    # === PADS, BOLLARDS, SIGNS & ARENA DRESSING ===
    elif key in ("supply_drop_pad", "repair_bay_pad"):
        # Flush tie-down D-rings seated INSIDE the octagonal perimeter (r=0.82 at 45-deg flats)
        for i in range(4):
            a = i * math.pi * 0.5
            bx, by = cx + math.cos(a) * 0.82, cy + math.sin(a) * 0.82
            d.box(p["darksteel"], (bx, by, 0.04), (0.11, 0.11, 0.05), bevel=0.005)
            d.cyl(p["steel"], (bx, by, 0.072), 0.024, 0.020, segs=8)

    elif key == "hazard_floor_grate":
        # Flush steel corner anchor bolts around frame
        for sx in (mn.x + 0.08, mx.x - 0.08):
            for sy in (mn.y + 0.08, mx.y - 0.08):
                d.box(p["gunmetal"], (sx, sy, mx.z + 0.008), (0.10, 0.10, 0.024), bevel=0.003)

    elif key == "foundry_conveyor_strip":
        # Drive motor housing + side guide rails + floor anchors
        for sy in (mn.y + 0.04, mx.y - 0.04):
            d.box(p["gunmetal"], (cx, sy, mx.z + 0.04), (sz.x * 0.96, 0.06, 0.08), bevel=0.004)
        d.cyl(p["darksteel"], (mx.x + 0.08, cy, 0.10), 0.085, 0.24, segs=12, rot=(math.pi * 0.5, 0, 0))

    elif key == "bollard_cluster":
        add_base_anchors(d, mn, mx, inset=0.08, pad_h=0.04, pad_w=0.12)
        for sx in (-0.42, 0.0, 0.42):
            d.cyl(p["steel"], (cx + sx, cy, mx.z - 0.10), 0.092, 0.036, segs=12)

    elif key == "harbor_cargo_bollard":
        add_base_anchors(d, mn, mx, inset=0.08, pad_h=0.05, pad_w=0.14)
        # Wrapped mooring rope coils around bollard neck
        for zz in (0.34, 0.40, 0.46):
            d.cyl(p["wood_dk"], (cx, cy, zz), 0.18, 0.048, segs=16)

    elif key == "harbor_buoy_beacon":
        # Weighted iron collar ring + protective lantern cage above beacon
        d.cyl(p["darksteel"], (cx, cy, 0.08), sz.x * 0.46, 0.14, segs=16)
        for i in range(4):
            a = i * math.pi * 0.5
            d.rod(p["darksteel"], (cx + math.cos(a) * 0.16, cy + math.sin(a) * 0.16, mx.z - 0.26),
                  (cx + math.cos(a) * 0.12, cy + math.sin(a) * 0.12, mx.z + 0.04), 0.012, segs=6)

    elif key in ("mine_field_sign", "toxic_warning_sign"):
        # Bolted steel footing plate + angled rear support strut + U-clamp brackets
        d.box(p["darksteel"], (cx, cy, 0.025), (0.34, 0.34, 0.05), bevel=0.005)
        d.rod(p["gunmetal"], (cx, mn.y + 0.06, 0.04), (cx, cy, mx.z * 0.58), 0.014, segs=6)
        d.box(p["steel"], (cx, cy, mx.z * 0.78), (0.09, 0.06, 0.04), bevel=0.002)

    elif key == "concrete_planter_box":
        # Corner steel cap angle guards, drainage scuppers & drip irrigation elbow pipe
        add_corner_angles(d, mn, mx, 0.02, 0.56, thick=0.026, arm=0.09, mat=p["gunmetal"])
        for sx in (-0.52, 0.52):
            d.box(p["recess"], (cx + sx, mn.y - 0.004, 0.10), (0.08, 0.018, 0.05), bevel=0.002)
        d.rod(p["copper"], (mx.x + 0.02, cy, 0.0), (mx.x + 0.02, cy, 0.42), 0.018, segs=8)


# ---------------------------------------------------------------------------
# Batch Runner (ALL 123 GLBs!) & Preview Contact Sheets
# ---------------------------------------------------------------------------

def run_all_props():
    files = []
    for root, _, fns in os.walk(SRC_PRE_DIR):
        for fn in sorted(fns):
            if fn.lower().endswith(".glb"):
                rel = os.path.relpath(os.path.join(root, fn), SRC_PRE_DIR).replace("\\", "/")
                files.append(rel)

    upgraded_intact = 0
    upgraded_variants = 0
    grounded_fixed = 0
    detail_meshes = 0
    intact_rels = []

    for rel in files:
        src_p = os.path.join(SRC_PRE_DIR, rel)
        dst_p = os.path.join(DST_DIR, rel)
        os.makedirs(os.path.dirname(dst_p), exist_ok=True)
        key = os.path.splitext(os.path.basename(rel))[0]
        is_variant = key.endswith("_cracked") or key.endswith("_rubble")

        clear_scene()
        bpy.ops.import_scene.gltf(filepath=src_p)
        dz = ground_scene_to_z0()
        if abs(dz) > 0.05:
            grounded_fixed += 1
        tune_prop_materials()

        if not is_variant:
            mn, mx, sz = get_bounds()
            pal = make_palette()
            d = PropDetailer(key, pal)
            apply_bespoke_prop_detail(key, d, mn, mx, sz)
            detail_meshes += d.finalize()
            upgraded_intact += 1
            intact_rels.append(rel)
        else:
            upgraded_variants += 1

        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.export_scene.gltf(
            filepath=dst_p,
            export_format='GLB',
            use_selection=True,
            export_yup=True,
            export_apply=False,
            export_texcoords=True,
            export_normals=True,
            export_materials='EXPORT',
            export_image_format='AUTO',
        )

    return {
        "total_glbs": len(files),
        "intact_remastered": upgraded_intact,
        "variants_grounded_tuned": upgraded_variants,
        "floating_fixed": grounded_fixed,
        "detail_groups_added": detail_meshes,
        "intact_list": intact_rels,
    }


def render_sheet(rels, out_path, cols=4):
    """Renders grid contact sheet auto-framing each prop cleanly."""
    cw, ch = 420, 340
    rows = math.ceil(len(rels) / cols)
    canvas = np.full((rows * ch, cols * cw, 4), 0.72, dtype=np.float32)
    canvas[:, :, 3] = 1.0

    for idx, rel in enumerate(rels):
        clear_scene()
        bpy.ops.import_scene.gltf(filepath=os.path.join(DST_DIR, rel))
        # Hide -colonly helper boxes from preview renders
        for o in bpy.data.objects:
            if o.name.lower().endswith("-colonly"):
                o.hide_render = True
        mn, mx, sz = get_bounds()
        ctr = (mn + mx) * 0.5
        span = max(sz.x, sz.y, sz.z, 0.8)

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
        fill_d.energy = 80.0 * max(1.0, span * 0.5)
        fill_d.size = span * 2.5
        fill_o = bpy.data.objects.new("Fill", fill_d)
        fill_o.location = ctr + Vector((-span * 1.4, -span * 1.2, span * 1.5))
        fill_o.rotation_euler = (ctr - fill_o.location).to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(fill_o)

        cd = bpy.data.cameras.new("Cam")
        cd.lens = 45.0
        co = bpy.data.objects.new("Cam", cd)
        dist = span * 2.15
        co.location = ctr + Vector((dist * 0.82, -dist * 0.88, dist * 0.58))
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
        tmp = os.path.join(PREV_DIR, f"_pr_tmp_{idx}.png")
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

    out_img = bpy.data.images.new("_pr_sheet", width=cols * cw, height=rows * ch, alpha=True)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_path
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    return out_path


def render_all_sheets(intact_list):
    paths = []
    chunk = 12
    for i in range(0, len(intact_list), chunk):
        sub = intact_list[i:i + chunk]
        p = os.path.join(PREV_DIR, f"remaster_props_{i // chunk + 1}.png")
        paths.append(render_sheet(sub, p, cols=4))
    return paths
