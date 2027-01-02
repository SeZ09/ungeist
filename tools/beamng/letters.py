"""Chrome lettering in six typefaces, as solid letters with a bevelled edge.

letterforms.json holds the outlines of Barlow Semi Condensed, Saira Semi Condensed, Archivo, Michroma, Libre Bodoni and Kanit
(all under the SIL Open Font License 1.1), one unit to the height of a capital.
"""
import json
import math
from functools import lru_cache
from pathlib import Path

import solid
from solid import sub
from vectors import cross, unit

FORMS = json.loads((Path(__file__).parent / "letterforms.json").read_text())
STYLES = {"square": "Square-Round", "slim": "Slim", "heavy": "Heavy", "wide": "Wide", "serif": "Serif", "slant": "Slanted"}
TRACK = {"square": 0.06, "slim": 0.05, "heavy": 0.03, "wide": 0.02, "serif": 0.04, "slant": 0.04}


def measure(style, text, high):
    return sum(FORMS[style][c][0] + TRACK[style] if c != " " else 0.34 for c in text) * high - TRACK[style] * high


@lru_cache(None)
def split(style, c, i):
    """A letter's outline cut into triangles, as numbers of its points: first the outer ring's, then the holes'."""
    outer, holes = FORMS[style][c][1][i]
    k = 1000                                                # the search for ears wants sizes above its own tolerance
    rings = [[(a * k, b * k) for a, b in r] for r in (outer, *holes)]
    place = {p: n for n, p in enumerate(p for r in rings for p in r)}
    return [tuple(place[p] for p in t) for t in solid.sheet(rings[0], rings[1:])]


def row(style, text, x, y, high, lean=0.0):
    """[(outline, holes, triangles)] with the lower left corner of the first letter at (x, y)."""
    out = []
    for c in text:
        if c == " ":
            x += 0.34 * high
            continue
        wide, shapes = FORMS[style][c]
        put = lambda ring: [(x + (a + lean * b) * high, y + b * high) for a, b in ring]
        out += [(put(outer), [put(h) for h in holes], split(style, c, i)) for i, (outer, holes) in enumerate(shapes)]
        x += (wide + TRACK[style]) * high
    return out


def triangles(shapes):
    return [[points[i] for i in t] for o, holes, cut in shapes for points in [[p for r in (o, *holes) for p in r]] for t in cut]


def grown(ring, by):
    """An anticlockwise outline pushed outwards."""
    out, n = [], len(ring)
    for i, p in enumerate(ring):
        a, b = ring[i - 1], ring[(i + 1) % n]
        u, v = unit((p[0] - a[0], p[1] - a[1])), unit((b[0] - p[0], b[1] - p[1]))
        m = (u[1] + v[1], -u[0] - v[0])
        size = m[0] ** 2 + m[1] ** 2
        k = min(2 * by / size, 1.6 * abs(by) / math.sqrt(size), key=abs) if size > 0.05 else 0
        if by < 0:
            k = -abs(k)
        out.append((p[0] + m[0] * k, p[1] + m[1] * k))
    return out


def solids(mat, shapes, at, n, deep, bevel=0.05, grow=0.0):
    """Letters with a front, a bevelled edge and sides. at(x, y, h): a point h above the ground; n: the direction they face."""
    out = []
    for outer, holes, cut in shapes:
        if grow:
            outer, holes = grown(outer, grow), [grown(h, -grow) for h in holes]
        face = [grown(outer, -bevel)] + [grown(h, bevel) for h in holes]
        front = [at(*p, deep) for r in face for p in r]
        out += [(mat, [(front[i], n, (0, 0)) for i in t]) for t in cut]
        for inner, edge, way in zip(face, [outer] + holes, [1] + [-1] * len(holes)):
            for i in range(len(edge)):
                j = (i + 1) % len(edge)
                for a, b in (((inner, deep), (edge, deep - bevel)), ((edge, deep - bevel), (edge, 0))):
                    q = [at(*b[0][i], b[1]), at(*b[0][j], b[1]), at(*a[0][j], a[1]), at(*a[0][i], a[1])]
                    q = q if way > 0 else q[::-1]
                    c = cross(sub(q[2], q[0]), sub(q[3], q[1]))
                    if sum(v * v for v in c) > 1e-12:
                        out += solid.flat(mat, q, unit(c))
    return out


def on(panel, mat, text, u, v, high, style="square", lift=0.12, deep=0.0):
    """On a flat panel, centred at (u, v)."""
    shapes = row(style, text, u - measure(style, text, high) / 2, v - high / 2, high)
    if deep:
        return solids(mat, shapes, lambda x, y, h: panel.at(x, y, lift + h), panel.n, deep, deep * 0.35)
    return [(mat, [(panel.at(*p, lift), panel.n, (0, 0)) for p in t]) for t in triangles(shapes)]


def foil(sheets, mat, group, view, text, u, v, high, style="square", lift=0.3, grow=0.0):
    """Flat lettering that lies on the sheet metal, centred at (u, v)."""
    shapes = row(style, text, u - measure(style, text, high) / 2, v - high / 2, high)
    if grow:
        shapes = [(grown(o, grow), [grown(h, -grow) for h in hs], cut) for o, hs, cut in shapes]
    return sheets.shape(mat, group, view, triangles(shapes), lift)
