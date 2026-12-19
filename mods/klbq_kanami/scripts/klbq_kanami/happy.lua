local M = {}
local cached, world
local function matches(id, info)
    id = tostring(id):gsub("^workshop%-","")
    if id=="2886753796" or id=="3442966746" then return true end
    if not info or info.client_only_mod then return false end
    local name = (info.name or ""):lower():gsub("%s","")
    if name:find("为爽而虐",1,true) or name:find("為爽而虐",1,true)
        or name:find("happy/shadowworld",1,true) or name:find("dstpatchforhappy",1,true) then return true end
    local shadow, happy = false, false
    for _,tag in pairs(info.server_filter_tags or {}) do
        if tag=="为爽而虐" then return true end
        if tag=="HappyPatch" then happy=true end
        if tag=="ShadowWorld" or tag=="暗影世界" then shadow=true end
    end
    for _,v in pairs(info.configuration_options or {}) do
        if v.name=="Boulderbough" and (shadow or happy or name:find("神秘版",1,true)) then return true end
    end
    return shadow and happy
end

function M.Active()
    if not (ModManager and ModManager.GetEnabledServerModNames) then return false end
    if world~=TheWorld or cached==nil then
        world, cached = TheWorld, false
        for _,id in pairs(ModManager:GetEnabledServerModNames()) do
            if matches(id,KnownModIndex and KnownModIndex:GetModInfo(id)) then cached=true break end
        end
    end
    return cached
end

local function protected(inst)
    local map = TheWorld.Map
    return require("klbq_kanami/regions").IsImprintTile(map,map:GetTileCoordsAtPoint(inst.Transform:GetWorldPosition()))
end

-- Both known editions capture the previous callback. Only bypass their own
-- wrapper, leaving the native work transitions and other tiles untouched.
local function previous(fn, key)
    if not fn then return end
    local source=debug.getinfo(fn,"S").source:gsub("\\","/")
    local old, smash
    for i=1,64 do
        local n,v=debug.getupvalue(fn,i)
        if not n then break end
        if n==key then old=v end
        if n=="smashSurroundingItems" then smash=true end
    end
    if type(old)=="function" and (smash or source:match("food/plant%.lua$") or
        source:match("food/farming_plants%.lua$")) then return old end
end

local function guard(work, field, key)
    local fn=work[field]
    local old=previous(fn,key)
    if old then
        work[field]=function(target,...)
            if protected(target) then return old(target,...) end
            return fn(target,...)
        end
    end
end

local function tree(inst)
    if not TheWorld.ismastersim or not M.Active() then return end
    local loot=inst.components.lootdropper
    local generate=loot.GenerateLoot
    loot.GenerateLoot=function(self,...)
        local list=generate(self,...)
        local name=self.chanceloottable
        if (name=="tree_rock1_mine" or name=="tree_rock1_mine_break") and protected(inst) then
            for _,v in ipairs(list) do if v=="tree_rock_seed" then return list end end
            list[#list+1]="tree_rock_seed"
        end
        return list
    end
    -- Rework installs on the next tick. 'worked' also covers loading and
    -- replacement of the workable when the trunk turns into a boulder.
    inst:ListenForEvent("worked",function()
        local w=inst.components.workable
        if w then
            guard(w,"onwork","oldonwork")
            guard(w,"onfinish","oldOnChopDown")
        end
    end)
    local w=inst.components.workable
    if w and w.ShouldRecoil then
        local recoil=w.ShouldRecoil
        w.ShouldRecoil=function(self,worker,tool,numworks)
            if self.tough and self.workleft==1 and protected(inst) then return false,numworks end
            return recoil(self,worker,tool,numworks)
        end
    end
end

local function refresh(inst)
    local timer=inst.components.timer
    local left=timer:GetTimeLeft("grow")
    if not left then return end
    local active=protected(inst)
    -- Original HappyPatch uses the tag for the fertilizer prompt and the
    -- field for paid fertilization. Never write the paid flag into a save.
    if active and not inst:HasTag("been_fertilized2hm") then
        inst:AddTag("been_fertilized2hm")
        inst._klbq_fertilizer_tag=true
    elseif not active and inst._klbq_fertilizer_tag then
        if not inst.been_fertilized2hm then inst:RemoveTag("been_fertilized2hm") end
        inst._klbq_fertilizer_tag=nil
    end
    local base=inst.growtimes.base
    local desired=active and 4*TUNING.DAY_TIME_DEFAULT or base
    local previousbase=inst._klbq_growbase or base
    local state=timer.timers.grow
    if previousbase~=desired and state.initial_time and state.initial_time>0 then
        local total=math.max(1,state.initial_time+desired-previousbase)
        timer:SetTimeLeft("grow",left*total/state.initial_time)
        state.initial_time=total
    end
    inst._klbq_growbase=desired
    if active and timer:IsPaused("grow") and not inst.been_fertilized2hm then
        inst._klbq_unpaused=true
        timer:ResumeTimer("grow")
    elseif not active and inst._klbq_unpaused then
        if not inst.been_fertilized2hm then timer:PauseTimer("grow") end
        inst._klbq_unpaused=nil
    end
end

local function sapling(inst)
    if not TheWorld.ismastersim or not M.Active() then return end
    local save,load=inst.OnSave,inst.OnLoad
    inst.OnSave=function(self,data,...)
        data.klbq_growbase,data.klbq_unpaused=self._klbq_growbase,self._klbq_unpaused
        if save then return save(self,data,...) end
    end
    inst.OnLoad=function(self,data,...)
        self._klbq_growbase=data and data.klbq_growbase
        self._klbq_unpaused=data and data.klbq_unpaused
        if load then return load(self,data,...) end
    end
    inst:DoPeriodicTask(3,refresh,0)
end

function M.Install(env)
    env.AddPrefabPostInit("tree_rock_sapling",sapling)
    for _,id in ipairs({"tree_rock","tree_rock1","tree_rock2","tree_rock1_short","tree_rock2_short",
        "tree_rock1_normal","tree_rock2_normal"}) do env.AddPrefabPostInit(id,tree) end
end
return M
