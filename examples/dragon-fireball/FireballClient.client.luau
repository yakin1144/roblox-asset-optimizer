-- FireballClient (LocalScript in StarterPlayerScripts): cosmetics only.
-- Connects Roblox to FireballFX, which does the work (and is unit tested):
--   * press F to ask the server for a fireball; the server decides
--   * "cast": charge at the mouth (anticipation + charge)
--   * "launch": a ball flies along the server's path on the server clock
--   * "impact": the blast plays where the server says the ball burst
-- Untagged, destroyed or streamed-out dragons lose any cast still playing.
--
-- Needs in ReplicatedStorage: AuraKit, SFXKit, ProjectileLogic, FireballFX,
-- FireballConfig, and the DragonFireball RemoteEvent (the server makes it).

local CollectionService = game:GetService("CollectionService")
local ContextActionService = game:GetService("ContextActionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local AuraKit = require(ReplicatedStorage:WaitForChild("AuraKit"))
local SFXKit = require(ReplicatedStorage:WaitForChild("SFXKit"))
local ProjectileLogic = require(ReplicatedStorage:WaitForChild("ProjectileLogic"))
local FireballFX = require(ReplicatedStorage:WaitForChild("FireballFX"))
local Config = require(ReplicatedStorage:WaitForChild("FireballConfig"))
local remote = ReplicatedStorage:WaitForChild("DragonFireball")

SFXKit.init()

-- camera shake for cameras near the blast (FX.shake, amplitude in studs): a
-- small position-only offset applied right after the camera scripts each
-- frame, bound only while it runs. A rotation would be read back by the
-- default camera (it keeps its look direction from CFrame) and drift; a
-- position offset is recomputed away the next frame. With your own
-- Scriptable camera, set its CFrame every frame too, or skip the shake.
local SHAKE_STEP = "FireballShake"
local shaking, shakeStart, shakeTime, shakeAmp = false, 0, 1, 0
local function shake(position: Vector3)
	local s = Config.fx.shake
	local cam = Workspace.CurrentCamera
	if not cam or (cam.CFrame.Position - position).Magnitude > s.radius then
		return
	end
	shakeStart, shakeTime, shakeAmp = os.clock(), s.time, s.amplitude -- a new shake restarts the decay
	if shaking then
		return
	end
	shaking = true
	RunService:BindToRenderStep(SHAKE_STEP, Enum.RenderPriority.Camera.Value + 1, function()
		local k = 1 - (os.clock() - shakeStart) / shakeTime
		local c = Workspace.CurrentCamera
		if k <= 0 or not c then
			shaking = false
			RunService:UnbindFromRenderStep(SHAKE_STEP)
			return
		end
		local a = shakeAmp * k * k
		c.CFrame += c.CFrame:VectorToWorldSpace(Vector3.new((math.random() - 0.5) * 2 * a, (math.random() - 0.5) * 2 * a, 0))
	end)
end

-- animation tracks: loaded once per dragon and id (not on every cast)
local tracks = setmetatable({}, { __mode = "k" })
local function track(model: Instance, id: string): AnimationTrack?
	local byId = tracks[model]
	if not byId then
		byId = {}
		tracks[model] = byId
	end
	if byId[id] == nil then
		local animator = model:FindFirstChildWhichIsA("Animator", true)
		if not animator then
			return nil
		end
		local anim = Instance.new("Animation")
		anim.AnimationId = id
		byId[id] = (animator :: Animator):LoadAnimation(anim)
	end
	return byId[id]
end

local castParams = RaycastParams.new()
castParams.FilterType = Enum.RaycastFilterType.Exclude

local fx = FireballFX.new({
	AuraKit = AuraKit,
	ProjectileLogic = ProjectileLogic,
	config = Config,
	host = {
		new = Instance.new,
		now = function()
			return Workspace:GetServerTimeNow()
		end,
		delay = task.delay,
		cancel = task.cancel,
		tween = function(inst, seconds, goal)
			local tw = TweenService:Create(inst, TweenInfo.new(seconds), goal)
			tw:Play()
			return tw
		end,
		everyFrame = function(fn)
			return RunService.PreRender:Connect(fn) -- moved before the frame is drawn
		end,
		-- Spherecast misses parts the sphere starts inside, and needs radius > 0
		spherecast = function(origin, radius, direction, range, exclude)
			castParams.FilterDescendantsInstances = { exclude }
			local hit = Workspace:Spherecast(origin, radius, direction.Unit * range, castParams)
			return hit and hit.Distance
		end,
		world = Workspace,
		playSound = function(id, where, looped)
			local r = Config.sounds.range
			return SFXKit.playAt(id, where, { looped = looped, range = NumberRange.new(r[1], r[2]) })
		end,
		stopSound = function(p)
			-- fade a loop out instead of cutting it (a hard stop clicks and sounds cheap)
			TweenService:Create(p, TweenInfo.new(0.4), { Volume = 0 }):Play()
			task.delay(0.4, function()
				p:Stop()
				if p.Parent then
					p.Parent:Destroy() -- the AudioEmitter SFXKit made for it
				end
			end)
		end,
		track = track,
		shake = shake,
		Vector3 = Vector3,
		CFrame = CFrame,
	},
})

local tag = Config.ability.tag
CollectionService:GetInstanceAddedSignal(tag):Connect(function(m)
	fx:addDragon(m)
end)
-- fires on untag and when a tagged model leaves the DataModel (destroyed,
-- streamed out)
CollectionService:GetInstanceRemovedSignal(tag):Connect(function(m)
	fx:removeDragon(m)
end)
for _, m in CollectionService:GetTagged(tag) do
	fx:addDragon(m)
end

ContextActionService:BindAction("DragonFireball", function(_, inputState)
	if inputState == Enum.UserInputState.Begin then
		local cam = Workspace.CurrentCamera
		remote:FireServer(cam and cam.CFrame.LookVector or nil)
	end
	return Enum.ContextActionResult.Pass
end, true, Enum.KeyCode.F, Enum.KeyCode.ButtonX)

remote.OnClientEvent:Connect(function(kind: string, dragon: Model, ...)
	if typeof(dragon) ~= "Instance" or not dragon:IsA("Model") then
		return
	end
	if kind == "cast" then
		fx:onCast(dragon, ...)
	elseif kind == "launch" then
		fx:onLaunch(dragon, ...)
	elseif kind == "impact" then
		fx:onImpact(dragon, ...)
	end
end)
