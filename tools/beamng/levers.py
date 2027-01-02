"""Gear levers, selectors of the automatic and pedals: each model has its own, and each is a part.

Lever and clutch pedal belong to the manual gearboxes, the selector to the automatic, so their slots sit in the gearbox parts.
Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import copy
import math

import controls
import selector
import solid
from controls import CONSOLE, LEVER_Y
from dash import Panel
from solid import circle, disc, lathe, loft, rounded
from vectors import cross, unit

GATES = (-0.52, -0.18, 0.18, 0.52)                          # reverse, first and second, third and fourth, fifth; as in textures.shift


def material(glow, what, colour, rough, metal=0, **more):
    return glow.plain(what, diffuseColor=[*colour, 1], roughnessFactor=rough, **({"metallicFactor": metal} if metal else {}), **more)


class Looks:
    def __init__(self, glow, looks, cars):
        self.looks, self.cars, self.glow = looks, cars, glow
        self.alloy = material(glow, "lever_alloy", (0.72, 0.72, 0.73), 0.24, 1)
        self.drilled = material(glow, "pedal_alloy", (0.60, 0.60, 0.61), 0.34, 1)
        self.steel = material(glow, "pedal_steel", (0.30, 0.31, 0.32), 0.48, 1)
        self.ring = material(glow, "lever_ring", (0.62, 0.020, 0.018), 0.35)
        self.white = material(glow, "lever_white", (0.82, 0.81, 0.78), 0.22)
        self.cream = material(glow, "lever_cream", (0.78, 0.66, 0.45), 0.20)
        self.ink = material(glow, "lever_ink", (0.020, 0.018, 0.017), 0.4)
        self.hole = material(glow, "lever_hole", (0.008, 0.008, 0.009), 0.8)
        cap = {"diffuseMap": "scharf_shift_d.dds", "normalMap": "scharf_shift_n.dds"}
        self.red_cap, self.amber_cap = material(glow, "shift_red", (1, 0.16, 0.05), 0.28, **cap), material(glow, "shift_amber", (1, 0.50, 0.10), 0.28, **cap)
        soft = {"diffuseMap": "scharf_nappa_d.dds", "normalMap": "scharf_nappa_n.dds"}
        self.wine, self.brown = material(glow, "gaiter_wine", (0.95, 0.075, 0.085), 0.50, **soft), material(glow, "gaiter_brown", (0.62, 0.38, 0.25), 0.52, **soft)
        self.block = material(glow, "selector_hide", (0.85, 0.50, 0.31), 0.46, **soft)
        self.base = material(glow, "selector_base", (0.165, 0.098, 0.066), 0.38)
        looks.repeat |= {m: looks.repeat[looks.boot] for m in (self.wine, self.brown, self.block)}
        letter = lambda kind, lit, i: glow.add(f"gate_{kind}_{i}", None, {f"scharf_gate_{i}": 1}, lit, diffuseColor=[0.80, 0.80, 0.76, 1], roughnessFactor=0.6)
        self.letters = {kind: [letter(kind, lit, i) for i in range(6)] for kind, lit in (("amber", [1, 0.28, 0.03]), ("green", [0.10, 0.95, 0.50]))}


# ---------------------------------------------------------------- manual

def line(stick):
    """Middle of the exported knob, and how far the lever leans for every centimetre up: one straight line from the pivot."""
    c, lean = controls.measure(stick)
    return c, lean, unit((0, c[1] - LEVER_Y, c[2] - CONSOLE))


def cap(mat, p, r, n, size=1.70):
    """The drawn shift pattern on a flat-topped knob: see textures.shift."""
    edge = circle(0, 0, r, 40)
    at = lambda u, v: (p.at(u, v, n + 0.08 * (1 - (u * u + v * v) / (r * r))), p.n, (0.5 + u / (2 * size) * 1.7 / r, 0.5 + v / (2 * size) * 1.7 / r))
    out = []
    for s0, s1 in ((1, 0.66), (0.66, 0.33), (0.33, 0)):
        for (a, b), (c, d) in zip(edge, edge[1:] + edge[:1]):
            q = [at(a * s0, b * s0), at(c * s0, d * s0), at(c * s1, d * s1), at(a * s1, b * s1)]
            out += [(mat, [q[0], q[1], q[2]])] + ([(mat, [q[0], q[2], q[3]])] if s1 else [])
    return out


def engraved(mat, p, r, tilt=0.75, size=1.42):
    """The shift pattern painted on a ball, where the driver sees it."""
    eye = unit(tuple(a * math.cos(tilt) + b * math.sin(tilt) for a, b in zip(p.n, (0, -1, 0))))
    q = Panel(p.o, p.r, cross(eye, p.r))
    at = lambda u, v: q.at(u * size, v * size, math.sqrt(max(0, r * r - (u * u + v * v) * size * size)) + 0.03)
    out = []
    fine = lambda a, b: [(a[0] + (b[0] - a[0]) * i / 8, a[1] + (b[1] - a[1]) * i / 8) for i in range(9)]
    for a, b in [((GATES[0], 0), (GATES[3], 0)), ((GATES[0], 0), (GATES[0], 0.30)), ((GATES[1], 0.30), (GATES[1], -0.30)), ((GATES[2], 0.30), (GATES[2], -0.30)), ((GATES[3], 0), (GATES[3], 0.30))]:
        out += solid.pen(mat, fine(a, b), 0.055, at, q.n)
    for what, u, v in (("R", GATES[0], 0.53), ("1", GATES[1], 0.53), ("3", GATES[2], 0.53), ("5", GATES[3], 0.53), ("2", GATES[1], -0.53), ("4", GATES[2], -0.53)):
        out += solid.write(mat, what, u, v, 0.27, 0.05, at, q.n)
    return out


def turned(mat, p, profile, sides=40):
    """A body around the lever's axis. profile: (radius, height), from below"""
    return loft(mat, [s and p.ring(circle(0, 0, max(s[0], 0.02), sides), s[1]) for s in profile])


def ball(mat, p, r, low=-0.92):
    a0 = math.asin(low)
    return turned(mat, p, [(r * math.cos(a), r * math.sin(a)) for a in (a0 + (math.pi / 2 - a0) * i / 22 for i in range(23))], 48)


def rod(mat, p, bottom, n, r=0.50):
    foot = (0, *bottom)
    return solid.hose(mat, [foot, solid.mix(foot, p.at(0, 0, n), 0.5), p.at(0, 0, n)], r, 20, 4)


def head(k, kind, stick):
    """(the knob on its lever, its gaiter's material or None, its stitches)"""
    looks, (c, lean, axis) = k.looks, line(stick)
    foot = (LEVER_Y + lean, 44.5)
    down = {"metal": 1.9, "stubby": 1.5, "race": -6.5, "ball": -0.6}.get(kind, 0)
    o = tuple(a - b * down for a, b in zip(c, axis))
    p = Panel(o, (1, 0, 0), unit(cross(axis, (1, 0, 0))))
    if kind == "rubber":
        rows = [(0.95, -3.05), (1.14, -2.95), (1.22, -2.5), (1.34, -1.75), (1.58, -0.95), (1.86, -0.10), (2.04, 0.60), (2.09, 1.10), (2.03, 1.52), (1.90, 1.80), (1.78, 1.88)]
        out = turned(looks.rubber, p, rows) + turned(looks.satin, p, [(1.80, 1.86), (1.78, 1.98), (1.66, 1.95)]) + cap(looks.shift, p, 1.70, 1.93)
        return out + rod(looks.satin, p, foot, -2.9), looks.boot, looks.thread
    if kind == "wood":
        rows = [(1.00, -2.55), (1.12, -2.45), (1.28, -1.75), (1.55, -0.95), (1.85, -0.15), (2.05, 0.55), (2.12, 1.10), (2.04, 1.55), (1.84, 1.90), (1.52, 2.12), (1.42, 2.14)]
        out = turned(k.cars.wood["walnut"], p, rows)
        out += turned(k.alloy, p, [(0.62, -3.20), (1.12, -3.16), (1.20, -3.06), (1.20, -2.62), (1.12, -2.50), (0.98, -2.48)])
        out += turned(k.alloy, p, [(1.45, 2.10), (1.44, 2.22), (1.36, 2.24), (1.32, 2.16)]) + cap(looks.shift, p, 1.34, 2.14)
        return out + rod(k.alloy, p, foot, -3.0), k.brown, looks.thread
    if kind == "metal":
        rows = [(1.02, -1.95), (1.10, -1.85), (1.16, -1.25), (1.40, -0.65), (1.78, 0.00), (1.98, 0.60), (2.00, 1.05), (1.88, 1.48), (1.66, 1.74), (1.54, 1.78)]
        out = turned(k.alloy, p, rows, 48) + turned(k.ring, p, [(0.60, -2.36), (1.10, -2.34), (1.16, -2.26), (1.16, -2.02), (1.10, -1.94), (1.0, -1.92)])
        out += turned(looks.satin, p, [(1.56, 1.77), (1.54, 1.86), (1.46, 1.84)]) + cap(k.red_cap, p, 1.48, 1.83)
        return out + rod(k.alloy, p, foot, -2.2), k.brown, looks.thread
    if kind == "stubby":
        rows = [(1.04, -2.10), (1.16, -2.02)]
        for i in range(5):
            z, r = -1.95 + 0.44 * i, 1.18 + 0.055 * i
            rows += [(r, z), (r + 0.10, z + 0.08), (r + 0.10, z + 0.28), (r, z + 0.36)]
        rows += [(1.46, 0.35), (1.60, 0.75), (1.66, 1.15), (1.60, 1.50), (1.46, 1.70), (1.38, 1.74)]
        out = turned(looks.rubber, p, rows) + turned(looks.satin, p, [(1.40, 1.72), (1.38, 1.84), (1.30, 1.82)]) + cap(k.amber_cap, p, 1.32, 1.80)
        return out + rod(k.alloy, p, foot, -2.0), looks.boot, k.ring
    if kind == "ball":
        out = ball(k.cream, p, 2.05) + engraved(k.ink, p, 2.05) + turned(k.alloy, p, [(0.55, -2.55), (0.92, -2.50), (0.98, -2.40), (0.98, -2.08), (0.86, -1.92)])
        return out + rod(k.alloy, p, foot, -2.4), k.wine, looks.thread
    if kind == "race":
        out = ball(k.white, p, 2.1) + engraved(k.ink, p, 2.1) + turned(k.steel, p, [(0.50, -2.7), (0.85, -2.66), (0.88, -2.58), (0.88, -2.1), (0.80, -1.9)], 6)
        return out + rod(k.alloy, p, foot, -2.4, 0.58), None, None
    raise SystemExit(f"patch failed: gear lever {kind}")


def tower(k):
    """The Rallye's bare base: a steel plate with four bolts, and the housing of the joint."""
    p = Panel((0, LEVER_Y, CONSOLE), (1, 0, 0), (0, 1, 0))
    edge = lambda g: rounded(-5.9 - g, -5.9 - g, 5.9 + g, 5.9 + g, 0.8 + g, 5)
    out = loft(k.drilled, [p.ring(edge(0), -0.5), p.ring(edge(0), 0.30), p.ring(edge(-0.1), 0.40)]) + p.face(k.drilled, edge(-0.1), 0.40)
    out += loft(k.drilled, [p.ring(rounded(-a, -a, a, a, 0.9, 5), n) for a, n in ((3.6, 0.38), (3.5, 0.5), (2.5, 4.4), (2.35, 4.6), (1.45, 4.62))])
    out += lathe(k.hole, p.at(0, 0, 4.5), p.n, [(1.5, 0.12), (0, 0.12)], 24) + lathe(k.looks.rubber, p.at(0, 0, 4.5), p.n, [(1.42, 0), (1.30, 0.75), (0.95, 1.0), (0.55, 1.05)], 24)
    for s in (-1, 1):
        for t in (-1, 1):
            out += lathe(k.steel, p.at(4.8 * s, 4.8 * t, 0.4), p.n, [(0.62, 0), (0.62, 0.08), None, (0.46, 0.08), (0.46, 0.36), (0.38, 0.44), (0, 0.44)], 6)
    return out


LEVERS = (("rubber", "Black Rubber Knob", 0), ("leather", "Leather Knob", 40), ("wood", "Walnut Knob with Chrome Collar", 90), ("metal", "Rennsport: Short Metal Lever", 180),
          ("race", "Rallye: Tall Bare Lever", 260), ("stubby", "Ornias 200STX: Short Ribbed Lever", 60), ("ball", "Test 2: Cream Ball, Red Gaiter", 70))


# ---------------------------------------------------------------- automatic

def block(mat, rows, power=2.8, n=48):
    """A rounded block around the selector's rod. rows: (half width, half depth, height, sideways), from below"""
    f = lambda v: math.copysign(abs(v) ** (2 / power), v)
    rings = [[(x + w * f(math.cos(2 * math.pi * i / n)), selector.PIVOT[1] + d * f(math.sin(2 * math.pi * i / n)), z) for i in range(n)] for w, d, z, x in rows]
    return loft(mat, rings) + disc(mat, rings[-1]) + disc(mat, rings[0][::-1])


def handle(k, mat, kind):
    """Upright; the caller tilts it to P."""
    x, y = selector.PIVOT[:2]
    z = selector.TOP
    out = lathe(k.alloy, (x, y, 0), (0, 0, 1), [(0.48, z - 2), (0.48, 52.4)], 24)
    button = lambda half, high, at: lathe(k.alloy, (-half, y, at), (-1, 0, 0), [(high, -0.5), (high, 0.22), (high - 0.10, 0.34), (0, 0.36)], 24)
    if kind == "ornias":
        out += lathe(k.looks.satin, (x, y, 0), (0, 0, 1), [(0.6, 51.9), (1.05, 51.95), (1.12, 52.1), (1.12, 53.1)], 24)
        return out + block(mat, [(2.2, 1.35, 52.95, 0), (2.5, 1.60, 53.0, 0), (2.72, 1.78, 53.2, 0), (2.80, 1.84, 53.6, 0), (2.80, 1.84, 54.9, 0), (2.72, 1.76, 55.35, 0), (2.5, 1.55, 55.58, 0), (2.1, 1.2, 55.68, 0)], 5.0) + button(2.78, 0.62, 54.3)
    out += lathe(k.alloy, (x, y, 0), (0, 0, 1), [(0.6, 51.5), (1.0, 51.55), (1.08, 51.7), (1.08, 52.15), (1.0, 52.3)], 24)
    rows = [(0.95, 0.92, 52.2, 0), (1.10, 1.02, 52.7, 0), (1.45, 1.18, 53.3, 0), (2.02, 1.36, 53.9, 0), (2.55, 1.48, 54.5, 0), (2.80, 1.52, 55.0, 0), (2.84, 1.50, 55.4, 0), (2.70, 1.40, 55.8, 0), (2.30, 1.15, 56.1, 0), (1.6, 0.75, 56.24, 0)]
    return out + block(mat, rows, 2.3) + button(2.70, 0.55, 54.95)


def gate(k, kind):
    """The plate the selector moves in, with letters that light up one by one."""
    looks, y = k.looks, selector.PIVOT[1]
    p = Panel((0, y, CONSOLE), (1, 0, 0), (0, 1, 0))
    edge = lambda g: rounded(-5.6 - g, -5.9 - g, 5.6 + g, 5.9 + g, max(0.2, 1.1 + g), 6)
    ring = lambda mat, rows: loft(mat, [p.ring(edge(g), n) for g, n in rows])
    plate = k.base if kind == "ornias" else looks.gloss if hasattr(looks, "gloss") else looks.satin
    out = ring(looks.satin, [(0.25, -0.5), (0.25, 0.30), (0.15, 0.45), (0.0, 0.52)])
    out += ring(k.alloy if kind != "ornias" else k.base, [(0.0, 0.52), (-0.06, 0.66), (-0.26, 0.68), (-0.36, 0.58)])
    slot = rounded(-0.85, -3.75, 0.85, 3.75, 0.84, 8)
    out += p.plate(plate, edge(-0.34), [slot], 0.56)
    wall = lambda g, n: p.ring([(u * (1 + g / 0.85), v * (1 + g / 3.75)) for u, v in slot], n)
    out += loft(k.alloy, [wall(0.14, 0.56), wall(0.12, 0.66), wall(0.0, 0.66), wall(-0.05, 0.5)]) + loft(k.hole, [wall(0, 0.6), wall(0, -0.1)]) + disc(k.hole, wall(0.0, 0.02))
    for i, letter in enumerate("PRND2L" if kind == "ornias" else "PRND21"):
        mat = k.letters["green" if kind == "ornias" else "amber"][i]
        out += p.text(mat, letter, 2.35, selector.swing(selector.TRAVEL * (0.5 - i / 5)), 0.98, 0.165, 0.57)
    return out


SELECTORS = (("standard", "T-Handle, Black", 0), ("wood", "T-Handle, Walnut", 120), ("ornias", "Ornias 200L: Leather Block", 80))


# ---------------------------------------------------------------- pedals

def pad(k, kind, p, w, h, ribs):
    looks = k.looks
    edge = lambda g, r=0.9: rounded(-w - g, -h - g, w + g, h + g, max(0.15, r + g), 6)
    if kind == "framed":
        return controls.pad(looks, p, w, h, ribs)
    if kind == "rubber":                                    # a rubber cover pulled over the plate, its ribs moulded in
        out = loft(looks.rubber, [p.ring(edge(g), n) for g, n in ((-0.5, -0.66), (0.05, -0.60), (0.20, -0.42), (0.20, 0.12), (0.10, 0.30), (-0.12, 0.38))])
        out += disc(looks.rubber, p.ring(edge(-0.5), -0.66)[::-1]) + p.face(looks.rubber, edge(-0.12), 0.38)
        step = 2 * (h - 0.6) / ribs
        for i in range(ribs):
            v = -h + 0.6 + step * (i + 0.5)
            row = lambda g: rounded(-w + 0.7 - g, v - step * 0.24 - g, w - 0.7 + g, v + step * 0.24 + g, min(0.14, step * 0.2) + g, 3)
            out += loft(looks.rubber, [p.ring(row(g), n) for g, n in ((0.08, 0.36), (0.02, 0.58), (-0.07, 0.64))]) + p.face(looks.rubber, row(-0.07), 0.64)
        return out
    mat = k.drilled if kind == "drilled" else k.steel
    out = loft(mat, [p.ring(edge(g, 0.7), n) for g, n in ((-0.15, -0.30), (0.05, -0.22), (0.10, 0.0), (0.05, 0.20), (-0.08, 0.28))]) + disc(mat, p.ring(edge(-0.15, 0.7), -0.30)[::-1])
    across, rows = (3, 2) if h < 4 else (2, 6)
    if kind == "drilled":
        r = 0.46 if h < 4 else 0.50
        a, b = (w - 0.35) / across, (h - 0.35) / rows           # half a cell: every hole has its own piece of metal
        cells = [((i - (across - 1) / 2) * 2 * a, (j - (rows - 1) / 2) * 2 * b) for i in range(across) for j in range(rows)]
        box = lambda u, v, wide, high: [(u - wide, v - high), (u + wide, v - high), (u + wide, v + high), (u - wide, v + high)]
        out += p.plate(mat, edge(-0.08, 0.7), [box(0, 0, a * across, b * rows)], 0.28)
        for s in cells:                                     # the metal around each hole is pressed up and bites into the sole
            out += p.plate(mat, box(*s, a, b), [circle(*s, r, 20)], 0.28)
            at = lambda q, n, s=s: p.ring(circle(*s, q, 20), n)
            out += loft(mat, [at(r + 0.14, 0.28), at(r + 0.08, 0.40), at(r, 0.40), at(r - 0.02, 0.26)]) + disc(k.hole, at(r, 0.20))
        return out
    out += p.face(mat, edge(-0.08, 0.7), 0.28)
    across, rows = (4, 3) if h < 4 else (3, 9)
    for j in range(rows):                                   # chequer plate: short bars, every second row shifted
        for i in range(across - j % 2):
            u, v = (i - (across - 1 - j % 2) / 2) * 2 * (w - 0.25) / across, (j - (rows - 1) / 2) * 2 * (h - 0.25) / rows
            bar = lambda g, u=u, v=v: rounded(u - 0.50 - g, v - 0.15 - g, u + 0.50 + g, v + 0.15 + g, 0.12 + g, 3)
            out += loft(k.alloy, [p.ring(bar(0.05), 0.27), p.ring(bar(-0.02), 0.40), p.ring(bar(-0.06), 0.42)]) + p.face(k.alloy, bar(-0.06), 0.42)
    return out


PEDALS = (("rubber", "Plain Rubber", 0), ("framed", "Rubber in Metal Frames", 60), ("drilled", "Drilled Aluminium", 160), ("steel", "Rallye: Bare Steel", 90))


def parts(kit, k, stick, leather):
    """leather: the knob that is drawn on the exported one (see controls.knob)."""
    uid, frames, table, mesh = kit.uid, kit.frames, [], {}
    turn = 360
    for key, title, value in LEVERS:
        looks = copy.copy(k.looks)
        if key == "leather":
            on, soft = leather, looks.boot
        else:
            on, soft, looks.thread = head(k, key, stick)
        rows = []

        def add(name, func, tris):
            mesh[f"{uid}_{name}"] = frames["stick"].local(tris, kit.world)
            rows.append(frames["stick"].row(func, f"{uid}_{name}", turn, -100, 100, kit.gate_step))
        if soft:
            looks.boot = soft
            slices = controls.gaiter(looks, line(stick)[1])
            base = controls.frame(looks) + slices[0]
            on = on + slices[-1]
            for i, g in enumerate(slices[1:-1], 1):
                add(f"gaiter_{key}_{i}", f"scharf_gaiter_{i}", g)
        else:
            base = tower(k)
        add(f"stick_{key}", "scharf_stick", on)
        mesh[f"{uid}_lever_{key}"] = base
        table.append(("scharf_lever", key, title, value, [(f"lever_{key}", "CarBody")], kit.props(rows)))
    for key, title, value in SELECTORS:
        mat = {"standard": k.looks.satin, "wood": k.cars.wood["walnut"], "ornias": k.block}[key]
        mesh[f"{uid}_selector_{key}"] = frames["selector"].local(handle(k, mat, key), kit.world, -selector.TRAVEL / 2)
        mesh[f"{uid}_gate_{key}"] = gate(k, key)
        row = frames["selector"].row("gear_A", f"{uid}_selector_{key}", selector.TRAVEL, 0, 1)
        table.append(("scharf_selector", key, title, value, [(f"gate_{key}", "CarBody")], kit.props([row])))
    for key, title, value in PEDALS:
        made = controls.pedals(k.looks, lambda looks, *shape, key=key: pad(k, key, *shape))
        rows = {}
        for n, tris in made.items():
            f = frames["accelerator" if n == "throttle" else "pedals"]
            mesh[f"{uid}_pedal_{key}_{n}"] = f.local(tris, kit.world)
            rows[n] = f.row(n, f"{uid}_pedal_{key}_{n}", 13, 0, 1)
        table.append(("scharf_pedals", key, title, value, [], kit.props([rows["throttle"], rows["brake"]])))
        table.append(("scharf_clutch", key, f"Clutch: {title}", 0, [], kit.props([rows["clutch"]])))
    return table, mesh


def slots(uid, kinds):
    """Rows for a gearbox's slot table."""
    say = {"scharf_lever": ("rubber", "Gear Lever"), "scharf_clutch": ("rubber", "Clutch Pedal"), "scharf_selector": ("standard", "Selector Lever")}
    return [[s, f"{s}_{say[s][0]}_{uid}", say[s][1], {"coreSlot": True}] for s in kinds]
