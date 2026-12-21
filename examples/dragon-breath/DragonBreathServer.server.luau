-- DragonBreathServer (Script in ServerScriptService): the server owns the
-- frost breath. It checks who may cast, when and where; finds targets itself;
-- applies damage; and tells every client to play the effects. It trusts
-- nothing a client sends except "I want to breathe, roughly that way".
--
-- Needs in ReplicatedStorage: BreathLogic, DragonBreathConfig.
-- Dragon models: tag "Dragon" (CollectionService), attribute OwnerUserId
-- (number), a PrimaryPart. Optional "AuraMouth" Attachment (rest pose).

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local BreathLogic = require(ReplicatedStorage:WaitForChild("BreathLogic"))
local Config = require(ReplicatedStorage:WaitForChild("DragonBreathConfig"))
local A = Config.ability

local ok, err = BreathLogic.validate(A)
assert(ok, "DragonBreathConfig.ability: " .. tostring(err))

local remote = ReplicatedStorage:FindFirstChild("DragonBreath")
if not remote then
	remote = Instance.new("RemoteEvent")
	remote.Name = "DragonBreath"
	remote.Parent = ReplicatedStorage
end

local states = {} -- [dragon] = BreathLogic state
local mouthLocal = {} -- [dragon] = Vector3 offset from PrimaryPart (rest pose)

local function dragonOf(player: Player): Model?
	-- the server finds the player's dragon; a client never names it
	for _, m in CollectionService:GetTagged(A.tag) do
		if m:IsA("Model") and m:GetAttribute("OwnerUserId") == player.UserId and m.PrimaryPart then
			return m
		end
	end
	return nil
end

local function mouthOffset(dragon: Model): Vector3
	local cached = mouthLocal[dragon]
	if cached then
		return cached
	end
	local root = dragon.PrimaryPart :: BasePart
	local marker = dragon:FindFirstChild("AuraMouth", true)
	local v
	if marker and marker:IsA("Attachment") then
		v = root.CFrame:PointToObjectSpace(marker.WorldPosition)
	else
		local f = A.mouthFallback
		v = Vector3.new(f[1], f[2], f[3])
	end
	mouthLocal[dragon] = v
	return v
end

local function candidates(dragon: Model)
	local list = {}
	local function add(model: Model)
		if model == dragon then
			return
		end
		local hum = model:FindFirstChildOfClass("Humanoid")
		local root = model:FindFirstChild("HumanoidRootPart") or model.PrimaryPart
		if hum and hum.Health > 0 and root then
			table.insert(list, { id = hum, position = root.Position, radius = A.targetRadius, model = model })
		end
	end
	local owner = Players:GetPlayerByUserId(dragon:GetAttribute("OwnerUserId") or 0)
	for _, p in Players:GetPlayers() do
		if p ~= owner and p.Character then
			add(p.Character)
		end
	end
	for _, npc in CollectionService:GetTagged(A.npcTag) do
		if npc:IsA("Model") then
			add(npc)
		end
	end
	return list
end

-- one RaycastParams for every line-of-sight test (only the filter list changes)
local sightParams = RaycastParams.new()
sightParams.FilterType = Enum.RaycastFilterType.Exclude
local function lineOfSight(dragon: Model, origin: Vector3)
	return function(c)
		sightParams.FilterDescendantsInstances = { dragon, c.model }
		return Workspace:Raycast(origin, c.position - origin, sightParams) == nil
	end
end

local function runCast(dragon: Model, localDir: Vector3, state)
	local startedAt = state.startedAt
	for _, t in BreathLogic.ticks(A) do
		task.wait(math.max(0, startedAt + t - Workspace:GetServerTimeNow()))
		if not dragon.Parent or not dragon.PrimaryPart or states[dragon] ~= state then
			return -- dragon removed mid-cast
		end
		local root = dragon.PrimaryPart.CFrame
		local origin = root:PointToWorldSpace(mouthOffset(dragon))
		local dir = root:VectorToWorldSpace(localDir) -- follows the dragon turning
		local hits = BreathLogic.selectTargets(origin, dir, candidates(dragon), A, lineOfSight(dragon, origin))
		for _, h in hits do
			local hum = h.id :: Humanoid
			if hum.Parent and hum.Health > 0 then
				hum:TakeDamage(h.damage) -- server-side, respects ForceFields
			end
		end
	end
end

remote.OnServerEvent:Connect(function(player: Player, aim: any)
	local dragon = dragonOf(player)
	if not dragon then
		return
	end
	local state = states[dragon]
	if not state then
		state = BreathLogic.newState()
		states[dragon] = state
	end
	local now = Workspace:GetServerTimeNow()
	if not BreathLogic.request(state, now, A) then
		return -- busy or cooling down: ignore, no reply needed
	end
	local root = (dragon.PrimaryPart :: BasePart).CFrame
	-- the aim is only a hint: NaN / wrong types fall back to the facing, and
	-- it is clamped to maxAimAngle around the facing
	local d = BreathLogic.clampAim(root.LookVector, aim, A.maxAimAngle)
	local localDir = root:VectorToObjectSpace(Vector3.new(d.X, d.Y, d.Z))
	remote:FireAllClients("cast", dragon, now, localDir)
	task.spawn(runCast, dragon, localDir, state)
end)

local function forget(m)
	states[m] = nil
	mouthLocal[m] = nil
end
CollectionService:GetInstanceRemovedSignal(A.tag):Connect(forget)
