"""How the doors, bonnet and boot behave: nodes, beams, hinges, latches and the actuators that open them.

Every panel is a net of nodes on its skin with a few more behind it. It is stiff in use and folds in a crash. The
latch lets go first, then the hinges. Mesh coordinates in centimetres, as in panels.py.
"""
import math
import re

from panels import NAMES, OPEN, add
from vectors import dot, turned, unit

MASS = {**{f"door_{d}": 15.0 for d in ("fl", "fr", "rl", "rr")}, "bonnet": 14.0, "boot": 12.0, "tailgate": 24.0}
# Newtons one beam carries before its group lets go: latch, hinge.
HOLD = {"door": (6000, 9000), "bonnet": (7000, 6000), "boot": (8000, 7000), "tailgate": (6000, 9000)}
PIN = 1.3                                                   # kg of the nodes at hinges and latches
NEAR = 48                                                   # cm; nodes further apart only get a light brace
SKIN = {"beamSpring": 130000, "beamDamp": 30, "beamDeform": 2400}
CORE = {"beamSpring": 110000, "beamDamp": 30, "beamDeform": 2000}
FAR = 105                                                   # and none at all beyond this, unless a hinge or latch is involved
BRACE = {"beamSpring": 40000, "beamDamp": 18, "beamDeform": 800}
CALM = 85                                                   # N per m/s
FOLD = 0.35                                                 # share of the strength across the bonnet's crease
CREASE = 152                                                # where the bonnet folds


# Nodes in mesh coordinates; x is for the left side of the doors. Points are put on the panel's skin.
# hinges: two points on the axis. latch: nodes the actuators hold. handle: what is clicked.
def layout(name):
    if name.startswith("door"):
        s = -1 if name[-1] == "l" else 1
        front = name[5] == "f"
        yz = {"a": (75, 16), "b": (-31, 16), "c": (75, 66), "h": (-19.3, 61.1), "e": (-37, 112), "f": (24, 110),
              "j": (40, 16), "k": (4, 16), "l": (74, 41), "m": (39, 41), "n": (4, 41), "o": (-30, 38), "p": (39, 67), "q": (6, 67), "r": (-35, 88)} if front else \
             {"a": (-37, 16), "b": (-95, 16), "c": (-36, 66), "h": (-115.5, 62.5), "e": (-98, 112), "f": (-43, 112),
              "j": (-66, 16), "l": (-36, 41), "m": (-66, 41), "n": (-98, 41), "p": (-64, 67), "q": (-92, 67), "r": (-37, 89)}
        skin = {k: (s * 86, *v) for k, v in yz.items()}
        inner = {k + "i": (k, (-9 * s, 0, 0)) for k in ("abchmno" if front else "abchmn")}
        y = 77 if front else -34.5
        return skin, inner, ((s * 83, y, 22), (s * 83, y, 65)), "hb", "h"
    if name == "bonnet":
        skin = {"a": (-72, 96, 74), "b": (72, 96, 74), "c": (-71, 198, 62), "d": (71, 198, 62), "h": (0, 208, 73), "m": (0, 150, 73), "r": (0, 104, 77),
                "e": (-36, 100, 77), "f": (36, 100, 77), "g": (-71, 130, 72), "j": (-36, 132, 75), "k": (36, 132, 75), "l": (71, 130, 72),
                "n": (-71, 165, 68), "o": (-36, 168, 73), "p": (36, 168, 73), "q": (71, 165, 68), "s": (-36, 203, 70), "t": (36, 203, 70)}
        return skin, {"ci": ("c", (18, -10, -24)), "di": ("d", (-18, -10, -24)),
                      "hi": ("h", (0, -10, -28)), "mi": ("m", (0, 0, -28)),
                      **{k + "i": (k, (0, 0, -9)) for k in "efgjklnopq"}}, ((-62, 86, 72), (62, 86, 72)), "cd", "h"
    if name == "tailgate":                                  # of the estate: touring.py
        skin = {"a": (-43, -214, 107), "b": (43, -214, 107), "g": (-15, -214, 109), "j": (15, -214, 109), "k": (-52.5, -222, 94), "n": (52.5, -222, 94),
                "c": (-58, -230, 81), "d": (58, -230, 81), "o": (-20, -230, 81), "p": (20, -230, 81), "l": (-57, -238, 66), "m": (57, -238, 66),
                "e": (-33, -240, 51), "f": (33, -240, 51), "h": (0, -240.5, 61)}
        return skin, {k + "i": (k, (0, 11, 0)) for k in "abcdlmef"}, ((-38, -208.5, 109.5), (38, -208.5, 109.5)), "ef", "h"
    skin = {"a": (-62, -184, 83), "b": (62, -184, 83), "c": (-60, -234, 79), "d": (60, -234, 79), "e": (-33, -240, 51), "f": (33, -240, 51), "h": (0, -240.5, 61),
            "g": (-22, -182, 83), "j": (22, -182, 83), "k": (-61, -210, 82), "l": (-21, -210, 82), "m": (21, -210, 82), "n": (61, -210, 82), "o": (-20, -234, 79), "p": (20, -234, 79)}
    return skin, {"ai": ("a", (15, -12, -9)), "bi": ("b", (-15, -12, -9)), "ci": ("c", (8, 8, -14)), "di": ("d", (-8, 8, -14))}, ((-52, -184, 81), (52, -184, 81)), "ef", "h"


def on_skin(tris, p, k):
    """Where the line through p along axis k leaves the panel, or None beside it."""
    i, j = (n for n in range(3) if n != k)
    out = None
    way = -1 if p[k] < 0 else 1
    for _, t in tris:
        a, b, c = (q for q, _, _ in t)
        d = (b[i] - a[i]) * (c[j] - a[j]) - (c[i] - a[i]) * (b[j] - a[j])
        if abs(d) < 1e-9:
            continue
        s = ((p[i] - a[i]) * (c[j] - a[j]) - (c[i] - a[i]) * (p[j] - a[j])) / d
        r = ((b[i] - a[i]) * (p[j] - a[j]) - (p[i] - a[i]) * (b[j] - a[j])) / d
        if s >= -1e-6 and r >= -1e-6 and s + r <= 1 + 1e-6:
            v = a[k] + s * (b[k] - a[k]) + r * (c[k] - a[k])
            out = v if out is None else max(out, v, key=lambda q: q * way)
    return out and tuple(out if n == k else p[n] for n in range(3))


class Hinged:
    def __init__(self, name, mesh, world):
        self.name, self.group = name, "scharf_boot" if name == "tailgate" else f"scharf_{name}"
        skin, inner, hinges, latch, handle = layout(name)
        verts = {p for _, t in mesh for p, _, _ in t}
        door = name.startswith("door")
        at = {}
        for k, p in skin.items():
            hit = on_skin(mesh, p, 0 if door else 1 if name == "tailgate" or name == "boot" and p[2] < 70 else 2)
            at[k] = hit if hit and math.dist(hit, p) < 9 else min(verts, key=lambda v: math.dist(v, p))
            if not door and math.dist(at[k], p) > 9:
                raise SystemExit(f"patch failed: {name} has another shape")
        if door:
            at["h"] = skin["h"]
        at |= {k: add(at[b], d) for k, (b, d) in inner.items()}
        self.cm = dict(at) | dict(zip("xy", hinges))
        self.nodes = {f"{self.group}_{k}": world(p) for k, p in at.items()}
        self.hinges = [f"{self.group}_x", f"{self.group}_y"]
        self.nodes |= dict(zip(self.hinges, map(world, hinges)))
        self.latch = [f"{self.group}_{k}" for k in latch]
        self.firm = [*latch, "x", "y"]
        self.handle = f"{self.group}_{handle}"
        self.o = self.nodes[self.hinges[0]]
        axis = unit(add(self.nodes[self.hinges[1]], self.o, -1))
        # Positive angles open: the handle has to move outwards or up.
        out = {"bonnet": (0, 0, 1), "boot": (0, 0, 1), "tailgate": (0, -0.3, 1)}.get(name, (1 if name[-1] == "l" else -1, 0, 0))
        p = self.nodes[self.latch[0]]
        self.axis = axis if dot(add(self.at(p, axis, 5), p, -1), out) > 0 else tuple(-c for c in axis)
        self.angle, self.time = OPEN[name]

    def beams(self):
        """(node, node, how they are tied)"""
        names = list(self.cm)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                p, q = self.cm[a], self.cm[b]
                if math.dist(p, q) > FAR and not {a, b} & set(self.firm):
                    continue
                deep = a.endswith("i") or b.endswith("i")
                hung = a in "xy" or b in "xy"
                how = CORE if (deep or hung) and math.dist(p, q) < 1.3 * NEAR else SKIN if math.dist(p, q) < NEAR else BRACE
                if self.name == "bonnet" and (p[1] - CREASE) * (q[1] - CREASE) < 0:
                    how = how | {"beamDeform": how["beamDeform"] * FOLD}
                yield f"{self.group}_{a}", f"{self.group}_{b}", how

    def outer(self, many=8):
        """Some nodes far apart from each other."""
        left = [k for k in self.nodes if k not in self.hinges and not k.endswith("i")]
        out = [max(left, key=lambda k: math.dist(self.nodes[k], self.o))]
        while len(out) < many:
            out.append(max(left, key=lambda k: min(math.dist(self.nodes[k], self.nodes[o]) for o in (*out, *self.hinges))))
        return out

    def rests(self, shell, many=7):
        """What the shut panel leans on: from its nodes to the body, in a line that only gets longer on opening."""
        steps, out, used = [self.angle * i / 8 for i in range(9)], [], {}
        for k in self.cm:
            n = f"{self.group}_{k}"
            if k in "xy" or k.endswith("i"):
                continue
            for s, q in shell.items():
                l = [self.length(n, q, d) for d in steps]
                if 0.15 < l[0] < 0.75 and all(b >= a for a, b in zip(l, l[1:])) and l[1] - l[0] > 0.04 * self.angle / 60:
                    out.append(((self.length(n, q, 1) - l[0]) / l[0] ** 0.5, n, s))
        chosen = []
        for _, n, s in sorted(out, reverse=True):
            if used.get(n, 0) < 1 and used.get(s, 0) < 1 and len(chosen) < many:
                chosen.append((n, s))
                used[n] = used[s] = 1
        return chosen

    def rate(self, lengths_of, grow, shrink):
        """The fastest the actuator has to move, in shares of its travel per second."""
        steps, last, top = 60, 0, 0
        for i in range(1, steps + 1):
            s = i / steps
            e = lengths_of(self.angle * s * s * (3 - 2 * s))
            e = e / (grow - 1) if e >= 0 else e / (1 - shrink)
            top, last = max(top, abs(e - last) * steps / self.time), e
        return 1.25 * top

    def at(self, p, axis, degrees):
        return add(self.o, turned(add(p, self.o, -1), axis, degrees))

    def length(self, node, anchor, degrees):
        return math.dist(self.at(self.nodes[node], self.axis, degrees), anchor)

    def curve(self, node, anchor):
        """length² = a + b cos + c sin"""
        l0, l1, l2 = (self.length(node, anchor, d) ** 2 for d in (0, 90, 180))
        a = (l0 + l2) / 2
        return a, l0 - a, l1 - a

    def actuators(self, shell):
        """Three body nodes for every latch node: far enough apart in direction, and never too close on the way."""
        out = []
        steps = [self.angle * i / 12 for i in range(13)]
        for n in self.latch:
            p, able = self.nodes[n], {}
            for s, q in shell.items():
                if self.name == "bonnet" and s.startswith("body"):
                    continue                            # the soft nose; hold on to the frame
                lengths = [self.length(n, q, d) for d in steps]
                if min(lengths) > 0.22 and lengths[0] < 1.1 and max(lengths) / lengths[0] < 3.5:
                    able[s] = (unit(add(q, p, -1)), lengths)
            # The first one pushes the panel open most directly and gets longer all the way.
            pull = {s: (l[1] - l[0]) for s, (_, l) in able.items() if all(b > a for a, b in zip(l, l[1:]))}
            chosen = [max(pull, key=pull.get)]
            while len(chosen) < 3:
                chosen.append(min((s for s in able if s not in chosen),
                                  key=lambda s: sum(dot(able[s][0], able[c][0]) ** 2 for c in chosen)))
            out += [(n, s, able[s][1], s == chosen[0]) for s in chosen]
        return out


def options(**o):
    return ", ".join(f'{{"{k}":{v if isinstance(v, (int, float)) else chr(34) + v + chr(34)}}}' for k, v in o.items())


def rows_of(n, h, shell, world, anchors, struts):
    """Nodes, beams and actuators of one panel, and its line in the Lua table."""
    nodes, beams, hydros, table = [], [], [], []
    g = h.group
    latch, hinge = HOLD[n.split("_")[0]]
    weight = (MASS[n] - 4 * PIN) / (len(h.nodes) - 4)
    # The bonnet's brace reaches down into the engine bay and must not touch anything.
    hidden = lambda k: '"collision":false' if n == "bonnet" and k.endswith("i") else ""
    weigh = lambda k: f'"nodeWeight":{PIN}, ' if k in (*h.hinges, *h.latch) else ""
    nodes += [f'\t\t\t{{"group":"{g}"}}, {{"nodeWeight":{weight:.4f}}},']
    row = lambda k: f'\t\t\t["{k}", {", ".join(f"{c:.6f}" for c in h.nodes[k])}, {{ {weigh(k)}{hidden(k)} }}],'
    # A lid's skin does not follow its hinges: they stay down when the metal beside them is pushed up.
    apart = h.hinges if n in ("bonnet", "boot", "tailgate") else []
    nodes += [row(k) for k in h.nodes if k not in apart]
    if apart:
        nodes += ['\t\t\t{"group":""},', *map(row, apart)]
    beams.append(f'\t\t\t{options(beamStrength="FLT_MAX", breakGroup="", breakGroupType=0)},')
    beams += [f'\t\t\t["{a}", "{b}", {{{", ".join(f"{chr(34)}{k}{chr(34)}:{v:.0f}" for k, v in how.items())}}}],' for a, b, how in h.beams()]
    # A door comes off whole: with one hinge gone it would dangle from the other. A lid may hang by a corner.
    low, up = (h.hinges[0], h.hinges[0]) if n.startswith("door") else h.hinges
    for x in h.hinges:                                  # the hinges pull on the frame, not only on the outer sheet
        beams.append(f'\t\t\t{options(beamStrength=hinge, beamDeform=1.2 * hinge, breakGroup=low if x == h.hinges[0] else up, beamSpring=190000, beamDamp=90)},')
        frame = {k: p for k, p in shell.items() if k[0] == "a" and math.dist(p, h.nodes[x]) < 0.95}
        hold = anchors(h.nodes[x], shell, 6)
        hold += [k for k in sorted(frame, key=lambda k: math.dist(frame[k], h.nodes[x])) if k not in hold][:4]
        beams += [f'\t\t\t["{x}", "{s}", {{  }}],' for s in hold]
    # The rubber around the opening: pushes only, a little compressed when shut. Goes with the hinges.
    beams.append(f'\t\t\t{options(beamStrength="FLT_MAX", beamDeform=9000, breakGroup=low, breakGroupType=1, beamSpring=60000, beamDamp=180, beamType="|SUPPORT", beamLongBound=20, beamPrecompression=1.0)},')
    beams += [f'\t\t\t["{a}", "{s}", {{  }}],' for a, s in h.rests(shell)]
    # Friction without a spring: calms the shut panel. The controller takes it away while a door hangs free; it goes with the latch.
    beams.append(f'\t\t\t{options(beamType="|NORMAL", beamLongBound=1, beamPrecompression=1, beamSpring=0, beamDamp=CALM, breakGroup=g + "_latch")},')
    for k in h.outer():
        some = {s: q for s, q in shell.items() if 0.25 < math.dist(q, h.nodes[k]) < 0.95}
        beams += [f'\t\t\t["{k}", "{s}", {{  }}],' for s in anchors(h.nodes[k], some, 3)]
    rows = []
    for i, (node, s, lengths, stop) in enumerate(h.actuators(shell)):
        l0, func = lengths[0], f"{g}_{i}"
        grow, shrink = max(1.05, 1.02 * max(lengths) / l0), min(0.95, 0.98 * min(lengths) / l0)
        rate = h.rate(lambda d: h.length(node, shell[s], d) / l0 - 1, grow, shrink)
        hydros.append(f'\t\t\t["{node}", "{s}", {{"inputSource":"{func}", "inLimit":{shrink:.5f}, "outLimit":{grow:.5f}, "inputFactor":1, '
                      f'"inRate":{rate:.3f}, "outRate":{rate:.3f}, "autoCenterRate":{rate:.3f}, "breakGroup":"{g}_latch", "beamStrength":{latch}, "beamDeform":{1.2 * latch:.0f}}}],')
        a, b, c = (v / l0 ** 2 for v in h.curve(node, shell[s]))
        rows.append(f'{{"{func}", {a:.7f}, {b:.7f}, {c:.7f}, {grow - 1:.5f}, {1 - shrink:.5f}}}')
        if stop:            # once the latch has burst: not past fully open. Lets go together with the upper hinge.
            beams += [f'\t\t\t{options(beamStrength=1.3 * hinge, breakGroup=up, breakGroupType=0)}, '
                      f'{{"beamType":"|BOUNDED","beamLongBound":{1.06 * lengths[-1] / l0 - 1:.5f},"beamShortBound":1}}, '
                      f'{{"beamSpring":0,"beamDamp":0,"beamLimitSpring":30000,"beamLimitDamp":150}},', f'\t\t\t["{node}", "{s}", {{  }}],']
    beams.append('\t\t\t{"beamType":"|NORMAL","beamLongBound":1,"beamShortBound":1,"beamLimitSpring":1,"beamLimitDamp":1}, {"breakGroupType":0},')
    strut = ""
    if n in struts:
        foot, head = map(world, struts[n])
        longest = max(math.dist(foot, h.at(head, h.axis, h.angle * i / 20)) for i in range(21))
        strut = f'strut = {{"{"boot" if n == "tailgate" else n}", {longest:.4f}}}, '
    table.append(f'  {"boot" if n == "tailgate" else n} = {{angle = {h.angle}, time = {h.time}, {strut}{", ".join(rows)}}},')
    return nodes, beams, hydros, table


def structure(uid, main, meshes, world, insert, anchors, body_nodes, struts):
    """Nodes, beams, hinges and actuators. Returns the new main file, the panels and the Lua table."""
    shell = body_nodes(main)
    panels = {n: Hinged(n, meshes[n], world) for n in NAMES}
    nodes, beams, hydros, table = (sum(part, []) for part in zip(*(rows_of(n, h, shell, world, anchors, struts) for n, h in panels.items())))
    main = insert(main, ['\t\t\t{"selfCollision":false}, {"collision":true},', *nodes, '\t\t\t{"group":""},'], [*beams, '\t\t\t{"breakGroup":""}, {"beamStrength":"FLT_MAX"},'])
    main = lighten(main, {n: (h.nodes, MASS[n]) for n, h in panels.items()}, shell)
    at = main.index('"triangles": [')
    main = (main[:at] + '"hydros": [\n\t\t\t["id1:", "id2:"],\n\t\t\t{"beamPrecompression":1, "beamType":"|NORMAL", "beamLongBound":1, "beamShortBound":1},\n'
            f'\t\t\t{{"beamSpring":130000, "beamDamp":190}},\n' + "\n".join(hydros) + "\n\t\t],\n\n\t\t" + main[at:])
    return main, panels, "local PANELS = {\n" + "\n".join(table) + "\n}\n"


def lighten(main, parts, shell):
    """The weight of new parts comes out of the body nodes behind them. parts: {name: (nodes, kg)}"""
    weight, now = {}, None
    for m in re.finditer(r'\{"nodeWeight":([\d.]+)\}|^\s*\["((?:body|a)\d+)", -?[\d.]+,', main, re.M):
        if m[1]:
            now = float(m[1])
        else:
            weight[m[2]] = now
    for m in re.finditer(r'^\s*\["((?:body|a)\d+)", -?[\d.][^{\n]*\{"nodeWeight":([\d.]+)', main, re.M):
        weight[m[1]] = float(m[2])                          # already changed before
    new = dict(weight)
    for n, (nodes, mass) in parts.items():
        lo, hi = ([f(p[k] for p in nodes.values()) for k in range(3)] for f in (min, max))
        near = [s for s, p in shell.items() if all(a - 0.3 < c < b + 0.3 for a, c, b in zip(lo, p, hi))]
        share = mass / sum(weight[s] for s in near)
        if share > 0.5:
            raise SystemExit(f"patch failed: {n} is too heavy for the {len(near)} nodes behind it")
        for s in near:
            new[s] -= weight[s] * share
    for s, w in new.items():
        if w != weight[s]:
            main, k = re.subn(rf'^(\s*\["{s}", -?[\d.][^{{\n]*\{{)([^}}\n]*)\}}',
                              lambda m: '%s"nodeWeight":%s}' % (m[1], ", ".join([f"{w:.5f}", *filter(None, [re.sub(r'"nodeWeight":[\d.]+,?\s*', "", m[2]).strip()])])),
                              main, count=1, flags=re.M)
            if k != 1:
                raise SystemExit(f"patch failed: weight of {s}")
    return main


MOUNT = {"beamSpring": 50000, "beamDamp": 25, "beamDeform": 60000}


def mount(main, uid, fixture, host, insert, strength=4000, solid=True):
    """Hangs a fixture on three nodes of its own, held by five beams each. With three nodes its picture can only move as
    one piece: nothing on it wobbles or tears. They keep the names and the group of the exported box of eight."""
    import skins
    whole = f"{uid}_EFixtureType::{fixture}"
    spots = [tuple(map(float, m.groups())) for m in re.finditer(rf'^\s*\["{re.escape(whole)}\d", (-?[\d.e-]+), (-?[\d.e-]+), (-?[\d.e-]+)', main, re.M)]
    if len(spots) != 8:
        raise SystemExit(f"patch failed: {fixture} has {len(spots)} nodes")
    near, out = sorted((min(p[0] for p in spots), max(p[0] for p in spots)), key=abs)
    low, high, y = min(p[2] for p in spots), max(p[2] for p in spots), sum(p[1] for p in spots) / 8
    main = skins.drop(main, uid, fixture, (40, 110))
    nodes = {f"{whole}{i}": p for i, p in enumerate(((near, y, low), (out, y, low), (near, y, high)))}
    names = list(nodes)
    beams = [skins.START, *(skins.tie(a, b, MOUNT) for a, b in ((names[0], names[1]), (names[0], names[2]), (names[1], names[2]))),
             f'\t\t\t{{"beamStrength":{strength}}}, {{"breakGroup":"{whole}_bg"}},']
    for n, p in nodes.items():
        far = {k: q for k, q in host.items() if math.dist(p, q) > 0.05}
        beams += [skins.tie(n, k, MOUNT) for k in spread(p, far, 5)]
    rows = [f'\t\t\t{{"group":"{whole}"}}, {{"selfCollision":false}}, {{"collision":{"true" if solid else "false"}}}, {{"nodeWeight":0.2}},', *skins.place(nodes),
            '\t\t\t{"collision":true}, {"group":""},']
    return insert(main, rows, [*beams, '\t\t\t{"breakGroup":""}, {"beamStrength":"FLT_MAX"},'])


def spread(p, host, many):
    """Nodes of a panel that hold a point from as many sides as possible."""
    ways = {k: unit(add(q, p, -1)) for k, q in host.items()}
    near = sorted(host, key=lambda k: math.dist(host[k], p))
    chosen = near[:1]
    while len(chosen) < many:
        chosen.append(min((k for k in near if k not in chosen), key=lambda k: sum(dot(ways[k], ways[c]) ** 2 for c in chosen) + 0.3 * math.dist(host[k], p)))
    return chosen


def rehang(main, fixture, host):
    """A fixture that sits on a panel moves with it: tie it to the panel's nodes instead of the body's."""
    spots = {m[1]: tuple(map(float, m.group(2, 3, 4))) for m in re.finditer(
        rf'^\s*\["([^"]*{fixture}\d)", (-?[\d.e-]+), (-?[\d.e-]+), (-?[\d.e-]+)', main, re.M)}
    count = {}

    def row(m):
        i = count[m[2]] = count.get(m[2], -1) + 1
        near = sorted(host, key=lambda k: math.dist(host[k], spots[m[2]]))
        return f'{m[1]}["{m[2]}", "{near[i % len(near)]}", '
    main = re.sub(rf'^(\s*)\["([^"]*{fixture}\d)", "(?:body|a)\d+", ', row, main, flags=re.M)
    if len(count) < 4:
        raise SystemExit(f"patch failed: mounts of {fixture}: {count}")
    return main
