-- Taxi, police and driving school: the lit roof sign, the taximeter, the blue beacon and its two-tone horn.
-- Comes with the parts that need it.
local M = {}
M.type = "auxiliary"

local STATES = {"free", "hired", "pay"}
local MESSAGE = {free = "Taximeter: free", hired = "Taximeter: running", pay = "Taximeter: to pay"}
local START_FARE, PER_KM, PER_MINUTE, STEP = 3.20, 1.30, 0.45, 0.10    -- DM, 1982
local BEACON_SPEED, LIGHTS = 740, 6                                    -- degrees per second
local HORN = "vehicles/ungeist_scharf/sounds/twotone.wav"

local state, fare, shown, flag = 1, 0, {0, 0, 0}, 0
local angle, glow = 0, 0
local hasMeter, hasBeacon = false, false
local horn, hornOn, node = nil, false, 0
local signOn, sign = true, 0

local function approach(value, target, step)
  if value < target then return math.min(value + step, target) end
  return math.max(value - step, target)
end

local function siren(on)
  if on == hornOn then return end
  hornOn = on
  if not horn and on and obj and obj.createSFXSource then
    local ok, made = pcall(obj.createSFXSource, obj, HORN, "AudioDefaultLoop3D", "scharfTwoTone", node)
    horn = ok and made or nil
  end
  if horn and obj then
    if on then pcall(obj.playSFX, obj, horn) else pcall(obj.stopSFX, obj, horn) end
  end
end

local function meter(dt, e)
  local name = STATES[state]
  if name == "hired" then
    -- The clock counts while the car stands, the road while it moves.
    local speed = math.abs(e.wheelspeed or 0)
    fare = fare + math.max(speed / 1000 * PER_KM, PER_MINUTE / 60) * dt
  end
  local tens = name == "free" and 0 or math.floor((START_FARE + fare) / STEP + 1e-6)
  for i = 1, 3 do
    local digit = math.floor(tens / 10 ^ (3 - i)) % 10
    local gap = (digit - shown[i]) % 10
    if gap > 0.001 then                  -- always onwards, the way the wheels turn
      local step = math.min(gap, dt * math.max(4, gap * 6))
      shown[i] = (shown[i] + step) % 10
      if gap - step < 0.002 then shown[i] = digit end
    end
    e["scharf_fare_" .. (i - 1)] = shown[i]
  end
  flag = approach(flag, name == "free" and 0 or 1, dt * 3)
  e.scharf_flag = flag
end

local function beacon(dt, e)
  local bar = e.lightbar or 0
  glow = approach(glow, bar > 0 and 1 or 0, dt * 5)
  if glow > 0 then angle = (angle + BEACON_SPEED * dt * glow) % 360 end
  e.scharf_beacon, e.scharf_beacon_glow = angle, glow
  for i = 0, LIGHTS - 1 do
    local c = math.cos(math.rad(angle - i * 360 / LIGHTS))
    e["scharf_beacon_" .. i] = c > 0 and glow * c ^ 6 or 0
  end
  siren(bar >= 2)
end

local function updateGFX(dt)
  local e = electrics.values
  if hasMeter then meter(dt, e) end
  if hasBeacon then beacon(dt, e) end
  local on = signOn and (e.ignitionLevel or 0) >= 1 and (not hasMeter or STATES[state] == "free")
  sign = approach(sign, on and 1 or 0, dt * 6)
  e.scharf_sign = sign
end

-- Free, running, to pay, free again.
local function nextFare()
  if not hasMeter then return end
  state = state % #STATES + 1
  if STATES[state] == "hired" then fare = 0 end
  if sounds and sounds.playSoundOnceFollowNode then
    pcall(sounds.playSoundOnceFollowNode, "event:>Vehicle>Interior>Handbrake_Ratchet>Ratchet_07_Thump", node, 0.4)
  end
  if guihooks then
    local text = MESSAGE[STATES[state]]
    if STATES[state] == "pay" then text = string.format("%s, %.2f DM", text, math.floor((START_FARE + fare) / STEP + 1e-6) * STEP) end
    guihooks.message(text, 3, "scharf.taximeter")
  end
end

local function toggleSign()
  signOn = not signOn
end

local function reset()
  state, fare, shown, flag, angle, glow, sign = 1, 0, {0, 0, 0}, 0, 0, 0, 0
  siren(false)
  updateGFX(0)
end

local function init()
  hasMeter, hasBeacon = false, false
  for _, n in pairs(v and v.data and v.data.nodes or {}) do
    local name = n.name or ""
    if name:find("^scharf_fare_") then hasMeter, node = true, n.cid end
    if name:find("^scharf_beacon_") then hasBeacon, node = true, n.cid end
  end
  reset()
end

M.init = init
M.reset = reset
M.updateGFX = updateGFX
M.nextFare = nextFare
M.toggleSign = toggleSign

return M
