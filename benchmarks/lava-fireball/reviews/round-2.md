# Independent review, round 2 (lava fireball benchmark)

Reviewer: a new separate agent (not the round 1 reviewer) that did not build
the work, given the handoff in `templates/review-handoff.md` form: the video,
every frame, the contact sheet, the code, the test and QC logs, then the
round 1 review to check item by item, the brief and the rubric. It was not
given the builder's opinion or list of changes. Saved verbatim below.

Artifacts reviewed: `lava_fireball.mp4` (158 frames, 768x432, 30 fps),
rendered in one pass from an empty work folder after the round 1 fixes.

---

# Review: Lava Dragon fireball benchmark (second effect type), round 2

**Verdict: FAIL.** The score is 76/100 with no critical defects. A pass needs 85 or more with no critical defects. Round 1's critical defect (decals that never showed) is fixed. Most of round 1's top-5 items are fixed or partly fixed. What still keeps the score down:

- The launch is staged small, in a wide shot, and is still dimmer than the charge peak.
- The recoil is barely visible, and the lunge is still hidden behind the 72→73 cut.
- The blast still shows stacked disc edges, and red rocks still sit inside the core.
- The flat, unlit rocks look off-style.
- The final shot is a static wide that runs 58 frames.

```
Scores: visual 14/20, animation 9/15, composition 11/15, sfx 9/10,
        technical 13/15, performance 9/10, reproducibility 8/10, art 3/5
Total: 76 / 100 -> normalised 76/100 (no category N/A)
Critical defects: none
```

I looked at the artifacts first: the contact sheet, then frames 1-158 (full frames, crops and tile sheets of 1-30, 70-90, 83-90, 89-158 and 96-122). After that I read the logs, the code diff, the docs, the round 1 review and the rubric.

## Why each score

- **Visual impact, 14/20.**
  - What is good:
    - The impact is now a real peak. Frames 83-87 are hot: 2,063, 1,929, 1,392, 838 and 706 pixels above luma 220. It billows into a lit orange fireball on 89-95 and a smoke ball by 100.
    - The muzzle flash on 74 reads (844 px against 65 in round 1).
    - The lava-crack skin is distinctive.
    - Ground cracks under the dragon light the floor from 73 to about 122.
  - What loses points:
    - The launch happens in a wide shot where the dragon fills about a third of the frame. The best build-up, the close-up on 31-72, is the brightest moment before the impact (1,266 px on frame 72, more than the launch's 844).
    - The close-up's head is a jumble of crust plates. On frame 38 no face or jaw can be read, only horns and wings.
    - The closing shot (101-158) is a static rear three-quarter wide. The aftermath is small and dim in it.
    - The sprites are mostly stock (Kenney).
- **Animation, 9/15.**
  - What is good:
    - An additive recoil now exists. In the crop sheet (scratch `recoil.png`) the snout rises on 76-78 and is back down by 86-90, and the mouth on 74 is steady.
    - Anticipation reads through the slowed charge.
  - What loses points:
    - The recoil is a few pixels at this framing, so it does not read as a snap.
    - The lunge still happens on 70-72 under heavy motion blur, and the 72→73 cut still hides it.
    - The recovery blend (98-106) is split by the cut at 100→101. The new shot starts with the dragon already upright, so the recovery is not seen as motion.
    - No foot sliding or limbs through the body are visible.
- **VFX composition, 11/15.**
  - Fixed:
    - The decals now hold. Cracks show 73-122 and are faded by 128.
    - The ground scorch shows 89-146, is faint on 150 and is gone by 154 (scratch `scorch_sheet.png`).
    - The muzzle rings now last 75-80 instead of 76-85.
    - The smoke is lighter and holds in the impact shot until 100.
  - Still wrong:
    - The value plan is only partly right. The charge peak (72: 1,266 px) is still brighter than the launch (74: 844 px). The README says so openly.
    - On 86-90 the blast lobes still show hard concentric crescent edges, so it reads as 2-3 offset discs at the left edge. Staggering them one frame apart helped but did not remove it.
    - On 86-88 two small red rocks sit in front of the bright core (scratch `blast.png`, `rocks.png`). This is much less of a "face" than in round 1, but still visible.
    - After the cut at 101 the smoke column almost disappears against the dark ground and sky. It shows only when the contrast is boosted (scratch `exhale_boost.png`).
- **SFX, 9/10.**
  - Fixed:
    - The exhale is now a fire preset (`smoke_exhale`). It lifts the mix from -14.1 dB on frame 98 to -10.5 dB on frame 99 (my per-frame RMS of the MP4 audio).
    - A rock clatter now plays on 93.
    - `explosion.wav` and the bundled `explosion.ogg` now decay to -82 dB with no DC tail (my measurement below).
    - The explosion is now 2.84 s long, so the emitter's teardown 3.3 s after the impact no longer cuts it.
    - Sync is within one frame (below).
  - Minor: the mix's true peak is -0.67 dBTP, above the -1.0 ceiling in the cue sheet. The sample peak is -1.0.
- **Technical, 13/15.**
  - Fixed:
    - `tests/luau/run.sh:40` now sets `fail=1` on analyzer findings.
    - The burning loop fades over 0.4 s (`FireballClient.client.luau:113-122`).
    - The impact gets a `Core` emitter, with tests for `emitGaps` (`test_fireballfx.luau:164-168`).
    - The radius is read from `make_fx.BALL_RADIUS` (`check_shared.py:398`).
    - The tests are meaningful and all pass.
  - Not fixed:
    - The game code has still never run in Studio.
    - The server still launches from the rest-pose `AuraMouth` marker (`FireballServer.server.luau:45-61`). This is now documented in `examples/dragon-fireball/README.md:84-88`, not fixed.
    - The Audio API is still unchecked. `tests/luau/api_props.luau` has no Audio classes, and `luau/SFXKit.luau:170-171` sets `AudioEmitter.DistanceAttenuationMode/Bounds` without a test.
  - New:
    - The fade's `task.delay` in the client host is not tracked by the cast's cleanup. It is harmless (`Stop` on an orphaned player), but untested.
    - `check_shared.py:248-253` now skips EmissionDirection for full-sphere emitters, on the claim that a sphere emits outward whatever the setting. That is plausible, but not verified in Studio. It also removed a known difference instead of fixing one.
- **Performance, 9/10.**
  - The work is still bounded and LOD-banded: one more burst particle, plus two short timers for the lobes.
  - The lights are still not scaled by LOD.
- **Reproducibility, 8/10.**
  - What is good:
    - One `make.sh` run produced the video: exit 0, the log says 22:04 for 158 frames (8.4 s per frame, as the README says).
    - `/tmp/lava6/out/lava_fireball.mp4` is byte-identical to the reviewed MP4.
    - The tests re-run byte-identically.
    - The README now lists which parts are render-only.
    - The round 1 review is saved.
    - The old stale docstrings are fixed (`scene.py:9-15`, `make_fx.py`, `FireballConfig.luau` Fire comment).
  - What loses points:
    - New stale counts in `benchmarks/lava-fireball/README.md:23-24`: "35 effects" (the run wrote 37, log line 50) and "generates the 5 sounds" (there are 6: `make_sfx.py:20`).
    - The clean check still counts quads, not visible coverage (round 1 fix 1, third bullet, not done).
    - Labels that the frames contradict (see the claims table).
- **Art direction, 3/5.**
  - The fire palette is consistent.
  - The rocks are flat, unlit, salmon-red polygons. They read as 2D cut-outs, not as cooling lava rock (scratch `rocks.png`).
  - The sky is still plain maroon.
  - The element identity, the lava skin, still exists only in the render. It is documented.

## Critical defects

None found. I checked each item on the rubric's list:

- **Client authority:** none. The server picks the targets and deals the damage.
- **Leaks:** none in the tests. Whole-cast tests, including untag mid-flight and late clients, pass. In the render, ImpactSmoke and ImpactEmbers are still fading at 158, as `make_fx.py:9-11` now says.
- **Runtime errors:** the render path exited 0. The game path was compiled, analysed and unit-tested only.
- **Assets:** Kenney CC0 sprites and self-made sheets and sounds.
- **Flashing:** the only large frame-to-frame jumps are the cuts on 31, 71-73 (the cut, plus the motion-blurred lunge) and 101.
- **Sync:** within one frame (see "Reproduced").
- **Silhouette:**
  - Frame 72 is a motion-blur smear in which the head silhouette is lost, but the horns and wings still identify the creature.
  - The launch (74) and impact (83) frames are readable.
  - Not critical, but it is the weakest peak.
- **Docs contradicted:** the mouth-smoke claim below is a mismatch on one effect. The effect was produced (faint on 96-100), and no test or number is false. I count it as minor, as round 1 did for the smoke column.

## Round 1 items, checked one by one

| Round 1 item | Status | Evidence |
|---|---|---|
| **Critical: ground cracks never visible, scorch gone at 89** | **Fixed** | `rbx_fx3d.py:584-611, 1370-1394` hold the fullest cell. Cracks show on frames 73-122 (scratch `dragon_sheet.png`). Scorch shows 89-146 and is gone by 154 (`scorch_sheet.png`). The phase table (`creatures-and-auras.md:76`) now says the close-up cannot see the cracks |
| Fix 1: make the clean check measure visible coverage | Not fixed | The clean check still counts quads. `lava_clean_checks.json` lists ScorchGround and ScorchFace as "showing" at 152, which is roughly true this time (faint on 150) |
| Fix 1: put the cracks where a camera sees them | Partly fixed (docs changed, not the shot) | Seen from 73 in the wide shot, not during the anticipation |
| Fix 2: value plan (orb vs launch vs impact) | Partly fixed | Frame 72: 1,266, frame 74: 844, frame 83: 2,063 pixels above luma 220. The impact is now brightest, but the charge is still brighter than the launch |
| Fix 2: hot core under the matte blast | Fixed | Frames 83-87 are hot. `ImpactCore` is in the spec, and `Core` is in `FireballConfig.luau:86-90` |
| Fix 2: no cut to the far shot mid-billow | Fixed | The impact shot runs to 100; the cut is on 101 |
| Fix 3: animate the release (snap and recoil) | Partly fixed | A recoil appears on 76-88 but is subtle; the lunge is still behind the 72→73 cut |
| Fix 4: rocks out of the core ("eyes") | Partly fixed | The rocks are red-hot from 85, not dark. Two red dots are still in the core on 86-88 |
| Fix 4: stagger and vary the blast lobes | Partly fixed | Emitted one frame apart. Stacked crescent edges still show on 86-90 |
| Fix 4: lighter smoke | Fixed in the impact shot; lost in the far shot after 101 | `FireballConfig.luau:114`; frames 95-100 vs 104-125 |
| Fix 4: shorter muzzle rings | Fixed | Visible 75-80, gone by 82 |
| Fix 4: fire exhale, louder; rock clatter | Fixed | `make_sfx.py:20, 34-37`; +3.6 dB on frame 99 in the MP4 |
| Fix 5: render/game gap documented | Fixed (documented) | `benchmarks/lava-fireball/README.md` (section "What the game example has"); `examples/dragon-fireball/README.md:3-7` |
| Fix 5: launch origin | Documented only | `examples/dragon-fireball/README.md:84-88`; server code unchanged |
| Tech: run.sh analyze never failed | Fixed | `tests/luau/run.sh:40` |
| Tech: burning loop hard stop | Fixed (client host) | `FireballClient.client.luau:113-122` |
| Tech: explosion tail cut at 3.3 s | Fixed (the sound is now 2.84 s) | `rbx_sfx.py check` output below |
| Tech: Audio API not in the API checks | Not fixed | `tests/luau/api_props.luau` (no Audio classes); `luau/SFXKit.luau:170-171` |
| SFX: explosion DC tail | Fixed | Bundled ogg RMS falls -8 → -82 dB, mean under 0.004 (below) |
| Smaller: stale `scene.py` / `make_fx.py` comments, empty `reviews/`, hard-coded radius, wrong README pointer | Fixed | `scene.py:9-15`; `reviews/round-1.md`; `check_shared.py:398`; README "Game config vs render" row |

## Top 5 fixes, most important first

1. **Make the launch the second-brightest moment and show it big enough.**
   - Either cut to the wide after the snap, or keep the launch in a medium shot, so the 70-74 lunge and flash are seen. Shots are in `benchmarks/lava-fireball/scene.py` (camera shots; cut at 73 in `beats.json`).
   - Cap ChargeOrb or MouthFlames further at 68-72 (`make_fx.py:85-90`). Frame 72's 1,266 px must fall below the launch's 844.
2. **Make the release read as an animation.**
   - The recoil from `--kicks` is too small to see at this framing. Make it larger and faster: a 2-3 frame snap on 74-76, then the settle.
   - Show the recovery as motion, not across the cut at 101 (`beats.json` recover 98; `scene.py` shot 4 start).
3. **Finish the blast cleanup.**
   - Vary the rotation, offset and size of the three ImpactBlast flipbooks more, or blend them into one sheet, so no crescent edges show on 86-90.
   - Keep rocks out of the core's screen area until about 89 (`make_fx.py` ImpactRocks `spawn_box` / `appear_frame`).
   - Shade the rocks: lit, or with a dark crust and a glowing edge, instead of a flat emissive fill.
4. **Keep the aftermath and mouth smoke readable in the last shot.** At present the smoke column and the mouth smoke vanish after 101, but the phase table promises "smoke from the mouth until 123" (`creatures-and-auras.md:82`).
   - Either frame the last shot so the head and smoke sit against the lava glow, or raise the smoke value or LightInfluence there.
   - Or correct the table and the contact-sheet label.
5. **Close the remaining docs and tech gaps.**
   - Fix the README "35 effects" and "5 sounds" (`benchmarks/lava-fireball/README.md:23-24`).
   - Make the clean check use visible coverage (alpha × cell) (`rbx_fx3d.py` clean-check code).
   - Add the Audio classes to `tests/luau/api_props.luau`.
   - Track the client fade timer in the cast cleanup (`FireballClient.client.luau:115-121`).
   - Move the server's launch origin to the mouth position at the launch pose (`FireballServer.server.luau:45-61`).

## What works and must be kept

- **The decal hold** (`rbx_fx3d.py` `fullest_cell`, `flip_to`): cracks and scorch now last and fade as planned.
- **The impact payoff on 83-100:** flash, hot core, billow, smoke ball, ground ring, scorch. It is the strongest stretch of the video.
- **Projectile timing solved from the beats:** flash on 74, ball at the pillar face on 83, 29.033 studs/s. The same numbers flow into the game and are tested.
- **Sound:** layered launch and explosion, seamless loop, new fire exhale and rock clatter, a decaying explosion tail, and sync within one frame in the final MP4.
- **The pipeline:** one `make.sh` from an empty folder, a data-driven effect spec, the bake's clean-check gate, and `hold_cuts`. The MP4 frames match the PNGs, and the fade-in hides frame 1's motion-blur smear (MP4 frame 1 is black, mean luma 0.0).
- **The server-authoritative game code,** with whole-cast virtual-clock tests and the drift check (754 compared, 0 drifted).
- **Honest results table:** it states that the charge close-up still out-shines the launch.

## Claims checked against the artifacts

| Claim (source) | What the files show | Verdict |
|---|---|---|
| 158 frames, 5.27 s, H.264 + AAC mono 44.1 kHz (README) | ffprobe: 158 frames, 5.2667 s, h264 768x432, aac 44100 Hz, 1 channel | holds |
| Brightest pixels: 72: 1,266; 74: 844; 83: 2,063; 84: 1,929 (README) | My PIL "L" count gives exactly these numbers | holds |
| Sync 0.0 ms on 74 and 83 in the final MP4 | `rbx_sfx.py sync` re-run gives 0.0 ms. An independent 1 ms envelope gives the launch at +5.7 ms and the impact jump at about +6-8 ms | holds (within one frame) |
| 6 of 6 sounds ok; mix -15.6 LUFS, TP -0.7 | Re-run `check`: identical | holds |
| Exhale lifts the mix about 2 dB on 98-102 | Per-frame RMS: 98 -14.1 → 99 -10.5 dB (+3.6) | holds |
| Rocks red-hot from 85, sink from 128, gone by 140 | Frames 85-134 red; gone on 140 | holds |
| Cracks fade out over 98-128; scorch fades over the last 12 frames | Cracks dim by 122, gone on 128. Scorch faint on 150, gone on 154 (fades over about 146-154, ending 4 frames early) | holds (roughly) |
| Smoke column "seen in the impact shot until 100" | Yes; nearly invisible after 101 | holds (honest) |
| "smoke from the mouth until 123" (`creatures-and-auras.md:82`); contact sheet "recovery, exhale smoke (frame 110)" | Faint wisp at the snout on 96-100. Nothing visible at the head on 102-122, even with the contrast boosted | **contradicted (minor)** |
| "release clip; recoil 74-88 (peak 76)" | Snout raised on 76-78, back by 86-88 | holds, subtle |
| "blast flipbook lobes on 83, 84 and 85" reading as one fireball | Staggered, but stacked crescent edges show on 86-90 | partly |
| "35 effects" / "generates the 5 sounds" (README:23-24) | The log wrote 37 effects; there are 6 sounds | **stale** |
| 15 of 33 ability effects in the game (both READMEs) | 37 minus 4 arena ambience effects = 33. The drift check pairs 12 emitters, 3 lights and `Core` | holds |
| Render 8.4 s per frame | Log: 22:04 for 158 frames = 8.4 s | holds |
| "754 numbers" (`examples/dragon-breath/README.md:80`); 59 unit tests | Re-run: 754 compared; 17+13+9+8+12 = 59 | holds |
| Clean checks pass at 152 and 158 | Log lines 97-98 and the report agree. Still a quad count, not visible pixels | holds, weak check |
| Video reviewed is the make.sh output | `cmp /tmp/lava6/out/lava_fireball.mp4 lava_fireball.mp4`: same | holds |

## Reproduced

```
$ LUAU_BIN=/tmp/luau tests/luau/run.sh > scratch/luau_rerun.txt; echo exit $?
exit 0
$ diff scratch/luau_rerun.txt logs/luau_tests.txt && echo IDENTICAL
IDENTICAL
AuraKit: 17 passed, 0 failed / BreathLogic: 13 / DragonBreathFX: 9 / FireballFX: 8 / ProjectileLogic: 12
compiled 17 files
analyze: clean (Roblox globals/types filtered: 458 lines)
shared numbers: 754 compared, 2 known differences, 0 drifted
all Luau checks passed

$ python3 scripts/rbx_sfx.py sync /tmp/lava6/sfx/cues.json /tmp/review/lava2/lava_fireball.mp4 --report scratch/sync.json
[sync] release          frame   74  error   +0.0 ms (+0.00 f) match 1.00  ok
[sync] impact           frame   83  error   +0.0 ms (+0.00 f) match 0.99  ok
# independent 1 ms RMS envelope of the MP4 audio: launch onset 2439 ms (expected 2433.3, +5.7 ms);
# impact level jumps -27 -> -15 dB about 6-8 ms after 2733.3 ms

$ python3 scripts/rbx_sfx.py check /tmp/lava6/sfx/*.wav
explosion.wav      2.84s peak -1.3 dBFS TP -1.0 -17.1 LUFS clip 0 ok
...
smoke_exhale.wav   1.08s peak -1.2 dBFS TP -1.0 -16.5 LUFS clip 0 ok
soundtrack.wav     5.27s peak -1.0 dBFS TP -0.7 -15.6 LUFS clip 0 ok

# luma > 220 pixel count per frame (PIL "L") from /tmp/lava6/frames
70: 461  71: 1120  72: 1266  73: 139  74: 844  75: 742  76: 450
83: 2063  84: 1929  85: 1392  86: 838  87: 706  88: 95

# bundled assets/sfx/generated/explosion.ogg, per 0.4 s: mean, RMS dB
0.0 -0.00387 -8.1 | 0.8 -0.00156 -23.0 | 1.6 0.00033 -37.7 | 2.4 0.00002 -49.0 | 2.8 -0.00001 -82.0   -> decays, no DC tail

# per-frame RMS of the MP4 audio around the exhale cue (frame 98)
96 -14.6  97 -13.2  98 -14.1  99 -10.5  100 -10.8  101 -11.1

# cuts found by mean absolute luma difference between frames: 31 (23.7), 71-73 (27.8-32.8), 101 (19.9)

$ cmp /tmp/lava6/out/lava_fireball.mp4 /tmp/review/lava2/lava_fireball.mp4 && echo same
same
```

Visual evidence, all in `/tmp/review/lava2/scratch/`:

- `dragon_sheet.png`: the cracks on 73-122 and the recovery cut.
- `recoil.png`: the recoil on 73-90.
- `blast.png`: the lobes and rocks on 83-90.
- `rocks.png`: the flat rocks and the dots in the core.
- `scorch_sheet.png`: the scorch and smoke on 89-158.
- `exhale.png` and `exhale_boost.png`: no mouth smoke after 101.
- `open.png`: the opening frames.
