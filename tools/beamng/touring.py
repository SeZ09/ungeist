"""The estate: the 200B's front half and doors, with the roof carried on to the tail, a quarter window and a tailgate.

The side of the new part continues the face the door windows lie in, so the sedan's own pillar behind the door is the
pattern: a section is taken there and drawn rearwards, a little lower and narrower all the time, and rolled over into
the raked tail. Body mesh coordinates in centimetres (x right, y forward, z up).
"""
import math
import re
from types import SimpleNamespace

import numpy as np

import exterior
import finish
import panels
import solid
from hinges import on_skin
from panels import add, clip, face
from vectors import cross, dot, unit

START = -78.0                                               # where the roof is cut
TUCK = 1.4
KEEP = 3.2                                                  # of the sedan's metal around the rear door
TAIL, RAKE, CROWN = -232.0, 0.62, 2.6                       # the rear face at the belt, its slope, and how far its ends lie forward
BELT = 79.0
GAP = 0.45
FRAME = 4.7                                                 # width of the tailgate's frame around the glass
LEDGE = 0.8


def lerp(table, v):
    """Straight lines through (key, value), keys rising."""
    if v <= table[0][0]:
        return table[0][1]
    for (a, p), (b, q) in zip(table, table[1:]):
        if v <= b:
            return p + (q - p) * (v - a) / (b - a)
    return table[-1][1]


def smooth_max(a, b, r):
    h = max(r - abs(a - b), 0) / r
    return max(a, b) + h * h * r / 4


def drop(y):
    """The roof falls towards the tail."""
    u = max(0, START - y)
    return 0.026 * u + 0.00031 * u * u


def taper(y):
    return 11.4 * (max(0, -135 - y) / 95) ** 1.2


weight = lambda z0: min(1, max(0, (z0 - BELT) / (116 - BELT)))
crease = lambda y: lerp([(-172, 82.3), (-135, 79.1)], y)    # foot of the sedan's rear pillar
rear = lambda x, z: TAIL + RAKE * (z - BELT) + CROWN * (x / 60) ** 2


class Gap:
    """The rear door's upper edge in the side view: how far a point is beyond it."""

    def __init__(self, skin):
        line = max(panels.chains(panels.border(skin).values()), key=len)
        line = [(p[1], p[2]) for p in line]
        line = line if line[0][0] > line[-1][0] else line[::-1]
        top = max(range(len(line)), key=lambda i: line[i][1])
        # Round the loop from the roof edge to the belt, on the rear side.
        n = len(line)
        ways = [[line[(top + s * i) % n] for i in range(n)] for s in (1, -1)]
        way = min(ways, key=lambda w: min(p[0] for p in w[:n // 3]))
        self.line = [(-20.0, way[0][1] + 0.2)] + [p for p in way if p[0] < -40]
        cut = next(i for i, p in enumerate(self.line) if i > 5 and p[1] < 76)
        self.line = self.line[:cut + 1]

    def __call__(self, y, z):
        best = None
        for (y0, z0), (y1, z1) in zip(self.line, self.line[1:]):
            dy, dz = y1 - y0, z1 - z0
            l = dy * dy + dz * dz
            if l < 1e-9:
                continue
            t = min(1, max(0, ((y - y0) * dy + (z - z0) * dz) / l))
            d = math.hypot(y - y0 - t * dy, z - z0 - t * dz)
            if best is None or d < best[0]:
                best = d, (z - z0) * -dy + (y - y0) * dz
        return math.copysign(best[0], best[1])

    def at(self, z, far):
        """y where the distance is reached at a height."""
        lo, hi = -175.0, -60.0
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if self(mid, z) > far else (lo, mid)
        return lo


class Shape:
    """The section behind the door, for one side; the other is its mirror image."""

    def __init__(self, sheet, gap):
        old = [t for t in sheet if min(p[1] for p, _, _ in t[1]) < -60 and max(p[2] for p, _, _ in t[1]) > 70 and max(p[1] for p, _, _ in t[1]) > -180]
        side = [t for t in old if t[1][0][0][0] > 40]
        points = []
        for z in (118.3, 117.4, 116.4, 115, 113, 110, 106, 102, 98, 94, 90, 86, 83, 80.5):
            y = gap.at(z, KEEP) if z < 117.5 else START - 0.5
            p = on_skin(side, (99, y, z), 0)
            if not p:
                raise SystemExit(f"patch failed: no pillar at {z}")
            points.append((p[0] + taper(y), self.back(y, z)))
        roof = []
        for x in (0, 6, 12, 18, 24, 30, 36, 42, 47, 51, 54, 56.5):
            p = on_skin(old, (x, START - 0.5, 150), 2)
            roof.append((x, p[2]))
        roof = [p for p in roof if p[1] > points[0][1] + 0.25]
        a, b = points[-3], points[-1]                       # carried on below the shoulder
        for z in (78.0, 75.5):
            points.append((b[0] + (a[0] - b[0]) * (z - b[1]) / (a[1] - b[1]), z))
        line = roof + points
        fine = []                                           # evenly spaced, rounded through all points
        for i in range(len(line) - 1):
            p0, p1, p2, p3 = line[max(0, i - 1)], line[i], line[i + 1], line[min(len(line) - 1, i + 2)]
            if i == 0:
                p0 = (-p2[0], p2[1])
            n = max(1, round(math.dist(p1, p2) / 1.7))
            for k in range(n):
                t = k / n
                fine.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(p0, p1, p2, p3)))
        self.line = fine + [line[-1]]
        self.half = points[1][0]
        n = []
        for i in range(len(self.line)):
            a, b = self.line[max(0, i - 1)], self.line[min(len(self.line) - 1, i + 1)]
            if i == 0:
                a = (-b[0], b[1])
            l = math.dist(a, b)
            n.append(((b[1] - a[1]) / l, -(b[0] - a[0]) / l))       # points into the car
        # Rounded generously: the lines run up to six centimetres inwards and must not cross at the roof's edge.
        run = [0]
        for a, b in zip(self.line, self.line[1:]):
            run.append(run[-1] + math.dist(a, b))
        self.inward = []
        for i in range(len(n)):
            total = [0.0, 0.0]
            for j in range(len(n)):
                w = math.exp(-((run[j] - run[i]) / 6.5) ** 2) * (run[min(len(n) - 1, j + 1)] - run[max(0, j - 1)])
                total = [total[0] + w * n[j][0], total[1] + w * n[j][1]]
                if run[j] + run[i] < 20:                    # the other half
                    w = math.exp(-((run[j] + run[i]) / 6.5) ** 2) * (run[min(len(n) - 1, j + 1)] - run[max(0, j - 1)])
                    total = [total[0] - w * n[j][0], total[1] + w * n[j][1]]
            l = math.hypot(*total)
            self.inward.append((total[0] / l, total[1] / l))
        self.count = len(self.line)

    @staticmethod
    def back(y, z):
        """The height in the section that ends up at z."""
        d, z0 = drop(y), z
        for _ in range(30):
            z0 = z + d * weight(z0)
        return z0

    def at(self, s, y):
        x, z0 = self.line[s]
        t = taper(y)
        x = x * (1 - t / self.half) if x < self.half else x - t
        return x, z0 - drop(y) * weight(z0)

    def side(self, y, z):
        """x of the side at a height."""
        table = sorted((q, p) for p, q in (self.at(s, y) for s in range(self.count)) if p > 40)
        return lerp(table, z)

    def radius(self, s):
        return 2.4 + 2.6 * self.rolled(s)

    def rolled(self, s):
        """0 on the roof, 1 on the side."""
        v = min(1, max(0, (120.4 - self.line[s][1]) / 10))
        return v * v * (3 - 2 * v)

    def edge(self, s):
        """How far the tailgate's edge lies inside the outline of the tail."""
        return self.radius(s) + 0.35

    def end(self, s):
        """The side's end where it would meet the rear face: found by going there."""
        y = -215.0
        for _ in range(40):
            x, z = self.at(s, y)
            y += 0.7 * (rear(x, z) - y)
        return y

    def inside(self, s, d):
        """A point of the rear face, d inwards from the outline."""
        x, z = self.at(s, self.end(s))
        nx, nz = self.inward[s]
        x, z = x + nx * d, z + nz * d
        return max(0.0, x), rear(x, z), z

    def path(self, s, stops):
        """From the front to the tailgate: along the car, around the corner, inwards on the rear face."""
        r, y1 = self.radius(s), self.end(s)
        nx, nz = self.inward[s]
        out = []
        for u in stops:
            y = START + (y1 + r - START) * u
            x, z = self.at(s, y)
            out.append((x, y, z))
        for i in range(1, 9):
            a = math.pi / 2 * i / 8
            d = r * (1 - math.cos(a))
            x, z = self.at(s, y1 + r - r * math.sin(a))
            x, z = x + nx * d, z + nz * d
            out.append((max(0.0, x), rear(x, z) + r * (1 - math.sin(a)), z))
        out.append(self.inside(s, self.edge(s)))
        return out


def mirror(tris):
    flip = lambda p: (-p[0], *p[1:])
    return [(m, [(flip(p), flip(n), uv) for p, n, uv in reversed(t)]) for m, t in tris]


def both(tris):
    return tris + mirror(tris)


def grid(mat, rows):
    """A smooth sheet over rows of points; it faces away from the inside of the car."""
    out = solid.loft(mat, rows, closed=False)
    votes = sum(dot(n, solid.sub(p, (0, -150, 85))) for _, t in out[::7] for p, n, _ in t)
    return out if votes > 0 else solid.loft(mat, [r[::-1] for r in rows], closed=False)


def window(shape, gap):
    """Negative inside the quarter window, in the side view."""
    def f(p, more=0.0):
        y, z = p[1], p[2]
        top = shape.back(y, z) - 112.6
        front = 9.6 - gap(y, z)
        bottom = (83.4 + 0.010 * (-150 - y)) - z
        back = (TAIL + RAKE * (z - BELT) + 17.5 - y) * 0.85
        return smooth_max(smooth_max(top, bottom, 5), smooth_max(front, back, 5), 7) + more
    return f


def shell(sheet, skins, paint):
    """The sedan's metal that stays, the new metal, and what describes its shape."""
    gap = Gap(skins["door_rl"])
    shape = Shape(sheet, gap)
    far = [t for t in sheet if max(p[1] for p, _, _ in t[1]) > START and min(p[1] for p, _, _ in t[1]) > START]
    near = [t for t in sheet if min(p[1] for p, _, _ in t[1]) <= START]
    stay, rest = clip(near, lambda p: p[1] - START)
    low, rest = clip(rest, lambda p: crease(p[1]) - p[2])
    band, _ = clip(rest, lambda p: KEEP - gap(p[1], p[2]))
    band = [t for t in band if min(p[1] for p, _, _ in t[1]) > -150]
    # The rim of the old rear window sticks up out of the shoulder.
    low = [t for t in low if not (max(p[2] for p, _, _ in t[1]) > 79.5 and max(abs(p[0]) for p, _, _ in t[1]) < 71 and -188 < min(p[1] for p, _, _ in t[1]) < -168)]
    stops = [-TUCK / 130] + [i / 84 for i in range(85)]
    rows = [shape.path(s, stops) for s in range(shape.count)]
    new = grid(paint, rows)
    # The new sheet reaches a little under the old one, so that no light shows through the seam.
    new, _ = clip(new, lambda p: gap(p[1], p[2]) - KEEP + TUCK)
    new = [(m, [(p, unit((0, *n[1:])) if p[0] < 0.05 else n, uv) for p, n, uv in t]) for m, t in new]     # even across the middle
    band, stay, far = (blend(part, new, gap) for part in (band, stay, far))
    under = lambda p: 0.16 * max(0, p[1] - START, (KEEP - gap(p[1], p[2])) if p[1] > -140 else 0)
    new = [(m, [(add(p, n, -under(p)), n, uv) for p, n, uv in t]) for m, t in new]
    return far + stay + low + band, new, shape, gap


def blend(old, new, gap):
    """Towards the seam the old metal takes on the way the new one faces, or the light would show a step."""
    pts = np.array([p for _, t in new for p, _, _ in t])
    ways = np.array([n for _, t in new for _, n, _ in t])
    near = pts[:, 1] > START - 60
    pts, ways, known = pts[near], ways[near], {}

    def turned(p, n):
        side = abs(p[0]) > 50 and p[2] > 80
        share = min(1, max(0, gap(p[1], p[2]) / KEEP)) if side and p[1] < START + 0.1 else min(1, max(0, 1 - (p[1] - START) / 14)) if p[2] > 112 else 0
        if share <= 0:
            return n
        k = (round(p[0], 2), round(p[1], 2), round(p[2], 2))
        if k not in known:
            d = ((pts - (abs(p[0]), p[1], p[2])) ** 2).sum(1)
            i = int(d.argmin())
            known[k] = tuple(ways[i]) if d[i] < 400 else None
        w = known[k]
        if w is None:
            return n
        w = (math.copysign(w[0], p[0]) if p[0] else 0.0, w[1], w[2])
        return unit(tuple(a + share * (b - a) for a, b in zip(n, w))) if dot(w, n) > 0.75 else n
    return [(m, [(p, turned(p, n), uv) for p, n, uv in t]) for m, t in old]


def rear_line(shape, d):
    """(x, z) of the rear face d(s) inwards from the outline, from the top in the middle down to the shoulder."""
    out = []
    for s in range(shape.count):
        x, _, z = shape.inside(s, d(s))
        if not out or z < out[-1][1] - 0.01 and x > out[-1][0]:
            out.append((x, z))
    return out


def across(mat, line, back=0.0, columns=22):
    """A sheet between the right edge, as (x, z) from the top middle down, and its mirror image."""
    rows = []
    for x, z in line:
        x = max(x, 0.05)
        rows.append([(x * k / columns, rear(x * k / columns, z) + back, z) for k in range(-columns, columns + 1)])
    out = solid.loft(mat, rows, closed=False)
    if out[len(out) // 2][1][0][1][1] > 0:
        out = solid.loft(mat, [r[::-1] for r in rows], closed=False)
    return out


def turn_over(tris):
    return [(m, [(p, tuple(-c for c in n), uv) for p, n, uv in reversed(t)]) for m, t in tris]


def opening(shape):
    """Negative where the tailgate's glass is, in the rear view."""
    line = rear_line(shape, lambda s: shape.edge(s) + FRAME)
    side = sorted((z, x) for x, z in line if x > 0.80 * max(p[0] for p in line))
    roof = sorted((x, z) for x, z in line if x < 0.72 * max(p[0] for p in line))
    flank = lambda z: lerp(side, z) if z < side[-1][0] else side[-1][1] + (z - side[-1][0]) * (side[-1][1] - side[-6][1]) / (side[-1][0] - side[-6][0])
    top = lambda x: lerp(roof, x) if x < roof[-1][0] else roof[-1][1] + (x - roof[-1][0]) * (roof[-1][1] - roof[-4][1]) / (roof[-1][0] - roof[-4][0])
    return lambda p: smooth_max(smooth_max((abs(p[0]) - flank(p[2])) * 0.9, p[2] - top(abs(p[0])), 4.5), GLASS_FOOT - 0.35 * (p[0] / 50) ** 2 - p[2], 4.5)


GLASS_FOOT = 83.8
LID = 1.0                                                   # how far the old lid's edge reaches under the tailgate's glass


def inset(tris, d):
    """The same sheet d further inside, seen from the seats."""
    return [(m, [(add(p, n, -d), tuple(-c for c in n), uv) for p, n, uv in reversed(t)]) for m, t in tris]


def hem(mat, tris, test, a, b):
    """A band along the free edges that pass the test, between two depths under the surface; visible from both sides."""
    way = {}
    for _, t in tris:
        for p, n, _ in t:
            way[panels.key(p)] = n
    edges = [e for e in panels.border(tris).values() if test(e[0]) and test(e[1]) and max(abs(e[0][0]), abs(e[1][0])) > 0.05]     # not where the halves meet
    at = lambda d: lambda p: add(p, way[panels.key(p)], -d)
    out = panels.rim(mat, edges, at(a), at(b))
    return panels.soften(out + turn_over(out))


def tailgate(shape, lid, looks, outer, paint):
    """The frame, the glass in it, and the lower half of the sedan's lid with the plate, the lock and the eagle."""
    hole = opening(shape)
    line = rear_line(shape, lambda s: shape.edge(s) + GAP)
    foot = 76.6
    while line and line[-1][1] < foot:
        line.pop()
    fine = []
    for (x0, z0), (x1, z1) in zip(line, line[1:]):
        n = max(1, round(math.dist((x0, z0), (x1, z1)) / 1.6))
        fine += [(x0 + (x1 - x0) * k / n, z0 + (z1 - z0) * k / n) for k in range(n)]
    sheet = across(paint, fine + [line[-1]], columns=36)
    frame, pane = clip(sheet, hole)
    pane = [(looks.glass["rear"], [(add(p, n, -0.35), n, (p[0] / 150 + 0.5, (p[2] - 80) / 35)) for p, n, _ in t]) for _, t in pane]
    old = [t for t in lid if "scharf_trunk" not in t[0]]
    lower, _ = clip(old, lambda p: rear(p[0], 77.5) + LID - p[1])
    out = frame + lower
    out += [(looks.vinyl, t) for _, t in inset(frame, 2.6)]
    out += hem(paint, frame, lambda p: hole(p) > 1.5, 0, 2.6) + hem(looks.vinyl, frame, lambda p: hole(p) < 0.6, 0, 2.6)
    # The lining of the lower half, with a grip to pull it down.
    out += solid.case(looks.vinyl, (-57, -235.4, 59.8), (57, -230.6, 77.6), 1.6, 0.9)
    out += solid.case(outer.black, (14, -231.0, 61.0), (30, -229.7, 64.0), 1.2, 0.5)
    rubber, strip = exterior.gasket(outer, pane)
    out += rubber + exterior.lip(outer, pane)
    return out, pane, strip


def wiper(shape, outer):
    """At rest along the foot of the glass."""
    at = lambda x, z, d: (x, rear(x, z) - d * 0.85, z + d * 0.53)
    n = unit((0, -0.85, 0.53))
    out = solid.lathe(outer.black, at(4, 81.3, 0), n, [(1.9, -0.2), (1.9, 0.5), (1.5, 1.0), (1.2, 1.9), (0.6, 2.2), (0, 2.3)], 24)
    out += solid.hose(outer.black, [at(4, 81.3, 1.7), at(-6, 82.4, 2.2), at(-18, 85.4, 2.1), at(-24, 86.7, 1.6)], 0.42, 8, 3)
    blade = [at(x, 87.0 - 0.0008 * (x + 24) ** 2, 1.15) for x in range(-46, -1, 4)]
    out += solid.hose(outer.black, blade, 0.42, 8, 1)
    return out + solid.hose(outer.rubber, [add(p, n, -0.55) for p in blade], 0.24, 6, 1)


def heater(shape, mat, hole):
    """Fine wires on the inside of the glass."""
    out = []
    for i in range(12):
        z = 88 + 1.72 * i
        xs = [x / 2 for x in range(0, 130) if hole((x / 2, 0, z)) < -2.0]
        if not xs:
            continue
        w = max(xs)
        line = [(w * k / 12, rear(w * k / 12, z) + 0.62, z) for k in range(-12, 13)]
        for a, b in zip(line, line[1:]):
            up = (0, 0.04, 0.065)
            out += face(mat, add(a, up, -1), add(b, up, -1), add(b, up), add(a, up)) + face(mat, add(b, up, -1), add(a, up, -1), add(a, up), add(b, up))
    return out


def rails(sheet, shape, looks, outer):
    """Roof rails, satin black on chromed feet."""
    def foot(x, y):
        if y < START:
            pts = [shape.at(s, y) for s in range(shape.count)]
            return lerp(sorted(p for p in pts if p[0] < 58), x)
        p = on_skin(sheet, (x, y, 150), 2)
        return p[2]
    out = []
    # Where the roof bends down at the side the rail stands a hand further in.
    spots = [(51.0, -14.0), (51.5, -76.0), (51.0, -136.0), (44.5, -196.0)]
    base = [(x, y, foot(x, y)) for x, y in spots]
    line = [add(base[0], (0, 5.5, 0.4))] + [add(base[0], (0, 1.5, 3.4))]
    for a, b in zip(base, base[1:]):
        line += [add(tuple(p + (q - p) * k / 4 for p, q in zip(a, b)), (0, 0, 4.1)) for k in range(4)]
    line += [add(base[-1], (0, 0, 4.0)), add(base[-1], (0, -3.6, 3.0)), add(base[-1], (0, -7.0, -0.2))]
    out += solid.hose(outer.black, line, 1.15, 14, 3)
    for x, y, z in base[1:3]:
        out += solid.case(outer.black, (x - 1.5, y - 4.2, z - 0.6), (x + 1.5, y + 4.2, z + 3.6), 0.9, 0.5)
    return out


def inner(body, glass, shape, gap, looks, outer, paint):
    """Lining, the reveals of the windows, the seal of the tailgate and the roller blind over the luggage."""
    keep, _ = clip(body, lambda p: p[2] - 79.6)
    cloth = [(looks.headliner, t) for _, t in inset(keep, 2.0)]
    edge = lambda p: 0.15 > abs(rear(p[0], p[2]) - p[1]) and p[2] > 78
    out = cloth + hem(looks.vinyl, body, lambda p: p[2] > 80 and p[1] < START - 3 and not edge(p) and gap(p[1], p[2]) > KEEP + 2, 0, 2.0)
    out += hem(paint, body, lambda p: edge(p), 0, 2.2)
    seal = []
    for s in range(0, shape.count, 2):
        x, y, z = shape.inside(s, shape.edge(s) - 0.9)
        if z > 78:
            seal.append((x, y + 2.6, z))
    out += solid.hose(looks.vinyl, seal, 0.75, 8, 1)
    # Ledge along the side, and the blind between the ledges.
    for y0, y1 in ((-137.0, -224.5),):
        rows = []                                           # the trim ends where the pillar begins
        for i in range(24):
            y = y0 + (y1 - y0) * i / 23
            far = shape.side(y, 80.0) - 1.2
            rows.append([(62.6, y, 74.0), (62.8, y, 79.4), (63.8, y, 80.2), (far - 1.6, y, 80.4), (far, y, 81.6)])
        out += panels.soften(solid.loft(looks.vinyl, rows, closed=False))
        ledge = out[-1]
        if dot(ledge[1][0][1], (0, 0, 1)) < 0:
            n = len(solid.loft(looks.vinyl, rows, closed=False))
            out = out[:-n] + turn_over(out[-n:])
    return out


def blind(looks, outer):
    """The luggage cover: a roll behind the seat and the ribbed cloth drawn to the tailgate."""
    rows = []
    for i in range(41):
        y = -140 - 84.0 * i / 40
        z = 79.8 + (0.10 if i % 2 else 0)
        rows.append([(x, y, z) for x in (-61.5, -40, -20, 0, 20, 40, 61.5)])
    out = solid.loft(looks.vinyl, rows, closed=False)
    if out[0][1][0][1][2] < 0:
        out = turn_over(out)
    out += turn_over([(m, [(add(p, (0, 0, -0.3)), n, uv) for p, n, uv in t]) for m, t in out])
    out += solid.hose(outer.black, [(-61.4, -138.5, 79.0), (0, -138.5, 79.0), (61.4, -138.5, 79.0)], 2.4, 18, 1)
    out += solid.case(outer.black, (-58.5, -226.4, 78.5), (58.5, -223.8, 79.9), 0.8, 0.4)
    return out + solid.case(outer.black, (-7, -228.0, 78.7), (7, -226.0, 79.6), 0.7, 0.3)


def shoulder(stay, shape, looks):
    """A narrow rubber where the side stands on the shoulder."""
    line = []
    for i in range(33):
        y = -137.5 - (shape.end(shape.count - 3) + 137.5) * -i / 32
        z = 80.0
        for _ in range(4):
            x = shape.side(y, z)
            p = on_skin([t for t in stay if t[1][0][0][0] > 50 and abs(t[1][0][0][1] - y) < 40 and t[1][0][0][2] > 70], (x, y, 150), 2)
            if not p:
                break
            z = p[2]
        line.append((x + 0.05, y, z + 0.05))
    return solid.hose(looks.vinyl, line, 0.38, 8, 1)


def build(old, looks, outer, paint, wire):
    """old: sheet, fixed, opening, skins, bright of the sedan. Returns the same for the estate, as named groups."""
    stay, new, shape, gap = shell(old["sheet"], old["skins"], paint)
    side = window(shape, gap)
    body, pane = clip(new, side)
    pane = [(looks.glass["door"], [(add(p, n, -0.3), n, (0.5 + p[1] / 200, p[2] / 60)) for p, n, _ in t]) for _, t in pane]
    trimmed = finish.edging(pane, outer.rubber, wide=-1.25, lift=0.5) + finish.edging(pane, outer.rubber, wide=0.7, lift=0.5)
    bright = both(finish.edging(pane, outer.chrome, wide=-0.62, lift=0.62))
    trimmed += exterior.inside_out(finish.edging(pane, outer.rubber, wide=-2.4, lift=-1.0) + finish.edging(pane, outer.rubber, wide=0.8, lift=-1.0))
    gate, glass, strip = tailgate(shape, old["opening"]["boot"], looks, outer, paint)
    hole = opening(shape)

    def leftover(m, c):
        """Lining, rubber and aerial of the sedan that would stand in the new part."""
        if c[1] > START or c[2] < 76:
            return False
        if m == looks.headliner:
            return gap(c[1], c[2]) > KEEP - 0.6 and (c[2] > 79 or c[1] < -136)
        return c[1] < -118 and c[2] > 79.7 and m != looks.boot_lamp and gap(c[1], c[2]) > KEEP - 0.6
    centre = lambda t: [sum(p[k] for p, _, _ in t) / 3 for k in range(3)]
    fixed = [t for t in old["fixed"] if not leftover(t[0], centre(t[1]))]
    fixed += both(inner(body, pane, shape, gap, looks, outer, paint)) + blind(looks, outer)
    close = both(trimmed + shoulder(stay, shape, looks) + rails(old["sheet"], shape, looks, outer))
    return SimpleNamespace(sheet=stay + both(body), fixed=fixed, close=close, gate=gate + strip + wiper(shape, outer), glass=glass,
                           side={"r": pane, "l": mirror(pane)}, wires=heater(shape, wire, hole), bright=bright, shape=shape, gap=gap)


def old_strip(tris):
    """Without the chrome around the sedan's rear window."""
    middle = lambda t: [sum(p[k] for p, _, _ in t) / 3 for k in range(3)]
    return [t for t in tris if not (middle(t[1])[1] < -118 and middle(t[1])[2] > 79.5)]


# ---------------------------------------------------------------- the car's structure

NAME = "scharf_tail"                                        # nodes of the new part
LIMP = {"beamSpring": 60000, "beamDamp": 26, "beamDeform": 900}
STIFF = {"beamSpring": 110000, "beamDamp": 34, "beamDeform": 1900}
PILLAR = {"beamSpring": 120000, "beamDamp": 36, "beamDeform": 2300}
KG = 0.62
UNFIT = ("scharf_rack", "scharf_livery", "scharf_dirt", "scharf_roof")      # made for the sedan's roof and lid


def shared(a, b):
    """(in both, only in a, only in b)"""
    same = lambda t: (t[0], *(p for p, _, _ in t[1]))
    one, two = {same(t) for t in a}, {same(t) for t in b}
    return [t for t in a if same(t) in two], [t for t in a if same(t) not in two], [t for t in b if same(t) not in one]


def spots(shape, gap):
    """Where the new part's nodes sit, right side: {name: point}. The sedan's nodes that move up are in MOVED."""
    def side(y, z0):
        z = z0 - drop(y) * weight(z0)
        return shape.side(y, z), y, z

    def roof(x, y):
        table = sorted(shape.at(s, y) for s in range(shape.count))
        return x, y, lerp([p for p in table if p[0] < 60], x)
    out = {"ra0": roof(0, -110), "ra1": roof(29, -110), "rb1": roof(26, -170), "rb0": roof(0, -170), "rc1": roof(24, -205), "rc0": roof(0, -206),
           "sa": side(-118, 113.5), "sb": side(-168, 114), "sc": side(-203, 113), "da": side(-210, 101), "db": side(-219, 90), "dc": side(-226, 80.5),
           "ba": side(-146, 82), "bb": side(-172, 82), "bc": side(-200, 81.5)}
    y = gap.at(98, KEEP + 4)
    return out | {"ca": (shape.side(y, 98), y, 98)}


def moved(shape):
    """Sedan nodes around the old rear window: where they are (m, left side) and where they go (cm)."""
    roof = lambda x, y: (x, y, lerp([p for p in sorted(shape.at(s, y) for s in range(shape.count)) if p[0] < 60], x))
    z = lambda y, z0: z0 - drop(y) * weight(z0)
    return {(0, 1.27, 1.68): roof(0, -140), (0.32, 1.23, 1.69): roof(28, -140), (0.60, 1.38, 1.57): (shape.side(-143, z(-143, 114)), -143, z(-143, 114)),
            (0, 1.55, 1.53): roof(0, -188), (0.36, 1.74, 1.41): roof(27, -188)}


def variant(uid, whole, estate, looks, tools):
    """The main part of the estate, made from the sedan's. Returns its file, the Lua line and the meshes' triangles."""
    from hinges import Hinged, rows_of
    world, anchors, insert, hang, body_nodes, Frame = tools
    at = whole.index(f'"Camso_Trim_{uid}"')
    end = whole.index(f'"Camso_Chassis_{uid}":')
    main = whole[at:whole.rindex("},", 0, end) + 1]

    def swap(old, new, count=1):
        nonlocal main
        if main.count(old) != count:
            raise SystemExit(f"patch failed: estate, {old}: {main.count(old)}")
        main = main.replace(old, new)
    swap(f'"Camso_Trim_{uid}"', f'"scharf_touring_{uid}"')
    main, n = re.subn(r'"name":"[^"]*",', '"name":"Touring Body",', main, count=1)
    for slot in UNFIT:
        main, k = re.subn(rf'^\s*\["{slot}", .*\n', "", main, flags=re.M)
        n += k
    if n != 1 + len(UNFIT):
        raise SystemExit("patch failed: estate slots")
    swap('["scharf_kit", ', '["scharf_kit_touring", ')
    main = main.replace(f'"scharf_look", "scharf_look_standard_{uid}"', f'"scharf_look_touring", "scharf_look_touring_{uid}"')
    # What hung on the old lid goes, and so does the aerial on the wing.
    gone = r'"scharf_(?:boot_[a-z]{1,2}|strut_boot_\w+|plate_lamp_\d\w*|aerial\w*)"'
    first = main.index('"props": [')
    head, rest = main[:first], main[first:]
    rest = "".join(l for l in rest.splitlines(True) if not (re.match(r"\s*\[", l) and re.search(gone, l)))
    main = head + rest
    # The nodes around the old rear window become part of the new roof.
    shape = estate.shape
    nodes, many = body_nodes(main), 0
    for (x, y, z), goal in moved(shape).items():
        for s in ((1, -1) if x else (1,)):
            name = min(nodes, key=lambda n: math.dist(nodes[n], (s * x, y, z)))
            if math.dist(nodes[name], (s * x, y, z)) > 0.02:
                raise SystemExit(f"patch failed: estate node {name}")
            to = world((-s * goal[0], *goal[1:]))
            main, k = re.subn(rf'^(\s*\["{name}", )-?[\d.]+, -?[\d.]+, -?[\d.]+', lambda m: m[1] + ", ".join(f"{c:.6f}" for c in to), main, count=1, flags=re.M)
            many += k
    if many != 8:
        raise SystemExit(f"patch failed: estate, {many} nodes moved")
    body = body_nodes(main)
    made = {}
    for k, p in spots(shape, estate.gap).items():
        for s in ((1, -1) if p[0] else (1,)):
            made[f"{NAME}_{k}{'l' if s < 0 else 'r'}"] = world((s * p[0], *p[1:]))
    tie = lambda a, b, how: f'\t\t\t["{a}", "{b}", {{{", ".join(f"{chr(34)}{k}{chr(34)}:{v}" for k, v in how.items())}}}],'
    beams = ['\t\t\t{"beamStrength":"FLT_MAX"}, {"breakGroup":""}, {"breakGroupType":0}, {"beamType":"|NORMAL"}, {"beamPrecompression":1},']
    old = {n: p for n, p in body.items() if p[1] > 0.55 and p[2] > 1.25}
    seen = set()
    for a, p in made.items():
        for b, q in (old | made).items():
            d = math.dist(p, q)
            if a == b or frozenset((a, b)) in seen or d > 0.80 or d < 0.05:
                continue
            seen.add(frozenset((a, b)))
            low = min(p[2], q[2]) < 1.55
            beams.append(tie(a, b, PILLAR if d < 0.48 and low else STIFF if d < 0.48 else LIMP))
        # Down to the wings, the floor and the seat's wall.
        far = {n: q for n, q in body.items() if n not in old and 0.2 < math.dist(p, q) < 1.15}
        beams += [tie(a, b, LIMP) for b in anchors(p, far, 4)]
    rows = ['\t\t\t{"group":"CarBody"}, {"selfCollision":false}, {"collision":true}, {"nodeWeight":%s},' % KG]
    rows += [f'\t\t\t["{n}", {", ".join(f"{c:.6f}" for c in p)}, {{  }}],' for n, p in made.items()]
    main = insert(main, [*rows, '\t\t\t{"group":""},'], beams)
    # The tailgate.
    shell = body_nodes(main) | made
    gate = Hinged("tailgate", estate.gate, world)
    rows, beams, hydros, table = rows_of("tailgate", gate, shell, world, anchors, finish.STRUTS)
    main = insert(main, ['\t\t\t{"selfCollision":false}, {"collision":true},', *rows, '\t\t\t{"group":""},'], [*beams, '\t\t\t{"breakGroup":""}, {"beamStrength":"FLT_MAX"},'])
    at = main.index("],", main.index('"scharf_bonnet_0"', main.index('"hydros": [')))
    at = main.index("\n\t\t],", at)
    main = main[:at] + "\n" + "\n".join(hydros) + main[at:]
    # Gas struts and the lamps over the plate.
    frames, hosts, props, mesh = [], {}, [], {}
    (foot, top) = finish.STRUTS["tailgate"]
    pairs = {}
    for side, s in (("l", -1), ("r", 1)):
        for what, spot, host in (("tube", foot, shell), ("rod", top, gate.nodes)):
            f = Frame(uid, f"strut_boot_{side}_{what}", world((s * spot[0], *spot[1:])), (0, 1, 0), (1, 0, 0))
            frames.append(f)
            hosts[f.name] = host
            pairs[side] = (*pairs.get(side, ()), f)
    mesh, props = finish.strut_props(uid, "strut_gate", "scharf_gone_boot", pairs, finish.struts(looks, "tailgate"), world)
    for i, s in enumerate((-1, 1)):
        f = Frame(uid, f"gate_lamp_{i}", world((s * finish.PLATE_LAMPS, -244.5, 56)), (0, 0, 1), (0, 1, 0))
        frames.append(f)
        hosts[f.name] = gate.nodes
        props.append(finish.lamp("taillight_filament", f.nodes(), 0.45, 0.03))
    main = hang(main, frames, props, hosts)
    # The quarter windows break with the metal around them.
    for s in "lr":
        ring = [f"{NAME}_{k}{s}" for k in ("sa", "sc", "da", "db", "ba", "bc", "ca")]
        main = insert(main, [], finish.fuses([(a, b) for i, a in enumerate(ring) for b in ring[i + 1:]], f"scharf_glass_q{s}"))
    # Meshes.
    swap(f'"{uid}_saloon_tail"', f'"{uid}_touring_tail"')
    swap(f'"{uid}_saloon_inner"', f'"{uid}_touring_inner"')
    main = main.replace(f'"mesh": "{uid}_boot"', f'"mesh": "{uid}_gate"')
    swap(f'"{uid}_boot"', f'"{uid}_gate"', main.count(f'"{uid}_boot"'))
    swap(f'"{uid}_glass_rear", ["CarBody"]', f'"{uid}_glass_gate", ["scharf_boot"]')
    swap(f'"{uid}_heater_wires", ["CarBody"]', f'"{uid}_gate_wires", ["scharf_boot"]')
    place = re.search(rf'\["{uid}_gate", \["scharf_boot"\], \[\], (\{{"pos".*?\}}\}})\]', main)[1]
    at = main.index(f'\t        {{"deformGroup":"scharf_glass_rear"')
    door = looks.glass["door"]
    main = main[:at] + "".join(f'\t        {finish.breaking_row(f"{uid}_glass_q{s}", f"scharf_glass_q{s}", door, looks.gone, place)}\n' for s in "lr") + main[at:]
    # A few surfaces for other cars to run into.
    t = lambda *k: f'\t\t\t["{NAME}_{k[0]}", "{NAME}_{k[1]}", "{NAME}_{k[2]}"],'
    faces = []
    for a, b, c in (("sa", "ba", "ca"), ("sa", "sb", "ba"), ("sb", "bb", "ba"), ("sb", "sc", "bb"), ("sc", "bc", "bb"), ("sc", "da", "bc"), ("da", "db", "bc"), ("db", "dc", "bc"),
                    ("ra1", "rb1", "sa"), ("rb1", "sb", "sa"), ("rb1", "rc1", "sb"), ("rc1", "sc", "sb")):
        faces += [t(a + "l", c + "l", b + "l"), t(a + "r", b + "r", c + "r")]
    g = "scharf_boot"
    faces += [f'\t\t\t["{g}_{a}", "{g}_{b}", "{g}_{c}"],' for a, b, c in ("aco", "aog", "gop", "gpj", "jpb", "pdb", "ceo", "ofp", "oef", "pfd")]
    at = main.rindex('{"dragCoef":0}')
    at = main.rindex("\n", 0, at) + 1
    main = main[:at] + "\n".join(faces) + "\n" + main[at:]
    return "{\n\t" + main + "\n}\n", table[0], mesh


def look(uid, text):
    """The trim packages of the estate: the sedan's, with chrome around other windows."""
    out = []
    for kind, name in (("standard", "touring"), ("1986", "touring_1986")):
        at = text.index(f'"scharf_look_{kind}_{uid}"')
        part = text[at:text.index("\n\t}", at) + 3]
        for a, b in ((f"scharf_look_{kind}_{uid}", f"scharf_look_{name}_{uid}"), ('"slotType": "scharf_look"', '"slotType": "scharf_look_touring"'), (f'"{uid}_look_CarBody"', f'"{uid}_look_CarBody_touring"')):
            if part.count(a) != 1:
                raise SystemExit(f"patch failed: estate trim, {a}")
            part = part.replace(a, b)
        part = re.sub(rf'\t*\["{uid}_look_plate".*\n', "", part)     # the tailgate has its own
        out.append(part)
    return "{\n\t" + ",\n\t".join(out) + "\n}\n"
