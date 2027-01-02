#!/usr/bin/env python3
"""Patch the Automation export of the 200B for BeamNG.drive.

Usage: python3 patch_200b.py <unpacked mod folder> <output.zip>

The folder is the one holding `art/` and `vehicles/`. It is not modified; the
patched copy goes into the zip. Lamps are found by position, not by name, so
the script can be run again on a fresh export of the same car.
"""
import gc
import json
import os
import re
import sys
import zipfile
from pathlib import Path

import accessories
import bay
import black
import brands
import cabin
import duty
import editions
import cutouts
import extras
import facelift
import lamps
import lean
import levers
import lighting
import music
import plate
import rennsport
import safety
import selector
import skins
import slim
import sound
import sparse
import surfaces
import textures
import suspension
import touring

HALOGEN = (255, 205, 135)          # light on the road
LOUDNESS = 6                                                # dB, in the samples: since 0.40 the game allows no gain above 0
DASH_NODE = "a49"                                           # beside the instruments; the export ticked in the engine bay
HALOGEN_GLOW = [1, 0.6, 0.25]     # lit bulb and lens
TAIL_RED = (255, 45, 30)
AUTO_GEARS = (2.09, 2.48, 1.48, 1.00, 0.73)   # R, 1-4
AUTO_FINAL = 4.55
LAMP_FORWARD = 0.017                # m, just ahead of the lens: behind it the bulb casts shadows, further out the flare hangs in the air
FLARE = 0.028                       # size of the star around a headlamp

LAMP = re.compile(r'^\s*\["(\w+)", "SPOTLIGHT", "(l_[a-z]+_\d+)_0"')


def need(ok, what):
    if not ok:
        sys.exit(f"patch failed: {what}")


def number(line, key):
    return float(re.search(rf'"{key}":([\d.]+)', line).group(1))


def set_number(line, key, value):
    return re.sub(rf'"{key}":[\d.]+', f'"{key}":{value:.6f}', line)


def set_colour(line, rgb):
    r, g, b = rgb
    return re.sub(r'"lightColor":\{[^}]*\}',
                  f'"lightColor":{{"r":{r}, "g":{g}, "b":{b}, "a":255}}', line)


def patch_main(text, log):
    pos = {m[1]: tuple(map(float, m.group(2, 3, 4))) for m in re.finditer(
        r'\["(l_[a-z]+_\d+)_0", (-?[\d.]+), (-?[\d.]+), (-?[\d.]+),', text)}
    need(pos, "no lamp nodes")

    # Merge the bulb and lens beams of each headlamp into the front one.
    lines = text.split("\n")
    front = {}
    for line in lines:
        m = LAMP.match(line)
        if m and m[1] in ("lowbeam", "highbeam"):
            x, y, _ = pos[m[2]]
            if y < -1.5:
                front.setdefault((m[1], x > 0), []).append(
                    (y, m[2], number(line, "lightBrightness")))
    need(len(front) == 4, "expected a low and a high beam on each side")
    keep = {(func, min(lamps)[1]): sum(l[2] for l in lamps)
            for (func, _), lamps in front.items()}

    out, count = [], dict.fromkeys(("headlamp", "tail", "rear", "cabin", "merged"), 0)
    for line in lines:
        m = LAMP.match(line)
        if not m:
            out.append(line)
            continue
        func, lamp = m[1], m[2]
        x, y, _ = pos[lamp]
        kind = lamp.split("_")[1]
        if abs(x) < 0.1 and abs(y) < 1.5:
            count["cabin"] += 1                    # clock glass, hazard switch
            continue
        if func in ("lowbeam", "highbeam"):
            if y < -1.5:
                if (func, lamp) not in keep:
                    count["merged"] += 1
                    continue
                line = set_number(line, "lightBrightness", keep[func, lamp])
                line = set_number(line, "flareScale", FLARE)
                line = set_colour(line, HALOGEN).replace(
                    '"lightRange"', '"lightCastShadows":true, "lightRange"')
                count["headlamp"] += 1
            elif kind == "tl" and func == "lowbeam":
                line = line.replace('["lowbeam"', '["lowhighbeam"', 1)
                line = set_colour(set_number(line, "lightBrightness", 0.35), TAIL_RED)
                line = set_number(line, "lightRange", 4)
                count["tail"] += 1
                out.append(set_number(line.replace('["lowhighbeam"', '["rearfog"', 1), "lightBrightness", 0.9))
            else:
                count["rear"] += 1                 # white beams facing backwards
                continue
        elif func == "brake":
            line = set_colour(line, TAIL_RED)
        out.append(line)
    need(count["tail"] == 2 and count["headlamp"] == 4, f"lamp count {count}")
    text = "\n".join(out)
    log.append(f"lamps: {count}")

    def move(lamp, at):
        nonlocal text
        text, n = re.subn(rf'(\["{lamp}_(\d)", )(-?[\d.]+), (-?[\d.]+), (-?[\d.]+)',
                          lambda m: m[1] + ", ".join(f"{c:.6f}" for c in at(int(m[2]), *map(float, m.group(3, 4, 5)))), text)
        need(n == 3, f"nodes of {lamp}")

    for lamp in sorted({lamp for _, lamp in keep}):
        move(lamp, lambda i, x, y, z: (x, y - LAMP_FORWARD, z))

    text, n = re.subn(r'"lightCastShadows":true,\n', '"lightCastShadows":false,\n', text, count=1)
    need(n == 1, "lamp defaults")

    # The hazard switch uses a brake light lens and an indicator bulb.
    text, a = re.subn(r'("\w*fixtureglass_brakelight_009_\d+":\{"simpleFunction":)\{"brake":0\.49\}',
                      r'\1{"lowhighbeam":0.49,"brake":1}', text)
    text, b = re.subn(r'("\w*fixtureglass_brakelight_011_\d+":\{"simpleFunction":)\{"brake":0\.49\}',
                      r'\1{"hazard":0.49}', text)
    text, c = re.subn(r'("material_84_fixturebulb_light_003_\d+":\{"simpleFunction":)\{"signal_L":0\.49\}',
                      r'\1{"hazard":0.49}', text)
    need((a, b, c) == (1, 1, 1), f"glow maps {(a, b, c)}")
    body = re.search(r'_body0", \["CarBody"\], \[\], (\{"pos".*?\}\})\]', text)
    return text, body[1]


def patch_materials(text, log):
    mats, n = json.loads(text), 0
    for name, mat in mats.items():
        stage = mat.get("Stages", [{}])[0]
        if "emissiveFactor" not in stage:
            continue
        if re.search(r"fixturebulb_light_001|fixtureglass_headlight_002", name):
            stage["emissiveFactor"] = HALOGEN_GLOW
            n += 1
        elif re.search(r"fixtureglass_headlight_006_\d+_on$", name):
            stage["emissiveFactor"] = [0.05, 0.016, 0.003]     # clock glass, a hint of the dash lighting
            n += 1
    need(n == 5, f"lamp materials {n}")
    log.append(f"materials: {n}")
    return json.dumps(mats, indent=1)


def automatic(uid):
    rev, *fwd = AUTO_GEARS
    return {
        f"Camso_Transmission_automatic_{uid}": {
            "information": {"authors": "SeZ09", "name": "200B 4-Speed Automatic Transmission", "value": 1500},
            "slotType": "Camso_Transmission",
            "slots": [["type", "default", "description"],
                      ["Camso_TransferCase", f"Camso_TransferCase_RWD_{uid}", "Drive Type"],
                      *levers.slots(uid, ["scharf_selector"])],
            "powertrain": [["type", "name", "inputName", "inputIndex"],
                           ["torqueConverter", "torqueConverter", "mainEngine", 1],
                           ["automaticGearbox", "gearbox", "torqueConverter", 1]],
            "gearbox": {"uiName": "Gearbox", "gearRatios": [-rev, 0, *fwd], "friction": 4,
                        "parkLockTorque": 3000, "oneWayViscousCoef": 11, "gearboxNode:": ["engine0"]},
            "torqueConverter": {"uiName": "Torque Converter", "converterDiameter": 0.24,
                                "converterStiffness": 10, "couplingAVRatio": 0.9,
                                "stallTorqueRatio": 2.1, "lockupClutchTorque": 350},
            "vehicleController": {"automaticModes": "PRND21", "defaultAutomaticMode": "P",
                                  "calculateOptimalLoadShiftPoints": True,
                                  "transmissionGearChangeDelay": 0.6,
                                  "gearboxDecisionSmoothingUp": 5, "gearboxDecisionSmoothingDown": 2,
                                  "lowShiftDownRPM": 1400, "lowShiftUpRPM": 2400,
                                  "torqueConverterLockupRPM": 2000, "torqueConverterLockupRange": 300,
                                  "torqueConverterLockupMinGear": 4}},
        f"Camso_finaldrive_rear_automatic_{uid}": {
            "information": {"name": f"{AUTO_FINAL} Rear Final Drive (Automatic)", "value": 150},
            "slotType": "Camso_finaldrive_rear",
            "rearDiff": {"gearRatio": AUTO_FINAL}}}


def paint(rgb, metallic, roughness):
    """Metallic paint under clear lacquer; solid colours are one coat of enamel, which never shines as sharply."""
    return {"baseColor": [*rgb, 1], "clearcoat": 1, "clearcoatRoughness": 0.03 if metallic else 0.055,
            "metallic": metallic, "roughness": roughness}


OWN = "ungeist_200b", "200b"         # folder and id of this car; every fresh export uses the same old ones


def own_names(name, data, folder, uid):
    """An export of the same car clashes with this one unless folder, parts, meshes and materials are called something else."""
    def swap(b):
        b = re.sub(rf"(?<![0-9A-Za-z.]){uid}(?=[_.\"/-])".encode(), OWN[1].encode(), b)
        return re.sub(rf"{folder}(?=[_/\"])".encode(), OWN[0].encode(), b)
    text = name.rsplit(".", 1)[-1].lower() in ("jbeam", "json", "pc", "dae", "lua", "cs")
    path = "/".join(OWN[1] if part == uid else part for part in swap(name.encode()).decode().split("/"))
    return path, swap(data) if text else data


# Which number plate a car carries, where it is not the 200B's.
# Not in the car selector until they are good enough. Their parts are left out by shelf.py; to bring a car back, take its name
# out here and its parts out of the list there.
SHELVED = {"handling", "sunroof", "aged", "winter", "school", "taxi", "sport", "police", "taxi86", "police86", "230tb", "270tb", "273tb"}
PLATES = {"230b": "230", "230tb": "230", "270b": "270", "270tb": "270", "203b": "203", "273b": "273", "273tb": "273", "273w": "273", "s30b": "s30", "rally": "rally", "sperber": "sperber", "rauhfeld": "rauhfeld",
          "sturm": "sturm", "taxi": "taxi", "taxi86": "taxi", "police": "police", "police86": "police", "aged": "aged"}


def main(src, dst):
    src, log = Path(src), []
    need((src / "vehicles").is_dir(), "no vehicles/ in that folder")
    car = next(p for p in (src / "vehicles").iterdir() if p.is_dir())
    info = json.loads((car / "info.json").read_text())      # also drops duplicate paints
    uid = info["default_pc"]
    new = {}

    def put(rel, data):
        new[(car / rel).relative_to(src).as_posix()] = data if isinstance(data, bytes) else data.encode()

    def made(rel):
        """A file as it has been changed so far."""
        return new[(car / rel).relative_to(src).as_posix()].decode()

    def dump(obj):
        return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"

    main_file, place = patch_main((car / uid / f"{uid}_main.jbeam").read_text(), log)
    main_file, faded, beams = lighting.fade(main_file, uid)
    need(faded == 16 and beams == main_file.count('"SPOTLIGHT"'), f"fading lamps {faded}, beams {beams}")
    old_materials = (car / f"{uid}.materials.json").read_text()
    materials = json.loads(patch_materials(old_materials, log))
    need(surfaces.clear_glass(materials) > 1, "glass")
    glow = lighting.Glow(uid, materials)
    body, meshes, props, main_file, count, panel_table, trim, (options, extra) = cabin.build(
        uid, (car / uid / f"{uid}_bodymesh.dae").read_text(), main_file, glow)
    discs = {a: glow.add(f"disc_{a}", "m_machinedmetal", {f"scharf_hot_{a}": 1}, [1, 0.13, 0.012], 0.9) for a in "FR"}
    packages, more = black.packages(uid, *trim, glow)
    meshes |= more
    looks = trim[1]
    rims = {a: (car / uid / f"camso_wheels_{a}_{uid}.jbeam").read_text() for a in "FR"}
    exported = (car / uid / f"{uid}_bodymesh.dae").read_text()
    alloys, more = black.caps(uid, exported, rims, looks)
    meshes |= more
    for axle, text in alloys.items():
        put(f"{uid}/camso_wheels_{axle}_{uid}.jbeam", text)
    wheels, more = black.wheels(uid, exported, alloys, glow, looks)
    meshes |= more
    for axle, text in zip("FR", wheels):
        put(f"{uid}/scharf_wheels_black_{axle}_{uid}.jbeam", text)
    steel, more = accessories.steel_wheels(uid, extra, rims)
    meshes |= {n: looks.wrap(t) for n, t in more.items()}
    for axle, text in steel.items():
        put(f"{uid}/scharf_wheels_steel_{axle}_{uid}.jbeam", text)
    for axle, text in zip("FR", wheels):                    # the rally car's wheels are painted white all over
        white = lighting.name(uid, "rally_wheel")
        name = f"{uid}_wheel_white_{axle}"
        meshes[name] = [(white if m in (looks.dark, looks.chrome) else m, t) for m, t in meshes[f"{uid}_wheel_black_{axle}"]]
        put(f"{uid}/scharf_wheels_gravel_{axle}_{uid}.jbeam", extras.tyres(uid, axle, text.replace(f'"{uid}_wheel_black_{axle}"', f'"{name}"'), "gravel"))
        put(f"{uid}/scharf_wheels_winter_{axle}_{uid}.jbeam", extras.tyres(uid, axle, steel[axle], "winter"))
    more_wheels, more = editions.wheels(uid, extra.cars, rims, facelift.WHEELS | rennsport.WHEELS | brands.WHEELS)
    tyres = {}
    for axle in "FR":
        more_wheels["s30", axle], old, fresh = rennsport.wheel_file(uid, axle, more_wheels["s30", axle])
        tyres[old] = fresh
    meshes |= {n: looks.wrap(t) for n, t in more.items()}
    for (key, axle), text in more_wheels.items():
        put(f"{uid}/scharf_wheels_{key}_{axle}_{uid}.jbeam", text)
    # What sits in the nose hangs on the nose.
    files = {"main": main_file, "accessories": options}
    need(skins.hang_fronts(meshes, files, uid) >= 6, "fronts")
    main_file, options = files["main"], files["accessories"]
    # Every corner's lamps on their own.
    rows = lamps.lamp_materials(main_file, glow)
    names, split = lamps.rename(meshes, rows, uid)
    own, table = glow.corners
    lamps.light_up(names | own, rows, glow)
    files = lamps.crack({"main": main_file, "look": packages, "accessories": options}, split, meshes, glow, looks)
    main_file = files["main"]
    put(f"{uid}/scharf_look_{uid}.jbeam", files["look"])
    put(f"{uid}/scharf_accessories_{uid}.jbeam", files["accessories"])
    source = next(p for p in car.glob("eng_*/camso_engine_*.jbeam"))
    engine, n = re.subn(r'"mainGain": 6,', '"mainGain": 0,', source.read_text())
    need(n == 1, "engine loudness")
    code = re.search(r'"Camso_Engine_(\w+)"\s*:\s*\{', engine)[1]
    engine, n = re.subn(rf'^(\s*)(\["Camso_Turbo_{code}", .*)$', r'\1\2\n\1["scharf_sound", "", "Exhaust Sound"],', engine, count=1, flags=re.M)
    need(n == 1, "slot for the sound")
    louder = {p.relative_to(src).as_posix(): sound.louder(p.read_bytes(), LOUDNESS) for p in src.rglob("EXH_*.wav")}
    new.update(louder)
    noises = sound.exported(louder, louder.get)
    for name, data in (sound.files(noises) | sound.files(noises, sound.RACE, sound.FAST, True)).items():
        new[name] = data
    put(source.relative_to(car).as_posix(), black.longer(uid, engine, 6700))
    text, power, torque = black.engine(uid, engine)
    log.append(f"Black Edition: {power[0]:.1f} hp at {power[1]:.0f}, {torque[0]:.0f} Nm at {torque[1]:.0f}")
    put(f"{uid}/scharf_engine_black_{uid}.jbeam", text)
    put("lua/powertrain/camsoEngine.lua", editions.turbine_led((car / "lua/powertrain/camsoEngine.lua").read_text()))
    figures = {}
    for key, spec in (editions.ENGINES | facelift.ENGINES | rennsport.ENGINES).items():
        text, *figures[key] = black.engine(uid, engine, key, spec)
        put(f"{uid}/scharf_engine_{key}_{uid}.jbeam", text)
        (hp, at), (nm, low) = figures[key]
        log.append(f"{spec.title}, {spec.code}: {hp:.1f} hp at {at:.0f}, {nm:.0f} Nm at {low:.0f}")
    kits = editions.turbocharger(uid, code) | sound.part(uid)
    for name, data in textures.files().items():
        put(name, data)
    at = main_file.index("\n", main_file.index('"glowMap"')) + 1
    main_file = (main_file[:at] + "".join(f"\t\t\t{json.dumps(k)}:{json.dumps(v)},\n" for k, v in glow.rows.items())
                 + main_file[at:])
    log.append(f"moving parts: {count}")
    main_file, n = re.subn(r'\["dash"(, "[^\n]*)\{"cockpitCamera":true\}', r'["driver"\1{"cockpitCamera":true, "isInside":true}', main_file)
    need(n == 1, "driver camera")
    main_file, n = re.subn(r'(\["cefaero"\])', r'\1,\n\t        ["scharfCabin"],\n\t        ["scharfPanels"],\n\t        ["scharfSafety"]', main_file)
    need(n == 1, "controller list")
    main_file, n = re.subn(r'(\{"node:":)"a54"(\},\s*\["indicatorStart")', rf'\1"{DASH_NODE}"\2', main_file)
    need(n == 1 and f'["{DASH_NODE}", ' in main_file, "indicator sound")
    put(f"{uid}/{uid}_main.jbeam", main_file)
    estate, gate, more = touring.variant(uid, main_file, looks.estate, looks, looks.tools)
    meshes |= {n: looks.wrap(t) for n, t in more.items()}
    put(f"{uid}/scharf_touring_{uid}.jbeam", estate)
    meshes[f"{uid}_look_CarBody_touring"] = touring.old_strip(meshes[f"{uid}_look_CarBody"]) + meshes.pop(f"{uid}_look_quarter")
    put(f"{uid}/scharf_touring_look_{uid}.jbeam", touring.look(uid, files["look"]))
    panel_table += "local TAILGATE = {\n" + gate + "\n}\n"
    put(f"{uid}/{uid}_bodymesh.dae", rennsport.low_tyre(extras.hot_discs(uid, body, discs), tyres))
    # Arms, springs and roll bars as parts of their own.
    for axle in "FR":
        shapes = suspension.read(body, axle, uid)
        rows, nodes, more = suspension.parts(uid, axle, shapes, *((car / uid / f"camso_{what}_{axle}_{uid}.jbeam").read_text() for what in ("suspensionmesh", "suspension")))
        meshes |= more
        put(f"{uid}/camso_suspensionmesh_{axle}_{uid}.jbeam", rows)
        put(f"{uid}/camso_suspension_{axle}_{uid}.jbeam", nodes)
    engine, dropped = bay.bare((car / uid / f"{uid}_mesh.dae").read_text(), (car / uid / f"camso_engine_structure_{uid}.jbeam").read_text())
    put(f"{uid}/{uid}_mesh.dae", engine)
    pipes, n = re.subn(rf'(\["{uid}_mainexhaustmesh\w*", \[)"CarBody"', rf'\1"{skins.GROUP}"', (car / uid / f"camso_engine_structure_{uid}.jbeam").read_text())
    need(n == 1, "exhaust")
    put(f"{uid}/camso_engine_structure_{uid}.jbeam", pipes)
    log.append(f"engine: {dropped} triangles removed")
    put("lua/controller/scharfCabin.lua", (Path(__file__).parent / "scharfCabin.lua").read_text().replace("--LAMPS--\n", table))
    put("lua/controller/scharfPanels.lua",
        (Path(__file__).parent / "scharfPanels.lua").read_text().replace("--PANELS--\n", panel_table))
    put("lua/controller/scharfDuty.lua", (Path(__file__).parent / "scharfDuty.lua").read_text())
    put("lua/controller/scharfSafety.lua", (Path(__file__).parent / "scharfSafety.lua").read_text().replace("--TAPES--\n", music.lua()))
    put("sounds/twotone.wav", duty.two_tone())
    for name, data in music.files().items():
        put(name, data)
    for name, data in zip(("open", "close"), safety.door_sounds()):
        put(f"sounds/door_{name}.wav", data)
    put("input_actions_scharf.json", dump(cabin.panel_actions() | duty.ACTIONS | {"scharf_wipers": {
        "order": 1, "title": "Windscreen wiper", "desc": "Off, slow, fast",
        "onDown": "controller.getControllerSafe('scharfCabin').cycleWipers()"}, "scharf_computer": {
        "order": 2, "title": "On-board computer", "desc": "Time, temperature, consumption, average speed, range",
        "onDown": "controller.getControllerSafe('scharfCabin').nextMode()"}}))
    put("scharf.interaction.json", dump(cabin.interactions()))
    put("inputmaps/keyboard_scharf.json", dump({"bindings": [{"control": "k", "action": "scharf_wipers"}]}))

    materials, swapped = surfaces.apply(materials, uid)
    bay.paint(materials, uid)
    log.append(f"surfaces: {swapped}")
    colours, more = accessories.interiors(uid, materials | glow.new)
    plates, other_plates, drawn = plate.skins(uid, materials)
    for name, data in drawn.items():
        put(name, data)
    need(f"{uid}_bonnet" in meshes and f"{uid}_boot" in meshes, "panels for the mask")
    put(f"{uid}_stamp0.dds", cutouts.mend((car / f"{uid}_stamp0.dds").read_bytes(), [t for t in meshes[f"{uid}_bonnet"] if "material_0_m_carpaint" in t[0]]))
    for m in (materials | glow.new).values():
        for stage in m["Stages"][:1]:
            if stage.get("opacityMap", "").endswith("_stamp0.dds"):
                m["alphaRef"] = cutouts.EDGE
    put(f"{uid}.materials.json", json.dumps(materials | glow.new | more | other_plates, indent=1))
    for name, data in zip(("camso_germanypl.dds", "camso_germanyplnormal.dds"), plate.textures()):
        need((car / name).stat().st_size == len(data), f"{name} has another size")
        put(name, data)
    names = {}
    for short in (selector.SUEDE, selector.PLASTIC, selector.BLACK, selector.WHITE, selector.CHROME):
        found = sorted(m for m in materials if re.fullmatch(rf"material_\d+_{short}_{uid}", m))
        need(found, f"material {short}")
        names[short] = found[0]
    names[selector.WHITE] = lighting.name(uid, f"lit_{selector.WHITE}")     # glows with the dashboard
    put(f"{uid}/scharf_cabin_{uid}.dae", selector.write_dae(meshes, names))

    # Clutch pedal and gear stick come with the manual gearboxes, the selector with the automatic.
    put(f"{uid}/scharf_automatic_{uid}.jbeam", dump(automatic(uid)))
    extra = "".join(f"\t\t\t{json.dumps(s)},\n" for s in levers.slots(uid, ["scharf_lever", "scharf_clutch"]))
    for rel, parts in ((f"{uid}/camso_transmission_{uid}.jbeam", 1), ("camso_transmission_sequential.jbeam", 2)):
        text, n = re.subn(r'(\["Camso_TransferCase", "[^"]*", "[^"]*"\],\n)', lambda m: m[1] + extra, (car / rel).read_text())
        need(n == parts, rel)
        put(rel, text)

    put(f"{uid}/camso_suspension_F_{uid}.jbeam", extras.camber(extras.tie_rods(made(f"{uid}/camso_suspension_F_{uid}.jbeam"))))
    for name in [n for n in new if re.search(r"(camso|scharf)_wheels_.*[FR]_\w+\.jbeam$", n)]:
        new[name] = extras.tyre_slot(new[name].decode(), uid).encode()
    put(f"{uid}/scharf_tyres_{uid}.jbeam", dump(extras.compounds(uid, {a: made(f"{uid}/camso_wheels_{a}_{uid}.jbeam") for a in "FR"})))
    options = [extras.springs(uid, axle, made(f"{uid}/camso_suspension_{axle}_{uid}.jbeam"), kind) for kind in extras.KINDS for axle in "FR"]
    options.append(dump(extras.driveline(uid)).strip()[1:-1])
    options.append(dump(black.differential(uid)).strip()[1:-1])
    options.append(dump(rennsport.driveline(uid)).strip()[1:-1])
    options.append(dump(colours | plates).strip()[1:-1])
    options.append(dump(kits).strip()[1:-1])
    options.append(dump({f"scharf_tape_{key}_{uid}": {"information": {"authors": "SeZ09", "name": f"{title} Tape: {', '.join(n for n, _ in songs)}", "value": 15}, "slotType": "scharf_tape", "scharfTape": {"songs": key}}
                         for key, (title, songs) in music.TAPES.items()}).strip()[1:-1])
    put(f"{uid}/scharf_options_{uid}.jbeam", "{\n" + ",\n".join(options) + "\n}\n")

    put(brands.SECOND, brands.second_texture((car / "camso_col_0xffff0000.dds").read_bytes()))
    paints = info["paints"]
    info.update({"Name": "Scharf", "Brand": "Ungeist", "Type": "Car", "Body Style": "Sedan",
                 "Country": "Hetvesia", "Author": "SeZ09, exported from Automation (Camshaft Software LTD)",
                 "Description": "Safe like a Mercedes, fun like a BMW.",
                 "Years": {"min": 1982, "max": 1989}})
    info["paints"] = {"Rauchsilber": dict(paints.pop("Default1"), clearcoatRoughness=0.03),
                      "Tannengrün": paint((0.012, 0.075, 0.035), 0.35, 0.35),
                      "Elfenbein": paint((0.80, 0.73, 0.55), 0.0, 0.4),
                      "Nachtschwarz": paint((0.006, 0.006, 0.008), 0.2, 0.12),
                      "Elfenbein matt": paint((0.55, 0.51, 0.40), 0.0, 0.62), "Polarweiß": paint((0.80, 0.80, 0.78), 0.0, 0.35),
                      "Bordeauxrot": paint((0.115, 0.006, 0.012), 0.35, 0.28), "Signalrot": paint((0.36, 0.0045, 0.004), 0.0, 0.20),
                      "Nachtblau": paint((0.010, 0.022, 0.075), 0.45, 0.25), "Tiefschwarz": paint((0.003, 0.003, 0.0035), 0.0, 0.06), "Champagner": paint((0.50, 0.42, 0.285), 0.45, 0.30), "Kastanie": paint((0.115, 0.060, 0.032), 0.45, 0.30), "Mintgrün": paint((0.42, 0.55, 0.43), 0.30, 0.30),
                      "Moosgrün": paint((0.045, 0.085, 0.068), 0.40, 0.30), "Petrol": paint((0.018, 0.105, 0.120), 0.45, 0.26), "Gewitterviolett": paint((0.075, 0.018, 0.115), 0.55, 0.28), **paints}
    put("info.json", dump(info))

    cfg = json.loads((car / f"info_{uid}.json").read_text())
    cfg.update({"Configuration": "200B", "Value": 12900, "defaultPaintName1": "Rauchsilber",
                "Description": "2.0 straight-six, 5-speed manual.", "Years": {"min": 1982, "max": 1985}})
    put(f"info_{uid}.json", dump(cfg))
    # Weight and 0-100 are estimates until measured in game.
    base = dict(cfg)
    cfg = dict(cfg, **{"Configuration": "200B Automatic", "Transmission": "Automatic", "Value": 13900,
                       "Description": "2.0 straight-six, 4-speed automatic.", "0-100 km/h": 10.5,
                       "Top Speed": 55.6, "Weight": cfg["Weight"] + 15})
    cfg["Weight/Power"] = round(cfg["Weight"] / cfg["Power"], 4)
    put(f"info_{uid}_automatic.json", dump(cfg))

    pc = json.loads((car / f"{uid}.pc").read_text())
    pc["parts"].update({"Camso_Transmission": f"Camso_Transmission_automatic_{uid}",
                        "Camso_finaldrive_rear": f"Camso_finaldrive_rear_automatic_{uid}", "scharf_badge": f"scharf_badge_auto_{uid}"})
    pc.pop("vars", None)
    put(f"{uid}_automatic.pc", dump(pc))

    def picture(key):
        file = Path(__file__).parent / f"menu_{key}.png"
        if not file.exists():
            log.append(f"NO MENU PICTURE for {key}")
            file = file.with_name("menu_base.png")
        return file.read_bytes()
    for n in (f"{uid}.png", "default.png"):
        put(n, picture("base"))
    put(f"{uid}_automatic.png", picture("automatic"))

    cfg = dict(base, **{"Configuration": "200B Black Edition", "Value": 16400, "defaultPaintName1": "Nachtschwarz",
                        "Description": "2.0 straight-six with 143 hp and 7,000 rpm, viscous limited-slip differential, 5-speed manual.",
                        "Power": round(power[0]), "PowerPeakRPM": round(power[1]), "Torque": round(torque[0]), "TorquePeakRPM": round(torque[1]),
                        "0-100 km/h": 9.0, "Top Speed": 58.9})
    cfg["Weight/Power"] = round(cfg["Weight"] / cfg["Power"], 4)
    put(f"info_{uid}_black.json", dump(cfg))
    pc = json.loads((car / f"{uid}.pc").read_text())
    pc["parts"].update({"Camso_Engine": f"Camso_Engine_black_{uid}", "Camso_differential_rear": f"Camso_differential_rear_viscous_{uid}",
                        "scharf_look": f"scharf_look_black_{uid}", "scharf_dials": f"scharf_dials_7000_{uid}", "Camso_wheels_front": f"Camso_wheels_front_black_{uid}",
                        "Camso_wheels_rear": f"Camso_wheels_rear_black_{uid}"})
    pc["parts"]["skin_plate"] = f"skin_plate_black_{uid}"
    pc["parts"]["scharf_pipes"] = f"scharf_pipes_twin_{uid}"
    pc["parts"].update({"scharf_lever": f"scharf_lever_leather_{uid}", "scharf_pedals": f"scharf_pedals_framed_{uid}", "scharf_clutch": f"scharf_clutch_framed_{uid}"})
    pc["paints"] = [info["paints"]["Nachtschwarz"]] * 3
    put(f"{uid}_black.pc", dump(pc))
    put(f"{uid}_black.png", picture("black"))

    part = lambda slot, key: {slot: f"{slot}_{key}_{uid}"}
    feet = lambda key: {f"Camso_wheels_{end}": f"Camso_wheels_{end}_{key}_{uid}" for end in ("front", "rear")}
    legs = lambda key: {s: f"{s}_{key}_{uid}" for s in ("Camso_coilover_F_strut", "Camso_coilover_R_doublewishbone")}
    hand = lambda lever, pedals: part("scharf_lever", lever) | part("scharf_pedals", pedals) | part("scharf_clutch", pedals)
    seats = lambda what: {"skin_interior": f"scharf_interior_{what}_{uid}"}
    quick = {"Power": round(power[0]), "PowerPeakRPM": round(power[1]), "Torque": round(torque[0]), "TorquePeakRPM": round(torque[1])}
    lazy = {"Camso_Transmission": f"Camso_Transmission_automatic_{uid}", "Camso_finaldrive_rear": f"Camso_finaldrive_rear_automatic_{uid}"}
    locked = {"Camso_differential_rear": f"Camso_differential_rear_lsd_{uid}", "Camso_finaldrive_rear": f"Camso_finaldrive_rear_sport_{uid}"}
    engined = lambda key: {"Camso_Engine": f"Camso_Engine_{key}_{uid}", "scharf_sound": f"scharf_sound_six_{uid}"}
    abs_on = {"Camso_ABS": f"Camso_ABS_scharf_{uid}"}
    long_axle = {"Camso_differential_rear": f"Camso_differential_rear_lsd_{uid}"}
    told = lambda key: dict(zip(("Power", "PowerPeakRPM", "Torque", "TorquePeakRPM"), (round(v) for pair in figures[key] for v in pair)))
    mopf = part("scharf_kit", "1986") | part("scharf_front", "b1") | part("scharf_computer", "standard")
    mopf_touring = part("scharf_kit_touring", "1986") | {n: v for n, v in mopf.items() if n != "scharf_kit"}
    if_sedan = part("scharf_look", "1986")
    obyzouth = part("scharf_emblem", "ring") | part("scharf_mirrors", "wings") | part("scharf_plate_front", "japan")
    for key, name, text, value, parts, colour, more in (
            ("ornias", "Obyzouth Ornias 200L", "Sister car from Obyzouth, the quiet one: two-tone paint, mirrors on the wings, digital instruments, automatic.", 13600,
             part("scharf_cluster", "digital") | lazy | part("scharf_front", "c1") | part("scharf_look", "ornias_l") | part("scharf_kit", "two_tone") | obyzouth | part("scharf_badge", "ornias_l") | part("scharf_wheel", "ornias_l") | feet("ornias_l") | part("scharf_selector", "ornias") | seats("beige_cloth"), ("Champagner", "Kastanie"), {"Transmission": "Automatic", "0-100 km/h": 10.5, "Top Speed": 55.6}),
            ("test1", "Obyzouth Ornias 200STX", "Sister car from Obyzouth, the sporty one: thin lamps, no grille, flowing dashboard, sport seats.", 13900,
             part("scharf_cluster", "arched") | part("scharf_front", "c2") | part("scharf_look", "ornias_s") | part("scharf_kit", "two_tone") | obyzouth | feet("ornias_s") | part("scharf_seats", "sport") | part("scharf_wheel", "ornias_s") | part("scharf_dash", "flowing") | part("scharf_badge", "ornias_s") | hand("stubby", "drilled") | seats("graphite_cloth"), ("Mintgrün", "Moosgrün"), {}),
            ("test2", "200B Test 2", "A car without a name yet: framed grille with a blue shield, walnut between the tail lamps, one long instrument panel, cream and brown leather.", 15900,
             part("scharf_cluster", "classic") | part("scharf_front", "d2") | part("scharf_look", "test2_italian") | part("scharf_kit", "test2") | part("scharf_emblem", "shield") | part("scharf_dash", "long") | part("scharf_wheel", "four") | part("scharf_badge", "test2") | feet("test2") | hand("ball", "framed") | seats("saddle_leather"), "Petrol", {}),
            ("travel", "200B Travel", "Steel wheels, roof rack with luggage, tow bar, mud flaps, yellow fog lamps and blue velour.", 13700,
             part("scharf_rack", "luggage") | part("scharf_tow", "ball") | part("scharf_flaps", "rubber") | part("scharf_fogs", "yellow") | seats("blue_cloth") | feet("steel"), "Elfenbein", {}),
            ("sport", "200B Sport", "Lower, stiffer springs, limited-slip differential, short final drive, fog lamps, black interior.", 14900,
             legs("sport") | locked | part("scharf_fogs", "white") | part("scharf_wheel", "sport") | part("scharf_seats", "sport") | hand("leather", "framed") | seats("black_cloth"), "Rauchsilber", {"0-100 km/h": 9.6, "Top Speed": 55.6}),
            ("handling", "200B Handling Test", "Looks like any 200B. Slightly stiffer springs, firmer dampers, stronger anti-roll bars, quicker steering, 10 mm lower.", 13400,
             legs("tight") | {f"Camso_swaybar_{s}": f"Camso_swaybar_{s}_race_{uid}" for s in ("F_strut", "R_doublewishbone")}, "Rauchsilber", {"vars": extras.TIGHT}),
            ("sunroof", "200B Sunroof", "Pop-up glass sunroof and beige velour. Click the latch, or give the sunroof a key.", 13500,
             part("scharf_roof", "popup") | seats("beige_cloth"), "Tannengrün", {}),
            ("taxi", "200B Taxi", "Automatic, black leather, taximeter and roof sign. The meter runs with the key for it.", 14600,
             lazy | part("scharf_sign", "taxi") | part("scharf_equipment", "taximeter") | part("scharf_livery", "taxi") | seats("black_leather") | feet("steel") | legs("comfort"), "Elfenbein",
             {"Transmission": "Automatic", "0-100 km/h": 10.5, "Top Speed": 55.6, "Weight": base["Weight"] + 30}),
            ("police", "200B Polizei", "Patrol car in green and white, blue beacon with two-tone horn: the lightbar key switches both.", 15200,
             part("scharf_sign", "beacon") | part("scharf_livery", "police") | seats("black_cloth") | feet("steel") | legs("comfort"), "Polarweiß", {}),
            ("school", "200B Fahrschule", "Driving school car: second set of pedals, instructor's mirror and roof sign.", 13900,
             part("scharf_sign", "school") | part("scharf_equipment", "pedals") | part("scharf_livery", "school") | seats("black_cloth") | feet("steel"), "Rauchsilber", {}),
            ("rally", "200B Rallye", "Works car of Ungeist Rennsport, 3 built. Black Edition engine, roll cage, buckets, driving lamps, sump guard, raised suspension and gravel tyres.", 31500,
             part("scharf_seats", "bucket") | part("scharf_equipment", "cage") | part("scharf_shiftlight", "five") | part("scharf_codriver", "board") | part("scharf_dials", "7000") | part("scharf_fogs", "rally") | part("scharf_guard", "plate") | part("scharf_flaps", "rubber")
             | part("scharf_livery", "rally") | part("scharf_wheel", "sport") | part("scharf_dirt", "gravel") | hand("race", "steel") | seats("black_cloth") | feet("gravel") | legs("rally") | locked | {"Camso_Engine": f"Camso_Engine_black_{uid}"}, "Polarweiß",
             quick | {"0-100 km/h": 8.6, "Top Speed": 55.6, "Weight": base["Weight"] - 15}),
            ("230b", "230B", "2.3 straight-six with 142 hp, beige velour. The one between the 200B and the 270B.", 14300,
             engined("230") | part("scharf_dials", "6600") | part("scharf_badge", "230b") | seats("beige_cloth"), "Rauchsilber", told("230") | {"0-100 km/h": 9.2, "Top Speed": 59.4, "Weight": base["Weight"] + 10}),
            ("230tb", "230TB", "Touring body with roof rails, luggage cover and gas-strut tailgate. 2.3 straight-six with 142 hp and beige velour.", 16900,
             {"Camso_Trim": f"scharf_touring_{uid}"} | engined("230") | part("scharf_dials", "6600") | part("scharf_badge", "230tb") | seats("beige_cloth"), "Tannengrün",
             told("230") | {"0-100 km/h": 9.7, "Top Speed": 57.8, "Weight": base["Weight"] + 75, "Body Style": "Wagon"}),
            ("270b", "270B", "2.7 straight-six with 165 hp, ABS, alloy wheels, gas dampers, walnut and blue velour.", 16900,
             engined("270") | part("scharf_dials", "6200") | part("scharf_badge", "270b") | part("scharf_lampwipers", "arms") | part("scharf_wood", "walnut") | feet("270") | legs("gas") | abs_on | hand("wood", "framed") | seats("blue_cloth"), "Tannengrün",
             told("270") | {"0-100 km/h": 8.2, "Top Speed": 60.8, "Weight": base["Weight"] + 40}),
            ("270tb", "270TB", "Touring body with roof rails, luggage cover and gas-strut tailgate. 2.7 straight-six with 165 hp, ABS, alloy wheels, walnut and blue velour.", 19900,
             {"Camso_Trim": f"scharf_touring_{uid}"} | engined("270") | part("scharf_dials", "6200") | part("scharf_badge", "270tb") | part("scharf_wood", "walnut") | feet("270") | legs("gas") | abs_on | hand("wood", "framed") | seats("blue_cloth"), "Rauchsilber",
             told("270") | {"0-100 km/h": 8.6, "Top Speed": 58.9, "Weight": base["Weight"] + 85, "Body Style": "Wagon"}),
            ("203b", "203B", "After the Modellpflege of 1986: body-colour bumpers, ellipsoid lamps, on-board computer. 2.0 with catalytic converter, 120 hp, grey velour.", 14200,
             engined("203") | part("scharf_badge", "203b") | mopf | if_sedan | feet("1986") | seats("grey_cloth"), "Bordeauxrot", told("203") | {"0-100 km/h": 10.3, "Top Speed": 55.6, "Weight": base["Weight"] + 25}),
            ("273b", "273B", "The 270B after the Modellpflege of 1986. 2.7 with catalytic converter, 160 hp, ABS, alloy wheels, gas dampers, walnut, black leather.", 18600,
             engined("273") | part("scharf_badge", "273b") | mopf | if_sedan | part("scharf_dials", "6200") | part("scharf_wood", "walnut") | feet("270") | legs("gas") | abs_on | hand("wood", "framed") | seats("black_leather"), "Nachtblau",
             told("273") | {"0-100 km/h": 8.4, "Top Speed": 60.3, "Weight": base["Weight"] + 60}),
            ("273tb", "273TB", "Touring after the Modellpflege of 1986. 2.7 with catalytic converter, 160 hp, ABS, alloy wheels, walnut and beige velour.", 21700,
             {"Camso_Trim": f"scharf_touring_{uid}", "scharf_look_touring": f"scharf_look_touring_1986_{uid}"} | engined("273") | part("scharf_badge", "273tb") | mopf_touring | part("scharf_dials", "6200") | part("scharf_wood", "walnut") | feet("270") | legs("gas") | abs_on | hand("wood", "framed") | seats("beige_cloth"),
             "Rauchsilber", told("273") | {"0-100 km/h": 8.9, "Top Speed": 58.3, "Weight": base["Weight"] + 105, "Body Style": "Wagon"}),
            ("taxi86", "203B Taxi", "The taxi from 1986 on: catalytic converter, automatic, black leather, taximeter and roof sign.", 15700,
             lazy | engined("203") | part("scharf_badge", "203b") | mopf | if_sedan | part("scharf_sign", "taxi") | part("scharf_equipment", "taximeter") | part("scharf_livery", "taxi") | seats("black_leather") | feet("steel") | legs("comfort"), "Elfenbein",
             told("203") | {"Transmission": "Automatic", "0-100 km/h": 11.0, "Top Speed": 54.7, "Weight": base["Weight"] + 55}),
            ("police86", "233B Polizei", "Patrol car from 1986 on: 2.3 with 138 hp, blue beacon with two-tone horn.", 16900,
             engined("233") | part("scharf_badge", "233b") | mopf | if_sedan | part("scharf_dials", "6600") | part("scharf_sign", "beacon") | part("scharf_livery", "police") | seats("black_cloth") | feet("1986") | legs("comfort"), "Polarweiß",
             told("233") | {"0-100 km/h": 9.5, "Top Speed": 58.3, "Weight": base["Weight"] + 45}),
            ("273w", "273B Werk", "The sharper 273B: 200 hp and a 6,500 rpm red line, limited-slip differential, lowered sport suspension, bigger brakes, black trim, sport seats.", 25400,
             engined("273w") | part("scharf_pipes", "twin") | part("scharf_badge", "273w") | part("scharf_kit", "werk") | part("scharf_front", "werk") | part("scharf_look", "rennsport") | part("scharf_dials", "6500") | part("scharf_computer", "standard") | part("scharf_seats", "sport")
             | feet("werk") | legs("sport") | long_axle | abs_on | hand("leather", "framed") | seats("werk_cloth"), "Polarweiß",
             told("273w") | {"0-100 km/h": 7.4, "Top Speed": 63.9, "Weight": base["Weight"] + 70, "vars": {"$BrakePowerFront": 1.12, "$BrakePowerRear": 1.1}}),
            ("s30b", "S30B", "Hand-built by Ungeist Rennsport. 3.0 with four valves per cylinder and six throttles, 280 hp at 6,900 rpm, limited-slip differential, ABS, lowered sport suspension, 16-inch wheels.", 41500,
             engined("s30") | part("scharf_sound", "rennsport") | part("scharf_dress", "s30") | part("scharf_badge", "s30b") | part("scharf_kit", "rennsport") | part("scharf_front", "rennsport") | part("scharf_look", "rennsport") | part("scharf_dials", "s30b")
             | part("scharf_computer", "standard") | part("scharf_wheel", "rennsport") | part("scharf_pipes", "twin") | part("scharf_seats", "sport") | feet("s30") | legs("sport") | {f"Camso_swaybar_{s}": f"Camso_swaybar_{s}_race_{uid}" for s in ("F_strut", "R_doublewishbone")}
             | {"Camso_differential_rear": f"Camso_differential_rear_lsd_{uid}", "Camso_finaldrive_rear": f"Camso_finaldrive_rear_s30_{uid}"} | abs_on | hand("metal", "drilled") | seats("rennsport_cloth"), "Signalrot",
             told("s30") | {"0-100 km/h": 6.6, "Top Speed": 68.6, "Weight": base["Weight"] + 95, "vars": rennsport.VARS}),
            ("sperber", "Sperber B2 2.8", "Sperber's 2.8 with 200 hp, limited-slip differential, twenty-spoke wheels, pinstripes, black leather. Number 28.", 29800,
             engined("sperber") | part("scharf_pipes", "oval") | part("scharf_dials", "sperber") | part("scharf_badge", "b2") | part("scharf_seats", "sport") | part("scharf_wood", "walnut") | part("scharf_kit", "sperber") | part("scharf_livery", "sperber") | part("scharf_equipment", "plaque")
             | feet("sperber") | legs("sport") | long_axle | abs_on | hand("wood", "framed") | seats("black_leather"), "Nachtblau", told("sperber") | {"0-100 km/h": 7.2, "Top Speed": 64.4, "Weight": base["Weight"] + 45}),
            ("rauhfeld", "Rauhfeld 3.4", "The six bored and stroked to 3.4 litres, 235 hp. Black from end to end, no badge, plain wheels.", 33500,
             engined("rauhfeld") | part("scharf_pipes", "sides") | part("scharf_dials", "tuned") | part("scharf_wheel", "sport") | part("scharf_seats", "sport") | part("scharf_badge", "none") | part("scharf_look", "shadow") | part("scharf_front", "black") | feet("rauhfeld") | legs("sport") | long_axle | abs_on | hand("leather", "framed") | seats("black_leather"),
             "Tiefschwarz", told("rauhfeld") | {"0-100 km/h": 6.8, "Top Speed": 66.1, "Weight": base["Weight"] + 50}),
            ("sturm", "Wolfrath Sturm", "Wide body with wing, 2.0 turbo at 0.6 bar, gold three-piece wheels, cream leather and burr walnut.", 38500,
             engined("sturm") | part("scharf_pipes", "fat") | part("scharf_dress", "turbo") | part("scharf_cluster", "boost") | part("scharf_wheel", "sport") | part("scharf_seats", "sport") | part("scharf_badge", "none") | part("scharf_look", "shadow") | part("scharf_wood", "burr") | part("scharf_kit", "sturm") | part("scharf_livery", "sturm")
             | feet("sturm") | legs("sport") | long_axle | hand("leather", "drilled") | seats("cream_leather"), "Gewitterviolett", told("sturm") | {"0-100 km/h": 7.9, "Top Speed": 61.1, "Weight": base["Weight"] + 60}),
            ("aged", "200B, Fourteen Years Later", "Seen in 1996: dull paint, rust at the arches and sills, steel wheels, brown cloth. Runs like on the first day.", 1400,
             part("scharf_dirt", "aged") | feet("steel"), "Elfenbein matt", {}),
            ("winter", "200B Winter", "Winter tyres on steel wheels, skis on the roof, yellow fog lamps, mud flaps.", 13600,
             part("scharf_rack", "skis") | part("scharf_flaps", "rubber") | part("scharf_fogs", "yellow") | part("scharf_dirt", "road") | feet("winter"), "Rauchsilber", {})):
        if key in SHELVED:
            continue
        values = more.pop("vars", {})
        row = dict(base, **{"Configuration": name, "Description": text, "Value": value, "defaultPaintName1": colour if isinstance(colour, str) else colour[0]}, **more)
        row["Config Type"] = {"police": "Police", "police86": "Police", "rally": "Race"}.get(key, "Custom" if key in ("sperber", "sturm", "rauhfeld", "handling", "ornias", "test1", "test2") else "Factory")
        first, last = {"rally": (1983, 1985), "sturm": (1983, 1985), "sperber": (1984, 1985), "rauhfeld": (1984, 1985), "aged": (1996, 1996), "270tb": (1985, 1985), "230tb": (1985, 1985), **{k: (1986, 1989) for k in ("203b", "273b", "273tb", "taxi86", "police86", "s30b", "273w")}}.get(key, (1982, 1985))
        row["Years"] = {"min": first, "max": last}
        row["Weight/Power"] = round(row["Weight"] / row["Power"], 4)
        pc = json.loads((car / f"{uid}.pc").read_text())
        pc["parts"].update(parts)
        number = PLATES.get(key)
        if number:
            pc["parts"]["skin_plate"] = f"skin_plate_{number}_{uid}"
        upper, below = (colour, colour) if isinstance(colour, str) else colour
        pc["paints"] = [info["paints"][c] for c in (upper, below, below)]
        if not isinstance(colour, str):
            row["defaultPaintName2"] = below
        if "Camso_finaldrive_rear" in parts:
            pc.pop("vars", None)
        if values:
            pc["vars"] = pc.get("vars", {}) | values
        put(f"info_{uid}_{key}.json", dump(row))
        put(f"{uid}_{key}.pc", dump(pc))
        put(f"{uid}_{key}.png", picture(key))

    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=int(os.environ.get("SQUEEZE", 6))) as z:
        for p in sorted(src.rglob("*")):
            rel = p.relative_to(src).as_posix()
            if p.is_file() and rel not in new:
                new[rel] = p.read_bytes()
        new = {n: d.encode() if isinstance(d, str) else d for n, d in new.items()}
        log.append(lean.apply(new, uid))
        path = next(n for n in new if n.endswith(f"{uid}_main.jbeam"))
        text, done = sparse.apply(new[path].decode())
        new[path] = text.encode()
        log.append(done)
        slim.apply(new)
        for rel, data in sorted(new.items()):
            z.writestr(*own_names(rel, data, car.name, uid))
    print(*log, *sorted(new), sep="\n")


if __name__ == "__main__":
    gc.disable()                                            # millions of small tuples, no cycles worth looking for
    need(len(sys.argv) == 3, __doc__)
    main(*sys.argv[1:])
