"""Takes the parts of the shelved cars out of the mod, and everything only they needed. The code that makes them stays."""
import json
import re

# Parts that only shelved cars wear (without the export's number at the end).
PARTS = re.compile(r"^(scharf_touring|scharf_kit_touring.*|scharf_look_touring.*|scharf_badge_(230tb|270tb|273tb|233b|233tb)|Camso_Engine(Management)?_233"
                   r"|Camso_wheels_(front|rear)_winter|scharf_dirt_aged|scharf_equipment_(pedals|taximeter)|scharf_livery_(police|school|taxi)|scharf_sign_.*"
                   r"|scharf_roof_popup|scharf_rack_skis|scharf_front_test|skin_plate_(aged|police|taxi))$")
NAME = re.compile(r'"([^"\n]*)"')


def spans(text):
    """Where every part of a jbeam file begins and ends: {name: (start, end)}"""
    out, depth, i, name, start = {}, 0, 0, None, 0
    for m in re.finditer(r'"(?:[^"\\\n]|\\.)*"|//[^\n]*|/\*.*?\*/|[{}\[\]]', text, re.S):
        t = m[0]
        if t[0] == '"':
            if depth == 1 and name is None:
                name, start = t[1:-1], m.start()
        elif t in "{[":
            depth += 1
        elif t in "}]":
            depth -= 1
            if depth == 1 and name is not None:
                out[name], name = (start, m.end()), None
    return out


def slot_of(text):
    m = re.search(r'"slotType"\s*:\s*"([^"]+)"', text)
    return m and m[1]


def parts(files, uid):
    """Removes the parts, and slots nothing fits into any more. Returns the names of the parts."""
    gone, slots, lost = [], set(), set()
    for n in [n for n in files if n.endswith(".jbeam")]:
        text = files[n].decode()
        found = spans(text)
        out = [k for k in found if PARTS.match(re.sub(rf"_{uid}$", "", k))]
        slots |= {slot_of(text[a:b]) for k, (a, b) in found.items() if k not in out}
        lost |= {slot_of(text[a:b]) for k, (a, b) in found.items() if k in out}
        if not out:
            continue
        gone += out
        if len(out) == len(found):
            del files[n]
            continue
        for k in sorted(out, key=lambda k: -found[k][0]):
            a, b = found[k]
            tail = re.match(r"\s*,", text[b:])
            text = text[:a] + text[b + (tail.end() if tail else 0):]
        files[n] = text.encode()
    empty = lost - slots
    for n in [n for n in files if n.endswith(".jbeam")]:
        text = files[n].decode()
        new = re.sub(r'^[ \t]*\["(' + "|".join(map(re.escape, sorted(empty))) + r')", "[^"]*"[^\n]*\],?[ \t]*\n', "", text, flags=re.M) if empty else text
        if new != text:
            files[n] = new.encode()
    if len(gone) < 20:
        raise SystemExit(f"patch failed: only {len(gone)} shelved parts found")
    return gone, empty


def quoted(files, kinds=(".jbeam", ".lua", ".pc")):
    """Every name in quotation marks in the files that say what the car is made of."""
    out = set()
    for n, data in files.items():
        if n.endswith(kinds):
            out.update(NAME.findall(data.decode("utf8", "replace")))
    return out


def leftovers(files, worn, before):
    """Materials and textures that nothing uses any more. worn: materials on the remaining meshes, before: on all meshes of the build."""
    said, count = quoted(files), [0, 0]
    for n in [n for n in files if n.endswith(".materials.json")]:
        mats = json.loads(files[n])
        keep = {}
        for k, m in mats.items():
            base = k.split(".")[0]
            if base in before and base not in worn and base not in said and k not in said:
                count[0] += 1
            else:
                keep[k] = m
        files[n] = (json.dumps(keep, indent=1) + "\n").encode()
    texts = b"\n".join(d for n, d in files.items() if n.endswith((".json", ".jbeam", ".lua", ".cs", ".pc", ".html", ".js"))).lower()
    for n in [n for n in files if n.endswith(".dds")]:
        if n.rsplit("/", 1)[-1].lower().encode() not in texts:
            del files[n]
            count[1] += 1
    return count
