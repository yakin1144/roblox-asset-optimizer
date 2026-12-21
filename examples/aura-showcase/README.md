# Aura power-up showcase

<p align="center"><img src="../../docs/aura-showcase.gif" width="640" alt="Aura power-up, burst, dash and slash wave"></p>

A 6.7-second trailer shot made only with this toolkit: an R15 hero charges an
aura, bursts, dashes and throws a slash wave that breaks a pillar. Every step
is one of the toolkit's scripts, so it doubles as a worked example.

```bash
BLENDER=/path/to/blender ./make.sh                 # full 1080p, 48 samples
PERCENT=50 SAMPLES=12 BLENDER=... ./make.sh        # quick look
```

The GIF above was rendered at 67% size (1286x723) with 12 samples on a 4-core
CPU, about 24 seconds a frame. Stills: `docs/showcase-*.jpg`.

| Step | Tool | What it does here |
|---|---|---|
| Rig | `rbx_animate.py rig` | R15 rig with IK legs |
| Hero, moves, arena, camera | `build_scene.py` (uses `rbx_animate.Keyer`) | outfit, glowing eyes, sword; pose-to-pose moves: calm, charge with tremble, squash, burst, dash, slash with a 3-frame hit-stop; night arena; 6 camera shots with baked shake |
| Look | `rbx_cinematic.py setup` | Cycles, AgX, motion blur, CPU bloom |
| Textures | `rbx_vfx.py` | `aura`, `cracks`, `flame`, `orb`, `smoke`, `impact` sheets + Kenney CC0 sprites |
| VFX | `rbx_fx3d.py --spec fx.json` | 40 effects: aura wisps, embers, lightning, floating rocks, energy pillar, shockwaves, ground cracks, dash streak, sword trail, slash wave, pillar explosion, glow outline, lights |
| Sound | `rbx_sfx.py make` + `layer` | charge, burst, dash, slash, impact, explosion, synced to the frames |
| Render | `rbx_cinematic.py render` | MP4 with audio, anime impact frames, vignette, GIF, PNG frames |

## Beats (30 fps)

| Frame | Beat | Effects |
|---|---|---|
| 1-24 | calm stance | faint aura, embers, ground glow |
| 25-79 | charge, crouch, tremble | aura ramps up, lightning, rocks float, dust swirl |
| 80 | **burst** | energy pillar, flash, star, 3 shockwave rings, sparks, dust ring, ground cracks, rocks blasted, impact frames |
| 116-122 | dash | dust puff, body streak, speed lines |
| 128-131 | slash (contact 131, hit-stop 3f) | sword trail, contact flash |
| 131-143 | slash wave flies | crescent with afterimages, sparks, moving light |
| 143 | wave hits the pillar | flash, blast, smoke, sparks, ring, pillar top shatters into rocks, impact frames |
| 150-200 | hero pose | steady aura |

## Taking it into Roblox

`fx.json` uses ParticleEmitter property names and units, so each `emitter`
entry is a Studio emitter: upload the sheet (View > Asset Manager > Import),
set `Texture` to the asset ID and copy the other values. `rate_keys` and
`brightness_keys` become a tween or a script that changes `Rate` /
`Brightness` over time; `emit` entries are `emitter:Emit(count)` calls (see
`VFXKit.spawn`). Rings, the pillar and the crescent are Neon parts or meshes
tweened in size and transparency (`VFXKit.shockwaveRing`). Lightning is a
`Beam` or the `lightning` flipbook. The moves export with
`rbx_animate.py export`; the sounds are in `assets/sfx/generated/`.
