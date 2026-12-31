"""Draw the 1980s number plate: black on white, no country strip. Needs numpy and Pillow."""
import io
import json
import math
import struct
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

TEXT = ("KB", "UN 200")
# The other cars' plates: UN is the works' own series, UR Rennsport's; authorities have a number alone.
OTHERS = {"230": "UN 230", "270": "UN 270", "203": "UN 203", "273": "UN 273", "s30": "UR 30", "rally": "UR 3", "black": "UN 143", "sperber": "SP 28", "rauhfeld": "RF 34",
          "sturm": "WS 1", "taxi": "TX 412", "police": "3021", "aged": "HE 527"}
W, H = 2048, 512                    # texture; the plate itself is 520 x 110 mm
MM = (W / 520, H / 110)
HIGH, WIDE, PEN = 75, 41, 9.5       # letters, mm
SCALE = 3                           # drawn larger, then shrunk

# Centre lines in a 1 x 1 box, y up; arcs are (centre, radii, from, to) in degrees.
A = lambda cx, cy, rx, ry, a, b: [(cx + rx * math.cos(math.radians(a + (b - a) * i / 24)),
                                   cy + ry * math.sin(math.radians(a + (b - a) * i / 24))) for i in range(25)]
LETTERS = {
    "K": [[(0, 0), (0, 1)], [(0.95, 1), (0.02, 0.42)], [(0.32, 0.6), (1, 0)]],
    "B": [[(0, 0), (0, 1), *A(0.55, 0.76, 0.4, 0.24, 90, -90), (0, 0.52)], [(0.5, 0.52), *A(0.55, 0.26, 0.45, 0.26, 90, -90), (0, 0)]],
    "U": [[(0, 1), *A(0.5, 0.26, 0.5, 0.26, 180, 360), (1, 1)]],
    "N": [[(0, 0), (0, 1), (1, 0), (1, 1)]],
    "R": [[(0, 0), (0, 1), *A(0.55, 0.74, 0.42, 0.26, 90, -90), (0, 0.48)], [(0.5, 0.48), (1, 0)]],
    "P": [[(0, 0), (0, 1), *A(0.55, 0.74, 0.42, 0.26, 90, -90), (0, 0.48)]],
    "S": [[*A(0.5, 0.75, 0.46, 0.25, 25, 270), *A(0.5, 0.25, 0.48, 0.25, 90, -155)]],
    "F": [[(0, 0), (0, 1), (0.92, 1)], [(0, 0.52), (0.78, 0.52)]],
    "E": [[(0.95, 0), (0, 0), (0, 1), (0.92, 1)], [(0, 0.52), (0.78, 0.52)]],
    "H": [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, 0.52), (1, 0.52)]],
    "T": [[(0, 1), (1, 1)], [(0.5, 1), (0.5, 0)]],
    "W": [[(0, 1), (0.24, 0), (0.5, 0.8), (0.76, 0), (1, 1)]],
    "X": [[(0, 0), (1, 1)], [(0, 1), (1, 0)]],
    "1": [[(0.22, 0.74), (0.62, 1), (0.62, 0)]],
    "3": [[*A(0.48, 0.75, 0.44, 0.25, 160, -90), *A(0.5, 0.25, 0.48, 0.27, 90, -160)]],
    "4": [[(0.74, 0), (0.74, 1), (0, 0.26), (1, 0.26)]],
    "5": [[(0.92, 1), (0.14, 1), (0.05, 0.52), *A(0.48, 0.31, 0.5, 0.31, 130, -155)]],
    "7": [[(0, 1), (1, 1), (0.36, 0)]],
    "8": [[*A(0.5, 0.76, 0.42, 0.24, -90, 270)], [*A(0.5, 0.26, 0.5, 0.26, -90, 270)]],
    "2": [[*A(0.5, 0.74, 0.47, 0.26, 170, -25), (0.03, 0), (1, 0)]],
    "0": [[(0, 0.27), *A(0.5, 0.73, 0.5, 0.27, 180, 0), *A(0.5, 0.27, 0.5, 0.27, 0, -180)]],
}


def draw(TEXT=TEXT):
    size = (W * SCALE, H * SCALE)
    k = (MM[0] * SCALE, MM[1] * SCALE)
    ink, relief = Image.new("L", size, 0), Image.new("L", size, 0)
    P = ImageDraw.Draw(ink)
    at = lambda x, y: (x * k[0], (110 - y) * k[1])

    def dot(d, x, y, r, fill=255):
        d.ellipse([*at(x - r, y + r), *at(x + r, y - r)], fill=fill)

    def stroke(path, pen=PEN):
        for (x0, y0), (x1, y1) in zip(path, path[1:]):
            n = max(2, int(math.dist((x0, y0), (x1, y1)) * 3))
            for i in range(n + 1):
                dot(P, x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, pen / 2)

    gap, seal = 11.0, 50.0
    widths = [WIDE + gap if c != " " else 22 for c in "".join(TEXT)]
    x = (520 - sum(widths) - seal + gap) / 2
    seal_x = None
    for i, word in enumerate(TEXT):
        for c in word:
            if c == " ":
                x += 22
                continue
            for path in LETTERS[c]:
                stroke([(x + PEN / 2 + px * (WIDE - PEN), 17.5 + PEN / 2 + py * (HIGH - PEN)) for px, py in path])
            x += WIDE + gap
        if i == 0:
            seal_x = x - gap + (seal + gap) / 2
            x += seal
    frame = Image.new("L", size, 0)
    F = ImageDraw.Draw(frame)
    F.rounded_rectangle([*at(4, 106), *at(516, 4)], radius=9 * k[1], outline=255, width=int(3.2 * k[1]))
    ink = Image.fromarray(np.maximum(np.asarray(ink), np.asarray(frame)))
    white = np.full((*size[::-1], 3), (236, 236, 230), np.uint8)
    mask = np.asarray(ink)[..., None] / 255
    art = Image.fromarray((white * (1 - mask) + np.array([18, 18, 20]) * mask).astype(np.uint8))
    D = ImageDraw.Draw(art)
    # Registration seal below, inspection sticker above.
    for y, r, rim, face in ((36, 17, (120, 120, 125), (205, 206, 208)), (76, 15.5, (20, 20, 20), (214, 120, 30))):
        dot(D, seal_x, y, r, rim)
        dot(D, seal_x, y, r - 1.2, face)
    wing = [(0, 9), (2, 6), (13, 9), (11, 3), (7, -1), (3, -2), (4, -9), (0, -7)]
    wing += [(-px, py) for px, py in reversed(wing)]
    D.polygon([at(seal_x + px, 36 + py) for px, py in wing], fill=(40, 40, 44))
    for i in range(12):
        a = math.radians(30 * i)
        dot(D, seal_x + 11.5 * math.sin(a), 76 + 11.5 * math.cos(a), 1.7 if i % 3 else 2.3, (20, 20, 20))
    dot(D, seal_x, 76, 5.5, (20, 20, 20))
    height = np.asarray(ink.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(3)), float) / 255
    gy, gx = np.gradient(height)
    n = np.dstack([-gx * 9, -gy * 9, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return art.resize((W, H), Image.LANCZOS), Image.fromarray(((n + 1) * 127.5).astype(np.uint8))


def dds(image, fmt, code, levels=10):
    """A DDS file with its smaller versions, laid out like the exported ones."""
    data, size = b"", image.size
    for _ in range(levels):
        w, h = image.size
        out = io.BytesIO()
        (image if min(w, h) >= 4 else image.resize((max(w, 4), max(h, 4)))).save(out, "DDS", pixel_format=fmt)
        raw = out.getvalue()
        data += raw[148 if raw[84:88] == b"DX10" else 128:]
        image = image.resize((max(1, w // 2), max(1, h // 2)), Image.BOX)
    head = struct.pack("<4s7I44x2I4s20x5I", b"DDS ", 124, 0x21007, size[1], size[0], 0, 0, levels,
                       32, 4, code, 0x401008, 0, 0, 0, 0)
    return head + data


def textures():
    colour, normal = draw()
    return dds(colour, "DXT1", b"DXT1"), dds(normal, "BC5", b"ATI2")


def other(key):
    """The same at half the size for another car."""
    half = lambda image: image.resize((W // 2, H // 2), Image.BOX)
    colour, normal = map(half, draw(("KB", OTHERS[key])))
    return dds(colour, "DXT1", b"DXT1", 9), dds(normal, "BC5", b"ATI2", 9)


def skins(uid, materials):
    """The other plates as skins. Returns (parts, materials, {file: data})"""
    name = next(m for m in materials if "numberplate_germany" in m)
    parts, new, files = {}, {}, {}
    with ProcessPoolExecutor(3) as pool:
        drawn = dict(zip(OTHERS, pool.map(other, OTHERS)))
    for key, text in OTHERS.items():
        skin = f"scharf_plate_{key}"
        parts[f"skin_plate_{key}_{uid}"] = {"information": {"authors": "SeZ09", "name": f"KB {text}", "value": 0}, "slotType": "skin_plate", "skinName": skin}
        mat = json.loads(json.dumps(materials[name]))
        mat["name"] = mat["mapTo"] = f"{name}.skin_plate.{skin}"
        mat["Stages"][0].update(diffuseMap=f"{skin}_d.dds", normalMap=f"{skin}_n.dds")
        new[mat["name"]] = mat
        files[f"{skin}_d.dds"], files[f"{skin}_n.dds"] = drawn[key]
    return parts, new, files
