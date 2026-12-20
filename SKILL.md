---
name: roblox-asset-optimizer
description: All-round Roblox creation toolkit (Blender + Luau). 3D models (optimize under 20k tris, bake, PBR quality upgrades), R15 rigs and pro animations, retarget Mixamo/CC0 mocap, VFX (particles, flipbooks, beams, trails, mesh VFX, hit juice), SFX (synthesised sounds, Audio API mixer), character movement (sprint, dash, double/wall jump, slide, Character Controller Library), cutscenes and Roblox-style videos. Use for any Roblox model, animation, VFX, SFX, movement, rig, cutscene or .rbxm work.
---

# Roblox Creation Toolkit

Source and full toolkit: https://github.com/yakin1144/roblox-asset-optimizer
(`scripts/`, `luau/`, `references/`, `assets/` live there; clone it to use them).

Pick the row that matches the request, read the reference, run the tool:

| Job | Tool | Read first |
|---|---|---|
| Make a model Roblox-ready | `scripts/roblox_optimize.py` | "Assets" below |
| Make a model look better | `roblox_optimize.py --bake full` + checklist | `references/modelling-quality.md` |
| Character animation | `scripts/rbx_animate.py` | `references/animation-craft.md`, `references/ingame-animation.md` |
| Use free mocap (Mixamo, CC0 packs) | `scripts/rbx_retarget.py` | `references/movement.md` |
| Read / import .rbxm animations | `scripts/rbx_keyframes.py` | `references/ingame-animation.md` |
| VFX: flipbooks, particles, beams, trails | `scripts/rbx_vfx.py`, `luau/VFXKit.luau`, `scripts/PlayLoop.luau` | `references/vfx.md` |
| SFX: make, mix, play sounds | `scripts/rbx_sfx.py`, `luau/SFXKit.luau` | `references/sfx.md` |
| Movement: sprint, dash, jumps, slide | `luau/MovementKit.luau`, `luau/ProceduralAnim.luau` | `references/movement.md` |
| In-game cutscene | `scripts/rbx_cutscene.py` | `references/cutscenes-and-cinematics.md` |
| Rendered video / show | `scripts/rbx_cinematic.py` | `references/cutscenes-and-cinematics.md` |
| Find tutorials, tools, free assets | - | `references/resources.md`, `assets/CREDITS.md` |
| Faster interactive Blender + QA (if installed) | Baku (`ba`) | `references/baku.md` |

Blender scripts run headless with Blender 4.2 LTS+ (tested on 5.3):
`blender -b -P <script> -- <args>` (Windows: full path to `blender.exe`). `rbx_vfx.py` and `rbx_sfx.py` are plain
Python 3 (numpy + Pillow), no Blender. Luau modules go in ReplicatedStorage.

## Golden rules for "pro" Roblox work
1. **Layer it.** Effects = anticipation, impact, body, dissipation. Sounds =
   transient, body, tail. Hits = animation + VFX + SFX + hit-stop + shake.
2. **Time it.** Fast in, slow out. Impact on a marker frame. Use the measured
   timing tables in `animation-craft.md` and `vfx.md`.
3. **Client-side cosmetics.** Server decides what happened; every client plays
   VFX/SFX locally (`FireAllClients`). Never spawn VFX on the server.
4. **Show, then deliver.** Render a preview (GIF, contact sheet, MP4) and look
   at it before reporting.
5. **Licences.** Only bundle CC0 or self-generated assets. Link everything
   else. Purchased packs never go into deliverables or this skill.

## VFX

```bash
python rbx_vfx.py list                                 # 10 effects + settings
python rbx_vfx.py make slash --out slash.png --preview # 1024 8x8 flipbook + .json + .gif
python rbx_vfx.py make explosion --colored --out boom.png
python rbx_vfx.py pack "renders/fx_####.png" --out fx.png  # Blender/EmberGen frames -> sheet
python rbx_vfx.py luau boom.png --asset-id 123          # ParticleEmitter Luau
```
Ready sheets + `VFXPresets.luau`: `assets/vfx/generated/`; 80 CC0 sprites:
`assets/vfx/kenney-particle-pack/`.

Flipbook essentials: `FlipbookLayout` Grid2x2/4x4/8x8 or Custom; sheet an exact
multiple of the grid; `OneShot` = whole sheet once over `Lifetime` (bursts),
`Loop` uses `FlipbookFramerate` (max 30); `LightEmission 1` for glow, 0 for
smoke; `LightInfluence 0`; one-shot = `Rate 0` + `emitter:Clear(); emitter:Emit(1)`.

`VFXKit`: `spawn(template, cframe)` (emits by `EmitCount`/`EmitDelay`/`EmitDuration`
attributes, auto-cleans), `shake`, `hitstop`, `impactFrame`, `flash`, `fovKick`,
`shockwaveRing`, `hit` (the whole juice stack).

### Free Roblox VFX Pack (ParticleFX Studio), if the user has it
24 flipbooks from https://particlefx.studio/roblox/free-vfx-pack; ask for the
PNG or its asset ID (not stored here). Part (Anchored, CanCollide off,
Transparency 1) > Attachment > ParticleEmitter `Flipbook`: FlipbookMode
OneShot, Rate 0, Speed 0, Rotation 0, Size 6, LightInfluence 0, LockedToPart,
FlipbookBlendFrames true, both Lifetime values equal. Upload: View > Asset
Manager > Import, right-click > Copy Asset ID. Play it with `scripts/PlayLoop.luau`
(a Script in the Part, RunContext = Client): one particle per cycle; for a
one-shot call `emitter:Clear()` and `emitter:Emit(1)` once when it should play.

| Effect | Layout | Lifetime | LightEmission |
|---|---|---|---|
| Anime Impact Frame | 8x8 | 1 | 0 |
| Counter Hit Flash | 8x8 | 1 | 1 |
| Ground Slam Crater | 8x8 | 1.5 | 0 |
| Katana Combo | 4x4 | 0.6 | 1 |
| Blazing Combo | 8x8 | 1 | 1 |
| Frost Edge | 8x8 | 1.3 | 0 |
| Lightning Charge Aura | 8x8 | 1.6 | 0 |
| Energy Aura | 8x8 | 2 | 0 |
| Regeneration | 8x8 | 2.4 | 1 |
| Rolling Fireball Explosion | 8x8 | 2.4 | 0 |
| Plasma Detonation | 8x8 | 1.25 | 1 |
| Comic Kaboom | 8x8 | 1.4 | 0 |
| Rebirth Burst | 8x8 | 2 | 1 |
| Pet Egg Hatch | 8x8 | 2.4 | 0 |
| Gem Shower | 8x8 | 2 | 0 |
| Tower Upgrade | 8x8 | 1.6 | 1 |
| Enemy Defeat Coin Drop | 8x8 | 1.3 | 0 |
| Frost Nova | 8x8 | 1.6 | 1 |
| Win Pad | 8x8 | 2 | 0 |
| Checkpoint Activated (BlendFrames false) | 8x8 | 2 | 0 |
| Speed Boost Pad | 8x8 | 0.8 | 1 |
| Achievement Unlocked | 8x8 | 2.8 | 0 |
| Quest Complete | 8x8 | 2.4 | 0 |
| Cooldown Ready | 8x8 | 2.2 | 1 |

Files are named `<effect-name>-roblox-8x8.png` (Katana: `-4x4`). Free in any
game incl. Robux-earning; don't resell/reupload the pack. Comic Kaboom needs
credit in any game that uses it: sprites from *Free VFX Asset Pack* by CodeManu,
CC BY 4.0 (https://codemanu.itch.io/vfx-free-pack), cropped, repacked and
rendered into flipbooks. More effects and every emitter property:
https://particlefx.studio/roblox, https://particlefx.studio/engines/roblox.

## SFX

```bash
python rbx_sfx.py list                                   # 21 presets
python rbx_sfx.py make hit --variants 4 --out hit.ogg    # pitch-varied set
python rbx_sfx.py layer swing.wav hit.wav@0.18 --out combo.wav
```
Generated sounds are CC0 (`assets/sfx/generated/`). Upload: mp3/ogg/wav/flac,
< 20 MB, < 7 min, <= 48 kHz. Play with the **Audio API** (`AudioPlayer.Asset`,
`AudioEmitter`, `Wire`), not `Sound`. `SFXKit` (set `SoundService.ListenerLocation
= None` first): `init`, `play2D`, `playAt(id, part, {pitchJitter})`, `music`
(crossfade, ducks under Voice), `setVolume(bus)`, `insertEffect`, `footstep`.

## Movement

`MovementKit.start(character, cfg)` from StarterCharacterScripts: sprint (FOV),
dash, double jump, wall jump, slide, coyote time, jump buffer, camera tilt;
callbacks `onDash/onJump/onSlide/onLand` for VFX/SFX. New projects can use the
**Character Controller Library** (custom abilities: `AbilityDefinition` with
Labels / StartsWhen / RunsWhile / TimedLabels; callbacks must not yield).
`ProceduralAnim`: `lean`, `lookAt` (IKControl), `footPlant`. Feel numbers and
the CCL dash example are in `references/movement.md`.

## Animation

```bash
blender -b -P rbx_animate.py -- rig --out rig.blend
blender -b -P rbx_animate.py -- generate --blend rig.blend --anims all --out anims.blend
blender -b -P rbx_retarget.py -- --rig rig.blend --source Run.fbx --in-place --out run.blend
blender -b -P rbx_animate.py -- polish --blend anims.blend --action Attack --hitstop 11:3
blender -b -P rbx_animate.py -- benchmark --blend anims.blend
blender -b -P rbx_animate.py -- validate --blend anims.blend
blender -b -P rbx_animate.py -- export --blend anims.blend --out ./fbx
blender -b -P rbx_animate.py -- preview --blend anims.blend --action Walk --out walk.mp4
```
- `generate`: idle, walk, run, jumpstart, fall, land, attack, hit, cutscene jump,
  timed to the medians of 636 pro Roblox animations. Strong first pass: offer
  polish, show the preview. `polish`: `--overlap 1.5`, `--ease`, `--cycle`,
  `--retime 0.8`, `--hitstop FRAME:LEN`.
- `rbx_retarget.py`: auto-maps Mixamo / UE-style bones (`--list` to check,
  `--map R15Bone=Src` to fix), aligns rest poses (T/A-pose fine), copies
  rotations, scales hips; `--in-place` for loops. Mixamo files can't be
  redistributed; Quaternius packs are CC0.
- Body motion on **LowerTorso**; never key HumanoidRootPart.
- Custom moves: `Keyer` in `rbx_animate.py` (`k.loc` studs, `k.rot` degrees),
  block key poses, preview, then overlap/polish. Run `benchmark` and look at the
  preview (foot sliding, loop pops, limbs through body).
- Markers `Hit`, `SwingStart`, `SwingEnd` drive VFX, SFX and hitboxes.
- Studio import, Luau playback, Animation Graphs: `references/ingame-animation.md`.

## Cutscenes and videos

```bash
blender -b scene.blend -P rbx_cutscene.py -- --name Intro --out ./cutscenes --objects Door
blender -b ep.blend -P rbx_cinematic.py -- setup --preset shorts --subject Hero --shake 0.3
blender -b ep.blend -P rbx_cinematic.py -- shot --type close --subject Hero --start 1 --end 48
blender -b ep.blend -P rbx_cinematic.py -- render --out ep.mp4 --audio voice.wav
```
Cutscene: `.rbxmx` with camera CFrames, FOV, object tracks, marker events and a
`CutscenePlayer` module (Empty `CutsceneOrigin` = relative to a Part).

---

# Assets (models)

## The three rules
1. **Smooth shading, not flat.** Shade Auto Smooth by angle (~30-40 deg).
2. **Primitives are blockout only.** Two-stage prompt: *Stage 1* "Block out a
   [thing] with simple primitives for proportions and silhouette; this is a
   mock." *Stage 2* "Using the blockout for proportions, build the final model
   as one continuous sculpted mesh, no raw primitives, with bevels, organic
   curvature and surface detail. Ignore triangle count." `--audit` flags
   primitive-looking parts.
3. **Limit triangles at the END, by baking.** High detail first, then decimate
   and bake normal (+colour) maps onto the low mesh.

Roblox limit: 20,000 triangles per MeshPart (bigger models split into chunks).

| Asset | Triangle budget |
|---|---|
| Small prop | 200 - 1,500 |
| Medium prop | 1,500 - 5,000 |
| Character / pet | 4,000 - 10,000 |
| Hero / boss / vehicle | 8,000 - 20,000 |
| Building piece | split into 20k chunks |

```bash
blender -b -P roblox_optimize.py -- --input model.glb --audit
blender -b -P roblox_optimize.py -- --input model.glb --tri-budget 6000 --preview
blender -b -P roblox_optimize.py -- --input building.fbx --tri-budget 60000 --bake none
```
Flags: `--out`, `--audit`, `--tri-budget` (8000), `--max-tris-per-mesh` (20000),
`--join`, `--smooth-angle` (35), `--bake auto|normal|full|none`,
`--texture-size` (1024), `--cage`, `--origin bottom|keep`, `--format fbx|glb|obj`,
`--preview`, `--save-blend`. Output: model.fbx, model_normal.png (OpenGL +Y),
model_color.png, model_preview.png, report.json.

Workflow: audit and explain plainly; if built from primitives suggest the
two-stage prompt; pick a budget; run with `--preview` and look (black patches
-> double `--cage`; broken silhouette -> raise budget; odd seams -> raise
`--smooth-angle`); report tris before/after, chunks, size in studs. Then apply
the quality checklist in `modelling-quality.md` (bevels, AO, gradients, PBR).

Studio: Import 3D > .fbx; check scale and < 20k per chunk; RenderFidelity
Automatic; CollisionFidelity Box/Hull for props; SurfaceAppearance with
ColorMap/NormalMap (+Roughness/Metalness/Emissive; up to 4096 px, size by
object), or with no colour map use `report.json` `flat_color`; import repeated
props once and copy.

Troubleshooting: normal map noisy -> Roblox uses OpenGL +Y, don't flip green;
black areas in colour map = unused UV space; faceted again -> re-run the
script, don't re-export elsewhere; thin parts destroyed -> raise budget or
split; rigged characters -> optimise mesh first, then rig with `rbx_animate.py`.
