"""
make_sfx.py - generate the dragon benchmark's sounds with rbx_sfx.py and write
the cue sheet (frames from beats.json), then mix it and report sync + QC.

  python make_sfx.py --out work/sfx            # sounds + cues.json + soundtrack.wav + report

"sync": true marks cues with a sharp attack: their onset is measured in the
mix (and later in the video) and must land within one frame of the cue.
Soft-attack sounds (roar swell, risers, loops) are placed by ear, not measured.
The frost-arc crackles are cued on the frames make_fx.py strikes its arcs on,
so sound and lightning share one list.
"""

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SFX = os.path.join(HERE, "..", "..", "scripts", "rbx_sfx.py")
sys.path.insert(0, HERE)
from make_fx import ARCS_T2, ARCS_T3, PUFFS  # noqa: E402  (arc strike and nostril puff frames)

SOUNDS = ["roar", "ice_burst", "frost_charge", "beam_start", "beam_loop", "beam_stop", "ice_impact",
          "crystal_grow", "shatter", "evolve_riser", "evolve_burst", "ascended_loop", "frost_puff",
          "wind_loop", "wing_flap", "aura_loop", "frost_crackle"]
VARIANTS = {"frost_crackle": 3}   # rotated so repeated arcs don't sound identical


def files(name):
    n = VARIANTS.get(name, 1)
    return [name + ".wav"] if n == 1 else [f"{name}_{v + 1:02d}.wav" for v in range(n)]


def crackles(b):
    """One crackle per arc strike (two strikes on a frame = one louder crackle).
    None in the last frames before the evolve burst: the riser ends in ~80 ms of
    silence so the hit lands harder, and a crackle there would fill it."""
    BU = b["burst"]
    out = []
    frames = sorted(set(ARCS_T2 + ARCS_T3))
    for i, f in enumerate(frames):
        if BU - 6 < f < BU + 4:
            continue
        double = (ARCS_T2 + ARCS_T3).count(f) > 1
        out.append({"name": f"crackle{f}", "file": files("frost_crackle")[i % 3], "frame": f,
                    "gain_db": (-13 if double else -15)})
    return out


def cues(b):
    A, C, R = b["awaken"], b["charge"], b["release"]
    BF, BO, SH = b["beam_full"], b["beam_off"], b["shatter"]
    GA, BU, END = b["gather"], b["burst"], b["end"]
    REC = b["recover"]
    roar_open = 78          # Roar clip frame 21-24 (jaw starts to open) on the timeline
    return [
        {"name": "wind", "file": "wind_loop.wav", "frame": 1, "loop_until": END, "gain_db": -20,
         "fade_in_frames": 20, "fade_out_frames": 30},
        {"name": "puff1", "file": "frost_puff.wav", "frame": PUFFS[0][0], "gain_db": -14},
        {"name": "wing_up", "file": "wing_flap.wav", "frame": 84, "gain_db": -8},
        {"name": "roar", "file": "roar.wav", "frame": roar_open, "gain_db": -3},
        {"name": "awaken", "file": "ice_burst.wav", "frame": A, "gain_db": -2, "sync": True},
        {"name": "charge", "file": "frost_charge.wav", "frame": C, "cut_at": R + 1, "gain_db": -6},
        {"name": "release", "file": "beam_start.wav", "frame": R + 1, "gain_db": -2, "sync": True},
        {"name": "beam", "file": "beam_loop.wav", "frame": BF, "loop_until": BO + 2, "gain_db": -9,
         "fade_in_frames": 3, "fade_out_frames": 8},
        {"name": "impact", "file": "ice_impact.wav", "frame": BF, "gain_db": -3, "sync": True},
        {"name": "grow", "file": "crystal_grow.wav", "frame": BF + 2, "gain_db": -10},
        {"name": "beam_stop", "file": "beam_stop.wav", "frame": BO, "gain_db": -6, "sync": True},
        {"name": "steam", "file": "frost_puff.wav", "frame": REC + 2, "gain_db": -14},
        {"name": "shatter", "file": "shatter.wav", "frame": SH, "gain_db": -3, "sync": True},
        {"name": "gather", "file": "evolve_riser.wav", "frame": GA, "gain_db": -5},
        {"name": "wing_rise", "file": "wing_flap.wav", "frame": 368, "gain_db": -7},
        {"name": "evolve", "file": "evolve_burst.wav", "frame": BU, "gain_db": 0, "sync": True},
        {"name": "ring_grow", "file": "crystal_grow.wav", "frame": BU + 1, "gain_db": -8},
        {"name": "ascended", "file": "ascended_loop.wav", "frame": BU + 11, "loop_until": END, "gain_db": -12,
         "fade_in_frames": 30, "fade_out_frames": 30},
        {"name": "puff3", "file": "frost_puff.wav", "frame": PUFFS[2][0], "gain_db": -16},
        # Awakened tier bed: from the awakening until the evolve burst covers it
        {"name": "aura_bed", "file": "aura_loop.wav", "frame": A, "loop_until": BU + 4, "gain_db": -12,
         "fade_in_frames": 24, "fade_out_frames": 6},
    ] + crackles(b)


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
                        "--seed", str(a.seed), "--variants", str(VARIANTS.get(name, 1))], check=True)
    sheet = {"fps": b["fps"], "frames": b["end"], "start_frame": 1, "ceiling_db": -1.0, "cues": cues(b)}
    path = os.path.join(a.out, "cues.json")
    with open(path, "w") as fh:
        json.dump(sheet, fh, indent=1)
    wavs = [os.path.join(a.out, f) for n in SOUNDS for f in files(n)]
    subprocess.run([sys.executable, SFX, "check", *wavs, "--json", os.path.join(a.out, "qc.json")], check=True)
    subprocess.run([sys.executable, SFX, "cue", path, "--out", os.path.join(a.out, "soundtrack.wav"),
                    "--report", os.path.join(a.out, "sync_mix.json")], check=True)


if __name__ == "__main__":
    main()
