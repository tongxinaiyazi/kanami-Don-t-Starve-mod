local M={}
local RPC="KLBQ_VAULT"
local sessions={}
local serial=0
local BEACON=require("klbq_kanami/bag").CORE
local store,upgrade

function M.CollectUseItem(item,doer,target,actions,right)
    if not target or target.prefab~="klbq_vault" or doer:HasTag("playerghost") then return end
    local ii=item.replica.inventoryitem
    -- Cursor prediction may precede the inventory item's owner replication.
    -- Execution below still checks the server's active item and actual owner.
    local inv=doer.replica.inventory
    if not ii or ii:IsLockedInSlot() or not inv or inv:GetActiveItem()~=item then return end
    if right then
        if item.prefab==BEACON and not target:HasTag("klbq_vault_upgraded") then
            actions[#actions+1]=upgrade
        end
    elseif ii:CanGoInContainer() and not ii:CanOnlyGoInPocket() and not ii:CanOnlyGoInPocketOrPocketContainers()
        and not item.replica.container and not item:HasTag("irreplaceable") and not item:HasTag("bundle") then
        actions[#actions+1]=store
    end
end

local function near(p,v)
    return p and p:IsValid() and p.userid and not p:HasTag("playerghost") and p.components.inventory
        and not p:HasTag("INLIMBO") and v and v:IsValid() and v.prefab=="klbq_vault"
        and p:GetDistanceSqToPoint(v:GetPosition())<=25
end

-- Pages stay private. Only the player's current session grants crafting access.
local function craftingVault(p)
    local s=sessions[p]
    if s and not s.vault.busy and near(p,s.vault.inst) then return s.vault end
end

local function installInventory(inv)
    local has,ingredients,remove=inv.Has,inv.GetCraftingIngredient,inv.RemoveItem
    function inv:Has(id,amount,all,...)
        local ok,n=has(self,id,amount,all,...)
        local v=all and craftingVault(self.inst)
        if not v then return ok,n end
        for _,page in ipairs(v.pages) do
            local _,extra=page.components.container:Has(id,amount,true)
            n=n+extra
        end
        return n>=amount,n
    end
    function inv:GetCraftingIngredient(id,amount,...)
        local plan=ingredients(self,id,amount,...)
        local v=craftingVault(self.inst)
        if v then
            for _,n in pairs(plan) do amount=amount-n end
            for _,page in ipairs(v.pages) do
                if amount<=0 then break end
                for item,n in pairs(page.components.container:GetCraftingIngredient(id,amount,true)) do
                    plan[item]=n
                    amount=amount-n
                end
            end
        end
        return plan
    end
    -- Gem Core builds its removal plan from FindCraftingItems instead of
    -- GetCraftingIngredient. Supply actual stack entities to its allocator.
    local find=inv.FindCraftingItems
    if find then
        function inv:FindCraftingItems(predicate,...)
            local items=find(self,predicate,...)
            local v=craftingVault(self.inst)
            if not v then return items end
            local function eligible(item)
                return not item:HasTag("nocrafting") and predicate(item)
            end
            for _,page in ipairs(v.pages) do
                local c=page.components.container
                if c.FindCraftingItems then
                    for _,item in ipairs(c:FindCraftingItems(eligible,true)) do
                        items[#items+1]=item
                    end
                end
            end
            return items
        end
    end
    function inv:RemoveItem(item,whole,all,keep,...)
        local owner=all and item and item.components.inventoryitem and item.components.inventoryitem.owner
        if owner and owner.prefab=="klbq_vault_page" and owner.vault and owner.vault==craftingVault(self.inst) then
            owner.vault.dirty=true
            return owner.components.container:RemoveItem(item,whole,nil,keep)
        end
        return remove(self,item,whole,all,keep,...)
    end
end

function M.Install(env)
    local G=env.GLOBAL
    local menu,token,parts,materials
    env.AddComponentPostInit("inventory",installInventory)
    env.AddClassPostConstruct("components/inventory_replica",function(inv)
        local has=inv.Has
        function inv:Has(id,amount,all,...)
            local ok,n=has(self,id,amount,all,...)
            local extra=all and materials and self.inst==G.ThePlayer and not self.inst.components.inventory and materials[id]
            if not extra then return ok,n end
            return n+extra>=amount,n+extra
        end
    end)
    local function updateMaterials(data)
        materials=data
        if G.ThePlayer then G.ThePlayer:PushEvent("refreshcrafting") end
    end
    local function receive(id,index,last,part)
        if index==0 then
            if token==id and menu then menu:Close() end
            return
        end
        if index==1 then parts={} end
        if not parts or index~=#parts+1 then return end
        parts[index]=part
        if index~=last then return end
        local data=json.decode(table.concat(parts))
        parts=nil
        if data.open then
            if menu then menu:Close() end
            token=id
            local hud=G.ThePlayer and G.ThePlayer.HUD
            if not (hud and hud.controls) then return end
            local Panel=require("widgets/klbq_vault")
            menu=hud.controls.containerroot:AddChild(Panel(function(...)
                env.SendModRPCToServer(env.GetModRPC(RPC,"request"),id,...)
            end,function()
                if token==id then menu,token=nil,nil updateMaterials(nil) end
            end))
        end
        if menu and token==id then menu:Display(data) updateMaterials(data.materials) end
    end
    env.AddClientModRPCHandler(RPC,"view",receive)
    local function send(s,index,last,part)
        if s.player==G.ThePlayer then
            receive(s.id,index,last,part)
        elseif s.player:IsValid() and s.player.userid then
            env.SendModRPCToClient(env.GetClientModRPC(RPC,"view"),s.player.userid,s.id,index,last,part)
        end
    end
    local function refresh(s,opening)
        local data=s.vault:View(s)
        data.open=opening
        data.message=s.message
        s.message=nil
        local bytes=json.encode(data)
        local chunks=math.ceil(#bytes/850)
        for i=1,chunks do send(s,i,chunks,bytes:sub((i-1)*850+1,i*850)) end
    end

    local function tick(v)
        local dirty=v.dirty
        v.dirty=false
        for player,s in pairs(v.viewers) do
            s.ticks=(s.ticks or 0)+1
            if not near(player,v.inst) then s.close()
            elseif dirty or s.changed or (s.ticks%25==0 and v:ConditionsChanged(s)) then
                s.ticks=0
                s.changed=false
                refresh(s)
            end
        end
        if not next(v.viewers) then v.task:Cancel() v.task=nil end
    end

    local function open(p,inst)
        if not near(p,inst) then return false end
        local v=inst.components.klbq_vault
        if not v or v.busy then return false end
        if sessions[p] then sessions[p].close() end
        serial=serial+1
        p._klbq_vault_favorites=p._klbq_vault_favorites or {}
        local s={id=serial,player=p,vault=v,group=1,row=0,query="",sort="count",favorites=p._klbq_vault_favorites}
        sessions[p],v.viewers[p]=s,s
        s.close=function()
            sessions[p],v.viewers[p]=nil,nil
            send(s,0,0,"")
        end
        if not v.task then v.task=inst:DoPeriodicTask(.2,function() tick(v) end) end
        refresh(s,true)
        return true
    end

    env.AddModRPCHandler(RPC,"request",function(p,id,op,a,b,c,sort)
        local s=sessions[p]
        if not s or s.id~=id then return end
        if op=="close" or not near(p,s.vault.inst) then s.close() return end
        if op=="view" and type(a)=="string" and #a<=192 and type(b)=="number" and b>=1 and b<=8
            and b==math.floor(b) and type(c)=="number" and c>=0 and c==math.floor(c) then
            s.query,s.group,s.row=require("klbq_kanami/search").Query(a),b,c
            s.sort=sort=="name" and "name" or "count"
            s.changed=true
        elseif op=="favorite" and s.visible[a] then
            local page=s.visible[a]
            if page:IsValid() and page.vault==s.vault then
                for _,item in pairs(page.components.container.slots) do
                    if item.GUID==a then
                        s.favorites[item.prefab]=not s.favorites[item.prefab] or nil
                        s.changed=true
                        return
                    end
                end
            end
        elseif (op=="take" or op=="cursor" or op=="put") and type(b)=="boolean" then
            if op=="put" then
                if type(a)~="table" or not G.EntityScript.is_instance(a) or not a:IsValid() then return end
                a=a.GUID
            elseif type(a)~="number" then return end
            local now=G.GetTime()
            if now<(s.nextmove or 0) then return end
            s.nextmove=now+.06
            if not s.vault:Mutate(p,op,a,b,s.visible) then
                s.message="无法转移，请检查剩余空间、物品状态和容器限制"
            end
        end
    end)
    env.AddClassPostConstruct("widgets/invslot",function(slot)
        local old=slot.OnControl
        slot.OnControl=function(self,control,down,...)
            if menu and down and control==G.CONTROL_ACCEPT and G.TheInput:IsControlPressed(G.CONTROL_FORCE_TRADE) then
                local inv=G.ThePlayer.replica.inventory
                if self.container==inv or (self.container and self.container==inv:GetOverflowContainer()) then
                    local item=self.container:GetItemInSlot(self.num)
                    if item then
                        menu.send("put",item,not G.TheInput:IsControlPressed(G.CONTROL_FORCE_STACK))
                        return true
                    end
                end
            end
            return old(self,control,down,...)
        end
    end)
    local function useHeld(act,isUpgrade)
        local p,box,item=act.doer,act.target,act.invobject
        if not G.TheWorld.ismastersim or not near(p,box) or not item or not item:IsValid() then return false end
        local vault,inv=box.components.klbq_vault,p.components.inventory
        local ii=item.components.inventoryitem
        if not vault or vault.busy or inv:GetActiveItem()~=item or not ii or ii.owner~=p or ii.islockedinslot then
            return false
        end
        if not isUpgrade then return vault:Mutate(p,"put",item.GUID,true,{}) end
        if item.prefab~=BEACON or vault.upgraded then return false end
        vault.busy=true
        local spent=inv:RemoveItem(item,false)
        if spent then
            spent:Remove()
            vault:Upgrade()
        end
        vault.busy=false
        return spent~=nil
    end
    store=G.Action({priority=3,distance=3,invalid_hold_action=true,mount_valid=true})
    store.id,store.str="KLBQ_VAULT_STORE","存入"
    store.fn=function(act) return useHeld(act,false) end
    env.AddAction(store)
    upgrade=G.Action({priority=4,distance=3,rmb=true,invalid_hold_action=true,mount_valid=true})
    upgrade.id,upgrade.str="KLBQ_VAULT_UPGRADE","升级超弦奇点"
    upgrade.fn=function(act) return useHeld(act,true) end
    env.AddAction(upgrade)
    -- Some inventory replacements skip the mod USEITEM collector. Rebuild
    -- only a missing vault action through the native picker and its filter.
    env.AddComponentPostInit("playeractionpicker",function(picker)
        local original=picker.GetUseItemActions
        picker.GetUseItemActions=function(self,target,item,right,...)
            local choices=original(self,target,item,right,...)
            if right and target and target.prefab=="klbq_vault" and item and item.prefab==BEACON
                and #choices==0 then
                local actions={}
                M.CollectUseItem(item,self.inst,target,actions,true)
                if #actions>0 then return self:SortActionList(actions,target,item) end
            end
            return choices
        end
    end)
    local action=G.Action({priority=2,distance=3,invalid_hold_action=true,mount_valid=true})
    action.id,action.str="KLBQ_VAULT_OPEN","打开"
    action.fn=function(act) return G.TheWorld.ismastersim and open(act.doer,act.target) or false end
    env.AddAction(action)
    env.AddComponentAction("SCENE","workable",function(inst,p,actions,right)
        if not right and inst.prefab=="klbq_vault" and p.replica.inventory and not p.replica.inventory:GetActiveItem() then
            actions[#actions+1]=action
        end
    end)
    for _,graph in ipairs({"wilson","wilson_client"}) do
        env.AddStategraphActionHandler(graph,G.ActionHandler(store,"doshortaction"))
        env.AddStategraphActionHandler(graph,G.ActionHandler(upgrade,"doshortaction"))
        env.AddStategraphActionHandler(graph,G.ActionHandler(action,"doshortaction"))
    end
end
return M
