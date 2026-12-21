# Benchmarks

Real-asset tests of the toolkit. Each one has a brief written before the
build, a saved prompt, a hypothesis log, generators, a `make.sh` that rebuilds
it, and the independent reviews.

| Benchmark | What it proves | Files |
|---|---|---|
| `dragon/` | creature tiers (Hatchling, Awakened, Ascended), a frost breath with all 8 phases, an 8-phase evolution and synced SFX on a production dragon rig with its own game clips; the game version (`examples/dragon-breath/`) shares the phases, timing, palette, beam layers and emitters, and `dragon/README.md` lists what is render-only | `README.md`, `BRIEF.md`, `PROMPT.md`, `HYPOTHESES.md`, `beats.json`, `build_scene.py`, `make_fx.py`, `make_sfx.py`, `make.sh`, `reviews/` |
| `lava-fireball/` | the same pipeline on a second rig (glTF, vertex colours only), another element (fire) and another ability type (a projectile with a blast); game version in `examples/dragon-fireball/` | `README.md`, `beats.json`, `scene.py`, `make_fx.py`, `make_sfx.py`, `make.sh`, `reviews/` |

```bash
DRAGON=/path/to/IceDragon BLENDER=/path/to/blender benchmarks/dragon/make.sh
DRAGON=/path/to/LavaDragon BLENDER=/path/to/blender benchmarks/lava-fireball/make.sh
```

The creatures themselves (meshes, textures, clips) belong to their game and
are not in this repository; each `make.sh` takes its folder as `DRAGON=...`.
Renders of them are not committed either.

## Baseline (the skill before this work, commit 7d1c9a2)

Run on the same dragon and logged before any change:

| Test | Result |
|---|---|
| Aura effect | none in the effect list; closest were generic flame, orb, lightning and ring sheets |
| Import the dragon's game clips onto its `.fbx` rig | failed: `File format is not supported` (the importer only opened `.blend` files) |
| Dragon sounds | only generic presets (charge, laser, explosion); no roar, beam, frost or loop presets; no loudness, loop or sync checks |
| Render at `--percent 33` | encode failed on an odd frame size (633x356) |
| Roblox runtime for tiers or abilities | none (no tier glow, sockets, LOD or server-side ability code) |

## Reproducibility check

`STOP=bake make.sh` was run from scratch into an empty folder and compared
with the files the benchmark was built from: `sockets.json`, `fx_ice.json`,
the clip timeline, the cue sheet, the QC report and the soundtrack were
byte-identical. The cue mixer later gained a true-peak ceiling, which changed
the soundtrack by about -75 dBFS RMS (found by the round 3 reviewer); the ice
soundtrack was re-mixed at that version for round 4, and `make_sfx.py` run
again into an empty folder gives a byte-identical `soundtrack.wav`
(checked 2026-12-21).
