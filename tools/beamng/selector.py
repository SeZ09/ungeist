"""The automatic's selector, and a small Collada writer.

All coordinates are the body mesh's own: centimetres, x right, y forward, z up.
"""
import math
import multiprocessing

LEVER_BOX = ((-6.0, 39.9, 42.7), (6.0, 51.8, 58.3))     # manual lever and gaiter
PIVOT = (0.0, 45.8, 33.5)
TRAVEL = 26                                             # degrees from P to 1
TOP = 43.47                                             # console surface
SUEDE, PLASTIC, BLACK, WHITE, CHROME = (
    "cs_suede_inst", "mi_plastic_matte", "mi_plastic_matte_black",
    "mi_plastic_matte_white", "fixtureopaque_chrome_001")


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


def swing(degrees):
    """How far the lever moves at the console surface."""
    return (TOP + 1 - PIVOT[2]) * math.tan(math.radians(degrees))


def shape(name):
    """One mesh as (geometry, node)."""
    meshes, full = shape.work
    tris, out = meshes[name], []
    by_mat = {}
    for m, t in tris:
        by_mat.setdefault(full(m), []).extend(t)
    # Corners that agree in everything are written once: a small file, and fewer points for the game to move when the car bends.
    number, shared, faces = {}, [], {}
    three = lambda c: "%.5g %.5g %.5g" % tuple(c)
    two = lambda c: "%.5g %.5g" % tuple(c)
    for m, vs in by_mat.items():
        for v in vs:
            k = three(v[0]), three(v[1]), two(v[2][:2]), two(v[2][2:]) if len(v[2]) > 2 else "0 0"
            if k not in number:
                number[k] = len(shared)
                shared.append(k)
            faces.setdefault(m, []).append(number[k])
    out.append(f'<geometry id="{name}-lib" name="{name}Mesh"><mesh>')
    for src, k, axes in (("POSITION", 0, "XYZ"), ("Normal0", 1, "XYZ"), ("UV0", 2, "ST"), ("UV1", 3, "ST")):
        params = "".join(f'<param name="{a}" type="float"/>' for a in axes)
        out.append(f'<source id="{name}-{src}"><float_array id="{name}-{src}-array" count="{len(shared) * len(axes)}">'
                   f'{" ".join(v[k] for v in shared)}</float_array><technique_common><accessor source="#{name}-{src}-array" count="{len(shared)}" '
                   f'stride="{len(axes)}">{params}</accessor></technique_common></source>')
    out.append(f'<vertices id="{name}-VERTEX"><input semantic="POSITION" source="#{name}-POSITION"/></vertices>')
    for m, vs in faces.items():
        p = " ".join(f"{k} {k} {k} {k}" for k in vs)
        out.append(f'<triangles count="{len(vs) // 3}" material="{m}">'
                   f'<input semantic="VERTEX" offset="0" source="#{name}-VERTEX"/>'
                   f'<input semantic="NORMAL" offset="1" source="#{name}-Normal0"/>'
                   f'<input semantic="TEXCOORD" offset="2" set="0" source="#{name}-UV0"/>'
                   f'<input semantic="TEXCOORD" offset="3" set="0" source="#{name}-UV1"/><p>{p}</p></triangles>')
    out.append("</mesh></geometry>")
    binds = "".join(f'<instance_material symbol="{m}" target="#{m}"/>' for m in by_mat)
    node = (f'<node name="{name}" id="{name}" sid="{name}"><matrix sid="matrix">1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>'
                 f'<instance_geometry url="#{name}-lib"><bind_material><technique_common>{binds}</technique_common>'
                 f'</bind_material></instance_geometry></node>')
    return "\n".join(out), node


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
    shape.work = meshes, full
    with multiprocessing.get_context("fork").Pool(3) as pool:   # the copies see the meshes without a parcel
        made = dict(zip(sorted(meshes, key=lambda n: -len(meshes[n])), pool.map(shape, sorted(meshes, key=lambda n: -len(meshes[n])), 1)))
    out += [made[n][0] for n in meshes]
    nodes = [made[n][1] for n in meshes]
    out += ["</library_geometries>", '<library_visual_scenes><visual_scene id="scene" name="scene">', *nodes,
            "</visual_scene></library_visual_scenes>", '<scene><instance_visual_scene url="#scene"/></scene>', "</COLLADA>"]
    return "\n".join(out) + "\n"
