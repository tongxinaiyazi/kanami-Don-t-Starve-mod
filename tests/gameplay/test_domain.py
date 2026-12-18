import sys,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/python-deps'))
from lupa.lua51 import LuaRuntime
class Domain(unittest.TestCase):
 def setUp(self):
  self.lua=LuaRuntime(unpack_returned_tuples=True)
  self.lua.globals().package.loaded['klbq_kanami/rules']=self.lua.execute((ROOT/'mods/klbq_kanami/scripts/klbq_kanami/rules.lua').read_text(encoding='utf8'))
  self.lua.globals().package.loaded['klbq_kanami/cleanse']=self.lua.execute((ROOT/'mods/klbq_kanami/scripts/klbq_kanami/cleanse.lua').read_text(encoding='utf8'))
  self.lua.execute("package.preload['klbq_kanami/bag'] = function() return {GetPulseBag=function(inv) return inv and inv.pulsebag end} end")
  for name in ('recruit','hermit','agriculture'):
   self.lua.globals().package.loaded['klbq_kanami/'+name]=self.lua.execute((ROOT/'mods/klbq_kanami/scripts/klbq_kanami'/f'{name}.lua').read_text(encoding='utf8'))
  self.m=self.lua.execute((ROOT/'mods/klbq_kanami/scripts/klbq_kanami/domain.lua').read_text(encoding='utf8'))
  self.lua.execute('''
   TheNet={GetPVPEnabled=function() return true end}
   function Owner() return {components={combat={IsAlly=function() return false end}},IsValid=function() return true end,Transform={GetWorldPosition=function() return 0,0,0 end}} end
   function Target(player)
    local s={components={health={IsDead=function() return false end}},IsValid=function() return true end,HasTag=function(_,tag) return player and tag=='player' end}
    s.components.combat={externaldamagemultipliers={m=1,RemoveModifier=function(s) s.m=1 end,SetModifier=function(s,owner,m) s.m=m end}}
    s.components.locomotor={m=1,GetSpeedMultiplier=function(s) return s.m*1.3 end,RemoveExternalSpeedMultiplier=function(s) s.m=1 end,SetExternalSpeedMultiplier=function(s,owner,key,m) s.m=m end}
    return s
   end
   a=Owner();b=Owner();target=Target(false);TheSim={FindEntities=function() return {target} end}
  ''')
 def test_two_domains_do_not_stack_and_last_exit_restores(self):
  a,b,t=self.lua.eval('a,b,target')
  aa=self.m.Scan(a,None);bb=self.m.Scan(b,None)
  self.assertEqual(t.components.combat.externaldamagemultipliers.m,.5)
  self.assertEqual(t.components.locomotor.m,.5)
  self.m.Remove(a,aa);self.assertEqual(t.components.locomotor.m,.5)
  self.m.Remove(b,bb);self.assertEqual(t.components.locomotor.m,1)
 def test_upgraded_domain_pulses_as_one_native_physical_batch(self):
  self.lua.globals().domain=self.m
  self.lua.execute('''
   TheWorld={ismastersim=true}
   local owner=a
   local bag={};owner.components.inventory={}
   local comp={inst=owner,active=true,alive=true,groups=0}
   function comp:IsX() return self.active end
   function comp:Alive() return self.alive end
   function comp:IsZ() return true end
   function comp:WithEchoWindow(fn,snapshot)
    assert(snapshot.power==2 and snapshot.zmult==1.5)
    self.groups=self.groups+1
    fn()
   end
   local task
   function owner:DoPeriodicTask(interval,run)
    assert(interval==.3)
    task={run=run,Cancel=function(t) t.cancelled=true end}
    return task
   end
   function owner.components.combat:CanTarget(e) return not e.blocked end
   function owner.components.combat:IsValidTarget(e) return not e.invalid_target end
   local function Mob(tag)
    local e=Target(false);e.hits=0
    function e:HasTag(k) return k==tag or k==self.extra_tag end
    function e:HasAnyTag(...)
     for _,k in ipairs({...}) do if self:HasTag(k) then return true end end
    end
    function e.components.combat:GetAttacked(attacker,n,weapon,stimuli)
     assert(attacker==owner and n==2 and weapon==nil and stimuli=='klbq_domain_pulse')
     e.hits=e.hits+1
    end
    return e
   end
   local first,second,ally,player,structure,blocked=Mob(),Mob(),Mob('companion'),Mob('player'),Mob('structure'),Mob()
   blocked.blocked=true
   local shadow,nightmare,hand,disappearing,invulnerable=Mob('shadowcreature'),Mob('nightmarecreature'),Mob('shadowcreature'),Mob('shadowcreature'),Mob('shadowcreature')
   for _,e in ipairs({shadow,nightmare,hand,disappearing,invulnerable}) do e.blocked=true end
   disappearing.extra_tag='noattack';invulnerable.extra_tag='notarget'
   TheSim.FindEntities=function(_,x,y,z,r,must)
    assert(r==12 and must[1]=='_combat' and must[2]=='_health')
    return {first,second,ally,player,structure,blocked,shadow,nightmare,hand,disappearing,invulnerable}
   end
   domain.UpdatePulse(comp);assert(task==nil)
   owner.components.inventory.pulsebag=bag
   domain.UpdatePulse(comp);local original=task
   domain.UpdatePulse(comp);assert(task==original and first.hits==0)
   comp.domain_damage_disabled=true
   domain.UpdatePulse(comp);assert(original.cancelled and comp.active and comp.domainpulsetask==nil)
   domain.UpdatePulse(comp);assert(task==original)
   comp.domain_damage_disabled=false
   domain.UpdatePulse(comp);assert(task~=original and first.hits==0)
   task.run()
   assert(comp.groups==1 and first.hits==1 and second.hits==1)
   assert(ally.hits+player.hits+structure.hits+blocked.hits==0)
   assert(shadow.hits==1 and nightmare.hits==1 and hand.hits==1)
   assert(disappearing.hits+invulnerable.hits==0)
   owner.components.inventory.pulsebag=nil;task.run()
   assert(task.cancelled and comp.groups==1)
   owner.components.inventory.pulsebag=bag;domain.UpdatePulse(comp)
   comp.active=false;task.run();assert(task.cancelled and comp.groups==1)
   comp.active=true;domain.UpdatePulse(comp)
   comp.alive=false;task.run();assert(task.cancelled and comp.groups==1)
  ''')
 def test_hostile_players_never_receive_creature_debuff(self):
  self.lua.execute('target=Target(true)')
  self.m.Scan(self.lua.globals().a,None)
  self.assertEqual(self.lua.eval('target.components.locomotor.m'),1)
  self.assertEqual(self.lua.eval('target.components.combat.externaldamagemultipliers.m'),1)
 def test_healthless_hermit_is_in_query_and_reaches_interaction(self):
  self.lua.execute('''
   target={prefab='hermitcrab',components={},IsValid=function() return true end}
   require('klbq_kanami/hermit').Apply=function(owner,npc) called=npc end
   TheSim.FindEntities=function(s,x,y,z,r,must,cant,oneof)
    for _,tag in ipairs(oneof) do if tag=='hermitcrab' then hermit_query=true end end
    return {target}
   end
  ''')
  self.m.Scan(self.lua.globals().a,None)
  self.assertTrue(self.lua.eval('called==target'))
  self.assertTrue(self.lua.eval('hermit_query'))
 def test_happy_friendly_fire_does_not_block_elysia_cleanse_in_coop(self):
  happy=Path('E:/steam/steamapps/workshop/content/322330/2886753796/role/pvp.lua')
  self.lua.globals().domain=self.m
  self.lua.execute('''
   TUNING={}; world_pvp=false
   TheNet=setmetatable({},{__index={GetPVPEnabled=function()return world_pvp end}})
   local function noop()end
   AddComponentPostInit=noop
   package.loaded["components/combat_replica"]={IsValidTarget=noop,CanTarget=noop,CanBeAttacked=noop}
  ''')
  self.lua.execute(happy.read_text(encoding='utf-8-sig'))
  self.lua.execute('''
   target=Target(true);target.prefab="aili"
   function a.components.combat:IsAlly() return not TheNet:GetPVPEnabled() end
   local timer={aili_invincible=3,aili_weak=7993}
   function timer:TimerExists(k)return self[k]~=nil end
   function timer:StopTimer(k)self[k]=nil end
   target.components.timer=timer
   target._ailiweaktime={left=7993,set=function(s,v)s.left=v end}
   local effects={debuffs={aili_weak_buff={inst={prefab="aili_weak_buff"}}}}
   function effects:RemoveDebuff(k)self.debuffs[k]=nil end
   target.components.debuffable=effects
   assert(TheNet:GetPVPEnabled())
   local tracked=domain.Scan(a)
   assert(tracked[target] and not effects.debuffs.aili_weak_buff,"co-op ally skipped")
   assert(not timer.aili_weak and target._ailiweaktime.left==0 and timer.aili_invincible==3)
   assert(TheNet:GetPVPEnabled() and TUNING.oldPVP2hm==nil)
   timer.aili_weak=480
   effects.debuffs.aili_weak_buff={inst={prefab="aili_weak_buff"}}
   domain.Scan(a,tracked)
   assert(not timer.aili_weak and not effects.debuffs.aili_weak_buff)
   world_pvp=true; timer.aili_weak=480
   target=Target(true);target.components.timer=timer
   assert(not domain.Scan(a)[target] and timer.aili_weak==480)
  ''')
 def test_allied_players_get_addition_on_existing_speed(self):
  self.lua.execute('target=Target(true);TheNet.GetPVPEnabled=function() return false end')
  self.m.Scan(self.lua.globals().a,None)
  self.assertAlmostEqual(self.lua.eval('target.components.locomotor:GetSpeedMultiplier()'),1.5)
 def sanity_target(self):
  self.lua.execute('''target=Target(true);TheNet.GetPVPEnabled=function() return false end
   target.components.sanity={sources={other=true},SetNegativeAuraImmunity=function(s,v,source) assert(source~=nil);s.sources[source]=v or nil end}
   target.components.burnable={burning=true,IsBurning=function(s) return s.burning end,IsSmoldering=function() return false end,Extinguish=function(s) s.burning=false end}
  ''')
 def test_aura_immunity_stays_until_last_domain_and_preserves_other_source(self):
  self.sanity_target();a,b=self.lua.eval('a,b')
  aa=self.m.Scan(a,None);bb=self.m.Scan(b,None)
  self.assertEqual(self.lua.eval('function() local n=0;for k in pairs(target.components.sanity.sources) do n=n+1 end;return n end')(),2)
  self.m.Remove(a,aa)
  self.assertEqual(self.lua.eval('function() local n=0;for k in pairs(target.components.sanity.sources) do n=n+1 end;return n end')(),2)
  self.m.Remove(b,bb)
  self.assertEqual(self.lua.eval('function() local n=0;for k in pairs(target.components.sanity.sources) do n=n+1 end;return n end')(),1)
  self.assertTrue(self.lua.eval('target.components.sanity.sources.other'))
 def test_continual_cleanse_and_exit_stops_cleansing(self):
  self.sanity_target();a=self.lua.globals().a
  tracked=self.m.Scan(a,None)
  self.assertFalse(self.lua.eval('target.components.burnable.burning'))
  self.lua.execute('target.components.burnable.burning=true')
  tracked=self.m.Scan(a,tracked)
  self.assertFalse(self.lua.eval('target.components.burnable.burning'))
  self.lua.execute('TheSim.FindEntities=function() return {} end;target.components.burnable.burning=true')
  self.m.Scan(a,tracked)
  self.assertTrue(self.lua.eval('target.components.burnable.burning'))
  self.assertTrue(self.lua.eval('target.components.sanity.sources.other'))
  self.assertEqual(self.lua.eval('function() local n=0;for k in pairs(target.components.sanity.sources) do n=n+1 end;return n end')(),1)
 def test_enemy_is_never_cleansed(self):
  self.lua.execute('target.components.burnable={burning=true,IsBurning=function(s) return s.burning end,IsSmoldering=function() return false end,Extinguish=function(s) s.burning=false end}')
  self.m.Scan(self.lua.globals().a,None)
  self.assertTrue(self.lua.eval('target.components.burnable.burning'))
 def test_friendly_follower_is_cleansed_without_player_speed_bonus(self):
  self.lua.execute('''target.components.follower={GetLeader=function() return a end}
   target.components.burnable={burning=true,IsBurning=function(s) return s.burning end,IsSmoldering=function() return false end,Extinguish=function(s) s.burning=false end}''')
  self.m.Scan(self.lua.globals().a,None)
  self.assertFalse(self.lua.eval('target.components.burnable.burning'))
  self.assertEqual(self.lua.eval('target.components.locomotor.m'),1)
 def test_hostile_players_follower_is_not_cleansed_in_pvp(self):
  self.lua.execute('''leader=Target(true);target.components.follower={GetLeader=function() return leader end}
   target.components.burnable={burning=true,IsBurning=function(s) return s.burning end,IsSmoldering=function() return false end,Extinguish=function(s) s.burning=false end}''')
  self.m.Scan(self.lua.globals().a,None)
  self.assertTrue(self.lua.eval('target.components.burnable.burning'))
  self.assertEqual(self.lua.eval('target.components.locomotor.m'),.5)
 def test_sanity_component_replacement_releases_only_our_old_source(self):
  self.sanity_target();a=self.lua.globals().a
  tracked=self.m.Scan(a,None)
  self.lua.execute('old=target.components.sanity;target.components.sanity={sources={},SetNegativeAuraImmunity=old.SetNegativeAuraImmunity}')
  self.m.Scan(a,tracked)
  self.assertEqual(self.lua.eval('function() local n=0;for k in pairs(old.sources) do n=n+1 end;return n end')(),1)
  self.assertEqual(self.lua.eval('function() local n=0;for k in pairs(target.components.sanity.sources) do n=n+1 end;return n end')(),1)
 def test_invalid_owner_membership_is_pruned_without_losing_remaining_domain(self):
  self.sanity_target();a,b=self.lua.eval('a,b')
  self.m.Scan(a,None);bb=self.m.Scan(b,None)
  self.lua.execute('a.IsValid=function() return false end')
  self.m.Scan(b,bb)
  self.assertTrue(self.lua.eval('target._klbq_domains[a]==nil'))
  self.m.Remove(b,bb)
  self.assertEqual(self.lua.eval('function() local n=0;for k in pairs(target.components.sanity.sources) do n=n+1 end;return n end')(),1)
 def test_native_sanity_filters_negative_aura_preserves_positive_night_and_other_sources(self):
  with zipfile.ZipFile("E:/steam/steamapps/common/Don't Starve Together/data/databundles/scripts.zip") as source:
   self.lua.execute(source.read('scripts/class.lua').decode())
   self.lua.execute("package.preload.easing=function() return {} end;EntityScript={is_instance=function() return false end};SANITY_MODE_INSANITY=1;SANITY_MODE_LUNACY=2;TUNING={SANITY_NIGHT_DARK=-2,SANITY_LUNACY_NIGHT_DARK=-2,SANITY_HIGH_LIGHT=.8,SANITY_LOW_LIGHT=.2,SANITY_GHOST_PLAYER_DRAIN=-1,SANITY_AURA_SEACH_RANGE=20}")
   modifiers=self.lua.execute(source.read('scripts/util/sourcemodifierlist.lua').decode())
   self.lua.globals().package.loaded['util/sourcemodifierlist']=modifiers
   self.lua.globals().SourceModifierList=modifiers
   self.lua.globals().NativeSanity=self.lua.execute(source.read('scripts/components/sanity.lua').decode())
  self.lua.execute('''
   target=Target(true);TheNet.GetPVPEnabled=function() return false end
   TheNet.GetServerGameMode=function() return 'survival' end
   target.Transform={GetWorldPosition=function() return 0,0,0 end}
   target.LightWatcher={GetLightValue=function() return 0 end}
   CanEntitySeeInDark=function() return false end;GetGhostSanityDrain=function() return false end
   RATE_SCALE={};TheWorld={state={isday=false},HasTag=function() return false end}
   negative={components={sanityaura={GetAura=function() return -5 end}}}
   positive={components={sanityaura={GetAura=function() return 1 end}}}
   TheSim.FindEntities=function(_,x,y,z,radius) if radius==12 then return {target} else return {negative,positive} end end
   local function bools() return SourceModifierList(target,false,SourceModifierList.boolean) end
   local s=setmetatable({inst=target,neg_aura_immune_sources=bools(),sanity_aura_immune_sources=bools(),light_drain_immune_sources=bools(),player_ghost_immune_sources=bools(),
     dapperness_mult=0,mode=1,night_drain_mult=1,neg_aura_absorb=0,neg_aura_mult=1,rate_modifier=1,
     neg_aura_modifiers=SourceModifierList(target),externalmodifiers=SourceModifierList(target,0,SourceModifierList.additive),DoDelta=function(s,delta) s.lastdelta=delta end}, {__index=NativeSanity})
   s.externalmodifiers:SetModifier('ordinary_drain',-.5)
   target.components.sanity=s
   s:Recalc(1)
  ''')
  self.assertEqual(self.lua.eval('target.components.sanity.lastdelta'),-6.5)
  a=self.lua.globals().a;tracked=self.m.Scan(a,None)
  self.lua.execute('target.components.sanity:Recalc(1)')
  self.assertEqual(self.lua.eval('target.components.sanity.lastdelta'),-1)
  self.lua.execute("target.components.sanity:SetNegativeAuraImmunity(true,'another_mod')")
  self.m.Remove(a,tracked)
  self.lua.execute('target.components.sanity:Recalc(1)')
  self.assertEqual(self.lua.eval('target.components.sanity.lastdelta'),-1.5)
  self.lua.execute("target.components.sanity:SetNegativeAuraImmunity(false,'another_mod');target.components.sanity:Recalc(1)")
  self.assertEqual(self.lua.eval('target.components.sanity.lastdelta'),-6.5)
if __name__=='__main__':unittest.main(verbosity=2)
