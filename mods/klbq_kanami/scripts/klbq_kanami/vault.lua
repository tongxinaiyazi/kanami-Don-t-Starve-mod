local M={}
local RPC="KLBQ_VAULT"
local BEACON=require("klbq_kanami/bag").CORE
local upgrade

function M.CollectUseItem(item,doer,target,actions,right)
    if not target or target.prefab~="klbq_vault" or doer:HasTag("playerghost") then return end
    local ii=item.replica.inventoryitem
    -- Cursor prediction may precede the inventory item's owner replication.
    -- Execution below still checks the server's active item and actual owner.
    local inv=doer.replica.inventory
    if not ii or ii:IsLockedInSlot() or not inv or inv:GetActiveItem()~=item then return end
    if right then
        if item.prefab==BEACON and not target:HasTag("klbq_vault_upgraded") then
            actions[#actions+1]=upgrade
        end
    end
end

local function near(p,v)
    return p and p:IsValid() and p.userid and not p:HasTag("playerghost") and p.components.inventory
        and not p:HasTag("INLIMBO") and v and v:IsValid() and v.prefab=="klbq_vault"
        and p:GetDistanceSqToPoint(v:GetPosition())<=25
end

function M.Install(env)
    local G=env.GLOBAL
    env.AddModRPCHandler(RPC,"close_chest",function(p,box)
        if type(box)~="table" or not G.EntityScript.is_instance(box) or not box:IsValid()
            or box.prefab~="klbq_vault" then return end
        local c=box.components.container
        if c and c:IsOpenedBy(p) then
            c:Close(p)
            p:PushEvent("closecontainer",{container=box})
        end
    end)
    env.AddClassPostConstruct("widgets/containerwidget",function(widget)
        local open,close=widget.Open,widget.Close
        function widget:Open(box,...)
            local result=open(self,box,...)
            if box.prefab=="klbq_vault" or box.prefab=="klbq_vault_page" then
                local Panel=require("widgets/klbq_vault")
                Panel.Attach(self,box,function()
                    env.SendModRPCToServer(env.GetModRPC(RPC,"close_chest"),box)
                end)
            end
            return result
        end
        function widget:Close(...)
            if self.klbq_detach then self.klbq_detach() end
            return close(self,...)
        end
    end)
    local function upgradeHeld(act)
        local p,box,item=act.doer,act.target,act.invobject
        if not G.TheWorld.ismastersim or not near(p,box) or not item or not item:IsValid() then return false end
        local vault,inv=box.components.klbq_vault,p.components.inventory
        local ii=item.components.inventoryitem
        if not vault or vault.busy or inv:GetActiveItem()~=item or not ii or ii.owner~=p or ii.islockedinslot then
            return false
        end
        if item.prefab~=BEACON or vault.upgraded then return false end
        vault.busy=true
        local spent=inv:RemoveItem(item,false)
        if spent then
            spent:Remove()
            vault:Upgrade()
        end
        vault.busy=false
        vault:EnsureSpace()
        return spent~=nil
    end
    upgrade=G.Action({priority=4,distance=3,rmb=true,invalid_hold_action=true,mount_valid=true})
    upgrade.id,upgrade.str="KLBQ_VAULT_UPGRADE","升级超弦奇点"
    upgrade.fn=upgradeHeld
    env.AddAction(upgrade)
    -- Some inventory replacements skip the mod USEITEM collector. Rebuild
    -- only a missing vault action through the native picker and its filter.
    env.AddComponentPostInit("playeractionpicker",function(picker)
        local original=picker.GetUseItemActions
        picker.GetUseItemActions=function(self,target,item,right,...)
            local choices=original(self,target,item,right,...)
            if right and target and target.prefab=="klbq_vault" and item and item.prefab==BEACON
                and #choices==0 then
                local actions={}
                M.CollectUseItem(item,self.inst,target,actions,true)
                if #actions>0 then return self:SortActionList(actions,target,item) end
            end
            return choices
        end
    end)
    for _,graph in ipairs({"wilson","wilson_client"}) do
        env.AddStategraphActionHandler(graph,G.ActionHandler(upgrade,"doshortaction"))
    end
end
return M
