"""
roblox_optimize.py - Make high-poly / AI-generated 3D models Roblox-ready.

Pipeline (each step can be switched off):
  1. Import        .glb .gltf .fbx .obj .stl .ply .blend
  2. Audit         tri counts, flat shading, primitive-built parts, missing UVs,
                   non-manifold edges, unapplied scale
  3. Clean         apply transforms, merge doubles, drop loose geometry,
                   recalculate normals
  4. High copy     keeps the untouched detail as the bake source
  5. Decimate      down to a triangle budget (iterates until it fits)
  6. Triangulate   so baked normals match what Roblox renders
  7. Smooth shade  smooth by angle (fixes the faceted "flat shading" look)
  8. UV unwrap     fresh non-overlapping UVs for baking
  9. Bake          normal map (and colour if the source had textures)
                   from the high copy onto the low-poly
 10. Split         any mesh over the Roblox limit is cut into chunks
 11. Export        one file with every chunk (keeps their positions) + PNG maps
                   + report.json

Run with Blender (4.2 LTS or newer):
  blender -b -P roblox_optimize.py -- --input model.glb --out ./out
or with the bpy Python module:
  python roblox_optimize.py --input model.glb --out ./out

Audit only (changes nothing):
  blender -b -P roblox_optimize.py -- --input model.glb --audit
"""

import argparse
import json
import math
import os
import sys
import time

import bpy
import bmesh
from mathutils import Matrix, Vector

ROBLOX_MAX_TRIS = 20000          # per MeshPart, enforced by Roblox on import
PRIMITIVE_NAMES = ("cube", "sphere", "uvsphere", "icosphere", "cylinder", "cone",
                   "torus", "plane", "circle", "capsule")


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def log(msg):
    print(f"[roblox-opt] {msg}", flush=True)


def blender_version():
    return bpy.app.version  # tuple, e.g. (5, 3, 1)


def tri_count(obj):
    """Triangles this mesh becomes once triangulated (what Roblox counts)."""
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def mesh_objects():
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]


def deselect_all():
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        if o is not None:
            o.select_set(False)


def make_active(obj, select_only=True):
    if select_only:
        deselect_all()
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def bbox_world(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def safe_name(name):
    keep = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
    return keep.strip("_") or "mesh"


def has_image_textures(obj):
    for slot in obj.material_slots:
        mat = slot.material
        if mat and mat.use_nodes:
            for n in mat.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image is not None:
                    return True
    return False


def base_color_of(mat):
    if mat is None:
        return (0.8, 0.8, 0.8, 1.0)
    if mat.use_nodes:
        b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if b is not None:
            return tuple(b.inputs["Base Color"].default_value)
    return tuple(mat.diffuse_color)


def needs_color_bake(obj):
    """Colour only needs a texture when the look can't be one flat colour:
    image textures, vertex colours, procedural nodes, or several different
    materials (the low-poly gets a single material)."""
    if has_image_textures(obj) or len(obj.data.color_attributes):
        return True
    mats = [s.material for s in obj.material_slots if s.material]
    for m in mats:
        if m.use_nodes:
            b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if b is not None and b.inputs["Base Color"].is_linked:
                return True
    colors = {tuple(round(c, 3) for c in base_color_of(m)) for m in mats}
    return len(colors) > 1


# --------------------------------------------------------------------------- #
# Import
# --------------------------------------------------------------------------- #

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_model(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == ".stl":
        bpy.ops.wm.stl_import(filepath=path)
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=path)
    elif ext == ".blend":
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = src.objects
        for o in dst.objects:
            if o is not None:
                bpy.context.scene.collection.objects.link(o)
    else:
        raise SystemExit(f"Unsupported file type: {ext}")

    # Drop everything that is not geometry (cameras, lights, armatures stay out
    # of a static prop export).
    for o in list(bpy.context.scene.objects):
        if o.type not in ("MESH",):
            if o.type == "ARMATURE":
                log(f"warning: armature '{o.name}' ignored - this tool is for static meshes")
            bpy.data.objects.remove(o, do_unlink=True)

    objs = mesh_objects()
    if not objs:
        raise SystemExit("No mesh objects found in the file.")
    return objs


# --------------------------------------------------------------------------- #
# Audit
# --------------------------------------------------------------------------- #

def audit(objs):
    """Return a per-object report of the problems from the checklist."""
    rows = []
    for o in objs:
        me = o.data
        polys = len(me.polygons)
        smooth = sum(1 for p in me.polygons if p.use_smooth)
        bm = bmesh.new()
        bm.from_mesh(me)
        non_manifold = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary)
        open_edges = sum(1 for e in bm.edges if e.is_boundary)
        bm.free()

        name_l = o.name.lower().replace("_", "").replace(".", "")
        primitive_like = (
            any(name_l.startswith(p) for p in PRIMITIVE_NAMES)
            or (len(me.vertices) in (8, 24) and polys in (6, 12))   # raw cube
        )

        issues = []
        tris = tri_count(o)
        if tris > ROBLOX_MAX_TRIS:
            issues.append(f"over Roblox limit ({tris} > {ROBLOX_MAX_TRIS} tris)")
        if polys and smooth / polys < 0.5:
            issues.append("flat shaded (faceted look)")
        if primitive_like:
            issues.append("looks like a raw primitive - should be blockout only")
        if not me.uv_layers:
            issues.append("no UVs")
        if non_manifold:
            issues.append(f"{non_manifold} non-manifold edges")
        if any(abs(s - 1.0) > 1e-4 for s in o.scale) or any(abs(r) > 1e-4 for r in o.rotation_euler):
            issues.append("unapplied rotation/scale")

        rows.append({
            "name": o.name,
            "tris": tris,
            "verts": len(me.vertices),
            "smooth_ratio": round(smooth / polys, 3) if polys else 0,
            "uv_maps": len(me.uv_layers),
            "materials": len([s for s in o.material_slots if s.material]),
            "has_textures": has_image_textures(o),
            "open_edges": open_edges,
            "non_manifold_edges": non_manifold,
            "issues": issues,
        })
    return rows


def print_audit(rows, title):
    log(f"--- {title} ---")
    total = sum(r["tris"] for r in rows)
    for r in rows:
        flag = "OK" if not r["issues"] else "; ".join(r["issues"])
        log(f"  {r['name'][:32]:32s} {r['tris']:>8,} tris  {flag}")
    log(f"  {'TOTAL':32s} {total:>8,} tris across {len(rows)} mesh(es)")


# --------------------------------------------------------------------------- #
# Clean
# --------------------------------------------------------------------------- #

def apply_transforms(objs):
    deselect_all()
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)


def clean_mesh(obj, merge_dist):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge_dist)
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    loose_e = [e for e in bm.edges if not e.link_faces]
    if loose_e:
        bmesh.ops.delete(bm, geom=loose_e, context="EDGES")
    degenerate = [f for f in bm.faces if f.calc_area() < 1e-12]
    if degenerate:
        bmesh.ops.delete(bm, geom=degenerate, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def join_objects(objs, name):
    deselect_all()
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = name
    return joined


# --------------------------------------------------------------------------- #
# Decimate / triangulate / smooth
# --------------------------------------------------------------------------- #

def apply_modifier_stack(obj):
    """Bake the modifier result into the mesh without using operators."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    new_me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = obj.data
    obj.modifiers.clear()
    obj.data = new_me
    if old.users == 0:
        bpy.data.meshes.remove(old)


def decimate_to(obj, target_tris, max_iter=6):
    current = tri_count(obj)
    if current <= target_tris:
        return current
    ratio = target_tris / current
    for _ in range(max_iter):
        mod = obj.modifiers.new("RobloxDecimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = max(min(ratio, 1.0), 0.0005)
        mod.use_collapse_triangulate = True
        mod.use_symmetry = False
        apply_modifier_stack(obj)
        current = tri_count(obj)
        if current <= target_tris:
            break
        ratio = (target_tris / current) * 0.97
    return current


def triangulate(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(obj.data)
    bm.free()


def smooth_by_angle(obj, angle_deg):
    """Smooth shading with hard edges kept above angle_deg. Mesh-level, so it
    survives export without needing the Smooth-by-Angle modifier."""
    me = obj.data
    angle = math.radians(angle_deg)
    if blender_version() >= (4, 1, 0):
        me.shade_smooth()
        me.set_sharp_from_angle(angle=angle)
    else:  # 4.0 and older
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.use_auto_smooth = True
        me.auto_smooth_angle = angle
    me.update()


# --------------------------------------------------------------------------- #
# UV + bake
# --------------------------------------------------------------------------- #

def unwrap_for_bake(obj, margin):
    me = obj.data
    uv = me.uv_layers.new(name="BakeUV")
    me.uv_layers.active = uv
    uv.active_render = True
    make_active(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=margin,
                             area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    # Keep only the bake UV on the export mesh - old UVs no longer match.
    for layer in [l for l in me.uv_layers if l.name != "BakeUV"]:
        me.uv_layers.remove(layer)


def new_bake_image(name, size, non_color):
    img = bpy.data.images.new(name, width=size, height=size, alpha=False, float_buffer=False)
    img.generated_color = (0.5, 0.5, 1.0, 1.0) if non_color else (0.5, 0.5, 0.5, 1.0)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    return img


def build_low_material(obj, color_img, normal_img, flat_color=None):
    """One clean Principled material that points at the baked maps."""
    mat = bpy.data.materials.new(f"{obj.name}_Roblox")
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.7
    if flat_color is not None:
        bsdf.inputs["Base Color"].default_value = flat_color

    nodes_for_bake = {}
    if color_img is not None:
        tc = nodes.new("ShaderNodeTexImage")
        tc.image = color_img
        tc.location = (-600, 300)
        links.new(tc.outputs["Color"], bsdf.inputs["Base Color"])
        nodes_for_bake["color"] = tc
    if normal_img is not None:
        tn = nodes.new("ShaderNodeTexImage")
        tn.image = normal_img
        tn.location = (-600, -100)
        nm = nodes.new("ShaderNodeNormalMap")
        nm.location = (-300, -100)
        nm.uv_map = "BakeUV"
        links.new(tn.outputs["Color"], nm.inputs["Color"])
        links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        nodes_for_bake["normal"] = tn

    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return mat, nodes_for_bake


def bake_pass(high, low, mat, img_node, bake_type, cage, ray, margin, samples):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.render.bake.margin = margin

    # The active image node is where Blender writes the bake.
    for n in mat.node_tree.nodes:
        n.select = False
    img_node.select = True
    mat.node_tree.nodes.active = img_node

    deselect_all()
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low

    kwargs = dict(type=bake_type, use_selected_to_active=True,
                  cage_extrusion=cage, max_ray_distance=ray, margin=margin,
                  use_clear=True, target="IMAGE_TEXTURES")
    if bake_type == "NORMAL":
        kwargs.update(normal_space="TANGENT")
    if bake_type == "DIFFUSE":
        kwargs.update(pass_filter={"COLOR"})
    bpy.ops.object.bake(**kwargs)


def save_image(img, path):
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()


# --------------------------------------------------------------------------- #
# Split into Roblox-sized chunks
# --------------------------------------------------------------------------- #

def _copy_keep_faces(src, keep_fn, name):
    dup = src.copy()
    dup.data = src.data.copy()
    dup.name = name
    bpy.context.scene.collection.objects.link(dup)
    bm = bmesh.new()
    bm.from_mesh(dup.data)
    drop = [f for f in bm.faces if not keep_fn(f)]
    if drop:
        bmesh.ops.delete(bm, geom=drop, context="FACES")
    bm.to_mesh(dup.data)
    bm.free()
    return dup


def split_to_limit(obj, limit):
    """Recursively cut a mesh in half along its longest axis (by face centre)
    until every piece fits under `limit` triangles. Pieces keep their world
    position, UVs and material, so they line up again in Studio."""
    if tri_count(obj) <= limit:
        return [obj]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    centres = [f.calc_center_median() for f in bm.faces]
    bm.free()
    lo = Vector((min(c.x for c in centres), min(c.y for c in centres), min(c.z for c in centres)))
    hi = Vector((max(c.x for c in centres), max(c.y for c in centres), max(c.z for c in centres)))
    axis = max(range(3), key=lambda i: hi[i] - lo[i])
    vals = sorted(c[axis] for c in centres)
    cut = vals[len(vals) // 2]

    a = _copy_keep_faces(obj, lambda f: f.calc_center_median()[axis] < cut, obj.name + "_a")
    b = _copy_keep_faces(obj, lambda f: f.calc_center_median()[axis] >= cut, obj.name + "_b")
    old_me = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if old_me.users == 0:
        bpy.data.meshes.remove(old_me)
    return split_to_limit(a, limit) + split_to_limit(b, limit)


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #

def set_origin_bottom_center(objs):
    lo, hi = bbox_world(objs)
    pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    for o in objs:
        o.data.transform(Matrix.Translation(-pivot))
        o.location = Vector((0, 0, 0))


def export(objs, path, fmt):
    deselect_all()
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if fmt == "fbx":
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True,
                                 apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
                                 axis_forward="-Z", axis_up="Y",
                                 mesh_smooth_type="FACE", use_triangles=True,
                                 path_mode="COPY", embed_textures=False,
                                 add_leaf_bones=False, bake_anim=False)
    elif fmt == "glb":
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                                  export_yup=True, export_apply=True)
    elif fmt == "obj":
        bpy.ops.wm.obj_export(filepath=path, export_selected_objects=True,
                              export_triangulated_mesh=True, export_materials=True,
                              path_mode="COPY")


def render_preview(objs, path, size=768):
    """Quick Cycles turntable-angle still of the final low-poly for QA."""
    scene = bpy.context.scene
    lo, hi = bbox_world(objs)
    centre = (lo + hi) / 2
    radius = max((hi - lo).length / 2, 1e-3)

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam)
    direction = Vector((1.0, -1.3, 0.8)).normalized()
    cam.location = centre + direction * radius * 3.2
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = 50
    scene.camera = cam

    sun_data = bpy.data.lights.new("PreviewSun", "SUN")
    sun_data.energy = 3.0
    sun = bpy.data.objects.new("PreviewSun", sun_data)
    sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(30))
    scene.collection.objects.link(sun)

    if scene.world is None:
        scene.world = bpy.data.worlds.new("PreviewWorld")
    scene.world.use_nodes = True
    bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.19, 0.22, 1)
        bg.inputs["Strength"].default_value = 0.8

    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)

    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.objects.remove(sun, do_unlink=True)


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    p = argparse.ArgumentParser(description="Make 3D models Roblox-ready.")
    p.add_argument("--input", required=True, help="model file (.glb .gltf .fbx .obj .stl .ply .blend)")
    p.add_argument("--out", default=None, help="output folder (default: <input>_roblox)")
    p.add_argument("--name", default=None, help="base name for output files")
    p.add_argument("--audit", action="store_true", help="report problems only, change nothing")
    p.add_argument("--tri-budget", type=int, default=8000,
                   help="total triangles for the whole asset (default 8000)")
    p.add_argument("--max-tris-per-mesh", type=int, default=ROBLOX_MAX_TRIS,
                   help="split any mesh above this (Roblox limit 20000)")
    p.add_argument("--join", action="store_true", help="join all parts into one mesh first")
    p.add_argument("--smooth-angle", type=float, default=35.0,
                   help="edges sharper than this stay hard (degrees, default 35)")
    p.add_argument("--bake", choices=["auto", "normal", "full", "none"], default="auto",
                   help="auto: normal + colour when the source has materials")
    p.add_argument("--texture-size", type=int, default=1024, choices=[256, 512, 1024, 2048, 4096])
    p.add_argument("--cage", type=float, default=None,
                   help="bake cage extrusion in metres (default: 1.5%% of model size)")
    p.add_argument("--bake-samples", type=int, default=16)
    p.add_argument("--merge-distance", type=float, default=None,
                   help="weld verts closer than this (default: 0.0001 x model size)")
    p.add_argument("--origin", choices=["bottom", "keep"], default="bottom",
                   help="pivot at bottom-centre (good for props) or keep")
    p.add_argument("--format", choices=["fbx", "glb", "obj"], default="fbx")
    p.add_argument("--preview", action="store_true", help="render a QA preview PNG")
    p.add_argument("--save-blend", action="store_true", help="also save the working .blend")
    return p.parse_args(argv)


def main():
    a = parse_args()
    t0 = time.time()
    src = os.path.abspath(a.input)
    base = safe_name(a.name or os.path.splitext(os.path.basename(src))[0])
    out = os.path.abspath(a.out or os.path.splitext(src)[0] + "_roblox")

    reset_scene()
    objs = import_model(src)
    log(f"Blender {bpy.app.version_string} | imported {len(objs)} mesh(es) from {os.path.basename(src)}")

    before = audit(objs)
    print_audit(before, "AUDIT (input)")
    if a.audit:
        print(json.dumps({"input": src, "objects": before}, indent=2))
        return

    if a.max_tris_per_mesh > ROBLOX_MAX_TRIS:
        log(f"warning: --max-tris-per-mesh capped at Roblox limit {ROBLOX_MAX_TRIS}")
        a.max_tris_per_mesh = ROBLOX_MAX_TRIS
    os.makedirs(out, exist_ok=True)

    # 3. clean
    apply_transforms(objs)
    lo, hi = bbox_world(objs)
    size = max((hi - lo).length, 1e-4)
    merge = a.merge_distance if a.merge_distance is not None else size * 1e-4
    for o in objs:
        clean_mesh(o, merge)
    if a.join and len(objs) > 1:
        objs = [join_objects(objs, base)]

    total_in = sum(tri_count(o) for o in objs)
    budget = max(a.tri_budget, 12 * len(objs))
    bake_normal = a.bake in ("auto", "normal", "full")
    cage = a.cage if a.cage is not None else size * 0.015
    ray = cage * 2.5
    margin_px = max(4, a.texture_size // 128)

    results, finals = [], []
    for i, high in enumerate(objs):
        name = safe_name(high.name) if len(objs) > 1 else base
        high.name = f"{name}_HIGH"
        share = tri_count(high) / total_in if total_in else 1 / len(objs)
        target = max(12, int(budget * share))

        # 4. low copy
        low = high.copy()
        low.data = high.data.copy()
        low.name = name
        bpy.context.scene.collection.objects.link(low)

        # 5-7. decimate, triangulate, smooth
        t_before = tri_count(low)
        t_after = decimate_to(low, target)
        triangulate(low)
        smooth_by_angle(low, a.smooth_angle)
        smooth_by_angle(high, a.smooth_angle)   # so the bake source is smooth too
        log(f"{name}: {t_before:,} -> {t_after:,} tris (target {target:,})")

        bake_color = a.bake == "full" or (a.bake == "auto" and needs_color_bake(high))
        first_mat = next((sl.material for sl in high.material_slots if sl.material), None)
        flat_color = None if bake_color else base_color_of(first_mat)
        maps = {}
        if not (bake_normal or bake_color):
            mat, _ = build_low_material(low, None, None, flat_color)
        if bake_normal or bake_color:
            # 8. UVs
            unwrap_for_bake(low, margin=0.004)
            color_img = new_bake_image(f"{name}_color", a.texture_size, False) if bake_color else None
            normal_img = new_bake_image(f"{name}_normal", a.texture_size, True) if bake_normal else None

            # Bake source needs its own materials intact; low gets a fresh one.
            if not high.material_slots or not any(s.material for s in high.material_slots):
                m = bpy.data.materials.new(f"{name}_src")
                m.use_nodes = True
                high.data.materials.append(m)
            mat, bake_nodes = build_low_material(low, color_img, normal_img, flat_color)

            # 9. bake
            if normal_img is not None:
                log(f"{name}: baking normal map {a.texture_size}px ...")
                bake_pass(high, low, mat, bake_nodes["normal"], "NORMAL", cage, ray, margin_px, a.bake_samples)
                p = os.path.join(out, f"{name}_normal.png")
                save_image(normal_img, p)
                maps["normal"] = os.path.basename(p)
            if color_img is not None:
                log(f"{name}: baking colour map {a.texture_size}px ...")
                bake_pass(high, low, mat, bake_nodes["color"], "DIFFUSE", cage, ray, margin_px, a.bake_samples)
                p = os.path.join(out, f"{name}_color.png")
                save_image(color_img, p)
                maps["color"] = os.path.basename(p)

        # 10. split
        pieces = split_to_limit(low, a.max_tris_per_mesh)
        if len(pieces) > 1:
            for k, pc in enumerate(pieces, 1):
                pc.name = f"{name}_part{k:02d}"
            log(f"{name}: split into {len(pieces)} chunks under {a.max_tris_per_mesh:,} tris")
        finals.extend(pieces)
        results.append({"name": name, "tris_in": t_before, "tris_out": t_after,
                         "flat_color": [round(c, 4) for c in flat_color] if flat_color else None,
                         "chunks": [{"name": pc.name, "tris": tri_count(pc)} for pc in pieces],
                         "maps": maps})

    # remove high-poly sources before export
    for o in list(bpy.context.scene.objects):
        if o.name.endswith("_HIGH"):
            bpy.data.objects.remove(o, do_unlink=True)

    if a.origin == "bottom":
        set_origin_bottom_center(finals)

    # 11. export
    ext = {"fbx": ".fbx", "glb": ".glb", "obj": ".obj"}[a.format]
    model_path = os.path.join(out, base + ext)
    export(finals, model_path, a.format)
    log(f"exported {model_path}")

    preview_path = None
    if a.preview:
        preview_path = os.path.join(out, base + "_preview.png")
        render_preview(finals, preview_path)
        log(f"preview {preview_path}")

    if a.save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, base + ".blend"))

    after = audit(finals)
    print_audit(after, "AUDIT (output)")
    lo, hi = bbox_world(finals)
    dims = hi - lo
    report = {
        "input": src,
        "output": model_path,
        "blender": bpy.app.version_string,
        "settings": {k: v for k, v in vars(a).items()},
        "tris_in_total": total_in,
        "tris_out_total": sum(tri_count(o) for o in finals),
        "meshes_out": len(finals),
        "max_tris_any_mesh": max(tri_count(o) for o in finals),
        "roblox_limit_ok": all(tri_count(o) <= ROBLOX_MAX_TRIS for o in finals),
        "size_m": [round(dims.x, 4), round(dims.y, 4), round(dims.z, 4)],
        "size_studs_approx": [round(d / 0.28, 2) for d in (dims.x, dims.y, dims.z)],
        "objects": results,
        "audit_input": before,
        "audit_output": after,
        "preview": preview_path,
        "seconds": round(time.time() - t0, 1),
    }
    with open(os.path.join(out, "report.json"), "w") as f:
        json.dump(report, f, indent=2)
    log(f"done in {report['seconds']}s | {report['tris_in_total']:,} -> {report['tris_out_total']:,} tris "
        f"| {report['meshes_out']} mesh(es) | Roblox limit OK: {report['roblox_limit_ok']}")


if __name__ == "__main__":
    main()
