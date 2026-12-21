# Changelog

## 2026-12-21: ice dragon rounds 3-4, phase contact sheets

### Added
- `scripts/rbx_contact.py`: contact sheet taken from the final MP4 (so fades
  and impact frames show as the viewer sees them), one labelled panel per
  phase from a `panels.json`. The ice benchmark's `make.sh` builds it as
  step 8. Why: the round 3 review found two evolution phases missing from a
  hand-made sheet.

### Changed
- Ice benchmark: Ascended rune dimmed (2.4/2.0 to 1.4/1.2), second evolution
  shock ring moved to burst + 10 frames at Brightness 1.6. Measured effect:
  Ascended mean luminance 0.110 to 0.103 (the beam hold is 0.060), so only
  part of the round 3 value-plan finding is fixed.
- `tests/luau/mock.luau`: types for ParticleEmitter `ShapePartial`,
  Attachment `Position`/`WorldPosition` and Instance `Name`.
- Docs: `camera_fade` listed as render-only; the reproducibility note now
  says the soundtrack was re-mixed after the true-peak ceiling and rebuilds
  byte for byte again.

### Reviews
- Ice dragon round 3: 83, no critical defects. Round 4: 85, no critical
  defects, so the gate is met with no margin. Lava fireball stops at 80 after
  its four rounds.

### Not done (recommended by reviewers, left open)
- Stereo mix, a mock test of the breath server script's wiring, the Studio
  smoke tests: need work outside a render tweak (panning in `cue_mix`, a
  fake Players service, Roblox Studio).
- Ascended mid-tone level, floor flicker margin at 394-399, awaken sparkle
  sprites, frost gather, an arc across the body, nostril puffs: each needs
  another render round, and the four-round limit is used.

## 2026-12-20: creatures, auras, abilities and the production loop

Built and tested on two real game creatures (a 67-bone ice dragon and a lava
dragon, each with its own game clips), with an independent review loop.
Details: `benchmarks/dragon/` and `benchmarks/lava-fireball/`.

### Added
- `scripts/rbx_creature.py`: stage a creature rig with its PBR textures
  (Roblox emissive formula: BaseColor x Mask x Tint x Strength) and its game
  clips; find VFX sockets; sequence clips with per-clip range, speed and
  cross-fade (`Name:a-b@speed~blend`).
- `scripts/rbx_fx3d.py`: new effect types `beam` (Roblox Bezier and texture
  rules, shoot-out / retract keys), `decal`, `crystals` (travelling growth,
  shatter or sink), `orbiters` (with trails), `material_keys`; `lerp`,
  `orbit` and `path` attachments (`path` flies a projectile in a straight
  line and stops on `until`); emitter `size_keys` and `camera_fade` (fades
  particles that come close to the lens instead of letting them pop);
  lightning between body `points` with `max_length` and strikes on given
  frames (`emit`, so sounds can be cued on them), bolts that follow their
  moving anchors; beam `soft_ends` (feathered start and end).
- `scripts/rbx_vfx.py`: `explosion` redrawn as a billowing fireball
  (domain-warped puffs, lit from the upper left, white-hot core that cools
  into smoke); the bundled `explosion_grid8x8.png` was regenerated.
- `scripts/rbx_sfx.py`: 17 creature and ability presets (roar, frost charge,
  beam start / loop / stop, ice impact, crystal growth, shatter, evolve riser
  and burst, ascended loop, frost puff, wind loop, wing flap, frost-arc
  crackle, seamless aura bed) and 3 fire presets (fire charge, fireball
  launch, seamless fire loop, smoky exhale, rock clatter), 43 in all, each
  normalised to a -1 dBTP true
  peak;
  `check` (peak, true peak, LUFS, clipping, DC, loop seam), `cue` (cue sheet
  to soundtrack) and `sync` (cue timing measured in the final video), all of
  which read WAV, OGG, MP3 or video. Ready files in `assets/sfx/generated/`.
- `scripts/rbx_cinematic.py`: `--fade-in`, `--fade-out` (picture and sound).
- `luau/AuraKit.luau`: tiered auras with bone-following sockets, volume
  sockets (welded to the body, or following a bone) for shaped emitters,
  bursts, distance LOD with hysteresis (writes only on band change) and
  complete cleanup.
- `luau/BreathLogic.luau`: pure, tested server rules for a breath / beam
  ability (cooldown, aim clamp, beam and cone tests, falloff, target pick).
- `luau/ProjectileLogic.luau`: pure, tested server rules for a projectile
  (windup and cooldown, exact flight time per step, swept hit test through a
  Spherecast callback, range, blast falloff, target cap, line of sight).
- `examples/dragon-breath/`: server-authoritative frost breath and aura tiers
  for Roblox, with a Studio smoke test. The client cosmetics are a module
  (`DragonBreathFX`) with its engine calls injected; the LocalScript only
  builds the Roblox side.
- `examples/dragon-fireball/`: server-authoritative fireball (the server
  sweeps the ball every Heartbeat and applies the blast; clients draw the
  ball on the server's clock), with a Studio smoke test; client cosmetics in
  the `FireballFX` module.
- `tests/luau/`: 59 unit tests with a mock that refuses property names the
  Roblox API reference does not list, checks value types and enum names, and
  runs a virtual clock; whole breath and fireball casts are played in it
  (nothing left after a cast, late clients, a dragon untagged mid-cast, LOD,
  clip speeds, no clip left playing after the recovery).
  `run.sh` also compiles and analyses every Luau file and runs the drift
  check.
- `tests/shared/check_shared.py`: compares the three example game configs
  with the two rendered benchmarks (754 values: emitter properties, textures,
  emitter shapes and sizes, beam layers, burst counts and gaps, palette, tier
  glow, timing, ball speed and radius, clip speeds) and fails on any
  difference not listed with its reason.
- `scripts/rbx_creature.py sequence --kicks`: additive recoils (bone
  rotations on a Combine track above the clips) for a release clip that is
  only a held pose.
- `FireballConfig.emitGaps`: burst particles one gap apart (the three blast
  lobes grow one frame apart); a hot `Core` emitter under the matte blast
  flipbook.
- `scripts/rbx_fx3d.py`: debris `end_frame` (rocks sink or shrink away,
  staggered) and `glow_keys` (hot rocks cool down); orbiter `shape`;
  `clean_checks` (which effects may still show on given frames; the bake
  fails otherwise) with `--report`.
- `benchmarks/dragon/`: brief, saved prompt, hypothesis log, generators,
  `make.sh`, reviews, and a README with the rebuild commands and what the
  render shares with the game version and what is render-only.
- `benchmarks/lava-fireball/`: the second benchmark: another rig, element
  (fire) and ability type (projectile), with a procedural lava material.
- `examples/aura-showcase/`: R15 aura power-up trailer (README GIF and stills
  in `docs/`).
- Textures: `aura_grid8x8`, `cracks_grid8x8`, `rune`, `beam`, `shard`.
- Docs: `references/creatures-and-auras.md`, `production-loop.md`,
  `quality-rubric.md`, `troubleshooting.md`, `research/README.md`;
  `templates/` (brief, prompt, hypothesis log, review handoff, final report).

### Fixed
- Sounds on a cue sheet were placed one frame late (`frame / fps` instead of
  `(frame - start_frame) / fps`); the old sync check measured against the same
  formula, so it could not see it. Showcase audio re-timed.
- NLA cross-fades were silently 0 (Blender ignores blend values while
  auto-blend is on): pose pops between clips.
- `rbx_creature.py stage` overwrote the output without clips when clip paths
  were wrong; it now stops with an error.
- Odd frame sizes (`--percent 33`, `67`) broke the H.264 encode.
- `.fbx` / `.glb` rigs can be used with `rbx_keyframes.py import` (it used to
  open only `.blend` files).
- Point lights showed as hard discs in glossy floors.
- Benchmark renders showed a ghost of the old shot on the first frame after
  a camera cut (motion blur at Blender's default `CENTER` position sampled
  the old shot). Cuts now happen half a frame early (`hold_cuts`); the cut
  frames of the ice dragon render were re-rendered.
- The breath example's inward suction emitter sat on an Attachment, so it
  emitted from a single point instead of a sphere; it now uses a part that
  follows the head bone.
- `rbx_sfx.py check`, `cue`, `layer` and `sync` stopped on OGG files.
- Breath client (found by the first independent review): the `AuraTier`
  connection was never disconnected, so tagging a dragon again added a second
  one and a tier change after untagging hit a destroyed aura; untagging
  mid-cast left the cast running and parented new effects to destroyed
  sockets; the steam stop was scheduled from inside another step with the
  wrong base time (2.7 s of steam instead of 0.87 s, cut off at cleanup);
  animations were loaded on every cast; the cast's emitters ignored the
  distance band. All covered by tests now.
- Fireball client: untagging mid-flight left the cast running, and a later
  message made a new rig for the untagged dragon; animations were loaded on
  every cast.
- Ice dragon render (first review): smoke waves popped as they reached the
  camera (`camera_fade`); near-white alpha smoke read as grey (tinted ice
  blue); the violet Ascended accent was lost under AgX (darker, saturated
  violet); the breath was re-cut so the release, impact, recovery and cleanup
  are all on screen without crossing the line of action.
- The README said the render shows the same effects as the game; it does
  not. `benchmarks/dragon/README.md` now lists what is shared and what is
  render-only.
- Ice dragon render and game configs (second review, 74/100 with two
  critical defects): the game configs claimed the render's numbers but
  differed in many places (now checked by `check_shared.py`); the impact
  rocks never left the frame (they sink away from the shatter, and a clean
  check at frame 318 fails the bake if anything is left); the looping
  release clip held the open-mouth pose until the cleanup (it stops when the
  beam ends, every clip plays at the render's speed); the recovery steam
  outlived the cleanup; the evolve cracks popped on and never faded; a cut
  three frames before the burst; screen-direction flips at two cuts; grey
  impact smoke; tadpole-shaped orbiters; the Ascended aura too bright. The
  beam and smoke mocks now check the property types the configs set.
- Fireball (found with the drift check): the charge clip played at 1x
  instead of the render's 0.5x, and the release pose was held until the
  cleanup; the ball core was 1.9 studs instead of 1.92; core, smoke, flash
  and sparks started anywhere in a part instead of at a point; the render's
  sparks had 10 more than the game's. The lava rocks now cool and sink.
- Camera shake in both clients turned the camera (and the default camera
  kept the turn); it is now a position offset applied after the camera
  scripts, bound only while it runs. Servers reuse one `RaycastParams` for
  line-of-sight tests.
- 8 of the 46 bundled OGG files failed `check` (true peak above -0.5 dBTP
  after lossy encoding, clipped samples in `coin`, a DC offset in
  `fire_charge`). The OGG / MP3 export now measures the encoded file and
  re-encodes it quieter when needed. Presets are now normalised by true
  peak, not sample peak, and all 48 bundled files were regenerated: every
  one is at or below -1 dBTP.
- Sounds with a brown-noise rumble (explosion, roar, evolve burst) ended in
  over a second of constant DC offset instead of a decaying tail: the
  finisher subtracted one average for the whole file. It now uses a 20 Hz
  high-pass, so tails decay and get trimmed (the explosion went from 4.6 s
  to 2.8 s), and `check` fails a file when any quarter second sits on an
  offset ("DC drift"). The library was regenerated (`library` command).
- Decal flipbooks (`rbx_fx3d.py`) held the sheet's last cell after
  `flip_frames`; the crack sheet's last cell is empty, so lasting ground
  cracks and scorch vanished (lava: ground cracks never seen, scorch gone
  after 6 frames; ice: cracks gone during the beam). A decal now plays up to
  the sheet's fullest cell and holds it (`flip_to`).
- Lava fireball, from its first independent review: the charge orb was the
  brightest thing in the clip (launch and impact now are: bigger muzzle and
  impact flashes, a glowing core); the blast lobes started together (now one
  frame apart); dark rocks read as holes in the blast (now red-hot from the
  first frame); the smoke vanished against the sky (lighter); a recoil after
  the launch; the blast stays in the impact shot until the smoke column
  forms; a smoky exhale (was the frost preset, buried in the mix) and rock
  landings in the mix; the burning loop fades out in the game instead of
  stopping; `run.sh` fails on analyzer findings.
- Lava fireball, from its second review (76/100): the launch was small in a
  wide shot and dimmer than the charge (the close-up now holds through the
  flash and cuts to the wide on 76); the recoil was too small to see (about
  twice the angle); the blast lobes lined up (rotation spread 30 to 70
  degrees); rocks were flat cut-outs inside the core (less glow, so the crust
  shading shows, and they appear 5 frames after the impact); the mouth smoke
  was lost in the last shot (lighter); the last shot pushes in. The test
  mock now knows the Audio classes (AudioPlayer, AudioEmitter, Wire) from the
  Roblox API reference.
- Lava fireball, from its third review (76/100): the launch flash was 4.6
  times brighter than the impact and the mouth had left the close-up (the
  close-up now tilts down with the lunge and cuts to the wide on 75; smaller
  muzzle flash; bigger impact flash in the game config too); rocks appear 9
  frames after the impact, with less glow; the mix limiter now holds a true
  peak ceiling (`cue` normalises by true peak, as single sounds already did).

## 2026-12-20: VFX, SFX, movement and animation retargeting

- VFX flipbook generator, VFXKit, presets; SFX synthesiser, SFXKit (Audio
  API), 21 presets; MovementKit and ProceduralAnim; mocap retargeting;
  cutscene and cinematic tools; Kenney CC0 particle pack.

## Earlier

- Asset optimiser (`roblox_optimize.py`), R15 animation generator, demo GIF,
  gallery, timing table, MIT licence.
