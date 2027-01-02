"""The dashboard: one padded moulding with a hood over the instruments, a centre stack turned towards the driver,
air vents, radio, heater, clock, light switch, stalks and a glovebox that opens.

Everything lies on the plane of the instrument cluster or on the stack's own. A Panel measures (u, v, n) on such a
plane: to the right, up the slope and out towards the driver, in centimetres.
"""
import math

import cluster
import letters
import solid
from cluster import UP as SLOPE
from solid import circle, flat, loft, rounded
from vectors import cross, dot, unit

END = 75.4                                                  # half the width
LEFT, RIGHT = -12.4, 12.2                                   # the stack
YAW = math.tan(math.radians(9))
STAND = 1.5                                                 # how far the stack stands out at its driver's edge
STACK_TOP, STACK_FOOT = 14.2, -18.0                         # up the slope, from the foot of the cluster
BAND = -2.0                                                 # lower edge of the band with the outer vents
VENT = (-68.6, 68.6)
LID = (20.5, 61.0)                                          # glovebox, sideways
SWITCH = (-54.1, 4.6)                                       # light switch: x, up the slope
ROWS = {"vents": 8.5, "radio": 0.9, "heater": -6.0, "ashtray": -12.9}
KNOBS = {"temperature": ("heater", -5.9, 0.35), "fan": ("heater", 0.0, 0.35), "flow": ("heater", 5.9, 0.35),
         "volume": ("radio", -7.55, 0.0), "tuner": ("radio", 7.55, 0.0)}


def smooth(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


INK = 0.035                                                 # printing stands this much proud of what it is on: closer, and the game mixes the two


class Panel:
    def __init__(self, origin, right=(1, 0, 0), up=SLOPE):
        self.o, self.r = origin, unit(right)
        self.n = unit(cross(self.r, up))
        self.u = cross(self.n, self.r)

    def at(self, u, v, n=0.0):
        return tuple(o + u * r + v * w + n * f for o, r, w, f in zip(self.o, self.r, self.u, self.n))

    def ring(self, points, n):
        return [self.at(u, v, n) for u, v in points]

    def plate(self, mat, outline, holes, n):
        return [(mat, [(self.at(*p, n), self.n, (0, 0)) for p in t]) for t in solid.sheet(outline, holes)]

    def face(self, mat, outline, n):
        return flat(mat, self.ring(outline, n), self.n)

    def text(self, mat, what, u, v, high, wide, n, **how):
        return solid.write(mat, what, u, v, high, wide, lambda a, b: self.at(a, b, n + INK), self.n, **how)

    def pen(self, mat, path, wide, n, **how):
        return solid.pen(mat, path, wide, lambda a, b: self.at(a, b, n + INK), self.n, **how)

    def boss(self, mat, outline, rings):
        """rings: (how far in from the outline, height); outline(grow) -> points"""
        return loft(mat, [r and self.ring(outline(-r[0]), r[1]) for r in rings])


FRONT = Panel(cluster.ORIGIN)                               # the cluster's plane; u = x + 49.8
along = lambda x: x - cluster.ORIGIN[0]


def stack(row):
    """A row of the stack, measured from its middle."""
    x, v = (LEFT + RIGHT) / 2, ROWS[row]
    return Panel(stack_point(x, v), (1, -YAW, 0))


def stack_point(x, v, n=0.0):
    p = cluster.at(along(x), v)
    normal = unit(cross(unit((1, -YAW, 0)), SLOPE))
    return tuple(a + (n + STAND) * b for a, b in zip((p[0], p[1] - YAW * (x - LEFT), p[2]), normal))


class Looks:
    def __init__(self, glow, looks, dials):
        self.pad, self.dials, self.trim = looks.vinyl, dials, dials.ring
        self.hide = looks.hide
        self.face = glow.plain("dash_face", diffuseColor=[0.030, 0.030, 0.031, 1], roughnessFactor=0.55)     # lean.py turns it into the pad's grained plastic
        looks.repeat[self.face] = looks.repeat[looks.vinyl]
        self.gloss = glow.plain("dash_gloss", diffuseColor=[0.010, 0.010, 0.011, 1], roughnessFactor=0.22)
        self.key = glow.plain("dash_key", diffuseColor=[0.032, 0.032, 0.034, 1], roughnessFactor=0.42)
        self.deep = glow.plain("dash_deep", diffuseColor=[0.004, 0.004, 0.004, 1], roughnessFactor=0.9)
        self.chrome, self.felt, self.paper = looks.chrome, looks.carpet, looks.white
        self.white, self.red = dials.white, dials.red
        self.blue = glow.add("dash_blue", None, {"taillight_filament": 1}, [0.05, 0.16, 0.8], diffuseColor=[0.06, 0.18, 0.55, 1], roughnessFactor=0.6)
        self.radio = glow.add("radio", None, {"scharf_radio": 1}, [0.95, 0.36, 0.05], diffuseColor=[0.04, 0.036, 0.034, 1])
        self.lamp = looks.white
        self.hand = dials.needle


# ---------------------------------------------------------------- the moulding

def lip(x):
    """(y, z) of the pad's front edge, and how far up the slope it meets the panel."""
    hood = smooth(-68, -51.5, x) * (1 - smooth(RIGHT, RIGHT + 19, x))
    turn = YAW * (min(max(x, LEFT), RIGHT) - LEFT) * (1 - smooth(RIGHT, RIGHT + 19, x))
    up = 6.6 + (STACK_TOP - 6.6) * hood - 0.7 * smooth(LEFT, RIGHT, x) * hood
    turn += STAND * 0.9 * smooth(LEFT - 9, LEFT, x) * (1 - smooth(RIGHT, RIGHT + 19, x))
    _, y, z = cluster.at(0, up)
    out = 3.3 + 0.7 * hood
    return y - out - turn, z + 2.5, up, y - turn


def pad(looks, lip=lip):
    """From the windscreen over the edge to the panel."""
    xs = sorted({-END, END, *[-END + 2 * END * i / 90 for i in range(91)], *[k * 0.7 - 68.5 for k in range(26)], *[RIGHT + k * 0.7 for k in range(29)]})
    rings, ends = [], []
    for x in xs:
        y, z, up, back = lip(x)
        rear = 94.2 - 13 * (abs(x) / 75) ** 2
        a, b, c = (rear, 73.4), (y + (rear - y) * 0.48, z - 1.0), (y + 2.6, z)
        line = [tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * r for p, q, r in zip(a, b, c)) for t in (k / 11 for k in range(12))]
        line += [(y + 1.7, z - 0.10), (y + 0.9, z - 0.36), (y + 0.3, z - 0.85), (y, z - 1.5), (y + 0.10, z - 2.05), (y + 0.45, z - 2.42), (y + 1.0, z - 2.55),
                 (back + 0.6, z - 2.2)]
        rings.append([(x, *p) for p in line])
        ends.append(line)
    return loft(looks.pad, rings, closed=False), (ends[0], ends[-1])


# The knee roll under the band: (y, z). The third and the seventh point bound the glovebox lid.
KNEE = [(64.55, 65.75), (62.7, 65.35), (61.75, 64.55), (61.35, 62.8), (61.35, 60.2), (61.75, 57.4), (62.7, 54.6), (64.1, 52.3), (66.6, 49.6), (70.0, 47.5), (74.5, 46.1), (93.0, 43.4)]
TOP, FOOT = 2, 7


def bent(line, n=4):
    """More points along a line, rounded (Catmull-Rom)."""
    out = []
    for i in range(len(line) - 1):
        p = [line[max(0, i - 1)], line[i], line[i + 1], line[min(len(line) - 1, i + 2)]]
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(*p)))
    return out + [line[-1]]


KNEE_FINE = bent(KNEE)


def pulled(line, by):
    """A line of the section moved inwards."""
    out = []
    for i, p in enumerate(line):
        a, b = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
        d = unit((b[0] - a[0], b[1] - a[1]))
        out.append((p[0] - d[1] * by, p[1] + d[0] * by))
    return out


def sweep(mat, line, xs, **how):
    return loft(mat, [[(x, *p) for p in line] for x in xs], closed=False, **how)


def knees(looks):
    t, f = TOP * 4, FOOT * 4
    lid = KNEE_FINE[t:f + 1]
    out = sweep(looks.hide, KNEE_FINE, (-END, LID[0])) + sweep(looks.hide, KNEE_FINE, (LID[1], END))
    out += sweep(looks.hide, KNEE_FINE[:t + 1], LID) + sweep(looks.hide, KNEE_FINE[f:], LID)
    # The edge of the opening, turned in.
    ring = [(LID[0], *p) for p in lid] + [(LID[1], *p) for p in reversed(lid)]
    deep = pulled(lid, 1.6)
    inner = [(LID[0], *p) for p in deep] + [(LID[1], *p) for p in reversed(deep)]
    out += loft(looks.deep, [ring, inner], smooth=False)
    # The box behind it.
    x0, x1 = LID[0] + 0.6, LID[1] - 0.6
    y0, y1, z0, z1 = 67.0, 84.0, 52.6, 64.2
    mouth = [(min(max(x, x0), x1), y0, min(max(z, z0), z1)) for x, _, z in inner]
    out += loft(looks.felt, [inner, mouth])
    c = lambda i, j, k: ((x0, x1)[i], (y0, y1)[j], (z0, z1)[k])
    for q, n in (((c(0, 0, 0), c(1, 0, 0), c(1, 1, 0), c(0, 1, 0)), (0, 0, 1)), ((c(0, 1, 1), c(1, 1, 1), c(1, 0, 1), c(0, 0, 1)), (0, 0, -1)),
                 ((c(0, 1, 0), c(1, 1, 0), c(1, 1, 1), c(0, 1, 1)), (0, -1, 0)), ((c(0, 0, 0), c(0, 1, 0), c(0, 1, 1), c(0, 0, 1)), (1, 0, 0)),
                 ((c(1, 1, 0), c(1, 0, 0), c(1, 0, 1), c(1, 1, 1)), (-1, 0, 0))):
        out += flat(looks.felt, q, n)
    out += block(looks.lamp, (40, 78.5, 63.6), (44.5, 81, 64.15))
    # The driver's handbook, with the bird's name on it.
    book = Panel((26.5, 68.5, 52.6 + 1.25), (0.985, 0.17, 0), (-0.17, 0.985, 0.0))
    out += book.boss(looks.hide, lambda g: rounded(-g, -g, 15 + g, 10.5 + g, 0.4 + g, 3), [(0, -1.25), (0, -0.05), (0.05, 0)])
    out += book.face(looks.hide, rounded(0.05, 0.05, 14.95, 10.45, 0.35, 3), 0) + book.text(looks.trim, "UNGEIST", 7.5, 6.2, 1.1, 0.17, 0.02) + book.text(looks.trim, "200B", 7.5, 3.9, 0.8, 0.12, 0.02)
    return out


def block(mat, lo, hi):
    import panels
    return panels.box(mat, lo, hi)


HINGE = (0, KNEE_FINE[FOOT * 4][0] + 0.9, KNEE_FINE[FOOT * 4][1] + 0.2)


OPENS = 58                                                  # degrees


def glovebox(looks):
    """The lid: padded outside, felt inside."""
    line = KNEE_FINE[TOP * 4:FOOT * 4 + 1]
    gap = 0.16
    line = [solid.mix(line[0], line[1], 0.35), *line[1:-1], solid.mix(line[-1], line[-2], 0.35)]
    x0, x1 = LID[0] + gap, LID[1] - gap
    shape = lambda by, cut: [(x0 + cut, *p) for p in trimmed(pulled(line, by), cut)] + [(x1 - cut, *p) for p in reversed(trimmed(pulled(line, by), cut))]
    out = sweep(looks.hide, trimmed(pulled(line, -0.12), 0.32), (x0 + 0.32, x1 - 0.32))
    out += rimmed(looks.hide, [shape(-0.12, 0.32), shape(0.0, 0.08), shape(0.2, 0), shape(1.4, 0)])
    out += [(m, [(p, tuple(-c for c in n), uv) for p, n, uv in reversed(t)]) for m, t in sweep(looks.felt, pulled(line, 1.4), (x0, x1))]
    # A sewn line all round, and the lock.
    inset = trimmed(pulled(line, -0.15), 1.1)
    for s in (0, len(inset) - 1):
        y, z = inset[s]
        out += block(looks.pad, (x0 + 1.1, y - 0.03, z - 0.05), (x1 - 1.1, y + 0.05, z + 0.05))
    y, z = line[4]
    lock = Panel(((x0 + x1) / 2, y - 0.12, z), up=(0, 0.05, 1))
    out += lock.boss(looks.key, lambda g: rounded(-3.3 - g, -0.95 - g, 3.3 + g, 0.95 + g, 0.35 + g, 4), [(0, -0.2), (0, 0.18), (0.1, 0.28)])
    out += lock.face(looks.key, rounded(-3.2, -0.85, 3.2, 0.85, 0.25, 4), 0.28)
    out += loft(looks.chrome, [lock.ring(circle(1.9, 0, r, 28), n) for r, n in ((0.62, 0.28), (0.62, 0.42), (0.52, 0.48), (0.0, 0.48))])
    out += lock.pen(looks.deep, [(1.9, -0.3), (1.9, 0.3)], 0.10, 0.49)
    out += lock.boss(looks.deep, lambda g: rounded(-2.6 - g, -0.45 - g, 0.4 + g, 0.45 + g, 0.3 + g, 4), [(0, 0.285)]) + lock.face(looks.deep, rounded(-2.6, -0.45, 0.4, 0.45, 0.3, 4), 0.285)
    return out


def trimmed(line, by):
    """Shorten a line at both ends."""
    if not by:
        return line
    def cut(pts):
        left, pts = by, list(pts)
        while math.dist(pts[0], pts[1]) < left:
            left -= math.dist(pts[0], pts[1])
            pts.pop(0)
        return [solid.mix(pts[0], pts[1], left / math.dist(pts[0], pts[1])), *pts[1:]]
    short = cut(cut(line)[::-1])[::-1]
    # Keep the number of points, so that shapes can be joined.
    way = [0]
    for a, b in zip(short, short[1:]):
        way.append(way[-1] + math.dist(a, b))
    out, j = [], 0
    for i in range(len(line)):
        want = way[-1] * i / (len(line) - 1)
        while j < len(way) - 2 and way[j + 1] < want:
            j += 1
        out.append(solid.mix(short[j], short[j + 1], (want - way[j]) / (way[j + 1] - way[j])))
    return out


def rimmed(mat, rings):
    """Loft whose direction is found out: the faces must look away from the middle."""
    tris = loft(mat, rings)
    mid = tuple(sum(c) / len(rings[-1]) for c in zip(*rings[-1]))
    out = sum(dot(t[0][1], solid.sub(t[0][0], mid)) for _, t in tris)
    return tris if out > 0 else loft(mat, [r[::-1] for r in rings])


def band(looks):
    """The panel under the pad, left and right of the stack, with openings for the cluster and the outer vents."""
    out = []
    w, h = cluster.WIDE, cluster.HIGH
    for x0, x1 in ((-END, LEFT + 0.2), (RIGHT - 0.2, END)):
        xs = [x0 + (x1 - x0) * i / 60 for i in range(61)]
        outline = [(along(x0), BAND), (along(x1), BAND)] + [(along(x), lip(x)[2] + 0.4) for x in reversed(xs)]
        side = 0 if x0 < 0 else 1
        u = along(VENT[side])
        holes = [vent_hole(u, 2.2, 9.6, 6.0)]
        if side == 0:
            holes.append(rounded(0.12, 0.16, w - 0.12, h - 0.12, 0.2))
        out += FRONT.plate(looks.face, outline, holes, 0)
        # Satin strip along the lower edge.
        strip = [(BAND + 0.42, 0.0), (BAND + 0.40, 0.14), (BAND + 0.30, 0.20), (BAND + 0.02, 0.20), (BAND - 0.08, 0.14), (BAND - 0.12, -0.2)]
        out += loft(looks.trim, [[cluster.at(along(x), v, n) for v, n in strip] for x in (x0, x1)], closed=False)
        out += vent(looks, FRONT, u, 2.2, 9.6, 6.0)
    return out


# ---------------------------------------------------------------- vents

def vent_hole(u, v, w, h):
    return rounded(u - w / 2 + 0.3, v - h / 2 + 0.3, u + w / 2 - 0.3, v + h / 2 - 0.3, 0.35, 4)


def vent(looks, p, u, v, w, h, depth=3.4, soft=0.6):
    """A square nozzle: frame, five blades, a comb of upright ones behind, a slider and a thumbwheel."""
    edge = lambda g: rounded(u - w / 2 - g, v - h / 2 - g, u + w / 2 + g, v + h / 2 + g, soft + g, 4 if soft < 1 else 7)
    out = p.boss(looks.key, edge, [(0, 0), (0, 0.22), (0.10, 0.34), (0.26, 0.36), (0.40, 0.26), (0.46, -0.2), (0.46, -depth)])
    out += p.face(looks.deep, edge(-0.46), -depth)
    x0, x1, y0, y1 = u - w / 2 + 0.46, u + w / 2 - 1.35, v - h / 2 + 0.46, v + h / 2 - 0.46
    # Wall between the blades and the thumbwheel.
    out += bar(looks.key, p, [(x1, -0.06), (x1 + 0.16, -0.06), (x1 + 0.16, -depth), (x1, -depth)], y0, y1, upright=True)
    for i in range(7):
        x = x0 + (x1 - x0) * (i + 0.5) / 7
        out += bar(looks.key, p, [(x - 0.05, -1.7), (x + 0.05, -1.7), (x + 0.05, -2.9), (x - 0.05, -2.9)], y0, y1, upright=True)
    n, tilt = 5, math.radians(14)
    for i in range(n):
        y = y0 + (y1 - y0) * (i + 0.5) / n
        c, s = math.cos(tilt), math.sin(tilt)
        blade = [(a * s + b * c, a * c - b * s) for a, b in ((0, -0.05), (0.08, 0), (0, 0.05), (-1.35, 0.06), (-1.35, -0.06))]
        out += bar(looks.key, p, [(y + q[0], -0.25 + q[1]) for q in blade], x0, x1)
        if i == n // 2:                                    # slider on the middle blade
            m = (x0 + x1) / 2
            grip = lambda g: rounded(m - 0.55 - g, y - 0.36 - g, m + 0.55 + g, y + 0.36 + g, 0.12 + g, 3)
            out += p.boss(looks.key, grip, [(0, -0.6), (0, 0.02), (0.06, 0.08)]) + p.face(looks.key, grip(-0.06), 0.08)
            for k in (-0.25, 0, 0.25):
                out += p.pen(looks.deep, [(m + k, y - 0.24), (m + k, y + 0.24)], 0.05, 0.09)
    # Thumbwheel: a ribbed disc that stands out of its slot.
    wx, r, count = (x1 + 0.16 + u + w / 2 - 0.46) / 2, min(1.7, (y1 - y0) / 2 - 0.1), 40
    rim = [(v + (r if k % 2 else r - 0.10) * math.sin(2 * math.pi * k / count), -1.25 + (r if k % 2 else r - 0.10) * math.cos(2 * math.pi * k / count)) for k in range(count)]
    out += bar(looks.key, p, rim[::-1], wx - 0.22, wx + 0.22)
    return out


def bar(mat, p, section, a, b, upright=False):
    """A prism along u (section in v, n) or along v (section in u, n)."""
    at = (lambda s, q: p.at(q[0], s, q[1])) if upright else (lambda s, q: p.at(s, q[0], q[1]))
    ends = [[at(s, q) for q in section] for s in (a, b)]
    tris = loft(mat, ends, smooth=False) + solid.disc(mat, ends[1]) + solid.disc(mat, ends[0][::-1])
    mid = tuple(sum(c) / (2 * len(section)) for c in zip(*ends[0], *ends[1]))
    if sum(dot(t[0][1], solid.sub(t[0][0], mid)) for _, t in tris) < 0:
        ends = [e[::-1] for e in ends]
        tris = loft(mat, ends, smooth=False) + solid.disc(mat, ends[1]) + solid.disc(mat, ends[0][::-1])
    return tris


# ---------------------------------------------------------------- centre stack

def tower(looks, foot_too=True):
    """The block itself, with openings for the vents."""
    mid = (LEFT + RIGHT) / 2
    row = stack("vents")
    r = 1.7
    # The outline in the face's own (x, v); corners at the foot are round.
    foot = [(LEFT + r + r * math.cos(math.radians(a)), STACK_FOOT + r + r * math.sin(math.radians(a))) for a in (180, 202, 225, 247, 270)]
    foot += [(RIGHT - r + r * math.cos(math.radians(a)), STACK_FOOT + r + r * math.sin(math.radians(a))) for a in (270, 292, 315, 337, 360)]
    outline = foot + [(RIGHT, STACK_TOP - 0.2), (LEFT, STACK_TOP + 0.5)]
    grow = lambda by: [(mid + (x - mid) * (1 - by / 12.3), v + (by if v < STACK_FOOT + 2 else 0)) for x, v in outline]
    edge = [(0.95 * (1 - math.sin(a)), -1.05 * (1 - math.cos(a))) for a in (math.pi / 2 * (1 - k / 5) for k in range(6))]
    rings = [[stack_point(x, v, -30) for x, v in outline]] + [[stack_point(x, v, n) for x, v in grow(by)] for by, n in edge]
    out = loft(looks.pad, rings)
    face = grow(0.95)
    # Into the vents' own measures: x runs along the plane, v is shared, corrected for the lean.
    plane = Panel(stack_point(mid, 0), (1, -YAW, 0))

    def local(x, v):
        d = solid.sub(stack_point(x, v), plane.o)
        return dot(d, plane.r), dot(d, plane.u)
    shift = local(mid, ROWS["vents"])
    holes = [vent_hole(shift[0] + s * 7.6, shift[1], 7.4, 6.4) for s in (-1, 1)]
    out += plane.plate(looks.face, [local(*p) for p in face], holes, 0)
    for s in (-1, 1):
        out += vent(looks, row, s * 7.6, 0, 7.4, 6.4)
    return out + (bridge(looks) if foot_too else [])


SHELF = 43.75                                               # its floor, just above the console's top


def bridge(looks):
    """Carries the stack down to the console: two cheeks that grow out of its sides, with an open shelf between them."""
    def ring(t):
        """t: 0 at the console, 1 under the stack."""
        z, wide = 43.3 + 9.6 * t, smooth(-0.55, 1.0, t) ** 1.6
        thick, back = 0.75, 64.0
        sides = []
        for s, edge in ((-1, LEFT + 0.35), (1, RIGHT - 0.35)):
            x = s * 8.35 * (1 - wide) + edge * wide
            front = (53.3 + 0.9 * math.sin(math.pi * t)) * (1 - t) + (stack_point(edge, STACK_FOOT, 0)[1] + 0.7) * t
            nose = [(x - s * thick * (1 - math.cos(a)), front + thick * (1 - math.sin(a))) for a in (math.pi * k / 8 for k in range(9))]
            corner = [(x - s * (2 * thick + 1.2 * (1 - math.cos(a))), back - 1.2 * (1 - math.sin(a))) for a in (math.pi / 2 * k / 4 for k in range(5))]
            sides.append([(x, 88.0), (x, 66.0), *nose, *corner])
        left, right = sides
        return [(x, y, z) for x, y in left + right[::-1]]
    wall = [ring(k / 10) for k in range(11)]
    out = loft(looks.pad, wall)
    # Below the shelf, beside and ahead of the console, down to the tunnel.
    foot = [[(s * 8.35, y, z) for s, y in ((-1, 88.0), (-1, 60.5), (1, 60.5), (1, 88.0))] for z in (20.5, 43.4)]
    out += loft(looks.pad, foot, closed=False, smooth=False)
    # The floor with a rubber mat, its front edge raised so that nothing rolls out.
    out += solid.case(looks.pad, (-7.0, 52.7, SHELF - 0.6), (7.0, 64.5, SHELF), r=0.7, edge=0.2)
    out += solid.case(looks.pad, (-6.9, 52.7, SHELF - 0.2), (6.9, 53.6, SHELF + 0.75), r=0.44, edge=0.25)
    for i in range(11):
        x = -5.5 + 1.1 * i
        out += solid.case(looks.key, (x - 0.28, 54.4, SHELF - 0.1), (x + 0.28, 63.0, SHELF + 0.13), r=0.27, edge=0.1, steps=2)
    return out


def dial_clock(looks):
    p = stack("vents")
    r = 2.42
    out = loft(looks.trim, [p.ring(circle(0, 0, q), n) for q, n in ((r + 0.34, 0), (r + 0.34, 0.16), (r + 0.26, 0.28), (r + 0.12, 0.30), (r + 0.05, 0.22), (r, -0.02))])
    out += p.face(looks.dials.dial, circle(0, 0, r), 0.02)
    for k in range(60):
        a, big = math.radians(6 * k), k % 5 == 0
        if big or k % 5:
            out += p.pen(looks.white, [(q * math.sin(a), q * math.cos(a)) for q in (r - (0.52 if big else 0.24), r - 0.10)], 0.10 if big else 0.03, 0.035, caps=False)
    for text, u, v in (("12", 0, 1.42), ("3", 1.45, 0), ("6", 0, -1.42), ("9", -1.45, 0)):
        out += p.text(looks.white, text, u, v, 0.46, 0.075, 0.035)
    return out


def hands(looks):
    """Hour, minute and second hand, all at twelve."""
    p, out = stack("vents"), {}
    for name, long, wide, n, mat in (("h", 1.28, 0.17, 0.10, looks.white), ("m", 1.98, 0.12, 0.15, looks.white), ("s", 2.10, 0.045, 0.20, looks.hand)):
        shape = [(-wide / 2, -0.35), (wide / 2, -0.35), (wide * 0.3, long), (-wide * 0.3, long)]
        out[name] = p.face(mat, shape, n)
    out["s"] += loft(looks.dials.hub, [p.ring(circle(0, 0, q, 24), n) for q, n in ((0.24, 0.08), (0.24, 0.26), (0.16, 0.31), (0, 0.32))])
    return out


SEGMENTS = {"8": "abcdefg", "9": "abcdfg", "4": "bcfg", "F": "aefg"}
SEGMENT = {"a": ((.08, 1), (.47, 1)), "b": ((.55, .93), (.55, .56)), "c": ((.55, .44), (.55, .07)), "d": ((.08, 0), (.47, 0)),
           "e": ((0, .44), (0, .07)), "f": ((0, .93), (0, .56)), "g": ((.08, .5), (.47, .5))}


def digits(mat, p, text, u, v, high, n):
    out = []
    for c in text:
        if c == ".":
            out += p.pen(mat, [(u - 0.10, v - 0.03), (u - 0.10, v + 0.05)], 0.1, n)
            u += 0.12
        elif c == " ":
            u += 0.42 * high
        else:
            for s in SEGMENTS[c]:
                out += p.pen(mat, [(u + a * high + 0.09 * b * high, v + b * high) for a, b in SEGMENT[s]], 0.085, n, caps=False)
            u += 0.88 * high
    return out


def key(looks, p, u, v, w, h, n0, n1, mat=None):
    shape = lambda g: rounded(u - w / 2 - g, v - h / 2 - g, u + w / 2 + g, v + h / 2 + g, 0.10 + g, 3)
    return p.boss(mat or looks.key, shape, [(0, n0), (0, n1 - 0.06), (0.06, n1)]) + p.face(mat or looks.key, shape(-0.06), n1)


def plate(looks, p, w, h, mat):
    """A front plate standing on the stack."""
    shape = lambda g: rounded(-w / 2 - g, -h / 2 - g, w / 2 + g, h / 2 + g, 0.35 + g, 4)
    return p.boss(mat, shape, [(0, 0), (0, 0.24), (0.07, 0.33), (0.2, 0.36)]) + p.face(mat, shape(-0.2), 0.36)


def radio(looks, mat=None):
    """Cassette radio of the time: two knobs, a slot, six stations."""
    p, top = stack("radio"), 0.36
    out = plate(looks, p, 18.4, 5.4, mat or looks.face)
    # Display.
    out += p.boss(looks.key, lambda g: rounded(-5.4 - g, 0.85 - g, 1.3 + g, 2.25 + g, 0.12 + g, 3), [(-0.1, top), (0, top + 0.08), (0, top - 0.02)])
    out += p.face(looks.deep, rounded(-5.4, 0.85, 1.3, 2.25, 0.12, 3), top + 0.01)
    out += digits(looks.radio, p, "F  98.4", -4.9, 1.13, 0.84, top + 0.03)
    out += p.text(looks.radio, "MHz", 0.15, 1.27, 0.32, 0.05, top + 0.03) + p.text(looks.radio, "ST", 0.15, 1.84, 0.26, 0.045, top + 0.03)
    for i in range(6):
        u = -4.62 + 1.85 * i
        out += key(looks, p, u, -1.82, 1.66, 0.92, top, top + 0.26) + p.text(looks.white, str(i + 1), u, -1.82, 0.36, 0.06, top + 0.27)
    for i, name in enumerate(("FM", "AM", "ST")):
        u = 2.25 + 1.4 * i
        out += key(looks, p, u, 1.55, 1.22, 0.62, top, top + 0.20) + p.text(looks.white, name, u, 1.55, 0.26, 0.045, top + 0.21)
    out += p.text(looks.white, "UNGEIST", -7.5, 2.02, 0.24, 0.042, top + 0.01) + p.text(looks.white, "STEREO", 7.5, 2.02, 0.24, 0.042, top + 0.01)
    out += p.text(looks.white, "VOL", -7.55, -2.0, 0.24, 0.042, top + 0.01) + p.text(looks.white, "TUNE", 7.55, -2.0, 0.24, 0.042, top + 0.01)
    return out


def tape(looks):
    """The door of the tape slot, which is clicked."""
    p, top = stack("radio"), 0.36
    out = p.boss(looks.key, lambda g: rounded(-5.4 - g, -0.95 - g, 5.4 + g, 0.45 + g, 0.12 + g, 3), [(-0.08, top), (0, top + 0.07), (0, top - 0.02)])
    out += p.face(looks.key, rounded(-5.4, -0.95, 5.4, 0.45, 0.12, 3), top + 0.01)
    out += p.pen(looks.deep, [(-5.2, -0.62), (5.2, -0.62)], 0.06, top + 0.02) + p.text(looks.white, "CASSETTE", 0, -0.18, 0.28, 0.045, top + 0.02)
    return out


def man(way):
    """Where the air goes: a seated figure with arrows, in a box from -1 to 1."""
    out = [solid.A(-.25, .62, .2, .2, 0, 360, 14), [(-.3, .32), (-.42, -.35), (.18, -.35), (.34, -.85), (.62, -.85)]]
    arrow = lambda x0, y0, x1, y1: [[(x0, y0), (x1, y1)], [(x1 + .2 * (1 if x0 > x1 else -1), y1 + .16), (x1, y1), (x1 + .2 * (1 if x0 > x1 else -1), y1 - .16)]]
    if "f" in way:
        out += arrow(.85, .3, .12, .3)
    if "d" in way:
        out += [[(.55, -.05), (.55, -.6)], [(.40, -.42), (.55, -.6), (.70, -.42)]]
    return out


def script(mat, text):
    """The model's name in front of the passenger."""
    return letters.on(FRONT, mat, text, along(26.5), 2.3, 1.5, lift=0.10, deep=0.14)


def heater(looks):
    p, top = stack("heater"), 0.36
    out = plate(looks, p, 18.4, 6.6, looks.face)
    n = top + 0.012
    polar = lambda c, r, a: (c + r * math.sin(math.radians(a)), 0.35 + r * math.cos(math.radians(a)))
    c = KNOBS["temperature"][1]
    for k in range(24):                                     # from cold to warm, growing towards both ends
        a0, a1 = -125 + 250 * k / 24, -125 + 250 * (k + 0.8) / 24
        far = abs((k + 0.5) / 12 - 1)
        mat = looks.blue if k < 11 else looks.red if k > 12 else looks.white
        out += p.face(mat, [polar(c, 2.08, a1), polar(c, 2.08 + 0.10 + 0.24 * far, a1), polar(c, 2.08 + 0.10 + 0.24 * far, a0), polar(c, 2.08, a0)], n)
    c = KNOBS["fan"][1]
    for i, a in enumerate((-90, -45, 0, 45, 90)):
        out += p.text(looks.white, str(i), *polar(c, 2.38, a), 0.42, 0.07, n)
    c = KNOBS["flow"][1]
    for a, what in ((-90, "f"), (-45, "fd"), (0, "d")):
        for path in man(what):
            u, v = polar(c, 2.48, a)
            out += p.pen(looks.white, [(u + x * 0.36, v + y * 0.36) for x, y in path], 0.045, n)
    screen = [[(-.8, -.45), (-.6, .55), *solid.A(0, .35, .75, .25, 150, 30, 6), (.6, .55), (.8, -.45), (-.8, -.45)]]
    screen += [[(x + .1 * math.sin(k * math.pi / 3), -.75 + .9 * k / 10) for k in range(11)] for x in (-.35, 0, .35)]
    for path in screen:
        u, v = polar(c, 2.48, 45)
        out += p.pen(looks.white, [(u + x * 0.36, v + y * 0.36) for x, y in path], 0.045, n)
    u, v = polar(c, 2.42, 90)
    out += p.text(looks.white, "0", u, v, 0.42, 0.07, n)
    c = KNOBS["fan"][1]
    for k in range(4):                                      # fan
        w = 90 * k
        path = [(0, 0), *[(r * math.cos(math.radians(w + b)), r * math.sin(math.radians(w + b))) for r, b in ((.55, -18), (.95, 0), (.95, 28), (.55, 40))], (0, 0)]
        out += p.pen(looks.white, [(c + x * 0.36, -2.62 + y * 0.36) for x, y in path], 0.045, n)
    return out


def ashtray(looks):
    """Ashtray with a flap, and the lighter."""
    p = stack("ashtray")
    shape = lambda g: rounded(-9.2 - g, -2.5 - g, 5.2 + g, 2.5 + g, 0.5 + g, 4)
    out = p.boss(looks.deep, shape, [(0, 0), (0, 0.35), (0.12, 0.50), (0.35, 0.55)]) + p.face(looks.deep, shape(-0.35), 0.55)
    out += p.boss(looks.deep, lambda g: rounded(-4.6 - g, 1.1 - g, 0.6 + g, 1.8 + g, 0.3 + g, 4), [(-0.10, 0.55), (0, 0.60), (0.06, 0.50)]) + p.face(looks.deep, rounded(-4.54, 1.16, 0.54, 1.74, 0.24, 4), 0.565)
    c = (7.4, 0)
    out += loft(looks.trim, [p.ring(circle(*c, r, 36), n) for r, n in ((1.55, 0), (1.55, 0.18), (1.42, 0.28), (1.15, 0.28), (1.10, 0.1))])
    out += loft(looks.key, [p.ring(circle(*c, r, 36), n) for r, n in ((1.08, 0.05), (1.08, 0.75), (0.98, 0.90), (0, 0.94))])
    smoke = [[(-.55, -.35), (.75, -.35), (.75, -.1), (-.55, -.1), (-.55, -.35)], [(-.75, -.35), (-.75, -.1)], [(.45, .1), (.45, .3), (.7, .45), (.7, .65)]]
    for path in smoke:
        out += p.pen(looks.white, [(c[0] + x * 0.62, c[1] + y * 0.62) for x, y in path], 0.06, 0.96)
    return out


def knob(looks, p, u, v, r, base, high, line=True, sides=36):
    """A turned knob with a raised grip and a white line."""
    ribbed = [(u + (r - (0.05 if k % 2 else 0)) * math.sin(-2 * math.pi * k / (2 * sides)), v + (r - (0.05 if k % 2 else 0)) * math.cos(-2 * math.pi * k / (2 * sides))) for k in range(2 * sides)]
    shrunk = lambda s: [(u + (a - u) * s, v + (b - v) * s) for a, b in ribbed]
    out = loft(looks.key, [p.ring(shrunk(1.0), base), p.ring(shrunk(0.98), high - 0.16), p.ring(shrunk(0.93), high - 0.04), p.ring(shrunk(0.84), high), p.ring(shrunk(0.0), high)])
    if line:
        grip = lambda g: rounded(u - 0.26 * r - g, v - 0.84 * r - g, u + 0.26 * r + g, v + 0.84 * r + g, 0.16 * r + g, 3)
        out += p.boss(looks.key, grip, [(-0.06, high), (0, high + 0.34), (0.06, high + 0.42)]) + p.face(looks.key, grip(-0.06), high + 0.42)
        out += p.pen(looks.white, [(u, v + 0.18 * r), (u, v + 0.74 * r)], 0.09, high + 0.43)
    return out


def knobs(looks):
    """{name: (pivot, axis, triangles)}, pointing up."""
    out = {}
    for name, (row, u, v) in KNOBS.items():
        p = stack(row)
        out[name] = p.at(u, v, 0.4), p.n, knob(looks, p, u, v, *((1.72, 0.36, 1.35) if row == "heater" else (1.02, 0.36, 1.15)), line=True)
    u, v = along(SWITCH[0]), SWITCH[1]
    out["lights"] = FRONT.at(u, v, 0.2), FRONT.n, knob(looks, FRONT, u, v, 1.75, 0.10, 1.25)
    return out


def light_switch(looks, mat=None):
    """Its scale: off, side lamps, headlamps."""
    u, v = along(SWITCH[0]), SWITCH[1]
    out = loft(mat or looks.face, [FRONT.ring(circle(u, v, r, 48), n) for r, n in ((3.05, 0), (3.05, 0.07), (2.97, 0.10), (0, 0.10))])
    spot = lambda a, r=2.42: (u + r * math.sin(math.radians(a)), v + r * math.cos(math.radians(a)))
    out += FRONT.text(looks.white, "0", *spot(0), 0.42, 0.07, 0.115)
    side = [[(-.15, .4), *solid.A(-.15, 0, .5, .4, 90, -90, 8), (-.15, -.4), (-.15, .4)], [(-.4, .3), (-.85, .5)], [(-.45, 0), (-.95, 0)], [(-.4, -.3), (-.85, -.5)]]
    for a, paths in ((45, side), (90, cluster.icon("low"))):
        for path in paths:
            c = spot(a)
            out += FRONT.pen(looks.white, [(c[0] + x * 0.42, c[1] + y * 0.42) for x, y in path], 0.05, 0.115)
    return out


# ---------------------------------------------------------------- column

def column(looks, pivot, axis):
    """The shroud behind the wheel. axis points at the driver."""
    right = (1, 0, 0)
    up = cross(axis, right)
    if up[2] < 0:
        up = tuple(-c for c in up)
    at = lambda u, v, s: tuple(o + u * r + v * w + s * a for o, r, w, a in zip(pivot, right, up, axis))
    ring = lambda g, s, drop=0.0: [at(u, v, s) for u, v in rounded(-6.2 - g, -5.9 - g - drop, 6.2 + g, 4.75 + g, max(0.3, 2.2 + g), 6)]
    out = loft(looks.pad, [ring(0.2, -24, 1.4), ring(0.15, -9, 0.7), ring(0, -2.2), ring(-0.12, -1.3), ring(-0.6, -0.85), ring(-1.1, -0.78)])
    out += solid.disc(looks.pad, ring(-1.1, -0.78)) if dot(solid.disc(looks.pad, ring(-1.1, -0.78))[0][1][0][1], axis) > 0 else solid.disc(looks.pad, ring(-1.1, -0.78)[::-1])
    # The joint of the two halves.
    for s in (-1, 1):
        out += [t for t in bar(looks.deep, Panel(at(s * 6.2, 0, 0), axis, up), [(-1.05, 0.10), (-0.95, 0.10), (-0.95, -0.06), (-1.05, -0.06)], -20, -2)] if s > 0 else []
    # Ignition lock.
    turn = lambda x, r: [(x, 55.65 + r * math.cos(a), 61.2 + r * math.sin(a)) for a in (2 * math.pi * k / 32 for k in range(32))]
    out += loft(looks.key, [turn(-27.0, 1.75), turn(-24.3, 1.75), turn(-23.9, 1.62), turn(-23.8, 1.3)]) + loft(looks.trim, [turn(-23.8, 1.32), turn(-23.62, 1.28), turn(-23.6, 0.9)])
    return out, at


def stalk(looks, at, side, icons):
    """A lever from the shroud outwards, bent a little towards the driver, flattened at its end."""
    rings, steps = [], 22
    for i in range(steps + 1):
        t = i / steps
        u = side * (5.6 + 15.2 * t)
        v, s = 0.6 + 0.9 * t, -4.6 + 2.4 * t * t
        tall = 0.62 + 0.30 * smooth(0.35, 0.75, t)
        deep = 0.62 - 0.10 * smooth(0.35, 0.8, t)
        cap = min(1.0, math.sqrt(max(0.0, 1 - ((t - 0.95) / 0.05) ** 2))) if t > 0.95 else 1.0
        ring = []
        for k in range(20):
            a = 2 * math.pi * k / 20
            c, d = (math.copysign(abs(f(a)) ** 0.8, f(a)) for f in (math.cos, math.sin))
            ring.append(at(u, v + tall * c * max(cap, 0.02), s + deep * d * max(cap, 0.02)))
        rings.append(ring)
    out = rimmed(looks.key, rings)
    boot = [[at(side * (5.3 + d), 0.6 + (0.05 * d) + r * math.cos(a), -4.6 + r * math.sin(a)) for a in (2 * math.pi * k / 20 for k in range(20))] for d, r in ((0, 1.5), (0.9, 1.35), (1.0, 1.1), (1.3, 1.05), (1.4, 0.8), (1.7, 0.66))]
    out += rimmed(looks.pad, boot)
    way = unit(solid.sub(at(0, 0, 1), at(0, 0, 0)))
    for icon, t in icons:
        u, v, s = side * (5.6 + 15.2 * t), 0.6 + 0.9 * t, -4.6 + 2.4 * t * t + 0.545
        lean = lambda x: s + 4.8 * t / 15.2 * x * side
        for path in icon:
            out += solid.pen(looks.white, [(u + x * 0.42, v + y * 0.42) for x, y in path], 0.05, lambda a, b: at(a, b, lean(a - u) + 0.02), way)
    return out


def stalks(looks, at):
    """{name: triangles}, and where they turn."""
    arrows = [[(-.9, 0), (-.35, .5), (-.35, .2), (-.05, .2), (-.05, -.2), (-.35, -.2), (-.35, -.5), (-.9, 0)], [(.9, 0), (.35, .5), (.35, .2), (.05, .2), (.05, -.2), (.35, -.2), (.35, -.5), (.9, 0)]]
    wiper = [[*solid.A(0, -.55, .95, .95, 150, 30, 12), *solid.A(0, -.55, .35, .35, 30, 150, 8), (.95 * math.cos(math.radians(150)), -.55 + .95 * math.sin(math.radians(150)))], [(.05, -.7), (-.35, .2)]]
    return {"turn": stalk(looks, at, -1, [(arrows, 0.80), (cluster.icon("high"), 0.62)]), "wash": stalk(looks, at, 1, [(wiper, 0.78)])}, {"turn": at(-5.6, 0.6, -4.6), "wash": at(5.6, 0.6, -4.6)}


# ---------------------------------------------------------------- the old one

def clear(body, keep=()):
    """Take the exported dashboard out, all but the strips at the foot of the windscreen."""
    gone = []
    for p in body.pieces:
        if any(r in body.gone for r in p):
            continue
        strip = len(p) == 540 and all("mi_plastic_matte" in body.rows[r][1] for r in p)
        tall = 900 < len(p) < 1200 and body.inside(p, (-65, 54, 17), (15, 93, 81))
        if tall or body.inside(p, (-76, 49.9, 42.6), (76, 96.5, 81.5)) and (not strip or body.inside(p, (-60, 64, 64), (-3, 74, 80))):
            gone += p
    if not 24000 < len(gone) < 42000:
        raise SystemExit(f"patch failed: old dashboard {len(gone)}")
    body.gone.update(gone)
    return len(gone)


def cap(looks, line, side):
    """Closes the end towards the door."""
    outline = line + [(cluster.at(0, BAND)[1], cluster.at(0, BAND)[2])] + KNEE_FINE[1:]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1])) < 0:
        outline = outline[::-1]
    tris = [[((side * END, *p), (side, 0, 0), (0, 0)) for p in t] for t in solid.sheet(outline)]
    return [(looks.pad, t if side > 0 else t[::-1]) for t in tris]


def build(looks, pivot, axis):
    """(what every dashboard has, the standard one's shells, {knob: (pivot, axis, triangles)}, {stalk: triangles}, {stalk: pivot}, {hand: triangles})"""
    top, ends = pad(looks)
    shells = top + knees(looks) + band(looks) + tower(looks) + cap(looks, ends[0], -1) + cap(looks, ends[1], 1) + glovebox(looks)      # the glovebox stays shut
    shroud, at = column(looks, pivot, axis)
    levers, where = stalks(looks, at)
    return dial_clock(looks) + heater(looks) + ashtray(looks) + shroud, shells, knobs(looks), levers, where, hands(looks)
