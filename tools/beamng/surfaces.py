"""New surfaces for the exported materials: grain, leather, velour and cloth instead of plain colours and small maps.

The export's plastics repeat their texture every centimetre, so their coordinates are stretched to the size
the new textures are drawn at.
"""
import re

from vectors import cross, dot, unit

PLASTIC = 12.0
# Material: factor for its texture coordinates.
STRETCH = {"mi_plastic_matte": 1 / PLASTIC, "mi_plastic_matte_black": 1 / PLASTIC, "mi_plastic_matte_darkgrey": 1 / PLASTIC,
           "mp_plastic_inst": 1 / PLASTIC, "mp_plastic": 1 / PLASTIC, "rb_rk_alcantara_master": 49.3 / 12}
BAY = 106.0                                                 # the floor pan is painted ahead of this, undersealed behind
LOW = 22.0                                                  # and so is what shows under the bumper


def clear_glass(materials):
    """The export's windows let three per cent of the light through, and only from outside. Ordinary slightly green glass instead."""
    count = 0
    for m, v in materials.items():
        if "_cp_windows_" in m:
            v["Stages"][0].update({"diffuseColor": [0.10, 0.16, 0.145, 1], "opacityFactor": 0.16, "roughnessFactor": 0.02, "metallicFactor": 0})
            count += 1
    return count


def short(material, uid):
    return re.sub(rf"^material_\d+_|_{uid}$", "", material)


TRIANGLES = re.compile(r'<triangles count="(\d+)" material="([^"]+)">(.*?)<p>([^<]*)</p>\s*</triangles>', re.S)


def geometries(dae, work):
    """Runs work(name, geometry text) over every geometry."""
    return re.sub(r'<geometry id="([^"]+)-lib".*?</geometry>', lambda m: work(m[1], m[0]), dae, flags=re.S)


def offset(inputs, semantic, which=None):
    return next(int(re.search(r'offset="(\d+)"', i)[1]) for i in re.findall(r"<input[^>]*>", inputs)
                if f'semantic="{semantic}"' in i and (which is None or f'set="{which}"' in i))


def stretch(dae, uid):
    count = [0]

    def work(_, geo):
        if not any(short(m[2], uid) in STRETCH for m in TRIANGLES.finditer(geo)):
            return geo
        head = re.search(r'<float_array id="([^"]*-UV0-array)" count="(\d+)">([^<]*)<', geo)
        v, fixed, new = head[3].split(), set(), {}
        for m in TRIANGLES.finditer(geo):
            if short(m[2], uid) not in STRETCH:
                fixed.update(m[4].split()[offset(m[3], "TEXCOORD", 0)::m[3].count("<input")])

        def block(m):
            k = STRETCH.get(short(m[2], uid))
            if not k:
                return m[0]
            idx, step, o = m[4].split(), m[3].count("<input"), offset(m[3], "TEXCOORD", 0)
            for j in range(o, len(idx), step):
                i = idx[j]
                if (i, k) not in new:
                    at = 2 * int(i)
                    pair = [f"{float(c) * k:.5f}" for c in v[at:at + 2]]
                    if i in fixed or any((i, other) in new for other in STRETCH.values()):
                        new[i, k] = str(len(v) // 2)                   # another surface uses this one too
                        v.extend(pair)
                    else:
                        new[i, k] = i
                        later[at] = pair
                idx[j] = new[i, k]
            return f'<triangles count="{m[1]}" material="{m[2]}">{m[3]}<p>{" ".join(idx)}</p></triangles>'
        later = {}
        geo = TRIANGLES.sub(block, geo)
        for at, pair in later.items():
            v[at:at + 2] = pair
        count[0] += len(new)
        source = head[1]
        geo = geo.replace(head[0], f'<float_array id="{source}" count="{len(v)}">{" ".join(v)}<', 1)
        geo, n = re.subn(rf'(<accessor source="#{re.escape(source)}" count=")\d+"', rf'\g<1>{len(v) // 2}"', geo)
        if n != 1:
            raise SystemExit("patch failed: texture coordinate count")
        return geo
    dae = geometries(dae, work)
    if count[0] < 10000:
        raise SystemExit(f"patch failed: texture coordinates {count[0]}")
    return dae


def mend(dae):
    """A few suspension parts were exported with normals that are not numbers. They take the one of their triangle."""
    def work(_, geo):
        if "nan" not in geo:
            return geo
        floats = {k: re.search(rf'<float_array id="[^"]*-{k}-array"[^>]*>([^<]*)<', geo)[1].split() for k in ("POSITION", "Normal0")}
        P, N = floats["POSITION"], floats["Normal0"]
        for m in TRIANGLES.finditer(geo):
            v, step, o = m[4].split(), m[3].count("<input"), offset(m[3], "NORMAL")
            for t in range(0, len(v), 3 * step):
                bad = [int(v[t + k * step + o]) for k in range(3) if "nan" in N[3 * int(v[t + k * step + o])]]
                if bad:
                    a, b, c = ([float(x) for x in P[3 * int(v[t + k * step]):][:3]] for k in range(3))
                    n = cross([q - p for p, q in zip(a, b)], [q - p for p, q in zip(a, c)])
                    n = unit(n) if dot(n, n) > 1e-12 else (0, 0, 1)
                    for i in bad:
                        N[3 * i:3 * i + 3] = [f"{x:.5f}" for x in n]
        text = re.sub(r"-?nan(\(\w+\))?", "0", " ".join(N))
        return re.sub(r'(<float_array id="[^"]*-Normal0-array"[^>]*>)[^<]*', lambda m: m[1] + text, geo, count=1)
    return geometries(dae, work)


def paint_bay(dae, uid, paint):
    """The floor pan was bare steel with yellow seams: body colour in the engine bay, black underseal elsewhere."""
    name, moved = f"{uid}_chassis1", [0]

    def work(which, geo):
        if which != name:
            return geo
        P = re.search(r'<float_array id="[^"]*-POSITION-array"[^>]*>([^<]*)<', geo)[1].split()
        ahead, inputs = [], None

        def block(m):
            nonlocal inputs
            if short(m[2], uid) not in ("chassis_steel", "m_seamsealer"):
                return m[0]
            v, step, keep = m[4].split(), m[3].count("<input"), []
            inputs = m[3]
            for t in range(0, len(v), 3 * step):
                y, z = (sum(float(P[3 * int(v[t + k * step]) + i]) for k in range(3)) / 3 for i in (1, 2))
                (ahead if y > BAY and z > LOW else keep).append(" ".join(v[t:t + 3 * step]))
            return f'<triangles count="{len(keep)}" material="{m[2]}">{m[3]}<p>{" ".join(keep)}</p></triangles>'
        geo = TRIANGLES.sub(block, geo)
        end = geo.rindex("</triangles>") + len("</triangles>")
        moved[0] = len(ahead)
        return geo[:end] + f'\n<triangles count="{len(ahead)}" material="{paint}">{inputs}<p>{" ".join(ahead)}</p></triangles>' + geo[end:]
    dae = geometries(dae, work)
    if moved[0] < 2000:
        raise SystemExit(f"patch failed: engine bay {moved[0]}")
    at = dae.index("<instance_material", dae.index(f"#{name}-lib", dae.index("<library_visual_scenes>")))
    return dae[:at] + f'<instance_material symbol="{paint}" target="#{paint}" />\n' + dae[at:]


def apply(materials, uid):
    """Swap the maps of the exported materials."""
    count = {}

    def maps(stage, name, **more):
        for k in ("roughnessMap", "ambientOcclusionMap"):
            stage.pop(k, None)
        stage.update(normalMap=f"scharf_{name}_n.dds", normalMapStrength=1, metallicFactor=0, useAnisotropic=True, **more)
        count[name] = count.get(name, 0) + 1
    for key, mat in materials.items():
        what = short(re.sub(r"_(off|on|onIntense)$", "", key), uid)
        stage = mat.get("Stages", [{}])[0]
        if what in STRETCH and "plastic" in what:
            maps(stage, "grain", roughnessFactor=0.52)
        elif what == "cs_suede_inst":
            maps(stage, "velour", diffuseMap="scharf_velour_d.dds", roughnessFactor=0.92)
        elif what == "cs_cloth_lines_inst":
            maps(stage, "pepita", diffuseMap="scharf_pepita_d.dds", roughnessFactor=0.90)
        elif what == "rb_rk_alcantara_master":
            maps(stage, "nappa", diffuseMap="scharf_nappa_d.dds", roughnessFactor=0.46)
        elif what == "fixtureglass_headlight_002":
            stage.update(normalMap="scharf_flutes_n.dds", normalMapStrength=1)
            count["flutes"] = count.get("flutes", 0) + 1
        elif what.startswith("fixtureglass_indicatorlight"):
            # The export's yellow mirrors whatever light there is, and glows at night. Plain deep amber instead.
            stage.update(diffuseColor=[0.76, 0.30, 0.022, stage.get("opacityFactor", 0.9)], metallicFactor=0, roughnessFactor=0.10)
            count["amber"] = count.get("amber", 0) + 1
        elif "numberplate" in what:
            stage.update(metallicFactor=0, roughnessFactor=0.34)
        elif what == "m_chrome":                            # bolts and rods: the export's chrome is white plastic
            stage.update(diffuseColor=[0.72, 0.72, 0.72, 1], metallicFactor=1, roughnessFactor=0.2)
        elif what == "mi_castalloy_morphable":              # calipers and the inside of the wheels
            stage.update(diffuseColor=[0.42, 0.42, 0.43, 1], metallicFactor=0.9, roughnessFactor=0.52)
        # The prisms in the lenses, which the export hardly shows.
        if "taillightreflector_05" in str(stage.get("normalMap")):
            stage.update(normalMapStrength=0.7, roughnessFactor=0.06)
        elif what in ("chassis_steel", "m_seamsealer"):
            stage.update(diffuseColor=[0.030, 0.030, 0.031, 1], roughnessFactor=0.75, metallicFactor=0)
            count["underseal"] = count.get("underseal", 0) + 1
    if set(count) != {"grain", "velour", "pepita", "nappa", "flutes", "underseal", "amber"}:
        raise SystemExit(f"patch failed: surfaces {count}")
    return materials, count
