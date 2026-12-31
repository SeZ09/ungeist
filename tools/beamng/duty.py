"""The 200B at work: taxi, police car and driving school. Roof signs, beacon, taximeter, second pedals, foils.

Coordinates are the body mesh's (centimetres, x right, y forward, z up). Everything is an optional part.
"""
import array
import io
import math
import wave

import cluster
import dash
import finish
import safety
import solid
from dash import Panel
from solid import case, disc, hose, lathe, loft, rounded
from vectors import cross, dot, unit

ROOF = 121.75                                               # the sheet above the front seats
SIGN_Y, BEACON = -14.0, (0.0, -14.0)
METER = (20.0, 8.2, 3.6, 5.8)                               # middle, half the width, half the height, depth
DIGITS = 1.75                                               # the meter's counters against the ones in the cluster
SECOND = 76.6                                               # from the driver's pedals to the instructor's
LAMPS = 6                                                   # the beacon's light goes round in this many steps
BLUE = (50, 95, 255)


class Looks:
    def __init__(self, glow, looks, extra, dials):
        plain = glow.plain
        self.black, self.chrome, self.rubber, self.satin = extra.black, looks.chrome, looks.vinyl, looks.satin
        self.dials = dials
        self.taxi = glow.add("sign_taxi", None, {"scharf_sign": 1}, [0.95, 0.58, 0.05], diffuseColor=[0.86, 0.60, 0.03, 1], roughnessFactor=0.35)
        self.school = glow.add("sign_school", None, {"scharf_sign": 1}, [0.95, 0.90, 0.75], diffuseColor=[0.80, 0.80, 0.77, 1], roughnessFactor=0.35)
        self.ink = plain("sign_ink", diffuseColor=[0.012, 0.012, 0.013, 1], roughnessFactor=0.5)
        self.red = plain("sign_red", diffuseColor=[0.55, 0.02, 0.02, 1], roughnessFactor=0.45)
        self.yellow = plain("foil_yellow", diffuseColor=[0.90, 0.66, 0.03, 1], roughnessFactor=0.4)
        self.white = plain("foil_white", diffuseColor=[0.82, 0.82, 0.80, 1], roughnessFactor=0.38)
        self.green = plain("foil_green", diffuseColor=[0.020, 0.165, 0.075, 1], roughnessFactor=0.30, clearCoatFactor=0.8, clearCoatRoughnessFactor=0.12)
        self.dome = glow.add("beacon_dome", "fixtureglass_headlight_002", {"scharf_beacon_glow": 1}, [0.03, 0.10, 1.0], opacityFactor=0.62, diffuseColor=[0.03, 0.10, 0.75, 0.62],
                             normalMap="scharf_flutes_n.dds", normalMapStrength=1)
        self.mirror = glow.add("beacon_mirror", "chromefixture", {"scharf_beacon_glow": 1}, [0.25, 0.40, 1.0], diffuseColor=[0.9, 0.9, 0.9, 1], roughnessFactor=0.08, metallicFactor=1)


def sign(k, face, words, half, deep, high, letters, pen):
    """A lit box on the roof, lettered in front and at the back."""
    z, top = ROOF + 1.1, 0.62                               # the box gets thinner towards the top
    ring = lambda w, d, h, r: [(x, SIGN_Y + y, z + h) for x, y in rounded(-w, -d, w, d, r, 6)]
    out = loft(k.black, [ring(half - 1.4, deep - 0.6, -2.0, 2.0), ring(half + 0.3, deep + 0.5, -0.9, 2.2), ring(half + 0.4, deep + 0.6, 0.3, 2.3), ring(half + 0.1, deep + 0.3, 0.7, 2.2)])
    d = lambda h: deep + (deep * top - deep) * h / high
    shape = [(0.5, 0.5), (0.0, 1.0), (0.0, high - 1.6), (0.35, high - 0.7), (1.1, high - 0.15), (2.0, high)]
    rings = [ring(half - 0.06 * h - i, d(h) - i, h, max(0.4, 2.0 - i * 0.6)) for i, h in shape]
    out += loft(face, rings) + disc(face, rings[-1])
    lean = (deep - deep * top) / high
    for way in (-1, 1):                                     # -1 is read from ahead
        p = Panel((0, SIGN_Y - way * d(high * 0.5), z + high * 0.5), (way, 0, 0), (0, way * lean, 1))
        out += solid.raised(k.ink, p.text(k.ink, words, 0, 0, letters, pen, 0.12), p.n, 0.3)
    for s in (-1, 1):                                       # magnetic feet
        out += lathe(k.rubber, (s * (half - 6), SIGN_Y, ROOF - 0.7), (0, 0, 1), [(3.6, 0), (3.6, 0.7), (3.0, 1.0)], 24)
    return out


def beacon(k):
    """Foot and dome that stay, and the reflector that goes round the lamp."""
    x, y = BEACON
    at, up = (x, y, ROOF), (0, 0, 1)
    foot = lathe(k.black, at, up, [(9.0, -1.0), (9.2, 0.4), (8.8, 1.6), (7.6, 2.4), (7.4, 3.0), None, (7.4, 3.0), (0, 3.0)], 40)
    foot += lathe(k.chrome, at, up, [(7.45, 2.5), (7.6, 2.7), (7.6, 3.2), (7.2, 3.4)], 40)
    foot += lathe(k.dome, at, up, [(7.1, 3.0), (6.9, 8.0), (6.5, 13.0), (5.6, 15.8), (4.0, 17.5), (2.0, 18.3), (0, 18.5)], 40)
    foot += lathe(k.mirror, at, up, [(1.3, 3.0), (1.3, 6.5), (1.7, 7.4), (1.8, 9.0), (1.5, 10.2), (0.8, 11.0), (0, 11.1)], 20)
    turn, half = [], 24
    bowl = []
    for r, d in ((4.6, 1.6), (4.3, -1.4), (3.4, -3.2), (2.0, -4.2), (0.0, -4.6)):       # a dish behind the lamp, open to the front
        bowl.append([(x + r * math.cos(a), y - d, ROOF + 9.0 + r * math.sin(a)) for a in (2 * math.pi * i / half for i in range(half))])
    turn += loft(k.mirror, bowl) + loft(k.black, [r[::-1] for r in bowl])
    turn += lathe(k.black, at, up, [(3.4, 3.1), (3.4, 3.9), None, (3.4, 3.9), (0, 3.9)], 24) + hose(k.black, [(x, y + 4.2, ROOF + 3.6), (x, y + 4.7, ROOF + 6.0), (x, y + 4.6, ROOF + 9.0)], 0.4, 8, 3)
    return foot, turn


def meter(k):
    """The taximeter on the dashboard: box, three counters behind their windows, and the red FREI flag."""
    x, half, tall, deep = METER
    y, z, *_ = dash.lip(x)
    base = (x, y + 1.6, z + 0.1 + tall)
    p = Panel(base, (1, -0.10, 0), (0, 0.10, 1))
    edge = lambda g: rounded(-half - g, -tall - g, half + g, tall + g, 0.7 + g, 5)
    windows = [(-4.4, 1.4), (-2.7, 1.4), (0.3, 1.4), (2.0, 1.4)]
    hole = lambda c, a=0.60, b=0.62: [(c[0] + u, c[1] + v) for u, v in rounded(-a, -b, a, b, 0.15, 3)]
    out = loft(k.black, [p.ring(edge(-0.5), -deep), p.ring(edge(0), -deep + 0.6), p.ring(edge(0), -0.3), p.ring(edge(-0.25), 0.0)]) + disc(k.black, p.ring(edge(-0.5), -deep)[::-1])
    out += p.plate(k.satin, edge(-0.25), [hole(c) for c in windows], 0.0)
    for c in windows:
        out += [(m, [(q, tuple(-i for i in n), uv) for q, n, uv in reversed(t)]) for m, t in loft(k.black, [p.ring(hole(c), -0.9), p.ring(hole(c), 0.0)])]
    out += p.text(k.white, "FAHRPREIS", -1.2, 3.0, 0.62, 0.09, 0.03) + p.text(k.white, "DM", -6.6, 1.4, 0.8, 0.12, 0.03) + p.text(k.white, "PF", 4.0, 1.4, 0.8, 0.12, 0.03)
    out += p.face(k.white, [(-1.32, 0.7), (-1.08, 0.7), (-1.08, 0.95), (-1.32, 0.95)], 0.03)
    out += p.text(k.white, "TAXAMETER", 0, -2.6, 0.55, 0.08, 0.03) + p.text(k.white, "FREI - BESETZT - KASSE", 0, -1.0, 0.42, 0.06, 0.03)
    for u in (-5.6, 5.6):
        out += lathe(k.chrome, p.at(u, -2.5), p.n, [(0.45, 0), (0.45, 0.25), (0.25, 0.4), (0, 0.4)], 14)
    # The counters are the cluster's own, larger. The last digit never moves: fares go up by ten.
    drums, wheels = [], cluster.drum(k.dials, (0, 0))
    sink = 0.14
    for i, c in enumerate(windows):
        axle = p.at(*c, -sink - cluster.DRUM * DIGITS)
        tris = []
        for m, t in wheels:
            new = []
            for q, n, uv in t:
                u, v, w = cluster.measured(q)
                w -= cluster.DIAL - 0.10 - cluster.DRUM
                turn = lambda a, b, c_: tuple(a * r + b * s + c_ * f for r, s, f in zip(p.r, p.u, p.n))
                new.append((solid.sub(axle, tuple(-DIGITS * e for e in turn(u, v, w))), turn(dot(n, cluster.RIGHT), dot(n, cluster.UP), dot(n, cluster.OUT)), uv))
            tris.append((m, new))
        if i < 3:
            drums.append((axle, tris))
        else:
            out += tris
    pivot = p.at(half + 0.35, 0.6, -2.2)
    flag = lathe(k.chrome, pivot, p.r, [(0.55, -0.4), (0.55, 0.5), (0.35, 0.7), (0, 0.7)], 16)
    sheet = Panel(p.at(half + 0.75, 3.0, -2.2), p.r, p.u)
    stand = Panel(p.at(half + 0.70, 0.6, -2.2), p.n, p.u)
    flag += hose(k.chrome, [stand.at(0, 0), stand.at(0, 2.0), stand.at(0, 3.0)], 0.16, 8, 2)
    plate = Panel(stand.at(0, 5.0), p.r, p.u)
    ring = lambda n, g=0.0: plate.ring(rounded(-2.2 - g, -1.5 - g, 2.2 + g, 1.5 + g, 0.4, 4), n)
    flag += loft(k.red, [ring(-0.12), ring(0.12)]) + disc(k.red, ring(0.12)) + disc(k.red, ring(-0.12)[::-1])
    flag += plate.text(k.white, "FREI", 0, 0, 1.25, 0.2, 0.15)
    back = Panel(plate.o, tuple(-c for c in p.r), p.u)
    flag += back.text(k.white, "FREI", 0, 0, 1.25, 0.2, 0.15)
    del sheet
    return out, drums, (pivot, flag), p


def second_mirror(k, glass):
    """A little round one for the instructor, clipped below the big one."""
    c, n = (9.5, 59.5, 97.5), unit((0.20, -0.97, 0.06))
    out = lathe(k.black, c, n, [(1.2, -1.5), (3.4, -0.7), (3.9, 0.0), (3.9, 0.3), (3.6, 0.45)], 32) + lathe(k.chrome, c, n, [(3.6, 0.30), (0, 0.42)], 32)
    return out + hose(k.black, [(9.5, 60.5, 97.5), (8.2, 62.6, 101.0), (6.4, 61.0, 104.0)], 0.35, 8, 4)


def beacon_lights(uid, world):
    """Short blue beams, one after the other."""
    zero, nodes, props = {"x": 0, "y": 0, "z": 0}, {}, []
    x, y, z = world((*BEACON, ROOF + 9))
    r, g, b = BLUE
    for i in range(LAMPS):
        a = 2 * math.pi * i / LAMPS
        d = math.sin(a), -math.cos(a)                       # 0 is ahead
        o = x + 0.13 * d[0], y + 0.13 * d[1], z
        n = [f"scharf_beacon_{i}_{k}_{uid}" for k in range(3)]
        nodes |= {n[0]: o, n[1]: (o[0] + 0.1 * d[1], o[1] - 0.1 * d[0], z), n[2]: (o[0] + 0.006 * d[0], o[1] + 0.006 * d[1], z + 0.1)}
        props.append([f"scharf_beacon_{i}", "SPOTLIGHT", *n, zero, zero, zero, 0, 0, 0, 1,
                      {"baseTranslation": {"x": 0, "y": 0, "z": 0.01}, "lightInnerAngle": 40, "lightOuterAngle": 95, "lightRange": 26, "lightBrightness": 0.7,
                       "flareScale": 0.05, "lightColor": {"r": r, "g": g, "b": b, "a": 255}, "lightCastShadows": False, "lightScaling": {}}])
    return nodes, props


HOLD = {"weight": 0.3, "spring": 60000, "damp": 15, "deform": 4000, "strength": 9000}
CONTROLLER = '\t\t"controller": [\n\t\t\t["fileName"],\n\t\t\t["scharfDuty"]\n\t\t],\n'


def parts(kit, k):
    """[(slot, key, title, value, [(mesh, group)], jbeam text)], meshes"""
    uid, world = kit.uid, kit.world
    mesh, table = {}, []

    def moving(frames, props):
        nodes = {}
        for f in frames:
            nodes |= f.nodes()
        return kit.structure(nodes, HOLD) + kit.props(props)

    def turn(name, origin, axis, across, func, rate, lo, hi, tris):
        f = kit.Frame(uid, name, world(origin), world(axis, True), world(across, True))
        mesh[f"{uid}_{name}"] = f.local(tris, world)
        return f, f.row(func, f"{uid}_{name}", rate, lo, hi)
    mesh |= {f"{uid}_{n}": t for n, t in kit.seats.items()}
    table.append(("scharf_seats", "standard", "Comfort Seats", 600, [("seats", "CarBody"), ("seats_rear", "CarBody")], safety.buckles(kit)))
    table.append(("scharf_seats", "sport", "Sport Seats, Open Head Restraints", 1450, [("seats_sport", "CarBody"), ("seats_rear", "CarBody")], safety.buckles(kit)))
    # Roof.
    mesh[f"{uid}_sign_taxi"] = sign(k, k.taxi, "TAXI", 17.0, 5.6, 11.0, 6.4, 1.25)
    mesh[f"{uid}_sign_school"] = sign(k, k.school, "FAHRSCHULE", 25.0, 5.6, 10.0, 4.6, 0.78)
    table.append(("scharf_sign", "taxi", "Taxi Sign", 150, [("sign_taxi", "CarBody")], CONTROLLER))
    table.append(("scharf_sign", "school", "Driving School Sign", 120, [("sign_school", "CarBody")], CONTROLLER))
    foot, dish = beacon(k)
    mesh[f"{uid}_beacon"] = foot
    f, row = turn("beacon_dish", (*BEACON, ROOF + 3), (0, 0, 1), (1, 0, 0), "scharf_beacon", 1, 0, 360, dish)
    nodes, lights = beacon_lights(uid, world)
    table.append(("scharf_sign", "beacon", "Blue Beacon with Two-Tone Horn", 480, [("beacon", "CarBody")],
                  kit.structure(nodes | f.nodes(), HOLD) + kit.props([row, *lights]) + CONTROLLER))
    # Cabin.
    box, drums, (pivot, flag), p = meter(k)
    mesh[f"{uid}_taximeter"] = box
    some = [turn(f"fare_{i}", axle, (1, -0.10, 0), p.u, f"scharf_fare_{i}", -36, 0, 10, tris) for i, (axle, tris) in enumerate(drums)]
    some.append(turn("fare_flag", pivot, p.r, p.u, "scharf_flag", 100, 0, 1, flag))
    table.append(("scharf_equipment", "taximeter", "Taximeter", 390, [("taximeter", "CarBody")], moving([f for f, _ in some], [r for _, r in some]) + CONTROLLER))
    some = []
    for n, func in (("clutch", "clutch"), ("brake", "brake"), ("throttle", "throttle")):
        tris = [(m, [((q[0] + SECOND, *q[1:]), nn, uv) for q, nn, uv in t]) for m, t in kit.pedals[n]]
        origin, axis = ((SECOND + kit.organ[0], *kit.organ[1:]), (-1, 0, 0)) if n == "throttle" else ((SECOND + kit.hung[0], *kit.hung[1:]), (1, 0, 0))
        some.append(turn(f"second_{n}", origin, axis, (0, -1, 0), func, 13, 0, 1, tris))
    box = second_mirror(k, None)
    x0, x1, (_, y, z) = kit.pads["clutch"] + SECOND, kit.pads["clutch"], kit.hung
    box += finish.rod(k.satin, (x1, y + 0.4, z + 1.2), (x0 + 12, y + 0.4, z + 1.2), 0.8, 14)          # the shaft that links both sets
    mesh[f"{uid}_second_set"] = box
    table.append(("scharf_equipment", "pedals", "Second Set of Pedals and Instructor's Mirror", 650, [("second_set", "CarBody")], moving([f for f, _ in some], [r for _, r in some])))
    # Foils.
    s, rows = kit.sheets, {}

    def foil(name, group, tris):
        if not tris:
            raise SystemExit(f"patch failed: foil {name} on {group}")
        n = f"foil_{name}_{group.replace('scharf_', '').lower()}"
        mesh[f"{uid}_{n}"] = tris
        rows.setdefault(name, []).append((n, group))
    for d, view in (("fl", "left"), ("fr", "right"), ("rl", "left"), ("rr", "right")):
        g, tris = f"scharf_door_{d}", s.cover(k.green, f"scharf_door_{d}", view)
        sign_ = 1 if view == "right" else -1
        if d[0] == "f":
            tris += s.text(k.white, g, view, "POLIZEI", sign_ * 21.0, 50.0, 11.5, 2.1, lift=0.24)
        foil("police", g, tris)
    foil("police", "scharf_bonnet", s.cover(k.green, "scharf_bonnet", "bonnet") + s.text(k.white, "scharf_bonnet", "bonnet", "POLIZEI", 0, -152.0, 19.0, 3.2, lift=0.24))
    foil("police", "scharf_boot", s.cover(k.green, "scharf_boot", "roof") + s.text(k.white, "scharf_boot", "roof", "POLIZEI", 0, -208.0, 10.0, 1.8, lift=0.24))
    for d, view in (("fl", "left"), ("fr", "right")):
        g, u = f"scharf_door_{d}", 21.0 if view == "right" else -21.0
        foil("school", g, s.text(k.ink, g, view, "FAHRSCHULE", u, 54.0, 6.4, 1.1) + s.text(k.ink, g, view, "VOGEL", u, 44.4, 7.4, 1.35))
        foil("taxi", g, s.disc(k.yellow, g, view, u, 51.0, 7.6) + s.text(k.ink, g, view, "207", u, 51.0, 5.0, 0.95, lift=0.24))
    # The licence number in the rear window goes with the glass.
    glass = kit.sheets.shape(k.yellow, "rear", "rear", [[(24, 92), (40, 92), (40, 101), (24, 101)]]) + kit.sheets.text(k.ink, "rear", "rear", "207", 32, 96.5, 5.4, 0.9, lift=0.24)
    if len(glass) < 10:
        raise SystemExit("patch failed: taxi number")
    mesh[f"{uid}_taxi_number"] = glass
    rows["taxi"].append(("taxi_number", "CarBody"))
    for name, title, value in (("police", "Police: Green Panels, White Lettering", 420), ("school", "Driving School Lettering", 90), ("taxi", "Taxi Number", 40)):
        table.append(("scharf_livery", name, title, value, rows[name], ""))
    return table, mesh


def two_tone(rate=22050):
    """The horn's two notes, a and d, as a loop: a brassy tone with many overtones."""
    samples = array.array("h")
    phase, wide = 0.0, 0.75
    for hertz in (440.0, 585.0):
        cycles = round(hertz * wide)                        # whole waves, so that the loop does not click
        size = round(cycles / hertz * rate)
        for i in range(size):
            t = i / size
            ramp = min(1, t / 0.012, (1 - t) / 0.012)
            a = 2 * math.pi * cycles * t
            tone = sum(math.sin(k * a + 0.4 * k) * w for k, w in ((1, 0.55), (2, 0.75), (3, 0.60), (4, 0.45), (5, 0.30), (6, 0.20), (7, 0.12), (8, 0.08)))
            samples.append(int(9500 * ramp * math.tanh(0.9 * tone) * 1.3))
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples.tobytes())
    return out.getvalue()


ACTIONS = {"scharf_taximeter": {"order": 70, "title": "Taximeter", "desc": "Free, running, to pay", "onDown": "controller.getControllerSafe('scharfDuty').nextFare()"},
           "scharf_sign": {"order": 71, "title": "Roof sign", "desc": "On or off", "onDown": "controller.getControllerSafe('scharfDuty').toggleSign()"}}
