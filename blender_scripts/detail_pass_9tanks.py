"""
Bespoke 3D Military Detail & Desaturation Pass for the 9 Non-Artillery Tanks.
Brings cowboy, pyro, slugger, ninja, spectre, boomer, atomic, toxic, and burster
up to Artillery's layered 3D mechanical depth while keeping every tank's unique
silhouette, signature props, emissives, decals, and Hull/Turret/Barrel/Muzzle
node hierarchies 100% intact.

Run inside Blender 5.3 via MCP:
  import detail_pass_9tanks as dp
  dp.run_all()
  dp.render_contact_sheets()
"""

import tempfile
import os
import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

try:
    import numpy as np
    HAS_NP = True
except Exception:
    HAS_NP = False

TANKS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'godot_project', 'assets', 'tanks')
PREV_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'previews')
os.makedirs(PREV_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Scene & Material Helpers
# ---------------------------------------------------------------------------

def clear_scene():
    for col in (bpy.data.objects, bpy.data.meshes, bpy.data.materials,
                bpy.data.images, bpy.data.lights, bpy.data.cameras):
        for item in list(col):
            col.remove(item, do_unlink=True)


def _desat_rgb(rgb, sat_mult, val_mult, tint=None, tint_amt=0.0):
    # Luminance-preserving desaturation + value darkening + optional olive/drab tint
    r, g, b = rgb[0], rgb[1], rgb[2]
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    r = lum + (r - lum) * sat_mult
    g = lum + (g - lum) * sat_mult
    b = lum + (b - lum) * sat_mult
    r *= val_mult
    g *= val_mult
    b *= val_mult
    if tint is not None and tint_amt > 0.0:
        r = r * (1.0 - tint_amt) + tint[0] * tint_amt
        g = g * (1.0 - tint_amt) + tint[1] * tint_amt
        b = b * (1.0 - tint_amt) + tint[2] * tint_amt
    return (max(0.0, min(1.0, r)), max(0.0, min(1.0, g)), max(0.0, min(1.0, b)))


def _desat_image(img, sat_mult, val_mult, tint=None, tint_amt=0.0):
    if img is None or img.size[0] == 0 or img.size[1] == 0:
        return
    # Avoid touching on-disk external files; work on packed copy in memory
    n = img.size[0] * img.size[1] * 4
    if HAS_NP:
        arr = np.empty(n, dtype=np.float32)
        img.pixels.foreach_get(arr)
        rgba = arr.reshape((-1, 4))
        rgb = rgba[:, :3]
        lum = (0.2126 * rgb[:, 0] + 0.7152 * rgb[:, 1] + 0.0722 * rgb[:, 2])[:, None]
        rgb = lum + (rgb - lum) * sat_mult
        rgb *= val_mult
        if tint is not None and tint_amt > 0.0:
            tv = np.array(tint, dtype=np.float32)[None, :]
            rgb = rgb * (1.0 - tint_amt) + tv * tint_amt
        rgba[:, :3] = np.clip(rgb, 0.0, 1.0)
        img.pixels.foreach_set(rgba.ravel())
    else:
        px = list(img.pixels)
        for i in range(0, len(px), 4):
            r, g, b = _desat_rgb((px[i], px[i+1], px[i+2]), sat_mult, val_mult, tint, tint_amt)
            px[i], px[i+1], px[i+2] = r, g, b
        img.pixels.foreach_set(px)
    img.update()
    try:
        img.pack()
    except Exception:
        pass


def tune_tank_materials(tank_name, overrides):
    """
    overrides: list of (substring, sat_mult, val_mult, tint_rgb_or_None, tint_amt, min_rough)
    Skips emissive/glow/lamp/glass/flame/acid/decal/trefoil/chevron/hazard materials.
    """
    seen_imgs = set()
    for mat in bpy.data.materials:
        ml = mat.name.lower()
        if any(k in ml for k in ("emiss", "glow", "lamp", "glass", "flame",
                                 "acid", "trefoil", "chev", "hazard", "aura",
                                 "coreblue", "creamtip")):
            continue
        if not mat.use_nodes or not mat.node_tree:
            continue
        bsdf = None
        for n in mat.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                bsdf = n
                break
        if bsdf is None:
            continue
        rule = None
        for sub, sm, vm, tint, ta, mr in overrides:
            if sub in ml:
                rule = (sm, vm, tint, ta, mr)
                break
        if rule is None:
            continue
        sm, vm, tint, ta, mr = rule
        bc_inp = bsdf.inputs.get("Base Color")
        if bc_inp is not None:
            if bc_inp.is_linked:
                src = bc_inp.links[0].from_node
                if src.type == 'TEX_IMAGE' and src.image is not None:
                    if src.image.name not in seen_imgs:
                        seen_imgs.add(src.image.name)
                        # Make a clean copy name so nothing links oddly
                        _desat_image(src.image, sm, vm, tint, ta)
            else:
                v = bc_inp.default_value
                nr, ng, nb = _desat_rgb((v[0], v[1], v[2]), sm, vm, tint, ta)
                bc_inp.default_value = (nr, ng, nb, v[3])
        r_inp = bsdf.inputs.get("Roughness")
        if r_inp is not None and not r_inp.is_linked and mr is not None:
            r_inp.default_value = max(r_inp.default_value, mr)
        sp_inp = bsdf.inputs.get("Specular IOR Level")
        if sp_inp is not None:
            met = bsdf.inputs["Metallic"].default_value if "Metallic" in bsdf.inputs else 0.0
            if met < 0.45:
                sp_inp.default_value = min(sp_inp.default_value, 0.24)


def make_mat(name, color, metallic=0.1, roughness=0.68, emission=None, emission_str=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.28 if metallic < 0.5 else 0.50
    if emission is not None and emission_str > 0.0:
        bsdf.inputs["Emission Color"].default_value = (emission[0], emission[1], emission[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_str
    return mat


def make_detail_palette():
    return {
        "gunmetal": make_mat("Mat_Det_Gunmetal", (0.11, 0.115, 0.125), 0.78, 0.42),
        "darksteel": make_mat("Mat_Det_DarkSteel", (0.065, 0.068, 0.075), 0.72, 0.48),
        "steel": make_mat("Mat_Det_Steel", (0.28, 0.29, 0.30), 0.85, 0.34),
        "chrome": make_mat("Mat_Det_Chrome", (0.56, 0.58, 0.60), 0.96, 0.18),
        "olive": make_mat("Mat_Det_OliveDrab", (0.18, 0.20, 0.13), 0.08, 0.74),
        "olive_dk": make_mat("Mat_Det_OliveDark", (0.12, 0.135, 0.09), 0.12, 0.72),
        "rubber": make_mat("Mat_Det_Rubber", (0.042, 0.042, 0.045), 0.0, 0.90),
        "canvas": make_mat("Mat_Det_Canvas", (0.31, 0.27, 0.20), 0.0, 0.92),
        "brass": make_mat("Mat_Det_Brass", (0.52, 0.39, 0.16), 0.86, 0.36),
        "copper": make_mat("Mat_Det_Copper", (0.40, 0.22, 0.12), 0.80, 0.40),
        "leather": make_mat("Mat_Det_Leather", (0.15, 0.085, 0.048), 0.0, 0.78),
        "optic": make_mat("Mat_Det_OpticGlass", (0.04, 0.12, 0.16), 0.22, 0.10),
        "recess": make_mat("Mat_Det_Recess", (0.025, 0.025, 0.028), 0.20, 0.86),
        "cable": make_mat("Mat_Det_Cable", (0.10, 0.098, 0.095), 0.68, 0.58),
        "red_cap": make_mat("Mat_Det_RedCap", (0.42, 0.08, 0.06), 0.08, 0.56),
        "ochre": make_mat("Mat_Det_HazardOchre", (0.54, 0.39, 0.09), 0.10, 0.66),
        "dial": make_mat("Mat_Det_GaugeDial", (0.76, 0.73, 0.64), 0.0, 0.45),
        "slate": make_mat("Mat_Det_SlateArmor", (0.20, 0.22, 0.25), 0.30, 0.66),
        "sand": make_mat("Mat_Det_Sand", (0.38, 0.31, 0.21), 0.0, 0.84),
        "rust": make_mat("Mat_Det_RustSteel", (0.26, 0.12, 0.08), 0.35, 0.76),
    }


# ---------------------------------------------------------------------------
# Geometry Builder (batch-friendly, world-space -> exact parent inverse!)
# ---------------------------------------------------------------------------

class TankDetailer:
    def __init__(self, tank_name, pal):
        self.tank_name = tank_name
        self.pal = pal
        self.parent_map = {}
        for o in bpy.data.objects:
            if o.type == 'EMPTY':
                self.parent_map[o.name] = o
        self.added = 0
        self._batches = {}  # (parent_name, mat_name) -> bmesh

    def _bm(self, parent_name, mat):
        key = (parent_name, mat.name)
        if key not in self._batches:
            self._batches[key] = (bmesh.new(), mat, parent_name)
        return self._batches[key][0]

    def _xform(self, bm, geom, loc, rot=(0.0, 0.0, 0.0)):
        verts = [g for g in geom if isinstance(g, bmesh.types.BMVert)]
        if rot[0] or rot[1] or rot[2]:
            rm = Euler(rot, 'XYZ').to_matrix().to_4x4()
            bmesh.ops.transform(bm, matrix=rm, verts=verts)
        bmesh.ops.translate(bm, vec=Vector(loc), verts=verts)

    def box(self, parent, mat, loc, size, rot=(0.0, 0.0, 0.0), bevel=0.0):
        bm = self._bm(parent, mat)
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res["verts"]
        bmesh.ops.scale(bm, vec=Vector(size), verts=verts)
        if bevel > 0.0:
            edges = list({e for v in verts for e in v.link_edges})
            eff = min(bevel, min(size) * 0.22)
            if eff >= 0.0025:
                bmesh.ops.bevel(bm, geom=edges, offset=eff, segments=1,
                                affect='EDGES', clamp_overlap=True, profile=0.5)
                # collect all verts created from bevel near origin
                verts = list({v for v in bm.verts if v not in self._prev_verts})
        if rot[0] or rot[1] or rot[2]:
            rm = Euler(rot, 'XYZ').to_matrix().to_4x4()
            bmesh.ops.transform(bm, matrix=rm, verts=verts)
        bmesh.ops.translate(bm, vec=Vector(loc), verts=verts)

    def box_safe(self, parent, mat, loc, size, rot=(0.0, 0.0, 0.0), bevel=0.006):
        # Create isolated mini bmesh so bevel never touches prior geometry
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
        self._merge(parent, mat, tmp)
        tmp.free()

    def cyl(self, parent, mat, loc, radius, depth, segs=12, rot=(0.0, 0.0, 0.0),
            r2=None, cap=True):
        tmp = bmesh.new()
        rad2 = radius if r2 is None else r2
        bmesh.ops.create_cone(tmp, cap_ends=cap, cap_tris=False, segments=segs,
                              radius1=radius, radius2=rad2, depth=depth)
        if rot[0] or rot[1] or rot[2]:
            bmesh.ops.transform(tmp, matrix=Euler(rot, 'XYZ').to_matrix().to_4x4(), verts=tmp.verts)
        bmesh.ops.translate(tmp, vec=Vector(loc), verts=tmp.verts)
        self._merge(parent, mat, tmp)
        tmp.free()

    def rod_between(self, parent, mat, p1, p2, radius, segs=10):
        v1 = Vector(p1)
        v2 = Vector(p2)
        dv = v2 - v1
        length = dv.length
        if length < 0.002:
            return
        mid = (v1 + v2) * 0.5
        quat = Vector((0.0, 0.0, 1.0)).rotation_difference(dv.normalized())
        tmp = bmesh.new()
        bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=segs,
                              radius1=radius, radius2=radius, depth=length)
        bmesh.ops.transform(tmp, matrix=quat.to_matrix().to_4x4(), verts=tmp.verts)
        bmesh.ops.translate(tmp, vec=mid, verts=tmp.verts)
        self._merge(parent, mat, tmp)
        tmp.free()

    def tube_path(self, parent, mat, pts, radius, segs=8):
        for i in range(len(pts) - 1):
            self.rod_between(parent, mat, pts[i], pts[i+1], radius, segs=segs)
        for i in range(1, len(pts) - 1):
            tmp = bmesh.new()
            bmesh.ops.create_icosphere(tmp, subdivisions=1, radius=radius * 1.04)
            bmesh.ops.translate(tmp, vec=Vector(pts[i]), verts=tmp.verts)
            self._merge(parent, mat, tmp)
            tmp.free()

    def _merge(self, parent, mat, src_bm):
        dst = self._bm(parent, mat)
        vmap = {}
        for v in src_bm.verts:
            vmap[v.index] = dst.verts.new(v.co)
        for f in src_bm.faces:
            try:
                dst.faces.new([vmap[v.index] for v in f.verts])
            except ValueError:
                pass

    def finalize(self):
        bpy.ops.object.select_all(action='DESELECT')
        for (parent_name, mat_name), (bm, mat, _) in self._batches.items():
            if len(bm.verts) == 0:
                bm.free()
                continue
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            mesh = bpy.data.meshes.new(f"Det_{self.tank_name}_{parent_name}_{mat_name}")
            bm.to_mesh(mesh)
            bm.free()
            for p in mesh.polygons:
                p.use_smooth = True
            obj = bpy.data.objects.new(mesh.name, mesh)
            bpy.context.collection.objects.link(obj)
            obj.data.materials.append(mat)

            # Parent cleanly preserving world position!
            parent = self.parent_map.get(parent_name) or self.parent_map.get("Hull")
            if parent is not None:
                obj.parent = parent
                obj.matrix_parent_inverse = parent.matrix_world.inverted()

            # Clean EdgeSplit at 42 deg so cylinders are silky and flat armor is crisp
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            es = obj.modifiers.new("_DetSplit", type='EDGE_SPLIT')
            es.use_edge_angle = True
            es.split_angle = math.radians(42.0)
            try:
                bpy.ops.object.modifier_apply(modifier=es.name)
            except Exception:
                pass
            self.added += 1
        self._batches.clear()


# ---------------------------------------------------------------------------
# Reusable Military Hardware Sub-Assemblies
# ---------------------------------------------------------------------------

def add_smoke_bank(d, parent, anchor, side=1, yaw=0.0, pitch=0.52, tubes=3, tube_r=0.030):
    """Angled military smoke grenade discharger bank (like Artillery's!)."""
    ax, ay, az = anchor
    d.box_safe(parent, d.pal["gunmetal"], (ax, ay, az), (0.06, 0.14, 0.10),
               rot=(0.0, 0.0, yaw), bevel=0.005)
    # fan of angled launcher tubes
    for i in range(tubes):
        off_y = (i - (tubes - 1) * 0.5) * (tube_r * 2.15)
        ang_yaw = yaw + side * (-0.28 + i * 0.14)
        ang_p = pitch + (i % 2) * 0.12
        dir_v = Vector((math.sin(ang_yaw) * math.cos(ang_p) * side * 0.35 + side * 0.18,
                        math.cos(ang_yaw) * math.cos(ang_p),
                        math.sin(ang_p))).normalized()
        p1 = Vector((ax, ay + off_y, az + 0.015))
        p2 = p1 + dir_v * 0.175
        d.rod_between(parent, d.pal["olive_dk"], p1, p2, tube_r, segs=10)
        cap = p2 + dir_v * 0.012
        d.rod_between(parent, d.pal["rubber"], p2, cap, tube_r * 0.90, segs=10)


def add_brush_guard(d, parent, x, y, z, w=0.14, h=0.12, depth=0.14):
    """Bent steel cage protecting a tank headlight."""
    t = 0.011
    m = d.pal["darksteel"]
    hw = w * 0.5
    # top hoop
    d.tube_path(parent, m, [
        (x - hw, y - depth * 0.35, z - h * 0.45),
        (x - hw, y - depth * 0.35, z + h * 0.55),
        (x - hw, y + depth * 0.55, z + h * 0.55),
        (x + hw, y + depth * 0.55, z + h * 0.55),
        (x + hw, y - depth * 0.35, z + h * 0.55),
        (x + hw, y - depth * 0.35, z - h * 0.45),
    ], t, segs=6)
    # horizontal front bar
    d.rod_between(parent, m, (x - hw, y + depth * 0.55, z + 0.01),
                  (x + hw, y + depth * 0.55, z + 0.01), t * 0.85, segs=6)


def add_tow_cable_front(d, parent, y, z, half_w=0.50, droop=-0.06, rad=0.016):
    """Draped armored steel recovery cable + end eyes on glacis/front."""
    pts = [
        (-half_w, y, z),
        (-half_w * 0.55, y + 0.028, z + droop * 0.65),
        (0.0, y + 0.036, z + droop),
        (half_w * 0.55, y + 0.028, z + droop * 0.65),
        (half_w, y, z),
    ]
    d.tube_path(parent, d.pal["cable"], pts, rad, segs=8)
    for sx in (-1, 1):
        d.cyl(parent, d.pal["gunmetal"], (sx * half_w, y + 0.015, z), 0.034, 0.028,
              segs=10, rot=(0.0, math.pi * 0.5, 0.0))


def add_tow_cable_side(d, parent, side, x, y0, y1, z, rad=0.014):
    """Braided recovery cable looped along hull flank."""
    pts = [
        (x, y0, z),
        (x + side * 0.018, y0 * 0.6 + y1 * 0.4, z + 0.02),
        (x + side * 0.022, (y0 + y1) * 0.5, z + 0.025),
        (x + side * 0.018, y0 * 0.4 + y1 * 0.6, z + 0.02),
        (x, y1, z),
    ]
    d.tube_path(parent, d.pal["cable"], pts, rad, segs=7)
    for yy in (y0, y1):
        d.box_safe(parent, d.pal["gunmetal"], (x + side * 0.008, yy, z), (0.03, 0.055, 0.055), bevel=0.004)


def add_jerry_can(d, parent, loc, rot_z=0.0, mat=None):
    """Classic military stamped steel fuel/water can with X-rib & top handle."""
    m = mat if mat is not None else d.pal["olive"]
    x, y, z = loc
    d.box_safe(parent, m, (x, y, z), (0.11, 0.19, 0.24), rot=(0, 0, rot_z), bevel=0.008)
    # handle bar on top
    dx = -math.sin(rot_z) * 0.055
    dy = math.cos(rot_z) * 0.055
    d.rod_between(parent, m, (x - dx, y - dy, z + 0.132), (x + dx, y + dy, z + 0.132), 0.010, segs=6)
    # spout cap
    d.cyl(parent, d.pal["brass"], (x + dx * 0.7, y + dy * 0.7, z + 0.135), 0.017, 0.028, segs=8)
    # side strap
    d.box_safe(parent, d.pal["darksteel"], (x, y, z), (0.118, 0.022, 0.248), rot=(0, 0, rot_z), bevel=0.002)


def add_canvas_roll(d, parent, loc, length=0.46, radius=0.075, rot=(0.0, math.pi * 0.5, 0.0)):
    """Strapped military canvas tarp bedroll."""
    d.cyl(parent, d.pal["canvas"], loc, radius, length, segs=12, rot=rot)
    x, y, z = loc
    for off in (-length * 0.30, length * 0.30):
        # Straps oriented for X-aligned roll (default)
        d.cyl(parent, d.pal["leather"], (x + off, y, z), radius * 1.08, 0.026, segs=12, rot=rot)


def add_periscope_strip(d, parent, x, y, z, count=3, spacing=0.11, yaw=0.0):
    """Armored driver/commander vision periscope housings with dark optic glass."""
    for i in range(count):
        ox = (i - (count - 1) * 0.5) * spacing
        px = x + ox * math.cos(yaw)
        py = y + ox * math.sin(yaw)
        d.box_safe(parent, d.pal["gunmetal"], (px, py, z), (0.082, 0.075, 0.048),
                   rot=(0, 0, yaw), bevel=0.005)
        d.box_safe(parent, d.pal["optic"], (px, py + 0.036, z + 0.002), (0.058, 0.012, 0.026),
                   rot=(0, 0, yaw), bevel=0.001)


def add_grab_handle(d, parent, p1, p2, height=0.038, rad=0.009, normal=(0, 0, 1)):
    """Bent steel crew grab rail."""
    n = Vector(normal).normalized() * height
    a = Vector(p1)
    b = Vector(p2)
    d.tube_path(parent, d.pal["gunmetal"], [a, a + n, b + n, b], rad, segs=6)


def add_spare_tracks(d, parent, x, y, z, count=4, link_w=0.14, axis='X', rot=(0, 0, 0)):
    """Row of bolted spare track links with grouser ridges."""
    m_tr = d.pal["rubber"]
    m_bar = d.pal["gunmetal"]
    for i in range(count):
        off = (i - (count - 1) * 0.5) * (link_w * 0.72)
        if axis == 'X':
            lx, ly, lz = x + off, y, z
            sz = (link_w * 0.62, 0.038, 0.11)
        else:
            lx, ly, lz = x, y + off, z
            sz = (0.038, link_w * 0.62, 0.11)
        d.box_safe(parent, m_tr, (lx, ly, lz), sz, rot=rot, bevel=0.004)
        d.box_safe(parent, m_bar, (lx, ly, lz + 0.008),
                   (sz[0] * 1.04, sz[1] * 1.04, 0.022), rot=rot, bevel=0.002)


def add_bustle_rack(d, parent, y_front, y_back, half_w, z_bot, z_top, mat=None):
    """Welded steel mesh rear turret bustle stowage basket."""
    m = mat if mat is not None else d.pal["darksteel"]
    t = 0.012
    # Bottom frame + slats
    d.rod_between(parent, m, (-half_w, y_front, z_bot), (-half_w, y_back, z_bot), t, segs=6)
    d.rod_between(parent, m, (half_w, y_front, z_bot), (half_w, y_back, z_bot), t, segs=6)
    d.rod_between(parent, m, (-half_w, y_back, z_bot), (half_w, y_back, z_bot), t, segs=6)
    for k in range(3):
        yy = y_front + (y_back - y_front) * (k + 1) / 3.5
        d.rod_between(parent, m, (-half_w, yy, z_bot), (half_w, yy, z_bot), t * 0.7, segs=6)
    # Top rail
    d.rod_between(parent, m, (-half_w, y_front, z_top), (-half_w, y_back, z_top), t, segs=6)
    d.rod_between(parent, m, (half_w, y_front, z_top), (half_w, y_back, z_top), t, segs=6)
    d.rod_between(parent, m, (-half_w, y_back, z_top), (half_w, y_back, z_top), t, segs=6)
    # Vertical cage posts
    for sx in (-1, 1):
        d.rod_between(parent, m, (sx * half_w, y_back, z_bot), (sx * half_w, y_back, z_top), t, segs=6)
        ym = (y_front + y_back) * 0.5
        d.rod_between(parent, m, (sx * half_w, ym, z_bot), (sx * half_w, ym, z_top), t * 0.85, segs=6)
    for fx in (-0.5, 0.0, 0.5):
        d.rod_between(parent, m, (fx * half_w, y_back, z_bot), (fx * half_w, y_back, z_top), t * 0.75, segs=6)


def add_skirt_applique_plates(d, parent, x_side, side, y0, y1, z_mid, h=0.22, count=5, mat=None):
    """Segmented bolted armored side-skirt plates with recessed gap seams & bolt heads."""
    m = mat if mat is not None else d.pal["gunmetal"]
    span = (y1 - y0) / count
    for i in range(count):
        yc = y0 + (i + 0.5) * span
        d.box_safe(parent, m, (x_side, yc, z_mid), (0.032, span * 0.88, h), bevel=0.005)
        # corner hinge/bolt caps
        for dy in (-span * 0.32, span * 0.32):
            for dz in (-h * 0.30, h * 0.30):
                d.box_safe(parent, d.pal["steel"], (x_side + side * 0.018, yc + dy, z_mid + dz),
                           (0.012, 0.018, 0.018), bevel=0.002)


def add_hydraulic_piston(d, parent, p_base, p_tip, r_outer=0.036, r_inner=0.022):
    """Two-stage realistic hydraulic cylinder (outer sleeve + bright chrome rod + clevis)."""
    vb = Vector(p_base)
    vt = Vector(p_tip)
    mid = vb.lerp(vt, 0.58)
    d.rod_between(parent, d.pal["gunmetal"], vb, mid, r_outer, segs=12)
    d.rod_between(parent, d.pal["brass"], mid.lerp(vb, 0.06), mid, r_outer * 1.12, segs=12)
    d.rod_between(parent, d.pal["chrome"], mid, vt, r_inner, segs=10)
    # end clevis pins
    d.cyl(parent, d.pal["darksteel"], vb, r_outer * 0.95, r_outer * 2.1, segs=10, rot=(0, math.pi * 0.5, 0))
    d.cyl(parent, d.pal["darksteel"], vt, r_inner * 1.45, r_outer * 1.9, segs=10, rot=(0, math.pi * 0.5, 0))


def add_era_bricks(d, parent, anchor_list, size, mat=None, rot=(0, 0, 0)):
    """Cluster of angled Explosive Reactive Armor bricks with bolt studs."""
    m = mat if mat is not None else d.pal["olive_dk"]
    for loc in anchor_list:
        d.box_safe(parent, m, loc, size, rot=rot, bevel=0.006)
        d.box_safe(parent, d.pal["steel"], (loc[0], loc[1], loc[2]),
                   (size[0] * 0.25, size[1] * 0.25, size[2] * 1.06), rot=rot, bevel=0.002)


def add_ammo_box(d, parent, loc, size=(0.18, 0.28, 0.14), rot=(0, 0, 0), mat=None):
    """Stamped military ammo can with hinged lid overhang and latch."""
    m = mat if mat is not None else d.pal["olive_dk"]
    d.box_safe(parent, m, loc, size, rot=rot, bevel=0.006)
    d.box_safe(parent, d.pal["gunmetal"], (loc[0], loc[1], loc[2] + size[2] * 0.44),
               (size[0] * 1.06, size[1] * 1.06, size[2] * 0.18), rot=rot, bevel=0.004)


def add_barrel_thermal_wrap(d, parent, y0, y1, z_c, rad, mat_main=None, bands=3):
    """Ribbed barrel thermal sleeve / fume extractor bands."""
    mm = mat_main if mat_main is not None else d.pal["gunmetal"]
    yc = (y0 + y1) * 0.5
    d.cyl(parent, mm, (0.0, yc, z_c), rad, y1 - y0, segs=16, rot=(math.pi * 0.5, 0, 0))
    for i in range(bands):
        yy = y0 + (y1 - y0) * (i + 0.5) / bands
        d.cyl(parent, d.pal["darksteel"], (0.0, yy, z_c), rad * 1.09, 0.024,
              segs=16, rot=(math.pi * 0.5, 0, 0))


# ---------------------------------------------------------------------------
# Per-Tank Bespoke Military Detail Builds
# ---------------------------------------------------------------------------

def detail_cowboy(pal):
    tune_tank_materials("cowboy", [
        ("cowboy_brown", 0.80, 0.86, (0.34, 0.27, 0.18), 0.12, 0.68),
        ("cowboy_darkbrown", 0.82, 0.84, None, 0.0, 0.72),
        ("cowboy_tan", 0.80, 0.88, None, 0.0, 0.72),
        ("cowboy_red", 0.72, 0.78, (0.32, 0.12, 0.09), 0.18, 0.76),
        ("cowboy_hat", 0.82, 0.86, None, 0.0, 0.80),
        ("cowboy_steel", 0.85, 0.90, None, 0.0, 0.36),
        ("cowboy_gunmetal", 0.85, 0.88, None, 0.0, 0.38),
    ])
    d = TankDetailer("cowboy", pal)

    # HULL: headlight cages, tow cable, periscopes, spare tracks, saddlebags, exhaust shields
    for s in (-1, 1):
        add_brush_guard(d, "Hull", s * 0.82, 1.18, 0.88, w=0.14, h=0.12, depth=0.14)
        add_skirt_applique_plates(d, "Hull", s * 1.045, s, -0.96, 0.96, 0.63, h=0.18, count=5, mat=pal["slate"])
        # Saddlebags strapped on mid-rear fenders
        d.box_safe("Hull", pal["leather"], (s * 0.86, -0.35, 0.89), (0.20, 0.34, 0.15), bevel=0.012)
        d.box_safe("Hull", pal["leather"], (s * 0.86, -0.35, 0.955), (0.21, 0.35, 0.04), bevel=0.008)
        for dy in (-0.09, 0.09):
            d.box_safe("Hull", pal["brass"], (s * 0.97, -0.35 + dy, 0.90), (0.018, 0.032, 0.044), bevel=0.002)
        # Rear vertical exhaust stack heat-shield cages
        d.cyl("Hull", pal["brass"], (s * 0.44, -1.32, 0.94), 0.048, 0.28, segs=12)
        d.cyl("Hull", pal["darksteel"], (s * 0.44, -1.32, 1.09), 0.052, 0.04, segs=12)
        for ang in range(4):
            a = ang * math.pi * 0.5 + 0.4
            ox = math.cos(a) * 0.062
            oy = math.sin(a) * 0.062
            d.rod_between("Hull", pal["gunmetal"], (s * 0.44 + ox, -1.32 + oy, 0.82),
                          (s * 0.44 + ox, -1.32 + oy, 1.04), 0.007, segs=6)
        add_tow_cable_side(d, "Hull", s, s * 0.98, 0.18, 0.82, 0.84, rad=0.014)
        add_grab_handle(d, "Hull", (s * 0.52, -0.92, 0.86), (s * 0.52, -1.18, 0.86), height=0.036)

    # Pioneer shovel on left fender
    d.rod_between("Hull", pal["leather"], (-0.74, 0.25, 0.845), (-0.74, 0.88, 0.845), 0.014, segs=8)
    d.box_safe("Hull", pal["gunmetal"], (-0.74, 0.94, 0.845), (0.12, 0.16, 0.018), bevel=0.003)

    add_tow_cable_front(d, "Hull", 1.28, 0.52, half_w=0.46, droop=-0.05, rad=0.016)
    add_periscope_strip(d, "Hull", -0.22, 0.92, 0.865, count=2, spacing=0.14)
    add_spare_tracks(d, "Hull", 0.0, 1.30, 0.36, count=4, link_w=0.15, axis='X', rot=(-0.22, 0, 0))
    add_canvas_roll(d, "Hull", (0.0, -1.16, 0.92), length=0.58, radius=0.068)

    # TURRET: right-side pannier box + 6-round brass revolver bandolier, smoke bank, bustle rack below hat
    add_ammo_box(d, "Turret", (0.66, 0.06, 1.14), size=(0.18, 0.42, 0.22), mat=pal["leather"])
    # 6 brass giant revolver shell tubes strapped outside right cheek box
    for i in range(6):
        yy = -0.10 + i * 0.066
        d.cyl("Turret", pal["brass"], (0.765, yy, 1.14), 0.022, 0.15, segs=10)
        d.cyl("Turret", pal["copper"], (0.765, yy, 1.225), 0.019, 0.032, segs=10)
    d.box_safe("Turret", pal["darksteel"], (0.765, 0.065, 1.11), (0.024, 0.40, 0.026), bevel=0.003)
    # Smoke discharger bank on front-right cheek
    add_smoke_bank(d, "Turret", (0.58, 0.34, 1.18), side=1, yaw=-0.15, pitch=0.54, tubes=3)
    # Rear bustle cage cleanly below hat brim (Z=1.02..1.28)
    add_bustle_rack(d, "Turret", -0.94, -1.14, 0.36, 1.03, 1.24)
    add_jerry_can(d, "Turret", (-0.20, -1.04, 1.16), rot_z=math.pi * 0.5, mat=pal["olive"])
    add_jerry_can(d, "Turret", (0.20, -1.04, 1.16), rot_z=math.pi * 0.5, mat=pal["sand"])
    # Coiled antenna spring base
    d.cyl("Turret", pal["darksteel"], (0.48, -0.58, 1.44), 0.028, 0.09, segs=10)
    add_grab_handle(d, "Turret", (0.52, -0.45, 1.33), (0.52, -0.70, 1.33), height=0.035, normal=(1, 0, 0))

    # BARREL: stepped recoil jacket, ribbed fume extractor, front iron blade sight
    add_barrel_thermal_wrap(d, "Barrel", 1.14, 1.44, 1.14, rad=0.106, mat_main=pal["gunmetal"], bands=3)
    d.cyl("Barrel", pal["darksteel"], (0.0, 0.85, 1.14), 0.118, 0.24, segs=14, rot=(math.pi * 0.5, 0, 0))
    d.box_safe("Barrel", pal["brass"], (0.0, 1.88, 1.235), (0.022, 0.048, 0.055), bevel=0.002)

    d.finalize()
    return d.added


def detail_pyro(pal):
    tune_tank_materials("pyro", [
        ("pyro_orange", 0.72, 0.76, (0.34, 0.17, 0.09), 0.26, 0.68),
        ("pyro_fuelred", 0.74, 0.74, (0.28, 0.08, 0.06), 0.24, 0.64),
        ("pyro_paleyellow", 0.62, 0.74, (0.36, 0.28, 0.14), 0.30, 0.70),
        ("pyro_gold", 0.78, 0.80, None, 0.0, 0.38),
        ("pyro_pipeblue", 0.65, 0.78, (0.18, 0.20, 0.22), 0.30, 0.42),
        ("pyro_silver", 0.82, 0.86, None, 0.0, 0.34),
    ])
    d = TankDetailer("pyro", pal)

    # HULL: slat/applique skirt armor, brush guards, front bumper bar, driver visor, heat-exchangers
    for s in (-1, 1):
        add_brush_guard(d, "Hull", s * 0.84, 1.17, 0.88, w=0.14, h=0.12, depth=0.14)
        add_skirt_applique_plates(d, "Hull", s * 1.078, s, -0.96, 0.94, 0.64, h=0.22, count=5, mat=pal["gunmetal"])
        # Side fire-extinguisher bottle on front fender
        d.cyl("Hull", pal["red_cap"], (s * 0.86, 0.48, 0.875), 0.048, 0.24, segs=12, rot=(math.pi * 0.5, 0, 0))
        d.cyl("Hull", pal["brass"], (s * 0.86, 0.61, 0.875), 0.022, 0.04, segs=8, rot=(math.pi * 0.5, 0, 0))
        # Rear heat-exchanger muffler shield boxes
        d.box_safe("Hull", pal["gunmetal"], (s * 0.44, -1.27, 0.90), (0.28, 0.18, 0.16), bevel=0.008)
        for k in range(3):
            d.box_safe("Hull", pal["recess"], (s * 0.44, -1.365, 0.855 + k * 0.045),
                       (0.22, 0.014, 0.022), bevel=0.001)
        add_grab_handle(d, "Hull", (s * 0.52, -0.94, 0.86), (s * 0.52, -1.14, 0.86), height=0.036)

    # Front protective ramming bar + tow cable
    d.rod_between("Hull", pal["darksteel"], (-0.72, 1.36, 0.46), (0.72, 1.36, 0.46), 0.026, segs=10)
    for sx in (-0.52, 0.52):
        d.rod_between("Hull", pal["darksteel"], (sx, 1.24, 0.46), (sx, 1.36, 0.46), 0.022, segs=8)
    add_tow_cable_front(d, "Hull", 1.28, 0.60, half_w=0.46, droop=-0.05, rad=0.016)
    add_periscope_strip(d, "Hull", 0.0, 0.90, 0.865, count=3, spacing=0.13)
    # Spare track links on lower glacis
    add_spare_tracks(d, "Hull", 0.0, 1.31, 0.32, count=4, link_w=0.14, axis='X', rot=(-0.25, 0, 0))

    # TURRET: protective roll-cage bars around twin fuel drums, pressure valves/gauges, smoke banks, bustle
    for s in (-1, 1):
        cx = s * 0.66
        # Snug arched roll-cage hugging fuel drum contour (tilted -0.10 rad matching drum slope)
        for yy, z_off in ((-0.74, 0.024), (-0.22, -0.024)):
            cz = 1.32 + z_off
            arc_pts = []
            for k in range(9):
                ang = math.radians(-18 + k * 27)  # sweeps outer-side over top to inner-side
                px = cx + s * math.cos(ang) * 0.342
                pz = cz + math.sin(ang) * 0.342
                arc_pts.append((px, yy, pz))
            d.tube_path("Turret", pal["darksteel"], arc_pts, 0.015, segs=7)
        d.rod_between("Turret", pal["darksteel"], (cx, -0.74, 1.686), (cx, -0.22, 1.638), 0.015, segs=7)
        # Top pressure valve & brass gauge dial seated flush on drum top
        d.cyl("Turret", pal["brass"], (cx, -0.28, 1.645), 0.032, 0.055, segs=10)
        d.cyl("Turret", pal["gunmetal"], (cx, -0.28, 1.688), 0.044, 0.022, segs=12, rot=(math.pi * 0.5, 0, 0))
        d.cyl("Turret", pal["dial"], (cx, -0.268, 1.688), 0.034, 0.008, segs=12, rot=(math.pi * 0.5, 0, 0))
        # Braided steel clamps on fuel drum (angled to match drum pitch)
        for yy, z_off in ((-0.70, 0.020), (-0.26, -0.020)):
            d.cyl("Turret", pal["darksteel"], (cx, yy, 1.32 + z_off), 0.326, 0.032, segs=20,
                  rot=(math.pi * 0.5 - 0.10, 0, 0))
        # Smoke launcher tucked ahead of drum
        add_smoke_bank(d, "Turret", (s * 0.54, 0.30, 1.18), side=s, yaw=0.0, pitch=0.52, tubes=3)

    # Roof thermal optic pod + antenna base
    d.box_safe("Turret", pal["gunmetal"], (0.28, 0.20, 1.53), (0.14, 0.16, 0.11), bevel=0.006)
    d.box_safe("Turret", pal["optic"], (0.28, 0.28, 1.535), (0.09, 0.016, 0.06), bevel=0.001)
    d.cyl("Turret", pal["darksteel"], (-0.28, -0.45, 1.52), 0.028, 0.10, segs=10)
    d.rod_between("Turret", pal["darksteel"], (-0.28, -0.45, 1.56), (-0.28, -0.45, 2.08), 0.008, segs=6)
    # Rear manifold bustle rack
    add_bustle_rack(d, "Turret", -0.68, -0.92, 0.34, 0.96, 1.24)
    add_ammo_box(d, "Turret", (0.0, -0.80, 1.09), size=(0.36, 0.18, 0.18), mat=pal["gunmetal"])

    # BARREL: perforated heat-shield jacket around twin tubes + copper fuel feed lines
    d.box_safe("Barrel", pal["darksteel"], (0.0, 1.02, 1.26), (0.35, 0.56, 0.17), bevel=0.012)
    for dy in (-0.18, -0.06, 0.06, 0.18):
        for s in (-1, 1):
            d.box_safe("Barrel", pal["recess"], (s * 0.177, 1.02 + dy, 1.26),
                       (0.010, 0.06, 0.075), bevel=0.001)
    for s in (-1, 1):
        d.tube_path("Barrel", pal["copper"], [
            (s * 0.16, 0.56, 1.15),
            (s * 0.18, 0.85, 1.14),
            (s * 0.18, 1.32, 1.14),
            (s * 0.15, 1.48, 1.18),
        ], 0.016, segs=7)

    d.finalize()
    return d.added


def detail_slugger(pal):
    tune_tank_materials("slugger", [
        ("slugger_yellow", 0.72, 0.76, (0.36, 0.28, 0.10), 0.24, 0.68),
        ("slugger_steelblue", 0.78, 0.84, (0.16, 0.19, 0.22), 0.18, 0.66),
        ("slugger_plow", 0.82, 0.82, None, 0.0, 0.52),
        ("slugger_darksteel", 0.85, 0.88, None, 0.0, 0.42),
    ])
    d = TankDetailer("slugger", pal)

    # HULL: massive hydraulic pistons & steel gusset ribs behind dozer blade!
    for s in (-1, 1):
        add_hydraulic_piston(d, "Hull", (s * 0.52, 1.04, 0.72), (s * 0.70, 1.48, 0.44),
                             r_outer=0.048, r_inner=0.028)
        # Gusset ribs behind plow blade
        d.box_safe("Hull", pal["gunmetal"], (s * 0.96, 1.40, 0.44), (0.06, 0.22, 0.56),
                   rot=(0.18, 0, 0), bevel=0.006)
        add_brush_guard(d, "Hull", s * 0.84, 1.04, 0.92, w=0.14, h=0.12, depth=0.14)
        # Twin cylindrical dust air-filter canisters on rear fenders
        d.cyl("Hull", pal["olive_dk"], (s * 0.86, -0.78, 0.96), 0.088, 0.40, segs=14, rot=(math.pi * 0.5, 0, 0))
        for yy in (-0.90, -0.66):
            d.cyl("Hull", pal["darksteel"], (s * 0.86, yy, 0.96), 0.096, 0.026, segs=14, rot=(math.pi * 0.5, 0, 0))
        d.rod_between("Hull", pal["copper"], (s * 0.86, -0.98, 0.96), (s * 0.66, -1.04, 0.92), 0.028, segs=8)
        # Side skirt applique armor blocks
        add_skirt_applique_plates(d, "Hull", s * 1.08, s, -1.02, 0.92, 0.68, h=0.22, count=5, mat=pal["slate"])
        add_tow_cable_side(d, "Hull", s, s * 0.98, -0.45, 0.48, 0.90, rad=0.017)
        # Lifting lugs on corners
        d.cyl("Hull", pal["darksteel"], (s * 0.56, 1.06, 0.98), 0.036, 0.028, segs=10, rot=(0, math.pi * 0.5, 0))
        d.cyl("Hull", pal["darksteel"], (s * 0.56, -1.16, 0.98), 0.036, 0.028, segs=10, rot=(0, math.pi * 0.5, 0))

    # Central plow backup ribs
    for sx in (-0.34, 0.0, 0.34):
        d.box_safe("Hull", pal["gunmetal"], (sx, 1.40, 0.38), (0.055, 0.18, 0.52),
                   rot=(0.18, 0, 0), bevel=0.005)
    add_periscope_strip(d, "Hull", 0.0, 0.90, 0.975, count=3, spacing=0.14)
    add_spare_tracks(d, "Hull", 0.0, -1.29, 0.56, count=4, link_w=0.16, axis='X')
    add_canvas_roll(d, "Hull", (0.0, -1.10, 1.02), length=0.64, radius=0.072)

    # TURRET: heavy angled ERA applique bricks, twin smoke banks, rear bustle rack, roof optic/pintle rail
    for s in (-1, 1):
        add_era_bricks(d, "Turret", [
            (s * 0.655, -0.32, 1.32),
            (s * 0.655, -0.02, 1.32),
            (s * 0.655, 0.24, 1.32),
        ], (0.055, 0.24, 0.22), mat=pal["ochre"])
        add_smoke_bank(d, "Turret", (s * 0.58, 0.42, 1.30), side=s, yaw=0.0, pitch=0.48, tubes=3)
        add_grab_handle(d, "Turret", (s * 0.58, -0.45, 1.56), (s * 0.58, -0.10, 1.56), height=0.036)

    add_bustle_rack(d, "Turret", -0.72, -1.04, 0.48, 1.12, 1.48)
    add_jerry_can(d, "Turret", (-0.30, -0.88, 1.28), rot_z=math.pi * 0.5, mat=pal["olive"])
    add_jerry_can(d, "Turret", (0.30, -0.88, 1.28), rot_z=math.pi * 0.5, mat=pal["olive_dk"])
    add_ammo_box(d, "Turret", (0.0, -0.88, 1.23), size=(0.30, 0.24, 0.16), mat=pal["slate"])
    # Armored commander gunner sight pod + whip antenna
    d.box_safe("Turret", pal["gunmetal"], (-0.28, 0.24, 1.68), (0.16, 0.18, 0.12), bevel=0.008)
    d.box_safe("Turret", pal["optic"], (-0.28, 0.33, 1.685), (0.10, 0.016, 0.068), bevel=0.002)
    d.cyl("Turret", pal["darksteel"], (0.42, -0.54, 1.66), 0.030, 0.10, segs=10)
    d.rod_between("Turret", pal["darksteel"], (0.42, -0.54, 1.70), (0.42, -0.54, 2.26), 0.008, segs=6)

    # BARREL: heavy bore evacuator drum + longitudinal recoil brake ribs + top lifting lug
    d.cyl("Barrel", pal["gunmetal"], (0.0, 1.06, 1.32), 0.172, 0.30, segs=18, rot=(math.pi * 0.5, 0, 0))
    for ang in (0.4, 1.1, -0.4, -1.1):
        ox = math.sin(ang) * 0.148
        oz = math.cos(ang) * 0.148
        d.box_safe("Barrel", pal["darksteel"], (ox, 0.80, 1.32 + oz), (0.032, 0.30, 0.032),
                   rot=(0, ang, 0), bevel=0.003)
    d.cyl("Barrel", pal["darksteel"], (0.0, 0.72, 1.49), 0.032, 0.024, segs=10, rot=(0, math.pi * 0.5, 0))

    d.finalize()
    return d.added


def detail_ninja(pal):
    tune_tank_materials("ninja", [
        ("ninja_charcoal", 0.85, 0.86, (0.14, 0.15, 0.17), 0.15, 0.66),
        ("ninja_black", 0.85, 0.88, None, 0.0, 0.64),
        ("ninja_purple", 0.68, 0.76, (0.20, 0.12, 0.28), 0.25, 0.70),
        ("ninja_cloth", 0.72, 0.78, (0.20, 0.12, 0.28), 0.20, 0.88),
        ("ninja_barrel", 0.85, 0.88, None, 0.0, 0.34),
    ])
    d = TankDetailer("ninja", pal)

    # HULL: faceted stealth composite side skirts, low-profile IR exhaust baffles, armored slit guards
    for s in (-1, 1):
        add_skirt_applique_plates(d, "Hull", s * 1.042, s, -0.96, 0.96, 0.56, h=0.20, count=6, mat=pal["darksteel"])
        add_brush_guard(d, "Hull", s * 0.80, 1.18, 0.78, w=0.14, h=0.09, depth=0.12)
        # Stealth angular intake shroud / IR baffle on rear deck
        d.box_safe("Hull", pal["gunmetal"], (s * 0.42, -1.10, 0.81), (0.30, 0.34, 0.085),
                   rot=(0.12, 0, 0), bevel=0.008)
        for k in range(3):
            d.box_safe("Hull", pal["recess"], (s * 0.42, -1.275, 0.79 + k * 0.018),
                       (0.24, 0.012, 0.012), bevel=0.001)
        # Low-profile side stowage panniers
        d.box_safe("Hull", pal["darksteel"], (s * 0.84, -0.45, 0.77), (0.18, 0.48, 0.09), bevel=0.008)
        add_grab_handle(d, "Hull", (s * 0.84, -0.10, 0.74), (s * 0.84, 0.22, 0.74), height=0.030)

    add_tow_cable_front(d, "Hull", 1.27, 0.48, half_w=0.44, droop=-0.04, rad=0.014)
    add_periscope_strip(d, "Hull", -0.22, 0.88, 0.785, count=3, spacing=0.11)
    add_spare_tracks(d, "Hull", 0.0, -1.28, 0.46, count=4, link_w=0.13, axis='X')

    # TURRET: low composite stealth cheek wedges below headband, flare/smoke pods, panoramic sight
    for s in (-1, 1):
        d.box_safe("Turret", pal["darksteel"], (s * 0.56, 0.16, 0.96), (0.10, 0.44, 0.14),
                   rot=(0, -s * 0.20, 0), bevel=0.008)
        add_smoke_bank(d, "Turret", (s * 0.59, 0.26, 1.00), side=s, yaw=0.0, pitch=0.46, tubes=3, tube_r=0.024)
        add_grab_handle(d, "Turret", (s * 0.56, -0.52, 0.95), (s * 0.56, -0.24, 0.95),
                        height=0.028, normal=(s, 0, 0))
    # Compact rear stealth flare box cleanly UNDER headband tails (Z=0.86..1.00)
    d.box_safe("Turret", pal["gunmetal"], (0.0, -0.84, 0.93), (0.50, 0.18, 0.13), bevel=0.008)
    for sx in (-0.18, 0.18):
        d.cyl("Turret", pal["darksteel"], (sx, -0.94, 0.93), 0.032, 0.045, segs=10, rot=(math.pi * 0.5, 0, 0))
    # Low-profile panoramic electro-optical sight on turret roof right-front
    d.cyl("Turret", pal["gunmetal"], (0.28, 0.16, 1.375), 0.072, 0.085, segs=12)
    d.box_safe("Turret", pal["optic"], (0.28, 0.23, 1.38), (0.068, 0.016, 0.042), bevel=0.001)
    d.cyl("Turret", pal["darksteel"], (-0.32, -0.38, 1.36), 0.026, 0.07, segs=10)

    # BARREL: sleek ribbed cylindrical suppressor / thermal shroud (cream tip & sight left iconic!)
    add_barrel_thermal_wrap(d, "Barrel", 0.96, 1.72, 1.06, rad=0.092, mat_main=pal["darksteel"], bands=5)
    d.cyl("Barrel", pal["gunmetal"], (0.0, 0.80, 1.06), 0.105, 0.18, segs=14, rot=(math.pi * 0.5, 0, 0))

    d.finalize()
    return d.added


def detail_spectre(pal):
    tune_tank_materials("spectre", [
        ("spectre_white", 0.65, 0.82, (0.56, 0.59, 0.63), 0.28, 0.62),
        ("spectre_blue", 0.64, 0.78, (0.18, 0.26, 0.36), 0.28, 0.60),
        ("spectre_navy", 0.78, 0.84, None, 0.0, 0.62),
    ])
    d = TankDetailer("spectre", pal)

    # HULL: quad-track suspension rocker arms & hydraulic damper pistons + vents + lockers!
    for s in (-1, 1):
        for yf in (0.68, -0.68):
            # suspension rocker arms connecting hull flank -> track pod
            d.box_safe("Hull", pal["gunmetal"], (s * 0.78, yf, 0.44), (0.28, 0.16, 0.09), bevel=0.008)
            add_hydraulic_piston(d, "Hull", (s * 0.66, yf, 0.68), (s * 0.90, yf, 0.48),
                                 r_outer=0.032, r_inner=0.018)
        # Side armor lockers between front and rear pods
        d.box_safe("Hull", pal["slate"], (s * 0.76, 0.0, 0.74), (0.16, 0.52, 0.22), bevel=0.008)
        for dy in (-0.16, 0.0, 0.16):
            d.box_safe("Hull", pal["recess"], (s * 0.845, dy, 0.74), (0.012, 0.10, 0.13), bevel=0.002)
        # Rear turbine exhaust ducts
        d.box_safe("Hull", pal["darksteel"], (s * 0.38, -1.16, 0.84), (0.28, 0.18, 0.16), bevel=0.008)
        d.cyl("Hull", pal["recess"], (s * 0.38, -1.25, 0.84), 0.064, 0.03, segs=12, rot=(math.pi * 0.5, 0, 0))
        # Front armored recovery shackle brackets + sensor slit pods flush on chassis front
        d.box_safe("Hull", pal["gunmetal"], (s * 0.48, 1.13, 0.62), (0.11, 0.08, 0.11), bevel=0.006)
        d.cyl("Hull", pal["darksteel"], (s * 0.48, 1.18, 0.60), 0.032, 0.026, segs=10, rot=(0, math.pi * 0.5, 0))
        d.box_safe("Hull", pal["darksteel"], (s * 0.46, 0.90, 0.89), (0.14, 0.16, 0.065), bevel=0.005)
        d.box_safe("Hull", pal["optic"], (s * 0.46, 0.98, 0.895), (0.10, 0.014, 0.035), bevel=0.001)

    add_tow_cable_front(d, "Hull", 1.15, 0.56, half_w=0.46, droop=-0.04, rad=0.014)
    add_periscope_strip(d, "Hull", 0.0, 0.84, 0.905, count=3, spacing=0.13)

    # TURRET: heatsink capacitor fins, sleek APS countermeasure pods, optic brush cage, rear power bus
    for s in (-1, 1):
        # Capacitor heatsink fins along rear fairing flank
        for k in range(5):
            yy = -0.60 + k * 0.085
            d.box_safe("Turret", pal["gunmetal"], (s * 0.77, yy, 1.14), (0.045, 0.032, 0.20), bevel=0.003)
        # Sleek 3-tube Active Protection System launcher pod
        add_smoke_bank(d, "Turret", (s * 0.68, 0.38, 1.18), side=s, yaw=0.0, pitch=0.44, tubes=3, tube_r=0.025)
        # Braided power conduit into fairing
        d.tube_path("Turret", pal["darksteel"], [
            (s * 0.42, -0.82, 1.12),
            (s * 0.62, -0.84, 1.12),
            (s * 0.68, -0.68, 1.14),
        ], 0.022, segs=8)
    # Rear power-bus bustle rack + heatsink blocks
    add_bustle_rack(d, "Turret", -0.82, -1.04, 0.46, 1.02, 1.32)
    d.box_safe("Turret", pal["slate"], (0.0, -0.93, 1.17), (0.72, 0.16, 0.24), bevel=0.008)
    for sx in (-0.24, -0.08, 0.08, 0.24):
        d.box_safe("Turret", pal["recess"], (sx, -1.015, 1.17), (0.09, 0.012, 0.16), bevel=0.002)
    # Protective brush rail hugging Turret_OpticPod (exact bbox X=[0.10..0.38], Y=[-0.42..-0.10], Z=[1.46..1.66])
    d.tube_path("Turret", pal["darksteel"], [
        (0.07, -0.43, 1.44), (0.07, -0.43, 1.69), (0.41, -0.43, 1.69), (0.41, -0.43, 1.44)
    ], 0.010, segs=6)
    for ox in (0.07, 0.41):
        d.rod_between("Turret", pal["darksteel"], (ox, -0.43, 1.69), (ox, -0.09, 1.69), 0.010, segs=6)
        d.rod_between("Turret", pal["darksteel"], (ox, -0.09, 1.69), (ox, -0.09, 1.44), 0.010, segs=6)

    # BARREL: magnetic accelerator coil collars + top sensor rail + twin hydraulic stabilizers
    for yy in (0.62, 0.88, 1.14, 1.36):
        d.box_safe("Barrel", pal["gunmetal"], (0.0, yy, 1.17), (0.42, 0.068, 0.275), bevel=0.008)
    d.box_safe("Barrel", pal["darksteel"], (0.0, 0.96, 1.325), (0.065, 0.72, 0.036), bevel=0.004)
    for s in (-1, 1):
        add_hydraulic_piston(d, "Barrel", (s * 0.22, 0.38, 1.08), (s * 0.22, 0.74, 1.10),
                             r_outer=0.022, r_inner=0.012)

    d.finalize()
    return d.added


def detail_boomer(pal):
    tune_tank_materials("boomer", [
        ("boomer_red", 0.68, 0.74, (0.30, 0.09, 0.08), 0.26, 0.68),
        ("boomer_darkred", 0.76, 0.78, None, 0.0, 0.70),
        ("boomer_yellow", 0.68, 0.78, (0.38, 0.28, 0.10), 0.26, 0.62),
        ("boomer_fin", 0.74, 0.80, None, 0.0, 0.60),
    ])
    d = TankDetailer("boomer", pal)

    # HULL: riveted side-skirt armor, headlight brush guards, front spare tracks, tow cable, rear mufflers
    for s in (-1, 1):
        add_skirt_applique_plates(d, "Hull", s * 1.055, s, -0.94, 0.94, 0.58, h=0.22, count=5, mat=pal["gunmetal"])
        add_brush_guard(d, "Hull", s * 0.82, 1.12, 0.84, w=0.14, h=0.12, depth=0.14)
        # Side fender steel tool locker
        d.box_safe("Hull", pal["gunmetal"], (s * 0.85, 0.22, 0.84), (0.20, 0.44, 0.12), bevel=0.008)
        d.box_safe("Hull", pal["steel"], (s * 0.955, 0.22, 0.84), (0.014, 0.06, 0.06), bevel=0.002)
        # Twin rear muffler cylinders with heat shield
        d.cyl("Hull", pal["rust"], (s * 0.46, -1.24, 0.86), 0.056, 0.24, segs=12, rot=(0, math.pi * 0.5, 0))
        d.box_safe("Hull", pal["darksteel"], (s * 0.46, -1.29, 0.86), (0.26, 0.025, 0.11), bevel=0.003)
        add_tow_cable_side(d, "Hull", s, s * 0.98, -0.78, -0.20, 0.81, rad=0.014)

    add_tow_cable_front(d, "Hull", 1.22, 0.48, half_w=0.44, droop=-0.05, rad=0.015)
    add_periscope_strip(d, "Hull", 0.0, 0.88, 0.865, count=3, spacing=0.13)
    add_spare_tracks(d, "Hull", 0.0, 1.24, 0.34, count=4, link_w=0.14, axis='X', rot=(-0.22, 0, 0))

    # TURRET: right-side disc-feed ammo hopper & curved loader arm, fin gusset collar, smoke banks, bustle
    # Disc-feed ammo magazine hopper on right cheek
    d.cyl("Turret", pal["gunmetal"], (0.64, -0.02, 1.22), 0.20, 0.15, segs=16, rot=(0, math.pi * 0.5, 0))
    d.cyl("Turret", pal["ochre"], (0.725, -0.02, 1.22), 0.16, 0.03, segs=16, rot=(0, math.pi * 0.5, 0))
    # Hydraulic loader feed arm toward front disc launcher
    add_hydraulic_piston(d, "Turret", (0.64, 0.16, 1.20), (0.36, 0.62, 1.20), r_outer=0.034, r_inner=0.018)
    # Bolted structural gusset collar anchoring rear boomerang fin
    d.box_safe("Turret", pal["gunmetal"], (0.0, -0.70, 1.32), (0.18, 0.22, 0.16), bevel=0.008)
    d.box_safe("Turret", pal["darksteel"], (0.0, -0.82, 1.22), (0.24, 0.06, 0.18), bevel=0.006)
    for s in (-1, 1):
        add_smoke_bank(d, "Turret", (s * 0.56, 0.28, 1.18), side=s, yaw=0.0, pitch=0.52, tubes=3)
        add_grab_handle(d, "Turret", (s * 0.58, -0.46, 1.22), (s * 0.58, -0.18, 1.22),
                        height=0.034, normal=(s, 0, 0))
    # Rear bustle cage below fin
    add_bustle_rack(d, "Turret", -0.80, -1.04, 0.36, 0.96, 1.20)
    add_jerry_can(d, "Turret", (-0.22, -0.92, 1.10), rot_z=math.pi * 0.5, mat=pal["olive"])
    add_jerry_can(d, "Turret", (0.22, -0.92, 1.10), rot_z=math.pi * 0.5, mat=pal["olive_dk"])

    # BARREL: side tension clamps & hydraulic cheek guides framing disc body (launch slot left open!)
    for s in (-1, 1):
        d.box_safe("Barrel", pal["darksteel"], (s * 0.38, 0.68, 1.20), (0.055, 0.38, 0.18), bevel=0.006)
        add_hydraulic_piston(d, "Barrel", (s * 0.36, 0.42, 1.12), (s * 0.36, 0.78, 1.12),
                             r_outer=0.022, r_inner=0.012)

    d.finalize()
    return d.added


def detail_atomic(pal):
    tune_tank_materials("atomic", [
        ("atom_lime", 0.62, 0.72, (0.28, 0.30, 0.16), 0.32, 0.68),
        ("atom_limedark", 0.66, 0.74, (0.22, 0.24, 0.14), 0.28, 0.70),
        ("atom_shield", 0.68, 0.78, (0.18, 0.23, 0.27), 0.28, 0.64),
        ("atom_teal", 0.64, 0.76, (0.16, 0.24, 0.26), 0.28, 0.64),
        ("atom_silver", 0.85, 0.84, None, 0.0, 0.34),
        ("atom_brass", 0.80, 0.80, None, 0.0, 0.36),
    ])
    d = TankDetailer("atomic", pal)

    # HULL: plow gusset ribs + hydraulic lift struts (trefoil decal kept 100% clear!),
    #       lead applique side blocks, dosimeter sensor pods, rear condenser box
    for s in (-1, 1):
        add_hydraulic_piston(d, "Hull", (s * 0.62, 0.64, 0.88), (s * 0.80, 1.00, 0.56),
                             r_outer=0.044, r_inner=0.026)
        d.box_safe("Hull", pal["gunmetal"], (s * 0.96, 1.02, 0.52), (0.06, 0.24, 0.54), bevel=0.006)
        add_skirt_applique_plates(d, "Hull", s * 1.105, s, -1.10, 0.92, 0.76, h=0.26, count=5, mat=pal["slate"])
        # Dosimeter / radiation sensor mast pods on front hull corners
        d.cyl("Hull", pal["darksteel"], (s * 0.88, 0.82, 1.07), 0.048, 0.14, segs=10)
        d.cyl("Hull", pal["brass"], (s * 0.88, 0.82, 1.15), 0.030, 0.04, segs=10)
        # Rear condenser exhaust radiator box
        d.box_safe("Hull", pal["gunmetal"], (s * 0.44, -1.36, 0.88), (0.28, 0.18, 0.22), bevel=0.008)
        for k in range(3):
            d.box_safe("Hull", pal["recess"], (s * 0.44, -1.455, 0.82 + k * 0.055),
                       (0.22, 0.012, 0.026), bevel=0.001)
        add_tow_cable_side(d, "Hull", s, s * 1.00, -0.82, 0.12, 1.02, rad=0.016)
    add_periscope_strip(d, "Hull", 0.0, 0.68, 0.995, count=3, spacing=0.14)
    add_spare_tracks(d, "Hull", 0.0, -1.37, 0.52, count=4, link_w=0.15, axis='X')

    # TURRET: stanchion cross-braces, pivot caps, coolant pump pipes, smoke pods, baseplate lockers
    for s in (-1, 1):
        d.cyl("Turret", pal["brass"], (s * 0.675, -0.40, 1.58), 0.11, 0.05, segs=14, rot=(0, math.pi * 0.5, 0))
        d.box_safe("Turret", pal["darksteel"], (s * 0.66, -0.40, 1.24), (0.04, 0.42, 0.08), bevel=0.005)
        add_smoke_bank(d, "Turret", (s * 0.58, 0.22, 1.18), side=s, yaw=0.0, pitch=0.50, tubes=3)
        d.tube_path("Turret", pal["copper"], [
            (s * 0.34, -0.92, 1.12),
            (s * 0.58, -0.92, 1.16),
            (s * 0.60, -0.66, 1.40),
        ], 0.024, segs=8)
    add_ammo_box(d, "Turret", (0.0, -0.90, 1.18), size=(0.50, 0.20, 0.18), mat=pal["slate"])

    # BARREL: bolted lead containment hoops + roll-cage rails + braided coolant bypass hoses + cooling fins
    for yy in (-0.82, -0.58, -0.34, 0.08, 0.72):
        d.cyl("Barrel", pal["darksteel"], (0.0, yy, 1.58), 0.382, 0.048, segs=22,
              rot=(math.pi * 0.5, 0, 0))
    # Protective steel roll-cage ribs arching over reactor body (leaving blue window & glow clear!)
    for s in (-1, 1):
        d.rod_between("Barrel", pal["gunmetal"], (s * 0.38, -0.84, 1.66), (s * 0.38, 0.74, 1.66), 0.020, segs=8)
        d.rod_between("Barrel", pal["gunmetal"], (s * 0.38, -0.84, 1.44), (s * 0.38, 0.74, 1.44), 0.020, segs=8)
        d.tube_path("Barrel", pal["copper"], [
            (s * 0.40, -0.66, 1.40),
            (s * 0.44, -0.10, 1.42),
            (s * 0.44, 0.56, 1.42),
            (s * 0.34, 0.78, 1.48),
        ], 0.020, segs=7)
    # Stepped cooling fin rings ahead of midbody before slotted muzzle
    for yy in (0.94, 1.04, 1.12):
        d.cyl("Barrel", pal["gunmetal"], (0.0, yy, 1.58), 0.275, 0.026, segs=18, rot=(math.pi * 0.5, 0, 0))

    d.finalize()
    return d.added


def detail_toxic(pal):
    tune_tank_materials("toxic", [
        ("tox_redorange", 0.68, 0.74, (0.34, 0.14, 0.09), 0.28, 0.68),
        ("tox_darkrust", 0.74, 0.78, None, 0.0, 0.74),
        ("tox_purplesteel", 0.76, 0.80, (0.18, 0.18, 0.20), 0.24, 0.56),
        ("tox_valvered", 0.78, 0.80, None, 0.0, 0.54),
        ("tox_silver", 0.84, 0.86, None, 0.0, 0.36),
    ])
    d = TankDetailer("toxic", pal)

    # HULL: chemical-splash side skirts, headlight cages, front bull-bar, HEPA scrubber canisters, periscopes
    for s in (-1, 1):
        add_skirt_applique_plates(d, "Hull", s * 1.135, s, -1.12, 1.08, 0.62, h=0.22, count=6, mat=pal["gunmetal"])
        # Real armored fender headlight housings + warm recessed lenses inside brush guards
        d.box_safe("Hull", pal["gunmetal"], (s * 0.86, 1.24, 0.86), (0.115, 0.11, 0.095), bevel=0.008)
        d.cyl("Hull", pal["dial"], (s * 0.86, 1.298, 0.862), 0.036, 0.014, segs=12, rot=(math.pi * 0.5, 0, 0))
        d.box_safe("Hull", pal["darksteel"], (s * 0.86, 1.24, 0.81), (0.09, 0.09, 0.025), bevel=0.003)
        add_brush_guard(d, "Hull", s * 0.86, 1.24, 0.86, w=0.145, h=0.125, depth=0.145)
        # Rear cylindrical HEPA chemical scrubbers
        d.cyl("Hull", pal["olive_dk"], (s * 0.84, -1.20, 0.96), 0.092, 0.30, segs=14)
        d.cyl("Hull", pal["darksteel"], (s * 0.84, -1.20, 1.12), 0.098, 0.036, segs=14)
        d.rod_between("Hull", pal["copper"], (s * 0.84, -1.14, 1.02), (s * 0.54, -1.14, 1.02), 0.022, segs=8)
        # Fender decontamination drum / tool box
        d.box_safe("Hull", pal["slate"], (s * 0.88, 0.26, 0.88), (0.22, 0.42, 0.13), bevel=0.008)
        add_tow_cable_side(d, "Hull", s, s * 1.02, -0.58, -0.02, 0.84, rad=0.015)

    # Front protective bull bar + tow cable
    d.rod_between("Hull", pal["darksteel"], (-0.78, 1.48, 0.52), (0.78, 1.48, 0.52), 0.026, segs=10)
    for sx in (-0.56, 0.56):
        d.rod_between("Hull", pal["darksteel"], (sx, 1.36, 0.52), (sx, 1.48, 0.52), 0.022, segs=8)
    add_tow_cable_front(d, "Hull", 1.41, 0.66, half_w=0.46, droop=-0.05, rad=0.016)
    add_periscope_strip(d, "Hull", 0.0, 0.98, 0.865, count=3, spacing=0.14)
    add_spare_tracks(d, "Hull", 0.0, 1.43, 0.34, count=4, link_w=0.15, axis='X', rot=(-0.22, 0, 0))

    # TURRET: 6-post steel protective roll-cage & 2 hoops around giant glass acid vat + pressure gauges + smoke
    vat_cy = -1.02
    vat_r = 0.565
    for i in range(6):
        ang = i * (2.0 * math.pi / 6.0) + 0.52
        px = math.cos(ang) * vat_r
        py = vat_cy + math.sin(ang) * vat_r
        d.rod_between("Turret", pal["darksteel"], (px, py, 0.98), (px, py, 1.92), 0.016, segs=8)
        # angled upper brace inward onto dome shoulder
        d.rod_between("Turret", pal["darksteel"], (px, py, 1.92),
                      (math.cos(ang) * 0.45, vat_cy + math.sin(ang) * 0.45, 2.06), 0.014, segs=7)
    for zz in (1.30, 1.66):
        for i in range(18):
            a0 = i * (2.0 * math.pi / 18.0)
            a1 = (i + 1) * (2.0 * math.pi / 18.0)
            d.rod_between("Turret", pal["gunmetal"],
                          (math.cos(a0) * vat_r, vat_cy + math.sin(a0) * vat_r, zz),
                          (math.cos(a1) * vat_r, vat_cy + math.sin(a1) * vat_r, zz), 0.013, segs=6)
    # Pressure-gauge manifold block + braided hoses feeding side vial launchers
    for s in (-1, 1):
        d.box_safe("Turret", pal["gunmetal"], (s * 0.54, -0.44, 1.24), (0.12, 0.16, 0.14), bevel=0.006)
        d.cyl("Turret", pal["dial"], (s * 0.605, -0.42, 1.26), 0.036, 0.010, segs=12, rot=(0, math.pi * 0.5, 0))
        d.tube_path("Turret", pal["rubber"], [
            (s * 0.54, -0.44, 1.18),
            (s * 0.68, -0.22, 1.18),
            (s * 0.72, 0.05, 1.28),
        ], 0.020, segs=7)
        # Decon smoke dischargers on front wedge cheeks
        add_smoke_bank(d, "Turret", (s * 0.60, 0.44, 1.20), side=s, yaw=0.0, pitch=0.50, tubes=3, tube_r=0.026)
        add_grab_handle(d, "Turret", (s * 0.52, -0.28, 1.72), (s * 0.52, 0.24, 1.72), height=0.036)
    # Roof commander optic cupola
    d.cyl("Turret", pal["gunmetal"], (-0.28, 0.12, 1.77), 0.10, 0.07, segs=12)
    d.box_safe("Turret", pal["optic"], (-0.28, 0.21, 1.775), (0.08, 0.016, 0.044), bevel=0.002)

    # BARREL: clamped steel nozzle bands + splash guard collar + braided feed hose
    add_barrel_thermal_wrap(d, "Barrel", 1.56, 1.88, 1.36, rad=0.132, mat_main=pal["gunmetal"], bands=3)
    d.cyl("Barrel", pal["darksteel"], (0.0, 2.08, 1.36), 0.145, 0.048, segs=16, rot=(math.pi * 0.5, 0, 0))
    d.tube_path("Barrel", pal["rubber"], [
        (-0.18, 0.64, 1.26), (-0.18, 1.18, 1.24), (-0.15, 1.56, 1.26)
    ], 0.018, segs=7)

    d.finalize()
    return d.added


def detail_burster(pal):
    tune_tank_materials("burster", [
        ("burst_limeyel", 0.56, 0.68, (0.28, 0.30, 0.17), 0.36, 0.68),
        ("burst_darkyel", 0.58, 0.66, (0.20, 0.22, 0.13), 0.36, 0.70),
        ("burst_pedgreen", 0.68, 0.76, (0.16, 0.20, 0.14), 0.26, 0.66),
        ("burst_steel", 0.85, 0.86, None, 0.0, 0.38),
    ])
    d = TankDetailer("burster", pal)

    # HULL: ERA side-skirt blocks, headlight cages, driver armored visor + periscopes, rear exhausts,
    #       folded stabilizer spade brackets, spare tracks, tool rack
    for s in (-1, 1):
        add_skirt_applique_plates(d, "Hull", s * 1.195, s, -1.24, 1.24, 0.64, h=0.23, count=6, mat=pal["olive_dk"])
        add_brush_guard(d, "Hull", s * 0.88, 1.40, 0.88, w=0.15, h=0.12, depth=0.14)
        # Rear heavy exhaust muffler shield boxes
        d.box_safe("Hull", pal["gunmetal"], (s * 0.52, -1.52, 0.90), (0.30, 0.16, 0.18), bevel=0.008)
        for k in range(3):
            d.box_safe("Hull", pal["recess"], (s * 0.52, -1.605, 0.85 + k * 0.045),
                       (0.24, 0.012, 0.022), bevel=0.001)
        # Rear folded stabilizer recoil spades (real MLRS/artillery vibe!)
        d.box_safe("Hull", pal["darksteel"], (s * 0.88, -1.58, 0.56), (0.24, 0.09, 0.38),
                   rot=(-0.15, 0, 0), bevel=0.008)
        # Fender tool locker
        d.box_safe("Hull", pal["olive"], (s * 0.92, 0.32, 0.86), (0.22, 0.48, 0.11), bevel=0.008)
        add_tow_cable_side(d, "Hull", s, s * 1.04, -0.78, -0.10, 0.85, rad=0.016)
        add_grab_handle(d, "Hull", (s * 0.54, 0.98, 0.90), (s * 0.54, 1.26, 0.90), height=0.036)

    add_tow_cable_front(d, "Hull", 1.50, 0.52, half_w=0.52, droop=-0.05, rad=0.017)
    add_periscope_strip(d, "Hull", 0.0, 1.12, 0.91, count=3, spacing=0.15)
    add_spare_tracks(d, "Hull", 0.0, 1.51, 0.34, count=5, link_w=0.15, axis='X', rot=(-0.22, 0, 0))
    add_canvas_roll(d, "Hull", (0.0, -1.36, 0.96), length=0.68, radius=0.072)

    # TURRET: azimuth junction boxes, hydraulic elevation pistons up into 8-tube pod, smoke banks!
    for s in (-1, 1):
        add_hydraulic_piston(d, "Turret", (s * 0.54, 0.16, 1.22), (s * 0.54, 0.34, 1.60),
                             r_outer=0.046, r_inner=0.026)
        d.box_safe("Turret", pal["gunmetal"], (s * 0.66, -0.16, 1.08), (0.12, 0.36, 0.20), bevel=0.006)
        add_smoke_bank(d, "Turret", (s * 0.65, 0.26, 1.08), side=s, yaw=0.0, pitch=0.52, tubes=3, tube_r=0.026)
        # Conduit cable loops from pedestal to pod
        d.tube_path("Turret", pal["rubber"], [
            (s * 0.62, -0.34, 1.12),
            (s * 0.72, -0.44, 1.38),
            (s * 0.68, -0.40, 1.64),
        ], 0.020, segs=7)

    # BARREL (8-tube rocket pod): side blast-baffle ribs, top fire-control radar mast & wind sensor,
    #                            lifting lugs, rear blast-door latch clasps
    for s in (-1, 1):
        for yy in (-0.64, -0.24, 0.16, 0.48):
            d.box_safe("Barrel", pal["darksteel"], (s * 0.708, yy, 1.96), (0.042, 0.058, 0.66), bevel=0.005)
        # Side reload guide rail
        d.box_safe("Barrel", pal["gunmetal"], (s * 0.715, -0.14, 1.64), (0.045, 1.38, 0.075), bevel=0.006)
        # Corner lifting lugs on pod roof
        for yy in (-0.70, 0.42):
            d.cyl("Barrel", pal["darksteel"], (s * 0.54, yy, 2.355), 0.036, 0.028, segs=10,
                  rot=(0, math.pi * 0.5, 0))
    # Armored fire-control radar / ballistic wind-sensor unit on top-right rear of pod
    d.box_safe("Barrel", pal["gunmetal"], (0.36, -0.58, 2.41), (0.28, 0.24, 0.16), bevel=0.008)
    d.box_safe("Barrel", pal["optic"], (0.36, -0.455, 2.415), (0.20, 0.016, 0.095), bevel=0.002)
    d.rod_between("Barrel", pal["steel"], (-0.42, -0.62, 2.33), (-0.42, -0.62, 2.66), 0.012, segs=8)
    d.cyl("Barrel", pal["darksteel"], (-0.42, -0.62, 2.67), 0.036, 0.04, segs=10)
    # Rear blast-door latch clasps
    for sz in (1.72, 2.20):
        for sx in (-0.36, 0.0, 0.36):
            d.box_safe("Barrel", pal["darksteel"], (sx, -0.94, sz), (0.08, 0.035, 0.055), bevel=0.004)

    d.finalize()
    return d.added


# ---------------------------------------------------------------------------
# Batch Runner & Comparison Sheet Renderer
# ---------------------------------------------------------------------------

BUILDERS = [
    ("cowboy", detail_cowboy),
    ("pyro", detail_pyro),
    ("slugger", detail_slugger),
    ("ninja", detail_ninja),
    ("spectre", detail_spectre),
    ("boomer", detail_boomer),
    ("atomic", detail_atomic),
    ("toxic", detail_toxic),
    ("burster", detail_burster),
]


SRC_PRE_DIR = os.path.join(tempfile.gettempdir(), 'scratch', 'tanks_pre_detail')


def upgrade_one(name, fn):
    src_path = os.path.join(SRC_PRE_DIR, f"{name}.glb")
    glb_path = os.path.join(TANKS_DIR, f"{name}.glb")
    if not os.path.exists(src_path):
        src_path = glb_path
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=src_path)
    pal = make_detail_palette()
    added = fn(pal)

    # Check hierarchy intact
    empties = {o.name for o in bpy.data.objects if o.type == 'EMPTY'}
    for req in ("Hull", "Turret", "Barrel", "Muzzle"):
        if req not in empties:
            raise RuntimeError(f"{name}: missing required pivot {req}")

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
    )
    mesh_cnt = sum(1 for o in bpy.data.objects if o.type == 'MESH')
    vert_cnt = sum(len(o.data.vertices) for o in bpy.data.objects if o.type == 'MESH')
    return {"tank": name, "added_groups": added, "meshes": mesh_cnt, "verts": vert_cnt}


def run_all():
    results = []
    for name, fn in BUILDERS:
        results.append(upgrade_one(name, fn))
    return results


def _render_row(tank_names, out_path, cam_pos=(3.85, 4.10, 2.75), target=(0.0, 0.05, 0.85)):
    """Renders 5 tanks side-by-side in individual clean studio tiles onto one PNG."""
    cell_w, cell_h = 520, 420
    n = len(tank_names)
    imgs = []

    for idx, name in enumerate(tank_names):
        clear_scene()
        glb_path = os.path.join(TANKS_DIR, f"{name}.glb")
        bpy.ops.import_scene.gltf(filepath=glb_path)

        # Ground plane
        bpy.ops.mesh.primitive_plane_add(size=14.0, location=(0, 0, 0))
        gp = bpy.context.active_object
        gm = make_mat("_Floor", (0.76, 0.78, 0.81), 0.0, 0.92)
        gp.data.materials.append(gm)

        # Studio world
        world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
        bpy.context.scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.68, 0.71, 0.75, 1.0)
            bg.inputs[1].default_value = 0.85

        # Sun + fill
        sun_d = bpy.data.lights.new("Sun", 'SUN')
        sun_d.energy = 3.2
        sun_d.angle = math.radians(4.0)
        sun_o = bpy.data.objects.new("Sun", sun_d)
        sun_o.rotation_euler = (math.radians(48), math.radians(10), math.radians(32))
        bpy.context.collection.objects.link(sun_o)

        fill_d = bpy.data.lights.new("Fill", 'AREA')
        fill_d.energy = 120.0
        fill_d.size = 5.0
        fill_o = bpy.data.objects.new("Fill", fill_d)
        fill_o.location = (-3.5, -2.5, 4.0)
        direction = Vector(target) - fill_o.location
        fill_o.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(fill_o)

        # Camera
        cd = bpy.data.cameras.new("Cam")
        cd.lens = 50.0
        co = bpy.data.objects.new("Cam", cd)
        co.location = Vector(cam_pos)
        direction = Vector(target) - co.location
        co.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        bpy.context.collection.objects.link(co)
        bpy.context.scene.camera = co

        sc = bpy.context.scene
        sc.render.engine = 'BLENDER_EEVEE'
        sc.render.resolution_x = cell_w
        sc.render.resolution_y = cell_h
        sc.render.resolution_percentage = 100
        sc.view_settings.view_transform = 'AgX'
        sc.view_settings.look = 'AgX - Medium High Contrast'
        sc.render.image_settings.file_format = 'PNG'
        tmp_p = os.path.join(PREV_DIR, f"_tmp_{name}_{idx}.png")
        sc.render.filepath = tmp_p
        bpy.ops.render.render(write_still=True)

        img = bpy.data.images.load(tmp_p)
        px = np.empty(cell_w * cell_h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        imgs.append(px.reshape((cell_h, cell_w, 4)))
        bpy.data.images.remove(img)
        try:
            os.remove(tmp_p)
        except Exception:
            pass

    row = np.concatenate(imgs, axis=1)
    out_img = bpy.data.images.new("_sheet", width=cell_w * n, height=cell_h, alpha=True)
    out_img.pixels.foreach_set(row.ravel())
    out_img.filepath_raw = out_path
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    return out_path


def render_contact_sheets():
    row1 = ["artillery", "cowboy", "pyro", "slugger", "ninja"]
    row2 = ["spectre", "boomer", "atomic", "toxic", "burster"]
    paths = [
        _render_row(row1, os.path.join(PREV_DIR, "det_tanks_row1.png"), (3.70, 3.85, 2.55)),
        _render_row(row2, os.path.join(PREV_DIR, "det_tanks_row2.png"), (3.70, 3.85, 2.55)),
        _render_row(row1, os.path.join(PREV_DIR, "det_tanks_rear1.png"), (-3.60, -3.95, 2.45)),
        _render_row(row2, os.path.join(PREV_DIR, "det_tanks_rear2.png"), (-3.60, -3.95, 2.45)),
    ]
    return paths
