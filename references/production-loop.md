# Production loop: brief, build, independent review, refine

How to take an effect from idea to "validated" without fooling yourself. The
dragon benchmark (`benchmarks/dragon/`) followed it; its files are the worked
example of each step.

## Steps

1. **Brief first** (`templates/effect-brief.md`). Goal, visual identity
   (element, palette, shape language, value plan), a reference-fusion table
   (what technique comes from which source, and why), the timing table by
   frame, space, sound, Roblox rules and the **acceptance criteria**. The
   criteria are fixed now and never changed to make a score pass.
2. **Save the task prompt** (`templates/implementation-prompt.md`): the exact
   build steps and the tests that must pass before review.
3. **Hypothesis log** (`templates/hypothesis-log.md`). Every idea gets an ID,
   a test and a result. Wrong guesses stay in the log.
4. **Build in drafts.** Low-resolution stills of the beat frames, then a
   contact sheet. Look at every draft before rendering more. Typical draft
   costs on a 4-core CPU: a 960x540 still at 12 samples about 20 s; a full
   499-frame take at 768x432 and 10 samples about an hour.
5. **Self-checks** (automatic, before anyone reviews):
   - `rbx_sfx.py check` on every sound, `rbx_sfx.py sync` on the final MP4.
   - `tests/luau/run.sh` for the game code.
   - Pose checks for the animation (largest per-frame bone jump outside
     intended lunges).
6. **Independent review** (`templates/review-handoff.md`). A separate agent or
   person who did not build it gets the artifacts first (video, contact
   sheet, stills, code, test logs) and the brief, but not the builder's
   opinion of the work. They score with `references/quality-rubric.md` and
   list critical defects separately. Keep their review verbatim in
   `reviews/round-N.md`.
7. **Refine.** Fix the most important findings, log each change (what, why,
   which finding), re-run the self-checks, and send it back for another
   review.
8. **Stop rule.** Done when the score is at least 85/100 with no critical
   defects and every self-check passes, or after **4 full rounds**, whichever
   comes first. If round 4 still fails, report it as partially validated with
   the open findings; do not loosen the criteria.

## Honesty rules

- Never say a video was watched when only its title or description was seen.
- Never report a test, timing or number that was not produced by a command
  you can show.
- A simulated review (the builder scoring itself) is not an independent
  review; label it as a self-check.
- Engine behaviour that only Studio can show (bones, streaming, real
  performance) stays "not verified" until someone runs the Studio smoke test.

## Status words for the final report

| Status | Meaning |
|---|---|
| Validated | acceptance criteria met, independent review passed, tests pass |
| Partially validated | review passed or tests pass, but something needs a check that could not be run here (for example in Studio) |
| Blocked | a criterion cannot be met without something missing (assets, access, a tool) |
