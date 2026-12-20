# Implementation prompt (saved before the build)

Generated from `BRIEF.md` with `templates/implementation-prompt.md`. This is
the exact task the build followed; changes made after review are logged in
`HYPOTHESES.md` and `reviews/`.

---

**Role.** You are building a Roblox VFX/SFX benchmark on a real creature rig.
Use only the toolkit in this repository and assets it generates.

**Inputs.** A rigged dragon (FBX or GLB), its PBR texture folder, and its game
animation clips (.rbxm): Idle_Breathe, Roar, BreathCharge, BreathRelease,
BreathRecover, Evolve, AscendedIdle.

**Build steps.**

1. Stage the creature: `rbx_creature.py stage` (textures with the Roblox
   emissive formula, clips imported 1:1, sockets found and saved).
2. Sequence the clips with `rbx_creature.py sequence` using the timing table in
   the brief (Charge x0.6, Recover x0.75, 3-frame cut into Release).
3. Build the arena and camera with `benchmarks/dragon/build_scene.py`: frozen
   lake, boulder target 30 studs ahead, night sky, moon + rim + fill lights,
   one camera cut by constant keys (no motion-blur smear across cuts).
4. Write `fx_ice.json` for `rbx_fx3d.py`, one block per beat in the brief.
   Rules: every aura sprite has a negative ZOffset; every one-shot uses
   `emit` (Rate 0 + Emit); each beat pairs a sharp layer and a soft layer;
   beam = core + outer + glow with a tiled scrolling texture; crystals erupt
   with a travelling delay; everything that starts also ends.
5. Generate SFX with `rbx_sfx.py` and lay them on the cue sheet derived from
   the same frame numbers; run `rbx_sfx.py check` on every file.
6. Draft render: contact sheet of the beat frames at low resolution. Look at
   it. Fix what does not read. Then render the final MP4 with audio.
7. Roblox runtime: `luau/AuraKit.luau` (tiers from config, sockets on Bones,
   transition bursts, distance LOD, destroy) and the breath example
   (client VFX on markers, server validation). Run the Luau tests.

**Tests that must pass before review.**

- Contact sheet shows every phase at its frame (brief table).
- Largest head jump per frame outside the intended lunge below 0.5 studs.
- `rbx_sfx.py check`: no clipping, peaks at or below -1 dBFS, loops seamless.
- SFX onsets in the final MP4 within one frame of the cue sheet.
- Luau: unit tests pass; `luau-analyze` reports no errors in the modules.

**Review handoff.** Give the independent reviewer the artifacts first (MP4,
contact sheet, stills, Luau, test logs) and the brief, not this build's own
opinion of itself. Ask for the 100-point rubric and a separate list of
critical defects.

**Limits.** At most 4 build-review rounds. Do not change the acceptance
criteria to pass. Do not claim a test that was not run.
