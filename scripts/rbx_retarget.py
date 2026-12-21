"""rbx_retarget.py - put free humanoid animations (Mixamo, Unreal-mannequin style
rigs such as many CC0 packs, and most game rigs via --map) onto the R15 rig
made by rbx_animate.py, ready for `benchmark`, `polish`, `preview` and `export`.

Run with Blender 4.2+ (tested on 5.3):
  blender -b -P rbx_retarget.py -- --rig rig.blend --source Running.fbx --out run.blend
  blender -b -P rbx_retarget.py -- --rig rig.blend --source UAL1.glb \
          --actions "Idle_Loop,Sprint_Loop,Punch_Jab" --in-place --out ual.blend
  blender -b -P rbx_retarget.py -- --rig rig.blend --source a.fbx --list   # show bone map + actions

How it works (no add-ons needed):
  1. Finds the 15 R15 joints in the source skeleton by name (Mixamo
     "mixamorig:LeftForeArm", UE "lowerarm_l", "DEF-forearm.L", ...). Run --list
     first on an unfamiliar rig.
     Override any with --map "LeftLowerArm=MyRig_ElbowL,...".
  2. Rest alignment: poses the R15 rig into the source's rest pose by aiming
     each bone the way the source bone points (T-pose, A-pose, arms down: all fine).
  3. For every frame, copies each joint's rotation relative to its parent, from
     the aligned rest, so twist and bends land on the right axes.
  4. Hips (LowerTorso) translation is scaled by leg length. --in-place removes
     horizontal travel (Roblox moves the character; the clip should run on the spot).
  5. Keys go on LowerTorso + limbs only. HumanoidRootPart is never keyed.

Licences: Quaternius packs are CC0. Mixamo animations may be used in your games
but not redistributed as raw files. Never commit third-party clips into this skill.
"""
import argparse
import math
import os
import re
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

R15_ORDER = [
    "LowerTorso", "UpperTorso", "Head",
    "LeftUpperArm", "LeftLowerArm", "LeftHand",
    "RightUpperArm", "RightLowerArm", "RightHand",
    "LeftUpperLeg", "LeftLowerLeg", "LeftFoot",
    "RightUpperLeg", "RightLowerLeg", "RightFoot",
]
R15_PARENT = {
    "LowerTorso": None, "UpperTorso": "LowerTorso", "Head": "UpperTorso",
    "LeftUpperArm": "UpperTorso", "LeftLowerArm": "LeftUpperArm", "LeftHand": "LeftLowerArm",
    "RightUpperArm": "UpperTorso", "RightLowerArm": "RightUpperArm", "RightHand": "RightLowerArm",
    "LeftUpperLeg": "LowerTorso", "LeftLowerLeg": "LeftUpperLeg", "LeftFoot": "LeftLowerLeg",
    "RightUpperLeg": "LowerTorso", "RightLowerLeg": "RightUpperLeg", "RightFoot": "RightLowerLeg",
}
# bone whose head the R15 bone points at (for aim directions)
R15_AIM = {
    "LowerTorso": "UpperTorso", "UpperTorso": "Head",
    "LeftUpperArm": "LeftLowerArm", "LeftLowerArm": "LeftHand",
    "RightUpperArm": "RightLowerArm", "RightLowerArm": "RightHand",
    "LeftUpperLeg": "LeftLowerLeg", "LeftLowerLeg": "LeftFoot",
    "RightUpperLeg": "RightLowerLeg", "RightLowerLeg": "RightFoot",
}

# Normalised (lowercase, alphanumerics only) candidate names, best first.
# {s} = side word (left/right), {c} = side letter (l/r).
CANDIDATES = {
    "LowerTorso": ["hips", "pelvis", "hip", "root_pelvis", "cog"],
    "UpperTorso": ["spine2", "chest", "spine03", "upperchest", "spine3", "spine1", "spine"],
    "Head": ["head"],
    "{S}UpperArm": ["{s}arm", "upperarm{c}", "{s}upperarm", "{c}upperarm", "arm{c}", "uparm{c}"],
    "{S}LowerArm": ["{s}forearm", "lowerarm{c}", "forearm{c}", "{s}lowerarm", "{c}forearm", "{c}lowerarm"],
    "{S}Hand": ["{s}hand", "hand{c}", "{c}hand"],
    "{S}UpperLeg": ["{s}upleg", "thigh{c}", "{s}upperleg", "upperleg{c}", "{c}thigh", "{s}thigh"],
    "{S}LowerLeg": ["{s}leg", "calf{c}", "shin{c}", "{s}lowerleg", "lowerleg{c}", "{c}calf", "{s}shin", "{s}knee"],
    "{S}Foot": ["{s}foot", "foot{c}", "{c}foot"],
}


def norm(name):
    name = name.split(":")[-1].split("|")[-1]
    name = re.sub(r"^(def|org|bip0?1|bip)[-_ ]", "", name.lower())
    return re.sub(r"[^a-z0-9]", "", name)


def auto_map(src_arm, overrides):
    names = {norm(b.name): b.name for b in src_arm.data.bones}
    out = {}
    for key, cands in CANDIDATES.items():
        sides = [("Left", "left", "l"), ("Right", "right", "r")] if "{S}" in key else [(None, None, None)]
        for S, s, c in sides:
            r15 = key.replace("{S}", S) if S else key
            for cand in cands:
                n = cand.replace("{s}", s or "").replace("{c}", c or "")
                if n in names:
                    out[r15] = names[n]
                    break
    out.update(overrides)
    return out


def bone_world(arm, name, rest=False):
    """World-space 4x4 of a bone (posed or rest)."""
    if rest:
        return arm.matrix_world @ arm.data.bones[name].matrix_local
    return arm.matrix_world @ arm.pose.bones[name].matrix


def src_aim_point(arm, r15, bmap, rest):
    """World point the source bone points at, independent of bone roll/axes."""
    nxt = R15_AIM.get(r15)
    if nxt and nxt in bmap:
        return bone_world(arm, bmap[nxt], rest).translation
    b = arm.data.bones[bmap[r15]]
    if b.children:  # hand -> middle finger, foot -> toe, head -> head top
        kids = sorted(b.children, key=lambda k: ("middle" not in k.name.lower(), "toe" not in k.name.lower()))
        return bone_world(arm, kids[0].name, rest).translation
    if rest:
        return arm.matrix_world @ b.tail_local
    return arm.matrix_world @ arm.pose.bones[b.name].tail


def rot3(m):
    return m.to_3x3().normalized()


def aim_rotation(cur_dir, want_dir):
    """Smallest rotation turning cur_dir into want_dir."""
    return cur_dir.rotation_difference(want_dir).to_matrix()


def tgt_rest_dir(rig, name):
    b = rig.data.bones[name]
    return (rig.matrix_world.to_3x3() @ (b.tail_local - b.head_local)).normalized()


def retarget_action(rig, src, action, bmap, fps_out, fps_src, in_place, step):
    src.animation_data_create()
    src.animation_data.action = action
    if hasattr(action, "slots") and len(action.slots):
        try:
            src.animation_data.action_slot = action.slots[0]
        except Exception:
            pass
    f0, f1 = (int(round(x)) for x in action.frame_range)
    scene = bpy.context.scene

    # ---- aligned rest: R15 rest re-aimed to match the source rest pose ----
    T_rest = {n: rot3(bone_world(rig, n, rest=True)) for n in R15_ORDER}
    S_rest = {n: rot3(bone_world(src, bmap[n], rest=True)) for n in R15_ORDER}
    T_al = {}
    for n in R15_ORDER:
        p = R15_PARENT[n]
        # carry parent's alignment, then aim this bone like the source
        carry = (T_al[p] @ T_rest[p].inverted()) if p else Matrix.Identity(3)
        R = carry @ T_rest[n]
        if n != "LowerTorso":
            cur = (carry @ tgt_rest_dir(rig, n)).normalized()
            s_head = bone_world(src, bmap[n], rest=True).translation
            want = src_aim_point(src, n, bmap, rest=True) - s_head
            if want.length > 1e-6:
                R = aim_rotation(cur, want.normalized()) @ R
        T_al[n] = R

    # hips scale: target leg length / source leg length
    def leg_len(arm, names, rest_fn):
        a, b, c = (rest_fn(arm, x).translation for x in names)
        return (a - b).length + (b - c).length
    s_leg = leg_len(src, [bmap["LeftUpperLeg"], bmap["LeftLowerLeg"], bmap["LeftFoot"]],
                    lambda a, x: bone_world(a, x, True))
    t_leg = leg_len(rig, ["LeftUpperLeg", "LeftLowerLeg", "LeftFoot"], lambda a, x: bone_world(a, x, True))
    scale = t_leg / max(s_leg, 1e-6)
    s_hip_rest = bone_world(src, bmap["LowerTorso"], True).translation

    act = bpy.data.actions.new(action.name.split("|")[-1][:60])
    act.use_fake_user = True
    rig.animation_data_create()
    rig.animation_data.action = act
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
    rig_inv = rig.matrix_world.inverted()

    first_pose = None
    last_pose = None
    frames = list(range(f0, f1 + 1, step))
    if frames[-1] != f1:
        frames.append(f1)
    for f in frames:
        scene.frame_set(f)
        S = {n: rot3(bone_world(src, bmap[n])) for n in R15_ORDER}
        W = {}
        for n in R15_ORDER:
            p = R15_PARENT[n]
            if p is None:
                Q = S[n] @ S_rest[n].inverted()          # world change since rest
                W[n] = Q @ T_al[n]
            else:
                rel_s0 = S_rest[p].inverted() @ S_rest[n]
                rel_s = S[p].inverted() @ S[n]
                dL = rel_s0.inverted() @ rel_s              # in source child rest axes
                dW = S_rest[n] @ dL @ S_rest[n].inverted()  # same, in world-at-rest axes
                W[n] = W[p] @ T_al[p].inverted() @ dW @ T_al[n]
        # convert world rotations -> pose basis, parents first
        arm_space = {}
        hip = bone_world(src, bmap["LowerTorso"]).translation
        d = (hip - s_hip_rest) * scale
        if in_place:
            d = Vector((0, 0, d.z))
        for n in R15_ORDER:
            bone = rig.data.bones[n]
            M = (rig_inv.to_3x3() @ W[n]).to_4x4()
            rest_local = bone.matrix_local
            if n == "LowerTorso":
                M.translation = rest_local.translation + rig_inv.to_3x3() @ d
            else:
                par = bone.parent
                # head follows the parent's pose (no stretching)
                M.translation = (arm_space[par.name] @ (par.matrix_local.inverted() @ rest_local)).translation \
                    if par.name in arm_space else rest_local.translation
            arm_space[n] = M
        for n in R15_ORDER:
            bone = rig.data.bones[n]
            par = bone.parent
            if par is not None and par.name in arm_space:
                parent_pose = arm_space[par.name]
            elif par is not None:
                parent_pose = par.matrix_local  # HumanoidRootPart stays at rest
            else:
                parent_pose = Matrix.Identity(4)
            rest_rel = (par.matrix_local.inverted() @ bone.matrix_local) if par else bone.matrix_local
            basis = (parent_pose @ rest_rel).inverted() @ arm_space[n]
            pb = rig.pose.bones[n]
            loc, q, _ = basis.decompose()
            if pb.rotation_quaternion.dot(q) < 0:   # keep quaternions continuous
                q.negate()
            pb.rotation_quaternion = q
            pb.location = loc if n == "LowerTorso" else Vector()
            fr = (f - f0) * fps_out / fps_src
            pb.keyframe_insert("rotation_quaternion", frame=fr, group=n)
            if n == "LowerTorso":
                pb.keyframe_insert("location", frame=fr, group=n)
        pose = [tuple(round(v, 3) for v in rig.pose.bones[n].rotation_quaternion) for n in R15_ORDER]
        first_pose = first_pose or pose
        last_pose = pose

    n_frames = max(1, round((f1 - f0) * fps_out / fps_src))
    cyclic = first_pose is not None and all(
        sum((a - b) ** 2 for a, b in zip(p, q)) < 0.004 for p, q in zip(first_pose, last_pose))
    act["rbx_cyclic"] = bool(cyclic)
    act["rbx_frames"] = int(n_frames)
    act["rbx_source"] = action.name
    act.frame_range = (0, n_frames)
    return act


def import_source(path):
    before = set(bpy.data.objects)
    acts_before = set(bpy.data.actions)
    ext = os.path.splitext(path)[1].lower()
    if ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path, ignore_leaf_bones=False, automatic_bone_orientation=False)
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".blend":
        with bpy.data.libraries.load(path) as (src, dst):
            dst.objects = list(src.objects)
            dst.actions = list(src.actions)
        for o in dst.objects:
            if o is not None:
                bpy.context.scene.collection.objects.link(o)
    else:
        raise SystemExit(f"unsupported source: {ext}")
    new = [o for o in bpy.data.objects if o not in before]
    arms = [o for o in new if o.type == "ARMATURE"]
    if not arms:
        raise SystemExit("no armature found in source")
    arm = max(arms, key=lambda a: len(a.data.bones))
    acts = [a for a in bpy.data.actions if a not in acts_before]
    if not acts and arm.animation_data and arm.animation_data.action:
        acts = [arm.animation_data.action]
    return arm, acts


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    ap = argparse.ArgumentParser(description="Retarget humanoid animations onto the R15 rig")
    ap.add_argument("--rig", required=True, help="rig .blend from rbx_animate.py rig")
    ap.add_argument("--source", required=True, action="append", help=".fbx/.glb/.blend (repeatable)")
    ap.add_argument("--out", help="output .blend (default: <rig>_retargeted.blend)")
    ap.add_argument("--actions", help="comma list of source action names to keep (default all)")
    ap.add_argument("--map", default="", help="overrides: R15Bone=SourceBone,...")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--source-fps", type=float, default=None)
    ap.add_argument("--in-place", action="store_true", help="remove horizontal root travel")
    ap.add_argument("--step", type=int, default=1, help="sample every Nth source frame")
    ap.add_argument("--list", action="store_true", help="print the bone map and actions, then stop")
    a = ap.parse_args(argv)

    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.rig))
    rig = next((o for o in bpy.data.objects if o.type == "ARMATURE" and o.get("rbx_rig")), None) \
        or next(o for o in bpy.data.objects if o.type == "ARMATURE")
    rig["ik_legs"] = 0.0  # retargeted data is FK
    rig["ik_arms"] = 0.0
    overrides = dict(kv.split("=", 1) for kv in a.map.split(",") if "=" in kv)
    keep = {x.strip() for x in a.actions.split(",")} if a.actions else None
    made = []
    for path in a.source:
        fps_scene = bpy.context.scene.render.fps
        src, acts = import_source(os.path.abspath(path))
        fps_src = a.source_fps or bpy.context.scene.render.fps or fps_scene
        bmap = auto_map(src, overrides)
        missing = [n for n in R15_ORDER if n not in bmap]
        print(f"[retarget] {os.path.basename(path)}: armature '{src.name}', {len(acts)} action(s), {fps_src} fps")
        for n in R15_ORDER:
            print(f"   {n:14s} <- {bmap.get(n, '??? (missing)')}")
        if a.list:
            for act in acts:
                print(f"   action: {act.name}  frames {tuple(int(x) for x in act.frame_range)}")
            continue
        if missing:
            raise SystemExit(f"[retarget] could not find {missing}; pass --map R15Bone=SourceBone")
        for act in acts:
            short = act.name.split("|")[-1]
            if keep and short not in keep and act.name not in keep:
                continue
            new = retarget_action(rig, src, act, bmap, a.fps, fps_src, a.in_place, a.step)
            made.append(new.name)
            print(f"[retarget] {act.name} -> {new.name} ({new['rbx_frames']} f @ {a.fps}, "
                  f"{'loop' if new['rbx_cyclic'] else 'one-shot'})")
        # remove the source so the output only holds the R15 rig
        for o in [src] + list(src.children_recursive):
            bpy.data.objects.remove(o, do_unlink=True)
        for act in acts:
            bpy.data.actions.remove(act)
    if a.list:
        return
    bpy.context.scene.render.fps = a.fps
    if made:
        rig.animation_data.action = bpy.data.actions[made[0]]
    out = a.out or os.path.splitext(a.rig)[0] + "_retargeted.blend"
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
    print(f"[retarget] saved {len(made)} action(s) to {out}. Next: rbx_animate.py benchmark / preview / export")


if __name__ == "__main__":
    main()
