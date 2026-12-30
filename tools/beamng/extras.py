"""Parts for the parts menu: sport suspension, a shorter final drive and a limited-slip differential."""
import re

FINAL = 5.50                # 206 km/h at 6,700 rpm in fifth on the standard tyres
LOWER = {"F": 0.025, "R": 0.020}
STIFFER = {"F": 1.35, "R": 1.30}
DAMPING = 1.3


def number(value):
    return f"{value:.6f}".rstrip("0").rstrip(".")


def springs(uid, axle, text):
    """A stiffer, lower copy of the exported road springs and dampers."""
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
    part, d = re.subn(r'"name":"[^"]*Coilovers"', f'"name":"200B Sport Springs and Dampers, {name}"', part, count=1)
    if (a, b, d) != (1, 2, 1) or c < 7:
        raise SystemExit(f"patch failed: springs {axle} {(a, b, c, d)}")
    return part.replace(f'"{kind}_{uid}"', f'"{kind}_sport_{uid}"', 1).replace('"value":200', '"value":450', 1)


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
