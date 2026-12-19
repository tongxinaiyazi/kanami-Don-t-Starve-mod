"""Run installed HappyPatch wrappers and native DST health/combat, without a game process."""
import unittest
from pathlib import Path

import test_rifle
from test_review_regressions import vanilla


HAPPY = Path(r"E:\steam\steamapps\workshop\content\322330\2886753796")


class HappyFixture(unittest.TestCase):
    def load_happy(self, relative, source=None):
        path = HAPPY / relative
        if source is None:
            source = path.read_text(encoding='utf-8-sig')
        # Keep the actual source path: the production adapter must identify the
        # installed mod, rather than accept an imitation of its field names.
        return self.lua.execute('local src,name=...;return assert(loadstring(src,name))()',
                                source, '@' + path.as_posix())

    def setUp(self):
        fixture = test_rifle.Rifle(); fixture.setUp(); self.lua = fixture.lua
        self.lua.execute(vanilla('components/health.lua', 'function Health:SetMaxDamageTakenPerHit('))
        self.lua.execute('''
          happyconfigs={epic_armor_5=5,boss_maxdamagetake=7,boss_damagetake2=.9}
          GetModConfigData=function(key)return happyconfigs[key]end
          happyany={};happycomponents={}
          AddPrefabPostInit=function()end
          AddPrefabPostInitAny=function(fn)happyany[#happyany+1]=fn end
          AddComponentPostInit=function(name,fn)happycomponents[name]=fn end
          target.prefab='dragonfly';target.tags.epic=true;target.tasks={}
          target.HasAnyTag=function(s,tags)for _,tag in ipairs(tags)do if s:HasTag(tag)then return true end end;return false end
          inst.HasAnyTag=target.HasAnyTag
          target.IsAsleep=function()return false end
          target.DoTaskInTime=inst.DoTaskInTime;target.ListenForEvent=inst.ListenForEvent
          target.AddComponent=function(s,name)
            if name=='timer' then s.components.timer={TimerExists=function()return timer_invincible or false end}
            elseif name=='persistent2hm' then s.components.persistent2hm={data={}}
            else error(name)end
          end
          target.DoPeriodicTask=function()return {Cancel=function()end}end
          target.WatchWorldState=function()end
          TheWorld.state={cycles=0}
          kills=0;death_callbacks=0
          inst.events.killed=function(s,data)kills=kills+1;killdata=data end
          target.components.combat.onkilledbyother=function(victim,who)death_callbacks=death_callbacks+1;callbacksource=who end
          target.Remove=function()error('bullets must use normal death or form callbacks')end
          target.events.death=function(s,data)deathdata=data;sourceatdeath=s.components.combat.lastattacker end
          Damage=require('klbq_kanami/damage');Compat=require('klbq_kanami/compat')
        ''')


class HappyCompat(HappyFixture):
    def setUp(self):
        super().setUp()
        # These are the actual installed cap/DoDelta registrations. The later
        # unrelated freeze/fire/boss feature registrations are outside this test.
        extra = (HAPPY / 'extra/extra.lua').read_text(encoding='utf-8-sig')
        self.load_happy('extra/extra.lua', extra[:extra.index('if modconfigs("boss_notfreezable") then')])
        self.lua.execute('happycomponents.health(target.components.health);happyany[1](target);happyany={}')
        self.load_happy('epic/epic_armor.lua')
        self.lua.execute('''
          happyany[1](target);target.tasks[1]();target.tasks={}
          epicwrapper=target.components.health.SetVal
          originaldelta=target.components.health.DoDelta
          target.epicarmor2hm.timer={Cancel=function()end}
        ''')

    def assert_restored(self, expected_health):
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'), expected_health)
        self.assertTrue(self.lua.eval('target.components.health.SetVal==epicwrapper'))
        self.assertTrue(self.lua.eval('target.components.health.DoDelta==originaldelta'))
        self.assertEqual(self.lua.eval('target.components.health.maxdamagetakenperhit'), -7)
        self.assertTrue(self.lua.eval('target.epicarmor2hm.timer~=nil'))
        self.assertEqual(self.lua.eval('#target.epicarmor2hm.deltaList'), 0)
        self.lua.execute("target.components.health:DoDelta(-100,false,'ordinary',false,inst,true)")
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'), expected_health)

    def test_heart_bypasses_real_timer_and_extra_caps_but_keeps_native_armor(self):
        self.lua.execute('enemyarmor=equiparmor(target,.8);target.components.health.absorb=.5')
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertAlmostEqual(self.lua.eval('enemyarmor.condition'), 960)
        self.assert_restored(995)

    def test_fate_bypasses_actual_recovery_timer_do_delta_reduction_and_cap(self):
        self.lua.execute("ammo.prefab='klbq_ammo_fate';math.random=function()return .5 end;target.epicarmor2hm.timer=nil;timer_invincible=true")
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'), 700)
        self.assertTrue(self.lua.eval('target.components.health.SetVal==epicwrapper'))
        self.assertEqual(self.lua.eval('#target.epicarmor2hm.deltaList'), 0)
        self.lua.execute("target.components.health:DoDelta(-100,false,'ordinary',false,inst,true)")
        self.assertGreater(self.lua.eval('target.components.health.currenthealth'), 700)
        self.assertTrue(self.lua.eval('timer_invincible'))

    def test_fate_critical_and_doom_keep_native_death_credit(self):
        for ammo in ('klbq_ammo_fate', 'klbq_ammo_doom'):
            with self.subTest(ammo=ammo):
                self.setUp()
                self.lua.globals().ammoname=ammo
                self.lua.execute("ammo.prefab=ammoname;math.random=function()return .01 end")
                if ammo=='klbq_ammo_fate':
                    self.lua.execute('target.components.health.maxhealth=100000')
                self.assertTrue(self.lua.eval('shoot()'))
                self.assertEqual(self.lua.eval('target.components.health.currenthealth'), 0)
                self.assertEqual(self.lua.eval('kills'), 1)
                self.assertEqual(self.lua.eval('death_callbacks'), 1)
                for expr in ('deathdata.afflicter==inst', 'sourceatdeath==inst',
                             'callbacksource==inst', 'killdata.attacker==inst',
                             'killdata.victim==target', 'target.components.health.SetVal==epicwrapper'):
                    self.assertTrue(self.lua.eval(expr), expr)

    def test_doom_preserves_real_shadowworld_form_wrapper_without_self_kill_flag(self):
        source=(HAPPY / 'shadowworld.lua').read_text(encoding='utf-8-sig')
        start=source.index('        local oldSetVal = child.components.health.SetVal')
        end=source.index('\n    end\n    child:ListenForEvent', start)
        self.lua.execute('''
          formdeaths=0;selfkills=0
          onchildbekilled=function(child)formdeaths=formdeaths+1;formsource=child.components.combat.lastattacker end
          onchildkillself=function()selfkills=selfkills+1 end
        ''')
        self.load_happy('shadowworld.lua', 'local child=target\n'+source[start:end])
        self.lua.execute("epicwrapper=target.components.health.SetVal;ammo.prefab='klbq_ammo_doom'")
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('formdeaths'), 1)
        self.assertEqual(self.lua.eval('selfkills'), 0)
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'), .01)
        self.assertTrue(self.lua.eval('formsource==inst'))
        self.assertEqual(self.lua.eval('kills'), 0)
        self.assertTrue(self.lua.eval('target.components.health.SetVal==epicwrapper'))

    def test_doom_respects_native_minhealth_phase_and_does_not_credit_a_living_form(self):
        self.lua.execute('''
          target.components.health.minhealth=100;phases=0
          target.events.minhealth=function()phases=phases+1 end
          Damage.Execute(inst,target)
        ''')
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'), 100)
        self.assertEqual(self.lua.eval('phases'), 1)
        self.assertEqual(self.lua.eval('kills'), 0)
        self.assertTrue(self.lua.eval('target.components.health.SetVal==epicwrapper'))

    def test_outer_epic_ruin_damage_tracking_and_other_wrappers_are_preserved(self):
        source=(HAPPY / 'epic/epic_ruin.lua').read_text(encoding='utf-8-sig')
        source=source[:source.index('AddPrefabPostInitAny(function(inst)')]
        install=self.load_happy('epic/epic_ruin.lua',source+'\nreturn ModifyHealthComponent')
        install(self.lua.globals().target)
        self.lua.execute('''
          inst.tags.epic=true
          local old=target.components.health.SetVal
          target.components.health.SetVal=function(...)outercalls=(outercalls or 0)+1;return old(...)end
          epicwrapper=target.components.health.SetVal
          Damage.BulletTrueDamage(inst,target,300,gun)
        ''')
        self.assertEqual(self.lua.eval('outercalls'),1)
        self.assertEqual(self.lua.eval('target.components.persistent2hm.data.epicruin2hm.totalEpicDamage'),300)
        self.assert_restored(700)

    def test_nested_same_attacker_ordinary_hit_keeps_real_defense(self):
        self.lua.execute('''
          local old=target.components.health.SetVal
          target.components.health.SetVal=function(self,val,cause,afflicter)
            if not nesting then
              nesting=true;self:SetVal(self.currenthealth-40,cause,afflicter);nesting=false
            end
            return old(self,val,cause,afflicter)
          end
          epicwrapper=target.components.health.SetVal
          Damage.BulletTrueDamage(inst,target,300,gun)
        ''')
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),700)
        # Only the nested ordinary hit goes into HappyPatch's damage accumulator.
        self.assertEqual(self.lua.eval('target.epicarmor2hm.totalDelta'),40)
        self.assertTrue(self.lua.eval('target.components.health.SetVal==epicwrapper'))

    def test_error_restores_root_ancestor_and_future_defenses(self):
        self.lua.execute('''
          local old=target.components.health.SetVal
          target.components.health.SetVal=function(...)
            old(...);error('deliberate outer callback failure')
          end
          failingroot=target.components.health.SetVal
          success,failure=pcall(Damage.BulletTrueDamage,inst,target,300,gun)
        ''')
        self.assertFalse(self.lua.eval('success'))
        self.assertIn('deliberate outer callback failure',self.lua.eval('failure'))
        self.assertTrue(self.lua.eval('target.components.health.SetVal==failingroot'))
        self.lua.execute('target.components.health.SetVal=epicwrapper')
        self.assert_restored(700)

    def test_passive_true_damage_keeps_happy_timer_defense(self):
        self.lua.execute('Damage.TrueDamage(inst,target,300,gun)')
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),1000)
        self.assertTrue(self.lua.eval('target.components.health.SetVal==epicwrapper'))


class ToadstoolCompat(HappyFixture):
    def install(self, armor_first=False, with_armor=True, intermediate=False):
        self.lua.execute("""
          inst.prefab='klbq_kanami';inst.components.klbq_kanami=component
          inst._klbq_string={set=function()end,value=function()return false end}
          component.state.deadlines.passive=999 -- isolate the bullet from Echo
          target.prefab='toadstool'
          hp=target.components.health
          hp.currenthealth=200000;hp.maxhealth=200000
          hp:SetMaxDamageTakenPerHit(1000)
          env={HM4={
            use=function()return {isHardEnabled=function()return true end,
              get=function()return 'tier5' end,prefabTag=function()end}end,
            define=function(_,module) armor=module end}}
          happyconfigs={i23_worldset_sp_limmax=.1,i23_worldset_sp_limmax_epic=.005,
            i23_worldset_sp_limtime=1,i40_limdmg_min=68}
          count=10; math.random=function()return .01 end
        """)
        def load(mod, rel, start=None, stop=None, call=""):
            path=HAPPY.parent/mod/rel
            source=path.read_text(encoding='utf-8-sig')
            if start:
                source=source[source.index(start):source.index(stop,source.index(start))]+"\n"+call
            self.lua.execute('local s,n=...;assert(loadstring(s,n))()',source,
                             '@../mods/workshop-'+mod+'/'+rel)
        def limiter():
            load('3515569589','modmain.lua')
            self.lua.execute('happycomponents.health(hp,target)')
        def shield():
            if with_armor:
                load('3442966746','systems/epic_cross/epic_armor.lua')
                self.lua.execute('assert(armor.applyToEntity(target))')
        if armor_first:
            shield();limiter()
        else:
            limiter()
            if intermediate:
                self.lua.execute("""
                  local oldSetVal=hp.SetVal
                  hp.SetVal=function(...) forwarded=true;return oldSetVal(...) end
                """)
            shield()
        load('3442966746','gameplay/hard/bosses/toadstool.lua',
             'local function doDamageDeltaList','local function SetupMushroomSproutWorkable',
             'InitDamageAccumulate(target)')
        self.lua.execute('root=hp.SetVal')

    def test_critical_hits_ignore_cap_and_exhausted_frequency_in_both_orders(self):
        for first in (False,True):
            with self.subTest(armor_first=first):
                self.setUp()
                self.install(first)
                self.lua.execute("ammo.prefab='klbq_ammo_fate';assert(shoot())")
                self.assertEqual(self.lua.eval('hp.currenthealth'),194000)
                self.lua.execute("hp.I40HurtNum=1;now=3;assert(shoot())")
                self.assertEqual(self.lua.eval('hp.currenthealth'),188000)
                self.lua.execute("""
                  assert(hp.I40Newhealth==hp.currenthealth and hp.I40HurtNum==1)
                  assert(target.epicarmor2hm.totalDelta==0 and hp.SetVal==root)
                  assert(target.damage_accumulate_2hm.totalDelta==12000)
                  hp:SetVal(187900,'ordinary',inst);assert(hp.currenthealth==188000)
                  hp.I40HurtNum=0;hp:SetVal(186000,'ordinary',inst)
                  assert(hp.currenthealth==187000)
                """)

    def test_doom_does_not_trigger_red_shield_and_kills_through_active_shield(self):
        for mode in ('ready','charging','recovery'):
            with self.subTest(mode=mode):
                self.setUp()
                self.install()
                if mode=='charging':
                    self.lua.execute('target.epicarmor2hm.timer={};hp.I40HurtNum=1')
                if mode=='recovery':
                    self.lua.execute('timer_invincible=true')
                self.lua.execute("ammo.prefab='klbq_ammo_doom';assert(shoot())")
                self.assertEqual(self.lua.eval('hp.currenthealth'),0)
                self.lua.execute("""
                  assert(hp.I40Newhealth==0 and hp:IsDead() and hp.SetVal==root)
                  assert(target.epicarmor2hm.totalDelta==0)
                  assert(kills==1 and death_callbacks==1 and deathdata.afflicter==inst)
                """)

    def test_super_limit_syncs_death_callback_and_restores_after_error(self):
        self.install(armor_first=True)
        self.lua.execute("""
          local death=target.events.death
          target.events.death=function(s,data)
            assert(hp:IsDead() and hp.I40Newhealth==0)
            death(s,data)
            error('death listener failed')
          end
          local ok,err=pcall(Damage.Execute,inst,target)
          assert(not ok and string.find(err,'death listener failed'))
          assert(hp.SetVal==root and hp.currenthealth==0 and hp.I40Newhealth==0)
          hp:SetVal(200000,'heal',inst)
          hp:SetVal(197000,'ordinary',inst)
          assert(hp.currenthealth==199000 and hp.I40Newhealth==199000)
          assert(target.epicarmor2hm.totalDelta==1000 and hp.I40HurtNum==1)
        """)

    def test_class_gate_with_real_super_limit_shield_and_toadstool_callbacks(self):
        for first in (True,False):
            with self.subTest(armor_first=first):
                self.setUp()
                test_rifle.Rifle.use_standard_health(self)
                self.lua.execute("hp.SetVal=nil;Health.SetVal=block")
                self.install(first,intermediate=not first)
                self.lua.execute("""
                  hp.I40HurtNum=1;target.epicarmor2hm.timer={}
                  ammo.prefab='klbq_ammo_fate';assert(shoot())
                  assert(hp.currenthealth==194000 and hp.I40Newhealth==194000)
                  assert(target.damage_accumulate_2hm.totalDelta==6000)
                  now=3;ammo.prefab='klbq_ammo_doom';assert(shoot())
                  assert(hp:IsDead() and hp.I40Newhealth==0 and not blocked)
                  assert(deaths==1 and pre==2 and hp.SetVal==root)
                """)
                if not first:
                    self.assertTrue(self.lua.eval('forwarded'))

    def test_super_limit_alone_keeps_ordinary_hit_counter_and_health_in_sync(self):
        self.install(with_armor=False)
        self.lua.execute("hp.I40HurtNum=1;assert(shoot())")
        self.assertEqual(self.lua.eval('hp.currenthealth'),199950)
        self.lua.execute("assert(hp.I40Newhealth==hp.currenthealth and hp.I40HurtNum==1)")


if __name__=='__main__':unittest.main(verbosity=2)
