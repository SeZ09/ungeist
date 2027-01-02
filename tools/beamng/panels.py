"""Doors, bonnet and boot that open.

The export's body is one shell. Every panel gap in it is a narrow groove, so the
shell is cut along the bottom of the grooves. The panels get a thickness, the
openings get jambs, a B-pillar, a boot liner and a few engine bay parts, and
every panel hangs on two hinges with its own nodes.

Boxes and curves are in the body mesh's coordinates (centimetres, x right,
y forward, z up).
"""
import math

import seats
import solid
from vectors import cross, dot, unit

DOORS = ("fl", "fr", "rl", "rr")
NAMES = tuple(f"door_{d}" for d in DOORS) + ("bonnet", "boot")
GAP_FRONT, GAP_MIDDLE = 78.2, -32.2             # door gaps at the height of the side mouldings
BELT = 73.5
cowl = lambda x: 101.5 - 0.00277 * x * x        # rear edge of the bonnet
scuttle = lambda x: -186.5 + 0.00207 * x * x    # front edge of the boot lid
FRONT_EDGE = 60.2                               # the bonnet ends just above the headlamps
LAMP_TOP, PLATE_HALF = 59.5, 36.5               # the boot lid goes around the tail lamps

# Angle when open, and seconds to get there.
RECESS = ((-34.5, 41.5), (34.5, 58.0))               # number plate, inside its surround (x, z)
OPEN = {**{f"door_{d}": (62 if d[0] == "f" else 66, 0.9) for d in DOORS}, "bonnet": (52, 1.4), "boot": (70, 1.2), "tailgate": (76, 1.5)}


# ---------------------------------------------------------------- geometry

def clip(tris, f):
    """Cut triangles where f changes sign. Returns (f > 0, f < 0)."""
    sides = ([], [])
    for m, t in tris:
        v = [f(p) for p, _, _ in t]
        for s, sign in enumerate((1, -1)):
            poly = []
            for i in range(3):
                a, b, fa, fb = t[i], t[(i + 1) % 3], v[i] * sign, v[(i + 1) % 3] * sign
                if fa >= 0:
                    poly.append(a)
                if fa * fb < 0:
                    k = fa / (fa - fb)
                    poly.append(tuple(tuple(p + k * (q - p) for p, q in zip(x, y)) for x, y in zip(a, b)))
            sides[s].extend((m, [poly[0], poly[i], poly[i + 1]]) for i in range(1, len(poly) - 1)
                            if area(poly[0][0], poly[i][0], poly[i + 1][0]) > 1e-7)
    return sides


def area(a, b, c):
    n = cross(tuple(q - p for p, q in zip(a, b)), tuple(q - p for p, q in zip(a, c)))
    return math.sqrt(dot(n, n)) / 2


key = lambda p: tuple(round(c, 2) for c in p)


def border(tris):
    """Edges with a triangle on one side only, as {pair of keys: (point, point)}."""
    seen = {}
    for _, t in tris:
        pts = [p for p, _, _ in t]
        ks = [key(p) for p in pts]
        for i in range(3):
            a, b = ks[i], ks[(i + 1) % 3]
            if a != b:
                seen.setdefault(frozenset((a, b)), []).append((pts[i], pts[(i + 1) % 3]))
    return {k: e[0] for k, e in seen.items() if len(e) == 1}


def loops(edges):
    """Group border edges into connected loops."""
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            a = parent[a]
        return a
    for k in edges:
        a, b = tuple(k)
        parent[find(a)] = find(b)
    out = {}
    for k, e in edges.items():
        out.setdefault(find(next(iter(k))), {})[k] = e
    return list(out.values())


def chains(edges):
    """Edges in a row: a list of point lists."""
    edges = list(edges)
    near = {}
    for a, b in edges:
        for p, q in ((a, b), (b, a)):
            near.setdefault(key(p), []).append((key(q), q))
    where = {key(p): p for e in edges for p in e}
    out, seen = [], set()
    for start in sorted(near, key=lambda k: len(near[k]) == 2):          # open ends first
        if start in seen:
            continue
        line, at = [where[start]], start
        seen.add(start)
        while True:
            step = next(((k, q) for k, q in near[at] if k not in seen), None)
            if not step:
                break
            at = step[0]
            seen.add(at)
            line.append(step[1])
        if len(line) > 2:
            out.append(line)
    return out


def face(material, *pts):
    """A flat polygon."""
    n = cross(tuple(q - p for p, q in zip(pts[0], pts[1])), tuple(q - p for p, q in zip(pts[0], pts[2])))
    if dot(n, n) < 1e-10 and len(pts) > 3:
        n = cross(tuple(q - p for p, q in zip(pts[0], pts[2])), tuple(q - p for p, q in zip(pts[0], pts[3])))
    if dot(n, n) < 1e-10:
        return []
    n = unit(n)
    return [(material, [(p, n, (0, 0)) for p in (pts[0], pts[i], pts[i + 1])]) for i in range(1, len(pts) - 1)
            if area(pts[0], pts[i], pts[i + 1]) > 1e-6]


def rim(material, edges, start, end):
    """A band along edges, between two offsets given as functions of the point."""
    out = []
    for a, b in edges:
        out += face(material, start(a), start(b), end(b), end(a))
    return out


def soften(tris, degrees=38):
    """Shared normals where faces meet at a small angle, so that bent bands look round."""
    near, faces, limit = {}, [], math.cos(math.radians(degrees))
    for m, t in tris:
        n = cross(add(t[1][0], t[0][0], -1), add(t[2][0], t[0][0], -1))
        if dot(n, n) < 1e-14:
            continue
        faces.append((m, t, n, unit(n)))
        for p, _, _ in t:
            near.setdefault(key(p), []).append(faces[-1])
    out = []
    for m, t, _, u in faces:
        out.append((m, [(p, unit(tuple(map(sum, zip(*(f[2] for f in near[key(p)] if dot(f[3], u) > limit))))), uv) for p, _, uv in t]))
    return out


def fine(tris, size):
    """Halve triangles until no edge is longer than size."""
    out, todo = [], list(tris)
    while todo:
        m, t = todo.pop()
        length, i = max((math.dist(t[i][0], t[(i + 1) % 3][0]), i) for i in range(3))
        if length <= size:
            out.append((m, t))
            continue
        a, b, c = t[i], t[(i + 1) % 3], t[(i + 2) % 3]
        mid = tuple(tuple((p + q) / 2 for p, q in zip(x, y)) for x, y in zip(a, b))
        todo += [(m, [a, mid, c]), (m, [mid, b, c])]
    return out


def knit(tris, reach=0.05, cell=6.0):
    """Close hairline cracks: where a corner lies on another triangle's open edge, that edge gets the corner too."""
    spot = lambda v: tuple(round(c, 3) for c in v[0])
    for _ in range(4):
        open_ = {}
        for i, (_, t) in enumerate(tris):
            q = [spot(v) for v in t]
            for k in range(3):
                e = frozenset((q[k], q[(k + 1) % 3]))
                if len(e) == 2:
                    open_.setdefault(e, []).append((i, k))
        open_ = {e: w[0] for e, w in open_.items() if len(w) == 1}
        grid = {}
        for p in {p for e in open_ for p in e}:
            grid.setdefault(tuple(int(c // cell) for c in p), []).append(p)
        cuts = {}
        for e, (i, k) in open_.items():
            a, b = spot(tris[i][1][k]), spot(tris[i][1][(k + 1) % 3])
            d = tuple(q - p for p, q in zip(a, b))
            size = math.sqrt(dot(d, d))
            lo, hi = ([int((f(p, q) + g) // cell) for p, q in zip(a, b)] for f, g in ((min, -reach), (max, reach)))
            for x in range(lo[0], hi[0] + 1):
                for y in range(lo[1], hi[1] + 1):
                    for z in range(lo[2], hi[2] + 1):
                        for p in grid.get((x, y, z), ()):
                            s = dot(tuple(m - n for m, n in zip(p, a)), d) / size ** 2
                            if p not in e and 0.01 < s < 0.99 and math.dist(p, tuple(m + s * n for m, n in zip(a, d))) < min(reach, 0.1 * size, 0.5 * size * min(s, 1 - s)):
                                cuts.setdefault(i, {}).setdefault(k, []).append((s, p))
        if not cuts:
            break
        out = []
        for i, (m, t) in enumerate(tris):
            if i not in cuts:
                out.append((m, t))
                continue
            k, points = max(cuts[i].items(), key=lambda c: len(c[1]))       # one edge at a time, the others in the next round
            a, b, c = t[k], t[(k + 1) % 3], t[(k + 2) % 3]
            line = [a] + [(p, unit(tuple(m_ + s * (n_ - m_) for m_, n_ in zip(a[1], b[1]))), tuple(m_ + s * (n_ - m_) for m_, n_ in zip(a[2], b[2]))) for s, p in sorted(points)] + [b]
            out += [(m, [p, q, c]) for p, q in zip(line, line[1:]) if spot(p) != spot(q)]
        tris = out
    return tris


def box(material, lo, hi):
    x, y, z = zip(lo, hi)
    c = lambda i, j, k: (x[i], y[j], z[k])
    return sum((face(material, *q) for q in (
        (c(0, 0, 0), c(1, 0, 0), c(1, 0, 1), c(0, 0, 1)), (c(1, 1, 0), c(0, 1, 0), c(0, 1, 1), c(1, 1, 1)),
        (c(0, 1, 0), c(0, 0, 0), c(0, 0, 1), c(0, 1, 1)), (c(1, 0, 0), c(1, 1, 0), c(1, 1, 1), c(1, 0, 1)),
        (c(0, 0, 1), c(1, 0, 1), c(1, 1, 1), c(0, 1, 1)), (c(0, 1, 0), c(1, 1, 0), c(1, 0, 0), c(0, 0, 0)))), [])


def add(p, d, s=1.0):
    return tuple(a + s * b for a, b in zip(p, d))


def inward(name):
    """The way into the car behind a panel's skin."""
    if name.startswith("door"):
        side = 1 if name[-1] == "l" else -1
        return lambda p: (side, 0, 0)
    if name == "bonnet":
        return lambda p: unit((0, -max(0, p[1] - 203) / 8, -1))
    return lambda p: unit((0, min(1, max(0, (82 - p[2]) / 5)), -min(1, max(0, (p[2] - 74) / 5)))) if p[1] < -228 else (0, 0, -1)


def thicken(skin, way, depth, material, upper=None, foot=None):
    """An inner skin, and bands around every edge. Around a window the band is the rubber that holds the glass."""
    out = []
    for _, t in skin:
        mid = sum(p[2] for p, _, _ in t) / 3
        m = upper if upper and mid > BELT else material
        out.append((m, [(add(p, way(p), depth), tuple(-c for c in n), (0, 0)) for p, n, _ in reversed(t)]))
    if foot:                                                # black below a door's card, where paint would show past the sill
        above, below = clip(out, lambda p: p[2] - 23)
        out = above + [(foot, t) for _, t in below]
    edges = border(skin)
    window = {k for loop in loops(edges) if min(p[2] for e in loop.values() for p in e) > 60 for k in loop} if upper else set()
    for m, wanted in ((material, lambda k: k not in window), (upper, lambda k: k in window)):
        out += soften(rim(m, [e for k, e in edges.items() if wanted(k)], lambda p: p, lambda p: add(p, way(p), depth)))
    return out


# ---------------------------------------------------------------- cutting

def around(tris, lo, hi):
    """What lies outside a rectangle seen from behind (x, z)."""
    out = []
    for f in (lambda p: p[0] - lo[0], lambda p: hi[0] - p[0], lambda p: p[2] - lo[1], lambda p: hi[1] - p[2]):
        tris, rest = clip(tris, f)
        out += rest
    return out


def grooves(body, rows):
    """Split the painted shell along the bottoms of the panel gaps."""
    pts = {r: [tuple(round(c, 2) for c in body.pos[v]) for v in body.corners[r]] for r in rows}
    normal, centre, edges = {}, {}, {}
    for r, t in pts.items():
        n = cross(add(t[1], t[0], -1), add(t[2], t[0], -1))
        normal[r] = unit(n) if dot(n, n) > 1e-12 else (0, 0, 0)
        centre[r] = tuple(sum(c) / 3 for c in zip(*t))
        for i in range(3):
            edges.setdefault(frozenset((t[i], t[(i + 1) % 3])), []).append(r)
    parent = {r: r for r in rows}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for e, rs in edges.items():
        if len(e) < 2:
            continue
        if len(rs) == 2:
            a, b = rs
            angle = math.degrees(math.acos(max(-1, min(1, dot(normal[a], normal[b])))))
            if angle > 150 or angle > 80 and dot(normal[a], add(centre[b], centre[a], -1)) > 0:
                continue
        for r in rs[1:]:
            parent[find(rs[0])] = find(r)
    out = {}
    for r in rows:
        out.setdefault(find(r), []).append(r)
    return [p for p in out.values() if len(p) > 250]


def fitted(card, skin):
    """Door cards are drawn past the doors' edges; trim them to the door."""
    edges = [e for loop in loops(border(skin)) if min(p[2] for e in loop.values() for p in e) < 60 for e in loop.values()]

    known = {}

    def f(p):
        """Distance to the door's outline seen from the side, positive inside, less a small margin."""
        k = (round(p[1], 3), round(p[2], 3))
        if k not in known:
            y, z = k
            near, inside = 1e9, False
            for (_, y0, z0), (_, y1, z1) in edges:
                if (z0 <= z) != (z1 <= z) and y < y0 + (y1 - y0) * (z - z0) / (z1 - z0):
                    inside = not inside
                dy, dz = y1 - y0, z1 - z0
                t = min(1, max(0, ((y - y0) * dy + (z - z0) * dz) / ((dy * dy + dz * dz) or 1)))
                near = min(near, math.hypot(y0 + t * dy - y, z0 + t * dz - z))
            known[k] = (near if inside else -near) - 0.8
        return known[k]
    whole = border(card)
    card, _ = clip(fine(card, 5), f)
    cuts = [e for k, e in border(card).items() if k not in whole and all(abs(f(p)) < 0.15 for p in e)]
    out = lambda p: (math.copysign(83.6 - 0.3 * max(0, p[2] - 66), p[0]), p[1], p[2])      # stays behind the skin at the shoulder
    suede = next(m for m, _ in card if "suede" in m)
    return card + rim(suede, cuts, lambda p: p, out)


# The map pockets in the door cards were deeper than the doors: a new back leaves room for the lowered glass.
# (y, z) of the pocket at that depth.
POCKET = {"f": ((-12.7, 63.1), (42.3, 69.9)), "r": ((-111.9, -36.6), (46.3, 74.1))}
BACK, NEW_BACK = 82.9, 78.6


def pocket_back(card, axle):
    """The old back of the pocket, brought forward and stretched to the pocket's sides."""
    old = [(m, t) for m, t in card if "alcantara" in m and all(abs(p[0]) > 82.5 and p[2] > 40.5 for p, _, _ in t)]
    if not old:
        raise SystemExit("patch failed: door pocket")
    lo, hi = ([f(p[k] for _, t in old for p, _, _ in t) for k in (1, 2)] for f in (min, max))
    fit = lambda v, k: POCKET[axle][k][0] + (v - lo[k]) / (hi[k] - lo[k]) * (POCKET[axle][k][1] - POCKET[axle][k][0])
    return [(m, [((math.copysign(NEW_BACK, p[0]), fit(p[1], 0), fit(p[2], 1)), n, uv) for p, n, uv in t]) for m, t in old]


def capped(tris, y, ahead):
    """A moulding cut at a door gap: 3 mm shorter, its hollow end closed. ahead: which side of the gap it lies on."""
    s = 1 if ahead else -1
    where = y if callable(y) else lambda z: y
    tris, _ = clip(tris, lambda p: s * (p[1] - where(p[2])) - 0.3)
    ends = [e for e in border(tris).values() if all(abs(p[1] - where(p[2]) - s * 0.3) < 0.02 for p in e)]
    if not ends:
        return tris
    c = tuple(sum(p[k] for e in ends for p in e) / 2 / len(ends) for k in range(3))
    dark = max((m for m, _ in tris), key=lambda m: "black" in m or "vinyl" in m)
    for a, b in ends:
        f = face(dark, a, b, c)
        out = [(m, t if n[1] * s < 0 else [(p, (0, -s, 0), uv) for p, _, uv in reversed(t)]) for m, t in f for n in (t[0][1],)]
        tris = tris + out
    return tris


LIP = 0.28                                          # this much of a panel gap's walls is paint; below it is dark


def shade(tris, deep, dark, floor):
    """Panel gaps read as dark lines: the lower part of the grooves' walls gets a dark material.
    deep: gap bottoms -> way in. floor: the edges along the bottoms."""
    out, count, seen = [], 0, {}

    def under(p):
        """The nearest point on a gap's bottom; its corners can be far apart."""
        if p not in seen:
            best = (1e9, p)
            for a, d, l in floor:
                if abs(a[1] - p[1]) > 60:
                    continue
                t = min(1, max(0, sum((x - y) * e for x, y, e in zip(p, a, d)) / l))
                q = (a[0] + t * d[0], a[1] + t * d[1], a[2] + t * d[2])
                best = min(best, (math.dist(p, q), q))
            seen[p] = best[1]
        return seen[p]
    for m, t in tris:
        foot = [p for p, _, _ in t if key(p) in deep]
        if "m_carpaint" in m and 0 < len(foot) < 3:
            way = deep[key(foot[0])]
            rise = [0 if key(p) in deep else -dot(add(p, under(p), -1), way) for p, _, _ in t]
            if max(rise) > LIP and all(r == 0 or r > LIP for r in rise) and abs(dot(t[0][1], way)) < 0.8:
                level = {p: LIP if r else LIP - 1.63 for (p, _, _), r in zip(t, rise)}      # the grooves are 16 mm deep all over
                lit, low = clip([(m, t)], level.get)
                out += lit + [(dark, x) for _, x in low]
                count += 1
                continue
        out.append((m, t))
    return out, count


def cut(body, paint, black, looks):
    """Returns the panels' meshes, the additions to the fixed body and the side mouldings per host."""
    import doors                                            # both build on this module
    import trunk
    span = lambda rows, k: [f(body.pos[v][k] for r in rows for v in body.corners[r]) for f in (min, max)]
    shell = max(body.pieces, key=len)
    skins = {}
    for part in grooves(body, [r for r in shell if "m_carpaint" in body.rows[r][1]]):
        (x0, x1), (y0, y1) = span(part, 0), span(part, 1)
        if abs(x0 + x1) < 5 and y1 < -100:
            skins["boot"] = part
        elif abs(x0 + x1) < 5 and y0 > 0:
            skins["bonnet"] = part
        elif min(abs(x0), abs(x1)) > 55 and (y0 > -45 or y1 < -25) and y1 < 90:
            skins["door_" + ("f" if y0 > -45 else "r") + ("l" if x0 < 0 else "r")] = part
    if set(skins) != set(NAMES):
        raise SystemExit(f"patch failed: panels found {sorted(skins)}")
    skins = {n: body.take(r) for n, r in skins.items()}
    uncut = dict(skins)
    fixed, mesh = [], {}

    skins["bonnet"], rest = clip(skins["bonnet"], lambda p: p[1] - cowl(p[0]))
    fixed += rest
    skins["bonnet"], _ = clip(skins["bonnet"], lambda p: p[2] - FRONT_EDGE)     # what hung below it was the ragged edge of the lamps' cut-out
    skins["boot"], rest = clip(skins["boot"], lambda p: scuttle(p[0]) - p[1])
    fixed += rest
    upper, lower = clip(skins["boot"], lambda p: p[2] - LAMP_TOP)
    lower, rest = clip(lower, lambda p: PLATE_HALF - abs(p[0]))
    skins["boot"] = upper + lower
    fixed += rest

    # What belongs to each panel: glass, seals, trim, handles, badges.
    glazing = [p for m in ("cp_windows", "mp_plastic_inst") for p in body._join([r for r in shell if m in body.rows[r][1]], 2)]
    for d in DOORS:
        n, side = f"door_{d}", -1 if d[1] == "l" else 1
        mine = lambda y0, y1: (y0 + y1) / 2 > -37 if d[0] == "f" else (y0 + y1) / 2 < -37
        rows, card, levers = [], [], []
        for p in glazing:
            (x0, x1), (y0, y1), (z0, _) = (span(p, k) for k in range(3))
            if min(x0 * side, x1 * side) > 58 and z0 > 70 and mine(y0, y1):
                if "mp_plastic_inst" in body.rows[p[0]][1]:
                    body.gone.update(p)                     # the exported rubber lies in the same plane as the new one
                else:
                    rows += p
        for p in body.pieces:
            if p is shell or p[0] in body.gone:
                continue
            (x0, x1), (y0, y1), (z0, z1) = (span(p, k) for k in range(3))
            if min(x0 * side, x1 * side) > 73.8 and y0 > -131 and y1 < 85 and z0 > 13 and z1 < 85 and mine(y0, y1):
                if min(x0 * side, x1 * side) > 80 and max(x0 * side, x1 * side) < 83.3 and z0 > 41 and z1 < 75:
                    levers.append(p)
                elif len(p) > 900 and y1 - y0 > 80:
                    card += p
                else:
                    rows += p
        inside = [r for p in levers for r in p]             # the lever sits on the pocket's back
        pocket = [(m, [((p[0] - side * (BACK - NEW_BACK), *p[1:]), nn, uv) for p, nn, uv in t]) for m, t in body.take(inside)]
        card = body.take(card)
        pocket += pocket_back(card, d[0])
        mesh[n] = skins[n] + thicken(skins[n], inward(n), 4.5, paint, black, looks.vinyl) + body.take(rows) + pocket + fitted(card, skins[n])
    mesh["bonnet"] = skins["bonnet"] + thicken(skins["bonnet"], inward("bonnet"), 1.8, paint) + body.part((-45, 100, 69), (45, 212, 80))
    lid = [p for p in body.pieces if p[0] not in body.gone and body.inside(p, (-62, -243, 39.5), (62, -228.9, 76))
           and (span(p, 2)[0] > LAMP_TOP or max(map(abs, span(p, 0))) < PLATE_HALF)]
    # The export's paint has a mask that opens the recess of the number plate; the lining has none and would cover the plate.
    lining = thicken(skins["boot"], inward("boot"), 1.8, paint)
    tail, rest = clip(lining, lambda p: -228 - p[1])
    # The shut line's ledges run through the number plate's opening. The export's mask hides them, but they glint at the edge.
    def ledge(points):
        return max(q[1] for q in points) < -239.5 and 48 < min(q[2] for q in points) and max(q[2] for q in points) < 49.2
    plate = [t for t in skins["boot"] if ledge([q for q, _, _ in t[1]])]
    whole = [t for t in skins["boot"] if t not in plate]
    plate += body.take([r for r in shell if r not in body.gone and "_m_carpaint" in body.rows[r][1] and ledge([body.pos[v] for v in body.corners[r]])])
    _, plate = clip(plate, lambda p: 34 - abs(p[0]))
    mesh["boot"] = whole + plate + rest + around(tail, *RECESS) + body.take([r for p in lid for r in p])

    # Side mouldings and the chrome line are single pieces over both doors.
    side = {}
    for s, x0, x1 in (("l", -88.2, -82.8), ("r", 82.8, 88.2)):
        def sections(tris):
            ahead, rest = clip(tris, lambda p: p[1] - GAP_FRONT)
            front, rear = clip(rest, lambda p: p[1] - GAP_MIDDLE)
            return capped(ahead, GAP_FRONT, True), capped(capped(front, GAP_FRONT, False), GAP_MIDDLE, True), capped(rear, GAP_MIDDLE, False)
        def tail(tris, z):
            """What reaches past the rear door's sloping edge stays on the body."""
            (_, y0, _), (_, y1, _) = (doors.edge(skins[f"door_r{s}"], h, False) for h in (z - 2.5, z + 2.5))
            y = lambda h: y0 + (y1 - y0) * (h - z + 2.5) / 5
            return capped(tris, y, True), capped(tris, y, False)
        body.part((x0, -107, 36), (x1, 117, 39))            # the chrome line: gone, and so is its slot in the paint, see cutouts.py
        ahead, front, rear = sections(body.part((x0, -107, 30), (x1, 117, 35.5)))
        rear, rest = tail(rear, 33)
        fixed += rest
        side |= {f"side_{s}": ahead, f"side_f{s}": front, f"side_r{s}": rear}

    fixed += jambs(skins, paint, black, looks)
    fixed += engine_bay(skins["bonnet"], paint, black)
    fixed += trunk.build(body, skins["boot"], paint, looks, scuttle) + doors.on_body(looks, skins, paint)
    mesh["boot"] += trunk.lid(skins["boot"], looks)
    mat, _ = clip(skins["bonnet"], lambda p: min(52 - abs(p[0]), p[1] - 113, 192 - p[1]))
    mat = [(looks.quilt, [(add(p, (0, 0, -3.0)), (0, 0, -1), (0, 0)) for p, _, _ in reversed(t)]) for _, t in mat]
    c = (0, 152)                                            # its edge is pressed flat against the bonnet
    turn = lambda p: (p[0] + 0.02 * (p[0] - c[0]), p[1] + 0.025 * (p[1] - c[1]), p[2] + 1.4)
    band = rim(looks.quilt, border(mat).values(), lambda p: p, turn)
    import ribs
    mesh["bonnet"] += ribs.bonnet(skins["bonnet"], paint, black)
    mesh["bonnet"] += mat + band + [(m, [(p, tuple(-k for k in n), uv) for p, n, uv in reversed(t)]) for m, t in band]
    deep, floor = {}, []
    for n, skin in uncut.items():
        way = inward(n)
        for loop in loops(border(skin)):
            if n in ("bonnet", "boot") or min(p[2] for e in loop.values() for p in e) < 60:
                deep |= {key(p): way(p) for e in loop.values() for p in e}
                for a, b in loop.values():
                    d = add(b, a, -1)
                    floor.append((a, d, max(1e-9, dot(d, d))))
    count = 0
    for n in mesh:
        mesh[n], c = shade(mesh[n], deep, looks.gap, floor)
        count += c
    walls = [r for r in shell if r not in body.gone and r not in body.tags and "m_carpaint" in body.rows[r][1]
             and any(key(body.pos[v]) in deep for v in body.corners[r])]
    lined = []
    for r in walls:
        new, c = shade(body.copy([r]), deep, looks.gap, floor)
        if c:
            body.gone.add(r)
            lined += new
            count += c
    if count < 400 or not lined:
        raise SystemExit(f"patch failed: panel gaps {count} {len(lined)}")
    fixed, c = shade(fixed, deep, looks.gap, floor)
    return mesh, fixed + lined, side, skins


def jambs(skins, paint, black, looks):
    out = []
    for s in "lr":
        way = inward(f"door_f{s}")
        outer = {}
        for d in "fr":
            # The window is the loop that stays above the belt line.
            outer[d] = {k: e for loop in loops(border(skins[f"door_{d}{s}"]))
                        if min(p[2] for e in loop.values() for p in e) < 60 for k, e in loop.items()}
        shared = set(outer["f"]) & set(outer["r"])
        edges = [e for d in "fr" for k, e in outer[d].items() if k not in shared]
        depth = lambda p: 5 if p[2] > BELT + 3 else 15 if p[2] < 24 else 9
        out += soften(rim(paint, edges, lambda p: p, lambda p: add(p, way(p), depth(p))))
        out += rim(black, edges, lambda p: add(p, way(p), depth(p)), lambda p: add(p, way(p), depth(p) + 1.2))
        for line in chains(edges):                          # the rubber the doors close on
            line = [q for i, q in enumerate(line) if not i or math.dist(q, line[i - 1]) > 0.8]
            out += solid.hose(black, [add(p, way(p), depth(p) + 0.4) for p in line], 0.75, 8, 1)
        rear = [e for k, e in outer["r"].items() if k not in shared]
        side = {}
        for p in (q for e in rear for q in e):              # the opening's edge beside the rear seat, from the wheel arch up
            if p[1] < -92 and 17 < p[2] < BELT + 22:
                side[round(p[2], 1)] = add(add(p, way(p), depth(p) + 0.9), (0, -0.6, 0))
        line = [side[z] for z in sorted(side)]
        line = [p for i, p in enumerate(line) if not i or p[2] - line[i - 1][2] > 0.8]
        out += seats.quarter(looks, line, 1 if line[0][0] > 0 else -1)
        # B-pillar, behind the gap between the doors.
        line = sorted({key(p) for k in shared for p in outer["f"][k]}, key=lambda p: p[2])
        line = [p for i, p in enumerate(line) if not i or p[2] - line[i - 1][2] > 0.5]
        if len(line) < 5 or line[-1][2] - line[0][2] < 90:
            raise SystemExit("patch failed: the doors do not meet")
        def ring(p):                                        # beside the windows it stands behind the doors' lining
            a, b = (5.2, 9.6) if p[2] > BELT else (4.8, 8.6)
            return [add(p, (way(p)[0] * i, y, 0)) for i, y in ((a, 5), (a, -5), (b, -5), (b, 5))]
        s = 1 if line[0][0] > 0 else -1
        out += seats.belt(looks, [tuple(c + (e - c) / 2 for c, e in zip(ring(p)[2], ring(p)[3])) for p in line], s, looks.belts)
        for a, b in zip(line, line[1:]):
            ra, rb = ring(a), ring(b)
            for i in range(4):
                j = (i + 1) % 4
                out += face(paint if i == 0 else black, ra[i], ra[j], rb[j], rb[i])
    return out


def engine_bay(skin, paint, black):
    edges = border(skin).values()
    front = [e for e in edges if all(p[2] < FRONT_EDGE + 0.05 for p in e)]
    rear = [e for e in edges if all(abs(p[1] - cowl(p[0])) < 0.3 for p in e)]
    sides = [e for e in edges if e not in front and e not in rear]
    down = lambda p: add(p, (0, 0, -4))
    ledge = lambda p: (math.copysign(57, p[0]), p[1], min(59.6, p[2] - 4))
    out = rim(paint, sides, lambda p: p, down) + rim(paint, sides, down, ledge)
    ahead = lambda z: lambda p: (p[0], 102, min(p[2] - 0.8 - 0.27 * max(0, 102 - p[1]), z))     # below the bonnet, clear of the dashboard
    out += rim(black, rear, lambda p: p, ahead(99)) + rim(black, rear, ahead(99), ahead(54))
    lock = lambda z: lambda p: (p[0], 186, z)
    out += rim(paint, front, lambda p: p, lock(FRONT_EDGE)) + rim(paint, front, lock(FRONT_EDGE), lock(55))
    out += box(black, (-57, 93, 42), (64, 96, 50))                      # hides the dashboard's lower edge in the firewall
    return out
