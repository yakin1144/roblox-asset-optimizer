"""
scene.py - basalt field, target pillar, lights and camera for the Lava Dragon
fireball test (a second rig, a fire element and a projectile ability, to check
that the dragon pipeline generalises). Timing comes from beats.json.

  blender -b -P scene.py -- --blend work/seq.blend --out work/scene.blend
  blender -b -P scene.py -- --blend work/scene_fx.blend --stills work/look --frames 60,80,90

The rig's GLB has vertex colours but no texture maps. Its MaskA colour layer
(Color.001, red channel) marks the wing membrane, so the body material uses it
for the membrane's darker, matte look; the lava veins are procedural (Voronoi
cracks, see dragon_material). The skin exists only in this render: to get it
in Roblox, bake the veins to a texture with an emissive mask and key
SurfaceAppearance EmissiveStrength (references/creatures-and-auras.md).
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
with open(os.path.join(HERE, "beats.json")) as fh:
    B = json.load(fh)


def log(m):
    print(f"[lava-scene] {m}", flush=True)


def lin(hexstr):
    h = hexstr.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def link(ob, col):
    col.objects.link(ob)
    return ob


def dragon_material():
    """Basalt crust with glowing crack veins, rebuilt procedurally because the
    rig ships with vertex-colour masks only (no texture maps). Veins come from
    two Voronoi edge networks in the mesh's undeformed coordinates, so they
    stick to the skin while the armature moves it. Masks on the mesh:
    Color.001 R = wing membrane, Color.001 B = mouth interior,
    Color.003 G = crust variation."""
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]
    if not meshes:
        raise SystemExit("no skinned mesh found")
    for o in bpy.data.objects:
        if o.type == "MESH" and o not in meshes:
            o.hide_render = True                      # stray helpers (Icosphere)
    me0 = meshes[0].data
    lo = Vector([min(v.co[i] for v in me0.vertices) for i in range(3)])
    hi = Vector([max(v.co[i] for v in me0.vertices) for i in range(3)])
    size = (hi - lo) * meshes[0].matrix_world.to_scale()[0]
    m = bpy.data.materials.new("Lava_Body")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = nt.nodes["Principled BSDF"]

    def attr(name, channel):
        a = N("ShaderNodeAttribute")
        a.attribute_name = name
        sep = N("ShaderNodeSeparateColor")
        L(a.outputs["Color"], sep.inputs["Color"])
        return sep.outputs[channel]

    def maprange(value, f0, f1, t0=0.0, t1=1.0, smooth=False):
        r = N("ShaderNodeMapRange")
        if smooth:
            r.interpolation_type = "SMOOTHSTEP"
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = f0, f1
        r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = t0, t1
        L(value, r.inputs["Value"])
        return r.outputs[0]

    def math(op, a, bval):
        n = N("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, bval)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]

    tc = N("ShaderNodeTexCoord")
    metres = N("ShaderNodeMapping")                  # Generated (0..1 of the rest bbox) -> metres
    metres.inputs["Scale"].default_value = size
    L(tc.outputs["Generated"], metres.inputs["Vector"])
    wob = N("ShaderNodeTexNoise")                    # organic wobble so cells are not straight-edged
    wob.inputs["Scale"].default_value = 2.5
    wob.inputs["Detail"].default_value = 3.0
    L(metres.outputs[0], wob.inputs["Vector"])
    warp = N("ShaderNodeVectorMath")
    warp.operation = "MULTIPLY_ADD"
    warp.inputs[1].default_value = (0.12, 0.12, 0.12)
    L(wob.outputs["Color"], warp.inputs[0])
    L(metres.outputs[0], warp.inputs[2])

    def network(scale, width):
        v = N("ShaderNodeTexVoronoi")
        v.feature = "DISTANCE_TO_EDGE"
        v.inputs["Scale"].default_value = scale
        L(warp.outputs[0], v.inputs["Vector"])
        return maprange(v.outputs["Distance"], 0.0, width, 1.0, 0.0, smooth=True)

    veins = math("MAXIMUM", network(3.4, 0.035), network(1.3, 0.02))
    cool = N("ShaderNodeTexNoise")                   # some veins have cooled: glow fades in patches
    cool.inputs["Scale"].default_value = 1.2
    L(metres.outputs[0], cool.inputs["Vector"])
    live = maprange(cool.outputs["Fac"], 0.4, 0.62, 0.0, 1.0)
    crack = math("MULTIPLY", veins, live)

    hot = N("ShaderNodeValToRGB")                    # vein colour: dark red rim, orange core
    hot.color_ramp.elements[0].color = (*lin("#a01a05"), 1)
    hot.color_ramp.elements[1].position = 0.7
    hot.color_ramp.elements[1].color = (*lin("#ff5a14"), 1)
    core = hot.color_ramp.elements.new(1.0)
    core.color = (*lin("#ffb040"), 1)
    L(crack, hot.inputs["Fac"])
    vein_emit = N("ShaderNodeMix")
    vein_emit.data_type = "RGBA"
    vein_emit.inputs["A"].default_value = (0, 0, 0, 1)
    L(crack, vein_emit.inputs["Factor"])
    L(hot.outputs["Color"], vein_emit.inputs["B"])
    mouth_emit = N("ShaderNodeMix")                  # glowing mouth interior
    mouth_emit.data_type = "RGBA"
    mouth_emit.blend_type = "ADD"
    mouth_emit.inputs["B"].default_value = (*lin("#ff9a3c"), 1)
    L(attr("Color.001", "Blue"), mouth_emit.inputs["Factor"])
    L(vein_emit.outputs["Result"], mouth_emit.inputs["A"])
    L(mouth_emit.outputs["Result"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = B["glow"]["idle"]

    rock = N("ShaderNodeValToRGB")                   # basalt crust, lighter on raised edges
    rock.color_ramp.elements[0].color = (*lin("#0e0a09"), 1)
    rock.color_ramp.elements[1].color = (*lin("#3a2c26"), 1)
    L(attr("Color.003", "Green"), rock.inputs["Fac"])
    membrane = N("ShaderNodeMix")
    membrane.data_type = "RGBA"
    membrane.inputs["B"].default_value = (*lin("#1c110e"), 1)
    L(math("MULTIPLY", attr("Color.001", "Red"), 0.5), membrane.inputs["Factor"])
    L(rock.outputs["Color"], membrane.inputs["A"])
    base = N("ShaderNodeMix")                        # cracks themselves read dark red, not grey
    base.data_type = "RGBA"
    base.inputs["B"].default_value = (*lin("#2a0d05"), 1)
    L(crack, base.inputs["Factor"])
    L(membrane.outputs["Result"], base.inputs["A"])
    L(base.outputs["Result"], b.inputs["Base Color"])
    bump = N("ShaderNodeBump")                       # veins sit slightly below the crust
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.02
    L(math("MULTIPLY", veins, -1.0), bump.inputs["Height"])
    L(bump.outputs["Normal"], b.inputs["Normal"])
    rough = N("ShaderNodeMapRange")                  # wing membrane is matte: no white sheen from the rim light
    rough.inputs["To Min"].default_value = 0.58
    rough.inputs["To Max"].default_value = 0.92
    L(attr("Color.001", "Red"), rough.inputs["Value"])
    L(rough.outputs[0], b.inputs["Roughness"])
    for o in meshes:
        o.data.materials.clear()
        o.data.materials.append(m)
    log(f"Lava_Body on {len(meshes)} mesh(es), rest size {tuple(round(x, 2) for x in size)}")
    return m


def ground(col):
    me = bpy.data.meshes.new("Basalt")
    r = 160.0
    me.from_pydata([(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)], [], [(0, 1, 2, 3)])
    ob = link(bpy.data.objects.new("Basalt", me), col)
    m = bpy.data.materials.new("Arena_Basalt")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = nt.nodes["Principled BSDF"]
    tc = N("ShaderNodeTexCoord")
    mp = N("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.09, 0.09, 0.09)
    L(tc.outputs["Object"], mp.inputs["Vector"])
    warp = N("ShaderNodeTexNoise")
    warp.inputs["Scale"].default_value = 2.0
    warp.inputs["Detail"].default_value = 4.0
    L(mp.outputs[0], warp.inputs["Vector"])
    wmix = N("ShaderNodeMix")
    wmix.data_type = "VECTOR"
    wmix.inputs["Factor"].default_value = 0.4
    L(mp.outputs[0], wmix.inputs["A"])
    L(warp.outputs["Color"], wmix.inputs["B"])
    vor = N("ShaderNodeTexVoronoi")
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 1.6
    L(wmix.outputs["Result"], vor.inputs["Vector"])
    crack = N("ShaderNodeMapRange")                  # thin glowing seams between crust plates
    crack.inputs["From Min"].default_value = 0.022
    crack.inputs["From Max"].default_value = 0.0
    L(vor.outputs["Distance"], crack.inputs["Value"])
    cool = N("ShaderNodeTexNoise")                   # most seams cooled: glow only in patches
    cool.inputs["Scale"].default_value = 0.9
    L(mp.outputs[0], cool.inputs["Vector"])
    patch = N("ShaderNodeMapRange")
    patch.inputs["From Min"].default_value = 0.5
    patch.inputs["From Max"].default_value = 0.62
    L(cool.outputs["Fac"], patch.inputs["Value"])
    glow = N("ShaderNodeMath")
    glow.operation = "MULTIPLY"
    L(crack.outputs[0], glow.inputs[0])
    L(patch.outputs[0], glow.inputs[1])
    nz = N("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 6.0
    nz.inputs["Detail"].default_value = 8.0
    L(mp.outputs[0], nz.inputs["Vector"])
    ramp = N("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*lin("#0b0807"), 1)
    ramp.color_ramp.elements[1].color = (*lin("#2b211d"), 1)
    L(nz.outputs["Fac"], ramp.inputs["Fac"])
    L(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Emission Color"].default_value = (*lin("#ff5a14"), 1)
    em = N("ShaderNodeMath")
    em.operation = "MULTIPLY"
    em.inputs[1].default_value = 6.0
    L(glow.outputs[0], em.inputs[0])
    L(em.outputs[0], b.inputs["Emission Strength"])
    rough = N("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.45
    rough.inputs["To Max"].default_value = 0.95
    L(nz.outputs["Fac"], rough.inputs["Value"])
    L(rough.outputs[0], b.inputs["Roughness"])
    bump = N("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.4
    L(nz.outputs["Fac"], bump.inputs["Height"])
    L(bump.outputs["Normal"], b.inputs["Normal"])
    me.materials.append(m)
    return ob


def rock_material():
    m = bpy.data.materials.new("Arena_Rock")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin("#1d1613"), 1)
    b.inputs["Roughness"].default_value = 0.85
    return m


def rocks(col):
    import bmesh
    rng = random.Random(5)
    mat = rock_material()
    px, _, pz = B["pillar"]
    # target pillar (Roblox x, z -> Blender x = -x, y = z)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=9, radius1=B["pillar_radius"] * 1.15,
                          radius2=B["pillar_radius"] * 0.9, depth=B["pillar_height"])
    for v in bm.verts:
        v.co.x += rng.uniform(-0.08, 0.08)
        v.co.y += rng.uniform(-0.08, 0.08)
        v.co.z += B["pillar_height"] / 2
    me = bpy.data.meshes.new("Target")
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new("Target", me), col)
    ob.location = (-px, pz, 0)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = False
    # scattered rocks, kept off the line of fire
    for i in range(26):
        for _ in range(20):
            x, y = rng.uniform(-22, 22), rng.uniform(-30, 14)
            if abs(x) > 3.0 and (x * x + y * y) > 25:
                break
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        for v in bm.verts:
            v.co *= 1 + rng.uniform(-0.25, 0.25)
        me = bpy.data.meshes.new(f"Rock{i}")
        bm.to_mesh(me)
        bm.free()
        ob = link(bpy.data.objects.new(f"Rock{i}", me), col)
        s = rng.uniform(0.3, 1.4)
        ob.scale = (s * rng.uniform(0.8, 1.5), s * rng.uniform(0.8, 1.5), s * rng.uniform(0.5, 1.0))
        ob.location = (x, y, s * 0.2)
        ob.rotation_euler = (rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 6))
        me.materials.append(mat)


def world_and_lights(col):
    w = bpy.data.worlds.new("LavaSky")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    N, L = nt.nodes.new, nt.links.new
    bg = nt.nodes["Background"]
    tc = N("ShaderNodeTexCoord")
    sepz = N("ShaderNodeSeparateXYZ")
    L(tc.outputs["Generated"], sepz.inputs["Vector"])
    ramp = N("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.48
    ramp.color_ramp.elements[0].color = (*lin("#4a1608"), 1)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = (*lin("#060303"), 1)
    L(sepz.outputs["Z"], ramp.inputs["Fac"])
    L(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.7

    def light(name, kind, color, power, loc, look, size=2.0):
        ld = bpy.data.lights.new(name, kind)
        ld.color = lin(color)
        ld.energy = power
        if kind == "AREA":
            ld.size = size
        ob = link(bpy.data.objects.new(name, ld), col)
        ob.location = loc
        ob.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        ob.visible_glossy = False
        return ob

    key = light("Key", "AREA", "#ffc38a", 1300, (6, -6, 7), (0, -1, 1.5), 4)
    rim = light("Rim", "AREA", "#ff6a2a", 2600, (-2, 7, 4), (0, -1, 2), 3)
    light("Fill", "AREA", "#5a6aff", 200, (-7, -4, 3), (0, -1, 1.5), 5)
    for ob in (key, rim):           # specular sheen on the crust; the ground is rough enough to blur it
        ob.visible_glossy = True


def shots():
    C, R, H, REC, END = B["charge"], B["release"], B["impact"], B["recover"], B["end"]
    return [
        # f0, f1, cam from, cam to, look from, look to, lens
        (1, C - 1, (5.6, -7.6, 1.5), (5.0, -6.9, 1.7), (0, -0.8, 2.0), (0, -0.9, 2.3), 28),
        # the close-up holds through the launch flash, then cuts to the wide
        (C, R + 1, (-2.8, -5.2, 2.9), (-2.6, -5.0, 2.6), (0, -1.5, 2.8), (0, -1.6, 2.1), 40),  # tilts down with the lunge
        # launch, flight and the whole blast billow (no cut away mid-billow)
        (R + 2, R + 27, (-13.0, -5.1, 2.5), (-12.3, -5.55, 2.6), (0, -5.3, 1.8), (0, -5.55, 1.8), 24),
        # recovery, dissipation and cleanup: behind the dragon's left shoulder, far
        # enough back that the whole dragon stays in frame, the target beyond it
        (R + 28, END, (-13.5, 5.8, 4.4), (-12.2, 4.5, 4.0), (0, -5.0, 1.5), (0, -5.2, 1.5), 24),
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


def key_camera(col):
    sc = bpy.context.scene
    cam = link(bpy.data.objects.new("ShowCam", bpy.data.cameras.new("ShowCam")), col)
    sc.camera = cam
    cam.data.sensor_width = 36
    cam.data.clip_end = 800
    rng = random.Random(3)
    seeds = [rng.uniform(0, 100) for _ in range(4)]
    beats = ((B["release"], 1.2, 6), (B["impact"], 2.2, 9))
    sh = shots()
    for f0, f1, c0, c1, l0, l1, lens in sh:
        for f in range(f0, f1 + 1):
            t = (f - f0) / max(f1 - f0, 1)
            e = t * t * (3 - 2 * t)
            c = Vector(c0).lerp(Vector(c1), e)
            look = Vector(l0).lerp(Vector(l1), e)
            amp = 0.15
            for beat, strength, decay in beats:
                if f >= beat:
                    amp += strength * math.exp(-(f - beat) / decay)
            n1 = math.sin(f * 0.9 + seeds[0]) + 0.5 * math.sin(f * 2.3 + seeds[1])
            n2 = math.sin(f * 1.1 + seeds[2]) + 0.5 * math.sin(f * 2.9 + seeds[3])
            look = look + Vector((n1, 0, n2)) * amp * 0.05
            cam.location = c
            cam.rotation_euler = (look - c).to_track_quat("-Z", "Y").to_euler()
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_euler", frame=f)
            cam.data.lens = lens
            cam.data.keyframe_insert("lens", frame=f)
    hold_cuts((cam, cam.data), [s[0] for s in sh[1:]])
    return cam


def render_settings():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 10
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = 40
    sc.render.fps = B["fps"]
    sc.frame_start, sc.frame_end = 1, B["end"]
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
    p.add_argument("--blend", default=None)
    p.add_argument("--out", default=None)
    p.add_argument("--stills", default=None)
    p.add_argument("--frames", default="60")
    p.add_argument("--percent", type=int, default=None)
    p.add_argument("--samples", type=int, default=None)
    a = p.parse_args(argv)
    if a.blend:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    sc = bpy.context.scene
    if a.stills:
        if a.percent:
            sc.render.resolution_percentage = a.percent
        if a.samples:
            sc.cycles.samples = a.samples
        stills(a.stills, [int(x) for x in a.frames.split(",")])
        return
    col = bpy.data.collections.new("Arena")
    sc.collection.children.link(col)
    dragon_material()
    ground(col)
    rocks(col)
    world_and_lights(col)
    key_camera(col)
    render_settings()
    if a.out:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.out))
        log(f"saved {a.out}")


if __name__ == "__main__":
    main()
