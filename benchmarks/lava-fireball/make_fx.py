"""
make_fx.py - write the rbx_fx3d spec for the Lava Dragon fireball from
beats.json and the creature's sockets (rbx_creature.py stage --sockets-json).

  python make_fx.py --sockets work/sockets.json --out work/fx_lava.json

The second benchmark: a different rig, element (fire) and ability type
(projectile instead of a beam). Same rules as the ice benchmark: Roblox
property names and studs, one-shots as Emit bursts, a sharp and a soft layer
per beat, and every effect that starts also ends or is fading out by the
last frame (the clean checks list what may still show there).
The fireball speed is solved from the beats, so the front of the ball touches
the target exactly on the impact frame.
"""

import argparse
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
G = "assets/vfx/generated/"
K = "assets/vfx/kenney-particle-pack/"
BALL_RADIUS = 0.6           # studs: half the visible core size


def build(b, sockets):
    pal = b["palette"]
    fps = b["fps"]
    C, R, I, REC, END = b["charge"], b["release"], b["impact"], b["recover"], b["end"]
    L = R + 1                                   # the ball leaves the mouth one frame after the release pose
    P, pr = b["pillar"], b["pillar_radius"]
    mouth_r = b["mouth_release"]
    face_z = P[2] + pr                          # front face of the target (it faces +Z, back at the dragon)
    hit = [P[0], mouth_r[1], face_z]
    travel = abs(face_z - mouth_r[2]) - BALL_RADIUS
    speed = travel / ((I - L) / fps)            # studs per second
    glow = b["glow"]
    fire = [[0, pal["yellow"]], [0.35, pal["orange"]], [0.75, pal["red"]], [1, pal["deep"]]]

    def sock(name, **extra):
        s = sockets[name]
        a = {"bone": s["bone"], "local": s["local"]}
        a.update(extra)
        return a

    mouth = sock("Mouth")
    ball = {"path": {"from": mouth, "frame": L, "velocity": [0, 0, -speed], "until": I}}
    fx = []
    add = fx.append

    # ------------------------------------------------------------ ambient + tier
    add({"type": "material_keys", "name": "BodyGlow", "materials": "Lava_Body", "input": "Emission Strength",
         "flicker": 0.04, "keys": [[1, glow["idle"]], [C, glow["idle"]], [C + 20, glow["charge"] * 0.7],
                                   [R - 3, glow["charge"]], [R, glow["release"]], [R + 6, glow["charge"]],
                                   [I, glow["charge"]], [REC, glow["after"] * 1.2], [REC + 30, glow["after"]],
                                   [END, glow["after"]]]})
    add({"type": "light", "name": "CoreLight", "attach": sock("Chest", offset=[0, 1.5, -2.5]), "Color": pal["orange"],
         "radius": 1.2, "flicker": 0.1, "keys": [[1, 250], [C, 250], [R - 2, 700], [R, 1200], [I, 600],
                                                  [REC + 20, 350], [END, 350]]})
    add({"type": "emitter", "name": "ArenaEmbers", "Texture": K + "circle_05.png", "attach": {"point": [0, 0.5, -6]},
         "Shape": "Box", "ShapeSize": [36, 1, 36], "Rate": 26, "Lifetime": [3, 5], "Speed": [0.8, 2],
         "EmissionDirection": "Top", "Acceleration": [0.3, 0.5, 0], "Size": [[0, 0.14], [1, 0.06]],
         "Transparency": [[0, 1], [0.1, 0.1], [0.85, 0.3], [1, 1]], "Color": [[0, pal["yellow"]], [1, pal["red"]]],
         "Brightness": 3, "max_particles": 4000, "camera_fade": [2.0, 5.0], "seed": 1})
    add({"type": "emitter", "name": "BackEmbers", "Texture": K + "circle_05.png", "attach": sock("Back"),
         "Shape": "Box", "ShapeSize": [1.4, 0.5, 2.4], "Rate": 10,
         "rate_keys": [[1, 1], [C, 1], [R, 2.5], [I, 1.5], [REC, 1], [END, 1]], "Lifetime": [0.8, 1.4],
         "Speed": [0.6, 1.4], "EmissionDirection": "Top", "Acceleration": [0, 1.2, 0],
         "Size": [[0, 0.12], [1, 0.04]], "Color": [[0, pal["yellow"]], [1, pal["red"]]], "Brightness": 4, "seed": 2})
    add({"type": "emitter", "name": "BackHeat", "Texture": G + "aura_grid8x8.png", "attach": sock("Back", offset=[0, -0.4, 0]),
         "Shape": "Cylinder", "ShapeSize": [1.6, 1.0, 2.6], "Rate": 7,
         "rate_keys": [[1, 1], [C, 1], [R - 5, 2.2], [R, 2.5], [I + 10, 1.2], [END, 1]], "Lifetime": [0.7, 1.0],
         "Speed": [0.4, 0.9], "EmissionDirection": "Top", "Acceleration": [0, 1.0, 0],
         "Size": [[0, 0.9], [0.5, 1.5], [1, 1.1]], "Transparency": [[0, 1], [0.3, 0.55], [0.7, 0.65], [1, 1]],
         "Color": [[0, pal["yellow"]], [0.5, pal["orange"]], [1, pal["deep"]]], "Brightness": 1.2,
         "Orientation": "FacingCameraWorldUp", "LockedToPart": True, "ZOffset": -1.5, "seed": 3})

    # ------------------------------------------------- anticipation + charge
    add({"type": "emitter", "name": "ChargeSuction", "Texture": K + "circle_05.png", "attach": mouth,
         "frames": [C + 4, R], "Shape": "Sphere", "ShapeSize": [5, 5, 5], "ShapeStyle": "Surface",
         "ShapeInOut": "Inward", "Speed": [5, 6], "Lifetime": [0.42, 0.5], "Rate": 40,
         "rate_keys": [[C + 4, 0.3], [R - 8, 1.0], [R, 1.4]], "Orientation": "VelocityParallel", "Squash": 2.5,
         "Size": [[0, 0.3], [1, 0.08]], "Transparency": [[0, 1], [0.3, 0.1], [1, 0]],
         "Color": [[0, pal["orange"]], [1, pal["yellow"]]], "Brightness": 4, "LockedToPart": True, "seed": 10})
    add({"type": "emitter", "name": "ChargeOrb", "Texture": G + "orb_grid8x8.png", "attach": sock("Mouth", offset=[0, 0, -0.35]),
         "frames": [C + 8, L], "Rate": 30, "Lifetime": 0.15, "Speed": 0, "LockedToPart": True, "Size": 1.0,
         "size_keys": [[C + 8, 0.15], [R - 4, 0.75], [R, 0.85], [L, 0.3]], "Color": pal["yellow"],
         # kept below the launch and impact flashes: the brightest values belong to those beats
         "Brightness": 2.2, "brightness_keys": [[C + 8, 0.6], [R - 8, 0.9], [R, 0.8]], "ZOffset": 0.5, "seed": 11})
    add({"type": "emitter", "name": "MouthFlames", "Texture": K + "flame_01.png", "attach": mouth,
         "frames": [C + 10, R], "Rate": 18, "rate_keys": [[C + 10, 0.4], [R - 10, 1], [R, 1.4]],
         "Shape": "Sphere", "ShapeSize": [0.6, 0.6, 0.6], "Speed": [0.4, 1.2], "EmissionDirection": "Top",
         "Acceleration": [0, 2.5, 0], "Lifetime": [0.3, 0.5], "Size": [[0, 0.6], [0.5, 0.9], [1, 0.3]],
         "Rotation": [-20, 20], "Color": fire, "Brightness": 1.0, "Orientation": "FacingCameraWorldUp",
         "seed": 12})
    add({"type": "decal", "name": "GroundCracks", "Texture": G + "cracks_grid8x8.png",
         "attach": sock("Head", height=0.04), "follow": False, "frames": [C + 6, REC + 30], "flip_frames": [C + 6, R],
         "Size": 7, "alpha_keys": [[C + 6, 1], [REC, 1], [REC + 30, 0]],
         "brightness_keys": [[C + 6, 2], [R, 4.5], [I, 3], [REC + 30, 1]], "Color": pal["orange"],
         "Brightness": 1.0, "Rotation": 20})
    add({"type": "light", "name": "MouthLight", "attach": sock("Mouth", offset=[0, 0.4, -0.9]), "Color": pal["orange"],
         "radius": 0.5, "flicker": 0.18, "keys": [[C, 0], [C + 10, 120], [R - 2, 600], [R, 2200], [R + 4, 800],
                                                  [I, 400], [REC, 100], [REC + 20, 0]]})

    # --------------------------------------------------------------- release
    # seen in the close-up (the cut to the wide is after the flash), so sized for a camera ~3 studs away
    add({"type": "emitter", "name": "MuzzleFlash", "Texture": K + "star_05.png", "attach": mouth, "emit": [[L, 1]],
         "LockedToPart": True, "Lifetime": 0.15, "Speed": 0, "Size": [[0, 2.0], [1, 0.8]],
         "Transparency": [[0, 0], [1, 1]], "Color": pal["yellow"], "Brightness": 3, "ZOffset": 3, "seed": 20})
    add({"type": "emitter", "name": "MuzzleGlow", "Texture": K + "circle_05.png", "attach": mouth, "emit": [[L, 1]],
         "LockedToPart": True, "Lifetime": 0.12, "Speed": 0, "Size": [[0, 1.0], [1, 1.3]],
         "Transparency": [[0, 0.1], [1, 1]], "Color": pal["yellow"], "Brightness": 2.5, "ZOffset": 2,
         "seed": 23})
    add({"type": "emitter", "name": "MuzzleBurst", "Texture": K + "fire_01.png", "attach": mouth, "emit": [[L, 14]],
         "EmissionDirection": [0, 0, -1], "SpreadAngle": [35, 35], "Speed": [5, 10], "Drag": 4,
         "Lifetime": [0.25, 0.4], "Rotation": [0, 360], "Size": [[0, 0.9], [1, 0.35]], "Color": fire,
         "Brightness": 1.2, "seed": 21})
    for i, (fr, r1) in enumerate(((L, 1.2), (L + 3, 0.9))):
        add({"type": "ring", "name": f"MuzzleRing{i}", "attach": mouth, "frame": fr, "duration": 0.15,
             "radius": [0.2, r1], "thickness": [0.2, 0.03], "Color": pal["orange"], "Brightness": 2.5,
             "axis": [0, 0, -1], "follow": True})
    add({"type": "emitter", "name": "MuzzleSmoke", "Texture": K + "smoke_04.png", "attach": mouth, "emit": [[L + 1, 6]],
         "EmissionDirection": [0, 0.4, -1], "SpreadAngle": [25, 25], "Speed": [1.5, 3], "Drag": 2,
         "Acceleration": [0, 1, 0], "Lifetime": [0.8, 1.3], "Rotation": [0, 360], "Size": [[0, 0.5], [1, 1.8]],
         "Transparency": [[0, 0.4], [1, 1]], "Color": "#5a4a44", "LightEmission": 0, "LightInfluence": 0.7,
         "seed": 22})

    # ------------------------------------------------------ projectile flight
    flight = [L, I]
    add({"type": "emitter", "name": "BallCore", "Texture": G + "orb_grid8x8.png", "attach": ball, "frames": flight,
         "Rate": 30, "Lifetime": 0.1, "Speed": 0, "LockedToPart": True, "Size": BALL_RADIUS * 3.2,
         "Color": [[0, pal["yellow"]], [1, pal["orange"]]], "Brightness": 2.0, "ZOffset": 1, "seed": 30})
    add({"type": "emitter", "name": "BallFlames", "Texture": K + "fire_01.png", "attach": ball, "frames": flight,
         "Rate": 120, "Shape": "Sphere", "ShapeSize": [BALL_RADIUS * 2] * 3, "Speed": [0.5, 2], "SpreadAngle": [360, 360],
         "Lifetime": [0.15, 0.28], "Rotation": [0, 360], "RotSpeed": [-90, 90], "Size": [[0, 1.2], [1, 0.4]],
         "Color": fire, "Brightness": 0.8, "seed": 31})
    add({"type": "emitter", "name": "BallSmoke", "Texture": K + "smoke_08.png", "attach": ball, "frames": flight,
         "Rate": 40, "Speed": [0.3, 1.0], "SpreadAngle": [360, 360], "Lifetime": [0.5, 0.9], "Rotation": [0, 360],
         "Size": [[0, 0.5], [1, 1.8]], "Transparency": [[0, 0.55], [1, 1]], "Color": "#3a302c",
         "LightEmission": 0, "LightInfluence": 0.7, "seed": 32})
    add({"type": "emitter", "name": "BallSparks", "Texture": K + "circle_05.png", "attach": ball, "frames": flight,
         "Rate": 50, "Speed": [2, 6], "SpreadAngle": [360, 360], "Acceleration": [0, -15, 0],
         "Lifetime": [0.2, 0.4], "Size": [[0, 0.18], [1, 0.04]], "Squash": 2, "Orientation": "VelocityParallel",
         "Color": pal["yellow"], "Brightness": 4, "seed": 33})
    half = BALL_RADIUS * 0.6
    add({"type": "trail", "name": "BallStreak",
         "attach0": {"path": {"from": sock("Mouth", offset=[0, half, 0]), "frame": L, "velocity": [0, 0, -speed], "until": I}},
         "attach1": {"path": {"from": sock("Mouth", offset=[0, -half, 0]), "frame": L, "velocity": [0, 0, -speed], "until": I}},
         "frames": flight, "Lifetime": 0.08, "Color": [[0, pal["yellow"]], [0.3, pal["orange"]], [1, pal["red"]]],
         "Transparency": [[0, 0.35], [1, 1]], "Brightness": 1.5, "profile": [[0, 0], [0.5, 1], [1, 0]],
         "subframes": 4})
    add({"type": "light", "name": "BallLight", "attach": ball, "Color": pal["orange"], "radius": 0.5, "flicker": 0.15,
         "keys": [[L - 1, 0], [L, 1500], [I - 1, 1500], [I, 0]]})

    # ---------------------------------------------------------------- impact
    add({"type": "emitter", "name": "ImpactFlash", "Texture": K + "star_05.png", "attach": {"point": hit},
         "emit": [[I, 1]], "Lifetime": 0.2, "Speed": 0, "Size": [[0, 12], [1, 4]], "Transparency": [[0, 0], [1, 1]],
         "Color": pal["yellow"], "Brightness": 6, "ZOffset": 4, "seed": 40})
    # the hot centre of the blast: the flipbook is matte (LightEmission 0), so it needs a glowing core
    add({"type": "emitter", "name": "ImpactCore", "Texture": K + "circle_05.png", "attach": {"point": hit},
         "emit": [[I, 1]], "Lifetime": 0.3, "Speed": 0, "Size": [[0, 3], [1, 4.5]],
         "Transparency": [[0, 0], [0.3, 0.35], [1, 1]], "Color": [[0, pal["yellow"]], [1, pal["red"]]],
         "Brightness": 2, "LightEmission": 1, "LightInfluence": 0, "ZOffset": 2, "seed": 46})
    # the sheet is pre-coloured and lit from the upper left: no tint, little rotation
    # (3 overlapping, one per frame, from a 0.8-stud sphere = the game's impact part, so the
    # mass is uneven and the lobes grow one after another instead of three discs at once)
    add({"type": "emitter", "name": "ImpactBlast", "Texture": G + "explosion_grid8x8.png", "attach": {"point": hit},
         "emit": [[I, 1], [I + 1, 1], [I + 2, 1]], "Shape": "Sphere", "ShapeSize": [0.8, 0.8, 0.8], "Speed": [0.1, 0.5], "Lifetime": [0.75, 0.9],
         "Rotation": [-35, 35], "Size": [[0, 5.4, 1.6], [1, 7.2, 1.8]], "Transparency": [[0, 0], [0.75, 0.15], [1, 1]],
         "Color": "#ffffff", "Brightness": 1.0, "LightEmission": 0, "ZOffset": 1, "seed": 41})
    add({"type": "emitter", "name": "ImpactFire", "Texture": K + "fire_01.png", "attach": {"point": hit},
         "emit": [[I, 12]], "Shape": "Sphere", "ShapeSize": [2, 2, 2],   # a Sphere emits outward
         "SpreadAngle": [75, 75], "Speed": [3, 7], "Drag": 3, "Acceleration": [0, 4, 0], "Lifetime": [0.3, 0.5],
         "Rotation": [0, 360], "Size": [[0, 2.0], [1, 0.8]], "Transparency": [[0, 0.1], [0.7, 0.4], [1, 1]],
         "Color": [[0, pal["orange"]], [0.5, pal["red"]], [1, pal["deep"]]], "Brightness": 1.0, "seed": 42})
    add({"type": "emitter", "name": "ImpactSparks", "Texture": K + "circle_05.png", "attach": {"point": hit},
         "emit": [[I, 50]], "EmissionDirection": [0, 0.3, 1], "SpreadAngle": [80, 80],
         "Speed": [12, 28], "Acceleration": [0, -40, 0], "Drag": 1.2, "Lifetime": [0.4, 0.8],
         "Size": [[0, 0.3], [1, 0.06]], "Squash": 2.2, "Orientation": "VelocityParallel",
         "Color": [[0, pal["yellow"]], [1, pal["orange"]]], "Brightness": 2.5, "seed": 43})
    add({"type": "emitter", "name": "ImpactSmoke", "Texture": K + "smoke_08.png", "attach": {"point": hit},
         "frames": [I, I + 30], "Rate": 12, "rate_keys": [[I, 1.5], [I + 30, 0.4]], "Shape": "Sphere",
         "ShapeSize": [3, 3, 3], "Speed": [2, 5], "EmissionDirection": "Top", "SpreadAngle": [40, 40],
         "Acceleration": [0, 3, 0], "Lifetime": [1.4, 2.2], "Rotation": [0, 360], "RotSpeed": [-25, 25],
         "Size": [[0, 2.5], [1, 9]], "Transparency": [[0, 0.4], [1, 1]], "Color": [[0, "#7a665c"], [1, "#4a3e38"]],
         "LightEmission": 0, "LightInfluence": 0.5, "seed": 44})
    add({"type": "ring", "name": "ImpactGroundRing", "attach": {"point": [P[0], 0, face_z + 0.6], "height": 0.12},
         "frame": I, "duration": 0.5, "radius": [0.8, 7], "thickness": [0.8, 0.15], "Color": pal["orange"],
         "Brightness": 1.2, "axis": "up"})
    add({"type": "ring", "name": "ImpactAirRing", "attach": {"point": [hit[0], hit[1], face_z + 0.3]}, "frame": I,
         "duration": 0.22, "radius": [0.3, 1.8], "thickness": [0.3, 0.04], "Color": pal["orange"], "Brightness": 1.0,
         "axis": [0, 0, 1]})
    add({"type": "debris", "name": "ImpactRocks", "attach": {"point": [P[0], 1.6, face_z]}, "spawn_box": [2, 2, 1],
         "count": 12, "size": [0.25, 0.6], "blast_frame": I, "appear_frame": I + 9, "blast_speed": [8, 18],
         "blast_up": [0.4, 0.9], "gravity": 80, "color": "#2a2220", "glow": "#ff3a0a", "glow_strength": 0.35,
         "glow_keys": [[I, 1.0], [I + 20, 0.5], [I + 45, 0.15]],   # the rocks cool, then sink away
         "end_frame": I + 45, "end": "sink", "end_time": 0.5, "end_spread": 0.2, "seed": 45})
    add({"type": "light", "name": "ImpactLight", "attach": {"point": [hit[0], 2.8, face_z + 1.8]}, "Color": pal["orange"],
         "radius": 1.5, "flicker": 0.15, "keys": [[I - 1, 0], [I, 7000], [I + 4, 2200], [I + 20, 800],
                                                   [I + 50, 250], [I + 70, 0]]})
    add({"type": "decal", "name": "ScorchGround", "Texture": G + "cracks_grid8x8.png",
         "attach": {"point": [P[0], 0, face_z + 0.9], "height": 0.03}, "follow": False, "frames": [I, END],
         "flip_frames": [I, I + 6], "Size": 3.5, "Color": [[0, pal["orange"]], [0.3, pal["red"]], [1, pal["deep"]]],
         "alpha_keys": [[I, 1], [END - 12, 0.8], [END, 0]], "brightness_keys": [[I, 2], [I + 10, 1.2], [I + 40, 0.8], [END, 0.6]],
         "Brightness": 1.0, "Rotation": -25})
    add({"type": "decal", "name": "ScorchFace", "Texture": K + "scorch_01.png",
         "attach": {"point": [hit[0], hit[1], face_z + 0.06]}, "axis": [0, 0, 1], "follow": False, "frames": [I, END],
         "Size": 1.6, "Color": [[0, pal["yellow"]], [0.3, pal["orange"]], [1, pal["deep"]]],
         "alpha_keys": [[I, 1], [END - 12, 0.8], [END, 0]], "brightness_keys": [[I, 2.5], [I + 10, 1.4], [I + 40, 0.9], [END, 0.6]],
         "Brightness": 1.0, "Rotation": 10})

    # --------------------------------------------- dissipation and recovery
    add({"type": "emitter", "name": "LingeringFire", "Texture": K + "flame_03.png",
         "attach": {"point": [hit[0], hit[1] + 0.2, face_z - 0.2]}, "frames": [I + 2, I + 55], "Rate": 22,
         "rate_keys": [[I + 2, 1.5], [I + 20, 1], [I + 55, 0.2]], "Shape": "Box", "ShapeSize": [1.4, 2.0, 0.5],
         "Speed": [0.4, 1.2], "EmissionDirection": "Top", "Acceleration": [0, 3.5, 0], "Lifetime": [0.4, 0.8],
         "Size": [[0, 1.2], [0.5, 1.8], [1, 0.8]], "Rotation": [-20, 20], "Color": fire, "Brightness": 1.0,
         "Orientation": "FacingCameraWorldUp", "ZOffset": 0.5, "seed": 50})
    add({"type": "emitter", "name": "ImpactEmbers", "Texture": K + "circle_05.png", "attach": {"point": hit},
         "frames": [I, I + 60], "Rate": 20, "rate_keys": [[I, 1.5], [I + 60, 0.1]], "Shape": "Box",
         "ShapeSize": [3, 3, 3], "Speed": [1, 3], "EmissionDirection": "Top", "Acceleration": [0.3, 3, 0],
         "Lifetime": [1.2, 2.0], "Size": [[0, 0.16], [1, 0.05]], "Color": [[0, pal["yellow"]], [1, pal["red"]]],
         "Brightness": 4, "seed": 51})
    add({"type": "emitter", "name": "MouthSmoke", "Texture": K + "smoke_08.png", "attach": mouth,
         "frames": [I, REC + 25], "Rate": 8, "rate_keys": [[I, 1], [REC, 0.6], [REC + 25, 0.2]],
         "EmissionDirection": [0, 0.6, -1], "SpreadAngle": [20, 20], "Speed": [0.8, 1.6], "Acceleration": [0, 0.8, 0],
         "Lifetime": [1.0, 1.6], "Rotation": [0, 360], "Size": [[0, 0.3], [1, 1.2]],
         "Transparency": [[0, 0.35], [1, 1]], "Color": "#8a766c", "LightEmission": 0, "LightInfluence": 0.5,
         "seed": 52})
    # clean checks (rbx_fx3d fails the bake if anything else still shows): by the
    # end only the ambient effects and the impact's fading smoke, embers and
    # scorch marks are left; the rocks, bursts, ball and charge are gone
    ambient = ["CoreLight", "ArenaEmbers", "BackEmbers", "BackHeat"]
    fading = ["ImpactSmoke", "ImpactEmbers", "MouthSmoke", "LingeringFire", "ScorchGround", "ScorchFace",
              "ImpactLight"]                    # the light is off from I + 70
    checks = [{"frame": END - 6, "label": "rocks gone, only the fading aftermath", "allow": ambient + fading},
              {"frame": END, "label": "last frame", "allow": ambient + fading}]
    meta = {"speed_studs_per_s": round(speed, 3), "launch_frame": L, "impact_frame": I, "hit": hit}
    return {"comment": "Lava Dragon fireball benchmark. Generated by make_fx.py from beats.json.",
            "camera": "ShowCam", "frames": [1, END], "subframes": 2, "stud": 1.0, "meta": meta,
            "clean_checks": checks, "effects": fx}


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
    m = spec["meta"]
    print(f"wrote {a.out}: {len(spec['effects'])} effects, fireball {m['speed_studs_per_s']} studs/s, "
          f"frames {m['launch_frame']}-{m['impact_frame']}")


if __name__ == "__main__":
    main()
