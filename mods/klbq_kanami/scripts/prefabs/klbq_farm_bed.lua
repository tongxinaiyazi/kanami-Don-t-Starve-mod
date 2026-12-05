local NAME = "klbq_farm_bed"
local assets = {
    Asset("ANIM", "anim/klbq_farm_bed.zip"),
    Asset("ANIM", "anim/farm_soil.zip"),
    Asset("ATLAS", "images/klbq_farm_bed.xml"),
    Asset("IMAGE", "images/klbq_farm_bed.tex"),
}

local function SetSurface(inst)
    inst.AnimState:SetOrientation(ANIM_ORIENTATION.OnGround)
    inst.AnimState:SetLayer(LAYER_BACKGROUND)
    inst.AnimState:SetSortOrder(4)
end

local function FrameCanMouseThrough()
    return true, true
end

local function fn()
    local inst = CreateEntity()
    inst.entity:AddTransform()
    inst.entity:AddAnimState()
    inst.entity:AddNetwork()

    inst.AnimState:SetBank(NAME)
    inst.AnimState:SetBuild(NAME)
    inst.AnimState:PlayAnimation("idle")
    SetSurface(inst)
    inst.CanMouseThrough = FrameCanMouseThrough
    inst:AddTag(NAME)
    inst:AddTag("structure")
    inst._layout = net_tinybyte(inst.GUID, NAME .. ".layout", "klbq_farm_bed_layoutdirty")
    inst._count = net_smallbyte(inst.GUID, NAME .. ".count", "klbq_farm_bed_layoutdirty")
    inst._revision = net_ushortint(inst.GUID, NAME .. ".revision", "klbq_farm_bed_layoutdirty")
    inst.entity:SetPristine()

    if not TheWorld.ismastersim then return inst end

    inst:AddComponent("inspectable")
    inst:AddComponent("lootdropper")
    inst:AddComponent("workable")
    inst.components.workable:SetWorkAction(ACTIONS.HAMMER)
    inst.components.workable:SetWorkLeft(3)
    inst.components.workable:SetOnFinishCallback(function(bed) bed.components.klbq_farm_bed:Dismantle() end)
    inst:AddComponent("klbq_farm_bed")
    inst.OnBuiltFn = function(bed) bed.components.klbq_farm_bed:Build() end
    return inst
end

local function CanMouseThrough(inst)
    local picker = ThePlayer ~= nil and ThePlayer.components.playeractionpicker or nil
    if picker ~= nil then
        local left, right = picker:DoGetMouseActions(inst:GetPosition(), inst)
        return (left == nil or left.action ~= ACTIONS.PLANTSOIL)
            and (right == nil or right.action ~= ACTIONS.PLANTSOIL), true
    end
end

local function soil_fn()
    local inst = CreateEntity()
    inst.entity:AddTransform()
    inst.entity:AddAnimState()
    inst.entity:AddNetwork()
    inst.AnimState:SetBank("farm_soil")
    inst.AnimState:SetBuild("farm_soil")
    inst.AnimState:PlayAnimation("till_idle")
    inst:AddTag("soil")
    inst.CanMouseThrough = CanMouseThrough
    inst:SetDeploySmartRadius(.5)
    inst:SetPhysicsRadiusOverride(TUNING.FARM_PLANT_PHYSICS_RADIUS)
    inst.persists = false
    inst.entity:SetPristine()
    return inst
end

local function SetupPlacer(inst)
    SetSurface(inst)
    inst.components.placer.snap_to_tile = true
end

return Prefab(NAME, fn, assets, { "klbq_farm_bed_soil" }),
    Prefab("klbq_farm_bed_soil", soil_fn, assets),
    MakePlacer("klbq_farm_bed_placer", NAME, NAME, "idle", true, nil, nil, nil, nil, nil, SetupPlacer)
