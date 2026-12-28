local G=GLOBAL
local assert,ipairs=G.assert,G.ipairs
function RunKanamiImprintChecks(context)
    local p,check,eq=context.player,context.check,context.eq
    local x,y,z=p.Transform:GetWorldPosition()
    local owned={}
    local function Spawn(name)
        local t=assert(G.SpawnPrefab(name),name);owned[#owned+1]=t
        t.Transform:SetPosition(x+4,y,z+4);return t
    end
    local function Give(name)
        local t=Spawn(name);assert(p.components.inventory:GiveItem(t));return t
    end
    p.components.health:SetInvincible(true);p:AddTag("notarget")
    p.components.inventory:Open()
    local item=Give("klbq_imprint_tool")
    local c=item.components.klbq_imprint
    local imprint=G.require("klbq_kanami/imprint")
    check("imprint pristine native item has no work actions or finite uses",function()
        assert(item.components.finiteuses==nil)
        eq(item.components.weapon.damage,17)
        for _,a in ipairs({G.ACTIONS.CHOP,G.ACTIONS.MINE,G.ACTIONS.DIG,G.ACTIONS.HAMMER}) do assert(not item.components.tool:CanDoAction(a)) end
        assert(item.AnimState:GetBuild()=="klbq_imprint_tool")
    end)
    check("multitool learns tough only, any remaining durability accepted",function()
        local sample=Give("multitool_axe_pickaxe");sample.components.finiteuses:SetUses(1)
        assert(item.components.trader:AcceptGift(p,sample))
        assert(not sample:IsValid());assert(item.components.tool:CanDoToughWork())
        assert(not item.components.tool:CanDoAction(G.ACTIONS.MINE))
        assert(not item.components.tool:CanDoAction(G.ACTIONS.CHOP))
    end)
    check("inventory imprint native action consumes gold samples once",function()
        for _,name in ipairs({"goldenaxe","goldenpickaxe","goldenshovel"}) do
            local sample=Give(name);sample.components.finiteuses:SetUses(1)
            assert(G.ACTIONS.KLBQ_IMPRINT.fn(G.BufferedAction(p,item,G.ACTIONS.KLBQ_IMPRINT,sample)))
            assert(not sample:IsValid())
            local duplicate=Give(name)
            assert(not G.ACTIONS.KLBQ_IMPRINT.fn(G.BufferedAction(p,item,G.ACTIONS.KLBQ_IMPRINT,duplicate)))
            assert(duplicate:IsValid());duplicate:Remove()
        end
        for _,a in ipairs({G.ACTIONS.CHOP,G.ACTIONS.MINE,G.ACTIONS.DIG}) do eq(item.components.tool:GetEffectiveness(a),1) end
    end)
    check("walrus tusk consumes one and grants cane speed only while held",function()
        assert(p.components.inventory:Equip(item))
        local locomotor=p.components.locomotor
        local normal=locomotor:GetSpeedMultiplier()
        local sample=Give("walrus_tusk")
        sample.components.stackable:SetStackSize(2)
        assert(G.ACTIONS.KLBQ_IMPRINT.fn(G.BufferedAction(p,item,G.ACTIONS.KLBQ_IMPRINT,sample)))
        eq(sample.components.stackable:StackSize(),1)
        eq(item.components.equippable.walkspeedmult,G.TUNING.CANE_SPEED_MULT)
        eq(locomotor:GetSpeedMultiplier(),normal*1.25)
        assert(imprint.Has(item,"speed"))
        assert(not item.components.trader:AcceptGift(p,sample))
        eq(sample.components.stackable:StackSize(),1)
        sample:Remove()
        assert(p.components.inventory:Unequip(G.EQUIPSLOTS.HANDS)==item)
        assert(p.components.inventory:GiveItem(item))
        eq(locomotor:GetSpeedMultiplier(),normal)
    end)
    check("native equip state and independent save record restore flags",function()
        assert(p.components.inventory:Equip(item))
        local copy=assert(G.SpawnSaveRecord(item:GetSaveRecord()));owned[#owned+1]=copy
        for _,key in ipairs(imprint.KEYS) do assert(imprint.Has(copy,key)) end
        assert(imprint.Has(copy,"speed"));eq(copy.components.equippable.walkspeedmult,1.25)
        local fresh=Spawn("klbq_imprint_tool")
        for _,key in ipairs(imprint.KEYS) do assert(not imprint.Has(fresh,key)) end
        copy:Remove();fresh:Remove()
    end)
    check("ground GIVE remains native and distance/hand protection reject without consuming",function()
        local t=Spawn("klbq_imprint_tool");t.Transform:SetPosition(x+1,y,z)
        local sample=Give("goldenaxe")
        assert(G.ACTIONS.GIVE.fn(G.BufferedAction(p,t,G.ACTIONS.GIVE,sample)))
        assert(not sample:IsValid());assert(imprint.Has(t,"chop"))
        local k=p.components.klbq_kanami
        local sample2=Give("goldenpickaxe");k.state.string=true
        assert(not t.components.trader:AcceptGift(p,sample2));assert(sample2:IsValid())
        k.state.string=false;k.state.deadlines.protect=G.GetTime()+30
        assert(not t.components.trader:AcceptGift(p,sample2));assert(sample2:IsValid())
        k.state.deadlines.protect=nil
        t:Remove();sample2:Remove()
    end)
    check("ground terminal accepts native tusk GIVE without tool durability",function()
        local t=Spawn("klbq_imprint_tool");t.Transform:SetPosition(x+1,y,z)
        local sample=Give("walrus_tusk")
        assert(sample.components.finiteuses==nil)
        assert(G.ACTIONS.GIVE.fn(G.BufferedAction(p,t,G.ACTIONS.GIVE,sample)))
        assert(not sample:IsValid() and imprint.Has(t,"speed"))
        t:Remove()
    end)
    check("native chop, dig and mining keep ordinary work and exactly one base reward",function()
        local tree=Spawn("evergreen");tree.components.workable:SetWorkLeft(1)
        assert(G.ACTIONS.CHOP.fn(G.BufferedAction(p,tree,G.ACTIONS.CHOP,item)))
        local sapling=Spawn("sapling")
        assert(G.ACTIONS.DIG.fn(G.BufferedAction(p,sapling,G.ACTIONS.DIG,item)))
        local rock=Spawn("rock1");rock.components.workable:SetWorkLeft(2)
        local drops=0;local old=rock.components.lootdropper.SpawnLootPrefab
        rock.components.lootdropper.SpawnLootPrefab=function(self,name,...)
            local t=old(self,name,...);if t then owned[#owned+1]=t end
            if name=="klbq_resource_base_string" then drops=drops+1 end
            return t
        end
        assert(G.ACTIONS.MINE.fn(G.BufferedAction(p,rock,G.ACTIONS.MINE,item)));eq(drops,0)
        -- Ordinary rocks must retain the world's mining speed modifier.
        local mult=p.components.workmultiplier:GetMultiplier(G.ACTIONS.MINE)
        eq(rock.components.workable.workleft,2-mult)
        for i=1,10 do
            if not rock:IsValid() then break end
            eq(drops,0)
            assert(G.ACTIONS.MINE.fn(G.BufferedAction(p,rock,G.ACTIONS.MINE,item)))
        end
        eq(drops,1)
        assert(item:IsValid())
    end)
    check("native tough-work recoil respects imprint qualification",function()
        local spike=Spawn("charliearena_spike")
        local fresh=Spawn("klbq_imprint_tool")
        assert(spike.components.workable:ShouldRecoil(p,fresh,1))
        assert(not spike.components.workable:ShouldRecoil(p,item,1))
    end)
    check("native boss generation preserves base loot and planned ring quantities",function()
        for _,v in ipairs({{"minotaur",6},{"daywalker",4},{"daywalker2",4}}) do
            local b=Spawn(v[1]);b:StopBrain("klbq_imprint_qa")
            local count=0
            for _,name in ipairs(b.components.lootdropper:GenerateLoot()) do
                if name=="klbq_resource_topology_ring" then count=count+1 end
            end
            eq(count,v[2]);b:Remove()
        end
    end)
    check("native material crafts and terminal craft spend exact ingredients",function()
        for _,v in ipairs({{"klbq_resource_base_string",8},{"klbq_resource_tracing_plate",1},{"klbq_resource_topology_ring",2},{"klbq_imprint_tool",1},{"klbq_region_score",1},{"turf_klbq_imprint",2}}) do
            -- Clear only resources created by this fixture before each recipe.
            for _,t in ipairs(owned) do
                if t:IsValid() and t~=item and t.components.inventoryitem and t.components.inventoryitem:GetGrandOwner()==p then t:Remove() end
            end
            local recipe=G.AllRecipes[v[1]]
            for _,ing in ipairs(recipe.ingredients) do
                local t=Give(ing.type);if t.components.stackable then t.components.stackable:SetStackSize(ing.amount) end
            end
            assert(p.components.builder:DoBuild(v[1]),v[1])
            for _,ing in ipairs(recipe.ingredients) do assert(not p.components.inventory:Has(ing.type,1),ing.type) end
            assert(p.components.inventory:Has(v[1],v[2]),v[1].." wrong output quantity")
            local product=p.components.inventory:FindItem(function(t)return t.prefab==v[1] end)
            owned[#owned+1]=product
        end
    end)
    check("region score book actions, tile and tree keep the selected biome through reload",function()
        local world,map=G.TheWorld,G.TheWorld.Map
        local regions=G.require("klbq_kanami/regions")
        local tile=assert(G.WORLD_TILES.KLBQ_IMPRINT)
        local score=Give("klbq_region_score")
        if not p.components.playercontroller then p:AddComponent("playercontroller") end
        if not p.components.playeractionpicker then p:AddComponent("playeractionpicker") end
        p.components.playeractionpicker:PushActionFilter(function(_,action)
            return not action.ghost_exclusive
        end,G.ACTION_FILTER_PRIORITIES.default)
        local terminal_actions=p.components.playeractionpicker:GetInventoryActions(item, true)
        for _,act in ipairs(terminal_actions) do assert(act.action~=G.ACTIONS.KLBQ_READ_REGION_SCORE) end
        assert(p.components.playeractionpicker:GetInventoryActions(score, true)[1].action==G.ACTIONS.KLBQ_READ_REGION_SCORE)
        score._klbq_regions:set("FOREST_AREA,DESERT_AREA,EMPTY_AREA")
        score._klbq_region:set("EMPTY_AREA")
        local copy=assert(G.SpawnSaveRecord(score:GetSaveRecord()))
        assert(regions.Select(copy._klbq_regions:value(),"FOREST_AREA"))
        assert(regions.Select(copy._klbq_regions:value(),"DESERT_AREA"))
        assert(copy._klbq_region:value()=="EMPTY_AREA")
        copy:Remove()
        local tx,ty=map:GetTileCoordsAtPoint(x, y, z)
        local cx,cy,cz=map:GetTileCenterPoint(tx,ty)
        local pos=G.Vector3(cx,cy,cz)
        local previous=map:GetTile(tx,ty)
        if previous==tile then previous=G.WORLD_TILES.DIRT end -- Reuse the isolated cluster after an interrupted fixture.
        map:SetTile(tx,ty,tile)
        assert(world.components.klbq_regiontiles~=nil)
        local ground_actions=p.components.playeractionpicker:GetPointActions(pos,score,true,nil)
        for _,act in ipairs(ground_actions) do assert(act.action~=G.ACTIONS.KLBQ_IMPRINT_REGION) end
        p.components.inventory:RemoveItem(score,true)
        p.components.inventory:GiveActiveItem(score)
        assert(score.components.inventoryitem:GetGrandOwner()==p)
        local act=p.components.playeractionpicker:GetPointActions(pos,score,true,nil)[1]
        assert(act~=nil,"native point picker did not offer imprint")
        assert(act.action==G.ACTIONS.KLBQ_IMPRINT_REGION)
        assert(act.action.fn(act))
        assert(regions.GetTile(world,map,tx,ty)=="EMPTY_AREA")
        local saved=assert(world.components.klbq_regiontiles:OnSave())
        assert(saved[tx..":"..ty]=="EMPTY_AREA")
        local seed=Spawn("tree_rock_seed")
        seed.components.deployable.ondeploy(seed,pos,p)
        local sapling
        for _,plant in ipairs(map:GetEntitiesOnTileAtPoint(cx,cy,cz)) do
            if plant.prefab=="tree_rock_sapling" then sapling=plant; break end
        end
        assert(sapling,"native deploy did not create the sapling")
        assert(sapling._klbq_planted_region=="EMPTY_AREA")
        local sapling_record=sapling:GetSaveRecord()
        sapling:Remove()
        sapling=assert(G.SpawnSaveRecord(sapling_record))
        sapling.Transform:SetPosition(cx,cy,cz)
        assert(sapling._klbq_planted_region=="EMPTY_AREA")
        regions.SetTile(world,map,tx,ty,"FOREST_AREA")
        sapling.components.timer:StopTimer("grow")
        local existing={}
        for _,v in ipairs(map:GetEntitiesOnTileAtPoint(cx,cy,cz)) do existing[v]=true end
        sapling:PushEvent("timerdone",{name="grow"})
        local tree
        for _,plant in pairs(G.Ents) do
            if (plant.prefab=="tree_rock1" or plant.prefab=="tree_rock2"
                or plant.prefab=="tree_rock1_short" or plant.prefab=="tree_rock2_short")
                and not existing[plant] and plant:GetDistanceSqToPoint(pos)<.01 then tree=plant; break end
        end
        assert(tree,"sapling did not spawn its tree")
        assert(tree.vine_loot,"new tree should have the planted region loot")
        for _,loot in ipairs(tree.vine_loot) do assert(loot=="EMPTY") end
        local tree_record=tree:GetSaveRecord()
        tree:Remove()
        tree=assert(G.SpawnSaveRecord(tree_record))
        for _,loot in ipairs(tree.vine_loot) do assert(loot=="EMPTY") end
        tree:Remove()
        map:SetTile(tx,ty,previous)
        assert(regions.GetTile(world,map,tx,ty)==nil)
    end)
    local map=G.TheWorld.Map
    local tx,ty=map:GetTileCoordsAtPoint(x,y,z)
    local cx,cy,cz=map:GetTileCenterPoint(tx,ty)
    local previous=map:GetTile(tx,ty)
    map:SetTile(tx,ty,G.WORLD_TILES.KLBQ_IMPRINT)
    local tree=Spawn("tree_rock1_short")
    tree.Transform:SetPosition(cx,cy,cz)
    local drops={}
    tree:ListenForEvent("loot_prefab_spawned",function(_,data)
        drops[#drops+1]=data.loot
    end)
    tree:OnLoad({vine_loot={"moonglass","moonrocknugget","redgem","bluegem","flint"}})
    local happy=G.require("klbq_kanami/happy").Active()
    check("imprint original loot snapshot for mining and shattering",function()
        local loot=tree.components.lootdropper
        local name=loot.chanceloottable
        for _,id in ipairs({"tree_rock1_mine","tree_rock1_mine_break"}) do
            loot:SetChanceLootTable(id)
            if happy then assert(G.LootTables["klbq_native_"..id][8][2]==1) end
            for i=1,24 do
                local seeds=0
                for _,v in ipairs(loot:GenerateLoot()) do if v=="tree_rock_seed" then seeds=seeds+1 end end
                assert(seeds==1 and loot.chanceloottable==id)
            end
        end
        loot:SetChanceLootTable(name)
    end)
    G.TheWorld:DoTaskInTime(.3,function()
        check("imprint tree native growth duration",function()
            local g=tree.components.growable
            assert(g.targettime-G.GetTime()<=2*G.TUNING.DAY_TIME_DEFAULT,"slow growth")
        end)
        check("imprint tree growth follows tile switches without rerolling",function()
            local g=tree.components.growable
            local deadline=g.targettime
            map:SetTile(tx,ty,previous)
            if happy and G.TUNING.TREE_ROCK.SAPLING_GROW_TIME.base>4*G.TUNING.DAY_TIME_DEFAULT then
                assert(g.targettime>deadline)
            end
            map:SetTile(tx,ty,G.WORLD_TILES.KLBQ_IMPRINT)
            eq(g.targettime,deadline)
            assert(tree.vine_loot[1]=="moonglass")
        end)
        check("imprint tree chop drops every saved vine slot",function()
            local w=tree.components.workable
            w:WorkedBy(p,w.workleft)
            assert(tree:HasTag("boulder") and #drops==6,"expected twig and five vine drops")
        end)
    end)
    G.TheWorld:DoTaskInTime(2,function()
        check("imprint vine drops survive delayed impact and mining",function()
            assert(#drops==6,"after fall "..#drops)
            for _,v in ipairs(drops) do assert(v:IsValid(),"lost "..v.prefab) end
            local w=tree.components.workable
            local before=w.workleft
            assert(G.ACTIONS.MINE.fn(G.BufferedAction(p,tree,G.ACTIONS.MINE,item)))
            eq(before-w.workleft,1)
            w:WorkedBy(p,w.workleft)
            local seeds=0
            for _,v in ipairs(drops) do if v.prefab=="tree_rock_seed" then seeds=seeds+1 end end
            assert(seeds==1,"seed count")
        end)
        map:SetTile(tx,ty,previous)
        for _,v in ipairs(drops) do if v:IsValid() then v:Remove() end end
        for _,t in ipairs(owned) do if t:IsValid() then t:Remove() end end
        p.components.health:SetInvincible(false);p:RemoveTag("notarget")
        print("[KANAMI_TEST] COMPLETE")
        G.TheWorld:DoTaskInTime(1,function()G.c_shutdown(false)end)
    end)
end
