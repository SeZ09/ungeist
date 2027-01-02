"""Shapes for modelled parts: lofts, rings, holes, and lettering drawn as real geometry so that it stays sharp.

Triangles are (material, [(point, normal, uv)] * 3), anticlockwise seen from outside.
"""
import math

from vectors import cross, dot, unit

sub = lambda a, b: tuple(p - q for p, q in zip(a, b))
mix = lambda a, b, t: tuple(p + (q - p) * t for p, q in zip(a, b))


def loft(mat, rings, closed=True, smooth=True):
    """Skin over rings of equal length. Rings run anticlockwise seen from the side the loft moves towards.
    A ring may be (points, material) to change the material from there on; None starts a sharp edge."""
    out, run, last = [], [], None

    def flush():
        if len(run) < 2:
            return
        count = len(run[0][0])
        wrap = count if closed else count - 1
        faces = {}
        for i in range(len(run) - 1):
            for k in range(wrap):
                j = (k + 1) % count
                a, b, c, d = run[i][0][k], run[i][0][j], run[i + 1][0][j], run[i + 1][0][k]
                n = cross(sub(c, a), sub(d, b))
                faces[i, k] = n if dot(n, n) > 1e-16 else None
        known = {}

        def normal(i, k):
            if (i, k) not in known:
                known[i, k] = corner(i, k)
            return known[i, k]

        def corner(i, k):
            near = [(i - di, (k - dk) % count if closed else k - dk) for di in (0, 1) for dk in (0, 1)]
            got = [unit(faces[f]) for f in near if faces.get(f)]
            total = (sum(g[0] for g in got), sum(g[1] for g in got), sum(g[2] for g in got)) if got else (0, 0, 1)
            return unit(total) if dot(total, total) > 1e-12 else got[0]
        for (i, k), n in faces.items():
            if not n:
                continue
            j = (k + 1) % count
            q = [(run[r][0][s], normal(r, s) if smooth else unit(n), (0, 0)) for r, s in ((i, k), (i, j), (i + 1, j), (i + 1, k))]
            for t in ([q[0], q[1], q[2]], [q[0], q[2], q[3]]):
                e = cross(sub(t[1][0], t[0][0]), sub(t[2][0], t[0][0]))
                if dot(e, e) > 1e-14:
                    out.append((run[i][1], t))
    for r in rings:
        if r is None:
            flush()
            run = run[-1:]
            continue
        if isinstance(r, tuple):
            r, mat = r
        run.append((r, mat))
    flush()
    return out


def disc(mat, ring, point=None):
    """A flat or slightly domed cap."""
    c = point or tuple(sum(v) / len(ring) for v in zip(*ring))
    return loft(mat, [ring, [c] * len(ring)])


def flat(mat, points, n):
    return [(mat, [(points[0], n, (0, 0)), (points[i], n, (0, 0)), (points[i + 1], n, (0, 0))]) for i in range(1, len(points) - 1)]


def sheet(outline, holes=()):
    """Triangles of a flat outline with holes, all given anticlockwise in the plane."""
    turn = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    loop = list(outline)
    for hole in sorted(holes, key=lambda h: -max(p[0] for p in h)):
        k = max(range(len(hole)), key=lambda i: hole[i][0])
        inner = [hole[(k - i) % len(hole)] for i in range(len(hole))]       # clockwise, from its rightmost point
        m = inner[0]

        def crosses(p):
            for a, b in zip(loop, loop[1:] + loop[:1]):
                if a != p and b != p and turn(m, p, a) * turn(m, p, b) < 0 and turn(a, b, m) * turn(a, b, p) < 0:
                    return True
            return False
        i = min((i for i, p in enumerate(loop) if p[0] >= m[0] and not crosses(p)), key=lambda i: math.dist(loop[i], m))
        loop = loop[:i + 1] + inner + [m] + loop[i:]
    out = []
    while len(loop) > 3:
        best = None
        for i in range(len(loop)):
            a, b, c = loop[i - 1], loop[i], loop[(i + 1) % len(loop)]
            if turn(a, b, c) <= 1e-9:
                continue
            if any(p not in (a, b, c) and turn(a, b, p) >= -1e-9 and turn(b, c, p) >= -1e-9 and turn(c, a, p) >= -1e-9 for p in loop):
                continue
            sides = [math.dist(a, b), math.dist(b, c), math.dist(c, a)]
            fat = turn(a, b, c) / max(sides) ** 2                          # avoid slivers
            if best is None or fat > best[0]:
                best = fat, i
            if fat > 0.35:
                break
        if best is None:                                                   # only straight corners left
            i = next((i for i in range(len(loop)) if abs(turn(loop[i - 1], loop[i], loop[(i + 1) % len(loop)])) <= 1e-9), None)
            if i is None:
                raise SystemExit("patch failed: triangulation")
            loop.pop(i)
            continue
        i = best[1]
        out.append((loop[i - 1], loop[i], loop[(i + 1) % len(loop)]))
        loop.pop(i)
    return out + ([tuple(loop)] if turn(*loop) > 1e-9 else [])


def circle(cx, cy, r, sides=72, start=90):
    return [(cx + r * math.cos(math.radians(start) + 2 * math.pi * i / sides), cy + r * math.sin(math.radians(start) + 2 * math.pi * i / sides))
            for i in range(sides)]


def rounded(x0, y0, x1, y1, r, steps=8):
    """Rounded rectangle, anticlockwise."""
    out = []
    for cx, cy, a in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270)):
        out += [(cx + r * math.cos(math.radians(a + 90 * i / steps)), cy + r * math.sin(math.radians(a + 90 * i / steps))) for i in range(steps + 1)]
    return out


def across(axis):
    """Two directions square to an axis, so that u x v = axis."""
    u = unit(cross((0, 0, 1) if abs(axis[2]) < 0.9 else (1, 0, 0), axis))
    return u, cross(axis, u)


def lathe(mat, centre, axis, profile, sides=24):
    """A turned part. profile: (radius, distance along the axis), or (.., .., material), None for a sharp edge; runs along the axis."""
    axis = unit(axis)
    u, v = across(axis)
    ways = [(math.cos(2 * math.pi * k / sides), math.sin(2 * math.pi * k / sides)) for k in range(sides)]

    def ring(p):
        pts = [tuple(c + p[1] * a + p[0] * (x * m + y * n) for c, a, m, n in zip(centre, axis, u, v)) for x, y in ways]
        return (pts, p[2]) if len(p) > 2 else pts
    return loft(mat, [p and ring(p) for p in profile])


def outward(tris):
    """A closed body with its faces towards the outside, whichever way it was drawn."""
    size = sum(p[0] * (q[1] * r[2] - q[2] * r[1]) - p[1] * (q[0] * r[2] - q[2] * r[0]) + p[2] * (q[0] * r[1] - q[1] * r[0]) for _, ((p, *_), (q, *_), (r, *_)) in tris)
    return tris if size > 0 else [(m, [(p, tuple(-c for c in n), uv) for p, n, uv in t[::-1]]) for m, t in tris]


def curve(points, steps=6):
    """A smooth line through the points."""
    ends = [mix(points[1], points[0], 1.5), *points, mix(points[-2], points[-1], 1.5)]
    out = []
    for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:]):
        for i in range(steps):
            t = i / steps
            out.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3)
                             for p, q, r, s in zip(a, b, c, d)))
    return out + [tuple(points[-1])]


def hose(mat, points, r, sides=12, steps=6, ribs=0.0):
    """A pipe along a smooth line, with closed ends; ribs makes it a bellows."""
    path = curve(points, steps)
    way = lambda i: unit(sub(path[min(len(path) - 1, i + 1)], path[max(0, i - 1)]))
    u, _ = across(way(0))
    rings = []
    for i, p in enumerate(path):
        d = way(i)
        u = unit(sub(u, tuple(dot(u, d) * c for c in d)))
        v = cross(d, u)
        k = r + (ribs if i % 2 and 0 < i < len(path) - 1 else 0)
        rings.append([tuple(c + k * (math.cos(a) * m + math.sin(a) * n) for c, m, n in zip(p, u, v)) for a in (2 * math.pi * j / sides for j in range(sides))])
    return loft(mat, rings) + disc(mat, rings[-1]) + disc(mat, rings[0][::-1])


def case(mat, lo, hi, r=1.0, edge=0.5, steps=4):
    """A moulded box: rounded corners seen from above, soft edges."""
    ring = lambda inset, z: [(x, y, z) for x, y in rounded(lo[0] + inset, lo[1] + inset, hi[0] - inset, hi[1] - inset, max(0.05, r - inset), steps)]
    side = [ring(edge, lo[2]), ring(edge * 0.3, lo[2] + edge * 0.3), ring(0, lo[2] + edge), ring(0, hi[2] - edge), ring(edge * 0.3, hi[2] - edge * 0.3), ring(edge, hi[2])]
    return loft(mat, side) + disc(mat, side[-1]) + disc(mat, side[0][::-1])


def raised(mat, tris, n, high):
    """Flat lettering made solid: the sides reach down behind it."""
    seen = {}
    for _, t in tris:
        pts = [p for p, _, _ in t]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            k = frozenset(tuple(round(c, 3) for c in p) for p in (a, b))
            seen[k] = None if k in seen else (a, b)
    out = list(tris)
    for e in seen.values():
        if e and math.dist(*e) > 1e-4:
            a, b = e
            q = [a, tuple(c - high * m for c, m in zip(a, n)), tuple(c - high * m for c, m in zip(b, n)), b]
            out += flat(mat, q, unit(cross(sub(q[1], q[0]), sub(q[2], q[0]))))
    return out


# ---------------------------------------------------------------- lettering

def A(cx, cy, rx, ry, a, b, steps=None):
    steps = steps or max(3, int(abs(b - a) / 18))
    return [(cx + rx * math.cos(math.radians(a + (b - a) * i / steps)), cy + ry * math.sin(math.radians(a + (b - a) * i / steps)))
            for i in range(steps + 1)]


ROUND = lambda cx, cy, rx, ry: A(cx, cy, rx, ry, 0, 360)
# Centre lines of an even pen, one unit high: (width, strokes). A stroke that ends where it began is closed.
GLYPHS = {".": (.14, [[(.07, 0), (.07, .05)]]), 
    "0": (.58, [[(.58, .71), *A(.29, .71, .29, .29, 0, 180), *A(.29, .29, .29, .29, 180, 360), (.58, .71)]]),
    "1": (.32, [[(0, .74), (.25, 1), (.25, 0)]]),
    "2": (.58, [[*A(.29, .71, .28, .29, 165, -38), (.01, 0), (.58, 0)]]),
    "3": (.57, [[*A(.28, .75, .25, .25, 155, -90), (.2, .5)], [(.2, .52), *A(.28, .26, .29, .26, 90, -155)]]),
    "4": (.62, [[(.45, 0), (.45, 1), (0, .28), (.62, .28)]]),
    "5": (.57, [[(.53, 1), (.09, 1), (.04, .5), *A(.27, .32, .30, .32, 128, -150)]]),
    "6": (.58, [[(.44, 1), (.05, .44), *A(.29, .3, .29, .3, 155, 515)]]),
    "7": (.56, [[(0, 1), (.56, 1), (.19, 0)]]),
    "8": (.58, [ROUND(.29, .755, .245, .245), ROUND(.29, .26, .29, .26)]),
    "9": (.58, [[(.14, 0), (.53, .56), *A(.29, .7, .29, .3, -25, 335)]]),
    "A": (.7, [[(0, 0), (.35, 1), (.7, 0)], [(.12, .33), (.58, .33)]]),
    "B": (.58, [[(0, .52), (0, 1), (.3, 1), *A(.3, .76, .25, .24, 80, -80), (.3, .52), (0, .52)], [(.3, .52), *A(.3, .26, .28, .26, 80, -80), (.3, 0), (0, 0), (0, .52)]]),
    "C": (.62, [[*A(.32, .68, .32, .32, 25, 180), *A(.32, .32, .32, .32, 180, 335)]]),
    "E": (.5, [[(.5, 1), (0, 1), (0, 0), (.5, 0)], [(0, .52), (.44, .52)]]),
    "D": (.62, [[(0, 0), (0, 1), (.22, 1), *A(.22, .6, .40, .40, 85, 0), *A(.22, .4, .40, .40, 0, -85), (.22, 0), (0, 0)]]),
    "F": (.5, [[(.5, 1), (0, 1), (0, 0)], [(0, .52), (.42, .52)]]),
    "K": (.6, [[(0, 0), (0, 1)], [(.57, 1), (0, .40)], [(.2, .61), (.6, 0)]]),
    "L": (.48, [[(0, 1), (0, 0), (.48, 0)]]),
    "M": (.78, [[(0, 0), (0, 1), (.39, .3), (.78, 1), (.78, 0)]]),
    "V": (.66, [[(0, 1), (.33, 0), (.66, 1)]]),
    "z": (.42, [[(0, .67), (.42, .67), (0, 0), (.42, 0)]]),
    "G": (.66, [[*A(.33, .67, .33, .33, 30, 180), *A(.33, .33, .33, .33, 180, 350), (.66, .47), (.38, .47)]]),
    "H": (.6, [[(0, 0), (0, 1)], [(.6, 0), (.6, 1)], [(0, .52), (.6, .52)]]),
    "I": (.0, [[(0, 0), (0, 1)]]),
    "N": (.6, [[(0, 0), (0, 1), (.6, 0), (.6, 1)]]),
    "O": (.68, [ROUND(.34, .5, .34, .5)]),
    "P": (.56, [[(0, 0), (0, 1), (.3, 1), *A(.3, .74, .26, .26, 80, -80), (.3, .48), (0, .48)]]),
    "R": (.6, [[(0, 0), (0, 1), (.3, 1), *A(.3, .75, .26, .25, 80, -80), (.3, .5), (0, .5)], [(.3, .5), (.6, 0)]]),
    "S": (.58, [[*A(.29, .75, .26, .25, 25, 270), *A(.29, .25, .29, .25, 90, -155)]]),
    "T": (.6, [[(0, 1), (.6, 1)], [(.3, 1), (.3, 0)]]),
    "U": (.6, [[(0, 1), *A(.3, .3, .3, .3, 180, 360), (.6, 1)]]),
    "W": (.92, [[(0, 1), (.22, 0), (.46, .82), (.70, 0), (.92, 1)]]),
    "X": (.62, [[(0, 0), (.62, 1)], [(0, 1), (.62, 0)]]),
    "Z": (.56, [[(0, 1), (.56, 1), (0, 0), (.56, 0)]]),
    "-": (.34, [[(0, .48), (.34, .48)]]),
    "h": (.42, [[(0, 0), (0, 1)], [(0, .42), *A(.21, .42, .21, .25, 170, 0), (.42, 0)]]),
    "i": (.0, [[(0, 0), (0, .67)], [(0, .88), (0, .98)]]),
    "k": (.44, [[(0, 0), (0, 1)], [(.42, .67), (0, .26)], [(.15, .40), (.44, 0)]]),
    "l": (.0, [[(0, 0), (0, 1)]]),
    "m": (.74, [[(0, 0), (0, .67)], [(0, .45), *A(.185, .45, .185, .22, 170, 0), (.37, 0)], [(.37, .45), *A(.555, .45, .185, .22, 170, 0), (.74, 0)]]),
    "n": (.42, [[(0, 0), (0, .67)], [(0, .42), *A(.21, .42, .21, .25, 170, 0), (.42, 0)]]),
    "a": (.42, [ROUND(.21, .33, .21, .33), [(.42, .67), (.42, 0)]]),
    "b": (.42, [ROUND(.21, .33, .21, .33), [(0, 1), (0, 0)]]),
    "r": (.24, [[(0, 0), (0, .67)], [(0, .40), *A(.20, .42, .20, .24, 170, 80)]]),
    "x": (.4, [[(0, 0), (.4, .6)], [(0, .6), (.4, 0)]]),
    "/": (.34, [[(0, -.05), (.34, 1.05)]]),
    "°": (.24, [ROUND(.12, .86, .12, .12)]),
    " ": (.2, []),
}


def pen(mat, path, wide, at, normal, caps=True):
    """One stroke with mitred corners. at(x, y) -> point"""
    path = [p for i, p in enumerate(path) if i == 0 or math.dist(p, path[i - 1]) > 1e-6]
    closed = len(path) > 3 and math.dist(path[0], path[-1]) < 1e-6
    if closed:
        path = path[:-1]
    n = len(path)
    ways = [unit((path[(i + 1) % n][0] - path[i][0], path[(i + 1) % n][1] - path[i][1])) for i in range(n if closed else n - 1)]
    left, right = [], []
    for i, (x, y) in enumerate(path):
        before = ways[i - 1] if closed or i else ways[0]
        after = ways[i] if i < len(ways) else ways[-1]
        nx, ny = -(before[1] + after[1]), before[0] + after[0]
        size = math.hypot(nx, ny)
        nx, ny = (nx / size, ny / size) if size > 1e-6 else (-after[1], after[0])
        k = wide / 2 / max(0.62, nx * -after[1] + ny * after[0])
        if caps and not closed and i in (0, n - 1):         # square ends
            s = -1 if i == 0 else 1
            x, y = x + after[0] * wide / 2 * s, y + after[1] * wide / 2 * s
        left.append((x + nx * k, y + ny * k))
        right.append((x - nx * k, y - ny * k))
    out = []
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        out += flat(mat, [at(*right[i]), at(*right[j]), at(*left[j]), at(*left[i])], normal)
    return out


def measure(text, high, gap=.24):
    return sum(GLYPHS[c][0] + gap for c in text) * high - gap * high


def write(mat, text, x, y, high, wide, at, normal, gap=.24, middle=True, full=False):
    """Text around (x, y): the centre, or the lower left corner. full: an N in three strokes, which keep their width in the sharp corners."""
    if middle:
        x, y = x - measure(text, high, gap) / 2, y - high / 2
    out = []
    for c in text:
        width, paths = GLYPHS[c]
        if full and c == "N":
            slant = wide / high * 0.5
            paths = [[(0, 0), (0, 1)], [(slant * 0.3, 1 - slant), (width - slant * 0.3, slant)], [(width, 0), (width, 1)]]
        for path in paths:
            out += pen(mat, [(x + a * high, y + b * high) for a, b in path], wide, at, normal)
        x += (width + gap) * high
    return out
