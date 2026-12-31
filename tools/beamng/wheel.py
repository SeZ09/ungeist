"""The steering wheel: four spokes and a large airbag cushion, as the big German cars had them from 1981.

It hangs on the exported wheel's own pivot. Positions are (u, v, y) in centimetres from there: to the
driver's right, up, and out along the column towards the driver.
"""
import math

import panels
import solid
from solid import circle, flat, loft, rounded
from vectors import cross, unit

RADIUS, TUBE, RIM_Y = 17.55, (1.38, 1.52), 6.75     # rim: middle of the tube, its half sizes, how far out
CUSHION = (-8.7, -7.3, 8.7, 4.15)
BACK, EDGE, CROWN = 4.3, 8.55, 9.80                 # depth of the cushion: back, front edge, around the emblem
EMBLEM, FLOOR = 2.98, 9.76
SPOKES = [((6.8, 0.6), (12.0, 0.9), 2.5, 5.4, 3.3, 4.6), ((4.9, -5.2), (8.4, -9.8), -51.5, 4.8, 3.1, 4.6)]   # start, bend, angle at the rim, widths


def at(u, v, y):
    return (-u, y, v)


def outline(grow=0.0, count=112):
    """The cushion from the front: flat top with a little bow, narrower at the foot. Points run evenly."""
    x0, z0, x1, z1 = CUSHION
    raw = rounded(x0 - grow, z0 - grow, x1 + grow, z1 + grow, 2.3 + grow, 10)

    def bent(x, z):
        k = max(0, (z1 - z) / (z1 - z0))
        return x * (1 - 0.13 * k ** 1.5), z + 0.45 * (1 - (x / x1) ** 2) * (1 if z > -1 else -0.8)
    dense = []
    for a, b in zip(raw, raw[1:] + raw[:1]):
        n = max(1, int(math.dist(a, b) / 0.4))
        dense += [bent(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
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


def cushion(looks):
    edge = outline()
    round_ = [(EMBLEM * math.cos(a), EMBLEM * math.sin(a)) for a in (math.atan2(v, u) for u, v in edge)]
    ring = lambda s, y: [at(a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s, y) for a, b in zip(edge, round_)]
    out_ = lambda grow, y: [at(*p, y) for p in outline(grow)]
    dome = lambda s: EDGE + (CROWN - EDGE) * (1 - (1 - s) ** 2.2)
    rings = [out_(-1.6, BACK), out_(-0.5, BACK + 0.25), out_(0, BACK + 0.9), out_(0.05, EDGE - 1.3), out_(0, EDGE - 0.55), out_(-0.22, EDGE - 0.17)]
    # The seam where the lid tears open.
    rings += [ring(0.085, dome(0.085)), ring(0.10, dome(0.10) - 0.03), ring(0.112, dome(0.11) - 0.16), ring(0.124, dome(0.12) - 0.03), ring(0.14, dome(0.14))]
    rings += [ring(s, dome(s)) for s in (0.22, 0.32, 0.44, 0.56, 0.68, 0.80, 0.90, 0.96)] + [ring(1, CROWN - 0.05)]
    skin = loft(looks.vinyl, rings)
    ringed = [(EMBLEM - 0.02 + 0.17 * math.cos(a), CROWN - 0.05 + 0.17 * math.sin(a)) for a in (math.pi * k / 6 for k in range(7))]
    bright = loft(looks.chrome, [[at(*p, y) for p in circle(0, 0, r)] for r, y in ringed])
    floor = flat(looks.dark, [at(*p, FLOOR) for p in circle(0, 0, EMBLEM - 0.1)], (0, 1, 0))
    return skin, bright + floor


def spoke(which, side):
    """Where a spoke runs: t -> (middle of its section, across, half width, half depth)."""
    (x0, z0), bend, angle, w0, w1, w2 = SPOKES[which]
    end = (RADIUS * math.cos(math.radians(angle)), RADIUS * math.sin(math.radians(angle)))

    def on(t):
        x, z = ((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c for a, b, c in ((x0, bend[0], end[0]), (z0, bend[1], end[1])))
        dx, dz = (2 * (1 - t) * (b - a) + 2 * t * (c - b) for a, b, c in ((x0, bend[0], end[0]), (z0, bend[1], end[1])))
        across = cross(unit(at(side * dx, dz, 0)), (0, 1, 0))
        wide = w1 + (w0 - w1) * max(0, 1 - t / 0.5) ** 1.8 + (w2 - w1) * max(0, (t - 0.55) / 0.45) ** 1.8
        return at(side * x, z, 7.25 + (RIM_Y - 7.25) * t - 0.10 * math.sin(math.pi * t)), across, wide / 2, 1.0 - 0.22 * math.sin(math.pi * t)
    return on


def spokes(looks):
    """Flat faces with crisp edges, a shallow channel along them, and covers that wrap around the rim."""
    out = []
    # Section: (across, height) as parts of the half width and depth, from the left edge over the front.
    front = [(-1.0, -0.20), (-0.985, 0.35), (-0.94, 0.72), (-0.86, 0.94), (-0.76, 1.0), (-0.62, 0.99), (-0.55, 0.90), (-0.46, 0.84)]
    section = front + [(-u, v) for u, v in reversed(front)] + [(0.90, -0.70), (0.62, -0.98), (0.0, -1.05), (-0.62, -0.98), (-0.90, -0.70)]
    for which in range(len(SPOKES)):
        for side in (1, -1):
            on, rings, steps = spoke(which, side), [], 22
            for i in range(steps + 1):
                t = i / steps
                c, across, wide, deep = on(t)
                fade = min(1, max(0, (t - 0.12) / 0.10)) * min(1, max(0, (0.86 - t) / 0.10))   # the channel runs out at both ends
                ring = []
                for u, v in section:
                    if abs(u) < 0.6 and v > 0:
                        v = 1.0 + (v - 1.0) * fade
                    ring.append(tuple(o + deep * v * up + wide * u * s for o, up, s in zip(c, (0, 1, 0), across)))
                rings.append(ring[::-1])
            out += loft(looks.satin, rings) if solid.dot(loft(looks.satin, rings[:2])[0][1][0][1], solid.sub(rings[0][0], on(0)[0])) > 0 else loft(looks.satin, [r[::-1] for r in rings])
            # The cover around the rim's inner half.
            angle = math.radians(SPOKES[which][2] if side > 0 else 180 - SPOKES[which][2])
            half = (SPOKES[which][5] / 2 + 0.35) / RADIUS
            shells = []
            for i in range(15):
                s = -1 + 2 * i / 14
                lift = 0.10 if abs(s) < 0.93 else 0.02
                shells.append([tube_at(angle + half * s, math.radians(88 + 184 * k / 22), lift)[0] for k in range(23)])
            skin = loft(looks.satin, shells, closed=False)
            mid = tube_at(angle, math.pi, -1.0)[0]
            out += skin if solid.dot(skin[len(skin) // 2][1][0][1], solid.sub(skin[len(skin) // 2][1][0][0], mid)) > 0 else loft(looks.satin, [r[::-1] for r in shells], closed=False)
    return out


HORN = [[(-0.62, -0.13), (-0.62, 0.13), (-0.36, 0.13), (0.18, 0.42), (0.18, -0.42), (-0.36, -0.13), (-0.62, -0.13)],
        [(0.40, -0.20), (0.46, 0.0), (0.40, 0.20)], [(0.58, -0.32), (0.68, 0.0), (0.58, 0.32)]]


def horns(looks):
    """A horn button on each upper spoke."""
    out = []
    for side in (1, -1):
        c, across, wide, deep = spoke(0, side)(0.50)
        u0, v0, y = -c[0], c[2], c[1] + deep * 0.84
        place = lambda g, n: [at(u0 + u, v0 + v, y + n) for u, v in rounded(-1.45 - g, -0.92 - g, 1.45 + g, 0.92 + g, 0.42 + g, 6)]
        out += loft(looks.dark, [place(0.12, -0.05), place(0.12, 0.02)]) + loft(looks.vinyl, [place(0, 0), place(0, 0.18), place(-0.06, 0.27), place(-0.20, 0.30)]) + flat(looks.vinyl, place(-0.20, 0.30), (0, 1, 0))
        for path in HORN:
            out += solid.pen(looks.print, [(side * a, b) for a, b in path], 0.07, lambda u, v: at(u0 + u, v0 + v, y + 0.32), (0, 1, 0))
    return out


def swell(a):
    """Thumb rests above the upper spokes."""
    a = math.degrees(a) % 360
    return 0.20 * sum(math.exp(-((x - 27) / 9) ** 2) for x in (abs(a), abs(180 - a))) if a < 181 else 0


def tube_at(a, b, lift=0.0):
    """Point and normal on the rim: a around the wheel, b around the tube. The back has soft finger grips."""
    back = max(0, -math.sin(b)) ** 2
    g = swell(a) * (1 - back) + 0.055 * back * math.cos(44 * a)
    r, y = (TUBE[0] + g + lift) * math.cos(b), (TUBE[1] + g + lift) * math.sin(b)
    n = unit((math.cos(b) / TUBE[0], math.sin(b) / TUBE[1], 0))
    return at((RADIUS + r) * math.cos(a), (RADIUS + r) * math.sin(a), RIM_Y + y), at(n[0] * math.cos(a), n[0] * math.sin(a), n[1])


def rim(looks):
    """Leather with a grip swelling where the thumbs go, and the seam on the inside."""
    around, sides = 176, 24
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
            out += [(looks.rim, [q[0], q[1], q[2]]), (looks.rim, [q[0], q[2], q[3]])]
    b0, stitches = math.radians(142), 172
    for i in range(stitches):
        a = 2 * math.pi * i / stitches
        long, thick = 0.26 / RADIUS, 0.055
        for s in (-1, 1):                                   # one slanted thread on each side of the seam
            p = [on(a + s * 0.0 + da * long, b0 + s * (0.05 + db * 0.17), 0.0)[0] for da, db in ((-0.6, 0), (0.6, 1))]
            n = on(a, b0 + s * 0.13)[1]
            w = unit(cross(solid.sub(p[1], p[0]), n))
            foot = [tuple(c + e * thick * t for c, e in zip(q, w)) for q, t in ((p[0], -1), (p[0], 1), (p[1], 1), (p[1], -1))]
            top = [tuple(c + e * 0.05 for c, e in zip(solid.mix(q, solid.mix(p[0], p[1], .5), .25), n)) for q in foot]
            out += flat(looks.thread, top, n) if solid.dot(cross(solid.sub(top[1], top[0]), solid.sub(top[2], top[0])), n) > 0 else flat(looks.thread, top[::-1], n)
            for j in range(4):
                m = (j + 1) % 4
                e = unit(solid.sub(solid.mix(foot[j], foot[m], .5), solid.mix(p[0], p[1], .5)))
                f = [foot[j], foot[m], top[m], top[j]]
                f = f if solid.dot(cross(solid.sub(f[1], f[0]), solid.sub(f[2], f[0])), e) > 0 else f[::-1]
                out += flat(looks.thread, f, unit(tuple(c + d for c, d in zip(e, n))))
    return out


def surface(skin):
    """Height of the cushion's front at (u, v)."""
    front = [[(-p[0], p[2], p[1]) for p, _, _ in t] for _, t in skin if t[0][1][1] > 0.5]

    def height(u, v):
        best = 0
        for a, b, c in front:
            if not (min(a[0], b[0], c[0]) - .01 <= u <= max(a[0], b[0], c[0]) + .01 and min(a[1], b[1], c[1]) - .01 <= v <= max(a[1], b[1], c[1]) + .01):
                continue
            d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(d) < 1e-9:
                continue
            s = ((u - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (v - a[1])) / d
            t = ((b[0] - a[0]) * (v - a[1]) - (u - a[0]) * (b[1] - a[1])) / d
            if s >= -1e-4 and t >= -1e-4 and s + t <= 1 + 2e-4:
                best = max(best, a[2] + s * (b[2] - a[2]) + t * (c[2] - a[2]))
        return best
    return height


def build(looks):
    skin, emblem = cushion(looks)
    height = surface(skin)
    letters = solid.write(looks.print, "AIRBAG", 4.55, -5.75, .46, .075, lambda u, v: at(u, v, height(u, v) + 0.025), (0, 1, 0))
    column = loft(looks.vinyl, [[at(*p, y) for p in circle(0, 0, r, 40)] for r, y in ((5.6, -0.5), (5.6, 2.6), (5.9, 3.4), (6.6, 4.2), (6.6, 4.9))])
    return rim(looks) + spokes(looks) + horns(looks) + skin + emblem + letters + column


HUB, BOLTS = 2.35, 6                                        # how far out the sport wheel's plate lies in the middle


def sport(looks):
    """An accessory wheel of the time: three flat spokes with holes, a horn button, no airbag."""
    out = rim(looks)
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
    # The horn button.
    out += loft(looks.vinyl, [ring(3.75, HUB + 0.1), ring(3.75, HUB + 0.75), ring(3.62, HUB + 0.95), ring(3.3, HUB + 1.02), ring(3.12, HUB + 0.92)])
    out += loft(looks.dark, [ring(3.12, HUB + 0.92), ring(2.95, HUB + 1.12), ring(2.4, HUB + 1.32), ring(1.5, HUB + 1.45), ring(0, HUB + 1.5)])
    for path in HORN:
        out += solid.pen(looks.print, [(1.9 * a, 1.9 * b) for a, b in path], 0.12, lambda u, v: at(u, v, HUB + 1.52 - 0.021 * (u * u + v * v)), (0, 1, 0))
    column = [(5.2, -0.5), (5.2, 1.2), (4.4, 1.7), (4.4, HUB)]
    return out + loft(looks.vinyl, [ring(r, y, 40) for r, y in column])
