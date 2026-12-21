--!nonstrict
-- A small Roblox stand-in for unit tests run with the plain Luau CLI.
-- It is not Roblox: it checks property names and value types against the
-- API reference, counts writes, tracks live instances and runs a virtual
-- clock. Anything that needs the real engine (rendering, physics, whether a
-- particle follows an animated bone) is checked in Studio, not here.

local API = require("./api_props")

local M = {}

---------------------------------------------------------------------------
-- Data types
---------------------------------------------------------------------------
local function typed(t, name)
	t.__type = name
	return t
end

local Vector3 = {}
local V3 = {}
V3.__index = function(v, k)
	if k == "Magnitude" then
		return math.sqrt(v.X * v.X + v.Y * v.Y + v.Z * v.Z)
	elseif k == "Unit" then
		local m = math.sqrt(v.X * v.X + v.Y * v.Y + v.Z * v.Z)
		return Vector3.new(v.X / m, v.Y / m, v.Z / m)
	end
	return nil
end
V3.__add = function(a, b)
	return Vector3.new(a.X + b.X, a.Y + b.Y, a.Z + b.Z)
end
V3.__sub = function(a, b)
	return Vector3.new(a.X - b.X, a.Y - b.Y, a.Z - b.Z)
end
V3.__mul = function(a, b)
	if type(a) == "number" then
		a, b = b, a
	end
	return Vector3.new(a.X * b, a.Y * b, a.Z * b)
end
V3.__eq = function(a, b)
	return a.X == b.X and a.Y == b.Y and a.Z == b.Z
end
function Vector3.new(x, y, z)
	return setmetatable(typed({ X = x or 0, Y = y or 0, Z = z or 0 }, "Vector3"), V3)
end
M.Vector3 = Vector3

M.Vector2 = {
	new = function(x, y)
		return typed({ X = x or 0, Y = y or 0 }, "Vector2")
	end,
}

-- CFrames here are translation-only, enough for socket offsets.
local CFrame = {}
local CF = {}
CF.__index = function(c, k)
	if k == "Position" then
		return Vector3.new(c.X, c.Y, c.Z)
	elseif k == "ToObjectSpace" then
		return function(a, b)
			return CFrame.new(b.X - a.X, b.Y - a.Y, b.Z - a.Z)
		end
	elseif k == "VectorToWorldSpace" then
		return function(_, v)
			return v -- no rotation in these CFrames
		end
	end
	return nil
end
CF.__mul = function(a, b)
	return CFrame.new(a.X + b.X, a.Y + b.Y, a.Z + b.Z)
end
function CFrame.new(x, y, z)
	return setmetatable(typed({ X = x or 0, Y = y or 0, Z = z or 0 }, "CFrame"), CF)
end
M.CFrame = CFrame

M.Color3 = {
	new = function(r, g, b)
		return typed({ R = r, G = g, B = b }, "Color3")
	end,
	fromRGB = function(r, g, b)
		return typed({ R = r / 255, G = g / 255, B = b / 255 }, "Color3")
	end,
}

M.NumberRange = {
	new = function(a, b)
		assert(type(a) == "number", "NumberRange.new: number expected")
		b = b or a
		assert(b >= a, "NumberRange: max < min")
		return typed({ Min = a, Max = b }, "NumberRange")
	end,
}

M.NumberSequenceKeypoint = {
	new = function(t, v, e)
		return typed({ Time = t, Value = v, Envelope = e or 0 }, "NumberSequenceKeypoint")
	end,
}

M.NumberSequence = {
	new = function(a)
		if type(a) == "number" then
			return typed({ Keypoints = { M.NumberSequenceKeypoint.new(0, a), M.NumberSequenceKeypoint.new(1, a) } }, "NumberSequence")
		end
		assert(#a >= 2 and #a <= 20, "NumberSequence: 2..20 keypoints")
		assert(a[1].Time == 0 and a[#a].Time == 1, "NumberSequence: must run 0..1")
		for i = 2, #a do
			assert(a[i].Time >= a[i - 1].Time, "NumberSequence: keypoints out of order")
		end
		return typed({ Keypoints = a }, "NumberSequence")
	end,
}

M.ColorSequenceKeypoint = {
	new = function(t, c)
		assert(c.__type == "Color3", "ColorSequenceKeypoint: Color3 expected")
		return typed({ Time = t, Value = c }, "ColorSequenceKeypoint")
	end,
}

M.ColorSequence = {
	new = function(a)
		if a.__type == "Color3" then
			return typed({ Keypoints = { M.ColorSequenceKeypoint.new(0, a), M.ColorSequenceKeypoint.new(1, a) } }, "ColorSequence")
		end
		assert(#a >= 2 and a[1].Time == 0 and a[#a].Time == 1, "ColorSequence: must run 0..1")
		return typed({ Keypoints = a }, "ColorSequence")
	end,
}

-- Enum items exist only if listed here (names from the API reference).
local ENUMS = {
	NormalId = { "Top", "Bottom", "Front", "Back", "Left", "Right" },
	ParticleOrientation = { "FacingCamera", "FacingCameraWorldUp", "VelocityParallel", "VelocityPerpendicular" },
	ParticleFlipbookLayout = { "None", "Grid2x2", "Grid4x4", "Grid8x8", "Custom" },
	ParticleFlipbookMode = { "Loop", "OneShot", "PingPong", "Random" },
	ParticleEmitterShape = { "Box", "Sphere", "Cylinder", "Disc" },
	ParticleEmitterShapeStyle = { "Volume", "Surface" },
	ParticleEmitterShapeInOut = { "Outward", "Inward", "InAndOut" },
	TextureMode = { "Stretch", "Wrap", "Static" },
}
M.Enum = {}
for enumName, items in ENUMS do
	local e = {}
	for _, item in items do
		e[item] = typed({ Name = item, EnumType = enumName }, "EnumItem")
	end
	M.Enum[enumName] = setmetatable(e, {
		__index = function(_, k)
			error(("%s is not a valid member of Enum.%s"):format(tostring(k), enumName), 2)
		end,
	})
end

---------------------------------------------------------------------------
-- Property types the mock checks (wrong type = error, like Studio)
---------------------------------------------------------------------------
local TYPES = {
	ParticleEmitter = {
		Acceleration = "Vector3",
		Color = "ColorSequence",
		EmissionDirection = "EnumItem",
		FlipbookFramerate = "NumberRange",
		FlipbookLayout = "EnumItem",
		FlipbookMode = "EnumItem",
		Lifetime = "NumberRange",
		Orientation = "EnumItem",
		RotSpeed = "NumberRange",
		Rotation = "NumberRange",
		Shape = "EnumItem",
		ShapeInOut = "EnumItem",
		ShapeStyle = "EnumItem",
		Size = "NumberSequence",
		Speed = "NumberRange",
		SpreadAngle = "Vector2",
		Squash = "NumberSequence",
		Transparency = "NumberSequence",
		Rate = "number",
		Brightness = "number",
		LightEmission = "number",
		LightInfluence = "number",
		Drag = "number",
		ZOffset = "number",
		Enabled = "boolean",
		LockedToPart = "boolean",
		Texture = "string",
		ShapePartial = "number",
	},
	Beam = {
		Color = "ColorSequence",
		Transparency = "NumberSequence",
		TextureMode = "EnumItem",
		Width0 = "number",
		Width1 = "number",
		TextureLength = "number",
		TextureSpeed = "number",
		CurveSize0 = "number",
		CurveSize1 = "number",
		Segments = "number",
		Brightness = "number",
		LightEmission = "number",
		LightInfluence = "number",
		ZOffset = "number",
		FaceCamera = "boolean",
		Enabled = "boolean",
		Texture = "string",
	},
	Light = { Brightness = "number", Color = "Color3", Enabled = "boolean", Shadows = "boolean" },
	PointLight = { Range = "number" },
	Attachment = { CFrame = "CFrame", WorldCFrame = "CFrame", Position = "Vector3", WorldPosition = "Vector3" },
	Instance = { Name = "string" },
	BasePart = {
		Size = "Vector3",
		CFrame = "CFrame",
		Transparency = "number",
		Anchored = "boolean",
		CanCollide = "boolean",
		CanQuery = "boolean",
		CanTouch = "boolean",
		CastShadow = "boolean",
		Massless = "boolean",
	},
	WeldConstraint = { Part0 = "Instance", Part1 = "Instance", Enabled = "boolean" },
	SurfaceAppearance = { EmissiveStrength = "number", EmissiveTint = "Color3" },
}

local function typeOf(v)
	if type(v) == "table" and v.__type then
		return v.__type
	end
	if type(v) == "table" and v.__instance then
		return "Instance"
	end
	return type(v)
end
M.typeof = typeOf

local function chain(className)
	local out = {}
	local c = className
	while c do
		table.insert(out, c)
		c = API[c] and API[c].inherits
	end
	return out
end

local function lookupProp(className, prop)
	-- returns "w" (writable), "r" (read-only), or nil; plus the expected type
	for _, c in chain(className) do
		local spec = API[c]
		if spec then
			if table.find(spec.writable, prop) then
				return "w", TYPES[c] and TYPES[c][prop]
			end
			if table.find(spec.readonly, prop) then
				return "r", nil
			end
		end
	end
	return nil, nil
end

---------------------------------------------------------------------------
-- Instances
---------------------------------------------------------------------------
local ISA = {
	MeshPart = "BasePart",
	Part = "BasePart",
	BasePart = "PVInstance",
	Model = "PVInstance",
	PointLight = "Light",
	Bone = "Attachment",
}

M.live = {} -- set of live instances made with M.new (not destroyed)
M.warnings = {}
M.writes = 0
M.created = 0

local Inst = {}

local function newInstance(className, props)
	local self = {
		__instance = true,
		ClassName = className,
		__props = { Name = className },
		__children = {},
		__writes = 0,
		__emitted = 0,
		__destroyed = false,
	}
	setmetatable(self, Inst)
	for k, v in props or {} do
		self.__props[k] = v
	end
	M.live[self] = true
	M.created += 1
	return self
end

Inst.__index = function(self, k)
	local method = Inst[k]
	if method ~= nil then
		return method
	end
	local p = rawget(self, "__props")
	if k == "Parent" then
		return p.Parent
	end
	if k == "TransformedWorldCFrame" or k == "WorldCFrame" then
		return p[k] or CFrame.new(0, 0, 0)
	end
	return p[k]
end

Inst.__newindex = function(self, k, v)
	if self.__destroyed then
		error(("cannot set %s on destroyed %s"):format(k, self.ClassName), 2)
	end
	local known = API[self.ClassName] ~= nil
	if known then
		local access, want = lookupProp(self.ClassName, k)
		if access == nil then
			error(("%s is not a valid member of %s"):format(k, self.ClassName), 2)
		elseif access == "r" then
			error(("%s.%s is read-only"):format(self.ClassName, k), 2)
		end
		if want and typeOf(v) ~= want then
			error(("%s.%s expects %s, got %s"):format(self.ClassName, k, want, typeOf(v)), 2)
		end
	end
	if k == "Parent" then
		local old = self.__props.Parent
		if old then
			local i = table.find(old.__children, self)
			if i then
				table.remove(old.__children, i)
			end
		end
		if v then
			assert(not v.__destroyed, "parent is destroyed")
			table.insert(v.__children, self)
		end
	end
	self.__props[k] = v
	self.__writes += 1
	M.writes += 1
end

function Inst.IsA(self, className)
	local c = self.ClassName
	while c do
		if c == className then
			return true
		end
		c = ISA[c] or (API[c] and API[c].inherits)
	end
	return className == "Instance"
end

function Inst.GetChildren(self)
	return table.clone(self.__children)
end

function Inst.GetDescendants(self)
	local out = {}
	local function walk(i)
		for _, c in i.__children do
			table.insert(out, c)
			walk(c)
		end
	end
	walk(self)
	return out
end

function Inst.FindFirstChild(self, name, recursive)
	local list = if recursive then self:GetDescendants() else self.__children
	for _, c in list do
		if c.Name == name then
			return c
		end
	end
	return nil
end

function Inst.FindFirstAncestorWhichIsA(self, className)
	local p = self.Parent
	while p do
		if p:IsA(className) then
			return p
		end
		p = p.Parent
	end
	return nil
end

function Inst.Destroy(self)
	if self.__destroyed then
		return
	end
	for i = #self.__children, 1, -1 do
		self.__children[i]:Destroy()
	end
	local old = self.__props.Parent
	if old then
		local i = table.find(old.__children, self)
		if i then
			table.remove(old.__children, i)
		end
	end
	self.__props.Parent = nil
	rawset(self, "__destroyed", true)
	M.live[self] = nil
end

function Inst.Emit(self, n)
	assert(self.ClassName == "ParticleEmitter", "Emit on " .. self.ClassName)
	self.__emitted += n or 16
end

function Inst.Clear(self) end

function Inst.GetExtentsSize(self)
	return self.__props.ExtentsSize or Vector3.new(4, 4, 4)
end

function Inst.GetPivot(self)
	return self.__props.Pivot or CFrame.new(0, 0, 0)
end

-- Attributes and GetAttributeChangedSignal (connections are counted by
-- M.activeConnections, so a test can see one that was never disconnected).
M.signalConnections = {}

function Inst.GetAttribute(self, name)
	local a = rawget(self, "__attrs")
	return a and a[name]
end

function Inst.SetAttribute(self, name, value)
	local a = rawget(self, "__attrs")
	if not a then
		a = {}
		rawset(self, "__attrs", a)
	end
	a[name] = value
	local ls = rawget(self, "__attrListeners")
	for _, l in table.clone(ls and ls[name] or {}) do
		if l.connected then
			l.fn()
		end
	end
end

function Inst.GetAttributeChangedSignal(self, name)
	return {
		Connect = function(_, fn)
			local ls = rawget(self, "__attrListeners")
			if not ls then
				ls = {}
				rawset(self, "__attrListeners", ls)
			end
			ls[name] = ls[name] or {}
			local entry = { fn = fn, connected = true }
			table.insert(ls[name], entry)
			M.signalConnections[entry] = true
			return {
				Disconnect = function()
					entry.connected = false
					M.signalConnections[entry] = nil
				end,
			}
		end,
	}
end

-- What the engine changes itself (e.g. Bone.TransformedWorldCFrame while an
-- animation plays); scripts cannot write these.
function M.engineSet(inst, prop, value)
	inst.__props[prop] = value
end

function M.new(className, props)
	return newInstance(className, props)
end

-- Instances AuraKit created and has not destroyed (scene objects excluded).
function M.liveCount(exclude)
	local n = 0
	for inst in M.live do
		if not (exclude and exclude[inst]) then
			n += 1
		end
	end
	return n
end

---------------------------------------------------------------------------
-- Virtual clock: delay, tween, every, everyFrame
---------------------------------------------------------------------------
local clock = { now = 0, timers = {}, tickers = {}, frames = {}, seq = 0 }
M.clock = clock

local function schedule(at, fn)
	clock.seq += 1
	local t = { at = at, fn = fn, seq = clock.seq, cancelled = false }
	table.insert(clock.timers, t)
	return t
end

function M.advance(seconds, frameDt)
	frameDt = frameDt or 1 / 60
	local target = clock.now + seconds
	while clock.now < target - 1e-12 do
		local step = math.min(frameDt, target - clock.now)
		clock.now += step
		-- timers due (in order)
		table.sort(clock.timers, function(a, b)
			if a.at == b.at then
				return a.seq < b.seq
			end
			return a.at < b.at
		end)
		while clock.timers[1] and clock.timers[1].at <= clock.now + 1e-12 do
			local t = table.remove(clock.timers, 1)
			if not t.cancelled then
				t.fn()
			end
		end
		for _, tk in table.clone(clock.tickers) do
			if tk.connected then
				tk.acc += step
				if tk.acc >= tk.step - 1e-12 then
					tk.acc -= tk.step
					tk.fn()
				end
			end
		end
		for _, f in table.clone(clock.frames) do
			if f.connected then
				f.fn(step)
			end
		end
	end
end

function M.reset()
	clock.now, clock.timers, clock.tickers, clock.frames, clock.seq = 0, {}, {}, {}, 0
	M.live, M.writes, M.created, M.warnings = {}, 0, 0, {}
	M.signalConnections = {}
	M.camera = nil
end

local function connection(list, entry)
	entry.connected = true
	table.insert(list, entry)
	return {
		Disconnect = function()
			entry.connected = false
		end,
	}
end

function M.activeConnections()
	local n = 0
	for _ in M.signalConnections do
		n += 1
	end
	for _, t in clock.tickers do
		if t.connected then
			n += 1
		end
	end
	for _, f in clock.frames do
		if f.connected then
			n += 1
		end
	end
	return n
end

function M.pendingTimers()
	local n = 0
	for _, t in clock.timers do
		if not t.cancelled then
			n += 1
		end
	end
	return n
end

-- The runtime table handed to AuraKit.setRuntime.
function M.runtime()
	return {
		new = function(className)
			return newInstance(className)
		end,
		Vector2 = M.Vector2,
		Vector3 = M.Vector3,
		CFrame = M.CFrame,
		Color3 = M.Color3,
		NumberRange = M.NumberRange,
		NumberSequence = M.NumberSequence,
		NumberSequenceKeypoint = M.NumberSequenceKeypoint,
		ColorSequence = M.ColorSequence,
		ColorSequenceKeypoint = M.ColorSequenceKeypoint,
		Enum = M.Enum,
		tween = function(inst, seconds, goal)
			local t = schedule(clock.now + seconds, function()
				if not inst.__destroyed then
					for k, v in goal do
						inst[k] = v
					end
				end
			end)
			return {
				Cancel = function()
					t.cancelled = true
				end,
			}
		end,
		delay = function(seconds, fn)
			return schedule(clock.now + seconds, fn)
		end,
		cancel = function(t)
			t.cancelled = true
		end,
		warn = function(msg)
			table.insert(M.warnings, msg)
		end,
		every = function(hz, fn)
			return connection(clock.tickers, { step = 1 / hz, acc = 0, fn = fn })
		end,
		everyFrame = function(fn)
			return connection(clock.frames, { fn = fn })
		end,
		cameraPosition = function()
			return M.camera
		end,
	}
end

return M
