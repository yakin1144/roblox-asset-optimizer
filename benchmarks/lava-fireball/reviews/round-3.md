# Independent review, round 3 (lava fireball benchmark)

Reviewer: a new separate agent (not the round 1 or round 2 reviewer) that
did not build the work, given the handoff in `templates/review-handoff.md`
form: the video, every frame, the contact sheet, the code, the test and QC
logs, then the round 1 and 2 reviews to check item by item, the brief and the
rubric. It was not given the builder's opinion or list of changes. Saved
verbatim below.

Artifacts reviewed: `lava_fireball.mp4` (158 frames, 768x432, 30 fps),
rendered in one pass from an empty work folder after the round 2 fixes.

---

# Review: Lava Dragon fireball benchmark (second effect type), round 3

**Verdict: FAIL.** The score is 76/100. I found no critical defect, but the launch frames are a borderline call (see below). A pass needs 85.

Round 3 fixed several things from round 2:
- The charge no longer out-shines the launch.
- The recoil is now visible.
- The recovery is now seen as motion.
- The Audio classes are now in the API whitelist.
- The README counts are corrected.

The fix for the launch's value went too far, and the launch now has a new staging problem:
- **The launch flash out-shines the impact more than four times.** Frame 75 has 9,441 pixels above luma 220; the impact on 83 has 2,032. The phase table still calls the impact "the brightest frames".
- **The mouth is out of frame when the ball leaves.** On 73-75 the lunge carries the head below the bottom edge of the close-up. The brightest frames of the video are a white bloom at the frame edge behind a fan of horns.

Several round 2 items are still open:
- The blast still shows stacked crescent edges.
- A red rock still sits in the centre of the core.
- The rocks are still flat red.
- The mouth smoke still cannot be seen in the last shot.
- Three code gaps are still open: the client fade timer, the server's launch origin, and a clean check that counts quads.

```
Scores: visual 14/20, animation 10/15, composition 10/15, sfx 9/10,
        technical 13/15, performance 9/10, reproducibility 8/10, art 3/5
Total: 76 / 100 -> normalised 76/100 (no category N/A)
Critical defects: none (one borderline call, explained below)
```

Order of work: I looked at the contact sheet, then at full frames 60, 73, 74, 75, 77, 87 and 120. Then I looked at tile sheets of 66-81, 82-97, 1-64 and 100-158, and crops of the blast (85-95), the recoil (73-92) and the last shot (101-130, brightness ×2.2). After that I read the logs, the code, the docs, the round 1 and 2 reviews and the rubric. My scratch files are in `/tmp/review/lava3/scratch/`.

## Why each score

### Visual impact, 14/20

What is good:
- The impact stretch, frames 83-100, is the high point of the video. It runs flash, then hot core, then a billowing orange fireball, then a smoke ball, with a ground ring and scorch.
- The launch now produces a big hit of light.
- The wide shot of the launch (frames 76-82) reads well. The dragon recoils, the ball has a smoky trail, and the muzzle ring shows.
- The lava-crack skin is distinctive.

What loses points:
- The launch's light lands in the wrong place:
  - On 74-75 the flash is a white bloom at the bottom edge of the close-up. The mouth is out of frame.
  - It covers about 20-25 % of the frame: 8,540 and 9,441 pixels above luma 220, and mean luma jumps from 40 to 63.
  - After it, the impact (2,032 px) feels like the smaller event.
- The ball in flight is a generic flare disc.
- The sprites are mostly stock (Kenney).
- The close-up during the charge (31-73) is a busy mass of crust plates. The horned head is just readable on 60.
- The last shot (101-158) is 58 frames of mostly static wide. It has a slight push-in and a dim aftermath.

### Animation, 10/15 (+1)

What is good:
- The recoil now reads. In the wide (`recoil_crop.png`) the head and jaw are raised on 76-80 and are back down by 88.
- The lunge is now seen on 70-73 inside the close-up instead of being hidden by a cut.
- The recovery is now visible as motion: crouched on 101, upright on 104.

What loses points:
- The lunge carries the head out of the camera's frame (73-75). The camera does not follow it.
- The recovery happens in about 3 frames right after the cut at 101, so it reads as a snap more than a settle.
- The upright idle pose in the last shot (`f_0120.png`) looks awkward from behind, with the tail coiled under the body.
- I saw no foot sliding.

### VFX composition, 10/15 (-1)

What is good:
- The charge orb no longer out-shines the launch: frame 72 has 42 pixels above luma 220, down from 1,266.
- The muzzle rings are short.
- The cracks and scorch still hold and fade.

Still wrong:
- **The value plan is now inverted the other way.** The launch is 4.6× hotter than the impact (75: 9,441 px against 83: 2,032). The impact should be the biggest payoff, and the phase table says it is.
- **The launch flash sits at the bottom edge of the frame**, half out of shot, with the mouth not visible (`f_0074.png`, `f_0075.png`).
- **The blast lobes still show stacked crescent edges** on the left side on 86-92 (`blast_crop.png`). Rotating the lobes did not remove them.
- **Rocks are still in the core.** One red rock sits dead centre in the core on 88, 89 and 90, with another at the right edge of the core. The rocks now appear on 88, 5 frames after the impact, which is exactly when the core is still bright.
- **The mouth smoke is still invisible in the last shot.** Nothing shows at the head on 104-130, even with brightness ×2.2 (`exhale_boost.png`).

### SFX, 9/10

What is good:
- The sounds are layered.
- Sync is exact. My own 1 ms envelope measurement puts the launch onset at +0.0 ms and the impact at +1.0 ms.
- The exhale lifts the mix by 3.6 dB on frame 99.
- There is a short drop in level before the launch (frame 73 is at -41.8 dB, frame 74 at -7.6 dB), which makes the launch hit harder.

What loses a point:
- The mix's true peak is still -0.67 dBTP, above the -1.0 ceiling in the cue sheet.

### Technical, 13/15

Fixed:
- `AudioPlayer`, `AudioEmitter` and `Wire` are now in `tests/luau/api_props.luau:72-85`.
- I checked them against the creator-docs `AudioEmitter.yaml`:
  - `DistanceAttenuationMode` and `DistanceAttenuationBounds` exist.
  - `DistanceAttenuationBounds` is a NumberRange.
  - `InverseTapered` is a real enum item.
- So `luau/SFXKit.luau:170-171` is correct.

Not fixed:
- The server still launches from the rest-pose `AuraMouth` marker (`FireballServer.server.luau:45-61`). This is documented in `examples/dragon-fireball/README.md:84-88`.
- The client's fade `task.delay` is still not tracked by the cast cleanup (`FireballClient.client.luau:116-121`). Harmless, but untested.
- The game code has still never run in Studio.

The tests are meaningful and all pass (59 unit tests, compile and analyze clean, drift check 0 drifted).

### Performance, 9/10

- The work is bounded and LOD-banded.
- The lights are still not scaled by LOD.

### Reproducibility, 8/10

What is good:
- One `make.sh` run from an empty folder (exit 0, 23:10 for 158 frames, 8.8 s per frame) produced the reviewed file. `cmp` shows the MP4 is the same file.
- The README now says 37 effects and 6 sounds, which matches log line 50 and the cue sheet.

What loses points:
- The clean check still counts quads with alpha above 0.02, not visible coverage (`scripts/rbx_fx3d.py:2092-2101`).
- Two phase-table claims are contradicted by the frames (see the claims table).

### Art direction, 3/5

- The fire palette is consistent.
- The rocks are still flat salmon-red polygons with almost no crust shading (88-95).
- The sky is still plain maroon.
- The element identity, the lava skin, exists only in the render. This is documented.

## Critical defects

None. I checked each item on the rubric's list:

- **Client authority:** none. The server picks targets and deals damage.
- **Leaks:**
  - None in the tests (whole-cast, untag mid-flight and late-client tests pass).
  - In the render, the clean checks at 152 and 158 pass. Only allowed effects are listed, and the frames agree.
- **Runtime errors:** the render path exited 0. The game path was compiled, analysed and unit-tested only.
- **Assets:** Kenney CC0 sprites and self-made sheets and sounds.
- **Flashing:** there is one flash, 74-75 (mean luma 40, 49, 63), followed by the cut on 76 (mean luma 32). That is not three flashes in one second.
- **Sync:** 0.0 ms and +1.0 ms, well within one frame.
- **Silhouette at a peak (borderline):**
  - On the release frames 74-75, the head and mouth are below the bottom edge of the close-up. Only the wings and the pale horn crest are in frame, so you cannot see what fires the ball.
  - I do not count it as critical, for three reasons. It lasts 2 frames (67 ms). The wings and crest still identify the dragon. The cut on 76 shows the whole recoiling dragon clearly.
  - This matches how round 2 treated the frame-72 smear. A stricter reading of "silhouette lost at a peak moment" would block acceptance here. Fix it either way (fix 1).
- **Docs contradicted:** two phase-table statements are contradicted (impact "the brightest frames"; the mouth smoke). The README's own numbers are correct and honest, and no test or number is fabricated. So I count these as minor, as round 2 did for the mouth smoke.

## Round 2 top-5 items, checked one by one

| Round 2 fix | Status | Evidence |
|---|---|---|
| 1a. Show the launch big enough (medium shot or cut after the snap) | Partly fixed; new staging problem | The close-up now holds through the flash (cut on 76), but the head has left the bottom of the frame on 73-75 (`f_0073-75.png`) |
| 1b. Charge peak below the launch | Fixed, then overshot | 72: 42 px; 74: 8,540; 75: 9,441. The impact (83: 2,032) is now far below the launch |
| 2a. Recoil large enough to read | Fixed | The head is raised on 76-80 and settles by 88 (`recoil_crop.png`) |
| 2b. Recovery seen as motion, not across the cut | Partly fixed | Crouched on 101, upright on 104: visible, but it is a 3-frame snap just after the cut |
| 3a. No crescent edges in the blast | Not fixed | Stacked left edges on 86-92 (`blast_crop.png`) |
| 3b. Rocks out of the core until about 89 | Not fixed | The rocks appear on 88. A red rock is in the core centre on 88, 89 and 90 |
| 3c. Shade the rocks (crust, glowing edge) | Barely | Still flat red polygons on 88-95 |
| 4. Mouth smoke readable in the last shot, or correct the table | Not fixed | Nothing at the head on 104-130 even at brightness ×2.2. `creatures-and-auras.md:82` still promises it ("faint") |
| 5a. README "35 effects" / "5 sounds" | Fixed | README now says 37 and 6; log line 50 says 37 effects |
| 5b. Clean check measures visible coverage | Not fixed | `rbx_fx3d.py:2092-2101` counts quads with alpha above 0.02 |
| 5c. Audio classes in `api_props.luau` | Fixed | `api_props.luau:72-85`, verified against creator-docs |
| 5d. Track the client fade timer | Not fixed | `FireballClient.client.luau:116-121` |
| 5e. Server launch origin at the launch pose | Not fixed (documented) | `FireballServer.server.luau:45-61`; README:84-88 |
| Round 1 leftovers: Studio never run, sky, flat rocks | Open | as above |

## Top 5 fixes, most important first

1. **Re-stage the release so the mouth and the ball are in frame, and make the impact the brightest moment.**
   - Reframe the close-up to follow the head down on 70-75, or cut to a medium shot on 73. Camera shots are in `benchmarks/lava-fireball/scene.py`; the cut frames are in `beats.json`.
   - Reduce the muzzle flash or muzzle glow so the 74-75 pixel count is below the impact's (`make_fx.py`, the MuzzleFlash and MuzzleGlow sizes), or raise ImpactCore and ImpactFlash.
   - Target: 83-84 brightest; 74 second.
2. **Clean the blast.**
   - Merge the three ImpactBlast lobes into one flipbook sheet, or offset them along the view axis so no crescent edge shows on 86-92.
   - Spawn the rocks outside the core's screen footprint, or delay them to about 92 (`make_fx.py` ImpactRocks `spawn_box` / `appear_frame`).
   - Give the rocks a dark crust with a glowing edge instead of a flat fill.
3. **Fix the last shot (101-158).**
   - Show the mouth smoke against the lava glow, or delete the claim (`creatures-and-auras.md:82`).
   - Let the recovery blend play over 6-8 frames after the cut, not 3 (`beats.json` recover 98, the idle blend).
   - Shorten or animate the static 50-frame tail.
4. **Close the game-code gaps.**
   - Launch from the mouth position at the launch pose (`FireballServer.server.luau:45-61`).
   - Track the fade `task.delay` in the cast cleanup and test it (`FireballClient.client.luau:116-121`).
   - Run the Studio smoke test.
5. **Make the checks and docs strict.**
   - Clean check by visible coverage (alpha × cell) (`rbx_fx3d.py:2092-2128`).
   - Correct the phase table's "the brightest frames" for the impact (`creatures-and-auras.md:80`) until it is true.
   - Bring the mix's true peak to -1.0 dBTP (the limiter in `rbx_sfx.py`).

## What works and must be kept

- **The impact payoff, 83-100:** flash, hot core, billow, smoke ball, ground ring and scorch.
- **The wide shot of the launch and flight (76-82):** a readable recoil, the trail and the ring.
- **The visible recoil, and the dim charge orb** (72: 42 px).
- **Projectile timing solved from the beats:** 29.033 studs/s, ball at the pillar face on 83. The same numbers flow into the tested game code.
- **Sound:** layered, the silence before the launch, exact sync, the exhale lift, a clean explosion tail.
- **The pipeline:**
  - one `make.sh` from an empty folder;
  - a data-driven effect spec with a clean-check gate;
  - `hold_cuts`;
  - the drift check (754 compared, 0 drifted);
  - a byte-identical MP4.
- **The server-authoritative game code,** with whole-cast virtual-clock tests.
- **The honest README results table,** including the 74-75 brightness numbers.

## Claims checked against the artifacts

| Claim (source) | What the files show | Verdict |
|---|---|---|
| 158 frames, 5.27 s, H.264 + AAC mono 44.1 kHz | ffprobe: 158 frames, 5.2667 s, h264 768x432, aac 44100 Hz, 1 channel | holds |
| Brightest pixels: 72: 42; 74: 8,540; 75: 9,441; 83: 2,032; 84: 1,904 (README) | My count gives exactly these | holds |
| Impact "flash and hot core (the brightest frames)" (`creatures-and-auras.md:80`) | The impact is 2,032 px against 9,441 on 75 | **contradicted (minor)** |
| "Plan the values: the launch and impact frames must be the brightest" (`creatures-and-auras.md:98`) | Both are above the rest, but the launch dominates | partly |
| "the close-up holds through the flash, the cut to the wide is on 76" | Yes, but the mouth is out of frame on 73-75 | holds; staging problem |
| Recoil "74-88 (peak 76)" | Raised on 76-80, settled by 88 | holds |
| "smoke from the mouth until 123 (faint in the last, wide shot)" (`creatures-and-auras.md:82`) | Not visible at the head on 104-130, even at ×2.2 | **contradicted (minor, carried over from round 2)** |
| "lobes rotated up to 35 degrees" so no crescents (README pass 11) | Crescent edges on 86-92 | partly |
| "rocks with less glow (crust shading shows), appearing 5 frames after the impact" | They appear on 88, but they are flat red and in the core on 88-90 | partly |
| "the last shot pushes in" | A slight push-in, 108 to 158 | holds |
| Rocks sink from 128, gone by 140 | Rocks visible on 128-136, none on 140 | holds |
| Clean checks pass at 152 and 158 | The log and the report agree; still a quad count | holds, weak check |
| Sync 0.0 ms on 74 and 83 in the final MP4 | Re-run: 0.0 ms. Independent envelope: +0.0 / +1.0 ms | holds |
| Exhale lifts the mix about 2 dB on 98-102 | -14.1 dB on 98, -10.5 dB on 99 (+3.6 dB) | holds (understated) |
| 37 effects, 6 sounds (README) | Log line 50: 37 effects; 6 wavs plus the soundtrack | holds |
| 754 compared, 0 drifted, 1 known fireball difference | Re-run: identical | holds |
| 8.8 s per frame | Log: 23:10 for 158 frames = 8.8 s | holds |
| Reviewed video is the make.sh output | `cmp /tmp/lava8/out/lava_fireball.mp4 lava_fireball.mp4`: same | holds |

## Reproduced

```
$ LUAU_BIN=/tmp/luau tests/luau/run.sh > /tmp/review/lava3/scratch/luau_rerun.txt; echo exit $?
exit 0
$ diff scratch/luau_rerun.txt logs/luau_tests.txt && echo IDENTICAL
IDENTICAL
AuraKit 17 / BreathLogic 13 / DragonBreathFX 9 / FireballFX 8 / ProjectileLogic 12 passed, 0 failed
compiled 17 files; analyze: clean; shared numbers: 754 compared, 2 known differences, 0 drifted

$ python3 scripts/rbx_sfx.py sync /tmp/lava8/sfx/cues.json /tmp/review/lava3/lava_fireball.mp4 --report scratch/sync.json
[sync] release          frame   74  error   +0.0 ms (+0.00 f) match 1.00  ok
[sync] impact           frame   83  error   +0.0 ms (+0.00 f) match 0.99  ok
# independent 1 ms RMS onset (+6 dB over the preceding 25 ms), from ffmpeg-decoded MP4 audio:
onset 74 expected 2433.3 found 2433.3 ms
onset 83 expected 2733.3 found 2734.3 ms
# per-frame RMS (dB): 73 -41.8 | 74 -7.6 | 98 -14.1 | 99 -10.5

# pixels > luma 220 (PIL "L"), mean |Δluma| to the previous frame, mean luma, from /tmp/lava8/frames
72: 42   (30.6, 41.7)    73: 157  (32.8, 40.0)
74: 8540 (26.0, 48.8)    75: 9441 (34.1, 63.0)   76: 203 (46.2, 32.2)  <- cut
83: 2032 (9.7, 38.8)     84: 1904 (7.6, 38.0)    85: 1426   86: 858   87: 754   88: 103
cuts: 31 (23.7), 76 (46.2), 101 (19.7)

$ curl -s https://raw.githubusercontent.com/Roblox/creator-docs/main/content/en-us/reference/engine/classes/AudioEmitter.yaml | grep -n "name: AudioEmitter\."
... AudioEmitter.DistanceAttenuationBounds (type: NumberRange)
... AudioEmitter.DistanceAttenuationMode (type: DistanceAttenuationMode; enum has InverseTapered)
-> SFXKit.luau:170-171 is valid API

$ cmp /tmp/lava8/out/lava_fireball.mp4 /tmp/review/lava3/lava_fireball.mp4 && echo same
same
```

Visual evidence, all in `/tmp/review/lava3/scratch/`:
- `s_66_81.png`: the lunge and the head leaving the frame on 72-75, then the wide on 76.
- `s_82_97.png` and `blast_crop.png`: the crescent lobes and the rocks in the core on 86-92.
- `recoil_crop.png`: the recoil on 76-88.
- `exhale_boost.png`: no mouth smoke on 101-130.
- `s_misc.png` and `s_end.png`: the idle, the charge, and the static last shot.

The full frames referred to are `/tmp/lava8/frames/f_0073.png`, `f_0074.png`, `f_0075.png`, `f_0077.png`, `f_0087.png` and `f_0120.png`.
