--!nonstrict
-- DragonBreathFX (ModuleScript in ReplicatedStorage): the frost breath's
-- client cosmetics. Engine calls come in through `host`, so a whole cast
-- (timing, cleanup, late join, a dragon removed mid-cast) runs in the unit
-- tests with a mock; DragonBreathClient builds the Roblox host.
--   * One AuraKit aura per dragon, following its "AuraTier" attribute.
--   * A cast runs on the server's clock: every step is scheduled at
--     startedAt + t, so a late packet skips ahead instead of drifting.
--   * Everything a cast makes is destroyed at the end, or at once when the
--     dragon is untagged, destroyed or streamed out (removeDragon).
-- Phases: anticipation, charge, release, beam, impact, dissipation,
-- recovery, cleanup.
--
-- host = {
--   new(className) -> Instance
--   now() -> number                          server clock (Workspace:GetServerTimeNow)
--   delay(seconds, fn) -> handle, cancel(handle)
--   tween(inst, seconds, goal) -> Tween      (anything with :Cancel())
--   everyFrame(fn) -> connection             (RunService.Heartbeat)
--   raycast(origin, direction, exclude) -> Vector3?   the hit position
--   world                                    parent of the beam's end Attachment (Workspace.Terrain)
--   playSound(id, where, looped) -> handle, stopSound(handle)
--   track(model, id) -> AnimationTrack?      loaded once per dragon and id
--   shake(position)                          camera shake when the camera is near
-- }

local BreathFX = {}
BreathFX.__index = BreathFX

local function has(id)
	return type(id) == "string" and id ~= ""
end

function BreathFX.new(deps)
	assert(deps.AuraKit and deps.auraConfig and deps.config and deps.host, "DragonBreathFX.new: missing deps")
	local self = setmetatable({}, BreathFX)
	self.AuraKit = deps.AuraKit
	self.auraConfig = deps.auraConfig
	self.config = deps.config
	self.host = deps.host
	self.dragons = {} -- model -> { aura, conn, casts = { [cleanup] = true }, owner = { [track] = cleanup } }
	return self
end

---------------------------------------------------------------------------
-- Auras follow the server's AuraTier attribute
---------------------------------------------------------------------------
function BreathFX:addDragon(model)
	if not model:IsA("Model") or self.dragons[model] then
		return
	end
	local d = { casts = {}, owner = {} }
	d.aura = self.AuraKit.new(model, self.auraConfig)
	self.dragons[model] = d
	local function sync()
		if self.dragons[model] ~= d then
			return -- removed (or removed and added again): this aura is gone
		end
		local tier = model:GetAttribute("AuraTier")
		if type(tier) == "string" and self.auraConfig.tiers[tier] then
			d.aura:setTier(tier)
		end
	end
	d.conn = model:GetAttributeChangedSignal("AuraTier"):Connect(sync)
	sync()
end

-- Untagged, destroyed or streamed out: end its casts, then its aura.
function BreathFX:removeDragon(model)
	local d = self.dragons[model]
	if not d then
		return
	end
	self.dragons[model] = nil
	d.conn:Disconnect()
	for stop in table.clone(d.casts) do
		stop()
	end
	d.aura:destroy()
end

function BreathFX:auraOf(model)
	local d = self.dragons[model]
	return d and d.aura
end

function BreathFX:destroy()
	for model in table.clone(self.dragons) do
		self:removeDragon(model)
	end
end

---------------------------------------------------------------------------
-- Cast playback. Returns a function that ends the cast early, or nil when
-- nothing plays (dragon not streamed in, out of LOD range, or cast over).
---------------------------------------------------------------------------
function BreathFX:onCast(dragon, startedAt, localDir)
	local d = self.dragons[dragon]
	local h, AuraKit = self.host, self.AuraKit
	local A, FX, S, ANIM = self.config.ability, self.config.fx, self.config.sounds, self.config.anims
	if not d or not dragon.PrimaryPart or d.aura.band >= 4 then
		return nil -- not streamed in, or too far away to see
	end
	local W, D, REC = A.windup, A.duration, A.recovery
	local lateBy = h.now() - startedAt
	if lateBy > W + D then
		return nil -- the beam is already over
	end
	local aura = d.aura
	local rate = AuraKit.BAND_RATE[aura.band] -- LOD band when the cast starts
	local made, conns, loops, tweens, timers, tracks = {}, {}, {}, {}, {}, {}
	local done = false

	local function own(i)
		table.insert(made, i)
		return i
	end
	local function cleanup()
		if done then
			return
		end
		done = true
		d.casts[cleanup] = nil
		for t in timers do
			h.cancel(t)
		end
		for _, tw in tweens do
			tw:Cancel()
		end
		for _, c in conns do
			c:Disconnect()
		end
		for _, p in loops do
			h.stopSound(p)
		end
		for _, track in tracks do
			if d.owner[track] == cleanup then -- a newer cast may be playing it now
				d.owner[track] = nil
				track:Stop(0.2)
			end
		end
		for i = #made, 1, -1 do
			made[i]:Destroy()
		end
	end
	d.casts[cleanup] = true

	-- run fn at `t` seconds after the server's start (at once if that has
	-- passed). Absolute times, so a step scheduled inside another step still
	-- lands on the server clock.
	local function at(t, fn)
		local handle
		handle = h.delay(math.max(0, startedAt + t - h.now()), function()
			timers[handle] = nil
			if not done then
				fn()
			end
		end)
		timers[handle] = true
	end
	local function tween(inst, seconds, goal)
		table.insert(tweens, h.tween(inst, seconds, goal))
	end
	local function sound(id, where, looped)
		if not has(id) then
			return
		end
		local p = h.playSound(id, where, looped)
		if looped and p then
			table.insert(loops, p)
		end
	end
	local function stopLoops()
		for _, p in loops do
			h.stopSound(p)
		end
		table.clear(loops)
	end
	-- play one of the ability's clips at its configured speed; returns the track
	local speeds = self.config.animSpeeds or {}
	local function anim(key, late)
		local id = ANIM[key]
		if not has(id) then
			return nil
		end
		local track = h.track(dragon, id)
		if not track then
			return nil
		end
		local speed = speeds[key] or 1
		track:Play(0.1, 1, speed)
		local pos = late * speed -- seconds of clip already played on the server clock
		if pos > 0 and track.Length > 0 and pos < track.Length then
			track.TimePosition = pos
		end
		d.owner[track] = cleanup
		table.insert(tracks, track)
		return track
	end
	-- stop a clip this cast started (unless a newer cast took it over)
	local function stopAnim(track, fade)
		if track and d.owner[track] == cleanup then
			d.owner[track] = nil
			track:Stop(fade)
		end
	end
	local function emitter(name, parent)
		local tpl = FX.emitters[name]
		local e = own(h.new("ParticleEmitter"))
		AuraKit.apply(e, tpl, aura.scale)
		if rate < 1 then
			e.Rate = (tpl.Rate or 5) * rate -- far away: fewer particles
		end
		e.Name = name
		e.Enabled = false
		e.Parent = parent
		return e
	end
	local function light(spec, parent, brightness)
		local l = own(h.new("PointLight"))
		l.Color = AuraKit.color(spec.color)
		l.Range = spec.range * aura.scale
		l.Brightness = brightness
		l.Shadows = false
		l.Parent = parent
		return l
	end

	local mouth = aura:socket("Mouth")

	-- beam end point: raycast along the breath each frame (cosmetic only;
	-- the server does its own hit tests)
	local tip = own(h.new("Attachment"))
	tip.Name = "BreathTip"
	tip.Parent = h.world
	local function aimTip()
		local root = dragon.PrimaryPart
		if not root then
			return
		end
		local origin = mouth.WorldCFrame.Position
		local dir = root.CFrame:VectorToWorldSpace(localDir) * A.range
		tip.WorldPosition = h.raycast(origin, dir, dragon) or origin + dir
	end
	aimTip()

	-- 1. anticipation + 2. charge (skipped by a client that joins later)
	local chargeTrack, releaseTrack, recoverTrack
	if lateBy < W then
		chargeTrack = anim("charge", lateBy)
		local suction = emitter("Suction", aura:socket("MouthVolume")) -- a Sphere shape needs a part
		local twinkle = emitter("Twinkle", aura:socket("MouthSmall"))
		suction.Enabled = true
		local l = light(FX.mouthLight, mouth, 0)
		tween(l, math.max(0.05, W - lateBy), { Brightness = FX.mouthLight.brightness })
		sound(S.charge, mouth)
		at(0.25, function()
			twinkle.Enabled = true
		end)
		at(W, function()
			suction.Enabled = false
			twinkle.Enabled = false
		end)
	end

	-- 3. release + 4. beam
	local beams = {}
	at(W, function()
		stopAnim(chargeTrack, 0.1) -- 3-frame cross-fade into the release lunge, as in the render
		releaseTrack = anim("release", math.max(0, lateBy - W))
		emitter("Muzzle", mouth):Emit(1)
		sound(S.release, mouth)
		sound(S.beamLoop, mouth, true)
		for _, layer in FX.beams do
			local b = own(h.new("Beam"))
			AuraKit.apply(b, layer, aura.scale)
			local w0, w1 = b.Width0, b.Width1
			b.Attachment0 = mouth
			b.Attachment1 = tip
			b.Width0, b.Width1 = w0 * 0.5, w1 * 0.5 -- shoot out: thin, 1.25x in 0.1 s, settle at 1x
			b.Parent = mouth
			table.insert(beams, { beam = b, w0 = w0, w1 = w1 })
			tween(b, 0.1, { Width0 = w0 * 1.25, Width1 = w1 * 1.25 })
		end
		table.insert(conns, h.everyFrame(aimTip))
		h.shake(mouth.WorldCFrame.Position)
	end)
	at(W + 0.17, function()
		for _, s in beams do
			tween(s.beam, 0.15, { Width0 = s.w0, Width1 = s.w1 })
		end
	end)

	-- 5. impact at the beam's end
	local sparks, smoke, impactLight
	at(W + 0.1, function()
		sparks = emitter("Sparks", tip)
		smoke = emitter("Smoke", tip)
		sparks.Enabled, smoke.Enabled = true, true
		impactLight = light(FX.impactLight, tip, FX.impactLight.brightness)
		sound(S.impact, tip)
	end)

	-- 6. dissipation: beam thins out, loop stops, impact settles
	at(W + D, function()
		for _, s in beams do
			tween(s.beam, 0.33, { Width0 = s.w0 * 0.3, Width1 = s.w1 * 0.3 })
		end
		stopLoops()
		sound(S.beamStop, mouth)
		if sparks then
			sparks.Enabled, smoke.Enabled = false, false
			tween(impactLight, 0.5, { Brightness = 0 })
		end
	end)

	-- 7. recovery: the release clip is a loop, so it stops here (else it holds
	-- the open-mouth pose until the cleanup); recover plays, then hands back
	-- to the idle; frost steam from the mouth while the beam retracts
	at(W + D, function()
		stopAnim(releaseTrack, 0.13)
		recoverTrack = anim("recover", math.max(0, lateBy - W - D))
	end)
	at(W + D + REC, function()
		stopAnim(recoverTrack, 0.3)
	end)
	local steam
	at(W + D + 0.07, function()
		steam = emitter("Steam", mouth)
		steam.Enabled = true
	end)
	at(W + D + 0.33, function()
		for _, s in beams do
			s.beam.Enabled = false
		end
	end)
	at(W + D + 0.6, function()
		if steam then
			steam.Enabled = false
		end
	end)

	-- 8. cleanup once the last particle has expired (steam stops at W+D+0.6
	-- and lives up to 1.1 s; impact smoke stops at W+D and lives 1.4 s)
	at(W + D + REC + 2.2, cleanup)
	return cleanup
end

return BreathFX
