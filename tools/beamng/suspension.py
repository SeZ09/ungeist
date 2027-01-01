"""Arms, struts, springs and roll bars move as solid parts.

The export hangs a whole axle on one net of nodes, so every arm bends with its neighbours. Here each part is a mesh of its
own on three nodes: with exactly three, a mesh can only move, turn and stretch evenly. An arm turns about its two
pivots, a spring shortens along its own line, a roll bar stays on its bushes and its ends follow the arm.
Metres, as in the jbeam; x is mirrored for the right-hand side.
"""
import re

from panels import clip

# Which nodes carry which part; l or r is added. The roll bars' middle hangs on both sides.
CARRY = {"F": {"arm": ("fx1", "fx2", "fh1"), "hub": ("fh1", "fh2", "fh3"), "coil": ("fs1", "fh2", "fco1")},
         "R": {"low": ("rx1", "rx2", "rh4"), "up": ("rx3", "rx4", "rh1"), "toe": ("rx2", "rx4", "rh5"), "lead": ("rx1", "rx3", "rh3"), "hub": ("rh1", "rh3", "rh5"),
               "coil": ("scharf_top_", "scharf_seat_", "rx4")}}
BAR = {"F": (("fx1l", "fx1r", "fx2l"), 0.42, "arm"), "R": (("rx3l", "rx3r", "rx4l"), 0.494, "up")}     # its nodes, where the arm's axis crosses it, the arm
# The rear spring stands on the lower arm, where the export has no node.
EXTRA = {"scharf_seat_": ((0.375, 0.043, -0.038), ("rx1", "rx2", "rh4", "rx4")), "scharf_top_": ((0.361, 0.044, 0.226), ("rx3", "rx4", "rs1", "rx2"))}


def front(lo, hi):
    if lo[2] > 0.838 and hi[2] > 1.0:
        return "coil"
    return "arm" if (lo[2] + hi[2]) / 2 < 0.632 and lo[0] < 0.66 else "hub"


def rear(lo, hi):
    if lo[0] > 0.665:
        return "hub"
    if lo[1] < 1.30:
        return "lead"
    if hi[0] < 0.545 and lo[1] > 1.40:
        return "coil"
    if hi[1] > 1.51:
        return "toe"
    return "up" if lo[2] > 0.715 else "low"


def pieces(tris):
    """Connected parts of a heap of triangles."""
    boss = {}

    def find(a):
        while boss[a] != a:
            boss[a] = boss[boss[a]]
            a = boss[a]
        return a
    keys = [[tuple(round(c, 2) for c in p) for p, _, _ in t] for _, t in tris]
    for ks in keys:
        for k in ks:
            boss.setdefault(k, k)
        boss[find(ks[1])] = boss[find(ks[2])] = find(ks[0])
    out = {}
    for t, ks in zip(tris, keys):
        out.setdefault(find(ks[0]), []).append(t)
    return list(out.values())


def split(axle, tris, move):
    """{(part, side): triangles}. move: (x, y, z) of the mesh's place in the car."""
    at = lambda p: (-p[0] / 100 + move[0], -p[1] / 100 + move[1], p[2] / 100 + move[2])
    kind, (_, line, arm), out = {"F": front, "R": rear}[axle], BAR[axle], {}
    put = lambda part, side, some: out.setdefault((part, side), []).extend(some)
    for some in pieces(tris):
        spots = [at(p) for _, t in some for p, _, _ in t]
        if min(abs(p[0]) for p in spots) < 0.1:             # roll bar and rack, which the export draws as two halves
            left, rest = clip(some, lambda p: at(p)[0] - line)
            right, middle = clip(rest, lambda p: -at(p)[0] - line)
            put(arm, "l", left), put(arm, "r", right), put("bar", "", middle)
            continue
        side = "l" if sum(p[0] for p in spots) > 0 else "r"
        spots = [(abs(x), y, z) for x, y, z in spots]
        put(kind(*(tuple(f(p[k] for p in spots) for k in range(3)) for f in (min, max))), side, some)
    return out


def parts(uid, axle, shapes, rows, nodes):
    """shapes: {mesh: triangles}, rows: the jbeam with the meshes, nodes: the one with the suspension. Returns both, changed, and the meshes."""
    made, lines = {}, []
    for m in list(re.finditer(r'^\s*\["([^"]+)", \["susp_[FR]"\], \[\], (\{"pos":\{"x":(-?[\d.]+), "y":(-?[\d.]+), "z":(-?[\d.]+)\}.*\}\})\],[^\n]*\n', rows, re.M)):
        for (part, side), tris in split(axle, shapes[m[1]], tuple(float(c) for c in m.group(3, 4, 5))).items():
            name = f"{m[1]}_{part}{side}"
            made[name] = tris
            lines.append(f'\t        ["{name}", ["scharf_{axle.lower()}_{part}{side}"], [], {m[2]}],\n')
        rows = rows.replace(m[0], "", 1)
    at = rows.index("\n", rows.index('"nonFlexMaterials"')) + 1
    rows = rows[:at] + "".join(lines) + rows[at:]
    member = {}
    for part, names in CARRY[axle].items():
        for side in "lr":
            for n in names:
                member.setdefault(n + side, []).append(f"scharf_{axle.lower()}_{part}{side}")
    for n in BAR[axle][0]:
        member.setdefault(n, []).append(f"scharf_{axle.lower()}_bar")
    fresh = {n + s for n in EXTRA for s in "lr"}
    for n, groups in member.items():
        if n in fresh:
            continue
        row = re.search(rf'^(\s*\["{n}",[^\n]*?)\](,?[^\n]*)$', nodes, re.M)
        if not row:
            raise SystemExit(f"patch failed: suspension node {n}")
        # The group in force here: the last one on a line of its own, not one that belongs to a node.
        before = re.findall(r'^\s*\{"group":(\[[^\]]*\]|"[^"]*")\}', nodes[:row.start()], re.M)[-1]
        old = [g for g in re.findall(r'"([^"]*)"', before) if g]
        nodes = nodes[:row.start()] + f'{row[1]}, {{"group":[{", ".join(chr(34) + g + chr(34) for g in old + groups)}]}}]{row[2]}' + nodes[row.end():]
    if axle == "R":
        points, beams = [], ['        {"beamPrecompression":1, "beamType":"|NORMAL", "beamDeform":"FLT_MAX", "beamStrength":"FLT_MAX", "beamSpring":150000, "beamDamp":30},']
        for n, ((x, y, z), ties) in EXTRA.items():
            for side, s in (("l", 1), ("r", -1)):
                points.append(f'        ["{n}{side}", {s * x}, {y}, {z}, {{"group":["scharf_r_coil{side}"]}}],')
                beams += [f'        ["{n}{side}", "{t}{side}"],' for t in ties]
        at = re.search(r'\n\s*\],\s*"beams": \[\s*\["id1:", "id2:"\],', nodes)
        nodes = (nodes[:at.start()] + ',\n        {"collision":false}, {"selfCollision":false}, {"nodeWeight":0.3},\n' + "\n".join(points)
                 + '\n        {"collision":true}, {"selfCollision":true}, {"group":""}' + at[0] + "\n" + "\n".join(beams) + nodes[at.end():])
    return rows, nodes, made


def read(dae, axle, uid):
    """The exported meshes of an axle, as triangles."""
    out = {}
    for name in re.findall(rf'<geometry id="({uid}_suspensionm?_{axle.lower()}\d+)-lib"', dae):
        at = dae.index(f'<geometry id="{name}-lib"')
        geo = dae[at:dae.index("</geometry>", at)]
        three = lambda what: [tuple(v[i:i + 3]) for v in [[float(c) for c in re.search(rf'-{what}-array"[^>]*>([^<]*)<', geo)[1].split()]] for i in range(0, len(v), 3)]
        P, N = three("POSITION"), three("Normal0")
        flat = [float(c) for c in re.search(r'-UV0-array"[^>]*>([^<]*)<', geo)[1].split()]
        tris = out[name] = []
        for m in re.finditer(r'<triangles count="\d+" material="([^"]+)">(.*?)<p>([^<]*)</p>', geo, re.S):
            offset = {k: int(o) for k, o in re.findall(r'semantic="(\w+)" offset="(\d+)"', m[2])}
            v, step = [int(i) for i in m[3].split()], max(offset.values()) + 1
            corner = lambda i: (P[v[i + offset["VERTEX"]]], N[v[i + offset["NORMAL"]]], tuple(flat[2 * v[i + offset["TEXCOORD"]]:][:2]))
            tris += [(m[1], [corner(i + j * step) for j in range(3)]) for i in range(0, len(v), 3 * step)]
    if len(out) != 2:
        raise SystemExit(f"patch failed: suspension meshes {list(out)}")
    return out
