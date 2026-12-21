"""
rbx_keyframes.py - Read Roblox animations (.rbxm binary / .rbxmx XML
KeyframeSequences) without Studio: list, analyse timing like a pro animator,
and import them onto the R15 Blender rig from rbx_animate.py to study, edit
or retarget.

  python rbx_keyframes.py list    pack.rbxm
  python rbx_keyframes.py analyze pack.rbxm [more files/folders...] --json stats.json
  blender -b -P rbx_keyframes.py -- import pack.rbxm --rig rig.blend --out ref.blend [--only "Run,Idle"]
  blender -b -P rbx_keyframes.py -- import Evolve.rbxm Roar.rbxm --rig Dragon.fbx --out dragon.blend \
      --check "Roar=Roar"        # creature / custom rigs: any armature whose bone names match

Custom rigs (dragons, pets, skinned MeshParts): a Pose's CFrame is the bone's
local delta (Bone.Transform), which is the same space as Blender's pose-bone
matrix_basis, so it imports 1:1 by bone name. --check compares an imported
clip with a clip already baked into the rig file and prints the angle error.

Only reads files you give it. Animation packs keep their own licence: import
them to learn from or edit for your own game; publish under the account that
owns the licence, and don't redistribute the data.

Needs: pip install lz4 zstandard   (binary files are LZ4/ZSTD-compressed)
"""

import argparse
import json
import math
import os
import re
import statistics
import struct
import sys
import xml.etree.ElementTree as ET

# --------------------------------------------------------------------------- #
# Roblox binary format reader (only what animations need)
# --------------------------------------------------------------------------- #

MAGIC = b"<roblox!\x89\xff\r\n\x1a\n"


class Inst:
    __slots__ = ("cls", "ref", "props", "children", "parent")

    def __init__(self, cls, ref):
        self.cls, self.ref, self.props, self.children, self.parent = cls, ref, {}, [], None

    @property
    def name(self):
        return self.props.get("Name", "")

    def descendants(self):
        for c in self.children:
            yield c
            yield from c.descendants()


def _decompress(comp_len, raw_len, data):
    if comp_len == 0:
        return data[:raw_len]
    if data[:4] == b"\x28\xb5\x2f\xfd":
        import zstandard
        return zstandard.ZstdDecompressor().decompress(data, max_output_size=raw_len)
    import lz4.block
    return lz4.block.decompress(data, uncompressed_size=raw_len)


class R:
    def __init__(self, b):
        self.b, self.i = b, 0

    def u8(self):
        v = self.b[self.i]
        self.i += 1
        return v

    def u32(self):
        v = struct.unpack_from("<I", self.b, self.i)[0]
        self.i += 4
        return v

    def string(self):
        n = self.u32()
        s = self.b[self.i:self.i + n]
        self.i += n
        return s

    def interleaved(self, n, width=4):
        raw = self.b[self.i:self.i + n * width]
        self.i += n * width
        out = []
        for k in range(n):
            v = 0
            for w in range(width):
                v = (v << 8) | raw[w * n + k]
            out.append(v)
        return out


def _zig(v):
    return (v >> 1) ^ -(v & 1)


def _rfloat(v):
    bits = ((v >> 1) | ((v & 1) << 31)) & 0xFFFFFFFF
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def _refs(r, n):
    out, acc = [], 0
    for v in r.interleaved(n):
        acc += _zig(v)
        out.append(acc)
    return out


# rotation IDs: id-1 = 6*right + up, NormalId order +X,+Y,+Z,-X,-Y,-Z
_NORM = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (-1, 0, 0), (0, -1, 0), (0, 0, -1)]


def _basic_rot(i):
    rid = i - 1
    right, up = _NORM[rid // 6], _NORM[rid % 6]
    back = (right[1] * up[2] - right[2] * up[1],
            right[2] * up[0] - right[0] * up[2],
            right[0] * up[1] - right[1] * up[0])
    # columns are right, up, back -> row-major R00..R22
    return (right[0], up[0], back[0], right[1], up[1], back[1], right[2], up[2], back[2])


def _read_prop(r, typ, n):
    if typ == 0x01:
        return [r.string().decode("utf-8", "replace") for _ in range(n)]
    if typ == 0x02:
        return [bool(r.u8()) for _ in range(n)]
    if typ == 0x03:
        return [_zig(v) for v in r.interleaved(n)]
    if typ == 0x04:
        return [_rfloat(v) for v in r.interleaved(n)]
    if typ == 0x05:
        vals = struct.unpack_from(f"<{n}d", r.b, r.i)
        r.i += 8 * n
        return list(vals)
    if typ == 0x12:
        return r.interleaved(n)
    if typ == 0x13:
        return _refs(r, n)
    if typ == 0x10:
        rots = []
        for _ in range(n):
            rid = r.u8()
            if rid == 0:
                rots.append(struct.unpack_from("<9f", r.b, r.i))
                r.i += 36
            else:
                rots.append(_basic_rot(rid))
        xs = [_rfloat(v) for v in r.interleaved(n)]
        ys = [_rfloat(v) for v in r.interleaved(n)]
        zs = [_rfloat(v) for v in r.interleaved(n)]
        return [(xs[k], ys[k], zs[k]) + tuple(rots[k]) for k in range(n)]
    return None  # type not needed for animation


def read_binary(data):
    if data[:14] != MAGIC:
        raise ValueError("not a binary Roblox file")
    i = 32
    classes, insts = {}, {}
    parents = []
    while i < len(data):
        name = data[i:i + 4]
        comp, raw, _res = struct.unpack_from("<III", data, i + 4)
        i += 16
        body = data[i:i + (comp or raw)]
        i += comp or raw
        if name == b"END\0":
            break
        chunk = R(_decompress(comp, raw, body))
        if name == b"INST":
            cid = chunk.u32()
            cname = chunk.string().decode()
            chunk.u8()
            n = chunk.u32()
            refs = _refs(chunk, n)
            classes[cid] = (cname, refs)
            for ref in refs:
                insts[ref] = Inst(cname, ref)
        elif name == b"PROP":
            cid = chunk.u32()
            pname = chunk.string().decode()
            typ = chunk.u8()
            cname, refs = classes[cid]
            vals = _read_prop(chunk, typ, len(refs))
            if vals is not None:
                for ref, v in zip(refs, vals):
                    insts[ref].props[pname] = v
        elif name == b"PRNT":
            chunk.u8()
            n = chunk.u32()
            kids = _refs(chunk, n)
            pars = _refs(chunk, n)
            parents = list(zip(kids, pars))
    roots = []
    for kid, par in parents:
        k = insts.get(kid)
        if k is None:
            continue
        if par in insts:
            k.parent = insts[par]
            insts[par].children.append(k)
        else:
            roots.append(k)
    return roots


def read_xml(data):
    root = ET.fromstring(data)

    def build(el, parent):
        it = Inst(el.get("class"), el.get("referent"))
        it.parent = parent
        props = el.find("Properties")
        if props is not None:
            for p in props:
                nm = p.get("name")
                if p.tag in ("string", "ProtectedString"):
                    it.props[nm] = p.text or ""
                elif p.tag in ("float", "double"):
                    it.props[nm] = float(p.text)
                elif p.tag in ("int", "token", "int64"):
                    it.props[nm] = int(p.text)
                elif p.tag == "bool":
                    it.props[nm] = p.text == "true"
                elif p.tag == "CoordinateFrame":
                    keys = ["X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22"]
                    it.props[nm] = tuple(float(p.find(k).text) for k in keys)
        for c in el.findall("Item"):
            it.children.append(build(c, it))
        return it

    return [build(e, None) for e in root.findall("Item")]


def read_file(path):
    with open(path, "rb") as f:
        data = f.read()
    return read_binary(data) if data[:8] == b"<roblox!" and data[8:9] == b"\x89" else read_xml(data)


# --------------------------------------------------------------------------- #
# KeyframeSequence -> plain data
# --------------------------------------------------------------------------- #

EASING_STYLE = {0: "Linear", 1: "Constant", 2: "Elastic", 3: "Cubic", 4: "Bounce", 5: "CubicV2"}
EASING_DIR = {0: "In", 1: "Out", 2: "InOut"}
PRIORITY = {0: "Idle", 1: "Movement", 2: "Action", 3: "Core", 4: "Action2", 5: "Action3",
            6: "Action4", 1000: "Core"}


def sequences(roots, source=""):
    out = []
    stack = list(roots)
    while stack:
        it = stack.pop()
        if it.cls == "KeyframeSequence":
            out.append(to_seq(it, source))
        else:
            stack.extend(it.children)
    return out


def to_seq(ks, source):
    kfs = []
    for kf in [c for c in ks.children if c.cls == "Keyframe"]:
        poses, markers = {}, []

        def walk(node):
            for c in node.children:
                if c.cls == "Pose":
                    poses[c.name] = {
                        "cf": tuple(c.props.get("CFrame", (0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1))),
                        "w": c.props.get("Weight", 1.0),
                        "style": EASING_STYLE.get(c.props.get("EasingStyle", 0), "Linear"),
                        "dir": EASING_DIR.get(c.props.get("EasingDirection", 0), "In"),
                    }
                    walk(c)
                elif c.cls == "KeyframeMarker":
                    markers.append({"name": c.name, "value": c.props.get("Value", "")})
        walk(kf)
        kfs.append({"t": float(kf.props.get("Time", 0.0)), "name": kf.name,
                    "poses": poses, "markers": markers})
    kfs.sort(key=lambda k: k["t"])
    names = set().union(*[k["poses"].keys() for k in kfs]) if kfs else set()
    rig = "R15" if "UpperTorso" in names else "R6" if "Torso" in names else "Custom"
    path = []
    p = ks.parent
    while p is not None:
        path.append(p.name)
        p = p.parent
    return {"name": ks.name, "folder": "/".join(reversed(path)), "source": source,
            "loop": bool(ks.props.get("Loop", False)),
            "priority": PRIORITY.get(ks.props.get("Priority", 0), str(ks.props.get("Priority"))),
            "rig": rig, "length": kfs[-1]["t"] if kfs else 0.0, "keyframes": kfs}


def load_all(paths):
    seqs = []
    for p in paths:
        files = []
        if os.path.isdir(p):
            for dp, _, fs in os.walk(p):
                files += [os.path.join(dp, f) for f in fs if f.lower().endswith((".rbxm", ".rbxmx"))]
        else:
            files = [p]
        for f in sorted(files):
            try:
                seqs += sequences(read_file(f), os.path.basename(f))
            except Exception as e:  # noqa: BLE001
                print(f"[rbx-kf] skip {f}: {e}", file=sys.stderr)
    return dedupe(seqs)


def dedupe(seqs):
    seen, out = set(), []
    for s in seqs:
        key = (s["name"], s["rig"], round(s["length"], 3), len(s["keyframes"]))
        if key not in seen:
            seen.add(key)
            out.append(s)
    return out


# --------------------------------------------------------------------------- #
# Analysis
# --------------------------------------------------------------------------- #

CATEGORIES = [
    ("hit-react", r"\bhit\b|flinch|stagger|knock|hit react|hurt|recoil|impact|damage|get ?up"),
    ("jump", r"jump|^fall$|fall ?loop|freefall|\bland(ing)?\b|leap|vault|rebound|aerial"),
    ("run", r"\brun|sprint|dash|rush|jog"),
    ("walk", r"walk|stride|\bstep|strafe|crouch"),
    ("attack", r"attack|slash|strike|swing|\bcut|combo|stab|thrust|punch|kick|smash|slam|"
               r"cleave|reap|sweep|lunge|edge|verdict|break|\bpoint|reach|draw|touch|"
               r"needle|crosscut|\barc\b|knell|beat|branch|harvest|moon|crown|wake|bastion|"
               r"steel|standard fall|falling reed"),
    ("cast", r"\bcast|spell|magic|channel|charge|summon|beam|blast|burst|lance|surge|spark|"
             r"\bstar\b|glimmer|pulse|seal|\bcall\b|exhale|tempest|unbound|resolve|echo|confluence|rune"),
    ("idle", r"idle|stance|ready|guard|breath|stand|wait"),
    ("emote", r"emote|dance|wave|bow|cheer|clap|laugh|celebrat|taunt|salute|nod|sit"),
]


def category(name):
    n = name.lower()
    for cat, pat in CATEGORIES:
        if re.search(pat, n):
            return cat
    return "other"


def _angle(cf):
    r00, r11, r22 = cf[3], cf[7], cf[11]
    c = max(-1.0, min(1.0, (r00 + r11 + r22 - 1) / 2))
    return math.degrees(math.acos(c))


def _rel_angle(a, b):
    # angle of A^T B (rotation between two pose rotations)
    A = [a[3:6], a[6:9], a[9:12]]
    B = [b[3:6], b[6:9], b[9:12]]
    tr = sum(A[k][i] * B[k][i] for i in range(3) for k in range(3))
    return math.degrees(math.acos(max(-1.0, min(1.0, (tr - 1) / 2))))


def analyze_seq(s, fps=60):
    kfs = s["keyframes"]
    out = {"name": s["name"], "category": category(s["name"] + " " + s["folder"]),
           "rig": s["rig"], "loop": s["loop"], "priority": s["priority"],
           "seconds": round(s["length"], 3), "keyframes": len(kfs), "source": s["source"]}
    if len(kfs) < 2 or s["length"] <= 0:
        return out
    gaps = [kfs[i + 1]["t"] - kfs[i]["t"] for i in range(len(kfs) - 1)]
    out["key_gap_frames30_median"] = round(statistics.median(gaps) * 30, 1)
    styles = {}
    for k in kfs:
        for p in k["poses"].values():
            if p["w"] > 0:
                styles[p["style"] + ("" if p["style"] in ("Linear", "Constant") else "-" + p["dir"])] = \
                    styles.get(p["style"] + ("" if p["style"] in ("Linear", "Constant") else "-" + p["dir"]), 0) + 1
    out["easing"] = styles

    # per-joint amplitude and angular speed between keys
    joints = set().union(*[k["poses"].keys() for k in kfs]) - {"HumanoidRootPart"}
    amp = {j: max(_angle(k["poses"][j]["cf"]) for k in kfs if j in k["poses"]) for j in joints}
    out["max_joint_rotation_deg"] = round(max(amp.values()) if amp else 0, 1)
    arms = [j for j in amp if "Arm" in j or "Hand" in j]
    out["arm_rotation_deg"] = round(max((amp[j] for j in arms), default=0), 1)
    root = "LowerTorso" if s["rig"] == "R15" else "Torso"
    ys = [k["poses"][root]["cf"][1] for k in kfs if root in k["poses"]]
    out["root_bob_studs"] = round(max(ys) - min(ys), 3) if ys else 0
    out["keys_per_second"] = round(len(kfs) / s["length"], 1)
    # resample at 30 fps so baked (dense) and hand-keyed (sparse) clips compare
    tracks = {}
    for k in kfs:
        for j, p in k["poses"].items():
            if j in joints:
                tracks.setdefault(j, []).append((k["t"], p["cf"]))

    def at(track, t):
        if t <= track[0][0]:
            return track[0][1]
        for (t0, a), (t1, b) in zip(track, track[1:]):
            if t <= t1:
                u = 0 if t1 == t0 else (t - t0) / (t1 - t0)
                return tuple(x + (y - x) * u for x, y in zip(a, b))
        return track[-1][1]

    n = max(2, int(round(s["length"] * 30)) + 1)
    frames = [i / 30 for i in range(n)]
    speed = [0.0] * (n - 1)
    for tr in tracks.values():
        prev = at(tr, frames[0])
        for i in range(1, n):
            cur = at(tr, frames[i])
            speed[i - 1] += _rel_angle(prev, cur) * 30
            prev = cur
    if not speed or max(speed) <= 0:
        return out
    pk = max(range(len(speed)), key=lambda i: speed[i])
    lo = hi = pk
    while lo > 0 and speed[lo - 1] >= 0.5 * speed[pk]:
        lo -= 1
    while hi < len(speed) - 1 and speed[hi + 1] >= 0.5 * speed[pk]:
        hi += 1
    mean = statistics.mean(speed)
    out["peak_speed_deg_s"] = round(speed[pk])
    out["peak_at"] = round(pk / (n - 1), 3)
    out["anticipation_frames30"] = lo                     # frames before the fast part
    out["strike_frames30"] = hi - lo + 1                  # frames at >= 50% of peak speed
    out["recovery_frames30"] = (n - 1) - (hi + 1)         # frames after it
    out["snap_ratio"] = round(speed[pk] / mean, 2) if mean else 0
    out["hold_frames30"] = sum(1 for v in speed if v < 0.05 * speed[pk])
    return out


def summarize(rows):
    by = {}
    for r in rows:
        by.setdefault(r["category"], []).append(r)
    summary = {}
    metrics = ["seconds", "keyframes", "key_gap_frames30_median", "max_joint_rotation_deg",
               "arm_rotation_deg", "root_bob_studs", "peak_at", "anticipation_frames30",
               "strike_frames30", "recovery_frames30", "snap_ratio", "hold_frames30",
               "keys_per_second", "peak_speed_deg_s"]
    for cat, rs in sorted(by.items()):
        d = {"count": len(rs), "looped": sum(r["loop"] for r in rs)}
        for m in metrics:
            vals = [r[m] for r in rs if m in r]
            if vals:
                q = sorted(vals)
                d[m] = {"median": round(statistics.median(vals), 2),
                        "p25": round(q[len(q) // 4], 2), "p75": round(q[(3 * len(q)) // 4], 2)}
        ease = {}
        for r in rs:
            for k, v in r.get("easing", {}).items():
                ease[k] = ease.get(k, 0) + v
        tot = sum(ease.values()) or 1
        d["easing_share"] = {k: round(v / tot, 3) for k, v in sorted(ease.items(), key=lambda x: -x[1])[:5]}
        summary[cat] = d
    return summary


# --------------------------------------------------------------------------- #
# Blender import onto the rbx_animate.py R15 rig
# --------------------------------------------------------------------------- #

def open_rig(path):
    """Open a .blend, or import an .fbx/.glb/.gltf into an empty scene."""
    import bpy
    path = os.path.abspath(path)
    ext = os.path.splitext(path)[1].lower()
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=path)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False)
        elif ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=path)
        else:
            raise SystemExit(f"unsupported rig file: {path}")
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if not arms:
        raise SystemExit(f"no armature in {path}")
    return max(arms, key=lambda o: len(o.data.bones))


def import_custom(rig, s, fps, loc_scale=1.0):
    """Custom rig: Pose CFrame = bone-local delta = Blender matrix_basis."""
    import bpy
    from mathutils import Matrix, Vector
    act = bpy.data.actions.new(s["name"][:60])
    act.use_fake_user = True
    act["rbx_cyclic"] = s["loop"]
    act["rbx_priority"] = s["priority"]
    if rig.animation_data is None:
        rig.animation_data_create()
    rig.animation_data.action = act
    missing = set()
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for kf in s["keyframes"]:
        frame = kf["t"] * fps
        for name, p in kf["poses"].items():
            pb = rig.pose.bones.get(name)
            if pb is None:
                if name not in ("RootPart", "HumanoidRootPart"):
                    missing.add(name)
                continue
            cf = p["cf"]
            pb.rotation_quaternion = Matrix((cf[3:6], cf[6:9], cf[9:12])).to_quaternion()
            pb.location = Vector(cf[0:3]) * loc_scale
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=name)
            pb.keyframe_insert("location", frame=frame, group=name)
        for m in kf["markers"]:
            bpy.context.scene.timeline_markers.new(f"{s['name']}:{m['name']}", frame=int(round(frame)))
    if missing:
        print(f"[rbx-kf] '{s['name']}': {len(missing)} pose(s) have no bone of that name: "
              f"{', '.join(sorted(missing)[:8])}")
    return act


def check_against(rig, act, ref, fps, ref_fps):
    """Angle error (deg) between an imported action and a reference action."""
    import bpy
    import math as _m
    sc = bpy.context.scene
    errs = []
    n = int(act.frame_range[1])
    for f in range(0, n + 1, max(1, n // 24)):
        t = f / fps
        rig.animation_data.action = act
        sc.frame_set(f)
        a = {pb.name: pb.matrix_basis.to_quaternion() for pb in rig.pose.bones}
        rig.animation_data.action = ref
        rf = ref.frame_range[0] + t * ref_fps
        sc.frame_set(int(rf), subframe=rf - int(rf))
        for pb in rig.pose.bones:
            errs.append(_m.degrees(a[pb.name].rotation_difference(pb.matrix_basis.to_quaternion()).angle))
    rig.animation_data.action = act
    errs.sort()
    return {"bones": len(rig.pose.bones), "samples": len(errs),
            "mean_deg": round(sum(errs) / len(errs), 3), "p95_deg": round(errs[int(0.95 * (len(errs) - 1))], 3),
            "max_deg": round(errs[-1], 3)}


def blender_import(seqs, rig_blend, out, fps=30, loc_scale=1.0, checks=None):
    import bpy
    from mathutils import Matrix, Vector
    rig = open_rig(rig_blend)
    custom = [s for s in seqs if s["rig"] == "Custom"]
    if custom:
        from rbx_animate import action_fcurves  # same folder
        ref_fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
        bpy.context.scene.render.fps = fps
        bpy.context.scene.render.fps_base = 1.0
        for s in custom:
            act = import_custom(rig, s, fps, loc_scale)
            for fc in action_fcurves(act):
                if s["loop"] and not any(m.type == "CYCLES" for m in fc.modifiers):
                    fc.modifiers.new("CYCLES")
            n = max(1, round(s["length"] * fps))
            act.frame_range = (0, n)
            act["rbx_frames"] = n
            print(f"[rbx-kf] imported custom-rig clip '{act.name}' ({s['length']:.2f}s, "
                  f"{len(s['keyframes'])} keys{', loop' if s['loop'] else ''})")
        for pair in (checks or []):
            mine, _, theirs = pair.partition("=")
            act = next((x for x in bpy.data.actions if x.name.lower().endswith(mine.lower())
                        and x.get("rbx_frames")), None)
            ref = next((x for x in bpy.data.actions if x.name.lower().endswith(theirs.lower())
                        and not x.get("rbx_frames")), None)
            if act and ref:
                rep = check_against(rig, act, ref, fps, ref_fps)
                print(f"[rbx-kf] check {act.name} vs {ref.name}: {rep}")
            else:
                print(f"[rbx-kf] check '{pair}': clip or reference action not found")
        if all(s["rig"] == "Custom" for s in seqs):
            bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
            print(f"[rbx-kf] saved {out}")
            return [s["name"] for s in custom]
    stud = rig.get("stud", 0.28)
    rig["ik_legs"] = 0.0          # imported data is FK
    rig["ik_arms"] = 0.0
    # Roblox character space (front -Z, up +Y, right +X) -> Blender rig space
    # (front -Y, up +Z, character right = -X)
    A = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))
    interp = {"Linear": "LINEAR", "Constant": "CONSTANT", "Cubic": "CUBIC",
              "CubicV2": "CUBIC", "Elastic": "ELASTIC", "Bounce": "BOUNCE"}
    ease = {"In": "EASE_IN", "Out": "EASE_OUT", "InOut": "EASE_IN_OUT"}
    bpy.context.scene.render.fps = fps
    if rig.animation_data is None:
        rig.animation_data_create()
    made = []
    for s in seqs:
        if s["rig"] != "R15":
            print(f"[rbx-kf] skip '{s['name']}' ({s['rig']} - only R15 imports onto this rig)")
            continue
        act = bpy.data.actions.new(s["name"][:60])
        act.use_fake_user = True
        act["rbx_cyclic"] = s["loop"]
        act["rbx_priority"] = s["priority"]
        rig.animation_data.action = act
        for pb in rig.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
        for kf in s["keyframes"]:
            frame = kf["t"] * fps
            for name, p in kf["poses"].items():
                if name not in rig.pose.bones or name == "HumanoidRootPart":
                    continue
                cf = p["cf"]
                R_rb = Matrix((cf[3:6], cf[6:9], cf[9:12]))
                R_bl = A @ R_rb @ A.transposed()
                B = rig.data.bones[name].matrix_local.to_3x3()
                basis = B.transposed() @ R_bl @ B
                pb = rig.pose.bones[name]
                pb.rotation_quaternion = basis.to_quaternion()
                pb.location = B.transposed() @ (A @ Vector(cf[0:3]) * stud)
                pb.keyframe_insert("rotation_quaternion", frame=frame, group=name)
                pb.keyframe_insert("location", frame=frame, group=name)
            for m in kf["markers"]:
                bpy.context.scene.timeline_markers.new(f"{s['name']}:{m['name']}", frame=int(round(frame)))
        # easing: a Pose's style applies to the segment that starts at it
        styles = {}
        for kf in s["keyframes"]:
            for name, p in kf["poses"].items():
                styles[(name, round(kf["t"] * fps, 3))] = p
        from rbx_animate import action_fcurves  # same folder
        for fc in action_fcurves(act):
            b = fc.data_path.split('"')[1] if '"' in fc.data_path else None
            for kp in fc.keyframe_points:
                p = styles.get((b, round(kp.co.x, 3)))
                if p:
                    kp.interpolation = interp.get(p["style"], "BEZIER")
                    if kp.interpolation not in ("LINEAR", "CONSTANT"):
                        kp.easing = ease.get(p["dir"], "AUTO")
            if s["loop"] and not any(m.type == "CYCLES" for m in fc.modifiers):
                fc.modifiers.new("CYCLES")
        n = max(1, round(s["length"] * fps))
        act.frame_range = (0, n)
        act["rbx_frames"] = n
        made.append(act.name)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
    print(f"[rbx-kf] imported {len(made)} R15 animation(s) into {out}")
    return made


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("paths", nargs="+")
    an = sub.add_parser("analyze")
    an.add_argument("paths", nargs="+")
    an.add_argument("--json", default=None)
    im = sub.add_parser("import")
    im.add_argument("paths", nargs="+")
    im.add_argument("--rig", required=True)
    im.add_argument("--out", required=True)
    im.add_argument("--only", default=None, help="comma list of animation names (substring match)")
    im.add_argument("--fps", type=int, default=30)
    im.add_argument("--loc-scale", type=float, default=1.0,
                    help="custom rigs: Blender units per stud for bone offsets (1 if the rig was imported 1:1)")
    im.add_argument("--check", action="append", default=[],
                    help="custom rigs: CLIP=BAKED_ACTION, print the angle error against an action in the rig file")
    a = p.parse_args(argv)

    seqs = load_all(a.paths)
    if a.cmd == "list":
        for s in seqs:
            print(f"{s['rig']:6s} {s['length']:6.2f}s {len(s['keyframes']):3d} keys "
                  f"{'loop ' if s['loop'] else '     '}{s['priority']:9s} {s['folder']}/{s['name']}")
        print(f"{len(seqs)} animation(s)")
    elif a.cmd == "analyze":
        rows = [analyze_seq(s) for s in seqs]
        summ = summarize(rows)
        for cat, d in summ.items():
            def m(k):
                return d[k]["median"] if k in d else "-"
            print(f"{cat:10s} n={d['count']:3d}  len {m('seconds')}s  keys {m('keyframes')}  "
                  f"antic {m('anticipation_frames30')}f  strike {m('strike_frames30')}f  "
                  f"recover {m('recovery_frames30')}f  armRot {m('arm_rotation_deg')}deg  "
                  f"bob {m('root_bob_studs')}  snap {m('snap_ratio')}  hold {m('hold_frames30')}f  "
                  f"keys/s {m('keys_per_second')}")
        if a.json:
            with open(a.json, "w") as f:
                json.dump({"summary": summ, "animations": rows}, f, indent=1)
    elif a.cmd == "import":
        if a.only:
            keys = [k.strip().lower() for k in a.only.split(",")]
            seqs = [s for s in seqs if any(k in s["name"].lower() for k in keys)]
        blender_import(seqs, a.rig, a.out, a.fps, a.loc_scale, a.check)


if __name__ == "__main__":
    main()
