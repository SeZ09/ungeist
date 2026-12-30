-- Moves what BeamNG has no ready-made value for: gear stick, key, stalks,
-- wiper, clock, temperature needle, switches and knobs. Also works the warning
-- lamps, the radio and the heater display.
local M = {}
M.type = "auxiliary"

local THROW, GATE, STEP = 8, 5, 0.5      -- degrees fore-aft, degrees per gate, see GATE_STEP in cabin.py
local KEY = {[0] = 0, 25, 50, 80}        -- degrees for off, accessory, on, starter
local WIPER_TIME = {1.6, 1.0}            -- seconds per stroke and back
local WIPER_NAME = {[0] = "off", "slow", "fast"}

local plane, throw, lastGear, kick = 0, 0, 0, 0
local turn, wiperStalk, key, temp = 0, 0, 0, 50
local wiperMode, wiperPhase = 0, 0
local sequential, engine

local LAMPS = {"high", "low", "bulb", "temp", "oil", "stop", "brake", "battery", "left", "right"}
local BULB_CHECK = 3                     -- seconds
local switches = {ac = 0, rear = 0, seat = 0, rear_wiper = 0, front_wiper = 0,
                  window_fl = 0, window_fr = 0, window_rl = 0, window_rr = 0}
local WINDOW = {window_fl = true, window_fr = true, window_rl = true, window_rr = true}
local GLASS_TIME = {fl = 3.5, fr = 3.5, rl = 2.2, rr = 2.2}   -- seconds from shut to open
local glass, glassWay = {fl = 0, fr = 0, rl = 0, rr = 0}, {}  -- 0 shut, 1 open; and which way it is moving
local lastWay = {}
local dome, bootLight = 0, 0
local KNOB_STEP = {temperature = {0, 40, 80, -80, -40}, fan = {0, 45, 90, -90, -45}, volume = {0, -60}}
local knobStep = {temperature = 1, fan = 1, volume = 1}
local moving = {}                        -- where every switch and knob stands right now
local checkTime, radio, climate = 0, 0, 0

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
  e.scharf_gaiter = pack(throw * THROW / 2, plane * GATE / 2)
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
    moving[name] = approach(moving[name] or 0, target, dt * 12)
    e["scharf_sw_" .. name] = moving[name]
    if not WINDOW[name] then e["scharf_on_" .. name] = on and target or 0 end
  end
  e.scharf_on_hazard = 0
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

-- The courtesy light follows the doors, the boot has its own.
local function courtesy(dt, e)
  local open = false
  for d in pairs(glass) do open = open or (e["scharf_open_door_" .. d] or 0) > 0.03 end
  dome = approach(dome, open and 1 or 0, dt * (open and 5 or 1.2))
  bootLight = approach(bootLight, (e.scharf_open_boot or 0) > 0.05 and 1 or 0, dt * 6)
  e.scharf_dome, e.scharf_boot_light = dome, bootLight
end

local function warnings(dt, e, level, coolant)
  local on = level >= 2
  if on then checkTime = math.max(checkTime - dt, 0) else checkTime = BULB_CHECK end
  local check = on and checkTime > 0
  local stalled = on and (e.rpm or 0) < 350
  local hot = coolant or 0
  local lit = {
    high = (e.highbeam or 0) > 0, low = (e.lowbeam or 0) > 0, bulb = check,
    temp = check or on and hot > 115,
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

local function updateGFX(dt)
  local e = electrics.values
  moveStick(dt, e)
  moveClock(e)

  turn = approach(turn, (e.signal_right_input or 0) - (e.signal_left_input or 0), dt * 10)
  e.scharf_turn = turn

  key = approach(key, KEY[e.ignitionLevel or 0] or 0, dt * 250)
  e.scharf_key = key

  local coolant = e.watertemp or (engine and engine.thermals and engine.thermals.coolantTemperature)
  local level = e.ignitionLevel or 0
  warnings(dt, e, level, coolant)
  moveSwitches(dt, e, level >= 2)
  moveGlass(dt, e)
  courtesy(dt, e)
  if level < 1 then coolant = 50 end
  temp = approach(temp, math.max(50, math.min(130, coolant or 50)), dt * 40)
  e.scharf_temp = temp

  if wiperMode > 0 or wiperPhase > 0 then      -- always finishes the stroke and parks
    wiperPhase = wiperPhase + dt / WIPER_TIME[math.max(wiperMode, 1)]
    if wiperPhase >= 1 then wiperPhase = wiperMode > 0 and wiperPhase % 1 or 0 end
  end
  e.scharf_wiper = (1 - math.cos(wiperPhase * 2 * math.pi)) / 2
  wiperStalk = approach(wiperStalk, wiperMode / 2, dt * 6)
  e.scharf_wiper_stalk = wiperStalk
end

local function cycleWipers()
  wiperMode = (wiperMode + 1) % 3
  if guihooks then guihooks.message("Wiper: " .. WIPER_NAME[wiperMode], 2, "scharf.wiper") end
end

local function press(name)
  if switches[name] then switches[name] = 1 - switches[name] end
end

-- One press runs the window all the way, the next one stops it or sends it back. The switch springs back.
local function window(name, down)
  if not WINDOW[name] then return end
  local d = name:sub(-2)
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
  if knobStep[name] then knobStep[name] = knobStep[name] % #KNOB_STEP[name] + 1 end
end

local function reset()
  plane, throw, lastGear, kick, turn = 0, 0, 0, 0, 0
  wiperMode, wiperPhase, wiperStalk, key, temp = 0, 0, 0, 0, 50
  for name in pairs(switches) do switches[name] = 0 end
  for name in pairs(knobStep) do knobStep[name] = 1 end
  moving, checkTime, radio, climate = {}, BULB_CHECK, 0, 0
  glass, glassWay, lastWay, dome, bootLight = {fl = 0, fr = 0, rl = 0, rr = 0}, {}, {}, 0, 0
  updateGFX(0)
end

local function init()
  local gearbox = powertrain and powertrain.getDevice("gearbox")
  sequential = gearbox ~= nil and gearbox.type == "sequentialGearbox"
  engine = powertrain and powertrain.getDevice("mainEngine")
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

return M
