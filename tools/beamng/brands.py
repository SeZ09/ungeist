"""The sister cars that are no Ungeist: the Obyzouth Ornias for Japan and the nameless "Test 2".

Painted bumpers in one or two colours, mirrors on the wings, a Japanese front plate, badges and signs. What belongs to an
Ungeist only, the ornament on the bonnet and the eagle on the boot lid, becomes a part here so that these cars can go without.
Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import copy
import math
from types import SimpleNamespace

import bay
import black
import editions
import facelift
import faces
import letters
import mirrors
import panels
import solid
from faces import facing
from lighting import name
from safety import hits
from solid import lathe, loft, rounded
from strips import arrays
from vectors import unit

WING = (69.0, 136.0)                                        # foot of a mirror on the wing (x, y)
HEAD = 15.5                                                 # its middle above the sheet
SECOND = "scharf_second.dds"                                # says: the second colour of the paint menu


class Looks:
    def __init__(self, glow, paint, cars, sk):
        uid = glow.uid
        self.paint, self.chrome, self.black, self.vinyl, self.sk = paint, cars.chrome, cars.black, cars.vinyl, sk
        self.second = name(uid, "paint_second")
        mat = copy.deepcopy(glow.old[paint])
        mat["name"] = mat["mapTo"] = self.second
        mat["Stages"][0]["colorPaletteMap"] = SECOND
        glow.new[self.second] = mat
        cars.slate = sk.slate
        self.red = glow.plain("ornias_red", diffuseColor=[0.46, 0.012, 0.016, 1], roughnessFactor=0.35)
        self.ink = glow.plain("ornias_ink", diffuseColor=[0.016, 0.018, 0.020, 1], roughnessFactor=0.35)


def second_texture(red):
    """The palette map of the second colour, made from the export's for the first: one flat green block."""
    need = b"\x00\xf8\x00\x00\x00\x00\x00\x00"
    if red[84:88] != b"DXT1" or red[128:136] != need:
        raise SystemExit("patch failed: palette map")
    return red.replace(need, b"\xe0\x07\x00\x00\x00\x00\x00\x00")


# ---------------------------------------------------------------- mirrors on the wings

def sail(looks, s):
    """A plain black plate where the door mirror's arm was."""
    line = solid.curve(mirrors.SAIL + mirrors.SAIL[:1], 3)[:-1]
    c = [sum(k) / len(line) for k in zip(*line)]
    at = lambda k, lift: [(s * (mirrors.SKIN(c[1] + (z - c[1]) * k) + lift), c[0] + (y - c[0]) * k, c[1] + (z - c[1]) * k) for y, z in line]
    return facing(loft(looks.vinyl, [at(1.0, -0.2), at(1.0, 0.16), at(0.965, 0.32), at(0.90, 0.36)]) + solid.disc(looks.vinyl, at(0.90, 0.36)), (s, 0, 0)) + mirrors.inner_sail(looks.vinyl, s)


def wings(kit, k):
    """The bonnet reaches over the tops of the wings on this car, so they stand on its edge and open with it.
    {side: (glass, housing, centre, normal)} of the two mirrors, in the body mesh's coordinates; centre and normal in the vehicle's."""
    skin, out = arrays(kit.sheets.sheets["scharf_bonnet"]), {}
    for side, s in (("L", -1), ("R", 1)):
        x, y = s * WING[0], WING[1]
        z = 40 + hits(skin, (x, y, 40), (0, 0, 1))
        if not 60 < z < 80:
            raise SystemExit(f"patch failed: wing {side} at {z:.1f}")
        at = (x, y, z + HEAD)
        centre = kit.world(at)
        normal = mirrors.facing(centre, mirrors.view(side))
        p = mirrors.plane(at, (-normal[0], -normal[1], normal[2]))
        wide, high = 8.3, 4.7
        shell = mirrors.shell(k.vinyl, k.paint, p, wide, high, 0)
        # One slim leg, bent forwards at the foot, on a rubber pad.
        foot, knee, neck = (x, y + 4.6, z + 0.1), (x, y + 4.9, z + 4.0), p.at(0, -high * 0.62, -4.4)
        path = solid.curve([foot, (x, y + 4.9, z + 1.9), knee, tuple((a + b) / 2 for a, b in zip(knee, neck)), neck], 5)
        rings = []
        for i, q in enumerate(path):
            t = i / (len(path) - 1)
            wx, wy = 1.35 - 0.35 * t, 2.3 - 1.0 * t
            rings.append([(q[0] + wx * math.cos(a), q[1] + wy * math.sin(a), q[2] + (0.30 * wy * math.sin(a) * t)) for a in (2 * math.pi * j / 24 for j in range(24))])
        leg = solid.outward(loft(k.vinyl, rings) + solid.disc(k.vinyl, rings[0][::-1]) + solid.disc(k.vinyl, rings[-1]))
        base = []
        for grow, up in ((0.9, -0.6), (0.9, 0.30), (0.7, 0.55), (0.1, 0.62)):
            base.append([(x + (1.5 + grow) * math.cos(a), y + 4.6 + (2.9 + grow) * math.sin(a), 40 + hits(skin, (x + (1.5 + grow) * math.cos(a), y + 4.6 + (2.9 + grow) * math.sin(a), 40), (0, 0, 1)) + up)
                         for a in (2 * math.pi * j / 28 for j in range(28))])
        pad = solid.outward(loft(k.vinyl, base))
        edge = rounded(-wide + 0.5, -high + 0.5, wide - 0.5, high - 0.5, 2.0, 10)
        out[side] = mirrors.pane(edge, mirrors.Panel(p.at(0, 0, 0.10), p.r, p.u)), shell + leg + pad, centre, normal
    return out


# ---------------------------------------------------------------- the parts

WORDS = {"ornias_l": ("200L", "G20R6"), "ornias_s": ("200STX", "G20R6")}


def boot_sign(kit, draw):
    """Something that lies on the boot lid's rear where the eagle sat. draw(place): (u, z, height) to a point."""
    flat = [[p for p, _, _ in t] for _, t in kit.skins["boot"] if sum(p[1] for p, _, _ in t) / 3 < -228]

    def place(u, z, n=0.0):
        best = None
        for a, b, c in flat:
            d = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
            if abs(d) < 1e-9:
                continue
            i = ((u - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / d
            j = ((b[0] - a[0]) * (z - a[2]) - (u - a[0]) * (b[2] - a[2])) / d
            if i >= -1e-6 and j >= -1e-6 and i + j <= 1 + 1e-6:
                y = a[1] + i * (b[1] - a[1]) + j * (c[1] - a[1])
                best = y if best is None else min(best, y)
        if best is None:
            raise SystemExit(f"patch failed: no boot lid at {u:.1f}, {z:.1f}")
        return u, best - n, z
    return draw(place)


def badges(kit, k):
    """{key: {group: triangles}}"""
    lid, out, sheets = kit.skins["boot"], {}, kit.sheets
    word = lambda mat, text, x, high, style, middle=False, foot=66.9: black.badge(mat, lid, text, x, foot, high, kit.edge if mat == k.chrome else None, style, middle)[0]
    boot = {"ornias_l": word(k.chrome, "OBYZOUTH", -58.0, 2.6, "square") + word(k.chrome, "Ornias", 50.0, 3.6, "serif", True),
            "ornias_s": word(k.ink, "ORNIAS", -58.0, 2.9, "slant") + word(k.red, "200STX", 50.5, 2.7, "slant", True)}
    for key, tris in boot.items():
        text, engine = WORDS[key]
        side = []
        for view, s in (("left", -1), ("right", 1)):
            side += letters.foil(sheets, k.ink, "CarBody", view, text, s * 101, 49.4, 2.7, "slant", 0.16)
        out[key] = {"scharf_boot": tris, "CarBody": side + bay.type_text(k.black, f"ORNIAS {text}", engine)}
    out["test2"] = {"CarBody": bay.type_text(k.black, "2000", "G20R6")}
    return out


def parts(kit, k, ornament, stand, side_mirrors, corners, mirror_rows):
    """[(slot, key, title, value, [(mesh, group)], jbeam text)], meshes"""
    uid, table, mesh = kit.uid, [], {}

    def add(key, groups):
        rows = []
        for g, tris in groups.items():
            if tris:
                n = f"{key}_{g.replace('scharf_', '').lower()}"
                mesh[f"{uid}_{n}"] = tris
                rows.append((n, g))
        return rows
    # Bumpers and the lower body.
    cream = facelift.bumpers(kit, k.paint, k.second) | facelift.lower(kit, k.second)
    table.append(("scharf_kit", "two_tone", "Ornias: Two-Tone Paint (Second Colour Below)", 380, add("two_tone", cream | facelift.moulding(kit, k.second)), ""))
    table.append(("scharf_kit", "test2", "Test 2: Body-Colour Bumpers with Chrome Band", 420, add("test2_kit", facelift.bumpers(kit, k.paint, k.paint, None, (33.2, 34.7), k.chrome)), ""))
    # The signs: an Ungeist's eagles, or something else, or nothing.
    table.append(("scharf_emblem", "eagle", "Eagle on Bonnet and Boot", 0, [("sign_bonnet", "scharf_bonnet"), ("sign_boot", "scharf_boot"), (stand,)], ""))
    mesh[f"{uid}_sign_bonnet"], mesh[f"{uid}_sign_boot"] = ornament["bonnet"], ornament["boot"]
    table.append(("scharf_emblem", "boot", "Eagle on the Boot only", 0, [("sign_boot", "scharf_boot")], ""))
    way = unit((0, -1, 0.1))
    ring = boot_sign(kit, lambda place: faces.ring(k.chrome, place, 0, 69.6, 2.9, way, 0.1))
    shield = boot_sign(kit, lambda place: faces.crest(k.sk, place, 0, 69.6, 0.80, way, 0.2))
    table.append(("scharf_emblem", "ring", "Ornias Ring on the Boot", 0, add("sign_ring", {"scharf_boot": ring}), ""))
    table.append(("scharf_emblem", "shield", "Blue Shield on the Boot", 0, add("sign_shield", {"scharf_boot": shield}), ""))
    table.append(("scharf_emblem", "none", "None", 0, [], ""))
    for key, groups in badges(kit, k).items():
        title = {"ornias_l": "Obyzouth Ornias 200L", "ornias_s": "Obyzouth Ornias 200STX", "test2": "No Name (Test 2)"}[key]
        table.append(("scharf_badge", key, f"Badge: {title}", 20, add(f"badge_{key}", groups), ""))
    # Mirrors.
    rows = [(f"{uid}_mirror_{s}", corners[s], *side_mirrors[s][2:], icon) for s, icon in (("L", "mirrorLeftDefault"), ("R", "mirrorRightDefault"))]
    table.append(("scharf_mirrors", "doors", "Mirrors on the Doors", 0, [(f"mirror_{w}{s}", f"{uid}_EFixtureType::{mirrors.FIXTURE[s]}") for s in "LR" for w in ("", "frame_")], mirror_rows(rows)))
    rows, some = [], []
    for side, (glass, house, centre, normal) in wings(kit, k).items():
        mesh[f"{uid}_wing_glass_{side}"], mesh[f"{uid}_wing_mirror_{side}"] = glass, house
        mesh[f"{uid}_sail_{side}"] = sail(k, -1 if side == "L" else 1)
        some += [(f"wing_glass_{side}", "scharf_bonnet"), (f"wing_mirror_{side}", "scharf_bonnet"), (f"sail_{side}", f"scharf_door_f{side.lower()}")]
        rows.append((f"{uid}_wing_glass_{side}", kit.holders(centre), centre, normal, {"L": "mirrorLeftDefault", "R": "mirrorRightDefault"}[side]))
    table.append(("scharf_mirrors", "wings", "Mirrors on the Wings (Japan)", 0, some, mirror_rows(rows)))
    # The plate in front.
    y = 230.3
    plate = faces.japanese(k.sk, faces.flat_front(y), 29.6, (0, 1, 0))
    edge = rounded(-18.0, 20.9, 18.0, 38.3, 1.2, 5)
    holder = facing(loft(k.black, [[(a * g, b, 29.6 + (c - 29.6) * g) for a, c in edge] for g, b in ((1.0, y - 5.5), (1.0, y - 0.55), (0.985, y - 0.35))]), lambda p: (p[0], 0, p[2] - 29.6))
    holder += facing([(k.black, [((a * 0.985, y - 0.35, 29.6 + (c - 29.6) * 0.985), (0, 1, 0), (0, 0)) for a, c in t]) for t in solid.sheet(edge)], (0, 1, 0))
    table.append(("scharf_plate_front", "japan", "Japanese Front Plate", 0, add("plate_japan", {"scharf_trim_bumper_f": plate + holder}), ""))
    return table, mesh


# ---------------------------------------------------------------- road wheels

def capped(k, x, r, kind):
    """A hub cap with the maker's sign."""
    out = solid.lathe(k.chrome, (x, 0, 0), (1, 0, 0), [(r + 0.35, -0.6), (r + 0.35, 0.25), (r + 0.1, 0.45), (r - 0.1, 0.35)], 48) + solid.lathe(k.black, (x, 0, 0), (1, 0, 0), [(r - 0.1, 0.35), (r - 0.3, 0.45), None, (r - 0.3, 0.45), (0, 0.45)], 48)
    place = lambda u, z, h: (x + 0.47 + h, u, z)
    if kind == "ring":
        return out + faces.ring(k.chrome, place, 0, 0, 0.72 * r, (1, 0, 0), 0.0)
    return out + faces.crest(SimpleNamespace(chrome=k.chrome, slate=k.slate), place, 0, 0.04 * r, 0.16 * r, (1, 0, 0), 0.0)


def moved(tris, shift):
    return [(m, [((p[0] + shift, *p[1:]), n, uv) for p, n, uv in t]) for m, t in tris]


def sector(count, r0, r1):
    """Outline of one of `count` equal pieces of a ring."""
    half, n = 180 / count, max(3, 120 // count)
    arc = lambda r, way: [(r, way * (-half + 2 * half * i / n)) for i in range(n + 1)]
    return editions.polar(arc(r1, 1) + arc(r0, -1), 0)


def hub(mat, line, r):
    """The smooth middle of a wheel, out to radius r."""
    steps = 14
    return solid.lathe(mat, (0, 0, 0), (1, 0, 0), [(r * (steps - i) / steps, editions.between(line)(r * (steps - i) / steps)) for i in range(steps + 1)], 64)


def cover(k, shift):
    """Ornias 200L: a full cover with thirty thin fins on a steel wheel."""
    out = solid.lathe(k.silver, (0, 0, 0), (1, 0, 0), [*editions.BARREL[:8], (19.5, 7.6), (19.5, 8.7), (19.2, 9.0), (18.75, 8.8), (18.45, 8.3)], 80)
    slot = [(16.5, -2.9), (16.6, 0), (16.5, 2.9), (15.9, 3.5), (9.3, 3.2), (8.8, 0), (9.3, -3.2), (15.9, -3.5)]
    line = ((0, 8.9), (4.6, 8.85), (6.5, 8.6), (9, 8.5), (13, 8.8), (16.4, 8.9), (17.6, 8.6), (18.5, 8.3))
    out += hub(k.silver, line, 8.2) + editions.face(k.silver, k.shadow, 30, sector(30, 8.2, 18.45), [editions.polar(slot, 0)], editions.between(line), 18.45, 1.2)
    out += solid.lathe(k.shadow, (7.0, 0, 0), (1, 0, 0), [(17.6, 0), (0, 0)], 48)
    return moved(out + capped(k, 8.9, 4.4, "ring"), shift)


def eight(k, shift):
    """Ornias 200STX: eight straight spokes in a dark casting, as every second coupé in Japan wore them."""
    lip = [(19.5, 7.6), (19.5, 9.2), (19.2, 9.6), (18.85, 9.4), (18.5, 8.2), (18.0, 6.9), (17.6, 5.9), (17.3, 5.5)]
    out = solid.lathe(k.silver, (0, 0, 0), (1, 0, 0), editions.BARREL[:7], 80) + solid.lathe(k.chrome, (0, 0, 0), (1, 0, 0), lip, 96)
    hole = [(16.3, -13.0), (16.45, -6.5), (16.45, 0), (16.45, 6.5), (16.3, 13.0), (15.7, 14.3), (8.0, 9.0), (7.0, 4.0), (6.9, 0), (7.0, -4.0), (8.0, -9.0), (15.7, -14.3)]
    line = ((0, 5.4), (5.4, 5.4), (7, 5.9), (11, 6.2), (15, 6.0), (17.4, 5.5))
    out += editions.face(k.graphite, k.graphite, 8, editions.wedge(8, 17.3), [editions.polar(hole, 0)], editions.between(line), 17.3, 3.4)
    return moved(out + editions.bolts(k.steel, 5.3, 4, 5.3, 0.85) + capped(k, 5.5, 3.1, "ring"), shift)


def turned(k, shift):
    """Test 2: a silver dish with sixteen oval openings near the rim and a polished edge."""
    lip = [(19.5, 7.6), (19.5, 8.9), (19.2, 9.3), (18.85, 9.1), (18.5, 8.2), (18.0, 7.5), (17.3, 7.3)]
    out = solid.lathe(k.silver, (0, 0, 0), (1, 0, 0), editions.BARREL[:7], 80) + solid.lathe(k.chrome, (0, 0, 0), (1, 0, 0), lip, 96)
    hole = [(14.1 + 2.0 * math.cos(a), math.degrees(1.15 * math.sin(a) / 14.1)) for a in (2 * math.pi * i / 20 for i in range(20))]
    line = ((0, 5.0), (3, 5.05), (6, 5.5), (9, 6.4), (11.4, 7.15), (13.5, 7.6), (15.5, 7.7), (17.4, 7.3))
    out += hub(k.silver, line, 11.4) + editions.face(k.silver, k.shadow, 16, sector(16, 11.4, 17.3), [editions.polar(hole, 0)], editions.between(line), 17.3, 2.4)
    return moved(out + editions.bolts(k.steel, 5.2, 5, 5.3, 0.85) + capped(k, 5.3, 3.3, "shield"), shift)


WHEELS = {"ornias_l": (("Ornias 200L: Steel 195/65 R15 with Finned Covers", "Obyzouth", {"F": 195, "R": 195}, {"F": 0, "R": 0}, 1.0), cover),
          "ornias_s": (("Ornias 200STX: Eight-Spoke 6.5J x 15, 205/60 R15", "Obyzouth", {"F": 205, "R": 205}, {"F": 0.004, "R": 0.006}, 1.04), eight),
          "test2": (("Test 2: Alloy 6.5J x 15 with Oval Openings, 205/60 R15", "Without a Name", {"F": 205, "R": 205}, {"F": 0, "R": 0}, 1.02), turned)}
