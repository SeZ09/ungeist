"""A pop-up glass roof, as fitted by the thousand in the early eighties: hinged at the front, propped open at the back.

The roof's skin and lining are cut in every car; the piece that fills the hole is a part, so that another one can take its place.
Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import math

import panels
import solid
from solid import case, lathe, loft, rounded
from vectors import cross, dot, unit

HOLE = rounded(-37, -47, 37, -9, 5.5, 5)                    # seen from above
FRONT, REAR, LIFT = -9.0, -47.0, 9.5                        # hinge line, latch, degrees when open


def cut(tris, outline):
    """(inside, outside) of a convex outline seen from above; only the roof is asked."""
    inside, outside = [], []
    x0, x1, y0, y1 = (f(p[i] for p in outline) for i in (0, 1) for f in (min, max))
    for t in tris:
        pts = [p for p, _, _ in t[1]]
        near = min(p[2] for p in pts) > 112 and min(p[0] for p in pts) < x1 and max(p[0] for p in pts) > x0 and min(p[1] for p in pts) < y1 and max(p[1] for p in pts) > y0
        some = [t] if near else []
        if not near:
            outside.append(t)
        for a, b in zip(outline, outline[1:] + outline[:1]):
            if some and math.dist(a, b) > 1e-6:
                some, rest = panels.clip(some, lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]))
                outside += rest
        inside += some
    return inside, outside


def grown(outline, by):
    """The outline moved outwards."""
    out = []
    for i, p in enumerate(outline):
        a, b = outline[i - 1], outline[(i + 1) % len(outline)]
        d = unit((b[0] - a[0], b[1] - a[1]))
        out.append((p[0] + d[1] * by, p[1] - d[0] * by))
    return out


def roof_height(tris):
    """How high the skin is at a point."""
    flat = [[p for p, _, _ in t] for _, t in tris]

    def height(x, y):
        best = None
        for a, b, c in flat:
            d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(d) < 1e-9:
                continue
            u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d
            v = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d
            if u >= -1e-6 and v >= -1e-6 and u + v <= 1 + 1e-6:
                z = a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2])
                best = z if best is None else max(best, z)
        return best
    return height


def popup(looks, glass, skin, around):
    """Frame that stays, and the glass with its seal, hinges and latch that lifts. skin: the piece of roof it replaces; around: the roof."""
    height = roof_height(skin + around)
    loop = [p for i, p in enumerate(HOLE) if math.dist(p, HOLE[i - 1]) > 1e-3]
    ring = lambda by, up: [(x, y, height(x, y) + up) for x, y in grown(loop, by)]
    rings = [ring(1.7, -1.05), ring(0.2, -1.15), ring(0.0, -0.9), ring(0.0, 0.25), ring(0.35, 0.45), ring(1.3, 0.40), ring(1.9, 0.12), ring(1.95, -0.1)]
    frame = loft(looks.satin, [r[::-1] for r in rings])
    pane, _ = cut(skin, grown(loop, -0.75))
    lid = [(glass, [(panels.add(p, n, 0.62), n, (0, 0)) for p, n, _ in t]) for _, t in pane]
    lid += [(glass, [(panels.add(p, n, 0.30), tuple(-c for c in n), (0, 0)) for p, n, _ in reversed(t)]) for _, t in pane]
    seal = [ring(-1.4, 0.24), ring(-0.6, 0.16), ring(-0.35, 0.40), ring(-0.6, 0.66), ring(-1.5, 0.70)]
    lid += loft(looks.vinyl, seal)
    for s in (-1, 1):                                       # hinges
        z = height(s * 22, FRONT - 1)
        lid += case(looks.satin, (s * 22 - 2.6, FRONT - 4.0, z + 0.45), (s * 22 + 2.6, FRONT + 0.6, z + 1.15), 0.5, 0.25)
    z = height(0, REAR + 2)                                 # latch on the inside: a chrome stay with a black handle
    lid += case(looks.satin, (-3.4, REAR + 1.2, z - 0.7), (3.4, REAR + 4.6, z + 0.35), 0.8, 0.3)
    lid += case(looks.chrome, (-1.0, REAR + 1.5, z - 7.4), (1.0, REAR + 2.2, z - 0.4), 0.3, 0.1)
    lid += lathe(looks.satin, (-2.6, REAR + 1.9, z - 2.0), (1, 0, 0), [(0, 0), (0.9, 0), (0.9, 5.2), (0, 5.2)], 16)
    return frame, lid, (0, FRONT - 0.4, height(0, FRONT - 0.4) + 0.4)


def parts(kit, plug, around):
    """[(slot, key, title, value, [(mesh, group)], jbeam text)], meshes"""
    uid, looks = kit.uid, kit.looks
    skin = [t for t in plug if t[0] != looks.headliner]
    glass = kit.glow.plain("glass_roof", "fixtureglass_headlight_002", opacityFactor=0.62, diffuseColor=[0.035, 0.030, 0.026, 0.62], roughnessFactor=0.06)
    kit.glow.new[glass]["Stages"][0].pop("normalMap", None)
    frame, lid, pivot = popup(looks, glass, skin, around)
    f = kit.Frame(uid, "sunroof", kit.world(pivot), kit.world((1, 0, 0), True), kit.world((0, -1, 0), True))
    mesh = {f"{uid}_roof_plug": plug, f"{uid}_sunroof_frame": frame, f"{uid}_sunroof": f.local(lid, kit.world)}
    zero = {"x": 0, "y": 0, "z": 0}
    hold = {"weight": 0.3, "spring": 60000, "damp": 15, "deform": 4000, "strength": 9000}
    text = kit.structure(f.nodes(), hold) + kit.props([f.row("scharf_sw_sunroof", f"{uid}_sunroof", -LIFT, 0, 1)])
    text += kit.triggers([["scharf_sunroof", *f.nodes(), "sphere", 0.12, zero, zero, zero, zero, {"mesh": f"{uid}_sunroof"}]], [["scharf_sunroof", "action0", "scharf_sunroof"]])
    return [("scharf_roof", "standard", "Steel Roof", 0, [("roof_plug", "CarBody")], ""),
            ("scharf_roof", "popup", "Pop-Up Glass Sunroof", 540, [("sunroof_frame", "CarBody")], text)], mesh
