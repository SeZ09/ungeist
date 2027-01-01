"""The engine bay: a cast cam cover, ignition, air filter, hoses, brake servo, bottles and wiring.

Coordinates are the body mesh's (centimetres, x right, y forward, z up). The engine itself is Automation's; its small
intake box, which sat in front of the fan, goes, and the parts around it are built here.
"""
import math
import re

import panels
import solid
from dash import Panel
from solid import case, circle, hose, lathe, loft, rounded
from vectors import cross, unit

COVER = (-6.4, 6.4, 85.9, 147.6)                            # cam cover: x and y
FOOT, TOP = 42.7, 48.4
PLUGS = [91.0 + 9.85 * i for i in range(6)]
RUNNERS = [93.7 + 9.85 * i for i in range(6)]
FAN = (-0.9, 171.6, 34.5)
FIREWALL = 102.0
WHERE = re.compile(r'"(\w+_engine0)", \["engine"\], \[\], \{"pos":\{"x":(-?[\d.e+-]+), "y":(-?[\d.e+-]+), "z":(-?[\d.e+-]+)\}, "rot":\{[^}]*"z":-90\}, "scale":\{"x":([\d.]+)')


class Looks:
    def __init__(self, glow, looks):
        plain = glow.plain
        self.alloy = plain("bay_alloy", diffuseColor=[0.46, 0.465, 0.475, 1], roughnessFactor=0.48, metallicFactor=0.85)
        Looks.metal = self.alloy                            # the type plates are made elsewhere
        self.black = plain("bay_black", diffuseColor=[0.022, 0.022, 0.023, 1], roughnessFactor=0.48)
        self.rubber = plain("bay_rubber", diffuseColor=[0.016, 0.016, 0.016, 1], roughnessFactor=0.72)
        self.zinc = plain("bay_zinc", diffuseColor=[0.52, 0.46, 0.27, 1], roughnessFactor=0.32, metallicFactor=0.9)
        self.milky = plain("bay_milky", diffuseColor=[0.70, 0.70, 0.62, 1], roughnessFactor=0.42)
        self.coolant = plain("bay_coolant", diffuseColor=[0.10, 0.34, 0.30, 1], roughnessFactor=0.42)
        self.yellow = plain("bay_yellow", diffuseColor=[0.75, 0.50, 0.03, 1], roughnessFactor=0.45)
        self.blue = plain("bay_blue", diffuseColor=[0.03, 0.10, 0.36, 1], roughnessFactor=0.45)
        self.paper = plain("bay_paper", diffuseColor=[0.80, 0.80, 0.78, 1], roughnessFactor=0.5)
        self.red, self.steel, self.chrome, self.fins = looks.red, looks.steel, looks.chrome, looks.fins


def bare(dae, main_engine):
    """Take the old cam cover, its cap and the small intake box out of the engine's mesh."""
    m = WHERE.search(main_engine)
    if not m:
        raise SystemExit("patch failed: engine position")
    y0, z0, k = -100 * float(m[3]), 100 * float(m[4]) - 53.0039, float(m[5])
    start = dae.index(f'<geometry id="{m[1]}')
    end = dae.index("</geometry>", start)
    geo, gone = dae[start:end], {}
    P = [float(c) for c in re.search(r'<float_array id="[^"]*-POSITION-array"[^>]*>([^<]*)<', geo)[1].split()]

    def drop(name, y, z):
        return (re.search(r"_10[234]_", name) or y > 153.6 and re.search(r"_108_|_114_", name) or y > 153.8 and re.search(r"_106_|_113_", name))

    def block(b):
        v, step, keep = b[4].split(), b[3].count("<input"), []
        for t in range(0, len(v), 3 * step):
            at = [3 * int(v[t + i * step]) for i in range(3)]
            y, z = y0 + k * min(P[i] for i in at), z0 + k * sum(P[i + 2] for i in at) / 3
            if drop(b[2], y, z):
                gone[b[2]] = gone.get(b[2], 0) + 1
            else:
                keep.append(" ".join(v[t:t + 3 * step]))
        return f'<triangles count="{len(keep)}" material="{b[2]}">{b[3]}<p>{" ".join(keep)}</p></triangles>' if keep else ""
    geo = re.sub(r'<triangles count="(\d+)" material="([^"]+)">(.*?)<p>([^<]*)</p>\s*</triangles>', block, geo, flags=re.S)
    if not 4500 < sum(gone.values()) < 6500:
        raise SystemExit(f"patch failed: engine parts {gone}")
    dae = dae[:start] + geo + dae[end:]
    # The exported tail pipe tip.
    dae, n = re.subn(r'<triangles count="768" material="[^"]*mi_metal_anodized_02_medium[^"]*">.*?</triangles>', "", dae, flags=re.S)
    if n != 1:
        raise SystemExit(f"patch failed: tail pipe {n}")
    return dae, sum(gone.values())


def paint(materials, uid):
    """Cast iron, cast alloy and rubber instead of the export's blue, red and white."""
    for short, stage in (("105_m_carpaint", dict(diffuseColor=[0.44, 0.445, 0.455, 1], roughnessFactor=0.5, metallicFactor=0.85, clearCoatFactor=0)),
                         ("107_m_castalloy_inst", dict(diffuseColor=[0.42, 0.425, 0.435, 1], roughnessFactor=0.55, metallicFactor=0.85)),
                         ("101_mi_castironblocksandheads", dict(diffuseColor=[0.075, 0.074, 0.073, 1], roughnessFactor=0.62, metallicFactor=0.2))):
        materials[f"material_{short}_{uid}"]["Stages"][0].update(stage)


# ---------------------------------------------------------------- on the engine

def cover(k):
    """Cam cover: cast alloy with cooling ribs beside a flat band that carries the name."""
    x0, x1, y0, y1 = COVER
    line = [(6.4, FOOT), (6.4, FOOT + 0.9), (5.7, FOOT + 1.1), (5.7, FOOT + 2.4), (5.45, FOOT + 3.6), (4.9, FOOT + 4.5), (4.2, TOP - 0.7)]
    for x in (3.95, 3.15):                                  # ribs
        line += [(x, TOP - 0.7), (x - 0.06, TOP), (x - 0.34, TOP), (x - 0.40, TOP - 0.7)]
    line += [(2.3, TOP - 0.7), (2.15, TOP - 0.25)]
    line = line + [(-x, z) for x, z in line[::-1]]
    shrink = lambda s: [(x * (1 - 0.35 * s), FOOT + (z - FOOT) * (1 - 0.30 * s)) for x, z in line]
    ring = lambda y, s: [(x, y, z) for x, z in shrink(s)]
    rings = [ring(y1, 1), ring(y1, 0.45), ring(y1 - 0.5, 0.12), ring(y1 - 1.4, 0), ring(y0 + 1.4, 0), ring(y0 + 0.5, 0.12), ring(y0, 0.45), ring(y0, 1)]
    out = loft(k.alloy, rings, closed=False, smooth=False)
    for y, d in ((y1, 1), (y0, -1)):
        pts = ring(y, 1)
        out += solid.flat(k.alloy, (pts if d < 0 else pts[::-1])[::1], (0, d, 0))
    for y in (y0 + 3.2, y0 + 17, y0 + 31, y0 + 45, y1 - 3.2):      # nuts on the flange
        for s in (-1, 1):
            out += lathe(k.zinc, (s * 6.05, y, FOOT + 0.9), (0, 0, 1), [(0.52, 0), (0.52, 0.12), (0.36, 0.12), (0.36, 0.55), (0, 0.55)], 6)
    top = Panel((0, (y0 + y1) / 2 - 3.5, TOP - 0.25), (0, -1, 0), (1, 0, 0))
    out += solid.raised(k.alloy, top.text(k.alloy, "UNGEIST", -4.5, 0, 2.6, 0.42, 0.22, gap=.34), top.n, 0.22)
    out += solid.raised(k.alloy, top.text(k.alloy, "G20", 18.5, 0, 1.7, 0.28, 0.22, gap=.34), top.n, 0.22)
    cap = (0, y1 - 5.6, TOP - 0.3)
    out += lathe(k.black, cap, (0, 0, 1), [(2.5, 0), (2.5, 0.35), (2.2, 0.45), (2.2, 1.35), (1.95, 1.6), None, (1.95, 1.6), (0, 1.6)], 28)
    for i in range(14):                                     # grip
        a = 2 * math.pi * i / 14
        at = [cap[0] + 2.2 * math.cos(a), cap[1] + 2.2 * math.sin(a)]
        out += panels.box(k.black, (at[0] - 0.16, at[1] - 0.16, cap[2] + 0.45), (at[0] + 0.16, at[1] + 0.16, cap[2] + 1.45))
    lid = Panel((0, cap[1], cap[2] + 1.62), (0, -1, 0), (1, 0, 0))
    return out + lid.pen(k.paper, [(-1.0, -0.45), (-0.5, 0.1), (0.7, 0.1), (0.9, -0.35), (-1.0, -0.45)], 0.12, 0)


def ignition(k):
    """Distributor on the front end of the camshaft, six leads in a holder, plug boots."""
    c = (0.0, 147.6, 44.6)
    out = lathe(k.alloy, c, (0, 1, 0), [(3.4, 0), (3.4, 1.2), None, (3.4, 1.2), (3.1, 1.3)], 28)
    out += lathe(k.black, c, (0, 1, 0), [(3.25, 1.3), (3.25, 3.2), (2.6, 4.6), None, (2.6, 4.6), (0, 4.6)], 28)
    towers = [(c[0] + 1.75 * math.cos(math.radians(a)), c[2] + 1.75 * math.sin(math.radians(a))) for a in range(30, 390, 60)]
    for x, z in [*towers, (c[0], c[2])]:
        out += lathe(k.black, (x, c[1] + 4.4, z), (0, 1, 0), [(0.52, 0), (0.48, 1.0), (0.42, 1.5), (0, 1.5)], 10)
    order = sorted(range(6), key=lambda i: towers[i][1] - towers[i][0] * 0.2, reverse=True)
    for n, i in enumerate(order):                           # the highest tower feeds the farthest cylinder
        x, z = towers[i]
        y, lane = PLUGS[n], (-7.0 - 0.72 * (n % 2), 45.9 - 0.62 * (n // 2) + 0.3)
        path = [(x, c[1] + 5.7, z), (x - 1.0, c[1] + 7.0, z + 0.3), (-4.6 - 0.35 * n, c[1] + 6.2, lane[1] + 0.8), (lane[0], c[1] + 2.0, lane[1])]
        path += [(lane[0], a, lane[1]) for a in (135, 120, 105) if a > y + 9] + [(lane[0], y + 4.5, lane[1]), (-8.0, y + 1.2, 45.0), (-7.6, y, 43.7)]
        out += hose(k.rubber, path, 0.34, 7, 4)
        out += lathe(k.black, (-6.3, y, 41.9), unit((-0.55, 0, 0.85)), [(0.62, -0.6), (0.62, 1.4), (0.78, 1.5), (0.78, 2.0), (0.45, 2.3), (0, 2.3)], 12)
    for y in (100.5, 120.2, 139.9):                         # clips that hold the leads
        out += case(k.black, (-8.35, y - 0.45, 44.0), (-6.0, y + 0.45, 47.0), 0.2, 0.15, 2)
    return out


def injection(k):
    """Wiring to the injectors, throttle, dipstick, thermostat housing."""
    out = hose(k.rubber, [(9.4, 86.5, 45.4), (9.4, 100, 45.6), (9.4, 120, 45.6), (9.4, 140, 45.6), (10.2, 146.5, 44.6), (12.0, 149.0, 42.6)], 0.62, 10, 5)
    for y in RUNNERS:
        out += hose(k.rubber, [(9.4, y + 3.2, 45.6), (10.0, y + 2.2, 45.0), (10.9, y + 1.0, 43.6), (11.1, y + 0.6, 42.0)], 0.28, 6, 3)
        out += case(k.black, (10.3, y - 0.3, 41.2), (11.9, y + 1.5, 42.6), 0.25, 0.15, 2)
    # Fuel rail with its pressure regulator.
    out += hose(k.zinc, [(11.6, 88.5, 43.4), (11.6, 118, 43.4), (11.6, 146.0, 43.4)], 0.42, 8, 2)
    out += lathe(k.zinc, (11.6, 88.8, 43.4), (0, -1, 0), [(0.6, 0), (1.35, 0.3), (1.35, 1.0), (1.05, 1.2), (1.05, 2.0), (0, 2.0)], 16)
    # Dipstick.
    out += hose(k.steel, [(-10.3, 146.6, 20), (-10.0, 146.8, 32), (-9.7, 147.0, 44.5)], 0.38, 8, 3)
    out += lathe(k.yellow, (-9.7, 147.0, 44.3), (0, 0, 1), [(0.5, 0), (0.5, 0.9), (0.3, 1.1), (0, 1.1)], 10)
    loop = [(-9.7 + 1.05 * math.cos(a), 147.0, 46.4 + 1.05 * math.sin(a)) for a in (2 * math.pi * i / 16 - math.pi / 2 for i in range(17))]
    out += hose(k.yellow, loop, 0.17, 6, 1)
    out += lathe(k.alloy, (-6.8, 149.6, 38.0), unit((-0.35, 1, 0.12)), [(2.9, -1.2), (2.9, 0.4), (2.2, 0.8), (1.75, 1.0), (1.75, 3.0)], 20)
    return out + lathe(k.alloy, (11.0, 150.0, 32.5), (0, 1, 0), [(2.4, -1.0), (2.4, 0.4), (1.75, 0.8), (1.75, 2.6)], 20)


# ---------------------------------------------------------------- on the body

def clamp(k, at, way, r):
    way = unit(way)
    screw = tuple(c + (r + 0.35) * u for c, u in zip(at, solid.across(way)[0]))
    return (lathe(k.zinc, at, way, [(r, -0.45), (r + 0.13, -0.45), (r + 0.13, 0.45), (r, 0.45)], 22)
            + lathe(k.zinc, screw, solid.across(way)[1], [(0, -0.7), (0.3, -0.7), (0.3, 0.7), (0, 0.7)], 8))


def cooling(k):
    """Radiator with tanks, a shroud around the fan, and the hoses."""
    out = panels.box(k.fins, (-28, 181.6, 25), (28, 185.2, 53)) + case(k.black, (-30, 180.6, 52.6), (30, 185.8, 57.4), 2.2, 1.0)
    out += case(k.black, (-30, 180.8, 21.8), (30, 185.6, 25.4), 1.8, 0.9)
    for s in (-1, 1):
        out += panels.box(k.black, (min(s * 28, s * 30.4), 181, 23), (max(s * 28, s * 30.4), 185.6, 55))
    x, y, z = FAN
    wide = Panel((0, 178.6, 0), (-1, 0, 0), (0, 0, 1))      # faces the engine
    hole = circle(-x, z, 14.6, 48)
    out += wide.plate(k.black, rounded(-25.5, 18.6, 25.5, 54, 1.5, 3), [hole], 0)
    at = lambda r, d: [(x + r * math.cos(a), d, z + r * math.sin(a)) for a in (2 * math.pi * i / 48 for i in range(48))]
    out += loft(k.black, [at(14.6, 178.6), at(14.6, 170.6), at(15.0, 170.6), at(15.0, 178.6)][::-1]) + loft(k.black, [at(14.55, 170.6), at(14.55, 178.6)])
    for a, b in (((-25.5, 18.6), (25.5, 18.6)), ((25.5, 54), (-25.5, 54)), ((-25.5, 54), (-25.5, 18.6)), ((25.5, 18.6), (25.5, 54))):
        out += panels.face(k.black, (a[0], 178.6, a[1]), (b[0], 178.6, b[1]), (b[0], 181.6, b[1]), (a[0], 181.6, a[1]))
    top = [(-7.6, 152.3, 38.3), (-9.6, 157.5, 40.0), (-15.5, 164.5, 45.8), (-20.6, 171.5, 50.6), (-22.0, 177.0, 53.4), (-22.0, 180.8, 54.6)]
    low = [(11.0, 152.2, 32.5), (12.6, 156.5, 31.0), (17.6, 163.0, 25.4), (21.5, 171.0, 22.6), (23.0, 176.5, 23.2), (23.0, 181.0, 23.6)]
    for path, ends in ((top, ((-0.35, 1, 0.12), (0, 1, 0.2))), (low, ((0.1, 1, -0.05), (0, 1, 0.05)))):
        out += hose(k.rubber, path, 2.0, 18, 7)
        out += clamp(k, solid.curve(path, 7)[2], ends[0], 2.0) + clamp(k, solid.curve(path, 7)[-3], ends[1], 2.0)
    # Expansion tank, seamed around the middle, with the coolant showing through its lower half.
    lo, hi = (-37.6, 135.0, 40.0), (-26.6, 151.5, 55.0)
    out += case(k.coolant, lo, (hi[0], hi[1], 47.6), 2.2, 1.0) + case(k.milky, (lo[0], lo[1], 46.4), hi, 2.2, 1.4)
    out += case(k.milky, (lo[0] - 0.35, lo[1] - 0.35, 48.0), (hi[0] + 0.35, hi[1] + 0.35, 48.7), 2.4, 0.2)
    out += lathe(k.blue, (-32.0, 143.2, 54.9), (0, 0, 1), [(2.7, 0), (2.7, 1.7), (2.4, 2.0), None, (2.4, 2.0), (0, 2.0)], 12)
    out += hose(k.rubber, [(-28.5, 151.2, 52.6), (-27.5, 157, 53.6), (-27.0, 168, 55.0), (-27.0, 177, 55.6), (-26.5, 181.5, 55.8)], 0.6, 9, 5)
    out += hose(k.rubber, [(-28.6, 151.0, 42.0), (-26.0, 157, 38), (-24.6, 166, 31), (-24.4, 175, 26), (-24.4, 181.2, 24.2)], 0.95, 10, 5)
    for i, x in enumerate((14.2, 17.4)):                    # heater
        path = [(x, FIREWALL - 0.5, 61.5), (x - 0.2, 106.5, 60.6), (x - 1.6, 112.0, 54.0), (12.4 + 1.9 * i - 1.6, 115.0, 47.4), (11.4 + 1.9 * i - 1.6, 117.0, 44.4)]
        out += hose(k.rubber, path, 0.95, 12, 6) + clamp(k, (x, 103.3, 61.4), (0, 1, 0), 0.95)
    return out


def air(k):
    """Filter housing with clips and snorkel, air flow meter, bellows to the throttle."""
    lo, hi = (22.6, 150.0, 31.0), (36.2, 175.0, 49.6)
    out = case(k.black, lo, (hi[0], hi[1], 41.6), 1.6, 0.8) + case(k.black, (lo[0] - 0.6, lo[1] - 0.6, 41.4), (hi[0] + 0.6, hi[1] + 0.6, 42.8), 1.9, 0.35)
    out += case(k.black, (lo[0], lo[1], 42.6), hi, 1.6, 1.3)
    for i in range(5):                                      # ribs on the lid
        y = 153.4 + 4.55 * i
        out += case(k.black, (24.4, y - 0.4, 49.0), (34.4, y + 0.4, 50.2), 0.3, 0.2, 2)
    for y in (154.5, 170.5):                                # spring clips
        for x in (lo[0] - 0.95, hi[0] + 0.45):
            out += case(k.zinc, (x, y - 0.8, 39.0), (x + 0.5, y + 0.8, 45.2), 0.15, 0.15, 2)
    label = Panel((29.4, 175.05, 46.0), (-1, 0, 0), (0, 0, 1))
    out += label.face(k.paper, [(-5, -1.8), (5, -1.8), (5, 1.8), (-5, 1.8)], 0.02) + label.text(k.black, "UNGEIST", 0, 0.3, 1.3, 0.22, 0.05)
    out += hose(k.black, [(33.0, 173.0, 45.5), (34.6, 178.0, 46.0), (37.4, 183.0, 46.0), (39.6, 188.5, 45.5)], 2.7, 18, 6)
    meter = case(k.alloy, (17.6, 159.0, 36.0), (22.8, 167.2, 43.4), 0.8, 0.5) + case(k.black, (17.9, 159.3, 43.0), (22.5, 166.9, 44.8), 0.7, 0.4)
    return out + meter


def bellows(k):
    """From the air flow meter to the throttle. An engine with a turbo draws its air another way."""
    path = [(15.7, 152.6, 38.4), (15.6, 155.2, 38.5), (15.2, 158.6, 38.9), (14.7, 162.0, 39.4), (15.6, 163.6, 39.6), (17.9, 163.4, 39.7)]
    return hose(k.rubber, path, 2.75, 22, 5, ribs=0.45) + clamp(k, (15.7, 153.1, 38.4), (0, 1, 0), 3.05)


def snail(mat, centre, way, inner, thin, thick, out, turn=1, sides=14, steps=30):
    """The spiral housing of a turbocharger: a tube that grows on its way round the axis and leaves it straight. out: how far."""
    u, v = (0, 0, 1), cross((0, 0, 1), way)
    rings = []
    for i in range(steps + 1):
        a, r = 2 * math.pi * 0.93 * i / steps * turn, thin + (thick - thin) * i / steps
        ray = tuple(math.cos(a) * p + math.sin(a) * q for p, q in zip(u, v))
        mid = tuple(c + (inner + r) * d for c, d in zip(centre, ray))
        rings.append((mid, ray, r))
    a = 2 * math.pi * 0.93 * turn
    ahead = tuple(turn * (-math.sin(a) * p + math.cos(a) * q) for p, q in zip(u, v))
    rings.append((tuple(m + out * d for m, d in zip(rings[-1][0], ahead)), rings[-1][1], thick))
    mouth = rings[-1][0]
    tube = [[tuple(m + r * (math.cos(b) * d + math.sin(b) * w) for m, d, w in zip(mid, ray, way)) for b in (2 * math.pi * j / sides * turn for j in range(sides))] for mid, ray, r in rings]
    return loft(mat, tube) + solid.disc(mat, tube[-1]) + solid.disc(mat, tube[0][::-1]), mouth, ahead


def turbo(glow, looks):
    """Wolfrath's conversion: the turbocharger over the manifold, air from the filter across the front, boost over the cam cover."""
    k = Looks(glow, looks)
    iron = glow.plain("turbo_iron", diffuseColor=[0.15, 0.105, 0.08, 1], roughnessFactor=0.78, metallicFactor=0.35)
    pipe = glow.plain("turbo_pipe", diffuseColor=[0.66, 0.67, 0.69, 1], roughnessFactor=0.22, metallicFactor=1.0)
    x, z, back = -17.6, 46.6, (0, -1, 0)
    at = lambda y: (x, y, z)
    # Turbine: spiral on a foot on the manifold, outlet to the rear and down.
    out, _, _ = snail(iron, at(126.6), (0, 1, 0), 2.6, 1.2, 2.3, 1.5, 1)
    out += lathe(iron, at(129.2), back, [(0, 0), (3.6, 0), (3.9, 0.8), (3.9, 4.4), (3.1, 5.4), (3.1, 7.0), (4.3, 7.0), (4.3, 8.0), (2.9, 8.0)], 28)
    out += solid.hose(iron, [(-15.2, 127.0, 42.6), (-14.4, 127.2, 39.4), (-13.0, 127.4, 36.0)], 2.1, 16, 4)
    out += case(iron, (-18.6, 123.8, 41.0), (-11.6, 130.2, 42.3), 0.8, 0.2)
    down = [(x, 121.4, z), (x - 1.0, 117.6, z - 0.6), (x - 3.4, 113.8, z - 5), (x - 4.0, 112.0, z - 13), (x - 2.0, 110.0, z - 24), (x + 1.0, 104.0, z - 32)]
    out += hose(iron, down, 2.7, 18, 7)
    # Bearing housing with its oil pipe and return.
    out += lathe(iron, at(129.0), (0, 1, 0), [(3.2, 0), (2.3, 0.6), (2.3, 3.4), (3.4, 4.0), (3.4, 4.6)], 24)
    out += hose(k.steel, [(x, 131.0, z + 2.2), (x, 131.2, z + 4.6), (x + 4.0, 132.4, z + 5.0), (x + 7.4, 134.0, z + 1.2), (-8.6, 135.0, 41.0)], 0.35, 8, 5)
    out += hose(k.rubber, [(x, 131.0, z - 2.1), (x + 0.4, 131.4, z - 8), (x + 3.0, 132.0, z - 16)], 0.9, 10, 4)
    # Compressor: spiral, inlet to the front.
    spiral, mouth, ahead = snail(k.alloy, at(135.8), (0, 1, 0), 3.0, 0.9, 1.9, 2.2, -1)
    out += spiral + lathe(k.alloy, at(133.4), (0, 1, 0), [(0, 0), (4.6, 0), (4.9, 0.5), (4.9, 1.2), (4.2, 2.0), (4.2, 3.6), (3.0, 4.6), (2.7, 5.0), (2.7, 7.6), (2.2, 7.6), (2.0, 5.0), (0, 4.6)], 32)
    # Wastegate: a can on a bracket with its rod and hose.
    c = (x - 5.6, 134.6, z - 4.8)
    out += lathe(k.zinc, c, back, [(0, -1.8), (1.9, -1.6), (2.1, -0.3), (2.3, -0.2), (2.3, 0.2), (2.1, 0.3), (1.7, 1.9), (0.5, 2.1), (0.5, 2.6)], 20)
    out += hose(k.steel, [(c[0], c[1] - 2.4, c[2]), (c[0] + 0.3, 127.0, c[2]), (c[0] + 0.8, 123.4, c[2] + 0.4)], 0.25, 6, 2)
    out += hose(k.rubber, [(c[0], c[1] + 1.6, c[2]), (c[0], 138.6, c[2] + 1.0), (x - 4.0, 138.4, z - 1.0)], 0.35, 7, 4)
    # Boost pipe over the cam cover and down to the plenum.
    first = tuple(m + 2.4 * a for m, a in zip(mouth, ahead))
    over = [mouth, first, (-7.0, 138.4, 51.6), (2.0, 138.6, 51.8), (10.0, 139.6, 51.2), (15.0, 141.2, 49.0), (16.4, 142.0, 45.2), (16.4, 142.0, 42.6)]
    out += hose(pipe, over, 2.1, 20, 7) + hose(k.rubber, [over[0], first, tuple(f + 2.2 * a for f, a in zip(first, ahead))], 2.45, 20, 3)
    out += clamp(k, first, ahead, 2.5) + lathe(k.alloy, (16.4, 142.0, 42.0), (0, 0, 1), [(3.6, 0), (3.6, 2.2), (2.5, 2.8), (2.5, 4.0)], 24) + clamp(k, (16.4, 142.0, 45.2), (0, 0, 1), 2.55)
    # The old way in is closed.
    out += lathe(k.alloy, (15.7, 152.4, 38.4), (0, 1, 0), [(3.0, -0.6), (3.0, 0.8), (2.7, 1.1), (0, 1.1)], 24)
    draw = [(17.9, 163.4, 39.7), (14.8, 163.8, 40.0), (10.6, 162.6, 43.0), (4.0, 160.8, 47.6), (-5.0, 159.6, 50.4), (-12.6, 156.4, 50.8), (-17.0, 150.0, 48.8), (x, 144.4, z), (x, 140.0, z)]
    out += hose(k.rubber, draw, 2.55, 20, 6) + clamp(k, at(141.2), (0, 1, 0), 2.75)
    return out


def brakes(k):
    """Servo and master cylinder on the driver's side of the bulkhead."""
    c = (-29.0, FIREWALL, 57.6)
    out = lathe(k.black, c, (0, 1, 0), [(4.0, -1), (4.0, 0.6), (9.2, 1.4), (10.3, 2.6), (10.3, 6.0), (10.75, 6.2), (10.75, 7.0), (10.2, 7.2), (9.4, 10.0),
                                        (6.6, 12.2), (3.4, 12.9), (3.4, 13.4), (0, 13.4)], 40)
    m = (c[0], c[1] + 13.2, c[2])
    out += lathe(k.alloy, m, (0, 1, 0), [(3.0, 0), (3.0, 0.8), (1.9, 0.9), (1.9, 13.0), (1.5, 13.6), (0, 13.6)], 20)
    out += case(k.milky, (m[0] - 3.4, m[1] + 1.2, m[2] + 2.6), (m[0] + 3.4, m[1] + 11.6, m[2] + 7.4), 1.0, 0.7)
    for y in (3.4, 9.4):
        out += lathe(k.milky, (m[0], m[1] + y, m[2] + 1.6), (0, 0, 1), [(0.9, 0), (0.9, 1.3)], 12)
    out += lathe(k.black, (m[0], m[1] + 5.4, m[2] + 7.2), (0, 0, 1), [(2.3, 0), (2.3, 1.5), (2.0, 1.7), (0, 1.7)], 24)
    for i, y in enumerate((3.0, 6.0, 9.0)):                 # brake lines
        out += hose(k.zinc, [(m[0] + 1.7, m[1] + y, m[2] - 0.4), (m[0] + 3.4, m[1] + y + 0.3, m[2] - 1.0), (m[0] + 4.2 + 0.5 * i, m[1] + y - 3, m[2] - 6), (m[0] + 4.0 + 0.5 * i, FIREWALL + 2.5, m[2] - 14)], 0.24, 6, 5)
    return out + hose(k.rubber, [(c[0] + 5.5, c[1] + 9.6, c[2] + 5.0), (c[0] + 9.0, c[1] + 12.6, c[2] + 6.4), (-12.0, 112.5, 58.0), (0.0, 109.0, 55.0), (11.5, 111.0, 49.0), (14.4, 113.4, 44.6)], 0.62, 9, 6)


def electrics(k):
    """Battery, coil, relays and the looms."""
    lo, hi = (21.8, 104.5, 36.0), (37.6, 128.0, 53.0)
    out = case(k.black, (lo[0] - 0.6, lo[1] - 0.6, 34.6), (hi[0] + 0.6, hi[1] + 0.6, 37.4), 0.8, 0.3, 2)
    out += case(k.black, lo, (hi[0], hi[1], 50.0), 0.5, 0.25, 2) + case(k.black, (lo[0] - 0.3, lo[1] - 0.3, 49.8), (hi[0] + 0.3, hi[1] + 0.3, hi[2]), 0.6, 0.35, 2)
    for i in range(6):
        out += lathe(k.yellow, (29.7, 107.3 + 3.6 * i, hi[2]), (0, 0, 1), [(1.05, -0.05), (1.05, 0.35), (0.9, 0.45), (0, 0.45)], 14)
    sticker = Panel((lo[0] - 0.02, 116.2, 43.8), (0, -1, 0), (0, 0, 1))
    out += sticker.face(k.paper, [(-8.4, -2.8), (8.4, -2.8), (8.4, 2.8), (-8.4, 2.8)], 0.02) + sticker.text(k.red, "12 V", 0, 0, 2.6, 0.42, 0.05)
    for y, mat in ((107.6, k.red), (124.9, k.rubber)):
        out += lathe(k.steel, (34.4, y, hi[2]), (0, 0, 1), [(0.9, 0), (0.8, 1.5), (0, 1.5)], 14)
        out += case(mat, (33.0, y - 1.3, hi[2] + 0.4), (36.6, y + 1.3, hi[2] + 1.9), 0.5, 0.3, 2)
    out += hose(k.red, [(35.6, 107.6, 54.2), (37.6, 106.4, 54.6), (36.6, 104.0, 57.4), (31.0, 102.6, 59.2), (26.0, 100.5, 59.4)], 0.62, 10, 5)
    out += hose(k.rubber, [(35.6, 124.9, 54.2), (38.0, 126.4, 53.6), (39.0, 130.0, 50.0), (38.6, 133.0, 45.0)], 0.62, 10, 5)
    # Ignition coil in its bracket, and the lead to the distributor.
    c = (32.6, 138.6, 38.0)
    out += lathe(k.blue, c, (0, 0, 1), [(0, 0), (2.7, 0), (2.7, 9.6), (2.85, 9.7), (2.85, 10.1), (2.7, 10.2)], 26)
    out += lathe(k.black, c, (0, 0, 1), [(2.7, 10.2), (2.5, 10.6), (1.1, 11.2), (0.95, 13.4), (0.7, 13.6), (0, 13.6)], 26)
    out += lathe(k.zinc, c, (0, 0, 1), [(2.7, 4.0), (2.9, 4.0), (2.9, 7.0), (2.7, 7.0)], 26) + panels.box(k.zinc, (35.2, 137.4, 42.0), (38.4, 139.8, 45.0))
    out += hose(k.rubber, [(c[0], c[1], 51.4), (c[0] - 1.4, c[1] + 0.8, 53.8), (25.0, 143.5, 53.6), (12.0, 150.5, 50.0), (3.0, 155.8, 46.8), (0.4, 155.2, 44.8), (0.0, 153.4, 44.6)], 0.36, 8, 6)
    for i, mat in enumerate((k.black, k.black, k.paper)):   # relays on the bulkhead
        out += case(mat, (2.2 + 3.3 * i, FIREWALL - 0.2, 60.4), (4.9 + 3.3 * i, FIREWALL + 2.6, 64.8), 0.3, 0.25, 2)
    out += hose(k.rubber, [(5.0, 102.4, 59.8), (7.0, 105.0, 57.4), (9.4, 104.0, 51.0), (9.4, 100.0, 46.4)], 0.8, 10, 6)       # into the engine loom
    return out


def bottles(k):
    """Windscreen washer: bottle, cap, pump and tube."""
    lo, hi = (-37.2, 155.6, 31.0), (-26.4, 173.4, 47.0)
    out = case(k.milky, lo, hi, 2.0, 1.2) + case(k.milky, (-35.6, 167.6, 46.0), (-29.8, 172.4, 51.6), 1.6, 0.8)
    out += lathe(k.blue, (-32.7, 170.0, 51.4), (0, 0, 1), [(2.6, 0), (2.6, 1.0), (2.3, 1.3), (0, 1.3)], 20)
    out += lathe(k.black, (-25.4, 159.0, 33.2), (0, 0, 1), [(0, 0), (1.3, 0), (1.3, 4.6), (0.9, 5.0), (0, 5.0)], 16)
    return out + hose(k.rubber, [(-25.4, 159.0, 37.6), (-26.0, 158.0, 43.0), (-33.0, 154.0, 50.0), (-38.0, 152.0, 57.2), (-41.6, 140.0, 58.4), (-41.8, 122.0, 60.0), (-40.5, 108.0, 63.0), (-38.0, 100.5, 64.5)], 0.32, 6, 6)


def type_text(mat, model, engine):
    """Type plate and bonnet latch on the front panel. Plate and letters are one mesh, so that they cannot drift apart."""
    plate = Panel((17.5, 192.6, 60.4), (-1, 0, 0), (0, -1, 0))
    out = solid.raised(Looks.metal, plate.face(Looks.metal, rounded(-6.2, -2.7, 6.2, 2.7, 0.4, 3), 0.1), plate.n, 0.35)
    for u in (-5.6, 5.6):
        out += lathe(Looks.metal, plate.at(u, 0, 0.1), plate.n, [(0.28, 0), (0.24, 0.12), (0, 0.15)], 10)
    for v, a, high, wide in ((1.35, "UNGEIST", 1.2, 0.18), (-0.1, model, 0.85, 0.12), (-1.5, engine, 0.85, 0.12)):
        out += plate.text(mat, a, 0, v, high, wide, 0.17)
    # The latch: a black box with a slot, let into the panel.
    latch = Panel((0, 194.0, 60.2), (-1, 0, 0), (0, -1, 0))
    out += solid.raised(mat, latch.face(mat, rounded(-3.4, -1.9, 3.4, 1.9, 0.5, 3), 0.25), latch.n, 0.5)
    out += solid.raised(Looks.metal, latch.face(Looks.metal, rounded(-2.2, -0.45, 2.2, 0.45, 0.2, 3), 0.33), latch.n, 0.05)
    return out


def tray(k, paint):
    """What was open to the road beside the engine: a splash shield, and bulkhead metal beside the engine."""
    out = solid.flat(k.black, [(-36, 118, 9.6), (36, 118, 9.6), (34, 184, 12.6), (-34, 184, 12.6)], (0, 0, 1))
    for s in (-1, 1):
        a, b = sorted((s * 21.0, s * 40.0))
        out += solid.flat(paint, [(b, FIREWALL - 0.05, 10), (a, FIREWALL - 0.05, 10), (a, FIREWALL - 0.05, 56), (b, FIREWALL - 0.05, 56)], (0, 1, 0))
    return out


def build(glow, looks, paint):
    k = Looks(glow, looks)
    fixed = cooling(k) + air(k) + brakes(k) + electrics(k) + bottles(k) + tray(k, paint)
    return cover(k) + ignition(k) + injection(k), fixed, bellows(k)
