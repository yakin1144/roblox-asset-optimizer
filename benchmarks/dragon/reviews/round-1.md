# Independent review, round 1 (ice dragon benchmark)

Reviewer: a separate agent that did not build the work, given the handoff
in `templates/review-handoff.md` form: the video, every frame, the contact
sheet, the code, the test and QC logs, then the brief and the rubric. It was
not given the builder's opinion. Saved verbatim below.

Artifacts reviewed: `ice_dragon.mp4` (499 frames, 768x432, 30 fps), built
before the round 1 fixes.

---

Scores: visual 12/20, animation 11/15, composition 8/15, sfx 8/10, technical 10/15, performance 8/10, reproducibility 7/10, art 3/5
Total: 67 / 100 -> normalised 67/100. No category is N/A. Gate: FAIL. The score is below 85 and there are 2 critical defects.

Critical defects:
1. **Connection leak in the shipped client script.**
   - Where: examples/dragon-breath/DragonBreathClient.client.luau:47 and :51-57.
   - `addDragon` connects `model:GetAttributeChangedSignal("AuraTier")`, but nothing stores that connection or disconnects it. `removeDragon` only destroys the aura.
   - If a dragon loses its "Dragon" tag without being destroyed, the connection outlives the cleanup. The next AuraTier change calls `setTier` on a destroyed aura, and AuraKit.luau:568 throws "setTier after destroy".
   - Re-tagging the dragon adds a second live connection.
   - Only `Instance:Destroy()` hides the problem. The rubric counts connections left after cleanup as critical.
2. **Doc claims that the artifacts contradict.**
   - README.md:28 says "The render shows the same effects as the game". benchmarks/README.md:9 says "the matching Roblox runtime".
   - This benchmark's game code (DragonAuraConfig.luau:42-191, DragonBreathConfig.luau:39-100, DragonBreathClient.client.luau) has none of these: rune circle, orbiting shards, frost arcs, growing or shattering crystals, shockwave rings, light pillar, ground cracks, ice debris.
   - Those layers carry the render: rune 104-499, crystals 218-308 and 396-448, orbiters 106-499, pillar 394-418.
   - In game, each tier is glow + one soft emitter + motes + a light, with no sharp layer.

Top 5 fixes, most important first:
1. **DragonBreathClient.client.luau (client script).**
   - Keep the AttributeChanged connection per model and disconnect it in `removeDragon`. In `sync`, return early if the aura is destroyed.
   - Fix the nested timer at :306. `at()` takes times from the cast start, but it is called 3.37 s into the cast. The steam stop therefore lands at about 7.6 s, after cleanup at 6.03 s.
   - Result today: steam runs 2.7 s instead of 0.87 s, then is destroyed with live particles, which pops. This also contradicts README :51 ("Recovery 3.03-3.83").
   - Add mock tests: one full cast that ends with 0 instances, and an untag/retag case.
2. **Remove the two full-frame smoke pops.**
   - Frames 116-131 end with a pop at 132 (mean luma 53.9 -> 44.2). Frames 405-413 end with a pop at 414 (101.1 -> 57.6). The second veil also washes out the new form's reveal.
   - Cause: the radial frost waves reach the cameras about 19-21 studs away and vanish as they pass the lens.
     - make_fx.py:92-95 AwakenFrostWave: Speed 30-55, Size up to 10.
     - make_fx.py:275-278 EvolveFrostWave: Speed 40-70, Size up to 13.
   - Lower speed and size, or fade the sprites by camera distance.
   - Give the frost smoke an icy tint. With LightEmission 0 it renders as gray dust (104-131, 244-300, 396-413).
3. **Re-cut the breath (build_scene.py:353-373).**
   - Release: hold a closer shot through 212-216. Today the cut to a wide shot lands one frame before the muzzle flash, with the dragon about a quarter of the frame and the head about 40 px. Cut wide on the impact instead.
   - Dissipation: keep the reverse angle on the same side of the action line. The cut at 272 flips screen direction.
   - Recovery: frame 268-292 so the jaw and steam can be seen.
   - Cleanup: hold on the target until cleanup is complete. The shot cuts at 310 while shards, a ring and debris are still up (308-309).
   - Add the brief's "frost gathers" layer to the awaken anticipation. Frames 55-99 show none, and make_fx.py has nothing before frame 100.
4. **Contact sheet (acceptance criterion 2).**
   - Add an "Evolve: prepare" panel (310-340, for example 325).
   - Move "new state" inside 394-415 (for example 405). Frame 420 is in the brief's stabilise range.
   - Split stabilise (for example 460) from clean end (499).
   - Show the breath cleanup finished, not the shatter half-way (302).
5. **Art, value plan and one-pass render.**
   - Make the Ascended violet accent visible. At 420-499, under 0.1% of saturated pixels fall in the 235-300° hue range. AgX swallows RuneT3Inner, BackGlow and the orbiter glow.
   - Replace the thick floating "noodle" arcs (107-110, 138-139, 240, 352, 364) with thin branching bolts that connect two points.
   - Make the beam a value peak. Today 4% of its pixels are above L 0.6, the same as the steady Ascended aura.
   - Then re-render all 499 frames in one pass from the current scripts, and put the rebuild command in README.md.

What works and must be kept:
- **SFX timing pipeline.** The cue sheet places sounds by frame (`frame_time` accounts for `start_frame`). Every key sound lands within 0.2 frame in the final MP4.
- **Mix levels.** -14.8 LUFS, -1.0 dBTP, no clipping, LRA 11.9 LU. There is silence before the hits: the riser is cut at 213 and there is a gap before 394.
- **Server-authoritative breath.** The server finds the caster, clamps a NaN-safe aim, picks targets itself with line of sight, and deals damage on its own clock. BreathLogic is pure and well tested.
- **AuraKit.**
  - LOD has 4 bands with hysteresis, checked at 4 Hz, and writes emitter properties only on a band change.
  - Bursts use Rate 0 + Emit.
  - Retired emitters wait for their particles to expire.
  - `destroy()` leaves 0 instances, connections and timers. This is tested.
  - Sockets are placed from marker Attachments and follow the animated bone.
- **Evolution climax (394-418).** Impact frames, pillar, two rings, and a crystal ring that later sinks cleanly (440-448). This is the strongest moment.
- **Beam sequence.** The beam hold with crystal eruption (240-270) and the beam retracting (266-274).
- **Clean camera cuts.** `hold_cuts` (build_scene.py:389-406) works: the first frame of every shot is clean.
- **Bake reproduction.** The bake reproduces byte for byte.
- **Palette discipline.** There are no warm hues.

Claims checked:
- Handoff video spec (30 fps, 499 frames, 16.63 s, 768x432, H.264 + AAC): supported by ffprobe. The audio is mono.
- Handoff render settings (Cycles on CPU, 40 %, 10 samples): supported by render.log. Not stated anywhere:
  - In the logged run only 10 frames were rendered ("10 frames to go"): 55, 100, 175, 212, 240, 272, 300, 310, 391 and 440.
  - The other 489 PNGs are hard links to /tmp/dbench/work/frames, rendered 02:10-03:04 from an older scene build.
  - The re-rendered frames blend in visually.
- luau_tests.txt (42 tests pass, 15 files compile, analyze clean): reproduced; my run's output is identical.
- py_compile.txt (17 files compile): reproduced by compiling into scratch.
- ice_sfx_qc.json, all files ok: reproduced. Sample peaks are -1.0 dBFS as briefed, but true peaks reach -0.54 to -0.79 dBTP for beam_start, shatter, evolve_riser, frost_charge and frost_puff.
- ice_sync_in_final_mp4.json (6 cues at 0.0 ms): reproduced with `rbx_sfx.py sync`.
  - The tool only checks where each sound sits against the cue sheet, not against the picture.
  - So I checked separately. Onset and loudness analysis of the MP4 audio: awaken +1.6 ms, release -4.9 ms, impact at 7.168 s (frame 216), beam stop -2.5 ms, shatter -2.4 ms, evolve -1.0 ms.
  - The cue frames match the visual events I saw. Acceptance criterion 3 is supported.
- bundled_sfx_check.txt, all ok: consistent. But ice_burst.ogg peaks at -0.8 dBFS, and charge, fireball_launch and pop at -0.7 dBFS, which is above the brief's -1 dBFS. The runtime does not use those files.
- benchmarks/README.md "byte-identical" bake: supported. I compared fx_ice.json, sockets.json, cues.json, qc.json and soundtrack.wav against /tmp/dbench.
- benchmarks/README.md:9 lists a `reviews/` folder: it does not exist. "Matching Roblox runtime": contradicted (critical 2).
- README.md:28 "render shows the same effects as the game": contradicted (critical 2).
- examples/dragon-breath/README.md:3-5 "same phases, colours and beam layers": supported. The beam widths and emitter numbers match make_fx.py.
- examples/dragon-breath/README.md:51 "Recovery 3.03-3.83 ... steam": contradicted by DragonBreathClient.client.luau:306. Steam runs until cleanup at 6.03 s.
- examples/dragon-breath/README.md:70 "checks every property name and value type": partly. Every name is checked, but types only for the subset in mock.luau:160-220. For example, Beam FaceCamera and Brightness are not type-checked.
- creatures-and-auras.md LOD claims (4 bands, 10% hysteresis, 4 Hz, writes only on change): supported by code and tests.
- Brief and creatures-and-auras.md, "violet accent at Ascended": not visible (under 0.1% of pixels at 420-499).
- Brief value plan (brightest only at the beam core and the evolution flash): partly.
  - The burst holds: 28% of pixels above L 0.6 over 394-400, 80% at 394.
  - The release/beam has 4%, the same as the steady T3 aura, which also has a higher mean luminance (0.124 vs 0.084).
  - The charge close-up reaches 9.4%.
- Brief "awaken: frost gathers": not in the render.
- Brief "one continuous take": the video has 10 shots, with cuts at 55, 100, 175, 212, 240, 272, 310, 391 and 440. make.sh:43 says so, but the deviation is not recorded against the brief.
- Brief "cleanup: every breath object is gone": not shown, because the shot cuts at 310.
- DragonBreathConfig timing (37/54/24 frames) and the clip sequencing (6-frame blends, 3-frame release cut, 0.6x and 0.75x): supported by the bake log and the frames.
- Roblox API use: supported. AudioEmitter.DistanceAttenuationMode/Bounds and SurfaceAppearance.EmissiveStrength/Tint are scriptable per the Roblox reference.
- Photosensitivity: not a defect. There is one hard flash (impact frames 394-395). On a 3x3 grid no region goes over 3 flashes per second; the bottom-left third is at exactly 3 (391-400).
- Acceptance criteria:
  - 1 (score ≥ 85, no critical defects): fails.
  - 2 (every phase in the contact sheet): fails (prepare missing).
  - 3 (SFX within one frame): passes.
  - 4 (Luau tests): passes for the modules. The cast cleanup and the server wiring are not tested.
  - 5 (reproducible from README commands): partial. The command is in make.sh, not README.md, and the video comes from two render runs.

Per-category notes:
- **Visual 12/20.**
  - There are real peaks: the awaken burst (100-110: ring, shards, rune ignition), the beam and freeze (240-270: crystal eruption with frost smoke), and the evolution climax (394-404).
  - The vocabulary is the standard anime power-up kit.
  - Several layers look crude: noodle arcs (107-110, 240, 352, 364); T2 orbiting shards that read as tadpoles (106-172); gray smoke that twice fills the frame and pops (131/132, 413/414); a beam with hard flat ends (214-215, 272-273).
  - The breath release, the signature moment, is shown wide and small (212-216).
- **Animation 11/15.**
  - The game clips are sequenced cleanly. There are no pops at the blends (404-421 checked in crops; the other seams are hidden by cuts). Feet stay planted, and the bursts land on the roar (100) and jaw-snap (394) poses.
  - The breath's beats read poorly. The charge close-up (175-211) shows the jaw opening but almost no rear-back. The 3-frame lunge happens with the head about 40 px tall. The recovery (276-292) is a speck at the right of frame.
  - The Awakened hold (116-160) is nearly static.
- **Composition 8/15.**
  - Good: sharp and soft layers per beat; the Awakened aura sits behind the body (150); most effects exit cleanly (crystals shatter 300-308 and sink 440-448, the pillar narrows out 404-418, the beam retracts 266-274).
  - Two full-frame veil pops, and the reveal washed gray (405-413).
  - The flash sprite in front of the body hides it for 395-399.
  - The T3 white flames wash the lower body (444-499), and arcs cross in front (382, 476-478, 488-490).
  - The value plan only partly holds.
  - Cuts: a 180° flip at 272, the cleanup cut off at 310, a wing cropped at 90, and a gray smudge near the camera at 340-342.
- **SFX 8/10.**
  - Sync is on the frame for every key event in the final MP4, and levels are well controlled. The loops pass the tool's seam checks.
  - Deductions:
    - About 15 visible frost arcs make no sound (for example 138, 298, 352, 388, 440, 476, 488).
    - The Awakened tier has no sound bed.
    - The mix is mono.
    - Several source files have true peaks above -1 dBTP.
  - I judged from analysis only; I could not listen.
- **Technical 10/15.**
  - The architecture is correct (DragonBreathServer.server.luau:95-136), the APIs are used as documented, and the module tests are meaningful, with leak counters.
  - Problems in the shipped client:
    - the connection leak (critical 1);
    - the steam timer bug (:306);
    - untagging a dragon mid-cast would parent new emitters to a destroyed socket.
  - Neither script is exercised by a test.
- **Performance 8/10.**
  - AuraKit LOD and write discipline are tested (0 writes over 200 updates within a band). Particle counts are bounded: Flames about 57 live, the Evolve burst 131. Lights cast no shadows.
  - The breath FX ignore LOD bands 1-3.
  - `LoadAnimation` runs on every cast instead of caching tracks.
  - Cast cleanup is not verified.
- **Reproducibility 7/10.**
  - One script rebuilds everything, the bake is byte-identical, and the limits are documented (the owner's assets live outside the repo; no Studio test yet).
  - The MP4 mixes frames from two scene builds; build_scene.py changed at 02:59, between the two.
  - rbx_sfx.py (03:20) and rbx_fx3d.py (03:34) were edited after the MP4 was written (03:08).
  - README.md has no command for this benchmark, and `reviews/` is missing.
- **Art 3/5.**
  - The palette is disciplined: saturated pixels stay within 200-230° hue. The generated rune and the hexagonal crystals give a consistent sharp language.
  - The violet accent never reads, so Ascended is mostly "whiter".
  - The gray smoke is off-palette, and the arcs and tadpole shards do not match the crisp crystal style.

What I looked at:
- **Frames, single, full size:** 1, 15, 30, 45, 60, 72, 90, 98, 108, 131-132, 213, 226, 255, 382, 388, 392, 394-396 (PNG), 425, 455.
- **Frames, tiled:** 40-100 every 4; 99-114 each; 116-176 every 4; 128-141; 174-213 every 3; 212-227 each; 228-288 every 4; 264-279 each; 290-320 every 2; 324-384 every 4; 338-348; 404-464 every 4; 410-415; 434-448; 466-499 every 2-3; 484-499 PNG.
- **Frames, MP4 tiles:** 388-403 and 394-401.
- **Shot ends:** 53/54, 98/99, 173/174, 210/211, 238/239, 270/271, 298/299, 308/309, 389/390, 438/439.
- **Crops:** 14-34 (frost puff), 211-216 (release), 404-421 (clip blend), 107/109/138/240/352/364 (arcs).
- **Other images:** the contact sheet and /tmp/dfix/cutcheck_fixed.jpg.
- **Files read:**
  - Handoff, brief, rubric.
  - luau/AuraKit.luau, luau/BreathLogic.luau, luau/SFXKit.luau (`playAt`).
  - All of examples/dragon-breath/.
  - tests/luau/run.sh, test_aurakit.luau, test_breathlogic.luau, api_props.luau, mock.luau (type table).
  - benchmarks/dragon/make.sh, beats.json, build_scene.py (camera), make_fx.py (awaken, evolve, T3).
  - scripts/rbx_sfx.py (QC, cue, sync, I/O) and rbx_cinematic.py (grep only).
  - README.md (with git diff), SKILL.md (creatures section), benchmarks/README.md, references/creatures-and-auras.md.
  - All logs; /tmp/dfix render.log, make.log, markers.py; git status and file timestamps.
- **Commands and analyses:**
  - `LUAU_BIN=/tmp/luau tests/luau/run.sh`.
  - `python3 scripts/rbx_sfx.py sync /tmp/dfix/sfx/cues.json /tmp/review/r1/ice_dragon.mp4`.
  - `python3 scripts/rbx_sfx.py check /tmp/dfix/sfx/*.wav`.
  - ffprobe; ffmpeg scene detection, signalstats (mean luma), ebur128 and astats, spectrogram.
  - Python, in scratch: flash analysis (whole frame, 3x3 grid, area based); MP4-vs-PNG frame alignment; bright-area and hue statistics; onset and RMS analysis of the MP4 audio; py_compile into scratch; cmp/md5 of the bake against /tmp/dbench.
- **Sources for the API checks:**
  - [AudioEmitter](https://create.roblox.com/docs/reference/engine/classes/AudioEmitter.md)
  - [DistanceAttenuationMode](https://create.roblox.com/docs/reference/engine/enums/DistanceAttenuationMode.md)
  - [SurfaceAppearance](https://create.roblox.com/docs/reference/engine/classes/SurfaceAppearance.md)
