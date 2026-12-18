-- Pure Lua 5.1 rules shared by engine code and executable unit tests.
local M = {}
M.REVIVE_DELAY = 15
M.PASSIVE_COOLDOWN = 1.5
M.PASSIVE_HEALTH_FRACTION = .03
M.Z_SANITY_PER_SECOND = 150 / 60
M.SHOT_COOLDOWN = 1.5
local passive_cap = .10 / 1.5
local damage_cap = .50
local valid_passive_caps = {.10, .20, .30, .40, .50, .60, .70, .80, .90}
local valid_damage_caps = {[0]=true,[.25]=true,[.50]=true,[1]=true,[2]=true,[-1]=true}
local timers = {"passive", "shot", "x", "x_active", "revive", "protect"}
function M.ConfigureGrowth(z_cap, global_cap)
    passive_cap = .10 / 1.5
    for _, cap in ipairs(valid_passive_caps) do
        if cap == z_cap then passive_cap = cap / 1.5; break end
    end
    damage_cap = global_cap == -1 and math.huge or (valid_damage_caps[global_cap] and global_cap or .50)
end
function M.New()
    return { deadlines = {}, dead = false, string = false, zenabled = false, bablo_echo = 0, bablo_damage = 0 }
end
function M.EchoFraction(s) return math.min(M.PASSIVE_HEALTH_FRACTION + (s.bablo_echo or 0) / 100, passive_cap) end
function M.GlobalMultiplier(s) return 1 + math.min((s.bablo_damage or 0) / 100, damage_cap) end
function M.CanGrow(s) return M.EchoFraction(s) < passive_cap or (s.bablo_damage or 0) / 100 < damage_cap end
function M.Grow(s)
    if not M.CanGrow(s) then return false end
    if M.EchoFraction(s) < passive_cap then s.bablo_echo = (s.bablo_echo or 0) + 1 end
    if (s.bablo_damage or 0) / 100 < damage_cap then s.bablo_damage = (s.bablo_damage or 0) + 1 end
    return true
end
function M.Remaining(s, key, now) return math.max(0, (s.deadlines[key] or 0) - now) end
function M.Ready(s, key, now) return M.Remaining(s, key, now) <= 0 end
function M.Start(s, key, now, seconds) s.deadlines[key] = now + seconds end
function M.Cast(s, key, now)
    if s.dead or (key ~= "z" and key ~= "x") then return false end
    if key == "z" then s.zenabled = not s.zenabled; return true end
    if not M.Ready(s,key,now) then return false end
    M.Start(s, key, now, 60)
    M.Start(s, key.."_active", now, 30)
    return true
end
function M.Death(s, now)
    s.dead = true; s.string = false; s.zenabled = false
    s.deadlines.z_active = nil; s.deadlines.x_active = nil; s.deadlines.protect = nil
    M.Start(s, "revive", now, M.REVIVE_DELAY)
end
function M.AutoReviveDue(s, now) return s.dead and s.deadlines.revive ~= nil and M.Ready(s, "revive", now) end
function M.Revive(s, now, automatic)
    s.dead = false; s.deadlines.revive = nil
    if automatic then M.Start(s, "protect", now, 30) else s.deadlines.protect = nil end
end
function M.Save(s, now)
    local data = { version = 3, dead = s.dead, string = s.string, zenabled = s.zenabled,
        bablo_echo = s.bablo_echo, bablo_damage = s.bablo_damage, remaining = {} }
    for _, key in ipairs(timers) do
        if s.deadlines[key] ~= nil then data.remaining[key] = M.Remaining(s, key, now) end
    end
    return data
end
function M.Load(data, now)
    local s = M.New()
    if type(data) ~= "table" then return s end
    s.dead = data.dead == true; s.string = data.string == true and not s.dead
    -- Old timed Z buffs expire during this upgrade instead of becoming an
    -- unexpected permanent sanity drain. New toggle saves retain their state.
    s.zenabled = (data.version == 2 or data.version == 3) and data.zenabled == true and not s.dead
    for _, key in ipairs({"bablo_echo", "bablo_damage"}) do
        local n = data[key]
        if type(n) == "number" and n >= 0 and n < math.huge then s[key] = math.floor(n) end
    end
    for _, key in ipairs(timers) do
        local n = data.remaining and data.remaining[key]
        if type(n) == "number" and n >= 0 and n < 86400 then
            if key == "revive" then n = math.min(n, M.REVIVE_DELAY) end
            M.Start(s,key,now,n)
        end
    end
    return s
end
function M.Speed(existing, string, allied, wet)
    return (existing * 1.5 + (string and .5 or 0) + (allied and .2 or 0)) * (wet and .5 or 1)
end
function M.IsCaveVoid(map,x,y,z)
    return TheWorld.HasTag and TheWorld:HasTag("cave")
        and map:IsInMapBounds(x,y,z) and map:GetTileAtPoint(x,y,z)==WORLD_TILES.IMPASSABLE
end
function M.RefreshCaveCollisionMask(inst,enabled)
    if not enabled or not (TheWorld.HasTag and TheWorld:HasTag("cave")) then return end
    local mem=inst.sg and inst.sg.statemem
    local physics=inst.Physics
    -- Native jumps/teleports/knockbacks temporarily own the mask. Their
    -- cleanup restores character physics, regardless of whether C changed.
    if not (mem and mem.isphysicstoggle) and physics and physics.GetCollisionMask
        and physics:GetCollisionMask()~=COLLISION.GROUND then
        physics:SetCollisionMask(COLLISION.GROUND)
    end
end
function M.ConfigureCaveGlide(loco)
    if not (TheWorld.HasTag and TheWorld:HasTag("cave")) or loco._klbq_caveglide then return end
    loco._klbq_caveglide=true
    local findpath=loco.FindPath
    loco.FindPath=function(self,...)
        local inst=self.inst
        if inst._klbq_string:value() and inst._klbq_waterwalk:value() and self.dest:IsValid() then
            local x,y,z=self.dest:GetPoint()
            if x and TheWorld.Map:IsInMapBounds(x,y,z) then
                -- The cave pathfinder treats gaps as walls even with allowocean.
                -- Let the same collision mask as direct movement guide a point click.
                self:ResetPath()
                self.lastdesttile=nil
                return
            end
        end
        return findpath(self,...)
    end
end
M.DOMAIN_RADIUS = 12
-- Native reticuleaoe idle (AnimState scale1.5) has a four-world-unit radius.
function M.DomainScale() return M.DOMAIN_RADIUS/4 end
local fate_fraction = .03
function M.ConfigureFate(value)
    -- Missing settings in existing worlds and invalid overrides use the default.
    fate_fraction = (value == .03 or value == .05 or value == .1 or value == .2) and value or .03
end
function M.Fate(maxhp, crit, z) return (crit and math.max(300,maxhp*fate_fraction) or 300) * (z and 1.5 or 1) end
function M.Snapshot(base, mult, z) return { power = base * mult, zmult = z and 1.5 or 1 } end
function M.Incoming(amount, string, protected, cause)
    if amount >= 0 then return amount end
    if protected then return 0 end
    local environmental = (cause == "cold" or cause == "hot") and 2 or (cause == "fire" and 1.5 or 1)
    return amount * environmental * (string and .2 or 1)
end
return M
