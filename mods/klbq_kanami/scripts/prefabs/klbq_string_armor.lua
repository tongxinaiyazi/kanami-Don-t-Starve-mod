local NAME = "klbq_string_armor"
local ATLAS = "images/klbq_defense_items.xml"
local assets = {Asset("ANIM", "anim/klbq_string_armor.zip")}
local prefabs = {"forcefieldfx"}

local function OnEquip(inst, owner)
    inst.components.klbq_string_armor:Equip(owner)
end

local function OnUnequip(inst, owner)
    inst.components.klbq_string_armor:Unequip(owner)
end

local function fn()
    local inst = CreateEntity()
    inst.entity:AddTransform()
    inst.entity:AddAnimState()
    inst.entity:AddNetwork()
    MakeInventoryPhysics(inst)
    inst.AnimState:SetBank(NAME)
    inst.AnimState:SetBuild(NAME)
    inst.AnimState:PlayAnimation("idle")
    inst._klbq_armor_shield = net_float(inst.GUID, "klbq.armor.shield", "klbq_armor_shielddirty")
    inst._klbq_armor_capacity = net_float(inst.GUID, "klbq.armor.capacity", "klbq_armor_shielddirty")
    inst._klbq_armor_canupgrade = net_bool(inst.GUID, "klbq.armor.canupgrade", "klbq_armor_shielddirty")
    MakeInventoryFloatable(inst, "small", .15, .8)
    inst.entity:SetPristine()

    if not TheWorld.ismastersim then return inst end

    inst:AddComponent("inspectable")
    inst:AddComponent("inventoryitem")
    inst.components.inventoryitem.atlasname = ATLAS
    inst.components.inventoryitem.imagename = NAME

    inst:AddComponent("klbq_string_armor")
    inst:AddComponent("equippable")
    inst.components.equippable.equipslot = EQUIPSLOTS.BODY
    inst.components.equippable:SetOnEquip(OnEquip)
    inst.components.equippable:SetOnUnequip(OnUnequip)
    MakeHauntableLaunch(inst)

    return inst
end

return Prefab(NAME, fn, assets, prefabs)
