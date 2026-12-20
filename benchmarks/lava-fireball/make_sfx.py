"""
make_sfx.py - generate the Lava Dragon fireball sounds with rbx_sfx.py, write
the cue sheet (frames from beats.json), then mix it and report sync + QC.

  python make_sfx.py --out work/sfx            # sounds + cues.json + soundtrack.wav + report

"sync": true marks cues with a sharp attack: their onset is measured in the
mix (and later in the video) and must land within one frame of the cue.
"""

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SFX = os.path.join(HERE, "..", "..", "scripts", "rbx_sfx.py")

SOUNDS = ["fire_loop", "fire_charge", "fireball_launch", "explosion", "rock_clatter", "smoke_exhale"]


def cues(b):
    C, R, I, REC, END = b["charge"], b["release"], b["impact"], b["recover"], b["end"]
    L = R + 1                                   # the ball leaves the mouth (see make_fx.py)
    return [
        {"name": "lava_bed", "file": "fire_loop.wav", "frame": 1, "loop_until": END, "gain_db": -24,
         "fade_in_frames": 20, "fade_out_frames": 30},
        {"name": "charge", "file": "fire_charge.wav", "frame": C, "cut_at": L, "gain_db": -5},
        {"name": "release", "file": "fireball_launch.wav", "frame": L, "gain_db": -2, "sync": True},
        {"name": "impact", "file": "explosion.wav", "frame": I, "gain_db": -1, "sync": True},
        {"name": "burning", "file": "fire_loop.wav", "frame": I + 2, "loop_until": I + 60, "gain_db": -11,
         "fade_in_frames": 4, "fade_out_frames": 20},
        # the blast throws 12 rocks; they come down from about 10 frames after the impact
        {"name": "rocks", "file": "rock_clatter.wav", "frame": I + 10, "gain_db": -8},
        # loud enough to read over the explosion tail (it was buried at -14)
        {"name": "exhale", "file": "smoke_exhale.wav", "frame": REC, "gain_db": -1},
    ]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--beats", default=os.path.join(HERE, "beats.json"))
    p.add_argument("--seed", type=int, default=7)
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)
    with open(a.beats) as fh:
        b = json.load(fh)
    for name in SOUNDS:
        subprocess.run([sys.executable, SFX, "make", name, "--out", os.path.join(a.out, name + ".wav"),
                        "--seed", str(a.seed)], check=True)
    sheet = {"fps": b["fps"], "frames": b["end"], "start_frame": 1, "ceiling_db": -1.0, "cues": cues(b)}
    path = os.path.join(a.out, "cues.json")
    with open(path, "w") as fh:
        json.dump(sheet, fh, indent=1)
    wavs = [os.path.join(a.out, n + ".wav") for n in SOUNDS]
    subprocess.run([sys.executable, SFX, "check", *wavs, "--json", os.path.join(a.out, "qc.json")], check=True)
    subprocess.run([sys.executable, SFX, "cue", path, "--out", os.path.join(a.out, "soundtrack.wav"),
                    "--report", os.path.join(a.out, "sync_mix.json")], check=True)


if __name__ == "__main__":
    main()
