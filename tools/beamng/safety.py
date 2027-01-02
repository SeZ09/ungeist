"""Front seat belts that can be buckled, and the tape in the radio.

The game cannot stretch a mesh, so each state is a mesh of its own that is only there while a value is set (Glow.show).
"""
import io
import math
import wave

import numpy as np

import solid
from solid import loft
from vectors import cross, dot, unit


class Belts:
    """Each part of a belt twice: hanging on its pillar, or across the seat."""

    def __init__(self, glow, looks):
        self.ends = {}
        self.mats = {(s, m, worn): glow.show(f"belt_{'l' if s < 0 else 'r'}_{n}_{'worn' if worn else 'rest'}", f"scharf_belt_{'l' if s < 0 else 'r'}", *((m, looks.gone) if worn else (looks.gone, m)))
                     for s in (-1, 1) for n, m in (("strap", looks.belt), ("tongue", looks.satin), ("metal", looks.zinc)) for worn in (0, 1)}
        looks.repeat |= {k: looks.repeat[m] for (s, m, w), k in self.mats.items() if m in looks.repeat}


def hits(tris, p, d):
    """How far along d the last of the triangles is, or 0."""
    a, u, v = tris
    d, p = np.array(d), np.array(p)
    h = np.cross(d, v)
    det = (u * h).sum(1)
    ok = np.abs(det) > 1e-9
    f = np.where(ok, 1 / np.where(ok, det, 1), 0)
    s = p - a
    b = f * (s * h).sum(1)
    q = np.cross(s, u)
    c = f * (q @ d)
    t = f * (v * q).sum(1)
    t = t[ok & (b >= 0) & (c >= 0) & (b + c <= 1) & (t > 0)]
    return float(t.max()) if len(t) else 0.0


def taut(tris, a, b, out, wide, steps=40):
    """A strap pulled from a to b over the seat: straight wherever nothing is in the way. out: which way is up from the seat."""
    along = unit(solid.sub(b, a))
    out = unit(tuple(o - dot(out, along) * w for o, w in zip(out, along)))
    side = cross(along, out)
    need = []
    for i in range(steps + 1):
        t = i / steps
        c = solid.mix(a, b, t)
        ends = min(1, 12 * t, 12 * (1 - t))                 # it starts and ends where it is fastened
        lift = max(hits(tris, tuple(x + w * y for x, y in zip(c, side)), out) for w in (-wide / 2, -wide / 4, 0, wide / 4, wide / 2))
        need.append((t, ends * (lift + 0.35) if lift else 0.0))
    hull = []
    for q in need:                                          # the upper hull is what a rope would do
        while len(hull) > 1 and (hull[-1][1] - hull[-2][1]) * (q[0] - hull[-2][0]) <= (q[1] - hull[-2][1]) * (hull[-1][0] - hull[-2][0]):
            hull.pop()
        hull.append(q)
    xs, ys = zip(*hull)
    line = [tuple(x + float(np.interp(t, xs, ys)) * y for x, y in zip(solid.mix(a, b, t), out)) for t, _ in need]
    return line, out, side


def strap(mat, line, out, side, wide):
    rings = []
    for c in line:
        p = lambda w, o: tuple(x + w * a + o * b for x, a, b in zip(c, side, out))
        rings.append([p(-wide / 2, 0), p(-wide / 2, 0.13), p(wide / 2, 0.13), p(wide / 2, 0)])
    tris = loft(mat, rings, smooth=False)
    ahead = sum(dot(t[0][1], out) * (dot(t[0][0], out) - dot(line[len(line) // 2], out)) for _, t in tris)
    return tris if ahead > 0 else loft(mat, [r[::-1] for r in rings], smooth=False)


def worn(looks, belts, chairs, buckle):
    """Both front belts across their seats. buckle: {side: where the tongue goes in}"""
    out = []
    corners = np.array([[p for p, _, _ in t] for _, t in chairs])
    for s, (loop, anchor) in belts.ends.items():
        near = corners[(corners[:, :, 0].mean(1) * s > 0) & (corners[:, :, 1].min(1) > -45)]
        tris = near[:, 0], near[:, 1] - near[:, 0], near[:, 2] - near[:, 0]
        b = buckle[s]
        cloth, plastic, metal = (belts.mats[s, m, 1] for m in (looks.belt, looks.satin, looks.zinc))
        end = (b[0], b[1], b[2] + 4.2)
        out += strap(cloth, *taut(tris, loop, end, (0, 0.8, 0.6), 4.7), 4.7)
        # Over the lap, down past the outer edge of the seat, and back along its side to the sill.
        edge = (anchor[0], 1.5, 37.0)
        line, up, side = taut(tris, end, edge, (0, 0.5, 0.87), 4.7)
        out += strap(cloth, line, up, side, 4.7)
        way = unit(solid.sub(anchor, edge))
        out += strap(cloth, [solid.mix(edge, anchor, i / 8) for i in range(9)], (s, 0, 0), cross(way, (s, 0, 0)), 4.7)
        out += solid.case(plastic, (b[0] - 1.0, b[1] - 3.0, b[2] + 2.8), (b[0] + 1.0, b[1] + 3.0, b[2] + 5.4), r=0.7, edge=0.35)
        out += solid.case(metal, (b[0] - 0.16, b[1] - 1.25, b[2] - 0.6), (b[0] + 0.16, b[1] + 1.25, b[2] + 3.0), r=0.12, edge=0.08)
    return out


def buckles(kit):
    """Where to click; comes with the standard seats, because the buckets have harnesses."""
    zero = {"x": 0, "y": 0, "z": 0}
    nodes, rows, links = {}, [], []
    for s, at in kit.buckle.items():
        n = "belt_" + ("l" if s < 0 else "r")
        at = (at[0], at[1], at[2] + 2.5)                    # where a hand reaches for it
        f = kit.Frame(kit.uid, n, kit.world(at), kit.world((1, 0, 0), True), kit.world((0, -1, 0), True))
        nodes |= f.nodes()
        rows.append([f"scharf_{n}", *f.nodes(), "sphere", 0.06, zero, zero, zero, zero, {"mesh": f"{kit.uid}_seats_rear"}])
        links.append([f"scharf_{n}", "action0", f"scharf_{n}"])
    return kit.structure(nodes, {"weight": 0.1, "spring": 20000, "damp": 10, "deform": 10000, "strength": '"FLT_MAX"'}) + kit.triggers(rows, links)


def wav(sound, rate):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(sound, -1, 1) * 30000).astype("<i2").tobytes())
    return out.getvalue()


def door_sounds(rate=44100):
    """(opening, shutting) of a heavy door: the lock's claw, the rubber, the sheet metal behind the lining."""
    rng = np.random.default_rng(200)
    t = np.arange(int(0.62 * rate)) / rate

    def band(x, lo, hi):
        f = np.fft.rfftfreq(len(x), 1 / rate)
        return np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 6) / np.sqrt(1 + (f / hi) ** 6), len(x))

    def hit(at, lo, hi, fade, loud, rise=0.0012):
        s = np.maximum(0, t - at)
        x = band(rng.normal(size=len(t)), lo, hi)
        return loud * x / x.std() * np.minimum(1, s / rise) * np.exp(-s / fade) * (t >= at)

    def ring(at, f, fade, loud, drop=0.0):
        s = np.maximum(0, t - at)
        return loud * np.sin(2 * np.pi * (f * s + drop * (1 - np.exp(-s / 0.02)))) * np.exp(-s / fade) * (t >= at) * np.minimum(1, s / 0.002)
    shut = ring(0.012, 64, 0.085, 1.0, 1.2) + ring(0.012, 103, 0.060, 0.55) + ring(0.014, 171, 0.040, 0.30) + hit(0.010, 60, 420, 0.030, 0.30) + hit(0.008, 500, 1900, 0.010, 0.13)
    shut += hit(0.031, 1100, 3600, 0.007, 0.10) + ring(0.031, 1320, 0.016, 0.05) + hit(0.046, 900, 2600, 0.009, 0.06) + hit(0.02, 200, 900, 0.07, 0.035)
    lift = hit(0.004, 900, 3200, 0.006, 0.28) + ring(0.004, 1180, 0.012, 0.10) + hit(0.052, 300, 1500, 0.014, 0.42) + ring(0.054, 142, 0.030, 0.50) + ring(0.054, 88, 0.045, 0.45)
    lift += hit(0.075, 250, 1100, 0.060, 0.07, 0.02)                                                     # the rubber lets go
    out = []
    for x, loud in ((lift, 0.55), (shut, 0.95)):
        x = x * np.clip((t[-1] - t) / 0.05, 0, 1)
        out.append(wav(x / np.abs(x).max() * loud, rate))
    return out


def tape(rate=22050, bpm=108, bars=16):
    """The cassette in the radio: sixteen bars for synthesizer and drum machine, written for this car. Runs in a loop."""
    beat = 60 / bpm
    size = int(round(bars * 4 * beat * rate))
    mix_, rng = np.zeros(size), np.random.default_rng(82)
    hertz = lambda n: 440 * 2 ** ((n - 69) / 12)

    def put(at, sound, loud):
        i = (int(at * beat * rate) + np.arange(len(sound))) % size          # what rings on at the end goes into the beginning
        np.add.at(mix_, i, sound * loud)

    def saw(f, t, bright):
        return sum(np.sin(2 * np.pi * f * k * t) / k * np.exp(-((k * f) / bright) ** 2) for k in range(1, 26) if k * f < rate * 0.45)

    def note(n, long, bright, attack=0.006, fade=0.12, wide=0.0):
        t = np.arange(int((long * beat + fade) * rate)) / rate
        f = hertz(n)
        s = saw(f, t, bright) if not wide else (saw(f * (1 - wide), t, bright) + saw(f * (1 + wide), t + 0.31, bright) + saw(f, t + 0.13, bright)) / 2
        return s * np.minimum(1, t / attack) * np.clip((long * beat + fade - t) / fade, 0, 1)
    # A minor, F, C, G; the second half ends on E.
    chords = [(45, (57, 60, 64)), (41, (57, 60, 65)), (48, (55, 60, 64)), (43, (55, 59, 62))]
    turn = [(45, (57, 60, 64)), (41, (57, 60, 65)), (38, (57, 62, 65)), (40, (56, 59, 64))]
    song = (chords + chords + chords + turn)[:bars]
    for bar, (low, notes) in enumerate(song):
        for i in range(8):                                  # bass in eighths, jumping by octaves
            put(bar * 4 + i / 2, note(low + (12 if i % 2 else 0), 0.36, 620, fade=0.05), 0.30)
        for n in notes:
            put(bar * 4, note(n, 3.9, 1500, attack=0.10, fade=0.5, wide=0.004), 0.055)
        if bar >= 4:                                        # sequencer
            for i in range(16):
                n = (notes + (notes[0] + 12, notes[2], notes[1]))[(i * 5) % 6]
                put(bar * 4 + i / 4, note(n + 12, 0.14, 2400, fade=0.10), 0.055 + 0.02 * (i % 4 == 0))
    lead = [(0, 76, 1.5), (1.5, 74, .5), (2, 72, 1), (3, 74, 1), (4, 72, 2.5), (6.5, 69, .5), (7, 72, 1), (8, 79, 1.5), (9.5, 76, .5), (10, 74, 1), (11, 76, 1), (12, 74, 3),
            (16, 76, 1.5), (17.5, 77, .5), (18, 76, 1), (19, 72, 1), (20, 69, 2.5), (22.5, 72, .5), (23, 74, 1), (24, 77, 1.5), (25.5, 76, .5), (26, 74, 1), (27, 72, 1), (28, 71, 3)]
    for at, n, long in lead:
        s = note(n, long * 0.92, 2600, attack=0.02, fade=0.22, wide=0.0025)
        put(32 + at, s, 0.12)
        put(32 + at + 0.75, s, 0.035)                       # echo
        put(32 + at + 1.5, s, 0.014)
    t = np.arange(int(0.30 * rate)) / rate
    kick = np.sin(2 * np.pi * (48 * t + 3.4 * (1 - np.exp(-t / 0.03)))) * np.exp(-t / 0.10)
    snare = rng.normal(size=len(t)) * np.exp(-t / 0.075) * 0.55 + np.sin(2 * np.pi * 186 * t) * np.exp(-t / 0.05) * 0.6
    hat = np.diff(rng.normal(size=len(t) + 1)) * np.exp(-t / 0.018)
    for b in range(bars * 4):
        put(b, kick if b % 2 == 0 else snare, 0.62 if b % 2 == 0 else 0.42)
        if b % 4 == 2:
            put(b + 0.5, kick, 0.5)
        for h in (0, 0.5):
            put(b + h, hat, 0.085 if h else 0.05)
    # A small speaker and a well-played tape: no deep bass, no sparkle, a little hiss.
    spectrum, f = np.fft.rfft(mix_), np.fft.rfftfreq(size, 1 / rate)
    spectrum *= 1 / np.sqrt(1 + (75 / np.maximum(f, 1)) ** 4) / np.sqrt(1 + (f / 6500) ** 4)
    out = np.fft.irfft(spectrum, size) + rng.normal(size=size) * 0.0022
    return wav(np.tanh(out / np.abs(out).max() * 1.5) * 0.72, rate)
