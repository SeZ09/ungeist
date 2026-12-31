"""What the export left open under the floor: the tunnel, the step under the rear bench and the panel behind the boot floor.
Also the spare wheel well, swages in the floor, and the lines that run to the rear axle.

Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import math

import solid
from solid import hose, lathe, loft
from vectors import dot

TUNNEL = (-99.0, 66.0, 14.6, 20.15)                         # from, to, half the width, height: under the console, over the propeller shaft
WELL = (8.0, -174.0, 25.0)                                  # middle and radius
FLOOR = [(66, 5.0), (0, 5.0), (-45, 5.6), (-75, 6.4), (-92, 9.0)]


def floor(y):
    for (a, za), (b, zb) in zip(FLOOR, FLOOR[1:]):
        if a >= y >= b:
            return za + (zb - za) * (a - y) / (a - b)
    return FLOOR[0][1] if y > 0 else FLOOR[-1][1]


def facing(tris, way):
    """Turn a sheet over if it looks the wrong way."""
    s = sum(dot(t[0][1], way) for _, t in tris)
    return tris if s > 0 else [(m, [(p, tuple(-c for c in n), uv) for p, n, uv in t[::-1]]) for m, t in tris]


def sheet(mat, line, xs, way):
    """line: (y, z) from front to back, pulled across the car"""
    rings = [[(x, y, z) for x in xs] for y, z in line]
    return facing(loft(mat, rings, closed=False, smooth=False), way)


def swage(mat, x, y0, y1, height, wide=2.6, deep=0.8, steps=14):
    """A pressed rib, running out at both ends."""
    rings = []
    for i in range(steps + 1):
        t = i / steps
        y, d = y0 + (y1 - y0) * t, deep * min(1, 12 * t, 12 * (1 - t))
        rings.append([(x + u * wide, y, height(y) + 0.25 - (d + 0.25) * h) for u, h in ((-1, 0), (-0.55, 1), (0, 1.05), (0.55, 1), (1, 0))])
    return facing(loft(mat, rings, closed=False), (0, 0, -1))


TRAY = [(213.0, 4.6), (209.5, 4.4), (190.0, 5.2), (150.0, 5.6), (112.0, 5.8), (106.0, 7.0), (104.8, 8.2)]


def tray(mat, looks):
    """The splash tray under the engine: a thin panel with ribs, a stiff edge and air slots under the sump."""
    height = lambda y: next(za + (zb - za) * (a - y) / (a - b) for (a, za), (b, zb) in zip(TRAY, TRAY[1:]) if a >= y >= b)
    line = lambda up: [(y, z + up) for y, z in TRAY]
    wide = [-33.5, -20, 0, 20, 33.5]
    out = sheet(mat, line(0), wide, (0, 0, -1)) + sheet(mat, line(0.35), wide, (0, 0, 1))
    for s in (-1, 1):
        out += facing(loft(mat, [[(s * 33.5, y, z), (s * 33.8, y, z + 1.6), (s * 33.5, y, z + 1.7), (s * 33.2, y, z + 0.35)] for y, z in TRAY], closed=False, smooth=False), (s, 0, 0))
        for x in (13, 26):
            out += swage(mat, s * x, 204, 114, height, 1.6, 0.7)
        for y in (200, 160, 118):
            out += solid.disc(looks.zinc, [(s * 31 + 0.8 * a, y + 0.8 * b, height(y) - 0.12) for a, b in solid.circle(0, 0, 1, 10)][::-1])
    for i in range(6):                                      # each slot has a lid that faces backwards
        y = 172 - 6.5 * i
        z = height(y)
        out += facing(solid.flat(looks.gap, [(-7.5, y, z - 0.04), (7.5, y, z - 0.04), (7.5, y - 2.6, z - 0.04), (-7.5, y - 2.6, z - 0.04)], (0, 0, -1)), (0, 0, -1))
        out += sheet(mat, [(y + 0.4, z - 0.02), (y - 0.8, z - 0.9), (y - 2.2, z - 1.1)], [-8, 0, 8], (0, 0, -1))
    return out


def build(glow, looks):
    seal = glow.plain("underseal", diffuseColor=[0.040, 0.040, 0.041, 1], roughnessFactor=0.78, normalMap="scharf_grain_n.dds", normalMapStrength=0.8)
    looks.repeat[seal] = 10
    down = (0, 0, -1)
    y0, y1, half, z = TUNNEL
    ys = [y1 + (y0 - y1) * i / 16 for i in range(17)]
    arch = [(-half, 0), (-half * 0.8, 0), (-6, 0), (-5, 0.0), (5, 0.0), (6, 0), (half * 0.8, 0), (half, 0)]
    out = tray(looks.vinyl, looks)
    tunnel = loft(seal, [[(x, y, z + (0.0 if abs(x) > 5.5 else -0.35 * (i % 2))) for x, _ in arch] for i, y in enumerate(ys)], closed=False, smooth=False)
    out += facing(tunnel, down)
    # The step up under the rear bench, and the rear panel.
    out += sheet(seal, [(-91.5, 8.4), (-98.5, 20.6), (-104.8, 20.9)], [-56, -30, 0, 30, 56], down)
    out += sheet(seal, [(-104.6, 20.9), (-105.2, 32)], [-56, -30, 0, 30, 56], (0, 1, -0.05))
    out += sheet(seal, [(-198.0, 19.4), (-200.5, 19.0), (-206.0, 8.4)], [-46.5, -20, 0, 20, 46.5], (0, 0.6, -1))
    for s in (-1, 1):
        out += sheet(seal, [(-162, 41.5), (-178, 37), (-201, 33.5)], sorted((s * 45.5, s * 58)), down)
        out += sheet(seal, [(-200.6, 34), (-205.8, 8.2)], sorted((s * 45.5, s * 58)), (0, 1, -0.2))
    x, y, r = WELL
    out += lathe(seal, (x, y, 20.7), down, [(r + 1.2, -0.4), (r + 0.2, 0.3), (r - 0.6, 1.4), (r - 2.0, 5.8), (r - 3.6, 7.0), (14.5, 7.1), (13.6, 6.4), (7.0, 6.4), (6.2, 7.0), (0, 7.0)], 48)
    for x in (25, 33, 41):
        for s in (-1, 1):
            out += swage(seal, s * x, 46, -78, floor)
    boot = lambda y: 20.7 - 0.5 * (-150 - y) / 45
    for x in (-26, 38):
        out += swage(seal, x, -158, -194, boot, 1.8, 0.6)
    # Brake line, handbrake cable and fuel lines, held by clips.
    for x, thick, mat in ((-20.8, 0.26, looks.zinc), (-22.0, 0.42, looks.satin), (20.8, 0.38, looks.zinc), (22.0, 0.30, looks.zinc)):
        s = 1 if x > 0 else -1
        run = [(x, y, floor(y) - thick - 0.15) for y in (58, 40, 20, 0, -20, -45, -60, -75, -84)]
        run += [(x + s * 0.5, -92.5, 10.2), (x + s * 1.5, -98, 18.6), (x + s * 2.5, -103, 20.2), (x + s * 3.5, -106.5, 24.0), (x + s * 5, -110, 29.6), (x + s * 9, -118, 30.4)]
        out += hose(mat, run, thick, 6, 2)
    for y in (50, 22, -6, -34, -62):
        for s in (-1, 1):
            z = floor(y)
            out += solid.case(looks.satin, (min(s * 19.6, s * 23.2), y - 0.7, z - 1.15), (max(s * 19.6, s * 23.2), y + 0.7, z + 0.2), 0.3, 0.2, 2)
    # Fuel filter, where the lines go up.
    out += lathe(looks.zinc, (33, -112, 27.5), (0, -1, 0), [(0, -0.4), (1.0, -0.4), (1.0, 0), (2.7, 0.4), (2.8, 0.9), (2.8, 10.6), (2.7, 11.1), (1.0, 11.5), (1.0, 12), (0, 12)], 24)
    return out + hose(looks.vinyl, [(31.0, -118, 30.4), (32.5, -114, 29), (33, -111.6, 27.5)], 0.45, 8, 4)
