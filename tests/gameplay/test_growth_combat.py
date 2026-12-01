"""Growth against native combat, health, and inventory action callbacks."""
import unittest
import zipfile

import test_rifle
from test_review_regressions import GAME, vanilla


class GrowthCombat(unittest.TestCase):
    def setUp(self):
        test_rifle.Rifle.setUp(self)
        with zipfile.ZipFile(GAME) as game:
            self.lua.execute('SpDamageUtil=(function() ' + game.read('scripts/components/spdamageutil.lua').decode() + ' end)()')
        for method in ('DoAttack','DoAreaAttack'):
            self.lua.execute(vanilla('components/combat.lua',f'function Combat:{method}('))
        self.lua.execute('''
          inst.prefab='klbq_kanami'
          inst._klbq_string={set=function(self,v) self.v=v end,value=function(self) return self.v end}
          local combat=inst.components.combat
          combat.CalcDamage=function(_,_,_,mult) return 20*(mult or 1),{planar=5} end
          combat.GetWeapon=function() return nil end
          combat.CanHitTarget=function() return true end
          combat.IsValidTarget=function() return true end
          combat.CalcReflectedDamage=function() return 0 end
          combat.ClearAttackTemps=function() end
          combat.areahitdamagepercent=.5
          component=require('components/klbq_kanami')(inst)
          inst.components.klbq_kanami=component
          Rules=require('klbq_kanami/rules');Damage=require('klbq_kanami/damage')
          Rules.Grow(component.state)
          function wrap(entity)
            hooks.health(entity.components.health)
            hooks.combat(entity.components.combat)
            entity.components.combat.GetImpactSound=function() end
          end
          wrap(target)
          function newtarget()
            local result={}
            for k,v in pairs(target) do result[k]=v end
            result.tags={};result.events={}
            result.components={health=makehealth(result,1000),combat=makecombat(result)}
            wrap(result)
            return result
          end
          other=newtarget();proxy=newtarget()
          body=target.components.health
        ''')

    def test_direct_combat_damage_scales_physical_planar_and_bonus_once(self):
        self.lua.execute('''
          component.state.deadlines.passive=10
          inst.components.combat.bonusdamagefn=function() return 30 end
          target.components.combat:GetAttacked(inst,100,nil,nil,{planar=50})
        ''')
        self.assertAlmostEqual(self.lua.eval('body.currenthealth'),1000-180*1.01)

    def test_combat_and_health_redirects_apply_global_bonus_once(self):
        self.lua.execute('''
          component.state.deadlines.passive=10
          target.components.combat.redirectdamagefn=function() return proxy end
          proxy.components.health.redirect=function(_,amount,ot,cause,ignore,attacker,ignoreabsorb)
            other.components.health:DoDelta(amount,ot,cause,ignore,attacker,ignoreabsorb)
            return true
          end
          target.components.combat:GetAttacked(inst,100)
        ''')
        self.assertEqual(self.lua.eval('body.currenthealth'),1000)
        self.assertEqual(self.lua.eval('proxy.components.health.currenthealth'),1000)
        self.assertAlmostEqual(self.lua.eval('other.components.health.currenthealth'),899)

    def test_native_area_attack_echoes_once_on_both_recipients_with_own_power(self):
        self.lua.execute('''
          component.state.zenabled=true
          inst.components.combat.areahitrange=4
          proxy.components.combat.redirectdamagefn=function() return target end
          TheSim.FindEntities=function() return {proxy,other} end
          inst.components.combat:DoAttack(target)
        ''')
        mult=1.5*1.01
        primary=1000-25*mult
        secondary=1000-15*mult
        self.assertAlmostEqual(self.lua.eval('body.currenthealth'),primary-15*mult-20*mult-primary*.06)
        self.assertAlmostEqual(self.lua.eval('other.components.health.currenthealth'),secondary-10*mult-secondary*.06)
        self.assertEqual(self.lua.eval('proxy.components.health.currenthealth'),1000)
        self.assertEqual(self.lua.eval("component:Remaining('passive')"),1.5)

    def test_owned_native_bomb_preserves_source_and_groups_two_recipients(self):
        self.lua.execute('''
          bomb={components={},prefab='pumpkin_bomb',HasTag=function() return false end,PushEvent=function() end}
          local push=target.PushEvent
          function target:PushEvent(event,data)
            if event=='attacked' and not first_source then first_source=data.attacker end
            return push(self,event,data)
          end
          local explosive={inst=bomb,pvpattacker=inst}
          function explosive:OnBurnt()
            target.components.combat:GetAttacked(bomb,20,nil,nil,{planar=5})
            other.components.combat:GetAttacked(bomb,20,nil,nil,{planar=5})
          end
          hooks.explosive(explosive)
          explosive:OnBurnt()
        ''')
        base = 1000 - 25*1.01
        expected = base - 20*1.01 - base*.04
        self.assertAlmostEqual(self.lua.eval('body.currenthealth'),expected)
        self.assertAlmostEqual(self.lua.eval('other.components.health.currenthealth'),expected)
        self.assertEqual(self.lua.eval('first_source.prefab'),'pumpkin_bomb')

    def test_owned_complex_projectile_groups_both_native_source_paths(self):
        self.lua.execute('''
          bomb={components={},prefab='waterplant_bomb',HasTag=function() return false end,PushEvent=function() end}
          local projectile={inst=bomb,attacker=inst}
          function projectile:Hit()
            target.components.combat:GetAttacked(inst,20)
            other.components.combat:GetAttacked(bomb,20)
          end
          projectile.Launch=function() end
          hooks.complexprojectile(projectile)
          projectile:Hit()
        ''')
        base = 1000 - 20*1.01
        self.assertLess(self.lua.eval('body.currenthealth'),base)
        self.assertAlmostEqual(self.lua.eval('other.components.health.currenthealth'),base-20*1.01-base*.04)

    def test_domain_scope_keeps_body_ten_and_echoes_on_redirected_health(self):
        self.lua.execute('''
          component.state.zenabled=true
          local combat=inst.components.combat
          combat.bonusdamagefn=function() return 300 end
          body.redirect=function(_,amount,ot,cause,ignore,attacker,ignoreabsorb)
            other.components.health:DoDelta(amount,ot,cause,ignore,attacker,ignoreabsorb)
            return true
          end
          component:WithEchoWindow(function()
            target.components.combat:GetAttacked(inst,10,nil,'klbq_domain_pulse')
          end,{power=10,zmult=1.5})
        ''')
        self.assertEqual(self.lua.eval('body.currenthealth'),1000)
        self.assertAlmostEqual(self.lua.eval('other.components.health.currenthealth'),990-15*1.01-990*.06)
        self.assertEqual(self.lua.eval('inst.components.combat.bonusdamagefn()'),300)

    def test_native_minimum_health_event_does_not_reserve_echo_cooldown(self):
        self.lua.execute('''
          body.minhealth=1000
          inst.components.combat:DoAttack(target)
        ''')
        self.assertEqual(self.lua.eval('body.currenthealth'),1000)
        self.assertEqual(self.lua.eval("component:Remaining('passive')"),0)

    def test_native_true_and_bullet_channels_and_execution(self):
        self.lua.execute('''
          component.state.deadlines.passive=10
          body:DoDelta(-100,nil,'direct',nil,inst,true)
          assert(Damage.TrueDamage(inst,target,100))
          assert(Damage.BulletNormal(inst,target,100,gun))
          assert(Damage.BulletTrueDamage(inst,target,100,gun))
        ''')
        self.assertAlmostEqual(self.lua.eval('body.currenthealth'),596)
        self.assertTrue(self.lua.eval('Damage.Execute(inst,target)'))
        self.assertEqual(self.lua.eval('body.currenthealth'),0)

    def test_right_click_uses_one_owned_crystal_and_full_cap_spends_none(self):
        self.lua.execute(vanilla('components/inventory.lua','function Inventory:UseItemFromInvTile('))
        self.lua.execute('''
          local owner=inst
          consumed=0
          crystal={prefab='klbq_resource_bablo_crystal',IsValid=function() return true end,
            components={inventoryitem={GetGrandOwner=function() return owner end,
              RemoveFromOwner=function(_,whole)
                assert(not whole)
                return {Remove=function() consumed=consumed+1 end}
              end}},replica={inventoryitem={IsGrandOwner=function(_,doer) return doer==owner end}}}
          actions={}
          inst.replica={inventory={GetActiveItem=function() end}}
          local collect=componentactions.INVENTORYinventoryitem
          collect(crystal,inst,actions,false);assert(#actions==0)
          collect(crystal,inst,actions,true);assert(actions[1]==registeredactions.KLBQ_BABLO_USE)
          local use=actions[1].fn
          owner=other;assert(not use({doer=inst,invobject=crystal}))
          owner=inst
          local inventory=inst.components.inventory
          inventory.CanAccessItem=function(_,item) return item==crystal and owner==inst end
          inventory.GetActiveItem=function() end
          inst.components.playeractionpicker={GetInventoryActions=function(_,item,right)
            local raw={};collect(item,inst,raw,right)
            return raw[1] and {{action=raw[1],doer=inst,invobject=item}} or {}
          end}
          inst.sg={HasStateTag=function() return false end}
          SetClientRequestedAction=function() end;ClearClientRequestedAction=function() end
          inst.components.locomotor.PushAction=function(_,action) assert(action.action.fn(action)) end
          inventory:UseItemFromInvTile(crystal)
          assert(consumed==1 and component.state.bablo_echo==2 and component.state.bablo_damage==2)
          Rules.ConfigureGrowth(.1,0)
          component.state.bablo_echo=4
          assert(not use({doer=inst,invobject=crystal}))
          assert(consumed==1)
        ''')


if __name__ == '__main__':
    unittest.main()
