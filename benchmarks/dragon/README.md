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
Awakened aura bed sound, and `camera_fade` (the render fades smoke and
frost-wave particles that come close to the camera; a Roblox ParticleEmitter
has no such property, so in game the frost-wave rings can sweep past a close
camera at full opacity). A game version of these would need its own work
(decals or Beams for runes and rings, MeshParts for crystals and debris, a
Beam chain for lightning).

The brief planned one continuous take; the build uses 11 shots so each phase
is framed where it reads (side-on charge and release, wide impact, head
recovery, target cleanup). Every shot stays on the same side of the
dragon-to-target line, so the dragon never flips screen direction at a cut.

## Results

Round 4 build (render at 40 %, 768x432, 10 samples, Cycles on CPU):

| Check | Result |
|---|---|
| Frames | 499 (16.63 s at 30 fps), H.264 + AAC |
| Sounds | 19 of 19 pass `rbx_sfx.py check` |
| Soundtrack | -15.6 LUFS, peak -1.0 dBFS, true peak -1.0 dBTP, no clipping, no DC drift |
| Sync in the final MP4 | 6 of 6 cues (awaken 100, release 213, impact 216, beam stop 266, shatter 300, evolve 394) at 0.0 ms |
| Clean checks | pass at 318, 480 and 499 (only the listed aura effects still show) |
| Scorch cracks | hold their fullest cell until they fade |
| Render time | about 8.3 s per frame overall; the round 4 frames (394-499) took 8.9 s each |

How the frames were made: the round 3 render was stopped by the build
environment after frame 273, and frames 274-499 were rendered by running the
same render command again on the same bake (`rbx_cinematic.py render
--frames-dir` keeps frames already on disk; the round 3 reviewer measured the
273/274 seam as no larger than its neighbours). For round 4 only effects that
start at the burst (394) changed, so `make.sh` re-baked and re-mixed
everything and re-rendered frames 394-499; frames 1-393 are the round 3
frames.

Round 4 changes, measured:

| Change | Before (round 3) | After (round 4) |
|---|---|---|
| Ascended rune `RuneT3` brightness after the burst | 2.4, then 2.0 | 1.4, then 1.2 |
| Mean linear luminance, frames 460-499 (beam hold 250-266 is 0.060) | 0.110 | 0.103 |
| Second shock ring `EvolveShock2` | burst + 6 frames, Brightness 2.5 | burst + 10 frames, Brightness 1.6 |
| Contact sheet | 16 PNG panels, frame numbers only | 20 panels from the final MP4, one per phase, built by `make.sh` (`panels.json`, `scripts/rbx_contact.py`) |
| Soundtrack rebuilt at the current `rbx_sfx.py` | differed by -75 dBFS RMS | byte-identical |

The Ascended hold is still brighter overall than the beam hold (0.103
against 0.060): dimming the rune alone moved it 6 %. The round 4 reviewer
traced the rest to a mid-tone wash from the violet and teal `AuraFlamesT3`
behind the body and the rune in the bottom third.

The mix is still mono (open since round 1).

Reviews: round 1 67, round 2 74 (two critical defects), round 3 83 (none),
round 4 85 (none): the gate (85, no critical defects) is met with no
margin. Still open after round 4: the mono mix, a test of the server
script's wiring, the Studio smoke test, the Ascended mid-tone level, the
floor flicker at 394-399 (at the limit, not over it), and the polish items
in `reviews/round-4.md`.
