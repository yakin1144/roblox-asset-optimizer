# Dragon frost breath and aura tiers (Roblox)

The in-game version of the rendered Ice Dragon benchmark
(`benchmarks/dragon/`): three aura tiers and a frost breath with the same
phases as the render. The beam layers, emitters, palette, burst counts, clip
speeds and timing use the render's numbers, and `tests/shared/check_shared.py`
fails if they drift apart (one known difference, printed on every run: the
render aims the recovery steam forward, the game sends it along the head's up
axis). Server-authoritative: the server checks, aims, finds targets and deals
damage; clients only ask and play effects.

| File | Where it goes | What it does |
|---|---|---|
| `luau/AuraKit.luau` | ReplicatedStorage (ModuleScript `AuraKit`) | tier glow, socket emitters, lights, bursts, distance LOD, cleanup |
| `luau/BreathLogic.luau` | ReplicatedStorage (`BreathLogic`) | pure rules: cooldown, aim clamp, beam/cone tests, falloff, target pick |
| `luau/SFXKit.luau` | ReplicatedStorage (`SFXKit`) | 3D sounds through the Audio API |
| `DragonAuraConfig.luau` | ReplicatedStorage (`DragonAuraConfig`) | the three tiers as data |
| `DragonBreathConfig.luau` | ReplicatedStorage (`DragonBreathConfig`) | ability numbers, beam layers, emitters, sounds, animations |
| `DragonBreathServer.server.luau` | ServerScriptService (Script) | validation, cooldown, damage ticks |
| `DragonBreathFX.luau` | ReplicatedStorage (`DragonBreathFX`) | the cosmetics: auras per dragon, cast playback on the server clock, cleanup (engine calls injected, unit tested) |
| `DragonBreathClient.client.luau` | StarterPlayerScripts (LocalScript) | builds the Roblox side for `DragonBreathFX` (sounds, cached animation tracks, raycast, camera shake), input, tag and remote wiring |

## Set up the dragon

1. Dragon model: a `Model` with its `PrimaryPart` set to the dragon MeshPart,
   tag `Dragon` (Tag editor or `CollectionService:AddTag`), and a number
   attribute `OwnerUserId` = the owner's `UserId`. An `AnimationController`
   with an `Animator` inside if you want the breath animations.
2. With the dragon in its rest pose, add Attachments to the MeshPart where the
   effects start: `AuraMouth` (between the jaws), `AuraChest`, `AuraBody`
   (middle of the body), `AuraGround` (under the belly). AuraKit converts each
   into the bone's own axes, so the effects follow the animated bones.
3. Set `SoundService.ListenerLocation` to `None` (SFXKit makes its own
   listener).
4. Upload the textures and sounds and paste the ids into the two config files.
   Empty ids are skipped, so everything runs before you upload.
   Textures: `assets/vfx/generated/aura_grid8x8.png`, `beam.png`, `shard.png`;
   `assets/vfx/kenney-particle-pack/star_05.png`, `star_06.png`,
   `circle_05.png`, `smoke_04.png`. Sounds (CC0, made by `rbx_sfx.py`): upload
   `assets/sfx/generated/frost_charge.ogg`, `beam_start.ogg`, `beam_loop.ogg`,
   `beam_stop.ogg`, `ice_impact.ogg`.
5. Tier changes come from the server: `dragon:SetAttribute("AuraTier",
   "Awakened")` (or `Hatchling`, `Ascended`).

## Breath timeline (seconds from the server's start time)

| Phase | Time | Animation / VFX / SFX |
|---|---|---|
| Anticipation | 0 | charge animation (0.6x, holds the rear-back), mouth light ramps up, suction motes, charge sound |
| Charge | 0.25 | sparkles in a 3-stud sphere around the mouth |
| Release | 1.23 | charge clip hands over to the release clip (0.1 s blend), muzzle flash, 3 beam layers shoot out (0.5x, 1.25x, 1x width), release sound + beam loop, camera shake within 60 studs |
| Beam | 1.23-3.03 | server damage ticks every 0.2 s (9 ticks), beam end follows a raycast |
| Impact | 1.33 | sparks, smoke, impact light, impact sound at the beam end |
| Dissipation | 3.03 | beam thins and fades, loop stops, beam-stop sound, impact settles |
| Recovery | 3.03-3.83 | the looping release clip stops, recover clip (0.75x) until 3.83, then the idle; frost steam from the mouth 3.10-3.63 (its last puffs fade by 4.7) |
| Cleanup | 6.03 | every instance made for the cast is destroyed |

Every step is scheduled at `startedAt + t` on the server clock
(`Workspace:GetServerTimeNow()`), so a late client jumps ahead (it skips the
charge if the release has passed) and nothing drifts. Untagging, destroying
or streaming out the dragon ends its cast and its aura at once. Far away, the
cast's emitters use `AuraKit.BAND_RATE` (half rate in the middle band, a
fifth in the far band, nothing out of range).

## What the server checks

* The caster is found by the server from `OwnerUserId`; a client never names
  a dragon or a target.
* Cooldown and "busy" state per dragon (`BreathLogic.request`).
* The client's aim is only a hint: NaN, wrong types and zero vectors fall
  back to the facing, and it is clamped to 35 degrees around the facing.
* Targets come from the server's own list (players' characters except the
  owner, plus models tagged `Damageable`), are hit-tested against the beam,
  need a clear raycast, are capped at 6, and take `Humanoid:TakeDamage`.

## Tests

`tests/luau/run.sh` runs 59 unit tests, compiles every Luau file, runs
`luau-analyze` and then the drift check (`tests/shared/check_shared.py`), which
compares 733 numbers, colours, textures and emitter shapes in the three game
configs with the two rendered benchmarks and fails on any difference that is
not listed, with its reason, in the check. The mock refuses property names that the Roblox API reference
does not list for the classes it knows (parts, emitters, beams, lights,
attachments, bones, welds, SurfaceAppearance) and checks the value types of
the properties these examples set. `test_dragonbreathfx.luau` plays whole
casts on a virtual clock: every phase on time, zero instances, connections and
timers left after a cast, steam on 3.10-3.63 s, each clip at its speed and
no clip still playing after the recovery, a late client, a dragon
untagged mid-beam, untag then tag again (one attribute connection), LOD rates,
and two overlapping casts. It does not run the scripts in Roblox; the Studio
smoke test below does.

## Smoke test in Studio (not done yet: needs your place)

1. Play Solo with the dragon owned by you (`OwnerUserId` = your id; in Studio
   that is `game.Players.LocalPlayer.UserId` on the client).
2. Command bar (server): `workspace.IceDragon:SetAttribute("AuraTier", "Awakened")`.
   Expect: glow ramps up in 0.5 s, wisps behind the body, flash and shards,
   and a ring of frost smoke spreading outward along the ground. That ring is
   a `Disc` emitter; the render could not confirm how Roblox aims a disc, so
   if the smoke rises straight up instead, note it.
3. Press F. Expect the phases above, with the beam starting at the mouth while
   the head moves, the camera shaking for 0.3 s without ending up turned, and
   the dragon back in its idle by 3.9 s. If it starts in the wrong place, move the `AuraMouth`
   marker (rest pose). If you switched a socket to `childBone = true` and the
   effect stays behind the animated head, switch it back.
4. Put an R15 dummy tagged `Damageable` 20 studs in front: it should lose
   12 HP per tick (less beyond 18 studs), 9 ticks, nothing through a wall.
5. Press F again at once: nothing happens until 6 s after the first cast.
6. Walk 300 studs away: the aura's emitters show `Enabled = false` in the
   Explorer (client view); walk back: they turn on again.
7. Delete the dragon mid-breath: no errors, no leftover beams or
   `BreathTip` attachments in `Workspace.Terrain`.
8. Untag it mid-breath (`CollectionService:RemoveTag`), tag it again, then
   change `AuraTier`: one aura, no errors in the output.
