--!nonstrict
-- ProceduralAnim: small runtime layers that make keyframed R15 animation feel
-- alive. Each one is an offset on top of what the Animator plays.
--
--   lean        tilt the body into turns and acceleration
--   lookAt      head + chest follow the camera / a target (IKControl LookAt)
--   footPlant   keep feet on slopes and stairs while standing (IKControl)
--
-- Client-side: run from a LocalScript for the local character (and optionally
-- for other visible characters). Offsets are cosmetic and never replicate.
--
--   local ProceduralAnim = require(ReplicatedStorage.ProceduralAnim)
--   ProceduralAnim.lean(character, { maxDegrees = 8 })
--   ProceduralAnim.lookAt(character, function() return workspace.CurrentCamera.CFrame * CFrame.new(0, 0, -50) end)
--   ProceduralAnim.footPlant(character)
--
-- Timing rule from create.roblox.com/docs/animation/procedural-animation:
-- write offsets to the joint's Transform *after* the Animator and *before*
-- physics. With Workspace.UseFixedSimulation on, that is
-- RunService:BindToSimulation(); skip frames where Animator.EvaluationThrottled
-- is true or the offset stacks. Without fixed simulation, RunService.Stepped
-- is the classic place.

local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local ProceduralAnim = {}

local function bindAfterAnimator(fn: (dt: number) -> ()): () -> ()
	local ok, useFixed = pcall(function()
		return (Workspace :: any).UseFixedSimulation
	end)
	if ok and useFixed then
		local ok2, conn = pcall(function()
			return (RunService :: any):BindToSimulation(fn)
		end)
		if ok2 and conn then
			return function()
				conn:Disconnect()
			end
		end
	end
	local c = RunService.Stepped:Connect(function(_, dt)
		fn(dt)
	end)
	return function()
		c:Disconnect()
	end
end

local function rootJoint(character: Model): any
	local lower = character:FindFirstChild("LowerTorso")
	-- Motor6D named "Root" on classic rigs; AnimationConstraint on newer ones.
	return lower and lower:FindFirstChild("Root")
end

-- Lean into turns (roll) and acceleration (pitch). Feels like weight.
function ProceduralAnim.lean(character: Model, opts: { maxDegrees: number?, smoothing: number? }?): () -> ()
	local o = opts or {}
	local maxRad = math.rad(o.maxDegrees or 8)
	local smoothing = o.smoothing or 8
	local humanoid = character:WaitForChild("Humanoid") :: Humanoid
	local root = character:WaitForChild("HumanoidRootPart") :: BasePart
	local animator = humanoid:WaitForChild("Animator") :: Animator
	local joint = rootJoint(character)
	if not joint then
		warn("ProceduralAnim.lean: no LowerTorso.Root joint (R15 only)")
		return function() end
	end
	local lastVel = root.AssemblyLinearVelocity
	local lastYaw = select(2, root.CFrame:ToOrientation())
	local roll, pitch = 0, 0
	return bindAfterAnimator(function(dt)
		if (animator :: any).EvaluationThrottled then
			return
		end
		dt = math.max(dt, 1 / 240)
		local vel = root.AssemblyLinearVelocity
		local flat = Vector3.new(vel.X, 0, vel.Z)
		local _, yaw = root.CFrame:ToOrientation()
		local dyaw = math.atan2(math.sin(yaw - lastYaw), math.cos(yaw - lastYaw)) / dt
		local accel = (flat - Vector3.new(lastVel.X, 0, lastVel.Z)) / dt
		lastVel, lastYaw = vel, yaw
		local speedK = math.clamp(flat.Magnitude / 16, 0, 1.5)
		local wantRoll = math.clamp(-dyaw * 0.06 * speedK, -maxRad, maxRad)
		local fwd = accel:Dot(root.CFrame.LookVector)
		local wantPitch = math.clamp(-fwd * 0.004, -maxRad * 0.6, maxRad * 0.6)
		local k = math.min(1, dt * smoothing)
		roll += (wantRoll - roll) * k
		pitch += (wantPitch - pitch) * k
		joint.Transform = joint.Transform * CFrame.Angles(pitch, 0, roll)
	end)
end

-- Head (and a little chest) track a target CFrame/position each frame.
function ProceduralAnim.lookAt(character: Model, getTarget: () -> CFrame | Vector3, opts: { weight: number? }?): () -> ()
	local humanoid = character:WaitForChild("Humanoid") :: Humanoid
	local target = Instance.new("Attachment")
	target.Name = "LookTarget"
	target.Parent = Workspace.Terrain
	local ik = Instance.new("IKControl")
	ik.Name = "ProceduralLookAt"
	ik.Type = Enum.IKControlType.LookAt
	ik.ChainRoot = character:WaitForChild("UpperTorso")
	ik.EndEffector = character:WaitForChild("Head")
	ik.Target = target
	ik.Weight = (opts and opts.weight) or 0.6
	ik.SmoothTime = 0.12
	ik.Parent = humanoid
	local conn = RunService.RenderStepped:Connect(function()
		local t = getTarget()
		target.WorldPosition = if typeof(t) == "CFrame" then t.Position else t
	end)
	return function()
		conn:Disconnect()
		ik:Destroy()
		target:Destroy()
	end
end

-- Plant feet on uneven ground while idle. Fades out while moving so it never
-- fights the walk cycle.
function ProceduralAnim.footPlant(character: Model): () -> ()
	local humanoid = character:WaitForChild("Humanoid") :: Humanoid
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { character }
	local controls = {}
	for _, side in { "Left", "Right" } do
		local foot = character:WaitForChild(side .. "Foot") :: BasePart
		local target = Instance.new("Attachment")
		target.Name = side .. "FootTarget"
		target.Parent = Workspace.Terrain
		local ik = Instance.new("IKControl")
		ik.Name = side .. "FootPlant"
		ik.Type = Enum.IKControlType.Position
		ik.ChainRoot = character:WaitForChild(side .. "UpperLeg")
		ik.EndEffector = foot
		ik.Target = target
		ik.Weight = 0
		ik.SmoothTime = 0.05
		ik.Parent = humanoid
		controls[side] = { ik = ik, target = target, foot = foot }
	end
	local conn = RunService.RenderStepped:Connect(function(dt)
		local idle = humanoid.MoveDirection.Magnitude < 0.05
			and humanoid.FloorMaterial ~= Enum.Material.Air
		for _, c in controls do
			local origin = c.foot.Position + Vector3.new(0, 1.5, 0)
			local hit = Workspace:Raycast(origin, Vector3.new(0, -3.5, 0), params)
			local want = 0
			if idle and hit then
				c.target.WorldPosition = hit.Position + Vector3.new(0, c.foot.Size.Y / 2, 0)
				want = 1
			end
			c.ik.Weight += (want - c.ik.Weight) * math.min(1, dt * 10)
		end
	end)
	return function()
		conn:Disconnect()
		for _, c in controls do
			c.ik:Destroy()
			c.target:Destroy()
		end
	end
end

return ProceduralAnim
