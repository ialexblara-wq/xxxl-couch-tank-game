"""
Shared procedural PBR texture generator, beveled geometry builders,
track/wheel pod builder, rigging hierarchy helpers, preview renderer,
and glTF exporter for the 10-tank 2.5D XXXL Couch Tank Game.

Coordinate convention (Blender):
  +Y = Forward  (exports to Godot 4 -Z Forward with export_yup=True)
  +X = Right    (exports to Godot 4 +X Right)
  +Z = Up       (exports to Godot 4 +Y Up)
  Ground plane = Z = 0.0
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import numpy as np

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(ROOT_DIR, "assets", "models", "tanks")
BLEND_DIR = os.path.join(ROOT_DIR, "assets", "blend", "tanks")
PREVIEWS_DIR = os.path.join(ROOT_DIR, "assets", "previews")
TEX_DIR = os.path.join(ROOT_DIR, "assets", "textures")

for _d in (MODELS_DIR, BLEND_DIR, PREVIEWS_DIR, TEX_DIR):
    os.makedirs(_d, exist_ok=True)


# ---------------------------------------------------------------------------
# Scene lifecycle (safe for live Blender MCP — never calls read_factory_settings)
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.object.select_all(action='DESELECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        if col.name != "Scene Collection":
            bpy.data.collections.remove(col, do_unlink=True)
    for datablock in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.curves,
        bpy.data.lights,
        bpy.data.cameras,
        bpy.data.images,
    ):
        for item in list(datablock):
            if item.users == 0:
                datablock.remove(item)

    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0


def get_or_create_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def link_obj(obj, col_name="Tank"):
    col = get_or_create_collection(col_name)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def make_empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, size=0.18, col_name="Tank"):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = 'ARROWS' if 'Muzzle' in name or 'VFX_' in name else 'PLAIN_AXES'
    obj.empty_display_size = size
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, 'XYZ')
    link_obj(obj, col_name)
    if parent is not None:
        obj.parent = parent
    return obj


def parent_keep(child, parent):
    """Parent child to parent preserving world transform."""
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    return child


def parent_local(child, parent):
    """Parent child directly in parent's local coordinate frame."""
    child.parent = parent
    child.matrix_parent_inverse = Matrix.Identity(4)
    return child


# ---------------------------------------------------------------------------
# Procedural Texture Synthesis (numpy -> PNG -> Blender Image)
# ---------------------------------------------------------------------------

def _value_noise(h, w, scale, seed=0):
    rng = np.random.default_rng(seed)
    gh = max(2, h // scale)
    gw = max(2, w // scale)
    grid = rng.random((gh, gw), dtype=np.float32)
    yy = np.linspace(0, gh - 1, h, dtype=np.float32)
    xx = np.linspace(0, gw - 1, w, dtype=np.float32)
    y0 = np.floor(yy).astype(np.int32)
    x0 = np.floor(xx).astype(np.int32)
    y1 = np.clip(y0 + 1, 0, gh - 1)
    x1 = np.clip(x0 + 1, 0, gw - 1)
    fy = (yy - y0)[:, None]
    fx = (xx - x0)[None, :]
    fy = fy * fy * (3.0 - 2.0 * fy)
    fx = fx * fx * (3.0 - 2.0 * fx)
    v00 = grid[y0[:, None], x0[None, :]]
    v10 = grid[y0[:, None], x1[None, :]]
    v01 = grid[y1[:, None], x0[None, :]]
    v11 = grid[y1[:, None], x1[None, :]]
    return (v00 * (1 - fx) + v10 * fx) * (1 - fy) + (v01 * (1 - fx) + v11 * fx) * fy


def _height_to_normal_rgba(height, strength=2.2):
    """Convert HxW float32 heightfield [0..1] to tangent-space OpenGL normal RGBA."""
    # Central differences with periodic wrap so tileable textures remain seamless
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    # In Blender/glTF OpenGL tangent space: +X right, +Y up (array row decreases going up!)
    nx = -dx
    ny = dy
    nz = np.ones_like(height)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([nx * inv_len * 0.5 + 0.5,
                    ny * inv_len * 0.5 + 0.5,
                    nz * inv_len * 0.5 + 0.5], axis=-1)
    alpha = np.ones((*height.shape, 1), dtype=np.float32)
    return np.concatenate([rgb, alpha], axis=-1).astype(np.float32)


def _save_rgba_png(name, rgba, colorspace='sRGB'):
    """Save HxWx4 float32 [0..1] array to PNG in TEX_DIR and return loaded Blender Image."""
    path = os.path.join(TEX_DIR, f"{name}.png")
    h, w, _ = rgba.shape
    img = bpy.data.images.get(name)
    if img is not None:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True)
    # Blender image pixels are bottom-to-top
    img.pixels.foreach_set(np.flipud(np.clip(rgba, 0.0, 1.0)).ravel().astype(np.float32))
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    img.pack()
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def get_pbr_armor_maps(key, base_rgb, base_roughness=0.45, grime_amount=0.18,
                       panel_lines=True, seed=42, normal_strength=2.6):
    """
    Generate synchronized tileable PBR maps (512x512) for clean projector-readable armor:
      - BaseColor (sRGB): clean solid paint (~65% less mottled noise!) + crisp dark panel seams + subtle bevel highlight
      - Roughness (Non-Color): slight sheen on worn edges, slightly matte in seams
      - Normal (Non-Color): indented V-groove armor panel seams + micro-domed corner rivets
    """
    bc_name = f"tex_armor_{key}_bc"
    rg_name = f"tex_armor_{key}_rg"
    nm_name = f"tex_armor_{key}_nm"
    ex_bc = bpy.data.images.get(bc_name)
    ex_rg = bpy.data.images.get(rg_name)
    ex_nm = bpy.data.images.get(nm_name)
    if ex_bc is not None and ex_rg is not None and ex_nm is not None:
        return ex_bc, ex_rg, ex_nm

    h = w = 512
    # Very gentle low-frequency variation (toned down ~65% vs previous cloudy look)
    n1 = _value_noise(h, w, 64, seed)
    n2 = _value_noise(h, w, 16, seed + 7)
    n3 = _value_noise(h, w, 4, seed + 13)
    subtle_fbm = 0.45 * n1 + 0.35 * n2 + 0.20 * n3 - 0.5  # centered [-0.5..0.5]
    # Scale grime way down for crisp solid projector colors
    eff_grime = grime_amount * 0.32

    base = np.array(base_rgb, dtype=np.float32)
    # Build heightfield starting near 0.72 so seams carve down and corner rivets bump up
    height = np.full((h, w), 0.72, dtype=np.float32) + subtle_fbm * 0.035

    seam_mask = np.zeros((h, w), dtype=np.float32)
    bevel_hi = np.zeros((h, w), dtype=np.float32)
    rivet_mask = np.zeros((h, w), dtype=np.float32)

    if panel_lines:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
        # Clean 2x2 rectangular armor plating layout (staggered horizontal seam looks great on tanks)
        # Primary seams at x=0.0/0.5, y=0.0/0.5
        dx_seam = np.minimum(np.abs((xx * 2.0) % 1.0), 1.0 - np.abs((xx * 2.0) % 1.0)) * 0.5
        dy_seam = np.minimum(np.abs((yy * 2.0) % 1.0), 1.0 - np.abs((yy * 2.0) % 1.0)) * 0.5
        d_seam = np.minimum(dx_seam, dy_seam)

        # Crisp recessed V-groove seam (~3 px half-width at 512)
        seam_w = 0.0055
        groove = np.clip(1.0 - d_seam / seam_w, 0.0, 1.0)
        seam_mask = groove * groove
        height -= seam_mask * 0.42

        # Subtle bright specular chamfer just outside each seam (catches directional light)
        edge_band = np.clip(1.0 - np.abs(d_seam - seam_w * 1.65) / (seam_w * 0.9), 0.0, 1.0)
        bevel_hi = edge_band * 0.35

        # Slight per-plate tonal shift (+/- 2.5%) for authentic bolted steel plate separation
        plate_id = (np.floor(xx * 2.0) * 2.0 + np.floor(yy * 2.0)).astype(np.int32)
        plate_tint = np.take(np.array([-0.024, 0.018, 0.014, -0.016], dtype=np.float32), plate_id % 4)
        base_var = plate_tint[..., None]
        height += (plate_tint * 0.45)

        # Subtle small domed panel-corner rivets (inside each of the 4 plates)
        fx = (xx * 2.0) % 1.0
        fy = (yy * 2.0) % 1.0
        inset = 0.065
        for rx in (inset, 1.0 - inset):
            for ry in (inset, 1.0 - inset):
                r_dist = np.sqrt((fx - rx) ** 2 + (fy - ry) ** 2)
                dome = np.clip(1.0 - (r_dist / 0.021) ** 2, 0.0, 1.0)
                rivet_mask = np.maximum(rivet_mask, dome)
        height += rivet_mask * 0.24
    else:
        base_var = 0.0

    # Clean solid BaseColor with subtle plate separation, crisp dark panel lines & edge highlight
    rgb = base[None, None, :] * (1.0 + subtle_fbm[..., None] * eff_grime * 2.0 + base_var)
    # Darken seam grooves cleanly (never muddy black—deep shaded tint of armor color)
    seam_color = base[None, None, :] * 0.28
    rgb = rgb * (1.0 - seam_mask[..., None] * 0.85) + seam_color * (seam_mask[..., None] * 0.85)
    # Lightly highlight chamfered edges and rivet crowns
    rgb = rgb + bevel_hi[..., None] * 0.055 + rivet_mask[..., None] * 0.028
    rgb = np.clip(rgb, 0.0, 1.0)
    alpha = np.ones((h, w, 1), dtype=np.float32)
    img_bc = _save_rgba_png(bc_name, np.concatenate([rgb, alpha], axis=-1), colorspace='sRGB')

    # Clean calibrated Roughness map (smoother along bevel edges/rivets, matter inside seams)
    rough = (
        np.full((h, w), base_roughness, dtype=np.float32)
        + subtle_fbm * 0.06
        + seam_mask * 0.24
        - bevel_hi * 0.14
        - rivet_mask * 0.10
    )
    rough = np.clip(rough, 0.10, 0.96)
    rg_rgba = np.concatenate([rough[..., None], rough[..., None], rough[..., None], alpha], axis=-1)
    img_rg = _save_rgba_png(rg_name, rg_rgba, colorspace='Non-Color')

    # Tangent-space OpenGL Normal map from synchronized heightfield
    nm_rgba = _height_to_normal_rgba(height, strength=normal_strength)
    img_nm = _save_rgba_png(nm_name, nm_rgba, colorspace='Non-Color')
    return img_bc, img_rg, img_nm


def get_weathered_armor_tex(key, base_rgb, grime_amount=0.18, seed=42):
    bc, _, _ = get_pbr_armor_maps(key, base_rgb, grime_amount=grime_amount, panel_lines=False, seed=seed)
    return bc


def get_hazard_stripe_tex(color_a=(0.95, 0.72, 0.08), color_b=(0.10, 0.10, 0.12), freq=6.0, chevron=False):
    name = f"tex_hazard_{'chev' if chevron else 'diag'}"
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    h = w = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    if chevron:
        phase = (np.abs(xx - 0.5) * 2.0 + yy) * freq
    else:
        phase = (xx + yy) * freq
    mask = ((np.floor(phase) % 2) == 0).astype(np.float32)
    n = _value_noise(h, w, 32, 101)
    ca = np.array(color_a, dtype=np.float32)
    cb = np.array(color_b, dtype=np.float32)
    rgb = ca * mask[..., None] + cb * (1.0 - mask[..., None])
    # Toned-down crisp industrial wear (~65% cleaner)
    rgb *= (0.95 + 0.08 * n[..., None])
    alpha = np.ones((h, w, 1), dtype=np.float32)
    return _save_rgba_png(name, np.concatenate([rgb, alpha], axis=-1), colorspace='sRGB')


def get_trefoil_tex(bg_rgb=(0.30, 0.53, 0.67), fg_rgb=(0.98, 0.86, 0.12)):
    name = "tex_radiation_trefoil"
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    h = w = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = (w - 1) * 0.5, (h - 1) * 0.5
    dx = (xx - cx) / (w * 0.5)
    dy = (yy - cy) / (h * 0.5)
    r = np.sqrt(dx * dx + dy * dy)
    ang = (np.degrees(np.arctan2(-dy, dx)) + 360.0) % 360.0

    # 3 blades: centered at 30, 150, 270 deg (top pair + bottom blade flipped like classic trefoil)
    # In image coords -dy is up, so 90=up, 270=down. Match reference: two upper-side blades, one lower blade.
    blade_mask = np.zeros((h, w), dtype=np.float32)
    for center_deg in (30.0, 150.0, 270.0):
        diff = np.abs(((ang - center_deg + 180.0) % 360.0) - 180.0)
        blade_mask = np.maximum(blade_mask, ((diff <= 30.0) & (r >= 0.22) & (r <= 0.78)).astype(np.float32))
    dot_mask = (r <= 0.14).astype(np.float32)
    symbol = np.clip(blade_mask + dot_mask, 0.0, 1.0)
    # Subtle outline dark ring for readability
    outline = np.zeros((h, w), dtype=np.float32)
    for center_deg in (30.0, 150.0, 270.0):
        diff = np.abs(((ang - center_deg + 180.0) % 360.0) - 180.0)
        outline = np.maximum(outline, ((diff <= 33.5) & (r >= 0.19) & (r <= 0.815)).astype(np.float32))
    outline = np.clip(np.maximum(outline, (r <= 0.17).astype(np.float32)) - symbol, 0.0, 1.0)

    rgb = np.zeros((h, w, 3), dtype=np.float32)
    rgb[:] = np.array(bg_rgb, dtype=np.float32)
    rgb = rgb * (1.0 - outline[..., None]) + np.array((0.08, 0.12, 0.15), dtype=np.float32) * outline[..., None]
    rgb = rgb * (1.0 - symbol[..., None]) + np.array(fg_rgb, dtype=np.float32) * symbol[..., None]
    # Transparent outside symbol+outline so it can sit cleanly on any surface
    alpha = np.clip(symbol + outline, 0.0, 1.0)[..., None]
    return _save_rgba_png(name, np.concatenate([rgb, alpha], axis=-1))


def get_boomerang_stripe_tex():
    name = "tex_boomerang_stripes"
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing
    h = w = 256
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / float(w)
    red = np.array((0.82, 0.14, 0.12), dtype=np.float32)
    yel = np.array((0.97, 0.80, 0.18), dtype=np.float32)
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    rgb[:] = red
    # Bright yellow stripes near both tips
    stripe = (((yy > 0.14) & (yy < 0.25)) | ((yy > 0.75) & (yy < 0.86))).astype(np.float32)
    rgb = rgb * (1.0 - stripe[..., None]) + yel * stripe[..., None]
    alpha = np.ones((h, w, 1), dtype=np.float32)
    return _save_rgba_png(name, np.concatenate([rgb, alpha], axis=-1))


# ---------------------------------------------------------------------------
# PBR Materials (glTF 2.0 compatible Principled BSDF)
# ---------------------------------------------------------------------------

def _new_principled(name):
    mat = bpy.data.materials.get(name)
    if mat is not None:
        bpy.data.materials.remove(mat)
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (400, 0)
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 0)
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat, nt, bsdf


def make_paint_mat(name, rgb, metallic=0.22, roughness=0.46, grime=0.18, seed=42, panel_lines=True):
    # Auto-disable panel lines on soft cloth/fabric materials (hat, bandana, ninja headband)
    nl = name.lower()
    if any(k in nl for k in ("hat", "cloth", "red", "bandana")) and metallic < 0.08:
        panel_lines = False
    mat, nt, bsdf = _new_principled(name)
    img_bc, img_rg, img_nm = get_pbr_armor_maps(
        name, rgb, base_roughness=roughness, grime_amount=grime,
        panel_lines=panel_lines, seed=seed, normal_strength=2.5 if panel_lines else 0.7
    )
    tex_bc = nt.nodes.new('ShaderNodeTexImage')
    tex_bc.location = (-360, 220)
    tex_bc.image = img_bc
    nt.links.new(tex_bc.outputs['Color'], bsdf.inputs['Base Color'])

    tex_rg = nt.nodes.new('ShaderNodeTexImage')
    tex_rg.location = (-360, -20)
    tex_rg.image = img_rg
    nt.links.new(tex_rg.outputs['Color'], bsdf.inputs['Roughness'])

    tex_nm = nt.nodes.new('ShaderNodeTexImage')
    tex_nm.location = (-560, -280)
    tex_nm.image = img_nm
    nm_node = nt.nodes.new('ShaderNodeNormalMap')
    nm_node.location = (-240, -280)
    nm_node.inputs['Strength'].default_value = 0.85 if panel_lines else 0.30
    nt.links.new(tex_nm.outputs['Color'], nm_node.inputs['Color'])
    nt.links.new(nm_node.outputs['Normal'], bsdf.inputs['Normal'])

    bsdf.inputs['Metallic'].default_value = metallic
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.06
    if 'Coat Roughness' in bsdf.inputs:
        bsdf.inputs['Coat Roughness'].default_value = 0.38
    return mat


def make_metal_mat(name, rgb=(0.45, 0.47, 0.50), metallic=0.82, roughness=0.34, grime=0.12, seed=77):
    return make_paint_mat(name, rgb, metallic=metallic, roughness=roughness, grime=grime, seed=seed, panel_lines=False)


def make_rubber_mat(name="Mat_Rubber", rgb=(0.13, 0.13, 0.14), roughness=0.82):
    mat, nt, bsdf = _new_principled(name)
    img_bc, img_rg, img_nm = get_pbr_armor_maps(
        name, rgb, base_roughness=roughness, grime_amount=0.10,
        panel_lines=False, seed=99, normal_strength=0.6
    )
    tex_bc = nt.nodes.new('ShaderNodeTexImage')
    tex_bc.location = (-340, 180)
    tex_bc.image = img_bc
    nt.links.new(tex_bc.outputs['Color'], bsdf.inputs['Base Color'])
    tex_rg = nt.nodes.new('ShaderNodeTexImage')
    tex_rg.location = (-340, -60)
    tex_rg.image = img_rg
    nt.links.new(tex_rg.outputs['Color'], bsdf.inputs['Roughness'])
    bsdf.inputs['Metallic'].default_value = 0.05
    return mat


def make_emissive_mat(name, rgb=(0.2, 0.9, 1.0), strength=4.0, base_rgb=None, roughness=0.18):
    mat, nt, bsdf = _new_principled(name)
    bsdf.inputs['Base Color'].default_value = (*(base_rgb or rgb), 1.0)
    bsdf.inputs['Metallic'].default_value = 0.0
    bsdf.inputs['Roughness'].default_value = roughness
    if 'Emission Color' in bsdf.inputs:
        bsdf.inputs['Emission Color'].default_value = (*rgb, 1.0)
        bsdf.inputs['Emission Strength'].default_value = strength
    return mat


def make_glass_mat(name, rgb=(0.72, 0.95, 0.85), alpha=0.34, roughness=0.08, ior=1.45):
    mat, nt, bsdf = _new_principled(name)
    bsdf.inputs['Base Color'].default_value = (*rgb, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.0
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['IOR'].default_value = ior
    bsdf.inputs['Alpha'].default_value = alpha
    if hasattr(mat, 'blend_method'):
        try:
            mat.blend_method = 'BLEND'
        except Exception:
            pass
    return mat


def make_image_mat(name, image, metallic=0.18, roughness=0.45, alpha_clip=False):
    mat, nt, bsdf = _new_principled(name)
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.location = (-320, 120)
    tex.image = image
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    if alpha_clip:
        nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
        if hasattr(mat, 'blend_method'):
            try:
                mat.blend_method = 'CLIP'
            except Exception:
                pass
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    return mat


# ---------------------------------------------------------------------------
# UV Projection + Mesh Finishing Helpers
# ---------------------------------------------------------------------------

def apply_box_uv(bm, scale=0.65):
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u + 0.5, v + 0.5)


def finalize_bmesh(name, bm, mat=None, parent=None, loc=(0, 0, 0), rot=(0, 0, 0),
                   bevel=0.0, bevel_segs=2, smooth=False, uv_scale=0.65, col_name="Tank"):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0.0:
        edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0.0) > math.radians(22)]
        if edges:
            bmesh.ops.bevel(
                bm, geom=edges, offset=bevel, segments=bevel_segs,
                affect='EDGES', clamp_overlap=True, profile=0.55
            )
    apply_box_uv(bm, scale=uv_scale)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, 'XYZ')
    if mat is not None:
        obj.data.materials.append(mat)
    link_obj(obj, col_name)
    if parent is not None:
        parent_local(obj, parent)
    return obj


# ---------------------------------------------------------------------------
# High-Craft Geometry Primitives
# ---------------------------------------------------------------------------

def add_box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None,
            bevel=0.025, bevel_segs=2, smooth=False, uv_scale=0.65):
    bm = bmesh.new()
    sx, sy, sz = size
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
    return finalize_bmesh(name, bm, mat=mat, parent=parent, loc=loc, rot=rot,
                          bevel=bevel, bevel_segs=bevel_segs, smooth=smooth, uv_scale=uv_scale)


def add_extruded_profile_x(name, pts_yz, width, loc=(0, 0, 0), rot=(0, 0, 0),
                           mat=None, parent=None, bevel=0.025, bevel_segs=2, smooth=False, uv_scale=0.65):
    """Extrude a 2D (y, z) polygon symmetrically along X by `width`."""
    bm = bmesh.new()
    hw = width * 0.5
    left = [bm.verts.new((-hw, y, z)) for (y, z) in pts_yz]
    right = [bm.verts.new((hw, y, z)) for (y, z) in pts_yz]
    bm.faces.new(list(reversed(left)))
    bm.faces.new(right)
    n = len(pts_yz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([left[i], left[j], right[j], right[i]])
    return finalize_bmesh(name, bm, mat=mat, parent=parent, loc=loc, rot=rot,
                          bevel=bevel, bevel_segs=bevel_segs, smooth=smooth, uv_scale=uv_scale)


def add_lofted_poly(name, rings, mat=None, parent=None, loc=(0, 0, 0), rot=(0, 0, 0),
                    bevel=0.02, bevel_segs=2, smooth=False, uv_scale=0.65, cap=True):
    """Loft a list of 3D rings (each ring must have equal vertex count)."""
    bm = bmesh.new()
    b_rings = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(b_rings[0])
    for ri in range(len(b_rings) - 1):
        r0, r1 = b_rings[ri], b_rings[ri + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([r0[i], r0[j], r1[j], r1[i]])
    if cap:
        bm.faces.new(list(reversed(b_rings[0])))
        bm.faces.new(b_rings[-1])
    return finalize_bmesh(name, bm, mat=mat, parent=parent, loc=loc, rot=rot,
                          bevel=bevel, bevel_segs=bevel_segs, smooth=smooth, uv_scale=uv_scale)


def add_cyl(name, radius, depth, loc=(0, 0, 0), rot=(0, 0, 0), segs=24,
            mat=None, parent=None, bevel=0.008, bevel_segs=1, smooth=True, radius2=None, uv_scale=0.65):
    bm = bmesh.new()
    r2 = radius if radius2 is None else radius2
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius, radius2=r2, depth=depth
    )
    return finalize_bmesh(name, bm, mat=mat, parent=parent, loc=loc, rot=rot,
                          bevel=bevel, bevel_segs=bevel_segs, smooth=smooth, uv_scale=uv_scale)


def add_cyl_y(name, radius, length, loc=(0, 0, 0), rot=(0, 0, 0), segs=24,
              mat=None, parent=None, bevel=0.008, smooth=True, radius2=None, offset_fwd=False):
    """Cylinder oriented along +Y axis. If offset_fwd=True, base starts at loc and extends +Y."""
    lx, ly, lz = loc
    if offset_fwd:
        ly += length * 0.5
    rx, ry, rz = rot
    return add_cyl(name, radius, length, loc=(lx, ly, lz),
                   rot=(rx - math.pi * 0.5, ry, rz), segs=segs,
                   mat=mat, parent=parent, bevel=bevel, smooth=smooth, radius2=radius2)


def add_cyl_x(name, radius, length, loc=(0, 0, 0), segs=20, mat=None, parent=None, bevel=0.006, smooth=True):
    return add_cyl(name, radius, length, loc=loc, rot=(0, math.pi * 0.5, 0),
                   segs=segs, mat=mat, parent=parent, bevel=bevel, smooth=smooth)


def add_sphere(name, radius, loc=(0, 0, 0), scale=(1, 1, 1), segs=16, rings=10,
               mat=None, parent=None, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius,
                              matrix=Matrix.Diagonal((*scale, 1.0)))
    return finalize_bmesh(name, bm, mat=mat, parent=parent, loc=loc, bevel=0.0, smooth=smooth)


def add_pipe(name, points, radius=0.045, bevel_res=6, mat=None, parent=None, col_name="Tank"):
    curve = bpy.data.curves.new(name + "_Crv", type='CURVE')
    curve.dimensions = '3D'
    curve.resolution_u = 10
    curve.bevel_depth = radius
    curve.bevel_resolution = bevel_res
    curve.use_fill_caps = True
    spline = curve.splines.new('NURBS')
    spline.points.add(len(points) - 1)
    for i, p in enumerate(points):
        spline.points[i].co = (p[0], p[1], p[2], 1.0)
    spline.use_endpoint_u = True
    spline.order_u = min(4, len(points))

    temp_obj = bpy.data.objects.new(name + "_Tmp", curve)
    link_obj(temp_obj, col_name)
    # Convert curve to mesh cleanly
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = temp_obj.evaluated_get(deps)
    mesh = bpy.data.meshes.new_from_object(eval_obj)
    mesh.name = name
    for p in mesh.polygons:
        p.use_smooth = True
    bpy.data.objects.remove(temp_obj, do_unlink=True)
    bpy.data.curves.remove(curve)

    # Box UV
    bm = bmesh.new()
    bm.from_mesh(mesh)
    apply_box_uv(bm, scale=0.8)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        obj.data.materials.append(mat)
    link_obj(obj, col_name)
    if parent is not None:
        parent_local(obj, parent)
    return obj


def add_decal_quad(name, width, height, loc, rot, mat, parent=None):
    """Flat quad facing local +Y, mapped cleanly [0..1] UV for logos/trefoils/chevrons."""
    bm = bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    v0 = bm.verts.new((-hw, 0, -hh))
    v1 = bm.verts.new((hw, 0, -hh))
    v2 = bm.verts.new((hw, 0, hh))
    v3 = bm.verts.new((-hw, 0, hh))
    f = bm.faces.new([v0, v1, v2, v3])
    uv_layer = bm.loops.layers.uv.verify()
    uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    for loop, uv in zip(f.loops, uvs):
        loop[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot, 'XYZ')
    obj.data.materials.append(mat)
    link_obj(obj, "Tank")
    if parent is not None:
        parent_local(obj, parent)
    return obj


def add_headlight(name, loc, body_mat, lens_mat, parent=None, scale=1.0, square=False):
    grp = []
    if square:
        grp.append(add_box(f"{name}_Housing", (0.14 * scale, 0.10 * scale, 0.11 * scale),
                           loc=loc, mat=body_mat, parent=parent, bevel=0.012))
        grp.append(add_box(f"{name}_Lens", (0.10 * scale, 0.03 * scale, 0.075 * scale),
                           loc=(loc[0], loc[1] + 0.048 * scale, loc[2]), mat=lens_mat, parent=parent, bevel=0.004))
    else:
        grp.append(add_cyl_y(f"{name}_Housing", 0.068 * scale, 0.10 * scale,
                             loc=loc, mat=body_mat, parent=parent, bevel=0.008, segs=16))
        grp.append(add_cyl_y(f"{name}_Lens", 0.050 * scale, 0.025 * scale,
                             loc=(loc[0], loc[1] + 0.045 * scale, loc[2]), mat=lens_mat, parent=parent, bevel=0.004, segs=16))
    return grp


def add_tow_hook(name, loc, mat, parent=None, facing=1.0):
    pts = [
        (loc[0] - 0.055, loc[1], loc[2] + 0.05),
        (loc[0] - 0.055, loc[1] + 0.08 * facing, loc[2] + 0.02),
        (loc[0], loc[1] + 0.105 * facing, loc[2] - 0.04),
        (loc[0] + 0.055, loc[1] + 0.08 * facing, loc[2] + 0.02),
        (loc[0] + 0.055, loc[1], loc[2] + 0.05),
    ]
    return add_pipe(name, pts, radius=0.022, bevel_res=4, mat=mat, parent=parent)


def add_antenna(name, loc, height=0.72, mat=None, tip_mat=None, parent=None, tilt=(0, 0, 0)):
    add_cyl(f"{name}_Base", 0.045, 0.07, loc=(loc[0], loc[1], loc[2] + 0.03),
            mat=mat, parent=parent, segs=12, bevel=0.005)
    add_cyl(f"{name}_Rod", 0.013, height, loc=(loc[0], loc[1], loc[2] + height * 0.5 + 0.05),
            rot=tilt, mat=mat, parent=parent, segs=8, bevel=0.0, radius2=0.008)
    if tip_mat is not None:
        add_sphere(f"{name}_Tip", 0.036, loc=(loc[0], loc[1], loc[2] + height + 0.06),
                   mat=tip_mat, parent=parent, segs=12, rings=8)


def add_hatch(name, loc, radius=0.22, height=0.06, mat=None, rim_mat=None, parent=None):
    add_cyl(f"{name}_Rim", radius * 1.12, height * 0.7, loc=loc,
            mat=rim_mat or mat, parent=parent, segs=20, bevel=0.008)
    add_cyl(f"{name}_Lid", radius, height, loc=(loc[0], loc[1], loc[2] + height * 0.45),
            mat=mat, parent=parent, segs=20, bevel=0.012)
    add_box(f"{name}_Handle", (radius * 0.55, 0.035, 0.032),
            loc=(loc[0], loc[1] - radius * 0.35, loc[2] + height * 1.05),
            mat=rim_mat or mat, parent=parent, bevel=0.005)


def add_vent_grille(name, size, loc, rot=(0, 0, 0), frame_mat=None, slat_mat=None, slats=5, parent=None):
    sx, sy, sz = size
    add_box(f"{name}_Frame", size, loc=loc, rot=rot, mat=frame_mat, parent=parent, bevel=0.012)
    for i in range(slats):
        t = (i + 0.5) / slats - 0.5
        add_box(f"{name}_Slat_{i}", (sx * 0.84, sy * 0.10, sz * 0.45),
                loc=(loc[0], loc[1] + t * sy * 0.82, loc[2] + sz * 0.48),
                rot=rot, mat=slat_mat, parent=parent, bevel=0.003)


def add_rivets(name, positions, radius=0.020, mat=None, parent=None):
    bm = bmesh.new()
    for p in positions:
        bmesh.ops.create_icosphere(
            bm, subdivisions=1, radius=radius,
            matrix=Matrix.Translation(Vector(p))
        )
    return finalize_bmesh(name, bm, mat=mat, parent=parent, bevel=0.0, smooth=True)


# ---------------------------------------------------------------------------
# Chunky Track & Road Wheel Assembly Builder
# ---------------------------------------------------------------------------

def _resample_closed_loop(pts, count):
    """Resample a closed 2D polyline to `count` evenly spaced points."""
    segs = []
    total = 0.0
    n = len(pts)
    for i in range(n):
        p0, p1 = pts[i], pts[(i + 1) % n]
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        segs.append((p0, p1, L, total))
        total += L
    out = []
    step = total / count
    si = 0
    for k in range(count):
        d = k * step
        while si < n - 1 and segs[si][3] + segs[si][2] < d:
            si += 1
        p0, p1, L, s0 = segs[si]
        t = 0.0 if L < 1e-6 else (d - s0) / L
        out.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))
    return out


def build_track_side(prefix, x_center, y_min, y_max, track_width=0.40, track_height=0.58,
                     n_road_wheels=5, wheel_mat=None, hub_mat=None, track_mat=None,
                     parent=None, tread_thickness=0.075, n_links=None,
                     front_raise=0.22, rear_raise=0.22):
    """
    Build one complete side track assembly resting squarely at Z = 0.0.
    Creates road wheels with recessed rims & hubs, raised front idler & rear drive sprocket,
    continuous inner track band, and individual outer grouser tread blocks.
    """
    length = y_max - y_min
    z_bot = tread_thickness
    r_idler = min(track_height * 0.34, 0.21)
    r_sprocket = min(track_height * 0.34, 0.21)
    y_idler = y_max - r_idler - tread_thickness
    y_sprocket = y_min + r_sprocket + tread_thickness
    z_idler = z_bot + r_idler + front_raise
    z_sprocket = z_bot + r_sprocket + rear_raise

    # Road wheel spacing along the flat bottom run (clean clearance from idler/sprocket)
    flat_y0 = y_min + min(0.56, length * 0.24)
    flat_y1 = y_max - min(0.56, length * 0.24)
    max_r_by_span = (flat_y1 - flat_y0) / max(1, (n_road_wheels - 1) * 2.22) if n_road_wheels > 1 else track_height * 0.34
    r_road = min(track_height * 0.33, 0.185, max_r_by_span)
    z_road = z_bot + r_road
    if n_road_wheels == 1:
        ys_road = [(flat_y0 + flat_y1) * 0.5]
    else:
        ys_road = [flat_y0 + (flat_y1 - flat_y0) * i / (n_road_wheels - 1) for i in range(n_road_wheels)]

    # Build wheels
    for i, yw in enumerate(ys_road):
        add_cyl_x(f"{prefix}_RoadWheel_{i}", r_road, track_width * 0.86,
                  loc=(x_center, yw, z_road), segs=20, mat=track_mat, parent=parent, bevel=0.008)
        add_cyl_x(f"{prefix}_RoadRim_{i}", r_road * 0.78, track_width * 0.90,
                  loc=(x_center, yw, z_road), segs=18, mat=wheel_mat, parent=parent, bevel=0.010)
        add_cyl_x(f"{prefix}_RoadHub_{i}", r_road * 0.30, track_width * 0.98,
                  loc=(x_center, yw, z_road), segs=12, mat=hub_mat or wheel_mat, parent=parent, bevel=0.008)

    # Front Idler & Rear Sprocket
    for tag, yw, zw, rad in (("Idler", y_idler, z_idler, r_idler), ("Sprocket", y_sprocket, z_sprocket, r_sprocket)):
        add_cyl_x(f"{prefix}_{tag}", rad, track_width * 0.88,
                  loc=(x_center, yw, zw), segs=18, mat=wheel_mat, parent=parent, bevel=0.010)
        add_cyl_x(f"{prefix}_{tag}Hub", rad * 0.42, track_width * 0.98,
                  loc=(x_center, yw, zw), segs=12, mat=hub_mat or wheel_mat, parent=parent, bevel=0.008)

    # Closed YZ centerline loop wrapping around road wheels, idler, sprocket
    pts = []
    # Bottom run (rear to front)
    pts.append((ys_road[0], z_bot * 0.5))
    pts.append((ys_road[-1], z_bot * 0.5))
    # Front idler arc
    for k in range(1, 7):
        a = -math.pi * 0.5 + (math.pi * k / 6.0)
        # Keep slight upward angle
        pts.append((y_idler + math.cos(a) * (r_idler + tread_thickness * 0.55),
                    z_idler + math.sin(a) * (r_idler + tread_thickness * 0.55)))
    # Top return run (front to rear)
    z_top = max(z_idler + r_idler, z_sprocket + r_sprocket) + tread_thickness * 0.5
    pts.append((y_idler - 0.08, z_top))
    pts.append((y_sprocket + 0.08, z_top))
    # Rear sprocket arc
    for k in range(1, 7):
        a = math.pi * 0.5 + (math.pi * k / 6.0)
        pts.append((y_sprocket + math.cos(a) * (r_sprocket + tread_thickness * 0.55),
                    z_sprocket + math.sin(a) * (r_sprocket + tread_thickness * 0.55)))

    # Solid inner belt mesh by lofting rectangular cross-section along closed loop
    n_belt = len(pts)
    bm = bmesh.new()
    hw = track_width * 0.5
    ht = tread_thickness * 0.48
    rings = []
    for i in range(n_belt):
        p_prev = pts[(i - 1) % n_belt]
        p_cur = pts[i]
        p_next = pts[(i + 1) % n_belt]
        ty = p_next[0] - p_prev[0]
        tz = p_next[1] - p_prev[1]
        tlen = max(1e-6, math.hypot(ty, tz))
        ty /= tlen
        tz /= tlen
        # Outward normal for CCW loop in (y,z): (tz, -ty)
        ny, nz = tz, -ty
        # Ensure normal points away from loop center
        cy = (y_min + y_max) * 0.5
        cz = (z_bot + z_top) * 0.5
        if ny * (p_cur[0] - cy) + nz * (p_cur[1] - cz) < 0:
            ny, nz = -ny, -nz
        r = [
            bm.verts.new((x_center - hw, p_cur[0] - ny * ht, max(0.0, p_cur[1] - nz * ht))),
            bm.verts.new((x_center + hw, p_cur[0] - ny * ht, max(0.0, p_cur[1] - nz * ht))),
            bm.verts.new((x_center + hw, p_cur[0] + ny * ht, max(0.0, p_cur[1] + nz * ht))),
            bm.verts.new((x_center - hw, p_cur[0] + ny * ht, max(0.0, p_cur[1] + nz * ht))),
        ]
        rings.append(r)
    for i in range(n_belt):
        r0, r1 = rings[i], rings[(i + 1) % n_belt]
        for k in range(4):
            kn = (k + 1) % 4
            bm.faces.new([r0[k], r0[kn], r1[kn], r1[k]])
    finalize_bmesh(f"{prefix}_Belt", bm, mat=track_mat, parent=parent, bevel=0.005, smooth=False)

    # Individual raised grouser tread pads around the loop
    if n_links is None:
        n_links = max(24, int(length * 14))
    sample_pts = _resample_closed_loop(pts, n_links)
    bm_pads = bmesh.new()
    pad_w = track_width * 0.96
    pad_l = (length / n_links) * 1.15
    pad_h = 0.042
    cy = (y_min + y_max) * 0.5
    cz = (z_bot + z_top) * 0.5
    for i in range(n_links):
        p_prev = sample_pts[(i - 1) % n_links]
        p_cur = sample_pts[i]
        p_next = sample_pts[(i + 1) % n_links]
        ty = p_next[0] - p_prev[0]
        tz = p_next[1] - p_prev[1]
        tlen = max(1e-6, math.hypot(ty, tz))
        ty /= tlen
        tz /= tlen
        ny, nz = tz, -ty
        if ny * (p_cur[0] - cy) + nz * (p_cur[1] - cz) < 0:
            ny, nz = -ny, -nz
        ang_x = math.atan2(tz, ty)
        py = p_cur[0] + ny * (tread_thickness * 0.50)
        pz = max(pad_h * 0.45, p_cur[1] + nz * (tread_thickness * 0.50))
        mat_xform = (
            Matrix.Translation((x_center, py, pz))
            @ Matrix.Rotation(ang_x, 4, 'X')
            @ Matrix.Diagonal((pad_w, pad_l, pad_h, 1.0))
        )
        bmesh.ops.create_cube(bm_pads, size=1.0, matrix=mat_xform)
    finalize_bmesh(f"{prefix}_Grousers", bm_pads, mat=track_mat, parent=parent, bevel=0.0, smooth=False)


# ---------------------------------------------------------------------------
# Studio Preview Renderer (2x2 Ortho Turnaround + 3/4 Hero Sheet)
# ---------------------------------------------------------------------------

def _get_bounds_world(objs):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != 'MESH':
            continue
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)
    center = (mins + maxs) * 0.5
    size = maxs - mins
    return mins, maxs, center, size


def _setup_studio_lighting(center, max_dim):
    # Remove previous preview lights/floor
    for name in ("_PreviewKey", "_PreviewFill", "_PreviewRim", "_PreviewFloor", "_PreviewCam"):
        o = bpy.data.objects.get(name)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)

    # Clean light neutral studio background (matches orthographic reference readability)
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs['Color'].default_value = (0.78, 0.81, 0.85, 1.0)
        bg.inputs['Strength'].default_value = 0.85

    # Soft studio floor plane at Z = 0
    bpy.ops.mesh.primitive_plane_add(size=max_dim * 6.0, location=(0, 0, -0.002))
    floor = bpy.context.active_object
    floor.name = "_PreviewFloor"
    fmat, fnt, fbsdf = _new_principled("_PreviewFloorMat")
    fbsdf.inputs['Base Color'].default_value = (0.56, 0.59, 0.63, 1.0)
    fbsdf.inputs['Roughness'].default_value = 0.90
    floor.data.materials.append(fmat)

    def add_sun(name, rot_deg, energy, color):
        ld = bpy.data.lights.new(name, type='SUN')
        ld.energy = energy
        ld.color = color
        ld.angle = math.radians(12)
        lo = bpy.data.objects.new(name, ld)
        lo.rotation_euler = Euler([math.radians(a) for a in rot_deg], 'XYZ')
        bpy.context.scene.collection.objects.link(lo)
        return lo

    add_sun("_PreviewKey", (48, 12, -38), 2.35, (1.0, 0.97, 0.92))
    add_sun("_PreviewFill", (65, 0, 130), 0.95, (0.82, 0.90, 1.0))
    add_sun("_PreviewRim", (32, 0, -165), 1.05, (0.95, 0.98, 1.0))

    cam_data = bpy.data.cameras.new("_PreviewCam")
    cam_obj = bpy.data.objects.new("_PreviewCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    return cam_obj


def _look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def _configure_render(res_x=640, res_y=480):
    scene = bpy.context.scene
    # Pick EEVEE engine dynamically for Blender 4.x/5.x compatibility
    engine_ids = [item.identifier for item in scene.render.bl_rna.properties['engine'].enum_items]
    if 'BLENDER_EEVEE' in engine_ids:
        scene.render.engine = 'BLENDER_EEVEE'
    elif 'BLENDER_EEVEE_NEXT' in engine_ids:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    else:
        scene.render.engine = 'CYCLES'
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Standard'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = -0.35


def render_tank_sheet(tank_name, panel_w=512, panel_h=384):
    """Render a 2x2 preview sheet: Top-Left=3/4 Hero, Top-Right=Front, Bottom-Left=Side, Bottom-Right=Rear."""
    tank_col = bpy.data.collections.get("Tank")
    meshes = [o for o in (tank_col.objects if tank_col else bpy.data.objects) if o.type == 'MESH']
    mins, maxs, center, size = _get_bounds_world(meshes)
    max_dim = max(size.x, size.y, size.z, 1.0)
    dist = max_dim * 2.4

    cam = _setup_studio_lighting(center, max_dim)
    _configure_render(panel_w, panel_h)
    scene = bpy.context.scene

    views = [
        ("hero", 'PERSP', center + Vector((-max_dim * 1.15, max_dim * 1.35, max_dim * 0.92)), None, 42.0),
        ("front", 'ORTHO', center + Vector((0, dist, 0)), max(size.x, size.z) * 1.38, 50.0),
        ("side", 'ORTHO', center + Vector((-dist, 0, 0)), max(size.y, size.z) * 1.18, 50.0),
        ("top", 'ORTHO', center + Vector((0, 0, dist)), max(size.x, size.y) * 1.18, 50.0),
    ]

    panels = []
    temp_paths = []
    for tag, ctype, pos, oscale, lens in views:
        cam.data.type = ctype
        cam.location = pos
        if ctype == 'ORTHO':
            cam.data.ortho_scale = oscale
            # Ensure proper up vector for top-down view (tank nose +Y points left in image like reference sheets)
            if tag == "top":
                cam.rotation_euler = Euler((0.0, 0.0, -math.pi * 0.5), 'XYZ')
            else:
                _look_at(cam, center)
        else:
            cam.data.lens = lens
            _look_at(cam, center)
        out_p = os.path.join(PREVIEWS_DIR, f"_{tank_name}_{tag}.png")
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        temp_paths.append(out_p)
        img = bpy.data.images.load(out_p, check_existing=False)
        px = np.array(img.pixels[:], dtype=np.float32).reshape((panel_h, panel_w, 4))
        panels.append(px)
        bpy.data.images.remove(img)

    # Stitch 2x2 sheet (Blender bottom-to-top rows)
    top_row = np.concatenate([panels[0], panels[1]], axis=1)
    bot_row = np.concatenate([panels[2], panels[3]], axis=1)
    sheet = np.concatenate([bot_row, top_row], axis=0)

    sheet_path = os.path.join(PREVIEWS_DIR, f"{tank_name.lower()}_sheet.png")
    sheet_img = bpy.data.images.new(f"_{tank_name}_sheet", width=panel_w * 2, height=panel_h * 2, alpha=True)
    sheet_img.pixels.foreach_set(sheet.ravel())
    sheet_img.filepath_raw = sheet_path
    sheet_img.file_format = 'PNG'
    sheet_img.save()
    bpy.data.images.remove(sheet_img)

    # Cleanup preview helper objects & temp files
    for name in ("_PreviewKey", "_PreviewFill", "_PreviewRim", "_PreviewFloor", "_PreviewCam"):
        o = bpy.data.objects.get(name)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)
    for p in temp_paths:
        try:
            os.remove(p)
        except OSError:
            pass
    return sheet_path


# ---------------------------------------------------------------------------
# Save .blend + Export Modular .glb
# ---------------------------------------------------------------------------

def save_and_export(tank_name):
    slug = tank_name.lower()
    blend_path = os.path.join(BLEND_DIR, f"{slug}.blend")
    glb_path = os.path.join(MODELS_DIR, f"{slug}.glb")

    # Pack generated textures into the blend file
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)

    # Select only objects in Tank collection
    bpy.ops.object.select_all(action='DESELECT')
    tank_col = bpy.data.collections.get("Tank")
    if tank_col:
        for obj in tank_col.objects:
            obj.select_set(True)

    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_apply=False,  # preserve Turret & Barrel pivot transforms cleanly
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
    )

    # Gather quick stats
    meshes = [o for o in tank_col.objects if o.type == 'MESH']
    tris = sum(sum(max(0, len(p.vertices) - 2) for p in m.data.polygons) for m in meshes)
    size_kb = os.path.getsize(glb_path) / 1024.0
    return {
        "tank": tank_name,
        "blend": blend_path,
        "glb": glb_path,
        "meshes": len(meshes),
        "tris": tris,
        "glb_kb": round(size_kb, 1),
    }
