# Review handoff: <name>, round <N>

Give this to a reviewer who did not build the work (a separate agent or a
person). Do not include the builder's opinion of the result.

## Artifacts (look at these first)
- Video: <path> (fps, length, resolution)
- Contact sheet with frame numbers: <path>
- Stills: <paths>
- Game code: <paths>
- Test and QC logs: <paths>

## Then read
- The brief and its acceptance criteria: <path>
- The rubric: `references/quality-rubric.md`

## Instructions
1. Score every rubric category; mark N/A where a category does not apply and
   normalise.
2. List critical defects separately, each with file:line or frame.
3. Give the top 5 fixes, most important first, and what must be kept.
4. Check claims against the artifacts: flag anything the docs say that the
   files do not show.
5. Reproduce at least one finding yourself (re-run a test, check or
   measurement, or extract and inspect a frame) and show the command and
   what it printed.
6. Do not edit any files.
