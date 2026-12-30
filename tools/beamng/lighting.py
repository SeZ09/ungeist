"""Lamps that fade, a dashboard that lights up, warning lamps, displays and the rear window heater.

Coordinates are the body mesh's own (centimetres, x right, y forward, z up).
"""
import copy
import re

from selector import Shape
from vectors import cross, dot, unit

ORANGE = [0.85, 0.27, 0.035]        # dashboard lighting
RED, GREEN, BLUE, AMBER = [1, 0.03, 0.02], [0.05, 0.9, 0.12], [0.05, 0.2, 1], [1, 0.4, 0.03]

# Values that follow a bulb's glow: name, what drives it, how fast it warms up.
FILAMENTS = [("lowbeam_filament", "lowbeam", 10), ("highbeam_filament", "highbeam", 10),
             ("taillight_filament", "lowhighbeam", 10), ("brakelight_filament", "brakelights", 12),
             ("reverselight_filament", "reverse", 10), ("signal_L_filament", "signal_L", 15),
             ("signal_R_filament", "signal_R", 15), ("hazard_filament", "hazard", 15)]
BEAMS = {"lowbeam": "lowbeam", "highbeam": "highbeam", "lowhighbeam": "taillight", "brake": "brakelight",
         "reverse": "reverselight", "signal_L": "signal_L", "signal_R": "signal_R"}

# Everything that is printed or painted in the cabin and should glow with the lights on.
LIT = ("0red2", "m_paintedsteel_white", "master_whitemat", "mi_plastic_matte_white", "m_castalloy_custompaint")

# name: (box low, box high, colour)
WARNINGS = {
    "high":    ((-48.9, 68.6, 74.0), (-46.4, 69.6, 75.6), BLUE),
    "low":     ((-48.9, 67.7, 72.2), (-46.4, 68.6, 73.8), GREEN),
    "bulb":    ((-48.9, 66.7, 70.0), (-46.2, 67.6, 71.9), AMBER),
    "temp":    ((-16.6, 69.5, 75.8), (-14.6, 70.2, 77.0), RED),
    "oil":     ((-16.6, 68.8, 74.3), (-14.6, 69.4, 75.2), RED),
    "stop":    ((-16.6, 67.9, 72.5), (-14.6, 68.4, 73.4), RED),
    "brake":   ((-16.6, 67.0, 70.7), (-14.6, 67.5, 71.6), RED),
    "battery": ((-16.6, 66.2, 69.2), (-14.6, 66.7, 70.1), RED),
    "left":    ((-40.2, 70.0, 76.6), (-37.0, 70.9, 78.1), GREEN),
    "right":   ((-26.1, 70.0, 76.6), (-22.9, 70.9, 78.1), GREEN),
}
STRIPS = (((-49.5, 65.5, 67.0), (-46.0, 71.5, 79.0)), ((-17.2, 65.5, 67.0), (-13.0, 71.5, 79.0)))

SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "4": "fgbc", "8": "abcdefg", "9": "abcdfg", "F": "aefg", "C": "adef"}
SEGMENT = {"a": ((0, 1), (0.5, 1)), "b": ((0.5, 1), (0.5, 0.5)), "c": ((0.5, 0.5), (0.5, 0)), "d": ((0, 0), (0.5, 0)),
           "e": ((0, 0), (0, 0.5)), "f": ((0, 0.5), (0, 1)), "g": ((0, 0.5), (0.5, 0.5))}


def name(uid, what):
    return f"scharf_{what}_{uid}"


def fade(text, uid):
    """Lamps glow up and die down instead of snapping. Uses the game's own bulb smoothing (0.34 and later)."""
    def glow(m):
        key, row = m[1], m[0]
        intense = re.search(r'"on_intense":"([^"]+)"', row)[1]
        on = re.search(r'"on":"([^"]+)"', row)[1]
        old = set(re.findall(r'"(\w+)":[\d.]+', re.search(r'"simpleFunction":\{([^}]*)\}', row)[1]))
        if "headlight_006" in key:                          # clock glass
            fn = {"taillight": 1}
        elif old == {"lowbeam", "highbeam"}:
            fn = {"lowbeam": 1, "highbeam": 1}
        elif old == {"lowhighbeam", "brake"}:
            fn, on = {"taillight": 0.28, "brakelight": 1}, intense
        else:
            fn = {BEAMS.get(o, o): 1 for o in old}
        fn = ",".join(f'"{f}_filament":{v}' for f, v in fn.items())
        return (f'"{key}":{{"simpleFunction":{{{fn}}}, "off":"{key}_off", "on":"{on}", '
                f'"materialEmissiveScaling":{{"on_max":1}}}}')
    text, n = re.subn(r'"(material_\d+_\w+?)":\{"simpleFunction":\{[^}]*\},[^}]*\}', glow, text)

    def beam(m):
        return f'["{BEAMS[m[1]]}_filament", "SPOTLIGHT"{m[2]}, "lightScaling":{{}} }}]'
    text, k = re.subn(r'\["(\w+)", "SPOTLIGHT"(.*)\}\s*\]', beam, text)
    values = ",\n".join(f'\t\t\t\t["{f}", "electrics.{src} * electrics.electricalLoadCoef", 0]' for f, src, _ in FILAMENTS)
    smooth = ",\n".join(f'\t\t\t\t["{f}", "temporalNonLinear", [{r}, {r}]]' for f, _, r in FILAMENTS)
    section = ('"electrics": {\n\t\t\t"customValues": [\n\t\t\t\t["electricsName", "electricsFunction", "electricsDefault"],\n'
               f'{values}\n\t\t\t],\n\t\t\t"smoothers": [\n\t\t\t\t["electricsName", "smootherType", "params"],\n{smooth}\n\t\t\t]\n\t\t}},\n\n\t\t')
    return text.replace('"glowMap"', section + '"glowMap"', 1), n, k


class Glow:
    """Collects the materials that switch on, and writes them into the glow map and the material file."""

    def __init__(self, uid, materials):
        self.uid, self.old, self.rows, self.new = uid, materials, {}, {}
        self.full = {}
        for m in materials:
            short = re.sub(rf"^material_\d+_|_{uid}$", "", m)
            self.full.setdefault(short, m)

    def add(self, what, base, function, emissive, scale=1, **stage):
        """base: an existing material's short name, or None for plain plastic"""
        off = copy.deepcopy(self.old[self.full[base or "mi_plastic_matte_black"]])
        off["Stages"][0].update(stage)
        key = name(self.uid, what)
        for state in ("off", "on"):
            mat = copy.deepcopy(off)
            mat["name"] = mat["mapTo"] = f"{key}_{state}"
            if state == "on":
                mat["Stages"][0].update({"emissiveFactor": emissive, "glow": True})
            self.new[f"{key}_{state}"] = mat
        self.rows[key] = {"simpleFunction": function, "off": f"{key}_off", "on": f"{key}_on",
                          "materialEmissiveScaling": {"on_max": scale}}
        return key

    def names(self):
        """Materials as the meshes name them."""
        return [*self.rows, *(m for m in self.new if not re.search(r"_(off|on)$", m))]

    def plain(self, what, base="mi_plastic_matte_black", **stage):
        key = name(self.uid, what)
        mat = copy.deepcopy(self.old[self.full[base]])
        mat["name"] = mat["mapTo"] = key
        mat["Stages"][0].update(stage)
        self.new[key] = mat
        return key


def dashboard(body, glow):
    """Give every warning lamp its own material, and let the lettering light up. Returns the renamed materials."""
    dark = {"diffuseColor": [0.03, 0.03, 0.032, 1]}
    count = {}
    for lamp, (lo, hi, colour) in WARNINGS.items():
        turn = lamp in ("left", "right")
        rows = body.select(lo, hi, "m_carpaint" if turn else "m_paintedsteel_white")
        count[lamp] = len(rows)
        look = {"diffuseColor": [0.02, 0.05, 0.025, 1]} if turn else {"diffuseColor": [0.10, 0.10, 0.10, 1]}
        body.tag(rows, glow.add(f"lamp_{lamp}", None, {f"scharf_lamp_{lamp}": 1}, colour, **look))
    lens = glow.plain("lens", roughnessFactor=0.15, **dark)
    strips = [r for box in STRIPS for r in body.select(*box, "m_carpaint")]
    body.tag(strips, lens)
    body.tag(body.select((-10, 50, 50), (12, 65, 65), "old_screen"), glow.plain("screen", roughnessFactor=0.1, **dark))
    count["strips"] = len(strips)
    if min(count.values()) < 2:
        raise SystemExit(f"patch failed: warning lamps {count}")
    return {glow.full[short]: glow.add(f"lit_{short}", short, {"taillight_filament": 1}, ORANGE) for short in LIT}, count


def displays(glow):
    """Digits on the radio and heater screens; they come on with the ignition."""
    tris = []
    for what, text, corner, up, height, left in (
            ("radio", "F 98.4", (-0.292, 60.535, 60.784), (0, 0.512, 0.999), 0.62, 1.3),
            ("climate", "21*C", (-1.608, 57.306, 53.693), (0, 0.446, 0.870), 0.55, 1.6)):
        size = unit(up)
        normal = unit(cross((1, 0, 0), size))
        lift = 0.03
        margin = (dot(up, size) - height) / 2
        at = lambda u, v: tuple(c + u * (i == 0) + v * s + lift * n
                                for i, (c, s, n) in enumerate(zip(corner, size, normal)))
        mat = glow.add(what, None, {f"scharf_{what}": 1}, [0.95, 0.36, 0.05], diffuseColor=[0.04, 0.036, 0.034, 1])
        s, x, pen = Shape(), left, 0.075

        def bar(u0, v0, u1, v1):
            s.quad(mat, at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1), [normal] * 4)
        for c in text:
            if c == ".":
                bar(x, margin, x + pen * 1.4, margin + pen * 1.4)
                x += 0.22
            elif c == "*":
                bar(x, margin + height - 0.2, x + 0.16, margin + height - 0.04)
                x += 0.3
            elif c != " ":
                for a, b in (SEGMENT[k] for k in SEGMENTS[c]):
                    u = sorted((x + a[0] * height, x + b[0] * height))
                    v = sorted((margin + a[1] * (height - pen), margin + b[1] * (height - pen)))
                    bar(u[0], v[0], u[1] + pen, v[1] + pen)
                x += height * 0.5 + 0.24
            else:
                x += 0.4
        tris += s.tris
    return tris


def rear_heater(body, glow, lines=13):
    """Heating wires on the inside of the rear window."""
    up = (0, 0.848, 0.530)                  # up the slope of the glass
    out = (0, -0.530, 0.848)
    glass = [[(p[0], dot(p, up), dot(p, out)) for p in (body.pos[v] for v in body.corners[r])]
             for r in body.select((-66, -185, 80), (66, -120, 116), "cp_windows")]
    if not 100 < len(glass) < 180:
        raise SystemExit(f"patch failed: rear window {len(glass)}")

    def height(x, s):
        for a, b, c in glass:
            d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(d) < 1e-9:
                continue
            u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (s - a[1])) / d
            v = ((b[0] - a[0]) * (s - a[1]) - (x - a[0]) * (b[1] - a[1])) / d
            if u >= -1e-6 and v >= -1e-6 and u + v <= 1 + 1e-6:
                return a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2])

    def span(x):
        """Lower and upper edge of the glass at x."""
        cut = [a[1] + (x - a[0]) / (b[0] - a[0]) * (b[1] - a[1]) for t in glass
               for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])) if min(a[0], b[0]) <= x <= max(a[0], b[0]) and a[0] != b[0]]
        return min(cut), max(cut)
    mat = glow.plain("heater_wire", diffuseColor=[0.23, 0.075, 0.028, 1], roughnessFactor=0.6)
    shape = Shape()

    def point(x, s):
        h = height(x, s) - 0.25             # just inside
        return tuple((x if i == 0 else 0) + s * up[i] + h * out[i] for i in range(3))

    def strip(ends, wide):
        """ends: list of (x, slope) along the middle of the strip"""
        flat = wide[0] == 0
        for a, b in zip(ends, ends[1:]):
            q = [point(a[0] - wide[0], a[1] - wide[1]), point(b[0] - wide[0], b[1] - wide[1]),
                 point(b[0] + wide[0], b[1] + wide[1]), point(a[0] + wide[0], a[1] + wide[1])]
            shape.quad(mat, *(q if flat else q[::-1]))
    low, high = 0.14, 0.86
    edge = lambda t: 55.0 - 6.5 * t
    at = lambda x, t: span(x)[0] + t * (span(x)[1] - span(x)[0])
    for i in range(lines):
        t = low + (high - low) * i / (lines - 1)
        xs = [edge(t) * (k / 16 - 1) for k in range(33)]
        strip([(x, at(x, t)) for x in xs], (0, 0.07))
    for side in (-1, 1):
        ts = [low - 0.01 + (high - low + 0.02) * k / 12 for k in range(13)]
        strip([(side * edge(t), at(side * edge(t), t)) for t in ts], (0.35, 0))
    return shape.tris
