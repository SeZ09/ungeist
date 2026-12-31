"""Lines that run round the ends of the car in one piece: the rubber moulding of the rear bumper and the chrome above both bumpers.

The export builds the moulding from nine overlapping blocks. Each block keeps its place in the structure and carries its
own length of the new moulding, so that it still tears off piece by piece. The chrome strips sank into the paint at the
corners of the car; the new ones follow the paint.
"""
import math
import re

import numpy as np

from safety import hits
from solid import disc, loft
from vectors import dot

OUT, STEP = 3.3, 2.4                                        # how far the ribs stand out; spacing of the sections
LEVELS = (25.6, 31.0, 35.8)
# The crossmember under the lamps and the grille, seen from above.
NOSE = [(75.0, 208.5), (73.0, 209.2), (71.0, 209.7), (61.1, 211.3), (52.6, 212.6), (45.1, 213.8), (38.4, 214.8), (32.3, 215.9), (26.6, 217.0), (21.1, 218.1), (15.7, 218.8), (10.5, 219.4), (5.2, 219.7), (0.0, 220.0)]


def profile():
    """(distance from the bumper, height), once round: the two ribs with rounded edges, and the back inside the bumper."""
    def rib(lo, hi, foot_lo, foot_hi, r=0.75):
        corner = lambda z, a0: [(OUT - r + r * math.cos(math.radians(a0 + 22.5 * i)), z + r * math.sin(math.radians(a0 + 22.5 * i))) for i in range(5)]
        return [(foot_lo, lo)] + corner(lo + r, -90) + [(OUT + 0.12, (lo + hi) / 2)] + corner(hi - r, 0) + [(foot_hi, hi)]
    return [(-1.2, 25.2)] + rib(25.2, 29.3, -0.6, 1.75) + [(1.55, 29.55), (1.45, 31.1), (1.55, 32.65)] + rib(32.9, 36.6, 1.75, -0.6) + [(-1.2, 36.6)]


def piece(x, y):
    """Which of the nine blocks a spot along the bumper belongs to."""
    side = x < 0
    if y > -182:
        return 11 if side else 12
    if y > -222:
        return 9 if side else 10
    if y > -236:
        return 13 if side else 14
    return 6 if abs(x) < 66 else 7 if side else 8


def even(points, step):
    """The line again, with points at equal distances."""
    long = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    at = np.linspace(0, long[-1], round(long[-1] / step) + 1)
    return np.stack([np.interp(at, long, points[:, k]) for k in range(2)], 1)


def calm(values, times, keep=1):
    """Smoothed along the line, with its ends held."""
    v = np.array(values, float)
    for _ in range(times):
        v[keep:-keep] = (v[keep - 1:-keep - 1] + 2 * v[keep:-keep] + v[keep + 1:][:len(v) - 2 * keep]) / 4
    return v


def outline(skin, axle, level, angles, step, soft=12):
    """The skin's contour at one height, as seen from a point on the car's middle line, with normals."""
    line = []
    for i in range(401):
        a = math.radians(angles[0] + (angles[1] - angles[0]) * i / 400)
        d = (math.cos(a), math.sin(a), 0)
        r = hits(skin, (0, axle, level), d)
        if r > 25:
            line.append((d[0] * r, axle + d[1] * r))
    line = even(calm(even(np.array(line), 0.8), soft), step)
    way = np.gradient(line, axis=0)
    normal = np.stack([way[:, 1], -way[:, 0]], 1)
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    return line, normal * np.sign((normal * (line - (0, axle))).sum(1))[:, None]


def arrays(tris):
    p = np.array([[v[0] for v in t] for _, t in tris])
    return p[:, 0], p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]


def over(tris):
    return [(m, [(q, tuple(-c for c in n), uv) for q, n, uv in t[::-1]]) for m, t in tris]


def chrome(mat, rubber, body, old):
    """Replaces the chrome above the bumpers, and closes the slot under the lamps. old: the exported strips. Returns (chrome, rubber)."""
    ends = [r for r in old if all(37 < body.pos[v][2] < 41 and not -160 < body.pos[v][1] < 170 for v in body.corners[r])]
    if not 250 < len(ends) < 400:
        raise SystemExit(f"patch failed: chrome above the bumpers {len(ends)}")
    body.take(ends)
    paint = [r for r in range(len(body.rows)) if r not in body.gone and "_m_carpaint" in body.rows[r][1] and r not in body.tags]
    skin = body.copy(paint)
    out = []
    for axle, level, angles, middle, bound in ((-156, 39.9, (-7.0, -173.0), 38.72, lambda q: q[1] < -168.4),
                                               (160, 40.5, (13.0, 50.0), 39.3, lambda q: q[1] > 178.0 and q[0] > 63.0),
                                               (160, 40.5, (130.0, 167.0), 39.3, lambda q: q[1] > 178.0 and q[0] < -63.0)):
        near = [t for t in skin if min(v[0][2] for v in t[1]) < level < max(v[0][2] for v in t[1]) and (t[1][0][0][1] > 0) == (axle > 0)]
        line, normal = outline(arrays(near), axle, level, angles, 1.2, 5)
        keep = [i for i in range(len(line)) if bound(line[i])]
        rows = []
        for i in keep:
            end = min(i - keep[0], keep[-1] - i)
            k = {0: 0.45, 1: 0.85}.get(end, 1.0)
            sink = max(0.0, 72 - abs(line[i][0])) * 0.16 if axle > 0 else 0.0      # slips behind the lamp
            face = [(-0.5, -0.95)] + [(0.78 * k * math.cos(math.radians(a)) ** 0.55, 1.12 * (0.9 + 0.1 * k) * math.sin(math.radians(a))) for a in (-86, -66, -42, -18, 0, 18, 42, 66, 86)] + [(-0.5, 1.05)]
            rows.append([(float(line[i][0] + normal[i][0] * (d - sink)), float(line[i][1] + normal[i][1] * (d - sink)), middle + z) for d, z in face])
        bead = loft(mat, rows)
        if sum(n[0] * (p[0] - 0) + n[1] * (p[1] - axle) for _, t in bead for p, n, _ in t) < 0:
            bead = over(bead)
        for r, to in ((rows[0], rows[1]), (rows[-1], rows[-2])):
            cap = disc(mat, r)
            away = [a - b for a, b in zip(np.mean(r, 0), np.mean(to, 0))]
            out += cap if sum(dot(n, away) for _, t in cap for _, n, _ in t) > 0 else over(cap)
        out += bead
    line = even(calm(even(np.array(NOSE + [(-x, y) for x, y in NOSE[-2::-1]]), 1.0), 6), 2.5)
    normal = np.gradient(line, axis=0)[:, ::-1] * (1, -1)
    normal = normal / np.linalg.norm(normal, axis=1)[:, None]
    normal *= np.sign(normal[:, 1])[:, None]
    face = [(-1.6, 37.4), (0.1, 37.6), (0.42, 38.0), (0.5, 38.8), (0.42, 39.6), (0.1, 40.1), (-1.6, 40.3)]
    lip = loft(rubber, [[(float(q[0] + n[0] * d), float(q[1] + n[1] * d), z) for d, z in face] for q, n in zip(line, normal)], closed=False)
    if sum(n[1] for _, t in lip for _, n, _ in t) < 0:
        lip = over(lip)
    return out, lip


def build(mat, bright, bumper):
    """bumper: triangles of the bumper's skin, as far as the wheel arches. Returns {block: triangles}."""
    skin = arrays([t for t in bumper if max(v[0][2] for v in t[1]) > 20 and min(v[0][1] for v in t[1]) < -165])
    line, normal = outline(skin, -156, LEVELS[1], (-9.0, -171.0), STEP / 3)
    keep = line[:, 1] < -169.5
    line, normal = line[keep], normal[keep]
    if min(line[:, 1]) > -243 or max(abs(line[:, 0])) < 84:
        raise SystemExit(f"patch failed: rear bumper {len(line)}")
    lean = []
    for q, n in zip(line, normal):
        start = lambda z: (q[0] - 25 * n[0], q[1] - 25 * n[1], z)
        lean.append([hits(skin, start(z), (n[0], n[1], 0)) - 25 for z in LEVELS])
    lean = calm(np.where(np.abs(lean) < 3, lean, 0), 14)

    def ring(i, squash=1.0):
        q, n = line[i], normal[i]
        out = []
        for d, z in profile():
            zz = 31 + (z - 31) * (1 if squash == 1 else 0.93)
            e = float(np.interp(zz, LEVELS, lean[i])) + (d if d < 0 else d * squash)
            out.append((float(q[0] + n[0] * e), float(q[1] + n[1] * e), zz))
        return out

    # Sections stand closer together round the corners, and the ends follow the slanted edge of the wheel arch.
    use = [i for i in range(len(line)) if i % 3 == 0 or 60 < abs(line[i][0]) and line[i][1] < -222]
    use = sorted({0, 1, 2, *use, len(line) - 3, len(line) - 2, len(line) - 1})
    rows = []
    for i in use:
        end = min(i, len(line) - 1 - i)
        r = ring(i, {0: 0.55, 1: 0.86}.get(end, 1.0))
        if end < 12:                                        # leaned forward at the top
            r = [(x, y + (0.38 * (z - 36.6)) * (1 - end / 12), z) for x, y, z in r]
        rows.append((piece(*line[i]), r))
    skins, names = {}, [n for n, _ in rows]
    whole = loft(mat, [r for _, r in rows])
    middle = np.array(rows[len(rows) // 2][1]).mean(0)
    outward = sum(dot(n, (0, -1, 0)) for _, t in whole for q, n, _ in t if abs(q[0]) < 60 and q[1] < middle[1] - 1)
    if outward < 0:
        whole = over(whole)
    size = len(rows[0][1])
    for m, t in whole:
        c = [sum(q[k] for q, _, _ in t) / 3 for k in range(2)]
        skins.setdefault(piece(*c), []).append((m, t))
    for r in (rows[0][1], rows[-1][1]):
        cap = disc(mat, r)
        if sum(n[1] for _, t in cap for _, n, _ in t) < 0:  # both ends face the wheel
            cap = over(cap)
        skins[11 if r[0][0] < 0 else 12] += cap
    for m, t in inlay(bright, [ring(i) for i in use[4:-4]], 31.1, normal[use[4:-4]]):
        c = [sum(q[k] for q, _, _ in t) / 3 for k in range(2)]
        skins.setdefault(piece(*c), []).append((m, t))
    if sorted(skins) != list(range(6, 15)):
        raise SystemExit(f"patch failed: bumper moulding {sorted(skins)}")
    return skins


def nose(mat, trim, bright):
    """The front bumper's moulding in one sweep. The export has a slab in front and one on each side, with a step where
    they meet; the new one keeps their faces and runs through the corners. Changes the three pieces in trim."""
    names = ("bumper_strip", "bumper_strip_l", "bumper_strip_r")
    skin = arrays([t for n in names for t in trim[n]])
    low, mid, top = 24.5, 30.0, 36.0
    line, normal = outline(skin, 160, mid, (15.5, 164.5), 0.8, 30)
    keep = line[:, 1] > 183.8
    line, normal = line[keep], normal[keep]
    if len(line) < 200 or max(line[:, 1]) < 228 or max(abs(line[:, 0])) < 84:
        raise SystemExit(f"patch failed: front bumper {len(line)}")
    lean = np.array([[hits(skin, (q[0] - 25 * n[0], q[1] - 25 * n[1], z), (n[0], n[1], 0)) - 25 for z in (low, mid, top)] for q, n in zip(line, normal)])
    lean = calm(np.where(np.abs(lean) < 4, lean, 0), 40)
    r, face = 1.3, []
    for z0, a0 in ((21.6 + r, -90), (37.9 - r, 0)):
        face += [(-r + r * math.cos(math.radians(a0 + 18 * i)), z0 + r * math.sin(math.radians(a0 + 18 * i))) for i in range(6)]
    groove = [(0.0, 28.9), (-0.25, 29.15), (-0.75, 29.3), (-0.85, 30.4), (-0.75, 31.5), (-0.25, 31.65), (0.0, 31.9)]
    face = [(-6.0, 21.6), *face[:6], *groove, *face[6:], (-6.0, 37.9)]
    use = sorted({0, 1, 2, 4, 6, *range(0, len(line), 3), *(len(line) - k for k in (1, 2, 3, 5, 7))})
    rows = []
    for i in use:
        end = min(i, len(line) - 1 - i)
        back = {0: 1.1, 1: 0.42, 2: 0.12}.get(end, 0.0)     # rounded off at the wheel arch
        ring = []
        for d, z in face:
            e = float(np.interp(z, (low, mid, top), lean[i])) + d - (back if d > -3 else 0)
            y = line[i][1] + normal[i][1] * e + 0.22 * (37.9 - z) * max(0.0, 1 - end / 16)
            ring.append((float(line[i][0] + normal[i][0] * e), float(y), z))
        rows.append(ring)
    whole = loft(mat, rows)
    if sum(n[1] for _, t in whole for p, n, _ in t if abs(p[0]) < 50 and p[1] > 224) < 0:
        whole = over(whole)
    for ring in (rows[0], rows[-1]):
        cap = disc(mat, ring)
        whole += cap if sum(n[1] for _, t in cap for _, n, _ in t) < 0 else over(cap)
    mid = [i for i in use if 5 < i < len(line) - 6]
    whole += inlay(bright, [[(float(line[i][0] + normal[i][0] * e), float(line[i][1] + normal[i][1] * e), 30.4) for e in (float(np.interp(30.4, (low, 30.0, top), lean[i])) - 0.85,)] for i in mid], 30.4, normal[mid])
    out = {n: [] for n in names}
    for m, t in whole:
        x, y = (sum(q[k] for q, _, _ in t) / 3 for k in (0, 1))
        out[names[0] if y > 211 else names[1] if x < 0 else names[2]].append((m, t))
    trim.update(out)


def inlay(mat, rings, z, normal):
    """A bright line in the groove of a moulding. rings: the moulding's sections, or a point at the bottom of the groove each."""
    rows = []
    for i, (r, n) in enumerate(zip(rings, normal)):
        near = min(r, key=lambda p: abs(p[2] - z))
        k = {0: 0.5}.get(min(i, len(rings) - 1 - i), 1.0)
        rows.append([(near[0] + n[0] * d * k, near[1] + n[1] * d * k, z + u * k) for d, u in ((-0.1, -0.80), (0.42, -0.74), (0.78, -0.45), (0.90, 0.0), (0.78, 0.45), (0.42, 0.74), (-0.1, 0.80))])
    line = [tuple(float(c) for c in p) for r in rows for p in r]
    line = [line[i:i + 7] for i in range(0, len(line), 7)]
    bead = loft(mat, line, closed=False)
    way = sum(n[0] * m[0] + n[1] * m[1] for (_, t), m in zip(bead, np.repeat(normal[:-1], 12, 0)) for _, n, _ in t)
    return bead if way > 0 else over(bead)


def fit(main, uid):
    """The exported blocks go: the new moulding is part of the bumper."""
    main, n = re.subn(rf'^\s*\["{uid}_efixturetype__eft_bumper_bar(?:[6-9]|1[0-4])0\d\d", .*\n', "", main, flags=re.M)
    if n < 9:
        raise SystemExit(f"patch failed: bumper blocks {n}")
    return main
