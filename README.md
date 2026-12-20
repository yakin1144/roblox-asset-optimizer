# Roblox Asset Optimizer

![License: MIT](https://img.shields.io/badge/license-MIT-green) ![Blender 4.2+](https://img.shields.io/badge/Blender-4.2%2B-orange) ![Roblox R15](https://img.shields.io/badge/Roblox-R15-blue)

**Generate pro-timed Roblox animations, game-ready models, VFX flipbooks, sound
effects, character movement, in-game cutscenes and cinematic renders.**

<p align="center"><img src="docs/aura-showcase.gif" width="640" alt="R15 hero charges an aura, bursts, dashes and throws a slash wave that breaks a pillar"></p>
<p align="center"><sub>Made only with this toolkit: rig and moves (<code>rbx_animate.py</code>), 40 baked effects (<code>rbx_fx3d.py</code> + <code>rbx_vfx.py</code>), synced sounds (<code>rbx_sfx.py</code>), rendered with <code>rbx_cinematic.py</code>. Rebuild it with <a href="examples/aura-showcase">examples/aura-showcase</a>.</sub></p>

A Roblox + Blender production toolkit, packaged as an AI agent skill and as
plain command-line scripts. It takes you from a raw model to a game-ready asset,
from a blank rig to pro-timed animations (or retargeted free mocap), from nothing
to flipbook VFX and royalty-free sound effects, and from a Blender camera to an
in-game cutscene or a rendered YouTube/Shorts video. Drop-in Luau modules wire
the VFX, sound and movement into your game.

## Features

| Area | Script | What it does |
|---|---|---|
| **Assets** | `scripts/roblox_optimize.py` | Audits and cleans AI-generated or high-poly models, smooth-shades them, decimates to a triangle budget, bakes normal/colour maps from the high-poly, splits meshes over Roblox's 20,000-triangle limit, exports FBX/GLB + textures + report |
| **Animation** | `scripts/rbx_animate.py` | Builds an R15 rig (IK legs/arms, FK/IK switches), generates idle / walk / run / jumpstart / fall / land / attack / hit clips, has polish passes (overlap, ease, cycle, retime, hit-stop), validates against Roblox import rules, benchmarks against pro timing, and exports one FBX per animation |
| **Animation library** | `scripts/rbx_keyframes.py` | Reads `.rbxm` / `.rbxmx` KeyframeSequences without Studio: list, analyse timing, and import R15 animations onto the Blender rig |
| **Cutscenes** | `scripts/rbx_cutscene.py` | Exports a Blender camera (plus animated objects and markers) to an `.rbxmx` with a ready-made `CutscenePlayer` Luau module: letterbox, skip, HUD hide, marker events |
| **Retargeting** | `scripts/rbx_retarget.py` | Puts Mixamo, Unreal-mannequin style and other humanoid animations (FBX/GLB) onto the R15 rig: auto bone map, rest-pose alignment (T/A-pose), rotation transfer, hip scaling, in-place option |
| **VFX** | `scripts/rbx_vfx.py` | Generates 1024 px flipbook sheets (shockwave, slash, sparks, impact, smoke, explosion, lightning, orb, flame, aura, ground cracks, ring burst) with recommended ParticleEmitter settings, packs any rendered frame sequence into a Roblox flipbook, previews as GIF, writes Luau presets. Pure Python, no Blender |
| **VFX in videos** | `scripts/rbx_fx3d.py` | Bakes Roblox-style effects into a Blender scene from a JSON spec that uses ParticleEmitter names and units: emitters with flipbooks, trails, beams (Roblox Bezier and texture rules), lightning, shockwave rings, slash waves, energy pillars, ground decals, growing ice crystals, orbiting shards, floating and blasted debris, keyed lights and materials, glow outlines. Specs use Roblox property names and studs, so emitter, beam and light numbers carry over to a game; effects a game version cannot show the same way (crystals, debris, lightning, rune decals) are listed per benchmark |
| **Creatures** | `scripts/rbx_creature.py` | Brings a custom rig (dragon, pet, boss) into Blender with its PBR textures (Roblox emissive formula) and its game clips, finds VFX sockets (mouth, chest, wing tips...), and sequences clips with per-clip speed and cross-fades |
| **SFX** | `scripts/rbx_sfx.py` | Synthesises 41 royalty-free game sounds (hits, whooshes, explosions, footsteps, UI, power-ups, egg hatch, roar, frost beam start / loop / stop, frost-arc crackle, shatter, evolution riser and burst, fire charge / fireball / burning loop, seamless aura and wind beds) with pitch variants, each normalised to a -1 dBTP true peak; layers sounds; checks clipping, true peak, loudness and loop seams on WAV, OGG or a video's audio; lays sounds on a cue sheet by frame and measures their sync in the final video. Pure Python |
| **Luau kits** | `luau/*.luau` | `VFXKit` (spawn, camera shake, hit-stop, impact frames, flashes, FOV kick, shockwaves), `SFXKit` (Audio API mixer with buses, 3D sound, music ducking), `MovementKit` (sprint, dash, double/wall jump, slide, coyote time, jump buffer), `ProceduralAnim` (lean, look-at, foot IK), `AuraKit` (tiered creature auras: glow, bone-following sockets and shapes, bursts, distance LOD, cleanup), `BreathLogic` (server rules for breath / beam abilities), `ProjectileLogic` (server rules for fireballs and other projectiles: flight steps, landing time, blast). Game examples in `examples/` (frost breath with aura tiers, fireball): the client cosmetics are modules with their engine calls injected, so a whole cast runs in tests. Tested: `tests/luau/run.sh` (59 tests, plus a check that the example configs still use the rendered benchmarks' numbers) |
| **Quality loop** | `templates/`, `benchmarks/` | Effect brief, saved prompt, hypothesis log, 100-point rubric, independent review handoff, final report; the Ice Dragon (beam, tiers, evolution) and Lava Dragon (fireball) benchmarks are the worked examples |
| **Cinematics** | `scripts/rbx_cinematic.py` | One-command render setup (YouTube / 4K / Shorts presets, AgX colour, motion blur, day or night lighting, bloom, DOF, handheld shake), 8 shot types with automatic cuts, MP4 render with audio, anime impact frames, vignette, GIF and PNG frames |

## Why the animations feel right

Timing comes from measuring real professional Roblox animation packs:
median values from 636 clips, resampled at 30 fps.

| Clip | Anticipation | Strike | Recovery | What it means |
|---|---|---|---|---|
| Attack | 12f | 4f | 11f | ~40% of the clip is the wind-up |
| Cast | 15f | 4f | 17f | Long charge, fast release |
| Hit react | 0f | 5f | 11f | No anticipation; it snaps in |
| Jump (in game) | 0f | 3f | 6f | Short takeoff; Fall and Land are separate clips |
| Run cycle | about 16f per loop | | | Slower reads as jogging |

`rbx_animate.py benchmark` scores your own clips against these ranges and
tells you which way to push.

## Gallery

**Aura power-up showcase** (`examples/aura-showcase`, every frame from the toolkit):

| Charge | Burst |
|---|---|
| ![Charging: aura wisps, lightning, floating rocks](docs/showcase-charge.jpg) | ![Burst: energy pillar, shockwaves, ground cracks](docs/showcase-burst.jpg) |
| **Slash wave** | **Hero pose** |
| ![Slash wave flying at the pillar](docs/showcase-slash.jpg) | ![Final pose with a steady aura](docs/showcase-hero.jpg) |

| Generated animations | Asset optimizer | Cinematic renders |
|---|---|---|
| ![Generated animations: idle, walk, run, jump, fall, land, attack, hit](docs/animations.gif) | ![Asset optimizer: decimated and baked](docs/asset-optimizer.png) | ![Cinematic Shorts render](docs/cinematic.png) |

<sub>Every animation clip is generated by <code>rbx_animate.py generate</code>, timed against 636 professional Roblox animations.</sub>

**VFX library** (`rbx_vfx.py library`, 8 of 64 frames each, tinted with the preset colours):

![Generated flipbook VFX](docs/vfx-library.png)

Guides in `references/`:
- `animation-craft.md`: animation principles, timing charts, combat feel and camera language, plus a table of timing measured from 636 professional Roblox animations.
- `ingame-animation.md`: rig rules, FBX settings, Studio import, Luau playback and Animation Graphs.
- `cutscenes-and-cinematics.md`: in-game cutscenes and the episode production workflow.
- `vfx.md`: how pro effects are layered, every ParticleEmitter/Beam/Trail setting that matters, flipbooks, mesh VFX, the combat juice stack, ready recipes, performance budgets, and baking the same effects into rendered videos.
- `sfx.md`: sound design rules, the Audio API (AudioPlayer/Emitter/Listener/Wire/effects), mixing levels and common sound sets.
- `movement.md`: MovementKit vs the Character Controller Library (with a custom-ability example), feel numbers, animation hookup, procedural animation and camera feel.
- `modelling-quality.md`: the upgrade checklist that makes models look good, PBR/SurfaceAppearance specs, stylised Roblox look, tools.
- `resources.md`: official docs, community tutorials, tools and free asset libraries with their licences.
- `baku.md`: optional [Baku](https://github.com/anomalyco/baku) runtime for fast interactive QA.
- `pro-benchmarks.json`: aggregate timing statistics used by `benchmark`.

## Requirements

- **Blender 4.2 LTS or newer** (tested on 5.3)
- **ffmpeg** on your PATH (for preview and video output)
- For `.rbxm` reading: `pip install lz4 zstandard`
- For `rbx_vfx.py` / `rbx_sfx.py`: Python 3.9+ with `pip install numpy pillow` (no Blender needed)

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

# Retarget free mocap onto the rig
blender -b -P scripts/rbx_retarget.py -- --rig rig.blend --source Running.fbx --in-place --out run.blend

# VFX flipbooks and sound effects (plain Python)
python scripts/rbx_vfx.py make slash --out slash.png --preview
python scripts/rbx_vfx.py pack "renders/smoke_####.png" --out smoke_sheet.png
python scripts/rbx_sfx.py make hit --variants 4 --out hit.ogg

# In-game cutscene
blender -b scene.blend -P scripts/rbx_cutscene.py -- --name Intro --out ./cutscenes

# Rendered video
blender -b ep.blend -P scripts/rbx_cinematic.py -- setup --preset shorts --subject Hero
blender -b ep.blend -P scripts/rbx_cinematic.py -- shot --type close --subject Hero --start 1 --end 48
blender -b ep.blend -P scripts/rbx_cinematic.py -- render --out ep.mp4 --audio voice.wav

# Same VFX in a video: bake effects, night look + bloom, impact frames, GIF
blender -b fight.blend -P scripts/rbx_cinematic.py -- setup --look night --bloom 0.8 --engine cycles
blender -b fight.blend -P scripts/rbx_fx3d.py -- --spec fx.json
blender -b fight.blend -P scripts/rbx_cinematic.py -- render --out fight.mp4 --impact-frames 80 --gif fight.gif

# The whole showcase above, end to end
BLENDER=/path/to/blender examples/aura-showcase/make.sh

# A creature with its game clips: stage, sequence, bake effects
blender -b -P scripts/rbx_creature.py -- stage --model Dragon.fbx --textures Textures --clips clips/*.rbxm --out dragon.blend --sockets-json sockets.json
blender -b -P scripts/rbx_creature.py -- sequence --blend dragon.blend --clips "Idle:0-60,Charge@0.6,Release~3" --out shot.blend

# Sound QC and sync
python scripts/rbx_sfx.py check sfx/*.wav
python scripts/rbx_sfx.py sync cues.json final.mp4

# The two creature benchmarks, end to end (the dragons are not in this repo:
# point DRAGON at your own rig folder; see benchmarks/README.md)
DRAGON=/path/to/IceDragon BLENDER=/path/to/blender benchmarks/dragon/make.sh
DRAGON=/path/to/LavaDragon BLENDER=/path/to/blender benchmarks/lava-fireball/make.sh

# Luau tests (Luau CLI tools on PATH or in LUAU_BIN)
tests/luau/run.sh
```

## Into Roblox Studio

- **Models:** Home tab, then Import 3D, then the exported `.fbx`. Put the baked PNGs on a SurfaceAppearance (ColorMap / NormalMap).
- **Animations:** Avatar tab, Animation Editor, select an R15 rig, then **...** > Import > From FBX Animation (Rig Type: R15). Save, then publish to get the animation ID.
- **VFX / SFX:** import the PNG / OGG in the Asset Manager, copy the IDs, then use `assets/vfx/generated/VFXPresets.luau`, `luau/VFXKit.luau` and `luau/SFXKit.luau` (ModuleScripts in ReplicatedStorage).
- **Movement:** `luau/MovementKit.luau` in ReplicatedStorage, started from a LocalScript in StarterCharacterScripts.
- **Creature auras and abilities:** `luau/AuraKit.luau` + `luau/BreathLogic.luau` and the scripts in `examples/dragon-breath/`; projectiles: `luau/ProjectileLogic.luau` and `examples/dragon-fireball/` (setup and a Studio smoke test in each README).
- **Cutscenes:** right-click ReplicatedStorage, Insert from File, then the `.rbxmx`. See `references/cutscenes-and-cinematics.md` for the LocalScript.

## Notes

- Animation packs you buy keep their own licence. The tools only read files you
  point them at; publish edited animations under the account that owns the
  licence and don't redistribute pack data. `pro-benchmarks.json` contains
  aggregate statistics only, no animation data.
- Bundled assets are CC0 only (our generated VFX/SFX and the Kenney Particle Pack); see `assets/CREDITS.md`. Other libraries are linked from `references/resources.md`.
- Not affiliated with Roblox Corporation.

## License

[MIT](LICENSE) © 2026 yakin1144
