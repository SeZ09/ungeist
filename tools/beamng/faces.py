"""The faces and tails drawn for version 17: seven fronts for the car of 1982, three facelifts for 1986, two for the Ornias and
three for Test 2. Each is a list of outlines; the same few tools turn them into lamps, grilles and sheet metal.

Coordinates are the body mesh's (centimetres, x right, y forward, z up). Both ends are drawn on sheets of their own: u runs along
the metal from the middle and around the corner, z is the height, n stands out.
"""
import math
import re

import dash
import letters
import panels
import solid
from exterior import inside_out
from front import GLASS, LEAN, RIB, UPRIGHT, beading, facing, lathe, loft, round_lamp, surface
from solid import circle, rounded
from vectors import cross, dot, unit

AHEAD, BEHIND = (0, 1, 0), (0, -1, 0)


class Looks:
    def __init__(self, glow, looks, k, paint):
        self.front, self.paint, self.chrome, self.black, self.house, self.edge = k, paint, looks.chrome, k.black, k.house, k.edge
        self.gloss = looks.dark
        self.red, self.white = (glow.full[n] for n in ("fixtureglass_brakelight_009", "fixtureglass_reversinglight_007"))
        sides = [m for m in glow.old if re.search(r"fixtureglass_indicatorlight_005_[0-9a-z]+$", m)]
        if len(sides) != 2:
            raise SystemExit(f"patch failed: rear indicators {sides}")
        self.amber = dict(zip((-1, 1), sorted(sides)))      # the export names the left one first
        self.back = glow.plain("study_back", diffuseColor=[0.62, 0.62, 0.62, 1], roughnessFactor=0.55)
        self.plate_lamp, self.letters = looks.plate_lamp, looks.chrome
        prism = dict(normalMap="scharf_flutes_n.dds", normalMapStrength=0.9, roughnessFactor=0.07)
        self.turn, self.clear = {}, {}
        for s, side in ((-1, "L"), (1, "R")):
            signal = {f"signal_{side}_filament": 1}
            self.turn[s] = glow.add(f"front_glass_indicator_{side.lower()}", None, signal, [1, 0.40, 0.03], diffuseColor=[0.95, 0.42, 0.05, 1], **prism)
            self.clear[s] = glow.add(f"front_glass_clear_indicator_{side.lower()}", None, signal, [1, 0.40, 0.03], diffuseColor=[0.80, 0.81, 0.82, 1], **prism)
        self.satin = glow.plain("front_satin", diffuseColor=[0.30, 0.30, 0.31, 1], roughnessFactor=0.34, metallicFactor=0.9)
        self.eye = {n: glow.add(f"front_lens_{n}", "chromefixture", v, [1, 0.88, 0.62], diffuseColor=[0.34, 0.36, 0.40, 1], roughnessFactor=0.05, metallicFactor=0.85)
                    for n, v in (("low", {"lowbeam_filament": 1}), ("high", {"highbeam_filament": 1}))}
        self.smoke = glow.add("front_glass_smoke", GLASS, {"highbeam_filament": 0.3}, [0.02, 0.016, 0.01], opacityFactor=0.34,
                              diffuseColor=[0.05, 0.052, 0.056, 0.34], roughnessFactor=0.03)
        self.plate = glow.plain("plate_white", diffuseColor=[0.78, 0.80, 0.76, 1], roughnessFactor=0.35)
        self.green = glow.plain("plate_green", diffuseColor=[0.008, 0.16, 0.055, 1], roughnessFactor=0.45)
        self.wood = None                                    # walnut, which the cabin brings
        self.fluted = glow.add("front_glass_fluted", GLASS, {"lowbeam_filament": 1, "highbeam_filament": 1}, [0.14, 0.105, 0.065],
                               opacityFactor=0.36, diffuseColor=[0.86, 0.88, 0.89, 0.36], roughnessFactor=0.05, normalMap="scharf_flutes_n.dds", normalMapStrength=1.6)
        self.slate = glow.plain("shield_blue", diffuseColor=[0.010, 0.035, 0.135, 1], roughnessFactor=0.15)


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


def wound(tris):
    """Every triangle runs anticlockwise around its own normals."""
    out = []
    for m, t in tris:
        a, b, c = (p for p, _, _ in t)
        ahead = dot(cross(solid.sub(b, a), solid.sub(c, a)), tuple(sum(n[i] for _, n, _ in t) for i in range(3)))
        out.append((m, list(t) if ahead >= 0 else [t[0], t[2], t[1]]))
    return out


def spread(mat, outline, holes, place, n, way, step=3.0):
    """A flat drawing with holes laid onto a curved sheet."""
    flat = panels.fine([(None, [((a, b, 0), (0, 0, 1), (0, 0)) for a, b in t]) for t in solid.sheet(outline, holes)], step)
    out = []                                                # the nose has a crease: each side of it keeps its own shading
    for part, side in zip(panels.clip(flat, lambda p: p[1] - UPRIGHT), (max, min)):
        level = lambda z: side(z, UPRIGHT + (0.3 if side is max else -0.3))
        out += [(mat, [(place(p[0], p[1], n), slope(place, p[0], level(p[1]), n, way), (0, 0)) for p, _, _ in t]) for _, t in part]
    return wound(facing(out, way))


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


# ---------------------------------------------------------------- the sheet of the front

# At z = 50: along the nose to x = 72, then around the corner and back along the wing.
NOSE = ((72, 206.2), (74, 205.9), (76, 205.1), (78, 203.7), (79.2, 202.3), (80.2, 200.6), (81, 198.7), (81.6, 196), (82.22, 193), (82.75, 190), (83.2, 187), (83.48, 184), (83.76, 181), (84.04, 178))
PATH = [p[:2] for p in solid.curve([(*p, 0.0) for p in NOSE], 4)]
RUN = [72.0]
for _a, _b in zip(PATH, PATH[1:]):
    RUN.append(RUN[-1] + math.dist(_a, _b))
# How far the wing leans inwards above and outwards below.
WING = ((38, 0.30), (41, 0.30), (44, 0.25), (47, 0.15), (50, 0.0), (53, -0.15), (56, -0.85), (58, -1.4), (60, -2.2), (63, -3.6))


def between(table, x):
    for (a, p), (b, q) in zip(table, table[1:]):
        if x <= b:
            break
    return p + (q - p) * (min(max(x, table[0][0]), table[-1][0]) - a) / (b - a)


def run_to(y):
    """How far along the sheet the wing reaches back to y."""
    return next(r + (a[1] - y) / (a[1] - b[1]) * (q - r) for a, b, r, q in zip(PATH, PATH[1:], RUN, RUN[1:]) if b[1] <= y)


def nose(u, z, n=0.0):
    s, t = -1 if u < 0 else 1, abs(u)
    if t <= 70:
        return surface(u, z, n)
    if t < 72:                                              # the two descriptions meet here
        a, b, f = surface(s * t, z, n), nose(s * 72.001, z, n), (t - 70) / 2
        return tuple(p + f * (q - p) for p, q in zip((s * t, a[1], a[2]), (s * t, b[1], b[2])))
    t = min(t, RUN[-1] - 0.01)
    i = next(i for i, r in enumerate(RUN[1:]) if r > t)
    (x0, y0), (x1, y1) = PATH[i], PATH[i + 1]
    f = (t - RUN[i]) / (RUN[i + 1] - RUN[i])
    x, y, d = x0 + f * (x1 - x0), y0 + f * (y1 - y0), unit((x1 - x0, y1 - y0, 0))
    w = min(1.0, max(0.0, (89 - t) / 13))                   # the nose leans back, the wing leans inwards
    way = unit((-d[1], d[0], 0.45 * w + 0.16 * (1 - w)))
    return (s * (x + between(WING, z) * (1 - w) + n * way[0]), y + w * LEAN * (max(z, UPRIGHT) - 50) + n * way[1], z + n * way[2])


AROUND = lambda p: (p[0] / 60, 1, 0)


def laid(mat, tris, place, n, way, uv=None):
    """Flat triangles ((u, z) in p[0], p[2]) laid onto a sheet. n: a number or a function of u"""
    high = n if callable(n) else lambda u: n
    out = []
    for part, side in zip(panels.clip(tris, lambda p: p[2] - UPRIGHT), (max, min)):
        level = lambda z: side(z, UPRIGHT + (0.3 if side is max else -0.3))
        out += [(mat, [(place(p[0], p[2], high(p[0])), slope(place, p[0], level(p[2]), high(p[0]), way(p) if callable(way) else way), (p[0] / uv, p[2] / uv) if uv else (0, 0)) for p, _, _ in t]) for _, t in part]
    return wound(facing(out, way))


def convex(shape):
    return shape if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(shape, shape[1:] + shape[:1])) > 0 else shape[::-1]


def inside(tris, shape):
    """What of the flat triangles lies inside a convex outline."""
    shape = convex(shape)
    for a, b in zip(shape, shape[1:] + shape[:1]):
        d = b[0] - a[0], b[1] - a[1]
        tris = where(tris, lambda p: d[0] * (p[2] - a[1]) - d[1] * (p[0] - a[0]))
    return tris


def metal(mat, shape, holes, n, place=None, way=AROUND, step=4.0):
    """A piece of the nose's skin, a convex outline less convex holes."""
    us, zs = [p[0] for p in shape], [p[1] for p in shape]
    grid = lambda a, b, d: [a + (b - a) * i / max(1, math.ceil((b - a) / d)) for i in range(max(1, math.ceil((b - a) / d)) + 1)]
    lo, hi = min(us), max(us)
    lines = grid(max(lo, -72), min(hi, 72), step) if lo < 72 and hi > -72 else []
    lines = (grid(lo, min(hi, -72), 1.6)[:-1 if lines else None] if lo < -72 else []) + lines + (grid(max(lo, 72), hi, 1.6)[1 if lines else 0:] if hi > 72 else [])
    flat, up = [], (0, -1, 0)
    for a, b in zip(lines, lines[1:]):
        rows = grid(min(zs), max(zs), step)
        for c, d in zip(rows, rows[1:]):
            q = [((a, 0, c), up, (0, 0)), ((b, 0, c), up, (0, 0)), ((b, 0, d), up, (0, 0)), ((a, 0, d), up, (0, 0))]
            flat += [(None, [q[0], q[1], q[2]]), (None, [q[0], q[2], q[3]])]
    flat = inside(flat, shape)
    for h in holes:
        flat = beyond(flat, h)
    return laid(mat, flat, place or nose, n, way)


def mirrored(shape, s):
    return [(s * a, b) for a, b in shape][::s]


def clockwise(shape):
    return convex(shape)[::-1]


def frame(mat, shape, section, place, way, soft=0.8, wide=1.0, step=1.6):
    """A bar along a closed outline. section: (outwards, height)"""
    return bead(mat, clockwise(soften(shape, soft)), [(a * wide, b) for a, b in section], place, way, step=step)


SEAL = ((-0.45, -1.2), (-0.45, 0.10), (-0.30, 0.28), (0.25, 0.28), (0.42, 0.10), (0.42, -1.0))
BRIGHT = ((-0.55, -1.2), (-0.55, 0.20), (-0.38, 0.52), (0, 0.64), (0.38, 0.52), (0.55, 0.20), (0.55, -1.0))


# ---------------------------------------------------------------- lamps

def bowl(k, s, shape, beam, deep, centre=None, soft=1.4):
    """A reflector that fills its part of the lamp, with the bulb in the middle."""
    c = centre or tuple(sum(p[i] for p in shape) / len(shape) for i in (0, 1))
    edge = soften(shape, soft, 3)
    out = facing(loft(k.front.mirror[beam], [[nose(s * (c[0] + f * (a - c[0])), c[1] + f * (b - c[1]), -deep - 5.2 * (1 - f * f)) for a, b in edge] for f in (1.0, 0.86, 0.70, 0.52, 0.32, 0.14)]), AHEAD)
    m, way = nose(s * c[0], c[1], -deep - 5.0), unit((s * 0.10, 1, 0.42))
    turn = lambda mat, line, sides: lathe(mat, m, way, line, sides)
    out += turn(k.black, [(1.7, -0.2), (1.7, 0.4), (0.9, 0.5)], 16) + turn(k.front.bulb[beam], [(0.75, 0.4), (0.75, 2.4), (0.5, 2.9), (0, 3.1)], 12)
    # Two rings are pressed into the reflector; they show through the glass.
    for r in (4.2, 6.2):
        if all(math.dist(c, p) > r for a, b in zip(shape, shape[1:] + shape[:1]) for p in (solid.mix(a, b, t / 6) for t in range(7))):
            out += facing(loft(k.front.mirror[beam], [[nose(s * (c[0] + q * a), c[1] + q * b, -deep - 1.0 - 4.0 * (1 - r / 8.5) + h) for a, b in circle(0, 0, 1, 32)] for q, h in ((r - 0.25, 0.0), (r, 0.45), (r + 0.25, 0.0))]), AHEAD)
    if beam == "low":
        out += turn(k.chrome, [(1.0, 2.4), (1.45, 2.8), (1.45, 3.7), (0, 4.2)], 16)
    return out


def projector(k, s, c, beam, radius, deep):
    """A thick lens in a matt bowl behind smoked glass."""
    m, way = nose(s * c[0], c[1], -deep), unit((s * 0.10, 1, 0.30))
    turn = lambda mat, line, sides=40: lathe(mat, m, way, line, sides)
    r = radius * 0.62
    out = inside_out(turn(k.satin, [(r, -2.2)] + [(r + (radius - r) * i / 4, -2.2 + 2.2 * (i / 4) ** 1.7) for i in range(1, 5)]))
    out += turn(k.chrome, [(radius + 0.28, -0.3), (radius + 0.28, 0.25), (radius + 0.10, 0.45), (radius - 0.12, 0.25), (radius - 0.12, -0.2)])
    out += turn(k.chrome, [(r + 0.25, -2.3), (r + 0.25, -1.2), (r + 0.10, -0.95), (r - 0.12, -1.1)])
    return out + turn(k.eye[beam], [(r * math.cos(math.radians(a)), -1.3 + 0.55 * r * math.sin(math.radians(a))) for a in range(0, 91, 15)])


def lamp(k, shape, cells, glass="ribbed", edge="seal", deep=2.4, soft=1.3):
    """One lamp on each side. cells: ("bowl", beam, outline or None, centre), ("round" or "lens", beam, (u, z), radius)"""
    out = []
    for s in (-1, 1):
        mine = mirrored(shape, s)
        hole = convex(soften(mine, soft, 4))
        rounds = [c for c in cells if c[0] != "bowl"]
        if rounds:
            floor = [(None, [((a, 0, b), (0, 0, 1), (0, 0)) for a, b in t]) for t in solid.sheet(hole)]
            for c in cells:                                 # some lamps are cut off by the outline
                floor = beyond(floor, circle(s * c[2][0], c[2][1], c[3] + 0.1, 24) if c[0] != "bowl" else mirrored(c[2], s))
            out += laid(k.house, panels.fine(floor, 6), nose, -deep, AHEAD)
        out += wall(k.house, hole, nose, 0.0, -deep)
        for what, beam, where_, size in cells:
            if what == "bowl":
                out += bowl(k, s, where_, beam, deep, size)
            elif what == "lens":
                out += projector(k, s, where_, beam, size, deep)
            else:
                out += round_lamp(k.front, s * where_[0], where_[1], deep, beam, size, glass=glass != "ribbed")
        flat = [(None, [((a, 0, b), (0, 0, 1), (0, 0)) for a, b in t]) for t in solid.sheet(hole)]
        if glass:
            out += laid({"ribbed": k.fluted, "smoke": k.smoke, "clear": k.front.glass, "single": k.front.glass}[glass], panels.fine(flat, 5), nose, 0.10, AHEAD, RIB)
        mat, section = {"seal": (k.black, SEAL), "gloss": (k.gloss, BRIGHT), "chrome": (k.chrome, BRIGHT)}[edge]
        out += frame(mat, mine, section, nose, AHEAD, soft)
    return out


def split(shape, at):
    """A lamp's outline cut into an inner and an outer cell. at: u where it is cut"""
    flat = [(None, [((a, 0, b), (0, 0, 1), (0, 0)) for a, b in t]) for t in solid.sheet(convex(shape))]
    cells = []
    for half in panels.clip(flat, lambda p: at - p[0]):
        points = {(round(p[0], 3), round(p[2], 3)) for _, t in half for p, _, _ in t}
        c = tuple(sum(p[i] for p in points) / len(points) for i in (0, 1))
        cells.append(sorted(points, key=lambda p: math.atan2(p[1] - c[1], p[0] - c[0])))
    return cells


def pair(shape, at, inner_at, outer_at):
    """Two reflectors behind one glass: the main beam inside, the dipped one outside, and a bar between them."""
    a, b = split(shape, at)
    return ("bowl", "high", a, inner_at), ("bowl", "low", b, outer_at)


def bar(k, u, z0, z1, mat=None):
    """The bar between two halves of a lamp."""
    return [t for s in (-1, 1) for t in solid.hose(mat or k.house, [nose(s * u, z, -1.5) for z in (z0, (z0 + z1) / 2, z1)], 0.35, 6, 2)]


def corner(k, u0, z1, z0, back=(-188, -184), glass="amber", edge="seal", step=0.0, fall=0.0):
    """The indicator: from the headlamp around the corner onto the wing. back: how far it reaches, above and below; fall: how much lower it is at its end"""
    top, foot = (run_to(-b) for b in back)
    shape = [(u0 + step, z1), (76, z1), (top, z1 - fall), (foot, z0), (76, z0), (u0, z0)]
    out = []
    high = lambda u: 0.42 + 0.5 * max(0.0, 1 - abs(abs(u) - 83) / 9)        # the metal under it has a sharper corner than the sheet
    for s in (-1, 1):
        mat = (k.turn if glass == "amber" else k.clear)[s]
        out += metal(mat, mirrored(shape, s), [], high, step=3.0)
        ring = clockwise(soften(mirrored(shape, s), [0.9, 0.1, 1.4, 1.4, 0.1, 0.9][::s], 3))
        mat, section = {"seal": (k.black, SEAL), "gloss": (k.gloss, BRIGHT), "chrome": (k.chrome, BRIGHT)}[edge]
        out += bead(mat, ring, section, lambda u, z, n: nose(u, z, n + high(u)), lambda p: (p[0] / 60, 1, 0), step=1.4)
    return [(m, [(p, n, (math.copysign(1, p[0]) * (p[0] if abs(p[0]) < 76 else 76 + 205 - p[1]) / RIB, p[2] / RIB)) for p, n, _ in t]) if m in (*k.turn.values(), *k.clear.values()) else (m, t) for m, t in out]


# ---------------------------------------------------------------- grilles

def span(shape, value, axis):
    """Where a line u = value (axis 0) or z = value (axis 1) enters and leaves a convex outline."""
    hits = []
    for a, b in zip(shape, shape[1:] + shape[:1]):
        if (a[axis] - value) * (b[axis] - value) <= 0 and a[axis] != b[axis]:
            hits.append(a[1 - axis] + (b[1 - axis] - a[1 - axis]) * (value - a[axis]) / (b[axis] - a[axis]))
    return (min(hits), max(hits)) if hits else None


SHELL = ((-0.90, -4.2), (-0.90, 0.25), (-0.78, 0.72), (-0.42, 1.06), (0.12, 1.14), (0.62, 0.92), (0.92, 0.45), (1.0, -0.2), (1.0, -3.0))


def grille(k, shape, bars=0, slats=0, wide=1.0, out_by=2.6, spine=True, shell=None, bar_mat=None, soft=0.9, lift=0.3, thin=1.0):
    """A chrome frame, drawn forward in the middle like a bow, with upright bars, slats or both in it."""
    first, last = min(p[0] for p in shape), max(p[0] for p in shape)
    half = max(-first, last)
    place = lambda u, z, n=0.0: (lambda p: (p[0], p[1] + out_by * max(0.0, 1 - abs(u) / half), p[2]))(surface(u, z, n + lift))
    chrome, out = shell or k.chrome, []
    light = bar_mat or k.edge
    gap = 0.35 * wide
    for i in range(bars):
        u = first + (last - first) * (i + 0.5) / bars
        if spine and abs(u) < 0.9 * wide:
            continue
        ends = span(shape, u, 0)
        if not ends or ends[1] - ends[0] < 2:
            continue
        zs = [ends[0] + gap + (ends[1] - ends[0] - 2 * gap) * j / 3 for j in range(4)]
        w = 0.20 * thin
        out += facing(loft(k.black, [[place(u + a, z, n) for a, n in ((-w, -3.4), (-w, -0.9), (w, -0.9), (w, -3.4))] for z in zs], closed=False, smooth=False), AHEAD)
        out += facing(loft(light, [[place(u + a, z, n) for a, n in ((-w, -0.9), (0, -0.55), (w, -0.9))] for z in zs], closed=False), AHEAD)
    low, high = min(p[1] for p in shape), max(p[1] for p in shape)
    for i in range(slats):
        z = low + (high - low) * (i + 0.5) / slats
        ends = span(shape, z, 1)
        if not ends or ends[1] - ends[0] < 6:
            continue
        us = [ends[0] + gap + (ends[1] - ends[0] - 2 * gap) * j / 14 for j in range(15)]
        w = 0.26 * thin
        back = 0.25 if bars else 0.0
        out += facing(loft(k.black, [[place(u, z + a, n - back) for a, n in ((-w, -3.4), (-w, -0.9), (w, -0.9), (w, -3.4))] for u in us], closed=False, smooth=False), AHEAD)
        out += facing(loft(light, [[place(u, z + a, n - back) for a, n in ((-w, -0.9), (0, -0.55), (w, -0.9))] for u in us], closed=False), AHEAD)
    flat = [(None, [((a, 0, b), (0, 0, 1), (0, 0)) for a, b in t]) for t in solid.sheet(convex(shape))]
    out += laid(k.black, panels.fine(flat, 9), place, -4.0, AHEAD)
    out += frame(chrome, shape, SHELL, place, AHEAD, soft, wide)
    if spine:
        a, b = span(shape, 0.0, 0)
        w = 0.62 * wide
        out += facing(loft(chrome, [[place(u, a + 0.4 + (b - a - 0.8) * i / 6, n) for u, n in ((-w, -3.0), (-w, 0.25), (-0.55 * w, 0.75), (0, 0.92), (0.55 * w, 0.75), (w, 0.25), (w, -3.0))] for i in range(7)], closed=False), AHEAD)
    return out, place


def ledge(mat, half, top, out_by=2.6):
    """A grille that reaches the bonnet: its top runs back under the bonnet's edge."""
    place = lambda u: (lambda p: (p[0], p[1] + out_by * max(0.0, 1 - abs(u) / half), p[2]))(surface(u, top + 0.9, 0.3))
    us, out = [-half - 0.8 + (2 * half + 1.6) * i / 20 for i in range(21)], []
    for a, b in zip(us, us[1:]):
        out += facing(panels.face(mat, place(a), place(b), (b, 205.5, 59.75), (a, 205.5, 59.75)), (0, 0, 1))
    return out


def emblem(eagle, place, z, size, n=0.9):
    """The eagle in the middle of a grille."""
    return [(m, [(place(p[0] * size, z + p[2] * size, n + p[1] * size), q, uv) for p, q, uv in t]) for m, t in eagle]


def ring(mat, place, u, z, r, way, n=0.25, thick=None):
    """The Ornias' sign until it has one of its own: a ring with a stroke through it."""
    t = thick or 0.13 * r
    section = ((-t, 0.0), (-t, 0.18), (-0.6 * t, 0.30), (0.6 * t, 0.30), (t, 0.18), (t, 0.0))
    high = lambda a, b, h: place(a, b, n + h)
    out = bead(mat, clockwise(circle(u, z, r - t, 32)), section, high, way, step=9)
    q = 0.62 * (r - t)
    d = [(-q, -q), (q, q)]
    c = t / math.sqrt(2)
    stroke = [(u + d[0][0] + c, z + d[0][1] - c), (u + d[1][0] + c, z + d[1][1] - c), (u + d[1][0] - c, z + d[1][1] + c), (u + d[0][0] - c, z + d[0][1] + c)]
    flat = [(None, [((a, 0, b), (0, 0, 1), (0, 0)) for a, b in o]) for o in ((stroke[0], stroke[1], stroke[2]), (stroke[0], stroke[2], stroke[3]))]
    top = wound([(mat, [(high(p[0], p[2], 0.28), slope(place, p[0], p[2], n, way), (0, 0)) for p, _, _ in t]) for _, t in flat])
    return out + top + wall(mat, convex(stroke), place, n, n + 0.28, outwards=True)


CREST = [(-3.2, 3.6), (3.2, 3.6), (3.2, -1.6), (0, -4.4), (-3.2, -1.6)]


def crest(k, place, u, z, size, way, n=0.5):
    """A small blue shield: the brand of Test 2 has no name yet."""
    shape = [(u + a * size, z + b * size) for a, b in CREST]
    flat = [(None, [((a, 0, b), (0, 0, 1), (0, 0)) for a, b in t]) for t in solid.sheet(convex(shape))]
    return laid(k.slate, flat, place, n + 0.15, way) + frame(k.chrome, shape, ((-0.32, -0.9), (-0.32, 0.30), (-0.15, 0.48), (0.15, 0.48), (0.34, 0.25), (0.34, -0.9)), lambda a, b, h: place(a, b, h + n), way, 0.25, size)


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
SINK = 1.7                                                  # how deep the plate lies in its recess


def apart(tris):
    """(on the body, on the boot lid), with the gap between them"""
    lid, rest = panels.clip(tris, lambda p: LID - 0.22 - abs(p[0]))
    return where(rest, lambda p: abs(p[0]) - LID - 0.22), lid




# ---------------------------------------------------------------- the fronts

LOW, TOP = 37.8, 60.1                                       # from the bumper to the bonnet's edge
SKIN = 0.30


def both(*shapes):
    return [mirrored(q, s) for q in shapes for s in (-1, 1)]


def ground(k, holes, paint=True):
    """What lies between the lamps and the grille: sheet metal, or a black panel."""
    if paint:
        high = lambda u: SKIN * min(1.0, max(0.1, (92 - abs(u)) / 12))
        return metal(k.paint, [(-90, LOW), (90, LOW), (90, TOP), (-90, TOP)], holes, high)
    return metal(k.black, [(-80.5, LOW), (80.5, LOW), (80.5, TOP), (-80.5, TOP)], holes, -0.45)


def patch(k, shape, holes=(), mat=None, depth=1.6):
    """A piece of sheet metal of its own on each side, with an edge that goes back into the nose."""
    out = []
    for q in both(shape):
        out += metal(mat or k.paint, q, holes, SKIN)
        out += wall(mat or k.paint, dense(convex(q), 3), nose, SKIN, -depth, outwards=True)
    return out


def strip(mat, line, wide, n=0.35, high=0.6):
    """A bright line along the nose."""
    return bead(mat, line, [(-wide / 2, n - 0.8), (-wide / 2, n + 0.6 * high), (-0.3 * wide, n + high), (0.3 * wide, n + high), (wide / 2, n + 0.6 * high), (wide / 2, n - 0.8)], nose, AHEAD, False)


def one_glass(k, eagle):
    """A1: two reflectors behind one wide ribbed glass."""
    q = [(30.5, 59.3), (67.5, 59.3), (67.5, 40.6), (30.5, 40.6)]
    g = [(-27, 58.8), (27, 58.8), (27, 44.2), (0, 40.6), (-27, 44.2)]
    return ground(k, both(q) + [g], False) + lamp(k, q, pair(q, 49, (39.9, 50), (58.4, 50))) + bar(k, 49, 41, 59) + grille(k, g, bars=18)[0] + ledge(k.chrome, 27, 58.9) + corner(k, 68.3, 59.0, 40.6)


def angry(k, eagle):
    """A2: round lamps whose upper edge disappears under the bonnet."""
    g = [(-26.5, 59.2), (26.5, 59.2), (26.5, 44), (0, 40.4), (-26.5, 44)]
    q = [(29, 59.0), (67.8, 59.0), (67.8, 40.2), (29, 40.2)]
    brow = [(28.0, TOP), (92, TOP), (92, 54.6), (68, 55.5), (30, 57.5), (28.0, 57.9)]
    return (ground(k, both(q) + [g], False) + lamp(k, q, (("round", "low", (59.0, 48.9), 8.3), ("round", "high", (39.8, 49.2), 8.1)), glass=None, deep=2.2) + patch(k, brow, depth=2.0)
            + grille(k, g, slats=8)[0] + ledge(k.chrome, 26.5, 59.3) + corner(k, 68.3, 54.9, 40.6, fall=0.3))


def stepped(k, eagle):
    """A3: a large square lamp outside, a smaller one inside, and a wide grille."""
    a, b = [(50.5, 59.2), (67.6, 59.2), (67.6, 40.8), (50.5, 40.8)], [(34, 59.2), (48.8, 59.2), (48.8, 45.4), (34, 45.4)]
    g = [(-30, 58.9), (30, 58.9), (30, 45), (0, 40.5), (-30, 45)]
    return (ground(k, both(a, b) + [g], False) + lamp(k, a, (("bowl", "low", a, None),), edge="chrome") + lamp(k, b, (("bowl", "high", b, None),), edge="chrome")
            + patch(k, [(32.5, 43.7), (49.4, 43.7), (49.4, LOW), (20, LOW), (20, 40.6)]) + grille(k, g, bars=20)[0] + ledge(k.chrome, 30, 59.0) + corner(k, 68.4, 59.0, 40.8))


SLANT = [(-30.8, 59.0), (30.8, 59.0), (24.6, 43.8), (0, 38.9), (-24.6, 43.8)]


def arrowhead(k, eagle):
    """A4: the lamps follow the slant of the grille."""
    q = [(33.6, 59.0), (67.6, 58.6), (67.6, 41.0), (27.0, 40.4)]
    return (ground(k, both(q) + [SLANT], False) + lamp(k, q, pair(q, 49.6, (41, 50), (58.4, 50.4))) + bar(k, 49.6, 41, 58.6) + grille(k, SLANT, bars=20, out_by=3.0)[0]
            + ledge(k.chrome, 30.8, 59.1, 3.0) + corner(k, 68.4, 58.5, 41.0))


def twins(k, eagle):
    """A5: two upright grilles like open wings with sheet metal between them."""
    q = [(25.8, 59.2), (67.6, 59.2), (67.6, 40.6), (30.2, 40.6)]
    g = [(1.9, 59.0), (20.5, 59.0), (18.5, 44.4), (1.9, 40.4)]
    out = ground(k, both(q, g)) + lamp(k, q, pair(q, 49.5, (40.3, 50), (58.5, 50))) + bar(k, 49.5, 41, 59) + corner(k, 68.4, 59.0, 40.6)
    for s in (-1, 1):
        out += grille(k, mirrored(g, s), bars=9, wide=0.9, out_by=0.8, spine=False)[0]
    return out


def slim(k, eagle):
    """A6: low lamps between two bright lines from corner to corner, and the eagle in the grille."""
    q = [(36.2, 57.2), (67.6, 57.2), (67.6, 43.6), (36.2, 43.6)]
    g = [(-35.0, 57.2), (35.0, 57.2), (35.0, 45.4), (0, 42.9), (-35.0, 45.4)]
    grid, place = grille(k, g, slats=7, wide=0.55, out_by=1.2, spine=False, shell=k.black)
    out = ground(k, both(q) + [g], False) + lamp(k, q, pair(q, 51.6, (43.9, 50.4), (59.4, 50.4))) + bar(k, 51.6, 44, 57) + grid + emblem(eagle, place, 50.2, 1.9)
    out += metal(k.paint, [(-92, TOP), (92, TOP), (92, 58.6), (-92, 58.6)], [], lambda u: SKIN * min(1.0, max(0.1, (92 - abs(u)) / 12)))
    out += metal(k.paint, [(-92, 42.5), (92, 42.5), (92, LOW), (-92, LOW)], [], lambda u: SKIN * min(1.0, max(0.1, (92 - abs(u)) / 12)))
    far = run_to(188)
    for s in (-1, 1):
        out += strip(k.chrome, [(s * 0.01, 58.3), (s * far, 58.3)], 0.9) + strip(k.chrome, [(s * 0.01, 41.9), (s * 35, 42.7), (s * far, 42.7)], 0.8)
    return out + corner(k, 68.4, 57.0, 43.7, back=(-189, -187))


def slanted_angry(k, eagle):
    """A7: the slanted lamps of A4 under the low bonnet edge of A2."""
    q = [(33.2, 58.8), (67.8, 58.8), (67.8, 41.2), (27.4, 40.4)]
    brow = [(32.4, TOP), (92, TOP), (92, 54.6), (68, 55.3), (33.4, 57.2), (32.4, 57.5)]
    return (ground(k, both(q) + [SLANT], False) + lamp(k, q, (("round", "low", (59.2, 48.9), 7.9), ("round", "high", (41.4, 49.3), 7.8)), glass=None, deep=2.2) + patch(k, brow, depth=2.0)
            + grille(k, SLANT, bars=20, out_by=3.0)[0] + ledge(k.chrome, 30.8, 59.1, 3.0) + corner(k, 68.5, 54.8, 41.2, fall=0.3))


def evolution(k, eagle):
    """B1: one glass from the grille to behind the corner, a wide and low grille in sheet metal."""
    q = [(33, 58.7), (67.5, 58.7), (67.5, 42.6), (33, 42.6)]
    g = [(-30, 58.8), (30, 58.8), (30, 47), (0, 41.8), (-30, 47)]
    return ground(k, both(q) + [g]) + lamp(k, q, pair(q, 49.4, (41.3, 50.7), (57.9, 50.7))) + bar(k, 49.4, 43, 58.5) + grille(k, g, slats=9)[0] + ledge(k.chrome, 30, 58.9) + corner(k, 67.9, 58.7, 42.6, back=(-187.5, -183.5))


SHARP = [(-33.4, 57.2), (33.4, 57.2), (30, 45.6), (0, 42.8), (-30, 45.6)]


def sharp(k, eagle, shell=None, sign=True):
    """B2: four lenses behind dark glass, a slim black grille with the eagle in it."""
    q = [(35.6, 57.0), (67.4, 56.0), (67.4, 43.6), (32.2, 43.6)]
    grid, place = grille(k, SHARP, slats=6, wide=0.62, out_by=1.8, spine=False, shell=shell, bar_mat=k.black, thin=1.7)
    return (ground(k, both(q) + [SHARP]) + lamp(k, q, (("lens", "low", (58.2, 49.6), 5.9), ("lens", "high", (43.0, 49.9), 5.9)), glass="smoke", edge="gloss") + grid
            + (emblem(eagle, place, 50.4, 1.75) if sign else []) + corner(k, 67.9, 55.9, 43.6, back=(-185.5, -181.5), edge="gloss", fall=0.3))


def grand(k, eagle):
    """B3: a tall grille in a broad chrome frame, and clear indicators."""
    q = [(31.5, 58.7), (67.5, 57.3), (67.5, 41.5), (31.5, 41.5)]
    g = [(-24.3, 59.2), (24.3, 59.2), (24.3, 44), (0, 39.6), (-24.3, 44)]
    return (ground(k, both(q) + [g]) + lamp(k, q, pair(q, 49.6, (40.9, 50), (58.3, 49.8))) + bar(k, 49.6, 42, 58) + grille(k, g, bars=14, slats=4, wide=1.65, out_by=3.2)[0]
            + ledge(k.chrome, 24.3, 59.6, 3.2) + corner(k, 67.9, 57.2, 41.5, back=(-187.5, -183.5), glass="clear", fall=0.3))


def ornias_l(k, eagle):
    """C1: four square lamps, a slim chrome grille with the ring."""
    a, b = [(30.4, 56.2), (48.2, 56.2), (48.2, 44.5), (30.4, 44.5)], [(49.8, 56.2), (67.6, 56.0), (67.6, 44.5), (49.8, 44.5)]
    q = [(28.8, 57.5), (68.6, 57.2), (68.6, 43.2), (28.8, 43.2)]
    g = [(-26.6, 57.0), (26.6, 57.0), (25.4, 46.2), (-25.4, 46.2)]
    grid, place = grille(k, g, slats=8, wide=0.75, out_by=0.9, spine=False, thin=1.25)
    return (ground(k, both(q) + [g]) + [t for s in (-1, 1) for t in metal(k.black, mirrored(q, s), both(a, b), 0.15)] + [t for s in (-1, 1) for t in frame(k.black, mirrored(q, s), SEAL, nose, AHEAD)]
            + lamp(k, a, (("bowl", "high", a, None),), edge="chrome") + lamp(k, b, (("bowl", "low", b, None),), edge="chrome") + grid + ring(k.chrome, place, 0, 51.6, 3.7, AHEAD, n=0.0)
            + corner(k, 69.2, 57.0, 43.3, back=(-187, -184)))


def ornias_s(k, eagle):
    """C2: thin dark lamps and one black slot instead of a grille."""
    q = [(25.4, 54.8), (68.2, 53.8), (68.2, 45.2), (27.4, 45.6)]
    b = [(44.5, 54.2), (68.0, 53.7), (68.0, 45.4), (44.5, 45.5)]
    g = [(-22.8, 53.6), (22.8, 53.6), (21.6, 49.0), (-21.6, 49.0)]
    grid, _ = grille(k, g, slats=2, wide=0.5, out_by=0.4, spine=False, shell=k.black, bar_mat=k.black, soft=0.7)
    return (ground(k, both(q) + [g]) + lamp(k, q, (("lens", "high", (37.0, 50.1), 3.8), ("bowl", "low", b, (57.5, 49.7))), glass="smoke", edge="gloss") + grid
            + ring(k.chrome, nose, 0, 57.3, 1.75, AHEAD, n=SKIN) + corner(k, 68.7, 53.7, 45.1, back=(-186, -183), edge="gloss", fall=0.3))


def known(k, eagle):
    """D1: the shield Test 2 had, with lamps that close up to it."""
    q = [(21.8, 58.6), (67.1, 57.4), (67.1, 41.6), (25.2, 41.6)]
    g = [(-16, 59.4), (16, 59.4), (16, 45.5), (0, 39.0), (-16, 45.5)]
    return (ground(k, both(q) + [g]) + lamp(k, q, pair(q, 47.6, (36.6, 49.8), (57.2, 49.6)), edge="chrome") + bar(k, 47.6, 42, 58) + grille(k, g, bars=13, wide=1.5, out_by=3.4)[0]
            + ledge(k.chrome, 16, 59.8, 3.4) + corner(k, 68.2, 57.2, 41.7, back=(-187, -184), edge="chrome", fall=0.2))


def italian(k, eagle):
    """D2: a square framed grille with fine bars and a crest, four lamps in dark panels."""
    a, b = [(27.6, 56.2), (44.2, 56.1), (44.2, 44.4), (27.6, 44.4)], [(45.9, 56.1), (67.0, 55.8), (67.0, 44.4), (45.9, 44.4)]
    q = [(25.8, 57.6), (68.4, 57.0), (68.4, 43.0), (25.8, 43.0)]
    g = [(-21, 59.3), (21, 59.3), (21, 43.9), (0, 41.6), (-21, 43.9)]
    grid, place = grille(k, g, bars=16, wide=1.35, out_by=1.0, spine=False, bar_mat=k.chrome)
    line = lambda u, z, n: place(u, z, n - 0.35)
    return (ground(k, both(q) + [g]) + [t for s in (-1, 1) for t in metal(k.black, mirrored(q, s), both(a, b), 0.15)] + [t for s in (-1, 1) for t in frame(k.black, mirrored(q, s), SEAL, nose, AHEAD)]
            + lamp(k, a, (("bowl", "high", a, None),)) + lamp(k, b, (("bowl", "low", b, None),)) + grid + ledge(k.chrome, 21, 59.7, 1.0)
            + bead(k.chrome, [(-20.2, 55.4), (20.2, 55.4)], [(-0.35, -0.6), (-0.35, 0.05), (0, 0.25), (0.35, 0.05), (0.35, -0.6)], line, AHEAD, False) + crest(k, place, 0, 52.4, 1.05, AHEAD, 0.0)
            + corner(k, 69.0, 56.8, 43.1, back=(-187, -184)))


def state(k, eagle):
    """D3: a wide shield and four lamps in chrome frames."""
    a, b = [(31.2, 57.4), (48.2, 57.4), (48.2, 42.5), (31.2, 42.5)], [(50.2, 57.4), (67.3, 57.2), (67.3, 42.5), (50.2, 42.5)]
    g = [(-25, 59.2), (25, 59.2), (25, 44.8), (0, 39.4), (-25, 44.8)]
    return (ground(k, both(a, b) + [g]) + lamp(k, a, (("bowl", "high", a, None),), edge="chrome") + lamp(k, b, (("bowl", "low", b, None),), edge="chrome")
            + grille(k, g, bars=16, slats=5, wide=1.85, out_by=3.4)[0] + ledge(k.chrome, 25, 59.7, 3.4) + corner(k, 68.9, 57.1, 42.6, back=(-187, -184), edge="chrome"))


FRONTS = {"a1": (one_glass, "A1 One Glass"), "a2": (angry, "A2 Angry"), "a3": (stepped, "A3 Stepped"), "a4": (arrowhead, "A4 Arrow"), "a5": (twins, "A5 Twin Blades"), "a6": (slim, "A6 Slim"), "a7": (slanted_angry, "A7 Arrow and Angry"),
          "b1": (evolution, "1986 B1 Evolution"), "b2": (sharp, "1986 B2 Sharp"), "b3": (grand, "1986 B3 Grand"), "c1": (ornias_l, "Ornias 200L"), "c2": (ornias_s, "Ornias 200STX"),
          "d1": (known, "Test 2 D1 Shield"), "d2": (italian, "Test 2 D2 Italian"), "d3": (state, "Test 2 D3 State Car")}


# ---------------------------------------------------------------- the tails

RIM = [(-a, b) for a, b in FRAME]                           # for outlines that run clockwise
BRIGHT_RIM = [(0.62, 0.0), (0.62, 1.05), (0.42, 1.42), (0, 1.55), (-0.42, 1.42), (-0.62, 1.05), (-0.62, 0.05)]


def back_to(y):
    """How far along the sheet the side reaches forward to y (a negative number)."""
    return next(r + (y - a[1]) / (b[1] - a[1]) * (q - r) for a, b, r, q in zip(LINE, LINE[1:], WAY, WAY[1:]) if b[1] >= y)


def leaning(u0, z0, u1, z1):
    return lambda z: u0 + (u1 - u0) * (z - z0) / (z1 - z0)


def rows(k, cells, pitch=1.9, deep=0.42, n=1.0):
    """Tail lamp glasses on both sides. cells: (colour, left, right, low, high), left nearer to the middle; numbers or functions of z"""
    out = []
    call = lambda f: f if callable(f) else (lambda z: f)
    for s in (-1, 1):
        for colour, a, b, z0, z1 in cells:
            a_, b_ = call(a), call(b)
            left, right = (a_, b_) if s > 0 else ((lambda z, b_=b_: -b_(z)), (lambda z, a_=a_: -a_(z)))
            out += lens(k.amber[s] if colour == "amber" else getattr(k, colour), left, right, z0, z1, n, pitch, deep)
    return out


def lines(k, zs, a, b, wide=0.3, mat=None):
    """Dark bars across the glass."""
    out = []
    call = lambda f: f if callable(f) else (lambda z: f)
    for s in (-1, 1):
        for z in zs:
            us = [s * (call(a)(z) + (call(b)(z) - call(a)(z)) * i / 24) for i in range(25)]
            out += facing(loft(mat or k.gloss, [[rear(u, z + d, n) for d, n in ((-wide, 0.1), (-wide, 1.18), (wide, 1.18), (wide, 0.1))] for u in us], closed=False, smooth=False), OUTSIDE)
    return out


def case(k, shape, mat=None, section=RIM, soft=1.1, radii=None):
    """The back wall of a lamp and the frame around it, on both sides."""
    out = []
    for s in (-1, 1):
        q = convex(mirrored(shape, s))
        out += spread(k.back, soften(q, soft, 3), [], rear, 0.55, OUTSIDE, 3.0) + frame(mat or k.black, q, section, rear, OUTSIDE, soft)
    return out


def sealed(k, z0, z1):
    """A dark strip behind the joint between the boot lid and the lamps that run across it."""
    return [t for s in (-1, 1) for t in spread(k.black, [(s * LID - 0.6, z0), (s * LID + 0.6, z0), (s * LID + 0.6, z1), (s * LID - 0.6, z1)], [], rear, 0.28, BEHIND)]


def plain(mat, shape, n, way=BEHIND, step=4.0):
    return spread(mat, convex(shape), [], rear, n, way, step)


def tail_b1(k, c):
    """B1: six ribs around the corner."""
    end = leaning(back_to(-210.5), 41.3, back_to(-215), 59.4)
    q = [(38.6, 41.3), (end(41.3), 41.3), (end(59.4), 59.4), (38.6, 59.4)]
    z = [41.55 + 17.6 * i / 6 for i in range(7)]
    last, cells = lambda h: end(h) - 0.35, []
    for i in range(6):
        a, b = z[i] + 0.22, z[i + 1] - 0.22
        parts = ((("white", 38.9, 56.4), ("red", 56.6, last)) if i < 2 else (("red", 38.9, last),) if i < 4 else (("red", 38.9, 57.4), ("amber", 57.6, 79.0), ("red", 79.2, last)))
        cells += [(m, u0, u1, a, b) for m, u0, u1 in parts]
    return {"CarBody": c.beside + case(k, q) + rows(k, cells, 1.3, 0.35) + lines(k, z[1:-1], 38.7, last, 0.30)}, "plate"


def tail_b2(k, c):
    """B2: three rows, and a black panel between the lamps."""
    end = leaning(back_to(-206.5), 41.3, back_to(-211.5), 59.4)
    q = [(38.6, 41.3), (end(41.3), 41.3), (end(59.4), 59.4), (38.6, 59.4)]
    last = lambda h: end(h) - 0.35
    cells = [("white", 38.9, 56.4, 41.6, 47.0), ("red", 56.6, last, 41.6, 47.0), ("red", 38.9, last, 47.6, 53.0), ("red", 38.9, 57.4, 53.6, 59.1), ("amber", 57.6, 79.0, 53.6, 59.1), ("red", 79.2, last, 53.6, 59.1)]
    body = c.beside + case(k, q) + rows(k, cells) + lines(k, (47.3, 53.3), 38.7, last)
    for s in (-1, 1):
        body += plain(k.gloss, mirrored([(LID + 0.25, 40.6), (38.9, 40.6), (38.9, 59.6), (LID + 0.25, 59.6)], s), 0.32)
    own = jammed(k, c, k.gloss, 0.32, high=59.6) + jammed(k, c, k.paint, 0.06, low=59.6) + lid_lamps(k, 0.3, 58.4, (-9, 9))
    own += [(m, [((p[0], p[1] - 3.2, p[2] - 1.2), n, uv) for p, n, uv in t]) for m, t in c.plate]
    return {"CarBody": body, "scharf_boot": own}, None


def tail_b3(k, c):
    """B3: an L on each side."""
    end = leaning(back_to(-211.5), 41.2, back_to(-216), 59.6)
    last = lambda h: end(h) - 0.35
    out = list(c.beside)
    for s in (-1, 1):
        for shape in ([(52.0, 41.2), (end(41.2), 41.2), (end(59.6), 59.6), (52.0, 59.6)], [(38.6, 41.2), (52.4, 41.2), (52.4, 48.4), (38.6, 48.4)]):
            out += spread(k.back, soften(convex(mirrored(shape, s)), 0.8, 3), [], rear, 0.55, OUTSIDE, 3.0)
        line = mirrored([(38.6, 41.2), (end(41.2), 41.2), (end(59.6), 59.6), (52.0, 59.6), (52.0, 48.4), (38.6, 48.4)], s)
        out += bead(k.black, soften(line[::-1], 0.8, 4), RIM, rear, OUTSIDE)
    cells = [("white", 38.9, 51.9, 41.5, 48.1), ("red", 52.1, last, 41.5, 48.1), ("red", 52.3, last, 48.7, 53.1), ("amber", 52.3, 79.0, 53.7, 59.3), ("red", 79.2, last, 53.7, 59.3)]
    return {"CarBody": out + rows(k, cells) + lines(k, (48.4, 53.4), 52.2, last)}, "plate"


def flat_rear(y):
    return lambda u, z, n=0.0: (u, y - n, z)


def flat_front(y):
    return lambda u, z, n=0.0: (-u, y + n, z)


KANJI = {"品": [[(.30, .56), (.70, .56), (.70, .94), (.30, .94), (.30, .56)], [(.06, .06), (.42, .06), (.42, .42), (.06, .42), (.06, .06)], [(.58, .06), (.94, .06), (.94, .42), (.58, .42), (.58, .06)]],
         "川": [[(.17, .94), (.17, .40), (.06, .05)], [(.50, .90), (.50, .12)], [(.84, .94), (.84, .04)]],
         "さ": [[(.14, .72), (.50, .74), (.88, .82)], [(.44, .97), (.56, .70), (.76, .46), (.70, .42), (.46, .46)], [(.22, .44), (.18, .22), (.34, .08), (.60, .06), (.76, .08)]]}


def japanese(k, place, z, way):
    """A Japanese plate of 330 x 165 mm: white with green figures."""
    sheet = rounded(-16.5, z - 8.25, 16.5, z + 8.25, 0.9, 4)
    flat = lambda shapes: [(None, [((a, 0, b), (0, 0, 1), (0, 0)) for a, b in t]) for t in shapes]
    put = lambda mat, tris, n: wound([(mat, [(place(p[0], p[2], n), way, (0, 0)) for p, _, _ in t]) for _, t in tris])
    out = facing(loft(k.plate, [[place(a, b, n) for a, b in sheet] for n in (-0.25, 0.10)]), lambda p: (p[0], 0, p[2] - z)) + put(k.plate, flat(solid.sheet(sheet)), 0.10)

    def brush(strokes, x, y, high, wide):
        shapes = []
        for line in strokes:
            pts = [(x + a * high, y + b * high) for a, b in line]
            for a, b in zip(pts, pts[1:]):
                d = unit((b[0] - a[0], b[1] - a[1], 0))
                e, f = wide / 2 * d[0], wide / 2 * d[1]
                q = [(a[0] - e + f, a[1] - f - e), (b[0] + e + f, b[1] + f - e), (b[0] + e - f, b[1] + f + e), (a[0] - e - f, a[1] - f + e)]
                shapes += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
        return shapes
    text = brush(KANJI["品"], -8.2, z + 2.9, 4.0, 0.42) + brush(KANJI["川"], -3.6, z + 2.9, 4.0, 0.42) + brush(KANJI["さ"], -15.8, z - 4.0, 3.8, 0.42)
    text += letters.triangles(letters.row("slim", "57", 2.0, z + 2.9, 4.0))
    figures = letters.row("slim", "20-82", 0, 0, 7.8)
    wide = letters.measure("slim", "20-82", 7.8)
    text += [[(a + 2.3 - wide / 2, b + z - 6.4) for a, b in t] for t in letters.triangles(figures)]
    out += put(k.green, flat(text), 0.16)
    for s in (-1, 1):                                       # two bolts, the left one under its seal
        out += lathe(k.chrome if s > 0 else k.back, place(s * 10.8 - (0.2 if s < 0 else 0), z + 5.1, 0.1), way, [(0.75, 0), (0.75, 0.15), (0.5, 0.35), (0, 0.38)], 14)
    return out


def jammed(k, c, mat, n=0.06, half=LID - 0.25, low=40.6, high=63.2):
    """The lower half of the boot lid as one smooth panel, without the recess for a long plate."""
    out = plain(mat, [(-half, low), (half, low), (half, high), (-half, high)], n, step=5.0)
    return out if high < 63 else out + plain(mat, [(-38.2, 61.6), (38.2, 61.6), (38.2, high + 0.4), (-38.2, high + 0.4)], n + 0.02, step=5.0)    # over the old recess's upper corners


def lid_lamps(k, n, zs, xs):
    """The two small lamps above a number plate."""
    out = []
    for x in xs:
        y = rear(x, zs, n)[1]
        out += panels.box(k.black, (x - 3.0, y - 1.7, zs - 0.6), (x + 3.0, y + 0.8, zs + 0.5)) + panels.box(k.plate_lamp, (x - 2.3, y - 1.4, zs - 0.75), (x + 2.3, y - 0.2, zs - 0.58))
    return out


def tail_c1(k, c):
    """C1: lamps as wide as the car in a bright frame, the plate between them."""
    end = leaning(back_to(-212), 42.0, back_to(-216), 58.4)
    last = lambda h: end(h) - 0.35
    q = [(20.6, 42.0), (end(42), 42.0), (end(58.4), 58.4), (20.6, 58.4)]
    cells = [(m, a, b, z0, z1) for z0, z1 in ((42.4, 49.8), (50.5, 58.0)) for m, a, b in (("white", 21.0, 31.6), ("red", 32.0, 62.8), ("amber", 63.2, last))]
    everything = case(k, q, k.chrome, BRIGHT_RIM, 0.9) + rows(k, cells) + lines(k, (50.15,), 20.8, last, 0.32)
    body, own = apart(everything)
    own = jammed(k, c, k.gloss, 0.30, high=58.9) + jammed(k, c, k.paint, 0.06, low=58.9) + own + japanese(k, flat_rear(-242.9), 50.0, BEHIND) + lid_lamps(k, 0.2, 59.9, (-7.5, 7.5))
    return {"CarBody": c.beside + body + sealed(k, 41.5, 58.9), "scharf_boot": own}, None


def tail_c2(k, c):
    """C2: a black panel from corner to corner, round brake lights in the red."""
    end = leaning(back_to(-211), 41.8, back_to(-215), 59.0)
    last, lean = lambda h: end(h) - 0.35, leaning(36.9, 41.8, 39.9, 59.0)
    q = [(36.9, 41.8), (end(41.8), 41.8), (end(59.0), 59.0), (39.9, 59.0)]
    inner_ = lambda h: lean(h) + 0.35
    cells = [("white", inner_, 47.0, 42.2, 46.8), ("red", 47.2, 65.6, 42.2, 46.8), ("red", inner_, 65.6, 47.0, 58.6), ("amber", 65.9, last, 42.2, 58.6)]
    body = c.beside + [t for s in (-1, 1) for t in plain(k.gloss, mirrored([(LID + 0.25, 41.4), (43, 41.4), (43, 59.4), (LID + 0.25, 59.4)], s), 0.38, OUTSIDE, 2.0)]
    body += case(k, q) + rows(k, cells, 2.1, 0.30)
    for s in (-1, 1):                                       # the round lamp stands out of the glass
        at = lambda r, h: [rear(s * 56.2 + r * math.cos(a), 50.6 + r * math.sin(a), h) for a in (2 * math.pi * i / 40 for i in range(40))]
        dome = loft(k.red, [at(r, h) for r, h in ((5.4, 1.2), (5.3, 1.9), (4.4, 2.3), (2.6, 2.6), (0.4, 2.7))])
        body += facing([(m, [(p, n, (-0.0057 * p[0] + 0.0057 * p[1], -0.0044 * p[2])) for p, n, _ in t]) for m, t in dome], BEHIND)
        rim = loft(k.black, [at(r, h) for r, h in ((5.95, 1.1), (5.9, 1.75), (5.6, 1.95), (5.3, 1.75))])
        body += facing(rim, BEHIND)
    return {"CarBody": body, "scharf_boot": jammed(k, c, k.gloss, 0.38, low=41.4, high=59.4) + jammed(k, c, k.paint, 0.06) + japanese(k, flat_rear(-242.6), 50.4, BEHIND) + lid_lamps(k, 0.2, 60.2, (-7.5, 7.5))}, None


def tail_d1(k, c):
    """D1: lamps in bright frames that lean away from a recess which ends in a point."""
    end = leaning(back_to(-212), 42.0, back_to(-216), 58.6)
    last, lean = lambda h: end(h) - 0.35, leaning(41.5, 42.0, 37.3, 58.6)
    q = [(41.5, 42.0), (end(42), 42.0), (end(58.6), 58.6), (37.3, 58.6)]
    inner_ = lambda h: lean(h) + 0.4
    cells = [("white", inner_, 56.4, 42.4, 49.9), ("red", 56.6, last, 42.4, 49.9), ("red", inner_, 59.4, 50.6, 58.2), ("amber", 59.6, 79.0, 50.6, 58.2), ("red", 79.2, last, 50.6, 58.2)]
    body = c.beside + case(k, q, k.chrome, BRIGHT_RIM, 1.0) + rows(k, cells) + lines(k, (50.25,), inner_, last)
    hole = soften(convex([(-35.4, 43.0), (0, 40.9), (35.4, 43.0), (30.0, 59.0), (-30.0, 59.0)]), 1.3)
    own = beyond(c.lid, hole) + spread(k.black, hole, [], rear, -SINK, BEHIND) + wall(k.black, hole, rear, 0.05, -SINK)
    own += bead(k.chrome, hole[::-1], [(a, b - 0.15) for a, b in BRIGHT_RIM], rear, BEHIND)
    own += [(m, [((p[0], p[1] - 1.25, p[2] - 1.0), n, uv) for p, n, uv in t]) for m, t in c.plate] + lid_lamps(k, -SINK + 0.6, 57.9, (-9, 9))
    return {"CarBody": body, "scharf_boot": own}, None


def tail_d2(k, c):
    """D2: small lamps at the corners and a walnut panel between them."""
    end = leaning(back_to(-214), 41.4, back_to(-219), 59.8)
    last = lambda h: end(h) - 0.35
    q = [(56.0, 41.4), (end(41.4), 41.4), (end(59.8), 59.8), (56.0, 59.8)]
    cells = [("white", 56.3, 77.0, 41.7, 46.2), ("red", 77.2, last, 41.7, 46.2), ("red", 56.3, last, 46.8, 53.5), ("amber", 56.3, 79.0, 54.1, 59.5), ("red", 79.2, last, 54.1, 59.5)]
    body = c.beside + case(k, q) + rows(k, cells) + lines(k, (46.5, 53.8), 56.1, last)
    panel = [(-54.0, 41.6), (54.0, 41.6), (54.0, 58.8), (-54.0, 58.8)]
    wood = [(k.wood, [(p, n, (p[2] / 24, p[0] / 24)) for p, n, _ in t]) for _, t in plain(k.wood, panel, 0.55)]
    wood += frame(k.chrome, panel, BRIGHT_RIM, rear, BEHIND, 1.0)
    side, own = apart(wood)
    own += jammed(k, c, k.paint) + [(m, [((p[0], p[1] - 3.6, p[2] - 1.2), n, uv) for p, n, uv in t]) for m, t in c.plate] + lid_lamps(k, 0.6, 57.9, (-9, 9))
    return {"CarBody": body + side + sealed(k, 41.0, 60.2), "scharf_boot": own}, None


def tail_d3(k, c):
    """D3: one lamp across the whole width."""
    end = leaning(back_to(-212), 42.2, back_to(-216), 58.8)
    last = lambda h: end(h) - 0.35
    q = [(25.5, 42.2), (end(42.2), 42.2), (end(58.8), 58.8), (25.5, 58.8)]
    z = (42.5, 46.4, 50.5, 54.6, 58.5)
    cells = [(m, a, b, z0 + 0.2, z1 - 0.2) for z0, z1 in zip(z, z[1:]) for m, a, b in (("white", 25.9, 35.0), ("red", 35.3, 62.4), ("amber", 62.7, last))]
    body, own = apart(case(k, q, k.chrome, BRIGHT_RIM, 0.9) + rows(k, cells, 1.9, 0.35) + lines(k, z[1:-1], 25.7, last, 0.26))
    middle = [(-25.2, 42.2), (25.2, 42.2), (25.2, 58.8), (-25.2, 58.8)]
    own += jammed(k, c, k.paint) + plain(k.gloss, middle, 0.5) + frame(k.chrome, middle, BRIGHT_RIM, rear, BEHIND, 0.9)
    own += [(m, [((p[0], p[1] - 3.5, p[2] - 1.0), n, uv) for p, n, uv in t]) for m, t in c.plate] + lid_lamps(k, 0.5, 57.3, (-9, 9))
    return {"CarBody": c.beside + body + sealed(k, 41.6, 59.4), "scharf_boot": own}, None


TAILS = {"b1": tail_b1, "b2": tail_b2, "b3": tail_b3, "c1": tail_c1, "c2": tail_c2, "d1": tail_d1, "d2": tail_d2, "d3": tail_d3}


def rears(k, look, lid):
    """{kind: ({group: triangles}, what becomes of the standard plate)}. look: the standard rear's pieces, lid: the painted sheet of the boot lid around the plate"""
    c = lambda: None
    c.plate = [t for t in look["plate"] if "numberplate" in t[0]]
    if len(c.plate) < 40:
        raise SystemExit("patch failed: number plate")
    c.lid = [(k.paint, t[1]) for t in lid]
    # The export has holes for its lamps; they are closed beside the new ones.
    c.beside = [t for x in (-1, 1) for t in spread(k.paint, [(x * a, b) for a, b in [(LID + 0.25, 40.0), (73.2, 40.0), (73.2, 59.9), (LID + 0.25, 59.9)]][::x], [], rear, 0.05, BEHIND)]
    return {kind: make(k, c) for kind, make in TAILS.items()}


PIVOT_AT, ARM, SWEEP = (50.5, 41.9), 15.8, 160              # where a headlamp wiper turns, how far it reaches, and how far it goes


def lamp_wipers(kit, k):
    """One small wiper on each lamp of the A4 front, parked along the lower edge, running with the big one."""
    mesh, rows, frames = {}, [], []
    fixed = []
    for s in (-1, 1):
        o = nose(s * PIVOT_AT[0], PIVOT_AT[1], 0)
        a, b, c = (nose(s * u, z, 0) for u, z in ((PIVOT_AT[0] - 14, 43), (PIVOT_AT[0] + 14, 43), (PIVOT_AT[0], 57)))
        n = unit(cross(solid.sub(b, a), solid.sub(c, a)))
        n = n if n[1] > 0 else tuple(-q for q in n)
        outer = unit(solid.sub(b, a))
        p = dash.Panel(tuple(q + 1.25 * w for q, w in zip(o, n)), outer, cross(n, outer))
        fixed += solid.lathe(k.black, o, n, [(1.15, -0.6), (1.15, 0.45), (0.95, 0.7), (0.5, 0.75)], 24)
        bar = lambda mat, x0, x1, half, low, high, v=0.0: loft(mat, [p.ring([(x0, v - half), (x1, v - half), (x1, v + half), (x0, v + half)], h) for h in (low, high)], smooth=False) + p.face(mat, [(x0, v - half), (x1, v - half), (x1, v + half), (x0, v + half)], high)
        tris = solid.lathe(k.black, p.o, n, [(0.80, -0.5), (0.80, 0.25), (0.62, 0.42), (0, 0.45)], 24) + bar(k.black, 0.4, 9.6, 0.33, -0.05, 0.22)
        tris += bar(k.black, 3.4, ARM - 0.2, 0.20, -0.45, -0.05) + bar(k.black, 3.0, ARM, 0.10, -1.02, -0.45)
        side = "l" if s < 0 else "r"
        frames.append(f := kit.Frame(kit.uid, f"lampwiper_{side}", kit.world(p.o), kit.world(p.n, True), kit.world(p.r, True)))
        mesh[f"{kit.uid}_lampwiper_{side}"] = f.local(tris, kit.world)
        way = 1 if dot(cross(p.r, (0, 0, 1)), n) > 0 else -1
        rows.append(f.row("scharf_lamp_wiper", f"{kit.uid}_lampwiper_{side}", way * SWEEP, 0, 1))
    mesh[f"{kit.uid}_lampwipers"] = fixed
    return [("scharf_lampwipers", "arms", "Headlamp Wipers, for the A4 Front", 210, [("lampwipers", "CarBody")], kit.tied(frames) + kit.props(rows))], mesh


def parts(kit, k, eagle):
    """The fronts as parts: rows and meshes for the parts menu."""
    table, mesh = [], {}
    for key, (draw, title) in FRONTS.items():
        mesh[f"{kit.uid}_front_{key}"] = draw(k, eagle)
        table.append(("scharf_front", key, title, 0, [(f"front_{key}", "CarBody")], ""))
    mesh[f"{kit.uid}_front_black"] = [(k.gloss if m == k.chrome else m, t) for m, t in mesh[f"{kit.uid}_front_a4"]]
    table.append(("scharf_front", "black", "A4 Arrow, Black", 0, [("front_black", "CarBody")], ""))
    more, drawn_ = lamp_wipers(kit, k)
    return table + more, mesh | drawn_
