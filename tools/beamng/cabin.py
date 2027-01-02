"""Moving parts: cut them out of the body mesh and hang them on their own pivots.

Boxes and pivots are in the body mesh's own coordinates (centimetres, x right,
y forward, z up). Axes are in vehicle coordinates (x left, y rearward, z up).
Every part turns around its pivot frame's y axis, right-handed, the same way
the exported speedometer needle does.
"""
import json
import copy
import math
import re
from types import SimpleNamespace

import accessories
import bay
import black as black_edition
import brands
import cluster
import clusters
import controls
import crumple
import skins as nets
import dash
import dashes
import dirt
import doors
import duty
import editions
import exterior
import faces as drawn
import facelift
import front
import finish
import hinges
import lamps
import levers as shifters
import lighting
import livery
import mirrors
import strips
import tail
import panels
import rally
import rennsport
import safety
import seats
import selector
import solid
import sunroof
import surfaces
import touring
import trim as inside
import underside
import wheel
from vectors import cross, dot, turned, unit

RIGHTWARD, REARWARD, FORWARD, UP = (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)
FACE = (0, 0.934, 0.357)            # out of the dashboard, towards the driver

# name: (box low, box high, material or None)
PARTS = {
    "clutch":    ((-51.5, 72.3, 11.9), (-45.7, 81.1, 37.1), None),
    "brake":     ((-39.9, 72.3, 12.0), (-34.1, 81.1, 37.1), None),
    "throttle":  ((-30.0, 72.4, 11.9), (-24.2, 80.3, 34.0), None),
    "handbrake": ((-3.1, 8.5, 32.0), (-1.1, 26.6, 48.7), None),
    "key":       ((-26.8, 51.7, 60.0), (-14.8, 56.2, 62.6), None),
    "stick":     (*selector.LEVER_BOX, None),
    "visor_l":   ((-56.2, 5.5, 115.0), (-11.0, 25.9, 120.3), None),
    "visor_r":   ((11.0, 5.5, 115.0), (56.2, 25.9, 120.3), None),
}
# Rocker switches: housing centre, and whether the exported switch stands in its "on" position.
# The two top faces are 45 degrees apart, so that is how far they tip.
ROCKERS = {
    "hazard":     ((-0.02, 31.40), False),
    "ac":         ((-3.51, 36.95), True),
    "rear":       ((0.11, 37.03), True),        # rear window heater
    "seat":       ((3.62, 37.04), False),
    "front_wiper": ((3.46, 31.65), False),
    "rear_fog": ((-2.98, 31.57), True),
}
ROCKER_TIP, ROCKER_Z = 45, 43.55
WINDOWS = {"window_fl": (2.21, 22.92), "window_fr": (4.29, 22.92), "window_rl": (2.21, 19.35), "window_rr": (4.29, 19.35)}

# Parts that come off in a crash: boxes around whole pieces.
TRIM = {
    "bumper_strip":   ((-80.5, 197.0, 21.5), (80.5, 230.0, 38.0)),
    "bumper_strip_r": ((71.0, 183.5, 21.5), (86.5, 212.2, 38.0)),
    "bumper_strip_l": ((-86.5, 183.5, 21.5), (-71.0, 212.2, 38.0)),
    "spoiler":        ((-62.8, 208.3, 8.8), (62.8, 223.6, 19.2)),
}

# name: (pivot, axis the part turns around, across)
FRAMES = {
    "pedals":    (controls.HUNG, (-1, 0, 0), REARWARD),
    "accelerator": (controls.ORGAN, (1, 0, 0), REARWARD),
    "handbrake": (controls.BRAKE_AT, (-1, 0, 0), REARWARD),
    "key":       ((-25.9, 55.65, 61.2), (1, 0, 0), UP),
    "stick":     ((0.0, 45.9, 43.5), (-1, 0, 0), FORWARD),
    "radiator_fan": (finish.FAN, FORWARD, UP),
    "selector":  (selector.PIVOT, (-1, 0, 0), REARWARD),
}

# The wiper is a separate fixture. Axis, lift and sweep were fitted to the
# windscreen: the blade stays 0.4 to 5.3 mm off the glass all the way across.
WIPER = "eft_trim_misc15"
WIPER_AXIS = (0.0006, -0.6257, 0.7801)
WIPER_LIFT, WIPER_SWEEP = 0.0047, 145

KNOBS = ("volume", "lights")
# The game has neither a heater nor an air conditioning, so these stand still: degrees they are turned to, clockwise.
FIXED_KNOBS = {"temperature": 35, "fan": -60, "flow": 75, "tuner": 25}
FIXED_ROCKERS = ("ac", "rear", "seat")

# One value drives both of the stick's axes: whole turns are invisible fore and aft but add GATE_STEP sideways.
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
        rows = [r for p in self.pieces if self.inside(p, lo, hi) for r in p if "blackhole" not in self.rows[r][1] and r not in self.gone]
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


def fog_symbol(glow, x, y):
    """The sign for rear fog lamps on the raised face of its switch."""
    mat = glow.add("icon_rear_fog", "m_castalloy_custompaint", {"taillight_filament": 0.4, "scharf_on_rear_fog": 1}, lighting.AMBER)
    k, size, out = math.sqrt(0.5), 0.50, []
    middle = (x, y + 0.665 - k * 0.05, 44.385 + k * 0.05)
    at = lambda u, v: (middle[0] + u * size, middle[1] + v * size * k, middle[2] + v * size * k)
    for path in cluster.icon("fog"):
        out += solid.pen(mat, path, 0.13, at, (0, -k, k))
    return out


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


def wiper_row(main):
    """The exported wiper's row, and its pivot."""
    row = re.search(rf'^\s*\["(\w*{WIPER}\d+)", \[[^\]]*\], \[\], \{{"pos":(\{{.*?\}}).*$', main, re.M)
    return row, tuple(float(c) for c in re.findall(r':(-?[\d.e+-]+)', row[2]))


def turned_tris(tris, pivot, axis, degrees):
    """Triangles turned around an axis, in the body mesh's own coordinates."""
    axis = unit(axis)
    return [(m, [(tuple(o + c for o, c in zip(pivot, turned(tuple(a - b for a, b in zip(p, pivot)), axis, degrees))), turned(n, axis, degrees), uv) for p, n, uv in t]) for m, t in tris]


def build(uid, dae, main, glow):
    """Cut everything out. Returns the new body, the part meshes, the props and the new main file."""
    paint, black = panel_materials(uid, glow)
    dae, outlines = mirrors.strip(dae, uid)
    body = Body(surfaces.paint_bay(surfaces.stretch(surfaces.mend(dae), uid), uid, paint))
    plate_size, _ = cluster.clear(body)
    rename = lighting.dashboard(body, glow)
    for switch, ((x, y), _) in ROCKERS.items():         # the icon of a switch that is on glows brighter
        icon = body.select((x - 1.3, y - 2.4, 43.6), (x + 1.3, y + 2.4, 45.4), "m_castalloy_custompaint")
        if switch == "rear_fog":                       # had a rear wiper on it
            body.gone.update(icon)
            symbol = fog_symbol(glow, x, y)
        elif icon:
            body.tag(icon, glow.add(f"icon_{switch}", "m_castalloy_custompaint",
                                    {"taillight_filament": 0.4, f"scharf_on_{switch}": 1}, lighting.ORANGE))
    looks = finish.Looks(uid, glow)
    added = finish.prepare(body, looks)
    dy, dz = map(float, re.search(r'_body0", \["CarBody"\], \[\], \{"pos":\{"x":-?[\d.]+, "y":(-?[\d.]+), "z":(-?[\d.]+)\}', main).groups())
    world = lambda p, direction=False: ((-p[0], -p[1], p[2]) if direction
                                        else (-p[0] / 100, -p[1] / 100 + dy, p[2] / 100 + dz))
    frames = {n: Frame(uid, n, world(o), axis, across) for n, (o, axis, across) in FRAMES.items()}
    for n, ((x, y), _) in ROCKERS.items():
        frames[n] = Frame(uid, n, world((x, y, ROCKER_Z)), (-1, 0, 0), REARWARD)
    for n, (x, y) in WINDOWS.items():
        frames[n] = Frame(uid, n, world((x, y, 43.2)), (-1, 0, 0), REARWARD)
    pivot, axis = wheel_pivot(main, dy, dz)
    dials = instruments_looks = cluster.Looks(glow, looks.vinyl)
    tris = {name: body.part(*box) for name, box in PARTS.items()}
    seats.remove(body)
    rests, rear_rests = inside.restraints(body, looks)
    chairs_front, sport_seats = rests + seats.front(looks), inside.nets(looks) + seats.sport(looks)
    rear_seats = rear_rests + seats.bench(looks) + seats.fittings(body)
    chairs = chairs_front + rear_seats
    buckle = {s: seats.buckle(chairs, s) for s in (-1, 1)}
    fixtures = inside.tunnel(looks) + inside.sills(body, looks) + inside.mats(looks)
    for side in (-1, 1):                                    # a frame rail came through the carpet beside the tunnel: the carpet goes over it
        rows = []
        for y, k in ((22, 0), (27, 0.75), (32, 1), (50, 1), (68, 1), (84, 1), (90, 0.75), (95, 0)):
            rows.append([(side * (12.0 + (u - 12.0) * (0.45 + 0.55 * k)), y, 15.5 + (v - 15.5) * (0.35 + 0.65 * k)) for u, v in ((19.2, 15.5), (18.7, 20.0), (18.2, 24.5), (17.7, 26.9), (16.6, 28.0), (14.6, 28.6), (12.0, 28.9))])
        hump = solid.loft(looks.carpet, rows, closed=False)
        out_ = sum(n[0] * side + n[2] for _, t in hump for _, n, _ in t)
        fixtures += hump if out_ > 0 else [(m, [(p, tuple(-c for c in n), uv) for p, n, uv in reversed(t)]) for m, t in hump]
    head, inner_glass, *inner_view = mirrors.inner(body, looks, world)
    frames["mirror"] = Frame(uid, "mirror", inner_view[0], inner_view[1], RIGHTWARD)
    main = mirrors.back(main)
    main, side_mirrors = mirrors.outside(main, outlines, looks, paint, dy, dz)
    old, dash_looks = dash.clear(body), dash.Looks(glow, looks, dials)
    fixtures += inside.rest(body, looks, dash_looks)
    outer = exterior.Looks(glow, looks)
    exterior.clear(body)
    old_front, behind, *lamp_glass = front.take(body)
    moulding, dash_shells, turned_knobs, levers, where, hands = dash.build(dash_looks, pivot, axis)
    for n, deg in FIXED_KNOBS.items():
        moulding += turned_tris(turned_knobs[n][2], *turned_knobs[n][:2], -deg)
        del turned_knobs[n]
    for n, (c, out, knob) in turned_knobs.items():
        frames[n] = Frame(uid, n, world(c), world(out, True), RIGHTWARD)
        tris[n] = knob
    for n, lever in levers.items():
        frames[n] = Frame(uid, n, world(where[n]), FACE, RIGHTWARD)
        tris[n] = lever
    clock = dash.stack("vents")
    frames["clock"] = Frame(uid, "clock", world(clock.o), world(clock.n, True), RIGHTWARD)
    tape = dash.stack("radio")
    flap = dash.tape(dash_looks)
    frames["cassette"] = Frame(uid, "cassette", world(tape.at(0, -0.25, 0.4)), world(tape.n, True), RIGHTWARD)
    tris |= rockers(body)
    tris["rear_fog"] += symbol
    tris |= {n: body.part((x - 0.95, y - 1.85, 43.0), (x + 0.95, y + 1.85, 44.0)) for n, (x, y) in WINDOWS.items()}
    trim = {n: body.part(*box) for n, box in TRIM.items()}
    inside.old_pulls(body)
    looks.belts = safety.Belts(glow, looks)
    opening, fixed, side, skins = panels.cut(body, paint, black, looks)
    trim |= side
    shell = max(body.pieces, key=len)
    fixed += finish.headliner(body, shell, looks) + finish.crossmembers(paint)
    screens = finish.screens(body, shell, looks)
    ends, rest = finish.bumpers(body, shell)
    ends_of = dict(ends)
    rubber_mat = glow.plain("moulding", diffuseColor=[0.034, 0.034, 0.035, 1], roughnessFactor=0.60, normalMap="scharf_grain_n.dds", normalMapStrength=0.6)
    rubber_line = strips.build(rubber_mat, ends["bumper_r"] + rest)
    fixed += rest + underside.build(glow, looks) + safety.worn(looks, looks.belts, chairs + sport_seats, buckle)
    trim |= ends
    opening["boot"] = [t for t in opening["boot"] if t[0] != looks.chrome or min(p[2] for p, _, _ in t[1]) < 61] + finish.plate_lights(looks)     # without the chrome strip above the plate; its recess stays bright
    bright, lip = strips.chrome(outer.black, outer.black, body, [r for r, m in body.tags.items() if m == looks.chrome and r not in body.gone])
    fixed += lip
    for glass in screens.values():
        exterior.no_seal(body, glass)
        rubber, strip = exterior.gasket(outer, glass)
        fixed += rubber + exterior.lip(outer, glass)
        bright += strip
    panes = {}
    for d in panels.DOORS:
        panes[d], opening[f"door_{d}"] = finish.split(opening[f"door_{d}"], lambda t: finish.GLASS in t[0])
        panes[d] = [(looks.glass["door"], [(p, n, uv[:2]) for p, n, uv in t]) for _, t in panes[d]]
        opening[f"door_{d}"] += finish.edging(skins[f"door_{d}"], looks.chrome) + inside.door(looks, d) + doors.on_door(looks, d, skins[f"door_{d}"])
    # What opens a door, the bonnet or the boot is a mesh of its own, because it lights up under the pointer.
    grips = {f"grip_scharf_door_{d}": exterior.handle(outer, d) for d in panels.DOORS}
    latches = {f"release_{d}": (f"scharf_door_{d}", inside.release(looks, -1 if d[1] == "l" else 1, d[0])) for d in panels.DOORS}
    latches |= {"catch_bonnet": ("scharf_bonnet", exterior.catch(outer)), "lock_boot": ("scharf_boot", exterior.lock(outer, skins["boot"]))}
    latches["dome_lamp"] = ("CarBody", body.take(body.dome))
    if not latches["dome_lamp"][1]:
        raise SystemExit("patch failed: front interior lamp")
    count = {n: len(t) for n, t in (tris | trim | opening).items()}
    expected = {"clutch": 1764, "brake": 1952, "throttle": 2072, "handbrake": 644,
                "key": 3848, "stick": 1434,
                "hazard": 510, "ac": 946, "rear": 834, "seat": 1158, "front_wiper": 814, "rear_fog": 600, "visor_l": 338, "visor_r": 338, **dict.fromkeys(WINDOWS, 1430),
                "bumper_strip": 1880, "bumper_strip_l": 1880, "bumper_strip_r": 1880, "spoiler": 3550,
                "bumper_f": 900, "bumper_r": 900}
    for n, want in expected.items():
        if not want * 0.7 < count[n] < want * 1.3:
            raise SystemExit(f"patch failed: {n} has {count[n]} triangles, expected about {want}")
    strips.nose(rubber_mat, trim)
    trim["spoiler"] = [(outer.black if "m_carpaint" in m else m, t) for m, t in trim["spoiler"]]       # the lower intake's bars
    trim["spoiler"] += strips.duct(looks.gap, trim["spoiler"])
    moulded = {"scharf_trim_bumper_f": [t for n in ("bumper_strip", "bumper_strip_l", "bumper_strip_r") for t in trim[n]], "scharf_trim_bumper_r": [t for b in rubber_line.values() for t in b]}
    trim["bumper_f"] = [t for n in ("bumper_f", *TRIM) for t in trim.pop(n)]
    trim["bumper_r"] = trim["bumper_r"] + moulded["scharf_trim_bumper_r"]
    for n in ends:
        trim[n] = panels.fine(trim[n], 9)

    # The manual's plate stays put; the gaiter moves with the stick, so that nothing comes apart.
    whole = tris.pop("stick")
    top = lambda t: max(p[2] for p, _, _ in t[1])
    plate = [t for t in whole if selector.BLACK not in t[0] and selector.SUEDE not in t[0] and top(t) < 45]
    gaiter = [t for t in whole if selector.BLACK in t[0]]
    stick = [t for t in whole if t not in plate and t not in gaiter]
    tris["key"] = controls.key(looks)
    tris |= controls.pedals(looks)
    tris["handbrake"], slot = controls.handbrake(looks)
    fixtures += slot

    mesh, props = {}, []

    def add(name, frame, func, rate, lo, hi, geometry, rest=0.0, x=0):
        mesh[f"{uid}_{name}"] = frames[frame].local(geometry, world, rest)
        return frames[frame].row(func, f"{uid}_{name}", rate, lo, hi, x)

    props += [
        add("handbrake", "handbrake", "parkingbrake", 16, 0, 1, tris["handbrake"], -6),
        add("stalk_turn", "turn", "scharf_turn", -7, -1, 1, tris["turn"]),
        add("stalk_wash", "wash", "scharf_wiper_stalk", -10, 0, 1, tris["wash"]),
        add("key", "key", "scharf_key", 1, 0, 90, tris["key"]),
    ]
    meter_rows, meters = instruments(uid, looks, world, frames, add, dials := cluster.build(dials))
    props.append(meter_rows.pop())                          # the peg that resets the trip counter stays in every car
    eagle = emblem(dae, main)
    main = steering(uid, main, mesh, looks, glow, eagle)
    for hand in ("h", "m", "s"):
        props.append(add(f"clock_{hand}", "clock", f"scharf_clock_{hand}", -1, 0, 360, hands[hand]))
    for n, ((x, y), on) in ROCKERS.items():
        if n in FIXED_ROCKERS:
            fixtures += turned_tris(tris[n], (x, y, ROCKER_Z), (1, 0, 0), -ROCKER_TIP if on else 0)
            continue
        func = "hazard_enabled" if n == "hazard" else f"scharf_sw_{n}"
        props.append(add(f"switch_{n}", n, func, ROCKER_TIP, 0, 1, tris[n], -ROCKER_TIP if on else 0))
    props += [add(f"switch_{n}", n, f"scharf_sw_{n}", 6, -1, 1, tris[n]) for n in WINDOWS]
    fixtures += tris["visor_l"] + tris["visor_r"]
    props.append(add("fan", "radiator_fan", "scharf_fan", 1, 0, 360, finish.fan(looks)))
    props += [add(f"knob_{n}", n, f"scharf_knob_{n}", -1, -180, 180, tris[n]) for n in KNOBS]

    row, pivot = wiper_row(main)
    axis = unit(WIPER_AXIS)
    frames["wiper"] = Frame(uid, "wiper", tuple(p + WIPER_LIFT * a for p, a in zip(pivot, axis)), axis, (-1, 0, 0))
    mesh[f"{uid}_wiper"] = frames["wiper"].local(exterior.wiper(outer), world)
    props.append(frames["wiper"].row("scharf_wiper", f"{uid}_wiper", -WIPER_SWEEP, 0, 1))
    main = main.replace(row[0], "", 1)
    main = exterior.no_fin(main, uid)
    foot, mast = exterior.aerial(outer)
    frames["aerial"] = Frame(uid, "aerial", world(exterior.MAST), (1, 0, 0), REARWARD)
    props.append(add("aerial", "aerial", "scharf_aerial", 1, -12, 12, mast))
    fixed += foot
    engine_side, bay_side, airway = bay.build(glow, looks, paint)
    flex = {f"{uid}_cassette": flap, f"{uid}_bay": bay_side, f"{uid}_dashboard": moulding, f"{uid}_inside": fixtures + head, f"{uid}_mirror_int": inner_glass}
    main = hang(main, frames.values(), props)
    main = clickable(uid, main, frames)
    # The outer sheet ahead of the cabin and behind it, in finer pieces: they can bend.
    painted = [r for r in range(len(body.rows)) if r not in body.gone and "_m_carpaint" in body.rows[r][1] and r not in body.tags]
    outside = {f"scharf_{n}": t for n, t in skins.items()} | {"CarBody": body.copy(painted)}
    above = [r for r in painted if min(body.pos[v][2] for v in body.corners[r]) > 112]
    plug, around = sunroof.cut(body.take(above), sunroof.HOLE)
    lining, fixed = sunroof.cut(fixed, sunroof.HOLE)
    if any(m != looks.headliner for m, _ in lining) or len(plug) < 4 or len(lining) < 4:
        raise SystemExit(f"patch failed: roof {len(plug)}, lining {len(lining)}")
    fixed += around
    metal = [r for r in range(len(body.rows)) if r not in body.gone and "_m_carpaint" in body.rows[r][1] and r not in body.tags
            and not -140 < sum(body.pos[v][1] for v in body.corners[r]) / 3 < 100]
    faces = [t for r in range(len(body.rows)) if r not in body.gone and body.pos[body.corners[r][0]][1] > 185 and min(body.pos[v][2] for v in body.corners[r]) > 38 for t in body.copy([r])]
    sheet = panels.fine(body.take(metal), 7)
    # The rest of the paint joins it, and all of it is knitted together without cracks.
    edges, fixed = finish.split(fixed, lambda t: "m_carpaint" in t[0])
    sheet = panels.knit(sheet + body.take([r for r in painted if r not in body.gone]) + edges)
    for n in ("bonnet", "boot"):
        opening[n] = panels.fine(opening[n], 8)
    # Behind the windscreen's pillars one saw the back of the outer sheet, that is the sky.
    mid = lambda t: [sum(p[i] for p, _, _ in t[1]) / 3 for i in range(3)]
    post = [t for t in sheet if abs(mid(t)[0]) > 55 and 16 < mid(t)[1] < 84 and 74 < mid(t)[2] < 114 and abs(sum(n[0] for _, n, _ in t[1])) > 0.9]
    if len(post) < 10:
        raise SystemExit(f"patch failed: windscreen pillars {len(post)}")
    behind_sheet = lambda some: [(looks.vinyl, [(tuple(c - 0.5 * k for c, k in zip(p, n)), tuple(-k for k in n), uv[:2]) for p, n, uv in reversed(t)]) for _, t in some]
    fixed += behind_sheet(post)
    for n in ("door_fl", "door_fr"):                        # and behind the corner of the door where the mirror sits
        opening[n] += behind_sheet([t for t in skins[n] if 46 < mid(t)[1] < 66 and mid(t)[2] > 74])
    wires = lighting.rear_heater(body, glow)
    estate = touring.build({"sheet": sheet, "fixed": fixed, "opening": opening, "skins": skins}, looks, outer, paint, wires[0][0])
    fixed += sheet
    main, zones = crumple.tune(main, body_nodes(main))
    main, hinged, lua = hinges.structure(uid, main, opening, world, insert_structure, anchors, body_nodes, finish.STRUTS)
    main, made = nets.structure(main, body_nodes(main), outside["CarBody"], faces + outside["CarBody"], world, insert_structure, anchors)
    for some in (lambda p: p[1] < 0, lambda p: p[1] > 0):
        part = {n: p for n, p in made.items() if some(p)}
        main = hinges.lighten(main, {"skin": (part, sum(nets.CORE_WEIGHT if "core" in n else nets.WEIGHT for n in part))}, body_nodes(main))
    for fixture, n in (("EFT_AERIAL0", "bonnet"), ("EFT_MIRROR1", "door_fr"), ("EFT_MIRROR2", "door_fl")):
        main = hinges.mount(main, uid, fixture, hinged[n].nodes, insert_structure)
    for fixture, many in (("EFT_GRILL4", (40, 110)), *((f"EFT_BUMPER_BAR{i}", (40, 110)) for i in range(6, 15))):
        main = nets.drop(main, uid, fixture, many)
    hung = {}
    main, boxes = nets.nose_boxes(main, body_nodes(main), made, front.surface, world, insert_structure, anchors)
    for n, some in boxes.items():
        main = hinges.lighten(main, {f"nose_{n}": (some, nets.NOSE_BOX["weight"] * len(some))}, body_nodes(main))
    behind_it = made | {k: p for some in boxes.values() for k, p in some.items()}
    for n in ends:
        main, hung[n] = nets.bumper(main, n, trim[n], body_nodes(main), world, insert_structure, anchors, behind_it)
    main = hinges.lighten(main, {"bumper_f": (hung["bumper_f"], nets.BUMPER["weight"] * len(hung["bumper_f"]))}, body_nodes(main))
    ends = hung
    main = hinges.mount(main, uid, "EFT_NUMBER_PLATE5", ends["bumper_f"], insert_structure, 6000, False)
    hosts = {f"side_{d}": hinged[f"door_{d}"].nodes for d in panels.DOORS}
    main, _ = breakaway(uid, main, {n: t for n, t in trim.items() if n not in ends}, world, hosts)
    main = fittings(uid, main, world, hinged, panes, looks, mesh)
    main, glazing, screen_mesh = windows(uid, main, world, hinged, panes, screens, wires, looks)
    main = handles(uid, main, hinged, looks)
    corners = {s: mirrors.corner(main, s) for s in side_mirrors}
    main = mirrors.section(main, [(f"{uid}_mirror_int", tuple(frames["mirror"].nodes()), *inner_view, "mirrorInteriorMiddle")])
    loose = [r for r in range(len(body.rows)) if r not in body.gone and "m_carpaint" not in body.rows[r][1] and nets.in_nose((body.rows[r][1], [(body.pos[v], 0, 0) for v in body.corners[r]]))]
    noses, fixed = nets.nose(fixed)
    for t in body.take(loose):
        noses[nets.unit_of(sum(p[0] for p, _, _ in t[1]) / 3)].append(t)
    # The exported lamp boxes' lids lay on top of the radiator panel.
    lower = lambda p: (p[0], p[1], p[2] - 0.6) if p[2] > 59 and p[1] < 207 else p
    # The rubber between bumper and nose lies further back: it came through the painted faces.
    shy = lambda p: (p[0], p[1] - 0.9, p[2]) if p[1] > 205 and p[2] < 41 else p
    noses = {n: [(m, [((lower if "mi_plastic" in m else shy)(p), *more) for p, *more in t]) if "mi_plastic" in m or m == outer.black else (m, t) for m, t in some] for n, some in noses.items()}
    flex[f"{uid}_openings"], behind_skin = nets.split(fixed, sheet)
    # The estate shares all of it but the tail.
    _, rest = nets.nose(estate.fixed)
    estate.skin, estate.inner = nets.split(rest + estate.sheet, estate.sheet)
    flex[f"{uid}_openings"], flex[f"{uid}_saloon_tail"], estate.skin = touring.shared(flex[f"{uid}_openings"], estate.skin + estate.close)
    behind_skin, saloon_inner, estate.inner = touring.shared(behind_skin, estate.inner)
    main, look, lower_lid = split_looks(uid, main, body, looks, opening, trim, grips)
    look["CarBody"] += bright
    mesh |= screen_mesh
    # An Ungeist's signs are parts of their own: other makers' cars go without.
    ornament = {}
    for n, low in (("bonnet", 60), ("boot", 62)):
        ornament[n], opening[n] = finish.split(opening[n], lambda t: "badge_custom" in t[0] and min(p[2] for p, _, _ in t[1]) > low)
        if not 200 < len(ornament[n]) < 9000:
            raise SystemExit(f"patch failed: eagle on the {n}, {len(ornament[n])}")
    stand = re.search(rf'^\s*(\["{uid}_efixturetype__eft_aerial0016".*\]),\n', main, re.M)
    if not stand:
        raise SystemExit("patch failed: stand of the ornament")
    main = main.replace(stand[0], "", 1)
    mesh |= flex | {f"{uid}_{n}": t for n, t in opening.items()} | {f"{uid}_trim_{n}": t for n, t in trim.items()}
    row = re.search(r'^(\s*)\["\w*_body0", \["CarBody"\], \[\], (\{"pos".*?\}\})\],$', main, re.M)
    rows = [f'["{n}", ["CarBody"], [], {row[2]}],' for n in flex]
    main = strips.fit(main, uid)
    mesh[f"{uid}_engine_dress"], mesh[f"{uid}_airway"] = engine_side, airway
    mesh[f"{uid}_inner"] = behind_skin
    mesh[f"{uid}_saloon_inner"] = saloon_inner
    mesh |= {f"{uid}_touring_tail": estate.skin, f"{uid}_touring_inner": estate.inner, f"{uid}_gate": estate.gate, f"{uid}_glass_gate": estate.glass, f"{uid}_gate_wires": estate.wires,
             f"{uid}_look_quarter": estate.bright} | {f"{uid}_glass_q{s}": t for s, t in estate.side.items()}
    rows += [f'["{uid}_{n}", ["{nets.GROUP}"], [], {row[2]}],' for n in ("inner", "saloon_inner")]
    rows = [r.replace('"CarBody"', f'"{nets.GROUP}"') if f'"{uid}_bay"' in r else r for r in rows]
    for n, some in noses.items():
        mesh[f"{uid}_nose_{n}"] = some
        rows.append(f'["{uid}_nose_{n}", ["scharf_nose_{n}"], [], {row[2]}],')
    rows += [f'["{uid}_{n}", ["scharf_{n}"], [], {row[2]}],' for n in opening]
    rows += [f'["{uid}_trim_{n}", ["scharf_trim_{n}"], [], {row[2]}],' for n in trim]
    for n, (group, tris_) in latches.items():
        mesh[f"{uid}_{n}"] = tris_
        rows.append(f'["{uid}_{n}", ["{group}"], [], {row[2]}],')
    for s, (glass, bezel, *_) in side_mirrors.items():
        mesh[f"{uid}_mirror_{s}"], mesh[f"{uid}_mirror_frame_{s}"] = glass, bezel
    rows += [finish.breaking_row(*g, row[2]) for g in glazing]
    main = main[:row.end()] + "".join(f"{row[1]}{r}" for r in rows) + main[row.end():]
    main, k = re.subn(rf'(\["{uid}_chassis1", \[)"CarBody"', rf'\1"{nets.GROUP}"', main)
    if k != 1:
        raise SystemExit("patch failed: chassis")
    grille = re.search(rf'^\s*(\["{uid}_efixturetype__eft_grill4\w*", .*\]),?\s*$\n', main, re.M)
    main = main.replace(grille[0], "", 1)
    grille_row = re.sub(r"\"[^\"]*EFT_GRILL4\"", '"scharf_nose_grille"', grille[1])
    new_front, fk = front.build(glow, looks, paint, *lamp_glass)
    sk = drawn.Looks(glow, looks, fk, paint)
    sk.wood = glow.plain("rear_walnut", diffuseMap="scharf_walnut_d.dds", normalMap="scharf_walnut_n.dds", diffuseColor=[0.80, 0.66, 0.54, 1], roughnessFactor=0.22, clearCoatFactor=1, clearCoatRoughnessFactor=0.05)
    fronts = old_front + behind, new_front + behind
    studies = drawn.rears(sk, look, lower_lid)
    kit = SimpleNamespace(uid=uid, glow=glow, looks=looks, world=world, Frame=Frame, props=accessories.prop_rows, strips=moulded,
                          sheets=livery.Sheets(outside | {"rear": screens["rear"]} | {f"scharf_trim_{n}": t for n, t in ends_of.items()}),
                          pedals=tris, chairs=chairs, seats={"seats": chairs_front, "seats_rear": rear_seats, "seats_sport": sport_seats}, buckle=buckle, pads=controls.PADS, hung=controls.HUNG, organ=controls.ORGAN, paint=paint, steer=mesh[f"{uid}_steering_wheel"])

    def at_work(extra, structure):
        kit.structure, kit.triggers = structure, triggers
        return duty.parts(kit, duty.Looks(glow, looks, extra, instruments_looks))

    def overhead(extra, structure):
        kit.structure = structure
        kit.triggers = lambda rows, links: triggers(rows, links)
        return sunroof.parts(kit, plug + lining, around)

    def in_town(extra, structure):
        """The other models and the tuners' cars."""
        kit.structure, kit.skins, kit.edge = structure, skins, outer.black
        kit.badge, kit.wooden = outer.badge, {"dashboard": moulding + dash_shells}
        extra.cars = editions.Looks(glow, looks, extra, instruments_looks)
        return editions.parts(kit, extra.cars)

    def on_gravel(extra, structure):
        """The cage ties the body's nodes to each other, the guard slides over stones."""
        kit.structure, shell = structure, body_nodes(main)
        kit.stiffen = lambda: accessories.braces(shell, [world(p) for p in rally.JOINTS], rally.TIES)
        kit.skid = lambda: accessories.skid(uid, [world(p) for p in rally.CORNERS], shell, anchors)
        return rally.parts(kit, rally.Looks(glow, looks, extra, glow.plain("rally_white", diffuseColor=[0.82, 0.82, 0.80, 1], roughnessFactor=0.38)))
    main, wheels = wheel_parts(uid, main)

    def dashboards(extra, structure):
        d, wood = dash_looks, extra.cars.wood["burr"]
        grey = glow.plain("study_vinyl", normalMap="scharf_grain_n.dds", diffuseColor=[0.195, 0.197, 0.203, 1], roughnessFactor=0.55)
        looks.repeat[grey] = looks.repeat[looks.vinyl]
        own = lambda mat=None: dash.radio(d, mat) + dash.light_switch(d, mat)
        return dashes.parts(kit, d, wood, {"standard": dash_shells + own(), "flowing": dashes.flowing(d, looks.suede, looks.nappa, grey) + own(), "long": dashes.long_panel(d, wood, looks.nappa) + own(d.gloss)})
    main, plate_on = front_plate(dae, main, uid, dy, dz)
    kit.faces, kit.eagle = sk, eagle
    kit.frames, kit.gate_step, kit.drums = frames, GATE_STEP, dials[3]
    kit.counters, kit.tied = {n: frames[n] for n in ("odo", "trip")}, lambda some: accessories.tied(some, body_nodes(main), anchors)
    kit.holders = lambda p: tuple(anchors(p, hinged["bonnet"].nodes))
    options, more, extra = accessories.parts(uid, glow, looks, paint, row[2], world, body_nodes(main), anchors, fronts, grille_row, [
        wheels, dial_parts(uid, meters["speed"], dials), at_work, on_gravel, overhead, in_town, lambda extra, structure: clusters.parts(kit, instruments_looks, extra.cars, (meter_rows, list(meters.values()), dials[0])), dashboards, lambda extra, structure: shifters.parts(kit, shifters.Looks(glow, looks, extra.cars), stick, controls.knob(stick, looks, inside.SHIFT)[0]), lambda extra, structure: facelift.parts(kit, extra.cars), lambda extra, structure: rennsport.parts(kit, extra.cars),
        lambda extra, structure: ([("scharf_dress", "standard", "G Engine", 0, [("engine_dress", "engine"), ("airway", "engine")], ""),
                                      ("scharf_dress", "turbo", "G Engine with Wolfrath Turbo", 0, [("engine_dress", "engine"), ("turbo", "engine")], "")], {f"{uid}_turbo": bay.turbo(glow, looks)}), lambda extra, structure: dirt.parts(kit), lambda extra, structure: tail.parts(kit, looks), lambda extra, structure: drawn.parts(kit, sk, eagle),
        lambda extra, structure: brands.parts(kit, brands.Looks(glow, paint, extra.cars, sk), ornament, stand[1], side_mirrors, corners, lambda rows: mirrors.table(main, rows)),
        lambda extra, structure: ([("scharf_plate_front", "standard", "Front Number Plate", 0, [("plate_front", "scharf_trim_bumper_f")], "")], {f"{uid}_plate_front": plate_on})])
    mesh |= more
    main, k = re.subn(r'(\["scharf_look", [^\n]*\n)', lambda m: m[1] + accessories.slots(uid), main, count=1)
    if k != 1:
        raise SystemExit("patch failed: parts menu")
    glow.lamps = lamps.lamp_materials(main, glow)
    own = lamps.tag(body, glow.lamps)
    main, around = lamps.sensors(lamps.beams(main), body_nodes(main), world, insert_structure)
    ahead = world((0, 200, 48))
    near = sorted(body_nodes(main).items(), key=lambda i: math.dist(i[1], ahead))
    cowl = sorted(body_nodes(main).items(), key=lambda i: math.dist(i[1], pivot))
    glow.corners = own, lamps.table(around, [n for n, _ in near[:6]], [n for n, _ in cowl[:6]])
    fresh = [m for m in glow.names() if m not in rename.values()] + sorted(f"{m}_{c}" for m, c in own)
    mesh = {n: looks.wrap([(rename.get(m, m), t) for m, t in g]) for n, g in mesh.items()}
    count |= {"crumple": zones, "dents": len(made), "old plate": plate_size, "old dashboard": old, "trim": added}
    looks.estate, looks.tools = estate, (world, anchors, insert_structure, hang, body_nodes, Frame)
    return body.write(rename, fresh), mesh, props, main, count, lua, (look, looks, row[2], skins, studies), (options, extra)


def wheel_pivot(main, dy, dz):
    """The exported steering wheel's pivot and the way it faces, in the body mesh's coordinates."""
    p = []
    for i in range(3):
        x, y, z = (float(c) for c in re.search(rf'\["\w+::EFT_INTERIOR_PROP_39_{i}", ([^,]+), ([^,]+), ([^,]+),', main).groups())
        p.append((-100 * x, -100 * (y - dy), 100 * (z - dz)))
    axis = unit(cross(tuple(a - b for a, b in zip(p[1], p[0])), tuple(a - b for a, b in zip(p[2], p[0]))))
    return p[0], axis if axis[1] < 0 else tuple(-c for c in axis)


def instruments(uid, looks, world, frames, add, dials):
    """Needles, counters and the reset peg. Clockwise is negative around an axis that points at the driver."""
    _, _, needles, drums, peg = dials
    meters = {}
    base = cluster.DIAL
    drive = {"speed": ("wheelspeed", -3.6 * cluster.FULL / cluster.FACES["standard"][0], 0, 100),
             "revs": ("scharf_revs", -cluster.PER_RPM, 0, cluster.TOP_RPM + 200),
             "fuel": ("scharf_fuel", -2 * cluster.SWING, 0, 1),
             "temp": ("scharf_temp", -2 * cluster.SWING / (cluster.HOT - cluster.COLD), cluster.COLD, cluster.HOT),
             "econ": ("scharf_econ", -2 * cluster.ECON_SWING / cluster.ECON_TOP, 0, cluster.ECON_TOP)}
    out = []
    for n, (func, rate, lo, hi) in drive.items():
        c, tris = needles[n]
        frames[f"dial_{n}"] = meters[n] = Frame(uid, f"dial_{n}", world(cluster.at(*c, base)), cluster.FACE, RIGHTWARD)
        row = add(f"needle_{n}", f"dial_{n}", func, rate, lo, hi, tris, -rate * lo)
        if n != "speed":                                    # comes with the scale it belongs to
            out.append(row)
    for n, (c, tris) in drums.items():                      # the next digit comes up from below; one axle for all wheels of a counter
        row = n.split("_")[0]
        if row not in frames:
            frames[row] = Frame(uid, row, world(cluster.at(cluster.MID, c[1], base - 0.10 - cluster.DRUM)), (1, 0, 0), UP)
        out.append(add(f"drum_{n}", row, f"scharf_{n}", 36, 0, 10, tris))
    frames["trip_reset"] = Frame(uid, "trip_reset", world(cluster.at(*cluster.RESET, cluster.BOARD + 1.0)), cluster.FACE, RIGHTWARD)
    out.append(add("trip_reset", "trip_reset", "scharf_sw_trip", 15, 0, 1, peg))
    for n in meters:
        del frames[f"dial_{n}"]                             # they come with the cluster
    return out, meters


def dial_parts(uid, frame, dials):
    """The big dials' printing as a part: how far the speedometer reaches and where the red zone begins."""
    table, mesh = [], {}
    for n, (fastest, red) in cluster.FACES.items():
        mesh[f"{uid}_dials_{n}"] = dials[1][n]
        rate = -3.6 * cluster.FULL / fastest
        row = frame.row("wheelspeed", f"{uid}_needle_speed", rate, 0, (fastest + 8) / 3.6)
        table.append(("scharf_dials", n, f"{fastest} km/h, Red from {red}", 0, [(f"dials_{n}", "CarBody")], accessories.prop_rows([row])))
    return lambda extra, structure: (table, mesh)


def front_plate(dae, main, uid, dy, dz):
    """The front number plate hung on three nodes of its own, and the game did not show it. It becomes a part that sits on the bumper."""
    row = re.search(rf'^\s*\["({uid}_efixturetype__eft_number_plate5\w*)", \[[^\]]*\], \[\], \{{"pos":\{{"x":([^,]+), "y":([^,]+), "z":([^}}]+)\}}.*\n', main, re.M)
    if not row:
        raise SystemExit("patch failed: front number plate")
    x, y, z = (float(v) for v in row.groups()[1:])
    off = (-100 * x, -100 * (y - dy), 100 * (z - dz))
    tris = [(m, [(tuple(a + b for a, b in zip(p, off)), n, uv) for p, n, uv in t]) for m, t in black_edition.triangles(dae, row[1])]
    if not any("numberplate" in m for m, _ in tris) or not 20 < off[2] < 35:
        raise SystemExit(f"patch failed: front number plate at {off}")
    return main.replace(row[0], "", 1), tris


def emblem(dae, main):
    """The eagle of the exported wheel, flat around the middle of its own disc. It was a part of its own, on other nodes than the wheel, and slipped in and out of it."""
    name = re.search(r'\["steering", "(\w*eft_badge_text_prop_\d+)"', main)[1]
    name = re.search(r"eft_badge_text_prop_\d+", name)[0]
    at = dae.index(f'{name}-lib"')
    geo = dae[dae.rindex("<geometry", 0, at):dae.index("</geometry>", at)]
    read = lambda what, n: (lambda f: [tuple(map(float, f[i:i + n])) for i in range(0, len(f), n)])(re.search(rf'-{what}-array"[^>]*>([^<]*)<', geo)[1].split())
    pos, nor, uv = read("POSITION", 3), read("Normal0", 3), read("UV0", 2)
    size = float(re.search(rf'<node name="\w*{name}".*?<matrix[^>]*>([\d.]+)', dae, re.S)[1])
    block = re.search(r'material="([^"]+)">.*?<p>([^<]*)</p>', geo, re.S)
    idx = list(map(int, block[2].split()))
    rows = [(tuple(size * c for c in pos[a]), nor[b], uv[c]) for a, b, c in zip(idx[::4], idx[1::4], idx[2::4])]
    return [(block[1], rows[i:i + 3]) for i in range(0, len(rows), 3)]


def steering(uid, main, mesh, looks, glow, eagle):
    """The new wheel turns on the exported one's pivot; the exported needles go."""
    mesh[f"{uid}_steering_wheel"] = wheel.build(looks, eagle)
    looks.spoke = glow.plain("spoke", diffuseColor=[0.36, 0.36, 0.37, 1], roughnessFactor=0.38, metallicFactor=0.85)
    mesh[f"{uid}_sport_wheel"] = wheel.sport(looks, eagle)
    lay = lambda u, z, h: wheel.at(u, z, h)                  # other makers' signs, flat like the eagle
    sign = drawn.ring(looks.chrome, lay, 0, 0, 2.45, (0, 1, 0), 0.0)
    shield = drawn.crest(SimpleNamespace(chrome=looks.chrome, slate=glow.plain("wheel_shield", diffuseColor=[0.028, 0.050, 0.115, 1], roughnessFactor=0.28)), lay, 0, 0.15, 0.56, (0, 1, 0), 0.0)
    plain = copy.copy(looks)
    plain.nappa = looks.vinyl
    mesh[f"{uid}_four_wheel"], mesh[f"{uid}_ornias_l_wheel"] = wheel.four(looks, shield), wheel.four(plain, sign)
    mesh[f"{uid}_ornias_s_wheel"] = wheel.sport(looks, sign)
    main, a = re.subn(r'(\["steering", )"\w*eft_interior_prop_\d+"', rf'\1"{uid}_steering_wheel"', main)
    main, b = re.subn(r'^\s*\["(?:wheelspeed|rpm)", "\w*eft_interior_prop_\d+",.*\n', "", main, flags=re.M)
    if (a, b) != (1, 2):
        raise SystemExit(f"patch failed: steering wheel {a}, needles {b}")
    return main


def wheel_parts(uid, main):
    """The steering wheel becomes a part: the standard one with its emblem, or a sport wheel."""
    rows = re.findall(r'^\s*\["steering", .*\],?\n', main, re.M)
    if len(rows) != 2:
        raise SystemExit(f"patch failed: steering wheel rows {len(rows)}")
    for r in rows:
        main = main.replace(r, "", 1)
    head = accessories.prop_rows([]).replace("\t\t],\n", "")
    first = next(r for r in rows if f"{uid}_steering_wheel" in r)
    table = [("scharf_wheel", "standard", "Standard Wheel with Airbag", 0, [], head + first + "\t\t],\n"),
             ("scharf_wheel", "sport", "Three-Spoke Sport Wheel", 240, [], '\t\t"scharfWheel": {"airbag":false},\n' + head + first.replace("_steering_wheel", "_sport_wheel") + "\t\t],\n")]
    table.append(("scharf_wheel", "rennsport", "Rennsport Wheel with Airbag", 320, [], head + first.replace("_steering_wheel", "_rennsport_wheel") + "\t\t],\n"))
    table.append(("scharf_wheel", "four", "Test 2: Four-Spoke Wheel with Airbag", 0, [], head + first.replace("_steering_wheel", "_four_wheel") + "\t\t],\n"))
    table.append(("scharf_wheel", "ornias_l", "Ornias 200L: Four-Spoke Wheel", 0, [], head + first.replace("_steering_wheel", "_ornias_l_wheel") + "\t\t],\n"))
    table.append(("scharf_wheel", "ornias_s", "Ornias 200STX: Sport Wheel", 0, [], '\t\t"scharfWheel": {"airbag":false},\n' + head + first.replace("_steering_wheel", "_ornias_s_wheel") + "\t\t],\n"))
    return main, lambda extra, structure: (table, {})


def fittings(uid, main, world, hinged, panes, looks, mesh):
    """Door glass, gas struts and small lamps: each on its own pivot, on the panel or the body it belongs to."""
    frames, hosts, props = [], {}, []

    def frame(name, origin, axis, across, host=None):
        f = Frame(uid, name, world(origin), axis, across)
        frames.append(f)
        hosts[f.name] = host
        return f

    def add(name, f, func, rate, lo, hi, tris, **options):
        mesh[f"{uid}_{name}"] = f.local(tris, world)
        props.append(f.row(func, f"{uid}_{name}", rate, lo, hi))
        props[-1][-1].update(options)
    for d, tris in panes.items():
        origin, side = finish.glass_axis(tris, d[0])
        f = frame(f"glass_{d}", origin, (0, -side, side * finish.GLASS_LEAN[d[0]]), UP, hinged[f"door_{d}"].nodes)
        add(f"glass_{d}", f, f"scharf_glass_{d}", finish.GLASS_TRAVEL[d[0]], 0, 1, finish.both_sides(looks, tris), deformGroup=f"scharf_glass_{d}")
    for n in (n for n in panels.NAMES if n in finish.STRUTS):
        foot, head = finish.STRUTS[n]
        pairs = {side: tuple(frame(f"strut_{n}_{side}_{what}", (s * at[0], *at[1:]), (0, 1, 0), (1, 0, 0), host) for what, at, host in (("tube", foot, None), ("rod", head, hinged[n].nodes)))
                 for side, s in (("l", -1), ("r", 1))}
        some, rows = finish.strut_props(uid, f"strut_{n}", f"scharf_gone_{n}", pairs, finish.struts(looks, n), world)
        mesh.update(some)
        props += rows
    for name, at in finish.DOME.items():
        spot = frame(f"dome_{name}", at, UP, REARWARD).nodes()
        props.append(finish.lamp("scharf_dome", spot, 3.4, 0.55))
        if name == "front":
            looks.dome_switch = spot
    props.append(finish.lamp("scharf_boot_light", frame("boot_lamp", (0, -181, 75), UP, REARWARD).nodes(), 1.6, 0.12))
    for i, s in enumerate((-1, 1)):
        f = frame(f"plate_lamp_{i}", (s * finish.PLATE_LAMPS, -244.5, 56), UP, REARWARD, hinged["boot"].nodes)
        props.append(finish.lamp("taillight_filament", f.nodes(), 0.45, 0.03))
    looks.levers = {}
    for d in panes:                                         # what is clicked to open a door from the seats
        s = -1 if d[1] == "l" else 1
        y, z = inside.LEVER[d[0]]
        looks.levers[d] = frame(f"lever_{d}", (s * (inside.POCKET - 1.5), y, z), (0, 1, 0), UP, hinged[f"door_{d}"].nodes).nodes()
    return hang(main, frames, props, hosts)


def windows(uid, main, world, hinged, panes, screens, wires, looks):
    """Beams that notice a bent window frame, and what the glass turns into."""
    rows = []
    for d in panes:
        g = f"scharf_door_{d}"
        corner = [f"{g}_{k}" for k in "chef"]
        rows += finish.fuses([(a, b) for i, a in enumerate(corner) for b in corner[i + 1:]], f"scharf_glass_{d}")
    shell = body_nodes(main)
    mesh, glazing = {}, []
    for n, tris in screens.items():
        pts = [p for _, t in tris for p, _, _ in t]
        corners = [world(max(pts, key=lambda p: s * p[0] + 1.4 * u * p[2])) for s in (-1, 1) for u in (-1, 1)]
        rows += finish.fuses(finish.across(corners, shell), f"scharf_glass_{n}")
        mesh[f"{uid}_glass_{n}"] = tris
        glazing.append((f"{uid}_glass_{n}", f"scharf_glass_{n}", looks.glass[n], looks.cracked if n == "windscreen" else looks.gone))
    mesh[f"{uid}_heater_wires"] = wires
    glazing.append((f"{uid}_heater_wires", "scharf_glass_rear", wires[0][0], looks.gone))
    return insert_structure(main, [], rows), glazing, mesh


LENSES = ("fixtureglass_brakelight_009", "fixtureglass_indicatorlight_005", "fixtureglass_reversinglight_007")


def split_looks(uid, main, body, looks, opening, trim, grips):
    """Chrome and tail lamp glasses go into their own meshes, so that a trim package can swap them."""
    left = [r for r, m in body.tags.items() if m == looks.chrome and r not in body.gone]
    look = {"CarBody": body.take(left)}
    look["lens"] = body.take([r for r in range(len(body.rows)) if r not in body.gone and any(m in body.rows[r][1] for m in LENSES)
                              and body.pos[body.corners[r][0]][1] < -200])
    look["lampframe"] = body.take([r for r in body.select((-90, -245, 28), (90, -200, 64), "_mi_plastic_matte") if r not in body.gone])
    if len(look["lampframe"]) < 1000:
        raise SystemExit("patch failed: tail lamp frames")
    # Everything else that makes this rear: bulbs and bowls behind the glass, the recess with the plate, its lamps, the sheet around it.
    look["tail"] = body.take([r for r in body.select((-73, -245, 40), (73, -233.5, 58.5), "") if r not in body.gone and re.search("fixture|plastic", body.rows[r][1]) and r not in body.tags])
    ledge = [r for r in body.select((-41, -245, 47.9), (41, -239, 49.4), "_m_carpaint") if r not in body.gone and r not in body.tags]     # of the shut line, behind the lamp's frame
    look["tail"] += body.take(ledge)
    low = lambda t: max(p[2] for p, _, _ in t[1]) < 62.6 and max(p[1] for p, _, _ in t[1]) < -235
    look["plate"], opening["boot"] = finish.split(opening["boot"], lambda t: low(t) and bool(re.search("numberplate|plate_lamp|mi_plastic_matte_black", t[0])) or t[0] in (looks.dark, looks.plate_lamp) and low(t)
                                                       or t[0] == looks.gap and max(p[2] for p, _, _ in t[1]) < 50.5)
    painted, opening["boot"] = finish.split(opening["boot"], lambda t: "paint" in t[0] and min(p[1] for p, _, _ in t[1]) < -234)
    ledges, painted = finish.split(painted, lambda t: 48 < min(p[2] for p, _, _ in t[1]) and max(p[2] for p, _, _ in t[1]) < 49.3)     # of the old shut line
    look["plate"] += ledges
    for f in (lambda p: 62.6 - p[2], lambda p: 36.6 - abs(p[0])):
        painted, rest = panels.clip(painted, f)
        opening["boot"] += rest
    look["plate"] += painted
    if len(look["tail"]) < 1500 or len(look["plate"]) < 900 or len(painted) < 100:
        raise SystemExit(f"patch failed: the rear {len(look['tail'])}, {len(look['plate'])}, {len(painted)}")
    for prefix, group in (("scharf_", opening), ("scharf_trim_", trim)):
        for n in group:
            bright, group[n] = finish.split(group[n], lambda t: t[0] == looks.chrome)
            if bright:
                look[f"{prefix}{n}"] = bright
    look |= grips
    main, k = re.subn(r'(\["Camso_FuelTank",[^\n]*\n)', lambda m: f'{m[1]}\t\t\t["scharf_look", "scharf_look_standard_{uid}", "Trim Package", {{"coreSlot":true}}],\n',
                      main, count=1)
    if k != 1 or not look["lens"]:
        raise SystemExit("patch failed: trim package")
    return main, look, painted


def clickable(uid, main, frames):
    """Switches that can be clicked. Balls around the pivots, so nothing depends on how a box is measured."""
    zero = {"x": 0, "y": 0, "z": 0}
    rockers_ = [n for n in ROCKERS if n not in FIXED_ROCKERS]
    size = {**dict.fromkeys(rockers_, 0.017), **dict.fromkeys(WINDOWS, 0.012), **dict.fromkeys(KNOBS, 0.016), "handbrake": 0.03, "trip_reset": 0.012, "cassette": 0.022}
    # "mesh" is what lights up under the pointer: always the thing itself, never the panel it sits in.
    mesh = {**{n: f"{uid}_switch_{n}" for n in (*rockers_, *WINDOWS)}, **{n: f"{uid}_knob_{n}" for n in KNOBS},
            "handbrake": f"{uid}_handbrake", "trip_reset": f"{uid}_trip_reset", "cassette": f"{uid}_cassette"}
    rows = [[f"scharf_{n}", *frames[n].nodes(), "sphere", r, zero, zero, zero, zero, {"mesh": mesh[n]}] for n, r in size.items()]
    links = [[f"scharf_{n}", "action0", f"scharf_{n}"] for n in size]
    return main.replace('"electrics"', triggers(rows, links) + '"electrics"', 1)


def triggers(rows, links):
    """What can be clicked, and which action each click starts."""
    out, head = "", ["id", "idRef:", "idX:", "idY:", "type", "size", "baseRotation", "rotation", "translation", "baseTranslation"]
    for section, top, body in (("triggers2", head, rows), ("triggerEventLinks2", ["triggerId:triggers2", "triggerInput", "inputAction"], links)):
        out += f'"{section}": [\n' + "".join(f"\t\t\t{json.dumps(r)},\n" for r in [top, *body]) + "\t\t],\n\n\t\t"
    return out


def handles(uid, main, hinged, looks):
    """Doors, bonnet and boot open where their handle, badge or lock is; the doors from inside too."""
    zero = {"x": 0, "y": 0, "z": 0}
    rows, links = [], []
    for n, h in hinged.items():
        others = h.hinges
        shown = (f"look_grip_scharf_{n}", f"release_{n[5:]}") if n.startswith("door") else ("catch_bonnet" if n == "bonnet" else "lock_boot",)
        for i, node in enumerate([h.handle] + ([h.handle + "i"] if n.startswith("door") else [])):
            at = list(looks.levers[n[5:]]) if i else [node, *others]
            rows.append([f"scharf_{n}_{i}", *at, "sphere", 0.055 if i else 0.07, zero, zero, zero, zero, {"mesh": f"{uid}_{shown[i]}"}])
            links.append([f"scharf_{n}_{i}", "action0", f"scharf_{n}"])
    rows.append(["scharf_dome", *looks.dome_switch, "sphere", 0.05, zero, zero, zero, zero, {"mesh": f"{uid}_dome_lamp"}])
    links.append(["scharf_dome", "action0", "scharf_dome"])
    for section, new in (("triggers2", rows), ("triggerEventLinks2", links)):
        at = main.index("\n", main.index("[", main.index(f'"{section}": [') + len(section) + 5)) + 1
        main = main[:at] + "".join(f"\t\t\t{json.dumps(r)},\n" for r in new) + main[at:]
    return main


def panel_materials(uid, glow):
    """Plain body paint and black plastic."""
    def body(short, wanted):
        return next(m for m, v in sorted(glow.old.items()) if re.fullmatch(rf"material_\d+_{short}_{uid}", m)
                    and "opacityMap" not in v["Stages"][0] and wanted in v["Stages"][0])
    return (body("m_carpaint", "instanceDiffuse"), body("mp_plastic_inst", "diffuseColor"))


PANEL_TITLES = {"door_fl": "Door, front left", "door_fr": "Door, front right", "door_rl": "Door, rear left",
                "door_rr": "Door, rear right", "bonnet": "Bonnet", "boot": "Boot"}


BUMPER = {"weight": 0.45, "spring": 60000, "deform": 3000, "strength": 9000}
STRIP = {"weight": 0.15, "spring": 60000, "deform": 1000, "strength": 4500}


def panel_actions():
    call = lambda f, a="": f"controller.getControllerSafe('scharfPanels').{f}({a})"
    acts = {f"scharf_{n}": (t, call("toggle", f"'{n}'")) for n, t in PANEL_TITLES.items()}
    acts["scharf_all_panels"] = ("Doors, bonnet and boot together", call("toggleAll"))
    acts["scharf_belts"] = ("Seat belts", "controller.getControllerSafe('scharfSafety').belts()")
    acts["scharf_tape"] = ("Cassette", "controller.getControllerSafe('scharfSafety').tape()")
    acts["scharf_all_windows"] = ("All windows", "controller.getControllerSafe('scharfCabin').allWindows()")
    return {n: {"order": 50 + i, "title": t, "desc": "Open or close", "onDown": do} for i, (n, (t, do)) in enumerate(acts.items())}


def interactions():
    """What the clicks do, in the form of BeamNG's interaction maps."""
    call = lambda f, *a: f"controller.getControllerSafe('scharfCabin').{f}({', '.join(a)})"
    acts = {"hazard": ("Hazard lights", "electrics.toggle_warn_signal()"),
            "handbrake": ("Handbrake", "input.toggleEvent('parkingbrake')"),
            "front_wiper": ("Windscreen wiper", call("cycleWipers")), "trip_reset": ("Reset trip counter", call("resetTrip")),
            "computer": ("On-board computer", call("nextMode"))}
    acts |= {n: (t, call("press", f"'{n}'")) for n, t in (("rear_fog", "Rear fog lamps"), ("dome", "Interior light"), ("sunroof", "Sunroof"))}
    acts |= {n: (t, call("turnKnob", f"'{n}'")) for n, t in (("volume", "Radio"),)}
    safe = lambda f, a="": f"controller.getControllerSafe('scharfSafety').{f}({a})"
    acts |= {"belt_l": ("Seat belt, driver", safe("belt", "'l'")), "belt_r": ("Seat belt, passenger", safe("belt", "'r'")), "cassette": ("Cassette", safe("tape"))}
    acts["lights"] = ("Light switch", "electrics.toggle_lights()")
    out = {f"scharf_{n}": {"order": 10 + i, "title": t, "desc": t, "onDown": do} for i, (n, (t, do)) in enumerate(acts.items())}
    for i, n in enumerate(WINDOWS):
        title = f"Window switch {n[-2:].upper()}"
        out[f"scharf_{n}"] = {"order": 30 + i, "title": title, "desc": "One press runs the window, the next one stops it",
                              "onDown": call("window", f"'{n}'", "true"), "onUp": call("window", f"'{n}'", "false")}
    return {"fileversion": 2, "actions": out | panel_actions()}


def breakaway(uid, main, trim, world, hosts, hold=STRIP):
    """Eight nodes around each piece, tied to the body or a door with beams that all let go together."""
    shell = body_nodes(main)
    nodes, beams, made = [], [], {}
    for n, tris in trim.items():
        points = [world(p) for _, t in tris for p, _, _ in t]
        lo, hi = ([f(p[i] for p in points) for i in range(3)] for f in (min, max))
        group = f"scharf_trim_{n}"
        corner = {f"{group}_{i}": tuple((lo, hi)[i >> k & 1][k] for k in range(3)) for i in range(8)}
        nodes += [f'\t\t\t{{"group":"{group}"}},']
        nodes += [f'\t\t\t["{k}", {", ".join(f"{c:.6f}" for c in p)}, {{  }}],' for k, p in corner.items()]
        made[n] = corner
        names = list(corner)
        beams += ['\t\t\t{"beamStrength":"FLT_MAX"}, {"beamDeform":10000}, {"breakGroup":""}, {"breakGroupType":0}, {"beamSpring":20000,"beamDamp":20},']
        beams += [f'\t\t\t["{a}", "{b}", {{  }}],' for i, a in enumerate(names) for b in names[i + 1:]]
        beams += [f'\t\t\t{{"beamStrength":{hold["strength"]}}}, {{"beamDeform":{hold["deform"]}}}, {{"breakGroup":"{group}_bg"}}, {{"beamSpring":{hold["spring"]},"beamDamp":20}},']
        beams += [f'\t\t\t["{k}", "{s}", {{  }}],' for k, p in corner.items() for s in anchors(p, hosts.get(n, shell))[:4]]
    return insert_structure(main, [f'\t\t\t{{"selfCollision":false}}, {{"nodeWeight":{hold["weight"]}}},', *nodes, '\t\t\t{"group":""},'],
                            [*beams, '\t\t\t{"breakGroup":""},']), made


def anchors(p, shell, many=3):
    """Nearby body nodes that hold a point firmly in every direction."""
    near = sorted(shell, key=lambda s: math.dist(shell[s], p))[:30]
    ways = {s: unit(tuple(a - b for a, b in zip(shell[s], p))) for s in near}
    chosen = near[:1]
    while len(chosen) < many:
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


def hang(main, frames, props, hosts={}):
    """Add the pivot nodes, tie them to the nearest nodes of their host or the body, and add the props."""
    shell, nodes, beams = body_nodes(main), [], []
    for f in frames:
        points = f.nodes()
        names = list(points)
        nodes += [f'\t\t\t["{n}", {", ".join(f"{c:.6f}" for c in p)}, {{ "collision":false }}],' for n, p in points.items()]
        beams += [f'\t\t\t["{a}", "{b}", {{  }}],' for a, b in ((names[0], names[1]), (names[0], names[2]), (names[1], names[2]))]
        beams += [f'\t\t\t["{n}", "{s}", {{  }}],' for n, p in points.items() for s in anchors(p, hosts.get(f.name) or shell, 6 if "glass" in f.name else 3)]
    main = insert_structure(main, ['\t\t\t{"group":""}, {"selfCollision":false}, {"nodeWeight":0.05},', *nodes],
                            ['\t\t\t{"beamStrength":"FLT_MAX"}, {"beamDeform":10000}, {"breakGroup":""}, '
                             '{"breakGroupType":0}, {"beamSpring":10000,"beamDamp":15},', *beams])
    at = main.index("\n", main.index('["func"', main.index('"props": ['))) + 1
    return main[:at] + "".join(f"\t\t\t{json.dumps(p)},\n" for p in props) + main[at:]
