"""Reads a finished mod zip the way the game does: parts, slots, nodes, beams, meshes and materials of one configuration."""
import hashlib
import json
import math
import os
import pickle
import re
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np

TOKEN = re.compile(r'\s+|,|//[^\n]*|/\*.*?\*/|("(?:[^"\\]|\\.)*")|([\[\]{}:])|(-?[\d.]+(?:[eE][-+]?\d+)?)|(true|false|null)', re.S)
WORD = {"true": True, "false": False, "null": None}


def loads(text):
    """JSON as BeamNG takes it: comments, and commas wherever one likes."""
    stack, keys, key = [[]], [None], None
    colon = False
    for m in TOKEN.finditer(text):
        s, mark, number, word = m.groups()
        if mark in ("[", "{"):
            stack.append([] if mark == "[" else {})
            keys.append(key)
            key = None
            continue
        if mark == ":":
            continue
        if mark:
            value = stack.pop()
            key = keys.pop()
        elif s is not None:
            value = json.loads(s, strict=False) if "\\" in s else s[1:-1]
        elif number:
            value = float(number) if "." in number or "e" in number.lower() else int(number)
        elif word:
            value = WORD[word]
        else:
            continue
        top = stack[-1]
        if isinstance(top, dict):
            if key is None:
                key = value
            else:
                top[key] = value
                key = None
        else:
            top.append(value)
    return stack[0][0]


def rows(section):
    """A jbeam table: every row with its header's names and the options that stand above it."""
    if not section:
        return
    head, options = [h.rstrip(":") for h in section[0]], {}
    for r in section[1:]:
        if isinstance(r, dict):
            options = {**options, **r}
        elif isinstance(r, list):
            more = {}
            for v in r[len(head):]:
                more |= v if isinstance(v, dict) else {}
            if len(r) == len(head) and isinstance(r[-1], dict) and head[-1] not in ("nodeOffset", "pos"):
                more |= r[-1]
            yield dict(zip(head, r)), {**options, **more}


def worth(v, known, default=0.0):
    """A number, or a formula like "$=0.13 + ($offset or 0)\" with the variables at their defaults."""
    if isinstance(v, bool) or v is None:
        return default
    if isinstance(v, (int, float)):
        return float(v)
    if v == "FLT_MAX":
        return 1e30
    if not isinstance(v, str) or not v.startswith("$"):
        return default
    text = re.sub(r"(\$\w+)(?:\s+or\s+([\d.-]+))?", lambda m: repr(float(known.get(m[1], m[2] or 0))), v.removeprefix("$=" if v.startswith("$=") else ""))
    return float(eval(text, {"__builtins__": {}})) if re.fullmatch(r"[\d.eE+\-*/() ]+", text) else default


def turn(rot):
    """Rotation matrix of a flexbody's angles."""
    x, y, z = (math.radians(rot.get(k, 0)) for k in "xyz")
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return (np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]))


def read_dae(text):
    """{mesh: [(material, positions in metres, normals, uvs), each (3 n, k); two sets of uvs]}"""
    out = {}
    for g in re.finditer(r'<geometry\s+id\s*=\s*"([^"]+)-lib"(.*?)</geometry>', text, re.S):
        name, body = g[1], g[2]
        arrays = {m[1]: np.fromstring(m[2], dtype=np.float32, sep=" ")
                  for m in re.finditer(r'<float_array\s+id\s*=\s*"([^"]+)-array"[^>]*>([^<]*)<', body)}
        strides = {m[1]: int(m[2]) for m in re.finditer(r'<source\s+id\s*=\s*"([^"]+)".*?stride\s*=\s*"(\d+)"', body, re.S)}
        vertex = re.search(r'<vertices\s+id\s*=\s*"([^"]+)">.*?source\s*=\s*"#([^"]+)"', body, re.S)
        blocks = []
        for t in re.finditer(r'<triangles\s+count\s*=\s*"(\d+)"\s+material\s*=\s*"([^"]+)"\s*>(.*?)<p>([^<]*)</p>', body, re.S):
            if t[1] == "0":
                continue
            inputs = re.findall(r'<input\s+([^>]*?)/?>', t[3])
            inputs = [dict(re.findall(r'(\w+)\s*=\s*"([^"]*)"', i)) for i in inputs]
            step = max(int(i["offset"]) for i in inputs) + 1
            idx = np.fromstring(t[4], dtype=np.int64, sep=" ").reshape(-1, step)
            got = {}
            for i in inputs:
                source = i["source"][1:]
                if i["semantic"] == "VERTEX":
                    source = vertex[2]
                kind = i["semantic"] + (str(sum(k.startswith("TEXCOORD") for k in got)) if i["semantic"] == "TEXCOORD" else "")
                got[kind] = arrays[source].reshape(-1, strides[source])[idx[:, int(i["offset"])]]
            n = len(idx)
            blocks.append((t[2], got["VERTEX"] / 100, got.get("NORMAL", np.zeros((n, 3), np.float32)), np.hstack([got.get(f"TEXCOORD{k}", np.zeros((n, 2), np.float32))[:, :2] for k in (0, 1)])))
        out[name] = blocks
    return out


class Mod:
    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        self.names = self.zip.namelist()
        self.root = next(n.rsplit("/", 1)[0] for n in self.names if n.endswith(".materials.json"))
        self.uid = next(n for n in self.names if n.endswith(".materials.json")).split("/")[-1].split(".")[0]
        store = Path(tempfile.gettempdir()) / "scharf_check"
        store.mkdir(exist_ok=True)
        self.store = store

    def cached(self, name, work):
        info = self.zip.getinfo(name)
        f = self.store / f"{hashlib.md5(f'{name}{info.CRC}{info.file_size}5'.encode()).hexdigest()}.pickle"
        if f.exists():
            return pickle.loads(f.read_bytes())
        out = work(self.zip.read(name))
        part = f.with_suffix(f".{os.getpid()}")
        part.write_bytes(pickle.dumps(out))
        part.replace(f)
        return out

    @property
    def configs(self):
        return sorted(n.split("/")[-1][:-3] for n in self.names if n.endswith(".pc"))

    def parts(self):
        out = {}
        for n in self.names:
            if n.endswith(".jbeam"):
                for k, v in self.cached(n, lambda b: loads(b.decode("utf-8", "replace"))).items():
                    out[k] = v | {"_file": n.split("/")[-1]}
        return out

    def materials(self):
        out = {}
        for n in self.names:
            if n.endswith("materials.json"):
                out |= json.loads(self.zip.read(n))
        return out

    def meshes(self):
        out = {}
        for n in self.names:
            if n.endswith(".dae"):
                out |= self.cached(n, lambda b: read_dae(b.decode()))
        return out

    def config(self, key):
        """`sturm`, `200b_sturm` or nothing for the plain car."""
        name = key if key in self.configs else f"{self.uid}_{key}" if key else self.uid
        return json.loads(self.zip.read(f"{self.root}/{name}.pc"))


class Car:
    """One configuration, put together."""

    def __init__(self, mod, key="", parts=None, override=None):
        self.mod, self.key = mod, key
        self.all = parts or mod.parts()
        self.pc = mod.config(key)
        self.chosen = self.pc["parts"] | (override or {})
        self.used, self.empty, self.unknown = [], [], []
        by_slot = defaultdict(list)
        for n, p in self.all.items():
            if isinstance(p, dict):
                by_slot[p.get("slotType")].append(n)
        self.by_slot = by_slot
        self.offset, self.known = {}, {}
        for n in by_slot["main"]:
            self._add(n, "main")
        for n, _ in self.used:
            for r, _ in rows(self.all[n].get("variables")):
                if isinstance(r.get("default"), (int, float)):
                    self.known[r["name"]] = r["default"]
        self.nodes, self.group = {}, defaultdict(list)
        self.weight, self.collides = {}, {}
        for n, move in self.used:
            for r, o in rows(self.all[n].get("nodes")):
                p = [worth(r[k], self.known) for k in ("posX", "posY", "posZ")]
                out = [sum(worth(q.get(k, 0), self.known) for q in self.offset.get(n, ())) for k in "xyz"]
                p = [p[0] + out[0] * (1 if p[0] > 0 else -1 if p[0] < 0 else 0), p[1] + out[1], p[2] + out[2]]
                self.nodes[r["id"]] = tuple(a + b for a, b in zip(p, move))
                w = o.get("nodeWeight", 1)
                self.weight[r["id"]] = w if isinstance(w, (int, float)) else 1
                self.collides[r["id"]] = o.get("collision", True)
                gs = o.get("group", "")
                for g in gs if isinstance(gs, list) else [gs]:
                    if g:
                        self.group[g].append(r["id"])

    def _add(self, name, slot, move=(0, 0, 0), offset=()):
        part = self.all[name]
        self.used.append((name, move))
        self.offset[name] = offset
        for r, o in rows(part.get("slots")):
            kind, default = r["type"], r.get("default", "")
            pick = self.chosen.get(kind, default)
            if not pick:
                self.empty.append(kind)
                continue
            if pick not in self.all or self.all[pick].get("slotType") != kind:
                self.unknown.append((kind, pick, name))
                continue
            by = o.get("nodeMove") or {}
            by = tuple(by.get(k, 0) if isinstance(by.get(k, 0), (int, float)) else 0 for k in "xyz")
            self._add(pick, kind, tuple(a + b for a, b in zip(move, by)), (o["nodeOffset"],) if o.get("nodeOffset") else offset)

    def table(self, name):
        for n, move in self.used:
            for r, o in rows(self.all[n].get(name)):
                yield n, r, o

    @property
    def skins(self):
        """{slot: skin} of the parts that repaint materials"""
        return {self.all[n]["slotType"]: self.all[n]["skinName"] for n, _ in self.used if self.all[n].get("skinName")}

    def flexbodies(self):
        """(mesh, groups, 3 × 4 matrix, options)"""
        for n, move in self.used:
            for r, o in rows(self.all[n].get("flexbodies")):
                pos = o.get("pos") or {}
                scale = o.get("scale") or {}
                m = np.zeros((3, 4))
                m[:, :3] = turn(o.get("rot") or {}) * np.array([scale.get(k, 1) for k in "xyz"])
                m[:, 3] = [pos.get(k, 0) + d for k, d in zip("xyz", move)]
                g = r["[group]"]
                yield r["mesh"], g if isinstance(g, list) else [g], m, o

    def props(self):
        """(mesh, reference node, matrix at rest, function, row, options)"""
        for n, _ in self.used:
            for r, o in rows(self.all[n].get("props")):
                if r["mesh"] in ("SPOTLIGHT", "POINTLIGHT"):
                    continue
                o0, x, z = (np.array(self.nodes[r[k]]) for k in ("idRef", "idX", "idY"))
                x = x - o0
                z = z - o0
                x /= np.linalg.norm(x)
                z -= x * (z @ x)
                z /= np.linalg.norm(z)
                m = np.zeros((3, 4))
                m[:, 0], m[:, 1], m[:, 2], m[:, 3] = x, np.cross(z, x), z, o0
                yield r["mesh"], r["idRef"], m, r["func"], r, o

    def glow(self):
        out = {}
        for n, _ in self.used:
            out |= self.all[n].get("glowMap") or {}
        return out
