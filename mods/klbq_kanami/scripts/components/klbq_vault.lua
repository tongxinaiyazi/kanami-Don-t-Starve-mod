-- A placed vault has one native container. Only the inaccessible packed
-- item uses storage pages. Keep the original page format for save compatibility.
local PAGE=75
local Vault=Class(function(self,inst)
    self.inst=inst
    self.pages={}
    self.upgraded=false
    inst:ListenForEvent("player_despawn",function()
        for _,page in ipairs(self.pages) do if page~=inst then page:PushEvent("player_despawn") end end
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
    self:EnsureSpace()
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
        for i=1,page.components.container:GetNumSlots() do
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

function Vault:Reserve(last)
    local c=self.inst.components.container
    while c:GetNumSlots()<last do self.grow(self.inst) end
end

function Vault:EnsureSpace()
    local c=self.inst.components.container
    if c and self.upgraded and not self.loading then
        if c:GetNumSlots()==PAGE or c:IsFull() then self.grow(self.inst) end
    end
end

-- EntityScript.OnSave runs after Container.OnSave. Partition those already
-- serialized records once, retaining all native save references. Older K/L
-- builds read pages[1] as the first page and have no container on the building.
local function saveChest(inst,data)
    local native,state=data.container,data.klbq_vault
    if not (state and native and native.items) then return end
    local pages=state.pages
    for slot,record in pairs(native.items) do
        local index=math.ceil(slot/PAGE)
        while #pages<index do pages[#pages+1]={items={}} end
        pages[index].items[(slot-1)%PAGE+1]=record
    end
    native.items=nil
    if not next(native) then data.container=nil end
end

function Vault:AttachChest(grow)
    self.grow=grow
    self:AddPage(self.inst)
    self.inst.OnSave=saveChest
    self.inst.OnPreLoad=function() self.loading=true end
    self.inst.OnLoad=function()
        self.loading=nil
        self:Consolidate()
        self:EnsureSpace()
    end
    self.inst:ListenForEvent("onopen",function() self:EnsureSpace() end)
    self.inst:ListenForEvent("stacksizechange",function() self.sortdirty=true end)
    self.inst:ListenForEvent("onclose",function() self:SortClosed() end)
end

-- Mirror the default grid order once, after the final opener has detached.
-- Reindex in place: no item leaves its owner or fires a pickup/drop action.
local function before(a,b)
    if a.count~=b.count then return a.count>b.count end
    if a.item.prefab~=b.item.prefab then return a.item.prefab<b.item.prefab end
    return a.slot<b.slot
end

function Vault:SortClosed()
    local c=self.inst.components.container
    if not self.sortdirty or self.busy or self.loading or self.disposing
        or not c or c:IsOpen() or c.readonlycontainer then return end
    self.needsmerge=true
    self:Consolidate()
    self.sortdirty=nil
    local entries,locked={},{}
    for i,item in pairs(c.slots) do
        if item.components.inventoryitem.islockedinslot then
            locked[i]=true
        else
            local stack=item.components.stackable
            entries[#entries+1]={item=item,slot=i,count=stack and stack:StackSize() or 1}
        end
    end
    table.sort(entries,before)
    local dest,nextslot={},1
    for _,entry in ipairs(entries) do
        while locked[nextslot] do nextslot=nextslot+1 end
        if entry.slot~=nextslot and not c:CanTakeItemInSlot(entry.item,nextslot) then return end
        dest[nextslot]=entry.item
        nextslot=nextslot+1
    end
    local data=self.inst.replica.container.classified
    for i=1,c:GetNumSlots() do
        if not locked[i] and c.slots[i]~=dest[i] then
            c.slots[i]=dest[i]
            data:SetSlotItem(i,dest[i])
        end
    end
    self.dirty=true
    self.inst:PushEvent("refresh")
end

function Vault:AddPage(page)
    if not page then
        assert(not self.inst.components.container, "placed vault can only grow its root")
        page=SpawnPrefab("klbq_vault_page")
        page.entity:SetParent(self.inst.entity)
    end
    page.vault=self
    self.pages[#self.pages+1]=page
    local c=page.components.container
    page:ListenForEvent("itemlose",function()
        if page.vault then page.vault.dirty=true page.vault.sortdirty=true end
    end)
    page:ListenForEvent("itemget",function()
        if page.vault then page.vault.dirty=true page.vault.sortdirty=true end
    end)
    local give=c.GiveItem
    c.GiveItem=function(container,item,slot,...)
        local vault=page.vault
        local stack=item and item.components.stackable
        local ok=give(container,item,slot,...)
        if ok and stack and vault and not container.currentuser and not vault.busy then
            vault.needsmerge=true
            vault.dirty=true
            if not vault.loading and not container:IsOpen() then vault:Consolidate() end
        end
        if ok and vault then vault:EnsureSpace() end
        return ok
    end
    return c
end

function Vault:OnSave()
    local data,refs={upgraded=self.upgraded,pages={}},{}
    if self.inst.components.container then return data,refs end
    for i,page in ipairs(self.pages) do
        local saved,ids=page.components.container:OnSave()
        data.pages[i]=saved
        for _,id in pairs(ids or {}) do refs[#refs+1]=id end
    end
    return data,refs
end

function Vault:OnLoad(data,newents)
    if not data then return end
    self.upgraded=data.upgraded==true
    self.loading=true
    local root=self.inst.components.container
    for i,saved in ipairs(data.pages or {}) do
        if root then
            -- 3.5.3 saved the first 75 records in the native component.
            local offset=(i-(data.native_root and 0 or 1))*PAGE
            local items={}
            for slot,record in pairs(saved.items or {}) do
                local index=offset+slot
                self:Reserve(index)
                items[index]=record
            end
            root:OnLoad({items=items},newents)
        else
            self:AddPage():OnLoad(saved,newents)
        end
    end
    if not root then
        self.loading=nil
        self:Consolidate()
    end
    self:Appearance()
end

function Vault:CloseAll()
    if self.inst.components.container then self.inst.components.container:Close() end
end

function Vault:Dispose()
    self.disposing=true
    self:CloseAll()
    for _,page in ipairs(self.pages) do
        if page:IsValid() then
            -- Despawn after save (including shard migration) must not also
            -- leave the saved items on the ground. MoveTo has detached live pages.
            page.components.container:DestroyContents()
            if page~=self.inst then page:Remove() end
        end
    end
    self.pages={}
end

function Vault:MoveTo(target)
    if self.busy or not target or #target.pages>0 and
        (#target.pages~=1 or target.pages[1]~=target.inst or not target.inst.components.container:IsEmpty()) then return false end
    local root=target.inst.components.container
    local moves={}
    for i,page in ipairs(self.pages) do
        local src=page.components.container
        for slot,item in pairs(src.slots) do
            local index=(i-1)*PAGE+slot
            local dst,pos=root,index
            if root then
                target:Reserve(index)
            else
                local n=math.ceil(index/PAGE)
                while #target.pages<n do target:AddPage() end
                dst=target.pages[n].components.container
                pos=(index-1)%PAGE+1
            end
            if not dst:CanTakeItemInSlot(item,pos) then return false end
            moves[#moves+1]={src=src,slot=slot,dst=dst,pos=pos}
        end
    end
    self.busy=true
    self:CloseAll()
    target.upgraded=self.upgraded
    target.loading=true
    for i,m in ipairs(moves) do
        local item=m.src:RemoveItemBySlot(m.slot)
        if not item or not m.dst:GiveItem(item,m.pos,nil,false) then
            if item then m.src:GiveItem(item,m.slot) end
            for j=i-1,1,-1 do
                local prev=moves[j]
                prev.src:GiveItem(prev.dst:RemoveItemBySlot(prev.pos),prev.slot)
            end
            self.busy,target.loading=false,nil
            return false
        end
    end
    target.loading=nil
    target:EnsureSpace()
    target:Appearance()
    self:Dispose()
    self.inst:Remove()
    return true
end

return Vault
