"""The sheet metal ahead of the cabin and behind it, and the bumpers: nets of nodes that lie on the surface.

A crash looks clean when the points of a panel all follow the same few nodes on that panel. The export hung the outer
sheet, the frame and the engine bay on one heap of nodes, so neighbouring points followed nodes of different layers and
the sheet was torn to shreds. Here the skin at both ends has its own regular net, what lies behind it follows the frame,
and every bumper is one part with its mouldings on it. Mesh coordinates in centimetres (x right, y forward, z up).
"""
import math
import re

import numpy as np

from hinges import on_skin

GROUP = "scharf_frame"                                      # everything but the skin at the ends
FRONT, REAR = -1.02, 1.42                                   # where the ends begin, m in the jbeam
WEIGHT = 0.32                                               # kg a node
NET = {"beamSpring": 90000, "beamDamp": 32, "beamDeform": 900}
FLAT = {"beamSpring": 26000, "beamDamp": 14, "beamDeform": 330}         # over one node: keeps the sheet flat until it folds
MOUNT = {"beamSpring": 60000, "beamDamp": 30, "beamDeform": 520}
CORE = {"beamSpring": 80000, "beamDamp": 36, "beamDeform": 1100}
LAMP = {"beamSpring": 100000, "beamDamp": 30, "beamDeform": 12000}         # around a tail lamp
CORE_WEIGHT = 0.45
BUMPER = {"weight": 0.21, "net": {"beamSpring": 60000, "beamDamp": 16, "beamDeform": 5500}, "flat": {"beamSpring": 24000, "beamDamp": 8, "beamDeform": 2800},
          "mount": {"beamSpring": 70000, "beamDamp": 20, "beamDeform": 2400}, "push": {"beamSpring": 60000, "beamDamp": 20, "beamDeform": 5000}, "strength": 9000}
MOUNTS = {"l": lambda x: x < -34, "c": lambda x: abs(x) <= 34, "r": lambda x: x > 34}


def lattice():
    """(name, point beside the car, axis to push it on to the surface along). Left side and middle; the rest is mirrored."""
    for i, y in enumerate((199, 182, 165, 148, 131, 114, 97)):
        for j, z in enumerate((40.5, 53, 65)):
            yield f"fs{i}{j}", (-88, y, z), 0
        yield f"ft{i}", (-76.5, y, 90), 2
    for i, (y, z) in enumerate(((104, 27), (101, 13))):
        yield f"fl{i}", (-88, y, z), 0
    for i, y in enumerate((-146, -163, -180, -197, -214, -231)):
        for j, z in enumerate((41, 54, 67)):
            yield f"rs{i}{j}", (-88, y, z), 0
        if y < -170:
            yield f"rt{i}", (-71.5, y, 100), 2
    for i, x in enumerate((-74, -58, -42)):
        for j, z in enumerate((31, 45, 60)):
            yield f"nr{i}{j}", (x, -290, z), 1
    for i, x in enumerate((-22, 0)):
        yield f"nc{i}", (x, -290, 45), 1


def net(sheet, face, shell, world):
    """Nodes on the surface, away from the exported ones. sheet: the paint, face: lamps and grille too."""
    made = {}
    for n, p, k in lattice():
        for s in ((1, -1) if p[0] else (1,)):
            q = on_skin(face if k == 1 else sheet, (s * p[0], *p[1:]), k)
            if not q or k == 0 and abs(q[0]) < 58 or k == 1 and abs(q[1]) < 185 or k == 2 and q[2] < 60:
                continue
            w = world(q)
            if min(math.dist(w, o) for o in (*shell.values(), *made.values())) > 0.075:
                made[f"scharf_skin_{n}{'l' if s > 0 else 'r'}"] = w
    if not 60 < len(made) < 170:
        raise SystemExit(f"patch failed: {len(made)} nodes on the skin")
    return made


def core(shell):
    """What lies behind the skin follows a coarse lattice of its own."""
    made = {}
    for end, ys in (("f", (-2.10, -1.86, -1.62, -1.38, -1.14)), ("r", (1.52, 1.76, 2.00, 2.24))):
        for i, y in enumerate(ys):
            for j, z in enumerate((0.62, 0.86, 1.08) if end == "f" else (0.62, 0.90, 1.17)):
                for k, x in enumerate((-0.60, -0.20, 0.20, 0.60)):
                    p = (x * (0.97 if y < -2 or y > 2.2 else 1), y + (0.04 if y < -2 and j == 2 else 0), z)
                    if min(math.dist(p, q) for q in shell.values()) > 0.05:
                        made[f"scharf_core_{end}{i}{j}{k}"] = p
    return made


def pairs(nodes, others, near, far):
    """(a, b, close?) between the nodes and to the others, each once."""
    every, seen = others | nodes, set()
    for a, p in nodes.items():
        for b, q in every.items():
            if a != b and frozenset((a, b)) not in seen and (d := math.dist(p, q)) < far:
                seen.add(frozenset((a, b)))
                yield a, b, d < near


def tie(a, b, how):
    return f'\t\t\t["{a}", "{b}", {{{", ".join(f"{chr(34)}{k}{chr(34)}:{v}" for k, v in how.items())}}}],'


START = '\t\t\t{"beamStrength":"FLT_MAX"}, {"breakGroup":""}, {"breakGroupType":0}, {"beamType":"|NORMAL"}, {"beamPrecompression":1},'


def place(nodes):
    return [f'\t\t\t["{n}", {", ".join(f"{c:.6f}" for c in p)}, {{  }}],' for n, p in nodes.items()]


def points(tris, extra=True):
    p = np.array([[v[0] for v in t] for _, t in tris])
    return np.concatenate([p.reshape(-1, 3), p.mean(1), *((p[:, i] + p[:, (i + 1) % 3]) / 2 for i in range(3))]) if extra else p


def distance(p, cloud):
    """To the nearest point of a cloud, as (n, 3) arrays."""
    p, cloud = (np.asarray(a, np.float32).reshape(-1, 3) for a in (p, cloud))
    size = np.ptp(cloud, axis=0).max() / 150                # points closer together than this say the same
    cloud = cloud[np.unique(np.round(cloud / size).astype(int), axis=0, return_index=True)[1]]
    far = (cloud ** 2).sum(1)
    return np.concatenate([np.sqrt(np.maximum(((q ** 2).sum(1)[:, None] - 2 * q @ cloud.T + far).min(1), 0)) for q in np.array_split(p, len(p) // 2000 + 1)])


def structure(main, shell, sheet, face, world, insert, anchors):
    """The nets, and which group every exported node belongs to. Returns the new main file and the nodes."""
    cloud = points(sheet) @ np.diag((-0.01, -0.01, 0.01)) + (np.array(world((0, 0, 0))) - (0, 0, 0))
    away = dict(zip(shell, distance(list(shell.values()), cloud)))
    ends = {k: p for k, p in shell.items() if not FRONT < p[1] < REAR}
    skin = {k: p for k, p in ends.items() if k[0] != "a" and away[k] < 0.055}
    inner = {k: p for k, p in ends.items() if k not in skin}
    main, n = re.subn(r'\{"group":"CarBody"\}', f'{{"group":["CarBody", "{GROUP}"]}}', main, count=1)
    if n != 1 or len(skin) < 12:
        raise SystemExit(f"patch failed: node groups {n}, {len(skin)} on the skin")
    for k in ends:
        what = '"group":""' if k in inner else '"group":["CarBody"]'
        main, n = re.subn(rf'^(\s*\["{k}", -?[\d.]+, -?[\d.]+, -?[\d.]+), \{{', lambda m: f"{m[1]}, {{{what}, ", main, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"patch failed: group of {k}")
    made = net(sheet, face, shell, world)
    beams = [START]
    beams += [tie(a, b, NET if close else FLAT) for a, b, close in pairs(made, skin, 0.27, 0.40)]
    inside = core(shell)
    beams += [tie(a, b, CORE if close else FLAT) for a, b, close in pairs(inside, {}, 0.48, 0.52)]
    # Each tail lamp moves as one piece: the nodes around it, and two behind it, hold each other firmly.
    hidden = {}
    for side, s in (("l", 1), ("r", -1)):
        lamp = {k: p for k, p in (made | skin).items() if 0.30 < s * p[0] < 0.76 and p[1] > 2.34 and 0.88 < p[2] < 1.16}
        behind = {f"scharf_skin_nb{i}{side}": (s * x, 2.24, z) for i, (x, z) in enumerate(((0.42, 0.93), (0.68, 0.93), (0.42, 1.10), (0.68, 1.10)))}
        if len(lamp) < 5:
            raise SystemExit(f"patch failed: tail lamp {sorted(lamp)}")
        hidden |= behind
        beams += [tie(a, b, LAMP) for a, b, _ in pairs(lamp | behind, {}, 0.3, 0.6)]
    for k, p in inside.items():
        near = {s: q for s, q in (inner | {s: q for s, q in shell.items() if s not in ends}).items() if 0.09 < math.dist(p, q) < 0.7}
        beams += [tie(k, s, CORE) for s in anchors(p, near, 4)]
        beams += [tie(k, s, MOUNT) for s in sorted(made, key=lambda s: math.dist(made[s], p))[:3] if 0.09 < math.dist(made[s], p) < 0.4]
    # Held by what lies behind: the frame, and the soft nodes around it.
    for k, p in made.items():
        behind = {s: q for s, q in shell.items() if s not in skin and 0.1 < math.dist(p, q) < 0.85}
        beams += [tie(k, s, MOUNT) for s in anchors(p, behind, 4)]
    return insert(main, [f'\t\t\t{{"group":"CarBody"}}, {{"selfCollision":false}}, {{"collision":true}}, {{"nodeWeight":{WEIGHT}}},', *place(made),
                         f'\t\t\t{{"group":"{GROUP}"}}, {{"nodeWeight":{CORE_WEIGHT}}},', *place({k: p for k, p in inside.items() if k[12:14] in ("f0", "r3")}),
                         '\t\t\t{"collision":false},', *place({k: p for k, p in inside.items() if k[12:14] not in ("f0", "r3")}), f'\t\t\t{{"group":""}}, {{"nodeWeight":{WEIGHT}}},', *place(hidden), '\t\t\t{"collision":true},'], beams), made | inside


# The nose: the grille and both lamps are boxes of their own that keep their shape, and come off whole in a hard crash.
NOSE = {"grille": ((-26.0, 26.0), 12), "fl": ((-77.5, -27.5), 15), "fr": ((27.5, 77.5), 15)}
NOSE_BOX = {"weight": 0.42, "net": {"beamSpring": 150000, "beamDamp": 40, "beamDeform": 40000}, "mount": {"beamSpring": 80000, "beamDamp": 40, "beamDeform": 1500},
            "link": {"beamSpring": 50000, "beamDamp": 24, "beamDeform": 900}, "strength": 14000}


def unit_of(x, half=26.7):
    return "grille" if abs(x) < half else "fl" if x < 0 else "fr"


def in_nose(t, paint=False):
    """Whether a triangle of the body belongs to one of the three boxes."""
    x, y, z = (sum(p[k] for p, _, _ in t[1]) / 3 for k in range(3))
    if "m_carpaint" in t[0]:
        return y > 186 and abs(x) < 76 and 37.0 < z < 57
    return y > 184 and abs(x) < 80.5 and 37.0 < z < 61.5


def nose(tris):
    """Cuts what belongs to the nose out of a heap of triangles. Returns ({unit: triangles}, the rest)."""
    out, rest = {n: [] for n in NOSE}, []
    for t in tris:
        if in_nose(t):
            out[unit_of(sum(p[0] for p, _, _ in t[1]) / 3)].append(t)
        else:
            rest.append(t)
    return out, rest


def nose_boxes(main, shell, made, surface, world, insert, anchors):
    """Nodes and beams of the three boxes. made: nodes of the skin and the core. Returns the main file and {unit: nodes}."""
    out, rows, beams = {}, [], [START]
    for n, ((x0, x1), deep) in NOSE.items():
        at = {}
        for i, x in enumerate((x0, x1)):
            for j, z in enumerate((41, 59)):
                p = surface(x, z)
                at[f"{i}{j}a"] = p
                at[f"{i}{j}b"] = (x * (0.94 if abs(x) > 60 else 1), p[1] - deep, z)
        out[n] = {f"scharf_nose_{n}_{k}": world(p) for k, p in at.items()}
        rows += [f'\t\t\t{{"group":"scharf_nose_{n}"}}, {{"selfCollision":false}}, {{"collision":true}}, {{"nodeWeight":{NOSE_BOX["weight"]}}},', *place(out[n])]
        names = list(out[n])
        beams += [tie(a, b, NOSE_BOX["net"]) for i, a in enumerate(names) for b in names[i + 1:]]
        behind = {k: p for k, p in (shell | made).items() if "_skin_" not in k and p[1] > min(q[1] for q in out[n].values()) + 0.02}
        beams.append(f'\t\t\t{{"beamStrength":{NOSE_BOX["strength"]}}}, {{"breakGroup":"scharf_nose_{n}"}},')
        for k in names:
            if k.endswith("b"):
                beams += [tie(k, s, NOSE_BOX["mount"]) for s in anchors(out[n][k], {s: p for s, p in behind.items() if 0.08 < math.dist(p, out[n][k]) < 0.8}, 5)]
        beams.append('\t\t\t{"breakGroup":""}, {"beamStrength":9000},')
        if n != "grille":                                   # neighbours stay neighbours: the wing, and the grille
            skin = {k: p for k, p in made.items() if "_skin_f" in k and p[0] * out[n][names[0]][0] > 0}
            outer = [k for k in names if abs(out[n][k][0]) > 0.6]
            beams += [tie(k, s, NOSE_BOX["link"]) for k in outer for s in sorted(skin, key=lambda s: math.dist(skin[s], out[n][k]))[:3]]
            inner = [k for k in names if abs(out[n][k][0]) < 0.4]
            near = {k: p for k, p in out["grille"].items() if p[0] * out[n][names[0]][0] > 0}
            beams += [tie(k, s, NOSE_BOX["link"]) for k in inner for s in near if k[-1] == s[-1]]
        beams.append('\t\t\t{"beamStrength":"FLT_MAX"},')
    return insert(main, [*rows, '\t\t\t{"group":""},'], beams), out


def hang_fronts(meshes, texts, uid):
    """Every mesh of a front end, and whatever else sits in the nose, goes to the box it belongs to."""
    gone = set()
    for file, text in texts.items():
        for m in list(re.finditer(r'\["([^"]+)", \["CarBody"\], (\[\], \{.*?\}\}\])', text))[::-1]:
            n = m[1]
            tris = meshes.get(n)
            if not tris:
                continue
            front = n.startswith(f"{uid}_front_")
            share = sum(in_nose(t) for t in tris) / len(tris)
            if not front and share < 0.9 or "_type_" in n:
                continue
            half = 33.2 if n.endswith(("_mesh", "_test")) else 26.7
            parts = {}
            for t in tris:
                parts.setdefault(unit_of(sum(p[0] for p, _, _ in t[1]) / 3, half), []).append(t)
            if not front:                                   # a badge or a lamp in one piece stays in one piece
                parts = {max(parts, key=lambda k: len(parts[k])): tris}
            new = []
            for k, some in parts.items():
                meshes[f"{n}_{k}"] = some
                new.append(f'["{n}_{k}", ["scharf_nose_{k}"], {m[2]}')
            text = text[:m.start()] + ",\n\t\t\t".join(new) + text[m.end():]
            gone.add(n)
        texts[file] = text
    for n in gone:
        if not any(f'"{n}"' in t for t in texts.values()):
            del meshes[n]
    return len(gone)


def split(fixed, sheet):
    """What follows the skin, and what follows the frame."""
    cloud = points(sheet, False).reshape(-1, 3)
    own = {id(t) for t in sheet}
    skin, inner, ask = [], [], []
    for t in fixed:
        y = sum(p[1] for p, _, _ in t[1]) / 3
        if id(t) in own or -REAR * 100 < y < -FRONT * 100:
            skin.append(t)
        else:
            ask.append(t)
    for t, d in zip(ask, distance([[sum(p[k] for p, _, _ in t[1]) / 3 for k in range(3)] for t in ask], cloud)):
        (skin if d < 3.0 else inner).append(t)
    return skin, inner


def bumper(main, name, tris, shell, world, insert, anchors, near_by={}):
    """A bumper with everything on it: a net round the corners with a second row behind it. It hangs on three mounts."""
    group, s = f"scharf_trim_{name}", 1 if name.endswith("f") else -1
    at = {}
    for i, x in enumerate((0, 17, 34, 51, 67)):
        for side in ((1, -1) if x else (1,)):
            for j, z in enumerate((8, 20, 33)):
                at[f"{'l' if side > 0 else 'r'}{i}{j}"] = on_skin(tris, (-side * x, s * 300, z), 1)
    for i, y in enumerate((216, 201, 188) if s > 0 else (-228, -210, -193)):
        for side in (1, -1):
            for j, z in enumerate((8, 20, 33)):
                at[f"{'l' if side > 0 else 'r'}{i + 5}{j}"] = on_skin(tris, (-side * 99, y, z), 0)
    at = {k: p for k, p in at.items() if p and abs(p[1]) > 180 and (int(k[1]) < 5 or abs(p[0]) > 70)}
    if len(at) < 34:
        raise SystemExit(f"patch failed: {name} has {len(at)} nodes")
    back = {f"{k[:2]}b": (p[0] * 0.86, p[1] - s * (9 if int(k[1]) < 5 else 0), 20) for k, p in at.items() if k[2] == "1"}
    # The upper edge stands out furthest and takes the first knock: a row of its own behind it keeps it from folding in.
    back |= {f"{k[:2]}t": (p[0] * 0.9, p[1] - s * 13, 30) for k, p in at.items() if k[2] == "2" and int(k[1]) < 5}
    if s > 0:                                               # the underside of the spoiler runs a long way back
        back |= {f"{'l' if x < 0 else 'r'}{i}u": (x, 191, 3) for i, x in ((0, 0), (2, -31), (2, 31), (4, -62), (4, 62))}
    nodes = {f"{group}_{k}": world(p) for k, p in at.items()}
    hidden = {f"{group}_{k}": world(p) for k, p in back.items()}
    beams = [START] + [tie(a, b, BUMPER["net"] if close else BUMPER["flat"]) for a, b, close in pairs(nodes | hidden, {}, 0.24, 0.42)]
    for m, mine in MOUNTS.items():
        beams.append(f'\t\t\t{{"beamStrength":{BUMPER["strength"]}}}, {{"breakGroup":"{group}_{m}"}},')
        for k, p in back.items():
            if mine(p[0]) and (s < 0 or k[2] != "t"):   # the rear one stands out so far that it tips over a single row
                n = f"{group}_{k}"
                near = {a: q for a, q in shell.items() if 0.06 < math.dist(q, hidden[n]) < 0.75}
                beams += [tie(n, a, BUMPER["mount"]) for a in anchors(hidden[n], near, 4)]
    # What stands behind the bumper is pushed along with it. Pushes only.
    beams.append('\t\t\t{"breakGroup":""}, {"beamStrength":"FLT_MAX"}, {"beamType":"|SUPPORT"}, {"beamLongBound":4},')
    for k, p in (nodes | hidden).items():
        behind = {a: q for a, q in (shell | near_by).items() if (q[1] - p[1]) * s > 0.05 and math.dist(p, q) < 0.34}
        beams += [tie(k, a, BUMPER["push"]) for a in sorted(behind, key=lambda a: math.dist(behind[a], p))[:2]]
    beams.append('\t\t\t{"beamType":"|NORMAL"}, {"beamLongBound":1},')
    # The nose stays above the bumper: both go back together.
    beams.append('\t\t\t{"beamStrength":7000},')
    for k, p in near_by.items():
        if "_nose_" in k and p[2] < 1.0 and s > 0:
            beams += [tie(k, a, BUMPER["mount"]) for a in sorted(hidden, key=lambda a: math.dist(hidden[a], p))[:3]]
    rows = [f'\t\t\t{{"group":"{group}"}}, {{"selfCollision":false}}, {{"collision":true}}, {{"nodeWeight":{BUMPER["weight"]}}},', *place(nodes),
            '\t\t\t{"collision":false}, {"group":""},', *place(hidden), '\t\t\t{"collision":true}, {"group":""},']
    return insert(main, rows, [*beams, '\t\t\t{"breakGroup":""}, {"beamStrength":"FLT_MAX"},']), nodes | hidden


def drop(main, uid, fixture, many):
    """Takes a fixture's own nodes and beams out: it is part of a panel now. Its picture stays."""
    name = f"{uid}_EFixtureType::{fixture}"
    rows = main.split("\n")
    keep = [r for r in rows if not re.match(rf'\s*(?:\["{re.escape(name)}\d|\["[^"]+", "{re.escape(name)}\d"|\{{"group":"{re.escape(name)}"\}})', r)]
    gone = len(rows) - len(keep)
    if not many[0] <= gone <= many[1]:
        raise SystemExit(f"patch failed: {fixture} has {gone} rows")
    return "\n".join(keep)
