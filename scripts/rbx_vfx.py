#!/usr/bin/env python3
"""rbx_vfx.py - make Roblox flipbook VFX textures without any paid tool.

Pure Python (numpy + Pillow). No Blender needed.

Commands
  make     generate one procedural flipbook sheet (shockwave, slash, sparks...)
  library  generate every effect into a folder, plus Luau presets
  pack     pack a rendered image sequence (Blender, EmberGen, any tool) into a
           Roblox flipbook sheet (2x2 / 4x4 / 8x8 / custom grid)
  preview  turn a sheet back into an animated GIF/MP4 to check it
  luau     print a ready ParticleEmitter preset (Luau) for a sheet
  list     list the built-in effects and their recommended settings

Roblox rules this follows (create.roblox.com/docs/effects/particle-emitters):
  * FlipbookLayout Grid2x2 / Grid4x4 / Grid8x8, or Custom with FlipbookSizeX/Y.
  * Sheet size must be an exact multiple of the grid. 1024x1024 at 8x8 =
    128 px frames is the standard. Leave transparent spacing round each frame.
  * FlipbookFramerate max is 30 fps; OneShot ignores it and spreads the frames
    evenly over the particle Lifetime.
  * Grayscale textures are tinted by ParticleEmitter.Color, so the default
    output is white with alpha (one texture, any colour). --color bakes colour.

Examples
  python rbx_vfx.py make shockwave --out shockwave.png
  python rbx_vfx.py make explosion --grid 8 --size 1024 --out boom.png --colored
  python rbx_vfx.py library --out ./vfx
  python rbx_vfx.py pack "renders/smoke_####.png" --out smoke_sheet.png
  python rbx_vfx.py preview boom.png --grid 8 --out boom.gif
  python rbx_vfx.py luau boom.png --effect explosion --asset-id 1234567
"""
import argparse
import glob
import json
import math
import os
import sys

import numpy as np
from PIL import Image

# ---------------------------------------------------------------- presets ---
# Recommended ParticleEmitter settings per effect. lifetime is in seconds.
# mode: OneShot plays the sheet once over the particle's life (bursts);
# Loop is for sustained effects (auras, flames) and uses framerate.
PRESETS = {
    "shockwave": dict(desc="Expanding ring for landings, slams, explosions", mode="OneShot",
                      lifetime=0.45, size=12, light_emission=1, color="#bfe8ff",
                      orientation="FacingCamera", count=1, colored_default=False),
    "slash": dict(desc="Crescent sword/claw slash arc", mode="OneShot", lifetime=0.25,
                  size=9, light_emission=1, color="#ffffff", orientation="FacingCamera",
                  count=1, colored_default=False),
    "sparks": dict(desc="Radial spark burst for hits and metal clashes", mode="OneShot",
                   lifetime=0.35, size=6, light_emission=1, color="#ffd27a",
                   orientation="FacingCamera", count=1, colored_default=False),
    "impact": dict(desc="Anime-style star impact flash with rays", mode="OneShot",
                   lifetime=0.2, size=8, light_emission=1, color="#ffffff",
                   orientation="FacingCamera", count=1, colored_default=False),
    "smoke": dict(desc="Dissolving smoke puff (dust, landing, aftermath)", mode="OneShot",
                  lifetime=1.2, size=7, light_emission=0, color="#8a8a8a",
                  orientation="FacingCamera", count=4, colored_default=False),
    "explosion": dict(desc="Fireball that burns out into smoke", mode="OneShot",
                      lifetime=1.0, size=14, light_emission=0, color="#ffffff",
                      orientation="FacingCamera", count=1, colored_default=True),
    "lightning": dict(desc="Branching flickering bolt", mode="OneShot", lifetime=0.3,
                      size=10, light_emission=1, color="#9fd8ff",
                      orientation="FacingCamera", count=1, colored_default=False),
    "orb": dict(desc="Looping energy orb / projectile core", mode="Loop", lifetime=1.0,
                size=4, light_emission=1, color="#7fd0ff", orientation="FacingCamera",
                count=1, framerate=30, colored_default=False),
    "flame": dict(desc="Looping flame tongue (torches, auras, burning)", mode="Loop",
                  lifetime=0.8, size=5, light_emission=1, color="#ff9a3c",
                  orientation="FacingCameraWorldUp", count=1, framerate=24,
                  colored_default=False),
    "aura": dict(desc="Looping rising energy wisps for power-up auras, buffs and charging (emit a few around the body)",
                 mode="Loop", lifetime=0.9, size=7, light_emission=1, color="#62d8ff",
                 orientation="FacingCameraWorldUp", count=1, framerate=24, colored_default=False),
    "cracks": dict(desc="Ground cracks that split out from an impact, glow and fade (slams, landings, power-ups); lay flat",
                   mode="OneShot", lifetime=3.0, size=20, light_emission=1, color="#7fe6ff",
                   orientation="VelocityPerpendicular", count=1, colored_default=False),
    "ring_burst": dict(desc="Thin double ring with debris dots (level up, pickup)",
                       mode="OneShot", lifetime=0.6, size=10, light_emission=1,
                       color="#ffe066", orientation="FacingCamera", count=1,
                       colored_default=False),
}

GRID_LAYOUT = {2: "Grid2x2", 4: "Grid4x4", 8: "Grid8x8"}


# ------------------------------------------------------------------ noise ---
def _value_noise(shape, period, rng):
    """Tileable value noise in [0,1]; `period` lattice cells across each axis."""
    h, w = shape
    lat = rng.random((period, period))
    y = np.linspace(0, period, h, endpoint=False)
    x = np.linspace(0, period, w, endpoint=False)
    yi, xi = np.floor(y).astype(int), np.floor(x).astype(int)
    yf, xf = y - yi, x - xi
    yf = yf * yf * (3 - 2 * yf)
    xf = xf * xf * (3 - 2 * xf)
    y0, y1 = yi % period, (yi + 1) % period
    x0, x1 = xi % period, (xi + 1) % period
    a = lat[np.ix_(y0, x0)]
    b = lat[np.ix_(y0, x1)]
    c = lat[np.ix_(y1, x0)]
    d = lat[np.ix_(y1, x1)]
    top = a + (b - a) * xf[None, :]
    bot = c + (d - c) * xf[None, :]
    return top + (bot - top) * yf[:, None]


def fbm(shape, rng, octaves=4, base=4):
    out = np.zeros(shape)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        out += amp * _value_noise(shape, base * 2 ** o, rng)
        tot += amp
        amp *= 0.5
    return out / tot


def shift(img, dy, dx):
    """Wrap-around shift by fractional pixels (for scrolling tileable noise)."""
    iy, ix = int(math.floor(dy)), int(math.floor(dx))
    fy, fx = dy - iy, dx - ix
    a = np.roll(img, (iy, ix), (0, 1))
    b = np.roll(img, (iy, ix + 1), (0, 1))
    c = np.roll(img, (iy + 1, ix), (0, 1))
    d = np.roll(img, (iy + 1, ix + 1), (0, 1))
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


# ---------------------------------------------------------------- helpers ---
def aniso_fbm(shape, rng, px, py, octaves=4):
    """Tileable fbm with different lattice periods across (px) and down (py):
    py < px gives vertical strands (flames, auras, rain)."""
    h, w = shape
    out = np.zeros(shape)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cx, cy = px * 2 ** o, py * 2 ** o
        lat = rng.random((cy, cx))
        yv = np.linspace(0, cy, h, endpoint=False)
        xv = np.linspace(0, cx, w, endpoint=False)
        yi, xi = np.floor(yv).astype(int), np.floor(xv).astype(int)
        yf, xf = yv - yi, xv - xi
        yf, xf = yf * yf * (3 - 2 * yf), xf * xf * (3 - 2 * xf)
        y0, y1, x0, x1 = yi % cy, (yi + 1) % cy, xi % cx, (xi + 1) % cx
        top = lat[np.ix_(y0, x0)] + (lat[np.ix_(y0, x1)] - lat[np.ix_(y0, x0)]) * xf[None, :]
        bot = lat[np.ix_(y1, x0)] + (lat[np.ix_(y1, x1)] - lat[np.ix_(y1, x0)]) * xf[None, :]
        out += amp * (top + (bot - top) * yf[:, None])
        tot += amp
        amp *= 0.5
    return out / tot


def sample_tile(tile, yy, xx):
    """Bilinear sample of a tileable image at float pixel coords (wraps)."""
    h, w = tile.shape
    y0 = np.floor(yy).astype(int)
    x0 = np.floor(xx).astype(int)
    fy, fx = yy - y0, xx - x0
    y0 %= h
    x0 %= w
    y1, x1 = (y0 + 1) % h, (x0 + 1) % w
    a, b = tile[y0, x0], tile[y0, x1]
    c, d = tile[y1, x0], tile[y1, x1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def ease_out(t, p=3):
    return 1 - (1 - t) ** p


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0 + 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


def coords(n):
    """Centred coordinates in [-0.5, 0.5] for an n x n frame."""
    v = (np.arange(n) + 0.5) / n - 0.5
    x, y = np.meshgrid(v, -v)
    return x, y, np.hypot(x, y), np.arctan2(y, x)


def seg_dist(x, y, ax, ay, bx, by):
    """Distance from each pixel to segment a-b."""
    px, py = x - ax, y - ay
    dx, dy = bx - ax, by - ay
    t = np.clip((px * dx + py * dy) / (dx * dx + dy * dy + 1e-12), 0, 1)
    return np.hypot(px - t * dx, py - t * dy)


# Each effect: f(t, n, rng, state) -> (value, alpha) arrays in [0,1].
# value is brightness (used as heat for colour ramps), alpha is coverage.

def fx_shockwave(t, n, rng, st):
    x, y, r, a = coords(n)
    if "noise" not in st:
        st["noise"] = fbm((n, n), rng, 3, 3)
    rad = 0.06 + 0.40 * ease_out(t, 3)
    thick = 0.07 * (1 - t) + 0.008
    wob = (st["noise"] - 0.5) * 0.03 * (1 - t)
    d = np.abs(r + wob - rad)
    ring = smooth(thick, 0, d)
    inner = smooth(rad, rad - thick * 3, r) * 0.25 * (1 - t)  # faint fill behind front
    alpha = np.clip(ring + inner, 0, 1) * (1 - t) ** 1.4
    return np.clip(ring * 1.2, 0, 1), alpha


def fx_slash(t, n, rng, st):
    x, y, r, a = coords(n)
    # sweep head moves fast (ease out), tail follows later -> crescent that wipes
    head = -2.4 + 3.6 * ease_out(min(t / 0.55, 1), 2)
    tail = -2.4 + 3.6 * ease_out(max((t - 0.12) / 0.88, 0), 2)
    ang = np.arctan2(y, x)
    inside = smooth(tail - 0.05, tail + 0.25, ang) * smooth(head + 0.02, head - 0.1, ang)
    # crescent: between outer circle and an offset inner circle
    outer = 0.40
    width = 0.10 * np.clip((ang - tail) / (head - tail + 1e-6), 0, 1) ** 0.8
    band = smooth(outer + 0.01, outer - 0.01, r) * smooth(outer - width - 0.01, outer - width + 0.02, r)
    edge = smooth(0.03, 0.0, np.abs(r - (outer - 0.006))) * 0.8
    val = np.clip(band * 0.75 + edge, 0, 1) * inside
    fade = 1 - smooth(0.6, 1.0, t)
    return np.clip(val * 1.3, 0, 1), np.clip(val, 0, 1) * fade


def fx_sparks(t, n, rng, st):
    x, y, r, a = coords(n)
    if "sparks" not in st:
        k = 26
        st["sparks"] = [(rng.uniform(0, 2 * math.pi), rng.uniform(0.25, 0.46),
                         rng.uniform(0.6, 1.0), rng.uniform(0.004, 0.009)) for _ in range(k)]
    val = np.zeros((n, n))
    for ang, dist, life, w in st["sparks"]:
        lt = min(t / life, 1.0)
        if lt >= 1:
            continue
        head = dist * ease_out(lt, 3)
        tail = dist * ease_out(max(lt - 0.18, 0), 3)
        c, s = math.cos(ang), math.sin(ang)
        dd = seg_dist(x, y, c * tail, s * tail, c * head, s * head)
        val = np.maximum(val, smooth(w * (1 - lt) + 0.002, 0, dd) * (1 - lt) ** 0.7)
    flash = smooth(0.12, 0, r) * max(0, 1 - t * 5)
    v = np.clip(val + flash, 0, 1)
    return v, v


def fx_impact(t, n, rng, st):
    x, y, r, a = coords(n)
    if "rays" not in st:
        k = 9
        st["rays"] = [(i * 2 * math.pi / k + rng.uniform(-0.25, 0.25), rng.uniform(0.3, 0.48),
                       rng.uniform(0.04, 0.08)) for i in range(k)]
    val = np.zeros((n, n))
    grow = ease_out(min(t / 0.35, 1), 4)
    thin = 1 - smooth(0.3, 1.0, t)
    for ang, length, width in st["rays"]:
        da = np.angle(np.exp(1j * (a - ang)))
        L = length * grow
        taper = np.clip(1 - r / (L + 1e-6), 0, 1)
        w = width * thin * taper
        ray = smooth(w + 0.003, 0.0, np.abs(da) * r) * (r < L)
        val = np.maximum(val, ray)
    core = smooth(0.16 * (1 - t) + 0.01, 0.0, r)
    v = np.clip(val + core, 0, 1)
    return v, v * (1 - smooth(0.7, 1.0, t))


def _blobs(st, rng, k, spread):
    if "blobs" not in st:
        st["blobs"] = [(rng.normal(0, spread), rng.normal(0, spread) + 0.02,
                        rng.uniform(0.55, 1.0)) for _ in range(k)]
    return st["blobs"]


def _cluster(x, y, blobs, rad, grow):
    """Union of soft circles; blobs drift outward as `grow` goes 0 -> 1."""
    out = np.zeros_like(x)
    for bx, by, s in blobs:
        cx, cy = bx * (0.4 + grow), by * (0.4 + grow)
        rr = rad * s
        out = np.maximum(out, smooth(rr, rr * 0.25, np.hypot(x - cx, y - cy)))
    return out


def fx_smoke(t, n, rng, st):
    x, y, r, a = coords(n)
    if "noise" not in st:
        st["noise"] = fbm((n, n), rng, 5, 4)
        st["warp"] = fbm((n, n), rng, 3, 2)
    blobs = _blobs(st, rng, 7, 0.11)
    g = ease_out(t, 2)
    nz = shift(st["noise"], -t * 0.1 * n, 0)
    wx = (st["warp"] - 0.5) * 0.10
    shape = _cluster(x + wx, y - t * 0.05 + wx, blobs, 0.14 + 0.15 * g, g)
    dens = shape * (0.25 + 1.0 * nz)
    thr = 0.12 + smooth(0.2, 1.0, t) ** 1.5 * 0.75     # erosion: thin parts vanish first
    alpha = smooth(thr, thr + 0.3, dens) * min(1, t * 10 + 0.1) * 0.9
    val = 0.35 + 0.65 * np.clip(nz * 1.2 - (y + 0.5) * 0.25 + 0.2, 0, 1)  # lit from above
    return np.clip(val, 0, 1), np.clip(alpha, 0, 1)


def billow(shape, rng, octaves=4, base=4, gain=0.5):
    """Puffy 'cauliflower' noise: sum of |2n - 1| octaves, stretched to 0..1."""
    out = np.zeros(shape)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        out += amp * np.abs(2 * _value_noise(shape, base * 2 ** o, rng) - 1)
        tot += amp
        amp *= gain
    out /= tot
    lo, hi = np.percentile(out, 1), np.percentile(out, 99)
    return np.clip((out - lo) / (hi - lo + 1e-9), 0, 1)


def fx_explosion(t, n, rng, st):
    """Billowing fireball: a core of overlapping puffs ringed by smaller ones
    (lobed edge), each shaded as a dome lit from the upper left; white-hot in
    the middle at first, cooling outward and over time into dark smoke that
    rises and burns away from its thin parts. (Lit from one side, so emit it
    with little or no Rotation.)"""
    x, y, r, a = coords(n)
    if "puffs" not in st:
        puffs = []
        for _ in range(7):                                   # core
            ang, rad = rng.uniform(0, 2 * math.pi), math.sqrt(rng.uniform()) * 0.09
            puffs.append((rad * math.cos(ang), rad * math.sin(ang), rng.uniform(0.8, 1.0)))
        k = 11
        for i in range(k):                                   # lobes around the edge
            ang = 2 * math.pi * (i + rng.uniform(-0.3, 0.3)) / k
            rad = rng.uniform(0.11, 0.19)
            puffs.append((rad * math.cos(ang), rad * math.sin(ang) * 0.92, rng.uniform(0.35, 0.72)))
        st["puffs"] = puffs
        st["wx"], st["wy"] = fbm((n, n), rng, 4, 6), fbm((n, n), rng, 4, 6)
        st["heat"] = fbm((n, n), rng, 4, 4)
        st["erode"] = fbm((n, n), rng, 5, 6)
        st["bil"] = billow((n, n), rng, 4, 6)
    g = ease_out(t, 3.2)
    rise = 0.07 * t ** 1.6
    amp = 0.022 + 0.03 * g
    xw = x + (shift(st["wx"], -t * 0.1 * n, 0) - 0.5) * amp * 2
    yw = y - rise + (shift(st["wy"], -t * 0.1 * n, 0) - 0.5) * amp * 2
    dome = np.zeros_like(x)
    for bx, by, s in st["puffs"]:
        cx, cy = bx * (0.25 + 0.95 * g), by * (0.25 + 0.95 * g)
        rr = (0.09 + 0.14 * g) * s
        d = np.hypot(xw - cx, yw - cy)
        dome = np.maximum(dome, np.sqrt(np.clip(1 - (d / rr) ** 2, 0, 1)) * (0.55 + 0.45 * s))
    inside = smooth(0.0, 0.06, dome)
    sc = 0.4 + 0.6 * g                                       # surface billows swell with the ball
    bm = sample_tile(st["bil"], (-(y - rise) / sc + 0.5) * n, (x / sc + 0.5) * n)
    gy, gx = np.gradient((dome + 0.22 * bm * inside) * n * 0.05)
    nx, ny = -gx, gy                                         # image rows run down
    light = np.array([-0.5, 0.65, 0.57])
    light /= np.linalg.norm(light)
    lit = np.clip((nx * light[0] + ny * light[1] + light[2]) / np.sqrt(nx * nx + ny * ny + 1), 0, 1)
    lit /= light[2]                                          # 1 where the surface faces the viewer
    nz = shift(st["heat"], -t * 0.15 * n, 0)
    glob = smooth(0.30 * (0.3 + 0.7 * g) + 0.02, 0.0, np.hypot(x, y - rise))   # hot middle
    temp = 2.0 * (1 - t) ** 1.7
    heat = (0.6 * glob ** 1.3 + 0.55 * dome ** 1.5) * (0.5 + 0.8 * nz) * temp
    heat = np.clip(heat * (0.6 + 0.4 * lit), 0, 1)           # white-hot core stays white
    smoke = (0.03 + 0.14 * lit) * inside
    thr = 0.02 + smooth(0.25, 1.0, t) ** 1.2 * 0.9           # thin parts burn away first
    alpha = smooth(thr, thr + 0.14, dome * (0.6 + 0.5 * st["erode"]) + 0.12 * bm * inside)
    alpha *= min(1.0, t * 30 + 0.3)
    return np.clip(np.maximum(heat, smoke), 0, 1), np.clip(alpha, 0, 1)


def fx_lightning(t, n, rng, st):
    x, y, r, a = coords(n)
    key = int(t * 12)  # re-strike pattern ~ every couple of frames
    if st.get("key") != key:
        st["key"] = key
        lr = np.random.default_rng(rng.integers(1 << 30))
        segs = []

        def bolt(ax, ay, bx, by, depth, w):
            if depth == 0:
                segs.append((ax, ay, bx, by, w))
                return
            mx, my = (ax + bx) / 2, (ay + by) / 2
            L = math.hypot(bx - ax, by - ay)
            nx, ny = -(by - ay) / (L + 1e-9), (bx - ax) / (L + 1e-9)
            off = lr.normal(0, 0.18) * L
            mx, my = mx + nx * off, my + ny * off
            bolt(ax, ay, mx, my, depth - 1, w)
            bolt(mx, my, bx, by, depth - 1, w)
            if depth >= 3 and lr.random() < 0.45:
                ang = math.atan2(by - my, bx - mx) + lr.choice([-1, 1]) * lr.uniform(0.4, 0.9)
                bl = L * lr.uniform(0.3, 0.6)
                bolt(mx, my, mx + math.cos(ang) * bl, my + math.sin(ang) * bl, depth - 2, w * 0.55)

        bolt(lr.uniform(-0.15, 0.15), 0.47, lr.uniform(-0.15, 0.15), -0.47, 6, 0.010)
        st["segs"] = segs
    val = np.zeros((n, n))
    glow = np.zeros((n, n))
    for ax, ay, bx, by, w in st["segs"]:
        d = seg_dist(x, y, ax, ay, bx, by)
        val = np.maximum(val, smooth(w, w * 0.3, d))
        glow = np.maximum(glow, smooth(w * 6, 0, d) * 0.45)
    flick = 0.55 + 0.45 * math.cos(t * 40)
    v = np.clip(val + glow, 0, 1)
    fade = 1 - smooth(0.6, 1.0, t)
    return v, v * flick * fade


def fx_cracks(t, n, rng, st):
    """Radial cracks: split out fast (first 15%), glow, then cool and fade."""
    x, y, r, a = coords(n)
    if "segs" not in st:
        lr = np.random.default_rng(rng.integers(1 << 30))
        segs = []

        def crack(px, py, ang, length, w, depth, d0):
            steps = max(int(length / 0.035), 2)
            dist = d0
            heading = ang
            for _ in range(steps):
                ang = heading + lr.normal(0, 0.28)          # jagged, but keeps its heading
                heading += lr.normal(0, 0.06)
                nx, ny = px + math.cos(ang) * 0.035, py + math.sin(ang) * 0.035
                dist += 0.035
                segs.append((px, py, nx, ny, w, dist))
                if depth > 0 and lr.random() < 0.12:
                    crack(nx, ny, ang + lr.choice([-1, 1]) * lr.uniform(0.5, 1.1),
                          length * lr.uniform(0.25, 0.5), w * 0.6, depth - 1, dist)
                px, py = nx, ny
                w *= 0.97
                if math.hypot(px, py) > 0.47:
                    break

        k = int(lr.integers(9, 12))
        for i in range(k):
            ang = 2 * math.pi * (i + lr.uniform(-0.25, 0.25)) / k
            crack(math.cos(ang) * 0.03, math.sin(ang) * 0.03, ang, lr.uniform(0.3, 0.46),
                  lr.uniform(0.009, 0.014), 2, 0.0)
        st["segs"] = segs
    grow = 0.5 * ease_out(min(t / 0.15, 1.0), 2)          # crack front distance from centre
    core = np.zeros((n, n))
    glow = np.zeros((n, n))
    for ax, ay, bx, by, w, dist in st["segs"]:
        if dist > grow:
            continue
        d = seg_dist(x, y, ax, ay, bx, by)
        core = np.maximum(core, smooth(w, w * 0.25, d))
        glow = np.maximum(glow, smooth(w * 5, 0, d) * 0.5)
    crater = smooth(0.09, 0.0, r) * 0.9 + smooth(0.16, 0.06, r) * 0.35
    heat = 1.0 - smooth(0.2, 0.9, t)                        # glow cools down
    v = np.clip(core * (0.6 + 0.4 * heat) + glow * heat + crater * heat, 0, 1)
    fade = 1 - smooth(0.75, 1.0, t)
    return v, np.clip(core + glow * heat + crater * 0.8, 0, 1) * fade


def fx_aura(t, n, rng, st):
    """Rising energy wisps inside a flame-shaped envelope. Loops seamlessly:
    the strand noise scrolls up exactly one tile per loop."""
    x, y, r, a = coords(n)
    if "strands" not in st:
        st["strands"] = aniso_fbm((n, n), rng, 8, 2, 4)
        st["warp"] = aniso_fbm((n, n), rng, 2, 2, 2)
        st["fine"] = aniso_fbm((n, n), rng, 18, 4, 3)
    py, px = np.mgrid[0:n, 0:n].astype(float)
    scroll = t * n
    warp = (sample_tile(st["warp"], py + scroll * 0.5, px) - 0.5) * n * 0.15
    s1 = sample_tile(st["strands"], py + scroll, px + warp)
    s2 = sample_tile(st["fine"], py + scroll * 2, px + warp * 1.3)
    h = np.clip(y + 0.5, 0, 1)                         # 0 at the bottom, 1 at the top
    width = 0.40 * (1 - h) ** 0.75 + 0.02
    env = smooth(width, width * 0.2, np.abs(x + (sample_tile(st["warp"], py + scroll, px) - 0.5) * 0.05))
    env *= smooth(0.0, 0.14, h) * (1 - smooth(0.55, 0.98, h))
    wisps = smooth(0.42, 0.78, s1 * 0.7 + s2 * 0.3)
    core = smooth(0.22, 0.0, np.abs(x)) * smooth(0.0, 0.1, h) * (1 - smooth(0.15, 0.6, h))
    v = np.clip(wisps * env + core * 0.6, 0, 1)
    return np.clip(v * 1.2, 0, 1), np.clip(wisps * env * 1.25 + core * 0.45, 0, 1)


def fx_orb(t, n, rng, st):
    x, y, r, a = coords(n)
    if "noise" not in st:
        st["noise"] = fbm((n, n), rng, 4, 4)
    # tileable noise scrolled exactly one period over the loop -> seamless
    nz = shift(st["noise"], t * n, t * n * 0.5)
    core = smooth(0.2, 0.0, r)
    halo = smooth(0.46, 0.12, r) * (0.35 + 0.65 * nz)
    pulse = 0.9 + 0.1 * math.sin(t * 2 * math.pi)
    v = np.clip((core + halo * 0.8) * pulse, 0, 1)
    return v, v


def fx_flame(t, n, rng, st):
    x, y, r, a = coords(n)
    if "noise" not in st:
        st["noise"] = fbm((n, n), rng, 5, 4)
        st["noise2"] = fbm((n, n), rng, 3, 2)
    nz = shift(st["noise"], t * n, 0)       # scroll up one full period: seamless
    nz2 = shift(st["noise2"], t * n, 0)
    yy = y + 0.5                             # 0 at bottom, 1 at top
    width = 0.26 * (1 - yy) ** 0.8 + 0.005
    xd = np.abs(x + (nz2 - 0.5) * 0.25 * yy)
    body = smooth(width, 0.0, xd) * smooth(0.02, 0.15, yy)
    dens = body * (0.35 + 0.9 * nz) - yy * 0.45
    alpha = smooth(0.02, 0.4, dens)
    heat = np.clip(dens * 1.6, 0, 1)
    return heat, alpha


def fx_ring_burst(t, n, rng, st):
    x, y, r, a = coords(n)
    if "dots" not in st:
        st["dots"] = [(rng.uniform(0, 2 * math.pi), rng.uniform(0.7, 1.15)) for _ in range(18)]
    r1 = 0.05 + 0.40 * ease_out(t, 3)
    r2 = 0.03 + 0.30 * ease_out(max(t - 0.1, 0) / 0.9, 3)
    w = 0.012 * (1 - t) + 0.003
    ring = smooth(w, 0, np.abs(r - r1)) + 0.7 * smooth(w, 0, np.abs(r - r2))
    dots = np.zeros((n, n))
    for ang, k in st["dots"]:
        rr = r1 * k
        cx, cy = math.cos(ang) * rr, math.sin(ang) * rr
        dots = np.maximum(dots, smooth(0.012 * (1 - t) + 0.002, 0, np.hypot(x - cx, y - cy)))
    v = np.clip(ring + dots, 0, 1)
    return v, v * (1 - t) ** 1.2


EFFECTS = {
    "shockwave": fx_shockwave, "slash": fx_slash, "sparks": fx_sparks, "impact": fx_impact,
    "smoke": fx_smoke, "explosion": fx_explosion, "lightning": fx_lightning, "orb": fx_orb,
    "flame": fx_flame, "ring_burst": fx_ring_burst, "cracks": fx_cracks, "aura": fx_aura,
}

# colour ramps for --colored (heat 0..1 -> RGB)
RAMPS = {
    "fire": [(0.0, (40, 30, 30)), (0.25, (120, 40, 20)), (0.5, (230, 90, 20)),
             (0.75, (255, 190, 60)), (1.0, (255, 250, 220))],
}


def ramp(v, stops):
    out = np.zeros(v.shape + (3,))
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        m = (v >= t0) & (v <= t1)
        k = ((v - t0) / (t1 - t0))[..., None]
        out[m] = (np.array(c0) * (1 - k) + np.array(c1) * k)[m]
    return out


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# --------------------------------------------------------- static textures ---
# Single images (FlipbookLayout None) for Beams, Trails, flat ground decals and
# sparks. White on alpha so Color tints them in Roblox.

def tex_rune(n=1024, seed=1, arms=6):
    """Magic circle: double outer ring, tick band, glyph band, star polygon,
    inner ring and a snowflake core. Rotate it with RotSpeed on a flat emitter
    or a spinning decal; tint it per element."""
    rng = np.random.default_rng(seed)
    x, y, r, a = coords(n)
    px = 1.0 / n
    def ring(R, w):
        return np.clip(1 - np.abs(r - R) / (w + px), 0, 1)
    def line(ax, ay, bx, by, w):
        return np.clip(1 - seg_dist(x, y, ax, ay, bx, by) / (w + px), 0, 1)
    v = np.maximum.reduce([ring(0.475, 0.004), ring(0.455, 0.0022), ring(0.33, 0.003),
                           ring(0.255, 0.0025), ring(0.10, 0.003)])
    # tick band between the outer rings
    ticks = 96
    k = np.round(a / (2 * np.pi) * ticks) / ticks * 2 * np.pi
    tick = (np.abs(a - k) * r < 0.0018 + px) & (r > 0.457) & (r < 0.473)
    v = np.maximum(v, tick * 1.0)
    # glyph band: short procedural marks in sectors between r 0.345 and 0.44
    sectors = 36
    for i in range(sectors):
        a0 = (i + 0.2) / sectors * 2 * np.pi
        for _ in range(rng.integers(2, 4)):
            r0, r1 = rng.uniform(0.35, 0.43, 2)
            d0, d1 = rng.uniform(0, 0.6 / sectors * 2 * np.pi, 2)
            ax, ay = r0 * np.cos(a0 + d0), r0 * np.sin(a0 + d0)
            bx, by = r1 * np.cos(a0 + d1), r1 * np.sin(a0 + d1)
            v = np.maximum(v, line(ax, ay, bx, by, 0.0022) * 0.9)
    # star polygon (two interlocked triangles for 6 arms)
    pts = [(0.33 * np.cos(np.pi / 2 + i * 2 * np.pi / arms), 0.33 * np.sin(np.pi / 2 + i * 2 * np.pi / arms))
           for i in range(arms)]
    step = 2 if arms % 2 == 0 else 2
    for i in range(arms):
        ax, ay = pts[i]
        bx, by = pts[(i + step) % arms]
        v = np.maximum(v, line(ax, ay, bx, by, 0.0028))
        v = np.maximum(v, np.clip(1 - np.abs(np.hypot(x - ax, y - ay) - 0.02) / (0.0025 + px), 0, 1))
    # snowflake core: arms with side branches
    for i in range(arms):
        ang = np.pi / 2 + i * 2 * np.pi / arms
        cx, cy = np.cos(ang), np.sin(ang)
        v = np.maximum(v, line(0, 0, 0.24 * cx, 0.24 * cy, 0.003))
        for t, L in ((0.09, 0.05), (0.16, 0.035)):
            bx, by = t * cx, t * cy
            for s in (-1, 1):
                ang2 = ang + s * np.pi / 3
                v = np.maximum(v, line(bx, by, bx + L * np.cos(ang2), by + L * np.sin(ang2), 0.0024))
    glow = v.copy()
    for _ in range(3):   # cheap blur for a soft halo
        glow = (glow + np.roll(glow, 3, 0) + np.roll(glow, -3, 0) + np.roll(glow, 3, 1) + np.roll(glow, -3, 1)) / 5
    alpha = np.clip(v + glow * 0.9, 0, 1) * (r < 0.495)
    rgb = np.ones(alpha.shape + (3,))
    return Image.fromarray((np.dstack([rgb, alpha[..., None]]) * 255).astype(np.uint8), "RGBA")


def tex_beam(w=512, h=128, seed=1):
    """Tileable energy streaks for a Beam/Trail texture (TextureMode Wrap,
    TextureSpeed 1-4). Seamless along U; bright core line, soft edges."""
    rng = np.random.default_rng(seed)
    streak = aniso_fbm((h, w), rng, 2, 18, 4)
    fine = aniso_fbm((h, w), rng, 6, 40, 3)
    v = (np.arange(h) + 0.5) / h - 0.5
    prof = np.exp(-(v / 0.22) ** 2)[:, None]
    core = np.exp(-(v / 0.035) ** 2)[:, None]
    s = np.clip((streak - 0.35) * 2.2, 0, 1) * 0.75 + np.clip((fine - 0.5) * 3, 0, 1) * 0.35
    alpha = np.clip(prof * (0.25 + s) + core * 0.9, 0, 1)
    rgb = np.ones((h, w, 3))
    return Image.fromarray((np.dstack([rgb, alpha[..., None]]) * 255).astype(np.uint8), "RGBA")


def tex_shard(n=256, seed=1):
    """Ice shard / crystal spark: long thin diamond with a hot centre line.
    Use with Orientation VelocityParallel for streaking shards."""
    x, y, r, a = coords(n)
    d = np.abs(x) / 0.09 + np.abs(y) / 0.48
    body = np.clip(1 - d, 0, 1) ** 0.6
    edge = np.clip(1 - np.abs(x) / 0.012, 0, 1) * np.clip(1 - np.abs(y) / 0.46, 0, 1)
    glow = np.exp(-(r / 0.12) ** 2) * 0.5
    alpha = np.clip(body * 0.8 + edge + glow, 0, 1)
    rgb = np.ones(alpha.shape + (3,))
    return Image.fromarray((np.dstack([rgb, alpha[..., None]]) * 255).astype(np.uint8), "RGBA")


TEXTURES = {"rune": tex_rune, "beam": tex_beam, "shard": tex_shard}
TEXTURE_INFO = {
    "rune": "magic circle for flat ground decals / flat particles (spin with RotSpeed)",
    "beam": "tileable energy streaks for Beam/Trail textures (TextureMode Wrap, TextureSpeed 1-4)",
    "shard": "ice shard / crystal spark, use with VelocityParallel",
}


# ------------------------------------------------------------------- make ---
def render_sheet(effect, grid=8, size=1024, seed=1, colored=None, color=None, pad=2,
                 frames=None):
    if size % grid:
        raise SystemExit(f"--size {size} must be a multiple of --grid {grid}")
    cell = size // grid
    n = cell - 2 * pad
    total = frames or grid * grid
    rng = np.random.default_rng(seed)
    st = {}
    fn = EFFECTS[effect]
    preset = PRESETS[effect]
    colored = preset["colored_default"] if colored is None else colored
    loop = preset["mode"] == "Loop"
    sheet = np.zeros((size, size, 4), dtype=np.float32)
    for i in range(total):
        t = i / total if loop else i / max(total - 1, 1)
        v, al = fn(t, n, rng, st)
        if color:  # an explicit colour always wins over the preset's default ramp
            rgb = np.ones((n, n, 3)) * (np.array(hex_rgb(color)) / 255.0) * (0.6 + 0.4 * v[..., None])
        elif colored and effect in ("explosion", "flame"):
            rgb = ramp(np.clip(v, 0, 1), RAMPS["fire"]) / 255.0
        else:
            rgb = np.repeat((0.55 + 0.45 * v)[..., None], 3, axis=2) if effect == "smoke" \
                else np.repeat(np.clip(0.75 + 0.25 * v, 0, 1)[..., None], 3, axis=2)
        gy, gx = divmod(i, grid)
        y0, x0 = gy * cell + pad, gx * cell + pad
        sheet[y0:y0 + n, x0:x0 + n, :3] = rgb
        sheet[y0:y0 + n, x0:x0 + n, 3] = np.clip(al, 0, 1)
    return Image.fromarray((np.clip(sheet, 0, 1) * 255).astype(np.uint8), "RGBA")


def write_meta(png, effect, grid, frames=None):
    p = dict(PRESETS[effect])
    p.update(effect=effect, file=os.path.basename(png),
             layout=GRID_LAYOUT.get(grid, "Custom"), grid=grid, frames=frames or grid * grid)
    with open(os.path.splitext(png)[0] + ".json", "w") as f:
        json.dump(p, f, indent=2)
    return p


# ------------------------------------------------------------------- pack ---
def pick_grid(count):
    for g in (2, 4, 8):
        if count <= g * g:
            return g
    return 8


def pack(pattern, out, grid=None, size=1024, pad=2, trim=True):
    if "#" in pattern:
        pattern = pattern.replace("#" * pattern.count("#"), "*")
    files = sorted(glob.glob(pattern)) if not os.path.isdir(pattern) else \
        sorted(glob.glob(os.path.join(pattern, "*.png")))
    if not files:
        raise SystemExit(f"no frames match {pattern}")
    grid = grid or pick_grid(len(files))
    slots = grid * grid
    if len(files) != slots:
        # resample evenly so every cell holds a frame (Roblox plays all cells)
        # and the timing over the particle's Lifetime stays right
        idx = np.linspace(0, len(files) - 1, slots).round().astype(int)
        print(f"[pack] {len(files)} frames resampled evenly to fill {grid}x{grid} ({slots} cells)")
        files = [files[i] for i in idx]
    frames = [Image.open(f).convert("RGBA") for f in files]
    if trim:  # crop all frames by the union of their alpha boxes (keeps alignment)
        boxes = [fr.getchannel("A").getbbox() for fr in frames]
        boxes = [b for b in boxes if b]
        if boxes:
            l = min(b[0] for b in boxes); t = min(b[1] for b in boxes)
            r = max(b[2] for b in boxes); btm = max(b[3] for b in boxes)
            w, h = r - l, btm - t
            s = max(w, h)
            cx, cy = (l + r) / 2, (t + btm) / 2
            box = (int(cx - s / 2), int(cy - s / 2), int(cx + s / 2), int(cy + s / 2))
            frames = [fr.crop(box) for fr in frames]
    cell = size // grid
    inner = cell - 2 * pad
    sheet = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    for i, fr in enumerate(frames):
        fr = fr.resize((inner, inner), Image.LANCZOS)
        gy, gx = divmod(i, grid)
        sheet.paste(fr, (gx * cell + pad, gy * cell + pad))
    sheet.save(out)
    with open(os.path.splitext(out)[0] + ".json", "w") as f:  # read by `luau`
        json.dump({"file": os.path.basename(out), "layout": GRID_LAYOUT.get(grid, "Custom"),
                   "grid": grid, "frames": len(frames), "packed": True}, f, indent=2)
    print(f"[pack] {len(frames)} frames -> {out} ({size}x{size}, {GRID_LAYOUT.get(grid, 'Custom')})")
    return grid, len(frames)


# ---------------------------------------------------------------- preview ---
def preview(sheet_path, grid, out, fps=30, frames=None, bg=(24, 26, 32)):
    sheet = Image.open(sheet_path).convert("RGBA")
    cell = sheet.width // grid
    total = frames or grid * grid
    imgs = []
    for i in range(total):
        gy, gx = divmod(i, grid)
        fr = sheet.crop((gx * cell, gy * cell, (gx + 1) * cell, (gy + 1) * cell))
        base = Image.new("RGBA", fr.size, bg + (255,))
        imgs.append(Image.alpha_composite(base, fr).convert("RGB").resize((256, 256)))
    if out.lower().endswith(".gif"):
        imgs[0].save(out, save_all=True, append_images=imgs[1:], duration=int(1000 / fps), loop=0)
    else:  # contact sheet png
        cols = min(8, total)
        rows = math.ceil(total / cols)
        cs = Image.new("RGB", (cols * 128, rows * 128), bg)
        for i, im in enumerate(imgs):
            cs.paste(im.resize((128, 128)), ((i % cols) * 128, (i // cols) * 128))
        cs.save(out)
    print(f"[preview] {out}")


# ------------------------------------------------------------------- luau ---
def luau_preset(name, meta, asset_id="0"):
    mode = meta["mode"]
    lt = meta["lifetime"]
    layout = meta.get("layout", "Grid8x8")
    fr = meta.get("framerate", 30)
    lines = [
        f"-- {name}: {meta.get('desc', '')}",
        f"-- Sheet: {meta.get('file', name + '.png')}  ({layout}, {mode})",
        "local e = Instance.new(\"ParticleEmitter\")",
        f"e.Name = \"{name}\"",
        f"e.Texture = \"rbxassetid://{asset_id}\"",
        f"e.FlipbookLayout = Enum.ParticleFlipbookLayout.{layout}",
    ]
    if layout == "Custom":
        lines += [f"e.FlipbookSizeX = {meta.get('grid', 8)}", f"e.FlipbookSizeY = {meta.get('grid', 8)}"]
    lines += [
        f"e.FlipbookMode = Enum.ParticleFlipbookMode.{mode}",
        "e.FlipbookBlendFrames = true",
        f"e.FlipbookFramerate = NumberRange.new({fr})" if mode != "OneShot" else
        "-- OneShot ignores FlipbookFramerate: frames spread evenly over Lifetime",
        f"e.Lifetime = NumberRange.new({lt})",
        f"e.Size = NumberSequence.new({meta['size']})",
        f"e.Color = ColorSequence.new(Color3.fromHex(\"{meta['color']}\"))",
        f"e.LightEmission = {meta['light_emission']}",
        "e.LightInfluence = 0",
        f"e.Orientation = Enum.ParticleOrientation.{meta['orientation']}",
        "e.Speed = NumberRange.new(0.01)  -- tiny upward speed + VelocityPerpendicular = lies flat\n"
        "e.EmissionDirection = Enum.NormalId.Top" if meta["orientation"] == "VelocityPerpendicular"
        else "e.Speed = NumberRange.new(0)",
        "e.Rotation = NumberRange.new(0, 360)" if meta["effect"] in ("shockwave", "sparks", "impact", "smoke", "ring_burst", "orb", "cracks")
        else "e.Rotation = NumberRange.new(0)",
        "e.LockedToPart = true",
        "e.ZOffset = 0.5",
        f"e.Rate = {0 if mode == 'OneShot' else 1 / lt:.3g}",
        "e.Enabled = " + ("false" if mode == "OneShot" else "true"),
        f"e:SetAttribute(\"EmitCount\", {meta.get('count', 1)})  -- read by VFXKit.emit",
        "return e",
    ]
    return "\n".join(lines)


# -------------------------------------------------------------------- cli ---
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    m = sub.add_parser("make")
    m.add_argument("effect", choices=sorted(EFFECTS))
    m.add_argument("--out", required=True)
    m.add_argument("--grid", type=int, default=8, help="2, 4 or 8 (frames = grid^2)")
    m.add_argument("--size", type=int, default=1024)
    m.add_argument("--seed", type=int, default=1)
    m.add_argument("--colored", action="store_true", help="bake a fire ramp (explosion/flame)")
    m.add_argument("--gray", action="store_true", help="force white/grey output for tinting")
    m.add_argument("--color", help="bake one hex colour instead of white, e.g. #66ccff")
    m.add_argument("--preview", action="store_true", help="also write a GIF next to the sheet")

    lb = sub.add_parser("library")
    lb.add_argument("--out", required=True)
    lb.add_argument("--grid", type=int, default=8)
    lb.add_argument("--size", type=int, default=1024)
    lb.add_argument("--preview", action="store_true")

    p = sub.add_parser("pack")
    p.add_argument("frames", help="folder, glob, or name_####.png pattern")
    p.add_argument("--out", required=True)
    p.add_argument("--grid", type=int, choices=[2, 4, 8])
    p.add_argument("--size", type=int, default=1024)
    p.add_argument("--no-trim", action="store_true")

    pv = sub.add_parser("preview")
    pv.add_argument("sheet")
    pv.add_argument("--grid", type=int, default=8)
    pv.add_argument("--out", required=True, help=".gif = animation, .png = contact sheet")
    pv.add_argument("--fps", type=int, default=30)

    lu = sub.add_parser("luau")
    lu.add_argument("sheet")
    lu.add_argument("--effect", choices=sorted(PRESETS))
    lu.add_argument("--asset-id", default="0")
    lu.add_argument("--grid", type=int, choices=[2, 4, 8], help="override the sheet's grid")

    tx = sub.add_parser("texture", help="static textures: " + ", ".join(sorted(TEXTURES)))
    tx.add_argument("kind", choices=sorted(TEXTURES))
    tx.add_argument("--out", required=True)
    tx.add_argument("--seed", type=int, default=1)

    sub.add_parser("list")
    a = ap.parse_args(argv)

    if a.cmd == "list":
        for k, v in PRESETS.items():
            print(f"{k:11s} {v['mode']:8s} life {v['lifetime']:<5} size {v['size']:<3} "
                  f"LE {v['light_emission']}  {v['desc']}")
        for k, v in TEXTURE_INFO.items():
            print(f"{k:11s} texture  {v}  (rbx_vfx.py texture {k} --out {k}.png)")
        return
    if a.cmd == "texture":
        im = TEXTURES[a.kind](seed=a.seed)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        im.save(a.out)
        with open(os.path.splitext(a.out)[0] + ".json", "w") as f:
            json.dump({"file": os.path.basename(a.out), "texture": a.kind, "layout": "None", "grid": 1,
                       "frames": 1, "size": list(im.size)}, f, indent=2)
        print(f"[texture] {a.kind} -> {a.out} ({im.size[0]}x{im.size[1]})")
        return
    if a.cmd == "make":
        colored = True if a.colored else (False if a.gray else None)
        im = render_sheet(a.effect, a.grid, a.size, a.seed, colored, a.color)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        im.save(a.out)
        write_meta(a.out, a.effect, a.grid)
        print(f"[make] {a.effect} -> {a.out}")
        if a.preview:
            preview(a.out, a.grid, os.path.splitext(a.out)[0] + ".gif")
        return
    if a.cmd == "library":
        os.makedirs(a.out, exist_ok=True)
        presets = []
        for eff in EFFECTS:
            out = os.path.join(a.out, f"{eff}_{GRID_LAYOUT.get(a.grid, 'custom').lower()}.png")
            render_sheet(eff, a.grid, a.size).save(out)
            meta = write_meta(out, eff, a.grid)
            presets.append((eff, meta))
            print(f"[library] {out}")
            if a.preview:
                preview(out, a.grid, os.path.splitext(out)[0] + ".gif")
        with open(os.path.join(a.out, "VFXPresets.luau"), "w") as f:
            f.write("-- Generated by rbx_vfx.py library. Upload each PNG, paste its asset id\n")
            f.write("-- below, then: local VFXPresets = require(path); VFXPresets.build('slash')\n")
            f.write("local ids = {\n")
            for eff, _ in presets:
                f.write(f"\t{eff} = 0, -- {eff}_{GRID_LAYOUT.get(a.grid, 'custom').lower()}.png\n")
            f.write("}\n\nlocal builders = {}\n")
            for eff, meta in presets:
                body = luau_preset(eff, meta, "\" .. ids." + eff + " .. \"")
                body = body.replace(f'"rbxassetid://" .. ids.{eff} .. ""', f'"rbxassetid://" .. ids.{eff}')
                f.write(f"builders.{eff} = function()\n\t" + body.replace("\n", "\n\t") + "\nend\n\n")
            f.write("return {\n\tids = ids,\n\tbuild = function(name: string): ParticleEmitter\n"
                    "\t\treturn builders[name]()\n\tend,\n}\n")
        print(f"[library] presets -> {os.path.join(a.out, 'VFXPresets.luau')}")
        return
    if a.cmd == "pack":
        pack(a.frames, a.out, a.grid, a.size, trim=not a.no_trim)
        return
    if a.cmd == "preview":
        preview(a.sheet, a.grid, a.out, a.fps)
        return
    if a.cmd == "luau":
        mp = os.path.splitext(a.sheet)[0] + ".json"
        side = json.load(open(mp)) if os.path.exists(mp) else {}
        eff = a.effect or side.get("effect")
        if not eff:
            if not side:
                raise SystemExit("no .json next to the sheet; pass --effect (look-alike preset)")
            eff = "smoke"  # packed sheet with no effect named: neutral defaults
            print("-- tip: pass --effect <closest preset> for better settings", file=sys.stderr)
        meta = dict(PRESETS[eff], effect=eff, file=os.path.basename(a.sheet), layout="Grid8x8", grid=8)
        meta.update({k: v for k, v in side.items() if k in ("layout", "grid", "frames", "file")}
                    if side.get("packed") else side)
        if a.grid:
            meta.update(grid=a.grid, layout=GRID_LAYOUT.get(a.grid, "Custom"))
        name = os.path.splitext(os.path.basename(a.sheet))[0]
        print(luau_preset(name, meta, a.asset_id))


if __name__ == "__main__":
    main(sys.argv[1:])
