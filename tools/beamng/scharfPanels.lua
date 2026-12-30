-- Opens and closes doors, bonnet and boot. Every panel is held by six actuators;
-- their lengths follow the panel's swing exactly: length² = a + b cos + c sin.
local M = {}
M.type = "auxiliary"

--PANELS--
local state = {}

local function approach(value, target, step)
  if value < target then return math.min(value + step, target) end
  return math.max(value - step, target)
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
  electrics.values["scharf_open_" .. name] = s.now
end

local function updateGFX(dt)
  for name, p in pairs(PANELS) do
    local s = state[name]
    if s.now ~= s.target then
      s.now = approach(s.now, s.target, dt / p.time)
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

M.init = reset
M.reset = reset
M.updateGFX = updateGFX
M.toggle = toggle
M.toggleAll = toggleAll

return M
