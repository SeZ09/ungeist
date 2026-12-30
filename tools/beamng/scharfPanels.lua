-- Opens and closes doors, bonnet and boot. Every panel is held by six actuators;
-- their lengths follow the panel's swing exactly: length² = a + b cos + c sin.
local M = {}
M.type = "auxiliary"

--PANELS--
local SOUND = {
  door = {"event:>Vehicle>Latches>Door>80s_open", "event:>Vehicle>Latches>Door>80s_close"},
  bonnet = {"event:>Vehicle>Latches>Hood>90s_01_open_hood", "event:>Vehicle>Latches>Hood>90s_01_close"},
  boot = {"event:>Vehicle>Latches>Trunk>90s_01_open", "event:>Vehicle>Latches>Trunk>90s_01_close"},
}
local nodeOf = {}                        -- where each panel's latch is
local state = {}

local function approach(value, target, step)
  if value < target then return math.min(value + step, target) end
  return math.max(value - step, target)
end

-- Sounds are an extra: nothing else may stop because the game does not know one.
local function sound(name, closing)
  if not (sounds and sounds.playSoundOnceFollowNode) then return end
  local pair = SOUND[name] or SOUND.door
  pcall(sounds.playSoundOnceFollowNode, pair[closing and 2 or 1], nodeOf[name] or 0, 1)
end

-- A gas strut is a tube that turns on the body and a rod that turns on the panel.
local atan2 = math.atan2 or math.atan
local function strut(name, t, swing)
  local a = math.rad(swing * t[5])
  local y = t[3] * math.cos(a) - t[4] * math.sin(a)
  local z = t[3] * math.sin(a) + t[4] * math.cos(a)
  local turn = math.deg(atan2(z - t[2], y - t[1]) - atan2(t[4] - t[2], t[3] - t[1]))
  turn = (turn + 180) % 360 - 180
  electrics.values["scharf_strut_" .. name .. "_tube"] = turn
  electrics.values["scharf_strut_" .. name .. "_rod"] = turn - swing * t[5]
end

local function place(name, p)
  local s = state[name]
  local swing = p.angle * s.now * s.now * (3 - 2 * s.now)      -- slow at both ends
  local cos, sin = math.cos(math.rad(swing)), math.sin(math.rad(swing))
  for _, h in ipairs(p) do
    local stretch = math.sqrt(math.max(h[2] + h[3] * cos + h[4] * sin, 0)) - 1
    if s.now == 0 then stretch = 0 end
    electrics.values[h[1]] = stretch >= 0 and stretch / h[5] or stretch / h[6]
  end
  if p.strut then strut(name, p.strut, swing) end
  electrics.values["scharf_open_" .. name] = s.now
end

local function updateGFX(dt)
  for name, p in pairs(PANELS) do
    local s = state[name]
    if s.now ~= s.target then
      if s.now == 0 then sound(name, false) end
      s.now = approach(s.now, s.target, dt / p.time)
      if s.now == 0 then sound(name, true) end
      place(name, p)
    end
  end
end

local function toggle(name)
  local s = state[name]
  if s then s.target = 1 - s.target end
end

-- Closes everything if anything is open, otherwise opens it.
local function toggleAll()
  local open = false
  for _, s in pairs(state) do open = open or s.target == 1 end
  for _, s in pairs(state) do s.target = open and 0 or 1 end
end

local function reset()
  for name, p in pairs(PANELS) do
    state[name] = {now = 0, target = 0}
    place(name, p)
  end
end

local function init()
  local names = {}
  for name in pairs(PANELS) do names["scharf_" .. name .. "_h"] = name end
  for _, n in pairs(v and v.data and v.data.nodes or {}) do
    if names[n.name] then nodeOf[names[n.name]] = n.cid end
  end
  reset()
end

M.init = init
M.reset = reset
M.updateGFX = updateGFX
M.toggle = toggle
M.toggleAll = toggleAll

return M
