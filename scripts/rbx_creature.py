"""
rbx_creature.py - Bring a creature (dragon, pet, monster, any custom rig) into
Blender for animation and VFX work, using the same clips the game plays.

  blender -b -P rbx_creature.py -- stage --model IceDragon_rig.fbx \
      --textures Textures/Roblox_1K --clips clips/*.rbxm --out dragon.blend --hide Icosphere
  blender -b -P rbx_creature.py -- sockets --blend dragon.blend --json sockets.json
  blender -b -P rbx_creature.py -- sequence --blend dragon.blend --out shot.blend \
      --clips "Idle_Breathe:0-60,BreathCharge,BreathRelease:0-40,BreathRecover,Idle_Breathe" \
      --blend-frames 6 --json timeline.json

stage     import the model (.fbx/.glb/.blend), relink its PBR maps by file name
          (<Part>_BaseColor/Normal/Roughness/Metallic/Emission), import Roblox
          KeyframeSequences (.rbxm/.rbxmx) onto the rig by bone name, and
          write VFX sockets (mouth, chest, wing tips, tail tip, feet...)
sockets   find VFX sockets from bone names and the mesh: the mouth is the
          farthest head vertex along the head bone, wing tips are the ends of
          the longest wing chains, and so on. Writes bone + local offset
          (Blender bone axes) for rbx_fx3d.py specs. In Roblox the bone axes
          depend on the import, so AuraKit.luau uses marker Attachments
          placed in Studio instead (see examples/dragon-breath)
sequence  lay clips end to end on the NLA with cross-fades (no pops between
          clips), loop clips that are asked to run longer, add a timeline
          marker per clip plus the clips' own KeyframeMarkers, and write the
          frame table that VFX and SFX cues are timed from

Units: Roblox clips store bone offsets in studs. A rig imported 1:1 (1 Blender
unit = 1 stud, as when Studio imports it unscaled) needs no scale; otherwise
pass --loc-scale. Check an import with rbx_keyframes.py import --check.
"""

import argparse
import glob
import json
import math
import os
import re
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rbx_keyframes as rkf  # noqa: E402

MAP_KINDS = {
    "base": ("basecolor", "base_color", "colormap", "albedo", "diffuse", "color"),
    "normal": ("normalmap", "normal"),
    "rough": ("roughnessmap", "roughness"),
    "metal": ("metalnessmap", "metallic", "metalness"),
    "emit": ("emission", "emissive"),
}


def log(m):
    print(f"[rbx-creature] {m}", flush=True)


# --------------------------------------------------------------------------- #
# textures
# --------------------------------------------------------------------------- #

def _kind_of(stem):
    s = stem.lower().replace("-", "_")
    if "emissivemask" in s.replace("_", ""):
        return "mask"
    for kind, keys in MAP_KINDS.items():
        if any(s.endswith(k) or s.endswith("_" + k) for k in keys):
            return kind
    return None


def find_maps(tex_dir):
    """{part_or_'': {kind: path}} from file names like Body_BaseColor.png."""
    out = {}
    for path in sorted(glob.glob(os.path.join(tex_dir, "*"))):
        stem, ext = os.path.splitext(os.path.basename(path))
        if ext.lower() not in (".png", ".jpg", ".jpeg", ".tga", ".tif", ".tiff", ".exr"):
            continue
        kind = _kind_of(stem)
        if not kind:
            continue
        part = re.split(r"[_\-]", stem)[0] if "_" in stem or "-" in stem else ""
        out.setdefault(part.lower(), {})[kind] = path
    return out


def _part_for(mat, obj, maps):
    names = [mat.name, obj.name]
    for n in names:
        for token in reversed(re.split(r"[_\-. ]", n)):
            if token.lower() in maps:
                return token.lower()
    return next(iter(maps)) if len(maps) == 1 else None


def hex_lin(h):
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def build_material(mat, files, tint=(1.0, 1.0, 1.0), strength=1.0):
    """Principled BSDF from PBR maps, with Roblox's emissive formula when there
    is an EmissiveMask: SurfaceAppearance adds Mask x EmissiveStrength x
    EmissiveTint to the lighting and multiplies the sum by the ColorMap, so the
    glow colour here is ColorMap x Mask x Tint and Emission Strength plays the
    role of EmissiveStrength (scripts can change EmissiveStrength/Tint at run
    time; rbx_fx3d's 'material_keys' effect animates it the same way).
    An Emission map is only used when there is no mask."""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], out.inputs["Surface"])

    def img(path, color=True):
        im = bpy.data.images.load(path, check_existing=True)
        if not color:
            im.colorspace_settings.name = "Non-Color"
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = im
        return n

    def mul(a, b_sock):
        m = nt.nodes.new("ShaderNodeMix")
        m.data_type = "RGBA"
        m.blend_type = "MULTIPLY"
        m.inputs["Factor"].default_value = 1.0
        nt.links.new(a, m.inputs["A"])
        if isinstance(b_sock, tuple):
            m.inputs["B"].default_value = (*b_sock, 1.0)
        else:
            nt.links.new(b_sock, m.inputs["B"])
        return m.outputs["Result"]

    base_node = None
    if "base" in files:
        base_node = img(files["base"])
        nt.links.new(base_node.outputs["Color"], b.inputs["Base Color"])
    if "normal" in files:
        nm = nt.nodes.new("ShaderNodeNormalMap")      # Roblox normal maps are OpenGL (+Y), like Blender
        nt.links.new(img(files["normal"], False).outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if "rough" in files:
        nt.links.new(img(files["rough"], False).outputs["Color"], b.inputs["Roughness"])
    if "metal" in files:
        nt.links.new(img(files["metal"], False).outputs["Color"], b.inputs["Metallic"])
    sock = None
    if "mask" in files:
        mask = img(files["mask"], False).outputs["Color"]
        sock = mul(mask, base_node.outputs["Color"]) if base_node is not None else mask
        mode = "roblox"
    elif "emit" in files:
        sock = img(files["emit"]).outputs["Color"]
        mode = "emission-map"
    if sock is not None:
        tint_node = nt.nodes.new("ShaderNodeRGB")
        tint_node.name = tint_node.label = "EmissiveTint"
        tint_node.outputs[0].default_value = (*tint, 1.0)
        sock = mul(sock, tint_node.outputs[0])
        key = "Emission Color" if "Emission Color" in b.inputs else "Emission"
        nt.links.new(sock, b.inputs[key])
        b.inputs["Emission Strength"].default_value = strength
        mat["rbx_emissive"] = mode
    mat["rbx_maps"] = ",".join(sorted(files))


def relink_textures(tex_dir, tint=(1.0, 1.0, 1.0), strength=1.0):
    maps = find_maps(tex_dir)
    if not maps:
        log(f"no PBR maps found in {tex_dir}")
        return 0
    done = 0
    for obj in [o for o in bpy.data.objects if o.type == "MESH"]:
        for mat in obj.data.materials:
            if mat is None or mat.get("rbx_maps"):
                continue
            part = _part_for(mat, obj, maps)
            if part is None:
                continue
            build_material(mat, maps[part], tint, strength)
            done += 1
            log(f"material {mat.name}: {', '.join(sorted(maps[part]))} from '{part or 'single set'}'")
    return done


# --------------------------------------------------------------------------- #
# sockets
# --------------------------------------------------------------------------- #

def _bones(arm, *words, exclude=()):
    out = []
    for b in arm.data.bones:
        n = b.name.lower()
        if all(w in n for w in words) and not any(x in n for x in exclude):
            out.append(b)
    return out


def _side(b):
    n = b.name.lower()
    if n.endswith((".l", "_l", "-l", "left")) or ".l." in n:
        return "L"
    if n.endswith((".r", "_r", "-r", "right")) or ".r." in n:
        return "R"
    return "L" if b.head_local.x > 0 else "R"


def _chain_end(bones):
    """Deepest bone of a set (most parents)."""
    def depth(b):
        d = 0
        while b.parent:
            b, d = b.parent, d + 1
        return d
    return max(bones, key=lambda b: (depth(b), (b.tail_local - b.head_local).length)) if bones else None


def _local(arm, bone, world_rest):
    """Offset of a rest-pose point in a bone's local space (Blender units)."""
    m = arm.matrix_world @ bone.matrix_local
    return list(m.inverted() @ world_rest)


def _head_tip(arm, head_bone):
    """Farthest skinned vertex along the head bone direction: the snout/mouth."""
    axis = (head_bone.tail_local - head_bone.head_local).normalized()
    names = {head_bone.name} | {c.name for c in head_bone.children_recursive}
    best, best_d = None, -1e9
    for obj in [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == arm]:
        idx = {g.index for g in obj.vertex_groups if g.name in names}
        if not idx:
            continue
        mw = obj.matrix_world
        for v in obj.data.vertices:
            if any(g.group in idx and g.weight > 0.5 for g in v.groups):
                p = mw @ v.co
                d = (p - head_bone.head_local).dot(axis)
                if d > best_d:
                    best, best_d = p, d
    return best


def find_sockets(arm):
    S = {}

    def put(name, bone, world_rest):
        if bone is None or world_rest is None:
            return
        S[name] = {"bone": bone.name, "local": [round(x, 4) for x in _local(arm, bone, world_rest)],
                   "rest": [round(x, 4) for x in world_rest]}

    head = next(iter(_bones(arm, "head", exclude=("ik", "pole"))), None)
    jaw = next(iter(_bones(arm, "jaw")), None)
    if head:
        tip = _head_tip(arm, head)
        put("Head", head, (head.head_local + head.tail_local) / 2)
        if tip is not None:
            # mouth: a bit back from the snout tip, between the jaws
            mouth = tip.lerp(jaw.tail_local if jaw else head.tail_local, 0.35)
            # on the head bone, so a breath or beam origin doesn't drop when the jaw opens
            put("Mouth", head, mouth)
            put("Snout", head, tip)
            if jaw:
                put("Jaw", jaw, jaw.tail_local)
    def depth(b):                      # hierarchy depth: names like Spine / Chest don't sort
        return len(b.parent_recursive)  # in body order, parent chains do

    necks = sorted(_bones(arm, "neck"), key=lambda b: (depth(b), b.name))
    if necks:
        put("Throat", necks[0], necks[0].head_local)
    spines = sorted(_bones(arm, "spine") + _bones(arm, "chest"), key=lambda b: (depth(b), b.name))
    if spines:
        put("Chest", spines[-1], spines[-1].head_local)
        put("Back", spines[0], spines[0].head_local + Vector((0, 0, 0.5)))
    root = next(iter(_bones(arm, "pelvis") + _bones(arm, "hips") + _bones(arm, "cog")), None) \
        or arm.data.bones[0]
    put("Root", root, root.head_local)
    tails = _bones(arm, "tail")
    end = _chain_end(tails)
    if end:
        put("TailTip", end, end.tail_local)
        put("TailMid", sorted(tails, key=lambda b: b.name)[len(tails) // 2],
            sorted(tails, key=lambda b: b.name)[len(tails) // 2].head_local)
    wings = _bones(arm, "wing")
    for side in ("L", "R"):
        ws = [b for b in wings if _side(b) == side]
        if ws:
            tip = max(ws, key=lambda b: (b.tail_local - root.head_local).length)
            put(f"WingTip{side}", tip, tip.tail_local)
            base = min(ws, key=lambda b: (b.head_local - root.head_local).length)
            put(f"WingRoot{side}", base, base.head_local)
    for side in ("L", "R"):
        feet = [b for b in _bones(arm, "foot") + _bones(arm, "paw") + _bones(arm, "hand", exclude=("wing",))
                if _side(b) == side]
        for i, f in enumerate(sorted(feet, key=lambda b: b.head_local.y)):
            put(f"Foot{side}{i + 1}", f, f.tail_local)
    return S


# --------------------------------------------------------------------------- #
# sequence (NLA)
# --------------------------------------------------------------------------- #

def _action_named(name):
    exact = bpy.data.actions.get(name)
    if exact:
        return exact
    low = name.lower()
    hits = [a for a in bpy.data.actions if a.name.lower().endswith(low)]
    hits.sort(key=lambda a: (not a.get("rbx_frames"), len(a.name)))   # prefer imported game clips
    if not hits:
        raise SystemExit(f"no action named like '{name}'. Have: {', '.join(a.name for a in bpy.data.actions)}")
    return hits[0]


def parse_clips(text):
    """'Idle:0-60,Charge@0.6,Release:0-40~3' -> [(name, (a, b), speed, blend)].
    @speed retimes a clip, ~N sets the cross-fade (frames) into that clip."""
    out = []
    for item in [x.strip() for x in text.split(",") if x.strip()]:
        blend = None
        if "~" in item:
            item, bl = item.split("~", 1)
            blend = float(bl)
        speed = 1.0
        if "@" in item:
            item, sp = item.split("@", 1)
            speed = float(sp)
        rng = None
        if ":" in item:
            item, r = item.split(":", 1)
            a, b = r.split("-")
            rng = (float(a), float(b))
        out.append((item, rng, speed, blend))
    return out


def build_sequence(arm, clips, start=1, blend=6):
    ad = arm.animation_data or arm.animation_data_create()
    ad.action = None
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    tracks = [ad.nla_tracks.new(), ad.nla_tracks.new()]
    tracks[0].name, tracks[1].name = "ClipsA", "ClipsB"
    sc = bpy.context.scene
    table = []
    f = float(start)
    blends = [(c[3] if len(c) > 3 and c[3] is not None else blend) for c in clips]
    for i, clip in enumerate(clips):
        name, rng, speed = clip[0], clip[1], clip[2]
        act = _action_named(name)
        a0, a1 = act.frame_range
        src = rng or (a0, a1)
        length = (src[1] - src[0]) / speed
        clip_len = a1 - a0
        if i > 0:
            f -= blends[i]       # overlap for the cross-fade
        strip = tracks[i % 2].strips.new(f"{i:02d}_{name}", int(round(f)), act)
        strip.frame_start = f
        if src[1] - src[0] > clip_len + 0.5:
            # loop a cyclic clip: repeat the whole clip
            strip.action_frame_start, strip.action_frame_end = a0, a1
            strip.repeat = (src[1] - src[0]) / max(1.0, clip_len)
        else:
            strip.action_frame_start, strip.action_frame_end = src
        strip.scale = 1.0 / speed
        strip.frame_end = f + length
        strip.blend_type = "REPLACE"
        strip.extrapolation = "HOLD_FORWARD" if i == len(clips) - 1 else "NOTHING"
        strip.use_auto_blend = False     # first: with auto-blend on, Blender ignores manual blend values
        strip.blend_in = blends[i] if i > 0 else 0
        strip.blend_out = blends[i + 1] if i < len(clips) - 1 else 0
        sc.timeline_markers.new(f"clip:{name}", frame=int(round(f)))
        entry = {"clip": act.name, "name": name, "start": round(f, 2), "end": round(f + length, 2),
                 "src": [round(src[0], 2), round(src[1], 2)], "speed": speed, "markers": []}
        # clip markers (KeyframeMarkers imported as 'Clip:Marker' scene markers at clip-local frames)
        for m in list(sc.timeline_markers):
            if m.name.startswith(act.name + ":") and "@" not in m.name:
                local = (m.frame - src[0]) / speed
                if 0 <= local <= length:
                    entry["markers"].append({"name": m.name.split(":", 1)[1], "frame": round(f + local, 2)})
        table.append(entry)
        f += length
    sc.frame_start, sc.frame_end = int(start), int(round(f))
    return table


def apply_kicks(arm, kicks):
    """Additive recoil on top of the clips, for a release clip that is only a
    held pose: each kick turns bones by `deg` (bone-local X, Y, Z degrees)
    over `attack` frames up to `frame`, overshoots back by `overshoot`, and
    settles to zero `settle` frames after the peak. Keys go on a Combine NLA
    track above the clips, so the clips themselves are untouched.
    kicks: [{"frame": 74, "attack": 2, "settle": 12, "overshoot": 0.25,
             "bones": {"Head": [-10, 0, 0], ...}}]"""
    from mathutils import Euler
    ad = arm.animation_data or arm.animation_data_create()
    act = bpy.data.actions.new("Kicks")
    ad.action = act                    # keys go into this action, then it becomes a strip
    keyed = {}
    for k in kicks:
        f, att, st = float(k["frame"]), float(k.get("attack", 2)), float(k.get("settle", 12))
        ov = float(k.get("overshoot", 0.25))
        for bone, deg in k["bones"].items():
            pb = arm.pose.bones.get(bone)
            if pb is None:
                raise SystemExit(f"kick: no bone named {bone}")
            pb.rotation_mode = "QUATERNION"
            for fr, w in ((f - att, 0.0), (f, 1.0), (f + st * 0.45, -ov), (f + st, 0.0)):
                q = Euler([math.radians(d * w) for d in deg], "XYZ").to_quaternion()
                keyed.setdefault(bone, []).append((fr, q))
    for bone, keys in keyed.items():
        pb = arm.pose.bones[bone]
        for fr, q in sorted(keys, key=lambda x: x[0]):
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=fr, group=bone)
        pb.rotation_quaternion = (1, 0, 0, 0)
    tr = ad.nla_tracks.new()
    tr.name = "Kicks"
    a0, a1 = act.frame_range
    strip = tr.strips.new("Kicks", int(a0), act)    # the strip starts where the keys do: no time shift
    strip.frame_start, strip.frame_end = a0, a1
    strip.action_frame_start, strip.action_frame_end = a0, a1
    strip.blend_type = "COMBINE"
    strip.extrapolation = "NOTHING"
    ad.action = None
    log(f"kicks: {len(kicks)} on {', '.join(keyed)}")


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("stage")
    st.add_argument("--model", required=True)
    st.add_argument("--textures", default=None)
    st.add_argument("--clips", nargs="*", default=[])
    st.add_argument("--fps", type=int, default=30)
    st.add_argument("--loc-scale", type=float, default=1.0)
    st.add_argument("--hide", nargs="*", default=[], help="object names to hide (stray helpers)")
    st.add_argument("--tint", default="#ffffff", help="EmissiveTint (hex) for masked emission")
    st.add_argument("--emissive-strength", type=float, default=1.0, help="EmissiveStrength to start with")
    st.add_argument("--out", required=True)
    st.add_argument("--sockets-json", default=None)
    so = sub.add_parser("sockets")
    so.add_argument("--blend", required=True)
    so.add_argument("--json", default=None)
    sq = sub.add_parser("sequence")
    sq.add_argument("--blend", required=True)
    sq.add_argument("--clips", required=True)
    sq.add_argument("--blend-frames", type=float, default=6)
    sq.add_argument("--start", type=int, default=1)
    sq.add_argument("--out", required=True)
    sq.add_argument("--json", default=None)
    sq.add_argument("--kicks", default=None, help="JSON list of additive recoils (see apply_kicks)")
    a = p.parse_args(argv)

    if a.cmd == "stage":
        missing = [c for c in a.clips if not os.path.exists(c)]
        if missing:
            raise SystemExit("clip files not found: " + ", ".join(missing))
        arm = rkf.open_rig(a.model)
        for n in a.hide:
            o = bpy.data.objects.get(n)
            if o:
                o.hide_render = o.hide_viewport = True
        if a.textures:
            relink_textures(a.textures, hex_lin(a.tint), a.emissive_strength)
        seqs = rkf.load_all(a.clips) if a.clips else []
        bpy.context.scene.render.fps = a.fps
        bpy.context.scene.render.fps_base = 1.0
        for s in seqs:
            act = rkf.import_custom(arm, s, a.fps, a.loc_scale)
            n = max(1, round(s["length"] * a.fps))
            act.frame_range = (0, n)
            act["rbx_frames"] = n
            log(f"clip {act.name}: {s['length']:.2f}s{' loop' if s['loop'] else ''}")
        if arm.animation_data:
            arm.animation_data.action = None
        S = find_sockets(arm)
        arm["rbx_sockets"] = json.dumps(S)
        for k, v in S.items():
            log(f"socket {k:10s} bone {v['bone']:16s} local {v['local']}")
        if a.sockets_json:
            with open(a.sockets_json, "w") as fh:
                json.dump(S, fh, indent=1)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out))
        log(f"saved {a.out}")
    elif a.cmd == "sockets":
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
        arm = max((o for o in bpy.data.objects if o.type == "ARMATURE"), key=lambda o: len(o.data.bones))
        S = find_sockets(arm)
        print(json.dumps(S, indent=1))
        if a.json:
            with open(a.json, "w") as fh:
                json.dump(S, fh, indent=1)
    elif a.cmd == "sequence":
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
        arm = max((o for o in bpy.data.objects if o.type == "ARMATURE"), key=lambda o: len(o.data.bones))
        table = build_sequence(arm, parse_clips(a.clips), a.start, a.blend_frames)
        if a.kicks:
            apply_kicks(arm, json.loads(a.kicks))
        for e in table:
            log(f"{e['start']:7.1f}-{e['end']:7.1f}  {e['name']}  (src {e['src'][0]}-{e['src'][1]})")
        if a.json:
            with open(a.json, "w") as fh:
                json.dump({"fps": bpy.context.scene.render.fps, "clips": table}, fh, indent=1)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out))
        log(f"saved {a.out}")


if __name__ == "__main__":
    main()
