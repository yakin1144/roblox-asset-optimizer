-- DragonAuraConfig (ModuleScript in ReplicatedStorage): the Ice Dragon's three
-- aura tiers for AuraKit. Pure data, tuned for a 12-stud dragon and scaled
-- with the model. The emitters that also appear in the rendered benchmark
-- (benchmarks/dragon/make_fx.py) use its numbers, and
-- tests/shared/check_shared.py fails if they drift apart. Game only: Motes.
-- The render's violet is #7a45ff because Blender's AgX view desaturates
-- #8b7bff; the game keeps the brief's #8b7bff.
--
-- Textures: upload the PNGs (View > Asset Manager > Import, right-click >
-- Copy Asset ID) and paste "rbxassetid://<id>". Empty = Roblox's default
-- sprite, so it still runs before you upload.
local TEX = {
	aura = "", -- assets/vfx/generated/aura_grid8x8.png (8x8 flipbook)
	shard = "", -- assets/vfx/generated/shard.png
	star = "", -- assets/vfx/kenney-particle-pack/star_05.png (CC0)
	circle = "", -- assets/vfx/kenney-particle-pack/circle_05.png (CC0)
	smoke = "", -- assets/vfx/kenney-particle-pack/smoke_04.png (CC0)
}

local PAL = {
	core = "#ffffff",
	cyan = "#9fefff",
	azure = "#47c9ff",
	deep = "#2a6bff",
	violet = "#8b7bff",
}
local ICE_SMOKE = { { 0, "#bdefff" }, { 1, "#5aaeea" } }

return {
	palette = PAL,
	referenceSize = 12, -- studs: the dragon length these numbers were tuned for

	-- Place Attachments with these names on the dragon in Studio (rest pose)
	-- where each effect should start; AuraKit follows the named bone.
	sockets = {
		Mouth = { bone = "Head", marker = "AuraMouth", offset = { 0, -0.3, -1.1 } },
		-- the same point as a moving invisible part, for shaped emitters
		-- (the breath's inward Sphere suction); an Attachment emits from a point
		MouthVolume = { bone = "Head", marker = "AuraMouth", offset = { 0, -0.3, -1.1 }, volume = { 16, 16, 16 } },
		-- a small one for the charge sparkles
		MouthSmall = { bone = "Head", marker = "AuraMouth", offset = { 0, -0.3, -1.1 }, volume = { 3, 3, 3 } },
		Chest = { bone = "Spine_02", marker = "AuraChest" },
		-- volumes are welded to the model's PrimaryPart; offsets assume it is
		-- the dragon MeshPart (its CFrame is the mesh's bounding-box centre)
		Body = { volume = { 8, 5, 12 }, marker = "AuraBody" },
		BodyLarge = { volume = { 10, 6, 14 }, marker = "AuraBody" },
		Ground = { volume = { 14, 0.2, 14 }, marker = "AuraGround", offset = { 0, -2.8, 0 } },
		GroundInner = { volume = { 10, 0.2, 10 }, marker = "AuraGround", offset = { 0, -2.8, 0 } },
	},

	emitters = {
		Wisps = {
			Texture = TEX.aura,
			FlipbookLayout = "Grid8x8",
			FlipbookMode = "OneShot",
			Shape = "Cylinder",
			EmissionDirection = "Top",
			Rate = 24,
			Lifetime = { 0.8, 1.2 },
			Speed = { 1.5, 3 },
			Acceleration = { 0, 3, 0 },
			Size = { { 0, 3 }, { 0.5, 5 }, { 1, 3.5 } },
			Transparency = { { 0, 1 }, { 0.25, 0.35 }, { 0.7, 0.5 }, { 1, 1 } },
			Color = { { 0, "#c8f7ff" }, { 0.5, PAL.azure }, { 1, PAL.deep } },
			Brightness = 1.3,
			LightEmission = 1,
			LightInfluence = 0,
			Orientation = "FacingCameraWorldUp",
			LockedToPart = true,
			ZOffset = -2.5, -- behind the body: the silhouette stays readable
		},
		Flames = {
			Texture = TEX.aura,
			FlipbookLayout = "Grid8x8",
			FlipbookMode = "OneShot",
			Shape = "Cylinder",
			EmissionDirection = "Top",
			Rate = 44,
			Lifetime = { 0.9, 1.3 },
			Speed = { 2, 3.5 },
			Acceleration = { 0, 3.5, 0 },
			Size = { { 0, 5 }, { 0.5, 8.5 }, { 1, 6 } },
			Transparency = { { 0, 1 }, { 0.25, 0.45 }, { 0.7, 0.6 }, { 1, 1 } },
			Color = { { 0, "#9fefff" }, { 0.35, "#6fcfff" }, { 0.7, "#8a5cff" }, { 1, PAL.violet } },
			Brightness = 0.8, -- kept dim: the beam core and the evolve flash are the value peaks
			LightEmission = 1,
			LightInfluence = 0,
			Orientation = "FacingCameraWorldUp",
			LockedToPart = true,
			ZOffset = -4,
		},
		Motes = {
			Texture = TEX.circle,
			Shape = "Box",
			Rate = 6,
			Lifetime = { 2, 3 },
			Speed = { 0.3, 0.8 },
			SpreadAngle = { 180, 180 },
			Size = { { 0, 0.3 }, { 1, 0.15 } },
			Transparency = { { 0, 1 }, { 0.2, 0.2 }, { 0.8, 0.3 }, { 1, 1 } },
			Color = "#d6ecff",
			Brightness = 1.4,
			LightEmission = 1,
			LightInfluence = 0,
		},
		AwakenFlash = {
			Texture = TEX.star,
			Rate = 0,
			Lifetime = 0.2,
			Speed = 0,
			Size = { { 0, 16 }, { 1, 6 } },
			Transparency = { { 0, 0 }, { 1, 1 } },
			Color = "#e8fbff",
			Brightness = 6,
			LightEmission = 1,
			LightInfluence = 0,
			LockedToPart = true,
			ZOffset = 6,
		},
		EvolveFlash = { -- behind the body, so the new form reads as a backlit silhouette
			Texture = TEX.star,
			Rate = 0,
			Lifetime = 0.12,
			Speed = 0,
			Size = { { 0, 18 }, { 1, 6 } },
			Transparency = { { 0, 0 }, { 1, 1 } },
			Color = "#f2fdff",
			Brightness = 8,
			LightEmission = 1,
			LightInfluence = 0,
			LockedToPart = true,
			ZOffset = -3,
		},
		AwakenShards = {
			Texture = TEX.shard,
			Rate = 0,
			Lifetime = { 0.5, 1.0 },
			Speed = { 35, 70 },
			SpreadAngle = { 180, 180 },
			Drag = 2.5,
			Acceleration = { 0, -30, 0 },
			Size = { { 0, 1.6 }, { 1, 0.5 } },
			Orientation = "VelocityParallel",
			Color = "#c8f7ff",
			Brightness = 4,
			LightEmission = 1,
			LightInfluence = 0,
		},
		EvolveShards = {
			Texture = TEX.shard,
			Rate = 0,
			Lifetime = { 0.5, 1.1 },
			Speed = { 45, 90 },
			SpreadAngle = { 180, 180 },
			Drag = 2.5,
			Acceleration = { 0, -30, 0 },
			Size = { { 0, 2 }, { 1, 0.6 } },
			Orientation = "VelocityParallel",
			Color = "#e8fbff",
			Brightness = 5,
			LightEmission = 1,
			LightInfluence = 0,
		},
		-- frost waves: slow enough (with Drag) to stop about 13 studs out, so a
		-- close camera is not veiled (Roblox has no camera fade for particles).
		-- Check in Studio that a Disc sends them outward along the ground.
		AwakenFrostWave = {
			Texture = TEX.smoke,
			Rate = 0,
			Shape = "Disc",
			ShapePartial = 0.6, -- emit from the outer 40 % of the disc (an annulus)
			Lifetime = { 1.0, 1.6 },
			Speed = { 18, 32 },
			Drag = 3.5,
			Rotation = { 0, 360 },
			Size = { { 0, 2.5 }, { 1, 8 } },
			Transparency = { { 0, 0.35 }, { 1, 1 } },
			Color = ICE_SMOKE,
			LightEmission = 0,
			LightInfluence = 0,
		},
		FrostWave = {
			Texture = TEX.smoke,
			Rate = 0,
			Shape = "Disc",
			ShapePartial = 0.6, -- emit from the outer 40 % of the disc (an annulus)
			Lifetime = { 1.2, 1.9 },
			Speed = { 24, 40 },
			Drag = 3,
			Rotation = { 0, 360 },
			Size = { { 0, 3 }, { 1, 10 } },
			Transparency = { { 0, 0.3 }, { 1, 1 } },
			Color = ICE_SMOKE,
			LightEmission = 0,
			LightInfluence = 0,
		},
	},

	tiers = {
		Hatchling = {
			emissive = 0.35,
			tint = "#7fd4ff",
			tweenTime = 0.8,
			emitters = { { template = "Motes", socket = "Body", rate = 3, maxBand = 2 } },
			light = { socket = "Chest", color = PAL.cyan, brightness = 0.6, range = 10 },
		},
		Awakened = {
			emissive = 1.1,
			tint = "#7fd4ff",
			tweenTime = 0.5,
			enter = "Awaken",
			emitters = {
				{ template = "Wisps", socket = "Body", rate = 24, maxBand = 3 },
				{ template = "Motes", socket = "Body", rate = 6, maxBand = 2 },
			},
			light = { socket = "Chest", color = PAL.cyan, brightness = 1.5, range = 16 },
		},
		Ascended = {
			emissive = 2.4, -- keep <= ~3: large values clamp to white (SurfaceAppearance docs)
			tint = "#a8c8ff",
			tweenTime = 0.4,
			enter = "Evolve",
			emitters = {
				{ template = "Flames", socket = "BodyLarge", rate = 44, maxBand = 3 },
				{ template = "Motes", socket = "BodyLarge", rate = 10, maxBand = 2 },
			},
			light = { socket = "Chest", color = PAL.violet, brightness = 2.5, range = 22 },
		},
	},

	bursts = {
		Awaken = {
			emit = {
				{ template = "AwakenFlash", socket = "Chest", count = 1 },
				{ template = "AwakenShards", socket = "Chest", count = 50, maxBand = 2 },
				{ template = "AwakenFrostWave", socket = "GroundInner", count = 30, maxBand = 2 },
			},
			light = { socket = "Chest", color = PAL.core, brightness = 6, range = 30, time = 0.5 },
		},
		Evolve = {
			emit = {
				{ template = "EvolveFlash", socket = "Chest", count = 1 },
				{ template = "EvolveShards", socket = "Chest", count = 90, maxBand = 2 },
				{ template = "FrostWave", socket = "Ground", count = 40, maxBand = 2 },
			},
			light = { socket = "Chest", color = PAL.core, brightness = 8, range = 40, time = 0.6 },
		},
	},

	-- studs from the camera (divided by the model scale); hz <= 10
	lod = { near = 60, mid = 140, far = 260, hz = 4, hysteresis = 0.1 },
}
