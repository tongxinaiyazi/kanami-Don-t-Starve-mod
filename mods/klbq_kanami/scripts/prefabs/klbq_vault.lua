local NAME="klbq_vault"
local assets={Asset("ANIM","anim/klbq_vault.zip")}
local containers=require("containers")
local slots={}
for i=1,75 do
    slots[i]=Vector3(((i-1)%15-7)*80,(2-math.floor((i-1)/15))*80,0)
end
-- Native admission already checks inventory restrictions. A magazine or bag
-- is valid cargo; only the vault itself and its transport parts are excluded.
local function accept(container,item)
    return item~=container.inst and item.prefab~=NAME
        and item.prefab~="klbq_vault_pack" and item.prefab~="klbq_vault_page"
end
for _,id in ipairs({NAME,"klbq_vault_page"}) do
    containers.params[id]={
        type=id==NAME and "chest" or "klbq_vault_extension",
        widget={slotpos=slots,pos=Vector3(0,0,0),bgatlas="images/global.xml",bgimage="square.tex"},
        itemtestfn=accept,
    }
end
containers.MAXITEMSLOTS=math.max(containers.MAXITEMSLOTS,#slots)

local function page()
    local inst=CreateEntity()
    inst.entity:AddTransform()
    inst.entity:AddNetwork()
    inst:AddTag("NOCLICK")
    inst:AddTag("NOBLOCK")
    inst.persists=false
    inst.entity:SetPristine()
    if not TheWorld.ismastersim then return inst end
    inst:AddComponent("container")
    local c=inst.components.container
    c:WidgetSetup("klbq_vault_page")
    c.canbeopened=false
    c.skipopensnd=true
    c.skipclosesnd=true
    c.skipautoclose=true
    return inst
end

local BLOCK="klbq_vault_segment"
-- Client: wait for both the native classified and initial slot registration.
-- Expose only a contiguous prefix even when segments arrive out of order.
local function attach(box)
    local rep=box.replica.container
    local data=rep and rep.classified
    if not data or not data._slottasks then return false end
    if box._klbq_data~=data then
        box._klbq_data=data
        box:ListenForEvent("onremove",function()
            if box._klbq_data==data then
                box._klbq_data=nil
                rep:SetNumSlots(#slots)
            end
        end,data)
    end
    local count=#slots
    for index,part in ipairs(box._klbq_segments) do
        for k,net in ipairs(part.refs) do data._items[count+k]=net end
        count=count+#slots
    end
    for i=#data._items,count+1,-1 do data._items[i]=nil end
    local resized=rep:GetNumSlots()~=count
    rep:SetNumSlots(count)
    if resized then box:PushEvent("klbq_vault_resize") end
    -- Reuse native refresh to clear predictions and rebuild the crafting HUD.
    if data._refreshtask then
        data._refreshtask:Cancel()
        data._refreshtask=nil
    end
    data:PushEvent("readonlycontainerdirty")
    return true
end
local function schedule(box)
    if not box._klbq_pending then
        box._klbq_pending=box:DoStaticTaskInTime(0,function()
            box._klbq_pending=nil
            if box:IsValid() then attach(box) end
        end)
    end
end
local function segment()
    local inst=CreateEntity()
    inst.entity:AddTransform()
    inst.entity:AddNetwork()
    inst.entity:Hide()
    inst:AddTag("CLASSIFIED")
    inst.persists=false
    inst.index=net_uint(inst.GUID,"klbq_vault.index","klbq_vault_indexdirty")
    inst.refs={}
    for i=1,#slots do
        inst.refs[i]=net_entity(inst.GUID,"klbq_vault.item"..i,"klbq_vault_fielddirty")
    end
    inst.entity:SetPristine()
    if not TheWorld.ismastersim then
        inst.OnEntityReplicated=function(self)
            local box=self.entity:GetParent()
            if not box or not box._klbq_segments then return end
            -- OnEntityReplicated can run before the initial net_uint arrives.
            -- Zero is the network default, never a valid extension number.
            local index
            local function register()
                local n=self.index:value()
                if n==0 or not box:IsValid() then return end
                if index and index~=n and box._klbq_segments[index]==self then
                    box._klbq_segments[index]=nil
                end
                index=n
                box._klbq_segments[n]=self
                schedule(box)
            end
            self:ListenForEvent("klbq_vault_indexdirty",register)
            self:ListenForEvent("klbq_vault_fielddirty",function()
                if not index then register()
                elseif box:IsValid() and box._klbq_segments[index]==self then schedule(box) end
            end)
            self:ListenForEvent("onremove",function()
                if index and box:IsValid() and box._klbq_segments[index]==self then
                    box._klbq_segments[index]=nil
                    attach(box)
                end
            end)
            register()
            if not index then self:DoStaticTaskInTime(0,register) end
        end
    end
    return inst
end
local function audience(box)
    local c=box.components.container
    if c.opencount==0 then return box end
    if c.opencount==1 then return next(c.openlist) end
    return nil
end
local function target(box)
    local player=audience(box)
    for _,part in ipairs(box._klbq_segments) do part.Network:SetClassifiedTarget(player) end
end
local function grow(box)
    local c=box.components.container
    local rep=box.replica.container
    local n=c:GetNumSlots()
    local part=box:SpawnChild(BLOCK)
    table.insert(box._klbq_segments,part)
    part.index:set(#box._klbq_segments)
    local who=audience(box)
    part.Network:SetClassifiedTarget(who)
    for i,ref in ipairs(part.refs) do rep.classified._items[n+i]=ref end
    removesetter(c,"numslots")
    c:SetNumSlots(n+#slots)
    makereadonly(c,"numslots")
    rep:SetNumSlots(n+#slots)
    box:PushEvent("klbq_vault_resize")
end
local function relocate(inst,id,pt)
    local target=SpawnPrefab(id)
    if not target then return false end
    target.Transform:SetPosition(pt:Get())
    if inst.components.klbq_vault:MoveTo(target.components.klbq_vault) then return true end
    target:Remove()
    return false
end

local function playerWork(_,worker)
    return worker and worker:IsValid() and worker:HasTag("player") and not worker:HasTag("playerghost") and 1 or 0
end

local function make(packed)
    local inst=CreateEntity()
    inst.entity:AddTransform()
    inst.entity:AddAnimState()
    inst.entity:AddNetwork()
    if packed then
        MakeInventoryPhysics(inst)
        inst.Transform:SetScale(.38,.38,.38)
        inst:AddTag("nonbundleable")
    else
        MakeObstaclePhysics(inst,.53)
        inst:AddTag("structure")
        inst:AddTag("chest")
        inst._klbq_segments={}
        if not TheWorld.ismastersim then
            inst:ListenForEvent("refresh",function()
                local rep=inst.replica.container
                if next(inst._klbq_segments) and rep and inst._klbq_data~=rep.classified then schedule(inst) end
            end)
        end
    end
    inst.AnimState:SetBank(NAME)
    inst.AnimState:SetBuild(NAME)
    inst.AnimState:PlayAnimation("idle",true)
    inst.entity:SetPristine()
    if not TheWorld.ismastersim then return inst end
    inst:AddComponent("inspectable")
    inst:AddComponent("klbq_vault")
    if packed then
        inst:AddComponent("inventoryitem")
        inst.components.inventoryitem.atlasname="images/klbq_vault.xml"
        inst.components.inventoryitem.canonlygoinpocket=true
        inst.components.klbq_vault:Appearance()
        inst:AddComponent("deployable")
        inst.components.deployable.ondeploy=function(pack,pt) relocate(pack,NAME,pt) end
    else
        inst:AddComponent("container")
        inst.components.container:WidgetSetup(NAME)
        inst:ListenForEvent("onopen",target)
        inst:ListenForEvent("onclose",target)
        inst:ListenForEvent("onremove",function()
            for _,part in ipairs(inst._klbq_segments) do
                if part:IsValid() then part:Remove() end
            end
        end)
        inst.components.klbq_vault:AttachChest(grow)
        inst:AddComponent("workable")
        inst.components.workable:SetWorkAction(ACTIONS.HAMMER)
        inst.components.workable:SetWorkLeft(3)
        -- Crushing, explosions and boss attacks use Destroy independently
        -- of player tool work, sometimes with a player credited as the source.
        inst.components.workable.Destroy=function() return false end
        inst.components.workable:SetWorkMultiplierFn(playerWork)
        inst.components.workable:SetOnFinishCallback(function(v,worker)
            if playerWork(v,worker)==0 then
                v.components.workable:SetWorkLeft(3)
                return
            end
            if not relocate(v,"klbq_vault_pack",v:GetPosition()) then v.components.workable:SetWorkLeft(1) end
        end)
    end
    return inst
end
return Prefab(NAME,function() return make(false) end,assets,{"klbq_vault_page",BLOCK}),
    Prefab("klbq_vault_pack",function() return make(true) end,assets,{"klbq_vault_page"}),
    Prefab("klbq_vault_page",page),
    Prefab(BLOCK,segment),
    MakePlacer("klbq_vault_placer",NAME,NAME,"idle"),
    MakePlacer("klbq_vault_pack_placer",NAME,NAME,"idle")
