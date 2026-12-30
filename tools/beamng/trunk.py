"""The boot: a carpeted tub with soft wheel arches, a rubber seal, a trimmed sill, the lined lid and what lies inside."""
import math

import panels
import solid
from panels import add, border, chains, clip, face, rim
from solid import loft
from vectors import cross, dot, unit

FLOOR, ARCH, SIDE, SHELF = 40.0, 62.0, 69.0, 59.5           # floor, top of the wheel arches, side walls, top of the lamps
FRONT, REAR, SILL = -146.0, -225.0, 48.8
NARROW = 40.0                                               # half the width between the arches
SHELF_CUT = -122


def ease(a, b, v):
    t = min(1, max(0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def tub(mat):
    """Sections from the seats to the tail."""
    rings = []
    for i in range(33):
        y = FRONT + (REAR - FRONT) * i / 32
        w = NARROW + (SIDE - 2.5 - NARROW) * ease(-171, -190, y)
        top = 74 + 3 * ease(FRONT, -178, y) - 5 * ease(-205, REAR, y)
        t = ARCH - 9 * ease(-160, -190, y)
        r = [(w - 4, FLOOR), (w - 1.8, FLOOR + 0.5), (w - 0.5, FLOOR + 1.8), (w, FLOOR + 4), (w + 0.1, t - 5), (w + 0.7, t - 2.4), (min(SIDE - 1.6, w + 2.6), t - 0.6),
             (min(SIDE - 1.2, w + 5.5), t), (SIDE - 1.0, t + 0.2), (SIDE - 0.3, t + 1.2), (SIDE, t + 3.5), (SIDE, top)]
        line = [(-x, z) for x, z in reversed(r)] + [(0, FLOOR)] + r
        rings.append([(x, y, z) for x, z in line])
    out = loft(mat, rings, closed=False)
    mid = out[len(out) // 2][1][0]
    if dot(mid[1], solid.sub((0, mid[0][1], 58), mid[0])) < 0:
        out = loft(mat, [r[::-1] for r in rings], closed=False)
    return out


def seal(looks, top):
    """One rubber around the whole opening."""
    line = max(chains(top), key=len)
    line = line if line[0][0] < 0 else line[::-1]           # from the left end over the front to the right
    inner = [(p[0] * (1 - 1.1 / max(12, abs(p[0]))), p[1] - (1.1 if abs(p[0]) < 55 and p[1] > -200 else 0), p[2] - 3.4) for i, p in enumerate(line) if p[1] > -223.5]
    inner = [p for i, p in enumerate(inner) if not i or math.dist(p, inner[i - 1]) > 1.5]
    y = -224.2
    end = lambda s: [(s * 60.5, y, SHELF + 1.2), (s * 48, y, SHELF + 0.8), (s * 38.5, y, SHELF + 0.7), (s * 36.2, y, SHELF - 1.0), (s * 36.0, y, SILL + 2.6), (s * 34.4, y, SILL + 1.1)]
    path = end(-1)[::-1] + inner + end(1)
    middle = [(34.4 - 68.8 * i / 12, y, SILL + 1.1) for i in range(1, 12)]
    return solid.hose(looks.vinyl, path + middle + [path[0]], 0.62, 8, 2)


def sill(looks, paint):
    """The painted panel behind the number plate, which used to be a hole, and a ribbed cover on the edge."""
    out = face(paint, (-35, -239.1, 34.0), (35, -239.1, 34.0), (35, -239.1, SILL), (-35, -239.1, SILL))
    for a, b in ((-40, -33), (33, 40)):                     # the corners under the lamp boxes were open
        out += face(paint, (a, -238.8, SILL - 4), (b, -238.8, SILL - 4), (b, -238.8, SILL + 0.3), (a, -238.8, SILL + 0.3))
    line = [(-224.3, FLOOR + 0.5), (-224.3, SILL - 0.5), (-224.6, SILL + 0.3), (-225.2, SILL + 0.5)]
    for i in range(6):
        y = -227.6 - 1.45 * i
        line += [(y, SILL + 0.45), (y - 0.25, SILL + 0.75), (y - 0.65, SILL + 0.75), (y - 0.9, SILL + 0.45)]
    line += [(-236.6, SILL + 0.35), (-236.9, SILL - 0.4)]
    cover = loft(looks.vinyl, [[(x, *p) for p in line] for x in (-36.4, 36.4)], closed=False)
    if cover[0][1][0][1][1] < 0:                            # the first face looks into the boot
        cover = loft(looks.vinyl, [[(x, *p) for p in line] for x in (36.4, -36.4)], closed=False)
    # Striker for the lid's latch.
    loop = [(-1.7, -231, SILL), (-1.7, -231, SILL + 3.2), (0, -231, SILL + 3.9), (1.7, -231, SILL + 3.2), (1.7, -231, SILL)]
    return out + cover + solid.hose(looks.zinc, loop, 0.36, 10, 4) + solid.case(looks.zinc, (-3, -232.6, SILL + 0.3), (3, -229.4, SILL + 0.95), 0.5, 0.2)


def build(body, skin, paint, looks, scuttle):
    edges = border(skin).values()
    top = [e for e in edges if min(p[2] for p in e) > 74]
    back = [e for e in edges if e not in top]
    out = panels.soften(rim(paint, top, lambda p: p, lambda p: add(p, (0, 0, -4))))
    behind = lambda p: (p[0], max(p[1], -239.2), p[2]) if abs(p[0]) < 34 else p      # behind the number plate
    flush = lambda p: (math.copysign(36.5, p[0]), *p[1:]) if 28 < abs(p[0]) < 36.5 and p[2] > 59 else p      # else the lids of the lamp boxes stand out
    out += rim(paint, back, lambda p: flush(behind(p)), lambda p: flush((p[0], REAR, p[2])))
    # The export's liner fills the boot; keep its front edge and put a flat parcel shelf behind it.
    rows = [r for p in body.pieces if len(p) < 400 and body.inside(p, (-72, -214, 51), (72, -110, 77)) for r in p
            if "mi_plastic_matte" in body.rows[r][1]]
    shelf, _ = clip(body.take(rows), lambda p: p[1] - SHELF_CUT)
    if not shelf:
        raise SystemExit("patch failed: no parcel shelf")
    for i in range(10):
        x0, x1 = -71 + 14.2 * i, -56.8 + 14.2 * i
        shelf += face(shelf[0][0], (x0, SHELF_CUT, 75.6), (x1, SHELF_CUT, 75.6), (x1, scuttle(x1) + 0.4, 79), (x0, scuttle(x0) + 0.4, 79))
    for s in (-1, 1):                                       # its front corners would come through the trim beside the seat
        shelf, _ = clip(shelf, lambda p: 44.0 + 1.5 * (-110.9 - p[1]) - s * p[0])
    out += shelf
    cloth = looks.trunk
    out += tub(cloth) + face(cloth, (-SIDE, FRONT, FLOOR), (SIDE, FRONT, FLOOR), (SIDE, FRONT, 74), (-SIDE, FRONT, 74))
    for s in (-1, 1):
        q = [(s * 36.4, REAR, FLOOR), (s * SIDE, REAR, FLOOR), (s * SIDE, REAR, SHELF), (s * 36.4, REAR, SHELF)]
        out += [(m, [(p, (0, 1, 0), uv) for p, _, uv in (t if s < 0 else t[::-1])]) for m, t in face(cloth, *q)]
    return out + sill(looks, paint) + seal(looks, top) + kit(looks)


def lid(skin, looks):
    """A felt lining with a turned edge, the latch and a grip to pull the lid down."""
    mat = [(m, t) for m, t in skin if unit(cross(add(t[1][0], t[0][0], -1), add(t[2][0], t[0][0], -1)))[2] > 0.8]
    for f in (lambda p: 55 - abs(p[0]), lambda p: -193 - p[1], lambda p: p[1] + 229):
        mat, _ = clip(mat, f)
    lining = [(looks.trunk, [(add(p, (0, 0, -2.9)), tuple(-c for c in n), (0, 0)) for p, n, _ in reversed(t)]) for _, t in mat]
    band = rim(looks.trunk, border(lining).values(), lambda p: p, lambda p: (p[0] * 1.012, p[1] + (1.0 if p[1] > -210 else -0.6), p[2] + 1.5))
    back = [(m, [(p, tuple(-c for c in n), uv) for p, n, uv in reversed(t)]) for m, t in band]
    out = lining + band + back
    out += solid.case(looks.satin, (-4.2, -237.0, SILL + 2.4), (4.2, -231.6, SILL + 8.6), 0.8, 0.4)
    out += solid.case(looks.zinc, (-2.4, -233.6, SILL + 1.8), (2.4, -229.9, SILL + 5.4), 0.4, 0.2)
    return out


def kit(looks):
    """First-aid case and tool roll beside the arches, the warning triangle on the seat wall, the hatch over the spare wheel, a lamp."""
    out, z = [], FLOOR
    # First-aid case, held by a strap.
    lo, hi = (-37, -174, z + 0.1), (-15, -159, z + 8.6)
    out += solid.case(looks.satin, lo, hi, 1.6, 0.9)
    x, y, top = -24.5, -166.5, hi[2] + 0.03
    for w, h in ((6.6, 2.0), (2.0, 6.6)):
        out += face(looks.white, (x - w / 2, y - h / 2, top), (x + w / 2, y - h / 2, top), (x + w / 2, y + h / 2, top), (x - w / 2, y + h / 2, top))
    out += panels.box(looks.belt, (-34.2, lo[1] - 0.25, z), (-31.6, hi[1] + 0.25, hi[2] + 0.25))
    # Warning triangle in its sleeve.
    out += solid.case(looks.red, (-23, -150.4, z + 0.2), (23, -146.2, z + 6.4), 1.2, 0.7)
    for x in (-15, 15):
        out += panels.box(looks.belt, (x - 1.3, -150.7, z), (x + 1.3, -146.1, z + 6.7))
    # Tool roll with two straps.
    roll = [(15.5 + 21 * i / 6, -161, z + 3.7) for i in range(7)]
    out += solid.hose(looks.belt, roll, 3.6, 24, 1)
    for x in (20.5, 31.5):
        out += solid.lathe(looks.hide, (x - 1, -161, z + 3.7), (1, 0, 0), [(3.62, 0), (3.85, 0.1), (3.85, 1.9), (3.62, 2.0)], 24)
    # Hatch over the spare wheel: a seam and a folding grip.
    p = lambda r: [(r * math.cos(a), -187 + 0.92 * r * math.sin(a), z + 0.08) for a in (2 * math.pi * k / 72 for k in range(72))]
    out += loft(looks.dark, [p(30.0), p(29.6)])
    out += solid.case(looks.satin, (-5, -211.4, z), (5, -207.6, z + 0.5), 1.0, 0.25) + solid.case(looks.dark, (-3.8, -210.5, z + 0.4), (3.8, -208.5, z + 0.62), 0.8, 0.1)
    return out + panels.box(looks.boot_lamp, (-4, -183, 77.3), (4, -179, 78.7))
