-- DragonBreathConfig (ModuleScript in ReplicatedStorage): the frost breath
-- ability. `ability` is read by the SERVER (rules, damage); `fx`, `sounds`
-- and `anims` are read by CLIENTS (cosmetics). Timing matches the rendered
-- benchmark at 30 fps: charge 37 frames, beam 54 frames, recovery 24 frames,
-- and the clip speeds below. The beam layers and emitters use the render's
-- numbers; tests/shared/check_shared.py fails if the two drift apart.
--
-- Asset ids: paste your own uploaded ids ("rbxassetid://<id>"). Empty strings
-- are skipped, so the ability works (silently, with default sprites) before
-- you upload anything. Sounds: assets/sfx/generated/*.ogg (CC0, rbx_sfx.py).
-- frost smoke and steam: clearly cyan (near-white smoke reads as grey dust at night)
local ICE_SMOKE = { { 0, "#bdefff" }, { 1, "#5aaeea" } }

local TEX = {
	beam = "", -- assets/vfx/generated/beam.png
	circle = "", -- assets/vfx/kenney-particle-pack/circle_05.png (CC0)
	star = "", -- assets/vfx/kenney-particle-pack/star_05.png (CC0)
	sparkle = "", -- assets/vfx/kenney-particle-pack/star_06.png (CC0)
	smoke = "", -- assets/vfx/kenney-particle-pack/smoke_04.png (CC0)
}

return {
	ability = {
		windup = 37 / 30, -- s: anticipation + charge
		duration = 54 / 30, -- s: beam deals damage
		recovery = 24 / 30, -- s
		cooldown = 6,
		tickInterval = 0.2,
		damagePerTick = 12,
		shape = "beam",
		range = 30, -- studs
		radius = 2.5, -- studs (outer beam layer is 2.0..4.2 wide)
		falloffStart = 18,
		minFactor = 0.6,
		maxTargets = 6,
		maxAimAngle = 35, -- degrees a client's aim may differ from the facing
		targetRadius = 1.5, -- studs added for a character's body
		-- where the breath starts, relative to the dragon's PrimaryPart, if the
		-- model has no "AuraMouth" Attachment (rest pose)
		mouthFallback = { 0, 1.3, -5.7 },
		tag = "Dragon", -- CollectionService tag on dragon models
		npcTag = "Damageable", -- NPC models with a Humanoid that breath can hit
	},

	fx = {
		beams = { -- three layers, widest first (same numbers as the render)
			{
				Width0 = 4.2, Width1 = 8.5, Segments = 16, FaceCamera = true,
				Color = { { 0, "#47c9ff" }, { 1, "#2a6bff" } }, Transparency = 0.3,
				Brightness = 2.6, LightEmission = 1, LightInfluence = 0,
			},
			{
				Width0 = 2.0, Width1 = 4.2, Segments = 20, FaceCamera = true,
				Texture = TEX.beam, TextureMode = "Wrap", TextureLength = 7, TextureSpeed = 3.5,
				Color = { { 0, "#9fefff" }, { 1, "#47c9ff" } },
				Transparency = { { 0, 0.05 }, { 1, 0.2 } },
				Brightness = 4.5, LightEmission = 1, LightInfluence = 0,
			},
			{
				Width0 = 0.7, Width1 = 1.4, Segments = 20, FaceCamera = true,
				Texture = TEX.beam, TextureMode = "Wrap", TextureLength = 4, TextureSpeed = 6,
				Color = "#ffffff", Transparency = 0, Brightness = 9,
				LightEmission = 1, LightInfluence = 0, ZOffset = 0.3,
			},
		},
		emitters = {
			Suction = { -- charge: motes pulled into the mouth
				Texture = TEX.circle, Shape = "Sphere", ShapeStyle = "Surface", ShapeInOut = "Inward",
				Rate = 45, Speed = { 13, 17 }, Lifetime = { 0.45, 0.55 },
				Orientation = "VelocityParallel", Squash = 2.5,
				Size = { { 0, 0.5 }, { 1, 0.15 } }, Transparency = { { 0, 1 }, { 0.3, 0.1 }, { 1, 0 } },
				Color = "#c8f7ff", Brightness = 4, LightEmission = 1, LightInfluence = 0, LockedToPart = true,
			},
			Twinkle = { -- sparkles around the mouth (a 3-stud sphere: the MouthSmall socket)
				Texture = TEX.sparkle, Shape = "Sphere", Rate = 14, Lifetime = { 0.15, 0.3 }, Speed = 0, Rotation = { 0, 360 },
				Size = { { 0, 0.2 }, { 0.5, 1.4 }, { 1, 0.1 } }, Color = "#ffffff",
				Brightness = 5, LightEmission = 1, LightInfluence = 0, LockedToPart = true,
			},
			Muzzle = {
				Texture = TEX.star, Rate = 0, Lifetime = 0.18, Speed = 0,
				Size = { { 0, 7 }, { 1, 3 } }, Transparency = { { 0, 0 }, { 1, 1 } }, Color = "#e8fbff",
				Brightness = 6, LightEmission = 1, LightInfluence = 0, LockedToPart = true, ZOffset = 3,
			},
			Sparks = {
				Texture = TEX.circle, Rate = 80, Speed = { 20, 45 }, SpreadAngle = { 75, 75 },
				Acceleration = { 0, -35, 0 }, Drag = 1.5, Lifetime = { 0.35, 0.7 },
				Size = { { 0, 0.5 }, { 1, 0.1 } }, Squash = 2, Orientation = "VelocityParallel",
				Color = "#dff9ff", Brightness = 5, LightEmission = 1, LightInfluence = 0,
			},
			Smoke = { -- impact frost smoke; short-lived so it is gone by the cleanup
				Texture = TEX.smoke, Rate = 16, Speed = { 3, 8 }, SpreadAngle = { 60, 60 },
				Lifetime = { 1.0, 1.4 }, Rotation = { 0, 360 }, RotSpeed = { -25, 25 },
				Size = { { 0, 3 }, { 1, 9 } }, Transparency = { { 0, 0.5 }, { 1, 1 } },
				Color = ICE_SMOKE, LightEmission = 0, LightInfluence = 0,
			},
			Steam = { -- recovery: frost steam from the mouth
				Texture = TEX.smoke, Rate = 10, Speed = { 1.5, 3 }, SpreadAngle = { 20, 20 },
				Lifetime = { 0.8, 1.1 }, Rotation = { 0, 360 },
				Size = { { 0, 0.6 }, { 1, 2.5 } }, Transparency = { { 0, 0.5 }, { 1, 1 } },
				Color = ICE_SMOKE, LightEmission = 0, LightInfluence = 0,
			},
		},
		mouthLight = { color = "#9fefff", brightness = 3, range = 14 },
		impactLight = { color = "#9fefff", brightness = 5, range = 24 },
		shake = { radius = 60, amplitude = 0.35, time = 0.3 }, -- cameras near the dragon; amplitude in studs
	},

	sounds = { -- 3D at the mouth / impact; range = full volume until Min, silent at Max
		charge = "", -- frost_charge.ogg
		release = "", -- beam_start.ogg
		beamLoop = "", -- beam_loop.ogg (seamless loop)
		beamStop = "", -- beam_stop.ogg
		impact = "", -- ice_impact.ogg
		range = { 25, 220 },
	},

	anims = { -- played by each client so animation, VFX and sound share one clock
		charge = "", -- BreathCharge
		release = "", -- BreathRelease (a loop: stopped when the beam ends)
		recover = "", -- BreathRecover
	},
	-- playback speed per clip, as in the render: the 0.8 s charge clip at 0.6x
	-- holds the rear-back until the release; recover at 0.75x
	animSpeeds = { charge = 0.6, release = 1, recover = 0.75 },
}
