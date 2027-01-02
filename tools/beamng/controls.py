"""What hands and feet touch: gear knob, gaiter and frame of the manual, and the pedals."""
import math

import solid
from dash import Panel
from solid import curve, flat, loft, rounded
from vectors import cross, dot, unit

LEVER_Y, CONSOLE = 45.85, 43.5                              # middle of the gate, top of the console
GAITER = (4.85, 5.0, 42.9, 51.4)                            # half sizes at the foot, bottom, top
PADS = {"clutch": -43.2, "brake": -32.2}                    # sideways
PAD = (67.0, 30.5)                                          # their middle (y, z)
HUNG = (0.0, 80.0, 56.0)                                    # clutch and brake hang from here
ORGAN = (-22.8, 69.6, 18.6)                                 # the accelerator stands on the floor


def stitches(looks, path, normals, long=0.20, gap=0.12, wide=0.05, lift=0.03):
    """Single threads along a line on a surface."""
    out, way, on = [], 0.0, True
    for (a, b), n in zip(zip(path, path[1:]), normals):
        d, size = unit(solid.sub(b, a)), math.dist(a, b)
        s = 0.0
        while s < size - 1e-9:
            step = min(size - s, (long if on else gap) - way)
            if on:
                p, q = (tuple(c + e * k + m * lift for c, e, m in zip(a, d, n)) for k in (s, s + step))
                w = tuple(c * wide for c in unit(cross(d, n)))
                quad = [solid.sub(p, w), tuple(c + e for c, e in zip(p, w)), tuple(c + e for c, e in zip(q, w)), solid.sub(q, w)]
                if dot(cross(solid.sub(quad[1], quad[0]), solid.sub(quad[2], quad[0])), n) < 0:
                    quad.reverse()
                out += flat(looks.thread, quad, n)
            s, way = s + step, way + step
            if way >= (long if on else gap) - 1e-9:
                way, on = 0.0, not on
    return out


def measure(stick):
    """Middle of the exported knob, and how far the lever leans for every centimetre up."""
    ball = [t for t in stick if "suede" in t[0] and min(p[2] for p, _, _ in t[1]) > 54]
    if not 800 < len(ball) < 1100:
        raise SystemExit(f"patch failed: gear knob {len(ball)}")
    (_, y, z) = ((min(c) + max(c)) / 2 for c in zip(*(p for _, t in ball for p, _, _ in t)))
    return (0.0, y, z - 0.3), (y - LEVER_Y) / (z - 0.3 - 43.5)


def knob(stick, looks, shift):
    """A leather knob on its lever, with the shift pattern let into the cap. Lever, collar and knob share one axis.
    Returns it and how far the lever leans for every centimetre up."""
    (x, y, z), lean = measure(stick)
    axis = unit((0, y - LEVER_Y, z - 43.5))                 # one straight line from the pivot through the knob
    p = Panel((x, y, z), (1, 0, 0), unit(cross(axis, (1, 0, 0))))
    ring = lambda r, n: p.ring([(u, v * 1.04) for u, v in solid.circle(0, 0, r, 40)], n)
    shape = [(0.92, -2.62), (1.06, -2.50), (1.16, -2.20), (1.32, -1.65), (1.58, -0.95), (1.86, -0.20), (2.05, 0.50), (2.12, 1.05), (2.06, 1.50), (1.92, 1.78), (1.80, 1.86)]
    out = loft(looks.nappa, [ring(*s) for s in shape])
    out += loft(looks.satin, [ring(0.60, -3.30), ring(0.84, -3.26), ring(0.90, -3.16), ring(0.90, -2.66), ring(0.96, -2.58)])
    out += loft(looks.chrome, [ring(1.83, 1.82), ring(1.81, 1.95), ring(1.74, 1.99), ring(1.68, 1.95)])
    # The cap is drawn: see textures.shift. One picture across it.
    cap = solid.circle(0, 0, 1.70, 40)
    at = lambda u, v: (p.at(u, v * 1.04, 1.95 + 0.08 * (1 - (u * u + v * v) / 2.9)), p.n, (0.5 + u / 3.4, 0.5 + v / 3.4))
    for s0, s1 in ((1, 0.66), (0.66, 0.33), (0.33, 0)):
        for (a, b), (c, d) in zip(cap, cap[1:] + cap[:1]):
            q = [at(a * s0, b * s0), at(c * s0, d * s0), at(c * s1, d * s1), at(a * s1, b * s1)]
            out += [(looks.shift, [q[0], q[1], q[2]])] + ([(looks.shift, [q[0], q[2], q[3]])] if s1 else [])
    seam, normals = [], []                                  # one sewn seam down the side that faces the driver
    for (r0, n0), (r1, n1) in zip(shape[2:], shape[3:-1]):
        seam.append(p.at(0, -r0 * 1.04, n0))
        normals.append(unit(tuple(-a * (n1 - n0) - b * (r1 - r0) for a, b in zip(p.u, p.n))))
    out += stitches(looks, seam, normals, 0.17, 0.11, 0.035, 0.02)
    foot, head = (x, LEVER_Y + lean * 1.0, 44.5), p.at(0, 0, -2.9)
    return out + solid.hose(looks.satin, [foot, solid.mix(foot, head, 0.5), head], 0.50, 16, 4), lean


SLICES = (0.0, 0.16, 0.34, 0.54, 0.77, 1.0)                 # of the lever's way, from the foot to the neck; also in scharfCabin.lua


def gaiter(looks, slope):
    """Soft leather, sewn at the corners, gathered around the lever. Its foot stays under the frame, its neck goes with the
    lever: it is made of SLICES, each of which takes a larger share of the lever's way than the one below. Returns them."""
    wide, deep, low, high = GAITER
    sides = 48

    def on(t, a, tuck=0.0):
        c, s = math.cos(a), math.sin(a)
        e = 0.30 + 0.70 * min(1, t * 1.25) ** 0.8           # from a rounded square to round
        body = 1 - 0.82 * t ** 0.85 + 0.06 * math.sin(math.pi * min(1, t * 1.15))
        folds = 0.13 * math.sin(math.pi * min(1, t / 0.96)) ** 0.7
        roll = 0.13 * math.sin(2 * math.pi * (3.2 * t + 0.10 * math.cos(2 * a) + 0.05 * math.sin(5 * a))) * min(1, max(0, (t - 0.12) * 4)) * max(0, 1 - t ** 6)
        k = roll + folds * 0.5 * math.cos(4 * a) + 0.05 * math.sin(7 * a + 5 * t) * folds * 6
        u = (wide * body + k - tuck) * math.copysign(abs(c) ** e, c)
        v = (deep * body + k - tuck) * math.copysign(abs(s) ** e, s)
        up = low + (high - low) * (t ** 0.88)
        return u, LEVER_Y + v + slope * (up - 44.5) * t, up
    count, slices = len(SLICES), []
    seams = [[on(i / 40, q * math.pi / 4) for i in range(37)] for q in (1, 3, 5, 7)]
    for j in range(count):
        t0, t1 = j / count, (j + 1) / count
        inside = [[on(t0 - 0.035, 2 * math.pi * k / sides, 0.30) for k in range(sides)]] if j else []       # tucked into the slice below
        part = loft(looks.boot, inside + [[on(t0 + (t1 - t0) * i / 5, 2 * math.pi * k / sides) for k in range(sides)] for i in range(6)])
        for q, path in zip((1, 3, 5, 7), seams):
            a = q * math.pi / 4
            way = unit((math.cos(a), math.sin(a), 0.35))
            piece = [p for i, p in enumerate(path) if t0 - 1e-6 <= i / 40 <= t1 + 1e-6]
            part += stitches(looks, piece, [way] * (len(piece) - 1), 0.22, 0.13, 0.035, 0.03) if len(piece) > 1 else []
        slices.append(part)
    back = slope * (high - 44.5)
    neck = lambda r, z: [(r * math.cos(a), LEVER_Y + back + r * math.sin(a), z) for a in (2 * math.pi * k / 24 for k in range(24))]
    slices[-1] += loft(looks.satin, [neck(0.95, high - 0.5), neck(1.02, high - 0.3), neck(1.02, high + 0.15), neck(0.90, high + 0.32), neck(0.44, high + 0.36)])
    return slices


def frame(looks):
    p = Panel((0, LEVER_Y, CONSOLE), (1, 0, 0), (0, 1, 0))
    edge = lambda inset: rounded(-5.95 + inset, -5.9 + inset, 5.95 - inset, 5.9 - inset, 1.3 - inset * 0.6, 6)
    line = lambda pairs, mat: loft(mat, [p.ring(edge(i), n) for i, n in pairs])
    return line([(0, -0.5), (0, 0.32), (0.10, 0.50), (0.30, 0.58)], looks.satin) + line([(0.30, 0.58), (0.36, 0.64), (0.52, 0.64), (0.58, 0.58)], looks.chrome) \
        + line([(0.58, 0.58), (1.00, 0.55), (1.18, 0.42), (1.22, -0.2)], looks.satin)


BRAKE_X, BRAKE_Y = -2.1, (15.0, 23.4)                        # the handbrake's slot in the console
BRAKE_AT = (-2.1, 17.6, 43.0)                                # where its lever turns


KEYHOLE = (-23.6, 55.65, 61.2)                              # the lock's face; the key turns around this line to the right


def key(looks):
    """One key, pushed home: a short stretch of blade, a flat head with a hole, and a leather tag on its ring."""
    x, y, z = KEYHOLE
    out = solid.case(looks.satin, (x - 1.0, y - 0.11, z - 0.42), (x + 1.1, y + 0.11, z + 0.42), 0.1, 0.03, 2)
    head = [(x + 0.9 + a, z + b) for a, b in ((0, -0.62), (0.5, -1.15), (1.5, -1.45), (2.6, -1.15), (3.0, 0.0), (2.6, 1.15), (1.5, 1.45), (0.5, 1.15), (0, 0.62))]
    c = (x + 2.3, z)
    smooth = [p[:2] for p in curve([(*p, 0.0) for p in head + head[:1]], 4)][:-1]
    eye = [(x + 3.25 + 0.30 * math.cos(a), z + 0.30 * math.sin(a)) for a in (2 * math.pi * k / 16 for k in range(16))]
    ring = lambda s, d: [(c[0] + (a - c[0]) * s, y + d, c[1] + (b - c[1]) * s) for a, b in smooth]
    shell = loft(looks.vinyl, [ring(0.90, -0.34), ring(0.985, -0.27), ring(1.0, -0.12), ring(1.0, 0.12), ring(0.985, 0.27), ring(0.90, 0.34)])
    middle = lambda p: (c[0], p[1], c[1])
    if sum(dot(n, solid.sub(p, middle(p))) for _, t in shell for p, n, _ in t) < 0:
        shell = [(m, [(p, tuple(-k for k in n), uv) for p, n, uv in reversed(t)]) for m, t in shell]
    out += shell
    for s in (-1, 1):
        rim = ring(0.90, 0.34 * s)
        cap = solid.disc(looks.vinyl, rim)
        out += cap if cap[0][1][0][1][1] * s > 0 else solid.disc(looks.vinyl, rim[::-1])
        spot = [(x + 2.1 + 0.62 * math.cos(a), y + 0.35 * s, z + 0.62 * math.sin(a)) for a in (2 * math.pi * k / 24 for k in range(24))]
        cap = solid.disc(looks.chrome, spot)
        out += cap if cap[0][1][0][1][1] * s > 0 else solid.disc(looks.chrome, spot[::-1])
    return out


def handbrake(looks):
    """A leather grip with a push button. A leather boot belongs to the lever and runs from the grip down into the framed
    slot, so that there is no gap however far it is pulled. Returns (lever, slot)."""
    x, (y0, y1) = BRAKE_X, BRAKE_Y
    mid, half = (y0 + y1) / 2, (y1 - y0) / 2
    p = Panel((x, mid, CONSOLE), (1, 0, 0), (0, 1, 0))
    edge = lambda inset: rounded(-2.15 + inset, -half + inset, 2.15 - inset, half - inset, max(0.2, 1.0 - 0.6 * inset), 6)
    slot = loft(looks.satin, [p.ring(edge(i), n) for i, n in ((0, -0.3), (0, 0.24), (0.08, 0.40), (0.22, 0.48), (0.42, 0.46), (0.52, 0.30), (0.52, 0.03))])
    slot += solid.disc(looks.gap, p.ring(edge(0.50), 0.03))
    a, b = (x, 19.6, 46.9), (x, 30.2, 50.2)
    axis, long = unit(solid.sub(b, a)), math.dist(a, b)
    up = unit(cross((1, 0, 0), axis))
    sides = 36
    ring = lambda t, wide, high: [tuple(o + axis[i] * t + (wide * math.cos(q), 0, 0)[i] + up[i] * high * math.sin(q) for i, o in enumerate(a))
                                  for q in (-2 * math.pi * k / sides for k in range(sides))]
    lever = loft(looks.nappa, [ring(t * long, w, h) for t, w, h in ((-0.03, 0.86, 0.92), (0.01, 1.02, 1.08), (0.07, 1.12, 1.20), (0.25, 1.20, 1.28), (0.46, 1.16, 1.22), (0.62, 1.12, 1.16),
                                                                  (0.78, 1.15, 1.20), (0.90, 1.20, 1.27), (0.965, 1.16, 1.22), (1.0, 0.98, 1.02))])
    lever += loft(looks.satin, [ring(long - 0.10, 0.96, 1.0), ring(long + 0.12, 0.96, 1.0), ring(long + 0.24, 0.86, 0.90), ring(long + 0.24, 0.56, 0.56)])
    lever += loft(looks.chrome, [ring(long + 0.20, 0.55, 0.55), ring(long + 0.80, 0.55, 0.55), ring(long + 0.94, 0.45, 0.45)]) + solid.disc(looks.chrome, ring(long + 0.94, 0.45, 0.45))
    seam = [tuple(o + axis[i] * t * long - up[i] * h * 1.005 for i, o in enumerate(a)) for t, h in ((0.10, 1.21), (0.25, 1.28), (0.46, 1.22), (0.62, 1.16), (0.78, 1.20), (0.90, 1.27))]
    lever += stitches(looks, seam, [tuple(-c for c in up)] * 5, 0.17, 0.11, 0.035, 0.02)
    # The boot: from a long rounded foot inside the slot to a ring around the grip's rear end.
    foot = [(x + u, mid + v, 42.5) for u, v in (q for q in rounded(-1.72, -half + 0.45, 1.72, half - 0.45, 0.9, 8))]
    rings = []
    for i in range(15):
        t = i / 14
        line = []
        for q in foot:
            w = math.atan2((q[1] - mid) / half, (q[0] - x) / 1.72)
            # Front of the foot goes to the grip's underside, its rear end over the top.
            n = tuple(o + axis[j] * 0.35 + (1.06 * math.cos(w), 0, 0)[j] - up[j] * 1.12 * math.sin(w) for j, o in enumerate(a))
            s = t ** 0.9
            bulge = math.sin(math.pi * t)
            fold = 0.10 * bulge * math.sin(2 * math.pi * 2.6 * t + 0.6 * math.cos(2 * w))
            c = solid.mix(q, n, s)
            line.append((c[0] + (0.22 * bulge + fold) * math.cos(w), c[1] + (0.25 * bulge + fold) * math.sin(w), c[2] + (0.5 * bulge if math.sin(w) < 0 else -0.15 * bulge)))
        rings.append(line)
    lever += loft(looks.boot, rings)
    lever += loft(looks.satin, [ring(0.05, 1.00, 1.06), ring(0.08, 1.14, 1.21), ring(0.16, 1.18, 1.25), ring(0.55, 1.18, 1.25), ring(0.63, 1.12, 1.19)])
    return lever, slot


def pad(looks, p, half_wide, half_high, ribs):
    """Ribbed rubber in a steel tray."""
    edge = lambda grow: rounded(-half_wide - grow, -half_high - grow, half_wide + grow, half_high + grow, 0.9 + grow, 5)
    out = loft(looks.tray, [p.ring(edge(g), n) for g, n in ((-0.3, -0.62), (0.12, -0.55), (0.22, -0.40), (0.22, 0.05), (0.10, 0.12), (0.0, 0.06))])
    out += solid.disc(looks.tray, p.ring(edge(-0.3), -0.62)[::-1])
    out += loft(looks.rubber, [p.ring(edge(g), n) for g, n in ((0.0, 0.0), (0.0, 0.22), (-0.10, 0.34), (-0.25, 0.36))]) + p.face(looks.rubber, edge(-0.25), 0.36)
    step = 2 * (half_high - 0.55) / ribs
    for i in range(ribs):
        v = -half_high + 0.55 + step * (i + 0.5)
        bar = lambda g: rounded(-half_wide + 0.55 - g, v - step * 0.27 - g, half_wide - 0.55 + g, v + step * 0.27 + g, min(0.12, step * 0.2) + g, 3)
        out += loft(looks.rubber, [p.ring(bar(g), n) for g, n in ((0.05, 0.34), (0.03, 0.56), (-0.05, 0.62))]) + p.face(looks.rubber, bar(-0.05), 0.62)
    return out


def bar(mat, points, wide, thick):
    """A flat steel arm along a line in the plane of the car."""
    path = curve(points, 6)
    rings = []
    for i, q in enumerate(path):
        d = unit(solid.sub(path[min(len(path) - 1, i + 1)], path[max(0, i - 1)]))
        n = cross((1, 0, 0), d)
        rings.append([(q[0] + u, q[1] + v * n[1], q[2] + v * n[2]) for u, v in rounded(-wide / 2, -thick / 2, wide / 2, thick / 2, 0.2, 2)])
    out = loft(mat, rings)
    mid = tuple(sum(c) / len(rings[0]) for c in zip(*rings[0]))
    return out if dot(out[0][1][0][1], solid.sub(out[0][1][0][0], mid)) > 0 else loft(mat, [r[::-1] for r in rings])


def pedals(looks, pad=pad):
    out = {}
    for n, x in PADS.items():
        p = Panel((x, *PAD), (1, 0, 0), unit((0, 0.46, 0.89)))
        y, z = PAD
        arm = [(x, y + 0.7, z - 0.6), (x, y + 3.2, z + 1.6), (x, y + 6.8, z + 6.4), (x, 77.6, 43.0), (x, 79.6, 52.0)]
        out[n] = pad(looks, p, 3.45, 2.65, 6) + bar(looks.arm, arm, 1.7, 0.75)
    x, y, z = ORGAN
    p = Panel((x, y + 3.3, z + 8.9), (1, 0, 0), unit((0, 0.36, 0.93)))
    out["throttle"] = pad(looks, p, 2.55, 8.3, 14) + solid.case(looks.satin, (x - 2.3, y - 1.0, z - 1.0), (x + 2.3, y + 1.6, z + 0.9), 0.5, 0.3)
    return out
