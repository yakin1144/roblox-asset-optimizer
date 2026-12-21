# Independent review, round 3 (ice dragon benchmark)

Reviewer: a new separate agent (not the round 1 or round 2 reviewer) that did
not build the work, given the handoff in `templates/review-handoff.md` form:
the video, every frame, the contact sheet, the code, the test and QC logs,
then the brief, the rubric and the round 1 and 2 reviews to check item by
item. It was not given the builder's opinion or list of changes. Saved
verbatim below.

---

# Ice Dragon benchmark, round 3: independent review

**Result: 83/100, below the 85 gate, with no critical defects.** Most round-2 problems are fixed: the debris now clears, the game and render numbers match and are checked by a test, and the in-game animation bugs are fixed. What holds the score down: the contact sheet no longer shows every phase, the reproducibility claims are stale, the Ascended look is a little busier than the beam, and the mix is mono.

**What I reviewed, in this order:**
- The MP4: ffprobe, then all 499 frames extracted.
- All 499 PNGs, as numbered contact sheets I made myself.
- The supplied contact sheet.
- Full-size checks of 99-104, 272-275, 316-324, 391-400 (PNG and MP4) and 115/150/345/470.
- The logs, then the brief, the rubric, the round-1 and round-2 reviews, the docs and the code.

I changed nothing in the repository. `find . -newer <my first scratch file> -not -path './.git/*'` prints nothing, and I ran Python with `PYTHONDONTWRITEBYTECODE=1`. All my scratch files are in /tmp/review/r3/scratch/. I did not open HYPOTHESES.md, CHANGELOG.md or anything about the lava fireball.

```
Scores: visual 16/20, animation 13/15, composition 12/15, sfx 9/10,
        technical 13/15, performance 9/10, reproducibility 7/10, art 4/5
Total: 83 / 100 -> normalised 83/100 (no category is N/A)
Gate: FAIL. The score is below 85. There are no critical defects.
```

## Critical defects

**None.** I checked each item on the rubric's list:

- **Client decides gameplay:** no.
  - The server finds the caster (DragonBreathServer.server.luau:32-40) and clamps the aim (:133).
  - It picks targets with its own line-of-sight test and deals damage itself (:96-113).
- **Effect that never ends, or a leak:** no.
  - clean_checks.json passes at 318, 480 and 499.
  - Frames 316-324 show an empty target.
  - Tests show 0 instances, connections and timers left after a cast and after `destroy()`.
- **Breaks on load:** nothing found.
  - 17 files compile and `luau-analyze` is clean.
  - Not run in Studio.
- **Asset licence:** Kenney CC0 sprites plus generated textures and sounds.
- **Flashing:**
  - Whole frame: one hard flash, the impact-frame pair in the MP4 (mean luminance 0.084 → 0.792 at 394 → 0.191 at 395).
  - Any quarter-frame window: at most 4 transitions in 1 s, i.e. 2 flashes.
- **Sound off its hit:** no. All 6 sync cues are at 0.0 ms, and each lands on its visual event.
- **Silhouette lost at a peak:** no.
  - The impact frames are inverted silhouettes: MP4 394 is a black dragon on white, 395 a white dragon on black.
  - At 396-400 the wings and head spikes still read against the pillar.
- **Doc claims the artifacts contradict:** two small inaccuracies, judged non-critical:
  1. **Byte-identical soundtrack.** benchmarks/README.md:35-38 says the rebuild gives a byte-identical soundtrack. That no longer holds at HEAD (reproduced below). The difference is −75 dBFS RMS: an inaudible ceiling change from commit 9dc745a, which edited `cue_mix` in scripts/rbx_sfx.py after this mix was made. The claim describes an earlier, undated check. Fix 2.
  2. **Mock type checks.** examples/dragon-breath/README.md:82-85 says the mock "checks the value types of the properties these examples set". `ShapePartial` (DragonAuraConfig.luau:171, :186) has no entry in mock.luau's TYPES table (:164-215). Neither have Attachment `WorldPosition` and `Name`, which DragonBreathFX.luau sets at :234 and :243. The gap is narrow now; round 2 found whole classes missing.

**Close to the limit, not counted:**
- In a small 128x96 floor window (x 256, y 336) I count 7 transitions of at least 0.1 within 393-410 in the MP4 (3.5 flashes).
- The cause is the impact frames plus the EvolveShock / EvolveShock2 rings crossing the floor.
- That window is below WCAG's area threshold. Round 2 measured 8 transitions in a window of the same size.

## Top 5 fixes, most important first

1. **Contact sheet (acceptance criterion 2 is only partly met; this is a regression).** /tmp/review/r3/ice_dragon_phases.jpg has 16 panels with frame numbers but no phase labels. Round 2 had 21 labelled panels.
   - **Evolve prepare (310-340): missing.** The only panel in that range, 316, shows the empty target; the dragon is off screen until 325.
   - **Evolve pose (391): missing.** No panel between 380 and 396.
   - **Burst and new state:** both rest on the single panel 396.
   - **Breath impact:** has no panel of its own; it is only visible inside 230.
   - **Last panel:** made from the PNG. In the video, frame 499 is black (fade-out: mean luminance 0.001 in the MP4 against 0.108 in f_0499.png), and the impact frame at 394 exists only in the MP4.
   - **What to do:** add panels at about 330 (prepare) and 391 (pose), plus a separate new-state panel (about 405). Label every panel with its phase. Take frames from the MP4, or say they come from the PNGs. Build the sheet in make.sh, so it can be reproduced.
2. **Reproducibility and doc truth.**
   - Re-run `make_sfx.py` at HEAD and re-mux the video, or re-word benchmarks/README.md:35-38 as a dated past check. Today the delivered soundtrack has true peak −0.99 dBTP (ice_make_full.log:189); the HEAD script gives −1.0 dBTP and different bytes.
   - Commit the edited benchmarks/dragon/README.md (`git status` shows it modified).
   - Add `ShapePartial` (number), Attachment `WorldPosition` (Vector3) and `Name` (string) to mock.luau TYPES, or narrow the claim at examples/dragon-breath/README.md:82-85.
   - In the README's render-only list (:74-83), add that the render's `camera_fade` on smoke and frost waves (make_fx.py:83, 106, 213, 240, 265, 282, 317, 348) has no Roblox equivalent. In game, the frost-wave rings (DragonAuraConfig.luau:167-190) can still sweep past a close camera unfaded.
   - Say in benchmarks/dragon/README.md that the brief's "glacial royalty" violet is mapped from #8b7bff to #7a45ff (check_shared.py:41). The README does say this at :59-61, but the check applies the mapping without printing it as a known difference.
3. **Value plan and the Ascended hold (composition).**
   - The brightest pixels are now where the brief wants them: the share of pixels above 0.9 is 0 % in 430-499, against 0.9-2.1 % in the beam hold and 8-16 % at the burst.
   - But the Ascended frames are still brighter overall than the beam hold. Mean linear luminance is 0.107-0.111 at 460-499 against 0.059-0.062 at 250-266, because the rune circle fills the lower third.
   - Dim RuneT3/RuneT3Inner, or frame the Ascended shot tighter, so the steady state sits below the signature beam.
   - Ease the floor flicker at 393-410:
     - space EvolveShock2 (make_fx.py, ring at BU+6) further from the impact frames, or lower its brightness;
     - or drop the second impact frame (make.sh:59, `--impact-frames 394`).
4. **Stereo mix and a test for the scripts.**
   - The soundtrack is still mono (ffprobe: aac, 1 channel). This has been open since round 1. Pan the beam start/loop and impact toward their screen side, and spread the beds.
   - DragonBreathServer and DragonBreathClient are only compiled and analyzed. Add one mock test that wires the server script's `OnServerEvent` handler to BreathLogic with a fake player. It should check that a spoofed aim and a non-owner do not cast.
   - Run the Studio smoke test in examples/dragon-breath/README.md:93-115 and record the result there.
5. **Remaining look polish (visual and art).**
   - **Awaken sparkles** (105-119): the "flare" sprites have a horizontal lens-streak ring, a generic pack look next to the crisp crystal shards. Use the shard texture.
   - **Frost gather** (55-99): still a few thin streaks (make_fx.py:144-155). Make it visibly pull toward the mouth and chest.
   - **Frost arcs:** an arc still crosses the leg at 495 (FrostArcsT3, make_fx.py around :333-340).
   - **Nostril puffs** (NostrilFrost3, 460-499) still read as small gray-teal blobs.
   - **Brief deviation:** the brief planned one continuous take; the build uses 11 shots. benchmarks/dragon/README.md:85-88 documents this, which is fine.

## What works and must be kept

- **Breath cleanup is fixed.**
  - IceChunks now sinks (`end_frame: SH, end: sink`, make_fx.py:245-248).
  - The target is empty from 315 to 324. I checked 316, 318, 322 and 324 at full size.
  - The bake has a clean-check gate (clean_checks.json, at 318/480/499) that fails the bake if anything unlisted still shows.
- **Game and render numbers are tied together by a test.**
  - tests/shared/check_shared.py compares 754 values, with 2 printed known differences and 0 drifted. That covers all three beam layers, the breath emitters, the aura emitters and bursts, textures, emitter shapes, palette, tier glow, timing and clip speeds.
  - Spot checks: BeamCore 0.7/1.4/9 and BeamOuter Brightness 4.5 are the same in make_fx.py:196-205 and DragonBreathConfig.luau:47-63. The frost waves are Speed 18-32 and 24-40 on both sides.
- **In-game animation is fixed.**
  - The release loop stops at W+D (DragonBreathFX.luau:320-326).
  - Per-clip speeds apply (:190-194), including the time offset for a late client.
  - The test "each clip plays at its configured speed and none is left playing after the recovery" covers it.
- **Camera shake:** a position-only offset, bound after the camera's render step and unbound when it ends (DragonBreathClient.client.luau:35-59).
- **Server line of sight:** one shared RaycastParams (DragonBreathServer.server.luau:87-94).
- **Evolution climax** (391-448):
  - the impact frames are inverted silhouettes, which makes a distinctive peak that keeps the dragon readable;
  - EvolveFlash sits behind the body (ZOffset −3, make_fx.py:289);
  - the pillar narrows out cleanly and the crystal ring sinks cleanly;
  - there is no longer a cut 3 frames before the burst (367-439 is one shot).
- **Fixed since round 2:**
  - **Smoke is icy now:** at frame 115 the smoke bank has saturation 0.53 and hue 201°; round 2 measured saturation 0.18.
  - **Orbiters** are crisp blue and violet blades, no longer tadpoles.
  - **EvolveCracks** fades out (make_fx.py:283-288).
  - **Screen direction:** no flips at 54/55 or 99/100. Every shot I checked keeps the dragon facing right.
- **Breath sequence:**
  - the close-up charge with the orb growing (175-211);
  - a 3-frame lunge, then the beam leaving at 213-215;
  - a cut wide on the impact at 216, the crystal eruption, and the beam retracting (266-271);
  - the recovery head shot (272-297) and the shatter with its ring (300-311).
- **The resumed render is seamless.** The mean absolute pixel difference across 273→274 is 3.42, the same as neighbouring pairs (3.6-5.3). Both runs used the same scene_fx.blend, and no effect script changed between the bake (2026-12-20 15:13) and the resume.
- **SFX:**
  - frame-placed cues, all 6 sync cues at 0.0 ms in the final MP4, each on its visual event;
  - −15.6 LUFS, true peak −1.0 dBFS, no clipping, LRA 9.4 LU;
  - all 19 sound files pass `rbx_sfx.py check`.
- **AuraKit and BreathLogic:**
  - 4 LOD bands with hysteresis at 4 Hz; emitter properties are written only when the band changes;
  - bursts use Rate 0 + Emit;
  - `destroy()` leaves nothing behind;
  - all 59 unit tests pass.

## Round-2 items, checked against the files

**Critical defects:**
- **Critical 1, docs and configs disagreeing on numbers: resolved.**
  - The game uses the render's values and the drift check enforces them.
  - The "results table" now exists (benchmarks/dragon/README.md:90-109).
  - Mock types: partly; see the second non-critical item above.
- **Critical 2, debris that never ends: resolved.** Frames 316-324, make_fx.py:245-248, clean check at 318.

**Top fixes:**
- **Fix 1 (finish the breath cleanup): resolved.**
  - Smoke and chunks are gone by 315.
  - The bake check exists.
  - The contact-sheet cleanup panel is now 316, inside 300-318.
- **Fix 2 (numbers, drift test, results table, mock): resolved**, except the small mock gap.
- **Fix 3 (in-game timeline, clip speeds, track tests): resolved.**
- **Fix 4 (burst readability and flicker): mostly resolved.**
  - The silhouette is kept and the pre-burst cut is gone.
  - Whole-frame flashing is now 1.
  - The small floor window is still near the limit (7 transitions).
- **Fix 5:**
  - Cracks fade: resolved.
  - Smoke tint: resolved.
  - Orbiters: resolved.
  - Ascended washing out the legs: resolved (the legs read at 460-499).
  - Ascended brighter overall than the beam: not resolved (fix 3).
  - Screen flips: resolved.
  - One clean render: the bake is clean and documented. The render came in two runs (seamless, and documented).

**Lower-priority items:**
- Frost gather: still faint (partly).
- Arc crossing the body: now at 495 (partly).
- Camera shake: resolved.
- One RaycastParams per candidate: resolved.
- Mono mix: not resolved.
- Test of the server script's wiring: not resolved.

**Round-1 items still open:** the mono mix, and the Studio smoke test (honestly marked "not done yet").

## Claims checked against the artifacts

**Handoff:**
- Video spec (30 fps, 499 frames, 768x432, H.264 + AAC): supported by ffprobe. The audio is mono, 44.1 kHz.
- The MP4 in /tmp/review/r3 is byte-identical to /tmp/ice6/out.
- "Stopped after frame 273": nearly supported. The first run's log also shows f_0274 being saved (ice_make_full.log:468), but that file's date is from the second run, so it was rendered again. No effect on the picture.

**benchmarks/dragon/README.md:**
- :96-102 (frames, 19/19 sounds, sync 6/6 at 0.0 ms, clean checks): supported.
- :98: −15.6 LUFS supported; the log gives −0.99 dBTP (rounded to −1.0 in the README).
- "Scorch cracks hold their fullest cell": supported by log :92 ("fullest cell 9 of 64").
- "8.2 s per frame": supported. 2338 s + 1751 s over 499 frames = 8.19 s.
- :85-88 "never flips screen direction at a cut": supported in every shot I checked.
- :52-72 "Shared, and checked": supported (check_shared.py:301-360; I re-ran it).
- Render-only list: accurate, except that the render-only `camera_fade` is not mentioned.
- :44 "17 generated sounds": make.sh:52 explains it (17 sounds, 3 of them crackle variants, so 19 files).

**benchmarks/README.md:**
- :35-38 "byte-identical … soundtrack": not true at HEAD (reproduced below; non-critical).

**examples/dragon-breath/README.md:**
- :78-81 "59 unit tests", "754 numbers": supported.
- :82-85 type checks: mostly; ShapePartial and Attachment WorldPosition/Name are not typed.
- :45-56 timeline: matches DragonBreathFX.luau (:249-345).

**Brief and acceptance criteria:**
- Criterion 1 (score at least 85, no critical defects): **not met**.
- Criterion 2 (every phase in the contact sheet by frame number): **partly met.** Evolve prepare and pose have no panel (fix 1).
- Criterion 3 (SFX within one frame in the final MP4): met, and reproduced.
- Criterion 4 (Luau tests pass): met, and reproduced.
- Criterion 5 (render reproducible from the README commands): partly.
  - The bake and every individual sound reproduce.
  - The soundtrack differs slightly at HEAD.
  - I did not run the render: it needs the owner's files and Blender.
- Value plan: partly (fix 3).
- Violet only at Ascended: yes, from 394.
- "Clean end … fade out": met in the MP4 (fade 481-499). The PNGs have no fade.

## Reproduced (commands and what they printed)

1. **Luau tests and the drift check**
   - Command: `LUAU_BIN=/tmp/luau tests/luau/run.sh > /tmp/review/r3/scratch/luau_run.txt; diff … logs/luau_tests.txt`
   - Printed `exit=0` and `IDENTICAL`.
   - The run includes: `AuraKit: 17 passed`, `BreathLogic: 13 passed`, `DragonBreathFX: 9 passed`, `compiled 17 files`, `analyze: clean`, `shared numbers: 754 compared, 2 known differences, 0 drifted`, `all Luau checks passed`.
2. **Sync in the final MP4**
   - Command: `python3 scripts/rbx_sfx.py sync /tmp/ice6/sfx/cues.json /tmp/review/r3/ice_dragon.mp4 --report …/scratch/sync_r3.json`
   - Printed: awaken 100, release 213, impact 216, beam_stop 266, shatter 300 and evolve 394, each `+0.0 ms … ok`.
   - Loudness, with `ffmpeg … -af ebur128=peak=true`: `I: -15.6 LUFS`, `LRA: 9.4 LU`, `True peak: -1.0 dBFS`.
3. **Sound rebuild at HEAD**
   - Command: `PYTHONDONTWRITEBYTECODE=1 python3 benchmarks/dragon/make_sfx.py --out /tmp/review/r3/scratch/sfx_re`, then `cmp` against /tmp/ice6/sfx.
   - Byte-identical: all 19 sound files, cues.json and qc.json.
   - Different: `soundtrack.wav` and `sync_mix.json`.
   - The soundtrack's sample-by-sample difference: max 0.00098 of full scale, RMS −75.2 dBFS. sync_mix.json changed from peak −1.0 / TP −0.99 to −1.01 / −1.0.
   - Cause: commit 9dc745a (2026-12-21 17:04) changed `cue_mix` in scripts/rbx_sfx.py to a true-peak normaliser after the mix of 2026-12-20 15:14.
4. **Flashing and the value plan**
   - Method: Python over every MP4 frame and every PNG, measuring WCAG relative luminance.
   - Whole frame: one flash pair at 394/395.
   - Quarter-frame windows: at most 4 transitions in 1 s.
   - 128x96 windows: 7 transitions at 393-410.
   - The value numbers in fix 3 come from the same run. MP4 fade-out: 0.096 at 480 down to 0.001 at 499.
5. **Debris and seam check**
   - Full-size frames 316/318/322/324 show no chunks or smoke.
   - Mean absolute pixel difference across frames: 271→272 is 50.11 (a cut); 272→273 4.82, 273→274 3.42, 274→275 4.79.

## Per-category notes

- **Visual 16/20.** Real peaks: the awaken burst (100-110), the release close-up into the beam and crystal eruption, and the evolution with its inverted impact frames, pillar and crystal ring. Much of the vocabulary is still a familiar power-up kit (rune circle, rings, pillar, star flares). The sparkle flares and the faint frost gather are weak spots.
- **Animation 13/15.** Clear anticipation, a fast 3-frame lunge, and recovery with the jaw closing; the bursts land on the poses (100 and 394). In-game clip handling is now correct and tested. Deductions: the frost gather in the anticipation is faint, and I could not verify foot contact closely at this resolution.
- **Composition 12/15.**
  - Strengths: sharp and soft layers on each beat; every effect ends cleanly; the target ends empty; no veil pops.
  - Deductions:
    - the Ascended state is brighter overall than the beam hold;
    - the floor flicker at 393-410 is near the limit;
    - the frost-lightning arc at 495 crosses the leg;
    - the nostril puffs still read as blobs.
- **SFX 9/10.** Frame-accurate, layered, well levelled. The deduction is for the mono mix. I judged the audio by analysis only.
- **Technical 13/15.**
  - Strengths: server-authoritative; APIs used as documented; leaks fixed and tested; drift test; the animation and camera-shake fixes.
  - Deductions: the server and client scripts have no unit test and no Studio smoke test; the small mock type gaps; render-only `camera_fade` against the game's unfaded frost waves.
- **Performance 9/10.** LOD on the aura and the cast, bounded burst counts, cleanup verified. Sockets follow the bones every Heartbeat (fine, and skipped out of range).
- **Reproducibility 7/10.**
  - Strengths: one make.sh, the rebuild command in the README, a deterministic bake and sounds, a seamless resumed render.
  - Deductions:
    - the soundtrack does not rebuild byte for byte at HEAD, against the "byte-identical" claim;
    - the contact sheet is not built by the pipeline and misses two phases (criterion 2);
    - the README edit is uncommitted.
- **Art 4/5.** Consistent ice palette and crystal shapes across tiers; violet only at Ascended, and the mapping is documented. Off-style pieces: the lens-streak sparkles and the gray-teal nostril puffs.

## Limits

- I could not listen to the audio.
- Roblox Studio and Blender were not run; the dragon files belong to the owner.
- I did not use a certified photosensitivity tool.

---

**Total score: 83/100 (gate FAIL, below 85).**

**Critical defects: none.**

**Top 5 fixes, in priority order:**
1. **Contact sheet:** add labelled panels for evolve prepare (about 330), pose (391) and new state (about 405); label every phase; build it from the MP4 inside make.sh.
2. **Reproducibility and docs:** re-mix at HEAD or re-word benchmarks/README.md:35-38; commit the README; type ShapePartial and Attachment WorldPosition/Name in mock.luau; list `camera_fade` as render-only.
3. **Value plan:** dim the Ascended rune and frame so the steady state sits below the beam; ease the floor flicker at 393-410 (EvolveShock2 timing or brightness, or a single impact frame).
4. **Stereo and scripts:** a stereo mix, a mock test for the server script's wiring (spoofed aim, non-owner), and the recorded Studio smoke test.
5. **Polish:** shard sparkles instead of lens-streak flares (105-119), a stronger frost gather (55-99), keep the arcs off the body (495), and icier nostril puffs.
