-- One harvest per activation. Keep native stage, stress and harvest callbacks.
local M = {}
local Rules = require("klbq_kanami/rules")
-- Timer-only seedlings have no component that distinguishes planting from
-- arbitrary mod timers. Only synthesize timerdone for planted_tree.lua.
local TREE_SAPLINGS = {pinecone_sapling=true,lumpy_sapling=true,acorn_sapling=true,
    twiggy_nut_sapling=true,marblebean_sapling=true,moonbutterfly_sapling=true,
    palmcone_sapling=true,tree_rock_sapling=true}
local OTHER_TREES = {marbleshrub=true,tree_rock1=true,tree_rock2=true}
local EXCLUDE = {"INLIMBO","FX","DECOR","burnt","stump","player","_inventoryitem",
    "weed","withered","barren","rotten","monster","hostile","fire","ghost"}
local MATURE = {full=true, mature=true, ripe=true, harvest=true, ready=true, grown=true}
local SPOILED = {rotten=true, rot=true, old=true, dead=true, spoiled=true, withered=true}
local records = setmetatable({}, {__mode="k"})
local function WeakKeys() return setmetatable({}, {__mode="k"}) end
local function Release(owner, plant)
    local record = records[plant]
    if record then
        record.owners[owner] = nil
        if next(record.owners) == nil then records[plant] = nil end
    end
end
function M.Remove(owner)
    local state = owner._klbq_garden
    if state then
        for plant in pairs(state.plants) do Release(owner,plant) end
        owner._klbq_garden = nil
    end
end
local function Soil(plant, watered)
    local manager = TheWorld.components.farming_manager
    local map = TheWorld.Map
    if not manager or not map then return end
    local x,y,z = plant.Transform:GetWorldPosition()
    local tx,tz = map:GetTileCoordsAtPoint(x,y,z)
    local key = tx..":"..tz
    if watered[key] then return end
    watered[key] = true
    manager:AddSoilMoistureAtPoint(x,y,z,100)
end
local function Record(owner, state, plant)
    local record = records[plant]
    if record then
        for source,token in pairs(record.owners) do
            if not source:IsValid() or source._klbq_garden ~= token then record.owners[source] = nil end
        end
        if next(record.owners) == nil then record = nil end
    end
    if not record then
        record = {owners=WeakKeys(),complete=false,nextgrowth=0}
        records[plant] = record
    end
    record.owners[owner] = state
    record.complete = record.complete or state.done[plant] == true
    return record
end
local function Ready(plant)
    local p = plant.components.pickable
    return (p and p.CanBePicked and p:CanBePicked()) or plant:HasTag("readyforharvest")
end

local function LastStage(plant, g, farm)
    local stages = g.stages
    if not stages or #stages == 0 or not g.GetStage or not g.DoGrowth or g.magicgrowable == false then return end
    local magic = plant.components.simplemagicgrower
    if magic and type(magic.last_stage) == "number" then return math.min(#stages, magic.last_stage) end
    if OTHER_TREES[plant.prefab] then return #stages end
    -- Respect explicit harvest stages before any looping or decay stages.
    for i,stage in ipairs(stages) do
        if MATURE[stage.name] then return i end
        if SPOILED[stage.name] then return i-1 end
    end
    if farm or plant.components.pickable or g.magicgrowable then return #stages end
end

local function Advance(plant, g, limit)
    if Ready(plant) or g:GetStage() >= limit then return true end
    local paused = g.IsPaused and g:IsPaused()
    -- DoGrowth accepts a paused timer, but refuses a completely stopped one.
    -- Some crops stop their timer in winter instead of calling Pause.
    local stopped = TheWorld.state.iswinter and not paused and g.IsGrowing
        and not g:IsGrowing() and g.StartGrowing and g.StopGrowing and not plant:HasTag("tree")
    if stopped then g:StartGrowing(1) end
    g:DoGrowth()
    if not plant:IsValid() or plant.components.growable ~= g then return true end
    local done = Ready(plant) or g:GetStage() >= limit
    if stopped and not done then
        g:StopGrowing()
    elseif paused and g:IsGrowing() and not g:IsPaused() and not (done and plant:HasTag("farm_plant")) then
        g:Pause()
    end
    return done
end

local function Regrow(plant, p)
    if p:CanBePicked() then return true end
    if p:CanBeFertilized() then return false end
    -- A paused pickable has no active timer. Regen runs its normal callbacks
    -- without resuming natural regrowth for the remainder of winter.
    if (p.paused or (TheWorld.state.iswinter and not p.task))
        and not p.useexternaltimer and p.baseregentime and p.Regen then
        p.pause_time = nil
        p:Regen()
    else
        local paused = p.paused
        if paused then p:Resume() end
        if not plant:IsValid() then return true end
        p:FinishGrowing()
        if paused and plant:IsValid() and plant.components.pickable == p then p:Pause() end
    end
    return not plant:IsValid() or p:CanBePicked()
end

local function Care(owner, plant, state, current, watered, now)
    local c, prefab = plant.components, plant.prefab
    local p, g, crop, h = c.pickable, c.growable, c.crop, c.harvestable
    local perennial = c.perennialcrop2 or c.perennialcrop
    local sapling = TREE_SAPLINGS[prefab]
    if not (p or g or crop or h or perennial or sapling or c.farmplanttendable) then return end
    if c.inventoryitem or plant:HasTag("weed") or plant:HasTag("withered")
        or plant:HasTag("rotten") or (c.burnable and c.burnable:IsBurning()) then return end
    if p and p.IsBarren and p:IsBarren() then return end
    local farm = plant:HasTag("farm_plant") or c.farmplanttendable or plant.plant_def
    if not (farm or crop or perennial or sapling or OTHER_TREES[prefab] or plant:HasTag("plant")
        or plant:HasTag("tree") or plant:HasTag("bush") or plant:HasTag("silviculture")
        or (c.simplemagicgrower and p)) then return end
    local limit = g and LastStage(plant, g, farm)
    local renewable = p and p.CanBePicked and p.CanBeFertilized and p.FinishGrowing
        and (p.baseregentime or p.useexternaltimer or p.task)
    local magic = g and g.magicgrowable and g.domagicgrowthfn and g.DoMagicGrowth
    if not (sapling or limit or crop or renewable or h or farm or perennial or magic) then return end

    local lineage = plant._klbq_farm_root or plant
    current[lineage] = true
    local record = Record(owner,state,lineage)
    if farm then
        Soil(plant,watered)
        if c.farmplanttendable then c.farmplanttendable:TendTo(owner) end
        if not plant:IsValid() then return end
    end
    if record.complete then state.done[lineage] = true; return end
    if now < record.nextgrowth then return end
    record.nextgrowth = now+1
    if sapling and c.timer and c.timer:TimerExists("grow") then
        record.complete = true
        c.timer:StopTimer("grow")
        plant:PushEvent("timerdone",{name="grow"})
    elseif crop and crop.Mature and crop.IsReadyForHarvest then
        if not crop:IsReadyForHarvest() then crop:Mature() end
        record.complete = not plant:IsValid() or crop:IsReadyForHarvest()
    elseif perennial and perennial.DoGrowth and perennial.stage and perennial.stage_max then
        -- Legion exposes an empty Growable proxy. Advance its real component
        -- through the crop's own harvest, nutrition and stage callbacks.
        if not perennial.isrotten and perennial.stage < perennial.stage_max and not Ready(plant) then
            perennial.time_grow = nil
            perennial:DoGrowth()
        end
        record.complete = not plant:IsValid() or perennial.isrotten or perennial.stage >= perennial.stage_max or Ready(plant)
    elseif limit then
        record.complete = Advance(plant, g, limit)
    elseif magic then
        -- Custom crops can own an asynchronous magic-growth sequence.
        record.complete = true
        if not Ready(plant) and not plant:HasTag("magicgrowth") then g:DoMagicGrowth(owner) end
    elseif not g and renewable then
        record.complete = Regrow(plant, p)
    elseif not g and h and h.enabled and h.product and h.Grow and h.maxproduce and h.produce then
        if h.produce < h.maxproduce and (h.task or h.pausetime or (TheWorld.state.iswinter and h.growtime)) then
            local paused = h.pausetime ~= nil
            h:Grow()
            if paused and plant:IsValid() and h.task then h:PauseGrowing() end
        end
        record.complete = not plant:IsValid() or h.produce >= h.maxproduce
    end
    if record.complete then state.done[lineage] = true end
end

function M.Scan(owner)
    if not TheWorld or not TheWorld.ismastersim or not owner:IsValid() then return end
    local now = GetTime()
    local state = owner._klbq_garden
    if not state then
        state = {plants=WeakKeys(),done=WeakKeys(),nextscan=0}
        owner._klbq_garden = state
    end
    if now < state.nextscan then return end
    state.nextscan = now+1
    local x,y,z = owner.Transform:GetWorldPosition()
    local current,watered = WeakKeys(),{}
    -- Some mod crops have no plant tag until harvest. Inspect local candidates
    -- once per second, excluding loose inventory and non-world effects up front.
    for _,plant in ipairs(TheSim:FindEntities(x,y,z,Rules.DOMAIN_RADIUS,nil,EXCLUDE)) do
        if plant:IsValid() then Care(owner,plant,state,current,watered,now) end
    end
    for plant in pairs(state.plants) do
        if not current[plant] then Release(owner,plant) end
    end
    state.plants = current
end
return M
