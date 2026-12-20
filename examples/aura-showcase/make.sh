#!/usr/bin/env bash
# Aura power-up showcase, built only with this toolkit's scripts.
#   BLENDER=/path/to/blender ./make.sh          (Windows: run it from Git Bash)
# Needs Blender 4.2+ (tested 5.3), Python 3 with numpy + pillow, and ffmpeg.
# Output: out/aura-showcase.mp4 (with sound), out/aura-showcase.gif, work/frames/*.png
set -euo pipefail
cd "$(dirname "$0")"
B=${BLENDER:-blender}
PY=${PYTHON:-python3}
S=../../scripts
mkdir -p work out

# 1. R15 rig, then the hero, the moves, the arena and the camera shots
"$B" -b -P $S/rbx_animate.py -- rig --out work/rig.blend
"$B" -b -P build_scene.py -- --blend work/rig.blend --out work/scene.blend

# 2. render look: Cycles, AgX, motion blur, bloom. The scene keeps its own
#    night lighting and animated camera.
"$B" -b -P $S/rbx_cinematic.py -- --blend work/scene.blend setup --engine cycles \
    --preset youtube --samples 48 --look keep --keep-camera --keep-materials \
    --bloom 0.8 --subject R15_Body

# 3. VFX: one grey explosion sheet to tint, then bake every effect in fx.json
$PY $S/rbx_vfx.py make explosion --gray --out work/explosion_gray_grid8x8.png
"$B" -b -P $S/rbx_fx3d.py -- --blend work/scene.blend --spec fx.json --save work/showcase.blend

# 4. soundtrack from the SFX synth, synced to the beats (frame / 30 = seconds)
for p in charge powerup dash slash swing hit laser magic_cast land explosion heavy_hit; do
    $PY $S/rbx_sfx.py make $p --out work/$p.wav
done
$PY $S/rbx_sfx.py make charge --pitch 0.8 --out work/charge_low.wav
$PY $S/rbx_sfx.py make explosion --pitch 0.75 --out work/explosion_low.wav
(cd work && $PY ../$S/rbx_sfx.py layer \
    magic_cast.wav@0.30@0.35 charge_low.wav@1.30@0.7 charge.wav@1.45@0.8 \
    powerup.wav@2.667@1.0 explosion_low.wav@2.667@0.9 heavy_hit.wav@2.667@0.9 \
    dash.wav@3.867@1.0 swing.wav@4.20@0.8 slash.wav@4.267@1.0 hit.wav@4.367@0.9 \
    laser.wav@4.367@0.6 magic_cast.wav@4.40@0.5 explosion.wav@4.767@1.0 \
    heavy_hit.wav@4.767@0.8 land.wav@5.10@0.5 land.wav@5.32@0.4 --out sfx_raw.wav)
# the offsets above are frame / 30; frame 1 is shown at 0 s, so trim one frame
# (frame N appears at (N - 1) / 30 s) and every sound lands on its frame
ffmpeg -v error -y -i work/sfx_raw.wav \
    -af "atrim=start=0.0333333,asetpts=PTS-STARTPTS,afade=t=out:st=6.1:d=0.56" -t 6.667 work/sfx.wav

# 5. render: MP4 with sound, anime impact frames on the burst and the wave hit,
#    a GIF for READMEs / Discord, and the PNG frames for thumbnails.
#    Full quality (1080p, 48 samples) takes hours on a CPU. Quick look:
#    PERCENT=50 SAMPLES=12 ./make.sh. A re-run resumes from the PNGs already in
#    work/frames; FRESH=1 renders every frame again.
PCT=${PERCENT:-100}
SPP=${SAMPLES:-48}
EXTRA=()
if [ "${FRESH:-0}" = 1 ]; then EXTRA+=(--fresh); fi
"$B" -b -P $S/rbx_cinematic.py -- --blend work/showcase.blend render \
    --out out/aura-showcase.mp4 --audio work/sfx.wav --impact-frames 80,143 \
    --vignette 0.35 --gif out/aura-showcase.gif --gif-width 640 --frames-dir work/frames \
    --percent "$PCT" --samples "$SPP" ${EXTRA[@]+"${EXTRA[@]}"}
echo "done: out/aura-showcase.mp4"
