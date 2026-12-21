# Independent review, round 4 (ice dragon benchmark)

Reviewer: a new separate agent (not the round 1, 2 or 3 reviewer) that did
not build the work, given the handoff in `templates/review-handoff.md` form:
the video, every frame, the contact sheet, the code, the test and QC logs,
then the brief, the rubric and the round 1-3 reviews to check item by item.
It was not given the builder's opinion or list of changes. Saved verbatim
below (the reviewer's own file).

---

# Ice Dragon benchmark, round 4: independent review

**Result: 85/100 with no critical defects. That meets the gate, but only just: one point less in any category would fail it.**

Round 3's top two fixes are done:
- The contact sheet is now built from the final MP4, inside make.sh, with one labelled panel for each phase.
- The soundtrack now rebuilds byte for byte, and I checked that.

Round 3's fixes 3 to 5 are only partly done or not started:
- Value plan and floor flicker: partly done.
- Stereo mix, a test of the server script's wiring, the Studio smoke test: not done.
- Sparkles, frost gather, the arc across the body, the nostril puffs: not done.

Frames 1-393 are the same pictures as in round 3. Only 394-499 were rendered again.

**Order of review:**
1. The MP4 (ffprobe, then all 499 frames extracted).
2. The supplied contact sheet, then my own numbered sheets of all 499 MP4 frames.
3. Full-size frames 80, 110, 391, 394, 395, 398, 404, 410, 450, 470, 480, 490, 495 and 499.
4. The logs, the brief, the rubric, rounds 1-3, the git diff for round 4, the docs and the code.

I did not edit anything in the repository. `git status --short` prints nothing. Python ran with `PYTHONDONTWRITEBYTECODE=1`; the `__pycache__` files are dated 17:56:58, from before I started. My scratch files are in /tmp/review/r4/scratch/. I did not open HYPOTHESES.md, CHANGELOG.md or the lava-fireball files.

```
Scores: visual 16/20, animation 13/15, composition 12/15, sfx 9/10,
        technical 13/15, performance 9/10, reproducibility 9/10, art 4/5
Total: 85 / 100 -> normalised 85/100 (no category is N/A)
Gate: PASS (85, no critical defects), with no margin.
```

## Critical defects

**None.** I checked each item on the rubric's list.

- **Client decides gameplay: no.**
  - The server finds the caster from the player (examples/dragon-breath/DragonBreathServer.server.luau:32-40).
  - It clamps the aim hint (:133), picks targets with its own line-of-sight test, and deals the damage itself (:96-113).
- **Effect that never ends, or a leak: no.**
  - The round-4 bake's clean checks pass at 318, 480 and 499 (logs/ice_clean_checks.json, ice_make_round4.log).
  - MP4 frames 315-324 show an empty target.
  - The unit tests show nothing left after a cast and after `destroy()`: no instances, connections or timers.
- **Breaks on load: nothing found.**
  - 17 files compile, and `luau-analyze` is clean.
  - Not run in Studio (Studio is not available here).
- **Asset licence:** the textures and sounds are generated or CC0, as in round 3. Nothing has changed there.
- **Flashing: not over the limit.**
  - Whole frame: one flash pair, the impact frames. MP4 mean linear luminance goes 0.084 (393) → 0.792 (394) → 0.191 (395).
  - Quarter-frame windows: at most 3 transitions in 1 s.
  - 128x96 windows, every 16 px: at most 6 transitions in 1 s, all at 394-399 (window x 512-592, y 288). That is 3 flashes, at the limit but not over it, and the area is far below the WCAG area threshold.
  - Round 3's MP4 gives the same 6 under my method. Moving EvolveShock2 from 400 to 404 did not change the worst window: the impact frames and the flash cause it.
- **Sound off its hit: no.** All 6 sync cues are at +0.0 ms in the final MP4 (reproduced below).
- **Silhouette lost at a peak: no.**
  - 394 is a black dragon on white and 395 a white dragon on black. Wings and head spikes read in both.
  - At 398-410 the dragon reads in front of the pillar.
- **Doc claims the artifacts contradict: none that matter.** Three small inaccuracies (see "Claims checked"):
  1. The "8.2 s per frame" in the round-4 results table is the round-3 figure. The delivered frames average about 8.3 s; the round-4 frames alone took 8.9 s.
  2. benchmarks/dragon/README.md (round-4 section) says "the rest comes from the aura flames and the wide framing; see the round 4 review". No review says that; it is the builder's guess, credited to a review that did not exist yet.
  3. The handoff calls frames 1-393 "an earlier render of the same bake". They come from the round-3 bake, and 394-499 from the round-4 bake. The README says this correctly, and I checked that the join is invisible (below).

## Top 5 fixes, most important first

1. **Stereo mix, and a test of the server script's wiring.** These have been open since round 1 and are now the main thing holding technical and SFX marks down.
   - **Stereo:** the soundtrack is still mono (`ffprobe`: `channels=1 | channel_layout=mono`). Pan the beam start/loop and impact toward the target's side of the frame (screen right in 216-271), and spread the wind and aura beds.
   - **Server test:** add a mock test that loads DragonBreathServer.server.luau's `OnServerEvent` handler (:116-137) with a fake Players/CollectionService. It should assert three things:
     - a non-owner gets no cast;
     - a spoofed aim outside `maxAimAngle` is clamped;
     - a second request during the cooldown is ignored.
   - **Studio:** run the Studio smoke test (examples/dragon-breath/README.md:93-115, still "not done yet") and record the result there.
2. **Value plan in the Ascended hold (composition).**
   - Dimming RuneT3 (make_fx.py:322, brightness 2.4/2.0 → 1.4/1.2) lowered PNG mean luminance in 460-499 only from 0.110 to 0.103.
   - The beam hold (250-266) is 0.060, so the Ascended steady state is still about 1.7x brighter overall than the signature beam.
   - The highlights are fine: the share of pixels above 0.9 is 0.02 % at most in 430-499, against 0.21 % in the beam hold.
   - What is left is a wash of mid-tones: the violet and teal AuraFlamesT3 fill the frame behind the body (450-480), and the rune fills the bottom third.
   - Lower the AuraFlamesT3 rate or brightness, or frame 440-499 tighter.
3. **Polish left over from round 3, now three rounds old (visual, composition, art).**
   - **Awaken sparkles (105-119):** still lens-streak flare sprites with a horizontal streak (frame 110). They look like a stock pack next to the crisp crystal shards.
   - **Frost gather (55-99):** still a few thin white streaks (frame 80). It does not visibly pull into the mouth or chest.
   - **Frost lightning (FrostArcsT3):** an arc still runs across the wing and flank at 495, against the silhouette rule.
   - **Nostril puffs (NostrilFrost3):** still small gray-teal blobs at the snout (450, 470).
4. **Floor flicker at 394-399.** The worst small window is still 6 transitions in 1 s, which is 3 flashes: at the limit, not under it. Moving EvolveShock2 to BU+10 did not help, because the flicker comes from the impact pair plus the EvolveFlash/EvolveShock on the floor. Either:
   - keep one impact frame (make.sh, `--impact-frames`); or
   - lower EvolveShock's brightness 7 for its first 3 frames (make_fx.py:295-296).
   That gives margin under the limit instead of sitting on it.
5. **Small doc and check truths (reproducibility).**
   - Correct the render time in the round-4 results table (8.9 s per frame for 394-499, about 8.3 s overall).
   - Remove "see the round 4 review" or replace it with a measurement.
   - Make check_shared.py print the violet mapping #8b7bff → #7a45ff as a known difference, as round 3 asked; it still prints only the steam and fireball differences.
   - Cap `lod.hz` at 5 in AuraKit (luau/AuraKit.luau:266 allows up to 10), to match the brief's "at most 5 times a second". The config uses 4, so this only guards the limit.

## What works and must be kept

- **The contact sheet (round 3's fix 1) is resolved.**
  - 20 panels taken from the final MP4 by scripts/rbx_contact.py, built by make.sh step 8 from benchmarks/dragon/panels.json.
  - Each panel shows its frame number, phase and time.
  - All 8 breath phases have a panel: charge 190, release 213, impact 218, beam 245, dissipation 268, recovery 285, cleanup 301/320.
  - All 8 evolution phases have a panel: prepare 332, gather 355, expand 375, pose 391, burst 394 (the impact frame as viewers see it), new state 405, stabilise 450, clean end 485.
  - Small notes:
    - The breath "anticipation" is folded into the "breath charge" label (the brief's beat table groups them too).
    - The cleanup panel at 320 is 2 frames past the brief's 300-318 window. 301 (shatter) is inside it.
- **The soundtrack rebuilds byte for byte (round 3's fix 2):** all 23 files from `make_sfx.py` at HEAD match /tmp/ice6/sfx, soundtrack.wav included.
- **The round-4 splice is clean.** Only effects that start at the burst changed (RuneT3 from BU, EvolveShock2 at BU+10):
  - PNG difference between rounds 3 and 4 is 0.01-0.02 at 394-396 (render noise only), 4.57 at 403 (where the old EvolveShock2 was), and 1.0-1.7 at 404-499.
  - MP4 frames 380-393 are identical to round 3's MP4 (difference 0.00).
- **Mock type gaps closed:** `ShapePartial`, Attachment `Position`/`WorldPosition` and Instance `Name` are now typed (tests/luau/mock.luau:193, 216-217). `Instance` is in every class's inheritance chain in api_props.luau, so `Name` really is checked.
- **README committed:** `camera_fade` is listed as render-only, and the round-4 results table and the frame history are honest.
- **The evolution climax:**
  - the inverted impact frames (394/395);
  - the pillar, the crystal ring and the violet shards;
  - the new state reading at 405-439;
  - the Ascended hold with violet only after 394.
- **The breath sequence:**
  - the orb charge close-up (175-212);
  - the 3-frame lunge and the beam;
  - the wide impact with the crystal eruption;
  - the retract (266-271), the recovery head shot and the shatter ring (300-311);
  - the empty target (315-324).
- **The game code** (unchanged since round 3): server-authoritative breath, AuraKit LOD that writes properties only when the band changes, Rate 0 + Emit bursts, and the leak-free `destroy()`. All 59 unit tests and the 754-value drift check pass.
- **SFX:** frame-placed, layered, −15.6 LUFS, true peak −1.0 dBTP, LRA 9.5 LU, 19/19 files pass QC, seamless loops.

## Round-3 items, checked against the files

- **Critical defects:** round 3 had none. None are new.
- **Fix 1 (contact sheet): resolved.**
- **Fix 2 (reproducibility and docs):**
  - Soundtrack byte-identical: resolved, reproduced.
  - README committed: resolved (`git status` is clean).
  - Mock types: resolved.
  - `camera_fade` listed: resolved.
  - Violet mapping printed as a known difference: not resolved (only noted in README:58-61).
- **Fix 3 (value plan and flicker): partly.**
  - The rune is dimmed, but the Ascended state is still about 1.7x the beam hold's mean luminance.
  - EvolveShock2 moved to +10 frames at brightness 1.6, but the worst small-window flicker is unchanged at 3 flashes.
- **Fix 4 (stereo, server-script test, Studio smoke test): not resolved**, none of the three.
- **Fix 5 (polish): not resolved.** The sparkles (110), gather (80), arc across the body (495) and puffs (450/470) all look the same as before. The one-take deviation is documented (README:88-91), which is fine.
- **Still open from rounds 1 and 2:** the mono mix (round 1), the server-script wiring test (rounds 1-2), the Studio smoke test (round 1), and the faint frost gather and arc on the body (round 2). Everything else from rounds 1 and 2 stays resolved: the connection leak, docs against configs, the debris, the steam timer, clip speeds, the camera shake and smoke tint.

## Claims checked against the artifacts

- **Handoff video spec:**
  - 30 fps, 499 frames, 768x432, H.264 + AAC: supported. The audio is AAC, 44.1 kHz, mono.
  - The MP4 in /tmp/review/r4 is identical to /tmp/ice6/out/ice_dragon.mp4 (same md5).
- **Frame history:**
  - Frame dates: 273 PNGs from 2026-12-20 15:xx and 226 from 2026-12-21 17:xx.
  - The full log shows the resume at 17:02 (274-499, round 3). The round-4 log re-renders 394-499.
  - README "frames 1-393 are the round 3 frames": supported.
- **README results table (round 4):**
  - Frames, 19/19 sounds, the soundtrack figures, sync 6/6 at 0.0 ms and the clean checks: all supported.
  - "8.2 s per frame": stale (computed above).
  - "Mean luminance 460-499: 0.110 → 0.103, beam hold 0.060": supported exactly (PNG frames).
  - "Contact sheet 20 panels from the final MP4": supported.
  - "Soundtrack byte-identical": supported.
- **benchmarks/README.md:35-42:** the new wording is accurate and reproduced.
- **examples/dragon-breath/README.md:78-85:**
  - "59 unit tests": supported (17 + 13 + 9 + 8 + 12).
  - "754 numbers": supported.
  - Type checks: now supported.
- **Brief acceptance criteria:**
  1. Score at least 85 with no critical defects: met here, at exactly 85.
  2. Every phase in the contact sheet by frame number: met.
  3. SFX within one frame in the final MP4: met, reproduced.
  4. Luau tests pass: met, reproduced.
  5. Render reproducible from the README commands:
     - Met for the bake and the sound.
     - The render needs the owner's dragon files and Blender, so I could not re-run it.
     - The delivered video is a documented splice of three render sessions.
- **Brief details:**
  - Value plan: met for highlights, not for overall level (fix 2).
  - Violet only at Ascended: yes, from 394.
  - Clean end with fade: yes. The MP4 fades through 481-499 and frame 499 is nearly black.

## Reproduced (commands and what they printed)

1. **Luau tests and the drift check**
   - Command: `PYTHONDONTWRITEBYTECODE=1 LUAU_BIN=/tmp/luau tests/luau/run.sh > /tmp/review/r4/scratch/luau_run.txt; diff … logs/luau_tests.txt`
   - Printed `exit=0` and `IDENTICAL`.
   - The last lines: `shared numbers: 754 compared, 2 known differences, 0 drifted` and `all Luau checks passed`.
2. **Sync in the final MP4**
   - Command: `python3 scripts/rbx_sfx.py sync /tmp/ice6/sfx/cues.json /tmp/review/r4/ice_dragon.mp4 --report /tmp/review/r4/scratch/sync_r4.json`
   - Printed `awaken 100`, `release 213`, `impact 216`, `beam_stop 266`, `shatter 300` and `evolve 394`, each `+0.0 ms (+0.00 f) … ok`.
3. **Loudness and channels**
   - Command: `ffmpeg -i ice_dragon.mp4 -vn -af ebur128=peak=true -f null -`
   - Printed `I: -15.6 LUFS`, `LRA: 9.5 LU`, `Peak: -1.0 dBFS`.
   - `ffprobe … channels,channel_layout` printed `channels=1|channel_layout=mono`.
4. **Sound rebuild at HEAD**
   - Command: `python3 benchmarks/dragon/make_sfx.py --out /tmp/review/r4/scratch/sfx_re`, then `cmp` on every file against /tmp/ice6/sfx.
   - Printed `exit=0` and `23 same` (no DIFF lines).
5. **Value plan, flashing and the join** (scratch/measure.py and scratch/flicker.py: WCAG linear luminance over every MP4 frame and PNG)
   - `PNG mean 460-499: 0.103`, `r3 PNG mean 460-499: 0.110`, `PNG beam 250-266 0.060`.
   - `share>0.9: beam 250-266 0.214%, burst 394-400 max 66.8%, 430-499 max 0.024%`.
   - `whole frame transitions: [215 −, 393 +, 394 −] max/s 2`.
   - `worst 128x96 (stride 16): (6, (512, 288), [394, 395, 396, 397, 398, 399])`. Round 3's MP4 gives `(6, (592, 288), …)`.
   - `r3 vs r4 PNG frame 394: MAD 0.01`, `396: 0.02`, `403: 4.57`, `450: 1.73`.
   - `r3 MP4 vs r4 MP4 MAD` is `0.00` at 380, 388 and 393.
6. **Visual items:** full-size frames 80, 110, 450, 470 and 495, as described in fix 3.

## Per-category notes

- **Visual 16/20.**
  - Strong peaks: the awaken burst (100-110), the charge close-up into the lunge and beam, and the inverted impact frames into the pillar and crystal ring.
  - Much of the vocabulary is still a familiar power-up kit: rune circles, shock rings, the pillar, star flares.
  - The lens-streak sparkles and the faint frost gather are unchanged.
- **Animation 13/15.**
  - Clear anticipation, a 3-frame lunge, the jaw closing in recovery, and bursts that land on the poses (100, 394).
  - The in-game clip handling is tested.
  - Deductions: the frost gather adds little to the anticipation. I could not verify foot contact at 768x432.
- **Composition 12/15.**
  - Sharp and soft layers on every beat; effects end cleanly; the target ends empty.
  - Deductions:
    - the Ascended mid-tone wash, still about 1.7x the beam hold;
    - the arc across the body at 495;
    - the gray nostril puffs;
    - the flicker window sitting exactly at the limit.
  - The rune dim is real but small.
- **SFX 9/10.** Layered, frame-accurate and well levelled. One point off for the mono mix, which has been open since round 1. Judged by analysis only.
- **Technical 13/15.**
  - Server-authoritative, APIs used as documented, no leaks, a meaningful drift test, and the mock types now complete.
  - Deductions: the server and client scripts are only compiled and analyzed, with no wiring test and no Studio run; the render-only `camera_fade` has no in-game counterpart (documented).
- **Performance 9/10.** Banded LOD with hysteresis at 4 Hz, bounded bursts, cleanup verified. Sockets follow bones every Heartbeat (skipped out of range); the `hz` assert allows up to 10.
- **Reproducibility 9/10.** One make.sh rebuilds the bake, the sounds, the render, the sync report and now the contact sheet; the soundtrack and the sounds rebuild byte for byte. One point off for:
  - the stale render-time figure;
  - the review pointer for a claim no review made;
  - the violet mapping not being printed;
  - a delivered video spliced from three sessions (documented and checked seamless, but not one clean run).
- **Art 4/5.** A consistent ice palette and crystal shapes, with violet only at Ascended. Off-style pieces: the lens-streak sparkles and the gray-teal puffs.

## Limits

- I could not listen to the audio.
- Roblox Studio and Blender were not run; the dragon files belong to the owner.
- I did not use a certified photosensitivity tool.

---

**Total score: 85/100 (gate PASS, exactly at the threshold).**

**Critical defects: none.**

**Top 5 fixes, in priority order:**
1. A stereo mix, a mock test of the server script's `OnServerEvent` wiring (non-owner, spoofed aim, cooldown), and the recorded Studio smoke test.
2. Bring the Ascended hold's overall level below the beam hold: lower the AuraFlamesT3 rate or brightness, or frame tighter (440-499).
3. Polish left from round 3: shard sparkles instead of lens-streak flares (105-119), a visible frost gather (55-99), FrostArcsT3 kept off the body (495), icier nostril puffs (450-480).
4. Give the 394-399 floor flicker some margin: one impact frame, or a softer EvolveShock onset (make.sh `--impact-frames`, make_fx.py:295-296).
5. Doc and check truths: the round-4 render time, drop "see the round 4 review", print the violet mapping in check_shared.py, cap `lod.hz` at 5 in AuraKit.luau:266.
