"""A 200B for gravel: roll cage, bucket seats with harnesses, four driving lamps, sump guard, foils; and a car for the winter.

Coordinates are the body mesh's (centimetres, x right, y forward, z up). Everything is an optional part.
"""
import math

import cluster
import clusters
import dash
import finish
import panels
import seats
import solid
from dash import Panel
from solid import case, disc, hose, lathe, loft, mix, rounded
from vectors import cross, dot, unit

TUBE = 1.9
LAMP_AT, LAMP_R = ((13.2, 231.0, 47.6), (35.2, 228.6, 47.6)), 8.9
SEAT = 34.6                                                 # middle of a bucket
# Along the seat from the front edge over the hip to the head: (y, z), half width inside, height of the wings, padding
SHELL = [((37.0, 38.6), 21.5, 5.0, 2.6), ((30, 37.6), 21.6, 7.0, 3.0), ((18, 34.8), 21.2, 8.6, 3.0), ((5, 32.0), 20.6, 9.6, 3.0), ((-6, 31.0), 20.0, 12.0, 3.0),
         ((-13.0, 33.6), 19.6, 14.5, 3.0), ((-17.0, 40.0), 19.6, 14.0, 3.0), ((-20.0, 50.0), 20.2, 11.5, 3.0), ((-23.0, 62.0), 21.6, 9.5, 3.0), ((-26.0, 74.0), 22.2, 7.5, 3.0),
         ((-28.4, 81.0), 19.0, 5.5, 3.0), ((-30.0, 86.0), 14.4, 4.5, 3.2), ((-31.6, 93.0), 12.6, 4.6, 3.6), ((-32.8, 99.0), 11.4, 3.6, 3.2), ((-33.2, 101.5), 9.6, 2.0, 2.4)]
# What the cage and the guard do to the structure: corners, and which of them hold each other.
JOINTS = [(-61, -41, 25), (61, -41, 25), (-52, -42, 110), (52, -42, 110), (-65, 60, 25), (65, 60, 25), (-54, 24, 107), (54, 24, 107), (-49, -110, 62), (49, -110, 62)]
TIES = [(0, 1), (0, 2), (1, 3), (2, 3), (0, 3), (1, 2), (4, 6), (5, 7), (6, 7), (2, 6), (3, 7), (0, 4), (1, 5), (2, 8), (3, 9), (0, 8), (1, 9)]
CORNERS = [(-34, 206, 2.4), (34, 206, 2.4), (-37, 160, -0.6), (37, 160, -0.6), (-30, 114, 0.8), (30, 114, 0.8)]


class Looks:
    def __init__(self, glow, looks, extra, white):
        plain = glow.plain
        self.black, self.chrome, self.rubber, self.satin, self.zinc, self.belt = extra.black, looks.chrome, looks.vinyl, looks.satin, looks.zinc, looks.belt
        self.white = white
        plain("rally_wheel", diffuseColor=[0.60, 0.545, 0.455, 1], roughnessFactor=0.62)
        self.tube = plain("cage", diffuseColor=[0.66, 0.66, 0.65, 1], roughnessFactor=0.35)
        self.foam = plain("cage_foam", diffuseColor=[0.030, 0.030, 0.031, 1], roughnessFactor=0.95)
        self.shell = plain("bucket_shell", diffuseColor=[0.016, 0.016, 0.017, 1], roughnessFactor=0.22)
        self.cloth = plain("bucket_cloth", diffuseMap="scharf_velour_d.dds", normalMap="scharf_velour_n.dds", diffuseColor=[0.060, 0.062, 0.070, 1], roughnessFactor=0.95)
        self.harness = plain("harness", diffuseMap="scharf_belt_d.dds", normalMap="scharf_belt_n.dds", diffuseColor=[0.62, 0.030, 0.020, 1], roughnessFactor=0.75)
        self.plate = plain("guard", diffuseColor=[0.50, 0.50, 0.51, 1], roughnessFactor=0.42, metallicFactor=1)
        self.red = plain("extinguisher", diffuseColor=[0.55, 0.012, 0.010, 1], roughnessFactor=0.25)
        self.stripe = [plain("foil_black", diffuseColor=[0.014, 0.014, 0.015, 1], roughnessFactor=0.32), plain("foil_silver", diffuseColor=[0.42, 0.43, 0.45, 1], roughnessFactor=0.30, metallicFactor=0.7),
                       plain("foil_eagle", diffuseColor=[0.020, 0.075, 0.33, 1], roughnessFactor=0.28)]    # Adlerblau
        self.ink = self.stripe[0]
        self.ski = [plain("ski_red", diffuseColor=[0.62, 0.02, 0.03, 1], roughnessFactor=0.22), plain("ski_blue", diffuseColor=[0.03, 0.10, 0.42, 1], roughnessFactor=0.22)]
        self.glass = glow.add("rally_glass", "fixtureglass_headlight_002", {"highbeam_filament": 1}, [1, 0.80, 0.50], opacityFactor=0.5, diffuseColor=[0.85, 0.87, 0.88, 0.5],
                              normalMap="scharf_flutes_n.dds", normalMapStrength=1)
        self.mirror = glow.add("rally_mirror", "chromefixture", {"highbeam_filament": 1}, [1, 0.80, 0.50], diffuseColor=[0.9, 0.9, 0.9, 1], roughnessFactor=0.06, metallicFactor=1)
        self.bare = plain("rally_bare", diffuseColor=[0.42, 0.42, 0.43, 1], roughnessFactor=0.46, metallicFactor=1)
        self.face = plain("stopwatch", diffuseColor=[0.80, 0.79, 0.74, 1], roughnessFactor=0.45)
        self.shift = [glow.add(f"shift_lamp_{i}", None, {f"scharf_shift_{i}": 1}, lit, scale=2.2, diffuseColor=[*off, 1], roughnessFactor=0.18)
                      for i, (lit, off) in enumerate((([0.05, 1, 0.16], (0.010, 0.070, 0.022)),) * 2 + (([1, 0.50, 0.02], (0.13, 0.060, 0.006)),) * 2 + (([1, 0.03, 0.01], (0.13, 0.008, 0.006)),), 1)]
        self.repeat = {self.cloth: 18, self.harness: 12}


def mirrored(tris):
    return [(m, [((-p[0], *p[1:]), (-n[0], *n[1:]), uv) for p, n, uv in reversed(t)]) for m, t in tris]


def cage(k):
    """Main hoop behind the front seats, front legs along the pillars, stays to the rear arches, diagonal and door bars."""
    hoop = [(-61.5, -41, 21), (-61.5, -41, 62), (-60.6, -41, 86), (-56.0, -41.5, 103), (-48.5, -42, 112.2), (-38, -42, 115.4), (0, -42, 116.4), (38, -42, 115.4), (48.5, -42, 112.2),
            (56.0, -41.5, 103), (60.6, -41, 86), (61.5, -41, 62), (61.5, -41, 21)]
    out = hose(k.tube, hoop, TUBE, 18, 6)
    out += hose(k.tube, [(-59.5, -41, 34), (0, -41.6, 76), (44, -42, 111.8)], TUBE, 16, 4) + hose(k.tube, [(-60.5, -41, 67), (0, -41, 67), (60.5, -41, 67)], TUBE, 16, 2)
    out += hose(k.foam, [(-61.3, -41, 72), (-60.5, -41, 86), (-56.0, -41.5, 103), (-49.5, -41.9, 111.4)], TUBE + 1.3, 14, 5)
    for s in (-1, 1):
        leg = [(s * 65.0, 60, 21), (s * 65.0, 59, 44), (s * 64.0, 56, 72), (s * 58.6, 37, 95), (s * 52.6, 20, 109.4), (s * 48.6, 4, 114.6), (s * 46.8, -20, 115.0), (s * 45.6, -41, 113.6)]
        out += hose(k.tube, leg if s > 0 else leg, TUBE, 16, 6)
        out += hose(k.foam, [leg[3], leg[4], leg[5]], TUBE + 1.2, 14, 4)
        out += hose(k.tube, [(s * 44.5, -43, 113.0), (s * 47.0, -78, 86), (s * 49.0, -110, 61.5)], TUBE, 16, 4)
        out += hose(k.tube, [(s * 65.2, 58.6, 47), (s * 65.2, 10, 40), (s * 61.8, -40, 33)], TUBE, 16, 4) + hose(k.tube, [(s * 65.2, 59.4, 27), (s * 65.4, 10, 34), (s * 61.6, -40, 56)], TUBE, 16, 4)
        for x, y, z in ((61.5, -41, 21.4), (65.0, 60, 21.4), (49.0, -111, 60.6)):          # feet
            out += case(k.tube, (s * x - 5, y - 5, z - 1.0), (s * x + 5, y + 5, z), 0.8, 0.25)
            out += [t for a in (-3.4, 3.4) for b in (-3.4, 3.4) for t in lathe(k.zinc, (s * x + a, y + b, z), (0, 0, 1), [(0.75, 0), (0.75, 0.55), (0, 0.55)], 6)]
    for y, z, x in ((19.5, 109.8, 52.0),):                   # above the windscreen
        out += hose(k.tube, [(-x, y, z), (-20, y + 1.5, 112.8), (20, y + 1.5, 112.8), (x, y, z)], TUBE, 16, 4)
    return out


def bucket(k):
    """A moulded shell with wings, upholstered inside. The middle is at x = 0."""
    spine = seats.Spine(SHELL, True)
    count, out, inner, outer = 46, [], [], []
    across = [-1 + 2 * i / 24 for i in range(25)]
    for i in range(count + 1):
        c, n, (wide, wing, pad), _ = spine(spine.length * i / count)
        f = lambda u: wing * abs(u) ** 3.4
        side = lambda u: wide * math.copysign(1 - (1 - abs(u)) ** 1.25, u)
        inner.append([(side(u), c[0] + n[0] * f(u), c[1] + n[1] * f(u)) for u in across])
        back = pad + 1.0
        outer.append([(side(u) * (1 + 1.4 / wide), c[0] + n[0] * (f(u) * 0.985 - back * (1 - abs(u) ** 6) - 0.2), c[1] + n[1] * (f(u) * 0.985 - back * (1 - abs(u) ** 6) - 0.2)) for u in across])

    def skin(mat, rows, out_):
        got = loft(mat, rows, closed=False)
        m, t = got[len(got) // 2]
        i = len(rows) // 2
        want = tuple(a - b for a, b in zip(inner[i][12], outer[i][12]))
        n = cross(solid.sub(t[1][0], t[0][0]), solid.sub(t[2][0], t[0][0]))
        return got if dot(n, want) * out_ > 0 else loft(mat, [r[::-1] for r in rows], closed=False)
    out += skin(k.cloth, inner, 1) + skin(k.shell, outer, -1)
    lip = lambda j: [mix(a[j], b[j], 0.5) for a, b in zip(inner, outer)]
    rim = lip(0) + lip(-1)[::-1]
    rim = lip(0) + [mix(a, b, 0.5) for a, b in zip(inner[-1], outer[-1])][1:-1] + lip(-1)[::-1] + [mix(a, b, 0.5) for a, b in zip(inner[0], outer[0])][1:-1][::-1]
    out += hose(k.rubber, rim + rim[:1], 0.95, 8, 1)
    at = lambda z: seats.height_to_s(spine, z)
    for s in (-1, 1):                                       # slots for the shoulder belts
        c, n, *_ = spine(at(78.5))
        p = Panel((s * 8.0, c[0] + n[0] * 0.35, c[1] + n[1] * 0.35), (1, 0, 0), (0, -n[1], n[0]) if n[0] > 0 else (0, n[1], -n[0]))
        ring = rounded(-3.4, -1.3, 3.4, 1.3, 1.1, 4)
        q = Panel(p.o, p.r, p.u)
        out += loft(k.rubber, [q.ring([(u * 1.18, v * 1.3) for u, v in ring], 0.0), q.ring(ring, 0.25)]) + q.face(k.foam, ring, 0.1)
    # Harness: over the shoulders, round the hips, one buckle.
    lap = spine(at(39.0))
    c, n = lap[0], lap[1]
    buckle = (0, c[0] + n[0] * 5.0, c[1] + n[1] * 5.0)

    def strap(points, wide, normals):
        path = solid.curve(points, 6)
        rings = []
        for i, q in enumerate(path):
            d = unit(solid.sub(path[min(i + 1, len(path) - 1)], path[max(0, i - 1)]))
            m = normals[0] if len(normals) == 1 else unit(mix(normals[0], normals[1], i / (len(path) - 1)))
            w = unit(cross(d, m))
            h = unit(cross(w, d))
            rings.append([tuple(a + b * e + g * f_ for a, b, g in zip(q, w, h)) for e, f_ in ((-wide / 2, 0), (wide / 2, 0), (wide / 2, 0.22), (-wide / 2, 0.22))])
        got = loft(k.harness, rings, smooth=False)
        t = got[4][1]
        mid = tuple(sum(v) / 4 for v in zip(*rings[0]))
        first = cross(solid.sub(t[1][0], t[0][0]), solid.sub(t[2][0], t[0][0]))
        return got if dot(first, solid.sub(t[0][0], mid)) > 0 else loft(k.harness, [r[::-1] for r in rings], smooth=False)
    for s in (-1, 1):
        line = []
        for z, off, x in ((79.0, 0.8, 8.0), (72, 1.2, 8.0), (62, 1.6, 7.4), (52, 2.6, 5.6), (44, 4.2, 3.0)):
            c, n, *_ = spine(at(z))
            line.append((s * x, c[0] + n[0] * off, c[1] + n[1] * off))
        out += strap(line, 5.0, [(0, 0.93, 0.36)])
        out += strap([(s * 8.0, -29.5, 79.5), (s * 8.6, -35, 74.5), (s * 9.0, -40.2, 69.2)], 5.0, [(0, 0.6, 0.8)])
        out += strap([(s * 19.0, -7.0, 36.5), (s * 14.5, -7.8, 38.5), (s * 8.0, buckle[1] - 0.6, buckle[2]), (s * 3.0, *buckle[1:])], 5.0, [(0, 0.72, 0.69)])
        out += case(k.zinc, (min(s * 5.8, s * 1.0) - 0 + s * 0.4, buckle[1] - 1.1, buckle[2] + 4.6), (max(s * 5.8, s * 1.0) + s * 0.4, buckle[1] - 0.7, buckle[2] + 7.0), 0.4, 0.1)
    out += lathe(k.zinc, solid.sub(buckle, (0, 0.6 * lap[1][0], 0.6 * lap[1][1])), (0, *lap[1]), [(3.1, 0), (3.1, 0.9), (2.7, 1.3), None, (2.7, 1.3), (1.0, 1.5), (0, 1.5)], 28)
    out += lathe(k.red, buckle, (0, *lap[1]), [(1.5, 0.8), (1.5, 1.3), (1.2, 1.5), (0, 1.5)], 20)
    for s in (-1, 1):                                       # side plates down to the rails
        for y in (-6, 22):
            out += case(k.zinc, (s * 18.6 - 0.3, y - 4, 22.5), (s * 18.6 + 0.3, y + 4, 31.5 + (y > 0) * 3), 0.3, 0.1)
        out += case(k.satin, (s * 18.6 - 1.6, -18, 21.4), (s * 18.6 + 1.6, 34, 23.2), 0.8, 0.3)
    return out


def cabin(k):
    """Two buckets, an aluminium wall in place of the rear seat, fire extinguisher."""
    one, out = bucket(k), []
    for s in (-1, 1):
        out += [(m, [((p[0] + s * SEAT, *p[1:]), n, uv) for p, n, uv in t]) for m, t in one]
    line, half = [(-86, 21.5), (-93.0, 30), (-104.0, 58.0), (-110.5, 74.6)], [58.5, 58.0, 57.0, 59.5]
    rows = [[(-w, y, z), (0, y, z), (w, y, z)] for (y, z), w in zip(line, half)]
    for a, b in zip(rows, rows[1:]):
        for i in (0, 1):
            out += panels.face(k.plate, a[i], a[i + 1], b[i + 1], b[i]) + panels.face(k.plate, a[i + 1], a[i], b[i], b[i + 1])
    p = Panel((0, -98.5 + 0.35, 44.0), (-1, 0, 0), unit((0, -11.0, 28.0)))
    for x in range(-50, 51, 20):                            # rivets and pressed ribs
        for v in (-13.6, 13.6):
            out += lathe(k.zinc, p.at(x, v), p.n, [(0.8, 0), (0.6, 0.35), (0, 0.45)], 10)
    for x in (-38, 0, 38):
        ring = lambda g, n: p.ring(rounded(x - 13 - g, -9 - g, x + 13 + g, 9 + g, 4 + g, 5), n)
        out += loft(k.plate, [ring(0.9, 0), ring(0.4, 0.45), ring(-0.5, 0.45), ring(-1.0, 0.1)])
    x, y, z = 44, -66, 28.2                                 # extinguisher, lying across behind the passenger
    out += lathe(k.red, (x - 17, y, z), (1, 0, 0), [(0, -0.4), (3.6, 0.2), (5.4, 2.0), (5.8, 4.0), (5.8, 28.0), (5.4, 30.4), (3.4, 32.6), (1.6, 33.6)], 30)
    out += lathe(k.satin, (x - 17, y, z), (1, 0, 0), [(1.6, 33.4), (1.6, 36.0), (2.2, 36.2), (2.2, 38.0), (0, 38.2)], 18) + hose(k.satin, [(x + 20, y, z + 1.5), (x + 18, y - 4, z + 6.4), (x + 6, y - 6.2, z + 3.6), (x - 6, y - 6.2, z + 1)], 0.8, 10, 5)
    for u in (-9, 6):
        out += lathe(k.zinc, (x + u, y, z), (1, 0, 0), [(5.85, 0), (6.05, 0.1), (6.05, 1.9), (5.85, 2.0)], 30) + case(k.zinc, (x + u, y - 5, 21.6), (x + u + 2, y + 5, 24.4), 0.3, 0.2)
    return out


def lamps(k):
    """Four round driving lamps on a bar above the bumper."""
    out = hose(k.black, [(-44, 224.0, 37.4), (-22, 226.0, 37.4), (0, 226.6, 37.4), (22, 226.0, 37.4), (44, 224.0, 37.4)], 1.3, 12, 4)
    for x in (-30, 0, 30):
        out += case(k.black, (x - 1.5, 217, 36.4), (x + 1.5, 226.6, 38.2), 0.4, 0.2)
    for c in LAMP_AT:
        for s in (-1, 1):
            at, ahead = (s * c[0], c[1], c[2]), (0, 1, 0)
            out += lathe(k.black, at, ahead, [(0, -8.4), (3.0, -8.2), (6.0, -6.4), (8.2, -3.0), (LAMP_R, -0.8), (LAMP_R, 0.2)], 40)
            out += lathe(k.chrome, at, ahead, [(LAMP_R - 0.1, -0.7), (LAMP_R + 0.45, -0.4), (LAMP_R + 0.45, 0.5), (LAMP_R - 0.1, 1.0), (LAMP_R - 0.7, 0.9)], 40)
            bowl = lathe(k.mirror, at, ahead, [(0, -6.6), (2.6, -6.2), (5.2, -4.4), (7.2, -1.8), (8.4, 0.6)], 40)
            out += [(m, [(q, tuple(-i for i in n), uv) for q, n, uv in reversed(t)]) for m, t in bowl]
            out += lathe(k.mirror, at, ahead, [(1.6, -6.4), (1.6, -3.0), (1.2, -2.5), (0, -2.4)], 20)
            out += lathe(k.glass, at, ahead, [(LAMP_R - 0.6, 0.75), (LAMP_R * 0.7, 1.35), (LAMP_R * 0.35, 1.65), (0, 1.75)], 40)
            foot = [(at[0], at[1] - 4.6, 37.6), (at[0], at[1] - 4.6, at[2] - 7.0)]
            out += hose(k.black, foot, 1.0, 10, 1) + lathe(k.zinc, foot[0], (0, 0, 1), [(1.6, 0.8), (1.6, 1.8), (0, 1.8)], 6)
    return out


def guard(k):
    """An aluminium plate below the engine, bent up at the front."""
    line, half = [(214.0, 9.6), (206.0, 3.0), (194.0, 0.4), (150.0, 0.0), (112.0, 1.4)], [32.0, 35.0, 37.0, 37.0, 30.0]
    out = []
    top = [[(-w, y, z), (w, y, z)] for (y, z), w in zip(line, half)]
    for a, b in zip(top, top[1:]):
        low = [[(p[0], p[1], p[2] - 0.6) for p in r] for r in (a, b)]
        out += panels.face(k.plate, a[0], a[1], b[1], b[0])[::1] + panels.face(k.plate, low[0][1], low[0][0], low[1][0], low[1][1])
        for i in (0, 1):
            q = (a[i], b[i], low[1][i], low[0][i])
            out += panels.face(k.plate, *q) + panels.face(k.plate, *q[::-1])
    out = [(m, t) for m, t in out]
    for x in (-27, -13.5, 0, 13.5, 27):                      # ribs pressed into the plate
        out += case(k.plate, (x - 1.7, 118, -1.3), (x + 1.7, 192, -0.4), 1.2, 0.4)
    for y, w in ((116, 26), (150, 33), (190, 33), (208, 30)):
        z = 1.2 if y == 116 else 0.0 if y < 200 else 4.7
        for s in (-1, 1):
            out += lathe(k.zinc, (s * w, y, z - 0.5), (0, 0, -1), [(1.3, 0), (1.3, 0.5), (0.8, 0.9), (0, 0.9)], 6)
    return out


def pins(k, height):
    """Bonnet pins near the front corners."""
    out = []
    for s in (-1, 1):
        x, y = s * 46, 192
        z = height(x, y)
        n = unit((0, 0.18, 0.98))
        out += lathe(k.zinc, (x, y, z - 0.1), n, [(2.7, 0), (2.7, 0.22), (2.3, 0.35), None, (2.3, 0.35), (0.55, 0.38), (0.55, 1.9), (0.3, 2.1), (0, 2.1)], 28)
        out += hose(k.zinc, [(x - 2.2, y - 0.4, z + 1.35), (x + 1.6, y + 0.4, z + 1.35), (x + 2.6, y + 1.6, z + 1.30), (x + 1.2, y + 2.2, z + 1.25), (x - 2.0, y + 1.4, z + 1.25)], 0.17, 6, 3)
    return out


def skis(k):
    """Two pairs in clamps on the roof rack's bars, tips to the rear."""
    out = []
    for i, x in enumerate((-22.0, -11.5, 9.0, 19.5)):
        mat, z = k.ski[i // 2], 128.6
        rings = []
        for y, w, lift, thick in ((62, 4.0, 0, 0.7), (58, 4.4, 0, 1.0), (20, 3.9, 0.6, 1.5), (-30, 3.5, 1.2, 2.1), (-80, 3.9, 0.5, 1.5), (-112, 4.7, 0, 1.0), (-124, 4.4, 2.4, 0.8), (-133, 2.6, 7.2, 0.6), (-136, 0.8, 9.4, 0.5)):
            rings.append([(x + a * w, y, z + lift + b * thick) for a, b in ((-1, 0), (1, 0), (1, 1), (-1, 1))][::-1])
        body = loft(mat, rings, smooth=False)
        t = body[2][1]
        n = cross(solid.sub(t[1][0], t[0][0]), solid.sub(t[2][0], t[0][0]))
        middle = tuple(sum(c) / 4 for c in zip(*rings[0]))
        if dot(n, solid.sub(t[0][0], middle)) < 0:
            rings = [r[::-1] for r in rings]
            body = loft(mat, rings, smooth=False)
        out += body + disc(mat, rings[0][::-1]) + disc(mat, rings[-1])
        out += case(k.black, (x - 2.9, -30, z + 3.2), (x + 2.9, -18, z + 6.2), 0.8, 0.5) + case(k.black, (x - 2.9, -58, z + 2.8), (x + 2.9, -46, z + 6.6), 0.8, 0.5)
    for y in (-6, -74):
        for z in (127.4, 131.0):
            out += case(k.black, (-32, y - 1.6, z), (30, y + 1.6, z + 1.2), 0.5, 0.3)
        for x in (-33, 31):
            out += case(k.black, (x - 1.5, y - 2.2, 126.2), (x + 1.5, y + 2.2, 133.0), 0.6, 0.4)
    return out


def foils(k, sheets):
    """Three stripes that rise towards the rear, number plates on the doors, the maker's name. {group: triangles}"""
    out = {}

    def put(group, tris):
        out[group] = out.get(group, []) + tris
    ends = {"left": -1, "right": 1}
    for view, s in ends.items():
        d = view[0]
        for group in (f"scharf_door_f{d}", f"scharf_door_r{d}", "CarBody"):
            for i, mat in enumerate(k.stripe):
                low, high = 17.0 + 5.2 * i, 21.4 + 5.2 * i
                line = lambda h, rise: [(s * y, h + z * rise) for y, z in ((205, 0), (60, 0), (-60, 0), (-150, 1), (-245, 2.2))]
                a, b = line(low, 14.0), line(high, 14.0)
                put(group, sheets.band(mat, group, view, a if s < 0 else a[::-1], b if s < 0 else b[::-1]))
        g = f"scharf_door_f{d}"
        u = s * 22.0
        put(g, sheets.shape(k.white, g, view, [rounded(u - 24, 40.5, u + 24, 71, 2, 4)], 0.2) + sheets.shape(k.ink, g, view, [rounded(u - 24, 66.4, u + 24, 71, 2, 4)], 0.26)
            + sheets.text(k.ink, g, view, "14", u, 53.6, 20.0, 3.4, lift=0.28, gap=.34) + sheets.text(k.white, g, view, "UNGEIST RENNSPORT", u, 68.6, 2.5, 0.42, lift=0.32, gap=.31))
        r = f"scharf_door_r{d}"
        put(r, sheets.text(k.ink, r, view, "UNGEIST", s * -72, 55.0, 7.4, 1.25, lift=0.22, gap=.36))
    for i, mat in enumerate(k.stripe):
        x0, x1 = -52 + 9.6 * i, -52 + 9.6 * i + 8.2
        for group, view, y0, y1 in (("scharf_bonnet", "bonnet", -210, -84), ("scharf_boot", "roof", -243, -170)):
            f = 1 if view == "roof" else -1
            a, b = sorted((f * x0, f * x1))
            put(group, sheets.shape(mat, group, view, [[(a, y0), (b, y0), (b, y1), (a, y1)]]))
    put("scharf_bonnet", sheets.text(k.ink, "scharf_bonnet", "bonnet", "UNGEIST", -8, -168, 9.0, 1.55, lift=0.22, gap=.36))
    return out


# ---------------------------------------------------------------- what a crew works with

def box(mat, p, wide, high, deep, r=0.5):
    """A shallow case seen from the front; its face lies at 0."""
    edge = lambda g: rounded(-wide / 2 - g, -high / 2 - g, wide / 2 + g, high / 2 + g, max(0.12, r + g), 5)
    return loft(mat, [p.ring(edge(g), n) for g, n in ((-0.25, -deep), (0, -deep + 0.25), (0, -0.14), (-0.05, -0.04), (-0.16, 0))]) + solid.disc(mat, p.ring(edge(-0.25), -deep)[::-1]) + p.face(mat, edge(-0.16), 0)


def shift_light(k):
    """Five lamps in a little hood above the rev counter: two green, two amber, one red."""
    x = cluster.ORIGIN[0] + cluster.REVS[0]
    y, z, *_ = dash.lip(x)
    p = clusters.towards((x, y + 1.9, z + 1.15))
    out = box(k.satin, p, 9.6, 2.3, 3.0, 0.9)
    for i, mat in enumerate(k.shift):
        c = p.at((i - 2) * 1.75, 0)
        out += lathe(k.chrome, c, p.n, [(0.80, 0), (0.80, 0.14), (0.72, 0.20), (0.66, 0.12)], 28)
        out += lathe(mat, c, p.n, [(0.67 * math.cos(a), 0.10 + 0.30 * math.sin(a)) for a in (math.pi / 2 * j / 6 for j in range(6))] + [(0, 0.40)], 28)
    return out


def toggle(k, p, u, v, label, red=False):
    """A metal lever in a hexagon nut; the important ones have a red cap to lift first."""
    c = p.at(u, v)
    out = lathe(k.zinc, c, p.n, [(0.50, 0), (0.50, 0.16), (0.42, 0.22), (0.26, 0.22)], 6) + lathe(k.chrome, c, unit(tuple(a + 0.45 * b for a, b in zip(p.n, p.u))), [(0.13, 0.1), (0.20, 1.05), (0.24, 1.2), (0.20, 1.32), (0, 1.36)], 14)
    if red:
        for s in (-1, 1):
            side = [(u + s * 0.62 + a, v + b) for a, b in ((-0.07, -0.7), (0.07, -0.7), (0.07, 0.75), (-0.07, 0.75))]
            out += loft(k.red, [p.ring(side, 0), p.ring(side, 0.85)], smooth=False) + p.face(k.red, side, 0.85)
        bar = [(u - 0.69, v + 0.55), (u + 0.69, v + 0.55), (u + 0.69, v + 0.75), (u - 0.69, v + 0.75)]
        out += loft(k.red, [p.ring(bar, 0), p.ring(bar, 0.85)], smooth=False) + p.face(k.red, bar, 0.85)
    return out + p.text(k.ink, label, u, v - 1.25, 0.36, 0.06, 0.02)


def office(kit, k):
    """A bare aluminium board with a trip counter and two stopwatches for the co-driver, a row of switches in the middle, a
    reading lamp and a plate to brace the feet on. Returns (what stays, {name: (frame, triangles, row)})"""
    uid, x = kit.uid, 31.0
    y, z, *_ = dash.lip(x)
    p = clusters.towards((x, y + 3.2, z + 3.1), (33.2, -20.2, 94.3))
    out, moving = box(k.bare, p, 23.0, 6.4, 3.2), {}
    for s in (-1, 1):
        for t in (-1, 1):
            out += lathe(k.zinc, p.at(10.9 * s, 2.7 * t), p.n, [(0.28, 0), (0.28, 0.10), (0.20, 0.16), (0, 0.16)], 12)
    case = dash.Panel(p.at(-5.0, 0, 0.9), p.r, p.u)         # the trip counter: two rows of figures that count with the car
    out += box(k.satin, case, 11.0, 5.4, 1.2, 0.7)
    for (n, what), v in zip((("trip", "STAGE  KM"), ("odo", "TOTAL  KM")), (1.25, -1.15)):
        digits = {m: d for m, d in kit.drums.items() if m.startswith(n)}
        across = [q for c, tris in digits.values() for _, t in tris for q in (cluster.measured(a)[0] for a, _, _ in t)]
        mid, (_, row) = (min(across) + max(across)) / 2, next(iter(digits.values()))[0]
        wide, grow = max(across) - min(across), 1.75
        hold = dash.Panel(case.at(0.6, v, 0), case.r, case.u)
        edge = lambda g: rounded(-wide * grow / 2 - 0.22 - g, -0.72 - g, wide * grow / 2 + 0.22 + g, 0.72 + g, 0.15 + max(0, g), 3)
        out += loft(k.chrome, [hold.ring(edge(g), a) for g, a in ((0.16, 0), (0.14, 0.14), (0.02, 0.14), (0, 0.04))]) + hold.face(k.ink, edge(0), 0.03)
        out += case.text(k.white, what, 0.6, v - 1.05, 0.26, 0.045, 0.02) + lathe(k.satin, case.at(-4.5, v), case.n, [(0.62, 0), (0.62, 0.55), (0.52, 0.70), (0, 0.70)], 20)
        pivot = hold.at(0, 0, 0.16 - cluster.DRUM * grow)
        frame = kit.Frame(uid, f"stage_{n}", kit.world(pivot), kit.world(hold.r, True), kit.world(hold.u, True))
        for m, (c, tris) in digits.items():
            def put(q):
                a, b, h = cluster.measured(q)
                return hold.at((a - mid) * grow, (b - row) * grow, (h - cluster.DIAL + 0.10) * grow + 0.16)
            turn = lambda w: tuple(dot(w, cluster.RIGHT) * a + dot(w, cluster.UP) * b + dot(w, cluster.OUT) * c_ for a, b, c_ in zip(hold.r, hold.u, hold.n))
            moving[f"stage_{m}"] = frame, [(mat, [(put(q), turn(w), uv) for q, w, uv in t]) for mat, t in tris], f"scharf_{m}", 36, 0, 10
    for i, u in enumerate((3.9, 8.4)):                      # the stopwatches; one of them runs
        c = p.at(u, -0.3)
        out += lathe(k.chrome, c, p.n, [(2.15, 0), (2.15, 0.55), (2.0, 0.75), (1.84, 0.72), (1.80, 0.55)], 40) + lathe(k.face, c, p.n, [(1.82, 0.55), (0, 0.55)], 40)
        for a, h, r in ((0, 2.65, 0.34), (0.55, 2.45, 0.22), (-0.55, 2.45, 0.22)):
            out += lathe(k.chrome, p.at(u + 2.05 * math.sin(a), -0.3 + 2.05 * math.cos(a), 0.35), tuple(s * math.sin(a) + t * math.cos(a) for s, t in zip(p.r, p.u)), [(r * 0.7, 0), (r * 0.7, h - 2.35), (r, h - 2.3), (r, h - 2.0), (0, h - 1.95)], 14)
        for j in range(60):
            a = 2 * math.pi * j / 60
            r = 1.42 if j % 5 == 0 else 1.55
            out += p.pen(k.ink, [(u + r * math.sin(a), -0.3 + r * math.cos(a)), (u + 1.68 * math.sin(a), -0.3 + 1.68 * math.cos(a))], 0.05 if j % 5 == 0 else 0.022, 0.55)
        for j, n in enumerate(("60", "15", "30", "45")):
            out += p.text(k.ink, n, u + 1.05 * math.sin(math.pi * j / 2), -0.3 + 1.05 * math.cos(math.pi * j / 2), 0.38, 0.065, 0.55)
        hand = [(-0.07, -0.45), (0.07, -0.45), (0.025, 1.50), (-0.025, 1.50)]
        hub = lathe(k.red, p.at(u, -0.3, 0.55), p.n, [(0.14, 0), (0.14, 0.12), (0, 0.12)], 12)
        if i:
            out += hub + p.face(k.red, [(u + a, -0.3 + b) for a, b in hand], 0.62)
        else:
            frame = kit.Frame(uid, "stopwatch", kit.world(c), kit.world(p.n, True), kit.world(p.r, True))
            moving["stopwatch"] = frame, hub + p.face(k.red, [(u + a, -0.3 + b) for a, b in hand], 0.62), "scharf_clock_s", -1, 0, 360
    y, z, *_ = dash.lip(-3.0)
    q = clusters.towards((-3.0, y + 2.6, z + 2.0), (-20, -20.2, 94.3))
    out += box(k.bare, q, 14.5, 4.2, 2.6)
    for i, (label, red) in enumerate((("MAIN", True), ("FUEL", True), ("LAMPS", False), ("FAN", False), ("HORN", False))):
        out += toggle(k, q, (i - 2) * 2.7, 0.35, label, red)
    y, z, *_ = dash.lip(47.0)
    bend = [(47.0, y + 4.0, z - 1.0), (47.2, y + 3.0, z + 5.0), (45.0, y - 2.0, z + 11.5), (40.5, y - 5.0, z + 12.5)]
    out += lathe(k.satin, (47.0, y + 4.0, z - 0.6), (0, 0, 1), [(1.5, -0.6), (1.5, 0.5), (1.2, 0.9), (0.4, 1.0)], 24)
    tip = unit((-0.55, -0.35, -0.75))
    out += solid.hose(k.satin, bend, 0.34, 12, 8) + lathe(k.satin, bend[-1], tip, [(0.36, -0.8), (0.62, -0.6), (0.72, 0.4), (1.25, 1.7), (1.15, 1.72), None, (1.12, 1.6), (0, 1.0)], 24)
    brace = dash.Panel((32.0, 78.5, 27.0), (1, 0, 0), unit((0, 0.72, 0.69)))
    return out + box(k.bare, brace, 30.0, 15.0, 0.9, 1.4), moving


def parts(kit, k):
    """[(slot, key, title, value, [(mesh, group)], jbeam text)], meshes"""
    uid = kit.uid
    kit.looks.repeat |= k.repeat
    f = foils(k, kit.sheets)

    def height(x, y):
        found = [t for (_, t), *_ in kit.sheets.seen("scharf_bonnet", "bonnet")[0]]
        near = min((p for t in found for p, _, _ in t), key=lambda p: math.dist(p[:2], (x, y)))
        return near[2] - 0.16 * (y - near[1])
    f["scharf_bonnet"] += pins(k, height)
    if any(not t for t in f.values()):
        raise SystemExit("patch failed: rally foils")
    mesh = {f"{uid}_seats_bucket": cabin(k), f"{uid}_cage": cage(k), f"{uid}_rally_lamps": lamps(k), f"{uid}_sump_guard": guard(k), f"{uid}_skis": skis(k)}
    rows = []
    for g, tris in f.items():
        n = f"foil_rally_{g.replace('scharf_', '').lower()}"
        mesh[f"{uid}_{n}"] = tris
        rows.append((n, g))
    mesh[f"{uid}_shift_light"] = shift_light(k)
    mesh[f"{uid}_office"], moving = office(kit, k)
    runs = []
    for n, (frame, tris, func, rate, lo, hi) in moving.items():
        mesh[f"{uid}_{n}"] = frame.local(tris, kit.world)
        runs.append(frame.row(func, f"{uid}_{n}", rate, lo, hi))
    office_text = kit.tied(list({id(f): f for f, *_ in moving.values()}.values())) + kit.props(runs)
    zero, nodes, props = {"x": 0, "y": 0, "z": 0}, {}, []
    for i, (c, s) in enumerate((c, s) for c in LAMP_AT for s in (-1, 1)):
        x, y, z = kit.world((s * c[0], c[1] + 3, c[2]))
        n = [f"scharf_rally_{i}_{j}_{uid}" for j in range(3)]
        nodes |= {n[0]: (x, y, z), n[1]: (x - 0.1, y, z), n[2]: (x, y - 0.002, z + 0.1)}
        props.append(["highbeam_filament", "SPOTLIGHT", *n, zero, zero, zero, 0, 0, 0, 1,
                      {"baseTranslation": {"x": 0, "y": 0, "z": 0.01}, "lightInnerAngle": 14, "lightOuterAngle": 34, "lightRange": 190, "lightBrightness": 0.55,
                       "flareScale": 0.05, "lightColor": {"r": 255, "g": 226, "b": 180, "a": 255}, "lightCastShadows": False, "lightScaling": {}}])
    hold = {"weight": 0.4, "spring": 60000, "damp": 15, "deform": 4000, "strength": 9000}
    table = [("scharf_seats", "bucket", "Bucket Seats, No Rear Seat", 1900, [("seats_bucket", "CarBody")], ""),
             ("scharf_equipment", "cage", "Roll Cage", 2400, [("cage", "CarBody")], kit.stiffen()),
             ("scharf_shiftlight", "five", "Shift Light, Five Lamps", 240, [("shift_light", "CarBody")], ""),
             ("scharf_codriver", "board", "Co-Driver's Board: Trip Counter, Stopwatches, Switches", 680, [("office", "CarBody")], office_text),
             ("scharf_fogs", "rally", "Four Driving Lamps", 620, [("rally_lamps", "scharf_trim_bumper_f")], kit.structure(nodes, hold) + kit.props(props)),
             ("scharf_guard", "plate", "Sump Guard", 380, [("sump_guard", "CarBody")], kit.skid()),
             ("scharf_rack", "skis", "Chrome Roof Rack with Skis", 420, [("rack", "CarBody"), ("skis", "CarBody")], ""),
             ("scharf_livery", "rally", "Rally Stripes and Number 14", 260, rows, "")]
    return table, mesh
