import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/python-deps"))
from lupa.lua51 import LuaRuntime
from resource_fixture import preload_defenses
from test_review_regressions import vanilla


class Defenses(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        preload_defenses(self.lua)
        self.lua.execute("""
            package.preload.containers = function() return {params = {}} end
            package.preload['klbq_kanami/damage'] = function()
                return {Planar = function(source, target, amount)
                    target.planar = (target.planar or 0) + amount
                    volleys[#volleys + 1] = target
                end}
            end
            Vector3 = function(x,y,z) return {x=x,y=y,z=z} end
            Health = {}
            CanEntityBecomeCorpse = function() return false end
            NotifyPlayerProgress = function() end
            TheWorld = {PushEvent = function() end}
            math.clamp = function(n, min, max) return math.max(min, math.min(n, max)) end
            TheSim = {FindEntities = function(_,x,y,z,radius)
                local nearby = {}
                for _, target in ipairs(candidates) do
                    if math.abs(target.x-x) <= radius then nearby[#nearby+1] = target end
                end
                return nearby
            end}
            candidates = {}
            volleys = {}
            STRINGS = {NAMES = {}}
        """)
        for method in ("SetVal", "DoDelta", "SetMinHealth", "SetInvincible"):
            self.lua.execute(vanilla("components/health.lua", f"function Health:{method}("))
        self.lua.execute("""
            local guid = 0
            function Ent(prefab, x, ...)
                guid = guid + 1
                local ent = {GUID=guid, prefab=prefab, x=x, components={}, tags={}, callbacks={}}
                for _, tag in ipairs({...}) do ent.tags[tag]=true end
                function ent:IsValid() return not self.removed end
                function ent:IsInLimbo() return false end
                function ent:HasTag(tag) return self.tags[tag] end
                function ent:HasAnyTag(...)
                    for _, tag in ipairs({...}) do if self.tags[tag] then return true end end
                    return false
                end
                function ent:AddTag(tag) self.tags[tag]=true end
                function ent:RemoveTag(tag) self.tags[tag]=nil end
                function ent:GetDistanceSqToInst(other) return (self.x-other.x)^2 end
                function ent:ListenForEvent(event, fn) self.callbacks[event]=fn end
                function ent:PushEvent(event, data)
                    if self.callbacks[event] then self.callbacks[event](self, data) end
                end
                ent.Transform = {GetWorldPosition=function() return x,0,0 end}
                ent.AnimState = {PlayAnimation=function(_,anim) ent.animation=anim end}
                local health = setmetatable({inst=ent, currenthealth=3000, maxhealth=3000,
                    nonlethal_pct=0, playerabsorb=0, absorb=0,
                    externalabsorbmodifiers={Get=function() return 0 end},
                    externalreductionmodifiers={Get=function() return 0 end}}, {__index=Health})
                function health:IsDead() return self.currenthealth <= 0 end
                function health:IsInvincible() return self.invincible end
                function health:GetMaxWithPenalty() return self.maxhealth end
                function health:GetPercent() return self.currenthealth/self.maxhealth end
                function health:CanFadeOut() return false end
                ent.components.health=health
                ent.components.combat={
                    CanTarget=function(_,target) return not target:HasTag('notarget') end,
                    SetTarget=function(self, target) self.target=target end,
                    DropTarget=function(self) self.target=nil end,
                    GetAttacked=function(self,...) return self:GetAttacked_Internal(...) end,
                    GetAttacked_Internal=function(self,attacker,damage,weapon,stimuli)
                        self.physical=damage
                        return health:DoDelta(-damage,nil,'attack',nil,attacker)
                    end,
                }
                return ent
            end
            function Structure(prefab, fuel)
                local ent=Ent(prefab,0,'structure')
                local container={fuel=fuel}
                function container:GetItemInSlot()
                    return self.fuel>0 and {prefab='klbq_resource_base_string'} or nil
                end
                function container:ConsumeByName(prefab, amount)
                    assert(prefab=='klbq_resource_base_string' and self.fuel>=amount)
                    self.fuel=self.fuel-amount
                end
                local timer={}
                function timer:TimerExists(key) return self[key]~=nil end
                function timer:StartTimer(key, seconds) self[key]=seconds end
                function timer:GetTimeLeft(key) return self[key] end
                ent.components.container=container
                ent.components.timer=timer
                ent.components.inspectable={}
                M.Init(ent, prefab)
                return ent
            end
        """)
        self.lua.globals().M = self.lua.eval('require("klbq_kanami/defenses")')

    def run_lua(self, code):
        self.lua.execute(code)

    def test_one_fuel_is_billed_on_first_actual_volley_and_pays_four_volleys(self):
        self.run_lua("""
            local turret=Structure('klbq_meow_turret',2)
            local store=turret.components.container
            M.Tick(turret)
            assert(store.fuel==2 and turret._klbq_defense.uses==0)
            local target=Ent('spider',1,'hostile')
            candidates={target}
            M.Tick(turret)
            assert(store.fuel==1 and turret._klbq_defense.uses==3)
            store.fuel=0
            for _=1,4 do M.Tick(turret) end
            assert(target.planar==4*42.5 and turret._klbq_defense.uses==0)
        """)

    def test_turret_selects_nearest_four_with_both_lists_and_hard_exclusions(self):
        self.run_lua("""
            local turret=Structure('klbq_meow_turret',1)
            local spider=Ent('spider',2,'hostile')
            local pig=Ent('pigman',3)
            local hound=Ent('hound',1,'hostile')
            local merm=Ent('merm',4,'hostile')
            local follower=Ent('merm',1,'hostile')
            local boss=Ent('deerclops',1,'hostile','epic')
            local nest=Ent('spiderden',1,'hostile','structure')
            local player=Ent('wilson',1,'player','hostile')
            local near=Ent('spider',5,'hostile')
            local far=Ent('spider',13,'hostile')
            follower.components.follower={GetLeader=function() return player end}
            candidates={far, player, nest, boss, hound, merm, pig, near, spider, follower}
            assert(M.SetFilter(turret,'whitelist','pigman'))
            assert(M.SetFilter(turret,'blacklist','hound'))
            assert(M.SetFilter(turret,'blacklist','deerclops'))
            M.Tick(turret)
            assert(#volleys==4 and volleys[1]==spider and volleys[2]==pig
                and volleys[3]==merm and volleys[4]==near)
        """)

    def test_bosses_are_targets_and_respect_each_buildings_blacklist(self):
        self.run_lua("""
            local turret=Structure('klbq_meow_turret',1)
            local window=Structure('klbq_bulletproof_window',1)
            local giant=Ent('deerclops',2,'hostile','epic')
            local guardian=Ent('ancient_guardian',3,'boss')
            local vessel=Ent('spiderden',1,'structure','miniboss')
            candidates={vessel,giant,guardian}
            M.Tick(turret)
            assert(giant.planar==42.5 and guardian.planar==42.5 and not vessel.planar)
            M.Tick(window)
            assert(giant.components.combat.target==window and guardian.components.combat.target==window)
            window.components.combat:GetAttacked(giant,40)
            assert(giant.components.health.currenthealth==2960)
            assert(M.SetFilter(window,'blacklist','deerclops'))
            assert(giant.components.combat.target==nil)
            window.components.combat:GetAttacked(giant,40)
            assert(giant.components.health.currenthealth==2960 and window._klbq_defense.uses==3)
            M.Tick(turret)
            assert(giant.planar==85)
        """)

    def test_window_reflects_actual_loss_once_and_recovers_from_lethal_damage(self):
        self.run_lua("""
            local window=Structure('klbq_bulletproof_window',2)
            local hound=Ent('hound',1,'hostile')
            local health=window.components.health
            local store=window.components.container
            health.absorb=.25
            window.components.combat:GetAttacked(hound,40)
            assert(health.currenthealth==2970 and hound.components.health.currenthealth==2970)
            assert(store.fuel==1 and window._klbq_defense.uses==3)
            health:SetVal(7)
            window.components.combat:GetAttacked(hound,500)
            assert(not health:IsDead() and health:IsInvincible())
            assert(hound.components.health.currenthealth==2963 and window._klbq_defense.uses==2)
            assert(window.components.timer:GetTimeLeft('klbq_window_dormant')==1800)
            health:DoDelta(-50,nil,'attack',true,hound)
            window.components.combat:GetAttacked(hound,500)
            assert(hound.components.health.currenthealth==2963 and window._klbq_defense.uses==2)
            window:PushEvent('timerdone',{name='klbq_window_dormant'})
            assert(health.currenthealth==3000 and not health:IsInvincible())
        """)

    def test_window_taunts_are_released_on_filter_range_and_power_changes(self):
        self.run_lua("""
            local window=Structure('klbq_bulletproof_window',1)
            local other=Structure('klbq_bulletproof_window',1)
            local hound=Ent('hound',12,'hostile')
            local health=window.components.health
            health:SetVal(2990)
            candidates={hound}
            M.Tick(window)
            M.Tick(other)
            assert(hound.components.combat.target==window)
            assert(health.currenthealth==2995 and window.components.container.fuel==1)
            M.SetFilter(window,'blacklist','hound')
            assert(hound.components.combat.target==nil)
            M.Tick(other)
            assert(hound.components.combat.target==other)
            hound.x=12.1
            M.Tick(other)
            assert(hound.components.combat.target==nil)
            hound.x=9
            M.Tick(other)
            assert(hound.components.combat.target==other)
            other.components.container.fuel=0
            M.Tick(other)
            assert(hound.components.combat.target==nil)
        """)

    def test_turret_prioritizes_live_player_aggro_over_distance_and_lists(self):
        self.run_lua("""
            local turret=Structure('klbq_meow_turret',1)
            local player=Ent('wilson',1,'player')
            local ghost=Ent('wendy',1,'player','playerghost')
            local blocked=Ent('hound',14,'hostile')
            local neutral=Ent('pigman',12)
            local follower=Ent('pigman',1,'hostile','companion')
            local nest=Ent('spiderden',1,'hostile','structure')
            local distracted=Ent('merm',1)
            local near={Ent('spider',2,'hostile'), Ent('spider',3,'hostile'),
                Ent('spider',4,'hostile'), Ent('spider',5,'hostile')}
            for _, target in ipairs({blocked, neutral, follower, nest}) do
                target.components.combat:SetTarget(player)
            end
            distracted.components.combat:SetTarget(ghost)
            candidates={blocked, neutral, follower, nest, distracted, unpack(near)}
            assert(M.SetFilter(turret,'blacklist','hound'))
            M.Tick(turret)
            assert(#volleys==4 and volleys[1]==neutral and volleys[2]==blocked)
            assert(volleys[3]==near[1] and volleys[4]==near[2])
        """)

    def test_window_holds_aggro_against_retargeting_until_released(self):
        self.run_lua("""
            local window=Structure('klbq_bulletproof_window',1)
            local hound=Ent('hound',2,'hostile')
            local player=Ent('wilson',1,'player')
            local combat=hound.components.combat
            local set, drop=combat.SetTarget, combat.DropTarget
            combat.keeptargetfn=function() return false end
            candidates={hound}
            M.Tick(window)
            assert(combat.target==window)
            combat:SetTarget(player)
            combat:SetTarget(nil)
            combat:DropTarget()
            assert(combat.target==window and combat.keeptargetfn(hound, window))
            assert(M.SetFilter(window,'blacklist','hound'))
            assert(combat.target==nil and combat.SetTarget==set and combat.DropTarget==drop)
            assert(not combat.keeptargetfn(hound, window))
            combat:SetTarget(player)
            assert(combat.target==player)
        """)

    def test_list_edit_rpc_checks_owner_admin_range_and_container_open_state(self):
        self.run_lua("""
            local turret=Structure('klbq_meow_turret',1)
            local owner=Ent('wilson',1,'player')
            local guest=Ent('wickerbottom',1,'player')
            local admin=Ent('wendy',1,'player')
            owner.userid='owner'
            guest.userid='guest'
            admin.userid='admin'
            turret:OnBuiltFn(owner)
            local container=turret.components.container
            function container:IsOpenedBy(doer) return self.opener==doer end
            EntityScript={is_instance=function(entity) return entity.GUID~=nil end}
            TheWorld.ismastersim=true
            TheNet={GetClientTableForUser=function(_,userid) return {admin=userid=='admin'} end}
            local edit, replies, clock
            replies, clock=0,0
            GetTime=function() clock=clock+1; return clock end
            M.Install({
                GLOBAL=_G,
                AddClientModRPCHandler=function() end,
                AddModRPCHandler=function(_,_,handler) edit=handler end,
                GetClientModRPC=function() end,
                SendModRPCToClient=function() replies=replies+1 end,
            })
            container.opener=guest
            edit(guest,turret,'toggle','blacklist','hound',1)
            edit(owner,turret,'toggle','blacklist','hound',1)
            container.opener=owner
            owner.x=6
            edit(owner,turret,'toggle','blacklist','hound',1)
            owner.x=1
            edit(owner,turret,'toggle','blacklist','unknown_enemy',1)
            assert(replies==0 and next(turret._klbq_defense.entries.blacklist)==nil)
            edit(owner,turret,'toggle','blacklist','hound',1)
            container.opener=admin
            edit(admin,turret,'toggle','whitelist','pigman',1)
            assert(replies==2 and turret._klbq_defense.entries.blacklist.hound)
            assert(turret._klbq_defense.entries.whitelist.pigman)
        """)

    def test_list_search_filters_the_full_catalog_and_preserves_legacy_candidates(self):
        self.run_lua("""
            local turret=Structure('klbq_meow_turret',1)
            local owner=Ent('wilson',1,'player')
            owner.userid='owner'
            turret:OnLoad({klbq_defense={owner=owner.userid,entries={blacklist={catalog_test_beast_saved=true}}}})
            function turret.components.container:IsOpenedBy(doer) return doer==owner end
            for i=1,8 do candidates[i]=Ent('catalog_test_beast_'..i,2,'hostile') end
            EntityScript={is_instance=function(entity) return entity.GUID~=nil end}
            TheWorld.ismastersim=true
            TheNet={GetClientTableForUser=function() return {admin=false} end}
            local clock=0
            GetTime=function() clock=clock+1; return clock end
            local edit, reply
            M.Install({
                GLOBAL=_G,
                AddClientModRPCHandler=function() end,
                AddModRPCHandler=function(_,_,handler) edit=handler end,
                GetClientModRPC=function() end,
                SendModRPCToClient=function(_,_,_,mode,page,pages,payload,opening,query)
                    assert(type(payload)=='string' and type(query)=='string', 'the list response must include the matching query')
                    reply={mode=mode,page=page,pages=pages,payload=payload,opening=opening,query=query}
                end,
            })
            edit(owner,turret,'page','blacklist','',1,'  deerclops  ')
            assert(reply.payload:find('-deerclops',1,true) and reply.query=='deerclops', 'catalog search must find an absent boss')
            edit(owner,turret,'page','blacklist','',1,'catalog_test_beast')
            assert(reply.pages==2 and reply.page==1 and reply.payload:find('-catalog_test_beast_8',1,true))
            edit(owner,turret,'page','blacklist','',2,'catalog_test_beast')
            assert(reply.page==2 and reply.payload=='+catalog_test_beast_saved')
            edit(owner,turret,'page','whitelist','',2,'catalog_test_beast')
            assert(reply.mode=='whitelist' and reply.payload=='-catalog_test_beast_saved')
            assert(next(turret._klbq_defense.entries.whitelist)==nil)
            edit(owner,turret,'toggle','whitelist','catalog_test_beast_saved',2,'catalog_test_beast')
            assert(reply.payload=='+catalog_test_beast_saved' and turret._klbq_defense.entries.whitelist.catalog_test_beast_saved)
            edit(owner,turret,'page','whitelist','',9,'no_such_creature_catalog_test')
            assert(reply.pages==1 and reply.page==1 and reply.payload=='')
            reply=nil
            edit(owner,turret,'toggle','whitelist','catalog_test_beast_saved',1,true)
            assert(reply==nil and turret._klbq_defense.entries.whitelist.catalog_test_beast_saved)
            edit(owner,turret,'page','whitelist','',1,'')
            assert(reply.pages>2 and reply.query=='')
        """)
