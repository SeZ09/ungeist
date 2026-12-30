"""Foils and lettering that lie on the sheet metal: cut out of the panels' own triangles, so they follow every curve and crumple along.

Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import panels
import solid
from vectors import cross, dot, unit

LIFT = 0.15
# How a side is read: the direction to the right and the one up, seen by somebody standing in front of it.
VIEWS = {"left": ((0, -1, 0), (0, 0, 1)), "right": ((0, 1, 0), (0, 0, 1)), "front": ((-1, 0, 0), (0, 0, 1)), "rear": ((1, 0, 0), (0, 0, 1)),
         "bonnet": ((-1, 0, 0), (0, -1, 0)), "roof": ((1, 0, 0), (0, 1, 0))}


class Sheets:
    """The outer skin by the group of nodes it hangs on."""

    def __init__(self, sheets):
        self.sheets = sheets

    def seen(self, group, view, steep=0.25):
        """The triangles of a panel that face the viewer, with their place in the picture."""
        right, up = VIEWS[view]
        out = cross(right, up)
        found = []
        for m, t in self.sheets[group]:
            a, b, c = (p for p, _, _ in t)
            n = cross(solid.sub(b, a), solid.sub(c, a))
            if dot(n, n) > 1e-12 and dot(unit(n), out) > steep:
                flat = [(dot(p, right), dot(p, up)) for p in (a, b, c)]
                found.append(((m, t), min(f[0] for f in flat), max(f[0] for f in flat), min(f[1] for f in flat), max(f[1] for f in flat)))
        return found, right, up

    def shape(self, mat, group, view, outlines, lift=LIFT):
        """Convex outlines (u, v), cut out of the panel."""
        found, right, up = self.seen(group, view)
        out = []
        for o in outlines:
            size = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(o, o[1:] + o[:1]))
            if abs(size) < 1e-6:
                continue
            o = o if size > 0 else o[::-1]
            box = min(p[0] for p in o), max(p[0] for p in o), min(p[1] for p in o), max(p[1] for p in o)
            some = [t for t, u0, u1, v0, v1 in found if u0 < box[1] and u1 > box[0] and v0 < box[3] and v1 > box[2]]
            for a, b in zip(o, o[1:] + o[:1]):
                d = b[0] - a[0], b[1] - a[1]
                some, _ = panels.clip(some, lambda p: d[0] * (dot(p, up) - a[1]) - d[1] * (dot(p, right) - a[0]))
            out += some
        return self.foil(mat, out, lift)

    def foil(self, mat, tris, lift=LIFT):
        return [(mat, [(panels.add(p, unit(n), lift), n, uv) for p, n, uv in t]) for _, t in tris]

    def cover(self, mat, group, view, lift=LIFT * 0.6, steep=0.2):
        """A whole panel in another colour."""
        return self.foil(mat, [t for t, *_ in self.seen(group, view, steep)[0]], lift)

    def text(self, mat, group, view, what, u, v, high, wide, lift=LIFT, **how):
        strokes = solid.write(mat, what, u, v, high, wide, lambda a, b: (a, b, 0), (0, 0, 1), **how)
        return self.shape(mat, group, view, [[p[:2] for p, _, _ in t] for _, t in strokes], lift)

    def disc(self, mat, group, view, u, v, r, lift=LIFT, sides=40):
        return self.shape(mat, group, view, [solid.circle(u, v, r, sides)], lift)

    def band(self, mat, group, view, a, b, lift=LIFT):
        """A stripe: a and b are its lower and upper edge as (u, v) points of equal number."""
        return self.shape(mat, group, view, [[p, q, s, r] for p, q, r, s in zip(a, a[1:], b, b[1:])], lift)
