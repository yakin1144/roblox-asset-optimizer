#!/usr/bin/env python3
"""
check_shared.py - fail when the example game configs drift away from the
rendered benchmarks they claim to match.

  LUAU_BIN=/path/to/luau/bin python3 tests/shared/check_shared.py

The renders (benchmarks/dragon and benchmarks/lava-fireball, make_fx.py) are
the reference. Each pair below names a table in a game config and the render
effect it must match. For every pair, each Roblox property that either side
sets is compared after the default that side uses when it is left out (the
renderer's defaults from rbx_fx3d.py, Roblox's defaults in the game). The
emitter's shape and size are compared too: in the game an emitter in an
Attachment emits from a point and one in a part uses the part's size, so the
pair records where the game code parents it.

A difference fails the check unless it is listed in KNOWN with its reason.
Known differences are printed on every run so they stay visible.
EmissionDirection is not compared for a full sphere in a part: a shaped
emitter sends particles away from the shape's centre (ShapeInOut Outward,
per the Roblox announcement of emitter shapes; rbx_fx3d does the same), so
for a full sphere the direction setting has no effect on either side.
Textures: the game configs hold asset ids (empty until you upload), so the
check reads the source PNG from the comment next to each TEX entry.
"""

import importlib.util
import json
import math
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BREATH_SRC = "examples/dragon-breath/DragonBreathConfig.luau"
AURA_SRC = "examples/dragon-breath/DragonAuraConfig.luau"
FIREBALL_SRC = "examples/dragon-fireball/FireballConfig.luau"
# the render's violet is darker because Blender's AgX view desaturates the brief's #8b7bff
COLOUR_SUBST = {"#7a45ff": "#8b7bff"}
MISSING = object()

EMITTER_PROPS = ["Texture", "Rate", "Lifetime", "Speed", "SpreadAngle", "Rotation", "RotSpeed", "Acceleration",
                 "Drag", "Size", "Transparency", "Squash", "Color", "Brightness", "LightEmission",
                 "LightInfluence", "ZOffset", "Orientation", "LockedToPart", "ShapeStyle", "ShapeInOut",
                 "ShapePartial", "EmissionDirection", "TimeScale", "VelocityInheritance"]
BEAM_PROPS = ["Texture", "Width0", "Width1", "Segments", "Color", "Transparency", "Brightness", "LightEmission",
              "LightInfluence", "ZOffset", "FaceCamera", "TextureMode", "TextureLength", "TextureSpeed",
              "CurveSize0", "CurveSize1"]
RANGES = {"Lifetime", "Speed", "Rotation", "RotSpeed"}
SEQUENCES = {"Size", "Transparency", "Squash"}

# Roblox defaults for a new instance (only the ones the configs may leave out;
# LightInfluence is not listed, so a config must set it)
ROBLOX_EMITTER = {"Rate": 20, "SpreadAngle": [0, 0], "Rotation": 0, "RotSpeed": 0, "Acceleration": [0, 0, 0],
                  "Drag": 0, "Transparency": 0, "Squash": 0, "Brightness": 1, "LightEmission": 0, "ZOffset": 0,
                  "Orientation": "FacingCamera", "LockedToPart": False, "ShapeStyle": "Volume",
                  "ShapeInOut": "Outward", "ShapePartial": 1, "EmissionDirection": "Top", "TimeScale": 1,
                  "VelocityInheritance": 0, "Shape": "Box"}
ROBLOX_BEAM = {"Brightness": 1, "LightEmission": 0, "ZOffset": 0, "FaceCamera": False, "TextureMode": "Stretch",
               "TextureLength": 1, "TextureSpeed": 1, "Segments": 10, "CurveSize0": 0, "CurveSize1": 0}
# rbx_fx3d.py defaults (bake_emitter, bake_beam); flipbook sheets add theirs from the sheet's .json
RENDER_EMITTER = {"Rate": 0, "Lifetime": 1.0, "Speed": 5.0, "SpreadAngle": [0, 0], "Rotation": 0, "RotSpeed": 0,
                  "Acceleration": [0, 0, 0], "Drag": 0, "Size": 1.0, "Transparency": 0, "Squash": 0,
                  "Color": "#ffffff", "Brightness": 1.0, "LightEmission": 1, "LightInfluence": 0, "ZOffset": 0,
                  "Orientation": "FacingCamera", "LockedToPart": False, "ShapeStyle": "Volume",
                  "ShapeInOut": "Outward", "ShapePartial": 1.0, "EmissionDirection": "Top", "TimeScale": 1.0,
                  "VelocityInheritance": 0}
RENDER_BEAM = {"Brightness": 1.0, "LightEmission": 1, "LightInfluence": 0, "ZOffset": 0, "FaceCamera": True,
               "TextureMode": "Stretch", "TextureLength": 1.0, "TextureSpeed": 1.0, "Segments": 10,
               "Transparency": 0, "Color": "#ffffff", "CurveSize0": 0, "CurveSize1": 0}
SHEET_KEYS = {"light_emission": "LightEmission", "orientation": "Orientation", "lifetime": "Lifetime",
              "size": "Size", "color": "Color"}

# Differences the check accepts, each with the reason. (pair, property) -> reason
KNOWN = {
    ("breath Steam / MouthSteam", "EmissionDirection"):
        "the render aims the steam forward with a vector; in the game it leaves along the Mouth "
        "attachment's up axis, which follows the head",
    ("fireball Sparks / ImpactSparks", "EmissionDirection"):
        "the render throws the sparks back toward the dragon; the game's impact point is world-aligned, "
        "so they go up (to match, turn it to face the caster)",
}


# ---------------------------------------------------------------- loading
def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class AnySocket(dict):
    """make_fx.build() only copies socket bones and offsets into the spec."""

    def __missing__(self, key):
        return {"bone": key, "local": [0, 0, 0]}


def render_spec(bench):
    mod = load_module(f"benchmarks/{bench}/make_fx.py", f"make_fx_{bench.replace('-', '_')}")
    with open(os.path.join(ROOT, f"benchmarks/{bench}/beats.json")) as fh:
        beats = json.load(fh)
    spec = mod.build(beats, AnySocket())
    return beats, spec, {e["name"]: e for e in spec["effects"]}


def game_configs():
    luau = os.path.join(os.environ.get("LUAU_BIN", ""), "luau") if os.environ.get("LUAU_BIN") else "luau"
    out = subprocess.run([luau, "tests/shared/dump_configs.luau"], cwd=ROOT, capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"dump_configs.luau failed:\n{out.stderr}")
    return json.loads(out.stdout)


def block_after(src, start):
    """Text of the {...} block whose opening brace is at or after `start`."""
    i = src.index("{", start)
    depth, j = 0, i
    while j < len(src):
        c = src[j]
        if c == "-" and src.startswith("--", j):
            j = src.index("\n", j)
            continue
        if c == '"':
            j = src.index('"', j + 1)
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
        j += 1
    raise ValueError("unbalanced braces")


def textures(path):
    """{emitter name or 'beam<i>': source png} from the TEX comments of a config."""
    src = open(os.path.join(ROOT, path)).read()
    tex = dict(re.findall(r'^\s*(\w+) = "[^"]*",\s*--\s*(\S+\.png)', block_after(src, src.index("local TEX")), re.M))
    out = {}
    em = block_after(src, src.index("emitters = {"))
    for m in re.finditer(r"\n\t+(\w+) = \{", em):
        body = block_after(em, m.end() - 1)
        t = re.search(r"Texture = TEX\.(\w+)", body)
        if t and m.group(1) not in out:
            out[m.group(1)] = tex[t.group(1)]
    if "beams = {" in src:
        beams = block_after(src, src.index("beams = {"))
        k, pos = 0, 1
        while True:
            nxt = beams.find("{", pos)
            if nxt < 0:
                break
            body = block_after(beams, nxt)
            k += 1
            t = re.search(r"Texture = TEX\.(\w+)", body)
            if t:
                out[f"beam{k}"] = tex[t.group(1)]
            pos = nxt + len(body)
    return out


# ------------------------------------------------------------- comparing
def seq(v):
    if isinstance(v, (int, float)):
        return [[0.0, float(v), 0.0], [1.0, float(v), 0.0]]
    return [[float(k[0]), float(k[1]), float(k[2]) if len(k) > 2 else 0.0] for k in v]


def colours(v, subst):
    if isinstance(v, str):
        v = [[0, v], [1, v]]
    out = []
    for t, c in v:
        c = c.lower()
        if subst:
            c = COLOUR_SUBST.get(c, c)
        out.append([float(t), c])
    return out


def norm(key, v, subst=False):
    if v is MISSING:
        return v
    if key in RANGES:
        return [float(v), float(v)] if isinstance(v, (int, float)) else [float(x) for x in v]
    if key in SEQUENCES:
        return seq(v)
    if key == "Color":
        return colours(v, subst)
    if key == "SpreadAngle" and isinstance(v, (int, float)):
        return [float(v), float(v)]
    if isinstance(v, bool) or isinstance(v, str):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, list) and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
        return [float(x) for x in v]
    return v


def same(a, b):
    if isinstance(a, float) and isinstance(b, float):
        return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def sheet_defaults(texture):
    if not texture or not texture.endswith(".png"):
        return {}
    meta = os.path.join(ROOT, texture[:-4] + ".json")
    if not os.path.exists(meta):
        return {}
    with open(meta) as fh:
        m = json.load(fh)
    return {SHEET_KEYS[k]: v for k, v in m.items() if k in SHEET_KEYS}


class Check:
    def __init__(self):
        self.failures, self.known, self.compared = [], [], 0

    def fail(self, pair, key, game, render):
        if (pair, key) in KNOWN:
            self.known.append(f"  known  {pair}: {key}: game {fmt(game)} / render {fmt(render)}\n"
                              f"         ({KNOWN[(pair, key)]})")
        else:
            self.failures.append(f"  DRIFT  {pair}: {key}: game {fmt(game)} / render {fmt(render)}")

    def value(self, pair, key, game, render, tol=None):
        self.compared += 1
        ok = abs(game - render) <= tol if tol is not None else same(norm(key, game), norm(key, render, True))
        if not ok:
            self.fail(pair, key, game, render)

    def props(self, pair, kind, game, render, game_tex, game_parent):
        props, gdef, rdef = ((EMITTER_PROPS, ROBLOX_EMITTER, RENDER_EMITTER) if kind == "emitter"
                             else (BEAM_PROPS, ROBLOX_BEAM, RENDER_BEAM))
        rdef = dict(rdef)
        if kind == "emitter":
            rdef.update(sheet_defaults(render.get("Texture")))
            if render.get("Shape") == "Disc":
                rdef["ShapePartial"] = 0.0  # rbx_fx3d: inner radius proportion, 0 = full disc
        full_sphere = (kind == "emitter" and game_parent != "point" and render.get("Shape") == "Sphere"
                       and game.get("Shape") == "Sphere" and render.get("Direction") != "Emission"
                       and float(render.get("ShapePartial", 1)) == 1 and float(game.get("ShapePartial", 1)) == 1)
        for key in props:
            if key == "EmissionDirection" and full_sphere:
                continue    # particles leave a full sphere outward from its centre on both sides
            g = game_tex if key == "Texture" else game.get(key, gdef.get(key, MISSING))
            r = render.get(key, rdef.get(key, MISSING))
            if key == "Texture" and g is None and "Texture" not in render:
                continue
            if g is MISSING and r is MISSING:
                continue
            self.compared += 1
            if g is MISSING or r is MISSING or not same(norm(key, g), norm(key, r, True)):
                self.fail(pair, key, g, r)
        if kind == "emitter":
            self.shape(pair, game, render, game_parent)

    def shape(self, pair, game, render, parent):
        """Where particles start: a point (Attachment) or a shape the size of the part."""
        self.compared += 1
        r_shape = render.get("Shape", "Box" if render.get("ShapeSize") else "Point")
        r = "Point" if r_shape == "Point" else (r_shape, [float(x) for x in render.get("ShapeSize", [0, 0, 0])])
        if parent == "point":
            g = "Point"
        else:
            g = (game.get("Shape", "Box"), [float(x) for x in parent])
        if isinstance(r, tuple) and r[0] == "Disc":
            r = ("Disc", [r[1][0], r[1][2]])    # a disc ignores the height
        if isinstance(g, tuple) and g[0] == "Disc":
            g = ("Disc", [g[1][0], g[1][2]])
        if not same(json.loads(json.dumps(g)), json.loads(json.dumps(r))):
            self.fail(pair, "Shape and size", g, r)


def fmt(v):
    return "(not set)" if v is MISSING else json.dumps(v)


def emitted(e):
    return sum(int(n) for _, n in e.get("emit", []))


def clip_speeds(clips):
    out = {}
    for item in clips.split(","):
        name = re.split(r"[:@~]", item)[0]
        m = re.search(r"@([0-9.]+)", item)
        out.setdefault(name, float(m.group(1)) if m else 1.0)
    return out


# ------------------------------------------------------------------ pairs
def check_ice(ck, cfg):
    beats, spec, fx = render_spec("dragon")
    breath, aura = cfg["breath"], cfg["aura"]
    btex, atex = textures(BREATH_SRC), textures(AURA_SRC)
    vol = {k: v.get("volume") for k, v in aura["sockets"].items()}

    for i, name in enumerate(("BeamGlow", "BeamOuter", "BeamCore"), start=1):
        ck.props(f"breath beams[{i}] / {name}", "beam", breath["fx"]["beams"][i - 1], fx[name],
                 btex.get(f"beam{i}"), None)
    # emitter, render name, where DragonBreathFX.luau parents it
    pairs = [("Suction", "ChargeSuction", vol["MouthVolume"]), ("Twinkle", "ChargeTwinkle", vol["MouthSmall"]),
             ("Muzzle", "MuzzleFlash", "point"), ("Sparks", "ImpactSparks", "point"),
             ("Smoke", "ImpactSmoke", "point"), ("Steam", "MouthSteam", "point")]
    for gname, rname, parent in pairs:
        ck.props(f"breath {gname} / {rname}", "emitter", breath["fx"]["emitters"][gname], fx[rname],
                 btex.get(gname), parent)
    for key, rname in (("mouthLight", "MouthLight"), ("impactLight", "ImpactLight")):
        ck.value(f"breath {key} / {rname}", "Color", breath["fx"][key]["color"], fx[rname]["Color"])

    # aura: emitter, render name, socket it uses in the config
    sock_of = {}
    for tier in aura["tiers"].values():
        for e in tier.get("emitters", []):
            sock_of.setdefault(e["template"], e["socket"])
    for burst in aura["bursts"].values():
        for e in burst["emit"]:
            sock_of.setdefault(e["template"], e["socket"])
    apairs = [("Wisps", "AuraWisps"), ("Flames", "AuraFlamesT3"), ("AwakenFlash", "AwakenFlash"),
              ("EvolveFlash", "EvolveFlash"), ("AwakenShards", "AwakenShards"), ("EvolveShards", "EvolveShards"),
              ("AwakenFrostWave", "AwakenFrostWave"), ("FrostWave", "EvolveFrostWave")]
    for gname, rname in apairs:
        parent = vol.get(sock_of[gname]) or "point"
        ck.props(f"aura {gname} / {rname}", "emitter", aura["emitters"][gname], fx[rname], atex.get(gname), parent)
    for tier, tpl, rname in (("Awakened", "Wisps", "AuraWisps"), ("Ascended", "Flames", "AuraFlamesT3")):
        rate = next(e["rate"] for e in aura["tiers"][tier]["emitters"] if e["template"] == tpl)
        ck.value(f"aura tiers.{tier} {tpl} rate / {rname}", "Rate", rate, fx[rname]["Rate"])
    burst_pairs = {"Awaken": {"AwakenFlash": "AwakenFlash", "AwakenShards": "AwakenShards",
                              "AwakenFrostWave": "AwakenFrostWave"},
                   "Evolve": {"EvolveFlash": "EvolveFlash", "EvolveShards": "EvolveShards",
                              "FrostWave": "EvolveFrostWave"}}
    for burst, names in burst_pairs.items():
        for e in aura["bursts"][burst]["emit"]:
            ck.value(f"aura bursts.{burst} {e['template']} / {names[e['template']]}", "count", e["count"],
                     emitted(fx[names[e["template"]]]), tol=0)
    for key, colour in aura["palette"].items():
        ck.value(f"aura palette.{key} / beats palette", "Color", colour, beats["palette"][key])
    for tier, t in aura["tiers"].items():
        ck.value(f"aura tiers.{tier} / beats tiers", "emissive", t["emissive"], beats["tiers"][tier]["emissive"],
                 tol=1e-9)

    fps = beats["fps"]
    ab = breath["ability"]
    ck.value("breath ability.windup / beats", "seconds", ab["windup"], (beats["release"] - beats["charge"]) / fps,
             tol=1e-9)
    ck.value("breath ability.duration / beats", "seconds", ab["duration"],
             (beats["beam_off"] - beats["release"]) / fps, tol=1e-9)
    speeds = clip_speeds(beats["clips"])
    for key, clip in (("charge", "BreathCharge"), ("release", "BreathRelease"), ("recover", "BreathRecover")):
        ck.value(f"breath animSpeeds.{key} / beats clips {clip}", "speed", breath["animSpeeds"][key], speeds[clip],
                 tol=1e-9)


def check_lava(ck, cfg):
    beats, spec, fx = render_spec("lava-fireball")
    fb = cfg["fireball"]
    F, A = fb["fx"], fb["ability"]
    tex = textures(FIREBALL_SRC)
    def spot(name):         # FireballFX: one cube part per spawn size (default 2); 0 = a point
        size = F.get("spotSizes", {}).get(name, 2)
        return [size] * 3 if size > 0 else "point"
    mouth_vol = F["sockets"]["MouthVolume"]["volume"]
    ball = [A["radius"] * 2] * 3    # the ball part; core and smoke sit on an Attachment at its centre
    pairs = [("Suction", "ChargeSuction", mouth_vol), ("Orb", "ChargeOrb", "point"),
             ("BallCore", "BallCore", "point"), ("BallFlames", "BallFlames", ball), ("BallSmoke", "BallSmoke", "point"),
             ("Flash", "ImpactFlash", spot("Flash")), ("Core", "ImpactCore", spot("Core")),
             ("Blast", "ImpactBlast", spot("Blast")),
             ("Fire", "ImpactFire", spot("Fire")), ("Sparks", "ImpactSparks", spot("Sparks")),
             ("Smoke", "ImpactSmoke", spot("Smoke")), ("Embers", "ImpactEmbers", spot("Smoke"))]
    for gname, rname, parent in pairs:
        ck.props(f"fireball {gname} / {rname}", "emitter", F["emitters"][gname], fx[rname], tex.get(gname), parent)
    for gname, n in F["emitCounts"].items():
        rname = dict((g, r) for g, r, _ in pairs)[gname]
        ck.value(f"fireball emitCounts.{gname} / {rname}", "count", n, emitted(fx[rname]), tol=0)
    for gname, gap in F.get("emitGaps", {}).items():     # single particles one gap apart in the game
        rname = dict((g, r) for g, r, _ in pairs)[gname]
        frames = [f for f, n in fx[rname]["emit"] for _ in range(int(n))]
        steps = sorted(set(round((b - a) / beats["fps"], 9) for a, b in zip(frames, frames[1:])))
        ck.value(f"fireball emitGaps.{gname} / {rname}", "seconds", gap, steps[0] if len(steps) == 1 else steps,
                 tol=1e-9)
    for key, rname in (("mouthLight", "MouthLight"), ("ballLight", "BallLight"), ("impactLight", "ImpactLight")):
        ck.value(f"fireball {key} / {rname}", "Color", F[key]["color"], fx[rname]["Color"])
    fps = beats["fps"]
    launch, impact = spec["meta"]["launch_frame"], spec["meta"]["impact_frame"]
    ck.value("fireball ability.windup / beats", "seconds", A["windup"], (launch - beats["charge"]) / fps, tol=1e-9)
    ck.value("fireball ability.recovery / beats", "seconds", A["recovery"], (beats["recover"] - launch) / fps,
             tol=1e-9)
    ck.value("fireball ability.speed / make_fx", "studs/s", A["speed"], spec["meta"]["speed_studs_per_s"], tol=0.005)
    ck.value("fireball ability.radius / make_fx", "studs", A["radius"], load_module("benchmarks/lava-fireball/make_fx.py", "make_fx_lava_fireball").BALL_RADIUS,
             tol=1e-9)
    speeds = clip_speeds(beats["clips"])
    anim_speeds = fb.get("animSpeeds", {})
    for key, clip in (("charge", "BreathCharge"), ("release", "BreathRelease")):
        ck.value(f"fireball animSpeeds.{key} / beats clips {clip}", "speed", anim_speeds.get(key, 1), speeds[clip],
                 tol=1e-9)


def main():
    cfg = game_configs()
    ck = Check()
    check_ice(ck, cfg)
    check_lava(ck, cfg)
    for line in ck.known:
        print(line)
    for line in ck.failures:
        print(line)
    print(f"shared numbers: {ck.compared} compared, {len(ck.known)} known differences, "
          f"{len(ck.failures)} drifted")
    sys.exit(1 if ck.failures else 0)


if __name__ == "__main__":
    main()
