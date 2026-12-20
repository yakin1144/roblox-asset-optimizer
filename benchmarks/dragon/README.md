# Ice Dragon benchmark

The first benchmark: a production dragon rig (67 bones, FBX, PBR textures)
with its own game clips. It shows the three aura tiers (Hatchling, Awakened,
Ascended), a frost breath with all 8 ability phases and an 8-phase evolution,
with generated, synced sound. The in-game version is
`examples/dragon-breath/`.

The dragon (mesh, textures, clips) belongs to its game and is not in this
repository; renders of it are not committed.

## Rebuild

```bash
DRAGON=/path/to/IceDragon BLENDER=/path/to/blender benchmarks/dragon/make.sh
WORK=/tmp/ice ...            # work folder (default benchmarks/dragon/work)
STOP=bake ...                # stop before the render (scene_fx.blend, sound, reports)
PERCENT=100 SAMPLES=24 ...   # final quality (default 40 % = 768x432, 10 samples)
```

`DRAGON` is the folder with `IceDragon_rig.fbx`, the clip `.rbxm` files and
the `Roblox_1K` texture folder. Needs Blender 4.2+ (tested 5.3), Python 3
with numpy and Pillow, and ffmpeg. The render reuses frames already in
`WORK/frames`, so delete that folder for a clean build.

| Output | What it is |
|---|---|
| `out/ice_dragon.mp4` | the video, 499 frames at 30 fps with the soundtrack |
| `out/sync.json` | where each sharp sound lands in the final MP4, against its frame |
| `clean_checks.json` | which effects still show on the clean-check frames (318: breath over; 480 and 499: the end); the bake fails if any is not on the allowed list |
| `sfx/cues.json`, `sfx/soundtrack.wav` | the cue sheet (frames from `beats.json`) and the mix |
| `sfx/qc.json`, `sfx/sync_mix.json` | per-sound QC (peak, true peak, loudness, loop seams) and the sync in the mix |
| `fx_ice.json` | the 70 effects as an `rbx_fx3d.py` spec |
| `sockets.json`, `sequence.json` | effect sockets found on the rig, and the clip timeline |

| File here | What it does |
|---|---|
| `BRIEF.md` | the effect brief, written before the build: beats, space, sound, rules, acceptance criteria |
| `PROMPT.md` | the saved prompt the build followed |
| `HYPOTHESES.md` | ideas logged before testing, with what each test showed |
| `beats.json` | every frame number, the clip timeline, palette and tier values |
| `build_scene.py` | frozen-lake arena, lights, the 11 camera shots |
| `make_fx.py` | the effects, generated from `beats.json` and the rig's sockets |
| `make_sfx.py` | 17 generated sounds, QC, the cue sheet, the mix and its sync report |
| `make.sh` | everything above, end to end |
| `reviews/` | the independent reviews, verbatim |

## Render and game: what is shared, what is render-only

The render is a showcase of the same design, not a recording of the game.

Shared, and checked by `tests/shared/check_shared.py` (it fails if they
drift apart):

* Timing: charge 37 frames (1.23 s) and beam 54 frames (1.8 s) =
  `ability.windup` and `duration` in `DragonBreathConfig`; clip speeds
  (charge 0.6x, release 1x, recover 0.75x) = `animSpeeds`.
* Palette and tier glow strengths 0.35 / 1.1 / 2.4 (`beats.json` = 
  `DragonAuraConfig`), on Roblox's emissive formula. The render's violet is
  #7a45ff because Blender's AgX view desaturates the brief's #8b7bff; the
  check maps one to the other.
* Every Roblox property of the three beam layers and of the suction,
  sparkle, muzzle, sparks, smoke and steam emitters, the Awakened wisps,
  Ascended flames, both flashes, both shard bursts and both frost waves;
  their textures (from the comments next to the asset ids); where each
  starts (a point on an Attachment, or a shape the size of its socket part);
  the burst counts; the tier emitter rates; mouth and impact light colours.
* One known difference, printed on every run: the render aims the recovery
  steam forward, the game sends it along the head's up axis.
* The sounds: the same `rbx_sfx.py` presets (the bundled `.ogg` files in
  `assets/sfx/generated/` use seed 1, the render seed 7, so the noise
  details differ). Not checked by the script.

Game only: the `Motes` emitter (the render has its own arena snow instead).
Light brightness is not compared: the render's lights are in watts.

Render-only (no game equivalent in `examples/dragon-breath/`): rune circle
decals, orbiting shards, frost lightning arcs and their crackles, crystal
eruption and crystal ring, shockwave rings, the light pillar, ground cracks,
ice debris, beam mist and shard spray, frost-gather streams, wing trails, the
Awakened aura bed sound. A game version of these would need its own work
(decals or Beams for runes and rings, MeshParts for crystals and debris, a
Beam chain for lightning).

The brief planned one continuous take; the build uses 11 shots so each phase
is framed where it reads (side-on charge and release, wide impact, head
recovery, target cleanup). Every shot stays on the same side of the
dragon-to-target line, so the dragon never flips screen direction at a cut.

## Results

See the results table and the reviews; numbers are filled in from the last
build (`out/sync.json`, `sfx/qc.json`).
