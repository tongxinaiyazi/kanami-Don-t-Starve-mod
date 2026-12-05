local M = {}
local TAGS = { "klbq_farm_bed" }
local active = setmetatable({}, { __mode = "k" })

function M.Center(map, x, y, z)
    local tx, ty = map:GetTileCoordsAtPoint(x, y, z)
    if tx ~= nil and ty ~= nil then return map:GetTileCenterPoint(tx, ty) end
end

function M.AtPoint(map, x, y, z)
    local cx, cy, cz = M.Center(map, x, y, z)
    return cx ~= nil and TheSim:FindEntities(cx, cy, cz, .2, TAGS)[1] or nil
end

function M.CanPlace(pt, _, builder)
    local map = TheWorld.Map
    local x, y, z = M.Center(map, pt:Get())
    if x == nil or not map:CanPlowAtPoint(x, y, z) or map:IsPointNearHole(Vector3(x, y, z), 2) then
        return false
    end
    for _, ent in ipairs(map:GetEntitiesOnTileAtPoint(x, y, z)) do
        if ent:HasTag("klbq_farm_bed") or ent:HasTag("farm_plant")
            or (ent ~= builder and ent.prefab ~= "farm_soil"
                and not ent:HasAnyTag("NOBLOCK", "locomotor", "NOCLICK", "FX", "DECOR", "INLIMBO")) then
            return false
        end
    end
    return true
end

function M.CanBuild(_, builder, pt, rotation)
    return pt ~= nil and M.CanPlace(pt, rotation, builder)
end

function M.Track(bed, enabled)
    active[bed] = enabled or nil
end

function M.WatchPlant(plant)
    if not TheWorld.ismastersim then return end
    plant:ListenForEvent("on_planted", function(inst)
        local target = M.AtPoint(TheWorld.Map, inst.Transform:GetWorldPosition())
        local bed = target ~= nil and target.components.klbq_farm_bed or nil
        if bed ~= nil then bed:Adopt(inst) end
    end)
end

local function Upvalue(fn, name)
    if type(fn) ~= "function" then return end
    local index = 1
    while true do
        local key, value = debug.getupvalue(fn, index)
        if key == name then return value end
        if key == nil then return end
        index = index + 1
    end
end

local function NoSoilVisual() end

local function InstallSoilTracking(manager)
    -- The native manager exposes water and fertiliser, but no public tile registration method.
    local loadtiles = Upvalue(manager.OnLoad, "LoadVersion2Tiledata")
    local register = Upvalue(loadtiles, "OnTerraform")
    if register == nil then return end

    function manager:KlbqTrackBedSoil(bed, enabled, restore_tile)
        local world = self.inst
        local tx, ty = bed.tx, bed.ty
        if restore_tile ~= nil then
            local moisture = Upvalue(register, "_moisturegrid")
            local before = moisture:GetDataAtPoint(tx, ty) or world.state.wetness
            world.Map:SetTile(tx, ty, restore_tile)
            moisture:SetDataAtPoint(tx, ty, before)
        end
        local tile = world.Map:GetTile(tx, ty)
        local overlays = Upvalue(register, "_overlaygrid")
        local overlay = overlays:GetDataAtPoint(tx, ty)
        if enabled and overlay == nil then
            local nutrients = Upvalue(register, "_nutrientgrid")
            if nutrients:GetDataAtPoint(tx, ty) == nil then
                local min, max = TUNING.STARTING_NUTRIENTS_MIN, TUNING.STARTING_NUTRIENTS_MAX
                self:SetTileNutrients(tx, ty, GetRandomMinMax(min, max), GetRandomMinMax(min, max), GetRandomMinMax(min, max))
            end
            if tile ~= WORLD_TILES.FARMING_SOIL then
                -- The manager needs a position and an overlay entry. Keep only those on ordinary ground.
                overlay = CreateEntity()
                overlay.entity:AddTransform()
                overlay.Transform:SetPosition(bed.x, 0, bed.z)
                overlay:AddTag("DECOR")
                overlay:AddTag("NOCLICK")
                overlay.persists = false
                overlay.UpdateOverlay = NoSoilVisual
                overlay.UpdateMoisture = NoSoilVisual
                overlays:SetDataAtPoint(tx, ty, overlay)
            end
            register(world, { x = tx, y = ty, tile = WORLD_TILES.FARMING_SOIL }, true)
        elseif not enabled and overlay ~= nil and tile ~= WORLD_TILES.FARMING_SOIL then
            local undertile = world.components.undertile
            local underneath = undertile:GetTileUnderneath(tx, ty)
            register(world, { x = tx, y = ty, tile = tile }, true)
            if underneath ~= nil then undertile:SetTileUnderneath(tx, ty, underneath) end
        end
    end
end

local function InstallPlanting(plantable)
    local plant = plantable.Plant
    plantable.Plant = function(self, target, planter)
        local is_bed_hole = target.prefab == "klbq_farm_bed_soil"
        if is_bed_hole and not target:IsValid() then return false end
        local bed = M.AtPoint(TheWorld.Map, target.Transform:GetWorldPosition())
        if bed ~= nil then
            local component = bed.components.klbq_farm_bed
            if component == nil or not component:CanPlant(target) then return false end
        elseif is_bed_hole then
            return false
        end
        return plant(self, target, planter)
    end
end

function M.Install(env)
    local G = env.GLOBAL
    local names = {}
    for _, defs in ipairs({ require("prefabs/farm_plant_defs").PLANT_DEFS, require("prefabs/weed_defs").WEED_DEFS }) do
        for _, def in pairs(defs) do
            if def.prefab ~= nil then names[def.prefab] = true end
        end
    end
    for name in pairs(names) do env.AddPrefabPostInit(name, M.WatchPlant) end
    env.AddComponentPostInit("farmplantable", InstallPlanting)
    env.AddPrefabPostInit("farm_soil", function(soil)
        if not TheWorld.ismastersim then return end
        soil:DoTaskInTime(0, function(inst)
            if M.AtPoint(TheWorld.Map, inst.Transform:GetWorldPosition()) ~= nil then inst:Remove() end
        end)
    end)

    -- Both normal tilling and Wormwood's direct planting use this check.
    -- Original seed actions against the bed's soil entities are unaffected.
    local protected
    local function ProtectTile()
        -- The native world prefab extends Map after modmain has loaded.
        if protected then return end
        protected = true
        local map = G.Map
        local till, terraform, plow = map.CanTillSoilAtPoint, map.CanTerraformAtPoint, map.CanPlowAtPoint
        local farmable = map.IsFarmableSoilAtPoint
        map.CanTillSoilAtPoint = function(self, x, y, z, ...)
            return M.AtPoint(self, x, y, z) == nil and till(self, x, y, z, ...)
        end
        map.CanTerraformAtPoint = function(self, x, y, z, ...)
            return M.AtPoint(self, x, y, z) == nil and terraform(self, x, y, z, ...)
        end
        map.CanPlowAtPoint = function(self, x, y, z, ...)
            return M.AtPoint(self, x, y, z) == nil and plow(self, x, y, z, ...)
        end
        map.IsFarmableSoilAtPoint = function(self, x, y, z)
            return M.AtPoint(self, x, y, z) ~= nil or farmable(self, x, y, z)
        end
    end
    for _, name in ipairs({ "world", "forest", "cave" }) do env.AddPrefabPostInit(name, ProtectTile) end

    env.AddComponentPostInit("farming_manager", function(manager)
        InstallSoilTracking(manager)
        local refresh = manager._RefreshSoilMoisture
        manager._RefreshSoilMoisture = function(self, dt)
            refresh(self, dt)
            for bed in pairs(active) do bed:Maintain() end
        end
    end)
    require("klbq_kanami/farm_bed_actions").Install(env)
end

return M
