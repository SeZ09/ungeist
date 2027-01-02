"""Two studies of another 200B, outside. Neither belongs to the lore; they are here to be looked at.

Test 1: a black visor across the nose with four round lamps in it, and a red band across the whole rear.
Test 2: a chrome shield that stands up into the bonnet between wide lamps, and an arrow-shaped recess for the number plate.

Coordinates are the body mesh's (centimetres, x right, y forward, z up). The rear is drawn on its own sheet: s runs along the
metal from the middle and around the corner, z is the height, n stands out.
"""
import math

import panels
import solid
from exterior import inside_out
from front import DIVIDE, GLASS, OUT, UPRIGHT, beading, facing, lathe, loft, ribs, round_lamp, surface
from solid import circle, rounded
from vectors import cross, dot, unit

nose = surface
AHEAD, BEHIND = (0, 1, 0), (0, -1, 0)


class Looks:
    def __init__(self, glow, looks, k, paint):
        self.front, self.paint, self.chrome, self.black, self.house, self.edge = k, paint, looks.chrome, k.black, k.house, k.edge
        self.gloss = looks.dark
        self.smoke = glow.add("front_glass_smoke", GLASS, {"highbeam_filament": 0.3}, [0.02, 0.016, 0.01], opacityFactor=0.72,
                              diffuseColor=[0.006, 0.006, 0.007, 0.72], roughnessFactor=0.03)
        self.red, self.amber, self.white = (glow.full[n] for n in ("fixtureglass_brakelight_009", "fixtureglass_indicatorlight_005", "fixtureglass_reversinglight_007"))
        self.panel = glow.plain("study_panel", diffuseColor=[0.42, 0.014, 0.011, 1], roughnessFactor=0.25)
        self.back = glow.plain("study_back", diffuseColor=[0.62, 0.62, 0.62, 1], roughnessFactor=0.55)
        self.plate_lamp, self.letters = looks.plate_lamp, looks.chrome


# ---------------------------------------------------------------- tools

def soften(points, r, steps=5):
    """A closed outline with its corners rounded. r: one radius, or one for each corner"""
    out, many = [], len(points)
    for i, p in enumerate(points):
        a, b, q = points[i - 1], points[(i + 1) % many], r if isinstance(r, (int, float)) else r[i]
        da, db = (min(0.48, q / math.dist(p, o)) for o in (a, b))
        start, end = solid.mix(p, a, da), solid.mix(p, b, db)
        out += [tuple((1 - t) ** 2 * u + 2 * t * (1 - t) * v + t * t * w for u, v, w in zip(start, p, end)) for t in (k / steps for k in range(steps + 1))]
    return out


def dense(points, step, closed=True):
    out = []
    for a, b in zip(points, points[1:] + points[:1] if closed else points[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        out += [solid.mix(a, b, i / n) for i in range(n)]
    return out if closed else out + [points[-1]]


def slope(place, a, b, n, way):
    e = 0.25
    u, v = (solid.sub(place(a + i, b + j, n), place(a - i, b - j, n)) for i, j in ((e, 0), (0, e)))
    c = unit(cross(u, v))
    o = place(a, b, n + 1)
    return c if dot(c, solid.sub(o, place(a, b, n))) > 0 else tuple(-x for x in c)


def spread(mat, outline, holes, place, n, way, step=3.0):
    """A flat drawing with holes laid onto a curved sheet."""
    flat = panels.fine([(None, [((a, b, 0), (0, 0, 1), (0, 0)) for a, b in t]) for t in solid.sheet(outline, holes)], step)
    out = []                                                # the nose has a crease: each side of it keeps its own shading
    for part, side in zip(panels.clip(flat, lambda p: p[1] - UPRIGHT), (max, min)):
        level = lambda z: side(z, UPRIGHT + (0.3 if side is max else -0.3))
        out += [(mat, [(place(p[0], p[1], n), slope(place, p[0], level(p[1]), n, way), (0, 0)) for p, _, _ in t]) for _, t in part]
    return facing(out, way)


def wall(mat, outline, place, n0, n1, outwards=False):
    """The side of an opening."""
    tris = loft(mat, [[place(*p, n) for p in outline] for n in (n0, n1)])
    c = place(*(sum(p[i] for p in outline) / len(outline) for i in (0, 1)), (n0 + n1) / 2)
    inwards = sum(dot(q, solid.sub(c, p)) for _, t in tris for p, q, _ in t) > 0
    return tris if inwards != outwards else inside_out(tris)


def bead(mat, path, section, place, way, closed=True, step=1.6):
    return facing(beading(mat, dense(path, step, closed), section, place, 0.05, closed), way)


def where(tris, f):
    return panels.clip(tris, f)[0]


def beyond(tris, outline):
    """What of the triangles lies outside a convex outline (x, z), seen from ahead or behind."""
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1])) < 0:
        outline = outline[::-1]
    out = []
    for a, b in zip(outline, outline[1:] + outline[:1]):
        d = b[0] - a[0], b[1] - a[1]
        tris, off = panels.clip(tris, lambda p: d[0] * (p[2] - a[1]) - d[1] * (p[0] - a[0]))
        out += off
    return out


# ---------------------------------------------------------------- front 1: the visor

ROUND = ((42.6, "high"), (58.9, "low"))
VISOR = (-67.6, 41.9, 67.6, 59.5)
EDGE = ((-0.55, -0.9), (-0.55, 0.12), (-0.35, 0.34), (0, 0.42), (0.35, 0.34), (0.55, 0.12), (0.55, -0.9))


def visor(k, eagle):
    """One black glass from indicator to indicator; the four lamps look through round windows in it."""
    x0, z0, x1, z1 = VISOR
    middle, radius, deep = 49.9, 7.2, 1.7
    surface = lambda x, z, n=0.0: nose(x, z, n + 0.45)      # clear of the sheet metal
    frame = rounded(x0, z0, x1, z1, 1.6, 6)
    windows = [circle(s * c, middle, radius + 0.55, 40) for s in (-1, 1) for c, _ in ROUND]
    out = spread(k.gloss, rounded(x0 - 0.1, z0 - 0.1, x1 + 0.1, z1 + 0.1, 1.6, 6), [circle(s * c, middle, radius + 0.1, 40) for s in (-1, 1) for c, _ in ROUND], surface, -deep, AHEAD)
    out += wall(k.house, frame, surface, -0.1, -deep)
    for s in (-1, 1):
        for c, beam in ROUND:
            out += round_lamp(k.front, s * c, middle, deep - 0.45, beam, radius, glass=False)
            # Its window: clear, with a slim bright ring, flush with the visor.
            ring = circle(s * c, middle, radius + 0.55, 48)
            out += ribs(spread(k.front.ribbed, ring, [], surface, 0.02, AHEAD, 4))
            out += bead(k.chrome, ring, [(-0.20, -0.4), (-0.20, 0.05), (-0.04, 0.30), (0.18, 0.28), (0.34, 0.05), (0.34, -2.6)], surface, AHEAD, step=3)
    for i in range(7):                                      # slats between the lamps, seen faintly through the glass
        z = 44.6 + 2.0 * i
        xs = [-30 + 3 * j for j in range(21)]
        out += facing(loft(k.gloss, [[surface(x, z - 0.35, -0.9), surface(x, z - 0.5, -1.7), surface(x, z + 0.5, -1.7), surface(x, z + 0.35, -0.9)] for x in xs], closed=False, smooth=False), AHEAD)
        out += facing(loft(k.edge, [[surface(x, z - 0.35, -0.9), surface(x, z, -0.6), surface(x, z + 0.35, -0.9)] for x in xs], closed=False), AHEAD)
    out += spread(k.smoke, frame, windows, surface, 0.0, AHEAD)
    out += bead(k.gloss, frame, EDGE, surface, AHEAD)
    # From the bumper up to the visor, and the bright line that dips to a point.
    for a, b in zip(range(-28, 28, 2), range(-26, 30, 2)):
        out += panels.face(k.black, surface(b, 37.4, -0.5), surface(a, 37.4, -0.5), surface(a, z0 + 0.3, -0.4), surface(b, z0 + 0.3, -0.4))
    line = [(-67.9, 41.2), (-16, 41.2), (0, 38.5), (16, 41.2), (67.9, 41.2)]
    out += bead(k.chrome, line, [(-0.45, -0.9), (-0.45, 0.75), (-0.27, 1.02), (0, 1.12), (0.27, 1.02), (0.45, 0.75), (0.45, -0.9)], surface, AHEAD, False)
    # The eagle in the middle.
    big, size = 4.0, 1.28
    at = lambda u, v, n: surface(u, middle + v * OUT[1], n)
    turned = lambda r, n: [at(r * math.cos(a), r * math.sin(a), n) for a in (2 * math.pi * i / 48 for i in range(48))]
    ring = loft(k.chrome, [turned(r, n) for r, n in ((big + 0.45, -0.1), (big + 0.45, 0.35), (big + 0.28, 0.62), (big + 0.05, 0.62), (big - 0.08, 0.38))])
    out += facing(ring, AHEAD) + facing(solid.disc(k.gloss, turned(big, 0.38)), AHEAD)
    return out + [(m, [(at(p[0] * size, p[2] * size, 0.42 + p[1]), n, uv) for p, n, uv in t]) for m, t in eagle]


# ---------------------------------------------------------------- front 2: the shield

SHIELD = [(-19.8, 64.3), (19.8, 64.3), (17.6, 43.8), (0, 37.5), (-17.6, 43.8)]
HEADER = 61.3                                               # the chrome above the blades starts here
SEAM = 59.9                                                 # above this it belongs to the bonnet and opens with it
LAMP = [(28.4, 42.2), (67.3, 42.2), (67.3, 59.1), (32.0, 59.1)]
SPLIT = 47.6
BONNET = ((213.5, 59.7), (211.2, 60.0), (209.4, 62), (203.4, 64), (192.4, 66), (178.8, 68), (163.9, 70), (150, 71.6))


def stand(x, z, n=0.0):
    """The shield's own face: nearly upright, a little round, drawn forward in the middle."""
    return (x, 218.2 - 0.19 * (z - 44) - 0.0042 * x * x + 0.9 * max(0.0, 1 - abs(x) / 18) + n, z + 0.19 * n)


def half(z):
    (a, top), (b, low) = SHIELD[1], SHIELD[2]
    return b + (a - b) * (z - low) / (top - low)


def sheet_of_bonnet(x, y):
    y += 0.0050 * x * x
    for (a, p), (b, q) in zip(BONNET, BONNET[1:]):
        if y >= b:
            break
    return p + (q - p) * (min(a, y) - a) / (b - a)


def shield(k):
    """(what stays on the nose, what belongs to the bonnet)"""
    outline = soften(SHIELD, [2.6, 2.6, 2.4, 1.6, 2.4])
    out, count = [], 8
    foot = lambda x: 37.5 + 6.3 * min(1, abs(x) / 17.6)
    for i in range(-count, count + 1):
        f, wide, lift = i / (count + 0.75), 0.26 if i else 0.80, 0.0 if i else 0.85
        zs = [foot(f * 17.0) + 1.0 + (HEADER + 0.3 - foot(f * 17.0) - 1.0) * j / 8 for j in range(9)]
        x = lambda z: f * (half(max(z, 43.8)) - 0.4)
        out += facing(loft(k.black, [[stand(x(z) + a, z, n) for a, n in ((-wide, -4.4), (-wide, -1.1), (wide, -1.1), (wide, -4.4))] for z in zs], closed=False, smooth=False), AHEAD)
        line = [(-wide, -1.1), (-0.6 * wide, -0.5 + lift), (0, -0.3 + 1.3 * lift), (0.6 * wide, -0.5 + lift), (wide, -1.1)]
        out += facing(loft(k.edge if i else k.chrome, [[stand(x(z) + a, z, n) for a, n in line] for z in zs], closed=False), AHEAD)
    out += spread(k.black, outline[::-1], [], stand, -4.4, AHEAD, 5)
    # The broad chrome band across the top, and the shell all round.
    w = half(HEADER) - 0.3
    out += spread(k.chrome, [(-w, HEADER), (w, HEADER), (half(64.0) - 0.3, 64.0), (-half(64.0) + 0.3, 64.0)], [], stand, 0.25, AHEAD)
    out += facing(loft(k.chrome, [[stand(-w + 2 * w * j / 16, HEADER + a, n) for a, n in ((0.0, 0.25), (-0.18, 0.05), (-0.20, -1.5))] for j in range(17)], closed=False), lambda p: (0, 0.3, -1))
    shell = [(-0.90, -4.4), (-0.90, -0.2), (-0.85, 0.45), (-0.60, 0.90), (-0.15, 1.16), (0.40, 1.12), (0.80, 0.80), (0.95, 0.30), (0.95, -6.5)]
    out += bead(k.chrome, outline, shell, stand, AHEAD)
    low, high = panels.clip(out, lambda p: SEAM - p[2])
    return low, high + ridge(k)


def ridge(k):
    """The bonnet rises towards the shield and runs out behind it."""
    smooth = lambda t: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, t)))
    rows = []
    for i in range(25):
        y = 213.0 - 40.0 * (i / 24) ** 1.15
        rise = max(0.0, 63.8 + 0.096 * (213.0 - y) - sheet_of_bonnet(0, y))
        wide, soft = 19.4 - 3.0 * i / 24, 2.2 + 4.5 * i / 24
        xs = [s * (wide - soft * (1 - t)) for s, t in [(-1, 1 - j / 9) for j in range(10)]] + [(wide - soft) * (-1 + 2 * j / 8) for j in range(1, 8)] + [wide - soft * (1 - j / 9) for j in range(10)]
        rows.append([(x, y, sheet_of_bonnet(x, y) - 0.12 + (rise + 0.12) * smooth((wide - abs(x)) / soft)) for x in xs])
    return facing(loft(k.paint, rows, closed=False), (0, 0, 1))


def wide_lamps(k):
    """Body colour between the shield and one wide ribbed lamp a side, whose inner edge runs beside the shield's flank."""
    out, deep = [], 2.6
    inside = [(-half(60.1) + 0.5, 60.1), (half(60.1) - 0.5, 60.1), (17.0, 43.8), (0.9, 38.0), (-0.9, 38.0), (-17.0, 43.8)]
    for s in (-1, 1):
        mine = lambda q: [(s * a, b) for a, b in q][::s]
        hole = mine(soften(LAMP, 1.5))
        out += spread(k.paint, mine([(26.7, 39.9), (DIVIDE - 0.1, 39.9), (DIVIDE - 0.1, 60.1), (26.7, 60.1)]), [hole], surface, 0.30, AHEAD)
        flank = [(0.0, 37.5), (26.7, 37.5), (26.7, 60.1), (half(60.1) - 1.0, 60.1), (16.8, 43.8), (0.0, 37.9)]
        out += spread(k.paint, mine(flank), [], surface, 0.30, AHEAD)
        out += wall(k.house, hole, surface, -0.4, -deep)
        out += bead(k.gloss, hole, [(-0.75, -0.6), (-0.75, 0.42), (-0.55, 0.60), (0.35, 0.60), (0.55, 0.38), (0.55, -1.0)], surface, AHEAD)
        low, high = LAMP[0][1], LAMP[3][1]
        lean = lambda z: LAMP[0][0] + (LAMP[3][0] - LAMP[0][0]) * (z - low) / (high - low)
        cells = (([(lean(low) + 0.3, low + 0.2), (SPLIT, low + 0.2), (SPLIT, high - 0.2), (lean(high) + 0.3, high - 0.2)], "high"),
                 ([(SPLIT, low + 0.2), (LAMP[1][0] - 0.3, low + 0.2), (LAMP[1][0] - 0.3, high - 0.2), (SPLIT, high - 0.2)], "low"))
        for shape, beam in cells:
            c = tuple(sum(p[i] for p in shape) / 4 for i in (0, 1))
            soft = soften(shape, 1.6)
            steps = (1.0, 0.9, 0.78, 0.64, 0.5, 0.35, 0.16)
            out += facing(loft(k.front.mirror[beam], [[surface(s * (c[0] + f * (a - c[0])), c[1] + f * (b - c[1]), -deep - 5.6 * (1 - f * f)) for a, b in soft] for f in steps]), AHEAD)
            m = surface(s * c[0], c[1], -deep - 5.4)
            turn = lambda mat, line, sides: lathe(mat, m, OUT, line, sides)
            out += turn(k.black, [(1.7, -0.2), (1.7, 0.4), (0.9, 0.5)], 20) + turn(k.front.bulb[beam], [(0.75, 0.4), (0.75, 2.6), (0.5, 3.1), (0, 3.3)], 16)
            if beam == "low":
                out += turn(k.chrome, [(1.0, 2.6), (1.45, 3.0), (1.45, 3.9), (0, 4.4)], 20)
        out += solid.hose(k.house, [surface(s * SPLIT, z, -1.6) for z in (low, high)], 0.35, 6, 2)
        inner = mine(soften([(a + (0.3 if i in (0, 3) else -0.3), b + (0.3 if i < 2 else -0.3)) for i, (a, b) in enumerate(LAMP)], 1.3))
        out += ribs(spread(k.front.ribbed, inner, [], surface, 0.12, AHEAD, 5))
        out += bead(k.chrome, inner, [(-0.22, -0.5), (-0.22, 0.12), (0, 0.30), (0.22, 0.12), (0.22, -0.5)], surface, AHEAD)
    return out


# ---------------------------------------------------------------- the sheet of the rear

SHEET = ((0, -241.1), (16, -241.0), (32, -240.8), (40, -240.55), (48, -240.2), (56, -239.75), (62, -239.3), (66, -238.85), (69, -238.4), (71.5, -237.8), (73.3, -236.9), (74.8, -234.9), (76, -231.9),
         (77.2, -228.3), (78.4, -223.4), (80, -215.8), (81, -210.5), (82, -204.0), (83, -197.6), (84, -189.8))
LINE = [p[:2] for p in solid.curve([(*p, 0.0) for p in SHEET], 5)]
WAY = [0.0]
for _a, _b in zip(LINE, LINE[1:]):
    WAY.append(WAY[-1] + math.dist(_a, _b))
CORNER = 93.0                                               # the lamps end here, around the corner


def along_sheet(s):
    s = min(max(s, 0), WAY[-1] - 0.01)
    i = next(i for i, w in enumerate(WAY[1:]) if w > s)
    return solid.mix(LINE[i], LINE[i + 1], (s - WAY[i]) / (WAY[i + 1] - WAY[i]))


def rear(s, z, n=0.0):
    side, t = -1 if s < 0 else 1, abs(s)
    (x, y), a, b = along_sheet(t), along_sheet(max(0, t - 0.9)), along_sheet(t + 0.9)
    d = unit((b[0] - a[0], b[1] - a[1], 0)) if t > 0.9 else (1, 0, 0)
    y += 0.075 * (z - 58.5) if z < 58.5 else 0.08 * (z - 58.5) + 0.12 * max(0.0, z - 62.5)
    return (side * (x + n * d[1]), y - n * d[0], z + 0.075 * n)


def lens(mat, left, right, z0, z1, n=1.0, pitch=1.55, deep=0.22):
    """A tail lamp's glass with horizontal ribs. left and right: where it ends, as functions of the height (left < right)"""
    edge = 0.45
    count = max(2, round((z1 - z0 - 2 * edge) / pitch))
    step = (z1 - z0 - 2 * edge) / count / 2
    levels = [(z0, 0.15), (z0 + 0.12, n - 0.28), (z0 + edge, n - 0.02)]
    for i in range(1, 2 * count + 1):
        levels.append((z0 + edge + i * step, n + (deep if i % 2 else 0)))
    levels += [(z1 - 0.12, n - 0.28), (z1, 0.15)]

    many = max(2, math.ceil((right(z0) - left(z0)) / 2.0))

    def even(z, h):
        a, b = left(z), right(z)
        pts = [(a, 0.15), (a + 0.12, n - 0.28), *[(a + 0.4 + (b - a - 0.8) * j / many, n + 9) for j in range(many + 1)], (b - 0.12, n - 0.28), (b, 0.15)]
        return [rear(s, z, min(h, q)) for s, q in pts]
    out = []
    for a, b in zip(levels, levels[1:]):
        out += loft(mat, [even(*a), even(*b)], closed=False)
    out = facing(out, lambda p: (0.5 * p[0] / 80, -1, 0))
    return [(m, [(p, q, (-0.0057 * p[0] + 0.0057 * p[1], -0.0044 * p[2])) for p, q, _ in t]) for m, t in out]


def backing(k, outline):
    return spread(k.back, outline, [], rear, 0.70, lambda p: (p[0] / 80, -1, 0), 2.2)


FRAME = ((-0.55, 0.0), (-0.55, 0.95), (-0.42, 1.22), (-0.10, 1.32), (0.28, 1.22), (0.40, 0.95), (0.40, 0.05))
OUTSIDE = lambda p: (p[0] / 80, -1, 0)
LID = 36.5


def apart(tris):
    """(on the body, on the boot lid), with the gap between them"""
    lid, rest = panels.clip(tris, lambda p: LID - 0.22 - abs(p[0]))
    return where(rest, lambda p: abs(p[0]) - LID - 0.22), lid


def band(k, plate, lid, beside):
    """Test 1. plate: the number plate's triangles, lid: the paint of the lid's lower part, beside: the paint around the old lamps. {group: triangles}"""
    low, high, mid = 41.4, 57.5, 49.7
    fixed = lambda v: lambda z: v
    everything = backing(k, soften([(-CORNER, low), (CORNER, low), (CORNER, high), (-CORNER, high)], 1.2))
    inner, outer = 31.8, 66.0
    for s in (-1, 1):
        pair = lambda a, b: (fixed(min(s * a, s * b)), fixed(max(s * a, s * b)))
        for z0, z1, end in ((low + 0.3, mid - 0.25, k.white), (mid + 0.25, high - 0.3, k.amber)):
            everything += lens(k.red, *pair(inner + 0.25, outer - 0.12), z0, z1) + lens(end, *pair(outer + 0.12, CORNER - 0.3), z0, z1)
        xs = [s * (inner + (CORNER - 0.4 - inner) * i / 40) for i in range(41)]
        everything += facing(loft(k.gloss, [[rear(x, mid + a, n) for a, n in ((-0.3, 0.1), (-0.3, 0.85), (0.3, 0.85), (0.3, 0.1))] for x in xs], closed=False, smooth=False), OUTSIDE)
    everything += lens(k.panel, fixed(-inner), fixed(inner), low + 0.3, high - 0.3, 1.0, 1.55, 0.08)
    everything += bead(k.gloss, soften([(-CORNER, low), (CORNER, low), (CORNER, high), (-CORNER, high)], 1.2), FRAME, rear, OUTSIDE)
    everything += solid.write(k.letters, "UNGEIST", 0, mid - 0.1, 5.2, 0.85, lambda a, b: rear(a, b, 1.16), unit((0, -1, 0.075)), gap=.42, full=True)
    body, own = apart(everything)
    slit = []
    for s in (-1, 1):
        slit += spread(k.black, [(s * LID - 0.5, low), (s * LID + 0.5, low), (s * LID + 0.5, high), (s * LID - 0.5, high)], [], rear, 0.30, BEHIND)
    # The plate moves into the bumper, on a holder with a lamp at each end of its upper edge.
    moved = [(m, [((p[0], p[1] - 4.6, p[2] - 31.2), n, uv) for p, n, uv in t]) for m, t in plate]
    holder = lambda g: [(a, b) for a, b in rounded(-26.9 - g, 12.3 - g, 26.9 + g, 24.3 + g, 0.8 + g, 4)]
    face = -243.95
    box = loft(k.black, [[(a, y, b) for a, b in holder(g)] for g, y in ((0.0, -234.0), (0.0, face + 0.5), (-0.25, face + 0.1), (-0.5, face))])
    box = box if sum(q[2] * (p[2] - 18) + q[0] * p[0] for _, t in box for p, q, _ in t) > 0 else inside_out(box)
    box += solid.flat(k.black, [(a, face, b) for a, b in holder(-0.5)], BEHIND)
    for s in (-1, 1):
        box += panels.box(k.black, (s * 12 - 3.0, face - 1.9, 23.9), (s * 12 + 3.0, face + 0.4, 25.0)) + panels.box(k.plate_lamp, (s * 12 - 2.3, face - 1.6, 23.75), (s * 12 + 2.3, face - 0.2, 23.95))
    return {"CarBody": beside + body + slit, "scharf_boot": lid + own, "scharf_trim_bumper_r": moved + box}


ARROW = [(-31.5, 42.1), (31.5, 42.1), (35.2, 53.9), (0, 58.9), (-35.2, 53.9)]
SINK = 1.7                                                  # how deep the plate lies


def arrow(k, plate, lid, beside):
    """Test 2: lamps with a slanting inner edge beside a recess that ends in a point. Deep ribs, so that dirt stays in the hollows."""
    low, high, mid = 41.4, 57.8, 49.9
    body = list(beside)
    lean = lambda z: 37.5 + 7.0 * (z - low) / (high - low)
    for s in (-1, 1):
        mine = lambda a, b: ((lambda z: a(z)), (lambda z: b(z))) if s > 0 else ((lambda z: -b(z)), (lambda z: -a(z)))
        end, inner = lambda z: CORNER - 0.3, lambda z: lean(z) + 0.35
        shape = soften([(s * lean(low), low), (s * CORNER, low), (s * CORNER, high), (s * lean(high), high)][::s], 1.2)
        body += backing(k, shape)
        for z0, z1, parts in ((low + 0.3, mid - 0.25, ((inner, lambda z: 56.9, k.white), (lambda z: 57.1, end, k.red))),
                              (mid + 0.25, high - 0.3, ((inner, lambda z: 65.9, k.red), (lambda z: 66.1, end, k.amber)))):
            for a, b, mat in parts:
                body += lens(mat, *mine(a, b), z0, z1, 1.05, 2.0, 0.48)
        xs = [lean(mid) + (CORNER - 0.4 - lean(mid)) * i / 32 for i in range(33)]
        body += facing(loft(k.gloss, [[rear(s * x, mid + a, n) for a, n in ((-0.3, 0.1), (-0.3, 0.9), (0.3, 0.9), (0.3, 0.1))] for x in xs], closed=False, smooth=False), OUTSIDE)
        body += bead(k.gloss, shape, FRAME, rear, OUTSIDE)
    outline = soften(ARROW, [1.6, 1.6, 1.6, 0.9, 1.6])
    own = beyond(lid, outline)
    own += spread(k.paint, outline, [], rear, -SINK, BEHIND) + wall(k.paint, outline, rear, 0.05, -SINK)
    own += bead(k.chrome, outline, [(-0.45, -0.3), (-0.45, 0.25), (-0.25, 0.55), (0.05, 0.62), (0.30, 0.45), (0.42, 0.15), (0.42, -0.6)], rear, BEHIND)
    own += [(m, [((p[0], p[1] - 1.25, p[2] - 1.15), n, uv) for p, n, uv in t]) for m, t in plate]
    for s in (-1, 1):
        x = s * 9.0
        z = 58.9 - 5.0 * 12 / 35.2
        own += panels.box(k.black, (x - 3.0, -241.6, z - 1.2), (x + 3.0, -238.5, z)) + panels.box(k.plate_lamp, (x - 2.3, -241.3, z - 1.35), (x + 2.3, -239.0, z - 1.18))
    return {"CarBody": body, "scharf_boot": own}


def rears(k, look, lid):
    """{kind of trim: {group: triangles}}. look: the standard rear's pieces, lid: the painted sheet of the boot lid around the plate"""
    plate = [t for t in look["plate"] if "numberplate" in t[0]]
    if len(plate) < 40:
        raise SystemExit("patch failed: number plate")
    lid = [(k.paint, t[1]) for t in lid]
    # The export has holes for its lamps; they are closed beside the new ones.
    beside = [t for x in (-1, 1) for t in spread(k.paint, [(x * a, b) for a, b in [(LID + 0.25, 40.0), (73.2, 40.0), (73.2, 59.0), (LID + 0.25, 59.0)]][::x], [], rear, 0.05, BEHIND)]
    return {kind: make(k, plate, lid, beside) for kind, make in (("band", band), ("arrow", arrow))}
