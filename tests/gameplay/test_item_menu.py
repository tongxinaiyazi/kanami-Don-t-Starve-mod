"""Offline UI and server contract for Kanami's account-specific item menu."""
from pathlib import Path
from zipfile import ZipFile
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/python-deps"))
from lupa.lua51 import LuaRuntime


class ItemMenu(unittest.TestCase):
    def setUp(self):
        self.lua = lua = LuaRuntime(unpack_returned_tuples=True)
        with ZipFile("E:/steam/steamapps/common/Don't Starve Together/data/databundles/scripts.zip") as archive:
            lua.execute(archive.read("scripts/class.lua").decode())
            lua.execute("package.preload['screens/redux/scrapbookdata']=function()\n" +
                        archive.read("scripts/screens/redux/scrapbookdata.lua").decode() + "\nend")
        for module in ("klbq_kanami/search","klbq_kanami/search_data","klbq_kanami/item_menu","klbq_resources/catalog","widgets/klbq_item_menu","widgets/klbq_panel"):
            path = ROOT/"mods/klbq_kanami/scripts"/(module+".lua")
            lua.execute("package.preload[...]=function()\n"+path.read_text(encoding="utf8")+"\nend",module)
        lua.execute("""
          GLOBAL=_G; env=_G; now=0; KEY_U=117
          function GetModConfigData() return enabled end
          function GetTime() return now end
          function IsPaused() return false end
          TheWorld={ismastersim=true}; TheNet={IsDedicated=function() return dedicated end}
          function AddModRPCHandler(ns,k,fn) give=fn end
          function AddClientModRPCHandler(ns,k,fn) result=fn end
          function GetModRPC() return 1 end
          function GetClientModRPC() return 2 end
          function SendModRPCToClient(_,uid,id,n) assert(uid=='KU_Mj6gSdrk');result(id,n);count=n end
          function SendModRPCToServer(_,id,n) give(p,id,n) end
          TheInput={AddKeyDownHandler=function(_,key,fn) assert(key==117);down=fn end,
                    AddKeyUpHandler=function(_,key,fn) up=fn end}
          p={userid='KU_Mj6gSdrk',prefab='klbq_kanami',HUD={IsChatInputScreenOpen=function() return chat end},
             IsValid=function()return true end, HasTag=function()return ghost end,
             GetPosition=function()return {Get=function()return 0,1,2 end} end,
             DoTaskInTime=function(_,_,fn)fn()end,
             components={klbq_kanami={Alive=function()return not dead end},
                         inventory={GiveItem=function(_,i)given=i end}}}
          ThePlayer=p;active=p.HUD
          TheFrontEnd={GetActiveScreen=function()return active end,PushScreen=function(_,s)active=s end,
              PopScreen=function(_,s) s:OnDestroy();active=p.HUD end}
          STRINGS={NAMES={}}
          Prefabs={}
          for _,record in pairs(require('screens/redux/scrapbookdata')) do
            if record.prefab then Prefabs[record.prefab]={fn=function() end} end
          end
          local mod={Prefabs={}}
          ModManager={GetEnabledModNames=function()return {"test"} end,GetMod=function() return mod end}
          function register(id,name)
            Prefabs[id]={name=id,fn=function() end}
            mod.Prefabs[id]=Prefabs[id]
            STRINGS.NAMES[id:upper()]=name
          end
          function GetInventoryItemAtlas(tex) if tex:find("^klbq_") then return "items" end end
          register("klbq_finale","谢幕曲")
          for i=1,20 do register("klbq_resource_"..i,"材料") end
          spawned=0
          function SpawnPrefab(id)
            spawned=spawned+1
            local c={inventoryitem={}}
            if id=='goldnugget' then c.stackable={maxsize=20,SetStackSize=function(s,n)s.n=n end} end
            return {prefab=id,IsValid=function()return true end,components=c,Transform={SetPosition=function()end}}
          end
          M=require('klbq_kanami/item_menu')
        """)

    def test_unauthorized_u_is_silent_and_server_rejects_direct_requests(self):
        self.lua.execute("""
          M.Install(env)
          function SendModRPCToServer() error('unauthorized request') end
          function TheFrontEnd:PushScreen() error('unauthorized menu') end
          local function denied(uid, character)
            p.userid, p.prefab = uid, character
            down(); down(); up(); down(); up()
            assert(active == p.HUD and not package.loaded['widgets/klbq_item_menu'])
            now = now + 1
            give(p, 'goldnugget', 1, 'KU_Mj6gSdrk')
            assert(spawned == 0 and not given and not count)
          end
          for _, uid in ipairs({'KU_other', 'KU_mj6gSdrk', 'KU_Mj6gSdrk ', 'KU_Mj6gSdrk1', ''}) do
            denied(uid, 'klbq_kanami')
          end
          denied(nil, 'klbq_kanami')
          denied('KU_Mj6gSdrk', 'wilson')
        """)

    def test_server_rechecks_sender_and_quantity(self):
        self.lua.execute("""
          dedicated=true; M.Install(env); assert(not down)
          function try() now=now+1;give(p,'goldnugget',1) end
          p.userid='KU_other';try();p.userid='KU_Mj6gSdrk'
          p.prefab='wilson';try();p.prefab='klbq_kanami'
          ghost=true;try();ghost=false;dead=true;try();dead=false
          give(p,'goldnugget',999);give(p,'goldnugget',-1);give(p,{},1);give(p,'deerclops',1)
          assert(spawned==0)
          now=now+1;give(p,'goldnugget',0);assert(count==20 and given.components.stackable.n==20)
          give(p,'goldnugget',10);assert(spawned==1)
          now=now+1;give(p,'goldnugget',10);assert(count==10)
          now=now+1;give(p,'klbq_finale',10);assert(given.prefab=='klbq_finale' and count==1)
          enabled=false;M.Install(env);try();assert(spawned==3)
        """)

    def test_auto_catalog_mod_drops_recipes_and_exclusions(self):
        self.lua.execute("""
          register("mystery_tonic","神秘药水")
          register("mystery_fx","光")
          register("mystery_house","房子")
          register("mystery_character","角色")
          register("mystery_placer","预览")
          register("mystery_skin","皮肤")
          MODCHARACTERLIST={"mystery_character"}
          PREFAB_SKINS={hat={"mystery_skin"}}
          Prefabs.recipe_item={fn=function()end}
          AllRecipes={test={product="recipe_item",image="other.tex",atlas="items.xml"},
                      house={product="mystery_house",placer="mystery_placer"}}
          M.Install(env)
          register("klbq_ember_core","弦海信标·余烬核心")
          register("klbq_resource_stringsea_beacon","弦海信标")
          local list=M.Catalog(_G)
          assert(list.klbq_ember_core and not list.klbq_resource_stringsea_beacon)
          assert(spawned==0 and list.mystery_tonic.group==9)
          assert(list.recipe_item.tex=="other.tex" and list.recipe_item.atlas=="items.xml")
          assert(not list.mystery_fx and not list.mystery_house and not list.mystery_character)
          assert(not list.mystery_placer and not list.mystery_skin)
          give(p,"mystery_tonic",1)
          assert(given.prefab=="mystery_tonic" and spawned==1)
          TheWorld={ismastersim=true}
          Prefabs.mystery_tonic=nil
          assert(not M.Catalog(_G).mystery_tonic)
        """)

    def test_focus_search_paging_and_click(self):
        self.lua.execute("""
          local noop=function()end
          local W=Class(function(self) self.value=''; self.prompt={SetClickable=noop} end)
          for name in string.gmatch('SetClickable SetScaleMode SetVAnchor SetHAnchor SetSize SetTint SetPosition SetText SetFont SetTextSize SetTextColour SetTextFocusColour SetTextDisabledColour SetTextSelectedColour SetImageNormalColour SetImageFocusColour SetImageDisabledColour SetImageSelectedColour ForceImageSize SetRegionSize SetHAlign SetTextLengthLimit EnableScrollEditWindow SetForceEdit SetIdleTextColour SetEditTextColour SetEditCursorColour SetTextPrompt SetFocusedImage SetTexture Select Unselect Enable Disable Show Hide OnDestroy','%S+') do W[name]=noop end
          function W:AddChild(o)return o end
          function W:SetOnClick(fn)self.click=fn end
          function W:SetEditing(b)self.editing=b end
          function W:SetString(s)self.value=s end
          W.SetTruncatedString=W.SetString
          function W:GetLineEditString()return self.value end
          for name in string.gmatch('screen widget text image textedit imagebutton','%S+') do
            package.loaded['widgets/'..name]=W
          end
          package.loaded['widgets/redux/templates']={BackgroundTint=W}
          function GetInventoryItemAtlas()return 'items' end
          STRINGS={NAMES={GOLDNUGGET='金块'}}
          M.Install(env)
          function press()down();up()end
          p.userid='other';press();assert(active==p.HUD);p.userid='KU_Mj6gSdrk'
          chat=true;press();assert(active==p.HUD);chat=false
          press();assert(#active.matches>1200 and active.cells[1].entry.group==2)
          active.next.click();assert(active.page==2)
          active.tabs[2].click();assert(active.page==1 and #active.matches>18)
          active.tabs[1].click();active.search:SetEditing(true)
          active.search:SetString('金块');active:OnUpdate();press()
          assert(#active.matches==2 and active.cells[1].entry.id=='goldnugget')
          assert(active.cells[2].entry.id=='lucky_goldnugget')
          active.amounts[2].click();active.cells[1].click();assert(count==10)
          active.search:SetString('GOLDNUGGET');active.search.OnTextEntered()
          assert(#active.matches==2 and active.cells[3].entry==nil)
          for _,s in ipairs({'绿宝石','lvbaoshi','lbs','greengem','green gem'}) do
            active.search:SetString(s);active.search.OnTextEntered()
            local found=false
            for _,item in ipairs(active.matches) do if item.id=='greengem' then found=true end end
            assert(found,s)
          end
          press();assert(active==p.HUD)
          press();ghost=true;active:OnUpdate();assert(active==p.HUD)
        """)
