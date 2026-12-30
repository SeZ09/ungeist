"""Door hardware: latches and strikers, hinges, rubber seals, felt at the windows, reflectors, and the name on the sills."""
import math

import panels
import solid
from dash import Panel
from panels import BELT, add, border, chains, inward, key, loops
from solid import loft, rounded
from vectors import unit

THICK = 4.5
LATCH = {"f": 57.0, "r": 64.0}
HINGES = (25.5, 58.0)


def outline(skin):
    return {k: e for loop in loops(border(skin)) if min(p[2] for e in loop.values() for p in e) < 60 for k, e in loop.items()}


def edge(skin, z, front):
    """The door's front or rear edge at a height."""
    hits = []
    for a, b in outline(skin).values():
        if (a[2] - z) * (b[2] - z) <= 0 and a[2] != b[2]:
            t = (z - a[2]) / (b[2] - a[2])
            hits.append(tuple(p + (q - p) * t for p, q in zip(a, b)))
    return (max if front else min)(hits, key=lambda p: p[1])


def slope(skin, z, front):
    """Way up along the edge."""
    a, b = edge(skin, z - 3, front), edge(skin, z + 3, front)
    return unit((0, b[1] - a[1], b[2] - a[2]))


def screw(looks, p, u, v, n, r=0.42):
    ring = lambda q, h: p.ring(solid.circle(u, v, q, 12), n + h)
    return loft(looks.zinc, [ring(r, 0), ring(r, 0.10), ring(r * 0.7, 0.18)]) + p.face(looks.zinc, solid.circle(u, v, r * 0.7, 12), n + 0.18) + p.face(looks.dark, solid.circle(u, v, r * 0.38, 6), n + 0.19)


def on_door(looks, name, skin):
    """What moves with the door."""
    side, axle = (-1 if name[1] == "l" else 1), name[0]
    out = []
    # Latch: a steel plate on the rear edge with the slot that takes the striker.
    x, y, z = edge(skin, LATCH[axle], False)
    p = Panel((x - side * 2.35, y - 0.06, z), (1, 0, 0), slope(skin, z, False))
    shape = lambda g: rounded(-1.75 - g, -4.2 - g, 1.75 + g, 4.2 + g, 0.7 + g, 4)
    slot = rounded(-1.75 if side > 0 else -0.35, -0.75, 0.35 if side > 0 else 1.75, 0.75, 0.3, 4)
    out += loft(looks.zinc, [p.ring(shape(0), -0.1), p.ring(shape(0), 0.16), p.ring(shape(-0.08), 0.24)]) + p.face(looks.zinc, shape(-0.08), 0.24) + p.face(looks.dark, slot, 0.26)
    for v in (-3.1, 3.1):
        out += screw(looks, p, 0, v, 0.24)
    # Red reflector for traffic from behind.
    x, y, z = edge(skin, 41.0 if axle == "f" else 44.5, False)
    p = Panel((x - side * 2.3, y - 0.05, z), (1, 0, 0), slope(skin, z, False))
    plate = lambda g: rounded(-1.1 - g, -2.6 - g, 1.1 + g, 2.6 + g, 0.4 + g, 4)
    out += loft(looks.satin, [p.ring(plate(0.2), -0.05), p.ring(plate(0.2), 0.22), p.ring(plate(0), 0.28)]) + p.face(looks.reflector, plate(0), 0.27)
    for z in HINGES:
        x, y, _ = edge(skin, z, True)
        out += solid.case(looks.hinge, (min(x - side * 1.0, x - side * 3.9), y - 0.4, z - 3.2), (max(x - side * 1.0, x - side * 3.9), y + 0.35, z + 3.2), 0.3, 0.15)
        p = Panel((x - side * 2.4, y + 0.35, z), (-1, 0, 0), (0, 0, 1))
        out += screw(looks, p, 0, 1.9, 0) + screw(looks, p, 0, -1.9, 0)
    # Rubber around the inner edge.
    way = inward(f"door_{name}")
    edges = list(outline(skin).values())
    for line in chains(edges):
        line = [q for i, q in enumerate(line) if not i or math.dist(q, line[i - 1]) > 1.2]
        if len(line) < 6:
            continue
        mid = tuple((min(c) + max(c)) / 2 for c in zip(*line))
        pull = lambda q: add(add(q, way(q), THICK + 0.1), (0, mid[1] - q[1], mid[2] - q[2]), 0.75 / max(1, math.hypot(mid[1] - q[1], mid[2] - q[2])))
        closed = math.dist(line[0], line[-1]) < 6
        out += solid.hose(looks.vinyl, [pull(q) for q in line + ([line[0]] if closed else [])], 0.60, 8, 1)
    # Felt where the glass goes into the door, outside and inside.
    window = next(l for l in loops(border(skin)) if min(p[2] for e in l.values() for p in e) > 60)
    foot = sorted({key(p): p for e in window.values() for p in e if abs(e[0][2] - e[1][2]) < 0.35 * math.dist(*e) and max(e[0][2], e[1][2]) < BELT + 7}.values(), key=lambda p: p[1])
    if len(foot) > 1:
        for depth, r in ((0.9, 0.38), (THICK - 0.5, 0.62)):
            out += solid.hose(looks.vinyl, [add(add(q, way(q), depth), (0, 0, 0.12)) for q in foot], r, 8, 1)
    return out


def on_body(looks, skins, paint):
    """What stays on the car."""
    out = []
    for name in panels.DOORS:
        side, axle = (-1 if name[1] == "l" else 1), name[0]
        skin = skins[f"door_{name}"]
        x, y, z = edge(skin, LATCH[axle], False)
        if axle == "f":                                     # on the outer face of the B-pillar
            base, way = (x - side * 4.8, y - 2.6, z), (side, 0, 0)
        else:                                               # on the jamb ahead of the rear wheel
            base, way = (x - side * 3.6, y, z), (0, 1, 0)
        a, reach = (0, 0, 1), 2.7
        q = [add(add(base, a, s), way, d) for s, d in ((-1.3, -0.2), (-1.3, reach - 0.6), (-0.7, reach), (0.7, reach), (1.3, reach - 0.6), (1.3, -0.2))]
        out += solid.hose(looks.zinc, q, 0.42, 10, 3)
        p = Panel(base, (0, side, 0) if axle == "f" else (-1, 0, 0), a)
        shape = rounded(-1.5, -3.2, 1.5, 3.2, 0.5, 4)
        out += loft(looks.zinc, [p.ring(shape, -0.1), p.ring(shape, 0.22)]) + p.face(looks.zinc, shape, 0.22) + screw(looks, p, 0, 2.4, 0.2, 0.36) + screw(looks, p, 0, -2.4, 0.2, 0.36)
        for z in HINGES:
            x, y, _ = edge(skin, z, True)
            c = (x - side * 0.9, y + 0.5, z - 2.7)
            out += solid.lathe(looks.hinge, c, (0, 0, 1), [(0, 0), (0.75, 0), None, (0.75, 1.75), (0.62, 1.8), (0.62, 1.9), (0.75, 1.95), (0.75, 3.55), (0.62, 3.6), (0.62, 3.7), (0.75, 3.75), (0.75, 5.4), None, (0, 5.4)], 16)
            out += solid.case(looks.hinge, (min(x - side * 1.0, x - side * 4.4), y + 0.4, z - 1.0), (max(x - side * 1.0, x - side * 4.4), y + 1.6, z + 1.0), 0.3, 0.15)
    return out


def sill_name(looks, s, y, z):
    """UNGEIST on the steel strip of the front sills, read from outside."""
    letters = solid.write(looks.dark, "UNGEIST", 0, 0, 1.35, 0.20, lambda u, v: (s * (62.4 - v), y + s * u, z), (0, 0, 1))
    return [(m, t if (t[1][0][0] - t[0][0][0]) * (t[2][0][1] - t[0][0][1]) > (t[1][0][1] - t[0][0][1]) * (t[2][0][0] - t[0][0][0]) else [t[0], t[2], t[1]]) for m, t in letters]
