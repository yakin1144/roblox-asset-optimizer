-- BreathLogic unit tests (pure Luau, no Roblox needed). Run: tests/luau/run.sh
local T = require("./t")
local mock = require("./mock")
local B = require("../../luau/BreathLogic")
local AuraKit = require("../../luau/AuraKit")
local Breath = require("../../examples/dragon-breath/DragonBreathConfig")

local A = Breath.ability
local function v(x, y, z)
	return { X = x, Y = y, Z = z }
end
local ORIGIN, FWD = v(0, 0, 0), v(0, 0, -1)
local NAN = 0 / 0

print("BreathLogic")

T.test("example ability config is valid", function()
	local ok, err = B.validate(A)
	T.truthy(ok, err)
end)

T.test("bad configs are rejected with a reason", function()
	local function with(k, val)
		local c = table.clone(A)
		c[k] = val
		return c
	end
	local cases = {
		{ with("cooldown", 2), "cooldown" },
		{ with("radius", -1), "radius" },
		{ with("shape", "sphere"), "shape" },
		{ with("damagePerTick", NAN), "damagePerTick" },
		{ with("minFactor", 1.5), "minFactor" },
		{ with("maxAimAngle", 270), "maxAimAngle" },
	}
	local cone = with("shape", "cone")
	cone.halfAngle = 95
	table.insert(cases, { cone, "halfAngle" })
	for _, case in cases do
		local ok, err = B.validate(case[1])
		T.eq(ok, false, case[2])
		T.truthy(tostring(err):find(case[2]), "reason mentions " .. case[2] .. ": " .. tostring(err))
	end
end)

T.test("cooldown: busy during the cast, cooling down after, ready later", function()
	local st = B.newState()
	T.truthy(B.request(st, 100, A))
	local ok, why = B.request(st, 101, A)
	T.eq(ok, false)
	T.eq(why, "busy")
	ok, why = B.request(st, 100 + A.windup + A.duration + A.recovery + 0.01, A)
	T.eq(ok, false)
	T.eq(why, "cooldown")
	T.truthy(B.request(st, 100 + A.cooldown, A), "ready after the cooldown")
end)

T.test("damage ticks: one every tickInterval during the beam", function()
	local ticks = B.ticks(A)
	T.eq(#ticks, 9) -- 1.8 s / 0.2 s
	T.near(ticks[1], A.windup, 1e-9)
	T.near(ticks[9], A.windup + 8 * 0.2, 1e-9)
	T.truthy(ticks[9] <= A.windup + A.duration, "last tick inside the beam")
end)

T.test("aim: inside the limit is kept, outside is clamped to the limit", function()
	local a = B.clampAim(FWD, v(0.2, 0, -1), 35)
	T.near(a.X, 0.2 / math.sqrt(1.04), 1e-9)
	local c = B.clampAim(FWD, v(1, 0, 0), 35) -- 90 degrees off
	local angle = math.deg(math.acos(-c.Z))
	T.near(angle, 35, 1e-6, "clamped angle")
	T.near(math.sqrt(c.X ^ 2 + c.Y ^ 2 + c.Z ^ 2), 1, 1e-9, "unit length")
end)

T.test("aim: NaN, inf, zero, wrong types or straight back fall back to the facing", function()
	for _, bad in { v(NAN, 0, -1), v(math.huge, 0, 0), v(0, 0, 0), "left", 42, true, { X = "1" }, v(0, 0, 1) } do
		local a = B.clampAim(FWD, bad, 35)
		T.eq(a.Z, -1, "fallback for " .. tostring(bad))
	end
	local a = B.clampAim(FWD, nil, 35)
	T.eq(a.Z, -1, "nil")
end)

T.test("beam shape: inside, too far, too wide, behind", function()
	T.eq((B.inBeam(ORIGIN, FWD, v(0, 0, -10), 30, 2.5)), true)
	T.eq((B.inBeam(ORIGIN, FWD, v(0, 0, -31), 30, 2.5)), false)
	T.eq((B.inBeam(ORIGIN, FWD, v(2.6, 0, -10), 30, 2.5)), false)
	T.eq((B.inBeam(ORIGIN, FWD, v(0, 0, 5), 30, 2.5)), false)
end)

T.test("cone shape: angle and range", function()
	T.eq((B.inCone(ORIGIN, FWD, v(5, 0, -10), 30, 30)), true) -- 26.6 degrees
	T.eq((B.inCone(ORIGIN, FWD, v(10, 0, -10), 30, 30)), false) -- 45 degrees
	T.eq((B.inCone(ORIGIN, FWD, v(0, 0, -40), 30, 30)), false)
end)

T.test("falloff: full until falloffStart, minFactor at range, linear between", function()
	T.eq(B.damageAt(10, A), 12)
	T.eq(B.damageAt(18, A), 12)
	T.near(B.damageAt(30, A), 12 * 0.6, 1e-9)
	T.near(B.damageAt(24, A), 12 * 0.8, 1e-9)
end)

T.test("targets: nearest first, capped, line of sight, bad positions skipped", function()
	local cands = {}
	for i = 1, 9 do
		table.insert(cands, { id = "p" .. i, position = v(0, 0, -3 * i), radius = 1.5 })
	end
	table.insert(cands, { id = "nan", position = v(NAN, 0, -5) })
	table.insert(cands, { id = "side", position = v(20, 0, -5) })
	local hits = B.selectTargets(ORIGIN, FWD, cands, A, function(c)
		return c.id ~= "p2" -- behind a wall
	end)
	T.eq(#hits, A.maxTargets)
	T.eq(hits[1].id, "p1")
	T.eq(hits[2].id, "p3", "p2 blocked")
	for i = 2, #hits do
		T.truthy(hits[i].distance >= hits[i - 1].distance, "sorted")
	end
	for _, h in hits do
		T.truthy(h.id ~= "nan" and h.id ~= "side")
	end
end)

T.test("target radius reaches a body whose centre is just outside the beam", function()
	local hits = B.selectTargets(ORIGIN, FWD, { { id = "edge", position = v(3.5, 0, -10), radius = 1.5 } }, A)
	T.eq(#hits, 1)
end)

T.test("a spoofed client aim cannot widen the hit area", function()
	-- client claims to aim 90 degrees right at a player standing there
	local victim = { id = "victim", position = v(15, 0, 0), radius = 1.5 }
	local dir = B.clampAim(FWD, v(1, 0, 0), A.maxAimAngle)
	local hits = B.selectTargets(ORIGIN, dir, { victim }, A)
	T.eq(#hits, 0, "the clamped breath misses a target 90 degrees away")
end)

T.test("DragonBreathConfig fx: every emitter and beam uses real property names", function()
	mock.reset()
	AuraKit.setRuntime(mock.runtime())
	for name, props in Breath.fx.emitters do
		local ok, err = pcall(AuraKit.apply, mock.new("ParticleEmitter"), props, 1)
		T.truthy(ok, name .. ": " .. tostring(err))
	end
	for i, layer in Breath.fx.beams do
		local ok, err = pcall(AuraKit.apply, mock.new("Beam"), layer, 1)
		T.truthy(ok, "beam " .. i .. ": " .. tostring(err))
	end
end)

T.finish("BreathLogic")
