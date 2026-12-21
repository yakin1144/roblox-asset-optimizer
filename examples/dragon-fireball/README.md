# Dragon fireball (Roblox)

The in-game version of the rendered Lava Dragon benchmark
(`benchmarks/lava-fireball/`): a projectile ability with the same phases and
timing as the render, and 15 of its 33 ability effects (the rest are
render-only for now; the benchmark README lists them). Its emitters, burst counts, spawn sizes, light colours, timing,
ball speed and clip speeds use the render's numbers, and
`tests/shared/check_shared.py` fails if they drift apart (one known
difference, printed on every run: the render throws the impact sparks back
toward the dragon, the game's world-aligned impact point sends them up).
Server-authoritative: the server checks the
cast, aims, flies the ball, picks the blast targets and deals the damage;
clients only ask and play the effects.

| File | Where it goes | What it does |
|---|---|---|
| `luau/ProjectileLogic.luau` | ReplicatedStorage (ModuleScript `ProjectileLogic`) | pure rules: cooldown, flight steps, landing time, blast falloff, target pick |
| `luau/BreathLogic.luau` | ReplicatedStorage (`BreathLogic`) | `clampAim`: a client's aim is only a hint |
| `luau/AuraKit.luau` | ReplicatedStorage (`AuraKit`) | mouth sockets that follow the animated head bone, distance band |
| `luau/SFXKit.luau` | ReplicatedStorage (`SFXKit`) | 3D sounds through the Audio API |
| `FireballConfig.luau` | ReplicatedStorage (`FireballConfig`) | ability numbers, emitters, lights, sounds, animations |
| `FireballServer.server.luau` | ServerScriptService (Script) | validation, cooldown, flight, blast, damage |
| `FireballFX.luau` | ReplicatedStorage (`FireballFX`) | the cosmetics: charge, ball on the server clock, blast, cleanup (engine calls injected, unit tested) |
| `FireballClient.client.luau` | StarterPlayerScripts (LocalScript) | builds the Roblox side for `FireballFX` (sounds, cached animation tracks, Spherecast, camera shake), input, tag and remote wiring |

## Set up the dragon

1. A `Model` with its `PrimaryPart` set, tag `Dragon` and a number attribute
   `OwnerUserId` (same as the breath example). An `Animator` inside if you
   want the charge and release animations.
2. In the rest pose, add an Attachment called `AuraMouth` between the jaws.
   AuraKit converts it into the head bone's axes, so the charge follows the
   animated head; the server uses it as the launch point.
3. `SoundService.ListenerLocation` = `None` (SFXKit makes its own listener).
4. Upload the textures and sounds and paste the ids into `FireballConfig`.
   Empty ids are skipped. Textures (CC0): `assets/vfx/kenney-particle-pack/`
   `circle_05.png`, `star_05.png`, `fire_01.png`, `smoke_08.png`, and
   `assets/vfx/generated/orb_grid8x8.png`, `explosion_grid8x8.png`. Sounds (CC0, made by `rbx_sfx.py`):
   `fire_charge.ogg`, `fireball_launch.ogg`, `explosion.ogg`, `fire_loop.ogg`.

## Timeline (seconds from the server's start time)

| Phase | Time | What happens |
|---|---|---|
| Anticipation + charge | 0-1.43 | charge animation (0.5x, holds the rear-back), embers pulled into the mouth (Sphere suction on a moving part), growing orb, mouth light, charge sound |
| Release | 1.43 | the server launches the ball from the mouth along the clamped aim; the charge clip hands over to the release pose (0.1 s blend), launch sound |
| Projectile | 1.43 + flight | server: a Spherecast every Heartbeat; clients: the ball drawn on the server clock (`ProjectileLogic.positionAt`): core and smoke from its centre, flames filling it, light |
| Recovery | 2.23 | the release pose stops and the idle blends back in (0.27 s) |
| Impact | landing | server picks targets in `blastRadius` (line of sight from the centre) and calls `TakeDamage`; clients: flash, billowing blast flipbook, fire, sparks, smoke, embers, light, impact sound, burning loop, camera shake within 60 studs |
| Dissipation | +1.0 | smoke and embers stop emitting, burning loop stops, light fades over 1.5 s |
| Cleanup | +3.3 | every instance made for the cast is destroyed |

Untagging, destroying or streaming out the dragon ends its cast at once; a
message that arrives after that plays nothing. A cast that has started keeps
playing to its end even if the camera moves out of LOD range; a new one only
starts within range, with fewer particles in the far band.

At the benchmark's distance the flight is 8.71 studs = 0.30 s (frames 74 to
83 in the render); `tests/luau/test_projectilelogic.luau` checks that number.

## What the server checks

* The caster is found from `OwnerUserId`; a client never names a dragon,
  a target, a hit position or damage.
* `ProjectileLogic.request`: busy for windup + recovery, cooldown 4 s.
* The aim goes through `BreathLogic.clampAim`: NaN or wrong types fall back
  to the dragon's facing; anything else is clamped to within 30 degrees of
  the facing.
* The server flies the ball itself. Each step is one `Workspace:Spherecast`
  covering the whole step, so a fast ball cannot pass through a thin wall.
* Blast targets are taken where they are at the blast, by the server, with a
  line-of-sight raycast from the blast centre; damage falls from 30 at the
  centre to 40 % at the edge.

## Known limits

* `Spherecast` does not detect parts the sphere already touches when a step
  starts (Roblox docs), so a dragon pressed against a wall can fire through
  it. Start the cast with a short raycast from the chest to the mouth if
  that matters in your game.
* Clients stop their ball where their own Spherecast says (cosmetic only),
  then play the blast at the server's position. With high ping the blast
  can appear a few frames after the ball stops.
* The server launches from the `AuraMouth` marker in the rest pose (it does
  not run the animation), while the client's charge orb follows the animated
  head. If the release pose holds the head far from the rest pose, the ball
  starts away from the orb: move the marker to where the mouth is on the
  launch frame, or check the gap in the Studio smoke test (step 2).
* The render's recoil after the launch is an additive kick in Blender; in the
  game, key it into the release clip (see the benchmark README).

## Tests

`LUAU_BIN=/path/to/luau tests/luau/run.sh` runs the unit tests (12 for
ProjectileLogic, including every emitter's property names against the API
docs; 8 for FireballFX: a whole cast with nothing left after it, the clips at
their speeds with the release stopped after the recovery, the ball held at
this client's wall hit until the server's burst point, a late client, a dragon
untagged mid-flight, the camera leaving LOD range mid-flight, the far band, a
miss), compiles every file, runs `luau-analyze` and the drift check against
the render. The server script
and the client wrapper are compiled and analysed only: they have **not** been
run in Roblox Studio yet.

## Studio smoke test (not done yet)

1. Put the files in place, tag a dragon and set `OwnerUserId` to your id.
2. Play, press F: the charge plays at the mouth for 1.4 s, then a fireball
   flies along your camera direction (within 30 degrees of the facing), and
   the dragon is back in its idle 0.8 s after the launch.
3. At the blast the camera shakes for 0.3 s and does not end up turned. The
   sparks go up from the blast (the render throws them back toward the
   dragon; see the drift check's known differences).
4. Fire at a wall: the ball stops at the wall and bursts there.
5. Fire at an NPC model tagged `Damageable` with a Humanoid: its health drops
   (30 at the centre, less at the edge); an NPC behind a wall takes nothing.
6. Press F again at once: nothing happens until the cooldown ends.
7. Destroy (or untag) the dragon mid-charge and mid-flight: no effects or
   `FireballFX` parts are left in Workspace, no errors in the output.
8. Watch from beyond the LOD far distance (260 studs times the dragon's
   scale, `size / referenceSize`): no effects play there.
