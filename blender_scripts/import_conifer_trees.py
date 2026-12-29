"""
Extract, inspect, optimize, and export the 3 downloaded Poly Haven evergreen
conifer tree packs (fir_sapling_medium, fir_tree_01, pine_tree_01) into
game-ready .glb files for Forest Sawmill (Blender 5.3.1 -> Godot 4.8).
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
OUT_WW = os.path.join(PROJ, "assets", "ww_pack")
TMP = os.path.join(tempfile.gettempdir(), 'scratch', 'conifer_tmp')
os.makedirs(OUT_WW, exist_ok=True)
os.makedirs(TMP, exist_ok=True)

TREES = [
    ("fir_sapling_medium_4k.blend.zip", "ph_fir_sapling", 5.8, 45000),
    ("fir_tree_01_4k.blend.zip", "ph_fir_tree", 9.8, 65000),
    ("pine_tree_01_4k.blend (1).zip", "ph_pine_tree", 11.0, 65000),
]


def _pick_single_tree_objs(all_objs):
    """Pick a single clean full tree variant (prefer LOD1 / variant _a / largest non-LOD0)."""
    meshes = [o for o in all_objs if o.type == "MESH"]
    print(f"  Found {len(meshes)} mesh objects:")
    for o in sorted(meshes, key=lambda x: x.name):
        tris = len(o.data.polygons) if o.data else 0
        print(f"    - {o.name}: {tris} polys, dims=({o.dimensions.x:.2f},{o.dimensions.y:.2f},{o.dimensions.z:.2f})")

    # Group by variant letter if names end in _a/_b/_c or contain _a_/_b_/_c_
    # Always avoid LOD0 if LOD1 exists, and avoid Curve/empty/branch-only scrap
    def _is_good_lod(name: str) -> int:
        nl = name.lower()
        if "lod2" in nl:
            return 3
        if "lod1" in nl:
            return 2
        if "lod0" in nl:
            return 0
        return 1

    # Prefer a single variant (e.g. 'a' if _a/_b/_c exist)
    has_lod1 = any("lod1" in o.name.lower() for o in meshes)
    has_lod2 = any("lod2" in o.name.lower() for o in meshes)
    cand = meshes
    if has_lod2:
        cand = [o for o in meshes if "lod2" in o.name.lower() or ("lod" not in o.name.lower() and "bark" not in o.name.lower())]
        # If LOD2 alone is a whole tree, keep only LOD2
        lod2_only = [o for o in meshes if "lod2" in o.name.lower()]
        if lod2_only:
            cand = lod2_only
    elif has_lod1:
        lod1_only = [o for o in meshes if "lod1" in o.name.lower()]
        if lod1_only:
            cand = lod1_only

    # If multiple variants (_a, _b, _c) remain, pick just variant 'a' (or first)
    names_l = [o.name.lower() for o in cand]
    if any(re.search(r"(^|_)a(_|$|\.)", n) for n in names_l) and any(re.search(r"(^|_)b(_|$|\.)", n) for n in names_l):
        var_a = [o for o in cand if re.search(r"(^|_)a(_|$|\.)", o.name.lower())]
        if var_a:
            cand = var_a

    # Also ensure we didn't drop trunk when only twig LOD existed (check height)
    if cand:
        # Check if multiple objects are needed at the same origin (e.g. trunk + twigs)
        # If we filtered down to >1 object whose X positions are spaced apart (>3m), pick the one closest to origin
        centers_x = [o.location.x for o in cand]
        if len(cand) > 1 and (max(centers_x) - min(centers_x)) > 3.0:
            # Group by rounded X position (cluster per tree)
            clusters = {}
            for o in cand:
                key = round(o.location.x / 3.0)
                clusters.setdefault(key, []).append(o)
            best_key = min(clusters.keys(), key=lambda k: abs(k))
            cand = clusters[best_key]

    print(f"  Selected {len(cand)} obj(s): {[o.name for o in cand]}")
    return cand


def _set_alpha_dither_and_double_sided():
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        mat.use_backface_culling = False
        for n in mat.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                a_in = n.inputs.get("Alpha")
                if a_in and a_in.is_linked:
                    if hasattr(mat, "surface_render_method"):
                        mat.surface_render_method = "DITHERED"


def _export_one(zfn: str, out_id: str, target_h: float, max_tris: int):
    zp = os.path.join(DL, zfn)
    if not os.path.exists(zp):
        print(f"[SKIP] Missing {zp}")
        return
    sd = os.path.join(TMP, out_id)
    if os.path.exists(sd):
        shutil.rmtree(sd, ignore_errors=True)
    os.makedirs(sd, exist_ok=True)
    print(f"\n=== Extracting {zfn} -> {out_id}.glb ===")
    with zipfile.ZipFile(zp, "r") as zf:
        zf.extractall(sd)
    bfiles = [f for f in os.listdir(sd) if f.endswith(".blend")]
    if not bfiles:
        print(f"[ERR] No .blend inside {zfn}")
        shutil.rmtree(sd, ignore_errors=True)
        return
    bp = os.path.join(sd, bfiles[0])

    idm.clear_scene()
    with bpy.data.libraries.load(bp, link=False) as (df, dt):
        dt.objects = list(df.objects)
    loaded = []
    for o in dt.objects:
        if o and o.type == "MESH":
            bpy.context.scene.collection.objects.link(o)
            loaded.append(o)

    # Relink textures inside extracted folder
    for img in bpy.data.images:
        if img.filepath:
            bn = os.path.basename(img.filepath.replace("\\", "/"))
            cand = os.path.join(sd, "textures", bn)
            if os.path.exists(cand):
                img.filepath = cand
                img.reload()

    bpy.context.view_layer.update()
    keep = _pick_single_tree_objs(loaded)
    if not keep:
        shutil.rmtree(sd, ignore_errors=True)
        return
    for o in list(loaded):
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)

    # Clear animations & scale to target height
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

    # Keep meshes crisp: decimate ONLY if over budget
    tris_before = idm.total_tris(keep)
    if tris_before > max_tris:
        ratio = max(0.28, min(0.88, float(max_tris) / float(tris_before)))
        print(f"  Decimating {tris_before} -> target ~{max_tris} (ratio={ratio:.2f})")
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
    tris_after = idm.total_tris(keep)

    # Downscale 4K textures cleanly to 512px (fast load + crisp needles on projector + small GitHub GLB)
    idm.optimize_materials(keep, 512, out_id)
    _set_alpha_dither_and_double_sided()

    # Ground bottom-center at Z=0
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

    out_glb = os.path.join(OUT_WW, out_id + ".glb")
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
    mb = os.path.getsize(out_glb) / (1024.0 * 1024.0)
    print(f"  [EXPORTED] {out_glb} ({mb:.2f} MB, tris {tris_before} -> {tris_after}, H={mx.z-mn.z:.2f}m)")
    idm.clear_scene()
    shutil.rmtree(sd, ignore_errors=True)


def main():
    for zfn, oid, th, mtris in TREES:
        _export_one(zfn, oid, th, mtris)
    if os.path.exists(TMP):
        shutil.rmtree(TMP, ignore_errors=True)
    print("\nALL_CONIFERS_DONE")


if __name__ == "__main__":
    main()
