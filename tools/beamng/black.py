"""The 200B Black Edition: engine, viscous differential, trim package, wheels, exhaust and badge.

The engine is an estimate from the lore's target (143 hp, 7,000 rpm) until it is built in Automation.
"""
import json
import math
import re
from types import SimpleNamespace

import finish
import letters
import lamps
import panels
import solid
from solid import sub
from vectors import cross, unit

CODE = "G20R6-14N70-A"
REDLINE = 7000
# Net torque against the standard engine: a longer cam gives a little away low down and gains at the top.
GAIN = ((0, 1.0), (1000, 0.98), (2200, 0.985), (3500, 1.03), (4700, 1.075), (5500, 1.115), (6300, 1.140), (6700, 1.185), (7000, 1.210))
HP = 745.7
BLOWN = 0.90                                                # how much of the pressure arrives as torque
VISCOUS = {"viscousCoef": 12, "viscousTorque": 140}

HIGH = 2.1                                                  # badge letters, cm


def between(table, x):
    for (a, p), (b, q) in zip(table, table[1:]):
        if x <= b:
            return p + (q - p) * (x - a) / (b - a)
    return table[-1][1]


BLACK = SimpleNamespace(code=CODE, title="Black Edition", redline=REDLINE, value=7400, gain=GAIN, boost=None)


SPARE = 400                                                 # the limiter can be set this much higher on the tuning screen


def limiter(redline, last):
    """The slider for the rev limit: from well below the red line to as far as the engine's figures reach."""
    return [["name", "type", "unit", "category", "default", "min", "max", "title", "description"],
            ["$scharfRevLimit", "range", "RPM", "Engine", redline, redline - 1500, last, "Rev Limit", "Where the ignition cuts out. Above the red line the engine makes less power and wears faster", {"subCategory": "RPM Limit", "stepDis": 50}]]


def longer(uid, text, redline):
    """The exported engine's own file, with figures beyond its red line and the same slider."""
    copy, *_ = engine(uid, text, "base", SimpleNamespace(code="", title="", redline=redline, value=0, gain=((0, 1.0), (9000, 1.0)), boost=None))
    for a, b in (('"torque":[', '"frictionTorque":['), ('"frictionTorque":[', '"hasRevLimiter"')):
        new = copy[copy.index(a):copy.index(b)]
        text = text[:text.index(a)] + new + text[text.index(b):]
    code = re.search(r'"Camso_Engine_(\w+)"\s*:\s*\{', text)[1]
    i = text.index(f'"Camso_EngineManagement_{code}": {{')
    j = text.index('"revLimiterRPM":', i)
    part = text[i:j].replace('"slots"', f'"variables": {json.dumps(limiter(redline, redline + SPARE))},\n\t\t"slots"', 1)
    rest, n = re.subn(rf'^"revLimiterRPM":{redline}', '"revLimiterRPM":"$scharfRevLimit"', text[j:])
    if n != 1 or "$scharfRevLimit" not in part:
        raise SystemExit("patch failed: rev limit of the exported engine")
    return text[:i] + part + rest


def engine(uid, text, key="black", spec=BLACK):
    """A copy of the exported engine with other torque and another limit. Returns the part file and (hp, Nm, rpm of each).

    spec.boost: bar over the engine speed at full throttle. The torque table then holds the boosted figures, and its last
    column the pressure they need; the engine's own code takes off what the turbocharger does not deliver.
    """
    old = re.search(r'"(Camso_Engine_(\w+))"\s*:\s*\{', text)
    code = old[2]
    start = old.start()
    end = re.search(rf'"Camso_EngineManagement_{code}"\s*:', text).start()
    part = text[start:end].rstrip().rstrip(",")
    head, tail = part.index('"torque":['), part.index('"frictionTorque":[')
    row = re.compile(r"\[(\d+), (\d+), (-?[\d.]+), ([\d.]+), ([\d.]+)\],")
    rows = [tuple(map(float, m)) for m in row.findall(part[head:tail])]
    drag = [tuple(map(float, m)) for m in re.findall(r"\[(\d+), ([\d.]+)\],", part[tail:part.index('"hasRevLimiter"')])]
    last = int(max(r[1] for r in rows))
    more = range(last + 100, spec.redline + SPARE + 101, 100)
    slope = (drag[-1][1] - drag[-6][1]) / 5
    drag += [(r, drag[-1][1] + slope * (r - last) / 100) for r in more]
    full = {r[1]: r[2] for r in rows if r[0] == 100}
    down = (full[last] - full[last - 400]) / 4
    full |= {r: full[last] + down * (r - last) / 100 for r in more}
    new = {r: (t - between(drag, r)) * between(spec.gain, r) + between(drag, r) if t > between(drag, r) else t for r, t in full.items()}
    out, by = [], {}
    for r in rows:
        by.setdefault(r[0], []).append(r)
    for throttle, rs in by.items():
        seen = [(r, t, f, p) for _, r, t, f, p in rs]
        share = lambda t, r: t * new[r] / full[r] if t > 0 and full[r] > 0 else t
        out += [(throttle, r, share(t, r), f * (new[r] / full[r] if full[r] > 0 else 1), p) for r, t, f, p in seen]
        (_, t0, f0, _), (_, t1, f1, p1) = seen[-5], seen[-1]
        for k, r in enumerate(more, 1):
            out.append((throttle, r, share(t1 + k * (t1 - t0) / 4, r), max(0, f1 + k * (f1 - f0) / 4) * new[r] / full[r], p1))
    if spec.boost:
        extra = lambda throttle, r: between(spec.boost, r) * min(1, max(0, (throttle - 15) / 70))
        thick = lambda t, b: t * (1 + BLOWN * b) if t > 0 else t
        out = [(a, r, thick(t, extra(a, r)), f * (1 + extra(a, r)), 1 + extra(a, r)) for a, r, t, f, _ in out]
        new = {r: thick(t, extra(100, r)) for r, t in new.items()}
    table = "\n".join(f"\t\t\t[{a:g}, {b:g}, {c:.2f}, {d:.2f}, {e:.2f}]," for a, b, c, d, e in out)
    friction = "\n".join(f"\t\t\t[{r:g}, {t:.2f}]," for r, t in drag)
    lines = part[tail:part.index('"hasRevLimiter"')]
    lines = re.sub(r"(?:^\s*\[\d+, [\d.]+\],\s*?\n)+", friction + "\n", lines, count=1, flags=re.M)
    part = (part[:head] + '"torque":[\n\t\t\t\t["throttle", "rpm", "torque","FuelUsed", "Pressure"],\n' + table + "\n\t\t\t],\n\t\t\t"
            + lines + part[part.index('"hasRevLimiter"'):])
    part = part.replace(f'"{old[1]}"', f'"Camso_Engine_{key}_{uid}"', 1)
    part, a = re.subn(r'"name":"[^"]*"', f'"name":"G-I6 {spec.code}"', part, count=1)
    part, b = re.subn(r'"value": 6000', f'"value": {spec.value}', part, count=1)
    part, c = re.subn(rf'(\["Camso_EngineManagement_{code}", )"Camso_EngineManagement_{code}"', rf'\1"Camso_EngineManagement_{key}_{uid}"', part, count=1)
    if spec.boost:
        part, d = re.subn(rf'(\["Camso_Turbo_{code}", )""', rf'\1"scharf_turbo_{key}_{uid}"', part, count=1)
        if d != 1:
            raise SystemExit("patch failed: slot for the turbocharger")
    if (a, b, c) != (1, 1, 1) or len(out) != len(rows) + len(by) * len(more):
        raise SystemExit(f"patch failed: engine {key} {(a, b, c, len(out), len(rows))}")
    chip = {f"Camso_EngineManagement_{key}_{uid}": {
        "information": {"authors": "SeZ09", "name": f"{spec.title} Engine Management", "value": 700},
        "slotType": f"Camso_EngineManagement_{code}",
        "slots": [["type", "default", "description"], ["Camso_SpeedLimiter", "Camso_SpeedLimiter_off", "Speed Limiter", {"coreSlot": True}]],
        "mainEngine": {"hasRevLimiter": True, "revLimiterRPMDrop": 100, "revLimiterRPM": "$scharfRevLimit"},
        "variables": limiter(spec.redline, spec.redline + SPARE)}}
    net = {r: t - between(drag, r) for r, t in new.items() if r <= spec.redline}
    power = max((t * r * math.pi / 30 / HP, r) for r, t in net.items())
    return "{\n\t" + part + ",\n" + json.dumps(chip, indent=1).strip()[1:-1] + "\n}\n", power, max((t, r) for r, t in net.items())


def differential(uid):
    return {f"Camso_differential_rear_viscous_{uid}": {
        "information": {"authors": "SeZ09", "name": "200B Black Edition Viscous Limited-Slip Differential", "value": 900},
        "slotType": "Camso_differential_rear",
        "slots": [["type", "default", "description"], ["Camso_halfshafts_rear", "Camso_halfshafts_rear", "Rear Halfshafts"],
                  ["Camso_finaldrive_rear", "Camso_finaldrive_rear_5.08", "Rear Final Drive", {"coreSlot": True}]],
        "powertrain": [["type", "name", "inputName", "inputIndex"],
                       ["differential", "rearDiff", "rearDriveShaft", 1,
                        {"diffType": "viscous", **VISCOUS, "uiName": "Rear Differential", "defaultVirtualInertia": 0.25, "friction": 3.6}]]}}


def smoked(uid, glow):
    """Darker copies of the tail lamp glasses, lit like the originals."""
    out = {}
    for short, tint, colour in (("fixtureglass_brakelight_009", (0.10, 0.012, 0.010), [1, 0.017, 0.008]),
                                ("fixtureglass_indicatorlight_005", (0.10, 0.045, 0.012), [1, 0.32, 0.02]),
                                ("fixtureglass_reversinglight_007", (0.10, 0.10, 0.10), [0.75, 0.75, 0.70])):
        light = {"fixtureglass_brakelight_009": {"taillight_filament": 0.28, "brakelight_filament": 1, "rearfog_filament": 0.9},
                 "fixtureglass_reversinglight_007": {"reverselight_filament": 1}}.get(short, {})
        out[short] = light, tint, colour
    made = {}
    for short, (light, tint, colour) in out.items():
        base = glow.old[glow.full[short]]["Stages"][0]
        for side in ("l", "r") if not light else ("",):
            fn = light or {f"signal_{side.upper()}_filament": 1}
            made[short, side] = glow.add(f"smoked_{short[13:16]}{side}", short, fn, colour,
                                         diffuseColor=[*tint, base["diffuseColor"][3]])
    return made


def rearward(t):
    (ax, _, az), (bx, _, bz), (cx, _, cz) = (p for p, _, _ in t)
    return (bz - az) * (cx - ax) - (bx - ax) * (cz - az) < 0


def badge(material, skin, text="BLACK EDITION", start=35.5, foot=66.6, high=HIGH, edge=None, style="square", middle=False):
    """Raised letters on the boot lid: the model code on the left, the edition on the right. Returns them and where they end."""
    flat = [[p for p, _, _ in t] for _, t in skin if finish.centre(t)[1] < -228 and 62 < finish.centre(t)[2] < 75]

    def surface(x, z):
        best = None
        for a, b, c in flat:
            d = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
            if abs(d) < 1e-9:
                continue
            u = ((x - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / d
            v = ((b[0] - a[0]) * (z - a[2]) - (x - a[0]) * (b[2] - a[2])) / d
            if u >= -1e-6 and v >= -1e-6 and u + v <= 1 + 1e-6:
                y = a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1])
                best = y if best is None else min(best, y)
        if best is None:
            raise SystemExit(f"patch failed: no boot lid at {x:.1f}, {z:.1f}")
        return best
    if middle:
        start -= letters.measure(style, text, high) / 2
    shapes = letters.row(style, text, start, foot, high)
    at = lambda x, z, h: (x, surface(x, z) + 0.12 - h, z)
    a, b = at(start, foot, 0), at(start, foot + high, 0)
    lean = unit((0, -(b[2] - a[2]), b[1] - a[1]))
    out = letters.solids(edge, shapes, at, lean, 0.26, 0.04, 0.10) if edge else []     # a dark foot sets chrome off from silver paint
    return out + letters.solids(material, shapes, at, lean, 0.50, 0.07), start + letters.measure(style, text, high)


def triangles(body, name):
    """An exported mesh as triangles."""
    i = body.index(f'<geometry id="{name}')
    geo = body[i:body.index("</geometry>", i)]
    arrays = {}
    for key, n in (("POSITION", 3), ("Normal0", 3), ("UV0", 2)):
        raw = re.search(rf'<float_array id="[^"]*-{key}-array"[^>]*>([^<]*)<', geo)[1].split()
        arrays[key] = [tuple(map(float, raw[k:k + n])) for k in range(0, len(raw), n)]
    out = []
    for m in re.finditer(r'<triangles count="\d+" material="([^"]+)">(.*?)<p>([^<]*)</p>', geo, re.S):
        idx, step = list(map(int, m[3].split())), m[2].count("<input")
        out += [(m[1], [(arrays["POSITION"][idx[j]], arrays["Normal0"][idx[j + 1]], arrays["UV0"][idx[j + 2]]) for j in (k, k + step, k + 2 * step)])
                for k in range(0, len(idx), 3 * step)]
    return out


def caps(uid, body, texts, looks):
    """The eagle on a black cap in the middle of each standard wheel. Returns the wheel files with one more mesh, and the meshes."""
    eagle = triangles(body, re.search(rf'<geometry id="({uid}_efixturetype__eft_badge_text_prop_\w+?)-', body)[1])
    k, out, mesh = 0.80, {}, {}
    for axle, text in texts.items():
        row = re.search(rf'"({uid}_wheel_\w+)"', text)[1]
        front = max(p[0] for _, t in triangles(body, row) for p, _, _ in t if math.hypot(p[1], p[2]) < 4) + 0.04
        turn = lambda v: (v[1], -v[0], v[2])                # the steering wheel faces y, a wheel faces x
        lay = lambda p: tuple(k * c + o for c, o in zip(turn(p), (front + 0.03, 0, 0)))
        ring = solid.lathe(looks.chrome, (front - 0.5, 0, 0), (1, 0, 0), [(2.86, 0), (2.86, 0.50), (2.80, 0.58), (2.68, 0.60), (2.60, 0.54), None, (2.60, 0.52)], 48)
        disc = solid.lathe(looks.satin, (front, 0, 0), (1, 0, 0), [(2.62, 0.02), None, (0, 0.02)], 48)
        name = f"{uid}_wheelcap_{axle}"
        mesh[name] = ring + disc + [(m, [(lay(p), turn(n), uv) for p, n, uv in t]) for m, t in eagle]
        out[axle], n = re.subn(rf'^(.*)"{row}"(.*)$', rf'\1"{row}"\2\n\1"{name}"\2', text, flags=re.M)
        if n != 2:
            raise SystemExit(f"patch failed: wheel caps {n}")
    return out, mesh


def wheels(uid, body, texts, glow, looks):
    """The exported steel wheels in gloss black with a polished lip."""
    parts, mesh = [], {}
    for axle, text in texts.items():
        name = re.search(rf'"({uid}_wheel_\w+)"', text)[1]
        tris = []
        for mat, t in triangles(body, name):
            if "brushedsteel" in mat:
                far = min(math.hypot(p[1], p[2]) for p, _, _ in t)
                mat = looks.chrome if far > 16.95 else looks.dark
            tris.append((mat, t))
        mesh[f"{uid}_wheel_black_{axle}"] = tris
        start = {"F": "front", "R": "rear"}[axle]
        text = text.replace(f'"Camso_wheels_{start}_{uid}"', f'"Camso_wheels_{start}_black_{uid}"', 1).replace(f'"{name}"', f'"{uid}_wheel_black_{axle}"')
        text, n = re.subn(r'"name":"[^"]*"', f'"name":"Black Edition 195/65 R15 Wheels, {start.title()}"', text, count=1)
        if n != 1 or name in text:
            raise SystemExit("patch failed: Black Edition wheels")
        parts.append(text)
    return parts, mesh


# Trims with tail lamps of their own: title, price, the trim they build on, the drawing in faces.py
TAILS = {"1986": ("1986 B1: Ribbed Tail Lamps round the Corner", 340, "standard", "b1"), "1986_sharp": ("1986 B2: Black Panel between the Lamps", 360, "standard", "b2"), "1986_grand": ("1986 B3: L-Shaped Tail Lamps", 360, "standard", "b3"),
         "rennsport": ("Rennsport Trim: Black, with the B2 Lamps", 980, "shadow", "b2"), "ornias_l": ("Ornias 200L: Full-Width Lamps in Chrome", 0, "standard", "c1"), "ornias_s": ("Ornias 200STX: Black Panel, Round Brake Lamps", 0, "shadow", "c2"),
         "test2_shield": ("Test 2 D1: Arrow Recess", 0, "standard", "d1"), "test2_italian": ("Test 2 D2: Walnut Panel", 0, "standard", "d2"), "test2_state": ("Test 2 D3: One Lamp across the Rear", 0, "standard", "d3")}


def packages(uid, look, looks, place, skins, studies, glow):
    """The trim packages: chrome, or black with smoked lamps and twin pipes, with the Black Edition's badge or without."""
    glass = smoked(uid, glow)
    edition, end = badge(looks.chrome, skins["boot"])
    if end > 61:
        raise SystemExit(f"patch failed: badge ends at {end}")
    mesh, rows = {}, {"standard": [], "black": []}

    def swap(m, t):
        if m == looks.chrome:
            return looks.dark
        for (short, side), new in glass.items():
            if short in m and (not side or (side == "l") == (t[0][0][0] < 0)):
                return new
        return m
    for host in ("tail", "plate"):                          # the same with every trim
        mesh[f"{uid}_look_{host}"] = look.pop(host)
        for kind in ("standard", "black"):
            rows[kind].append(f'\t\t\t["{uid}_look_{host}", ["{"CarBody" if host == "tail" else "scharf_boot"}"], [], {place}],')
    for host, tris in look.items():
        group = "CarBody" if host in ("lens", "lampframe") else host.removeprefix("grip_")
        mesh[f"{uid}_look_{host}"] = tris
        mesh[f"{uid}_black_{host}"] = [(looks.dark if host == "lampframe" else swap(m, t), t) for m, t in tris]
        for kind, prefix in (("standard", "look"), ("black", "black")):
            rows[kind].append(f'\t\t\t["{uid}_{prefix}_{host}", ["{group}"], [], {place}],')
    mesh[f"{uid}_black_badge"] = edition
    rows["black"] += [f'\t\t\t["{uid}_black_badge", ["scharf_boot"], [], {place}],']
    rows["shadow"] = [r for r in rows["black"] if "_black_badge" not in r]
    for kind, (name, value, base, shape) in TAILS.items():                    # rears of their own
        groups, plate = studies[shape]
        gone = "lens|lampframe|tail" + ("" if plate else "|plate|scharf_boot")
        rows[kind] = [r for r in rows[base] if not re.search(f"_({gone})\"", r)]
        for group, tris in groups.items():
            mesh[n := f"{uid}_tail_{shape}_{group.removeprefix('scharf_').lower()}"] = tris
            rows[kind].append(f'\t\t\t["{n}", ["{group}"], [], {place}],')
    text = ",\n".join(
        f'\t"scharf_look_{kind}_{uid}": {{\n\t\t"information": {{"authors":"SeZ09", "name":"{name}", "value":{value}}},\n\t\t"slotType": "scharf_look",\n'
        f'\t\t"flexbodies": [\n\t\t\t["mesh", "[group]:", "nonFlexMaterials"],\n' + "\n".join(rows[kind]) + "\n\t\t]\n\t}"
        for kind, name, value in (("standard", "Standard Trim, Chrome", 300), ("black", "Black Edition Trim", 900), ("shadow", "Black Trim without Badge", 860),
                                  *((kind, name, value) for kind, (name, value, *_) in TAILS.items())))
    return "{\n" + text + "\n}\n", mesh
