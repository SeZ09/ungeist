"""Makes the body fold where a car should fold.

The export's outer sheet is stiffer than the frame it hangs on, so in a crash it moves back in one piece. Here the
ends get softer, the cabin and the ties between sheet and frame get stronger. skins.py gives both ends more nodes.
Metres, as in the jbeam: y runs to the rear.
"""
import re

FRONT, REAR = -1.15, 1.50                                   # the ends of the cabin
# Factors for (spring, damping, strength before it bends), by what a beam joins and where it is.
FACTORS = {("a", "a"): {"end": (1.5, 2.2, 0.9), "cabin": (1.9, 2.2, 1.7)},
           ("a", "body"): {"end": (1.5, 2.0, 2.2), "cabin": (1.7, 2.0, 3.0)},
           ("body", "body"): {"end": (0.75, 1.4, 0.22), "cabin": (1.0, 1.4, 1.1)}}
ROOF, HELD = 1.6, 10                                        # the roof is held down this much better, or it pops up in the middle
CALM = 1050                                                 # damping per kg on one node
BEAM = re.compile(r'^(\s*\["((?:a|body)\d+)", "((?:a|body)\d+)", \{)([^}\n]*)(\}\],)', re.M)


def tune(main, shell):
    count = dict.fromkeys(("end", "cabin"), 0)

    def change(m):
        kinds = tuple(sorted(re.sub(r"\d", "", n) for n in m.group(2, 3)))
        y = (shell[m[2]][1] + shell[m[3]][1]) / 2
        zone = "cabin" if FRONT < y < REAR else "end"
        rest, held = m[4], HELD if zone == "cabin" and kinds == ("a", "body") and max(shell[m[2]][2], shell[m[3]][2]) > ROOF else 1
        for key, f in zip(("beamSpring", "beamDamp", "beamDeform"), FACTORS[kinds][zone]):
            rest = re.sub(rf'"{key}":([\d.]+)', lambda v: f'"{key}":{float(v[1]) * f * (held if key == "beamDeform" else 1):.6g}' if float(v[1]) > 1 else v[0], rest)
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

