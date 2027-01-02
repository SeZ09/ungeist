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
             ("signal_R_filament", "signal_R", 15), ("hazard_filament", "hazard", 15), ("fog_filament", "fog", 9)]
BEAMS = {"lowbeam": "lowbeam", "highbeam": "highbeam", "lowhighbeam": "taillight", "brake": "brakelight",
         "reverse": "reverselight", "rearfog": "rearfog", "signal_L": "signal_L", "signal_R": "signal_R"}

# Everything that is printed or painted in the cabin and should glow with the lights on.
LIT = ("0red2", "m_paintedsteel_white", "master_whitemat", "mi_plastic_matte_white", "m_castalloy_custompaint")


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
            fn, on = {"taillight": 0.28, "brakelight": 1, "rearfog": 0.9}, intense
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

    def show(self, what, function, there, gone):
        """A material that is one existing material while a value is set, and another one (glass_gone) otherwise."""
        key = name(self.uid, what)
        self.rows[key] = {"simpleFunction": {function: 1}, "off": gone, "on": there}
        return key

    def steps(self, what, function, gone, some, much):
        """A material with three looks: nothing at 0, one up to 0.5, another one above."""
        key = name(self.uid, what)
        self.rows[key] = {"simpleFunction": {function: 1}, "off": gone, "on": some, "on_intense": much}
        return key

    def names(self):
        """Materials as the meshes name them."""
        return [*self.rows, *(m for m in self.new if not re.search(r"_(off|on)$", m))]

    def plain(self, what, base="mi_plastic_matte_black", **stage):
        key = name(self.uid, what)
        mat = copy.deepcopy(self.old[self.full[base]])
        mat["name"] = mat["mapTo"] = key
        mat["Stages"][0].update(stage)
        if "opacityMap" in stage:                           # drawn for our own parts, which have one layout; the export's mask uses a second
            mat["Stages"][0].pop("opacityMapUseUV", None)
        self.new[key] = mat
        return key


def dashboard(body, glow):
    """Let the lettering light up. Returns the renamed materials."""
    return {glow.full[short]: glow.add(f"lit_{short}", short, {"taillight_filament": 1}, ORANGE) for short in LIT}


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
    edge = lambda t: 61.5 - 10.2 * t
    at = lambda x, t: span(x)[0] + t * (span(x)[1] - span(x)[0])
    for i in range(lines):
        t = low + (high - low) * i / (lines - 1)
        xs = [edge(t) * (k / 16 - 1) for k in range(33)]
        strip([(x, at(x, t)) for x in xs], (0, 0.07))
    for side in (-1, 1):
        ts = [low - 0.01 + (high - low + 0.02) * k / 12 for k in range(13)]
        strip([(side * edge(t), at(side * edge(t), t)) for t in ts], (0.35, 0))
    return shape.tris
