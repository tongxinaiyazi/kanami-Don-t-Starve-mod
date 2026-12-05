local Farm = require("klbq_kanami/farm_bed")
local M = {}
local RPC = "KLBQ_FARM_BED"
local REACH = 5

local function CanConfigure(doer, target)
    return doer ~= nil and doer:IsValid() and doer:HasTag("player") and not doer:HasTag("playerghost")
        and target ~= nil and target:IsValid() and target.prefab == "klbq_farm_bed"
        and doer.replica.inventory ~= nil and doer.replica.inventory:GetActiveItem() == nil
        and doer:GetDistanceSqToPoint(target:GetPosition()) <= REACH * REACH
end

function M.Install(env)
    local G = env.GLOBAL
    local function OpenLocal(bed, layout, count, revision, message)
        if not CanConfigure(G.ThePlayer, bed) or G.ThePlayer.HUD == nil then return end
        local Screen = require("widgets/klbq_farm_bed_screen")
        G.TheFrontEnd:PushScreen(Screen(layout, count, message, function(selected)
            env.SendModRPCToServer(env.GetModRPC(RPC, "change"), bed, selected, revision)
        end))
    end

    local function Open(doer, bed, message)
        local layout, count, revision = bed._layout:value(), bed._count:value(), bed._revision:value()
        if doer == G.ThePlayer then
            OpenLocal(bed, layout, count, revision, message or "")
        elseif doer.userid ~= nil then
            env.SendModRPCToClient(env.GetClientModRPC(RPC, "open"), doer.userid, bed, layout, count, revision, message or "")
        end
    end

    env.AddClientModRPCHandler(RPC, "open", OpenLocal)
    env.AddModRPCHandler(RPC, "change", function(doer, bed, layout, revision)
        if not G.TheWorld.ismastersim or type(bed) ~= "table" or not G.EntityScript.is_instance(bed) or not CanConfigure(doer, bed)
            or type(layout) ~= "number" or layout < 1 or layout > 3 or layout ~= math.floor(layout)
            or type(revision) ~= "number" then return end
        local component = bed.components.klbq_farm_bed
        if component == nil or bed._layout:value() == layout then return end
        local now = G.GetTime()
        if (doer._klbq_next_farm_layout or 0) > now then return end
        doer._klbq_next_farm_layout = now + .35
        local changed, reason = component:ChangeLayout(doer, layout, revision)
        if not changed and reason == "stale" then
            Open(doer, bed, "种植位有变动，请重新确认。")
        elseif not changed and reason == "blocked" and doer.components.talker ~= nil then
            doer.components.talker:Say("暂时无法清理种植位。")
        end
    end)

    local open = G.Action({ priority = 2, rmb = true, distance = REACH, do_not_locomote = true, mount_valid = false })
    open.id, open.str = "KLBQ_FARM_BED_LAYOUT", "设置种植布局"
    open.fn = function(act)
        if not G.TheWorld.ismastersim or not CanConfigure(act.doer, act.target) then return false end
        Open(act.doer, act.target)
        return true
    end
    env.AddAction(open)
    env.AddComponentAction("SCENE", "inspectable", function(bed, doer, actions, right)
        if right and bed:HasTag("klbq_farm_bed") and CanConfigure(doer, bed) then actions[#actions + 1] = open end
    end)
    env.AddComponentPostInit("playeractionpicker", function(picker)
        local getright = picker.GetRightClickActions
        picker.GetRightClickActions = function(self, position, target, spellbook)
            local actions = getright(self, position, target, spellbook)
            if #actions > 0 or self.disable_right_click or spellbook ~= nil or position == nil
                or (target ~= nil and not target:HasTag("soil")) then return actions end

            local bed = Farm.AtPoint(self.map, position:Get())
            if not CanConfigure(self.inst, bed) then return actions end
            local equipped = self.inst.replica.inventory:GetEquippedItem(G.EQUIPSLOTS.HANDS)
            if equipped == nil then return self:GetSceneActions(bed, true) end
            if equipped:HasTag("HAMMER_tool") then return self:GetEquippedItemActions(bed, equipped, true) end
            return actions
        end
    end)
    for _, graph in ipairs({ "wilson", "wilson_client" }) do
        env.AddStategraphActionHandler(graph, G.ActionHandler(open, "doshortaction"))
    end
end

return M
