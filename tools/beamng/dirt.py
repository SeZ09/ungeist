"""What a wet road or a gravel stage leaves on the car: a thin, see-through layer over the sheet metal and the bumpers.

One drawing holds the side, the rear, the front and the top. Coordinates are the body mesh's (centimetres, x right, y forward, z up).
"""
import numpy as np
from PIL import Image

import panels
from vectors import cross, unit

SIZE = 2048
LIFT = 0.42                                                 # above every foil
FRONT_AXLE, REAR_AXLE = 150.0, -140.0
GROUPS = ("scharf_door_fl", "scharf_door_fr", "scharf_door_rl", "scharf_door_rr", "CarBody", "scharf_bonnet", "scharf_boot", "scharf_trim_bumper_f", "scharf_trim_bumper_r")


def place(p, n):
    """Where a point of a face that looks along n lies in the drawing (0..1, from the lower left)."""
    x, y, z = p
    s = max(range(3), key=lambda i: abs(n[i]) * (1.0, 1.15, 0.9)[i])
    z = min(max(z, 1), 127)
    if s == 0:
        u, v = (y + 250) / 500, 0.5 - z / 256
    elif s == 1:
        u, v = (x + 100) / 400 + (0.5 if n[1] > 0 else 0), 0.75 - min(z, 99) / 400
    else:
        u, v = (y + 250) / 500, 0.875 - x / 800
    return min(max(u, 0.001), 0.999), 1 - min(max(v, 0.001), 0.999)


def drawing():
    """How thick the dirt lies, 0 to 1."""
    from textures import noise
    soft = noise(SIZE, 71, 60, 90) * 0.6 + noise(SIZE, 72, 18, 34) * 0.4
    fine = noise(SIZE, 73, 1.6, 0.8)
    run = noise(SIZE, 74, 26, 2.0)                          # what the rain has washed down
    drops = np.clip((noise(SIZE, 75, 2.3, 1.2) - 0.80) / 0.05, 0, 1) + 0.8 * np.clip((noise(SIZE, 76, 1.3, 0.7) - 0.80) / 0.04, 0, 1)
    out = np.zeros((SIZE, SIZE), np.float32)
    ease = lambda a: np.clip(a, 0, 1) ** 2 * (3 - 2 * np.clip(a, 0, 1))
    half, low = SIZE // 2, SIZE // 4
    # The side: thick along the sill, plumes behind the wheels.
    y, z = np.meshgrid(np.linspace(-250, 250, SIZE), np.linspace(128, 0, half))
    a = 0.95 * ease((46 - z) / 44) + 0.13
    for axle in (FRONT_AXLE, REAR_AXLE):
        back = axle - 26 - y
        reach = np.where(back > 0, np.exp(-np.maximum(back, 0) / 58), np.exp(np.minimum(back, 0) / 9))
        a = np.maximum(a, reach * np.clip(1.12 - (z - 6) / (50 + 0.12 * np.maximum(back, 0)), 0, 1) * 1.05)
    a *= 1 - 0.55 * ease((z - 66) / 16)
    out[:half] = a * (0.50 + 0.75 * soft[:half]) * (0.72 + 0.5 * fine[:half]) * (0.80 + 0.35 * run[:half]) + drops[:half] * 0.55 * np.clip(a * 1.7, 0, 1)
    # The rear sucks the dust in, the front catches the spray of others.
    z = np.linspace(100, 0, low)[:, None]
    k = slice(half, half + low)
    # Crusts with clean plastic between them: an even, thin coat over a shiny bumper looks like bronze paint.
    def crust(much, a, b):
        grain = 1.1 * (soft[k, a:b] - 0.5) + 0.7 * (fine[k, a:b] - 0.5) + 0.5 * (run[k, a:b] - 0.5)
        return 0.06 + 0.94 * ease((much + grain - 0.42) / 0.34)
    out[k, :half] = crust(0.14 + 0.70 * ease((48 - z) / 34), 0, half)
    out[k, half:] = np.maximum(crust(0.10 + 0.72 * ease((36 - z) / 34), half, SIZE), 0.95 * drops[k, half:])
    # Dust on the top.
    k = slice(half + low, None)
    out[k] = 0.16 * (0.5 + 0.9 * soft[k]) * (0.7 + 0.6 * fine[k]) + 0.22 * drops[k]
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).convert("RGB")


WHEEL, ARCH = 14.6, 36.5                                    # height of the axles, radius of the arches


def rust():
    """Where fourteen winters have come through: colour and cover."""
    from textures import noise
    half, low = SIZE // 2, SIZE // 4
    big, mid, fine = noise(SIZE, 81, 34, 20), noise(SIZE, 82, 9, 5), noise(SIZE, 83, 1.8, 1.0)
    risk = np.zeros((SIZE, SIZE), np.float32)
    y, z = np.meshgrid(np.linspace(-250, 250, SIZE), np.linspace(128, 0, half))
    for axle in (FRONT_AXLE, REAR_AXLE):
        r = np.hypot(y - axle, z - WHEEL)
        risk[:half] = np.maximum(risk[:half], np.exp(-np.abs(r - ARCH - 1.5) / 3.6) * (1.0 if axle < 0 else 0.86))
    risk[:half] = np.maximum(risk[:half], np.exp(-np.maximum(z - 8, 0) / 4.5) * 0.86)
    risk[:half] = np.maximum(risk[:half], np.exp(-np.abs(y + 92) / 5) * np.exp(-np.abs(z - 40) / 14) * 0.70)
    z = np.linspace(100, 0, low)[:, None]
    risk[half:half + low, :half] = np.maximum(np.exp(-np.abs(z - 61) / 3.0) * 0.84, np.exp(-np.abs(z - 44) / 3.0) * 0.7)
    risk[half:half + low, half:] = np.exp(-np.abs(z - 63) / 3.0) * 0.6
    y = np.linspace(-250, 250, SIZE)[None]
    risk[half + low:] = 0.80 * np.exp(-np.abs(y - 203) / 5) + 0.62 * np.exp(-np.abs(y + 236) / 4)
    seed = big * 0.55 + mid * 0.35 + fine * 0.10
    cover = np.clip((risk * 0.62 + seed * 0.62 - 0.80) / 0.035, 0, 1)
    tone = np.clip(0.25 + 0.9 * (mid - 0.35) + 0.5 * (fine - 0.5), 0, 1)[..., None]
    colour = (1 - tone) * np.array([62, 30, 18]) + tone * np.array([150, 76, 34])
    grey_ = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).convert("RGB")
    return Image.fromarray(np.clip(colour, 0, 255).astype(np.uint8)).resize((1024, 1024), Image.LANCZOS), grey_(cover)


def layer(mat, tris, lift=LIFT):
    out = []
    for _, t in tris:
        a, b, c = (p for p, _, _ in t)
        n = cross(panels.add(b, a, -1), panels.add(c, a, -1))
        if sum(k * k for k in n) < 1e-9:
            continue
        n = unit(n)
        if n[2] < -0.75:                                    # nobody looks there
            continue
        out.append((mat, [(panels.add(p, unit(m), lift), m, place(p, n)) for p, m, _ in t]))
    return out


def parts(kit):
    """[(slot, key, title, value, [(mesh, group)], jbeam text)], meshes"""
    table, meshes = [], {}
    sheets = {g: kit.sheets.sheets[g] + [t for t in kit.strips.get(g, []) if max(p[2] for p, _, _ in t[1]) - min(p[2] for p, _, _ in t[1]) < 14] for g in GROUPS}
    short = lambda g: g.replace("scharf_", "").replace(f"{kit.uid}_EFixtureType::EFT_", "").lower()
    for key, title, tint, thick in (("road", "Winter Road Grime", (0.34, 0.325, 0.30), 0.80), ("gravel", "Gravel: Dust and Mud That Build Up as You Drive", (0.40, 0.335, 0.255), 0.95)):
        mat = kit.looks.film(f"dirt_{key}", "scharf_dirt_o.dds", tint, thick)
        if key == "gravel":                                 # grows with every metre off the tarmac, see splash() in scharfCabin.lua
            mat = kit.glow.steps("mud", "scharf_mud", kit.looks.gone, kit.looks.film("dust_gravel", "scharf_dirt_o.dds", (0.47, 0.41, 0.33), 0.50), mat)
        rows = []
        for g in sheets:
            tris = layer(mat, sheets[g])
            if not tris:
                raise SystemExit(f"patch failed: dirt {g}")
            name = f"dirt_{key}_{short(g)}"
            meshes[f"{kit.uid}_{name}"] = tris
            rows.append((name, g))
        table.append(("scharf_dirt", key, title, 0, rows, ""))
    film, brown = kit.looks.film("dirt_aged", "scharf_dirt_o.dds", (0.30, 0.285, 0.255), 0.42), kit.looks.film("rust", "scharf_rust_o.dds", (1, 1, 1), 1.0, "scharf_rust_d.dds")
    rows = []
    for g in sheets:
        name = f"dirt_aged_{short(g)}"
        meshes[f"{kit.uid}_{name}"] = layer(film, sheets[g]) + ([] if "bumper" in g.lower() else layer(brown, sheets[g], 0.20))
        rows.append((name, g))
    table.append(("scharf_dirt", "aged", "Fourteen Winters: Dull Paint, Grime, Rust", 0, rows, ""))
    return table, meshes
