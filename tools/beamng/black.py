"""The 200B Black Edition: engine, viscous differential, trim package, wheels, exhaust and badge.

The engine is an estimate from the lore's target (143 hp, 7,000 rpm) until it is built in Automation.
"""
import json
import math
import re

from PIL import Image, ImageDraw

import finish
import panels
import solid
from solid import sub
from vectors import cross, unit

CODE = "G20R6-14N70-A"
REDLINE = 7000
# Net torque against the standard engine: a longer cam gives a little away low down and gains at the top.
GAIN = ((0, 1.0), (1000, 0.98), (2200, 0.985), (3500, 1.03), (4700, 1.075), (5500, 1.115), (6300, 1.140), (6700, 1.185), (7000, 1.210))
HP = 745.7
VISCOUS = {"viscousCoef": 12, "viscousTorque": 140}

PEN, HIGH = 0.34, 2.1                                        # badge letters, cm
LETTER = {"A": [[(0, 0), (.5, 1), (1, 0)], [(.2, .36), (.8, .36)]],
          "B": [[(0, 0), (0, 1), (.7, 1), (.92, .86), (.92, .66), (.7, .53), (0, .53)], [(.7, .53), (1, .37), (1, .15), (.75, 0), (0, 0)]],
          "C": [[(1, .82), (.78, 1), (.22, 1), (0, .8), (0, .2), (.22, 0), (.78, 0), (1, .18)]],
          "D": [[(0, 0), (0, 1), (.65, 1), (1, .72), (1, .28), (.65, 0), (0, 0)]], "E": [[(.95, 1), (0, 1), (0, 0), (.95, 0)], [(0, .52), (.8, .52)]],
          "I": [[(0, 0), (0, 1)]], "K": [[(0, 0), (0, 1)], [(.95, 1), (0, .42)], [(.32, .62), (1, 0)]], "L": [[(0, 1), (0, 0), (.9, 0)]],
          "N": [[(0, 0), (0, 1), (1, 0), (1, 1)]], "O": [[(.25, 0), (0, .25), (0, .75), (.25, 1), (.75, 1), (1, .75), (1, .25), (.75, 0), (.25, 0)]],
          "T": [[(0, 1), (1, 1)], [(.5, 1), (.5, 0)]], "2": [[(0, .8), (.22, 1), (.78, 1), (1, .8), (1, .6), (0, 0), (1, 0)]],
          "0": [[(.25, 0), (0, .25), (0, .75), (.25, 1), (.75, 1), (1, .75), (1, .25), (.75, 0), (.25, 0)]]}


def between(table, x):
    for (a, p), (b, q) in zip(table, table[1:]):
        if x <= b:
            return p + (q - p) * (x - a) / (b - a)
    return table[-1][1]


def engine(uid, text):
    """A copy of the exported engine with more air at the top. Returns the part file and (hp, Nm, rpm of each)."""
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
    more = range(last + 100, REDLINE + 101, 100)
    slope = (drag[-1][1] - drag[-6][1]) / 5
    drag += [(r, drag[-1][1] + slope * (r - last) / 100) for r in more]
    full = {r[1]: r[2] for r in rows if r[0] == 100}
    down = (full[last] - full[last - 400]) / 4
    full |= {r: full[last] + down * (r - last) / 100 for r in more}
    new = {r: (t - between(drag, r)) * between(GAIN, r) + between(drag, r) if t > between(drag, r) else t for r, t in full.items()}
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
    table = "\n".join(f"\t\t\t[{a:g}, {b:g}, {c:.2f}, {d:.2f}, {e:.2f}]," for a, b, c, d, e in out)
    friction = "\n".join(f"\t\t\t[{r:g}, {t:.2f}]," for r, t in drag)
    lines = part[tail:part.index('"hasRevLimiter"')]
    lines = re.sub(r"(?:^\s*\[\d+, [\d.]+\],\s*?\n)+", friction + "\n", lines, count=1, flags=re.M)
    part = (part[:head] + '"torque":[\n\t\t\t\t["throttle", "rpm", "torque","FuelUsed", "Pressure"],\n' + table + "\n\t\t\t],\n\t\t\t"
            + lines + part[part.index('"hasRevLimiter"'):])
    part = part.replace(f'"{old[1]}"', f'"Camso_Engine_black_{uid}"', 1)
    part, a = re.subn(r'"name":"[^"]*"', f'"name":"G-I6 {CODE}"', part, count=1)
    part, b = re.subn(r'"value": 6000', '"value": 7400', part, count=1)
    part, c = re.subn(rf'(\["Camso_EngineManagement_{code}", )"Camso_EngineManagement_{code}"', rf'\1"Camso_EngineManagement_black_{uid}"', part, count=1)
    if (a, b, c) != (1, 1, 1) or len(out) != len(rows) + len(by) * len(more):
        raise SystemExit(f"patch failed: Black Edition engine {(a, b, c, len(out), len(rows))}")
    chip = {f"Camso_EngineManagement_black_{uid}": {
        "information": {"authors": "SeZ09", "name": "Black Edition Engine Management", "value": 700},
        "slotType": f"Camso_EngineManagement_{code}",
        "slots": [["type", "default", "description"], ["Camso_SpeedLimiter", "Camso_SpeedLimiter_off", "Speed Limiter", {"coreSlot": True}]],
        "mainEngine": {"hasRevLimiter": True, "revLimiterRPMDrop": 100, "revLimiterRPM": REDLINE}}}
    net = {r: t - between(drag, r) for r, t in new.items() if r <= REDLINE}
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
            for mat, grow, off in ((edge, 1.6, 0.16), (material, 1, 0.34)) if edge else ((material, 1, 0.28),):     # a dark foot sets chrome off from silver paint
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
    out = panels.box(looks.dark, (-69, -230.5, 1.2), (-48, -204, 10.6))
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


def wheels(uid, body, texts, glow, looks):
    """The exported steel wheels in gloss black with a polished lip."""
    parts, mesh = [], {}
    for axle, text in texts.items():
        name = re.search(rf'"({uid}_wheel_\w+)"', text)[1]
        i = body.index(f'<geometry id="{name}')
        geo = body[i:body.index("</geometry>", i)]
        arrays = {}
        for key, n in (("POSITION", 3), ("Normal0", 3), ("UV0", 2)):
            raw = re.search(rf'<float_array id="[^"]*-{key}-array"[^>]*>([^<]*)<', geo)[1].split()
            arrays[key] = [tuple(map(float, raw[k:k + n])) for k in range(0, len(raw), n)]
        tris = []
        for m in re.finditer(r'<triangles count="\d+" material="([^"]+)">(.*?)<p>([^<]*)</p>', geo, re.S):
            idx, step = list(map(int, m[3].split())), m[2].count("<input")
            for k in range(0, len(idx), 3 * step):
                t = [(arrays["POSITION"][idx[j]], arrays["Normal0"][idx[j + 1]], arrays["UV0"][idx[j + 2]]) for j in (k, k + step, k + 2 * step)]
                mat = m[1]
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


def packages(uid, look, looks, place, skins, tip, glow):
    """The two trim packages: chrome, or black with smoked lamps, badge and twin pipes."""
    glass, dial = smoked(uid, glow), f"scharf_cluster_dial_{uid}"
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
    for host, tris in look.items():
        group = "CarBody" if host in ("lens", "lampframe", "redline") else host
        mesh[f"{uid}_look_{host}"] = tris
        mesh[f"{uid}_black_{host}"] = [(looks.dark if host == "lampframe" else dial if host == "redline" else swap(m, t), t) for m, t in tris]
        for kind, prefix in (("standard", "look"), ("black", "black")):
            rows[kind].append(f'\t\t\t["{uid}_{prefix}_{host}", ["{group}"], [], {place}],')
    mesh[f"{uid}_black_badge"] = letters
    mesh[f"{uid}_black_exhaust"], mesh[f"{uid}_look_exhaust"] = exhaust(looks), tip
    rows["standard"].append(f'\t\t\t["{uid}_look_exhaust", ["exhaust"], [], {place}],')
    rows["black"] += [f'\t\t\t["{uid}_black_badge", ["scharf_boot"], [], {place}],',
                      f'\t\t\t["{uid}_black_exhaust", ["exhaust"], [], {place}],']
    text = ",\n".join(
        f'\t"scharf_look_{kind}_{uid}": {{\n\t\t"information": {{"authors":"SeZ09", "name":"{name}", "value":{value}}},\n\t\t"slotType": "scharf_look",\n'
        f'\t\t"flexbodies": [\n\t\t\t["mesh", "[group]:", "nonFlexMaterials"],\n' + "\n".join(rows[kind]) + "\n\t\t]\n\t}"
        for kind, name, value in (("standard", "Standard Trim, Chrome", 300), ("black", "Black Edition Trim", 900)))
    return "{\n" + text + "\n}\n", mesh


# Outline of the painted body in the selector picture (500 x 281), and the wheels as centre and radii.
OUTLINE = [(68, 110), (90, 92), (115, 78), (140, 74), (253, 72), (287, 78), (343, 116), (393, 125), (447, 136), (418, 139), (383, 142),
           (389, 164), (365, 167), (352, 163), (327, 152), (300, 160), (294, 172), (297, 207), (253, 201), (117, 193), (100, 157), (80, 145),
           (60, 151), (23, 152), (25, 118)]
WHEELS = [((80.7, 175.7), (14.5, 19.5)), ((326.7, 192.3), (21, 24))]


def picture(path):
    """The selector picture, repainted."""
    import io
    img = Image.open(path).convert("RGB")
    big = Image.new("L", (img.width * 4, img.height * 4))
    ImageDraw.Draw(big).polygon([(x * 4, y * 4) for x, y in OUTLINE], fill=255)
    body = big.resize(img.size, Image.LANCZOS)
    px, mask = img.load(), body.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b = px[x, y]
            if max(r, g, b) - min(r, g, b) > 30:
                continue                                    # lamps
            v, k = (r + g + b) / 3, mask[x, y] / 255
            for (cx, cy), (rx, ry) in WHEELS:
                d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if d < 0.68:
                    v, k = v * 0.55, 1
            if k:
                new = 255 * (v / 255) ** 2.3
                px[x, y] = (round(r + (new - r) * k), round(g + (new - g) * k), round(b + (new + 1 - b) * k))
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()
