-- Writable / read-only properties per class, extracted from the Roblox engine
-- API reference (github.com/Roblox/creator-docs, content/en-us/reference/engine/
-- classes/*.yaml; deprecated and plugin-only properties left out). The mock
-- refuses anything else, like Studio does, so a typo in a config fails the
-- tests instead of failing in game.
return {
	Instance = {
		inherits = nil,
		writable = { "Archivable", "Name", "Parent" },
		readonly = {},
	},
	PVInstance = {
		inherits = "Instance",
		writable = { "Origin" },
		readonly = {},
	},
	BasePart = {
		inherits = "PVInstance",
		writable = { "Anchored", "AssemblyAngularVelocity", "AssemblyLinearVelocity", "AudioCanCollide", "BackParamA", "BackParamB", "BackSurface", "BackSurfaceInput", "BottomParamA", "BottomParamB", "BottomSurface", "BottomSurfaceInput", "BrickColor", "CFrame", "CanCollide", "CanQuery", "CanTouch", "CastShadow", "CollisionGroup", "CollisionGroupId", "Color", "CustomPhysicalProperties", "EnableFluidForces", "FrontParamA", "FrontParamB", "FrontSurface", "FrontSurfaceInput", "LeftParamA", "LeftParamB", "LeftSurface", "LeftSurfaceInput", "LocalTransparencyModifier", "Locked", "Massless", "Material", "MaterialVariant", "Orientation", "PivotOffset", "Position", "Reflectance", "RightParamA", "RightParamB", "RightSurface", "RightSurfaceInput", "RootPriority", "Rotation", "Size", "TopParamA", "TopParamB", "TopSurface", "TopSurfaceInput", "Transparency" },
		readonly = { "AssemblyCenterOfMass", "AssemblyMass", "AssemblyRootPart", "CenterOfMass", "CurrentPhysicalProperties", "ExtentsCFrame", "ExtentsSize", "Mass", "ReceiveAge", "ResizeIncrement", "ResizeableFaces", "SpecificGravity" },
	},
	FormFactorPart = {
		inherits = "BasePart",
		writable = {},
		readonly = {},
	},
	Part = {
		inherits = "FormFactorPart",
		writable = { "Shape" },
		readonly = {},
	},
	WeldConstraint = {
		inherits = "Instance",
		writable = { "Enabled", "Part0", "Part1" },
		readonly = { "Active" },
	},
	ParticleEmitter = {
		inherits = "Instance",
		writable = { "Acceleration", "Brightness", "Color", "Drag", "EmissionDirection", "Enabled", "FlipbookBlendFrames", "FlipbookFramerate", "FlipbookIncompatible", "FlipbookLayout", "FlipbookMode", "FlipbookSizeX", "FlipbookSizeY", "FlipbookStartRandom", "Lifetime", "LightEmission", "LightInfluence", "LocalTransparencyModifier", "LockedToPart", "Orientation", "Rate", "RotSpeed", "Rotation", "Shape", "ShapeInOut", "ShapePartial", "ShapeStyle", "Size", "Speed", "SpreadAngle", "Squash", "Texture", "TextureContent", "TimeScale", "Transparency", "VelocityInheritance", "WindAffectsDrag", "ZOffset" },
		readonly = {},
	},
	Light = {
		inherits = "Instance",
		writable = { "Brightness", "Color", "Enabled", "Shadows" },
		readonly = {},
	},
	PointLight = {
		inherits = "Light",
		writable = { "Range" },
		readonly = {},
	},
	Beam = {
		inherits = "Instance",
		writable = { "Attachment0", "Attachment1", "Brightness", "Color", "CurveSize0", "CurveSize1", "Enabled", "FaceCamera", "LightEmission", "LightInfluence", "LocalTransparencyModifier", "Segments", "Texture", "TextureContent", "TextureLength", "TextureMode", "TextureSpeed", "Transparency", "Width0", "Width1", "ZOffset" },
		readonly = {},
	},
	Attachment = {
		inherits = "Instance",
		writable = { "Axis", "CFrame", "Orientation", "Position", "SecondaryAxis", "Visible", "WorldAxis", "WorldCFrame", "WorldOrientation", "WorldPosition", "WorldSecondaryAxis" },
		readonly = { "WorldRotation" },
	},
	Bone = {
		inherits = "Attachment",
		writable = { "Transform" },
		readonly = { "TransformedCFrame", "TransformedWorldCFrame" },
	},
	SurfaceAppearance = {
		inherits = "Instance",
		writable = { "AlphaMode", "Color", "EmissiveStrength", "EmissiveTint", "ResampleMode" },
		readonly = {},
	},
	AudioPlayer = {
		inherits = "Instance",
		writable = { "Asset", "AudioContent", "AutoLoad", "AutoPlay", "IsPlaying", "LoopRegion", "Looping", "PlaybackRegion", "PlaybackSpeed", "TimePosition", "Volume" },
		readonly = { "IsReady", "TimeLength" },
	},
	AudioEmitter = {
		inherits = "Instance",
		writable = { "AcousticSimulationEnabled", "AngleAttenuation", "AudioInteractionGroup", "DistanceAttenuation", "DistanceAttenuationBounds", "DistanceAttenuationMode", "PositionInstance", "PositionType", "SimulationFidelity" },
		readonly = {},
	},
	Wire = {
		inherits = "Instance",
		writable = { "SourceInstance", "SourceName", "TargetInstance", "TargetName" },
		readonly = { "Connected" },
	},
}
