"""Every drawn surface: grained plastic, leather, velour, seat cloth, carpet, belts, headliner, insulation, radiator,
headlamp glass and a cracked windscreen. Needs numpy and Pillow. All of them repeat without a seam.
"""
import hashlib
import math
import os
import random
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import plate

FONT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"


def relief(height, strength):
    """Normal map of a height map that repeats at its edges. strength: rise per texel for a height of one"""
    gx, gy = ((np.roll(height, -1, a) - np.roll(height, 1, a)) / 2 for a in (1, 0))
    n = np.dstack([-gx * strength, -gy * strength, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n + 1) * 127.5).astype(np.uint8))


def noise(size, seed, blur, across=None):
    """Repeating noise between 0 and 1; blur in texels, `across` if it differs sideways."""
    a = np.random.default_rng(seed).random((size, size)).astype(np.float32)
    fy, fx = np.fft.fftfreq(size)[:, None], np.fft.rfftfreq(size)[None]
    f = np.fft.rfft2(a) * np.exp(-((fy * blur) ** 2 + (fx * (across or blur)) ** 2) * (2 * math.pi) ** 2 / 2)
    f[0, 0] = 0
    a = np.fft.irfft2(f, (size, size))
    return np.clip(0.5 + a / a.std() / 6, 0, 1)


def cells(size, count, seed, loose=0.85):
    """Pebbles as in leather grain: 0 in the creases, up to 1 in the middle of a cell. count: cells along one edge"""
    rng = np.random.default_rng(seed)
    px, py = (rng.random((count, count)) * loose + (1 - loose) / 2 for _ in range(2))
    y, x = (np.mgrid[0:size, 0:size].astype(np.float32) + 0.5) * count / size
    ix, iy = x.astype(int), y.astype(int)
    first, second = np.full((size, size), 9, np.float32), np.full((size, size), 9, np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx, cy = (ix + dx) % count, (iy + dy) % count
            d = np.hypot(ix + dx + px[cy, cx] - x, iy + dy + py[cy, cx] - y).astype(np.float32)
            second = np.where(d < first, first, np.minimum(second, d))
            first = np.minimum(first, d)
    t = np.clip((second - first) / 0.42, 0, 1)
    return t * t * (3 - 2 * t)


def grey(a):
    return Image.fromarray(np.repeat((np.clip(a, 0, 1) * 255).astype(np.uint8)[..., None], 3, 2))


def toned(a, mean):
    """Same average brightness as the export's own map, so the colours stay as they were."""
    return a * (mean / (a ** 2.2).mean()) ** (1 / 2.2)


def grain():
    """Moulded plastic: small, flat pebbles. 12 cm."""
    n = 2048
    h = 0.75 * cells(n, 92, 11) + 0.25 * cells(n, 41, 12) + 0.10 * noise(n, 13, 1.2)
    return None, relief(h, 2.6)


def leather():
    """Uneven pebbles, stretch marks and pores. 24 cm."""
    n = 2048
    h = 0.62 * cells(n, 150, 21, 0.95) + 0.38 * cells(n, 70, 22, 0.95)
    h = h * (0.55 + 0.45 * noise(n, 23, 60)) + 0.12 * noise(n, 24, 1.5)
    tone = 0.70 + 0.16 * h + 0.14 * noise(n, 25, 90)
    return grey(toned(tone, 0.150)), relief(h, 3.2)


def nappa():
    """Fine, soft leather with shallow creases. 12 cm."""
    n = 2048
    h = 0.55 * cells(n, 118, 121, 0.95) + 0.45 * cells(n, 67, 122, 0.95)
    h = h * (0.45 + 0.55 * noise(n, 123, 80)) + 0.10 * noise(n, 124, 2.0)
    tone = 0.80 + 0.09 * h + 0.11 * noise(n, 125, 110)
    return grey(toned(tone, 0.150)), relief(h, 1.9)


def velour():
    """A short pile that lies differently from place to place. 25 cm."""
    n = 2048
    pile = 0.55 * noise(n, 31, 2.6, 0.9) + 0.45 * noise(n, 32, 1.0)
    brushed = 0.6 * noise(n, 33, 70, 110) + 0.4 * noise(n, 34, 24, 34)
    weave = 0.5 + 0.5 * np.sin(np.mgrid[0:n, 0:n][1] * 2 * math.pi * 160 / n)
    h = 0.85 * pile + 0.15 * weave
    return grey(toned(0.60 + 0.28 * h + 0.12 * brushed, 0.62)), relief(h + 0.8 * noise(n, 33, 70, 110), 2.4)


def pepita():
    """Black and white houndstooth, woven thread by thread as a 2/2 twill of four dark and four light. 25 cm."""
    n, threads = 2048, 256
    s = n // threads
    y, x = np.mgrid[0:n, 0:n]
    tx, ty = x // s, y // s
    over = (tx + ty) % 4 < 2                                 # the warp lies on top
    light = np.where(over, (tx // 4) % 2, (ty // 4) % 2).astype(np.float32)
    along, side = np.where(over, y, x), np.where(over, x, y)
    round_ = np.sin(math.pi * ((side % s) + 0.5) / s) ** 0.6
    # Every float is two threads long and dips under at its ends.
    start = np.where(over, (ty + tx) % 4, (tx + ty + 2) % 4)
    arch = np.sin(math.pi * np.clip((start * s + along % s + 0.5) / (2 * s), 0, 1)) ** 0.5
    h = round_ * (0.45 + 0.55 * arch)
    fibre = noise(n, 41, 0.8)
    tone = (0.05 + 0.66 * light) * (0.55 + 0.45 * h) * (0.86 + 0.28 * fibre) * (0.94 + 0.12 * noise(n, 42, 90))
    return grey(tone), relief(h + 0.25 * fibre, 2.0)


def timber(seed, swirl, rings, knots):
    """Veneer: growth rings cut lengthwise, bent by a slow noise, with pores along the grain and dark eyes. Repeats."""
    n = 2048
    y, x = (np.mgrid[0:n, 0:n] / n).astype(np.float32)
    bend = swirl * (noise(n, seed, 120, 260) - 0.5) + swirl * 0.35 * (noise(n, seed + 1, 40, 90) - 0.5)
    eyes = np.zeros((n, n), np.float32)
    rng = random.Random(seed)
    for _ in range(knots):
        cx, cy, r = rng.random(), rng.random(), rng.uniform(0.004, 0.014)
        w = int(9 * r * n)
        iy, ix = np.ogrid[int(cy * n) - w:int(cy * n) + w, int(cx * n) - w:int(cx * n) + w]
        d = np.sqrt((ix / n - cx) ** 2 + 1.5 * (iy / n - cy) ** 2) / r
        spot = np.ix_(iy.ravel() % n, ix.ravel() % n)
        bend[spot] += 2.2 * r * np.exp(-d * d / 14) * (1 if rng.random() > 0.5 else -1)
        eyes[spot] = np.maximum(eyes[spot], np.exp(-d ** 1.5))
    ring = ((y + bend) * rings) % 1
    line = (ring ** 1.6 * np.clip((1 - ring) / 0.22, 0, 1) + 0.6 * (((y + bend) * rings * 2.62 + 0.3) % 1 - 0.5)) * (0.35 + 0.9 * noise(n, seed + 6, 50, 160))
    pores = np.clip((noise(n, seed + 2, 0.7, 14) - 0.60) * 5, 0, 1)
    fibre = noise(n, seed + 3, 0.9, 40)
    cloud = noise(n, seed + 4, 90, 150)
    t = np.clip(0.46 * line + 0.34 * fibre + 0.42 * cloud + 0.26 * pores + 0.62 * eyes - 0.02, 0, 1)[..., None]
    pale, middle, dark = (np.array(c, np.float32) for c in ((0.62, 0.36, 0.17), (0.36, 0.17, 0.070), (0.10, 0.040, 0.018)))
    rgb = np.where(t < 0.5, pale + (middle - pale) * t * 2, middle + (dark - middle) * (t - 0.5) * 2)
    return Image.fromarray((np.clip(rgb, 0, 1) ** (1 / 1.5) * 255).astype(np.uint8)), relief(0.5 * noise(n, seed + 5, 60), 0.35)


def walnut():
    """Straight-grained, dark. 22 cm."""
    return timber(141, 0.10, 44, 3)


def burr():
    """Swirling figure with eyes. 16 cm."""
    return timber(151, 0.30, 34, 420)


def carpet():
    """Loop pile. 12 cm."""
    n = 1024
    h = 0.75 * cells(n, 78, 51, 0.7) + 0.35 * noise(n, 52, 1.2)
    return grey(0.40 + 0.42 * h + 0.18 * noise(n, 53, 50)), relief(h, 4.5)


def belt():
    """Webbing: narrow ribs with a fine cross weave. 12 cm."""
    n = 1024
    y, x = np.mgrid[0:n, 0:n] / n
    rib, thread = (x * 60) % 1, (y * 120 + ((x * 60).astype(int) % 2) * 0.5) % 1
    h = np.sin(math.pi * rib) ** 0.5 * (0.6 + 0.4 * np.sin(math.pi * thread) ** 0.7)
    return grey(0.55 + 0.45 * h), relief(h, 3.0)


def headliner():
    """Knitted lining. 14 cm."""
    n = 1024
    y, x = np.mgrid[0:n, 0:n] * 2 * math.pi / n
    knit = 0.5 + 0.5 * np.sin(70 * x + 1.1 * np.sin(140 * y)) * np.sin(70 * y)
    h = 0.6 * knit + 0.4 * noise(n, 3, 1.5)
    return grey(0.82 + 0.12 * h + 0.06 * noise(n, 4, 60)), relief(h, 1.8)


def quilt():
    """Insulation mat with stitched squares."""
    n = 1024
    y, x = np.mgrid[0:n, 0:n] / n * 4
    h = (np.abs(np.sin(math.pi * x)) * np.abs(np.sin(math.pi * y))) ** 0.35
    return grey(0.5 + 0.4 * h + 0.1 * noise(n, 5, 1)), relief(60 * h + 2.2 * noise(n, 4, 1.5), 0.6)


def fins():
    """Radiator core: tubes with fins between them."""
    n = 1024
    y, x = np.mgrid[0:n, 0:n] / n
    tube = np.abs((x * 16) % 1 - 0.5) < 0.14
    h = np.where(tube, 1.0, 0.45 + 0.35 * np.abs(((y * 64 + (x * 16) % 1) % 1) - 0.5))
    return grey(h * 0.9), relief(h, 6)


def flutes():
    """Headlamp glass: upright ribs that spread the beam, in two rows of different width. 2.1 cm."""
    n = 512
    y, x = np.mgrid[0:n, 0:n] / n
    row = np.where(y < 0.5, (x * 3) % 1, (x * 3 + 0.5) % 1)
    h = np.sqrt(np.clip(1 - (2 * row - 1) ** 2, 0, 1)) * 40
    edge = np.minimum(np.abs(y - 0.5), np.minimum(y, 1 - y)) * n
    return None, relief(h * np.clip(edge / 9, 0, 1) ** 0.5, 0.55)


def cracks():
    """How opaque a cracked, still standing windscreen is."""
    n = 1024
    rng, im = random.Random(7), Image.new("L", (n * 2, n * 2), 26)
    d = ImageDraw.Draw(im)
    for cx, cy, size in ((1240, 1120, 2.0), (520, 660, 1.1)):
        rays = sorted(rng.uniform(0, 2 * math.pi) for _ in range(int(13 * size) + 6))
        rings = [r * size for r in (26, 60, 105, 170, 260, 390, 560)]
        path = {}
        for k, a in enumerate(rays):
            p, path[k] = (cx, cy), []
            for r in rings + [900 * size]:
                a += rng.uniform(-0.05, 0.05)
                q = (cx + r * math.cos(a), cy + r * math.sin(a))
                d.line([p, q], fill=rng.randint(150, 235), width=5 if r < 400 else 3)
                path[k].append(q)
                p = q
        for i in range(len(rings)):
            for k in range(len(rays)):
                if rng.random() < 0.85 - i * 0.1:
                    d.line([path[k][i], path[(k + 1) % len(rays)][i]], fill=rng.randint(110, 200), width=3)
        d.ellipse([cx - 20 * size, cy - 20 * size, cx + 20 * size, cy + 20 * size], fill=240)
    return im.filter(ImageFilter.GaussianBlur(0.8)).resize((n, n), Image.LANCZOS)


def shift():
    """The cap of the gear knob: the gates and their numbers, cut into black plastic and filled with white. Set in a real typeface."""
    n, k = 512, 4
    im = Image.new("L", (n * k, n * k), 0)
    d = ImageDraw.Draw(im)
    here = lambda u, v: (n * k * (0.5 + u / 2), n * k * (0.5 - v / 2))
    font = ImageFont.truetype(FONT, int(n * k * 0.150))
    wide = int(n * k * 0.020)
    u = (-0.52, -0.18, 0.18, 0.52)                          # reverse, first and second, third and fourth, fifth
    for a, b in [((u[0], 0), (u[3], 0)), ((u[0], 0), (u[0], 0.24)), ((u[1], 0.24), (u[1], -0.24)), ((u[2], 0.24), (u[2], -0.24)), ((u[3], 0), (u[3], 0.24))]:
        d.line([here(*a), here(*b)], fill=255, width=wide)
        for p in (a, b):
            x, y = here(*p)
            d.ellipse([x - wide / 2, y - wide / 2, x + wide / 2, y + wide / 2], fill=255)
    for text, x, y in (("R", u[0], 0.44), ("1", u[1], 0.44), ("3", u[2], 0.44), ("5", u[3], 0.44), ("2", u[1], -0.44), ("4", u[2], -0.44)):
        d.text(here(x, y), text, fill=255, font=font, anchor="mm")
    im = im.resize((n, n), Image.LANCZOS)
    cut = np.asarray(im, np.float32) / 255
    soft = np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255
    return grey(0.035 + 0.80 * cut), relief(-soft, 2.2)


DRAWN = {f.__name__: f for f in (walnut, burr, grain, leather, nappa, velour, pepita, carpet, belt, headliner, quilt, fins, flutes, shift)}


def made(name):
    if name == "cracks":
        return {"scharf_cracks_o.dds": plate.dds(cracks().convert("RGB"), "DXT1", b"DXT1", 11), "scharf_empty_o.dds": plate.dds(Image.new("RGB", (16, 16)), "DXT1", b"DXT1", 5)}
    if name == "dirt":
        import dirt
        return {"scharf_dirt_o.dds": plate.dds(dirt.drawing(), "DXT1", b"DXT1", 12)}
    if name == "rust":
        import dirt
        colour, cover = dirt.rust()
        return {"scharf_rust_d.dds": plate.dds(colour, "DXT1", b"DXT1", 11), "scharf_rust_o.dds": plate.dds(cover, "DXT1", b"DXT1", 12)}
    colour, normal = DRAWN[name]()
    out = {f"scharf_{name}_n.dds": plate.dds(normal, "BC5", b"ATI2", int(math.log2(normal.width)) + 1)}
    if colour:
        out[f"scharf_{name}_d.dds"] = plate.dds(colour, "DXT1", b"DXT1", int(math.log2(colour.width)) + 1)
    return out


def files():
    """{file name: data}. TEXTURES names a folder that keeps finished ones between two builds."""
    if os.environ.get("TEXTURES"):
        here = Path(__file__).parent
        mark = hashlib.sha1(b"".join((here / f"{n}.py").read_bytes() for n in ("textures", "dirt", "plate"))).hexdigest()
        kept = Path(os.environ["TEXTURES"]) / f"{mark}.zip"
        if kept.exists():
            with zipfile.ZipFile(kept) as z:
                return {n: z.read(n) for n in z.namelist()}
        out = drawn()
        kept.parent.mkdir(exist_ok=True)
        with zipfile.ZipFile(kept, "w") as z:
            for n, data in out.items():
                z.writestr(n, data)
        return out
    return drawn()


def drawn():
    with ProcessPoolExecutor() as pool:
        return {k: v for part in pool.map(made, ["dirt", "rust", *DRAWN, "cracks"]) for k, v in part.items()}

