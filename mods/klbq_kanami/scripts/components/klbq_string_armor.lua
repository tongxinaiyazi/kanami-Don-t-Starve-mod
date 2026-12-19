local Armor = require("klbq_kanami/string_armor")

local StringArmor = Class(function(self, inst)
    self.inst = inst
    self.shield = 0
    self:SetCapacity(Armor.BASE_CAPACITY)
    self.ondeath = function(owner)
        if self.owner == owner then
            self:SetShield(0)
            self:Unequip(owner)
        end
    end
end)

function StringArmor:SetShield(amount)
    self.shield = math.clamp(amount, 0, self.max_shield)
    self.inst._klbq_armor_shield:set(self.shield)
end

function StringArmor:SetCapacity(capacity)
    self.capacity = capacity
    local limit = Armor.GetCapacityLimit()
    self.max_shield = math.min(capacity, limit)
    self.inst._klbq_armor_capacity:set(self.max_shield)
    self.inst._klbq_armor_canupgrade:set(capacity < limit)
    self:SetShield(self.shield)
end

function StringArmor:Equip(owner)
    if self.owner == owner then return end
    if self.owner then self:Unequip(self.owner) end
    self.owner = owner
    self.inst:ListenForEvent("death", self.ondeath, owner)
end

function StringArmor:Unequip(owner)
    if self.owner == owner and owner ~= nil then
        self.inst:RemoveEventCallback("death", self.ondeath, owner)
        local health = owner.components.health
        if health and health:IsDead() then self:SetShield(0) end
        self.owner = nil
    end
end

function StringArmor:OnSave()
    local data = {shield = self.shield, capacity = self.capacity > Armor.BASE_CAPACITY and self.capacity or nil}
    if self.shield > 0 or data.capacity then return data end
end

function StringArmor:OnLoad(data)
    local capacity = data and tonumber(data.capacity)
    self:SetCapacity(capacity and capacity < math.huge and math.max(Armor.BASE_CAPACITY, math.floor(capacity)) or Armor.BASE_CAPACITY)
    self:SetShield(data and tonumber(data.shield) or 0)
end

function StringArmor:OnRemoveFromEntity()
    self:Unequip(self.owner)
end

return StringArmor
