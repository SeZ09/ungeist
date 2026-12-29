-- Moves what BeamNG has no ready-made value for: gear stick, key, stalks,
-- wiper, clock and temperature needle.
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

local function updateGFX(dt)
  local e = electrics.values
  moveStick(dt, e)
  moveClock(e)

  turn = approach(turn, (e.signal_right_input or 0) - (e.signal_left_input or 0), dt * 10)
  e.scharf_turn = turn

  key = approach(key, KEY[e.ignitionLevel or 0] or 0, dt * 250)
  e.scharf_key = key

  local coolant = e.watertemp or (engine and engine.thermals and engine.thermals.coolantTemperature)
  if (e.ignitionLevel or 0) < 1 then coolant = 50 end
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

local function reset()
  plane, throw, lastGear, kick, turn = 0, 0, 0, 0, 0
  wiperMode, wiperPhase, wiperStalk, key, temp = 0, 0, 0, 0, 50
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

return M
