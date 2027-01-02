"""The 200B Black Edition: engine, viscous differential, trim package, wheels, exhaust and badge.

The engine is an estimate from the lore's target (143 hp, 7,000 rpm) until it is built in Automation.
"""
import json
import math
import re
from types import SimpleNamespace

import finish
import lamps
import panels
import solid
from skins import GROUP
from solid import sub
from vectors import cross, unit

CODE = "G20R6-14N70-A"
REDLINE = 7000
# Net torque against the standard engine: a longer cam gives a little away low down and gains at the top.
GAIN = ((0, 1.0), (1000, 0.98), (2200, 0.985), (3500, 1.03), (4700, 1.075), (5500, 1.115), (6300, 1.140), (6700, 1.185), (7000, 1.210))
HP = 745.7
BLOWN = 0.90                                                # how much of the pressure arrives as torque
VISCOUS = {"viscousCoef": 12, "viscousTorque": 140}

PEN, HIGH = 0.34, 2.1                                        # badge letters, cm
LETTER = {"A": [[(0, 0), (.5, 1), (1, 0)], [(.2, .36), (.8, .36)]],
          "B": [[(0, 0), (0, 1), (.7, 1), (.92, .86), (.92, .66), (.7, .53), (0, .53)], [(.7, .53), (1, .37), (1, .15), (.75, 0), (0, 0)]],
          "C": [[(1, .82), (.78, 1), (.22, 1), (0, .8), (0, .2), (.22, 0), (.78, 0), (1, .18)]],
          "D": [[(0, 0), (0, 1), (.65, 1), (1, .72), (1, .28), (.65, 0), (0, 0)]], "E": [[(.95, 1), (0, 1), (0, 0), (.95, 0)], [(0, .52), (.8, .52)]],
          "I": [[(0, 0), (0, 1)]], "K": [[(0, 0), (0, 1)], [(.95, 1), (0, .42)], [(.32, .62), (1, 0)]], "L": [[(0, 1), (0, 0), (.9, 0)]],
          "N": [[(0, 0), (0, 1), (1, 0), (1, 1)]], "O": [[(.25, 0), (0, .25), (0, .75), (.25, 1), (.75, 1), (1, .75), (1, .25), (.75, 0), (.25, 0)]],
          "3": [[(0, .84), (.22, 1), (.76, 1), (.95, .85), (.95, .68), (.74, .54), (.4, .54)], [(.74, .54), (1, .39), (1, .17), (.77, 0), (.22, 0), (0, .17)]],
          "7": [[(0, 1), (1, 1), (.35, 0)]], "8": [[(.25, 0), (0, .2), (0, .38), (.22, .53), (.78, .53), (1, .38), (1, .2), (.75, 0), (.25, 0)], [(.22, .53), (.06, .66), (.06, .84), (.26, 1), (.74, 1), (.94, .84), (.94, .66), (.78, .53)]],
          ".": [[(.4, 0), (.4, .08)]], "S": [[(1, .82), (.78, 1), (.22, 1), (0, .82), (0, .66), (.2, .54), (.8, .46), (1, .34), (1, .18), (.78, 0), (.22, 0), (0, .18)]],
          "T": [[(0, 1), (1, 1)], [(.5, 1), (.5, 0)]], "2": [[(0, .8), (.22, 1), (.78, 1), (1, .8), (1, .6), (0, 0), (1, 0)]],
          "0": [[(.25, 0), (0, .25), (0, .75), (.25, 1), (.75, 1), (1, .75), (1, .25), (.75, 0), (.25, 0)]]}


def between(table, x):
    for (a, p), (b, q) in zip(table, table[1:]):
        if x <= b:
            return p + (q - p) * (x - a) / (b - a)
    return table[-1][1]


BLACK = SimpleNamespace(code=CODE, title="Black Edition", redline=REDLINE, value=7400, gain=GAIN, boost=None)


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
    more = range(last + 100, spec.redline + 101, 100)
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
        "mainEngine": {"hasRevLimiter": True, "revLimiterRPMDrop": 100, "revLimiterRPM": spec.redline}}}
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


def badge(material, skin, text="BLACK EDITION", start=35.5, foot=66.6, high=HIGH, edge=None):
    """Raised letters on the boot lid: the model code on the left, the edition on the right."""
    size = high / HIGH
    pen = PEN * size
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
    out, x = [], start
    for c in text:
        if c == " ":
            x += 1.1 * size
            continue
        wide = 0 if c == "I" else 1.25 * size
        for path in LETTER[c]:
            pts = [(x + a * wide, foot + b * high) for a, b in path]
            steps = []                                      # short enough to follow the lid's curve
            for a, b in zip(pts, pts[1:]):
                n = math.ceil(math.dist(a, b) / 0.7)
                steps += [tuple(p + (q - p) * i / n for p, q in zip(a, b)) for i in range(n)]
            steps.append(pts[-1])
            for mat, grow, off in ((edge, 2.15, 0.16), (material, 1, 0.34)) if edge else ((material, 1, 0.28),):     # a dark foot sets chrome off from silver paint
                stroke = solid.pen(mat, steps, pen * grow, lambda x, z: (x, surface(x, z) - off, z), (0, -1, 0))
                stroke = [(m, t if rearward(t) else [t[0], t[2], t[1]]) for m, t in stroke]
                out += solid.raised(mat, stroke, (0, -1, 0), 0.5)
        x += wide + 0.62 * size
    # One normal for all the faces, so that the letters shine as one piece although the lid is curved.
    faces = [t for _, t in out if all(n == (0, -1, 0) for _, n, _ in t)]
    lean = unit(tuple(map(sum, zip(*(cross(sub(t[1][0], t[0][0]), sub(t[2][0], t[0][0])) for t in faces)))))
    return [(m, [(p, lean if n == (0, -1, 0) else n, uv) for p, n, uv in t]) for m, t in out], x


def exhaust(looks):
    """Twin 80 mm tail pipes and a rear box that hides the standard one."""
    out = solid.case(looks.satin, (-68.6, -229.5, 1.6), (-48.4, -204, 10.6), 3.6, 0.8, 6)
    for x in (-63.2, -54.0):
        pipe = finish.rod(looks.chrome, (x, -228, 5.9), (x, -242.5, 5.9), 4.0, 24)
        mouth = [t for t in pipe if all(p[1] < -242 for p, _, _ in t[1])]
        out += [t for t in pipe if t not in mouth]
        inner = finish.rod(looks.dark, (x, -230, 5.9), (x, -242.5, 5.9), 3.65, 24)
        out += [t for t in inner if not all(p[1] < -242 for p, _, _ in t[1])]
        for i in range(24):                                  # rolled edge
            a, b = (2 * math.pi * k / 24 for k in (i, i + 1))
            at = lambda k, r: (x + r * math.cos(k), -242.5, 5.9 + r * math.sin(k))
            out += panels.face(looks.chrome, at(a, 3.65), at(b, 3.65), at(b, 4.0), at(a, 4.0))
    return out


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


def packages(uid, look, looks, place, skins, tip, studies, glow):
    """The trim packages: chrome, or black with smoked lamps and twin pipes, with the Black Edition's badge or without."""
    glass = smoked(uid, glow)
    letters, end = badge(looks.chrome, skins["boot"])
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
    mesh[f"{uid}_black_badge"] = letters
    mesh[f"{uid}_black_exhaust"], mesh[f"{uid}_look_exhaust"] = exhaust(looks), tip
    rows["standard"].append(f'\t\t\t["{uid}_look_exhaust", ["{GROUP}"], [], {place}],')
    rows["black"] += [f'\t\t\t["{uid}_black_badge", ["scharf_boot"], [], {place}],',
                      f'\t\t\t["{uid}_black_exhaust", ["{GROUP}"], [], {place}],']
    rows["shadow"] = [r for r in rows["black"] if "_black_badge" not in r]
    mesh[f"{uid}_ribbed_lens"] = lamps.ribbed(look["lens"])
    for kind, base in (("1986", "standard"), ("rennsport", "shadow")):     # ribbed glass in its usual colours
        rows[kind] = [r.replace(f"{uid}_look_lens", f"{uid}_ribbed_lens").replace(f"{uid}_black_lens", f"{uid}_ribbed_lens") for r in rows[base]]
    for kind, base in (("band", "shadow"), ("arrow", "standard")):           # the studies bring a rear of their own
        rows[kind] = [r for r in rows[base] if not re.search("_(lens|lampframe|tail|plate|scharf_boot)\"", r)]
        for group, tris in studies[kind].items():
            mesh[n := f"{uid}_study_{kind}_{group.removeprefix('scharf_').lower()}"] = tris
            rows[kind].append(f'\t\t\t["{n}", ["{group}"], [], {place}],')
    text = ",\n".join(
        f'\t"scharf_look_{kind}_{uid}": {{\n\t\t"information": {{"authors":"SeZ09", "name":"{name}", "value":{value}}},\n\t\t"slotType": "scharf_look",\n'
        f'\t\t"flexbodies": [\n\t\t\t["mesh", "[group]:", "nonFlexMaterials"],\n' + "\n".join(rows[kind]) + "\n\t\t]\n\t}"
        for kind, name, value in (("standard", "Standard Trim, Chrome", 300), ("black", "Black Edition Trim", 900), ("shadow", "Black Trim without Badge", 860),
                                  ("1986", "1986 Trim, Chrome and Ribbed Tail Lamps", 340), ("rennsport", "Rennsport Trim, Black with Ribbed Tail Lamps", 980),
                                  ("band", "Test 1: Black Trim, Red Band across the Rear", 900), ("arrow", "Test 2: Chrome Trim, Slanted Lamps, Arrow Recess", 600)))
    return "{\n" + text + "\n}\n", mesh
