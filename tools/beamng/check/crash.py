"""Drives the car's nodes and beams into a wall without the game, and writes down where every node ends up.

    python3 crash.py mod.zip out.pickle "key|test|km/h"        view.py draws the result with bent=out.pickle

Tests: front, corner (the left third of the nose), pole, rear, side, shake (a rough road), still. There are no wheels' tyres, no engine and no
contact between the parts. It shows how metal folds, what tears off and what shakes, not how far a real crash goes.
"""
import ctypes
import math
import pickle
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from car import Car, Mod, worth


class Beam(ctypes.Structure):
    _fields_ = [(n, ctypes.c_int) for n in ("a", "b", "type", "group", "loose")] + [(n, ctypes.c_double) for n in ("l0", "k", "c", "yield_", "tear", "lo", "hi", "kl", "cl", "pre")]


def engine():
    here, lib = Path(__file__).with_name("crash.c"), Path(tempfile.gettempdir()) / "scharf_crash.so"
    if not lib.exists() or lib.stat().st_mtime < here.stat().st_mtime:
        subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-shared", "-fPIC", str(here), "-o", str(lib), "-lm"], check=True)
    return ctypes.CDLL(str(lib))


INF = 1e9
WALLS = {"front": (0, 1, 0), "corner": (0, 1, 0), "pole": (0, 1, 0), "rear": (0, -1, 0), "side": (-1, 0, 0)}


class World:
    def __init__(self, car):
        self.car = car
        self.names = list(car.nodes)
        self.at = {n: i for i, n in enumerate(self.names)}
        self.x = np.array([car.nodes[n] for n in self.names], float)
        self.v = np.zeros_like(self.x)
        self.w = np.array([max(1e-3, worth(car.weight[n], car.known, 25)) for n in self.names], float)
        for n in self.names:                                # the wheels are not built here; their weight is
            if n[:3] in ("fw1", "rw1"):
                self.w[self.at[n]] += 9
        self.hits = np.array([bool(car.collides[n]) for n in self.names], np.uint8)
        rows, groups, self.rows = [], {}, []
        for part, r, o in car.table("beams"):
            a, b = self.at.get(r.get("id1")), self.at.get(r.get("id2"))
            if a is None or b is None:
                continue
            get = lambda k, d: worth(o.get(k), car.known, d)
            kind = {"|SUPPORT": 1, "|BOUNDED": 2}.get(o.get("beamType"), 0)
            g = o.get("breakGroup") or ""
            g = g[0] if isinstance(g, list) else g
            rows.append((a, b, kind, groups.setdefault(g, len(groups)) if g else -1, int(get("breakGroupType", 0)), math.dist(self.x[a], self.x[b]),
                         get("beamSpring", 4.3e6), get("beamDamp", 580), get("beamDeform", 220000), get("beamStrength", 1e30),
                         get("beamShortBound", 1), get("beamLongBound", 1), get("beamLimitSpring", 1), get("beamLimitDamp", 1), get("beamPrecompression", 1)))
            self.rows.append((r, o))
        for part, r, o in car.table("hydros"):
            a, b = self.at[r["id1"]], self.at[r["id2"]]
            rows.append((a, b, 0, groups.setdefault(o.get("breakGroup"), len(groups)) if o.get("breakGroup") else -1, 0, math.dist(self.x[a], self.x[b]), worth(o.get("beamSpring"), {}, 4.3e6),
                         worth(o.get("beamDamp"), {}, 580), worth(o.get("beamDeform"), {}, 220000), worth(o.get("beamStrength"), {}, 1e30), 1, 1, 1, 1, 1))
            self.rows.append((r, o))
        self.beams = (Beam * len(rows))(*[Beam(*r) for r in rows])
        self.groups = {i: g for g, i in groups.items()}
        self.gone = np.zeros(len(rows), np.uint8)
        lines = {k: v for n, _ in car.used for k, v in (car.all[n].get("rails") or {}).items() if isinstance(v, dict)}
        self.rails = np.array([[self.at[r["id"]], *(self.at[n] for n in lines[r["railName"]]["links:"]), 2e6]
                               for _, r, _ in car.table("slidenodes") if r["id"] in self.at and len(lines.get(r["railName"], {}).get("links:", ())) == 2] or [[0] * 4], float)
        self.lib = engine()

    def run(self, steps, gravity=0.0, walls=()):
        wall = np.array(walls or [[0] * 8], float)
        work = np.zeros(3 * len(self.names) + 8)
        p = lambda a, t=ctypes.c_double: a.ctypes.data_as(ctypes.POINTER(t))
        return self.lib.run(len(self.names), p(self.x), p(self.v), p(self.w), p(self.hits, ctypes.c_ubyte), len(self.beams), self.beams, p(self.gone, ctypes.c_ubyte),
                            steps, ctypes.c_double(gravity), len(walls), p(wall), len(self.rails) if self.rails.any() else 0, p(self.rails), p(work))

    def broken(self):
        return sorted({self.groups.get(self.beams[i].group, "") or "single beams" for i in np.nonzero(self.gone)[0]})


class Panels:
    """Runs scharfPanels.lua on the simulated car: what the script asks of the hydros and beams is done to them."""

    def __init__(self, world):
        import lupa
        self.w = w = world
        self.lua = lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        t = lua.table_from
        nodes = t([t({"name": n, "cid": i, "pos": t(dict(zip("xyz", map(float, p))))}) for i, (n, p) in enumerate(w.car.nodes.items())])
        beams = t([t({"cid": i, "id1": b.a, "id2": b.b, "breakGroup": w.groups.get(b.group, ""), "beamSpring": b.k, "beamDamp": b.c}) for i, b in enumerate(w.beams)])

        def grip(_, cid, k, c, *more):
            w.beams[cid].k, w.beams[cid].c = k, c
        g = lua.globals()
        g.obj = t({"getNodePosition": lambda _, i: t(dict(zip("xyz", map(float, w.x[i])))), "setBeamSpringDamp": grip})
        g.v = t({"data": t({"nodes": nodes, "beams": beams})})
        g.electrics = t({"values": t({})})
        self.at = g.electrics["values"]
        self.M = lua.execute(next(w.car.mod.zip.read(n).decode() for n in w.car.mod.names if n.endswith("scharfPanels.lua")))
        self.M.init()
        self.rest = [b.l0 for b in w.beams]
        self.hydros = [(i, o) for i, (r, o) in enumerate(w.rows) if o.get("inputSource")]
        self.now = {}

    def run(self, seconds, gravity=9.81, walls=(), watch=None):
        for _ in range(round(seconds * 60)):
            self.M.updateGFX(1 / 60)
            for i, o in self.hydros:
                want, now = self.at[o["inputSource"]] or 0, self.now.get(i, 0)
                now += max(-o["inRate"] / 60, min(o["outRate"] / 60, want - now))
                old = 1 + (self.now.get(i, 0) * (o["outLimit"] - 1) if self.now.get(i, 0) >= 0 else self.now[i] * (1 - o["inLimit"]))
                new = 1 + (now * (o["outLimit"] - 1) if now >= 0 else now * (1 - o["inLimit"]))
                self.w.beams[i].l0 *= new / old
                self.now[i] = now
            self.w.run(33, gravity, walls)
            if watch:
                watch()


def swing(w, name):
    """How far a panel stands open, in degrees, against the nodes of the cabin."""
    at, rest = lambda n: w.x[w.at[n]], lambda n: np.array(w.car.nodes[n])
    g = f"scharf_{name}"
    far = {"boot": "h", "bonnet": "h"}.get(name, "h")
    cabin = [n for n in w.names if n[0] == "a" and n[1:].isdigit() and -0.9 < rest(n)[1] < 1.2]
    a, b = np.array([rest(n) for n in cabin]), np.array([at(n) for n in cabin])
    u, _, vt = np.linalg.svd((a - a.mean(0)).T @ (b - b.mean(0)))
    r = u @ np.diag([1, 1, np.linalg.det(u @ vt)]) @ vt
    here = lambda n: (at(n) - b.mean(0)) @ r.T + a.mean(0)
    o, axis = rest(f"{g}_x"), rest(f"{g}_y") - rest(f"{g}_x")
    axis /= np.linalg.norm(axis)
    flat = lambda p: (p - o) - axis * ((p - o) @ axis)
    p, q = flat(rest(f"{g}_{far}")), flat(here(f"{g}_{far}"))
    return math.degrees(math.atan2(np.cross(p, q) @ axis, p @ q)), float(np.linalg.norm(here(f"{g}_x") - rest(f"{g}_x")))


def doors(car):
    """Opens every panel, lets it hang, pushes it, shuts it, and says what is left afterwards."""
    for name in ("door_fl", "door_rr", "bonnet", "boot"):
        w = World(car)
        hold = [i for i, n in enumerate(w.names) if n[:3] in ("fs1", "fx1", "fx2", "rs1", "rx1", "rx2")]
        w.w[hold] = 1e9
        p = Panels(w)
        p.run(0.5)
        before = swing(w, name)[0]
        p.M.toggle(name)
        p.run(3)
        is_open = swing(w, name)[0]
        mine = [w.at[n] for n in car.group[f"scharf_{name}"]]
        w.v[mine] += (-1.2 if name[-1] == "l" else 1.2, 0, 0) if name.startswith("door") else (0, 0, -1.2)
        seen = []
        p.run(1, watch=lambda: seen.append(swing(w, name)[0]))
        p.M.toggle(name)
        p.run(3)
        if name.startswith("door") and p.at[f"scharf_open_{name}"] != 0:
            p.run(3)
        after = swing(w, name)[0]
        bent = sum(abs(w.beams[i].l0 / p.rest[i] - 1) > 0.004 for i, (r, o) in enumerate(w.rows) if f"scharf_{name}_" in str(r.get("id1")) and not o.get("inputSource"))
        print(f"{name}: shut {before:+.2f}, open {is_open:+.1f}, after a push {min(seen, key=abs):+.1f} to {max(seen, key=abs):+.1f}, shut again {after:+.2f} degrees; {bent} beams bent; broken: {', '.join(w.broken()) or 'nothing'}")


def rip(car, speed):
    """Drives the car with a wide open door past a post."""
    w = World(car)
    p = Panels(w)
    p.M.toggle("door_fl")
    p.run(2, 0)
    w.v[:] += (0, -speed / 3.6, 0)
    door = w.x[w.at["scharf_door_fl_h"]]
    p.run(0.6, 0, [[0, 1, 0, float(w.x[[w.at[n] for n in car.group["scharf_door_fl"]], 1].min()) - 0.1, 1.12, 1.6, -9, 9]])
    return w


def crash(car, test, speed):
    if test == "rip":
        return rip(car, speed)
    w = World(car)
    if test in WALLS:
        n = np.array(WALLS[test], float)
        w.v[:] = -n * speed / 3.6
        solid = w.hits.astype(bool)
        near = (w.x[solid] @ n).min() - 0.02
        box = {"corner": (0.25, 9), "pole": (-0.16, 0.16)}.get(test, (-9, 9)) if test != "side" else (-9, 9)
        for _ in range(4 if test != "side" else 3):
            w.run(200, 0, [[*n, near, *box, -9, 9]])
    elif test == "shake":                                   # the body is thrown up and down by its frame, as on a rough road
        import random
        random.seed(1)
        frame = [i for i, k in enumerate(w.names) if k[:2] in ("fs", "fx", "rs", "rx")]
        for i in range(240):
            kick = np.array([random.gauss(0, .25), random.gauss(0, .15), random.gauss(0, .55)]) * speed / 50
            w.v[frame] += kick
            w.run(20, 0)
    elif test == "stand":                                   # held at the suspension, under its own weight for two seconds
        for i, n in enumerate(w.names):
            if n[:3] in ("fs1", "fx1", "fx2", "rs1", "rx1", "rx2"):
                w.w[i] = 1e9
        w.run(4000, 9.81)
        fast = np.linalg.norm(w.v, axis=1)
        print("   still moving (mm/s):", ", ".join(f"{w.names[i]} {1000 * fast[i]:.1f}" for i in np.argsort(-fast)[:8]))
    else:
        w.run(1000, 0)
    return w


def main():
    mod = Mod(sys.argv[1])
    parts = mod.parts()
    out = {}
    for job in sys.argv[3:]:
        key, test, speed = (job.split("|") + ["30"])[:3]
        car = Car(mod, key, parts)
        if test == "doors":
            doors(car)
            continue
        w = crash(car, test, float(speed))
        rest = np.array([car.nodes[n] for n in w.names])
        # How far each node has moved against the cabin.
        cabin = [i for i, n in enumerate(w.names) if n[0] == "a" and n[1:].isdigit() and -0.9 < rest[i][1] < 1.2]
        a, b = rest[cabin], w.x[cabin]
        u, _, vt = np.linalg.svd((a - a.mean(0)).T @ (b - b.mean(0)))
        turn = (u @ np.diag([1, 1, np.linalg.det(u @ vt)]) @ vt)
        x = (w.x - b.mean(0)) @ turn.T + a.mean(0)
        moved = np.linalg.norm(x - rest, axis=1)
        bad = ~np.isfinite(moved) | (moved > 5)
        by = {}
        for n, d in zip(w.names, moved):
            k = n.rsplit("_", 1)[0] if n.startswith("scharf") else n.rstrip("0123456789lr")
            by[k] = max(by.get(k, 0), d)
        lost = ~np.isfinite(moved)
        print(job, f"GONE TO PIECES: {lost.sum()} nodes;" if lost.any() else f"left behind: {bad.sum()} nodes;" if bad.any() else "", "broken:", ", ".join(b.replace("scharf_", "").replace("200b_EFixtureType::", "") for b in w.broken()) or "nothing")
        print("   moved most (cm):", ", ".join(f"{k} {100 * d:.1f}" for k, d in sorted(by.items(), key=lambda i: -i[1])[:14]))
        out[job] = {"at": dict(zip(w.names, map(tuple, x))), "gone": [(r.get("id1"), r.get("id2")) for (r, _), g in zip(w.rows, w.gone) if g]}
    if out:
        pickle.dump(next(iter(out.values())) if len(out) == 1 else out, open(sys.argv[2], "wb"))


if __name__ == "__main__":
    main()
