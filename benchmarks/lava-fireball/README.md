# Lava dragon fireball benchmark

The second benchmark. The first one (`../dragon/`) proved the pipeline on an
ice dragon with a beam. This one changes the rig, the element and the ability
type, to check that the toolkit is general and not tuned to one shot:

| | Ice dragon (`../dragon/`) | Lava dragon (this folder) |
|---|---|---|
| Rig | 67-bone ice dragon, FBX, PBR textures | lava dragon, glTF, vertex-colour masks only (no textures) |
| Element | frost | fire |
| Ability | beam (continuous, ticks) | projectile (flies, hits once, blast) |
| Game code | `examples/dragon-breath/` | `examples/dragon-fireball/` |

The dragon (mesh, clips) belongs to its game and is not in this repository;
`make.sh` takes its folder as `DRAGON=...`. Renders of it are not committed.

## Files

| File | What it does |
|---|---|
| `beats.json` | every frame number (charge 31, release 73, impact 83, recovery 98, end 158), clip timeline, palette, glow per beat, target position |
| `scene.py` | procedural lava skin, basalt arena with glowing seams, target pillar, lights, 4 camera shots (cuts half a frame early, see `../../references/cutscenes-and-cinematics.md`) |
| `make_fx.py` | 37 effects as an `rbx_fx3d.py` spec, generated from the beats and the rig's sockets; solves the fireball speed from the beats |
| `make_sfx.py` | generates the 6 sounds, checks them, writes the cue sheet and the soundtrack, measures the sync in the mix |
| `make.sh` | the whole benchmark, end to end |

```bash
DRAGON=/path/to/LavaDragon BLENDER=/path/to/blender ./make.sh   # 40 %, 10 samples
STOP=bake ./make.sh                                              # stop before the render
PERCENT=100 SAMPLES=24 ./make.sh                                 # final quality
```

## The lava skin

The glTF has no textures, only vertex colours. Before building the material
each colour layer was rendered on its own: `Color.001` red is the wing
membrane, `Color.001` blue the mouth interior, `Color.003` green a crust
variation. The look follows the creator's preview image: dark basalt crust
with glowing orange cracks.

* Cracks: Voronoi distance-to-edge at two scales, warped by noise, in
  bounding-box coordinates so the pattern does not swim when the rig moves.
* Cooling mask (noise) so not every crack glows.
* Hot ramp deep red, orange, yellow; the `BodyGlow` effect keys the emission
  per beat (idle 1.0, charge 2.6, release 4.0, after 1.6).
* Bump from the cracks; roughness 0.58 on the crust, rising to 0.92 on the
  wing membrane (from its mask) so the membrane stays matte; darker membrane.

## Timeline and phases

See the phase table in `../../references/creatures-and-auras.md` (projectile
phases). The fireball leaves the mouth on frame 74 and touches the target on
frame 83: 8.71 studs in 9 frames, 29.03 studs per second, which the
ProjectileLogic test checks too.

## Results (render at 40 %, 768x432, 10 samples)

Measured on the round 4 render (after the third independent review), made
from an empty folder with `make.sh`.

| Check | Result |
|---|---|
| Video | 158 frames, 5.27 s, H.264 + AAC (mono, 44.1 kHz) |
| Sounds (`rbx_sfx.py check`) | 6 of 6 ok, no DC drift; the fire loop seam 0.04x, RMS ratio 1.85 (limit 2.0) |
| Soundtrack | -15.9 LUFS, peak -1.3 dBFS, true peak -1.0 dBTP (the mix is now limited by true peak); the exhale lifts the mix about 2 dB on frames 98-102 |
| Sync in the final MP4 | launch (74) and impact (83): 0.0 ms |
| Fireball speed solved from the beats | 29.033 studs/s, frames 74 to 83 |
| Clean-up checks (`clean_checks.json`) | pass at frames 152 and 158: only the arena ambience and the fading aftermath are left |
| Debris | 12 rocks, from frame 92 (after the hot core), cool and sink from frame 128 |
| Brightest frames (pixels above luma 220) | charge peak 72: 40; launch 74: 4,553 (one frame, in the close-up); impact 83: 3,381, 84: 2,686, 85: 1,963. The launch frame is still slightly hotter than the impact's first frame; the impact stays hot for longer. Round 1: 4,619, 65 and 542; round 2: 1,266, 844 and 2,063; round 3: 42, 8,540 and 2,032 |
| Game config vs render (`tests/shared/check_shared.py`) | 0 drifted; 1 known difference for the fireball (impact sparks direction; the check prints it with its reason on every run) |
| Render time | 9.1 s per frame on 4 CPU cores (Cycles) with the ice benchmark rendering alongside; 4.5 and 5.1 s in earlier look passes when it rendered alone |

In round 1 the first bake failed its own clean-up check ("frame 152:
ImpactLight (1 objects, 0 quads)"): the impact light fades until frame 153,
so it belongs on the fading list. The check was right; the list was wrong.

## What the game example has, and what only the render has

`examples/dragon-fireball` plays the same timeline, and 15 of the render's 33
ability effects use the same numbers (checked by the drift check): suction,
charge orb, ball core, flames and smoke, impact flash, hot core, blast lobes,
fire, sparks, smoke and embers, and the three lights. Only the render has the
mouth flames, ground cracks, muzzle flash, glow, burst, rings and smoke, the
ball's sparks and streak, the impact rings, rocks and scorch decals, the
lingering fire, the mouth smoke, the body glow keys and the recoil kick. The
lava skin is a Blender material: in Roblox, bake the veins to a texture with
an emissive mask and key `SurfaceAppearance.EmissiveStrength`
(`../../references/creatures-and-auras.md`). Add the render-only layers to
`FireballFX` the same way when the game needs them, and add each pair to the
drift check.

## Look passes (what was wrong, what fixed it)

| Pass | Problem seen in the stills | Fix |
|---|---|---|
| 1 | wings flat white, fireball weak | wrong vertex-colour mask (the membrane layer) used for the body; procedural lava material built from the creator's preview |
| 2 | fire washed out to white; flame sheets looked like candles or triangles | AgX turns bright saturated colour white: fire sprites at Brightness 1 or less with fire colour sequences; CC0 Kenney fire and flame sprites instead of the procedural sheets |
| 3 | smoke read as orange grapes | dark colours, LightInfluence 0.35, fewer and larger particles |
| 4 | muzzle and air rings too big and bright; the charge hidden behind the wing | smaller, dimmer rings; charge shot moved to a front three-quarter view |
| 5 | the last shot crossed the line of action and was cramped | camera moved to the same side as the impact shot |
| 6 | ghost of the old shot on the first frame after a cut (frame 95) | `hold_cuts`: cuts happen half a frame early |
| 7 | the explosion flipbook read as a cluster of balls (frame 96); white sheen on the wing membrane; an ember near the lens in the impact shot; one blast sprite looked weak and the fire sprites olive | `rbx_vfx.py explosion` redrawn as a billowing fireball; matte membrane (roughness from the membrane mask); `camera_fade` on the arena embers; three blast flipbooks, `fire_01` sprites with an orange-to-red sequence; the ball's streak got soft edges |
| 8 | the three blast flipbooks still read as three balls in a row (frames 84-92), and the flying rocks as black holes in the fireball; the last shot cut the dragon off at the left edge | blast flipbooks start within 0.8 studs with more size variance (one fireball with lobes; the game example spawns them in a 0.8-stud part too); rocks glow faintly (`debris` `glow`); last shot pulled back behind the dragon's shoulder, whole dragon and target in frame |
| 9 | (round 3) rocks never left; extra sparks streamed after the burst; ball flames, smoke and embers came from different sizes than the game spawns; the charge clip ran at full speed and the release clip never stopped | rocks cool and sink (`end_frame`, `glow_keys`); sparks burst only; ball flames from a 1.2-stud sphere and smoke and embers from a 3-stud spot, the same sizes as `FireballConfig`; the drift check compares them; clip speeds from `animSpeeds`, release stops after the recovery |
| 10 | (independent review, round 1) ground cracks never seen and the scorch gone after 6 frames; the charge orb brighter than the launch and the impact; a frozen pose after the launch; two or three discs and dark rocks "eyes" in the blast; smoke lost against the sky; a cut to the far shot mid-billow; a frost exhale buried in the mix | decals hold the sheet's fullest cell (`rbx_fx3d.py`); smaller, dimmer orb, bigger muzzle and impact flashes and a glowing core; additive recoil (`--kicks`); blast lobes one frame apart; rocks red-hot from frame 85; lighter smoke; the impact shot runs to frame 100; `smoke_exhale` and `rock_clatter` sounds |
| 11 | (independent review, round 2) the launch small in the wide and dimmer than the charge; the recoil too small to see; blast lobes lined up as crescents; flat red rocks inside the core; mouth smoke lost in the last shot; "35 effects" and "5 sounds" in this README | the close-up holds through the flash (cut on 76), with the flash sized for it; recoil about twice the angle; lobes rotated up to 35 degrees each way; rocks with less glow (crust shading shows), appearing 5 frames after the impact; lighter mouth smoke; the last shot pushes in; counts corrected |
| 12 | (independent review, round 3) the launch 4.6 times brighter than the impact and the mouth out of the close-up; a rock in the middle of the core; the mix's true peak at -0.67 dBTP | the close-up tilts down with the lunge and cuts on 75; smaller muzzle flash, bigger impact flash; rocks from frame 92; the mix limiter works on true peak |

Each pass was checked on stills of the frames in question before the full
render.

## Independent reviews

Saved verbatim in `reviews/`.

| Round | Score | Critical defects | Main findings |
|---|---|---|---|
| 1 | 63 | 1 (scorch decals never show) | decals hold an empty cell; launch brighter than impact |
| 2 | 76 | 0 | impact flash small; blast lobes all on one frame |
| 3 | 76 | 0 | launch staging put the mouth out of frame; launch frame 9,441 bright px |
| 4 | 80 | 0 | launch still brighter than impact; crescent edges; rocks pop on |

All four allowed rounds are used. The gate (85 with no critical defects) is not
met, so the benchmark stops at 80 and is recorded as partially validated.

### Still open after round 4 (not fixed, with reasons)

- **Launch (4,553 bright px) still brighter than impact (3,381).** The muzzle
  flash is already down from round 1; making it smaller again made the launch
  read as nothing in round 2. Next try: hold the impact flash two frames, not
  shrink the launch.
- **Crescent edges on the blast flipbook.** Comes from the sheet itself; needs
  a new explosion sheet with a softer mask, which is a new asset, not a tweak.
- **Rocks pop on at 92 and look flat.** Needs a short scale-in and a normal map
  on the rock mesh. Left for the next round.
- **Clean check counts quads, not visible coverage.** Known weakness of the
  check; a coverage version needs a per-frame alpha render.
- **Game: launch origin is server-side, fade timer is untracked, Studio not
  run.** Listed in the game example's Known limits. Needs a Studio pass.
