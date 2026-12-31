"""Lamps that fail one by one. Every corner of the car gets values of its own; the cabin script switches them
off when the sheet metal around a lamp is bent, and the glass there cracks.

Corners: f or r (front, rear), then l or r (driver's side is left).
"""
import copy
import json
import math
import re

import panels
from finish import fuses
from vectors import cross, dot, unit

FUNCTIONS = ("lowbeam_filament", "highbeam_filament", "taillight_filament", "brakelight_filament", "reverselight_filament",
             "signal_L_filament", "signal_R_filament", "rearfog_filament")
CORNERS = ("fl", "fr", "rl", "rr")
ENDS = {"f": 150, "r": -200}                                # body mesh y: lamps are ahead of or behind these
CENTRE = {"fl": (-62, 205, 50), "fr": (62, 205, 50), "rl": (-70, -236, 47), "rr": (70, -236, 47)}
LENS = re.compile(r"fixtureglass|front_glass|smoked")
BEND = 0.09                                                 # of a sensor's length, then the glass cracks


def corner(p):
    """Which lamp a triangle belongs to, or None."""
    x, y = p[0], p[1]
    end = "f" if y > ENDS["f"] else "r" if y < ENDS["r"] else None
    return end and end + ("l" if x < 0 else "r")


def lamp_materials(main, glow):
    """{material: glow map row} of everything that follows a lamp's filament."""
    rows = {m[1]: json.loads(re.sub(r",\s*}", "}", m[2])) for m in re.finditer(r'"(material_\w+)":(\{"simpleFunction":.*?\}\})', main)}
    rows |= glow.rows
    return {m: r for m, r in rows.items() if any(f in FUNCTIONS for f in r["simpleFunction"])}


def middle(t):
    return tuple(sum(p[i] for p, *_ in t) / 3 for i in range(3))


def tag(body, rows):
    """The body's own lamp parts. Returns the new material names."""
    names = set()
    for r in range(len(body.rows)):
        m = body.tags.get(r, body.rows[r][1])
        if r in body.gone or m not in rows:
            continue
        c = corner(tuple(sum(body.pos[v][i] for v in body.corners[r]) / 3 for i in range(3)))
        if c:
            body.tag([r], f"{m}_{c}")
            names.add((m, c))
    return names


def rename(meshes, rows, uid):
    """The same for the parts that are meshes of their own; those with a glass are split by corner, so that each can crack.
    Returns the names and {mesh: [(split mesh, corner, glass material)]}."""
    names, split = set(), {}
    for n in [k for k in meshes if any(m in rows for m, _ in meshes[k])]:
        rest, parts = [], {}
        for m, t in meshes[n]:
            c = corner(middle(t)) if m in rows else None
            if not c:
                rest.append((m, t))
                continue
            names.add((m, c))
            if LENS.search(m):
                parts.setdefault((c, m), []).append((f"{m}_{c}", t))
            else:
                rest.append((f"{m}_{c}", t))
        meshes[n] = rest
        if not rest:                                        # nothing but glass: its row is replaced
            del meshes[n]
        for i, ((c, m), tris) in enumerate(sorted(parts.items())):
            meshes[f"{n}_{c}{i}"] = tris
            split.setdefault(n, []).append((f"{n}_{c}{i}", c, f"{m}_{c}"))
    return names, split


def light_up(names, rows, glow):
    """Glow map rows for the corners' materials."""
    for m, c in sorted(names):
        row = copy.deepcopy(rows[m])
        row["simpleFunction"] = {(f"{f}_{c}" if f in FUNCTIONS else f): k for f, k in row["simpleFunction"].items()}
        glow.rows[f"{m}_{c}"] = row


def beams(main):
    """The light beams follow their own corner."""
    pos = {m[1]: (float(m[2]), float(m[3])) for m in re.finditer(r'\["(l_\w+_\d+)_0", (-?[\d.]+), (-?[\d.]+),', main)}
    count = 0

    def one(m):
        nonlocal count
        x, y = pos[m[2]]
        if m[1] not in FUNCTIONS or abs(y) < 1.5:
            return m[0]
        count += 1
        return f'["{m[1]}_{"f" if y < 0 else "r"}{"l" if x > 0 else "r"}", "SPOTLIGHT", "{m[2]}_0"'
    main = re.sub(r'\["(\w+)", "SPOTLIGHT", "(l_\w+_\d+)_0"', one, main)
    if count < 20:
        raise SystemExit(f"patch failed: lamp beams {count}")
    return main


def crack(texts, split, meshes, glow, looks):
    """Rows for the split glasses, with what they turn into. texts: {file: text}"""
    done, stage = set(), glow.new[looks.cracked]["Stages"][0]
    for key, tint in (("red", [0.36, 0.02, 0.015, 1]), ("amber", [0.75, 0.33, 0.03, 1])):
        glow.new[f"{looks.cracked}_{key}"] = mat = copy.deepcopy(glow.new[looks.cracked])
        mat["name"] = mat["mapTo"] = f"{looks.cracked}_{key}"
        mat["Stages"][0]["diffuseColor"] = tint
    broken = lambda m: looks.cracked + ("_red" if re.search("brakelight|_brake", m) else "_amber" if re.search("indicator|_indic", m) else "")
    for file, text in texts.items():
        for n, parts in split.items():
            # The last row first, so that the places of the others stay right.
            for row in list(re.finditer(rf'\["{re.escape(n)}", (\[[^\]]*\], \[\], \{{.*?\}}\}}\])', text))[::-1]:
                more = "".join(f',\n\t\t\t{{"deformGroup":"scharf_lamp_{c}", "deformMaterialBase":"{m}", "deformMaterialDamaged":"{broken(m)}"}},\n\t\t\t["{part}", {row[1]}'
                               for part, c, m in parts) + ',\n\t\t\t{"deformGroup":"", "deformMaterialBase":"", "deformMaterialDamaged":""}'
                text = text[:row.end()] + more + text[row.end():] if n in meshes else text[:row.start()] + more.lstrip(",\n\t") + text[row.end():]
                done.add(n)
        texts[file] = text
    if set(split) - done:
        raise SystemExit(f"patch failed: lamp glasses {set(split) - done}")
    return texts


def sensors(main, nodes, world, insert_structure):
    """Weak beams between the nodes around each lamp. Returns the main file and the nodes per corner."""
    around, rows = {}, []
    for c, centre in CENTRE.items():
        at = world(centre)
        near = sorted((n for n in nodes if (nodes[n][0] > 0) == (at[0] > 0) and abs(nodes[n][0]) > 0.12), key=lambda n: math.dist(nodes[n], at))[:5]
        around[c] = near
        pairs = [(a, b) for i, a in enumerate(near) for b in near[i + 1:] if math.dist(nodes[a], nodes[b]) > 0.10]
        rows += [r.replace('"deformationTriggerRatio":0.02', f'"deformationTriggerRatio":{BEND}') for r in fuses(pairs, f"scharf_lamp_{c}")]
    return insert_structure(main, [], rows), around


PITCH, DEEP = 1.62, 0.34                                    # ribs of the tail lamps


def apart(a, b):
    return tuple(p - q for p, q in zip(a, b))


def ribbed(tris):
    """Horizontal ribs on the tail lamps: rain runs along them, and dirt stays in the hollows. The glass itself is folded."""
    out, faces = [], []
    for m, t in tris:
        n = cross(apart(t[1][0], t[0][0]), apart(t[2][0], t[0][0]))
        behind = "glass" in m and dot(n, n) > 1e-12 and unit(n)[1] < -0.55
        (faces if behind else out).append((m, t))
    spots = sorted({round(p[2], 1) for _, t in faces for p, _, _ in t})
    lo, hi = spots[0], spots[-1]
    for i in range(math.ceil((hi - lo) / PITCH * 2)):
        a, b = lo + i * PITCH / 2, lo + (i + 1) * PITCH / 2
        some = panels.clip([f for f in faces if min(p[2] for p, _, _ in f[1]) < b and max(p[2] for p, _, _ in f[1]) > a], lambda p: p[2] - a)[0]
        some = panels.clip(some, lambda p: b - p[2])[0]
        up = i % 2 == 0                                     # rises towards the ridge, falls away above it
        rise = lambda z: DEEP * ((z - a) if up else (b - z)) / (b - a)
        lean = 2 * DEEP / PITCH * (-1 if up else 1)
        for m, t in some:
            out.append((m, [((p[0], p[1] - rise(p[2]), p[2]), unit((n[0], n[1], n[2] + lean)), uv) for p, n, uv in t]))
    return out


def table(around, nose, cowl):
    """For the cabin script."""
    lua = lambda names: "{" + ", ".join(f'"{n}"' for n in names) + "}"
    return "local CORNERS = {" + ", ".join(f"{c} = {lua(n)}" for c, n in around.items()) + "}\n" + f"local NOSE = {lua(nose)}\nlocal COWL = {lua(cowl)}\n"
