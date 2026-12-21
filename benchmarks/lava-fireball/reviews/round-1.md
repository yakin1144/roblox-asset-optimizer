# Independent review, round 1 (lava fireball benchmark)

Reviewer: a new separate agent that did not build the work, given the
handoff in `templates/review-handoff.md` form: the video, every frame, the
contact sheet, the code, the test and QC logs, then the brief and the rubric.
It was not given the builder's opinion or list of changes. Saved verbatim
below.

Artifacts reviewed: `lava_fireball.mp4` (158 frames, 768x432, 30 fps),
rendered in one pass from an empty work folder.

---

# Review: Lava Dragon fireball benchmark (second effect type), round 1

**Verdict: FAIL.** The score is 63/100 and there is one critical defect. A pass needs 85 or more and no critical defects.

```
Scores: visual 11/20, animation 7/15, composition 7/15, sfx 8/10,
        technical 12/15, performance 9/10, reproducibility 6/10, art 3/5
Total: 63 / 100 -> normalised 63/100 (no category N/A)
Critical defects: 1 (docs claim effects the render does not show; see below)
```

## Why each score

- **Visual impact and originality, 11/20.**
  - What is good: the procedural lava-crack skin gives the creature a look of its own. The charge close-up (frames 43-72) is the best moment: inward streaks, a growing orb, and a body glow you can see rise (wing luma p95 goes from 57 on frame 31 to 146 on frame 72).
  - The peaks land in the wrong places:
    - The release on 74 is a small star, barely brighter than the orb on 73.
    - The impact is hot for only three frames (83-85). After that it is a matte orange puff (the flipbook has LightEmission 0 and Brightness 1).
    - The closing shot runs 64 frames (95-158) as a static wide. The blast is small in it and the smoke cannot be seen.
  - On 84-87 the blast still reads as 2-3 overlapping discs. On 85-88, two dark rocks in front of its bright core make a face.
  - Most of the effect sprites are stock.
- **Animation, 7/15.**
  - The anticipation reads through the 0.5x charge clip and the glow ramp. But inside the anticipation window (31-41) the head barely moves in the close-up.
  - The release lunge happens on 70-72. Motion blur smears it, and the cut at 72→73 hides it.
  - In the wide shot the dragon then holds one crouch from 73 to 97. Compare frames 73, 77, 83 and 94: there is no snap when the ball leaves, no recoil, and no follow-through during the flight or the impact. The release clip is a held beam-breath pose being reused for a projectile.
  - The recovery is an 8-frame blend into the upright idle (99-106) with no pop. No foot sliding or limbs through the body are visible at this resolution.
- **VFX composition, 15 points: 7.**
  - Each beat does have a sharp layer and a soft layer.
  - The value plan is inverted. Frame 72 has 4,619 pixels above luma 220. The impact frame (83) has 542 and the launch frame (74) has 65. This breaks the toolkit's own checklist item "Brightest values only at the release, impact and burst" (`references/creatures-and-auras.md:199`).
  - Some effects never show and some pop off:
    - The ground cracks are never visible.
    - The ground scorch shows only on 84-88 and is gone on 89, although it is designed to last until 158.
    - The muzzle rings hang around the snout as hoops from 76 to 85.
    - The dark smoke disappears against the dark sky in shot 4, so the dissipation reads as the blast vanishing by about frame 102.
  - At the charge peak (68-72) the orb covers the snout, and frame 72 is a smear. The creature is still identifiable from the horns and wings, so this is not a critical silhouette loss, but the head's silhouette is gone.
- **SFX, 8/10.**
  - What is good:
    - The launch is layered (thump, burst, roar, crackle).
    - The explosion is layered (rumble, blast, sub, crackle, plus room).
    - Sharp cues land on their frames.
    - The loops are seamless (seam 0.04x).
    - The mix is -16.3 LUFS with a true peak of -0.84 dBTP and no clipping.
    - The riser drops about 24 dB over frames 70-73, which gives the launch room.
  - What loses points:
    - The exhale on frame 98 uses the frost preset ("soft icy exhale") on a fire dragon. It is also buried under the explosion tail: the mix holds -14 to -16 dB around frame 98 and I found no onset there.
    - Twelve rocks fly and land in silence.
    - `explosion.wav` (seed 7), and the bundled `assets/sfx/generated/explosion.ogg` that the game uses, end in about 1.6 s of constant DC (+0.0057 and +0.0113) instead of a decaying tail. The QC averages DC over the whole file (-0.00028), so it cannot see this.
- **Technical correctness, 12/15.**
  - What is good:
    - The server finds the caster from `OwnerUserId` and clamps the aim (NaN, wrong types, 30°).
    - It flies the ball itself with one `Spherecast` per Heartbeat and an exact landing time (distance / speed).
    - It picks blast targets itself with a line-of-sight check and calls `TakeDamage` on the server.
    - Clients run on `GetServerTimeNow`.
    - Whole-cast tests leave zero instances, connections and timers, including untag mid-flight, a late client and LOD.
  - What loses points:
    - The game code has never been run in Studio (the README says so).
    - The server launches from the rest-pose `AuraMouth` marker (`FireballServer.server.luau:45-61, 163-168`; README step 2), while the client's orb follows the animated head. The ball can therefore start away from the orb, and the flight distance can differ from the render. This is unverified.
    - The sound path is never checked against the API: `tests/luau/api_props.luau` has no Audio classes, and `luau/SFXKit.luau:168-172` sets `AudioEmitter.DistanceAttenuationMode/Bounds`.
    - `tests/luau/run.sh:37-42` prints luau-analyze findings but never sets `fail=1`, so analyzer errors would not fail the run.
    - The burning loop is hard-stopped with no fade (`FireballFX.luau:380-385` → `FireballClient.client.luau:113-118`).
    - The 4.6 s explosion sound's emitter is destroyed with its part 3.3 s after the impact (`FireballFX.luau:387`), which cuts the tail.
- **Performance, 9/10.**
  - Everything is bounded: about 66 burst particles, about 100 live from continuous emitters, and 3 point lights with shadows off per cast.
  - LOD uses 4 bands with a rate for each band. The far band gets half the bursts, nothing new starts out of range, and a safety-net cleanup catches the rest. Cleanup is tested.
  - Minor: the lights are not scaled by LOD.
- **Reproducibility and docs, 6/10.**
  - What is good: one `make.sh` does the whole build. The effect spec regenerates byte for byte. QC, sync and the tests re-run to identical output.
  - What loses points:
    - Docs claim effects the frames do not show (the critical defect).
    - Several docs are stale (see "Smaller issues").
    - Limits are not documented: the lava skin exists only in the render, and the game ships a subset of the effects.
    - `tests/shared/check_shared.py` and three READMEs were edited after the commit (10:22:51) and after the render started, and are still uncommitted.
- **Art direction, 3/5.**
  - The fire palette is consistent across every beat, and the fire sprites are kept below white under AgX.
  - Off-style pieces: the flat red low-poly rocks, the plain maroon sky, and the frost exhale.
  - The element identity, the lava skin, does not carry over to the game.

## Critical defects

**1. The docs claim results the render does not show.** This is the rubric's "a claim in the docs or report that the artifacts contradict".

`references/creatures-and-auras.md:73` lists "ground cracks from 37" in the anticipation. Line 80 says "cracks gone by 128 … scorch fades over the last 12 frames".

- **The GroundCracks decal never appears in any frame.**
  - On 37-72 it lies on the ground under the head, below the bottom edge of shot 2. That camera is 2.9 studs up with a 40 mm lens, looking level (`scene.py:342`). The frame's lower edge meets the ground about 11 studs out, and the decal sits about 1-8 studs out.
  - From frame 73 the decal is blank. `make_fx.py:94-98` plays the crack sheet once over `flip_frames [37, 73]`. `rbx_fx3d.py:1355-1359` then holds the sheet's last cell, and the last cell of `cracks_grid8x8.png` is fully transparent.
- **The ground scorch (`ScorchGround`, same sheet, `flip_frames [83, 89]`, `make_fx.py:188-192`) shows only on 84-88 and is gone from 89.** `logs/lava_clean_checks.json` still lists it as showing at 152, because the clean check counts quads, not visible pixels.

This is a flipbook-hold bug, not fabrication. It still blocks acceptance until the decals render, or the phase table is corrected, and the result is re-checked on stills.

**Checked and not found:**
- Client authority: none; the server decides targets and damage.
- Leaks: none in the tests. In the render, ImpactSmoke and ImpactEmbers are still showing at 158, but they are finite and fading.
- Runtime errors: the render path ran with exit 0. The game path was compiled, analysed and unit-tested only.
- Assets: Kenney CC0 sprites and self-generated sheets.
- Flashing: the largest frame-to-frame luma jumps are the camera cuts.
- Sound sync: within 3 ms.
- Silhouette: degraded at 68-72 but still readable.

## Top 5 fixes, most important first

1. **Make the documented effects render; this clears the critical defect.**
   - Fix the decal flipbook hold in `rbx_fx3d.py:1355-1359`: hold the sheet's peak cell after `flip_frames` and fade with `alpha_keys`, or use a static crack texture.
   - Put the ground cracks where a camera actually sees them (shot 2 cannot see that ground).
   - Make the clean check measure visible coverage (alpha × cell), not quads.
   - Re-check the phase table rows at `creatures-and-auras.md:73-80` against stills.
2. **Fix the value plan and give the payoff a proper framing.**
   - Cap the end of the ChargeOrb (`make_fx.py:84-87`: size up to 1.25, brightness 1.8, ZOffset 0.5 in front of the snout) and move it off the face.
   - Make MuzzleFlash (`make_fx.py:104-106`) and ImpactFlash (`make_fx.py:149-151`) clearly the brightest moments.
   - Add a hot core layer to the matte ImpactBlast (`make_fx.py:154-157`).
   - Do not cut away to the farther shot 4 mid-billow on frame 95 (`scene.py:337-348`). Use a closer impact framing or a punch-in.
3. **Animate the release.**
   - Add a snap on 73-74 and a recoil and settle over about 8 frames, as additive head and neck keys at the sequence step (the clips in `beats.json`, `rbx_creature.py sequence`), or use a proper projectile release clip.
   - Stop hiding the lunge behind the 72→73 cut: cut after the snap, or show it in the wide.
4. **Clean up the impact.**
   - Keep the rocks out of the blast core for the first frames, so they stop forming "eyes" on 85-88 (`make_fx.py:180-184`: `spawn_box`, `blast_up`, `appear_frame`).
   - Stagger the births and vary the size and rotation of the three ImpactBlast sprites (2-3 discs on 84-87).
   - Lift the smoke's value or light it from the fire (ImpactSmoke `#4a3c36`→`#2a2422`, LightInfluence 0.5).
   - Shorten the muzzle rings (`make_fx.py:111-114`, 0.3 s).
   - Give the exhale a fire preset and level it above the explosion tail, and add debris clatter (`make_sfx.py:23-35`).
5. **Close the render/game gap, or document it.**
   - FireballFX makes 14 of the render's 31 ability effects.
   - The game has no muzzle flash, burst, rings or smoke; no ball sparks or streak; no rings, rocks or scorch; no lingering fire or mouth smoke; and no body glow.
   - Embers and the burning loop stop after 1.0 s instead of the render's 2 s.
   - The lava skin is a Blender-only procedural material (`scene.py` `dragon_material`) on a rig with vertex colours only. Bake the veins to a texture with an emissive mask and key EmissiveStrength from FireballFX, as `creatures-and-auras.md:40-45` prescribes. Otherwise, say in both READMEs which parts are render-only.
   - "the same phases as the render" (`examples/dragon-fireball/README.md:3-4`) needs that qualifier.
   - Also decide where the launch origin comes from (the rest-pose marker or the animated mouth).

## What works and must be kept

- **Projectile timing solved from the beats.** In the frames, the flash is on 74 and the ball's front touches the pillar face on 83 (one ball short on 82). The same numbers flow into the game and are tested: windup 43/30, speed 29.03, radius 0.6.
- **Sound sync.** The launch and the impact are within 1-3 ms of their frames in the final MP4. The SFX are layered, the loops are seamless, and the loudness is controlled.
- **The pipeline.** Data drives everything: the effect spec is generated from the beats and the sockets and regenerates byte for byte. One `make.sh` does the whole build. `hold_cuts` leaves no ghosts at frames 31, 73 or 95. MP4 frame N matches `f_N.png`, and the fades are correct.
- **The bake's clean-check gate.** It caught the ImpactLight case. The rocks sink out (gone by 140).
- **The charge build.** The streaks, the orb and the body glow ramp.
- **The server-authoritative game code** with the host-injected FX module, whole-cast virtual-clock tests, and the drift check (726 comparisons, 0 drifted).

## Claims checked against the artifacts

| Claim (source) | What the files show | Verdict |
|---|---|---|
| 158 frames, 5.27 s, H.264 + AAC mono 44.1 kHz, 768x432 (README, handoff) | ffprobe: 158 frames, 5.266667 s, h264 768x432, aac 44100 Hz, 1 channel | holds |
| SFX 5/5 ok, seam 0.04x, RMS ratio 1.85; mix -16.3 LUFS, TP -0.8 (README) | Re-run identical; `sync_mix.json` gives TP -0.84 | holds |
| Sync 0.0 ms on 74 and 83 in the final MP4 | Re-run gives 0.0 ms; an independent envelope gives +1.1 and +2.4 ms; the visual events are on 74 and 83 | holds |
| 29.033 studs/s, frames 74-83; render 8.7 s per frame on 4 cores | Log line; 22:47 / 158 = 8.65 s; `nproc` is 4 and the ice render was running alongside | holds |
| Clean checks pass at 152 and 158 | The report is ok, but both checks use the same 11-prefix allow list and count blank quads as showing | holds, weak check |
| Rocks sink from 128 and are gone by 150 | Sinking on 128-134, gone by 140 | holds |
| Ground cracks 37-128; scorch fades over the last 12 frames (`creatures-and-auras.md:73, :80`) | Cracks never visible; ground scorch gone at 89 | **contradicted (critical)** |
| "smoke column" during dissipation (`:78`) | Not visible against the sky after about frame 102 | not shown |
| Pass 8: blast reads as "one fireball with lobes"; rocks no longer "black holes" (`README:87`) | Two to three discs on 84-87; dark rocks form "eyes" on 85-88 | partly |
| Contact sheet: "anticipation: suction (frame 35)"; "lingering fire ends (frame 140)" | Frame 35 shows 2-3 motes (the suction reads from about 43); the bake report shows LingeringFire still showing at 152 | labels off |
| "1 known difference (impact sparks), see `../dragon/README.md`" (`README:69`) | 0 drifted and 1 fireball known difference are correct, but the dragon README does not mention it | wrong pointer |
| "every effect that starts also ends before the last frame" (`make_fx.py:10`) | ImpactSmoke and ImpactEmbers still showing at 158 | contradicted (minor) |
| Rendered "into an empty work folder" (handoff) | The failed run used `/tmp/lava4` 20 s earlier. Every file carries the second run's timestamps, and `make_fx.py` changed at 10:17:46, between the runs | consistent, not provable |
| `luau_tests.txt` | Byte-identical to my re-run on the current (uncommitted) tree | holds |

## Smaller issues (not in the top 5)

- **Stale docs.**
  - `scene.py:9-12` says the veins come from the `Color.001` red mask. The README and `dragon_material()` say that channel is the wing membrane and the veins are Voronoi.
  - `make_fx.py:153` says "2-stud sphere", but the code uses 0.8 (line 155).
  - `README:93-95` says reviews are "saved verbatim in reviews/", but the folder is empty.
- **Dead config.** `make_fx.py:159` sets an EmissionDirection on ImpactFire that the renderer ignores for a Sphere (`rbx_fx3d.py:730`). The comment `FireballConfig.luau:92` ("thrown back off the target") describes something neither side does.
- **Hard-coded radius.** `check_shared.py:391` hard-codes 0.6 instead of reading `make_fx.BALL_RADIUS`.

## Reproduced

```
$ LUAU_BIN=/tmp/luau tests/luau/run.sh   (exit 0; diff with logs/luau_tests.txt: identical)
ProjectileLogic: 12 passed, 0 failed
compiled 17 files
analyze: clean (Roblox globals/types filtered: 456 lines)
shared numbers: 726 compared, 2 known differences, 0 drifted
all Luau checks passed

$ python3 scripts/rbx_sfx.py sync /tmp/lava4/sfx/cues.json /tmp/review/lava1/lava_fireball.mp4 --report /tmp/review/lava1/scratch/sync_recheck.json
[sync] release          frame   74  error   +0.0 ms (+0.00 f) match 1.00  ok
[sync] impact           frame   83  error   +0.0 ms (+0.00 f) match 0.99  ok
# independent RMS-envelope onset on the MP4 audio: launch 2.4345 s (+1.1 ms), impact 2.7358 s (+2.4 ms)

$ python3 benchmarks/lava-fireball/make_fx.py --sockets /tmp/lava4/sockets.json --out /tmp/review/lava1/scratch/fx_regen.json && cmp ... /tmp/lava4/fx_lava.json
wrote ...: 35 effects, fireball 29.033 studs/s, frames 74-83   -> byte-identical

# value plan (luma > 220 pixel count per frame, from the PNGs)
frame 72: 4619   frame 74: 65   frame 83: 542   frame 86: 3

# cracks_grid8x8.png alpha per cell (thousands), last row:
[135, 105, 76, 51, 30, 13, 2, 0]   -> last cell empty; the decal is blank once its flip window ends
# crop /tmp/review/lava1/scratch/scorch_84_93.png: ground scorch present on 84-88, gone on 89

# explosion.wav tail: mean +0.00571 (constant, -44.9 dBFS) on every window from 2.9 s to 4.4 s
```

Visual evidence, all in `/tmp/review/lava1/scratch/`:
- `sheet_70_85.png` and `sheet_84_99.png`: tile sheets of the release and impact.
- `zoom_impact_83_90.png`: the blast "face" and the overlapping discs.
- `dragon_pose_73_94.png`: the frozen release pose.
- `charge_36_66.png`: no ground cracks during the charge.
- `scorch_84_93.png`: the ground scorch disappearing at 89.
- `rocks_104_158.png`: the rocks sinking out.
- `pillarface.png`: the pillar face over the aftermath.
