"""
Split, optimize, and export the curated WW destroyed building/vehicle pack +
Poly Haven grass/concrete/road PBR sets + lush tree/grass/shrub/rock foliage
(Blender 5.3.1 -> Godot 4.8).
"""

import tempfile
import json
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
OUT_WW = os.path.join(PROJ, "assets", "ww_pack")
OUT_TEX = os.path.join(PROJ, "assets", "textures", "polyhaven")
TMP = os.path.join(tempfile.gettempdir(), 'scratch', 'ww_tmp')
os.makedirs(OUT_WW, exist_ok=True)
os.makedirs(OUT_TEX, exist_ok=True)
os.makedirs(TMP, exist_ok=True)

# 6 distinct silhouettes split from destroyed_buildings.glb (1 shared 4K texture -> 1K JPG!)
RUIN_IDS = [
    ("01", "ww_ruin_corner", 6.8),
    ("03", "ww_ruin_narrow", 6.2),
    ("05", "ww_ruin_tall", 7.0),
    ("07", "ww_ruin_wide", 7.4),
    ("08", "ww_ruin_tower", 6.4),
    ("10", "ww_ruin_low", 6.6),
]

# Standalone winners from sheet 2: (src_name, out_id, scale, max_tex_px, dec_gt)
STANDALONE_WW = [
    ("pt-34-85_mine_clearing_vehicle.glb", "ww_t34_wreck", 0.025, 512, 12000),
    ("destroyed_brick_structure_gaming_model.glb", "ww_brick_ruin", 0.011, 1024, 15000),
    ("old_destroyed_roof_house_3d_model_free.glb", "ww_wood_house", 6.2, 1024, 22000),
    ("destroyed_pillar.glb", "ww_ruin_pillar", 2.25, 1024, 12000),
    ("destroyed_car_03__backrooms_car_gameready_ver.glb", "ww_car_wreck", 1.08, 1024, 12000),
    ("destroyed_bus_01.glb", "ww_bus_wreck", 0.48, 1024, 24000),
]

# 6 new Poly Haven ground PBR sets
NEW_GROUND = [
    ("grass_path_2_4k.blend.zip", "grass_path_2"),
    ("grass_path_3_4k.blend.zip", "grass_path_3"),
    ("concrete_floor_worn_02_4k.blend.zip", "concrete_floor_worn_02"),
    ("dirty_concrete_4k.blend.zip", "dirty_concrete"),
    ("road_damaged_4k.blend.zip", "road_damaged"),
    ("asphalt_02_4k.blend.zip", "asphalt_02"),
]


def _ground_and_export(objs, out_path: str, scale_factor: float, dec_gt: int, auto_fit_max: float = 0.0):
    mesh_objs = [o for o in objs if o.type == 'MESH']
    if not mesh_objs:
        raise RuntimeError(f"No meshes for {out_path}")
    for o in objs:
        if o.animation_data:
            o.animation_data_clear()

    # Detach into single flat group world positions so parent offsets never break grounding!
    bpy.context.view_layer.update()
    if auto_fit_max > 0.0:
        mn0, mx0 = idm.world_aabb(mesh_objs)
        d0 = max(mx0.x - mn0.x, mx0.y - mn0.y, mx0.z - mn0.z, 0.001)
        scale_factor = auto_fit_max / d0

    roots = [o for o in objs if o.parent is None or o.parent not in objs]
    # Unparent if needed? Better: apply parent transform via world matrix baked in roots!
    for r in roots:
        r.scale = r.scale * scale_factor
    bpy.context.view_layer.update()

    # Decimate heavy meshes cleanly
    tris_before = idm.total_tris(mesh_objs)
    if dec_gt > 0 and tris_before > dec_gt:
        ratio = max(0.18, min(0.85, float(dec_gt) / float(tris_before)))
        bpy.ops.object.select_all(action='DESELECT')
        for o in mesh_objs:
            if o.data and o.data.users > 1:
                o.data = o.data.copy()
            mod = o.modifiers.new("OptDec", 'DECIMATE')
            mod.ratio = ratio
            bpy.context.view_layer.objects.active = o
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception as e:
                print(f"WARN dec {o.name}: {e}")
    tris_after = idm.total_tris(mesh_objs)

    # Measure exact world vertex bounds
    deps = bpy.context.evaluated_depsgraph_get()
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for o in mesh_objs:
        eo = o.evaluated_get(deps)
        me = eo.to_mesh()
        mw = eo.matrix_world
        for v in me.vertices:
            wc = mw @ v.co
            mn.x = min(mn.x, wc.x); mn.y = min(mn.y, wc.y); mn.z = min(mn.z, wc.z)
            mx.x = max(mx.x, wc.x); mx.y = max(mx.y, wc.y); mx.z = max(mx.z, wc.z)
        eo.to_mesh_clear()

    shift = Vector((-(mn.x + mx.x) * 0.5, -(mn.y + mx.y) * 0.5, -mn.z))
    for r in roots:
        r.location = r.location + shift
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
        export_animations=False,
    )
    sz = [round(mx.x - mn.x, 3), round(mx.y - mn.y, 3), round(mx.z - mn.z, 3)]
    return {
        "file": os.path.basename(out_path),
        "godot_size_xyz": [sz[0], sz[2], sz[1]],
        "tris_before": tris_before,
        "tris_after": tris_after,
        "mb": round(os.path.getsize(out_path) / (1024.0 * 1024.0), 2),
    }


def export_split_ruins():
    idm.clear_scene()
    bpy.ops.import_scene.gltf(filepath=os.path.join(DL, "destroyed_buildings.glb"))
    # Optimize the single shared 4K texture once BEFORE exporting each building!
    all_meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    idm.optimize_materials(all_meshes, 1024, "ww_ruin_shared")

    out = []
    for pkey, out_id, target_max in RUIN_IDS:
        # Duplicate the target group objects via selection
        parts = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name == pkey]
        if not parts:
            out.append({"id": out_id, "error": "missing_parent"})
            continue
        parent = parts[0].parent
        # Unparent copies into flat objects with world matrices so export origin is exact (0,0,0)!
        temp_copies = []
        for src in parts:
            c = src.copy()
            c.data = src.data.copy()
            c.parent = None
            c.matrix_world = src.matrix_world.copy()
            bpy.context.scene.collection.objects.link(c)
            temp_copies.append(c)

        info = _ground_and_export(temp_copies, os.path.join(OUT_WW, out_id + ".glb"), 1.0, 22000, auto_fit_max=target_max)
        info["id"] = out_id
        out.append(info)
        for c in temp_copies:
            m = c.data
            bpy.data.objects.remove(c, do_unlink=True)
            if m and m.users == 0:
                bpy.data.meshes.remove(m, do_unlink=True)
        print(f"RUIN {out_id}: {info['mb']}MB tris={info['tris_before']}->{info['tris_after']} godot={info['godot_size_xyz']}")
    idm.clear_scene()
    return out


def export_standalone():
    out = []
    for src_name, out_id, sc, max_px, dec_gt in STANDALONE_WW:
        fp = os.path.join(DL, src_name)
        if not os.path.exists(fp):
            out.append({"id": out_id, "error": "missing"})
            continue
        idm.clear_scene()
        bpy.ops.import_scene.gltf(filepath=fp)
        objs = [o for o in bpy.data.objects if o.type in ('MESH', 'EMPTY')]
        idm.optimize_materials(objs, max_px, out_id)
        info = _ground_and_export(objs, os.path.join(OUT_WW, out_id + ".glb"), sc, dec_gt)
        info["id"] = out_id
        out.append(info)
        print(f"WW {out_id}: {info['mb']}MB tris={info['tris_before']}->{info['tris_after']} godot={info['godot_size_xyz']}")
    idm.clear_scene()
    return out


def export_ground_and_hdri():
    out = []
    for zname, out_prefix in NEW_GROUND:
        zp = os.path.join(DL, zname)
        if not os.path.exists(zp):
            out.append({"id": out_prefix, "error": "missing"})
            continue
        sd = os.path.join(TMP, "g_" + out_prefix)
        if os.path.exists(sd):
            shutil.rmtree(sd, ignore_errors=True)
        os.makedirs(sd, exist_ok=True)
        with zipfile.ZipFile(zp, 'r') as zf:
            zf.extractall(sd)
        tdir = os.path.join(sd, "textures")
        picked = {}
        for fn in os.listdir(tdir):
            fl = fn.lower()
            if ("_diff_" in fl or "_col_" in fl) and not fl.endswith(".exr"):
                picked["albedo"] = os.path.join(tdir, fn)
            elif "_nor_gl_" in fl:
                picked["normal"] = os.path.join(tdir, fn)
            elif "_rough_" in fl:
                picked["roughness"] = os.path.join(tdir, fn)
        saved = {}
        for role, fp in picked.items():
            img = bpy.data.images.load(fp, check_existing=False)
            noncol = (role != "albedo")
            use_jpg = (role == "albedo")
            ext = ".jpg" if use_jpg else ".png"
            out_fp = os.path.join(OUT_TEX, f"{out_prefix}_{role}{ext}")
            loaded = idm.save_resized_image(img, out_fp, 1024, noncol, use_jpg, force_square=1024)
            if loaded != img:
                bpy.data.images.remove(loaded)
            bpy.data.images.remove(img)
            saved[role] = round(os.path.getsize(out_fp) / 1024.0, 1)
        out.append({"id": out_prefix, "kb": saved})
        shutil.rmtree(sd, ignore_errors=True)

    hdri_src = os.path.join(DL, "abandoned_hopper_terminal_04_4k.exr")
    hdri_info = {}
    if os.path.exists(hdri_src):
        out_fp = os.path.join(OUT_TEX, "abandoned_hopper_2k.hdr")
        img = bpy.data.images.load(hdri_src, check_existing=False)
        img.scale(2048, 1024)
        img.filepath_raw = out_fp
        img.file_format = 'HDR'
        img.save()
        bpy.data.images.remove(img)
        hdri_info = {"file": "abandoned_hopper_2k.hdr", "mb": round(os.path.getsize(out_fp) / (1024.0 * 1024.0), 2)}
    return out, hdri_info


def _extract_blend_objs(zip_filename: str):
    zp = os.path.join(DL, zip_filename)
    if not os.path.exists(zp):
        return [], ""
    sd = os.path.join(TMP, "f_" + re.sub(r"[^a-zA-Z0-9_]+", "_", zip_filename))
    if os.path.exists(sd):
        shutil.rmtree(sd, ignore_errors=True)
    os.makedirs(sd, exist_ok=True)
    with zipfile.ZipFile(zp, 'r') as zf:
        zf.extractall(sd)
    bfiles = [f for f in os.listdir(sd) if f.endswith(".blend")]
    bp = os.path.join(sd, bfiles[0])
    idm.clear_scene()
    with bpy.data.libraries.load(bp, link=False) as (df, dt):
        dt.objects = list(df.objects)
    objs = []
    for o in dt.objects:
        if o and o.type == 'MESH':
            bpy.context.scene.collection.objects.link(o)
            objs.append(o)
    for img in bpy.data.images:
        if img.filepath:
            bn = os.path.basename(img.filepath.replace("\\", "/"))
            cand = os.path.join(sd, "textures", bn)
            if os.path.exists(cand):
                img.filepath = cand
                img.reload()
    return objs, sd


def _set_alpha_dither():
    for mat in bpy.data.materials:
        if mat.use_nodes:
            for n in mat.node_tree.nodes:
                if n.type == 'BSDF_PRINCIPLED':
                    a_in = n.inputs.get("Alpha")
                    if a_in and a_in.is_linked:
                        if hasattr(mat, "surface_render_method"):
                            mat.surface_render_method = 'DITHERED'
                        mat.use_backface_culling = False


def export_foliage_and_rocks():
    out = []
    # 1. Lush small tree (tree_small_02)
    objs, sd = _extract_blend_objs("tree_small_02_4k.blend (1).zip")
    if not objs:
        objs, sd = _extract_blend_objs("tree_small_02_4k.blend.zip")
    if objs:
        idm.optimize_materials(objs, 512, "ph_tree_small")
        _set_alpha_dither()
        info = _ground_and_export(objs, os.path.join(OUT_WW, "ph_tree_small.glb"), 1.0, 32000, auto_fit_max=5.2)
        info["id"] = "ph_tree_small"
        out.append(info)
        shutil.rmtree(sd, ignore_errors=True)

    # 2. Compact grass clump (pack 5 tufts from grass_medium_01 tightly at origin)
    objs, sd = _extract_blend_objs("grass_medium_01_4k.blend.zip")
    if objs:
        picked = objs[:min(5, len(objs))]
        for o in list(objs):
            if o not in picked:
                bpy.data.objects.remove(o, do_unlink=True)
        offsets = [(0.0, 0.0), (0.18, 0.14), (-0.17, 0.13), (0.14, -0.18), (-0.16, -0.15)]
        for i, o in enumerate(picked):
            mn, mx = idm.world_aabb([o])
            o.location = o.location + Vector((offsets[i][0] - (mn.x + mx.x) * 0.5, offsets[i][1] - (mn.y + mx.y) * 0.5, -mn.z))
            o.rotation_euler.z += i * 1.25
        idm.optimize_materials(picked, 512, "ph_grass_clump")
        _set_alpha_dither()
        info = _ground_and_export(picked, os.path.join(OUT_WW, "ph_grass_clump.glb"), 1.55, 8000)
        info["id"] = "ph_grass_clump"
        out.append(info)
        shutil.rmtree(sd, ignore_errors=True)

    # 3. Shrub 02 & Shrub 04 compact clusters
    for zfn, oid, sc_m in [("shrub_02_4k.blend.zip", "ph_shrub_02", 1.7), ("shrub_04_4k.blend.zip", "ph_shrub_04", 1.7)]:
        objs, sd = _extract_blend_objs(zfn)
        if objs:
            step = max(1, len(objs) // 5)
            picked = [objs[i * step] for i in range(min(5, len(objs)))]
            for o in list(objs):
                if o not in picked:
                    bpy.data.objects.remove(o, do_unlink=True)
            offsets = [(0.0, 0.0), (0.24, 0.18), (-0.22, 0.16), (0.18, -0.22), (-0.20, -0.20)]
            for i, o in enumerate(picked):
                mn, mx = idm.world_aabb([o])
                o.location = o.location + Vector((offsets[i][0] - (mn.x + mx.x) * 0.5, offsets[i][1] - (mn.y + mx.y) * 0.5, -mn.z))
                o.rotation_euler.z += i * 1.3
            idm.optimize_materials(picked, 512, oid)
            _set_alpha_dither()
            info = _ground_and_export(picked, os.path.join(OUT_WW, oid + ".glb"), sc_m, 14000)
            info["id"] = oid
            out.append(info)
            shutil.rmtree(sd, ignore_errors=True)

    # 4. Mossy rocks from rock_moss_set_02 & rock_moss_set_01 (1)
    for zfn, oid, target_d in [("rock_moss_set_02_4k.blend.zip", "ph_moss_rock_b", 2.2), ("rock_moss_set_01_4k.blend (1).zip", "ph_moss_rock_c", 1.9)]:
        objs, sd = _extract_blend_objs(zfn)
        if objs:
            bpy.context.view_layer.update()
            ranked = sorted(objs, key=lambda o: o.dimensions.x * o.dimensions.y * o.dimensions.z, reverse=True)
            pick = [ranked[0]] if len(ranked) == 1 else [ranked[min(1, len(ranked) - 1)]]
            for o in list(objs):
                if o not in pick:
                    bpy.data.objects.remove(o, do_unlink=True)
            idm.optimize_materials(pick, 512, oid)
            info = _ground_and_export(pick, os.path.join(OUT_WW, oid + ".glb"), 1.0, 10000, auto_fit_max=target_d)
            info["id"] = oid
            out.append(info)
            shutil.rmtree(sd, ignore_errors=True)

    idm.clear_scene()
    if os.path.exists(TMP):
        shutil.rmtree(TMP, ignore_errors=True)
    return out
