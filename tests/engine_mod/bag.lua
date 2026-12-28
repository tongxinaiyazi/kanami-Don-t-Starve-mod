-- Task-owned regression for crafting/equipping the spatial backpack. Actual
-- remote Replica + ContainerWidget:Open are covered by test_bag_client.py.
local G=GLOBAL
local assert,pcall,tostring,ipairs=G.assert,G.pcall,G.tostring,G.ipairs
modimport("bag_ui.lua")
function RunKanamiBagChecks(context)
    local p,check,eq=context.player,context.check,context.eq
    if not p.components.playercontroller then p:AddComponent("playercontroller") end
    if not p.components.playeractionpicker then p:AddComponent("playeractionpicker") end
    -- The parent harness owns its primary player and normal save/shutdown.
    -- Removing that registered actor immediately before shutdown can invalidate
    -- its pending native save. Only remove items created by this fixture.
    local owned={}
    local function Spawn(name)
        local inst=assert(G.SpawnPrefab(name));owned[#owned+1]=inst
        inst.entity:SetCanSleep(false);inst.Transform:SetPosition(p.Transform:GetWorldPosition())
        return inst
    end
    local inv=p.components.inventory
    check("vault crafting and condition",function()
        local box=Spawn("klbq_vault")
        local v=box.components.klbq_vault
        local page=box.components.container
        local axe,food,grass=Spawn("axe"),Spawn("berries"),Spawn("cutgrass")
        axe.components.finiteuses:SetPercent(.5)
        food.components.perishable:SetPercent(.25)
        grass.components.stackable:SetStackSize(4)
        assert(page:GiveItem(axe) and page:GiveItem(food) and page:GiveItem(grass))
        eq(page:GetItemInSlot(1).components.finiteuses:GetPercent(),.5)
        eq(page:GetItemInSlot(2).components.perishable:GetPercent(),.25)
        assert(not inv:Has("cutgrass",1,true))
        assert(box:HasTag("chest") and page.type=="chest" and page:GetNumSlots()==75)
        if not G.CanEntitySeeTarget(p,box) then
            G.print("[KLBQ_TEST] dark fixture, enable night vision for RUMMAGE")
            p.components.playervision:ForceNightVision(true)
        end
        assert(G.CanEntitySeeTarget(p,box),"vault out of sight")
        assert(G.ACTIONS.RUMMAGE.fn({doer=p,target=box}))
        assert(inv.opencontainers[box] and page:IsOpenedBy(p) and box.replica.container:IsOpenedBy(p))
        assert(box.replica.container:GetItemInSlot(3)==grass)
        local _,total=inv:Has("cutgrass",1,true)
        eq(total,4)
        assert(not inv:Has("cutgrass",1))
        local builder=p.components.builder
        assert(builder:CanBuild("rope"))
        local plan=builder:GetIngredients("rope")
        assert(plan.cutgrass and plan.cutgrass[grass]==3,"vault grass missing from removal plan")
        assert(builder:DoBuild("rope"))
        assert(inv:Has("rope",1))
        inv:ConsumeByName("rope",1)
        eq(grass.components.stackable:StackSize(),1)
        local _,remaining=inv:Has("cutgrass",1,true)
        eq(remaining,1)
        assert(not builder:CanBuild("rope"))
        local carried=Spawn("cutgrass")
        carried.components.stackable:SetStackSize(2)
        assert(inv:GiveItem(carried))
        assert(builder:DoBuild("rope"))
        assert(not grass:IsValid() and not carried:IsValid())
        inv:ConsumeByName("rope",1)
        local extra=Spawn("cutgrass")
        extra.components.stackable:SetStackSize(6)
        v:Upgrade()
        local second=page
        assert(second:GiveItem(extra,76))
        assert(inv.opencontainers[second.inst] and second:IsOpenedBy(p))
        for i=1,2 do
            assert(builder:CanBuild("rope") and builder:DoBuild("rope"))
            assert(inv:Has("rope",1))
            inv:ConsumeByName("rope",1)
            if i==1 then eq(extra.components.stackable:StackSize(),3) end
        end
        assert(not extra:IsValid() and not builder:CanBuild("rope"))
        assert(inv:Has("axe",1,true))
        assert(G.ACTIONS.RUMMAGE.fn({doer=p,target=box}))
        assert(not inv.opencontainers[box] and not inv.opencontainers[second.inst])
        assert(not inv:Has("axe",1,true))
        box:Remove()
    end)
    check("vault native slots, split and expansion",function()
        local box=Spawn("klbq_vault")
        local v=box.components.klbq_vault
        local root=box.components.container
        local seen,closed=0,0
        box:ListenForEvent("onopen",function(_,d) if d.doer==p then seen=seen+1 end end)
        box:ListenForEvent("onclose",function(_,d) if d.doer==p then closed=closed+1 end end)
        local items=Spawn("rocks")
        items.components.stackable:SetStackSize(9)
        assert(root:GiveItem(items,75))
        inv:Open()
        assert(inv:IsOpenedBy(p))
        root:Open(p)
        eq(seen,1)
        assert(box.replica.container:GetItemInSlot(75)==items and items.components.inventoryitem.owner==box)
        root:TakeActiveItemFromHalfOfSlot(75,p)
        eq(inv:GetActiveItem().components.stackable:StackSize(),4)
        eq(items.components.stackable:StackSize(),5)
        root:PutOneOfActiveItemInSlot(74,p)
        eq(inv:GetActiveItem().components.stackable:StackSize(),3)
        assert(root:GetItemInSlot(74))
        root:AddAllOfActiveItemToSlot(75,p)
        assert(not inv:GetActiveItem())
        eq(items.components.stackable:StackSize(),8)
        root:TakeActiveItemFromAllOfSlot(74,p)
        root:AddAllOfActiveItemToSlot(75,p)
        eq(items.components.stackable:StackSize(),9)
        v:Upgrade()
        for i=1,74 do assert(root:GiveItem(Spawn("axe"),i)) end
        eq(#v.pages,1)
        eq(root:GetNumSlots(),150)
        for i=76,150 do assert(root:GiveItem(Spawn("axe"),i)) end
        eq(root:GetNumSlots(),225)
        assert(root:GiveItem(Spawn("pickaxe")))
        assert(root.slots[151].prefab=="pickaxe")
        assert(root.slots[151].components.inventoryitem.owner==box)
        assert(box.replica.container.classified._items[151]:value()==root.slots[151])
        assert(inv.opencontainers[box])
        assert(inv:Has("pickaxe",1,true))
        local _,n=inv:Has("axe",1,true)
        eq(n,149)
        -- A second authoritative inventory exercises concurrent native
        -- openers without creating a second logged-in player.
        local visitor=Spawn("pigman")
        local guest=assert(visitor.components.inventory)
        root:Open(visitor)
        for _,page in ipairs(v.pages) do
            assert(guest.opencontainers[page] and page.components.container.opencount==2)
        end
        root:Close(visitor)
        assert(root.slots[75]==items and root.slots[151].prefab=="pickaxe","sorted with another opener")
        for _,page in ipairs(v.pages) do
            assert(not guest.opencontainers[page] and page.components.container:IsOpenedBy(p))
        end
        visitor:Remove()
        local other=Spawn("treasurechest")
        other.components.container:Open(p)
        eq(closed,1)
        assert(root.slots[1]==items and not v.sortdirty)
        assert(box.replica.container.classified._items[1]:value()==items)
        assert(items.components.inventoryitem.owner==box)
        for _,page in ipairs(v.pages) do assert(not inv.opencontainers[page]) end
        other.components.container:Close(p)
        other:Remove()
        local raw=box:GetSaveRecord()
        local copy=assert(G.SpawnSaveRecord(raw,{}))
        owned[#owned+1]=copy
        local restored=copy.components.klbq_vault
        eq(#restored.pages,1)
        eq(copy.components.container:NumItems(),151)
        assert(copy.components.container.slots[151].prefab=="pickaxe")
        copy:Remove()
        -- Recreate the 3.5.3 record with page one in the native component.
        raw.data.container=G.table.remove(raw.data.klbq_vault.pages,1)
        raw.data.klbq_vault.native_root=true
        local legacy=assert(G.SpawnSaveRecord(raw,{}))
        owned[#owned+1]=legacy
        local lc=legacy.components.container
        assert(lc.slots[1].components.stackable:StackSize()==9)
        local migrated=legacy.components.klbq_vault
        eq(#migrated.pages,1)
        assert(migrated.pages[1]==legacy and lc.slots[151].prefab=="pickaxe")
        lc:Open(p)
        local _,axes=inv:Has("axe",1,true)
        eq(axes,149)
        lc:Close(p)
        local again=legacy:GetSaveRecord()
        assert(not again.data.klbq_vault.native_root)
        eq(#again.data.klbq_vault.pages,3)
        legacy:Remove()
        box:Remove()
    end)
    check("U menu discovers current mod items without spawning them",function()
        local items=G.require("klbq_kanami/item_menu").Catalog(G)
        assert(items.goldnugget and items.greengem and items.klbq_finale,"missing ordinary item")
        assert(items.klbq_vault_pack and items.klbq_resource_memory_sequence,"missing unlisted item")
        assert(not items.deerclops and not items.klbq_kanami and not items.klbq_vault and not items.klbq_vault_page)
        local n=0
        for _ in G.pairs(items) do n=n+1 end
        G.print("[KLBQ_CATALOG]",n)
        assert(n>1200)
    end)
    check("vault general merging, excess, custom stack restrictions and cross-page saves",function()
        local box=Spawn("klbq_vault")
        local v=box.components.klbq_vault
        local first=box.components.container
        local function give(c,id,n,slot,variant)
            local obj=Spawn(id)
            obj.components.stackable:SetStackSize(n)
            if variant then
                obj.test_variant=variant
                obj.stackable_CanStackWithFn=function(a,b) return a.test_variant==b.test_variant end
            end
            assert(c:GiveItem(obj,slot))
            return obj
        end
        local logs=give(first,"log",2,1)
        local max=logs.components.stackable.maxsize
        give(first,"log",max-1,2)
        eq(logs.components.stackable:StackSize(),max)
        eq(first.slots[2].components.stackable:StackSize(),1)
        give(first,"klbq_resource_base_string",4,3)
        give(first,"klbq_resource_base_string",7,4)
        eq(first.slots[3].components.stackable:StackSize(),11)
        assert(not first.slots[4])
        give(first,"berries",3,5)
        give(first,"berries",4,6)
        eq(first.slots[5].components.stackable:StackSize(),7)
        assert(not first.slots[6])
        v:Upgrade()
        local second=first
        give(second,"log",3,76)
        eq(first.slots[2].components.stackable:StackSize(),4)
        assert(not second.slots[76])
        give(first,"flint",1,7,"a")
        give(second,"flint",2,77,"b")
        give(second,"flint",3,78,"a")
        assert(not second.slots[78])
        eq(first.slots[7].components.stackable:StackSize(),4)
        eq(second.slots[77].components.stackable:StackSize(),2)
        local raw=box:GetSaveRecord()
        raw.data.klbq_vault.pages[2].items[8]=Spawn("log"):GetSaveRecord()
        local copy=assert(G.SpawnSaveRecord(raw,{}))
        owned[#owned+1]=copy
        local newv=copy.components.klbq_vault
        local _,logs_total=copy.components.container:Has("log",1)
        eq(logs_total,max+5)
        assert(not copy.components.container.slots[83])
        copy:Remove()
        box:Remove()
    end)
    check("vault merges perish replacements and legacy rot on reload",function()
        local box=Spawn("klbq_vault")
        local page=box.components.container
        local a,b=Spawn("berries"),Spawn("carrot")
        a.components.stackable:SetStackSize(3)
        b.components.stackable:SetStackSize(5)
        assert(page:GiveItem(a,1) and page:GiveItem(b,2))
        a.components.perishable:Perish()
        b.components.perishable:Perish()
        assert(page.slots[1].prefab=="spoiled_food")
        eq(page.slots[1].components.stackable:StackSize(),8)
        assert(not page.slots[2])
        local raw=box:GetSaveRecord()
        -- Simulate an actual pre-container save with no native root.
        raw.data.klbq_vault.native_root=nil
        raw.data.container=nil
        local contents=raw.data.klbq_vault.pages[1].items
        local extra=Spawn("spoiled_food")
        contents[4]=extra:GetSaveRecord()
        local copy=assert(G.SpawnSaveRecord(raw,{}))
        owned[#owned+1]=copy
        local slots=copy.components.klbq_vault.pages[1].components.container.slots
        eq(slots[1].components.stackable:StackSize(),9)
        assert(not slots[2] and not slots[4])
        copy:Remove()
        box:Remove()
    end)
    for _,id in ipairs({"klbq_resource_stringsea_beacon","klbq_ember_core"}) do
    check("vault mouse action picker "..id,function()
        local target=Spawn("klbq_vault")
        local signal=Spawn(id)
        inv:GiveActiveItem(signal)
        local left,right=p.components.playeractionpicker:DoGetMouseActions(target:GetPosition(),target)
        assert(left and left.action.id=="STORE","single left")
        if id~="klbq_ember_core" then
            assert(not right or right.action.id~="KLBQ_VAULT_UPGRADE")
            assert(not G.ACTIONS.KLBQ_VAULT_UPGRADE.fn(left))
            assert(signal:IsValid() and not target.components.klbq_vault.upgraded)
            assert(left:Do() and not inv:GetActiveItem(),"resource deposit")
            target:Remove()
            return
        end
        assert(right and right.action.id=="KLBQ_VAULT_UPGRADE","single right")
        assert(right:Do() and target.components.klbq_vault.upgraded,"single upgrade")
        assert(not signal:IsValid() and not inv:GetActiveItem(),"single not consumed")
        target:Remove()
    end)
    end
    check("vault transfer, right-click upgrade, hammer pack and native save record",function()
        local box=Spawn("klbq_vault")
        local v=box.components.klbq_vault
        local gem=Spawn("greengem")
        gem.components.stackable:SetStackSize(3)
        local chest=box.components.container
        chest:Open(p)
        inv:GiveActiveItem(gem)
        chest:PutOneOfActiveItemInSlot(1,p)
        eq(gem.components.stackable:StackSize(),2)
        chest:AddAllOfActiveItemToSlot(1,p)
        eq(chest.slots[1].components.stackable:StackSize(),3)
        assert(not inv:GetActiveItem())
        local beacon=Spawn("klbq_ember_core")
        beacon.components.stackable:SetStackSize(3)
        inv:GiveActiveItem(beacon)
        local picker=p.components.playeractionpicker
        local left,right=picker:DoGetMouseActions(box:GetPosition(),box)
        assert(left and left.action.id=="STORE","beacon left is not store")
        assert(right and right.action.id=="KLBQ_VAULT_UPGRADE","beacon right is not upgrade")
        assert(not box.components.trader and not box:HasTag("alltrader"))
        assert(right:Do(),"upgrade")
        assert(v.upgraded and box:HasTag("klbq_vault_upgraded"))
        assert(inv:GetActiveItem()==beacon)
        eq(beacon.components.stackable:StackSize(),2)
        assert(not right.action.fn(right),"repeat upgrade consumed a beacon")
        eq(beacon.components.stackable:StackSize(),2)
        for _,choice in ipairs(picker:GetUseItemActions(box,beacon,true)) do
            assert(choice.action.id~="KLBQ_VAULT_UPGRADE")
        end
        left=picker:DoGetMouseActions(box:GetPosition(),box)
        assert(left:Do() and not inv:GetActiveItem())
        assert(v.pages[1].components.container.slots[2]==beacon)
        beacon:Remove()
        local food=Spawn("berries")
        food.components.perishable:SetPercent(.45)
        inv:GiveActiveItem(food)
        local put=picker:DoGetMouseActions(box:GetPosition(),box)
        assert(put and put.action.id=="STORE","ordinary item left is not store")
        assert(put:Do() and not inv:GetActiveItem())
        local tool=Spawn("axe")
        tool.components.finiteuses:SetUses(17)
        assert(inv:GiveItem(tool))
        inv:MoveItemFromAllOfSlot(inv:GetItemSlot(tool),box)
        assert(tool.components.inventoryitem.owner==box)
        local high=Spawn("pickaxe")
        assert(chest:GiveItem(high,146) and chest.slots[146]==high)
        local work=box.components.workable
        work:Destroy(tool)
        work:Destroy(p)
        work:WorkedBy(tool,100)
        work:WorkedBy_Internal(tool,100)
        assert(box:IsValid() and work:GetWorkLeft()==3,"non-player work damaged vault")
        local hammer=Spawn("hammer")
        for i=1,3 do
            if box:IsValid() then assert(G.ACTIONS.HAMMER.fn({doer=p,target=box,invobject=hammer})) end
        end
        -- An isolated world may already contain a vault from a previous run.
        -- Follow this item through packing instead of selecting a nearby box.
        local pack=assert(food.components.inventoryitem.owner.vault.inst,"no pack")
        assert(pack.prefab=="klbq_vault_pack")
        assert(pack.components.klbq_vault.pages[2].components.container.slots[71]==high)
        assert(not box:IsValid() and pack.components.klbq_vault.upgraded)
        assert(pack.components.inventoryitem.canbepickedup and inv:CanTakeItemInSlot(pack,1))
        assert(G.ACTIONS.PICKUP.fn({doer=p,target=pack}) and pack.components.inventoryitem.owner==p,"pack pickup")
        assert(not pack.components.klbq_vault.pages[1].components.container:CanTakeItemInSlot(pack))
        assert(inv:RemoveItem(pack,true)==pack)
        local saved=pack:GetSaveRecord()
        assert(saved.data.klbq_vault.pages[2].items[71].prefab=="pickaxe")
        pack:Remove()
        assert(not food:IsValid() and not tool:IsValid(),"packed items escaped during despawn")
        local copy=assert(G.SpawnSaveRecord(saved,{}))
        local carried=assert(copy.components.klbq_vault.pages[2].components.container.slots[71])
        copy.components.deployable.ondeploy(copy,p:GetPosition())
        local placed=assert(carried.components.inventoryitem.owner,"no redeployed vault")
        assert(placed.prefab=="klbq_vault")
        if placed~=G.c_find("klbq_vault") then G.print("[KLBQ_TEST] c_find returned a different vault") end
        owned[#owned+1]=placed
        local loaded=placed.components.klbq_vault
        assert(loaded.upgraded and placed:HasTag("klbq_vault_upgraded"))
        local page=loaded.pages[1].components.container
        assert(G.math.abs(page.slots[2].components.perishable:GetPercent()-.45)<.01)
        eq(page.slots[3].components.finiteuses:GetUses(),17)
        assert(page.slots[146].prefab=="pickaxe" and page.slots[146].components.inventoryitem.owner==placed)
        page:Open(p)
        page:MoveItemFromAllOfSlot(1,p,p)
        assert(not page.slots[1])
        page:Close(p)
        local returned=inv:FindItem(function(i) return i.prefab=="greengem" end)
        eq(returned.components.stackable:StackSize(),3)
        returned:Remove()
    end)
    check("vault final close merges, compacts and clears replicated slots",function()
        local box=Spawn("klbq_vault")
        local c=box.components.container
        local v=box.components.klbq_vault
        v:Upgrade()
        c:Open(p)
        local a,b,tool=Spawn("twigs"),Spawn("twigs"),Spawn("axe")
        assert(c:GiveItem(a,76) and c:GiveItem(b,92) and c:GiveItem(tool,140))
        assert(c.slots[76]==a and c.slots[92]==b)
        c:Close(p)
        local refs=box.replica.container.classified._items
        assert(c.slots[1]==a and c.slots[2]==tool and not b:IsValid())
        eq(a.components.stackable:StackSize(),2)
        assert(refs[1]:value()==a and refs[2]:value()==tool)
        assert(not refs[76]:value() and not refs[92]:value() and not refs[140]:value())
        assert(not v.sortdirty)
        c:Open(p)
        c:Close(p)
        assert(not v.sortdirty and c.slots[2]==tool)
        box:Remove()
    end)
    check("vault single chest 3000 slots and high-slot crafting",function()
        local box=Spawn("klbq_vault")
        local v=box.components.klbq_vault
        v:Upgrade()
        local c=box.components.container
        c:Open(p)
        for i=1,2999 do assert(c:GiveItem(G.SpawnPrefab("axe"),i)) end
        local grass=G.SpawnPrefab("cutgrass")
        grass.components.stackable:SetStackSize(9)
        assert(c:GiveItem(grass))
        eq(#v.pages,1)
        eq(c:NumItems(),3000)
        eq(c:GetNumSlots(),3075)
        eq(box.replica.container:GetNumSlots(),3075)
        assert(box.replica.container.classified._items[3000]:value()==grass)
        assert(grass.components.inventoryitem.owner==box)
        local _,count=inv:Has("axe",1,true)
        eq(count,2999)
        local builder=p.components.builder
        assert(builder:CanBuild("rope") and builder:DoBuild("rope"))
        eq(c.slots[3000].components.stackable:StackSize(),6)
        inv:ConsumeByName("rope",1)
        c:Close(p)
        local record=box:GetSaveRecord()
        box:Remove()
        local copy=assert(G.SpawnSaveRecord(record,{}))
        local saved=copy.components.container
        eq(saved:NumItems(),3000)
        eq(saved.slots[1].components.stackable:StackSize(),6)
        assert(saved.slots[1].components.inventoryitem.owner==copy)
        assert(saved.slots[3000].prefab=="axe" and saved.slots[3000].components.inventoryitem.owner==copy)
        copy:Remove()
    end)
    local bag,restored
    check("bag actual native Builder consumes materials and auto equips fourteen slots",function()
        local recipe=assert(G.GetValidRecipe("klbq_singularity"))
        for _,ing in ipairs(recipe.ingredients) do
            local item=Spawn(ing.type);item.components.stackable:SetStackSize(ing.amount)
            assert(inv:GiveItem(item))
        end
        p:ListenForEvent("builditem",function(_,data)if data.item.prefab=="klbq_singularity" then bag=data.item;owned[#owned+1]=bag end end)
        assert(p.components.builder:DoBuild("klbq_singularity"),"actual native craft failed")
        assert(bag and inv:GetEquippedItem(bag.components.equippable.equipslot)==bag)
        eq(bag.components.container:GetNumSlots(),14)
        local widget=assert(bag.replica.container:GetWidget(),"native replica widget is nil")
        eq(#widget.slotpos,14)
        assert(widget==G.require("containers").params.klbq_singularity.widget)
        for _,ing in ipairs(recipe.ingredients) do assert(not inv:Has(ing.type,1),"native craft did not consume ingredient") end
        assert(bag.components.container:IsOpenedBy(p),"auto equip did not open native container")
    end)
    check("bag native close reopen and both upgrades preserve its private layout",function()
        assert(bag,"craft failed")
        local slot=bag.components.equippable.equipslot
        bag.components.container:Close(p)
        assert(inv:Unequip(slot)==bag);assert(inv:Equip(bag))
        assert(bag.components.container:IsOpenedBy(p))
        local eye=Spawn("deerclops_eyeball");inv:GiveItem(eye)
        assert(bag.components.trader:AcceptGift(p,eye))
        assert(bag._klbq_eyeball:value());eq(#bag.replica.container:GetWidget().slotpos,14)
        local hat=Spawn("minerhat");hat.components.fueled:SetPercent(0);inv:GiveItem(hat)
        for _,right in ipairs({false,true}) do
            local choices=p.components.playeractionpicker:GetUseItemActions(bag,hat,right)
            assert(choices[1] and choices[1].action==G.ACTIONS.GIVE,"native mouse discovery selected STORE instead of GIVE")
        end
        local give=p.components.playeractionpicker:GetUseItemActions(bag,hat,false)[1]
        assert(G.ACTIONS.GIVE.fn(give))
        assert(not hat:IsValid(),"miner hat was not consumed")
        assert(bag._klbq_minerhat:value())
        assert(bag._klbq_light and bag._klbq_light:IsValid(),"equipped upgrade did not create light")
        assert(bag._klbq_light.prefab=="minerhatlight" and bag._klbq_light.entity:GetParent()==p)
        eq(bag._klbq_light.Light:GetRadius(),2.5)
        assert(not bag.components.fueled,"permanent bag light has a fuel cost")
        local light=bag._klbq_light
        assert(inv:Unequip(slot)==bag)
        assert(not light:IsValid() and bag._klbq_light==nil,"unequipped bag kept its light")
        assert(inv:Equip(bag))
        assert(bag._klbq_light and bag._klbq_light:IsValid())
        local extra=Spawn("minerhat");inv:GiveItem(extra)
        assert(not bag.components.trader:AcceptGift(p,extra))
        assert(extra:IsValid() and extra.components.inventoryitem.owner==p,"repeat upgrade consumed hat")
        local food=Spawn("berries");food.components.perishable:SetPercent(.4)
        assert(bag.components.container:GiveItem(food,14))
        local record=bag:GetSaveRecord()
        restored=assert(G.SpawnSaveRecord(record));owned[#owned+1]=restored
        eq(#restored.replica.container:GetWidget().slotpos,14)
        assert(restored._klbq_eyeball:value())
        assert(restored._klbq_minerhat:value() and restored._klbq_light==nil)
        assert(restored.components.container:GetItemInSlot(14).prefab=="berries")
    end)
    check("bag native miner hat first keeps eye upgrade and does not light on ground",function()
        local target=Spawn("klbq_singularity")
        local hat=Spawn("minerhat");inv:GiveItem(hat)
        assert(target.components.trader:AcceptGift(p,hat))
        assert(target._klbq_minerhat:value() and target._klbq_light==nil)
        local eye=Spawn("deerclops_eyeball");inv:GiveItem(eye)
        assert(target.components.trader:AcceptGift(p,eye))
        assert(target._klbq_eyeball:value() and target.components.trader.enabled)
    end)
    check("bag native gemstone stages, guaranteed Dragonfly core and save migration",function()
        local slot=assert(bag).components.equippable.equipslot
        local function Gift(name)
            local item=Spawn(name)
            assert(inv:GiveItem(item))
            local use=p.components.playeractionpicker:GetUseItemActions(bag,item,true)[1]
            assert(use and use.action==G.ACTIONS.GIVE,name.." native input did not choose GIVE")
            assert(G.ACTIONS.GIVE.fn(use),name.." was refused")
            assert(not item:IsValid(),name.." was not consumed")
        end
        for _=1,45 do Gift("redgem") end
        local red=Spawn("redgem");assert(inv:GiveItem(red))
        assert(not bag.components.trader:AcceptGift(p,red) and red:IsValid())
        eq(bag.components.armor:GetAbsorption(),.9)
        for i=1,5 do
            Gift("bluegem")
            eq(bag._klbq_light.Light:GetRadius(),2.5+i*.5)
        end
        local dragonfly=Spawn("dragonfly")
        local count=0
        for _,prefab in ipairs(dragonfly.components.lootdropper:GenerateLoot()) do
            if prefab=="klbq_ember_core" then count=count+1 end
        end
        eq(count,1)
        Gift("klbq_ember_core")
        eq(bag._klbq_light.Light:GetRadius(),5.5)
        local upgraded=assert(G.SpawnSaveRecord(bag:GetSaveRecord()));owned[#owned+1]=upgraded
        assert(upgraded._klbq_nightvision:value() and not upgraded._klbq_light)
        eq(upgraded.components.armor:GetAbsorption(),.9)
        assert(inv:Unequip(slot)==bag and inv:Equip(upgraded))
        eq(upgraded._klbq_light.Light:GetRadius(),5.5)
        assert(inv:Unequip(slot)==upgraded and inv:Equip(bag))
    end)
    check("memory sequence native inventory action and save roundtrip",function()
        local recipe=assert(G.GetValidRecipe("klbq_resource_memory_sequence"))
        eq(recipe.level.SCIENCE,2)
        local builder=p.components.builder
        local portable=assert(G.GetValidRecipe("icebox"))
        local station=assert(G.GetValidRecipe("klbq_ammo_doom"))
        assert(not builder:KnowsRecipe(portable) and not builder:KnowsRecipe(station))
        local sequence=Spawn("klbq_resource_memory_sequence")
        sequence.components.stackable:SetStackSize(2)
        assert(inv:GiveItem(sequence))
        local use=p.components.playeractionpicker:GetInventoryActions(sequence)[1]
        assert(use and use.action.id=="KLBQ_MEMORY_SEQUENCE","native inventory index did not offer use")
        assert(use.action.fn(use))
        eq(sequence.components.stackable:StackSize(),1)
        assert(not use.action.fn(use),"same player consumed another sequence")
        assert(builder:KnowsRecipe(portable) and not builder:KnowsRecipe(station))
        local saved={};p:OnSave(saved)
        assert(saved.klbq_memory_sequence==true)
        -- Directly reload the same flag on the test actor. Native Builder's
        -- own save format continues to carry its learned recipes.
        p._klbq_memory_sequence:set(false)
        assert(not builder:KnowsRecipe(portable))
        p:OnLoad(saved)
        assert(p._klbq_memory_sequence:value() and builder:KnowsRecipe(portable))
    end)
    G.TheWorld:DoTaskInTime(.25,function()
        check("bag native saved upgraded container opens after deferred loading",function()
            assert(restored,"save/load setup failed")
            local slot=restored.components.equippable.equipslot
            inv:Unequip(slot);assert(inv:Equip(restored))
            assert(restored.components.container:IsOpenedBy(p))
            assert(restored._klbq_light and restored._klbq_light:IsValid())
            assert(restored._klbq_light.entity:GetParent()==p)
            eq(restored.replica.container:GetNumSlots(),14)
            assert(restored.replica.container:GetWidget().animbank=="ui_krampusbag_2x8")
        end)
        RunKanamiBagUIChecks(context)
        check("bag fixture cleanup",function()
            for i=#owned,1,-1 do if owned[i]:IsValid() then owned[i]:Remove() end end
            assert(p:IsValid(),"parent harness player was removed before normal save")
        end)
        G.print("[KANAMI_TEST] COMPLETE")
        G.TheWorld:DoTaskInTime(1,function()G.c_shutdown(false)end)
    end)
end
