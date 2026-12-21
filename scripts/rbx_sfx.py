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
  check    QC report: peak, true peak, loudness (LUFS), clipping, DC, loop seam
  cue      lay sounds on a timeline from a cue sheet (frames), limit, and
           measure each sync-critical onset in the result (or in a video)

Presets ending in _loop are seamless: the noise is periodic over the loop and
every tone has a whole number of cycles, so the end flows into the start.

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
    # DC blocker: a 20 Hz high-pass, not "minus the mean". Brown-noise rumbles
    # drift, and subtracting one average for the whole file leaves the quiet
    # tail sitting on a constant offset instead of decaying to zero.
    x = biquad(x - np.mean(x), "highpass", 20.0)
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
    return _normalise(x, peak_db)


def finish_loop(x, peak_db=-1.0):
    """Normalise a loop without fades or trimming (both would break the seam)."""
    return _normalise(x - np.mean(x), peak_db)


def _normalise(x, peak_db):
    """Sample peak to peak_db, then lower it further if sharp transients put
    the true (inter-sample) peak above it: players and codecs clip those too."""
    x = x * (10 ** (peak_db / 20) / (np.max(np.abs(x)) + 1e-9))
    tp = true_peak_db(x)
    return x * 10 ** ((peak_db - tp) / 20) if tp > peak_db else x


def periodic_noise(dur, rng, lo=20.0, hi=16000.0, slope=0.0):
    """Noise that repeats exactly every `dur` seconds (built in the frequency
    domain), band-limited to lo..hi Hz; slope -0.5 = pink, -1 = brown-ish."""
    n = int(SR * dur)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    mag = np.where((freqs >= lo) & (freqs <= hi), 1.0, 0.0)
    mag[1:] *= freqs[1:] ** slope
    spec = mag * np.exp(1j * rng.uniform(0, 2 * np.pi, len(freqs)))
    x = np.fft.irfft(spec, n)
    return x / (np.max(np.abs(x)) + 1e-9)


def loop_freq(f, dur):
    """Nearest frequency with a whole number of cycles in the loop."""
    return max(1, round(f * dur)) / dur


def formants(x, bank, q=5.0):
    out = np.zeros_like(x)
    for f, g in bank:
        out += svf_band(x, f, q) * g
    return out


def crystal_partials(rng, d, base, count=8, decay=0.5, spread=0.15):
    """Inharmonic glassy pings (ice, crystal) with staggered starts."""
    n = int(SR * d)
    out = np.zeros(n)
    for _ in range(count):
        f = base * rng.uniform(1.0, 4.2)
        st = int(SR * rng.uniform(0, spread))
        m = n - st
        out[st:] += osc(f, (m + 1) / SR)[:m] * env_exp(m, decay * rng.uniform(0.35, 1.0)) * rng.uniform(0.3, 1.0)
    return out / max(count, 1)


def grains(rng, d, density, f_lo, f_hi, length=0.012, rise=None):
    """Sparse short band-passed clicks (creaks, debris ticks, sparkles);
    density = grains per second (array or number), rise = pitch drift 0..1."""
    n = int(SR * d)
    out = np.zeros(n)
    dens = np.broadcast_to(np.asarray(density, dtype=float), (n,))
    hits = np.nonzero(rng.random(n) < dens / SR)[0]
    g_n = int(SR * length)
    for h in hits:
        k = h / n
        f = f_lo + (f_hi - f_lo) * (k if rise else rng.random())
        g = osc(f, length) * env_exp(g_n, length / 4) * rng.uniform(0.4, 1.0)
        m = min(g_n, n - h)
        out[h:h + m] += g[:m]
    return out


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


# ---- creature, ice and aura sounds (dragon benchmark) ----------------------

def s_roar(rng, p):  # big creature roar: growl source through low 'aah' formants + rasp + room
    d = 2.6
    n = int(SR * d)
    x = np.linspace(0, 1, n)
    f0 = (58 + 40 * np.sin(np.pi * np.clip(x * 1.2, 0, 1)) ** 0.6) * p
    wob = onepole_lp(rng.standard_normal(n), 6)
    f0 = f0 * (1 + 0.05 * wob / (np.max(np.abs(wob)) + 1e-9))
    src = osc(f0, d, "saw") + 0.7 * osc(f0 * 0.5, d, "saw")          # subharmonic = growl
    am = biquad(rng.standard_normal(n), "bandpass", 45, 0.8)
    rasp = 1 + 0.7 * am / (np.max(np.abs(am)) + 1e-9)
    bank = [(190 * p, 0.9), (560 * p, 1.0), (980 * p, 0.55), (2300 * p, 0.2)]
    voice = formants(src * rasp, bank, 4.0)
    breath = formants(noise(d, rng), bank, 3.0) * 0.5
    env = env_adsr(n, 0.18, 0.25, 0.85, 0.75, d - 1.2)
    body = softclip(mix((voice, 1.0), (breath, 0.6)) * env, 2.2)
    chest = osc(f0 * 0.5, d) * env * 0.35                                # sub weight
    return room(mix((body, 1.0), (chest, 1.0)), rng, 0.7, 0.3)


def s_ice_burst(rng, p):  # aura awakening: sub boom + crack + crystalline shimmer + whoosh
    d = 2.2
    n = int(SR * d)
    boom = osc(sweep(85 * p, 30 * p, d), d) * env_exp(n, 0.35)
    crack = biquad(noise(0.08, rng), "highpass", 2000) * env_exp(int(SR * 0.08), 0.01)
    shimmer = crystal_partials(rng, d, 1700 * p, 10, 0.7, 0.2)
    whoosh = svf_band(noise(d, rng), sweep(3200, 380, d), 1.2) * env_exp(n, 0.45)
    return room(softclip(mix((boom, 1.0), (crack, 0.6), (shimmer, 0.5), (whoosh, 0.35)), 1.8), rng, 0.6, 0.3)


def s_frost_charge(rng, p):  # 1.25 s riser: suction noise sweeping up, rising tone, denser sparkles
    d = 1.25
    n = int(SR * d)
    x = np.linspace(0, 1, n)
    suck = svf_band(noise(d, rng), 300 * p + 3600 * p * x ** 2, 2.0) * x ** 1.4
    tone = osc(sweep(170 * p, 760 * p, d), d, "saw") * 0.3 + osc(sweep(340 * p, 1520 * p, d), d) * 0.2
    tone = onepole_lp(tone, sweep(500, 5200, d)) * x ** 2
    sparkle = grains(rng, d, 20 + 600 * x ** 2, 3500 * p, 9000 * p, 0.008)
    return mix((suck, 0.8), (tone, 0.6), (sparkle, 0.25))


def s_beam_start(rng, p):  # breath release: thump + bright blast + falling zap
    d = 0.7
    n = int(SR * d)
    thump = osc(sweep(150 * p, 48 * p, 0.35), 0.35) * env_exp(int(SR * 0.35), 0.08)
    blast = onepole_lp(noise(d, rng), sweep(9500, 1400, d)) * env_exp(n, 0.13)
    zap = osc(sweep(2600 * p, 520 * p, 0.25), 0.25, "saw") * env_exp(int(SR * 0.25), 0.05)
    return softclip(mix((thump, 1.0), (blast, 0.85), (zap, 0.25)), 1.6)


def s_beam_loop(rng, p, dur=1.0):  # seamless frost-beam hold: rushing air + cold whine + crackle
    n = int(SR * dur)
    t = np.arange(n) / SR
    rush = periodic_noise(dur, rng, 180, 7000, -0.45)
    f1, f2 = loop_freq(640 * p, dur), loop_freq(963 * p, dur)
    whine = np.sin(2 * np.pi * f1 * t) + 0.5 * np.sin(2 * np.pi * (f1 + 1 / dur) * t) + 0.35 * np.sin(2 * np.pi * f2 * t)
    am = 1 + 0.18 * np.sin(2 * np.pi * loop_freq(11, dur) * t)
    crackle = np.zeros(n)
    g_n = int(SR * 0.006)
    for h in np.nonzero(rng.random(n) < 90 / SR)[0]:                    # wraps around the seam
        idx = (h + np.arange(g_n)) % n
        crackle[idx] += rng.standard_normal(g_n) * env_exp(g_n, 0.0015)
    return (rush * 0.8 + whine * 0.12 + crackle * 0.25) * am


def s_beam_stop(rng, p):  # beam cut: whine falls away + fizzle
    d = 0.8
    n = int(SR * d)
    fall = osc(sweep(900 * p, 140 * p, d), d) * env_exp(n, 0.18)
    fizz = biquad(noise(d, rng), "highpass", 2500) * env_exp(n, 0.22)
    return mix((fall, 0.5), (fizz, 0.6))


def s_ice_impact(rng, p):  # frost hit: thump + broadband crack + glassy pings + debris ticks
    d = 1.5
    n = int(SR * d)
    thump = osc(sweep(120 * p, 40 * p, 0.6), 0.6) * env_exp(int(SR * 0.6), 0.12)
    crack = biquad(noise(0.12, rng), "highpass", 1200) * env_exp(int(SR * 0.12), 0.018)
    crunch = biquad(noise(0.5, rng), "bandpass", 2400 * p, 0.9) * env_exp(int(SR * 0.5), 0.06)
    glass = crystal_partials(rng, d, 2100 * p, 12, 0.35, 0.08)
    ticks = grains(rng, d, 160 * np.exp(-np.linspace(0, 6, n)), 2500, 7000, 0.006)
    return room(softclip(mix((thump, 1.0), (crack, 0.7), (crunch, 0.5), (glass, 0.6), (ticks, 0.3)), 1.8),
                rng, 0.45, 0.25)


def s_crystal_grow(rng, p):  # crystals forming: fast rising creaks, then a glassy ring
    d = 0.8
    n = int(SR * d)
    x = np.linspace(0, 1, n)
    creak = grains(rng, d, 900 * (1 - x) + 50, 600 * p, 3200 * p, 0.01, rise=True)
    ring = crystal_partials(rng, d, 2600 * p, 6, 0.3, 0.3)
    return mix((creak, 0.6), (ring, 0.7))


def s_shatter(rng, p):  # ice shatter: burst of glassy grains + inharmonic rings, fast decay
    d = 1.2
    n = int(SR * d)
    burst = grains(rng, d, 2500 * np.exp(-np.linspace(0, 9, n)), 2000 * p, 9000 * p, 0.01)
    noise_b = biquad(noise(0.25, rng), "highpass", 3000) * env_exp(int(SR * 0.25), 0.04)
    rings = crystal_partials(rng, d, 2400 * p, 14, 0.25, 0.12)
    return room(mix((burst, 0.7), (noise_b, 0.5), (rings, 0.8)), rng, 0.4, 0.2)


def s_evolve_riser(rng, p):  # 1.8 s gather: rising tone + accelerating pulses + swell; ends in a short gap
    d = 1.8
    n = int(SR * d)
    x = np.linspace(0, 1, n)
    tone = osc(sweep(90 * p, 520 * p, d), d, "saw") * 0.35 + osc(sweep(180 * p, 1040 * p, d), d) * 0.25
    tone = onepole_lp(tone, sweep(400, 6000, d))
    rate = 2 + 16 * x ** 2                                               # pulses speed up
    phase = 2 * np.pi * np.cumsum(rate) / SR
    pulses = (0.5 + 0.5 * np.sin(phase)) ** 6
    swell = svf_band(noise(d, rng), 400 + 5000 * x ** 2, 1.5)
    out = mix((tone * (0.3 + 0.7 * x ** 2), 0.7), (osc(55 * p, d) * pulses, 0.6), (swell * x ** 2, 0.5))
    out[int(n * 0.955):] = 0.0                                           # ~80 ms of silence before the hit
    return out


def s_evolve_burst(rng, p):  # transformation: huge boom + shimmer chord + a higher roar
    d = 3.4
    n = int(SR * d)
    boom = osc(sweep(70 * p, 26 * p, d), d) * env_exp(n, 0.55)
    blast = onepole_lp(noise(d, rng), sweep(11000, 400, d)) * env_exp(n, 0.3)
    crack = biquad(noise(0.1, rng), "highpass", 1500) * env_exp(int(SR * 0.1), 0.015)
    chord = np.zeros(n)
    for f in (880, 1108.7, 1318.5, 1760):                                # A major shimmer
        chord += osc(f * p, d) * env_adsr(n, 0.02, 0.4, 0.5, 2.5, 0.4)
    shimmer = crystal_partials(rng, d, 1500 * p, 14, 1.0, 0.4)
    roar = pad(s_roar(rng, p * 1.18), d)[:n] * np.linspace(1, 0.4, n)
    return room(softclip(mix((boom, 1.0), (blast, 0.7), (crack, 0.6), (chord / 4, 0.25), (shimmer, 0.4),
                             (roar, 0.55)), 1.6), rng, 0.8, 0.3)


def s_ascended_loop(rng, p, dur=4.0):  # seamless choir-like pad for the top tier
    n = int(SR * dur)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f, g in ((220, 0.5), (329.6, 0.45), (440, 0.4), (493.9, 0.25), (659.3, 0.2)):
        fl = loop_freq(f * p, dur)
        vib = 0.003 * np.sin(2 * np.pi * loop_freq(5, dur) * t + rng.uniform(0, 6.28))
        ph = 2 * np.pi * fl * t + 2 * np.pi * fl * np.cumsum(vib) / SR
        voice = np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)
        swell = 0.75 + 0.25 * np.sin(2 * np.pi * t / dur + rng.uniform(0, 6.28))
        out += voice * g * swell
    air = periodic_noise(dur, rng, 2500, 9000, -0.3) * (0.6 + 0.4 * np.sin(2 * np.pi * 2 * t / dur))
    return out / 2 + air * 0.06


def s_frost_puff(rng, p):  # soft icy exhale from the nostrils
    d = 0.8
    n = int(SR * d)
    x = np.linspace(0, 1, n)
    hiss = svf_band(noise(d, rng), 1800 * p - 900 * p * x, 1.2)
    return hiss * env_adsr(n, 0.08, 0.2, 0.6, 0.45, 0.1)


def s_smoke_exhale(rng, p):  # hot smoky exhale after a fire attack: low breath, hiss, a few embers
    d = 1.1
    n = int(SR * d)
    x = np.linspace(0, 1, n)
    breath = svf_band(noise(d, rng, "pink"), 700 * p - 300 * p * x, 0.9)
    hiss = biquad(noise(d, rng), "highpass", 3500) * 0.25
    embers = grains(rng, d, 18 * (1 - x) + 2, 1800, 6000, 0.004)
    body = mix((breath, 1.0), (hiss, 0.5), (embers, 0.35))
    return body * env_adsr(n, 0.06, 0.25, 0.55, 0.6, 0.15)


def s_rock_clatter(rng, p):  # small rocks landing and rolling: a few knocks, then sparse ticks
    d = 1.4
    n = int(SR * d)
    out = np.zeros(n)
    t = 0.0
    for k in range(9):                       # landings bunch up early, then thin out
        t += rng.uniform(0.03, 0.12) * (1 + k * 0.25)
        i = int(SR * t)
        if i >= n - int(SR * 0.08):
            break
        g = int(SR * 0.08)
        f = rng.uniform(250, 600) * p
        knock = osc(sweep(f, f * 0.6, 0.08), 0.08) * env_exp(g, 0.012)
        click = biquad(noise(0.08, rng), "bandpass", rng.uniform(1500, 3500) * p, 1.5) * env_exp(g, 0.006)
        out[i:i + g] += (knock * 0.8 + click * 0.6) * (0.9 ** k)
    ticks = grains(rng, d, 30 * np.exp(-np.linspace(0, 4, n)), 2000, 6000, 0.004)
    return room(out + ticks * 0.25, rng, 0.3, 0.2)


def s_wind_loop(rng, p, dur=6.0):  # seamless cold wind bed (two periodic noise bands, slow swells)
    n = int(SR * dur)
    t = np.arange(n) / SR
    low = periodic_noise(dur, rng, 60, 700, -0.8)
    high = periodic_noise(dur, rng, 900, 4500, -0.5)
    s1 = 0.6 + 0.4 * np.sin(2 * np.pi * t / dur + 1.0)
    s2 = 0.5 + 0.5 * np.sin(2 * np.pi * 2 * t / dur + 2.5)
    return low * s1 * 0.8 + high * s2 * 0.25


def s_wing_flap(rng, p):  # big leathery wing beat: low whoosh + membrane flutter
    d = 0.75
    n = int(SR * d)
    x = np.linspace(0, 1, n)
    f = 160 * p + 900 * p * np.sin(np.pi * x) ** 2
    w = svf_band(noise(d, rng), f, 1.3) * np.sin(np.pi * np.clip(x * 1.15, 0, 1)) ** 2
    flutter = 1 + 0.35 * np.sin(2 * np.pi * 24 * x * d)
    thump = osc(sweep(90 * p, 45 * p, 0.25), 0.25) * env_exp(int(SR * 0.25), 0.06)
    return mix((w * flutter, 1.0), (delay(thump, d * 0.45), 0.35))


def s_fire_charge(rng, p):  # 1.4 s flame riser: roar building up, accelerating crackle, low swell
    d = 1.4
    n = int(SR * d)
    x = np.linspace(0, 1, n)
    roar = svf_band(noise(d, rng, "pink"), 220 * p + 1300 * p * x ** 1.6, 1.4) * (0.15 + 0.85 * x ** 1.5)
    rumble = onepole_lp(noise(d, rng, "brown"), 160 * p + 260 * p * x)
    rumble = biquad(rumble, "highpass", 35) * x ** 2         # no sub-audio drift (DC after OGG coding)
    crackle = grains(rng, d, 15 + 260 * x ** 2, 1800 * p, 6500 * p, 0.006)
    return mix((roar, 1.0), (rumble, 0.7), (crackle, 0.35))


def s_fireball_launch(rng, p):  # fireball release: thump + flame burst + roaring tail
    d = 0.9
    n = int(SR * d)
    thump = osc(sweep(120 * p, 42 * p, 0.3), 0.3) * env_exp(int(SR * 0.3), 0.07)
    burst = onepole_lp(noise(d, rng), sweep(7000, 600, d)) * env_adsr(n, 0.004, 0.12, 0.35, 0.5, 0.15)
    roar = svf_band(noise(d, rng, "pink"), sweep(900 * p, 300 * p, d), 1.2) * env_exp(n, 0.3)
    crackle = grains(rng, d, np.linspace(220, 20, n), 2000 * p, 7000 * p, 0.005)
    return softclip(mix((thump, 1.0), (burst, 0.8), (roar, 0.6), (crackle, 0.25)), 1.5)


def s_fire_loop(rng, p, dur=3.0):  # seamless burning bed: low roar, hiss, crackle that wraps the seam
    n = int(SR * dur)
    t = np.arange(n) / SR
    roar = periodic_noise(dur, rng, 80 * p, 1600 * p, -0.7)
    hiss = periodic_noise(dur, rng, 2000 * p, 7000 * p, -0.3)
    swell = 0.75 + 0.25 * np.sin(2 * np.pi * 2 * t / dur + 0.7)      # whole cycles: seamless
    crackle = np.zeros(n)
    for rate, length, taps in ((40, 0.004, 6), (12, 0.012, 24)):      # bright ticks, low pops
        g_n = int(SR * length)
        kern = np.hanning(taps) / (taps / 2)                            # each grain low-passed alone
        for h in np.nonzero(rng.random(n) < rate / SR)[0]:
            g = np.convolve(rng.standard_normal(g_n + taps), kern, "valid")[:g_n]
            idx = (h + np.arange(g_n)) % n                              # wraps around the seam
            crackle[idx] += g * env_exp(g_n, length / 4) * rng.uniform(0.3, 1.0)
    return roar * swell * 0.9 + hiss * 0.12 + crackle * 0.5


def s_frost_crackle(rng, p):  # icy electric arc: snap, buzzing zaps, glassy ticks (cue one per arc strike)
    d = 0.45
    n = int(SR * d)
    x = np.linspace(0, 1, n)
    snap = biquad(noise(0.03, rng), "highpass", 2500) * env_exp(int(SR * 0.03), 0.003)
    zap = np.zeros(n)
    for k in range(int(rng.integers(3, 6))):                            # 3-5 short buzz bursts
        st = 0 if k == 0 else int(SR * rng.uniform(0.01, 0.18))
        ln = min(int(SR * rng.uniform(0.015, 0.05)), n - st)
        b = osc(rng.uniform(90, 160) * p, (ln + 1) / SR, "square")[:ln]
        zap[st:st + ln] += b * env_exp(ln, ln / SR / 3) * rng.uniform(0.4, 1.0)
    zap = biquad(zap, "highpass", 1200)                                  # keep the buzz, lose the thud
    ticks = grains(rng, d, 1800 * np.exp(-7 * x), 3000 * p, 9500 * p, 0.004)
    glass = crystal_partials(rng, d, 3200 * p, 5, 0.12, 0.05)
    return mix((snap, 0.9), (zap, 0.5), (ticks, 0.45), (glass, 0.35))


def s_aura_loop(rng, p, dur=4.0):  # seamless soft aura bed: cold low hum, airy shimmer, sparse glints
    n = int(SR * dur)
    t = np.arange(n) / SR
    hum = np.zeros(n)
    for f, g in ((82.5, 0.6), (123.75, 0.35), (165, 0.25)):
        f1 = loop_freq(f * p, dur)
        hum += g * (np.sin(2 * np.pi * f1 * t) + 0.6 * np.sin(2 * np.pi * (f1 + 1 / dur) * t))  # slow beating
    air = periodic_noise(dur, rng, 1800, 7000, -0.4) * (0.65 + 0.35 * np.sin(2 * np.pi * t / dur + 0.4))
    shimmer = np.zeros(n)
    for f, g in ((1318.5, 0.5), (1975.5, 0.35), (2637, 0.2)):
        f1 = loop_freq(f * p, dur)
        shimmer += g * np.sin(2 * np.pi * f1 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 2 * t / dur + rng.uniform(0, 6.28)))
    glint = np.zeros(n)
    g_n = int(SR * 0.25)
    k = np.arange(g_n) / SR
    env = env_exp(g_n, 0.05) * (1 - np.exp(-k / 0.002))                # 2 ms attack: no click
    for h in np.nonzero(rng.random(n) < 2.5 / SR)[0]:                   # wraps around the seam
        idx = (h + np.arange(g_n)) % n
        glint[idx] += np.sin(2 * np.pi * rng.uniform(2200, 5200) * p * k) * env * rng.uniform(0.3, 1.0)
    return hum * 0.45 + air * 0.25 + shimmer * 0.06 + glint * 0.15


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
    "roar": (s_roar, "Big creature roar: growl through formants, rasp, room"),
    "ice_burst": (s_ice_burst, "Aura awakening: sub boom, crack, crystal shimmer"),
    "frost_charge": (s_frost_charge, "1.25 s riser: suction sweep, rising tone, sparkles"),
    "beam_start": (s_beam_start, "Breath/beam release: thump, blast, zap"),
    "beam_loop": (s_beam_loop, "Seamless 1 s beam hold: rush, cold whine, crackle"),
    "beam_stop": (s_beam_stop, "Beam cut: falling whine, fizzle"),
    "ice_impact": (s_ice_impact, "Frost hit: thump, crack, glassy pings, debris"),
    "crystal_grow": (s_crystal_grow, "Crystals forming: rising creaks, glassy ring"),
    "shatter": (s_shatter, "Ice shatter: glassy burst and rings"),
    "evolve_riser": (s_evolve_riser, "1.8 s gather riser, ends with a short gap"),
    "evolve_burst": (s_evolve_burst, "Transformation: boom, shimmer chord, roar"),
    "ascended_loop": (s_ascended_loop, "Seamless 4 s choir pad for a top tier aura"),
    "frost_puff": (s_frost_puff, "Soft icy exhale"),
    "wind_loop": (s_wind_loop, "Seamless 6 s cold wind bed"),
    "wing_flap": (s_wing_flap, "Big wing beat: low whoosh, flutter"),
    "fire_charge": (s_fire_charge, "1.4 s flame riser: building roar, crackle, low swell"),
    "fireball_launch": (s_fireball_launch, "Fireball release: thump, flame burst, roaring tail"),
    "fire_loop": (s_fire_loop, "Seamless 3 s burning bed: roar, hiss, crackle"),
    "smoke_exhale": (s_smoke_exhale, "Hot smoky exhale after a fire attack: breath, hiss, embers"),
    "rock_clatter": (s_rock_clatter, "Small rocks landing: a few knocks, then sparse ticks"),
    "frost_crackle": (s_frost_crackle, "Icy electric arc: snap, buzzing zaps, glassy ticks"),
    "aura_loop": (s_aura_loop, "Seamless 4 s soft aura bed: cold hum, airy shimmer, glints"),
}


# --------------------------------------------------------------------- io ---
def _write_pcm(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def write_wav(path, x, max_true_peak=-1.0):
    """Write WAV, or OGG/MP3 through ffmpeg. Lossy codecs overshoot (a file
    normalised to -1 dBFS can decode above 0 dBTP), so a lossy file is decoded
    and re-encoded quieter until its true peak is under max_true_peak."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    base, ext = os.path.splitext(path)
    if ext.lower() == ".wav":
        _write_pcm(path, x)
        return path
    wav_path = base + ".tmp.wav"
    _write_pcm(wav_path, x)
    if not shutil.which("ffmpeg"):
        os.replace(wav_path, base + ".wav")
        print("[sfx] ffmpeg not found, wrote WAV instead")
        return base + ".wav"
    for _ in range(4):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path, path], check=True)
        tp = true_peak_db(read_audio(path))
        if tp <= max_true_peak:
            break
        x = x * 10 ** ((max_true_peak - 0.2 - tp) / 20)
        _write_pcm(wav_path, x)
    os.remove(wav_path)
    return path


def read_audio(path):
    """WAV directly; anything else (OGG, MP3, a video's audio) through ffmpeg."""
    with open(path, "rb") as f:
        is_wav = f.read(4) == b"RIFF"
    if is_wav:
        return read_wav(path)
    if not shutil.which("ffmpeg"):
        raise SystemExit(f"{path}: not a WAV file, and ffmpeg (needed to decode it) is not on PATH")
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "decoded.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), wav], check=True)
        return read_wav(wav)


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


# ------------------------------------------------------------------ QC ---
def _biquad_ba(x, b, a):
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    b0, b1, b2 = b
    a1, a2 = a
    for i in range(len(x)):
        xi = x[i]
        yi = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, xi, y1, yi
        y[i] = yi
    return y


def k_weight(x, sr=SR):
    """ITU-R BS.1770 K-weighting (pre-filter shelf + RLB high-pass), with the
    filter parameters used by pyloudnorm so it works at any sample rate."""
    G, Q, fc = 3.999843853973347, 0.7071752369554196, 1681.974450955533
    A = 10 ** (G / 40)
    w0 = 2 * np.pi * fc / sr
    al = np.sin(w0) / (2 * Q)
    cw, sq = np.cos(w0), np.sqrt(A)
    a0 = (A + 1) - (A - 1) * cw + 2 * sq * al
    b = [A * ((A + 1) + (A - 1) * cw + 2 * sq * al) / a0, -2 * A * ((A - 1) + (A + 1) * cw) / a0,
         A * ((A + 1) + (A - 1) * cw - 2 * sq * al) / a0]
    a = [2 * ((A - 1) - (A + 1) * cw) / a0, ((A + 1) - (A - 1) * cw - 2 * sq * al) / a0]
    y = _biquad_ba(x, b, a)
    Q, fc = 0.5003270373238773, 38.13547087602444
    w0 = 2 * np.pi * fc / sr
    al = np.sin(w0) / (2 * Q)
    cw = np.cos(w0)
    a0 = 1 + al
    b = [(1 + cw) / 2 / a0, -(1 + cw) / a0, (1 + cw) / 2 / a0]
    a = [-2 * cw / a0, (1 - al) / a0]
    return _biquad_ba(y, b, a)


def loudness_lufs(x, sr=SR):
    """Integrated loudness (BS.1770-4: 400 ms blocks, 75 % overlap, absolute
    gate -70 LUFS, relative gate -10 LU). Short sounds use one block."""
    y = k_weight(x, sr)
    blk, hop = int(0.4 * sr), int(0.1 * sr)
    if len(y) < blk:
        ms = np.mean(y ** 2)
        return -0.691 + 10 * np.log10(ms + 1e-12)
    ms = np.array([np.mean(y[i:i + blk] ** 2) for i in range(0, len(y) - blk + 1, hop)])
    lk = -0.691 + 10 * np.log10(ms + 1e-12)
    ms = ms[lk > -70]
    if not len(ms):
        return -70.0
    rel = -0.691 + 10 * np.log10(np.mean(ms)) - 10
    ms2 = ms[(-0.691 + 10 * np.log10(ms + 1e-12)) > rel]
    return -0.691 + 10 * np.log10(np.mean(ms2 if len(ms2) else ms) + 1e-12)


def true_peak_db(x):
    """4x oversampled peak (FFT interpolation), in dBTP."""
    n = len(x)
    if n < 8:
        return 20 * np.log10(np.max(np.abs(x)) + 1e-12)
    spec = np.fft.rfft(x)
    up = np.fft.irfft(spec, n * 4) * 4
    return 20 * np.log10(np.max(np.abs(up)) + 1e-12)


def qc(path, loop=None):
    x = read_audio(path)
    loop = path.rsplit(".", 1)[0].endswith("_loop") if loop is None else loop
    peak = np.max(np.abs(x)) + 1e-12
    out = {"file": os.path.basename(path), "seconds": round(len(x) / SR, 3),
           "peak_dbfs": round(20 * np.log10(peak), 2), "true_peak_dbtp": round(true_peak_db(x), 2),
           "rms_dbfs": round(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12), 2),
           "lufs": round(loudness_lufs(x), 1), "clipped": int(np.sum(np.abs(x) >= 0.9999)),
           "dc": round(float(np.mean(x)), 5)}
    problems = []
    if out["clipped"]:
        problems.append(f"{out['clipped']} clipped samples")
    if out["true_peak_dbtp"] > -0.5:
        problems.append("true peak above -0.5 dBTP")
    if abs(out["dc"]) > 0.01:
        problems.append("DC offset")
    # an offset hiding in one part of the file (often the tail): the average
    # over the whole file can still be near zero
    w = int(0.25 * SR)
    drift = 0.0
    for i in range(0, max(len(x) - w, 1), w):
        seg = x[i:i + w]
        m, sd = abs(float(np.mean(seg))), float(np.std(seg))
        if m > 0.003 and m > sd:
            drift = max(drift, m)
    out["dc_drift"] = round(drift, 4)
    if drift:
        problems.append("DC drift (a stretch sits on an offset)")
    if loop:
        # a click is a jump in value, which shows up as a spike in the second
        # difference; a steep but smooth slope does not (a first-difference
        # test flags those by mistake on low, loud pads)
        d2 = np.abs(x[2:] - 2 * x[1:-1] + x[:-2])
        seam = max(abs(x[1] - 2 * x[0] + x[-1]), abs(x[0] - 2 * x[-1] + x[-2]))
        w = int(0.01 * SR)
        rms_a, rms_b = np.sqrt(np.mean(x[:w] ** 2)), np.sqrt(np.mean(x[-w:] ** 2))
        out["loop_seam_jump"] = round(float(seam / (np.percentile(d2, 99.9) + 1e-9)), 2)
        out["loop_rms_ratio"] = round(float(max(rms_a, rms_b) / (min(rms_a, rms_b) + 1e-9)), 2)
        if out["loop_seam_jump"] > 2.0 or out["loop_rms_ratio"] > 2.0:
            problems.append("loop seam")
    out["status"] = "ok" if not problems else "FAIL: " + ", ".join(problems)
    return out


# ----------------------------------------------------------------- cues ---
def onsets_near(x, t_expect, search=(-0.1, 0.2)):
    """Time of the strongest spectral-flux onset near t_expect (seconds)."""
    n_fft, hop = 1024, 128
    a = max(0, int((t_expect + search[0]) * SR) - n_fft)
    b = min(len(x), int((t_expect + search[1]) * SR) + n_fft)
    seg = x[a:b]
    if len(seg) < n_fft * 2:
        return None
    win = np.hanning(n_fft)
    frames = [np.abs(np.fft.rfft(seg[i:i + n_fft] * win)) for i in range(0, len(seg) - n_fft, hop)]
    flux = [0.0] + [float(np.sum(np.maximum(frames[i] - frames[i - 1], 0))) for i in range(1, len(frames))]
    times = [a / SR + (i * hop + n_fft / 2) / SR for i in range(len(flux))]
    best = max(((f, t) for f, t in zip(flux, times) if t_expect + search[0] <= t <= t_expect + search[1]),
               default=None)
    return best[1] if best else None


def frame_time(sheet, frame):
    """Seconds into the video at which `frame` is shown. The first rendered
    frame (start_frame, default 1, Blender's default frame_start) is at 0 s, so
    frame N is at (N - start_frame) / fps. Placing sounds at N / fps instead
    would make every sound one frame late against the picture."""
    return (frame - float(sheet.get("start_frame", 1))) / float(sheet["fps"])


def cue_mix(sheet, out_path):
    """Mix a cue sheet: {"fps": 30, "frames": 499, "start_frame": 1, "cues":
    [{"file", "frame", "gain_db", "loop_until", "cut_at", "fade_in_frames",
    "fade_out_frames", "sync": true}]} -> WAV. A cue at frame N starts when
    frame N appears (see frame_time)."""
    fps = float(sheet["fps"])
    n = int(SR * sheet["frames"] / fps) + 1
    bus = np.zeros(n)
    base = sheet.get("dir", ".")
    for c in sheet["cues"]:
        x = read_audio(os.path.join(base, c["file"]))
        st = int(round(frame_time(sheet, c["frame"]) * SR))
        if c.get("loop_until") is not None:
            length = int(round((c["loop_until"] - c["frame"]) / fps * SR))
            reps = int(np.ceil(length / len(x))) + 1
            x = np.tile(x, reps)[:length]
        if c.get("fade_in_frames"):
            k = min(len(x), int(c["fade_in_frames"] / fps * SR))
            x[:k] *= np.linspace(0, 1, k)
        if c.get("fade_out_frames"):
            k = min(len(x), int(c["fade_out_frames"] / fps * SR))
            x[-k:] *= np.linspace(1, 0, k) ** 1.5
        if c.get("cut_at") is not None:                     # hard stop (a riser into a hit)
            x = x[:max(0, int(round((c["cut_at"] - c["frame"]) / fps * SR)))]
        g = 10 ** (c.get("gain_db", 0.0) / 20)
        m = min(len(x), n - st)
        if m > 0:
            bus[st:st + m] += x[:m] * g
    # gentle bus limiter: soft knee above -3 dBFS, then peak-normalise to the ceiling
    pk = np.max(np.abs(bus)) + 1e-9
    bus = bus / pk
    bus = np.where(np.abs(bus) > 0.7, np.sign(bus) * (0.7 + 0.3 * np.tanh((np.abs(bus) - 0.7) / 0.3)), bus)
    # the ceiling is a true-peak ceiling (inter-sample peaks clip in players and codecs)
    bus = _normalise(bus, sheet.get("ceiling_db", -1.0))
    write_wav(out_path, bus)
    return bus


def locate(x, template, t_expect, search=0.25):
    """Where `template` (the cue's own first ~150 ms) sits in `x` near t_expect:
    normalised cross-correlation over +-search seconds. Unlike an onset
    detector it finds this sound even when another one starts nearby."""
    tmpl = template[:int(0.15 * SR)]
    tmpl = tmpl - np.mean(tmpl)
    a = max(0, int((t_expect - search) * SR))
    b = min(len(x), int((t_expect + search) * SR) + len(tmpl))
    seg = x[a:b]
    if len(seg) < len(tmpl) + 2:
        return None, 0.0
    nfft = 1 << int(np.ceil(np.log2(len(seg) + len(tmpl))))
    corr = np.fft.irfft(np.fft.rfft(seg, nfft) * np.conj(np.fft.rfft(tmpl, nfft)), nfft)[:len(seg) - len(tmpl) + 1]
    energy = np.sqrt(np.convolve(seg ** 2, np.ones(len(tmpl)), "valid") + 1e-12)
    ncc = corr / (energy * (np.linalg.norm(tmpl) + 1e-12))
    i = int(np.argmax(ncc))
    return (a + i) / SR, float(ncc[i])


def sync_report(x, sheet, offset_s=0.0):
    fps = float(sheet["fps"])
    base = sheet.get("dir", ".")
    rows = []
    for c in sheet["cues"]:
        if not c.get("sync"):
            continue
        t = frame_time(sheet, c["frame"])
        tmpl = read_audio(os.path.join(base, c["file"]))
        found, score = locate(x, tmpl, t + offset_s)
        if found is None or score < 0.2:
            rows.append({"cue": c.get("name", c["file"]), "frame": c["frame"], "status": "not found"})
            continue
        err = found - offset_s - t
        rows.append({"cue": c.get("name", c["file"]), "frame": c["frame"], "expected_s": round(t, 3),
                     "measured_s": round(found - offset_s, 3), "error_ms": round(err * 1000, 1),
                     "error_frames": round(err * fps, 2), "match": round(score, 2),
                     "status": "ok" if abs(err * fps) <= 1.0 else "OFF"})
    return rows


def make(name, out, variants=1, seed=1, pitch=1.0, spread=0.06):
    fn = PRESETS[name][0]
    base, ext = os.path.splitext(out)
    ext = ext or ".wav"
    paths = []
    for v in range(variants):
        rng = np.random.default_rng(seed + v * 101)
        p = pitch * (1 + (rng.uniform(-spread, spread) if variants > 1 else 0))
        x = finish_loop(fn(rng, p)) if name.endswith("_loop") else finish(fn(rng, p))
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
    ck = sub.add_parser("check")
    ck.add_argument("files", nargs="+")
    ck.add_argument("--json", default=None)
    cu = sub.add_parser("cue")
    cu.add_argument("sheet", help="cue sheet JSON (frames)")
    cu.add_argument("--out", required=True)
    cu.add_argument("--report", default=None, help="write the sync + QC report here (JSON)")
    sy = sub.add_parser("sync")
    sy.add_argument("sheet")
    sy.add_argument("media", help="WAV, or a video (audio is extracted with ffmpeg)")
    sy.add_argument("--report", default=None)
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
    elif a.cmd == "check":
        rows = [qc(f) for f in a.files]
        for r in rows:
            extra = f" seam {r['loop_seam_jump']}x" if "loop_seam_jump" in r else ""
            print(f"{r['file']:28s} {r['seconds']:6.2f}s peak {r['peak_dbfs']:6.1f} dBFS  TP {r['true_peak_dbtp']:6.1f}"
                  f"  {r['lufs']:6.1f} LUFS  clip {r['clipped']}{extra}  {r['status']}")
        if a.json:
            with open(a.json, "w") as f:
                json.dump(rows, f, indent=1)
        if any(r["status"] != "ok" for r in rows):
            sys.exit(1)
    elif a.cmd == "cue":
        with open(a.sheet) as f:
            sheet = json.load(f)
        sheet.setdefault("dir", os.path.dirname(os.path.abspath(a.sheet)))
        bus = cue_mix(sheet, a.out)
        rows = sync_report(bus, sheet)
        q = qc(a.out, loop=False)
        for r in rows:
            print(f"[sync] {r['cue']:16s} frame {r['frame']:4d}  " +
                  (f"error {r['error_ms']:+6.1f} ms ({r['error_frames']:+.2f} f) match {r['match']:.2f}  {r['status']}" if "error_ms" in r else r["status"]))
        print(f"[mix] {a.out}: {q['seconds']}s peak {q['peak_dbfs']} dBFS TP {q['true_peak_dbtp']} dBTP "
              f"{q['lufs']} LUFS clip {q['clipped']} {q['status']}")
        if a.report:
            with open(a.report, "w") as f:
                json.dump({"sync": rows, "mix": q}, f, indent=1)
    elif a.cmd == "sync":
        with open(a.sheet) as f:
            sheet = json.load(f)
        sheet.setdefault("dir", os.path.dirname(os.path.abspath(a.sheet)))
        rows = sync_report(read_audio(a.media), sheet)
        for r in rows:
            print(f"[sync] {r['cue']:16s} frame {r['frame']:4d}  " +
                  (f"error {r['error_ms']:+6.1f} ms ({r['error_frames']:+.2f} f) match {r['match']:.2f}  {r['status']}" if "error_ms" in r else r["status"]))
        if a.report:
            with open(a.report, "w") as f:
                json.dump(rows, f, indent=1)
    elif a.cmd == "layer":
        parts = []
        for spec in a.inputs:
            bits = spec.split("@")
            x = read_audio(bits[0])
            off = float(bits[1]) if len(bits) > 1 else 0.0
            g = float(bits[2]) if len(bits) > 2 else 1.0
            parts.append((delay(x, off), g))
        write_wav(a.out, finish(mix(*parts)))
        print(f"[sfx] layered {len(parts)} -> {a.out}")


if __name__ == "__main__":
    main(sys.argv[1:])
