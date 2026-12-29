"""Moving parts: cut them out of the body mesh and hang them on their own pivots.

Boxes and pivots are in the body mesh's own coordinates (centimetres, x right,
y forward, z up). Axes are in vehicle coordinates (x left, y rearward, z up).
Every part turns around its pivot frame's y axis, right-handed, the same way
the exported speedometer needle does.
"""
import json
import math
import re

import selector

RIGHTWARD, REARWARD, FORWARD, UP = (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)
FACE = (0, 0.934, 0.357)            # out of the dashboard, towards the driver
CLOCK_FACE = (0, 0.890, 0.456)

# name: (box low, box high, material or None)
PARTS = {
    "clutch":    ((-51.5, 72.3, 11.9), (-45.7, 81.1, 37.1), None),
    "brake":     ((-39.9, 72.3, 12.0), (-34.1, 81.1, 37.1), None),
    "throttle":  ((-30.0, 72.4, 11.9), (-24.2, 80.3, 34.0), None),
    "handbrake": ((-3.1, 8.5, 32.0), (-1.1, 26.6, 48.7), None),
    "turn":      ((-55.5, 53.7, 64.8), (-42.3, 56.6, 67.5), None),
    "wash":      ((-22.4, 54.5, 67.2), (-9.8, 57.4, 70.3), None),
    "key":       ((-26.8, 51.7, 60.0), (-14.8, 56.2, 62.6), None),
    "hazard":    ((-1.4, 29.0, 41.6), (1.4, 33.8, 45.3), None),
    "temp":      ((-45.8, 67.6, 73.1), (-42.4, 68.6, 74.5), "0red2"),
    "fuel":      ((-41.3, 67.4, 72.4), (-38.0, 68.4, 74.1), "0red2"),
    "stick":     (*selector.LEVER_BOX, None),
}
CLOCK_BOX = ((-0.2, 63.6, 64.9), (3.0, 64.7, 66.9))

# name: (pivot, axis the part turns around, across)
FRAMES = {
    "pedals":    ((-38.0, 74.0, 12.2), (1, 0, 0), REARWARD),
    "handbrake": ((-2.1, 9.5, 33.0), (-1, 0, 0), REARWARD),
    "turn":      ((-42.6, 55.2, 66.2), FACE, RIGHTWARD),
    "wash":      ((-22.0, 56.2, 67.7), FACE, RIGHTWARD),
    "key":       ((-25.9, 55.65, 61.2), (1, 0, 0), UP),
    "hazard":    ((0.0, 31.4, 43.4), (-1, 0, 0), REARWARD),
    "temp":      ((-45.13, 68.02, 73.56), FACE, RIGHTWARD),
    "fuel":      ((-38.64, 68.03, 73.58), FACE, RIGHTWARD),
    "clock":     ((1.174, 64.211, 66.013), CLOCK_FACE, RIGHTWARD),
    "stick":     ((0.0, 45.9, 43.5), (-1, 0, 0), FORWARD),
    "selector":  (selector.PIVOT, (-1, 0, 0), REARWARD),
}

# The wiper is a separate fixture. Axis, lift and sweep were fitted to the
# windscreen: the blade stays 0.4 to 5.3 mm off the glass all the way across.
WIPER = "eft_trim_misc15"
WIPER_AXIS = (0.0006, -0.6257, 0.7801)
WIPER_LIFT, WIPER_PITCH, WIPER_SWEEP = 0.0047, -0.37, 145

GATE_STEP = 0.5     # degrees sideways for every full turn of the stick's own axis


def dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(v):
    n = math.sqrt(dot(v, v))
    return tuple(c / n for c in v)


def turned(v, axis, degrees):
    a = math.radians(degrees)
    c, s, k, d = math.cos(a), math.sin(a), cross(axis, v), dot(axis, v)
    return tuple(v[i] * c + k[i] * s + axis[i] * d * (1 - c) for i in range(3))


class Body:
    """The body mesh as separate pieces."""

    def __init__(self, dae):
        at = dae.index('_body0-lib"')
        self.start, self.dae = dae.rindex("<geometry", 0, at), dae
        self.end = dae.index("</geometry>", self.start)
        self.geo = dae[self.start:self.end]
        self.pos, self.nor, self.uv = (self._floats(*a) for a in (("POSITION", 3), ("Normal0", 3), ("UV0", 2)))
        self.rows = []                                      # (block, material, indices as text)
        self.pattern = re.compile(r'<triangles count="(\d+)" material="([^"]+)">(.*?)<p>([^<]*)</p>\s*</triangles>\s*', re.S)
        for b, m in enumerate(self.pattern.finditer(self.geo)):
            idx = m[4].split()
            self.rows += [(b, m[2], idx[i:i + 12]) for i in range(0, len(idx), 12)]
        self.corners = [(int(r[0]), int(r[4]), int(r[8])) for _, _, r in self.rows]
        self.gone = set()
        self.pieces = self._join(range(len(self.rows)), 2)

    def _floats(self, name, stride):
        raw = re.search(rf'<float_array id="[^"]*_body0-{name}-array"[^>]*>([^<]*)<', self.geo)[1].split()
        return [tuple(map(float, raw[i:i + stride])) for i in range(0, len(raw), stride)]

    def _join(self, rows, digits):
        ids, parent = {}, []

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        first = {}
        for r in rows:
            seen = []
            for v in self.corners[r]:
                key = tuple(round(c, digits) for c in self.pos[v])
                if key not in ids:
                    ids[key] = len(parent)
                    parent.append(ids[key])
                seen.append(find(ids[key]))
            for s in seen[1:]:
                parent[find(s)] = find(seen[0])
            first[r] = seen[0]
        out = {}
        for r, a in first.items():
            out.setdefault(find(a), []).append(r)
        return list(out.values())

    def inside(self, rows, lo, hi):
        return all(a <= c <= b for r in rows for v in self.corners[r] for a, c, b in zip(lo, self.pos[v], hi))

    def take(self, rows):
        self.gone.update(rows)
        return [(self.rows[r][1], [(self.pos[int(i[k])], self.nor[int(i[k + 1])], self.uv[int(i[k + 2])])
                                   for k in (0, 4, 8)]) for r in rows for i in (self.rows[r][2],)]

    def part(self, lo, hi, material=None):
        """Whole pieces inside the box."""
        return self.take([r for piece in self.pieces if self.inside(piece, lo, hi)
                          and (material is None or all(material in self.rows[r][1] for r in piece)) for r in piece])

    def clock_hands(self):
        """The hands touch each other, so split them by exact corners."""
        lo, hi = CLOCK_BOX
        found = []
        for material in ("m_carpaint", "master_whitemat"):
            rows = [r for piece in self.pieces for r in piece
                    if material in self.rows[r][1] and self.inside([r], lo, hi)]
            found += [p for p in self._join(rows, 4) if len(p) > 300]
        length = lambda p: max(math.dist(self.pos[v], FRAMES["clock"][0]) for r in p for v in self.corners[r])
        hour, minute, second = sorted(found, key=length)
        return {"clock_h": self.take(hour), "clock_m": self.take(minute), "clock_s": self.take(second)}

    def write(self):
        blocks = {}
        for i, (b, _, idx) in enumerate(self.rows):
            if i not in self.gone:
                blocks.setdefault(b, []).append(" ".join(idx))
        n = iter(range(10 ** 6))

        def block(m):
            keep = blocks.get(next(n), [])
            if len(keep) == int(m[1]):
                return m[0]
            return f'<triangles count="{len(keep)}" material="{m[2]}">{m[3]}<p>\n{" ".join(keep)}\n</p></triangles>\n' if keep else ""
        geo = self.pattern.sub(block, self.geo)
        return self.dae[:self.start] + geo + self.dae[self.end:]


class Frame:
    """Three nodes holding a moving part: origin, x and z of its own axes."""

    def __init__(self, uid, name, origin, axis, across):
        self.name, self.o, self.y = f"scharf_{name}_{uid}", origin, unit(axis)
        x = tuple(a - self.y[i] * dot(across, self.y) for i, a in enumerate(across))
        self.x = unit(x)
        self.z = cross(self.x, self.y)

    def nodes(self):
        ends = [self.o] + [tuple(o + 0.1 * c for o, c in zip(self.o, v)) for v in (self.x, self.z)]
        return {f"{self.name}_{i}": p for i, p in enumerate(ends)}

    def local(self, tris, place, rest=0.0):
        """Vehicle triangles into the frame, first turned by `rest` degrees."""
        def axes(v):
            v = turned(v, self.y, rest)
            return (dot(v, self.x), dot(v, self.y), dot(v, self.z))
        return [(m, [(tuple(100 * c for c in axes(tuple(a - b for a, b in zip(place(p), self.o)))),
                      axes(unit(place(n, True))), uv) for p, n, uv in t]) for m, t in tris]

    def row(self, func, mesh, y, lo, hi, x=0):
        zero = {"x": 0, "y": 0, "z": 0}
        return [func, mesh, *self.nodes(), zero, {"x": x, "y": y, "z": 0}, zero, lo, hi, 0, 1,
                {"baseTranslation": zero}]


def clock_angle(tris):
    """Where a clock hand points, clockwise from twelve."""
    c, up = FRAMES["clock"][0], unit((0, 0.456, 0.890))
    v = max((tuple(a - b for a, b in zip(p, c)) for _, t in tris for p, _, _ in t), key=lambda d: dot(d, d))
    return math.degrees(math.atan2(v[0], dot(v, up))) % 360


def wiper_mesh(dae, main):
    """The wiper in vehicle coordinates, scaled and turned as its flexbody row says."""
    start = dae.index("<geometry", dae.rindex("</geometry>", 0, dae.index(WIPER)))
    geo = dae[start:dae.index("</geometry>", start)]
    row = re.search(rf'^\s*\["(\w*{WIPER}\d+)", \[[^\]]*\], \[\], \{{"pos":(\{{.*?\}}), "rot":(\{{.*?\}}), "scale":(\{{.*?\}})\}}\],?$', main, re.M)
    pos, rot, scale = ([float(c) for c in re.findall(r':(-?[\d.e+-]+)', row[i])] for i in (2, 3, 4))

    def floats(name, stride):
        raw = re.search(rf'<float_array id="[^"]*-{name}-array"[^>]*>([^<]*)<', geo)[1].split()
        return [tuple(map(float, raw[i:i + stride])) for i in range(0, len(raw), stride)]

    def spin(v):
        v = turned(v, UP, rot[2])
        v = turned(v, (1, 0, 0), rot[0])
        return turned(v, (0, 1, 0), rot[1])
    P = [tuple(a + b for a, b in zip(pos, spin(tuple(c * s / 100 for c, s in zip(p, scale))))) for p in floats("POSITION", 3)]
    N = [unit(spin(tuple(c / s for c, s in zip(n, scale)))) for n in floats("Normal0", 3)]
    T = floats("UV0", 2)
    tris = []
    for m in re.finditer(r'<triangles count="\d+" material="([^"]+)">(.*?)<p>([^<]*)</p>', geo, re.S):
        idx, step = list(map(int, m[3].split())), m[2].count("<input")
        for i in range(0, len(idx), 3 * step):
            tris.append((m[1], [(P[idx[k]], N[idx[k + 1]], T[idx[k + 2]]) for k in (i, i + step, i + 2 * step)]))
    return row, tuple(pos), tris


def build(uid, dae, main):
    """Cut everything out. Returns the new body, the part meshes, the props and the new main file."""
    body = Body(dae)
    dy, dz = map(float, re.search(r'_body0", \["CarBody"\], \[\], \{"pos":\{"x":-?[\d.]+, "y":(-?[\d.]+), "z":(-?[\d.]+)\}', main).groups())
    world = lambda p, direction=False: ((-p[0], -p[1], p[2]) if direction
                                        else (-p[0] / 100, -p[1] / 100 + dy, p[2] / 100 + dz))
    frames = {n: Frame(uid, n, world(o), axis, across) for n, (o, axis, across) in FRAMES.items()}
    tris = {name: body.part(*box) for name, box in PARTS.items()} | body.clock_hands()
    count = {n: len(t) for n, t in tris.items()}
    expected = {"clutch": 1764, "brake": 1952, "throttle": 2072, "handbrake": 644, "turn": 1148, "wash": 535,
                "key": 3848, "hazard": 782, "temp": 46, "fuel": 46, "stick": 1434,
                "clock_h": 552, "clock_m": 564, "clock_s": 564}
    for n, want in expected.items():
        if not want * 0.7 < count[n] < want * 1.3:
            raise SystemExit(f"patch failed: {n} has {count[n]} triangles, expected about {want}")

    # The manual's plate stays put; the gaiter follows the stick half way.
    whole = tris.pop("stick")
    top = lambda t: max(p[2] for p, _, _ in t[1])
    plate = [t for t in whole if selector.BLACK not in t[0] and selector.SUEDE not in t[0] and top(t) < 45]
    gaiter = [t for t in whole if selector.BLACK in t[0]]
    stick = [t for t in whole if t not in plate and t not in gaiter]

    mesh, props = {}, []

    def add(name, frame, func, rate, lo, hi, geometry, rest=0.0, x=0):
        mesh[f"{uid}_{name}"] = frames[frame].local(geometry, world, rest)
        return frames[frame].row(func, f"{uid}_{name}", rate, lo, hi, x)

    pedal = lambda n, func: add(f"pedal_{n}", "pedals", func, 14, 0, 1, tris[n], -9)
    props += [
        pedal("throttle", "throttle"), pedal("brake", "brake"),
        add("handbrake", "handbrake", "parkingbrake", 16, 0, 1, tris["handbrake"], -6),
        add("stalk_turn", "turn", "scharf_turn", -7, -1, 1, tris["turn"]),
        add("stalk_wash", "wash", "scharf_wiper_stalk", -10, 0, 1, tris["wash"]),
        add("key", "key", "scharf_key", 1, 0, 90, tris["key"]),
        add("hazard", "hazard", "hazard_enabled", 14, 0, 1, tris["hazard"]),
        # Rest is at the pin; the exported needles sit 16 degrees up and on empty.
        add("needle_temp", "temp", "scharf_temp", 0.875, 50, 130, tris["temp"], -36 - 16 - 0.875 * 50),
        add("needle_fuel", "fuel", "fuel", -44, 0, 1, tris["fuel"]),
    ]
    for hand in ("h", "m", "s"):
        t = tris[f"clock_{hand}"]
        props.append(add(f"clock_{hand}", "clock", f"scharf_clock_{hand}", -1, 0, 360, t, clock_angle(t)))
    # One value drives both of the stick's axes: whole turns are invisible fore
    # and aft but add GATE_STEP sideways.
    manual = [pedal("clutch", "clutch"),
              add("stick", "stick", "scharf_stick", 360, -100, 100, stick, x=GATE_STEP),
              add("gaiter", "stick", "scharf_gaiter", 360, -100, 100, gaiter, x=GATE_STEP)]
    auto = [add("selector_lever", "selector", "gear_A", selector.TRAVEL, 0, 1, selector.lever(), -selector.TRAVEL / 2)]
    mesh[f"{uid}_manual_plate"], mesh[f"{uid}_selector_gate"] = plate, selector.gate()

    row, pivot, blade = wiper_mesh(dae, main)
    axis = unit(WIPER_AXIS)
    hinge = unit(cross((-1, 0, 0), axis))
    lifted = tuple(p + WIPER_LIFT * a for p, a in zip(pivot, axis))
    pitch = lambda v: turned(v, hinge, -WIPER_PITCH)
    blade = [(m, [(tuple(o + c for o, c in zip(lifted, pitch(tuple(a - b for a, b in zip(p, pivot))))), pitch(n), uv)
                  for p, n, uv in t]) for m, t in blade]
    frames["wiper"] = Frame(uid, "wiper", lifted, axis, (-1, 0, 0))
    mesh[f"{uid}_wiper"] = frames["wiper"].local(blade, lambda v, direction=False: v)
    props.append(frames["wiper"].row("scharf_wiper", f"{uid}_wiper", -WIPER_SWEEP, 0, 1))
    main = main.replace(row[0], "", 1)
    return body.write(), mesh, props, manual, auto, hang(main, frames.values(), props), count


def anchors(p, shell):
    """Six nearby body nodes that hold a point firmly in every direction."""
    near = sorted(shell, key=lambda s: math.dist(shell[s], p))[:30]
    ways = {s: unit(tuple(a - b for a, b in zip(shell[s], p))) for s in near}
    chosen = near[:1]
    while len(chosen) < 6:
        # Take the one pointing furthest away from the directions already held.
        chosen.append(min((s for s in near if s not in chosen),
                          key=lambda s: sum(dot(ways[s], ways[c]) ** 2 for c in chosen)))
    return chosen


def hang(main, frames, props):
    """Add the pivot nodes, tie them to the nearest body nodes, and add the props."""
    shell = {m[1]: tuple(map(float, m.group(2, 3, 4))) for m in re.finditer(
        r'^\s*\["((?:body|a)\d+)", (-?[\d.]+), (-?[\d.]+), (-?[\d.]+)', main, re.M)}
    nodes, beams = [], []
    for f in frames:
        points = f.nodes()
        names = list(points)
        nodes += [f'\t\t\t["{n}", {", ".join(f"{c:.6f}" for c in p)}, {{ "collision":false }}],' for n, p in points.items()]
        beams += [f'\t\t\t["{a}", "{b}", {{  }}],' for a, b in ((names[0], names[1]), (names[0], names[2]), (names[1], names[2]))]
        for n, p in points.items():
            near = anchors(p, shell)
            beams += [f'\t\t\t["{n}", "{s}", {{  }}],' for s in near]

    def insert(text, at, rows):
        return text[:at] + "\n".join(rows) + "\n" + text[at:]

    # Nodes and beams go last in their sections, where the exported fixtures are.
    at = main.rindex("\n", 0, main.rindex('{"beamStrength":false}')) + 1
    main = insert(main, at, ['\t\t\t{"beamStrength":"FLT_MAX"}, {"beamDeform":10000}, {"breakGroup":""}, '
                             '{"breakGroupType":0}, {"beamSpring":10000,"beamDamp":15},', *beams])
    at = main.rindex("\n", 0, main.rindex('{"group":""}', 0, main.index('"beams": ['))) + 1
    main = insert(main, at, ['\t\t\t{"group":""}, {"selfCollision":false}, {"nodeWeight":0.05},', *nodes])
    at = main.index("\n", main.index('["func"', main.index('"props": ['))) + 1
    return insert(main, at, ["\t\t\t" + json.dumps(p) + "," for p in props])
