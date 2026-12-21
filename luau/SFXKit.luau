--!nonstrict
-- SFXKit: a small mixer for Roblox's Audio API (AudioPlayer / AudioEmitter /
-- AudioListener / Wire), with buses, pitch variation and music ducking.
-- Roblox now discourages the old Sound / SoundGroup objects in favour of
-- these (create.roblox.com/docs/audio/objects).
--
-- Setup (once):
--   1. SoundService.ListenerLocation = None  (SFXKit makes its own listener
--      so 3D sound goes through the SFX bus; otherwise you'd hear it twice).
--   2. ModuleScript in ReplicatedStorage; call SFXKit.init() from one client
--      script (LocalScript in StarterPlayerScripts).
--
--   local SFXKit = require(ReplicatedStorage.SFXKit)
--   SFXKit.init()
--   SFXKit.play2D("rbxassetid://123", { bus = "UI" })
--   SFXKit.playAt("rbxassetid://456", hitPart, { pitchJitter = 0.08 })
--   SFXKit.music("rbxassetid://789", { fade = 2 })
--   SFXKit.setVolume("Music", 0.5)
--
-- Graph:
--   [AudioPlayer]--Wire-->[Bus fader: SFX/UI/Ambience]-->[Master]-->[AudioDeviceOutput]
--   [AudioPlayer]--Wire-->[AudioEmitter on a part] ~~air~~> [AudioListener on camera]
--        --Wire-->[SFX3D fader]-->[Master]
--   [Music fader]-->[Ducker (AudioCompressor, Sidechain <- Voice bus)]-->[Master]

local SoundService = game:GetService("SoundService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local SFXKit = {}

local BUS_NAMES = { "SFX", "SFX3D", "UI", "Ambience", "Music", "Voice" }
local root: Folder? = nil
local buses: { [string]: AudioFader } = {}
local musicPlayer: AudioPlayer? = nil

local function wire(src: Instance, dst: Instance, parent: Instance, targetPin: string?): Wire
	local w = Instance.new("Wire")
	w.SourceInstance = src
	w.TargetInstance = dst
	if targetPin then
		w.TargetName = targetPin
	end
	w.Parent = parent
	return w
end

function SFXKit.init()
	if root then
		return
	end
	local folder = Instance.new("Folder")
	folder.Name = "SFXKit"
	folder.Parent = SoundService
	root = folder

	local out = Instance.new("AudioDeviceOutput")
	out.Parent = folder
	local master = Instance.new("AudioFader")
	master.Name = "Master"
	master.Parent = folder
	wire(master, out, folder)
	buses.Master = master

	-- music ducks under the Voice bus (dialogue, announcer) via a sidechain
	local ducker = Instance.new("AudioCompressor")
	ducker.Name = "MusicDucker"
	ducker.Threshold = -30
	ducker.Ratio = 6
	ducker.Attack = 0.05
	ducker.Release = 0.6
	ducker.Parent = folder
	wire(ducker, master, folder)

	for _, name in BUS_NAMES do
		local f = Instance.new("AudioFader")
		f.Name = name
		f.Parent = folder
		buses[name] = f
		if name == "Music" then
			wire(f, ducker, folder)
		else
			wire(f, master, folder)
		end
	end
	wire(buses.Voice, ducker, folder, "Sidechain")

	-- our own listener on the camera, routed through the SFX3D bus
	local listener = Instance.new("AudioListener")
	listener.Parent = Workspace.CurrentCamera
	wire(listener, buses.SFX3D, folder)
	Workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(function()
		listener.Parent = Workspace.CurrentCamera
	end)
end

function SFXKit.bus(name: string): AudioFader
	assert(root, "call SFXKit.init() first")
	return buses[name]
end

function SFXKit.setVolume(name: string, volume: number, fadeTime: number?)
	local b = SFXKit.bus(name)
	if fadeTime and fadeTime > 0 then
		TweenService:Create(b, TweenInfo.new(fadeTime), { Volume = volume }):Play()
	else
		b.Volume = volume
	end
end

type PlayOpts = {
	bus: string?, -- 2D: "SFX" | "UI" | "Ambience" | "Voice"
	volume: number?,
	pitch: number?, -- PlaybackSpeed (also changes length)
	pitchJitter: number?, -- +- random fraction, e.g. 0.08; kills "machine gun" repeats
	looped: boolean?,
	range: NumberRange?, -- 3D: full volume until Min, silent at Max (studs)
}

local function makePlayer(asset: string, o: PlayOpts, parent: Instance): AudioPlayer
	local p = Instance.new("AudioPlayer")
	p.Asset = asset
	p.Volume = o.volume or 1
	local jitter = o.pitchJitter or 0
	p.PlaybackSpeed = (o.pitch or 1) * (1 + (math.random() * 2 - 1) * jitter)
	p.Looping = o.looped == true
	p.Parent = parent
	return p
end

local function cleanupWhenDone(p: AudioPlayer, extra: { Instance })
	if p.Looping then
		return
	end
	p.Ended:Once(function()
		for _, i in extra do
			i:Destroy()
		end
		p:Destroy()
	end)
end

-- Non-positional sound (UI, music stingers, the local player's own actions).
function SFXKit.play2D(asset: string, opts: PlayOpts?): AudioPlayer
	assert(root, "call SFXKit.init() first")
	local o = opts or {}
	local p = makePlayer(asset, o, root :: Folder)
	local w = wire(p, buses[o.bus or "SFX"], p)
	p:Play()
	cleanupWhenDone(p, { w })
	return p
end

-- Positional sound at a BasePart / Attachment / Vector3.
function SFXKit.playAt(asset: string, where: BasePart | Attachment | Vector3, opts: PlayOpts?): AudioPlayer
	assert(root, "call SFXKit.init() first")
	local o = opts or {}
	local holder: Instance
	local temp: Instance? = nil
	if typeof(where) == "Vector3" then
		local a = Instance.new("Attachment")
		a.WorldPosition = where
		a.Parent = Workspace.Terrain
		holder, temp = a, a
	else
		holder = where
	end
	local emitter = Instance.new("AudioEmitter")
	if o.range then
		emitter.DistanceAttenuationMode = Enum.DistanceAttenuationMode.InverseTapered
		emitter.DistanceAttenuationBounds = o.range
	end
	emitter.Parent = holder
	local p = makePlayer(asset, o, emitter)
	local w = wire(p, emitter, emitter)
	p:Play()
	cleanupWhenDone(p, { w, emitter, temp :: any })
	return p
end

-- Background music with crossfade.
function SFXKit.music(asset: string?, opts: { fade: number?, volume: number? }?)
	assert(root, "call SFXKit.init() first")
	local o = opts or {}
	local fade = o.fade or 1.5
	local old = musicPlayer
	if old then
		local tw = TweenService:Create(old, TweenInfo.new(fade), { Volume = 0 })
		tw:Play()
		tw.Completed:Once(function()
			old:Destroy()
		end)
		musicPlayer = nil
	end
	if not asset then
		return
	end
	local p = makePlayer(asset, { looped = true, volume = 0 }, root :: Folder)
	wire(p, buses.Music, p)
	p:Play()
	TweenService:Create(p, TweenInfo.new(fade), { Volume = o.volume or 0.6 }):Play()
	musicPlayer = p
end

-- Insert an effect (AudioReverb, AudioEqualizer, AudioFilter...) on a bus,
-- between the bus and where it currently goes. E.g. underwater:
--   local lp = Instance.new("AudioFilter"); lp.FilterType = Enum.AudioFilterType.Lowpass12dB
--   lp.Frequency = 800; SFXKit.insertEffect("SFX3D", lp)
function SFXKit.insertEffect(busName: string, effect: Instance)
	local b = SFXKit.bus(busName)
	for _, w in (root :: Folder):GetChildren() do
		if w:IsA("Wire") and w.SourceInstance == b then
			effect.Parent = root
			local target = w.TargetInstance
			w.TargetInstance = effect
			wire(effect, target :: Instance, root :: Folder)
			return effect
		end
	end
	error("bus not wired: " .. busName)
end

-- Footsteps by floor material: pass a table { [Enum.Material] = {asset ids} }.
-- Call from the movement code on each foot plant (or from animation markers).
function SFXKit.footstep(humanoid: Humanoid, bank: { [Enum.Material]: { string } }, default: { string })
	local list = bank[humanoid.FloorMaterial] or default
	if #list == 0 or humanoid.FloorMaterial == Enum.Material.Air then
		return
	end
	local root = humanoid.RootPart
	if root then
		SFXKit.playAt(list[math.random(#list)], root, { pitchJitter = 0.07, volume = 0.6, range = NumberRange.new(6, 60) })
	end
end

return SFXKit
