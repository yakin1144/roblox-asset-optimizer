"""
build_scene.py - the aura power-up showcase, made with the toolkit.

Takes the R15 rig from rbx_animate.py, dresses the hero (outfit, hair, glowing
eyes, sword), keys the moves with rbx_animate's Keyer (charge, burst, dash,
slash with hit-stop), builds a night arena and keys the camera shots.
rbx_fx3d.py then bakes the VFX from fx.json and rbx_cinematic.py renders.

  blender -b -P ../../scripts/rbx_animate.py -- rig --out work/rig.blend
  blender -b work/rig.blend -P build_scene.py -- --out work/scene.blend
  blender -b work/rig.blend -P build_scene.py -- --pose-test work/poses   # stills of each key pose

Timeline (30 fps): calm 1-24, charge 25-79, BURST 80, powered 80-111,
dash 112-124, slash 124-150 (contact 131, hit-stop 3f), wave hits the pillar
at 143, hero pose 150-200.
"""

import argparse
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
import rbx_animate as ra  # noqa: E402  (Keyer, action_fcurves, polish_hitstop)

S = ra.STUD
FPS = 30
END = 200
BURST = 80
DASH0, DASH1 = 116, 122
STRIKE = 128          # strike starts; contact pose at 131
CONTACT = 131
HITSTOP = 3
WAVE_HIT = 143
PILLAR_Y = -44.0      # studs, in front of the hero (hero faces -Y)
DASH_DIST = 13.0


def log(m):
    print(f"[showcase] {m}", flush=True)


def lin(hexstr):
    h = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def material(name, color, rough=0.5, metal=0.0, emit=None, strength=0.0, coat=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(color), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*lin(emit), 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


def box(bm, centre, size, rot=None):
    import bmesh
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    bmesh.ops.scale(bm, vec=Vector(size) * S, verts=vs)
    if rot:
        bmesh.ops.rotate(bm, verts=vs, cent=(0, 0, 0), matrix=rot)
    bmesh.ops.translate(bm, vec=Vector(centre) * S, verts=vs)
    return vs


def bevel_all(me, width=0.03, segments=2):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=width * S, segments=segments,
                    affect="EDGES", profile=0.6)
    bm.to_mesh(me)
    bm.free()


def parent_to_bone(ob, rig, bone):
    """Parent at the rest pose so the object keeps its world placement."""
    bpy.context.view_layer.update()
    pb = rig.pose.bones[bone]
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    pm = rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.length, 0))
    ob.matrix_parent_inverse = pm.inverted()


def new_obj(name, me, rig=None, bone=None, col=None):
    ob = bpy.data.objects.new(name, me)
    (col or bpy.context.scene.collection).objects.link(ob)
    if rig is not None:
        parent_to_bone(ob, rig, bone)
    return ob


# --------------------------------------------------------------------------- #
# hero
# --------------------------------------------------------------------------- #

PARTS = {
    "Head": ("Skin", "#e8b08a", 0.55),
    "UpperTorso": ("Jacket", "#2a3040", 0.6),
    "LowerTorso": ("Belt", "#2b2320", 0.5),
    "LeftUpperArm": ("Jacket", None, None), "RightUpperArm": ("Jacket", None, None),
    "LeftLowerArm": ("Jacket", None, None), "RightLowerArm": ("Jacket", None, None),
    "LeftHand": ("Gloves", "#15171d", 0.5), "RightHand": ("Gloves", None, None),
    "LeftUpperLeg": ("Pants", "#232a3a", 0.65), "RightUpperLeg": ("Pants", None, None),
    "LeftLowerLeg": ("Pants", None, None), "RightLowerLeg": ("Pants", None, None),
    "LeftFoot": ("Shoes", "#dfe3ea", 0.4), "RightFoot": ("Shoes", None, None),
}


def dress_hero(rig):
    import bmesh
    body = bpy.data.objects["R15_Body"]
    me = body.data
    bevel_all(me, 0.035, 2)          # bevel first: new faces must get the part colours too
    me.materials.clear()
    slots = {}
    for bone, (mname, colr, rough) in PARTS.items():
        if mname not in slots:
            c = colr or next(v[1] for v in PARTS.values() if v[0] == mname and v[1])
            r = rough or next(v[2] for v in PARTS.values() if v[0] == mname and v[2])
            me.materials.append(material("Hero_" + mname, c, r, coat=0.1))
            slots[mname] = len(me.materials) - 1
    vgroup = {}
    for vg in body.vertex_groups:
        for v in me.vertices:
            for g in v.groups:
                if g.group == vg.index and g.weight > 0.5:
                    vgroup[v.index] = vg.name
    for p in me.polygons:
        part = vgroup.get(p.vertices[0])
        if part in PARTS:
            p.material_index = slots[PARTS[part][0]]
    for p in me.polygons:
        p.use_smooth = True
    body.modifiers["Armature"].show_in_editmode = True
    if hasattr(me, "set_sharp_from_angle"):
        me.set_sharp_from_angle(angle=math.radians(40))

    # hair: blocky cap + a few chunky spikes
    bm = bmesh.new()
    box(bm, (0, 0.1, 5.08), (1.34, 1.36, 0.42))
    box(bm, (0, 0.5, 4.62), (1.34, 0.42, 1.0))
    box(bm, (0.58, 0.05, 4.82), (0.2, 1.2, 0.5))
    box(bm, (-0.58, 0.05, 4.82), (0.2, 1.2, 0.5))
    for x, y, rx, ry in ((-0.35, -0.45, -25, 18), (0.05, -0.55, -30, -6), (0.42, -0.4, -22, -22),
                         (-0.25, 0.25, 30, 12), (0.3, 0.3, 28, -15)):
        rot = (Matrix.Rotation(math.radians(rx), 3, "X") @ Matrix.Rotation(math.radians(ry), 3, "Y"))
        box(bm, (x, y, 5.35), (0.38, 0.38, 0.55), rot)
    hm = bpy.data.meshes.new("Hair")
    bm.to_mesh(hm)
    bm.free()
    bevel_all(hm, 0.04, 2)
    hm.materials.append(material("Hero_Hair", "#14151b", 0.45, coat=0.2))
    new_obj("Hair", hm, rig, "Head")

    # face: glowing eyes, angry brows, mouth
    eye_mat = material("Hero_Eyes", "#ffffff", 0.3, emit="#bff6ff", strength=2.0)
    bm = bmesh.new()
    for x in (0.25, -0.25):
        box(bm, (x, -0.605, 4.66), (0.22, 0.03, 0.12))
    em = bpy.data.meshes.new("Eyes")
    bm.to_mesh(em)
    bm.free()
    em.materials.append(eye_mat)
    new_obj("Eyes", em, rig, "Head")
    bm = bmesh.new()
    for x, ang in ((0.26, -14), (-0.26, 14)):
        box(bm, (x, -0.61, 4.84), (0.3, 0.03, 0.07), Matrix.Rotation(math.radians(ang), 3, "Y"))
    box(bm, (0, -0.61, 4.36), (0.28, 0.03, 0.05))
    fm = bpy.data.meshes.new("Brows")
    bm.to_mesh(fm)
    bm.free()
    fm.materials.append(material("Hero_Brows", "#14151b", 0.6))
    new_obj("Face", fm, rig, "Head")

    # glowing tech lines on the jacket (pulse with the power level)
    line_mat = material("Hero_Lines", "#0b0c10", 0.4, emit="#6fe3ff", strength=1.0)
    bm = bmesh.new()
    for x in (0.45, -0.45):
        box(bm, (x, -0.515, 3.25), (0.07, 0.03, 1.3))
    box(bm, (0, -0.515, 2.2), (0.36, 0.03, 0.22))
    lm = bpy.data.meshes.new("Lines")
    bm.to_mesh(lm)
    bm.free()
    lm.materials.append(line_mat)
    new_obj("TechLines", lm, rig, "UpperTorso")

    build_sword(rig)
    return body


def build_sword(rig):
    """Straight energy blade, held in the right fist, edge down, tip forward
    at rest. Local axes = world axes at rest; origin in the grip."""
    import bmesh
    grip = Vector((-1.5, 0.0, 1.78))
    bm = bmesh.new()
    m_handle = 0
    box(bm, (0, 0.12, 0), (0.17, 1.0, 0.17))                      # handle
    box(bm, (0, 0.66, 0), (0.24, 0.16, 0.24))                     # pommel
    hv = len(bm.verts)
    box(bm, (0, -0.46, 0), (0.24, 0.12, 0.78))                    # guard
    gv = len(bm.verts)
    # blade: diamond section, tip angled up like a katana point
    L0, L1, w, t = -0.52, -4.75, 0.34, 0.075
    sec = [(0, w / 2), (t / 2, 0), (0, -w / 2), (-t / 2, 0)]
    ring0 = [bm.verts.new(Vector((x, L0, z)) * S) for x, z in sec]
    ring1 = [bm.verts.new(Vector((x * 0.8, L1 + 0.35, z * 0.9)) * S) for x, z in sec]
    tip = bm.verts.new(Vector((0, L1, w * 0.3)) * S)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
        bm.faces.new((ring1[i], ring1[j], tip))
    bm.faces.new(list(reversed(ring0)))
    me = bpy.data.meshes.new("Sword")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material("Sword_Grip", "#16171c", 0.55))
    me.materials.append(material("Sword_Guard", "#3b4150", 0.3, metal=1.0))
    me.materials.append(material("Sword_Blade", "#cfd6e2", 0.18, metal=1.0, emit="#7fe8ff", strength=0.0))
    for p in me.polygons:
        vmin = min(p.vertices)
        p.material_index = 0 if vmin < hv else (1 if vmin < gv else 2)
    ob = bpy.data.objects.new("Sword", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = grip * S
    # no motion blur on the blade: a 3-frame swing would smear it into a solid
    # fan. The swipe is drawn by the SwordTrail effect instead (as in game).
    for owner in (getattr(ob, "cycles", None), ob):
        if owner is not None and hasattr(owner, "use_motion_blur"):
            owner.use_motion_blur = False
    parent_to_bone(ob, rig, "RightHand")
    return ob


# --------------------------------------------------------------------------- #
# poses
# --------------------------------------------------------------------------- #

BASE = dict(hx=0, hy=0, hz=0, hp=0, ht=0, hs=0, cp=0, ct=0, cs=0, np=0, nt=0, ns=0,
            rr=0, ro=4, rt=0, re=8, rw=0, lr=0, lo=4, lt=0, le=8, lw=0,
            lf=(0, 0, 0), rf=(0, 0, 0))

POSES = {
    # relaxed fighting stance, blade low and forward
    "calm": dict(hz=-0.18, ht=14, ct=4, cp=4, nt=-12, np=-2,
                 rr=14, ro=14, re=28, rw=18, lr=26, lo=10, le=52,
                 lf=(0.3, -0.45, 0), rf=(-0.32, 0.55, 0)),
    # crouched, arms crossed in front, head down: gathering power
    "charge": dict(hz=-0.95, hp=6, cp=20, np=18, ns=0,
                   rr=8, ro=32, rt=0, re=82, rw=-40, lr=8, lo=32, le=86, lw=10,
                   lf=(0.95, -0.1, 0), rf=(-0.95, 0.1, 0)),
    "squash": dict(hz=-1.15, hp=10, cp=30, np=26,
                   rr=2, ro=36, re=92, rw=-40, lr=2, lo=36, le=96, lw=10,
                   lf=(0.95, -0.1, 0), rf=(-0.95, 0.1, 0)),
    # BURST: arms flung wide and down, chest out, head back
    "burst": dict(hz=-0.38, hp=-4, cp=-14, np=-28, ns=0,
                  rr=-12, ro=68, rt=0, re=12, rw=40, lr=-12, lo=68, le=12, lw=0,
                  lf=(1.15, -0.15, 0), rf=(-1.15, 0.15, 0)),
    # powered guard: blade up in front, off hand forward
    "guard": dict(hz=-0.55, ht=18, ct=10, cp=8, nt=-24, np=4,
                  rr=40, ro=8, re=45, rw=55, lr=40, lo=8, le=60,
                  lf=(0.45, -0.6, 0), rf=(-0.45, 0.7, 0)),
    "dash_anticip": dict(hy=0.5, hz=-0.75, hp=-4, ht=10, cp=-4, ct=6, nt=-12, np=6,
                         rr=30, ro=12, re=50, rw=60, lr=30, lo=10, le=60,
                         lf=(0.45, -0.4, 0), rf=(-0.45, 0.8, 0)),
    "dash": dict(hy=-DASH_DIST, hz=-0.8, hp=14, ht=0, cp=18, ct=0, nt=0, np=-18,
                 rr=22, ro=26, re=28, rw=62, lr=-62, lo=20, le=20,
                 lf=(0.5, -DASH_DIST + 0.9, 0.35), rf=(-0.5, -DASH_DIST + 2.6, 0.6)),
    "windup": dict(hy=-DASH_DIST, hz=-0.7, hp=-6, ht=-24, cp=-10, ct=-26, cs=-6, nt=26, np=-8,
                   rr=168, ro=26, rt=0, re=34, rw=12, lr=40, lo=26, le=55,
                   lf=(0.55, -DASH_DIST - 0.7, 0), rf=(-0.55, -DASH_DIST + 0.9, 0)),
    "strike": dict(hy=-DASH_DIST - 0.6, hz=-1.0, hp=14, ht=30, cp=24, ct=30, cs=8, nt=-28, np=8,
                   rr=40, ro=-34, rt=0, re=8, rw=-8, lr=-30, lo=34, le=40,
                   lf=(0.6, -DASH_DIST - 1.6, 0), rf=(-0.6, -DASH_DIST + 0.8, 0)),
    "follow": dict(hy=-DASH_DIST - 0.75, hz=-1.05, hp=16, ht=36, cp=26, ct=36, cs=10, nt=-32, np=10,
                   rr=20, ro=-44, re=12, rw=-12, lr=-40, lo=40, le=38,
                   lf=(0.6, -DASH_DIST - 1.6, 0), rf=(-0.6, -DASH_DIST + 0.8, 0)),
    # final hero pose: tall, blade out to the side, chin down
    "hero": dict(hy=-DASH_DIST - 0.4, hz=-0.25, ht=-10, ct=-6, cp=-4, nt=8, np=6, ns=-4,
                 rr=8, ro=34, re=12, rw=38, lr=6, lo=14, le=24,
                 lf=(0.55, -DASH_DIST - 0.9, 0), rf=(-0.55, -DASH_DIST + 0.4, 0)),
}


def pose(name, **over):
    p = dict(BASE)
    p.update(POSES[name])
    p.update(over)
    return p


def key_pose(k, f, p):
    k.loc("LowerTorso", f, x=p["hx"], y=p["hy"], z=p["hz"])
    k.rot("LowerTorso", f, x=p["hp"], y=p["ht"], z=p["hs"])
    k.rot("UpperTorso", f, x=p["cp"], y=p["ct"], z=p["cs"])
    k.rot("Head", f, x=p["np"], y=p["nt"], z=p["ns"])
    k.rot("RightUpperArm", f, x=-p["rr"], y=p["rt"], z=p["ro"])
    k.rot("RightLowerArm", f, x=-p["re"])
    k.rot("RightHand", f, x=p["rw"])
    k.rot("LeftUpperArm", f, x=-p["lr"], y=-p["lt"], z=-p["lo"])
    k.rot("LeftLowerArm", f, x=-p["le"])
    k.rot("LeftHand", f, x=p["lw"])
    k.loc("IK_LeftFoot", f, *p["lf"])
    k.loc("IK_RightFoot", f, *p["rf"])


def blend(a, b, t):
    out = {}
    for key in a:
        if isinstance(a[key], tuple):
            out[key] = tuple(x + (y - x) * t for x, y in zip(a[key], b[key]))
        else:
            out[key] = a[key] + (b[key] - a[key]) * t
    return out


def animate(rig):
    rng = random.Random(4)
    k = ra.Keyer(rig, "AuraShowcase", END, cyclic=False)
    calm, charge, squash, burst = pose("calm"), pose("charge"), pose("squash"), pose("burst")
    guard, ant, dash = pose("guard"), pose("dash_anticip"), pose("dash")
    windup, strike, follow, hero = pose("windup"), pose("strike"), pose("follow"), pose("hero")

    # calm idle with a slow breath
    key_pose(k, 1, calm)
    key_pose(k, 14, blend(calm, dict(calm, cp=calm["cp"] + 2, hz=calm["hz"] - 0.04), 1.0))
    key_pose(k, 24, calm)
    # drop into the charge, then tremble with rising tension
    key_pose(k, 34, blend(calm, charge, 0.85))
    key_pose(k, 38, charge)
    for f in range(40, 77, 2):
        t = (f - 40) / 37.0
        amp = 0.5 + 2.5 * t
        p = dict(charge)
        p["hz"] = charge["hz"] - 0.08 * t + rng.uniform(-0.02, 0.02) * amp
        p["hx"] = rng.uniform(-0.015, 0.015) * amp
        p["cp"] = charge["cp"] + 4 * t + rng.uniform(-1, 1) * amp
        p["cs"] = rng.uniform(-1, 1) * amp
        p["np"] = charge["np"] + rng.uniform(-1.2, 1.2) * amp
        p["ns"] = rng.uniform(-1, 1) * amp
        p["rr"] = charge["rr"] + rng.uniform(-1.5, 1.5) * amp
        p["lr"] = charge["lr"] + rng.uniform(-1.5, 1.5) * amp
        p["re"] = charge["re"] + rng.uniform(-1.5, 1.5) * amp
        p["le"] = charge["le"] + rng.uniform(-1.5, 1.5) * amp
        key_pose(k, f, p)
    key_pose(k, 78, squash)                       # anticipation squash
    key_pose(k, BURST + 2, burst)                 # explode out in 4 frames
    key_pose(k, BURST + 4, dict(burst, cp=burst["cp"] - 4, np=burst["np"] - 4, hz=burst["hz"] + 0.05))
    for f in range(BURST + 6, 100, 2):           # roaring tremble
        t = 1 - (f - BURST - 6) / 14.0
        p = dict(burst)
        amp = 0.6 + 1.6 * t
        p["cp"] = burst["cp"] - 2 + rng.uniform(-1, 1) * amp
        p["np"] = burst["np"] + rng.uniform(-1.5, 1.5) * amp
        p["ro"] = burst["ro"] + rng.uniform(-1.5, 1.5) * amp
        p["lo"] = burst["lo"] + rng.uniform(-1.5, 1.5) * amp
        key_pose(k, f, p)
    key_pose(k, 106, guard)
    key_pose(k, 112, dict(guard, cp=guard["cp"] + 2))
    key_pose(k, DASH0, ant)
    key_pose(k, DASH0 + 3, blend(ant, dash, 0.75))
    key_pose(k, DASH1, dash)
    key_pose(k, DASH1 + 3, blend(dash, windup, 0.7))
    key_pose(k, STRIKE, windup)
    key_pose(k, CONTACT, strike)
    key_pose(k, CONTACT + 7, follow)
    key_pose(k, 150, blend(follow, hero, 0.6))
    key_pose(k, 160, hero)
    for f in range(170, END + 1, 12):
        b = math.sin((f - 160) / 24.0 * math.pi)
        key_pose(k, f, dict(hero, cp=hero["cp"] + 1.5 * b, hz=hero["hz"] - 0.03 * (1 - b)))
    act = k.finish()
    # snappy timing: straight into the burst, strike and dash
    for fc in ra.action_fcurves(act):
        for kp in fc.keyframe_points:
            fr = int(round(kp.co.x))
            if fr in (78, STRIKE, DASH0 + 3):
                kp.interpolation = "LINEAR"
            if fr == BURST + 2 or fr == CONTACT or fr == DASH1:
                kp.handle_left_type = kp.handle_right_type = "VECTOR"
        fc.update()
    ra.polish_hitstop(act, CONTACT, HITSTOP)
    for name, fr in (("Charge", 38), ("Burst", BURST), ("DashStart", DASH0), ("SwingStart", STRIKE),
                     ("Hit", CONTACT), ("WaveHit", WAVE_HIT)):
        m = act.pose_markers.new(name)
        m.frame = fr
    act.frame_range = (1, END)
    return act


def key_emission(mat_name, keys, socket="Emission Strength"):
    m = bpy.data.materials[mat_name]
    b = m.node_tree.nodes["Principled BSDF"]
    for f, v in keys:
        b.inputs[socket].default_value = v
        b.inputs[socket].keyframe_insert("default_value", frame=f)


# --------------------------------------------------------------------------- #
# arena, lights, camera
# --------------------------------------------------------------------------- #

def build_arena():
    import bmesh
    col = bpy.data.collections.new("Arena")
    bpy.context.scene.collection.children.link(col)
    # ground: dark stone tiles
    gm = bpy.data.meshes.new("Ground")
    size = 600 * S
    gm.from_pydata([(-size, -size, 0), (size, -size, 0), (size, size, 0), (-size, size, 0)], [], [(0, 1, 2, 3)])
    uv = gm.uv_layers.new()
    for i, (u, v) in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = (u, v)
    g = new_obj("Ground", gm, col=col)
    m = bpy.data.materials.new("Arena_Ground")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / (8 * S),) * 3
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset = 0.5
    br.inputs["Color1"].default_value = (*lin("#2b303b"), 1)
    br.inputs["Color2"].default_value = (*lin("#232731"), 1)
    br.inputs["Mortar"].default_value = (*lin("#0d0e12"), 1)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.025
    br.inputs["Brick Width"].default_value = 1.0
    br.inputs["Row Height"].default_value = 1.0
    nt.links.new(mp.outputs[0], br.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.6
    nt.links.new(mp.outputs[0], nz.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.5
    nt.links.new(br.outputs["Color"], mix.inputs["A"])
    nt.links.new(nz.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = 0.22
    rr.inputs["To Max"].default_value = 0.55
    nt.links.new(nz.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs[0], b.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    nt.links.new(br.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    gm.materials.append(m)

    stone = material("Arena_Stone", "#3a3f4d", 0.75)
    rng = random.Random(21)

    def pillar(name, x, y, h, w=4.0, tilt=0.0):
        bm = bmesh.new()
        box(bm, (0, 0, h / 2), (w, w, h))
        box(bm, (0, 0, 0.5), (w + 1.0, w + 1.0, 1.0))
        if h > 12:
            box(bm, (0, 0, h - 0.5), (w + 0.8, w + 0.8, 1.0))
        pm = bpy.data.meshes.new(name)
        bm.to_mesh(pm)
        bm.free()
        bevel_all(pm, 0.18, 2)
        pm.materials.append(stone)
        ob = new_obj(name, pm, col=col)
        ob.location = (x * S, y * S, 0)
        ob.rotation_euler = (math.radians(tilt), 0, rng.uniform(0, 1.5))
        return ob

    for i in range(11):
        ang = math.radians(-60 + i * 32 + rng.uniform(-6, 6))
        r = rng.uniform(62, 85)
        pillar(f"Pillar{i}", math.sin(ang) * r, math.cos(ang) * r - 10, rng.uniform(14, 34),
               rng.uniform(3.5, 5.5), rng.uniform(-4, 4))
    # the target: a pillar in front of the hero, top part breaks on impact
    bm = bmesh.new()
    box(bm, (0, 0, 2.0), (5, 5, 4))
    box(bm, (0, 0, 0.5), (6.2, 6.2, 1))
    tm = bpy.data.meshes.new("TargetBase")
    bm.to_mesh(tm)
    bm.free()
    bevel_all(tm, 0.2, 2)
    tm.materials.append(stone)
    base = new_obj("TargetBase", tm, col=col)
    base.location = (0, PILLAR_Y * S, 0)
    bm = bmesh.new()
    box(bm, (0, 0, 10), (5, 5, 12))
    box(bm, (0, 0, 16.5), (5.8, 5.8, 1))
    tt = bpy.data.meshes.new("TargetTop")
    bm.to_mesh(tt)
    bm.free()
    bevel_all(tt, 0.2, 2)
    tt.materials.append(stone)
    top = new_obj("TargetTop", tt, col=col)
    top.location = (0, PILLAR_Y * S, 0)
    top.hide_render = False
    top.keyframe_insert("hide_render", frame=1)
    top.hide_render = True
    top.keyframe_insert("hide_render", frame=WAVE_HIT)
    top.hide_viewport = False
    top.keyframe_insert("hide_viewport", frame=1)
    top.hide_viewport = True
    top.keyframe_insert("hide_viewport", frame=WAVE_HIT)

    # distant ridge so wide shots have a horizon
    bm = bmesh.new()
    n = 48
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        r = 420
        h0 = 30 + 25 * math.sin(i * 1.7) + 15 * math.sin(i * 0.53)
        h1 = 30 + 25 * math.sin((i + 1) * 1.7) + 15 * math.sin((i + 1) * 0.53)
        v = [bm.verts.new(Vector(c) * S) for c in (
            (math.cos(a0) * r, math.sin(a0) * r, -2), (math.cos(a1) * r, math.sin(a1) * r, -2),
            (math.cos(a1) * r, math.sin(a1) * r, h1), (math.cos(a0) * r, math.sin(a0) * r, h0))]
        bm.faces.new(v)
    rm = bpy.data.meshes.new("Ridge")
    bm.to_mesh(rm)
    bm.free()
    rm.materials.append(material("Arena_Ridge", "#0c0f1a", 0.9))
    new_obj("Ridge", rm, col=col)


def build_world_and_lights():
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (*lin("#2a2550"), 1)
    cr.elements[1].position = 0.35
    cr.elements[1].color = (*lin("#070914"), 1)
    e = cr.elements.new(0.08)
    e.color = (*lin("#1a1d3c"), 1)
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.0
    mr.inputs["From Max"].default_value = 1.0
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs[0], ramp.inputs["Fac"])
    # stars
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 260.0
    nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])
    st = nt.nodes.new("ShaderNodeMapRange")
    st.inputs["From Min"].default_value = 0.06
    st.inputs["From Max"].default_value = 0.0
    st.inputs["To Min"].default_value = 0.0
    st.inputs["To Max"].default_value = 1.2
    nt.links.new(vor.outputs["Distance"], st.inputs["Value"])
    above = nt.nodes.new("ShaderNodeMath")
    above.operation = "GREATER_THAN"
    above.inputs[1].default_value = 0.08
    nt.links.new(sep.outputs["Z"], above.inputs[0])
    stars = nt.nodes.new("ShaderNodeMath")
    stars.operation = "MULTIPLY"
    nt.links.new(st.outputs[0], stars.inputs[0])
    nt.links.new(above.outputs[0], stars.inputs[1])
    add = nt.nodes.new("ShaderNodeMix")
    add.data_type = "RGBA"
    add.blend_type = "ADD"
    add.inputs["Factor"].default_value = 1.0
    nt.links.new(ramp.outputs["Color"], add.inputs["A"])
    nt.links.new(stars.outputs[0], add.inputs["B"])
    nt.links.new(add.outputs["Result"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs[0], out.inputs["Surface"])

    def light(name, kind, loc, rot, energy, color, size=1.0):
        d = bpy.data.lights.new(name, kind)
        d.energy = energy
        d.color = lin(color)
        if kind == "SUN":
            d.angle = math.radians(size)
        elif kind == "AREA":
            d.size = size
        ob = bpy.data.objects.new(name, d)
        sc.collection.objects.link(ob)
        ob.location = Vector(loc) * S
        ob.rotation_euler = [math.radians(a) for a in rot]
        # no big specular sheen of these lights on the glossy floor; the floor
        # still mirrors the aura and the flashes, which is what sells the glow
        ob.visible_glossy = False
        return ob

    light("Moon", "SUN", (0, 0, 50), (52, 0, 155), 2.6, "#9db4ff", 1.5)
    light("RimBack", "AREA", (8, 22, 14), (-62, 0, 160), 2600, "#7f9cff", 12 * S)
    light("SkyFill", "AREA", (-20, -30, 30), (35, 0, -35), 1400, "#6670b8", 30 * S)
    light("DashFill", "AREA", (-14, -26, 10), (60, 0, -60), 900, "#8f9cff", 16 * S)


def key_camera():
    """One camera, cut by constant keys; handheld shake baked per frame."""
    sc = bpy.context.scene
    cam = bpy.data.objects.new("ShowCam", bpy.data.cameras.new("ShowCam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.sensor_width = 36
    cam.data.clip_end = 500
    cam.data.dof.use_dof = True

    # shots: (first frame, last frame, cam from, cam to, look from, look to, lens, shake)
    hy = -DASH_DIST
    shots = [
        (1, 39, (14, -24, 2.2), (10.5, -17, 2.6), (0, 0, 3.6), (0, 0, 3.4), 30, 0.15, 5.6),
        (40, 79, (-7.4, -9.6, 2.0), (-6.0, -7.9, 2.3), (0, 0, 2.7), (0, 0, 2.7), 35, 0.35, 2.8),
        (80, 111, (6, -21, 1.2), (4.5, -17.5, 1.6), (0, 0, 5.2), (0, 0, 4.4), 22, 0.2, 5.6),
        (112, 141, (-17, -1, 3.2), (-17, hy - 2, 3.0), (0, -2, 3.0), (0, hy - 6, 2.8), 30, 0.15, 5.6),
        (142, 157, (-15, PILLAR_Y + 24, 5), (-16, PILLAR_Y + 21, 6), (0, PILLAR_Y + 4, 9), (0, PILLAR_Y + 2, 10), 26, 0.25, 8),
        (158, END, (6.5, hy - 12.5, 1.8), (5.0, hy - 9.8, 2.2), (0, hy - 0.5, 3.0), (0, hy - 0.5, 3.2), 35, 0.12, 2.8),
    ]
    rng = random.Random(8)
    seeds = [rng.uniform(0, 100) for _ in range(6)]
    for i, (f0, f1, c0, c1, l0, l1, lens, shake, fstop) in enumerate(shots):
        for f in range(f0, f1 + 1):
            t = (f - f0) / max(f1 - f0, 1)
            e = t * t * (3 - 2 * t)
            c = Vector(c0).lerp(Vector(c1), e) * S
            look = Vector(l0).lerp(Vector(l1), e) * S
            # shake: base handheld + spikes on the big beats
            amp = shake
            for beat, strength, decay in ((BURST, 2.2, 10), (CONTACT, 1.2, 6), (WAVE_HIT, 1.8, 9)):
                if f >= beat:
                    amp += strength * math.exp(-(f - beat) / decay)
            if 40 <= f < 80:
                amp += 0.6 * (f - 40) / 40
            n1 = math.sin(f * 0.9 + seeds[0]) + 0.5 * math.sin(f * 2.3 + seeds[1])
            n2 = math.sin(f * 1.1 + seeds[2]) + 0.5 * math.sin(f * 2.9 + seeds[3])
            look = look + Vector((n1, 0, n2)) * amp * 0.05
            if i == 3 and f >= DASH0:   # track the dash
                look.y = min(look.y, (hy * min(1, (f - DASH0) / (DASH1 - DASH0)) - 1.5) * S)
            cam.location = c
            cam.rotation_euler = (look - c).to_track_quat("-Z", "Y").to_euler()
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_euler", frame=f)
            cam.data.lens = lens
            cam.data.keyframe_insert("lens", frame=f)
            cam.data.dof.aperture_fstop = fstop
            cam.data.dof.keyframe_insert("aperture_fstop", frame=f)
            cam.data.dof.focus_distance = (look - c).length      # focus on what the shot looks at
            cam.data.dof.keyframe_insert("focus_distance", frame=f)
    cut_ends = {s[1] for s in shots[:-1]}
    for owner in (cam, cam.data):
        for fc in ra.action_fcurves(owner.animation_data.action):
            for kp in fc.keyframe_points:
                # hold the last frame of each shot: no motion-blur smear across cuts
                kp.interpolation = "CONSTANT" if int(round(kp.co.x)) in cut_ends else "LINEAR"
    for s in shots[1:]:
        m = sc.timeline_markers.new(f"cut_{s[0]}", frame=s[0])
    return cam


def pose_test(rig, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 12
    sc.render.resolution_x = sc.render.resolution_y = 420
    cam = bpy.data.objects.new("TestCam", bpy.data.cameras.new("TestCam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sun = bpy.data.objects.new("TestSun", bpy.data.lights.new("TestSun", "SUN"))
    sun.data.energy = 4
    sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    sc.collection.objects.link(sun)
    sc.world = sc.world or bpy.data.worlds.new("W")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.25, 0.27, 0.32, 1)
    rig.hide_render = True
    for name in POSES:
        k = ra.Keyer(rig, "Test_" + name, 1, cyclic=False)
        key_pose(k, 1, pose(name))
        k.finish()
        sc.frame_set(1)
        hy = POSES[name].get("hy", 0)
        for tag, off in (("front", (6, -14, 4.0)), ("side", (-15, -3, 3.5))):
            cam.location = Vector((off[0], off[1] + hy, off[2])) * S
            tgt = Vector((0, hy, 2.8)) * S
            cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
            cam.data.lens = 40
            sc.render.filepath = os.path.join(out_dir, f"{name}_{tag}.png")
            bpy.ops.render.render(write_still=True)
    log(f"pose stills in {out_dir}")


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("--blend", default=None, help="rig .blend (or open it with blender first)")
    p.add_argument("--out", default=None)
    p.add_argument("--pose-test", default=None)
    a = p.parse_args(argv)
    if a.blend:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    rig = ra.get_rig()
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, END
    dress_hero(rig)
    if a.pose_test:
        pose_test(rig, a.pose_test)
        return
    animate(rig)
    key_emission("Hero_Eyes", [(1, 2), (40, 3), (76, 8), (BURST, 40), (BURST + 6, 18), (112, 14),
                               (CONTACT, 30), (CONTACT + 6, 14), (END, 12)])
    key_emission("Hero_Lines", [(1, 0.6), (40, 1.2), (76, 4), (BURST, 25), (BURST + 8, 8),
                                (CONTACT, 14), (CONTACT + 8, 7), (END, 6)])
    key_emission("Sword_Blade", [(1, 0.0), (50, 0.6), (76, 2.5), (BURST, 12), (BURST + 8, 5),
                                 (112, 4), (STRIKE, 2.5), (CONTACT, 16), (CONTACT + 8, 6), (END, 4.5)])
    build_arena()
    build_world_and_lights()
    key_camera()
    sc.frame_set(1)
    if a.out:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out))
        log(f"saved {a.out}")


if __name__ == "__main__":
    main()
