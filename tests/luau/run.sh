#!/usr/bin/env bash
# Luau checks for the toolkit's modules and examples.
#   LUAU_BIN=/path/to/luau/bin tests/luau/run.sh
# Needs the Luau CLI tools (luau, luau-analyze, luau-compile) from
# https://github.com/luau-lang/luau/releases
# 1. unit tests (Roblox mocked: property names and types come from the API docs)
# 2. every .luau file compiles
# 3. luau-analyze: type and lint errors, ignoring the Roblox globals and types
#    the plain CLI does not know (game, Instance, Vector3, Enum, ...)
# 4. the example game configs still use the rendered benchmarks' numbers
#    (tests/shared/check_shared.py; needs Python 3)
set -euo pipefail
cd "$(dirname "$0")/../.."
B=${LUAU_BIN:-}
[ -n "$B" ] && B="$B/"
fail=0

echo "== unit tests"
for t in tests/luau/test_*.luau; do
    "${B}luau" "$t" || fail=1
done

echo "== compile"
files=$(ls luau/*.luau examples/*/*.luau assets/vfx/generated/*.luau 2>/dev/null)
for f in $files; do
    "${B}luau-compile" --null "$f" >/dev/null || { echo "compile FAILED: $f"; fail=1; }
done
echo "compiled $(echo "$files" | wc -w) files"

echo "== analyze"
ROBLOX='game|workspace|Instance|Vector3|Vector2|CFrame|Color3|ColorSequence|ColorSequenceKeypoint|NumberSequence|NumberSequenceKeypoint|NumberRange|TweenInfo|Enum|RaycastParams|task|typeof|warn|tick|UDim2|UDim|BrickColor|Ray|Region3|PhysicalProperties|DateTime|Random|script|plugin|shared|settings|UserSettings|elapsedTime|delay|spawn|wait'
TYPES='Instance|Model|BasePart|Part|MeshPart|Player|Humanoid|Animator|AnimationTrack|Attachment|Bone|ParticleEmitter|Beam|Trail|PointLight|SpotLight|SurfaceAppearance|Folder|Camera|Sound|AudioPlayer|AudioEmitter|AudioFader|AudioListener|AudioDeviceOutput|AudioCompressor|Wire|RBXScriptConnection|RBXScriptSignal|Vector3|Vector2|CFrame|Color3|NumberSequence|NumberRange|ColorSequence|TweenInfo|Tween|RaycastParams|RaycastResult|EnumItem|Enum[A-Za-z.]*|UDim2|IKControl|Motor6D|Workspace|Terrain|KeyframeSequence|Keyframe|Pose|AnimationController|RemoteEvent|CollectionService'
out=$("${B}luau-analyze" --formatter=plain $files 2>&1 || true)
real=$(echo "$out" | grep -v -E "Unknown global '($ROBLOX)'" \
    | grep -v -E "Unknown type '($TYPES)'" \
    | grep -v -E "^\s*$" || true)
if [ -n "$real" ]; then
    echo "$real"
    echo "analyze: $(echo "$real" | wc -l) finding(s) above"
    fail=1
else
    echo "analyze: clean (Roblox globals/types filtered: $(echo "$out" | grep -c . || true) lines)"
fi

echo "== shared numbers (game configs vs renders)"
LUAU_BIN=${LUAU_BIN:-} "${PYTHON:-python3}" tests/shared/check_shared.py || fail=1

if [ $fail -ne 0 ]; then echo "FAILED"; exit 1; fi
echo "all Luau checks passed"
