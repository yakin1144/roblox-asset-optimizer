-- ProjectileLogic unit tests (pure Luau, no Roblox needed). Run: tests/luau/run.sh
local T = require("./t")
local mock = require("./mock")
local AuraKit = require("../../luau/AuraKit")
local P = require("../../luau/ProjectileLogic")
local B = require("../../luau/BreathLogic")
local Fireball = require("../../examples/dragon-fireball/FireballConfig")

local A = Fireball.ability
local function v(x, y, z)
	return { X = x, Y = y, Z = z }
end
local NAN = 0 / 0
local FWD = v(0, 0, -1)
-- the rendered benchmark: mouth at the release frame, target face at z = -11.3
local MOUTH = v(0, 1.99, -1.99)
local FACE_Z = -11.3

-- a flat wall facing +Z at z = FACE_Z: contact distance for a sphere of radius r
local function wall(from, disp, r)
	if disp.Z >= 0 then
		return nil
	end
	local len = math.sqrt(disp.X ^ 2 + disp.Y ^ 2 + disp.Z ^ 2)
	local dz = disp.Z / len
	local d = (from.Z - r - FACE_Z) / -dz
	if d >= 0 and d <= len then
		return d
	end
	return nil
end

print("ProjectileLogic")

T.test("example fireball config is valid", function()
	local ok, err = P.validate(A)
	T.truthy(ok, err)
end)

T.test("bad configs are rejected with a reason", function()
	local function with(k, val)
		local c = table.clone(A)
		c[k] = val
		return c
	end
	local cases = {
		{ with("speed", 0), "speed" },
		{ with("range", NAN), "range" },
		{ with("recovery", -1), "recovery" },
		{ with("radius", -0.1), "radius" },
		{ with("cooldown", 1), "cooldown" },
		{ with("minFactor", 2), "minFactor" },
		{ with("maxTargets", 0), "maxTargets" },
		{ with("maxAimAngle", 200), "maxAimAngle" },
	}
	for _, case in cases do
		local ok, err = P.validate(case[1])
		T.truthy(not ok, "should reject " .. case[2])
		T.truthy(tostring(err):find(case[2]), "reason mentions " .. case[2] .. ": " .. tostring(err))
	end
end)

T.test("cooldown and busy window", function()
	local s = P.newState()
	T.truthy((P.request(s, 10, A)))
	local ok, why = P.request(s, 10.5, A)
	T.truthy(not ok and why == "busy")
	ok, why = P.request(s, 10 + A.windup + A.recovery + 0.01, A)
	T.truthy(not ok and why == "cooldown")
	T.truthy((P.request(s, 10 + A.cooldown, A)))
end)

T.test("flight lands on the target face at the rendered impact frame", function()
	local ball = P.flight(MOUTH, FWD, A, wall)
	T.truthy(ball.done and ball.hit)
	T.near(ball.travelled, (MOUTH.Z - FACE_Z) - A.radius, 1e-9, "distance")
	T.near(ball.position.Z, FACE_Z + A.radius, 1e-9, "ball centre stops one radius short")
	T.near(ball.time * 30, 83 - 74, 0.01, "frames of flight (render: launch 74, impact 83)")
	T.truthy(P.bursts(ball, A))
end)

T.test("Heartbeat steps land at the same place and time as one sweep", function()
	local one = P.flight(MOUTH, FWD, A, wall)
	local ball = P.launch(MOUTH, FWD)
	local steps = 0
	while not P.step(ball, 1 / 60, A, wall) do
		steps += 1
		T.truthy(steps < 1000, "never lands")
	end
	T.near(ball.travelled, one.travelled, 1e-9)
	T.near(ball.time, one.time, 1e-9)
	T.truthy(ball.hit)
	T.truthy(P.step(ball, 1 / 60, A, wall), "a landed ball stays landed")
	T.near(ball.travelled, one.travelled, 1e-9, "and does not move")
end)

T.test("a miss stops at range; burstAtRange decides the blast", function()
	local ball = P.flight(MOUTH, v(0, 1, 0), A, wall) -- straight up: no wall
	T.truthy(ball.done and not ball.hit)
	T.near(ball.travelled, A.range, 1e-9)
	T.near(ball.time, A.range / A.speed, 1e-9)
	T.truthy(P.bursts(ball, A))
	local fizzle = table.clone(A)
	fizzle.burstAtRange = false
	T.truthy(not P.bursts(ball, fizzle))
end)

T.test("a step never passes the range, even with a huge dt", function()
	local ball = P.launch(MOUTH, FWD)
	P.step(ball, 100, A, nil)
	T.near(ball.travelled, A.range, 1e-9)
	T.truthy(ball.done and not ball.hit)
end)

T.test("clients cannot aim behind or with NaN (BreathLogic.clampAim first)", function()
	local d = B.clampAim(FWD, v(NAN, 0, 0), A.maxAimAngle)
	T.near(d.Z, -1, 1e-9, "NaN aim falls back to facing")
	d = B.clampAim(FWD, v(1, 0, 0), A.maxAimAngle)
	T.near(math.deg(math.acos(-d.Z)), A.maxAimAngle, 1e-6, "sideways aim clamped to maxAimAngle")
	local ball = P.flight(MOUTH, d, A, wall)
	T.truthy(ball.hit, "clamped aim still reaches the wall")
end)

T.test("positionAt follows the flight and stops where the server says it landed", function()
	local landed = P.flight(MOUTH, FWD, A, wall).travelled
	local p0 = P.positionAt(MOUTH, FWD, A, -1, landed)
	T.near(p0.Z, MOUTH.Z, 1e-9, "before launch: at the mouth")
	local p = P.positionAt(MOUTH, FWD, A, 0.1, landed)
	T.near(p.Z, MOUTH.Z - A.speed * 0.1, 1e-9)
	local p2 = P.positionAt(MOUTH, FWD, A, 5, landed)
	T.near(p2.Z, MOUTH.Z - landed, 1e-9, "after landing: holds at the impact")
end)

T.test("blast damage: full at the centre, minFactor at the edge, clamped", function()
	T.near(P.blastDamage(0, A), A.damage, 1e-9)
	T.near(P.blastDamage(A.blastRadius, A), A.damage * A.minFactor, 1e-9)
	T.near(P.blastDamage(A.blastRadius * 3, A), A.damage * A.minFactor, 1e-9)
	T.near(P.blastDamage(A.blastRadius / 2, A), A.damage * (1 + A.minFactor) / 2, 1e-9)
end)

T.test("blast targets: radius, body size, line of sight, order, cap, bad input", function()
	local centre = v(0, 1, FACE_Z)
	local cands = {
		{ id = "near", position = v(1, 1, FACE_Z) },
		{ id = "edge", position = v(0, 1, FACE_Z + A.blastRadius + 1), radius = 1.5 }, -- body reaches in
		{ id = "far", position = v(0, 1, FACE_Z + 20) },
		{ id = "walled", position = v(2, 1, FACE_Z) },
		{ id = "nan", position = v(NAN, 0, 0) },
	}
	local hits = P.blastTargets(centre, cands, A, function(c)
		return c.id ~= "walled"
	end)
	T.eq(#hits, 2)
	T.eq(hits[1].id, "near")
	T.eq(hits[2].id, "edge")
	T.truthy(hits[1].damage > hits[2].damage, "closer takes more")
	local many = {}
	for i = 1, 20 do
		many[i] = { id = i, position = v(i * 0.1, 1, FACE_Z) }
	end
	T.eq(#P.blastTargets(centre, many, A), A.maxTargets)
	T.eq(#P.blastTargets(v(NAN, 0, 0), many, A), 0, "NaN centre hits nobody")
end)

T.test("FireballConfig fx: every emitter uses real property names and types", function()
	mock.reset()
	AuraKit.setRuntime(mock.runtime())
	for name, props in Fireball.fx.emitters do
		local ok, err = pcall(AuraKit.apply, mock.new("ParticleEmitter"), props, 1)
		T.truthy(ok, name .. ": " .. tostring(err))
	end
	for name in Fireball.fx.emitCounts do
		T.truthy(Fireball.fx.emitters[name], "emitCounts names a real emitter: " .. name)
	end
end)

T.finish("ProjectileLogic")
