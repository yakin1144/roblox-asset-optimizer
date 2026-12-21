-- DragonBreathClient (LocalScript in StarterPlayerScripts): cosmetics only.
-- Connects Roblox to DragonBreathFX, which does the work (and is unit tested):
--   * every dragon (tag "Dragon") gets an aura that follows its "AuraTier"
--     attribute (set by the server); untagged, destroyed or streamed-out
--     dragons lose their aura and any breath still playing
--   * press F to ask the server to breathe; the server decides
--   * on "cast", animation + VFX + SFX play on the server's clock
--
-- Needs in ReplicatedStorage: AuraKit, SFXKit, DragonBreathFX,
-- DragonAuraConfig, DragonBreathConfig, and the DragonBreath RemoteEvent
-- (the server makes it).

local CollectionService = game:GetService("CollectionService")
local ContextActionService = game:GetService("ContextActionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local AuraKit = require(ReplicatedStorage:WaitForChild("AuraKit"))
local SFXKit = require(ReplicatedStorage:WaitForChild("SFXKit"))
local BreathFX = require(ReplicatedStorage:WaitForChild("DragonBreathFX"))
local AuraConfig = require(ReplicatedStorage:WaitForChild("DragonAuraConfig"))
local Config = require(ReplicatedStorage:WaitForChild("DragonBreathConfig"))
local remote = ReplicatedStorage:WaitForChild("DragonBreath")

SFXKit.init()

-- camera shake for cameras near the dragon (FX.shake, amplitude in studs): a
-- small position-only offset applied right after the camera scripts each
-- frame, bound only while it runs. A rotation would be read back by the
-- default camera (it keeps its look direction from CFrame) and drift; a
-- position offset is recomputed away the next frame. With your own
-- Scriptable camera, set its CFrame every frame too, or skip the shake.
local SHAKE_STEP = "DragonBreathShake"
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

local rayParams = RaycastParams.new()
rayParams.FilterType = Enum.RaycastFilterType.Exclude

local fx = BreathFX.new({
	AuraKit = AuraKit,
	auraConfig = AuraConfig,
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
			return RunService.Heartbeat:Connect(fn)
		end,
		raycast = function(origin, direction, exclude)
			rayParams.FilterDescendantsInstances = { exclude }
			local hit = Workspace:Raycast(origin, direction, rayParams)
			return hit and hit.Position
		end,
		world = Workspace.Terrain,
		playSound = function(id, where, looped)
			local r = Config.sounds.range
			return SFXKit.playAt(id, where, { looped = looped, range = NumberRange.new(r[1], r[2]) })
		end,
		stopSound = function(p)
			p:Stop()
			if p.Parent then
				p.Parent:Destroy() -- the AudioEmitter SFXKit made for it
			end
		end,
		track = track,
		shake = shake,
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

-- Input: ask the server (the aim is a hint; the server clamps it)
ContextActionService:BindAction("DragonBreath", function(_, inputState)
	if inputState == Enum.UserInputState.Begin then
		local cam = Workspace.CurrentCamera
		remote:FireServer(cam and cam.CFrame.LookVector or nil)
	end
	return Enum.ContextActionResult.Pass
end, true, Enum.KeyCode.F, Enum.KeyCode.ButtonX)

remote.OnClientEvent:Connect(function(kind, dragon, startedAt, localDir)
	if kind == "cast" and typeof(dragon) == "Instance" and type(startedAt) == "number" and typeof(localDir) == "Vector3" then
		fx:onCast(dragon, startedAt, localDir)
	end
end)
