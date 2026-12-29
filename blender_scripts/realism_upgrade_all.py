"""
Batch Blender 5.3 Realism Geometry & Shading Pass across all Tank, Companion,
and Arena Prop GLBs in godot_project/assets/.

What it does per .glb (preserving exact hierarchies, pivots, origins, UVs,
decals, and -colonly collision proxies):
  1. Adds a small clamped 2-segment Angle Bevel (limit=34 deg, width=0.008-0.018m)
     to turn sharp blocky 90-degree CGI corners into real light-catching beveled armor.
  2. Applies clean angle-controlled smooth shading (EdgeSplit at 40 deg after smooth)
     so barrels, hulls, sandbags, drums, and pipes shade smoothly without dark artifacts.
  3. Subtly tunes Principled BSDF roughness/metallic for 85/15 grounded realism
     (matte painted armor >= 0.58 roughness, bare metal crisp, softer emissives).
"""

import os
import math
import bpy
from mathutils import Vector
import tank_common as tc

GODOT_ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'godot_project', 'assets')


def _tune_materials():
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.node_tree is None:
            continue
        bsdf = None
        for n in mat.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                bsdf = n
                break
        if bsdf is None:
            continue
        # Soften harsh neon emission slightly so glows look grounded
        if 'Emission Strength' in bsdf.inputs:
            es = bsdf.inputs['Emission Strength'].default_value
            if es > 2.2:
                bsdf.inputs['Emission Strength'].default_value = min(es, 2.2)
        # Kill toy-plastic specular sheen on matte/painted surfaces (unless texture-driven)
        met = bsdf.inputs['Metallic'].default_value if 'Metallic' in bsdf.inputs else 0.0
        if 'Roughness' in bsdf.inputs and not bsdf.inputs['Roughness'].is_linked:
            r = bsdf.inputs['Roughness'].default_value
            if met < 0.5:
                bsdf.inputs['Roughness'].default_value = max(r, 0.62)
            else:
                bsdf.inputs['Roughness'].default_value = max(0.26, min(r, 0.48))
        if 'Specular IOR Level' in bsdf.inputs and met < 0.5:
            bsdf.inputs['Specular IOR Level'].default_value = 0.28


def _process_mesh(obj, bevel_w):
    nm = obj.name.lower()
    if obj.type != 'MESH' or obj.data is None:
        return False
    if nm.endswith("-colonly") or nm.endswith("-col") or "sign_face" in nm or "decal" in nm:
        return False
    if len(obj.data.polygons) == 0 or len(obj.data.vertices) > 18000:
        return False

    # Skip wafer-thin flat planes (floor pads / signs)
    dims = obj.dimensions
    min_dim = min(abs(dims.x), abs(dims.y), abs(dims.z))
    max_dim = max(abs(dims.x), abs(dims.y), abs(dims.z))
    if max_dim < 0.06 or min_dim < 0.025:
        return False

    # Ensure single-user mesh data before modifying
    if obj.data.users > 1:
        obj.data = obj.data.copy()

    # Select & smooth shade
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for p in obj.data.polygons:
        p.use_smooth = True

    # Apply subtle clamped angle bevel ONLY on chunky low/mid-poly meshes
    if len(obj.data.polygons) <= 3500:
        eff_w = min(bevel_w, min_dim * 0.14)
        if eff_w >= 0.004:
            bev = obj.modifiers.new(name="_RealBevel", type='BEVEL')
            bev.affect = 'EDGES'
            bev.limit_method = 'ANGLE'
            bev.angle_limit = math.radians(36.0)
            bev.width = eff_w
            bev.segments = 2
            bev.use_clamp_overlap = True
            bev.harden_normals = False
            try:
                bpy.ops.object.modifier_apply(modifier=bev.name)
            except Exception:
                try:
                    obj.modifiers.remove(bev)
                except Exception:
                    pass

    # Clean edge split at 42 deg so curved surfaces shade smooth & flats stay crisp
    es = obj.modifiers.new(name="_RealSplit", type='EDGE_SPLIT')
    es.use_edge_angle = True
    es.split_angle = math.radians(42.0)
    es.use_edge_sharp = True
    try:
        bpy.ops.object.modifier_apply(modifier=es.name)
    except Exception:
        try:
            obj.modifiers.remove(es)
        except Exception:
            pass
    return True


def upgrade_glb(glb_path, bevel_w=0.015):
    tc.clear_scene()
    bpy.ops.import_scene.gltf(filepath=glb_path)
    touched = 0
    for obj in list(bpy.data.objects):
        if obj.type == 'MESH':
            if _process_mesh(obj, bevel_w):
                touched += 1
    _tune_materials()

    # Re-export full imported scene preserving exact hierarchy/pivots/origins!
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
    return touched


def upgrade_folder(rel_subdir, bevel_w=0.014, recursive=False, limit=0):
    root_dir = os.path.join(GODOT_ASSETS, rel_subdir)
    paths = []
    if recursive:
        for dp, _dn, fns in os.walk(root_dir):
            for fn in sorted(fns):
                if fn.lower().endswith(".glb"):
                    paths.append(os.path.join(dp, fn))
    else:
        for fn in sorted(os.listdir(root_dir)):
            if fn.lower().endswith(".glb"):
                paths.append(os.path.join(root_dir, fn))
    if limit > 0:
        paths = paths[:limit]

    ok = 0
    errs = []
    meshes_total = 0
    for p in paths:
        try:
            meshes_total += upgrade_glb(p, bevel_w=bevel_w)
            ok += 1
        except Exception as exc:
            errs.append(f"{os.path.basename(p)}: {exc}")
    return {"folder": rel_subdir, "upgraded": ok, "total": len(paths), "meshes_beveled": meshes_total, "errors": errs[:5]}
