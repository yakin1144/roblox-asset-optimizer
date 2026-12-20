# Animation craft - what makes motion look "pro"

Read this before generating or polishing any animation. The scripts give a
solid starting point; these rules are what separate "AI animation" from the
animated shows and top games people actually watch.

## The workflow pros use: blocking -> splining -> polish

1. **Blocking (stepped / Constant interpolation).** Key only the story poses:
   key poses, extremes, breakdowns. Judge the timing with no in-betweens.
   If it reads in stepped mode, it'll read when smooth. If it doesn't, no
   amount of polish will save it.
2. **Splining.** Switch to Bezier (auto-clamped). Fix the floaty mush that appears:
   add holds, sharpen fast moves, flatten tangents on the extremes.
3. **Polish.** Overlap, arcs, settle, micro-motion (blinks, finger curls,
   breathing), contact fixes (no foot sliding, no hands drifting on props).

In Blender: Graph Editor (`Shift+F6`), `T` = interpolation, `V` = handle type,
`Shift+E` = extrapolation (make cyclic). Use **Motion Paths**
(Bone Properties > Motion Paths) to check arcs on hands, head and feet.

## The principles that matter most for Roblox

| Principle | What to do | Common AI-animation mistake |
|---|---|---|
| **Timing** | Fast = few frames, heavy = more frames. Hits happen in 2-4 frames | Every move takes the same time |
| **Spacing / ease** | Slow out of a pose, fast through the middle, slow into the next | Linear motion, robotic |
| **Anticipation** | Move opposite first: crouch before jump, wind-up before swing (6-10f) | Action starts from nowhere |
| **Follow-through & overlap** | Children lag parents: upper arm, then forearm, then hand, 1-3 frames each | The whole limb moves as one block |
| **Arcs** | Hands, heads and feet travel in arcs, never straight lines | Straight-line interpolation |
| **Weight** | Body is lowest right after contact; heavy things settle slowly | Floaty landings, no impact |
| **Hold / hit-stop** | Freeze 2-4 frames on impact to sell power | Swing passes through with no impact |
| **Exaggeration** | Push poses 20-30% further than "real". Roblox rigs are blocky, so subtle reads as nothing | Timid poses |
| **Silhouette** | Every key pose should read as a black shape. Arms off the body, clear line of action | Arms glued to torso |
| **Asymmetry** | Never mirror both arms or both legs exactly; offset timing by 1-2f | Twinning |

## Measured: what 636 professional Roblox animations actually do

Measured with `rbx_keyframes.py analyze` across commercial combat, magic,
weapon-locomotion, emote and idle packs (R15 + R6). Clips were resampled at
30 fps. The figures are median (p25-p75). `rbx_animate.py benchmark` scores
any clip against these ranges (data in `pro-benchmarks.json`).

| Category | n | Length s | Anticipation f | Strike f | Recovery f | Snap | Root bob studs |
|---|---|---|---|---|---|---|---|
| attack | 140 | 1 (0.67-2.1) | 12 (5-21) | 4 (2-6) | 11 (7-30) | 2.92 (2.29-4.03) | 0.46 (0.26-0.82) |
| cast | 155 | 1.45 (0.75-2.33) | 15 (4-30) | 4 (3-6) | 17 (5-29) | 2.96 (2.18-4.36) | 0.42 (0.13-0.83) |
| hit-react | 15 | 0.5 (0.37-1.83) | 0 (0-6) | 5.5 (2-7) | 11 (3-13) | 2.94 (1.52-4.33) | 0.2 (0-0.81) |
| jump (takeoff) | 9 | 0.28 (0.28-0.45) | 0 (0-4) | 3 (2-5) | 6.5 (6-16) | 2.39 (2.12-3.16) | 0.3 (0.05-0.72) |
| run | 49 | 0.58 (0.5-0.85) | - | 4.5 (3-7) | - | 1.85 (1.58-3.13) | 0.29 (0.16-0.6) |
| walk* | 34 | 0.52 (0.5-0.96) | - | 7.5 (5-11) | - | 1.65 (1.5-1.94) | 0.11 (0-0.18) |
| idle | 84 | 3.56 (1.5-5.13) | - | - | - | 1.72 (1.39-3.06) | 0.12 (0-0.37) |
| emote | 9 | 2.68 (1.15-2.75) | 13 (2-25) | 9 (6-25) | 43 (24-53) | 4.49 (3.67-4.58) | 0.26 (0-0.6) |

- **Strike** = frames moving at 50% or more of peak speed. **Snap** = peak speed / average
  speed: how much faster the key moment is than the rest. Combat sits near 3x,
  loops near 1.7x.
- *Most "walk" clips here are strafes and weapon walks (about 0.5 s). Plain
  walk cycles in the same packs are about 1.0 s.
- What this tells you:
  - **Attacks spend about 40% of their time on anticipation**, about 13% striking and about 37% recovering.
  - **Hit reactions have zero anticipation**; they snap in.
  - **In-game jumps are short takeoff clips (about 9f).** Roblox's Humanoid
    switches to separate Fall and Land clips, so don't make one long jump for
    gameplay (`generate` makes JumpStart, Fall and Land; the long `Jump` is for cutscenes).
  - **Runs loop in 15-17 frames.** Slower reads as jogging.
  - **Exaggeration is real:** arm joints in attacks reach about 150 deg (p75 about 178 deg).
  - **Pros bake their curves:** combat packs carry about 60 keys/s (every frame at
    60 fps), so the spacing lives in the curve, not in Roblox easing styles.
    Export fast combat with the scene at 60 fps for the smoothest strikes.

## Timing cheat sheet (30 fps; double for 60 fps)

| Action | Frames | Notes |
|---|---|---|
| Walk cycle | 28-36 | Contact > down > passing > up, x2. Down is lowest |
| Jog | 22-26 | |
| Run / sprint | 15-17 | Flight phase, both feet off; lean 10-20 deg |
| Idle loop | 90-180 | Breathing 2-4 s; layer slower sway on top |
| Jump (cutscene, in place) | 30-45 | Anticipation 6-8, air 15-20, land squash 3-5, recover 8+ |
| Jump takeoff (in game) | 8-10 | Quick dip and extend; Fall loop and a 10-14f Land follow |
| Light attack | 15-24 | Wind-up 5-8, strike 2-4, recover 7-11 |
| Standard attack | 25-35 | Wind-up 12, strike 3-4, hold 2, recover 11 (pro median) |
| Heavy attack | 30-50 | Wind-up 10-15, strike 3, hit-stop 3-4, long recover |
| Hit reaction | 12-18 | No anticipation, snap in 2-3 frames, recover about 11 |
| Emote / dance | beat-synced | 30 fps at 120 BPM = 15 frames per beat |
| Camera cut length | 2-6 s | Action scenes 1-2 s; dialogue 3-6 s |

## Combat feel (the "juice")

- **Anticipation > Strike > Hold > Recovery.** The strike is the shortest part.
- Strike keys **Linear** or very sharp Bezier; everything else eases.
- **Smear**: in the 1-2 strike frames, overextend the arm (it reads as speed).
- In game, pair with: `KeyframeMarker` "Hit" for the damage frame, a 2-4 frame
  hit-stop (freeze both characters' AnimationTracks with `AdjustSpeed(0)`),
  camera shake, a particle burst and a sound. The animation alone is only half.
  `luau/VFXKit.luau` (`VFXKit.hit`) does the hit-stop, flash, shake and VFX in
  one call; `references/vfx.md` section 5 and `references/sfx.md` have the rest.
- Recovery is where combos chain. Mark a "ComboWindow" event there.

## Walk/run polish checklist

- [ ] No foot sliding: planted foot stays in place in world space (IK feet)
- [ ] Hips lowest one or two frames after contact, highest at passing
- [ ] Hips rotate toward the forward leg; chest counter-rotates
- [ ] Arms oppose legs; forearm and hand lag 2-3 frames
- [ ] Head stays fairly level (counter-animates the bob)
- [ ] Toes peel off; heel strikes with toes up
- [ ] Seamless loop: first and last frames identical (`polish --cycle`)

## Cinematic / show language

**Shot types** (`rbx_cinematic.py shot --type ...`):
- **Wide/establishing** opens a scene: where are we?
- **Medium** for dialogue and action.
- **Close / extreme-close** for emotion and reveals. Roblox faces are simple,
  so sell emotion with head tilts, body posture and timing.
- **Low-hero** makes a character powerful; high angle makes them weak.
- **Over-shoulder** for conversations.
- **Orbit / dolly-in** for dramatic moments. Use sparingly.

**Rules:**
- **180 degree rule**: in a two-character scene, keep the camera on one side
  of the line between them, or the audience loses who's facing whom.
- **Cut on action**: cut mid-movement (a punch, a turn). Cuts hide inside motion.
- **Vary shot size** between cuts (wide > close, not medium > medium).
- **Lead room**: leave space in front of where a character looks or moves.
- **Lens**: 18-24 mm for action and energy, 35-50 mm natural, 85 mm+ for
  close-ups and compression.
- **Motion blur on** (180 deg shutter = 0.5) and **slight handheld shake** in action.
- **Depth of field** to separate the subject; f/2.8 close-ups, f/4-5.6 mediums.

**Acting for blocky characters:**
- Lead with the head and eyes, then the body follows 2-4 frames later.
- **Moving holds**: never freeze completely, keep 1-2% drift.
- Strong **line of action**: a C or S curve through the spine on key poses.
- Pause before important lines: stillness then motion is what holds attention.
- Lip-sync on blocky heads: animate the jaw on vowels only; open on the
  accent syllables, close on M/B/P.

**Vertical (Shorts/TikTok):** subject in the upper-middle third (captions go
lower), tighter framing, cut every 1-2 s, hook in the first 1 s.

## Lighting for Roblox-style renders

- **3-point**: warm key at 45 deg, soft cool fill (about 1/4 of key), strong rim
  from behind for the silhouette. `rbx_cinematic.py setup` builds this.
- AgX "Punchy" colour; saturated sky world; slight bloom in post.
- Plastic look: roughness about 0.4, little clearcoat. Avoid pure-matte (looks
  like clay) and pure-gloss (looks wet).
