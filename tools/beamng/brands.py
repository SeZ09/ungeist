"""The sister cars that are no Ungeist: the Obyzouth Ornias for Japan and the nameless "Test 2".

Painted bumpers in one or two colours, mirrors on the wings, a Japanese front plate, badges and signs. What belongs to an
Ungeist only, the ornament on the bonnet and the eagle on the boot lid, becomes a part here so that these cars can go without.
Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import copy
import math

import bay
import black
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
    return facing(loft(looks.vinyl, [at(1.0, -0.2), at(1.0, 0.16), at(0.965, 0.32), at(0.90, 0.36)]) + solid.disc(looks.vinyl, at(0.90, 0.36)), (s, 0, 0))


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
