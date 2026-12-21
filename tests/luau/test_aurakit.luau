-- AuraKit unit tests (plain Luau CLI, Roblox mocked). Run: tests/luau/run.sh
local T = require("./t")
local mock = require("./mock")
local AuraKit = require("../../luau/AuraKit")
local DragonAura = require("../../examples/dragon-breath/DragonAuraConfig")

AuraKit.setRuntime(mock.runtime())

-- A rest-pose dragon: Model > MeshPart (PrimaryPart) > bones, SurfaceAppearance,
-- marker Attachments. Positions are Roblox studs.
local function scene(size)
	mock.reset()
	local model = mock.new("Model", { Name = "IceDragon", ExtentsSize = size or mock.Vector3.new(5.8, 5.8, 12) })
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
	spine.Parent = head
	local sa = mock.new("SurfaceAppearance", { EmissiveStrength = 1, EmissiveTint = mock.Color3.new(1, 1, 1) })
	sa.Parent = mesh
	local mouth = mock.new("Attachment", { Name = "AuraMouth", WorldCFrame = mock.CFrame.new(0, 4.32, -6.0) })
	mouth.Parent = mesh
	local body = mock.new("Attachment", { Name = "AuraBody", WorldCFrame = mock.CFrame.new(0, 2.9, 0) })
	body.Parent = mesh
	local sceneSet = {}
	for inst in mock.live do
		sceneSet[inst] = true
	end
	return { model = model, mesh = mesh, head = head, sa = sa, mouthMarker = mouth, set = sceneSet }
end

local function auraEmitters(s)
	local out = {}
	for _, d in s.model:GetDescendants() do
		if d.ClassName == "ParticleEmitter" then
			table.insert(out, d)
		end
	end
	return out
end

print("AuraKit")

T.test("example config: every tier builds with real Roblox property names and types", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	for _, tier in { "Hatchling", "Awakened", "Ascended" } do
		aura:setTier(tier)
		mock.advance(0.1)
	end
	T.truthy(#auraEmitters(s) > 0, "no emitters made")
	aura:destroy()
end)

T.test("setTier tweens the glow; destroy restores the original glow", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	aura:setTier("Awakened")
	mock.advance(1)
	T.near(s.sa.EmissiveStrength, 1.1, 1e-9, "strength")
	T.near(s.sa.EmissiveTint.G, 0xd4 / 255, 1e-9, "tint")
	aura:destroy()
	T.eq(s.sa.EmissiveStrength, 1, "restored strength")
	T.eq(s.sa.EmissiveTint.G, 1, "restored tint")
end)

T.test("tier change stops old emitters and deletes them after their particles expire", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	aura:setTier("Hatchling")
	local old = aura.active[1].emitter
	T.eq(old.Enabled, true, "old emitter on")
	aura:setTier("Awakened")
	T.eq(old.Enabled, false, "old emitter stopped at once")
	T.truthy(mock.live[old], "old emitter kept while its particles live")
	mock.advance(3.05) -- Motes lifetime max 3 s
	T.truthy(not mock.live[old], "old emitter deleted")
	aura:destroy()
end)

T.test("enter burst emits once (Rate 0 + Emit) and cleans itself up", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	aura:setTier("Hatchling")
	mock.advance(5)
	local before = mock.liveCount(s.set)
	aura:setTier("Awakened") -- enter = "Awaken"
	local emitted, burstEmitters = 0, 0
	for _, e in auraEmitters(s) do
		if e.__emitted > 0 then
			emitted += e.__emitted
			burstEmitters += 1
			T.eq(e.Rate, 0, "burst emitter Rate")
		end
	end
	T.eq(emitted, 81, "AwakenFlash 1 + AwakenShards 50 + AwakenFrostWave 30")
	T.eq(burstEmitters, 3)
	mock.advance(5)
	-- Hatchling: Body part + weld, Motes, Chest attachment, light = 5.
	-- Awakened after cleanup: Body part + weld, Wisps, Motes, Chest, light = 6,
	-- plus the GroundInner socket the frost wave used (part + weld), which stays
	-- for the next burst like every socket = 8.
	T.eq(before, 5, "instances before")
	T.eq(mock.liveCount(s.set), 8, "burst and old tier cleaned up")
	T.truthy(aura.sockets.GroundInner, "GroundInner socket kept for reuse")
	aura:destroy()
end)

T.test("LOD: no property writes while the band stays the same", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	aura:setTier("Awakened")
	mock.advance(1)
	local w0 = mock.writes
	for _ = 1, 200 do
		aura:updateLOD(30)
	end
	T.eq(mock.writes - w0, 0, "writes in the same band")
	T.eq(aura.bandChanges, 0)
	aura:updateLOD(80) -- past near * 1.1
	T.eq(aura.band, 2)
	T.eq(mock.writes - w0, 2 * #aura.active + 1, "one write per property on a band change")
	aura:destroy()
end)

T.test("LOD: hysteresis stops flicker at a band edge", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	aura:setTier("Awakened")
	for _, d in { 59, 61, 65, 62, 64, 58 } do
		aura:updateLOD(d) -- wobbling around near = 60, inside the 54..66 dead zone
	end
	T.eq(aura.bandChanges, 0, "no change inside the dead zone")
	aura:updateLOD(67)
	T.eq(aura.band, 2)
	aura:updateLOD(56)
	T.eq(aura.band, 2, "needs < 54 to come back")
	aura:updateLOD(53)
	T.eq(aura.band, 1)
	aura:destroy()
end)

T.test("LOD: rates per band, maxBand respected, everything off out of range", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	aura:setTier("Awakened")
	local wisps, motes = aura.active[1], aura.active[2]
	aura:updateLOD(100)
	T.eq(wisps.emitter.Rate, 12, "band 2 wisps rate")
	T.eq(motes.emitter.Enabled, true)
	aura:updateLOD(200)
	T.near(wisps.emitter.Rate, 24 * 0.2, 1e-9, "band 3 wisps rate")
	T.eq(motes.emitter.Enabled, false, "motes stop past maxBand 2")
	T.eq(aura.light.inst.Enabled, false, "light off past band 2")
	aura:updateLOD(400)
	T.eq(wisps.emitter.Enabled, false, "band 4 off")
	T.eq(wisps.emitter.Rate, 0)
	T.eq(aura:burst("Evolve"), 0, "bursts skipped out of range")
	aura:destroy()
end)

T.test("LOD distance runs from the camera at lod.hz", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	aura:setTier("Awakened")
	mock.camera = mock.Vector3.new(0, 0, 300)
	mock.advance(0.3) -- 4 Hz: one update
	T.eq(aura.band, 4)
	mock.camera = mock.Vector3.new(0, 0, 20)
	mock.advance(0.3)
	T.eq(aura.band, 1)
	aura:destroy()
end)

T.test("follow sockets move to the animated bone every frame (not when out of range)", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	local mouth = aura:socket("Mouth")
	T.eq(mouth.ClassName, "Attachment")
	T.eq(mouth.Parent, s.mesh, "attachment lives in the rig's part")
	-- marker converted into the bone's space (rest pose)
	local p = mouth.WorldCFrame
	T.near(p.Y, 4.32, 1e-9)
	T.near(p.Z, -6.0, 1e-9)
	mock.engineSet(s.head, "TransformedWorldCFrame", mock.CFrame.new(0, 6.0, -5.0)) -- head rears up
	mock.advance(1 / 60)
	T.near(mouth.WorldCFrame.Y, 6.0 + (4.32 - 4.82), 1e-9, "follows the bone")
	aura:updateLOD(400)
	local w = mouth.__writes
	mock.advance(0.5)
	T.eq(mouth.__writes, w, "no per-frame writes out of range")
	aura:destroy()
end)

T.test("childBone sockets are a Bone parented to the rig bone", function()
	local s = scene()
	local cfg = table.clone(DragonAura)
	cfg.sockets = { Mouth = { bone = "Head", childBone = true, offset = { 0, -0.5, -1.2 } } }
	local aura = AuraKit.new(s.model, cfg)
	local m = aura:socket("Mouth")
	T.eq(m.ClassName, "Bone")
	T.eq(m.Parent, s.head)
	T.eq(aura.frameConn, nil, "no per-frame connection")
	aura:destroy()
end)

T.test("a missing marker warns and falls back to the offset", function()
	local s = scene()
	s.mouthMarker:Destroy()
	local aura = AuraKit.new(s.model, DragonAura)
	aura:socket("Mouth")
	T.eq(#mock.warnings, 1)
	T.truthy(mock.warnings[1]:find("AuraMouth"), "warning names the marker")
	aura:destroy()
end)

T.test("volume sockets are invisible, non-colliding, welded parts", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	local v = aura:socket("Body")
	T.eq(v.ClassName, "Part")
	T.eq(v.Transparency, 1)
	T.eq(v.CanCollide, false)
	T.eq(v.CanQuery, false)
	T.eq(v.Massless, true)
	T.eq(v.Anchored, false)
	local weld = v:FindFirstChild("WeldConstraint")
	T.truthy(weld and weld.Part0 == s.mesh and weld.Part1 == v, "welded to the PrimaryPart")
	aura:destroy()
end)

T.test("bone + volume sockets: an anchored invisible part follows the bone (shapes work)", function()
	local s = scene()
	local cfg = table.clone(DragonAura)
	cfg.scale = 2
	cfg.sockets = { MouthVolume = { bone = "Head", volume = { 5, 5, 5 }, offset = { 0, -0.5, -1.2 } } }
	local aura = AuraKit.new(s.model, cfg)
	local p = aura:socket("MouthVolume")
	T.eq(p.ClassName, "Part")
	T.truthy(p.Anchored and not p.CanCollide and not p.CanQuery and not p.CanTouch and not p.CastShadow)
	T.eq(p.Transparency, 1)
	T.near(p.Size.X, 10, 1e-9, "size scales with the model")
	T.near(p.CFrame.Y, 4.82 - 1.0, 1e-9, "starts at bone + scaled offset")
	mock.engineSet(s.head, "TransformedWorldCFrame", mock.CFrame.new(0, 6.0, -5.0))
	mock.advance(1 / 60)
	T.near(p.CFrame.Y, 6.0 - 1.0, 1e-9, "follows the animated bone")
	local e = mock.new("ParticleEmitter")
	AuraKit.apply(e, { Shape = "Sphere", ShapeStyle = "Surface", ShapeInOut = "Inward" }, 1)
	e.Parent = p -- a shaped emitter in a part: legal and uses the part's size
	aura:destroy()
	T.eq(p.Parent, nil, "destroyed with the aura")
end)

T.test("numbers scale with the model (referenceSize)", function()
	local s = scene(mock.Vector3.new(11.6, 11.6, 24)) -- twice the size
	local aura = AuraKit.new(s.model, DragonAura)
	T.near(aura.scale, 2, 1e-9)
	aura:setTier("Awakened")
	local wisps = aura.active[1].emitter
	T.near(wisps.Size.Keypoints[2].Value, 10, 1e-9, "Size x2")
	T.near(wisps.ZOffset, -5, 1e-9, "ZOffset x2")
	T.near(aura:socket("Body").Size.Z, 24, 1e-9, "volume x2")
	T.near(aura.light.inst.Range, 32, 1e-9, "light range x2")
	aura:destroy()
end)

T.test("destroy leaves nothing behind: instances, connections, timers", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	aura:setTier("Hatchling")
	aura:setTier("Awakened")
	aura:burst("Evolve")
	aura:setTier("Ascended")
	mock.advance(0.2) -- mid-burst, mid-retire, mid-tween
	T.truthy(mock.liveCount(s.set) > 0)
	aura:destroy()
	T.eq(mock.liveCount(s.set), 0, "instances left")
	T.eq(mock.activeConnections(), 0, "connections left")
	T.eq(mock.pendingTimers(), 0, "timers left")
	mock.advance(10) -- late timers must not touch anything
	T.eq(mock.liveCount(s.set), 0)
	aura:destroy() -- twice is fine
end)

T.test("same tier twice is a no-op", function()
	local s = scene()
	local aura = AuraKit.new(s.model, DragonAura)
	aura:setTier("Awakened")
	mock.advance(5)
	local w, n = mock.writes, mock.created
	aura:setTier("Awakened")
	T.eq(mock.writes, w)
	T.eq(mock.created, n)
	aura:destroy()
end)

T.test("bad configs fail early with a clear message", function()
	local s = scene()
	T.errors(function()
		AuraKit.new(s.model, { tiers = {}, lod = { near = 60, mid = 62, far = 260 } })
	end, "overlap")
	local aura = AuraKit.new(s.model, DragonAura)
	T.errors(function()
		aura:setTier("Mythic")
	end, "unknown tier")
	T.errors(function()
		aura:burst("Nope")
	end, "unknown burst")
	aura:destroy()
	local cfg = table.clone(DragonAura)
	cfg.emitters = { Wisps = { Lifetme = 1 } } -- typo
	cfg.tiers = { A = { emitters = { { template = "Wisps", socket = "Chest" } } } }
	local a2 = AuraKit.new(s.model, cfg)
	T.errors(function()
		a2:setTier("A")
	end, "not a valid member")
	a2:destroy()
	T.errors(function()
		AuraKit.color("#12345")
	end, "bad colour")
end)

T.finish("AuraKit")
