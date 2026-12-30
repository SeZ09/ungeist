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


def build(glow, looks):
    seal = glow.plain("underseal", diffuseColor=[0.040, 0.040, 0.041, 1], roughnessFactor=0.78, normalMap="scharf_grain_n.dds", normalMapStrength=0.8)
    looks.repeat[seal] = 10
    down = (0, 0, -1)
    y0, y1, half, z = TUNNEL
    ys = [y1 + (y0 - y1) * i / 16 for i in range(17)]
    arch = [(-half, 0), (-half * 0.8, 0), (-6, 0), (-5, 0.0), (5, 0.0), (6, 0), (half * 0.8, 0), (half, 0)]
    tunnel = loft(seal, [[(x, y, z + (0.0 if abs(x) > 5.5 else -0.35 * (i % 2))) for x, _ in arch] for i, y in enumerate(ys)], closed=False, smooth=False)
    out = facing(tunnel, down)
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
