local bank = "klbq_terminal_halves"
local atlas = "images/klbq_terminal_halves.xml"
local assets = {
    Asset("ANIM", "anim/klbq_terminal_halves.zip"),
    Asset("ATLAS", atlas),
    Asset("IMAGE", "images/klbq_terminal_halves.tex"),
}

local function MakeHalf(side)
    local name = "klbq_terminal_" .. side
    local function fn()
        local inst = CreateEntity()
        inst.entity:AddTransform()
        inst.entity:AddAnimState()
        inst.entity:AddNetwork()

        MakeInventoryPhysics(inst)
        inst.AnimState:SetBank(bank)
        inst.AnimState:SetBuild(bank)
        inst.AnimState:PlayAnimation(side .. "_half")
        inst.AnimState:SetRayTestOnBB(true)
        inst:AddTag("klbq_resource")
        inst:AddTag("klbq_resource_terminal")
        MakeInventoryFloatable(inst, "small", .05, .65)

        inst.entity:SetPristine()
        if not TheWorld.ismastersim then return inst end

        inst:AddComponent("inspectable")
        inst:AddComponent("inventoryitem")
        inst.components.inventoryitem.atlasname = atlas
        inst.components.inventoryitem:ChangeImageName(name)
        inst:AddComponent("stackable")
        inst.components.stackable.maxsize = TUNING.STACK_SIZE_SMALLITEM
        return inst
    end
    return Prefab(name, fn, assets)
end

return MakeHalf("left"), MakeHalf("right")
