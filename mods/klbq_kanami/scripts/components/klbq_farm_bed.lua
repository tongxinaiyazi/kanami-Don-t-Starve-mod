local Farm = require("klbq_kanami/farm_bed")
local Layouts = require("klbq_kanami/farm_bed_layouts")
local SLOT_RADIUS = .08
local FARM_PLANT_TAGS = { "farm_plant" }
local WAXED_TAGS = { "waxedplant" }

local Bed = Class(function(self, inst)
    self.inst = inst
    self.layout = 1
    self.slots = {}
end)

local function Alive(inst)
    return inst ~= nil and inst:IsValid()
end

local function DigComponent(plant)
    local work = Alive(plant) and plant.components.workable or nil
    if work ~= nil and work:GetWorkAction() == ACTIONS.DIG and work:CanBeWorked() then return work end
end

local function FindPlants(slot)
    return TheSim:FindEntities(slot.x, 0, slot.z, SLOT_RADIUS, FARM_PLANT_TAGS)
end

local function FindWaxedSuccessor(slot, plant)
    local prefab = plant.prefab .. "_waxed"
    for _, waxed in ipairs(TheSim:FindEntities(slot.x, 0, slot.z, SLOT_RADIUS, WAXED_TAGS)) do
        if waxed.prefab == prefab then return waxed end
    end
end

function Bed:UpdateCount(changed)
    local occupied = 0
    for _, slot in ipairs(self.slots) do
        if slot.plant ~= nil or slot.pending ~= nil then occupied = occupied + 1 end
    end
    self.inst._count:set(occupied)
    if changed then self.inst._revision:set((self.inst._revision:value() + 1) % 65536) end
    local workable = self.inst.components.workable
    if workable ~= nil then workable:SetWorkable(occupied == 0) end
end

function Bed:MakeSlots()
    self.slots = {}
    for i, offset in ipairs(Layouts[self.layout].points) do
        self.slots[i] = { x = self.x + offset[1], z = self.z + offset[2] }
    end
end

function Bed:QueueRefill()
    if not self.switching and self.refill == nil and not self.removed then
        self.refill = self.inst:DoTaskInTime(0, function()
            self.refill = nil
            self:Refill()
        end)
    end
end

function Bed:RemoveHole(slot)
    local hole = slot.hole
    slot.hole = nil
    if Alive(hole) then hole:Remove() end
end

function Bed:PlaceHole(slot, hole)
    slot.hole = hole
    hole.Transform:SetPosition(slot.x, 0, slot.z)
    hole:ListenForEvent("onremove", function()
        if slot.hole == hole then
            slot.hole = nil
            self:QueueRefill()
        end
    end)
end

function Bed:CanPlant(hole)
    if self.switching or self.removed then return false end
    for _, slot in ipairs(self.slots) do
        if slot.hole == hole then return slot.plant == nil and slot.pending == nil and #FindPlants(slot) == 0 end
    end
    return false
end

function Bed:ClearExtraHoles()
    local keep = {}
    for _, slot in ipairs(self.slots) do
        if Alive(slot.hole) then keep[slot.hole] = true end
    end
    for _, ent in ipairs(TheWorld.Map:GetEntitiesOnTileAtPoint(self.x, 0, self.z)) do
        if (ent.prefab == "farm_soil" or ent.prefab == "klbq_farm_bed_soil") and not keep[ent] then
            ent:Remove()
        end
    end
end

function Bed:BindPlant(slot, plant)
    slot.plant = plant
    slot.root = slot.root or {}
    plant._klbq_farm_root = slot.root
    self:RemoveHole(slot)
    slot.onpicked = function(_, data)
        local def = plant.plant_def
        if not self.switching and data ~= nil and data.picker ~= nil and slot.plant == plant
            and def ~= nil and def.product ~= nil and not def.is_randomseed then
            slot.pending = { prefab = plant.prefab, long_life = plant.long_life }
        end
    end
    slot.onremove = function()
        if slot.plant ~= plant then return end
        self:UnbindPlant(slot)
        local successor = plant.grew_into
        if not self.switching and successor == nil and slot.pending == nil
            and (plant.plant_def ~= nil or plant.weed_def ~= nil) then
            successor = FindWaxedSuccessor(slot, plant)
        end
        if not self.switching and Alive(successor) then
            self:BindPlant(slot, successor)
        elseif slot.pending == nil then
            slot.root = nil
            self:UpdateCount(not self.switching)
        end
        self:QueueRefill()
    end
    plant:ListenForEvent("picked", slot.onpicked)
    plant:ListenForEvent("onremove", slot.onremove)
end

function Bed:UnbindPlant(slot)
    local plant = slot.plant
    if plant == nil then return end
    plant._klbq_farm_root = nil
    plant:RemoveEventCallback("picked", slot.onpicked)
    plant:RemoveEventCallback("onremove", slot.onremove)
    slot.plant, slot.onpicked, slot.onremove = nil, nil, nil
end

function Bed:Adopt(plant)
    if self.switching or self.removed then return end
    local x, _, z = plant.Transform:GetWorldPosition()
    for _, slot in ipairs(self.slots) do
        if slot.plant == plant then return end
        if slot.plant == nil and slot.pending == nil and (x - slot.x)^2 + (z - slot.z)^2 <= SLOT_RADIUS^2 then
            self:BindPlant(slot, plant)
            self:UpdateCount(true)
            return
        end
    end
end

function Bed:Refill()
    if self.switching or self.removed or self.x == nil then return end
    self:ClearExtraHoles()
    self.needs_refill = false
    for _, slot in ipairs(self.slots) do
        if slot.plant == nil then
            local existing = FindPlants(slot)[1]
            if existing ~= nil then
                slot.pending = nil
                self:BindPlant(slot, existing)
                self:UpdateCount(true)
            elseif slot.pending ~= nil then
                local data = slot.pending
                local plant = SpawnPrefab(data.prefab)
                if plant ~= nil then
                    plant.Transform:SetPosition(slot.x, 0, slot.z)
                    plant.long_life = data.long_life
                    slot.pending = nil
                    self:BindPlant(slot, plant)
                    plant:PushEvent("on_planted", { in_soil = true })
                else
                    self.needs_refill = true
                end
            elseif not Alive(slot.hole) then
                local hole = SpawnPrefab("klbq_farm_bed_soil")
                if hole ~= nil then self:PlaceHole(slot, hole) else self.needs_refill = true end
            end
        end
    end
    self:UpdateCount(false)
end

function Bed:Water()
    local manager = TheWorld.components.farming_manager
    if manager ~= nil then manager:AddSoilMoistureAtPoint(self.x, 0, self.z, TUNING.SOIL_MAX_MOISTURE_VALUE) end
end

function Bed:Maintain()
    if self.removed or not self.inst:IsValid() then return end
    self:Water()
    if self.needs_refill then self:Refill() end
end

function Bed:Locate()
    local map = TheWorld.Map
    self.tx, self.ty = map:GetTileCoordsAtPoint(self.inst.Transform:GetWorldPosition())
    local x, _, z = map:GetTileCenterPoint(self.tx, self.ty)
    self.x, self.z = x, z
    self.inst.Transform:SetPosition(self.x, 0, self.z)
    self.inst.Transform:SetRotation(0)
    return map:GetTile(self.tx, self.ty)
end

function Bed:Start(restore_tile)
    self.inst._layout:set(self.layout)
    Farm.Track(self, true)
    local manager = TheWorld.components.farming_manager
    if manager ~= nil and manager.KlbqTrackBedSoil ~= nil then manager:KlbqTrackBedSoil(self, true, restore_tile) end
    self:Water()
    self:Refill()
end

function Bed:Build()
    if self.x ~= nil then return end
    self:Locate()
    self:MakeSlots()
    self:Start()
end

function Bed:ChangeLayout(doer, layout, revision)
    if self.removed or self.switching or self.x == nil or type(layout) ~= "number" or Layouts[layout] == nil
        or layout == self.layout then return false end
    if revision ~= self.inst._revision:value() then return false, "stale" end
    self:Refill()
    local plants = {}
    for _, slot in ipairs(self.slots) do
        if slot.pending ~= nil then return false, "blocked" end
        if slot.plant ~= nil then plants[#plants + 1] = slot.plant end
        for _, plant in ipairs(FindPlants(slot)) do
            if plant ~= slot.plant then plants[#plants + 1] = plant end
        end
    end
    for _, plant in ipairs(plants) do
        if DigComponent(plant) == nil then return false, "blocked" end
    end

    local holes = {}
    for i in ipairs(Layouts[layout].points) do
        local hole = SpawnPrefab("klbq_farm_bed_soil")
        if hole == nil then
            for _, created in ipairs(holes) do created:Remove() end
            return false, "blocked"
        end
        holes[i] = hole
    end

    self.switching = true
    for _, plant in ipairs(plants) do
        local dig = DigComponent(plant)
        if dig ~= nil then
            -- Use the native work and finish callbacks without applying the held tool.
            local ok, err = pcall(dig.WorkedBy_Internal, dig, doer, dig:GetWorkLeft())
            if ok == false then print("[KLBQ_FARM_BED] " .. tostring(err)) end
        end
        if Alive(plant) then
            for _, hole in ipairs(holes) do hole:Remove() end
            self.switching = nil
            self:Refill()
            self:UpdateCount(true)
            return false, "blocked"
        end
    end
    for _, slot in ipairs(self.slots) do self:RemoveHole(slot) end
    self.layout = layout
    self:MakeSlots()
    for i, hole in ipairs(holes) do self:PlaceHole(self.slots[i], hole) end
    self:ClearExtraHoles()
    self.switching = nil
    self.inst._layout:set(layout)
    self:UpdateCount(true)
    return true
end

function Bed:Dismantle()
    if self.x == nil or self.inst._count:value() ~= 0 then return end
    self.inst.components.lootdropper:DropLoot()
    self.inst:Remove()
end

function Bed:OnSave()
    local plants, refs = {}, {}
    for i, slot in ipairs(self.slots) do
        if Alive(slot.plant) then
            plants[i] = { guid = slot.plant.GUID }
            refs[#refs + 1] = slot.plant.GUID
        elseif slot.pending ~= nil then
            plants[i] = { pending = slot.pending }
        end
    end
    return { layout = self.layout, plants = plants }, refs
end

function Bed:OnLoad(data)
    self.original = data.original
    self.layout = Layouts[data.layout] ~= nil and data.layout or 1
end

function Bed:LoadPostPass(newents, data)
    local tile = self:Locate()
    local restore_tile
    if tile == WORLD_TILES.FARMING_SOIL and self.original ~= nil and self.original ~= tile then
        local manager = TheWorld.components.farming_manager
        local underneath = manager ~= nil and manager:GetTileBelowSoil(self.tx, self.ty) or nil
        restore_tile = underneath ~= tile and underneath or self.original
    end
    self.original = nil
    self:MakeSlots()
    local plants = data ~= nil and data.plants or {}
    for i, slot in ipairs(self.slots) do
        local saved = plants[i]
        local record = saved ~= nil and saved.guid ~= nil and newents[saved.guid] or nil
        local plant = record ~= nil and record.entity or nil
        if not Alive(plant) then
            plant = FindPlants(slot)[1]
        end
        if Alive(plant) then
            self:BindPlant(slot, plant)
        elseif saved ~= nil then
            slot.pending = saved.pending
        end
    end
    self:Start(restore_tile)
end

function Bed:OnRemoveFromEntity()
    if self.removed then return end
    self.removed = true
    Farm.Track(self, false)
    if self.refill ~= nil then self.refill:Cancel(); self.refill = nil end
    local manager = TheWorld ~= nil and TheWorld.components.farming_manager or nil
    if self.x ~= nil and manager ~= nil and manager.KlbqTrackBedSoil ~= nil then manager:KlbqTrackBedSoil(self, false) end
    for _, slot in ipairs(self.slots) do
        self:RemoveHole(slot)
        self:UnbindPlant(slot)
    end
end

Bed.OnRemoveEntity = Bed.OnRemoveFromEntity
return Bed
