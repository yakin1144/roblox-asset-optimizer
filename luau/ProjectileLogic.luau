--!strict
-- ProjectileLogic: the rules of a projectile ability (fireball, arrow, orb)
-- as pure functions with no Roblox calls, so they run in unit tests outside
-- Studio. It is the partner of BreathLogic for things that fly.
--
-- The SERVER decides everything: if a cast may start (cooldown), where it
-- points (clamp the client's aim first with BreathLogic.clampAim), where the
-- ball lands (a sweep the server runs, passed in as a callback), when it
-- lands (distance / speed) and who the blast hits and for how much. Clients
-- only ask to cast, then play the flight and impact effects from the launch
-- time the server broadcasts (use positionAt to place the ball each frame).
--
-- The sweep callback on Roblox, one Heartbeat step at a time:
--   local function sweep(from, displacement, radius)
--       local hit = workspace:Spherecast(from, radius, displacement, params)
--       return hit and hit.Distance or nil   -- distance travelled at contact
--   end
--
-- Vectors are anything with numeric X, Y, Z fields (a Roblox Vector3 works).

local ProjectileLogic = {}

export type Vec = { X: number, Y: number, Z: number }

export type Config = {
	windup: number, -- s, charge before the ball leaves the mouth
	recovery: number, -- s, after the launch, before the caster can act
	cooldown: number, -- s, from cast start to the next cast
	speed: number, -- studs / s
	range: number, -- studs, the ball bursts here if it hits nothing
	radius: number, -- studs, ball radius for the sweep (0 = a ray)
	damage: number, -- at the blast centre
	blastRadius: number, -- studs
	minFactor: number?, -- damage factor at the blast edge (0..1, default 0.5)
	maxTargets: number,
	maxAimAngle: number, -- degrees a client aim may differ from the facing
	burstAtRange: boolean?, -- false: a miss fizzles with no blast (default true)
}

export type Sweep = (from: Vec, displacement: Vec, radius: number) -> number?

export type Ball = {
	origin: Vec,
	dir: Vec, -- unit
	position: Vec,
	travelled: number, -- studs
	time: number, -- s since launch, exact (distance / speed)
	done: boolean,
	hit: boolean, -- true: touched something; false: reached range
}

local function finite(n: number): boolean
	return n == n and n ~= math.huge and n ~= -math.huge
end

local function isFiniteVec(v: any): boolean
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

local function vec(x: number, y: number, z: number): Vec
	return { X = x, Y = y, Z = z }
end

local function unit(v: Vec): Vec
	local l = math.sqrt(v.X * v.X + v.Y * v.Y + v.Z * v.Z)
	if l < 1e-9 then
		return vec(0, 0, -1)
	end
	return vec(v.X / l, v.Y / l, v.Z / l)
end

-- Validate a config once at startup. Returns ok, message.
function ProjectileLogic.validate(c: Config): (boolean, string?)
	local ok, err = pcall(function()
		for _, k in { "windup", "cooldown", "speed", "range", "damage", "blastRadius", "maxTargets" } do
			local v = (c :: any)[k]
			if type(v) ~= "number" or not finite(v) or v <= 0 then
				error(k .. " must be a positive number", 0)
			end
		end
		for _, k in { "recovery", "radius" } do
			local v = (c :: any)[k]
			if type(v) ~= "number" or not finite(v) or v < 0 then
				error(k .. " must be >= 0", 0)
			end
		end
		if c.cooldown < c.windup + c.recovery then
			error("cooldown must cover windup + recovery", 0)
		end
		if c.minFactor ~= nil and (c.minFactor < 0 or c.minFactor > 1) then
			error("minFactor must be in 0..1", 0)
		end
		if type(c.maxAimAngle) ~= "number" or c.maxAimAngle < 0 or c.maxAimAngle > 180 then
			error("maxAimAngle must be in 0..180", 0)
		end
	end)
	return ok, if ok then nil else tostring(err)
end

-- Cast state for one caster.
export type State = { readyAt: number, busyUntil: number, startedAt: number? }

function ProjectileLogic.newState(): State
	return { readyAt = -math.huge, busyUntil = -math.huge, startedAt = nil }
end

-- May a cast start at `now`? Starts it if so. Returns ok, reason. The caster
-- is busy for windup + recovery; the ball then flies on its own.
function ProjectileLogic.request(state: State, now: number, c: Config): (boolean, string?)
	if now < state.busyUntil then
		return false, "busy"
	end
	if now < state.readyAt then
		return false, "cooldown"
	end
	state.startedAt = now
	state.busyUntil = now + c.windup + c.recovery
	state.readyAt = now + c.cooldown
	return true, nil
end

-- A new ball at `origin` flying along `dir` (the server's clamped aim).
function ProjectileLogic.launch(origin: Vec, dir: Vec): Ball
	assert(isFiniteVec(origin), "origin must be a finite vector")
	local o = vec(origin.X, origin.Y, origin.Z)
	return {
		origin = o,
		dir = unit(dir),
		position = vec(o.X, o.Y, o.Z),
		travelled = 0,
		time = 0,
		done = false,
		hit = false,
	}
end

-- Advance the ball by dt seconds with one sweep. Returns true once it has
-- landed (this step or before). The landing time is exact: distance / speed.
function ProjectileLogic.step(ball: Ball, dt: number, c: Config, sweep: Sweep?): boolean
	if ball.done then
		return true
	end
	local stepLen = math.min(c.speed * math.max(dt, 0), c.range - ball.travelled)
	local d = ball.dir
	local contact = if sweep and stepLen > 0
		then sweep(ball.position, vec(d.X * stepLen, d.Y * stepLen, d.Z * stepLen), c.radius)
		else nil
	local moved = stepLen
	if contact ~= nil and finite(contact) and contact <= stepLen then
		moved = math.max(contact, 0)
		ball.hit = true
		ball.done = true
	end
	local p = ball.position
	ball.position = vec(p.X + d.X * moved, p.Y + d.Y * moved, p.Z + d.Z * moved)
	ball.travelled += moved
	ball.time = ball.travelled / c.speed
	if ball.travelled >= c.range - 1e-9 then
		ball.done = true
	end
	return ball.done
end

-- The whole flight with a single sweep (fine for fast balls and a static
-- world; step() each Heartbeat for slow ones, so targets that move into the
-- path are caught).
function ProjectileLogic.flight(origin: Vec, dir: Vec, c: Config, sweep: Sweep?): Ball
	local ball = ProjectileLogic.launch(origin, dir)
	ProjectileLogic.step(ball, c.range / c.speed, c, sweep)
	return ball
end

-- Does a landed ball make a blast? A hit always does; a miss only when
-- burstAtRange is not false.
function ProjectileLogic.bursts(ball: Ball, c: Config): boolean
	return ball.done and (ball.hit or c.burstAtRange ~= false)
end

-- Where a client draws the ball `t` seconds after launch. `landed` is the
-- landing distance once the server has said where it burst.
function ProjectileLogic.positionAt(origin: Vec, dir: Vec, c: Config, t: number, landed: number?): Vec
	local u = unit(dir)
	local dist = math.clamp(c.speed * t, 0, landed or c.range)
	return vec(origin.X + u.X * dist, origin.Y + u.Y * dist, origin.Z + u.Z * dist)
end

-- Blast damage at `distance` from the centre to the target's surface: full at
-- the centre, linear down to minFactor at the edge.
function ProjectileLogic.blastDamage(distance: number, c: Config): number
	local minF = if c.minFactor ~= nil then c.minFactor else 0.5
	local t = math.clamp(distance / c.blastRadius, 0, 1)
	return c.damage * (1 + (minF - 1) * t)
end

export type Candidate = { id: any, position: Vec, radius: number? }
export type Hit = { id: any, distance: number, damage: number }

-- Who the blast hits. Candidates come from the server's own query (never the
-- client); `hasLineOfSight(candidate)` lets the server raycast from the centre.
function ProjectileLogic.blastTargets(
	center: Vec,
	candidates: { Candidate },
	c: Config,
	hasLineOfSight: ((Candidate) -> boolean)?
): { Hit }
	local hits: { Hit } = {}
	if not isFiniteVec(center) then
		return hits
	end
	for _, cand in candidates do
		if isFiniteVec(cand.position) then
			local dx, dy, dz = cand.position.X - center.X, cand.position.Y - center.Y, cand.position.Z - center.Z
			local d = math.max(math.sqrt(dx * dx + dy * dy + dz * dz) - (cand.radius or 0), 0)
			if d <= c.blastRadius and (hasLineOfSight == nil or hasLineOfSight(cand)) then
				hits[#hits + 1] = { id = cand.id, distance = d, damage = ProjectileLogic.blastDamage(d, c) }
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

return ProjectileLogic
