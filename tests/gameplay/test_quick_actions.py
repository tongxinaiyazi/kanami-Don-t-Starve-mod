"""Use the installed Wilson handlers and buffered-action dispatch on both sides."""
from pathlib import Path
import re
import unittest
import zipfile

from test_review_regressions import GAME, ROOT, vanilla
from lupa.lua51 import LuaRuntime


class QuickActions(unittest.TestCase):
    def setUp(self):
        self.lua = lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""
          graphs={};ACTIONS={};EntityScript={};StateGraphInstance={}
          function State(s)return s end
          function EventHandler()end
          function GetValidRecipe()return {sg_state=override}end
          function FunctionOrValue(v)return v end
          function ActionHandler(a,fn)g.actionhandlers[a]={deststate=fn}end
          function AddStategraphState(name,s)graphs[name].states[s.name]=s end
          function AddStategraphPostInit(name,fn)fn(graphs[name])end
          GLOBAL=_G
          for _,key in ipairs({'BUILD','PICK','PICKUP','TAKEITEM','HARVEST','CHOP','MINE','DIG','HAMMER'}) do
            ACTIONS[key]={id=key}
          end
        """)
        for fn in ('PerformBufferedAction', 'PerformPreviewBufferedAction'):
            lua.execute(vanilla('entityscript.lua','function EntityScript:'+fn+'('))
        for fn in ('StartAction','PreviewAction'):
            lua.execute(vanilla('stategraph.lua','function StateGraphInstance:'+fn+'('))
        with zipfile.ZipFile(GAME) as z:
            for graph in ('wilson','wilson_client'):
                lua.execute('g={states={},actionhandlers={}};graphs[...]=g',graph)
                src=z.read('scripts/stategraphs/SG'+graph+'.lua').decode('utf8')
                for key in ('BUILD','PICK','PICKUP','TAKEITEM','HARVEST'):
                    start=src.index('ActionHandler(ACTIONS.'+key+',')
                    end=re.search(r'^\s*end\),',src[start:],re.M).end()
                    lua.execute(src[start:start+end-1])
                lua.execute("""
                  for _,key in ipairs({'CHOP','MINE','DIG','HAMMER'}) do
                    ActionHandler(ACTIONS[key],function()return 'native_work' end)
                  end
                """)
        mod=lua.execute((ROOT/'mods/klbq_kanami/scripts/klbq_kanami/states.lua').read_text(encoding='utf8'))
        mod.Install(lua.globals())
        lua.execute("""
          function run(client,kind)
            local g=graphs[client and 'wilson_client' or 'wilson']
            local sg=setmetatable({sg=g,statemem={}}, {__index=StateGraphInstance})
            local p=setmetatable({prefab=character or 'klbq_kanami',sg=sg,replica={},components={
              locomotor={Stop=function()end},
              playercontroller={RemoteBufferedAction=function()sent=sent+1 end}}},
              {__index=EntityScript})
            function p:IsValid()return true end
            function p:HasTag(tag)return trait==tag end
            p.replica.rider={IsRiding=function() return mounted end}
            function p:PushEvent()end
            function sg:GoToState(name)
              self.currentstate=g.states[name] or {name=name};self.statemem={}
              if self.currentstate.onenter then self.currentstate.onenter(p) end
            end
            local t={components={},IsValid=p.IsValid}
            t.components[search and 'searchable' or 'pickable']={}
            function t:HasTag(tag)return self.components[tag]~=nil or tag==special end
            function t:HasAnyTag()return false end
            local a={action=ACTIONS[kind],target=kind~='BUILD' and t or nil,options={}}
            function a:Do()
              done=done+1
              if death then sg:GoToState('death') end
              return not fail
            end
            function a:Fail()failed=failed+1 end
            done,sent,failed=0,0,0
            sg.inst=p;p.bufferedaction=a
            if client then sg:PreviewAction(a) else sg:StartAction(a) end
            if reference then
              local expected=reference[client and "wilson_client" or "wilson"][ACTIONS[kind]]
              if type(expected)=="function" then expected=expected(p,a) end
              assert(sg.currentstate.name==expected,kind.." expected "..tostring(expected))
            end
            return sg.currentstate.name
          end
        """)

    def test_native_short_actions(self):
        self.lua.execute("""
          for _,client in ipairs({true,false}) do
            for _,key in ipairs({'PICK','TAKEITEM','HARVEST','PICKUP','BUILD'}) do
              assert(run(client,key)=='doshortaction' and done==0 and sent==0,key)
            end
            override='special';assert(run(client,'BUILD')=='doshortaction');override=nil
            special='noquickpick';assert(run(client,'PICK')=='dolongaction')
            special='jostlepick';assert(run(client,'PICK')=='dojostleaction')
            special='heavy';mounted=true;assert(run(client,'PICKUP')=='dodismountaction')
            mounted=false;special=nil
          end
        """)

    def test_compare_installed_quick_work(self):
        path=Path(GAME).parents[4]/'workshop/content/322330/1200745268/modmain.lua'
        if not path.exists():
            self.skipTest("Quick Work not installed")
        source=path.read_text(encoding="utf-8-sig")
        source=source[:source.index('    ChangeAction(GLOBAL.ACTIONS.DECORATEVASE')]+'end'
        self.lua.execute("""
          reference={wilson={},wilson_client={},shadowmaxwell={}}
          function GetModConfigData() return true end
          function ActionHandler(id,fn) return {id=id,fn=fn} end
          function AddStategraphActionHandler(graph,handler)
            reference[graph][handler.id]=handler.fn
          end
        """+source)
        self.lua.execute("""
          for _,client in ipairs({true,false}) do
            for _,ride in ipairs({true,false}) do
              mounted=ride
              for _,tag in ipairs({'none','heavy','minigameitem','noquickpick','quickpick','farm_plant','jostlepick'}) do
                special=tag
                for _,ability in ipairs({'none','fastpicker','woodiequickpicker','farmplantfastpicker'}) do
                  trait=ability
                  for _,key in ipairs({'PICK','TAKEITEM','HARVEST','PICKUP','BUILD'}) do run(client,key) end
                end
              end
            end
          end
        """)

    def test_work_and_other_characters_are_unchanged(self):
        self.lua.execute("""
          for _,client in ipairs({true,false}) do
            for _,key in ipairs({'CHOP','MINE','DIG','HAMMER'}) do
              assert(run(client,key)=='native_work' and done==0 and sent==0)
            end
            character='wilson';assert(run(client,'BUILD')=='dolongaction')
            assert(run(client,'PICK')=='dolongaction')
            override='special';assert(run(client,'BUILD')=='special');override=nil
            character=nil
          end
        """)
