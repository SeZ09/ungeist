"""Other cars' instruments, each in place of the standard cluster: same opening in the dashboard, same warning lamps.

Ornias 200L: a dark window with glowing bars and figures. Ornias 200STX: amber figures under a round hood, the rev counter on the left.
Test 2: cream dials in walnut with a real clock. Sturm: the standard faces moved apart, with the boost gauge between them.
"""
import copy
import math

import cluster
import dash
import letters
import solid
from cluster import BIG, BOARD, DIAL, FULL, HIGH, MID, OUT, PER_RPM, SMALL, START, SWING, WIDE, at, band, plate, polar, printed, ring, tick
from solid import circle, loft, pen, rounded
from vectors import cross, dot, unit

LINE = cluster.SPEED[1]                                     # every big dial stands on this height, so the counters keep their axle
LEFT, RIGHT = MID - 6.3, MID + 6.3
GREEN, AMBER = [0.10, 0.95, 0.62], [1.0, 0.50, 0.10]
BARS, RED_FROM, SMALL_BARS = 29, 25, 8                      # of the digital rev counter: one for every 250 rpm
SEGMENTS = {"a": ((0, 1), (1, 1)), "b": ((1, 1), (1, .5)), "c": ((1, .5), (1, 0)), "d": ((0, 0), (1, 0)), "e": ((0, .5), (0, 0)), "f": ((0, 1), (0, .5)), "g": ((0, .5), (1, .5))}


def words(mat, text, u, v, high, style, n=DIAL):
    """Text in one of the badge typefaces, centred at (u, v)."""
    put = printed(n)
    shapes = letters.row(style, text, u - letters.measure(style, text, high) / 2, v - high / 2, high)
    return [(mat, [(put(*p), OUT, (0, 0)) for p in t]) for t in letters.triangles(shapes)]


def marks(ink, c, r, top, major, minor, angle, half=None, n=DIAL):
    """The lines of a scale from 0 to `top`."""
    out = []
    for i in range(round(top / minor) + 1):
        k = i * minor
        big, mid = abs(k / major - round(k / major)) < 1e-6, half and abs(k / half - round(k / half)) < 1e-6
        out += tick(ink, c, r - (.155 if big else .12 if mid else .08) * r, r - .16, angle(k), .12 if big else .075 if mid else .045, n)
    return out


def windows(speed):
    """The counters' openings in a speedometer of any place."""
    e, out = 0.05, []
    for row in (cluster.ODOMETER, cluster.TRIP):
        us = [speed[0] + u - cluster.SPEED[0] for u, _ in row]
        out.append((us[0] - cluster.PITCH / 2 - e, row[0][1] - 0.245, us[-1] + cluster.PITCH / 2 + e, row[0][1] + 0.245))
    return out


def drums(looks, speed):
    shift = speed[0] - cluster.SPEED[0]
    rows = [(f"odo_{i}", c, False) for i, c in enumerate(cluster.ODOMETER)] + [(f"trip_{i}", c, i == 3) for i, c in enumerate(cluster.TRIP)]
    return {n: cluster.drum(looks, (c[0] + shift, c[1]), last) for n, c, last in rows}


def spread(names, u, v, step):
    return {n: (u + step * (i - (len(names) - 1) / 2), v) for i, n in enumerate(names)}


# ---------------------------------------------------------------- Ornias 200L

def digital(looks, glow):
    """Nothing moves here: every bar is a lamp of its own."""
    k = copy.copy(looks)
    dark = dict(diffuseColor=[0.016, 0.034, 0.030, 1], roughnessFactor=0.4)
    k.board = glow.plain("digital_board", diffuseColor=[0.004, 0.006, 0.006, 1], roughnessFactor=0.16)
    on = {"scharf_digital": 1}
    green = glow.add("digital_print", None, on, [0.05, 0.50, 0.32], diffuseColor=[0.10, 0.17, 0.15, 1], roughnessFactor=0.5)
    amber = glow.add("digital_amber", None, on, [0.70, 0.30, 0.05], diffuseColor=[0.18, 0.11, 0.05, 1], roughnessFactor=0.5)
    n = BOARD + 0.03
    block = lambda mat, u0, v0, u1, v1, w1=None: [(mat, [(at(*p, n), OUT, (0, 0)) for p in t]) for q in [[(u0, v0), (u1, v0), (u1, w1 or v1), (u0, v1)]] for t in (q[:3], [q[0], q[2], q[3]])]
    lamp = lambda what, tint, unlit=dark: glow.add(f"digital_{what}", None, {f"scharf_dg_{what}": 1}, tint, **unlit)
    red, off = [1.0, 0.07, 0.03], dict(dark, diffuseColor=[0.050, 0.012, 0.010, 1])
    out = cluster.surround(k) + plate(k.board, cluster.INSIDE, [], BOARD)
    wide, first, low = 1.085, 2.35, 8.25
    top = lambda i: low + 1.45 + 2.45 * (i / (BARS - 1)) ** 1.35
    for i in range(BARS):
        u = first + wide * i
        out += block(lamp(f"r{i}", red if i >= RED_FROM else GREEN, off if i >= RED_FROM else dark), u, low, u + wide * .72, top(i), top(i + .72))
    for i in range(8):
        out += words(green, str(i), first + wide * 4 * i + .36, 7.62, .55, "slim", BOARD)
    out += solid.write(green, "x1000 RPM", 14.6, 11.95, .36, .06, printed(BOARD), OUT)
    for what, text, u, ends in (("f", "FUEL", 2.35, "EF"), ("t", "TEMP", 27.2, "CH")):
        out += words(amber, text, u + letters.measure("slim", text, .5) / 2, 6.35, .5, "slim", BOARD)
        for i in range(SMALL_BARS):
            warn = i == 0 if what == "f" else i == SMALL_BARS - 1
            out += block(lamp(f"{what}{i}", red if warn else GREEN, off if warn else dark), u + .82 * i, 4.35, u + .82 * i + .62, 5.75)
        out += words(green, ends[0], u + .3, 3.72, .48, "slim", BOARD) + words(green, ends[1], u + .82 * 7 + .3, 3.72, .48, "slim", BOARD)
    w, h, thick, gap = 1.75, 3.1, .44, .07
    for i in range(3):
        u = 12.6 + 2.95 * i
        for s, ((x0, y0), (x1, y1)) in SEGMENTS.items():
            a, b = (u + x0 * w + .16 * y0 * h * .6, 3.85 + y0 * h), (u + x1 * w + .16 * y1 * h * .6, 3.85 + y1 * h)
            d = (b[0] - a[0], b[1] - a[1])
            size = math.hypot(*d)
            d, e = (d[0] / size, d[1] / size), thick / 2
            p = lambda along, side: (a[0] + d[0] * along - d[1] * side, a[1] + d[1] * along + d[0] * side)
            hexagon = [p(gap, 0), p(gap + e, -e), p(size - gap - e, -e), p(size - gap, 0), p(size - gap - e, e), p(gap + e, e)]
            out += solid.flat(lamp(f"{i}{s}", GREEN), [at(*q, n) for q in hexagon], OUT)
    out += solid.write(green, "km/h", 22.9, 4.1, .62, .10, printed(BOARD), OUT)
    lamps = spread(["low", "fog", "bulb", "reserve", "door", "belt"], 7.4, 1.95, 1.75) | spread(["oil", "battery", "brake", "temp", "stop", "washer"], WIDE - 7.4, 1.95, 1.75)
    cluster.lamps(k, out, lamps | {"left": (4.0, 12.0), "high": (5.6, 11.95), "right": (7.2, 12.0)})
    return out, {}, {}


# ---------------------------------------------------------------- Ornias 200STX

def arched(looks, glow):
    k = copy.copy(looks)
    lit = {"taillight_filament": 1}
    k.white = glow.add("arched_print", None, lit, [0.95, 0.36, 0.05], diffuseColor=[0.93, 0.56, 0.20, 1], roughnessFactor=0.6)
    k.needle = glow.add("arched_needle", None, lit, [1, 0.10, 0.02], diffuseColor=[0.92, 0.10, 0.035, 1], roughnessFactor=0.45)
    k.ring = glow.plain("arched_ring", diffuseColor=[0.085, 0.087, 0.092, 1], roughnessFactor=0.42)
    badge = glow.plain("arched_badge", diffuseColor=[0.70, 0.71, 0.73, 1], roughnessFactor=0.5)
    fuel, temp, s = (WIDE - 3.95, 6.75), (3.95, 6.75), SMALL
    revs, speed = (LEFT, LINE), (RIGHT, LINE)
    arch = [(WIDE - 1.7, .95), (WIDE - 1.17, 1.17), (WIDE - .95, 1.7), (WIDE - .95, 4.4)] + [(WIDE / 2 + (WIDE / 2 - 9.6) + 8.65 * math.cos(a), 4.4 + 8.0 * math.sin(a)) for a in (math.pi / 2 * i / 10 for i in range(1, 11))]
    arch = arch + [(WIDE - u, v) for u, v in arch[::-1]]
    holes = [circle(*c, r + .27) for c, r in ((speed, BIG), (revs, BIG), (fuel, s), (temp, s))]
    out = cluster.surround(k) + plate(k.board, cluster.INSIDE, holes, BOARD) + plate(k.frame, cluster.INSIDE, [arch], BOARD + .75)
    out += loft(k.frame, [ring(arch, BOARD + .75), ring(arch, BOARD + .70), ring(arch, BOARD)])
    out += cluster.dial(k, speed, BIG, windows(speed)) + cluster.dial(k, revs, BIG) + cluster.dial(k, fuel, s) + cluster.dial(k, temp, s)
    kmh, rpm = lambda v: START + v * FULL / 200, lambda v: START + v * 1000 * PER_RPM
    out += marks(k.white, speed, BIG, 200, 20, 5, kmh, 10) + marks(k.white, revs, BIG, 8, 1, .25, rpm, .5)
    for v in range(0, 201, 20):
        out += words(k.white, str(v), *polar(speed, BIG - 1.42, kmh(v)), .60, "square")
    for v in range(9):
        out += words(k.white, str(v), *polar(revs, BIG - 1.42, rpm(v)), .84, "square")
    for far, near in ((.05, .155), (.80, .92)):
        out += band(k.red, revs, BIG - near, BIG - far, rpm(7), rpm(8))
    out += solid.write(k.white, "km/h", speed[0], LINE + 1.9, .40, .065, printed(DIAL), OUT) + solid.write(k.white, "x1000 r/min", revs[0], LINE - 2.3, .32, .052, printed(DIAL), OUT)
    for c, low, high, name in ((fuel, "E", "F", "reserve"), (temp, "C", "H", "temp")):
        for i in range(5):
            out += tick(k.white, c, s - (.58 if i % 2 == 0 else .34), s - .12, -SWING + SWING / 2 * i, .10 if i % 2 == 0 else .055)
        out += words(k.white, low, *polar(c, s - .95, -SWING - 7), .44, "square") + words(k.white, high, *polar(c, s - .95, SWING + 7), .44, "square")
        for path in cluster.icon(name):
            out += pen(k.white, [(c[0] + x * .40, c[1] - 1.35 + y * .40) for x, y in path], .05, printed(DIAL), OUT)
    out += band(k.red, fuel, s - .115, s - .03, -SWING, -SWING + 14) + band(k.red, temp, s - .115, s - .03, SWING - 22, SWING)
    out += words(badge, "200STX", MID, 4.15, .46, "slant", BOARD)
    lamps = {n: (4.0 + 1.55 * (i % 3 - 1), (3.28, 1.8)[i // 3]) for i, n in enumerate(("low", "fog", "bulb", "reserve", "door", "belt"))}
    lamps |= {n: (WIDE - 4.0 + 1.55 * (i % 3 - 1), (3.28, 1.8)[i // 3]) for i, n in enumerate(("oil", "battery", "brake", "temp", "stop", "washer"))}
    cluster.lamps(k, out, lamps | {n: cluster.LAMPS[n] for n in ("left", "high", "right")}, k=.46)
    long = BIG - .55
    needles = {"speed": (speed, cluster.needle(k, speed, START, long, .62, tail=1.0), "wheelspeed", -3.6 * FULL / 200, 0, 208 / 3.6),
               "revs": (revs, cluster.needle(k, revs, START, long, .62, tail=1.0), "scharf_revs", -PER_RPM, 0, 8200),
               "fuel": (fuel, cluster.needle(k, fuel, -SWING, s - .42, .36, wide=.12), "scharf_fuel", -2 * SWING, 0, 1),
               "temp": (temp, cluster.needle(k, temp, -SWING, s - .42, .36, wide=.12), *warm())}
    return out, needles, drums(k, speed)


def warm():
    return "scharf_temp", -2 * SWING / (cluster.HOT - cluster.COLD), cluster.COLD, cluster.HOT


# ---------------------------------------------------------------- Test 2

def classic(looks, glow, wood):
    k = copy.copy(looks)
    lit = {"taillight_filament": 1}
    k.dial = glow.add("classic_dial", None, lit, [0.16, 0.115, 0.055], diffuseColor=[0.80, 0.735, 0.585, 1], roughnessFactor=0.65)
    k.white = glow.plain("classic_ink", diffuseColor=[0.050, 0.030, 0.020, 1], roughnessFactor=0.7)
    k.needle = glow.plain("classic_needle", diffuseColor=[0.27, 0.020, 0.022, 1], roughnessFactor=0.4)
    k.ring = glow.plain("classic_ring", "chromefixture", diffuseColor=[0.78, 0.78, 0.79, 1], roughnessFactor=0.10, metallicFactor=1)
    k.well = glow.plain("classic_well", diffuseColor=[0.42, 0.37, 0.28, 1], roughnessFactor=0.5)
    k.frame = looks.frame
    speed, revs, s = (LEFT, LINE), (RIGHT, LINE), SMALL
    fuel, temp, volt, clock = (3.80, 9.45), (3.80, 3.90), (WIDE - 3.80, 9.45), (WIDE - 3.80, 3.90)
    small = (fuel, temp, volt, clock)
    out = cluster.surround(k) + plate(wood, cluster.INSIDE, [circle(*c, r + .27) for c, r in [(speed, BIG), (revs, BIG), *((c, s) for c in small)]], BOARD)
    for c, r in [(speed, BIG), (revs, BIG), *((c, s) for c in small)]:
        out += cluster.dial(k, c, r, windows(speed) if c == speed else ())
        wide = r + .27                                      # the bright ring is broader than the standard one
        out += loft(k.ring, [ring(circle(*c, q), n) for q, n in ((wide + .30, BOARD), (wide + .27, BOARD + .16), (wide + .15, BOARD + .24), (wide + .02, BOARD + .20), (wide - .02, BOARD))])
    kmh, rpm = lambda v: START + v * FULL / 240, lambda v: START + v * FULL / 7
    out += marks(k.white, speed, BIG, 240, 40, 10, kmh, 20) + marks(k.white, revs, BIG, 7, 1, .25, rpm, .5)
    for v in range(0, 241, 40):
        out += words(k.white, str(v), *polar(speed, BIG - 1.50, kmh(v)), .72, "serif")
    for v in range(8):
        out += words(k.white, str(v), *polar(revs, BIG - 1.42, rpm(v)), .86, "serif")
    out += band(k.red, revs, BIG - .42, BIG - .16, rpm(6), rpm(7), DIAL - .006)
    out += words(k.white, "km", speed[0] - .42, LINE + 1.9, .36, "serif") + words(k.white, "h", speed[0] + .72, LINE + 1.9, .36, "serif")
    out += pen(k.white, [(speed[0] + .14, LINE + 1.62), (speed[0] + .36, LINE + 2.20)], .045, printed(DIAL), OUT)
    out += words(k.white, "giri x 1000", revs[0], LINE + 1.9, .34, "serif")
    dial = lambda c, labels, what_: [t for i in range(9) for t in tick(k.white, c, s - (.52 if i % 4 == 0 else .30), s - .12, -SWING + 2 * SWING * i / 8, .085 if i % 4 == 0 else .045)] \
        + [t for a, what in zip((-SWING - 5, 0, SWING + 5), labels) for t in words(k.white, what, *polar(c, s - .98, a), .42, "serif")] + words(k.white, what_, c[0], c[1] - 1.2, .28, "serif")
    out += dial(fuel, ("0", "", "1"), "benzina") + dial(temp, ("50", "90", "130"), "acqua") + dial(volt, ("8", "12", "16"), "volt")
    out += solid.write(k.white, "1/2", *polar(fuel, s - .95, 0), .36, .05, printed(DIAL), OUT)
    for i in range(12):
        out += tick(k.white, clock, s - (.20 if i % 3 == 0 else .32), s - .10, 30 * i, .045 if i % 3 == 0 else .06)
    for a, what in ((0, "XII"), (90, "III"), (180, "VI"), (270, "IX")):
        out += words(k.white, what, *polar(clock, s - (.66 if a % 180 == 0 else .74), a), .46, "serif")
    lamps = {n: (revs[0] + 1.25 * (i % 3 - 1), LINE - (1.55, 2.75)[i // 3]) for i, n in enumerate(("fog", "bulb", "door", "belt", "washer", "stop"))}
    cluster.lamps(k, out, lamps, DIAL, .40)
    cluster.lamps(k, out, {"reserve": (fuel[0], fuel[1] - 1.75), "temp": (temp[0], temp[1] - 1.75)}, DIAL, .26)
    wooden = {"low": (MID - 2.75, 1.85), "oil": (MID - 1.4, 1.85), "battery": (MID + 1.4, 1.85), "brake": (MID + 2.75, 1.85), **{n: cluster.LAMPS[n] for n in ("left", "high", "right")}}
    for c in wooden.values():                               # small dark windows in the wood
        out += solid.flat(k.gloss, ring(circle(*c, .60, 28), BOARD + .02), OUT) + loft(k.ring, [ring(circle(*c, r, 28), n) for r, n in ((.70, BOARD), (.68, BOARD + .07), (.60, BOARD + .07), (.58, BOARD + .01))])
    cluster.lamps(k, out, wooden, k=.40)
    long = BIG - .75
    hand = lambda reach, wide, lift: cluster.needle(k, clock, 0, reach, .20, base=DIAL + lift, tail=.35, wide=wide)
    needles = {"speed": (speed, cluster.needle(k, speed, START, long, .50, tail=1.1, wide=.14), "wheelspeed", -3.6 * FULL / 240, 0, 248 / 3.6),
               "revs": (revs, cluster.needle(k, revs, START, long, .50, tail=1.1, wide=.14), "scharf_revs", -FULL / 7000, 0, 7200),
               "fuel": (fuel, cluster.needle(k, fuel, -SWING, s - .55, .26, tail=.5, wide=.10), "scharf_fuel", -2 * SWING, 0, 1),
               "temp": (temp, cluster.needle(k, temp, -SWING, s - .55, .26, tail=.5, wide=.10), *warm()),
               "volt": (volt, cluster.needle(k, volt, -SWING, s - .55, .26, tail=.5, wide=.10), "scharf_volt", -2 * SWING / 8, 8, 16),
               "hour": (clock, hand(1.15, .20, 0), "scharf_clock_h", -1, 0, 360), "minute": (clock, hand(1.75, .14, .16), "scharf_clock_m", -1, 0, 360)}
    return out, needles, drums(looks, speed)


# ---------------------------------------------------------------- Sturm

BOOST = (-120, 120, -1.0, 1.0)                              # from and to, in degrees and bar


def boost_face(k, c, r, text=None, place=None, n=None):
    """What is printed on the boost gauge: from minus one to one bar, red from 0.7. Also used by the pods."""
    a0, a1, lo, hi = BOOST
    angle = lambda v: a0 + (v - lo) * (a1 - a0) / (hi - lo)
    put = place or printed(DIAL)
    way, line = n or OUT, lambda a, r0, r1, w, mat: pen(mat, [polar(c, r0, a), polar(c, r1, a)], w, put, way, caps=False)
    out = []
    for i in range(21):
        v = lo + .1 * i
        out += line(angle(v), r * (.76 if i % 5 == 0 else .86), r * .95, r * (.045 if i % 5 == 0 else .024), k.red if v > .69 else k.white)
    for v, what in ((-1, "-1"), (0, "0"), (.5, "0.5"), (1, "1")):
        u, w = polar(c, r * .60, angle(v))
        out += solid.write(k.white, what, u, w, r * .20, r * .034, put, way)
    out += solid.write(k.white, "bar", c[0], c[1] - r * .60, r * .15, r * .026, put, way) if text is None else text
    for i in range(6):
        a, b = angle(.7 + .05 * i), angle(.75 + .05 * i)
        out += solid.flat(k.red, [put(*polar(c, q, x)) for q, x in ((r * .95, a), (r * .95, b), (r * .99, b), (r * .99, a))][::-1], way)
    return out


def sturm(looks, glow, gold):
    k = copy.copy(looks)
    big, s = 4.28, SMALL
    fuel, speed, boost, revs, temp = (3.57, 8.0), (10.86, LINE), (MID, 8.05), (WIDE - 10.86, LINE), (WIDE - 3.57, 8.0)
    sizes = ((fuel, s), (speed, big), (boost, s), (revs, big), (temp, s))
    out = cluster.surround(k) + plate(k.board, cluster.INSIDE, [circle(*c, r + .27) for c, r in sizes], BOARD)
    bright = glow.plain("boost_ring", "chromefixture", diffuseColor=[0.78, 0.78, 0.79, 1], roughnessFactor=0.12, metallicFactor=1)
    for c, r in sizes:
        own = copy.copy(k)
        own.ring = bright if c == boost else k.ring
        out += cluster.dial(own, c, r, windows(speed) if c == speed else ())
    kmh, rpm = lambda v: START + v * FULL / 260, lambda v: START + v * 1000 * PER_RPM
    out += marks(k.white, speed, big, 260, 20, 10, kmh) + marks(k.white, revs, big, 8, 1, .25, rpm, .5)
    for v in range(0, 261, 20):
        out += solid.write(k.white, str(v), *polar(speed, big - 1.20, kmh(v)), .44, .075, printed(DIAL), OUT)
    for v in range(9):
        out += solid.write(k.white, str(v), *polar(revs, big - 1.20, rpm(v)), .62, .11, printed(DIAL), OUT)
    for far, near in ((.05, .155), (.66, .77)):
        out += band(k.red, revs, big - near, big - far, rpm(6.2), rpm(8))
    out += solid.write(k.white, "km/h", speed[0], LINE + 1.55, .36, .058, printed(DIAL), OUT) + solid.write(k.white, "x1000/min", revs[0], LINE + 1.55, .30, .05, printed(DIAL), OUT)
    for c, low, high, name in ((fuel, "0", "1", "reserve"), (temp, "C", "H", "temp")):
        for i in range(9):
            out += tick(k.white, c, s - (.58 if i % 4 == 0 else .36 if i % 2 == 0 else .28), s - .12, -SWING + 2 * SWING * i / 8, .10 if i % 4 == 0 else .055)
        out += solid.write(k.white, low, *polar(c, s - .92, -SWING - 7), .34, .06, printed(DIAL), OUT) + solid.write(k.white, high, *polar(c, s - .92, SWING + 7), .34, .06, printed(DIAL), OUT)
        for path in cluster.icon(name):
            out += pen(k.white, [(c[0] + x * .40, c[1] - 1.45 + y * .40) for x, y in path], .05, printed(DIAL), OUT)
    out += band(k.red, fuel, s - .115, s - .03, -SWING, -SWING + 14) + band(k.red, temp, s - .115, s - .03, SWING - 22, SWING)
    out += boost_face(k, boost, s)
    out += solid.write(k.white, "LADEDRUCK", MID, 4.85, .28, .045, printed(BOARD), OUT) + words(gold, "WOLFRATH", MID, 4.05, .48, "wide", BOARD)
    lamps = {n: (3.55 + 1.6 * (i % 3 - 1), (4.0, 2.25)[i // 3]) for i, n in enumerate(("low", "fog", "bulb", "reserve", "door", "belt"))}
    lamps |= {n: (WIDE - 3.55 + 1.6 * (i % 3 - 1), (4.0, 2.25)[i // 3]) for i, n in enumerate(("oil", "battery", "brake", "temp", "stop", "washer"))}
    cluster.lamps(k, out, lamps | {n: cluster.LAMPS[n] for n in ("left", "high", "right")}, k=.48)
    long = big - .48
    needles = {"speed": (speed, cluster.needle(k, speed, START, long, .66), "wheelspeed", -3.6 * FULL / 260, 0, 268 / 3.6),
               "revs": (revs, cluster.needle(k, revs, START, long, .66), "scharf_revs", -PER_RPM, 0, 8200),
               "fuel": (fuel, cluster.needle(k, fuel, -SWING, s - .42, .42, wide=.13), "scharf_fuel", -2 * SWING, 0, 1),
               "temp": (temp, cluster.needle(k, temp, -SWING, s - .42, .42, wide=.13), *warm()),
               "boost": (boost, cluster.needle(k, boost, BOOST[0], s - .45, .38, tail=.55, wide=.15), "scharf_boost", -120, -1, 1)}
    return out, needles, drums(k, speed)


def onto(tris, p):
    """Something drawn on the cluster around (0, 0), laid onto another plane: the dials' depth becomes its surface."""
    def point(q):
        u, v, n = cluster.measured(q)
        return p.at(u, v, n - DIAL)
    turn = lambda n: tuple(dot(n, cluster.RIGHT) * r + dot(n, cluster.UP) * u + dot(n, OUT) * o for r, u, o in zip(p.r, p.u, p.n))
    return [(m, [(point(q), turn(n), uv) for q, n, uv in t]) for m, t in tris]


def towards(c, eye=(-33.2, -20.2, 94.3), up=(0, 0, 1)):
    """A plane at a place, turned to the driver."""
    n = unit(solid.sub(eye, c))
    right = unit(cross(up, n))
    return dash.Panel(c, right, cross(n, right))


def small_gauge(k, c, r, label, lo, hi, unit_, red):
    """Half a circle with three figures, as on the cluster."""
    ink, angle = k.instruments.white, lambda v: -SWING + 2 * SWING * (v - lo) / (hi - lo)
    out = cluster.dial(k.instruments, c, r)
    for i in range(11):
        out += tick(ink, c, r * (.74 if i % 5 == 0 else .84), r * .94, -SWING + 2 * SWING * i / 10, .07 if i % 5 == 0 else .04)
    for v in (lo, hi):
        out += solid.write(ink, str(v), *polar(c, r * .62, angle(v) * 1.12), r * .19, r * .034, printed(DIAL), OUT)
    out += band(k.instruments.red, c, r * .95, r * .99, angle(red[0]), angle(red[1]))
    return out + solid.write(ink, label, c[0], c[1] - r * .44, r * .15, r * .027, printed(DIAL), OUT) + solid.write(ink, unit_, c[0], c[1] - r * .70, r * .14, r * .025, printed(DIAL), OUT)


def chromed(k):
    """The cluster's looks with the bright rings that Wolfrath uses."""
    own = copy.copy(k)
    own.instruments = copy.copy(k.instruments)
    own.instruments.ring = k.chrome
    return own


def pod(k):
    """One gauge on the windscreen pillar. Returns (what stays, {name: (its plane, the needle, what moves it, degrees per unit, from, to)})"""
    k, r = chromed(k), 2.55
    p = towards((-58.6, 42.0, 97.2))
    body = solid.lathe(k.satin, p.o, p.n, [(1.4, -5.2), (2.5, -4.0), (3.15, -1.8), (3.25, .6), (3.15, 1.25), (2.95, 1.35), (2.85, 1.2)], 48)
    foot = solid.hose(k.satin, [p.at(0, 0, -3.5), p.at(-2.2, 1.0, -4.8), (-64.8, 46.0, 98.2)], 1.5, 14, 5)
    face = cluster.dial(k.instruments, (0, 0), r) + boost_face(k.instruments, (0, 0), r)
    needle = cluster.needle(k.instruments, (0, 0), BOOST[0], r - .5, .42, tail=.6, wide=.16)
    return body + foot + onto(face, p), {"needle": (p, onto(needle, p), "scharf_boost", -120, -1, 1)}


def panel(k):
    """Three gauges in a box on the dashboard, above the radio."""
    k, r, s, x = chromed(k), 2.55, 2.0, -3.0
    y, z, *_ = dash.lip(x)
    p = towards((x, y + 4.0, z + 3.35))
    spots = {"boost": (-5.0, 0.25), "oil": (0.38, 0.35), "heat": (5.25, 0.35)}
    shape = lambda g, v=0: rounded(-8.5 - g, -3.45 - g + v, 8.5 + g, 3.55 + g, max(.3, 1.0 + g), 6)
    front = BOARD - DIAL                                    # the dials lie as deep as in the cluster
    out = loft(k.satin, [p.ring(shape(-.9, .2), -4.6), p.ring(shape(-.1), -3.2), p.ring(shape(0), .6), p.ring(shape(-.12), front - .1), p.ring(shape(-.3), front), p.ring(shape(-.42), front)])
    out += solid.disc(k.satin, p.ring(shape(-.9, .2), -4.6)[::-1])
    out += p.plate(k.black, shape(-.42), [circle(*c, q + .27) for c, q in zip(spots.values(), (r, s, s))], front)
    face = cluster.dial(k.instruments, spots["boost"], r) + boost_face(k.instruments, spots["boost"], r)
    face += small_gauge(k, spots["oil"], s, "bar", 0, 5, "OIL", (0, .8)) + small_gauge(k, spots["heat"], s, "°C", 50, 150, "OIL", (130, 150))
    out += onto(face, p) + [(k.gold, [(p.at(*q, front + .03), p.n, (0, 0)) for q in t]) for t in letters.triangles(letters.row("wide", "WOLFRATH STURM", 3.05 - letters.measure("wide", "WOLFRATH STURM", .36) / 2, -2.72, .36))]
    needles = {}
    for n, (c, q, func, rate, lo, hi) in {"boost": (spots["boost"], r, "scharf_boost", -120, -1, 1), "oil": (spots["oil"], s, "scharf_oil", -2 * SWING / 5, 0, 5), "heat": (spots["heat"], s, "scharf_oil_temp", -2 * SWING / 100, 50, 150)}.items():
        own = dash.Panel(p.at(*c, 0), p.r, p.u)
        needles[n] = own, onto(cluster.needle(k.instruments, (0, 0), BOOST[0] if n == "boost" else -SWING, q - .5, .36, tail=.5, wide=.14), own), func, rate, lo, hi
    return out, needles


def parts(kit, looks, k, standard):
    """[(slot, key, title, value, [(mesh, group)], jbeam text)], meshes. standard: (its rows, its frames, its mesh)"""
    uid, glow, table = kit.uid, kit.glow, []
    mesh = {f"{uid}_cluster": standard[2]}
    slot = f'\t\t"slots": [\n\t\t\t["type", "default", "description"],\n\t\t\t["scharf_dials", "scharf_dials_standard_{uid}", "Speedometer and Rev Counter"],\n\t\t],\n'
    table.append(("scharf_cluster", "standard", "Ungeist Instruments", 0, [("cluster", "CarBody")], slot + kit.tied(standard[1]) + kit.props(standard[0])))
    for key, title, (fixed, needles, counters), more in (
            ("digital", "Ornias 200L: Digital", digital(looks, glow), '\t\t"scharfDigital": {"fitted":true},\n'), ("arched", "Ornias 200STX: Amber on Black", arched(looks, glow), ""),
            ("classic", "Test 2: Cream Dials in Walnut", classic(looks, glow, k.wood["burr"]), ""), ("boost", "Wolfrath Sturm: with Boost Gauge", sturm(looks, glow, k.gold), "")):
        mesh[f"{uid}_cluster_{key}"] = fixed
        frames, rows = [], []
        for n, (c, tris, func, rate, lo, hi) in needles.items():
            f = kit.Frame(uid, f"{key}_{n}", kit.world(at(*c, DIAL)), cluster.FACE, (-1, 0, 0))
            frames.append(f)
            rest = -rate * lo
            mesh[f"{uid}_{key}_{n}"] = f.local(tris, kit.world, rest)
            rows.append(f.row(func, f"{uid}_{key}_{n}", rate, lo, hi))
        for n, tris in counters.items():
            f = kit.counters[n.split("_")[0]]
            mesh[f"{uid}_{key}_{n}"] = f.local(tris, kit.world)
            rows.append(f.row(f"scharf_{n}", f"{uid}_{key}_{n}", 36, 0, 10))
        table.append(("scharf_cluster", key, title, 0 if key != "boost" else 420, [(f"cluster_{key}", "CarBody")], more + (kit.tied(frames) if frames else "") + (kit.props(rows) if rows else "")))
    return table, mesh
