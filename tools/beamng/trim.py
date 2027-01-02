"""Inside trim: armrests and levers on the doors, head restraints, map pockets."""
import math

import solid
from dash import Panel, rimmed
import dash
import doors
import panels
from panels import clip
from solid import loft, rounded
from vectors import cross, unit

POSTS = 5.6                                                 # half the distance between a head restraint's posts
# middle (x), bottom and front of the cushion, width, height
RESTRAINTS = {"front": [(s * 34.45, 85.2, -19.8, 25.5, 16.2) for s in (-1, 1)],
              "rear": [(s * 34.7, 87.0, -105.8, 24.5, 13.8) for s in (-1, 1)] + [(0, 86.2, -105.9, 19.0, 9.5)]}
OLD_RESTRAINTS = [((-49, -35, 82.5), (-22, -19, 101)), ((22, -35, 82.5), (49, -19, 101)), ((-49, -119.5, 83.5), (49, -105, 103))]
# Doors: armrest (rear end, front end, height of its top), lever (y, z)
ARM = {"f": (-24.0, 23.0, 49.6), "r": (-94.0, -58.5, 52.6)}
LEVER = {"f": (46.5, 65.3), "r": (-51.5, 69.6)}
CARD, POCKET = 76.6, 78.6


def swap(tris, old, new):
    return [(new if old in m else m, t) for m, t in tris]


def cushion(looks, x, low, front, wide, high):
    """A head restraint on two chrome posts, leaning back a little."""
    deep, steps, sides = 11.0, 12, 40
    lean = 0.20
    at = lambda u, v, w: (x + u, front - w - lean * v, low + v)
    rings = []
    for i in range(steps + 1):                              # from the back to the front
        a = math.pi * i / steps
        w = deep / 2 * (1 + math.copysign(abs(math.cos(a)) ** 0.62, math.cos(a)))
        s = abs(math.sin(a)) ** 0.42
        ring = []
        for k in range(sides):
            b = 2 * math.pi * k / sides
            c, d = (math.copysign(abs(f(b)) ** 0.55, f(b)) for f in (math.cos, math.sin))
            narrow = 1 - 0.07 * (d + 1) / 2                 # slimmer at the top
            ring.append(at(wide / 2 * c * narrow * (0.10 + 0.90 * s), high / 2 + high / 2 * d * (0.10 + 0.90 * s), w + 0.45 * (1 - (c * s) ** 2) * (1 if w < deep / 2 else 0)))
        rings.append(ring)
    out = rimmed(looks.suede, rings) + solid.disc(looks.suede, rings[-1][::-1]) + solid.disc(looks.suede, rings[0])
    # Piping where front and side meet.
    mid = rings[steps - 4]
    out += tube(looks.nappa, mid, 0.26)
    for s in (-1, 1):
        c = at(s * POSTS * min(1, wide / 25), 0, deep / 2)
        turn = lambda r, z, y=0.0: [(c[0] + r * math.cos(a), c[1] + y + r * math.sin(a), z) for a in (2 * math.pi * k / 16 for k in range(16))]
        out += loft(looks.chrome, [turn(0.55, low - 5.5, 1.1), turn(0.55, low + 1.2, -0.2)])
        out += loft(looks.vinyl, [turn(1.15, low - 3.4, 0.7), turn(1.15, low - 1.55, 0.3), turn(0.95, low - 1.3, 0.25), turn(0.55, low - 1.3, 0.25)])
    return out


def tunnel(looks):
    """Carpet over the bare steel of the transmission tunnel."""
    side = [(18.6, -15.0), (15.6, -11.2), (14.6, -8.6), (11.6, -2.9), (9.6, -0.5), (7.6, 0.45), (0, 0.6)]
    line = [(-x, z) for x, z in side] + [(x, z) for x, z in side[-2::-1]]
    return loft(looks.carpet, [[(x, y, 27.9 + 0.04 * (y + 40) + z) for x, z in line] for y in (76.0, 63.5, -45.8)], closed=False)


SILL = 20.6                                                 # height of the door sills inside


def sills(body, looks):
    """The floor tub stood 40 cm high in the door openings. Cut it down to the sills and cover them."""
    tubs = [p for p in body.pieces if len(p) == 1024 and body.tags.get(p[0]) == looks.carpet]
    if len(tubs) != 2:
        raise SystemExit(f"patch failed: floor tubs {len(tubs)}")
    rest, out = body.take([r for p in tubs for r in p]), []
    for f in (lambda p: 57 - abs(p[0]), lambda p: SILL - p[2], lambda p: p[1] - 72):
        keep, rest = clip(rest, f)
        out += keep
    line = [(77.8, 13.2), (77.2, 14.1), (66.0, 14.1), (66.0, SILL - 1.6), (65.5, SILL - 0.4), (64.4, SILL + 0.2), (60.2, SILL + 0.2), (59.3, SILL - 0.2), (59.0, SILL - 1.4), (59.0, 17.9)]
    for s in (-1, 1):
        # A panel beside the feet closes the gap between the tub and the door frame.
        for z0, z1 in ((13.0, 24.0), (24.0, 35.0), (35.0, 46.0), (46.0, 54.0), (54.0, 62.0)):
            kick = [(s * x, 72.0 + (2 + 0.21 * (z - 15) if x > 70 else 0), z) for x, z in ((56.6, z0), (81.6, z0), (81.6, z1), (56.6, z1))]
            out += panels.face(looks.vinyl, *kick[::-s])
            out += panels.face(looks.vinyl, *kick[::s])     # seen from the seat
        # Ahead of it the footwell is closed sideways as far as the toe board.
        for mat, x, way in ((looks.carpet, 56.8, 1), (looks.vinyl, 57.1, -1)):      # carpet inside, a black sheet towards the wheel
            wall = [(s * x, y, z) for y, z in ((71.8, 13.0), (122.0, 13.0), (122.0, 66.0), (71.8, 66.0))]
            out += panels.face(mat, *wall[::s * way])
        rings = [[(s * x, y, z) for x, z in line][::s] for y in (72.5, -101)]
        out += loft(looks.vinyl, rings, closed=False)
        out += loft(looks.zinc, [[(s * x, y, SILL + z) for x, z in ((64.0, 0.15), (63.9, 0.4), (60.8, 0.4), (60.7, 0.15))][::s] for y in (62, -22)], closed=False)
        out += doors.sill_name(looks, s, 20, SILL + 0.43)
        out += loft(looks.zinc, [[(s * x, y, SILL + z) for x, z in ((64.0, 0.15), (63.9, 0.4), (60.8, 0.4), (60.7, 0.15))][::s] for y in (-46, -82)], closed=False)
    return out


FLOOR = 17.9                                                # the carpet between sill and tunnel


def mats(looks):
    """Four carpet mats with a bound edge, and a rubber heel plate on the driver's."""
    out = []
    for s in (-1, 1):
        for x0, x1, y0, y1, r in ((20.6, 56.0, 38.0, 66.0, 4.5), (21.5, 56.0, -50.0, -24.0, 4.0)):
            lo, hi = sorted((s * x0, s * x1))
            shape = lambda g: rounded(lo - g, y0 - g, hi + g, y1 + g, r + g, 7)
            ring = lambda g, z: [(x, y, FLOOR + z) for x, y in shape(g)]
            out += solid.flat(looks.mat, ring(-0.5, 0.72), (0, 0, 1))
            out += loft(looks.nappa, [ring(g, z) for g, z in ((0.0, 0.0), (0.12, 0.35), (0.0, 0.72), (-0.3, 0.88), (-0.62, 0.86), (-0.8, 0.70))])
        if s < 0:
            p = Panel((-36.5, 54.0, FLOOR + 0.72), (1, 0, 0), (0, 1, 0))
            plate = lambda g: rounded(-10.5 - g, -5.5 - g, 10.5 + g, 5.5 + g, 1.6 + g, 6)
            out += loft(looks.rubber, [p.ring(plate(0), 0), p.ring(plate(0), 0.16), p.ring(plate(-0.12), 0.24)]) + p.face(looks.rubber, plate(-0.12), 0.24)
            for i in range(9):
                bar = lambda g: rounded(-9.3 - g, -4.4 + 1.1 * i - 0.22 - g, 9.3 + g, -4.4 + 1.1 * i + 0.22 + g, 0.2 + g, 3)
                out += loft(looks.rubber, [p.ring(bar(0.04), 0.22), p.ring(bar(0), 0.40)]) + p.face(looks.rubber, bar(0), 0.40)
    return out


def tube(mat, path, r, sides=8, closed=True):
    """A thin round cord along a line."""
    n, rings = len(path), []
    for i in range(n):
        a, b = (path[(i - 1) % n], path[(i + 1) % n]) if closed else (path[max(0, i - 1)], path[min(n - 1, i + 1)])
        d = unit(tuple(q - p for p, q in zip(a, b)))
        e = unit(cross(d, (0.03, 1, 0.02)))
        f = cross(d, e)
        rings.append([tuple(p + r * (math.cos(t) * u + math.sin(t) * v) for p, u, v in zip(path[i], e, f)) for t in (2 * math.pi * k / sides for k in range(sides))])
    return loft(mat, rings + rings[:1] if closed else rings)


def restraints(body, looks):
    old = [r for box in OLD_RESTRAINTS for p in body.pieces if body.inside(p, *box) for r in p]
    if not 900 < len(old) < 1500:
        raise SystemExit(f"patch failed: head restraints {len(old)}")
    body.gone.update(old)
    return ([t for c in RESTRAINTS[row] for t in cushion(looks, *c)] for row in ("front", "rear"))


def net(looks, x, low, front, wide, high):
    """An open head restraint: a padded frame with a net in it, on the same two posts."""
    lean, r = 0.20, 2.1
    at = lambda u, v, w=0.0: (x + u, front - 4.6 + 3.0 * (abs(u) / (wide / 2)) ** 2 * 0.6 - w - lean * v, low + v)
    line = rounded(-wide / 2 + r, r, wide / 2 - r, high - r, 5.2, 8)
    out = tube(looks.suede, [at(u, v) for u, v in line], r)
    out += tube(looks.nappa, [at(u * 1.0, v, -r) for u, v in line], 0.22)
    a, b, c, d = -wide / 2 + r, r, wide / 2 - r, high - r
    step = 2.3
    for sign in (1, -1):                                    # both diagonals of the net
        k = a - (d - b)
        while k < c + (d - b):
            # u = k + sign * (v - b) or mirrored, cut off at the frame
            ends = []
            for v in (b, d):
                ends.append((k + (v - b) if sign > 0 else k + (d - b) - (v - b), v))
            (u0, v0), (u1, v1) = ends
            lo, hi = 0.0, 1.0
            for side, away in ((a, 1), (c, -1)):
                f0, f1 = (u0 - side) * away, (u1 - side) * away
                if f0 < 0 and f1 < 0:
                    lo, hi = 1.0, 0.0
                elif f0 < 0:
                    lo = max(lo, f0 / (f0 - f1))
                elif f1 < 0:
                    hi = min(hi, f0 / (f0 - f1))
            if hi - lo > 0.12:
                p = [at(u0 + (u1 - u0) * t, v0 + (v1 - v0) * t, 0.12 * sign) for t in (lo + (hi - lo) * i / 4 for i in range(5))]
                out += solid.hose(looks.vinyl, p, 0.13, 5, 1)
            k += step
    for s in (-1, 1):
        q = at(s * POSTS, 0)
        turn = lambda r, z, y=0.0: [(q[0] + r * math.cos(t), q[1] + y + r * math.sin(t), z) for t in (2 * math.pi * k / 16 for k in range(16))]
        out += loft(looks.chrome, [turn(0.55, low - 5.5, 1.1), turn(0.55, low + 1.2, -0.2)])
        out += loft(looks.vinyl, [turn(1.15, low - 3.4, 0.7), turn(1.15, low - 1.55, 0.3), turn(0.95, low - 1.3, 0.25), turn(0.55, low - 1.3, 0.25)])
    return out


def nets(looks):
    return [t for x, low, front, wide, high in RESTRAINTS["front"] for t in net(looks, x, low + 0.4, front, wide, high)]


def rest(body, looks, d):
    """The end of the console between the front seats: a padded lid to lean on, and for the people in the back two vents,
    an ashtray and a tray at the foot. The export had a bare box here. d: the dashboard's materials"""
    old = body.part((-9.4, -33.6, 34.2), (9.4, 15.8, 46.2))
    if not 1500 < len(old) < 2300:
        raise SystemExit(f"patch failed: armrest {len(old)}")
    wide, y0, y1, low, high = 7.85, -31.5, 9.0, 27.0, 39.4
    ring = lambda g, z: [(x, y, z) for x, y in rounded(-wide - g, y0 - g, wide + g, y1 + g, 1.1 + g, 6)]
    # The body, open at the back.
    line = ring(0, 0)
    out = loft(looks.nappa, [[(x, y, z) for x, y, _ in line] for z in (low, high - 0.5)] + [ring(-0.35, high - 0.12), ring(-0.8, high)])
    out += solid.disc(looks.nappa, ring(-0.8, high))
    # The lid: thick, soft, its front edge a little higher, sewn all round.
    lo, hi, front = (-8.1, -32.0), (8.1, 13.6), 0.55
    shape = lambda g, z: [(x, y, z + front * max(0, (y + 10) / 24) ** 1.5) for x, y in rounded(lo[0] - g, lo[1] - g, hi[0] + g, hi[1] + g, max(0.25, 2.3 + g), 9)]
    out += loft(looks.satin, [shape(-1.0, high), shape(-0.45, high + 0.05), shape(-0.45, high + 0.55)])
    edge = [(-0.5, 0.50), (-0.12, 0.62), (0.08, 1.05), (0.10, 2.0), (0.02, 3.0), (-0.20, 3.75), (-0.62, 4.30), (-1.15, 4.62), (-1.45, 4.66), (-1.62, 4.60), (-1.80, 4.68), (-2.6, 4.92), (-4.2, 5.10)]
    out += loft(looks.nappa, [shape(g, high + z) for g, z in edge]) + solid.disc(looks.nappa, shape(-4.2, high + 5.10), (0, (lo[1] + hi[1]) / 2, high + 5.25))
    seam = shape(-1.30, high + 4.70)
    for i, (a, b) in enumerate(zip(seam, seam[1:] + seam[:1])):
        size = math.dist(a, b)
        for k in range(max(1, round(size / 0.55))):
            n = max(1, round(size / 0.55))
            p, q = solid.mix(a, b, (k + 0.18) / n), solid.mix(a, b, (k + 0.82) / n)
            w = unit(cross(solid.sub(q, p), (0, 0, 1)))
            quad = [tuple(c + e * s for c, e in zip(v, w)) for v, s in ((p, 0.035), (p, -0.035), (q, -0.035), (q, 0.035))]
            up = cross(solid.sub(quad[1], quad[0]), solid.sub(quad[2], quad[0]))
            out += solid.flat(looks.seam, quad if up[2] > 0 else quad[::-1], (0, 0, 1))
    out += solid.case(looks.satin, (-1.9, hi[1] - 0.35, high + 1.0), (1.9, hi[1] + 0.55, high + 1.75), 0.3, 0.2, 3)    # its catch
    # What faces the back seat.
    p = Panel((0, y0 - 0.02, 33.4), (1, 0, 0), (0, 0, 1))
    frame = lambda g: rounded(-wide + 0.55 - g, -6.0 - g, wide - 0.55 + g, 5.45 + g, 0.9 + g, 5)
    out += p.boss(looks.satin, frame, [(-0.05, -0.1), (-0.05, 0.28), (0.05, 0.42), (0.25, 0.46)])
    holes = [dash.vent_hole(s * 3.45, 2.35, 6.2, 5.0) for s in (-1, 1)]
    out += p.plate(d.face, frame(-0.25), holes, 0.46)
    q = Panel((0, y0 - 0.48, 33.4), (1, 0, 0), (0, 0, 1))
    for s in (-1, 1):
        out += dash.vent(d, q, s * 3.45, 2.35, 6.2, 5.0, 3.0)
    lid = lambda g: rounded(-6.3 - g, -4.85 - g, 6.3 + g, -1.15 + g, 0.5 + g, 5)
    out += q.boss(looks.satin, lid, [(-0.12, 0), (-0.10, 0.10), (0, 0.12), (0.06, 0.02)])
    out += q.boss(looks.nappa, lid, [(0.10, 0.0), (0.10, 0.42), (0.20, 0.60), (0.45, 0.68)]) + q.face(looks.nappa, lid(-0.45), 0.68)
    lip_ = lambda g: rounded(-2.1 - g, -1.95 - g, 2.1 + g, -1.45 + g, 0.25 + g, 4)
    out += q.boss(looks.chrome, lip_, [(0, 0.6), (0, 0.84), (0.08, 0.92)]) + q.face(looks.chrome, lip_(-0.08), 0.92)
    return out


def backs(body, looks):
    """A pocket for maps on the back of each front seat."""
    out = []
    for s in (-1, 1):
        rows = max((p for p in body.pieces if body.inside(p, (min(s * 11, s * 58), -34, 20), (max(s * 11, s * 58), 43, 84))), key=len)
        tris = [t for t in ([body.pos[v] for v in body.corners[r]] for r in rows) if min(p[1] for p in t) < -15]

        def back(x, z):
            hit = 0
            for a, b, c in tris:
                d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
                if abs(d) < 1e-9:
                    continue
                u = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / d
                v = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / d
                if u >= -1e-6 and v >= -1e-6 and u + v <= 1 + 1e-6:
                    hit = min(hit, u * a[1] + v * b[1] + (1 - u - v) * c[1])
            return hit
        x0, x1, z0, z1, nx, nz = s * 34.4 - 15.5, s * 34.4 + 15.5, 34.0, 58.0, 14, 8
        rings = []
        for j in range(nz + 1):
            z = z0 + (z1 - z0) * j / nz
            rings.append([(x, back(x, z) - 0.15 - (1.5 * (j / nz) ** 1.5 + 0.5 * math.sin(math.pi * j / nz)) * max(0, math.sin(math.pi * i / nx)) ** 0.4, z)
                          for i, x in enumerate(x0 + (x1 - x0) * i / nx for i in range(nx + 1))])
        skin = loft(looks.hide, rings, closed=False)
        if skin[0][1][0][1][1] > 0:
            skin = loft(looks.hide, [r[::-1] for r in rings], closed=False)
        out += skin
        deep = [(x, back(x, z1 - 7) - 0.05, z1 - 7) for x, _, _ in rings[-1]]
        out += rimless(looks.dark, rings[-1], deep)
        out += tube(looks.nappa, rings[-1], 0.32, closed=False)
    return out


def rimless(mat, top, foot):
    """The inside of a pocket, seen from above."""
    tris = loft(mat, [foot, top], closed=False)
    return tris if tris[0][1][0][1][1] > 0 or tris[0][1][0][1][2] > 0 else loft(mat, [foot[::-1], top[::-1]], closed=False)


GATES = (-0.96, -0.32, 0.32, 0.96)
SHIFT = {"lines": [[(GATES[0], 0.45), (GATES[0], 0), (GATES[3], 0), (GATES[3], 0.45)]] + [[(u, 0.45), (u, -0.45)] for u in GATES[1:3]],
         "text": [("R", GATES[0], 0.78), ("1", GATES[1], 0.78), ("2", GATES[1], -0.78), ("3", GATES[2], 0.78), ("4", GATES[2], -0.78), ("5", GATES[3], 0.78)]}


def armrest(looks, side, axle):
    """Padded armrest that rises into a pull handle at its front end."""
    y0, y1, top = ARM[axle]
    at = lambda depth, y, z: (side * (CARD - depth), y, z)
    # Along the door: (y, middle height, how far it stands out, half height, half depth)
    line = [(y0 - 1.5, top - 2.0, 0.6, 1.2, 1.2), (y0 - 0.8, top - 2.1, 1.7, 1.8, 2.0), (y0 + 1.5, top - 2.2, 3.0, 2.2, 3.4), (y0 + 6, top - 2.2, 3.4, 2.2, 3.8),
            (y1 - 8, top - 2.1, 3.4, 2.1, 3.8), (y1, top - 1.6, 3.5, 2.0, 3.4), (y1 + 4, top + 0.2, 4.0, 1.9, 2.3), (y1 + 7.5, top + 3.4, 4.3, 1.8, 1.6), (y1 + 10.2, top + 7.4, 4.3, 1.7, 1.4),
            (y1 + 12.2, top + 11.5, 3.9, 1.7, 1.4), (y1 + 13.4, top + 14.6, 2.6, 1.7, 1.4), (y1 + 14.0, top + 16.4, 0.4, 1.7, 1.4), (y1 + 14.3, top + 17.2, -2.2, 1.7, 1.4)]
    fine = []
    for i in range(len(line) - 1):
        a, b, c, d = line[max(0, i - 1)], line[i], line[i + 1], line[min(len(line) - 1, i + 2)]
        for k in range(4):
            t = k / 4
            fine.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3) for p, q, r, s in zip(a, b, c, d)))
    fine.append(line[-1])
    rings = []
    for i, (y, z, out, tall, deep) in enumerate(fine):
        a, b = fine[max(0, i - 1)], fine[min(len(fine) - 1, i + 1)]
        way = unit((b[0] - a[0], b[1] - a[1]))
        ring = []
        for k in range(24):
            t = 2 * math.pi * k / 24
            c, s = (math.copysign(abs(f(t)) ** 0.7, f(t)) for f in (math.cos, math.sin))
            ring.append(at(out + deep * c, y - way[1] * tall * s, z + way[0] * tall * s))
        rings.append(ring)
    out = rimmed(looks.hide, rings) + solid.disc(looks.hide, rings[0]) + solid.disc(looks.hide, rings[0][::-1])
    # Welting along the armrest.
    out += tube(looks.nappa, [r[3] for r in rings[6:22]], 0.16, closed=False)
    return out


def release(looks, side, axle):
    """The lever that opens the door, in a dark cup."""
    y, z = LEVER[axle]
    p = Panel((side * POCKET, y, z), (0, -side, 0), (0, 0, 1))
    cup = lambda g: rounded(-5.0 - g, -1.9 - g, 5.0 + g, 1.9 + g, 1.2 + g, 6)
    out = p.boss(looks.vinyl, cup, [(0.5, 0), (0.45, 0.35), (0.2, 0.5), (0, 0.42), (-0.25, 0.05)]) + p.face(looks.dark, cup(-0.25), 0.05)
    grip = lambda g: rounded(-3.9 - g, -0.95 - g, 2.6 + g, 0.95 + g, 0.7 + g, 6)
    s = side                                                # hinged at the front, the fingers go behind the rear end
    mirror = lambda ring: ring if s < 0 else [(-u, v) for u, v in reversed(ring)]
    rings = [p.ring(mirror(grip(-g)), n) for g, n in ((0.0, 0.62), (0.0, 1.0), (0.14, 1.16), (0.4, 1.22))]
    out += loft(looks.chrome, rings) + p.face(looks.chrome, mirror(grip(-0.4)), 1.22) + [(m, [(q, tuple(-c for c in n), w) for q, n, w in reversed(t)]) for m, t in p.face(looks.chrome, mirror(grip(0)), 0.62)]
    foot = lambda g: rounded(*((2.0, -0.7, 3.6, 0.7) if s < 0 else (-3.6, -0.7, -2.0, 0.7)), 0.3, 4)
    return out + p.boss(looks.chrome, foot, [(0, 0.05), (0, 1.0)])


def old_pulls(body):
    """The slanted straps, their knobs and rings."""
    old = [p for p in body.pieces if len(p) in (50, 608, 1152)
           and any(body.inside(p, (min(s * 73.8, s * 82.2), -131, 40), (max(s * 73.8, s * 82.2), 85, 74)) for s in (-1, 1))]
    if len(old) != 12:
        raise SystemExit(f"patch failed: door pulls {len(old)}")
    body.gone.update(r for p in old for r in p)


def door(looks, name):
    side, axle = (-1 if name[1] == "l" else 1), name[0]
    return armrest(looks, side, axle)
