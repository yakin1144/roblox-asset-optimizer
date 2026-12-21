#!/usr/bin/env bash
# Ice Dragon benchmark, end to end: stage the rig with its game clips, build
# the arena, bake the effects, make the sound, render, check sync.
#
#   DRAGON=/path/to/IceDragon BLENDER=/path/to/blender ./make.sh
#   PERCENT=100 SAMPLES=24 ...  (default 40 % = 768x432, 10 samples: about
#                                an hour on a 4-core CPU)
#   STOP=bake ./make.sh          (stop before the render: scene_fx.blend)
#
# DRAGON is the folder with IceDragon_rig.fbx, the clip .rbxm files (any
# subfolder) and the texture folder Roblox_1K. They are the game's own
# assets and are not part of this repository.
# Needs Blender 4.2+ (tested 5.3), Python 3 with numpy + pillow, ffmpeg.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
B=${BLENDER:-blender}
PY=${PYTHON:-python3}
D=${DRAGON:?set DRAGON to the folder with the dragon files}
W=${WORK:-$HERE/work}
S=$ROOT/scripts
mkdir -p "$W/out"
cd "$ROOT"

CLIPS=()
for c in Idle_Breathe Roar BreathCharge BreathRelease BreathRecover Evolve AscendedIdle; do
    f=$(find "$D" -name "IceDragon_$c.rbxm" | head -1)
    [ -n "$f" ] || { echo "missing clip IceDragon_$c.rbxm in $D"; exit 1; }
    CLIPS+=("$f")
done
TEX=$(find "$D" -type d -name Roblox_1K | head -1)

# 1. stage: rig, PBR textures with Roblox's emissive formula, clips, sockets
"$B" -b -P "$S/rbx_creature.py" -- stage --model "$D/IceDragon_rig.fbx" --textures "$TEX" \
    --clips "${CLIPS[@]}" --hide Icosphere --tint "#7fd4ff" \
    --out "$W/stage.blend" --sockets-json "$W/sockets.json"

# 2. lay the clips end to end (ranges, speeds and blends come from beats.json)
CL=$($PY -c "import json,sys; print(json.load(open(sys.argv[1]))['clips'])" "$HERE/beats.json")
"$B" -b -P "$S/rbx_creature.py" -- sequence --blend "$W/stage.blend" --clips "$CL" \
    --out "$W/seq.blend" --json "$W/sequence.json"

# 3. frozen-lake arena, lights and the 11 camera shots
"$B" -b -P "$HERE/build_scene.py" -- --blend "$W/seq.blend" --out "$W/scene.blend"

# 4. effects: 70 entries generated from beats.json + sockets, baked to meshes
$PY "$HERE/make_fx.py" --sockets "$W/sockets.json" --out "$W/fx_ice.json"
#    (fails if an effect still shows on a clean-check frame: clean_checks.json)
"$B" -b -P "$S/rbx_fx3d.py" -- --blend "$W/scene.blend" --spec "$W/fx_ice.json" \
    --save "$W/scene_fx.blend" --report "$W/clean_checks.json"

# 5. sound: 17 generated sounds (3 crackle variants), QC, cue sheet, mix, sync report
$PY "$HERE/make_sfx.py" --out "$W/sfx"
[ "${STOP:-}" = bake ] && { echo "stopped before the render: $W/scene_fx.blend"; exit 0; }

# 6. render with the soundtrack, impact frames on the evolution burst
"$B" -b -P "$S/rbx_cinematic.py" -- --blend "$W/scene_fx.blend" render \
    --out "$W/out/ice_dragon.mp4" --audio "$W/sfx/soundtrack.wav" \
    --impact-frames 394 --vignette 0.3 --fade-in 10 --fade-out 19 \
    --frames-dir "$W/frames" --percent "${PERCENT:-40}" --samples "${SAMPLES:-10}"

# 7. the sounds must still land on their frames after AAC encoding
$PY "$S/rbx_sfx.py" sync "$W/sfx/cues.json" "$W/out/ice_dragon.mp4" --report "$W/out/sync.json"

# 8. contact sheet from the final MP4, one labelled panel per phase
$PY "$S/rbx_contact.py" "$W/out/ice_dragon.mp4" --panels "$HERE/panels.json" \
    --title "Ice dragon: phases (frames from the final MP4)" --out "$W/out/ice_dragon_phases.jpg"
echo "done: $W/out/ice_dragon.mp4"
