"""Moving parts: cut them out of the body mesh and hang them on their own pivots.

Boxes and pivots are in the body mesh's own coordinates (centimetres, x right,
y forward, z up). Axes are in vehicle coordinates (x left, y rearward, z up).
Every part turns around its pivot frame's y axis, right-handed, the same way
the exported speedometer needle does.
"""
import json
import math
import re

import lighting
import panels
import selector
from vectors import cross, dot, turned, unit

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
    "temp":      ((-45.8, 67.6, 73.1), (-42.4, 68.6, 74.5), "0red2"),
    "fuel":      ((-41.3, 67.4, 72.4), (-38.0, 68.4, 74.1), "0red2"),
    "stick":     (*selector.LEVER_BOX, None),
}
# Rocker switches: housing centre, and whether the exported switch stands in its "on" position.
# The two top faces are 45 degrees apart, so that is how far they tip.
ROCKERS = {
    "hazard":     ((-0.02, 31.40), False),
    "ac":         ((-3.51, 36.95), True),
    "rear":       ((0.11, 37.03), True),        # rear window heater
    "seat":       ((3.62, 37.04), False),
    "front_wiper": ((3.46, 31.65), False),
    "rear_wiper": ((-2.98, 31.57), True),
}
ROCKER_TIP, ROCKER_Z = 45, 43.55
WINDOWS = {"window_fl": (2.21, 19.35), "window_fr": (4.29, 19.35), "window_rl": (2.21, 22.92), "window_rr": (4.29, 22.92)}
KNOBS = {"temperature": (-6.03, 56.886, 53.122), "fan": (7.733, 56.886, 53.122), "volume": (-6.356, 60.413, 61.914)}
KNOB_FACE = (0, 0.888, 0.460)

# Parts that come off in a crash: boxes around whole pieces.
TRIM = {
    "bumper_strip":   ((-80.5, 197.0, 21.5), (80.5, 230.0, 38.0)),
    "bumper_strip_r": ((71.0, 183.5, 21.5), (86.5, 212.2, 38.0)),
    "bumper_strip_l": ((-86.5, 183.5, 21.5), (-71.0, 212.2, 38.0)),
    "spoiler":        ((-62.8, 208.3, 8.8), (62.8, 223.6, 19.2)),
}

CLOCK_BOX = ((-0.2, 63.6, 64.9), (3.0, 64.7, 66.9))

# name: (pivot, axis the part turns around, across)
FRAMES = {
    "pedals":    ((-38.0, 74.0, 12.2), (1, 0, 0), REARWARD),
    "handbrake": ((-2.1, 9.5, 33.0), (-1, 0, 0), REARWARD),
    "turn":      ((-42.6, 55.2, 66.2), FACE, RIGHTWARD),
    "wash":      ((-22.0, 56.2, 67.7), FACE, RIGHTWARD),
    "key":       ((-25.9, 55.65, 61.2), (1, 0, 0), UP),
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


class Body:
    """The body mesh as separate pieces."""

    def __init__(self, dae):
        at = dae.index('_body0-lib"')
        self.start, self.dae = dae.rindex("<geometry", 0, at), dae
        self.end = dae.index("</geometry>", self.start)
        self.geo = dae[self.start:self.end]
        self.pos, self.nor, self.uv = (self._floats(*a) for a in (("POSITION", 3), ("Normal0", 3), ("UV0", 2)))
        self.uv1 = self._floats("UV1", 2)
        self.rows = []                                      # (block, material, indices as text)
        self.pattern = re.compile(r'<triangles count="(\d+)" material="([^"]+)">(.*?)<p>([^<]*)</p>\s*</triangles>\s*', re.S)
        for b, m in enumerate(self.pattern.finditer(self.geo)):
            idx = m[4].split()
            self.rows += [(b, m[2], idx[i:i + 12]) for i in range(0, len(idx), 12)]
        self.corners = [(int(r[0]), int(r[4]), int(r[8])) for _, _, r in self.rows]
        self.gone, self.tags = set(), {}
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

    def select(self, lo, hi, material):
        """Single triangles of one material inside the box."""
        return [r for r in range(len(self.rows)) if material in self.rows[r][1] and self.inside([r], lo, hi)]

    def tag(self, rows, material):
        self.tags.update(dict.fromkeys(rows, material))

    def rocker(self, x, y):
        """The tipping part of a switch with its icon, without the housing and the black gap around it."""
        lo, hi = (x - 1.35, y - 2.4, 41.5), (x + 1.35, y + 2.4, 45.4)
        rows = [r for p in self.pieces if self.inside(p, lo, hi) for r in p if "blackhole" not in self.rows[r][1]]
        parts = self._join(rows, 3)
        housing = max((p for p in parts if len(p) > 250), key=lambda p: -min(self.pos[v][2] for r in p for v in self.corners[r]))
        return [r for p in parts if p is not housing for r in p]

    def copy(self, rows):
        return [(self.tags.get(r, self.rows[r][1]), [(self.pos[int(i[k])], self.nor[int(i[k + 1])], self.uv[int(i[k + 2])] + self.uv1[int(i[k + 3])])
                                                     for k in (0, 4, 8)]) for r in rows for i in (self.rows[r][2],)]

    def take(self, rows):
        self.gone.update(rows)
        return self.copy(rows)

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

    def write(self, rename, fresh):
        """rename: old material name -> new; fresh: further material names used by the body"""
        blocks, tagged = {}, {}
        for i, (b, _, idx) in enumerate(self.rows):
            if i in self.gone:
                continue
            if i in self.tags:
                tagged.setdefault(self.tags[i], []).append(" ".join(idx))
            else:
                blocks.setdefault(b, []).append(" ".join(idx))
        n = iter(range(10 ** 6))
        inputs = self.pattern.search(self.geo)[3]
        row = lambda mat, keep, what: (f'<triangles count="{len(keep)}" material="{mat}">{what}<p>\n{" ".join(keep)}\n</p></triangles>\n'
                                       if keep else "")

        def block(m):
            keep = blocks.get(next(n), [])
            return m[0] if len(keep) == int(m[1]) else row(m[2], keep, m[3])
        geo = self.pattern.sub(block, self.geo)
        end = geo.rindex("</triangles>") + len("</triangles>")
        geo = geo[:end] + "\n" + "".join(row(m, keep, inputs) for m, keep in tagged.items()) + geo[end:]
        dae = self.dae[:self.start] + geo + self.dae[self.end:]
        for old, new in rename.items():
            dae = dae.replace(f'{old}"', f'{new}"').replace(f"{old}-fx", f"{new}-fx")
        used = [m for m in fresh if m in tagged]
        for before, line in (
                ("</library_materials>", '<material id="{0}" name="{0}"><instance_effect url="#{0}-fx"/></material>'),
                ("</library_effects>", '<effect id="{0}-fx" name="{0}"><profile_COMMON><technique sid="standard"></technique></profile_COMMON></effect>')):
            dae = dae.replace(before, "\n".join(line.format(m) for m in used) + "\n" + before, 1)
        at = dae.index("<instance_material", dae.index("_body0-lib", dae.index("<library_visual_scenes>")))
        return dae[:at] + "".join(f'<instance_material symbol="{m}" target="#{m}" />\n' for m in used) + dae[at:]


def top_face(t):
    """The two faces that carry the icons, as opposed to the ends and sides."""
    a, b, c = (p for p, _, _ in t)
    n = cross(tuple(q - p for p, q in zip(a, b)), tuple(q - p for p, q in zip(a, c)))
    size = math.sqrt(dot(n, n))
    return size < 1e-9 or abs(n[0]) < 0.25 * size and abs(n[2]) > 0.70 * size


def rockers(body):
    """The tipping parts. Each was exported without the side that is hidden in its position, so
    every switch borrows that side from one standing the other way."""
    rows = {n: body.rocker(*xy) for n, (xy, _) in ROCKERS.items()}

    def moved(tris, start, end, degrees):
        spin = lambda v: turned(v, (1, 0, 0), degrees)
        place = lambda p: tuple(e + c for e, c in zip((*end, ROCKER_Z), spin(tuple(a - b for a, b in zip(p, (*start, ROCKER_Z))))))
        return [(m, [(place(p), spin(n), uv) for p, n, uv in t]) for m, t in tris]
    out = {}
    for n, (xy, on) in ROCKERS.items():
        donor = "seat" if on else "ac"
        hidden = [t for t in body.copy(rows[donor]) if "mi_plastic_matte" in t[0] and not top_face(t[1])]
        out[n] = body.copy(rows[n]) + moved(hidden, ROCKERS[donor][0], xy, ROCKER_TIP if on else -ROCKER_TIP)
    for r in rows.values():
        body.take(r)
    return out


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


def build(uid, dae, main, glow):
    """Cut everything out. Returns the new body, the part meshes, the props and the new main file."""
    body = Body(dae)
    rename, lamps = lighting.dashboard(body, glow)
    for switch, ((x, y), _) in ROCKERS.items():         # the icon of a switch that is on glows brighter
        icon = body.select((x - 1.3, y - 2.4, 43.6), (x + 1.3, y + 2.4, 45.4), "m_castalloy_custompaint")
        if icon:
            body.tag(icon, glow.add(f"icon_{switch}", "m_castalloy_custompaint",
                                    {"taillight_filament": 0.4, f"scharf_on_{switch}": 1}, lighting.ORANGE))
    dy, dz = map(float, re.search(r'_body0", \["CarBody"\], \[\], \{"pos":\{"x":-?[\d.]+, "y":(-?[\d.]+), "z":(-?[\d.]+)\}', main).groups())
    world = lambda p, direction=False: ((-p[0], -p[1], p[2]) if direction
                                        else (-p[0] / 100, -p[1] / 100 + dy, p[2] / 100 + dz))
    frames = {n: Frame(uid, n, world(o), axis, across) for n, (o, axis, across) in FRAMES.items()}
    for n, ((x, y), _) in ROCKERS.items():
        frames[n] = Frame(uid, n, world((x, y, ROCKER_Z)), (-1, 0, 0), REARWARD)
    for n, (x, y) in WINDOWS.items():
        frames[n] = Frame(uid, n, world((x, y, 43.2)), (-1, 0, 0), REARWARD)
    for n, c in KNOBS.items():
        frames[n] = Frame(uid, n, world(c), KNOB_FACE, RIGHTWARD)
    tris = {name: body.part(*box) for name, box in PARTS.items()} | body.clock_hands()
    tris |= rockers(body)
    tris |= {n: body.part((x - 0.95, y - 1.85, 43.0), (x + 0.95, y + 1.85, 44.0)) for n, (x, y) in WINDOWS.items()}
    for n, at in KNOBS.items():                         # not the lettering and the plate around them
        lo, hi = (tuple(c + s * d for c, d in zip(at, (1.95, 1.55, 1.68))) for s in (-1, 1))
        tris[n] = body.take([r for p in body.pieces if len(p) > 100 and body.inside(p, lo, hi)
                             for r in p if "black_smooth" not in body.rows[r][1]])
    trim = {n: body.part(*box) for n, box in TRIM.items()}
    opening, fixed, side = panels.cut(body, *panel_materials(uid, glow))
    trim |= side
    count = {n: len(t) for n, t in (tris | trim | opening).items()}
    expected = {"clutch": 1764, "brake": 1952, "throttle": 2072, "handbrake": 644, "turn": 1148, "wash": 535,
                "key": 3848, "temp": 46, "fuel": 46, "stick": 1434,
                "clock_h": 552, "clock_m": 564, "clock_s": 564, "temperature": 240, "fan": 240, "volume": 229,
                "hazard": 510, "ac": 946, "rear": 834, "seat": 1158, "front_wiper": 814, "rear_wiper": 860, **dict.fromkeys(WINDOWS, 1430),
                "bumper_strip": 1880, "bumper_strip_l": 1880, "bumper_strip_r": 1880, "spoiler": 3550}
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
        # Rest is at the pin; the exported needles sit 16 degrees up and on empty.
        add("needle_temp", "temp", "scharf_temp", 0.875, 50, 130, tris["temp"], -36 - 16 - 0.875 * 50),
        add("needle_fuel", "fuel", "fuel", -44, 0, 1, tris["fuel"]),
    ]
    for hand in ("h", "m", "s"):
        t = tris[f"clock_{hand}"]
        props.append(add(f"clock_{hand}", "clock", f"scharf_clock_{hand}", -1, 0, 360, t, clock_angle(t)))
    for n, (_, on) in ROCKERS.items():
        func = "hazard_enabled" if n == "hazard" else f"scharf_sw_{n}"
        props.append(add(f"switch_{n}", n, func, ROCKER_TIP, 0, 1, tris[n], -ROCKER_TIP if on else 0))
    props += [add(f"switch_{n}", n, f"scharf_sw_{n}", 6, -1, 1, tris[n]) for n in WINDOWS]
    props += [add(f"knob_{n}", n, f"scharf_knob_{n}", -1, -180, 180, tris[n]) for n in KNOBS]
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
    flex = {f"{uid}_cabin_glow": lighting.displays(glow) + lighting.rear_heater(body, glow)}
    main = hang(main, frames.values(), props)
    main = clickable(uid, main, frames)
    main, hinged, lua = panels.structure(uid, main, opening, world, insert_structure, anchors, body_nodes)
    for fixture, n in (("EFT_AERIAL0", "bonnet"), ("EFT_MIRROR1", "door_fr"), ("EFT_MIRROR2", "door_fl")):
        main = panels.rehang(main, fixture, hinged[n])
    main = breakaway(uid, main, trim, world, {f"side_{d}": hinged[f"door_{d}"].nodes for d in panels.DOORS})
    main = handles(uid, main, hinged)
    flex[f"{uid}_openings"] = fixed
    mesh |= flex | {f"{uid}_{n}": t for n, t in opening.items()} | {f"{uid}_trim_{n}": t for n, t in trim.items()}
    row = re.search(r'^(\s*)\["\w*_body0", \["CarBody"\], \[\], (\{"pos".*?\}\})\],$', main, re.M)
    rows = [f'["{n}", ["CarBody"], [], {row[2]}],' for n in flex]
    rows += [f'["{uid}_{n}", ["scharf_{n}"], [], {row[2]}],' for n in opening]
    rows += [f'["{uid}_trim_{n}", ["scharf_trim_{n}"], [], {row[2]}],' for n in trim]
    main = main[:row.end()] + "".join(f"{row[1]}{r}" for r in rows) + main[row.end():]
    fresh = [m for m in glow.names() if m not in rename.values()]
    mesh = {n: [(rename.get(m, m), t) for m, t in g] for n, g in mesh.items()}
    count["lamps"] = lamps
    return body.write(rename, fresh), mesh, props, manual, auto, main, count, lua


def clickable(uid, main, frames):
    """Switches that can be clicked. Balls around the pivots, so nothing depends on how a box is measured."""
    zero = {"x": 0, "y": 0, "z": 0}
    head = ["id", "idRef:", "idX:", "idY:", "type", "size", "baseRotation", "rotation", "translation", "baseTranslation"]
    size = {**dict.fromkeys(ROCKERS, 0.017), **dict.fromkeys(WINDOWS, 0.012), **dict.fromkeys(KNOBS, 0.016), "handbrake": 0.03}
    mesh = {**{n: f"{uid}_switch_{n}" for n in (*ROCKERS, *WINDOWS)}, **{n: f"{uid}_knob_{n}" for n in KNOBS},
            "handbrake": f"{uid}_handbrake"}
    rows = [[f"scharf_{n}", *frames[n].nodes(), "sphere", r, zero, zero, zero, zero, {"mesh": mesh[n]}] for n, r in size.items()]
    links = [[f"scharf_{n}", "action0", f"scharf_{n}"] for n in size]
    out = ""
    for section, top, body in (("triggers2", head, rows), ("triggerEventLinks2", ["triggerId:triggers2", "triggerInput", "inputAction"], links)):
        out += f'"{section}": [\n' + "".join(f"\t\t\t{json.dumps(r)},\n" for r in [top, *body]) + "\t\t],\n\n\t\t"
    return main.replace('"electrics"', out + '"electrics"', 1)


def handles(uid, main, hinged):
    """Doors, bonnet and boot open where their handle, badge or lock is; the doors from inside too."""
    zero = {"x": 0, "y": 0, "z": 0}
    rows, links = [], []
    for n, h in hinged.items():
        others = h.hinges
        for i, node in enumerate([h.handle] + ([h.handle + "i"] if n.startswith("door") else [])):
            rows.append([f"scharf_{n}_{i}", node, *others, "sphere", 0.05 if i else 0.07, zero, zero, zero, zero, {"mesh": f"{uid}_{n}"}])
            links.append([f"scharf_{n}_{i}", "action0", f"scharf_{n}"])
    for section, new in (("triggers2", rows), ("triggerEventLinks2", links)):
        at = main.index("\n", main.index("[", main.index(f'"{section}": [') + len(section) + 5)) + 1
        main = main[:at] + "".join(f"\t\t\t{json.dumps(r)},\n" for r in new) + main[at:]
    return main


def panel_materials(uid, glow):
    """Plain body paint, black plastic, boot carpet and the washer bottle."""
    def body(short, wanted):
        return next(m for m, v in sorted(glow.old.items()) if re.fullmatch(rf"material_\d+_{short}_{uid}", m)
                    and "opacityMap" not in v["Stages"][0] and wanted in v["Stages"][0])
    return (body("m_carpaint", "instanceDiffuse"), body("mp_plastic_inst", "diffuseColor"),
            glow.plain("carpet", diffuseColor=[0.035, 0.034, 0.033, 1], roughnessFactor=0.95),
            glow.plain("bottle", diffuseColor=[0.62, 0.62, 0.55, 1], roughnessFactor=0.5))


PANEL_TITLES = {"door_fl": "Door, front left", "door_fr": "Door, front right", "door_rl": "Door, rear left",
                "door_rr": "Door, rear right", "bonnet": "Bonnet", "boot": "Boot"}


def panel_actions():
    call = lambda f, a="": f"controller.getControllerSafe('scharfPanels').{f}({a})"
    acts = {f"scharf_{n}": (t, call("toggle", f"'{n}'")) for n, t in PANEL_TITLES.items()}
    acts["scharf_all_panels"] = ("Doors, bonnet and boot together", call("toggleAll"))
    return {n: {"order": 50 + i, "title": t, "desc": "Open or close", "onDown": do} for i, (n, (t, do)) in enumerate(acts.items())}


def interactions():
    """What the clicks do, in the form of BeamNG's interaction maps."""
    call = lambda f, *a: f"controller.getControllerSafe('scharfCabin').{f}({', '.join(a)})"
    acts = {"hazard": ("Hazard lights", "electrics.toggle_warn_signal()"),
            "handbrake": ("Handbrake", "input.toggleEvent('parkingbrake')"),
            "front_wiper": ("Windscreen wiper", call("cycleWipers"))}
    acts |= {n: (t, call("press", f"'{n}'")) for n, t in (("ac", "Air conditioning"), ("rear", "Rear window heater"),
                                                          ("seat", "Seat heating"), ("rear_wiper", "Spare switch"))}
    acts |= {n: (t, call("turnKnob", f"'{n}'")) for n, t in (("temperature", "Heater temperature"), ("fan", "Heater fan"),
                                                             ("volume", "Radio"))}
    out = {f"scharf_{n}": {"order": 10 + i, "title": t, "desc": t, "onDown": do} for i, (n, (t, do)) in enumerate(acts.items())}
    for i, n in enumerate(WINDOWS):
        title = f"Window switch {n[-2:].upper()}"
        out[f"scharf_{n}"] = {"order": 30 + i, "title": title, "desc": title,
                              "onDown": call("window", f"'{n}'", "true"), "onUp": call("window", f"'{n}'", "false")}
    return {"fileversion": 2, "actions": out | panel_actions()}


def breakaway(uid, main, trim, world, hosts):
    """Eight nodes around each piece, tied to the body or a door with beams that all let go together."""
    shell = body_nodes(main)
    nodes, beams = [], []
    for n, tris in trim.items():
        points = [world(p) for _, t in tris for p, _, _ in t]
        lo, hi = ([f(p[i] for p in points) for i in range(3)] for f in (min, max))
        group = f"scharf_trim_{n}"
        corner = {f"{group}_{i}": tuple((lo, hi)[i >> k & 1][k] for k in range(3)) for i in range(8)}
        nodes += [f'\t\t\t{{"group":"{group}"}},']
        nodes += [f'\t\t\t["{k}", {", ".join(f"{c:.6f}" for c in p)}, {{  }}],' for k, p in corner.items()]
        names = list(corner)
        beams += ['\t\t\t{"beamStrength":"FLT_MAX"}, {"beamDeform":10000}, {"breakGroup":""}, {"breakGroupType":0}, {"beamSpring":20000,"beamDamp":20},']
        beams += [f'\t\t\t["{a}", "{b}", {{  }}],' for i, a in enumerate(names) for b in names[i + 1:]]
        beams += [f'\t\t\t{{"beamStrength":4500}}, {{"beamDeform":1000}}, {{"breakGroup":"{group}_bg"}}, {{"beamSpring":60000,"beamDamp":20}},']
        beams += [f'\t\t\t["{k}", "{s}", {{  }}],' for k, p in corner.items() for s in anchors(p, hosts.get(n, shell))[:4]]
    return insert_structure(main, ['\t\t\t{"selfCollision":false}, {"nodeWeight":0.15},', *nodes, '\t\t\t{"group":""},'],
                            [*beams, '\t\t\t{"breakGroup":""},'])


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


def body_nodes(main):
    return {m[1]: tuple(map(float, m.group(2, 3, 4))) for m in re.finditer(
        r'^\s*\["((?:body|a)\d+)", (-?[\d.]+), (-?[\d.]+), (-?[\d.]+)', main, re.M)}


def insert_structure(main, nodes, beams):
    """Nodes and beams go last in their sections, where the exported fixtures are."""
    for rows, last, end in ((beams, '{"beamStrength":false}', len(main)), (nodes, '{"group":""}', main.index('"beams": ['))):
        at = main.rindex("\n", 0, main.rindex(last, 0, end)) + 1
        main = main[:at] + "\n".join(rows) + "\n" + main[at:]
    return main


def hang(main, frames, props):
    """Add the pivot nodes, tie them to the nearest body nodes, and add the props."""
    shell, nodes, beams = body_nodes(main), [], []
    for f in frames:
        points = f.nodes()
        names = list(points)
        nodes += [f'\t\t\t["{n}", {", ".join(f"{c:.6f}" for c in p)}, {{ "collision":false }}],' for n, p in points.items()]
        beams += [f'\t\t\t["{a}", "{b}", {{  }}],' for a, b in ((names[0], names[1]), (names[0], names[2]), (names[1], names[2]))]
        beams += [f'\t\t\t["{n}", "{s}", {{  }}],' for n, p in points.items() for s in anchors(p, shell)]
    main = insert_structure(main, ['\t\t\t{"group":""}, {"selfCollision":false}, {"nodeWeight":0.05},', *nodes],
                            ['\t\t\t{"beamStrength":"FLT_MAX"}, {"beamDeform":10000}, {"breakGroup":""}, '
                             '{"breakGroupType":0}, {"beamSpring":10000,"beamDamp":15},', *beams])
    at = main.index("\n", main.index('["func"', main.index('"props": ['))) + 1
    return main[:at] + "".join(f"\t\t\t{json.dumps(p)},\n" for p in props) + main[at:]
