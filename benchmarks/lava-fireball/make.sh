#!/usr/bin/env bash
# Lava Dragon fireball benchmark, end to end: stage the second rig with its
# clips, build the lava arena, bake the effects, make the sound, render, check
# sync. Same pipeline as benchmarks/dragon; different rig, element and ability.
#
#   DRAGON=/path/to/LavaDragon BLENDER=/path/to/blender ./make.sh
#   PERCENT=100 SAMPLES=24 ...  (default 40 % = 768x432, 10 samples)
#   STOP=bake ./make.sh          (stop before the render: scene_fx.blend)
#
# DRAGON is the folder with LavaDragon_rig.glb and the clip .rbxm files (any
# subfolder). They are the game's own assets and are not part of this
# repository. Needs Blender 4.2+ (tested 5.3), Python 3 with numpy + pillow,
# ffmpeg.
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
for c in AscendedIdle BreathCharge BreathRelease; do
    f=$(find "$D" -name "LavaDragon_$c.rbxm" | head -1)
    [ -n "$f" ] || { echo "missing clip LavaDragon_$c.rbxm in $D"; exit 1; }
    CLIPS+=("$f")
done

# 1. stage: rig (glTF, vertex-colour masks only), clips, sockets
"$B" -b -P "$S/rbx_creature.py" -- stage --model "$D/LavaDragon_rig.glb" \
    --clips "${CLIPS[@]}" --hide Icosphere --out "$W/stage.blend" --sockets-json "$W/sockets.json"

# 2. lay the clips end to end (ranges, speeds and blends come from beats.json)
CL=$($PY -c "import json,sys; print(json.load(open(sys.argv[1]))['clips'])" "$HERE/beats.json")
KICKS=$($PY -c "import json,sys; print(json.dumps(json.load(open(sys.argv[1])).get('kicks', [])))" "$HERE/beats.json")
"$B" -b -P "$S/rbx_creature.py" -- sequence --blend "$W/stage.blend" --clips "$CL" --kicks "$KICKS" \
    --out "$W/seq.blend" --json "$W/sequence.json"

# 3. lava arena, procedural lava skin, lights and the 4 camera shots
"$B" -b -P "$HERE/scene.py" -- --blend "$W/seq.blend" --out "$W/scene.blend"

# 4. effects: generated from beats.json + sockets, baked to meshes
$PY "$HERE/make_fx.py" --sockets "$W/sockets.json" --out "$W/fx_lava.json"
#    (fails if an effect still shows on a clean-check frame: clean_checks.json)
"$B" -b -P "$S/rbx_fx3d.py" -- --blend "$W/scene.blend" --spec "$W/fx_lava.json" \
    --save "$W/scene_fx.blend" --report "$W/clean_checks.json"

# 5. sound: generated sounds, QC, cue sheet, mix, sync report
$PY "$HERE/make_sfx.py" --out "$W/sfx"
[ "${STOP:-}" = bake ] && { echo "stopped before the render: $W/scene_fx.blend"; exit 0; }

# 6. render with the soundtrack
"$B" -b -P "$S/rbx_cinematic.py" -- --blend "$W/scene_fx.blend" render \
    --out "$W/out/lava_fireball.mp4" --audio "$W/sfx/soundtrack.wav" \
    --vignette 0.3 --fade-in 8 --fade-out 15 \
    --frames-dir "$W/frames" --percent "${PERCENT:-40}" --samples "${SAMPLES:-10}"

# 7. the sounds must still land on their frames after AAC encoding
$PY "$S/rbx_sfx.py" sync "$W/sfx/cues.json" "$W/out/lava_fireball.mp4" --report "$W/out/sync.json"
echo "done: $W/out/lava_fireball.mp4"
