# SFX for Roblox: sound design, the Audio API and mixing

Sources: Roblox Creator Docs (Audio API objects, effects, audio assets), the
AudioPlayer/AudioEmitter/AudioCompressor/AudioFilter API reference, and the
free libraries credited in `resources.md`.

## 1. Sound design that sounds "pro"

- **Layer every important sound** in three parts:
  1. *Transient* (0-30 ms): click, crack, snap. It's what makes a hit land.
  2. *Body* (30-300 ms): thump, tone, whoosh. Weight and identity.
  3. *Tail* (200 ms-2 s): rumble, ring, room reverb, debris.
- **Sync to the impact frame**, not the start of the animation. Fire sounds
  from animation markers (`GetMarkerReachedSignal("Hit")`).
- **Variation**: 3-5 variants per repeated sound (footsteps, hits, gunshots),
  pick randomly, and add +-5-8% pitch jitter. Repeats otherwise "machine-gun".
- **Frequency space**: big sounds need lows (40-120 Hz); UI sounds live high
  (1-4 kHz) and short (< 100 ms) so they never mask gameplay.
- **Size = pitch**: lower pitch (PlaybackSpeed 0.8) reads bigger/heavier;
  higher (1.2) reads smaller/faster. One sample can serve small and big enemies.
- **Silence is a tool**: a 50-100 ms gap before a huge impact makes it bigger.
- **Loudness**: normalise sources to about -1 dBFS peak, then mix with bus
  volumes, not by re-exporting files.
- **Mono for anything positional (3D)**; stereo only for music and 2D ambience.

## 2. Make sounds with this repo (royalty-free, yours)

```bash
python scripts/rbx_sfx.py list
python scripts/rbx_sfx.py make hit --variants 4 --out sfx/hit.ogg
python scripts/rbx_sfx.py make footstep --variants 5 --pitch 0.9 --out sfx/step_grass.ogg
python scripts/rbx_sfx.py library --out sfx --format ogg
python scripts/rbx_sfx.py layer sfx/swing.wav sfx/hit.wav@0.18 sfx/explosion.wav@0.2@0.4 --out combo.wav
```
43 presets: hit, heavy_hit, swing, slash, explosion, laser, coin, jump, land,
footstep, dash, powerup, level_up, magic_cast, heal, charge, pop, hatch,
ui_click, ui_hover, ui_error, plus creature and ability sounds: roar,
ice_burst, frost_charge, beam_start, beam_loop, beam_stop, ice_impact,
crystal_grow, shatter, evolve_riser, evolve_burst, ascended_loop, frost_puff,
wind_loop, wing_flap, frost_crackle (one per lightning strike; make
`--variants 3` and rotate them), aura_loop (soft bed for a mid-tier aura),
and fire: fire_charge, fireball_launch, fire_loop, smoke_exhale (after a
fire attack), rock_clatter (debris landing).
Presets ending in `_loop` are seamless. Every preset is normalised to a
-1 dBTP true peak, not just a -1 dBFS sample peak: sharp transients (snaps,
square-wave buzz) put inter-sample peaks up to 0.5 dB higher. Ready files: `assets/sfx/generated/`. They're
synthesised from maths, so they're free to upload and use with no credit.
For realistic recordings use the CC0 libraries in `resources.md`, then layer
them with `layer`.

**Upload limits** (Creator Docs, audio assets): `.mp3 .ogg .wav .flac`,
under 20 MB and 7 minutes, sample rate <= 48 kHz, mono or stereo (also 3.0/5.1).
ID-verified creators can import 2,000 audio assets per 30 days, unverified 100.
Upload via Asset Manager, Creator Dashboard, or Open Cloud (`POST
https://apis.roblox.com/assets/v1/assets`, assetType `Audio`).

## 3. Audio API (use this, not `Sound`)

Roblox now **discourages** `Sound`, `SoundGroup` and `SoundEffect` in favour of
wireable audio objects:

| Object | Role |
|---|---|
| `AudioPlayer` | Plays an asset (`Asset = "rbxassetid://..."`; `AssetId` is deprecated). `Volume` 0-10, `PlaybackSpeed` 0-20, `Looping`, `LoopRegion`, `PlaybackRegion`, `TimePosition`, `Play()`, `Stop()`, `Ended` event, `IsReady`. |
| `AudioEmitter` | 3D speaker at its parent (Part/Attachment). `DistanceAttenuationMode` (`InverseTapered`, `Inverse`, `Linear`, `LinearSquared`, `Custom`) + `DistanceAttenuationBounds` (full volume until Min, silent at Max), `SetDistanceAttenuation(curve)`, `AcousticSimulationEnabled` (occlusion/diffraction/reverb), `AudioInteractionGroup`. |
| `AudioListener` | 3D microphone (camera or character). `SoundService.ListenerLocation`: `Default`, `None`, `Character`, `Camera`. |
| `AudioDeviceOutput` | The player's speakers/headphones. |
| `Wire` | Connects `SourceInstance` -> `TargetInstance` (pins via `SourceName`/`TargetName`, e.g. compressor `"Sidechain"`). |
| Effects | `AudioFader` (bus volume), `AudioEqualizer`, `AudioFilter` (`Lowpass6/12/24/48dB`, `Highpass...`, `Bandpass`, `Notch`, `Peak`, `LowShelf`, `HighShelf`; Frequency 20-22000), `AudioCompressor` (Threshold -60..0, Ratio, Attack, Release, MakeupGain; `Sidechain` pin), `AudioReverb` (DecayTime 0.1-20, WetLevel/DryLevel dB, Density, Diffusion), `AudioEcho`, `AudioChorus`, `AudioFlanger`, `AudioDistortion`, `AudioPitchShifter` (0.5-2), `AudioTremolo`, `AudioAnalyzer`. |

Flows:
- **2D**: `AudioPlayer` -> Wire -> `AudioDeviceOutput` (or a bus fader first).
- **3D**: `AudioPlayer` -> Wire -> `AudioEmitter` (in a part) ... listener hears it
  -> Wire -> output. With ListenerLocation `Character`/`Camera` Roblox creates
  the listener and an output for you.
- Effects sit between source and output; one effect can take many sources;
  chain order matters (chorus->distortion != distortion->chorus).

`luau/SFXKit.luau` builds a full mixer for you:
```lua
-- SoundService.ListenerLocation = None (SFXKit makes the listener)
local SFXKit = require(ReplicatedStorage.SFXKit)
SFXKit.init()
SFXKit.play2D("rbxassetid://UI_CLICK", { bus = "UI" })
SFXKit.playAt("rbxassetid://HIT", enemy.HumanoidRootPart, { pitchJitter = 0.08 })
SFXKit.music("rbxassetid://THEME", { fade = 2, volume = 0.5 })
SFXKit.setVolume("Music", 0.3, 0.5)              -- settings menu sliders
local lp = Instance.new("AudioFilter"); lp.FilterType = Enum.AudioFilterType.Lowpass12dB
lp.Frequency = 700; SFXKit.insertEffect("SFX3D", lp)  -- underwater / stunned
```
Buses: Master, SFX, SFX3D, UI, Ambience, Music, Voice. Music ducks
automatically when anything plays on Voice (compressor sidechain).

## 4. Mixing guide (starting levels)

| Bus | Volume | Notes |
|---|---|---|
| Master | 1.0 | Expose a slider |
| Music | 0.4-0.6 | Ducks under Voice. Lower further in combat-heavy games |
| SFX / SFX3D | 0.8-1.0 | Player's own actions slightly louder than others' |
| UI | 0.5-0.7 | Short, high, never masks gameplay |
| Ambience | 0.3-0.5 | Looping beds, 3D emitters for local sources (waterfall, fire) |
| Voice | 1.0 | Dialogue, announcer |

3D ranges: footsteps 6-60 studs; hits 10-120; explosions 20-400; ambient
emitters 10-80. Enable `AcousticSimulationEnabled` on emitters inside
buildings/caves for free occlusion.

## 5. Common game sound sets

- **Footsteps by material**: map `Humanoid.FloorMaterial` -> a bank
  (Grass, Concrete, Wood, Metal, Sand, Water) and play on foot-plant markers,
  not on a timer. `SFXKit.footstep(humanoid, bank, default)`.
- **Combat**: swing (whoosh) on wind-up, hit layered on impact (pick heavier
  variant for crits), block/parry metallic ring, death thud.
- **Movement**: jump (small grunt/whoosh), land (thud scaled by fall speed:
  `MovementKit` `onLand(fallSpeed)`), dash whoosh, slide scrape loop.
- **Economy**: coin pickup (pitch rises with combo), purchase confirm,
  denied buzz, level-up fanfare, egg hatch build-up -> pop -> reveal sting.
- **UI**: hover (very quiet), click, open/close whoosh, tab switch, error.

## 6. Quality checks, cue sheets and sync

The standard every benchmark sound passes before it ships:

| Check | Pass | Tool |
|---|---|---|
| Clipping | 0 clipped samples | `rbx_sfx.py check` |
| Peak / true peak | peak about -1 dBFS; true peak (4x oversampled) at or below -0.5 dBTP | `check` |
| DC offset | below 0.01 over the file, and no quarter second sitting on an offset ("DC drift": the mean is above 0.003 and larger than the signal there; a whole-file average hides an offset in the tail) | `check` |
| Loudness | reported in LUFS (BS.1770 K-weighting, gated); keep a mix's loudest hits clearly above its beds (dragon mix: -14.9 LUFS, roar -8.5, wind bed -18.4) | `check` |
| Loop seam | second difference at the seam below 2x the 99.9th percentile inside the loop, and the RMS on both sides within 2x | `check` on files named `*_loop` |
| Layers | each event has transient + body + tail | by ear, and the preset design |
| Sync | every cue marked `"sync": true` within one frame of its picture in the final MP4 | `rbx_sfx.py sync` |
| Attenuation | 3D range per sound (dragon: full volume to 25 studs, silent at 220) | `SFXKit.playAt(..., {range = NumberRange.new(25, 220)})` |
| Provenance | generated here (CC0) or a CC0 recording listed in `assets/CREDITS.md` | never invent an asset id; never assume a downloaded sound may be redistributed |

`check`, `cue`, `sync` and `layer` read WAV directly and anything else
(OGG, MP3, a video's audio track) through ffmpeg, so the files you upload
are the files you check. Lossy codecs overshoot: a sound normalised to
-1 dBFS can decode above 0 dBTP. When `make` or `library` writes OGG or MP3
it decodes the result and re-encodes it quieter until the true peak is under
-1 dBTP (before this, 8 of the 46 bundled OGG files failed `check`).

```bash
python scripts/rbx_sfx.py check sfx/*.ogg --json qc.json      # exits 1 on any FAIL
python scripts/rbx_sfx.py cue cues.json --out soundtrack.wav --report sync_mix.json
python scripts/rbx_sfx.py sync cues.json final.mp4 --report sync_video.json
```

Cue sheet (`cues.json`):

```json
{"fps": 30, "frames": 499, "start_frame": 1, "ceiling_db": -1.0, "dir": "sfx",
 "cues": [
  {"name": "impact", "file": "ice_impact.wav", "frame": 216, "gain_db": -3, "sync": true},
  {"name": "beam", "file": "beam_loop.wav", "frame": 216, "loop_until": 268,
   "fade_in_frames": 3, "fade_out_frames": 8, "gain_db": -9},
  {"name": "charge", "file": "frost_charge.wav", "frame": 175, "cut_at": 213}
 ]}
```

A cue at frame N starts when frame N appears: `(N - start_frame) / fps`
seconds into the video (the first rendered frame is at 0 s). Placing sounds
at `N / fps` makes every sound one frame late; the earlier version of this
tool did that and its sync check could not see it, because it measured
against the same formula. `sync` finds each sync cue by cross-correlating
the cue's own first 150 ms with the mix or the video's audio, so a different
sound starting nearby does not fool it.

