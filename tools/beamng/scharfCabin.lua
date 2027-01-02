-- Moves what BeamNG has no ready-made value for: gear stick, key, stalks,
-- wiper, clock, temperature needle, switches and knobs. Also works the warning
-- lamps, the radio and the heater display.
local M = {}
M.type = "auxiliary"

local THROW, GATE, STEP = 8, 5, 0.5      -- degrees fore-aft, degrees per gate, see GATE_STEP in cabin.py
local GAITER = {0.16, 0.34, 0.54, 0.77}  -- how much of the lever's way each slice of its gaiter goes, see controls.py
local KEY = {[0] = 0, 25, 50, 80}        -- degrees for off, accessory, on, starter
local WIPER_TIME = {1.6, 1.0}            -- seconds per stroke and back
local WIPER_NAME = {[0] = "off", "slow", "fast"}

local plane, throw, lastGear, kick = 0, 0, 0, 0
local turn, wiperStalk, key, temp = 0, 0, 0, 50
local sway = {at = 0, rate = 0, time = 0}
local wiperMode, wiperPhase = 0, 0
local lampsWiped = false
local sequential, engine

local LAMPS = {"low", "fog", "bulb", "reserve", "door", "belt", "oil", "battery", "brake", "temp", "stop", "washer", "abs", "left", "high", "right"}
local TANK, RESERVE = 60, 0.12           -- litres, share of the tank
local ECON_TOP, ECON_STEP = 40, 0.25     -- litres per 100 km at the end of the scale, seconds per reading
local ECON_WAY = 45                      -- metres the gauge averages over: short enough to follow the right foot
local BULB_CHECK = 3                     -- seconds
local switches = {rear_fog = 0, front_wiper = 0, window_fl = 0, window_fr = 0, window_rl = 0, window_rr = 0, dome = 0, sunroof = 0}
local SWITCH_SPEED = {sunroof = 1.6}
local WINDOW = {window_fl = true, window_fr = true, window_rl = true, window_rr = true}
local GLASS_TIME = {fl = 3.5, fr = 3.5, rl = 2.2, rr = 2.2}   -- seconds from shut to open
local glass, glassWay = {fl = 0, fr = 0, rl = 0, rr = 0}, {}  -- 0 shut, 1 open; and which way it is moving
local lastWay = {}
local dome, domeTime, bootLight = 0, 0, 0
local DOME_STAYS = 8                     -- seconds the interior light stays on after the last door is shut
local KNOB_STEP = {volume = {0, -60}}
local knobStep = {volume = 1}
local moving = {}                        -- where every switch and knob stands right now
local checkTime, radio, climate = 0, 0, 0
local revs, fuel = 0, 0
local driven, tripStart = 0, nil         -- metres, in case the game does not count; reading at the last reset
local tripPeg = 0
local rearFog, fan, lightSwitch = 0, 0, 0
local econ, econWant, econTime, econFuel, econWay = 0, 0, 0, nil, 0
local econUsed, econRoad = 0.0018, 20       -- litres and metres that still count: starts at 9 litres per 100 km

--LAMPS--
-- How far the sheet metal around a lamp may bend before it goes out, in metres.
local LIMITS = {highbeam = 0.035, lowbeam = 0.05, signal_L = 0.03, signal_R = 0.03, taillight = 0.055, brakelight = 0.045,
                reverselight = 0.035, rearfog = 0.05}
local HORN_BENT, HORN_CHANCE, HORN_TIME = 0.065, 0.4, 25
local WIPER_STIFF, WIPER_STUCK = 0.035, 0.07   -- metres the cowl is bent under the wiper
local corners, lamps, nose, cowl = {}, {}, nil, nil
local damageTime, hornTime, hornDone = 0, 0, false

local CLICK, BUTTON, THUMP = "event:>Vehicle>Interior>Light>BM1_On", "event:>Vehicle>Interior>Handbrake_Ratchet>Ratchet_07_Button",
                            "event:>Vehicle>Interior>Handbrake_Ratchet>Ratchet_07_Thump"
local SWITCH_SOUND = {sunroof = {THUMP, 0.4}}
local dashNode, frontFogs = 0, false     -- where clicks come from; whether the fog light key has lamps of its own

-- Sounds are an extra: nothing else may stop because the game does not know one.
local function sound(event, volume)
  if sounds and sounds.playSoundOnceFollowNode then pcall(sounds.playSoundOnceFollowNode, event, dashNode, volume) end
end

local function approach(value, target, step)
  if value < target then return math.min(value + step, target) end
  return math.max(value - step, target)
end

-- Fore-aft angle and sideways angle in one number: see cabin.py.
local function pack(foreAft, sideways)
  return math.floor(sideways / STEP + 0.5) + foreAft / 360
end

local function moveStick(dt, e)
  local gear = e.gearIndex or 0
  local wantPlane, wantThrow = 0, 0
  if sequential then
    if gear ~= lastGear then kick = gear > lastGear and 1 or -1 end
    wantThrow = kick
    if throw == kick then kick = 0 end
  elseif gear > 0 then
    wantPlane = math.min(math.ceil(gear / 2), 4) - 2
    wantThrow = gear % 2 == 1 and -1 or 1
  elseif gear < 0 then
    wantPlane, wantThrow = -2, -1        -- reverse is left of first
  end
  lastGear = gear
  if plane ~= wantPlane then
    if throw ~= 0 then
      throw = approach(throw, 0, dt * 12)
    else
      plane = approach(plane, wantPlane, dt * 12)
    end
  else
    throw = approach(throw, wantThrow, dt * 12)
  end
  -- Positive tilts to the rear and to the right.
  e.scharf_stick = pack(throw * THROW, plane * GATE)
  for i, share in ipairs(GAITER) do e["scharf_gaiter_" .. i] = pack(throw * THROW * share, plane * GATE * share) end
end

local function moveClock(e)
  local ok, now = pcall(os.date, "*t")
  if not ok or type(now) ~= "table" then return end
  e.scharf_clock_s = now.sec * 6
  e.scharf_clock_m = now.min * 6 + now.sec * 0.1
  e.scharf_clock_h = (now.hour % 12) * 30 + now.min * 0.5
end

local function moveSwitches(dt, e, on)
  switches.front_wiper = wiperMode > 0 and 1 or 0
  for name, target in pairs(switches) do
    moving[name] = approach(moving[name] or 0, target, dt * (SWITCH_SPEED[name] or 12))
    e["scharf_sw_" .. name] = moving[name]
    if not WINDOW[name] then e["scharf_on_" .. name] = on and target or 0 end
  end
  e.scharf_on_hazard = 0
  -- The switch is enough, whatever the other lamps do. The fog light key works them too, unless the car has front ones.
  local fogOn = (e.ignitionLevel or 0) >= 1 and (switches.rear_fog > 0 or not frontFogs and (e.fog or 0) > 0)
  rearFog = approach(rearFog, fogOn and 1 or 0, dt * 9)
  e.rearfog_filament = rearFog
  fan = (fan + math.min(e.rpm or 0, 2600) * 6 * dt) % 360
  e.scharf_fan = fan
  local lamps = ((e.lowbeam or 0) > 0 or (e.highbeam or 0) > 0) and 90 or (e.lights or 0) > 0 and 45 or 0
  lightSwitch = approach(lightSwitch, lamps, dt * 500)
  e.scharf_knob_lights = lightSwitch
  for name, step in pairs(knobStep) do
    moving[name] = approach(moving[name] or 0, KNOB_STEP[name][step], dt * 300)
    e["scharf_knob_" .. name] = moving[name]
  end
end

local function moveGlass(dt, e)
  for d, way in pairs(glassWay) do
    glass[d] = math.max(0, math.min(1, glass[d] + way * dt / GLASS_TIME[d]))
    if glass[d] == 0 or glass[d] == 1 then glassWay[d] = nil end
  end
  for d, at in pairs(glass) do e["scharf_glass_" .. d] = at end
end

-- The interior light: on with its switch, and with any door, for a few seconds longer. The boot has its own.
local function courtesy(dt, e)
  local open = false
  for d in pairs(glass) do open = open or (e["scharf_open_door_" .. d] or 0) > 0.03 end
  if open then domeTime = DOME_STAYS else domeTime = math.max(0, domeTime - dt) end
  if (e.ignitionLevel or 0) >= 2 and not open then domeTime = math.min(domeTime, 1) end
  local lit = switches.dome > 0 or domeTime > 0
  dome = approach(dome, lit and 1 or 0, dt * (lit and 6 or 1.2))
  bootLight = approach(bootLight, (e.scharf_open_boot or 0) > 0.05 and 1 or 0, dt * 6)
  e.scharf_dome, e.scharf_boot_light = dome, bootLight
end

-- The wheels of a counter: the last one turns steadily, the others move along while the one before goes from 9 to 0.
local function count(e, name, places, value)
  local at
  for i = places - 1, 0, -1 do
    if at then
      at = math.floor(value) % 10 + math.max(0, at - 9)
    else
      at = value % 10
    end
    e[name .. i] = at
    value = value / 10
  end
end

local function counters(dt, e)
  driven = driven + math.abs(e.wheelspeed or 0) * dt
  local odometer = e.odometer or driven
  if not tripStart or tripStart > odometer then tripStart = odometer end
  count(e, "scharf_odo_", 6, odometer / 1000)
  count(e, "scharf_trip_", 4, (odometer - tripStart) / 100)
  tripPeg = approach(tripPeg, 0, dt * 4)
  e.scharf_sw_trip = tripPeg
end

local function resetTrip()
  tripStart, tripPeg = nil, 1
  sound(CLICK, 0.3)
end

-- Litres in the tank: from the tank itself, because the value for the dashboard is rounded and smoothed.
local function tankful(e)
  local ok, litres = pcall(function()
    local all
    for _, s in pairs(energyStorage.getStorages()) do
      if s.type == "fuelTank" and s.remainingVolume then all = (all or 0) + s.remainingVolume end
    end
    return all
  end)
  return ok and litres or (e.fuel or 0) * TANK
end

-- Consumption from what leaves the tank, averaged over the last stretch of road; it rests while standing still.
local function gauges(dt, e, level)
  revs = revs + ((e.rpm or 0) - revs) * math.min(1, dt * 18)
  e.scharf_revs = level >= 1 and revs or 0
  fuel = approach(fuel, level >= 2 and (e.fuel or 0) or 0, dt * 0.6)
  e.scharf_fuel = fuel
  local litres = tankful(e)
  econFuel = econFuel or litres
  econTime, econWay = econTime + dt, econWay + math.abs(e.wheelspeed or 0) * dt
  if econTime >= ECON_STEP then
    local used = math.max(0, econFuel - litres)
    if econWay / econTime > 2 then
      -- Fuel and road both fade with the distance, so a burst of full throttle counts for what it is.
      local keep = math.exp(-econWay / ECON_WAY)
      econUsed, econRoad = econUsed * keep + math.min(used, 0.02), econRoad * keep + econWay
      econWant = math.min(ECON_TOP, econUsed / econRoad * 100000)
    end
    econTime, econWay, econFuel = 0, 0, litres
  end
  econ = econ + ((math.abs(e.wheelspeed or 0) > 1.5 and level >= 1 and econWant or 0) - econ) * math.min(1, dt * 3)
  e.scharf_econ = econ
end

local function warnings(dt, e, level, coolant)
  local on = level >= 2
  if on then checkTime = math.max(checkTime - dt, 0) else checkTime = BULB_CHECK end
  local ajar = false
  for d in pairs(glass) do ajar = ajar or (e["scharf_open_door_" .. d] or 0) > 0.01 end
  local check = on and checkTime > 0
  local stalled = on and (e.rpm or 0) < 350
  local hot = coolant or 0
  local lit = {
    high = (e.highbeam or 0) > 0, low = (e.lowbeam or 0) > 0, bulb = check, abs = check,
    temp = check or on and hot > 115,
    fog = rearFog > 0.5, belt = on and (e.scharf_belt_l or 0) < 0.5, washer = check,
    reserve = check or on and (e.fuel or 1) < RESERVE, door = check or on and ajar,
    oil = stalled, battery = stalled,
    stop = check or on and hot > 122,
    brake = check or on and (e.parkingbrake or 0) > 0.02,
    left = (e.signal_L or 0) > 0, right = (e.signal_R or 0) > 0,
  }
  for _, name in ipairs(LAMPS) do e["scharf_lamp_" .. name] = lit[name] and 1 or 0 end
  radio = approach(radio, level >= 1 and knobStep.volume == 1 and 1 or 0, dt * 4)
  climate = approach(climate, level >= 1 and 1 or 0, dt * 4)
  e.scharf_radio, e.scharf_climate = radio, climate
end

-- How far the nodes around something have been pushed together or apart, in metres.
local function bent(set)
  local worst = 0
  for i, a in ipairs(set) do
    a.now = obj:getNodePosition(a.cid)
    for j = 1, i - 1 do
      local b = set[j]
      local x, y, z = a.now.x - b.now.x, a.now.y - b.now.y, a.now.z - b.now.z
      worst = math.max(worst, math.abs(math.sqrt(x * x + y * y + z * z) - a.rest[j]))
    end
  end
  return worst
end

local function measured(set)
  local ok, much = pcall(bent, set)
  return ok and much or 0
end

local function damage(dt, e)
  damageTime = damageTime + dt
  if damageTime > 0.12 then
    damageTime = 0
    for _, c in ipairs(corners) do c.bent = math.max(c.bent, measured(c.set)) end
    if nose then nose.bent = math.max(nose.bent, measured(nose)) end
    if cowl then cowl.bent = math.max(cowl.bent, measured(cowl)) end
    for _, l in ipairs(lamps) do
      local much = l.corner.bent / l.limit
      -- Loose for a while before it goes out for good.
      l.on = much < 0.6 and 1 or much < 1 and (math.random() < 0.8 and 1 or 0.15) or 0
    end
    if nose and nose.bent > HORN_BENT and not hornDone then
      hornDone = true                    -- once; pressing the horn lets go of it again
      if math.random() < HORN_CHANCE then
        hornTime = HORN_TIME
        if electrics.horn then pcall(electrics.horn, true) end
      end
    end
  end
  if hornTime > 0 then
    hornTime = hornTime - dt
    if hornTime <= 0 and electrics.horn then pcall(electrics.horn, false) end
  end
  for _, l in ipairs(lamps) do
    local lit = (e[l.from] or 0) * l.on
    e[l.name] = lit > 0.02 and lit or 0    -- the smoothing fades for ever, and the dark shows it
  end
end

-- The aerial leans in the wind and swings when the car pitches: degrees, a lightly damped spring at 3 Hz.
local function swayAerial(dt, e)
  local push = 0
  if sensors then push = math.max(-15, math.min(15, sensors.gy or 0)) * 0.22 end
  local speed = e.airspeed or e.wheelspeed or 0
  push = push + math.min(3, speed * speed * 0.0011) * (1 + 0.15 * math.sin(sway.time * 17))
  sway.time = (sway.time + dt) % 1000
  local left = math.min(dt, 0.1)
  while left > 0 do
    local step = math.min(left, 0.004)
    sway.rate = sway.rate + ((push - sway.at) * 355 - sway.rate * 2.6) * step
    sway.at = sway.at + sway.rate * step
    left = left - step
  end
  e.scharf_aerial = math.max(-12, math.min(12, sway.at))
end

-- The on-board computer: time, outside temperature, average consumption, average speed, range. Every bar of
-- every figure is a lamp, and only what changes is written.
local BARS = {["0"] = "abcdef", ["1"] = "bc", ["2"] = "abged", ["3"] = "abgcd", ["4"] = "fgbc", ["5"] = "afgcd", ["6"] = "afgedc",
              ["7"] = "abc", ["8"] = "abcdefg", ["9"] = "abcdfg", ["-"] = "g"}
local MODES = {"time", "temp", "used", "speed", "range"}
local board = {fitted = false, mode = 1, time = 0, way = 0, moving = 0, used = 0, fuel = nil, shown = {}}

local function show(e, name, value)
  if board.shown[name] ~= value then
    board.shown[name] = value
    e["scharf_obc_" .. name] = value
  end
end

-- Four places, filled from the right.
local function display(e, text, point, colon)
  text = string.rep(" ", 4 - #text) .. text
  for i = 0, 3 do
    local on = BARS[text:sub(i + 1, i + 1)] or ""
    for s in ("abcdefg"):gmatch(".") do show(e, i .. s, on:find(s, 1, true) and 1 or 0) end
  end
  show(e, "point", point and 1 or 0)
  show(e, "colon", colon and 1 or 0)
end

local function outside()
  local ok, kelvin = pcall(function() return obj:getEnvTemperature() end)
  return ok and type(kelvin) == "number" and kelvin > 150 and kelvin - 273.15 or 20
end

local function compute(dt, e, level)
  if not board.fitted then return end
  local speed = math.abs(e.wheelspeed or 0)
  local litres = (e.fuel or 0) * TANK
  board.used = board.used + math.max(0, math.min(0.5, (board.fuel or litres) - litres))
  board.fuel = litres
  board.way = board.way + speed * dt
  if level >= 2 then board.moving = board.moving + dt end
  board.time = board.time + dt
  if board.time < 0.25 then return end
  board.time = 0
  local mode = MODES[board.mode]
  for _, m in ipairs(MODES) do show(e, m, level >= 1 and m == mode and 1 or 0) end
  local average = board.way > 300 and board.used / board.way * 100000 or nil
  if level < 1 then
    display(e, "")
  elseif mode == "time" then
    local ok, now = pcall(os.date, "*t")
    if ok and type(now) == "table" then display(e, string.format("%d%02d", now.hour, now.min), false, now.sec % 2 == 0) end
  elseif mode == "temp" then
    display(e, string.format("%d", math.floor(outside() * 10 + 0.5)):gsub("^(-?)(%d)$", "%10%2"), true)
  elseif mode == "used" then
    if average then display(e, string.format("%03d", math.floor(math.min(99.9, average) * 10 + 0.5)):gsub("^0(%d%d)", "%1"), true) else display(e, "--") end
  elseif mode == "speed" then
    display(e, board.moving > 5 and string.format("%d", math.floor(board.way / board.moving * 3.6 + 0.5)) or "--")
  else
    display(e, string.format("%d", math.floor(litres / math.max(4, average or 10) * 10) * 10))
  end
end

-- Instruments that only some clusters have: boost with the vacuum below it, voltage, oil; and the digital cluster's bars.
local SPARK, PSI = 300, 14.5038
local more = {boost = 0, volt = 8, oil = 0, oilTemp = 50, digital = false, shown = {}, gate = {}, shift = {}, blink = 0}
local SHIFT = {1700, 1250, 850, 500, 200}   -- revs below the limiter at which each of its lamps comes on

local function light(e, name, on)
  on = on and 1 or 0
  if more.shown[name] ~= on then
    more.shown[name] = on
    e["scharf_dg_" .. name] = on
  end
end

local function extras(dt, e, level, coolant)
  local rpm = e.rpm or 0
  local running = level >= 2 and rpm > SPARK
  local boost = (e.turboBoost or 0) / PSI
  -- The engine sucks against the closed throttle; the kit's boost fills the pipe.
  if running and boost < 0.03 then boost = -0.68 * (1 - math.min(1, (e.throttle or 0) * 1.4)) * math.min(1, rpm / 700) end
  more.boost = more.boost + ((running and math.max(-1, math.min(1, boost)) or 0) - more.boost) * math.min(1, dt * 12)
  e.scharf_boost = more.boost
  local volt = running and 13.9 or level >= 1 and 12.1 or 8
  more.volt = more.volt + (volt - more.volt) * math.min(1, dt * 4)
  e.scharf_volt = more.volt
  local warm = e.oiltemp or coolant or 20
  local oil = running and math.max(0.6, math.min(4.9, 0.9 + rpm / 1300 + math.max(0, 80 - warm) * 0.015)) or 0
  more.oil = more.oil + (oil - more.oil) * math.min(1, dt * 3)
  e.scharf_oil = more.oil
  more.blink = more.blink + dt
  local left = (e.maxrpm or 7000) - rpm                          -- the shift light: how many revs are left
  for i, at in ipairs(SHIFT) do
    local lit = level >= 1 and (level >= 2 and checkTime > 0 or running and left < at and (i < 5 or more.blink % 0.16 < 0.1)) and 1 or 0
    if more.shift[i] ~= lit then
      more.shift[i] = lit
      e["scharf_shift_" .. i] = lit
    end
  end
  local gate = math.floor((e.gear_A or 0) * 5 + 0.5)             -- the automatic's letters: the one it stands at lights up
  for i = 0, 5 do
    local lit = level >= 1 and i == gate and 1 or 0
    if more.gate[i] ~= lit then
      more.gate[i] = lit
      e["scharf_gate_" .. i] = lit
    end
  end
  more.oilTemp = approach(more.oilTemp, level >= 1 and math.max(50, math.min(150, warm)) or 50, dt * 40)
  e.scharf_oil_temp = more.oilTemp

  if not more.digital then return end
  local on = level >= 1
  e.scharf_digital = on and 1 or 0
  local check = level >= 2 and checkTime > BULB_CHECK - 1.2       -- everything once, like the other lamps
  local bars = math.floor(revs / 250 + 0.5)
  for i = 0, 28 do light(e, "r" .. i, on and (check or bars > i)) end
  local full = fuel > 0.01 and math.max(1, math.ceil(fuel * 8 - 0.05)) or 0
  local hot = math.max(1, math.ceil((temp - 50) / 10))
  for i = 0, 7 do
    light(e, "f" .. i, on and (check or full > i))
    light(e, "t" .. i, on and level >= 2 and (check or hot > i))
  end
  more.time = (more.time or 0) + dt
  if more.time < 0.12 and not check then return end           -- figures that change faster cannot be read
  more.time = 0
  local text = on and (check and "888" or string.format("%3d", math.floor(math.abs(e.wheelspeed or 0) * 3.6 + 0.4))) or "   "
  for i = 0, 2 do
    local lit = BARS[text:sub(i + 1, i + 1)] or ""
    for s in ("abcdefg"):gmatch(".") do light(e, i .. s, lit:find(s, 1, true) ~= nil) end
  end
end

-- Wind, tyres and engine come in when something is open. The game muffles them for the whole cabin with one value.
local open = {told = nil, time = 0}
local function letIn(dt, e)
  open.time = open.time + dt
  if open.time < 0.2 then return end
  open.time = 0
  local most = 0
  for d, way in pairs(glass) do most = math.max(most, 0.55 * way, math.min(1, (e["scharf_open_door_" .. d] or 0) * 3)) end
  most = math.max(most, 0.5 * math.min(1, (e.scharf_open_boot or 0) * 3), 0.5 * (e.scharf_roof or 0))
  local shut = math.floor((1 - 0.85 * most) * 20 + 0.5) / 20
  if shut == open.told or not (playerInfo and playerInfo.anyPlayerSeated) then return end
  open.told = shut
  pcall(function()
    obj:queueGameEngineLua("if core_sounds then if core_sounds.setCabinFilterStrength then core_sounds.setCabinFilterStrength(" .. shut .. ") else core_sounds.cabinFilterStrength = " .. shut .. " end end")
  end)
end

-- Loose ground throws dirt at the car; only the Rallye shows it. The value goes from 0 (washed) to 1.
local LOOSE = {DIRT = 1, DUST_DRY = 0.7, MUD = 2.5, GRAVEL = 1, SAND = 0.6, SANDY_ROAD = 0.8, ROCK = 0.3, GRASS = 0.5, WATER = -6}
local MUD_WAY = 1800                                            -- metres of gravel from clean to covered
local mud = {amount = 0.3, time = 0, names = nil}
local function splash(dt, e)
  mud.time = mud.time + dt
  if mud.time < 0.5 then return end
  local way = math.abs(e.wheelspeed or 0) * mud.time
  mud.time = 0
  if not mud.names then
    mud.names = {}
    pcall(function()
      for id, m in pairs((particles.getMaterialsParticlesTable())) do mud.names[id] = type(m) == "table" and m.name end
    end)
  end
  local sum, count = 0, 0
  for _, w in pairs(wheels and wheels.wheels or {}) do
    local name = w.contactMaterialID1 and mud.names[w.contactMaterialID1]
    if name then sum, count = sum + (LOOSE[name] or 0), count + 1 end
  end
  if count > 0 then mud.amount = math.max(0, math.min(1, mud.amount + sum / count * way / MUD_WAY)) end
  e.scharf_mud = mud.amount > 0.62 and 1 or mud.amount > 0.12 and 0.4 or 0       -- three looks: clean, dusty, covered in mud
end

local function nextMode()
  if not board.fitted then return end
  board.mode = board.mode % #MODES + 1
  board.time = 1
  sound(BUTTON, 0.4)
end

local function updateGFX(dt)
  local e = electrics.values
  damage(dt, e)
  moveStick(dt, e)
  moveClock(e)
  swayAerial(dt, e)

  turn = approach(turn, (e.signal_right_input or 0) - (e.signal_left_input or 0), dt * 10)
  e.scharf_turn = turn

  key = approach(key, KEY[e.ignitionLevel or 0] or 0, dt * 250)
  e.scharf_key = key

  local coolant = e.watertemp or (engine and engine.thermals and engine.thermals.coolantTemperature)
  local level = e.ignitionLevel or 0
  warnings(dt, e, level, coolant)
  gauges(dt, e, level)
  counters(dt, e)
  compute(dt, e, level)
  moveSwitches(dt, e, level >= 2)
  moveGlass(dt, e)
  courtesy(dt, e)
  if level < 1 then coolant = 50 end
  temp = approach(temp, math.max(50, math.min(130, coolant or 50)), dt * 40)
  e.scharf_temp = temp
  extras(dt, e, level, coolant)

  if wiperMode > 0 or wiperPhase > 0 then      -- always finishes the stroke and parks
    -- A bent cowl squeezes the linkage: slower and slower, then it stays where it is.
    local ease = math.max(0, math.min(1, (WIPER_STUCK - (cowl and cowl.bent or 0)) / (WIPER_STUCK - WIPER_STIFF)))
    wiperPhase = wiperPhase + ease * dt / WIPER_TIME[math.max(wiperMode, 1)]
    if wiperPhase >= 1 then wiperPhase = wiperMode > 0 and wiperPhase % 1 or 0 end
  end
  e.scharf_wiper = (1 - math.cos(wiperPhase * 2 * math.pi)) / 2
  lampsWiped = lampsWiped and wiperPhase > 0 or wiperPhase < 0.1 and (e.lowbeam or 0) + (e.highbeam or 0) > 0     -- with the lights on, and never half a stroke
  e.scharf_lamp_wiper = lampsWiped and e.scharf_wiper or 0
  letIn(dt, e)
  splash(dt, e)
  wiperStalk = approach(wiperStalk, wiperMode / 2, dt * 6)
  e.scharf_wiper_stalk = wiperStalk
end

local function cycleWipers()
  wiperMode = (wiperMode + 1) % 3
  sound(CLICK, 0.45)
  if guihooks then guihooks.message("Wiper: " .. WIPER_NAME[wiperMode], 2, "scharf.wiper") end
end

local function press(name)
  if not switches[name] then return end
  switches[name] = 1 - switches[name]
  local s = SWITCH_SOUND[name]
  sound(s and s[1] or CLICK, s and s[2] or 0.5)
end

-- One press runs the window all the way, the next one stops it or sends it back. The switch springs back.
local function window(name, down)
  if not WINDOW[name] then return end
  local d = name:sub(-2)
  sound(CLICK, down and 0.4 or 0.2)
  if down then
    if glassWay[d] then
      glassWay[d] = nil
    else
      lastWay[d] = glass[d] == 0 and 1 or glass[d] == 1 and -1 or -(lastWay[d] or -1)
      glassWay[d] = lastWay[d]
    end
  end
  switches[name] = down and (lastWay[d] or 1) or 0
end

-- All shut if any is open, otherwise all open.
local function allWindows()
  local open = false
  for d, at in pairs(glass) do open = open or at > 0 and glassWay[d] ~= -1 end
  for d in pairs(glass) do
    lastWay[d] = open and -1 or 1
    glassWay[d] = lastWay[d]
  end
end

local function turnKnob(name)
  if not knobStep[name] then return end
  knobStep[name] = knobStep[name] % #KNOB_STEP[name] + 1
  sound(CLICK, 0.35)
end

local function reset()
  plane, throw, lastGear, kick, turn = 0, 0, 0, 0, 0
  wiperMode, wiperPhase, wiperStalk, key, temp = 0, 0, 0, 0, 50
  for name in pairs(switches) do switches[name] = 0 end
  for name in pairs(knobStep) do knobStep[name] = 1 end
  moving, checkTime, radio, climate = {}, BULB_CHECK, 0, 0
  revs, fuel, tripPeg, rearFog = 0, 0, 0, 0
  econ, econWant, econTime, econFuel, econWay = 0, 0, 0, nil, 0
  econUsed, econRoad, domeTime = 0.0018, 20, 0
  more.boost, more.volt, more.oil, more.oilTemp, more.shown, more.time = 0, 8, 0, 50, {}, 1
  more.gate, more.shift, more.blink = {}, {}, 0
  board.time, board.way, board.moving, board.used, board.fuel, board.shown = 1, 0, 0, 0, nil, {}
  for _, c in ipairs(corners) do c.bent = 0 end
  for _, l in ipairs(lamps) do l.on = 1 end
  if nose then nose.bent = 0 end
  if cowl then cowl.bent = 0 end
  damageTime, hornTime, hornDone = 0, 0, false
  glass, glassWay, lastWay, dome, bootLight = {fl = 0, fr = 0, rl = 0, rr = 0}, {}, {}, 0, 0
  updateGFX(0)
end

-- The nodes by name, with their distances when new.
local function gather(names, all)
  local set = {bent = 0}
  for _, name in ipairs(names) do
    local n = all[name]
    if n and n.pos then
      local a = {cid = n.cid, x = n.pos.x, y = n.pos.y, z = n.pos.z, rest = {}}
      for j, b in ipairs(set) do a.rest[j] = math.sqrt((a.x - b.x) ^ 2 + (a.y - b.y) ^ 2 + (a.z - b.z) ^ 2) end
      set[#set + 1] = a
    end
  end
  return set
end

local function watch()
  local all = {}
  for _, n in pairs(v and v.data and v.data.nodes or {}) do if n.name then all[n.name] = n end end
  corners, lamps = {}, {}
  for c, names in pairs(CORNERS or {}) do
    local set = gather(names, all)
    local one = {set = set, bent = 0}
    corners[#corners + 1] = one
    for f, limit in pairs(LIMITS) do
      lamps[#lamps + 1] = {name = f .. "_filament_" .. c, from = f .. "_filament", corner = one, limit = limit, on = 1}
    end
  end
  nose, cowl = gather(NOSE or {}, all), gather(COWL or {}, all)
end

local function init()
  watch()
  local gearbox = powertrain and powertrain.getDevice("gearbox")
  sequential = gearbox ~= nil and gearbox.type == "sequentialGearbox"
  engine = powertrain and powertrain.getDevice("mainEngine")
  frontFogs = false
  more.digital = v and v.data and v.data.scharfDigital ~= nil or false
  board.fitted = v and v.data and v.data.scharfComputer ~= nil or false
  for _, n in pairs(v and v.data and v.data.nodes or {}) do
    local name = n.name or ""
    if name:find("^scharf_hazard_%w+_0$") then dashNode = n.cid end
    if name:find("^scharf_fog_") then frontFogs = true end
  end
  reset()
end

M.init = init
M.reset = reset
M.updateGFX = updateGFX
M.cycleWipers = cycleWipers
M.press = press
M.window = window
M.allWindows = allWindows
M.turnKnob = turnKnob
M.resetTrip = resetTrip
M.nextMode = nextMode

return M
