local NAME="klbq_vault"
local assets={Asset("ANIM","anim/klbq_vault.zip")}
local containers=require("containers")
local slots={}
for i=1,75 do
    slots[i]=Vector3(((i-1)%15-7)*80,(2-math.floor((i-1)/15))*80,0)
end
local function accept(container,item,slot)
    -- Native quick transfer asks each open destination with no slot. Pages
    -- of this chest must not accept a quick transfer from their own siblings.
    if not slot then
        local root=container.inst.prefab==NAME and container.inst or container.inst.entity:GetParent()
        local ii=item.components.inventoryitem
        if root and ii and ii.owner and ii.owner.vault and ii.owner.vault.inst==root then return false end
        if root and not ii and ThePlayer and ThePlayer.replica.inventory then
            for other in pairs(ThePlayer.replica.inventory:GetOpenContainers()) do
                if (other==root or other.prefab=="klbq_vault_page" and other.entity:GetParent()==root)
                    and other.replica.container and other.replica.container:IsHolding(item) then return false end
            end
        end
    end
    if item.prefab=="klbq_vault_pack" or item:HasTag("irreplaceable") or item:HasTag("bundle") then return false end
    local c=item.components
    return not (item.replica.container or c.container or c.klbq_vault or c.unwrappable or c.bundler)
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
    -- Container.Open closes same-prefab siblings. Only suppress this one
    -- nested close while opening another page belonging to the same chest.
    local close=c.Close
    function c:Close(doer)
        if doer and inst.vault and inst.vault.opening==doer then return end
        return close(self,doer)
    end
    return inst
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
        inst.components.klbq_vault:AttachChest()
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
return Prefab(NAME,function() return make(false) end,assets,{"klbq_vault_page"}),
    Prefab("klbq_vault_pack",function() return make(true) end,assets,{"klbq_vault_page"}),
    Prefab("klbq_vault_page",page),
    MakePlacer("klbq_vault_placer",NAME,NAME,"idle"),
    MakePlacer("klbq_vault_pack_placer",NAME,NAME,"idle")
