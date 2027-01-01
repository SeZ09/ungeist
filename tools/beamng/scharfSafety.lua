-- The front seat belts and the tape in the radio.
local M = {}
M.type = "auxiliary"

local TAPE = "vehicles/ungeist_scharf/sounds/cassette.wav"
local BUCKLE = "event:>Vehicle>Interior>Handbrake_Ratchet>Ratchet_07_Button"
local TAPE_VOLUME = 0.55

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
  for side, on in pairs(buckled) do electrics.values["scharf_belt_" .. side] = on and 1 or 0 end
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
