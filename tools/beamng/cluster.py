"""The instrument cluster: four deep dials behind bright rings, consumption gauge, counters and warning lamps.

It replaces the flat exported plate. Positions on it are (u, v, n) in centimetres: to the right, up the
slope and out towards the driver, from the lower left corner of the old plate.
"""
import math

import lighting
import panels
import solid
from solid import circle, flat, loft, pen, rounded, write
from vectors import dot, unit

ORIGIN = (-49.8, 65.2, 67.6)
RIGHT, UP = (1, 0, 0), unit((0, 0.45, 0.892))
OUT = (0, -UP[2], UP[1])
FACE = (0, UP[2], UP[1])                # the same in vehicle coordinates
WIDE, HIGH = 36.44, 13.37

LIP, BOARD, DIAL = 0.45, -0.75, -1.95   # height of the frame, the board and the dial faces
LIFT = 0.035                            # printing above its background
BIG, SMALL = 5.08, 2.34                 # radius of the dial faces
MID = WIDE / 2
SPEED, REVS = (MID - 5.70, 6.98), (MID + 5.70, 6.98)
FUEL, TEMP = (3.80, 8.55), (WIDE - 3.80, 8.55)

START = -132                            # both big needles rest here; degrees, clockwise from the top
FULL = 264                                              # degrees from nothing to the end of either scale
PER_RPM, TOP_RPM = 0.03, 8000
# Speedometer's last figure and the red line, by the part's name.
FACES = {"standard": (220, 6700), "7000": (220, 7000), "6600": (220, 6600), "6200": (240, 6200), "6500": (240, 6500), "sperber": (260, 6500), "tuned": (260, 6200), "s30b": (280, 7200)}
SWING = 58                              # the small needles, to either side
COLD, HOT = 50, 130
ECON, ECON_R, ECON_SWING, ECON_TOP = (REVS[0], REVS[1] - 4.35), 1.75, 52, 40    # litres per 100 km

DIGIT, PITCH, DRUM = 0.42, 0.52, 0.80   # counters: digit height, spacing, drum radius
ODOMETER = [(SPEED[0] + (i - 2.5) * PITCH, SPEED[1] - 1.90) for i in range(6)]
TRIP = [(SPEED[0] + (i - 1.5) * PITCH, SPEED[1] - 2.98) for i in range(4)]
RESET = (MID, 1.55)

LAMPS = {
    "low": (FUEL[0] - 1.72, 4.1), "fog": (FUEL[0], 4.1), "bulb": (FUEL[0] + 1.72, 4.1),
    "reserve": (FUEL[0] - 1.72, 2.25), "door": (FUEL[0], 2.25), "belt": (FUEL[0] + 1.72, 2.25),
    "oil": (TEMP[0] - 1.72, 4.1), "battery": (TEMP[0], 4.1), "brake": (TEMP[0] + 1.72, 4.1),
    "temp": (TEMP[0] - 1.72, 2.25), "stop": (TEMP[0], 2.25), "washer": (TEMP[0] + 1.72, 2.25),
    "abs": (MID, 3.05),                                     # only cars that have it
    "left": (MID - 1.40, 11.85), "high": (MID, 11.75), "right": (MID + 1.40, 11.85),
}
COLOUR = {"low": lighting.GREEN, "left": lighting.GREEN, "right": lighting.GREEN, "high": lighting.BLUE,
          "fog": lighting.AMBER, "bulb": lighting.AMBER, "reserve": lighting.AMBER, "washer": lighting.AMBER, "abs": lighting.AMBER}


def at(u, v, n=0.0):
    return tuple(o + u * r + v * w + n * f for o, r, w, f in zip(ORIGIN, RIGHT, UP, OUT))


def measured(p):
    d = solid.sub(p, ORIGIN)
    return dot(d, RIGHT), dot(d, UP), dot(d, OUT)


def ring(points, n):
    return [at(u, v, n) for u, v in points]


def plate(mat, outline, holes, n):
    return [(mat, [(at(*p, n), OUT, (0, 0)) for p in t]) for t in solid.sheet(outline, holes)]


class Looks:
    def __init__(self, glow, grain):
        self.frame = grain
        self.board = glow.plain("cluster_board", diffuseColor=[0.018, 0.018, 0.019, 1], roughnessFactor=0.62)
        self.dial = glow.plain("cluster_dial", diffuseColor=[0.010, 0.010, 0.011, 1], roughnessFactor=0.80)
        self.well = glow.plain("cluster_well", diffuseColor=[0.022, 0.022, 0.023, 1], roughnessFactor=0.45)
        self.gloss = glow.plain("cluster_window", diffuseColor=[0.006, 0.006, 0.007, 1], roughnessFactor=0.38)
        self.ring = glow.plain("cluster_ring", "chromefixture", diffuseColor=[0.50, 0.50, 0.51, 1], roughnessFactor=0.28, metallicFactor=1)
        self.hub = glow.plain("cluster_hub", diffuseColor=[0.012, 0.012, 0.013, 1], roughnessFactor=0.30)
        lit = {"taillight_filament": 1}
        self.white = glow.add("cluster_print", None, lit, lighting.ORANGE, diffuseColor=[0.86, 0.86, 0.82, 1], roughnessFactor=0.7)
        self.red = glow.add("cluster_red", None, lit, [0.80, 0.05, 0.01], diffuseColor=[0.80, 0.045, 0.02, 1], roughnessFactor=0.6)
        self.needle = glow.add("cluster_needle", None, lit, [1, 0.20, 0.02], diffuseColor=[0.95, 0.19, 0.025, 1], roughnessFactor=0.45)
        self.drum = glow.add("cluster_drum", None, lit, [0.05, 0.016, 0.002], diffuseColor=[0.015, 0.015, 0.016, 1], roughnessFactor=0.6)
        self.tenth = glow.add("cluster_tenth", None, lit, [0.45, 0.14, 0.018], diffuseColor=[0.80, 0.80, 0.76, 1], roughnessFactor=0.6)
        self.lamp = {n: glow.add(f"lamp_{n}", None, {f"scharf_lamp_{n}": 1}, COLOUR.get(n, lighting.RED),
                                 diffuseColor=[0.075, 0.075, 0.078, 1], roughnessFactor=0.35) for n in LAMPS}


# ---------------------------------------------------------------- printing

def polar(c, r, a):
    return c[0] + r * math.sin(math.radians(a)), c[1] + r * math.cos(math.radians(a))


def printed(n):
    return lambda u, v: at(u, v, n + LIFT)


def tick(mat, c, r0, r1, a, wide, n=DIAL):
    return pen(mat, [polar(c, r0, a), polar(c, r1, a)], wide, printed(n), OUT, caps=False)


def band(mat, c, r0, r1, a0, a1, n=DIAL):
    out, steps = [], max(1, round(abs(a1 - a0) / 4))
    for i in range(steps):
        a, b = (a0 + (a1 - a0) * k / steps for k in (i, i + 1))
        out += flat(mat, [at(*polar(c, r, x), n + LIFT * 0.6) for r, x in ((r0, a), (r0, b), (r1, b), (r1, a))], OUT)
    return out


def text(mat, what, u, v, high, wide, n=DIAL):
    return write(mat, what, u, v, high, wide, printed(n), OUT)


def icon(name):
    """The standard symbols, simplified: strokes in a box from -1 to 1."""
    C = lambda x, y, r, a=0, b=360: solid.A(x, y, r, r, a, b, 20)
    lamp = [[(-.05, .62), *solid.A(-.05, 0, .78, .62, 90, -90, 12), (-.05, -.62), (-.05, .62)]]
    beams = lambda dx, drop: [[(-.3, y), (-.3 - dx, y - drop)] for y in (.5, .17, -.17, -.5)]
    wave = lambda x, y0, y1: [[(x + .1 * math.sin(k * math.pi / 3), y0 + (y1 - y0) * k / 12) for k in range(13)]]
    water = lambda y: [[(-.85 + 1.7 * k / 16, y + .09 * math.sin(k * math.pi / 2)) for k in range(17)]]
    return {
        "low": lamp + beams(.62, .22), "high": lamp + beams(.68, 0),
        "fog": [[(-x, y) for x, y in reversed(p)] for p in lamp + beams(.68, 0)] + wave(.66, -.75, .75),
        "bulb": [[*C(0, .12, .48, -50, 230), (-.2, -.62), (.2, -.62), (.31, -.25)]] + [[(.68 * math.cos(a), .12 + .68 * math.sin(a)), (.98 * math.cos(a), .12 + .98 * math.sin(a))]
                                                                                       for a in (math.radians(k) for k in (0, 45, 90, 135, 180))],
        "reserve": [[(-.6, -.8), (-.6, .8), (.2, .8), (.2, -.8), (-.6, -.8)], [(-.42, .22), (-.42, .58), (.02, .58), (.02, .22), (-.42, .22)],
                    [(.2, -.05), (.45, -.05), (.45, -.6), (.75, -.6), (.75, .35), (.45, .68)]],
        "door": [[(-.34, -.85), (-.34, .6), (-.18, .9), (.18, .9), (.34, .6), (.34, -.85), (-.34, -.85)], [(-.34, .32), (-.9, .02)], [(.34, .32), (.9, .02)],
                 [(-.34, -.18), (-.9, -.48)], [(.34, -.18), (.9, -.48)]],
        "belt": [C(0, .62, .25), [(-.55, -.85), (-.55, 0), (-.3, .22), (.3, .22), (.55, 0), (.55, -.85)], [(-.5, -.75), (.42, .14)]],
        "oil": [[(-.62, .05), (-.5, -.5), (.32, -.5), (.62, .28), (.95, .42)], [(-.62, .05), (.1, .05), (.32, .28), (.62, .28)], [(-.22, .05), (-.22, .34)], [(-.42, .34), (0, .34)],
                [(-.6, -.02), (-.92, .3), (-.75, .4)], [(.92, .05), (.92, -.15)]],
        "battery": [[(-.85, -.6), (-.85, .4), (.85, .4), (.85, -.6), (-.85, -.6)], [(-.5, .4), (-.5, .65)], [(.5, .4), (.5, .65)], [(-.62, -.05), (-.25, -.05)],
                    [(.25, -.05), (.62, -.05)], [(.435, .13), (.435, -.23)]],
        "brake": [C(0, 0, .56), C(0, 0, .92, 130, 230), C(0, 0, .92, -50, 50), [(0, .32), (0, -.08)], [(0, -.28), (0, -.33)]],
        "temp": [[(-.1, .85), (-.1, -.1), *C(0, -.28, .2, 120, 420), (.1, .85), (-.1, .85)], [(.1, .55), (.4, .55)], [(.1, .25), (.4, .25)]] + water(-.72),
        "washer": [[(-.6, .1), (-.45, -.75), (.45, -.75), (.6, .1), (-.6, .1)], [(0, .1), (0, .5)], C(-.32, .5, .32, 0, 130), C(.32, .5, .32, 180, 50)],
        "stop": [],
    }[name]


def abs_lamp(looks):
    return write(looks.lamp["abs"], "ABS", *LAMPS["abs"], .40, .09, printed(BOARD + 0.02), OUT)


def lamps(looks, tris, places=LAMPS, n=BOARD + 0.02, k=0.52):
    for name, (u, v) in places.items():
        if name == "abs":
            continue
        mat = looks.lamp[name]
        put = printed(n)
        if name in ("left", "right"):
            s = -1 if name == "left" else 1
            arrow = [(.62, 0), (0, .55), (0, .24), (-.55, .24), (-.55, -.24), (0, -.24), (0, -.55)]
            for part in ([0, 1, 6], [2, 3, 4, 5]):
                p = [(u + s * arrow[k][0], v + arrow[k][1]) for k in part]
                tris += flat(mat, [put(*q) for q in (p if s > 0 else p[::-1])], OUT)
        elif name == "stop":
            tris += write(mat, "STOP", u, v, .40, .09, put, OUT)
        else:
            size = k if name != "high" else .46
            for path in icon(name):
                tris += pen(mat, [(u + x * size, v + y * size) for x, y in path], .075 * k / .52, put, OUT)


# ---------------------------------------------------------------- the housing

def dial(looks, c, r, windows=()):
    """Ring, well and face."""
    wide = r + 0.27
    step = 6
    tube = [(wide + 0.07 + 0.085 * math.cos(a), BOARD + 0.085 * math.sin(a)) for a in (math.pi * k / step for k in range(step + 1))]
    out = loft(looks.ring, [ring(circle(*c, q), n) for q, n in tube])
    out += loft(looks.well, [ring(circle(*c, q), n) for q, n in ((wide - 0.015, BOARD), (wide - 0.05, BOARD - 0.12), (r + 0.02, DIAL + 0.10), (r, DIAL))])
    holes = [[(u0, v0), (u1, v0), (u1, v1), (u0, v1)] for u0, v0, u1, v1 in windows]
    face = plate(looks.dial, circle(*c, r), holes, DIAL)
    for u0, v0, u1, v1 in windows:
        hole = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        out += loft(looks.well, [ring(hole, DIAL), ring(hole, DIAL - 0.10)], smooth=False)
        edge = 0.045
        frame = [(u0 - edge, v0 - edge), (u1 + edge, v0 - edge), (u1 + edge, v1 + edge), (u0 - edge, v1 + edge)]
        out += loft(looks.gloss, [ring(frame, DIAL + LIFT), ring(hole, DIAL + LIFT)], smooth=False)
    return out + face


INSIDE = rounded(0.62 + 0.26, 0.60 + 0.26, WIDE - 0.62 - 0.26, 12.76 - 0.26, 0.66)      # the board within the frame


def surround(looks):
    outline = lambda grow, r: rounded(-grow, -grow + 0.04, WIDE + grow, HIGH + grow, r)
    inner = lambda grow, r: rounded(0.62 - grow, 0.60 - grow, WIDE - 0.62 + grow, 12.76 + grow, r)
    # A soft frame that stands a little proud of the dashboard and falls away to the board.
    return loft(looks.frame, [ring(outline(0, 0.25), -0.4), ring(outline(0, 0.25), LIP - 0.22), ring(outline(-0.07, 0.25), LIP - 0.07), ring(outline(-0.22, 0.25), LIP),
                              ring(inner(0.22, 0.95), LIP), ring(inner(0.07, 0.85), LIP - 0.06), ring(inner(0, 0.8), LIP - 0.22), ring(inner(-0.22, 0.7), BOARD + 0.12),
                              ring(INSIDE, BOARD)])


def housing(looks):
    out = surround(looks) + plate(looks.board, INSIDE, [circle(*c, r + 0.27) for c, r in ((SPEED, BIG), (REVS, BIG), (FUEL, SMALL), (TEMP, SMALL))], BOARD)
    e = 0.05
    windows = [(ODOMETER[0][0] - PITCH / 2 - e, ODOMETER[0][1] - 0.245, ODOMETER[-1][0] + PITCH / 2 + e, ODOMETER[0][1] + 0.245),
               (TRIP[0][0] - PITCH / 2 - e, TRIP[0][1] - 0.245, TRIP[-1][0] + PITCH / 2 + e, TRIP[0][1] + 0.245)]
    out += dial(looks, SPEED, BIG, windows) + dial(looks, REVS, BIG) + dial(looks, FUEL, SMALL) + dial(looks, TEMP, SMALL)
    # Dark windows behind the lamps.
    for c in (FUEL, TEMP):
        for v in (4.1, 2.25):
            strip = rounded(c[0] - 2.62, v - 0.76, c[0] + 2.62, v + 0.76, 0.28)
            grown = rounded(c[0] - 2.68, v - 0.82, c[0] + 2.68, v + 0.82, 0.34)
            out += flat(looks.gloss, ring(strip, BOARD + 0.02), OUT) + loft(looks.well, [ring(grown, BOARD), ring(strip, BOARD + 0.05), ring(strip, BOARD + 0.02)])
    return out


def peg(looks):
    """Resets the trip counter."""
    rings = [(0.36, BOARD), (0.36, BOARD + 0.06), None, (0.20, BOARD + 0.06), (0.20, BOARD + 0.95), (0.17, BOARD + 1.03), (0.10, BOARD + 1.06), (0, BOARD + 1.07)]
    return loft(looks.hub, [p and ring(circle(*RESET, p[0], 20), p[1]) for p in rings])


def scales(looks, fastest, red):
    """What is printed on the two big dials."""
    out, W = [], looks.white
    r = BIG
    small = fastest > 240                                   # the figures stand closer together
    speed = lambda k: START + k * FULL / fastest
    for k in range(0, fastest + 1, 5):
        big, mid = k % 20 == 0, k % 10 == 0
        out += tick(W, SPEED, r - (.78 if big else .60 if mid else .42), r - .16, speed(k), .13 if big else .085 if mid else .05)
        if big:
            out += text(W, str(k), *polar(SPEED, r - (1.42 if k < 100 or k > 140 else 1.32), speed(k)), .50 if small else .60, .09 if small else .105)
    out += text(W, "km/h", SPEED[0], SPEED[1] + 1.95, .40, .065)
    out += text(W, "UNGEIST", SPEED[0], SPEED[1] - .98, .20, .036)
    revs = lambda k: START + k * PER_RPM
    for k in range(0, TOP_RPM + 1, 250):
        big, mid = k % 1000 == 0, k % 500 == 0
        out += tick(W, REVS, r - (.78 if big else .60 if mid else .42), r - .16, revs(k), .13 if big else .085 if mid else .05)
        if big:
            out += text(W, str(k // 1000), *polar(REVS, r - 1.40, revs(k)), .74, .13)
    out += text(W, "x1000/min", REVS[0], REVS[1] + 1.95, .34, .056)
    for far, near in ((.05, .155), (.80, .92)):
        out += band(looks.red, REVS, r - near, r - far, revs(red), revs(TOP_RPM))
    return out


def small_scales(looks):
    """Fuel, temperature and consumption."""
    out, W, s = [], looks.white, SMALL
    for i in range(9):
        a = -SWING + 2 * SWING * i / 8
        for c in (FUEL, TEMP):
            out += tick(W, c, s - (.58 if i % 4 == 0 else .36 if i % 2 == 0 else .28), s - .12, a, .10 if i % 4 == 0 else .055)
    out += band(looks.red, FUEL, s - .115, s - .03, -SWING, -SWING + 14) + band(looks.red, TEMP, s - .115, s - .03, SWING - 22, SWING)
    label = lambda c, what, a: text(W, what, *polar(c, s - .92, a), .34, .06)
    out += label(FUEL, "0", -SWING - 7) + label(FUEL, "1/2", 0) + label(FUEL, "1", SWING + 6) + label(TEMP, "C", -SWING - 7) + label(TEMP, "H", SWING + 7)
    for c, name in ((FUEL, "reserve"), (TEMP, "temp")):
        for path in icon(name):
            out += pen(W, [(c[0] + x * .40, c[1] - 1.45 + y * .40) for x, y in path], .05, printed(DIAL), OUT)
    # Consumption, in the foot of the rev counter.
    for k in (0, 10, 20, 30, 40):
        a = -ECON_SWING + 2 * ECON_SWING * k / ECON_TOP
        out += tick(W, ECON, ECON_R, ECON_R + (.26 if k % 20 == 0 else .18), a, .06)
        if k % 20 == 0:
            out += text(W, str(k), *polar(ECON, ECON_R + .52, a), .27, .048)
    out += band(W, ECON, ECON_R - .02, ECON_R + .02, -ECON_SWING, ECON_SWING)
    out += text(W, "l/100 km", REVS[0], REVS[1] - 1.42, .21, .036)
    cover = [(ECON[0] + x, ECON[1] + y) for x, y in solid.A(0, -.28, .62, .62, 5, 175, 16)]
    out += loft(looks.gloss, [ring(cover, DIAL), ring(cover, DIAL + .16), None, ring([(ECON[0], ECON[1] - .22)] * len(cover), DIAL + .16)], closed=False)
    return out


# ---------------------------------------------------------------- what moves

def needle(looks, c, angle, long, hub, base=DIAL, tail=0.0, wide=0.17):
    """A tapered blade with a ridge, and its cap."""
    low, top = base + 0.22, base + 0.36
    a = math.radians(angle)
    way, side = (math.sin(a), math.cos(a)), (math.cos(a), -math.sin(a))
    p = lambda along, across, n: at(c[0] + way[0] * along + side[0] * across, c[1] + way[1] * along + side[1] * across, n)
    ends = [(-tail, wide * 0.6), (long, wide * 0.28)]
    out = []
    for s in (-1, 1):
        q = [p(ends[0][0], 0, top), p(ends[0][0], s * ends[0][1], low), p(ends[1][0], s * ends[1][1], low), p(ends[1][0], 0, top - .05)]
        out += [(looks.needle, [(x, OUT, (0, 0)) for x in t]) for t in (((q[0], q[1], q[2]), (q[0], q[2], q[3])) if s > 0 else ((q[0], q[2], q[1]), (q[0], q[3], q[2])))]
    out += flat(looks.needle, [p(long, -ends[1][1], low), p(long, 0, top - .05), p(long, ends[1][1], low)], OUT)
    cap = [(hub, base + .05), (hub, base + .42), (hub * .93, base + .50), (hub * .72, base + .56), (hub * .35, base + .59), (0, base + .60)]
    return out + loft(looks.hub, [ring(circle(*c, r, 36), n) for r, n in cap])


def drum(looks, c, tenths=False):
    """One wheel of a counter, standing at 0. It turns around the direction to the right."""
    body, ink = (looks.tenth, looks.drum) if tenths else (looks.drum, looks.white)
    axle, sides, half = DIAL - 0.10 - DRUM, 30, PITCH / 2 - 0.018

    def on(u, s, r=DRUM):
        """u sideways, s along the skin upwards"""
        a = s / DRUM
        return at(c[0] + u, c[1] + r * math.sin(a), axle + r * math.cos(a)), tuple(math.cos(a) * o + math.sin(a) * w for o, w in zip(OUT, UP))
    out, turn = [], 2 * math.pi * DRUM
    for i in range(sides):
        a, b = on(-half, turn * i / sides), on(-half, turn * (i + 1) / sides)
        d, e = on(half, turn * i / sides), on(half, turn * (i + 1) / sides)
        out += [(body, [(*d, (0, 0)), (*e, (0, 0)), (*b, (0, 0))]), (body, [(*d, (0, 0)), (*b, (0, 0)), (*a, (0, 0))])]
    for k in range(10):
        # The next digit comes up from below.
        for m, t in write(ink, str(k), 0, 0, DIGIT, .062, lambda u, v: (u, v - turn * k / 10, 0), OUT):
            out.append((m, [(*on(p[0], p[1], DRUM + 0.012), (0, 0)) for p, _, _ in t]))
    return out


def build(looks):
    """(what stays, {part: printing of the big dials}, {needle: (centre, triangles)}, the same for the counters, the peg)"""
    fixed = housing(looks)
    lamps(looks, fixed)
    fixed += small_scales(looks)
    faces = {n: scales(looks, *f) for n, f in FACES.items()}
    dials = {"speed": (SPEED, needle(looks, SPEED, START, BIG - .55, .74)), "revs": (REVS, needle(looks, REVS, START, BIG - .55, .74)),
             "fuel": (FUEL, needle(looks, FUEL, -SWING, SMALL - .42, .42, wide=.13)), "temp": (TEMP, needle(looks, TEMP, -SWING, SMALL - .42, .42, wide=.13)),
             "econ": (ECON, needle(looks, ECON, -ECON_SWING, ECON_R - .02, .16, wide=.12, base=DIAL))}
    drums = {f"odo_{i}": (c, drum(looks, c)) for i, c in enumerate(ODOMETER)} | {f"trip_{i}": (c, drum(looks, c, i == 3)) for i, c in enumerate(TRIP)}
    return fixed, faces, dials, drums, peg(looks)


def clear(body):
    """Take the exported plate out of the body mesh. Returns its size and the carrier behind it, which also
    backs the air vents, with an opening for the new housing."""
    rows, carrier = [], []
    for p in body.pieces:
        box = [measured(body.pos[v]) for r in p for v in body.corners[r]]
        if all(-0.1 < u < WIDE + 0.1 and -0.1 < v < HIGH + 0.1 and -0.9 < n < 0.6 for u, v, n in box):
            rows += p
        elif all(-10 < u < 47 and -3 < v < 14 and -1.5 < n < -0.4 for u, v, n in box):
            carrier += p
    if not 2700 < len(rows) < 4200:
        raise SystemExit(f"patch failed: instrument plate {len(rows)}")
    body.gone.update(rows)
    if len(carrier) != 540:
        raise SystemExit(f"patch failed: instrument carrier {len(carrier)}")
    rest, left = body.take(carrier), []
    for axis, edge, side in ((0, 0.1, -1), (0, WIDE - 0.1, 1), (1, 0.1, -1), (1, HIGH - 0.1, 1)):
        away, rest = panels.clip(rest, lambda p: side * (measured(p)[axis] - edge))
        left += away
    return len(rows), left
