# Research library

What the VFX, SFX, animation and Blender upgrades were built from, with how
each source was used. "Read" means the text was fetched and read. Video
content (frames, audio, transcripts) could not be opened from the build
environment, so for videos only the title and channel were seen; no
technique in this toolkit is credited to a video it could not open.

## Sources

| # | Source | Type | Access | Used for |
|---|---|---|---|---|
| 1 | [Beam class](https://create.roblox.com/docs/reference/engine/classes/Beam) | Roblox API reference | read | Bezier control points, TextureMode, TextureSpeed, Width0/1, Segments, FaceCamera, ZOffset; `rbx_fx3d.py` beams follow these rules |
| 2 | [ParticleEmitter class](https://create.roblox.com/docs/reference/engine/classes/ParticleEmitter) | Roblox API reference | read | parenting rules (part or Attachment within a part), `Enabled` vs `Emit()`, Shape, FlipbookFramerate max 30, Drag |
| 3 | [Bone class](https://create.roblox.com/docs/reference/engine/classes/Bone) | Roblox API reference | read | `WorldCFrame` is the rest pose, `TransformedWorldCFrame` is animated; child bones are relative to the parent bone |
| 4 | [SurfaceAppearance class](https://create.roblox.com/docs/reference/engine/classes/SurfaceAppearance) | Roblox API reference | read | emissive formula (emissive added to lighting, then multiplied by albedo), EmissiveStrength / EmissiveTint are script-writable, large strengths clamp to white |
| 5 | [Attachment](https://create.roblox.com/docs/reference/engine/classes/Attachment), [PointLight](https://create.roblox.com/docs/reference/engine/classes/PointLight), [BasePart](https://create.roblox.com/docs/reference/engine/classes/BasePart), [WeldConstraint](https://create.roblox.com/docs/reference/engine/classes/WeldConstraint), enums | Roblox API reference | read (YAML source) | the property whitelist and enum names in `tests/luau/mock.luau` and `api_props.luau` |
| 6 | [Performance: improve](https://create.roblox.com/docs/performance-optimization/improve) | Roblox guide | read | "property changes to ParticleEmitters can have a dramatic impact on performance": AuraKit writes emitter properties only when a LOD band changes |
| 7 | [Performance: design](https://create.roblox.com/docs/performance-optimization/design) | Roblox guide | read | "Avoid changing visual effects in scripts based on SavedQualityLevel": AuraKit does not read it |
| 8 | [RunService](https://create.roblox.com/docs/reference/engine/classes/RunService) | Roblox API reference | read | frame order (PreRender, PreAnimation, PreSimulation, Heartbeat): bone-following sockets update on Heartbeat |
| 9 | [Introduction to VFX: Particles](https://devforum.roblox.com/t/introduction-to-vfx-particles/2068650) (VisuallyFX, 2022) | DevForum guide | read | layering by ZOffset (fire 1 in front of smoke 0); "Brightness will only appear once LightInfluence is less than 1" |
| 10 | [Breakdown on how VFX work](https://devforum.roblox.com/t/breakdown-on-how-vfx-work/1827443) (thread by TEMAKATSU) | DevForum thread | read | a reply: "If you want to do timed particles set emmission to 0" and call `:Emit()`; effects as "a combination of particles, beams, and trails" |
| 11 | [Script for making a circle with Beams using CurveSize](https://devforum.roblox.com/t/script-for-making-a-circle-with-beams-using-curvesize/3965305) (xFreestyr) | DevForum post | read | ring of beams: `CurveSize = (4/3) * r * tan(theta / 4)`, theta = 360 / beams. Checked numerically below |
| 12 | [How to Learn Roblox Aura VFX in 1 Hour](https://www.youtube.com/watch?v=u2o-wHKDlpw) (Twist VFX) | video | title only | topic list for the aura work (no content used) |
| 13 | [How to ACTUALLY Use VFX in Roblox](https://www.youtube.com/watch?v=TkNZETIu0CM) (Develuper) | video | title only | none |
| 14 | [How to make AURAS for SOL'S RNG, Part 1: Particles and Beams](https://www.youtube.com/watch?v=OtauJt3ZV-M) (Tommy Gaming TGGC) | video | title only | confirms "particles + beams" as the aura toolkit; no content used |
| 15 | [AI-assisted Roblox VFX tutorial](https://www.youtube.com/watch?v=-Ax_uc0x-UE) (fwjelaa) | video | title only | none |
| 16 | [ROBLOX VFX Guide #2: Trails & Beams](https://www.youtube.com/watch?v=rIXyQ4RAwws) (TrendyV2) | video | title only | none |
| 17 | [ITU-R BS.1770](https://www.itu.int/rec/R-REC-BS.1770) K-weighting and gating | broadcast standard | parameters as published in open implementations | `rbx_sfx.py check`: integrated loudness (LUFS) and 4x oversampled true peak |
| 18 | [Kenney Particle Pack](https://kenney.nl/assets/particle-pack) | CC0 assets | downloaded | sprites in `assets/vfx/kenney-particle-pack/` (see `assets/CREDITS.md`) |
| 19 | [CollectionService class](https://create.roblox.com/docs/reference/engine/classes/CollectionService) | Roblox API reference | read | `GetInstanceRemovedSignal` fires when the tag is removed and when a tagged instance leaves the DataModel: the breath and fireball clients end a dragon's casts there |

Every texture, mesh and sound in the benchmarks was generated by the
toolkit's own scripts. Nothing was downloaded from a tutorial description or
copied from a paid pack.

## Checked claims

| Claim | Check | Result |
|---|---|---|
| Beam ring `CurveSize = (4/3) r tan(theta/4)` (source 11) | Python: sample the Roblox Bezier (P1 = A0 + A0.X c, P2 = A1 - A1.X c) around a circle, attachment X axes along the tangent in the travel direction | radius error 1.8% with 2 beams, 0.15% with 3, 0.027% with 4, 0.0024% with 6 |
| Child bones follow the parent bone (source 3) | documented; not yet seen in Studio | Studio smoke test in `examples/dragon-breath/README.md`; AuraKit's default sockets do not depend on it |
| Emissive strength above about 3 clamps to white (source 4 says large values clamp; the number is ours) | benchmark tiers use 0.35 / 1.1 / 2.4 | hypothesis H2 in `benchmarks/dragon/HYPOTHESES.md` |
| ZOffset keeps an aura behind the body (sources 1, 9) | rendered benchmark, frames 120-170 and 420-480 | hypothesis H3 |

## Technique cards

Short, reusable techniques with where they live in the toolkit:

| Technique | Where | Source |
|---|---|---|
| 3-layer beam: wide soft glow, textured outer layer scrolling at 3.5 cycles/s, thin white core scrolling faster | `rbx_fx3d.py` `beam`, `DragonBreathConfig.fx.beams` | 1 |
| Beam shoots out and retracts (head / tail keys) instead of popping on | `rbx_fx3d.py` `head_keys`, `tail_keys` | own |
| One-shot bursts: Rate 0 + `Emit(n)`, delete after the longest lifetime | `AuraKit:burst`, `VFXKit.spawn` | 2, 10 |
| Aura behind the silhouette: negative ZOffset, `FacingCameraWorldUp` flames | `DragonAuraConfig.emitters.Wisps` | 1, 9 |
| Tier glow on the creature's own textures: tween EmissiveStrength and EmissiveTint | `AuraKit:setTier`, `rbx_creature.py --tint` | 4 |
| Crystals that grow outward in a wave (delay = distance / speed), flash, then shatter or sink | `rbx_fx3d.py` `crystals` | own |
| Orbiting shards with thin camera-facing trails | `rbx_fx3d.py` `orbiters` | own |
| Effect sockets that follow animated bones: Attachment moved to `TransformedWorldCFrame` every Heartbeat | `AuraKit` sockets | 2, 3, 8 |
| Distance LOD in bands with hysteresis, writes only on band change | `AuraKit:updateLOD` | 6, 7 |
| Server-authoritative ability: server picks the caster, clamps the aim, finds targets, raycasts, deals damage | `BreathLogic`, `DragonBreathServer` | own (standard Roblox client/server practice) |
| Cue sheet: sounds placed by frame, loops held to a frame, checked against the render by cross-correlation | `rbx_sfx.py cue`, `sync` | own |
| Client cosmetics as a module with the engine calls injected, so a whole cast (timers, cleanup, untag mid-cast) runs on a virtual clock in tests | `DragonBreathFX`, `FireballFX`, `tests/luau/mock.luau` | own; 19 |
| Smoke that passes the lens fades by camera distance instead of popping | `rbx_fx3d.py` emitter `camera_fade` | own |
