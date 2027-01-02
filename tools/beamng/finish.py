"""What the 200B still lacked: headliner, courtesy light, plate lights, chrome, window
trim, windows that go down and shatter, bumpers that come off, gas struts, boot kit.

Boxes and points are in the body mesh's coordinates (centimetres, x right, y forward, z up).
"""
import math
import re

import panels
import solid
from selector import Shape
from vectors import cross, dot, turned, unit

STRAY = ((-34.5, -43.5, 88.0), (-11.0, -26.0, 113.0))       # a loose cylinder behind the driver's headrest
GLASS = "cp_windows"
CHROME = "chromefixture"
BUMPER_FRONT, BUMPER_REAR = 186.0, -182.0                   # where the bumpers end at the wheel arches

# The door glass turns around a far axis along the car, like curved glass in its guides:
# it slides into the door and stands upright there. Degrees when open; the rear ones stop half way.
# Fitted to the doors: behind the window frame, and clear of the outer skin and the door pocket all the way.
GLASS_RADIUS = {"f": 150, "r": 200}
GLASS_TILT = {"f": 0, "r": 1}                               # degrees, bulges the path outwards
GLASS_TRAVEL = {"f": 17.0, "r": 6.0}
GLASS_LEAN = {"f": 0.0, "r": 0.12}                          # moves it forward on the way down, clear of the door's rear edge

# Gas struts: (body end, panel end when closed), x for one side.
STRUTS = {"bonnet": ((50, 106, 52), (50, 140, 70)), "boot": ((62, -219, 47), (62, -205, 75.5)), "tailgate": ((56.5, -221.5, 81), (49.0, -213.5, 102))}

DOME = {"front": (1.0, 20.0, 115.5), "rear": (4.8, -84.0, 117.0)}
FAN = (-0.9, 171.6, 34.5)                                   # ahead of the engine, on the water pump
PLATE_LAMPS = 12.0                                          # sideways from the middle


def centre(t):
    return tuple(sum(p[i] for p, _, _ in t) / 3 for i in range(3))


def split(tris, test):
    """(those that pass, the rest)"""
    out = ([], [])
    for t in tris:
        out[not test(t)].append(t)
    return out


class Looks:
    """Materials of this module."""

    def __init__(self, uid, glow):
        def cloth(name, tint, rough, base="mi_plastic_matte_black"):
            return glow.plain(name, base, diffuseMap=f"scharf_{name}_d.dds", normalMap=f"scharf_{name}_n.dds",
                              diffuseColor=[*tint, 1], roughnessFactor=rough, metallicFactor=0)
        self.headliner = cloth("headliner", (0.50, 0.43, 0.34), 0.95)
        self.carpet = cloth("carpet", (0.072, 0.067, 0.064), 0.95)
        self.trunk = glow.plain("trunk", "mi_plastic_matte_black", diffuseMap="scharf_carpet_d.dds", normalMap="scharf_carpet_n.dds", diffuseColor=[0.105, 0.102, 0.098, 1], roughnessFactor=0.95, metallicFactor=0)
        self.mat = glow.plain("mat", "mi_plastic_matte_black", diffuseMap="scharf_carpet_d.dds", normalMap="scharf_carpet_n.dds", diffuseColor=[0.25, 0.225, 0.21, 1], roughnessFactor=0.95, metallicFactor=0)
        self.zinc = glow.plain("zinc", diffuseColor=[0.34, 0.34, 0.345, 1], roughnessFactor=0.38, metallicFactor=0.35)
        self.gap = glow.plain("gap", diffuseColor=[0.012, 0.012, 0.013, 1], roughnessFactor=0.85)
        self.hinge = glow.plain("hinge", diffuseColor=[0.060, 0.060, 0.062, 1], roughnessFactor=0.45)
        self.reflector = glow.plain("reflector", diffuseColor=[0.55, 0.012, 0.010, 1], roughnessFactor=0.12)
        self.quilt = cloth("quilt", (0.040, 0.040, 0.042), 0.9)
        self.fins = cloth("fins", (0.05, 0.05, 0.052), 0.55)
        self.vinyl = glow.plain("vinyl", normalMap="scharf_grain_n.dds", diffuseColor=[0.030, 0.030, 0.031, 1], roughnessFactor=0.55)
        self.belt = cloth("belt", (0.028, 0.028, 0.029), 0.8)
        # The steering wheel: burgundy leather like the console, sewn with thread in the colour of the seats.
        self.rim = glow.plain("rim_leather", "rb_rk_alcantara_master", diffuseMap="scharf_nappa_d.dds", normalMap="scharf_nappa_n.dds", roughnessFactor=0.42)
        # Finer leather for what hands touch: wheel, knob, console, armrests, door trim. The gaiter is softer and black.
        self.nappa = glow.plain("nappa", "rb_rk_alcantara_master", diffuseMap="scharf_nappa_d.dds", normalMap="scharf_nappa_n.dds", roughnessFactor=0.46)
        self.boot = glow.plain("gaiter", diffuseMap="scharf_nappa_d.dds", normalMap="scharf_nappa_n.dds", diffuseColor=[0.13, 0.13, 0.135, 1], roughnessFactor=0.55)
        self.satin = glow.plain("satin", diffuseColor=[0.022, 0.022, 0.023, 1], roughnessFactor=0.33)
        self.rubber = glow.plain("rubber", diffuseColor=[0.034, 0.034, 0.035, 1], roughnessFactor=0.70)
        self.tray = glow.plain("tray", diffuseColor=[0.46, 0.46, 0.47, 1], roughnessFactor=0.30, metallicFactor=1)
        self.arm = glow.plain("arm", diffuseColor=[0.075, 0.075, 0.078, 1], roughnessFactor=0.42)
        # Dashboard and trim: grained hide in the colour of the seats.
        self.hide = glow.plain("hide", "cs_suede_inst", diffuseMap="scharf_leather_d.dds", normalMap="scharf_leather_n.dds",
                               diffuseColor=[0.66, 0.385, 0.28, 1], roughnessFactor=0.50)
        self.suede = glow.plain("suede", "cs_suede_inst", diffuseMap="scharf_velour_d.dds", normalMap="scharf_velour_n.dds", roughnessFactor=0.92)
        self.check = glow.plain("check", "cs_cloth_lines_inst", diffuseMap="scharf_pepita_d.dds", normalMap="scharf_pepita_n.dds", normalMapStrength=1, metallicFactor=0,
                                useAnisotropic=True, roughnessFactor=0.90)
        self.thread = glow.plain("thread", diffuseColor=[0.50, 0.32, 0.23, 1], roughnessFactor=0.85)
        self.shift = glow.plain("shift_cap", diffuseMap="scharf_shift_d.dds", normalMap="scharf_shift_n.dds", diffuseColor=[1, 1, 1, 1], roughnessFactor=0.28)
        self.seam = glow.plain("seam", diffuseColor=[0.20, 0.045, 0.045, 1], roughnessFactor=0.8)
        self.foam = glow.plain("foam", diffuseColor=[0.020, 0.020, 0.021, 1], roughnessFactor=0.62)
        self.fan = glow.plain("fan", diffuseColor=[0.52, 0.49, 0.38, 1], roughnessFactor=0.5)
        self.print = glow.plain("print", diffuseColor=[0.34, 0.34, 0.34, 1], roughnessFactor=0.6)
        self.chrome = glow.plain("chrome", CHROME, diffuseColor=[0.80, 0.80, 0.80, 1], roughnessFactor=0.08, metallicFactor=1)
        self.dark = glow.plain("gloss_black", diffuseColor=[0.012, 0.012, 0.013, 1], roughnessFactor=0.12)
        self.dome = glow.add("dome", "mi_plastic_matte_white", {"scharf_dome": 1}, [1, 0.80, 0.50])
        self.plate_lamp = glow.add("plate_lamp", "mi_plastic_matte_white", {"taillight_filament": 1}, [1, 0.78, 0.48])
        self.boot_lamp = glow.add("boot_lamp", "mi_plastic_matte_white", {"scharf_boot_light": 1}, [1, 0.80, 0.50])
        self.white = glow.plain("white", "mi_plastic_matte_white")
        self.red = glow.plain("red", diffuseColor=[0.42, 0.015, 0.012, 1], roughnessFactor=0.45)
        self.steel = glow.plain("steel", diffuseColor=[0.30, 0.30, 0.31, 1], roughnessFactor=0.35, metallicFactor=1)
        self.glass = {n: glow.plain(f"glass_{n}", GLASS) for n in ("windscreen", "rear", "door", "door_in")}
        self.glass_edge = glow.plain("glass_edge", diffuseColor=[0.10, 0.22, 0.18, 1], roughnessFactor=0.18)
        self.cracked = glow.plain("glass_cracked", GLASS, opacityMap="scharf_cracks_o.dds", opacityFactor=1,
                                  diffuseColor=[0.72, 0.78, 0.76, 1], roughnessFactor=0.35)
        self.film = lambda name, over, tint, thick, colour=None: glow.plain(name, GLASS, **({"diffuseMap": colour} if colour else {}), opacityMap=over, opacityFactor=thick, diffuseColor=[*tint, 1], roughnessFactor=0.95, metallicFactor=0)
        for m in (self.hide, self.suede, self.check, self.rim, self.nappa, self.boot):         # the export's own shine and shadows do not fit these
            for k in ("roughnessMap", "ambientOcclusionMap"):
                glow.new[m]["Stages"][0].pop(k, None)
        # Cut out altogether, like the openings in the body's paint: clear glass would still mirror the sky.
        self.gone = glow.plain("glass_gone", opacityMap="scharf_empty_o.dds", opacityFactor=0, diffuseColor=[0, 0, 0, 0], roughnessFactor=1, metallicFactor=0)
        glow.new[self.gone].update({"alphaTest": True, "alphaRef": 255, "castShadows": False})
        for m in (*self.glass.values(), self.cracked):
            stage = glow.new[m]["Stages"][0]
            stage.pop("opacityMapUseUV", None)              # the export's cut-out map, not needed on glass
            if m != self.cracked:
                stage.pop("opacityMap", None)
        glow.new[self.chrome].update({"doubleSided": True, "invertBackFaceNormals": True})
        # Repeat of the textures, in centimetres.
        self.repeat = {self.nappa: 12, self.boot: 12, self.hide: 18, self.suede: 18, self.headliner: 14, self.carpet: 12, self.trunk: 12, self.mat: 9, self.vinyl: 12, self.belt: 12, self.quilt: 40, self.fins: 16}

    def wrap(self, tris):
        """Texture coordinates for the drawn textures, projected along the main direction."""
        out = []
        for m, t in tris:
            size = self.repeat.get(m)
            if size:
                a, b, c = (p for p, _, _ in t)
                n = cross(panels.add(b, a, -1), panels.add(c, a, -1))
                i = max(range(3), key=lambda k: abs(n[k]))
                u, v = ((1, 2), (0, 2), (0, 1))[i]
                t = [(p, q, (p[u] / size, p[v] / size)) for p, q, _ in t]
            out.append((m, t))
        return out


# ---------------------------------------------------------------- before the shell is cut

def raised(body, rows):
    """The exported chrome strips lie flush in the sheet and flicker. They get a flank and a rounded face."""
    at = {v for r in rows for v in body.corners[r]}
    middle = sum(f(body.pos[v][2] for v in at) for f in (min, max)) / 2
    off = {v: body.pos[v][2] - middle for v in at}
    out = {}
    for r in rows:
        if all(abs(off[v]) > 0.12 for v in body.corners[r]):    # not the ridge behind the sheet
            a, b, c = (body.pos[v] for v in body.corners[r])
            n = cross(panels.add(b, a, -1), panels.add(c, a, -1))
            for v in body.corners[r]:
                out.setdefault(tuple(round(k, 1) for k in body.pos[v][:2]), []).append(n)
    way = {k: unit((sum(n[0] for n in ns), sum(n[1] for n in ns), 0)) for k, ns in out.items()}
    new = {}
    for v in at:
        w = way.get(tuple(round(k, 1) for k in body.pos[v][:2]))
        if w and abs(off[v]) > 0.12:
            edge = abs(off[v]) > 0.6
            new[v] = unit((*w[:2], math.copysign(1.1 if edge else 0.3, off[v])))
            body.pos[v] = panels.add(body.pos[v], w, 0.10 if edge else 0.36)
    for r in rows:
        idx = body.rows[r][2]
        for k in (0, 4, 8):
            if int(idx[k]) in new:
                body.nor.append(new[int(idx[k])])
                idx[k + 1] = str(len(body.nor) - 1)


def prepare(body, looks):
    """Remove the stray cylinder; give chrome strips and lamp glasses their own materials."""
    stray = body.part(*STRAY)
    if not 400 < len(stray) < 800:
        raise SystemExit(f"patch failed: stray cylinder {len(stray)}")
    count = {"chrome": 0, "dome": 0, "placeholder": 0, "pins": 0}
    for p in body.pieces:
        lo, hi = ([f(body.pos[v][k] for r in p for v in body.corners[r]) for k in range(3)] for f in (min, max))
        painted = [r for r in p if "m_carpaint" in body.rows[r][1]]
        outside = max(abs(lo[0]), abs(hi[0])) > 84 or lo[1] > 170 or hi[1] < -225
        strip = len(p) == 64 and hi[2] - lo[2] < 2.5
        recess = 1500 < len(p) < 1800 and hi[1] < -225
        # The export paints every chrome strip in the body colour.
        if recess:                                     # the surround, not the floor behind the plate
            painted = [r for r in painted if min(body.pos[v][1] for v in body.corners[r]) < -240.5]
        if outside and (strip or recess) and painted:
            body.tag(painted, looks.chrome)
            count["chrome"] += len(painted)
            if strip:
                raised(body, p)
        if lo[2] > 116 and max(abs(lo[0]), abs(hi[0])) < 10:
            glass = [r for r in p if GLASS in body.rows[r][1]]
            body.tag(glass, looks.dome)
            count["dome"] += len(glass)
            if glass and lo[1] > -20:                      # the front one is a switch
                body.dome = glass
        for r in p:
            if "worldgridmaterial" in body.rows[r][1]:
                body.tag([r], looks.chrome if abs(body.pos[body.corners[r][0]][0]) > 70 else looks.white)
                count["placeholder"] += 1
        # The rear doors' lock pins stand behind the window, outside the car. Into the door's top, as in the front.
        if hi[1] < -118 and hi[2] - lo[2] < 9 and hi[0] - lo[0] < 2 and abs(lo[0]) > 76 and "cs_suede" in body.rows[p[0]][1]:
            for v in {v for r in p for v in body.corners[r]}:
                body.pos[v] = panels.add(body.pos[v], (0, 14.5, -2.6))
            count["pins"] += 1
        # All four stood up in the seats' brown; they are black.
        if lo[2] > 66 and hi[2] < 90 and hi[2] - lo[2] < 9 and hi[0] - lo[0] < 2 and hi[1] - lo[1] < 2 and abs(lo[0]) > 74 and "cs_suede" in body.rows[p[0]][1]:
            body.tag(p, looks.vinyl)
            count["lock pins"] = count.get("lock pins", 0) + 1
        # Seat belts and the floor in front and behind the seats.
        size = [b - a for a, b in zip(lo, hi)]
        if len(p) in (100, 102) and size[0] < 6 and size[2] > 40 and all("plastic_matte_black" in body.rows[r][1] for r in p):
            body.tag(p, looks.belt)
            count["belt"] = count.get("belt", 0) + 1
        if len(p) == 1024 and size[1] > 200 and lo[2] < 20:
            body.tag(p, looks.carpet)
            count["floor"] = count.get("floor", 0) + 1
    if (count.get("belt"), count.get("floor")) != (5, 2) or count["chrome"] < 700 or count["dome"] < 200:
        raise SystemExit(f"patch failed: trim {count}")
    return count


def headliner(body, shell, looks):
    """Roof and pillars get a lining just inside the sheet metal."""
    out = []
    for r in shell:
        if "m_carpaint" not in body.rows[r][1] or r in body.gone:
            continue
        _, t = body.copy([r])[0]
        c = centre(t)
        if c[2] < 72 or not -190 < c[1] < 100 or c[1] > 87 - (c[2] - 77) * 0.9 or (c[1] < -148 and c[2] < 80) or (c[1] > 62 and c[2] < 86):
            continue
        away = unit((c[0], 0, c[2] - 88))
        if any(dot(n, away) < 0.25 and n[2] < 0.5 for _, n, _ in t):
            continue                                        # the folds of door and glass openings
        out.append((looks.headliner, [(panels.add(p, n, -(0.6 + 1.6 * min(1, max(0, (112 - p[2]) / 24)))), tuple(-k for k in n), (0, 0)) for p, n, _ in reversed(t)]))
    if len(out) < 100:
        raise SystemExit(f"patch failed: headliner {len(out)}")
    # As fine as the metal it lies behind, so that both bend alike: the roof is coarse, the pillars are not.
    roof = [t for t in out if min(p[2] for p, _, _ in t[1]) > 104]
    return roof + panels.fine([t for t in out if t not in roof], 6)


def screens(body, shell, looks):
    """Windscreen and rear window on their own, so that they can break."""
    out = {}
    for p in body._join([r for r in shell if GLASS in body.rows[r][1]], 2):
        x = [body.pos[v][0] for r in p for v in body.corners[r]]
        y = [body.pos[v][1] for r in p for v in body.corners[r]]
        if min(x) < -50 and max(x) > 50:
            name = "windscreen" if min(y) > 0 else "rear"
            out[name] = [(looks.glass[name], [(q, n, (q[0] / 150 + 0.5, (q[1] - min(y)) / (max(y) - min(y)))) for q, n, _ in t])
                         for _, t in body.take(p)]
    if set(out) != {"windscreen", "rear"}:
        raise SystemExit("patch failed: screens")
    return out


def bumpers(body, shell):
    """The black ends of the shell. Returns the two bumpers and what stays on the car."""
    rows = max((p for p in body._join([r for r in shell if "mp_plastic_inst" in body.rows[r][1]], 2)), key=len)
    ends = [r for r in rows if any(body.pos[v][1] > BUMPER_FRONT or body.pos[v][1] < BUMPER_REAR for v in body.corners[r])]
    front, rest = panels.clip(body.take(ends), lambda p: p[1] - BUMPER_FRONT)
    rear, rest = panels.clip(rest, lambda p: BUMPER_REAR - p[1])
    return {"bumper_f": front, "bumper_r": rear}, rest


# ---------------------------------------------------------------- new parts

def fan(looks, blades=7, radius=13.0):
    """Radiator fan with its coupling."""
    x, y, z = FAN
    ring = lambda r, d: [(x - r * math.cos(a), y + d, z + r * math.sin(a)) for a in (2 * math.pi * k / 28 for k in range(28))]
    out = solid.loft(looks.steel, [ring(r, d) for r, d in ((3.0, -4.5), (3.0, -1.6), (4.6, -1.5), (4.6, 0.6), (4.2, 0.9), (0, 1.0))])
    for i in range(blades):
        a = 2 * math.pi * i / blades
        along, across = (math.cos(a), 0, math.sin(a)), (-math.sin(a), 0, math.cos(a))
        rows = []
        for r in (4.3, 7, 10, radius):
            pitch, half = math.radians(38 - 1.6 * r), 2.0 + 0.09 * r
            rows.append([(x + r * along[0] + s * half * math.cos(pitch) * across[0], y + s * half * math.sin(pitch) - 0.25 * (1 - s * s), z + r * along[2] + s * half * math.cos(pitch) * across[2])
                         for s in (-1, -0.33, 0.33, 1)])
        out += solid.loft(looks.fan, rows, closed=False) + solid.loft(looks.fan, [r[::-1] for r in rows], closed=False)
    return out


def edging(skin, material, wide=1.0, lift=0.14, upward=False):
    """A bright strip around a door's window opening, or around a screen (upward); a negative width runs outwards."""
    loop = next(l for l in panels.loops(panels.border(skin)) if min(p[2] for e in l.values() for p in e) > 60)
    ways, faces = {}, []
    for _, t in skin:
        pts = [p for p, _, _ in t]
        for i in range(3):
            a, b, c = pts[i], pts[(i + 1) % 3], pts[(i + 2) % 3]
            if frozenset((panels.key(a), panels.key(b))) not in loop:
                continue
            along, to = panels.add(b, a, -1), panels.add(c, a, -1)
            n = cross(along, to)
            if dot(n, n) < 1e-9:
                continue
            n = unit(n)
            n = n if (n[2] if upward else n[0] * a[0]) > 0 else tuple(-k for k in n)
            into = unit(panels.add(to, along, -dot(to, along) / dot(along, along)))
            for p in (a, b):
                ways.setdefault(panels.key(p), []).append((into, n))
            faces.append((a, b))
    at = {}
    for k, w in ways.items():
        into, n = (unit(tuple(sum(v[i][j] for v in w) for j in range(3))) for i in (0, 1))
        at[k] = into, n
    out = []
    for a, b in faces:
        (ia, na), (ib, nb) = at[panels.key(a)], at[panels.key(b)]
        ring = [(panels.add(p, n, -0.3), panels.add(p, n, lift), panels.add(panels.add(p, i, wide), n, lift), panels.add(panels.add(p, i, wide), n, -0.3))
                for p, i, n in ((a, ia, na), (b, ib, nb))]
        for j in range(3):
            strip = (ring[0][j], ring[1][j], ring[1][j + 1], ring[0][j + 1])
            out += panels.face(material, *(strip if wide > 0 else strip[::-1]))
    return out


def rod(material, a, b, radius, sides=12):
    """A closed cylinder from a to b."""
    s, axis = Shape(), unit(panels.add(b, a, -1))
    u = unit(cross(axis, (1, 0, 0) if abs(axis[0]) < 0.9 else (0, 1, 0)))
    v = cross(axis, u)
    ring = [tuple(math.cos(2 * math.pi * i / sides) * u[k] + math.sin(2 * math.pi * i / sides) * v[k] for k in range(3)) for i in range(sides)]
    for i in range(sides):
        p, q = ring[i], ring[(i + 1) % sides]
        s.quad(material, panels.add(a, p, radius), panels.add(a, q, radius), panels.add(b, q, radius), panels.add(b, p, radius), [p, q, q, p])
    out = s.tris
    for c, d in ((a, -1), (b, 1)):
        pts = [panels.add(c, r, radius) for r in ring][::d]
        out += panels.face(material, *pts)
    return out


def struts(looks, name):
    """{side: (tube, rod)} in the closed position."""
    out = {}
    for side, s in (("l", -1), ("r", 1)):
        a, b = ((s * p[0], *p[1:]) for p in STRUTS[name])
        way, length = unit(panels.add(b, a, -1)), math.dist(a, b)
        ball = lambda p: rod(looks.steel, panels.add(p, (-1.1, 0, 0)), panels.add(p, (1.1, 0, 0)), 0.7, 8)
        tube = rod(looks.dark, a, panels.add(a, way, 0.93 * length), 1.0) + ball(a)
        thin = rod(looks.steel, panels.add(b, way, -0.93 * length), b, 0.45) + ball(b)
        out[side] = tube, thin
    return out


def strut_props(uid, name, func, pairs, struts, world):
    """Tube and rod of each strut, always in line between its two pivots. pairs: {side: (frame on the body, frame on the panel)}
    with a node to the side as their second. Returns the meshes and the props; func moves a strut out of sight."""
    mesh, props, zero = {}, [], {"x": 0, "y": 0, "z": 0}
    for side, (low, high) in pairs.items():
        for what, tris, a, b in (("tube", struts[side][0], low, high), ("rod", struts[side][1], high, low)):
            x = unit(panels.add(b.o, a.o, -1))
            z = unit(panels.add(a.x, x, -dot(a.x, x)))
            y = cross(z, x)
            axes = lambda v: (dot(v, x), dot(v, y), dot(v, z))
            mesh[f"{uid}_{name}_{side}_{what}"] = [(m, [(tuple(100 * c for c in axes(panels.add(world(p), a.o, -1))), axes(unit(world(n, True))), uv) for p, n, uv in t]) for m, t in tris]
            props.append([func, f"{uid}_{name}_{side}_{what}", f"{a.name}_0", f"{b.name}_0", f"{a.name}_1", zero, zero, {"x": 0, "y": 0, "z": -400}, 0, 1, 0, 1, {"baseTranslation": zero}])
    return mesh, props


def plate_lights(looks):
    """Two lamps under the upper edge of the number plate recess."""
    out = []
    for s in (-1, 1):
        x = s * PLATE_LAMPS
        out += panels.box(looks.dark, (x - 3, -242.0, 57.0), (x + 3, -239.4, 58.4))
        out += panels.box(looks.plate_lamp, (x - 2.3, -241.7, 56.8), (x + 2.3, -239.9, 57.02))
    return out


def crossmembers(paint):
    """Steel behind the bumpers, for when they are gone."""
    return (panels.box(paint, (-62, 196, 22), (62, 200, 34)) + panels.box(paint, (-64, -222, 18), (64, -218, 34))
            + sum((panels.box(paint, (s * 46 - 4, a, 23), (s * 46 + 4, b, 33)) for s in (-1, 1) for a, b in ((172, 196), (-218, -196))), []))


# ---------------------------------------------------------------- glass and breaking

def lamp(func, nodes, reach, bright, colour=(255, 208, 140)):
    """A light without a direction, for small bulbs."""
    zero = {"x": 0, "y": 0, "z": 0}
    r, g, b = colour
    return [func, "POINTLIGHT", *nodes, zero, zero, zero, 0, 0, 0, 1,
            {"baseTranslation": zero, "lightRange": reach, "lightBrightness": bright, "flareScale": 0, "lightCastShadows": False,
             "lightColor": {"r": r, "g": g, "b": b, "a": 255}, "lightScaling": {}}]


def glass_axis(tris, axle):
    """Where a door glass turns: on its inner side, so that it ends upright after its travel."""
    pts = [p for _, t in tris for p, _, _ in t]
    side = 1 if pts[0][0] > 0 else -1
    lo, hi = min(p[2] for p in pts), max(p[2] for p in pts)
    foot = max(abs(p[0]) for p in pts if p[2] < lo + 3)
    head = min(abs(p[0]) for p in pts if p[2] > hi - 3)
    lean = math.atan2(foot - head, hi - lo) + math.radians(GLASS_TILT[axle])
    radius = GLASS_RADIUS[axle]
    mid = ((foot + head) / 2, (lo + hi) / 2)
    y = sum(p[1] for p in pts) / len(pts)
    return (side * (mid[0] - radius * math.cos(lean)), y, mid[1] - radius * math.sin(lean)), side


def both_sides(looks, tris):
    """A door glass as it is seen from the seats as well: its inner face, and a ground edge that shows how far it is wound down.
    The export has the outer face only, and the game does not draw a face from behind."""
    way = lambda n: tuple(-0.42 * c for c in n)
    inner = [(looks.glass["door_in"], [(tuple(a + b for a, b in zip(p, way(n))), tuple(-c for c in n), uv) for p, n, uv in reversed(t)]) for _, t in tris]
    normal = {}
    for _, t in tris:
        for p, n, _ in t:
            normal.setdefault(panels.key(p), n)
    edge = []
    for a, b in panels.border(tris).values():
        na, nb = normal[panels.key(a)], normal[panels.key(b)]
        q = (a, b, tuple(p + d for p, d in zip(b, way(nb))), tuple(p + d for p, d in zip(a, way(na))))
        for f in (q, q[::-1]):
            edge += panels.face(looks.glass_edge, *f)
    return tris + inner + edge


def fuses(pairs, group):
    """Weak beams that only notice when a window's surroundings are bent."""
    return ['\t\t\t{"beamStrength":"FLT_MAX"}, {"beamDeform":600}, {"breakGroup":""}, {"breakGroupType":0}, {"beamSpring":20000,"beamDamp":10},',
            *(f'\t\t\t["{a}", "{b}", {{ "deformGroup":"{group}", "deformationTriggerRatio":0.02 }}],' for a, b in pairs)]


def across(corners, shell):
    """Beams between the body nodes nearest to the corners of a window."""
    near = []
    for c in corners:
        near.append(min((s for s in shell if s not in near), key=lambda s: math.dist(shell[s], c)))
    return [(a, b) for i, a in enumerate(near) for b in near[i + 1:]]


def breaking_row(mesh, group, base, damaged, place):
    return (f'{{"deformGroup":"{group}", "deformMaterialBase":"{base}", "deformMaterialDamaged":"{damaged}"}},\n'
            f'\t        ["{mesh}", ["CarBody"], [], {place}],\n\t        {{"deformGroup":"", "deformMaterialBase":"", "deformMaterialDamaged":""}},')
