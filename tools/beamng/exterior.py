"""Exterior details: door handles, wiper, exhaust tip, model badge, rubber around the screens.

Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import math

import panels
import solid
from solid import hose, lathe, loft, mix, rounded
from vectors import cross, dot, unit

# Door handles: rear end, front end, height; the skin leans in above `bend`.
HANDLE = {"f": (-31.0, -11.6, 61.1, 61.4), "r": (-126.4, -103.4, 63.0, 62.9)}
LOCK = -8.9
SKIN = 87.1
OLD_LETTERS = ((-59, -240.2, 65), (-38, -236.5, 72))
TIP = [(-58.6, -205.5, 8.7), (-58.6, -217.0, 8.6), (-58.6, -226.0, 7.9), (-58.6, -231.6, 6.7)]


class Looks:
    def __init__(self, glow, looks):
        self.chrome, self.rubber = looks.chrome, looks.vinyl
        self.black = glow.plain("trim_black", diffuseColor=[0.020, 0.020, 0.021, 1], roughnessFactor=0.42)
        self.badge = glow.plain("badge", "chromefixture", diffuseColor=[0.66, 0.66, 0.67, 1], roughnessFactor=0.16, metallicFactor=1)
        self.pipe = glow.plain("tailpipe", diffuseColor=[0.42, 0.41, 0.39, 1], roughnessFactor=0.26, metallicFactor=1)
        self.soot = glow.plain("soot", diffuseColor=[0.012, 0.011, 0.010, 1], roughnessFactor=0.95)


def clear(body):
    """Remove the exported handles and the flat model code."""
    rows = [p for p in body.pieces if p[0] not in body.gone and
            (len(p) in (846, 628) and body.inside(p, (-90, -127, 59), (-86, -7, 65.5)) or len(p) in (846, 628) and body.inside(p, (86, -127, 59), (90, -7, 65.5))
             or len(p) == 2500 and body.inside(p, *OLD_LETTERS))]
    if len(rows) != 8:
        raise SystemExit(f"patch failed: handles and letters {[len(p) for p in rows]}")
    body.gone.update(r for p in rows for r in p)


def handle(k, door):
    """A pull handle: chrome bar with a black grip strip on rubber feet, and the lock beside it on the front doors."""
    s, axle = -1 if door[1] == "l" else 1, door[0]
    y0, y1, z, bend = HANDLE[axle]
    skin = lambda h: SKIN - 0.20 * max(0, h - bend)

    def solidify(tris):
        return tris if s > 0 else [(m, [((-p[0], *p[1:]), (-n[0], *n[1:]), uv) for p, n, uv in reversed(t)]) for m, t in tris]

    def section(t, thick, tall, lift, inset=0.0):
        y = y0 + (y1 - y0) * t
        near = min(t, 1 - t)
        rise = min(1, near / 0.16) ** 0.55
        end = min(1, near / 0.035) ** 0.5
        x = skin(z) + 0.30 + (1.65 + 0.25 * math.sin(math.pi * t)) * rise + lift
        return [(x + a, y, z + b) for a, b in rounded(-thick / 2 * (0.55 + 0.45 * end), -tall / 2 * (0.72 + 0.28 * end) + inset, thick / 2 * (0.55 + 0.45 * end), tall / 2 * (0.72 + 0.28 * end) - inset, 0.42 * thick, 4)][::-1]
    steps = [0, 0.008, 0.02, 0.035, 0.06, 0.09, 0.13, 0.17, 0.24, 0.34, 0.45, 0.55, 0.66, 0.76, 0.83, 0.87, 0.91, 0.94, 0.965, 0.98, 0.992, 1]
    rings = [section(t, 1.05, 2.5, 0) for t in steps]
    out = loft(k.chrome, rings) + solid.disc(k.chrome, rings[-1]) + solid.disc(k.chrome, rings[0][::-1])
    strip = [section(t, 0.5, 1.15, 0.32) for t in steps[6:-6]]
    out += loft(k.black, strip) + solid.disc(k.black, strip[-1]) + solid.disc(k.black, strip[0][::-1])
    for a, b in ((y0 - 0.45, y0 + 3.1), (y1 - 3.1, y1 + 0.45)):         # rubber feet on the skin
        pad = lambda grow, up: [(skin(q) + up, p, q) for p, q in rounded(a - grow, z - 1.65 - grow, b + grow, z + 1.65 + grow, 1.0, 5)]
        out += loft(k.rubber, [pad(0, -0.2), pad(0, 0.22), pad(-0.16, 0.36)]) + solid.disc(k.rubber, pad(-0.16, 0.36))
    if axle == "f":
        c = (skin(z), LOCK, z)
        out += lathe(k.rubber, c, (1, 0, 0), [(1.50, -0.2), (1.50, 0.12), (1.32, 0.2)], 26)
        out += lathe(k.chrome, c, (1, 0, 0), [(1.32, 0.12), (1.32, 0.42), (1.12, 0.62), (0.98, 0.62), None, (0.98, 0.62), (0.98, 0.48), (0, 0.48)], 26)
        out += solid.flat(k.black, [(c[0] + 0.50, LOCK - 0.11, z - 0.52), (c[0] + 0.50, LOCK + 0.11, z - 0.52), (c[0] + 0.50, LOCK + 0.11, z + 0.52), (c[0] + 0.50, LOCK - 0.11, z + 0.52)], (1, 0, 0))
    return solidify(out)


def catch(k):
    """The tongue of the bonnet's safety catch, in the gap above the grille."""
    return solid.case(k.black, (8.4, 204.0, 59.76), (13.6, 212.3, 60.14), 0.18, 0.1, 3)


def lock(k, skin):
    """The boot's lock, between the badge and the number plate."""
    y = min(p[1] for _, t in skin for p, _, _ in t if abs(p[0]) < 14 and 57 < p[2] < 62.5)
    c, back = (0, y + 0.1, 60.55), (0, -1, 0)
    return lathe(k.rubber, c, back, [(1.55, -0.6), (1.55, 0.14), (1.36, 0.22)], 26) + lathe(k.chrome, c, back, [(1.36, 0.14), (1.36, 0.44), (1.16, 0.62), (0.98, 0.62), None, (0.98, 0.62), (0.98, 0.48), (0, 0.48)], 26) \
        + solid.case(k.black, (-0.11, y - 0.55, 60.05), (0.11, y - 0.35, 61.05), 0.05, 0.02, 1)


def wiper(k):
    """Pressed arm with a spring, bridge, two yokes and the rubber; where the exported one stood, resting on the glass."""
    a, b, pivot = (22.5, 94.6, 79.1), (66.8, 83.15, 76.3), (-0.4, 99.2, 77.0)
    d, n = unit(solid.sub(b, a)), (0, 0.6257, 0.7801)
    up = unit(tuple(p - dot(n, d) * q for p, q in zip(n, d)))
    side = cross(up, d)

    def at(t, u, w):
        return tuple(p + u * m + w * q for p, m, q in zip(mix(a, b, t), up, side))

    def bar(mat, line, wide):
        """line: (t, bottom, top); wide: function of t"""
        rings = [[at(t, lo, -wide(t) / 2), at(t, lo, wide(t) / 2), at(t, hi, wide(t) / 2), at(t, hi, -wide(t) / 2)] for t, lo, hi in line]
        return loft(mat, rings, smooth=False) + solid.disc(mat, rings[-1]) + solid.disc(mat, rings[0][::-1])
    out = []
    for lo, hi, w0, w1 in ((-0.60, -0.15, 0.10, 0.30), (-0.15, 0.0, 0.75, 0.75), (0.0, 0.16, 0.5, 0.5)):
        rings = [[at(t, lo, -w0 / 2), at(t, lo, w0 / 2), at(t, hi, w1 / 2), at(t, hi, -w1 / 2)] for t in (0, 1)]
        out += loft(k.rubber, rings, smooth=False) + solid.disc(k.rubber, rings[-1]) + solid.disc(k.rubber, rings[0][::-1])
    for t0, t1, rise, wide in ((0.05, 0.36, 0.40, 0.55), (0.64, 0.95, 0.40, 0.55), (0.20, 0.80, 0.78, 0.75)):
        line = []
        for i in range(13):
            u = i / 12
            h = 0.12 + rise * (1 - abs(2 * u - 1) ** 2.4) + (0.30 if rise > 0.5 else 0)
            line.append((t0 + (t1 - t0) * u, h - 0.05 if 0 < i < 12 else -0.12 + (0.30 if rise > 0.5 else 0), h + 0.28))
        out += bar(k.black, line, lambda t, w=wide: w)
    out += bar(k.black, [(0.475, 1.0, 1.62), (0.525, 1.0, 1.62)], lambda t: 1.25)
    # The arm.
    hold = at(0.5, 1.75, 0)
    start = tuple(p + 2.1 * q for p, q in zip(pivot, n))
    way = unit(solid.sub(hold, start))
    lift = unit(tuple(p - dot(n, way) * q for p, q in zip(n, way)))
    across = cross(lift, way)
    reach = math.dist(start, hold)
    on = lambda s, u, w: tuple(p + s * reach * q + u * m + w * r for p, q, m, r in zip(start, way, lift, across))
    rings = []
    for s, w, h in ((-0.05, 2.0, 0.9), (0.0, 2.6, 1.1), (0.10, 2.3, 1.2), (0.30, 1.9, 1.1), (0.345, 1.55, 0.75), (0.36, 1.1, 0.42), (0.95, 0.95, 0.36), (1.02, 0.9, 0.36)):
        bow = 0.9 * math.sin(math.pi * min(1, max(0, s)))
        rings.append([on(s, bow - h / 2, -w / 2), on(s, bow - h / 2, w / 2), on(s, bow + h / 2 - 0.12, w / 2), on(s, bow + h / 2, w / 2 - 0.25), on(s, bow + h / 2, -w / 2 + 0.25), on(s, bow + h / 2 - 0.12, -w / 2)])
    out += loft(k.black, rings, smooth=False) + solid.disc(k.black, rings[-1]) + solid.disc(k.black, rings[0][::-1])
    out += lathe(k.black, pivot, n, [(1.7, -1.0), (1.7, 0.5), (1.3, 0.9), (1.3, 2.7), (1.1, 3.0), None, (1.1, 3.0), (0, 3.0)], 24)
    return out


def tip(k):
    """Slightly turned-down tail pipe with a rolled end, sooty inside."""
    out = hose(k.pipe, TIP, 2.55, 28, 7)
    end = TIP[-1]
    d = unit(solid.sub(TIP[-1], TIP[-2]))
    d = unit(tuple(p + 0.4 * q for p, q in zip(d, (0, 0, -0.35))))
    out = [t for t in out if not all(math.dist(p, end) < 2.7 for p, _, _ in t[1])]
    out += lathe(k.pipe, end, d, [(2.55, -0.5), (2.72, -0.3), (2.78, 0.0), (2.70, 0.2), (2.50, 0.28), (2.36, 0.15), (2.30, -0.3)], 28)
    return out + inside_out(lathe(k.soot, end, tuple(-c for c in d), [(2.32, 0.1), (2.32, 7), (0, 7.2)], 28))


def inside_out(tris):
    return [(m, [(p, tuple(-c for c in n), uv) for p, n, uv in reversed(t)]) for m, t in tris]


def around(glass, step=2.5, soft=3.0):
    """Sections round a screen: (point on its edge, way in, outward normal, how much further in the rounded corner reaches).
    The export's edge is a polygon with knees in it, so each side is drawn again as one smooth line between its corners."""
    edges = next(l for l in panels.loops(panels.border(glass)) if len(l) > 8)
    line = max(panels.chains(edges.values()), key=len)
    normal = {}
    for _, t in glass:
        for p, n, _ in t:
            normal.setdefault(panels.key(p), []).append(n if n[2] > 0 else tuple(-c for c in n))
    normal = {k: unit(tuple(map(sum, zip(*v)))) for k, v in normal.items()}
    mid = tuple(sum(c) / len(line) for c in zip(*line))
    # Sharp corners: where the edge turns by more than 40 degrees within a few centimetres.
    n = len(line)

    def ahead(i, way, reach):
        """The point a little further along the edge."""
        long, p = 0, line[i]
        while long < reach:
            i = (i + way) % n
            long, p = long + math.dist(p, line[i]), line[i]
        return p
    turn = [dot(unit(solid.sub(line[i], ahead(i, -1, 1.5))), unit(solid.sub(ahead(i, 1, 1.5), line[i]))) for i in range(n)]
    at = [i for i in range(n) if turn[i] < math.cos(math.radians(40))]
    if len(at) != 4:                                        # rounded all the way: one line, cut open somewhere
        at, sharp = [0], False
    else:
        sharp = True
    sides = []
    for i, j in zip(at, at[1:] + at[:1]):
        pts = [line[(i + k) % n] for k in range(((j - i) % n or n) + 1)]
        ns = [normal[panels.key(p)] for p in pts]
        way = [0]
        for p, q in zip(pts, pts[1:]):
            way.append(way[-1] + math.dist(p, q))
        count = max(8, round(way[-1] / step))

        def read(values, s):
            k = next((m for m in range(1, len(way) - 1) if way[m] >= s), len(way) - 1)
            t = (s - way[k - 1]) / max(1e-9, way[k] - way[k - 1])
            return [a + (b - a) * t for a, b in zip(values[k - 1], values[k])]
        where = [way[-1] * m / count for m in range(count + 1)]
        p, q = [read(pts, s) for s in where], [read(ns, s) for s in where]
        for _ in range(40):                                 # knees out, ends stay
            p = [p[0], *([(a + 2 * b + c) / 4 for a, b, c in zip(*w)] for w in zip(p, p[1:], p[2:])), p[-1]]
            q = [q[0], *([(a + 2 * b + c) / 4 for a, b, c in zip(*w)] for w in zip(q, q[1:], q[2:])), q[-1]]
        sides.append((p, [unit(v) for v in q], where))
    if not sharp:
        p, q, _ = sides[0]
        out = []
        for i in range(len(p) - 1):
            up = q[i]
            into = unit(cross(up, solid.sub(p[i + 1], p[i - 1 if i else -2])))
            out.append((tuple(p[i]), into if dot(into, solid.sub(mid, p[i])) > 0 else tuple(-c for c in into), up, 0.0))
        return out
    out = []
    for (p, q, where), (p2, q2, _) in zip(sides, sides[1:] + sides[:1]):
        long, rows = where[-1], []
        cut = soft * 0.293
        stops = sorted({cut, cut * 1.6, cut * 2.5, soft, *(s for s in where if soft < s < long - soft), long - soft, long - cut * 2.5, long - cut * 1.6, long - cut})

        def read(values, s):
            k = min(len(where) - 2, max(0, int(s / long * (len(where) - 1))))
            t = (s - where[k]) / (where[k + 1] - where[k])
            return tuple(a + (b - a) * t for a, b in zip(values[k], values[k + 1]))
        for s in stops:
            o, up = read(p, s), unit(read(q, s))
            along = solid.sub(read(p, min(long, s + 0.5)), read(p, max(0, s - 0.5)))
            into = unit(cross(up, along))
            if dot(into, solid.sub(mid, o)) < 0:
                into = tuple(-c for c in into)
            d = min(s, long - s)
            rows.append((o, into, up, soft - math.sqrt(max(0, soft ** 2 - (soft - d) ** 2)) if d < soft else 0.0))
        out += rows
        # The corner itself: along the diagonal.
        end = tuple(p[-1])
        a = rows[-1]
        up = unit(tuple(c + d for c, d in zip(q[-1], q2[0])))
        b = solid.sub(tuple(p2[1]), end)
        other = unit(cross(up, b))
        other = other if dot(other, solid.sub(mid, end)) > 0 else tuple(-c for c in other)
        both = tuple(c + d for c, d in zip(a[1], other))
        out.append((end, tuple(c / (dot(both, both) / 2) for c in both), up, soft * 0.293))
    return out


def swept(mat, sections, profile):
    """profile: (how far in, 0 outside to 1 inside the rubber, height). Widths come with the sections."""
    rings = []
    for o, into, up, more in sections + sections[:1]:
        rings.append([tuple(c + d * i + h * n for c, i, n in zip(o, into, up)) for d, h in ((d + more * k, h) for d, h, k in profile)])
    out = loft(mat, rings, closed=False)
    mid = tuple(sum(c) / len(sections) for c in zip(*(s[0] for s in sections)))
    up = unit(tuple(map(sum, zip(*(s[2] for s in sections)))))
    return out if sum(dot(n, up) for _, t in out for _, n, _ in t) > 0 else inside_out(out)


def gasket(k, glass):
    """Rubber around a screen, round in its corners, with a slim chrome strip set into it."""
    s = around(glass)
    rubber = swept(k.rubber, s, [(-1.70, -0.35, 0), (-1.70, 0.30, 0), (-1.56, 0.56, 0), (-1.25, 0.72, 0), (-0.60, 0.78, 0), (-0.05, 0.76, 0.2), (0.45, 0.70, 0.5), (0.95, 0.52, 0.9), (1.20, 0.30, 1), (1.30, 0.04, 1), (1.30, -0.25, 1)])
    return rubber, swept(k.chrome, s, [(-1.08, 0.70, 0), (-1.05, 0.83, 0), (-0.92, 0.91, 0), (-0.60, 0.92, 0), (-0.47, 0.84, 0), (-0.44, 0.74, 0)])


def no_seal(body, glass):
    """The export's angular seal in the same place."""
    at = [p for p, *_ in around(glass)]
    near = {}

    def close(v):
        if v not in near:
            near[v] = min(math.dist(body.pos[v], p) for p in at) < 4.5
        return near[v]
    rows = [r for p in body.pieces for r in p if r not in body.gone and "mp_plastic_inst" in body.rows[r][1] and all(close(v) for v in body.corners[r])]
    if len(rows) < 60:
        raise SystemExit(f"patch failed: old seal {len(rows)}")
    body.gone.update(rows)


def lip(k, glass):
    """The same rubber seen from the seats: it covers the bare sheet between the lining and the glass."""
    return inside_out(swept(k.rubber, around(glass), [(-2.9, -0.55, 0), (-2.8, -1.05, 0), (-2.3, -1.25, 0), (0.55, -1.25, 0.8), (1.05, -1.05, 1), (1.25, -0.6, 1), (1.25, -0.1, 1)]))


# Telescopic aerial on the left rear wing: foot on the sheet, the wing's slope there, and the way the mast points.
MAST, MAST_SLOPE, MAST_WAY = (-72.0, -181.0, 80.55), (-0.30, -0.10, 0.95), unit((0.02, -0.22, 1.0))


def aerial(k):
    """Rubber foot and chrome nut that stay, and the three-piece mast that sways."""
    n = unit(MAST_SLOPE)
    foot = lathe(k.rubber, MAST, n, [(1.75, -0.5), (1.75, 0.15), (1.55, 0.45), (1.0, 0.75)], 24) + lathe(k.chrome, MAST, n, [(1.0, 0.7), (1.0, 1.2), (0.75, 1.55), (0.45, 1.7), (0, 1.75)], 20)
    at = lambda s: tuple(p + s * q for p, q in zip(MAST, MAST_WAY))
    mast = []
    for a, b, r in ((1.2, 27.0, 0.27), (27.0, 52.0, 0.20), (52.0, 76.0, 0.13)):
        mast += lathe(k.chrome, at(a), MAST_WAY, [(r, 0), (r, b - a - 0.2), (r * 0.8, b - a)], 12)
    return foot, mast + lathe(k.chrome, at(76.0), MAST_WAY, [(0.13, -0.1), (0.30, 0.1), (0.36, 0.45), (0.25, 0.8), (0, 0.9)], 12)


def no_fin(main, uid):
    """The export carries a radio fin of the 2000s on the roof."""
    name = f"{uid}_EFixtureType::EFT_AERIAL3"
    rows = [r for r in main.split("\n") if name not in r and f"{uid}_efixturetype__eft_aerial3" not in r]
    gone = main.count("\n") + 1 - len(rows)
    if not 40 < gone < 80:
        raise SystemExit(f"patch failed: roof fin {gone}")
    return "\n".join(rows)
