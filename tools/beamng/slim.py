"""Lighter on the graphics card: textures no larger than what one sees of them, and grain that stays in the background."""
import json
import re
import struct

GRAIN = re.compile(r"scharf_(grain|nappa|leather|velour|pepita|carpet|quilt|headliner|belt|trunk|fins|walnut|burr)_")
KEEP = re.compile(r"plate|germanypl|stamp|taillight|headlight|flutes|badge|emblem|gauge|cluster|shift|icon|skin|tyre")
DEPTH = {"grain": 0.35, "nappa": 0.40, "leather": 0.40, "velour": 0.50, "pepita": 0.45, "headliner": 0.5, "belt": 0.6, "carpet": 0.6}


def limit(name):
    if "pepita_d" in name:
        return 1024
    if GRAIN.search(name) or "camso_" in name and not KEEP.search(name):
        return 512
    return 1024


def shrink(data, most):
    """A dds file without its largest mip levels."""
    if data[:4] != b"DDS ":
        return data
    height, width = struct.unpack_from("<II", data, 12)
    mips, code = struct.unpack_from("<I", data, 28)[0], data[84:88]
    head = 148 if code == b"DX10" else 128
    form = struct.unpack_from("<I", data, 128)[0] if code == b"DX10" else 0
    if code in (b"DXT1", b"ATI1", b"BC4U") or form in (70, 71, 72, 79, 80, 81):
        size = lambda w, h: max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * 8
    elif code in (b"DXT3", b"DXT5", b"ATI2", b"BC5U") or 73 <= form <= 78 or 82 <= form <= 84 or 94 <= form <= 99:
        size = lambda w, h: max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * 16
    elif code == bytes(4):
        bits = struct.unpack_from("<I", data, 88)[0]
        size = lambda w, h: w * h * bits // 8
    else:
        return data
    at, w, h = head, width, height
    while max(w, h) > most and mips > 1:
        at, w, h, mips = at + size(w, h), max(1, w // 2), max(1, h // 2), mips - 1
    if at == head:
        return data
    new = bytearray(data[:head])
    struct.pack_into("<IIII", new, 12, h, w, size(w, h) if code != bytes(4) else size(w, 1), 0)
    struct.pack_into("<I", new, 24, struct.unpack_from("<I", data, 24)[0])
    struct.pack_into("<I", new, 28, mips)
    return bytes(new) + data[at:]


def soften(text):
    """The grain's normal maps at a strength that reads as material, not as relief."""
    materials, count = json.loads(text), 0
    for m in materials.values():
        for stage in m.get("Stages", []) if isinstance(m, dict) else []:
            kind = GRAIN.search(str(stage.get("normalMap", "")))
            if kind and kind[1] in DEPTH:
                stage["normalMapStrength"] = min(DEPTH[kind[1]], stage.get("normalMapStrength", 1))
                count += 1
    return json.dumps(materials, indent=1), count


def apply(files):
    """files: {path: bytes or text}, changed in place."""
    saved = grains = 0
    for name, data in files.items():
        if name.endswith(".dds"):
            files[name] = shrink(data, limit(name.rsplit("/", 1)[-1].lower()))
            saved += len(data) - len(files[name])
        elif name.endswith(".materials.json"):
            text, n = soften(data.decode("utf8") if isinstance(data, bytes) else data)
            if n:
                files[name], grains = text.encode("utf8"), grains + n
    if saved < 60e6 or not grains:
        raise SystemExit(f"patch failed: textures {saved / 1e6:.0f} MB, grains {grains}")
