# VFX for Roblox: particles, flipbooks, beams, trails and "juice"

How pro Roblox VFX artists build effects, the exact engine settings, and the
tools in this repo that make the textures and wire them up.

Sources: Roblox Creator Docs (particle emitters, beams, trails, the
ParticleEmitter/Beam/Trail API reference), the DevForum community guides listed
in `resources.md`, and the free packs credited in `assets/CREDITS.md`.

## 1. How a good effect is built

Every strong hit, spell or explosion is **layers in time**, not one emitter:

| Phase | Length (30 fps) | What it does | Typical parts |
|---|---|---|---|
| Anticipation | 3-15 f | Tells the player something is coming | Charge glow, inward particles, gathering sparks, a rising "charge" sound |
| Impact / core | 1-4 f | The brightest, biggest frame. Sells the hit | Flash (impact star), shockwave ring, hit-stop, camera shake, impact frame |
| Body | 5-20 f | The readable shape: the slash, the fireball | Flipbook, beam, mesh tween |
| Dissipation | 10-40 f | Lets it settle; adds weight | Smoke, embers, debris, dust, scorch decal |

Rules pros repeat:
- **Shape, then colour, then timing.** Silhouette must read in greyscale at
  game distance. Test from 30+ studs away.
- **Fast in, slow out.** Big things appear almost instantly (ease-out) and fade
  slowly. Nothing linear.
- **Value contrast:** a white-hot core with a saturated edge. Use
  `LightEmission = 1` (additive) for energy, fire and light; `0` (normal blend)
  for smoke, dust, rocks and anything that should block what is behind it.
- **Colour language:** keep one hue family per ability (plus white) so players
  learn it. Complementary accents (orange core, blue sparks) only on big moments.
- **Less is more on screen.** A few large readable particles beat hundreds of
  tiny ones, and they run on phones.

## 2. ParticleEmitter: the settings that matter

| Property | Use |
|---|---|
| `Texture` | PNG with transparent background. Greyscale + alpha lets `Color` tint it, so one texture serves many colours. Greyscale without alpha: set `LightEmission = 1`. |
| `Rate` | Particles/second while `Enabled`. Max 400 per emitter (100 on mobile). Bursts use `Rate = 0` + `:Emit(n)`. |
| `Lifetime` | `NumberRange`, max 20 s. Flipbook OneShot timing = Lifetime / frames. |
| `Speed`, `SpreadAngle`, `EmissionDirection` | Initial velocity (studs/s), cone, and which face. Negative speed reverses. |
| `Shape` / `ShapeStyle` / `ShapeInOut` / `ShapePartial` | Box, Sphere, Cylinder, Disc; Volume or Surface; Outward/Inward/InAndOut. `ShapePartial` on a disc is the inner radius (0 = the whole disc, higher = a ring), on a cylinder the top radius (a cone), on a sphere the hemisphere angle ([announcement](https://devforum.roblox.com/t/new-procedural-particle-emitter-shapes/1517642)). Shaped emitters send particles away from the shape's centre (`ShapeInOut` Outward). Sphere/Cylinder need a BasePart parent (not an Attachment). |
| `Size`, `Transparency`, `Color` | Curves over lifetime. Always fade in **and** out (no popping). |
| `Squash` | `NumberSequence`: >0 stretches tall, <0 wide. Rain uses 3; impact sparks 1-2. |
| `Drag` | Exponential slow-down; higher stops sooner (speed halves about every 1/Drag s, so Drag 5 = half speed after 0.2 s). Burst-then-hang debris: Speed 40, Drag 4-8. Acceleration is not dragged. |
| `Acceleration` | World-space. Gravity debris `(0,-30,0)`; rising embers `(0,4,0)`. |
| `Orientation` | `FacingCamera` (default), `FacingCameraWorldUp` (flames, pillars), `VelocityParallel` (sparks, rain streaks), `VelocityPerpendicular` (ground rings flying outward). |
| `LightEmission` / `LightInfluence` / `Brightness` | 1/0 for glowing VFX. `Brightness` (with LightInfluence 0) pushes bloom. |
| `LockedToPart` | Particles move with the emitter (auras, held weapons, flipbooks). |
| `ZOffset` | Studs toward camera without changing screen size. Layer: smoke -1, core +0.5, flash +1. |
| `VelocityInheritance` | 0-1 of parent velocity. 0.3-0.6 on dash trails and projectiles. |
| `TimeScale` | 0-1. Freeze an effect for hit-stop (0), slow-mo (0.3). |
| `WindAffectsDrag` | Follows `Workspace.GlobalWind` when Drag > 0 (leaves, smoke, snow). |
| `:Emit(n)`, `:Clear()` | Bursts; `Clear` before re-playing a flipbook. |

### Flipbooks (animated particle textures)

- `FlipbookLayout`: `Grid2x2` (4 frames), `Grid4x4` (16), `Grid8x8` (64), or
  `Custom` with `FlipbookSizeX`/`FlipbookSizeY`. The image must be an exact
  multiple of the grid (1024x1024 at 8x8 = 128 px frames is standard). Leave a
  couple of transparent pixels round each frame so frames don't bleed.
- `FlipbookMode`: `OneShot` (once across the particle's life; ignores
  framerate: use for explosions, slashes, impacts), `Loop` (auras, flames, orbs:
  uses `FlipbookFramerate`, max 30 fps), `PingPong`, `Random` (organic twinkle).
- `FlipbookBlendFrames = true` crossfades frames (smoother at low frame counts).
  Turn it off for crisp, stylised, anime frames.
- `FlipbookStartRandom = true` + Loop gives every particle a different phase
  (fire made of many flame particles).

**Setup recipe for a one-shot flipbook:** Part (Anchored, CanCollide off,
Transparency 1) > Attachment > ParticleEmitter: `Rate 0`, `Speed 0`,
`LockedToPart true`, `LightInfluence 0`, both `Lifetime` values equal, then
`emitter:Clear(); emitter:Emit(1)` when it should play.

## 3. Beams and trails

**Beam** = textured strip between two Attachments, a cubic Bezier
(`CurveSize0/1` bend it along each attachment's axis). `Segments` sets
smoothness (10 is plenty for straight beams, 30-50 for curves). `Width0/1` in
studs. `TextureMode` `Wrap` (repeat every `TextureLength` studs) vs `Stretch`
(repeat `TextureLength` times along the whole beam). `TextureSpeed` scrolls it
(cycles/second): electric, lasers, water, conveyor energy. `FaceCamera = true`
for lasers; `false` for ground rings or decals-on-the-floor.

**Trail** = ribbon recorded behind two moving Attachments. `Lifetime`
0.01-20 s (sword slashes 0.12-0.25, dash 0.3-0.5, projectiles 0.2). `WidthScale`
curve tapers it (1 -> 0). `MinLength` stops jitter when still. `TextureMode`
`Stretch` shrinks inward when the attachments stop; `Static` "stamps" the
texture where drawn (tyre tracks, footprints). Enable only during the swing,
then disable (existing segments fade out naturally).

Weapon slash trail: two Attachments on the blade (base and tip), Trail between
them, `LightEmission 1`, `Transparency` 0 -> 1, `WidthScale` 1 -> 0, a
gradient `Color`, Lifetime 0.18. Toggle `Enabled` from animation markers
(`Swing` / `SwingEnd`).

## 4. Mesh VFX (the "Roblox anime" look)

Most top-tier Roblox VFX are **MeshParts tweened over a few frames** plus
particles:
- Slash crescents, spiral wind, shockwave domes, ground cracks, sphere bursts.
- Model them in Blender as single-sided, UV'd, low-poly (50-400 tris). Use a
  gradient texture with alpha on a `SurfaceAppearance` (`AlphaMode =
  Transparency`) or a plain `Neon` material with `Transparency` tweened.
- Tween `Size` (grow fast, ease-out Quint), `CFrame` (spin), and
  `Transparency` (0.1 -> 1) over 0.15-0.5 s, then `Debris:AddItem`.
- Spawn **on the client**: the server fires `FireAllClients(cframe, type)`,
  every client clones from ReplicatedStorage. Server-side VFX lag and cost
  bandwidth.

`luau/VFXKit.luau` has `shockwaveRing` (no assets needed), `spawn` (clone,
place, emit by attributes, auto-clean), `shake`, `hitstop`, `impactFrame`,
`flash`, `fovKick` and a combined `hit`.

## 5. Combat "juice" stack (what makes hits feel heavy)

Do all of these on the impact frame (animation marker `Hit`):
1. **Hit-stop**: freeze attacker + victim tracks 0.05-0.12 s (`VFXKit.hitstop`).
2. **Flash** the victim white for 0.1-0.15 s (`Highlight`, `VFXKit.flash`).
3. **Impact star** + **shockwave ring** flipbooks at the contact point.
4. **Sparks / debris** burst: Speed 30-60, Drag 5, `VelocityParallel`, Squash 1.5.
5. **Camera shake** 0.2-0.4 light, 0.8-1.0 heavy, decaying in 0.2-0.45 s.
6. **Impact frame** for finishers only: 1-3 frames of desaturated,
   high-contrast colour (`ColorCorrectionEffect`: Saturation -1, Contrast 2-3).
7. **Sound**: transient + body + tail, randomised pitch (see `sfx.md`).
8. **Knockback** and a short victim hit-react animation (0 f anticipation,
   ~5 f strike, ~11 f recovery: see `animation-craft.md`).

## 6. Making the textures

### a) Procedural, in this repo (no tools, no licences)
```bash
python scripts/rbx_vfx.py list                       # effects + recommended settings
python scripts/rbx_vfx.py make slash --out slash.png --preview
python scripts/rbx_vfx.py make explosion --colored --out boom.png
python scripts/rbx_vfx.py make shockwave --color "#66ccff" --out ring.png
python scripts/rbx_vfx.py library --out ./vfx --preview   # all + VFXPresets.luau
python scripts/rbx_vfx.py luau boom.png --asset-id 1234567  # ParticleEmitter code
```
Effects: shockwave, slash, sparks, impact, smoke, explosion, lightning, orb
(loop), flame (loop), aura (loop, rising energy wisps for power-ups), cracks
(ground cracks that split out, glow and fade; lay flat), ring_burst. Output is
a 1024x1024 8x8 sheet + a `.json` of recommended emitter settings. `--gray`
forces a white sheet for tinting (explosion is coloured by default: a
billowing fireball of domain-warped puffs lit from the upper left, white-hot
at first, cooling into dark smoke; keep `Rotation` within about +-15 degrees
so the light stays on top). Ready-made sheets live in
`assets/vfx/generated/` (preview: `docs/vfx-library.png`).

### b) Render in Blender, then pack
Any Blender sim (Mantaflow smoke/fire, geometry-nodes bursts, a shader
animation) can become a flipbook:
1. Camera orthographic, square resolution (512 or 1024), film transparent
   (Render Properties > Film > Transparent), black world.
2. Render 16-64 frames as PNG RGBA: `blender -b fx.blend -o //frames/fx_#### -F PNG -a`.
3. Pack: `python scripts/rbx_vfx.py pack "frames/fx_####.png" --out fx_sheet.png`
   (auto-picks 4x4/8x8, samples long sequences evenly, crops to the union of
   alpha so the effect fills the frame).
4. Check: `python scripts/rbx_vfx.py preview fx_sheet.png --out fx.gif`.

Tips: render fire/energy on black and use `LightEmission 1` (additive);
render smoke with alpha and `LightEmission 0`. Keep the effect centred and the
same framing across frames. 64 frames at 128 px is the quality/memory sweet spot.

### c) Other tools
- **EmberGen** (JangaFX, paid) exports flipbooks directly; the industry
  standard for real-time fire/smoke.
- **Krita / GIMP / Photopea** (free) for hand-drawn anime frames on a grid.
- **Kenney Particle Pack** (CC0, bundled in `assets/vfx/kenney-particle-pack/`):
  80 single-frame sprites (smoke, flame, spark, star, slash, trace, magic,
  muzzle, scorch). Great for non-flipbook emitters.
- **ParticleFX Studio free pack**: 24 ready Roblox flipbooks (see SKILL.md for the
  table). Free in any game; don't resell or reupload the pack itself.

## 7. Ready recipes (start values)

All: `LightInfluence 0` unless noted. Sizes in studs, times in seconds.

| Effect | Build |
|---|---|
| Sword slash | Trail on blade (Lifetime 0.18) + `slash` flipbook OneShot 0.25 s, Size 9, oriented to the swing + 6 sparks on hit |
| Ground slam | `shockwave` flipbook (Size 14, 0.45 s, Orientation FacingCamera on a flat Part rotated to the ground, or `VFXKit.shockwaveRing`) + `smoke` x4 (Speed 8, Drag 3, Acceleration (0,2,0)) + debris (Speed 35, Acceleration (0,-40,0)) + shake 0.9 |
| Fireball projectile | `orb` Loop core (Size 3) + `flame` Loop particles Rate 40, LockedToPart false, VelocityInheritance 0.4 + Trail (Lifetime 0.2) + PointLight orange Range 12 |
| Explosion | `impact` flash (0.15 s) -> `explosion` OneShot (1.0 s, Size 14) -> `smoke` x6 (2 s, LightEmission 0) + `sparks` + PointLight (Brightness 6 -> 0 over 0.4) + shake 1.0 + impact frame |
| Hit spark | `sparks` OneShot 0.35 s + `impact` 0.2 s, Size 5-7, ZOffset 1 |
| Aura (power-up) | Shape Cylinder (2.2, 3.6, 1.8) on the torso, `aura` Loop FacingCameraWorldUp, FlipbookStartRandom, Rate 22, Lifetime 0.6-1.0, Speed 1.5-3.5, Acceleration (0,4,0), Size 4 -> 7 -> 6, Transparency 1 -> 0.5 -> 0.6 -> 1, Color white -> cyan -> violet, Brightness 2-4 + Kenney `flame_02` wisps (Rate 16) + `circle_05` embers + `cracks` at the feet + a glow outline (Highlight). Full build: `examples/aura-showcase/fx.json` |
| Dash | Trail on torso (0.35 s) + `smoke` puff at start + FOV kick +8 + `dash` sound |
| Heal | Rising sparkle particles (Speed 3, Acceleration (0,3,0), Rate 25 for 1 s), green tint, `ring_burst` at feet, `heal` sound |
| Level up / pickup | `ring_burst` + star sprites burst (Kenney `star_*`), gold tint, `level_up` sound |
| Lightning strike | `lightning` OneShot 0.3 s (Size 20, VelocityParallel not needed) + Beam with TextureSpeed 4 for 0.1 s + PointLight flash + impact |
| Egg hatch | wobble tween on the egg, `hatch` sound, `ring_burst` + `explosion` (tinted pastel, LightEmission 1) + reveal |

## 8. Performance budget

- Count **live particles**, not emitters. Aim < 1,000 on screen for mobile.
- Prefer one 1024 flipbook over many unique textures; reuse textures.
- Kill or disable emitters off-screen and after use (`Debris`, `Enabled=false`).
- Test with Studio's Editor Quality Level set to the **lowest and highest**;
  Roblox scales particle counts down on low-end devices.
- Many small Rate-based emitters in a big area: split the area into several
  emitter parts rather than one giant emitter (rain, snow).
- Lights are expensive: short-lived PointLights only, `Shadows = false`.

## 9. The same VFX in rendered videos (`rbx_fx3d.py`)

Trailers, thumbnails and YouTube shots should show the effects the game has.
`scripts/rbx_fx3d.py` bakes them into a Blender scene from a JSON spec that
uses the ParticleEmitter property names and units above, so the numbers you
tune in Studio drive the render (and the other way round).

```bash
blender -b scene.blend -P rbx_fx3d.py -- --spec fx.json --save scene_fx.blend
blender -b -P rbx_fx3d.py -- --blend scene.blend --spec fx.json --preview 80 --out f80.png
```

```json
{"camera": "ShowCam", "frames": [1, 200], "effects": [
  {"type": "emitter", "name": "Aura", "Texture": "assets/vfx/generated/aura_grid8x8.png",
   "attach": {"bone": "LowerTorso", "offset": [0, 0.9, 0]},
   "Shape": "Cylinder", "ShapeSize": [2.2, 3.6, 1.8], "Rate": 22,
   "rate_keys": [[1, 0.1], [76, 1.0], [80, 2.6], [200, 0.9]],
   "Lifetime": [0.6, 1.0], "Speed": [1.5, 3.5], "Acceleration": [0, 4, 0],
   "Size": [[0, 4], [0.4, 7], [1, 6]], "Transparency": [[0, 1], [0.25, 0.5], [1, 1]],
   "Color": [[0, "#c8f8ff"], [0.35, "#45cfff"], [1, "#7048ff"]], "Brightness": 2.4,
   "LightEmission": 1, "Orientation": "FacingCameraWorldUp", "FlipbookStartRandom": true},
  {"type": "ring", "attach": {"point": [0, 0.1, 0]}, "frame": 80, "duration": 0.55,
   "radius": [1, 32], "thickness": [2.6, 0.5], "Color": "#9fefff", "Brightness": 10}
]}
```

- **Types:** `emitter` (Rate + `rate_keys`, `emit` bursts, Shape Box/Sphere/
  Cylinder/Disc, Drag, Squash, ZOffset, all four Orientations plus `Flat`;
  `camera_fade: [near, far]` fades particles closer than `far` studs to the
  render camera, so smoke and snow never pop as they pass the lens),
  `trail` (between two attachments, `profile` for soft edges), `lightning`
  (between two attachments, or between random pairs of body `points` with
  `max_length`; `emit: [[frame, n], ...]` strikes on chosen frames so a
  crackle sound can be cued on each; bolts follow moving anchors),
  `ring`, `crescent` (flying slash wave with afterimages), `pillar` (energy
  column), `debris` (rocks that float, blast and bounce), `light` (keyed,
  flickering), `outline` (glowing silhouette, like a Highlight).
- **Attachments:** `point`, `bone` (+ `offset`), `object` (+ `local`, e.g. a
  sword tip), `path` (start + velocity, for projectiles), `height` pins to the
  ground.
- Vectors use Roblox axes (Y up, -Z forward). Billboards face the scene
  camera, so re-run after changing it. Everything is baked to keyframes and
  per-frame meshes: the .blend renders anywhere, no add-on needed.
- **Make it pop:** night scene (`rbx_cinematic.py setup --look night`),
  `--bloom 0.6-1`, a `light` per big effect, `outline` on the hero, and
  `--impact-frames` on the two biggest hits. Keep the hero darker than the
  effects; put the aura light 2-3 studs off the body, not on it.
- Big flashes near the ground get cut by it (in Roblox too): use `ZOffset`
  (moves toward the camera, same screen size) or keep the flash small.
- Worked example with 40 effects: `examples/aura-showcase/`.
