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
local catalog
local function Catalog()
    if catalog then return catalog end
    catalog = {}
    local function Add(id, group, tex)
        if id and not catalog[id] then
            catalog[id] = {id=id, group=group, tex=tex or id..".tex"}
        end
    end
    for _, id in ipairs({"klbq_finale","klbq_ammo_heart","klbq_ammo_fate","klbq_ammo_doom",
        "klbq_singularity","klbq_omurice","klbq_crystal","klbq_blade","klbq_crossbow",
        "klbq_requiem","klbq_imprint_tool","klbq_region_score","klbq_string_armor",
        "klbq_thermal_amulet","klbq_terminal_left","klbq_terminal_right","turf_klbq_imprint"}) do
        Add(id, 2)
    end
    Add("klbq_ember_core", 2, "klbq_resource_stringsea_beacon.tex")
    for _, item in ipairs(require("klbq_resources/catalog").items) do Add(item.prefab, 2) end
    -- Only inventory categories. Never accept an arbitrary prefab from the client.
    for _, data in pairs(require("screens/redux/scrapbookdata")) do
        if data.type == "food" or data.type == "item" then
            Add(data.prefab, data.type == "food" and 3 or groups[data.subcat] or 8, data.tex)
        end
    end
    return catalog
end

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
        if not Catalog()[id] or not G.Prefabs[id] then return end
        local item = G.SpawnPrefab(id)
        local count = 0
        if item and item:IsValid() then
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
            menu = Menu(p, Catalog(), Request, function() menu = nil end)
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
