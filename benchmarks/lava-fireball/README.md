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
| `make_fx.py` | 35 effects as an `rbx_fx3d.py` spec, generated from the beats and the rig's sockets; solves the fireball speed from the beats |
| `make_sfx.py` | generates the 5 sounds, checks them, writes the cue sheet and the soundtrack, measures the sync in the mix |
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

| Check | Result |
|---|---|
| Video | 158 frames, 5.27 s, H.264 + AAC |
| Sounds (`rbx_sfx.py check`) | 5 of 5 ok; the fire loop seam 0.04x, RMS ratio 1.85 (limit 2.0) |
| Soundtrack | -16.3 LUFS, peak -1.0 dBFS, true peak -0.84 dBTP |
| Sync in the final MP4 | launch (74) and impact (83): 0.0 ms |
| Fireball speed solved from the beats | 29.033 studs/s, frames 74 to 83 |
| Render time | about 4 to 6 s per frame on 4 CPU cores (Cycles) |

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

Each pass was checked on stills of the frames in question before the full
render.

## Independent reviews

Saved verbatim in `reviews/`.
