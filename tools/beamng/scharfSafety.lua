-- The driver's airbag, the front seat belts and the tape in the radio.
local M = {}
M.type = "auxiliary"

local WINDOW, LIMIT = 0.09, 5.5          -- seconds, metres per second lost in that time: about 25 km/h into a wall
local STAGES = {0.03, 0.17, 0.75}        -- seconds until the next stage: coming out, full, half empty; then it hangs
local BANG, TAPE = "vehicles/ungeist_scharf/sounds/airbag.wav", "vehicles/ungeist_scharf/sounds/cassette.wav"
local BUCKLE = "event:>Vehicle>Interior>Handbrake_Ratchet>Ratchet_07_Button"
local TAPE_VOLUME = 0.55

local past, clock = {}, 0                -- the last tenth of a second: time and speed
local lastPos
local fired, since = false, 0
local buckled = {l = false, r = false}
local sources, node = {}, 0
local tapeOn, tapeRuns, loud = false, false, 0

local function source(file, kind)
  if sources[file] == nil and obj and obj.createSFXSource then
    local ok, made = pcall(obj.createSFXSource, obj, file, kind, "scharfSafety", node)
    sources[file] = ok and made or false
  end
  return sources[file]
end

local function show()
  local stage = 0
  if fired then
    local left = since
    stage = #STAGES + 1
    for i, long in ipairs(STAGES) do
      if left < long then stage = i break end
      left = left - long
    end
  end
  for i = 1, #STAGES + 1 do electrics.values["scharf_bag_" .. i] = i == stage and 1 or 0 end
  for side, on in pairs(buckled) do electrics.values["scharf_belt_" .. side] = on and 1 or 0 end
end

-- A sport wheel has no airbag.
local function hasBag()
  local wheel = v and v.data and v.data.scharfWheel
  return not (type(wheel) == "table" and wheel.airbag == false)
end

local function fire()
  if not hasBag() then return end
  fired, since = true, 0
  local s = source(BANG, "AudioDefault3D")
  if s then
    pcall(obj.setVolume, obj, s, 1)
    pcall(obj.playSFX, obj, s)
  end
end

-- Speed lost forwards. A car that was put somewhere else has not crashed.
local function sense(dt)
  local at, speed, ahead = obj:getPosition(), obj:getVelocity(), obj:getDirectionVector()
  local forward = speed.x * ahead.x + speed.y * ahead.y + speed.z * ahead.z
  if lastPos then
    local x, y, z = at.x - lastPos.x, at.y - lastPos.y, at.z - lastPos.z
    local most = math.sqrt(speed.x ^ 2 + speed.y ^ 2 + speed.z ^ 2)
    for _, p in ipairs(past) do most = math.max(most, math.abs(p[2])) end
    if math.sqrt(x * x + y * y + z * z) > most * dt * 1.5 + 0.6 then past = {} end
  end
  lastPos = {x = at.x, y = at.y, z = at.z}
  clock = clock + dt
  past[#past + 1] = {clock, forward}
  while #past > 2 and clock - past[2][1] >= WINDOW do table.remove(past, 1) end
  local first = past[1]
  -- Long frames see a longer stretch: ask for the same braking.
  local limit = LIMIT * math.max(1, (clock - first[1]) / WINDOW)
  if first[2] - forward > limit and (electrics.values.ignitionLevel or 0) >= 1 then fire() end
end

local function playTape(dt)
  local want = tapeOn and (electrics.values.scharf_radio or 0) > 0.5
  if want and not tapeRuns then
    local s = source(TAPE, "AudioDefaultLoop3D")
    if s then pcall(obj.playSFX, obj, s) end
    tapeRuns = true
  end
  if not tapeRuns then return end
  loud = want and math.min(1, loud + dt * 4) or math.max(0, loud - dt * 4)
  local s = sources[TAPE]
  if s then pcall(obj.setVolume, obj, s, loud * TAPE_VOLUME) end
  if loud == 0 and not want then
    if s then pcall(obj.stopSFX, obj, s) end
    tapeRuns = false
  end
end

local function updateGFX(dt)
  if fired then
    if since < 5 then since = since + dt end
  else
    pcall(sense, dt)
  end
  playTape(dt)
  show()
end

local function belt(side)
  if buckled[side] == nil then return end
  buckled[side] = not buckled[side]
  if sounds and sounds.playSoundOnceFollowNode then pcall(sounds.playSoundOnceFollowNode, BUCKLE, node, 0.7) end
end

-- Both at once, for a key: buckled up unless everyone already is.
local function belts()
  local on = not (buckled.l and buckled.r)
  for side, now in pairs(buckled) do
    if now ~= on then belt(side) end
  end
end

local function tape()
  tapeOn = not tapeOn
  if sounds and sounds.playSoundOnceFollowNode then pcall(sounds.playSoundOnceFollowNode, BUCKLE, node, 0.4) end
  if guihooks then guihooks.message("Cassette: " .. (tapeOn and "on" or "off"), 2, "scharf.tape") end
end

-- Belts and tape stay as they were: resetting the car does not make anyone get out.
local function reset()
  past, clock, lastPos = {}, 0, nil
  fired, since = false, 0
  show()
end

local function init()
  for _, n in pairs(v and v.data and v.data.nodes or {}) do
    if (n.name or ""):find("^scharf_hazard_%w+_0$") then node = n.cid end
  end
  reset()
end

M.init = init
M.reset = reset
M.updateGFX = updateGFX
M.belt = belt
M.belts = belts
M.tape = tape

return M
