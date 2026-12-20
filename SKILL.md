---
name: roblox-asset-optimizer
description: Roblox + Blender production toolkit - optimize AI/high-poly models for Roblox (smooth shading, decimate, bake, split under 20k tris), build R15 rigs and pro-quality animations (idle, walk, run, jump, fall, land, attack, hit) benchmarked against 636 pro Roblox animations, import/analyse .rbxm animation packs, set up flipbook VFX (ParticleEmitter flipbooks), export Blender cameras as in-game cutscenes with a Luau player, and render Roblox-style animated videos/shows. Use for any Roblox model, animation, rig, cutscene, flipbook VFX, Animation Graph, .rbxm KeyframeSequence, or Roblox-style video work in Blender.
---

# Roblox + Blender Toolkit

Four jobs, one skill. Pick the section that matches the request:

| Job | Script | Read first |
|---|---|---|
| Make a model Roblox-ready | `scripts/roblox_optimize.py` | this file, "Assets" below |
| In-game character animation | `scripts/rbx_animate.py` | `references/animation-craft.md`, `references/ingame-animation.md` |
| In-game cutscene (camera) | `scripts/rbx_cutscene.py` | `references/cutscenes-and-cinematics.md` |
| Flipbook VFX (ParticleEmitter) | `scripts/PlayLoop.luau` | this file, "VFX flipbooks" |
| Animated video / show / trailer | `scripts/rbx_cinematic.py` (+ `rbx_animate.py`) | `references/animation-craft.md`, `references/cutscenes-and-cinematics.md` |
| Read / study / import Roblox animations (.rbxm, .rbxmx) | `scripts/rbx_keyframes.py` | `references/ingame-animation.md` |
| Faster interactive Blender + QA (if installed) | Baku (`ba`) | `references/baku.md` |

All scripts run headless with Blender 4.2 LTS or newer (tested on 5.3):
`blender -b -P <script> -- <args>` (Windows: full path to `blender.exe`).

## Animation (in game)

```bash
blender -b -P rbx_animate.py -- rig --out rig.blend                       # R15 rig, IK legs/arms
blender -b -P rbx_animate.py -- generate --blend rig.blend --anims all --out anims.blend
blender -b -P rbx_animate.py -- polish --blend anims.blend --action Attack --hitstop 11:3
blender -b -P rbx_animate.py -- benchmark --blend anims.blend              # score vs pro packs
blender -b -P rbx_animate.py -- validate --blend anims.blend
blender -b -P rbx_animate.py -- export --blend anims.blend --out ./fbx      # 1 FBX per action
blender -b -P rbx_animate.py -- preview --blend anims.blend --action Walk --out walk.mp4
```
- `generate` makes **starter** clips: idle, walk, run, jumpstart, fall, land,
  attack, hit, plus a long cutscene `jump`. Their timing is tuned to the medians of 636 pro
  Roblox animations (`references/animation-craft.md` has the table).
  They're pose-to-pose with anticipation, weight, overlap, arcs, IK-planted
  feet and seamless loops. They're a strong first pass, not a finished hero
  animation: always offer a polish pass and show the preview.
- `polish`: `--overlap 1.5` (follow-through), `--ease`, `--cycle`,
  `--retime 0.8` (faster), `--hitstop FRAME:LEN`.
- Body motion lives on **LowerTorso**; never key HumanoidRootPart.
- For a custom animation request (e.g. "a backflip"), write the keys yourself
  with the `Keyer` helper in `rbx_animate.py` (`k.loc(bone, frame, x, y, z)`
  in studs, `k.rot(bone, frame, x, y, z)` in degrees), following the timing
  table in `animation-craft.md`. Block the key poses first, check the
  preview, then add overlap and polish.
- **Run `benchmark`** on anything you animate. It reports anticipation,
  strike, recovery, snap and exaggeration against pro ranges and says which
  way to push. Then **render `preview` and look at it** (or a contact sheet) before
  delivering. Check for foot sliding, popping at the loop seam, limbs
  through the body, and poses that don't read.
- **Learn from real animations:** `rbx_keyframes.py import pack.rbxm --rig rig.blend`
  loads R15 KeyframeSequences onto the rig to study frame by frame or edit;
  `analyze` measures a user's own packs. Purchased packs keep their licence:
  never copy their data into deliverables or this skill.
- Studio import, Luau playback, events and Animation Graphs are covered in `references/ingame-animation.md`.

## Cutscenes (in game)

```bash
blender -b scene.blend -P rbx_cutscene.py -- --name Intro --out ./cutscenes --objects Door
```
Produces `Intro.rbxmx` (Insert from File in Studio) holding per-frame camera
CFrames, FOV, object tracks and marker events, plus a `CutscenePlayer` module
(letterbox, skip, HUD hide, camera restore). The Empty `CutsceneOrigin` makes
it relative to a Part. See `references/cutscenes-and-cinematics.md`.

## VFX flipbooks

Free Roblox VFX Pack from ParticleFX Studio (<https://particlefx.studio/roblox/free-vfx-pack>):
24 flipbook PNGs for a `ParticleEmitter`. Each PNG is a square grid of frames
that **one particle** plays start to finish, so a whole explosion, slash or aura
is a single particle. The PNGs are not in this repo (the licence forbids
reuploading the pack); download it from the link above.

**Set up one effect**
1. Studio: View > Asset Manager > Import the PNG. When it has uploaded,
   right-click it > Copy Asset ID.
2. Insert a Part where the effect plays (Anchored on, CanCollide off,
   Transparency 1). Add an Attachment, and inside it a ParticleEmitter named `Flipbook`.
3. Set `Texture` to `rbxassetid://<your image id>` and apply the shared settings
   below plus the effect's row from the table. Set both Lifetime values
   (min and max) to the same number. Size is in studs.
4. Add a Script to the Part, set its RunContext to Client, and paste
   `scripts/PlayLoop.luau`. It plays one particle per cycle.

**Shared ParticleEmitter settings (every effect)**
`FlipbookMode OneShot`, `Rate 0`, `Speed 0`, `Rotation 0`, `RotSpeed 0`,
`Size 6`, `LightInfluence 0`, `Orientation FacingCamera`, `LockedToPart true`,
`FlipbookStartRandom false`, `FlipbookBlendFrames true`
(**except Checkpoint Activated: `FlipbookBlendFrames false`**).

**Play script** (`scripts/PlayLoop.luau`)
```lua
-- A Script inside the part. In Properties, set its RunContext to Client.
local emitter = script.Parent:WaitForChild("Attachment"):WaitForChild("Flipbook")
local cycle = emitter.Lifetime.Max

-- A looping effect: one particle per cycle, each playing the whole flipbook.
while true do
	emitter:Clear()
	emitter:Emit(1)
	task.wait(cycle)
end

-- A one-shot instead: call emitter:Clear() and emitter:Emit(1) once, when it should play.
```

**The 24 effects**

| Effect | File | FlipbookLayout | Lifetime (s) | LightEmission |
|---|---|---|---|---|
| Anime Impact Frame | `anime-impact-frame-roblox-8x8.png` | Grid8x8 | 1 | 0 |
| Counter Hit Flash | `counter-hit-flash-roblox-8x8.png` | Grid8x8 | 1 | 1 |
| Ground Slam Crater | `ground-slam-crater-roblox-8x8.png` | Grid8x8 | 1.5 | 0 |
| Katana Combo | `katana-combo-roblox-4x4.png` | Grid4x4 | 0.6 | 1 |
| Blazing Combo | `blazing-combo-roblox-8x8.png` | Grid8x8 | 1 | 1 |
| Frost Edge | `frost-edge-roblox-8x8.png` | Grid8x8 | 1.3 | 0 |
| Lightning Charge Aura | `lightning-charge-aura-roblox-8x8.png` | Grid8x8 | 1.6 | 0 |
| Energy Aura | `energy-aura-roblox-8x8.png` | Grid8x8 | 2 | 0 |
| Regeneration | `regeneration-roblox-8x8.png` | Grid8x8 | 2.4 | 1 |
| Rolling Fireball Explosion | `rolling-fireball-explosion-roblox-8x8.png` | Grid8x8 | 2.4 | 0 |
| Plasma Detonation | `plasma-detonation-roblox-8x8.png` | Grid8x8 | 1.25 | 1 |
| Comic Kaboom | `comic-kaboom-roblox-8x8.png` | Grid8x8 | 1.4 | 0 |
| Rebirth Burst | `rebirth-burst-roblox-8x8.png` | Grid8x8 | 2 | 1 |
| Pet Egg Hatch | `pet-egg-hatch-roblox-8x8.png` | Grid8x8 | 2.4 | 0 |
| Gem Shower | `gem-shower-roblox-8x8.png` | Grid8x8 | 2 | 0 |
| Tower Upgrade | `tower-upgrade-roblox-8x8.png` | Grid8x8 | 1.6 | 1 |
| Enemy Defeat Coin Drop | `enemy-defeat-coin-drop-roblox-8x8.png` | Grid8x8 | 1.3 | 0 |
| Frost Nova | `frost-nova-roblox-8x8.png` | Grid8x8 | 1.6 | 1 |
| Win Pad | `win-pad-roblox-8x8.png` | Grid8x8 | 2 | 0 |
| Checkpoint Activated | `checkpoint-activated-roblox-8x8.png` | Grid8x8 | 2 | 0 |
| Speed Boost Pad | `speed-boost-pad-roblox-8x8.png` | Grid8x8 | 0.8 | 1 |
| Achievement Unlocked | `achievement-unlocked-roblox-8x8.png` | Grid8x8 | 2.8 | 0 |
| Quest Complete | `quest-complete-roblox-8x8.png` | Grid8x8 | 2.4 | 0 |
| Cooldown Ready | `cooldown-ready-roblox-8x8.png` | Grid8x8 | 2.2 | 1 |

More effects, recolouring and an AI effect builder: <https://particlefx.studio/roblox>,
<https://particlefx.studio/studio>, <https://particlefx.studio/agent>. Every
emitter property: <https://particlefx.studio/engines/roblox>.

**Licence:** use the effects in any game, including games that earn Robux. Do
not resell or reupload the pack itself as an effect pack.
**Credit (Comic Kaboom):** sprites from *Free VFX Asset Pack* by CodeManu,
CC BY 4.0 (<https://codemanu.itch.io/vfx-free-pack>,
<https://creativecommons.org/licenses/by/4.0/>), cropped, repacked and
rendered into flipbooks. Include this credit in any game that uses Comic Kaboom.

## Cinematic videos / shows

```bash
blender -b ep.blend -P rbx_cinematic.py -- setup --preset shorts --subject Hero --shake 0.3
blender -b ep.blend -P rbx_cinematic.py -- shot --type close --subject Hero --start 1 --end 48
blender -b ep.blend -P rbx_cinematic.py -- render --out ep.mp4 --audio voice.wav
```
`setup`: format preset, AgX colour, motion blur, 3-point light rig, sky, DOF,
handheld shake. `shot`: wide / medium / close / extreme-close / over-shoulder
/ low-hero / orbit / dolly-in, bound to markers so cuts happen automatically.
Follow the shot language and production order in the references.

---

# Assets

Turns heavy or ugly 3D models (AI-generated, sculpts, marketplace downloads)
into clean, smooth, low-triangle MeshParts that look detailed in Roblox.

## The three rules

These are the most common reasons AI-made models look bad or lag a game.
Check every asset against them.

### 1. Smooth shading, not flat shading
Flat shading shows every triangle as a facet, which is the "AI model" look.
Smooth shading by angle keeps hard edges hard (above ~30-40 deg) and blends
everything else.
- Blender: right-click the object, then **Shade Auto Smooth** (4.1+) or **Shade Smooth**
- The script does this at mesh level, so it survives FBX/GLB export.

### 2. Primitives are for blockout only
AI tools that build models in Blender (via scripts or MCP) default to
cubes, spheres and cylinders because they are cheap and easy. The result looks
like a toy. Primitives are fine as a **blockout / mock**, never as the final design.

When generating with AI, use this two-stage prompt pattern:

> **Stage 1 - blockout:** "Block out a [thing] using simple primitives only, to
> get proportions and silhouette right. This is a mock, not the final model."
>
> **Stage 2 - final:** "Using the blockout as a reference for proportions,
> build the final model as one continuous, sculpted/modelled mesh. Do NOT
> leave any raw primitives in the final design. Add bevels, organic
> curvature and surface detail. Ignore triangle count - it gets reduced later."

The script's `--audit` flags parts that look like raw primitives.

### 3. Limit triangles at the END, by baking
Never model low-poly from the start. Make the **high-detail version first**,
then reduce triangles and **bake** the detail into a normal map on the low-poly
copy. The low mesh keeps the silhouette and the normal map fakes the surface
detail, so it looks high quality at a fraction of the triangles.

Roblox limits a single MeshPart to **20,000 triangles**. Bigger models must be
split into chunks, each under 20k, imported together as one Model. But a
single prop should be far below that. Use these budgets:

| Asset | Triangle budget |
|---|---|
| Small prop (cup, coin, rock) | 200 - 1,500 |
| Medium prop (chair, crate, weapon) | 1,500 - 5,000 |
| Character / creature / pet | 4,000 - 10,000 |
| Hero / boss / vehicle | 8,000 - 20,000 |
| Building / environment piece | split into chunks; 20k each max |

Every MeshPart also costs a draw call and memory. Fewer, lighter meshes = a
game that runs on phones.

## The script

`scripts/roblox_optimize.py` runs the whole pipeline headless:

import -> audit -> clean (apply transforms, weld, drop loose geo, fix normals)
-> keep high-poly copy -> decimate to budget -> triangulate -> smooth by angle
-> fresh UV unwrap -> bake normal (+ colour) high->low -> split over the limit
-> export one file with all chunks + PNG maps + `report.json`

Needs Blender 4.2 LTS or newer (tested on 5.3). Run it from a terminal:

```bash
# Audit only - changes nothing, lists the problems
blender -b -P roblox_optimize.py -- --input model.glb --audit

# Typical creature / prop
blender -b -P roblox_optimize.py -- --input model.glb --tri-budget 6000 --preview

# Big environment piece, no baking, auto-split into <20k chunks
blender -b -P roblox_optimize.py -- --input building.fbx --tri-budget 60000 --bake none
```

On Windows, use the full path to blender.exe, e.g.
`"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe" -b -P ...`.
If the `bpy` Python module is installed, `python roblox_optimize.py --input ...` also works.

### Options

| Flag | Default | What it does |
|---|---|---|
| `--input` | required | .glb .gltf .fbx .obj .stl .ply .blend |
| `--out` | `<input>_roblox/` | output folder |
| `--audit` | off | report only |
| `--tri-budget` | 8000 | total triangles for the whole asset (split across parts by size) |
| `--max-tris-per-mesh` | 20000 | chunk anything above this (capped at Roblox's limit) |
| `--join` | off | merge all parts into one mesh first (one MeshPart, one texture) |
| `--smooth-angle` | 35 | edges sharper than this stay hard |
| `--bake` | auto | `auto` = normal map, plus colour map only if the source has textures, vertex colours, procedural colour or multiple materials; `normal`; `full`; `none` |
| `--texture-size` | 1024 | 256-4096. Use 512 for small props, 1024 standard, 2048 for heroes |
| `--cage` | 1.5% of size | bake ray offset. Raise it if the normal map has black or garbage patches |
| `--origin` | bottom | pivot at bottom-centre (props sit on the ground) or `keep` |
| `--format` | fbx | fbx / glb / obj |
| `--preview` | off | renders `<name>_preview.png` of the final result for QA |
| `--save-blend` | off | saves the working .blend for manual tweaks |

### Output
```
model_roblox/
  model.fbx            # all meshes/chunks, triangulated, smooth, BakeUV
  model_normal.png     # tangent-space, OpenGL (+Y) - what Roblox expects
  model_color.png      # only when colour needed baking
  model_preview.png    # with --preview
  report.json          # tris in/out, chunks, size in metres + approx studs, audit before/after
```

## Agent workflow

1. **Audit first**: run `--audit` and tell the user what's wrong in plain words
   (flat shaded, primitives, over limit, no UVs).
2. If the model is **built from primitives**, say so. Optimizing won't fix the
   design, so suggest regenerating with the two-stage prompt above.
3. Pick `--tri-budget` from the table, based on what the asset is and how
   many will be on screen. Ask if it's unclear.
4. Run the pipeline with `--preview`, then **look at the preview** and at the
   normal map PNG before reporting. Check for:
   - garbage or black patches in the normal map, then rerun with a larger `--cage` (x2)
   - a broken silhouette (spiky or collapsed), meaning the budget is too low, so raise it
   - hard seams in odd places, then raise `--smooth-angle`
5. Report from `report.json`: tris before/after, chunk count, size in studs.
6. Give the Studio import steps below.

## Importing into Roblox Studio

1. **Avatar tab** or **Home tab**, then **Import 3D**, then pick the `.fbx`.
2. In the importer: check that the scale looks right (use **Scale Unit**
   if it's tiny or huge), and that each chunk shows under 20k triangles.
   Chunks import as one Model with their positions intact.
3. Import. For each MeshPart, set **RenderFidelity = Automatic** (lets LOD
   kick in) and **CollisionFidelity = Box or Hull** for props (PreciseConvexDecomposition
   is expensive; only use it when the shape really matters).
4. Textures: add a **SurfaceAppearance** inside each MeshPart and set
   **ColorMap** = `*_color.png` and **NormalMap** = `*_normal.png` (upload them
   via the Asset Manager or the importer). If there's no colour map, set the
   MeshPart's **Color** to the value in `report.json -> flat_color`.
5. For repeated props (trees, rocks, crates), import **once**, then copy the
   MeshPart. Roblox reuses the same mesh asset, which is much cheaper than many unique ones.

## Troubleshooting

- **Normal map looks noisy or inverted.** Roblox uses OpenGL (+Y) tangent space,
  the same as Blender's default. Don't flip the green channel.
- **Black areas in the colour map.** That's unused UV space; harmless.
- **The model went faceted again in Studio.** The FBX was re-exported from somewhere
  without smoothing. Re-run the script, and don't edit it in other tools after.
- **Decimate destroyed thin parts (fingers, ears, horns).** Raise `--tri-budget`, or
  split those parts into their own objects (their budget is allocated by size).
- **Rigged or animated characters.** `roblox_optimize.py` is for static meshes
  and drops armatures. Optimize the mesh first, then rig and animate it
  with `rbx_animate.py` (see the Animation section).
