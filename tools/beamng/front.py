"""The front end as an optional part: the exported grille and lamps, or a test front with a pointed grille of
horizontal blades and round reflectors behind clear glass.

Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import math

import panels
import solid
from exterior import inside_out
from solid import circle, lathe, loft
from vectors import unit

LEAN = -0.45                                                # the front leans back: y per cm of height
SHAPE = ((0, 216.2), (15, 215.1), (30, 212.5), (36, 211.6), (45, 210.2), (55, 208.7), (68, 206.6), (72, 205.9), (76, 204.7), (79, 202.6))      # y at z = 50
UPRIGHT = 41.6                                              # below this the front stands straight
OUT = unit((0, 1, -LEAN))
BARS = ((-37.5, 202, 38), (37.5, 219.5, 60))
LAMP = ((33, 184, 39), (80, 217, 61))
GLASS, BULB = "fixtureglass_headlight_002", "fixturebulb_light_001"
DIVIDE = 68.4                                               # the indicator starts here
HALF, HIGH, SIDE_LOW, POINT = 32.6, 58.9, 46.2, 40.6        # the grille: half width, top, lower corners, point
CELLS = ((43.0, "high"), (59.9, "low"))
REFLECTOR = 7.9


def surface(x, z, n=0.0):
    x0 = abs(x)
    for (a, p), (b, q) in zip(SHAPE, SHAPE[1:]):
        if x0 <= b:
            break
    y = p + (q - p) * (x0 - a) / (b - a)
    return (x, y + LEAN * (max(z, UPRIGHT) - 50) + n * OUT[1], z + n * OUT[2])


def take(body):
    """Everything a different front replaces: ({material: ...} triangles for the standard front, the lamp glass)."""
    bars = [p for p in body.pieces if p[0] not in body.gone and len(p) in (364, 728) and body.inside(p, *BARS)]
    if len(bars) != 33:
        raise SystemExit(f"patch failed: grille bars {len(bars)}")
    rows, kept = [r for p in bars for r in p], []
    for s in (-1, 1):
        lo, hi = ((s * LAMP[0][0], *LAMP[0][1:]), (s * LAMP[1][0], *LAMP[1][1:]))
        lo, hi = (min(lo[0], hi[0]), *lo[1:]), (max(lo[0], hi[0]), *hi[1:])
        for p in body.pieces:
            if p[0] in body.gone or not body.inside(p, lo, hi):
                continue
            kept += [r for r in p if GLASS in body.rows[r][1] or BULB in body.rows[r][1]]
    glass = body.copy([r for r in kept if GLASS in body.rows[r][1]])
    tris = body.take(rows) + body.take(kept)
    # The bulbs and the bowl behind the indicators stay in either case.
    behind, ahead = panels.clip([t for t in tris if BULB in t[0]], lambda p: abs(p[0]) - DIVIDE)
    if not 250 < len(glass) < 400 or not behind:
        raise SystemExit(f"patch failed: headlamps {len(glass)}, {len(behind)}")
    return [t for t in tris if BULB not in t[0]] + ahead, behind, glass


class Looks:
    def __init__(self, glow, looks, paint):
        self.paint, self.chrome = paint, looks.chrome
        self.black = glow.plain("front_black", diffuseColor=[0.018, 0.018, 0.019, 1], roughnessFactor=0.38)
        self.edge = glow.plain("front_edge", diffuseColor=[0.36, 0.36, 0.37, 1], roughnessFactor=0.28, metallicFactor=1)
        self.house = glow.plain("front_house", diffuseColor=[0.10, 0.10, 0.105, 1], roughnessFactor=0.4)
        self.glass = glow.add("front_glass", GLASS, {"lowbeam_filament": 1, "highbeam_filament": 1}, [0.10, 0.075, 0.045],
                              opacityFactor=0.22, diffuseColor=[0.80, 0.82, 0.82, 0.22], normalMap="scharf_flutes_n.dds", normalMapStrength=0.45)
        self.mirror, self.bulb = {}, {}
        for n, values in (("low", {"lowbeam_filament": 1}), ("high", {"highbeam_filament": 1})):
            self.mirror[n] = glow.add(f"front_mirror_{n}", "chromefixture", values, [0.95, 0.70, 0.38], diffuseColor=[0.92, 0.92, 0.92, 1], roughnessFactor=0.06, metallicFactor=1)
            self.bulb[n] = glow.add(f"front_bulb_{n}", "mi_plastic_matte_white", values, [1, 0.88, 0.62], diffuseColor=[0.55, 0.56, 0.58, 1], roughnessFactor=0.1)


def line(points, step=1.6):
    out = []
    for a, b in zip(points, points[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        out += [tuple(p + (q - p) * i / n for p, q in zip(a, b)) for i in range(n)]
    return out + [tuple(points[-1])]


def low(x):
    return POINT + (SIDE_LOW - POINT) * min(1, abs(x) / HALF)


def grille(k):
    """Horizontal blades in a chrome frame that comes to a point at the bottom, body colour below it."""
    out = []
    # Blades: thin at the front, a bright edge each.
    for i in range(8):
        z = 57.2 - 1.92 * i
        reach = HALF if z > SIDE_LOW else HALF * (z - POINT) / (SIDE_LOW - POINT)
        if reach < 2:
            continue
        xs = [-reach + 2 * reach * j / 24 for j in range(25)]
        ring = lambda x: [surface(x, z - 0.17, -0.55), surface(x, z - 0.42, -3.4), surface(x, z + 0.42, -3.4), surface(x, z + 0.17, -0.55)]
        out += loft(k.black, [ring(x) for x in xs], smooth=False)
        nose = lambda x: [surface(x, z - 0.17, -0.55), surface(x, z + 0.17, -0.55), surface(x, z, -0.30)]
        out += loft(k.edge, [nose(x)[::-1] for x in xs], smooth=False)
    # Dark behind.
    for x in range(-33, 33, 3):
        out += panels.face(k.black, surface(x + 3, 39.5, -4.6), surface(x, 39.5, -4.6), surface(x, 60, -4.6), surface(x + 3, 60, -4.6))
    # Body colour below the point, and a lip that turns in behind the frame.
    xs = [-33.6 + 67.2 * i / 32 for i in range(33)]
    for a, b in zip(xs, xs[1:]):
        out += panels.face(k.paint, surface(b, 38.6, 0.0), surface(a, 38.6, 0.0), surface(a, low(a), 0.0), surface(b, low(b), 0.0))
        out += panels.face(k.paint, surface(b, low(b), 0.0), surface(a, low(a), 0.0), surface(a, low(a) + 0.3, -3.6), surface(b, low(b) + 0.3, -3.6))
    # The exported grille's frame also covered the shell's cut edges around the lamps.
    for s in (-1, 1):
        edge = [s * (33.0 + 45.6 * i / 24) for i in range(25)]
        for a, b in zip(edge, edge[1:]):
            a, b = min(a, b), max(a, b)
            for mat, z0, z1, n0, n1 in ((k.paint, 38.0, 40.6, 0.0, 0.0), (k.paint, 40.6, 40.9, 0.0, -2.0), (k.black, 58.8, 60.1, 0.05, 0.05)):
                out += panels.face(mat, surface(b, z0, n0), surface(a, z0, n0), surface(a, z1, n1), surface(b, z1, n1))
        a, b = sorted((s * 32.0, s * 35.5))
        out += panels.face(k.black, surface(b, 40.0, -0.9), surface(a, 40.0, -0.9), surface(a, 60.0, -0.9), surface(b, 60.0, -0.9))
    n = tuple(-c for c in OUT)
    frame = [(-HALF, HIGH), (HALF, HIGH), (HALF, SIDE_LOW), (0, POINT), (-HALF, SIDE_LOW), (-HALF, HIGH)]
    face = lambda x, z: surface(-x, z, 0.75)                # seen from the front, left is the car's right
    strip = solid.pen(k.chrome, line(frame), 1.15, face, OUT)
    out += solid.raised(k.chrome, strip, OUT, 1.6)
    spine = solid.pen(k.chrome, line([(0, POINT + 0.4), (0, HIGH - 0.4)]), 0.9, lambda x, z: surface(-x, z, 0.35), OUT)
    return out + solid.raised(k.chrome, spine, tuple(-c for c in n), 1.6)


def lamps(k, glass):
    """Two round reflectors on each side, in a dark housing behind the exported lamp's glass."""
    out = [(k.glass, t) for _, t in glass]
    for s in (-1, 1):
        for i, (c, beam) in enumerate(CELLS):
            x0, x1 = (34.5, 51.45) if i == 0 else (51.45, DIVIDE)
            y = surface(c, 50)[1] - 5.2
            ahead = (0, 1, 0)
            # The plate with its hole, seen from the front: x runs to the left.
            flat = lambda a, b: (-a, y, b)
            lo, hi = sorted((-s * x0, -s * x1))
            hole = circle(-s * c, 50, REFLECTOR, 40)
            out += [(k.house, [(flat(*p), ahead, (0, 0)) for p in t]) for t in solid.sheet([(lo, 40.5), (hi, 40.5), (hi, 59.5), (lo, 59.5)], [hole])]
            lip = lambda a, b: (a, surface(a, b, -0.35)[1], b)
            corner = [(lo, 40.5), (hi, 40.5), (hi, 59.5), (lo, 59.5)]
            for j, (p, q) in enumerate(zip(corner, corner[1:] + corner[:1])):
                a, b = (-p[0], p[1]), (-q[0], q[1])
                if abs(a[0]) < 52 and abs(b[0]) < 52 and abs(a[0]) > 51 and abs(b[0]) > 51:
                    continue                                # open towards the lamp beside it
                out += panels.face(k.house, (a[0], y, a[1]), (b[0], y, b[1]), lip(*b), lip(*a))
            if i == 0:                                      # the step between the two
                y2 = surface(CELLS[1][0], 50)[1] - 5.2
                quad = [(s * x1, y, 40.5), (s * x1, y, 59.5), (s * x1, y2, 59.5), (s * x1, y2, 40.5)]
                out += panels.face(k.house, *(quad if s > 0 else quad[::-1]))
            m = (s * c, y, 50)
            bowl = [(1.5, -8.0)] + [(r, -8.0 + 8.0 * (r / REFLECTOR) ** 2) for r in (2.4, 3.4, 4.4, 5.4, 6.4, 7.2, REFLECTOR)]
            out += inside_out(lathe(k.mirror[beam], m, ahead, bowl, 40))
            out += lathe(k.chrome, m, ahead, [(REFLECTOR + 0.35, 0.0), (REFLECTOR + 0.30, 0.45), (REFLECTOR + 0.05, 0.55), (REFLECTOR - 0.25, 0.30), (REFLECTOR - 0.25, -0.3)], 40)
            out += lathe(k.black, m, ahead, [(1.9, -7.9), (1.9, -7.3), (0.9, -7.2)], 20)
            out += lathe(k.bulb[beam], m, ahead, [(0.75, -7.3), (0.75, -4.6), (0.5, -4.1), (0, -3.9)], 16)
            if beam == "low":                               # the cap in front of the dipped beam
                out += lathe(k.chrome, m, ahead, [(1.0, -4.6), (1.45, -4.2), (1.45, -3.2), (1.1, -2.7), (0, -2.5)], 20)
                for a in (90, 210, 330):
                    w = (math.cos(math.radians(a)), 0, math.sin(math.radians(a)))
                    b = tuple(p + 1.4 * q for p, q in zip(m, w))
                    out += solid.hose(k.chrome, [(b[0], b[1] - 3.6, b[2]), (b[0] + 0.6 * w[0], b[1] - 5.6, b[2] + 0.6 * w[2]), (b[0] + 1.0 * w[0], b[1] - 7.4, b[2] + 1.0 * w[2])], 0.10, 5, 2)
    return out


def build(glow, looks, paint, glass):
    k = Looks(glow, looks, paint)
    return grille(k) + lamps(k, glass)
