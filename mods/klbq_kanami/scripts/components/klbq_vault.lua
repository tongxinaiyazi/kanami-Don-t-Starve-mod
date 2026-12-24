-- The placed chest owns the first 75 slots. Extensions use native containers
-- and share its open/close lifetime. A packed vault has no accessible chest.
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
end

function Vault:OpenPages(doer)
    local root=self.inst.components.container
    if not root or not root:IsOpenedBy(doer) then return end
    self.opening=doer
    for i=2,#self.pages do
        self.pages[i].components.container:Open(doer)
    end
    self.opening=nil
end

function Vault:EnsureSpace()
    local root=self.inst.components.container
    if not (root and self.upgraded and root:IsOpen()) or self.loading or self.busy then return end
    -- Upgraded layout shows 90 slots even with a nearly empty chest.
    if #self.pages==1 then self:AddPage() return end
    for _,page in ipairs(self.pages) do
        if not page.components.container:IsFull() then return end
    end
    self:AddPage()
end

function Vault:AttachChest()
    self:AddPage(self.inst)
    self.inst:ListenForEvent("onopen",function(_,data)
        self:EnsureSpace()
        self:OpenPages(data.doer)
    end)
    self.inst:ListenForEvent("onclose",function(_,data)
        for i=2,#self.pages do self.pages[i].components.container:Close(data.doer) end
    end)
end

function Vault:AddPage(page)
    if not page then
        page=SpawnPrefab("klbq_vault_page")
        page.entity:SetParent(self.inst.entity)
    end
    page.vault=self
    self.pages[#self.pages+1]=page
    local c=page.components.container
    local give=c.GiveItem
    c.GiveItem=function(container,item,slot,...)
        local vault=page.vault
        local stack=item and item.components.stackable
        -- GiveItem with an explicit slot skips the normal stack search. Let
        -- replacements enter their slot, then merge after ownership is set.
        -- World STORE and other mods address the building, even when its
        -- first page is full. Explicit slot operations always stay on that page.
        if vault and vault.upgraded and page==vault.inst and not slot and item
            and container:IsFull() and container:CanTakeItemInSlot(item) then
            local n=stack and stack:StackSize() or 1
            if container:CanAcceptCount(item,n)<n then
                for i=2,#vault.pages do
                    local dst=vault.pages[i].components.container
                    if dst:CanTakeItemInSlot(item) and dst:CanAcceptCount(item,n)>=n then
                        return dst:GiveItem(item,nil,...)
                    end
                end
                return vault:AddPage():GiveItem(item,nil,...)
            end
        end
        local ok=give(container,item,slot,...)
        if ok and stack and vault and not container.currentuser then
            vault.needsmerge=true
            if not vault.loading and not vault.busy then vault:Consolidate() end
        end
        if ok and vault then vault:EnsureSpace() end
        return ok
    end
    local root=self.inst.components.container
    if root and page~=self.inst then
        for opener in pairs(root.openlist) do self:OpenPages(opener) end
    end
    return c
end

function Vault:OnSave()
    local data,refs={upgraded=self.upgraded,pages={}},{}
    -- Native Container.OnSave writes the root independently. Old saves
    -- without native_root stored that page at pages[1] instead.
    data.native_root=self.pages[1]==self.inst or nil
    for i=data.native_root and 2 or 1,#self.pages do
        local saved,ids=self.pages[i].components.container:OnSave()
        if next(saved.items) then data.pages[#data.pages+1]=saved end
        for _,id in pairs(ids or {}) do refs[#refs+1]=id end
    end
    return data,refs
end

function Vault:OnLoad(data,newents)
    if not data then return end
    self.upgraded=data.upgraded==true
    self.loading=true
    for i,saved in ipairs(data.pages or {}) do
        local root=i==1 and not data.native_root and self.inst.components.container
        local c=root or self:AddPage()
        c:OnLoad(saved,newents)
    end
    self.loading=nil
    self:Consolidate()
    self:Appearance()
end

function Vault:CloseAll()
    if self.inst.components.container then self.inst.components.container:Close() end
end

function Vault:Dispose()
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
    if self.pages[1] and target.inst.components.container then
        for slot,item in pairs(self.pages[1].components.container.slots) do
            if not target.inst.components.container:CanTakeItemInSlot(item,slot) then return false end
        end
    end
    self.busy=true
    self:CloseAll()
    target.upgraded=self.upgraded
    target.loading=true
    -- Never reparent the actual building. Move its contents, retaining live
    -- item entities, skin, charges, perish timers and exact slot numbers.
    for i,page in ipairs(self.pages) do
        if i==1 and (page==self.inst or target.pages[1]==target.inst) then
            local src=page.components.container
            local dst=target.inst.components.container or target:AddPage()
            for slot=1,PAGE do
                local item=src:RemoveItemBySlot(slot)
                if item then dst:GiveItem(item,slot) end
            end
            if page~=self.inst then page:Remove() end
        else
            page.entity:SetParent(target.inst.entity)
            page.vault=target
            target.pages[#target.pages+1]=page
        end
    end
    self.pages={}
    target.loading=nil
    target:Appearance()
    self.inst:Remove()
    return true
end

return Vault
