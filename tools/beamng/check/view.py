"""Pictures of the finished mod, without the game.

    python3 view.py mod.zip picture.png [-c columns] [-s 900x600] job job ...

A job is  car|eye|at|angle|options , all lengths in metres, x to the car's left, y to the rear:
    "sturm|3.4,-4.4,1.7|0,-0.6,0.65|36|open=door_fl,boot hide=seat on=highbeam_filament studio=grey"
The menu pictures of the cars:  python3 view.py mod.zip folder --menu [car ...]
Needs numpy, Pillow, moderngl and a software OpenGL (Mesa).
"""
import argparse
import math
import pickle
import re
import sys

import moderngl
import numpy as np
from PIL import Image

from car import Car, Mod

VERTEX = """
#version 330
in vec3 p; in vec3 n; in vec4 t; uniform mat4 vp; uniform mat4 lit; uniform bool second; out vec3 P; out vec3 N; out vec2 T; out vec2 T2; out vec4 L;
void main(){P=p;N=n;T=vec2(t.x,1.-t.y);T2=second?vec2(t.z,1.-t.w):T;L=lit*vec4(p,1);gl_Position=vp*vec4(p,1);}
"""
SHADOW = ("#version 330\nin vec3 p; in vec4 t; uniform mat4 vp; uniform bool second; out vec2 T; void main(){T=second?vec2(t.z,1.-t.w):vec2(t.x,1.-t.y);gl_Position=vp*vec4(p,1);}",
          "#version 330\nin vec2 T; uniform sampler2D om; uniform float cut; void main(){if(cut>0&&texture(om,T).r<cut)discard;}")
FRAGMENT = """
#version 330
in vec3 P; in vec3 N; in vec2 T; in vec2 T2; in vec4 L; out vec4 O;
uniform vec3 eye, base, glow; uniform float rough, metal, coat, alpha, cut, bump, night, dim; uniform vec4 has; uniform bool soft;
uniform sampler2D cm, nm, rm, om; uniform sampler2DShadow sh;
const vec3 S=normalize(vec3(.45,-.55,.75));
vec3 lin(vec3 c){return pow(c,vec3(2.2));}
vec3 sky(vec3 d,float r){                                       // a bright hall: floor, wall, ceiling lights
  float h=d.z; float k=.03+r*.55;
  vec3 c=mix(vec3(.20,.20,.205),vec3(.52,.56,.62),smoothstep(-k,k,h));
  c=mix(c,vec3(.95,.97,1.),smoothstep(.25-k,.75+k,h)*.65);
  float w=smoothstep(.62-k,.62+k,h)*(1.-smoothstep(.90-k,.90+k,h));
  return c*dim+vec3(1.25)*w*(1.-r*.75);}
float ggx(float nh,float r){float a=r*r;a*=a;float d=nh*nh*(a-1.)+1.;return a/(3.1416*d*d);}
void main(){
  float a=alpha; vec4 tex=vec4(1);
  if(has.x>0){tex=texture(cm,T);} if(has.w>0){float o=texture(om,T2).r; if(cut>0){if(o<cut)discard;}else a*=o;} else if(has.x>0){if(cut>0){if(tex.a<cut)discard;}else if(soft)a*=tex.a;}
  vec3 c=base*(has.x>0?lin(tex.rgb):vec3(1)); float r=clamp(rough*(has.z>0?texture(rm,T).g:1.),.03,1.);
  vec3 n=normalize(N), v=normalize(eye-P); if(dot(n,v)<0)n=-n;
  vec3 flat_=n;
  if(has.y>0){vec3 q1=dFdx(P),q2=dFdy(P);vec2 s1=dFdx(T),s2=dFdy(T);vec3 q2p=cross(q2,n),q1p=cross(n,q1);
    vec3 tt=q2p*s1.x+q1p*s2.x,bb=q2p*s1.y+q1p*s2.y;float m=max(dot(tt,tt),dot(bb,bb));
    if(m>0){float k=inversesqrt(m);vec3 x=texture(nm,T).rgb*2.-1.;x.xy*=bump;x.z=sqrt(max(1.-dot(x.xy,x.xy),.05));n=normalize(tt*k*x.x+bb*k*x.y+n*x.z);}}
  float nv=max(dot(n,v),.02); vec3 f0=mix(vec3(.04),c,metal);
  vec3 q=L.xyz*.5+.5; float s=0; for(int i=-1;i<2;i++)for(int j=-1;j<2;j++)s+=texture(sh,vec3(q.xy+vec2(i,j)/2048.,q.z-.0012)); s/=9.;
  float nl=max(dot(n,S),0)*s; vec3 h=normalize(S+v);
  vec3 F=f0+(max(vec3(1.-r),f0)-f0)*pow(1.-nv,5.);
  vec3 amb=mix(vec3(.30,.30,.31),vec3(.62,.65,.70),n.z*.5+.5)*(.62+.38*s)*mix(1.,dim,.55);
  vec3 col=(1.-metal)*c*(amb*.75+nl*1.35)+sky(reflect(-v,n),r)*F*(.55+.45*s)+min(ggx(max(dot(n,h),0),max(r,.12)),30.)*F*nl*.25;
  if(coat>0){float cf=.04+.96*pow(1.-max(dot(flat_,v),0),5.);col=col*(1.-cf)+sky(reflect(-v,flat_),.02)*cf;}
  col*=mix(1.,.06,night); col+=glow;
  col=col*(2.51*col+.03)/(col*(2.43*col+.59)+.14); O=vec4(pow(clamp(col,0,1),vec3(1/2.2)),a);}
"""

# The studio: a backdrop that depends on the height in the picture alone, and a floor of the same colour that takes shadows.
WALL = """
#version 330
in vec2 q; out vec2 s; void main(){s=q;gl_Position=vec4(q,.999999,1);}
""", """
#version 330
in vec2 s; out vec4 O; uniform vec3 high, low; void main(){O=vec4(mix(low,high,smoothstep(-.75,.95,s.y)),1);}
"""
FLOOR = """
#version 330
in vec3 p; uniform mat4 vp; uniform mat4 lit; uniform float wide; out vec4 C; out vec4 L; out vec2 F; void main(){F=vec2(p.x/6./wide+.5,p.y/9./wide+.5);L=lit*vec4(p,1);C=vp*vec4(p,1);gl_Position=C;}
""", """
#version 330
in vec4 C; in vec4 L; in vec2 F; out vec4 O; uniform vec3 high, low; uniform float mirror; uniform sampler2D near; uniform sampler2DShadow sh;
void main(){
  vec3 q=L.xyz*.5+.5; float s=0; for(int i=-4;i<5;i++)for(int j=-4;j<5;j++)s+=texture(sh,vec3(q.xy+vec2(i,j)*2.2/2048.,q.z-.002)); s/=81.;
  if(any(greaterThan(abs(q.xy-.5),vec2(.49))))s=1.;
  float a=any(greaterThan(abs(F-.5),vec2(.5)))?1.:1.-texture(near,F).r;
  O=vec4(mix(low,high,smoothstep(-.75,.95,C.y/C.w))*(.62+.38*s)*a,1.-mirror*a);}
"""
STUDIOS = {"grey": ((.34, .34, .35), (.93, .93, .93)), "slate": ((.115, .118, .125), (.30, .305, .315)), "dark": ((.035, .036, .04), (.20, .205, .22)), "warm": ((.42, .36, .30), (.90, .86, .80)), "blue": ((.10, .14, .22), (.62, .68, .76))}


def look(eye, at, up=(0, 0, 1)):
    f = np.subtract(at, eye).astype(float)
    f /= np.linalg.norm(f)
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    m = np.eye(4)
    m[:3, :3] = r, np.cross(r, f), -f
    m[:3, 3] = -m[:3, :3] @ np.array(eye, float)
    return m


def lens(fov, aspect, near=0.03, far=60):
    t = 1 / math.tan(math.radians(fov) / 2)
    return np.array([[t / aspect, 0, 0, 0], [0, t, 0, 0], [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)], [0, 0, -1, 0]])


def skin(p, n, rest, now, near=10):
    """Points of a flexbody after its nodes have moved. Every point follows the closest node and two more that stand well apart from it."""
    from scipy.spatial import cKDTree
    spot, back = np.unique(np.round(p, 5), axis=0, return_inverse=True)
    many = min(near, len(rest))
    if many < 3:
        return p + (now - rest).mean(0), n
    order = cKDTree(rest).query(spot, many)[1]
    a, b = rest[order[:, 0]], rest[order[:, 1]]
    first = b - a
    pick, best = order[:, 2].copy(), np.zeros(len(spot))
    for k in range(2, many):
        other = rest[order[:, k]] - a
        sine = np.linalg.norm(np.cross(first, other), axis=1) / (np.linalg.norm(first, axis=1) * np.linalg.norm(other, axis=1) + 1e-9)
        better = (best < .5) & (sine > best + .05)
        pick[better], best[better] = order[better, k], sine[better]
    def axes(at):
        o = at[order[:, 0]]
        x, y = at[order[:, 1]] - o, at[pick] - o
        z = np.cross(x, y)
        return o, np.stack([x, y, z / (np.linalg.norm(z, axis=1, keepdims=True) + 1e-9)], 2)
    (o0, m0), (o1, m1) = axes(rest), axes(now)
    flat = best < 1e-3
    m0[flat], m1[flat] = np.eye(3), np.eye(3)
    change = m1 @ np.linalg.inv(m0)
    back = back.ravel()
    return (np.einsum("nij,nj->ni", change, spot - o0) + o1)[back], np.einsum("nij,nj->ni", change[back], n)


class Studio:
    def __init__(self, mod, size):
        self.mod, self.size, self.moved = mod, size, {}
        self.gl = moderngl.create_standalone_context(backend="egl")
        self.prog = self.gl.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
        self.dark = self.gl.program(vertex_shader=SHADOW[0], fragment_shader=SHADOW[1])
        self.wall, self.floor = (self.gl.program(vertex_shader=v, fragment_shader=f) for v, f in (WALL, FLOOR))
        self.parts, self.mats, self.meshes = mod.parts(), mod.materials(), mod.meshes()
        self.textures, self.files = {}, {}
        for n in mod.names:
            if n.lower().endswith((".dds", ".png")):
                self.files[n.split("/")[-1].lower()] = n
        self.shadow = self.gl.depth_texture((2048, 2048))
        self.shadow.compare_func = "<="
        self.shade = self.gl.framebuffer(depth_attachment=self.shadow)
        self.many = self.gl.framebuffer([self.gl.renderbuffer(size, 4, samples=4)], self.gl.depth_renderbuffer(size, samples=4))
        self.one = self.gl.framebuffer([self.gl.renderbuffer(size, 4)])

    def texture(self, name):
        name = name.split("/")[-1].lower()
        if name not in self.textures:
            got = None
            if name in self.files:
                def work(data):
                    import io
                    im = Image.open(io.BytesIO(data))
                    im = im.convert("RGBA")
                    limit = 4096 if "stamp" in name else 1024
                    if max(im.size) > limit:
                        im = im.resize((min(im.width, limit), min(im.height, limit)), Image.BOX)
                    return im.size, im.tobytes()
                size, data = self.mod.cached(self.files[name], work)
                got = self.gl.texture(size, 4, data)
                got.build_mipmaps()
                got.anisotropy = 8
            self.textures[name] = got
        return self.textures[name]

    def material(self, name, car, on):
        name = next((full for full in (f"{name}.{slot}.{skin}" for slot, skin in car.skins.items()) if full in self.mats), name)
        k, row = 0, self.lamps.get(name)
        if row:
            total = sum(on.get(f, 0) * w for f, w in row["simpleFunction"].items()) if isinstance(row["simpleFunction"], dict) else on.get(row["simpleFunction"], 0)
            k = min(1, total)
            name = row.get("on_intense", row["on"]) if k > 0.5 else row["on"] if k > 0 else row["off"]
        m = self.mats.get(name, {})
        s = (m.get("Stages") or [{}])[0]
        colour = s.get("diffuseColor", [.5, .5, .5, 1])
        d = {"base": [c ** 2.2 for c in colour[:3]], "rough": s.get("roughnessFactor", .5), "metal": s.get("metallicFactor", 0), "coat": 0, "alpha": 1.0,
             "cut": 0.0, "bump": s.get("normalMapStrength", 1), "glow": [c * k for c in s.get("emissiveFactor", [0, 0, 0])[:3]],
             "cm": s.get("diffuseMap"), "nm": s.get("normalMap"), "rm": s.get("roughnessMap"), "om": s.get("opacityMap"), "clear": bool(m.get("translucent")), "second": bool(s.get("opacityMapUseUV")), "missing": not m}
        if s.get("instanceDiffuse"):
            p = car.pc["paints"][1 if "second" in s.get("colorPaletteMap", "") else 0] if car.pc.get("paints") else {"baseColor": [.42, .44, .47, 1], "metallic": .7, "roughness": .35}
            d |= {"base": p["baseColor"][:3], "metal": p["metallic"], "rough": max(p["roughness"], .2), "coat": 1}
        for key in ("cm", "nm"):
            if d[key] and "camso_col_" in d[key]:
                d[key] = None
        if d["clear"]:
            d["alpha"] = s.get("opacityFactor", colour[3] if len(colour) > 3 else 1)
        if m.get("alphaTest") and not d["clear"]:
            d["cut"] = max(m.get("alphaRef", 127) / 255 - .5, .5) if "stamp" in (d["om"] or "") else m.get("alphaRef", 127) / 255
        elif d["om"] and "stamp" in d["om"]:
            d["cut"] = .5
        if re.search(r"cp_windows|scharf_glass_(rear|door|side|quarter|windscreen)", name):
            d["alpha"] = .16
        return d

    def gather(self, car, opened, hide, on, positions=None):
        """Triangles of the car: [(material, p, n, t)], panels swung open."""
        swing = {}
        table = self.mod.zip.read(next(n for n in self.mod.names if n.endswith("scharfPanels.lua"))).decode()
        for g in opened:
            i, j = f"scharf_{g}_x", f"scharf_{g}_y"
            if g == "boot" and "scharf_tail_ra0r" in car.nodes:
                angle = float(re.search(r"local TAILGATE = \{\s*boot = \{angle = (\d+)", table)[1])
            else:
                angle = float(re.search(rf"\b{g} = \{{angle = (\d+)", table)[1])
            a, b = np.array(car.nodes[i]), np.array(car.nodes[j])
            axis = (b - a) / np.linalg.norm(b - a)
            mid = np.mean([car.nodes[n] for n in car.group[f"scharf_{g}"]], axis=0)

            def rotation(deg):
                r, k = math.radians(deg), np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
                return np.eye(3) + math.sin(r) * k + (1 - math.cos(r)) * k @ k
            far = lambda deg: rotation(deg) @ (mid - a) + a
            out = (lambda q: abs(q[0])) if g.startswith("door") else (lambda q: q[2])
            m = rotation(angle if out(far(angle)) > out(far(-angle)) else -angle)
            swing[f"scharf_{g}"] = (m, a - m @ a)
        owner = {n: g for g in swing for n in car.group[g]}
        if swing:                                       # what is fastened to a panel only swings with it
            tied = {}
            for _, r, _ in car.table("beams"):
                a, b = r.get("id1"), r.get("id2")
                for p, q in ((a, b), (b, a)):
                    if p not in owner:
                        tied.setdefault(p, set()).add(q)
            for g, ns in car.group.items():
                ends = set().union(*(tied.get(n, ()) for n in ns)) - set(ns)
                on = {owner.get(e) for e in ends}
                if len(on) == 1 and None not in on:
                    owner |= {n: g2 for g2 in on for n in ns}
                    swing[g] = swing[next(iter(on))]
        everything = [(mesh, gs, m, o.get("mesh")) for mesh, gs, m, o in car.flexbodies()]
        for mesh, ref, m, func, row, _ in car.props():
            value = self.moved.get(func)
            if value is not None:                           # a prop away from its rest: set=function:value
                way = row.get("rotation") or {}
                lo, hi = sorted((float(row.get("min", 0)), float(row.get("max", 0))))
                value = max(lo, min(hi, value))
                turn = np.eye(3)
                for axis, k in (("x", 0), ("y", 1), ("z", 2)):
                    a = math.radians(float(way.get(axis, 0)) * value)
                    i, j = (k + 1) % 3, (k + 2) % 3
                    r = np.eye(3)
                    r[i, i], r[i, j], r[j, i], r[j, j] = math.cos(a), -math.sin(a), math.sin(a), math.cos(a)
                    turn = r @ turn
                m = np.hstack([m[:, :3] @ turn, m[:, 3:]])
            everything.append((mesh, [ref], m, func))
        out = []
        bent = np.array([positions["at"][k] for k in car.nodes]) if positions else None
        rest, index = (np.array(list(car.nodes.values())), {k: i for i, k in enumerate(car.nodes)}) if positions else (None, None)
        if positions:                                       # props stand on three nodes
            now = type("", (), {})()
            now.nodes, now.used, now.all = dict(zip(car.nodes, bent)), car.used, car.all
            moved = iter([m for _, _, m, *_ in Car.props(now)])
            everything = [(mesh, gs, next(moved) if isinstance(m, np.ndarray) and len(gs) == 1 and gs[0] in car.nodes else m, f) for mesh, gs, m, f in everything]
        for mesh, gs, m, _ in everything:
            if mesh not in self.meshes or hide and re.search(hide, mesh):
                continue
            g = next((g for g in gs if g in swing), None) or next((owner[x] for x in gs if x in owner), None)
            if not g and any(re.search(rf"_{s[7:]}(_|$)", x) for s in swing for x in gs):
                g = next(s for s in swing if any(re.search(rf"_{s[7:]}(_|$)", x) for x in gs))
            for mat, p, n, t in self.meshes[mesh]:
                p = p @ m[:, :3].T + m[:, 3]
                n = n @ m[:, :3].T
                own = [index[k] for g2 in gs for k in car.group.get(g2, ())] if positions and not (len(gs) == 1 and gs[0] in car.nodes) else None
                if own:
                    p, n = skin(p, n, rest[own], bent[own])
                elif g:
                    r, o = swing[g]
                    p, n = p @ r.T + o, n @ r.T
                out.append((mat, p, n, t))
        return out

    def shoot(self, key, eye, at, fov, opened=(), hide=None, on=None, night=0.0, override=None, studio=None, also=(), bent=None, set=None):
        """also: more cars as (key, metres to the left, metres to the rear, degrees)"""
        on, self.moved = on or {}, set or {}
        by, sorts = {}, {}
        for i, (name, dx, dy, turned) in enumerate(((key, 0, 0, 0), *also)):
            car = Car(self.mod, name, self.parts, override if not i else None)
            self.lamps = car.glow()
            c, s = math.cos(math.radians(turned)), math.sin(math.radians(turned))
            spin = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
            for mat, p, n, t in self.gather(car, opened if not i else (), hide, on, bent if not i else None):
                if (i, mat) not in sorts:
                    sorts[i, mat] = self.material(mat, car, on)
                by.setdefault((i, mat), []).append(np.hstack([p @ spin + (dx, dy, 0), n @ spin, t]).astype("f4"))
        gl, w, h = self.gl, *self.size
        batches = []
        size = 2.9 + 1.02 * max([math.hypot(a[1], a[2]) for a in also], default=0)
        ground = min(c[:, 2].min() for (_, m), cs in by.items() if "tyre" in m for c in cs)
        blot = self.contact(by, ground, size / 2.9) if studio else None
        for (i, mat), chunks in by.items():
            data = np.concatenate(chunks)
            m = sorts[i, mat]
            if m["missing"] and self.mod.uid in mat:
                print("no material", mat)
            buf = gl.buffer(data.tobytes())
            batches.append((m, gl.vertex_array(self.prog, [(buf, "3f 3f 4f", "p", "n", "t")]),
                            gl.vertex_array(self.dark, [(buf, "3f 12x 4f", "p", "t")]), np.linalg.norm(data[:, :3].mean(0) - eye), buf))
        batches.sort(key=lambda b: (b[0]["clear"], -b[3] if b[0]["clear"] else 0))
        lit = np.diag([1 / size, 1 / size, -1 / 6, 1]) @ look(np.array([.45, -.55, .75]) * 6 / 1.03, (0, 0, .5))
        lit[2, 3] -= 0
        lit[2] = (np.array([0, 0, -1 / 6 / (size / 2.9), -1]) @ look(np.array([.45, -.55, .75]) * 6 / 1.03, (0, 0, .5)))
        self.shade.use()
        self.shade.clear(depth=1)
        gl.enable(moderngl.DEPTH_TEST)
        gl.disable(moderngl.BLEND)
        self.dark["vp"].write(lit.T.astype("f4").tobytes())
        for m, _, vao, *_ in batches:
            if not m["clear"]:
                om = m["om"] and self.texture(m["om"])
                self.dark["cut"], self.dark["second"] = m["cut"] if om else 0, m["second"]
                om and om.use(3)
                vao.render()
        self.many.use()
        self.many.clear(*((.72, .76, .82) if not night else (.02, .022, .028)), 1, depth=1)
        gl.enable(moderngl.BLEND)
        gl.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA, moderngl.ONE, moderngl.ONE
        P = self.prog
        P["vp"].write((lens(fov, w / h) @ look(eye, at)).T.astype("f4").tobytes())
        P["lit"].write(lit.T.astype("f4").tobytes())
        P["eye"], P["night"], P["dim"] = tuple(eye), night, {"dark": .30, "blue": .6}.get(studio, 1.0)
        for k, u in (("cm", 0), ("nm", 1), ("rm", 2), ("om", 3), ("sh", 4)):
            P[k] = u
        self.shadow.use(4)
        if studio:
            top, low = STUDIOS[studio]
            P["vp"].write((lens(fov, w / h) @ look(eye, at) @ np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, -1, 2 * ground], [0, 0, 0, 1]])).T.astype("f4").tobytes())
            square = gl.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4").tobytes())
            wall = gl.vertex_array(self.wall, [(square, "2f", "q")])
            flat = gl.buffer(np.array([[x, y, ground] for x, y in ((-30, -30), (30, -30), (-30, 30), (30, 30))], "f4").tobytes())
            floor = gl.vertex_array(self.floor, [(flat, "3f", "p")])
            for q in (self.wall, self.floor):
                q["high"], q["low"] = top, low
            self.many.depth_mask = False
            wall.render(moderngl.TRIANGLE_STRIP)
            self.many.depth_mask = True
            self.draw(batches)                              # upside down under the floor
            self.floor["vp"].write((lens(fov, w / h) @ look(eye, at)).T.astype("f4").tobytes())
            self.floor["lit"].write(lit.T.astype("f4").tobytes())
            self.floor["mirror"], self.floor["near"], self.floor["sh"] = .13, 5, 4
            self.floor["wide"] = size / 2.9
            blot.use(5)
            floor.render(moderngl.TRIANGLE_STRIP)
            P["vp"].write((lens(fov, w / h) @ look(eye, at)).T.astype("f4").tobytes())
        self.draw(batches)
        gl.copy_framebuffer(self.one, self.many)
        im = Image.frombytes("RGB", self.size, self.one.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM)
        for _, a, b, _, buf in batches:
            a.release(), b.release(), buf.release()
        return im

    def contact(self, by, ground, wide):
        """How dark the floor is close under the car: what hangs low, smeared."""
        from scipy.ndimage import gaussian_filter
        p = np.concatenate([c[:, :3] for m, cs in by.items() for c in cs])
        p = np.concatenate([p, (p[0::3] + p[1::3] + p[2::3]) / 3])
        out = np.zeros((288, 192))
        for reach, blur, dark in ((.05, 1.6, .75), (.45, 7, .62)):
            q = p[p[:, 2] < ground + reach]
            hit, _, _ = np.histogram2d(q[:, 1], q[:, 0], (288, 192), ((-4.5 * wide, 4.5 * wide), (-3 * wide, 3 * wide)))
            out = 1 - (1 - out) * (1 - dark * np.clip(gaussian_filter(gaussian_filter((hit > 0).astype(float), 1.2) > .12, blur / wide, output=float) * 1.25, 0, 1))
        tex = self.gl.texture((192, 288), 1, (out * 255).astype("u1").tobytes(), alignment=1)
        tex.repeat_x = tex.repeat_y = False
        return tex

    def draw(self, batches):
        P = self.prog
        for m, vao, *_ in batches:
            maps = [m[k] and self.texture(m[k]) for k in ("cm", "nm", "rm", "om")]
            for i, x in enumerate(maps):
                x and x.use(i)
            P["second"], P["soft"] = m["second"], m["clear"]
            P["has"] = tuple(float(bool(x)) for x in maps)
            for k in ("base", "glow"):
                P[k] = tuple(float(c) for c in m[k])
            for k in ("rough", "metal", "coat", "alpha", "cut", "bump"):
                P[k] = float(m[k])
            self.many.depth_mask = not m["clear"]
            (self.gl.enable if not m.get("ds") else self.gl.disable)(moderngl.CULL_FACE)
            self.gl.front_face="ccw"
            vao.render()
        self.gl.disable(moderngl.CULL_FACE)
        self.many.depth_mask = True


def options(text):
    out = {}
    for word in text.split():
        k, _, v = word.partition("=")
        if k == "open":
            out["opened"] = v.split(",")
        elif k == "on":
            out["on"] = {n.split(":")[0]: float((n + ":1").split(":")[1]) for n in v.split(",")}
        elif k == "set":                                # a moving part: set=scharf_glass_fl:1
            out["set"] = {n.split(":")[0]: float(n.split(":")[1]) for n in v.split(",")}
        elif k == "with":                               # another part: with=slot:part
            out["override"] = dict(p.split(":") for p in v.split(","))
        elif k == "also":                               # also=273tb:3.1:0.5:0,... : key, metres left, metres back, degrees
            out["also"] = [(q[0], *map(float, q[1:])) for q in (p.split(":") for p in v.split(","))]
        elif k == "bent":                               # bent=file.pickle or bent=file.pickle,2 : a result of crash.py
            f, _, which = v.partition(",")
            got = pickle.load(open(f, "rb"))
            out["bent"] = got if "at" in got else list(got.values())[int(which or 0)]
        elif k == "night":
            out["night"] = float(v or 1)
        else:
            out[k] = v
    return out


def menu(mod, folder, keys):
    """The pictures of the vehicle menu, drawn four times as large and shrunk."""
    studio = Studio(mod, (2000, 1124))
    for key in keys or [{mod.uid: "base"}.get(n, n.removeprefix(f"{mod.uid}_")) for n in mod.configs]:
        eye, at, fov = (-4.55, -5.55, 1.62), (-0.05, -0.12, 0.93), 24      # the front points to the right, like the game's own cars
        if key.endswith("tb"):
            eye, at, fov = (4.6, 5.6, 1.9), (0.02, 0.05, 0.95), 24
        studio.shoot("" if key == "base" else key, eye, at, fov, studio="slate").resize((500, 281), Image.LANCZOS).save(f"{folder}/menu_{key or 'base'}.png", optimize=True)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("mod"), a.add_argument("out"), a.add_argument("jobs", nargs="*")
    a.add_argument("-c", type=int, default=2), a.add_argument("-s", default="900x600"), a.add_argument("--menu", action="store_true")
    a = a.parse_args()
    if a.menu:
        return menu(Mod(a.mod), a.out, a.jobs)
    size = tuple(map(int, a.s.split("x")))
    studio, shots = Studio(Mod(a.mod), size), []
    for job in a.jobs:
        key, eye, at, fov, more = (job + "||||").split("|")[:5]
        shots.append(studio.shoot(key, tuple(map(float, eye.split(","))), tuple(map(float, at.split(","))), float(fov or 36), **options(more)))
    cols = min(a.c, len(shots))
    sheet = Image.new("RGB", (cols * size[0], -(-len(shots) // cols) * size[1]))
    for i, im in enumerate(shots):
        sheet.paste(im, (i % cols * size[0], i // cols * size[1]))
    sheet.save(a.out)


if __name__ == "__main__":
    main()
