"""
rbx_fx3d.py - Bake Roblox-style VFX into a Blender scene for rendered videos
(trailers, thumbnails, YouTube/Shorts).

Effects are written in a JSON spec that uses Roblox ParticleEmitter property
names and units: studs, seconds, degrees, NumberSequence / ColorSequence
keypoints, so numbers can move between a Studio config and a render. Some
types and keys exist only here (crystals, debris, camera_fade, ...); a game
config only matches a render where a test compares them (tests/shared/).
Everything is baked to keyframes and per-frame meshes, so the saved .blend
renders anywhere (Cycles or EEVEE) with no add-ons.

Effect types
  emitter    ParticleEmitter: Rate (+ rate_keys), Emit bursts, Lifetime, Speed,
             SpreadAngle, EmissionDirection, Shape/ShapeSize/ShapeStyle/
             ShapeInOut/ShapePartial, Acceleration, Drag, Size, Transparency,
             Color, Brightness, LightEmission, Rotation, RotSpeed, Squash,
             ZOffset, Orientation, LockedToPart, VelocityInheritance, Flipbook*.
             Texture = a sheet from rbx_vfx.py (its .json sidecar gives the grid)
             or any single PNG. Render only: "camera_fade": [near, far] studs
             fades particles that come close to the lens (ambient embers that
             would show as big blurred dots).
  trail      Trail between two attachments (sword swipes, dash streaks)
  lightning  procedural camera-facing bolts crackling around an attachment, or
             jumping between "points" (attachments, e.g. body sockets) with
             "max_length"; "emit": [[frame, n]] for strikes on given frames
  ring       expanding shockwave ring (flat on the ground, facing camera or tilted)
  crescent   flying energy slash wave with afterimages
  pillar     energy column (power-up / beam of light)
  debris     rock chunks that float up, blast out and bounce (real geometry);
             "glow": "#hex" (+ glow_strength, glow_keys) for hot rocks;
             "end_frame" + "end": "sink" | "shrink" (end_time, end_spread)
             so they leave instead of staying for the rest of the shot
  light      point light with intensity keys + flicker (the glow that VFX casts)
  outline    glowing silhouette on a mesh (Roblox Highlight look) with keys
  beam       Roblox Beam between two attachments: Width0/Width1, Segments,
             CurveSize0/1, Texture + TextureLength/TextureMode/TextureSpeed,
             Color/Transparency along the length, FaceCamera, ZOffset; plus
             head_keys/tail_keys (shoot out, retract), width_keys, wobble,
             soft_ends (studs faded at both ends of the visible part)
  decal      flat textured quad (ground rune, frost cracks, scorch): size,
             spin, fade keys; a flipbook sheet plays once over flip_frames,
             up to its fullest cell, and holds that cell so the decal stays
             until alpha_keys fade it ("flip_to": "end" plays every cell,
             for sheets that are meant to vanish)
  crystals   ice crystal spikes (real geometry) that erupt in a cluster, ring
             or line with overshoot, glow, then shatter or sink
  orbiters   crystal shards orbiting an attachment, with glowing streaks;
             "shape": [width, length] of each shard (default [0.45, 1.4])
  material_keys  key a material input over time (tier glow on a model)

Vectors use Roblox axes unless the spec says "axes": "blender":
X = right, Y = up, Z = back (-Z = forward, the way the rig faces).
Attachments: {"point": [x, y, z]}, {"bone": "LowerTorso", "offset": [..]},
{"object": "Sword", "local": [..]}, {"path": {"from": <attachment>,
"frame": 120, "velocity": [0, 0, -60], "until": 130}} (a projectile: it
leaves <attachment> at "frame" and stops at "until"), {"lerp": [<a>, <b>], "t": 0.5},
{"orbit": {"center": <a>, "radius": 4, "speed": 120, "phase": 0, "lift": 1}}.
Add "height": h to any attachment to pin it h studs above the ground.

  blender -b scene.blend -P rbx_fx3d.py -- --spec fx.json --save scene_fx.blend
  blender -b -P rbx_fx3d.py -- --blend scene.blend --spec fx.json --preview 80 --out f80.png
  blender -b -P rbx_fx3d.py -- --blend scene.blend --clear

Billboards are baked to face the scene camera: re-run after changing it.

Clean checks: "clean_checks": [{"frame": 318, "allow": ["Aura", "Rune"],
"label": "breath cleanup"}] in the spec fails the bake if any effect whose
name does not start with an allowed prefix still shows on that frame
(particles with alpha left, visible objects, lights above 1 W). Use it to
prove that everything an ability starts also ends. --report writes the result.
"""

import argparse
import colorsys
import json
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
STUD = 0.28
PREFIX = "RbxFX"


def log(m):
    print(f"[rbx-fx3d] {m}", flush=True)


# --------------------------------------------------------------------------- #
# values: ranges, sequences, colours, keys
# --------------------------------------------------------------------------- #

def nrange(v, default=0.0):
    """NumberRange: number or [min, max]."""
    if v is None:
        return (default, default)
    if isinstance(v, (int, float)):
        return (float(v), float(v))
    return (float(v[0]), float(v[-1]))


def rnd(rng, r):
    return r[0] + (r[1] - r[0]) * rng.random()


class NumSeq:
    """NumberSequence: number, or [[t, value], ...] / [[t, value, envelope], ...]."""

    def __init__(self, v, default=0.0):
        if v is None:
            v = default
        if isinstance(v, (int, float)):
            self.k = [(0.0, float(v), 0.0), (1.0, float(v), 0.0)]
        else:
            self.k = [(float(p[0]), float(p[1]), float(p[2]) if len(p) > 2 else 0.0) for p in v]
            self.k.sort()
            if self.k[0][0] > 0:
                self.k.insert(0, (0.0,) + self.k[0][1:])
            if self.k[-1][0] < 1:
                self.k.append((1.0,) + self.k[-1][1:])

    def at(self, t, u=0.0):
        """u in [-1, 1] picks a value inside each keypoint's envelope."""
        k = self.k
        t = min(max(t, 0.0), 1.0)
        for i in range(len(k) - 1):
            t0, v0, e0 = k[i]
            t1, v1, e1 = k[i + 1]
            if t <= t1:
                f = 0.0 if t1 <= t0 else (t - t0) / (t1 - t0)
                return (v0 + u * e0) * (1 - f) + (v1 + u * e1) * f
        return k[-1][1] + u * k[-1][2]


def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def color3(v):
    """'#rrggbb', [r, g, b] (0-1 or 0-255) -> linear RGB tuple."""
    if isinstance(v, str):
        h = v.lstrip("#")
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    else:
        rgb = [float(x) for x in v[:3]]
        if max(rgb) > 1.0:
            rgb = [x / 255 for x in rgb]
    return tuple(srgb_to_lin(x) for x in rgb)


class ColSeq:
    """ColorSequence: colour, or [[t, colour], ...]."""

    def __init__(self, v, default="#ffffff"):
        if v is None:
            v = default
        if isinstance(v, str) or (isinstance(v, (list, tuple)) and len(v) in (3, 4)
                                  and all(isinstance(x, (int, float)) for x in v)):
            c = color3(v)
            self.k = [(0.0, c), (1.0, c)]
        else:
            self.k = sorted((float(p[0]), color3(p[1])) for p in v)
            if self.k[0][0] > 0:
                self.k.insert(0, (0.0, self.k[0][1]))
            if self.k[-1][0] < 1:
                self.k.append((1.0, self.k[-1][1]))

    def at(self, t):
        k = self.k
        t = min(max(t, 0.0), 1.0)
        for i in range(len(k) - 1):
            t0, c0 = k[i]
            t1, c1 = k[i + 1]
            if t <= t1:
                f = 0.0 if t1 <= t0 else (t - t0) / (t1 - t0)
                return tuple(a * (1 - f) + b * f for a, b in zip(c0, c1))
        return k[-1][1]


class Keys:
    """[[frame, value], ...] piecewise linear over frames; number = constant."""

    def __init__(self, v, default=1.0):
        if v is None:
            v = default
        if isinstance(v, (int, float)):
            self.k = [(-1e9, float(v)), (1e9, float(v))]
        else:
            self.k = sorted((float(a), float(b)) for a, b in v)

    def at(self, f):
        k = self.k
        if f <= k[0][0]:
            return k[0][1]
        for i in range(len(k) - 1):
            f0, v0 = k[i]
            f1, v1 = k[i + 1]
            if f <= f1:
                t = 0.0 if f1 <= f0 else (f - f0) / (f1 - f0)
                return v0 + (v1 - v0) * t
        return k[-1][1]


def ease_out(t, p=3.0):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** p


# --------------------------------------------------------------------------- #
# context: units, axes, camera and attachment sampling
# --------------------------------------------------------------------------- #

COMPOSITE = ("path", "lerp", "orbit")     # attachments computed from other attachments
ATT_KEYS = ("attach", "attach0", "attach1", "target")


def att_deps(a):
    if not isinstance(a, dict):
        return []
    if "path" in a:
        return [a["path"]["from"]]
    if "lerp" in a:
        return list(a["lerp"])
    if "orbit" in a:
        return [a["orbit"]["center"]]
    return []


class Ctx:
    def __init__(self, spec, spec_dir):
        self.scene = bpy.context.scene
        self.spec = spec
        self.spec_dir = spec_dir
        self.fps = self.scene.render.fps / self.scene.render.fps_base
        rig = next((o for o in bpy.data.objects if o.type == "ARMATURE" and o.get("rbx_rig")), None)
        self.stud = float(spec.get("stud", rig.get("stud", STUD) if rig else STUD))
        self.blender_axes = spec.get("axes", "roblox") == "blender"
        fr = spec.get("frames") or [self.scene.frame_start, self.scene.frame_end]
        self.f0, self.f1 = int(fr[0]), int(fr[1])
        cam_name = spec.get("camera")
        self.cam = bpy.data.objects[cam_name] if cam_name else self.scene.camera
        if self.cam is None:
            raise SystemExit("Scene has no camera: billboards need one to face.")
        self.cam_m = {}
        self.att_cache = {}
        self.pending = []

    # Roblox (x right, y up, z back) -> Blender (char faces -Y, left = +X)
    def vec(self, v, scale=True):
        if v is None:
            return Vector((0, 0, 0))
        x, y, z = (float(a) for a in v)
        out = Vector((x, y, z)) if self.blender_axes else Vector((-x, z, y))
        return out * (self.stud if scale else 1.0)

    def dirv(self, v):
        return self.vec(v, scale=False).normalized()

    def resolve(self, path):
        for base in (self.spec_dir, REPO, os.getcwd()):
            p = os.path.join(base, path)
            if os.path.exists(p):
                return os.path.abspath(p)
        raise SystemExit(f"Texture not found: {path}")

    # ----- sampling -------------------------------------------------------
    def attachment(self, a):
        """Return a key for a sampled attachment (positions filled by sample())."""
        key = json.dumps(a, sort_keys=True)
        if key not in self.att_cache:
            self.att_cache[key] = {"spec": a, "pos": {}}
        return key

    def register(self, a):
        """Register an attachment and everything it is computed from."""
        self.attachment(a)
        for d in att_deps(a):
            self.register(d)

    def _pin(self, a, p):
        if "height" in a:                  # pin to a world height (studs), e.g. 0.05 = on the ground
            p = Vector((p.x, p.y, float(a["height"]) * self.stud))
        return p

    def _world(self, a):
        return self._pin(a, self._world_raw(a))

    def _world_raw(self, a):
        if "point" in a:
            return self.vec(a["point"])
        if "bone" in a:
            arm = bpy.data.objects[a["armature"]] if "armature" in a else next(
                o for o in bpy.data.objects if o.type == "ARMATURE")
            pb = arm.pose.bones[a["bone"]]
            m = arm.matrix_world @ pb.matrix
            p = m.translation.copy()
            if "local" in a:
                p = m @ (Vector(a["local"]) * self.stud)
            return p + self.vec(a.get("offset"))
        if "object" in a:
            o = bpy.data.objects[a["object"]]
            p = o.matrix_world @ (Vector(a.get("local", (0, 0, 0))) * self.stud)
            return p + self.vec(a.get("offset"))
        raise SystemExit(f"Bad attachment {a}")

    def sample(self, sub=1):
        """Evaluate the scene once per frame (and per subframe when asked):
        camera matrices and every attachment that is not a path."""
        frames = range(self.f0 - 2, self.f1 + 2)
        keys = [k for k, v in self.att_cache.items() if not any(c in v["spec"] for c in COMPOSITE)]
        for f in frames:
            for s in range(sub):
                self.scene.frame_set(f, subframe=s / sub)
                t = f + s / sub
                if s == 0:
                    self.cam_m[f] = self.cam.matrix_world.copy()
                for k in keys:
                    self.att_cache[k]["pos"][round(t, 4)] = self._world(self.att_cache[k]["spec"])
        self.sub = sub
        self.scene.frame_set(self.f0)

    def pos(self, key, t):
        """Attachment world position at fractional frame t."""
        entry = self.att_cache[key]
        spec = entry["spec"]
        if "path" in spec:
            pa = spec["path"]
            base = self.pos(self.attachment(pa["from"]), float(pa["frame"]))
            if pa.get("until") is not None:          # projectile stops where it hits
                t = min(t, float(pa["until"]))
            dt = max(t - float(pa["frame"]), 0.0) / self.fps
            v = self.vec(pa.get("velocity"))
            g = self.vec(pa.get("acceleration"))
            return self._pin(spec, base + v * dt + g * (0.5 * dt * dt))
        if "lerp" in spec:
            a, b = spec["lerp"]
            k = float(spec.get("t", 0.5))
            p = self.pos(self.attachment(a), t).lerp(self.pos(self.attachment(b), t), k)
            return self._pin(spec, p + self.vec(spec.get("offset")))
        if "orbit" in spec:
            o = spec["orbit"]
            c = self.pos(self.attachment(o["center"]), t)
            sec = t / self.fps
            ang = math.radians(float(o.get("phase", 0.0)) + float(o.get("speed", 90.0)) * sec)
            n = Vector((0, 0, 1)) if o.get("axis", "up") == "up" else self.dirv(o["axis"])
            tilt = o.get("tilt")
            if tilt:
                n = Matrix.Rotation(math.radians(float(tilt[0])), 3, "X") @ n
                n = Matrix.Rotation(math.radians(float(tilt[1])), 3, "Y") @ n
            u, w = perp_frame(n)
            lift = float(o.get("lift", 0.0)) + float(o.get("bob", 0.0)) * math.sin(
                2 * math.pi * float(o.get("bob_hz", 0.5)) * sec + math.radians(float(o.get("phase", 0.0))))
            p = c + (u * math.cos(ang) + w * math.sin(ang)) * float(o.get("radius", 3.0)) * self.stud
            return self._pin(spec, p + n * lift * self.stud)
        table = entry["pos"]
        step = 1.0 / self.sub
        t = min(max(t, self.f0 - 2), self.f1 + 1)
        a = math.floor(t / step) * step
        b = a + step
        pa_, pb_ = table.get(round(a, 4)), table.get(round(b, 4))
        if pa_ is None:
            return pb_
        if pb_ is None:
            return pa_
        f = (t - a) / step
        return pa_.lerp(pb_, f)

    def vel(self, key, t):
        return (self.pos(key, t + 0.5) - self.pos(key, t - 0.5)) * self.fps

    def cmat(self, f):
        return self.cam_m[f]


# --------------------------------------------------------------------------- #
# per-frame geometry buffer
# --------------------------------------------------------------------------- #

class FrameGeo:
    def __init__(self):
        self.verts, self.faces, self.uvs, self.cols, self.mats = [], [], [], [], []

    def quad(self, corners, uvs, col, mat):
        i = len(self.verts)
        self.verts.extend(corners)
        self.faces.append((i, i + 1, i + 2, i + 3))
        self.uvs.extend(uvs)
        self.cols.extend(col if isinstance(col[0], (list, tuple)) else [col] * 4)
        self.mats.append(mat)

    def strip(self, left, right, cols_l, cols_r, uv_l, uv_r, mat):
        """Ribbon from two point lists (same length) -> quads."""
        for i in range(len(left) - 1):
            self.quad([left[i], right[i], right[i + 1], left[i + 1]],
                      [uv_l[i], uv_r[i], uv_r[i + 1], uv_l[i + 1]],
                      [cols_l[i], cols_r[i], cols_r[i + 1], cols_l[i + 1]], mat)


class Materials:
    """One material per (texture, blend) pair, cached."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.cache = {}
        self.order = []

    def get(self, kind, tex=None, light_influence=0.0, repeat=False):
        key = (kind, tex, round(light_influence, 2), bool(repeat and tex))
        if key not in self.cache:
            self.cache[key] = len(self.order)
            self.order.append(self._make(kind, tex, light_influence, bool(repeat and tex)))
        return self.cache[key]

    def _make(self, kind, tex, li, repeat=False):
        name = f"{PREFIX}_{kind}_" + (os.path.splitext(os.path.basename(tex))[0] if tex else "plain")
        if li > 0:
            name += f"_lit{int(round(li * 100))}"
        if repeat:
            name += "_rep"          # tiling texture (beams scroll their texture along the length)
        old = bpy.data.materials.get(name)
        if old is not None and old.users == 0:
            bpy.data.materials.remove(old)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND"),
                          ("use_backface_culling", False)):
            if hasattr(m, attr):
                try:
                    setattr(m, attr, val)
                except Exception:
                    pass
        for owner in (m, getattr(m, "cycles", None)):
            if owner is not None and hasattr(owner, "emission_sampling"):
                owner.emission_sampling = "NONE"
        nt = m.node_tree
        nt.nodes.clear()
        N = nt.nodes.new
        L = nt.links.new
        out = N("ShaderNodeOutputMaterial")
        out.location = (900, 0)
        attr = N("ShaderNodeVertexColor")
        attr.layer_name = "FXColor"
        attr.location = (-500, -200)
        transp = N("ShaderNodeBsdfTransparent")
        transp.location = (300, 200)
        if kind == "pillar":
            return self._pillar(m, nt, N, L, attr, transp, out)
        if tex:
            img = bpy.data.images.load(tex, check_existing=True)
            img.alpha_mode = "STRAIGHT"
            t = N("ShaderNodeTexImage")
            t.image = img
            t.interpolation = "Linear"
            t.extension = "REPEAT" if repeat else "CLIP"
            t.location = (-500, 150)
            col = N("ShaderNodeVectorMath")
            col.operation = "MULTIPLY"
            L(t.outputs["Color"], col.inputs[0])
            L(attr.outputs["Color"], col.inputs[1])
            alpha = N("ShaderNodeMath")
            alpha.operation = "MULTIPLY"
            L(t.outputs["Alpha"], alpha.inputs[0])
            L(attr.outputs["Alpha"], alpha.inputs[1])
            col_out, a_out = col.outputs[0], alpha.outputs[0]
        else:
            col_out, a_out = attr.outputs["Color"], attr.outputs["Alpha"]
        if kind == "add":
            pre = N("ShaderNodeVectorMath")
            pre.operation = "SCALE"
            L(col_out, pre.inputs[0])
            L(a_out, pre.inputs["Scale"])
            em = N("ShaderNodeEmission")
            em.location = (300, 0)
            L(pre.outputs[0], em.inputs["Color"])
            em.inputs["Strength"].default_value = 1.0
            add = N("ShaderNodeAddShader")
            add.location = (600, 0)
            L(transp.outputs[0], add.inputs[0])
            L(em.outputs[0], add.inputs[1])
            L(add.outputs[0], out.inputs["Surface"])
        else:
            em = N("ShaderNodeEmission")
            em.location = (300, -50)
            L(col_out, em.inputs["Color"])
            surf = em.outputs[0]
            if li > 0:
                dif = N("ShaderNodeBsdfDiffuse")
                L(col_out, dif.inputs["Color"])
                tr = N("ShaderNodeBsdfTranslucent")
                L(col_out, tr.inputs["Color"])
                lit = N("ShaderNodeAddShader")
                L(dif.outputs[0], lit.inputs[0])
                L(tr.outputs[0], lit.inputs[1])
                mix_l = N("ShaderNodeMixShader")
                mix_l.inputs[0].default_value = li
                L(em.outputs[0], mix_l.inputs[1])
                L(lit.outputs[0], mix_l.inputs[2])
                surf = mix_l.outputs[0]
            mix = N("ShaderNodeMixShader")
            mix.location = (600, 0)
            L(a_out, mix.inputs[0])
            L(transp.outputs[0], mix.inputs[1])
            L(surf, mix.inputs[2])
            L(mix.outputs[0], out.inputs["Surface"])
        return m

    def _pillar(self, m, nt, N, L, attr, transp, out):
        """Soft energy column: bright core facing the camera, streaky noise."""
        lw = N("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.5
        inv = N("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        L(lw.outputs["Facing"], inv.inputs[1])
        pw = N("ShaderNodeMath")
        pw.operation = "POWER"
        pw.inputs[1].default_value = 1.6
        L(inv.outputs[0], pw.inputs[0])
        uv = N("ShaderNodeUVMap")
        sc = N("ShaderNodeMapping")
        sc.inputs["Scale"].default_value = (6.0, 0.6, 1.0)
        L(uv.outputs[0], sc.inputs[0])
        noise = N("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 3.0
        noise.inputs["Detail"].default_value = 4.0
        L(sc.outputs[0], noise.inputs["Vector"])
        ramp = N("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.35
        ramp.inputs["From Max"].default_value = 0.75
        ramp.inputs["To Min"].default_value = 0.45
        ramp.inputs["To Max"].default_value = 1.4
        L(noise.outputs["Fac"], ramp.inputs["Value"])
        a1 = N("ShaderNodeMath")
        a1.operation = "MULTIPLY"
        L(pw.outputs[0], a1.inputs[0])
        L(attr.outputs["Alpha"], a1.inputs[1])
        a2 = N("ShaderNodeMath")
        a2.operation = "MULTIPLY"
        L(a1.outputs[0], a2.inputs[0])
        L(ramp.outputs[0], a2.inputs[1])
        pre = N("ShaderNodeVectorMath")
        pre.operation = "SCALE"
        L(attr.outputs["Color"], pre.inputs[0])
        L(a2.outputs[0], pre.inputs["Scale"])
        em = N("ShaderNodeEmission")
        L(pre.outputs[0], em.inputs["Color"])
        add = N("ShaderNodeAddShader")
        L(transp.outputs[0], add.inputs[0])
        L(em.outputs[0], add.inputs[1])
        L(add.outputs[0], out.inputs["Surface"])
        return m


# --------------------------------------------------------------------------- #
# sheets / flipbooks
# --------------------------------------------------------------------------- #

LAYOUTS = {"None": 1, "Grid2x2": 2, "Grid4x4": 4, "Grid8x8": 8}


def sheet_info(ctx, e):
    tex = e.get("Texture") or e.get("sheet")
    if not tex:
        return None, {"grid": 1, "frames": 1}
    path = ctx.resolve(tex)
    meta = {}
    side = os.path.splitext(path)[0] + ".json"
    if os.path.exists(side):
        with open(side) as fh:
            meta = json.load(fh)
    grid = LAYOUTS.get(e.get("FlipbookLayout"), meta.get("grid", 1))
    frames = int(e.get("frames_in_sheet", meta.get("frames", grid * grid)))
    return path, {"grid": grid, "frames": frames, "mode": e.get("FlipbookMode", meta.get("mode", "OneShot")),
                  "fps": float(e.get("FlipbookFramerate", meta.get("framerate", 30))),
                  "start_random": bool(e.get("FlipbookStartRandom", False)), "meta": meta}


_FULLEST = {}


def fullest_cell(path, grid, frames):
    """Index of the sheet cell with the most alpha (where a crack or scorch
    sheet is fully grown). Sheets that grow then fade end on an empty cell;
    holding that one would make a lasting decal vanish."""
    key = (path, grid, frames)
    if key not in _FULLEST:
        img = bpy.data.images.load(path, check_existing=True)
        w, h = img.size
        px = list(img.pixels)          # RGBA floats, bottom row first
        cw, ch = w // grid, h // grid
        best, best_i = -1.0, frames - 1
        for i in range(frames):
            c, r = i % grid, i // grid
            y0 = h - (r + 1) * ch     # flip: row 0 of the sheet is the top
            tot = 0.0
            for y in range(y0, y0 + ch, 4):
                row = y * w
                for x in range(c * cw, (c + 1) * cw, 4):
                    tot += px[(row + x) * 4 + 3]
            if tot > best:
                best, best_i = tot, i
        _FULLEST[key] = best_i
        log(f"sheet {os.path.basename(path)}: fullest cell {best_i} of {frames}")
    return _FULLEST[key]


def cell_uv(idx, grid):
    inset = 0.0015
    c, r = idx % grid, idx // grid
    u0, u1 = c / grid + inset, (c + 1) / grid - inset
    v1, v0 = 1 - r / grid - inset, 1 - (r + 1) / grid + inset
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def flip_index(fb, age, life, start, hashv):
    n = max(fb["frames"], 1)
    if n == 1:
        return 0
    mode = fb["mode"]
    if mode == "OneShot":
        return min(int(age / max(life, 1e-6) * n), n - 1)
    step = int(age * min(fb["fps"], 30.0) + start)
    if mode == "PingPong":
        k = step % (2 * n - 2)
        return k if k < n else 2 * n - 2 - k
    if mode == "Random":
        return (hashv * 7919 + step * 104729) % n
    return step % n


# --------------------------------------------------------------------------- #
# emitters
# --------------------------------------------------------------------------- #

DIRS = {"Top": (0, 1, 0), "Bottom": (0, -1, 0), "Front": (0, 0, -1), "Back": (0, 0, 1),
        "Left": (-1, 0, 0), "Right": (1, 0, 0)}


def perp_frame(d):
    up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    u = d.cross(up).normalized()
    w = d.cross(u).normalized()
    return u, w


def shape_sample(ctx, e, rng):
    """Offset (Blender metres) and outward direction for a new particle."""
    shape = e.get("Shape", "Box" if e.get("ShapeSize") else "Point")
    size = e.get("ShapeSize", [0, 0, 0])
    sx, sy, sz = (float(v) for v in size)
    style = e.get("ShapeStyle", "Volume")
    partial = float(e.get("ShapePartial", 1.0))
    if shape == "Point":
        return Vector((0, 0, 0)), None
    if shape == "Box":
        p = [rng.uniform(-0.5, 0.5) * s for s in (sx, sy, sz)]
        if style == "Surface":
            ax = rng.randrange(3)
            p[ax] = (sx, sy, sz)[ax] * (0.5 if rng.random() < 0.5 else -0.5)
        return ctx.vec(p), None
    if shape == "Sphere":
        while True:
            q = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
            if 0.01 < q.length <= 1:
                break
        if style == "Surface":
            q.normalize()
        p = ctx.vec((q.x * sx / 2, q.y * sy / 2, q.z * sz / 2))
        return p, (p.normalized() if p.length > 1e-6 else None)
    if shape in ("Cylinder", "Disc"):
        ang = rng.uniform(0, 2 * math.pi)
        if shape == "Disc":
            inner = float(e.get("ShapePartial", 0.0))      # inner radius proportion
            r = math.sqrt(rng.uniform(inner ** 2, 1.0)) if style != "Surface" else 1.0
            h = 0.0
        else:
            h = rng.uniform(-0.5, 0.5)
            rmax = 1.0 + (partial - 1.0) * (h + 0.5)      # top radius proportion
            r = (math.sqrt(rng.random()) if style != "Surface" else 1.0) * rmax
        p = ctx.vec((math.cos(ang) * r * sx / 2, h * sy, math.sin(ang) * r * sz / 2))
        flat = Vector((p.x, p.y, 0))
        return p, (flat.normalized() if flat.length > 1e-6 else None)
    raise SystemExit(f"Unknown Shape {shape}")


class Particle:
    __slots__ = ("t0", "life", "p0", "v0", "r0", "rs", "fb0", "u_size", "u_tr", "h", "anchor")


def bake_emitter(ctx, e, geo, mats):
    rng = random.Random(e.get("seed", hash(e.get("name", "emitter")) & 0xFFFF))
    tex, fb = sheet_info(ctx, e)
    att = ctx.attachment(e.get("attach", {"point": [0, 0, 0]}))
    f0, f1 = e.get("frames", [ctx.f0, ctx.f1])
    rate = float(e.get("Rate", 0.0))
    rate_k = Keys(e.get("rate_keys"), 1.0)
    life_r = nrange(e.get("Lifetime", fb["meta"].get("lifetime", 1.0)))
    speed_r = nrange(e.get("Speed", 5.0))
    spread = e.get("SpreadAngle", [0, 0])
    if isinstance(spread, (int, float)):
        spread = [spread, spread]
    base_dir = ctx.dirv(DIRS[e.get("EmissionDirection", "Top")]) if isinstance(
        e.get("EmissionDirection", "Top"), str) else ctx.dirv(e["EmissionDirection"])
    accel = ctx.vec(e.get("Acceleration"))
    drag = float(e.get("Drag", 0.0))
    rot_r = nrange(e.get("Rotation", 0.0))
    rs_r = nrange(e.get("RotSpeed", 0.0))
    inherit = float(e.get("VelocityInheritance", 0.0))
    locked = bool(e.get("LockedToPart", False))
    timescale = float(e.get("TimeScale", 1.0))
    inout = e.get("ShapeInOut", "Outward")
    direction = e.get("Direction")          # "Emission" | "Radial"
    size_s = NumSeq(e.get("Size", fb["meta"].get("size", 1.0)))
    size_k = Keys(e.get("size_keys"), 1.0)          # multiplier over time (a growing charge orb)
    tr_s = NumSeq(e.get("Transparency", 0.0))
    sq_s = NumSeq(e.get("Squash", 0.0))
    col_s = ColSeq(e.get("Color", fb["meta"].get("color", "#ffffff")))
    bright = float(e.get("Brightness", 1.0))
    bright_k = Keys(e.get("brightness_keys"), 1.0)
    le = float(e.get("LightEmission", fb["meta"].get("light_emission", 1)))
    li = float(e.get("LightInfluence", 0.0))
    zoff = float(e.get("ZOffset", 0.0)) * ctx.stud
    orient = e.get("Orientation", fb["meta"].get("orientation", "FacingCamera"))
    mat = mats.get("add" if le >= 0.5 else "alpha", tex, li)
    maxp = int(e.get("max_particles", 4000))
    cfade = e.get("camera_fade")                    # render only: [near, far] studs from the lens

    # ---- spawn times (continuous + bursts)
    births = []
    acc = rng.random()
    sub = 8
    for f in range(int(f0), int(f1) + 1):
        for s in range(sub):
            t = f + s / sub
            acc += rate * rate_k.at(t) * timescale / (ctx.fps * sub)
            while acc >= 1.0:
                births.append(t + rng.random() / sub)
                acc -= 1.0
    for fr, cnt in e.get("emit", []):
        births.extend([float(fr)] * int(cnt))
    births.sort()
    if len(births) > maxp:
        births = births[:maxp]
    if rate > 400:
        log(f"  note: Rate {rate} is above Roblox's cap of 400/s ({e.get('name')})")

    parts = []
    for i, t0 in enumerate(births):
        p = Particle()
        p.t0 = t0
        p.life = rnd(rng, life_r)
        off, outward = shape_sample(ctx, e, rng)
        origin = ctx.pos(att, t0)
        p.p0 = origin + off
        p.anchor = origin
        use_radial = (direction == "Radial") or (direction is None and outward is not None)
        d = outward if (use_radial and outward is not None) else base_dir
        if inout == "Inward":
            d = -d
        elif inout == "InAndOut" and rng.random() < 0.5:
            d = -d
        sx, sy = float(spread[0]), float(spread[1])
        if sx or sy:
            if sx >= 360 and sy >= 360:
                while True:
                    q = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
                    if 0.01 < q.length <= 1:
                        break
                d = q.normalized()
            else:
                u, w = perp_frame(d)
                d = Matrix.Rotation(math.radians(rng.uniform(-sx, sx)), 3, u) @ d
                d = Matrix.Rotation(math.radians(rng.uniform(-sy, sy)), 3, w) @ d
        p.v0 = d * (rnd(rng, speed_r) * ctx.stud)
        if inherit:
            p.v0 += ctx.vel(att, t0) * inherit
        p.r0 = rnd(rng, rot_r)
        p.rs = rnd(rng, rs_r)
        p.fb0 = rng.randrange(max(fb["frames"], 1)) if fb["start_random"] else 0
        p.u_size = rng.uniform(-1, 1)
        p.u_tr = rng.uniform(-1, 1)
        p.h = i
        parts.append(p)

    ln2 = math.log(2.0)
    count = 0
    for f in range(ctx.f0, ctx.f1 + 1):
        cm = ctx.cmat(f)
        cam_loc = cm.translation
        c_right = cm.col[0].xyz.normalized()
        c_up = cm.col[1].xyz.normalized()
        c_back = cm.col[2].xyz.normalized()
        g = geo[f]
        for p in parts:
            age = (f - p.t0) / ctx.fps * timescale
            if age < 0 or age >= p.life:
                continue
            s = age / p.life
            if drag:
                k = drag * ln2
                disp = p.v0 * ((1 - math.exp(-k * age)) / k)
                vel = p.v0 * math.exp(-k * age)
            else:
                disp = p.v0 * age
                vel = p.v0.copy()
            pos = p.p0 + disp + accel * (0.5 * age * age)
            vel = vel + accel * age
            if locked:
                pos += ctx.pos(att, f) - p.anchor
            size = max(size_s.at(s, p.u_size), 0.0) * ctx.stud * size_k.at(f)
            alpha = 1.0 - min(max(tr_s.at(s, p.u_tr), 0.0), 1.0)
            if size <= 1e-5 or alpha <= 0.002:
                continue
            sq = sq_s.at(s)
            w = h = size
            if sq > 0:
                h, w = size * (1 + sq), size / (1 + sq)
            elif sq < 0:
                w, h = size * (1 - sq), size / (1 - sq)
            to_cam = cam_loc - pos
            dist = to_cam.length
            if cfade:
                k_near = (dist / ctx.stud - cfade[0]) / max(cfade[1] - cfade[0], 1e-6)
                k_near = min(max(k_near, 0.0), 1.0)
                alpha *= k_near * k_near * (3 - 2 * k_near)
                if alpha <= 0.002:
                    continue
            n = to_cam / dist if dist > 1e-6 else c_back
            if orient == "FacingCameraWorldUp":
                U = Vector((0, 0, 1))
                nh = Vector((n.x, n.y, 0))
                nh = nh.normalized() if nh.length > 1e-6 else c_back
                R = U.cross(nh)
            elif orient == "VelocityParallel" and vel.length > 1e-4:
                U = vel - n * vel.dot(n)
                if U.length < 1e-6:
                    U = c_up.copy()
                U.normalize()
                R = U.cross(n)
            elif orient == "VelocityPerpendicular" and vel.length > 1e-4:
                n2 = vel.normalized()
                U, R = perp_frame(n2)
                U = n2.cross(R).normalized()
                R = U.cross(n2)
            elif orient == "Flat":
                U = Vector((0, 1, 0))
                R = U.cross(Vector((0, 0, 1)))
            else:
                R, U = c_right.copy(), c_up.copy()
            ang = -math.radians(p.r0 + p.rs * age)
            if ang:
                ca, sa = math.cos(ang), math.sin(ang)
                R, U = R * ca + U * sa, -R * sa + U * ca
            if zoff:
                # Roblox ZOffset: move toward the camera without changing the
                # on-screen size (big flashes then clear the ground they'd cut into)
                move = min(zoff, 0.92 * dist) if zoff > 0 else zoff
                k_scr = (dist - move) / dist if dist > 1e-6 else 1.0
                pos = pos + n * move
                w, h = w * k_scr, h * k_scr
            hw, hh = R * (w / 2), U * (h / 2)
            corners = [pos - hw - hh, pos + hw - hh, pos + hw + hh, pos - hw + hh]
            idx = flip_index(fb, age, p.life, p.fb0, p.h)
            c = col_s.at(s)
            b = bright * bright_k.at(f)
            g.quad(corners, cell_uv(idx, fb["grid"]), (c[0] * b, c[1] * b, c[2] * b, alpha), mat)
            count += 1
    log(f"emitter {e.get('name', '?')}: {len(parts)} particles, {count} quads")


# --------------------------------------------------------------------------- #
# trails, lightning, rings, crescents, pillars
# --------------------------------------------------------------------------- #

def bake_trail(ctx, e, geo, mats):
    a0 = ctx.attachment(e["attach0"])
    a1 = ctx.attachment(e["attach1"])
    f0, f1 = e["frames"]
    life = float(e.get("Lifetime", 0.2)) * ctx.fps
    col_s = ColSeq(e.get("Color", "#ffffff"))
    tr_s = NumSeq(e.get("Transparency", [[0, 0], [1, 1]]))
    ws = NumSeq(e.get("WidthScale", 1.0))
    bright = float(e.get("Brightness", 1.0))
    fade_base = float(e.get("fade_base", 0.5))
    # alpha across the ribbon width (0 = attach0, 1 = attach1); soft edges: [[0,0],[0.5,1],[1,0]]
    profile = NumSeq(e.get("profile", [[0, fade_base], [1, 1]]))
    rows = sorted({k[0] for k in profile.k})
    mat = mats.get("add" if float(e.get("LightEmission", 1)) >= 0.5 else "alpha", None)
    steps = int(e.get("subframes", ctx.sub))
    n = 0
    for f in range(int(f0), int(f1 + life) + 1):
        if f < ctx.f0 or f > ctx.f1:
            continue
        ts = []
        t = float(f)
        while t >= f - life and t >= f0:
            if t <= f1:
                ts.append(t)
            t -= 1.0 / steps
        if len(ts) < 2:
            continue
        pts = {v: [] for v in rows}
        cols = {v: [] for v in rows}
        uvs = {v: [] for v in rows}
        for t in ts:
            age = (f - t) / life
            p0, p1 = ctx.pos(a0, t), ctx.pos(a1, t)
            mid = (p0 + p1) / 2
            half = (p1 - p0) / 2 * ws.at(age)
            p0, p1 = mid - half, mid + half
            c = col_s.at(age)
            a = 1 - min(max(tr_s.at(age), 0), 1)
            for v in rows:
                pts[v].append(p0.lerp(p1, v))
                cols[v].append((c[0] * bright, c[1] * bright, c[2] * bright, a * profile.at(v)))
                uvs[v].append((age, v))
        for va, vb in zip(rows[:-1], rows[1:]):
            geo[f].strip(pts[va], pts[vb], cols[va], cols[vb], uvs[va], uvs[vb], mat)
        n += 1
    log(f"trail {e.get('name', '?')}: {n} frames")


def ribbon_facing(points, widths, cam_loc):
    left, right = [], []
    for i, p in enumerate(points):
        a = points[max(i - 1, 0)]
        b = points[min(i + 1, len(points) - 1)]
        tng = (b - a)
        if tng.length < 1e-9:
            tng = Vector((0, 0, 1))
        side = tng.cross(cam_loc - p)
        side = side.normalized() if side.length > 1e-9 else Vector((1, 0, 0))
        left.append(p - side * widths[i] / 2)
        right.append(p + side * widths[i] / 2)
    return left, right


def bolt_path(a, b, rng, levels, jitter):
    pts = [a, b]
    disp = (b - a).length * jitter
    for _ in range(levels):
        new = [pts[0]]
        for i in range(len(pts) - 1):
            p, q = pts[i], pts[i + 1]
            d = (q - p)
            u, w = perp_frame(d.normalized() if d.length > 1e-9 else Vector((0, 0, 1)))
            m = (p + q) / 2 + u * rng.uniform(-disp, disp) + w * rng.uniform(-disp, disp)
            new += [m, q]
        pts = new
        disp *= 0.55
    return pts


def bake_lightning(ctx, e, geo, mats):
    rng = random.Random(e.get("seed", 11))
    att = ctx.attachment(e.get("attach", {"point": [0, 0, 0]}))
    f0, f1 = e.get("frames", [ctx.f0, ctx.f1])
    rate = float(e.get("Rate", 8))
    rate_k = Keys(e.get("rate_keys"), 1.0)
    life_r = nrange(e.get("Lifetime", [0.06, 0.12]))
    rad_r = nrange(e.get("radius", [1.5, 3.0]))
    hgt_r = nrange(e.get("height", [-2.0, 3.0]))
    len_r = nrange(e.get("length", [2.0, 4.5]))
    width = float(e.get("Width", 0.1)) * ctx.stud
    glow_w = float(e.get("glow_width", 5.0))
    glow_a = float(e.get("glow_alpha", 0.22))
    levels = int(e.get("levels", 5))
    jitter = float(e.get("jitter", 0.28))
    branches = int(e.get("branches", 2))
    core = ColSeq(e.get("core_color", "#ffffff")).at(0)
    glow = ColSeq(e.get("Color", "#7fdcff")).at(0)
    bright = float(e.get("Brightness", 20.0))
    bright_k = Keys(e.get("brightness_keys"), 1.0)
    mat = mats.get("add", None)
    # "points": bolts jump between two of these attachments (body sockets, ground
    # points) and follow them, instead of floating free around "attach"
    anchors = [ctx.attachment(a) for a in e.get("points", [])]
    max_len = float(e.get("max_length", 1e9)) * ctx.stud
    bolts = []
    acc = 0.0
    spawn = []
    for f in range(int(f0), int(f1) + 1):
        acc += rate * rate_k.at(f) / ctx.fps
        while acc >= 1.0:
            acc -= 1.0
            spawn.append(f)
    for fr, cnt in e.get("emit", []):              # explicit strikes (so sound can be cued on them)
        spawn.extend([int(fr)] * int(cnt))
    for f in sorted(spawn):
        if len(anchors) >= 2:
            pair = None
            for _ in range(12):
                i, j = rng.sample(range(len(anchors)), 2)
                if (ctx.pos(anchors[i], f) - ctx.pos(anchors[j], f)).length <= max_len:
                    pair = (i, j)
                    break
            if pair is None:
                continue
            bolts.append({"t0": f, "life": max(1, round(rnd(rng, life_r) * ctx.fps)), "pair": pair,
                          "seed": rng.randrange(1 << 30)})
            continue
        ang = rng.uniform(0, 2 * math.pi)
        r = rnd(rng, rad_r)
        h = rnd(rng, hgt_r)
        start = Vector((math.cos(ang) * r, math.sin(ang) * r, h)) * ctx.stud
        d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 1.0))).normalized()
        end = start + d * rnd(rng, len_r) * ctx.stud
        bolts.append({"t0": f, "life": max(1, round(rnd(rng, life_r) * ctx.fps)),
                      "a": start, "b": end, "seed": rng.randrange(1 << 30)})
    n = 0
    for f in range(ctx.f0, ctx.f1 + 1):
        cam_loc = ctx.cmat(f).translation
        centre = ctx.pos(att, f)
        for bl in bolts:
            k = f - bl["t0"]
            if k < 0 or k >= bl["life"]:
                continue
            r2 = random.Random(bl["seed"] + k * 31)
            flick = 0.55 + 0.45 * r2.random()
            if "pair" in bl:
                pa, pb = ctx.pos(anchors[bl["pair"][0]], f), ctx.pos(anchors[bl["pair"][1]], f)
            else:
                pa, pb = centre + bl["a"], centre + bl["b"]
            pts = bolt_path(pa, pb, r2, levels, jitter)
            paths = [pts]
            for _ in range(branches):
                i = r2.randrange(len(pts) // 4, max(len(pts) // 4 + 1, len(pts) * 3 // 4))
                d = (pts[-1] - pts[0])
                br_end = pts[i] + (d * 0.4 + Vector((r2.uniform(-1, 1), r2.uniform(-1, 1),
                                                     r2.uniform(-1, 1))) * d.length * 0.3)
                paths.append(bolt_path(pts[i], br_end, r2, levels - 2, jitter))
            b = bright * bright_k.at(f) * flick
            for j, path in enumerate(paths):
                m = len(path)
                taper = [math.sin(math.pi * (0.15 + 0.85 * i / max(m - 1, 1))) ** 0.5 for i in range(m)]
                wscale = 1.0 if j == 0 else 0.6
                for layer_w, layer_a, colr in ((width * glow_w, glow_a, glow), (width, 1.0, core)):
                    ws = [layer_w * wscale * tp for tp in taper]
                    l, r = ribbon_facing(path, ws, cam_loc)
                    cc = [(colr[0] * b, colr[1] * b, colr[2] * b, layer_a * tp) for tp in taper]
                    uvl = [(i / max(m - 1, 1), 0) for i in range(m)]
                    uvr = [(i / max(m - 1, 1), 1) for i in range(m)]
                    geo[f].strip(l, r, cc, cc, uvl, uvr, mat)
            n += 1
    log(f"lightning {e.get('name', '?')}: {len(bolts)} bolts, {n} bolt-frames")


def orient_basis(ctx, e, f, centre):
    axis = e.get("axis", "up")
    if axis == "camera":
        cm = ctx.cmat(f)
        n = (cm.translation - centre).normalized()
    elif axis == "up":
        n = Vector((0, 0, 1))
    else:
        n = ctx.dirv(axis)
    tilt = e.get("tilt")
    if tilt:
        n = Matrix.Rotation(math.radians(float(tilt[0])), 3, "X") @ n
        n = Matrix.Rotation(math.radians(float(tilt[1])), 3, "Y") @ n
    u, w = perp_frame(n)
    return n, u, w


def bake_ring(ctx, e, geo, mats):
    att = ctx.attachment(e.get("attach", {"point": [0, 0, 0]}))
    frame = float(e["frame"])
    dur = float(e.get("duration", 0.5)) * ctx.fps
    r0, r1 = nrange(e.get("radius", [1, 15]))
    w0, w1 = nrange(e.get("thickness", [1.0, 0.2]))
    col_s = ColSeq(e.get("Color", "#bfeaff"))
    tr_s = NumSeq(e.get("Transparency", [[0, 0], [0.6, 0.3], [1, 1]]))
    bright = float(e.get("Brightness", 6.0))
    follow = bool(e.get("follow", False))
    segs = int(e.get("segments", 72))
    mat = mats.get("add", None)
    fixed = ctx.pos(att, frame)
    for f in range(max(ctx.f0, int(math.ceil(frame))), min(ctx.f1, int(frame + dur)) + 1):
        s = (f - frame) / dur
        if s < 0 or s > 1:
            continue
        centre = ctx.pos(att, f) if follow else fixed
        n, u, w = orient_basis(ctx, e, f, centre)
        e_s = ease_out(s, float(e.get("ease", 3.0)))
        r = (r0 + (r1 - r0) * e_s) * ctx.stud
        th = (w0 + (w1 - w0) * s) * ctx.stud
        c = col_s.at(s)
        a = 1 - min(max(tr_s.at(s), 0), 1)
        rings = [(r - th, 0.0), (r - th * 0.25, 1.0), (r, 1.0), (r + th * 0.35, 0.0)]
        for (ra, aa), (rb, ab) in zip(rings[:-1], rings[1:]):
            la, lb = [], []
            for i in range(segs + 1):
                ang = 2 * math.pi * i / segs
                d = u * math.cos(ang) + w * math.sin(ang)
                la.append(centre + d * max(ra, 0))
                lb.append(centre + d * rb)
            ca = (c[0] * bright, c[1] * bright, c[2] * bright, a * aa)
            cb = (c[0] * bright, c[1] * bright, c[2] * bright, a * ab)
            geo[f].strip(la, lb, [ca] * len(la), [cb] * len(lb),
                         [(i / segs, 0) for i in range(segs + 1)],
                         [(i / segs, 1) for i in range(segs + 1)], mat)
    log(f"ring {e.get('name', '?')} at {frame:g}")


def bake_crescent(ctx, e, geo, mats):
    att = ctx.attachment(e["attach"])
    frame = float(e["frame"])
    dur = float(e.get("duration", 0.5)) * ctx.fps
    fwd = ctx.dirv(e.get("direction", [0, 0, -1]))
    tilt = math.radians(float(e.get("tilt", 0.0)))
    up = Vector((0, 0, 1))
    side = fwd.cross(up).normalized()
    plane_up = (Matrix.Rotation(tilt, 3, fwd) @ up).normalized()
    side = fwd.cross(plane_up).normalized()
    size_s = NumSeq(e.get("Size", [[0, 2.5], [0.2, 4.0], [1, 5.0]]))
    arc = math.radians(float(e.get("arc", 140)))
    thick = float(e.get("thickness", 0.45))
    col_edge = ColSeq(e.get("Color", "#7fe6ff"))
    col_core = ColSeq(e.get("core_color", "#ffffff"))
    tr_s = NumSeq(e.get("Transparency", [[0, 0], [0.8, 0.2], [1, 1]]))
    bright = float(e.get("Brightness", 8.0))
    ghosts = int(e.get("afterimages", 5))
    gap = float(e.get("afterimage_gap", 1.2))
    segs = 40
    mat = mats.get("add", None)
    for f in range(max(ctx.f0, int(math.ceil(frame))), min(ctx.f1, int(frame + dur)) + 1):
        for g in range(ghosts + 1):
            t = f - g * gap / 2.0
            s = (t - frame) / dur
            if s < 0 or s > 1:
                continue
            centre = ctx.pos(att, t)
            R = size_s.at(s) * ctx.stud
            a = (1 - min(max(tr_s.at(s), 0), 1)) * (1 - g / (ghosts + 1)) ** 2.0
            ce, cc = col_edge.at(s), col_core.at(s)
            outer, mid, inner = [], [], []
            ca_o, ca_m, ca_i = [], [], []
            for i in range(segs + 1):
                phi = -arc / 2 + arc * i / segs
                k = math.sin(math.pi * i / segs) ** 0.8
                d = fwd * math.cos(phi) + side * math.sin(phi)
                base = centre - fwd * R
                outer.append(base + d * R)
                mid.append(base + d * (R - thick * ctx.stud * k * 0.35))
                inner.append(base + d * (R - thick * ctx.stud * k * 1.6))
                ca_o.append((cc[0] * bright, cc[1] * bright, cc[2] * bright, a * k))
                ca_m.append((ce[0] * bright, ce[1] * bright, ce[2] * bright, a * k))
                ca_i.append((ce[0] * bright, ce[1] * bright, ce[2] * bright, 0.0))
            uv0 = [(i / segs, 0) for i in range(segs + 1)]
            uv1 = [(i / segs, 1) for i in range(segs + 1)]
            geo[f].strip(outer, mid, ca_o, ca_m, uv0, uv1, mat)
            geo[f].strip(mid, inner, ca_m, ca_i, uv0, uv1, mat)
    log(f"crescent {e.get('name', '?')} at {frame:g}")


def bake_pillar(ctx, e, geo, mats):
    att = ctx.attachment(e.get("attach", {"point": [0, 0, 0]}))
    rk = Keys(e["radius_keys"], 0.0)
    f0, f1 = e.get("frames", [rk.k[0][0], rk.k[-1][0]])
    height = float(e.get("height", 60)) * ctx.stud
    base_off = float(e.get("base", -1.0)) * ctx.stud
    col = ColSeq(e.get("Color", "#9fefff")).at(0)
    bright = float(e.get("Brightness", 6.0))
    bright_k = Keys(e.get("brightness_keys"), 1.0)
    scroll = float(e.get("scroll", 1.5))
    segs, rings = 36, 10
    mat = mats.get("pillar", None)
    for f in range(max(ctx.f0, int(f0)), min(ctx.f1, int(f1)) + 1):
        r = rk.at(f) * ctx.stud
        if r <= 1e-4:
            continue
        c = ctx.pos(att, f)
        c = Vector((c.x, c.y, base_off))
        b = bright * bright_k.at(f)
        for j in range(rings):
            z0, z1 = j / rings, (j + 1) / rings
            fa = (1 - z0) ** 1.3 * min(1.0, z0 * 12 + 0.3)
            fb_ = (1 - z1) ** 1.3 * min(1.0, z1 * 12 + 0.3)
            l, rr = [], []
            for i in range(segs + 1):
                ang = 2 * math.pi * i / segs
                d = Vector((math.cos(ang), math.sin(ang), 0))
                taper0 = 1.0 + 0.25 * z0
                taper1 = 1.0 + 0.25 * z1
                l.append(c + d * r * taper0 + Vector((0, 0, z0 * height)))
                rr.append(c + d * r * taper1 + Vector((0, 0, z1 * height)))
            ca = (col[0] * b, col[1] * b, col[2] * b, fa)
            cb = (col[0] * b, col[1] * b, col[2] * b, fb_)
            v_off = -f / ctx.fps * scroll
            geo[f].strip(l, rr, [ca] * len(l), [cb] * len(rr),
                         [(i / segs, z0 * 4 + v_off) for i in range(segs + 1)],
                         [(i / segs, z1 * 4 + v_off) for i in range(segs + 1)], mat)
    log(f"pillar {e.get('name', '?')}")


def bezier(p0, p1, p2, p3, s):
    u = 1.0 - s
    return p0 * (u * u * u) + p1 * (3 * u * u * s) + p2 * (3 * u * s * s) + p3 * (s * s * s)


def bake_beam(ctx, e, geo, mats):
    """Roblox Beam: a cubic Bezier ribbon from attach0 to attach1.

    P1 = P0 + axis0 * CurveSize0 and P2 = P3 - axis1 * CurveSize1 (axis = the
    attachment's X axis in Roblox; here "axis0"/"axis1", default along the beam).
    Wrap/Static: the texture repeats every TextureLength studs; Stretch: it
    repeats TextureLength times over the whole beam. TextureSpeed is texture
    cycles per second, positive = from attach0 toward attach1."""
    a0 = ctx.attachment(e["attach0"])
    a1 = ctx.attachment(e["attach1"])
    f0, f1 = e.get("frames", [ctx.f0, ctx.f1])
    segs = max(int(e.get("Segments", 10)), 1)
    w0 = float(e.get("Width0", 1.0))
    w1 = float(e.get("Width1", w0))
    cs0, cs1 = float(e.get("CurveSize0", 0.0)), float(e.get("CurveSize1", 0.0))
    tex, _fb = sheet_info(ctx, e)
    tlen = max(float(e.get("TextureLength", 1.0)), 1e-4)
    tmode = e.get("TextureMode", "Stretch")
    tspeed = float(e.get("TextureSpeed", 1.0))
    col_s = ColSeq(e.get("Color", "#ffffff"))
    tr_s = NumSeq(e.get("Transparency", 0.0))
    bright = float(e.get("Brightness", 1.0))
    le = float(e.get("LightEmission", 1.0))
    li = float(e.get("LightInfluence", 0.0))
    zoff = float(e.get("ZOffset", 0.0)) * ctx.stud
    face = bool(e.get("FaceCamera", True))
    normal = ctx.dirv(e.get("normal", [0, 1, 0]))
    width_k = Keys(e.get("width_keys"), 1.0)
    alpha_k = Keys(e.get("alpha_keys"), 1.0)
    bright_k = Keys(e.get("brightness_keys"), 1.0)
    head_k = Keys(e.get("head_keys"), 1.0)
    tail_k = Keys(e.get("tail_keys"), 0.0)
    profile = NumSeq(e.get("profile", [[0, 1], [1, 1]]))     # alpha across the width
    rows = sorted({k[0] for k in profile.k} | {0.0, 1.0})
    pulse = e.get("pulse")          # [amount, hz, waves along the beam]: width breathing
    wobble = e.get("wobble")        # [studs, hz, waves along the beam]: unstable energy
    soft = e.get("soft_ends")       # studs: fade the two ends of the visible part (no hard cut
    if isinstance(soft, (int, float)):  # while it shoots out or retracts); [start, end] or one value
        soft = [float(soft), float(soft)]
    mat = mats.get("add" if le >= 0.5 else "alpha", tex, li, repeat=True)
    dense = 64
    n = 0
    for f in range(max(ctx.f0, int(f0)), min(ctx.f1, int(f1)) + 1):
        s_lo = min(max(tail_k.at(f), 0.0), 1.0)
        s_hi = min(max(head_k.at(f), 0.0), 1.0)
        a_k = alpha_k.at(f)
        if s_hi - s_lo < 1e-4 or a_k <= 0.002:
            continue
        A, B = ctx.pos(a0, f), ctx.pos(a1, f)
        d = B - A
        if d.length < 1e-6:
            continue
        x0 = ctx.dirv(e["axis0"]) if "axis0" in e else d.normalized()
        x1 = ctx.dirv(e["axis1"]) if "axis1" in e else d.normalized()
        P1, P2 = A + x0 * cs0 * ctx.stud, B - x1 * cs1 * ctx.stud
        # arc length table so the texture keeps its scale on a curved beam
        cum = [0.0]
        prev = A
        for i in range(1, dense + 1):
            q = bezier(A, P1, P2, B, i / dense)
            cum.append(cum[-1] + (q - prev).length)
            prev = q
        total = cum[-1] / ctx.stud

        def arclen(s):
            x = s * dense
            i = min(int(x), dense - 1)
            return (cum[i] + (cum[i + 1] - cum[i]) * (x - i)) / ctx.stud

        ss = [s_lo] + [i / segs for i in range(1, segs) if s_lo < i / segs < s_hi] + [s_hi]
        if soft and total > 1e-6:
            extra = []
            for k in (0.25, 0.5, 0.75, 1.0):
                extra.append(s_lo + k * soft[0] / total)
                extra.append(s_hi - k * soft[1] / total)
            ss = sorted(set(ss) | {x for x in extra if s_lo < x < s_hi})
        sec = f / ctx.fps
        cm = ctx.cmat(f)
        cam_loc = cm.translation
        pts, widths = [], []
        for s in ss:
            p = bezier(A, P1, P2, B, s)
            w = (w0 + (w1 - w0) * s) * ctx.stud * width_k.at(f)
            if pulse:
                w *= 1.0 + float(pulse[0]) * math.sin(2 * math.pi * (float(pulse[1]) * sec - float(pulse[2]) * s))
            if wobble:
                env = math.sin(math.pi * s)
                tng = (bezier(A, P1, P2, B, min(s + 0.01, 1)) - bezier(A, P1, P2, B, max(s - 0.01, 0)))
                u, v = perp_frame(tng.normalized() if tng.length > 1e-9 else Vector((0, 0, 1)))
                ph = 2 * math.pi * (float(wobble[1]) * sec - float(wobble[2]) * s)
                p = p + (u * math.sin(ph) + v * math.cos(ph * 1.3)) * float(wobble[0]) * ctx.stud * env
            if zoff:
                to_cam = cam_loc - p
                dist = to_cam.length
                move = min(zoff, 0.92 * dist) if zoff > 0 else zoff
                if dist > 1e-6:
                    p = p + to_cam / dist * move
                    w *= (dist - move) / dist
            pts.append(p)
            widths.append(max(w, 0.0))
        if face:
            left, right = ribbon_facing(pts, widths, cam_loc)
        else:
            left, right = [], []
            for i, p in enumerate(pts):
                tng = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
                side = tng.cross(normal)
                side = side.normalized() if side.length > 1e-9 else Vector((1, 0, 0))
                left.append(p - side * widths[i] / 2)
                right.append(p + side * widths[i] / 2)
        # texture coordinate along the beam (u) and across it (v)
        if tmode == "Stretch":
            us = [arclen(s) / max(total, 1e-6) * tlen for s in ss]
        elif tmode == "Static":
            us = [(arclen(s) - total) / tlen for s in ss]       # anchored at attach1
        else:
            us = [arclen(s) / tlen for s in ss]
        us = [u - tspeed * sec for u in us]
        b = bright * bright_k.at(f)
        cols = []
        lo_len, hi_len = arclen(s_lo), arclen(s_hi)
        for s in ss:
            c = col_s.at(s)
            a = (1 - min(max(tr_s.at(s), 0), 1)) * a_k
            if soft:
                for dist, zone in ((arclen(s) - lo_len, soft[0]), (hi_len - arclen(s), soft[1])):
                    if zone > 1e-6:
                        q = min(max(dist / zone, 0.0), 1.0)
                        a *= q * q * (3 - 2 * q)
            cols.append((c[0] * b, c[1] * b, c[2] * b, a))
        for va, vb in zip(rows[:-1], rows[1:]):
            la = [l.lerp(r, va) for l, r in zip(left, right)]
            lb = [l.lerp(r, vb) for l, r in zip(left, right)]
            pa, pb = profile.at(va), profile.at(vb)
            ca = [(c[0], c[1], c[2], c[3] * pa) for c in cols]
            cb = [(c[0], c[1], c[2], c[3] * pb) for c in cols]
            geo[f].strip(la, lb, ca, cb, [(u, va) for u in us], [(u, vb) for u in us], mat)
        n += 1
    log(f"beam {e.get('name', '?')}: {n} frames")


def bake_decal(ctx, e, geo, mats):
    """Flat textured quad: ground rune circles, frost cracks, scorch marks.
    In Roblox: a Decal/SurfaceGui on a thin Part, or a ParticleEmitter with
    Orientation VelocityPerpendicular and a tiny upward Speed."""
    att = ctx.attachment(e.get("attach", {"point": [0, 0, 0]}))
    f0, f1 = e.get("frames", [ctx.f0, ctx.f1])
    tex, fb = sheet_info(ctx, e)
    size_k = Keys(e.get("size_keys", e.get("Size", 10.0)), 0.0)
    alpha_k = Keys(e.get("alpha_keys"), 1.0)
    bright = float(e.get("Brightness", 1.0))
    bright_k = Keys(e.get("brightness_keys"), 1.0)
    col_s = ColSeq(e.get("Color", "#ffffff"))
    rot0 = float(e.get("Rotation", 0.0))
    rs = float(e.get("RotSpeed", 0.0))
    le = float(e.get("LightEmission", 1.0))
    li = float(e.get("LightInfluence", 0.0))
    flip = e.get("flip_frames")
    follow = bool(e.get("follow", True))
    pulse = e.get("pulse")          # [amount, hz]: brightness throb
    spin_k = Keys(e.get("spin_keys"), 1.0)           # RotSpeed multiplier over time
    mat = mats.get("add" if le >= 0.5 else "alpha", tex, li)
    fixed = ctx.pos(att, float(f0))
    last = fb["frames"] - 1
    if flip and fb["frames"] > 1 and e.get("flip_to", "peak") == "peak":
        last = fullest_cell(tex, fb["grid"], fb["frames"])
    turn = {}
    acc = 0.0
    for f in range(int(f0), int(f1) + 1):
        turn[f] = acc
        acc += rs * spin_k.at(f) / ctx.fps
    n = 0
    for f in range(max(ctx.f0, int(f0)), min(ctx.f1, int(f1)) + 1):
        size = size_k.at(f) * ctx.stud
        a = alpha_k.at(f)
        if size <= 1e-5 or a <= 0.002:
            continue
        c = ctx.pos(att, f) if follow else fixed
        nrm, u, w = orient_basis(ctx, e, f, c)
        ang = math.radians(rot0 + turn.get(f, 0.0))
        R = u * math.cos(ang) + w * math.sin(ang)
        U = nrm.cross(R).normalized()
        hs = size / 2
        corners = [c - R * hs - U * hs, c + R * hs - U * hs, c + R * hs + U * hs, c - R * hs + U * hs]
        idx = 0
        if flip and fb["frames"] > 1:
            k = min(max((f - flip[0]) / max(flip[1] - flip[0], 1), 0.0), 1.0)
            idx = min(int(k * (last + 1)), last)
        life = (f - f0) / max(f1 - f0, 1)
        col = col_s.at(life)
        b = bright * bright_k.at(f)
        if pulse:
            b *= 1.0 + float(pulse[0]) * math.sin(2 * math.pi * float(pulse[1]) * f / ctx.fps)
        geo[f].quad(corners, cell_uv(idx, fb["grid"]), (col[0] * b, col[1] * b, col[2] * b, a), mat)
        n += 1
    log(f"decal {e.get('name', '?')}: {n} frames")


# --------------------------------------------------------------------------- #
# real objects: debris, lights, outlines
# --------------------------------------------------------------------------- #

def fx_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def rock_mesh(name, rng):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.5)
    for v in bm.verts:
        v.co *= rng.uniform(0.75, 1.15)
        v.co.z *= 0.75
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    return me


def bake_debris(ctx, e, geo, mats):
    rng = random.Random(e.get("seed", 5))
    col = fx_collection(f"{PREFIX}_Debris")
    centre_key = ctx.attachment(e.get("attach", {"point": [0, 0, 0]}))
    n = int(e.get("count", 14))
    rad_r = nrange(e.get("radius", [2.5, 8]))
    size_r = nrange(e.get("size", [0.4, 1.2]))
    rise = Keys(e.get("rise"), 0.0) if e.get("rise") else None
    float_r = nrange(e.get("float_height", [1.5, 6]))
    blast = e.get("blast_frame")
    bspeed = nrange(e.get("blast_speed", [30, 55]))
    up_r = nrange(e.get("blast_up", [0.35, 0.9]))
    gravity = float(e.get("gravity", 80.0)) * ctx.stud
    ground = float(e.get("ground", 0.0)) * ctx.stud
    spawn_box = e.get("spawn_box")
    appear = e.get("appear_frame")
    # leaving: every rock sinks into the ground (or shrinks) after end_frame,
    # staggered by end_spread, then hides; without it the rocks stay forever
    end_f = e.get("end_frame")
    end_mode = e.get("end", "sink")
    end_len = float(e.get("end_time", 0.5)) * ctx.fps
    end_spread = float(e.get("end_spread", 0.2)) * ctx.fps
    glow = e.get("glow")  # hot rocks (lava): dark rocks in front of a fireball read as holes
    mname = f"{PREFIX}_Rock" + (f"_{e.get('name', 'Debris')}" if glow else "")
    mat = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color3(e.get("color", "#2a2d35")), 1)
        bsdf.inputs["Roughness"].default_value = 0.8
        if glow:
            bsdf.inputs["Emission Color"].default_value = (*color3(glow), 1)
            gs = float(e.get("glow_strength", 1.5))
            es = bsdf.inputs["Emission Strength"]
            es.default_value = gs
            if e.get("glow_keys"):                  # hot rocks cool down: [[frame, multiplier], ...]
                gk = Keys(e["glow_keys"], 1.0)
                for f in range(ctx.f0, ctx.f1 + 1):
                    es.default_value = gs * gk.at(f)
                    es.keyframe_insert("default_value", frame=f)
    centre0 = ctx.pos(centre_key, float(blast or ctx.f0))
    meshes = [rock_mesh(f"{PREFIX}_RockMesh{i}", rng) for i in range(4)]
    for me in meshes:
        me.materials.append(mat)
    for i in range(n):
        size = rnd(rng, size_r) * ctx.stud
        if spawn_box:
            p = centre0 + ctx.vec([rng.uniform(-0.5, 0.5) * s for s in spawn_box])
        else:
            ang = rng.uniform(0, 2 * math.pi)
            r = rnd(rng, rad_r) * ctx.stud
            p = centre0 + Vector((math.cos(ang) * r, math.sin(ang) * r, 0))
            p.z = ground + size * 0.3
        ob = bpy.data.objects.new(f"{PREFIX}_Rock{i:02d}", meshes[i % len(meshes)])
        col.objects.link(ob)
        ob.scale = (size, size, size)
        hover = rnd(rng, float_r) * ctx.stud
        phase = rng.uniform(0, 6.28)
        spin = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 1.5
        rot = Vector((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)))
        end0 = float(end_f) + rng.uniform(0, end_spread) if end_f is not None else None
        hide_at = int(math.ceil(end0 + end_len)) + 1 if end0 is not None else None
        pos = p.copy()
        vel = None
        landed = False
        dt = 1.0 / ctx.fps
        for f in range(ctx.f0, ctx.f1 + 1):
            if hide_at is not None and f > hide_at:
                break
            if blast is not None and f >= blast:
                if vel is None:
                    out = Vector((pos.x - centre0.x, pos.y - centre0.y, 0))
                    out = out.normalized() if out.length > 1e-6 else Vector((1, 0, 0))
                    out = (out + Vector((rng.uniform(-.3, .3), rng.uniform(-.3, .3), 0))).normalized()
                    sp = rnd(rng, bspeed) * ctx.stud
                    vel = out * sp * (1 - rnd(rng, up_r) * 0.5) + Vector((0, 0, sp * rnd(rng, up_r)))
                    spin *= 4
                if not landed:
                    for _ in range(4):
                        vel.z -= gravity * dt / 4
                        pos += vel * dt / 4
                        if pos.z < ground + size * 0.3:
                            pos.z = ground + size * 0.3
                            if abs(vel.z) < 1.5:
                                landed = True
                                vel = Vector((0, 0, 0))
                                break
                            vel = Vector((vel.x * 0.55, vel.y * 0.55, -vel.z * 0.35))
                            spin *= 0.5
                    rot += spin * dt * (0 if landed else 1)
            elif rise is not None:
                h = rise.at(f)
                bob = math.sin(f * 0.12 + phase) * 0.15 * ctx.stud * h
                pos = p + Vector((0, 0, hover * ease_out(h, 2) + bob))
                rot += spin * dt * 0.4 * h
            draw = pos
            if end0 is not None and f >= end0 - 1:
                q = min(max((f - end0) / max(end_len, 1e-3), 0.0), 1.0)
                sc = size * (1 - q) ** 1.5 if end_mode == "shrink" else size * (1 - 0.3 * q)
                if end_mode != "shrink":            # sink: slide down through the ground
                    draw = pos - Vector((0, 0, size * 1.3 * q))
                ob.scale = (sc, sc, sc)
                ob.keyframe_insert("scale", frame=f)
            ob.location = draw
            ob.rotation_euler = rot
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_euler", frame=f)
        if appear is not None or hide_at is not None:
            ob.hide_render = appear is not None
            ob.keyframe_insert("hide_render", frame=ctx.f0)
            if appear is not None:
                ob.hide_render = False
                ob.keyframe_insert("hide_render", frame=int(appear))
            if hide_at is not None and hide_at <= ctx.f1:
                ob.hide_render = True
                ob.keyframe_insert("hide_render", frame=hide_at)
    ends = f", leave from {float(end_f):g} ({end_mode})" if end_f is not None else ""
    log(f"debris {e.get('name', '?')}: {n} rocks{ends}")


def bake_light(ctx, e, geo, mats):
    rng = random.Random(e.get("seed", 3))
    col = fx_collection(f"{PREFIX}_Lights")
    name = f"{PREFIX}_{e.get('name', 'Light')}"
    data = bpy.data.lights.get(name) or bpy.data.lights.new(name, "POINT")
    data.color = ColSeq(e.get("Color", "#7fdcff")).k[0][1]
    data.shadow_soft_size = float(e.get("radius", 0.5)) * ctx.stud
    ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, data)
    if ob.name not in col.objects:
        col.objects.link(ob)
    # a point light mirrored in a glossy floor shows up as a hard disc: off by default
    ob.visible_glossy = bool(e.get("glossy", False))
    att = ctx.attachment(e.get("attach", {"point": [0, 2, 0]}))
    keys = Keys(e.get("keys", 100.0), 0.0)
    flicker = float(e.get("flicker", 0.0))
    for f in range(ctx.f0, ctx.f1 + 1):
        ob.location = ctx.pos(att, f)
        ob.keyframe_insert("location", frame=f)
        fl = 1.0 + flicker * (rng.random() * 2 - 1)
        data.energy = max(keys.at(f) * fl, 0.0)
        data.keyframe_insert("energy", frame=f)
    log(f"light {name}")


def bake_outline(ctx, e, geo, mats):
    src = bpy.data.objects[e["object"]]
    col = fx_collection(f"{PREFIX}_Outlines")
    name = f"{PREFIX}_{e.get('name', 'Outline')}"
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old)
    ob = src.copy()
    ob.name = name
    ob.animation_data_clear()
    col.objects.link(ob)
    # inverted hull: an inflated copy that only draws its back faces, so it
    # shows as a rim around the silhouette (no inner layer over the body)
    inflate = ob.modifiers.new("Glow", "DISPLACE")
    inflate.direction = "NORMAL"
    inflate.mid_level = 0.0
    inflate.strength = float(e.get("thickness", 0.08)) * ctx.stud
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    for owner in (m, getattr(m, "cycles", None)):
        if owner is not None and hasattr(owner, "emission_sampling"):
            owner.emission_sampling = "NONE"
    nt = m.node_tree
    nt.nodes.clear()
    geo_n = nt.nodes.new("ShaderNodeNewGeometry")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*ColSeq(e.get("Color", "#7fe6ff")).k[0][1], 1)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(geo_n.outputs["Backfacing"], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    for slot in ob.material_slots:
        slot.link = "OBJECT"
        slot.material = m
    if not ob.material_slots:
        ob.data.materials.append(m)
    ob.visible_shadow = False
    ob.visible_diffuse = False
    keys = Keys(e.get("keys", 4.0), 0.0)
    flicker = float(e.get("flicker", 0.0))
    rng = random.Random(9)
    for f in range(ctx.f0, ctx.f1 + 1):
        em.inputs["Strength"].default_value = max(keys.at(f) * (1 + flicker * (rng.random() * 2 - 1)), 0)
        em.inputs["Strength"].keyframe_insert("default_value", frame=f)
    log(f"outline {name} on {src.name}")


# --------------------------------------------------------------------------- #
# crystals and orbiting shards (real geometry), material keys
# --------------------------------------------------------------------------- #

def crystal_mesh(name, rng, sides=6, tip=0.3, taper=0.8, jag=0.12, double=False):
    """Faceted crystal: a jittered prism with a pointed tip, 1 unit tall and
    about 1 unit wide (scaled per crystal). double=True points both ends."""
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    phase = rng.uniform(0, math.pi)
    radii = [0.5 * rng.uniform(1 - jag, 1 + jag) for _ in range(sides)]
    z_low = 0.0 if not double else tip
    z_top = 1.0 - tip
    low = [bm.verts.new((math.cos(phase + 2 * math.pi * i / sides) * radii[i],
                         math.sin(phase + 2 * math.pi * i / sides) * radii[i],
                         (z_low if double else -0.15) + rng.uniform(-0.02, 0.02))) for i in range(sides)]
    top = [bm.verts.new((math.cos(phase + 2 * math.pi * i / sides) * radii[i] * taper,
                         math.sin(phase + 2 * math.pi * i / sides) * radii[i] * taper,
                         z_top + rng.uniform(-0.04, 0.04))) for i in range(sides)]
    apex = bm.verts.new((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 1.0))
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((low[i], low[j], top[j], top[i]))
        bm.faces.new((top[i], top[j], apex))
    if double:
        bottom = bm.verts.new((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0.0))
        for i in range(sides):
            bm.faces.new((low[(i + 1) % sides], low[i], bottom))
    else:
        bm.faces.new(list(reversed(low)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    return me


def ice_material(name, e):
    """Faceted glowing ice: a dark glossy body with a clear coat (so it mirrors
    the scene), facet edges that glow brighter at grazing angles, faint inner
    veins, and an emission each object scales through its Object Color
    (red = glow, alpha = opacity) so every crystal flashes and fades on its own
    timing. Kept dark on purpose: flat bright emission reads as pale cardboard."""
    m = bpy.data.materials.get(name)
    if m is not None:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        if hasattr(m, attr):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    for owner in (m, getattr(m, "cycles", None)):
        if owner is not None and hasattr(owner, "emission_sampling"):
            owner.emission_sampling = "NONE"
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color3(e.get("body_color", "#061634")), 1)
    b.inputs["Roughness"].default_value = float(e.get("roughness", 0.06))
    if "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = 1.0
        b.inputs["Coat Roughness"].default_value = 0.02
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.8
    lw = N("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    pw = N("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = float(e.get("rim_power", 2.5))
    L(lw.outputs["Facing"], pw.inputs[0])
    tc = N("ShaderNodeTexCoord")
    vein = N("ShaderNodeTexNoise")
    vein.inputs["Scale"].default_value = 3.0
    vein.inputs["Detail"].default_value = 4.0
    L(tc.outputs["Object"], vein.inputs["Vector"])
    vr = N("ShaderNodeMapRange")
    vr.inputs["From Min"].default_value = 0.45
    vr.inputs["From Max"].default_value = 0.7
    vr.inputs["To Min"].default_value = 0.15
    vr.inputs["To Max"].default_value = 0.55
    L(vein.outputs["Fac"], vr.inputs["Value"])
    amt = N("ShaderNodeMath")                       # inner glow + rim
    amt.operation = "ADD"
    L(vr.outputs[0], amt.inputs[0])
    L(pw.outputs[0], amt.inputs[1])
    rim = N("ShaderNodeMix")
    rim.data_type = "RGBA"
    rim.inputs["A"].default_value = (*color3(e.get("glow_color", "#1a5ad6")), 1)
    rim.inputs["B"].default_value = (*color3(e.get("rim_color", "#bdf3ff")), 1)
    L(pw.outputs[0], rim.inputs["Factor"])
    oi = N("ShaderNodeObjectInfo")
    sep = N("ShaderNodeSeparateColor")
    L(oi.outputs["Color"], sep.inputs[0])
    k = N("ShaderNodeMath")
    k.operation = "MULTIPLY"
    k.inputs[1].default_value = float(e.get("glow", 1.2))
    L(sep.outputs[0], k.inputs[0])
    strength = N("ShaderNodeMath")
    strength.operation = "MULTIPLY"
    L(k.outputs[0], strength.inputs[0])
    L(amt.outputs[0], strength.inputs[1])
    L(rim.outputs["Result"], b.inputs["Emission Color"])
    L(strength.outputs[0], b.inputs["Emission Strength"])
    a = N("ShaderNodeMath")
    a.operation = "MULTIPLY"
    a.inputs[1].default_value = float(e.get("opacity", 0.92))
    L(oi.outputs["Alpha"], a.inputs[0])
    L(a.outputs[0], b.inputs["Alpha"])
    return m


def ease_out_back(t, k=1.70158):
    t = min(max(t, 0.0), 1.0) - 1.0
    return 1.0 + (k + 1.0) * t * t * t + k * t * t


def key_hidden(ob, f_show, f_hide, f_first):
    for prop in ("hide_render", "hide_viewport"):
        setattr(ob, prop, True)
        ob.keyframe_insert(prop, frame=f_first)
        setattr(ob, prop, False)
        ob.keyframe_insert(prop, frame=int(f_show))
        if f_hide is not None:
            setattr(ob, prop, True)
            ob.keyframe_insert(prop, frame=int(f_hide))


def bake_crystals(ctx, e, geo, mats):
    """Ice crystals that erupt from the ground (or any attachment).
    layout cluster: biggest in the middle, leaning out; ring: a circle of
    spikes leaning out (radius); line: along attach -> target (a frozen path).
    Each crystal grows with overshoot after delay = distance / wave_speed,
    flashes, holds, then "shatter" (crumbles fast) or "sink" (slides down)."""
    rng = random.Random(e.get("seed", 17))
    name = e.get("name", "Crystals")
    col = fx_collection(f"{PREFIX}_Crystals")
    att = ctx.attachment(e.get("attach", {"point": [0, 0, 0]}))
    frame = float(e["frame"])
    layout = e.get("layout", "cluster")
    count = int(e.get("count", 12))
    radius = float(e.get("radius", 6.0))
    h_r = nrange(e.get("height", [3.0, 9.0]))
    aspect_r = nrange(e.get("aspect", [0.18, 0.3]))
    lean = float(e.get("lean", 35.0))
    wave = float(e.get("wave_speed", 60.0))
    grow = float(e.get("grow", 0.18)) * ctx.fps
    hold = e.get("end_frame")
    end_mode = e.get("end", "shatter")
    end_len = float(e.get("end_time", 0.25)) * ctx.fps
    end_spread = float(e.get("end_spread", 0.15)) * ctx.fps
    flash = float(e.get("flash", 4.0))
    ground = e.get("ground")
    mat = ice_material(f"{PREFIX}_{name}_Ice", e)
    meshes = [crystal_mesh(f"{PREFIX}_{name}_Mesh{i}", rng, sides=rng.choice((5, 6, 6, 7)))
              for i in range(5)]
    for me in meshes:
        me.materials.append(mat)
    c0 = ctx.pos(att, frame)
    if ground is not None:
        c0 = Vector((c0.x, c0.y, float(ground) * ctx.stud))
    tgt = ctx.pos(ctx.attachment(e["target"]), frame) if "target" in e else None
    items = []
    for i in range(count):
        if layout == "ring":
            ang = 2 * math.pi * (i + rng.uniform(-0.25, 0.25)) / count
            r = radius * rng.uniform(0.9, 1.1)
            k = 1.0
        elif layout == "line" and tgt is not None:
            k = (i + rng.uniform(0, 1)) / count
            base = c0.lerp(Vector((tgt.x, tgt.y, c0.z)), k)
            side = (tgt - c0).cross(Vector((0, 0, 1)))
            side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
            off = side * rng.uniform(-1, 1) * radius * ctx.stud
            items.append((base + off, (base - c0).length / ctx.stud, k, side * (1 if off.dot(side) >= 0 else -1)))
            continue
        else:
            ang = rng.uniform(0, 2 * math.pi)
            k = math.sqrt(rng.random()) if i else 0.0
            r = radius * k
        d = Vector((math.cos(ang), math.sin(ang), 0))
        items.append((c0 + d * r * ctx.stud, r, k, d))
    f_first = ctx.f0 - 1
    for i, (p, dist, k, out) in enumerate(items):
        if layout == "cluster":
            h = (h_r[1] + (h_r[0] - h_r[1]) * k) * rng.uniform(0.8, 1.15)
            tilt = math.radians(lean * k + rng.uniform(-8, 8))
        elif layout == "line":
            h = rnd(rng, h_r)
            tilt = math.radians(lean * rng.uniform(0.3, 1.0))
        else:
            h = rnd(rng, h_r)
            tilt = math.radians(lean + rng.uniform(-10, 10))
        width = h * rnd(rng, aspect_r)
        axis = out.cross(Vector((0, 0, 1)))
        axis = axis.normalized() if axis.length > 1e-6 else Vector((1, 0, 0))
        rot = (Matrix.Rotation(-tilt, 3, axis) @ Matrix.Rotation(rng.uniform(0, 6.28), 3, "Z")).to_euler()
        ob = bpy.data.objects.new(f"{PREFIX}_{name}{i:02d}", meshes[i % len(meshes)])
        col.objects.link(ob)
        ob.rotation_euler = rot
        ob.location = p
        ob.visible_shadow = bool(e.get("cast_shadow", False))
        born = frame + dist / max(wave, 1e-3) * ctx.fps
        end0 = None
        if hold is not None:
            end0 = float(hold) + rng.uniform(0, end_spread) + (dist / max(wave, 1e-3) * ctx.fps
                                                                if e.get("end_wave") else 0.0)
        last = int(math.ceil(end0 + end_len)) + 1 if end0 is not None else ctx.f1
        for f in range(max(ctx.f0, int(born) - 1), min(ctx.f1, last) + 1):
            t = (f - born) / max(grow, 1e-3)
            sc = ease_out_back(t, 2.2) if t > 0 else 0.0
            sz = sc
            sxy = sc
            loc = p.copy()
            glow = 1.0 + flash * math.exp(-max(t, 0) * 2.5)
            alpha = 1.0
            if end0 is not None and f >= end0:
                q = min((f - end0) / max(end_len, 1e-3), 1.0)
                if end_mode == "sink":
                    loc = p - Vector((0, 0, h * ctx.stud * q * 1.05))
                    glow = 1.0 - 0.5 * q
                else:                                   # shatter: squash, swell, flash, vanish
                    sz = sc * (1 - q) ** 1.5
                    sxy = sc * (1 + 0.35 * q)
                    glow = 1.0 + flash * 0.8 * (1 - q)
                    alpha = 1 - q * q
            ob.scale = (width * ctx.stud * max(sxy, 0), width * ctx.stud * max(sxy, 0), h * ctx.stud * max(sz, 0))
            ob.location = loc
            ob.color = (glow, 1.0, 1.0, alpha)
            ob.keyframe_insert("scale", frame=f)
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("color", frame=f)
        key_hidden(ob, max(born, ctx.f0), (last if end0 is not None else None), f_first)
    log(f"crystals {name}: {len(items)} ({layout}) at {frame:g}")


def bake_orbiters(ctx, e, geo, mats):
    """Crystal shards circling an attachment (aura orbit), optional streaks."""
    rng = random.Random(e.get("seed", 23))
    name = e.get("name", "Orbiters")
    col = fx_collection(f"{PREFIX}_Orbiters")
    att = ctx.attachment(e.get("attach", {"point": [0, 0, 0]}))
    f0, f1 = e.get("frames", [ctx.f0, ctx.f1])
    count = int(e.get("count", 6))
    rad_k = Keys(e.get("radius_keys", e.get("radius", 5.0)), 0.0)
    speed = float(e.get("speed", 90.0))
    speed_k = Keys(e.get("speed_keys"), 1.0)
    scale_k = Keys(e.get("scale_keys"), 1.0)
    glow_k = Keys(e.get("glow_keys"), 1.0)
    size_r = nrange(e.get("size", [0.6, 1.2]))
    lift_r = nrange(e.get("lift", [-1.0, 2.0]))
    incl_r = nrange(e.get("inclination", [0.0, 25.0]))
    bob = float(e.get("bob", 0.4))
    spin = float(e.get("spin", 180.0))
    shape_w, shape_l = e.get("shape", [0.45, 1.4])   # shard width and length per unit of size
    trail = e.get("trail")
    mat = ice_material(f"{PREFIX}_{name}_Ice", e)
    meshes = [crystal_mesh(f"{PREFIX}_{name}_Mesh{i}", rng, sides=rng.choice((4, 5, 6)), tip=0.38,
                           taper=0.9, double=True) for i in range(3)]
    for me in meshes:
        me.materials.append(mat)
    sub = 4
    t_lo = int(f0) - (int(math.ceil(float(trail.get("Lifetime", 0.3)) * ctx.fps)) + 2 if trail else 0)
    # integrate the orbit angle so speed keys stay smooth (degrees)
    steps = [t_lo + i / sub for i in range((int(f1) + 3 - t_lo) * sub + 1)]
    ang = {}
    acc = 0.0
    for t in steps:
        ang[round(t, 4)] = acc
        acc += speed * speed_k.at(t) / (ctx.fps * sub)
    shards = []
    for i in range(count):
        shards.append({"phase": 360.0 * i / count + rng.uniform(-12, 12),
                       "incl": math.radians(rnd(rng, incl_r)) * (1 if i % 2 else -1),
                       "node": rng.uniform(0, 2 * math.pi), "lift": rnd(rng, lift_r),
                       "size": rnd(rng, size_r), "bob_ph": rng.uniform(0, 6.28),
                       "rk": rng.uniform(0.85, 1.15), "spin0": rng.uniform(0, 6.28)})

    def where(sh, t):
        a = math.radians(sh["phase"] + ang.get(round(t, 4), acc))
        r = rad_k.at(t) * sh["rk"] * ctx.stud
        local = Vector((math.cos(a) * r, math.sin(a) * r, 0))
        local = Matrix.Rotation(sh["node"], 3, "Z") @ (Matrix.Rotation(sh["incl"], 3, "X") @ local)
        lift = (sh["lift"] + bob * math.sin(t / ctx.fps * 2.2 + sh["bob_ph"])) * ctx.stud
        return ctx.pos(att, t) + local + Vector((0, 0, lift))

    tmat = mats.get("add", None) if trail else None
    for i, sh in enumerate(shards):
        ob = bpy.data.objects.new(f"{PREFIX}_{name}{i:02d}", meshes[i % len(meshes)])
        col.objects.link(ob)
        ob.visible_shadow = False
        for f in range(max(ctx.f0, int(f0)), min(ctx.f1, int(f1)) + 1):
            p = where(sh, float(f))
            v = where(sh, f + 0.25) - where(sh, f - 0.25)
            q = (v.normalized() if v.length > 1e-6 else Vector((1, 0, 0))).to_track_quat("Z", "Y")
            q = q @ Matrix.Rotation(sh["spin0"] + math.radians(spin) * f / ctx.fps, 4, "Z").to_quaternion()
            s = sh["size"] * ctx.stud * max(scale_k.at(f), 0.0)
            ob.location = p
            ob.rotation_mode = "QUATERNION"
            ob.rotation_quaternion = q
            ob.scale = (s * shape_w, s * shape_w, s * shape_l)
            ob.color = (glow_k.at(f), 1.0, 1.0, 1.0)
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_quaternion", frame=f)
            ob.keyframe_insert("scale", frame=f)
            ob.keyframe_insert("color", frame=f)
        key_hidden(ob, max(int(f0), ctx.f0), int(f1) + 1 if int(f1) < ctx.f1 else None, ctx.f0 - 1)
    if trail:
        life = float(trail.get("Lifetime", 0.3)) * ctx.fps
        width = float(trail.get("Width", 0.5)) * ctx.stud
        col_s = ColSeq(trail.get("Color", "#9fefff"))
        tr_s = NumSeq(trail.get("Transparency", [[0, 0.2], [1, 1]]))
        bright = float(trail.get("Brightness", 3.0))
        m = 10
        for f in range(max(ctx.f0, int(f0)), min(ctx.f1, int(f1)) + 1):
            sk = max(scale_k.at(f), 0.0)
            if sk <= 0.01:
                continue
            cam_loc = ctx.cmat(f).translation
            for sh in shards:
                ts = [f - life * j / m for j in range(m + 1)]
                pts = [where(sh, round(t * sub) / sub) for t in ts]
                ws = [width * sk * (1 - j / m) for j in range(m + 1)]
                l, r = ribbon_facing(pts, ws, cam_loc)
                cs = []
                for j in range(m + 1):
                    c = col_s.at(j / m)
                    a = 1 - min(max(tr_s.at(j / m), 0), 1)
                    cs.append((c[0] * bright, c[1] * bright, c[2] * bright, a))
                geo[f].strip(l, r, cs, cs, [(j / m, 0) for j in range(m + 1)],
                             [(j / m, 1) for j in range(m + 1)], tmat)
    log(f"orbiters {name}: {count} shards")


def _remove_fcurves(idb, prefix):
    ad = getattr(idb, "animation_data", None)
    if not ad or not ad.action:
        return
    act = ad.action
    if hasattr(act, "layers") and len(getattr(act, "layers", [])):
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in [fc for fc in bag.fcurves if fc.data_path.startswith(prefix)]:
                        bag.fcurves.remove(fc)
    elif hasattr(act, "fcurves"):
        for fc in [fc for fc in act.fcurves if fc.data_path.startswith(prefix)]:
            act.fcurves.remove(fc)


def bake_material_keys(ctx, e, geo, mats):
    """Key one input of matching materials, e.g. the model's emission
    strength per aura tier: {"materials": "Dragon_*", "input":
    "Emission Strength", "keys": [[1, 0.6], [120, 1.6]], "flicker": 0.05}.
    Colour inputs take hex keys. In Roblox the same tiers swap the
    SurfaceAppearance (or EmissiveStrength-style colour) per tier."""
    import fnmatch
    rng = random.Random(e.get("seed", 31))
    pat = e.get("materials", "*")
    inp = e.get("input", "Emission Strength")
    keys = e["keys"]
    is_col = isinstance(keys[0][1], str)
    flick = float(e.get("flicker", 0.0))
    hits = 0
    for m in bpy.data.materials:
        if not fnmatch.fnmatch(m.name, pat) or not m.use_nodes or m.name.startswith(PREFIX):
            continue
        node = m.node_tree.nodes.get(e["node"]) if "node" in e else next(
            (n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if node is None or inp not in node.inputs:
            continue
        sock = node.inputs[inp]
        _remove_fcurves(m.node_tree, sock.path_from_id())
        if is_col:
            for fr, hexv in keys:
                sock.default_value = (*color3(hexv), 1)
                sock.keyframe_insert("default_value", frame=int(fr))
        else:
            kk = Keys(keys, 0.0)
            frames = range(ctx.f0, ctx.f1 + 1) if flick else sorted({int(k[0]) for k in keys})
            for f in frames:
                sock.default_value = max(kk.at(f) * (1 + flick * (rng.random() * 2 - 1)), 0.0)
                sock.keyframe_insert("default_value", frame=f)
        hits += 1
    if not hits:
        log(f"  note: material_keys {e.get('name', '?')} matched no material '{pat}' with input '{inp}'")
    log(f"material_keys {e.get('name', '?')}: {hits} materials")


# --------------------------------------------------------------------------- #
# write per-frame FX objects
# --------------------------------------------------------------------------- #

def clear_fx():
    for col in [c for c in bpy.data.collections if c.name.startswith(PREFIX)]:
        for ob in list(col.objects):
            data = ob.data
            bpy.data.objects.remove(ob)
            if data is not None and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)
        bpy.data.collections.remove(col)
    for m in [m for m in bpy.data.materials if m.name.startswith(PREFIX) and m.users == 0]:
        bpy.data.materials.remove(m)
    for me in [m for m in bpy.data.meshes if m.name.startswith(PREFIX) and m.users == 0]:
        bpy.data.meshes.remove(me)


def write_frames(ctx, geo, mats):
    col = fx_collection(f"{PREFIX}_Frames")
    made = 0
    for f in range(ctx.f0, ctx.f1 + 1):
        g = geo[f]
        if not g.faces:
            continue
        me = bpy.data.meshes.new(f"{PREFIX}_f{f:04d}")
        me.from_pydata([tuple(v) for v in g.verts], [], g.faces)
        for m in mats.order:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", g.mats)
        uv = me.uv_layers.new(name="UVMap")
        flat_uv = [c for (u, v) in g.uvs for c in (u, v)]
        uv.data.foreach_set("uv", flat_uv)
        ca = me.color_attributes.new("FXColor", "FLOAT_COLOR", "CORNER")
        ca.data.foreach_set("color", [c for col4 in g.cols for c in col4])
        me.update()
        ob = bpy.data.objects.new(f"{PREFIX}_f{f:04d}", me)
        col.objects.link(ob)
        ob.visible_shadow = False
        ob.visible_diffuse = False
        ob.visible_transmission = False
        for prop in ("hide_render", "hide_viewport"):
            setattr(ob, prop, True)
            ob.keyframe_insert(prop, frame=ctx.f0 - 1)
            setattr(ob, prop, False)
            ob.keyframe_insert(prop, frame=f)
            setattr(ob, prop, True)
            ob.keyframe_insert(prop, frame=f + 1)
        made += 1
    log(f"wrote {made} per-frame FX meshes ({len(mats.order)} materials)")


BAKERS = {"emitter": bake_emitter, "trail": bake_trail, "lightning": bake_lightning,
          "ring": bake_ring, "crescent": bake_crescent, "pillar": bake_pillar,
          "debris": bake_debris, "light": bake_light, "outline": bake_outline,
          "beam": bake_beam, "decal": bake_decal, "crystals": bake_crystals,
          "orbiters": bake_orbiters, "material_keys": bake_material_keys}


def _shows(ob):
    """Does a baked object show on the scene's current frame?"""
    if ob.hide_render:
        return False
    if ob.type == "LIGHT":
        return ob.data.energy > 1.0
    if min(abs(v) for v in ob.scale) < 1e-5:
        return False
    return len(ob.color) < 4 or ob.color[3] > 0.02


def _visible_quads(g, first_vert):
    """Quads added to a frame from vertex index first_vert on that still show
    (some alpha left and not black)."""
    cols = g.cols[first_vert:]
    n = 0
    for i in range(0, len(cols), 4):
        four = cols[i:i + 4]
        if max(c[3] for c in four) > 0.02 and max(max(c[0], c[1], c[2]) for c in four) > 0.004:
            n += 1
    return n


def run_clean_checks(ctx, checks, record):
    """record: effect name -> [objects, {frame: visible quads}]. Returns
    (results, failures). An effect passes a check if nothing of it shows on
    the frame, or its name starts with one of the check's allowed prefixes."""
    sc = ctx.scene
    keep = sc.frame_current
    results, failed = [], []
    for c in checks:
        f = int(c["frame"])
        allow = tuple(c.get("allow", []))
        sc.frame_set(f)
        showing = {}
        for name, (obs, quads) in record.items():
            n_ob = sum(1 for ob in obs if _shows(ob))
            n_q = quads.get(f, 0)
            if n_ob or n_q:
                showing[name] = {"objects": n_ob, "quads": n_q}
        bad = sorted(n for n in showing if not n.startswith(allow))
        label = c.get("label", "")
        results.append({"frame": f, "label": label, "allowed_prefixes": list(allow),
                        "showing_allowed": sorted(n for n in showing if n.startswith(allow)),
                        "still_showing": {n: showing[n] for n in bad}, "ok": not bad})
        if bad:
            failed.append(f"frame {f} ({label}): " + ", ".join(
                f"{n} ({showing[n]['objects']} objects, {showing[n]['quads']} quads)" for n in bad))
            log(f"clean check FAILED at {f} ({label}): {', '.join(bad)}")
        else:
            log(f"clean check ok at {f} ({label}): only {', '.join(results[-1]['showing_allowed']) or 'nothing'}")
    sc.frame_set(keep)
    return results, failed


def bake(spec, spec_dir):
    clear_fx()
    ctx = Ctx(spec, spec_dir)
    effects = [e for e in spec.get("effects", []) if e.get("enabled", True)]
    checks = spec.get("clean_checks", [])
    cframes = sorted({int(c["frame"]) for c in checks})
    for f in cframes:
        if not ctx.f0 <= f <= ctx.f1:
            raise SystemExit(f"clean check frame {f} is outside the spec's frames {ctx.f0}-{ctx.f1}")
    for e in effects:
        if e["type"] not in BAKERS:
            raise SystemExit(f"Unknown effect type {e['type']}")
        for k in ATT_KEYS:
            if k in e:
                ctx.register(e[k])
        for a in e.get("points", []):          # lightning between attachments
            ctx.register(a)
    ctx.sample(sub=int(spec.get("subframes", 4)))
    geo = {f: FrameGeo() for f in range(ctx.f0, ctx.f1 + 1)}
    mats = Materials(ctx)
    record = {}
    for e in effects:
        first = {f: len(geo[f].verts) for f in cframes}
        before = set(bpy.data.objects.keys())
        BAKERS[e["type"]](ctx, e, geo, mats)
        if cframes and e["type"] != "material_keys":   # material keys change the model, not a new effect
            rec = record.setdefault(e.get("name", e["type"]), [[], {}])
            rec[0].extend(bpy.data.objects[k] for k in sorted(set(bpy.data.objects.keys()) - before))
            for f in cframes:
                rec[1][f] = rec[1].get(f, 0) + _visible_quads(geo[f], first[f])
    write_frames(ctx, geo, mats)
    ctx.clean = run_clean_checks(ctx, checks, record) if checks else None
    sc = ctx.scene
    if sc.render.engine == "CYCLES":
        sc.cycles.transparent_max_bounces = max(sc.cycles.transparent_max_bounces, 96)
    return ctx


def main():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    p = argparse.ArgumentParser(description="Bake Roblox-style VFX into a Blender scene")
    p.add_argument("--blend", default=None)
    p.add_argument("--spec", default=None, help="effects JSON")
    p.add_argument("--save", default=None, help="save here (default: overwrite --blend)")
    p.add_argument("--clear", action="store_true", help="remove baked FX and exit")
    p.add_argument("--preview", type=int, default=None, help="render this frame to --out")
    p.add_argument("--out", default=None)
    p.add_argument("--samples", type=int, default=24)
    p.add_argument("--report", default=None, help="write the clean-check results here (JSON)")
    a = p.parse_args(argv)
    if a.blend:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    if a.clear:
        clear_fx()
    elif a.spec:
        with open(a.spec) as fh:
            spec = json.load(fh)
        ctx = bake(spec, os.path.dirname(os.path.abspath(a.spec)))
        if ctx.clean is not None:
            results, failed = ctx.clean
            if a.report:
                with open(a.report, "w") as fh:
                    json.dump(results, fh, indent=1)
            if failed:
                raise SystemExit("clean check failed (an effect is still showing):\n  " + "\n  ".join(failed))
    else:
        raise SystemExit("Give --spec fx.json (or --clear)")
    out = a.save or a.blend
    if out:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))
        log(f"saved {out}")
    if a.preview is not None:
        sc = bpy.context.scene
        sc.frame_set(a.preview)
        if sc.render.engine == "CYCLES":
            sc.cycles.samples = a.samples
        sc.render.filepath = os.path.abspath(a.out or f"fx_{a.preview:04d}.png")
        bpy.ops.render.render(write_still=True)
        log(f"preview {sc.render.filepath}")


if __name__ == "__main__":
    main()
