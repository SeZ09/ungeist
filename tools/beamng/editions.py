"""More cars on the 200B's body: 230B, 270B, their tourings, the Sperber B2 2.8, the Wolfrath Sturm and the Rauhfeld 3.4.

They are trials until they are built in Automation: engines are worked out from the exported 2.0 and the figures in
the lore. Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import json
import math
from types import SimpleNamespace

import numpy as np

import black
import cluster
import bay
import dash
import letters
import livery
import panels
import solid
import strips
import tail
from exterior import inside_out
from safety import hits
from skins import GROUP
from solid import case, circle, lathe, loft, rounded
from vectors import cross, dot, unit

# ---------------------------------------------------------------- engines

# Torque against the exported 2.0 by engine speed. boost: bar over the engine speed at full throttle.
ENGINES = {
    "230": SimpleNamespace(code="G23R6-14N66-A", title="Ungeist 230B", redline=6600, value=7100, boost=None,
                           gain=((0, 1.14), (1500, 1.145), (3000, 1.155), (4200, 1.17), (5200, 1.18), (6000, 1.175), (6600, 1.145), (6700, 1.135))),
    "270": SimpleNamespace(code="G27R6-16N62-A", title="Ungeist 270B", redline=6200, value=8300, boost=None,
                           gain=((0, 1.34), (1500, 1.35), (3000, 1.385), (4200, 1.41), (5200, 1.40), (5800, 1.375), (6200, 1.32), (6700, 1.18))),
    "sperber": SimpleNamespace(code="G28R6-20N65-S1", title="Sperber B2 2.8", redline=6500, value=14500, boost=None,
                               gain=((0, 1.32), (1500, 1.34), (2800, 1.41), (4000, 1.50), (5000, 1.58), (6000, 1.65), (6500, 1.62), (6700, 1.58))),
    "rauhfeld": SimpleNamespace(code="RF34-235", title="Rauhfeld 3.4", redline=6200, value=16800, boost=None,
                                gain=((0, 1.68), (1500, 1.72), (3000, 1.80), (4500, 1.87), (5500, 1.93), (6000, 1.94), (6200, 1.90), (6700, 1.70))),
    "sturm": SimpleNamespace(code="G20R6-20T62-W1", title="Wolfrath Sturm", redline=6200, value=12500,
                             gain=((0, 0.95), (6700, 0.95)), boost=((0, 0.0), (1400, 0.02), (2000, 0.14), (2600, 0.36), (3200, 0.55), (4800, 0.60), (5600, 0.62), (6700, 0.58)))}


# key: (title, price, bar as it comes, bar at most, size of the turbine: power, inertia, PSI over its speed; how early it starts)
KITS = {"small": ("Small Turbo Kit, 0.4 bar", 3200, 0.40, 0.55, 20000, 0.55, 1.35), "sturm": ("Wolfrath Turbo Kit, 0.6 bar", 4800, 0.60, 0.80, 22000, 1.05, 1.0),
        "big": ("Big Turbo Kit, 1.0 bar", 7900, 1.00, 1.35, 34000, 2.1, 0.72)}
BELT = ("Kompressor Kit, 0.5 bar", 5600, 0.50, 0.70)


def pressure(bar, most):
    return {"variables": [["name", "type", "unit", "category", "default", "min", "max", "title", "description"],
                          ["$scharfBoost", "range", "bar", "Engine", bar, 0.2, most, "Boost Pressure", "How much the charger adds at full throttle", {"subCategory": "Charging", "stepDis": 0.05}]]}


def turbocharger(uid, code):
    """Kits that fit every engine: the engine's own code adds their pressure to whatever it makes without them."""
    out = {}
    for key, (title, value, bar, most, power, inertia, early) in KITS.items():
        top = most * 14.5 * 1.15                            # PSI the wheel can reach
        out[f"scharf_turbo_{key}_{uid}"] = {
            "information": {"authors": "SeZ09", "name": title, "value": value}, "slotType": f"Camso_Turbo_{code}", **pressure(bar, most),
            "mainEngine": {"turbocharger": "turbocharger", "turbineLed": True, "kitBoost": "$scharfBoost"},
            "turbocharger": {
                "bovEnabled": False, "flutterSoundFileName": "event:>Vehicle>Forced_Induction>Turbo_02>turbo_bov", "flutterSoundVolumeCoef": 0.35,
                "hissLoopEvent": "event:>Vehicle>Forced_Induction>Turbo_02>turbo_hiss", "whineLoopEvent": "event:>Vehicle>Forced_Induction>Turbo_02>turbo_spin",
                "turboSizeCoef": 0.5, "hissVolumePerPSI": 0.032, "whineVolumePer10kRPM": 0.0075, "whinePitchPer10kRPM": 0.06,
                "wastegateStart": round(bar * 14.5, 2), "wastegateLimit": round(bar * 14.5 + 0.6, 2), "maxExhaustPower": power, "backPressureCoef": 0.000050, "frictionCoef": 12.0, "inertia": inertia,
                "damageThresholdTemperature": 1150, "pressureRatePSI": 35,
                "pressurePSI": [[0, 0]] + [[r, round(top * p, 2)] for r, p in ((30000, 0.027), (50000, 0.13), (70000, 0.32), (90000, 0.57), (110000, 0.80), (150000, 1.0))],
                "engineDef": [[0, 0.0, 0.0]] + [[r, min(1, round(e * early, 2)), c] for r, e, c in ((650, 0.40, 0.10), (1400, 0.62, 0.30), (2000, 0.78, 0.62), (2600, 0.90, 0.85), (3200, 0.96, 1.0), (4000, 1.0, 1.0),
                                                                                             (5000, 1.0, 1.0), (6000, 0.97, 1.0), (7000, 0.92, 1.0), (8000, 0.85, 1.0))]}}
    title, value, bar, most = BELT
    out[f"scharf_kompressor_{uid}"] = {
        "information": {"authors": "SeZ09", "name": title, "value": value}, "slotType": f"Camso_Supercharger_{code}", **pressure(bar, most),
        "mainEngine": {"supercharger": "supercharger", "kitBoost": "$scharfBoost", "kitBelt": True},
        "supercharger": {"gearRatio": 2.2, "clutchEngageRPM": 500, "maxPressure": round(most * 14.5, 1), "whineLoopEvent": "event:>Vehicle>Forced_Induction>Supercharger_01>supercharger",
                         "whineVolumePerPSI": 0.05, "whineVolumePer10kRPM": 0.10, "whinePitchPer10kRPM": 0.65}}
    return out


def turbine_led(text):
    """The export's engine takes its boost straight from a table. With turbineLed set, it takes what the turbine delivers, so there is lag.
    With kitBoost set, the table's own boost is taken off and the kit's is put on, so that a kit works on an engine that was built without one."""
    old = "    device.inductionPressure = device.pressureSmoother:get(pressureFromMap, dt)\n"
    want = "    device.wastegateTarget = (pressureFromMap - 1) * barToPascal\n"
    pull = "    torque = torque * pressureTorqueMultiplier\n"
    used = "    local FuelUsed = (device.FuelUsedThrottleMap[throttleLookup][tableRPM] or 0) -- in g\n"
    start = ["        device.turbocharger.init(device, v.data[jbeamData.turbocharger])\n", "        device.supercharger.init(device, v.data[jbeamData.supercharger])\n"]
    if any(text.count(t) != 1 for t in (old, want, pull, used, *start)):
        raise SystemExit("patch failed: engine code")
    text = text.replace(want, """    local kitRub, kitThick = frictionTorque * sign(engineAV), 1
    if device.kitBoost then
        kitThick = 1 + BLOWN * (pressureFromMap - 1)
        if torque > 0 then torque = (torque + kitRub) / kitThick - kitRub end
        local load = min(max((throttle - 0.15) * 1.43, 0), 1)
        pressureFromMap = 1 + device.kitBoost * load * (device.kitBelt and min(1, 0.45 + 0.75 * engineAV / device.maxAV) or 1)
    end
""".replace("BLOWN", str(black.BLOWN)) + want)
    text = text.replace(pull, """    if device.kitBoost then
        local thick = 1 + BLOWN * (turboPressure - 1)
        if torque > 0 then torque = (torque + kitRub) * thick - kitRub end
        kitThick = turboPressure / kitThick
    else
        torque = torque * pressureTorqueMultiplier
    end
""".replace("BLOWN", str(black.BLOWN)))
    text = text.replace(used, used.replace("(device.FuelUsed", "kitThick * (device.FuelUsed"))
    text = text.replace(old, f"    if not device.turbineLed then\n    {old}    end\n")
    text = text.replace(start[0], start[0] + "        device.turbineLed = jbeamData.turbineLed\n        device.kitBoost = jbeamData.kitBoost\n")
    text = text.replace("electrics.values.boostMax * ", "(electrics.values.boostMax or 0) * ")
    return text.replace(start[1], start[1] + "        device.kitBoost, device.kitBelt = jbeamData.kitBoost, jbeamData.kitBelt\n")


# ---------------------------------------------------------------- wheels

WHEELS = {"270": ("Ungeist Alloy 6.5J x 15, 205/60 R15", "270B", {"F": 205, "R": 205}, {"F": 0, "R": 0}, 1.02),
          "sperber": ("Sperber Twenty-Spoke 7J x 15, 215/60 R15", "Sperber B2", {"F": 215, "R": 215}, {"F": 0.004, "R": 0.006}, 1.04),
          "rauhfeld": ("Rauhfeld Disc 7.5J x 15, 225/60 R15", "Rauhfeld", {"F": 225, "R": 225}, {"F": 0.008, "R": 0.010}, 1.06),
          "sturm": ("Wolfrath Three-Piece 8J and 9J x 15, 225/55 and 245/50 R15", "Wolfrath", {"F": 225, "R": 245}, {"F": 0.018, "R": 0.026}, 1.06)}
BARREL = [(18.4, -5.6), (19.5, -5.6), (19.5, -4.6), (18.4, -3.9), (17.4, -2.0), (17.4, 2.2), (18.3, 4.6), (18.8, 6.6), (19.5, 7.6), (19.5, 8.7), (19.2, 9.0)]


def wedge(count, radius, notch=()):
    """Outline of one of `count` equal sectors, the first at 0 degrees. notch: half a hole that sits on the border between two."""
    half = 180 / count
    steps = max(3, 120 // count)
    side = [(q, a - half) for q, a in notch] + [(radius, -half)]
    arc = [(radius, -half + 2 * half * i / steps) for i in range(1, steps)]
    return polar([(0, 0), *side, *arc, *((q, -a) for q, a in side[::-1])], 0)


def face(mat, wall, count, outline, holes, shape, radius=17.2, deep=2.6):
    """A cast centre: equal sectors with holes, bent to a profile, with thick walls. shape: x over the distance from the middle."""
    one = solid.sheet(outline, holes)
    tris = []
    for i in range(count):
        c, s = math.cos(2 * math.pi * i / count), math.sin(2 * math.pi * i / count)
        tris += [(mat, [((0, c * p[0] - s * p[1], s * p[0] + c * p[1]), (1, 0, 0), (0, 0)) for p in t]) for t in one]
    r = lambda p: math.hypot(p[1], p[2])
    edges = [e for e in panels.border(tris).values() if min(map(r, e)) < radius - 0.1]
    tris = panels.fine(tris, 2.0)

    def bent(p, inward=0.0):
        return (shape(r(p)) - inward, p[1], p[2])

    def normal(p):
        q, h = r(p), 0.05
        if q < 0.01:
            return (1, 0, 0)
        s = (shape(q + h) - shape(q - h)) / (2 * h)
        return unit((1, -s * p[1] / q, -s * p[2] / q))
    walls = []
    for a, b in edges:                                      # the metal is on the left of every edge
        q = panels.face(wall, bent(a), bent(b), bent(b, deep), bent(a, deep))
        open_side = (b[2] - a[2], a[1] - b[1])
        walls += q if q[0][1][0][1][1] * open_side[0] + q[0][1][0][1][2] * open_side[1] > 0 else inside_out(q)
    return [(mat, [(bent(p), normal(p), uv) for p, _, uv in t]) for _, t in tris] + walls


def polar(points, turn):
    """(radius, degrees) to a flat outline."""
    return [(q * math.cos(math.radians(a + turn)), q * math.sin(math.radians(a + turn))) for q, a in points]


def between(line):
    return lambda q: black.between(line, q)


def cap(k, mat, x, r, letter):
    out = lathe(k.chrome, (x, 0, 0), (1, 0, 0), [(r + 0.35, -0.6), (r + 0.35, 0.25), (r + 0.1, 0.45), (r - 0.1, 0.35)], 48) + lathe(mat, (x, 0, 0), (1, 0, 0), [(r - 0.1, 0.35), (r - 0.5, 0.55), (0, 0.75)], 48)
    plane = dash.Panel((x + 0.72, 0, 0), (0, 1, 0), (0, 0, 1))
    if letter:
        out += solid.raised(k.chrome, plane.text(k.chrome, letter, 0, 0, 1.25 * r, 0.2 * r, 0.02), plane.n, 0.12)
    return out


def bolts(mat, x, count, radius, size, high=0.5):
    out = []
    for i in range(count):
        a = 2 * math.pi * i / count
        out += lathe(mat, (x, radius * math.cos(a), radius * math.sin(a)), (1, 0, 0), [(size, -0.4), (size, 0.8 * high), (0.8 * size, high), (0, high)], 6)
    return out


def blade_wheel(k, shift):
    """The house alloy: ten slots shaped like the grille, their points towards the hub."""
    out = lathe(k.silver, (0, 0, 0), (1, 0, 0), [*BARREL, (18.75, 8.8), (18.3, 7.2), (17.9, 6.0), (17.2, 5.6)], 80)
    slot = [(15.9, -11.4), (16.1, -5.7), (16.1, 0), (16.1, 5.7), (15.9, 11.4), (15.4, 12.2), (12.0, 10.2), (9.7, 7.2), (8.1, 0.0), (9.7, -7.2), (12.0, -10.2), (15.4, -12.2)]
    line = ((0, 5.9), (4.6, 5.9), (6.5, 6.7), (10, 7.35), (14, 7.3), (16, 6.7), (17.4, 5.5))
    out += face(k.silver, k.shadow, 10, wedge(10, 17.2), [polar(slot, 0)], between(line))
    out += bolts(k.steel, 5.8, 5, 5.6, 0.85) + cap(k, k.black, 6.0, 3.1, "U")
    return [(m, [((p[0] + shift, *p[1:]), n, uv) for p, n, uv in t]) for m, t in out]


def spoke_wheel(k, shift):
    """Twenty thin spokes and a small hub, as Sperber has made them since the sixties."""
    out = lathe(k.silver, (0, 0, 0), (1, 0, 0), [*BARREL, (18.75, 8.8), (18.3, 7.4), (17.8, 6.7), (17.2, 6.5)], 80)
    slot = [(16.2, -5.9), (16.45, 0), (16.2, 5.9), (15.6, 6.6), (10.0, 5.2), (7.0, 3.6), (6.5, 0), (7.0, -3.6), (10.0, -5.2), (15.6, -6.6)]
    line = ((0, 4.6), (4.8, 4.6), (6.2, 5.4), (9, 6.4), (13, 7.0), (16, 7.0), (17.4, 6.4))
    out += face(k.silver, k.silver, 20, wedge(20, 17.2), [polar(slot, 0)], between(line), deep=3.0)
    out += bolts(k.steel, 4.5, 5, 4.9, 0.8) + cap(k, k.black, 4.9, 2.7, "S")
    return [(m, [((p[0] + shift, *p[1:]), n, uv) for p, n, uv in t]) for m, t in out]


def disc_wheel(k, shift):
    """A plain dark disc with ten round holes and a narrow bright lip."""
    out = lathe(k.graphite, (0, 0, 0), (1, 0, 0), BARREL[:8], 80) + lathe(k.chrome, (0, 0, 0), (1, 0, 0), [(19.5, 7.6), (19.5, 8.9), (19.2, 9.2), (18.9, 9.0), (18.75, 8.3)], 96)
    out += lathe(k.graphite, (0, 0, 0), (1, 0, 0), [(18.75, 8.3), (18.4, 7.7), (17.8, 7.5), (17.2, 7.5)], 80)
    line = ((0, 5.3), (5.2, 5.3), (6.8, 6.2), (9.5, 7.1), (12.5, 7.6), (15, 7.7), (17.4, 7.5))
    out += face(k.graphite, k.black, 10, wedge(10, 17.2), [circle(13.4, 0, 1.45, 24)], between(line), deep=2.2)
    out += bolts(k.steel, 5.2, 5, 5.0, 0.85) + lathe(k.black, (5.2, 0, 0), (1, 0, 0), [(3.1, 0), (3.1, 0.9), (2.8, 1.2), (0, 1.3)], 48)
    return [(m, [((p[0] + shift, *p[1:]), n, uv) for p, n, uv in t]) for m, t in out]


def dish_wheel(k, shift):
    """A gold lattice deep inside a polished rim, held by thirty bolts."""
    lip = [(19.5, 7.6), (19.5, 9.4), (19.2, 9.8), (18.8, 9.6), (18.5, 8.6), (17.9, 7.6), (17.5, 5.0), (17.4, 2.2), (16.9, 1.6), (15.6, 1.5)]
    out = lathe(k.silver, (0, 0, 0), (1, 0, 0), BARREL[:7], 80) + lathe(k.chrome, (0, 0, 0), (1, 0, 0), lip, 96)
    inner = [(5.6, 0), (7.4, 5.6), (9.6, 7.4), (13.0, 0)]
    outer = [(10.9, 0), (14.6, -9.3), (15.15, -6.0), (15.3, 0), (15.15, 6.0), (14.6, 9.3)]
    line = ((0, 3.4), (4.4, 3.4), (6, 3.0), (11, 2.6), (15, 1.9), (17, 1.7))
    out += face(k.gold, k.gold, 15, wedge(15, 16.6, inner), [polar(outer, 0)], between(line), 16.6, 2.2)
    out += bolts(k.steel, 1.6, 30, 16.0, 0.38, 0.35) + cap(k, k.gold, 3.5, 3.6, "W")
    return [(m, [((p[0] + shift, *p[1:]), n, uv) for p, n, uv in t]) for m, t in out]


def wheels(uid, k, texts, more={}):
    """Part files like the exported ones, with another wheel, wider tyres and the wheel further out.
    more: {key: (the row of WHEELS, function that draws the wheel)}"""
    import re
    draw, out, mesh = {"270": blade_wheel, "sperber": spoke_wheel, "rauhfeld": disc_wheel, "sturm": dish_wheel} | {n: d for n, (_, d) in more.items()}, {}, {}
    for key, (title, maker, wide, apart, grip) in (WHEELS | {n: w for n, (w, _) in more.items()}).items():
        for axle, text in texts.items():
            name, end = re.search(rf'"({uid}_wheel_\w+)"', text)[1], {"F": "front", "R": "rear"}[axle]
            mesh[f"{uid}_wheel_{key}_{axle}"] = draw[key](k, {"F": 0, "R": 0.5}[axle])
            text = text.replace(f'"Camso_wheels_{end}_{uid}"', f'"Camso_wheels_{end}_{key}_{uid}"', 1).replace(f'"{name}"', f'"{uid}_wheel_{key}_{axle}"')
            text, a = re.subn(r'"name":"[^"]*"', f'"name":"{title}, {end.title()}"', text, count=1)
            text, b = re.subn(r'\{"(hubWidth|tireWidth)":[\d.]+\}', lambda m: f'{{"{m[1]}":{wide[axle] / 1000}}}', text)
            text, c = re.subn(rf'(\["{uid}_tyre_\w+", .*?"scale":\{{"x":)([\d.]+)', lambda m: f"{m[1]}{float(m[2]) * wide[axle] / 195:.5f}", text)
            text, d = re.subn(r'\{"frictionCoef":([\d.]+)\}(?=, //)', lambda m: f'{{"frictionCoef":{float(m[1]) * grip:.4f}}}', text)
            out_by = apart[axle]
            push = lambda v: f"{float(v) + math.copysign(out_by, float(v)):.6f}"
            text, e = re.subn(r'(\["[fr]w1\w+", )(-?[\d.]+)', (lambda m: m[1] + push(m[2])) if out_by else (lambda m: m[0]), text)
            text, f = re.subn(r'("pos":\{"x":)(-?[\d.]+)', (lambda m: m[1] + push(m[2])) if out_by else (lambda m: m[0]), text)
            if (a, b, c, d) != (1, 2, 2, 1) or e < 4 or f != 4:
                raise SystemExit(f"patch failed: wheels {key} {axle} {(a, b, c, d, e, f)}")
            out[key, axle] = text
    return out, mesh


# ---------------------------------------------------------------- bodywork

AXLES = {"f": (150.0, 14.7), "r": (-156.3, 14.7)}
FLARE, WIDE = 15.0, {"f": 4.4, "r": 6.2}


def smooth(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def flares(paint, sheets, wide=WIDE):
    """Wider arches: the wings' own metal around the wheel, drawn outwards. {group: triangles}"""
    out = {}
    for end, (y, z) in AXLES.items():
        r = lambda p: math.hypot(p[1] - y, p[2] - z)
        side = [t for t in sheets["CarBody"] if all(abs(p[0]) > 74 and r(p) < 75 and p[2] > z + 4 for p, _, _ in t[1])]
        inner = min(r(p) for _, t in side for p, _, _ in t)
        for group in ("CarBody", *(f"scharf_door_{end}{s}" for s in "lr")):
            some = [t for t in sheets[group] if all(abs(p[0]) > 74 for p, _, _ in t[1]) and min(r(p) for p, _, _ in t[1]) < inner + FLARE
                    and abs(cross(solid.sub(t[1][1][0], t[1][0][0]), solid.sub(t[1][2][0], t[1][0][0]))[0]) > 1e-3]
            if not some:
                continue
            some = panels.clip(panels.fine(some, 1.7), lambda p: inner + FLARE - r(p))[0]
            some = panels.clip(some, lambda p: p[2] - 0.5)[0]
            grow = lambda p: 0.12 + wide[end] * smooth(1 - (r(p) - inner - 1.5) / (FLARE - 1.5)) ** 0.8
            move = lambda p: (p[0] + math.copysign(grow(p), p[0]), *p[1:])
            edges = [e for e in panels.border(some).values() if max(map(r, e)) < inner + 1.6]
            skin = panels.soften([(paint, [(move(p), n, uv) for p, n, uv in t]) for _, t in some], 50)
            lip = []
            for a, b in edges:
                q = panels.face(paint, move(a), move(b), (b[0] - math.copysign(3, b[0]), *b[1:]), (a[0] - math.copysign(3, a[0]), *a[1:]))
                facing = sum(n[1] * (y - p[1]) + n[2] * (z - p[2]) for _, t in q for p, n, _ in t)
                lip += q if facing > 0 else inside_out(q)
            out.setdefault(group, []).extend(skin + lip)
    return out


def skirt(mat, skin, axle, level, angles, section, keep, smoothness=24, fade=10.0):
    """A bar of one section along a bumper's lower edge, that sinks into it over its last `fade` centimetres.
    section: (outwards, height), anticlockwise from outside."""
    line, normal = strips.outline(strips.arrays(skin), axle, level, angles, 1.6, smoothness)
    use = [i for i in range(len(line)) if keep(line[i])]
    top, rows = max(z for _, z in section), []
    for j, i in enumerate(use):
        t = smooth(1.6 * min(j, len(use) - 1 - j) / fade)
        rows.append([(float(line[i][0] + normal[i][0] * (d if d < 0 else d * t + 0.1 * (1 - t))), float(line[i][1] + normal[i][1] * (d if d < 0 else d * t + 0.1 * (1 - t))),
                      top + (z - top) * (0.55 + 0.45 * t)) for d, z in section])
    out = loft(mat, rows)
    c = np.array([line[use].mean(0)[0], axle])
    if sum(n[0] * (p[0] - c[0]) + n[1] * (p[1] - c[1]) for _, t in out for p, n, _ in t) < 0:
        out = inside_out(out)
    for r, to in ((rows[0], rows[1]), (rows[-1], rows[-2])):
        end = solid.disc(mat, r)
        away = [a - b for a, b in zip(np.mean(r, 0), np.mean(to, 0))]
        out += end if sum(dot(n, away) for _, t in end for _, n, _ in t) > 0 else inside_out(end)
    return out


def sills(mat, skin, section, y0=108.0, y1=-116.0):
    """Side skirts between the arches, below the doors."""
    side, out = strips.arrays(skin), []
    for s in (-1, 1):
        rows = []
        for i in range(41):
            y = y0 + (y1 - y0) * i / 40
            x = hits(side, (0, y, 9.5), (s, 0, 0))
            if not 60 < x < 95:
                continue
            k = smooth(min(i, 40 - i) / 4 + 0.35)
            rows.append([(s * (x + d * (k if d > 0 else 1)), y, z) for d, z in section])
        bar = loft(mat, rows)
        if sum(n[0] * s for _, t in bar for _, n, _ in t) < 0:
            bar = inside_out(bar)
        for r, way in ((rows[0], 1), (rows[-1], -1)):
            end = solid.disc(mat, r)
            bar += end if sum(n[1] for _, t in end for _, n, _ in t) * way > 0 else inside_out(end)
        out += bar
    return out


def boot_lip(mat, sheets, high=2.6):
    """A small rubber edge along the end of the boot lid."""
    skin = strips.arrays([t for t in sheets.sheets["scharf_boot"] if min(p[2] for p, _, _ in t[1]) > 70])
    rows = []
    for i in range(49):
        x = -60.5 + 121 * i / 48
        y = -231.0 + 0.0011 * x * x
        z = 140 - hits(skin, (x, y, 140), (0, 0, -1))
        k = smooth(min(i, 48 - i) / 6 + 0.12)
        rows.append([(x, y + 4.5, z + 0.05), (x, y + 1.0, z + 0.9 * k), (x, y - 1.6, z + high * k), (x, y - 2.4, z + high * k), (x, y - 2.8, z + (high - 0.6) * k), (x, y - 2.0, z - 0.6), (x, y + 3, z - 0.6)])
    out = loft(mat, rows)
    return out if sum(n[2] for _, t in out for _, n, _ in t) > 0 and sum(n[1] for _, t in out for p, n, _ in t if n[1] < -0.7) < 0 else inside_out(out)


def louvres(k, sheets):
    """Two sets of slots in the bonnet that let the turbo's heat out."""
    out = []
    for s in (-1, 1):
        u = s * 33.0
        out += sheets.shape(k.black, "scharf_bonnet", "bonnet", [rounded(u - 11.5, -178, u + 11.5, -146, 1.5, 4)], 0.12)
        for i in range(6):
            v = -176.2 + 5.05 * i
            out += sheets.shape(k.paint, "scharf_bonnet", "bonnet", [rounded(u - 10.6, v, u + 10.6, v + 3.0, 0.5, 3)], 0.55)
            out += sheets.shape(k.black, "scharf_bonnet", "bonnet", [rounded(u - 10.6, v + 2.7, u + 10.6, v + 3.05, 0.1, 2)], 0.58)
    return out


# ---------------------------------------------------------------- cabin

def gauge(k):
    """The boost gauge: a pod on the dash, turned to the driver. Returns (pod, needle, centre, axis)."""
    x = -62.5
    y, z, *_ = dash.lip(x)
    y, z = y + 5.5, z + 4.6
    eye = (-33.2, -20.2, 94.3)
    n = unit(solid.sub(eye, (x, y, z)))
    c = (x, y, z)
    out = lathe(k.satin, c, n, [(1.6, -6.0), (2.7, -4.6), (3.15, -2.5), (3.2, 0.5), (3.05, 0.9), (2.8, 0.9), (2.72, 0.2)], 40)
    out += lathe(k.black, c, n, [(2.72, 0.2), (0, 0.2)], 40)
    out += lathe(k.satin, (x, y, z - 5.2), (0, 0, 1), [(2.7, 0), (2.5, 0.7), (1.3, 1.4), (1.05, 2.6), (1.05, 4.0)], 24)
    right = unit(cross((0, 0, 1), n))
    right = right if right[0] > 0 else tuple(-v for v in right)
    up = unit(cross(right, n)) if cross(right, n)[2] > 0 else unit(cross(n, right))
    at = lambda a, r, h: tuple(o + r * (math.sin(math.radians(a)) * p + math.cos(math.radians(a)) * q) + h * w for o, p, q, w in zip(c, right, up, n))
    for i in range(11):
        a = -120 + 24 * i
        long = 0.62 if i % 5 == 0 else 0.36
        quad = [at(a - 1.3, 2.5, 0.24), at(a - 1.3, 2.5 - long, 0.24), at(a + 1.3, 2.5 - long, 0.24), at(a + 1.3, 2.5, 0.24)]
        f = panels.face(k.red if i > 6 else k.lit, *quad)
        out += f if dot(f[0][1][0][1], n) > 0 else inside_out(f)
    write = solid.write(k.lit, "BAR", 0, -1.25, 0.55, 0.09, lambda a, b: tuple(o + a * p + b * q + 0.24 * w for o, p, q, w in zip(c, right, up, n)), n)
    out += write
    needle = []
    for a, r, b, q in ((-120, 2.25, 8, 0.24),):
        tip, l, m, tail = at(a, r, 0.42), at(a - 90, 0.13, 0.42), at(a + 90, 0.13, 0.42), at(a + 180, 0.55, 0.42)
        for f in (panels.face(k.needle, tip, l, m), panels.face(k.needle, l, tail, m)):
            needle += f if dot(f[0][1][0][1], n) > 0 else inside_out(f)
    needle += lathe(k.black, c, n, [(0.42, 0.24), (0.42, 0.55), (0, 0.58)], 20)
    return out, needle, c, n


class Looks:
    def __init__(self, glow, looks, extra, instruments):
        self.paint, self.chrome, self.black, self.satin = extra.paint, looks.chrome, looks.dark, looks.satin
        self.silver = glow.plain("alloy", diffuseColor=[0.60, 0.60, 0.61, 1], roughnessFactor=0.26, metallicFactor=0.85)
        self.shadow = glow.plain("alloy_shadow", diffuseColor=[0.16, 0.16, 0.165, 1], roughnessFactor=0.5, metallicFactor=0.5)
        self.gold = glow.plain("alloy_gold", diffuseColor=[0.62, 0.42, 0.13, 1], roughnessFactor=0.28, metallicFactor=0.8)
        self.graphite = glow.plain("alloy_graphite", diffuseColor=[0.050, 0.050, 0.054, 1], roughnessFactor=0.30, metallicFactor=0.5)
        self.anthracite = glow.plain("alloy_anthracite", diffuseColor=[0.17, 0.17, 0.18, 1], roughnessFactor=0.34, metallicFactor=0.75)
        self.steel, self.vinyl, self.red = looks.steel, looks.vinyl, looks.red
        self.wood = {n: glow.plain(n, diffuseMap=f"scharf_{n}_d.dds", normalMap=f"scharf_{n}_n.dds", diffuseColor=[*tint, 1], roughnessFactor=0.30, clearCoatFactor=1, clearCoatRoughnessFactor=0.06)
                     for n, tint in (("walnut", (0.62, 0.55, 0.50)), ("burr", (1.0, 0.92, 0.82)))}
        looks.repeat |= {self.wood["walnut"]: 22, self.wood["burr"]: 16}
        self.face = next(m for m in glow.names() if "dash_face" in m)
        self.line = glow.plain("pinstripe", diffuseColor=[0.70, 0.56, 0.30, 1], roughnessFactor=0.35, metallicFactor=0.4)
        self.lit, self.instruments = instruments.white, instruments
        self.needle = instruments.needle


def parts(kit, k):
    """[(slot, key, title, value, [(mesh, group)], jbeam text)], meshes"""
    uid, sheets = kit.uid, kit.sheets
    skin, front, rear = sheets.sheets["CarBody"], sheets.sheets["scharf_trim_bumper_f"], sheets.sheets["scharf_trim_bumper_r"]
    mesh, table = {}, []

    def add(key, groups):
        rows = []
        for g, tris in groups.items():
            if tris:
                n = f"{key}_{g.replace('scharf_', '').lower()}"
                mesh[f"{uid}_{n}"] = tris
                rows.append((n, g))
        return rows
    ahead, behind = (lambda q: q[1] > 185), (lambda q: q[1] < -187)
    chin = lambda d, low, mat: skirt(mat, front, 160, 11.0, (17.0, 163.0), [(-2.0, 13.4), (0.55, 13.0), (0.95, 12.4), (0.8 + 0.42 * d, 7.0), (d, low + 0.9), (d + 0.1, low + 0.2), (d - 0.5, low), (-1.5, low + 1.4), (-3.0, 6.0)], ahead)
    apron = lambda d, low: skirt(k.paint, rear, -156, 11.0, (-12.0, -168.0), [(-2.0, 20.0), (0.2, 18.4), (0.5 + 0.18 * d, 13.6), (0.6 + 0.55 * d, 8.0), (d, low + 1.0), (d - 0.3, low), (-1.5, low + 0.8), (-3.0, 6.0)], behind)
    # Wolfrath: everything.
    wide = flares(k.paint, sheets.sheets)
    for g, tris in {"scharf_trim_bumper_f": chin(4.2, -4.0, k.paint), "scharf_trim_bumper_r": apron(3.4, -1.5),
                    "scharf_boot": tail.wing(k.paint, k.vinyl), "scharf_bonnet": louvres(k, sheets)}.items():
        wide[g] = wide.get(g, []) + tris
    for g in ("scharf_trim_bumper_f", "scharf_trim_bumper_r"):  # the bumpers in body colour
        wide[g] += sheets.foil(k.paint, [t for t in sheets.sheets[g] if "mp_plastic_inst" in t[0]], 0.07)
    wide["CarBody"] = wide.get("CarBody", []) + sills(k.paint, skin, [(-1.0, 13.6), (0.8, 13.2), (2.6, 9.0), (3.8, 3.0), (3.7, 1.2), (3.0, 0.7), (-3.0, 1.2), (-4.0, 6.0)])
    table.append(("scharf_kit", "sturm", "Wolfrath Wide Body with Wing", 9800, add("sturm", wide), ""))
    small = {"scharf_trim_bumper_f": chin(2.2, -1.0, k.paint), **tail.lip(k.vinyl, sheets, 6.2, 17, 4.5)}
    table.append(("scharf_kit", "sperber", "Sperber Front Spoiler and Boot Lip", 1450, add("sperber", small), ""))
    skirt_ = apron(3.4, -1.5)
    wide["scharf_trim_bumper_r"] += livery.Sheets({"tail": skirt_}).shape(k.black, "tail", "rear", [rounded(-69.5, 0.2, -47.7, 11.6, 5.5, 8)], 0.06)
    # Lettering and lines.
    words = {}
    for view, s in (("left", -1), ("right", 1)):
        d = view[0]
        for g in (f"scharf_door_r{d}",):
            words[g] = letters.foil(sheets, k.line, g, view, "WOLFRATH", s * -66, 22.8, 4.2, "wide", 0.2)
    words["scharf_boot"] = black.badge(k.chrome, kit.skins["boot"], "STURM", 47.0, 66.9, 2.6, kit.edge, "wide", True)[0]
    table.append(("scharf_livery", "sturm", "Wolfrath Lettering", 90, add("sturm_words", words), ""))
    lines = {}
    for view, s in (("left", -1), ("right", 1)):
        d = view[0]
        for g in ("CarBody", f"scharf_door_f{d}", f"scharf_door_r{d}"):
            tris = []
            for z, h in ((57.2, 0.42), (58.4, 0.9)):
                a = [(s * y, z) for y in range(196, -236, -12)]
                b = [(u, v + h) for u, v in a]
                tris += sheets.band(k.line, g, view, a if s < 0 else a[::-1], b if s < 0 else b[::-1])
            lines[g] = lines.get(g, []) + tris
    table.append(("scharf_livery", "sperber", "Sperber Pinstripes", 160, add("sperber_lines", lines), ""))
    # Badges on the boot lid.
    lid = kit.skins["boot"]
    maker = black.badge(k.chrome, lid, "SPERBER", 47.0, 66.9, 2.5, kit.edge, "slim", True)[0]
    for key, title, text, mat, more in (("standard", "200B", "200B", kit.badge, []), ("black", "200B, Black", "200B", k.black, []), ("auto", "200B Auto", "200B", kit.badge, black.badge(kit.badge, lid, "Auto", -46.2, high=1.75, edge=kit.edge)[0]), ("270b", "270B", "270B", kit.badge, []), ("270tb", "270TB", "270TB", kit.badge, []), ("230b", "230B", "230B", kit.badge, []), ("230tb", "230TB", "230TB", kit.badge, []),
                                        ("b2", "Sperber B2 2.8", "B2 2.8", k.chrome, maker)):
        table.append(("scharf_badge", key, f"Badge: {title}", 20, add(f"badge_{key}", {"scharf_boot": black.badge(mat, lid, text, -58, high=3.3, edge=kit.edge, style="slim" if key == "b2" else "square")[0] + more,
                                                                                "CarBody": (dash.script(k.chrome, text) if key != "b2" else []) + bay.type_text(k.black, f"SCHARF {text}" if key != "b2" else "SPERBER B2", {"2": "G20R6", "7": "G27R6", "3": "G23R6"}[text[1] if text[1] in "73" else "2"] if key != "b2" else "G28R6")}), ""))
    for text in ("200B", "270B", "S30B"):                   # the same in the other typefaces, to choose from
        for style, title in list(letters.STYLES.items())[1:]:
            code = {"2": "G20R6", "7": "G27R6", "3": "SH30R6"}["3" if text[0] == "S" else text[1] if text[1] == "7" else "2"]
            table.append(("scharf_badge", f"{text.lower()}_{style}", f"Badge: {text}, {title} Letters", 20, add(f"badge_{text.lower()}_{style}", {
                "scharf_boot": black.badge(kit.badge, lid, text, -58, high=3.3, edge=kit.edge, style=style)[0], "CarBody": dash.script(k.chrome, text) + bay.type_text(k.black, f"SCHARF {text}", code)}), ""))
    # The studies: the same badge on the lid, the script where their dashboards have room for it.
    for key, where in (("test1", None), ("test2", (dash.along(24.5), 6.6))):
        script = dash.FRONT.text(k.chrome, "200B", *where, 1.5, 0.20, 0.12) if where else []
        table.append(("scharf_badge", key, f"Badge: 200B, {key.title()[:4]} {key[-1]}", 20, add(f"badge_{key}", {"scharf_boot": black.badge(kit.badge, lid, "200B", -58, high=3.3, edge=kit.edge)[0],
                                                                                                           "CarBody": script + bay.type_text(k.black, "SCHARF 200B", "G20R6")}), ""))
    # Boost gauge, and Sperber's plaque.
    pod, needle, centre, axis = gauge(k)
    across = unit(cross(axis, (0, 0, 1)))
    f = kit.Frame(uid, "boost", kit.world(centre), kit.world(axis, True), kit.world(across, True))
    mesh[f"{uid}_boost_pod"], mesh[f"{uid}_boost_needle"] = pod, f.local(needle, kit.world)
    row = f.row("turboBoost", f"{uid}_boost_needle", -16.55, 0, 14.5)
    table.append(("scharf_equipment", "boost", "Wolfrath Boost Gauge", 190, [("boost_pod", "CarBody")],
                  kit.structure(f.nodes(), {"weight": 0.1, "spring": 20000, "damp": 10, "deform": 4000, "strength": 9000}) + kit.props([row])))
    mesh[f"{uid}_abs_lamp"] = cluster.abs_lamp(k.instruments)
    table.append(("Camso_ABS", "scharf", "Anti-Lock Braking System", 1900, [("abs_lamp", "CarBody")],
                  '\t\t"pressureWheels": [\n\t\t\t["name", "hubGroup", "group", "node1:", "node2:", "nodeS", "nodeArm:", "wheelDir"],\n\t\t\t{"enableABS":true}, {"absHz":60},\n\t\t],\n'))
    mesh[f"{uid}_plaque"] = plaque(k)
    table.append(("scharf_equipment", "plaque", "Sperber Plaque No. 028", 60, [("plaque", "CarBody")], ""))
    for n, title in (("walnut", "Walnut"), ("burr", "Burr Walnut")):
        table.append(("scharf_wood", n, f"{title} Veneer", 480, add(f"wood_{n}", {"CarBody": veneer(k.wood[n], k.face, kit.wooden["dashboard"])}), ""))
    return table, mesh


def veneer(mat, face, tris):
    """Wood on the dashboard's flat facings, with all their openings. The clock and the heater keep their printed faces."""
    clock, heater = dash.stack("vents"), dash.stack("heater")
    flat = lambda p, q: [dot(solid.sub(q, p.o), w) for w in (p.r, p.u)]
    beside = lambda q: max(abs(flat(heater, q)[0]) - 9.45, abs(flat(heater, q)[1]) - 3.55)
    around = lambda q: math.hypot(*flat(clock, q)) - 2.6
    wood = [(m, t) for m, t in tris if m == face]
    wood = [t for t in wood if min(beside(q) for q, _, _ in t[1]) > -0.02]
    near = [t for t in wood if min(math.dist(q, clock.o) for q, _, _ in panels.fine([t], 2.0)[0][1]) < 14 or max(math.dist(q, clock.o) for q, _, _ in t[1]) < 30]
    wood = [t for t in wood if t not in near] + panels.clip(panels.fine(near, 0.8), around)[0]
    return [(mat, [(panels.add(p, unit(n), 0.05), n, uv) for p, n, uv in t]) for _, t in wood]


def plaque(k):
    """A small numbered plate on the glovebox lid."""
    p = dash.FRONT
    c = (dash.RIGHT + 9.0, 0)
    w, h = 5.6, 2.4
    u, v = dash.along(c[0]), dash.BAND + 4.6
    out = p.plate(k.chrome, rounded(u - w / 2 - 0.12, v - h / 2 - 0.12, u + w / 2 + 0.12, v + h / 2 + 0.12, 0.3, 4), [], 0.12) + p.plate(k.black, rounded(u - w / 2, v - h / 2, u + w / 2, v + h / 2, 0.25, 4), [], 0.16)
    return out + p.text(k.line, "SPERBER", u, v + 0.45, 0.62, 0.10, 0.19) + p.text(k.line, "B2 2.8 - 028", u, v - 0.55, 0.42, 0.07, 0.19)
