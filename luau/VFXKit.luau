--!nonstrict
-- VFXKit: play pro-style hit effects from one call.
-- Put this ModuleScript in ReplicatedStorage and call it from CLIENT code
-- (LocalScript, or a Script with RunContext = Client). VFX are cosmetic: the
-- server decides that a hit happened, then fires a RemoteEvent and every
-- client plays the effect locally. That keeps it smooth and costs no bandwidth.
--
--   local VFXKit = require(ReplicatedStorage.VFXKit)
--   VFXKit.spawn(ReplicatedStorage.VFX.GroundSlam, hitCFrame, 2)
--   VFXKit.shake(0.6, 0.35)
--   VFXKit.impactFrame(0.06)
--   VFXKit.hitstop({attackTrack}, 0.08)
--
-- Template convention (the common community pattern):
--   ParticleEmitter attributes  EmitCount (number, default 10), EmitDelay (s),
--                               EmitDuration (s: enable for this long instead
--                               of a one-off burst)
--   Beam / Trail attributes     Duration (s: enabled for this long)
--   PointLight / SpotLight      Duration (s: flash on, then tween off)

local Debris = game:GetService("Debris")
local Lighting = game:GetService("Lighting")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local VFXKit = {}

local function after(delaySec: number, fn: () -> ())
	if delaySec > 0 then
		task.delay(delaySec, fn)
	else
		fn()
	end
end

-- Emit every effect under `root` using its attributes.
function VFXKit.emit(root: Instance)
	for _, d in root:GetDescendants() do
		if d:IsA("ParticleEmitter") then
			local count = (d:GetAttribute("EmitCount") :: number?) or 10
			local delaySec = (d:GetAttribute("EmitDelay") :: number?) or 0
			local duration = d:GetAttribute("EmitDuration") :: number?
			after(delaySec, function()
				if duration then
					d.Enabled = true
					task.delay(duration, function()
						d.Enabled = false
					end)
				else
					d:Emit(count)
				end
			end)
		elseif d:IsA("Beam") or d:IsA("Trail") then
			local duration = d:GetAttribute("Duration") :: number?
			local delaySec = (d:GetAttribute("EmitDelay") :: number?) or 0
			if duration then
				after(delaySec, function()
					d.Enabled = true
					task.delay(duration, function()
						d.Enabled = false
					end)
				end)
			end
		elseif d:IsA("Light") then
			local duration = d:GetAttribute("Duration") :: number?
			if duration then
				local full = d.Brightness
				d.Enabled = true
				d.Brightness = full
				TweenService:Create(d, TweenInfo.new(duration, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
					Brightness = 0,
				}):Play()
			end
		end
	end
end

-- Longest time any effect under root needs (lifetime + delay + duration).
function VFXKit.lifetime(root: Instance): number
	local longest = 0
	for _, d in root:GetDescendants() do
		local delaySec = (d:GetAttribute("EmitDelay") :: number?) or 0
		local dur = ((d:GetAttribute("EmitDuration") or d:GetAttribute("Duration")) :: number?) or 0
		if d:IsA("ParticleEmitter") then
			longest = math.max(longest, delaySec + dur + d.Lifetime.Max)
		elseif d:IsA("Trail") then
			longest = math.max(longest, delaySec + dur + d.Lifetime)
		else
			longest = math.max(longest, delaySec + dur)
		end
	end
	return longest
end

-- Clone a template (Part, Attachment holder or Model), place it, play it,
-- and clean it up. Returns the clone.
function VFXKit.spawn(template: Instance, at: CFrame, cleanupAfter: number?): Instance
	local fx = template:Clone()
	if fx:IsA("BasePart") then
		fx.Anchored = true
		fx.CanCollide = false
		fx.CanQuery = false
		fx.CanTouch = false
		fx.CFrame = at
	elseif fx:IsA("Model") then
		fx:PivotTo(at)
	end
	fx.Parent = Workspace
	VFXKit.emit(fx)
	Debris:AddItem(fx, cleanupAfter or (VFXKit.lifetime(fx) + 0.5))
	return fx
end

-- Camera shake: smooth noise, decays to zero. intensity ~0.2 light, 1 heavy.
local shakeAmp, shakeEnd, shakeLen, shakeFreq = 0, 0, 1, 18
local shakeBound = false
function VFXKit.shake(intensity: number, duration: number, frequency: number?)
	local now = os.clock()
	-- stronger new shakes override, weaker ones don't cut a big one short
	if intensity >= shakeAmp * math.max(0, (shakeEnd - now) / shakeLen) then
		shakeAmp, shakeEnd, shakeLen = intensity, now + duration, duration
		shakeFreq = frequency or 18
	end
	if shakeBound then
		return
	end
	shakeBound = true
	RunService:BindToRenderStep("VFXKitShake", Enum.RenderPriority.Camera.Value + 1, function()
		local t = os.clock()
		local left = shakeEnd - t
		if left <= 0 then
			RunService:UnbindFromRenderStep("VFXKitShake")
			shakeBound, shakeAmp = false, 0
			return
		end
		local k = shakeAmp * (left / shakeLen) ^ 2 -- quadratic falloff feels punchy
		local n = t * shakeFreq
		local cam = Workspace.CurrentCamera
		cam.CFrame *= CFrame.new(math.noise(n, 0.1) * k * 0.6, math.noise(0.2, n) * k * 0.6, 0)
			* CFrame.Angles(0, 0, math.rad(math.noise(n, n, 0.3) * k * 2))
	end)
end

-- Freeze the attacker's (and victim's) animations for a few frames on impact.
-- 0.05-0.12 s reads as weight; longer feels like lag.
function VFXKit.hitstop(tracks: { AnimationTrack }, duration: number)
	local speeds = {}
	for i, tr in tracks do
		speeds[i] = tr.Speed
		tr:AdjustSpeed(0)
	end
	task.delay(duration, function()
		for i, tr in tracks do
			tr:AdjustSpeed(speeds[i] == 0 and 1 or speeds[i])
		end
	end)
end

-- Anime impact frame: 1-3 frames of crushed, high-contrast colour.
function VFXKit.impactFrame(duration: number?, tint: Color3?)
	local cc = Instance.new("ColorCorrectionEffect")
	cc.Name = "VFXKitImpact"
	cc.Saturation = -1
	cc.Contrast = 3
	cc.Brightness = 0.15
	cc.TintColor = tint or Color3.new(1, 1, 1)
	cc.Parent = Lighting
	Debris:AddItem(cc, duration or 0.06)
end

-- White (or any colour) flash on a model, e.g. the victim of a hit.
function VFXKit.flash(target: Instance, color: Color3?, duration: number?)
	local h = Instance.new("Highlight")
	h.FillColor = color or Color3.new(1, 1, 1)
	h.OutlineTransparency = 1
	h.FillTransparency = 0
	h.DepthMode = Enum.HighlightDepthMode.Occluded
	h.Parent = target
	local d = duration or 0.15
	TweenService:Create(h, TweenInfo.new(d, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
		FillTransparency = 1,
	}):Play()
	Debris:AddItem(h, d + 0.05)
end

-- FOV punch: quick zoom out then settle (dash, sprint start, big hit).
function VFXKit.fovKick(amount: number, outTime: number?, backTime: number?)
	local cam = Workspace.CurrentCamera
	local base = cam:GetAttribute("BaseFOV") :: number? or cam.FieldOfView
	cam:SetAttribute("BaseFOV", base)
	local t1 = TweenService:Create(cam, TweenInfo.new(outTime or 0.08, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
		FieldOfView = base + amount,
	})
	t1:Play()
	t1.Completed:Once(function()
		TweenService:Create(cam, TweenInfo.new(backTime or 0.35, Enum.EasingStyle.Sine, Enum.EasingDirection.Out), {
			FieldOfView = base,
		}):Play()
	end)
end

-- Ground shockwave ring from plain parts (no assets needed).
function VFXKit.shockwaveRing(at: CFrame, endDiameter: number, duration: number?, color: Color3?)
	local ring = Instance.new("Part")
	ring.Shape = Enum.PartType.Cylinder
	ring.Material = Enum.Material.Neon
	ring.Color = color or Color3.fromRGB(200, 230, 255)
	ring.Anchored, ring.CanCollide, ring.CanQuery, ring.CanTouch = true, false, false, false
	ring.CastShadow = false
	ring.Size = Vector3.new(0.2, 1, 1)
	-- a cylinder's axis is X; roll it so it lies flat
	ring.CFrame = at * CFrame.Angles(0, 0, math.rad(90))
	ring.Transparency = 0.2
	ring.Parent = Workspace
	local d = duration or 0.4
	TweenService:Create(ring, TweenInfo.new(d, Enum.EasingStyle.Quint, Enum.EasingDirection.Out), {
		Size = Vector3.new(0.05, endDiameter, endDiameter),
		Transparency = 1,
	}):Play()
	Debris:AddItem(ring, d + 0.05)
end

-- Play a single flipbook emitter once (Rate 0, FlipbookMode OneShot).
function VFXKit.flipbookOnce(emitter: ParticleEmitter)
	emitter:Clear()
	emitter:Emit((emitter:GetAttribute("EmitCount") :: number?) or 1)
end

-- Full combat-hit combo: the "juice" stack from references/vfx.md.
function VFXKit.hit(template: Instance?, at: CFrame, opts: {
	victim: Instance?,
	tracks: { AnimationTrack }?,
	heavy: boolean?,
}?)
	local o = opts or {}
	if template then
		VFXKit.spawn(template, at)
	end
	if o.victim then
		VFXKit.flash(o.victim)
	end
	if o.tracks then
		VFXKit.hitstop(o.tracks, if o.heavy then 0.12 else 0.06)
	end
	VFXKit.shake(if o.heavy then 0.9 else 0.3, if o.heavy then 0.45 else 0.2)
	if o.heavy then
		VFXKit.impactFrame(0.05)
		VFXKit.fovKick(6)
	end
end

return VFXKit
