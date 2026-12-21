-- DragonBreathFX unit tests: a whole frost-breath cast on the mock's virtual
-- clock (timing, cleanup, late join, untag mid-cast, LOD). Run: tests/luau/run.sh
local T = require("./t")
local mock = require("./mock")
local AuraKit = require("../../luau/AuraKit")
local BreathFX = require("../../examples/dragon-breath/DragonBreathFX")
local AuraConfig = require("../../examples/dragon-breath/DragonAuraConfig")
local BreathConfig = require("../../examples/dragon-breath/DragonBreathConfig")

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

-- the example config with every sound and animation id filled in, so those
-- paths run too (empty ids are skipped in game)
local Config = deepCopy(BreathConfig)
for k, v in Config.sounds do
	if type(v) == "string" then
		Config.sounds[k] = "rbxassetid://" .. k
	end
end
for k in Config.anims do
	Config.anims[k] = "rbxassetid://" .. k
end
local A = Config.ability
local W, D, REC = A.windup, A.duration, A.recovery
local CLEANUP = W + D + REC + 2.2

-- rest-pose dragon (same layout as test_aurakit) and a host that records
-- sounds, animation tracks and shakes
local function scene()
	mock.reset()
	local model = mock.new("Model", { Name = "IceDragon", ExtentsSize = mock.Vector3.new(5.8, 5.8, 12) })
	local mesh = mock.new("MeshPart", { Name = "Body", CFrame = mock.CFrame.new(0, 2.9, 0) })
	mesh.Parent = model
	model.PrimaryPart = mesh
	local head = mock.new("Bone", {
		Name = "Head",
		WorldCFrame = mock.CFrame.new(0, 4.82, -4.78),
		TransformedWorldCFrame = mock.CFrame.new(0, 4.82, -4.78),
	})
	head.Parent = mesh
	local spine = mock.new("Bone", { Name = "Spine_02", WorldCFrame = mock.CFrame.new(0, 2.85, -2) })
	spine.Parent = mesh
	for name, pos in { AuraMouth = { 0, 4.32, -6.0 }, AuraChest = { 0, 3.2, -2 }, AuraBody = { 0, 2.9, 0 }, AuraGround = { 0, 0.1, 0 } } do
		local a = mock.new("Attachment", { Name = name, WorldCFrame = mock.CFrame.new(pos[1], pos[2], pos[3]) })
		a.Parent = mesh
	end
	local world = mock.new("Folder", { Name = "Terrain" })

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
		raycast = function()
			return nil -- open air: the beam runs its full range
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
		track = function(model, id)
			loaded[model] = loaded[model] or {}
			if not loaded[model][id] then
				log.loads += 1
				-- like an AnimationTrack: Play(fadeTime, weight, speed), Stop(fadeTime);
				-- the ability's clips are loops, so only Stop ends them
				loaded[model][id] = {
					id = id, Length = 1.5, Looped = true, TimePosition = 0, playing = false, plays = 0, speed = 1,
					Play = function(self, _fade, _weight, speed)
						self.playing, self.plays, self.TimePosition = true, self.plays + 1, 0
						self.speed = speed or 1
					end,
					Stop = function(self, fade)
						self.playing, self.stopFade = false, fade
					end,
				}
			end
			return loaded[model][id]
		end,
		shake = function()
			log.shakes += 1
		end,
	}
	local fx = BreathFX.new({ AuraKit = AuraKit, auraConfig = AuraConfig, config = Config, host = host })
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

local function soundsWith(log, key)
	local out = {}
	for _, p in log.sounds do
		if p.id == "rbxassetid://" .. key then
			table.insert(out, p)
		end
	end
	return out
end

local function attributeConnections()
	local n = 0
	for _ in mock.signalConnections do
		n += 1
	end
	return n
end

-- the dragon with its aura settled at a tier; returns the counts a cast must
-- leave behind. The mouth sockets belong to the aura (made once, reused by
-- every cast), so they are made before counting.
local function ready(s, tier)
	s.fx:addDragon(s.model)
	s.model:SetAttribute("AuraTier", tier or "Awakened")
	local aura = s.fx:auraOf(s.model)
	aura:socket("Mouth")
	aura:socket("MouthVolume")
	aura:socket("MouthSmall")
	mock.advance(3)
	return { live = mock.liveCount(), conns = mock.activeConnections(), timers = mock.pendingTimers() }
end

print("DragonBreathFX")

T.test("a full cast plays every phase on time and ends with nothing left over", function()
	local s = scene()
	local before = ready(s)
	local start = mock.clock.now
	T.truthy(s.fx:onCast(s.model, start, mock.Vector3.new(0, 0, -1)), "cast did not start")
	mock.advance(0.05)
	T.eq(#named(s.model, "Suction"), 1, "suction during the charge")
	T.eq(#named(s.model, "Beam"), 0, "no beam before the release")
	mock.advance(W - 0.05 + 0.02)
	T.eq(#named(s.model, "Beam"), 3, "three beam layers at the release")
	T.eq(s.log.shakes, 1, "camera shake at the release")
	mock.advance(0.1)
	T.eq(#named(s.world, "Sparks"), 1, "impact sparks at the beam end")
	local loop = soundsWith(s.log, "beamLoop")[1]
	T.truthy(loop and loop.playing and loop.looped, "beam loop playing")
	mock.advance(W + D + 0.05 - (mock.clock.now - start))
	T.truthy(not loop.playing, "beam loop stops at the end of the beam")
	T.eq(#soundsWith(s.log, "beamStop"), 1, "beam-stop sound")
	mock.advance(CLEANUP + 0.05 - (mock.clock.now - start))
	T.eq(mock.liveCount(), before.live, "instances left after the cast")
	T.eq(mock.activeConnections(), before.conns, "connections left after the cast")
	T.eq(mock.pendingTimers(), before.timers, "timers left after the cast")
	T.eq(#s.world:GetChildren(), 0, "the beam end attachment is gone")
	s.fx:destroy()
	T.eq(mock.activeConnections(), 0, "connections after destroy")
end)

T.test("steam runs from W+D+0.07 to W+D+0.6 s on the server clock (nested steps not drifting)", function()
	local s = scene()
	ready(s)
	local start = mock.clock.now
	s.fx:onCast(s.model, start, mock.Vector3.new(0, 0, -1))
	mock.advance(W + D + 0.05)
	T.eq(#named(s.model, "Steam"), 0, "steam too early")
	mock.advance(0.03)
	local steam = named(s.model, "Steam")[1]
	T.truthy(steam and steam.Enabled, "steam on at W+D+0.07")
	mock.advance(W + D + 0.58 - (mock.clock.now - start))
	T.truthy(steam.Enabled, "steam still on just before W+D+0.6")
	mock.advance(0.04)
	T.truthy(not steam.Enabled, "steam off at W+D+0.6")
	local maxLife = Config.fx.emitters.Steam.Lifetime[2]
	T.truthy(0.6 + maxLife < REC + 2.2, "the last steam particle outlives the cleanup")
	s.fx:destroy()
end)

T.test("each clip plays at its configured speed and none is left playing after the recovery", function()
	local s = scene()
	ready(s)
	local start = mock.clock.now
	s.fx:onCast(s.model, start, mock.Vector3.new(0, 0, -1))
	mock.advance(0.02)
	local clip = function(key)
		return s.loaded[s.model]["rbxassetid://" .. key]
	end
	T.truthy(clip("charge").playing, "charge playing")
	T.near(clip("charge").speed, Config.animSpeeds.charge, 1e-9, "charge speed")
	mock.advance(W + 0.02 - (mock.clock.now - start))
	T.truthy(not clip("charge").playing, "charge stopped at the release")
	T.truthy(clip("release").playing, "release playing")
	T.near(clip("release").speed, Config.animSpeeds.release, 1e-9, "release speed")
	mock.advance(W + D + 0.02 - (mock.clock.now - start))
	T.truthy(not clip("release").playing, "the looping release clip stopped when the beam ended")
	T.truthy(clip("recover").playing, "recover playing")
	T.near(clip("recover").speed, Config.animSpeeds.recover, 1e-9, "recover speed")
	mock.advance(W + D + REC + 0.02 - (mock.clock.now - start))
	for _, key in { "charge", "release", "recover" } do
		T.truthy(not clip(key).playing, key .. " still playing after W+D+REC")
	end
	s.fx:destroy()
end)

T.test("a late client skips the charge and lands on the server clock", function()
	local s = scene()
	local before = ready(s)
	local late = W + 0.5
	local start = mock.clock.now - late
	T.truthy(s.fx:onCast(s.model, start, mock.Vector3.new(0, 0, -1)), "late cast did not start")
	mock.advance(1 / 60)
	T.eq(#named(s.model, "Suction"), 0, "no charge for a late client")
	T.eq(#soundsWith(s.log, "charge"), 0, "no charge sound")
	T.eq(#named(s.model, "Beam"), 3, "beam at once")
	local release = s.loaded[s.model]["rbxassetid://release"]
	T.near(release.TimePosition, 0.5, 1e-9, "release animation skipped ahead")
	T.eq(s.loaded[s.model]["rbxassetid://charge"], nil, "charge animation not loaded")
	mock.advance(CLEANUP - late - 0.05)
	T.truthy(mock.liveCount() > before.live, "cleanup too early")
	mock.advance(0.1)
	T.eq(mock.liveCount(), before.live, "cleanup on the server clock")
	s.fx:destroy()
end)

T.test("a cast that is already over plays nothing", function()
	local s = scene()
	local before = ready(s)
	T.eq(s.fx:onCast(s.model, mock.clock.now - (W + D + 0.1), mock.Vector3.new(0, 0, -1)), nil)
	mock.advance(0.1)
	T.eq(mock.liveCount(), before.live)
	T.eq(#s.log.sounds, 0)
	s.fx:destroy()
end)

T.test("dragon untagged mid-beam: cast and aura cleaned up at once, later signals do nothing", function()
	local s = scene()
	ready(s)
	s.fx:onCast(s.model, mock.clock.now, mock.Vector3.new(0, 0, -1))
	mock.advance(W + 0.5)
	local loop = soundsWith(s.log, "beamLoop")[1]
	s.fx:removeDragon(s.model)
	T.eq(mock.liveCount(s.base), 0, "instances left after untag")
	T.eq(mock.activeConnections(), 0, "connections left after untag")
	T.eq(mock.pendingTimers(), 0, "timers left after untag")
	T.truthy(not loop.playing, "beam loop stopped")
	T.truthy(not s.loaded[s.model]["rbxassetid://release"].playing, "release animation stopped")
	s.model:SetAttribute("AuraTier", "Ascended") -- the server may still change it
	mock.advance(CLEANUP)
	T.eq(mock.liveCount(s.base), 0, "nothing made after untag")
end)

T.test("untag then tag again: one attribute connection, the new aura follows the tier", function()
	local s = scene()
	s.fx:addDragon(s.model)
	s.fx:removeDragon(s.model)
	s.fx:addDragon(s.model)
	T.eq(attributeConnections(), 1, "AuraTier connections")
	s.model:SetAttribute("AuraTier", "Ascended")
	T.eq(s.fx:auraOf(s.model).tierName, "Ascended")
	s.fx:destroy()
	T.eq(mock.activeConnections(), 0)
end)

T.test("LOD: out of range plays nothing, the far band lowers emitter rates", function()
	local s = scene()
	ready(s)
	local aura = s.fx:auraOf(s.model)
	aura:updateLOD(10000)
	T.eq(aura.band, 4)
	T.eq(s.fx:onCast(s.model, mock.clock.now, mock.Vector3.new(0, 0, -1)), nil, "band 4")
	aura:updateLOD(200 * aura.scale)
	T.eq(aura.band, 3)
	s.fx:onCast(s.model, mock.clock.now, mock.Vector3.new(0, 0, -1))
	mock.advance(W + 0.15)
	local sparks = named(s.world, "Sparks")[1]
	T.near(sparks.Rate, Config.fx.emitters.Sparks.Rate * AuraKit.BAND_RATE[3], 1e-9, "far sparks rate")
	s.fx:destroy()
end)

T.test("overlapping casts: the first cast's cleanup leaves the second cast's animation playing", function()
	local s = scene()
	ready(s)
	s.fx:onCast(s.model, mock.clock.now, mock.Vector3.new(0, 0, -1))
	mock.advance(A.cooldown)
	s.fx:onCast(s.model, mock.clock.now, mock.Vector3.new(0, 0, -1)) -- second cast, charge playing
	local charge = s.loaded[s.model]["rbxassetid://charge"]
	T.truthy(charge.playing and charge.plays == 2, "second charge playing")
	mock.advance(CLEANUP - A.cooldown + 0.05) -- first cast's cleanup
	T.truthy(charge.playing, "second cast's charge animation was stopped by the first cast's cleanup")
	T.eq(s.log.loads, 3, "each animation loaded once")
	s.fx:destroy()
end)

T.finish("DragonBreathFX")
