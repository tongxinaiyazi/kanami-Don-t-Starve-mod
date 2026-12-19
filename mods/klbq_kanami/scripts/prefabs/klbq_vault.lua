local NAME="klbq_vault"
local assets={Asset("ANIM","anim/klbq_vault.zip")}
local function page()
    local inst=CreateEntity()
    inst.entity:AddTransform()
    inst.entity:AddNetwork()
    inst:AddTag("CLASSIFIED")
    inst:AddTag("NOCLICK")
    inst:AddTag("INLIMBO")
    inst.persists=false
    inst.entity:SetPristine()
    if not TheWorld.ismastersim then return inst end
    inst.Network:SetClassifiedTarget(inst)
    inst:AddComponent("container")
    local c=inst.components.container
    c:SetNumSlots(75)
    c.canbeopened=false
    c.excludefromcrafting=true
    local function changed()
        if inst.vault then inst.vault.dirty=true end
    end
    inst:ListenForEvent("itemget",changed)
    inst:ListenForEvent("itemlose",changed)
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
