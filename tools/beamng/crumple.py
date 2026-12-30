"""Makes the body fold where a car should fold.

The export's outer sheet is stiffer than the frame it hangs on, so in a crash it moves back in one piece. Here the
ends get softer, the cabin and the ties between sheet and frame get stronger, and the wings, nose and tail get more
nodes for dents. Metres, as in the jbeam: y runs to the rear.
"""
import math
import re

FRONT, REAR = -1.15, 1.50                                   # the ends of the cabin
# Factors for (spring, damping, strength before it bends), by what a beam joins and where it is.
FACTORS = {("a", "a"): {"end": (1.5, 2.2, 0.9), "cabin": (1.9, 2.2, 1.7)},
           ("a", "body"): {"end": (1.5, 2.0, 2.2), "cabin": (1.7, 2.0, 3.0)},
           ("body", "body"): {"end": (0.75, 1.4, 0.22), "cabin": (1.0, 1.4, 1.1)}}
CALM = 1050                                                 # damping per kg on one node
SPACE, WEIGHT = 0.17, 0.45                                  # between new nodes, m; kg
BEAM = re.compile(r'^(\s*\["((?:a|body)\d+)", "((?:a|body)\d+)", \{)([^}\n]*)(\}\],)', re.M)


def tune(main, shell):
    count = dict.fromkeys(("end", "cabin"), 0)

    def change(m):
        kinds = tuple(sorted(re.sub(r"\d", "", n) for n in m.group(2, 3)))
        y = (shell[m[2]][1] + shell[m[3]][1]) / 2
        zone = "cabin" if FRONT < y < REAR else "end"
        rest = m[4]
        for key, f in zip(("beamSpring", "beamDamp", "beamDeform"), FACTORS[kinds][zone]):
            rest = re.sub(rf'"{key}":([\d.]+)', lambda v: f'"{key}":{float(v[1]) * f:.6g}' if float(v[1]) > 1 else v[0], rest)
        count[zone] += 1
        return m[1] + rest + m[5]
    main = BEAM.sub(change, main)
    # Too much damping on a light node makes it shake itself apart.
    load, now, mass = dict.fromkeys(shell, 0), None, {}
    for m in BEAM.finditer(main):
        c = float(re.search(r'"beamDamp":([\d.]+)', m[4])[1])
        load[m[2]] += c
        load[m[3]] += c
    for m in re.finditer(r'\{"nodeWeight":([\d.]+)\}|^\s*\["((?:body|a)\d+)", -?[\d.]+,[^{\n]*(?:\{[^}\n]*"nodeWeight":([\d.]+))?', main, re.M):
        if m[2]:
            mass[m[2]] = float(m[3] or now)
        else:
            now = m[1]
    room = {k: min(1, CALM * mass[k] / load[k]) for k in shell if load[k]}
    main = BEAM.sub(lambda m: m[1] + re.sub(r'"beamDamp":([\d.]+)', lambda v: f'"beamDamp":{float(v[1]) * min(room[m[2]], room[m[3]]):.6g}', m[4]) + m[5], main)
    if min(count.values()) < 200:
        raise SystemExit(f"patch failed: body beams {count}")
    return main, count


def dents(main, shell, skin, insert):
    """More nodes on the sheet metal outside the cabin, each held by the nodes around it. skin: points of the outer mesh."""
    tris = re.findall(r'^\s*\["(body\d+)", "(body\d+)", "(body\d+)"\],', main, re.M)
    edges = {frozenset(p) for t in tris for p in zip(t, t[1:] + t[:1])}
    made = {}
    for e in sorted(edges, key=lambda e: (-math.dist(*(shell[k] for k in e)), sorted(e))):
        a, b = (shell[k] for k in e)
        mid = tuple((p + q) / 2 for p, q in zip(a, b))
        if FRONT - 0.05 < mid[1] < REAR - 0.1 or mid[2] < 0.42 or math.dist(a, b) < 0.26:
            continue
        p = min(skin, key=lambda q: math.dist(q, mid))
        side, end = abs(p[0]) > 0.62, p[1] < -2.05 or p[1] > 2.28
        if math.dist(p, mid) > 0.13 or not (side or end) or min(math.dist(p, q) for q in (*shell.values(), *made.values())) < SPACE:
            continue
        made[f"scharf_skin_{len(made)}"] = p
    if not 20 < len(made) < 90:
        raise SystemExit(f"patch failed: {len(made)} nodes for dents")
    nodes = [f'\t\t\t{{"group":"CarBody"}}, {{"selfCollision":false}}, {{"collision":true}}, {{"nodeWeight":{WEIGHT}}},']
    nodes += [f'\t\t\t["{n}", {", ".join(f"{c:.6f}" for c in p)}, {{  }}],' for n, p in made.items()]
    beams, seen = ['\t\t\t{"beamStrength":"FLT_MAX"}, {"breakGroup":""}, {"breakGroupType":0}, {"beamSpring":90000}, {"beamDamp":35}, {"beamDeform":1500},'], set()
    everything = shell | made
    for n, p in made.items():
        near = sorted((k for k in everything if k != n and k[0] != "a"), key=lambda k: math.dist(everything[k], p))[:8]
        near += sorted((k for k in shell if k[0] == "a"), key=lambda k: math.dist(shell[k], p))[:3]
        for k in near:
            if frozenset((n, k)) not in seen:
                seen.add(frozenset((n, k)))
                beams.append(f'\t\t\t["{n}", "{k}", {{ {chr(34) + "beamDeform" + chr(34) + ":700" if k[0] == "a" else ""} }}],')
    return insert(main, [*nodes, '\t\t\t{"group":""},'], beams), made
