local Bag = require("klbq_kanami/bag")
local Technology = require("klbq_kanami/technology")
local M = {}
local MEMORY = "klbq_resource_memory_sequence"
local VISION = "klbq_singularity"
local MENU_RPC = "KLBQ_RECIPE_MEMORY"
local use
local RequestMemoryMenu, SendMemoryRecipe

local function InstallArchiveAccess(inst)
    if not TheWorld.ismastersim then return end
    local activatable = inst.components.activatable
    local activate = activatable ~= nil and activatable.OnActivate or nil
    if activate == nil then return end
    activatable.OnActivate = function(dispenser, doer, ...)
        local memory = doer ~= nil and doer.prefab == "klbq_kanami" and doer._klbq_memory_sequence or nil
        local health = memory ~= nil and doer.components.health or nil
        if memory == nil or not memory:value() or doer:HasTag("playerghost")
            or (health ~= nil and health:IsDead()) or dispenser.vaultpowered then
            return activate(dispenser, doer, ...)
        end
        -- The native callback checks vaultpowered before archive power.
        -- Only bypass that check for this activation, not for the whole Archive.
        local previous = dispenser.vaultpowered
        dispenser.vaultpowered = true
        local ok, result, reason = pcall(activate, dispenser, doer, ...)
        dispenser.vaultpowered = previous
        if not ok then error(result, 0) end
        return result, reason
    end
end

local function CanLearnMemory(doer, item)
    return doer ~= nil and doer.prefab == "klbq_kanami" and doer:HasTag("klbq_kanami")
        and not doer:HasTag("playerghost") and doer._klbq_memory_sequence ~= nil
        and not doer._klbq_memory_sequence:value() and item ~= nil and item.prefab == MEMORY
end

local function IsPortableRecipe(recipe)
    return recipe ~= nil and not recipe.manufactured
end

local function HasMemory(inst)
    local memory = inst ~= nil and inst.prefab == "klbq_kanami" and inst._klbq_memory_sequence or nil
    return memory ~= nil and memory:value()
end

local function RefreshMemoryMenu(inst)
    inst._klbq_memory_menu_revision = (inst._klbq_memory_menu_revision or 0) + 1
    inst:PushEvent("unlockrecipe")
end

local function SyncRememberedRecipe(inst, recipe)
    -- Manufactured recipes rely on the station to produce the item.
    if IsPortableRecipe(recipe) then
        inst.replica.builder:AddRecipe(recipe.name)
    end
end

local function SyncRememberedRecipes(inst)
    for name in pairs(inst._klbq_remembered_recipes) do
        SyncRememberedRecipe(inst, GetValidRecipe(name))
    end
    RefreshMemoryMenu(inst)
end

local function Remember(act)
    local doer, item = act.doer, act.invobject
    if not TheWorld.ismastersim or not CanLearnMemory(doer, item)
        or not doer:IsValid() or not item:IsValid() or doer.components.builder == nil then
        return false
    end
    local inventoryitem = item.components.inventoryitem
    if inventoryitem == nil or inventoryitem:GetGrandOwner() ~= doer then return false end
    local consumed = inventoryitem:RemoveFromOwner(false)
    if consumed == nil then return false end
    consumed:Remove()
    doer._klbq_memory_sequence:set(true)
    SyncRememberedRecipes(doer)
    return true
end

function M.CollectInventoryActions(item, doer, actions)
    if use ~= nil and CanLearnMemory(doer, item) and item.replica.inventoryitem ~= nil
        and item.replica.inventoryitem:IsGrandOwner(doer) then
        actions[#actions + 1] = use
    end
end

local function RecordBuildResult(builder, name, ...)
    if ... and not builder.freebuildmode then
        local inst = builder.inst
        local known = inst._klbq_remembered_recipes
        local recipe = not known[name] and GetValidRecipe(name) or nil
        if recipe ~= nil and not Technology.IsCrystalRecipe(recipe) then
            known[name] = true
            if inst._klbq_memory_sequence:value() then
                SyncRememberedRecipe(inst, recipe)
                if IsPortableRecipe(recipe) then SendMemoryRecipe(inst, recipe.name) end
                RefreshMemoryMenu(inst)
            end
        end
    end
    return ...
end

local portable_levels = setmetatable({}, {__mode = "k"})
local function EnableRecipeMemory(builder)
    if builder == nil or builder._klbq_recipe_memory then return end
    builder._klbq_recipe_memory = true
    local knows = builder.KnowsRecipe
    builder.KnowsRecipe = function(self, recipe, ...)
        local checked = recipe
        if type(checked) == "string" then checked = GetValidRecipe(checked) end
        if Technology.IsCrystalRecipe(checked) then return Technology.HasMasteredRecipe(self.inst, checked) end
        local memory = self.inst._klbq_memory_sequence
        if memory == nil or not memory:value() then return knows(self, recipe, ...) end
        recipe = checked
        local remembered = self.inst._klbq_remembered_recipes
        if IsPortableRecipe(recipe) and remembered ~= nil and remembered[recipe.name] and IsRecipeValid(recipe.name) then
            -- Use native character and skin checks with portable technology for this recipe.
            return knows(self, setmetatable({level = TECH.NONE}, {__index = recipe}), ...)
        end
        if recipe ~= nil and not recipe.nounlock and not recipe.manufactured and recipe.station_tag == nil
            and not recipe.unlocks_from_skin and (recipe.level.SCIENCE or 0) > 0
            and recipe.level.SCIENCE <= TECH.SCIENCE_TWO.SCIENCE then
            -- Treat ordinary science recipes as known. Do not add to science_bonus:
            -- native prototyper evaluation sums that bonus with nearby station tech.
            local virtual_level = portable_levels[recipe.level]
            if virtual_level == nil then
                virtual_level = {}
                for key, level in pairs(recipe.level) do virtual_level[key] = level end
                virtual_level.SCIENCE = 0
                portable_levels[recipe.level] = virtual_level
            end
            local virtual_recipe = setmetatable({level = virtual_level}, {__index = recipe})
            return knows(self, virtual_recipe, ...)
        end
        return knows(self, recipe, ...)
    end
end

local function RefineMemory(inst)
    local memory = inst._klbq_memory_sequence
    if memory == nil then return end
    local built = inst._klbq_crystal_built
    EnableRecipeMemory(inst.replica.builder)
    local function Refresh() inst:PushEvent("unlockrecipe") end
    local function RefreshMemory()
        RequestMemoryMenu(inst)
        Refresh()
    end
    inst:ListenForEvent("klbq_memorysequencedirty", RefreshMemory)
    inst:ListenForEvent("playeractivated", RefreshMemory)
    inst:ListenForEvent("klbq_crystalbuiltdirty", Refresh)
    if not TheWorld.ismastersim then return end
    local builder = inst.components.builder
    local replica = inst.replica.builder
    local known = {}
    -- Native builder recipes survive character rerolls. Keep Kanami's history with the character.
    inst._klbq_remembered_recipes = known
    EnableRecipeMemory(builder)
    local build = builder.DoBuild
    builder.DoBuild = function(self, name, ...)
        return RecordBuildResult(self, name, build(self, name, ...))
    end
    -- The native builder uses the same replica flag for recipes temporarily offered by stations.
    local forget = replica.RemoveRecipe
    replica.RemoveRecipe = function(self, name, ...)
        if memory:value() and known[name] and IsPortableRecipe(GetValidRecipe(name)) then return end
        return forget(self, name, ...)
    end
    inst:ListenForEvent("builditem", Technology.RecordCrystalBuild)

    -- Player save records travel through native shard migration along with inventory.
    local onsave, onload = inst.OnSave, inst.OnLoad
    inst.OnSave = function(self, data, ...)
        local refs = onsave ~= nil and onsave(self, data, ...) or nil
        data.klbq_memory_sequence = memory:value() or nil
        local mask = built ~= nil and built:value() or 0
        data.klbq_crystal_built = mask > 0 and mask or nil
        data.klbq_remembered_recipes = next(known) ~= nil and known or nil
        return refs
    end
    inst.OnLoad = function(self, data, ...)
        local result = onload ~= nil and onload(self, data, ...) or nil
        if data ~= nil then
            if type(data.klbq_remembered_recipes) == "table" then
                for name, learned in pairs(data.klbq_remembered_recipes) do
                    if type(name) == "string" and learned == true then known[name] = true end
                end
            end
            if type(data.klbq_ancient_recipes) == "string" then
                for name in data.klbq_ancient_recipes:gmatch("[^,]+") do known[name] = true end
            end
            local mask = data.klbq_crystal_built
            if built ~= nil and type(mask) == "number" and mask >= 1 and mask <= 7 and mask == math.floor(mask) then
                built:set(mask)
            end
            if data.klbq_memory_sequence == true then
                memory:set(true)
                SyncRememberedRecipes(self)
            end
        end
        return result
    end
end

local function InstallMemoryMenu(env)
    local G = env.GLOBAL
    local function SendToOwner(inst, payload)
        if inst ~= G.ThePlayer and inst.userid ~= nil then
            env.SendModRPCToClient(env.GetClientModRPC(MENU_RPC, "recipes"), inst.userid, inst, payload)
        end
    end
    SendMemoryRecipe = SendToOwner
    RequestMemoryMenu = function(inst)
        if not G.TheWorld.ismastersim and inst == G.ThePlayer and HasMemory(inst) then
            env.SendModRPCToServer(env.GetModRPC(MENU_RPC, "request"))
        end
    end

    env.AddModRPCHandler(MENU_RPC, "request", function(inst)
        if not HasMemory(inst) or inst._klbq_remembered_recipes == nil then return end
        local now = G.GetTime()
        if inst._klbq_memory_menu_next_request ~= nil and inst._klbq_memory_menu_next_request > now then return end
        inst._klbq_memory_menu_next_request = now + 1
        local batch, size = {}, 0
        for name in pairs(inst._klbq_remembered_recipes) do
            if IsPortableRecipe(GetValidRecipe(name)) then
                if size > 0 and size + #name > 240 then
                    SendToOwner(inst, table.concat(batch, "\n"))
                    batch, size = {}, 0
                end
                batch[#batch + 1] = name
                size = size + #name + 1
            end
        end
        if size > 0 then SendToOwner(inst, table.concat(batch, "\n")) end
    end)

    env.AddClientModRPCHandler(MENU_RPC, "recipes", function(inst, payload)
        if inst ~= G.ThePlayer or inst == nil or inst.prefab ~= "klbq_kanami" or type(payload) ~= "string" then return end
        local remembered = inst._klbq_memory_menu_recipes or {}
        inst._klbq_memory_menu_recipes = remembered
        for name in payload:gmatch("[^\n]+") do remembered[name] = true end
        RefreshMemoryMenu(inst)
    end)

    -- Register before Controls builds the filter grid and its default sort cache.
    local id = "KLBQ_MEMORY"
    env.AddClassPostConstruct("screens/playerhud", function(hud)
        local set_main = hud.SetMainCharacter
        hud.SetMainCharacter = function(self, owner, ...)
            local kanami = owner ~= nil and owner.prefab == "klbq_kanami"
            local filter = G.CRAFTING_FILTERS[id]
            if kanami and filter == nil then
                local index
                for i, def in ipairs(G.CRAFTING_FILTER_DEFS) do
                    if def.name == "CHARACTER" then index = i + 1; break end
                end
                G.STRINGS.UI.CRAFTING_FILTERS[id] = "记忆序列"
                filter = {
                    name = id,
                    atlas = require("klbq_resources/catalog").ATLAS,
                    image = MEMORY .. ".tex",
                    image_size = 52, -- Native filter frame is 64 units wide before HUD scaling.
                }
                env.AddRecipeFilter(filter, index)
            end
            if filter ~= nil then
                filter.custom_pos = not kanami
                filter.recipes, filter.default_sort_values = {}, {}
            end
            return set_main(self, owner, ...)
        end
    end)

    env.AddClassPostConstruct("widgets/redux/craftingmenu_widget", function(widget)
        local owner = widget.owner
        local filter = G.CRAFTING_FILTERS[id]
        if owner == nil or owner.prefab ~= "klbq_kanami" or filter == nil then return end

        local revision, enabled, crystals
        local function UpdateMemoryFilter()
            local active = HasMemory(owner)
            local mask = owner._klbq_crystal_built ~= nil and owner._klbq_crystal_built:value() or 0
            if revision == owner._klbq_memory_menu_revision and enabled == active and crystals == mask then
                return false
            end
            revision, enabled, crystals = owner._klbq_memory_menu_revision, active, mask
            local names = {}
            if active then
                local history = owner._klbq_remembered_recipes or owner._klbq_memory_menu_recipes or {}
                for name in pairs(history) do
                    local recipe = GetValidRecipe(name)
                    if IsPortableRecipe(recipe) and (recipe.nounlock or recipe.station_tag ~= nil)
                        and not Technology.IsCrystalRecipe(recipe) then
                        names[#names + 1] = name
                    end
                end
                Technology.AppendMasteredCrystalRecipes(owner, names)
                local order = G.CRAFTING_FILTERS.CRAFTING_STATION.default_sort_values
                table.sort(names, function(a, b)
                    local x, y = order[a] or math.huge, order[b] or math.huge
                    return x < y or (x == y and a < b)
                end)
            end
            filter.recipes, filter.default_sort_values = names, table.invert(names)
            -- DefaultSort snapshots the list once. Its craftable and favorite modes share this cache.
            local default = widget.sort_modes[1].class
            default[id] = {sorted = names, unsorted = {}}
            return true
        end

        UpdateMemoryFilter()
        local update_buttons = widget.UpdateFilterButtons
        widget.UpdateFilterButtons = function(self, ...)
            local changed = UpdateMemoryFilter()
            return update_buttons(self, ...) or (changed and self.current_filter_name == id)
        end
    end)
end

local function FindNightBag(inv)
    for _, slot in ipairs({EQUIPSLOTS.BACK or EQUIPSLOTS.BODY, EQUIPSLOTS.BODY}) do
        local item = inv:GetEquippedItem(slot)
        if item ~= nil and item.prefab == "klbq_singularity" and item._klbq_nightvision ~= nil
            and item._klbq_nightvision:value() then return item end
    end
end

local function InstallVision(inst)
    local vision = inst.components.playervision
    if vision == nil then return end
    local enabled = false
    local function Disable()
        if enabled then
            enabled = false
            vision:PopForcedNightVision(VISION)
        end
    end
    local ambient
    local function Refresh()
        if ThePlayer ~= inst then return end
        local inv = inst.replica.inventory
        local dark = TheWorld:HasTag("cave") or TheWorld.state.isnight
        if dark and not vision:HasGhostVision() and inv ~= nil and FindNightBag(inv) ~= nil
            and not inv:EquipHasTag("nightvision") then
            if not enabled then
                enabled = true
                if ambient == nil then
                    local bright = {colour = Point(.73, .73, .73), time = .25}
                    ambient = {CAVE_COLOUR = bright, FULL_MOON_COLOUR = bright, default = bright}
                end
                -- The last argument suppresses the mole-hat colour cube, so
                -- only ambient light changes and normal world grading remains.
                vision:PushForcedNightVision(VISION, -10, nil, false, ambient, true)
            end
        else
            Disable()
        end
    end
    local function QueueRefresh() inst:DoTaskInTime(0, Refresh) end
    for _, event in ipairs({"playeractivated", "equip", "unequip", "inventoryclosed", "ghostvision", Bag.LIGHT_DIRTY}) do
        inst:ListenForEvent(event, QueueRefresh)
    end
    inst:WatchWorldState("isnight", Refresh)
    inst:ListenForEvent("playerdeactivated", Disable)
    inst:ListenForEvent("onremove", Disable)
end

function M.Install(env)
    local G = env.GLOBAL
    InstallMemoryMenu(env)
    local strings = G.STRINGS
    strings.NAMES.KLBQ_EMBER_CORE = "弦海信标·余烬核心"
    strings.CHARACTERS.GENERIC.DESCRIBE.KLBQ_EMBER_CORE = "龙蝇的余热仍在弦海信标中跳动。"
    strings.RECIPE_DESC.KLBQ_RESOURCE_TERMINAL_KANAMI = "拼合序列因子终端的左右两半。"
    strings.RECIPE_DESC.KLBQ_CRYSTAL_OPALPRECIOUSGEM = "汇集六色宝石，凝成彩虹宝石。"
    strings.RECIPE_DESC.KLBQ_RESOURCE_BABLO_CRYSTAL = "将五颗彩虹宝石凝为巴布洛晶核。"
    strings.RECIPE_DESC.KLBQ_RESOURCE_MEMORY_SEQUENCE = "随身携带炼金引擎级科技。亲手做过的配方，学过便不会忘。可使用未通电的知识饮水机。"

    use = G.Action({priority = 2, mount_valid = true})
    use.id, use.str, use.fn = "KLBQ_MEMORY_SEQUENCE", "铭记配方", Remember
    env.AddAction(use)
    for _, sg in ipairs({"wilson", "wilson_client"}) do
        env.AddStategraphActionHandler(sg, G.ActionHandler(use, "doshortaction"))
    end
    env.AddClassPostConstruct("components/builder_replica", function(builder)
        -- A networked character can receive its builder replica after the
        -- prefab hook. Install the same checks when that replica is created.
        if builder.inst._klbq_memory_sequence ~= nil then EnableRecipeMemory(builder) end
    end)
    env.AddPrefabPostInit("klbq_kanami", RefineMemory)
    env.AddPrefabPostInit("archive_lockbox_dispencer", InstallArchiveAccess)
    env.AddPlayerPostInit(InstallVision)
    env.AddPrefabPostInit("dragonfly", function(inst)
        if TheWorld.ismastersim and inst.components.lootdropper ~= nil then
            inst.components.lootdropper:AddChanceLoot(Bag.CORE, 1)
        end
    end)
end

return M
