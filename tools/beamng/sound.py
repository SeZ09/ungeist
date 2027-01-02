"""A second exhaust sound: a straight-six worked out from its gas pulses instead of Automation's sample set.

Every sample is a whole number of engine cycles and all filters are applied to the closed loop, so it repeats without a
click. Levels follow the exported samples, so the two sets are equally loud.
"""
import hashlib
import json
import os
import pickle
import re
import struct
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

import numpy as np


NAME = "scharf_straight_six"
RATE, LONG = 44100, 1.5
FIRING = (0, 4, 2, 5, 1, 3)                                 # 1-5-3-6-2-4
PRIMARY = (0.50, 0.43, 0.40, 0.41, 0.45, 0.52)              # metres from the valves to the collector
DOWN = (1.04, 1.30)                                         # two pipes, one for each three cylinders
SPEEDS = [round(780 * 1.0735 ** i) for i in range(32)]
RACE, FAST = "scharf_rennsport_six", [round(780 * 1.0768 ** i) for i in range(32)]     # to 7,700


def level(raw):
    """Loudness of a wave file (root of the mean square)."""
    i, found = 12, {}
    while i < len(raw) - 8:
        n = struct.unpack("<I", raw[i + 4:i + 8])[0]
        found[raw[i:i + 4]] = raw[i + 8:i + 8 + n]
        i += 8 + n + (n & 1)
    return float(np.frombuffer(found[b"data"], "<f4").std())


OCTAVES = 504.0 * 2.0 ** np.arange(6)


def balance(sound, rate=RATE):
    """How loud each octave from 500 Hz up is, next to the whole sound (dB)."""
    p, f = np.abs(np.fft.rfft(sound)) ** 2, np.fft.rfftfreq(len(sound), 1 / rate)
    return np.array([10 * np.log10(p[(f >= a / 1.414) & (f < a * 1.414)].sum() / p.sum() + 1e-9) for a in OCTAVES])


def toned(sound, like):
    """Two thirds of the way to the recorded samples' balance of middle and high notes: the rushing gas was too loud, above
    all at idle and above 10 kHz. like: what balance() says about the recorded one"""
    f = np.maximum(np.fft.rfftfreq(len(sound), 1 / RATE), 1)
    gain = np.interp(np.log2(f), np.log2(OCTAVES), 0.66 * np.clip(like - balance(sound), -18, 6))
    gain *= np.clip(np.log2(f / 250), 0, 1)                 # the firing notes below stay as they are
    out = np.fft.irfft(np.fft.rfft(sound) * 10 ** (gain / 20), len(sound))
    return out / out.std()


def heard(raw):
    """The samples in a wave file of the export."""
    i, found = 12, {}
    while i < len(raw) - 8:
        n = struct.unpack("<I", raw[i + 4:i + 8])[0]
        found[raw[i:i + 4]] = raw[i + 8:i + 8 + n]
        i += 8 + n + (n & 1)
    form = struct.unpack("<HHI", found[b"fmt "][:8])
    return np.frombuffer(found[b"data"], "<f4").astype(float).reshape(-1, form[1]).mean(1), form[2]


def louder(raw, db):
    """The same wave file (32 bit floating point), with its loudness changed."""
    i = raw.index(b"data")
    n = struct.unpack("<I", raw[i + 4:i + 8])[0]
    sound = np.frombuffer(raw[i + 8:i + 8 + n], "<f4") * 10 ** (db / 20)
    if np.abs(sound).max() > 0.9:
        raise SystemExit("patch failed: an engine sample is louder than expected")
    return raw[:i + 8] + sound.astype("<f4").tobytes() + raw[i + 8 + n:]


def pulses(angle, shape, sizes, late):
    """The same bump for every working stroke of a cylinder. angle: degrees over the loop, sizes and late per cycle."""
    cycle = (angle // 720).astype(int) % len(sizes)
    before = (cycle - 1) % len(sizes)
    here = angle % 720
    return shape(here - late[cycle]) * sizes[cycle] + shape(here + 720 - late[before]) * sizes[before]


def sample(rpm, load, seed, race=False):
    rng = np.random.default_rng(seed)
    cycles = max(6, round(LONG * rpm / 120))
    n = round(cycles * 120 / rpm * RATE)
    angle = np.arange(n) * 720 * cycles / n
    f = np.fft.rfftfreq(n, 1 / RATE)
    w = 2j * np.pi * f
    away = lambda metres, speed: np.exp(-w * metres / speed)
    hot = 560 if load else 470
    wide = 11 + rpm * 0.0042                                # the blow-down takes time as well as crank angle

    def outlet(d):
        x = np.maximum(d, 0) / wide
        push = np.where((d > 35) & (d < 235), np.sin(np.pi * (d - 35) / 200), 0) ** 1.3
        return (1.0 if load else 0.16) * x * np.exp(1 - x) + (0.20 if load else 0.13) * push
    uneven = 0.035 if load else 0.075
    own = 1 + np.array([0.05, 0.01, 0.045, -0.045, 0.00, -0.05])      # the front three breathe a little better
    total, flow = np.zeros(len(f), complex), np.zeros(n)
    for c in range(6):
        size = own[c] * (1 + uneven * rng.standard_normal(cycles))
        q = pulses((angle - 120 * FIRING.index(c)) % (720 * cycles), outlet, size, 1.2 * rng.standard_normal(cycles) + 2)
        flow += q
        pipe = 1 + 0.42 * np.exp(-f / 1500) * away(2 * PRIMARY[c], hot)
        side = c // 3
        long = 1 + 0.40 * np.exp(-f / 700) * away(2 * DOWN[side], hot * 0.92)
        total += np.fft.rfft(q) * away(PRIMARY[c] + DOWN[side], hot) / pipe / long
    # Two silencers and the tail pipe.
    k = lambda metres: 2 * np.pi * f * metres / 430
    total /= 1 + 0.38 * np.exp(-f / 330) * away(2 * 3.3, 430)
    total /= np.sqrt(1 + ((1.0 if race else 1.5) * np.sin(k(0.55))) ** 2) * (1 + (f / (980 if race else 620)) ** 2) ** (0.36 if race else 0.42) * np.sqrt(1 + (0.8 * np.sin(k(0.31))) ** 2)
    total /= 1 + 0.45 * np.exp(-f / 900) * away(2 * 1.15, 400)
    total *= w / (1 + w / (2 * np.pi * 260))                # the opening radiates the change of flow
    total *= f ** 2 / (f ** 2 + 45 ** 2)
    out = np.fft.irfft(total, n)
    out /= out.std()
    if load:                                                # steep fronts of strong waves: a little rasp higher up
        k = (0.22 if race else 0.16) + (0.32 if race else 0.22) * min(1, rpm / 6000)
        out = np.tanh(k * out + 0.35 * k * k * out ** 2) / k
        out -= out.mean()
    # Rushing gas, louder while a valve is open.
    hiss = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * (f / 700) / (1 + (f / 900) ** 2) ** 0.95, n)
    gate = flow / flow.max()
    out += (0.11 if load else 0.05) * hiss / hiss.std() * (0.25 + gate)
    # Air going in: a deep note from the filter box, with the throttle open.
    breath = pulses(angle % 120, lambda d: np.where((d > 0) & (d < 120), np.sin(np.pi * d / 120) ** 2, 0), np.ones(1), np.zeros(1))
    box = lambda at, narrow: 1 / (1 + 1j * narrow * (f / at - at / np.maximum(f, 1)))
    note = np.fft.irfft(np.fft.rfft(breath * (1 + 0.05 * np.sin(np.radians(angle / 2)))) * w * (0.8 * box(230, 1.3) + 0.9 * box(690, 1.9) if race else box(135, 1.6) + 0.55 * box(410, 2.4)) / (1 + f / (1500 if race else 900)), n)
    out += ((0.52 if race else 0.30) if load else 0.05) * note / max(note.std(), 1e-9)
    # Tappets and timing chain: twelve small ticks a cycle.
    tick = np.exp(-((angle % 60) / 60 * 60 / (rpm * 6)) / 0.0011) * rng.standard_normal(n)
    tick = np.fft.irfft(np.fft.rfft(tick) * (f / 2600) ** 2 / (1 + (f / 2600) ** 2) / (1 + (f / 7000) ** 4), n)
    out += (0.022 if load else 0.045) * tick / tick.std()
    return out / out.std()


def wave(sound):
    data = (np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes()
    head = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, RATE, RATE * 2, 2, 16)
    return head + b"data" + struct.pack("<I", len(data)) + data


def files(old, NAME=NAME, SPEEDS=SPEEDS, race=False):
    """{path: data}. old: the exported samples {(engine speed, under load): data}. race: open throttles and less silencing"""
    out, table, kept = {}, [], None
    if os.environ.get("TEXTURES"):                          # like the textures: kept between two builds
        mark = hashlib.sha1(Path(__file__).read_bytes() + NAME.encode() + b"".join(old[k] for k in sorted(old))).hexdigest()
        kept = Path(os.environ["TEXTURES"]) / f"{mark}.sound"
        if kept.exists():
            return pickle.loads(kept.read_bytes())
    with ProcessPoolExecutor() as pool:
        tones = dict(zip([(p, i) for p in (False, True) for i in range(len(SPEEDS))],
                         pool.map(sample, SPEEDS * 2, [False] * len(SPEEDS) + [True] * len(SPEEDS), [*range(len(SPEEDS)), *range(1000, 1000 + len(SPEEDS))], [race] * 2 * len(SPEEDS))))
    for load in (False, True):
        speeds = sorted(r for r, p in old if p == load)
        loud = np.log([level(old[r, load]) for r in speeds])
        loud = np.convolve(np.r_[[loud[0]] * 2, loud, [loud[-1]] * 2], [0.1, 0.2, 0.4, 0.2, 0.1], "valid")     # the export jumps from one to the next
        rows = []
        known = np.array([balance(*heard(old[r, load])) for r in speeds])
        known = np.array([known[max(0, i - 2):i + 3].mean(0) for i in range(len(known))])
        for i, rpm in enumerate(SPEEDS):
            rel = f"art/sound/engine/{NAME}/{'on' if load else 'off'}_{rpm}.wav"
            tone = toned(tones[load, i], np.array([np.interp(rpm, speeds, band) for band in known.T]))
            out[rel] = wave(tone * min(float(np.exp(np.interp(rpm, speeds, loud))), 0.95 / np.abs(tone).max()))
            rows.append([rel, rpm])
        table.append(rows)
    out[f"art/sound/blends/{NAME}.sfxBlend2D.json"] = (json.dumps({"header": {"version": 1}, "eventName": "event:>Engine>default", "samples": table}, indent=1) + "\n").encode()
    if kept:
        kept.write_bytes(pickle.dumps(out))
    return out


def exported(names, read):
    """The export's samples by engine speed and load."""
    found = {}
    for n in names:
        m = re.search(r"EXH_(\d+)(_P)?\.wav$", n)
        if m:
            found[int(m[1]), bool(m[2])] = read(n)
    if len(found) != 64:
        raise SystemExit(f"patch failed: engine samples {len(found)}")
    return found


def part(uid):
    return {f"scharf_sound_{key}_{uid}": {
        "information": {"authors": "SeZ09", "name": title, "value": 0}, "slotType": "scharf_sound",
        "soundConfigExhaust": {"sampleName": name}} for key, title, name in (("six", "Straight-Six Sound, Second Version", NAME), ("rennsport", "Rennsport Six with Open Throttles", RACE))}
