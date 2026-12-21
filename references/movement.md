# Character movement and animation hookup

Sources: Roblox Creator Docs (Character Controller Library, custom abilities,
procedural animation, inverse kinematics, adaptive animation), the Humanoid and
IKControl API reference, and DevForum controller threads (see `resources.md`).

## 1. Pick the movement system

| | Classic `Humanoid` + `luau/MovementKit.luau` | Character Controller Library (CCL) |
|---|---|---|
| Status | Stable, every game uses it | Full release April 2026 (AvatarAbilities + ControllerManager); becoming the default in templates |
| How | Client LocalScript sets velocities / states | Abilities as data (`AbilityDefinition`): labels, sensors, timed labels, client prediction + server authority |
| Best for | Existing games, quick prototypes, obbies, simulators | New projects, competitive games, many interacting abilities |
| Enable | nothing | Avatar Settings > Movement > Character Controller Library (Beta Features toggle while in beta) |

## 2. MovementKit (classic Humanoid)

`luau/MovementKit.luau`: sprint (FOV boost), dash (eased burst, air-dash
limit), double jump, wall jump, slide (camera dips), coyote time, jump
buffering, strafe camera tilt, landing callback with fall speed. Keyboard,
gamepad and touch buttons via ContextActionService.

```lua
-- StarterPlayer > StarterCharacterScripts > LocalScript
local RS = game:GetService("ReplicatedStorage")
local MovementKit = require(RS.MovementKit)
local VFXKit = require(RS.VFXKit)
MovementKit.start(script.Parent, {
	sprintSpeed = 26, dashSpeed = 70, extraJumps = 1,
	animations = { Dash = "rbxassetid://...", Slide = "rbxassetid://...", DoubleJump = "rbxassetid://..." },
	onDash = function() VFXKit.fovKick(8) end,
	onLand = function(speed) if speed > 60 then VFXKit.shake(0.4, 0.25) end end,
})
```

Feel numbers that work (Roblox default WalkSpeed is 16 studs/s):

| Move | Value |
|---|---|
| Walk / sprint | 16 / 24-28 studs/s; FOV +6-10 when sprinting |
| Dash | 60-80 studs/s peak, 0.15-0.2 s, ease out to run speed, cooldown 0.6-1.0 s |
| Double jump | vertical 45-55 studs/s (default jump ~50), 1 extra jump |
| Coyote time / jump buffer | 0.1-0.15 s each |
| Wall jump | push 35-45 studs/s away from the wall + normal jump height |
| Slide | 35-40 studs/s decaying over 0.5-0.6 s, camera -1.4 studs |

The client owns its character physics, so velocities set on the client
replicate. For competitive games, validate max speed on the server.

## 3. CCL custom ability (from the Creator Docs example)

```lua
-- ReplicatedStorage/CustomAbilities/Dash (ModuleScript)
local AvatarAbilities = require("@rbx/AvatarAbilities")
local Sensor = AvatarAbilities.Identifiers.Sensor
local All, Not = AvatarAbilities.Rule.All, AvatarAbilities.Rule.Not

local Dash: AvatarAbilities.AbilityDefinition = {
	Name = "Dash",
	Labels = { "Dashing" },
	StartsWhen = All(Sensor.Ground, Not("DashCooldown")),
	RunsWhile = "DashWindow",
	Input = { InputName = "Dash", Mode = "Press", ActionSlot = 5 },
	TimedLabels = { OnStart = { DashWindow = 0.2 }, OnStop = { DashCooldown = 1.0 } },
}
function Dash.OnStart(managerCtx, abilityCtx)
	local root = managerCtx.AbilityOwner.PrimaryPart
	if root then
		root:ApplyImpulse(managerCtx.RootLookVector * 80 * root.AssemblyMass)
	end
end
return Dash
```
```lua
-- ServerScriptService/RegisterCustomAbilities
local AvatarAbilities = require("@rbx/AvatarAbilities")
local CUSTOM = { game.ReplicatedStorage.CustomAbilities.Dash }
local function onCharacter(char)
	local mgr = AvatarAbilities.waitForAbilityManager(char, 10)
	if not mgr then return end
	for _, m in CUSTOM do mgr:AddAbility(m) end
end
game.Players.PlayerAdded:Connect(function(p)
	p.CharacterAdded:Connect(onCharacter)
	if p.Character then task.spawn(onCharacter, p.Character) end
end)
```
Rules: callbacks (`OnSetup/OnStart/OnUpdate/OnStop/OnTeardown`) run on both the
predicted client and the server, so keep them deterministic and **never
yield** (no `task.wait`, `WaitForChild`, `Destroy`). Set attributes and react in
a normal script for VFX/SFX. Tune built-ins with
`AvatarAbilities.extendAbility(Identifiers.Ability.Jumping, { Configuration = { JumpHeight = 12 } })`
and an `AbilityManagerCharacterConfig` ModuleScript in ReplicatedStorage.
Sensors: `Ground`, `IsMoving`, `MoveInput`, `Ceiling`, `Climb`, `Water`,
`WaterSurface`, `Sit`, `Tipped`, `Tool`, `LookDirectionInput`. Controllers
(`GroundController`: `MoveSpeedFactor`, `TurnSpeedFactor`, `AccelerationTime`,
`DecelerationTime`, `Friction`; `AirController`: `MaintainLinearMomentum`,
`MoveMaxForce`) tune the physics feel. `Humanoid:MoveTo` is not supported
under CCL; check the docs page for the current API, it is still moving.

## 4. Animations that match the movement

Replace the default `Animate` script IDs (copy it from your character in Play
mode into StarterCharacterScripts, then edit its StringValues) or play your own
tracks:

| State | Clip | Priority | Notes |
|---|---|---|---|
| Idle | loop 2-4 s | Idle | subtle breathing; 2-3 variants for long idles |
| Walk / Run | loop ~16 f run, ~32 f walk | Movement | match stride to speed: `track:AdjustSpeed(speed / authoredSpeed)` to kill foot sliding |
| Sprint | loop | Movement | more lean, bigger arm swing |
| Jump / Fall / Land | 3 clips | Movement/Action | short takeoff (3 f), looping fall, land 6-10 f scaled by fall speed |
| Dash / Slide / Roll | one-shot | Action | enter pose in 1-2 frames |
| Attack / Hit | one-shot | Action-Action4 | markers `Hit`, `SwingStart`, `SwingEnd` for VFX/SFX/hitbox |

- `rbx_animate.py generate` makes these clips; `rbx_retarget.py` brings in
  free mocap (Mixamo, CC0 packs) onto the same R15 rig.
- Blend: `track:Play(0.1)` fade-in, `Stop(0.15)`. Use the **Animation Graph
  Editor** (see `ingame-animation.md`) for state machines and blend spaces
  instead of juggling tracks in code.
- **Adaptive Animation**: custom-proportion characters imported as Custom rigs
  get `HumanoidRigDescription` + `DigitsRigDescription`, so any R15 animation
  plays on them (Avatar tab > Adaptive Animation > Create; map the 15 joints).

## 5. Procedural layers (`luau/ProceduralAnim.luau`)

Small runtime offsets on top of keyframes, which make movement feel physical:
- `lean`: roll into turns, pitch with acceleration (writes the LowerTorso Root
  joint `Transform`).
- `lookAt`: head/chest follow the camera or a target (`IKControl` LookAt,
  Weight 0.6, SmoothTime 0.12).
- `footPlant`: feet stick to slopes/stairs when idle (`IKControl` Position per
  leg, faded out while moving).

Timing rule (Creator Docs, procedural animation): write offsets to joint
`Transform` after the Animator and before physics: inside
`RunService:BindToSimulation()` when `Workspace.UseFixedSimulation` is on (skip
frames where `Animator.EvaluationThrottled`), otherwise `RunService.Stepped`.
Multiply onto the pose (`joint.Transform *= offset`), never replace it, and
never move rig Attachments per frame.

IKControl types: `Transform` (6-DoF), `Position`, `Rotation`, `LookAt`.
Required: `Type`, `EndEffector`, `Target`, `ChainRoot`; optional `Pole`
(bend direction), `Weight` 0-1, `SmoothTime`, `Priority`. Must live under a
Humanoid or AnimationController that has an Animator.

## 6. Camera feel (pairs with movement)

- Sprint FOV +8 (0.25 s ease), dash FOV kick +8 then settle (0.35 s).
- Strafe roll 2-3 degrees; landing dip: CameraOffset -0.4 then back in 0.2 s.
- Shake only on impacts, never on every footstep.
- Respect motion sickness: offer a settings toggle to disable shake/tilt.
