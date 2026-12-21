--!strict
-- BreathLogic: the rules of a breath / beam ability as pure functions with no
-- Roblox calls, so they run in unit tests outside Studio.
--
-- The SERVER uses these to decide everything: if a cast may start, where it
-- points, who is hit, when and for how much. Clients only ask to cast and
-- play the effects. Never accept targets, hit positions or damage from a
-- client (see examples/dragon-breath/DragonBreathServer.server.luau).
--
-- Vectors are anything with numeric X, Y, Z fields (a Roblox Vector3 works).

local BreathLogic = {}

export type Vec = { X: number, Y: number, Z: number }

export type Config = {
	windup: number, -- s, charge before the breath leaves the mouth
	duration: number, -- s, how long the beam deals damage
	recovery: number, -- s, after the beam, before the caster can act
	cooldown: number, -- s, from cast start to the next cast
	tickInterval: number, -- s, time between damage ticks
	damagePerTick: number,
	range: number, -- studs
	radius: number, -- studs, beam half-width (shape "beam")
	halfAngle: number?, -- degrees (shape "cone")
	shape: string?, -- "beam" (default) or "cone"
	falloffStart: number?, -- studs, full damage until here
	minFactor: number?, -- damage factor at full range (0..1)
	maxTargets: number,
	maxAimAngle: number, -- degrees a client aim may differ from the facing
}

local function finite(n: number): boolean
	return n == n and n ~= math.huge and n ~= -math.huge
end

-- A Vector3 (or {X, Y, Z} table) with no NaN / inf parts. Clients can send
-- NaN through a RemoteEvent, so check everything they send.
function BreathLogic.isFiniteVec(v: any): boolean
	local t = typeof(v)
	if t ~= "Vector3" and t ~= "table" then
		return false
	end
	local x, y, z = v.X, v.Y, v.Z
	return type(x) == "number"
		and type(y) == "number"
		and type(z) == "number"
		and finite(x)
		and finite(y)
		and finite(z)
end

-- Validate a config once at startup. Returns ok, message.
function BreathLogic.validate(c: Config): (boolean, string?)
	local function pos(name: string, v: any)
		if type(v) ~= "number" or not finite(v) or v <= 0 then
			error(name .. " must be a positive number", 0)
		end
	end
	local ok, err = pcall(function()
		for _, k in { "windup", "duration", "tickInterval", "damagePerTick", "range", "maxTargets", "cooldown" } do
			pos(k, (c :: any)[k])
		end
		if type(c.recovery) ~= "number" or c.recovery < 0 then
			error("recovery must be >= 0", 0)
		end
		if c.cooldown < c.windup + c.duration + c.recovery then
			error("cooldown must cover windup + duration + recovery", 0)
		end
		local shape = c.shape or "beam"
		if shape == "beam" then
			pos("radius", c.radius)
		elseif shape == "cone" then
			pos("halfAngle", c.halfAngle)
			if (c.halfAngle :: number) >= 90 then
				error("halfAngle must be < 90", 0)
			end
		else
			error("shape must be 'beam' or 'cone'", 0)
		end
		if c.minFactor and (c.minFactor < 0 or c.minFactor > 1) then
			error("minFactor must be in 0..1", 0)
		end
		if c.maxAimAngle < 0 or c.maxAimAngle > 180 then
			error("maxAimAngle must be in 0..180", 0)
		end
	end)
	return ok, if ok then nil else tostring(err)
end

-- Cast state for one caster.
export type State = { readyAt: number, busyUntil: number, startedAt: number? }

function BreathLogic.newState(): State
	return { readyAt = -math.huge, busyUntil = -math.huge, startedAt = nil }
end

-- May a cast start at `now`? Starts it if so. Returns ok, reason.
function BreathLogic.request(state: State, now: number, c: Config): (boolean, string?)
	if now < state.busyUntil then
		return false, "busy"
	end
	if now < state.readyAt then
		return false, "cooldown"
	end
	state.startedAt = now
	state.busyUntil = now + c.windup + c.duration + c.recovery
	state.readyAt = now + c.cooldown
	return true, nil
end

-- Damage tick times, in seconds after the cast start.
function BreathLogic.ticks(c: Config): { number }
	local out = {}
	local n = math.max(1, math.floor(c.duration / c.tickInterval + 1e-9))
	for i = 0, n - 1 do
		out[#out + 1] = c.windup + i * c.tickInterval
	end
	return out
end

local function sub(a: Vec, b: Vec): (number, number, number)
	return a.X - b.X, a.Y - b.Y, a.Z - b.Z
end

local function len(x: number, y: number, z: number): number
	return math.sqrt(x * x + y * y + z * z)
end

local function unit(v: Vec): (number, number, number)
	local l = len(v.X, v.Y, v.Z)
	if l < 1e-9 then
		return 0, 0, -1
	end
	return v.X / l, v.Y / l, v.Z / l
end

-- Server aim: a client may suggest an aim, but it is clamped to within
-- maxAimAngle degrees of the caster's facing. Returns a unit {X, Y, Z}.
function BreathLogic.clampAim(forward: Vec, aim: any, maxAimAngle: number): Vec
	local fx, fy, fz = unit(forward)
	if not BreathLogic.isFiniteVec(aim) or len(aim.X, aim.Y, aim.Z) < 1e-6 then
		return { X = fx, Y = fy, Z = fz }
	end
	local ax, ay, az = unit(aim)
	local cosA = math.clamp(fx * ax + fy * ay + fz * az, -1, 1)
	local maxRad = math.rad(maxAimAngle)
	if math.acos(cosA) <= maxRad + 1e-9 then
		return { X = ax, Y = ay, Z = az }
	end
	-- part of aim perpendicular to forward
	local px, py, pz = ax - fx * cosA, ay - fy * cosA, az - fz * cosA
	local pl = len(px, py, pz)
	if pl < 1e-6 then
		return { X = fx, Y = fy, Z = fz } -- aim straight behind: keep facing
	end
	px, py, pz = px / pl, py / pl, pz / pl
	local c, s = math.cos(maxRad), math.sin(maxRad)
	return { X = fx * c + px * s, Y = fy * c + py * s, Z = fz * c + pz * s }
end

-- Shape tests. Return hit, distance along the aim.
function BreathLogic.inBeam(origin: Vec, dir: Vec, point: Vec, range: number, radius: number): (boolean, number)
	local dx, dy, dz = unit(dir)
	local x, y, z = sub(point, origin)
	local along = x * dx + y * dy + z * dz
	if along < 0 or along > range then
		return false, along
	end
	local cx, cy, cz = x - dx * along, y - dy * along, z - dz * along
	return len(cx, cy, cz) <= radius, along
end

function BreathLogic.inCone(origin: Vec, dir: Vec, point: Vec, range: number, halfAngle: number): (boolean, number)
	local dx, dy, dz = unit(dir)
	local x, y, z = sub(point, origin)
	local d = len(x, y, z)
	if d > range then
		return false, d
	end
	if d < 1e-6 then
		return true, 0
	end
	local cosA = (x * dx + y * dy + z * dz) / d
	return cosA >= math.cos(math.rad(halfAngle)), d
end

-- Damage for a target at `distance`: full until falloffStart, then linear
-- down to minFactor at range.
function BreathLogic.damageAt(distance: number, c: Config): number
	local start = c.falloffStart or c.range
	local minF = c.minFactor or 1
	if distance <= start then
		return c.damagePerTick
	end
	local t = math.clamp((distance - start) / math.max(c.range - start, 1e-6), 0, 1)
	return c.damagePerTick * (1 + (minF - 1) * t)
end

export type Candidate = { id: any, position: Vec, radius: number? }
export type Hit = { id: any, distance: number, damage: number }

-- Pick who a tick hits. `hasLineOfSight(candidate)` is a callback (the server
-- raycasts); candidates come from the server's own query, never the client.
function BreathLogic.selectTargets(
	origin: Vec,
	dir: Vec,
	candidates: { Candidate },
	c: Config,
	hasLineOfSight: ((Candidate) -> boolean)?
): { Hit }
	local hits: { Hit } = {}
	local shape = c.shape or "beam"
	for _, cand in candidates do
		if BreathLogic.isFiniteVec(cand.position) then
			local r = cand.radius or 0
			local inside, d
			if shape == "cone" then
				inside, d = BreathLogic.inCone(origin, dir, cand.position, c.range + r, c.halfAngle :: number)
			else
				inside, d = BreathLogic.inBeam(origin, dir, cand.position, c.range + r, c.radius + r)
			end
			if inside and (hasLineOfSight == nil or hasLineOfSight(cand)) then
				hits[#hits + 1] = { id = cand.id, distance = d, damage = BreathLogic.damageAt(d, c) }
			end
		end
	end
	table.sort(hits, function(a: Hit, b: Hit): boolean
		return a.distance < b.distance
	end)
	while #hits > c.maxTargets do
		table.remove(hits)
	end
	return hits
end

return BreathLogic
