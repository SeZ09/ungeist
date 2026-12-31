"""Seats, modelled anew: sewn cushions with ribbed houndstooth, bolsters and piping, on rails with a recliner
and a height lever; and the trim beside the rear backrest that the export left open.

A cushion is a grid: rows run along its spine (up the back, or forward along the seat), columns around it.
Heights are measured from the insert, towards the person sitting.
"""
import math

import numpy as np

import solid
from solid import loft, mix
from vectors import cross, unit

MIDDLE = 34.45                                              # of a front seat
HALF = 22.6
RIB = 5.6                                                   # width of a rib in the insert
# (y, z) of the insert, and there: height of the bolsters, half width of the seat, thickness
BACK = [((-5.4, 26), 7.2, 22.6, 13.0), ((-6.6, 30), 7.5, 22.6, 13.4), ((-9.4, 38), 8.6, 22.6, 14.0), ((-12.5, 46), 9.8, 22.7, 13.0), ((-16.4, 54), 9.0, 22.7, 11.4),
        ((-19.1, 62), 6.6, 22.4, 10.8), ((-20.4, 70), 4.4, 21.4, 11.2), ((-21.4, 77.6), 2.6, 19.8, 11.0)]
SEAT = [((-15, 29.4), 6.0, 22.6, 8.0), ((-5, 27.8), 5.6, 22.6, 6.4), ((5, 26.9), 4.6, 22.7, 5.6), ((13, 29.4), 5.6, 22.8, 8.0),
        ((21, 32.5), 5.6, 22.8, 10.6), ((29, 34.8), 4.4, 22.7, 11.8), ((36.6, 35.7), 2.6, 22.4, 11.0)]
# The sport seat: wings round the ribs and the thighs, a narrower insert.
SPORT_BACK = [((-5.4, 26), 8.4, 23.4, 13.0), ((-6.6, 30), 9.6, 23.8, 13.4), ((-9.4, 38), 12.6, 24.2, 14.0), ((-12.5, 46), 14.4, 24.4, 13.0), ((-16.4, 54), 13.8, 24.4, 11.4),
              ((-19.1, 62), 10.6, 24.0, 10.8), ((-20.4, 70), 7.2, 22.6, 11.2), ((-21.4, 77.6), 3.4, 19.4, 11.0)]
SPORT_SEAT = [((-15, 29.4), 7.4, 22.9, 8.0), ((-5, 27.8), 7.8, 23.1, 6.4), ((5, 26.9), 8.0, 23.4, 5.6), ((13, 29.4), 9.2, 23.6, 8.0),
              ((21, 32.5), 9.2, 23.6, 10.6), ((29, 34.8), 7.4, 23.3, 11.8), ((36.6, 35.7), 4.0, 22.4, 11.0)]
REAR_MIDDLE, REAR_HALF, REAR_INSERT = 34.7, 62.3, 13.8
REAR_BACK = [((-87.6, 26.5), 2.5, 0, 8.5), ((-90.5, 32), 2.5, 0, 9.0), ((-96.2, 42), 2.5, 0, 9.5), ((-99.6, 50), 2.9, 0, 10), ((-103.0, 58), 3.6, 0, 10), ((-105.4, 66), 3.4, 0, 10),
             ((-106.7, 74), 1.9, 0, 10.5), ((-107.3, 80.6), 1.1, 0, 10.4)]
REAR_SEAT = [((-104, 30), 1.6, 0, 8), ((-91, 29.8), 1.6, 0, 7.5), ((-82, 29.6), 2.0, 0, 7.3), ((-74, 32.2), 2.4, 0, 9.5), ((-66, 35.0), 2.4, 0, 12),
             ((-59, 36.9), 2.0, 0, 13.6), ((-53.0, 38.0), 1.3, 0, 13.4)]
ARMREST = 10.9                                              # half width of the recess it folds into
RECESS = (50.0, 74.5)


class Spine:
    """The insert's line in the side view with everything that changes along it, smoothly."""

    def __init__(self, table, up):
        self.points = np.array([p for p, *_ in table], float)
        d = np.linalg.norm(np.diff(self.points, axis=0), axis=1)
        self.s = np.concatenate([[0], np.cumsum(d)])
        self.length, self.up = self.s[-1], up
        self.values = np.array([v for _, *v in table], float)

    def _at(self, table, s):
        i = int(np.clip(np.searchsorted(self.s, s) - 1, 0, len(self.s) - 2))
        a, b = max(i - 1, 0), min(i + 2, len(self.s) - 1)
        h = self.s[i + 1] - self.s[i]
        t = (s - self.s[i]) / h
        m0 = (table[i + 1] - table[a]) / (self.s[i + 1] - self.s[a]) * h
        m1 = (table[b] - table[i]) / (self.s[b] - self.s[i]) * h
        return (2 * t ** 3 - 3 * t * t + 1) * table[i] + (t ** 3 - 2 * t * t + t) * m0 + (3 * t * t - 2 * t ** 3) * table[i + 1] + (t ** 3 - t * t) * m1

    def __call__(self, s):
        """Point, direction towards the sitter, values."""
        e, over = 0.6, max(0, s - self.length)
        s = min(s, self.length)
        a, b = self._at(self.points, max(0, s - e)), self._at(self.points, min(self.length, s + e))
        t = (b - a) / np.linalg.norm(b - a)
        n = np.array([t[1], -t[0]]) if self.up else np.array([-t[1], t[0]])
        return self._at(self.points, s) + t * over, n, self._at(self.values, s), t


def skin(grid, mats, uvs):
    """Triangles over a grid that is closed around its columns, with smooth normals pointing outwards."""
    P = np.array(grid, float)
    n, m = P.shape[:2]
    Q = np.concatenate([P, P[:, :1]], axis=1)
    U = np.array(uvs, float)
    f = np.cross(Q[1:, 1:] - Q[:-1, :-1], Q[1:, :-1] - Q[:-1, 1:])
    volume = np.einsum("ijk,ijk->", f, (Q[1:, 1:] + Q[:-1, :-1]) / 2 - P.mean(axis=(0, 1)))
    if volume < 0:
        f = -f
    N = np.zeros_like(P)
    for di in (0, 1):
        for dk in (0, 1):
            N[di:n - 1 + di] += np.roll(f, dk, axis=1)
    size = np.linalg.norm(N, axis=2, keepdims=True)
    N = np.where(size > 1e-9, N / np.maximum(size, 1e-9), [0, 0, 1])
    out = []
    corner = lambda i, k: (tuple(P[i, k % m]), tuple(N[i, k % m]), tuple(U[i, k]))
    for i in range(n - 1):
        for k in range(m):
            q = [corner(i, k), corner(i, k + 1), corner(i + 1, k + 1), corner(i + 1, k)]
            if volume < 0:
                q = q[::-1]
            for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                if np.linalg.norm(np.cross(np.subtract(t[1][0], t[0][0]), np.subtract(t[2][0], t[0][0]))) > 1e-6:
                    out.append((mats(i, k % m), list(t)))
    return out


def ribs(s, start, end, deep=1.05):
    """Padded ribs across the insert."""
    count = max(1, round((end - start) / RIB))
    t = (s - start) / (end - start) * count
    return deep * (abs(math.sin(math.pi * t)) ** 0.55 - 1) if 0 <= t <= count else 0


def rows(spine, start, end, cap):
    """Where the grid has rows: close together at the ribs' seams and at the end of the insert."""
    count = max(1, round((end - start) / RIB))
    out = {0.0, spine.length, start / 2, end + 0.35, end + 0.9, end + 1.8, (end + 1.8 + spine.length) / 2}
    for i in range(count):
        for t in (0, 0.06, 0.16, 0.32, 0.5, 0.68, 0.84, 0.94):
            out.add(start + (end - start) * (i + t) / count)
    out.add(end)
    for k in range(1, 6):                                   # the insert's rounded corners
        out.add(end - CORNER * (1 - math.sin(math.pi / 2 * k / 6)))
    return sorted(round(s, 4) for s in out if s <= spine.length) + [spine.length + cap * math.sin(math.radians(a)) for a in (12, 25, 38, 51, 64, 75, 84, 90)]


CORNER = 3.2


def tuck(s, end):
    """How far the insert's side seam has moved in at its rounded corner."""
    t = s - (end - CORNER)
    return 0 if t <= 0 else CORNER - math.sqrt(max(0, CORNER ** 2 - min(t, CORNER) ** 2))


def seam(d):
    return -0.55 * math.exp(-(d / 0.42) ** 2)


FINE = (0, 0.03, 0.08, 0.17, 0.32, 0.5)


def spread(a, b, stops):
    return [a + (b - a) * t for t in stops]


EVEN = (*FINE, *(1 - t for t in FINE[-2::-1]))              # close together at both ends


def build(looks, spine, table, start, end, middle, deep_cap=None):
    """table(s, values) -> list of (u, height, material key) from the right to the left, then the back; plus the seam columns."""
    base, _, (_, _, thick), _ = spine(spine.length)
    cap = thick / 2
    grid, uvs, kinds, seams = [], [], [], []
    for s in rows(spine, start, end, cap):
        c, n, values, t = spine(s)
        inner = min(s, spine.length)
        ring, at = table(inner, values)
        ring = [list(p) for p in ring]
        over = 0
        if s > spine.length:
            over = math.sqrt(max(0, 1 - ((s - spine.length) / cap) ** 2))
            mid = -values[2] / 2
            wide = max(abs(p[0]) for p in ring)
            for p in ring:
                p[1] = mid + (p[1] - mid) * over ** 0.9
                p[0] *= 1 - cap * 0.75 * (1 - over) / wide
        row, uv, run = [], [], 0
        for i, (u, w, _) in enumerate(ring):
            row.append((middle + u, c[0] + w * n[0], c[1] + w * n[1]))
        lengths = [0]
        for a, b in zip(row, row[1:] + row[:1]):
            lengths.append(lengths[-1] + math.dist(a, b))
        half = lengths[at[len(at) // 2]] if at else 0
        grid.append(row)
        # The cloth is cut straight: its pattern follows the seat's own width, everything else the way around.
        uvs.append([((ring[k % len(ring)][0]) / 25 if ring[k % len(ring)][2] == "check" else (lengths[k] - half) / 18, s / (25 if ring[k % len(ring)][2] == "check" else 18)) for k in range(len(ring) + 1)])
        kinds.append([p[2] for p in ring])
        seams.append((s, [tuple(q + 0.42 * e for q, e in zip(row[k], (0, *n))) for k in at], at))
    mat = {"check": looks.check, "suede": looks.suede, "hide": looks.hide}
    return grid, uvs, kinds, seams, mat


def sewn(looks, spine, table, start, end, middle, inserts):
    """The cushion with piping round its inserts. inserts: pairs of seam columns, by their place in the table's list."""
    grid, uvs, kinds, seams, mat = build(looks, spine, table, start, end, middle)
    out = []
    # A cell is cloth if it lies between two seams of an insert, within the insert's length.
    spans = [(seams[0][2][a], seams[0][2][b]) for a, b in inserts]
    where = [s for s, _, _ in seams]
    cloth = lambda i, k: any(a <= k < b for a, b in spans) and start - 1e-3 <= where[i] and where[i + 1] <= end + 1e-3
    U = [[*r] for r in uvs]
    flat = []
    m = len(grid[0])
    # Two coordinate sets: one for cloth, one for velour; the cells of each take their own.
    for want in (True, False):
        if want:
            use = [[((grid[i][k % m][0]) / 25, where[i] / 25) for k in range(m + 1)] for i in range(len(grid))]
        else:
            use = uvs
        some = skin(grid, lambda i, k: ("in" if cloth(i, k) else "out"), use)
        flat += [(mat["check"] if want else mat["suede"], t) for what, t in some if (what == "in") == want]
    out += flat
    for a, b in inserts:
        left = [p[a] for s, p, _ in seams if start <= s <= end]
        right = [p[b] for s, p, _ in seams if start <= s <= end]
        i = where.index(round(end, 4))
        ka, kb = seams[i][2][a], seams[i][2][b]
        lift = solid.sub(seams[i][1][a], grid[i][ka])
        over = [tuple(q + e for q, e in zip(grid[i][k], lift)) for k in range(ka, kb + 1)]
        path = left + over[1:-1] + right[::-1]
        path = [p for j, p in enumerate(path) if not j or math.dist(p, path[j - 1]) > 0.25]
        out += cord(looks.nappa, path, 0.3)
    return out


def cord(mat, path, r, sides=7):
    """Piping: a thin round cord along a line."""
    rings, side = [], None
    for i, p in enumerate(path):
        d = unit(solid.sub(path[min(i + 1, len(path) - 1)], path[max(0, i - 1)]))
        side = unit(cross(d, (0.1, 0.9, 0.4))) if side is None else unit(solid.sub(side, tuple(np.dot(side, d) * c for c in d)))
        v = cross(d, side)
        rings.append([tuple(c + r * (math.cos(a) * m + math.sin(a) * q) for c, m, q in zip(p, side, v)) for a in (2 * math.pi * k / sides for k in range(sides))])
    return loft(mat, rings)


def smooth(points, stops):
    """Points on a curve through (u, w) control points, by share of its number of spans."""
    line = solid.curve([(*p, 0) for p in points], 8)
    return [line[min(len(line) - 1, round(t * (len(line) - 1)))][:2] for t in stops]


BOLSTER = [i / 22 for i in range(23)]


def front_table(insert, start, end):
    def table(s, values):
        high, half, thick = values
        half = max(half, 10)
        edge = insert - tuck(s, end) if s <= end else insert - CORNER + min(CORNER, (s - end) * 0.5)
        inside = s <= end + 1e-6
        ring, at = [], []
        rise = [(edge, 0), (edge + 0.22 * (half - edge), 0.34 * high), (edge + 0.52 * (half - edge), 0.86 * high), (half - 2.5, high), (half - 0.7, high - 1.1),
                (half, high - 3.2), (half + 0.1, high * 0.3 - thick * 0.4), (half - 0.7, 2.2 - thick), (half - 3.2, 0.1 - thick)]
        curve = smooth(rise, BOLSTER)
        cross_seam = seam(s - end)

        def height(u):
            w = ribs(s, start, end) if inside and s >= start else 0
            return w * (1 - (abs(u) / edge) ** 10) + 0.35 * (u / edge) ** 2 - 0.35
        right = [(u, w - 0.0, "suede") for u, w in curve][::-1]
        ring = [(u, w, k) for u, w, k in right[:-1]]
        # a stitched groove where the bolster's front meets its side
        out = []
        for i, (u, w, k) in enumerate(ring):
            out.append((u, w, k))
        at.append(len(out))
        for u in spread(edge, -edge, EVEN):
            out.append((u, height(u) + seam(abs(u) - edge) * (1 if inside else 0.25) + cross_seam, "check"))
        at.append(len(out) - 1)
        out += [(-u, w, "suede") for u, w in curve[1:]]
        back = half - 3.2
        for t in (0.35, 0.7):
            out.append((-back * (1 - t), -thick - 0.5 * t, "suede"))
        out.append((0, -thick - 0.6, "suede"))
        for t in (0.7, 0.35):
            out.append((back * (1 - t), -thick - 0.5 * t, "suede"))
        # start at the back, so that the texture's seam is out of sight
        return out, at
    return table


def rear_table(start, end, recess=None):
    """The bench: two inserts, a plain middle with the armrest's recess."""
    def table(s, values):
        high, _, thick = values
        narrow = tuck(s, end) if s <= end else CORNER - min(CORNER, (s - end) * 0.5)
        inside = s <= end + 1e-6
        half = REAR_HALF
        a, b = REAR_MIDDLE - REAR_INSERT + narrow, REAR_MIDDLE + REAR_INSERT - narrow
        deep = recess and recess[0] < s < recess[1]
        edge = smooth([(half - 3, high), (half - 0.9, high - 0.9), (half, high - 3), (half, -thick * 0.5), (half - 0.8, 1.8 - thick), (half - 3, -thick)], [i / 9 for i in range(10)])
        bulge = lambda t: high * min(1, max(0, t)) ** 0.0 if t >= 1 else high * math.sin(math.pi / 2 * max(0, t)) ** 0.8
        cross_seam = seam(s - end)
        out, at = [(u, w, "suede") for u, w in edge[::-1]], []

        def half_way(sign):
            """From the middle outwards."""
            line = []
            if recess:
                line += [(u, (-5.6 if deep else high), "suede") for u in (0, 5, ARMREST - 0.05)]
                line += [(ARMREST + 0.05, high - (0.5 if deep else 0), "suede"), (ARMREST + 0.8, high, "suede")]
                first = ARMREST + 0.8
            else:
                line += [(u, high + 0.35 - 0.35 * (u / 12) ** 2, "suede") for u in (0, 3, 6, 9)]
                first = 9
            line += [(first + (a - first) * t, bulge((a - (first + (a - first) * t)) / 4.6), "suede") for t in (0.25, 0.5, 0.7, 0.85, 0.95)]
            start_insert = len(line)
            for u in spread(a, b, EVEN):
                x = (u - (a + b) / 2) / ((b - a) / 2)
                w = (ribs(s, start, end) * (1 - abs(x) ** 10) if inside and s >= start else 0) + 0.3 * x * x - 0.3
                line.append((u, w + (seam(u - a) + seam(b - u)) * (1 if inside else 0.25) + cross_seam, "check"))
            stop_insert = len(line) - 1
            line += [(b + (half - 3 - b) * t, bulge((half - 3 - b) * t / 4.6), "suede") for t in (0.06, 0.18, 0.35, 0.6, 0.85)]
            return [(sign * u, w, k) for u, w, k in line], start_insert, stop_insert
        right, i, j = half_way(1)
        left, p, q = half_way(-1)
        n = len(out) + len(right)
        at = [n - 1 - j, n - 1 - i, n - 1 + p, n - 1 + q]
        out += right[::-1] + left[1:]
        out += [(-u, w, "suede") for u, w in edge]
        out += [(u, -thick - 0.3, "suede") for u in (-40, -20, 0, 20, 40)]
        return out, at
    return table


def nearest_s(spine, axis, value):
    """Where along the spine its middle is at this height (1) or this far forward (0)."""
    if not hasattr(spine, "table"):
        s = np.linspace(0, spine.length, 400)
        spine.table = s, np.array([spine(x)[0] for x in s])
    s, middle = spine.table
    return float(s[int(np.argmin(np.abs(middle[:, axis] - value)))])


def height_to_s(spine, z):
    return nearest_s(spine, 1, z)


def forward_to_s(spine, y):
    return nearest_s(spine, 0, y)


OLD = [((-57.6, -33.6, 20.5), (-11.2, 43, 84)), ((11.2, -33.6, 20.5), (57.6, 43, 84)), ((-63, -119, 21.5), (63, -45.5, 86.5))]
OLD_HINGES = [((-59, -20.5, 22), (-10, 0, 41)), ((10, -20.5, 22), (59, 0, 41))]


def remove(body):
    """The export's seats, one piece each, and the plastic covers at their hinges."""
    seats = [p for p in body.pieces if len(p) in (3670, 7206) and any(body.inside(p, *b) for b in OLD)]
    covers = [p for p in body.pieces if len(p) == 1440 and any(body.inside(p, *b) for b in OLD_HINGES)]
    if (len(seats), len(covers)) != (3, 4):
        raise SystemExit(f"patch failed: seats {len(seats)}, hinge covers {len(covers)}")
    body.gone.update(r for p in seats + covers for r in p)
    # The front belts lay loose on the seats, led by a bracket on the shoulder.
    belts = [p for p in body.pieces if len(p) in (102, 144, 246, 540) and any(body.inside(p, (min(s * 46.5, s * 55.2), -30.5, 27), (max(s * 46.5, s * 55.2), -4, 91)) for s in (-1, 1))]
    if len(belts) != 8:
        raise SystemExit(f"patch failed: front belts {len(belts)}")
    body.gone.update(r for p in belts for r in p)


def fittings(body):
    """What belongs to the seats and goes with them: rear belts, buckles, the armrest. The export's thin posts of the head restraints go for good."""
    near = [p for p in body.pieces if p[0] not in body.gone and body.inside(p, (-64, -125, 25), (64, 5, 100))]
    posts = [p for p in near if len(p) == 64 and body.inside(p, (-64, -125, 74), (64, 5, 100))]
    rest = [p for p in near if p not in posts and (body.inside(p, (-64, -125, 25), (64, -70, 100)) or len(p) == 846)]
    if (len(posts), len(rest)) != (8, 13):
        raise SystemExit(f"patch failed: seat fittings {len(posts), len(rest)}")
    body.gone.update(r for p in posts for r in p)
    return body.take([r for p in rest for r in p])


def buckle(chairs, s):
    """The middle of the red button of a front buckle."""
    red = [p for m, t in chairs if "_red_" in m for p, _, _ in t if p[0] * s > 0 and p[1] > -30]
    if not red:
        raise SystemExit("patch failed: front buckles")
    return tuple((min(p[i] for p in red) + max(p[i] for p in red)) / 2 for i in (0, 1)) + (max(p[2] for p in red),)


def belt(looks, line, s, belts):
    """A front belt at rest: from the reel at the foot of the B-pillar up through the loop at the top and down again
    to its anchor on the sill, the tongue half way. line: the pillar's inner face, from the bottom up."""
    def at(z, off=0.0, y=0.0):
        z0 = min(max(z, line[0][2]), line[-1][2])
        a, b = next((a, b) for a, b in zip(line, line[1:]) if a[2] <= z0 <= b[2])
        p = mix(a, b, (z0 - a[2]) / (b[2] - a[2]))
        return p[0] - s * off, p[1] + y, z
    top, out = min(line[-1][2] - 9, 92.0), []

    cloth, plastic, metal = (belts.mats[s, m, 0] for m in (looks.belt, looks.satin, looks.zinc))

    def strap(points, wide, mat=looks.belt):
        rings = []
        for z, off, y in points:
            (x, c, _), h = at(z, off, y), wide / 2
            ring = [(x, c + h, z), (x - s * 0.13, c + h, z), (x - s * 0.13, c - h, z), (x, c - h, z)]
            rings.append(ring[::s])
        return loft(mat, rings, smooth=False)
    out += strap([(36, 1.6, 0.6), (50, 1.1, 0.6), (70, 0.9, 0.4), (top, 1.5, 0)], 4.7)
    out += strap([(21.4, 2.4, -1.5), (30, 2.7, -1.0), (50, 2.1, -0.4), (70, 1.9, 0), (top, 2.3, 0)], 4.7, cloth)
    belts.ends[s] = at(top - 0.6, 2.3), at(21.4, 2.4, -1.5)
    # the loop: a moulded cover with a slot, on a chrome bolt
    c = at(top + 1.2, 1.7)
    loop = [(c[0], c[1] + 3.6 * math.cos(a), c[2] + 1.6 * math.sin(a) + 0.7 * math.cos(a) ** 2) for a in (2 * math.pi * k / 24 for k in range(24))]
    out += solid.hose(looks.satin, loop + loop[:1], 0.55, 8, 1)
    out += solid.lathe(looks.satin, at(top + 4.6, 0.2), (-s, 0, 0), [(2.6, -0.5), (2.6, 1.1), (2.2, 1.6), None, (1.3, 1.6), (1.2, 1.9), (0, 2.0)], 28)
    out += solid.hose(looks.satin, [at(top + 3.6, 1.3), at(top + 2.4, 1.7)], 1.0, 10, 2)
    # tongue and its stop
    z = 57.0
    c = at(z, 2.4)
    out += solid.case(plastic, (min(c[0] - 0.75, c[0] + 0.75), c[1] - 3.1, z - 1.3), (max(c[0] - 0.75, c[0] + 0.75), c[1] + 3.1, z + 1.0), r=0.6, edge=0.3)
    c = at(z - 3.2, 2.5)
    out += solid.case(metal, (c[0] - 0.14, c[1] - 1.25, z - 5.0), (c[0] + 0.14, c[1] + 1.25, z - 1.2), r=0.12, edge=0.08)
    c = at(z - 9, 2.2)
    out += solid.lathe(plastic, c, (-s, 0, 0), [(0.75, 0), (0.7, 0.25), (0, 0.32)], 14)
    # reel cover and anchor
    c = at(27.5, 1.5)
    out += solid.case(looks.vinyl, (c[0] - 2.2, c[1] - 3.9, 20.8), (c[0] + 1.6, c[1] + 4.3, 36.6), r=1.2, edge=0.7)
    c = at(21.6, 3.4, -1.2)
    return out + solid.lathe(looks.zinc, c, (-s, 0, 0), [(1.3, -0.4), (1.3, 0.3), None, (0.9, 0.3), (0.8, 0.9), (0, 0.95)], 18)


def bench(looks):
    back, seat = Spine(REAR_BACK, True), Spine(REAR_SEAT, False)
    a, b = height_to_s(back, 28.2), height_to_s(back, 78.0)
    recess = (height_to_s(back, RECESS[0]), height_to_s(back, RECESS[1]))
    out = sewn(looks, back, rear_table(a, b, recess), a, b, 0, [(0, 1), (2, 3)])
    a, b = forward_to_s(seat, -96), forward_to_s(seat, -56.5)
    return out + sewn(looks, seat, rear_table(a, b), a, b, 0, [(0, 1), (2, 3)])


def chair(looks, x, outside, shape=(BACK, SEAT, 12.6, 13.0)):
    """One front seat. outside: the side the door is on, -1 or 1."""
    back, seat = Spine(shape[0], True), Spine(shape[1], False)
    a, b = height_to_s(back, 27), height_to_s(back, 74.2)
    out = sewn(looks, back, front_table(shape[2], a, b), a, b, x, [(0, 1)])
    a, b = forward_to_s(seat, -9), forward_to_s(seat, 32.8)
    out += sewn(looks, seat, front_table(shape[3], a, b), a, b, x, [(0, 1)])
    return out + pocket(looks, back, x) + chassis(looks, x, outside)


def pocket(looks, back, x):
    """For maps, on the back of the backrest: hide, open at the top, with a piped edge."""
    def behind(u, z, off):
        c, n, (_, half, thick), _ = back(height_to_s(back, z))
        w = -thick - 0.6 + 0.6 * (abs(u) / 18) ** 2 - off
        return x + u, c[0] + w * n[0], c[1] + w * n[1]
    us = [16.2 * math.sin(math.pi / 2 * i / 9) for i in range(-9, 10)]
    zs = [36 + 24 * j / 9 for j in range(10)]
    slack = lambda i, j: 0.15 + (0.35 + 1.5 * (j / 9) ** 1.6) * max(0, 1 - (abs(us[i]) / 16.2) ** 4) ** 0.5
    rings = [[behind(u, z, slack(i, j)) for i, u in enumerate(us)] for j, z in enumerate(zs)]
    front = loft(looks.hide, rings, closed=False)
    if front[0][1][0][1][1] > 0:
        rings = [r[::-1] for r in rings]
        front = loft(looks.hide, rings, closed=False)
    deep = [behind(u, 53, 0.05) for u in (us if rings[-1][0][0] < rings[-1][-1][0] else us[::-1])]
    lining = loft(looks.dark, [deep, rings[-1]], closed=False)
    if lining[0][1][0][1][1] < 0:
        lining = loft(looks.dark, [deep[::-1], rings[-1][::-1]], closed=False)
    sides = [[r[k] for r in rings] for k in (0, -1)]
    return front + lining + cord(looks.nappa, rings[-1], 0.32) + cord(looks.nappa, sides[0][::-1] + rings[0][1:-1] + sides[1], 0.22)


RAILS = 17.2


def chassis(looks, x, outside):
    """Rails, plinth, a cover over the hinge with the recliner's wheel, the height lever and the handle for sliding."""
    out = []
    for s in (-1, 1):
        rail = [(-1.9, 0), (1.9, 0), (1.9, 1.5), (1.2, 2.3), (-1.2, 2.3), (-1.9, 1.5)]
        rings = [[(x + s * 15.5 + a, y, RAILS + b) for a, b in rail] for y in (36.0, -21.0)]
        out += loft(looks.zinc, rings, smooth=False) + solid.disc(looks.zinc, rings[-1]) + solid.disc(looks.zinc, rings[0][::-1])
    out += solid.case(looks.vinyl, (x - 19.6, -12, 19.0), (x + 19.6, 34.5, 23.4), r=3, edge=0.8)
    for side in (-1, 1):
        face = x + side * 23.2                              # just outside the cushion
        out += valance(looks, face, side, outside == side)
    # recliner: a ribbed wheel on the door side
    c, axis = (x + outside * 24.6, -10.2, 30.6), (outside, 0, 0)
    out += solid.lathe(looks.satin, c, axis, [(3.5, -0.6), (3.75, -0.3), (3.8, 0.2), (3.8, 1.2), (3.6, 1.6), None, (2.9, 1.75), (2.5, 1.45), None, (2.5, 1.45), (0, 1.35)], 36)
    for k in range(24):                                     # grip
        a = 2 * math.pi * k / 24
        p = lambda r, d: (c[0] + outside * d, c[1] + r * math.cos(a), c[2] + r * math.sin(a))
        out += solid.hose(looks.satin, [p(3.78, -0.1), p(3.78, 0.6), p(3.78, 1.3)], 0.20, 6, 1)
    # height lever, ahead of it
    pivot = (x + outside * 24.4, 6.0, 25.6)
    out += solid.lathe(looks.satin, pivot, axis, [(1.5, -0.4), (1.6, 0), (1.6, 0.7), (1.35, 1.0), (0, 1.05)], 24)
    line = [(pivot[0] + outside * 0.5, 6.0, 25.6), (pivot[0] + outside * 0.7, 10, 26.0), (pivot[0] + outside * 0.7, 15, 26.6), (pivot[0] + outside * 0.5, 18.6, 27.6)]
    out += solid.hose(looks.satin, line, 0.62, 10, 5)
    # bar for sliding, under the front edge
    bar = [(x - 13.5, 33.5, 22.0), (x - 13, 39.0, 21.6), (x - 9, 41.2, 21.6), (x + 9, 41.2, 21.6), (x + 13, 39.0, 21.6), (x + 13.5, 33.5, 22.0)]
    return out + solid.hose(looks.steel, bar, 0.45, 10, 5)


def valance(looks, face, side, wide):
    """The moulded cover along the seat's foot, rising over the hinge of the backrest."""
    line = [(33.5, 21.0), (34.0, 24.0), (31.5, 25.6), (14, 26.2), (3, 27.0), (-3.5, 30.5), (-6.5, 35.2), (-10.4, 37.2), (-14.6, 35.6), (-16.8, 31.0), (-17.2, 25.0), (-16.6, 21.0)]
    line = [p[:2] for p in solid.curve([(*p, 0) for p in line], 5)]
    middle = (6, 25.5)
    pull = lambda p, d: (p[0] + (middle[0] - p[0]) * d / 20, p[1] + (25.0 - p[1]) * d / 8)
    rings = [[(face + side * o, *pull(p, d)) for p in line] for o, d in ((-2.2, 0), (0.5, 0), (0.95, 0.25), (1.15, 0.8))]
    rings = [r if side < 0 else r[::-1] for r in rings]
    cap = solid.disc(looks.vinyl, rings[-1], (rings[-1][0][0], -5, 25.2))
    if cap[0][1][0][1][0] * side < 0:
        cap = [(m, [(p, (side, 0, 0), uv) for p, _, uv in q[::-1]]) for m, q in cap]
    return outward(loft(looks.vinyl, rings), side) + cap


def outward(tris, side):
    """Flip a closed skin whose normals point inwards."""
    c = [sum(p[i] for _, t in tris for p, _, _ in t) / (3 * len(tris)) for i in range(3)]
    s = sum(sum(n[i] * (p[i] - c[i]) for i in (1, 2)) for _, t in tris for p, n, _ in t)
    return tris if s > 0 else [(m, [(p, tuple(-x for x in n), uv) for p, n, uv in t[::-1]]) for m, t in tris]


def quarter(looks, line, s):
    """Velour between the rear door's opening and the backrest: the export showed the bare boot there.
    line: the opening's rear edge, from the wheel arch upwards. s: which side."""
    back = Spine(REAR_BACK, True)

    def seat(z):
        c, n, (high, _, thick), _ = back(height_to_s(back, min(max(z, 33), 80.5)))
        return s * (REAR_HALF - 1.5 - 2.5 * min(1, max(0, (z - 66) / 8))), c[0] - (thick * 0.72) * n[0], z
    rings = []
    for p in (p for p in line if p[2] < 83):
        q = seat(min(p[2], 77) + 1.5)
        up = min(1, max(0, (p[2] - 76) / 8))                # above the shelf it follows the pillar and runs out
        q = mix(q, (p[0] - s * 0.6, p[1] - 5.0, p[2] - 2.0), up * up * (3 - 2 * up))
        soft = lambda t: tuple(c + e for c, e in zip(mix(p, q, t), (s * 3.2 * (1 - up) * math.sin(math.pi * t), 0, 0)))
        rings.append([soft(t) for t in (0, 0.12, 0.3, 0.5, 0.7, 0.88, 1)])
    out = loft(looks.suede, rings, closed=False)
    if sum(t[0][1][0] for _, t in out) * s < 0:
        out = loft(looks.suede, [r[::-1] for r in rings], closed=False)
    return out


def front(looks):
    return [t for s in (-1, 1) for t in chair(looks, s * MIDDLE, s)]


def sport(looks):
    return [t for s in (-1, 1) for t in chair(looks, s * MIDDLE, s, (SPORT_BACK, SPORT_SEAT, 11.2, 11.8))]
