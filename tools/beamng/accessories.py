"""Period accessories: roof rack, tow bar, mud flaps, front fog lamps, steel wheels with hubcaps.

Coordinates are the body mesh's (centimetres, x right, y forward, z up); the wheels have their own, with the axle along x.
"""
import bay
import json
import math
import re

import panels
import solid
from dash import Panel
from exterior import inside_out
from solid import case, hose, lathe, loft, rounded
from vectors import unit

GUTTER = 62.6                                               # where the rack's feet stand on the roof's edge
BALL = (0.0, -257.5, 22.0)
FOG = (46.0, 221.5, 13.6)


class Looks:
    def __init__(self, glow, looks, paint):
        plain = glow.plain
        self.paint, self.chrome, self.rubber = paint, looks.chrome, looks.vinyl
        self.black = plain("extra_black", diffuseColor=[0.020, 0.020, 0.021, 1], roughnessFactor=0.40)
        self.wood = plain("extra_wood", diffuseMap="scharf_velour_d.dds", diffuseColor=[0.62, 0.40, 0.21, 1], roughnessFactor=0.55)
        self.tan = plain("extra_tan", diffuseMap="scharf_leather_d.dds", normalMap="scharf_leather_n.dds", diffuseColor=[1.0, 0.62, 0.34, 1], roughnessFactor=0.5)
        self.green = plain("extra_green", diffuseMap="scharf_leather_d.dds", normalMap="scharf_leather_n.dds", diffuseColor=[0.34, 0.42, 0.30, 1], roughnessFactor=0.55)
        self.silver = plain("extra_silver", diffuseColor=[0.52, 0.53, 0.54, 1], roughnessFactor=0.38, metallicFactor=0.7)
        self.hole = plain("extra_hole", diffuseColor=[0.008, 0.008, 0.008, 1], roughnessFactor=0.9)
        self.white = looks.print
        glow.new[self.silver].update({"doubleSided": True, "invertBackFaceNormals": True})
        self.repeat = {self.tan: 22, self.green: 22, self.wood: 30}
        self.fog = {}
        for n, tint, light in (("white", [0.80, 0.82, 0.82], [1, 0.80, 0.50]), ("yellow", [0.95, 0.72, 0.06], [1, 0.62, 0.08])):
            glass = glow.add(f"fog_glass_{n}", "fixtureglass_headlight_002", {"fog_filament": 1}, light, opacityFactor=0.55, diffuseColor=[*tint, 0.55],
                             normalMap="scharf_flutes_n.dds", normalMapStrength=1)
            self.fog[n] = glass, glow.add(f"fog_mirror_{n}", "chromefixture", {"fog_filament": 1}, light, diffuseColor=[0.9, 0.9, 0.9, 1], roughnessFactor=0.08, metallicFactor=1)


def rack(k):
    """A roof rack: four feet on the roof's edge, two bars, a chrome rail and wooden slats."""
    out, front, rear = [], 8.0, -88.0
    for y in (front - 14, rear + 14):
        for s in (-1, 1):
            foot = [(s * 64.2, y, 111.6 if y > -40 else 110.4), (s * 63.2, y, 116.0), (s * 60.0, y, 122.0), (s * 56.0, y, 124.6)]
            out += hose(k.chrome, foot, 1.0, 12, 5)
            out += case(k.rubber, (min(s * 60.0, s * 64.4), y - 3.4, 111.8 if y > -40 else 110.8), (max(s * 60.0, s * 64.4), y + 3.4, 117.6), 1.0, 0.5, 3)
            out += lathe(k.chrome, (s * 64.2, y, 114.6), (s, 0, 0), [(0.9, 0), (0.9, 1.0), (0.6, 1.3), (0, 1.3)], 6)
        out += hose(k.chrome, [(-57, y, 124.4), (0, y, 125.0), (57, y, 124.4)], 1.0, 12, 8)
    for i in range(9):
        x = -46 + 11.5 * i
        out += case(k.wood, (x - 2.6, rear + 1, 125.7), (x + 2.6, front - 1, 127.1), 0.6, 0.35, 3)
    ring = [(x, y, 131.4) for x, y in rounded(-54, rear - 1, 54, front + 1, 9, 6)]
    low = [(x, y, 126.4) for x, y in rounded(-54, rear - 1, 54, front + 1, 9, 6)]
    for loop in (ring, low):
        out += hose(k.chrome, loop + loop[:1], 0.75, 10, 1)
    for x, y in [(s * 54, y) for s in (-1, 1) for y in (0, -20, -40, -60, -80)] + [(x, y) for y in (front + 1, rear - 1) for x in (-36, -12, 12, 36)]:
        out += hose(k.chrome, [(x, y, 126.4), (x, y, 129.0), (x, y, 131.4)], 0.45, 8, 1)
    return out


def luggage(k):
    """Two leather suitcases on the rack."""
    out = []
    for mat, (x0, x1, y0, y1, h) in ((k.tan, (-44, 34, -44, 0, 22)), (k.green, (-40, 22, -84, -47, 18))):
        z = 127.2
        out += case(mat, (x0, y0, z), (x1, y1, z + h), 3.0, 2.0, 5)
        for x in (x0 + 16, x1 - 16):                        # straps
            line = [(x, y0 - 0.25, z + 0.3), (x, y0 - 0.25, z + h - 1.2), (x, y0 + 1.4, z + h + 0.25), (x, y1 - 1.4, z + h + 0.25), (x, y1 + 0.25, z + h - 1.2), (x, y1 + 0.25, z + 0.3)]
            for a, b in zip(line, line[1:]):
                out += panels.face(k.black, (a[0] - 1.6, *a[1:]), (b[0] - 1.6, *b[1:]), (b[0] + 1.6, *b[1:]), (a[0] + 1.6, *a[1:]))
            out += case(k.chrome, (x - 2.1, y0 - 1.0, z + h * 0.55), (x + 2.1, y0 - 0.2, z + h * 0.55 + 2.8), 0.4, 0.2, 2)
        m = (x0 + x1) / 2
        out += hose(k.black, [(m - 7, y0 + 0.2, z + h * 0.62), (m - 6.4, y0 - 2.6, z + h * 0.62), (m, y0 - 3.0, z + h * 0.62), (m + 6.4, y0 - 2.6, z + h * 0.62), (m + 7, y0 + 0.2, z + h * 0.62)], 0.8, 9, 4)
        for x in (x0 + 5, x1 - 5):
            out += case(k.chrome, (x - 2.0, y0 - 0.7, z + h - 6.4), (x + 2.0, y0 + 0.3, z + h - 3.6), 0.4, 0.2, 2)
    return out


def tow_bar(k):
    """Cross tube behind the bumper, swan neck, ball and a socket for the trailer's lamps."""
    out = hose(k.black, [(-46, -212, 9.0), (0, -212, 9.0), (46, -212, 9.0)], 2.4, 4, 2)
    out += hose(k.black, [(0, -206, 7.0), (0, -224, 4.4), (0, -240, 2.9), (0, -250.5, 4.6), (0, -256.4, 10.0), (0, BALL[1], 15.6), (0, BALL[1], 18.4)], 2.0, 16, 7)
    out += lathe(k.chrome, (0, BALL[1], 18.2), (0, 0, 1), [(2.6, 0), (2.6, 0.7), (1.5, 0.9), (1.45, 1.8)] + [(2.5 * math.cos(math.radians(a)), 3.8 + 2.5 * math.sin(math.radians(a))) for a in range(-52, 91, 13)], 26)
    out += panels.box(k.black, (6.0, -238.6, 1.6), (13.6, -237.9, 10.0)) + hose(k.black, [(1, -232, 3.6), (7, -236, 3.4), (9.8, -238, 4.0)], 0.8, 8, 4)
    out += lathe(k.black, (9.8, -238.6, 5.8), (0, -1, 0), [(3.1, 0), (3.1, 2.6), (2.7, 3.0), None, (2.7, 3.0), (0, 3.0)], 24)
    return out


def flaps(k):
    """Rubber mud flaps behind all four wheels."""
    out = []
    for s in (-1, 1):
        for y, x0, x1, top, low in ((114.6, 66.5, 86.0, 20.0, -5.5), (-175.6, 66.0, 86.4, 21.0, -5.0)):
            a, b = sorted((s * x0, s * x1))
            line = [(top, 0.0), (10, -0.2), (0, -0.9), (low, -2.0)]
            for (z0, d0), (z1, d1) in zip(line, line[1:]):
                rear = [(a, y + d1 - 0.6, z1), (b, y + d1 - 0.6, z1), (b, y + d0 - 0.6, z0), (a, y + d0 - 0.6, z0)]
                front = [(q[0], q[1] + 0.6, q[2]) for q in rear]
                out += panels.face(k.black, *rear) + panels.face(k.black, *front[::-1])
                out += panels.face(k.black, rear[0], rear[3], front[3], front[0]) + panels.face(k.black, rear[1], front[1], front[2], rear[2])
            out += panels.box(k.black, (a, y - 2.6, low - 0.4), (b, y - 1.9, low + 0.9))
            plate = Panel(((a + b) / 2, y - 1.02, 4.4), (1, 0, 0), (0, 0.09, 1))
            out += plate.text(k.white, "UNGEIST", 0, 0, 2.3, 0.36, 0.0)
            out += lathe(k.chrome, (a + 2, y - 0.6, 17.5), (0, -1, 0), [(0.7, 0), (0.7, 0.3), (0, 0.4)], 8) + lathe(k.chrome, (b - 2, y - 0.6, 17.5), (0, -1, 0), [(0.7, 0), (0.7, 0.3), (0, 0.4)], 8)
    return out


def fogs(k, kind):
    """Rectangular lamps under the bumper."""
    glass, mirror = k.fog[kind]
    out = []
    for s in (-1, 1):
        c = (s * FOG[0], FOG[1], FOG[2])
        face = Panel(c, (-1, 0, 0), (0, 0, 1))              # looks forward
        ring = lambda grow, n, r=1.6: face.ring(rounded(-8.4 - grow, -4.5 - grow, 8.4 + grow, 4.5 + grow, max(0.3, r + grow), 5), n)
        out += loft(k.black, [ring(-3.4, -7.5), ring(-1.4, -6.6), ring(0.0, -4.0), ring(0.2, 0.0), ring(0.0, 0.5), ring(-0.7, 0.6), ring(-0.8, 0.1)]) + solid.disc(k.black, ring(-3.4, -7.5)[::-1])
        out += inside_out(loft(mirror, [ring(-3.3, -3.8), ring(-2.2, -3.2), ring(-1.2, -1.6), ring(-0.8, 0.1)]) + solid.disc(mirror, ring(-3.3, -3.8)[::-1]))
        out += solid.disc(glass, ring(-0.8, 0.12), face.at(0, 0, 0.55))
        out += panels.box(k.black, (c[0] - 1.2, c[1] - 6.0, c[2] + 4.0), (c[0] + 1.2, c[1] - 3.4, c[2] + 9.5))
    return out


def wheel(k, shift):
    """Pressed steel, silver, with a chrome hubcap that has a band in the body colour. The outside is at +x."""
    x = (1, 0, 0)
    out = lathe(k.silver, (shift, 0, 0), x, [(18.4, -5.6), (19.5, -5.6), (19.5, -4.6), (18.4, -3.9), (17.4, -2.0), (17.4, 2.2), (18.3, 4.6), (18.8, 6.6), (19.5, 7.6), (19.5, 8.7), (19.2, 9.0),
                                             (18.7, 8.8), (18.2, 7.0), (17.6, 5.0), (16.9, 3.7), (16.2, 3.6), (15.4, 4.1), (14.2, 5.2), (13.2, 5.5), (6.0, 5.2), (0, 5.2)], 64)
    for i in range(12):
        a = 2 * math.pi * i / 12
        w = (0, math.cos(a), math.sin(a))
        n = unit((1.0, 0.92 * w[1], 0.92 * w[2]))
        out += lathe(k.hole, (shift + 4.72, 14.85 * w[1], 14.85 * w[2]), n, [(1.05, 0.0), (1.0, 0.06), (0, 0.06)], 16)
    cap = lambda mat, line: lathe(mat, (shift, 0, 0), x, line, 64)
    out += cap(k.chrome, [(12.4, 4.6), (12.75, 5.4), (12.6, 6.1), (11.9, 6.6), (11.0, 6.9)]) + cap(k.paint, [(11.0, 6.9), (10.2, 7.35), (8.6, 8.0), (6.9, 8.45)])
    out += cap(k.chrome, [(6.9, 8.45), (6.7, 8.75), (6.3, 8.8), (6.0, 8.55), (5.6, 8.5)]) + cap(k.black, [(5.6, 8.5), (5.2, 8.5)]) + cap(k.chrome, [(5.2, 8.5), (5.0, 8.85), (3.6, 9.2), (0, 9.35)])
    face = Panel((shift + 9.37, 0, 0), (0, 1, 0), (0, 0, 1))
    return out + solid.raised(k.black, face.text(k.black, "U", 0, 0, 3.4, 0.62, 0.08), face.n, 0.25)


SPRING = '{"beamPrecompression":1, "beamType":"|NORMAL", "beamLongBound":1, "beamShortBound":1}'
# The trailer end of the game's own trailers looks for this tag; L couples and lets go.
COUPLER = {"couplerTag": "tow_hitch", "couplerStrength": 2001000, "couplerRadius": 1, "nodeWeight": 5}


def structure(nodes, hold, shell, anchors, extra=None):
    """Nodes of a part, each tied to the body, as jbeam text."""
    names = list(nodes)
    rows = [f'\t\t\t["{n}", {", ".join(f"{c:.6f}" for c in p)}, {json.dumps(extra or {})}],' for n, p in nodes.items()]
    beams = [f'\t\t\t["{a}", "{b}"],' for i, a in enumerate(names) for b in names[i + 1:]]
    beams += [f'\t\t\t["{n}", "{s}"],' for n, p in nodes.items() for s in anchors(p, shell, hold.get("many", 6))]
    return ('\t\t"nodes": [\n\t\t\t["id", "posX", "posY", "posZ"],\n\t\t\t{"collision":false}, {"selfCollision":false}, '
            f'{{"nodeWeight":{hold["weight"]}}},\n' + "\n".join(rows) + '\n\t\t],\n\t\t"beams": [\n\t\t\t["id1:", "id2:"],\n\t\t\t'
            + SPRING + f', {{"beamSpring":{hold["spring"]}, "beamDamp":{hold["damp"]}, "beamDeform":{hold["deform"]}, "beamStrength":{hold["strength"]}}},\n'
            + "\n".join(beams) + "\n\t\t],\n")


def tied(frames, shell, anchors):
    """The pivots of things that turn, held like those of the main part."""
    nodes, beams = [], []
    for f in frames:
        points = f.nodes()
        a, b, c = points
        nodes += [f'\t\t\t["{n}", {", ".join(f"{v:.6f}" for v in p)}],' for n, p in points.items()]
        beams += [f'\t\t\t["{p}", "{q}"],' for p, q in ((a, b), (a, c), (b, c))] + [f'\t\t\t["{n}", "{s}"],' for n, p in points.items() for s in anchors(p, shell, 3)]
    return ('\t\t"nodes": [\n\t\t\t["id", "posX", "posY", "posZ"],\n\t\t\t{"collision":false}, {"selfCollision":false}, {"nodeWeight":0.05},\n' + "\n".join(nodes)
            + '\n\t\t],\n\t\t"beams": [\n\t\t\t["id1:", "id2:"],\n\t\t\t' + SPRING + ', {"beamSpring":10000, "beamDamp":15, "beamDeform":10000, "beamStrength":"FLT_MAX"},\n'
            + "\n".join(beams) + "\n\t\t],\n")


def braces(shell, joints, ties):
    """Stiff beams between the body's nodes nearest to a roll cage's joints."""
    near = [min(shell, key=lambda s: math.dist(shell[s], p)) for p in joints]
    pairs = {tuple(sorted((near[a], near[b]))) for a, b in ties if near[a] != near[b]}
    return ('\t\t"beams": [\n\t\t\t["id1:", "id2:"],\n\t\t\t' + SPRING + ', {"beamSpring":700000, "beamDamp":60, "beamDeform":90000, "beamStrength":"FLT_MAX"},\n'
            + "\n".join(f'\t\t\t["{a}", "{b}"],' for a, b in sorted(pairs)) + "\n\t\t],\n")


def skid(uid, corners, shell, anchors):
    """A plate that touches the ground before the engine does."""
    nodes = {f"scharf_guard_{i}_{uid}": p for i, p in enumerate(corners)}
    text = structure(nodes, {"weight": 1.6, "spring": 400000, "damp": 60, "deform": 40000, "strength": 120000, "many": 8}, shell, anchors)
    text = text.replace('{"collision":false}, {"selfCollision":false}', '{"collision":true}, {"selfCollision":false}, {"nodeMaterial":"|NM_METAL"}, {"frictionCoef":0.4}', 1)
    n = list(nodes)
    faces = [(n[0], n[2], n[1]), (n[1], n[2], n[3]), (n[2], n[4], n[3]), (n[3], n[4], n[5])]
    return text + '\t\t"triangles": [\n\t\t\t["id1:", "id2:", "id3:"],\n' + "".join(f"\t\t\t{json.dumps(list(f))},\n" for f in faces) + "\t\t],\n"


def fog_props(uid, world, tint):
    """The lamps' light: wide, short and slightly down, on their own three nodes each."""
    zero, nodes, props = {"x": 0, "y": 0, "z": 0}, {}, []
    r, g, b = tint
    for i, s in enumerate((-1, 1)):
        x, y, z = world((s * FOG[0], FOG[1] + 1.5, FOG[2]))
        n = [f"scharf_fog_{i}_{k}_{uid}" for k in range(3)]
        nodes |= {n[0]: (x, y, z), n[1]: (x - 0.1, y, z), n[2]: (x, y - 0.006, z + 0.1)}
        props.append(["fog_filament", "SPOTLIGHT", *n, zero, zero, zero, 0, 0, 0, 1,
                      {"baseTranslation": {"x": 0, "y": 0, "z": 0.01}, "lightInnerAngle": 50, "lightOuterAngle": 100, "lightRange": 28, "lightBrightness": 0.45,
                       "flareScale": 0.03, "lightColor": {"r": r, "g": g, "b": b, "a": 255}, "lightCastShadows": False, "lightScaling": {}}])
    return nodes, props


SLOTS = (("scharf_front", "scharf_front_a4_{uid}", "Front End", True), ("scharf_seats", "scharf_seats_standard_{uid}", "Seats", True), ("scharf_roof", "scharf_roof_standard_{uid}", "Sunroof", True), ("scharf_fogs", "", "Front Fog Lamps", False),
         ("scharf_rack", "", "Roof Rack", False), ("scharf_tow", "", "Tow Bar", False), ("scharf_flaps", "", "Mud Flaps", False),
         ("scharf_sign", "", "Roof Sign or Beacon", False), ("scharf_guard", "", "Underbody Guard", False), ("scharf_equipment", "", "Cabin Equipment", False), ("scharf_livery", "", "Lettering and Foils", False), ("scharf_dirt", "", "Dirt", False),
         ("scharf_badge", "scharf_badge_standard_{uid}", "Badge", False), ("scharf_wood", "", "Wood Trim", False), ("scharf_computer", "", "On-Board Computer", False), ("scharf_cluster", "scharf_cluster_standard_{uid}", "Instruments", True), ("scharf_kit", "", "Body Kit", False),
         ("scharf_lampwipers", "", "Headlamp Wipers", False), ("scharf_shiftlight", "", "Shift Light", False), ("scharf_codriver", "", "Co-Driver's Board", False), ("scharf_pedals", "scharf_pedals_rubber_{uid}", "Pedals", True), ("scharf_dash", "scharf_dash_standard_{uid}", "Dashboard", True), ("scharf_wheel", "scharf_wheel_standard_{uid}", "Steering Wheel", True), ("scharf_pipes", "scharf_pipes_single_{uid}", "Tail Pipes", False), ("scharf_dress", "scharf_dress_standard_{uid}", "Engine Cover", True), 
         ("scharf_emblem", "scharf_emblem_eagle_{uid}", "Signs on Bonnet and Boot", False), ("scharf_mirrors", "scharf_mirrors_doors_{uid}", "Outside Mirrors", True), ("scharf_plate_front", "scharf_plate_front_standard_{uid}", "Front Number Plate", False), ("scharf_tape", "scharf_tape_ungeist_{uid}", "Cassette", False), ("skin_interior", "", "Interior Colour", False), ("skin_plate", "", "Number Plates", False))


def slots(uid):
    """Rows for the main part's slot table."""
    return "".join(f"\t\t\t{json.dumps([kind, default.format(uid=uid), title] + ([{'coreSlot': True}] if core else []))},\n" for kind, default, title, core in SLOTS)


def prop_rows(props):
    return ('\t\t"props": [\n\t\t\t["func", "mesh", "idRef:", "idX:", "idY:", "baseRotation", "rotation", "translation", "min", "max", "offset", "multiplier"],\n'
            + "".join(f"\t\t\t{json.dumps(p)},\n" for p in props) + "\t\t],\n")


def parts(uid, glow, looks, paint, place, world, shell, anchors, fronts, grille, others):
    """Everything in the parts menu that is one mesh on the body, and the two front ends. Returns the file and the meshes."""
    k = Looks(glow, looks, paint)
    looks.repeat |= k.repeat
    roof, bags = rack(k), luggage(k)
    mesh = {"type_none": bay.type_text(looks.dark, "SCHARF B", "G SIX"), "front_mesh": fronts[0], "front_standard": fronts[1], "rack": roof, "luggage": bags, "tow_bar": tow_bar(k), "mud_flaps": flaps(k),
            "fogs_white": fogs(k, "white"), "fogs_yellow": fogs(k, "yellow")}
    row = lambda n, group="CarBody": f'\t\t\t["{uid}_{n}", ["{group}"], [], {place}],\n'
    bumper = "scharf_trim_bumper_f"
    lamps = {"white": (255, 226, 180), "yellow": (255, 190, 40)}
    ball = structure({f"scharf_tow_ball_{uid}": world(BALL)}, {"weight": 5, "spring": 700000, "damp": 90, "deform": 60000, "strength": 200000, "many": 16}, shell, anchors, COUPLER)
    table = [("scharf_front", "standard", "Round Lamps, as in Version 16", 0, row("front_standard"), ""),
             ("scharf_front", "mesh", "Square Mesh Grille and Fluted Lamps", 0, row("front_mesh") + f"\t\t\t{grille},\n", ""),
             ("scharf_rack", "chrome", "Chrome Roof Rack", 220, row("rack"), ""),
             ("scharf_rack", "luggage", "Chrome Roof Rack with Suitcases", 380, row("rack") + row("luggage"), ""),
             ("scharf_tow", "ball", "Tow Bar", 350, row("tow_bar"), ball),
             ("scharf_flaps", "rubber", "Mud Flaps", 40, row("mud_flaps"), "")]
    for tint, colour in lamps.items():
        nodes, props = fog_props(uid, world, colour)
        text = structure(nodes, {"weight": 0.3, "spring": 60000, "damp": 15, "deform": 4000, "strength": 9000}, shell, anchors)
        text += prop_rows(props)
        table.append(("scharf_fogs", tint, f"Front Fog Lamps, {tint.title()}", 180, row(f"fogs_{tint}", bumper), text))
    for maker in others:
        entries, more = maker(k, lambda nodes, hold, extra=None: structure(nodes, hold, shell, anchors, extra))
        table += [(slot, key, title, value, "".join(row(*r) if len(r) == 2 else f"\t\t\t{r[0]},\n" for r in rows), text) for slot, key, title, value, rows, text in entries]
        mesh |= {n[len(uid) + 1:]: t for n, t in more.items()}
    table.append(("scharf_badge", "none", "No Badge", 0, row("type_none"), ""))
    out = [f'\t"{slot}_{key}_{uid}": {{\n\t\t"information": {{"authors":"SeZ09", "name":"{title}", "value":{value}}},\n\t\t"slotType": "{slot}",\n{more}'
           f'\t\t"flexbodies": [\n\t\t\t["mesh", "[group]:", "nonFlexMaterials"],\n{rows}\t\t]\n\t}}' for slot, key, title, value, rows, more in table]
    return "{\n" + ",\n".join(out) + "\n}\n", {f"{uid}_{n}": t for n, t in mesh.items()}, k


def steel_wheels(uid, k, texts):
    """The exported wheels' part files with the pressed steel wheel in place of the alloy-look one."""
    out, mesh = {}, {}
    for axle, text in texts.items():
        name, end = re.search(rf'"({uid}_wheel_\w+)"', text)[1], {"F": "front", "R": "rear"}[axle]
        text = text.replace(f'"Camso_wheels_{end}_{uid}"', f'"Camso_wheels_{end}_steel_{uid}"', 1).replace(f'"{name}"', f'"{uid}_wheel_steel_{axle}"')
        text, n = re.subn(r'"name":"[^"]*"', f'"name":"Steel 195/65 R15 Wheels with Hubcaps, {end.title()}"', text, count=1)
        if n != 1 or name in text:
            raise SystemExit("patch failed: steel wheels")
        out[axle], mesh[f"{uid}_wheel_steel_{axle}"] = text, wheel(k, {"F": 0, "R": 0.5}[axle])
    return out, mesh


# Interiors: velour or leather, console and wheel leather, stitching, carpet, tint of the houndstooth.
INTERIORS = {"cream": ((0.800, 0.735, 0.610), (0.74, 0.66, 0.53), (0.45, 0.33, 0.20), (0.240, 0.200, 0.150), (1.0, 0.97, 0.88)),
             "black": ((0.055, 0.055, 0.058), (0.10, 0.10, 0.105), (0.16, 0.16, 0.165), (0.045, 0.045, 0.047), (0.62, 0.62, 0.64)),
             "blue": ((0.165, 0.200, 0.285), (0.19, 0.23, 0.34), (0.30, 0.35, 0.45), (0.050, 0.060, 0.085), (0.78, 0.85, 1.0)),
             "grey": ((0.330, 0.335, 0.345), (0.13, 0.13, 0.135), (0.30, 0.30, 0.31), (0.085, 0.086, 0.090), (0.88, 0.89, 0.92)),
             "graphite": ((0.300, 0.306, 0.322), (0.090, 0.091, 0.096), (0.34, 0.05, 0.04), (0.040, 0.040, 0.042), (0.50, 0.51, 0.54)),
             "saddle": ((0.800, 0.735, 0.610), (0.660, 0.420, 0.280), (0.62, 0.50, 0.34), (0.200, 0.135, 0.090), (1.0, 0.97, 0.88)),
             "werk": ((0.052, 0.052, 0.055), (0.10, 0.10, 0.105), (0.34, 0.05, 0.04), (0.040, 0.040, 0.042), (0.66, 0.36, 0.32)),
             "rennsport": ((0.165, 0.200, 0.285), (0.10, 0.11, 0.14), (0.10, 0.20, 0.52), (0.045, 0.050, 0.066), (0.58, 0.68, 0.95)),
             "beige": ((0.700, 0.600, 0.485), (0.60, 0.43, 0.31), (0.55, 0.46, 0.36), (0.200, 0.160, 0.120), (1.0, 0.92, 0.80)),
             "brown": ((0.380, 0.243, 0.188), (0.5176, 0.1882, 0.1882), (0.50, 0.32, 0.23), (0.055, 0.052, 0.050), (1, 1, 1))}
KINDS = {"velour": r"material_\d+_cs_suede_inst|scharf_suede", "cloth": r"material_\d+_cs_cloth_lines_inst|scharf_check", "trim": r"material_\d+_rb_rk_alcantara_master|scharf_rim_leather|scharf_nappa",
         "hide": "scharf_hide", "thread": "scharf_thread", "carpet": "scharf_carpet"}


def interiors(uid, materials):
    """Interior colours as skins: a second set of materials with the skin's name behind the material's own."""
    parts, new = {}, {}
    for colour, (seat, trim, thread, carpet, check) in INTERIORS.items():
        for stuff in ("cloth", "leather"):
            if (colour, stuff) == ("brown", "cloth"):
                continue                                    # the standard one
            skin = f"scharf_{colour}_{stuff}"
            count = dict.fromkeys(KINDS, 0)
            for m, old in materials.items():
                kind = next((n for n, p in KINDS.items() if re.fullmatch(f"(?:{p})_{uid}", m)), None)
                if not kind:
                    continue
                count[kind] += 1
                mat = json.loads(json.dumps(old))
                key = f"{m}.skin_interior.{skin}"
                mat["name"] = mat["mapTo"] = key
                stage = mat["Stages"][0]
                tint = {"velour": seat, "cloth": check, "trim": trim, "hide": seat, "thread": thread, "carpet": carpet}[kind]
                if kind == "hide" or stuff == "leather" and kind in ("velour", "cloth"):
                    # The leather's own colour map is too dark for beige, so the velour's gives the tone and the normal map the grain.
                    tint = seat
                    stage.update(diffuseMap="scharf_velour_d.dds", normalMap="scharf_leather_n.dds", roughnessFactor=0.44)
                stage["diffuseColor"] = [*(round(c, 4) for c in tint), 1]
                new[key] = mat
            if not all(count.values()):
                raise SystemExit(f"patch failed: interior colours {count}")
            named = {"saddle": "Cream and Brown"}.get(colour, colour.title())
            title = f"{named} Leather" if stuff == "leather" else f"{named} Velour with Houndstooth"
            parts[f"scharf_interior_{colour}_{stuff}_{uid}"] = {
                "information": {"authors": "SeZ09", "name": title, "value": 900 if stuff == "leather" else 150}, "slotType": "skin_interior", "skinName": skin}
    return parts, new
