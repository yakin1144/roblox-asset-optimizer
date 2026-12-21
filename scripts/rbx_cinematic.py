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
  render  render the frame range to an MP4 (H.264, yuv420p, optional audio),
          optional anime impact frames, vignette, GIF copy and kept PNG frames.
          Uses a GPU when there is one. With --frames-dir a stopped render
          resumes where it left off (delete frames to redo just those).

VFX for the video: bake them with rbx_fx3d.py (same settings as your Roblox
ParticleEmitters) before rendering. Use --look night and --bloom so glows pop.

  blender -b ep1.blend -P rbx_cinematic.py -- setup --preset shorts --subject R15_Body --shake 0.4
  blender -b ep1.blend -P rbx_cinematic.py -- shot --type close --subject R15_Body --start 1 --end 48
  blender -b ep1.blend -P rbx_cinematic.py -- render --out ep1.mp4 --audio voice.wav
  blender -b fx.blend -P rbx_cinematic.py -- setup --look night --bloom 0.8 --focus HeroFocus
  blender -b fx.blend -P rbx_cinematic.py -- render --out show.mp4 --impact-frames 80,131 --gif show.gif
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


def add_bloom(scene, strength, threshold=1.0, size=0.6):
    """Compositor bloom (Glare node) on the CPU so it also works headless."""
    if hasattr(scene.render, "compositor_device"):
        scene.render.compositor_device = "CPU"
    scene.render.use_compositing = True
    if hasattr(scene, "compositing_node_group"):          # Blender 5.x
        ng = scene.compositing_node_group
        if ng is None:
            ng = bpy.data.node_groups.new("Compositor", "CompositorNodeTree")
            scene.compositing_node_group = ng
        ng.nodes.clear()
        if not any(i.item_type == "SOCKET" and i.in_out == "OUTPUT" for i in ng.interface.items_tree):
            ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        out = ng.nodes.new("NodeGroupOutput")
        gl.inputs["Type"].default_value = "Bloom"
        gl.inputs["Threshold"].default_value = threshold
        gl.inputs["Strength"].default_value = strength
        gl.inputs["Size"].default_value = size
        ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
        ng.links.new(gl.outputs[0], out.inputs[0])
    else:                                                # Blender 4.x
        scene.use_nodes = True
        nt = scene.node_tree
        nt.nodes.clear()
        rl = nt.nodes.new("CompositorNodeRLayers")
        gl = nt.nodes.new("CompositorNodeGlare")
        comp = nt.nodes.new("CompositorNodeComposite")
        for t in ("BLOOM", "FOG_GLOW"):
            try:
                gl.glare_type = t
                break
            except TypeError:
                continue
        gl.threshold = threshold
        gl.mix = min(max(strength - 1.0, -1.0), 1.0)
        gl.size = 8
        nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
        nt.links.new(gl.outputs[0], comp.inputs["Image"])
    log(f"bloom {strength}")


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
    vs.exposure = a.exposure

    # motion blur at a 180-degree shutter: the single biggest "cinematic" tell
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.5
    if hasattr(scene.render, "motion_blur_position"):
        scene.render.motion_blur_position = "START"   # no smear across camera cuts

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

    # 3-point lighting: warm key 45deg, cool soft fill, strong rim from behind.
    # night: dim cool key, almost no fill, strong blue rim: VFX glow carries the shot
    d = height * 2.2
    if a.look != "keep":
        night = a.look == "night"
        add_area("Key", centre + Vector((-d * 0.8, -d, height * 1.4)), focus,
                 (60 if night else 420) * height ** 2, height * 1.2,
                 (0.62, 0.72, 1.0) if night else (1.0, 0.93, 0.85))
        add_area("Fill", centre + Vector((d, -d * 0.6, height * 0.6)), focus,
                 (18 if night else 110) * height ** 2, height * 2.0, (0.8, 0.88, 1.0))
        add_area("Rim", centre + Vector((d * 0.3, d * 1.1, height * 1.6)), focus,
                 (900 if night else 650) * height ** 2, height * 0.8,
                 (0.55, 0.68, 1.0) if night else (0.85, 0.92, 1.0))
        if scene.world is None:
            scene.world = bpy.data.worlds.new("World")
        scene.world.use_nodes = True
        bg = next((n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"), None)
        if bg is not None:
            bg.inputs["Color"].default_value = (0.012, 0.016, 0.04, 1) if night else (0.42, 0.6, 0.9, 1)
            bg.inputs["Strength"].default_value = a.sky
    if a.bloom > 0:
        add_bloom(scene, a.bloom, a.bloom_threshold)

    if not a.keep_materials:
        roblox_plastic(subj)

    cam = scene.camera
    if cam is None:
        cam = bpy.data.objects.new("MainCam", bpy.data.cameras.new("MainCam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        shot_params(cam, "medium", centre, lo, height)
    if not a.keep_camera:
        cam.data.dof.use_dof = a.dof > 0
        if a.dof > 0:
            cam.data.dof.focus_object = bpy.data.objects[a.focus] if a.focus else subj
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


def use_gpu(scene, want="auto"):
    """Cycles on the GPU when there is one (OptiX/CUDA/HIP/Metal/oneAPI), else CPU."""
    if scene.render.engine != "CYCLES" or want == "cpu":
        return False
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except KeyError:
        return False
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        (getattr(prefs, "refresh_devices", None) or prefs.get_devices)()
        devs = [d for d in prefs.devices if d.type == kind]
        if devs:
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            log(f"GPU render: {kind} ({', '.join(d.name for d in devs)})")
            return True
    log("no GPU found: rendering on the CPU" + (" (asked for --device gpu)" if want == "gpu" else ""))
    return False


def png_complete(path):
    """True if a PNG was fully written (ends with the IEND chunk)."""
    try:
        with open(path, "rb") as fh:
            fh.seek(-12, os.SEEK_END)
            return fh.read(12)[4:8] == b"IEND"
    except OSError:
        return False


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
    use_gpu(scene, a.device)
    if a.frames_dir:
        # frames go straight into the kept folder; a stopped render resumes
        # where it left off (finished frames are skipped, half-written ones redone)
        frames = os.path.abspath(a.frames_dir)
        if a.fresh:
            shutil.rmtree(frames, ignore_errors=True)
        os.makedirs(frames, exist_ok=True)
        for fn in os.listdir(frames):
            if fn.startswith("f_") and fn.endswith(".png") and not png_complete(os.path.join(frames, fn)):
                os.remove(os.path.join(frames, fn))
        scene.render.use_overwrite = False
        scene.render.use_placeholder = False
    else:
        frames = tempfile.mkdtemp(prefix="rbxcine_")
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(frames, "f_")
    todo = [f for f in range(scene.frame_start, scene.frame_end + 1)
            if not os.path.exists(os.path.join(frames, f"f_{f:04d}.png"))]
    w = scene.render.resolution_x * scene.render.resolution_percentage // 100
    h = scene.render.resolution_y * scene.render.resolution_percentage // 100
    log(f"rendering {scene.frame_start}-{scene.frame_end}: {len(todo)} frames to go, "
        f"{w}x{h}, {scene.render.engine}" + (f" {scene.cycles.samples} spp" if scene.render.engine == "CYCLES" else ""))
    if todo:
        bpy.ops.render.render(animation=True)
    fps = scene.render.fps / scene.render.fps_base
    vf = post_filters(a, scene.frame_start, scene.frame_end, fps)
    cmd = ["ffmpeg", "-v", "error", "-y", "-framerate", f"{fps:g}",
           "-start_number", str(scene.frame_start), "-i", os.path.join(frames, "f_%04d.png")]
    if a.audio:
        cmd += ["-i", a.audio, "-c:a", "aac", "-b:a", "192k", "-shortest"]
        if a.fade_out:
            dur = (scene.frame_end - scene.frame_start + 1) / fps
            cmd += ["-af", f"afade=t=out:st={dur - a.fade_out / fps:.3f}:d={a.fade_out / fps:.3f}"]
    if vf:
        cmd += ["-vf", vf]
    cmd += ["-frames:v", str(scene.frame_end - scene.frame_start + 1),
            "-c:v", "libx264", "-preset", "veryfast" if not a.best else "slow", "-crf", str(a.crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", os.path.abspath(a.out)]
    subprocess.run(cmd, check=True)
    log(f"wrote {a.out}")
    if a.gif:
        make_gif(os.path.abspath(a.out), os.path.abspath(a.gif), a.gif_width, a.gif_fps)
    if a.frames_dir:
        log(f"frames kept in {frames}")
    else:
        shutil.rmtree(frames, ignore_errors=True)


def post_filters(a, first, last=None, fps=30.0):
    """ffmpeg filters: anime impact frames (frame 1 inverted, then high-contrast
    black and white), a soft vignette and fades from/to black."""
    parts = []
    for item in (a.impact_frames or "").split(","):
        if not item.strip():
            continue
        f, _, n = item.partition(":")
        i0 = int(f) - first
        n = int(n or 2)
        rng = f"between(n,{i0},{i0 + n - 1})"
        parts.append(f"hue=s=0:enable='{rng}'")
        parts.append(f"eq=contrast=3.2:brightness=0.08:enable='{rng}'")
        parts.append(f"negate=enable='eq(n,{i0})'")
    if a.vignette > 0:
        parts.append(f"vignette=angle={a.vignette:.3f}")
    if getattr(a, "fade_in", 0):
        parts.append(f"fade=t=in:st=0:d={a.fade_in / fps:.3f}")
    if getattr(a, "fade_out", 0) and last is not None:
        n = last - first + 1
        parts.append(f"fade=t=out:st={(n - a.fade_out) / fps:.3f}:d={a.fade_out / fps:.3f}")
    # H.264 + yuv420p needs even width and height (e.g. --percent 33 or 67 gives odd sizes)
    parts.append("crop=trunc(iw/2)*2:trunc(ih/2)*2")
    return ",".join(parts)


def make_gif(video, out, width=640, fps=15):
    """Two-pass palette GIF (README / Discord friendly)."""
    vf = (f"fps={fps},scale={width}:-1:flags=lanczos,split[s0][s1];"
          f"[s0]palettegen=max_colors=200:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=3")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", vf, "-loop", "0", out], check=True)
    log(f"wrote {out} ({os.path.getsize(out) / 1e6:.1f} MB)")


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
    s.add_argument("--look", choices=["day", "night", "keep"], default="day",
                   help="day: 3-point + sky; night: moonlit rim, dark sky (VFX pop); keep: scene's own lights")
    s.add_argument("--bloom", type=float, default=0.0, help="compositor bloom strength (0 = off, 0.5-1 typical)")
    s.add_argument("--bloom-threshold", type=float, default=1.0)
    s.add_argument("--focus", default=None, help="DOF focus object (e.g. an Empty parented to the head)")
    s.add_argument("--exposure", type=float, default=0.0)
    s.add_argument("--keep-camera", action="store_true",
                   help="leave the scene camera's DOF/lens alone (already animated)")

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
    r.add_argument("--impact-frames", default=None,
                   help="anime impact frames, e.g. 80,131:3 (frame[:count], default 2 frames)")
    r.add_argument("--vignette", type=float, default=0.0, help="vignette angle, 0.3-0.6 subtle")
    r.add_argument("--fade-in", type=int, default=0, help="fade from black over N frames")
    r.add_argument("--fade-out", type=int, default=0, help="fade video and audio to black over the last N frames")
    r.add_argument("--gif", default=None, help="also write a GIF here")
    r.add_argument("--gif-width", type=int, default=640)
    r.add_argument("--gif-fps", type=int, default=15)
    r.add_argument("--frames-dir", default=None,
                   help="render the PNG frames into this folder and keep them; re-running resumes")
    r.add_argument("--fresh", action="store_true", help="with --frames-dir: delete old frames first")
    r.add_argument("--device", choices=["auto", "gpu", "cpu"], default="auto",
                   help="Cycles device: auto uses a GPU when one is found")

    a = p.parse_args(argv)
    if a.blend:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    {"setup": setup, "shot": shot, "render": render}[a.cmd](a)
    if a.save or (a.blend and a.cmd != "render"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.save or a.blend))


if __name__ == "__main__":
    main()
