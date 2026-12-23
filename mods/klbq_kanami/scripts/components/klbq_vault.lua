-- Real DST items remain in closed containers, including during transport.
-- A page is never individually saved or opened over the network.
local PAGE=75
local Vault=Class(function(self,inst)
    self.inst=inst
    self.pages={}
    self.upgraded=false
    self.viewers={}
    inst:ListenForEvent("player_despawn",function()
        for _,page in ipairs(self.pages) do page:PushEvent("player_despawn") end
    end)
    inst:ListenForEvent("onremove",function() self:Dispose() end)
end)

function Vault:Appearance()
    if self.upgraded then self.inst:AddTag("klbq_vault_upgraded")
    else self.inst:RemoveTag("klbq_vault_upgraded") end
    self.inst.AnimState:PlayAnimation(self.upgraded and "resonance" or "idle",true)
    local item=self.inst.components.inventoryitem
    if item then item:ChangeImageName(self.upgraded and "klbq_vault_gold" or "klbq_vault") end
end

function Vault:Upgrade()
    self.upgraded=true
    self:Appearance()
    self.dirty=true
end

-- Respect both instances' compatibility rules, including modded variants.
local function compatible(a,b)
    local x,y=a.components.stackable,b.components.stackable
    return x and y and a~=b and a.prefab==b.prefab and a.skinname==b.skinname
        and x:CanStackWith(b) and y:CanStackWith(a)
end

-- Keep partial stacks together across storage pages. Put handles freshness,
-- temperature, moisture, native maximum sizes and removal of consumed items.
function Vault:Consolidate()
    if not self.needsmerge or self.merging then return end
    self.needsmerge=nil
    self.merging=true
    local partial={}
    for _,page in ipairs(self.pages) do
        local slots=page.components.container.slots
        for i=1,PAGE do
            local item=slots[i]
            local stack=item and item.components.stackable
            if stack and not item.components.inventoryitem.islockedinslot then
                local pending=partial[item.prefab]
                if not pending then
                    pending={}
                    partial[item.prefab]=pending
                end
                for j=#pending,1,-1 do
                    local target=pending[j]
                    if compatible(target,item) then
                        local dst=target.components.stackable
                        dst:Put(item)
                        if dst:IsFull() then table.remove(pending,j) end
                        if not item:IsValid() then break end
                    end
                end
                if item:IsValid() and not stack:IsFull() then pending[#pending+1]=item end
            end
        end
    end
    self.merging=nil
    self.dirty=true
end

function Vault:AddPage()
    local page=SpawnPrefab("klbq_vault_page")
    page.entity:SetParent(self.inst.entity)
    page.vault=self
    self.pages[#self.pages+1]=page
    local c=page.components.container
    local give=c.GiveItem
    c.GiveItem=function(container,item,slot,...)
        local vault=page.vault
        local stack=item and item.components.stackable
        -- GiveItem with an explicit slot skips the normal stack search. Let
        -- replacements enter their slot, then merge after ownership is set.
        local ok=give(container,item,slot,...)
        if ok and stack and vault then
            vault.needsmerge=true
            vault.dirty=true
            if not vault.loading and not vault.busy then vault:Consolidate() end
        end
        return ok
    end
    return c
end

function Vault:OnSave()
    local data,refs={upgraded=self.upgraded,pages={}},{}
    for _,page in ipairs(self.pages) do
        local saved,ids=page.components.container:OnSave()
        if next(saved.items) then data.pages[#data.pages+1]=saved end
        for _,id in pairs(ids or {}) do refs[#refs+1]=id end
    end
    return data,refs
end

function Vault:OnLoad(data,newents)
    if not data then return end
    self.upgraded=data.upgraded==true
    self.loading=true
    for _,saved in ipairs(data.pages or {}) do self:AddPage():OnLoad(saved,newents) end
    self.loading=nil
    self:Consolidate()
    self:Appearance()
end

function Vault:CloseAll()
    while next(self.viewers) do
        local _,session=next(self.viewers)
        session.close()
    end
end

function Vault:Dispose()
    self:CloseAll()
    for _,page in ipairs(self.pages) do
        if page:IsValid() then
            -- Despawn after save (including shard migration) must not also
            -- leave the saved items on the ground. MoveTo has detached live pages.
            page.components.container:DestroyContents()
            page:Remove()
        end
    end
    self.pages={}
end

function Vault:MoveTo(target)
    if self.busy or not target or #target.pages>0 then return false end
    self.busy=true
    self:CloseAll()
    target.pages,target.upgraded=self.pages,self.upgraded
    self.pages={}
    for _,page in ipairs(target.pages) do
        page.entity:SetParent(target.inst.entity)
        page.vault=target
    end
    target:Appearance()
    self.inst:Remove()
    return true
end

local function count(item)
    return item.components.stackable and item.components.stackable:StackSize() or 1
end

local function allowed(item)
    local c=item.components
    local ii=c.inventoryitem
    return item.persists and ii and ii.cangoincontainer and not ii.islockedinslot
        and not c.container and not c.klbq_vault and not c.unwrappable and not c.bundler
        and not item:HasTag("bundle") and not item:HasTag("irreplaceable")
end

local function transfer(from,to,item,whole)
    local n=whole and count(item) or 1
    if to:CanAcceptCount(item,n)<n then return false end
    local moved=from:RemoveItem(item,whole)
    if not moved then return false end
    moved.prevslot,moved.prevcontainer=nil,nil
    if to:GiveItem(moved,nil,nil,false) then return true end
    if moved:IsValid() and not moved.components.inventoryitem.owner then from:GiveItem(moved) end
    return false
end

function Vault:Transfer(player,op,guid,whole,visible)
    local inv=player.components.inventory
    if op=="take" or op=="cursor" then
        local page=visible[guid]
        if not page or page.vault~=self or not page:IsValid() then return false end
        local c=page.components.container
        for _,item in pairs(c.slots) do
            if item.GUID==guid then
                if op=="take" then return transfer(c,inv,item,whole) end
                if inv:GetActiveItem() then return false end
                local moved
                if not whole and count(item)>1 then
                    moved=item.components.stackable:Get(math.floor(count(item)/2))
                else
                    moved=c:RemoveItem(item,true)
                end
                if not moved then return false end
                moved.prevslot,moved.prevcontainer=nil,nil
                inv:GiveActiveItem(moved)
                return true
            end
        end
    elseif op=="put" then
        local bag=inv:GetOverflowContainer()
        local active=inv.GetActiveItem and inv:GetActiveItem()
        for _,source in ipairs({inv,bag}) do
            local slots=source.itemslots or source.slots
            if source==inv and active and active.GUID==guid then slots={active} end
            for _,item in pairs(slots) do
                if item.GUID==guid and allowed(item) and item.components.inventoryitem.owner==source.inst then
                    local n=whole and count(item) or 1
                    for _,page in ipairs(self.pages) do
                        local c=page.components.container
                        if c:CanTakeItemInSlot(item) and c:CanAcceptCount(item,n)>=n then
                            return transfer(source,c,item,whole)
                        end
                    end
                    if self.upgraded or #self.pages==0 then
                        local c=self:AddPage()
                        if c:CanTakeItemInSlot(item) and transfer(source,c,item,whole) then return true end
                        if not next(c.slots) then table.remove(self.pages):Remove() end
                    end
                    return false
                end
            end
        end
    end
    return false
end

function Vault:Mutate(player,op,...)
    if self.busy then return false end
    self.busy=true
    local ok,result=pcall(self.Transfer,self,player,op,...)
    self.busy=false
    if ok and result and (op=="take" or op=="cursor") then self.needsmerge=true end
    self:Consolidate()
    self.dirty=true
    if not ok then print("[KLBQ_VAULT]",result) end
    return ok and result
end

local function matches(item,group,favorites)
    local c=item.components
    if group==1 then return true end
    if group==2 then return c.tool~=nil end
    if group==3 then return c.weapon~=nil end
    if group==4 then return c.armor or c.equippable and not c.tool and not c.weapon end
    if group==5 then return c.stackable and not c.edible and not c.perishable end
    if group==6 then return c.fueled or c.spellcaster or item:HasTag("magic") or item:HasTag("staff") end
    if group==7 then return c.edible or c.perishable or c.fertilizer or c.plantable or item:HasTag("deployedplant") end
    if group==8 then return favorites and favorites[item.prefab] end
end

local function condition(item)
    local c=item.components
    local source=c.armor or c.perishable or c.finiteuses or c.fueled
    if source then
        local value=math.max(0,math.min(1,source:GetPercent()))
        local stage=false
        if source==c.perishable and (c.edible or item:HasTag("show_spoilage")) then
            stage=item:HasTag("fresh") and "fresh" or item:HasTag("stale") and "stale" or "spoiled"
        end
        return math.ceil(value*100),stage,value
    end
    return false,false
end

function Vault:ConditionsChanged(session)
    for item,old in pairs(session.dynamic) do
        if not item:IsValid() or condition(item)~=old then return true end
    end
    return false
end

function Vault:View(session)
    local search=require("klbq_kanami/search")
    local found,groups,used,materials={},{},0,{}
    for _,page in ipairs(self.pages) do
        local slots=page.components.container.slots
        for i=1,PAGE do
            local item=slots[i]
            if item then
                used=used+1
                local id=item.prefab
                local name=STRINGS.NAMES[id:upper()] or id
                if not item:HasTag("nocrafting") then
                    materials[id]=(materials[id] or 0)+count(item)
                end
                if matches(item,session.group,session.favorites)
                    and (session.query=="" or search.Key(id,name):find(session.query,1,true)) then
                    local ii=item.components.inventoryitem
                    local key=id.."|"..(item.skinname or "").."|"..(ii.imagename or "")
                    local bucket=groups[key]
                    local entry
                    if bucket and item.components.stackable then
                        for _,candidate in ipairs(bucket) do
                            if compatible(candidate.item,item) and condition(candidate.item)==condition(item) then entry=candidate break end
                        end
                    end
                    if entry then
                        entry.n=entry.n+count(item)
                    else
                        entry={item=item,page=page,n=count(item),index=used}
                        found[#found+1]=entry
                        if self.upgraded and item.components.stackable then
                            bucket=bucket or {}
                            bucket[#bucket+1]=entry
                            groups[key]=bucket
                        end
                    end
                end
            end
        end
    end
    if session.sort then
        table.sort(found,function(a,b)
            if session.sort=="count" and a.n~=b.n then return a.n>b.n end
            if a.item.prefab~=b.item.prefab then return a.item.prefab<b.item.prefab end
            return a.index<b.index
        end)
    end
    local height=self.upgraded and 6 or 5
    local start=15*math.min(session.row or 0,math.max(0,math.ceil(#found/15)-height))
    local rows={}
    session.visible={}
    session.dynamic={}
    for i=start+1,math.min(#found,start+15*(height+1)) do
        local entry=found[i]
        local item=entry.item
        local ii=item.components.inventoryitem
        local percent,stage,value=condition(item)
        if percent then session.dynamic[item]=percent end
        rows[#rows+1]={item.GUID,item.prefab,entry.n,(ii.imagename or item.prefab)..".tex",
            ii.atlasname or "",session.favorites and session.favorites[item.prefab] or false,percent,stage,
            item.components.stackable~=nil,value or false,item:HasTag("hide_percentage")}
        session.visible[item.GUID]=entry.page
    end
    return {upgraded=self.upgraded,materials=materials,items=rows,start=start,used=used,total=#found}
end
return Vault
