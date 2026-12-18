import sys
import unittest

from test_review_regressions import ROOT, vanilla

sys.path.insert(0, str(ROOT / 'tools/python-deps'))
from lupa.lua51 import LuaRuntime


class StringArmor(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        scripts = ROOT / 'mods/klbq_kanami/scripts'
        for module in ('klbq_kanami/string_armor', 'components/klbq_string_armor',
                       'klbq_kanami/damage', 'klbq_kanami/compat', 'klbq_kanami/rules'):
            path = scripts / f'{module}.lua'
            if path.exists():
                self.lua.execute('package.preload[...] = function() ' +
                                 path.read_text(encoding='utf-8-sig') + ' end', module)

        self.lua.execute('''
            now = 20
            GetTime = function() return now end
            EQUIPSLOTS = {BODY='body',HEAD='head'}
            ACTIONS = {}
            function Action(data) return data end
            function ActionHandler(...) return {...} end
            function Class(init)
                local methods = {}
                methods.__index = methods
                return setmetatable(methods,{__call=function(_,inst)
                    local self=setmetatable({},methods); init(self,inst); return self
                end})
            end
            function numberNet()
                return {n=0, value=function(self) return self.n end, set=function(self,n) self.n=n end}
            end
            function Entity(prefab)
                return {prefab=prefab, components={}, replica={}, events={}, listeners={},
                    IsValid=function() return true end,
                    IsInLimbo=function() return false end,
                    HasTag=function(self, tag) return tag == 'player' and self.isplayer end,
                    ListenForEvent=function(self,n,fn,source)
                        source=source or self; source.listeners[n]=source.listeners[n] or {}
                        source.listeners[n][fn]=self
                    end,
                    RemoveEventCallback=function(self,n,fn,source)
                        source=source or self; source.listeners[n][fn]=nil
                    end,
                    PushEvent=function(self,n,data)
                        self.events[n]=self.events[n] or {}; table.insert(self.events[n],data or {})
                        for fn,listener in pairs(self.listeners[n] or {}) do fn(self,data) end
                    end}
            end
            SpawnPrefab = function() return nil end
            SpDamageUtil = {
                ApplySpDefense=function(_,sp) return sp end,
                CalcTotalDamage=function(sp) return sp.planar or 0 end,
                GetSpDefenseForType=function() return 0 end,
            }
            EquipSlot = {Count=function() return 2 end, FromID=function(i) return i == 1 and 'body' or 'head' end}
            ProfileStatsAdd = function() end
            IsRangedWeapon = function() return false end
            TheWorld = {ismastersim=true,components={charlie_tracker={IsCharlieDefeated=function()return false end}}}
            math.clamp = function(n,a,b) return math.min(math.max(n,a),b) end
            Health = {}
            function Health:GetPercent() return self.currenthealth / 100 end
            function Health:IsInvincible() return self.invincible == true end
            function Health:IsDead() return self.currenthealth <= 0 end
            function Health:SetVal(n,cause,afflicter)
                self.currenthealth = math.max(0,n)
                if self:IsDead() then self.inst:PushEvent('death', {cause=cause, afflicter=afflicter}) end
            end
            Combat = {}
            function Combat:ShouldRecoil(attacker, weapon, damage) return false, damage end
            Inventory = {}
            function Inventory:GetEquippedItem(slot) return self.equipslots[slot] end
            function Inventory:Has(prefab,n) return prefab == 'klbq_resource_base_string' and self.strings >= n end
            function Inventory:ConsumeByName(prefab,n) assert(self:Has(prefab,n)); self.strings=self.strings-n end
            function Inventory:Equip(item)
                item.components.equippable.isequipped=true
                if item.components.klbq_string_armor then item.components.klbq_string_armor:Equip(self.inst) end
                self.equipslots.body=item
            end
            function Inventory:Unequip(item)
                self.equipslots.body=nil; item.components.equippable.isequipped=false
                if item.components.klbq_string_armor then item.components.klbq_string_armor:Unequip(self.inst) end
            end
            function Mult(n) return {Get=function() return n end} end
            defender=Entity('wilson'); defender.isplayer=true; defender.userid='KU_defender'
            attacker=Entity('test_attacker'); attacker.isplayer=true; attacker.userid='KU_attacker'
            health=setmetatable({inst=defender,currenthealth=100,maxhealth=100,playerabsorb=0,absorb=0,
                nonlethal_pct=.2,externalabsorbmodifiers=Mult(0),externalreductionmodifiers=Mult(0)}, {__index=Health})
            defender.components.health=health
            combat=setmetatable({inst=defender,externaldamagetakenmultipliers=Mult(1)}, {__index=Combat})
            defender.components.combat=combat
            attacker.components.combat={onhitotherfn=function(_,_,dmg) other=(other or 0)+1; other_damage=dmg end}
            combat.onhitfn=function(_,_,dmg) own=(own or 0)+1; own_damage=dmg end
            inv=setmetatable({inst=defender,itemslots={},equipslots={},strings=80},{__index=Inventory})
            defender.components.inventory=inv; defender.replica.inventory=inv
            armor=Entity('klbq_string_armor'); armor.persists=true
            armor._klbq_armor_shield=numberNet()
            armor._klbq_armor_capacity=numberNet()
            armor._klbq_armor_canupgrade=numberNet()
            armor.components.equippable={IsEquipped=function(self) return self.isequipped end}
            armor.replica.equippable=armor.components.equippable
            env={GLOBAL=_G,AddAction=function(act) ACTIONS[act.id]=act end,AddStategraphActionHandler=function()end,
                AddComponentPostInit=function(name,fn) if defender.components[name] then fn(defender.components[name]) end end,
                AddPlayerPostInit=function(fn) fn(defender) end, AddClassPostConstruct=function() end}
            if package.preload['klbq_kanami/string_armor'] then
                Armor = require('klbq_kanami/string_armor')
            else
                Armor = {Install=function()end,Charge=function()return false end,CollectChargeAction=function()end}
            end
            function NewArmor(item)
                if package.preload['components/klbq_string_armor'] then
                    item.components.klbq_string_armor=require('components/klbq_string_armor')(item)
                end
                return item.components.klbq_string_armor
            end
            shield=NewArmor(armor)
            armor.GetSaveRecord=function(self) return {armor=shield and shield:OnSave()} end
            CheckMigrationPets=function() end
            SpawnSaveRecord=function(data)
                if shield then shield:OnLoad(data.armor) end
                return armor
            end
            function Fuel(size, owner, prefab)
                local item=Entity(prefab or 'klbq_resource_base_string')
                item.Remove=function(self) self.removed=true end
                item.components.inventoryitem={GetGrandOwner=function() return owner or defender end,
                    IsGrandOwner=function(_, who) return (owner or defender)==who end,
                    RemoveFromOwner=function() inv.strings=inv.strings-size end}
                item.replica.inventoryitem=item.components.inventoryitem
                local stack={size=size}
                function stack:StackSize() return self.size end
                function stack:Get(amount)
                    self.size=self.size-amount;inv.strings=inv.strings-amount
                    return {Remove=function() end}
                end
                item.components.stackable=stack
                return item
            end
            function Charge() return (Armor.Charge(defender,armor,Fuel(4))) end
            armor.components.inventoryitem=Fuel(1).components.inventoryitem
            armor.replica.inventoryitem=armor.components.inventoryitem
            function Hit(damage, sp)
                return combat:GetAttacked_Internal(attacker,damage,nil,nil,sp,true)
            end
            function N(entity,event) return #(entity.events[event] or {}) end
        ''')
        for path, signatures in {
            'components/health.lua': ['function Health:DoDelta(', 'function Health:ForceKill('],
            'components/combat.lua': ['function Combat:GetAttacked_Internal('],
            'components/inventory.lua': ['function Inventory:ApplyDamage(', 'function Inventory:OnSave(', 'function Inventory:OnLoad('],
        }.items():
            for signature in signatures:
                self.lua.execute(vanilla(path, signature))
        self.lua.execute('Armor.Install(env); inv:Equip(armor)')

    def test_thermal_amulet_charge_temperature_save_and_cleanup(self):
        import zipfile
        from test_review_regressions import GAME
        lua = self.lua
        lua.execute("""
            EQUIPSLOTS.NECK='neck'
            TUNING={MAX_ENTITY_TEMP=90,STARTING_TEMP=35,INSULATION_MED=120,SEG_TIME=30}
            FUELTYPE={BURNABLE='burnable'}
            package.preload['util/sourcemodifierlist']=function() return function() return Mult(1) end end
            Temperature={}
            temp=setmetatable({inst=defender,current=-5,mintemp=-20,maxtemp=90,overheattemp=70},{__index=Temperature})
            defender.components.temperature=temp
            function noop() end
            Asset=noop; MakeInventoryPhysics=noop; MakeInventoryFloatable=noop; MakeHauntableLaunch=noop
            function Prefab(name,fn) return fn end
            function CreateEntity()
                local i=Entity('klbq_thermal_amulet')
                i.entity=setmetatable({},{__index=function() return noop end})
                i.AnimState=i.entity
                i.DoPeriodicTask=function() return {Cancel=noop} end
                function i:AddComponent(name)
                    local c=name=='fueled' and Fueled(self) or {}
                    if name=='equippable' then
                        c.SetOnEquip=function(self,fn) self.start=fn end
                        c.SetOnUnequip=function(self,fn) self.stop=fn end
                    end
                    self.components[name]=c
                    return c
                end
                return i
            end
        """)
        with zipfile.ZipFile(GAME) as archive:
            lua.globals().Fueled = lua.execute(archive.read('scripts/components/fueled.lua').decode('utf-8-sig'))
        for signature in ('function Temperature:SetTemp(', 'function Temperature:SetTemperature('):
            lua.execute(vanilla('components/temperature.lua', signature))
        path = ROOT / 'mods/klbq_kanami/scripts/prefabs/klbq_thermal_amulet.lua'
        lua.globals().spawn = lua.execute(path.read_text(encoding='utf-8-sig'))
        lua.execute("""
            TheWorld.ismastersim=false
            assert(spawn().components.fueled==nil)
            TheWorld.ismastersim=true
            p=spawn(); f=p.components.fueled; eq=p.components.equippable
            assert(eq.equipslot=='neck' and f:IsEmpty())
            assert(not Armor.Charge(defender,p,Fuel(1)))
            inv.equipslots.neck=p; eq.start(p,defender)
            assert(temp.current==-5 and not f.consuming)
            assert(not Armor.Charge(defender,p,Fuel(1,attacker)))
            assert(not Armor.Charge(defender,p,Fuel(1,nil,'rocks')))
            actions={}; Armor.CollectChargeAction(Fuel(4),defender,p,actions,true)
            assert(actions[1].fn({doer=defender,target=p,invobject=Fuel(4)}))
            assert(f.currentfuel==525 and temp.current==35 and f.consuming)
            temp:SetTemperature(80); assert(temp.current==35)
            f:DoUpdate(525); assert(f:IsEmpty() and not f.consuming and temp.settemp==nil)
            assert(Armor.Charge(defender,p,Fuel(1)))
            f:DoUpdate(10); assert(f.currentfuel==121.25 and p:GetStringSpace()==19)
            eq.stop(p); f:DoUpdate(60); assert(f.currentfuel==121.25 and temp.settemp==nil)
            eq.start(p,defender); f:DoUpdate(121.25)
            stack=Fuel(40); assert(Armor.Charge(defender,p,stack))
            assert(f:IsFull() and f.currentfuel==2625 and stack.components.stackable.size==20)
            assert(not Armor.Charge(defender,p,stack) and inv.strings==55)
            copy=spawn(); copy.components.fueled:OnLoad(f:OnSave())
            assert(copy.components.fueled:IsFull())
            f:DoUpdate(123); copy.components.fueled:OnLoad(f:OnSave())
            assert(copy.components.fueled.currentfuel==2502)
            defender:PushEvent('death'); assert(temp.settemp==nil and not f.consuming)
            temp:SetTemp(22); eq.start(p,defender); p:OnRemoveEntity()
            assert(temp.settemp==22 and not f.consuming)
            EQUIPSLOTS.NECK=nil; assert(spawn().components.equippable.equipslot=='body')
        """)

    def test_only_equipped_slot_charge_costs_four_and_has_a_fifty_point_cap(self):
        lua = self.lua
        self.assertFalse(lua.eval('Armor.Charge(attacker,armor)'))
        self.assertEqual(lua.eval('inv.strings'), 80)
        lua.execute('actions={};Armor.CollectChargeAction(Fuel(4),defender,armor,actions,true)')
        self.assertEqual(lua.eval('actions[1] and actions[1].id'), 'KLBQ_CHARGE_STRING_ARMOR')
        for amount in (10, 20, 30, 40, 50):
            self.assertTrue(lua.eval('Charge()'))
            self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), amount)
        self.assertFalse(lua.eval('Charge()'))
        self.assertEqual(lua.eval('inv.strings'), 60)
        lua.execute('inv:Unequip(armor)')
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 50)
        self.assertFalse(lua.eval('Charge()'))

    def test_exact_block_follows_inventory_armor_and_health_mitigation(self):
        lua = self.lua
        lua.execute('''
            headarmor={condition=100, GetAbsorption=function() return .5 end,
                GetBonusDamage=function() return 0 end,
                TakeDamage=function(self,n) self.condition=self.condition-n end}
            inv.equipslots.head={components={armor=headarmor}}
            health.absorb=.5
            Charge()
        ''')
        self.assertFalse(lua.eval('Hit(40)'))
        self.assertEqual(lua.eval('headarmor.condition'), 80)
        self.assertEqual(lua.eval('health.currenthealth'), 100)
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 0)
        self.assertEqual(lua.eval('N(defender,"blocked")'), 1)
        self.assertEqual(lua.eval('N(defender,"attacked")'), 0)
        self.assertEqual(lua.eval('N(attacker,"onhitother")'), 0)
        self.assertIsNone(lua.eval('own'))
        self.assertIsNone(lua.eval('other'))

    def test_partial_planar_hit_dispatches_once_with_spillover(self):
        lua = self.lua
        lua.execute('Charge()')
        self.assertTrue(lua.eval('Hit(0,{planar=16})'))
        self.assertEqual(lua.eval('health.currenthealth'), 94)
        self.assertEqual(lua.eval('defender.events.attacked[1].damageresolved'), 6)
        self.assertEqual(lua.eval('attacker.events.onhitother[1].damageresolved'), 6)
        self.assertEqual(lua.eval('defender.events.attacked[1].damage'), 6)
        self.assertEqual(lua.eval('defender.events.attacked[1].original_damage'), 0)
        self.assertEqual(lua.eval('defender.events.attacked[1].spdamage.planar'), 16)
        self.assertEqual(lua.eval('attacker.events.onhitother[1].damage'), 6)
        self.assertEqual(lua.eval('N(defender,"attacked")'), 1)
        self.assertEqual(lua.eval('N(attacker,"onhitother")'), 1)
        self.assertEqual(lua.eval('own'), 1)
        self.assertEqual(lua.eval('other'), 1)
        self.assertEqual(lua.eval('own_damage'), 6)
        self.assertEqual(lua.eval('other_damage'), 6)

    def test_environmental_damage_and_hunger_delay_charge_and_small_gap_refuses(self):
        lua = self.lua
        lua.execute('for i=1,5 do Charge() end')
        self.assertEqual(lua.eval('health:DoDelta(-4,true,"cold")'), 0)
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 46)
        self.assertEqual(lua.eval('health:DoDelta(-4,true,"hunger")'), -4)
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 46)
        lua.execute('now=30')
        self.assertFalse(lua.eval('Charge()'))
        lua.execute('health:DoDelta(-7,false,"fire"); now=32.9')
        self.assertFalse(lua.eval('Charge()'))
        lua.execute('now=33')
        self.assertTrue(lua.eval('Charge()'))
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 49)
        self.assertEqual(lua.eval('inv.strings'), 56)

    def test_temporary_health_modifier_and_invincibility_keep_native_precedence(self):
        lua = self.lua
        lua.execute('''
            Charge()
            modifier=function(_,amount) modcalls=(modcalls or 0)+1; return amount/2 end
            health.deltamodifierfn=modifier
            health.invincible=true
        ''')
        self.assertEqual(lua.eval('health:DoDelta(-10,false,"fire")'), 0)
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 10)
        self.assertIsNone(lua.eval('modcalls'))
        lua.execute('health.invincible=false; health.redirect=function() return true end')
        self.assertEqual(lua.eval('health:DoDelta(-10,false,"fire")'), 0)
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 10)
        lua.execute('health.redirect=nil')
        self.assertEqual(lua.eval('health:DoDelta(-10,false,"fire")'), 0)
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 5)
        self.assertEqual(lua.eval('modcalls'), 1)
        self.assertTrue(lua.eval('health.deltamodifierfn==modifier'))
        lua.execute('health.deltamodifierfn=nil')
        self.assertEqual(lua.eval('health:DoDelta(-4,false,"fire")'), 0)
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 1)

    def test_sacrifices_bypass_shield_and_forced_death_clears_it(self):
        lua = self.lua
        lua.execute('Charge();health:DoDelta(-5,false,"builder",true,nil,true)')
        self.assertEqual(lua.eval('health.currenthealth'), 95)
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 10)
        lua.execute('health:ForceKill()')
        self.assertEqual(lua.eval('health.currenthealth'), 0)
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 0)

    def test_equipped_load_keeps_item_shield_and_restores_same_wearer_cooldown(self):
        lua = self.lua
        lua.execute('''
            Charge(); Charge(); health:DoDelta(-3,false,'acidrain')
            saved=inv:OnSave()
            inv:Unequip(armor)
            inv:Equip(SpawnSaveRecord(saved.equip.body))
        ''')
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 17)
        lua.execute('''
            inv:Unequip(armor); now=200; defender.userid=''
            saved.equip.body.armor.cooldown=10
            inv:OnLoad(saved)
            assert(armor._klbq_armor_shield:value()==17)
            defender.userid='KU_defender'; defender:PushEvent('setowner')
        ''')
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 17)
        self.assertFalse(lua.eval('Charge()'))
        lua.execute('now=203')
        self.assertTrue(lua.eval('Charge()'))
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 27)
        lua.execute('inv:Unequip(armor); defender.userid="KU_other"; inv:OnLoad(saved)')
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 17)

    def test_unequipped_item_keeps_shield_through_save_and_never_absorbs_until_worn(self):
        lua = self.lua
        lua.execute('''
            Charge(); Charge(); Hit(3)
            inv:Unequip(armor)
            assert(armor._klbq_armor_shield:value()==17)
            savedarmor=armor:GetSaveRecord()
            assert(savedarmor.armor.shield==17)
            Hit(10)
            assert(health.currenthealth==90 and armor._klbq_armor_shield:value()==17)
            shield:SetShield(0)
            inv:Equip(SpawnSaveRecord(savedarmor))
            Hit(10)
            assert(health.currenthealth==90 and armor._klbq_armor_shield:value()==7)
            health.currenthealth=0
            inv:Unequip(armor)
            assert(armor._klbq_armor_shield:value()==0)
        ''')

    def test_nested_heal_and_hunger_do_not_use_outer_health_modifier(self):
        lua = self.lua
        lua.execute('''
            Charge()
            health.redirect=function(self, amount, overtime, cause)
                if cause=='fire' then
                    health:DoDelta(-3,true,'hunger')
                    health:DoDelta(2,false,'heal')
                end
                return false
            end
        ''')
        self.assertEqual(lua.eval('health:DoDelta(-4,false,"fire")'), 0)
        self.assertEqual(lua.eval('health.currenthealth'), 99)
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 6)
        self.assertIsNone(lua.eval('health.deltamodifierfn'))

    def test_held_stack_completes_multiple_charges_and_keeps_the_remainder(self):
        lua = self.lua
        lua.execute('held=Fuel(27); foreign=Fuel(24,attacker)')
        self.assertFalse(lua.eval('(Armor.Charge(defender,armor,foreign))'))
        self.assertTrue(lua.eval('(Armor.Charge(defender,armor,held))'))
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 50)
        self.assertEqual(lua.eval('held.components.stackable:StackSize()'), 7)
        self.assertFalse(lua.eval('(Armor.Charge(defender,armor,held))'))
        self.assertEqual(lua.eval('held.components.stackable:StackSize()'), 7)

    def test_owned_armor_accepts_only_the_purple_gems_needed_at_the_world_cap(self):
        lua = self.lua
        lua.execute("""
            inv:Unequip(armor)
            gem=Fuel(12,nil,'purplegem');foreign=Fuel(2,attacker,'purplegem')
            actions={};Armor.CollectUpgradeAction(gem,defender,armor,actions,false)
            assert(#actions==0)
            Armor.CollectUpgradeAction(gem,defender,armor,actions,true)
            action=actions[1]
        """)
        self.assertEqual(lua.eval('action and action.id'), 'KLBQ_UPGRADE_STRING_ARMOR')
        self.assertFalse(lua.eval('action.fn({doer=defender,target=armor,invobject=foreign})'))
        self.assertTrue(lua.eval('action.fn({doer=defender,target=armor,invobject=gem})'))
        self.assertEqual(lua.eval('shield.max_shield'), 100)
        self.assertEqual(lua.eval('gem.components.stackable:StackSize()'), 2)
        self.assertEqual(lua.eval('shield.shield'), 0)
        self.assertFalse(lua.eval('action.fn({doer=defender,target=armor,invobject=gem})'))
        lua.execute('inv:Equip(armor)')
        self.assertTrue(lua.eval('(Armor.Charge(defender,armor,Fuel(40)))'))
        self.assertEqual(lua.eval('shield.shield'), 100)

    def test_shield_growth_persists_empty_and_survives_a_lower_world_cap(self):
        lua = self.lua
        self.assertEqual(lua.eval('shield.max_shield'), 50)
        lua.execute("""
            Armor.Configure('unlimited')
            assert(Armor.Upgrade(defender,armor,Fuel(40,nil,'purplegem')))
            saved=shield:OnSave()
            Armor.Configure(75)
            shield:OnLoad(saved)
        """)
        self.assertEqual(lua.eval('shield.max_shield'), 75)
        lua.execute('saved=shield:OnSave();Armor.Configure(200);shield:OnLoad(saved)')
        self.assertEqual(lua.eval('shield.max_shield'), 200)
        lua.execute('Armor.Configure("unlimited");shield:OnLoad(saved)')
        self.assertEqual(lua.eval('shield.max_shield'), 250)
        lua.execute('shield:OnLoad({shield=28})')
        self.assertEqual(lua.eval('shield.max_shield'), 50)
        self.assertEqual(lua.eval('shield.shield'), 28)

    def test_custom_ammunition_uses_shield_and_preserves_forced_execution(self):
        lua = self.lua
        lua.execute('''
            dmg = require('klbq_kanami/damage')
            Charge(); Charge(); Charge()
        ''')
        self.assertFalse(lua.eval('dmg.BulletNormal(attacker,defender,12,nil)'))
        self.assertEqual(lua.eval('health.currenthealth'), 100)
        self.assertEqual(lua.eval('N(defender,"blocked")'), 1)
        self.assertEqual(lua.eval('N(defender,"attacked")'), 0)
        self.assertEqual(lua.eval('N(attacker,"onhitother")'), 0)
        self.assertTrue(lua.eval('dmg.BulletTrueDamage(attacker,defender,23,nil)'))
        self.assertEqual(lua.eval('health.currenthealth'), 95)
        self.assertEqual(lua.eval('defender.events.attacked[1].damage'), 5)
        self.assertEqual(lua.eval('attacker.events.onhitother[1].damage'), 5)
        lua.execute('now=30; Charge()')
        self.assertTrue(lua.eval('dmg.Execute(attacker,defender)'))
        self.assertEqual(lua.eval('health.currenthealth'), 0)
        self.assertEqual(lua.eval('armor._klbq_armor_shield:value()'), 0)


if __name__ == '__main__':
    unittest.main()
