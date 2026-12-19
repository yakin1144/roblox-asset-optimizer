# Optional runtime: Baku (headless Blender for agents)

[Baku](https://github.com/anomalyco/baku) (GPL-3.0) keeps a warm, headless
Blender 5.3 per named session. You script it in **Psychoscript** (bpy-style
JavaScript, no Python), with exact rollback and snapshots, GPU render workers
and QA commands. Use it when it's installed and the user wants fast,
iterative work on one scene. For the batch scripts in this skill (`*.py`), use
normal Blender: Baku does not run Python.

Install (the user runs this on their machine):
```sh
curl -fsSL https://anoma.ly/release/baku/cli/stable/install | sh      # Linux / macOS
irm https://anoma.ly/release/baku/cli/stable/install-ps1 | iex       # Windows PowerShell
```
It ships its own skill (`~/.local/share/baku/current/skills/baku`, Windows:
`%LOCALAPPDATA%\baku\current\skills\baku`) and an MCP server (`ba mcp --session NAME`).
Learn the commands from the tool itself: `ba guide`, `ba describe <command>`.

## Where it beats plain Blender for this skill

| Job | Baku command | Why |
|---|---|---|
| **Foot sliding / floating feet** across a whole clip | `await ba.spatial.clearance({pairs:[{a:"R15_Body",b:"Ground"}],frame_start:0,frame_end:30})` | Returns `worst_frame` and `failing_frames` in one call |
| **Limbs through the body / props** | `ba lint --frames 0:30 --step 2` or `ba.scene.overlaps({objects,exact:true})` | Ranks evaluated crossings per frame |
| **Four-angle QA sheet** without making cameras | `ba.render.contact_sheet({path,frames:[0,12,15,28],views:[...],preset:"workbench"})` | Hero, side silhouette, ground contact, close-up in one image |
| **Is the subject in frame / cropped?** | `ba.camera.project({objects:["Hero"],exact:true,occlusion:true})` | Framing check in under 1 s, no render |
| **Normal / AO bakes** for assets | `ba bake.maps --low HeroLow --high HeroHigh --maps '["normal","ao"]'` | GPU bake with coverage metrics |
| **Episode renders** | `ba render.sequence --background`, then `ba edit conform` | PNG shots + WAV into MP4 |
| **Cloth, rigid body, fluids** for cinematics | `bake.physics`, `rigid.solve`, `fluid.solve` | Capes, debris, magic liquid |
| **Undo when an edit goes wrong** | `snapshot.save` / `snapshot.restore`; a failed script rolls back | Safe experiments on a hero scene |

## Animation QA loop with Baku (after `rbx_animate.py generate`)

```sh
ba --session anim script --root /abs/work - <<'EOF'
await ba.session.open({path: '/abs/work/anims.blend'});
const rig = D.objects.get('R15_Rig');
rig.animation_data.action = D.actions.get('Walk');
const feet = await ba.spatial.clearance({pairs:[{a:'R15_Body', b:'Ground'}], frame_start:0, frame_end:30});
const sheet = await ba.render.contact_sheet({path:'/abs/work/walk_qa.png', frames:[0,8,15,23],
  views:[{location:[3,-4,1.5],target:[0,0,0.8]},{location:[4,0,0.8],target:[0,0,0.8]}], preset:'workbench'});
return {worst: feet.worst_frame, failing: feet.failing_frames, sheet: sheet.path};
EOF
ba --session anim session.shutdown
```
Then fix the flagged frames in Blender (or in the same session) and export with
`rbx_animate.py export` as usual.

Rules from Baku's own skill worth keeping: one `script` call per round, save
last, check `exitCode` and stop on the first failure, use absolute paths, and
shut down your own session when done.
