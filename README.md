# Roblox Asset Optimizer

A Roblox + Blender production toolkit, packaged as an AI agent skill and as
plain command-line scripts. It takes you from a raw model to a game-ready asset,
from a blank rig to pro-timed animations, and from a Blender camera to an
in-game cutscene or a rendered YouTube/Shorts video.

## Features

| Area | Script | What it does |
|---|---|---|
| **Assets** | `scripts/roblox_optimize.py` | Audits and cleans AI-generated or high-poly models, smooth-shades them, decimates to a triangle budget, bakes normal/colour maps from the high-poly, splits meshes over Roblox's 20,000-triangle limit, exports FBX/GLB + textures + report |
| **Animation** | `scripts/rbx_animate.py` | Builds an R15 rig (IK legs/arms, FK/IK switches), generates idle / walk / run / jumpstart / fall / land / attack / hit clips, has polish passes (overlap, ease, cycle, retime, hit-stop), validates against Roblox import rules, benchmarks against pro timing, and exports one FBX per animation |
| **Animation library** | `scripts/rbx_keyframes.py` | Reads `.rbxm` / `.rbxmx` KeyframeSequences without Studio: list, analyse timing, and import R15 animations onto the Blender rig |
| **Cutscenes** | `scripts/rbx_cutscene.py` | Exports a Blender camera (plus animated objects and markers) to an `.rbxmx` with a ready-made `CutscenePlayer` Luau module: letterbox, skip, HUD hide, marker events |
| **Cinematics** | `scripts/rbx_cinematic.py` | One-command render setup (YouTube / 4K / Shorts presets, AgX colour, motion blur, 3-point lighting, DOF, handheld shake), 8 shot types with automatic cuts, MP4 render with audio |

Guides in `references/`:
- `animation-craft.md`: animation principles, timing charts, combat feel and camera language, plus a table of timing measured from 636 professional Roblox animations.
- `ingame-animation.md`: rig rules, FBX settings, Studio import, Luau playback and Animation Graphs.
- `cutscenes-and-cinematics.md`: in-game cutscenes and the episode production workflow.
- `baku.md`: optional [Baku](https://github.com/anomalyco/baku) runtime for fast interactive QA.
- `pro-benchmarks.json`: aggregate timing statistics used by `benchmark`.

## Requirements

- **Blender 4.2 LTS or newer** (tested on 5.3)
- **ffmpeg** on your PATH (for preview and video output)
- For `.rbxm` reading: `pip install lz4 zstandard`

## Install as a skill

Copy the `roblox-asset-optimizer` folder into your agent's skills directory
(the folder that holds `SKILL.md`), or zip the folder and upload it where
your agent accepts skills. Then ask for what you want in plain words, for example
"make a sword attack animation for R15" or "optimize this model for Roblox".

## Quick start (command line)

All scripts run headless: `blender -b -P <script> -- <arguments>`.
On Windows use the full path, e.g. `"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"`.

```bash
# Optimize a model
blender -b -P scripts/roblox_optimize.py -- --input model.glb --tri-budget 6000 --preview

# Rig + animations
blender -b -P scripts/rbx_animate.py -- rig --out rig.blend
blender -b -P scripts/rbx_animate.py -- generate --blend rig.blend --anims all --out anims.blend
blender -b -P scripts/rbx_animate.py -- benchmark --blend anims.blend
blender -b -P scripts/rbx_animate.py -- export --blend anims.blend --out ./fbx

# Read an animation pack and load clips onto the rig
python scripts/rbx_keyframes.py list pack.rbxm
blender -b -P scripts/rbx_keyframes.py -- import pack.rbxm --rig rig.blend --out ref.blend --only "Run,Idle"

# In-game cutscene
blender -b scene.blend -P scripts/rbx_cutscene.py -- --name Intro --out ./cutscenes

# Rendered video
blender -b ep.blend -P scripts/rbx_cinematic.py -- setup --preset shorts --subject Hero
blender -b ep.blend -P scripts/rbx_cinematic.py -- shot --type close --subject Hero --start 1 --end 48
blender -b ep.blend -P scripts/rbx_cinematic.py -- render --out ep.mp4 --audio voice.wav
```

## Into Roblox Studio

- **Models:** Home tab, then Import 3D, then the exported `.fbx`. Put the baked PNGs on a SurfaceAppearance (ColorMap / NormalMap).
- **Animations:** Avatar tab, Animation Editor, select an R15 rig, then **...** > Import > From FBX Animation (Rig Type: R15). Save, then publish to get the animation ID.
- **Cutscenes:** right-click ReplicatedStorage, Insert from File, then the `.rbxmx`. See `references/cutscenes-and-cinematics.md` for the LocalScript.

## Notes

- Animation packs you buy keep their own licence. The tools only read files you
  point them at; publish edited animations under the account that owns the
  licence and don't redistribute pack data. `pro-benchmarks.json` contains
  aggregate statistics only, no animation data.
- Not affiliated with Roblox Corporation.
