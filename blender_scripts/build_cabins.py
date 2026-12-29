"""
Build 2 custom high-detail cabin landmarks (85/15 realistic-stylized) in Blender 5.3.1:
  1. swamp_stilt_cabin.glb  — Weathered Bayou timber stilt shack w/ X-braced pilings, plank porch,
                              wooden steps, rusted corrugated tin roof w/ rafters & stovepipe,
                              warm glowing lantern & shuttered windows, crates & mooring rope coil.
  2. alpine_snow_cabin.glb  — High-detail Alpine log lodge w/ saddle-notched horizontal logs,
                              river-rock chimney & stone base, thick sculpted snow-cap A-frame roof
                              w/ icicles, warm multi-pane glowing windows, snow porch & firewood stack.

Uses real existing 2K hyperreal PBR textures from godot_project/assets/textures/hyperreal/
AND exports directly to godot_project/assets/biome_pack/*.glb + preview sheets!
"""

import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
import tank_common as tc

HR_TEX = os.path.join(tc.ROOT_DIR, "godot_project", "assets", "textures", "hyperreal")
OUT_DIR = os.path.join(tc.ROOT_DIR, "godot_project", "assets", "biome_pack")
os.makedirs(OUT_DIR, exist_ok=True)


def _load_img(path, colorspace="sRGB"):
    name = os.path.basename(path)
    ex = bpy.data.images.get(name)
    if ex is not None:
        return ex
    img = bpy.data.images.load(path, check_existing=False)
    img.name = name
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    img.pack()
    return img


def _make_hr_mat(name, prefix, tint=(1.0, 1.0, 1.0), rough=0.78, metal=0.0):
    """Build Principled BSDF material from existing 2K hyperreal texture swatch (fallback gracefully)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    alb_p = os.path.join(HR_TEX, f"{prefix}_albedo.png")
    nrm_p = os.path.join(HR_TEX, f"{prefix}_normal.png")
    rgh_p = os.path.join(HR_TEX, f"{prefix}_roughness.png")

    if os.path.exists(alb_p):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = _load_img(alb_p, "sRGB")
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = (tint[0], tint[1], tint[2], 1.0)
        nt.links.new(tex.outputs["Color"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (tint[0] * 0.5, tint[1] * 0.5, tint[2] * 0.5, 1.0)

    if os.path.exists(rgh_p):
        rt = nt.nodes.new("ShaderNodeTexImage")
        rt.image = _load_img(rgh_p, "Non-Color")
        nt.links.new(rt.outputs["Color"], bsdf.inputs["Roughness"])

    if os.path.exists(nrm_p):
        nm_tex = nt.nodes.new("ShaderNodeTexImage")
        nm_tex.image = _load_img(nrm_p, "Non-Color")
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.15
        nt.links.new(nm_tex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _make_snow_mat(name="Mat_Cabin_Snow"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.76, 0.83, 0.92, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.72
    bsdf.inputs["Specular IOR Level"].default_value = 0.45
    b2k = os.path.join(tc.ROOT_DIR, "godot_project", "assets", "textures", "biome2k")
    sa = os.path.join(b2k, "snow_01_albedo.jpg")
    sn = os.path.join(b2k, "snow_01_normal.png")
    if os.path.exists(sa):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = _load_img(sa, "sRGB")
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["B"].default_value = (0.78, 0.85, 0.95, 1.0)
        nt.links.new(tex.outputs["Color"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    if os.path.exists(sn):
        nmt = nt.nodes.new("ShaderNodeTexImage")
        nmt.image = _load_img(sn, "Non-Color")
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.35
        nt.links.new(nmt.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _make_corrugated_sheet(name, width, length, amp, freq, thick, loc, rot, mat, parent):
    """True sinusoidal 3D corrugated tin roof panel!"""
    bm = bmesh.new()
    segs_x = max(24, int(width * 9))
    row_f = []
    row_b = []
    for i in range(segs_x + 1):
        u = i / float(segs_x)
        x = (u - 0.5) * width
        z = math.sin(u * freq * math.tau) * amp
        row_f.append(bm.verts.new((x, -length * 0.5, z)))
        row_b.append(bm.verts.new((x, length * 0.5, z)))
    for i in range(segs_x):
        bm.faces.new([row_f[i], row_f[i + 1], row_b[i + 1], row_b[i]])
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=thick)
    tc.finalize_bmesh(name, bm, mat=mat, parent=parent, loc=loc, rot=rot, bevel=0.0, smooth=True, uv_scale=0.35)


def _add_window(prefix, loc, rot, w, h, m_frame, m_glass, m_shutter=None, parent=None):
    holder = tc.make_empty(prefix, loc, rot, parent=parent, col_name="Tank")
    tc.add_box(f"{prefix}_Frame", (w + 0.18, 0.22, h + 0.18), loc=(0, 0.04, 0), mat=m_frame, parent=holder, bevel=0.014)
    tc.add_box(f"{prefix}_Glass", (w, 0.12, h), loc=(0, 0.095, 0), mat=m_glass, parent=holder, bevel=0.0)
    # Cross mullions
    tc.add_box(f"{prefix}_MullV", (0.055, 0.16, h + 0.04), loc=(0, 0.12, 0), mat=m_frame, parent=holder, bevel=0.005)
    tc.add_box(f"{prefix}_MullH", (w + 0.04, 0.16, 0.055), loc=(0, 0.12, 0), mat=m_frame, parent=holder, bevel=0.005)
    tc.add_box(f"{prefix}_Sill", (w + 0.30, 0.28, 0.08), loc=(0, 0.14, -h * 0.5 - 0.09), mat=m_frame, parent=holder, bevel=0.010)
    if m_shutter is not None:
        for sgn in (-1.0, 1.0):
            tc.add_box(f"{prefix}_Shut_{'L' if sgn < 0 else 'R'}", (w * 0.44, 0.06, h),
                       loc=(sgn * (w * 0.72 + 0.09), 0.12, 0),
                       rot=(0, 0, sgn * 0.12), mat=m_shutter, parent=holder, bevel=0.008)


def _export_cabin(slug):
    out_glb = os.path.join(OUT_DIR, f"{slug}.glb")
    bpy.ops.object.select_all(action='DESELECT')
    col = bpy.data.collections.get("Tank")
    objs = list(col.objects) if col else list(bpy.data.objects)
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=out_glb,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )
    meshes = [o for o in objs if o.type == 'MESH']
    tris = sum(sum(max(0, len(p.vertices) - 2) for p in m.data.polygons) for m in meshes)
    sheet = tc.render_tank_sheet(slug.upper(), panel_w=512, panel_h=384)
    return {"glb": out_glb, "mb": round(os.path.getsize(out_glb) / (1024 * 1024), 2), "tris": tris, "meshes": len(meshes), "preview": sheet}


# ===========================================================================
# 1. SWAMP STILT CABIN (Bayou Shack w/ pilings, porch, tin roof, lantern)
# ===========================================================================

def build_swamp_stilt_cabin():
    tc.clear_scene()
    m_wood = _make_hr_mat("Mat_Swamp_Wood", "aged_weathered_wood", (0.72, 0.65, 0.56), rough=0.88)
    m_wood_dark = _make_hr_mat("Mat_Swamp_WoodDark", "aged_weathered_wood", (0.44, 0.39, 0.33), rough=0.92)
    m_moss_wood = _make_hr_mat("Mat_Swamp_MossWood", "aged_weathered_wood", (0.42, 0.48, 0.34), rough=0.94)
    m_shutter = tc.make_paint_mat("Mat_Swamp_Shutter", (0.24, 0.34, 0.28), metallic=0.05, roughness=0.78, seed=211)
    m_tin = _make_hr_mat("Mat_Swamp_Tin", "rusty_corrugated_metal", (0.86, 0.78, 0.70), rough=0.62, metal=0.65)
    m_iron = tc.make_metal_mat("Mat_Swamp_Iron", (0.22, 0.20, 0.19), metallic=0.82, roughness=0.52, seed=212)
    m_glass = tc.make_emissive_mat("Mat_Swamp_WarmGlow", (1.0, 0.66, 0.24), strength=3.4)
    m_rope = tc.make_rubber_mat("Mat_Swamp_Rope", (0.58, 0.48, 0.32), roughness=0.94)

    root = tc.make_empty("SwampCabin", (0, 0, 0))
    deck_z = 1.15
    cab_w, cab_d, cab_h = 4.8, 3.8, 2.75
    porch_d = 1.95

    # Weathered timber pilings sunk into swamp bottom (Z=0 -> Z=1.22) + diagonal X-bracing
    piling_pts = [
        (-2.35, -1.85), (0.0, -1.85), (2.35, -1.85),
        (-2.35, 1.85), (0.0, 1.85), (2.35, 1.85),
        (-2.35, 3.70), (0.0, 3.70), (2.35, 3.70),
    ]
    for i, (px, py) in enumerate(piling_pts):
        tc.add_cyl(f"Piling_{i}", 0.16, deck_z + 0.12, loc=(px, py, deck_z * 0.5),
                   mat=m_moss_wood, parent=root, segs=12, bevel=0.012)
        tc.add_cyl(f"PilingBand_{i}", 0.175, 0.055, loc=(px, py, deck_z - 0.10),
                   mat=m_iron, parent=root, segs=12)
    # Cross braces under porch & flanks
    for sx in (-2.35, 2.35):
        tc.add_box(f"BraceA_{sx:.1f}", (0.08, 2.15, 0.11), loc=(sx, 2.78, 0.58),
                   rot=(math.radians(28), 0, 0), mat=m_wood_dark, parent=root, bevel=0.008)
        tc.add_box(f"BraceB_{sx:.1f}", (0.08, 2.15, 0.11), loc=(sx, 2.78, 0.58),
                   rot=(math.radians(-28), 0, 0), mat=m_wood_dark, parent=root, bevel=0.008)

    # Planked wooden deck + framing joists (slightly uneven individual boards for handmade realism!)
    tc.add_box("Deck_Frame", (cab_w + 0.44, cab_d + porch_d + 0.40, 0.18),
               loc=(0, porch_d * 0.5, deck_z - 0.09), mat=m_wood_dark, parent=root, bevel=0.012)
    bm_pl = bmesh.new()
    n_pl = 26
    total_d = cab_d + porch_d + 0.36
    pw = total_d / n_pl
    for i in range(n_pl):
        py = -1.9 - 0.18 + (i + 0.5) * pw
        m = Matrix.Translation((0, py, deck_z + 0.03 + (i % 3 - 1) * 0.006)) @ Matrix.Diagonal((cab_w + 0.52, pw * 0.90, 0.06, 1.0))
        bmesh.ops.create_cube(bm_pl, size=1.0, matrix=m)
    tc.finalize_bmesh("Deck_Planks", bm_pl, mat=m_wood, parent=root, bevel=0.006, smooth=False, uv_scale=0.35)

    # Wooden front steps descending from porch (+Y) down to Z=0
    for st in range(5):
        sy = 3.92 + st * 0.36
        sz = deck_z - 0.18 - st * 0.22
        tc.add_box(f"Step_{st}", (1.55, 0.32, 0.065), loc=(0, sy, max(0.04, sz)),
                   mat=m_wood, parent=root, bevel=0.008)
    for sx in (-0.72, 0.72):
        tc.add_box(f"Stringer_{sx:.2f}", (0.10, 2.05, 0.22), loc=(sx, 4.62, 0.56),
                   rot=(math.radians(-30), 0, 0), mat=m_wood_dark, parent=root, bevel=0.008)

    # Cabin walls (vertical plank clapboard feel with heavy corner posts & trim!)
    wall_z = deck_z + 0.05 + cab_h * 0.5
    tc.add_box("Cabin_Shell", (cab_w, cab_d, cab_h), loc=(0, 0, wall_z),
               mat=m_wood, parent=root, bevel=0.020)
    # Corner timber posts & horizontal belt rails
    for cx in (-cab_w * 0.5, cab_w * 0.5):
        for cy in (-cab_d * 0.5, cab_d * 0.5):
            tc.add_box(f"Post_{cx:.1f}_{cy:.1f}", (0.22, 0.22, cab_h + 0.12),
                       loc=(cx, cy, wall_z), mat=m_wood_dark, parent=root, bevel=0.015)
    # Side horizontal board battens
    bm_b = bmesh.new()
    for iz in range(9):
        bz = deck_z + 0.20 + iz * 0.31
        for sy in (-cab_d * 0.5 - 0.02, cab_d * 0.5 + 0.02):
            m = Matrix.Translation((0, sy, bz)) @ Matrix.Diagonal((cab_w + 0.06, 0.035, 0.05, 1.0))
            bmesh.ops.create_cube(bm_b, size=1.0, matrix=m)
    tc.finalize_bmesh("Cabin_Battens", bm_b, mat=m_wood_dark, parent=root, bevel=0.004, smooth=False)

    # Gable triangles front & rear
    for side, sy in (("F", cab_d * 0.5), ("R", -cab_d * 0.5)):
        pts = [(-cab_w * 0.5, deck_z + cab_h + 0.05), (cab_w * 0.5, deck_z + cab_h + 0.05), (0.0, deck_z + cab_h + 1.55)]
        bm_g = bmesh.new()
        v0 = [bm_g.verts.new((px, sy - 0.10, pz)) for px, pz in pts]
        v1 = [bm_g.verts.new((px, sy + 0.10, pz)) for px, pz in pts]
        bm_g.faces.new(v0); bm_g.faces.new(list(reversed(v1)))
        for k in range(3):
            kn = (k + 1) % 3
            bm_g.faces.new([v0[k], v0[kn], v1[kn], v1[k]])
        tc.finalize_bmesh(f"Gable_{side}", bm_g, mat=m_wood, parent=root, bevel=0.012, smooth=False, uv_scale=0.35)

    # Porch roof columns + railing posts + rails
    for px in (-2.38, -0.82, 0.82, 2.38):
        tc.add_box(f"PorchCol_{px:.2f}", (0.14, 0.14, 2.38), loc=(px, 3.68, deck_z + 1.19),
                   mat=m_wood_dark, parent=root, bevel=0.010)
    for sx in (-1.60, 1.60):
        tc.add_box(f"RailTop_{sx:.2f}", (1.56, 0.11, 0.07), loc=(sx, 3.68, deck_z + 0.92),
                   mat=m_wood_dark, parent=root, bevel=0.008)
        for bal in range(4):
            bx = sx - 0.58 + bal * 0.38
            tc.add_box(f"Bal_{sx:.1f}_{bal}", (0.06, 0.06, 0.84), loc=(bx, 3.68, deck_z + 0.46),
                       mat=m_wood, parent=root, bevel=0.004)
    for sx in (-2.38, 2.38):
        tc.add_box(f"SideRail_{sx:.2f}", (0.11, 1.78, 0.07), loc=(sx, 2.78, deck_z + 0.92),
                   mat=m_wood_dark, parent=root, bevel=0.008)

    # Main pitched rusty corrugated tin roof (left + right slopes + ridge cap + exposed rafters!)
    roof_z = deck_z + cab_h + 0.82
    slope_ang = math.radians(31.0)
    _make_corrugated_sheet("Roof_L", 3.35, 4.90, 0.048, 12.0, 0.035,
                           (-1.38, -0.05, roof_z), (0, -slope_ang, 0), m_tin, root)
    _make_corrugated_sheet("Roof_R", 3.35, 4.90, 0.048, 12.0, 0.035,
                           (1.38, -0.05, roof_z), (0, slope_ang, 0), m_tin, root)
    tc.add_box("Roof_Ridge", (0.28, 4.98, 0.14), loc=(0, -0.05, deck_z + cab_h + 1.62),
               mat=m_iron, parent=root, bevel=0.015)
    # Lower front porch corrugated lean-to awning!
    _make_corrugated_sheet("Porch_Awning", 5.55, 2.40, 0.042, 16.0, 0.030,
                           (0, 2.95, deck_z + 2.52), (math.radians(-14.0), 0, 0), m_tin, root)
    # Exposed roof rafter tails
    for ry in range(7):
        py = -2.0 + ry * 0.65
        tc.add_box(f"Rafter_L_{ry}", (0.48, 0.10, 0.12), loc=(-2.65, py, deck_z + cab_h + 0.08),
                   rot=(0, -slope_ang, 0), mat=m_wood_dark, parent=root, bevel=0.006)
        tc.add_box(f"Rafter_R_{ry}", (0.48, 0.10, 0.12), loc=(2.65, py, deck_z + cab_h + 0.08),
                   rot=(0, slope_ang, 0), mat=m_wood_dark, parent=root, bevel=0.006)

    # Rustic plank door + glowing warm shuttered windows + iron stove pipe chimney
    tc.add_box("Door_Frame", (1.16, 0.22, 2.08), loc=(0, cab_d * 0.5 + 0.06, deck_z + 1.08),
               mat=m_wood_dark, parent=root, bevel=0.012)
    tc.add_box("Door_Panel", (0.98, 0.12, 1.94), loc=(0, cab_d * 0.5 + 0.10, deck_z + 1.06),
               mat=m_moss_wood, parent=root, bevel=0.010)
    tc.add_box("Door_Strap1", (0.76, 0.14, 0.07), loc=(0, cab_d * 0.5 + 0.12, deck_z + 1.56), mat=m_iron, parent=root)
    tc.add_box("Door_Strap2", (0.76, 0.14, 0.07), loc=(0, cab_d * 0.5 + 0.12, deck_z + 0.56), mat=m_iron, parent=root)

    _add_window("Win_FL", (-1.45, cab_d * 0.5 + 0.04, deck_z + 1.48), (0, 0, 0), 0.78, 0.88, m_wood_dark, m_glass, m_shutter, root)
    _add_window("Win_FR", (1.45, cab_d * 0.5 + 0.04, deck_z + 1.48), (0, 0, 0), 0.78, 0.88, m_wood_dark, m_glass, m_shutter, root)
    _add_window("Win_SL", (-cab_w * 0.5 - 0.04, 0.0, deck_z + 1.48), (0, 0, math.pi * 0.5), 0.92, 0.88, m_wood_dark, m_glass, m_shutter, root)
    _add_window("Win_SR", (cab_w * 0.5 + 0.04, 0.0, deck_z + 1.48), (0, 0, -math.pi * 0.5), 0.92, 0.88, m_wood_dark, m_glass, m_shutter, root)
    _add_window("Win_Back", (0.65, -cab_d * 0.5 - 0.04, deck_z + 1.48), (0, 0, math.pi), 0.88, 0.86, m_wood_dark, m_glass, m_shutter, root)

    # Stovepipe chimney + rain cap
    tc.add_cyl("Stovepipe", 0.13, 2.35, loc=(1.42, -0.92, deck_z + cab_h + 1.45), mat=m_iron, parent=root, segs=16)
    tc.add_cyl("Stovepipe_Cap", 0.24, 0.06, loc=(1.42, -0.92, deck_z + cab_h + 2.70), mat=m_iron, parent=root, segs=16)

    # Hanging amber porch lantern + swamp crate + rope coil
    tc.add_cyl("Lantern_Chain", 0.015, 0.36, loc=(-0.82, 3.68, deck_z + 2.08), mat=m_iron, parent=root, segs=8)
    tc.add_box("Lantern_Cage", (0.20, 0.20, 0.28), loc=(-0.82, 3.68, deck_z + 1.80), mat=m_iron, parent=root, bevel=0.01)
    tc.add_box("Lantern_Core", (0.14, 0.14, 0.20), loc=(-0.82, 3.68, deck_z + 1.80), mat=m_glass, parent=root)
    tc.add_box("Porch_Crate", (0.72, 0.62, 0.58), loc=(1.72, 2.78, deck_z + 0.34), rot=(0, 0, 0.22),
               mat=m_wood_dark, parent=root, bevel=0.015)
    tc.add_cyl("Porch_Barrel", 0.30, 0.86, loc=(-1.85, 2.65, deck_z + 0.48), mat=m_wood_dark, parent=root, segs=16, bevel=0.014)
    tc.add_cyl("Rope_Coil", 0.24, 0.11, loc=(-1.72, 3.22, deck_z + 0.10), mat=m_rope, parent=root, segs=18, bevel=0.025)

    return _export_cabin("swamp_stilt_cabin")


# ===========================================================================
# 2. ALPINE SNOW CABIN (Notched Log Lodge w/ river-rock chimney & snow roof!)
# ===========================================================================

def build_alpine_snow_cabin():
    tc.clear_scene()
    m_log = _make_hr_mat("Mat_Alp_Log", "aged_weathered_wood", (0.76, 0.54, 0.36), rough=0.84)
    m_log_dark = _make_hr_mat("Mat_Alp_LogDark", "aged_weathered_wood", (0.48, 0.33, 0.22), rough=0.90)
    m_stone = _make_hr_mat("Mat_Alp_Stone", "weathered_red_brick", (0.64, 0.66, 0.68), rough=0.92)
    m_snow = _make_snow_mat("Mat_Alp_Snow")
    m_ice = tc.make_glass_mat("Mat_Alp_Ice", (0.76, 0.92, 1.0), alpha=0.72, roughness=0.06)
    m_iron = tc.make_metal_mat("Mat_Alp_Iron", (0.18, 0.19, 0.22), metallic=0.84, roughness=0.44, seed=222)
    m_glass = tc.make_emissive_mat("Mat_Alp_WarmHearth", (1.0, 0.68, 0.26), strength=4.2)

    root = tc.make_empty("AlpineCabin", (0, 0, 0))
    cab_w, cab_d = 5.4, 4.4
    base_h = 0.65

    # Chunky stone foundation plinth (Z=0 -> 0.65)
    tc.add_box("Stone_Base", (cab_w + 0.36, cab_d + 0.36, base_h), loc=(0, 0, base_h * 0.5),
               mat=m_stone, parent=root, bevel=0.035)
    # Stone front steps
    for st in range(3):
        tc.add_box(f"FrontStep_{st}", (1.85, 0.42, 0.20),
                   loc=(0, cab_d * 0.5 + 0.52 + st * 0.38, base_h - 0.12 - st * 0.20),
                   mat=m_stone, parent=root, bevel=0.025)
    # Front timber porch deck + drifted snow edge
    tc.add_box("Porch_Deck", (cab_w + 0.36, 1.65, 0.18), loc=(0, cab_d * 0.5 + 0.92, base_h - 0.04),
               mat=m_log_dark, parent=root, bevel=0.018)

    # Individual stacked saddle-notched horizontal logs (real log cabin craftsmanship!)
    n_courses = 10
    log_r = 0.155
    step_z = 0.265
    bm_logs = bmesh.new()
    for c in range(n_courses):
        lz = base_h + 0.12 + c * step_z
        # Front & rear logs extending past corners!
        for sy in (-cab_d * 0.5, cab_d * 0.5):
            m = (Matrix.Translation((0, sy, lz))
                 @ Matrix.Rotation(math.pi * 0.5, 4, 'Y'))
            bmesh.ops.create_cone(bm_logs, cap_ends=True, cap_tris=False, segments=10,
                                  radius1=log_r, radius2=log_r, depth=cab_w + 0.88, matrix=m)
        # Side logs staggered half-step up!
        for sx in (-cab_w * 0.5, cab_w * 0.5):
            m = (Matrix.Translation((sx, 0, lz + step_z * 0.5))
                 @ Matrix.Rotation(math.pi * 0.5, 4, 'X'))
            bmesh.ops.create_cone(bm_logs, cap_ends=True, cap_tris=False, segments=10,
                                  radius1=log_r, radius2=log_r, depth=cab_d + 0.88, matrix=m)
    tc.finalize_bmesh("Cabin_NotchedLogs", bm_logs, mat=m_log, parent=root, bevel=0.0, smooth=True, uv_scale=0.45)

    # Solid inner wall core (so zero gaps leak light between logs)
    wall_top = base_h + n_courses * step_z + 0.14
    tc.add_box("Cabin_Core", (cab_w - 0.12, cab_d - 0.12, wall_top - base_h),
               loc=(0, 0, (wall_top + base_h) * 0.5), mat=m_log_dark, parent=root, bevel=0.0)

    # Gable triangles
    peak_z = wall_top + 2.05
    for side, sy in (("F", cab_d * 0.5), ("R", -cab_d * 0.5)):
        pts = [(-cab_w * 0.5 - 0.12, wall_top - 0.05), (cab_w * 0.5 + 0.12, wall_top - 0.05), (0.0, peak_z)]
        bm_g = bmesh.new()
        v0 = [bm_g.verts.new((px, sy - 0.15, pz)) for px, pz in pts]
        v1 = [bm_g.verts.new((px, sy + 0.15, pz)) for px, pz in pts]
        bm_g.faces.new(v0); bm_g.faces.new(list(reversed(v1)))
        for k in range(3):
            kn = (k + 1) % 3
            bm_g.faces.new([v0[k], v0[kn], v1[kn], v1[k]])
        tc.finalize_bmesh(f"Gable_{side}", bm_g, mat=m_log, parent=root, bevel=0.014, smooth=False, uv_scale=0.35)

    # Steep A-frame timber roof + THICK sculpted SNOW CAP draping cleanly over eaves!
    slope_ang = math.radians(37.0)
    roof_len = cab_d + 2.60
    roof_w = 4.25
    roof_mid_z = wall_top + 0.96
    for sgn, nm in ((-1.0, "L"), (1.0, "R")):
        tc.add_box(f"RoofDeck_{nm}", (roof_w, roof_len, 0.16),
                   loc=(sgn * 1.62, 0.28, roof_mid_z),
                   rot=(0, sgn * slope_ang, 0), mat=m_log_dark, parent=root, bevel=0.018)
        # Sculpted thick rounded snow blanket!
        tc.add_box(f"RoofSnow_{nm}", (roof_w + 0.18, roof_len + 0.22, 0.34),
                   loc=(sgn * 1.65, 0.28, roof_mid_z + 0.20),
                   rot=(0, sgn * slope_ang, 0), mat=m_snow, parent=root, bevel=0.14, smooth=True)
        # Crisp hanging icicles along eaves
        bm_ic = bmesh.new()
        for k in range(11):
            iy = -roof_len * 0.44 + k * (roof_len * 0.88 / 10.0) + 0.28
            ilen = 0.24 + (k % 3) * 0.14
            m = Matrix.Translation((sgn * 3.30, iy, wall_top - 0.34 - ilen * 0.5)) @ Matrix.Rotation(math.pi, 4, 'X')
            bmesh.ops.create_cone(bm_ic, cap_ends=True, cap_tris=False, segments=6,
                                  radius1=0.006, radius2=0.036, depth=ilen, matrix=m)
        tc.finalize_bmesh(f"Icicles_{nm}", bm_ic, mat=m_ice, parent=root, bevel=0.0, smooth=True)

    # Thick snow ridge crest + heavy ridge purlin log
    tc.add_cyl_y("Ridge_Log", 0.18, roof_len + 0.35, loc=(0, 0.28, peak_z + 0.08),
                 mat=m_log_dark, parent=root, segs=12, bevel=0.01)
    tc.add_box("Ridge_Snow", (0.72, roof_len + 0.26, 0.30), loc=(0, 0.28, peak_z + 0.24),
               mat=m_snow, parent=root, bevel=0.12, smooth=True)

    # Massive tapered river-rock chimney stack on right flank + snow cap!
    tc.add_box("Chimney_Base", (1.28, 1.38, 2.55), loc=(cab_w * 0.5 + 0.44, -0.35, 1.27),
               mat=m_stone, parent=root, bevel=0.05)
    tc.add_box("Chimney_Upper", (0.94, 0.98, 3.65), loc=(cab_w * 0.5 + 0.40, -0.35, 4.35),
               mat=m_stone, parent=root, bevel=0.04)
    tc.add_box("Chimney_Cap", (1.16, 1.18, 0.22), loc=(cab_w * 0.5 + 0.40, -0.35, 6.24),
               mat=m_stone, parent=root, bevel=0.03)
    tc.add_box("Chimney_Snow", (1.20, 1.22, 0.18), loc=(cab_w * 0.5 + 0.40, -0.35, 6.40),
               mat=m_snow, parent=root, bevel=0.08, smooth=True)

    # Front porch timber columns
    for px in (-2.55, -1.05, 1.05, 2.55):
        tc.add_cyl(f"PorchPost_{px:.2f}", 0.11, 2.50, loc=(px, cab_d * 0.5 + 1.56, base_h + 1.25),
                   mat=m_log_dark, parent=root, segs=10)

    # Heavy strap-hinge timber front door + glowing warm multi-pane windows!
    tc.add_box("Door_Frame", (1.26, 0.26, 2.16), loc=(0, cab_d * 0.5 + 0.14, base_h + 1.10),
               mat=m_log_dark, parent=root, bevel=0.015)
    tc.add_box("Door_Leaf", (1.02, 0.14, 1.98), loc=(0, cab_d * 0.5 + 0.19, base_h + 1.08),
               mat=m_log, parent=root, bevel=0.010)
    for sz in (base_h + 1.62, base_h + 0.58):
        tc.add_box(f"Door_Iron_{sz:.2f}", (0.86, 0.16, 0.07), loc=(0, cab_d * 0.5 + 0.21, sz),
                   mat=m_iron, parent=root)

    _add_window("Win_FL", (-1.58, cab_d * 0.5 + 0.12, base_h + 1.48), (0, 0, 0), 0.92, 0.92, m_log_dark, m_glass, None, root)
    _add_window("Win_FR", (1.58, cab_d * 0.5 + 0.12, base_h + 1.48), (0, 0, 0), 0.92, 0.92, m_log_dark, m_glass, None, root)
    _add_window("Win_Loft", (0.0, cab_d * 0.5 + 0.14, wall_top + 0.85), (0, 0, 0), 0.88, 0.78, m_log_dark, m_glass, None, root)
    _add_window("Win_SL", (-cab_w * 0.5 - 0.12, 0.15, base_h + 1.48), (0, 0, math.pi * 0.5), 1.05, 0.92, m_log_dark, m_glass, None, root)
    _add_window("Win_Back", (-0.85, -cab_d * 0.5 - 0.12, base_h + 1.48), (0, 0, math.pi), 1.05, 0.92, m_log_dark, m_glass, None, root)
    _add_window("Win_BackR", (0.95, -cab_d * 0.5 - 0.12, base_h + 1.48), (0, 0, math.pi), 0.92, 0.92, m_log_dark, m_glass, None, root)

    # Stacked firewood pile along left flank under the eaves + warm porch lantern!
    bm_fw = bmesh.new()
    for row in range(4):
        n_r = 6 - (row % 2)
        for col in range(n_r):
            fy = -1.25 + col * 0.24 + (row % 2) * 0.12
            fz = 0.11 + row * 0.19
            m = Matrix.Translation((-cab_w * 0.5 - 0.42, fy, fz)) @ Matrix.Rotation(math.pi * 0.5, 4, 'Y')
            bmesh.ops.create_cone(bm_fw, cap_ends=True, cap_tris=False, segments=8,
                                  radius1=0.095, radius2=0.090, depth=0.68, matrix=m)
    tc.finalize_bmesh("Firewood_Pile", bm_fw, mat=m_log, parent=root, bevel=0.0, smooth=True)
    tc.add_box("Firewood_Snow", (0.72, 1.50, 0.12), loc=(-cab_w * 0.5 - 0.42, -0.62, 0.86),
               mat=m_snow, parent=root, bevel=0.05, smooth=True)
    # Snowdrifts banked gently around foundation corners
    for sd in [(-2.9, 2.2, 1.1, 0.9, 0.34), (2.9, 2.1, 1.0, 0.85, 0.30), (-2.8, -2.2, 1.2, 0.9, 0.38)]:
        tc.add_box(f"Drift_{sd[0]:.1f}_{sd[1]:.1f}", (sd[2], sd[3], sd[4]),
                   loc=(sd[0], sd[1], sd[4] * 0.4), mat=m_snow, parent=root, bevel=0.14, smooth=True)
    tc.add_box("Porch_Lantern", (0.20, 0.20, 0.26), loc=(1.05, cab_d * 0.5 + 1.56, base_h + 2.02),
               mat=m_glass, parent=root, bevel=0.01)

    return _export_cabin("alpine_snow_cabin")


def main():
    r1 = build_swamp_stilt_cabin()
    r2 = build_alpine_snow_cabin()
    print("SWAMP_CABIN:", r1)
    print("ALPINE_CABIN:", r2)
    return {"swamp_cabin": r1, "alpine_cabin": r2}


if __name__ == "__main__":
    main()
