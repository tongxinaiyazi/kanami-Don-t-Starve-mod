local Armor = require("klbq_kanami/string_armor")

local function UserId(owner)
    local id = owner.userid
    if not id or id == "" then
        id = owner.Network and owner.Network:GetUserID()
    end
    return id and id ~= "" and id or nil
end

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

function StringArmor:RestoreSaved()
    local owner = self.owner
    local id = UserId(owner)
    if not id then return end
    if self.onsetowner then
        self.inst:RemoveEventCallback("setowner", self.onsetowner, owner)
        self.onsetowner = nil
    end
    local saved = self.saved
    self.saved = nil
    if saved and saved.userid == id then
        owner._klbq_armor_readytime = math.max(owner._klbq_armor_readytime or 0, GetTime() + saved.cooldown)
    end
end

function StringArmor:Equip(owner)
    if self.owner == owner then return end
    if self.owner then self:Unequip(self.owner) end
    self.owner = owner
    self.inst:ListenForEvent("death", self.ondeath, owner)
    -- Charge belongs to the item. Only the previously equipped wearer's
    -- cooldown is restored through inventory loading.
    local inventory = owner.components.inventory
    if self.saved and inventory and inventory.isloading then
        self:RestoreSaved()
        if self.saved then
            -- During reconnect and migration, network ownership may arrive
            -- after the inventory records have been loaded.
            self.onsetowner = function() self:RestoreSaved() end
            self.inst:ListenForEvent("setowner", self.onsetowner, owner)
        end
    else
        self.saved = nil
    end
end

function StringArmor:Unequip(owner)
    if self.owner == owner and owner ~= nil then
        self.inst:RemoveEventCallback("death", self.ondeath, owner)
        if self.onsetowner then
            self.inst:RemoveEventCallback("setowner", self.onsetowner, owner)
            self.onsetowner = nil
        end
        local health = owner.components.health
        if health and health:IsDead() then self:SetShield(0) end
        self.owner = nil
    end
    self.saved = nil
end

function StringArmor:OnSave()
    local owner = self.owner
    local inventory = owner and owner.components.inventory
    local userid = owner and UserId(owner)
    local data = {shield = self.shield, capacity = self.capacity > Armor.BASE_CAPACITY and self.capacity or nil}
    if inventory and inventory:GetEquippedItem(EQUIPSLOTS.BODY) == self.inst then
        if self.saved then
            data.userid, data.cooldown = self.saved.userid, self.saved.cooldown
            return data
        end
        local cooldown = math.max(0, (owner._klbq_armor_readytime or 0) - GetTime())
        if userid and (self.shield > 0 or cooldown > 0) then
            data.userid, data.cooldown = userid, cooldown
            return data
        end
    end
    if self.shield > 0 or data.capacity then return data end
end

function StringArmor:OnLoad(data)
    local capacity = data and tonumber(data.capacity)
    self:SetCapacity(capacity and capacity < math.huge and math.max(Armor.BASE_CAPACITY, math.floor(capacity)) or Armor.BASE_CAPACITY)
    self:SetShield(data and tonumber(data.shield) or 0)
    local cooldown = data and math.clamp(tonumber(data.cooldown) or 0, 0, Armor.CHARGE_COOLDOWN) or 0
    self.saved = cooldown > 0 and type(data.userid) == "string" and data.userid ~= ""
        and {userid = data.userid, cooldown = cooldown} or nil
end

function StringArmor:OnRemoveFromEntity()
    self:Unequip(self.owner)
end

return StringArmor
