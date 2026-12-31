"""Working mirrors: the glass of all three shows what is behind the car (the game's "mirrors" section).

Each glass is a mesh of its own with the game's material "mirror". It stands so that the driver looks along
VIEW, and the numbers in the section say the same: where the glass is and which way it faces.
"""
import json
import math
import re

import solid
from panels import clip
from dash import Panel, key
from solid import loft, rounded
from vectors import cross, dot, unit

GLASS = "mirror"                                            # the game's own material
EYE = (0.332, 0.202, 1.4726)                                # the driver's, in the vehicle
FIXTURE = {"L": "EFT_MIRROR2", "R": "EFT_MIRROR1"}
TURN = {"L": 0, "R": -10}                                   # the housing on the far side looks more towards the driver
CHROME = "chromefixture"
BACK = 0.075                                                # m, towards the rear
INSIDE = (0.7, 29.2, 107.0)                                 # the inner mirror's glass
OLD_HEAD = ((-14, 28, 102), (15.5, 35, 111.8))
WIDE, HIGH = 23.4, 5.9


def view(side):
    """Where the driver looks by way of the mirror."""
    a = math.radians({"L": 8, "R": -8}[side])
    return unit((math.sin(a), math.cos(a), -0.02))


def facing(at, way):
    """The normal of a mirror that sends the look from the eye along `way`."""
    eye = unit(tuple(e - p for e, p in zip(EYE, at)))
    return unit(tuple(a + b for a, b in zip(eye, way)))


def geometry(dae, name):
    start = dae.index(f'<geometry id="{name}-lib"')
    return start, dae.index("</geometry>", start)


def strip(dae, uid):
    """Take the painted-on glass out of both housings. Returns its outlines in the housings' own coordinates."""
    out = {}
    for side, fixture in FIXTURE.items():
        name = re.search(rf'<geometry id="({uid}_efixturetype__{fixture.lower()}\w*)-lib"', dae)[1]
        a, b = geometry(dae, name)
        geo = dae[a:b]
        P = [float(c) for c in re.search(r'-POSITION-array"[^>]*>([^<]*)<', geo)[1].split()]
        block = re.search(rf'<triangles count="\d+" material="(\w*{CHROME}\w*)">(.*?)<p>([^<]*)</p>\s*</triangles>', geo, re.S)
        step = block[2].count("<input")
        ids = [int(i) for i in block[3].split()[::step]]
        spot = lambda i: tuple(round(c, 4) for c in P[3 * i:3 * i + 3])
        edges = {}
        for k in range(0, len(ids), 3):
            t = [spot(i) for i in ids[k:k + 3]]
            for p, q in zip(t, t[1:] + t[:1]):
                if (q, p) in edges:
                    del edges[q, p]
                elif p != q:
                    edges[p, q] = 1
        after = {p: q for p, q in edges}
        ring = [next(iter(after))]
        while after[ring[-1]] != ring[0]:
            ring.append(after[ring[-1]])
        if len(ring) < 12 or len(ring) != len(after):
            raise SystemExit(f"patch failed: outline of mirror {side}: {len(ring)} of {len(after)}")
        dae = dae[:a] + geo.replace(block[0], "") + dae[b:]
        node = dae.index(f'<node name="{name}"')
        end = dae.index("</node>", node)
        dae = dae[:node] + re.sub(rf'\s*<instance_material symbol="{block[1]}"[^>]*/>', "", dae[node:end]) + dae[end:]
        out[side] = ring
    return dae, out


def pane(outline, p):
    """The glass, with texture coordinates from 0 to 1 over its size."""
    lo, hi = ([f(q[k] for q in outline) for k in (0, 1)] for f in (min, max))
    return [(GLASS, [(p.at(*q), p.n, tuple((q[k] - lo[k]) / (hi[k] - lo[k]) for k in (0, 1))) for q in t]) for t in solid.sheet(outline)]


def plane(at, normal):
    """A panel seen from behind the car: u to the right, v up."""
    right = unit(cross((0, 0, 1), normal))
    return Panel(at, right, cross(normal, right))


def back(main):
    """Both housings further back, clear of the panel in the corner of the door that hid half the glass."""
    for fixture in FIXTURE.values():
        main, n = re.subn(rf'^(\s*\["[^"]*::{fixture}\d", -?[\d.e-]+, )(-?[\d.e-]+)(, -?[\d.e-]+, \{{)', lambda m: f"{m[1]}{float(m[2]) + BACK:.6f}{m[3]}", main, flags=re.M)
        main, k = re.subn(rf'(\["\w+_{fixture.lower()}\w*", \["[^"]*"\], \[\], \{{"pos":\{{"x":-?[\d.]+, "y":)(-?[\d.]+)', lambda m: f"{m[1]}{float(m[2]) + BACK:.6f}", main)
        if (n, k) != (8, 1):
            raise SystemExit(f"patch failed: mirror {n}, {k}")
    return main


def outside(main, outlines, looks, dy, dz):
    """Glass and bezel of the door mirrors, in the body mesh's coordinates. Returns (main, {side: (glass, bezel, centre, normal)})."""
    out = {}
    for side, fixture in FIXTURE.items():
        row = re.search(rf'(\["\w+_{fixture.lower()}\w*", \["[^"]*"\], \[\], \{{"pos":\{{"x":)(-?[\d.]+), "y":(-?[\d.]+), "z":(-?[\d.]+)(\}}, "rot":\{{[^}}]*"z":)(-?[\d.]+)(\}}, "scale":\{{"x":)([\d.]+)', main)
        at, turn, size = [float(row[k]) for k in (2, 3, 4)], float(row[6]) + TURN[side], float(row[8]) / 100
        main = main[:row.start(6)] + f"{turn:.4f}" + main[row.end(6):]
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        place = lambda p: (at[0] + size * (c * p[0] - s * p[1]), at[1] + size * (s * p[0] + c * p[1]), at[2] + size * p[2])
        car = [place(p) for p in outlines[side]]
        middle = tuple((min(k) + max(k)) / 2 for k in zip(*car))
        normal = facing(middle, view(side))
        mesh = lambda v, way=False: (-v[0], -v[1], v[2]) if way else (-100 * v[0], -100 * (v[1] - dy), 100 * (v[2] - dz))
        ring, p = [mesh(v) for v in car], plane(mesh(middle), mesh(normal, True))
        flat_ = [(dot(tuple(a - b for a, b in zip(q, p.o)), p.r), dot(tuple(a - b for a, b in zip(q, p.o)), p.u)) for q in ring]
        if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(flat_, flat_[1:] + flat_[:1])) < 0:
            ring, flat_ = ring[::-1], flat_[::-1]
        grown = lambda f, d: [(u - math.copysign(min(abs(u), d), u) * 1.0, v - math.copysign(min(abs(v), d), v)) if f else (u, v) for u, v in flat_]
        bezel = loft(looks.vinyl, [ring, p.ring(grown(1, 0.35), 0.35), p.ring(grown(1, 0.65), 0.40), p.ring(grown(1, 0.80), 0.05)])
        out[side] = pane(grown(1, 0.75), Panel(p.at(0, 0, 0.10), p.r, p.u)), bezel, middle, normal
    return main, out


def inner(body, looks, world):
    """The mirror on the windscreen: a new head on the old stem."""
    if not 1400 < len(body.part(*OLD_HEAD)) < 1900:
        raise SystemExit("patch failed: old interior mirror")
    # The old stem goes on through the roof; it ends below the glass now.
    stem = body.part((-1.3, 29.0, 108.0), (2.9, 34.5, 116.0))
    if not 300 < len(stem) < 600:
        raise SystemExit(f"patch failed: mirror stem {len(stem)}")
    stem = clip(stem, lambda p: 113.7 - 0.5 * (p[1] - 32) - p[2])[0]
    middle = world(INSIDE)
    normal = facing(middle, unit(tuple(a - b for a, b in zip(world((0, -150, 98)), middle))))
    p = plane(INSIDE, (-normal[0], -normal[1], normal[2]))
    edge = lambda g: rounded(-WIDE / 2 - g, -HIGH / 2 - g, WIDE / 2 + g, HIGH / 2 + g, 1.5 + g, 6)
    rings = [(-1.5, -3.0), (-0.7, -2.8), (0.0, -2.2), (0.42, -1.2), (0.5, 0.0), (0.44, 0.22), (0.28, 0.34), (0.10, 0.34), (0.0, 0.22), (-0.02, 0.08)]
    out = loft(looks.vinyl, [p.ring(edge(g), n) for g, n in rings]) + solid.disc(looks.vinyl, p.ring(edge(-1.5), -3.0)[::-1])
    glass = pane(edge(0), Panel(p.at(0, 0, 0.10), p.r, p.u))
    # The lever for driving at night.
    out += key(looks, p, 0, -HIGH / 2 - 0.9, 2.2, 1.1, -1.7, -1.0, looks.vinyl)
    return out + stem, glass, middle, normal


def angles(normal):
    return {"x": round(math.degrees(math.asin(-normal[2])), 2), "y": 0, "z": round(math.degrees(math.atan2(normal[0], normal[1])), 2)}


def section(main, uid, rows):
    """rows: [(mesh, (three nodes), centre, normal, icon)]"""
    spots = {m[1]: tuple(map(float, m.group(2, 3, 4))) for m in re.finditer(r'^\s*\["([^"]+)", (-?[\d.e-]+), (-?[\d.e-]+), (-?[\d.e-]+), \{', main, re.M)}
    lines = ['["mesh", "idRef:", "id1:", "id2:"],']
    for mesh, nodes, at, normal, icon in rows:
        shift = {k: round(a - b, 4) for k, a, b in zip("xyz", at, spots[nodes[0]])}
        lines.append(json.dumps([mesh, *nodes, {"refBaseTranslation": shift, "baseRotationGlobal": angles(normal), "icon": icon}]) + ",")
    at = main.index('"triangles": [')
    return main[:at] + '"mirrors": [\n' + "".join(f"\t\t\t{r}\n" for r in lines) + "\t\t],\n\n\t\t" + main[at:]


def corner(main, side):
    """Three nodes of a housing's box: at the door, further out, further up."""
    fixture = FIXTURE[side]
    spots = {m[1]: tuple(map(float, m.group(2, 3, 4))) for m in re.finditer(rf'^\s*\["([^"]*::{fixture}\d)", (-?[\d.e-]+), (-?[\d.e-]+), (-?[\d.e-]+)', main, re.M)}
    first = min(spots, key=lambda n: (round(abs(spots[n][0]), 2), round(spots[n][2], 2), -spots[n][1]))
    a = spots[first]
    same = lambda n, ks: all(abs(spots[n][k] - a[k]) < 0.01 for k in ks) and n != first
    return first, next(n for n in spots if same(n, (1, 2))), next(n for n in spots if same(n, (0, 1)))
