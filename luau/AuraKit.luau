--!nonstrict
-- AuraKit: tiered creature auras (surface glow, socket emitters, lights,
-- one-shot bursts) with distance LOD and complete cleanup.
--
-- CLIENT-side cosmetics only. The server owns tier changes and damage and
-- tells clients (a RemoteEvent or an attribute); each client runs AuraKit.
--
--   local AuraKit = require(ReplicatedStorage.AuraKit)
--   local aura = AuraKit.new(dragon, require(ReplicatedStorage.DragonAuraConfig))
--   aura:setTier("Awakened")   -- tween glow, swap emitters, play the enter burst
--   aura:burst("Evolve")       -- one-shot burst from config.bursts
--   aura:destroy()             -- removes everything it made, restores the glow
--
-- Rules it follows (see references/creatures-and-auras.md):
--   * Data only: tiers, sockets, emitters and bursts are plain tables.
--   * No endless emitters: tier emitters stop on tier change / destroy and
--     are deleted after their particles expire; bursts use Rate 0 + Emit()
--     and are deleted after `lifetime`.
--   * Emitter properties are written only when the LOD band changes (Roblox:
--     "property changes to ParticleEmitters can have a dramatic impact on
--     performance", performance-optimization/improve.md).
--   * It does not read UserGameSettings.SavedQualityLevel (Roblox design
--     guide: scripts should not, the engine scales effects itself).
--
-- Sockets (config.sockets):
--   { bone = "Head", offset = {x, y, z} }  Attachment in the rig's part, moved
--       every frame to the animated bone (Bone.TransformedWorldCFrame). A
--       ParticleEmitter must sit in a part or an Attachment within one, so
--       this is the safe default. offset is in the bone's own axes, studs.
--   { bone = "Head", childBone = true }    a child Bone instead: no per-frame
--       cost ("the child bone's world position will be relative to the parent
--       bone's position", Bone docs); check in Studio that effects follow.
--   marker = "AuraMouth"                   (any socket) the name of an
--       Attachment you placed in Studio, on the model in its rest pose, where
--       the effect should start. AuraKit turns it into the offset, so there is
--       no axis maths. Missing marker = warning, then `offset` is used.
--   { part = "HumanoidRootPart", offset }  Attachment in a part.
--   { part = ..., volume = {x, y, z} }     invisible welded Part of that size,
--       for Box / Sphere / Cylinder / Disc emitters (on an Attachment, particles
--       spawn from a single point).
--   { bone = "Head", volume = {x, y, z} }  the same shape on a moving bone: an
--       anchored invisible Part that follows the animated bone every frame
--       (e.g. an inward Sphere suction at the mouth).

local AuraKit = {}
AuraKit.__index = AuraKit

-- Rate multiplier per LOD band: 1 near, 2 mid, 3 far, 4 out of range (off).
AuraKit.BAND_RATE = { 1, 0.5, 0.2, 0 }

local DEFAULT_LOD = { near = 60, mid = 140, far = 260, hz = 4, hysteresis = 0.1 }

---------------------------------------------------------------------------
-- Runtime: Roblox by default; tests inject a mock with AuraKit.setRuntime.
---------------------------------------------------------------------------
local R = nil

local function robloxRuntime()
	local TweenService = game:GetService("TweenService")
	local RunService = game:GetService("RunService")
	return {
		new = Instance.new,
		Vector2 = Vector2,
		Vector3 = Vector3,
		CFrame = CFrame,
		Color3 = Color3,
		NumberRange = NumberRange,
		NumberSequence = NumberSequence,
		NumberSequenceKeypoint = NumberSequenceKeypoint,
		ColorSequence = ColorSequence,
		ColorSequenceKeypoint = ColorSequenceKeypoint,
		Enum = Enum,
		tween = function(inst, seconds, goal)
			local tw = TweenService:Create(
				inst,
				TweenInfo.new(seconds, Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
				goal
			)
			tw:Play()
			return tw
		end,
		delay = task.delay,
		cancel = task.cancel,
		warn = warn,
		every = function(hz, fn)
			local step, acc = 1 / hz, 0
			return RunService.Heartbeat:Connect(function(dt)
				acc += dt
				if acc >= step then
					acc %= step
					fn()
				end
			end)
		end,
		everyFrame = function(fn)
			-- Heartbeat runs after animation and physics, so the next render
			-- uses this frame's pose
			return RunService.Heartbeat:Connect(fn)
		end,
		cameraPosition = function()
			local cam = workspace.CurrentCamera
			return cam and cam.CFrame.Position
		end,
	}
end

function AuraKit.setRuntime(rt)
	R = rt
end

local function rt()
	if R == nil then
		R = robloxRuntime()
	end
	return R
end

---------------------------------------------------------------------------
-- Plain data -> Roblox values
---------------------------------------------------------------------------
local function color(v)
	if type(v) == "string" then
		local h = v:gsub("#", "")
		local r, g, b = tonumber(h:sub(1, 2), 16), tonumber(h:sub(3, 4), 16), tonumber(h:sub(5, 6), 16)
		assert(r and g and b and #h == 6, "AuraKit: bad colour '" .. v .. "'")
		return rt().Color3.fromRGB(r, g, b)
	elseif type(v) == "table" and type(v[1]) == "number" then
		return rt().Color3.new(v[1], v[2], v[3])
	end
	return v
end
AuraKit.color = color

local function numberSequence(v, k)
	local r = rt()
	if type(v) == "number" then
		return r.NumberSequence.new(v * k)
	end
	assert(type(v) == "table" and #v >= 2, "AuraKit: a sequence needs >= 2 keypoints")
	assert(#v <= 20, "AuraKit: a sequence can have at most 20 keypoints")
	assert(v[1][1] == 0 and v[#v][1] == 1, "AuraKit: sequence time must start at 0 and end at 1")
	local kps = {}
	for i, p in v do
		kps[i] = r.NumberSequenceKeypoint.new(p[1], p[2] * k, (p[3] or 0) * k)
	end
	return r.NumberSequence.new(kps)
end

local function colorSequence(v)
	local r = rt()
	if type(v) == "string" then
		return r.ColorSequence.new(color(v))
	end
	assert(#v >= 2 and v[1][1] == 0 and v[#v][1] == 1, "AuraKit: colour keys must run 0..1")
	local kps = {}
	for i, p in v do
		kps[i] = r.ColorSequenceKeypoint.new(p[1], color(p[2]))
	end
	return r.ColorSequence.new(kps)
end

local function numberRange(v, k)
	if type(v) == "number" then
		return rt().NumberRange.new(v * k)
	end
	return rt().NumberRange.new(v[1] * k, v[2] * k)
end

-- How each ParticleEmitter property is converted. "*" = multiplied by the
-- model scale (studs). Anything not listed is written as given.
local PROPS = {
	Lifetime = "range",
	Speed = "range*",
	Rotation = "range",
	RotSpeed = "range",
	FlipbookFramerate = "range",
	Size = "seq*",
	Transparency = "seq",
	Squash = "seq",
	Color = "colors",
	SpreadAngle = "vec2",
	Acceleration = "vec3*",
	ZOffset = "num*",
	EmissionDirection = "NormalId",
	Orientation = "ParticleOrientation",
	FlipbookLayout = "ParticleFlipbookLayout",
	FlipbookMode = "ParticleFlipbookMode",
	Shape = "ParticleEmitterShape",
	ShapeStyle = "ParticleEmitterShapeStyle",
	ShapeInOut = "ParticleEmitterShapeInOut",
	-- Beam
	Width0 = "num*",
	Width1 = "num*",
	CurveSize0 = "num*",
	CurveSize1 = "num*",
	TextureLength = "num*",
	TextureMode = "TextureMode",
}

local function convert(prop, v, scale)
	if prop == "Texture" and v == "" then
		return nil -- asset not uploaded yet: keep the engine's default sprite
	end
	local kind = PROPS[prop]
	if kind == nil then
		return v
	end
	local k = if kind:sub(-1) == "*" then scale else 1
	kind = kind:gsub("%*$", "")
	if kind == "range" then
		return numberRange(v, k)
	elseif kind == "seq" then
		return numberSequence(v, k)
	elseif kind == "colors" then
		return colorSequence(v)
	elseif kind == "vec2" then
		return rt().Vector2.new(v[1], v[2])
	elseif kind == "vec3" then
		return rt().Vector3.new(v[1] * k, v[2] * k, v[3] * k)
	elseif kind == "num" then
		return v * k
	end
	return rt().Enum[kind][v] -- enum given by name, e.g. "Top"
end

-- Write plain-data properties onto an instance (ParticleEmitter, Beam...),
-- converting them like the config does. Returns the instance.
function AuraKit.apply(inst, props, scale)
	for prop, v in props do
		local value = convert(prop, v, scale or 1)
		if value ~= nil then
			inst[prop] = value
		end
	end
	return inst
end

local function maxLifetime(tpl)
	local l = tpl.Lifetime or 5
	return if type(l) == "number" then l else l[2]
end

local function findBone(model, name)
	for _, d in model:GetDescendants() do
		if d.Name == name and d:IsA("Bone") then
			return d
		end
	end
	return nil
end

---------------------------------------------------------------------------
-- Construction
---------------------------------------------------------------------------
function AuraKit.new(model, config)
	assert(model, "AuraKit.new: model is nil")
	assert(type(config) == "table" and config.tiers, "AuraKit.new: config needs tiers")
	local r = rt()
	local self = setmetatable({}, AuraKit)
	self.model = model
	self.config = config
	self.lod = table.clone(DEFAULT_LOD)
	for k, v in config.lod or {} do
		self.lod[k] = v
	end
	assert(self.lod.hz > 0 and self.lod.hz <= 10, "AuraKit: lod.hz must be in (0, 10]")
	local h = self.lod.hysteresis
	assert(
		self.lod.near * (1 + h) < self.lod.mid * (1 - h) and self.lod.mid * (1 + h) < self.lod.far * (1 - h),
		"AuraKit: lod bands overlap; spread near/mid/far or lower hysteresis"
	)
	self.scale = config.scale or 1
	if config.scale == nil and config.referenceSize then
		local size = model:GetExtentsSize()
		self.scale = math.max(size.X, size.Y, size.Z) / config.referenceSize
	end
	self.band = 1
	self.bandChanges = 0
	self.writes = 0 -- emitter/light property writes made by LOD (for tests)
	self.owned = {} -- every instance AuraKit created
	self.sockets = {}
	self.followers = {}
	self.active = {} -- current tier emitters {emitter, rate, maxBand, lifetime}
	self.light = nil
	self.tweens = {}
	self.timers = {}
	self.destroyed = false

	-- surfaces whose glow AuraKit drives; originals restored on destroy
	self.surfaces = {}
	local wanted = nil
	if config.surfaces then
		wanted = {}
		for _, n in config.surfaces do
			wanted[n] = true
		end
	end
	for _, d in model:GetDescendants() do
		if d:IsA("SurfaceAppearance") and (wanted == nil or wanted[d.Parent.Name]) then
			table.insert(self.surfaces, {
				sa = d,
				strength = d.EmissiveStrength,
				tint = d.EmissiveTint,
			})
		end
	end

	self.lodConn = r.every(self.lod.hz, function()
		self:updateLOD()
	end)
	return self
end

function AuraKit:_own(inst)
	table.insert(self.owned, inst)
	return inst
end

function AuraKit:_after(seconds, fn)
	local r = rt()
	local thread
	thread = r.delay(seconds, function()
		self.timers[thread] = nil
		if not self.destroyed then
			fn()
		end
	end)
	self.timers[thread] = true
	return thread
end

function AuraKit:_tween(inst, seconds, goal)
	local r = rt()
	local old = self.tweens[inst]
	if old then
		old:Cancel()
	end
	if seconds <= 0 then
		for k, v in goal do
			inst[k] = v
		end
		self.tweens[inst] = nil
		return
	end
	self.tweens[inst] = r.tween(inst, seconds, goal)
end

---------------------------------------------------------------------------
-- Sockets
---------------------------------------------------------------------------
function AuraKit:socket(name)
	local existing = self.sockets[name]
	if existing then
		return existing
	end
	local r = rt()
	local def = self.config.sockets and self.config.sockets[name]
	assert(def, "AuraKit: unknown socket '" .. tostring(name) .. "'")
	local o = def.offset or { 0, 0, 0 }
	local s = self.scale
	local offset = r.CFrame.new(o[1] * s, o[2] * s, o[3] * s)
	local marker = nil
	if def.marker then
		marker = self.model:FindFirstChild(def.marker, true)
		if marker == nil or not marker:IsA("Attachment") then
			r.warn(("AuraKit: marker '%s' not found in %s; socket '%s' uses its offset"):format(
				def.marker, self.model.Name, name))
			marker = nil
		end
	end
	local inst
	if def.bone then
		local bone = findBone(self.model, def.bone)
		assert(bone, "AuraKit: bone '" .. def.bone .. "' not found in " .. self.model.Name)
		if marker then
			-- both are rest-pose world CFrames (Bone.WorldCFrame ignores the
			-- animation), so this is the marker in the bone's own axes
			offset = bone.WorldCFrame:ToObjectSpace(marker.WorldCFrame)
		end
		if def.childBone then
			-- cheapest: a child Bone (check in Studio that effects follow)
			inst = r.new("Bone")
			inst.CFrame = offset
			inst.Parent = bone
		elseif def.volume then
			-- shaped emitters (Sphere, Box, ...) take their size from the part
			-- they sit in, and on an Attachment they emit from a single point,
			-- so a moving shape gets an anchored invisible part that follows
			-- the animated bone every frame
			local v = def.volume
			inst = r.new("Part")
			inst.Anchored = true
			inst.CanCollide = false
			inst.CanQuery = false
			inst.CanTouch = false
			inst.CastShadow = false
			inst.Transparency = 1
			inst.Size = r.Vector3.new(v[1] * s, v[2] * s, v[3] * s)
			inst.CFrame = bone.TransformedWorldCFrame * offset
			inst.Parent = self.model
			self:_follow({ part = inst, bone = bone, offset = offset })
		else
			-- default: an Attachment in the rig's part, moved to the animated
			-- bone every frame (emitters must sit in a part or in an
			-- Attachment within one, per the ParticleEmitter docs)
			inst = r.new("Attachment")
			inst.Parent = bone:FindFirstAncestorWhichIsA("BasePart")
			assert(inst.Parent, "AuraKit: bone '" .. def.bone .. "' is not inside a part")
			inst.WorldCFrame = bone.TransformedWorldCFrame * offset
			self:_follow({ att = inst, bone = bone, offset = offset })
		end
	else
		local base = if def.part then self.model:FindFirstChild(def.part, true) else self.model.PrimaryPart
		assert(base, "AuraKit: socket '" .. name .. "' needs a part (or model.PrimaryPart)")
		if marker then
			offset = base.CFrame:ToObjectSpace(marker.WorldCFrame)
		end
		if def.volume then
			-- shaped emitters (Box, Sphere, Cylinder, Disc) use the size of the
			-- part they sit in, so make an invisible part welded to `base`
			local v = def.volume
			inst = r.new("Part")
			inst.Anchored = false
			inst.CanCollide = false
			inst.CanQuery = false
			inst.CanTouch = false
			inst.CastShadow = false
			inst.Massless = true
			inst.Transparency = 1
			inst.Size = r.Vector3.new(v[1] * s, v[2] * s, v[3] * s)
			inst.CFrame = base.CFrame * offset
			local weld = r.new("WeldConstraint")
			weld.Part0 = base
			weld.Part1 = inst
			weld.Parent = inst
			inst.Parent = self.model
		else
			inst = r.new("Attachment")
			inst.CFrame = offset
			inst.Parent = base
		end
	end
	inst.Name = "AuraSocket_" .. name
	self.sockets[name] = self:_own(inst)
	return inst
end

-- Move a socket (Attachment or Part) to its animated bone every frame.
function AuraKit:_follow(f)
	table.insert(self.followers, f)
	if self.frameConn ~= nil then
		return
	end
	self.frameConn = rt().everyFrame(function()
		if self.band >= 4 then
			return -- nothing is visible: skip the per-frame writes
		end
		for _, x in self.followers do
			local cf = x.bone.TransformedWorldCFrame * x.offset
			if x.att then
				x.att.WorldCFrame = cf
			else
				x.part.CFrame = cf
			end
		end
	end)
end

---------------------------------------------------------------------------
-- Emitters and lights
---------------------------------------------------------------------------
function AuraKit:_emitter(templateName, socketName)
	local tpl = self.config.emitters and self.config.emitters[templateName]
	assert(tpl, "AuraKit: unknown emitter template '" .. tostring(templateName) .. "'")
	local e = rt().new("ParticleEmitter")
	e.Name = "Aura_" .. templateName
	AuraKit.apply(e, tpl, self.scale)
	e.Enabled = false
	e.Parent = self:socket(socketName)
	return self:_own(e), tpl
end

function AuraKit:_light(spec)
	local l = rt().new(spec.class or "PointLight")
	l.Name = "AuraLight"
	l.Color = color(spec.color or "#ffffff")
	l.Range = (spec.range or 12) * self.scale
	l.Brightness = 0
	l.Shadows = false
	l.Parent = self:socket(spec.socket)
	return self:_own(l)
end

local function destroyNow(self, inst)
	local i = table.find(self.owned, inst)
	if i then
		table.remove(self.owned, i)
	end
	self.tweens[inst] = nil
	inst:Destroy()
end

-- Stop an emitter and delete it once its last particle has expired.
function AuraKit:_retire(e, lifetime)
	e.Enabled = false
	self:_after(lifetime, function()
		destroyNow(self, e)
	end)
end

---------------------------------------------------------------------------
-- LOD
---------------------------------------------------------------------------
function AuraKit:bandFor(distance)
	local lod, h, cur = self.lod, self.lod.hysteresis, self.band
	local band = 1
	for i, limit in { lod.near, lod.mid, lod.far } do
		-- leaving a band needs (1 + h) x the limit, coming back (1 - h) x
		local edge = if cur > i then limit * (1 - h) else limit * (1 + h)
		if distance > edge then
			band = i + 1
		end
	end
	return band
end

function AuraKit:_applyBand()
	local mult = AuraKit.BAND_RATE[self.band]
	for _, slot in self.active do
		local on = self.band <= slot.maxBand and mult > 0
		slot.emitter.Rate = slot.rate * mult
		slot.emitter.Enabled = on
		self.writes += 2
	end
	if self.light then
		local spec = self.light.spec
		local on = self.band <= (spec.maxBand or 2)
		self.light.inst.Enabled = on
		self.writes += 1
	end
end

-- Called lod.hz times a second. Writes nothing unless the band changes.
function AuraKit:updateLOD(distanceOverride)
	if self.destroyed then
		return
	end
	local d = distanceOverride
	if d == nil then
		local cam = rt().cameraPosition()
		if cam == nil then
			return
		end
		d = (cam - self.model:GetPivot().Position).Magnitude
	end
	local band = self:bandFor(d / self.scale)
	if band ~= self.band then
		self.band = band
		self.bandChanges += 1
		self:_applyBand()
	end
end

---------------------------------------------------------------------------
-- Tiers and bursts
---------------------------------------------------------------------------
function AuraKit:setTier(name, instant)
	assert(not self.destroyed, "AuraKit: setTier after destroy")
	local tier = self.config.tiers[name]
	assert(tier, "AuraKit: unknown tier '" .. tostring(name) .. "'")
	if self.tierName == name then
		return
	end
	self.tierName = name
	local seconds = if instant then 0 else (tier.tweenTime or 0.6)

	-- old tier: emitters stop and are deleted after their particles expire
	for _, slot in self.active do
		self:_retire(slot.emitter, slot.lifetime)
	end
	self.active = {}
	if self.light then
		local old = self.light.inst
		self:_tween(old, seconds, { Brightness = 0 })
		self:_after(seconds, function()
			destroyNow(self, old)
		end)
		self.light = nil
	end

	-- glow: SurfaceAppearance emissive (script-writable)
	for _, s in self.surfaces do
		self:_tween(s.sa, seconds, {
			EmissiveStrength = tier.emissive or s.strength,
			EmissiveTint = if tier.tint then color(tier.tint) else s.tint,
		})
	end

	-- new tier emitters and light
	for _, spec in tier.emitters or {} do
		local e, tpl = self:_emitter(spec.template, spec.socket)
		table.insert(self.active, {
			emitter = e,
			rate = spec.rate or tpl.Rate or 10,
			maxBand = spec.maxBand or 3,
			lifetime = maxLifetime(tpl),
		})
	end
	if tier.light then
		local l = self:_light(tier.light)
		self.light = { inst = l, spec = tier.light }
		self:_tween(l, seconds, { Brightness = tier.light.brightness or 1 })
	end
	self:_applyBand()

	if tier.enter then
		self:burst(tier.enter)
	end
end

function AuraKit:burst(name)
	assert(not self.destroyed, "AuraKit: burst after destroy")
	local b = self.config.bursts and self.config.bursts[name]
	assert(b, "AuraKit: unknown burst '" .. tostring(name) .. "'")
	if self.band >= 4 then
		return 0 -- out of range: skip the whole burst
	end
	local made, longest = {}, 0
	for _, spec in b.emit or {} do
		if self.band <= (spec.maxBand or 3) then
			local e, tpl = self:_emitter(spec.template, spec.socket)
			e.Rate = 0
			local count = spec.count or 10
			if self.band == 3 then
				count = math.max(1, math.floor(count * 0.5))
			end
			e:Emit(count)
			table.insert(made, e)
			longest = math.max(longest, maxLifetime(tpl))
		end
	end
	if b.light and self.band <= (b.light.maxBand or 2) then
		local l = self:_light(b.light)
		l.Brightness = b.light.brightness or 4
		self:_tween(l, b.light.time or 0.4, { Brightness = 0 })
		table.insert(made, l)
		longest = math.max(longest, b.light.time or 0.4)
	end
	local lifetime = b.lifetime or longest
	self:_after(lifetime, function()
		for _, inst in made do
			destroyNow(self, inst)
		end
	end)
	return #made
end

---------------------------------------------------------------------------
-- Cleanup
---------------------------------------------------------------------------
function AuraKit:destroy()
	if self.destroyed then
		return
	end
	self.destroyed = true
	local r = rt()
	if self.lodConn then
		self.lodConn:Disconnect()
	end
	if self.frameConn then
		self.frameConn:Disconnect()
	end
	for thread in self.timers do
		r.cancel(thread)
	end
	self.timers = {}
	for _, tw in self.tweens do
		tw:Cancel()
	end
	self.tweens = {}
	for _, s in self.surfaces do
		s.sa.EmissiveStrength = s.strength
		s.sa.EmissiveTint = s.tint
	end
	for i = #self.owned, 1, -1 do
		self.owned[i]:Destroy()
	end
	self.owned, self.active, self.sockets, self.followers = {}, {}, {}, {}
	self.light = nil
end

function AuraKit:count()
	return #self.owned
end

return AuraKit
