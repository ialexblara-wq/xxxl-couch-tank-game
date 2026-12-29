"""
Extract and optimize newly downloaded 2K Poly Haven assets for:
  - Bayou Swamp map: pachira_aquatica_01_2k, fern_02_2k, anthurium_botany_01_2k,
                     searsia_burchellii_2k, searsia_lucida_2k, oil_tin_2k,
                     brown_mud_leaves_01_1k, brown_mud_03_1k, roots_2k
  - Alpine Snow map: snow_01_2k, snow_02_2k, snow_floor_2k, rock_face_03_2k,
                     pine_sapling_small_2k, namaqualand_boulder_04_2k,
                     namaqualand_boulder_05_2k, namaqualand_rocks_01_2k

Exports:
  - Textures -> godot_project/assets/textures/biome2k/*.png/.jpg (EXRs converted to crisp PNGs!)
  - Models   -> godot_project/assets/biome_pack/*.glb (decimated + 512px embedded textures, Z=0 grounded)
"""

import tempfile
import os
import re
import shutil
import sys
import zipfile
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
import import_downloads_mit as idm

DL = os.path.join(os.path.expanduser("~"), "Downloads")
PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'godot_project')
OUT_TEX = os.path.join(PROJ, "assets", "textures", "biome2k")
OUT_MOD = os.path.join(PROJ, "assets", "biome_pack")
TMP = os.path.join(tempfile.gettempdir(), 'scratch', 'biome2k_tmp')
for d in (OUT_TEX, OUT_MOD, TMP):
    os.makedirs(d, exist_ok=True)

TEX_ZIPS = [
    ("snow_01_2k.blend.zip", "snow_01"),
    ("snow_02_2k.blend.zip", "snow_02"),
    ("snow_floor_2k.blend.zip", "snow_floor"),
    ("rock_face_03_2k.blend.zip", "rock_face_03"),
    ("brown_mud_leaves_01_1k.blend.zip", "mud_leaves"),
    ("brown_mud_03_1k.blend.zip", "brown_mud"),
    ("roots_2k.blend.zip", "roots"),
]

MOD_ZIPS = [
    ("pachira_aquatica_01_2k.blend.zip", "ph_swamp_tree", 8.2, 48000, True),
    ("fern_02_2k.blend.zip", "ph_fern_cluster", 1.15, 16000, True),
    ("anthurium_botany_01_2k.blend.zip", "ph_swamp_broadleaf", 1.35, 18000, True),
    ("searsia_burchellii_2k.blend.zip", "ph_swamp_gnarl_shrub", 3.2, 32000, True),
    ("searsia_lucida_2k.blend.zip", "ph_swamp_bush", 2.4, 28000, True),
    ("pine_sapling_small_2k.blend.zip", "ph_pine_sapling_2k", 4.6, 36000, True),
    ("namaqualand_boulder_04_2k.blend.zip", "ph_boulder_a", 2.2, 16000, False),
    ("namaqualand_boulder_05_2k.blend.zip", "ph_boulder_b", 2.5, 16000, False),
    ("namaqualand_rocks_01_2k.blend.zip", "ph_rocks_cluster", 1.65, 18000, False),
    ("oil_tin_2k.blend.zip", "ph_oil_tin", 0.58, 10000, False),
]


def _extract_textures(zfn, slug):
    zp = os.path.join(DL, zfn)
    if not os.path.exists(zp):
        print(f"[SKIP TEX] {zfn}")
        return None
    sd = os.path.join(TMP, "tex_" + slug)
    if os.path.exists(sd):
        shutil.rmtree(sd, ignore_errors=True)
    os.makedirs(sd, exist_ok=True)
    saved = []
    with zipfile.ZipFile(zp, "r") as zf:
        for nm in zf.namelist():
            if not nm.startswith("textures/"):
                continue
            bn = os.path.basename(nm).lower()
            kind = None
            if "_diff_" in bn or "_col_" in bn:
                kind = "albedo"
            elif "_nor_gl_" in bn:
                kind = "normal"
            elif "_rough_" in bn:
                kind = "roughness"
            if kind is None:
                continue
            zf.extract(nm, sd)
            src = os.path.join(sd, nm)
            ext = os.path.splitext(src)[1].lower()
            if ext == ".exr":
                # Convert EXR to clean 1024px PNG (fast Godot import, tiny repo footprint!)
                img = bpy.data.images.load(src, check_existing=False)
                try:
                    img.colorspace_settings.name = "Non-Color"
                except Exception:
                    pass
                if img.size[0] > 1024:
                    img.scale(1024, 1024)
                dst = os.path.join(OUT_TEX, f"{slug}_{kind}.png")
                img.filepath_raw = dst
                img.file_format = "PNG"
                img.save()
                bpy.data.images.remove(img)
                saved.append(os.path.basename(dst))
            else:
                dst = os.path.join(OUT_TEX, f"{slug}_{kind}{ext}")
                # Resize large 2K JPEGs cleanly to 1024px only if >2MB; else copy straight at full 2K crispness!
                if os.path.getsize(src) > 2.2 * 1024 * 1024:
                    img = bpy.data.images.load(src, check_existing=False)
                    if img.size[0] > 1024:
                        img.scale(1024, 1024)
                    dst = os.path.join(OUT_TEX, f"{slug}_{kind}.jpg")
                    img.filepath_raw = dst
                    img.file_format = "JPEG"
                    img.save()
                    bpy.data.images.remove(img)
                else:
                    shutil.copy2(src, dst)
                saved.append(os.path.basename(dst))
    shutil.rmtree(sd, ignore_errors=True)
    return {"slug": slug, "files": saved}


def _pick_single_variant(all_objs):
    meshes = [o for o in all_objs if o.type == "MESH"]
    if not meshes:
        return []
    lod2 = [o for o in meshes if "lod2" in o.name.lower()]
    lod1 = [o for o in meshes if "lod1" in o.name.lower()]
    cand = lod2 if lod2 else (lod1 if lod1 else meshes)
    names_l = [o.name.lower() for o in cand]
    if any(re.search(r"(^|_)a(_|$|\.)", n) for n in names_l) and any(re.search(r"(^|_)b(_|$|\.)", n) for n in names_l):
        va = [o for o in cand if re.search(r"(^|_)a(_|$|\.)", o.name.lower())]
        if va:
            cand = va
    if len(cand) > 1:
        xs = [o.location.x for o in cand]
        if max(xs) - min(xs) > 1.8:
            clusters = {}
            for o in cand:
                k = round(o.location.x / 2.0)
                clusters.setdefault(k, []).append(o)
            best_k = min(clusters.keys(), key=lambda k: abs(k))
            cand = clusters[best_k]
    return cand


def _set_alpha_dither():
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        mat.use_backface_culling = False
        for n in mat.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                a_in = n.inputs.get("Alpha")
                if a_in and a_in.is_linked and hasattr(mat, "surface_render_method"):
                    mat.surface_render_method = "DITHERED"


def _extract_model(zfn, out_id, target_h, max_tris, is_foliage):
    zp = os.path.join(DL, zfn)
    if not os.path.exists(zp):
        print(f"[SKIP MOD] {zfn}")
        return None
    sd = os.path.join(TMP, "mod_" + out_id)
    if os.path.exists(sd):
        shutil.rmtree(sd, ignore_errors=True)
    os.makedirs(sd, exist_ok=True)
    with zipfile.ZipFile(zp, "r") as zf:
        zf.extractall(sd)
    bfiles = [f for f in os.listdir(sd) if f.endswith(".blend")]
    if not bfiles:
        shutil.rmtree(sd, ignore_errors=True)
        return None
    bp = os.path.join(sd, bfiles[0])

    idm.clear_scene()
    with bpy.data.libraries.load(bp, link=False) as (df, dt):
        dt.objects = list(df.objects)
    loaded = []
    for o in dt.objects:
        if o and o.type == "MESH":
            bpy.context.scene.collection.objects.link(o)
            loaded.append(o)

    for img in bpy.data.images:
        if img.filepath:
            bn = os.path.basename(img.filepath.replace("\\", "/"))
            cand = os.path.join(sd, "textures", bn)
            if os.path.exists(cand):
                img.filepath = cand
                img.reload()

    bpy.context.view_layer.update()
    keep = _pick_single_variant(loaded)
    if not keep:
        shutil.rmtree(sd, ignore_errors=True)
        return None
    for o in list(loaded):
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)

    for o in keep:
        if o.animation_data:
            o.animation_data_clear()
        if o.parent is not None:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw

    bpy.context.view_layer.update()
    mn0, mx0 = idm.world_aabb(keep)
    h0 = max(mx0.z - mn0.z, 0.001)
    sf = target_h / h0
    for o in keep:
        o.scale = o.scale * sf
        o.location = o.location * sf
    bpy.context.view_layer.update()

    tb = idm.total_tris(keep)
    if tb > max_tris:
        ratio = max(0.22, min(0.88, float(max_tris) / float(tb)))
        bpy.ops.object.select_all(action="DESELECT")
        for o in keep:
            if o.data and o.data.users > 1:
                o.data = o.data.copy()
            mod = o.modifiers.new("OptDec", "DECIMATE")
            mod.ratio = ratio
            bpy.context.view_layer.objects.active = o
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception as e:
                print(f"  WARN dec {o.name}: {e}")
    ta = idm.total_tris(keep)

    idm.optimize_materials(keep, 512, out_id)
    if is_foliage:
        _set_alpha_dither()

    deps = bpy.context.evaluated_depsgraph_get()
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for o in keep:
        eo = o.evaluated_get(deps)
        me = eo.to_mesh()
        mw = eo.matrix_world
        for v in me.vertices:
            wc = mw @ v.co
            mn.x = min(mn.x, wc.x); mn.y = min(mn.y, wc.y); mn.z = min(mn.z, wc.z)
            mx.x = max(mx.x, wc.x); mx.y = max(mx.y, wc.y); mx.z = max(mx.z, wc.z)
        eo.to_mesh_clear()

    shift = Vector((-(mn.x + mx.x) * 0.5, -(mn.y + mx.y) * 0.5, -mn.z))
    for o in keep:
        o.location = o.location + shift
    bpy.context.view_layer.update()

    out_glb = os.path.join(OUT_MOD, out_id + ".glb")
    bpy.ops.object.select_all(action="DESELECT")
    for o in keep:
        o.select_set(True)
    bpy.context.view_layer.objects.active = keep[0]
    bpy.ops.export_scene.gltf(
        filepath=out_glb,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )
    mb = round(os.path.getsize(out_glb) / (1024 * 1024), 2)
    idm.clear_scene()
    shutil.rmtree(sd, ignore_errors=True)
    return {"id": out_id, "mb": mb, "tris": f"{tb}->{ta}", "h": round(mx.z - mn.z, 2)}


def main():
    tex_res = [r for r in (_extract_textures(z, s) for z, s in TEX_ZIPS) if r]
    mod_res = [r for r in (_extract_model(*m) for m in MOD_ZIPS) if r]
    if os.path.exists(TMP):
        shutil.rmtree(TMP, ignore_errors=True)
    return {"textures": tex_res, "models": mod_res}


if __name__ == "__main__":
    main()
