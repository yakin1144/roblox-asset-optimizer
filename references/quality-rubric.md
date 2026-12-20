# Quality rubric (100 points)

Used by the independent reviewer in the production loop
(`references/production-loop.md`). Score what the artifacts show, not what the
builder says about them.

## Categories

| Category | Points | Full marks look like | Half marks look like |
|---|---|---|---|
| Visual impact and originality | 20 | strong focal moments, a look of its own (not a pack effect or a copy of a known game), memorable peaks | competent but generic, or peaks that do not stand out |
| Animation | 15 | clear anticipation, fast release, weighty follow-through; no pops, foot sliding or limbs through the body; effects sync with poses | readable but floaty, or visible pops / slides |
| VFX composition | 15 | layered (sharp + soft per beat), readable silhouette, value plan (brightest only at peaks), clean start and end of every effect | busy or muddy, layers fight, effects linger or pop off |
| SFX | 10 | layered transient / body / tail, lands on the frame, loops seamless, levels controlled (no clipping, sensible loudness) | right sounds but late, thin or clipping |
| Technical correctness | 15 | Roblox API used as documented, server-authoritative gameplay, no leaks, tests meaningful and passing | works in the demo but relies on undocumented behaviour, weak tests |
| Performance | 10 | particle counts and lights bounded, LOD, no per-frame property churn, cleanup verified | no LOD or unbounded spawns, but nothing pathological |
| Reproducibility and docs | 10 | one script or command list rebuilds the result; settings, sources and limits documented | partly manual, or docs out of date |
| Art direction | 5 | consistent palette, shape language and element identity across all tiers and beats | mostly consistent with a few off-palette or off-style pieces |

Score each category in whole points. A category that does not apply (for
example SFX for a silent still) is marked **N/A**; the total is then
normalised: `score = points earned / points available x 100`.

## Critical defects (listed separately)

Any one of these blocks acceptance, whatever the score:

- Gameplay decided by the client (damage, hits or targets taken from a client).
- An effect that never ends or a leak (instances, connections, timers left
  after cleanup).
- Breaks on load or errors at runtime in the shown path.
- A bundled asset that is not CC0 or self-made, or a copied distinctive effect.
- Hard flashing more than three times in one second (photosensitive risk).
- A key sound more than two frames off its visual hit in the final video.
- The subject's silhouette lost at a peak moment (unreadable).
- A claim in the docs or report that the artifacts contradict (a test, number
  or result that was not produced).

## Reviewer output format

```
Scores: visual 0-20, animation 0-15, composition 0-15, sfx 0-10 or N/A,
        technical 0-15, performance 0-10, reproducibility 0-10, art 0-5
Total: N / available -> normalised /100
Critical defects: none | list, each with the artifact and frame / file:line
Top 5 fixes, most important first, each with where to look
What works and must be kept
Reproduced: at least one finding re-checked, with the command and its output
```
