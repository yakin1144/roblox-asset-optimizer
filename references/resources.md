# Learning resources, tools and free assets

Checked December 2026. Licences change: confirm on the source page before
shipping, and keep the credit lines in `assets/CREDITS.md` up to date.

**Bundling rule for this skill:** only assets that allow redistribution (CC0,
or our own generated output) live in `assets/`. Everything else is linked, and
the user downloads it themselves.

## Official Roblox docs (always current; read these first)

- Particle emitters: https://create.roblox.com/docs/effects/particle-emitters
- Beams: https://create.roblox.com/docs/effects/beams · Trails: https://create.roblox.com/docs/effects/trails
- Intro to VFX art curriculum: https://create.roblox.com/docs/tutorials/curriculums/artist
- Audio API: https://create.roblox.com/docs/audio/objects · effects: https://create.roblox.com/docs/audio/effects · importing: https://create.roblox.com/docs/audio/assets
- Character Controller Library: https://create.roblox.com/docs/characters/character-controller-library (custom abilities: .../custom-abilities)
- Procedural animation: https://create.roblox.com/docs/animation/procedural-animation · IK: https://create.roblox.com/docs/animation/inverse-kinematics
- Texture specs: https://create.roblox.com/docs/art/modeling/texture-specifications · PBR: https://create.roblox.com/docs/art/modeling/surface-appearance
- The docs source is public on GitHub (handy for offline reading/grepping): https://github.com/Roblox/creator-docs

## Community tutorials worth studying

| Topic | Link | Take-away |
|---|---|---|
| Anime/fighting VFX scripting (SushiScripter, DevForum) | https://devforum.roblox.com/t/full-beginners-guide-on-scripting-animefighting-vfxvisual-effects-part-1/1610853 | Server decides the hit, `FireAllClients` spawns VFX on every client; server-side debounce; per-target hit markers |
| Advanced impact frames (DevForum) | https://devforum.roblox.com/t/advanced-impact-frames/2468478 | ColorCorrection + lighting swaps + Highlights; plan 2-3 frames |
| Animated slash effects in Blender only | https://devforum.roblox.com/t/how-to-make-animated-slash-effects-with-only-blender/1794034 | Model the crescent, render frames, pack to a flipbook |
| Particle flipbooks release notes | https://devforum.roblox.com/t/particles%E2%80%99-flipbook-release/2029388 | Layout/mode details straight from the engineers |
| Using the physics character controllers | https://devforum.roblox.com/t/how-to-actually-use-robloxs-physics-character-controllers/3092097 | ControllerManager tuning in practice |
| CCL full release announcement | https://devforum.roblox.com/t/full-release-the-future-of-character-movement-character-controller-library/4565267 | What's in, what's coming, known gaps |
| A simple guide to the Audio API | https://devforum.roblox.com/t/a-simple-guide-to-the-audio-api/3132049 | Wiring patterns |
| VFX tag on DevForum | https://devforum.roblox.com/tag/particles | Latest community showcases and breakdowns |

Video learning: search YouTube for "Roblox VFX tutorial" + the effect name
(slash, aura, impact frame, mesh VFX) and prefer videos from the last two
years, since flipbooks (2022), the Audio API (2024) and the CCL (2026) changed
best practice. Study pro effects frame by frame: record your screen and step
through in a video player; count frames per phase against `vfx.md` section 1.

## Other agent skills we learned from

- brockmartin/roblox-game-skill (router + `references/animation-vfx.md`, Luau
  patterns): https://github.com/brockmartin/roblox-game-skill
- Skill directory with Roblox entries: https://skills.sh (search "roblox")

## Tools

| Tool | For | Cost |
|---|---|---|
| Blender | Modelling, rigging, sims for flipbooks, rendering | Free |
| This repo: `rbx_vfx.py`, `rbx_sfx.py`, `rbx_retarget.py` | Flipbooks, SFX, retargeting | Free (MIT) |
| EmberGen (JangaFX) | Real-time fire/smoke/explosion flipbooks | Paid |
| Krita / GIMP / Photopea | Hand-drawn frames, texture painting | Free |
| Audacity | Edit, trim, normalise, layer audio | Free |
| jsfxr / Bfxr / ChipTone | Retro SFX generators in the browser | Free |
| Roblox Animation Editor + Curve Editor + Animation Capture | In-Studio animation, mocap from video | Free |
| Roblox Blender plugin | Mesh sync Blender -> Studio | Free (official) |
| Moon Animator 2 (community plugin) | Advanced in-Studio animation | Check the plugin page |

## Free asset libraries

| Source | What | Licence | Bundled here? |
|---|---|---|---|
| Kenney Particle Pack https://kenney.nl/assets/particle-pack | 80 particle sprites | CC0 | **Yes**: `assets/vfx/kenney-particle-pack/` |
| Kenney audio packs (Impact, Interface, RPG, Sci-fi sounds) https://kenney.nl/assets?q=audio | Game SFX | CC0 | Link (download from kenney.nl) |
| ParticleFX Studio free Roblox VFX pack https://particlefx.studio/roblox/free-vfx-pack | 24 Roblox-ready flipbooks | Free to use in games; no resale/reupload of the pack | Link only |
| CodeManu VFX Free Pack https://codemanu.itch.io/vfx-free-pack | Flipbook effects | CC BY 4.0 (credit "Free VFX Asset Pack by CodeManu") | Link |
| Brackeys VFX bundle https://brackeysgames.itch.io/brackeys-vfx-bundle | Textures + effect sources | See itch page | Link |
| Quaternius Universal Animation Library https://quaternius.com/packs/universalanimationlibrary.html | 120+ humanoid animations (free portion + paid Pro/Source) | CC0 | Link; retarget with `rbx_retarget.py` |
| Mixamo https://www.mixamo.com | Mocap animations + auto-rigger | Free to use in projects; don't redistribute raw files | Link; retarget with `rbx_retarget.py` |
| Poly Haven https://polyhaven.com | PBR textures, HDRIs, models | CC0 | Link |
| ambientCG https://ambientcg.com | PBR materials | CC0 | Link |
| OpenGameArt https://opengameart.org | Mixed sprites/SFX/music | Per asset (CC0, CC-BY, GPL...) | Link; check each |
| Freesound https://freesound.org | Field recordings, foley | Per sound (filter by CC0) | Link |
| Sonniss GDC Game Audio Bundle https://sonniss.com/gameaudiogdc | Tens of GB of pro SFX | Royalty-free use in projects; no redistribution as a library | Link |
| Roblox Creator Store (Toolbox > Audio) | 100,000+ licensed SFX and music | Free inside Roblox only | Use by asset ID |
