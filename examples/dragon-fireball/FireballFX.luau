--!nonstrict
-- FireballFX (ModuleScript in ReplicatedStorage): the Lava Dragon fireball's
-- client cosmetics. Engine calls come in through `host` (the same shape as
-- DragonBreathFX's, plus spherecast and the Vector3/CFrame constructors), so
-- a whole cast runs in the unit tests; FireballClient builds the Roblox host
-- and forwards the server's messages:
--   "cast"   charge at the mouth (anticipation + charge)
--   "launch" the ball flies along the server's path on the server clock
--   "impact" the blast plays where the server says the ball burst
-- Everything a cast makes is destroyed at the end, or at once when the
-- dragon is untagged, destroyed or streamed out (removeDragon).
--
-- host = {
--   new(className), now() (server clock), delay(seconds, fn), cancel(handle),
--   tween(inst, seconds, goal) -> Tween, everyFrame(fn) -> connection (PreRender),
--   spherecast(origin, radius, direction, range, exclude) -> distance?,
--   world (parent of the ball and blast parts: Workspace),
--   playSound(id, where, looped) -> handle, stopSound(handle),
--   track(model, id) -> AnimationTrack? (loaded once), shake(position),
--   Vector3, CFrame
-- }

local FireballFX = {}
FireballFX.__index = FireballFX

local function has(id)
	return type(id) == "string" and id ~= ""
end

function FireballFX.new(deps)
	assert(deps.AuraKit and deps.ProjectileLogic and deps.config and deps.host, "FireballFX.new: missing deps")
	local self = setmetatable({}, FireballFX)
	self.AuraKit = deps.AuraKit
	self.P = deps.ProjectileLogic
	self.config = deps.config
	self.host = deps.host
	self.dragons = {} -- model -> { rig = AuraKit?, cast = cast?, owner = { [track] = cast } }
	return self
end

function FireballFX:addDragon(model)
	if model:IsA("Model") and not self.dragons[model] then
		self.dragons[model] = { owner = {} }
	end
end

-- Untagged, destroyed or streamed out: end its cast, then its rig.
function FireballFX:removeDragon(model)
	local d = self.dragons[model]
	if not d then
		return
	end
	self.dragons[model] = nil
	if d.cast then
		d.cast.cleanup()
	end
	if d.rig then
		d.rig:destroy()
	end
end

function FireballFX:destroy()
	for model in table.clone(self.dragons) do
		self:removeDragon(model)
	end
end

-- AuraKit gives each dragon its mouth sockets (they follow the animated head
-- bone) and a distance band for LOD; no aura tiers here. Made on the first
-- message after the dragon's PrimaryPart has streamed in. Nil when nothing
-- should play: not tagged, not streamed in, or out of LOD range.
function FireballFX:rigOf(dragon)
	local d = self.dragons[dragon]
	if not d then
		return nil
	end
	if d.rig == nil and dragon.PrimaryPart then
		local FX = self.config.fx
		d.rig = self.AuraKit.new(dragon, { referenceSize = FX.referenceSize, sockets = FX.sockets, tiers = {}, emitters = {} })
	end
	if d.rig == nil or d.rig.band >= 4 then
		return nil
	end
	return d.rig
end

-- One cast = everything it made, cleaned up together.
function FireballFX:_newCast(dragon)
	local d = self.dragons[dragon]
	if d.cast then
		d.cast.cleanup()
	end
	local h, AuraKit, A, FX = self.host, self.AuraKit, self.config.ability, self.config.fx
	local rig = d.rig
	local rate = AuraKit.BAND_RATE[rig.band] -- LOD band when the cast starts
	local c = { made = {}, conns = {}, loops = {}, tweens = {}, timers = {}, tracks = {}, done = false }
	c.band, c.scale = rig.band, rig.scale

	function c.own(i)
		table.insert(c.made, i)
		return i
	end
	function c.cleanup()
		if c.done then
			return
		end
		c.done = true
		if d.cast == c then
			d.cast = nil
		end
		for t in c.timers do
			h.cancel(t)
		end
		for _, tw in c.tweens do
			tw:Cancel()
		end
		for _, conn in c.conns do
			conn:Disconnect()
		end
		for _, p in c.loops do
			h.stopSound(p)
		end
		for _, track in c.tracks do
			if d.owner[track] == c then -- a newer cast may be playing it now
				d.owner[track] = nil
				track:Stop(0.2)
			end
		end
		for i = #c.made, 1, -1 do
			c.made[i]:Destroy()
		end
	end
	function c.after(seconds, fn)
		local handle
		handle = h.delay(seconds, function()
			c.timers[handle] = nil
			if not c.done then
				fn()
			end
		end)
		c.timers[handle] = true
	end
	function c.tween(inst, seconds, goal)
		table.insert(c.tweens, h.tween(inst, seconds, goal))
	end
	function c.emitter(name, parent)
		local tpl = FX.emitters[name]
		local e = c.own(h.new("ParticleEmitter"))
		AuraKit.apply(e, tpl, c.scale)
		if rate < 1 then
			e.Rate = (tpl.Rate or 5) * rate -- far away: fewer particles
		end
		e.Name = name
		e.Enabled = false
		e.Parent = parent
		return e
	end
	function c.light(spec, parent, brightness)
		local l = c.own(h.new("PointLight"))
		l.Color = AuraKit.color(spec.color)
		l.Range = spec.range * c.scale
		l.Brightness = brightness
		l.Shadows = false
		l.Parent = parent
		return l
	end
	function c.sound(id, where, looped)
		if not has(id) then
			return nil
		end
		local p = h.playSound(id, where, looped)
		if looped and p then
			table.insert(c.loops, p)
		end
		return p
	end
	function c.stopLoop(p)
		local i = table.find(c.loops, p)
		if i then
			table.remove(c.loops, i)
			h.stopSound(p)
		end
	end
	-- play one of the ability's clips (config.anims[key]) at its configured
	-- speed (config.animSpeeds[key], default 1); returns the track
	function c.anim(key, lateBy)
		local id = self.config.anims[key]
		if not has(id) then
			return nil
		end
		local track = h.track(dragon, id)
		if not track then
			return nil
		end
		local speed = (self.config.animSpeeds or {})[key] or 1
		track:Play(0.1, 1, speed)
		local pos = lateBy * speed -- seconds of clip already played on the server clock
		if pos > 0 and track.Length > 0 and pos < track.Length then
			track.TimePosition = pos
		end
		d.owner[track] = c
		table.insert(c.tracks, track)
		return track
	end
	-- stop a clip this cast started (unless a newer cast took it over)
	function c.stopAnim(track, fade)
		if track and d.owner[track] == c then
			d.owner[track] = nil
			track:Stop(fade)
		end
	end
	function c.holder(position, size)
		-- invisible anchored part: emitters with shapes need a part, not a point
		local p = c.own(h.new("Part"))
		p.Name = "FireballFX"
		p.Anchored = true
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.CastShadow = false
		p.Transparency = 1
		p.Size = h.Vector3.new(size, size, size)
		p.CFrame = h.CFrame.new(position.X, position.Y, position.Z)
		p.Parent = h.world
		return p
	end

	d.cast = c
	-- safety net: nothing outlives the longest possible cast
	c.after(A.windup + A.range / A.speed + FX.smokeTime + 5, c.cleanup)
	return c
end

-- The cast in progress, or a new one if this client should see it.
function FireballFX:_castFor(dragon)
	local d = self.dragons[dragon]
	if not d then
		return nil
	end
	if d.cast then
		return d.cast -- keep playing even if the camera has moved out of range
	end
	if not self:rigOf(dragon) then
		return nil
	end
	return self:_newCast(dragon)
end

---------------------------------------------------------------------------
-- 1. anticipation + 2. charge
---------------------------------------------------------------------------
function FireballFX:onCast(dragon, startedAt)
	local rig = self:rigOf(dragon)
	if not rig then
		return nil
	end
	local h, A, FX = self.host, self.config.ability, self.config.fx
	local lateBy = h.now() - startedAt
	if lateBy >= A.windup then
		return nil -- the charge is over; "launch" still flies the ball
	end
	local c = self:_newCast(dragon)
	c.chargeTrack = c.anim("charge", lateBy)
	local mouth = rig:socket("Mouth")
	local suction = c.emitter("Suction", rig:socket("MouthVolume"))
	local orb = c.emitter("Orb", mouth)
	suction.Enabled = true
	orb.Enabled = true
	c.mouthLight = c.light(FX.mouthLight, mouth, 0)
	c.tween(c.mouthLight, math.max(0.05, A.windup - lateBy), { Brightness = FX.mouthLight.brightness })
	c.sound(self.config.sounds.charge, mouth)
	c.charge = { suction, orb }
	return c.cleanup
end

---------------------------------------------------------------------------
-- 3. release + 4. projectile
---------------------------------------------------------------------------
function FireballFX:onLaunch(dragon, launchAt, origin, dir)
	local c = self:_castFor(dragon)
	if not c then
		return nil
	end
	local h, A, FX, P = self.host, self.config.ability, self.config.fx, self.P
	local rig = self.dragons[dragon].rig
	for _, e in c.charge or {} do
		e.Enabled = false
	end
	if c.mouthLight then
		c.tween(c.mouthLight, 0.3, { Brightness = 0 })
	end
	-- the charge clip hands over to the release (3-frame blend, as in the
	-- render); the release is a held pose, so it stops after the recovery
	-- and the idle blends back in (8 frames)
	local sinceLaunch = math.max(0, h.now() - launchAt)
	c.stopAnim(c.chargeTrack, 0.1)
	local release = c.anim("release", sinceLaunch)
	c.after(math.max(0, A.recovery - sinceLaunch), function()
		c.stopAnim(release, 0.27)
	end)
	c.sound(self.config.sounds.launch, rig:socket("Mouth"))

	local ball = c.holder(origin, A.radius * 2 * c.scale)
	-- core and smoke start at the centre (an Attachment emits from a point);
	-- the flames fill the ball (a Sphere the size of the part)
	local centre = c.own(h.new("Attachment"))
	centre.Name = "FireballCentre"
	centre.Parent = ball
	c.ballEmitters = { c.emitter("BallCore", centre), c.emitter("BallFlames", ball), c.emitter("BallSmoke", centre) }
	for _, e in c.ballEmitters do
		e.Enabled = true
	end
	c.ballLight = c.light(FX.ballLight, ball, FX.ballLight.brightness)
	-- where this client sees the ball stop (cosmetic only), so it never pokes
	-- through a wall while the server's "impact" message is on its way
	c.stopAt = h.spherecast(origin, A.radius, dir, A.range, dragon) or A.range
	c.origin = origin
	local function place()
		local p = P.positionAt(origin, dir, A, h.now() - launchAt, c.landed or c.stopAt)
		ball.CFrame = h.CFrame.new(p.X, p.Y, p.Z)
	end
	place()
	table.insert(c.conns, h.everyFrame(place))
	return c.cleanup
end

---------------------------------------------------------------------------
-- 5. impact, 6. dissipation, 7. recovery, 8. cleanup
---------------------------------------------------------------------------
function FireballFX:onImpact(dragon, _at, center, bursts)
	local c = self:_castFor(dragon) -- joined mid-flight: still show the blast
	if not c then
		return nil
	end
	local h, FX, S = self.host, self.config.fx, self.config.sounds
	if c.origin then
		c.landed = (center - c.origin).Magnitude -- the server's word on where it burst
	end
	for _, e in c.ballEmitters or {} do
		e.Enabled = false -- live particles finish on their own
	end
	if c.ballLight then
		c.ballLight.Brightness = 0
	end
	if not bursts then
		c.after(1, c.cleanup)
		return c.cleanup
	end
	-- one invisible part per spawn size (FX.spotSizes, default 2 studs); size 0
	-- is a point: an Attachment at the centre of the default part
	local spots, point = {}, nil
	local function part(size)
		spots[size] = spots[size] or c.holder(center, size * c.scale)
		return spots[size]
	end
	local function spotFor(name)
		local size = (FX.spotSizes and FX.spotSizes[name]) or 2
		if size > 0 then
			return part(size)
		end
		if not point then
			point = c.own(h.new("Attachment"))
			point.Name = "FireballPoint"
			point.Parent = part(2)
		end
		return point
	end
	local spot = spotFor("Smoke")
	for name, n in FX.emitCounts do
		local e = c.emitter(name, spotFor(name))
		local count = if c.band >= 3 then math.ceil(n / 2) else n -- fewer when far away
		local gap = FX.emitGaps and FX.emitGaps[name]
		if gap then
			e:Emit(1)
			for i = 1, count - 1 do
				c.after(i * gap, function()
					e:Emit(1)
				end)
			end
		else
			e:Emit(count)
		end
	end
	local smoke = c.emitter("Smoke", spot)
	local embers = c.emitter("Embers", spot)
	smoke.Enabled, embers.Enabled = true, true
	local l = c.light(FX.impactLight, spot, FX.impactLight.brightness)
	c.tween(l, 1.5, { Brightness = 0 })
	c.sound(S.impact, spot)
	local burning = c.sound(S.burning, spot, true)
	h.shake(center)
	c.after(FX.smokeTime, function()
		smoke.Enabled, embers.Enabled = false, false
		if burning then
			c.stopLoop(burning)
		end
	end)
	-- the longest particle lifetime (smoke, 2.2 s) after emission stops
	c.after(FX.smokeTime + 2.3, c.cleanup)
	return c.cleanup
end

return FireballFX
