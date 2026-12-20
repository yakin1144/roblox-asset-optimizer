-- FireballServer (Script in ServerScriptService): the server owns the Lava
-- Dragon fireball. It checks who may cast and when, clamps the aim, flies the
-- ball itself (a Spherecast every Heartbeat), decides the blast and applies
-- the damage. It trusts nothing a client sends except "I want to cast,
-- roughly that way". Clients only play the effects.
--
-- Needs in ReplicatedStorage: BreathLogic (for clampAim), ProjectileLogic,
-- FireballConfig. Dragon models: tag "Dragon" (CollectionService), attribute
-- OwnerUserId (number), a PrimaryPart. Optional "AuraMouth" Attachment.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local BreathLogic = require(ReplicatedStorage:WaitForChild("BreathLogic"))
local ProjectileLogic = require(ReplicatedStorage:WaitForChild("ProjectileLogic"))
local Config = require(ReplicatedStorage:WaitForChild("FireballConfig"))
local A = Config.ability

local ok, err = ProjectileLogic.validate(A)
assert(ok, "FireballConfig.ability: " .. tostring(err))

local remote = ReplicatedStorage:FindFirstChild("DragonFireball")
if not remote then
	remote = Instance.new("RemoteEvent")
	remote.Name = "DragonFireball"
	remote.Parent = ReplicatedStorage
end

local states = {} -- [dragon] = ProjectileLogic state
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

local function toV3(v): Vector3
	return Vector3.new(v.X, v.Y, v.Z)
end

-- one sweep of the ball: Spherecast (Raycast for radius 0), ignoring the caster
local function sweeper(dragon: Model)
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { dragon }
	return function(from, displacement, radius: number): number?
		local o, d = toV3(from), toV3(displacement)
		local hit = if radius > 0 then Workspace:Spherecast(o, radius, d, params) else Workspace:Raycast(o, d, params)
		return if hit then hit.Distance else nil
	end
end

-- one RaycastParams for every line-of-sight test (only the filter list changes)
local sightParams = RaycastParams.new()
sightParams.FilterType = Enum.RaycastFilterType.Exclude
local function lineOfSight(center: Vector3)
	return function(c)
		sightParams.FilterDescendantsInstances = { c.model }
		return Workspace:Raycast(center, c.position - center, sightParams) == nil
	end
end

local function fly(dragon: Model, launchAt: number, origin: Vector3, dir: Vector3)
	local ball = ProjectileLogic.launch(origin, dir)
	local sweep = sweeper(dragon)
	local conn
	conn = RunService.Heartbeat:Connect(function(dt)
		if not ProjectileLogic.step(ball, dt, A, sweep) then
			return
		end
		conn:Disconnect()
		local center = toV3(ball.position)
		local bursts = ProjectileLogic.bursts(ball, A)
		if bursts then
			-- targets are taken now, where they are at the blast, by the server
			for _, h in ProjectileLogic.blastTargets(ball.position, candidates(dragon), A, lineOfSight(center)) do
				local hum = h.id :: Humanoid
				if hum.Parent and hum.Health > 0 then
					hum:TakeDamage(h.damage) -- server-side, respects ForceFields
				end
			end
		end
		remote:FireAllClients("impact", dragon, launchAt + ball.time, center, bursts)
	end)
end

remote.OnServerEvent:Connect(function(player: Player, aim: any)
	local dragon = dragonOf(player)
	if not dragon then
		return
	end
	local state = states[dragon]
	if not state then
		state = ProjectileLogic.newState()
		states[dragon] = state
	end
	local now = Workspace:GetServerTimeNow()
	if not ProjectileLogic.request(state, now, A) then
		return -- busy or cooling down: ignore, no reply needed
	end
	local root = (dragon.PrimaryPart :: BasePart).CFrame
	-- the aim is only a hint: NaN / wrong types fall back to the facing, and
	-- it is clamped to maxAimAngle around the facing
	local d = BreathLogic.clampAim(root.LookVector, aim, A.maxAimAngle)
	local localDir = root:VectorToObjectSpace(Vector3.new(d.X, d.Y, d.Z))
	remote:FireAllClients("cast", dragon, now, localDir)
	task.delay(A.windup, function()
		if not dragon.Parent or not dragon.PrimaryPart or states[dragon] ~= state then
			return -- dragon removed during the charge
		end
		local cf = dragon.PrimaryPart.CFrame
		local origin = cf:PointToWorldSpace(mouthOffset(dragon))
		local dir = cf:VectorToWorldSpace(localDir) -- follows the dragon turning while it charges
		local launchAt = Workspace:GetServerTimeNow()
		remote:FireAllClients("launch", dragon, launchAt, origin, dir)
		fly(dragon, launchAt, origin, dir)
	end)
end)

CollectionService:GetInstanceRemovedSignal(A.tag):Connect(function(m)
	states[m] = nil
	mouthLocal[m] = nil
end)
