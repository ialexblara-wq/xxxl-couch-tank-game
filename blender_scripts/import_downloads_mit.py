"""
Batch-optimize and convert curated CC0/MIT downloads (Blender 5.3.1 -> Godot 4.8).
- Optimizes 6 ready .glb files (downscales 4K/2K embedded images to <=1024px, strips animations,
  normalizes scales to match 1.45m tanks, grounds bottom-center to Z=0).
- Appends 15 Poly Haven 4K CC0 .blend.zip hero props via bpy.data.libraries.load()
  (never open_mainfile / read_factory_settings so MCP stays connected!), converts EXR maps
  to clean linear 8-bit 1024px PNGs / albedo JPGs, grounds to Z=0, exports .glb.
- Converts 4 Poly Haven 4K PBR ground texture sets to 1024px albedo/normal/roughness.
- Converts meadow_2_4k.exr -> 2048x1024 meadow_2_2k.hdr for real PanoramaSkyMaterial.
- Deletes scratch/ext_tmp/ when finished and writes external_mit_manifest.json.
"""

import tempfile
import json
import os
import re
import shutil
import zipfile
import bpy
import numpy as np
from mathutils import Vector

DOWNLOADS = os.path.join(os.path.expanduser("~"), "Downloads")
PROJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'godot_project')
OUT_GLB = os.path.join(PROJ, "assets", "external_mit")
OUT_TEX = os.path.join(PROJ, "assets", "textures", "polyhaven")
TMP_DIR = os.path.join(tempfile.gettempdir(), 'scratch', 'ext_tmp')
TEX_OPT_DIR = os.path.join(TMP_DIR, "tex_opt")
MANIFEST_PATH = os.path.join(OUT_GLB, "external_mit_manifest.json")

os.makedirs(OUT_GLB, exist_ok=True)
os.makedirs(OUT_TEX, exist_ok=True)
os.makedirs(TEX_OPT_DIR, exist_ok=True)

# Exact curated ready GLBs: (src_name, out_id, scale, max_tex_px, decimate_if_gt_tris)
READY_GLBS = [
    ("tent_military.glb", "tent_military", 0.48, 1024, 28000),
    ("military_style_building_with_animations.glb", "military_hq_building", 0.62, 512, 30000),
    ("army-base.glb", "army_base_outpost", 2.80, 1024, 28000),
    ("crates_and_barrels.glb", "crates_and_barrels", 1.00, 1024, 25000),
    ("koryoin_deportation_train.glb", "train_boxcar_mit", 0.46, 1024, 28000),
    ("train_liquid_tanker_wagon_queensland_railway_wse.glb", "train_tanker_wagon", 0.50, 1024, 35000),
]

# Curated Poly Haven 4K .blend.zip hero props: (zip_stem, out_id, target_scale, max_tex_px, decimate_if_gt_tris)
POLYHAVEN_PROPS = [
    ("concrete_road_barrier_4k", "ph_concrete_barrier_a", 1.0, 1024, 18000),
    ("concrete_road_barrier_02_4k", "ph_concrete_barrier_b", 1.0, 1024, 18000),
    ("barrel_03_4k", "ph_barrel_rust", 1.0, 1024, 12000),
    ("barrel_stove_4k", "ph_barrel_stove", 1.0, 1024, 15000),
    ("old_military_crate_4k", "ph_military_crate", 1.0, 1024, 15000),
    ("ammo_box_4k", "ph_ammo_box", 1.8, 512, 12000),
    ("old_military_compressor_4k", "ph_military_compressor", 1.0, 1024, 18000),
    ("medical_box_4k", "ph_medical_box", 1.8, 512, 12000),
    ("utility_box_01_4k", "ph_utility_box", 1.0, 1024, 15000),
    ("flood_lights_4k", "ph_flood_lights", 1.0, 1024, 18000),
    ("tree_stump_01_4k", "ph_tree_stump", 1.0, 1024, 18000),
    ("dark_rock_02_4k", "ph_dark_rock", 1.0, 1024, 16000),
    ("marble_rock_02_4k", "ph_marble_rock", 1.0, 1024, 16000),
    ("shrub_01_4k", "ph_shrub", 1.0, 1024, 18000),
    ("pine_sapling_small_4k", "ph_pine_sapling", 1.0, 1024, 24000),
]

# Ground PBR sets: (zip_stem, out_prefix, albedo_hint)
POLYHAVEN_GROUND = [
    ("muddy_tracks_4k", "muddy_tracks", "diff"),
    ("forest_ground_04_4k", "forest_ground_04", "diff"),
    ("rocks_ground_02_4k", "rocks_ground_02", "col"),
    ("rusty_metal_grid_4k", "rusty_metal_grid", "diff"),
]


def safe_name(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]+", "_", s).strip("_")[:60]


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for img in list(bpy.data.images):
        bpy.data.images.remove(img, do_unlink=True)
    for ng in list(bpy.data.node_groups):
        bpy.data.node_groups.remove(ng, do_unlink=True)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam, do_unlink=True)
    for lgt in list(bpy.data.lights):
        bpy.data.lights.remove(lgt, do_unlink=True)
    for c in list(bpy.data.curves):
        bpy.data.curves.remove(c, do_unlink=True)


def total_tris(objs) -> int:
    deps = bpy.context.evaluated_depsgraph_get()
    tot = 0
    for o in objs:
        if o.type == 'MESH':
            eo = o.evaluated_get(deps)
            m = eo.to_mesh()
            m.calc_loop_triangles()
            tot += len(m.loop_triangles)
            eo.to_mesh_clear()
    return tot


def world_aabb(objs):
    bpy.context.view_layer.update()
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    found = False
    for o in objs:
        if o.type != 'MESH':
            continue
        found = True
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            mn.x = min(mn.x, wc.x)
            mn.y = min(mn.y, wc.y)
            mn.z = min(mn.z, wc.z)
            mx.x = max(mx.x, wc.x)
            mx.y = max(mx.y, wc.y)
            mx.z = max(mx.z, wc.z)
    if not found:
        return Vector((0, 0, 0)), Vector((0, 0, 0))
    return mn, mx


def is_non_color_image(img: bpy.types.Image, sock_names: set) -> bool:
    nm = (img.name + " " + img.filepath).lower()
    if any(k in nm for k in ["nor", "normal", "rough", "metal", "disp", "height", "alpha", "opacity", "mask", "ao", "orm"]):
        return True
    if any(k in sock_names for k in ["Normal", "Roughness", "Metallic", "Alpha", "Displacement"]):
        return True
    return False


def image_needs_alpha(img: bpy.types.Image, sock_names: set) -> bool:
    if "Alpha" in sock_names:
        return True
    nm = (img.name + " " + img.filepath).lower()
    if any(k in nm for k in ["alpha", "opacity", "mask"]):
        return True
    if img.channels == 4 and img.size[0] > 0 and img.size[1] > 0:
        arr = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        if np.min(arr[3::4]) < 0.98:
            return True
    return False


def save_resized_image(src_img: bpy.types.Image, out_path: str, max_px: int, is_noncolor: bool, use_jpeg: bool, force_square: int = 0) -> bpy.types.Image:
    # Make sure pixel data is loaded (even if packed inside a GLB!)
    w, h = src_img.size[0], src_img.size[1]
    if w == 0 or h == 0:
        try:
            src_img.pixels[0]
        except Exception:
            pass
        w, h = src_img.size[0], src_img.size[1]
    if w == 0 or h == 0:
        return src_img

    if force_square > 0:
        nw, nh = force_square, force_square
    elif max(w, h) > max_px:
        if w >= h:
            nw = max_px
            nh = max(4, int(round(h * (max_px / float(w)))))
        else:
            nh = max_px
            nw = max(4, int(round(w * (max_px / float(h)))))
    else:
        nw, nh = w, h

    dst = None
    try:
        ch = max(1, int(src_img.channels))
        arr = np.empty(w * h * ch, dtype=np.float32)
        src_img.pixels.foreach_get(arr)
        np.clip(arr, 0.0, 1.0, out=arr)
        if ch == 4:
            arr4 = arr
        elif ch == 3:
            rgba = np.ones((w * h, 4), dtype=np.float32)
            rgba[:, :3] = arr.reshape(-1, 3)
            arr4 = rgba.ravel()
        elif ch == 2:
            rgba = np.ones((w * h, 4), dtype=np.float32)
            rg = arr.reshape(-1, 2)
            rgba[:, 0] = rg[:, 0]
            rgba[:, 1] = rg[:, 1]
            rgba[:, 2] = rg[:, 0]
            arr4 = rgba.ravel()
        else:
            rgba = np.ones((w * h, 4), dtype=np.float32)
            rgba[:, :3] = arr.reshape(-1, 1)
            arr4 = rgba.ravel()

        dst = bpy.data.images.new(safe_name(os.path.basename(out_path)), width=w, height=h, alpha=(not use_jpeg), float_buffer=False)
        dst.colorspace_settings.name = 'Non-Color' if is_noncolor else 'sRGB'
        dst.pixels.foreach_set(arr4)
        if (nw, nh) != (w, h):
            dst.scale(nw, nh)
        dst.filepath_raw = out_path
        dst.file_format = 'JPEG' if use_jpeg else 'PNG'
        dst.save()
        bpy.data.images.remove(dst)
        dst = None

        loaded = bpy.data.images.load(out_path, check_existing=False)
        loaded.colorspace_settings.name = 'Non-Color' if is_noncolor else 'sRGB'
        loaded.pack()
        return loaded
    except Exception as e:
        print(f"WARN save_resized_image {src_img.name}: {e}")
        if dst is not None:
            bpy.data.images.remove(dst)
        return src_img


def optimize_materials(objs, max_px: int, tag: str):
    mats = set()
    for o in objs:
        if o.type == 'MESH':
            for slot in o.material_slots:
                if slot.material and slot.material.use_nodes:
                    mats.add(slot.material)

    # Track socket usage per image
    img_socks = {}
    for mat in mats:
        nt = mat.node_tree
        # Strip displacement links to avoid exporting huge height/disp maps
        out_nodes = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL']
        for on in out_nodes:
            disp_in = on.inputs.get("Displacement")
            if disp_in and disp_in.is_linked:
                for lk in list(disp_in.links):
                    nt.links.remove(lk)
        for n in nt.nodes:
            if n.type == 'TEX_IMAGE' and n.image is not None:
                img_socks.setdefault(n.image, set())
                for out_s in n.outputs:
                    for lk in out_s.links:
                        to_node = lk.to_node
                        if to_node.type == 'NORMAL_MAP':
                            img_socks[n.image].add("Normal")
                        elif to_node.type == 'BSDF_PRINCIPLED':
                            img_socks[n.image].add(lk.to_socket.name)
                        else:
                            # Trace 1 hop further
                            for os2 in to_node.outputs:
                                for lk2 in os2.links:
                                    if lk2.to_node.type == 'BSDF_PRINCIPLED':
                                        img_socks[n.image].add(lk2.to_socket.name)

    remap = {}
    idx = 0
    for img, socks in img_socks.items():
        idx += 1
        noncol = is_non_color_image(img, socks)
        has_a = image_needs_alpha(img, socks)
        # Normal/Rough/Metal/Alpha stay PNG (exact linear values); opaque Albedo -> JPEG!
        use_jpg = (not noncol) and (not has_a)
        ext = ".jpg" if use_jpg else ".png"
        out_p = os.path.join(TEX_OPT_DIR, f"{tag}_{idx:02d}_{safe_name(img.name)}{ext}")
        remap[img] = save_resized_image(img, out_p, max_px, noncol, use_jpg)

    for mat in mats:
        nt = mat.node_tree
        for n in nt.nodes:
            if n.type == 'TEX_IMAGE' and n.image in remap:
                n.image = remap[n.image]
    # Ensure cutout foliage alpha works cleanly in Godot glTF import
        for n in nt.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                a_in = n.inputs.get("Alpha")
                if a_in and a_in.is_linked:
                    if hasattr(mat, 'surface_render_method'):
                        mat.surface_render_method = 'DITHERED'
                    elif hasattr(mat, 'blend_method'):
                        mat.blend_method = 'CLIP'


def normalize_and_export(objs, out_path: str, scale_factor: float, decimate_gt: int):
    # Remove any animations
    for o in objs:
        if o.animation_data:
            o.animation_data_clear()

    mesh_objs = [o for o in objs if o.type == 'MESH']
    if not mesh_objs:
        raise RuntimeError(f"No mesh objects to export for {out_path}")

    # Scale top-level roots only
    roots = [o for o in objs if o.parent is None or o.parent not in objs]
    for r in roots:
        r.scale = r.scale * scale_factor
    bpy.context.view_layer.update()

    # Check decimation if heavy
    tris_before = total_tris(mesh_objs)
    if decimate_gt > 0 and tris_before > decimate_gt:
        ratio = max(0.28, min(0.85, float(decimate_gt) / float(tris_before)))
        bpy.ops.object.select_all(action='DESELECT')
        for o in mesh_objs:
            if o.data and o.data.users > 1:
                o.data = o.data.copy()
            mod = o.modifiers.new(name="OptDecimate", type='DECIMATE')
            mod.ratio = ratio
            bpy.context.view_layer.objects.active = o
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception as e:
                print(f"WARN decimate {o.name}: {e}")
    tris_after = total_tris(mesh_objs)

    # Center XY and ground min Z = 0.0
    mn, mx = world_aabb(mesh_objs)
    shift = Vector((-(mn.x + mx.x) * 0.5, -(mn.y + mx.y) * 0.5, -mn.z))
    for r in roots:
        r.location = r.location + shift
    bpy.context.view_layer.update()

    # Apply scale cleanly (keep hierarchy rotations/locations intact if parented, else apply all)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    if len(mesh_objs) == 1 and mesh_objs[0].parent is None:
        bpy.context.view_layer.objects.active = mesh_objs[0]
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    mn2, mx2 = world_aabb(mesh_objs)
    size_xyz = [round(mx2.x - mn2.x, 3), round(mx2.y - mn2.y, 3), round(mx2.z - mn2.z, 3)]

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
    fmb = round(os.path.getsize(out_path) / (1024.0 * 1024.0), 2)
    return {
        "file": os.path.basename(out_path),
        "blender_size_xyz": size_xyz,
        "godot_size_xyz": [size_xyz[0], size_xyz[2], size_xyz[1]],
        "tris_before": tris_before,
        "tris_after": tris_after,
        "mb": fmb,
        "meshes": len(mesh_objs),
    }


def process_ready_glbs():
    out = []
    for src_name, out_id, sc, max_px, dec_gt in READY_GLBS:
        src_path = os.path.join(DOWNLOADS, src_name)
        if not os.path.exists(src_path):
            out.append({"id": out_id, "error": "missing"})
            continue
        clear_scene()
        bpy.ops.import_scene.gltf(filepath=src_path)
        objs = [o for o in bpy.data.objects if o.type in ('MESH', 'EMPTY')]
        # Filter out cameras/lights/armatures if imported
        optimize_materials(objs, max_px, out_id)
        info = normalize_and_export(objs, os.path.join(OUT_GLB, out_id + ".glb"), sc, dec_gt)
        info["id"] = out_id
        info["source"] = src_name
        out.append(info)
        print(f"READY {out_id}: {info['mb']}MB tris={info['tris_before']}->{info['tris_after']} godot={info['godot_size_xyz']}")
    return out


def process_polyhaven_props():
    out = []
    for zip_stem, out_id, sc, max_px, dec_gt in POLYHAVEN_PROPS:
        zp = os.path.join(DOWNLOADS, zip_stem + ".blend.zip")
        if not os.path.exists(zp):
            out.append({"id": out_id, "error": "missing"})
            continue
        sub_dir = os.path.join(TMP_DIR, zip_stem)
        if os.path.exists(sub_dir):
            shutil.rmtree(sub_dir, ignore_errors=True)
        os.makedirs(sub_dir, exist_ok=True)
        with zipfile.ZipFile(zp, 'r') as zf:
            zf.extractall(sub_dir)
        blend_files = [f for f in os.listdir(sub_dir) if f.endswith(".blend")]
        if not blend_files:
            out.append({"id": out_id, "error": "no_blend"})
            continue
        bp = os.path.join(sub_dir, blend_files[0])

        clear_scene()
        appended_objs = []
        with bpy.data.libraries.load(bp, link=False) as (data_from, data_to):
            data_to.objects = list(data_from.objects)
        for o in data_to.objects:
            if o is None:
                continue
            if o.type == 'MESH':
                bpy.context.scene.collection.objects.link(o)
                appended_objs.append(o)
        if not appended_objs:
            out.append({"id": out_id, "error": "no_mesh"})
            continue

        # Fix any relative image paths pointing at the extracted textures/ folder
        for img in bpy.data.images:
            if img.filepath:
                bn = os.path.basename(img.filepath.replace("\\", "/"))
                cand = os.path.join(sub_dir, "textures", bn)
                if os.path.exists(cand):
                    img.filepath = cand
                    img.reload()

        optimize_materials(appended_objs, max_px, out_id)
        info = normalize_and_export(appended_objs, os.path.join(OUT_GLB, out_id + ".glb"), sc, dec_gt)
        info["id"] = out_id
        info["source"] = zip_stem + ".zip"
        out.append(info)
        print(f"PH_PROP {out_id}: {info['mb']}MB tris={info['tris_before']}->{info['tris_after']} godot={info['godot_size_xyz']}")
        shutil.rmtree(sub_dir, ignore_errors=True)
    return out


def process_polyhaven_ground():
    out = []
    for zip_stem, out_prefix, alb_hint in POLYHAVEN_GROUND:
        zp = os.path.join(DOWNLOADS, zip_stem + ".blend.zip")
        if not os.path.exists(zp):
            out.append({"id": out_prefix, "error": "missing"})
            continue
        sub_dir = os.path.join(TMP_DIR, "tex_" + zip_stem)
        if os.path.exists(sub_dir):
            shutil.rmtree(sub_dir, ignore_errors=True)
        os.makedirs(sub_dir, exist_ok=True)
        with zipfile.ZipFile(zp, 'r') as zf:
            zf.extractall(sub_dir)
        tdir = os.path.join(sub_dir, "textures")
        files = os.listdir(tdir) if os.path.isdir(tdir) else []
        picked = {}
        for fn in files:
            fl = fn.lower()
            if (f"_{alb_hint}_" in fl or "_diff_" in fl or "_col_" in fl) and not fl.endswith(".exr"):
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
            # Save directly with raw buffer copy -> 1024x1024
            loaded = save_resized_image(img, out_fp, 1024, noncol, use_jpg, force_square=1024)
            if loaded != img:
                bpy.data.images.remove(loaded)
            bpy.data.images.remove(img)
            saved[role] = {"file": os.path.basename(out_fp), "kb": round(os.path.getsize(out_fp) / 1024.0, 1)}
        out.append({"id": out_prefix, "maps": saved})
        print(f"PH_TEX {out_prefix}: {saved}")
        shutil.rmtree(sub_dir, ignore_errors=True)
    return out


def process_hdri():
    src = os.path.join(DOWNLOADS, "meadow_2_4k.exr")
    if not os.path.exists(src):
        return {"error": "missing"}
    out_fp = os.path.join(OUT_TEX, "meadow_2_2k.hdr")
    if os.path.exists(out_fp) and os.path.getsize(out_fp) > 1000000:
        return {"file": os.path.basename(out_fp), "mb": round(os.path.getsize(out_fp) / (1024.0 * 1024.0), 2), "cached": True}
    img = bpy.data.images.load(src, check_existing=False)
    img.scale(2048, 1024)
    img.filepath_raw = out_fp
    img.file_format = 'HDR'
    img.save()
    bpy.data.images.remove(img)
    return {"file": os.path.basename(out_fp), "mb": round(os.path.getsize(out_fp) / (1024.0 * 1024.0), 2)}


def main():
    # Wipe stale opt temp before run
    if os.path.exists(TEX_OPT_DIR):
        shutil.rmtree(TEX_OPT_DIR, ignore_errors=True)
    os.makedirs(TEX_OPT_DIR, exist_ok=True)

    manifest = {
        "ready_glbs": process_ready_glbs(),
        "polyhaven_props": process_polyhaven_props(),
        "polyhaven_ground": process_polyhaven_ground(),
        "hdri": process_hdri(),
    }
    clear_scene()
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    # Clean up scratch temp dir so gigabytes don't linger
    shutil.rmtree(TMP_DIR, ignore_errors=True)
    total_glb_mb = sum(
        os.path.getsize(os.path.join(OUT_GLB, fn)) / (1024.0 * 1024.0)
        for fn in os.listdir(OUT_GLB) if fn.endswith(".glb")
    )
    total_tex_mb = sum(
        os.path.getsize(os.path.join(OUT_TEX, fn)) / (1024.0 * 1024.0)
        for fn in os.listdir(OUT_TEX)
    )
    print(f"DONE: external_mit={total_glb_mb:.2f}MB polyhaven_tex={total_tex_mb:.2f}MB")
    return {"glb_mb": round(total_glb_mb, 2), "tex_mb": round(total_tex_mb, 2), "manifest": MANIFEST_PATH}


if __name__ == "__main__":
    main()
