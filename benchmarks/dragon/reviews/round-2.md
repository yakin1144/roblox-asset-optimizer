# Independent review, round 2 (ice dragon benchmark)

Reviewer: a new separate agent (not the round 1 reviewer) that did not build
the work, given the handoff in `templates/review-handoff.md` form: the video,
every frame, the contact sheet, the code, the test and QC logs, then the
brief, the rubric and the round 1 review to check item by item. It was not
given the builder's opinion or list of changes. Saved verbatim below.

Artifacts reviewed: `ice_dragon.mp4` (499 frames, 768x432, 30 fps), rendered
in one pass after the round 1 fixes.

---

# Ice Dragon benchmark, round 2: independent review

I reviewed /tmp/review/r2/ice_dragon.mp4 (499 frames, 768x432, 30 fps, H.264 + AAC mono), the PNG frames in /tmp/ice2/frames, the contact sheet, the game code, the tests, the pipeline and the logs. I looked at the frames before reading the brief, the rubric and the round-1 review. I changed nothing in the repo (checked with `find -newer`). My scratch files, including frames I extracted from the MP4, crops and sheets, are only in /tmp/review/r2/scratch/.

```
Scores: visual 13/20, animation 12/15, composition 9/15, sfx 9/10,
        technical 11/15, performance 9/10, reproducibility 7/10, art 4/5
Total: 74 / 100 -> normalised 74/100 (no category is N/A)
Gate: FAIL. The score is below 85 and there are 2 critical defects.
```

## Critical defects

**1. The docs and config comments claim numbers the files contradict.**
- **The claims:**
  - benchmarks/dragon/README.md:51 says "Shared (the game example uses the same numbers)". It lists the palette (:56) and "the three beam layers (width, colour, brightness) … smoke and steam emitters" (:58-59).
  - DragonBreathConfig.luau:40 says "(values from the render)".
  - DragonAuraConfig.luau:2-3 says "the numbers match the rendered benchmark (benchmarks/dragon/make_fx.py)".
- **What the files show:**
  - **Outer beam brightness:** 4.5 in the render (make_fx.py:197), 3.5 in the game (DragonBreathConfig.luau:51).
  - **Beam core:** Width0 0.7, Width1 1.4, Brightness 9 in the render (make_fx.py:201-202); 0.55 / 1.2 / 6 in the game (DragonBreathConfig.luau:54-56). The render was brightened for round-1 fix 5 and the game was not updated. Round 1 had found these numbers matching.
  - **Smoke and steam:** the render uses the ICE_SMOKE gradient #d4f1ff to #86c4ec (make_fx.py:22, used at :233-237 and :249-252). The game uses flat #d6ecff and #e2f5ff (DragonBreathConfig.luau:88, :94).
  - **Ascended flames:** render #9fefff / #6fcfff / #8a5cff / #7a45ff, Brightness 1.1, ZOffset -4 (make_fx.py:320-326). Game #e8fbff / #7fdcff / #8b7bff, Brightness 1.5, ZOffset -3 (DragonAuraConfig.luau:75-81).
  - **Frost wave:** render Speed 24-40, Size 3 to 10, plus `camera_fade` (make_fx.py:305-309). The game still has Speed 40-70, Size 4 to 13 (DragonAuraConfig.luau:132, :135). Round 1 identified those values as the cause of the veil pop.
  - **Violet:** #7a45ff in the render (make_fx.py:23); #8b7bff in the brief, beats.json and the game (BRIEF.md:24, beats.json:26, DragonAuraConfig.luau:21).
- **Same kind of problem:**
  - benchmarks/dragon/README.md:79 says "See the results table". No results table exists.
  - examples/dragon-breath/README.md:76-79 says the mock "checks the value types of the properties these examples set". mock.luau:194-205 has no type entry for Beam Brightness, LightEmission, LightInfluence, ZOffset, FaceCamera or Texture, and DragonBreathConfig.luau:42-57 sets all of them. Round 1 flagged the same gap.

**2. A breath effect never ends: the ice debris stays after the cleanup.**
- **Frames:**
  - In the cleanup shot (298-324), the crystals shatter at 300-306.
  - After that, 7-8 light-blue chunks stay on the ice around the target until the shot's last frame. I checked 298, 306, 318 and 324 at full size.
  - The contact-sheet panel captioned "cleanup done (frame 322, 10.70 s)" shows them. Frame 322 is also outside the brief's cleanup range (300-318).
- **Cause:**
  - IceChunks (make_fx.py:242-244: 14 rocks that appear at the impact frame, 216) has no end.
  - `bake_debris` (scripts/rbx_fx3d.py:1386-1474) only keys the moment the chunks appear (:1468-1472) and never removes them. Crystals, by contrast, do end (rbx_fx3d.py:1771-1779).
  - They are not scenery: the boulder is the only rock near the target. Arena rocks are 48-95 studs away and 2.5-7.5 studs in size (build_scene.py:177-185).
- **This contradicts:**
  - BRIEF.md:59: "every breath object is gone" by 300-318.
  - make_fx.py:10-11: "everything that starts also ends".
  - build_scene.py:357 and :376.
  - The contact-sheet caption.

**Considered but not counted as critical:**
- **Flashing, 389-418.**
  - Whole frame: one hard flash, the impact-frame pair 394/395 (MP4 frame 394 is 82% white).
  - Any window of 25% of the screen: at most 5 transitions per second (2.5 flashes).
  - I also measured a window sized to WCAG's area threshold (128x96 at x384, y336, assuming the video is shown 1024 px wide). It has 8 transitions of at least 0.1 relative luminance:
    - the cut to the darker pose shot at 391 (-0.29);
    - the impact frames (+0.61 up to 395, then -0.36 to 397);
    - EvolveShock and EvolveShock2 crossing the floor (398 +0.18, 399 -0.20, 400 +0.10, 401 -0.12);
    - a slow rise up to 418 (+0.12).
  - That makes 4 flashes only if the two 0.10-0.12 swings count; without them it is 2.5. Round 1 measured exactly 3 in this area.
  - It is right at the limit: fix it (fix 4).
- **Silhouette at the burst, 395-400.** The torso and head merge into the white pillar. The wings and head spikes keep the outline against the dark sides of the frame. This is close to critical.

## Top 5 fixes, most important first

**1. Finish the breath cleanup (critical 2).**
- Give debris an end in `bake_debris` (rbx_fx3d.py:1386-1474): sink into the ice, or shrink and fade like the crystals do at :1771-1779.
- Set that end on IceChunks (make_fx.py:242-244) so the chunks are gone by about frame 310. Make ImpactSmoke (make_fx.py:233-237, still visible at 318) finish by 318.
- The cleanup shot (build_scene.py:377, frames 298-324) should end on an empty target.
- Retake the "cleanup done" panel on a clean frame inside 300-318.
- Add a bake check that fails if anything except the persistent aura is visible at the end frame. Then the promise in make_fx.py:10-11 is tested instead of only stated.

**2. Make the game numbers and the docs agree (critical 1).** Either:
- copy the render values into the game (DragonBreathConfig.luau:47-57 and :84-95; DragonAuraConfig.luau:63-82 and :126-140). The frost wave matters most: Roblox has no `camera_fade`, so speed 40-70 will veil a close camera in game. Or:
- rewrite benchmarks/dragon/README.md:51-59, DragonBreathConfig.luau:40 and DragonAuraConfig.luau:2-3 to list each difference, including the violet (make_fx.py:23).

Then:
- Add a test that loads both sides and fails when they drift.
- Fill in the results table at benchmarks/dragon/README.md:77-80, or remove the reference.
- Add the missing Beam types to mock.luau:194-205, or narrow the claim in examples/dragon-breath/README.md:76-79.

**3. Fix the in-game animation timeline (examples/dragon-breath/DragonBreathFX.luau).**
- **The bug:**
  - :255 starts BreathRelease, which is a 2.20 s loop (ice_make_full.log:12). Only the cleanup stops it (:136-141, scheduled at :321 = 6.03 s).
  - So from 3.03 s it blends with the recover clip (:303-305). From about 3.63 s to 6.03 s it holds the open-mouth pose alone, with no beam.
  - **Fix:** stop it with a short fade at W+D.
- **Clip speeds:**
  - Add per-clip speed to DragonBreathConfig.luau:111-115 (charge 0.6, recover 0.75, as the render uses per ice_make_full.log:39-41). Apply it in `anim()` (DragonBreathFX.luau:179-193).
  - At 1x, the 0.8 s charge ends 0.43 s before the release at 1.23 s, so the rear-back falls back toward idle.
- **Tests:** give the mock track Looped / Length / IsPlaying, and test that no breath track is playing after W+D+REC.
- I found this by reading the code; it was not run in Studio.

**4. Evolution burst (391-401): keep the body readable and add flash margin.**
- **Readability:** narrow or darken the pillar core behind the body (EvolvePillar, make_fx.py:294-296), or start it 2-3 frames later. Put EvolveFlash (make_fx.py:282-284) behind the body.
- **Flicker:**
  - Don't cut to the darker pose shot 3 frames before the burst (build_scene.py:379, the cut at 391).
  - Space EvolveShock and EvolveShock2 further apart (make_fx.py:288-291: frames BU and BU+3), or make the second ring fainter.
- Then run a real photosensitivity check on the final MP4.

**5. Composition and value pass, then one clean re-render from the current scripts.**
- **EvolveCracks** (make_fx.py:278-281) jumps to the frame edges between 343 and 344 and stays until 499 (alpha 0.6, brightness 2.5 at the end). Spread it over the gather (340-366) and fade it out by 480 (BRIEF.md:66: "burst effects all gone").
- **Smoke still reads as gray dust** (frames 90, 100-131, 268-270, 318, 325-330, and the nostril puffs at 476-499), even with ICE_SMOKE (make_fx.py:21-22). At 101 the smoke averages RGB 138/157/168, saturation 0.18. Add some LightEmission or a stronger cyan.
- **Orbiters:** replace the tadpole-like orbiters (OrbitT2 make_fx.py:122, OrbitT3 :327-332; visible 109-205, 330-342, 400-499) with crisp shards that match the crystals.
- **T3 brightness:** dim the T3 flames and rune (make_fx.py:312-326) so they stay below the beam hold and the legs stay readable (460-499):
  - over 415-480 the mean luma is 0.223, with 17.7% of pixels above 0.6;
  - the beam hold is 0.124-0.175, with 6.5-12.6% above 0.6.
- **Screen direction:** fix the flips at 54 to 55 and 99 to 100. Shot 2's camera is on +X (build_scene.py:367).
- **Re-render:** render once into an empty folder. rbx_fx3d.py was edited at 05:30:03, after the 05:14:25 bake.

**Lower priority:**
- The frost gather is still faint: a few thin streaks at 55-99 (make_fx.py:144-155).
- An arc crosses the thigh at 478 (make_fx.py:333-335).
- The camera shake multiplies `cam.CFrame` on every RenderStepped (DragonBreathClient.client.luau:38-46). With the default camera this can drift.
- The server builds one RaycastParams per candidate per tick (DragonBreathServer.server.luau:86-93).
- The mix is mono.
- No unit test covers the server script's wiring.

## What works and must be kept

- **SFX:**
  - Cues are placed by frame. Every key sound sits at 0.0 ms in the final MP4.
  - -15.2 LUFS, true peak -1.1 dBFS, no clipping.
  - The arcs have crackles, the Awakened tier has its sound bed (100-398), and there is silence before the evolve hit.
- **Server-authoritative breath:**
  - The server picks the caster by OwnerUserId (DragonBreathServer.server.luau:32-40).
  - It clamps the aim, finds targets with line of sight and deals damage on its own clock (:95-136).
  - BreathLogic is pure and tested.
- **AuraKit:**
  - 4 LOD bands with hysteresis, checked at 4 Hz; properties are written only when the band changes.
  - Bursts use Rate 0 + Emit, and retired emitters wait for their particles' lifetime.
  - `destroy()` leaves nothing behind. All of this is tested.
- **DragonBreathFX:**
  - Every step runs at an absolute server-clock time (:151-160).
  - The tag connection is stored and disconnected (:64, :75).
  - Each cast is cleaned up to zero instances, connections and timers (8 tests).
  - The breath respects LOD (:101, :110), and the client caches animation tracks.
- **Reproducibility:** one make.sh, the rebuild command is in the README, the render is one pass, and the bake spec and sound are byte-identical.
- **Picture:**
  - Release close-up 175-215: the head rears back about 90 px, a 3-frame lunge at 213, the beam leaves at 214-215. Then the cut wide on the impact at 216.
  - Beam retract 266-271, and the recovery head shot 272-297 (jaw closes, steam).
  - Crystal shatter with ring, 300-306.
  - Evolution climax 391-448: impact frames 394/395, the pillar narrowing out over 405-425, the crystal ring sinking cleanly at 439-448.
  - Violet appears only with Ascended (from 394; about 10% of saturated pixels in 415-499).
  - Thin branching arcs; no warm hues anywhere; no veil pops; clean first frames after every cut; breath shots stay on one side of the line.
- **Docs:** the render-only list (benchmarks/dragon/README.md:64-70) is accurate and useful.

## Round-1 items

**Critical defects:**
- **Client connection leak: resolved.** DragonBreathFX.luau :55-58, :64 and :75; tested.
- **Doc claims: partly resolved.** README.md:28 and benchmarks/README.md:9 are accurate now, but the new "same numbers" claim is false (critical 1 this round).

**Top fixes:**
- **Fix 1 (client script, steam timer, tests): resolved.**
- **Fix 2 (veil pops, smoke tint):**
  - The pops are gone in the render: the mean-luma change is 0.032 at 131 to 132 and 0.036 at 413 to 414.
  - The game still has the old frost-wave values.
  - The icy smoke tint is only partly there.
- **Fix 3 (re-cut the breath):**
  - Release held close: resolved.
  - No flip at 272: resolved.
  - Recovery framing: resolved.
  - Cleanup hold: partly (the debris stays).
  - Frost gather: partly (faint).
- **Fix 4 (contact sheet): resolved**, except the "cleanup done" caption.
- **Fix 5:**
  - Violet visible: resolved.
  - Thin arcs: resolved.
  - Beam as the value peak: partly.
  - One-pass render: resolved.
  - Rebuild command in the README: resolved.

**Other round-1 notes:**
- **Resolved:** breath LOD; track caching (DragonBreathClient.client.luau:49-67); cast cleanup verified by tests; `reviews/` folder; Awakened sound bed; arcs without sound; true peaks; the wing crop at 90; the gray smudge at 340-342; untagging mid-cast.
- **Not resolved:** mono mix; tadpole orbiters; the flash hiding the body at 395-399; T3 flames washing out the legs (now 460-499); the mock type-check claim.
- **Partly:** arcs crossing the body (478).
- **Recurs:** a pipeline script was edited after the render (rbx_fx3d.py).

## Claims checked against the artifacts

- **Handoff video spec: supported** (ffprobe).
- **Handoff: "rendered in one pass … into an empty work folder":**
  - One pass is supported: ice_make_full.log:192 says "499 frames to go", and every PNG was written between 05:14 and 06:08.
  - "Empty" is wrong: /tmp/ice2 already held `.blend1` backups from 04:24 and `look/` stills from 04:15-04:18. This does not affect the frames.
- **luau_tests.txt (57 tests pass, 17 files compile, analyze clean): reproduced**, identical output.
- **py_compile.txt:** I did not re-run it. make_fx.py and make_sfx.py ran cleanly in my reproduction.
- **ice_sfx_qc.json and the sync reports (0.0 ms): reproduced.**
- **benchmarks/README.md:35-38, byte-identical bake: partly reproduced.**
  - fx_ice.json, cues.json, soundtrack.wav, qc.json, sync_mix.json, roar.wav and evolve_burst.wav came out byte-identical.
  - sockets.json and the clip timeline need Blender and the owner's dragon files, so I did not run them.
- **benchmarks/dragon/README.md:**
  - :51-59 "same numbers": contradicted (critical 1).
  - :64-70 render-only list: supported.
  - :72-75 "11 shots" and "breath shots stay on one side": supported. The two flips are in the awakening, not the breath.
  - :79 results table: does not exist.
- **examples/dragon-breath/README.md:**
  - :3-5 "same phases, colours and beam layers": partly (beam numbers, violet and smoke colours differ).
  - :44-53 timeline: matches the schedule in the code, but the release loop keeps playing until 6.03 s (fix 3).
  - :75 "57 unit tests": supported.
  - :76-79 type checks: partly.
  - :86-104 Studio smoke test "not done yet": stated honestly.
- **DragonBreathConfig.luau:3-4 "Timing matches the rendered benchmark":** true for the 37/54/24-frame timing, not for the clip speeds.
- **make_fx.py:**
  - :21 comment saying the icy tint fixes the gray smoke: only partly true in the frames.
  - :10-11 "everything that starts also ends": contradicted (critical 2).
- **Brief:**
  - Value plan (BRIEF.md:26): partly. The brightest pixels are in the beam core and the burst (above 0.9: release 5.6%, wide beam 2.5%, burst 11.3%, T3 0.19%), but the T3 frames are brighter overall than the beam hold.
  - Violet only at Ascended: true for timing, but the hue differs.
  - "Frost gathers": faint.
  - Sound (peaks at or below -1 dBFS, onsets within one frame): supported.
  - Clean end at 480-499: partly (the cracks are still there).
- **Acceptance criteria:**
  1. Score at least 85 with no critical defects: fails.
  2. Every phase in the contact sheet: met. All 21 panels have frame numbers.
  3. SFX within one frame: met, and I reproduced it.
  4. Luau tests pass: met for the modules. The server and client scripts are only compiled and analyzed.
  5. Reproducible from README commands: partly. The bake and sound reproduce; I did not run the render; the render predates the rbx_fx3d.py edit.

## Findings I reproduced, and how

1. **Luau tests:** I ran `LUAU_BIN=/tmp/luau tests/luau/run.sh`. It exited 0, with output identical to logs/luau_tests.txt.
2. **Sound sync:**
   - `python3 scripts/rbx_sfx.py sync /tmp/ice2/sfx/cues.json /tmp/review/r2/ice_dragon.mp4`: all 6 cues at 0.0 ms.
   - `rbx_sfx.py check /tmp/ice2/sfx/*.wav`: all ok.
   - My own cross-correlation of the source WAVs against the MP4 audio: awaken, release, impact, beam_stop, shatter, evolve, roar, gather, grow and ring_grow all at +0.0 ms.
   - The cue frames match what is on screen: 100, 213, 216, 266, 300, 394.
3. **Loudness:** ffmpeg ebur128 and astats give -15.2 LUFS, LRA 10.5 LU, true peak -1.1 dBFS, no clipping.
4. **Bake determinism:** I re-ran make_fx.py and make_sfx.py into scratch, and the outputs were byte-identical to /tmp/ice2.
5. **Critical 2:** seen at full size (298, 306, 318, 324) and in contact-sheet panel 322, then traced to make_fx.py, rbx_fx3d.py and build_scene.py.
6. **Critical 1:** compared value by value across make_fx.py, DragonBreathConfig.luau, DragonAuraConfig.luau and mock.luau.
7. **Frame statistics** over all 499 PNGs (cuts, mean luma per phase, hue and violet share) and my flash analysis over all 499 MP4 frames (WCAG relative luminance, sliding windows).
8. **Round-1 veil pops gone:** measured.

## Per-category notes

- **Visual 13/20:**
  - Real peaks: the awaken burst (100-110), the beam with the crystal eruption (216-266) and the evolution climax (394-425). The release close-up now sells the signature moment.
  - The vocabulary is a generic power-up kit.
  - Crude pieces remain: gray smoke, tadpole orbiters, the crack pop at 344, the leftover chunks.
- **Animation 12/15:**
  - Clear anticipation, fast release and follow-through in the render; the bursts land on the roar (100) and the jaw snap (394).
  - Deductions: the faint frost gather, and the in-game clip handling (fix 3).
- **Composition 9/15:**
  - Sharp and soft layers on each beat; most effects leave cleanly; no veil pops.
  - Deductions: the debris never leaves; the cracks pop on and stay; the torso is lost at 395-400; T3 washes out the legs; the value plan only partly holds; the two flips.
- **SFX 9/10:** frame-accurate and well-levelled. Deduction for the mono mix. I judged the audio by analysis only.
- **Technical 11/15:**
  - Server-authoritative, APIs used as documented, the leak is fixed and tested.
  - Deductions: the release-loop bug, no clip speed control, gaps in the mock's type checks, the scripts are untested, and the camera shake method.
- **Performance 9/10:** LOD on the aura and the breath, bounded counts, cleanup verified by tests. Minor cost: one RaycastParams per candidate.
- **Reproducibility 7/10:**
  - One command, a one-pass render, byte-identical bake and sound.
  - Deductions: a script edited after the bake (untracked, so I could not diff it; the visible change is a lava-only debris glow, so this render is probably unaffected), the false doc numbers, and the inaccurate handoff note.
- **Art 4/5:**
  - Consistent palette and crystal shapes, and the violet now reads.
  - Off-palette gray smoke and off-style tadpoles. The render violet differs from the brief and this is noted only in a code comment.

## Limits

- I could not listen to the audio.
- Roblox Studio was not available, so I only read, compiled and unit-tested the scripts.
- I did not use a certified photosensitivity tool.
- I did not run Blender or make.sh, because that needs the owner's files.
- A recursive grep printed three matching lines from benchmarks/dragon/HYPOTHESES.md, a file the handoff forbids. I did not open it and did not use those lines.
