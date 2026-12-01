local Rules = require("klbq_kanami/rules")
local M = {}
local CRYSTAL = "klbq_resource_bablo_crystal"
local use

local function Eligible(doer, item)
    return doer ~= nil and doer.prefab == "klbq_kanami" and not doer:HasTag("playerghost")
        and item ~= nil and item.prefab == CRYSTAL
end

function M.Use(act)
    local doer, item = act.doer, act.invobject
    if not TheWorld.ismastersim or not Eligible(doer, item) or not doer:IsValid() or not item:IsValid() then return false end
    local kanami = doer.components.klbq_kanami
    local inventoryitem = item.components.inventoryitem
    if not kanami or not kanami:Alive() or not inventoryitem or inventoryitem:GetGrandOwner() ~= doer then return false end
    if not Rules.CanGrow(kanami.state) then return false, "MAX" end
    local consumed = inventoryitem:RemoveFromOwner(false)
    if consumed == nil then return false end
    Rules.Grow(kanami.state)
    consumed:Remove()
    return true
end

function M.CollectInventoryActions(item, doer, actions, right)
    -- Native UseItemFromInvTile resolves the right-click action again without
    -- a right argument, both locally and from the remote inventory RPC.
    if right == false or not use or not Eligible(doer, item) then return end
    local inventoryitem = item.replica.inventoryitem
    if inventoryitem and inventoryitem:IsGrandOwner(doer) then actions[#actions + 1] = use end
end

function M.Install(env)
    local G = env.GLOBAL
    use = G.Action({priority = 2, mount_valid = true})
    use.id, use.str, use.fn = "KLBQ_BABLO_USE", "吸收晶核", M.Use
    env.AddAction(use)
    local speech = G.STRINGS.CHARACTERS.KLBQ_KANAMI
    if speech then
        speech.ACTIONFAIL = speech.ACTIONFAIL or {}
        speech.ACTIONFAIL.KLBQ_BABLO_USE = {MAX = "晶核的力量已经达到上限。"}
    end
    for _, sg in ipairs({"wilson", "wilson_client"}) do
        env.AddStategraphActionHandler(sg, G.ActionHandler(use, "doshortaction"))
    end
end

return M
