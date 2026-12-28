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

-- Snapshot the vanilla tables before Happy's SimPostInit mutates them.
-- Only the working tree switches table names, never the shared originals.
local function snapshot()
    local names={}
    for name in pairs(LootTables) do
        if name:match("^tree_rock%d+_") then names[name]="klbq_native_"..name end
    end
    for name,alias in pairs(names) do
        LootTables[alias]=deepcopy(LootTables[name])
    end
    return names
end

local function growth(inst)
    local g=inst.components.growable
    if not g or inst:HasTag("boulder") then return end
    local stage=g.stages[g.stage]
    if not stage or not (stage.processd2hm or stage._hard_food_scaled2hm) then return end
    -- Both Happy editions scale the stage clock and sapling base equally.
    local scale=TUNING.TREE_ROCK.SAPLING_GROW_TIME.base/(4*TUNING.DAY_TIME_DEFAULT)
    local desired=protected(inst) and 1 or scale
    local previous=inst._klbq_stage_scale or scale
    local left=g.pausedremaining or (g.targettime and g.targettime-GetTime())
    if left and left>0 and previous>0 and previous~=desired then
        g:ExtendGrowTime(left*(desired/previous-1))
    end
    inst._klbq_stage_scale=desired
end

local function tree(inst,names)
    -- Capture the callbacks at the end of the game constructor, before
    -- either the canonical or short/normal prefab post-inits can wrap them.
    local w=inst.components.workable
    local work,finish,recoil=w.onwork,w.onfinish,w.ShouldRecoil
    local function dispatch(field,native)
        local current=native
        return function()
            local modified=w[field]
            if modified==current then return end
            current=function(target,...)
                if protected(target) then return native(target,...) end
                if modified then return modified(target,...) end
            end
            w[field]=current
        end
    end
    local onwork,onfinish=dispatch("onwork",work),dispatch("onfinish",finish)
    inst:ListenForEvent("worked",function()
        if inst.components.workable==w then
            onwork()
            onfinish()
        end
    end)
    w.ShouldRecoil=function(self,worker,tool,numworks)
        if self.tough and protected(inst) then return false,numworks end
        return recoil(self,worker,tool,numworks)
    end
    local loot=inst.components.lootdropper
    local generate=loot.GenerateLoot
    loot.GenerateLoot=function(self,...)
        local name=self.chanceloottable
        if not names[name] or not protected(inst) then return generate(self,...) end
        self.chanceloottable=names[name]
        local ok,result=pcall(generate,self,...)
        self.chanceloottable=name
        if not ok then error(result,0) end
        return result
    end
    local save,load=inst.OnSave,inst.OnLoad
    inst.OnSave=function(self,data,...)
        data.klbq_stage_scale=self._klbq_stage_scale
        return save(self,data,...)
    end
    inst.OnLoad=function(self,data,...)
        self._klbq_stage_scale=data and data.klbq_stage_scale
        return load(self,data,...)
    end
    inst:DoTaskInTime(0,growth)
end

local function installTrees(world)
    if not world.ismastersim or not M.Active() then return end
    local names=snapshot()
    for _,id in ipairs({"tree_rock","tree_rock1","tree_rock2","tree_rock1_short","tree_rock2_short",
        "tree_rock1_normal","tree_rock2_normal"}) do
        local prefab=Prefabs[id]
        if prefab then
            local create=prefab.fn
            prefab.fn=function(...)
                local inst=create(...)
                if inst and inst.components.workable then tree(inst,names) end
                return inst
            end
        end
    end
    world:ListenForEvent("onterraform",function(_,data)
        if data.original_tile~=WORLD_TILES.KLBQ_IMPRINT and data.tile~=WORLD_TILES.KLBQ_IMPRINT then return end
        local map=world.Map
        for _,obj in ipairs(map:GetEntitiesOnTileAtPoint(map:GetTileCenterPoint(data.x,data.y))) do
            if obj:HasTag("rock_tree") then growth(obj) end
        end
    end)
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

-- The mining penalty lives on the worker, not the boulder. At this point
-- DST has applied the multiplier and still provides the actual target.
local function player(inst)
    if not TheWorld.ismastersim or not M.Active() then return end
    local wm=inst.components.workmultiplier
    if not wm then return end
    local resolve=wm.ResolveSpecialWorkAmount
    wm.ResolveSpecialWorkAmount=function(self,action,target,tool,amount,recoil)
        if action==ACTIONS.MINE and target and target:HasTag("rock_tree") and protected(target) then
            local list=self.actions[action]
            local factor=list and list:CalculateModifierFromSource(inst,"2hm")
            if factor and factor>0 and factor<1 then amount=amount/factor end
        end
        return resolve(self,action,target,tool,amount,recoil)
    end
end

function M.Install(env)
    env.AddPlayerPostInit(player)
    env.AddPrefabPostInit("tree_rock_sapling",sapling)
    env.AddPrefabPostInit("world",installTrees)
end
return M
