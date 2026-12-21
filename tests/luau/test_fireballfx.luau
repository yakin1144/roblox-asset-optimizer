-- FireballFX unit tests: the Lava Dragon fireball's cast -> launch -> impact on
-- the mock's virtual clock (cleanup, late join, untag mid-flight, LOD).
-- Run: tests/luau/run.sh
local T = require("./t")
local mock = require("./mock")
local AuraKit = require("../../luau/AuraKit")
local P = require("../../luau/ProjectileLogic")
local FireballFX = require("../../examples/dragon-fireball/FireballFX")
local FireballConfig = require("../../examples/dragon-fireball/FireballConfig")

AuraKit.setRuntime(mock.runtime())

local function deepCopy(v)
	if type(v) ~= "table" then
		return v
	end
	local out = {}
	for k, x in v do
		out[k] = deepCopy(x)
	end
	return out
end

-- every sound and animation id filled in, so those paths run too
local Config = deepCopy(FireballConfig)
for k, v in Config.sounds do
	if type(v) == "string" then
		Config.sounds[k] = "rbxassetid://" .. k
	end
end
for k in Config.anims do
	Config.anims[k] = "rbxassetid://" .. k
end
local A, FX = Config.ability, Config.fx
local FWD = mock.Vector3.new(0, 0, -1)
local MOUTH = mock.Vector3.new(0, 1.99, -1.99)

-- the rendered lava dragon's layout (3 m tall, 8 studs across the wings)
local function scene(wallAt)
	mock.reset()
	local model = mock.new("Model", { Name = "LavaDragon", ExtentsSize = mock.Vector3.new(8, 3, 6) })
	local mesh = mock.new("MeshPart", { Name = "Body", CFrame = mock.CFrame.new(0, 1.5, 0) })
	mesh.Parent = model
	model.PrimaryPart = mesh
	local head = mock.new("Bone", {
		Name = "Head",
		WorldCFrame = mock.CFrame.new(0, 2.2, -1.5),
		TransformedWorldCFrame = mock.CFrame.new(0, 2.2, -1.5),
	})
	head.Parent = mesh
	local mouth = mock.new("Attachment", { Name = "AuraMouth", WorldCFrame = mock.CFrame.new(0, 1.99, -1.99) })
	mouth.Parent = mesh
	local world = mock.new("Folder", { Name = "Workspace" })

	local log = { sounds = {}, loads = 0, shakes = 0 }
	local loaded = {}
	local rt = mock.runtime()
	local host = {
		new = rt.new,
		now = function()
			return mock.clock.now
		end,
		delay = rt.delay,
		cancel = rt.cancel,
		tween = rt.tween,
		everyFrame = rt.everyFrame,
		spherecast = function()
			return wallAt -- nil: open air
		end,
		world = world,
		playSound = function(id, where, looped)
			local p = { id = id, where = where, looped = looped == true, playing = true }
			table.insert(log.sounds, p)
			return p
		end,
		stopSound = function(p)
			p.playing = false
		end,
		track = function(m, id)
			loaded[m] = loaded[m] or {}
			if not loaded[m][id] then
				log.loads += 1
				-- like an AnimationTrack: Play(fadeTime, weight, speed), Stop(fadeTime)
				loaded[m][id] = {
					id = id, Length = 1.5, Looped = true, TimePosition = 0, playing = false, speed = 1,
					Play = function(self, _fade, _weight, speed)
						self.playing, self.TimePosition, self.speed = true, 0, speed or 1
					end,
					Stop = function(self)
						self.playing = false
					end,
				}
			end
			return loaded[m][id]
		end,
		shake = function()
			log.shakes += 1
		end,
		Vector3 = mock.Vector3,
		CFrame = mock.CFrame,
	}
	local fx = FireballFX.new({ AuraKit = AuraKit, ProjectileLogic = P, config = Config, host = host })
	local base = {}
	for inst in mock.live do
		base[inst] = true
	end
	return { model = model, fx = fx, log = log, world = world, base = base, loaded = loaded }
end

local function named(root, name)
	local out = {}
	for _, d in root:GetDescendants() do
		if d.Name == name then
			table.insert(out, d)
		end
	end
	return out
end

local function sound(log, key)
	for _, p in log.sounds do
		if p.id == "rbxassetid://" .. key then
			return p
		end
	end
	return nil
end

-- tagged dragon with its rig and mouth sockets made (they belong to the rig
-- and are reused by every cast); returns the counts a cast must leave behind
local function ready(s)
	s.fx:addDragon(s.model)
	local rig = s.fx:rigOf(s.model)
	rig:socket("Mouth")
	rig:socket("MouthVolume")
	mock.advance(0.5)
	return { live = mock.liveCount(), conns = mock.activeConnections(), timers = mock.pendingTimers() }
end

local FLIGHT = 8.71 / A.speed -- the render: 8.71 studs from the mouth to the target face

print("FireballFX")

T.test("cast, launch, impact: every phase plays and nothing is left at the end", function()
	local s = scene()
	local before = ready(s)
	local t0 = mock.clock.now
	T.truthy(s.fx:onCast(s.model, t0), "cast did not start")
	mock.advance(0.1)
	T.eq(#named(s.model, "Suction"), 1, "suction during the charge")
	T.truthy(sound(s.log, "charge"), "charge sound")
	mock.advance(A.windup - 0.1)
	s.fx:onLaunch(s.model, t0 + A.windup, MOUTH, FWD)
	T.truthy(not named(s.model, "Suction")[1].Enabled, "suction off at the launch")
	local ball = named(s.world, "FireballFX")[1]
	T.truthy(ball, "ball part in the world")
	T.truthy(named(ball, "BallCore")[1].Parent:IsA("Attachment"), "ball core starts at the centre point")
	T.eq(named(ball, "BallFlames")[1].Parent, ball, "flames fill the ball part")
	mock.advance(0.1)
	T.near(ball.CFrame.Z, MOUTH.Z - A.speed * 0.1, 0.6, "ball flies at the server's speed")
	mock.advance(FLIGHT - 0.1)
	local center = mock.Vector3.new(0, 1.99, -1.99 - 8.71)
	s.fx:onImpact(s.model, t0 + A.windup + FLIGHT, center, true)
	T.eq(named(s.world, "Blast")[1].__emitted, 1, "first blast lobe at the impact")
	T.eq(named(s.world, "Core")[1].__emitted, FX.emitCounts.Core, "hot core at the impact")
	T.truthy(named(s.world, "Core")[1].Parent:IsA("Attachment"), "core at the centre point")
	mock.advance(FX.emitGaps.Blast * (FX.emitCounts.Blast - 1) + 1e-6)
	T.eq(named(s.world, "Blast")[1].__emitted, FX.emitCounts.Blast, "the other lobes follow, one gap apart")
	local scale = s.fx:rigOf(s.model).scale
	T.near(named(s.world, "Blast")[1].Parent.Size.X, FX.spotSizes.Blast * scale, 1e-9, "blast starts in a small part")
	T.near(named(s.world, "Smoke")[1].Parent.Size.X, FX.spotSizes.Smoke * scale, 1e-9, "smoke spawns in its part")
	T.truthy(named(s.world, "Flash")[1].Parent:IsA("Attachment"), "flash at the centre point")
	T.truthy(named(s.world, "Sparks")[1].Parent:IsA("Attachment"), "sparks from the centre point")
	T.eq(named(s.world, "Sparks")[1].__emitted, FX.emitCounts.Sparks, "sparks emitted")
	T.eq(s.log.shakes, 1, "camera shake at the impact")
	local burning = sound(s.log, "burning")
	T.truthy(burning.playing, "burning loop at the impact")
	mock.advance(FX.smokeTime + 0.05 - FX.emitGaps.Blast * (FX.emitCounts.Blast - 1))
	T.truthy(not named(s.world, "Smoke")[1].Enabled, "smoke stops after smokeTime")
	T.truthy(not burning.playing, "burning loop stops with the smoke")
	mock.advance(2.3)
	T.eq(mock.liveCount(), before.live, "instances left after the cast")
	T.eq(mock.activeConnections(), before.conns, "connections left after the cast")
	T.eq(mock.pendingTimers(), before.timers, "timers left after the cast")
	T.eq(#s.world:GetChildren(), 0, "ball and blast parts gone")
	s.fx:destroy()
	T.eq(mock.activeConnections(), 0, "connections after destroy")
end)

T.test("the charge clip plays at its speed, hands over to the release, which stops after the recovery", function()
	local s = scene()
	ready(s)
	local t0 = mock.clock.now
	s.fx:onCast(s.model, t0)
	local clip = function(key)
		return s.loaded[s.model]["rbxassetid://" .. key]
	end
	T.truthy(clip("charge").playing, "charge playing")
	T.near(clip("charge").speed, Config.animSpeeds.charge, 1e-9, "charge speed")
	mock.advance(A.windup)
	s.fx:onLaunch(s.model, t0 + A.windup, MOUTH, FWD)
	T.truthy(not clip("charge").playing, "charge stopped at the launch")
	T.truthy(clip("release").playing, "release playing")
	mock.advance(A.recovery - 0.02)
	T.truthy(clip("release").playing, "release still playing before the recovery ends")
	mock.advance(0.04)
	T.truthy(not clip("release").playing, "the held release pose stopped after the recovery")
	s.fx:destroy()
end)

T.test("ball stops where this client's spherecast hits until the server says where it burst", function()
	local s = scene(5)
	ready(s)
	local t0 = mock.clock.now
	s.fx:onLaunch(s.model, t0, MOUTH, FWD)
	mock.advance(1)
	local ball = named(s.world, "FireballFX")[1]
	T.near(ball.CFrame.Z, MOUTH.Z - 5, 1e-6, "held at the wall")
	s.fx:onImpact(s.model, t0 + 0.2, mock.Vector3.new(0, 1.99, MOUTH.Z - 4), true)
	mock.advance(1 / 60)
	T.near(ball.CFrame.Z, MOUTH.Z - 4, 1e-6, "moved to the server's burst point")
	s.fx:destroy()
end)

T.test("a late client: no charge, the ball starts where the server's ball is now", function()
	local s = scene()
	local before = ready(s)
	local late = 0.1
	s.fx:onLaunch(s.model, mock.clock.now - late, MOUTH, FWD)
	T.eq(#named(s.model, "Suction"), 0, "no charge for a late client")
	local ball = named(s.world, "FireballFX")[1]
	T.near(ball.CFrame.Z, MOUTH.Z - A.speed * late, 1e-6, "ball already on its way")
	T.near(s.loaded[s.model]["rbxassetid://release"].TimePosition, late, 1e-9, "release animation skipped ahead")
	s.fx:onImpact(s.model, mock.clock.now, mock.Vector3.new(0, 1.99, MOUTH.Z - 8.71), true)
	mock.advance(FX.smokeTime + 2.35)
	T.eq(mock.liveCount(), before.live, "instances left after a late cast")
	s.fx:destroy()
end)

T.test("dragon untagged mid-flight: cast and rig gone at once, a late impact makes nothing", function()
	local s = scene()
	ready(s)
	local t0 = mock.clock.now
	s.fx:onCast(s.model, t0)
	mock.advance(A.windup)
	s.fx:onLaunch(s.model, t0 + A.windup, MOUTH, FWD)
	mock.advance(0.1)
	s.fx:removeDragon(s.model)
	T.eq(mock.liveCount(s.base), 0, "instances left after untag")
	T.eq(mock.activeConnections(), 0, "connections left after untag")
	T.eq(mock.pendingTimers(), 0, "timers left after untag")
	T.eq(s.fx:onImpact(s.model, mock.clock.now, mock.Vector3.new(0, 2, -10), true), nil, "impact for an untagged dragon")
	T.eq(mock.liveCount(s.base), 0, "no new rig or blast for an untagged dragon")
end)

T.test("camera leaves LOD range mid-flight: the cast still ends on time", function()
	local s = scene()
	local before = ready(s)
	local t0 = mock.clock.now
	s.fx:onLaunch(s.model, t0, MOUTH, FWD)
	local rig = s.fx:rigOf(s.model)
	rig:updateLOD(10000)
	T.eq(rig.band, 4)
	s.fx:onImpact(s.model, t0 + FLIGHT, mock.Vector3.new(0, 1.99, MOUTH.Z - 8.71), true)
	mock.advance(FX.smokeTime + 2.35)
	T.eq(mock.liveCount(), before.live, "flight left behind")
	T.eq(s.fx:onCast(s.model, mock.clock.now), nil, "out of range: a new cast plays nothing")
	s.fx:destroy()
end)

T.test("far band: half the burst counts, a fifth of the smoke rate", function()
	local s = scene()
	ready(s)
	local rig = s.fx:rigOf(s.model)
	rig:updateLOD(200 * rig.scale)
	T.eq(rig.band, 3)
	s.fx:onImpact(s.model, mock.clock.now, mock.Vector3.new(0, 2, -10), true)
	T.eq(named(s.world, "Sparks")[1].__emitted, math.ceil(FX.emitCounts.Sparks / 2), "far sparks")
	T.near(named(s.world, "Smoke")[1].Rate, FX.emitters.Smoke.Rate * AuraKit.BAND_RATE[3], 1e-9, "far smoke rate")
	s.fx:destroy()
end)

T.test("a miss that does not burst cleans up after 1 s", function()
	local s = scene()
	local before = ready(s)
	s.fx:onLaunch(s.model, mock.clock.now, MOUTH, FWD)
	s.fx:onImpact(s.model, mock.clock.now, mock.Vector3.new(0, 2, -40), false)
	T.eq(#named(s.world, "Blast"), 0, "no blast on a miss")
	mock.advance(1.05)
	T.eq(mock.liveCount(), before.live)
	s.fx:destroy()
end)

T.finish("FireballFX")
