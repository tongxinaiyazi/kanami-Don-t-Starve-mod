local Containers = require("containers")
local Damage = require("klbq_kanami/damage")
local Catalog = require("klbq_kanami/defense_catalog")

local M = {}
local TURRET = "klbq_meow_turret"
local WINDOW = "klbq_bulletproof_window"
local FUEL = "klbq_resource_base_string"
local DORMANT_TIMER = "klbq_window_dormant"
local DORMANT_TIME = 1800
local HEALTH_FLOOR = 0.000001
local REFLECTION = "klbq_window_reflection"
local RPC = "KLBQ_DEFENSE_FILTER"
local REACH = 5
local ROWS = 8
local SPECS = {
    [TURRET] = {health = 180, period = 2.5, radius = 16},
    [WINDOW] = {health = 3000, period = 3, radius = 12},
}
local REQUIRED_TAGS = {"_combat", "_health"}
local DEFAULT_TARGET_TAGS = {"hostile", "epic", "boss", "miniboss"}
local EXCLUDED_TAGS = {
    "INLIMBO", "player", "playerghost", "player_aligned", "companion", "domesticated",
    "saltlicker_salted", "structure", "wall", "fence",
    "gate", "boat", "nest", "spiderden", "hive", "nonliving", "notarget", "NOCLICK",
}

local function IsPlayerAligned(target)
    local seen = {}
    while target ~= nil and not seen[target] do
        seen[target] = true
        if target.isplayer or target.bedazzled
            or target:HasAnyTag("player", "player_aligned", "companion", "domesticated", "saltlicker_salted") then
            return true
        end
        local follower = target.components.follower
        if follower and follower.cached_player_leader_userid then return true end
        local inventoryitem = target.components.inventoryitem
        target = follower and follower:GetLeader() or inventoryitem and inventoryitem:GetGrandOwner()
    end
    return false
end

local function ValidKey(key)
    return type(key) == "string" and #key <= 64 and key:match("^[a-zA-Z0-9_]+$") ~= nil
end

local function IsCreature(target)
    return target ~= nil and target:IsValid() and not target:IsInLimbo()
        and ValidKey(target.prefab) and not target:HasAnyTag(unpack(EXCLUDED_TAGS))
        and target.components.combat ~= nil and target.components.health ~= nil
        and not target.components.health:IsDead() and not IsPlayerAligned(target)
end

local function CanActOn(inst, target, player_threat)
    if not IsCreature(target) then return false end
    local entries = inst._klbq_defense.entries
    return (player_threat or (not entries.blacklist[target.prefab]
        and (entries.whitelist[target.prefab] or target:HasAnyTag(unpack(DEFAULT_TARGET_TAGS)))))
        and inst.components.combat:CanTarget(target)
end

local function FindNearby(inst)
    local x, y, z = inst.Transform:GetWorldPosition()
    return TheSim:FindEntities(x, y, z, inst._klbq_defense.spec.radius, REQUIRED_TAGS, EXCLUDED_TAGS)
end

local function FuelInSlot(inst)
    local item = inst.components.container:GetItemInSlot(1)
    return item ~= nil and item.prefab == FUEL
end

local function Powered(inst)
    return inst._klbq_defense.uses > 0 or FuelInSlot(inst)
end

local function PayUse(inst)
    local state = inst._klbq_defense
    if state.uses > 0 then
        state.uses = state.uses - 1
    elseif FuelInSlot(inst) then
        -- Publish the remainder before consumption can issue the itemlose event.
        state.uses = 3
        inst.components.container:ConsumeByName(FUEL, 1)
    else
        return false
    end
    return true
end

local function SetAnimation(inst, animation)
    local state = inst._klbq_defense
    if state.animation ~= animation then
        state.animation = animation
        inst.AnimState:PlayAnimation(animation, true)
    end
end

local function CanMaintainTaunt(inst, target)
    local state = inst._klbq_defense
    return inst:IsValid() and not inst._klbq_destroying and not state.dormant and Powered(inst)
        and CanActOn(inst, target) and inst:GetDistanceSqToInst(target) <= state.spec.radius ^ 2
        and target.components.combat:CanTarget(inst)
end

local function HoldTaunt(inst, target, combat)
    local state = inst._klbq_defense
    if state.taunts[target] then return end
    local hooks = {}
    state.taunts[target] = hooks
    target._klbq_window_taunt = inst

    local function Hold()
        return state.taunts[target] == hooks and combat.target == inst and CanMaintainTaunt(inst, target)
    end

    local function Hook(name, when_held)
        local original = combat[name]
        if not original then return end
        local function wrapped(self, ...)
            if Hold() then return when_held(self, ...) end
            return original(self, ...)
        end
        hooks[name] = {original = rawget(combat, name), wrapped = wrapped}
        combat[name] = wrapped
    end

    -- A normal retarget or keep-target check must yield to the active taunt.
    Hook("SetTarget", function() end)
    Hook("DropTarget", function() end)
    Hook("keeptargetfn", function() return true end)
end

local function ReleaseTaunt(inst, target)
    local taunts = inst._klbq_defense.taunts
    local hooks = taunts[target]
    taunts[target] = nil
    local combat = target.components.combat
    if combat then
        for name, hook in pairs(hooks) do
            if combat[name] == hook.wrapped then combat[name] = hook.original end
        end
    end
    if target._klbq_window_taunt == inst then
        target._klbq_window_taunt = nil
        if target:IsValid() and combat and combat.target == inst then combat:SetTarget(nil) end
    end
end

local function DropExpiredTaunts(inst)
    for target in pairs(inst._klbq_defense.taunts) do
        if not CanMaintainTaunt(inst, target) then
            ReleaseTaunt(inst, target)
        end
    end
end

local function SetDormant(inst, dormant)
    local state = inst._klbq_defense
    state.dormant = dormant
    inst.components.health:SetInvincible(dormant)
    if dormant then
        inst:AddTag("notarget")
        inst:AddTag("noattack")
        DropExpiredTaunts(inst)
        SetAnimation(inst, "dormant")
    else
        inst:RemoveTag("notarget")
        inst:RemoveTag("noattack")
        SetAnimation(inst, "idle")
    end
end

local function EnterDormancy(inst)
    SetDormant(inst, true)
    local timer = inst.components.timer
    if not timer:TimerExists(DORMANT_TIMER) then
        timer:StartTimer(DORMANT_TIMER, DORMANT_TIME)
    end
end

local function WindowTick(inst)
    local state = inst._klbq_defense
    DropExpiredTaunts(inst)
    if state.dormant then return end
    if not Powered(inst) then
        SetAnimation(inst, "idle")
        return
    end

    for _, target in ipairs(FindNearby(inst)) do
        if CanActOn(inst, target) then
            local combat = target.components.combat
            local other = target._klbq_window_taunt
            if other and other ~= inst and not CanMaintainTaunt(other, target) then
                ReleaseTaunt(other, target)
                other = nil
            end
            if (other == nil or other == inst) and combat:CanTarget(inst) then
                combat:SetTarget(inst)
                if combat.target == inst then HoldTaunt(inst, target, combat) end
            end
        end
    end
    local health = inst.components.health
    if health.currenthealth < health.maxhealth then health:DoDelta(5) end
    SetAnimation(inst, "active")
end

local function TurretTick(inst)
    if Powered(inst) then
        local candidates = {}
        for _, target in ipairs(FindNearby(inst)) do
            local combat = target.components.combat
            local victim = combat and combat.target
            local health = victim and victim.components.health
            local priority = victim ~= nil and victim:IsValid() and not victim:IsInLimbo()
                and victim:HasTag("player") and not victim:HasTag("playerghost")
                and health ~= nil and not health:IsDead()
            if CanActOn(inst, target, priority) then
                candidates[#candidates + 1] = {
                    target = target, priority = priority, distance = inst:GetDistanceSqToInst(target),
                }
            end
        end
        table.sort(candidates, function(a, b)
            if a.priority ~= b.priority then return a.priority end
            return a.distance < b.distance or (a.distance == b.distance and a.target.GUID < b.target.GUID)
        end)
        if #candidates > 0 and PayUse(inst) then
            SetAnimation(inst, "active")
            for i = 1, math.min(4, #candidates) do
                Damage.Planar(inst, candidates[i].target, 42.5)
            end
            return
        end
    end
    SetAnimation(inst, "idle")
end

function M.Tick(inst)
    if inst._klbq_destroying then return end
    if inst.prefab == WINDOW then WindowTick(inst) else TurretTick(inst) end
end

local function ListKeys(inst, query)
    local keys, seen = {}, {}
    local function Add(key)
        if not seen[key] then
            seen[key] = true
            if query == nil or query == "" or Catalog.Match(key, query) then
                keys[#keys + 1] = key
            end
        end
    end
    for _, key in ipairs(Catalog.Keys()) do Add(key) end
    for _, entries in pairs(inst._klbq_defense.entries) do
        for key in pairs(entries) do Add(key) end
    end
    for _, target in ipairs(FindNearby(inst)) do
        if IsCreature(target) then Add(target.prefab) end
    end
    table.sort(keys)
    return keys, seen
end

function M.SetFilter(inst, mode, key)
    local state = inst._klbq_defense
    if mode ~= "blacklist" and mode ~= "whitelist" then return false end
    if key ~= nil then
        if not ValidKey(key) then return false end
        local _, known = ListKeys(inst)
        if not known[key] then return false end
        local entries = state.entries[mode]
        entries[key] = not entries[key] or nil
    end
    state.mode = mode
    if inst.prefab == WINDOW then DropExpiredTaunts(inst) end
    return true
end

local function SetupWindow(inst)
    local state = inst._klbq_defense
    local health = inst.components.health
    local native_setval = health.SetVal
    health.SetVal = function(self, value, cause, afflicter, ...)
        if state.dormant then return end
        local before = self.currenthealth
        local lethal = value <= 0
        local prior_minimum = self.minhealth
        if lethal then self:SetMinHealth(HEALTH_FLOOR) end
        native_setval(self, value, cause, afflicter, ...)
        if lethal then
            self:SetMinHealth(prior_minimum)
            EnterDormancy(inst)
        end
        local hit = state.hit
        if hit and afflicter == hit.attacker then
            local after = lethal and 0 or self.currenthealth
            hit.loss = hit.loss + math.max(0, before - after)
        end
    end

    local combat = inst.components.combat
    local native_attack = combat.GetAttacked_Internal
    combat.GetAttacked_Internal = function(self, attacker, damage, weapon, stimuli, ...)
        local previous = state.hit
        local hit = not inst._klbq_destroying and not state.dormant and stimuli ~= REFLECTION and CanActOn(inst, attacker)
            and {attacker = attacker, loss = 0} or nil
        state.hit = hit
        local result = native_attack(self, attacker, damage, weapon, stimuli, ...)
        state.hit = previous
        if hit and hit.loss > 0 and attacker:IsValid() and not attacker.components.health:IsDead()
            and PayUse(inst) then
            attacker.components.combat:GetAttacked(inst, hit.loss, nil, REFLECTION)
            DropExpiredTaunts(inst)
        end
        return result
    end

    -- Artificial LongUpdate jumps should not advance this elapsed simulation timer.
    inst.components.timer.LongUpdate = function() end
    inst:ListenForEvent("timerdone", function(_, data)
        if data.name == DORMANT_TIMER then
            SetDormant(inst, false)
            health:SetVal(health.maxhealth, "klbq_window_recovered")
        end
    end)
    inst:ListenForEvent("itemlose", DropExpiredTaunts)
    inst:ListenForEvent("onremove", function()
        for target in pairs(state.taunts) do ReleaseTaunt(inst, target) end
    end)
end

local function Save(inst, data)
    local state = inst._klbq_defense
    data.klbq_defense = {uses = state.uses, owner = state.owner, entries = state.entries}
end

local function Load(inst, data)
    local state = inst._klbq_defense
    local saved = data and data.klbq_defense
    if saved then
        state.uses = math.max(0, math.min(3, math.floor(tonumber(saved.uses) or 0)))
        state.owner = type(saved.owner) == "string" and saved.owner or nil
        for mode, entries in pairs(state.entries) do
            local stored = saved.entries and saved.entries[mode]
            if type(stored) == "table" then
                for key, selected in pairs(stored) do
                    if selected == true and ValidKey(key) then entries[key] = true end
                end
            end
        end
    end
    if inst.prefab == WINDOW and inst.components.timer:TimerExists(DORMANT_TIMER) then
        SetDormant(inst, true)
    end
end

local function Describe(inst)
    local health = inst.components.health
    local state = inst._klbq_defense
    if state.dormant then
        local seconds = math.max(0, math.ceil(inst.components.timer:GetTimeLeft(DORMANT_TIMER) or 0))
        return string.format("休眠中，%d 分 %02d 秒后完全修复。余力 %d 次。",
            math.floor(seconds / 60), seconds % 60, state.uses)
    end
    return string.format("耐久 %.0f / %d，余力 %d 次。", health.currenthealth, health.maxhealth, state.uses)
end

function M.Init(inst, prefab)
    inst._klbq_defense = {
        spec = SPECS[prefab],
        uses = 0,
        mode = "blacklist",
        entries = {blacklist = {}, whitelist = {}},
        taunts = {},
        animation = "idle",
    }
    inst.OnBuiltFn = function(_, builder)
        inst._klbq_defense.owner = builder and builder.userid
    end
    inst.OnSave = Save
    inst.OnLoad = Load
    inst.components.inspectable.getspecialdescription = Describe
    if prefab == WINDOW then SetupWindow(inst) end
end

function M.Spec(prefab)
    return SPECS[prefab]
end

local RequestFilter
local function ItemTest(_, item)
    return item ~= nil and item.prefab == FUEL
end

for prefab in pairs(SPECS) do
    Containers.params[prefab] = {
        type = "chest",
        acceptsstacks = true,
        excludefromcrafting = true,
        itemtestfn = ItemTest,
        widget = {
            slotpos = {Vector3(0, 0, 0)},
            animbank = "ui_chest_1x1",
            animbuild = "ui_chest_1x1",
            pos = Vector3(0, 160, 0),
            side_align_tip = 100,
            buttoninfo = {
                text = "黑/白名单",
                position = Vector3(0, -72, 0),
                fn = function(inst)
                    if RequestFilter then RequestFilter(inst, "open") end
                end,
            },
        },
    }
end

local function IsAdmin(doer)
    local client = doer.userid and TheNet:GetClientTableForUser(doer.userid)
    return client ~= nil and client.admin
end

local function CanEdit(inst, doer)
    return doer ~= nil and not doer:HasTag("playerghost")
        and doer:GetDistanceSqToInst(inst) <= REACH ^ 2
        and inst.components.container:IsOpenedBy(doer)
        and (IsAdmin(doer) or (doer.userid ~= nil and doer.userid == inst._klbq_defense.owner))
end

function M.Install(env)
    local G = env.GLOBAL
    local screen
    local function ShowList(inst, mode, page, pages, payload, opening, query)
        local player = G.ThePlayer
        if not (player and player.HUD and G.TheFrontEnd and inst and inst:IsValid()
            and inst.replica.container and inst.replica.container:IsOpenedBy(player)) then return end
        if opening then
            if screen ~= nil then screen:Close() end
            local FilterScreen = require("widgets/klbq_defense_filter")
            screen = FilterScreen(inst, function(command, list, key, index, search)
                RequestFilter(inst, command, list, key, index, search)
            end, function(closed)
                if screen == closed then screen = nil end
            end)
            G.TheFrontEnd:PushScreen(screen)
        end
        if screen and screen.structure == inst then screen:Apply(mode, page, pages, payload, query) end
    end

    RequestFilter = function(inst, command, mode, key, page, query)
        env.SendModRPCToServer(env.GetModRPC(RPC, "filter"), inst, command, mode or "", key or "", page or 1, query or "")
    end
    env.AddClientModRPCHandler(RPC, "list", ShowList)
    env.AddModRPCHandler(RPC, "filter", function(doer, inst, command, mode, key, page, query)
        if not (G.TheWorld and G.TheWorld.ismastersim and type(inst) == "table"
            and G.EntityScript.is_instance(inst) and inst:IsValid() and SPECS[inst.prefab]
            and inst._klbq_defense and not inst._klbq_destroying and inst.components.container
            and doer and doer:IsValid()) then return end
        local opening = command == "open"
        if opening then
            local now = G.GetTime()
            if (doer._klbq_defense_next_open or 0) > now then return end
            doer._klbq_defense_next_open = now + 0.15
        end
        if not CanEdit(inst, doer) then
            local talker = doer.components.talker
            if opening and talker then talker:Say("只有建造者和管理员可以编辑名单。") end
            return
        end
        local state = inst._klbq_defense
        if opening then
            mode, page, query = state.mode, 1, ""
        elseif (command ~= "page" and command ~= "toggle") or (mode ~= "blacklist" and mode ~= "whitelist") then
            return
        end
        if query == nil then query = "" end
        if type(query) ~= "string" or #query > 192 then return end
        query = query:match("^%s*(.-)%s*$")

        if command == "toggle" then
            if not ValidKey(key) then return end
            local now = G.GetTime()
            if (doer._klbq_defense_next_request or 0) > now or not M.SetFilter(inst, mode, key) then return end
            doer._klbq_defense_next_request = now + 0.15
        else
            state.mode = mode
        end

        local keys = ListKeys(inst, query)
        local pages = math.max(1, math.ceil(#keys / ROWS))
        page = type(page) == "number" and page == page and math.floor(page) or 1
        page = math.max(1, math.min(pages, page))
        local rows = {}
        for i = (page - 1) * ROWS + 1, math.min(page * ROWS, #keys) do
            local candidate = keys[i]
            rows[#rows + 1] = (state.entries[mode][candidate] and "+" or "-") .. candidate
        end
        local payload = table.concat(rows, "|")
        if doer == G.ThePlayer then
            ShowList(inst, mode, page, pages, payload, opening, query)
        elseif doer.userid then
            env.SendModRPCToClient(env.GetClientModRPC(RPC, "list"),
                doer.userid, inst, mode, page, pages, payload, opening, query)
        end
    end)
end

return M
