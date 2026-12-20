"""
build_scene.py - frozen-lake arena, lights and camera shots for the dragon
benchmark. Works on any creature staged and sequenced by rbx_creature.py
(1 Blender unit = 1 stud, facing -Y). Timing comes from beats.json.

  blender -b -P build_scene.py -- --blend work/seq.blend --out work/scene.blend
  blender -b -P build_scene.py -- --blend work/scene.blend --stills work/look --frames 60,120,400

Camera: one camera, cut with constant keys half a frame before each cut, so
motion blur never smears across a cut. Shake spikes on the big beats.
"""

import argparse
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
import rbx_fx3d as fx  # noqa: E402  (crystal_mesh)

with open(os.path.join(HERE, "beats.json")) as fh:
    B = json.load(fh)


def log(m):
    print(f"[dragon-scene] {m}", flush=True)


def lin(hexstr):
    h = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def principled(name, color, rough=0.5, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(color), 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*lin(emit), 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


def link(ob, col):
    col.objects.link(ob)
    return ob


# --------------------------------------------------------------------------- #
# arena
# --------------------------------------------------------------------------- #

def ice_ground(col):
    """Frozen lake: dark glossy ice, white frost cracks, snow drifts."""
    me = bpy.data.meshes.new("IceLake")
    r = 260.0
    me.from_pydata([(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)], [], [(0, 1, 2, 3)])
    ob = link(bpy.data.objects.new("IceLake", me), col)
    m = bpy.data.materials.new("Arena_Ice")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = nt.nodes["Principled BSDF"]
    tc = N("ShaderNodeTexCoord")
    mp = N("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.05, 0.05, 0.05)
    L(tc.outputs["Object"], mp.inputs["Vector"])
    warp = N("ShaderNodeTexNoise")                   # bend the cells so they don't read as a grid
    warp.inputs["Scale"].default_value = 2.5
    warp.inputs["Detail"].default_value = 3.0
    L(mp.outputs[0], warp.inputs["Vector"])
    wmix = N("ShaderNodeMix")
    wmix.data_type = "VECTOR"
    wmix.inputs["Factor"].default_value = 0.35
    L(mp.outputs[0], wmix.inputs["A"])
    L(warp.outputs["Color"], wmix.inputs["B"])
    vor = N("ShaderNodeTexVoronoi")                  # crack network
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 2.2
    vor.inputs["Randomness"].default_value = 1.0
    L(wmix.outputs["Result"], vor.inputs["Vector"])
    crack = N("ShaderNodeMapRange")
    crack.inputs["From Min"].default_value = 0.012
    crack.inputs["From Max"].default_value = 0.0
    crack.inputs["To Max"].default_value = 0.55
    L(vor.outputs["Distance"], crack.inputs["Value"])
    nz = N("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.6
    nz.inputs["Detail"].default_value = 6.0
    L(mp.outputs[0], nz.inputs["Vector"])
    snow = N("ShaderNodeMapRange")                   # drifts where the noise is high
    snow.inputs["From Min"].default_value = 0.6
    snow.inputs["From Max"].default_value = 0.72
    L(nz.outputs["Fac"], snow.inputs["Value"])
    ramp = N("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*lin("#060b16"), 1)
    ramp.color_ramp.elements[1].color = (*lin("#13284a"), 1)
    L(nz.outputs["Fac"], ramp.inputs["Fac"])
    mix1 = N("ShaderNodeMix")
    mix1.data_type = "RGBA"
    mix1.inputs["B"].default_value = (*lin("#4d6f99"), 1)
    L(crack.outputs[0], mix1.inputs["Factor"])
    L(ramp.outputs["Color"], mix1.inputs["A"])
    mix2 = N("ShaderNodeMix")
    mix2.data_type = "RGBA"
    mix2.inputs["B"].default_value = (*lin("#b9c9dd"), 1)
    L(snow.outputs[0], mix2.inputs["Factor"])
    L(mix1.outputs["Result"], mix2.inputs["A"])
    L(mix2.outputs["Result"], b.inputs["Base Color"])
    rough = N("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.06
    rough.inputs["To Max"].default_value = 0.75
    mx = N("ShaderNodeMath")
    mx.operation = "MAXIMUM"
    L(snow.outputs[0], mx.inputs[0])
    L(crack.outputs[0], mx.inputs[1])
    L(mx.outputs[0], rough.inputs["Value"])
    L(rough.outputs[0], b.inputs["Roughness"])
    bump = N("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    L(crack.outputs[0], bump.inputs["Height"])
    L(bump.outputs["Normal"], b.inputs["Normal"])
    me.materials.append(m)
    return ob


def rocks_and_spires(col):
    import bmesh
    rng = random.Random(4)
    rock_m = bpy.data.materials.new("Arena_SnowRock")
    rock_m.use_nodes = True
    nt = rock_m.node_tree
    b = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sep.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange")          # snow on top faces
    mr.inputs["From Min"].default_value = 0.55
    mr.inputs["From Max"].default_value = 0.8
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*lin("#1b2230"), 1)
    mix.inputs["B"].default_value = (*lin("#c9d6e6"), 1)
    nt.links.new(mr.outputs[0], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.8

    def rock(name, loc, size, squash=0.7):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        for v in bm.verts:
            v.co *= rng.uniform(0.8, 1.2)
            v.co.z *= squash
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(rock_m)
        ob = link(bpy.data.objects.new(name, me), col)
        ob.location = loc
        ob.scale = (size, size * rng.uniform(0.8, 1.2), size)
        ob.rotation_euler = (0, 0, rng.uniform(0, 6.28))
        return ob

    # the breath target: a boulder 30 studs ahead (Roblox -Z = Blender -Y)
    tx, ty, tz = B["target"]
    target = rock("Target", (-tx, tz, 1.2), 3.2, 0.62)
    for i in range(26):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(48, 95)
        if abs(math.atan2(math.sin(a), math.cos(a)) + math.pi / 2) < 0.25 and r < 60:
            continue                                  # keep the breath lane clear
        rock(f"Rock{i:02d}", (math.cos(a) * r, math.sin(a) * r, 0.3), rng.uniform(2.5, 7.5), rng.uniform(0.45, 0.8))

    spire_m = fx.ice_material("Arena_Spire", {"body_color": "#08142b", "glow_color": "#0e2a5c",
                                             "rim_color": "#5fa8e0", "glow": 0.22, "roughness": 0.2})
    meshes = [fx.crystal_mesh(f"SpireMesh{i}", rng, sides=rng.choice((5, 6, 7))) for i in range(4)]
    for me in meshes:
        me.materials.append(spire_m)
    for i in range(34):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(70, 150)
        h = rng.uniform(14, 46) * (r / 110)
        ob = link(bpy.data.objects.new(f"Spire{i:02d}", meshes[i % 4]), col)
        ob.location = (math.cos(a) * r, math.sin(a) * r, -0.5)
        w = h * rng.uniform(0.16, 0.26)
        ob.scale = (w, w, h)
        ob.rotation_euler = (rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(0, 6.28))
        ob.color = (1, 1, 1, 1)
    # distant ridge for a horizon
    bm = bmesh.new()
    n = 64
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        rr = 420
        h0 = 40 + 28 * math.sin(i * 1.7) + 16 * math.sin(i * 0.53)
        h1 = 40 + 28 * math.sin((i + 1) * 1.7) + 16 * math.sin((i + 1) * 0.53)
        v = [bm.verts.new(c) for c in ((math.cos(a0) * rr, math.sin(a0) * rr, -2),
                                       (math.cos(a1) * rr, math.sin(a1) * rr, -2),
                                       (math.cos(a1) * rr, math.sin(a1) * rr, h1),
                                       (math.cos(a0) * rr, math.sin(a0) * rr, h0))]
        bm.faces.new(v)
    me = bpy.data.meshes.new("Ridge")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(principled("Arena_Ridge", "#0a1020", 0.9))
    link(bpy.data.objects.new("Ridge", me), col)
    return target


def world_and_lights():
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out = N("ShaderNodeOutputWorld")
    bg = N("ShaderNodeBackground")
    tc = N("ShaderNodeTexCoord")
    sep = N("ShaderNodeSeparateXYZ")
    L(tc.outputs["Generated"], sep.inputs[0])
    ramp = N("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (*lin("#14223f"), 1)
    cr.elements[1].position = 0.4
    cr.elements[1].color = (*lin("#03050c"), 1)
    e = cr.elements.new(0.1)
    e.color = (*lin("#0b1530"), 1)
    L(sep.outputs["Z"], ramp.inputs["Fac"])
    # aurora: thin vertical curtains (noise along the azimuth) in a band low
    # in the sky, teal fading to blue; kept faint so it never competes with VFX
    az = N("ShaderNodeMath")
    az.operation = "ARCTAN2"
    L(sep.outputs["Y"], az.inputs[0])
    L(sep.outputs["X"], az.inputs[1])
    comb = N("ShaderNodeCombineXYZ")
    azk = N("ShaderNodeMath")
    azk.operation = "MULTIPLY"
    azk.inputs[1].default_value = 6.0
    L(az.outputs[0], azk.inputs[0])
    L(azk.outputs[0], comb.inputs["X"])
    zk = N("ShaderNodeMath")
    zk.operation = "MULTIPLY"
    zk.inputs[1].default_value = 1.5
    L(sep.outputs["Z"], zk.inputs[0])
    L(zk.outputs[0], comb.inputs["Y"])
    nz = N("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 3.0
    nz.inputs["Detail"].default_value = 4.0
    L(comb.outputs[0], nz.inputs["Vector"])
    band = N("ShaderNodeMapRange")
    band.interpolation_type = "SMOOTHSTEP"
    band.inputs["From Min"].default_value = 0.08
    band.inputs["From Max"].default_value = 0.2
    L(sep.outputs["Z"], band.inputs["Value"])
    top = N("ShaderNodeMapRange")
    top.interpolation_type = "SMOOTHSTEP"
    top.inputs["From Min"].default_value = 0.4
    top.inputs["From Max"].default_value = 0.24
    L(sep.outputs["Z"], top.inputs["Value"])
    nm = N("ShaderNodeMapRange")
    nm.inputs["From Min"].default_value = 0.52
    nm.inputs["From Max"].default_value = 0.8
    L(nz.outputs["Fac"], nm.inputs["Value"])
    m1 = N("ShaderNodeMath")
    m1.operation = "MULTIPLY"
    L(band.outputs[0], m1.inputs[0])
    L(top.outputs[0], m1.inputs[1])
    m2 = N("ShaderNodeMath")
    m2.operation = "MULTIPLY"
    L(m1.outputs[0], m2.inputs[0])
    L(nm.outputs[0], m2.inputs[1])
    acol = N("ShaderNodeMix")
    acol.data_type = "RGBA"
    acol.inputs["A"].default_value = (*[c * 0.09 for c in lin("#2fe0c0")], 1)
    acol.inputs["B"].default_value = (*[c * 0.07 for c in lin("#3a6bff")], 1)
    L(top.outputs[0], acol.inputs["Factor"])
    aur = N("ShaderNodeMix")
    aur.data_type = "RGBA"
    aur.blend_type = "ADD"
    L(m2.outputs[0], aur.inputs["Factor"])
    L(ramp.outputs["Color"], aur.inputs["A"])
    L(acol.outputs["Result"], aur.inputs["B"])
    # stars
    vor = N("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 300.0
    L(tc.outputs["Generated"], vor.inputs["Vector"])
    st = N("ShaderNodeMapRange")
    st.inputs["From Min"].default_value = 0.05
    st.inputs["From Max"].default_value = 0.0
    st.inputs["To Max"].default_value = 1.0
    L(vor.outputs["Distance"], st.inputs["Value"])
    above = N("ShaderNodeMath")
    above.operation = "GREATER_THAN"
    above.inputs[1].default_value = 0.1
    L(sep.outputs["Z"], above.inputs[0])
    stars = N("ShaderNodeMath")
    stars.operation = "MULTIPLY"
    L(st.outputs[0], stars.inputs[0])
    L(above.outputs[0], stars.inputs[1])
    add = N("ShaderNodeMix")
    add.data_type = "RGBA"
    add.blend_type = "ADD"
    add.inputs["Factor"].default_value = 1.0
    L(aur.outputs["Result"], add.inputs["A"])
    L(stars.outputs[0], add.inputs["B"])
    L(add.outputs["Result"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    L(bg.outputs[0], out.inputs["Surface"])

    col = bpy.data.collections.new("Lights")
    sc.collection.children.link(col)

    def light(name, kind, loc, rot, energy, color, size=1.0):
        d = bpy.data.lights.new(name, kind)
        d.energy = energy
        d.color = lin(color)
        if kind == "SUN":
            d.angle = math.radians(size)
        elif kind == "AREA":
            d.size = size
        ob = link(bpy.data.objects.new(name, d), col)
        ob.location = loc
        ob.rotation_euler = [math.radians(a) for a in rot]
        ob.visible_glossy = False          # no big light sheen on the glossy ice
        return ob

    light("Moon", "SUN", (0, 0, 60), (48, 0, 160), 1.6, "#a9bcff", 2.0)
    light("Key", "AREA", (-16, -14, 14), (52, 0, -48), 2400, "#c4d2ff", 10)
    light("Rim", "AREA", (6, 18, 12), (-60, 0, 165), 5200, "#7fd8ff", 12)
    light("Fill", "AREA", (18, -16, 6), (70, 0, 50), 700, "#6c7cc8", 16)


# --------------------------------------------------------------------------- #
# camera
# --------------------------------------------------------------------------- #

def shots():
    a, c, bf = B["awaken"], B["charge"], B["beam_full"]
    imp = 240
    rec = 272
    clean = 298                 # the target: crystals shatter, breath cleanup finishes in shot
    orbit = 325                 # evolution orbit starts once the breath is cleaned up
    pose = B["expand"]          # one shot from the expand through the pose and the burst (no cut near the flash)
    hero = 440
    end = B["end"]
    # Every shot stays on the -X side of the dragon's facing line (the breath
    # shots: of the dragon-to-target line), so the dragon always faces screen
    # right and cuts never flip screen direction.
    # (first, last, cam from, cam to, look from, look to, lens, handheld, f-stop)
    return [
        (1, 54, (-19, -23, 5.6), (-14.5, -17.5, 4.8), (0, -1, 3.4), (0, -1.5, 3.6), 30, 0.10, 8),
        (55, a - 1, (-10.5, -17.5, 1.8), (-9.0, -15.5, 2.2), (0, -3.5, 4.6), (0, -3.5, 5.6), 28, 0.15, 5.6),
        (a, c - 1, (-12.5, -16.5, 1.0), (-7.5, -12.5, 2.4), (0, -1, 5.0), (0, -1.5, 5.3), 22, 0.18, 8),
        # charge and release in one side-on close shot (rear-back, lunge, flash, beam leaving)
        (c, bf - 1, (-11.0, -6.0, 5.2), (-10.2, -5.8, 5.4), (0, -4.6, 5.0), (0, -4.8, 5.2), 38, 0.12, 4),
        # cut wide on the impact frame: the whole beam and the hit
        (bf, imp - 1, (-33, -13, 4.4), (-32, -15, 4.8), (0, -13, 2.8), (0, -15, 2.6), 24, 0.15, 11),
        (imp, rec - 1, (-15, -46, 5.6), (-13.5, -44, 5.9), (0, -28, 2.4), (0, -27, 2.8), 28, 0.12, 8),
        # dissipation and recovery on the head: the beam retracts into the mouth, jaw closes, steam
        (rec, clean - 1, (-10.5, -11.0, 4.6), (-10.0, -10.4, 4.8), (0, -5.5, 4.4), (0, -5.0, 4.4), 35, 0.08, 5.6),
        # cleanup on the target until every breath object is gone
        (clean, orbit - 1, (-16, -20, 3.4), (-15, -21, 3.6), (0, -29, 2.2), (0, -29.5, 2.2), 30, 0.08, 11),
        (orbit, pose - 1, "orbit", None, (0, -1, 3.4), (0, -1.5, 5.0), 26, 0.12, 8),
        (pose, hero - 1, (1.5, -22, 1.2), (1.2, -19.5, 1.6), (0, -1, 6.0), (0, -1, 6.4), 20, 0.12, 8),
        (hero, end, (-14, -15.5, 2.8), (-11, -12.5, 3.4), (0, -1, 5.4), (0, -1, 5.6), 28, 0.08, 5.6),
    ]


def camera_fcurves(owner):
    act = owner.animation_data.action
    fcs = []
    if hasattr(act, "layers") and len(act.layers):
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    fcs.extend(bag.fcurves)
    else:
        fcs = list(act.fcurves)
    return fcs


def hold_cuts(owners, cut_starts):
    """Make each cut happen half a frame early. Motion blur samples the camera
    a little before and after every frame (shutter 0.25 = +-0.125 frames), so
    a cut keyed on whole frames blends the old shot into the first frame of
    the new one (a double exposure). A copy of each new shot's first key at
    f0 - 0.5, with the old shot's last key held (CONSTANT) until then, keeps
    both sides of the cut clean."""
    ends = {f0 - 1 for f0 in cut_starts}
    for owner in owners:
        for fc in camera_fcurves(owner):
            for f0 in cut_starts:
                fc.keyframe_points.insert(f0 - 0.5, fc.evaluate(f0), options={"FAST"})
            fc.update()
            for kp in fc.keyframe_points:
                x = kp.co.x
                held = abs(x - round(x)) < 1e-3 and int(round(x)) in ends
                kp.interpolation = "CONSTANT" if held else "LINEAR"


def key_camera():
    sc = bpy.context.scene
    cam = bpy.data.objects.new("ShowCam", bpy.data.cameras.new("ShowCam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.sensor_width = 36
    cam.data.clip_end = 1200
    cam.data.dof.use_dof = True
    rng = random.Random(8)
    seeds = [rng.uniform(0, 100) for _ in range(4)]
    beats = ((B["awaken"], 2.4, 10), (B["release"], 1.0, 6), (B["beam_full"], 1.4, 8),
             (B["shatter"], 0.6, 6), (B["burst"], 3.0, 12))
    sh = shots()
    for i, (f0, f1, c0, c1, l0, l1, lens, hand, fstop) in enumerate(sh):
        for f in range(f0, f1 + 1):
            t = (f - f0) / max(f1 - f0, 1)
            e = t * t * (3 - 2 * t)
            look = Vector(l0).lerp(Vector(l1), e)
            if c0 == "orbit":                       # evolution: slow low orbit
                ang = math.radians(-125 + 45 * e)
                rad = 21 - 3 * e
                c = Vector((math.cos(ang) * rad, math.sin(ang) * rad, 2.2 + 1.6 * e))
            else:
                c = Vector(c0).lerp(Vector(c1), e)
            amp = hand
            for beat, strength, decay in beats:
                if f >= beat:
                    amp += strength * math.exp(-(f - beat) / decay)
            if B["gather"] <= f < B["burst"]:
                amp += 0.5 * (f - B["gather"]) / (B["burst"] - B["gather"])
            n1 = math.sin(f * 0.9 + seeds[0]) + 0.5 * math.sin(f * 2.3 + seeds[1])
            n2 = math.sin(f * 1.1 + seeds[2]) + 0.5 * math.sin(f * 2.9 + seeds[3])
            look = look + Vector((n1, 0, n2)) * amp * 0.06
            cam.location = c
            cam.rotation_euler = (look - c).to_track_quat("-Z", "Y").to_euler()
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_euler", frame=f)
            cam.data.lens = lens
            cam.data.keyframe_insert("lens", frame=f)
            cam.data.dof.aperture_fstop = fstop
            cam.data.dof.keyframe_insert("aperture_fstop", frame=f)
            cam.data.dof.focus_distance = (look - c).length
            cam.data.dof.keyframe_insert("focus_distance", frame=f)
    hold_cuts((cam, cam.data), [s[0] for s in sh[1:]])
    for s in sh[1:]:
        sc.timeline_markers.new(f"cut_{s[0]}", frame=s[0])
    return cam


def render_settings():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 12
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = 50
    sc.render.fps = B["fps"]
    sc.frame_start, sc.frame_end = 1, B["end"]
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 96
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.25


def stills(out_dir, frames):
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(out_dir, f"f{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        log(f"still {sc.render.filepath}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--blend", default=None, help="open this .blend first (when not given to Blender)")
    p.add_argument("--out", default=None)
    p.add_argument("--stills", default=None)
    p.add_argument("--frames", default="60")
    p.add_argument("--percent", type=int, default=None)
    p.add_argument("--samples", type=int, default=None)
    a = p.parse_args(argv)
    if a.blend:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    if a.out:
        col = bpy.data.collections.new("Arena")
        bpy.context.scene.collection.children.link(col)
        ice_ground(col)
        rocks_and_spires(col)
        world_and_lights()
        key_camera()
        render_settings()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out))
        log(f"saved {a.out}")
    if a.stills:
        sc = bpy.context.scene
        if a.percent:
            sc.render.resolution_percentage = a.percent
        if a.samples:
            sc.cycles.samples = a.samples
        stills(a.stills, [int(x) for x in a.frames.split(",")])


if __name__ == "__main__":
    main()
