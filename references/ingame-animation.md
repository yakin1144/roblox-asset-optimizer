# In-game animations: Blender to Roblox Studio

## Rig rules (Roblox import requirements)

- **Bone names = R15 part names** (`LowerTorso`, `UpperTorso`, `Head`,
  `LeftUpperArm` ... `RightFoot`) so Studio maps them to Motor6Ds. Otherwise
  use Rig Type **Custom** in the importer.
- Root bone at **0,0,0** with **no vertex influences**. All bones and the armature
  object have **frozen transforms** (rotation 0, scale 1).
- At most **4 bone influences per vertex**. Every vertex bound to some bone.
- No bone may share a name with an exported object (the importer turns it into a Motor6D).
- **One animation per FBX.** Export each action separately.
- **Never animate HumanoidRootPart.** Physics owns it. Move the body with
  **LowerTorso** (the Roblox "Root" joint). The validator catches this.
- Joints only rotate and translate. Scale keys are ignored.
- Meshes: 20,000 triangles max each.

`rbx_animate.py rig` builds a rig that already follows all of these, with IK
legs (on by default), IK arms (off by default; set `ik_arms` = 1 on the
armature), pole targets, and FK/IK switches. Control bones are non-deform
and stripped at export.

### Using your own or a downloaded rig
Any rig works if its deform bones use the R15 names above. Popular free
options: the R15 FK/IK rig for Blender 4.0+, Dogu15 (mesh-deform R15), and
R6 IK+FK rigs. Run `rbx_animate.py validate --blend yourfile.blend` first.

Animations made for other skeletons (Mixamo, Unreal-mannequin style CC0 packs)
don't need a new rig: `rbx_retarget.py --rig rig.blend --source clip.fbx`
moves them onto this R15 rig (see `references/movement.md`).

## Blender FBX export settings (what the `export` command uses)

| Setting | Value |
|---|---|
| Selected objects | armature + skinned mesh |
| Object types | Armature, Mesh |
| Apply Scalings | FBX Units Scale |
| Add Leaf Bones | **off** |
| Only Deform Bones | on (drops IK/controls) |
| Bake Animation | on; NLA strips off; All Actions off; Force Start/End off; Simplify 0 |
| Path Mode | Copy + Embed Textures |
| Custom Properties | on |

The exporter samples every frame with constraints applied, so IK becomes plain
joint rotations.

## Studio import

1. Put an R15 rig in Workspace (Avatar tab, Rig Builder, Block R15 is the closest
   to the Blender rig; your own avatar works too).
2. **Avatar tab > Animation Editor**, select the rig.
3. **... menu > Import > From FBX Animation**, pick the file.
   - Rig Type: **R15** (or Custom)
   - Rest Pose: **Imported Rig**; try **Zeroed Rotations** if limbs twist
   - **Rig Scale** if the proportions differ (1 stud = 0.28 m)
4. Scrub it in the editor. The export defaults to `--forward Z`, which is right
   for the generated rig (it faces -Y in Blender). For a rig imported from Studio
   (facing +Y in Blender) use `--forward -Z`. If a clip leans the wrong way,
   it's this setting.
5. Set **Looping** for Idle/Walk/Run and the **Priority**: the export writes a
   suggestion in `animations.json` (Idle, Movement or Action).
6. Add animation events at the marker times from `animations.json`:
   right-click the timeline, Add Animation Event (e.g. `Hit`, `Footstep`, `ComboWindow`).
7. **Save**, then **Publish to Roblox** to get the asset ID.

Known issues: a multi-armature FBX loses the bones (export one armature); a root
bone on the floor instead of at the centre of gravity gives offsets; an
importer update in August 2026 broke some custom-rig imports, so check the
DevForum if a custom rig imports mangled.

## Which clips a game needs

Roblox's `Animate` script and Humanoid states expect separate clips:
`idle` (loop), `walk` (loop), `run` (loop), `jump` (short takeoff, about 9f),
`fall` (loop), plus your own `land`, `attack`, `hit` and emotes. `generate` makes
all of these (`Jump` is the long, cutscene-style version).

## Importing existing Roblox animations into Blender

`rbx_keyframes.py` reads `.rbxm` / `.rbxmx` files (packs, or KeyframeSequences
you saved from Studio with right-click > Save to File) with no Studio needed:
```bash
python rbx_keyframes.py list    "Boss Fight Starter Pack R15.rbxm"
python rbx_keyframes.py analyze ./my-packs --json stats.json     # timing stats
blender -b -P rbx_keyframes.py -- import pack.rbxm --rig rig.blend --out ref.blend --only "Battle Run,First Cut"
```
Imported clips land as actions on the R15 rig (FK; Roblox easing is mapped to
Blender interpolation; loops get Cycles modifiers; KeyframeMarkers become
timeline markers). Use them to study a pro clip frame by frame, as a base to
edit, or layered with your own keys. R6 clips can be listed and analysed but
not imported onto the R15 rig. Purchased packs keep their licence: edit them
for your own game, publish under the licensed account, and don't redistribute
the data.

## Playing animations (Luau)

```lua
-- LocalScript in StarterCharacterScripts
local humanoid = script.Parent:WaitForChild("Humanoid")
local animator = humanoid:WaitForChild("Animator")

local function load(id, priority, looped)
	local anim = Instance.new("Animation")
	anim.AnimationId = "rbxassetid://" .. id
	local track = animator:LoadAnimation(anim)
	track.Priority = priority
	track.Looped = looped
	return track
end

local attack = load(0000000, Enum.AnimationPriority.Action, false)

attack:GetMarkerReachedSignal("Hit"):Connect(function()
	-- deal damage here (validate on the server!)
	-- hit-stop: freeze for 3 frames
	attack:AdjustSpeed(0)
	task.delay(3 / 30, function() attack:AdjustSpeed(1) end)
end)

attack:Play(0.05)  -- 0.05s fade in: snappy
```

**Replace default walk/run/idle:** copy the `Animate` LocalScript from your
character in Play mode into StarterCharacterScripts, then swap the IDs in its
`walk`, `run` and `idle` StringValues.

**Fade times:** 0.05-0.1 s for attacks (snappy), 0.2-0.3 s for locomotion blends.

## Animation Graphs (Roblox, Nov 2026 full release)

For anything with many states (locomotion blends, combos, weapon stances),
use the **Animation Graph Editor** instead of hand-written track juggling:
- **State Machine** node: one state active at a time, with transitions on conditions.
  Combos go Swing1 to Swing2 to Swing3; the Idle to Swing2 path simply doesn't
  exist. An **(Any)** transition handles interrupts (e.g. holster when
  `IsEquipped == false`). Transition **Priority** values must be unique.
- **Expression** nodes: Luau-like math inside the graph, e.g. a blend weight
  `math.clamp((Speed + 0.5) / MaxSpeed, 0, 1)` or the condition `Speed > 5`.
- **One Shot** node + Trigger parameter: play a hit or emote over the base pose.
- Scripts only feed inputs: `track:SetParameter("Speed", speed)` every
  `Heartbeat`. Expressions can't read the workspace themselves.
- Humanoid states (jumping, dying) are still script-driven.

Typical locomotion: Idle, Walk and Run clips, then a Blend driven by a
`Speed` expression, inside a State Machine with Grounded/Airborne states
(Jump, Fall, Land), plus One Shots for attacks.
