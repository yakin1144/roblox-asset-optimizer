# Independent review, round 4 (lava fireball benchmark, last allowed round)

Reviewer: a new separate agent (not any earlier reviewer) that did not build
the work, given the handoff in `templates/review-handoff.md` form: the video,
every frame, the contact sheet, the code, the test and QC logs, then the
round 1-3 reviews to check item by item, the brief and the rubric. It was not
given the builder's opinion or list of changes. Saved verbatim below.

Artifacts reviewed: `lava_fireball.mp4` (158 frames, 768x432, 30 fps),
rendered in one pass from an empty work folder after the round 3 fixes.

---

# Review: Lava Dragon fireball benchmark (second effect type), round 4

**Verdict: FAIL.** The score is 80/100 and I found no critical defect. A pass needs 85, so the benchmark does not pass.

Round 4 fixed several things from round 3:
- The head and the ball are now in the close-up on the launch frame.
- The gap between the launch and the impact brightness shrank from 4.6× to 1.35×.
- The rocks no longer sit in the blast core.
- The mix's true peak is now -1.0 dBTP.
- The recovery reads as motion over about 8 frames.
- The mouth-smoke claim was corrected.

Several things are still open or new:
- **The launch is still the brightest frame of the video.**
- **The blast still shows stacked crescent edges.**
- **The rocks pop in already in flight and are still flat red.**
- **All three game-code gaps are untouched:** the launch origin, the client fade timer, and Studio, which has never been run.
- **The clean check still counts quads.**
- **The phase table has a new stale number:** it says the rocks appear from 85, but they appear from 92.

```
Scores: visual 15/20, animation 11/15, composition 11/15, sfx 10/10,
        technical 13/15, performance 9/10, reproducibility 8/10, art 3/5
Total: 80 / 100 -> normalised 80/100 (no category N/A)
Critical defects: none
```

Order of work:
1. The contact sheet.
2. My own tile sheets of frames 1-70 (every 3rd), 66-89 (every frame), 90-158 (every 3rd) and 1-6.
3. Full frames 1, 28, 76, 83, 87, 95, 102 and 158.
4. Crops of the launch (70-75), the blast (84-95, with a 2.5× zoom of 86-90) and the last shot (100-158, brightness ×1.8-2.0).
5. Then the logs, the code, the docs, the three earlier reviews and the rubric.

My scratch files are in `/tmp/review/lava4r/scratch/`.

## Why each score

### Visual impact, 15/20 (+1)

What is good:
- **The release is now staged in the close-up.** On 72-74 the camera follows the lunge, and the horned head stays in frame. On 74 the ball sits at the snout, with streaks and the flash (`r1.jpg`). The cut to the wide comes on 75.
- **The impact stretch, 83-100, is still the high point.** It runs flash, hot core, billowing orange fireball, smoke ball, ground ring and scorch.
- **The wide shot of the launch and flight (75-82) reads well.** It has the recoil, the muzzle ring and the smoky trail.
- The lava-crack skin is distinctive.

What loses points:
- **The launch still out-shines the payoff.** Frame 74 has 4,553 pixels above luma 220. The impact frames have 3,381 (83) and 2,686 (84).
- **In the close-up (31-74) the head is hard to read.** It is a dense field of glowing crust plates, and at the peak the face is behind the orb's bloom and a fan of horns.
- **The ball in flight is still a generic flare disc**, and most sprites are stock (Kenney).
- **The last shot (101-158) is dim and nearly static.** Mean frame-to-frame change is 1-2.5 luma from 104 on. The push-in ends around 141, and then 17 frames hold.

### Animation, 11/15 (+1)

What is good:
- The lunge on 70-74 is now followed by the camera.
- The recoil in the wide reads: the head is up on 75-80.
- The recovery is now a visible blend: crouched on 101, upright by 105-109 (`tail.jpg`). It no longer snaps in 3 frames.
- I saw no foot sliding.

What loses points:
- The charge hold (41-70) is mostly static: the orb grows, the body barely moves.
- The upright idle in the last shot reads awkwardly from behind. The tail is coiled under the body and the wings are half folded (`f_0158.png`).
- The rendered frame 1 is a motion-blur smear (`f_0001.png`). The MP4's fade-in hides it (MP4 frame 1 YAVG 16), so this costs nothing in the deliverable.

### VFX composition, 11/15 (+1)

Fixed:
- **No rock in the core.** The rocks now appear on 92, below the fireball (`blast.jpg`).
- **The value plan is close to balanced.** The ratio fell from 4.6× to 1.35×, and the impact stays hot longer (83-87: 3,381 / 2,686 / 1,963 / 1,402 / 1,159 px).

Still wrong:
- **The launch frame is still the brightest of the video** (74: 4,553 > 83: 3,381).
- **The blast lobes still show stacked crescent edges.** Two or three offset left contours are clear on 86, 88, 89 and 90 (`lobes.jpg`). This is the third round with the same defect.
- **The rocks pop on.** None are visible on 91. On 92 twelve rocks appear at once, already spread out at ground level, some mid-air with shadows (`blast.jpg`). The cause is `make_fx.py:193-197`: `blast_frame: I` with `appear_frame: I + 9`, so they are simulated from 83 but hidden until 92. Nothing is seen flying out of the blast.
- **The mouth smoke is still invisible in the last shot** (101-130 at ×2). It is now honestly documented as too faint, but the layer contributes nothing on screen.

### SFX, 10/10 (+1)

- **Layered:** bed, riser, launch, explosion, burning loop, rock clatter and exhale.
- **Silence before the launch:** frame 73 is at -42.1 dB, frame 74 at -7.9 dB.
- **Exact sync in the final MP4:** 0.0 ms on both cues, and my own envelope measurement agrees (see Reproduced).
- **True peak now -1.0 dBTP:** ffmpeg `ebur128` measures it on both the soundtrack and the MP4.
- **Clean levels:** -15.8 LUFS integrated, no clipping.
- **The exhale lifts the mix 3.6 dB on 99.**
- The fire loop's RMS ratio is 1.85 against a limit of 2.0. That is within the limit but close to it.

### Technical, 13/15 (unchanged)

What is good:
- The game is server-authoritative. The server picks the dragon, clamps the aim, sweeps the ball and deals the damage (`FireballServer.server.luau:115-137`).
- The tests are meaningful and all pass: 59 unit tests, compile and analyze clean, and the drift check shows 754 compared with 0 drifted.

Not fixed, and none of these files changed since round 2:
- The launch origin is still the rest-pose `AuraMouth` marker (`FireballServer.server.luau:45-61`).
- The client fade `task.delay` is still not tracked by the cast cleanup (`FireballClient.client.luau:113-121`).
- The code has never run in Studio (`examples/dragon-fireball/README.md:103-105`).

### Performance, 9/10

- The effects are bounded and LOD-banded.
- The lights are still not scaled by LOD.

### Reproducibility, 8/10

What is good:
- One `make.sh` run from the empty `/tmp/lava10` exited 0. It took 24:01 for 158 frames, which is the 9.1 s per frame the README states.
- `cmp` shows the reviewed MP4 is that output.
- Every brightness number in the README matches my count exactly, including "the launch frame is still slightly hotter", which is honest.

What loses points:
- The clean check still counts quads with alpha above 0.02, not visible coverage (`scripts/rbx_fx3d.py:2091-2101`).
- The phase table contradicts the frames on the rock timing (see the claims table).

### Art direction, 3/5 (unchanged)

- The fire palette is consistent.
- The rocks are still flat red-salmon polygons with no visible crust (92-128).
- The sky is still plain maroon.
- The lava identity exists only in the render. This is documented.

## Critical defects

None. I checked each item on the rubric's list:

- **Client authority:** none. A client sends only an aim hint, and the server clamps it.
- **Leaks:**
  - The tests pass.
  - The render's clean checks at 152 and 158 pass with only allowed effects listed, and frame 158 agrees: only ambient embers and faint smoke are left.
- **Runtime errors:** the render path exited 0. The game path was compiled, analysed and unit-tested only.
- **Assets:** Kenney CC0 sprites plus self-made sheets and sounds.
- **Flashing:** one flash, 72-74 (mean luma 50.5, 54.8, 59.9), then the cut on 75 (32.3). The impact's 83 (43.5) decays smoothly.
- **Sync:** 0.0 ms and about +0.7 ms in the final MP4.
- **Silhouette at a peak:** the round 3 borderline case is resolved. On 73-74 the head, crest and wings are in frame, and on 83 the whole dragon is readable in the wide.
- **Docs contradicted:** one stale number in the phase table (rocks "from 85"; they appear on 92). The README gives the correct 92. No test, number or result is fabricated, so I count it as minor, as earlier rounds did with phase-table slips.

## Round 3 top-5 items, checked one by one

| Round 3 fix | Status | Evidence |
|---|---|---|
| 1a. Keep the mouth and ball in frame at the release | Fixed | The camera tilts with the lunge. Head and ball are in frame on 72-74 (`r1.jpg`); the cut is on 75 (mean abs Δluma 45.3) |
| 1b. Impact the brightest, launch second | Partly fixed | 74: 4,553 vs 83: 3,381 (was 9,441 vs 2,032) |
| 2a. No crescent edges in the blast | Not fixed | Stacked left contours on 86-90 (`lobes.jpg`) |
| 2b. Rocks out of the core, or delayed to about 92 | Fixed, with a new pop-in | `appear_frame: I + 9` gives 92, below the fireball. All 12 appear at once mid-flight (`blast.jpg` 91→92) |
| 2c. Shade the rocks (crust, glowing edge) | Not fixed | Flat red polygons on 92-128 (`f_0095.png`) |
| 3a. Mouth smoke readable, or correct the claim | Fixed by the docs | `creatures-and-auras.md:82` now says "too faint to see". Still invisible on screen |
| 3b. Recovery over 6-8 frames after the cut | Fixed | Crouched on 101, upright by 105-109 (`tail.jpg`) |
| 3c. Shorten or animate the static tail | Partly fixed | Push-in until about 141, static 141-158 (Δluma 1.0-2.2 per frame) |
| 4a. Server launch origin at the launch pose | Not fixed (documented) | `FireballServer.server.luau:45-61`; README:84-88 |
| 4b. Track the client fade timer | Not fixed | `FireballClient.client.luau:113-121` |
| 4c. Studio smoke test | Not done | `examples/dragon-fireball/README.md:103-105` |
| 5a. Clean check by visible coverage | Not fixed | `rbx_fx3d.py:2091-2101` |
| 5b. Correct "the brightest frames" for the impact | Fixed by the docs | `creatures-and-auras.md:80` now reads "meant to be the brightest… the lava README gives the measured counts" |
| 5c. Mix true peak at -1.0 dBTP | Fixed | ebur128: True peak -1.0 dBFS, both the WAV and the MP4 |
| Earlier leftovers: plain sky, flat rocks, Studio never run | Open | as above |

## Top 5 fixes, most important first

1. **Make the impact the brightest moment, and give it rocks that fly.**
   - Raise ImpactFlash or ImpactCore, or trim MuzzleFlash and MuzzleGlow, so that 83-84 is above 74 in pixels over luma 220. The emitters are in `benchmarks/lava-fireball/make_fx.py:155-162` and the muzzle block.
   - Let the rocks be seen leaving the blast instead of popping on at 92. One way is to start them at about 90 with `blast_frame` near `appear_frame`, from the edge of the fireball (`make_fx.py:193-197`).
2. **Remove the crescent edges from the blast (86-90).**
   - Use one combined flipbook sheet, or one lobe with a hot core under it.
   - Or push the extra lobes behind the main one along the view axis, so their edges are not side by side (`make_fx.py:164-170`, ImpactBlast `emit` and `Rotation`).
3. **Close the game-code gaps, which are unchanged since round 2.**
   - Launch from the mouth at the launch pose (`FireballServer.server.luau:45-61`).
   - Track the fade `task.delay` in the cast cleanup and add a test (`FireballClient.client.luau:113-121`).
   - Run the Studio smoke test (`examples/dragon-fireball/README.md:105`).
4. **Art pass on the props and the last shot.**
   - Give the rocks a dark crust with glowing edges. The debris colour and glow are in `make_fx.py:193-197`, the shader in `rbx_fx3d.py` debris.
   - Add a gradient or a haze to the plain maroon sky (`scene.py` world).
   - Make the mouth smoke visible against the lava glow, or drop the layer.
   - End the push-in on the last frame rather than at about 141.
5. **Make the checks and docs strict.**
   - Clean check by visible coverage (alpha × cell) (`rbx_fx3d.py:2091-2128`).
   - Correct "12 red-hot rocks from 85" to 92 (`references/creatures-and-auras.md:80`).

## What works and must be kept

- **The re-staged release:** the close-up follows the lunge, the ball and flash sit at the snout on 74, and the cut to the wide comes on 75.
- **The impact payoff, 83-100:** flash, hot core, billow, smoke ball, ground ring and scorch. The impact stays hot over 83-87.
- **The wide launch and flight shot (75-82),** with the recoil, the trail and the ring.
- **The recovery blend (101-109).**
- **Sound:** layered, the silence before the launch, frame-exact sync in the MP4, true peak at the ceiling, the exhale lift.
- **Projectile timing solved from the beats:** 29.033 studs/s, frames 74-83. The ProjectileLogic tests check the same numbers.
- **The pipeline:**
  - one `make.sh` from an empty folder;
  - a data-driven spec with a clean-check gate;
  - `hold_cuts`;
  - the fade-in that hides the frame-1 smear;
  - the drift check (754 compared, 0 drifted).
- **The server-authoritative game code** with whole-cast virtual-clock tests.
- **The honest README results table,** including the admission that the launch is still hotter than the impact.

## Claims checked against the artifacts

| Claim (source) | What the files show | Verdict |
|---|---|---|
| 158 frames, 5.27 s, H.264 + AAC (README:63) | ffprobe: h264 768x432, 30/1, 158 frames, 5.2667 s; aac | holds |
| Brightest pixels: 72: 40; 74: 4,553; 83: 3,381; 84: 2,686; 85: 1,963 (README:70) | My count gives exactly these | holds |
| "the close-up tilts down with the lunge… the cut to the wide is on 75" (`creatures-and-auras.md:78`) | Head in frame on 72-74; cut on 75 | holds |
| Impact "meant to be the brightest frames" (`creatures-and-auras.md:80`) | It is not (74 > 83), but the wording no longer claims it is, and the README gives the numbers | holds as worded |
| "12 red-hot rocks from 85" (`creatures-and-auras.md:80`) | `appear_frame: I + 9` = 92. No rocks on 85-91; 12 appear on 92 | **contradicted (minor)** |
| "Debris: 12 rocks, from frame 92… sink from frame 128" (README:69) | Rocks first on 92; `end_frame: I + 45` = 128 | holds |
| Mouth smoke "too faint to see in the last, wide shot" (`creatures-and-auras.md:82`) | Nothing visible at the head on 101-130 at ×2 | holds |
| True peak -1.0 dBTP, -15.9 LUFS (README:65) | ebur128 on the WAV: TP -1.0. On the MP4: TP -1.0, I -15.8 LUFS | holds |
| Sync 0.0 ms on 74 and 83 in the final MP4 (README:66) | Re-run: 0.0 / 0.0 ms. My envelope onset: 2434 ms (expected 2433.3) and about 2734 ms (expected 2733.3) | holds |
| Clean checks pass at 152 and 158 (README:68) | Report `ok: true` for both; frame 158 shows only embers and faint smoke | holds (weak check) |
| 37 effects, 6 sounds (README:23-24) | Log line 50: 37 effects; 6 WAVs plus the soundtrack | holds |
| 9.1 s per frame (README:72) | Log: 24:01 for 158 frames = 9.1 s | holds |
| 754 compared, 0 drifted (`luau_tests.txt`) | Re-run identical | holds |
| Reviewed video is the make.sh output | `cmp /tmp/lava10/out/lava_fireball.mp4 lava_fireball.mp4`: same | holds |

## Reproduced

```
$ LUAU_BIN=/tmp/luau tests/luau/run.sh > /tmp/review/lava4r/scratch/luau_rerun.txt 2>&1; echo exit $?
exit 0
$ diff scratch/luau_rerun.txt logs/luau_tests.txt && echo IDENTICAL
IDENTICAL
AuraKit: 17 / BreathLogic: 13 / DragonBreathFX: 9 / FireballFX: 8 / ProjectileLogic: 12 passed, 0 failed
compiled 17 files; analyze: clean
shared numbers: 754 compared, 2 known differences, 0 drifted

$ python3 scripts/rbx_sfx.py sync /tmp/lava10/sfx/cues.json /tmp/review/lava4r/lava_fireball.mp4 --report scratch/sync.json
[sync] release          frame   74  error   +0.0 ms (+0.00 f) match 1.00  ok
[sync] impact           frame   83  error   +0.0 ms (+0.00 f) match 0.99  ok

# independent: 1 ms RMS of the ffmpeg-decoded MP4 audio (48 kHz mono)
1 ms RMS dB around the impact: ... 2726: -28 -28 -28 -29 -28 -29 | 2732: -32 -25 -19 -15 -12 -16 | 2738: -18 -7 -5 -5
-> impact onset at about 2734 ms (expected 2733.3); launch onset 2434 ms (expected 2433.3)
per-frame RMS (dB): 72 -39.9 | 73 -42.1 | 74 -7.9 | 83 -8.5 | 98 -14.5 | 99 -10.9

$ ffmpeg -nostats -i lava_fireball.mp4 -af ebur128=peak=true -f null -
  I: -15.8 LUFS ... True peak: Peak: -1.0 dBFS

# pixels > luma 220 (PIL "L"), mean |Δluma| to the previous frame, mean luma, /tmp/lava10/frames
71: 106 (21.7, 43.6)   72: 40 (33.1, 50.5)   73: 301 (41.6, 54.8)
74: 4553 (35.3, 59.9)  75: 316 (45.3, 32.3)  <- cut to the wide
83: 3381 (13.9, 43.5)  84: 2686  85: 1963  86: 1402  87: 1159
cuts: 31 (23.8), 75 (45.3), 101 (19.6); last shot from 104: Δluma 1.0-2.7 per frame

$ cmp /tmp/lava10/out/lava_fireball.mp4 /tmp/review/lava4r/lava_fireball.mp4 && echo same
same
```

Visual evidence, all in `/tmp/review/lava4r/scratch/`:
- `r1.jpg`: frames 70-75. The head and ball stay in the close-up, then the cut on 75.
- `blast.jpg`: frames 84-95. No rocks in the core; the rocks pop on at 92.
- `lobes.jpg`: frames 86, 88, 89 and 90 at 2.5×. The stacked crescent edges.
- `last.jpg` and `tail.jpg`: frames 100-158, brightened. The recovery blend, no mouth smoke, the static end.
- `s0.jpg`: frames 1-6. The motion-blur smear on rendered frame 1, which the MP4 fade-in hides.
- `lum.txt`: per-frame bright-pixel count, frame difference and mean luma.
