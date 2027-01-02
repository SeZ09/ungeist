"""The pressed frame below the bonnet: rails around the insulation and a V across it, with holes to save weight."""
import math

import solid
from safety import hits
from strips import arrays

SIDE, FRONT, REAR = 57.0, 194.5, 107.5                      # the frame's middle line


def under(sheet, x, y):
    """Height of the sheet above a point."""
    d = hits(sheet, (x, y, 30), (0, 0, 1))
    return 30 + d if d < 200 else None


def rail(mat, dark, sheet, path, wide, deep, holes=0, top=1.3):
    """A hat-shaped pressing along a line, its flanges against the sheet. path: (x, y)"""
    points = [p for a, b in zip(path, path[1:]) for p in (solid.mix((*a, 0), (*b, 0), i / max(1, int(math.dist(a, b) / 4))) for i in range(max(1, int(math.dist(a, b) / 4))))] + [(*path[-1], 0)]
    rows = []
    for i, p in enumerate(points):
        a, b = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        side = (-(b[1] - a[1]) / d, (b[0] - a[0]) / d)
        end = min(1, min(i, len(points) - 1 - i) / 1.5 + 0.1)
        z = under(sheet, p[0], p[1])
        if z is None:
            continue
        rows.append([(p[0] + side[0] * u, p[1] + side[1] * u, z - top - h * (end if h > 0.3 else 1)) for u, h in
                     ((-wide / 2 - 1.4, 0), (-wide / 2 - 1.3, 0.25), (-wide / 2, 0.3), (-wide / 2 + 0.7, deep - 0.3), (-wide / 2 + 1.2, deep), (wide / 2 - 1.2, deep), (wide / 2 - 0.7, deep - 0.3), (wide / 2, 0.3), (wide / 2 + 1.3, 0.25), (wide / 2 + 1.4, 0))])
    out = solid.loft(mat, rows, closed=False)
    if sum(n[2] for _, t in out for _, n, _ in t) > 0:      # it is looked at from below
        out = [(m, [(p, tuple(-k for k in n), uv) for p, n, uv in reversed(t)]) for m, t in out]
    for j in range(holes):
        row = rows[round((j + 0.5) * (len(rows) - 1) / holes)]
        near = rows[min(len(rows) - 1, round((j + 0.5) * (len(rows) - 1) / holes) + 1)]
        c = tuple((a + b) / 2 for a, b in zip(row[4], row[5]))
        way = [b - a for a, b in zip(row[4], near[4])]
        size = math.hypot(way[0], way[1]) or 1
        r, lng = wide * 0.24, wide * 0.52
        f = (way[0] / size, way[1] / size)
        oval = [(c[0] + f[0] * lng * math.cos(a) - f[1] * r * math.sin(a), c[1] + f[1] * lng * math.cos(a) + f[0] * r * math.sin(a), c[2] - 0.06 + way[2] / size * lng * math.cos(a)) for a in (-2 * math.pi * k / 20 for k in range(20))]
        out += solid.disc(dark, oval)
    return out


def bonnet(skin, paint, dark):
    sheet = arrays(skin)
    c = 7.0                                                 # the corners are cut
    ring = [(0, REAR), (-SIDE + c, REAR), (-SIDE, REAR + c), (-SIDE, FRONT - c - 2), (-SIDE + c + 2, FRONT), (0, FRONT)]
    other = [(-x, y) for x, y in ring]
    out = rail(paint, dark, sheet, ring, 6.4, 2.6, 12) + rail(paint, dark, sheet, other, 6.4, 2.6, 12)
    for s in (-1, 1):
        out += rail(paint, dark, sheet, [(s * 7, FRONT - 2), (s * 43, REAR + 3)], 5.6, 2.2, 5, top=3.0)
    return out
