local M = {CHARGE_COOLDOWN = 3, BASE_CAPACITY = 50}
local NAME = "klbq_string_armor"
local AMULET = "klbq_thermal_amulet"
local MATERIAL = "klbq_resource_base_string"
local CHARGE = 10
local COST = 4
local PURPLE_GEM = "purplegem"
local CAPACITY_PER_GEM = 5
local CAPACITY_LIMITS = {[50] = true, [75] = true, [100] = true, [150] = true, [200] = true}
local EPSILON = 1e-9

local charge_action
local upgrade_action
local capacity_limit = 100
local current_hit
local current_modifiers = setmetatable({}, {__mode = "k"})

function M.Configure(limit)
    if limit == "unlimited" then
        capacity_limit = math.huge
    else
        capacity_limit = CAPACITY_LIMITS[limit] and limit or 100
    end
end

function M.GetCapacityLimit()
    return capacity_limit
end

local function Pack(...)
    return {n = select("#", ...), ...}
end

local function GetWornArmor(inst)
    local inventory = inst.components.inventory
    local item = inventory and inventory.GetEquippedItem and inventory:GetEquippedItem(EQUIPSLOTS.BODY)
    local armor = item and item.components.klbq_string_armor
    return armor and armor.owner == inst and armor or nil
end

local function Flash(owner)
    local now = GetTime()
    if (owner._klbq_armor_fx_until or 0) > now then return end
    owner._klbq_armor_fx_until = now + .75
    local fx = SpawnPrefab("forcefieldfx")
    if fx then
        fx.persists = false
        fx.entity:SetParent(owner.entity)
        fx.Transform:SetPosition(0, .2, 0)
        fx:DoTaskInTime(.2, fx.kill_fx)
    end
end

local function RecordHarm(inst)
    inst._klbq_armor_readytime = GetTime() + M.CHARGE_COOLDOWN
end

local function CanAbsorb(health, cause)
    return not health._ignore_maxdamagetakenperhit and cause ~= "hunger"
        and cause ~= "builder" and cause ~= "statue_attune"
end

local function Absorb(health, amount, overtime, cause, afflicter, weapon)
    if amount >= 0 or not CanAbsorb(health, cause) then return amount end
    local owner = health.inst
    local armor = GetWornArmor(owner)
    if armor == nil or armor.shield <= 0 then return amount end

    local rest = amount + armor.shield
    armor:SetShield(math.max(0, rest))
    RecordHarm(owner)
    Flash(owner)
    health._klbq_armor_absorptions = (health._klbq_armor_absorptions or 0) + 1

    local remainder = rest < -EPSILON and -rest or 0
    local hit = current_hit
    if hit and hit.target == owner and hit.afflicter == afflicter and overtime == nil and hit.remainder == nil then
        hit.remainder = remainder
    elseif remainder == 0 then
        owner:PushEvent("blocked", {attacker = afflicter, damage = -amount, original_damage = -amount, weapon = weapon})
    end
    return remainder > 0 and -remainder or 0, true
end

local function InstallHealth(health)
    local delta = health.DoDelta
    health._klbq_armor_absorb = Absorb
    health.DoDelta = function(self, amount, overtime, cause, invincible, afflicter, ignore_absorb, ...)
        local armor = amount < 0 and GetWornArmor(self.inst)
        local absorbs = armor and armor.shield > 0 and CanAbsorb(self, cause)
        local previous = self.deltamodifierfn
        local inherited = previous and current_modifiers[previous]
        if not absorbs and not inherited then
            return delta(self, amount, overtime, cause, invincible, afflicter, ignore_absorb, ...)
        end

        -- The native modifier is after redirects, invulnerability and health
        -- absorption. Scope this composition to one DoDelta because characters
        -- like Wurt install and remove their own modifier throughout play.
        local original = previous
        if inherited then original = inherited.fn end
        local modifier = original
        if absorbs then
            modifier = function(inst, change, ot, why, ignore_invincible, source, skip_absorb)
                if self.deltamodifierfn == modifier then self.deltamodifierfn = original end
                if original then change = original(inst, change, ot, why, ignore_invincible, source, skip_absorb) end
                local cap = self.maxdamagetakenperhit
                if cap and change < cap and not self._ignore_maxdamagetakenperhit then change = cap end
                return (Absorb(self, change, ot, why, source))
            end
            current_modifiers[modifier] = {fn = original}
        end
        self.deltamodifierfn = modifier
        local result = Pack(pcall(delta, self, amount, overtime, cause, invincible, afflicter, ignore_absorb, ...))
        if self.deltamodifierfn == modifier or self.deltamodifierfn == original then self.deltamodifierfn = previous end
        if absorbs then current_modifiers[modifier] = nil end
        if not result[1] then error(result[2], 0) end
        return unpack(result, 2, result.n)
    end
end

local function WithCombatHit(combat, attack, attacker, damage, weapon, stimuli, special, from)
    local target = combat.inst
    local armor = GetWornArmor(target)
    local parent = current_hit
    if not parent and not (armor and armor.shield > 0) and combat.redirectdamagefn == nil then
        return attack(combat, attacker, damage, weapon, stimuli, special, from)
    end

    local hit = {target = target, afflicter = attacker == target and weapon or attacker}
    current_hit = hit
    local cleanups = {}
    local function Wrap(object, key, wrap)
        local old = object[key]
        if old == nil then return end
        local raw = rawget(object, key)
        local replacement = wrap(old)
        object[key] = replacement
        cleanups[#cleanups + 1] = function()
            if object[key] == replacement then object[key] = raw end
        end
    end
    local function IsArmorHit(data)
        return current_hit == hit and hit.remainder ~= nil and data and data.weapon == weapon
            and data.stimuli == stimuli and data.from_doattack == from
    end
    local function WrapEvents(entity)
        Wrap(entity, "PushEvent", function(old)
            return function(self, event, data, ...)
                if IsArmorHit(data) then
                    if self == target and event == "attacked" and data.attacker == attacker and data.original_damage == damage then
                        hit.hit_event = true
                        if hit.remainder == 0 then
                            return old(self, "blocked", {attacker = attacker, damage = data.damage,
                                original_damage = damage, weapon = weapon, stimuli = stimuli,
                                spdamage = data.spdamage, from_doattack = from}, ...)
                        end
                        data.damage = hit.remainder
                    elseif self == attacker and hit.hit_event and event == "onhitother" and data.target == target then
                        if hit.remainder == 0 then return end
                        data.damage = hit.remainder
                    end
                end
                return old(self, event, data, ...)
            end
        end)
    end

    -- Native combat still owns dodge, redirection, armor, sounds and any
    -- separate impact effects. Convert its hit notifications only if the
    -- final health sink confirms that our shield absorbed the entire hit.
    WrapEvents(target)
    if attacker and attacker ~= target then WrapEvents(attacker) end
    Wrap(combat, "onhitfn", function(old)
        return function(victim, source, amount, ...)
            if current_hit == hit and hit.hit_event and victim == target and source == attacker then
                if hit.remainder == 0 then return end
                amount = hit.remainder
            end
            return old(victim, source, amount, ...)
        end
    end)
    local attacker_combat = attacker and attacker.components.combat
    if attacker_combat then
        Wrap(attacker_combat, "onhitotherfn", function(old)
            return function(source, victim, amount, ...)
                if current_hit == hit and hit.hit_event and victim == target and source == attacker then
                    if hit.remainder == 0 then return end
                    amount = hit.remainder
                end
                return old(source, victim, amount, ...)
            end
        end)
    end
    local blocked_redirect = parent and combat.redirected_from == parent.target
    local result = Pack(pcall(attack, combat, attacker, damage, weapon, stimuli, special, from))
    for i = #cleanups, 1, -1 do cleanups[i]() end
    current_hit = parent
    if not result[1] then error(result[2], 0) end
    if blocked_redirect then parent.remainder = hit.remainder end
    if hit.remainder == 0 then return false end
    return unpack(result, 2, result.n)
end

local function InstallCombat(combat)
    local attack = combat.GetAttacked_Internal
    if not attack then return end
    combat._klbq_armor_hit = WithCombatHit
    combat.GetAttacked_Internal = function(self, ...)
        return WithCombatHit(self, attack, ...)
    end
end

local function InstallItemTooltip(tile)
    local item = tile.item
    local net = item and item._klbq_armor_shield
    if not net then return end
    local describe = tile.GetDescriptionString
    tile.GetDescriptionString = function(self)
        local text = describe(self)
        if text == "" then return text end
        local shield = string.format("%.2f", net:value()):gsub("0+$", ""):gsub("%.$", "")
        local capacity = math.max(M.BASE_CAPACITY, item._klbq_armor_capacity:value())
        return text .. "\n护盾 " .. shield .. " / " .. string.format("%.0f", capacity)
    end
    tile.inst:ListenForEvent("klbq_armor_shielddirty", function()
        if tile.focus then tile:UpdateTooltip() end
    end, item)
end

local function Consume(item, stack, count, used)
    if used < count then
        stack:Get(used):Remove()
    else
        item.components.inventoryitem:RemoveFromOwner(true)
        item:Remove()
    end
end

local function Spend(armor, item, stack, count, used)
    armor.spending = true
    local ok, err = pcall(Consume, item, stack, count, used)
    armor.spending = nil
    if not ok then error(err, 0) end
end

function M.Charge(doer, item, fuel)
    if item == nil or not item:IsValid() or doer == nil then return false end
    local carried = fuel and fuel:IsValid() and fuel.prefab == MATERIAL and fuel.components.inventoryitem
    if not carried or carried:GetGrandOwner() ~= doer then return false end
    if item.prefab == AMULET then
        local inv, health = doer.components.inventory, doer.components.health
        if item.spending or not inv or inv:GetEquippedItem(item.components.equippable.equipslot) ~= item
            or not health or health:IsDead() or doer:HasTag("playerghost") then return false end
        local stack = fuel.components.stackable
        local count = stack and stack:StackSize() or 1
        local used = math.min(count, item:GetStringSpace())
        if used <= 0 then return false, "吊坠没有空位了。" end
        Spend(item, fuel, stack, count, used)
        item:AddStrings(used, doer)
        return true
    end
    if item.prefab ~= NAME then return false end
    local armor = GetWornArmor(doer)
    local health = doer.components.health
    if armor == nil or armor.spending or item ~= armor.inst or health == nil or health:IsDead() or doer:HasTag("playerghost") then return false end
    local remaining = (doer._klbq_armor_readytime or 0) - GetTime()
    if remaining > 0 then return false, string.format("还需等待 %d 秒才能充能。", math.ceil(remaining)) end
    local space = math.floor((armor.max_shield - armor.shield + EPSILON) / CHARGE)
    if space <= 0 then return false, "护盾缺口不足 10 点。" end
    local stack = fuel.components.stackable
    local count = stack and stack:StackSize() or 1
    local charges = math.min(space, math.floor(count / COST))
    if charges <= 0 then return false, "充能需要至少 4 个基弦。" end
    Spend(armor, fuel, stack, count, charges * COST)
    armor:SetShield(armor.shield + charges * CHARGE)
    return true
end

function M.Upgrade(doer, item, gem)
    if not TheWorld.ismastersim or doer == nil or not doer:IsValid() or not doer:HasTag("player")
        or doer:HasTag("playerghost") or item == nil or item.prefab ~= NAME or not item:IsValid()
        or gem == nil or gem.prefab ~= PURPLE_GEM or not gem:IsValid() then return false end
    local health = doer.components.health
    local armor = item.components.klbq_string_armor
    local target = item.components.inventoryitem
    local source = gem.components.inventoryitem
    if health == nil or health:IsDead() or armor == nil or armor.spending
        or target == nil or target:GetGrandOwner() ~= doer or source == nil or source:GetGrandOwner() ~= doer then
        return false
    end
    local stack = gem.components.stackable
    local count = stack and stack:StackSize() or 1
    local used = math.min(count, math.floor((capacity_limit - armor.capacity) / CAPACITY_PER_GEM))
    if used <= 0 then return false end
    Spend(armor, gem, stack, count, used)
    armor:SetCapacity(armor.capacity + used * CAPACITY_PER_GEM)
    return true
end

function M.CollectChargeAction(fuel, doer, target, actions, right)
    if not right or not charge_action or fuel.prefab ~= MATERIAL or target == nil
        or (target.prefab ~= NAME and target.prefab ~= AMULET) or doer:HasTag("playerghost") then return end
    local slot = target.prefab == AMULET and (EQUIPSLOTS.NECK or EQUIPSLOTS.AMULET) or EQUIPSLOTS.BODY
    local item = fuel.replica.inventoryitem
    local inventory = doer.replica.inventory
    if item and item:IsGrandOwner(doer) and inventory and inventory:GetEquippedItem(slot) == target then
        actions[#actions + 1] = charge_action
    end
end

function M.CollectUpgradeAction(gem, doer, target, actions, right)
    if not right or not upgrade_action or gem.prefab ~= PURPLE_GEM or target == nil or target.prefab ~= NAME
        or doer:HasTag("playerghost") or not (target._klbq_armor_canupgrade and target._klbq_armor_canupgrade:value()) then
        return
    end
    local source = gem.replica.inventoryitem
    local item = target.replica.inventoryitem
    if source and source:IsGrandOwner(doer) and item and item:IsGrandOwner(doer) then
        actions[#actions + 1] = upgrade_action
    end
end

function M.Install(env, capacity)
    local G = env.GLOBAL
    M.Configure(capacity)
    env.AddComponentPostInit("health", InstallHealth)
    env.AddComponentPostInit("combat", InstallCombat)
    env.AddPlayerPostInit(function(inst)
        if not G.TheWorld.ismastersim then return end
        inst:ListenForEvent("healthdelta", function(owner, data)
            if data and data.newpercent < data.oldpercent then RecordHarm(owner) end
        end)
    end)
    env.AddClassPostConstruct("widgets/itemtile", InstallItemTooltip)

    charge_action = G.Action({priority = 3, rmb = true, do_not_locomote = true, mount_valid = true})
    charge_action.id = "KLBQ_CHARGE_STRING_ARMOR"
    charge_action.str = "给予基弦充能"
    charge_action.fn = function(act)
        if not G.TheWorld.ismastersim then return false end
        local ok, reason = M.Charge(act.doer, act.target, act.invobject)
        if reason then
            local talker = act.doer.components.talker
            if talker then talker:Say(reason, nil, true) end
            return true
        end
        return ok
    end
    upgrade_action = G.Action({priority = 3, rmb = true, do_not_locomote = true, mount_valid = true})
    upgrade_action.id = "KLBQ_UPGRADE_STRING_ARMOR"
    upgrade_action.str = "强化护盾容量"
    upgrade_action.fn = function(act)
        return M.Upgrade(act.doer, act.target, act.invobject)
    end
    for _, sg in ipairs({"wilson", "wilson_client"}) do
        env.AddStategraphActionHandler(sg, G.ActionHandler(charge_action, "doshortaction"))
        env.AddStategraphActionHandler(sg, G.ActionHandler(upgrade_action, "doshortaction"))
    end
    env.AddAction(charge_action)
    env.AddAction(upgrade_action)
end

return M
