local NAME = "klbq_thermal_amulet"
local atlas = "images/klbq_thermal_amulet.xml"
local assets = {
    Asset("ANIM", "anim/klbq_thermal_amulet.zip"),
    Asset("ATLAS", atlas),
    Asset("IMAGE", "images/klbq_thermal_amulet.tex"),
}
-- Heatrock: 90 -> -15 at -25 ambient, or -20 -> 85 at 95 ambient.
-- Neutral within 10 degrees. Ignore day/night, weather and external heaters.
local CYCLE = (TUNING.MAX_ENTITY_TEMP - (-25 + 10))
    * (TUNING.SEG_TIME + TUNING.INSULATION_MED) / TUNING.SEG_TIME
local PER_STRING = CYCLE / 4
local CAPACITY = 20
local TARGET = TUNING.STARTING_TEMP

local function GetStringSpace(inst)
    local fuel = inst.components.fueled
    return math.floor((fuel.maxfuel - fuel.currentfuel) / PER_STRING)
end

local function Stop(inst)
    inst.components.fueled:StopConsuming()
    local owner = inst._wearer
    if owner == nil then return end
    inst._wearer = nil
    local temp = owner.components.temperature
    if temp and temp.settemp == TARGET then
        temp:SetTemp(inst._previous_temp)
    end
    inst._previous_temp = nil
    inst:RemoveEventCallback("temperaturedelta", inst._correct, owner)
    inst:RemoveEventCallback("death", inst._stop, owner)
    inst:RemoveEventCallback("ms_becameghost", inst._stop, owner)
end

local function Start(inst, owner)
    local fuel = inst.components.fueled
    local temp, health = owner.components.temperature, owner.components.health
    if inst._wearer or fuel:IsEmpty() or not temp or not health or health:IsDead()
        or owner:HasTag("playerghost") or not owner:HasTag("player") then return end
    inst._wearer = owner
    inst._previous_temp = temp.settemp
    inst:ListenForEvent("temperaturedelta", inst._correct, owner)
    inst:ListenForEvent("death", inst._stop, owner)
    inst:ListenForEvent("ms_becameghost", inst._stop, owner)
    fuel:StartConsuming()
    temp:SetTemp(TARGET)
end

local function AddStrings(inst, count, owner)
    inst.components.fueled:DoDelta(count * PER_STRING, owner)
    Start(inst, owner)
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
    MakeInventoryFloatable(inst, "small", .1, .8)
    inst.entity:SetPristine()
    if not TheWorld.ismastersim then return inst end

    inst:AddComponent("inspectable")
    inst:AddComponent("inventoryitem")
    inst.components.inventoryitem.atlasname = atlas
    inst.components.inventoryitem.imagename = NAME
    local fuel = inst:AddComponent("fueled")
    fuel.maxfuel = CAPACITY * PER_STRING
    fuel:InitializeFuelLevel(0)
    -- Vanilla omits full tanks on save, but this pendant starts empty.
    fuel.OnSave = function(self) return {fuel = self.currentfuel} end
    fuel:SetDepletedFn(Stop)
    inst.GetStringSpace = GetStringSpace
    inst.AddStrings = AddStrings
    inst._stop = function() Stop(inst) end
    -- SetTemp pauses ambient updates. Food and other direct deltas bypass it.
    inst._correct = function(owner)
        local temp = owner.components.temperature
        if inst._wearer == owner and temp and temp.settemp == TARGET and temp.current ~= TARGET then
            temp:SetTemperature(TARGET)
        end
    end
    local equip = inst:AddComponent("equippable")
    equip.equipslot = EQUIPSLOTS.NECK or EQUIPSLOTS.AMULET or EQUIPSLOTS.BODY
    equip:SetOnEquip(Start)
    equip:SetOnUnequip(Stop)
    inst.OnRemoveEntity = Stop
    MakeHauntableLaunch(inst)
    return inst
end

return Prefab(NAME, fn, assets)
