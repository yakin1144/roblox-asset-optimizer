# Troubleshooting (real failures and their fixes)

Every entry happened while building the benchmarks; the fix is in the
toolkit unless it says otherwise.

## Blender and rendering

| Symptom | Cause | Fix |
|---|---|---|
| `File format is not supported` when importing clips onto an `.fbx` rig | the old importer opened the rig with `open_mainfile`, which only reads `.blend` | `rbx_keyframes.py` / `rbx_creature.py` import `.fbx` / `.glb` into an empty scene first |
| Stage "succeeds" but the `.blend` has no animations | clip paths were wrong (the files had a prefix, `IceDragon_Roar.rbxm`); the old code skipped missing files silently and overwrote the good file | `rbx_creature.py stage` now stops with `clip files not found: ...` |
| Pose pops between clips although `--blend-frames` is set | Blender ignores manual NLA `blend_in` / `blend_out` while `use_auto_blend` is on, and leaves them at 0 | `rbx_creature.py` sets `use_auto_blend = False` before the blend values (largest head jump went from 2.2 studs in one frame to 1.07 studs/frame over 4 frames) |
| `height not divisible by 2` from libx264 at `--percent 33` or `67` | odd frame size | `rbx_cinematic.py` crops to even sizes; to rescue an old render, run the same command again without `--fresh`: frames in `--frames-dir` are reused and only the encode runs |
| EEVEE aborts in a headless container | no GPU / display | use Cycles (`setup --engine cycles`); set the compositor to CPU |
| Hard bright discs on an ice or wet floor | point lights reflected by glossy surfaces | `rbx_fx3d.py` lights are hidden from glossy rays by default (`"glossy": true` to allow) |
| Crystals look like flat pale cardboard | bright diffuse material | `rbx_fx3d.py` ice material: dark glassy body, clear coat, emission only on a Fresnel rim and noise veins |
| Shock rings start as filled white discs | ring too thick and too bright in its first frames | start thinner (`thickness` [2, 0.5]) and dimmer; let the expansion carry it |
| Orbiter trails look like pale blades | trail too wide and opaque | width 0.18-0.2, transparency from 0.45 to 1, coloured not white |
| White-out flashes hide the creature | every flash at full size | small flashes; keep the biggest value for the release and the burst only (value plan) |
| A ring of camera-facing crystals blocks the shot | ring radius smaller than the camera distance | radius 12, shorter crystals, sink them early |
| A helper script breaks Blender's Python imports | the script was named `inspect.py`, shadowing the standard module | never name scripts after standard modules |
| `.rbxm` clips fail to parse | binary chunks are LZ4 / ZSTD compressed | `pip install lz4 zstandard` |
| Ghost of the previous shot on the first frame after a camera cut | motion blur at Blender's default `CENTER` position samples half the shutter before the frame, which is still the old shot (found on 3 cut frames of the two dragon renders) | cut half a frame early: `hold_cuts` in the benchmark scenes copies the new shot's first key to half a frame before the cut and holds the old shot's last key constant; or use `START` (`rbx_cinematic.py setup`). Look at the first frame of every shot |
| Fire turns white or pale | AgX compresses bright saturated colours toward white, and additive particles add up | fire sprites at Brightness 1 or less with a yellow, orange, red, dark colour sequence; leave the brightest values to small sparks and the flash |
| Flames look like candles or triangles | procedural flame sheets read as single tongues at a distance | CC0 Kenney `fire_01/02` and `flame_01/03` sprites, rotated and layered |
| Pre-coloured flipbook turns muddy or neon | `flame_fire_grid8x8` already holds its colours; a `Color` tint multiplies them again | leave `Color` white on pre-coloured sheets; tint greyscale sprites only |
| Smoke reads as a bunch of orange grapes | many small puffs lit by the fire | dark colours, `LightInfluence` about 0.35, fewer and larger particles |
| Wings render flat white on an imported creature | the wrong vertex-colour channel was used as a mask (the GLB packs several masks into the R, G, B of different colour layers) | render each colour layer alone before building the material, and compare with the creator's preview image |
| Smoke or snow pops out of the frame as it reaches the camera | a wide smoke wave or ambient box sweeps through the lens; the near plane cuts each particle off in one frame | `camera_fade: [near, far]` on the emitter (render), or keep the wave radius smaller than the camera distance |
| Alpha smoke reads as grey dust on an ice scene | near-white smoke multiplied by a cool scene reads neutral grey | tint smoke and mist in the scene's colour (ice blue `#d4f1ff` to `#86c4ec`) |
| A violet accent renders blue or white | AgX desaturates bright violet toward white, and blue light around it wins | a darker, saturated violet (`#7a45ff`) at modest brightness, on the rune, orbiter glow and flame tips |
| A beam ends in a hard flat edge | the beam's end caps are cut square | `soft_ends` on `beam` (studs feathered at each end) |
| A bright dot hangs in front of the lens | an ambient ember emitter whose box reaches past the camera | keep ambient boxes between the camera and the backdrop, away from the lens; check each shot's foreground |
| Ground cracks or a scorch mark vanish right after they appear | the decal's flipbook ended on the sheet's last cell, which is empty (the crack sheet grows, then fades) | decals now hold the sheet's fullest cell after `flip_frames` and fade with `alpha_keys`; check the decal on a still after its flip window |
| The charge looks brighter than the hit | an orb or glow keyed up during the charge out-shines a small flash; a matte explosion flipbook (LightEmission 0) is only hot for a frame or two | count pixels above luma 220 on the charge, launch and impact stills; give the launch and impact the biggest flashes and a glowing core under the blast |
| Several explosion flipbooks read as discs side by side | they start on the same frame at the same size | start them one frame apart (`emitGaps` in the game) from a small spot |

## Sound (`rbx_sfx.py`)

| Symptom | Cause | Fix |
|---|---|---|
| `ValueError: operands could not be broadcast` in a crystal preset | partial oscillator one sample short | fixed (generates `m + 1` samples) |
| A seamless loop reported as clicking | the first-difference seam test fires on bright, noisy loops | the check compares the second difference at the seam with the 99.9th percentile inside the loop (fails above 2x) plus the RMS on both sides. Known limit: a click inside a very noisy loop can still hide; listen once |
| Sync report says the impact is 97 ms early | onset detection picked the beam-start transient three frames before | `rbx_sfx.py sync` matches each cue's own first 150 ms by cross-correlation instead of guessing onsets |
| `check` on an `.ogg` stops with `file does not start with RIFF id` | the reader only read WAV | `read_audio` decodes OGG, MP3 and video with ffmpeg first; `check`, `cue`, `layer` and `sync` accept them |
| A long sound ends in a quiet constant hum or a click when its part is destroyed; `check` said ok | the finisher subtracted one average for the whole file, so a drifting brown-noise rumble left the tail sitting on a DC offset that the whole-file DC test cannot see | the finisher high-passes at 20 Hz (tails decay and are trimmed) and `check` reports "DC drift" for any quarter second on an offset |
| An OGG fails `check` although its WAV passed (true peak above -0.5 dBTP, clipped samples, DC offset) | lossy encoding overshoots the true peak and can shift DC | `make` measures the encoded file and re-encodes it quieter (up to 4 tries) to -1 dBTP; rumble layers are high-passed at 35 Hz. 8 of the 46 bundled OGGs were regenerated |

## Roblox (game code)

| Symptom | Cause | Fix |
|---|---|---|
| Shaped emitter (Box, Sphere, Cylinder) emits from one point | on an Attachment, "particles spawn from the attachment's position" (ParticleEmitter docs) | AuraKit `volume` sockets: an invisible welded part of that size |
| A shaped emitter on a moving bone still emits from one point (the breath's inward suction) | the socket was an Attachment following the bone | `volume` on a bone socket: an anchored invisible part follows the animated bone |
| Effect stays at the bone's rest position | `Bone.WorldCFrame` is the rest pose | AuraKit follow sockets read `TransformedWorldCFrame` every Heartbeat |
| A fireball flies through a target it starts inside | `WorldRoot:Spherecast` "does not detect BaseParts that initially intersect the shape" (WorldRoot docs) | launch from the mouth, exclude the caster, sweep every Heartbeat so each step starts where the last one ended; listed as a known limit in `examples/dragon-fireball/README.md` |
| `Spherecast` errors on a zero radius | it "throws an error if it is passed invalid radius or direction inputs" | the fireball server uses `Raycast` when the radius is 0 |
| Frame drops when many emitters update | writing ParticleEmitter properties often ("can have a dramatic impact on performance", Roblox performance docs) | write only when a LOD band changes; tests count the writes |
| Glow turns flat white | EmissiveStrength too high ("could result in emissive contribution appearing all white") | keep tier strengths around 3 or below |
| A typo in a config only shows in game | Studio rejects unknown properties at runtime | `tests/luau/run.sh`: the mock rejects any property not in the API reference |
| An effect step fires late, or long after it should have stopped | a `task.delay` scheduled from inside another delayed step used the cast's start offset again (the breath steam stayed on 2.7 s instead of 0.87 s) | schedule every step at `startedAt + t - now()` on the server clock (`DragonBreathFX`); test it on a virtual clock |
| Two connections after a dragon is tagged again; errors after a tier change | the `GetAttributeChangedSignal` connection was never stored or disconnected, so the old one still calls a destroyed aura | keep the connection per dragon, disconnect it on `GetInstanceRemovedSignal`, and ignore late signals for removed dragons |
| Effects keep playing (or new ones appear) after a dragon is untagged or streamed out | the cast only ended on `AncestryChanged` (destroy), not on untag; a later message rebuilt a rig for the untagged model | end every cast of the dragon in the removed-signal handler, and only play for dragons that are still tagged |
| A new cast's animation stops a fraction after it starts | the previous cast's cleanup stopped the same cached AnimationTrack | a cast stops only the tracks it still owns |
| The creature freezes in the ability pose until the effects are cleaned up | the release clip loops (or holds its last pose) and nothing stopped it when the beam ended | stop each clip when its phase ends; test that no ability clip is playing after the recovery |
| The game version looks different from the render although the config "uses the render's numbers" | numbers were copied by hand and drifted (a texture, emitter shapes, sizes, a clip speed) | `tests/shared/check_shared.py` compares the configs with the render specs and fails on any unlisted difference |
| Rocks, chunks or other debris lie in the frame long after the impact | debris had no end: it lands and stays | debris `end_frame` (sink or shrink, staggered), and a `clean_checks` frame after the phase so the bake fails if anything is left |
| The camera ends up turned after a shake | the shake rotated `Camera.CFrame` and the default camera keeps the look direction it reads back | shake with a position offset bound after the camera, only while it runs |
| A shaped emitter spawns everything at one point | it sits on an Attachment (a point); the shape size comes from the parent part | put it in a part of the right size (an AuraKit `volume` socket) |
