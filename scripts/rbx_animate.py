"""
rbx_animate.py - Roblox R15 animation toolkit for Blender (4.2 LTS+, tested 5.3).

Subcommands
  rig       build an R15 animation rig: Roblox-named deform bones, blocky
            body mesh, IK legs + arms with pole targets, FK/IK switches.
            Move the body with LowerTorso (= Roblox "Root" joint); never
            animate HumanoidRootPart.
  generate  key pro-style starter animations on a rig (idle, walk, run,
            jump, attack, land) - pose-to-pose with anticipation, overlap,
            arcs and weight already in, ready to polish by hand
  polish    apply animation passes to an action: overlap, ease, cycle,
            retime, hitstop
  validate  check a rig/animation against Roblox's import rules
  benchmark score actions against pro timing ranges (anticipation, strike,
            recovery, snap, exaggeration) measured from real animation packs
  export    one Roblox-ready FBX per action (deform bones only, sampled
            with IK/constraints, Roblox export settings) + markers.json
  preview   render a quick QA video of an action

Run:
  blender -b -P rbx_animate.py -- rig --out rig.blend
  blender -b -P rbx_animate.py -- generate --blend rig.blend --anims all --out anims.blend
  blender -b -P rbx_animate.py -- polish --blend anims.blend --action Attack --hitstop 11:3
  blender -b -P rbx_animate.py -- validate --blend anims.blend
  blender -b -P rbx_animate.py -- export --blend anims.blend --out ./fbx
  blender -b -P rbx_animate.py -- preview --blend anims.blend --action Walk --out walk.mp4

Import in Studio: Avatar tab > Animation Editor > select your R15 rig >
... > Import > From FBX Animation > Rig Type R15 (Rig Scale if sizes differ).
"""

import argparse
import json
import math
import os
import subprocess
import sys

import bpy
from mathutils import Matrix, Vector

STUD = 0.28  # metres per stud (Roblox's import convention)

# --------------------------------------------------------------------------- #
# R15 definition. Positions in studs, Blender axes (Z up, character faces -Y,
# character's left = +X). Bone names match R15 part names so Studio's FBX
# importer maps them to the Motor6Ds.
# --------------------------------------------------------------------------- #

R15_BONES = [
    # name,            parent,             head,                 tail
    ("Root",            None,               (0, 0, 0),            (0, 0, 0.6)),
    ("HumanoidRootPart", "Root",            (0, 0, 2.2),          (0, 0, 3.2)),
    ("LowerTorso",      "HumanoidRootPart", (0, 0, 2.2),          (0, 0, 2.45)),
    ("UpperTorso",      "LowerTorso",       (0, 0, 2.45),         (0, 0, 4.0)),
    ("Head",            "UpperTorso",       (0, 0, 4.0),          (0, 0, 5.2)),
    ("LeftUpperArm",    "UpperTorso",       (1.5, 0, 3.85),       (1.5, 0.04, 2.9)),
    ("LeftLowerArm",    "LeftUpperArm",     (1.5, 0.04, 2.9),     (1.5, 0, 1.95)),
    ("LeftHand",        "LeftLowerArm",     (1.5, 0, 1.95),       (1.5, 0, 1.6)),
    ("RightUpperArm",   "UpperTorso",       (-1.5, 0, 3.85),      (-1.5, 0.04, 2.9)),
    ("RightLowerArm",   "RightUpperArm",    (-1.5, 0.04, 2.9),    (-1.5, 0, 1.95)),
    ("RightHand",       "RightLowerArm",    (-1.5, 0, 1.95),      (-1.5, 0, 1.6)),
    ("LeftUpperLeg",    "LowerTorso",       (0.5, 0, 2.0),        (0.5, -0.05, 1.05)),
    ("LeftLowerLeg",    "LeftUpperLeg",     (0.5, -0.05, 1.05),   (0.5, 0, 0.3)),
    ("LeftFoot",        "LeftLowerLeg",     (0.5, 0, 0.3),        (0.5, -0.55, 0.08)),
    ("RightUpperLeg",   "LowerTorso",       (-0.5, 0, 2.0),       (-0.5, -0.05, 1.05)),
    ("RightLowerLeg",   "RightUpperLeg",    (-0.5, -0.05, 1.05),  (-0.5, 0, 0.3)),
    ("RightFoot",       "RightLowerLeg",    (-0.5, 0, 0.3),       (-0.5, -0.55, 0.08)),
]
R15_NAMES = [b[0] for b in R15_BONES]

# Block sizes (studs) for the preview body: centre offset along the bone + size.
R15_BLOCKS = {
    "LowerTorso":   ((0, 0, 2.2),   (2.0, 1.0, 0.45)),
    "UpperTorso":   ((0, 0, 3.22),  (2.0, 1.0, 1.55)),
    "Head":         ((0, 0, 4.6),   (1.2, 1.2, 1.2)),
    "LeftUpperArm": ((1.5, 0, 3.4), (1.0, 1.0, 1.0)),
    "LeftLowerArm": ((1.5, 0, 2.42), (0.9, 0.9, 0.95)),
    "LeftHand":     ((1.5, 0, 1.78), (0.85, 0.85, 0.35)),
    "RightUpperArm": ((-1.5, 0, 3.4), (1.0, 1.0, 1.0)),
    "RightLowerArm": ((-1.5, 0, 2.42), (0.9, 0.9, 0.95)),
    "RightHand":    ((-1.5, 0, 1.78), (0.85, 0.85, 0.35)),
    "LeftUpperLeg": ((0.5, 0, 1.52), (0.98, 1.0, 0.95)),
    "LeftLowerLeg": ((0.5, 0, 0.68), (0.92, 0.95, 0.75)),
    "LeftFoot":     ((0.5, -0.05, 0.15), (0.95, 1.1, 0.3)),
    "RightUpperLeg": ((-0.5, 0, 1.52), (0.98, 1.0, 0.95)),
    "RightLowerLeg": ((-0.5, 0, 0.68), (0.92, 0.95, 0.75)),
    "RightFoot":    ((-0.5, -0.05, 0.15), (0.95, 1.1, 0.3)),
}

SIDES = ("Left", "Right")


def log(msg):
    print(f"[rbx-anim] {msg}", flush=True)


def S(v, scale):
    return Vector(v) * scale


def get_rig():
    rigs = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if not rigs:
        raise SystemExit("No armature in this file.")
    return next((o for o in rigs if o.get("rbx_rig")), rigs[0])


def activate(obj, mode="OBJECT"):
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for o in bpy.context.scene.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if mode != "OBJECT":
        bpy.ops.object.mode_set(mode=mode)


# --------------------------------------------------------------------------- #
# rig
# --------------------------------------------------------------------------- #

def build_rig(scale):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    arm_data = bpy.data.armatures.new("R15")
    arm_data.display_type = "OCTAHEDRAL"
    rig = bpy.data.objects.new("R15_Rig", arm_data)
    rig["rbx_rig"] = "R15"
    rig["stud"] = scale
    scene.collection.objects.link(rig)
    rig.show_in_front = True
    activate(rig, "EDIT")
    eb = arm_data.edit_bones

    for name, parent, head, tail in R15_BONES:
        b = eb.new(name)
        b.head, b.tail = S(head, scale), S(tail, scale)
        b.roll = 0.0
        b.use_deform = name not in ("Root", "HumanoidRootPart")
        if parent:
            b.parent = eb[parent]
            b.use_connect = False

    # --- control bones (non-deform, never exported) ---
    def ctrl(name, head, tail, parent="Root"):
        b = eb.new(name)
        b.head, b.tail = S(head, scale), S(tail, scale)
        b.use_deform = False
        b.parent = eb[parent]
        return b

    for side, x in (("Left", 0.5), ("Right", -0.5)):
        ctrl(f"IK_{side}Foot", (x, 0, 0.3), (x, -0.55, 0.08))
        ctrl(f"Pole_{side}Knee", (x, -2.5, 1.05), (x, -2.5, 1.35))
    for side, x in (("Left", 1.5), ("Right", -1.5)):
        ctrl(f"IK_{side}Hand", (x, 0, 1.95), (x, 0, 1.6), parent="LowerTorso")
        ctrl(f"Pole_{side}Elbow", (x, 2.5, 2.9), (x, 2.5, 3.2), parent="LowerTorso")

    bpy.ops.object.mode_set(mode="POSE")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"

    # FK/IK switches as custom properties driving constraint influence.
    rig["ik_legs"] = 1.0
    rig["ik_arms"] = 0.0
    for key in ("ik_legs", "ik_arms"):
        ui = rig.id_properties_ui(key)
        ui.update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0)

    def drive(con, prop):
        fc = con.driver_add("influence")
        d = fc.driver
        d.type = "AVERAGE"
        var = d.variables.new()
        var.name = "v"
        var.targets[0].id = rig
        var.targets[0].data_path = f'["{prop}"]'

    pbs = rig.pose.bones
    for side in SIDES:
        ik = pbs[f"{side}LowerLeg"].constraints.new("IK")
        ik.name = "IK"
        ik.target, ik.subtarget = rig, f"IK_{side}Foot"
        ik.pole_target, ik.pole_subtarget = rig, f"Pole_{side}Knee"
        ik.chain_count = 2
        drive(ik, "ik_legs")
        cr = pbs[f"{side}Foot"].constraints.new("COPY_ROTATION")
        cr.name = "IK_Rot"
        cr.target, cr.subtarget = rig, f"IK_{side}Foot"
        drive(cr, "ik_legs")

        ik = pbs[f"{side}LowerArm"].constraints.new("IK")
        ik.name = "IK"
        ik.target, ik.subtarget = rig, f"IK_{side}Hand"
        ik.pole_target, ik.pole_subtarget = rig, f"Pole_{side}Elbow"
        ik.chain_count = 2
        drive(ik, "ik_arms")
        cr = pbs[f"{side}Hand"].constraints.new("COPY_ROTATION")
        cr.name = "IK_Rot"
        cr.target, cr.subtarget = rig, f"IK_{side}Hand"
        drive(cr, "ik_arms")

    calibrate_poles(rig)
    bpy.ops.object.mode_set(mode="OBJECT")

    build_body(rig, scale)
    setup_bone_collections(rig)
    return rig


def calibrate_poles(rig):
    """Find the pole angle that keeps each IK chain in its rest pose."""
    rig["ik_arms"] = 1.0
    bpy.context.view_layer.update()
    for side in SIDES:
        for bone in (f"{side}LowerLeg", f"{side}LowerArm"):
            pb = rig.pose.bones[bone]
            ik = pb.constraints["IK"]
            rest = (rig.matrix_world @ rig.data.bones[bone].head_local).copy()
            best, best_err = 0.0, 1e9
            for deg in range(-180, 181, 5):
                ik.pole_angle = math.radians(deg)
                bpy.context.view_layer.update()
                upper = rig.pose.bones[pb.parent.name]
                err = (rig.matrix_world @ upper.tail - rest).length
                err += (rig.matrix_world @ pb.head - rest).length
                if err < best_err:
                    best, best_err = deg, err
            ik.pole_angle = math.radians(best)
    rig["ik_arms"] = 0.0
    bpy.context.view_layer.update()


def build_body(rig, scale):
    """One skinned mesh, each block weighted 100% to its bone (1 influence)."""
    import bmesh
    me = bpy.data.meshes.new("R15_Body")
    body = bpy.data.objects.new("R15_Body", me)
    bpy.context.scene.collection.objects.link(body)
    bm = bmesh.new()
    groups = {}
    for bone, (centre, size) in R15_BLOCKS.items():
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res["verts"]
        bmesh.ops.scale(bm, vec=Vector(size) * scale, verts=verts)
        bmesh.ops.translate(bm, vec=S(centre, scale), verts=verts)
        groups[bone] = [v for v in verts]
    bm.verts.index_update()
    idx = {bone: [v.index for v in vs] for bone, vs in groups.items()}
    bm.to_mesh(me)
    bm.free()
    for bone, ids in idx.items():
        vg = body.vertex_groups.new(name=bone)
        vg.add(ids, 1.0, "REPLACE")
    mod = body.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    body.parent = rig
    mat = bpy.data.materials.new("RobloxPlastic")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.95, 0.75, 0.2, 1)
    bsdf.inputs["Roughness"].default_value = 0.45
    me.materials.append(mat)
    return body


def setup_bone_collections(rig):
    arm = rig.data
    if not hasattr(arm, "collections"):
        return
    deform = arm.collections.new("Deform (exported)")
    ctrls = arm.collections.new("Controls")
    for b in arm.bones:
        (deform if b.use_deform else ctrls).assign(b)
    for b in ("HumanoidRootPart", "Root"):
        ctrls.assign(arm.bones[b])


# --------------------------------------------------------------------------- #
# keying helpers
# --------------------------------------------------------------------------- #

class Keyer:
    """Pose-to-pose keying in studs/degrees, relative to rest."""

    def __init__(self, rig, action_name, frames, cyclic):
        self.rig = rig
        self.s = rig.get("stud", STUD)
        if rig.animation_data is None:
            rig.animation_data_create()
        act = bpy.data.actions.new(action_name)
        act.use_fake_user = True
        act["rbx_cyclic"] = bool(cyclic)
        act["rbx_frames"] = int(frames)
        rig.animation_data.action = act
        self.action = act
        self.frames = frames
        self.cyclic = cyclic
        for pb in rig.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (0, 0, 0)

    def loc(self, bone, frame, x=0.0, y=0.0, z=0.0, world=True):
        """Offset in studs. For IK/root bones world axes are used."""
        pb = self.rig.pose.bones[bone]
        v = Vector((x, y, z)) * self.s
        if world:
            # convert a world-space offset to the bone's local axes
            rest = self.rig.data.bones[bone].matrix_local.to_3x3()
            v = rest.inverted() @ v
        pb.location = v
        pb.keyframe_insert("location", frame=frame, group=bone)

    def rot(self, bone, frame, x=0.0, y=0.0, z=0.0):
        """Euler degrees around the bone's own axes
        (X = bend forward/back, Y = twist, Z = side)."""
        pb = self.rig.pose.bones[bone]
        pb.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))
        pb.keyframe_insert("rotation_euler", frame=frame, group=bone)

    def _close_loop(self, fc):
        """Seamless loop: make sure keys exist at 0 and n with equal values,
        wrapping keys that fell outside the range back inside."""
        n = self.frames
        pts = [(kp.co.x, kp.co.y) for kp in fc.keyframe_points]
        wrapped = {}
        for x, y in pts:
            wrapped[x % n if x != n else n] = y
        if 0 in wrapped and n not in wrapped:
            wrapped[n] = wrapped[0]
        elif n in wrapped and 0 not in wrapped:
            wrapped[0] = wrapped[n]
        elif 0 not in wrapped:
            inner = sorted(k for k in wrapped if 0 < k < n)
            a, b = inner[-1], inner[0]
            t = (n - a) / ((b + n) - a)
            v = wrapped[a] + (wrapped[b] - wrapped[a]) * t
            wrapped[0] = wrapped[n] = v
        else:
            wrapped[n] = wrapped[0]
        while fc.keyframe_points:
            fc.keyframe_points.remove(fc.keyframe_points[0])
        for x in sorted(wrapped):
            fc.keyframe_points.insert(x, wrapped[x])

    def finish(self):
        fcurves = action_fcurves(self.action)
        if self.cyclic:
            for fc in fcurves:
                self._close_loop(fc)
        for fc in fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
            if self.cyclic:
                if not any(m.type == "CYCLES" for m in fc.modifiers):
                    fc.modifiers.new("CYCLES")
            fc.update()
        self.action.frame_range = (0, self.frames)
        if hasattr(self.action, "use_frame_range"):
            self.action.use_frame_range = True
        if self.cyclic and hasattr(self.action, "use_cyclic"):
            self.action.use_cyclic = True
        return self.action


def action_fcurves(action):
    """F-curves for Blender 4.x (action.fcurves) and 5.x layered actions."""
    if hasattr(action, "layers") and len(getattr(action, "layers", [])):
        out = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    out.extend(bag.fcurves)
        return out
    return list(action.fcurves)


def phase_keys(n, points):
    """Map phase fractions (0..1) to integer frames."""
    return [round(p * n) for p in points]


# --------------------------------------------------------------------------- #
# generators - each is pose-to-pose with the 12 principles in mind
# --------------------------------------------------------------------------- #

def gen_idle(rig, n=120):
    """Breathing idle: slow, offset rhythms so nothing moves in lockstep."""
    k = Keyer(rig, "Idle", n, cyclic=True)
    for f, t in zip(phase_keys(n, [0, .25, .5, .75, 1]), [0, 1, 0, -1, 0]):
        k.loc("LowerTorso", f, z=-0.03 * (1 - abs(t)) - 0.04)   # settle in knees
        k.rot("UpperTorso", f, x=2.0 * t - 1.0)                        # breathe
        k.rot("Head", f, x=-1.5 * t, y=1.0 * t)                        # counter + drift
    # arms trail the chest by ~10% of the cycle (overlap)
    for f, t in zip(phase_keys(n, [.1, .35, .6, .85, 1.1 - .0]), [0, 1, 0, -1, 0]):
        f = min(f, n)
        for side, sgn in (("Left", 1), ("Right", -1)):
            k.rot(f"{side}UpperArm", f, x=1.5 * t, z=sgn * (3 + 1.0 * t))
            k.rot(f"{side}LowerArm", f, x=-6 - 2 * t)
    for side in SIDES:
        k.rot(f"{side}UpperArm", 0, x=0, z=3 if side == "Left" else -3)
        k.rot(f"{side}LowerArm", 0, x=-6)
        k.loc(f"IK_{side}Foot", 0, x=0.08 if side == "Left" else -0.08)
        k.loc(f"IK_{side}Foot", n, x=0.08 if side == "Left" else -0.08)
    return k.finish()


def _locomotion(rig, name, n, stride, lift, bob, lean, arm_swing, elbow, hip_twist,
                chest_twist, crouch, run=False):
    """Shared walk/run cycle. Left contact at 0, right contact at n/2.
    Foot positions are in-place (the foot slides back while planted)."""
    k = Keyer(rig, name, n, cyclic=True)
    half = n / 2

    def foot(side, off):
        # phase points: contact, down, passing, up, (next contact)
        f = lambda p: int(round((p * n + off) % n))
        pts = []
        if run:
            # run: short ground contact (~35%), long flight
            pts = [(0.00, -stride, 0.0, 12), (0.12, -stride * 0.15, 0.0, 0),
                   (0.30, stride * 0.9, lift * 0.4, -35), (0.55, stride * 0.4, lift, 50),
                   (0.80, -stride * 0.8, lift * 0.6, 15)]
        else:
            pts = [(0.00, -stride, 0.0, 15), (0.12, -stride * 0.6, 0.0, 0),
                   (0.40, stride * 0.7, 0.0, -5), (0.52, stride, lift * 0.35, -30),
                   (0.75, 0.0, lift, 20), (0.90, -stride * 0.85, lift * 0.25, 18)]
        x = 0.08 if side == "Left" else -0.08
        for p, y, z, pitch in pts:
            fr = f(p)
            k.loc(f"IK_{side}Foot", fr, x=x, y=y, z=z)
            k.rot(f"IK_{side}Foot", fr, x=pitch)

    foot("Left", 0)
    foot("Right", half)

    # body: two bounces per cycle; lowest just after each contact (weight)
    for step in (0, half):
        for p, dz in ((0.0, -bob * 0.3), (0.10, -bob), (0.25, bob * 0.6 if not run else bob),
                      (0.40, bob * 0.2)):
            fr = int(round(step + p * n))
            if fr <= n:
                k.loc("LowerTorso", fr, z=dz - crouch, y=-0.03 * lean)
    k.loc("LowerTorso", n, z=-bob * 0.3 - crouch, y=-0.03 * lean)

    # hips twist with the forward leg, chest counter-twists, arms oppose legs
    for fr, t in ((0, 1), (int(half), -1), (n, 1)):
        k.rot("LowerTorso", fr, y=hip_twist * t, z=2.0 * t)
        k.rot("UpperTorso", fr, x=lean, y=-chest_twist * t)
        k.rot("Head", fr, x=-lean * 0.6, y=chest_twist * 0.6 * t)
    # passing positions: torso upright-ish
    for fr in (int(n * 0.25), int(n * 0.75)):
        k.rot("LowerTorso", fr, y=0, z=0)
        k.rot("UpperTorso", fr, x=lean + 1.5, y=0)
        k.rot("Head", fr, x=-lean * 0.6 - 1.0, y=0)

    # arms: swing opposite to the leg; lower arm + hand drag 2-3 frames behind
    lag = max(1, round(n * 0.08))
    for side, sgn in (("Left", 1), ("Right", -1)):
        out = 4 if side == "Left" else -4
        for fr, t in ((0, sgn), (int(half), -sgn), (n, sgn)):
            k.rot(f"{side}UpperArm", fr, x=arm_swing * t, z=out)
        for fr, t in ((int(n * .25), 0), (int(n * .75), 0)):
            k.rot(f"{side}UpperArm", fr, x=arm_swing * t * 0.1, z=out * 1.2)
        for fr, t in ((lag, sgn), (int(half) + lag, -sgn)):
            k.rot(f"{side}LowerArm", fr, x=-(elbow + 8 * max(t, 0)))
            k.rot(f"{side}Hand", min(fr + 1, n), x=-4 * t)
        k.rot(f"{side}LowerArm", 0, x=-(elbow + 8 * max(sgn, 0) * 0.7))
        k.rot(f"{side}LowerArm", n, x=-(elbow + 8 * max(sgn, 0) * 0.7))
    return k.finish()


def gen_walk(rig, n=30):
    return _locomotion(rig, "Walk", n, stride=0.75, lift=0.45, bob=0.12, lean=3,
                       arm_swing=24, elbow=14, hip_twist=8, chest_twist=6, crouch=0.2)


def gen_run(rig, n=16):
    return _locomotion(rig, "Run", n, stride=1.1, lift=1.1, bob=0.26, lean=14,
                       arm_swing=60, elbow=85, hip_twist=12, chest_twist=10, crouch=0.32,
                       run=True)


def gen_jump(rig, n=40):
    """Anticipation -> launch (stretch) -> apex hang -> fall -> land (squash)
    -> recover. Feet stay planted during the crouch so IK does the knees."""
    k = Keyer(rig, "Jump", n, cyclic=False)
    root = [(0, 0, 0), (6, -0.55, 6), (9, 0.35, -6), (12, 1.6, -2), (18, 2.3, 4),
            (22, 2.35, 4), (28, 0.6, 2), (31, -0.6, 10), (34, -0.45, 6), (40, 0, 0)]
    for f, z, pitch in root:
        k.loc("LowerTorso", f, z=z)
        k.rot("UpperTorso", f, x=pitch)
        k.rot("Head", f, x=-pitch * 0.7)
    for side, x in (("Left", 0.08), ("Right", -0.08)):
        # knees tuck at the apex (feet rise faster than hips), extend for landing
        feet = [(0, 0, 0), (6, 0, 0), (9, 0, 0), (12, 1.4, -25), (18, 2.9, -10),
                (22, 2.9, -5), (27, 1.1, 15), (31, 0, 0), (40, 0, 0)]
        for f, z, pitch in feet:
            k.loc(f"IK_{side}Foot", f, x=x, z=z)
            k.rot(f"IK_{side}Foot", f, x=pitch)
    # arms: swing back on crouch, throw up on launch, overlap down on land
    for side, sgn in (("Left", 1), ("Right", -1)):
        for f, sh, el in ((0, 0, -6), (6, 35, -20), (10, -120, -10), (13, -150, -5),
                          (20, -110, -25), (29, -40, -30), (33, 20, -35), (40, 0, -6)):
            k.rot(f"{side}UpperArm", f, x=sh, z=sgn * 8)
            k.rot(f"{side}LowerArm", min(f + 1, n), x=el)
    return k.finish()


def gen_land(rig, n=12):
    """In-game landing: impact frame, quick squash, back to neutral fast so
    the player can keep moving (pro landing/jump clips recover in ~6-8f)."""
    k = Keyer(rig, "Land", n, cyclic=False)
    for f, z, pitch in ((0, 0.3, -4), (2, -0.8, 16), (4, -0.65, 12), (8, -0.2, 4), (12, 0, 0)):
        k.loc("LowerTorso", f, z=z)
        k.rot("UpperTorso", f, x=pitch)
        k.rot("Head", min(f + 1, n), x=-pitch * 0.8)
    for side, sgn in (("Left", 1), ("Right", -1)):
        k.loc(f"IK_{side}Foot", 0, x=sgn * 0.2)
        k.loc(f"IK_{side}Foot", n, x=sgn * 0.1)
        for f, sh, side_out in ((0, -90, 30), (2, 20, 35), (5, 10, 15), (12, 0, 4)):
            k.rot(f"{side}UpperArm", f, x=sh, z=sgn * side_out)
            k.rot(f"{side}LowerArm", min(f + 1, n), x=-22)
    return k.finish()


def gen_attack(rig, n=28):
    """Right-hand overhead slash, timed to the median of 140 pro attack clips:
    wind-up 12f (anticipation) -> strike 3f -> contact hold 2f (hit-stop)
    -> follow-through -> settle by ~28f (about 0.93 s)."""
    k = Keyer(rig, "Attack", n, cyclic=False)
    poses = {
        #       torsoTwist torsoPitch  shoulderX shoulderZ  elbow  root_z lean_y
        0:  (0, 0, 0, -4, -8, -0.05, 0),
        6:  (-18, -5, -110, -20, -45, -0.15, 0.15),   # coil starts (slow out)
        12: (-30, -9, -165, -25, -62, -0.28, 0.28),   # wind-up extreme
        15: (34, 18, 45, -10, -8, -0.47, -0.47),      # strike: whip through in 3f
        17: (35, 19, 48, -9, -8, -0.48, -0.48),       # hit-stop / contact hold
        22: (20, 12, 30, -14, -25, -0.3, -0.3),       # follow-through
        28: (0, 0, 0, -4, -8, -0.05, 0),              # settle
    }
    for f, (tw, pitch, shx, shz, el, rz, ly) in poses.items():
        k.rot("UpperTorso", f, x=pitch, y=tw)
        k.rot("LowerTorso", f, y=tw * 0.35)
        k.rot("Head", f, x=-pitch * 0.5, y=-tw * 0.4)
        k.loc("LowerTorso", f, z=rz, y=ly)
        k.rot("RightUpperArm", f, x=shx, z=shz)
        k.rot("RightLowerArm", min(f + (1 if f else 0), n), x=el)
        k.rot("RightHand", min(f + (2 if f else 0), n), x=el * 0.3)
        k.rot("LeftUpperArm", f, x=-shx * 0.25, z=10 + abs(tw) * 0.3)
        k.rot("LeftLowerArm", min(f + 1, n), x=-15)
    for f, ly, ry in ((0, 0, 0), (12, 0.3, 0), (15, -0.6, 0.2), (28, 0, 0)):
        k.loc("IK_LeftFoot", f, x=0.12, y=ly)
        k.loc("IK_RightFoot", f, x=-0.12, y=ry)
    act = k.finish()
    for fc in action_fcurves(act):
        for kp in fc.keyframe_points:
            if int(kp.co.x) == 12:
                kp.interpolation = "LINEAR"     # fast, straight into the strike
    return act


def gen_hit(rig, n=15):
    """Hit reaction from the front: no anticipation (you don't see it coming),
    snap back in 2-3f, then a slower recovery (pro median 0.5 s)."""
    k = Keyer(rig, "Hit", n, cyclic=False)
    for f, pitch, head, rz, ly in ((0, 0, 0, 0, 0), (3, -24, -18, -0.15, 0.45),
                                   (6, -18, -10, -0.2, 0.35), (15, 0, 0, 0, 0)):
        k.rot("UpperTorso", f, x=pitch, y=pitch * 0.25)
        k.rot("Head", min(f + 1, n), x=head)
        k.loc("LowerTorso", f, z=rz, y=ly)
    for side, sgn in (("Left", 1), ("Right", -1)):
        for f, sh, out, el in ((0, 0, 4, -6), (3, -70, 45, -40), (7, -30, 22, -28), (15, 0, 4, -6)):
            k.rot(f"{side}UpperArm", f, x=sh, z=sgn * out)
            k.rot(f"{side}LowerArm", min(f + 1, n), x=el)
        k.loc(f"IK_{side}Foot", 0, x=sgn * 0.08)
        k.loc(f"IK_{side}Foot", n, x=sgn * 0.08)
    act = k.finish()
    for fc in action_fcurves(act):
        for kp in fc.keyframe_points:
            if int(kp.co.x) == 0:
                kp.interpolation = "LINEAR"
    return act


def gen_jumpstart(rig, n=9):
    """In-game jump takeoff only (Humanoid plays Fall next). Pro jump clips
    are about 0.28 s: a quick dip, then extend."""
    k = Keyer(rig, "JumpStart", n, cyclic=False)
    for f, z, pitch in ((0, -0.35, 8), (3, 0.25, -6), (9, 0.6, -3)):
        k.loc("LowerTorso", f, z=z)
        k.rot("UpperTorso", f, x=pitch)
    for side, sgn in (("Left", 1), ("Right", -1)):
        for f, z, pitch in ((0, 0, 0), (4, 0.5, -20), (9, 1.0, -10)):
            k.loc(f"IK_{side}Foot", f, x=sgn * 0.08, z=z)
            k.rot(f"IK_{side}Foot", f, x=pitch)
        for f, sh in ((0, 25), (4, -120), (9, -140)):
            k.rot(f"{side}UpperArm", f, x=sh, z=sgn * 10)
            k.rot(f"{side}LowerArm", min(f + 1, n), x=-12)
    return k.finish()


def gen_fall(rig, n=24):
    """Falling loop: legs tucked a little, arms up and drifting out of sync."""
    k = Keyer(rig, "Fall", n, cyclic=True)
    for f, t in ((0, 0), (6, 1), (12, 0), (18, -1), (24, 0)):
        k.rot("UpperTorso", f, x=-4 + 2 * t)
        k.rot("Head", f, x=3 - 2 * t)
    for side, sgn, ph in (("Left", 1, 0), ("Right", -1, 4)):
        for f, t in ((0, 0), (6, 1), (12, 0), (18, -1), (24, 0)):
            fr = (f + ph) % n
            k.rot(f"{side}UpperArm", fr, x=-130 + 12 * t, z=sgn * (35 + 8 * t))
            k.rot(f"{side}LowerArm", fr, x=-20 - 8 * t)
            k.loc(f"IK_{side}Foot", fr, x=sgn * 0.1, z=0.55 + 0.12 * t, y=-0.2 * t * sgn)
        k.loc("LowerTorso", 0, z=0.3)
        k.loc("LowerTorso", n, z=0.3)
    return k.finish()


GENERATORS = {"idle": gen_idle, "walk": gen_walk, "run": gen_run,
              "jump": gen_jump, "jumpstart": gen_jumpstart, "fall": gen_fall,
              "land": gen_land, "attack": gen_attack, "hit": gen_hit}


# --------------------------------------------------------------------------- #
# polish passes
# --------------------------------------------------------------------------- #

CHAINS = {
    "arms": ["UpperArm", "LowerArm", "Hand"],
    "spine": ["LowerTorso", "UpperTorso", "Head"],
}


def bone_of(fc):
    p = fc.data_path
    return p.split('"')[1] if p.startswith("pose.bones[") else None


def polish_overlap(action, frames_per_link=1.5, rotation_only=True):
    """Delay each child in a chain a little more than its parent -
    follow-through and overlapping action, the #1 'pro' tell."""
    delays = {}
    for side in SIDES:
        for i, part in enumerate(CHAINS["arms"]):
            delays[side + part] = i * frames_per_link
    for i, b in enumerate(CHAINS["spine"]):
        delays[b] = i * frames_per_link * 0.7
    cyclic = action.get("rbx_cyclic", False)
    n = action.get("rbx_frames", int(action.frame_range[1]))
    for fc in action_fcurves(action):
        b = bone_of(fc)
        if b not in delays or delays[b] == 0:
            continue
        if rotation_only and "rotation" not in fc.data_path:
            continue
        d = delays[b]
        for kp in fc.keyframe_points:
            kp.co.x += d
            kp.handle_left.x += d
            kp.handle_right.x += d
        fc.update()
    if not cyclic:
        extra = math.ceil(max(delays.values()))
        action["rbx_frames"] = n + extra
        action.frame_range = (0, n + extra)
    log(f"overlap: delayed chain children by {frames_per_link} frames per link")


def polish_ease(action, mode="AUTO_CLAMPED"):
    for fc in action_fcurves(action):
        for kp in fc.keyframe_points:
            if kp.interpolation != "LINEAR":
                kp.interpolation = "BEZIER"
                kp.handle_left_type = kp.handle_right_type = mode
        fc.update()


def polish_cycle(action):
    """Copy first key values to the last frame and add Cycles modifiers."""
    n = action.get("rbx_frames", int(action.frame_range[1]))
    for fc in action_fcurves(action):
        if not fc.keyframe_points:
            continue
        first = fc.keyframe_points[0].co.y
        fc.keyframe_points.insert(n, first)
        if not any(m.type == "CYCLES" for m in fc.modifiers):
            fc.modifiers.new("CYCLES")
        fc.update()
    action["rbx_cyclic"] = True


def polish_retime(action, factor):
    for fc in action_fcurves(action):
        for kp in fc.keyframe_points:
            kp.co.x *= factor
            kp.handle_left.x *= factor
            kp.handle_right.x *= factor
        fc.update()
    n = round(action.get("rbx_frames", int(action.frame_range[1])) * factor)
    action["rbx_frames"] = n
    action.frame_range = (0, n)


def polish_hitstop(action, frame, length):
    """Freeze the pose at `frame` for `length` frames (impact weight)."""
    for fc in action_fcurves(action):
        v = fc.evaluate(frame)
        for kp in fc.keyframe_points:
            if kp.co.x > frame:
                kp.co.x += length
                kp.handle_left.x += length
                kp.handle_right.x += length
        fc.keyframe_points.insert(frame, v)
        k2 = fc.keyframe_points.insert(frame + length, v)
        for kp in fc.keyframe_points:
            if frame <= kp.co.x < frame + length:
                kp.interpolation = "CONSTANT"
        fc.update()
    n = action.get("rbx_frames", int(action.frame_range[1])) + length
    action["rbx_frames"] = n
    action.frame_range = (0, n)


# --------------------------------------------------------------------------- #
# validate
# --------------------------------------------------------------------------- #

def validate(rig):
    problems, notes = [], []
    deform = [b for b in rig.data.bones if b.use_deform]
    names = {b.name for b in rig.data.bones}
    missing = [n for n in R15_NAMES if n not in names]
    if missing:
        problems.append(f"missing R15 bones: {missing} (use Rig Type 'Custom' in Studio if intentional)")
    if any(abs(s - 1) > 1e-4 for s in rig.scale) or any(abs(r) > 1e-4 for r in rig.rotation_euler):
        problems.append("armature object has unapplied rotation/scale - apply transforms")
    if rig.location.length > 1e-4:
        problems.append("armature object is not at the world origin")
    root = rig.data.bones.get("Root")
    if root and root.head_local.length > 1e-4:
        problems.append("Root bone is not at 0,0,0")
    if root and root.use_deform:
        problems.append("Root bone deforms - Roblox wants no influences on the root")
    for o in bpy.data.objects:
        if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers):
            over = sum(1 for v in o.data.vertices if sum(1 for g in v.groups if g.weight > 0) > 4)
            if over:
                problems.append(f"{o.name}: {over} verts with more than 4 bone influences")
            unbound = sum(1 for v in o.data.vertices if not v.groups)
            if unbound:
                problems.append(f"{o.name}: {unbound} verts not bound to any bone")
            tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
            if tris > 20000:
                problems.append(f"{o.name}: {tris} tris > 20,000 Roblox limit")
    acts = [a for a in bpy.data.actions]
    if not acts:
        notes.append("no actions yet")
    for a in acts:
        sc = [fc for fc in action_fcurves(a) if fc.data_path.endswith(".scale")
              and bone_of(fc) in {b.name for b in deform} and
              any(abs(kp.co.y - 1) > 1e-3 for kp in fc.keyframe_points)]
        if sc:
            notes.append(f"{a.name}: scale keys on deform bones - Roblox joints ignore scale")
        hrp = [fc for fc in action_fcurves(a) if bone_of(fc) == "HumanoidRootPart" and
               any(abs(kp.co.y - (1.0 if fc.data_path.endswith("scale") else 0.0)) > 1e-4
                   for kp in fc.keyframe_points)]
        if hrp:
            problems.append(f"{a.name}: HumanoidRootPart is animated - Roblox ignores it "
                            "(physics drives it). Move the body with LowerTorso instead")
        f0, f1 = a.frame_range
        notes.append(f"{a.name}: frames {int(f0)}-{int(f1)} "
                     f"({(f1 - f0) / bpy.context.scene.render.fps:.2f}s @ {bpy.context.scene.render.fps}fps)"
                     f"{' loop' if a.get('rbx_cyclic') else ''}")
    for p in problems:
        log(f"PROBLEM  {p}")
    for nline in notes:
        log(f"info     {nline}")
    log("validate: " + ("OK" if not problems else f"{len(problems)} problem(s)"))
    return problems


# --------------------------------------------------------------------------- #
# export
# --------------------------------------------------------------------------- #

def export_actions(rig, out, names=None, forward="Z"):
    os.makedirs(out, exist_ok=True)
    scene = bpy.context.scene
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and
              any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
    acts = [a for a in bpy.data.actions if names is None or a.name in names]
    manifest = []
    for act in acts:
        rig.animation_data.action = act
        f0, f1 = (int(x) for x in act.frame_range)
        scene.frame_start, scene.frame_end = f0, f1
        for o in scene.objects:
            o.select_set(False)
        rig.select_set(True)
        for m in meshes:
            m.select_set(True)
        bpy.context.view_layer.objects.active = rig
        path = os.path.join(out, f"{act.name}.fbx")
        bpy.ops.export_scene.fbx(
            filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"},
            apply_scale_options="FBX_SCALE_UNITS", axis_forward=forward, axis_up="Y",
            use_mesh_modifiers=False, add_leaf_bones=False, use_armature_deform_only=True,
            primary_bone_axis="Y", secondary_bone_axis="X",
            bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False, bake_anim_force_startend_keying=False,
            bake_anim_step=1.0, bake_anim_simplify_factor=0.0,
            use_custom_props=True, path_mode="COPY", embed_textures=True)
        markers = [{"name": m.name, "frame": m.frame,
                    "time": round((m.frame - f0) / scene.render.fps, 4)}
                   for m in scene.timeline_markers if f0 <= m.frame <= f1]
        manifest.append({"action": act.name, "file": os.path.basename(path),
                         "frames": [f0, f1], "fps": scene.render.fps,
                         "seconds": round((f1 - f0) / scene.render.fps, 3),
                         "looped": bool(act.get("rbx_cyclic")), "markers": markers,
                         "suggested_priority": suggest_priority(act.name)})
        log(f"exported {path}")
    with open(os.path.join(out, "animations.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    return manifest


def suggest_priority(name):
    n = name.lower()
    if any(k in n for k in ("idle", "breath")):
        return "Idle"
    if any(k in n for k in ("walk", "run", "sprint", "jump", "fall", "climb", "swim")):
        return "Movement"
    return "Action"



# --------------------------------------------------------------------------- #
# benchmark against pro animation statistics
# --------------------------------------------------------------------------- #

def benchmark(rig, stats_path, names=None):
    """Score actions against per-category pro ranges (p25-p75) produced by
    `rbx_keyframes.py analyze ... --json` (references/pro-benchmarks.json ships
    with the skill)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from rbx_keyframes import category
    with open(stats_path) as f:
        data = json.load(f)
    summ = data.get("summary", data)
    scene = bpy.context.scene
    deform = [b.name for b in rig.data.bones if b.use_deform and b.name != "HumanoidRootPart"]
    arms = [b for b in deform if "Arm" in b or "Hand" in b]
    results = []
    for act in bpy.data.actions:
        if names and act.name not in names:
            continue
        rig.animation_data.action = act
        f0, f1 = (int(x) for x in act.frame_range)
        step = scene.render.fps / 30.0
        frames = [f0 + i * step for i in range(int((f1 - f0) / step) + 1)]
        mats, rest_amp = [], {}
        for fr in frames:
            scene.frame_set(int(fr), subframe=fr - int(fr))
            mats.append({b: rig.pose.bones[b].matrix_basis.to_quaternion() for b in deform})
        speed = []
        for a, b in zip(mats, mats[1:]):
            speed.append(sum(math.degrees(a[j].rotation_difference(b[j]).angle) for j in deform) * 30)
        amp = {j: max(math.degrees(m[j].angle) for m in mats) for j in deform}
        if not speed or max(speed) == 0:
            continue
        pk = max(range(len(speed)), key=lambda i: speed[i])
        lo = hi = pk
        while lo > 0 and speed[lo - 1] >= 0.5 * speed[pk]:
            lo -= 1
        while hi < len(speed) - 1 and speed[hi + 1] >= 0.5 * speed[pk]:
            hi += 1
        m = {"seconds": (f1 - f0) / scene.render.fps,
             "anticipation_frames30": lo, "strike_frames30": hi - lo + 1,
             "recovery_frames30": (len(speed)) - (hi + 1),
             "snap_ratio": speed[pk] / (sum(speed) / len(speed)),
             "arm_rotation_deg": max(amp[j] for j in arms)}
        cat = category(act.name)
        ref = summ.get(cat)
        log(f"--- {act.name} (category: {cat}) ---")
        score, total = 0, 0
        for key, val in m.items():
            if not ref or key not in ref:
                log(f"  {key:22s} {val:7.2f}")
                continue
            r = ref[key]
            if act.get("rbx_cyclic") and key in ("anticipation_frames30", "strike_frames30",
                                                 "recovery_frames30"):
                continue   # loops have no start/end, so these don't apply
            if key == "arm_rotation_deg" and cat in ("walk", "run", "idle"):
                # pro locomotion/idle sets are weapon-heavy (arms raised) - info only
                log(f"  {key:22s} {val:7.2f}   pro {r['p25']}-{r['p75']} (weapon-heavy, info only)")
                continue
            ok = r["p25"] <= val <= r["p75"]
            total += 1
            score += ok
            hint = "" if ok else ("  <- lower than pros" if val < r["p25"] else "  <- higher than pros")
            log(f"  {key:22s} {val:7.2f}   pro {r['p25']}-{r['p75']} (median {r['median']}){hint}")
        if total:
            log(f"  within pro range: {score}/{total}")
        results.append({"action": act.name, "category": cat, **m})
    return results


# --------------------------------------------------------------------------- #
# preview
# --------------------------------------------------------------------------- #

def preview(rig, action_name, out, loops=2, size=540):
    import tempfile
    scene = bpy.context.scene
    act = bpy.data.actions[action_name]
    rig.animation_data.action = act
    f0, f1 = (int(x) for x in act.frame_range)
    cyc = act.get("rbx_cyclic", False)
    scene.frame_start, scene.frame_end = f0, (f0 + (f1 - f0) * loops) if cyc else f1
    s = rig.get("stud", STUD)

    cam = bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam"))
    scene.collection.objects.link(cam)
    cam.location = Vector((7.5, -10.5, 4.2)) * s
    cam.rotation_euler = (Vector((0, 0, 2.6)) * s - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 40
    scene.camera = cam
    sun = bpy.data.objects.new("PrevSun", bpy.data.lights.new("PrevSun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = (math.radians(45), 0, math.radians(35))
    scene.collection.objects.link(sun)
    floor_me = bpy.data.meshes.new("PrevFloor")
    floor_me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
    floor = bpy.data.objects.new("PrevFloor", floor_me)
    scene.collection.objects.link(floor)
    fm = bpy.data.materials.new("PrevFloorMat")
    fm.use_nodes = True
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.37, 0.4, 1)
    floor_me.materials.append(fm)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("W")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.5, 0.55, 0.62, 1)
    rig.hide_render = True

    scene.render.engine = "CYCLES"
    scene.cycles.samples = 6
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = size
    tmp = tempfile.mkdtemp()
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(tmp, "f_")
    bpy.ops.render.render(animation=True)
    fps = scene.render.fps
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-start_number",
                    str(scene.frame_start), "-i", os.path.join(tmp, "f_%04d.png"),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-pix_fmt", "yuv420p", out], check=True)
    log(f"preview {out}")


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    p = argparse.ArgumentParser(description="Roblox R15 animation toolkit")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("rig")
    r.add_argument("--out", required=True)
    r.add_argument("--units", choices=["meters", "studs"], default="meters",
                   help="meters: 1 stud = 0.28 m (Roblox import default); studs: 1 BU = 1 stud")

    g = sub.add_parser("generate")
    g.add_argument("--blend", required=True)
    g.add_argument("--anims", default="all", help="comma list: " + ",".join(GENERATORS) + " or all")
    g.add_argument("--out", required=True)
    g.add_argument("--speed", type=float, default=1.0, help=">1 = faster/snappier")

    po = sub.add_parser("polish")
    po.add_argument("--blend", required=True)
    po.add_argument("--action", required=True)
    po.add_argument("--out", default=None)
    po.add_argument("--overlap", type=float, default=None, help="frames of delay per chain link")
    po.add_argument("--ease", action="store_true")
    po.add_argument("--cycle", action="store_true")
    po.add_argument("--retime", type=float, default=None, help="scale timing (0.8 = 20%% faster)")
    po.add_argument("--hitstop", default=None, help="FRAME:LENGTH, e.g. 11:3")

    v = sub.add_parser("validate")
    v.add_argument("--blend", required=True)

    e = sub.add_parser("export")
    e.add_argument("--blend", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--actions", default=None, help="comma list (default: all)")
    e.add_argument("--forward", default="Z", choices=["Z", "-Z", "Y", "-Y"],
                   help="FBX forward axis. Z = this rig (faces -Y) faces Roblox's front (-Z). "
                        "Use -Z for rigs imported from Studio (they face +Y in Blender)")

    bm = sub.add_parser("benchmark")
    bm.add_argument("--blend", required=True)
    bm.add_argument("--stats", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                    "..", "references", "pro-benchmarks.json"))
    bm.add_argument("--actions", default=None)

    pv = sub.add_parser("preview")
    pv.add_argument("--blend", required=True)
    pv.add_argument("--action", required=True)
    pv.add_argument("--out", required=True)
    pv.add_argument("--size", type=int, default=540)

    a = p.parse_args(argv)

    if a.cmd == "rig":
        scale = STUD if a.units == "meters" else 1.0
        rig = build_rig(scale)
        validate(rig)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out))
        log(f"rig saved {a.out}")
        return

    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    rig = get_rig()

    if a.cmd == "generate":
        names = list(GENERATORS) if a.anims == "all" else [x.strip().lower() for x in a.anims.split(",")]
        first = None
        for nme in names:
            act = GENERATORS[nme](rig)
            first = first or act
            if a.speed != 1.0:
                polish_retime(act, 1.0 / a.speed)
            log(f"generated {act.name} ({int(act.frame_range[1])} frames)")
        rig.animation_data.action = first
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out))
        log(f"saved {a.out}")
    elif a.cmd == "polish":
        act = bpy.data.actions[a.action]
        if a.overlap is not None:
            polish_overlap(act, a.overlap)
        if a.ease:
            polish_ease(act)
        if a.cycle:
            polish_cycle(act)
        if a.retime:
            polish_retime(act, a.retime)
        if a.hitstop:
            fr, ln = (int(x) for x in a.hitstop.split(":"))
            polish_hitstop(act, fr, ln)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out or a.blend))
        log(f"polished {act.name}")
    elif a.cmd == "validate":
        validate(rig)
    elif a.cmd == "export":
        validate(rig)
        names = None if not a.actions else [x.strip() for x in a.actions.split(",")]
        export_actions(rig, os.path.abspath(a.out), names, a.forward)
    elif a.cmd == "benchmark":
        names = None if not a.actions else [x.strip() for x in a.actions.split(",")]
        benchmark(rig, a.stats, names)
    elif a.cmd == "preview":
        preview(rig, a.action, os.path.abspath(a.out), size=a.size)


if __name__ == "__main__":
    main()
