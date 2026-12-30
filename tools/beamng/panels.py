"""Doors, bonnet and boot that open.

The export's body is one shell. Every panel gap in it is a narrow groove, so the
shell is cut along the bottom of the grooves. The panels get a thickness, the
openings get jambs, a B-pillar, a boot liner and a few engine bay parts, and
every panel hangs on two hinges with its own nodes.

Boxes and curves are in the body mesh's coordinates (centimetres, x right,
y forward, z up).
"""
import math
import re

import solid
from vectors import cross, dot, turned, unit

DOORS = ("fl", "fr", "rl", "rr")
NAMES = tuple(f"door_{d}" for d in DOORS) + ("bonnet", "boot")
GAP_FRONT, GAP_MIDDLE = 78.2, -32.2             # door gaps at the height of the side mouldings
BELT = 73.5
cowl = lambda x: 101.5 - 0.00277 * x * x        # rear edge of the bonnet
scuttle = lambda x: -186.5 + 0.00207 * x * x    # front edge of the boot lid
FRONT_EDGE = 60.2                               # the bonnet ends just above the headlamps
LAMP_TOP, PLATE_HALF = 59.5, 36.5               # the boot lid goes around the tail lamps
SHELF_CUT = -122

# Angle when open, and seconds to get there.
RECESS = ((-34.5, 41.5), (34.5, 58.0))               # number plate, inside its surround (x, z)
OPEN = {**{f"door_{d}": (62 if d[0] == "f" else 66, 0.9) for d in DOORS}, "bonnet": (52, 1.4), "boot": (70, 1.2)}
MASS = {**{f"door_{d}": 8.4 for d in DOORS}, "bonnet": 8.0, "boot": 7.0}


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


def thicken(skin, way, depth, material, upper=None):
    """An inner skin, and bands around every edge. Around a window the band is the rubber that holds the glass."""
    out = []
    for _, t in skin:
        mid = sum(p[2] for p, _, _ in t) / 3
        m = upper if upper and mid > BELT else material
        out.append((m, [(add(p, way(p), depth), tuple(-c for c in n), (0, 0)) for p, n, _ in reversed(t)]))
    edges = border(skin)
    window = {k for loop in loops(edges) if min(p[2] for e in loop.values() for p in e) > 60 for k in loop} if upper else set()
    for m, wanted in ((material, lambda k: k not in window), (upper, lambda k: k in window)):
        out += rim(m, [e for k, e in edges.items() if wanted(k)], lambda p: p, lambda p: add(p, way(p), depth))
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


def cut(body, paint, black, looks):
    """Returns the panels' meshes, the additions to the fixed body and the side mouldings per host."""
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
    fixed, mesh = [], {}

    skins["bonnet"], rest = clip(skins["bonnet"], lambda p: p[1] - cowl(p[0]))
    fixed += rest
    skins["bonnet"], rest = clip(skins["bonnet"], lambda p: p[2] - FRONT_EDGE)
    fixed += rest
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
        mesh[n] = skins[n] + thicken(skins[n], inward(n), 4.5, paint, black) + body.take(rows) + pocket + fitted(card, skins[n])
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
            return ahead, *clip(rest, lambda p: p[1] - GAP_MIDDLE)
        ahead, front, rear = sections(body.part((x0, -107, 36), (x1, 117, 39)))
        fixed += ahead
        mesh[f"door_f{s}"] += front
        mesh[f"door_r{s}"] += rear
        ahead, front, rear = sections(body.part((x0, -107, 30), (x1, 117, 35.5)))
        side |= {f"side_{s}": ahead, f"side_f{s}": front, f"side_r{s}": rear}

    fixed += jambs(skins, paint, black)
    fixed += engine_bay(skins["bonnet"], paint, black)
    fixed += boot(body, skins["boot"], paint, looks.carpet)
    mat, _ = clip(skins["bonnet"], lambda p: min(52 - abs(p[0]), p[1] - 113, 192 - p[1]))
    mesh["bonnet"] += [(looks.quilt, [(add(p, (0, 0, -2.6)), (0, 0, -1), (0, 0)) for p, _, _ in reversed(t)]) for _, t in mat]
    return mesh, fixed, side, skins


def jambs(skins, paint, black):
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
        out += rim(paint, edges, lambda p: p, lambda p: add(p, way(p), depth(p)))
        out += rim(black, edges, lambda p: add(p, way(p), depth(p)), lambda p: add(p, way(p), depth(p) + 1.2))
        for line in chains(edges):                          # the rubber the doors close on
            line = [q for i, q in enumerate(line) if not i or math.dist(q, line[i - 1]) > 0.8]
            out += solid.hose(black, [add(p, way(p), depth(p) + 0.4) for p in line], 0.75, 8, 1)
        # B-pillar, behind the gap between the doors.
        line = sorted({key(p) for k in shared for p in outer["f"][k]}, key=lambda p: p[2])
        line = [p for i, p in enumerate(line) if not i or p[2] - line[i - 1][2] > 0.5]
        if len(line) < 5 or line[-1][2] - line[0][2] < 90:
            raise SystemExit("patch failed: the doors do not meet")
        def ring(p):                                        # beside the windows it stands behind the doors' lining
            a, b = (5.2, 9.6) if p[2] > BELT else (2, 8)
            return [add(p, (way(p)[0] * i, y, 0)) for i, y in ((a, 5), (a, -5), (b, -5), (b, 5))]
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


def boot(body, skin, paint, carpet):
    edges = border(skin).values()
    top = [e for e in edges if min(p[2] for p in e) > 74]
    back = [e for e in edges if e not in top]
    out = rim(paint, top, lambda p: p, lambda p: add(p, (0, 0, -4)))
    behind = lambda p: (p[0], max(p[1], -239.2), p[2]) if abs(p[0]) < 34 else p      # behind the number plate
    out += rim(paint, back, behind, lambda p: (p[0], -225, p[2]))
    # The export's liner fills the boot; keep its front edge and put a flat parcel shelf behind it.
    rows = [r for p in body.pieces if len(p) < 400 and body.inside(p, (-72, -214, 51), (72, -110, 77)) for r in p
            if "mi_plastic_matte" in body.rows[r][1]]
    shelf, _ = clip(body.take(rows), lambda p: p[1] - SHELF_CUT)
    if not shelf:
        raise SystemExit("patch failed: no parcel shelf")
    out += shelf
    for i in range(10):
        x0, x1 = -71 + 14.2 * i, -56.8 + 14.2 * i
        out += face(shelf[0][0], (x0, SHELF_CUT, 75.6), (x1, SHELF_CUT, 75.6), (x1, scuttle(x1) + 0.4, 79), (x0, scuttle(x0) + 0.4, 79))
    F, W, S, N, D, R, T = 40, 40, 69, -146, -178, -225, 62       # floor, wheel arches, sides, front, step, rear, arch top
    quad = lambda *p: face(carpet, *p)
    out += quad((-W, N, F), (W, N, F), (W, D, F), (-W, D, F)) + quad((-S, D, F), (S, D, F), (S, R, F), (-S, R, F))
    out += quad((-S, N, F), (S, N, F), (S, N, 74), (-S, N, 74))
    for s in (-1, 1):
        out += quad((s * W, N, F), (s * W, D, F), (s * W, D, T), (s * W, N, T)) + quad((s * W, N, T), (s * S, N, T), (s * S, D, T), (s * W, D, T))
        out += quad((s * W, D, F), (s * S, D, F), (s * S, D, T), (s * W, D, T))
        out += quad((s * S, N, T), (s * S, D, T), (s * S, D, 77), (s * S, N, 74)) + quad((s * S, D, F), (s * S, R, F), (s * S, R, 72), (s * S, D, 77))
        out += quad((s * PLATE_HALF, R, F), (s * S, R, F), (s * S, R, LAMP_TOP), (s * PLATE_HALF, R, LAMP_TOP))
    low = min(p[2] for e in back for p in e)
    return out + quad((-PLATE_HALF, R, F), (PLATE_HALF, R, F), (PLATE_HALF, R, low), (-PLATE_HALF, R, low))


# ---------------------------------------------------------------- physics

# Nodes in mesh coordinates; x is for the left side of the doors. "skin" snaps to the panel.
# hinges: two points on the axis. latch: nodes the actuators hold. handle: what is clicked.
def layout(name):
    if name.startswith("door"):
        s = -1 if name[-1] == "l" else 1
        front = name[5] == "f"
        yz = {"a": (75, 16), "b": (-31, 16), "c": (75, 66), "h": (-19.3, 61.1), "e": (-37, 112), "f": (24, 110)} if front else \
             {"a": (-37, 16), "b": (-95, 16), "c": (-36, 66), "h": (-115.5, 62.5), "e": (-98, 112), "f": (-43, 112)}
        skin = {k: (s * 86, *v) for k, v in yz.items()}
        inner = {k + "i": (k, (-9 * s, 0, 0)) for k in "abch"}
        y = 77 if front else -34.5
        return skin, inner, ((s * 83, y, 26), (s * 83, y, 60)), "hb", "h"
    if name == "bonnet":
        skin = {"a": (-72, 92, 74), "b": (72, 92, 74), "c": (-71, 198, 62), "d": (71, 198, 62), "h": (0, 208, 73), "m": (0, 150, 73), "r": (0, 104, 77)}
        return skin, {"ci": ("c", (18, -10, -24)), "di": ("d", (-18, -10, -24)),
                      "hi": ("h", (0, -10, -28)), "mi": ("m", (0, 0, -28))}, ((-62, 86, 72), (62, 86, 72)), "cd", "h"
    skin = {"a": (-62, -184, 83), "b": (62, -184, 83), "c": (-60, -234, 79), "d": (60, -234, 79), "e": (-33, -240, 51), "f": (33, -240, 51), "h": (0, -240.5, 61)}
    return skin, {"ai": ("a", (15, -12, -9)), "bi": ("b", (-15, -12, -9))}, ((-52, -184, 81), (52, -184, 81)), "ef", "h"


class Hinged:
    def __init__(self, name, mesh, world):
        self.name, self.group = name, f"scharf_{name}"
        skin, inner, hinges, latch, handle = layout(name)
        verts = {p for _, t in mesh for p, _, _ in t}
        at = {k: min(verts, key=lambda v: math.dist(v, p)) for k, p in skin.items()}
        far = 0 if name.startswith("door") else max(math.dist(at[k], skin[k]) for k in at)
        if far > 8:
            raise SystemExit(f"patch failed: {name} has another shape")
        if name.startswith("door"):
            at["h"] = skin["h"]
        at |= {k: add(at[b], d) for k, (b, d) in inner.items()}
        self.nodes = {f"{self.group}_{k}": world(p) for k, p in at.items()}
        self.hinges = [f"{self.group}_x", f"{self.group}_y"]
        self.nodes |= dict(zip(self.hinges, map(world, hinges)))
        self.latch = [f"{self.group}_{k}" for k in latch]
        self.handle = f"{self.group}_{handle}"
        self.o = self.nodes[self.hinges[0]]
        axis = unit(add(self.nodes[self.hinges[1]], self.o, -1))
        # Positive angles open: the handle has to move outwards or up.
        out = {"bonnet": (0, 0, 1), "boot": (0, 0, 1)}.get(name, (1 if name[-1] == "l" else -1, 0, 0))
        p = self.nodes[self.latch[0]]
        self.axis = axis if dot(add(self.at(p, axis, 5), p, -1), out) > 0 else tuple(-c for c in axis)
        self.angle, self.time = OPEN[name]

    def at(self, p, axis, degrees):
        return add(self.o, turned(add(p, self.o, -1), axis, degrees))

    def length(self, node, anchor, degrees):
        return math.dist(self.at(self.nodes[node], self.axis, degrees), anchor)

    def curve(self, node, anchor):
        """length² = a + b cos + c sin"""
        l0, l1, l2 = (self.length(node, anchor, d) ** 2 for d in (0, 90, 180))
        a = (l0 + l2) / 2
        return a, l0 - a, l1 - a

    def actuators(self, shell):
        """Three body nodes for every latch node: far enough apart in direction, and never too close on the way."""
        out = []
        steps = [self.angle * i / 12 for i in range(13)]
        for n in self.latch:
            p, able = self.nodes[n], {}
            for s, q in shell.items():
                if self.name == "bonnet" and s.startswith("body"):
                    continue                            # the soft nose; hold on to the frame
                lengths = [self.length(n, q, d) for d in steps]
                if min(lengths) > 0.22 and lengths[0] < 1.1 and max(lengths) / lengths[0] < 3.5:
                    able[s] = (unit(add(q, p, -1)), lengths)
            # The first one pushes the panel open most directly and gets longer all the way.
            pull = {s: (l[1] - l[0]) for s, (_, l) in able.items() if all(b > a for a, b in zip(l, l[1:]))}
            chosen = [max(pull, key=pull.get)]
            while len(chosen) < 3:
                chosen.append(min((s for s in able if s not in chosen),
                                  key=lambda s: sum(dot(able[s][0], able[c][0]) ** 2 for c in chosen)))
            out += [(n, s, able[s][1], s == chosen[0]) for s in chosen]
        return out


def structure(uid, main, meshes, world, insert, anchors, body_nodes, struts):
    """Nodes, beams, hinges and actuators. Returns the new main file, the panels and the Lua table."""
    shell = body_nodes(main)
    panels = {n: Hinged(n, meshes[n], world) for n in NAMES}
    nodes, beams, hydros, table = [], [], [], []
    for n, h in panels.items():
        g = h.group
        weight = MASS[n] / len(h.nodes)
        # The bonnet's brace reaches down into the engine bay and must not touch anything.
        hidden = lambda k: '"collision":false' if n == "bonnet" and k.endswith("i") else ""
        nodes += [f'\t\t\t{{"group":"{g}"}}, {{"nodeWeight":{weight:.4f}}},']
        nodes += [f'\t\t\t["{k}", {", ".join(f"{c:.6f}" for c in p)}, {{ {hidden(k)} }}],' for k, p in h.nodes.items()]
        names = list(h.nodes)
        beams += ['\t\t\t{"beamStrength":"FLT_MAX"}, {"beamDeform":6000}, {"breakGroup":""}, {"breakGroupType":0}, {"beamSpring":90000,"beamDamp":45},']
        beams += [f'\t\t\t["{a}", "{b}", {{  }}],' for i, a in enumerate(names) for b in names[i + 1:]]
        for x in h.hinges:
            beams += [f'\t\t\t{{"beamStrength":26000}}, {{"beamDeform":9000}}, {{"breakGroup":"{x}"}}, {{"beamSpring":160000,"beamDamp":60}},']
            beams += [f'\t\t\t["{x}", "{s}", {{  }}],' for s in anchors(h.nodes[x], shell)]
        rows = []
        for i, (node, s, lengths, stop) in enumerate(h.actuators(shell)):
            l0, func = lengths[0], f"{g}_{i}"
            grow, shrink = max(1.05, 1.02 * max(lengths) / l0), min(0.95, 0.98 * min(lengths) / l0)
            hydros.append(f'\t\t\t["{node}", "{s}", {{"inputSource":"{func}", "inLimit":{shrink:.5f}, "outLimit":{grow:.5f}, "inputFactor":1, '
                          f'"inRate":50, "outRate":50, "autoCenterRate":50, "breakGroup":"{g}_latch"}}],')
            a, b, c = (v / l0 ** 2 for v in h.curve(node, shell[s]))
            rows.append(f'{{"{func}", {a:.7f}, {b:.7f}, {c:.7f}, {grow - 1:.5f}, {1 - shrink:.5f}}}')
            if stop:            # once the latch has burst: not into the car, and not past fully open
                beams += [f'\t\t\t{{"beamStrength":"FLT_MAX"}}, {{"beamDeform":20000}}, {{"breakGroup":""}}, {{"beamSpring":40000,"beamDamp":80}}, '
                          f'{{"beamType":"|SUPPORT","beamLongBound":20}},', f'\t\t\t["{node}", "{s}", {{  }}],',
                          f'\t\t\t{{"beamType":"|BOUNDED","beamLongBound":{1.06 * lengths[-1] / l0 - 1:.5f},"beamShortBound":1}}, '
                          f'{{"beamSpring":0,"beamDamp":0,"beamLimitSpring":40000,"beamLimitDamp":200}},', f'\t\t\t["{node}", "{s}", {{  }}],',
                          '\t\t\t{"beamType":"|NORMAL","beamLongBound":1,"beamShortBound":1,"beamLimitSpring":1,"beamLimitDamp":1},']
        strut = ""
        if n in struts:
            foot, head = (add(world(p), h.o, -1) for p in struts[n])
            strut = "strut = {" + ", ".join(f"{v:.5f}" for v in (*foot[1:], *head[1:])) + f", {round(h.axis[0])}}}, "
        table.append(f'  {n} = {{angle = {h.angle}, time = {h.time}, {strut}{", ".join(rows)}}},')
    main = insert(main, ['\t\t\t{"selfCollision":false}, {"collision":true},', *nodes, '\t\t\t{"group":""},'], [*beams, '\t\t\t{"breakGroup":""},'])
    main = lighten(main, {n: (h.nodes, MASS[n]) for n, h in panels.items()}, shell)
    at = main.index('"triangles": [')
    main = (main[:at] + '"hydros": [\n\t\t\t["id1:", "id2:"],\n\t\t\t{"beamPrecompression":1, "beamType":"|NORMAL", "beamLongBound":1, "beamShortBound":1},\n'
            '\t\t\t{"beamSpring":70000, "beamDamp":70, "beamDeform":7000, "beamStrength":11000},\n' + "\n".join(hydros) + "\n\t\t],\n\n\t\t" + main[at:])
    return main, panels, "local PANELS = {\n" + "\n".join(table) + "\n}\n"


def lighten(main, parts, shell):
    """The weight of new parts comes out of the body nodes behind them. parts: {name: (nodes, kg)}"""
    weight, now = {}, None
    for m in re.finditer(r'\{"nodeWeight":([\d.]+)\}|^\s*\["((?:body|a)\d+)", -?[\d.]+,', main, re.M):
        if m[1]:
            now = float(m[1])
        else:
            weight[m[2]] = now
    for m in re.finditer(r'^\s*\["((?:body|a)\d+)", -?[\d.][^{\n]*\{"nodeWeight":([\d.]+)', main, re.M):
        weight[m[1]] = float(m[2])                          # already changed before
    new = dict(weight)
    for n, (nodes, mass) in parts.items():
        lo, hi = ([f(p[k] for p in nodes.values()) for k in range(3)] for f in (min, max))
        near = [s for s, p in shell.items() if all(a - 0.12 < c < b + 0.12 for a, c, b in zip(lo, p, hi))]
        share = mass / sum(weight[s] for s in near)
        if share > 0.5:
            raise SystemExit(f"patch failed: {n} is too heavy for the {len(near)} nodes behind it")
        for s in near:
            new[s] -= weight[s] * share
    for s, w in new.items():
        if w != weight[s]:
            main, k = re.subn(rf'^(\s*\["{s}", -?[\d.][^{{\n]*\{{)([^}}\n]*)\}}',
                              lambda m: '%s"nodeWeight":%s}' % (m[1], ", ".join([f"{w:.5f}", *filter(None, [re.sub(r'"nodeWeight":[\d.]+,?\s*', "", m[2]).strip()])])),
                              main, count=1, flags=re.M)
            if k != 1:
                raise SystemExit(f"patch failed: weight of {s}")
    return main


def rehang(main, fixture, host):
    """A fixture that sits on a panel moves with it: tie it to the panel's nodes instead of the body's."""
    spots = {m[1]: tuple(map(float, m.group(2, 3, 4))) for m in re.finditer(
        rf'^\s*\["([^"]*{fixture}\d)", (-?[\d.e-]+), (-?[\d.e-]+), (-?[\d.e-]+)', main, re.M)}
    count = {}

    def row(m):
        i = count[m[2]] = count.get(m[2], -1) + 1
        near = sorted(host, key=lambda k: math.dist(host[k], spots[m[2]]))
        return f'{m[1]}["{m[2]}", "{near[i % len(near)]}", '
    main = re.sub(rf'^(\s*)\["([^"]*{fixture}\d)", "(?:body|a)\d+", ', row, main, flags=re.M)
    if len(count) < 4:
        raise SystemExit(f"patch failed: mounts of {fixture}: {count}")
    return main
