-- Opens and closes doors, bonnet and boot. Every panel is held by six actuators;
-- their lengths follow the panel's swing exactly: length² = a + b cos + c sin.
-- An open door is let go: it hangs on its hinges, swings with the car and falls shut by itself.
local M = {}
M.type = "auxiliary"

--PANELS--
local SOUND = {
  door = {"vehicles/ungeist_scharf/sounds/door_open.wav", "vehicles/ungeist_scharf/sounds/door_close.wav"},      -- our own: the game has no fitting event
  bonnet = {"event:>Vehicle>Latches>Hood>90s_01_open_hood", "event:>Vehicle>Latches>Hood>90s_01_close"},
  boot = {"event:>Vehicle>Latches>Trunk>90s_01_open", "event:>Vehicle>Latches>Trunk>90s_01_close"},
}
local own, DOOR_LOUD = {}, 1.0            -- sources made for our own sounds
local nodeOf = {}                        -- where each panel's latch is
local state = {}
local frame = {}                         -- the nodes a panel is made of, with their distances when new
local grip = {}                          -- the beams that hold a panel: actuators and friction
local root = {}                          -- a beam of each door's hinges, to see whether the door is still on them
local TORN = 1.5                         -- a hinge beam this much longer than new is gone
local struts = {}                        -- the two ends of a gas strut
local STUCK = {door = 0.09, lid = 0.14}  -- metres of bending
local FREE = 0.10                        -- of the actuators' damping is left in a door that hangs free
local GRASP = 0.35                       -- seconds until a door that hung free is held again
local MOVE, EASE = 0.28, 0.12             -- while a panel moves: the actuators' stiffness, and the friction that is left. A slow computer moves them in jumps
local SLOW = 1 / 30                      -- seconds: a longer frame does not make a longer jump
local CATCH, AWAY = 4, 12                -- degrees: a free door latches below this, once it has been further open than that

local function approach(value, target, step)
  if value < target then return math.min(value + step, target) end
  return math.max(value - step, target)
end

-- Sounds are an extra: nothing else may stop because the game does not know one.
local function sound(name, closing)
  if not (obj and sounds and sounds.playSoundOnceFollowNode) then return end
  local pair = SOUND[name] or SOUND.door
  if pair == SOUND.door then
    local key = name .. (closing and "2" or "1")
    if own[key] == nil and obj.createSFXSource then
      local ok, made = pcall(obj.createSFXSource, obj, pair[closing and 2 or 1], "AudioDefault3D", "scharf" .. key, nodeOf[name] or 0)
      own[key] = ok and made or false
    end
    if own[key] then
      pcall(obj.setVolume, obj, own[key], DOOR_LOUD)
      pcall(obj.stopSFX, obj, own[key])
      pcall(obj.playSFX, obj, own[key])
    end
    return
  end
  pcall(sounds.playSoundOnceFollowNode, pair[closing and 2 or 1], nodeOf[name] or 0, 1)
end

local function apart(a, b)
  local p, q = obj:getNodePosition(a), obj:getNodePosition(b)
  return math.sqrt((p.x - q.x) ^ 2 + (p.y - q.y) ^ 2 + (p.z - q.z) ^ 2)
end

local function swing(p, now) return p.angle * now * now * (3 - 2 * now) end      -- slow at both ends

local function stretch(h, degrees)
  return math.sqrt(math.max(h[2] + h[3] * math.cos(math.rad(degrees)) + h[4] * math.sin(math.rad(degrees)), 0)) - 1
end

local function place(name, p)
  local now = state[name].now
  for _, h in ipairs(p) do
    local long = now == 0 and 0 or stretch(h, swing(p, now))
    electrics.values[h[1]] = long >= 0 and long / h[5] or long / h[6]
  end
  electrics.values["scharf_open_" .. name] = now
end

-- How firmly a door is held: 1 by its latch, 0 by nothing but the hinges.
local function hold(name, much)
  local g, s = grip[name], state[name]
  if not g or s.held == much then return end
  s.held, s.free = much, much < 1
  for _, b in ipairs(g) do
    obj:setBeamSpringDamp(b.cid, b.spring * much, b.damp * (b.spring > 0 and math.max(much, FREE) or much), -1, -1)
  end
end

-- On the way the actuators give a little, so that no jump of theirs can tear the latch.
local function moving(name, on)
  local g, s = grip[name], state[name]
  if not g or s.moving == on then return end
  s.moving = on
  for _, b in ipairs(g) do
    obj:setBeamSpringDamp(b.cid, b.spring * (on and MOVE or 1), b.damp * (on and (b.spring > 0 and 1 or EASE) or 1), -1, -1)
  end
end

-- How far a free door stands open, in degrees, from the length of its first actuator.
local function angle(name, p)
  local b = grip[name][1]
  local long, lo, hi = apart(b.id1, b.id2) / b.rest - 1, 0, p.angle
  for _ = 1, 16 do
    local mid = (lo + hi) / 2
    if stretch(p[1], mid) < long then lo = mid else hi = mid end
  end
  return lo
end

-- The actuators follow a free door, so that they fit when they take hold of it again.
local function follow(name, p, degrees)
  local lo, hi = 0, 1
  for _ = 1, 16 do
    local mid = (lo + hi) / 2
    if swing(p, mid) < degrees then lo = mid else hi = mid end
  end
  state[name].now = math.max(lo, 0.001)
  place(name, p)
end

local function updateGFX(dt)
  for name, p in pairs(PANELS) do
    local s = state[name]
    if s.free then
      local ok, at = pcall(angle, name, p)
      if ok then
        follow(name, p, at)
        s.away = s.away or at > AWAY
        if s.away and at < CATCH then s.target = 0 end
        if s.target == 0 then
          hold(name, math.min(MOVE, s.held + dt * MOVE / GRASP))
          if s.held >= MOVE then s.free, s.held = false, 1; moving(name, true) end
        end
      else
        hold(name, 1)
      end
    elseif s.now ~= s.target then
      if s.now == 0 then sound(name, false) end
      pcall(moving, name, true)
      s.now = approach(s.now, s.target, math.min(dt, SLOW) / p.time)
      if s.now == 0 then sound(name, true) end
      place(name, p)
      if s.now == s.target then pcall(moving, name, false) end
      if s.now == 1 and name:find("^door") then
        s.away = false
        pcall(hold, name, 0)
      end
    end
    -- A door torn off its hinges does not go on hanging by its latch.
    if root[name] and not s.torn then
      local ok, long = pcall(apart, root[name].id1, root[name].id2)
      if ok and long > root[name].rest * TORN then
        s.torn = true
        for _, b in ipairs(grip[name] or {}) do pcall(function() obj:breakBeam(b.cid) end) end
      end
    end
    -- A strut without its panel, or pulled out too far, is gone.
    if p.strut and struts[name] and electrics.values["scharf_gone_" .. name] ~= 1 then
      local ok, long = pcall(apart, struts[name][1], struts[name][2])
      if ok and long > p.strut[2] * 1.07 then electrics.values["scharf_gone_" .. name] = 1 end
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
  if not s or s.torn then return end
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
    if state[name] and state[name].free then pcall(hold, name, 1) end
    if state[name] and state[name].moving then pcall(moving, name, false) end
    state[name] = {now = 0, target = 0, free = false, held = 1}
    electrics.values["scharf_gone_" .. name] = 0
    place(name, p)
  end
end

local function far(a, b) return math.sqrt((a.pos.x - b.pos.x) ^ 2 + (a.pos.y - b.pos.y) ^ 2 + (a.pos.z - b.pos.z) ^ 2) end

local SALOON = PANELS.boot
local function init()
  local nodes = v and v.data and v.data.nodes or {}
  PANELS.boot = SALOON
  for _, n in pairs(nodes) do
    if n.name == "scharf_tail_ra0r" then PANELS.boot = TAILGATE.boot end      -- the estate
  end
  local names, byCid = {}, {}
  frame, grip, struts, root = {}, {}, {}, {}
  for name in pairs(PANELS) do names["scharf_" .. name .. "_h"] = name end
  for _, n in pairs(nodes) do
    if n.cid then byCid[n.cid] = n end
    if names[n.name] then nodeOf[names[n.name]] = n.cid end
    local panel = n.pos and (n.name or ""):match("^scharf_([%w_]+)_%a$")
    if panel and PANELS[panel] then
      local set = frame[panel] or {}
      local a = {cid = n.cid, pos = n.pos, rest = {}}
      for j, b in ipairs(set) do a.rest[j] = far(a, b) end
      set[#set + 1], frame[panel] = a, set
    end
    local lid, what = (n.name or ""):match("^scharf_strut_(%a+)_l_(%a+)_.*_0$")
    if lid and PANELS[lid] then
      struts[lid] = struts[lid] or {}
      struts[lid][what == "tube" and 1 or 2] = n.cid
    end
  end
  for name, pair in pairs(struts) do if not (pair[1] and pair[2]) then struts[name] = nil end end
  -- The beams that hold a door. If they are not where they should be, doors are simply held open as before.
  pcall(function()
    local found = {}
    local all, known = {}, {}
    for _, b in pairs(v.data.beams or {}) do all[#all + 1] = b end
    for _, h in pairs(v.data.hydros or {}) do if type(h.beam) == "table" then all[#all + 1] = h.beam end end
    for _, b in ipairs(all) do
      local hung = type(b.breakGroup) == "string" and b.breakGroup:match("^scharf_(door_%a+)_x$")
      if hung and PANELS[hung] and byCid[b.id1] and byCid[b.id2] and (tonumber(b.beamSpring) or 0) > 150000 then
        local long = far(byCid[b.id1], byCid[b.id2])
        if not root[hung] or long < root[hung].rest then root[hung] = {id1 = b.id1, id2 = b.id2, rest = long} end
      end
      local name = type(b.breakGroup) == "string" and b.breakGroup:match("^scharf_([%w_]+)_latch$")
      if name and PANELS[name] and b.cid and not known[b.cid] and byCid[b.id1] and byCid[b.id2] then
        known[b.cid] = true
        found[name] = found[name] or {}
        table.insert(found[name], {cid = b.cid, id1 = b.id1, id2 = b.id2, spring = tonumber(b.beamSpring) or 0, damp = tonumber(b.beamDamp) or 0, rest = far(byCid[b.id1], byCid[b.id2])})
      end
    end
    for name, set in pairs(found) do
      table.sort(set, function(a, b) return a.spring > b.spring or a.spring == b.spring and a.cid < b.cid end)
      local strong = 0
      for _, b in ipairs(set) do if b.spring > 0 then strong = strong + 1 end end
      if strong == #PANELS[name] and obj.setBeamSpringDamp then grip[name] = set end
    end
  end)
  reset()
end

M.init = init
M.reset = reset
M.updateGFX = updateGFX
M.toggle = toggle
M.toggleAll = toggleAll

return M
