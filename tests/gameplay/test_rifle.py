"""Shared rifle: native Combat/Inventory/Armor/Health paths, no game process."""
import unittest
import zipfile
import test_component
from test_review_regressions import GAME, ROOT, register, vanilla


class Rifle(unittest.TestCase):
    def setUp(self):
        fixture = test_component.Lifecycle(); fixture.setUp(); self.lua = fixture.lua
        path = ROOT / 'mods/klbq_kanami/scripts/klbq_kanami/rifle.lua'
        if path.exists():
            self.lua.execute('package.preload[...] = function() ' + path.read_text(encoding='utf-8-sig') + ' end', 'klbq_kanami/rifle')
        register(self.lua)
        self.lua.execute('Health={};Combat={};Inventory={};Armor={}')
        for cls, path, names in [
            ('Health', 'health', ('GetPercent','GetMaxWithPenalty','IsInvincible','IsDead','CanFadeOut','DoDelta','SetVal')),
            ('Combat', 'combat', ('GetAttacked','GetAttacked_Internal')),
            ('Inventory', 'inventory', ('ApplyDamage','DropEverything')),
            ('Armor', 'armor', ('GetAbsorption','GetBonusDamage','TakeDamage')),
        ]:
            for name in names:
                self.lua.execute(vanilla('components/'+path+'.lua', 'function '+cls+':'+name+'('))
        self.lua.execute('''
          math.clamp=function(n,a,b)return math.max(a,math.min(n,b))end
          IsRangedWeapon=function(w)return w and w:HasTag('rangedweapon')end
          CanEntityBecomeCorpse=function()return false end;NotifyPlayerProgress=function()end
          TheWorld.PushEvent=function(s,n,d)worlddeath=(worlddeath or 0)+(n=='entity_death' and 1 or 0)end
          TheWorld.components={charlie_tracker={IsCharlieDefeated=function()return false end}}
          ProfileStatsAdd=function()end
          EquipSlot={Count=function()return 1 end,FromID=function()return 'body' end}
          GetGhostEnabled=function()return true end;GetGameModeProperty=function()return false end
          function modifier()return {Get=function()return 1 end}end
          function makehealth(entity,amount)
            return setmetatable({inst=entity,currenthealth=amount,maxhealth=amount,penalty=0,
              nonlethal_pct=0,absorb=0,playerabsorb=0,nofadeout=true,
              externalabsorbmodifiers={Get=function()return 0 end},
              externalreductionmodifiers={Get=function()return 0 end}}, {__index=Health})
          end
          function makecombat(entity)
            return setmetatable({inst=entity,externaldamagetakenmultipliers=modifier(),
              externaldamagemultipliers=modifier(),ShouldRecoil=function(s,a,w,d)return false,d end,
              GetWeapon=function()return gun end,CanTarget=function()return true end}, {__index=Combat})
          end
          function armor(entity,amount)
            local a=setmetatable({inst=entity,condition=1000,absorb_percent=amount,
              conditionlossmultipliers=modifier(),CanResist=function()return true end,
              SetCondition=function(s,n)s.condition=n end},{__index=Armor})
            return {components={armor=a,inventoryitem={}}},a
          end
          inst.prefab='wilson';inst.components.klbq_kanami=nil;inst._klbq_string=nil;inst.events={}
          inst.components.health=makehealth(inst,150);inst.components.combat=makecombat(inst)
          inst.components.combat.bonusdamagefn=function()return 0 end
          inst.ForceFacePoint=function()end
          inst.components.inventory=setmetatable({inst=inst,equipslots={},itemslots={},maxslots=2,
            GetEquippedItem=function()return gun end,IsItemEquipped=function(s,item)return item==gun end}, {__index=Inventory})
          function equiparmor(who,percent)
            local item,a=armor(who,percent);who.components.inventory.equipslots.body=item;return a
          end
          target={components={},tags={},events={},Transform={GetWorldPosition=function()return 100000,0,100000 end},
            entity={IsVisible=function()return true end},IsValid=inst.IsValid,IsInLimbo=inst.IsInLimbo,
            HasTag=inst.HasTag,PushEvent=inst.PushEvent,AddTag=inst.AddTag,RemoveTag=inst.RemoveTag}
          target.components.health=makehealth(target,1000);target.components.combat=makecombat(target)
          target.components.inventory=setmetatable({inst=target,equipslots={}}, {__index=Inventory})
          count=20;spent=0
          ammo={prefab='klbq_ammo_heart',HasTag=function(s,t)return t=='klbq_ammo' end,
            components={stackable={StackSize=function()return count end,
              Get=function()count=count-1;return {Remove=function()spent=spent+1 end}end}},Remove=function()spent=spent+1 end}
          container={GetItemInSlot=function()return count>0 and ammo or nil end,
            RemoveItemBySlot=function()count=0;return ammo end}
          function newgun()return {prefab='klbq_finale',components={container=container,inventoryitem={},equippable={}},
            HasTag=function(s,t)return t=='klbq_finale' or t=='rangedweapon' end,
            PushEvent=function()end,IsValid=function()return true end}end
          gun=newgun()
          function shoot()return registeredactions.KLBQ_SHOOT.fn({doer=inst,target=target})end
          TheNet.GetPVPEnabled=function()return false end
        ''')

    def use_standard_health(self):
        # Give native methods the same source metadata and class layout as DST.
        for name in ('SetVal', 'GetMaxWithPenalty', 'CanFadeOut'):
            source = vanilla('components/health.lua', 'function Health:'+name+'(')
            self.lua.execute('assert(loadstring(...))()', source, '@scripts/components/health.lua')
        self.lua.execute("""
          hp=target.components.health; Health.__index=Health;setmetatable(hp,Health)
          inst.prefab='klbq_kanami';inst.components.klbq_kanami=component
          inst._klbq_string={set=function()end,value=function()return false end}
          component.state.deadlines.passive=999
          function block() blocked=(blocked or 0)+1 end
          hp.SetVal=block
          pre=0;minimum=0;deaths=0;credits=0
          target.events.pre_health_setval=function()pre=pre+1 end
          target.events.minhealth=function()minimum=minimum+1 end
          target.events.death=function(_,d)deaths=deaths+1;credit=d.afflicter end
          inst.events.killed=function()credits=credits+1 end
          math.random=function()return .5 end
        """)

    def test_bullet_uses_native_class_under_unknown_instance_gate(self):
        self.use_standard_health()
        self.lua.execute("""
          assert(shoot() and hp.currenthealth==950 and pre==1)
          assert(not blocked and hp.SetVal==block)
          hp:SetVal(0); assert(blocked==1 and hp.currenthealth==950)
          ammo.prefab='klbq_ammo_fate';now=3
          assert(shoot() and hp.currenthealth==650 and pre==2)
          ammo.prefab='klbq_ammo_doom';now=6
          assert(shoot() and hp.currenthealth==0 and pre==3)
          assert(credit==inst and deaths==1 and credits==1 and worlddeath==1)
        """)

    def test_class_gate_independent_write_preserves_phases_and_death(self):
        self.use_standard_health()
        self.lua.execute("""
          Health.SetVal=block;hp.SetVal=nil
          assert(shoot() and hp.currenthealth==950 and pre==1)
          ammo.prefab='klbq_ammo_fate';now=3
          assert(shoot() and hp.currenthealth==650 and pre==2)
          hp.minhealth=120;ammo.prefab='klbq_ammo_doom';now=6
          assert(shoot() and hp.currenthealth==120 and minimum==1)
          assert(deaths==0 and credits==0 and pre==3)
          hp.minhealth=0;now=9
          assert(shoot() and hp:IsDead() and minimum==2 and pre==4)
          assert(not blocked and hp.SetVal==block and hp.causeofdeath==inst)
          assert(credit==inst and deaths==1 and credits==1 and worlddeath==1)
        """)

    def test_callback_heal_never_causes_a_second_write(self):
        self.use_standard_health()
        self.lua.execute("""
          Health.SetVal=block
          target.events.healthdelta=function()hp.currenthealth=hp.currenthealth+25 end
          assert(shoot() and hp.currenthealth==975 and pre==1 and not blocked)
        """)

    def test_class_gate_preserves_corpse_and_fade_behaviors(self):
        self.use_standard_health()
        self.lua.execute("""
          Health.SetVal=block; ammo.prefab='klbq_ammo_doom'
          hp.nofadeout=false;hp.destroytime=3
          ErodeAway=function()end
          target.DoTaskInTime=function(_,delay,fn)
            assert(delay==3 and fn==ErodeAway);return 'erode'
          end
          assert(shoot() and target.erode_task=='erode' and not target.persists)
          assert(target:HasTag('NOCLICK') and deaths==1)
        """)
        self.setUp()
        self.use_standard_health()
        self.lua.execute("""
          Health.SetVal=block;ammo.prefab='klbq_ammo_doom'
          CanEntityBecomeCorpse=function()return true end
          target.IsAsleep=function()return false end
          target.ListenForEvent=function(_,event,fn)assert(event=='entitysleep');sleep=fn end
          target.sg={GoToState=function(_,state)assert(state=='corpse')end}
          target.PushEventImmediate=function(_,event)corpse_event=event end
          assert(shoot() and hp.is_corpsing and deaths==1)
          sleep(target);assert(corpse_event=='forcecorpsereplace')
        """)

    def test_player_health_keeps_instance_defense(self):
        self.use_standard_health()
        self.lua.execute("""
          target.tags.player=true;target.isplayer=true
          require('klbq_kanami/compat').BulletSetVal(hp,800,'shot',inst)
          assert(blocked==1 and hp.currenthealth==1000)
        """)

    def test_finale_fx_for_all_rounds_host_client_and_dedicated(self):
        self.lua.execute("""
          created={}
          function noop() end
          factories={}
          Asset=noop; Prefab=function(name,fn) factories[name]=fn;return fn end
          ANIM_ORIENTATION={OnGround=1}
          function CreateEntity()
            local e={GUID=#created+1,events={},AddTag=noop,Remove=noop}
            e.entity=setmetatable({AddNetwork=function()e.network=true end},{__index=function()return noop end})
            e.Transform={GetWorldPosition=function()return e.x,e.y,e.z end,
              SetPosition=function(_,x,y,z)e.x=x;e.y=y;e.z=z end}
            e.AnimState=setmetatable({PlayAnimation=function(_,a)e.anim=a end,
              SetBank=function(_,b)e.bank=b end,SetBuild=function(_,b)e.build=b end,
              SetFinalOffset=function(_,d)e.depth=d end,
              SetScale=function(_,scale,width)e.scale=scale;e.width=width end},{__index=function()return noop end})
            e.ForceFacePoint=function(_,x,y,z)e.tx=x;e.tz=z end
            e.ListenForEvent=inst.ListenForEvent
            e.DoTaskInTime=function(s,t,fn)s.timeout=t end
            table.insert(created,e)
            return e
          end
          TheNet.IsDedicated=function()return dedicated end
          SpawnPrefab=function(n)return assert(factories[n],n)()end
          playerpostinit(inst)
        """)
        path = ROOT / 'mods/klbq_kanami/scripts/prefabs/klbq_finale_shot_fx.lua'
        self.lua.execute(path.read_text(encoding='utf8'))
        self.lua.execute("""
          count=0; assert(not shoot() and #created==0)
          count=3
          inst.components.health.maxhealth=5000; inst.components.health.currenthealth=5000
          target.components.health.maxhealth=5000; target.components.health.currenthealth=5000
          target.Transform.GetWorldPosition=function()return -3,0,4 end
          for i,style in ipairs({'heart','fate','doom'}) do
            now=2*i; created={}; ammo.prefab='klbq_ammo_'..style
            if style=='doom' then target.events.death=function() target.Transform=nil end end
            local expected=style=='doom' and 4 or 3
            assert(shoot() and spent==i and #created==expected)
            if expected==4 then assert(created[4].anim=='doom_finish' and created[4].x==-3 and created[4].z==4) end
            for j,part in ipairs({'flash','trail','burst'}) do
              local sprite=created[j]
              assert(sprite.anim==style..'_'..part and sprite.events.animover==sprite.Remove)
              assert(sprite.network and sprite.timeout==3 and not sprite.persists)
            end
            assert(math.abs(created[2].scale*6-3.85)<.001)
            assert(created[2].width==1)
            assert(created[2].tx==-3 and created[2].tz==4)
            assert(created[3].x==-3 and created[3].z==4)
            assert(not shoot() and #created==expected)
          end
          created={}; now=10; count=1; ammo.prefab='klbq_ammo_heart'
          inst.components.health.currenthealth=1000; target.components.health.currenthealth=10
          target.Transform={GetWorldPosition=function()return 2,0,1 end}
          assert(shoot() and #created==3 and created[3].anim=='heart_burst')
          created={}; now=12; count=1; ammo.prefab='klbq_ammo_doom'
          inst.components.health.currenthealth=1000; target.components.health.currenthealth=500
          target.components.health.minhealth=1
          target.Transform={GetWorldPosition=function()return 2,0,1 end}
          assert(shoot() and target.components.health.currenthealth==1 and #created==3)
          dedicated=true; created={}
          local shot={ammo='klbq_ammo_fate',x=1,y=0,z=3,tx=1.02,tz=3}
          require('klbq_kanami/rifle').PlayShot(shot)
          assert(#created==2 and created[1].anim=='fate_flash' and created[2].anim=='fate_burst')
          TheWorld.ismastersim=false; dedicated=false
          require('klbq_kanami/rifle').PlayShot(shot)
          assert(#created==2)
          -- First replication alone must start playback, even without dirty events.
          for _,style in ipairs({'heart','fate','doom'}) do
            for _,part in ipairs({'flash','trail','burst'}) do
              local clip=style..'_'..part
              local remote=SpawnPrefab('klbq_finale_'..clip..'_fx')
              assert(remote.anim==clip and remote.network and not remote.timeout)
              local group=style=='fate' and 'shot' or style
              assert(remote.bank=='klbq_finale_'..group..'_fx' and remote.build==remote.bank and remote.depth==3)
            end
          end
          local finish=SpawnPrefab('klbq_finale_doom_finish_fx')
          assert(finish.bank=='klbq_finale_finish_fx' and finish.bank==finish.build and finish.depth>3)
        """)

    def test_lock_pauses_without_ammo_or_when_busy_and_releases_when_holstered(self):
        self.lua.execute('''
          inst.components.health:SetVal(10000)
          inst.DoPeriodicTask=function(s,period,fn) tick=fn;return {Cancel=function() canceled=true end} end
          busy=false;inst.sg={HasStateTag=function(s,t) return t=="busy" and busy end}
          count=0
          assert(registeredactions.KLBQ_SHOOT_LOCK.fn({doer=inst,target=target}))
          assert(spent==0 and inst._klbq_rifle_lock)
          count=3;busy=true;now=1;tick();assert(spent==0)
          busy=false;tick();assert(spent==1)
          local old=gun;gun=nil;inst:PushEvent("unequip",{item=old})
          assert(canceled and inst._klbq_rifle_lock==nil)
          now=10;tick();assert(spent==1)
        ''')

    def test_lock_reuses_shot_cooldown_and_clears_on_phase_or_manual_retarget(self):
        self.lua.execute('''
          inst.components.health:SetVal(10000)
          inst.DoPeriodicTask=function(s,period,fn) tick=fn;return {Cancel=function() canceled=true end} end
          subscriptions={}
          inst.ListenForEvent=function(s,event,fn,source)
            if source then subscriptions[event]=fn else s.events[event]=fn end
          end
          inst.RemoveEventCallback=function(s,event,fn,source)
            if source then subscriptions[event]=nil else s.events[event]=nil end
          end
          rifle=require('klbq_kanami/rifle')
          target.prefab='alterguardian_phase1'
          assert(registeredactions.KLBQ_SHOOT_LOCK.fn({doer=inst,target=target}))
          assert(spent==1)
          now=1;tick()
          assert(spent==1)
          now=1.5;tick()
          assert(spent==2)
          subscriptions.phasetransition(target)
          assert(canceled and inst._klbq_rifle_lock==nil)
          now=1.6;registeredactions.KLBQ_SHOOT_LOCK.fn({doer=inst,target=target})
          assert(inst._klbq_rifle_lock and spent==2)
          local second={components=target.components,HasTag=target.HasTag,tags={},IsValid=target.IsValid,
            IsInLimbo=target.IsInLimbo,entity=target.entity}
          registeredactions.KLBQ_SHOOT.fn({doer=inst,target=second})
          assert(inst._klbq_rifle_lock==nil and spent==2)
        ''')

    def test_temporary_unselectable_target_pauses_and_resumes_without_unlocking(self):
        self.lua.execute('''
          inst.components.health:SetVal(10000)
          inst.DoPeriodicTask=function(s,period,fn) tick=fn;return {Cancel=function() canceled=true end} end
          assert(registeredactions.KLBQ_SHOOT_LOCK.fn({doer=inst,target=target}))
          local lock=inst._klbq_rifle_lock
          target.tags.NOCLICK=true;now=2;tick()
          assert(inst._klbq_rifle_lock==lock and not canceled and spent==1,'NOCLICK cleared lock')
          target.tags.NOCLICK=nil;target.entity.IsVisible=function()return false end;tick()
          assert(inst._klbq_rifle_lock==lock and spent==1,'temporary invisibility cleared lock')
          target.entity.IsVisible=function()return true end;tick()
          assert(inst._klbq_rifle_lock==lock and spent==2,'fire did not resume')
        ''')

    def test_rejected_lock_on_player_does_not_clear_existing_target(self):
        self.lua.execute('''
          inst.components.health:SetVal(10000)
          inst.DoPeriodicTask=function()return {Cancel=function() canceled=true end} end
          local aim=registeredactions.KLBQ_SHOOT_LOCK.fn
          assert(aim({doer=inst,target=target}))
          local lock=inst._klbq_rifle_lock
          local other={components=target.components,HasTag=target.HasTag,tags={player=true},
            IsValid=target.IsValid,IsInLimbo=target.IsInLimbo,entity=target.entity}
          assert(not aim({doer=inst,target=other}))
          assert(inst._klbq_rifle_lock==lock and not canceled,'rejected retarget cleared lock')
        ''')

    def test_fate_shot_uses_configured_max_health_fraction(self):
        for fraction in (.03, .05, .1, .2):
            with self.subTest(fraction=fraction):
                self.setUp()
                self.lua.execute('require("klbq_kanami/rules").ConfigureFate(...)', fraction)
                self.lua.execute("ammo.prefab='klbq_ammo_fate';math.random=function()return .01 end;target.components.health.maxhealth=20000;target.components.health.currenthealth=20000")
                self.assertTrue(self.lua.eval('shoot()'))
                self.assertEqual(self.lua.eval('target.components.health.currenthealth'),20000*(1-fraction))
                self.assertEqual(self.lua.eval('count'),19)

    def test_generic_heart_measures_target_loss_then_uses_native_shooter_armor(self):
        self.lua.execute('enemyarmor=equiparmor(target,.8);selfarmor=equiparmor(inst,.8);target.components.health.absorb=.5')
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertAlmostEqual(self.lua.eval('target.components.health.currenthealth'),995)
        self.assertAlmostEqual(self.lua.eval('inst.components.health.currenthealth'),149)
        self.assertAlmostEqual(self.lua.eval('enemyarmor.condition'),960)
        self.assertAlmostEqual(self.lua.eval('selfarmor.condition'),996)
        self.assertEqual(self.lua.eval('spent'),1)

    def test_fate_backlash_uses_uncapped_target_loss_and_shooter_armor(self):
        self.lua.execute("ammo.prefab='klbq_ammo_fate';math.random=function()return .5 end;selfarmor=equiparmor(inst,.8);target.components.health.maxdamagetakenperhit=-40;target.components.health.absorb=.99")
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),700)
        self.assertAlmostEqual(self.lua.eval('inst.components.health.currenthealth'),90)
        self.assertAlmostEqual(self.lua.eval('selfarmor.condition'),760)

    def test_target_cap_bypass_does_not_disable_generic_shooters_backlash_cap(self):
        self.lua.execute("ammo.prefab='klbq_ammo_fate';math.random=function()return .5 end;selfarmor=equiparmor(inst,.8);target.components.health.maxdamagetakenperhit=-1;inst.components.health.maxdamagetakenperhit=-8;inst.components.health.absorb=.5")
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),700)
        self.assertEqual(self.lua.eval('inst.components.health.currenthealth'),142)
        self.assertAlmostEqual(self.lua.eval('selfarmor.condition'),760)
        self.assertEqual(self.lua.eval('inst.components.health.maxdamagetakenperhit'),-8)
        self.assertIsNone(self.lua.eval('inst.components.health._ignore_maxdamagetakenperhit'))

    def test_actual_rifle_first_two_ammo_bypass_private_time_gates(self):
        self.lua.execute('''
          target.components.combat.GetAttacked=function()return false end
          target.components.combat.GetAttacked_Internal=function()return false end
          target.components.health.DoDelta=function()return 0 end
          target.components.health.deltamodifierfn=function()return 0 end
          target.components.health.maxdamagetakenperhit=-1
        ''')
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),950)
        self.lua.execute("ammo.prefab='klbq_ammo_fate';math.random=function()return .5 end;now=1.5")
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),650)
        self.assertEqual(self.lua.eval('spent'),2)

    def test_redirected_receiver_loss_drives_generic_backlash_and_damage_number(self):
        self.lua.execute('''
          receiver={components={},events={},tags={},HasTag=target.HasTag,IsValid=target.IsValid,
            IsInLimbo=target.IsInLimbo,PushEvent=target.PushEvent}
          receiver.components.health=makehealth(receiver,1000)
          receiver.components.combat=makecombat(receiver)
          receiver.components.health.maxdamagetakenperhit=-1
          receiver.components.health.DoDelta=function()return 0 end
          receiver.components.combat.GetAttacked_Internal=function()return false end
          target.components.health.invincible=true
          target.components.combat.redirectdamagefn=function()return receiver end
          selfarmor=equiparmor(inst,.8)
          inst.events.klbq_shot=function(s,data)shotdamage=data.damage end
          inst._klbq_hitseq={set=function(s,v)s.v=v end,value=function(s)return s.v or 0 end}
          inst._klbq_hitdamage={set=function(s,v)hitnumber=v end}
          inst._klbq_hittarget={set=function()end}
        ''')
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),1000)
        self.assertEqual(self.lua.eval('receiver.components.health.currenthealth'),950)
        self.assertAlmostEqual(self.lua.eval('inst.components.health.currenthealth'),140)
        self.assertAlmostEqual(self.lua.eval('hitnumber'),50)
        self.assertAlmostEqual(self.lua.eval('shotdamage'),50)

    def test_backlash_does_not_reapply_shooters_outgoing_bonus(self):
        self.lua.execute("ammo.prefab='klbq_ammo_fate';math.random=function()return .5 end;target.components.health.currenthealth=20;inst.components.combat.bonusdamagefn=function()return 900 end")
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('inst.components.health.currenthealth'),130)

    def test_all_player_hook_blocks_empty_rifle_melee_and_preserves_other_weapons(self):
        self.lua.execute('''
          ACTIONS={ATTACK={id='ATTACK'}}
          inst.replica={inventory=inst.components.inventory}
          inst.GetBufferedAction=function()return {action=ACTIONS.ATTACK}end
          inst.ClearBufferedAction=function()cleared=(cleared or 0)+1 end
          inst.PerformBufferedAction=function()buffered=(buffered or 0)+1;return 'buffered',7 end
          inst.components.combat.DoAttack=function()melee=(melee or 0)+1;return 'melee',8 end
          inst.components.combat.CanAttack=function()return true,'native-reason' end
          count=0;playerpostinit(inst);wrapped=inst.components.combat.DoAttack;playerpostinit(inst)
        ''')
        self.assertFalse(self.lua.eval('inst.components.combat:CanAttack(target)'))
        self.lua.execute('inst.components.combat:DoAttack(target)')
        self.assertIsNone(self.lua.eval('melee'))
        self.assertFalse(self.lua.eval('inst:PerformBufferedAction()'))
        self.assertEqual(self.lua.eval('cleared'),1)
        self.assertIsNone(self.lua.eval('buffered'))
        self.assertTrue(self.lua.eval('wrapped==inst.components.combat.DoAttack'))
        self.lua.execute("gun=nil;a,b=inst.components.combat:DoAttack(target);c,d=inst:PerformBufferedAction();allowed,reason=inst.components.combat:CanAttack(target)")
        self.assertTrue(self.lua.eval('inst.components.combat:CanAttack(target)'))
        self.assertTrue(self.lua.eval('allowed'))
        self.assertEqual(self.lua.eval('reason'),'native-reason')
        self.assertEqual(self.lua.eval('a'),'melee');self.assertEqual(self.lua.eval('b'),8)
        self.assertEqual(self.lua.eval('c'),'buffered');self.assertEqual(self.lua.eval('d'),7)

    def test_overkill_reflects_only_remaining_life_not_requested_damage(self):
        self.lua.execute("ammo.prefab='klbq_ammo_fate';math.random=function()return .5 end;target.components.health.currenthealth=10")
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),0)
        self.assertEqual(self.lua.eval('inst.components.health.currenthealth'),140)

    def test_invincible_target_costs_ammo_but_has_no_backlash(self):
        self.lua.execute('target.components.health.invincible=true')
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),1000)
        self.assertEqual(self.lua.eval('inst.components.health.currenthealth'),150)
        self.assertEqual(self.lua.eval('spent'),1)

    def test_generic_player_cooldown_survives_gun_swap_and_has_no_range_cap(self):
        self.assertTrue(self.lua.eval('shoot()'))
        self.lua.execute('gun=newgun();now=1.499')
        self.assertFalse(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('spent'),1)
        self.lua.execute('now=1.5')
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('spent'),2)

    def test_invisible_ghost_and_empty_cannot_shoot_or_spend(self):
        self.lua.execute('target.entity.IsVisible=function()return false end')
        self.assertFalse(self.lua.eval('shoot()'))
        self.lua.execute("target.entity.IsVisible=function()return true end;inst:AddTag('playerghost')")
        self.assertFalse(self.lua.eval('shoot()'))
        self.lua.execute("inst:RemoveTag('playerghost');count=0")
        self.assertFalse(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('spent'),0)

    def test_protected_kanami_cannot_fire_even_if_rifle_remains_equipped(self):
        self.lua.execute('inst.components.klbq_kanami=component;component.state.deadlines.protect=30;component.state.deadlines.passive=999;inst._klbq_string={set=function()end,value=function()return false end}')
        self.assertFalse(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('spent'),0)
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),1000)
        self.lua.execute('now=30')
        self.assertTrue(self.lua.eval('shoot()'))

    def test_client_cannot_consume_ammo_or_apply_damage(self):
        self.lua.execute('TheWorld.ismastersim=false')
        self.assertFalse(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('spent'),0)
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),1000)

    def test_doom_native_death_state_drops_items_without_removing_shooter(self):
        # Execute the actual native death state and native inventory drop loop.
        with zipfile.ZipFile(GAME) as archive:
            source=archive.read('scripts/stategraphs/SGwilson.lua').decode('utf-8-sig')
        start=source.rfind('    State{',0,source.index('        name = "death",'))
        end=source.index('\n    State{',start+10)
        state=source[start:end].rstrip().removesuffix(',')
        self.lua.execute('''
          State=function(v)return v end;TimeEvent=function()return {}end;FrameEvent=TimeEvent
          EventHandler=function()return {}end;FRAMES=1/30
          ClearStatusAilments=function()end;ForceStopHeavyLifting=function()end
        ''')
        self.lua.execute(vanilla('stategraphs/SGwilson.lua','local function DropAllItemsForDeath(')+'\n_G.DropAllItemsForDeath=DropAllItemsForDeath')
        self.lua.globals().deathstate=self.lua.execute('return '+state)
        self.lua.execute('''
          ammo.prefab='klbq_ammo_doom';target.tags.noattack=true
          inst.components.combat.CanTarget=function()return false end
          selfarmor=equiparmor(inst,.99);inst.components.health.invincible=true
          inst.components.inventory.equipslots.hands=gun
          kept={components={inventoryitem={keepondeath=true}}};dropped={components={inventoryitem={}}}
          inst.components.inventory.itemslots={dropped,kept};drops={}
          inst.components.inventory.DropItem=function(s,item) drops[item]=true end
          inst.ClearBufferedAction=function()end
          inst.components.locomotor.Stop=function()end;inst.components.locomotor.Clear=function()end
          inst.components.rider={IsRiding=function()return false end}
          inst.components.burnable={Extinguish=function()end}
          inst.AnimState.PlayAnimation=function(s,n)deathanimation=n end
          inst.SoundEmitter={PlaySound=function()end}
          inst.sg={statemem={},mem={},HasStateTag=function()return false end,ClearBufferedEvents=function()end}
          inst.Remove=function()error('shooter must not be removed')end
          inst.events.death=function(s,data)s.deathcause=data.cause;shooter_deaths=(shooter_deaths or 0)+1;deathstate.onenter(s,data)end
        ''')
        self.assertTrue(self.lua.eval('shoot()'))
        self.assertEqual(self.lua.eval('target.components.health.currenthealth'),0)
        self.assertEqual(self.lua.eval('inst.components.health.currenthealth'),0)
        self.assertEqual(self.lua.eval('shooter_deaths'),1)
        self.assertEqual(self.lua.eval('deathanimation'),'death')
        self.assertTrue(self.lua.eval('drops[gun] and drops[dropped]'))
        self.assertFalse(bool(self.lua.eval('drops[kept]')))
        self.assertEqual(self.lua.eval('worlddeath'),2)


if __name__=='__main__':unittest.main(verbosity=2)
