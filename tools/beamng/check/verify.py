"""Does the finished mod hold together? Every configuration, every part, without the game.

    python3 verify.py mod.zip

Slots, meshes, materials, textures, nodes, lamp signals, controllers, and the two limits above which the game's beams shake themselves
apart. Lua files are loaded if lupa is there. Prints what is wrong and ends with an error if anything is.
"""
import re
import sys
from collections import Counter, defaultdict

from car import Car, Mod, rows

GAME = re.compile(r"^(mirror|soundscape_.*|Camso_ElectricMotor_.*|@.*)$")     # comes with the game, or is left over in the export
WHEELS = re.compile(r"^(tire|wheel)_[FR][LR]$")            # made by the game when the wheels are built
STIFF, DAMP = 1.6e7, 4000                                   # spring and damping per kilogram, at the game's 2000 steps a second


def number(v, default=0.0):
    return float(v) if isinstance(v, (int, float)) else default


def beams(car):
    """What pulls on every node. Triangulated beams and engine parts with variables are taken at their default."""
    stiff, damp = defaultdict(float), defaultdict(float)
    for part, r, o in car.table("beams"):
        a, b = r.get("id1"), r.get("id2")
        kind = o.get("beamType", "|NORMAL")
        if kind in ("|SUPPORT", "|LBEAM", "|HYDRO") and kind != "|HYDRO":
            continue
        k, d = number(o.get("beamSpring"), 4.3e6), number(o.get("beamDamp"), 580)
        if kind == "|BOUNDED":
            k, d = max(k, number(o.get("beamLimitSpring"))), max(d, number(o.get("beamLimitDamp")))
        for n in (a, b):
            stiff[n] += k
            damp[n] += d
    return stiff, damp


def main(path):
    mod = Mod(path)
    parts, mats, meshes = mod.parts(), mod.materials(), mod.meshes()
    wrong = Counter()
    files = {n.split("/")[-1].lower() for n in mod.names}
    ours = lambda n: str(mod.uid) in str(n) or "scharf" in str(n)
    for name, m in mats.items():
        for s in m.get("Stages", []):
            for k, v in s.items():
                if k.endswith("Map") and isinstance(v, str) and not GAME.match(v) and v.split("/")[-1].lower() not in files:
                    wrong[f"texture {v} of {name} is not in the mod"] += 1
    empty = {}
    for mesh, blocks in meshes.items():
        for mat, p, n, t in blocks:
            s = (mats.get(mat, {}).get("Stages") or [{}])[0]
            if s.get("opacityMap") and s.get("opacityMapUseUV") and not t[:, 2:].any():
                wrong[f"{mesh}: {mat} takes its mask from a second layout that is empty"] += 1
            empty.setdefault(mat, mesh)
    controllers = {n.split("lua/controller/")[1][:-4] for n in mod.names if "lua/controller/" in n and n.endswith(".lua")}
    worst = {}
    slots = {p.get("slotType") for p in parts.values() if isinstance(p, dict)}
    for key in mod.configs:
        car = Car(mod, key, parts)
        for kind, pick, by in car.unknown:
            if GAME.match(pick):
                continue
            wrong[f"slot {kind} of {by} asks for {pick}, which does not exist"] += 1
        asked = {r["type"] for n, _ in car.used for r, _ in rows(parts[n].get("slots"))}
        for kind, pick in car.pc["parts"].items():
            if pick and kind not in asked and kind != "main" and not GAME.match(kind):
                wrong[f"{key}: slot {kind} is chosen but no part has it"] += 1
        glow = car.glow()
        drawn = set()
        for mesh, groups, _, _ in car.flexbodies():
            if mesh not in meshes:
                if ours(mesh):
                    wrong[f"mesh {mesh} is not in the mod"] += 1
                continue
            drawn |= {b[0] for b in meshes[mesh]}
            if not any(car.group.get(g) or WHEELS.match(g) for g in groups):
                wrong[f"{key}: mesh {mesh} hangs on nothing ({', '.join(groups)})"] += 1
        for mesh, *_ in car.props():
            if mesh in meshes:
                drawn |= {b[0] for b in meshes[mesh]}
            elif ours(mesh):
                wrong[f"mesh {mesh} is not in the mod"] += 1
        for m in drawn:
            if m not in mats and m not in glow and not GAME.match(m):
                wrong[f"material {m} is not in the mod"] += 1
        for name, g in glow.items():
            for k in ("off", "on"):
                if g.get(k) and g[k] not in mats and ours(g[k]):
                    wrong[f"glowing material {g[k]} is not in the mod"] += 1
        for section, ends in (("beams", ("id1", "id2")), ("triangles", ("id1", "id2", "id3"))):
            for part, r, o in car.table(section):
                for e in ends:
                    if r.get(e) not in car.nodes and not str(r.get(e, "")).endswith(("r", "l", "rr", "ll")):
                        wrong[f"{section} of {part}: node {r.get(e)} does not exist"] += 1
        for part, r, o in car.table("controller"):
            f = r.get("fileName", "")
            if f.startswith("scharf") and f not in controllers:
                wrong[f"controller {f} is not in the mod"] += 1
        stiff, damp = beams(car)
        for what, got, limit in (("stiff", stiff, STIFF), ("damped", damp, DAMP)):
            by = {n: v / car.weight[n] for n, v in got.items() if n in car.nodes and "scharf" in n}
            n = max(by, key=by.get)
            worst[what] = max(worst.get(what, (0, "")), (by[n] / limit, n))
            for n, v in by.items():
                if v > limit:
                    wrong[f"node {n} is held too {what}: {v / limit:.2f} of the limit"] += 1
    try:
        import lupa
        lua = lupa.LuaRuntime()
        for n in mod.names:
            if n.endswith(".lua") and "scharf" in n.lower():
                ok = lua.eval("function(s) local f, e = (loadstring or load)(s) return e end")(mod.zip.read(n).decode("utf-8", "replace"))
                if ok:
                    wrong[f"{n}: {ok}"] += 1
    except ImportError:
        print("lupa is not installed: Lua not checked")
    unused = [n for n, p in parts.items() if isinstance(p, dict) and p.get("slotType") != "main" and p.get("slotType") not in
              {r["type"] for q in parts.values() if isinstance(q, dict) for r, _ in rows(q.get("slots"))}]
    for n in unused:
        if "scharf" in n:
            wrong[f"part {n} fits no slot"] += 1
    print(f"{len(mod.configs)} configurations, {len(parts)} parts, {len(meshes)} meshes, {len(mats)} materials;",
          ", ".join(f"most {k}: {v[0]:.2f} of the limit at {v[1]}" for k, v in worst.items()))
    for w, n in wrong.most_common():
        print(f"  {w}" + (f"  ({n} times)" if n > 1 else ""))
    print("nothing wrong" if not wrong else f"{len(wrong)} things wrong")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
