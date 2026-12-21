-- FireballConfig (ModuleScript in ReplicatedStorage): the Lava Dragon
-- fireball. `ability` is read by the SERVER (rules, flight, blast); `fx`,
-- `sounds` and `anims` are read by CLIENTS (cosmetics).
--
-- The numbers match the rendered benchmark (benchmarks/lava-fireball) at
-- 30 fps: charge from frame 31, the ball leaves the mouth on frame 74 and
-- touches the target on frame 83, 8.71 studs later (29.03 studs/s = 0.30 s
-- of flight). The render uses 1 stud = 1 m on a 3 m tall dragon; scale
-- speed, range and radii with your model if it is imported bigger. The
-- emitters use the render's numbers; tests/shared/check_shared.py fails if
-- the two drift apart.
--
-- Asset ids: paste your own uploaded ids ("rbxassetid://<id>"). Empty strings
-- are skipped, so the ability works (silently, with default sprites) before
-- you upload anything. Sounds: assets/sfx/generated/*.ogg (CC0, rbx_sfx.py).
local TEX = {
	circle = "", -- assets/vfx/kenney-particle-pack/circle_05.png (CC0)
	star = "", -- assets/vfx/kenney-particle-pack/star_05.png (CC0)
	fire = "", -- assets/vfx/kenney-particle-pack/fire_01.png (CC0)
	smoke = "", -- assets/vfx/kenney-particle-pack/smoke_08.png (CC0)
	orb = "", -- assets/vfx/generated/orb_grid8x8.png (Grid8x8 flipbook)
	blast = "", -- assets/vfx/generated/explosion_grid8x8.png (Grid8x8 flipbook, pre-coloured)
}
local FIRE = { { 0, "#ffd36b" }, { 0.35, "#ff8a2a" }, { 0.75, "#ff3b10" }, { 1, "#8a1a05" } }

return {
	ability = {
		windup = 43 / 30, -- s: anticipation + charge (frame 31 -> 74)
		recovery = 24 / 30, -- s: release hold until the idle blends back in
		cooldown = 4,
		speed = 29.03, -- studs / s
		range = 40, -- studs; bursts there if it hits nothing
		radius = 0.6, -- studs, ball radius for the server's Spherecast
		damage = 30, -- at the blast centre
		blastRadius = 6, -- studs
		minFactor = 0.4, -- 40 % damage at the blast edge
		maxTargets = 6,
		maxAimAngle = 30, -- degrees a client's aim may differ from the facing
		burstAtRange = true,
		targetRadius = 1.5, -- studs added for a character's body
		mouthFallback = { 0, 1.99, -1.99 }, -- studs from PrimaryPart if no AuraMouth marker
		tag = "Dragon",
		npcTag = "Damageable", -- NPC models (with a Humanoid) the blast may hit
	},

	fx = {
		referenceSize = 8, -- studs: the rendered dragon's largest extent (wingspan); effects scale from it
		sockets = { -- AuraKit sockets; place an "AuraMouth" Attachment at the mouth in Studio (rest pose)
			Mouth = { bone = "Head", marker = "AuraMouth", offset = { 0, 0, -0.9 } },
			-- moving invisible part for the inward Sphere suction (shapes need a part)
			MouthVolume = { bone = "Head", marker = "AuraMouth", offset = { 0, 0, -0.9 }, volume = { 5, 5, 5 } },
		},
		emitters = {
			Suction = { -- charge: embers pulled into the mouth
				Texture = TEX.circle, Shape = "Sphere", ShapeStyle = "Surface", ShapeInOut = "Inward",
				Rate = 40, Speed = { 5, 6 }, Lifetime = { 0.42, 0.5 }, Orientation = "VelocityParallel",
				Squash = 2.5, Size = { { 0, 0.3 }, { 1, 0.08 } }, Transparency = { { 0, 1 }, { 0.3, 0.1 }, { 1, 0 } },
				Color = { { 0, "#ff8a2a" }, { 1, "#ffd36b" } }, Brightness = 4, LightEmission = 1,
				LightInfluence = 0, LockedToPart = true,
			},
			Orb = { -- charge: the ball growing in the mouth
				Texture = TEX.orb, FlipbookLayout = "Grid8x8", FlipbookMode = "Loop", FlipbookFramerate = 30,
				Rate = 30, Lifetime = 0.15, Speed = 0, Size = 1.0, Color = "#ffd36b", Brightness = 2.2,
				LightEmission = 1, LightInfluence = 0, LockedToPart = true, ZOffset = 0.5,
			},
			BallCore = {
				Texture = TEX.orb, FlipbookLayout = "Grid8x8", FlipbookMode = "Loop", FlipbookFramerate = 30,
				Rate = 30, Lifetime = 0.1, Speed = 0, Size = 1.92, Color = { { 0, "#ffd36b" }, { 1, "#ff8a2a" } },
				Brightness = 2, LightEmission = 1, LightInfluence = 0, LockedToPart = true, ZOffset = 1,
			},
			BallFlames = { -- world space, so they trail behind the ball
				Texture = TEX.fire, Shape = "Sphere", Rate = 120, Speed = { 0.5, 2 }, SpreadAngle = { 360, 360 },
				Lifetime = { 0.15, 0.28 }, Rotation = { 0, 360 }, RotSpeed = { -90, 90 },
				Size = { { 0, 1.2 }, { 1, 0.4 } }, Color = FIRE, Brightness = 0.8, LightEmission = 1, LightInfluence = 0,
			},
			BallSmoke = {
				Texture = TEX.smoke, Rate = 40, Speed = { 0.3, 1 }, SpreadAngle = { 360, 360 }, Lifetime = { 0.5, 0.9 },
				Rotation = { 0, 360 }, Size = { { 0, 0.5 }, { 1, 1.8 } }, Transparency = { { 0, 0.55 }, { 1, 1 } },
				Color = "#3a302c", LightEmission = 0, LightInfluence = 0.7,
			},
			Flash = {
				Texture = TEX.star, Rate = 0, Lifetime = 0.2, Speed = 0, Size = { { 0, 12 }, { 1, 4 } },
				Transparency = { { 0, 0 }, { 1, 1 } }, Color = "#ffd36b", Brightness = 6, LightEmission = 1,
				LightInfluence = 0, ZOffset = 4,
			},
			Core = { -- impact: the hot centre (the Blast flipbook is matte, so it needs a glowing core)
				Texture = TEX.circle, Rate = 0, Lifetime = 0.3, Speed = 0, Size = { { 0, 3 }, { 1, 4.5 } },
				Transparency = { { 0, 0 }, { 0.3, 0.35 }, { 1, 1 } }, Color = { { 0, "#ffd36b" }, { 1, "#ff3b10" } },
				Brightness = 2, LightEmission = 1, LightInfluence = 0, ZOffset = 2,
			},
			Blast = { -- impact: billowing fireball that cools into smoke (lit from the upper left: moderate rotation, so the lobes do not line up)
				Texture = TEX.blast, FlipbookLayout = "Grid8x8", FlipbookMode = "OneShot", Rate = 0,
				Shape = "Sphere", Speed = { 0.1, 0.5 }, Lifetime = { 0.75, 0.9 }, Rotation = { -35, 35 },
				Size = { { 0, 5.4, 1.6 }, { 1, 7.2, 1.8 } }, Transparency = { { 0, 0 }, { 0.75, 0.15 }, { 1, 1 } },
				Color = "#ffffff", Brightness = 1, LightEmission = 0, LightInfluence = 0, ZOffset = 1,
			},
			Fire = { -- impact: flame tongues thrown out of the blast (a Sphere emits outward)
				Texture = TEX.fire, Rate = 0, Shape = "Sphere", Speed = { 3, 7 }, SpreadAngle = { 75, 75 }, Drag = 3,
				Acceleration = { 0, 4, 0 }, Lifetime = { 0.3, 0.5 }, Rotation = { 0, 360 },
				Size = { { 0, 2 }, { 1, 0.8 } }, Transparency = { { 0, 0.1 }, { 0.7, 0.4 }, { 1, 1 } },
				Color = { { 0, "#ff8a2a" }, { 0.5, "#ff3b10" }, { 1, "#8a1a05" } }, Brightness = 1,
				LightEmission = 1, LightInfluence = 0,
			},
			Sparks = {
				Texture = TEX.circle, Rate = 0, Speed = { 12, 28 }, SpreadAngle = { 80, 80 }, Drag = 1.2,
				Acceleration = { 0, -40, 0 }, Lifetime = { 0.4, 0.8 }, Size = { { 0, 0.3 }, { 1, 0.06 } }, Squash = 2.2,
				Orientation = "VelocityParallel", Color = { { 0, "#ffd36b" }, { 1, "#ff8a2a" } }, Brightness = 2.5,
				LightEmission = 1, LightInfluence = 0,
			},
			Smoke = {
				Texture = TEX.smoke, Rate = 12, Shape = "Sphere", Speed = { 2, 5 }, SpreadAngle = { 40, 40 }, Acceleration = { 0, 3, 0 },
				Lifetime = { 1.4, 2.2 }, Rotation = { 0, 360 }, RotSpeed = { -25, 25 },
				Size = { { 0, 2.5 }, { 1, 9 } }, Transparency = { { 0, 0.4 }, { 1, 1 } },
				Color = { { 0, "#7a665c" }, { 1, "#4a3e38" } }, LightEmission = 0, LightInfluence = 0.5,
			},
			Embers = {
				Texture = TEX.circle, Rate = 20, Speed = { 1, 3 }, Acceleration = { 0.3, 3, 0 }, Lifetime = { 1.2, 2 },
				Size = { { 0, 0.16 }, { 1, 0.05 } }, Color = { { 0, "#ffd36b" }, { 1, "#ff3b10" } }, Brightness = 4,
				LightEmission = 1, LightInfluence = 0,
			},
		},
		emitCounts = { Flash = 1, Core = 1, Blast = 3, Fire = 12, Sparks = 50 },
		-- seconds between single particles instead of one burst: the three
		-- Blast lobes grow one frame apart, so they read as one billowing
		-- fireball rather than three discs at once
		emitGaps = { Blast = 1 / 30 },
		-- size (studs, before scale) of the invisible part an impact emitter
		-- spawns in (default 2; 0 = a point at the centre): the three Blast
		-- flipbooks start close together so they read as one fireball with
		-- lobes, not three balls in a row; smoke and embers fill 3 studs
		spotSizes = { Blast = 0.8, Smoke = 3, Flash = 0, Core = 0, Sparks = 0 },
		mouthLight = { color = "#ff8a2a", brightness = 3, range = 10 },
		ballLight = { color = "#ff8a2a", brightness = 3, range = 12 },
		impactLight = { color = "#ff8a2a", brightness = 6, range = 20 },
		smokeTime = 1.0, -- s the impact smoke and embers keep emitting
		shake = { radius = 60, amplitude = 0.4, time = 0.3 }, -- cameras near the blast; amplitude in studs
	},

	sounds = { -- 3D at the mouth / ball / impact; range = full volume until Min, silent at Max
		charge = "", -- fire_charge.ogg
		launch = "", -- fireball_launch.ogg
		impact = "", -- explosion.ogg
		burning = "", -- fire_loop.ogg (seamless loop)
		range = { 25, 220 },
	},

	anims = { -- played by each client so animation, VFX and sound share one clock
		charge = "", -- BreathCharge
		release = "", -- BreathRelease (a held pose: stopped after the recovery)
	},
	-- playback speed per clip, as in the render: the charge clip at 0.5x
	-- holds the rear-back until the launch
	animSpeeds = { charge = 0.5, release = 1 },
}
