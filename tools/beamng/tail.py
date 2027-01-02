"""Spoilers that run from one rear wing to the other, and tail pipes with rolled edges.

Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import math

import numpy as np

import solid
from skins import GROUP
from solid import loft, outward

# The line along which the boot and the rear wings drop away, seen from above.
XS, YS = (0, 20, 40, 55, 62, 68, 74, 78, 82), tuple(range(-195, -236, -5))
# The height of the sheet metal there, measured from above: one row for every y, one column for every x.
TOP = ((84.0, 83.7, 83.3, 82.9, 82.5, 81.9, 81.3, 80.5, 79.7), (83.9, 83.5, 83.2, 82.8, 82.3, 81.8, 81.1, 80.5, 79.5), (83.4, 83.1, 82.7, 82.3, 81.9, 81.4, 80.7, 79.9, 79.1),
       (82.7, 82.4, 82.0, 81.6, 81.2, 80.7, 79.9, 79.2, 78.5), (82.1, 81.7, 81.3, 80.7, 80.4, 79.7, 79.1, 78.5, 77.6), (81.1, 80.8, 80.1, 79.7, 79.3, 78.7, 77.9, 77.4, 76.3),
       (79.5, 79.1, 78.6, 78.1, 77.4, 76.7, 75.9, 75.2, 73.2), (78.1, 77.6, 77.1, 76.5, 76.0, 75.0, 72.1, 67.3, 59.0), (76.4, 74.7, 71.6, 67.2, 64.9, 62.0, 59.0, 56.0, 52.0))
EDGE = ((0, -239.6), (20, -239.5), (40, -239.1), (55, -238.3), (62, -237.9), (68, -237.3), (74, -235.0), (78.5, -227.5))


def ease(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def edge(x):
    return float(np.interp(abs(x), [p[0] for p in EDGE], [p[1] for p in EDGE]))


def top(x, y):
    """The sheet metal's height."""
    rows = [float(np.interp(abs(x), XS, r)) for r in TOP]
    return float(np.interp(-y, [-v for v in YS], rows))


def closed(mat, rings):
    return outward(loft(mat, rings) + solid.disc(mat, rings[-1]) + solid.disc(mat, rings[0][::-1]))


def lip(mat, sheets, high, deep, over=3.0, wide=74.6, seam=None):
    """A spoiler lip over the whole tail, in three pieces: the lid carries the middle one. {group: triangles}"""
    lid = max(abs(p[0]) for _, t in sheets.sheets["scharf_boot"] for p, _, _ in t if p[1] < -200)

    cut = seam or min(lid + 0.2, 62.8)
    xs = sorted({*np.linspace(-wide, wide, 61), *(s * (cut + d) for s in (-1, 1) for d in (-0.17, 0.17))})
    rings = {}
    for x in xs:
        f = ease((1 - abs(x) / wide) / 0.24)                 # it grows out of the wings
        h, d, o = 0.15 + (high - 0.15) * f, deep * (0.5 + 0.5 * f), over * f
        e = edge(x)
        back = float(np.interp(abs(x), (56, 74), (-230, -225)))
        level = {"a": top(x, e + d), "b": top(x, e + d * 0.6), "c": top(x, max(e + d * 0.3, -228)), "e": top(x, max(e + 2, back)) - 0.6, "low": top(x, back - 1)}
        sink = 0.5 * (1 - f)
        rings[x] = [(x, y, z - sink) for y, z in (
            (e + d, level["a"] - 0.5), (e + d, level["a"] - 0.02 + 0.06 * f), (e + d * 0.8, (level["a"] + level["b"]) / 2 + 0.07 * h), (e + d * 0.6, level["b"] + 0.20 * h), (e + d * 0.42, (level["b"] + level["c"]) / 2 + 0.37 * h),
            (e + d * 0.24, level["c"] + 0.58 * h), (e + d * 0.10 - o * 0.3, level["e"] + 0.82 * h), (e - o + 0.5, level["e"] + h), (e - o, level["e"] + h - 0.12), (e - o - 0.12, level["e"] + h - 0.5),
            (e - o + 0.1, level["e"] + h - 1.1), (e - o * 0.45, level["e"] + h * 0.45 - 1.0), (e - 0.25, level["low"] - 2.0), (e + 2.2, level["low"] - 1.8))]
    pick = lambda want: [rings[x] for x in xs if want(x)]
    return {"scharf_boot": closed(mat, pick(lambda x: abs(x) < cut)), "CarBody": closed(mat, pick(lambda x: x > cut)) + closed(mat, pick(lambda x: x < -cut))}


def wing(mat, foot):
    """A wing as wide as the car. Its stands come down onto the rear wings; all of it swings up with the lid."""
    half = [(80.0, 62.5, -216), (80.8, 71.5, -219), (80.4, 80.5, -223), (78.2, 89.5, -227), (72.5, 94.6, -229.4), (62, 96.0, -230.5), (40, 96.8, -231), (20, 97.1, -231.2), (0, 97.2, -231.3)]
    path = solid.curve(half + [(-x, z, y) for x, z, y in half[-2::-1]], 5)
    rings = []
    for i, (x, z, y) in enumerate(path):
        a, b = path[max(0, i - 1)], path[min(len(path) - 1, i + 1)]
        d = np.array([b[0] - a[0], b[1] - a[1]])
        n = np.array([d[1], -d[0]]) / np.linalg.norm(d)
        n = n if (n[1] > 0.02 or abs(n[1]) <= 0.02 and n[0] * x > 0) else -n
        stand = ease((90 - z) / 20)
        chord = 20 + 7 * stand
        ring = []
        for k in range(22):
            t = 2 * math.pi * k / 22
            c = 0.5 * (1 - math.cos(t))
            thick = 0.11 * chord * (2.969 * math.sqrt(c) - 1.26 * c - 3.516 * c * c + 2.843 * c ** 3 - 1.015 * c ** 4) * (1 if t < math.pi else -1)
            out = n * thick
            ring.append((float(x + out[0]), y + chord * 0.5 - chord * c, float(z + out[1] + 0.20 * chord * c * c * abs(n[1]))))
        rings.append(ring)
    body = closed(mat, rings)
    for r in (rings[0], rings[-1]):                         # a rubber sole
        c = [sum(v) / len(r) for v in zip(*r)]
        sole = [[(c[0] + (q[0] - c[0]) * k, c[1] + (q[1] - c[1]) * (1 + (k - 1) * 0.3), q[2] + z) for q in r] for k, z in ((1.25, 0.5), (1.3, -1.2))]
        body += closed(foot, sole)
    return body


# ---------------------------------------------------------------- exhausts

PIPE = (-58.5, -222.5, 6.2)                                 # where the exported pipe ends


def tip(mat, dark, x, z, y, r, long=20.0, lip_=0.45, wide=1.0, high=1.0, slant=0.0, sides=32):
    """One tail pipe. slant: how much further the lower edge reaches, as a share of the radius."""
    def ring(back, radius):
        k = ease((back - 6) / (long - 6)) * slant
        return [(x + wide * radius * math.cos(a), y - back - k * high * radius * math.sin(a), z + high * radius * math.sin(a)) for a in (2 * math.pi * i / sides for i in range(sides))]
    roll = [(long - lip_ + lip_ * math.sin(t), r + lip_ * (0.25 - 0.55 * (1 - math.cos(t)))) for t in (math.pi * i / 8 for i in range(1, 8))]
    skin = [(0, r * 0.72), (1.2, r * 0.74), (3.0, r * 0.80), (5.2, r), (long - 2.2, r), (long - lip_, r + lip_ * 0.25), *roll, (long - lip_ * 1.3, r - lip_ * 0.9)]
    bore = [(long - lip_ * 1.3, r - lip_ * 0.9), (long - 6, r * 0.88), (5, r * 0.86), (5, 0.01)]
    return loft(mat, [ring(*p) for p in skin]) + loft(dark, [ring(*p) for p in bore])


def silencer(steel, x0, x1, z=6.4, y0=-176.0, y1=-212.0, high=5.4):
    """A rear box of oval section, with the folded seams at its ends."""
    def ring(y, k):
        r = high * k
        return [(px, y, pz) for px, pz in solid.rounded(x0 + high - r, z - r, x1 - high + r, z + r, r * 0.98, 7)]
    line = [(y0, 0.45), (y0 - 0.6, 0.80), (y0 - 1.4, 0.94), (y0 - 1.5, 1.03), (y0 - 2.0, 1.03), (y0 - 2.1, 0.97), (y1 + 2.1, 0.97), (y1 + 2.0, 1.03), (y1 + 1.5, 1.03), (y1 + 1.4, 0.94), (y1 + 0.6, 0.80), (y1, 0.45)]
    return closed(steel, [ring(*p) for p in line])


def pipes(looks, kind):
    x, y, z = PIPE
    bright, dark, steel = looks.chrome, looks.dark, looks.satin
    link = lambda xs, r=2.3: [t for a in xs for t in solid.hose(steel, [(a, -196, z + 2.0), (a, -208, z + 0.8), (a, y - 1.5, z)], r, 14, 4)]
    if kind == "single":
        return tip(bright, dark, x, z, y, 2.9) + link([x])
    if kind == "twin":
        return sum((tip(bright, dark, x + d, z, y, 3.0) for d in (-4.0, 4.0)), []) + link([x - 4, x + 4])
    if kind == "oval":
        return sum((tip(bright, dark, x + d, z, y, 3.2, wide=1.30, high=0.92, slant=-0.55) for d in (-5.0, 5.0)), []) + link([x - 5, x + 5])
    if kind == "fat":
        return tip(looks.satin, dark, x, z, y + 2, 4.6, 24, 0.6) + link([x], 3.2)
    return sum((tip(bright, dark, s * x, z, y, 3.6) + link([s * x], 2.6) for s in (-1, 1)), [])     # one on each side


PIPES = {"single": ("Single Pipe", 60), "twin": ("Two Round Pipes", 260), "oval": ("Two Oval Pipes, Slanted", 420), "fat": ("One Fat Pipe", 340), "sides": ("One Pipe on Each Side", 480)}


def parts(kit, looks):
    """[(slot, key, title, value, [(mesh, group)], jbeam text)], meshes"""
    table, mesh = [], {}
    for key, (title, value) in PIPES.items():
        mesh[f"{kit.uid}_pipes_{key}"] = pipes(looks, key)
        table.append(("scharf_pipes", key, title, value, [(f"pipes_{key}", GROUP)], ""))
    return table, mesh
