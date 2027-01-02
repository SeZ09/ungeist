"""Parts for the parts menu: sport suspension, a shorter final drive and a limited-slip differential."""
import re

FINAL = 5.50                # 206 km/h at 6,700 rpm in fifth on the standard tyres
LOWER = {"F": 0.025, "R": 0.020}
STIFFER = {"F": 1.35, "R": 1.30}
DAMPING = 1.3


def number(value):
    return f"{value:.6f}".rstrip("0").rstrip(".")


KINDS = {"sport": ("Sport Springs and Dampers", STIFFER, LOWER, DAMPING, 0),
         "rally": ("Rally Springs and Dampers, Raised", {"F": 1.45, "R": 1.40}, {"F": -0.045, "R": -0.045}, 1.7, 0.05),
         "tight": ("Handling Test Springs and Dampers", {"F": 1.12, "R": 1.10}, {"F": 0.010, "R": 0.008}, 1.18, 0),
         "gas": ("Gas-Pressure Mono-Tube Dampers", {"F": 1.06, "R": 1.05}, {"F": 0.004, "R": 0.004}, 1.22, 0),
         "comfort": ("Self-Levelling Heavy-Duty Springs", {"F": 1.08, "R": 1.22}, {"F": -0.004, "R": -0.008}, 1.12, 0)}


def springs(uid, axle, text, which="sport"):
    """A copy of the exported road springs and dampers: stiffer and lower, or raised with more travel."""
    title, STIFFER, LOWER, DAMPING, travel = KINDS[which]
    kind = {"F": "Camso_coilover_F_strut", "R": "Camso_coilover_R_doublewishbone"}[axle]
    start = text.index(f'"{kind}_{uid}": {{')
    part = text[start:text.index(f'"{kind}_race_{uid}": {{')].rstrip().rstrip(",")
    rate = float(re.search(r'"beamSpring":([\d.]+),"beamDamp":0\}', part)[1])
    drop = float(re.search(r'\$=([\d.]+)\+\$RideHeight', part)[1])
    # The spring has to carry the same load, but only once the car has settled lower.
    new = drop / STIFFER[axle] - LOWER[axle]
    part, a = re.subn(rf'"beamSpring":{rate:.6f}', f'"beamSpring":{number(rate * STIFFER[axle])}', part, count=1)
    part, b = re.subn(rf'\$={drop:.6f}\+', f"$={new:.6f}+", part)
    part, c = re.subn(r'"(beamDamp|beamDampRebound|beamDampFast|beamDampReboundFast)":(\d{3,}\.\d+)',
                      lambda m: f'"{m[1]}":{number(float(m[2]) * DAMPING)}', part)
    name = {"F": "Front", "R": "Rear"}[axle]
    part, d = re.subn(r'"name":"[^"]*Coilovers"', f'"name":"200B {title}, {name}"', part, count=1)
    if (a, b, d) != (1, 2, 1) or c < 7:
        raise SystemExit(f"patch failed: springs {axle} {(a, b, c, d)}")
    if travel:
        part, n = re.subn(r'"longBoundRange":([\d.]+)', lambda m: f'"longBoundRange":{number(float(m[1]) + travel)}', part)
        if n != 2:
            raise SystemExit(f"patch failed: travel {axle} {n}")
    return part.replace(f'"{kind}_{uid}"', f'"{kind}_{which}_{uid}"', 1).replace('"value":200', '"value":450', 1)


# The tight set-up's anti-roll bars and steering, as values of the export's adjustable parts. The rear bar gains more than
# the front one, so the car turns in with less push; 390 degrees each way instead of 450 is 13% quicker.
TIGHT = {"$swayBarStiffness_F": 1700, "$swayBarStiffness_R": 1100, "$steeringWheelLock": 390}


def driveline(uid):
    return {
        f"Camso_differential_rear_lsd_{uid}": {
            "information": {"authors": "SeZ09", "name": "200B Limited-Slip Rear Differential", "value": 900},
            "slotType": "Camso_differential_rear",
            "slots": [["type", "default", "description"],
                      ["Camso_halfshafts_rear", "Camso_halfshafts_rear", "Rear Halfshafts"],
                      ["Camso_finaldrive_rear", "Camso_finaldrive_rear_5.08", "Rear Final Drive", {"coreSlot": True}]],
            "powertrain": [["type", "name", "inputName", "inputIndex"],
                           ["differential", "rearDiff", "rearDriveShaft", 1,
                            {"diffType": "lsd", "lsdPreload": 40, "lsdLockCoef": 0.125, "lsdRevLockCoef": 0.08,
                             "uiName": "Rear Differential", "defaultVirtualInertia": 0.25, "friction": 3.6}]]},
        f"Camso_finaldrive_rear_sport_{uid}": {
            "information": {"authors": "SeZ09", "name": f"{FINAL:.2f} Rear Final Drive (Sport)", "value": 200},
            "slotType": "Camso_finaldrive_rear",
            "rearDiff": {"gearRatio": FINAL}}}


def tie_rods(text):
    """The exported tie rods could hold the weight of a lorry. These bend in a hard hit, and the car then pulls to one side."""
    text, n = re.subn(r'(//tie rod ends.*?)"beamDeform":[\d.]+,"beamStrength":[\d.]+', r'\1"beamDeform":40000,"beamStrength":130000', text, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("patch failed: tie rods")
    return text


def camber(text):
    """The struts' upper mounts move in or out, like on adjustable plates: the export has a slider for the rear wheels only."""
    text, n = re.subn(r'(\["fs1([rl])", *)(-?)([\d.]+),', lambda m: f'{m[1]}"$={m[3] or ""}({m[4]} + 0.00939 * $scharfCamber)",', text)
    text, k = re.subn(r'(\["name", "type", "unit", "category", "default", "min", "max", "title", "description"\],\n)',
                      r'\1        ["$scharfCamber", "range", "deg", "Suspension", 0, -4, 1, "Front Camber", "Moves the top of the struts: negative leans the wheels inwards", {"stepDis":0.1,"subCategory":"Alignment"}],\n', text, count=1)
    if (n, k) != (2, 1):
        raise SystemExit(f"patch failed: front camber {(n, k)}")
    return text


def hot_discs(uid, body, names):
    """The front and rear discs on materials of their own, which light up with the discs' temperature."""
    for axle, new in names.items():
        mesh = re.search(rf'<geometry id="({uid}_brakedisc_{axle.lower()}\d+)-lib"', body)
        if not mesh:
            raise SystemExit("patch failed: brake discs")
        for start, end in ((f'<geometry id="{mesh[1]}-lib"', "</geometry>"), (f'<node name="{mesh[1]}"', "</node>")):
            a = body.index(start)
            b = body.index(end, a)
            part, n = re.subn(rf"material_\d+_m_machinedmetal_{uid}", new, body[a:b])
            if not n:
                raise SystemExit("patch failed: material of the brake discs")
            body = body[:a] + part + body[b:]
        old = re.search(rf'<material id = "(material_\d+_m_machinedmetal_{uid})".*?</material>\s*', body, flags=re.S)
        body = body.replace(old[0], old[0] + re.sub(rf'= "{old[1]}"', f'= "{new}"', old[0]), 1)
    return body


# Rubber to choose for every wheel: (name, price, grip against the 200B's road tyre, how little it loses on loose ground, softness, the wheels that come with it)
RUBBER = {"road": ("Road Tyres", 0, None, None, None, ()), "sport": ("Sport Tyres", 420, 1.15, 0.45, 0.70, ("s30", "sperber", "rauhfeld", "sturm", "werk")), "track": ("Semi-Slicks", 980, 1.28, 0.30, 0.90, ()),
          "tarmac": ("Rally Tyres, Tarmac", 860, 1.20, 0.60, 0.85, ()), "gravel": ("Rally Tyres, Gravel", 860, 1.03, 1.00, 0.90, ("gravel",)), "snow": ("Winter Tyres", 360, 0.95, 0.88, 0.85, ("winter",))}


def tyre_slot(text, uid):
    """A slot for the rubber in a wheel's part, filled with what suits the wheel."""
    name = re.search(r'"Camso_wheels_(front|rear)_(\w+)"', text)
    axle = name[1][0].upper()
    key = next((k for k, v in RUBBER.items() if any(name[2].startswith(w + "_") for w in v[5])), "road")
    row = f'"slots": [\n\t\t["type", "default", "description"],\n\t\t["scharf_tyre_{axle}", "scharf_tyre_{axle}_{key}_{uid}", "{name[1].title()} Tyres", {{"coreSlot":true}}]\n\t],'
    text, n = re.subn(rf'("slotType"\s*:\s*"Camso_wheels_{name[1]}"),?', rf'\1,\n\t{row}', text, count=1)
    if n != 1 or '"slots"' in text.split(row, 1)[1]:
        raise SystemExit("patch failed: slot for the tyres")
    return text


def compounds(uid, texts):
    """The tyres as parts: the same carcass with other rubber."""
    out = {}
    for axle, text in texts.items():
        read = lambda k: float(re.search(rf'"{k}":"?\$?=?([\d.]+)', text)[1])
        for key, (title, value, grip, loose, soft, _) in RUBBER.items():
            rows = [["name", "hubGroup", "group", "node1:", "node2:", "nodeS", "nodeArm:", "wheelDir"]]
            if grip:
                rows += [{"frictionCoef": round(read("frictionCoef") * grip, 4)}, {"slidingFrictionCoef": round(read("slidingFrictionCoef") * 0.98 * (1 + (grip - 1) * 0.85), 4)}, {"treadCoef": loose}, {"softnessCoef": soft}]
            out[f"scharf_tyre_{axle}_{key}_{uid}"] = {"information": {"authors": "SeZ09", "name": f"{title}, {'Front' if axle == 'F' else 'Rear'}", "value": value},
                                                       "slotType": f"scharf_tyre_{axle}", "pressureWheels": rows}
    return out


# Tyres for loose ground: how the coefficients of the exported road tyre change.
TYRES = {"gravel": ("Gravel Tyres on White Wheels", {"treadCoef": 0.95, "frictionCoef": 1.0, "softnessCoef": 0.75}, 1.0),
         "winter": ("Winter Tyres on Steel Wheels", {"treadCoef": 0.85, "frictionCoef": 0.93, "softnessCoef": 0.85}, 1.0)}


def tyres(uid, axle, text, which):
    """text: a wheel part file; returns it with another tyre, under another name."""
    title, grip, _ = TYRES[which]
    end = {"F": "front", "R": "rear"}[axle]
    text, a = re.subn(rf'"Camso_wheels_{end}_\w+"', f'"Camso_wheels_{end}_{which}_{uid}"', text, count=1)
    text, b = re.subn(r'"name":"[^"]*"', f'"name":"{title}, {end.title()}"', text, count=1)
    for k, v in grip.items():
        text, n = re.subn(rf'\{{"{k}":[\d.]+\}}(?=, //)', f'{{"{k}":{v}}}', text)
        if n != 1:
            raise SystemExit(f"patch failed: tyres {k} {n}")
    if (a, b) != (1, 1):
        raise SystemExit("patch failed: tyres")
    return text
