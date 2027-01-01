"""The front end: a pointed chrome grille that stands forward like the bow of a ship between twin round lamps. The exported
front with its square mesh is an optional part, and so is a study of another face: upright blades between wide lamps.

Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import math

import panels
import solid
from exterior import inside_out
from solid import circle, lathe, loft, rounded
from vectors import unit

LEAN = -0.45                                                # the front leans back: y per cm of height
SHAPE = ((0, 216.2), (15, 215.1), (30, 212.5), (36, 211.6), (45, 210.2), (55, 208.7), (68, 206.6), (72, 205.9), (76, 204.7), (79, 202.6))      # y at z = 50
UPRIGHT = 41.6                                              # below this the front stands straight
OUT = unit((0, 1, -LEAN))
BARS = ((-37.5, 202, 38), (37.5, 219.5, 60))
LAMP = ((33, 184, 39), (80, 217, 61))
GLASS, BULB = "fixtureglass_headlight_002", "fixturebulb_light_001"
DIVIDE = 68.4                                               # the indicator starts here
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
        self.house = glow.plain("front_house", diffuseColor=[0.030, 0.030, 0.032, 1], roughnessFactor=0.62)
        self.glass = glow.add("front_glass", GLASS, {"lowbeam_filament": 1, "highbeam_filament": 1}, [0.10, 0.075, 0.045],
                              opacityFactor=0.10, diffuseColor=[0.80, 0.82, 0.82, 0.10], roughnessFactor=0.03)
        self.ribbed = glow.add("front_ribbed", GLASS, {"lowbeam_filament": 1, "highbeam_filament": 1}, [0.14, 0.105, 0.065],
                               opacityFactor=0.26, diffuseColor=[0.74, 0.77, 0.77, 0.26], roughnessFactor=0.04, normalMap="scharf_flutes_n.dds", normalMapStrength=0.8)
        self.mirror, self.bulb, self.projector = {}, {}, None
        for n, values in (("low", {"lowbeam_filament": 1}), ("high", {"highbeam_filament": 1})):
            self.mirror[n] = glow.add(f"front_mirror_{n}", "chromefixture", values, [0.95, 0.70, 0.38], diffuseColor=[0.78, 0.78, 0.79, 1], roughnessFactor=0.16, metallicFactor=1)
            self.bulb[n] = glow.add(f"front_bulb_{n}", "mi_plastic_matte_white", values, [1, 0.88, 0.62], diffuseColor=[0.55, 0.56, 0.58, 1], roughnessFactor=0.1)


def line(points, step=1.6):
    out = []
    for a, b in zip(points, points[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        out += [tuple(p + (q - p) * i / n for p, q in zip(a, b)) for i in range(n)]
    return out + [tuple(points[-1])]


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
    # Black from the bumper up to the shell.
    xs = [-27.4 + 54.8 * i / 36 for i in range(37)]
    for a, b in zip(xs, xs[1:]):
        out += panels.face(k.black, surface(b, 37.6, -0.5), surface(a, 37.6, -0.5), bow(a, low(a) + 0.6, -0.6), bow(b, low(b) + 0.6, -0.6))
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
    """Clear smooth glass over both lamps, flush with the shell."""
    out = []
    for s in (-1, 1):
        xs = [26.4 + (DIVIDE - 26.4) * i / 24 for i in range(25)]
        for a, b in zip(xs, xs[1:]):
            q = [(s * a, 40.4), (s * a, 59.6), (s * b, 59.6), (s * b, 40.4)]
            out += panels.face(k.glass, *[surface(*c, -0.12) for c in (q if s > 0 else q[::-1])])
    return out


def facing(tris, way):
    """Turned so that the faces look along `way` (or, if it is a point's function, towards it)."""
    look = way if callable(way) else lambda p: way
    return tris if sum(sum(a * b for a, b in zip(n, look(p))) for _, t in tris for p, n, _ in t) > 0 else inside_out(tris)


def lamps(k, glass, cells=CELLS, edges=(34.5, 51.45, DIVIDE), radius=REFLECTOR):
    """Two round reflectors on each side in one dark tub, with a plain black surround that closes the gaps to the sheet metal."""
    out = list(glass)
    for s in (-1, 1):
        x0, x1, z0, z1 = edges[0], max(edges[2] - 0.75, cells[1][0] + radius + 0.3), 40.3, 59.8
        back = lambda x: surface(x, 50)[1] - 5.2
        flat = lambda a, b: (-a, back(a), b)                # seen from the front, x runs to the left
        lo, hi = sorted((-s * x0, -s * x1))
        frame = rounded(lo, z0, hi, z1, 1.1, 5)
        out += facing([(k.house, [(flat(*p), (0, 1, 0), (0, 0)) for p in t]) for t in solid.sheet(frame, [circle(-s * c, 50, radius, 40) for c, _ in cells])], (0, 1, 0))
        middle = (s * (x0 + x1) / 2, 208, 50)
        wall = loft(k.house, [[surface(-a, b, -0.35) for a, b in frame], [flat(a, b) for a, b in frame]])
        out += facing(wall, lambda p: tuple(m - q for m, q in zip(middle, p)))
        lip = beading(k.black, [(s * x0, z1), (s * x1, z1), (s * x1, z0), (s * x0, z0)], [(0.55, -1.2), (0.55, 0.02), (0.40, 0.16), (-0.55, 0.16), (-0.70, 0.02), (-0.70, -1.2)] if s > 0 else
                      [(-0.55, -1.2), (-0.55, 0.02), (-0.40, 0.16), (0.55, 0.16), (0.70, 0.02), (0.70, -1.2)], surface)
        out += facing(lip, (0, 1, 0))
        for c, beam in cells:
            y = back(c)
            ahead = (0, 1, 0)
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


RIB = 4.2                                                   # centimetres one tile of the ribbed glass covers


def ribs(tris):
    """Ribbed glass: the pattern is laid on from the front."""
    return [(m, [(p, n, (p[0] / RIB, p[2] / RIB)) for p, n, _ in t]) for m, t in tris]


def surround(k, x0, x1, z0, z1, holes, deep, mat):
    """A panel that follows the front, `deep` behind it, with its side walls and a black lip that closes the gaps to the sheet metal."""
    out = []
    for s in (-1, 1):
        lo, hi = sorted((-s * x0, -s * x1))
        frame = rounded(lo, z0, hi, z1, 1.1, 5)
        sheet = [[(a, b) for a, b in t] for t in solid.sheet(frame, [[(-s * a, b) for a, b in h[::-s]] for h in holes])]
        out += facing([(mat, [(surface(-a, b, -deep), OUT, (0, 0)) for a, b in t]) for t in sheet], OUT)
        middle = (s * (x0 + x1) / 2, 208, 50)
        out += facing(loft(k.house, [[surface(-a, b, -0.35) for a, b in frame], [surface(-a, b, -deep) for a, b in frame]]), lambda p: tuple(m - q for m, q in zip(middle, p)))
        section = [(0.55, -1.2), (0.55, 0.02), (0.40, 0.16), (-0.55, 0.16), (-0.70, 0.02), (-0.70, -1.2)]
        lip = beading(k.black, [(s * x0, z1), (s * x1, z1), (s * x1, z0), (s * x0, z0)], [(s * a, b) for a, b in section], surface)
        out += facing(lip, (0, 1, 0))
    return out


def rounds(k, cells=TWIN, edges=(26.9, DIVIDE), radius=7.95):
    """Twin round lamps of 1982: each with a chrome ring and a domed, ribbed glass of its own, flush with a black panel."""
    deep = 1.5
    x0, x1, z0, z1 = edges[0], edges[1] - 0.75, 40.3, 59.8
    out = surround(k, x0, x1, z0, z1, [circle(c, 50, radius + 0.1, 40) for c, _ in cells], deep, k.black)
    for s in (-1, 1):
        for c, beam in cells:
            m = surface(s * c, 50, -deep)
            along = solid.sub(surface(s * c + 3, 50), surface(s * c - 3, 50))
            way = unit((-along[1] * OUT[1], along[0] * OUT[1], along[0] * OUT[2]))
            turn = lambda mat, line, sides=40: lathe(mat, m, way, line, sides)
            bowl = [(1.3, -7.6)] + [(r, -7.6 + 7.4 * (r / radius) ** 2) for r in (q * radius for q in (0.3, 0.45, 0.6, 0.73, 0.85, 0.93, 1.0))]
            out += inside_out(turn(k.mirror[beam], bowl))
            out += turn(k.chrome, [(radius + 1.0, -0.6), (radius + 1.0, 0.30), (radius + 0.86, 0.66), (radius + 0.50, 0.86), (radius + 0.14, 0.78), (radius - 0.08, 0.50), (radius - 0.08, -0.3)], 48)
            out += turn(k.black, [(1.7, -7.5), (1.7, -6.9), (0.9, -6.8)], 20)
            out += turn(k.bulb[beam], [(0.75, -6.9), (0.75, -4.4), (0.5, -3.9), (0, -3.7)], 16)
            if beam == "low":
                out += turn(k.chrome, [(1.0, -4.4), (1.45, -4.0), (1.45, -3.0), (1.1, -2.5), (0, -2.3)], 20)
            out += ribs(turn(k.ribbed, [(radius, 0.42), (0.86 * radius, 0.92), (0.66 * radius, 1.32), (0.4 * radius, 1.60), (0.2 * radius, 1.70), (0, 1.74)], 40))
    return out


# The study: half width of the grille at the top and at the foot, its height, and the lamps beside it.
STUDY = {"top": 25.2, "foot": 20.4, "high": 58.6, "low": 41.0, "lamp": (41.8, 56.6), "split": 46.8}


def prow(x, z, n=0.0):
    """A little forward in the middle, rounder than the standard grille."""
    p = surface(x, z, n)
    return (p[0], p[1] + 1.8 * max(0.0, 1 - (x / STUDY["top"]) ** 2), p[2])


def blades(k):
    """Upright blades, thin and bright at their front edge, a broad one in the middle, in a slim chrome frame that narrows downwards."""
    top, foot, high, low = (STUDY[n] for n in ("top", "foot", "high", "low"))
    at = lambda f, z: f * (foot + (top - foot) * (z - low) / (high - low))      # f: -1 to 1 across
    out, count = [], 9
    zs = [low + 0.3 + (high - low - 0.6) * i / 6 for i in range(7)]
    for i in range(-count, count + 1):
        f, wide, ahead = i / (count + 0.9), 0.24 if i else 0.95, 0.0 if i else 0.75
        rows = [[prow(at(f, z) + a, z, n) for a, n in ((-wide, -4.2), (-wide, -1.0), (wide, -1.0), (wide, -4.2))] for z in zs]
        out += facing(loft(k.black, rows, closed=False, smooth=False), (0, 1, 0))
        line = [(-wide, -1.0), (-0.6 * wide, -0.45 + ahead), (0, -0.25 + 1.3 * ahead), (0.6 * wide, -0.45 + ahead), (wide, -1.0)]
        out += facing(loft(k.edge if i else k.chrome, [[prow(at(f, z) + a, z, n) for a, n in line] for z in zs], closed=False), (0, 1, 0))
    for i in range(12):
        a, b = -26 + 52 * i / 12, -26 + 52 * (i + 1) / 12
        out += panels.face(k.black, prow(b, 39.5, -4.3), prow(a, 39.5, -4.3), prow(a, 60, -4.3), prow(b, 60, -4.3))
    walk, dense = [(-top, high), (0, high), (top, high), (foot, low), (0, low), (-foot, low)], []
    for a, b in zip(walk, walk[1:] + walk[:1]):
        n = max(2, math.ceil(math.dist(a, b) / 3))
        dense += [tuple(p + (q - p) * i / n for p, q in zip(a, b)) for i in range(n)]
    ring = beading(k.chrome, dense, [(-0.7, -3.6), (-0.7, 0.20), (-0.5, 0.60), (0, 0.76), (0.5, 0.60), (0.7, 0.20), (0.7, -3.6)], prow, 1.2)
    out += facing(ring, (0, 1, 0))
    # Body colour around it: below, above, and beside its leaning flanks.
    xs = [-27.6 + 55.2 * i / 36 for i in range(37)]
    for a, b in zip(xs, xs[1:]):
        for mat, z0, z1 in ((k.black, 37.6, low + 0.2), (k.paint, high - 0.2, 60.1)):
            out += panels.face(mat, prow(b, z0, -0.3), prow(a, z0, -0.3), prow(a, z1, -0.3), prow(b, z1, -0.3))
    for s in (-1, 1):
        for z0, z1 in zip(zs, zs[1:]):
            q = [(s * 27.6, z0), (at(s, z0), z0), (at(s, z1), z1), (s * 27.6, z1)]
            out += panels.face(k.paint, *[prow(*c, -0.3) for c in (q if s > 0 else q[::-1])])
    return out


def wide(k):
    """One wide lamp a side: a ribbed glass over two square reflectors, between narrow bands in body colour."""
    z0, z1 = STUDY["lamp"]
    x0, x1, split = 28.9, DIVIDE - 0.9, STUDY["split"]
    hole = rounded(x0, z0, x1, z1, 1.4, 5)
    out = surround(k, 26.9, DIVIDE - 0.1, 40.3, 59.8, [hole], 0.5, k.paint)
    for s in (-1, 1):
        place = lambda q, n: [surface(s * a, b, n) for a, b in q]
        out += facing(loft(k.house, [place(hole, -0.5), place(hole, -2.4)]), lambda p: (s * (x0 + x1) / 2 - p[0], 0, 49.2 - p[2]))
        for lo, hi, beam in ((x0, split, "high"), (split, x1, "low")):
            shape = lambda f: rounded((lo + hi) / 2 - f * (hi - lo) / 2, (z0 + z1) / 2 - f * (z1 - z0) / 2, (lo + hi) / 2 + f * (hi - lo) / 2, (z0 + z1) / 2 + f * (z1 - z0) / 2, max(0.05, 1.5 * f), 5)
            steps = (1.0, 0.9, 0.78, 0.64, 0.5, 0.35, 0.16)
            out += facing(loft(k.mirror[beam], [place(shape(f), -2.4 - 6.0 * (1 - f * f)) for f in steps]), (0, 1, 0))
            m = surface(s * (lo + hi) / 2, (z0 + z1) / 2, -8.2)
            turn = lambda mat, line, sides: lathe(mat, m, OUT, line, sides)
            out += turn(k.black, [(1.7, -0.2), (1.7, 0.4), (0.9, 0.5)], 20) + turn(k.bulb[beam], [(0.75, 0.4), (0.75, 2.9), (0.5, 3.4), (0, 3.6)], 16)
            if beam == "low":
                out += turn(k.chrome, [(1.0, 2.9), (1.45, 3.3), (1.45, 4.2), (0, 4.7)], 20)
        line = [surface(s * split, z, -1.2) for z in (z0, z1)]
        out += solid.hose(k.house, line, 0.30, 6, 2)
        # The glass: flat, with a rounded edge.
        inner = lambda g: [(a, b) for a, b in rounded(x0 + g, z0 + g, x1 - g, z1 - g, max(0.3, 1.4 - g), 5)]
        rim = loft(k.ribbed, [place(inner(g), n) for g, n in ((0.0, -0.5), (0.05, 0.05), (0.35, 0.35))])
        plate = [(k.ribbed, [(surface(s * a, b, 0.35), OUT, (0, 0)) for a, b in t]) for t in solid.sheet(inner(0.35))]
        out += ribs(facing(rim, (0, 1, 0)) + facing(plate, OUT))
        frame = beading(k.chrome, [(s * x1, z1), (s * x1, z0), (s * x0, z0), (s * x0, z1)], [(-0.30, -0.6), (-0.30, -0.10), (0, 0.16), (0.30, -0.10), (0.30, -0.6)], surface, 1.4)
        out += facing(frame, (0, 1, 0))
    return out


def build(glow, looks, paint, glass, post):
    """The new front and the study."""
    k = Looks(glow, looks, paint)
    return standing(k) + rounds(k), blades(k) + wide(k)
