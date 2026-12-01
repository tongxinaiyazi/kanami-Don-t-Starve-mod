local G = GLOBAL
local assert, ipairs, next = G.assert, G.ipairs, G.next

function RunKanamiDefenseChecks(context)
    local player, check, eq = context.player, context.check, context.eq
    local defense = G.require("klbq_kanami/defenses")
    local armorlogic = G.require("klbq_kanami/string_armor")
    local x, y, z = player.Transform:GetWorldPosition()
    if player.components.playervision then
        player.components.playervision:ForceNightVision(true)
    else
        player:AddTag("canseeindark")
    end
    local owned = {}
    local function Spawn(name, dx, dz)
        local inst = assert(G.SpawnPrefab(name), name)
        owned[#owned + 1] = inst
        inst.Transform:SetPosition(x + (dx or 0), y, z + (dz or 0))
        return inst
    end
    local function Mob(name, dx, dz)
        local inst = Spawn(name, dx, dz)
        if inst.brain then inst.brain:Stop() end
        inst.components.health:SetMaxHealth(1000)
        return inst
    end
    local function Fuel(structure, count)
        local fuel = Spawn("klbq_resource_base_string")
        assert(count <= fuel.components.stackable.maxsize)
        fuel.components.stackable:SetStackSize(count)
        assert(structure.components.container:GiveItem(fuel, 1))
        return fuel
    end
    local function Restore(inst)
        local copy = assert(G.SpawnSaveRecord(inst:GetSaveRecord()))
        owned[#owned + 1] = copy
        return copy
    end
    local function HoldStack(name, count)
        local item = Spawn(name)
        item.components.stackable:SetStackSize(count)
        local inventory = player.components.inventory
        inventory:GiveActiveItem(item)
        assert(inventory:GetActiveItem() == item)
        return item
    end

    check("native held-stack charge and ruby upgrade preserve excess", function()
        local armor = Spawn("klbq_string_armor")
        local inventory = player.components.inventory
        assert(inventory:Equip(armor))
        local fuel = HoldStack("klbq_resource_base_string", 27)
        local action = G.ACTIONS.KLBQ_CHARGE_STRING_ARMOR
        assert(action.fn(G.BufferedAction(player, armor, action, fuel)))
        eq(armor._klbq_armor_shield:value(), 50)
        eq(fuel.components.stackable:StackSize(), 7)
        assert(not armorlogic.Charge(player, armor, fuel))
        assert(inventory:Unequip(G.EQUIPSLOTS.BODY) == armor)
        eq(armor._klbq_armor_shield:value(), 50)
        local copy = Restore(armor)
        assert(inventory:Equip(copy))
        eq(copy._klbq_armor_shield:value(), 50)
        fuel:Remove(); armor:Remove(); copy:Remove()

        local bag = Spawn("klbq_singularity", 2)
        bag:OnLoad({klbq_rubies = 43})
        local gems = HoldStack("redgem", 6)
        assert(G.ACTIONS.GIVE.fn(G.BufferedAction(player, bag, G.ACTIONS.GIVE, gems)))
        eq(bag._klbq_rubies:value(), 45)
        eq(gems.components.stackable:StackSize(), 4)
        gems:Remove(); bag:Remove()
    end)

    check("both buildings engage a native boss and honor blacklists", function()
        local tower = Spawn("klbq_meow_turret", -8)
        local window = Spawn("klbq_bulletproof_window", -10)
        -- The giant can receive entitysleep on spawn before being positioned.
        -- Outside winter, that event immediately removes an unprovoked deerclops.
        local attacks_offseason = G.TUNING.DEERCLOPS_ATTACKS_OFF_SEASON
        G.TUNING.DEERCLOPS_ATTACKS_OFF_SEASON = true
        local boss = Mob("deerclops", -12)
        G.TUNING.DEERCLOPS_ATTACKS_OFF_SEASON = attacks_offseason
        assert(boss:IsValid() and boss:HasTag("epic"))
        Fuel(tower, 1); Fuel(window, 1)
        assert(tower.components.combat:CanTarget(boss))
        defense.Tick(tower)
        assert(tower._klbq_defense.uses == 3, "native deerclops did not appear in turret scan")
        eq(boss.components.health.currenthealth, 957.5)
        defense.Tick(window)
        assert(boss.components.combat.target == window)
        window.components.combat:GetAttacked(boss, 75)
        eq(boss.components.health.currenthealth, 882.5)
        assert(defense.SetFilter(window, "blacklist", "deerclops"))
        assert(boss.components.combat.target ~= window)
        window.components.combat:GetAttacked(boss, 75)
        eq(boss.components.health.currenthealth, 882.5)
        defense.Tick(tower)
        eq(boss.components.health.currenthealth, 840)
        tower:Remove(); window:Remove(); boss:Remove()
    end)

    check("defense native open and stack filtering", function()
        local tower = Spawn("klbq_meow_turret", 2)
        local container = tower.components.container
        eq(container:GetNumSlots(), 1)
        assert(G.ACTIONS.RUMMAGE.fn(G.BufferedAction(player, tower, G.ACTIONS.RUMMAGE)))
        assert(container:IsOpenedBy(player))
        assert(not container:CanTakeItemInSlot(Spawn("rocks"), 1))
        local count = G.TUNING.STACK_SIZE_SMALLITEM >= 175 and 175 or G.TUNING.STACK_SIZE_SMALLITEM
        local fuel = Fuel(tower, count)
        eq(container:GetItemInSlot(1).components.stackable:StackSize(), count)
        assert(container:RemoveItemBySlot(1, true) == fuel)
        eq(fuel.components.stackable:StackSize(), count)
        assert(container:GiveItem(fuel, 1))
        tower.components.health:Kill()
        assert(fuel:IsValid() and not fuel:IsInLimbo())
        eq(fuel.components.stackable:StackSize(), count)
        if tower:IsValid() then tower:Remove() end
    end)

    check("defense target rules and exact planar volley fuel", function()
        local tower = Spawn("klbq_meow_turret", 25)
        local other = Spawn("klbq_meow_turret", 50)
        eq(tower.components.health.maxhealth, 180)
        local fuel = Fuel(tower, 2)
        local allowed = Mob("pigman", 26)
        local denied = Mob("hound", 25, 2)
        local pet = Mob("pigman", 25, 3)
        pet.components.follower:SetLeader(player)
        local den = Spawn("spiderden", 25, 4)
        local den_hp = den.components.health.currenthealth
        local hits = {}
        for i = 1, 5 do hits[i] = Mob("spider", 27 + i, 0) end
        assert(defense.SetFilter(tower, "whitelist", "pigman"))
        assert(defense.SetFilter(tower, "blacklist", "hound"))
        assert(next(other._klbq_defense.entries.blacklist) == nil)
        defense.Tick(tower)
        eq(fuel.components.stackable:StackSize(), 1)
        eq(allowed.components.health.currenthealth, 957.5)
        eq(denied.components.health.currenthealth, 1000)
        eq(pet.components.health.currenthealth, 1000)
        eq(den.components.health.currenthealth, den_hp)
        for i, mob in ipairs(hits) do eq(mob.components.health.currenthealth, i <= 3 and 957.5 or 1000) end
        denied.components.combat:SetTarget(player)
        assert(denied.components.combat.target == player)
        tower.components.container:RemoveItemBySlot(1, true)
        defense.Tick(tower)
        eq(denied.components.health.currenthealth, 957.5)
        for _ = 1, 2 do defense.Tick(tower) end
        eq(tower._klbq_defense.uses, 0)
        defense.Tick(tower)
        eq(allowed.components.health.currenthealth, 830)
        tower:Remove(); other:Remove()
    end)

    check("defense window taunt repair four reflections and dormancy", function()
        local window = Spawn("klbq_bulletproof_window", 65)
        local attacker = Mob("hound", 75)
        local health = window.components.health
        local combat = window.components.combat
        local fuel = Fuel(window, 1)
        eq(health.maxhealth, 3000)
        health:DoDelta(-20)
        defense.Tick(window)
        eq(health.currenthealth, 2985)
        assert(attacker.components.combat.target == window and fuel:IsValid())
        attacker.components.combat:SetTarget(player)
        attacker.components.combat:DropTarget()
        assert(attacker.components.combat.target == window)
        attacker.Transform:SetPosition(x + 78, y, z)
        defense.Tick(window)
        assert(attacker.components.combat.target ~= window)
        attacker.Transform:SetPosition(x + 67, y, z)
        defense.Tick(window)
        assert(attacker.components.combat.target == window)
        combat:GetAttacked(attacker, 12)
        assert(not fuel:IsValid())
        local copy = Restore(window)
        eq(copy._klbq_defense.uses, 3)
        copy:Remove()
        for _ = 1, 4 do combat:GetAttacked(attacker, 12) end
        eq(attacker.components.health.currenthealth, 952)
        defense.Tick(window)
        assert(attacker.components.combat.target ~= window)
        attacker.components.combat:SetTarget(player)
        assert(attacker.components.combat.target == player)
        Fuel(window, 2)
        health:DoDelta(15 - health.currenthealth)
        combat:GetAttacked(attacker, 25)
        eq(attacker.components.health.currenthealth, 937)
        local timer = window.components.timer
        local name = "klbq_window_dormant"
        assert(timer:TimerExists(name))
        eq(timer:GetTimeLeft(name), 1800)
        assert(window.components.container:GetItemInSlot(1))
        local sleeper = Restore(window)
        assert(sleeper.components.timer:TimerExists(name))
        eq(sleeper.components.timer:GetTimeLeft(name), 1800)
        eq(sleeper._klbq_defense.uses, 3)
        assert(sleeper.components.container:GetItemInSlot(1))
        window:Remove()
        sleeper.components.timer:SetTimeLeft(name, .15)
        context.waking = sleeper
    end)

    check("armor native other armor first and exact block preserves state", function()
        local inventory = player.components.inventory
        local health = player.components.health
        player.components.klbq_kanami.state.deadlines.protect = nil
        health:SetInvincible(false)
        health:SetPercent(1)
        local enemy = Mob("hound", 3)
        local armor = Spawn("klbq_string_armor")
        local hat = Spawn("footballhat")
        assert(inventory:Equip(armor))
        assert(inventory:Equip(hat))
        local stack = HoldStack("klbq_resource_base_string", 4)
        assert(armorlogic.Charge(player, armor, stack))
        eq(armor._klbq_armor_shield:value(), 10)
        local blocked, hit, landed = 0, 0, 0
        player:ListenForEvent("blocked", function() blocked = blocked + 1 end)
        player:ListenForEvent("attacked", function() hit = hit + 1 end)
        enemy:ListenForEvent("onhitother", function() landed = landed + 1 end)
        local condition = hat.components.armor.condition
        local hp = health.currenthealth
        local state = player.sg.currentstate
        player.components.combat:GetAttacked(enemy, 50)
        eq(health.currenthealth, hp)
        eq(armor._klbq_armor_shield:value(), 0)
        assert(hat.components.armor.condition < condition)
        eq(blocked, 1); eq(hit, 0); eq(landed, 0)
        assert(player.sg.currentstate == state)
        eq(player._klbq_armor_readytime - G.GetTime(), 3)
        stack = HoldStack("klbq_resource_base_string", 4)
        assert(not armorlogic.Charge(player, armor, stack))
        player._klbq_armor_readytime = 0
        assert(armorlogic.Charge(player, armor, stack))
        player.components.combat:GetAttacked(enemy, 75)
        eq(health.currenthealth, hp - 5)
        eq(blocked, 1); eq(hit, 1); eq(landed, 1)
        eq(armor._klbq_armor_shield:value(), 0)
        armor:Remove(); hat:Remove(); enemy:Remove()
    end)

    player:DoTaskInTime(.35, function()
        check("defense native dormancy timer resumes at full health", function()
            local window = assert(context.waking)
            eq(window.components.health.currenthealth, 3000)
            assert(not window.components.timer:TimerExists("klbq_window_dormant"))
        end)
        for _, inst in ipairs(owned) do if inst:IsValid() then inst:Remove() end end
        context.done()
    end)
end
