# Cutscenes (in game) and cinematic videos (rendered)

## In-game cutscenes: Blender camera to Roblox

1. In Blender, build the scene at Roblox scale. Import your map from Studio
   (select a model > right-click > Export Selection > .fbx/.obj), or block it out.
2. Add an **Empty named `CutsceneOrigin`** where a known Part will be in Roblox.
   Its green (+Y) arrow = the Part's front. Everything exports relative to it,
   so the cutscene works anywhere you put that Part.
3. Animate the camera. Pro tips: ease every move (no linear camera moves),
   use a Track To constraint on an Empty for clean framing, animate the focal
   length for push-ins, and add handheld noise (`rbx_cinematic.py setup --shake`)
   for action.
4. Put **timeline markers** on story beats (`explosion`, `dialogue1`).
   They become `MarkerReached` events in game.
5. Animate characters with `rbx_animate.py` on the same timeline and export them
   as animations. Start them from the cutscene markers so everything stays in sync.
6. Export:
   ```bash
   blender -b scene.blend -P rbx_cutscene.py -- --name Intro --out ./cutscenes --objects Door,Boss
   ```
7. Studio: right-click **ReplicatedStorage > Insert from File >** `Intro.rbxmx`.
8. LocalScript:
   ```lua
   local RS = game:GetService("ReplicatedStorage")
   local CutscenePlayer = require(RS.Intro.CutscenePlayer)
   local cs = CutscenePlayer.new(require(RS.Intro.Data))
   cs.MarkerReached:Connect(function(name)
   	if name == "explosion" then
   		-- particles, sound, camera shake, start a character animation...
   	end
   end)
   cs:Play({
   	relativeTo = workspace.CutsceneOrigin.CFrame,
   	letterbox = true, skippable = true, hideCoreGui = true,
   	objects = { Door = workspace.Door, Boss = workspace.Boss },
   })
   cs.Completed:Wait()
   ```

How it plays: per-frame CFrames and FOV are interpolated every render frame,
so 30 fps data plays smoothly at 60/120/240 Hz. Long cutscenes are split into
chunk modules automatically. When it finishes or is skipped, the camera type,
subject and FOV are restored.

**Multiplayer:** fire a RemoteEvent from the server, play it on each client,
and anchor or freeze the players' characters during it.

### Pro cutscene checklist
- [ ] Letterbox bars and hidden HUD
- [ ] Skippable (players replay games; never trap them)
- [ ] Sound design synced via markers (whoosh on cuts, impacts on hits)
- [ ] First frame matches the player's camera, or fade from black
- [ ] Keep it short: 5-20 s in game; long story scenes in chapters

## Cinematic videos: Roblox-style episodes rendered in Blender

```bash
# 1. look + format (once per file)
blender -b ep1.blend -P rbx_cinematic.py -- setup --preset youtube --subject Hero --shake 0.3
# 2. shots, each bound to a marker so cuts happen automatically
blender -b ep1.blend -P rbx_cinematic.py -- shot --type wide   --subject Hero --start 1   --end 72
blender -b ep1.blend -P rbx_cinematic.py -- shot --type close  --subject Hero --start 73  --end 120
blender -b ep1.blend -P rbx_cinematic.py -- shot --type orbit  --subject Hero --start 121 --end 200 --orbit 120
# 3. draft render at 50% to check, then final
blender -b ep1.blend -P rbx_cinematic.py -- render --out draft.mp4 --percent 50
blender -b ep1.blend -P rbx_cinematic.py -- render --out ep1.mp4 --audio voice_and_music.wav --best
```

Presets: `youtube` 1920x1080, `4k`, `shorts` 1080x1920, `square`.
Engine: EEVEE (fast, GPU) by default, `--engine cycles` for final hero shots.

**Getting real characters into Blender:** in Studio, select your avatar or
model, right-click, **Export Selection** to .fbx, then import into Blender.
For animating, use an R15 rig (`rbx_animate.py rig`, or a community IK rig)
and parent or bind the exported avatar meshes to its bones.

**Episode production order:** script, then voice record, then storyboard
(stills per shot), then **animatic** (blocked poses + voice, timed), then
animation, then lighting, then render, then edit/sound/captions. Lock timing at
the animatic stage; changing it after animation is expensive.
