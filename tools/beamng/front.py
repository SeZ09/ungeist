"""The front end: a pointed chrome grille that stands forward like the bow of a ship between twin round lamps. The exported
front with its square mesh and an earlier trial with a wider, flat grille are optional parts.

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
    rows, kept, frame = [r for p in bars for r in p], [], []
    for s in (-1, 1):
        lo, hi = ((s * LAMP[0][0], *LAMP[0][1:]), (s * LAMP[1][0], *LAMP[1][1:]))
        lo, hi = (min(lo[0], hi[0]), *lo[1:]), (max(lo[0], hi[0]), *hi[1:])
        for p in body.pieces:
            if p[0] in body.gone or not body.inside(p, lo, hi):
                continue
            if any(GLASS in body.rows[r][1] for r in p):
                frame += [r for r in p if "mi_plastic_matte_black" in body.rows[r][1]]
            kept += [r for r in p if GLASS in body.rows[r][1] or BULB in body.rows[r][1]]
    glass = body.copy([r for r in kept if GLASS in body.rows[r][1]])
    tris = body.take(rows) + body.take(kept)
    frame, post = panels.clip(body.take(frame), lambda p: abs(p[0]) - 38.5)       # the inner upright stands where the new lamps are
    # The bulbs and the bowl behind the indicators stay in either case.
    behind, ahead = panels.clip([t for t in tris if BULB in t[0]], lambda p: abs(p[0]) - DIVIDE)
    if not 250 < len(glass) < 400 or not behind or len(post) < 100:
        raise SystemExit(f"patch failed: headlamps {len(glass)}, {len(behind)}, {len(post)}")
    return [t for t in tris if BULB not in t[0]] + ahead + post, behind + frame, glass, post


class Looks:
    def __init__(self, glow, looks, paint):
        self.paint, self.chrome = paint, looks.chrome
        self.black = glow.plain("front_black", diffuseColor=[0.018, 0.018, 0.019, 1], roughnessFactor=0.38)
        self.edge = glow.plain("front_edge", diffuseColor=[0.36, 0.36, 0.37, 1], roughnessFactor=0.28, metallicFactor=1)
        self.house = glow.plain("front_house", diffuseColor=[0.045, 0.045, 0.048, 1], roughnessFactor=0.4)
        self.glass = glow.add("front_glass", GLASS, {"lowbeam_filament": 1, "highbeam_filament": 1}, [0.10, 0.075, 0.045],
                              opacityFactor=0.22, diffuseColor=[0.80, 0.82, 0.82, 0.22], normalMap="scharf_flutes_n.dds", normalMapStrength=0.45)
        self.mirror, self.bulb, self.projector = {}, {}, None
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


# The bow: half width, top, lower corners, point, how far it stands out in the middle.
BOW, TOP, CORNER, KEEL, OUTWARD = 25.6, 58.8, 43.2, 40.6, 4.2
TWIN = ((37.4, "high"), (57.5, "low"))


def bow(x, z, n=0.0):
    """The front's surface, drawn forward to an edge in the middle."""
    p = surface(x, z, n)
    return (p[0], p[1] + OUTWARD * max(0.0, 1 - abs(x) / BOW), p[2])


def beading(mat, path, section, place, soft=1.0, closed=True):
    """A bar of one section along a line of (x, z) points with rounded corners. section: (inwards, outwards) once round."""
    rows, n = [], len(path)
    for i, p in enumerate(path):
        a, b = (path[i - 1], path[(i + 1) % n]) if closed or 0 < i < n - 1 else (path[max(0, i - 1)], path[min(n - 1, i + 1)])
        da, db = (unit((p[0] - a[0], p[1] - a[1], 0)) if p != a else None), (unit((b[0] - p[0], b[1] - p[1], 0)) if p != b else None)
        da, db = da or db, db or da
        cut = min(soft, 0.45 * math.dist(p, a) if p != a else 9, 0.45 * math.dist(p, b) if p != b else 9)
        turn = math.degrees(math.acos(max(-1, min(1, da[0] * db[0] + da[1] * db[1]))))
        for k in range(5 if turn > 4 else 1):
            f = k / 4 if turn > 4 else 0.5
            q = [(1 - f) ** 2 * (p[c] - cut * da[c]) + 2 * f * (1 - f) * p[c] + f * f * (p[c] + cut * db[c]) for c in (0, 1)] if turn > 4 else p
            way = unit((da[0] * (1 - f) + db[0] * f, da[1] * (1 - f) + db[1] * f, 0))
            rows.append([place(q[0] - way[1] * u, q[1] + way[0] * u, v) for u, v in section])
    if closed:
        rows.append(rows[0])
    return loft(mat, rows)


def upright(tris, middle):
    """Turned so that its outside is outside. middle: the point on the bar's axis beside a point of the bar."""
    out = sum(sum(a * (b - c) for a, b, c in zip(n, p, middle(p))) for _, t in tris for p, n, _ in t)
    return tris if out > 0 else inside_out(tris)


def standing(k):
    """The new grille: a chrome shell, a keel down the middle and slim blades that run back from it on both sides."""
    out = []
    low = lambda x: KEEL + (CORNER - KEEL) * min(1, abs(x) / BOW)
    for i in range(8):
        z = 56.9 - 1.95 * i
        reach = BOW if z - 0.6 > CORNER else BOW * (z - 0.6 - KEEL) / (CORNER - KEEL)
        if reach < 5:
            break
        for s in (-1, 1):
            xs = [s * (0.4 + (reach - 0.6) * j / 10) for j in range(11)]
            if s < 0:
                xs = xs[::-1]
            out += loft(k.black, [[bow(x, z - 0.30, -0.9), bow(x, z - 0.55, -4.2), bow(x, z + 0.55, -4.2), bow(x, z + 0.30, -0.9)] for x in xs], smooth=False)
            out += loft(k.edge, [[bow(x, z + 0.30, -0.9), bow(x, z + 0.24, -0.62), bow(x, z, -0.5), bow(x, z - 0.24, -0.62), bow(x, z - 0.30, -0.9)] for x in xs])
    for j in range(-13, 13):
        a, b = 2 * j, 2 * j + 2
        out += panels.face(k.black, bow(b, 39.5, -5.0), bow(a, 39.5, -5.0), bow(a, 60, -5.0), bow(b, 60, -5.0))
    # Body colour below the grille and the lamps.
    xs = [-27 + 54 * i / 36 for i in range(37)]
    for a, b in zip(xs, xs[1:]):
        out += panels.face(k.paint, surface(b, 38.4, 0.0), surface(a, 38.4, 0.0), bow(a, low(a), 0.0), bow(b, low(b), 0.0))
    for s in (-1, 1):
        edge = [s * (26.4 + 52.2 * i / 28) for i in range(29)]
        for a, b in zip(edge, edge[1:]):
            a, b = min(a, b), max(a, b)
            for mat, z0, z1, n0, n1 in ((k.paint, 38.0, 40.4, 0.0, 0.0), (k.paint, 40.4, 40.8, 0.0, -2.0), (k.black, 58.8, 60.1, 0.05, 0.05)):
                out += panels.face(mat, surface(b, z0, n0), surface(a, z0, n0), surface(a, z1, n1), surface(b, z1, n1))
        a, b = sorted((s * 25.0, s * 28.2))
        out += panels.face(k.black, surface(b, 40.0, -1.2), surface(a, 40.0, -1.2), surface(a, 60.0, -1.2), surface(b, 60.0, -1.2))
        # A thin bright line under the lamps carries on from the shell.
        rod = [(0.36 * math.cos(math.radians(22.5 * j)), 0.36 * math.sin(math.radians(22.5 * j))) for j in range(16)]
        rings = [[surface(x, 40.75 + u, 0.18 + v) for u, v in rod] for x in (sorted(edge[1:-1], key=abs))]
        out += upright(loft(k.chrome, rings), lambda p: surface(p[0], 40.75, 0.18))
    walk = [(-BOW, TOP), (0, TOP), (BOW, TOP), (BOW, CORNER), (0, KEEL), (-BOW, CORNER)]
    dense = []
    for a, b in zip(walk, walk[1:] + walk[:1]):
        n = max(2, math.ceil(math.dist(a, b) / 3))
        dense += [tuple(p + (q - p) * i / n for p, q in zip(a, b)) for i in range(n)]
    shell = [(-1.0, -4.0), (-1.0, 0.35), (-0.85, 0.85), (-0.45, 1.20), (0.15, 1.28), (0.70, 1.02), (1.02, 0.50), (1.10, -0.2), (1.10, -4.0)]
    ring = beading(k.chrome, dense, shell, bow)
    out += ring if sum(n[1] for _, t in ring for _, n, _ in t) > 0 else inside_out(ring)
    rows = []
    for i in range(9):
        z = KEEL + 0.6 + (TOP - 0.8 - KEEL) * i / 8
        y = lambda x, n: (x, bow(0, z, n)[1], bow(0, z, n)[2])
        rows.append([y(-0.85, -3.0), y(-0.80, 0.2), y(-0.45, 0.85), y(0.0, 1.10), y(0.45, 0.85), y(0.80, 0.2), y(0.85, -3.0)])
    spine = loft(k.chrome, rows)
    return out + (spine if sum(n[1] for _, t in spine for _, n, _ in t) > 0 else inside_out(spine))


def cover(k):
    """Clear glass over both lamps, flush with the shell, with fine flutes."""
    out = []
    for s in (-1, 1):
        xs = [26.4 + (DIVIDE - 26.4) * i / 24 for i in range(25)]
        for a, b in zip(xs, xs[1:]):
            q = [(s * a, 41.0), (s * a, 59.0), (s * b, 59.0), (s * b, 41.0)]
            for f in (panels.face(k.glass, *[surface(*c, -0.12) for c in (q if s > 0 else q[::-1])]),):
                out += [(m, [(p, n, (p[0] / 12, p[2] / 12)) for p, n, _ in t]) for m, t in f]
    return out


def lamps(k, glass, cells=CELLS, edges=(34.5, 51.45, DIVIDE), radius=REFLECTOR):
    """Two round reflectors on each side, in a dark housing behind the exported lamp's glass."""
    out = list(glass)
    for s in (-1, 1):
        for i, (c, beam) in enumerate(cells):
            x0, x1 = edges[i:i + 2]
            y = surface(c, 50)[1] - 5.2
            ahead = (0, 1, 0)
            # The plate with its hole, seen from the front: x runs to the left.
            flat = lambda a, b: (-a, y, b)
            lo, hi = sorted((-s * x0, -s * x1))
            hole = circle(-s * c, 50, radius, 40)
            out += [(k.house, [(flat(*p), ahead, (0, 0)) for p in t]) for t in solid.sheet([(lo, 40.5), (hi, 40.5), (hi, 59.5), (lo, 59.5)], [hole])]
            lip = lambda a, b: (a, surface(a, b, -0.35)[1], b)
            corner = [(lo, 40.5), (hi, 40.5), (hi, 59.5), (lo, 59.5)]
            for j, (p, q) in enumerate(zip(corner, corner[1:] + corner[:1])):
                a, b = (-p[0], p[1]), (-q[0], q[1])
                if max(abs(abs(a[0]) - edges[1]), abs(abs(b[0]) - edges[1])) < 0.5:
                    continue                                # open towards the lamp beside it
                out += panels.face(k.house, (a[0], y, a[1]), (b[0], y, b[1]), lip(*b), lip(*a))
            if i == 0:                                      # the step between the two
                y2 = surface(cells[1][0], 50)[1] - 5.2
                quad = [(s * x1, y, 40.5), (s * x1, y, 59.5), (s * x1, y2, 59.5), (s * x1, y2, 40.5)]
                out += panels.face(k.house, *(quad if s > 0 else quad[::-1]))
            m = (s * c, y, 50)
            bowl = [(1.5, -8.0)] + [(r, -8.0 + 8.0 * (r / radius) ** 2) for r in (0.3 * radius, 0.43 * radius, 0.56 * radius, 0.69 * radius, 0.81 * radius, 0.91 * radius, radius)]
            if beam == "low" and k.projector:
                out += k.projector(k, m, beam, radius)
                continue
            out += inside_out(lathe(k.mirror[beam], m, ahead, bowl, 40))
            out += lathe(k.chrome, m, ahead, [(radius + 0.35, 0.0), (radius + 0.30, 0.45), (radius + 0.05, 0.55), (radius - 0.25, 0.30), (radius - 0.25, -0.3)], 40)
            out += lathe(k.black, m, ahead, [(1.9, -7.9), (1.9, -7.3), (0.9, -7.2)], 20)
            out += lathe(k.bulb[beam], m, ahead, [(0.75, -7.3), (0.75, -4.6), (0.5, -4.1), (0, -3.9)], 16)
            if beam == "low":                               # the cap in front of the dipped beam
                out += lathe(k.chrome, m, ahead, [(1.0, -4.6), (1.45, -4.2), (1.45, -3.2), (1.1, -2.7), (0, -2.5)], 20)
                for a in (90, 210, 330):
                    w = (math.cos(math.radians(a)), 0, math.sin(math.radians(a)))
                    b = tuple(p + 1.4 * q for p, q in zip(m, w))
                    out += solid.hose(k.chrome, [(b[0], b[1] - 3.6, b[2]), (b[0] + 0.6 * w[0], b[1] - 5.6, b[2] + 0.6 * w[2]), (b[0] + 1.0 * w[0], b[1] - 7.4, b[2] + 1.0 * w[2])], 0.10, 5, 2)
    return out


def build(glow, looks, paint, glass, post):
    """The new front and the earlier trial."""
    k = Looks(glow, looks, paint)
    return standing(k) + lamps(k, cover(k), TWIN, (26.9, 47.45, DIVIDE), 8.3), grille(k) + lamps(k, [(k.glass, t) for _, t in glass]) + post
