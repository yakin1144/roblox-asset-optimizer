"""
rbx_cinematic.py - Set up and render Roblox-style animated videos in Blender
(YouTube episodes, Shorts/TikTok, trailers).

Subcommands
  setup   one-shot "make it look pro": format preset, colour management,
          motion blur, 3-point lighting around the subject, sky/world,
          Roblox plastic look, camera with depth of field + optional
          handheld shake
  shot    add a named camera shot (wide / medium / close / over-shoulder /
          low-hero / orbit / dolly-in) aimed at a subject, bound to a
          frame range with a timeline marker, so cuts happen automatically
  render  render the frame range to an MP4 (H.264, yuv420p, optional audio)

  blender -b ep1.blend -P rbx_cinematic.py -- setup --preset shorts --subject R15_Body --shake 0.4
  blender -b ep1.blend -P rbx_cinematic.py -- shot --type close --subject R15_Body --start 1 --end 48
  blender -b ep1.blend -P rbx_cinematic.py -- render --out ep1.mp4 --audio voice.wav
"""

import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile

import bpy
from mathutils import Vector

PRESETS = {
    "youtube": (1920, 1080),   # 16:9
    "4k":      (3840, 2160),
    "shorts":  (1080, 1920),   # 9:16 Shorts / TikTok / Reels
    "square":  (1080, 1080),
}

# shot type: (distance in subject-heights, height factor, lens mm, yaw deg)
SHOTS = {
    "wide":          (4.0, 0.55, 24, 25),
    "medium":        (1.9, 0.75, 35, 20),
    "close":         (0.9, 0.9, 50, 15),
    "extreme-close": (0.45, 0.92, 85, 10),
    "over-shoulder": (1.4, 0.95, 40, 160),
    "low-hero":      (1.6, 0.15, 24, 30),
    "orbit":         (2.2, 0.7, 35, 0),
    "dolly-in":      (2.6, 0.75, 35, 15),
}


def log(m):
    print(f"[rbx-cine] {m}", flush=True)


def subject_bounds(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def get_subject(name):
    if name:
        return bpy.data.objects[name]
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise SystemExit("No mesh to frame - pass --subject")
    return max(meshes, key=lambda o: len(o.data.vertices))


def pick_engine(scene, want):
    if want == "cycles":
        scene.render.engine = "CYCLES"
        return "CYCLES"
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = eng
            return eng
        except TypeError:
            continue
    scene.render.engine = "CYCLES"
    return "CYCLES"


def aim(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def add_area(name, loc, target, energy, size, color):
    data = bpy.data.lights.get(name) or bpy.data.lights.new(name, "AREA")
    data.energy, data.size, data.color = energy, size, color
    obj = bpy.data.objects.get(name) or bpy.data.objects.new(name, data)
    if obj.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(obj)
    obj.location = loc
    aim(obj, target)
    return obj


def roblox_plastic(obj):
    """Roblox SmoothPlastic look: soft roughness, a little clearcoat sheen."""
    for slot in obj.material_slots:
        m = slot.material
        if not (m and m.use_nodes):
            continue
        b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if b is None:
            continue
        b.inputs["Roughness"].default_value = 0.42
        for key in ("Coat Weight", "Clearcoat"):
            if key in b.inputs:
                b.inputs[key].default_value = 0.15
                break


def setup(a):
    scene = bpy.context.scene
    w, h = PRESETS[a.preset]
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.resolution_percentage = 100
    scene.render.fps = a.fps
    eng = pick_engine(scene, a.engine)
    log(f"engine {eng}, {w}x{h} @ {a.fps}fps")

    # colour: AgX (Blender 4+) gives filmic highlights; punchy look for Roblox
    vs = scene.view_settings
    try:
        vs.view_transform = "AgX"
        vs.look = "AgX - Punchy"
    except TypeError:
        vs.view_transform = "Filmic"
    vs.exposure = 0.0

    # motion blur at a 180-degree shutter: the single biggest "cinematic" tell
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.5

    if eng == "CYCLES":
        scene.cycles.samples = a.samples
        scene.cycles.use_denoising = True
    else:
        ee = scene.eevee
        for attr, val in (("taa_render_samples", a.samples), ("use_gtao", True),
                          ("use_shadows", True), ("use_raytracing", True)):
            if hasattr(ee, attr):
                setattr(ee, attr, val)

    subj = get_subject(a.subject)
    lo, hi = subject_bounds(subj)
    centre = (lo + hi) / 2
    height = max(hi.z - lo.z, 0.1)
    focus = Vector((centre.x, centre.y, lo.z + height * 0.8))

    # 3-point lighting: warm key 45deg, cool soft fill, strong rim from behind
    d = height * 2.2
    add_area("Key", centre + Vector((-d * 0.8, -d, height * 1.4)), focus, 420 * height ** 2, height * 1.2, (1.0, 0.93, 0.85))
    add_area("Fill", centre + Vector((d, -d * 0.6, height * 0.6)), focus, 110 * height ** 2, height * 2.0, (0.8, 0.88, 1.0))
    add_area("Rim", centre + Vector((d * 0.3, d * 1.1, height * 1.6)), focus, 650 * height ** 2, height * 0.8, (0.85, 0.92, 1.0))

    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    bg = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.42, 0.6, 0.9, 1)   # Roblox-ish sky blue
    bg.inputs["Strength"].default_value = a.sky

    if not a.keep_materials:
        roblox_plastic(subj)

    cam = scene.camera
    if cam is None:
        cam = bpy.data.objects.new("MainCam", bpy.data.cameras.new("MainCam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        shot_params(cam, "medium", centre, lo, height)
    cam.data.dof.use_dof = a.dof > 0
    if a.dof > 0:
        cam.data.dof.focus_object = subj
        cam.data.dof.aperture_fstop = a.dof
    cam.data.sensor_width = 36
    if a.shake > 0:
        shake(cam, a.shake)
    log(f"lit '{subj.name}' (height {height:.2f}), camera '{cam.name}'")


def shake(cam, strength):
    """Handheld camera: noise modifiers on rotation (subtle at 0.3, rough at 1)."""
    if cam.animation_data is None or cam.animation_data.action is None:
        cam.keyframe_insert("rotation_euler", frame=bpy.context.scene.frame_start)
    from_fc = fcurves_of(cam.animation_data.action)
    for fc in from_fc:
        if fc.data_path != "rotation_euler":
            continue
        for m in [m for m in fc.modifiers if m.type == "NOISE"]:
            fc.modifiers.remove(m)
        n = fc.modifiers.new("NOISE")
        n.scale = 28 + fc.array_index * 7          # different rhythm per axis
        n.strength = math.radians(1.2) * strength * (0.5 if fc.array_index == 1 else 1)
        n.phase = 13 * (fc.array_index + 1)
        n.blend_type = "ADD"


def fcurves_of(action):
    if hasattr(action, "layers") and len(getattr(action, "layers", [])):
        out = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    out.extend(bag.fcurves)
        return out
    return list(action.fcurves)


def shot_params(cam, kind, centre, lo, height, yaw_offset=0.0):
    dist, hf, lens, yaw = SHOTS[kind]
    yaw = math.radians(yaw + yaw_offset)
    target = Vector((centre.x, centre.y, lo.z + height * (0.85 if kind in ("close", "extreme-close") else 0.6)))
    scene = bpy.context.scene
    aspect = scene.render.resolution_x / scene.render.resolution_y
    # vertical frames (Shorts/TikTok): get closer so the subject fills the
    # frame, and aim a bit low so the subject sits in the upper-middle third
    portrait = aspect < 1
    r = dist * height * (50 / max(lens, 1)) ** 0.35 * 1.6 * (0.62 if portrait else 1.0)
    if portrait:
        target = target - Vector((0, 0, height * 0.12))
    cam.location = target + Vector((math.sin(yaw) * r, -math.cos(yaw) * r, 0))
    cam.location.z = lo.z + height * hf + (0 if kind != "low-hero" else 0.05)
    cam.data.lens = lens
    aim(cam, target)
    return target


def shot(a):
    scene = bpy.context.scene
    subj = get_subject(a.subject)
    lo, hi = subject_bounds(subj)
    centre = (lo + hi) / 2
    height = max(hi.z - lo.z, 0.1)
    name = a.name or f"Shot_{a.type}_{a.start}"
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    scene.collection.objects.link(cam)
    target = shot_params(cam, a.type, centre, lo, height, a.yaw)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = subj
    cam.data.dof.aperture_fstop = 2.8 if a.type in ("close", "extreme-close") else 4.0

    if a.type == "orbit":
        piv = bpy.data.objects.new(name + "_Pivot", None)
        scene.collection.objects.link(piv)
        piv.location = target
        cam.parent = piv
        cam.matrix_parent_inverse = piv.matrix_world.inverted()
        piv.rotation_euler = (0, 0, 0)
        piv.keyframe_insert("rotation_euler", frame=a.start)
        piv.rotation_euler = (0, 0, math.radians(a.orbit))
        piv.keyframe_insert("rotation_euler", frame=a.end)
        for fc in fcurves_of(piv.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "SINE"
                kp.easing = "EASE_IN_OUT"
    elif a.type == "dolly-in":
        start = cam.location.copy()
        cam.keyframe_insert("location", frame=a.start)
        cam.location = start.lerp(target, 0.45)
        cam.keyframe_insert("location", frame=a.end)
        for fc in fcurves_of(cam.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "SINE"
                kp.easing = "EASE_OUT"
    if a.shake > 0:
        shake(cam, a.shake)

    # Bind camera to a marker = automatic cut at a.start
    m = scene.timeline_markers.new(name, frame=a.start)
    m.camera = cam
    if a.start == scene.frame_start or scene.camera is None:
        scene.camera = cam
    log(f"shot '{name}' ({a.type}) frames {a.start}-{a.end}")


def render(a):
    scene = bpy.context.scene
    if a.start is not None:
        scene.frame_start = a.start
    if a.end is not None:
        scene.frame_end = a.end
    if a.percent:
        scene.render.resolution_percentage = a.percent
    if a.samples and scene.render.engine == "CYCLES":
        scene.cycles.samples = a.samples
    tmp = tempfile.mkdtemp(prefix="rbxcine_")
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(tmp, "f_")
    log(f"rendering {scene.frame_start}-{scene.frame_end} "
        f"({scene.frame_end - scene.frame_start + 1} frames) with {scene.render.engine}")
    bpy.ops.render.render(animation=True)
    fps = scene.render.fps / scene.render.fps_base
    cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", f"{fps:g}",
           "-start_number", str(scene.frame_start), "-i", os.path.join(tmp, "f_%04d.png")]
    if a.audio:
        cmd += ["-i", a.audio, "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast" if not a.best else "slow", "-crf", str(a.crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.abspath(a.out)]
    subprocess.run(cmd, check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    log(f"wrote {a.out}")


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    p = argparse.ArgumentParser()
    p.add_argument("--blend", default=None)
    p.add_argument("--save", default=None, help="save the .blend here after setup/shot")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("setup")
    s.add_argument("--preset", choices=list(PRESETS), default="youtube")
    s.add_argument("--fps", type=int, default=30)
    s.add_argument("--engine", choices=["eevee", "cycles"], default="eevee")
    s.add_argument("--samples", type=int, default=64)
    s.add_argument("--subject", default=None)
    s.add_argument("--dof", type=float, default=4.0, help="f-stop; 0 = off")
    s.add_argument("--shake", type=float, default=0.0, help="handheld shake 0-1")
    s.add_argument("--sky", type=float, default=0.6)
    s.add_argument("--keep-materials", action="store_true")

    sh = sub.add_parser("shot")
    sh.add_argument("--type", choices=list(SHOTS), required=True)
    sh.add_argument("--subject", default=None)
    sh.add_argument("--start", type=int, required=True)
    sh.add_argument("--end", type=int, required=True)
    sh.add_argument("--name", default=None)
    sh.add_argument("--yaw", type=float, default=0.0, help="rotate shot around subject (deg)")
    sh.add_argument("--orbit", type=float, default=90.0, help="orbit degrees")
    sh.add_argument("--shake", type=float, default=0.0)

    r = sub.add_parser("render")
    r.add_argument("--out", required=True)
    r.add_argument("--start", type=int, default=None)
    r.add_argument("--end", type=int, default=None)
    r.add_argument("--percent", type=int, default=None, help="resolution %% for drafts")
    r.add_argument("--samples", type=int, default=None)
    r.add_argument("--audio", default=None)
    r.add_argument("--crf", type=int, default=18)
    r.add_argument("--best", action="store_true", help="slow preset, best quality")

    a = p.parse_args(argv)
    if a.blend:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    {"setup": setup, "shot": shot, "render": render}[a.cmd](a)
    if a.save or (a.blend and a.cmd != "render"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.save or a.blend))


if __name__ == "__main__":
    main()
