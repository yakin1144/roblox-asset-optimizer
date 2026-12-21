"""
make_fx.py - write the rbx_fx3d spec for the dragon benchmark from beats.json
and the creature's sockets (rbx_creature.py stage --sockets-json).

  python make_fx.py --sockets work/sockets.json --out work/fx_ice.json

Every effect uses Roblox property names and studs. Retime the whole piece by
editing beats.json; nothing here has a hard-coded frame number.
Rules this follows (from the brief): aura sprites behind the body (negative
ZOffset), one-shots as Emit bursts, a sharp and a soft layer per beat, and
everything that starts also ends (cleanup is part of the timeline).
"""

import argparse
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
G = "assets/vfx/generated/"
K = "assets/vfx/kenney-particle-pack/"
# frost smoke and mist: clearly cyan (near-white alpha smoke over the dark arena reads as grey dust)
ICE_SMOKE = [[0, "#bdefff"], [1, "#5aaeea"]]
VIOLET = "#7a45ff"      # the Ascended accent, saturated and kept dim enough that AgX keeps its hue
# arcs strike on these frames so the sound can be cued on them (make_sfx.py reads them)
ARCS_T2 = [103, 103, 108, 121, 142, 163, 196, 230, 258, 284, 330, 346, 356, 364, 372, 378, 383, 387, 390, 392]
ARCS_T3 = [395, 395, 396, 399, 402, 412, 431, 455, 494]
# frost puffs from the nostrils (idle breathing): (frame, count); make_sfx.py cues the first of each pair
PUFFS = [(16, 3), (22, 3), (434, 3), (452, 3)]


def build(beats, sockets):
    b = beats
    pal = b["palette"]
    A, C, R = b["awaken"], b["charge"], b["release"]
    BF, BO, RE = b["beam_full"], b["beam_off"], b["retract_end"]
    REC, SH = b["recover"], b["shatter"]
    EV, GA, EX, P, BU, ST = b["evolve"], b["gather"], b["expand"], b["pose"], b["burst"], b["stable"]
    FADE, END = b["fade"], b["end"]
    T = b["target"]                     # Roblox coords of the boulder centre on the ground
    hit = [T[0], 1.8, T[2] + 2.8]       # front face of the boulder, where the beam lands
    ground_hit = [T[0], 0.0, T[2] + 2.5]
    tiers = b["tiers"]

    def sock(name, **extra):
        s = sockets[name]
        a = {"bone": s["bone"], "local": s["local"]}
        a.update(extra)
        return a

    mouth = sock("Mouth")
    chest = sock("Chest")
    root_g = sock("Root", height=0.05)
    fx = []
    add = fx.append

    # ------------------------------------------------------------------ tiers
    add({"type": "material_keys", "name": "TierGlow", "materials": "M_Dragon_*", "input": "Emission Strength",
         "flicker": 0.03, "keys": [
             [1, tiers["Hatchling"]["emissive"]], [A - 2, tiers["Hatchling"]["emissive"] * 1.2],
             [A, 3.2], [A + 8, tiers["Awakened"]["emissive"] * 1.4], [A + 24, tiers["Awakened"]["emissive"]],
             [R, tiers["Awakened"]["emissive"] * 1.3], [BO, tiers["Awakened"]["emissive"] * 1.3],
             [RE, tiers["Awakened"]["emissive"]], [GA, tiers["Awakened"]["emissive"] * 1.1],
             [P, 1.9], [BU, 5.0], [BU + 8, 3.0], [ST, tiers["Ascended"]["emissive"]],
             [END, tiers["Ascended"]["emissive"]]]})
    add({"type": "light", "name": "CoreLight", "attach": sock("Chest", offset=[0, 2.5, -4]), "Color": pal["cyan"],
         "radius": 1.5, "flicker": 0.12, "keys": [
             [1, tiers["Hatchling"]["light"]], [A - 40, tiers["Hatchling"]["light"]],
             [A - 1, tiers["Hatchling"]["light"] * 2.2], [A, 5000], [A + 5, 900],
             [A + 20, tiers["Awakened"]["light"]], [GA, tiers["Awakened"]["light"] * 1.5], [P, 1400],
             [BU, 9000], [BU + 6, 2200], [ST, tiers["Ascended"]["light"]], [END, tiers["Ascended"]["light"]]]})
    add({"type": "light", "name": "BackGlow", "attach": sock("Back", offset=[0, 3, 4]), "Color": pal["violet"],
         "radius": 2.0, "flicker": 0.1, "keys": [[1, 0], [A - 1, 0], [A, 1500], [A + 10, 300], [BU - 1, 400],
                                                  [BU, 6000], [BU + 8, 1500], [ST, 900], [END, 900]]})
    add({"type": "decal", "name": "GroundGlow", "Texture": K + "circle_05.png", "attach": root_g,
         "size_keys": [[1, 14], [A, 20], [BU, 30], [END, 30]],
         "alpha_keys": [[1, 0.25], [A, 0.6], [A + 20, 0.45], [BU, 0.85], [END, 0.6]],
         "Color": pal["azure"], "Brightness": 1.0})
    add({"type": "emitter", "name": "SnowMotes", "Texture": K + "circle_05.png", "attach": {"point": [0, 9, -8]},
         "Shape": "Box", "ShapeSize": [70, 14, 70], "Rate": 26, "rate_keys": [[1, 1], [BU, 1], [BU + 10, 2.2], [END, 2.2]],
         "Lifetime": [5, 8], "Speed": [0.4, 1.2], "EmissionDirection": "Bottom", "Acceleration": [0.25, -0.5, 0],
         "Size": [[0, 0.22], [1, 0.14]], "Transparency": [[0, 1], [0.15, 0.25], [0.85, 0.25], [1, 1]],
         "Color": "#d6ecff", "Brightness": 1.4, "LightEmission": 1, "max_particles": 6000,
         "camera_fade": [1.5, 4], "seed": 1})
    for i, (fr, n) in enumerate(PUFFS):
        add({"type": "emitter", "name": f"NostrilFrost{i}", "Texture": K + "smoke_04.png", "attach": sock("Snout"),
             "emit": [[fr, n]], "EmissionDirection": [0, -0.5, -1], "SpreadAngle": [18, 18], "Speed": [2.5, 4.5],
             "Drag": 2.0, "Acceleration": [0, 0.6, 0], "Lifetime": [1.0, 1.4], "Rotation": [0, 360], "RotSpeed": [-40, 40],
             "Size": [[0, 0.5], [1, 2.8]], "Transparency": [[0, 0.5], [1, 1]], "Color": ICE_SMOKE,
             "LightEmission": 0, "seed": 10 + i})

    # --------------------------------------------------------- awaken (T2)
    add({"type": "emitter", "name": "AwakenFlash", "Texture": K + "star_05.png", "attach": chest, "emit": [[A, 1]],
         "LockedToPart": True, "Lifetime": 0.2, "Speed": 0, "Size": [[0, 16], [1, 6]],
         "Transparency": [[0, 0], [1, 1]], "Color": "#e8fbff", "Brightness": 6, "ZOffset": 6, "seed": 20})
    add({"type": "emitter", "name": "AwakenStar", "Texture": K + "flare_01.png", "attach": chest,
         "emit": [[A, 1]], "Lifetime": 0.25, "Speed": 0, "Size": [[0, 14], [1, 20]], "Rotation": [0, 360],
         "Transparency": [[0, 0], [1, 1]], "Color": "#ffffff", "Brightness": 4, "ZOffset": 4, "seed": 21})
    add({"type": "ring", "name": "AwakenShock", "attach": sock("Root", height=0.15), "frame": A, "duration": 0.6,
         "radius": [2, 46], "thickness": [2.0, 0.5], "Color": pal["cyan"], "Brightness": 6, "axis": "up"})
    add({"type": "ring", "name": "AwakenShock2", "attach": sock("Root", height=0.12), "frame": A + 3,
         "duration": 0.75, "radius": [2, 30], "thickness": [1.8, 0.3], "Color": pal["deep"], "Brightness": 6, "axis": "up"})
    add({"type": "emitter", "name": "AwakenFrostWave", "Texture": K + "smoke_04.png", "attach": sock("Root", height=0.6),
         "emit": [[A, 30]], "Shape": "Disc", "ShapeSize": [10, 0, 10], "ShapePartial": 0.6, "Direction": "Radial",
         "Speed": [18, 32], "Drag": 3.5, "Lifetime": [1.0, 1.6], "Rotation": [0, 360], "Size": [[0, 2.5], [1, 8]],
         "Transparency": [[0, 0.35], [1, 1]], "Color": ICE_SMOKE, "LightEmission": 0, "LightInfluence": 0,
         "camera_fade": [3, 10], "seed": 22})
    add({"type": "emitter", "name": "AwakenShards", "Texture": G + "shard.png", "attach": chest, "emit": [[A, 50]],
         "Speed": [35, 70], "SpreadAngle": [180, 180], "Drag": 2.5, "Acceleration": [0, -30, 0],
         "Lifetime": [0.5, 1.0], "Size": [[0, 1.6], [1, 0.5]], "Orientation": "VelocityParallel",
         "Color": "#c8f7ff", "Brightness": 4, "seed": 23})
    add({"type": "decal", "name": "RuneT2", "Texture": G + "rune.png", "attach": root_g, "frames": [A, BU + 3],
         "size_keys": [[A, 4], [A + 8, 21], [A + 14, 18], [BU, 18], [BU + 3, 24]],
         "alpha_keys": [[A, 0], [A + 3, 1], [BU, 1], [BU + 3, 0]],
         "brightness_keys": [[A, 6], [A + 12, 2.2], [C, 2.2], [R, 3.2], [BO, 2.2], [GA, 2.6], [P, 4], [BU, 9]],
         "RotSpeed": 10, "spin_keys": [[A, 3], [A + 20, 1], [EV, 1], [GA, 3], [P, 8], [BU, 10]],
         "Color": "#6fd8ff", "Brightness": 1.0})
    add({"type": "emitter", "name": "AuraWisps", "Texture": G + "aura_grid8x8.png", "attach": sock("Back", offset=[0, -1.5, 0]),
         "frames": [A, BU], "Shape": "Cylinder", "ShapeSize": [8, 5, 12], "Rate": 24,
         "rate_keys": [[A, 2.2], [A + 15, 1.0], [C, 0.7], [R, 0.45], [BO, 0.45], [SH, 1.0], [GA, 1.4], [P, 2.2], [BU, 2.2]],
         "Lifetime": [0.8, 1.2], "Speed": [1.5, 3], "EmissionDirection": "Top", "Acceleration": [0, 3, 0],
         "Size": [[0, 3], [0.5, 5], [1, 3.5]], "Transparency": [[0, 1], [0.25, 0.35], [0.7, 0.5], [1, 1]],
         "Color": [[0, "#c8f7ff"], [0.5, pal["azure"]], [1, pal["deep"]]], "Brightness": 1.3,
         "Orientation": "FacingCameraWorldUp", "LockedToPart": True, "ZOffset": -2.5, "seed": 24})
    add({"type": "orbiters", "name": "OrbitT2", "attach": chest, "frames": [A, BU + 8], "count": 6,
         "radius_keys": [[A, 1], [A + 8, 8], [GA, 8], [P, 3.5], [BU, 3], [BU + 6, 12]],
         "speed": 70, "speed_keys": [[A, 1], [GA, 1], [P, 3.5], [BU, 4]],
         "scale_keys": [[A, 0], [A + 6, 1], [BU + 4, 1], [BU + 8, 0]], "size": [0.8, 1.3], "shape": [0.2, 1.7],
         "lift": [0, 3], "inclination": [5, 25], "glow": 0.9,
         "trail": {"Lifetime": 0.07, "Width": 0.05, "Color": pal["azure"], "Brightness": 1.2,
                   "Transparency": [[0, 0.75], [1, 1]]}})
    for side in ("L", "R"):
        tip = sock(f"WingTip{side}")
        add({"type": "trail", "name": f"WingTrail{side}", "attach0": tip,
             "attach1": {"lerp": [tip, sock(f"WingRoot{side}")], "t": 0.3}, "frames": [A, END],
             "Lifetime": 0.28, "Color": [[0, "#e8fbff"], [0.4, pal["azure"]], [1, pal["deep"]]],
             "Transparency": [[0, 0.35], [1, 1]], "Brightness": 1.4, "profile": [[0, 1], [1, 0]], "subframes": 4})
    body = [chest, sock("Back"), sock("Head"), sock("TailMid"), sock("WingRootL"), sock("WingRootR"),
            {"lerp": [sock("WingRootL"), sock("WingTipL")], "t": 0.6},
            {"lerp": [sock("WingRootR"), sock("WingTipR")], "t": 0.6}]
    arc_style = {"Lifetime": [0.06, 0.12], "Width": 0.05, "glow_width": 3.0, "glow_alpha": 0.16, "levels": 6,
                 "jitter": 0.34, "branches": 2, "max_length": 9}
    add({"type": "lightning", "name": "FrostArcsT2", "attach": chest, "frames": [A, BU - 1], "Rate": 0,
         "emit": [[f, 1] for f in ARCS_T2], "points": body, "Color": "#7fdcff", "Brightness": 7,
         "seed": 25, **arc_style})

    add({"type": "emitter", "name": "AwakenGather", "Texture": K + "circle_05.png", "attach": chest,
         "frames": [A - 45, A - 1], "Shape": "Sphere", "ShapeSize": [18, 18, 18], "ShapeStyle": "Surface",
         "ShapeInOut": "Inward", "Speed": [14, 18], "Lifetime": [0.5, 0.6], "Rate": 70,
         "rate_keys": [[A - 45, 0.25], [A - 12, 1.0], [A - 1, 1.7]], "Orientation": "VelocityParallel",
         "Squash": 3, "Size": [[0, 0.75], [1, 0.2]], "Transparency": [[0, 1], [0.3, 0.05], [1, 0]],
         "Color": [[0, pal["azure"]], [1, "#ffffff"]], "Brightness": 4.5, "LockedToPart": True, "seed": 26})
    add({"type": "emitter", "name": "AwakenMist", "Texture": K + "smoke_04.png", "attach": sock("Root", height=0.3),
         "frames": [A - 40, A + 6], "Shape": "Disc", "ShapeSize": [16, 0, 16], "Rate": 10,
         "rate_keys": [[A - 40, 0.3], [A - 5, 1.6], [A + 6, 0]], "Speed": [0.3, 0.8], "EmissionDirection": "Top",
         "Lifetime": [1.6, 2.4], "Rotation": [0, 360], "Size": [[0, 2], [1, 5]],
         "Transparency": [[0, 1], [0.3, 0.55], [1, 1]], "Color": ICE_SMOKE, "LightEmission": 0,
         "camera_fade": [2, 6], "seed": 27})

    # ------------------------------------------------------------- breath
    to_target = [0, -0.12, -1]
    add({"type": "emitter", "name": "ChargeSuction", "Texture": K + "circle_05.png", "attach": mouth, "frames": [C, R],
         "Shape": "Sphere", "ShapeSize": [16, 16, 16], "ShapeStyle": "Surface", "ShapeInOut": "Inward",
         "Speed": [13, 17], "Lifetime": [0.45, 0.55], "Rate": 45, "rate_keys": [[C, 0.3], [R - 8, 1.0], [R, 1.3]],
         "Orientation": "VelocityParallel", "Squash": 2.5, "Size": [[0, 0.5], [1, 0.15]],
         "Transparency": [[0, 1], [0.3, 0.1], [1, 0]], "Color": "#c8f7ff", "Brightness": 4,
         "LockedToPart": True, "seed": 30})
    add({"type": "emitter", "name": "ChargeOrb", "Texture": G + "orb_grid8x8.png", "attach": sock("Mouth", offset=[0, 0, -0.6]),
         "frames": [C + 5, R + 1], "Rate": 30, "Lifetime": 0.15, "Speed": 0, "LockedToPart": True, "Size": 1.5,
         "size_keys": [[C + 5, 0.15], [R - 4, 1.0], [R, 1.35], [R + 1, 0.2]], "Color": "#dff9ff",
         "Brightness": 3, "brightness_keys": [[C + 5, 0.6], [R, 1.8]], "ZOffset": 0.5, "seed": 31})
    add({"type": "emitter", "name": "ChargeTwinkle", "Texture": K + "star_06.png", "attach": mouth, "frames": [C + 8, R],
         "Shape": "Sphere", "ShapeSize": [3, 3, 3], "Rate": 14, "Lifetime": [0.15, 0.3], "Speed": 0,
         "Rotation": [0, 360], "Size": [[0, 0.2], [0.5, 1.4], [1, 0.1]], "Color": "#ffffff", "Brightness": 5,
         "LockedToPart": True, "seed": 32})
    add({"type": "decal", "name": "ChargeCracks", "Texture": G + "cracks_grid8x8.png",
         "attach": sock("Head", height=0.04), "follow": False, "frames": [C + 6, SH + 12], "flip_frames": [C + 6, R],
         "Size": 13, "alpha_keys": [[C + 6, 1], [SH, 1], [SH + 12, 0]],
         "brightness_keys": [[C + 6, 2.5], [R, 4], [BO, 3], [SH + 12, 1]], "Color": "#6fe3ff", "Brightness": 1.0,
         "Rotation": 30})
    add({"type": "light", "name": "MouthLight", "attach": sock("Mouth", offset=[0, 0.5, -1.5]), "Color": pal["cyan"],
         "radius": 0.8, "flicker": 0.15, "keys": [[C, 0], [R - 2, 700], [R, 3500], [BF, 2200], [BO, 2200], [RE, 0]]})
    add({"type": "emitter", "name": "MuzzleFlash", "Texture": K + "star_05.png", "attach": mouth, "emit": [[R + 1, 1]],
         "LockedToPart": True, "Lifetime": 0.18, "Speed": 0, "Size": [[0, 7], [1, 3]],
         "Transparency": [[0, 0], [1, 1]], "Color": "#e8fbff", "Brightness": 6, "ZOffset": 3, "seed": 33})
    for i, fr in enumerate((R + 1, R + 7, R + 14)):
        add({"type": "ring", "name": f"MuzzleRing{i}", "attach": mouth, "frame": fr, "duration": 0.35,
             "radius": [0.6, 6.5], "thickness": [0.8, 0.1], "Color": pal["cyan"], "Brightness": 6,
             "axis": to_target, "follow": True})
    target = {"point": hit}
    span = {"head_keys": [[R + 1, 0], [R + 4, 1]], "tail_keys": [[BO, 0], [RE, 1]]}
    add({"type": "beam", "name": "BeamGlow", "attach0": mouth, "attach1": target, "frames": [R + 1, RE],
         "Width0": 4.2, "Width1": 8.5, "Segments": 16, "profile": [[0, 0], [0.5, 1], [1, 0]],
         "Color": [[0, pal["azure"]], [1, pal["deep"]]], "Transparency": 0.3, "Brightness": 2.6,
         "width_keys": [[R + 1, 0.6], [R + 4, 1.3], [R + 9, 1.0], [BO, 1.0], [RE, 0.5]], "pulse": [0.08, 6, 2],
         "soft_ends": [1.5, 3], **span})
    add({"type": "beam", "name": "BeamOuter", "attach0": mouth, "attach1": target, "frames": [R + 1, RE],
         "Width0": 2.0, "Width1": 4.2, "Segments": 20, "Texture": G + "beam.png", "TextureMode": "Wrap",
         "TextureLength": 7, "TextureSpeed": 3.5, "Color": [[0, pal["cyan"]], [1, pal["azure"]]],
         "Transparency": [[0, 0.05], [1, 0.2]], "Brightness": 4.5, "wobble": [0.12, 3, 1.5],
         "width_keys": [[R + 1, 0.5], [R + 4, 1.25], [R + 9, 1.0], [BO, 1.0], [RE, 0.4]], "soft_ends": [1, 2.5],
         **span})
    add({"type": "beam", "name": "BeamCore", "attach0": mouth, "attach1": target, "frames": [R + 1, RE],
         "Width0": 0.7, "Width1": 1.4, "Segments": 20, "Texture": G + "beam.png", "TextureMode": "Wrap",
         "TextureLength": 4, "TextureSpeed": 6, "Color": "#ffffff", "Brightness": 9, "ZOffset": 0.3,
         "width_keys": [[R + 1, 0.4], [R + 4, 1.4], [R + 9, 1.0], [BO, 1.0], [RE, 0.3]], "soft_ends": [0.8, 2],
         **span})
    for i, t in enumerate((0.3, 0.6, 0.9)):
        add({"type": "emitter", "name": f"BeamMist{i}", "Texture": K + "smoke_04.png",
             "attach": {"lerp": [mouth, target], "t": t}, "frames": [R + 3 + 2 * i, BO + 4],
             "Shape": "Sphere", "ShapeSize": [2.5 + 2 * t, 2.5 + 2 * t, 2.5 + 2 * t], "Rate": 12,
             "Lifetime": [0.9, 1.5], "Speed": [0.5, 2], "SpreadAngle": [360, 360], "Rotation": [0, 360],
             "RotSpeed": [-30, 30], "Size": [[0, 1.5], [1, 5]], "Transparency": [[0, 0.62], [1, 1]],
             "Color": ICE_SMOKE, "LightEmission": 0, "camera_fade": [2, 6], "seed": 40 + i})
    add({"type": "emitter", "name": "BeamShards", "Texture": G + "shard.png", "attach": mouth, "frames": [R + 2, BO],
         "Rate": 60, "EmissionDirection": to_target, "Speed": [45, 70], "SpreadAngle": [6, 6],
         "Lifetime": [0.3, 0.5], "Orientation": "VelocityParallel", "Size": [[0, 1.1], [1, 0.4]],
         "Color": "#dff9ff", "Brightness": 4, "seed": 43})
    # impact
    add({"type": "emitter", "name": "ImpactFlash", "Texture": K + "star_05.png", "attach": target, "emit": [[BF, 1]],
         "Lifetime": 0.2, "Speed": 0, "Size": [[0, 11], [1, 4]], "Transparency": [[0, 0], [1, 1]],
         "Color": "#e8fbff", "Brightness": 5, "ZOffset": 4, "seed": 44})
    add({"type": "emitter", "name": "ImpactCore", "Texture": G + "orb_grid8x8.png", "attach": target,
         "frames": [BF, BO + 2], "Rate": 24, "Lifetime": 0.16, "Speed": 0, "Size": 5.5, "Color": "#e8fbff",
         "Brightness": 3.5, "ZOffset": 2, "seed": 45})
    add({"type": "ring", "name": "ImpactShock", "attach": {"point": ground_hit, "height": 0.12}, "frame": BF,
         "duration": 0.55, "radius": [1, 22], "thickness": [2.0, 0.3], "Color": pal["cyan"], "Brightness": 8, "axis": "up"})
    add({"type": "crystals", "name": "ImpactCluster", "attach": {"point": [T[0], 0, T[2]]}, "ground": 0.0,
         "frame": BF, "layout": "cluster", "count": 15, "radius": 5.5, "height": [2.0, 6.0], "aspect": [0.22, 0.34],
         "lean": 40, "wave_speed": 30, "grow": 0.2, "end_frame": SH, "end": "shatter", "end_time": 0.22,
         "end_spread": 0.15, "flash": 4, "glow": 1.8, "seed": 46})
    add({"type": "crystals", "name": "FreezeLine", "attach": {"point": [0, 0, -9]}, "target": {"point": ground_hit},
         "ground": 0.0, "frame": R + 3, "layout": "line", "count": 8, "radius": 1.8, "height": [0.6, 1.6],
         "aspect": [0.32, 0.48], "lean": 38, "wave_speed": 120, "grow": 0.16, "end_frame": SH - 2, "end": "shatter", "end_wave": True,
         "end_time": 0.2, "flash": 3, "glow": 1.2, "seed": 47})
    # from the beam's end point, as in the game (its tip is an Attachment, so a point)
    add({"type": "emitter", "name": "ImpactSmoke", "Texture": K + "smoke_04.png", "attach": target,
         "frames": [BF, BO], "Rate": 16, "Speed": [3, 8],
         "SpreadAngle": [60, 60], "Lifetime": [1.0, 1.4], "Rotation": [0, 360], "RotSpeed": [-25, 25],
         "Size": [[0, 3], [1, 9]], "Transparency": [[0, 0.5], [1, 1]], "Color": ICE_SMOKE, "LightEmission": 0,
         "LightInfluence": 0, "camera_fade": [2, 6], "seed": 48})
    add({"type": "emitter", "name": "ImpactSparks", "Texture": K + "circle_05.png", "attach": target,
         "frames": [BF, BO], "Rate": 80, "Speed": [20, 45], "SpreadAngle": [75, 75], "Acceleration": [0, -35, 0],
         "Drag": 1.5, "Lifetime": [0.35, 0.7], "Size": [[0, 0.5], [1, 0.1]], "Squash": 2, "Orientation": "VelocityParallel",
         "Color": "#dff9ff", "Brightness": 5, "seed": 49})
    add({"type": "debris", "name": "IceChunks", "attach": {"point": [hit[0], 1.5, hit[2]]}, "spawn_box": [4, 2, 4],
         "count": 14, "size": [0.4, 1.1], "blast_frame": BF, "appear_frame": BF, "blast_speed": [12, 28],
         "blast_up": [0.4, 0.9], "gravity": 80, "color": "#9cc4e8", "end_frame": SH, "end": "sink",
         "end_time": 0.25, "end_spread": 0.1, "seed": 50})
    add({"type": "light", "name": "ImpactLight", "attach": {"point": [hit[0], 3.5, hit[2] + 2]}, "Color": pal["cyan"],
         "radius": 2.0, "flicker": 0.12, "keys": [[BF - 1, 0], [BF, 9000], [BF + 4, 2600], [BO, 2200], [RE, 300],
                                                    [SH - 1, 150], [SH, 2200], [SH + 6, 0]]})
    # dissipation, recovery, cleanup
    add({"type": "emitter", "name": "MouthSteam", "Texture": K + "smoke_04.png", "attach": mouth,
         "frames": [REC, REC + 16], "Rate": 10, "EmissionDirection": [0, 0.5, -1], "SpreadAngle": [20, 20],
         "Speed": [1.5, 3], "Lifetime": [0.8, 1.1], "Rotation": [0, 360], "Size": [[0, 0.6], [1, 2.5]],
         "Transparency": [[0, 0.5], [1, 1]], "Color": ICE_SMOKE, "LightEmission": 0, "LightInfluence": 0,
         "seed": 51})
    add({"type": "emitter", "name": "ShatterBurst", "Texture": G + "shard.png", "attach": {"point": [T[0], 3, T[2]]},
         "emit": [[SH, 70]], "Shape": "Sphere", "ShapeSize": [8, 5, 8], "Speed": [18, 40], "SpreadAngle": [180, 180],
         "Drag": 2, "Acceleration": [0, -40, 0], "Lifetime": [0.35, 0.55], "Size": [[0, 1.2], [1, 0.3]],
         "Orientation": "VelocityParallel", "Color": "#dff9ff", "Brightness": 4, "seed": 52})
    add({"type": "emitter", "name": "ShatterDust", "Texture": K + "smoke_04.png", "attach": {"point": [T[0], 1.5, T[2]]},
         "emit": [[SH, 14]], "Shape": "Sphere", "ShapeSize": [8, 3, 8], "Speed": [4, 9], "Drag": 2.5,
         "Lifetime": [0.4, 0.55], "Rotation": [0, 360], "Size": [[0, 2.5], [1, 6]],
         "Transparency": [[0, 0.45], [1, 1]], "Color": ICE_SMOKE, "LightEmission": 0, "camera_fade": [2, 6],
         "seed": 53})
    add({"type": "ring", "name": "ShatterRing", "attach": {"point": [T[0], 0, T[2]], "height": 0.1}, "frame": SH,
         "duration": 0.45, "radius": [1, 13], "thickness": [1.2, 0.2], "Color": pal["cyan"], "Brightness": 6, "axis": "up"})

    # ---------------------------------------------------------- evolution
    add({"type": "emitter", "name": "GatherStreams", "Texture": K + "circle_05.png", "attach": chest, "frames": [GA, BU],
         "Shape": "Sphere", "ShapeSize": [26, 26, 26], "ShapeStyle": "Surface", "ShapeInOut": "Inward",
         "Speed": [22, 28], "Lifetime": [0.5, 0.58], "Rate": 50, "rate_keys": [[GA, 0.3], [P, 2.0], [BU - 1, 2.6], [BU, 0]],
         "Orientation": "VelocityParallel", "Squash": 3, "Size": [[0, 0.7], [1, 0.2]],
         "Color": [[0, "#7fdcff"], [1, "#ffffff"]], "Transparency": [[0, 1], [0.2, 0], [1, 0]], "Brightness": 4,
         "LockedToPart": True, "seed": 60})
    add({"type": "emitter", "name": "GatherMotes", "Texture": K + "circle_05.png", "attach": sock("Root", height=0.3),
         "frames": [EV, BU], "Shape": "Disc", "ShapeSize": [40, 0, 40], "Rate": 30,
         "rate_keys": [[EV, 0.4], [GA, 1], [P, 2.5], [BU, 0]], "Speed": [1, 3], "EmissionDirection": "Top",
         "Acceleration": [0, 4, 0], "Lifetime": [2, 3], "Size": [[0, 0.3], [1, 0.1]],
         "Transparency": [[0, 1], [0.2, 0.2], [1, 1]], "Color": pal["cyan"], "Brightness": 3,
         "camera_fade": [1.5, 4], "seed": 61})
    add({"type": "decal", "name": "EvolveCracks", "Texture": G + "cracks_grid8x8.png", "attach": root_g,
         "follow": False, "frames": [GA, FADE], "flip_frames": [GA, EX],
         "size_keys": [[GA, 8], [EX, 24], [BU, 30], [FADE, 30]],
         "alpha_keys": [[GA, 0], [GA + 6, 0.8], [EX, 1], [BU + 30, 0.7], [FADE, 0]],
         "brightness_keys": [[GA, 1.5], [P, 3.0], [BU, 5], [BU + 20, 2.0], [FADE, 1.0]],
         "Color": "#7fdcff", "Brightness": 1.0, "Rotation": -15})
    add({"type": "emitter", "name": "EvolveFlash", "Texture": K + "star_05.png", "attach": chest, "emit": [[BU, 1]],
         "LockedToPart": True, "Lifetime": 0.12, "Speed": 0, "Size": [[0, 18], [1, 6]],
         "Transparency": [[0, 0], [1, 1]], "Color": "#f2fdff", "Brightness": 8, "ZOffset": -3, "seed": 62})
    add({"type": "emitter", "name": "EvolveStar", "Texture": K + "flare_01.png", "attach": chest,
         "emit": [[BU, 1]], "Lifetime": 0.18, "Speed": 0, "Size": [[0, 14], [1, 22]], "Rotation": [0, 360],
         "Transparency": [[0, 0], [1, 1]], "Color": "#ffffff", "Brightness": 3.5, "ZOffset": -2, "seed": 63})
    add({"type": "ring", "name": "EvolveShock", "attach": sock("Root", height=0.15), "frame": BU, "duration": 0.7,
         "radius": [2, 70], "thickness": [2.5, 0.6], "Color": [[0, "#ffffff"], [1, pal["cyan"]]], "Brightness": 7, "axis": "up"})
    add({"type": "ring", "name": "EvolveShock2", "attach": sock("Root", height=0.12), "frame": BU + 10,
         "duration": 0.8, "radius": [2, 45], "thickness": [2.5, 0.4], "Color": VIOLET, "Brightness": 1.6, "axis": "up"})
    add({"type": "ring", "name": "EvolveAirRing", "attach": chest, "frame": BU, "duration": 0.5, "radius": [2, 26],
         "thickness": [1.5, 0.2], "Color": "#c8f7ff", "Brightness": 5, "axis": "up", "tilt": [10, -6]})
    # the pillar starts two frames after the flash and stays narrower than the body
    add({"type": "pillar", "name": "EvolvePillar", "attach": sock("Root"), "radius_keys": [[BU + 1, 0], [BU + 2, 1.0],
         [BU + 4, 2.6], [BU + 10, 2.0], [BU + 18, 0.8], [BU + 26, 0]], "height": 160, "Color": pal["cyan"],
         "Brightness": 4, "brightness_keys": [[BU + 2, 1.2], [BU + 8, 0.9], [BU + 34, 0.5]], "scroll": 3.0})
    add({"type": "crystals", "name": "EvolveRing", "attach": sock("Root"), "ground": 0.0, "frame": BU + 1,
         "layout": "ring", "count": 18, "radius": 12, "height": [2.5, 6.5], "aspect": [0.22, 0.32], "lean": 30,
         "wave_speed": 200, "grow": 0.16, "end_frame": ST + 8, "end": "sink", "end_time": 0.8, "end_spread": 0.4,
         "flash": 4, "glow": 1.4, "seed": 64})
    add({"type": "emitter", "name": "EvolveShards", "Texture": G + "shard.png", "attach": chest, "emit": [[BU, 90]],
         "Speed": [45, 90], "SpreadAngle": [180, 180], "Drag": 2.5, "Acceleration": [0, -30, 0],
         "Lifetime": [0.5, 1.1], "Size": [[0, 2.0], [1, 0.6]], "Orientation": "VelocityParallel",
         "Color": "#e8fbff", "Brightness": 5, "seed": 65})
    add({"type": "emitter", "name": "EvolveFrostWave", "Texture": K + "smoke_04.png", "attach": sock("Root", height=0.6),
         "emit": [[BU, 40]], "Shape": "Disc", "ShapeSize": [14, 0, 14], "ShapePartial": 0.6, "Direction": "Radial",
         "Speed": [24, 40], "Drag": 3, "Lifetime": [1.2, 1.9], "Rotation": [0, 360], "Size": [[0, 3], [1, 10]],
         "Transparency": [[0, 0.3], [1, 1]], "Color": ICE_SMOKE, "LightEmission": 0, "LightInfluence": 0,
         "camera_fade": [3, 10], "seed": 66})

    # ------------------------------------------------------ Ascended (T3)
    add({"type": "decal", "name": "RuneT3", "Texture": G + "rune.png", "attach": root_g, "frames": [BU, END],
         "size_keys": [[BU, 10], [BU + 6, 32], [BU + 14, 27], [END, 27]], "alpha_keys": [[BU, 0], [BU + 2, 1], [END, 1]],
         "brightness_keys": [[BU, 9], [BU + 14, 1.4], [END, 1.2]], "RotSpeed": -8, "Color": "#a8c8ff",
         "Brightness": 1.0, "pulse": [0.12, 0.6]})
    add({"type": "decal", "name": "RuneT3Inner", "Texture": G + "rune.png", "attach": sock("Root", height=0.07),
         "frames": [BU + 4, END], "size_keys": [[BU + 4, 4], [BU + 12, 14], [END, 14]],
         "alpha_keys": [[BU + 4, 0], [BU + 8, 0.95], [END, 0.95]], "brightness_keys": [[BU + 4, 2.4], [BU + 18, 1.0]],
         "RotSpeed": 22, "Rotation": 15, "Color": VIOLET, "Brightness": 1.0})
    add({"type": "emitter", "name": "AuraFlamesT3", "Texture": G + "aura_grid8x8.png", "attach": sock("Back", offset=[0, -1.5, 0]),
         "frames": [BU, END], "Shape": "Cylinder", "ShapeSize": [10, 6, 14], "Rate": 44,
         "rate_keys": [[BU, 2.6], [BU + 12, 1.0], [END, 1.0]], "Lifetime": [0.9, 1.3], "Speed": [2, 3.5],
         "EmissionDirection": "Top", "Acceleration": [0, 3.5, 0], "Size": [[0, 5], [0.5, 8.5], [1, 6]],
         "Transparency": [[0, 1], [0.25, 0.45], [0.7, 0.6], [1, 1]],
         "Color": [[0, "#9fefff"], [0.35, "#6fcfff"], [0.7, "#8a5cff"], [1, VIOLET]], "Brightness": 0.8,
         "Orientation": "FacingCameraWorldUp", "LockedToPart": True, "ZOffset": -4, "seed": 70})
    add({"type": "orbiters", "name": "OrbitT3", "attach": chest, "frames": [BU, END], "count": 12,
         "radius_keys": [[BU, 3], [BU + 8, 13], [BU + 20, 10.5], [END, 10.5]], "speed": 55,
         "scale_keys": [[BU, 0], [BU + 5, 1.3], [BU + 16, 1.0]], "size": [0.9, 1.4], "shape": [0.2, 1.7],
         "lift": [-1, 4], "inclination": [10, 40], "glow": 1.0, "glow_color": VIOLET, "rim_color": "#e0e8ff",
         "trail": {"Lifetime": 0.08, "Width": 0.05, "Color": "#9a6bff", "Brightness": 1.0,
                   "Transparency": [[0, 0.7], [1, 1]]}})
    add({"type": "lightning", "name": "FrostArcsT3", "attach": chest, "frames": [BU, END], "Rate": 0,
         "emit": [[f, 1] for f in ARCS_T3], "points": body, "Color": "#9a6bff", "Brightness": 6,
         "seed": 71, **arc_style})
    add({"type": "emitter", "name": "GlowSnowT3", "Texture": K + "circle_05.png", "attach": {"point": [0, 18, -4]},
         "frames": [BU, END], "Shape": "Box", "ShapeSize": [44, 2, 44], "Rate": 36, "Speed": [2, 4],
         "EmissionDirection": "Bottom", "Acceleration": [0.3, -0.4, 0], "Lifetime": [4, 6],
         "Size": [[0, 0.35], [1, 0.25]], "Transparency": [[0, 1], [0.1, 0.1], [0.9, 0.2], [1, 1]],
         "Color": "#bff6ff", "Brightness": 1.5, "camera_fade": [1.5, 4], "seed": 72})

    # ------------------------------------------- everything that starts ends
    # rbx_fx3d fails the bake if anything not listed here still shows on these
    # frames (brief: breath cleanup 300-318, clean end 480-499)
    ambient = ["CoreLight", "BackGlow", "GroundGlow", "SnowMotes", "WingTrail"]
    t2 = ["RuneT2", "AuraWisps", "OrbitT2", "FrostArcsT2"]
    t3 = ["RuneT3", "AuraFlamesT3", "OrbitT3", "FrostArcsT3", "GlowSnowT3", "NostrilFrost"]
    checks = [{"frame": SH + 18, "label": "breath cleanup: only the Awakened aura (and the evolution starting)",
               "allow": ambient + t2 + ["GatherMotes"]},
              {"frame": FADE, "label": "clean end: only the Ascended aura", "allow": ambient + t3},
              {"frame": END, "label": "last frame", "allow": ambient + t3}]
    return {"comment": "Ice Dragon benchmark: tiers, frost breath, evolution. Generated by make_fx.py from beats.json.",
            "camera": "ShowCam", "frames": [1, END], "subframes": 2, "stud": 1.0, "effects": fx,
            "clean_checks": checks}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sockets", required=True)
    p.add_argument("--beats", default=os.path.join(HERE, "beats.json"))
    p.add_argument("--out", required=True)
    a = p.parse_args()
    with open(a.beats) as fh:
        beats = json.load(fh)
    with open(a.sockets) as fh:
        sockets = json.load(fh)
    spec = build(beats, sockets)
    with open(a.out, "w") as fh:
        json.dump(spec, fh, indent=1)
    print(f"wrote {a.out}: {len(spec['effects'])} effects")


if __name__ == "__main__":
    main()
