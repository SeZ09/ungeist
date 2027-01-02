"""The cassettes: three short songs each for the Ungeist, the Ornias and the second test car, played by a synthesizer written for them.

A note is "pitch:beats", pitch as in "a4" or "f#3", "-" for a rest. Every song runs in a loop.
"""
import os
from hashlib import md5
from pathlib import Path

import numpy as np

from safety import wav

RATE = 24000
STEP = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}


def pitch(name):
    return 12 * (int(name[-1]) + 1) + STEP[name[0]] + (1 if "#" in name else -1 if "b" in name[1:] else 0)


def line(text):
    """[(beat, midi, beats)]"""
    at, out = 0.0, []
    for word in text.split():
        name, long = word.split(":")
        if name != "-":
            out.append((at, pitch(name), float(long)))
        at += float(long)
    return out


def chord(name):
    """(bass, notes) of "am7/g": root, kind, bass; the notes lie around middle C."""
    name, _, low = name.partition("/")
    root = name[:2] if name[1:2] in ("#", "b") else name[:1]
    kind = name[len(root):]
    gaps = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 10), "m7": (0, 3, 7, 10), "maj7": (0, 4, 7, 11), "maj9": (2, 4, 7, 11), "m9": (2, 3, 7, 10), "9": (2, 4, 10), "sus": (0, 5, 7), "6": (0, 4, 7, 9), "dim": (0, 3, 6)}[kind]
    r = pitch(root + "3") % 12
    return pitch((low or root) + "2"), sorted(55 + (r + g - 55) % 12 for g in gaps)


class Band:
    def __init__(self, bpm, bars, per=4, seed=7):
        self.beat, self.per, self.bars = 60 / bpm, per, bars
        self.size = int(round(bars * per * self.beat * RATE))
        self.bus = {n: np.zeros(self.size) for n in ("drums", "bass", "keys", "lead")}
        self.hall = np.zeros(self.size)                     # what goes into the reverb
        self.rng = np.random.default_rng(seed)

    def put(self, bus, at, sound, loud, wet=0.0):
        i = (int(round(at * self.beat * RATE)) + np.arange(len(sound))) % self.size
        np.add.at(self.bus[bus], i, sound * loud)
        if wet:
            np.add.at(self.hall, i, sound * loud * wet)

    # -- voices
    def time(self, beats, fade):
        return np.arange(int((beats * self.beat + fade) * RATE)) / RATE

    def shape(self, t, beats, rise, drop, hold, fade):
        """Attack, decay to hold, release."""
        end = beats * self.beat
        e = np.minimum(1, t / rise) * (hold + (1 - hold) * np.exp(-t / drop))
        return e * np.clip((end + fade - t) / fade, 0, 1) ** 1.5

    def saw(self, f, t, open_, close, fall, parts=(0,), pulse=None):
        """Harmonics behind a filter that closes from open_ to close (Hz) within fall seconds."""
        out = np.zeros(len(t))
        edge = close + (open_ - close) * np.exp(-t / fall)
        for d in parts:
            g, start = f * 2 ** (d / 1200), self.rng.random()
            for k in range(1, int(min(28, RATE * 0.42 / g)) + 1):
                if k * g > max(open_, close) * 2.4:
                    break
                a = 1 / k if pulse is None else np.sin(np.pi * k * pulse) * 1.6 / k
                out += a * np.sin(2 * np.pi * k * (g * t + start)) / (1 + (k * g / edge) ** 4)
        return out / len(parts) ** 0.6

    def bell(self, f, t, ratio=3.5, depth=1.6, fall=0.5):
        """Two operators, as in the keyboards of 1983."""
        return np.sin(2 * np.pi * f * t + depth * np.exp(-t / fall) * np.sin(2 * np.pi * f * ratio * t))

    # -- players
    def bass(self, chords, pattern, bright=900, pluck=0.18, hard=False):
        """pattern: [(beat, semitones above the root, beats)] for one bar"""
        for bar in range(self.bars):
            low = chords[bar % len(chords)][0]
            for at, up, long in pattern:
                t = self.time(long, 0.03)
                f = 440 * 2 ** ((low + up - 69) / 12)
                s = self.saw(f, t, bright * (2.6 if hard else 1.6), bright * 0.45, 0.07, (0,) if hard else (-5, 5))
                if hard:
                    s += 0.5 * self.bell(f, t, 1, 2.2, 0.06) + 0.10 * self.rng.normal(size=len(t)) * np.exp(-t / 0.004)
                self.put("bass", bar * self.per + at, s * self.shape(t, long, 0.004, pluck, 0.55, 0.03), 0.34)

    def pad(self, chords, bright=1500, loud=0.06, first=0, last=None):
        for bar in range(first, last or self.bars):
            for n in chords[bar % len(chords)][1]:
                t = self.time(self.per, 0.35)
                self.put("keys", bar * self.per, self.saw(440 * 2 ** ((n - 69) / 12), t, bright * 0.5, bright, 0.5, (-11, -3, 8)) * self.shape(t, self.per, 0.16, 1, 0.9, 0.35), loud, 0.5)

    def piano(self, chords, hits, loud=0.10, first=0, last=None, glass=True):
        """An electric piano that strikes the chord at the given beats: [(beat, beats, weight)]"""
        for bar in range(first, last or self.bars):
            for at, long, weight in hits:
                for i, n in enumerate(chords[bar % len(chords)][1]):
                    t, f = self.time(long, 0.25), 440 * 2 ** ((n - 69) / 12)
                    s = self.bell(f, t, 1, 0.9 * weight, 0.5) + (0.22 * self.bell(f, t, 14, 0.5, 0.05) * np.exp(-t / 0.25) if glass else 0)
                    self.put("keys", bar * self.per + at + i * 0.012, s * self.shape(t, long, 0.003, 0.9, 0.25, 0.25) * (1 + 0.12 * np.sin(2 * np.pi * 5.2 * t)), loud * weight, 0.35)

    def steps(self, chords, order, each=0.25, up=12, loud=0.07, bright=2600, first=0, last=None):
        """A sequencer through the notes of the chord."""
        for bar in range(first, last or self.bars):
            notes = chords[bar % len(chords)][1]
            ladder = notes + [n + 12 for n in notes]
            for i in range(int(self.per / each)):
                k = order[i % len(order)]
                if k is None:
                    continue
                t = self.time(each * 0.8, 0.12)
                s = self.saw(440 * 2 ** ((ladder[k % len(ladder)] + up - 69) / 12), t, bright * 1.8, bright * 0.5, 0.06, pulse=0.28) * self.shape(t, each * 0.8, 0.003, 0.09, 0.3, 0.12)
                at = bar * self.per + i * each
                self.put("keys", at, s, loud * (1.25 if i % 4 == 0 else 0.9), 0.15)
                self.put("keys", at + 0.75, s, loud * 0.3, 0.2)

    def stabs(self, chords, hits, loud=0.07, first=0, last=None):
        """Brass from a synthesizer."""
        for bar in range(first, last or self.bars):
            for at, long in hits:
                for n in chords[bar % len(chords)][1]:
                    t = self.time(long, 0.12)
                    s = self.saw(440 * 2 ** ((n + 12 - 69) / 12), t, 1200, 3400, 0.05, (-8, 7)) * self.shape(t, long, 0.02, 0.3, 0.75, 0.12)
                    self.put("keys", bar * self.per + at, s, loud, 0.35)

    def sing(self, text, first, kind="lead", loud=0.17, up=0):
        for at, n, long in line(text):
            t = self.time(long * 0.95, 0.18)
            f = 440 * 2 ** ((n + up - 69) / 12)
            sway = f * (1 + 0.0045 * np.clip((t - 0.22) / 0.25, 0, 1) * np.sin(2 * np.pi * 5.4 * t))
            turn = np.cumsum(sway) / RATE * 1.0 / f         # time as the vibrato bends it
            if kind == "bell":
                s = self.bell(f, turn, 3.5, 1.9, 0.35) * self.shape(t, long * 0.95, 0.003, 0.45, 0.25, 0.18)
            elif kind == "strings":
                s = self.saw(f, turn, 2200, 2600, 0.4, (-9, 0, 9)) * self.shape(t, long * 0.95, 0.09, 1, 0.9, 0.18)
            elif kind == "reed":
                s = (self.saw(f, turn, 2600, 1700, 0.3, pulse=0.5) + 0.02 * self.rng.normal(size=len(t))) * self.shape(t, long * 0.95, 0.035, 0.8, 0.8, 0.18)
            else:
                s = self.saw(f, turn, 4600, 2300, 0.25, (-7, 7)) * self.shape(t, long * 0.95, 0.012, 0.7, 0.7, 0.18)
            for late, soft in ((0, 1), (0.75, 0.28), (1.5, 0.11)):
                self.put("lead", first * self.per + at + late, s, loud * soft, 0.4)

    # -- drums
    def kick(self, deep=47):
        t = np.arange(int(0.28 * RATE)) / RATE
        return np.sin(2 * np.pi * (deep * t + 3.6 * (1 - np.exp(-t / 0.028)))) * np.exp(-t / 0.11) + 0.25 * self.rng.normal(size=len(t)) * np.exp(-t / 0.003)

    def snare(self, gate=0.0):
        t = np.arange(int((0.24 + gate) * RATE)) / RATE
        n = self.rng.normal(size=len(t))
        s = n * np.exp(-t / 0.065) * 0.55 + np.sin(2 * np.pi * (185 * t + 0.6 * (1 - np.exp(-t / 0.02)))) * np.exp(-t / 0.07) * 0.8
        if gate:                                            # the big room that is cut off
            s += np.convolve(n, np.ones(3) / 3, "same") * 0.30 * (t < gate) * np.minimum(1, t / 0.02) * (1 - 0.45 * t / gate)
        return s

    def clap(self):
        t = np.arange(int(0.22 * RATE)) / RATE
        n = np.diff(self.rng.normal(size=len(t) + 1)) * 0.7
        return n * (sum(np.exp(-np.maximum(0, t - d) / 0.006) * (t >= d) for d in (0, 0.011, 0.022)) * 0.5 + np.exp(-np.maximum(0, t - 0.03) / 0.06) * (t >= 0.03) * 0.6)

    def hat(self, long=0.02):
        t = np.arange(int(long * 7 * RATE)) / RATE
        return np.diff(np.diff(self.rng.normal(size=len(t) + 2))) * 0.4 * np.exp(-t / long)

    def tom(self, f):
        t = np.arange(int(0.4 * RATE)) / RATE
        return np.sin(2 * np.pi * (f * t + 1.6 * (1 - np.exp(-t / 0.05)))) * np.exp(-t / 0.13)

    def drums(self, kicks, snares, hats, opened=(), clap=False, gate=0.0, first=0, loud=1.0, fill=8):
        kick, hit, hat, wide = self.kick(), self.clap() if clap else self.snare(gate), self.hat(), self.hat(0.09)
        for bar in range(first, self.bars):
            last = fill and bar % fill == fill - 1
            for b in kicks:
                self.put("drums", bar * self.per + b, kick, 0.80 * loud)
            for b in snares:
                self.put("drums", bar * self.per + b, hit, 0.50 * loud, 0.22)
            for b in hats:
                self.put("drums", bar * self.per + b, hat, (0.16 if b % 1 else 0.10) * loud)
            for b in opened:
                self.put("drums", bar * self.per + b, wide, 0.13 * loud)
            if last:
                for i, f in enumerate((170, 170, 128, 96)):
                    self.put("drums", bar * self.per + self.per - 1 + i / 4, self.tom(f), 0.45 * loud, 0.2)

    def mix(self, pump=0.35, weight={}):
        """Everything together, loud, the way a tape of the time and a car's speakers give it back."""
        n, rng = self.size, self.rng
        t = np.arange(int(1.6 * RATE)) / RATE
        room = rng.normal(size=len(t)) * np.exp(-t / 0.42) * np.minimum(1, t / 0.012)
        f = np.fft.rfftfreq(n, 1 / RATE)
        wet = np.fft.irfft(np.fft.rfft(self.hall) * np.fft.rfft(room / np.sqrt((room ** 2).sum()), n) / (1 + (f / 4200) ** 2), n)
        beat = (np.arange(n) / RATE / self.beat) % 1
        duck = 1 - pump * np.exp(-beat / 0.18)              # the bass drum pushes the rest down
        out = self.bus["drums"] * weight.get("drums", 1) + duck * (self.bus["bass"] * weight.get("bass", 1) + self.bus["keys"] * weight.get("keys", 1) + wet * 0.9) + self.bus["lead"] * weight.get("lead", 1)
        out = np.fft.irfft(np.fft.rfft(out) / np.sqrt(1 + (55 / np.maximum(f, 1)) ** 4) / np.sqrt(1 + (f / 9000) ** 6), n)
        loud = np.sqrt(np.convolve(np.pad(out ** 2, 2400, "wrap"), np.ones(4801) / 4801, "valid"))     # a gentle compressor
        out = out / (loud + 0.35 * loud.mean())
        out = np.tanh(out / np.sqrt((out ** 2).mean()) * 0.52) + rng.normal(size=n) * 0.0012
        return out / np.abs(out).max() * 0.97


def chords(text):
    return [chord(c) for c in text.split()]


EIGHTHS = tuple(i / 2 for i in range(8))
SIXTEENTHS = tuple(i / 4 for i in range(16))
OCTAVES = [(i / 2, 12 * (i % 2), 0.36) for i in range(8)]


def nachtfahrt():
    """Synthesizers on an empty motorway, 100 to the minute, A minor."""
    c = chords("am f c g am f dm e am f c g f g am am")
    b = Band(100, 32)
    b.bass(c, [(i / 4, 12 if i % 4 == 2 else 0, 0.20) for i in range(16)], 700)
    b.pad(c, 1300, 0.055)
    b.steps(c, (0, 2, 1, 3, 2, 4, 3, 5), loud=0.050, first=8)
    b.drums((0, 2, 2.5), (1, 3), EIGHTHS, gate=0.19, first=4)
    b.sing("e5:1.5 d5:.5 c5:1 e5:1 f5:2 e5:.5 d5:.5 c5:1 e5:1.5 d5:.5 c5:1 g4:1 b4:3 -:1 a4:1 c5:1 e5:1 a5:1 g5:1.5 f5:.5 e5:1 c5:1 d5:1.5 e5:.5 f5:1 d5:1 e5:3 -:1", 8)
    b.sing("e5:1.5 d5:.5 c5:1 e5:1 f5:2 e5:.5 d5:.5 c5:1 e5:1.5 g5:.5 g5:1 e5:1 d5:3 -:1 c5:1 a4:1 c5:1 f5:1 e5:1 d5:1 b4:1 d5:1 c5:.5 b4:.5 a4:3 -:4", 16)
    b.sing("a5:2 g5:1 e5:1 f5:2 e5:1 c5:1 g5:2 e5:1 d5:1 d5:2 b4:2 a5:2 g5:1 e5:1 f5:1 g5:1 a5:2 a5:1.5 g5:.5 f5:1 d5:1 e5:4", 24, loud=0.13)
    return b.mix(0.30)


def autobahn():
    """Italian disco at 122, D minor: octaves in the bass, claps, a bell for the tune."""
    c = chords("dm bb f c dm bb gm a")
    b = Band(122, 32)
    b.bass(c, [(i / 2, 12 * (i % 2), 0.30) for i in range(8)], 1000, 0.12)
    b.pad(c, 1700, 0.045)
    b.steps(c, (0, None, 2, None, 3, 2, None, 4), up=12, loud=0.055, first=4)
    b.stabs(c, ((1.5, 0.35), (3.5, 0.35)), 0.045, first=16)
    b.drums((0, 1, 2, 3), (1, 3), (0.5, 1.5, 2.5, 3.5), (0.5, 1.5, 2.5, 3.5), clap=True)
    verse = "a5:.75 a5:.75 f5:.5 a5:1 g5:1 f5:.75 f5:.75 d5:.5 f5:2 c5:.75 f5:.75 g5:.5 a5:1 c6:1 g5:3 -:1 a5:.75 a5:.75 f5:.5 a5:1 g5:1 f5:.75 f5:.75 g5:.5 f5:1 d5:1 bb5:.75 a5:.75 g5:.5 d5:1 g5:1 a5:3 -:1"
    b.sing(verse, 8, "bell", 0.17)
    b.sing(verse, 16, "bell", 0.15)
    b.sing("d5:3 e5:1 f5:3 d5:1 c5:3 a4:1 c5:2 e5:2 f5:3 e5:1 d5:3 f5:1 g5:2 bb5:2 a5:4", 24, loud=0.15)
    return b.mix(0.45)


def koenigsblau():
    """A slow one in C at 80, for the way home: electric piano and something like a saxophone."""
    c = chords("c g/b am em/g f c/e dm g c g/b am em/g f g c g")
    b = Band(80, 16)
    b.bass(c, [(0, 0, 1.4), (1.5, 0, 0.4), (2, 7, 1.2), (3.5, 12, 0.4)], 520, 0.5)
    b.piano(c, ((0, 1.6, 1), (1.5, 0.5, 0.6), (2, 1.8, 0.85)), 0.085)
    b.pad(c, 1000, 0.040)
    b.drums((0, 1.75, 2), (1, 3), EIGHTHS, gate=0.25, first=0, loud=0.75)
    b.sing("g4:.5 c5:.5 e5:2 d5:1 d5:1 b4:2 g4:1 c5:1.5 b4:.5 a4:1 c5:1 b4:3 g4:1 a4:1 c5:1 f5:1 e5:1 e5:1.5 d5:.5 c5:2 d5:1 f5:1 a5:1 f5:1 g5:3 -:1", 0, "reed", 0.15)
    b.sing("e5:2.5 g5:.5 e5:1 d5:1 b4:2 d5:1 c5:1.5 e5:.5 a5:2 g5:2 e5:2 f5:1 e5:.5 d5:.5 c5:1 a4:1 b4:1 d5:1 g5:1 f5:1 e5:3 c5:1 d5:3 -:1", 8, "reed", 0.15)
    return b.mix(0.15)


def bayline():
    """City pop, 104 to the minute: major sevenths, slapped bass, brass."""
    c = chords("fmaj7 e7 am7 gm7 fmaj7 e7 am7 am7 dm9 g9 cmaj7 am7 dm9 e7 am7 gm7")
    b = Band(104, 32)
    b.bass(c, [(0, 0, 0.45), (0.75, 0, 0.2), (1, 12, 0.2), (1.5, 0, 0.4), (2.25, 7, 0.2), (2.5, 10, 0.3), (3, 12, 0.2), (3.5, 7, 0.3)], 1300, 0.10, True)
    b.piano(c, ((0, 0.6, 1), (1.5, 0.7, 0.8), (2.75, 0.5, 0.7)), 0.075)
    b.pad(c, 1100, 0.025)
    b.steps(c, (None, 3, None, 1, None, 2, 3, None), up=12, loud=0.035, bright=1900, first=8)
    b.stabs(c, ((3.5, 0.3), (0, 0.25)), 0.045, first=16)
    b.drums((0, 1.75, 2.5), (1, 3), SIXTEENTHS, (3.5,), first=0, loud=0.85)
    tune = "-:.5 a5:.5 g5:.5 a5:.5 c6:1 a5:1 g#5:1.5 e5:.5 e5:2 -:.5 e5:.5 g5:.5 a5:.5 g5:1 e5:1 e5:1.5 d5:.5 c5:2 -:.5 a5:.5 g5:.5 a5:.5 c6:1 e6:1 d6:1 b5:1 g#5:2 a5:4 -:4"
    b.sing(tune, 4, "bell", 0.15)
    b.sing("f5:1.5 e5:.5 d5:1 f5:1 g#5:1.5 b5:.5 e5:1 d5:1 e5:1.5 g5:.5 b5:2 bb5:1 a5:.5 f5:.5 g5:2 f5:1.5 e5:.5 d5:1 f5:1 g#5:1 b5:1 e6:2 c6:3 a5:1 bb5:2 a5:2", 12, loud=0.13)
    b.sing(tune, 20, "bell", 0.15)
    return b.mix(0.20)


def touge():
    """Faster, 148, for a mountain road at night: F sharp minor."""
    c = chords("f#m d e c#m f#m d bm c#")
    b = Band(148, 32)
    b.bass(c, [(i / 2, 12 if i % 2 else 0, 0.28) for i in range(8)], 1300, 0.10)
    b.stabs(c, ((0, 0.4), (0.75, 0.4), (1.5, 0.4), (2.5, 0.3), (3, 0.6)), 0.05, first=4)
    b.pad(c, 1900, 0.03)
    b.steps(c, (0, 1, 2, 3, 4, 3, 2, 1), loud=0.045, first=8)
    b.drums((0, 1, 2, 3), (1, 3), SIXTEENTHS, (0.5, 1.5, 2.5, 3.5), gate=0.10)
    hook = "c#5:.5 f#5:.5 a5:1 g#5:.5 f#5:.5 e5:1 f#5:1.5 d5:.5 a5:2 b5:.5 a5:.5 g#5:1 e5:.5 g#5:.5 b5:1 g#5:3 -:1 c#5:.5 f#5:.5 a5:1 g#5:.5 a5:.5 b5:1 c#6:1.5 a5:.5 f#5:2 d6:1 c#6:1 b5:1 a5:1 g#5:3 -:1"
    b.sing(hook, 8)
    b.sing(hook, 16)
    b.sing("a5:2 c#6:2 d6:3 c#6:1 b5:2 g#5:2 c#6:4 a5:2 c#6:2 d6:2 f#6:2 e6:2 d6:2 c#6:4", 24, "strings", 0.10)
    return b.mix(0.40)


def harbour():
    """The quiet side of the Ornias tape: 88, E flat."""
    c = chords("ebmaj9 cm9 abmaj7 bb9 ebmaj9 cm9 fm9 bb9")
    b = Band(88, 16)
    b.bass(c, [(0, 0, 1.3), (1.5, 7, 0.4), (2.5, 12, 0.4), (3, 7, 0.8)], 620, 0.4)
    b.piano(c, ((0, 1.4, 0.9), (1.75, 0.8, 0.7), (3, 0.9, 0.6)), 0.085)
    b.steps(c, (0, 2, 1, 3, 2, 4, 1, 3), up=12, loud=0.030, bright=1600)
    b.drums((0, 2.5), (1, 3), EIGHTHS, loud=0.65, fill=0)
    b.sing("-:1 g5:.5 f5:.5 g5:1 bb5:1 eb5:2.5 d5:.5 c5:1 c5:1 eb5:1 g5:1 f5:1 f5:3 d5:1 -:1 g5:.5 f5:.5 g5:1 d6:1 c6:2 bb5:1 g5:1 ab5:1.5 g5:.5 f5:1 c5:1 d5:3 -:1", 8, "bell", 0.15)
    return b.mix(0.12)


def grandroute():
    """For the back seat of the second test car: strings in three-four time, G major."""
    c = chords("g em c d g bm c d em bm c g am g/b c d")
    b = Band(112, 32, 3)
    b.bass(c, [(0, 0, 0.9)], 480, 0.6)
    b.piano(c, ((1, 0.7, 0.7), (2, 0.7, 0.6)), 0.070, glass=False)
    b.pad(c, 1400, 0.050)
    b.sing("d5:2 b4:1 g5:2 f#5:1 e5:2 c5:1 a4:3 b4:1 d5:1 g5:1 f#5:2 d5:1 e5:1 g5:1 c6:1 a5:3 b5:2 g5:1 f#5:2 d5:1 e5:2 g5:1 d5:3 c5:1 e5:1 a5:1 g5:2 d5:1 e5:1 f#5:1 g5:1 a5:3", 0, "strings", 0.12)
    b.sing("b5:2 a5:1 g5:2 e5:1 g5:2 e5:1 f#5:3 d5:1 g5:1 b5:1 a5:2 f#5:1 g5:1 e5:1 g5:1 a5:3 g5:2 b5:1 b5:2 a5:1 g5:2 e5:1 g5:3 a5:1 g5:1 e5:1 d5:2 b4:1 c5:1 e5:1 a5:1 f#5:3", 16, "strings", 0.12)
    return b.mix(0.05)


def morninglight():
    """A ballad on five notes, 76, D major."""
    c = chords("d a/c# bm g d/f# g em a d a/c# bm f#m g a d a")
    b = Band(76, 16)
    b.bass(c, [(0, 0, 1.8), (2, 7, 1.0), (3, 12, 0.9)], 480, 0.7)
    b.piano(c, ((0, 0.9, 0.9), (1, 0.9, 0.6), (2, 0.9, 0.75), (3, 0.9, 0.6)), 0.075)
    b.pad(c, 1000, 0.040, 8)
    b.drums((0, 2.5), (1, 3), EIGHTHS, gate=0.22, first=8, loud=0.65)
    b.sing("f#5:1.5 e5:.5 d5:1 a4:1 b4:1 d5:1 e5:2 f#5:1.5 a5:.5 f#5:1 d5:1 e5:1 d5:1 b4:2 a4:1 d5:1 f#5:1 a5:1 b5:1.5 a5:.5 f#5:2 e5:1 f#5:1 b4:1 d5:1 e5:3 -:1", 0, "reed", 0.13)
    b.sing("a5:1.5 b5:.5 a5:1 f#5:1 e5:2 a5:2 d6:1.5 b5:.5 a5:1 f#5:1 a5:3 f#5:1 b5:1 a5:1 f#5:1 d5:1 e5:1 f#5:1 a5:2 d5:3 -:5", 8, "strings", 0.11)
    return b.mix(0.10)


TAPES = {"ungeist": ("Ungeist", (("Nachtfahrt", nachtfahrt), ("Autobahn Null", autobahn), ("Königsblau", koenigsblau))),
         "ornias": ("Ornias", (("Bayline", bayline), ("Touge", touge), ("Harbour Lights", harbour))),
         "grand": ("Test 2", (("Grand Route", grandroute), ("Morning Light", morninglight)))}


def files():
    """{file name: data}; kept between two builds like the textures."""
    mark = md5(Path(__file__).read_bytes()).hexdigest()[:12]
    shelf = Path(os.environ["TEXTURES"]) if os.environ.get("TEXTURES") else None
    out = {}
    for tape, (_, songs) in TAPES.items():
        for i, (_, play) in enumerate(songs, 1):
            kept = shelf / f"{mark}_{tape}_{i}.wav" if shelf else None
            data = kept.read_bytes() if kept and kept.exists() else wav(play(), RATE)
            if kept and not kept.exists():
                kept.write_bytes(data)
            out[f"sounds/tape_{tape}_{i}.wav"] = data
    return out


def lua():
    """The same list for the controller."""
    return "".join(f'  {k} = {{title = "{title}", {", ".join(chr(34) + n + chr(34) for n, _ in songs)}}},\n' for k, (title, songs) in TAPES.items())
