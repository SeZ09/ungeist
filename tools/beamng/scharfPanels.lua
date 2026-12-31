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
local frame = {}                         -- the nodes a panel is made of, with their distances when new
local STUCK = {door = 0.09, lid = 0.14}  -- metres of bending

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

-- A panel that is bent too far sticks in its frame.
local function jammed(name)
  local set = frame[name]
  if not set then return false end
  local ok, much = pcall(function()
    local worst = 0
    for i, a in ipairs(set) do
      a.now = obj:getNodePosition(a.cid)
      for j = 1, i - 1 do
        local b = set[j].now
        worst = math.max(worst, math.abs(math.sqrt((a.now.x - b.x) ^ 2 + (a.now.y - b.y) ^ 2 + (a.now.z - b.z) ^ 2) - a.rest[j]))
      end
    end
    return worst
  end)
  return ok and much > (name:find("^door") and STUCK.door or STUCK.lid)
end

local function open(name)
  if state[name].target == 0 and jammed(name) then
    if sounds and sounds.playSoundOnceFollowNode then
      pcall(sounds.playSoundOnceFollowNode, "event:>Vehicle>Interior>Handbrake_Ratchet>Ratchet_07_Thump", nodeOf[name] or 0, 0.8)
    end
    if guihooks then guihooks.message((name:find("^door") and "Door" or name == "boot" and "Boot" or "Bonnet") .. " jammed", 2, "scharf.jam") end
    return
  end
  state[name].target = 1
end

local function toggle(name)
  local s = state[name]
  if not s then return end
  if s.target == 1 then s.target = 0 else open(name) end
end

-- Closes everything if anything is open, otherwise opens it.
local function toggleAll()
  local anyOpen = false
  for _, s in pairs(state) do anyOpen = anyOpen or s.target == 1 end
  for name, s in pairs(state) do if anyOpen then s.target = 0 else open(name) end end
end

local function reset()
  for name, p in pairs(PANELS) do
    state[name] = {now = 0, target = 0}
    place(name, p)
  end
end

local SALOON = PANELS.boot
local function init()
  PANELS.boot = SALOON
  for _, n in pairs(v and v.data and v.data.nodes or {}) do
    if n.name == "scharf_tail_ra0r" then PANELS.boot = TAILGATE.boot end      -- the estate
  end
  local names = {}
  frame = {}
  for name in pairs(PANELS) do names["scharf_" .. name .. "_h"] = name end
  for _, n in pairs(v and v.data and v.data.nodes or {}) do
    if names[n.name] then nodeOf[names[n.name]] = n.cid end
    local panel = n.pos and (n.name or ""):match("^scharf_([%w_]+)_%a$")
    if panel and PANELS[panel] then
      local set = frame[panel] or {}
      local a = {cid = n.cid, x = n.pos.x, y = n.pos.y, z = n.pos.z, rest = {}}
      for j, b in ipairs(set) do a.rest[j] = math.sqrt((a.x - b.x) ^ 2 + (a.y - b.y) ^ 2 + (a.z - b.z) ^ 2) end
      set[#set + 1], frame[panel] = a, set
    end
  end
  reset()
end

M.init = init
M.reset = reset
M.updateGFX = updateGFX
M.toggle = toggle
M.toggleAll = toggleAll

return M
