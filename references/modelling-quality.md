# 3D models: making them look better (not just lighter)

`roblox_optimize.py` makes a model *legal and cheap*. This is how to make it
*look good*. Sources: Roblox Creator Docs (modelling specifications, texture
specifications, surface appearance, Roblox Blender plugin, cage meshes) and
the tools listed in `resources.md`.

## 1. Pipeline

```
reference -> blockout (primitives OK) -> sculpt/model high poly -> retopo / decimate
  -> UV unwrap -> bake (normal, AO, colour) -> PBR texture -> roblox_optimize.py
  -> import -> SurfaceAppearance -> lighting check in Studio
```
1. **Reference board first**: 3-5 images of the style (stylised Roblox,
   low-poly, semi-realistic). Most "AI look" problems are a missing style target.
2. **Blockout** for proportions and silhouette (`SKILL.md` two-stage prompt).
3. **High poly**: bevels on every hard edge (a 2-segment bevel catches light),
   no perfect primitives, organic noise on natural surfaces.
4. **Low poly**: decimate or retopo to budget; keep the silhouette edges.
5. **Bake** the high detail onto the low mesh (normal + AO, optional colour):
   `roblox_optimize.py --bake full`.
6. **Texture** (below), then optimise and import.

## 2. Upgrade checklist (quality jumps, cheapest first)

| Fix | Why it works | How |
|---|---|---|
| Smooth by angle + weighted normals | Removes faceting, makes bevels read | `--smooth-angle 35`; Blender Weighted Normal modifier before export |
| Bevel hard edges | Real objects never have razor edges; highlights sell form | Bevel modifier 2 segments, limit by angle 30 deg |
| Ambient occlusion in the colour map | Contact shadows make it feel grounded | Bake AO, multiply into albedo at 30-60% |
| Gradient / colour variation | Flat single colours look like toys | Vertical gradient (darker at base), hue shift in shadows, edge wear |
| Proper PBR maps | Metal looks like metal, wood like wood | Roughness + Metalness maps on SurfaceAppearance |
| Emissive mask | Glow without extra lights | `EmissiveMaskContent` + `EmissiveStrength` + `EmissiveTint` |
| Silhouette check | Reads at game distance | View it black-on-white from 3 angles; push shapes until readable |
| Scale check | Wrong scale ruins everything | A Roblox character is ~5 studs tall; doors 7-8 studs; 1 stud = 0.28 m |

## 3. Textures and SurfaceAppearance (Roblox specs)

- Up to **4096x4096** supported; Roblox streams lower mips first. Size by
  object size: 256 for ~5x5 studs, 512 for ~10x10, 1024 for ~20x20. PBR budget
  guide: 256x256 per 2x2x2 studs of asset.
- Formats: `.png .jpg .tga .bmp`. One material per mesh.
- SurfaceAppearance maps: **ColorMap** (RGB, alpha used per `AlphaMode`),
  **NormalMap** (OpenGL / tangent space only, +Y; Blender's default),
  **RoughnessMap** (8-bit grey), **MetalnessMap** (8-bit grey), **Emissive mask**
  (8-bit grey, with `EmissiveStrength`, `EmissiveTint`). Make all maps the same
  size as the colour map.
- Pixel art: `SurfaceAppearance.ResampleMode = Pixelated`.
- Free CC0 PBR materials: Poly Haven and ambientCG (see `resources.md`).

## 4. Stylised Roblox look (what top games do)

- Chunky, exaggerated proportions; slightly oversized heads/hands on creatures.
- Hand-painted or gradient albedo with baked AO, low roughness variation,
  almost no metalness except trims.
- Big bevels, few, clean shapes, readable silhouettes.
- Colour palette of 3-5 hues per asset; saturate the light colours, not the
  shadows.
- Rim/outline: Studio `Highlight` (OutlineTransparency 0, FillTransparency 1)
  only for interactables; it's costly at scale.

## 5. Tools

| Tool | Use | Cost |
|---|---|---|
| Blender | Everything; this repo's scripts | Free |
| Roblox Blender plugin | Sync meshes into Studio without manual export | Free (official) |
| Studio 3D Importer | FBX/glTF import, rig + skinning preview | Free |
| Roblox Cube / GenerationService | Text-to-3D mesh inside Studio and from scripts | Free in Studio (limits apply) |
| Meshy, Tripo, Rodin (AI 3D) | Concept meshes; always run through `--audit` + this checklist | Freemium |
| Material Maker, ArmorPaint | Procedural / painted PBR textures | Free / low cost |
| Substance 3D Painter | Industry texture painting | Paid |
| InstantMeshes, QuadRemesher | Retopology | Free / paid |

## 6. Characters and accessories

- Rigged characters: R15 15-part rule; import as Custom rig + Adaptive
  Animation to keep custom proportions (see `movement.md`).
- Layered clothing / accessories need **cage meshes** (inner + outer cage) so
  they deform with any body; see the Creator Docs cage mesh guide.
- Skin with max 4 influences per vertex; test extreme poses (`rbx_animate.py
  preview`) before upload.
