"""The sister cars' dashboards. They take the place of the standard one's shells; instruments, radio, heater, clock,
knobs and stalks stay exactly where they are, so that everything that moves or is clicked still fits.

Ornias 200STX: one soft moulding that flows from a round hood over the instruments into the centre and down to the passenger.
Test 2: one long black panel for instruments, vents and radio, a brown upper half, a wood strip and light leather below.
"""
import copy
import math

import cluster
import dash
import panels
import solid
import faces
from dash import BAND, END, FRONT, LEFT, RIGHT, ROWS, YAW, Panel, along, smooth, stack, stack_point
from solid import loft, rounded
from vectors import cross, dot, unit

UP = cluster.UP
level = lambda v: cluster.ORIGIN[2] + UP[2] * v             # height of a place on the instruments' plane
plane = lambda z: cluster.ORIGIN[1] + UP[1] * (z - cluster.ORIGIN[2]) / UP[2]      # and how far back it is there


def through(points, x):
    """A smooth line through (x, y) points, without overshoot."""
    if x <= points[0][0]:
        return points[0][1]
    for i, ((a, p), (b, q)) in enumerate(zip(points, points[1:])):
        if x <= b:
            break
    else:
        return q
    way = lambda j: (points[j + 1][1] - points[j][1]) / (points[j + 1][0] - points[j][0])
    here, before, after = way(i), way(i - 1) if i else way(i), way(i + 1) if i + 2 < len(points) else way(i)
    bend = lambda m, n: 0 if m * n <= 0 else 2 * m * n / (m + n)
    m0, m1, h, t = bend(before, here), bend(here, after), b - a, (x - a) / (b - a)
    return (2 * t ** 3 - 3 * t * t + 1) * p + (t ** 3 - 2 * t * t + t) * h * m0 + (3 * t * t - 2 * t ** 3) * q + (t ** 3 - t * t) * h * m1


def nearer(a, b, k):
    """The one closer to the driver (smaller), with a fillet."""
    h = max(0.0, k - abs(a - b)) / k
    return min(a, b) - h * h * k / 4


def punch(tris, panel, outline, deep=5.0):
    """Cut an opening: a convex outline on a plane."""
    flat = lambda p: (dot(solid.sub(p, panel.o), panel.r), dot(solid.sub(p, panel.o), panel.u), dot(solid.sub(p, panel.o), panel.n))
    lo, hi = ([f(q[i] for q in outline) for i in (0, 1)] for f in (min, max))
    out, near = [], []
    for t in tris:
        q = [flat(p) for p, _, _ in t[1]]
        hit = min(abs(a[2]) for a in q) < deep and all(min(a[i] for a in q) < hi[i] and max(a[i] for a in q) > lo[i] for i in (0, 1))
        (near if hit else out).append(t)
    for a, b in zip(outline, outline[1:] + outline[:1]):
        d = b[0] - a[0], b[1] - a[1]
        near, off = panels.clip(near, lambda p: (lambda q: d[0] * (q[1] - a[1]) - d[1] * (q[0] - a[0]))(flat(p)))
        out += off
    return out


# ---------------------------------------------------------------- Ornias 200STX

# The upper edge, up the slope from the foot of the instruments; and the lower one, as a height.
CREST = ((-75.4, 5.6), (-69, 8.6), (-61, 13.0), (-50, 15.4), (-34, 16.4), (-18, 15.9), (-6, 15.4), (6, 14.9), (13, 14.1), (22, 11.9), (33, 8.9), (45, 6.8), (58, 6.0), (75.4, 5.6))
FOOT = ((-75.4, 49.2), (-40, 48.4), (-16, 50.2), (-10, 51.3), (10, 51.3), (17, 50.2), (40, 48.0), (75.4, 49.2))
FLANK = ((51.0, 12.2), (56.0, 12.5), (62.0, 13.6), (68.0, 15.6), (74.0, 18.2), (80.5, 21.5))     # the stack's right-hand side
DRIVER = ((48.0, 67.6), (50.0, 65.9), (53.5, 63.6), (57.5, 62.2), (61.0, 61.9), (63.6, 62.7), (65.6, 64.15))
PASSENGER = ((48.0, 67.6), (50.0, 65.9), (53.5, 63.5), (57.5, 61.6), (61.5, 60.9), (65.0, 61.7), (68.0, 64.4), (70.5, 67.6), (73.0, 70.2), (82.0, 74.0))
ROUND = 6.0


INSERT = faces.soften([(-11.7, 51.7), (10.8, 51.7), (12.9, 65.0), (13.6, 78.6), (-11.7, 79.6)], [0.3, 1.5, 9.0, 2.6, 1.2], 7)     # the stack's black face


def field(x, z):
    """How far back the moulding is at a place."""
    far = smooth(RIGHT - 6, RIGHT + 16, x)
    left = through(DRIVER, z) if z < 65.6 else plane(z)
    base = left + (through(PASSENGER, z) - left) * far
    face = plane(z) - YAW * (min(max(x, LEFT), through(FLANK, z)) - LEFT) - dash.STAND / UP[2] * 1.0
    beside = x - through(FLANK, z)
    if beside > 0:
        face += ROUND - math.sqrt(ROUND ** 2 - beside ** 2) if beside < 0.85 * ROUND else 0.473 * ROUND + 1.61 * (beside - 0.85 * ROUND)
        return nearer(base, face, 2.5)
    beside = LEFT - x
    if beside > 0:
        r = 0.8
        face += r - math.sqrt(r * r - beside ** 2) if beside < 0.95 * r else 0.69 * r + 8 * (beside - 0.95 * r)
    return min(base, face) if z > 65.6 or beside <= 0 else nearer(base, face, 0.8)


def section(x):
    """From the windscreen over the edge down to the foot."""
    up, foot = through(CREST, x), through(FOOT, x)
    top = level(up)
    hood = smooth(6.0, 13.5, up) * (1 - smooth(0, 36, x))
    back = field(x, top)
    out, high, r = 0.9 + 3.1 * hood, 1.9 + 0.9 * hood, 1.5 + 0.9 * hood
    edge, z = back - out, top + high
    rear = 94.2 - 13 * (abs(x) / 75) ** 2
    a, b, c = (rear, 73.4), (edge + (rear - edge) * 0.45, z + 0.4), (edge + r, z)
    line = [tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * s for p, q, s in zip(a, b, c)) for t in (k / 12 for k in range(13))]
    line += [(edge + r - r * math.sin(w), z - r * 1.0 + r * math.cos(w)) for w in (math.pi / 2 * k / 6 for k in range(1, 7))]
    low = (edge, z - r)
    # Under the hood back to the panel, without a corner where there is no hood.
    under = (back, top - 0.5 - 0.4 * hood)
    turn = (edge + 0.15 * out, under[1] + 0.3 * (1 - hood))
    line += [tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * s for p, q, s in zip(low, turn, under)) for t in (k / 5 for k in range(1, 6))]
    line[-1] = (field(x, under[1]), under[1])
    count = 40
    for k in range(1, count + 1):
        z = under[1] + (foot - under[1]) * k / count
        line.append((field(x, z), z))
    y = line[-1][0]
    return line + [(y + 0.8, foot - 0.75), (y + 2.2, foot - 1.15), (y + 6, foot - 1.4), (94.0, foot - 2.5)]


def flowing(looks, suede, nappa, grey):
    """The Ornias 200STX's shells: dark grey, with the stack's face in black."""
    xs = sorted({*[-END + 2 * END * i / 64 for i in range(65)], *[LEFT - 1.3 + 0.13 * i for i in range(11)], *[11.4 + 0.75 * i for i in range(28)]})
    lines = {x: section(x) for x in xs}
    skin = loft(looks.pad, [[(x, *p) for p in lines[x]] for x in xs], closed=False)
    w, h = cluster.WIDE, cluster.HIGH
    mid = (LEFT + RIGHT) / 2
    face = Panel(stack_point(mid, 0), (1, -YAW, 0))
    row = stack("vents")
    shift = [dot(solid.sub(row.o, face.o), c) for c in (face.r, face.u)]
    openings = [(FRONT, rounded(0.12, 0.16, w - 0.12, h - 0.12, 0.2)), *((face, moved(dash.vent_hole(s * 7.6, 0, 7.4, 6.4), shift)) for s in (-1, 1))]
    outer = {}
    for s, x, z in ((-1, -67.4, level(3.4)), (1, 66.4, 69.6)):
        lean = solid.sub((x, field(x, z + 1.5), z + 1.5), (x, field(x, z - 1.5), z - 1.5))
        side = solid.sub((x + 1.5, field(x + 1.5, z), z), (x - 1.5, field(x - 1.5, z), z))
        p = Panel((x, field(x, z), z), side, lean)
        p.o = p.at(0, 0, 0.35)
        outer[s] = p
        openings.append((p, dash.vent_hole(0, 0, 9.4, 5.2)))
    for p, o in openings:
        skin = punch(skin, p, o)
    face, rest = inside(skin, INSERT, -13)
    out = [(grey, t) for _, t in rest] + face
    out += groove(looks, INSERT, lambda x, z, n=0.0: (x, field(x, z) - n, z))
    for s in (-1, 1):
        out += dash.vent(looks, row, s * 7.6, 0, 7.4, 6.4, soft=1.5)
        p = outer[s]
        out += collar(grey, p, 9.4, 5.2, 1.6) + dash.vent(looks, p, 0, 0, 9.4, 5.2, soft=1.6)
    # A frame around the instruments: round shoulders, so that the hood ends in a curve.
    hole = faces.soften([(0.05, 0.05), (w - 0.05, 0.05), (w - 0.05, h - 0.05), (0.05, h - 0.05)], [1.6, 1.6, 6.5, 6.5], 9)
    rim = rounded(-0.5, -0.45, w + 0.5, h + 0.45, 0.3, 4)
    out += FRONT.plate(grey, rim, [hole], 0.55)
    out += faces.facing(loft(looks.pad, [FRONT.ring(hole, 0.55), FRONT.ring(hole, -0.9)], smooth=True), lambda p: solid.sub(FRONT.at(w / 2, h / 2, 0), p))
    out += faces.facing(loft(grey, [FRONT.ring(rim, 0.55), FRONT.ring(rim, -0.4)]), lambda p: solid.sub(p, FRONT.at(w / 2, h / 2, 0)))
    # Cloth in front of the passenger, with a piped edge; the glovebox below it.
    on = lambda x, z, n=0.0: (x, field(x, z) - n, z)
    patch = faces.soften([(22.5, 60.6), (70.5, 60.2), (70.5, 66.4), (25.5, 67.2)], 2.2, 7)
    cloth, out = inside(out, patch)
    out += [(suede, [(panels.add(p, n, 0.10), n, uv) for p, n, uv in t]) for _, t in cloth]
    out += faces.bead(nappa, patch, [(-0.24, -0.3), (-0.24, 0.08), (-0.14, 0.27), (0, 0.32), (0.14, 0.27), (0.24, 0.08), (0.24, -0.3)], on, (0, -1, 0))
    lid = faces.soften([(21.5, 50.9), (66.0, 50.9), (66.0, 58.9), (21.5, 58.9)], 1.2)
    out += groove(looks, lid, on)
    y = field(43.7, 57.4)
    lock = Panel((43.7, y - 0.05, 57.4), (1, 0, 0), (0, field(43.7, 57.9) - field(43.7, 56.9), 1.0))
    out += lock.boss(looks.key, lambda g: rounded(-4.4 - g, -0.8 - g, 4.4 + g, 0.8 + g, 0.75 + g, 6), [(0, -0.4), (0, 0.16), (0.12, 0.30)]) + lock.face(looks.key, rounded(-4.28, -0.68, 4.28, 0.68, 0.63, 6), 0.30)
    out += lock.face(looks.deep, rounded(-3.6, -0.42, 1.6, 0.42, 0.4, 6), 0.31) + loft(looks.chrome, [lock.ring(solid.circle(3.1, 0, r, 24), n) for r, n in ((0.5, 0.3), (0.5, 0.42), (0.4, 0.48), (0, 0.48))])
    for s, x in ((-1, xs[0]), (1, xs[-1])):
        ring = lines[x] if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(lines[x], lines[x][1:] + lines[x][:1])) > 0 else lines[x][::-1]
        tris = [[((x, *p), (s, 0, 0), (0, 0)) for p in t] for t in solid.sheet(ring)]
        out += [(grey, t if s > 0 else t[::-1]) for t in tris]
    # The foot of the stack is open towards the console.
    return out + dash.bridge(looks)


def moved(points, by):
    return [(a + by[0], b + by[1]) for a, b in points]


def inside(tris, outline, left=15):
    """Split by a convex outline (x, z), seen by the driver; only what lies right of `left` is looked at. Returns (inside, outside)."""
    some, rest = [], []
    for t in tris:
        y = sum(p[1] for p, _, _ in t[1]) / 3
        (some if t[1][0][1][1] < -0.1 and y < 75 and min(p[0] for p, _, _ in t[1]) > left else rest).append(t)
    for a, b in zip(outline, outline[1:] + outline[:1]):
        d = b[0] - a[0], b[1] - a[1]
        some, off = panels.clip(some, lambda p: d[0] * (p[2] - a[1]) - d[1] * (p[0] - a[0]))
        rest += off
    return some, rest


def groove(looks, outline, on):
    """A joint, drawn as a dark line that lies in the moulding."""
    return faces.bead(looks.deep, outline, [(-0.13, -0.2), (-0.11, 0.035), (0.11, 0.035), (0.13, -0.2)], on, (0, -1, 0))


def collar(mat, p, w, h, soft):
    """Closes the gap between a flat vent and the moulding it sits in."""
    edge = lambda g: rounded(-w / 2 - g, -h / 2 - g, w / 2 + g, h / 2 + g, soft + g, 6)
    return p.boss(mat, edge, [(-1.5, -2.2), (-1.15, -0.7), (-0.8, -0.05), (-0.45, 0.14), (0.1, 0.16)])


# ---------------------------------------------------------------- test 2

START = -59.4                                               # the long panel begins left of the light switch


def straight(x):
    """The edge above the long panel: level as far as the stack, then falling in one line."""
    up = 15.0 - 6.6 * smooth(-61.5, -73.0, x) if x < 0 else 15.0 - 5.6 * max(0.0, x - RIGHT - 1.5) / (END - RIGHT - 1.5)
    hood = 1 - smooth(RIGHT, RIGHT + 5, x)
    turn = (YAW * (min(max(x, LEFT), RIGHT) - LEFT) + dash.STAND * 0.9 * smooth(LEFT - 9, LEFT, x)) * hood
    _, y, z = cluster.at(0, up)
    return y - 2.6 - 1.0 * hood - turn, z + 2.3, up, y - turn


def long_panel(looks, wood, nappa):
    """Test 2's shells."""
    brown = copy.copy(looks)
    brown.pad = nappa
    top, ends = dash.pad(brown, straight)
    out = top + dash.knees(looks) + dash.glovebox(looks) + dash.bridge(looks)
    w, h = cluster.WIDE, cluster.HIGH
    u = {s: along(dash.VENT[s > 0]) for s in (-1, 1)}
    edge = lambda x0, x1, high=0.4: [(along(x), straight(x)[2] + high) for x in (x1 + (x0 - x1) * i / 40 for i in range(41))]
    out += FRONT.plate(looks.face, [(along(-END), BAND), (along(START), BAND), *edge(-END, START)], [dash.vent_hole(u[-1], 2.2, 9.6, 6.0)], 0)
    out += FRONT.plate(looks.gloss, [(along(START), BAND), (along(LEFT + 0.2), BAND), *edge(START, LEFT + 0.2)], [rounded(0.12, 0.16, w - 0.12, h - 0.12, 0.2)], 0)
    out += FRONT.plate(looks.face, [(along(RIGHT - 0.2), BAND), (along(END), BAND), *edge(RIGHT - 0.2, END)], [dash.vent_hole(u[1], 3.4, 9.6, 6.0)], 0)
    out += dash.vent(looks, FRONT, u[-1], 2.2, 9.6, 6.0) + dash.vent(looks, FRONT, u[1], 3.4, 9.6, 6.0)
    # The stack: gloss down to the radio, grained below.
    block = dash.tower(looks, False)
    cut = Panel(stack_point((LEFT + RIGHT) / 2, 0), (1, -YAW, 0))
    height = lambda p: dot(solid.sub(p, cut.o), cut.u) - LINE
    face, rest = [t for t in block if t[0] == looks.face], [t for t in block if t[0] != looks.face]
    above, below = panels.clip(face, height)
    out += rest + [(looks.gloss, t) for _, t in above] + below
    # One slim bright line frames the long panel.
    place = lambda x, v, n=0.0: cluster.at(along(x), v, n) if x < LEFT - 0.35 else stack_point(max(x, LEFT + 0.05), v, n)
    a, b, low, high = START, RIGHT - 0.75, LINE, 13.9
    frame = [(a, low), (LEFT - 0.9, low), (LEFT + 0.9, low), (b, low), (b, high), (LEFT + 0.9, high), (LEFT - 0.9, high), (a, high)]
    out += faces.bead(looks.trim, faces.soften(frame, [0.9, 0.01, 0.01, 0.9, 0.9, 0.01, 0.01, 0.9], 4), [(-0.16, -0.1), (-0.16, 0.12), (0, 0.22), (0.16, 0.12), (0.16, -0.1)], place, (0, -1, 0.4), step=4)
    # Wood in front of the passenger, between two bright lines; one of them runs on to the left.
    strip = lambda mat, x0, x1, v, n=0.0: loft(mat, [[cluster.at(along(x), v + p, q + n) for p, q in ((0.18, 0), (0.17, 0.14), (0.08, 0.20), (-0.08, 0.20), (-0.17, 0.14), (-0.18, 0))] for x in (x0, x1)], closed=False)
    out += strip(looks.trim, -END, LEFT, BAND + 0.15) + strip(looks.trim, RIGHT, END, BAND + 0.15) + strip(looks.trim, RIGHT, 62.6, BAND + 3.0)
    out += [(wood, t) for _, t in FRONT.plate(wood, rounded(along(RIGHT) - 0.2, BAND + 0.2, along(62.6), BAND + 3.0, 0.05, 2), [], 0.10)]
    out += FRONT.plate(looks.trim, rounded(along(62.45), BAND + 0.2, along(62.8), BAND + 3.17, 0.05, 2), [], 0.17)
    return out + dash.cap(looks, ends[0], -1) + dash.cap(looks, ends[1], 1)


LINE = -2.15                                                # lower edge of the long panel, just below the radio


def parts(kit, looks, wood, more):
    """[(slot, key, title, value, [(mesh, group)], jbeam text)], meshes. more: {key: what every dashboard draws for itself}"""
    uid, table, mesh = kit.uid, [], {}
    for key, title in (("standard", "Standard Dashboard"), ("flowing", "Ornias 200STX: Flowing Dashboard"), ("long", "Test 2: One Long Instrument Panel")):
        mesh[f"{uid}_dash_{key}"] = more[key]
        table.append(("scharf_dash", key, title, 0, [(f"dash_{key}", "CarBody")], ""))
    return table, mesh
