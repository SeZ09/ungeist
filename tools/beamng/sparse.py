"""Takes the links out of the car's nets that do the least, and gives their strength to those that stay.

A net of nodes and springs has a stiffness in every direction. How much of it one spring carries on its own (its leverage) says what
breaks down without it: 1 means nothing else holds there, close to 0 means its neighbours do the work already. Only nets whose links
carry their own spring values are touched (the ones made here), never the export's frame."""
import re

import numpy as np

ROW = re.compile(r'^\s*\["([^"]+)", "([^"]+)", \{(.*"beamSpring":.*)\}\],?$')
VALUE = re.compile(r'"(beamSpring|beamDamp|beamDeform)":\s*([\d.]+)')
SHARE = 0.48                                                # of the links that stay
BUMP = 0.5                                                  # of those in a bumper, which has nothing behind it over long stretches
HOLD = 0.5                                                  # of its stiffness in the weakest direction a node keeps, so that none pops through the sheet
LEAST = 7                                                   # links a node keeps
MOST = 2.3                                                  # times the strength a link may take over


def net_of(name):
    """Which net a node belongs to."""
    m = re.match(r"scharf_(bonnet|boot|door_..|trim_bumper_.|nose_\w+?|skin|core)_", name)
    if not m:
        return None
    return "skin" if m[1] in ("skin", "core") else m[1]


def leverage(ends, way, k, n):
    """Share of each spring in the stiffness between its ends."""
    a, b = ends.T
    stiff = np.zeros((3 * n, 3 * n))
    for i in range(3):
        for j in range(3):
            v = k * way[:, i] * way[:, j]
            for p, q, s in ((a, a, 1), (b, b, 1), (a, b, -1), (b, a, -1)):
                np.add.at(stiff, (3 * p + i, 3 * q + j), s * v)
    stiff += np.eye(3 * n) * k.mean() * 1e-4                # a net on its own floats: hold it very softly
    inv = np.linalg.inv(stiff)
    d = np.zeros((len(k), 3 * n))
    for i in range(3):
        d[np.arange(len(k)), 3 * a + i] = way[:, i]
        d[np.arange(len(k)), 3 * b + i] = -way[:, i]
    return k * np.einsum("ij,ij->i", d @ inv, d)


def choose(ends, way, k, n, share, fixed):
    """Which links stay. fixed: links that always do."""
    left, goal = np.ones(len(k), bool), int(round(share * len(k)))
    own = k[:, None, None] * way[:, :, None] * way[:, None, :]
    local = np.zeros((n, 3, 3))
    for c in (0, 1):
        np.add.at(local, ends[:, c], own)
    weakest = lambda m: np.linalg.eigvalsh(m)[..., 0]
    floor = HOLD * weakest(local)
    while left.sum() > goal:
        idx = np.flatnonzero(left)
        load = leverage(ends[idx], way[idx], k[idx], n)
        count = np.bincount(ends[idx].ravel(), minlength=n)
        out = 0
        for i in np.argsort(load):
            e = idx[i]
            a, b = ends[e]
            if fixed[e] or load[i] > 0.75 or min(count[a], count[b]) <= LEAST:
                continue
            if (weakest(local[[a, b]] - own[e]) < floor[[a, b]]).any():
                continue
            local[[a, b]] -= own[e]
            left[e] = False
            count[[a, b]] -= 1
            out += 1
            if out >= max(4, len(idx) // 12) or left.sum() <= goal:
                break
        if not out:
            break
    return left


def apply(text, share=SHARE):
    """Returns the jbeam text with thinner nets, and what was done."""
    pos = {m[1]: tuple(map(float, m.group(2, 3, 4))) for m in re.finditer(r'^\s*\["([^"]+)", (-?[\d.e-]+), (-?[\d.e-]+), (-?[\d.e-]+)', text, re.M)}
    rows, nets, state = text.split("\n"), {}, {}
    for i, r in enumerate(rows):
        m = ROW.match(r)
        if not m:
            for k, v in re.findall(r'"(breakGroup|beamType)":"([^"]*)"', r) if r.lstrip().startswith("{") else ():
                state[k] = v
            continue
        a, b = m[1], m[2]
        of = {net_of(a), net_of(b)}
        if state.get("beamType", "|NORMAL") != "|NORMAL" or state.get("breakGroup") or len(of) != 1 and of != {"skin", None} or None in of and "skin" not in of or a not in pos or b not in pos:
            continue
        nets.setdefault(next(o for o in of if o), []).append((i, a, b, {k: float(v) for k, v in VALUE.findall(m[3])}))
    gone, before = set(), 0
    for name, links in nets.items():
        if len(links) < 60:
            continue
        before += len(links)
        at = {n: i for i, n in enumerate(dict.fromkeys(n for _, a, b, _ in links for n in (a, b)))}
        ends = np.array([(at[a], at[b]) for _, a, b, _ in links])
        p = np.array([pos[n] for n in at])
        way = p[ends[:, 0]] - p[ends[:, 1]]
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        k = np.array([v["beamSpring"] for *_, v in links])
        # Hinges and latches keep all of theirs.
        fixed = np.array([bool(re.search(r"(door_..|bonnet|boot)_[xy]$", a + " " + b) or re.search(r"(door_..|bonnet|boot)_[xy] ", a + " ")) for _, a, b, _ in links])
        left = choose(ends, way, k, len(at), BUMP if "bumper" in name else share, fixed)
        was, now = (np.bincount(ends[s].ravel(), np.repeat(k[s], 2), len(at)) for s in (slice(None), left))
        more = was / np.maximum(now, 1)
        for s, (i, a, b, v) in enumerate(links):
            if not left[s]:
                gone.add(i)
                continue
            f = min(MOST, np.sqrt(more[at[a]] * more[at[b]]))
            rows[i] = VALUE.sub(lambda m: f'"{m[1]}":{float(m[2]) * f:.0f}', rows[i])
    return "\n".join(r for i, r in enumerate(rows) if i not in gone), f"sparse: {before} links in {len(nets)} nets, {before - len(gone)} stay"
