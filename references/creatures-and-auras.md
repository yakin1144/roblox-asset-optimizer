# Creatures, auras, abilities and evolutions

For a creature from a real game (dragon, pet, boss, mount): power tiers, a
signature ability and an evolution, rendered for a trailer and shipped in
Roblox. Worked examples:

| Example | Render | Game code |
|---|---|---|
| Ice dragon: 3 tiers, frost beam, evolution | `benchmarks/dragon/` | `examples/dragon-breath/` |
| Lava dragon: fireball projectile | `benchmarks/lava-fireball/` | `examples/dragon-fireball/` |

## 1. Pipeline

| Step | Tool | Output |
|---|---|---|
| Stage the rig with its game clips and textures | `rbx_creature.py stage` | `.blend` with PBR materials (Roblox emissive formula), clips as actions, `sockets.json` |
| Lay clips end to end | `rbx_creature.py sequence --clips "Idle:0-60,Charge@0.6,Release:0-60~3"` | NLA timeline with cross-fades; `name:a-b` range, `@speed`, `~blend` frames |
| Arena, lights, camera shots | your `build_scene.py` (see the benchmark's) | scene `.blend` |
| Effects as data | a spec JSON (`rbx_fx3d.py` types) generated from a beats file | `fx.json` |
| Bake effects | `rbx_fx3d.py --spec` | meshes, lights, materials keyed per frame |
| Look at drafts | `build_scene.py --stills`, contact sheet | JPGs to check before the long render |
| Sound | `rbx_sfx.py make` presets, `cue`, `check`, `sync` | WAVs, soundtrack, QC and sync reports |
| Render | `rbx_cinematic.py render --audio --fade-in --fade-out` | MP4 |
| Game | `AuraKit.luau`, `BreathLogic.luau` (beams, cones), `ProjectileLogic.luau` (fireballs), example scripts | tiers, ability, LOD, cleanup |

Units: 1 Blender unit = 1 stud. Creature faces -Y in Blender (Roblox -Z).
Clip offsets from Roblox are in studs, so a 1:1 import needs no scaling.

## 2. Tiers

Each tier adds one sharp layer and one soft layer, and keeps the brightest
values for the peak moments.

| Tier | Glow (EmissiveStrength) | Light | Sharp layer | Soft layer |
|---|---|---|---|---|
| Hatchling | 0.35 | faint | frost puffs, seam glow | snow motes |
| Awakened | 1.1 | medium | rune circle, 6 orbiting shards, arcs | aura wisps behind the body |
| Ascended | 2.4 (keep under ~3: big values clamp to white) | strong, accent colour | second rune, 12 shards on two orbits | bigger aura flames, glowing snow |

The glow uses the creature's own emissive mask. Roblox: "the emissive
contribution gets added to total lighting contribution across the surface, and
the sum gets multiplied by the albedo texture" (SurfaceAppearance docs), and
EmissiveStrength / EmissiveTint can be changed by scripts. `rbx_creature.py`
renders the same formula (BaseColor x Mask x Tint x Strength) so the render
matches the game.

## 3. Ability phases (frost breath, 30 fps)

| Phase | Frames | Seconds | Animation | VFX | SFX |
|---|---|---|---|---|---|
| Anticipation | 175-190 | 0-0.5 | head rears back (charge clip at 0.6x) | mouth light ramps | charge riser starts |
| Charge | 190-212 | 0.5-1.23 | hold, jaw opens a little | motes sucked in, orb grows, ground cracks | riser peaks, cut at release |
| Release | 212-215 | 1.23 | 3-frame lunge (short cross-fade) | muzzle flash, 3 rings | release transient (sync) |
| Beam | 215-266 | 1.23-3.03 | release clip | 3 beam layers, mist, shards | beam start + loop |
| Impact | 216 on | 1.37 | | flash, crystals erupting outward, smoke, debris, light | impact (sync), crystal growth |
| Dissipation | 266-276 | 3.03-3.37 | | beam retracts mouth to target | beam stop (sync) |
| Recovery | 268-292 | 3.1-3.9 | recover clip at 0.75x | steam from the mouth | frost puff |
| Cleanup | 300-318 | 4.2-4.8 | idle | crystals shatter; nothing from the breath is left | shatter (sync) |

Rules: a long anticipation sells the hit (the 0.8 s game clip was slowed to
1.23 s); the release is the fastest moment; impact layers start within 1-2
frames of the beam arriving; every effect that starts has an end in the
timeline.

### Projectile phases (lava fireball, 30 fps)

Seconds count from the cast (frame 31). Clip strips: idle 1-31, charge clip
25-73 at 0.5x (6-frame blend in), release clip 70-106 (3-frame blend in),
idle again from 98 (8-frame blend). The release clip is a held pose, so an
additive recoil (`rbx_creature.py sequence --kicks`, from `beats.json`) turns
the chest, neck and head up and back from 74, peaks on 76 and settles by 88;
the mouth on 74, where the ball leaves, does not move.

| Phase | Frames | Seconds | Animation | VFX | SFX |
|---|---|---|---|---|---|
| Anticipation | 31-41 | 0-0.33 | head rears back (charge clip at 0.5x) | body glow starts rising, inward suction from about 40, ground cracks grow under the head from 37 (the close-up does not show the ground; they are seen from the launch on) | charge riser starts |
| Charge | 41-73 | 0.33-1.4 | hold, jaw opens | orb grows in the mouth, mouth flames, glow to 2.6, mouth light ramps | riser builds, cut at launch |
| Release | 73-74 | 1.4-1.43 | release clip; recoil 74-88 (peak 76); the close-up tilts down with the lunge and holds the launch frame, the cut to the wide is on 75 | glow peak 4.0; on 74: muzzle flash and glow (the brightest frame since the charge), 14 fire sprites, ring (second ring on 77), smoke puff on 75 | launch (sync, 74) |
| Projectile | 74-83 | 1.43-1.73 | release clip | core orb, flames, smoke, sparks, 0.08 s streak, moving light | launch tail |
| Impact | 83 | 1.73 | | flash and hot core (meant to be the brightest frames; the lava README gives the measured counts), explosion flipbook lobes on 83, 84 and 85, 12 fire sprites, 50 sparks, smoke, ground and air rings, 12 red-hot rocks from 92, light spike, scorch decals | explosion (sync, 83), rocks landing from 93 |
| Dissipation | 83-143 | 1.73-3.73 | | smoke column (seen in the impact shot until 100), lingering fire 85-138, embers until 143, light fades out by 153 | burning loop 85-143 |
| Recovery | 98-106 | 2.23-2.5 | idle blends back in | glow settles to 1.6 (the mouth smoke, 83-123, is too faint to see in the last, wide shot) | smoky exhale |
| Cleanup | 128-158 | 3.23-4.23 | idle | the rocks cool and sink from 128 (gone by 140), cracks fade out over 98-128, light by 153, scorch fades over the last 12 frames; at 158 only the last smoke and embers are still fading (clean checks at 152 and 158) | bed only |

Rules for projectiles:
* Solve the speed from the beats, so the front of the ball touches the target
  on the impact frame: `speed = (distance - ball radius) / ((impact - launch) / fps)`.
  `make_fx.py` prints it (29.03 studs/s, frames 74-83) and the ProjectileLogic
  test checks the same 9 frames.
* The ball leaves one frame after the release pose; the flash and the launch
  sound sit on that frame.
* Use the same numbers in the game: windup = cast to launch (43 frames =
  1.433 s), and the caster stays busy until the recovery frame (windup +
  0.8 s recovery = frame 98).
* Fire under AgX: bright, saturated fire turns white. Keep fire sprites at
  Brightness 1 or less with a yellow-orange-red-dark colour sequence, and let
  small sparks and the flash carry the brightest values.
* Plan the values: the launch and impact frames must be the brightest. Count
  pixels above luma 220 per frame on the stills; in round 1 the charge orb
  (4,619 px on frame 72) out-shone the launch (65) and the impact (542). A
  matte, pre-coloured explosion flipbook (LightEmission 0) needs a short
  glowing core under it, or the impact is hot for only a frame or two.
* Several flipbooks of one blast: start them one frame apart (game:
  `emitGaps`), or they read as two or three discs at once.
* Debris that flies through the blast core must glow from the first frame;
  dark rocks in front of a bright core read as holes, or as a face.
* A release clip that is a held pose needs a recoil: an additive kick on the
  neck and head (`--kicks`), timed so the mouth on the launch frame does not
  move (the ball leaves from there). In the game, key the same recoil into the
  release clip in the Animation Editor.
* Do not cut to a far shot in the middle of the billow: keep the blast in the
  impact shot until the smoke column has formed.

## 4. Evolution phases

| Phase | Frames | What happens |
|---|---|---|
| Prepare | 310-340 | crouch, the rune spins faster |
| Gather | 340-366 | energy streams into the chest, arcs, cracks, orbit tightens |
| Expand | 367-391 | rises, wings lift, light ramps |
| Pose | 391 | wings high: a beat of stillness before the hit |
| Burst | 394 | jaw snaps open: white flash, two rings, light pillar, crystal ring, impact frames, shake |
| New state | 394-415 | the next tier's aura appears at full size |
| Stabilise | 415-480 | settles to the tier's steady look |
| Clean end | 480-499 | only the persistent aura is left |

## 5. `rbx_fx3d.py` effect types for creatures

All values use Roblox names and studs. Attachments can be `{"point": [x,y,z]}`,
`{"bone": "Head", "offset": [...]}`, a socket from `sockets.json`,
`{"lerp": [a, b], "t": 0.5}` (a point between two moving attachments),
`{"orbit": {"center": a, "radius": 6, "speed": 90}}` or
`{"path": {"from": a, "frame": 74, "velocity": [0, 0, -29], "until": 83}}`
(a projectile: it leaves where `a` is on `frame`, flies in a straight line
in studs per second and stops on `until`).

| Type | Keys | Notes |
|---|---|---|
| `beam` | attach0, attach1, Width0/1, Texture, TextureMode Wrap/Stretch/Static, TextureLength, TextureSpeed, CurveSize0/1, Segments, FaceCamera; `head_keys` / `tail_keys` (shoot out / retract, 0..1), `width_keys`, `alpha_keys`, `brightness_keys`, `pulse`, `wobble`, `profile`, `soft_ends` (studs feathered at the start and end; a hard flat end reads as a cut-out) | Roblox Bezier and texture rules (Beam docs): positive TextureSpeed moves from Attachment0 to Attachment1 |
| `decal` | Texture, Size or `size_keys`, `alpha_keys`, `brightness_keys`, Rotation, RotSpeed, `spin_keys`, `flip_frames`, `flip_to`, `follow` | ground runes, cracks, scorch: the flipbook plays once over `flip_frames` up to its fullest cell and holds it, so the decal lasts until `alpha_keys` fade it (`"flip_to": "end"` plays every cell, for a sheet meant to vanish; the crack sheet grows, then fades to an empty last cell) |
| `crystals` | layout cluster / ring / line, count, radius, height, `wave_speed`, grow, flash, glow, `end_frame` + `end` shatter / sink | dark glassy ice with a Fresnel rim; delay = distance / wave_speed |
| `orbiters` | count, `radius_keys`, speed / `speed_keys`, `scale_keys`, inclination, glow, `trail` | shards on tilted orbits, optional thin trails |
| `material_keys` | material name pattern, input, keys (+ `flicker`) | e.g. the dragon's EmissiveStrength per tier |
| `emitter` | ParticleEmitter properties + `rate_keys`, `size_keys`, `emit`, `camera_fade` | smoke waves that sweep past the camera need `camera_fade` |
| `light`, `ring`, `lightning`, `trail`, `debris` | see `references/vfx.md` section 9 | lights are hidden from glossy reflections by default (a point light mirrored in an ice floor shows as a hard disc) |

## 6. In the game (`examples/dragon-breath/`, `examples/dragon-fireball/`)

* **AuraKit** (client): `AuraKit.new(model, config)`, `setTier(name)`,
  `burst(name)`, `destroy()`. Sockets follow animated bones (Attachment moved
  to `Bone.TransformedWorldCFrame` on Heartbeat; place marker Attachments in
  Studio instead of typing offsets). Shaped emitters (Sphere, Box, Cylinder,
  Disc) need a part, since on an Attachment particles spawn from one point
  and the shape size comes from the parent part: `volume = {x, y, z}` makes
  an invisible part, welded to the body, or with `bone = ...` an anchored
  one that follows the animated bone (the inward suction at the mouth). Distance LOD:
  4 bands with 10 % hysteresis, checked 4 times a second, emitter properties
  written only on a band change. Every instance it makes is removed by
  `destroy()`; retired emitters wait for their particles to expire first.
* **BreathLogic** (server, pure): `validate`, `request` (busy / cooldown),
  `ticks`, `clampAim` (rejects NaN and wrong types, clamps to 35 degrees),
  `inBeam` / `inCone`, `damageAt` (falloff), `selectTargets` (sorted, capped,
  line-of-sight callback).
* **ProjectileLogic** (server, pure): `validate`, `request`, `launch`,
  `step(ball, dt, config, sweep)` (moves the ball by its exact flight time,
  sweeps the path with your Spherecast callback, stops at range), `bursts`,
  `positionAt` (the same path for clients), `blastDamage` (linear falloff to
  `minFactor` at the edge), `blastTargets` (distance minus the target's
  radius, sorted, capped, line-of-sight callback).
* **Server** finds the caster itself, never takes targets from a client,
  applies `Humanoid:TakeDamage` on its own ticks (breath) or once on the
  server's own hit (fireball: `WorldRoot:Spherecast` each Heartbeat, which
  does not see parts the ball already overlaps at the start of a step).
* **Clients** play animation, VFX and SFX on the server's clock
  (`Workspace:GetServerTimeNow()`), so late clients skip ahead instead of
  drifting. The fireball client draws the ball with `positionAt` from the
  launch time and plays the impact where the server says it landed.
* **Client cosmetics as a module** (`DragonBreathFX`, `FireballFX`): the
  LocalScript builds a `host` table of engine calls (Instance.new, the server
  clock, task.delay/cancel, tweens, Heartbeat, raycasts, sounds, animation
  tracks, camera shake) and passes it in, so a whole cast runs in the unit
  tests on a virtual clock. Rules they follow, each caught by a test:
  - schedule every step at `startedAt + t - now()` (absolute), never relative
    to the step it is scheduled from;
  - keep every connection, timer, tween and instance a cast makes, and end
    them all on cleanup and on `GetInstanceRemovedSignal` (fires on untag and
    when the model leaves the DataModel: destroyed or streamed out);
  - store the `GetAttributeChangedSignal` connection and disconnect it on
    removal, and ignore a late signal for a removed dragon;
  - load each AnimationTrack once per dragon and id; a cast stops only the
    tracks it still owns (the next cast may already be playing them);
  - multiply emitter rates by `AuraKit.BAND_RATE[band]`; nothing new starts
    out of range, but a cast already playing finishes;
  - stop every clip the cast started when its phase ends: an ability clip
    that loops (or holds its last pose) otherwise freezes the creature until
    the cleanup; play each clip at the speed the render used
    (`animSpeeds`);
  - camera shake as a position offset bound after the camera
    (`Enum.RenderPriority.Camera.Value + 1`), only while it runs: the default
    camera reads its look direction back from `CFrame`, so a rotation shake
    leaves the camera turned.
* **Game config = render numbers, checked.** When a game config claims the
  render's numbers, `tests/shared/check_shared.py` compares them value by
  value (emitter properties, textures from the TEX comments, where each
  emitter starts: a point on an Attachment or a shape the size of its part,
  burst counts, palette, timing, clip speeds) after each side's defaults. A
  difference the game cannot avoid goes in its `KNOWN` list with the reason,
  and is printed on every run.

## 7. Checklist before you call it done

- [ ] Contact sheet shows every phase by frame number.
- [ ] `clean_checks` in the spec: the bake fails if anything but the listed
      effects still shows after a phase ends and on the last frame (debris
      needs `end_frame`).
- [ ] Silhouette readable at every tier (aura behind the body).
- [ ] Brightest values only at the release, impact and burst.
- [ ] `rbx_sfx.py check` passes (no clipping, true peak <= -0.5 dBTP, loops seamless).
- [ ] `rbx_sfx.py sync` on the final MP4: sharp cues within one frame.
- [ ] `tests/luau/run.sh` passes, including a whole cast on the virtual
      clock that leaves zero instances, connections and timers, a dragon
      untagged mid-cast, no clip still playing after the recovery, and the
      drift check (game configs vs the render).
- [ ] Camera cuts: no ghost of the previous shot on the first frame of a
      new one (motion blur samples across the cut; see
      `cutscenes-and-cinematics.md`).
- [ ] Studio smoke test (`examples/dragon-breath/README.md`,
      `examples/dragon-fireball/README.md`).
