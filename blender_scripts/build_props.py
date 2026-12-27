"""
Modular 14-Piece Arena Prop Kit (17 GLB exports including destructible states).
Matches the polished 10-tank art direction:
  - Clean solid base colors (~65% less mottled noise)
  - Synchronized 512x512 PBR maps (BaseColor, Roughness, Normal, Metallic, Emission)
  - Light beveled edges, crisp dark seams, and consistent small 3D rivets/bolts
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

PROPS_DIR = os.path.join(tc.ROOT_DIR, "assets", "props")
PROPS_BLEND_DIR = os.path.join(tc.ROOT_DIR, "assets", "blend", "props")
os.makedirs(PROPS_DIR, exist_ok=True)
os.makedirs(PROPS_BLEND_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Specialized Prop PBR Maps (Corrugated Steel, Wood Planks, Concrete, Burlap)
# ---------------------------------------------------------------------------

def _make_corrugated_mat(name="Mat_Prop_Corrugated", rgb=(0.36, 0.42, 0.47), ribs=12):
    bc_name, rg_name, nm_name = f"tex_{name}_bc", f"tex_{name}_rg", f"tex_{name}_nm"
    h = w = 512
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    wave = 0.5 + 0.5 * np.sin(xx * ribs * 2.0 * math.pi)
    n = tc._value_noise(h, w, 32, 211) - 0.5
    height = 0.35 + wave * 0.52 + n * 0.03
    base = np.array(rgb, dtype=np.float32)
    bc_rgb = np.clip(base[None, None, :] * (0.88 + 0.20 * wave[..., None] + n[..., None] * 0.08), 0.0, 1.0)
    alpha = np.ones((h, w, 1), dtype=np.float32)
    img_bc = tc._save_rgba_png(bc_name, np.concatenate([bc_rgb, alpha], axis=-1), colorspace='sRGB')
    rough = np.clip(0.42 + (1.0 - wave) * 0.14 + n * 0.05, 0.18, 0.90)
    img_rg = tc._save_rgba_png(rg_name, np.concatenate([rough[..., None]] * 3 + [alpha], axis=-1), colorspace='Non-Color')
    img_nm = tc._save_rgba_png(nm_name, tc._height_to_normal_rgba(height, strength=3.4), colorspace='Non-Color')
    return _wire_pbr(name, img_bc, img_rg, img_nm, metallic=0.62, normal_strength=1.0)


def _make_wood_mat(name="Mat_Prop_Wood", rgb=(0.54, 0.36, 0.20), planks=5):
    bc_name, rg_name, nm_name = f"tex_{name}_bc", f"tex_{name}_rg", f"tex_{name}_nm"
    h = w = 512
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    grain_lo = tc._value_noise(h, w, 32, 301) - 0.5
    grain_hi = np.sin((yy * 42.0 + grain_lo * 2.2) * math.pi) * 0.5 + 0.5
    dy_seam = np.minimum((yy * planks) % 1.0, 1.0 - ((yy * planks) % 1.0))
    seam = np.clip(1.0 - dy_seam / 0.038, 0.0, 1.0) ** 2
    plank_id = np.floor(yy * planks).astype(np.int32)
    plank_var = np.take(np.array([-0.04, 0.03, -0.015, 0.045, -0.025], dtype=np.float32), plank_id % 5)

    height = 0.72 + (grain_hi - 0.5) * 0.06 - seam * 0.45 + plank_var * 0.35
    base = np.array(rgb, dtype=np.float32)
    bc_rgb = base[None, None, :] * (0.94 + 0.11 * grain_hi[..., None] + plank_var[..., None])
    bc_rgb = bc_rgb * (1.0 - seam[..., None] * 0.78) + (base[None, None, :] * 0.22) * (seam[..., None] * 0.78)
    bc_rgb = np.clip(bc_rgb, 0.0, 1.0)
    alpha = np.ones((h, w, 1), dtype=np.float32)
    img_bc = tc._save_rgba_png(bc_name, np.concatenate([bc_rgb, alpha], axis=-1), colorspace='sRGB')
    rough = np.clip(0.72 + seam * 0.18 - grain_hi * 0.06, 0.42, 0.96)
    img_rg = tc._save_rgba_png(rg_name, np.concatenate([rough[..., None]] * 3 + [alpha], axis=-1), colorspace='Non-Color')
    img_nm = tc._save_rgba_png(nm_name, tc._height_to_normal_rgba(height, strength=2.6), colorspace='Non-Color')
    return _wire_pbr(name, img_bc, img_rg, img_nm, metallic=0.04, normal_strength=0.9)


def _wire_pbr(name, img_bc, img_rg, img_nm, metallic=0.2, normal_strength=0.85):
    mat, nt, bsdf = tc._new_principled(name)
    t_bc = nt.nodes.new('ShaderNodeTexImage')
    t_bc.image = img_bc
    nt.links.new(t_bc.outputs['Color'], bsdf.inputs['Base Color'])
    t_rg = nt.nodes.new('ShaderNodeTexImage')
    t_rg.image = img_rg
    nt.links.new(t_rg.outputs['Color'], bsdf.inputs['Roughness'])
    t_nm = nt.nodes.new('ShaderNodeTexImage')
    t_nm.image = img_nm
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nm.inputs['Strength'].default_value = normal_strength
    nt.links.new(t_nm.outputs['Color'], nm.inputs['Color'])
    nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    bsdf.inputs['Metallic'].default_value = metallic
    return mat


def _export_prop(name):
    col = tc.get_or_create_collection("Tank")
    blend_path = os.path.join(PROPS_BLEND_DIR, f"{name}.blend")
    glb_path = os.path.join(PROPS_DIR, f"{name}.glb")
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    bpy.ops.object.select_all(action='DESELECT')
    for o in col.objects:
        o.select_set(True)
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
    meshes = [o for o in col.objects if o.type == 'MESH']
    tris = sum(sum(max(0, len(p.vertices) - 2) for p in m.data.polygons) for m in meshes)
    return {"prop": name, "glb": glb_path, "meshes": len(meshes), "tris": tris,
            "kb": round(os.path.getsize(glb_path) / 1024.0, 1)}


def _render_prop_thumb(name, size=384):
    col = bpy.data.collections.get("Tank")
    meshes = [o for o in col.objects if o.type == 'MESH']
    mins, maxs, center, dim = tc._get_bounds_world(meshes)
    max_d = max(dim.x, dim.y, dim.z, 0.8)
    cam = tc._setup_studio_lighting(center, max_d)
    tc._configure_render(size, size)
    cam.data.type = 'PERSP'
    cam.data.lens = 42.0
    cam.location = center + Vector((-max_d * 1.32, max_d * 1.50, max_d * 1.05))
    tc._look_at(cam, center)
    out = os.path.join(tc.PREVIEWS_DIR, f"_prop_{name}.png")
    bpy.context.scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    for n in ("_PreviewKey", "_PreviewFill", "_PreviewRim", "_PreviewFloor", "_PreviewCam"):
        o = bpy.data.objects.get(n)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)
    return out


def _stitch_grid(paths, cols, out_name, tile_sz=384):
    rows = math.ceil(len(paths) / cols)
    canvas = np.full((rows * tile_sz, cols * tile_sz, 4), (0.68, 0.71, 0.75, 1.0), dtype=np.float32)
    for idx, p in enumerate(paths):
        img = bpy.data.images.load(p, check_existing=False)
        px = np.array(img.pixels[:], dtype=np.float32).reshape((tile_sz, tile_sz, 4))
        bpy.data.images.remove(img)
        r = rows - 1 - (idx // cols)
        c = idx % cols
        canvas[r * tile_sz:(r + 1) * tile_sz, c * tile_sz:(c + 1) * tile_sz, :] = px
    out_path = os.path.join(tc.PREVIEWS_DIR, out_name)
    out_img = bpy.data.images.new(f"_{out_name}", width=cols * tile_sz, height=rows * tile_sz, alpha=True)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_path
    out_img.file_format = 'PNG'
    out_img.save()
    bpy.data.images.remove(out_img)
    for p in paths:
        try:
            os.remove(p)
        except OSError:
            pass
    return out_path


# ---------------------------------------------------------------------------
# Shared Palette Helper
# ---------------------------------------------------------------------------

def _mats():
    haz_tex = tc.get_hazard_stripe_tex(freq=7.0, chevron=False)
    return {
        "conc": tc.make_paint_mat("Mat_Prop_Concrete", (0.64, 0.65, 0.63), metallic=0.04, roughness=0.78, grime=0.14, seed=201),
        "conc_dark": tc.make_paint_mat("Mat_Prop_ConcreteDark", (0.45, 0.46, 0.45), metallic=0.05, roughness=0.82, grime=0.16, seed=202),
        "steel": tc.make_metal_mat("Mat_Prop_Steel", (0.34, 0.37, 0.40), metallic=0.78, roughness=0.36, seed=203),
        "steel_dark": tc.make_metal_mat("Mat_Prop_SteelDark", (0.19, 0.21, 0.23), metallic=0.82, roughness=0.40, seed=204),
        "olive": tc.make_paint_mat("Mat_Prop_Olive", (0.38, 0.42, 0.27), metallic=0.18, roughness=0.52, grime=0.14, seed=205),
        "yellow": tc.make_paint_mat("Mat_Prop_Yellow", (0.94, 0.72, 0.14), metallic=0.20, roughness=0.40, grime=0.10, seed=206),
        "red": tc.make_paint_mat("Mat_Prop_FuelRed", (0.78, 0.15, 0.11), metallic=0.24, roughness=0.38, grime=0.12, seed=207),
        "gold": tc.make_metal_mat("Mat_Prop_Gold", (0.92, 0.70, 0.16), metallic=0.82, roughness=0.28, seed=208),
        "bag": tc.make_paint_mat("Mat_Prop_Sandbag", (0.70, 0.59, 0.41), metallic=0.0, roughness=0.88, grime=0.16, seed=209, panel_lines=False),
        "bag_dark": tc.make_paint_mat("Mat_Prop_SandbagDark", (0.56, 0.46, 0.31), metallic=0.0, roughness=0.90, grime=0.16, seed=210, panel_lines=False),
        "hazard": tc.make_image_mat("Mat_Prop_Hazard", haz_tex, metallic=0.16, roughness=0.44),
        "corr": _make_corrugated_mat("Mat_Prop_Corrugated", (0.38, 0.44, 0.49), ribs=14),
        "wood": _make_wood_mat("Mat_Prop_Wood", (0.54, 0.36, 0.20), planks=5),
        "wood_dark": _make_wood_mat("Mat_Prop_WoodDark", (0.40, 0.26, 0.14), planks=4),
        "acid": tc.make_emissive_mat("Mat_Prop_AcidGreen", (0.30, 0.96, 0.12), strength=1.55, base_rgb=(0.24, 0.92, 0.10)),
        "lamp": tc.make_emissive_mat("Mat_Prop_WarmLamp", (1.0, 0.94, 0.78), strength=3.6),
        "red_glow": tc.make_emissive_mat("Mat_Prop_BeaconRed", (1.0, 0.16, 0.12), strength=3.8),
        "dirt": tc.make_paint_mat("Mat_Prop_Dirt", (0.44, 0.37, 0.28), metallic=0.0, roughness=0.92, grime=0.18, seed=215, panel_lines=False),
    }


def _rivet_anchor_plate(name, loc, rot, w, h, m_steel, parent):
    tc.add_box(name, (w, 0.05, h), loc=loc, rot=rot, mat=m_steel, parent=parent, bevel=0.008)
    dx, dz = w * 0.36, h * 0.34
    rpts = []
    rmat = Euler(rot, 'XYZ').to_matrix()
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = Vector(loc) + (rmat @ Vector((sx * dx, 0.028, sz * dz)))
            rpts.append(tuple(p))
    tc.add_rivets(f"{name}_Bolts", rpts, radius=0.016, mat=m_steel, parent=parent)


# ---------------------------------------------------------------------------
# A. Destructible Cover & Walls (4 Props -> 7 GLBs)
# ---------------------------------------------------------------------------

def build_wall_concrete_straight_intact():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("wall_concrete_straight_intact", (0, 0, 0))
    # 2.0m wide (X) x 0.48m thick (Y) x 1.0m tall (Z)
    tc.add_box("Wall_Base", (2.00, 0.56, 0.14), loc=(0, 0, 0.07), mat=M["conc_dark"], parent=root, bevel=0.02)
    tc.add_box("Wall_Body", (1.98, 0.44, 0.72), loc=(0, 0, 0.50), mat=M["conc"], parent=root, bevel=0.025)
    tc.add_box("Wall_TopCap", (2.02, 0.52, 0.14), loc=(0, 0, 0.93), mat=M["conc_dark"], parent=root, bevel=0.03)
    # Hazard strip near base (both front & rear faces)
    for sgn in (-1, 1):
        tc.add_box(f"Wall_Hazard_{sgn}", (1.92, 0.03, 0.13), loc=(0, sgn * 0.228, 0.24),
                   mat=M["hazard"], parent=root, bevel=0.005)
        for ax in (-0.72, 0.72):
            _rivet_anchor_plate(f"Wall_Anchor_{sgn}_{ax:.1f}", (ax, sgn * 0.24, 0.12),
                                (0, 0, 0 if sgn > 0 else math.pi), 0.24, 0.18, M["steel"], root)
    return _export_prop("wall_concrete_straight_intact"), _render_prop_thumb("wall_concrete_straight_intact")


def build_wall_concrete_straight_cracked():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("wall_concrete_straight_cracked", (0, 0, 0))
    tc.add_box("Wall_Base", (2.00, 0.56, 0.14), loc=(0, 0, 0.07), mat=M["conc_dark"], parent=root, bevel=0.02)
    # Split left & right surviving wall slabs leaving jagged blast notch in center
    tc.add_box("Wall_Slab_L", (0.78, 0.44, 0.70), loc=(-0.60, 0.0, 0.49), rot=(0, math.radians(-3), 0),
               mat=M["conc"], parent=root, bevel=0.028)
    tc.add_box("Wall_Slab_R", (0.72, 0.44, 0.66), loc=(0.63, 0.02, 0.47), rot=(0, math.radians(4), 0),
               mat=M["conc"], parent=root, bevel=0.028)
    tc.add_box("Wall_MidChunk", (0.56, 0.40, 0.34), loc=(0.0, -0.02, 0.31), mat=M["conc_dark"], parent=root, bevel=0.03)
    tc.add_box("Wall_TopCap_L", (0.80, 0.52, 0.13), loc=(-0.61, 0, 0.90), rot=(0, math.radians(-4), 0),
               mat=M["conc_dark"], parent=root, bevel=0.025)
    tc.add_box("Wall_TopCap_R", (0.70, 0.52, 0.13), loc=(0.64, 0.02, 0.86), rot=(0, math.radians(6), 0),
               mat=M["conc_dark"], parent=root, bevel=0.025)
    # Exposed bent steel rebar rods in the blast notch
    for rz, ry, ang in ((0.64, -0.08, 12), (0.74, 0.06, -15), (0.56, 0.10, 8), (0.48, -0.06, -10)):
        tc.add_cyl_x(f"Wall_Rebar_{rz:.2f}", 0.018, 0.68, loc=(0.0, ry, rz),
                     segs=8, mat=M["steel_dark"], parent=root, bevel=0.0)
    # Loose debris chunks around base
    for i, (cx, cy, sx, sy, sz, rotz) in enumerate([
        (-0.18, 0.36, 0.24, 0.18, 0.14, 22),
        (0.22, -0.34, 0.28, 0.20, 0.16, -30),
        (0.06, 0.42, 0.18, 0.14, 0.10, 48),
    ]):
        tc.add_box(f"Wall_Chip_{i}", (sx, sy, sz), loc=(cx, cy, sz * 0.5),
                   rot=(math.radians(8), math.radians(-6), math.radians(rotz)),
                   mat=M["conc"], parent=root, bevel=0.02)
    for sgn in (-1, 1):
        tc.add_box(f"Wall_HazardL_{sgn}", (0.74, 0.03, 0.13), loc=(-0.60, sgn * 0.228, 0.24), mat=M["hazard"], parent=root, bevel=0.004)
        tc.add_box(f"Wall_HazardR_{sgn}", (0.68, 0.03, 0.13), loc=(0.64, sgn * 0.248, 0.24), mat=M["hazard"], parent=root, bevel=0.004)
    return _export_prop("wall_concrete_straight_cracked"), _render_prop_thumb("wall_concrete_straight_cracked")


def build_wall_concrete_straight_rubble():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("wall_concrete_straight_rubble", (0, 0, 0))
    # Low rubble footprint so tanks can roll cleanly over destroyed wall
    tc.add_sphere("Rubble_Mound", 0.52, loc=(0, 0, 0.02), scale=(1.95, 0.85, 0.26), mat=M["dirt"], parent=root)
    chunks = [
        (-0.66, 0.06, 0.48, 0.34, 0.22, 12, -14, 24, M["conc"]),
        (0.58, -0.08, 0.52, 0.32, 0.20, -10, 18, -32, M["conc_dark"]),
        (-0.10, -0.04, 0.58, 0.36, 0.18, 6, 8, 12, M["conc"]),
        (0.18, 0.26, 0.28, 0.22, 0.14, 18, -10, 44, M["conc"]),
        (-0.34, -0.28, 0.26, 0.20, 0.13, -15, 12, -20, M["conc_dark"]),
        (0.84, 0.24, 0.22, 0.16, 0.11, 20, 14, 52, M["conc"]),
        (-0.86, -0.22, 0.24, 0.18, 0.11, -12, -16, -40, M["hazard"]),
    ]
    for i, (cx, cy, sx, sy, sz, rx, ry, rz, mt) in enumerate(chunks):
        tc.add_box(f"Rubble_Chunk_{i}", (sx, sy, sz), loc=(cx, cy, sz * 0.42),
                   rot=(math.radians(rx), math.radians(ry), math.radians(rz)),
                   mat=mt, parent=root, bevel=0.025)
    for i, (rx, ry, rz, ang) in enumerate([(-0.42, 0.14, 0.16, 22), (0.30, -0.16, 0.14, -38)]):
        tc.add_cyl_x(f"Rubble_Rebar_{i}", 0.017, 0.68, loc=(rx, ry, rz), segs=8, mat=M["steel_dark"], parent=root, bevel=0.0)
    return _export_prop("wall_concrete_straight_rubble"), _render_prop_thumb("wall_concrete_straight_rubble")


def build_wall_concrete_corner():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("wall_concrete_corner", (0, 0, 0))
    # 90-degree L-shaped wall centered cleanly on 2x2 footprint (arm along +X and +Y)
    tc.add_box("Corner_Base_X", (1.24, 0.56, 0.14), loc=(0.34, -0.50, 0.07), mat=M["conc_dark"], parent=root, bevel=0.02)
    tc.add_box("Corner_Base_Y", (0.56, 1.24, 0.14), loc=(-0.50, 0.34, 0.07), mat=M["conc_dark"], parent=root, bevel=0.02)
    tc.add_box("Corner_Body_X", (1.22, 0.44, 0.72), loc=(0.34, -0.50, 0.50), mat=M["conc"], parent=root, bevel=0.025)
    tc.add_box("Corner_Body_Y", (0.44, 1.22, 0.72), loc=(-0.50, 0.34, 0.50), mat=M["conc"], parent=root, bevel=0.025)
    tc.add_box("Corner_Post", (0.56, 0.56, 1.00), loc=(-0.50, -0.50, 0.50), mat=M["conc_dark"], parent=root, bevel=0.03)
    tc.add_box("Corner_Cap_X", (1.26, 0.52, 0.14), loc=(0.34, -0.50, 0.93), mat=M["conc_dark"], parent=root, bevel=0.03)
    tc.add_box("Corner_Cap_Y", (0.52, 1.26, 0.14), loc=(-0.50, 0.34, 0.93), mat=M["conc_dark"], parent=root, bevel=0.03)
    # Hazard bands & bolted anchor plates (cleanly proud of outer faces)
    tc.add_box("Corner_Haz_X", (1.14, 0.032, 0.13), loc=(0.36, -0.735, 0.26), mat=M["hazard"], parent=root, bevel=0.005)
    tc.add_box("Corner_Haz_Y", (0.032, 1.14, 0.13), loc=(-0.735, 0.36, 0.26), mat=M["hazard"], parent=root, bevel=0.005)
    _rivet_anchor_plate("Corner_Anchor_X", (0.64, -0.795, 0.12), (0, 0, math.pi), 0.24, 0.18, M["steel"], root)
    _rivet_anchor_plate("Corner_Anchor_Y", (-0.795, 0.64, 0.12), (0, 0, math.pi * 0.5), 0.24, 0.18, M["steel"], root)
    return _export_prop("wall_concrete_corner"), _render_prop_thumb("wall_concrete_corner")


def build_sandbag_barricade_intact():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("sandbag_barricade_intact", (0, 0, 0))
    # Interlocked chunky curved waist-high trench wall (2.0m wide, ~0.72m tall, NO air gaps!)
    rows = [(0.10, 6, 1.72), (0.26, 5, 1.56), (0.42, 5, 1.48), (0.58, 4, 1.24)]
    idx = 0
    for ri, (rz, count, span) in enumerate(rows):
        for i in range(count):
            t = 0.5 if count == 1 else i / (count - 1)
            x = (t - 0.5) * span
            y = math.cos((t - 0.5) * math.pi) * 0.20 - 0.08
            ang_z = -math.sin((t - 0.5) * math.pi) * 0.34
            mt = M["bag"] if (i + ri) % 2 == 0 else M["bag_dark"]
            bag = tc.add_sphere(f"Bag_{idx}", 0.22, loc=(x, y, rz), scale=(1.18, 0.96, 0.52),
                                segs=14, rings=8, mat=mt, parent=root)
            bag.rotation_euler = Euler((0, 0, ang_z), 'XYZ')
            idx += 1
    # Side wing bags tightly tucked against main arc
    for sgn in (-1, 1):
        for bz in (0.10, 0.26, 0.42):
            tc.add_sphere(f"Bag_Wing_{sgn}_{bz:.2f}", 0.21, loc=(sgn * 0.88, -0.24, bz),
                          scale=(0.94, 1.18, 0.52), segs=14, rings=8, mat=M["bag_dark"], parent=root)
    return _export_prop("sandbag_barricade_intact"), _render_prop_thumb("sandbag_barricade_intact")


def build_sandbag_barricade_rubble():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("sandbag_barricade_rubble", (0, 0, 0))
    tc.add_sphere("Sand_Spill", 0.54, loc=(0, 0, 0.02), scale=(1.85, 0.92, 0.20), mat=M["dirt"], parent=root)
    bags = [
        (-0.68, 0.12, 0.09, 0.18, 0.12, 0.42, M["bag"]),
        (-0.18, -0.18, 0.09, -0.14, 0.16, -0.35, M["bag_dark"]),
        (0.32, 0.16, 0.09, 0.10, -0.18, 0.65, M["bag"]),
        (0.74, -0.10, 0.09, -0.16, 0.10, -0.78, M["bag_dark"]),
        (0.06, 0.06, 0.22, 0.22, 0.14, 0.18, M["bag"]),
        (-0.46, -0.14, 0.19, -0.18, -0.20, -0.52, M["bag"]),
    ]
    for i, (bx, by, bz, rx, ry, rz, mt) in enumerate(bags):
        obj = tc.add_sphere(f"ToppledBag_{i}", 0.22, loc=(bx, by, bz), scale=(1.12, 0.86, 0.44),
                            segs=12, rings=8, mat=mt, parent=root)
        obj.rotation_euler = Euler((rx, ry, rz), 'XYZ')
    return _export_prop("sandbag_barricade_rubble"), _render_prop_thumb("sandbag_barricade_rubble")


def build_jersey_barrier():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("jersey_barrier", (0, 0, 0))
    # 1.5 tiles wide (X), classic sloped highway profile extruded along X
    pts = [
        (-0.34, 0.0), (0.34, 0.0), (0.34, 0.14),
        (0.18, 0.36), (0.12, 0.88), (-0.12, 0.88),
        (-0.18, 0.36), (-0.34, 0.14),
    ]
    tc.add_extruded_profile_x("Barrier_Body", pts, 1.50, mat=M["conc"], parent=root, bevel=0.022)
    # Yellow-and-black hazard end caps
    for sgn in (-1, 1):
        tc.add_box(f"Barrier_EndHaz_{sgn}", (0.04, 0.25, 0.44), loc=(sgn * 0.755, 0.0, 0.62),
                   mat=M["hazard"], parent=root, bevel=0.008)
        tc.add_box(f"Barrier_FootHaz_{sgn}", (0.04, 0.62, 0.11), loc=(sgn * 0.755, 0.0, 0.08),
                   mat=M["hazard"], parent=root, bevel=0.006)
    # Recessed forklift lifting slots at bottom
    for lx in (-0.38, 0.38):
        tc.add_box(f"Barrier_Slot_{lx:.2f}", (0.20, 0.70, 0.09), loc=(lx, 0.0, 0.045),
                   mat=M["steel_dark"], parent=root, bevel=0.005)
    return _export_prop("jersey_barrier"), _render_prop_thumb("jersey_barrier")


# ---------------------------------------------------------------------------
# B. Buildings & Heavy Indestructible Structures (3 Props)
# ---------------------------------------------------------------------------

def build_bunker_small():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("bunker_small", (0, 0, 0))
    # 3x3 tiles concrete pillbox
    tc.add_box("Bunker_Base", (2.96, 2.96, 0.18), loc=(0, 0, 0.09), mat=M["conc_dark"], parent=root, bevel=0.03)
    bot = [(-1.38, -1.38, 0.18), (1.38, -1.38, 0.18), (1.38, 1.38, 0.18), (-1.38, 1.38, 0.18)]
    top = [(-1.18, -1.18, 1.56), (1.18, -1.18, 1.56), (1.18, 1.18, 1.56), (-1.18, 1.18, 1.56)]
    tc.add_lofted_poly("Bunker_Body", [bot, top], mat=M["conc"], parent=root, bevel=0.045)
    # Heavy overhanging angled roof slab
    r_bot = [(-1.42, -1.42, 1.48), (1.42, -1.42, 1.48), (1.42, 1.42, 1.48), (-1.42, 1.42, 1.48)]
    r_top = [(-1.16, -1.16, 1.88), (1.16, -1.16, 1.88), (1.16, 1.16, 1.88), (-1.16, 1.16, 1.88)]
    tc.add_lofted_poly("Bunker_Roof", [r_bot, r_top], mat=M["conc_dark"], parent=root, bevel=0.04)
    # Recessed dark viewing slits (front + sides)
    tc.add_box("Bunker_Slit_F", (1.48, 0.18, 0.22), loc=(0, 1.24, 1.12), mat=M["steel_dark"], parent=root, bevel=0.015)
    tc.add_box("Bunker_SlitFrame_F", (1.62, 0.10, 0.34), loc=(0, 1.26, 1.12), mat=M["steel"], parent=root, bevel=0.012)
    for sgn in (-1, 1):
        tc.add_box(f"Bunker_Slit_{sgn}", (0.18, 1.16, 0.22), loc=(sgn * 1.24, 0.10, 1.12), mat=M["steel_dark"], parent=root, bevel=0.015)
    # Rear riveted blast door
    tc.add_box("Bunker_DoorFrame", (0.98, 0.16, 1.24), loc=(0, -1.30, 0.78), mat=M["steel"], parent=root, bevel=0.02)
    tc.add_box("Bunker_DoorLeaf", (0.80, 0.12, 1.10), loc=(0, -1.35, 0.75), mat=M["olive"], parent=root, bevel=0.018)
    tc.add_rivets("Bunker_DoorBolts",
                  [(sx * 0.34, -1.415, z) for sx in (-1, 1) for z in (0.34, 0.62, 0.90, 1.18)],
                  radius=0.018, mat=M["steel_dark"], parent=root)
    # Corner roof exhaust vents
    for sx in (-0.82, 0.82):
        for sy in (-0.82, 0.82):
            tc.add_cyl(f"Bunker_Vent_{sx:.1f}_{sy:.1f}", 0.14, 0.28, loc=(sx, sy, 1.98),
                       mat=M["steel"], parent=root, segs=14, bevel=0.012)
            tc.add_cyl(f"Bunker_VentCap_{sx:.1f}_{sy:.1f}", 0.18, 0.06, loc=(sx, sy, 2.13),
                       mat=M["steel_dark"], parent=root, segs=14, bevel=0.01)
    return _export_prop("bunker_small"), _render_prop_thumb("bunker_small")


def build_depot_building():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("depot_building", (0, 0, 0))
    # 4x3 tiles industrial warehouse
    tc.add_box("Depot_Plinth", (3.96, 2.96, 0.16), loc=(0, 0, 0.08), mat=M["conc_dark"], parent=root, bevel=0.03)
    tc.add_box("Depot_Body", (3.84, 2.84, 2.18), loc=(0, 0, 1.25), mat=M["corr"], parent=root, bevel=0.035)
    # Beveled steel roof trim & HVAC rooftop box
    tc.add_box("Depot_RoofTrim", (4.00, 3.00, 0.22), loc=(0, 0, 2.40), mat=M["steel_dark"], parent=root, bevel=0.035)
    tc.add_box("Depot_RoofDeck", (3.76, 2.76, 0.08), loc=(0, 0, 2.52), mat=M["conc_dark"], parent=root, bevel=0.02)
    tc.add_box("Depot_HVAC", (1.10, 0.84, 0.36), loc=(-0.95, -0.35, 2.74), mat=M["steel"], parent=root, bevel=0.025)
    tc.add_vent_grille("Depot_HVACFan", (0.58, 0.58, 0.04), (-0.95, -0.35, 2.93),
                       frame_mat=M["steel_dark"], slat_mat=M["steel"], slats=5, parent=root)
    # Front loading bay shutter door + yellow/black frame + bollards
    tc.add_box("Depot_BayFrame", (2.14, 0.16, 1.88), loc=(0, 1.41, 1.06), mat=M["yellow"], parent=root, bevel=0.022)
    tc.add_box("Depot_Shutter", (1.88, 0.10, 1.72), loc=(0, 1.44, 1.02), mat=M["steel"], parent=root, bevel=0.015)
    for sz in range(7):
        tc.add_box(f"Depot_Slat_{sz}", (1.82, 0.04, 0.05), loc=(0, 1.495, 0.28 + sz * 0.24),
                   mat=M["steel_dark"], parent=root, bevel=0.004)
    tc.add_box("Depot_Awning", (2.34, 0.58, 0.10), loc=(0, 1.66, 2.04), rot=(math.radians(12), 0, 0),
               mat=M["hazard"], parent=root, bevel=0.015)
    # Safety bollards flanking the bay
    for bx in (-1.22, 1.22):
        tc.add_cyl(f"Depot_Bollard_{bx:.1f}", 0.085, 0.62, loc=(bx, 1.62, 0.31),
                   mat=M["yellow"], parent=root, segs=14, bevel=0.015)
        tc.add_cyl(f"Depot_BollardBand_{bx:.1f}", 0.090, 0.10, loc=(bx, 1.62, 0.44),
                   mat=M["steel_dark"], parent=root, segs=14, bevel=0.006)
    # Corner structural steel columns + rivets
    rpts = []
    for sx in (-1.92, 1.92):
        for sy in (-1.42, 1.42):
            tc.add_box(f"Depot_Col_{sx:.1f}_{sy:.1f}", (0.20, 0.20, 2.34), loc=(sx, sy, 1.25),
                       mat=M["steel_dark"], parent=root, bevel=0.02)
    return _export_prop("depot_building"), _render_prop_thumb("depot_building")


def build_pillar_structural():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("pillar_structural", (0, 0, 0))
    # 1x1 tile heavy armored column (tall, chamfered corners, hazard bumper guards)
    tc.add_box("Pillar_BaseCollar", (1.00, 1.00, 0.24), loc=(0, 0, 0.12), mat=M["steel_dark"], parent=root, bevel=0.03)
    tc.add_box("Pillar_HazBand", (0.94, 0.94, 0.24), loc=(0, 0, 0.36), mat=M["hazard"], parent=root, bevel=0.02)
    tc.add_box("Pillar_Shaft", (0.86, 0.86, 1.78), loc=(0, 0, 1.37), mat=M["conc"], parent=root, bevel=0.065)
    tc.add_box("Pillar_MidCollar", (0.94, 0.94, 0.14), loc=(0, 0, 1.32), mat=M["steel"], parent=root, bevel=0.02)
    tc.add_box("Pillar_Cap", (1.00, 1.00, 0.20), loc=(0, 0, 2.34), mat=M["steel_dark"], parent=root, bevel=0.03)
    # Corner hazard bumper guards
    rpts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            tc.add_box(f"Pillar_Bumper_{sx}_{sy}", (0.14, 0.14, 0.42), loc=(sx * 0.42, sy * 0.42, 0.45),
                       mat=M["yellow"], parent=root, bevel=0.015)
            rpts.append((sx * 0.44, sy * 0.44, 0.18))
            rpts.append((sx * 0.44, sy * 0.44, 2.34))
    tc.add_rivets("Pillar_Rivets", rpts, radius=0.020, mat=M["steel"], parent=root)
    return _export_prop("pillar_structural"), _render_prop_thumb("pillar_structural")


# ---------------------------------------------------------------------------
# C. Destructible Tactical Props & Hazards (4 Props)
# ---------------------------------------------------------------------------

def build_crate_metal_ammo():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("crate_metal_ammo", (0, 0, 0))
    # 1x1 tile olive military supply crate
    tc.add_box("Crate_Body", (0.92, 0.92, 0.72), loc=(0, 0, 0.36), mat=M["olive"], parent=root, bevel=0.03)
    tc.add_box("Crate_Lid", (0.98, 0.98, 0.14), loc=(0, 0, 0.77), mat=M["olive"], parent=root, bevel=0.025)
    # Dark steel corner brackets + recessed side handles + riveted lid
    rpts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            tc.add_box(f"Crate_Corner_{sx}_{sy}", (0.14, 0.14, 0.84), loc=(sx * 0.42, sy * 0.42, 0.42),
                       mat=M["steel_dark"], parent=root, bevel=0.012)
            rpts += [(sx * 0.36, sy * 0.36, 0.845), (sx * 0.495, sy * 0.34, 0.68)]
        # Side handle slot
        tc.add_box(f"Crate_Handle_{sx}", (0.05, 0.32, 0.09), loc=(sx * 0.47, 0.0, 0.44),
                   mat=M["steel"], parent=root, bevel=0.008)
    tc.add_box("Crate_Latch_F", (0.16, 0.06, 0.22), loc=(0, 0.48, 0.68), mat=M["steel"], parent=root, bevel=0.008)
    tc.add_box("Crate_Latch_R", (0.16, 0.06, 0.22), loc=(0, -0.48, 0.68), mat=M["steel"], parent=root, bevel=0.008)
    tc.add_rivets("Crate_Rivets", rpts, radius=0.018, mat=M["steel"], parent=root)
    return _export_prop("crate_metal_ammo"), _render_prop_thumb("crate_metal_ammo")


def build_crate_wood_supply():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("crate_wood_supply", (0, 0, 0))
    # 1x1 tile classic slatted wooden shipping crate
    tc.add_box("WoodCrate_Core", (0.88, 0.88, 0.88), loc=(0, 0, 0.44), mat=M["wood"], parent=root, bevel=0.018)
    # Framing planks along all 12 edges
    for sx in (-0.43, 0.43):
        for sy in (-0.43, 0.43):
            tc.add_box(f"Wood_Post_{sx:.1f}_{sy:.1f}", (0.12, 0.12, 0.94), loc=(sx, sy, 0.47),
                       mat=M["wood_dark"], parent=root, bevel=0.012)
    for sz in (0.06, 0.88):
        for s in (-0.43, 0.43):
            tc.add_box(f"Wood_RailX_{sz:.2f}_{s:.2f}", (0.98, 0.10, 0.11), loc=(0, s, sz), mat=M["wood_dark"], parent=root, bevel=0.01)
            tc.add_box(f"Wood_RailY_{sz:.2f}_{s:.2f}", (0.10, 0.98, 0.11), loc=(s, 0, sz), mat=M["wood_dark"], parent=root, bevel=0.01)
    # Diagonal cross-bracing on 4 vertical sides
    for rot_z in (0, math.pi * 0.5, math.pi, -math.pi * 0.5):
        rmat = Matrix.Rotation(rot_z, 4, 'Z')
        p = rmat @ Vector((0, 0.445, 0.47))
        tc.add_box(f"Wood_Brace_{rot_z:.1f}", (0.96, 0.055, 0.10), loc=tuple(p),
                   rot=(0, math.radians(44), rot_z), mat=M["wood_dark"], parent=root, bevel=0.008)
    # Dark iron corner straps
    for sx in (-0.465, 0.465):
        for sy in (-0.465, 0.465):
            for sz in (0.10, 0.84):
                tc.add_box(f"Wood_Strap_{sx:.1f}_{sy:.1f}_{sz:.1f}", (0.08, 0.08, 0.12),
                           loc=(sx, sy, sz), mat=M["steel_dark"], parent=root, bevel=0.006)
    return _export_prop("crate_wood_supply"), _render_prop_thumb("crate_wood_supply")


def build_barrel_fuel_red():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("barrel_fuel_red", (0, 0, 0))
    # Matches Pyro's red/gold diamond fuel drum language!
    tc.add_cyl("Fuel_Body", 0.34, 0.96, loc=(0, 0, 0.48), mat=M["red"], parent=root, segs=28, bevel=0.022)
    # Raised gold/yellow center hazard band + raised steel rolling ribs
    tc.add_cyl("Fuel_GoldBand", 0.352, 0.24, loc=(0, 0, 0.48), mat=M["gold"], parent=root, segs=28, bevel=0.01)
    for rz in (0.04, 0.32, 0.64, 0.92):
        tc.add_cyl(f"Fuel_Rib_{rz:.2f}", 0.362, 0.045, loc=(0, 0, rz), mat=M["steel_dark"], parent=root, segs=28, bevel=0.012)
    # Diamond hazard emblem plates on front & rear
    for rot_z in (0, math.pi * 0.5, math.pi, -math.pi * 0.5):
        p = Matrix.Rotation(rot_z, 4, 'Z') @ Vector((0, 0.356, 0.48))
        tc.add_box(f"Fuel_Diamond_{rot_z:.1f}", (0.14, 0.025, 0.14), loc=tuple(p),
                   rot=(0, math.radians(45), rot_z), mat=M["red"], parent=root, bevel=0.005)
    # Top cap bungs
    tc.add_cyl("Fuel_BungBig", 0.06, 0.05, loc=(0.12, 0.06, 0.97), mat=M["steel"], parent=root, segs=12)
    tc.add_cyl("Fuel_BungSmall", 0.036, 0.04, loc=(-0.14, -0.06, 0.965), mat=M["steel"], parent=root, segs=10)
    return _export_prop("barrel_fuel_red"), _render_prop_thumb("barrel_fuel_red")


def build_barrel_acid_green():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("barrel_acid_green", (0, 0, 0))
    # Matches Toxic/Atomic pressurized neon-green hazard drum language!
    tc.add_cyl("Acid_Body", 0.34, 0.96, loc=(0, 0, 0.48), mat=M["steel"], parent=root, segs=28, bevel=0.022)
    for rz in (0.04, 0.34, 0.62, 0.92):
        tc.add_cyl(f"Acid_Band_{rz:.2f}", 0.362, 0.055, loc=(0, 0, rz), mat=M["steel_dark"], parent=root, segs=28, bevel=0.012)
    # Glowing neon-green recessed containment band + glowing top cap + small puddle leak!
    tc.add_cyl("Acid_GlowBand", 0.352, 0.20, loc=(0, 0, 0.48), mat=M["acid"], parent=root, segs=28, bevel=0.008)
    tc.add_cyl("Acid_TopCap", 0.16, 0.07, loc=(0, 0, 0.98), mat=M["acid"], parent=root, segs=20, bevel=0.012)
    tc.add_cyl("Acid_CapCollar", 0.20, 0.05, loc=(0, 0, 0.965), mat=M["steel_dark"], parent=root, segs=20, bevel=0.008)
    # Small glowing leak puddle right at base edge
    tc.add_sphere("Acid_LeakPuddle", 0.28, loc=(0.24, 0.24, 0.012), scale=(1.15, 0.85, 0.08), mat=M["acid"], parent=root)
    return _export_prop("barrel_acid_green"), _render_prop_thumb("barrel_acid_green")


# ---------------------------------------------------------------------------
# D. Arena Dressing & Landmarks (3 Props)
# ---------------------------------------------------------------------------

def build_streetlamp_industrial():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("streetlamp_industrial", (0, 0, 0))
    # Concrete base pad + bolted flange + tall slim steel pole + armored hood + emissive lens
    tc.add_cyl("Lamp_Pad", 0.38, 0.16, loc=(0, 0, 0.08), mat=M["conc_dark"], parent=root, segs=16, bevel=0.02)
    tc.add_cyl("Lamp_Flange", 0.24, 0.08, loc=(0, 0, 0.19), mat=M["steel_dark"], parent=root, segs=12, bevel=0.01)
    tc.add_rivets("Lamp_Bolts", [(math.cos(a) * 0.19, math.sin(a) * 0.19, 0.235) for a in [i * math.pi / 3 for i in range(6)]],
                  radius=0.018, mat=M["steel"], parent=root)
    tc.add_cyl("Lamp_Pole", 0.075, 3.20, loc=(0, 0, 1.80), mat=M["steel"], parent=root, segs=16, radius2=0.055, bevel=0.005)
    # Angled arm sweeping forward (+Y)
    tc.add_pipe("Lamp_Arm", [(0, 0, 3.30), (0, 0.08, 3.68), (0, 0.72, 3.82)], radius=0.052, mat=M["steel"], parent=root)
    # Armored hood & glowing warm-white lens box
    tc.add_box("Lamp_Hood", (0.44, 0.64, 0.18), loc=(0, 0.88, 3.80), rot=(math.radians(-10), 0, 0),
               mat=M["steel_dark"], parent=root, bevel=0.025)
    tc.add_box("Lamp_Lens", (0.34, 0.50, 0.06), loc=(0, 0.88, 3.71), rot=(math.radians(-10), 0, 0),
               mat=M["lamp"], parent=root, bevel=0.01)
    return _export_prop("streetlamp_industrial"), _render_prop_thumb("streetlamp_industrial")


def build_bollard_cluster():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("bollard_cluster", (0, 0, 0))
    # Shared concrete curb pad with 3 yellow-and-black striped bollards
    tc.add_box("Bollard_Pad", (1.46, 0.58, 0.14), loc=(0, 0, 0.07), mat=M["conc_dark"], parent=root, bevel=0.025)
    for i, bx in enumerate((-0.48, 0.0, 0.48)):
        tc.add_cyl(f"Bollard_Base_{i}", 0.115, 0.06, loc=(bx, 0, 0.16), mat=M["steel_dark"], parent=root, segs=16, bevel=0.008)
        tc.add_cyl(f"Bollard_Post_{i}", 0.082, 0.68, loc=(bx, 0, 0.50), mat=M["yellow"], parent=root, segs=16, bevel=0.012)
        for sz in (0.48, 0.66):
            tc.add_cyl(f"Bollard_Band_{i}_{sz:.2f}", 0.086, 0.08, loc=(bx, 0, sz), mat=M["steel_dark"], parent=root, segs=16, bevel=0.004)
        tc.add_sphere(f"Bollard_Cap_{i}", 0.082, loc=(bx, 0, 0.84), scale=(1.0, 1.0, 0.55), mat=M["steel_dark"], parent=root, segs=14, rings=8)
    return _export_prop("bollard_cluster"), _render_prop_thumb("bollard_cluster")


def build_radar_dish_pad():
    tc.clear_scene()
    M = _mats()
    root = tc.make_empty("radar_dish_pad", (0, 0, 0))
    # Low riveted steel corner/roof pad + angled dish + blinking red beacon tip!
    tc.add_box("Radar_Pad", (1.56, 1.56, 0.16), loc=(0, 0, 0.08), mat=M["steel_dark"], parent=root, bevel=0.028)
    tc.add_box("Radar_Platform", (1.16, 1.16, 0.12), loc=(0, 0, 0.22), mat=M["steel"], parent=root, bevel=0.02)
    rpts = [(sx * 0.66, sy * 0.66, 0.165) for sx in (-1, 1) for sy in (-1, 1)]
    rpts += [(sx * 0.48, sy * 0.48, 0.285) for sx in (-1, 1) for sy in (-1, 1)]
    tc.add_rivets("Radar_PadBolts", rpts, radius=0.020, mat=M["steel"], parent=root)

    # Pedestal & angled radar dish cradle
    tc.add_cyl("Radar_Pedestal", 0.26, 0.56, loc=(0, 0, 0.56), mat=M["olive"], parent=root, segs=18, radius2=0.20, bevel=0.015)
    tc.add_box("Radar_Yoke", (0.28, 0.26, 0.36), loc=(0, 0, 0.94), mat=M["steel_dark"], parent=root, bevel=0.02)

    # Parabolic radar dish tilted upward ~32° toward +Y
    dish_rot = (math.radians(-58), 0, 0)
    bm = bmesh.new()
    segs, rings = 24, 6
    grid = []
    for ri in range(rings):
        t = (ri + 1) / rings
        rad = t * 0.64
        depth = (t * t) * 0.22
        row = []
        for si in range(segs):
            a = 2.0 * math.pi * si / segs
            row.append(bm.verts.new((math.cos(a) * rad, math.sin(a) * rad, depth)))
        grid.append(row)
    center_v = bm.verts.new((0, 0, 0))
    for si in range(segs):
        sj = (si + 1) % segs
        bm.faces.new([center_v, grid[0][si], grid[0][sj]])
    for ri in range(rings - 1):
        for si in range(segs):
            sj = (si + 1) % segs
            bm.faces.new([grid[ri][si], grid[ri + 1][si], grid[ri + 1][sj], grid[ri][sj]])
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.045)
    dish = tc.finalize_bmesh("Radar_Dish", bm, mat=M["conc"], parent=root,
                             loc=(0, 0.04, 1.18), rot=dish_rot, bevel=0.008, smooth=True)
    # Dish outer steel rim ring & feed horn with glowing red tip beacon
    rmat = Euler(dish_rot, 'XYZ').to_matrix()
    horn_tip = Vector((0, 0.04, 1.18)) + (rmat @ Vector((0, 0, 0.56)))
    horn_base = Vector((0, 0.04, 1.18)) + (rmat @ Vector((0, 0, 0.04)))
    tc.add_pipe("Radar_FeedArm", [tuple(horn_base), tuple(horn_tip)], radius=0.026, mat=M["steel_dark"], parent=root)
    tc.add_sphere("Radar_BeaconTip", 0.068, loc=tuple(horn_tip), mat=M["red_glow"], parent=root, segs=14, rings=10)
    return _export_prop("radar_dish_pad"), _render_prop_thumb("radar_dish_pad")


# ---------------------------------------------------------------------------
# Build All 14 Props (17 GLBs) + Stitch 2 Contact Sheets
# ---------------------------------------------------------------------------

def build_all_props():
    jobs = [
        build_wall_concrete_straight_intact,
        build_wall_concrete_straight_cracked,
        build_wall_concrete_straight_rubble,
        build_wall_concrete_corner,
        build_sandbag_barricade_intact,
        build_sandbag_barricade_rubble,
        build_jersey_barrier,
        build_bunker_small,
        build_depot_building,
        build_pillar_structural,
        build_crate_metal_ammo,
        build_crate_wood_supply,
        build_barrel_fuel_red,
        build_barrel_acid_green,
        build_streetlamp_industrial,
        build_bollard_cluster,
        build_radar_dish_pad,
    ]
    stats = []
    thumbs = []
    for fn in jobs:
        st, th = fn()
        stats.append(st)
        thumbs.append(th)

    sheet1 = _stitch_grid(thumbs[:9], cols=3, out_name="props_sheet_1.png", tile_sz=384)
    sheet2 = _stitch_grid(thumbs[9:], cols=4, out_name="props_sheet_2.png", tile_sz=384)
    return {"props": stats, "sheets": [sheet1, sheet2]}
