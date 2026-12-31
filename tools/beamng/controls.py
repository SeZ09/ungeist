"""What hands and feet touch: gear knob, gaiter and frame of the manual, and the pedals."""
import math

import solid
from dash import Panel
from solid import curve, flat, loft, rounded
from vectors import cross, dot, unit

LEVER_Y, CONSOLE = 45.85, 43.5                              # middle of the gate, top of the console
GAITER = (4.75, 4.95, 43.7, 51.6)                           # half sizes at the foot, bottom, top
PADS = {"clutch": -48.8, "brake": -37.2}                    # sideways
PAD = (67.0, 30.5)                                          # their middle (y, z)
HUNG = (0.0, 80.0, 56.0)                                    # clutch and brake hang from here
ORGAN = (-26.8, 69.6, 18.6)                                 # the accelerator stands on the floor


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


def knob(stick, looks, shift):
    """A leather knob, sewn down the side that faces the driver, with the shift pattern under a clear lens."""
    round_ = lambda t: "suede" in t[0] and min(p[2] for p, _, _ in t[1]) > 54
    ball = [t for t in stick if round_(t)]
    if not 800 < len(ball) < 1100:
        raise SystemExit(f"patch failed: gear knob {len(ball)}")
    pts = [p for _, t in ball for p, _, _ in t]
    x, y, z = ((min(c) + max(c)) / 2 for c in zip(*pts))
    lean = unit((0, -0.26, 1))
    p = Panel((x, y, z), (1, 0, 0), unit(cross(lean, (1, 0, 0))))
    ring = lambda r, n, k=1.0: p.ring([(u * (1 - 0.05 * k), v * (1 + 0.07 * k)) for u, v in solid.circle(0, 0, r, 48)], n)
    shape = [(0.98, -2.95), (1.14, -2.80), (1.30, -2.35), (1.56, -1.65), (1.88, -0.85), (2.16, -0.05), (2.33, 0.70), (2.34, 1.25), (2.22, 1.68), (2.02, 1.92), (1.90, 1.97)]
    out = loft(looks.nappa, [ring(*s) for s in shape])
    out += loft(looks.chrome, [ring(0.66, -3.75, 0), ring(0.90, -3.70, 0), ring(0.97, -3.60, 0), ring(0.97, -3.05, 0), ring(0.90, -2.92, 0)])
    out += loft(looks.chrome, [ring(1.92, 1.93), ring(1.90, 2.05), ring(1.83, 2.10), ring(1.76, 2.05)])
    out += loft(looks.dark, [ring(1.78, 2.05), ring(1.2, 2.12), ring(0.0, 2.15)])
    for s in (-1, 1):                                       # two rows of thread beside the seam
        line, normals = [], []
        for (r0, n0), (r1, n1) in zip(shape[2:], shape[3:-1]):
            line.append(p.at(s * 0.13, -r0 * 1.07, n0))
            normals.append(unit(tuple(-a * (n1 - n0) - b * (r1 - r0) for a, b in zip(p.u, p.n))))
        out += stitches(looks, line, normals)
    lever = [(LEVER_Y + (y - LEVER_Y) * t, 45.9 + (z - 3.3 - 45.9) * t) for t in (0, 0.5, 1)]
    out += solid.hose(looks.satin, [(x, *q) for q in lever], 0.58, 20, 3)
    for path in shift["lines"]:
        out += p.pen(looks.white, [(1.12 * u, 1.05 * v) for u, v in path], 0.095, 2.17)
    for text, u, v in shift["text"]:
        out += p.text(looks.white, text, 1.12 * u, 1.17 * v, 0.40, 0.080, 2.17)
    return out


def gaiter(looks):
    """Soft leather, sewn at the corners, gathered under the knob."""
    wide, deep, low, high = GAITER
    sides, steps, rings = 80, 26, []

    def on(t, a):
        c, s = math.cos(a), math.sin(a)
        e = 0.30 + 0.70 * min(1, t * 1.25) ** 0.8           # from a rounded square to round
        body = 1 - 0.80 * t ** 0.92 + 0.10 * math.sin(math.pi * min(1, t * 1.15))
        folds = 0.16 * math.sin(math.pi * min(1, t / 0.96)) ** 0.7
        roll = 0.20 * math.sin(2 * math.pi * (3.4 * t + 0.10 * math.cos(2 * a) + 0.05 * math.sin(5 * a))) * min(1, max(0, (t - 0.12) * 4)) * max(0, 1 - t ** 6)
        k = roll + folds * 0.5 * math.cos(4 * a) + 0.06 * math.sin(7 * a + 5 * t) * folds * 6
        u = (wide * body + k) * math.copysign(abs(c) ** e, c)
        v = (deep * body + k) * math.copysign(abs(s) ** e, s)
        return u, LEVER_Y + v, low + (high - low) * (t ** 0.88)
    for i in range(steps + 1):
        rings.append([on(i / steps, 2 * math.pi * k / sides) for k in range(sides)])
    out = loft(looks.boot, rings)
    for q in (1, 3, 5, 7):
        a = q * math.pi / 4
        path = [on(i / 40, a) for i in range(37)]
        way = unit((math.cos(a), math.sin(a), 0.35))
        out += stitches(looks, path, [way] * 36, 0.26, 0.16, 0.05, 0.05)
    neck = lambda r, z: [(r * math.cos(a), LEVER_Y + r * math.sin(a), z) for a in (2 * math.pi * k / 32 for k in range(32))]
    return out + loft(looks.satin, [neck(0.62, high - 0.55), neck(1.10, high - 0.5), neck(1.22, high - 0.3), neck(1.22, high + 0.25), neck(1.10, high + 0.42), neck(0.60, high + 0.45)])


def frame(looks):
    p = Panel((0, LEVER_Y, CONSOLE), (1, 0, 0), (0, 1, 0))
    edge = lambda inset: rounded(-5.95 + inset, -5.9 + inset, 5.95 - inset, 5.9 - inset, 1.3 - inset * 0.6, 6)
    line = lambda pairs, mat: loft(mat, [p.ring(edge(i), n) for i, n in pairs])
    return line([(0, -0.5), (0, 0.32), (0.10, 0.50), (0.30, 0.58)], looks.satin) + line([(0.30, 0.58), (0.36, 0.64), (0.52, 0.64), (0.58, 0.58)], looks.chrome) \
        + line([(0.58, 0.58), (1.00, 0.55), (1.18, 0.42), (1.22, -0.2)], looks.satin)


BRAKE_X, BRAKE_Y = -2.1, (14.9, 27.6)                        # the handbrake's slot in the console


def handbrake(looks):
    """A leather grip with a push button on a flat steel arm, and the framed slot it stands in. Returns (lever, slot)."""
    x, (y0, y1) = BRAKE_X, BRAKE_Y
    mid = (y0 + y1) / 2
    p = Panel((x, mid, CONSOLE), (1, 0, 0), (0, 1, 0))
    half = (y1 - y0) / 2
    edge = lambda inset: rounded(-1.95 + inset, -half + inset, 1.95 - inset, half - inset, max(0.2, 0.9 - 0.6 * inset), 6)
    slot = loft(looks.satin, [p.ring(edge(i), n) for i, n in ((0, -0.3), (0, 0.22), (0.08, 0.36), (0.22, 0.42), (0.40, 0.40), (0.48, 0.25))])
    # Soft leather with a slit, a little raised along it.
    slot += loft(looks.boot, [p.ring(edge(i), n) for i, n in ((0.46, 0.20), (0.75, 0.34), (1.1, 0.52), (1.45, 0.72), (1.62, 0.76))])
    slot += loft(looks.gap, [p.ring(edge(i), n) for i, n in ((1.62, 0.76), (1.70, 0.55), (1.80, 0.2))]) + solid.disc(looks.gap, p.ring(edge(1.80), 0.2))
    for s in (-1, 1):
        line = [p.at(s * 0.62, v, 0.71) for v in (-half + 1.5, 0, half - 1.5)]
        slot += stitches(looks, line, [p.n, p.n], 0.26, 0.16, 0.05, 0.03)
    a, b = (x, 15.9, 46.0), (x, 28.0, 49.3)
    axis = unit(solid.sub(b, a))
    up = unit(cross((1, 0, 0), axis))
    long = math.dist(a, b)
    ring = lambda t, wide, high, sides=40: [tuple(o + axis[i] * t + (wide * math.cos(q), 0, 0)[i] + up[i] * high * math.sin(q) for i, o in enumerate(a))
                                            for q in (-2 * math.pi * k / sides for k in range(sides))]
    lever = loft(looks.nappa, [ring(t * long, w, h) for t, w, h in ((0.02, 0.95, 1.02), (0.05, 1.12, 1.20), (0.12, 1.22, 1.32), (0.28, 1.28, 1.38), (0.46, 1.22, 1.30), (0.62, 1.16, 1.22),
                                                                  (0.78, 1.20, 1.26), (0.90, 1.28, 1.36), (0.965, 1.24, 1.30), (1.0, 1.04, 1.08))])
    lever += loft(looks.satin, [ring(-0.55, 0.70, 0.78), ring(-0.50, 0.92, 1.0), ring(0.2, 1.0, 1.08), ring(0.42, 0.92, 1.0)]) + solid.disc(looks.satin, ring(-0.55, 0.70, 0.78)[::-1])
    lever += loft(looks.chrome, [ring(long - 0.10, 1.00, 1.04), ring(long + 0.10, 1.00, 1.04), ring(long + 0.22, 0.90, 0.94), ring(long + 0.22, 0.62, 0.62), ring(long + 1.05, 0.60, 0.60),
                                 ring(long + 1.20, 0.50, 0.50)]) + solid.disc(looks.chrome, ring(long + 1.20, 0.50, 0.50))
    seam = [tuple(o + axis[i] * t * long - up[i] * h * 1.005 for i, o in enumerate(a)) for t, h in ((0.12, 1.32), (0.28, 1.38), (0.46, 1.30), (0.62, 1.22), (0.78, 1.26), (0.90, 1.36))]
    for s in (-1, 1):
        lever += stitches(looks, [(q[0] + s * 0.16, *q[1:]) for q in seam], [tuple(-c for c in up)] * 5, 0.24, 0.15, 0.05, 0.03)
    # The arm, bent, down into the console.
    bar = [(9.5, 33.0), (15.2, 38.0), (17.3, 42.0), (17.6, 45.0), (18.6, 46.7)]
    out = []
    for (ya, za), (yb, zb) in zip(bar, bar[1:]):
        out.append((ya, za, unit((0, yb - ya, zb - za))))
    out.append((*bar[-1], out[-1][2]))
    rings = [[(x + sx * 0.32, y - d[2] * sy * 0.85, z + d[1] * sy * 0.85) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for y, z, d in out]
    return lever + solid.outward(loft(looks.arm, rings, smooth=False)), slot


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


def pedals(looks):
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
