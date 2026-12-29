"""Swap the gear lever: cut the manual one out of the body, build an automatic one.

All coordinates are the body mesh's own: centimetres, x right, y forward, z up.
"""
import math
import re

LEVER_BOX = ((-6.0, 39.9, 42.7), (6.0, 51.8, 58.3))     # manual lever and gaiter
PIVOT = (0.0, 45.8, 33.5)
TRAVEL = 26                                             # degrees from P to 1
TOP = 43.47                                             # console surface
SUEDE, PLASTIC, BLACK, WHITE, CHROME = (
    "cs_suede_inst", "mi_plastic_matte", "mi_plastic_matte_black",
    "mi_plastic_matte_white", "fixtureopaque_chrome_001")


def cut_lever(dae):
    """Return the DAE without the manual lever, and the lever as triangles."""
    start = dae.index('_body0-lib"')
    start = dae.rindex("<geometry", 0, start)
    end = dae.index("</geometry>", start)
    geo = dae[start:end]

    def floats(name, stride):
        raw = re.search(rf'<float_array id="[^"]*_body0-{name}-array"[^>]*>([^<]*)<', geo)[1].split()
        return [tuple(map(float, raw[i:i + stride])) for i in range(0, len(raw), stride)]

    pos, nor, uv = floats("POSITION", 3), floats("Normal0", 3), floats("UV0", 2)
    lo, hi = LEVER_BOX
    inside = [all(a <= c <= b for a, c, b in zip(lo, p, hi)) for p in pos]
    lever = []

    def block(m):
        idx = m[4].split()
        rows = [idx[i:i + 12] for i in range(0, len(idx), 12)]
        keep = []
        for row in rows:
            if all(inside[int(row[i])] for i in (0, 4, 8)):
                lever.append((m[2], [(pos[int(row[i])], nor[int(row[i + 1])], uv[int(row[i + 2])])
                                     for i in (0, 4, 8)]))
            else:
                keep.append(" ".join(row))
        if len(keep) == len(rows):
            return m[0]
        return f'<triangles count="{len(keep)}" material="{m[2]}">{m[3]}<p>\n{" ".join(keep)}\n</p>'

    geo = re.sub(r'<triangles count="(\d+)" material="([^"]+)">(.*?)<p>([^<]*)</p>', block, geo, flags=re.S)
    return dae[:start] + geo + dae[end:], lever


class Shape:
    def __init__(self):
        self.tris = []

    def quad(self, mat, a, b, c, d, normals=None):
        if normals is None:
            u, v = [b[i] - a[i] for i in range(3)], [d[i] - a[i] for i in range(3)]
            n = _unit((u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]))
            normals = [n] * 4
        q = [(p, n, (p[0] / 12 + p[1] / 12, p[2] / 12 + p[1] / 12)) for p, n in zip((a, b, c, d), normals)]
        self.tris += [(mat, [q[0], q[1], q[2]]), (mat, [q[0], q[2], q[3]])]

    def slab(self, mat, x0, x1, y0, y1, z0, z1, bevel=0.0):
        b = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        t = [(x0 + bevel, y0 + bevel), (x1 - bevel, y0 + bevel), (x1 - bevel, y1 - bevel), (x0 + bevel, y1 - bevel)]
        self.quad(mat, *[(*p, z1) for p in t])
        for i in range(4):
            j = (i + 1) % 4
            self.quad(mat, (*b[i], z0), (*b[j], z0), (*t[j], z1), (*t[i], z1))

    def tube(self, mat, rings, sides=20):
        """rings: (z, radius), bottom to top"""
        for (z0, r0), (z1, r1) in zip(rings, rings[1:]):
            slope = (r0 - r1) / (z1 - z0) if z1 != z0 else 1
            for i in range(sides):
                a, b = (2 * math.pi * k / sides for k in (i, i + 1))
                na, nb = (_unit((math.cos(k), math.sin(k), slope)) for k in (a, b))
                p = lambda k, r, z: (PIVOT[0] + r * math.cos(k), PIVOT[1] + r * math.sin(k), z)
                self.quad(mat, p(a, r0, z0), p(b, r0, z0), p(b, r1, z1), p(a, r1, z1), [na, nb, nb, na])

    def blob(self, mat, centre, half, power=2.8, nu=36, nv=20):
        """Rounded box"""
        f = lambda v: math.copysign(abs(v) ** (2 / power), v)
        def at(i, j):
            u, v = 2 * math.pi * i / nu, math.pi * (j / nv - 0.5)
            d = (f(math.cos(v)) * f(math.cos(u)), f(math.cos(v)) * f(math.sin(u)), f(math.sin(v)))
            n = _unit(tuple(math.copysign(abs(c) ** (power - 1), c) / h for c, h in zip(d, half)))
            return tuple(c + a * h for c, a, h in zip(centre, d, half)), n
        for i in range(nu):
            for j in range(nv):
                q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
                self.quad(mat, *[p for p, _ in q], [n for _, n in q])

    def stroke(self, mat, path, z, width):
        for (x0, y0), (x1, y1) in zip(path, path[1:]):
            d = math.hypot(x1 - x0, y1 - y0)
            ux, uy = (x1 - x0) / d * width / 2, (y1 - y0) / d * width / 2
            x0, y0, x1, y1 = x0 - ux, y0 - uy, x1 + ux, y1 + uy
            self.quad(mat, (x0 + uy, y0 - ux, z), (x1 + uy, y1 - ux, z), (x1 - uy, y1 + ux, z), (x0 - uy, y0 + ux, z))


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1
    return tuple(c / n for c in v)


GLYPHS = {
    "P": [[(0, 0), (0, 4), (2, 4), (2, 2), (0, 2)]],
    "R": [[(0, 0), (0, 4), (2, 4), (2, 2), (0, 2)], [(0.8, 2), (2, 0)]],
    "N": [[(0, 0), (0, 4), (2, 0), (2, 4)]],
    "D": [[(0, 0), (0, 4), (1.3, 4), (2, 3.2), (2, 0.8), (1.3, 0), (0, 0)]],
    "2": [[(0, 4), (2, 4), (2, 2), (0, 2), (0, 0), (2, 0)]],
    "1": [[(0.4, 3.2), (1.1, 4), (1.1, 0)]],
}


def swing(degrees):
    """How far the lever moves at the console surface."""
    return (TOP + 1 - PIVOT[2]) * math.tan(math.radians(degrees))


def gate():
    s = Shape()
    y = PIVOT[1]
    s.slab(PLASTIC, -5.6, 5.6, y - 5.9, y + 5.9, TOP - 0.3, TOP + 0.6, 0.3)
    s.slab(BLACK, -4.6, 4.6, y - 5.0, y + 5.0, TOP + 0.5, TOP + 1.0, 0.25)
    s.slab(CHROME, -1.0, 1.0, y - 3.5, y + 3.5, TOP + 0.9, TOP + 1.06, 0.08)
    s.slab(BLACK, -0.8, 0.8, y - 3.3, y + 3.3, TOP + 1.0, TOP + 1.09)
    for i, letter in enumerate("PRND21"):
        centre = y + swing(TRAVEL * (0.5 - i / 5))
        for path in GLYPHS[letter]:
            s.stroke(WHITE, [(-3.0 + px * 0.21, centre + (py - 2) * 0.15) for px, py in path], TOP + 1.03, 0.11)
    return s.tris


def lever():
    """Upright; the caller tilts it to P."""
    s = Shape()
    s.tube(CHROME, [(TOP - 2, 0.5), (52.2, 0.5)])
    s.tube(BLACK, [(50.6, 0.62), (50.7, 0.85), (52.6, 1.15), (53.2, 1.15)])
    s.blob(SUEDE, (0, PIVOT[1], 54.6), (2.5, 1.55, 2.0))
    s.blob(BLACK, (-2.45, PIVOT[1] + 0.25, 54.9), (0.35, 0.6, 0.6))      # release button, driver's side
    return s.tris


def to_prop(tris):
    """Tilt to P, then into prop axes: x left, y up, z forward, origin at the pivot."""
    a = math.radians(TRAVEL / 2)
    c, s = math.cos(a), math.sin(a)

    def turn(v):
        x, y, z = v
        y, z = y * c + z * s, z * c - y * s
        return (-x, z, y)
    return [(m, [(turn(tuple(p[i] - PIVOT[i] for i in range(3))), turn(n), uv) for p, n, uv in t])
            for m, t in tris]


def write_dae(meshes, materials):
    """meshes: {name: triangles}; materials: short name -> full name in this export"""
    full = lambda m: materials.get(m, m)
    used = sorted({full(m) for tris in meshes.values() for m, _ in tris})
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">',
           '<asset><unit meter="0.010000" name="centimeter"></unit><up_axis>Z_UP</up_axis></asset>', "<library_materials>"]
    out += [f'<material id="{m}" name="{m}"><instance_effect url="#{m}-fx"/></material>' for m in used]
    out += ["</library_materials>", "<library_effects>"]
    out += [f'<effect id="{m}-fx" name="{m}"><profile_COMMON><technique sid="standard"></technique></profile_COMMON></effect>'
            for m in used]
    out += ["</library_effects>", "<library_geometries>"]
    nodes = []
    for name, tris in meshes.items():
        by_mat = {}
        for m, t in tris:
            by_mat.setdefault(full(m), []).extend(t)
        verts = [v for vs in by_mat.values() for v in vs]
        out.append(f'<geometry id="{name}-lib" name="{name}Mesh"><mesh>')
        for src, k, axes in (("POSITION", 0, "XYZ"), ("Normal0", 1, "XYZ"), ("UV0", 2, "ST")):
            vals = " ".join(f"{c:.5g}" for v in verts for c in v[k])
            params = "".join(f'<param name="{a}" type="float"/>' for a in axes)
            out.append(f'<source id="{name}-{src}"><float_array id="{name}-{src}-array" count="{len(verts) * len(axes)}">'
                       f'{vals}</float_array><technique_common><accessor source="#{name}-{src}-array" count="{len(verts)}" '
                       f'stride="{len(axes)}">{params}</accessor></technique_common></source>')
        out.append(f'<vertices id="{name}-VERTEX"><input semantic="POSITION" source="#{name}-POSITION"/></vertices>')
        i = 0
        for m, vs in by_mat.items():
            p = " ".join(f"{k} {k} {k}" for k in range(i, i + len(vs)))
            i += len(vs)
            out.append(f'<triangles count="{len(vs) // 3}" material="{m}">'
                       f'<input semantic="VERTEX" offset="0" source="#{name}-VERTEX"/>'
                       f'<input semantic="NORMAL" offset="1" source="#{name}-Normal0"/>'
                       f'<input semantic="TEXCOORD" offset="2" set="0" source="#{name}-UV0"/><p>{p}</p></triangles>')
        out.append("</mesh></geometry>")
        binds = "".join(f'<instance_material symbol="{m}" target="#{m}"/>' for m in by_mat)
        nodes.append(f'<node name="{name}" id="{name}" sid="{name}"><matrix sid="matrix">1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>'
                     f'<instance_geometry url="#{name}-lib"><bind_material><technique_common>{binds}</technique_common>'
                     f'</bind_material></instance_geometry></node>')
    out += ["</library_geometries>", '<library_visual_scenes><visual_scene id="scene" name="scene">', *nodes,
            "</visual_scene></library_visual_scenes>", '<scene><instance_visual_scene url="#scene"/></scene>', "</COLLADA>"]
    return "\n".join(out) + "\n"
