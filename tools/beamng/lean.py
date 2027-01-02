"""Fewer triangles and fewer draws, without a change one sees.

The last step of the build. Every mesh loses the edges whose removal moves its surface, its shading and its textures by
less than a given amount; panels that fold in a crash keep enough points to fold. Blocks of the same material in one mesh
become one. Centimetres, as in the meshes.
"""
import ctypes
import json
import multiprocessing
import re

import meshoptimizer.simplifier as simplifier
import numpy as np

import shelf

# The Python package does not say which types this function takes.
_words, _size = ctypes.POINTER(ctypes.c_uint), ctypes.c_size_t
_floats = ctypes.POINTER(ctypes.c_float)
simplifier.lib.meshopt_simplifyWithAttributes.argtypes = [_words, _words, _size, _floats, _size, _size, _floats, _size, _floats, _size,
                                                          ctypes.POINTER(ctypes.c_ubyte), _size, ctypes.c_float, ctypes.c_uint, _floats]
simplifier.lib.meshopt_simplifyWithAttributes.restype = _size

# (mesh, how far its surface may move in mm, how far its shading may turn, how far its textures may slide, a point has to
# stay every so many cm or 0). Small numbers for shading: paint and polished metal show every wave.
RULES = [(re.compile(p), *rest) for p, *rest in (
    (r"^(chassis|suspension|brakecaliper|brakedisc|exhaust|mainexhaust|underside|under|tank|crossmember)", 7.0, 0.9, 1.0, 0),
    (r"^(engine|bay|inner|openings|trunk|boot_lining|saloon_inner|radiator|airway)", 2.5, 0.2, 0.05, 0),
    (r"^tyre", 0.6, 0.06, 0.003, 0), (r"^(wheel|rim|cap)", 0.5, 0.003, 0.05, 0),
    (r"^(body|bonnet|boot|door|look_|saloon_tail|gate|two_tone|sign_)", 0.5, 0.003, 0.03, 9),
    (r"^(trim_bumper|front|mirror|trim)", 0.6, 0.02, 0.02, 9),
    (r"^(headliner|floor|mats)", 1.5, 0.2, 0.02, 12), (r"^inside", 0.5, 0.05, 0.02, 0), (r"^(rs_|kit_|lip_|sperber|sturm|rauhfeld)", 0.2, 0.003, 0.02, 9),
    (r"^seats", 0.8, 0.12, 0.02, 0), (r"^(steering_wheel|stick|gaiter|stalk|key|dashboard|cluster|dials|handbrake|knob|switch|pedal)", 0.35, 0.04, 0.02, 0),
    (r"", 0.8, 0.10, 0.02, 0))]
# Within a mesh some materials have limits of their own, where these are tighter: paint (the export keeps the wings in the same mesh
# as the underside) and lettering, which is flat and tiny.
APART = [(re.compile(r"m_carpaint|paint_second|lower_grey"), (0.4, 0.0012, 0.05, 7)), (re.compile(r"scharf_(cluster_print|print|icon|lamp_|lit_|radio|white|red|dash_blue|cluster_red|thread|seam|shift_cap|badge)"), (0.06, 0.1, 0.02, 0)),
         (re.compile(r"scharf_(chrome|cluster_ring|front_mirror|front_edge|silver|alloy)"), (0.12, 0.1, 0.05, 0))]
GEOMETRY = re.compile(r'<geometry\s+id\s*=\s*"([^"]+)-lib".*?</geometry>', re.S)
TRIANGLES = re.compile(r'<triangles\s+count\s*=\s*"(\d+)"\s+material\s*=\s*"([^"]+)"\s*>(.*?)<p>([^<]*)</p>', re.S)


def rule(name):
    return next(rest for p, *rest in RULES if p.search(name))


def read(text):
    """{mesh: (materials, which one each corner has, corners: position, normal, two textures)}"""
    out = {}
    for g in GEOMETRY.finditer(text):
        body = g[0]
        arrays = {m[1]: np.array(m[2].split(), np.float32) for m in re.finditer(r'<float_array\s+id\s*=\s*"([^"]+)-array"[^>]*>([^<]*)<', body)}
        mats, which, rows = [], [], []
        for t in TRIANGLES.finditer(body):
            source = re.findall(r'source\s*=\s*"#([^"]+)"', t[3])
            idx = np.array(t[4].split(), np.int64).reshape(-1, len(source))
            if not len(idx):
                continue
            source[0] = source[0].replace("-VERTEX", "-POSITION")
            rows.append(np.hstack([arrays[s].reshape(-1, 3 if k < 2 else 2)[idx[:, k]] for k, s in enumerate(source)]))
            if t[2] not in mats:
                mats.append(t[2])
            which.append(np.full(len(idx), mats.index(t[2])))
        if rows:
            out[g[1]] = mats, np.concatenate(which), np.concatenate(rows)
    return out


def welded(which, rows, rough=False):
    """Corners that say the same are one vertex. Rough: where nobody looks, hard edges and textures do not count."""
    grid = np.round(np.hstack([which[:, None], rows * ([100] * 3 + [1.4] * 3 + [0] * 4 if rough else [400] * 3 + [40] * 3 + [2000] * 4)])).astype(np.int64)
    key = np.ascontiguousarray(grid).view([("", np.int64)] * grid.shape[1]).ravel()
    _, first, back = np.unique(key, return_index=True, return_inverse=True)
    return which[first], rows[first], back.ravel().astype(np.uint32)


def thin(job):
    """Simplifies a mesh, in groups where some of its materials have limits of their own."""
    name, mats, which, rows, *how = job
    limits = [next(((own[0], min(own[1], how[1]), min(own[2], how[2]), max(own[3], how[3])) for p, own in APART if p.search(m) and own[0] < how[0]), tuple(how)) for m in mats]
    parts, at = [], 0
    for own in dict.fromkeys(limits):
        k = np.isin(which, [i for i, l in enumerate(limits) if l == own])
        if k.any():
            _, _, w, r, i = thinned((name, mats, which[k], rows[k], *own))
            parts.append((w, r, i + at))
            at += len(r)
    return name, mats, *(np.concatenate(p) for p in zip(*parts))


def thinned(job):
    name, mats, which, rows, mm, turn, shift, every = job
    raw = which, rows
    which, rows, idx = welded(which, rows, turn > 0.5)
    t = idx.reshape(-1, 3)
    idx = np.ascontiguousarray(t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])].ravel())
    if len(idx) > 60:
        whole = idx
        place = np.ascontiguousarray(rows[:, :3], np.float32)
        size = float(np.ptp(place, axis=0).max())
        limit = mm / 10 / size
        hold = np.zeros(len(rows), np.uint8)
        if every:
            cells = np.floor(place / every).astype(np.int64)
            _, one = np.unique(cells, axis=0, return_index=True)
            spots = {tuple(p) for p in np.round(place[one], 2).tolist()}
            hold[[i for i, p in enumerate(np.round(place, 2).tolist()) if tuple(p) in spots]] = 1
        out = np.zeros(len(idx), np.uint32)
        n = simplifier.simplify_with_attributes(out, idx, place, np.ascontiguousarray(rows[:, 3:], np.float32),
                                                np.array([limit / turn] * 3 + [limit / shift] * 4, np.float32), vertex_lock=hold,
                                                target_index_count=0, target_error=limit, options=simplifier.SIMPLIFY_PRUNE)
        idx = out[:n]
        if n < 0.04 * len(whole):                           # a thin part that was smaller than the allowance
            return thinned((name, mats, *raw, mm / 3, min(turn, 0.5), shift, every))
    used, idx = np.unique(idx, return_inverse=True)
    return name, mats, which[used], rows[used], idx.ravel()


def geometry(name, mats, which, rows, idx):
    out = [f'<geometry id="{name}-lib" name="{name}Mesh"><mesh>']
    for src, a, b, axes, form in (("POSITION", 0, 3, "XYZ", "%.6g"), ("Normal0", 3, 6, "XYZ", "%.3g"), ("UV0", 6, 8, "ST", "%.5g"), ("UV1", 8, 10, "ST", "%.5g")):
        part = rows[:, a:b].ravel().tolist()
        params = "".join(f'<param name="{x}" type="float"/>' for x in axes)
        out.append(f'<source id="{name}-{src}"><float_array id="{name}-{src}-array" count="{len(part)}">{" ".join([form % v for v in part])}</float_array>'
                   f'<technique_common><accessor source="#{name}-{src}-array" count="{len(rows)}" stride="{b - a}">{params}</accessor></technique_common></source>')
    out.append(f'<vertices id="{name}-VERTEX"><input semantic="POSITION" source="#{name}-POSITION"/></vertices>')
    t = idx.reshape(-1, 3)
    for k, m in enumerate(mats):
        some = t[which[t[:, 0]] == k].ravel().tolist()
        if some:
            out.append(f'<triangles count="{len(some) // 3}" material="{m}"><input semantic="VERTEX" offset="0" source="#{name}-VERTEX"/>'
                       f'<input semantic="NORMAL" offset="1" source="#{name}-Normal0"/><input semantic="TEXCOORD" offset="2" set="0" source="#{name}-UV0"/>'
                       f'<input semantic="TEXCOORD" offset="3" set="0" source="#{name}-UV1"/><p>{" ".join([f"{i} {i} {i} {i}" for i in some])}</p></triangles>')
    return "\n".join([*out, "</mesh></geometry>"])


def drawn(job):
    return job[0], geometry(*job)


# Materials no eye tells apart. Each one on a mesh is a draw of its own, so the left one stands in for the others.
ALIKE = {
    "material_21_mi_plastic_matte_black": "material_6_mp_plastic_inst material_89_mp_plastic material_108_mp_plastic material_35_mi_plastic_matte_black "
                                          "material_66_mi_plastic_matte_black material_93_mi_plastic_matte_black material_114_mi_roughplasticspline material_45_m_blackplastic "
                                          "material_26_fixturemat_blackplastic_001 material_44_black",
    "material_34_mi_plastic_matte": "material_37_mi_plastic_matte material_43_mi_plastic_matte material_87_mi_plastic_matte material_95_mi_plastic_matte material_58_panel_0",
    "scharf_trim_black": "scharf_extra_black scharf_dash_key scharf_bay_black scharf_cluster_well scharf_cluster_board scharf_sign_ink",
    "scharf_vinyl": "scharf_dash_face",
    "scharf_gap": "scharf_dash_deep scharf_cluster_dial scharf_cluster_window scharf_extra_hole scharf_rs_opening scharf_bay_rubber material_82_m_blackhole material_116_m_blackhole",
    "scharf_gloss_black": "scharf_dash_gloss scharf_rs_black scharf_cluster_hub scharf_bucket_shell",
    "material_3_chassis_steel": "material_4_m_seamsealer material_5_m_blackrubber material_113_m_blackrubber material_7_mi_suspensionpaintblack material_15_mi_suspensionpaintred "
                                "scharf_cage_foam scharf_front_house scharf_rubber scharf_hinge scharf_arm",
    "material_13_mi_castalloy_morphable": "material_18_m_castiron_forged material_17_m_castalloy_inst_2",
    "material_16_m_machinedmetal": "material_8_m_bolt material_20_m_bolt_morphable material_120_m_forgedsteel material_9_mi_machinedmetal_morphable material_119_mi_driveshaft_axle_hub "
                                   "material_122_mi_fasteners_galvanized material_124_m_exhaust material_118_m_exhaust_01 material_123_m_shinyexhaust",
    "scharf_steel": "scharf_front_satin scharf_guard",
    "scharf_chrome": "material_11_chromefixture material_27_fixtureopaque_chrome_001 material_51_fixtureopaque_chrome_001 material_90_fixtureopaque_chrome_003 "
                     "material_91_fixtureopaque_chrome_001 scharf_turbo_pipe",
}
FLEX = re.compile(r'\["([^"]+)", (\["[^"\]]+"\]), \[\], (\{"pos":.*?\}\})\](,?)')


def twins(files, said):
    """Materials that are the same in all their colours: {name: the one that stays}. And the plain ones: {name: (colour, roughness, metal)}"""
    mats = {k: m for n, d in files.items() if n.endswith(".materials.json") for k, m in json.loads(d).items()}
    look = lambda m: json.dumps({a: b for a, b in m.items() if a not in ("name", "mapTo", "persistentId")}, sort_keys=True)
    skins, kinds, plain = {}, {}, {}
    for k, m in mats.items():
        skins.setdefault(k.split(".")[0], []).append(k.partition(".")[2] + look(m))
        s = (m.get("Stages") or [{}])[0]
        maps = [v for a, v in s.items() if a.endswith("Map") and "0xff8080ff" not in str(v)]
        if "." not in k and not maps and not m.get("translucent") and k not in said and not {"instanceDiffuse", "emissive", "glow"} & set(s) and not s.get("clearCoatFactor"):
            plain[k] = np.array([*s.get("diffuseColor", [1, 1, 1])[:3], s.get("roughnessFactor", 1) / 4, s.get("metallicFactor", 0) / 4])
    for k in sorted(skins):
        kinds.setdefault(tuple(sorted(skins[k])), []).append(k)
    return {k: same[0] for same in kinds.values() for k in same[1:] if k not in said and same[0] not in said}, {k: v for k, v in plain.items() if len(skins[k]) == 1}


SMALL, NEAR = 150, 0.07                                     # a patch of so few triangles takes the colour of a neighbour this close


def alike(meshes, uid, said, files):
    """One material for those that look the same, unless something switches them."""
    to = {f"{m}_{uid}": f"{k}_{uid}" for k, v in ALIKE.items() for m in v.split() if f"{m}_{uid}" not in said}
    same, plain = twins(files, said)
    for n, (mats, which, rows) in meshes.items():
        names = [to.get(m, m) for m in mats]
        names = [same.get(m, m) for m in names]
        size = {k: sum(int((which == i).sum()) // 3 for i, m in enumerate(names) if m == k) for k in names}
        for k in sorted((k for k in size if k in plain and size[k] < SMALL), key=size.get):
            near = {o: np.abs(plain[o] - plain[k]).max() for o in size if o != k and o in plain and size[o] >= size[k]}
            if near and min(near.values()) < NEAR:
                o = min(near, key=near.get)
                names = [o if m == k else m for m in names]
                size[o] += size.pop(k)
        if names != mats:
            kinds = list(dict.fromkeys(names))
            meshes[n] = kinds, np.array([kinds.index(m) for m in names])[which], rows


def joined(files, meshes, empty):
    """Meshes that hang on the same nodes in the same part become one, if nothing calls them by name."""
    said, count = {}, 0
    for n, data in files.items():
        if n.endswith((".jbeam", ".lua")):
            for k in shelf.NAME.findall(data.decode("utf8", "replace")):
                said[k] = said.get(k, 0) + 1
    for n in [n for n in files if n.endswith(".jbeam")]:
        text = files[n].decode()
        for s in list(re.finditer(r'"flexbodies"\s*:\s*\[(.*?)\n\s*\](?=\s*[,}])', text, re.S))[::-1]:
            first, body, at, free = {}, "", 0, True
            for m in re.finditer(r'\{"deformGroup":"([^"]*)"[^}]*\},?|' + FLEX.pattern, s[1]):
                body += s[1][at:m.start()]
                at = m.end()
                if m[2] is None:
                    free = not m[1]
                    body += m[0]
                    continue
                mesh, key = m[2], (m[3], m[4])
                if mesh in empty:
                    continue
                if free and said.get(mesh) == 1 and mesh in meshes:
                    if key in first:
                        (m0, w0, r0, i0), (m1, w1, r1, i1) = meshes[first[key]], meshes.pop(mesh)
                        mats = list(dict.fromkeys(m0 + m1))
                        meshes[first[key]] = mats, np.concatenate([np.array([mats.index(x) for x in ms])[w] for ms, w in ((m0, w0), (m1, w1))]), np.concatenate([r0, r1]), np.concatenate([i0, i1 + len(r0)])
                        count += 1
                        continue
                    first[key] = mesh
                body += m[0]
            text = text[:s.start(1)] + body + s[1][at:] + text[s.end(1):]
        files[n] = text.encode()
    return count


def placed(text, meshes):
    """Some of the export's meshes are stretched by their node: the points take that over."""
    for m in re.finditer(r'<node name="([^"]+)".*?<matrix[^>]*>([^<]*)</matrix>', text, re.S):
        a = np.array(m[2].split(), float).reshape(4, 4)
        if m[1] in meshes and not np.allclose(a, np.eye(4)):
            mats, which, rows = meshes[m[1]]
            rows = rows.astype(float)
            rows[:, :3] = rows[:, :3] @ a[:3, :3].T + a[:3, 3]
            n = rows[:, 3:6] @ np.linalg.inv(a[:3, :3])
            rows[:, 3:6] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            meshes[m[1]] = mats, which, rows.astype(np.float32)


def scene(names, geometries, worn):
    """A whole mesh file."""
    used = sorted({m for n in names for m in worn[n]})
    nodes = []
    for n in names:
        binds = "".join(f'<instance_material symbol="{m}" target="#{m}"/>' for m in worn[n])
        nodes.append(f'<node name="{n}" id="{n}" sid="{n}"><matrix sid="matrix">1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix><instance_geometry url="#{n}-lib">'
                     f'<bind_material><technique_common>{binds}</technique_common></bind_material></instance_geometry></node>')
    return "\n".join(['<?xml version="1.0" encoding="UTF-8"?>', '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">',
                      '<asset><unit meter="0.010000" name="centimeter"></unit><up_axis>Z_UP</up_axis></asset>', "<library_materials>",
                      *(f'<material id="{m}" name="{m}"><instance_effect url="#{m}-fx"/></material>' for m in used), "</library_materials>", "<library_effects>",
                      *(f'<effect id="{m}-fx" name="{m}"><profile_COMMON><technique sid="standard"></technique></profile_COMMON></effect>' for m in used),
                      "</library_effects>", "<library_geometries>", *(geometries[n] for n in names), "</library_geometries>",
                      '<library_visual_scenes><visual_scene id="scene" name="scene">', *nodes, "</visual_scene></library_visual_scenes>",
                      '<scene><instance_visual_scene url="#scene"/></scene>', "</COLLADA>"]) + "\n"


def apply(files, uid):
    """files: {path: bytes}, changed in place. Returns what it did, in words."""
    gone, empty = shelf.parts(files, uid)
    home, meshes, empty = {}, {}, set()
    for path in [n for n in files if n.endswith(".dae")]:
        text = files[path].decode()
        some = read(text)
        placed(text, some)
        empty |= {g[1] for g in GEOMETRY.finditer(text)} - set(some)
        home |= dict.fromkeys(some, path)
        meshes |= some
    before, worn_before = sum(len(m[2]) for m in meshes.values()) // 3, {m for mats, *_ in meshes.values() for m in mats}
    said = shelf.quoted(files)
    unused = [n for n in meshes if n not in said]
    for n in unused:
        del meshes[n]
    alike(meshes, uid, said, files)
    jobs = sorted(((n, *m, *rule(n.removeprefix(f"{uid}_"))) for n, m in meshes.items()), key=lambda j: -len(j[2]))
    with multiprocessing.get_context("fork").Pool(3) as pool:
        meshes = {n: rest for n, *rest in pool.imap_unordered(thin, jobs, 4)}
        one = joined(files, meshes, empty)
        after = sum(len(m[3]) for m in meshes.values()) // 3
        made = dict(pool.imap_unordered(drawn, [(n, *m) for n, m in meshes.items()], 4))
    worn = {n: re.findall(r'<triangles count="\d+" material="([^"]+)"', geo) for n, geo in made.items()}
    for path in set(home.values()):
        files[path] = scene([n for n in meshes if home[n] == path], made, worn).encode()
    mats, maps = shelf.leftovers(files, {m for v in worn.values() for m in v}, worn_before)
    return (f"lean: {len(gone)} shelved parts and slots {sorted(empty)} gone, {len(unused)} meshes without use, {one} joined to others, "
            f"{before} -> {after} triangles in all parts, {mats} materials and {maps} textures less")
