# Implementation prompt: <name>

Saved before the build, generated from the brief. Changes made after review
go to the hypothesis log and `reviews/`, not into this file. Example:
`benchmarks/dragon/PROMPT.md`.

---

**Role.** You are building <effect> for <game moment>. Use only this toolkit
and assets it generates (or CC0 assets listed in `assets/CREDITS.md`).

**Inputs.** <rig / model, textures, clips, references>

**Build steps.**
1. Stage: ...
2. Sequence / animate: ...
3. Scene and camera: ...
4. Effects spec (one block per beat in the brief). Rules: ...
5. Sound: presets, cue sheet from the same frames, `rbx_sfx.py check`.
6. Drafts: contact sheet of the beat frames. Look, fix, then render.
7. Game code: config, client cosmetics, server validation, tests.

**Tests that must pass before review.**
- ...

**Review handoff.** Artifacts first, brief second, no self-assessment.
Rubric: `references/quality-rubric.md`.

**Limits.** At most 4 build-review rounds. Do not change the acceptance
criteria. Do not claim a test that was not run.
