-- The front seat belts, the tape in the radio, the glow of hot brake discs.
local M = {}
M.type = "auxiliary"

local TAPES = {
--TAPES--
}
local SONG = "vehicles/ungeist_scharf/sounds/tape_%s_%d.wav"
local BUCKLE = "event:>Vehicle>Interior>Handbrake_Ratchet>Ratchet_07_Button"
local TAPE_VOLUME = 1.5

local buckled = {l = false, r = false}
local sources, node = {}, 0
local tapeName, track, playing, loud = "ungeist", 0, nil, 0
local GLOW_FROM, GLOW_TO = 480, 780                          -- degrees: dull red in the dark, bright orange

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
  local want = track > 0 and (electrics.values.scharf_radio or 0) > 0.5 and SONG:format(tapeName, track) or nil
  if playing and playing ~= want then                       -- the song before fades out first
    loud = math.max(0, loud - dt * 5)
    local s = sources[playing]
    if s then pcall(obj.setVolume, obj, s, loud * TAPE_VOLUME) end
    if loud == 0 then
      if s then pcall(obj.stopSFX, obj, s) end
      playing = nil
    end
  elseif want and not playing then
    local s = source(want, "AudioDefaultLoop3D")
    if s then pcall(obj.playSFX, obj, s) end
    playing, loud = want, 0
  elseif playing and loud < 1 then
    loud = math.min(1, loud + dt * 4)
    local s = sources[playing]
    if s then pcall(obj.setVolume, obj, s, loud * TAPE_VOLUME) end
  end
end

local function glow()
  local hot = {F = 0, R = 0}
  for _, w in pairs(wheels and wheels.wheels or {}) do
    local axle = (w.name or ""):sub(1, 1)
    if hot[axle] then hot[axle] = math.max(hot[axle], tonumber(w.brakeSurfaceTemperature) or 0) end
  end
  for axle, t in pairs(hot) do
    local g = math.min(1, math.max(0, (t - GLOW_FROM) / (GLOW_TO - GLOW_FROM)))
    electrics.values["scharf_hot_" .. axle] = g * g
  end
end

local function updateGFX(dt)
  playTape(dt)
  glow()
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

-- Every press goes one song on; after the last one the tape is off.
local function tape()
  local songs = TAPES[tapeName]
  track = (track + 1) % (#songs + 1)
  if sounds and sounds.playSoundOnceFollowNode then pcall(sounds.playSoundOnceFollowNode, BUCKLE, node, 0.4) end
  if guihooks then
    local off = (electrics.values.scharf_radio or 0) <= 0.5 and " (the radio is off)" or ""
    guihooks.message(track == 0 and "Cassette off" or ("Cassette: " .. songs[track] .. off), 3, "scharf.tape")
  end
end

-- Belts and tape stay as they were: resetting the car does not make anyone get out.
local function reset()
  show()
end

local function init()
  for _, n in pairs(v and v.data and v.data.nodes or {}) do
    if (n.name or ""):find("^scharf_hazard_%w+_0$") then node = n.cid end
  end
  local set = v and v.data and v.data.scharfTape and v.data.scharfTape.songs
  if TAPES[set] then tapeName = set end
  reset()
end

M.init = init
M.reset = reset
M.updateGFX = updateGFX
M.belt = belt
M.belts = belts
M.tape = tape

return M
