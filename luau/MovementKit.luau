--!nonstrict
-- MovementKit: responsive character movement for the classic Humanoid.
-- Sprint, dash, double jump, wall jump, slide, plus the invisible "game feel"
-- helpers players notice only when they're missing: coyote time and jump
-- buffering. Works on keyboard, gamepad and touch (ContextActionService).
--
-- Put this ModuleScript in ReplicatedStorage and start it from a LocalScript in
-- StarterPlayer > StarterCharacterScripts:
--
--   local MovementKit = require(game.ReplicatedStorage.MovementKit)
--   MovementKit.start(script.Parent, {
--       animations = { Dash = "rbxassetid://...", Slide = "rbxassetid://..." },
--       onDash = function(dir) VFXKit.fovKick(8) end,
--   })
--
-- The client owns its character's physics, so these moves replicate on their
-- own. For competitive games, sanity-check speed on the server.
--
-- New projects can use Roblox's Character Controller Library instead (custom
-- abilities with labels, sensors and client prediction). See
-- references/movement.md for the CCL version of the dash.

local ContextActionService = game:GetService("ContextActionService")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

export type Config = {
	walkSpeed: number?,
	sprintSpeed: number?,
	sprintFovBoost: number?,
	dashSpeed: number?,
	dashTime: number?,
	dashCooldown: number?,
	airDashes: number?, -- dashes allowed per airtime
	extraJumps: number?, -- 1 = double jump
	extraJumpPower: number?, -- vertical speed (studs/s) of the extra jump
	coyoteTime: number?, -- seconds after leaving a ledge you can still jump
	jumpBuffer: number?, -- seconds a jump press is remembered before landing
	wallJump: boolean?,
	wallJumpPush: number?,
	slideSpeed: number?,
	slideTime: number?,
	cameraTilt: number?, -- degrees of roll when strafing; 0 to disable
	animations: { [string]: string }?, -- Dash, Slide, DoubleJump, WallJump, Sprint
	keys: { [string]: { Enum.KeyCode | Enum.UserInputType } }?,
	onDash: ((dir: Vector3) -> ())?,
	onJump: ((kind: string) -> ())?, -- "double" | "wall" | "coyote" | "buffered"
	onSlide: (() -> ())?,
	onLand: ((fallSpeed: number) -> ())?,
}

local DEFAULTS = {
	walkSpeed = 16,
	sprintSpeed = 26,
	sprintFovBoost = 8,
	dashSpeed = 70,
	dashTime = 0.18,
	dashCooldown = 0.8,
	airDashes = 1,
	extraJumps = 1,
	extraJumpPower = 48,
	coyoteTime = 0.12,
	jumpBuffer = 0.12,
	wallJump = true,
	wallJumpPush = 38,
	slideSpeed = 38,
	slideTime = 0.55,
	cameraTilt = 2.5,
}

local DEFAULT_KEYS = {
	Sprint = { Enum.KeyCode.LeftShift, Enum.KeyCode.ButtonL3 },
	Dash = { Enum.KeyCode.Q, Enum.KeyCode.ButtonX },
	Slide = { Enum.KeyCode.C, Enum.KeyCode.LeftControl, Enum.KeyCode.ButtonB },
}

local MovementKit = {}

function MovementKit.start(character: Model, userCfg: Config?)
	local cfg: any = table.clone(DEFAULTS)
	for k, v in (userCfg or {}) :: any do
		cfg[k] = v
	end
	local keys = cfg.keys or DEFAULT_KEYS

	local humanoid = character:WaitForChild("Humanoid") :: Humanoid
	local root = character:WaitForChild("HumanoidRootPart") :: BasePart
	local animator = humanoid:WaitForChild("Animator") :: Animator
	local camera = Workspace.CurrentCamera
	local baseFov = camera.FieldOfView

	local tracks: { [string]: AnimationTrack } = {}
	for name, id in (cfg.animations or {}) :: { [string]: string } do
		local a = Instance.new("Animation")
		a.AnimationId = id
		local tr = animator:LoadAnimation(a)
		tr.Priority = if name == "Sprint" then Enum.AnimationPriority.Movement else Enum.AnimationPriority.Action
		tracks[name] = tr
	end
	local function playAnim(name: string, fade: number?)
		local tr = tracks[name]
		if tr then
			tr:Play(fade or 0.08)
		end
	end

	humanoid.WalkSpeed = cfg.walkSpeed

	-- state
	local sprinting, sliding, dashing = false, false, false
	local lastDash = -math.huge
	local jumpsUsed, airDashesUsed = 0, 0
	local leftGroundAt = -math.huge
	local jumpedSinceGround = false
	local jumpPressedAt = -math.huge
	local peakFallSpeed = 0

	local rayParams = RaycastParams.new()
	rayParams.FilterType = Enum.RaycastFilterType.Exclude
	rayParams.FilterDescendantsInstances = { character }

	local function grounded(): boolean
		return humanoid.FloorMaterial ~= Enum.Material.Air
	end

	local function flatDir(): Vector3
		local md = humanoid.MoveDirection
		if md.Magnitude > 0.1 then
			return Vector3.new(md.X, 0, md.Z).Unit
		end
		local lv = root.CFrame.LookVector
		return Vector3.new(lv.X, 0, lv.Z).Unit
	end

	local fovTween: Tween? = nil
	local function setFov(target: number, t: number)
		if fovTween then
			fovTween:Cancel()
		end
		fovTween = TweenService:Create(camera, TweenInfo.new(t, Enum.EasingStyle.Sine, Enum.EasingDirection.Out), {
			FieldOfView = target,
		})
		;(fovTween :: Tween):Play()
	end

	-- Sprint ------------------------------------------------------------
	local function setSprint(on: boolean)
		if sprinting == on then
			return
		end
		sprinting = on
		humanoid.WalkSpeed = if on then cfg.sprintSpeed else cfg.walkSpeed
		setFov(baseFov + (if on then cfg.sprintFovBoost else 0), 0.25)
		local tr = tracks.Sprint
		if tr then
			if on then
				tr:Play(0.2)
			else
				tr:Stop(0.2)
			end
		end
	end

	-- Dash --------------------------------------------------------------
	local function dash()
		local now = os.clock()
		if dashing or sliding or now - lastDash < cfg.dashCooldown then
			return
		end
		if not grounded() then
			if airDashesUsed >= cfg.airDashes then
				return
			end
			airDashesUsed += 1
		end
		lastDash, dashing = now, true
		local dir = flatDir()
		playAnim("Dash")
		if cfg.onDash then
			cfg.onDash(dir)
		end
		local t0 = os.clock()
		local conn: RBXScriptConnection
		conn = RunService.Heartbeat:Connect(function()
			local k = (os.clock() - t0) / cfg.dashTime
			if k >= 1 or humanoid.Health <= 0 then
				conn:Disconnect()
				dashing = false
				return
			end
			-- ease out: fast start, settles into normal run speed
			local speed = cfg.dashSpeed * (1 - k) ^ 2 + humanoid.WalkSpeed * k
			local v = root.AssemblyLinearVelocity
			root.AssemblyLinearVelocity = dir * speed + Vector3.new(0, math.max(v.Y, -5), 0)
		end)
	end

	-- Slide ------------------------------------------------------------
	local function slide()
		if sliding or dashing or not grounded() or humanoid.MoveDirection.Magnitude < 0.1 then
			return
		end
		sliding = true
		local dir = flatDir()
		playAnim("Slide")
		if cfg.onSlide then
			cfg.onSlide()
		end
		TweenService:Create(humanoid, TweenInfo.new(0.12), { CameraOffset = Vector3.new(0, -1.4, 0) }):Play()
		local t0 = os.clock()
		local conn: RBXScriptConnection
		conn = RunService.Heartbeat:Connect(function()
			local k = (os.clock() - t0) / cfg.slideTime
			if k >= 1 or not grounded() then
				conn:Disconnect()
				sliding = false
				local tr = tracks.Slide
				if tr then
					tr:Stop(0.15)
				end
				TweenService:Create(humanoid, TweenInfo.new(0.2), { CameraOffset = Vector3.zero }):Play()
				return
			end
			local speed = cfg.slideSpeed * (1 - k) + humanoid.WalkSpeed * k * 0.5
			local v = root.AssemblyLinearVelocity
			root.AssemblyLinearVelocity = dir * speed + Vector3.new(0, v.Y, 0)
		end)
	end

	-- Jumps: coyote, buffer, double, wall --------------------------------
	local function wallNormal(): Vector3?
		local origin = root.Position
		for _, d in { root.CFrame.LookVector, -root.CFrame.LookVector, root.CFrame.RightVector, -root.CFrame.RightVector } do
			local hit = Workspace:Raycast(origin, d * 2.6, rayParams)
			if hit and math.abs(hit.Normal.Y) < 0.3 then
				return hit.Normal
			end
		end
		return nil
	end

	local function doJump(kind: string, vertical: number?, push: Vector3?)
		local v = root.AssemblyLinearVelocity
		local horiz = Vector3.new(v.X, 0, v.Z) + (push or Vector3.zero)
		root.AssemblyLinearVelocity = horiz + Vector3.new(0, vertical or cfg.extraJumpPower, 0)
		humanoid:ChangeState(Enum.HumanoidStateType.Jumping)
		jumpedSinceGround = true
		if kind == "double" then
			playAnim("DoubleJump", 0.05)
		elseif kind == "wall" then
			playAnim("WallJump", 0.05)
		end
		if cfg.onJump then
			cfg.onJump(kind)
		end
	end

	local jumpConn = UserInputService.JumpRequest:Connect(function()
		local now = os.clock()
		if grounded() then
			return -- the Humanoid does a normal jump itself
		end
		jumpPressedAt = now
		local state = humanoid:GetState()
		if state ~= Enum.HumanoidStateType.Freefall and state ~= Enum.HumanoidStateType.Jumping then
			return
		end
		if not jumpedSinceGround and now - leftGroundAt <= cfg.coyoteTime then
			jumpPressedAt = -math.huge
			local v0 = if humanoid.UseJumpPower
				then humanoid.JumpPower
				else math.sqrt(2 * Workspace.Gravity * humanoid.JumpHeight)
			doJump("coyote", v0)
			return
		end
		if cfg.wallJump then
			local n = wallNormal()
			if n then
				jumpPressedAt = -math.huge
				doJump("wall", cfg.extraJumpPower, n * cfg.wallJumpPush)
				return
			end
		end
		if jumpsUsed < cfg.extraJumps then
			jumpsUsed += 1
			jumpPressedAt = -math.huge
			doJump("double")
		end
	end)

	local stateConn = humanoid.StateChanged:Connect(function(_, new)
		if new == Enum.HumanoidStateType.Freefall or new == Enum.HumanoidStateType.Jumping then
			if leftGroundAt < 0 or new == Enum.HumanoidStateType.Jumping then
				leftGroundAt = os.clock()
			end
			if new == Enum.HumanoidStateType.Jumping then
				jumpedSinceGround = true
			end
		elseif new == Enum.HumanoidStateType.Landed or new == Enum.HumanoidStateType.Running then
			if new == Enum.HumanoidStateType.Landed and cfg.onLand then
				cfg.onLand(peakFallSpeed)
			end
			jumpsUsed, airDashesUsed, peakFallSpeed = 0, 0, 0
			jumpedSinceGround = false
			leftGroundAt = -1
			-- jump buffer: pressed just before touching down -> jump now
			if os.clock() - jumpPressedAt <= cfg.jumpBuffer then
				jumpPressedAt = -math.huge
				humanoid:ChangeState(Enum.HumanoidStateType.Jumping)
				if cfg.onJump then
					cfg.onJump("buffered")
				end
			end
		end
	end)

	-- Per-frame: fall speed tracking + camera tilt ----------------------
	local tilt = 0
	RunService:BindToRenderStep("MovementKitTilt", Enum.RenderPriority.Camera.Value + 2, function(dt)
		local vy = root.AssemblyLinearVelocity.Y
		if vy < -peakFallSpeed then
			peakFallSpeed = -vy
		end
		if cfg.cameraTilt > 0 then
			local side = humanoid.MoveDirection:Dot(camera.CFrame.RightVector)
			tilt += (-side * cfg.cameraTilt - tilt) * math.min(1, dt * 8)
			camera.CFrame *= CFrame.Angles(0, 0, math.rad(tilt))
		end
	end)

	-- Input -------------------------------------------------------------
	ContextActionService:BindAction("MK_Sprint", function(_, s)
		if s == Enum.UserInputState.Begin then
			setSprint(true)
		elseif s == Enum.UserInputState.End or s == Enum.UserInputState.Cancel then
			setSprint(false)
		end
		return Enum.ContextActionResult.Pass
	end, true, table.unpack(keys.Sprint))
	ContextActionService:BindAction("MK_Dash", function(_, s)
		if s == Enum.UserInputState.Begin then
			dash()
		end
		return Enum.ContextActionResult.Sink
	end, true, table.unpack(keys.Dash))
	ContextActionService:BindAction("MK_Slide", function(_, s)
		if s == Enum.UserInputState.Begin then
			if sprinting or humanoid.MoveDirection.Magnitude > 0.1 then
				slide()
			end
		end
		return Enum.ContextActionResult.Sink
	end, true, table.unpack(keys.Slide))
	ContextActionService:SetTitle("MK_Sprint", "Run")
	ContextActionService:SetTitle("MK_Dash", "Dash")
	ContextActionService:SetTitle("MK_Slide", "Slide")

	humanoid.Died:Once(function()
		jumpConn:Disconnect()
		stateConn:Disconnect()
		RunService:UnbindFromRenderStep("MovementKitTilt")
		for _, a in { "MK_Sprint", "MK_Dash", "MK_Slide" } do
			ContextActionService:UnbindAction(a)
		end
		camera.FieldOfView = baseFov
	end)
end

return MovementKit
