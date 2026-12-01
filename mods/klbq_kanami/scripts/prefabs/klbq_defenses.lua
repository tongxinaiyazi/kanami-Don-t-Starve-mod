local Defense = require("klbq_kanami/defenses")
local TURRET = "klbq_meow_turret"
local WINDOW = "klbq_bulletproof_window"

local function Dismantle(inst)
    if inst._klbq_destroying then return end
    inst._klbq_destroying = true
    inst.persists = false
    inst:AddTag("NOCLICK")
    inst:AddTag("notarget")
    local container = inst.components.container
    container:Close()
    container:DropEverything(nil, true)
    -- Native combat finishes its health and hit callbacks after the death event.
    inst:DoTaskInTime(0, inst.Remove)
end

local function MakeDefense(prefab, obstacle)
    local assets = {
        Asset("ANIM", "anim/" .. prefab .. ".zip"),
        Asset("ANIM", "anim/ui_chest_1x1.zip"),
    }
    local spec = Defense.Spec(prefab)

    local function fn()
        local inst = CreateEntity()
        inst.entity:AddTransform()
        inst.entity:AddAnimState()
        if prefab == TURRET then
            inst.entity:AddDynamicShadow()
            inst.DynamicShadow:SetSize(2.2, 1.15)
        end
        inst.entity:AddNetwork()

        MakeObstaclePhysics(inst, obstacle)
        inst.AnimState:SetBank(prefab)
        inst.AnimState:SetBuild(prefab)
        inst.AnimState:SetRayTestOnBB(true)
        inst.AnimState:PlayAnimation("idle", true)
        inst:AddTag("structure")
        inst:AddTag("inspectable")

        inst.entity:SetPristine()
        if not TheWorld.ismastersim then return inst end

        inst:AddComponent("inspectable")
        inst:AddComponent("health")
        inst.components.health:SetMaxHealth(spec.health)
        inst.components.health.nofadeout = true
        inst:AddComponent("combat")
        inst.components.combat:SetRange(spec.radius)
        inst:AddComponent("container")
        inst.components.container:WidgetSetup(prefab)
        inst:AddComponent("workable")
        inst.components.workable:SetWorkAction(ACTIONS.HAMMER)
        inst.components.workable:SetWorkLeft(4)
        inst.components.workable:SetOnFinishCallback(Dismantle)
        if prefab == WINDOW then
            inst:AddComponent("timer")
        else
            inst:ListenForEvent("death", Dismantle)
        end
        Defense.Init(inst, prefab)
        inst:DoPeriodicTask(spec.period, Defense.Tick)
        return inst
    end

    return Prefab(prefab, fn, assets)
end

return MakeDefense(TURRET, 0.78),
    MakeDefense(WINDOW, 1.05),
    MakePlacer(TURRET .. "_placer", TURRET, TURRET, "idle"),
    MakePlacer(WINDOW .. "_placer", WINDOW, WINDOW, "idle")
