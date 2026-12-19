local M = {}
local RPC = "KLBQ_KANAMI_ITEMS"
local function Allowed(p)
    return p and p.userid == "KU_Mj6gSdrk" and p.prefab == "klbq_kanami"
        and p:IsValid() and not p:HasTag("playerghost")
end

local groups = {
    weapon=4, slingshotammo=4, slingshotpart=4,
    armor=5, hat=5, backpack=5, clothing=5, costume=5,
    tool=6, tackle=6, seafaring=6, trap=6, riding=6,
    element=7, turf=7,
}
-- Build once per world, on demand, after the mods have registered their
-- prefabs. Never instantiate arbitrary prefabs to discover their components.
local catalog,world
local icons={
    klbq_ember_core="klbq_resource_stringsea_beacon.tex",
    klbq_vault_pack="klbq_vault.tex",
}
local function Internal(id)
    return id:find("_placer$") or id:find("_classified$") or id:find("_builder$")
        or id:find("_fx%d*$") or id:find("^fx_") or id:find("^buff_") or id:find("_buff$")
        or id:find("^debuff_") or id:find("_projectile$") or id:find("_spawner$")
        or id:find("_controller$") or id:find("_worldgen$") or id:find("_blueprint_")
end

local function Catalog(G)
    if catalog and world==G.TheWorld then return catalog end
    local list,blocked,mods,recipes={},{},{},{}
    for _,id in ipairs(G.MODCHARACTERLIST or {}) do blocked[id]=true end
    for _,id in ipairs(G.DST_CHARACTERLIST or {}) do blocked[id]=true end
    for _,skins in pairs(G.PREFAB_SKINS or {}) do
        if type(skins)=="table" then
            for _,skin in pairs(skins) do blocked[skin]=true end
        end
    end
    for _,record in pairs(require("screens/redux/scrapbookdata")) do
        local id=record.prefab
        if id and (record.type=="food" or record.type=="item") then
            list[id]={id=id,group=record.type=="food" and 3 or groups[record.subcat] or 8,
                tex=record.tex or id..".tex"}
        elseif id then
            blocked[id]=true
        end
    end
    for _,recipe in pairs(G.AllRecipes or {}) do
        local id=recipe.product
        if type(id)=="string" then
            if recipe.placer then blocked[id]=true
            else recipes[id]=recipe end
        end
    end
    local manager=G.ModManager
    if manager then
        for _,key in ipairs(manager:GetEnabledModNames()) do
            local mod=manager:GetMod(key)
            for _,entry in pairs(mod and mod.Prefabs or {}) do
                if entry.name then mods[entry.name]=true end
            end
        end
    end
    for id,prefab in pairs(G.Prefabs) do
        if type(id)=="string" and not list[id] and not blocked[id] and not Internal(id)
            and not prefab.is_skin and prefab.fn then
            local recipe=recipes[id]
            local tex=icons[id] or (recipe and type(recipe.image)=="string" and recipe.image) or id..".tex"
            local atlas=recipe and recipe.atlas or G.GetInventoryItemAtlas(tex,true)
            local named=G.STRINGS.NAMES[id:upper()]
            if recipe or atlas or (mods[id] and named) then
                local own=id:find("^klbq_") or id=="turf_klbq_imprint"
                list[id]={id=id,group=own and 2 or mods[id] and 9 or 8,tex=tex,atlas=atlas}
            end
        end
    end
    -- The embedded resource pack registers a separate item with the same icon.
    if list.klbq_ember_core then list.klbq_resource_stringsea_beacon=nil end
    catalog,world=list,G.TheWorld
    return list
end
M.Catalog=Catalog

function M.Install(env)
    local G = env.GLOBAL
    local enabled = env.GetModConfigData("kanami_item_menu") ~= false
    local menu
    env.AddClientModRPCHandler(RPC, "result", function(id, count)
        if menu then menu:Result(id, count) end
    end)
    env.AddModRPCHandler(RPC, "give", function(p, id, amount)
        if not enabled or not G.TheWorld.ismastersim or not Allowed(p) then return end
        local c, inv = p.components.klbq_kanami, p.components.inventory
        if not c or not c:Alive() or not inv or type(id) ~= "string" or #id > 100
            or (amount ~= 1 and amount ~= 10 and amount ~= 0) then return end
        local now = G.GetTime()
        if now < (c.next_item_request or 0) then return end
        c.next_item_request = now + .12
        if not Catalog(G)[id] or not G.Prefabs[id] then return end
        local ok,item = pcall(G.SpawnPrefab,id)
        local count = 0
        if ok and item and item:IsValid() then
            if item.components.inventoryitem then
                count = 1
                local stack = item.components.stackable
                if stack then
                    count = math.min(amount == 0 and 999 or amount, stack.originalmaxsize or stack.maxsize)
                    stack:SetStackSize(count)
                end
                local pos = p:GetPosition()
                item.Transform:SetPosition(pos:Get())
                inv:GiveItem(item, nil, pos)
            else
                item:Remove()
            end
        end
        env.SendModRPCToClient(env.GetClientModRPC(RPC, "result"), p.userid, id, count)
    end)
    if not enabled or G.TheNet:IsDedicated() then return end

    local function Request(id, amount)
        if Allowed(G.ThePlayer) then
            env.SendModRPCToServer(env.GetModRPC(RPC, "give"), id, amount)
        end
    end
    -- Open on press so the HUD's whisper action on release stays behind the menu.
    local held, closing
    G.TheInput:AddKeyDownHandler(G.KEY_U, function()
        if held then return end
        held = true
        local p, screen = G.ThePlayer, G.TheFrontEnd:GetActiveScreen()
        if not Allowed(p) or not p.HUD or G.IsPaused() or G.TheFrontEnd.textProcessorWidget then return end
        if menu and screen == menu then
            if not menu.search.editing then closing = menu end
        elseif not menu and screen == p.HUD and not p.HUD:IsChatInputScreenOpen() then
            local Menu = require("widgets/klbq_item_menu")
            menu = Menu(p, Catalog(G), Request, function() menu = nil end)
            G.TheFrontEnd:PushScreen(menu)
        end
    end)
    G.TheInput:AddKeyUpHandler(G.KEY_U, function()
        held = nil
        local target = closing
        closing = nil
        if target and target == menu and Allowed(G.ThePlayer) then
            G.ThePlayer:DoTaskInTime(0, function()
                if target == menu and G.TheFrontEnd:GetActiveScreen() == target then target:Close() end
            end)
        end
    end)
end
return M
