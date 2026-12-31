"""The Modellpflege of 1986: body-coloured bumper aprons, broad side mouldings, ellipsoid dipped beams, ribbed tail lamps,
new wheel covers and an on-board computer where the clock was.

A trial until the cars are built in Automation. Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import math
from types import SimpleNamespace

import bay
import black
import dash
import editions
import front
import panels
import solid
from exterior import inside_out
from safety import hits
from solid import lathe, loft, rounded
from strips import arrays
from vectors import cross, dot, unit

# ---------------------------------------------------------------- engines

# With catalytic converter and unleaded fuel: a few hp less than in 1982, mostly at the top.
ENGINES = {
    "203": SimpleNamespace(code="G20R6-12N67-B", title="Ungeist 203B", redline=6700, value=6300, boost=None,
                           gain=((0, 1.0), (1500, 1.0), (3000, 0.99), (4500, 0.98), (5500, 0.98), (6200, 0.984), (6700, 0.965))),
    "233": SimpleNamespace(code="G23R6-13N66-B", title="Ungeist 233B", redline=6600, value=7400, boost=None,
                           gain=((0, 1.14), (1500, 1.145), (3000, 1.15), (4200, 1.16), (5200, 1.155), (6000, 1.145), (6600, 1.11), (6700, 1.10))),
    "273": SimpleNamespace(code="G27R6-16N62-B", title="Ungeist 273B", redline=6200, value=8600, boost=None,
                           gain=((0, 1.34), (1500, 1.35), (3000, 1.38), (4200, 1.395), (5200, 1.375), (5800, 1.345), (6200, 1.29), (6700, 1.15))),
    "273w": SimpleNamespace(code="G27R6-20N65-B", title="Ungeist 273B Werk", redline=6500, value=11800, boost=None,
                            gain=((0, 1.31), (1500, 1.33), (2800, 1.39), (4000, 1.46), (5000, 1.57), (6000, 1.645), (6500, 1.63), (6700, 1.59)))}


# ---------------------------------------------------------------- outside

SIDE = [(-1.5, 25.6), (0.55, 25.8), (1.35, 26.5), (1.62, 27.8), (1.62, 29.6), (1.30, 29.9), (1.22, 30.7), (1.30, 31.5), (1.62, 31.8), (1.62, 33.9), (1.35, 35.2), (0.55, 35.9), (-1.5, 36.1)]
LINE = [(1.18, 29.95), (1.66, 30.1), (1.86, 30.45), (1.90, 30.7), (1.86, 30.95), (1.66, 31.3), (1.18, 31.45)]


def moulding(kit, mat, bright):
    """A moulding along the side as broad as the bumpers', with the same bright line. {group: triangles}"""
    sheets, out = kit.sheets.sheets, {}
    doors = {"f": (77.6, -31.6), "r": (-32.8, -101.8)}
    pieces = [(f"scharf_door_{e}{d}", f"scharf_trim_side_{e}{d}", s, *doors[e]) for e in "fr" for d, s in (("l", -1), ("r", 1))]
    pieces += [("CarBody", f"scharf_trim_side_{d}", s, 116.0, 78.8) for d, s in (("l", -1), ("r", 1))]
    for sheet, group, s, y0, y1 in pieces:
        skin, rows = arrays([t for t in sheets[sheet] if all(abs(p[0]) > 70 for p, _, _ in t[1])]), []
        ys = [y0, *(y0 + (y1 - y0) * i / 24 for i in range(1, 24)), y1]
        foot = [max(hits(skin, (0, y, z), (s, 0, 0)) for z in (28.2, 33.6, 38.0)) for y in ys]
        for i in range(1, len(foot)):                       # past the panel's edge it goes on straight
            foot[i] = foot[i] or foot[i - 1]
        foot[0] = foot[0] or foot[1]
        if min(foot) < 70:
            raise SystemExit(f"patch failed: side moulding {group} {min(foot):.1f}")
        for i, (y, x) in enumerate(zip(ys, foot)):
            end = min(i, 24 - i)
            rows.append((y, x + 0.9, {0: 0.72}.get(end, 1.0)))
        whole = []
        for line, m in ((SIDE, mat), (LINE, bright)):
            rings = [[(s * (x + (d * k if d > 0 else d)), y, 30.85 + (z - 30.85) * (0.96 if k < 1 else 1)) for d, z in line] for y, x, k in rows]
            bar = loft(m, rings, closed=False)
            if sum(n[0] * s for _, t in bar for _, n, _ in t) < 0:
                bar = inside_out(bar)
            whole += bar
            for r, way in ((rings[0], 1), (rings[-1], -1)):
                cap = solid.disc(m, r)
                whole += cap if sum(n[1] for _, t in cap for _, n, _ in t) * way > 0 else inside_out(cap)
        out[group] = whole
    return out


def aprons(kit, paint):
    """The lower half of both bumpers in body colour."""
    return {g: kit.sheets.foil(paint, [t for t in kit.sheets.sheets[g] if "mp_plastic_inst" in t[0]], 0.07) for g in ("scharf_trim_bumper_f", "scharf_trim_bumper_r")}


def merged(*groups):
    out = {}
    for g in groups:
        for n, tris in g.items():
            out[n] = out.get(n, []) + tris
    return out


WHEELS = {"1986": (("Steel 195/65 R15 with 1986 Wheel Covers", "203B", {"F": 195, "R": 195}, {"F": 0, "R": 0}, 1.0), lambda k, shift: cover_wheel(k, shift)),
          "werk": (("Ungeist Alloy 7J x 15 in Anthracite, 215/60 R15", "273B Werk", {"F": 215, "R": 215}, {"F": 0.004, "R": 0.006}, 1.05), lambda k, shift: werk_wheel(k, shift))}


def werk_wheel(k, shift):
    """The house alloy with a dark centre and a bright edge."""
    return [(k.anthracite if m == k.silver and max(math.hypot(p[1], p[2]) for p, _, _ in t) < 18.0 and min(p[0] for p, _, _ in t) > shift + 2 else m, t) for m, t in editions.blade_wheel(k, shift)]


def cover_wheel(k, shift):
    """Steel wheel behind a smooth cover: a flat disc with sixteen slots near the rim, as the wind tunnel wants it."""
    out = lathe(k.silver, (0, 0, 0), (1, 0, 0), [*editions.BARREL[:8], (19.5, 7.6), (19.5, 8.7), (19.2, 9.0), (18.75, 8.8), (18.45, 8.3)], 80)
    slot = [(16.75, -5.2), (16.9, 0), (16.75, 5.2), (16.3, 6.0), (15.2, 6.4), (14.75, 5.8), (14.7, 0), (14.75, -5.8), (15.2, -6.4), (16.3, -6.0)]
    line = ((0, 9.3), (5.6, 9.3), (6.2, 9.0), (7.0, 8.75), (12, 8.95), (15, 8.95), (17.2, 8.7), (18.5, 8.3))
    out += editions.face(k.silver, k.black, 16, editions.wedge(16, 18.45), [editions.polar(slot, 0)], editions.between(line), 18.45, 1.6)
    out += lathe(k.black, (4.2, 0, 0), (1, 0, 0), [(17.6, 0), (0, 0)], 48) + editions.cap(k, k.black, 9.2, 2.9, "U")
    return [(m, [((p[0] + shift, *p[1:]), n, uv) for p, n, uv in t]) for m, t in out]


# ---------------------------------------------------------------- front

def projector(k, m, beam, radius):
    """An ellipsoid lamp: a thick lens in the middle of a matt bowl."""
    ahead = (0, 1, 0)
    bowl = [(3.9, -3.2)] + [(3.9 + (radius - 3.9) * i / 6, -3.2 + 3.2 * (i / 6) ** 1.7) for i in range(1, 7)]
    out = inside_out(lathe(k.satin, m, ahead, bowl, 48))
    out += lathe(k.chrome, m, ahead, [(radius + 0.35, 0.0), (radius + 0.30, 0.45), (radius + 0.05, 0.55), (radius - 0.25, 0.30), (radius - 0.25, -0.3)], 40)
    out += lathe(k.chrome, m, ahead, [(4.25, -3.3), (4.25, -1.9), (4.10, -1.65), (3.80, -1.65), (3.70, -1.9)], 48)
    dome = [(3.72 * math.cos(math.radians(a)), -1.95 + 2.05 * math.sin(math.radians(a))) for a in range(0, 91, 10)]
    out += lathe(k.lens, m, ahead, dome, 48)
    out += lathe(k.black, m, ahead, [(3.72, -2.0), (0, -2.0)], 32)
    return out


def standard_front(glow, looks, paint, shell=None):
    """The front of 1984 with ellipsoid dipped beams. shell: another finish for the grille's frame."""
    k = front.Looks(glow, looks, paint)
    k.satin = glow.plain("front_satin", diffuseColor=[0.30, 0.30, 0.31, 1], roughnessFactor=0.34, metallicFactor=0.9)
    k.lens = glow.add("front_lens", "chromefixture", {"lowbeam_filament": 1}, [1, 0.88, 0.62], diffuseColor=[0.34, 0.36, 0.40, 1], roughnessFactor=0.05, metallicFactor=0.85)
    k.projector = projector
    grille = front.standing(k)
    if shell:
        grille = [(shell if m == looks.chrome else m, t) for m, t in grille]
    return grille + front.lamps(k, front.cover(k), front.TWIN, (26.9, 47.45, front.DIVIDE), 8.3), k


# ---------------------------------------------------------------- on-board computer

SHOWS = 4                                                   # characters
MODES = (("time", "ZEIT"), ("temp", "TEMP"), ("used", "L/100"), ("speed", "KM/H"), ("range", "KM"))


def segment(i, s):
    return f"scharf_obc_{i}{s}"


def computer(glow, kit):
    """A box with an amber display and five keys in place of the clock. Every bar of every figure is a lamp of its own."""
    p, amber = dash.stack("vents"), [1.0, 0.42, 0.04]
    shape = lambda g: rounded(-3.15 - g, -3.10 - g, 3.15 + g, 3.10 + g, 0.45 + g, 4)
    print_ = next(m for m in glow.names() if "cluster_print" in m)
    face = next(m for m in glow.names() if "dash_gloss" in m)
    key = next(m for m in glow.names() if "dash_key" in m)
    deep = next(m for m in glow.names() if "dash_deep" in m)
    dark = dict(diffuseColor=[0.020, 0.017, 0.015, 1], roughnessFactor=0.35)
    top = 0.95
    out = p.boss(face, shape, [(0, 0), (0, top - 0.12), (0.10, top)]) + p.face(face, shape(-0.10), top)
    out += p.boss(key, lambda g: rounded(-2.85 - g, 0.55 - g, 2.85 + g, 2.45 + g, 0.12 + g, 3), [(-0.10, top), (0, top + 0.06), (0, top - 0.02)])
    out += p.face(deep, rounded(-2.85, 0.55, 2.85, 2.45, 0.12, 3), top + 0.01)
    high, n = 1.12, top + 0.03
    for i in range(SHOWS):
        u = -2.45 + 1.22 * i + (0.24 if i > 1 else 0)
        for s, ((x0, y0), (x1, y1)) in dash.SEGMENT.items():
            mat = glow.add(f"obc_{i}{s}", None, {segment(i, s): 1}, amber, **dark)
            out += p.pen(mat, [(u + a * high + 0.10 * b * high, 0.95 + b * high) for a, b in ((x0, y0), (x1, y1))], 0.125, n, caps=False)
    colon = glow.add("obc_colon", None, {"scharf_obc_colon": 1}, amber, **dark)
    for v in (1.27, 1.75):
        out += p.face(colon, rounded(0.045, v, 0.175, v + 0.13, 0.03, 2), n)
    point = glow.add("obc_point", None, {"scharf_obc_point": 1}, amber, **dark)
    out += p.face(point, rounded(1.28, 0.89, 1.41, 1.02, 0.03, 2), n)
    for i, (name, text) in enumerate(MODES):
        u, v = (-2.0 + 2.0 * i, -0.55) if i < 3 else (-1.0 + 2.0 * (i - 3), -1.95)
        lit = glow.add(f"obc_key_{name}", None, {f"scharf_obc_{name}": 1, "taillight_filament": 0.35}, amber, diffuseColor=[0.80, 0.80, 0.76, 1], roughnessFactor=0.6)
        out += dash.key(SimpleNamespace(key=key), p, u, v, 1.78, 1.05, top, top + 0.22) + p.text(lit, text, u, v, 0.36, 0.058, top + 0.235)
    out += p.text(print_, "BORDCOMPUTER", 0, 2.76, 0.24, 0.042, top + 0.012)
    frame = kit.Frame(kit.uid, "computer", kit.world(p.at(0, 0, top)), kit.world(p.n, True), kit.world(p.r, True))
    zero = {"x": 0, "y": 0, "z": 0}
    click = kit.triggers([["scharf_computer", *frame.nodes(), "sphere", 0.035, zero, zero, zero, zero]], [["scharf_computer", "action0", "scharf_computer"]])
    return out, "\t\t" + click.strip() + "\n" + kit.structure(frame.nodes(), {"weight": 0.1, "spring": 20000, "damp": 10, "deform": 4000, "strength": 9000}) + '\t\t"scharfComputer": {"fitted":true},\n'


def parts(kit, k):
    """[(slot, key, title, value, [(mesh, group)], jbeam text)], meshes"""
    uid, glow, looks = kit.uid, kit.glow, kit.looks
    mesh, table = {}, []

    def add(key, groups):
        rows = []
        for g, tris in groups.items():
            n = f"{key}_{g.replace('scharf_', '').lower()}"
            mesh[f"{uid}_{n}"] = tris
            rows.append((n, g))
        return rows
    kit.rubber = glow.plain("moulding", diffuseColor=[0.034, 0.034, 0.035, 1], roughnessFactor=0.60, normalMap="scharf_grain_n.dds", normalMapStrength=0.6)
    table.append(("scharf_kit", "1986", "1986 Body-Colour Bumpers and Side Mouldings", 640, add("mopf", merged(aprons(kit, k.paint), moulding(kit, kit.rubber, k.chrome))), ""))
    table.append(("scharf_kit_touring", "1986", "1986 Body-Colour Bumpers and Side Mouldings", 640, table[-1][4], ""))
    mesh[f"{uid}_front_1986"], kit.front = standard_front(glow, looks, k.paint)
    table.append(("scharf_front", "1986", "1986 Front with Ellipsoid Lamps", 420, [("front_1986", "CarBody")], ""))
    mesh[f"{uid}_computer"], text = computer(glow, kit)
    table.append(("scharf_computer", "standard", "On-Board Computer", 390, [("computer", "CarBody")], text))
    # Werk: black line, a rubber lip at the front and on the boot lid.
    ahead = lambda q: q[1] > 185
    chin = editions.skirt(k.vinyl, kit.sheets.sheets["scharf_trim_bumper_f"], 160, 11.0, (17.0, 163.0), [(-2.0, 11.6), (0.4, 11.2), (0.7, 10.4), (1.2, 6.0), (2.3, 1.6), (2.4, 0.9), (1.9, 0.6), (-1.5, 1.8), (-3.0, 6.0)], ahead, fade=6.0)
    table.append(("scharf_kit", "werk", "Werk Bumpers with Front Lip and Boot Lip", 1350, add("werk_kit", merged(
        aprons(kit, k.paint), moulding(kit, kit.rubber, k.black), {"scharf_trim_bumper_f": chin, "scharf_boot": editions.boot_lip(k.vinyl, kit.sheets, 2.8)})), ""))
    dark, _ = standard_front(glow, looks, k.paint, shell=k.black)
    mesh[f"{uid}_front_werk"] = dark
    table.append(("scharf_front", "werk", "Werk Front: Black Grille, Ellipsoid Lamps", 460, [("front_werk", "CarBody")], ""))
    lid = kit.skins["boot"]
    word = kit.sheets.text(kit.edge, "scharf_boot", "rear", "WERK", 49.5, 68.3, 3.0, 0.86, lift=0.18, gap=.36) + kit.sheets.text(k.chrome, "scharf_boot", "rear", "WERK", 49.5, 68.3, 3.0, 0.50, lift=0.3, gap=.36)
    table.append(("scharf_badge", "273w", "Badge: 273B Werk", 40, add("badge_273w", {
        "scharf_boot": black.badge(kit.badge, lid, "273B", -58, high=3.3, edge=kit.edge)[0] + word, "CarBody": dash.script(k.chrome, "273B") + bay.type_text(k.black, "SCHARF 273B", "G27R6 WERK")}), ""))
    for name in ("203B", "233B", "273B", "233TB", "273TB"):
        table.append(("scharf_badge", name.lower(), f"Badge: {name}", 20, add(f"badge_{name.lower()}", {
            "scharf_boot": black.badge(kit.badge, lid, name, -58, high=3.3, edge=kit.edge)[0], "CarBody": dash.script(k.chrome, name) + bay.type_text(k.black, f"SCHARF {name}", f"G{name[:2]}R6")}), ""))
    return table, mesh
