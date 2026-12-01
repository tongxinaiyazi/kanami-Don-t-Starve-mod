local G = GLOBAL
local assert, ipairs, pairs = G.assert, G.ipairs, G.pairs

function RunKanamiGrowthChecks(context)
    local p, check, eq = context.player, context.check, context.eq
    local kanami = p.components.klbq_kanami
    local inventory, builder = p.components.inventory, p.components.builder
    local owned = {}
    local x, y, z = p.Transform:GetWorldPosition()

    local function Spawn(prefab, dx, dz)
        local item = assert(G.SpawnPrefab(prefab), prefab)
        owned[#owned + 1] = item
        item.Transform:SetPosition(x + (dx or 0), y, z + (dz or 0))
        return item
    end

    local function Stack(prefab, count, active)
        local item = Spawn(prefab)
        if count > 1 then item.components.stackable:SetStackSize(count) end
        if active then
            inventory:GiveActiveItem(item)
            assert(inventory:GetActiveItem() == item)
        else
            assert(inventory:GiveItem(item))
        end
        return item
    end

    local function Remove(item)
        if item:IsValid() then item:Remove() end
    end

    local function Restore(item)
        local copy = assert(G.SpawnSaveRecord(item:GetSaveRecord()))
        owned[#owned + 1] = copy
        return copy
    end

    local function Use(action, item, target)
        assert(action, "missing growth action")
        return action.fn(G.BufferedAction(p, target, action, item))
    end

    local function Reagents(recname)
        local recipe = assert(G.AllRecipes[recname], recname)
        local items = {}
        for _, ing in ipairs(recipe.ingredients) do
            items[#items + 1] = Stack(ing.type, ing.amount)
        end
        return recipe, items
    end

    p.components.health:SetInvincible(true)
    p:AddTag("notarget")
    p.entity:SetCanSleep(false)

    check("armor capacity uses held purple gems, persists, then charges above 50", function()
        local armor = Spawn("klbq_string_armor")
        assert(inventory:Equip(armor))
        local gems = Stack("purplegem", 13, true)
        assert(Use(G.ACTIONS.KLBQ_UPGRADE_STRING_ARMOR, gems, armor))
        eq(armor._klbq_armor_capacity:value(), 100)
        eq(armor._klbq_armor_shield:value(), 0)
        eq(gems.components.stackable:StackSize(), 3)
        Remove(gems)
        local fuel = Stack("klbq_resource_base_string", 40, true)
        assert(Use(G.ACTIONS.KLBQ_CHARGE_STRING_ARMOR, fuel, armor))
        eq(armor._klbq_armor_shield:value(), 100)
        local copy = Restore(armor)
        eq(copy._klbq_armor_capacity:value(), 100)
        eq(copy._klbq_armor_shield:value(), 100)
        Remove(armor); Remove(copy)
    end)

    check("imprint capacity changes native work without learning locked work", function()
        local tool = Spawn("klbq_imprint_tool", 1)
        local trader = tool.components.trader
        local gems = Stack("greengem", 6)
        assert(trader:AcceptGift(p, gems))
        eq(tool._klbq_imprint_greengems:value(), 4)
        eq(gems.components.stackable:StackSize(), 2)
        assert(not tool:HasTag("CHOP_tool"))
        assert(trader:AcceptGift(p, Stack("goldenaxe", 1)))
        eq(tool.components.tool:GetEffectiveness(G.ACTIONS.CHOP), 5)
        local copy = Restore(tool)
        eq(copy.components.tool:GetEffectiveness(G.ACTIONS.CHOP), 5)
        local tree = Spawn("evergreen", 2)
        if tree.components.workable:GetWorkLeft() < 7 then tree.components.workable:SetWorkLeft(7) end
        local before = tree.components.workable:GetWorkLeft()
        assert(Use(G.ACTIONS.CHOP, copy, tree))
        eq(tree.components.workable:GetWorkLeft(), before - 5)
        Remove(gems); Remove(tool); Remove(copy); Remove(tree)
    end)

    local bag
    check("orange gems upgrade the equipped bag incrementally and preserve excess", function()
        bag = Spawn("klbq_singularity", 1)
        assert(Use(G.ACTIONS.GIVE, Stack("orangegem", 2, true), bag))
        eq(bag._klbq_orangegems:value(), 2)
        local gems = Stack("orangegem", 6, true)
        assert(Use(G.ACTIONS.GIVE, gems, bag))
        eq(bag._klbq_orangegems:value(), 5)
        eq(gems.components.stackable:StackSize(), 3)
        local copy = Restore(bag)
        eq(copy._klbq_orangegems:value(), 5)
        assert(inventory:Equip(copy))
        assert(G.require("klbq_kanami/bag").GetPulseBag(inventory) == copy)
        Remove(gems); Remove(bag)
        bag = copy
    end)

    local first, second, shadow, hand, appearing_hand
    local pulse_hits = {}
    local rules = G.require("klbq_kanami/rules")
    check("one Bablo per use and the fourth fills the default ratio precisely", function()
        local cores = Stack("klbq_resource_bablo_crystal", 6, true)
        for _ = 1, 4 do assert(Use(G.ACTIONS.KLBQ_BABLO_USE, cores)) end
        eq(cores.components.stackable:StackSize(), 2)
        eq(rules.EchoFraction(kanami.state) * 1.5, .1)
        eq(rules.GlobalMultiplier(kanami.state), 1.04)
        local save = kanami:OnSave()
        local restored = rules.Load(save, G.GetTime() + 500)
        eq(rules.EchoFraction(restored) * 1.5, .1)
        eq(rules.GlobalMultiplier(restored), 1.04)
        Remove(cores)
    end)

    check("start upgraded X with Z and high sanity", function()
        assert(bag and bag:IsValid())
        first, second = Spawn("hound", 3), Spawn("spider", 4)
        shadow, hand, appearing_hand = Spawn("crawlinghorror", -4), Spawn("shadowchanneler", -3), Spawn("shadowchanneler", -2)
        shadow:StopBrain("klbq_growth_test")
        shadow.sg:GoToState("idle")
        hand:OnLoad() -- End the native spawn animation and its invulnerability.
        appearing_hand.AnimState:Pause()
        p.components.sanity:SetPercent(1)
        assert(not p.components.sanity:IsCrazy())
        assert(not p.components.combat:CanTarget(shadow))
        assert(not p.components.combat:CanTarget(hand))
        for _, target in ipairs({first, second, shadow, hand, appearing_hand}) do
            target:ListenForEvent("attacked", function(_, hit)
                if hit.stimuli == "klbq_domain_pulse" then
                    assert(hit.attacker == p)
                    pulse_hits[target] = (pulse_hits[target] or 0) + 1
                    eq(hit.original_damage, 5)
                end
            end)
        end
        for _, target in ipairs({first, second}) do
            target:StopBrain("klbq_growth_test")
            target.components.health:SetMaxHealth(1000)
        end
        first.components.health.absorb = .5
        assert(kanami:Cast("z"))
        assert(kanami:Cast("x"))
        eq(first.components.health.currenthealth, 1000)
        eq(second.components.health.currenthealth, 1000)
    end)

    p:DoTaskInTime(.75, function()
        check("X does not pulse before one second", function()
            eq(pulse_hits[first] or 0, 0)
            eq(pulse_hits[shadow] or 0, 0)
        end)
    end)

    p:DoTaskInTime(1.2, function()
        check("X pulse deals five, groups Echo, and reaches sanity-gated enemies", function()
            eq(pulse_hits[first] or 0, 1)
            eq(pulse_hits[second] or 0, 1)
            eq(pulse_hits[shadow] or 0, 1)
            assert(not p.components.sanity:IsCrazy())
            assert(hand.components.health:IsDead())
            assert(not appearing_hand.components.health:IsDead())
            -- First has 50% native absorption on both physical and planar
            -- channels. The health-percent true damage bypasses that armor.
            eq(first.components.health.currenthealth, 1000 - 2.5 - 3.9 - 99.75)
            eq(second.components.health.currenthealth, 1000 - 5 - 7.8 - 99.5)
            assert(kanami:Remaining("passive") > 1)
        end)
    end)

    p:DoTaskInTime(2.2, function()
        check("second X pulse respects group cooldown and unequip stops it", function()
            eq(pulse_hits[first] or 0, 2)
            eq(pulse_hits[second] or 0, 2)
            eq(second.components.health.currenthealth, 882.7)
            assert(inventory:Unequip(G.EQUIPSLOTS.BACK or G.EQUIPSLOTS.BODY) == bag)
        end)
    end)

    p:DoTaskInTime(3.2, function()
        check("removed pulse task cannot hit after unequip", function()
            eq(pulse_hits[second] or 0, 2)
            assert(kanami.domainpulsetask == nil)
        end)
    end)

    p:DoTaskInTime(3, function()
        check("owned native explosive scales both hits and groups Echo", function()
            local bomb = Spawn("pumpkin_bomb", 16)
            local targets = {Spawn("hound", 16, -1), Spawn("spider", 16, 1)}
            for _, target in ipairs(targets) do
                target:StopBrain("klbq_growth_test")
                target.components.health:SetMaxHealth(1000)
            end
            if not bomb.components.explosive then bomb:AddComponent("explosive") end
            local explosive = bomb.components.explosive
            explosive.explosivedamage, explosive.explosiverange = 20, 3
            explosive.skip_camera_flash, explosive.lightonexplode = true, false
            explosive:SetPvpAttacker(p)
            explosive:OnBurnt()
            for _, target in ipairs(targets) do
                eq(target.components.health.currenthealth, 1000 - 20.8 - 31.2 - 97.92)
                Remove(target)
            end
        end)
    end)

    check("terminal halves combine into the original terminal", function()
        local recipe = Reagents("klbq_resource_terminal_kanami")
        eq(#recipe.ingredients, 2)
        assert(builder:DoBuild(recipe.name, p:GetPosition()))
        local terminal = inventory:FindItem(function(item) return item.prefab == "klbq_resource_terminal_kanami" end)
        assert(terminal and terminal.AnimState:IsCurrentAnimation("klbq_resource_terminal_kanami"))
        Remove(terminal)
    end)

    local crystal_recipes = {"klbq_crystal_opalpreciousgem", "klbq_resource_bablo_crystal", "klbq_ammo_doom"}
    check("three native crystal builds require proximity or individual saved memory", function()
        local crystal = Spawn("klbq_crystal", 1)
        for _, name in ipairs(crystal_recipes) do
            local recipe = Reagents(name)
            assert(builder:DoBuild(recipe.name, p:GetPosition()), name)
        end
        assert(not p._klbq_memory_sequence:value())
        crystal.Transform:SetPosition(x + 30, y, z)
        builder:EvaluateTechTrees()
        local recipe = Reagents(crystal_recipes[1])
        assert(not builder:DoBuild(recipe.name, p:GetPosition()))
        assert(Use(G.ACTIONS.KLBQ_MEMORY_SEQUENCE, Stack("klbq_resource_memory_sequence", 1)))
        for _, name in ipairs(crystal_recipes) do assert(builder:KnowsRecipe(name), name) end
        assert(builder:DoBuild(recipe.name, p:GetPosition()))
        local data = {}
        p:OnSave(data)
        assert(data.klbq_memory_sequence and data.klbq_crystal_built == 7)
        p._klbq_memory_sequence:set(false)
        p._klbq_crystal_built:set(0)
        p:OnLoad(data)
        for _, name in ipairs(crystal_recipes) do assert(builder:KnowsRecipe(name), name) end
        Remove(crystal)
    end)

    local menu_builds = {}
    p:ListenForEvent("builditem", function(_, data)
        local name = data.recipe.name
        menu_builds[name] = (menu_builds[name] or 0) + 1
    end)
    inventory:Open()
    for i, name in ipairs(crystal_recipes) do
        p:DoTaskInTime(.5 + (i - 1) * 2, function()
            check("crafting menu requests memorized " .. name .. " away from crystal", function()
                assert(builder.accessible_tech_trees.KLBQ_STRING == 0)
                assert(inventory:IsOpenedBy(p))
                local recipe = Reagents(name)
                assert(builder:HasIngredients(recipe))
                builder:MakeRecipeFromMenu(recipe)
            end)
        end)
        p:DoTaskInTime(i * 2 + .4, function()
            check("crafting menu creates " .. name .. " away from crystal", function()
                eq(menu_builds[name] or 0, 1)
                local product = G.AllRecipes[name].product
                assert(inventory:FindItem(function(item) return item.prefab == product end))
            end)
        end)
    end

    local boss_loot, bosses = {}, {}
    local function Boss(prefab, dx, dz)
        local boss = Spawn(prefab, dx, dz)
        boss.entity:SetCanSleep(false)
        boss:StopBrain("klbq_growth_test")
        bosses[prefab] = boss
        local dropper = boss.components.lootdropper
        local spawn = dropper.SpawnLootPrefab
        dropper.SpawnLootPrefab = function(self, name, ...)
            local item = spawn(self, name, ...)
            if item then
                if name == "klbq_terminal_left" then assert(item.AnimState:IsCurrentAnimation("left_half"))
                elseif name == "klbq_terminal_right" then assert(item.AnimState:IsCurrentAnimation("right_half")) end
                boss_loot[name] = (boss_loot[name] or 0) + 1
                owned[#owned + 1] = item
            end
            return item
        end
        return boss
    end

    p:DoTaskInTime(.1, function()
        check("Boss intermediate or unrelated loot grants no terminal parts", function()
            local charlie = Boss("charlie_boss", 28, 0)
            for _, name in ipairs(charlie.components.lootdropper:GenerateLoot()) do
                assert(name ~= "klbq_resource_terminal_kanami")
            end
            Remove(charlie)
            Boss("shrouden", -24, 0)
            Boss("alterguardian_phase4_lunarrift", 25, 7)
        end)
    end)

    p:DoTaskInTime(.5, function()
        check("native final boss state timelines start", function()
            local shadow = assert(bosses.shrouden)
            local scion = assert(bosses.alterguardian_phase4_lunarrift)
            for _, boss in pairs({shadow, scion}) do
                boss.sg:GoToState("idle")
                boss.components.health:SetInvincible(false)
                boss.components.health:Kill()
                assert(boss.components.health:IsDead(), boss.prefab)
            end
            -- Run the actual final-state drop callbacks in a small test world.
            -- Skip the variable Wagstaff dialogue and arena camera sequence.
            scion.sg:GoToState("selfdestruct", false)
        end)
    end)

    p:DoTaskInTime(7, function()
        check("native Boss final timelines drop exactly one of each half", function()
            eq(boss_loot.klbq_terminal_left or 0, 1)
            eq(boss_loot.klbq_terminal_right or 0, 1)
            local shadow = assert(bosses.shrouden)
            if shadow:IsValid() then
                local copy = Restore(shadow)
                Remove(copy)
            end
        end)
        for _, item in ipairs(owned) do Remove(item) end
        context.done()
    end)
end
