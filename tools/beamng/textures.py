"""Small drawn textures: carpet, bonnet quilt, radiator, headliner and a cracked windscreen. Needs numpy and Pillow."""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import plate

N = 512


def relief(height, strength):
    """Normal map of a height map that repeats at its edges."""
    gx, gy = (np.roll(height, -1, a) - np.roll(height, 1, a) for a in (1, 0))
    n = np.dstack([-gx * strength, -gy * strength, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n + 1) * 127.5).astype(np.uint8))


def noise(seed, blur):
    """Repeating noise between 0 and 1."""
    a = np.random.default_rng(seed).random((N, N))
    f = np.fft.rfft2(a) * np.exp(-(np.fft.fftfreq(N)[:, None] ** 2 + np.fft.rfftfreq(N)[None] ** 2) * (2 * math.pi * blur) ** 2 / 2)
    f[0, 0] = 0
    a = np.fft.irfft2(f, (N, N))
    return np.clip(0.5 + a / a.std() / 6, 0, 1)


def grey(a):
    return Image.fromarray(np.repeat((np.clip(a, 0, 1) * 255).astype(np.uint8)[..., None], 3, 2))


def carpet():
    h = 0.6 * noise(1, 1.2) + 0.4 * noise(2, 12)
    return grey(0.45 + 0.55 * h), relief(h, 5)


def headliner():
    y, x = np.mgrid[0:N, 0:N] * 2 * math.pi / N
    h = 0.35 * (0.5 + 0.5 * np.sin(48 * x) * np.sin(48 * y)) + 0.65 * noise(3, 1.5)
    return grey(0.86 + 0.14 * h), relief(h, 1.6)


def quilt():
    """Insulation mat with stitched squares."""
    y, x = np.mgrid[0:N, 0:N] / N * 4
    h = (np.abs(np.sin(math.pi * x)) * np.abs(np.sin(math.pi * y))) ** 0.35 + 0.05 * noise(4, 1.5)
    return grey(0.55 + 0.45 * h), relief(h, 9)


def fins():
    """Radiator core: tubes with fins between them."""
    y, x = np.mgrid[0:N, 0:N] / N
    tube = np.abs((x * 16) % 1 - 0.5) < 0.14
    h = np.where(tube, 1.0, 0.45 + 0.35 * np.abs(((y * 64 + (x * 16) % 1) % 1) - 0.5))
    return grey(h * 0.9), relief(h, 3)


def cracks():
    """How opaque a cracked, still standing windscreen is."""
    rng, im = random.Random(7), Image.new("L", (N * 2, N * 2), 26)
    d = ImageDraw.Draw(im)
    for cx, cy, size in ((620, 560, 1.0), (260, 330, 0.55)):
        rays = sorted(rng.uniform(0, 2 * math.pi) for _ in range(int(26 * size) + 6))
        rings = [r * size for r in (26, 60, 105, 170, 260, 390, 560)]
        path = {}
        for k, a in enumerate(rays):
            p, path[k] = (cx, cy), []
            for r in rings + [900 * size]:
                a += rng.uniform(-0.05, 0.05)
                q = (cx + r * math.cos(a), cy + r * math.sin(a))
                d.line([p, q], fill=rng.randint(150, 235), width=3 if r < 200 else 2)
                path[k].append(q)
                p = q
        for i in range(len(rings)):
            for k in range(len(rays)):
                if rng.random() < 0.85 - i * 0.1:
                    d.line([path[k][i], path[(k + 1) % len(rays)][i]], fill=rng.randint(110, 200), width=2)
        d.ellipse([cx - 20 * size, cy - 20 * size, cx + 20 * size, cy + 20 * size], fill=240)
    return im.filter(ImageFilter.GaussianBlur(0.8)).resize((N, N), Image.LANCZOS)


def files():
    """{file name: data}"""
    out = {}
    for name, draw in (("carpet", carpet), ("headliner", headliner), ("quilt", quilt), ("fins", fins)):
        colour, normal = draw()
        out[f"scharf_{name}_d.dds"] = plate.dds(colour, "DXT1", b"DXT1")
        out[f"scharf_{name}_n.dds"] = plate.dds(normal, "BC5", b"ATI2")
    out["scharf_cracks_o.dds"] = plate.dds(cracks().convert("RGB"), "DXT1", b"DXT1")
    return out
