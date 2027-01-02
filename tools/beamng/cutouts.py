"""The export cuts openings into the painted sheet with a mask texture. Some of them are for strips that are gone, some
end in teeth. This fills those, and gives the rest smooth edges.
"""
import struct

import numpy as np
from scipy import ndimage

SIZE, HEAD = 4096, 148
EDGE = 127                                                  # the materials' threshold: half way through the soft edge
# What is filled: the cuts with these first and last columns and rows.
STRIPS = ((1102, 2722, 590, 666), (1102, 2722, 3431, 3507),             # chrome along the doors
          (3531, 3586, 1594, 2503),                                     # chrome across the boot lid
          (3291, 3720, 880, 3217),                                      # chrome above the rear bumper
          (396, 524, 731, 1156), (396, 524, 2941, 3366))                # and above the front one's ends
INTAKE = ((120, 250), (1172, 2926))                         # below the front bumper: its ends are in shreds outside these rows


def read(data):
    """The mask, True where something is cut out."""
    if data[84:88] != b"DX10" or len(data) != HEAD + SIZE * SIZE // 2:
        raise SystemExit("patch failed: the paint's mask")
    b = np.frombuffer(data[HEAD:], np.uint8).reshape(-1, 8)
    a, z = b[:, 0].astype(int), b[:, 1].astype(int)
    pal = np.zeros((len(b), 8), int)
    pal[:, 0], pal[:, 1] = a, z
    for i in range(6):
        pal[:, 2 + i] = np.where(a > z, ((6 - i) * a + (1 + i) * z) // 7, ((4 - i) * a + (1 + i) * z) // 5 if i < 4 else (0 if i == 4 else 255))
    bits = sum(b[:, 2 + i].astype(np.uint64) << np.uint64(8 * i) for i in range(6))
    px = np.stack([pal[np.arange(len(b)), ((bits >> np.uint64(3 * i)) & np.uint64(7)).astype(int)] for i in range(16)], 1)
    return px.reshape(SIZE // 4, SIZE // 4, 4, 4).transpose(0, 2, 1, 3).reshape(SIZE, SIZE) < 128


def packed(img):
    """BC4 blocks between 255 and 0."""
    h, w = img.shape
    px = img.reshape(h // 4, 4, w // 4, 4).transpose(0, 2, 1, 3).reshape(-1, 16)
    step = np.rint((255 - px.astype(float)) / 255 * 7).astype(int)      # 0 is 255, 7 is 0
    index = np.array([0, 2, 3, 4, 5, 6, 7, 1], np.uint64)[step]
    bits = np.zeros(len(px), np.uint64)
    for i in range(16):
        bits |= index[:, i] << np.uint64(3 * i)
    out = np.zeros((len(px), 8), np.uint8)
    out[:, 0] = 255
    for i in range(6):
        out[:, 2 + i] = ((bits >> np.uint64(8 * i)) & np.uint64(255)).astype(np.uint8)
    return out.tobytes()


def write(head, img):
    """With smaller copies, so that the edges stay calm from afar."""
    levels = [packed(img)]
    while img.shape[0] > 4:
        img = (img[::2, ::2].astype(int) + img[1::2, ::2] + img[::2, 1::2] + img[1::2, 1::2]) // 4
        levels.append(packed(img))
    head = bytearray(head)
    struct.pack_into("<I", head, 8, struct.unpack_from("<I", head, 8)[0] | 0x20000)     # has mipmaps
    struct.pack_into("<I", head, 28, len(levels))
    struct.pack_into("<I", head, 108, struct.unpack_from("<I", head, 108)[0] | 0x400008)
    return bytes(head) + b"".join(levels)


def filled(cut, tris):
    """Fills whatever lies within these triangles of the sheet."""
    from PIL import Image, ImageDraw
    whole = Image.new("L", (SIZE, SIZE), 0)
    draw = ImageDraw.Draw(whole)
    for _, t in tris:
        draw.polygon([(uv[0] * SIZE, uv[1] * SIZE) for _, _, uv in t], fill=1, outline=1)
    return cut & ~ndimage.binary_dilation(np.asarray(whole) > 0, iterations=2)


def mend(data, panels):
    """data: the export's mask. panels: the sheets that must not have any cuts at all."""
    cut = read(data)
    marks, _ = ndimage.label(cut, np.ones((3, 3)))
    boxes, count = ndimage.find_objects(marks), 0
    for want in STRIPS:
        for i, (rows, cols) in enumerate(boxes, 1):
            if max(abs(a - b) for a, b in zip((cols.start, cols.stop, rows.start, rows.stop), want)) < 12:
                part = cut[rows, cols]
                part[marks[rows, cols] == i] = False
                count += 1
    if count != len(STRIPS):
        raise SystemExit(f"patch failed: {count} strips' cuts found")
    (x0, x1), (y0, y1) = INTAKE
    cut[:y0, x0:x1] = cut[y1:, x0:x1] = False
    cut[:, x0:x1] &= np.roll(cut, 12, 1)[:, x0:x1]          # the opening reached below its lowest bar, and the road showed there
    cut = filled(cut, panels)
    soft = ndimage.gaussian_filter((~cut).astype(np.float32) * 255, 1.3)
    return write(data[:HEAD], np.rint(soft).astype(np.uint8))
