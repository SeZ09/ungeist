"""The steering wheel: one moulding with three spokes, a small cushion with the eagle on it, and a leather rim.

It hangs on the exported wheel's own pivot. Positions are (u, v, y) in centimetres from there: to the
driver's right, up, and out along the column towards the driver.
"""
import copy
import math

import panels
import solid
from solid import circle, flat, loft
from vectors import cross, unit

RADIUS, TUBE, RIM_Y = 17.5, (1.40, 1.48), 6.75     # rim: middle of the tube, its half sizes, how far out
EMBLEM, FLOOR = 3.0, 9.62                           # the eagle's radius, and how far out its seat lies
COLLAR = ((4.1, -2.4), (4.1, 1.0), (4.35, 2.2), (4.9, 3.5), (5.6, 4.7))     # (radius, along the column): from inside the shroud to the back of the moulding
DEEP = 1.9                                          # thickness of the moulding at its edge


def at(u, v, y):
    return (-u, y, v)


def melt(a, b, k):
    """The smaller of two distances, with a fillet of about k where they meet."""
    h = max(0.0, k - abs(a - b)) / k
    return min(a, b) - h * h * k / 4


def strut(u, v, a, b, wa, wb):
    """Distance from a bar between two points that changes its half width on the way."""
    d = (b[0] - a[0], b[1] - a[1])
    t = max(0, min(1, ((u - a[0]) * d[0] + (v - a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2)))
    return math.hypot(u - a[0] - t * d[0], v - a[1] - t * d[1]) - (wa + (wb - wa) * t)


def frame(u, v):
    """The moulding: a hub with three spokes growing out of it. Below zero inside."""
    u, far = abs(u), RADIUS + 0.2
    hub = math.hypot(u, v + 0.3) - 5.9
    side = strut(u, v, (3.0, 0.1), (far, 0.9), 2.5, 1.75)
    foot = strut(u, v, (0, -3.0), (0, -far), 2.7, 2.0)
    flare = min(strut(u, v, (far, -0.5), (far, 2.4), 0.9, 0.9), strut(u, v, (0, -far), (1.7, -far), 0.9, 0.9))
    shape = melt(melt(melt(hub, side, 3.4), foot, 3.4), flare, 2.4)
    return max(shape, math.hypot(u, v) - RADIUS - 0.35)     # ends inside the rim


def pad(u, v):
    """The cushion on top of it: the same figure, smaller."""
    u = abs(u)
    hub = math.hypot(u, v + 0.1) - 4.75
    side = strut(u, v, (2.0, 0.25), (8.6, 0.55), 2.3, 1.25)
    foot = strut(u, v, (0, -2.0), (0, -8.3), 2.5, 1.45)
    return melt(melt(hub, side, 3.2), foot, 3.2)


def border(shape, count, level=0.0):
    """The line where a shape's distance is `level`, as evenly spaced points, anticlockwise. Every ray from the middle meets it once."""
    dense = []
    for i in range(2400):
        c, s = math.cos(2 * math.pi * i / 2400), math.sin(2 * math.pi * i / 2400)
        lo, hi = 0.5, 20.0
        for _ in range(26):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if shape(mid * c, mid * s) < level else (lo, mid)
        dense.append((lo * c, lo * s))
    way = [0]
    for a, b in zip(dense, dense[1:] + dense[:1]):
        way.append(way[-1] + math.dist(a, b))
    out, j = [], 0
    for i in range(count):
        want = way[-1] * i / count
        while way[j + 1] < want:
            j += 1
        a, b, k = dense[j], dense[(j + 1) % len(dense)], (want - way[j]) / (way[j + 1] - way[j])
        out.append((a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k))
    return out


def skin(mat, shape, height, count, shares):
    """A surface over a shape, seen from the front, with the normals of its height."""
    edge = border(shape, count, -0.02)
    rings = [[(u * s, v * s) for u, v in edge] for s in shares]

    def vertex(p):
        e = 0.04
        du, dv = ((height(p[0] + a, p[1] + b) - height(p[0] - a, p[1] - b)) / (2 * e) for a, b in ((e, 0), (0, e)))
        n = unit((-du, -dv, 1))
        return at(*p, height(*p)), at(n[0], n[1], n[2]), (0, 0)
    made = [[vertex(p) for p in r] for r in rings]
    out = []
    for a, b in zip(made, made[1:]):
        for k in range(count):
            j = (k + 1) % count
            out += [(mat, [a[k], a[j], b[j]])] + ([(mat, [a[k], b[j], b[k]])] if b is not made[-1] or shares[-1] > 0.01 else [])
    return out


def rolled(depth, r):
    """How far a rounded edge of radius r lies below the top, at a depth inside the outline."""
    k = 1 - min(1, max(0, depth) / r)
    return r * (1 - math.sqrt(max(0.0, 1 - k * k)))


def top(u, v):
    """Front of the moulding: dished towards the hub, its edges round."""
    r = math.hypot(u, v)
    return 6.95 + 0.95 * math.exp(-(r / 7.5) ** 2) - 0.25 * math.sin(math.pi * min(1, max(0, (r - 6) / 11))) - rolled(-frame(u, v), 0.95)


def crown(u, v):
    """Front of the cushion: nearly flat around the eagle, falling towards its edge."""
    r, d = math.hypot(u, v), -pad(u, v)
    return 9.72 - 1.05 * max(0, (r - EMBLEM) / 6.0) ** 1.3 - rolled(d, 0.85)


def cushion(looks, pad=pad, crown=crown, top=top):
    """(the cushion, what sits in its middle)"""
    shares = (1, 0.99, 0.975, 0.955, 0.93, 0.90, 0.86, 0.81, 0.75, 0.68, 0.60, 0.50, 0.38, 0.24, 0.0)
    front = skin(looks.vinyl, pad, crown, 132, shares)
    line = border(pad, 132, -0.02)
    wall = lambda g, y: [at(u * g, v * g, y(u, v)) for u, v in line]
    front += loft(looks.vinyl, [wall(0.985, lambda u, v: top(u, v) - 0.35), wall(1, lambda u, v: top(u, v) + 0.1), wall(1, crown)])
    ring = lambda r, y: [at(*p, y) for p in circle(0, 0, r, 64)]
    bright = loft(looks.chrome, [ring(EMBLEM + 0.16, 9.66), ring(EMBLEM + 0.14, 9.77), ring(EMBLEM + 0.06, 9.82), ring(EMBLEM - 0.03, 9.77), ring(EMBLEM - 0.05, 9.70)])
    return front, bright + flat(looks.dark, ring(EMBLEM, 9.735), (0, 1, 0))


def spokes(looks, frame=frame, top=top):
    """One moulding from the hub to the rim."""
    shares = (1, 0.992, 0.98, 0.965, 0.945, 0.92, 0.89, 0.85, 0.80, 0.74, 0.67, 0.58, 0.48, 0.36)
    out = skin(looks.foam, frame, top, 220, shares)
    line = border(frame, 220, -0.02)
    wall = lambda g, d: [at(u * g, v * g, top(u, v) - d) for u, v in line]
    back = [[at(u * s, v * s, 4.7 - 0.6 * (1 - s)) for u, v in line] for s in (0.97, 0.7, 0.4)]
    return out + loft(looks.foam, [*back[::-1], wall(0.985, DEEP - 0.95), wall(1, DEEP - 1.3), wall(1, 0)])


def swell(a):
    """Thumb rests above the upper spokes."""
    a = math.degrees(a) % 360
    return 0.17 * sum(math.exp(-((x - 24) / 11) ** 2) for x in (abs(a), abs(180 - a))) if a < 181 else 0


def tube_at(a, b, lift=0.0):
    """Point and normal on the rim: a around the wheel, b around the tube. The back has soft finger grips."""
    back = max(0, -math.sin(b)) ** 2
    g = swell(a) * (1 - back) + 0.035 * back * math.cos(44 * a)
    r, y = (TUBE[0] + g + lift) * math.cos(b), (TUBE[1] + g + lift) * math.sin(b)
    n = unit((math.cos(b) / TUBE[0], math.sin(b) / TUBE[1], 0))
    return at((RADIUS + r) * math.cos(a), (RADIUS + r) * math.sin(a), RIM_Y + y), at(n[0] * math.cos(a), n[0] * math.sin(a), n[1])


def rim(looks, leather=None, thread=None):
    """Leather with a grip swelling where the thumbs go, and one fine seam on the inside. Returns the rim."""
    around, sides = 120, 18
    out, size = [], 12.0

    on = tube_at
    for i in range(around):
        for k in range(sides):
            q = []
            for di, dk in ((0, 0), (1, 0), (1, 1), (0, 1)):
                a, b = 2 * math.pi * (i + di) / around, 2 * math.pi * (k + dk) / sides
                p, n = on(a, b)
                # Whole repeats around, so that the leather meets itself.
                q.append((p, n, (9 * (i + di) / around, (k + dk) / sides * 9.1 / size)))
            out += [(leather or looks.rim, [q[0], q[1], q[2]]), (leather or looks.rim, [q[0], q[2], q[3]])]
    b0, stitches = math.radians(160), 150
    for i in range(stitches):                               # one thread across the seam, then the next
        a, turn = 2 * math.pi * i / stitches, 0.10 / RADIUS
        (p, n), (q, m) = on(a - turn, b0 - 0.085, 0.022), on(a + turn, b0 + 0.085, 0.022)
        w = tuple(0.035 * c for c in unit(cross(solid.sub(q, p), n)))
        strip = [solid.sub(p, w), solid.sub(q, w), tuple(c + d for c, d in zip(q, w)), tuple(c + d for c, d in zip(p, w))]
        if solid.dot(cross(solid.sub(strip[1], strip[0]), solid.sub(strip[2], strip[0])), n) < 0:
            strip.reverse()
        out += flat(thread or looks.seam, strip, n)
    return out


def build(looks, eagle):
    """The whole wheel. eagle: the exported emblem's triangles, flat around the middle; they belong to the mesh, so nothing can slip."""
    front, middle = cushion(looks)
    letters = solid.write(looks.print, "AIRBAG", 0, -6.75, .34, .05, lambda u, v: at(u, v, crown(u, v) + 0.02), (0, 1, 0))
    column = loft(looks.vinyl, [[at(*p, y) for p in circle(0, 0, r, 40)] for r, y in COLLAR])
    return rim(looks) + spokes(looks) + front + middle + placed(eagle, 9.79) + letters + column


def wide_frame(u, v):
    """The moulding of the four-spoke wheel: a broad hub, two spokes at the height of the instruments' foot, two towards the lower corners."""
    u, far = abs(u), RADIUS + 0.2
    hub = math.hypot(max(0, u - 4.2), max(0, abs(v + 0.6) - 1.2)) - 4.9
    side = strut(u, v, (4.0, 0.9), (far, 2.1), 2.7, 1.75)
    foot = strut(u, v, (3.6, -2.6), (11.9, -12.8), 2.5, 1.75)
    return max(melt(melt(hub, side, 3.0), foot, 3.0), math.hypot(u, v) - RADIUS - 0.35)


def wide_pad(u, v):
    """Its cushion: a large calm shield."""
    u = abs(u)
    hub = math.hypot(max(0, u - 4.4), max(0, abs(v + 0.5) - 1.5)) - 3.9
    side = strut(u, v, (4.0, 0.9), (10.4, 1.5), 2.3, 1.5)
    return melt(hub, side, 3.2)


def four(looks, eagle):
    """Test 2's wheel: large, flat and calm, all in the trim's leather."""
    own = copy.copy(looks)
    own.vinyl = own.foam = looks.nappa
    high = lambda u, v: 6.95 + 0.95 * math.exp(-(math.hypot(u, v) / 9.0) ** 2) - rolled(-wide_frame(u, v), 0.95)
    dome = lambda u, v: 9.72 - 0.75 * max(0, (math.hypot(u, v) - EMBLEM) / 8.0) ** 1.4 - rolled(-wide_pad(u, v), 1.0)
    front, middle = cushion(own, wide_pad, dome, high)
    column = loft(looks.vinyl, [[at(*p, y) for p in circle(0, 0, r, 40)] for r, y in COLLAR])
    return rim(looks) + spokes(own, wide_frame, high) + front + middle + placed(eagle, 9.79) + column


def placed(eagle, y):
    return [(m, [((p[0], p[1] + y, p[2]), n, uv) for p, n, uv in t]) for m, t in eagle]


HUB, BOLTS = 2.35, 6                                        # how far out the sport wheel's plate lies in the middle


def sport(looks, eagle):
    """An accessory wheel of the time: black leather, three flat spokes with holes, the eagle in the middle, no airbag."""
    out = rim(looks, looks.boot, looks.print)
    dish = lambda r: HUB + (RIM_Y - 0.35 - HUB) * min(1, max(0, (r - 5.6) / 10.2)) ** 0.9
    thick = 0.30
    for turn in (0, 180, 270):
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        place = lambda u, v, y: at(u * c - v * s, u * s + v * c, y)
        half = lambda r: 2.35 - 0.62 * min(1, max(0, (r - 4.2) / 4.5)) + 0.75 * max(0, (r - 13.6) / 2.9) ** 2
        ends = [4.2 + 12.3 * i / 30 for i in range(31)]
        edge = [(r, -half(r)) for r in ends] + [(r, half(r)) for r in reversed(ends)]
        holes = [[(m + q * math.cos(a), q * math.sin(a)) for a in (2 * math.pi * k / 28 for k in range(28))] for m, q in ((7.9, 0.98), (10.6, 0.98), (13.2, 0.98))]
        small = panels.fine([(None, [((*p, 0), (0, 0, 1), (0, 0)) for p in t]) for t in solid.sheet(edge, holes)], 0.9)
        steep = lambda r: (dish(r + 0.05) - dish(r - 0.05)) / 0.1
        for side in (1, -1):
            for _, t in small:
                q = [(place(p[0], p[1], dish(p[0]) + (thick / 2) * side), unit(place(-side * steep(p[0]), 0, side)), (0, 0)) for p, _, _ in t]
                if solid.dot(cross(solid.sub(q[1][0], q[0][0]), solid.sub(q[2][0], q[0][0])), q[0][1]) < 0:
                    q.reverse()
                out.append((looks.spoke, q))
        mid = lambda line: (sum(p[0] for p in line) / len(line), sum(p[1] for p in line) / len(line))
        for line, inner in ((edge, 1), *((h, -1) for h in holes)):
            m = mid(line)
            for a, b in zip(line, line[1:] + line[:1]):
                q = [place(*a, dish(a[0]) + thick / 2), place(*b, dish(b[0]) + thick / 2), place(*b, dish(b[0]) - thick / 2), place(*a, dish(a[0]) - thick / 2)]
                away = place((a[0] + b[0]) / 2 - m[0], (a[1] + b[1]) / 2 - m[1], 0)
                if inner > 0:                               # square to the edge, not away from the middle
                    d = (b[0] - a[0], b[1] - a[1])
                    away = place(d[1], -d[0], 0)
                n = unit(tuple(e * inner for e in away))
                if solid.dot(cross(solid.sub(q[1], q[0]), solid.sub(q[2], q[0])), n) < 0:
                    q.reverse()
                out += flat(looks.spoke, q, n)
    ring = lambda r, y, count=64: [at(*p, y) for p in circle(0, 0, r, count)]
    out += loft(looks.spoke, [ring(5.75, HUB - 0.2), ring(5.75, HUB + 0.12), ring(5.62, HUB + 0.2), ring(3.6, HUB + 0.2)])
    for i in range(BOLTS):
        a = math.radians(30 + 360 * i / BOLTS)
        c = (4.75 * math.cos(a), 4.75 * math.sin(a))
        bolt = lambda r, y: [at(c[0] + p[0], c[1] + p[1], y) for p in circle(0, 0, r, 18)]
        out += loft(looks.chrome, [bolt(0.44, HUB + 0.2), bolt(0.44, HUB + 0.42), bolt(0.34, HUB + 0.52), bolt(0.22, HUB + 0.52)]) + loft(looks.dark, [bolt(0.22, HUB + 0.52), bolt(0.20, HUB + 0.30), bolt(0, HUB + 0.30)])
    # The cap in the middle.
    out += loft(looks.vinyl, [ring(3.95, HUB + 0.1), ring(3.95, HUB + 0.75), ring(3.82, HUB + 0.98), ring(3.5, HUB + 1.10), ring(3.2, HUB + 1.12)])
    out += loft(looks.chrome, [ring(3.20, HUB + 1.10), ring(3.18, HUB + 1.20), ring(3.10, HUB + 1.24), ring(3.0, HUB + 1.18)]) + flat(looks.dark, ring(3.02, HUB + 1.15), (0, 1, 0)) + placed(eagle, HUB + 1.20)
    column = [(4.1, -2.4), (4.1, 1.5), (4.4, 1.9), (4.4, HUB)]
    return out + loft(looks.vinyl, [ring(r, y, 40) for r, y in column])
