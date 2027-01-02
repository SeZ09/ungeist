"""Runs the on-board computer's code outside the game and reads its display.

    python3 computer.py mod.zip
"""
import re
import sys
import zipfile

import lupa

BARS = {"abcdef": "0", "bc": "1", "abdeg": "2", "abcdg": "3", "bcfg": "4", "acdfg": "5", "acdefg": "6", "abc": "7", "abcdefg": "8", "abcdfg": "9", "g": "-", "": " "}
STUBS = """
electrics = {values = {}}
obj = setmetatable({queueGameEngineLua = function(_, text) TOLD[#TOLD + 1] = text end, getEnvTemperature = function() return KELVIN end}, {__index = function() return function() return 0 end end})
local quiet = setmetatable({}, {__index = function() return function() end end})
input, sounds, controller, beamstate, gui, log, damageTracker, guihooks = quiet, quiet, quiet, quiet, quiet, function() end, quiet, quiet
extensions, material, props, powertrain, energyStorage = quiet, quiet, quiet, quiet, quiet
wheels = {wheels = {[0] = {contactMaterialID1 = 1}, {contactMaterialID1 = 1}}}
particles = {getMaterialsParticlesTable = function() return {{name = "ASPHALT"}, {name = "GRAVEL"}} end}
playerInfo, TOLD = {anyPlayerSeated = true}, {}
hydros, drivetrain, partCondition = quiet, quiet, quiet
dump = function() end
clamp = function(x, a, b) return math.min(math.max(x, a), b) end
v = {data = {scharfComputer = {fitted = true}, props = {}, nodes = {}, beams = {}, triggers = {}, refNodes = {[0] = {ref = 0}}}}
"""


def main():
    z = zipfile.ZipFile(sys.argv[1])
    code = z.read(next(n for n in z.namelist() if n.endswith("scharfCabin.lua"))).decode()
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.globals().KELVIN = 273.15 - 7.4
    lua.execute(STUBS)
    M = lua.execute(code)
    e = lua.globals().electrics["values"]
    for name in ("ignitionLevel", "wheelspeed", "airspeed", "fuel", "rpm", "watertemp", "fuelVolume"):
        e[name] = 0
    M.init and M.init(lua.table())
    M.reset and M.reset()

    def shown():
        text = "".join(BARS["".join(s for s in "abcdefg" if e[f"scharf_obc_{i}{s}"] == 1)] for i in range(4))
        lit = [m for m in ("time", "temp", "used", "speed", "range") if e[f"scharf_obc_{m}"] == 1]
        return text[:3] + ("." if e.scharf_obc_point == 1 else "") + text[3:], lit

    def drive(seconds, speed, litres):
        """litres: per 100 km"""
        for _ in range(int(seconds * 60)):
            e.wheelspeed = speed
            e.fuel = e.fuel - litres / 100000 * speed / 60 / tank
            M.updateGFX(1 / 60)
    tank = float(re.search(r"local TANK, RESERVE = (\d+)", code)[1])
    e.ignitionLevel, e.fuel = 0, 0.5
    drive(1, 0, 0)
    assert shown() == ("    ", []), shown()
    e.ignitionLevel = 2
    drive(60, 30, 9.4)
    got = {}
    assert abs(e.scharf_econ - 9.4) < 0.3, e.scharf_econ       # the needle below the rev counter
    for _ in range(6):
        drive(0.6, 30, 9.4)
        text, lit = shown()
        got.setdefault(lit[0], text)
        M.nextMode()
    print(got, "tank", tank)
    assert got["temp"].strip() == "-7.4" and got["used"].strip() == "9.4" and got["speed"].strip() == "108", got
    assert got["range"].strip() == str(int(0.5 * tank / 9.4 * 10 - 0.6) * 10), got
    assert len(got["time"].strip()) in (3, 4), got
    print("on-board computer: all five readings right")

    small(lua, M, e)


def small(lua, M, e):
    """Everything else that has a value of its own."""
    def run(seconds, **values):
        for k, v in values.items():
            e[k] = v
        for _ in range(int(seconds * 60)):
            M.updateGFX(1 / 60)
    run(5, ignitionLevel=2, rpm=900, wheelspeed=0, throttle=0, oiltemp=90, maxrpm=7000, gear_A=0.6, turboBoost=0)
    assert -0.75 < e.scharf_boost < -0.6, e.scharf_boost
    assert [e[f"scharf_gate_{i}"] for i in range(6)] == [0, 0, 0, 1, 0, 0]
    assert 1 < e.scharf_oil < 2 and abs(e.scharf_oil_temp - 90) < 1 and 13 < e.scharf_volt < 15
    lit = lambda: [e[f"scharf_shift_{i}"] for i in range(1, 6)]
    assert lit() == [0] * 5, lit()
    run(1, rpm=6300)
    assert lit() == [1, 1, 1, 0, 0], lit()
    run(1, rpm=4000, turboBoost=8.7, throttle=1)
    assert 0.55 < e.scharf_boost < 0.65, e.scharf_boost
    dirt = [e.scharf_mud]
    lua.execute("wheels.wheels[0].contactMaterialID1, wheels.wheels[1].contactMaterialID1 = 2, 2")
    run(70, wheelspeed=25)
    dirt.append(e.scharf_mud)
    assert dirt == [0.4, 1], dirt
    e.lowbeam = 1
    M.cycleWipers and M.cycleWipers()
    most = 0
    for _ in range(300):
        M.updateGFX(1 / 60)
        most = max(most, e.scharf_lamp_wiper)
    assert most > 0.95, most
    lua.execute("electrics.values.scharf_open_door_fl = 1")
    run(1)
    told = list(lua.globals().TOLD.values())
    assert told and "0.15" in told[-1], told[-1:]
    print("boost, oil, volts, selector, shift light, lamp wipers, cabin noise: right; mud", dirt)


if __name__ == "__main__":
    main()
