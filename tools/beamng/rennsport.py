"""The S30B of 1986: Ungeist Rennsport's own car on the facelifted sedan.

A trial until the car is built in Automation; the identity (three slanted stripes in blue, grey and black) is a proposal.
Coordinates are the body mesh's (centimetres, x right, y forward, z up); wheels have x along their axle.
"""
import math
import re
from types import SimpleNamespace

import bay
import black
import dash
import editions
import facelift
import livery
import panels
import solid
import wheel
from exterior import inside_out
from safety import hits
from solid import case, hose, lathe, loft, rounded
from strips import arrays
from vectors import unit

# Twenty-four valves, six throttles, 86 x 86 mm. A target until the engine is built in Automation.
ENGINES = {"s30": SimpleNamespace(code="SH30R6-28N72-A", title="Ungeist S30B", redline=7200, value=24500, boost=None,
                                  gain=((0, 1.40), (1500, 1.42), (2500, 1.48), (3500, 1.60), (4500, 1.75), (5200, 1.93), (6000, 2.035), (6600, 2.28), (6900, 2.44), (7200, 2.46)))}
FINAL = 4.90                                                # 248 km/h at 7,200 rpm in fifth
VARS = {"$swayBarStiffness_F": 1900, "$swayBarStiffness_R": 1150, "$steeringWheelLock": 400, "$BrakePowerFront": 1.25, "$BrakePowerRear": 1.2}


def driveline(uid):
    return {f"Camso_finaldrive_rear_s30_{uid}": {
        "information": {"authors": "SeZ09", "name": f"{FINAL:.2f} Rear Final Drive (S30B)", "value": 200}, "slotType": "Camso_finaldrive_rear", "rearDiff": {"gearRatio": FINAL}}}


# ---------------------------------------------------------------- wheels

INCH = 20.32 / 19.05                                        # sixteen inches instead of fifteen
WHEELS = {"s30": (("Rennsport Two-Piece 7.5J x 16, 225/50 R16", "Ungeist Rennsport", {"F": 225, "R": 225}, {"F": 0.010, "R": 0.012}, 1.09), lambda k, shift: turbine_wheel(k, shift))}
BEAD, TREAD = 20.05, 31.25                                  # the exported tyre from the rim to the road


def turbine_wheel(k, shift):
    """Fifteen slanted vanes in a dark centre, bolted into a polished rim."""
    lip = [(19.5, 7.6), (19.5, 9.2), (19.2, 9.6), (18.85, 9.4), (18.6, 8.6), (18.0, 7.6), (17.6, 6.4), (17.4, 5.6)]
    out = lathe(k.silver, (0, 0, 0), (1, 0, 0), editions.BARREL[:7], 80) + lathe(k.chrome, (0, 0, 0), (1, 0, 0), lip, 96)
    slot = [(15.2, -3.6), (15.45, 1.5), (15.2, 6.6), (14.6, 7.4), (11.0, 3.6), (8.2, -1.6), (7.7, -5.0), (8.2, -8.2), (9.0, -8.4), (11.6, -6.6)]
    line = ((0, 4.9), (5.0, 4.9), (6.6, 5.6), (9.5, 6.4), (13, 6.7), (15.6, 6.4), (17.4, 5.7))
    out += editions.face(k.anthracite, k.graphite, 15, editions.wedge(15, 17.4), [editions.polar(slot, 0)], editions.between(line), 17.4, 3.0)
    out += editions.bolts(k.steel, 6.05, 30, 16.55, 0.34, 0.32) + editions.bolts(k.steel, 4.9, 5, 5.6, 0.85) + editions.cap(k, k.black, 5.2, 3.0, "U")
    return [(m, [((p[0] + shift, INCH * p[1], INCH * p[2]), n, uv) for p, n, uv in t]) for m, t in out]


def low_tyre(body, names):
    """The exported tyres with a lower side wall, for the larger rim. names: {exported mesh: new mesh}"""
    grow = BEAD * (INCH - 1)

    def lift(text):
        v, out = [float(x) for x in text.split()], []
        for i in range(0, len(v), 3):
            r = 100 * math.hypot(v[i + 1], v[i + 2]) * scale
            new = r + grow if r <= BEAD else BEAD + grow + (r - BEAD) * (TREAD - BEAD - grow) / (TREAD - BEAD)
            f = new / r if r else 1
            out += [v[i], v[i + 1] * f, v[i + 2] * f]
        return " ".join(f"{x:.6g}" for x in out)
    for old, new in names.items():
        i = body.index(f'<geometry id="{old}-lib"')
        j = body.index("</geometry>", i) + len("</geometry>")
        shape = body[i:j]
        raw = re.search(rf'(<float_array id="{old}-POSITION-array"[^>]*>)([^<]*)<', shape)
        v = [float(x) for x in raw[2].split()]
        far = max(math.hypot(v[k + 1], v[k + 2]) for k in range(0, len(v), 3))
        scale = TREAD / 100 / far                           # metres or centimetres, whichever the file has
        if not 0.009 < scale < 1.1:
            raise SystemExit(f"patch failed: tyre {old} {far}")
        shape = shape.replace(raw[0], f"{raw[1]}{lift(raw[2])}<").replace(old, new)
        a = body.index(f'<node name="{old}"')
        b = body.index("</node>", a) + len("</node>")
        node = body[a:b].replace(old, new)
        body = body[:j] + "\n\t" + shape + body[j:b] + "\n\t\t" + node + body[b:]
    return body


def wheel_file(uid, axle, text):
    """The part file made by editions.wheels, with the tyre and the rim's radius of a sixteen-inch wheel. Returns (text, exported tyre, new tyre)"""
    old, new = re.search(rf'"({uid}_tyre_\w+)"', text)[1], f"{uid}_tyre_low_{axle}"
    text, n = re.subn(r'\{"hubRadius":0\.2159\d*\}', f'{{"hubRadius":{0.2159 + 0.0127:.6f}}}', text)
    if n != 1:
        raise SystemExit("patch failed: rim radius")
    return text.replace(f'"{old}"', f'"{new}"'), old, new


# ---------------------------------------------------------------- identity

class Looks:
    def __init__(self, glow, looks, cars):
        self.blue = glow.plain("rs_blue", diffuseColor=[0.012, 0.085, 0.38, 1], roughnessFactor=0.25)
        self.grey = glow.plain("rs_grey", diffuseColor=[0.40, 0.41, 0.43, 1], roughnessFactor=0.25)
        self.black = glow.plain("rs_black", diffuseColor=[0.010, 0.010, 0.011, 1], roughnessFactor=0.25)
        self.crackle = glow.plain("rs_crackle", diffuseColor=[0.026, 0.026, 0.028, 1], roughnessFactor=0.60, normalMap="scharf_grain_n.dds", normalMapStrength=1.0)
        self.mesh = glow.plain("rs_opening", diffuseColor=[0.006, 0.006, 0.006, 1], roughnessFactor=0.85)
        self.paint, self.chrome, self.dark, self.vinyl = cars.paint, cars.chrome, cars.black, cars.vinyl
        self.cars = cars

    @property
    def stripes(self):
        return self.blue, self.grey, self.black


def slants(u, v, wide, high, gap, lean):
    """Three parallelograms side by side, anticlockwise."""
    step = wide + gap
    return [[(u + i * step, v), (u + i * step + wide, v), (u + i * step + wide + lean, v + high), (u + i * step + lean, v + high)] for i in range(3)]


def plate(k, grille):
    """The badge on the left of the grille, seen from the front: stripes and S30B on a black field."""
    skin, x = arrays(grille), -11.0
    z = 48.6
    at = lambda x: max(hits(skin, (x, 150, z + d), (0, 1, 0)) for d in (-1.2, -0.6, 0, 0.6, 1.2)) + 150
    a, b = at(x + 4.2), at(x - 4.2)
    right = unit((-8.4, b - a, 0))
    p = dash.Panel((x, (a + b) / 2, z), right, (0, 0, 1))
    out = p.plate(k.chrome, rounded(-4.75, -1.45, 4.75, 1.45, 0.3, 4), [], 0.30) + p.plate(k.black, rounded(-4.6, -1.3, 4.6, 1.3, 0.24, 4), [], 0.36)
    for m, o in zip((k.blue, k.grey, k.chrome), slants(-4.1, -0.85, 0.62, 1.7, 0.16, 0.55)):
        out += p.plate(m, o, [], 0.42)
    return out + p.text(k.chrome, "S30B", 1.55, 0, 1.55, 0.26, 0.40)


def emblem(k, looks):
    """The stripes on the airbag's cover, below the middle."""
    height, out = wheel.surface(wheel.cushion(looks)[0]), []
    for m, o in zip((k.blue, k.grey, k.chrome), slants(3.1, -5.9, 0.42, 1.0, 0.13, 0.30)):
        q = [wheel.at(u, v, height(u, v) + 0.05) for u, v in o]
        f = panels.face(m, *q)
        out += f if f[0][1][0][1][1] > 0 else inside_out(f)
    return out


# ---------------------------------------------------------------- engine

def twin_cam(b, k):
    """The four-valve head's broad cover in black crackle, six throttles and their air box, distributor at the front."""
    _, _, y0, y1 = bay.COVER
    foot = bay.FOOT
    half = [(8.7, 0), (8.7, 0.9), (8.05, 1.1), (8.05, 2.6), (7.75, 3.9), (6.9, 5.0), (5.6, 5.55), (4.1, 5.55), (3.0, 5.0), (2.4, 4.1), (2.2, 3.7)]
    line = [(x, foot + z) for x, z in half] + [(-x, foot + z) for x, z in half[::-1]]
    ring = lambda y, s: [(x * (1 - 0.22 * s), y, foot + (z - foot) * (1 - 0.40 * s)) for x, z in line]
    rings = [ring(y1, 1), ring(y1, 0.45), ring(y1 - 0.5, 0.12), ring(y1 - 1.4, 0), ring(y0 + 1.4, 0), ring(y0 + 0.5, 0.12), ring(y0, 0.45), ring(y0, 1)]
    out = loft(k.crackle, rings, closed=False)
    for y, d in ((y1, 1), (y0, -1)):
        pts = ring(y, 1)
        out += solid.flat(k.crackle, pts if d < 0 else pts[::-1], (0, d, 0))
    for s in (-1, 1):                                       # bright ribs along both camshafts
        for x in (4.35, 4.85, 5.35):
            out += case(b.alloy, (s * x - 0.13, y0 + 3, foot + 5.3), (s * x + 0.13, y1 - (12 if s > 0 else 3), foot + 5.78), 0.08, 0.05, 1)
        for y in (y0 + 3.2, y0 + 17, y0 + 31, y0 + 45, y1 - 3.2):
            out += lathe(b.zinc, (s * 8.4, y, foot + 0.9), (0, 0, 1), [(0.45, 0), (0.45, 0.12), (0.32, 0.12), (0.32, 0.5), (0, 0.5)], 6)
    # The cover over the plugs carries the name.
    out += case(b.alloy, (-2.35, y0 + 2.0, foot + 3.2), (2.35, y1 - 2.0, foot + 4.75), 0.4, 0.15, 3)
    top = dash.Panel((0, (y0 + y1) / 2, foot + 4.75), (0, -1, 0), (1, 0, 0))
    out += solid.raised(k.black, top.text(k.black, "UNGEIST RENNSPORT", 3.5, 0, 2.0, 0.34, 0.16, gap=.34), top.n, 0.16)
    for m, o in zip(k.stripes, slants(-26.5, -1.35, 1.5, 2.7, 0.4, 0.9)):
        out += top.plate(m, o, [], 0.10)
    cap = (4.85, y1 - 6.4, foot + 5.4)
    out += lathe(b.black, cap, (0, 0, 1), [(2.4, 0), (2.4, 0.35), (2.1, 0.45), (2.1, 1.2), (1.85, 1.45), None, (1.85, 1.45), (0, 1.45)], 28)
    for i in range(14):
        a = 2 * math.pi * i / 14
        at = [cap[0] + 2.1 * math.cos(a), cap[1] + 2.1 * math.sin(a)]
        out += panels.box(b.black, (at[0] - 0.15, at[1] - 0.15, cap[2] + 0.45), (at[0] + 0.15, at[1] + 0.15, cap[2] + 1.3))
    # Distributor on the exhaust camshaft; the leads dive under the middle cover.
    c = (-4.85, y1, foot + 2.2)
    out += lathe(b.alloy, c, (0, 1, 0), [(3.0, 0), (3.0, 1.2), None, (3.0, 1.2), (2.8, 1.3)], 28)
    out += lathe(b.black, c, (0, 1, 0), [(2.9, 1.3), (2.9, 3.0), (2.3, 4.2), None, (2.3, 4.2), (0, 4.2)], 28)
    towers = [(c[0] + 1.55 * math.cos(math.radians(a)), c[2] + 1.55 * math.sin(math.radians(a))) for a in range(30, 390, 60)]
    for i, (x, z) in enumerate(sorted(towers, key=lambda q: q[1])):
        out += lathe(b.black, (x, c[1] + 4.0, z), (0, 1, 0), [(0.48, 0), (0.42, 0.9), (0.38, 1.3), (0, 1.3)], 10)
        end = -1.5 + 0.6 * i
        out += hose(b.rubber, [(x, c[1] + 5.2, z), (x + 0.4, c[1] + 6.2 + 0.15 * i, z + 0.6), (-2.6 + 0.4 * i, c[1] + 4.6, foot + 4.8 + 0.25 * i), (end, c[1] + 1.4, foot + 5.0), (end, c[1] - 1.2, foot + 4.55), (end, c[1] - 4.0, foot + 4.2)], 0.32, 7, 4)
    # Six throttles between the head and the air box.
    low, high = foot + 1.2, foot + 6.0
    for y in bay.RUNNERS:
        way = unit((5.4, 0, 1.4))
        out += lathe(b.alloy, (8.4, y, foot + 2.0), way, [(1.9, 0), (1.9, 2.0), (2.25, 2.1), (2.25, 2.7), (1.95, 2.8), (1.95, 4.2), (2.3, 4.3), (2.3, 6.2)], 20)
        out += lathe(b.zinc, (11.4, y + 2.6, foot + 2.9), (0, 1, 0), [(0.32, 0), (0.32, 4.4)], 8)
    box = case(k.crackle, (13.6, y0 - 0.5, low), (21.2, y1 + 1.0, high), 1.6, 0.9, 5)
    out += box
    side = dash.Panel((17.4, (y0 + y1) / 2, high), (0, -1, 0), (1, 0, 0))
    out += solid.raised(b.alloy, side.text(b.alloy, "S30B", 0, 0, 2.6, 0.5, 0.14, gap=.36), side.n, 0.14)
    for v in (-2.4, 2.4):
        out += case(b.alloy, (17.4 + v - 0.12, y0 + 3, high - 0.1), (17.4 + v + 0.12, y1 - 3, high + 0.2), 0.08, 0.05, 1)
    keep = [t for t in bay.injection(b) if not (min(p[0] for p, _, _ in t[1]) > 8 and min(p[2] for p, _, _ in t[1]) > 40)]
    return out + keep


# ---------------------------------------------------------------- parts

def parts(kit, cars):
    """[(slot, key, title, value, [(mesh, group)], jbeam text)], meshes"""
    uid, glow, looks, sheets = kit.uid, kit.glow, kit.looks, kit.sheets
    k, mesh, table = Looks(glow, looks, cars), {}, []

    def add(key, groups):
        rows = []
        for g, tris in groups.items():
            if tris:
                n = f"{key}_{g.replace('scharf_', '').lower()}"
                mesh[f"{uid}_{n}"] = tris
                rows.append((n, g))
        return rows
    skin, front, rear = sheets.sheets["CarBody"], sheets.sheets["scharf_trim_bumper_f"], sheets.sheets["scharf_trim_bumper_r"]
    ahead, behind = (lambda q: q[1] > 185), (lambda q: q[1] < -187)
    d, low = 2.5, -2.2
    chin = editions.skirt(k.paint, front, 160, 11.0, (17.0, 163.0), [(-2.0, 13.4), (0.55, 13.0), (0.95, 12.4), (0.8 + 0.42 * d, 7.0), (d, low + 0.9), (d + 0.1, low + 0.2), (d - 0.5, low), (-1.5, low + 1.4), (-3.0, 6.0)], ahead, fade=4.0)
    lip = editions.skirt(k.vinyl, front, 160, 11.0, (17.0, 163.0), [(-1.0, low + 0.9), (d - 0.2, low + 0.7), (d + 1.0, low + 0.3), (d + 1.1, low - 0.1), (d + 0.8, low - 0.4), (-1.0, low - 0.2)], lambda q: q[1] > 199)
    cut = livery.Sheets({"chin": chin})
    holes = [rounded(-25, 1.2, 25, 8.2, 1.6, 6)] + [rounded(min(s * 36, s * 53), 1.6, max(s * 36, s * 53), 7.8, 1.6, 6) for s in (-1, 1)]
    chin = chin + cut.shape(k.mesh, "chin", "front", holes, 0.07)
    bars = [rounded(u0, v, u1, v + 0.35, 0.1, 2) for u0, u1 in ((-24.6, 24.6), (-52.6, -36.4), (36.4, 52.6)) for v in (2.7, 4.5, 6.3)]
    chin += cut.shape(k.vinyl, "chin", "front", bars, 0.35)
    d, low = 2.6, -0.6
    apron = editions.skirt(k.paint, rear, -156, 11.0, (-12.0, -168.0), [(-2.0, 20.0), (0.2, 18.4), (0.5 + 0.18 * d, 13.6), (0.6 + 0.55 * d, 8.0), (d, low + 1.0), (d - 0.3, low), (-1.5, low + 0.8), (-3.0, 6.0)], behind, fade=4.0)
    apron += livery.Sheets({"tail": apron}).shape(k.mesh, "tail", "rear", [rounded(-69.5, 1.0, -47.7, 11.6, 5.0, 8)], 0.06)
    body = facelift.merged(facelift.aprons(kit, k.paint), facelift.moulding(kit, kit.rubber, k.dark), editions.flares(k.paint, sheets.sheets, {"f": 1.7, "r": 2.2}), {
        "scharf_trim_bumper_f": chin + lip, "scharf_trim_bumper_r": apron, "scharf_boot": editions.boot_lip(k.paint, sheets, 3.4),
        "CarBody": editions.sills(k.paint, skin, [(-1.0, 13.6), (0.8, 13.2), (2.0, 9.0), (2.7, 3.4), (2.6, 1.8), (2.0, 1.2), (-3.0, 1.6), (-4.0, 6.0)])})
    table.append(("scharf_kit", "rennsport", "Rennsport Bumpers, Sills and Boot Lip", 5400, add("rs_kit", body), ""))
    grille, _ = facelift.standard_front(glow, looks, k.paint, shell=cars.graphite)
    mesh[f"{uid}_front_rennsport"] = grille + plate(k, [t for t in grille if all(abs(p[0]) < 24 for p, _, _ in t[1])])
    table.append(("scharf_front", "rennsport", "Rennsport Front with Ellipsoid Lamps", 780, [("front_rennsport", "CarBody")], ""))
    # Badge: stripes, code, and the maker on the right.
    lid = kit.skins["boot"]
    boot = black.badge(kit.badge, lid, "S30B", -51.6, high=3.3, edge=kit.edge)[0]
    for m, o in zip((k.blue, k.grey, k.black), slants(-58.0, 66.6, 1.25, 3.3, 0.28, 0.85)):
        boot += sheets.shape(m, "scharf_boot", "rear", [o], 0.32)
    boot += sheets.text(kit.edge, "scharf_boot", "rear", "RENNSPORT", 46.0, 68.2, 2.6, 0.78, lift=0.18, gap=.36) + sheets.text(k.chrome, "scharf_boot", "rear", "RENNSPORT", 46.0, 68.2, 2.6, 0.44, lift=0.3, gap=.36)
    table.append(("scharf_badge", "s30b", "Badge: S30B", 60, add("badge_s30b", {"scharf_boot": boot, "CarBody": dash.script(k.chrome, "S30B") + bay.type_text(k.black, "S30B", "SH30R6")}), ""))
    mesh[f"{uid}_rennsport_wheel"] = kit.steer + emblem(k, looks)
    b = bay.Looks(glow, looks)
    mesh[f"{uid}_dress_s30"] = twin_cam(b, k)
    table.append(("scharf_dress", "s30", "SH30 Twin-Cam Head and Six Throttles", 0, [("dress_s30", "engine"), ("airway", "engine")], ""))
    return table, mesh
