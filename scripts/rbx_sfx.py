#!/usr/bin/env python3
"""rbx_sfx.py - synthesize original, royalty-free game sound effects for Roblox.

Pure Python + numpy. Writes 16-bit 44.1 kHz WAV (or OGG/MP3 when ffmpeg is on
PATH). Everything it makes is generated from maths, so it is yours to upload
and use anywhere: no licence, no credit needed.

Commands
  make     one sound:   python rbx_sfx.py make hit --out hit.wav --variants 4
  library  every preset into a folder (with a manifest.json)
  list     list presets
  layer    mix several WAVs into one (e.g. a whoosh + an impact + a tail)

Sound-design rules built in (see references/sfx.md):
  * Layer it: transient (click/crack) + body (tone/thump) + tail (noise/room).
  * Short attack, fast decay for hits; the first 10-30 ms sells the impact.
  * Make 3-5 variants with small pitch/timing changes so repeats don't machine-gun.
  * Normalise to about -1 dBFS peak, fade the ends (no clicks), mono for 3D sounds.

Roblox import limits (create.roblox.com/docs/audio/assets): .mp3 .ogg .wav .flac,
< 20 MB, < 7 minutes, <= 48 kHz, mono or stereo.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import wave

import numpy as np

SR = 44100


# ------------------------------------------------------------ primitives ---
def t_axis(dur):
    return np.arange(int(SR * dur)) / SR


def env_adsr(n, a=0.005, d=0.1, s=0.0, r=0.05, sus_time=0.0):
    a_n, d_n, s_n, r_n = (int(SR * v) for v in (a, d, sus_time, r))
    e = np.concatenate([
        np.linspace(0, 1, max(a_n, 1), endpoint=False),
        np.linspace(1, s, max(d_n, 1), endpoint=False),
        np.full(max(s_n, 0), s),
        np.linspace(s, 0, max(r_n, 1)),
    ])
    if len(e) < n:
        e = np.concatenate([e, np.zeros(n - len(e))])
    return e[:n]


def env_exp(n, decay):
    """Exponential decay; `decay` = seconds to fall to ~1/e."""
    return np.exp(-np.arange(n) / (SR * decay))


def osc(freq, dur, kind="sine", phase=0.0):
    """freq can be a number or an array (for sweeps)."""
    n = int(SR * dur)
    f = np.broadcast_to(np.asarray(freq, dtype=float), (n,)) if np.ndim(freq) else np.full(n, float(freq))
    ph = 2 * np.pi * np.cumsum(f) / SR + phase
    if kind == "sine":
        return np.sin(ph)
    if kind == "square":
        return np.sign(np.sin(ph))
    if kind == "saw":
        return 2 * ((ph / (2 * np.pi)) % 1.0) - 1
    if kind == "tri":
        return 2 * np.abs(2 * ((ph / (2 * np.pi)) % 1.0) - 1) - 1
    raise ValueError(kind)


def sweep(f0, f1, dur, curve="exp"):
    n = int(SR * dur)
    x = np.linspace(0, 1, n)
    if curve == "exp":
        return f0 * (f1 / f0) ** x
    return f0 + (f1 - f0) * x


def noise(dur, rng, color="white"):
    n = int(SR * dur)
    w = rng.standard_normal(n)
    if color == "pink":  # Voss-ish via cumulative filtering
        w = onepole_lp(w, 2000) + 0.5 * onepole_lp(w, 400) + 0.25 * w
    elif color == "brown":
        w = np.cumsum(w)
        w -= onepole_lp(w, 20)
    return w / (np.max(np.abs(w)) + 1e-9)


def onepole_lp(x, cutoff):
    """One-pole low-pass; cutoff may be an array (sweeping filter)."""
    c = np.broadcast_to(np.asarray(cutoff, dtype=float), x.shape)
    a = 1 - np.exp(-2 * np.pi * c / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def biquad(x, kind, freq, q=0.707):
    """RBJ biquad (lowpass, highpass, bandpass) with a fixed frequency."""
    w0 = 2 * np.pi * freq / SR
    cw, sw = np.cos(w0), np.sin(w0)
    alpha = sw / (2 * q)
    if kind == "lowpass":
        b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
    elif kind == "highpass":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
    elif kind == "bandpass":
        b = [alpha, 0, -alpha]
    else:
        raise ValueError(kind)
    a0, a1, a2 = 1 + alpha, -2 * cw, 1 - alpha
    b0, b1, b2 = (v / a0 for v in b)
    a1, a2 = a1 / a0, a2 / a0
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    for i in range(len(x)):
        xi = x[i]
        yi = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, xi, y1, yi
        y[i] = yi
    return y


def svf_band(x, freq, q=2.0):
    """State-variable band-pass with a sweepable frequency array (for whooshes)."""
    f = np.broadcast_to(np.asarray(freq, dtype=float), x.shape)
    g = 2 * np.sin(np.pi * np.clip(f, 20, SR / 6) / SR)
    damp = 1.0 / q
    low = band = 0.0
    y = np.empty_like(x)
    for i in range(len(x)):
        high = x[i] - low - damp * band
        band += g[i] * high
        low += g[i] * band
        y[i] = band
    return y


def pad(x, dur):
    n = int(SR * dur)
    return np.concatenate([x, np.zeros(max(0, n - len(x)))])[:max(n, len(x))]


def mix(*parts):
    n = max(len(p) for p, _ in parts)
    out = np.zeros(n)
    for p, gain in parts:
        out[:len(p)] += p * gain
    return out


def delay(x, sec):
    return np.concatenate([np.zeros(int(SR * sec)), x])


def softclip(x, drive=1.5):
    return np.tanh(x * drive) / np.tanh(drive)


def room(x, rng, size=0.25, wet=0.18):
    """Cheap reverb tail: a few decaying, low-passed echoes."""
    out = np.concatenate([x, np.zeros(int(SR * size * 3))])
    for k, d in enumerate((0.029, 0.037, 0.051, 0.067, 0.083)):
        tap = np.concatenate([np.zeros(int(SR * d * (1 + size))), x]) * (0.6 ** (k + 1))
        out[:len(tap)] += wet * onepole_lp(tap[:len(out)], 3500)[:len(out)]
    return out


def finish(x, peak_db=-1.0, fade_ms=4):
    x = x - np.mean(x)
    # trim trailing silence
    thr = 10 ** (-60 / 20) * (np.max(np.abs(x)) + 1e-9)
    idx = np.nonzero(np.abs(x) > thr)[0]
    if len(idx):
        x = x[: min(len(x), idx[-1] + int(SR * 0.02))]
    fi = int(SR * fade_ms / 1000)
    fo = max(fi, min(int(len(x) * 0.12), int(SR * 0.15)))  # gentle tail, never a hard cut
    if len(x) > fi + fo:
        x[:fi] *= np.linspace(0, 1, fi)
        x[-fo:] *= np.linspace(1, 0, fo) ** 2
    pk = np.max(np.abs(x)) + 1e-9
    return x * (10 ** (peak_db / 20) / pk)


# --------------------------------------------------------------- presets ---
# Each preset: f(rng, p) -> mono float array. p = pitch multiplier (~1.0).

def s_hit(rng, p):  # punch / body hit: thump + crack + short noise
    d = 0.35
    thump = osc(sweep(160 * p, 45 * p, d), d) * env_exp(int(SR * d), 0.07)
    crack = biquad(noise(0.05, rng), "highpass", 2500) * env_exp(int(SR * 0.05), 0.006)
    body = biquad(noise(0.2, rng), "lowpass", 900 * p) * env_exp(int(SR * 0.2), 0.03)
    return softclip(mix((thump, 1.0), (crack, 0.6), (body, 0.5)), 2.0)


def s_heavy_hit(rng, p):  # boss / slam
    d = 0.9
    sub = osc(sweep(90 * p, 30 * p, d), d) * env_exp(int(SR * d), 0.22)
    crunch = biquad(noise(0.4, rng), "lowpass", 1800) * env_exp(int(SR * 0.4), 0.06)
    crack = biquad(noise(0.06, rng), "highpass", 1800) * env_exp(int(SR * 0.06), 0.01)
    return room(softclip(mix((sub, 1.0), (crunch, 0.7), (crack, 0.5)), 2.5), rng, 0.4, 0.25)


def s_swing(rng, p):  # sword / fist whoosh
    d = 0.32
    n = int(SR * d)
    x = np.linspace(0, 1, n)
    f = 400 * p + 2400 * p * np.sin(np.pi * x) ** 2
    w = svf_band(noise(d, rng), f, 1.6)
    e = np.sin(np.pi * np.clip(x * 1.1, 0, 1)) ** 2
    return w * e


def s_slash(rng, p):  # whoosh + metallic ring + cut
    sw = s_swing(rng, p * 1.2)
    ring_d = 0.5
    ring = (osc(3100 * p, ring_d) + 0.6 * osc(4730 * p, ring_d) + 0.3 * osc(6890 * p, ring_d))
    ring *= env_exp(int(SR * ring_d), 0.09)
    cut = biquad(noise(0.08, rng), "highpass", 3000) * env_exp(int(SR * 0.08), 0.012)
    return mix((sw, 0.8), (delay(ring, 0.12), 0.25), (delay(cut, 0.11), 0.7))


def s_explosion(rng, p):
    d = 2.8
    n = int(SR * d)
    rumble = onepole_lp(noise(d, rng, "brown"), 300 * p) * env_exp(n, 0.6)
    blast = onepole_lp(noise(d, rng), np.linspace(6000, 300, n) * p) * env_exp(n, 0.25)
    sub = osc(sweep(70 * p, 25 * p, d), d) * env_exp(n, 0.35)
    crackle = biquad(noise(d, rng), "highpass", 3000) * (rng.random(n) < 0.004) * env_exp(n, 0.5) * 6
    return room(softclip(mix((rumble, 1.0), (blast, 0.9), (sub, 0.9), (crackle, 0.2)), 2.2), rng, 0.6, 0.3)


def s_laser(rng, p):
    d = 0.25
    f = sweep(1800 * p, 220 * p, d)
    x = osc(f, d, "saw") * 0.6 + osc(f * 1.01, d, "square") * 0.4
    return onepole_lp(x * env_exp(int(SR * d), 0.08), 5000)


def s_coin(rng, p):
    a = osc(988 * p, 0.08, "square") * env_adsr(int(SR * 0.08), 0.002, 0.07, 0.3, 0.01)
    b = osc(1319 * p, 0.35, "square") * env_exp(int(SR * 0.35), 0.1)
    return onepole_lp(np.concatenate([a, b]), 6000) * 0.6


def s_jump(rng, p):
    d = 0.22
    return onepole_lp(osc(sweep(220 * p, 660 * p, d), d, "square") * env_exp(int(SR * d), 0.08), 3500)


def s_land(rng, p):
    d = 0.25
    thud = osc(sweep(110 * p, 50 * p, d), d) * env_exp(int(SR * d), 0.05)
    dust = biquad(noise(0.25, rng), "lowpass", 1200) * env_exp(int(SR * 0.25), 0.05)
    return mix((thud, 1.0), (dust, 0.5))


def s_footstep(rng, p):  # generic; make variants, pitch per surface
    d = 0.14
    tap = biquad(noise(d, rng), "bandpass", 700 * p, 1.2) * env_exp(int(SR * d), 0.02)
    heel = osc(sweep(140 * p, 70 * p, 0.06), 0.06) * env_exp(int(SR * 0.06), 0.015)
    scuff = biquad(noise(0.1, rng), "highpass", 3000) * env_exp(int(SR * 0.1), 0.03)
    return mix((tap, 1.0), (heel, 0.5), (delay(scuff, 0.02), 0.15))


def s_dash(rng, p):
    d = 0.22
    n = int(SR * d)
    x = np.linspace(0, 1, n)
    w = svf_band(noise(d, rng), 600 * p + 3500 * p * x, 1.3) * (1 - x) ** 1.5
    return mix((w, 1.0), (osc(sweep(300 * p, 900 * p, d), d) * (1 - x) ** 3, 0.15))


def s_powerup(rng, p):
    notes = [523.25, 659.25, 783.99, 1046.5]
    out = []
    for f in notes:
        out.append(osc(f * p, 0.07, "square") * env_adsr(int(SR * 0.07), 0.002, 0.05, 0.4, 0.015))
    tail = osc(1046.5 * p, 0.4, "tri") * env_exp(int(SR * 0.4), 0.15)
    return onepole_lp(np.concatenate(out + [tail]), 6000) * 0.6


def s_level_up(rng, p):
    chord = [523.25, 659.25, 783.99, 1046.5, 1318.5]
    d = 1.4
    x = np.zeros(int(SR * d))
    for i, f in enumerate(chord):
        tone = (osc(f * p, d - i * 0.06, "tri") + 0.3 * osc(f * 2 * p, d - i * 0.06)) * env_exp(int(SR * (d - i * 0.06)), 0.45)
        x[int(SR * i * 0.06):] += tone[: len(x) - int(SR * i * 0.06)]
    sh = biquad(noise(d, rng), "highpass", 7000) * env_exp(int(SR * d), 0.4) * (0.5 + 0.5 * osc(9, d))
    return room(mix((x, 0.5), (sh, 0.12)), rng, 0.5, 0.25)


def s_magic_cast(rng, p):
    d = 0.9
    n = int(SR * d)
    x = np.zeros(n)
    for k in range(5):
        f = sweep((400 + 90 * k) * p, (1200 + 250 * k) * p, d)
        x += osc(f * (1 + rng.uniform(-0.004, 0.004)), d)
    e = env_adsr(n, 0.25, 0.3, 0.5, 0.35, 0.0)
    sparkle = biquad(noise(d, rng), "highpass", 6000) * (rng.random(n) < 0.01) * 8
    return room(mix((x * e / 5, 1.0), (sparkle * e, 0.15)), rng, 0.5, 0.3)


def s_heal(rng, p):
    notes = [659.25, 783.99, 987.77, 1318.5]
    d = 1.1
    x = np.zeros(int(SR * d))
    for i, f in enumerate(notes):
        tone = osc(f * p, 0.7) * env_exp(int(SR * 0.7), 0.25)
        st = int(SR * i * 0.09)
        x[st:st + len(tone)] += tone[: len(x) - st]
    return room(x * 0.5, rng, 0.6, 0.35)


def s_charge(rng, p):  # rising energy, loops well as a hold sound if trimmed
    d = 1.2
    n = int(SR * d)
    f = sweep(150 * p, 900 * p, d)
    x = osc(f, d, "saw") * 0.4 + osc(f * 1.5, d) * 0.3
    trem = 0.7 + 0.3 * osc(sweep(6, 24, d), d)
    return onepole_lp(x * trem * np.linspace(0.2, 1, n), sweep(800, 6000, d))


def s_pop(rng, p):  # bubble / egg hatch / spawn
    d = 0.12
    return osc(sweep(900 * p, 250 * p, d), d) * env_exp(int(SR * d), 0.03)


def s_ui_click(rng, p):
    d = 0.04
    return mix((osc(2000 * p, d) * env_exp(int(SR * d), 0.006), 1.0),
               (biquad(noise(d, rng), "highpass", 4000) * env_exp(int(SR * d), 0.003), 0.3))


def s_ui_hover(rng, p):
    d = 0.06
    return osc(sweep(1200 * p, 1500 * p, d), d) * env_adsr(int(SR * d), 0.005, 0.05, 0, 0.005) * 0.5


def s_ui_error(rng, p):
    a = osc(220 * p, 0.12, "square") * env_adsr(int(SR * 0.12), 0.003, 0.1, 0.2, 0.01)
    return onepole_lp(np.concatenate([a, a * 0.8]), 2500) * 0.6


def s_hatch(rng, p):  # egg crack -> pop -> sparkle
    cracks = np.zeros(int(SR * 0.5))
    for k in range(4):
        c = biquad(noise(0.03, rng), "bandpass", rng.uniform(1500, 3500), 3) * env_exp(int(SR * 0.03), 0.005)
        st = int(SR * (0.05 + k * rng.uniform(0.06, 0.11)))
        cracks[st:st + len(c)] += c[: len(cracks) - st]
    return mix((cracks, 0.8), (delay(s_pop(rng, p * 0.8), 0.48), 1.0),
               (delay(s_level_up(rng, p * 1.5), 0.52), 0.35))


PRESETS = {
    "hit": (s_hit, "Punch/body hit: thump + crack"),
    "heavy_hit": (s_heavy_hit, "Slam/boss hit with sub and room"),
    "swing": (s_swing, "Sword/fist whoosh (band-passed noise sweep)"),
    "slash": (s_slash, "Whoosh + metallic ring + cut"),
    "explosion": (s_explosion, "Blast + rumble + sub + crackle"),
    "laser": (s_laser, "Sci-fi zap (falling saw)"),
    "coin": (s_coin, "Two-note pickup"),
    "jump": (s_jump, "Rising chiptune jump"),
    "land": (s_land, "Soft landing thud"),
    "footstep": (s_footstep, "Generic footstep; use --variants and per-material pitch"),
    "dash": (s_dash, "Short rising whoosh"),
    "powerup": (s_powerup, "Arpeggio power-up"),
    "level_up": (s_level_up, "Chord + shimmer fanfare"),
    "magic_cast": (s_magic_cast, "Rising shimmering cast"),
    "heal": (s_heal, "Soft chime run"),
    "charge": (s_charge, "Rising energy charge"),
    "pop": (s_pop, "Bubble/spawn pop"),
    "hatch": (s_hatch, "Egg crack, pop, sparkle"),
    "ui_click": (s_ui_click, "Button click"),
    "ui_hover": (s_ui_hover, "Button hover blip"),
    "ui_error": (s_ui_error, "Denied buzz"),
}


# --------------------------------------------------------------------- io ---
def write_wav(path, x):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    data = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    base, ext = os.path.splitext(path)
    wav_path = path if ext.lower() == ".wav" else base + ".tmp.wav"
    with wave.open(wav_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data)
    if wav_path != path:
        if not shutil.which("ffmpeg"):
            os.replace(wav_path, base + ".wav")
            print("[sfx] ffmpeg not found, wrote WAV instead")
            return base + ".wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path, path], check=True)
        os.remove(wav_path)
    return path


def read_wav(path):
    with wave.open(path, "rb") as w:
        n, ch, sw = w.getnframes(), w.getnchannels(), w.getsampwidth()
        buf = w.readframes(n)
        if sw == 1:  # 8-bit PCM is unsigned
            raw = (np.frombuffer(buf, dtype=np.uint8).astype(float) - 128) / 128.0
        elif sw == 2:
            raw = np.frombuffer(buf, dtype="<i2").astype(float) / 32768.0
        elif sw == 3:  # 24-bit PCM: widen to int32 with sign extension
            b = np.frombuffer(buf, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
            v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
            raw = np.where(v >= 1 << 23, v - (1 << 24), v).astype(float) / 8388608.0
        elif sw == 4:
            raw = np.frombuffer(buf, dtype="<i4").astype(float) / 2147483648.0
        else:
            raise SystemExit(f"{path}: unsupported WAV sample width {sw * 8}-bit (use 8/16/24/32-bit PCM)")
        if ch > 1:
            raw = raw.reshape(-1, ch).mean(axis=1)
        if w.getframerate() != SR:  # naive resample
            idx = np.linspace(0, len(raw) - 1, int(len(raw) * SR / w.getframerate()))
            raw = np.interp(idx, np.arange(len(raw)), raw)
    return raw


def make(name, out, variants=1, seed=1, pitch=1.0, spread=0.06):
    fn = PRESETS[name][0]
    base, ext = os.path.splitext(out)
    ext = ext or ".wav"
    paths = []
    for v in range(variants):
        rng = np.random.default_rng(seed + v * 101)
        p = pitch * (1 + (rng.uniform(-spread, spread) if variants > 1 else 0))
        x = finish(fn(rng, p))
        path = f"{base}{'' if variants == 1 else f'_{v + 1:02d}'}{ext}"
        paths.append(write_wav(path, x))
        print(f"[sfx] {name} -> {paths[-1]} ({len(x) / SR:.2f}s)")
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("preset", choices=sorted(PRESETS))
    m.add_argument("--out", required=True, help=".wav, or .ogg/.mp3 with ffmpeg")
    m.add_argument("--variants", type=int, default=1)
    m.add_argument("--seed", type=int, default=1)
    m.add_argument("--pitch", type=float, default=1.0, help="1.0 normal, 0.8 bigger, 1.25 smaller")
    lb = sub.add_parser("library")
    lb.add_argument("--out", required=True)
    lb.add_argument("--variants", type=int, default=1)
    lb.add_argument("--format", default="wav", choices=["wav", "ogg", "mp3"])
    ly = sub.add_parser("layer")
    ly.add_argument("inputs", nargs="+", help="file.wav[@offset_s[@gain]]")
    ly.add_argument("--out", required=True)
    sub.add_parser("list")
    a = ap.parse_args(argv)

    if a.cmd == "list":
        for k, (_, d) in PRESETS.items():
            print(f"{k:11s} {d}")
    elif a.cmd == "make":
        make(a.preset, a.out, a.variants, a.seed, a.pitch)
    elif a.cmd == "library":
        manifest = {}
        for k, (_, d) in PRESETS.items():
            paths = make(k, os.path.join(a.out, f"{k}.{a.format}"), a.variants)
            manifest[k] = dict(desc=d, files=[os.path.basename(p) for p in paths],
                               licence="Generated by rbx_sfx.py; public domain (CC0)")
        with open(os.path.join(a.out, "manifest.json"), "w") as f:
            json.dump(manifest, f, indent=2)
    elif a.cmd == "layer":
        parts = []
        for spec in a.inputs:
            bits = spec.split("@")
            x = read_wav(bits[0])
            off = float(bits[1]) if len(bits) > 1 else 0.0
            g = float(bits[2]) if len(bits) > 2 else 1.0
            parts.append((delay(x, off), g))
        write_wav(a.out, finish(mix(*parts)))
        print(f"[sfx] layered {len(parts)} -> {a.out}")


if __name__ == "__main__":
    main(sys.argv[1:])
