"""Reuse the add-on identity and award terminal halves during native boss loot."""
import hashlib,sys,unittest,zipfile
from pathlib import Path
from xml.etree import ElementTree
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/python-deps'))
sys.path.insert(0,str(ROOT/'tools'))
from lupa.lua51 import LuaRuntime
from inspect_dst_assets import read_anim, read_build
from resource_fixture import preload_resources
from test_review_regressions import vanilla

class TerminalIntegration(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        preload_resources(self.lua)
        self.lua.execute('''
          TheWorld={ismastersim=true}; LootDropper={}
          LootTables={charlie_boss={{'dreadstone',1}},shrouden={{'horrorfuel',1}},shrouden2={{'dreadstone',1}}}
          function makeenv(name)
            STRINGS=STRINGS or {NAMES={},CHARACTERS={GENERIC={DESCRIBE={}}}}
            local e={GLOBAL=_G,modname=name,PrefabFiles={'existing'},Assets={},icons={},hooks={}}
            e.Asset=function(kind,file)return {kind=kind,file=file}end
            e.RegisterInventoryItemAtlas=function(a,i)e.icons[#e.icons+1]=i end
            e.AddPrefabPostInit=function(n,f)e.hooks[n]=f end
            return e
          end
          env=makeenv('klbq_kanami')
          function boss()
            local b={components={},HasTag=function()return false end,PushEvent=function()end,
                sg={currentstate={}},spawned={},GetPosition=function()return 'bosspoint' end}
            b.components.lootdropper=setmetatable({inst=b,chanceloottable='charlie_boss'}, {__index=LootDropper})
            b.OnSave=function(self,data) data.looted=self.looted end
            b.OnLoad=function(self,data) self.looted=data.looted end
            return b
          end
          function LootDropper:SpawnLootPrefab(prefab, pt)
            table.insert(self.inst.spawned, {prefab,pt})
            return {}
          end
          function LootDropper:DropLoot(pt)
            for _,prefab in ipairs(self:GenerateLoot()) do self:SpawnLootPrefab(prefab,pt) end
            return 'native-result',nil,working
          end
          function drop(b,state,loot)
            b.sg.currentstate.name=state
            b.components.lootdropper.chanceloottable=loot
            return b.components.lootdropper:DropLoot(b:GetPosition())
          end
          function count(b,prefab)
            local n=0
            for _,spawn in ipairs(b.spawned) do
              assert(spawn[2]==b:GetPosition())
              if spawn[1]==prefab then n=n+1 end
            end
            return n
          end
        ''')
        for method in ('AddChanceLoot','GenerateLoot'):
            self.lua.execute(vanilla('components/lootdropper.lua','function LootDropper:'+method+'('))

    def test_embedded_resource_runtime_is_the_addon_original(self):
        for rel in ('scripts/klbq_resources/catalog.lua','scripts/klbq_resources/api.lua','scripts/klbq_resources/register.lua','scripts/prefabs/klbq_resources.lua','anim/klbq_resources_items.zip','images/klbq_resources_items.xml','images/klbq_resources_items.tex'):
            self.assertEqual(hashlib.sha256((ROOT/'mods/klbq_resources'/rel).read_bytes()).digest(),hashlib.sha256((ROOT/'mods/klbq_kanami'/rel).read_bytes()).digest(),rel)
        self.lua.execute('d=require("klbq_resources/api").GetDefinition("terminal_kanami")')
        self.assertEqual(self.lua.eval('d.prefab'),'klbq_resource_terminal_kanami')
        self.assertEqual(self.lua.eval('d.name'),'香奈美序列因子终端')

    def test_addon_and_main_share_registration_in_either_load_order(self):
        for first in ('klbq_kanami','klbq_resources'):
            self.setUp()
            self.lua.execute('''
              first=makeenv(...);second=makeenv('second')
              local register=require('klbq_resources/register')
              assert(register.Install(first));assert(not register.Install(second))
            ''',first)
            self.assertEqual(self.lua.eval('#first.PrefabFiles'),2)
            self.assertEqual(self.lua.eval('#second.PrefabFiles'),1)
            self.assertEqual(self.lua.eval('#first.icons'),20)

    def test_charlie_drops_only_its_native_loot(self):
        self.lua.execute('''
          require('klbq_kanami/resources').Install(env)
          b=boss();drop(b,'death2','charlie_boss')
          assert(count(b,'dreadstone')==1 and #b.spawned==1)
        ''')
        self.assertIsNone(self.lua.eval('env.hooks.charlie_boss'))
        self.assertIsNone(self.lua.eval('env.hooks.charlie_npc'))
        self.assertIsNone(self.lua.eval('env.hooks.charlie_hand'))

    def test_shrouden_uses_first_death_drop_and_never_duplicates_after_save(self):
        self.lua.execute('''
          require('klbq_kanami/resources').Install(env)
          b=boss();env.hooks.shrouden(b);env.hooks.shrouden(b)
          drop(b,'idle','shrouden');drop(b,'death_fr94','shrouden2')
          assert(count(b,'klbq_terminal_left')==0)
          working=7
          local first,middle,last=drop(b,'death','shrouden')
          assert(first=='native-result' and middle==nil and last==working)
          assert(count(b,'horrorfuel')==2 and count(b,'dreadstone')==1)
          assert(count(b,'klbq_terminal_left')==1 and count(b,'klbq_terminal_right')==0)
          drop(b,'death','shrouden');assert(count(b,'klbq_terminal_left')==1)
          b.looted=1; saved={};b:OnSave(saved)
          new=boss();env.hooks.shrouden(new);new:OnLoad(saved)
          drop(new,'death','shrouden');drop(new,'death_fr94','shrouden2')
          assert(count(new,'klbq_terminal_left')==0 and new.looted==1)
        ''')

    def test_final_lunar_boss_selfdestruct_drops_right_once_and_preserves_original(self):
        self.lua.execute('''
          require('klbq_kanami/resources').Install(env)
          hook=env.hooks.alterguardian_phase4_lunarrift
          b=boss();hook(b);drop(b,'finale_loop','charlie_boss')
          assert(count(b,'klbq_terminal_right')==0)
          drop(b,'selfdestruct','charlie_boss');drop(b,'selfdestruct','charlie_boss')
          assert(count(b,'dreadstone')==3 and count(b,'klbq_terminal_right')==1)
          saved={};b:OnSave(saved)
          new=boss();hook(new);new:OnLoad(saved);drop(new,'selfdestruct','charlie_boss')
          assert(count(new,'klbq_terminal_right')==0)
          TheWorld.ismastersim=false
          client=boss();hook(client);drop(client,'selfdestruct','charlie_boss')
          assert(count(client,'klbq_terminal_right')==0)
        ''')

    def test_fragment_icons_and_prefab_file_are_registered_by_main_mod(self):
        self.lua.execute('''
          require('klbq_kanami/resources').Install(env)
          assert(table.concat(env.PrefabFiles,','):find('klbq_terminal_halves',1,true))
          local icons=table.concat(env.icons,',')
          assert(icons:find('klbq_terminal_left.tex',1,true))
          assert(icons:find('klbq_terminal_right.tex',1,true))
        ''')

    def test_compiled_fragments_have_independent_animations_and_icons(self):
        mod=ROOT/'mods/klbq_kanami'
        bank='klbq_terminal_halves'
        with zipfile.ZipFile(mod/'anim'/f'{bank}.zip') as archive:
            build=read_build(archive.read('build.bin'))
            anim=read_anim(archive.read('anim.bin'))
        expected={f'{side}_half':f'klbq_terminal_{side}' for side in ('left','right')}
        self.assertEqual(build['name'],bank)
        self.assertEqual({symbol['name'] for symbol in build['symbols']},set(expected.values()))
        self.assertEqual({a['name']:a['frames'][0]['elements'][0]['symbol'] for a in anim if a['root']==bank},expected)
        atlas=ElementTree.parse(mod/'images'/f'{bank}.xml').getroot()
        self.assertEqual({e.get('name') for e in atlas.findall('.//Element')},{f'{name}.tex' for name in expected.values()})
        self.assertEqual((mod/'images'/atlas.find('Texture').get('filename')).read_bytes()[:4],b'KTEX')

if __name__=='__main__':unittest.main()
