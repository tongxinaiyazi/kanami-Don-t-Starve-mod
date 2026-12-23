"""Offline tests with installed DST Container, Trader and Class."""
import unittest
import test_bag

class Vault(unittest.TestCase):
    def setUp(self):
        base = test_bag.SingularityBag()
        base.setUp()
        self.lua = base.lua
        for name in ('components/klbq_vault','klbq_kanami/search','klbq_kanami/search_data',
                     'klbq_kanami/happy','klbq_kanami/vault'):
            source = test_bag.ROOT/'mods/klbq_kanami/scripts'/(name+'.lua')
            self.lua.execute('package.preload[...]=function() '+source.read_text(encoding='utf8')+' end',name)
        self.lua.execute("""
        STRINGS={NAMES={GREENGEM='绿宝石'}}
        local Vault=require('components/klbq_vault')
        function vault()
            local e=MakeEntity()
            e.prefab="klbq_vault"
            e.components.klbq_vault=Vault(e)
            return e.components.klbq_vault
        end
        function SpawnPrefab(id)
            assert(id=="klbq_vault_page")
            local e=MakeEntity()
            e:AddComponent("container")
            e.components.container:SetNumSlots(75)
            return e
        end
        function player()
            local p=MakeEntity()
            p:AddComponent("container")
            local c=p.components.container
            c:SetNumSlots(15)
            c.GetOverflowContainer=function() end
            p.components.inventory=c
            return p
        end
        function item(id)
            local e=MakeEntity()
            e.prefab=id
            e:AddComponent("inventoryitem")
            e.components.inventoryitem.OnRemoved=function(self) self.owner=nil end
            e.GetSaveRecord=function(self) return {id=self.prefab,skin=self.skin,uses=self.uses} end
            return e
        end
        function SpawnSaveRecord(data)
            local e=item(data.id)
            e.skin,e.uses=data.skin,data.uses
            return e
        end
        v=vault()
        p=player()
        q=player()
        function store(i)
            assert(p.components.inventory:GiveItem(i))
            return v:Mutate(p,"put",i.GUID,true,{})
        end
        function view(n,query) return {group=1,query=query or "",row=(n-1)*5} end
        """)

    def test_capacity_nesting_pack_reload(self):
        self.lua.execute("""
        for i=1,75 do assert(store(item("tool"..i))) end
        local extra=item("greengem")
        extra.skin,extra.uses="special",17
        assert(not store(extra))
        v:Upgrade()
        assert(v:Mutate(p,"put",extra.GUID,true,{}))
        local s=view(2)
        assert(v:View(s).items[76][1]==extra.GUID)
        local pack=vault()
        local closed=0
        for _,user in ipairs({p,q}) do
            v.viewers[user]={close=function() closed=closed+1 v.viewers[user]=nil end}
        end
        assert(v:MoveTo(pack) and #v.pages==0 and closed==2)
        assert(not v:Mutate(p,"take",extra.GUID,true,s.visible))
        local reloaded=vault()
        local saved=pack:OnSave()
        pack:Dispose()
        assert(not extra:IsValid() and #pack.pages==0)
        reloaded:OnLoad(saved)
        v=vault()
        assert(reloaded:MoveTo(v))
        assert(v.upgraded and v:View(view(1)).used==76)
        local gem=v.pages[2].components.container.slots[1]
        assert(gem.skin=="special" and gem.uses==17)
        local nested=item("klbq_vault_pack")
        nested.components.klbq_vault=pack
        assert(not store(nested))
        """)

    def test_concurrent_stale_withdrawal(self):
        self.lua.execute("""
        local i=item("greengem")
        assert(store(i))
        local s,t=view(1),view(1)
        v:View(s) v:View(t)
        assert(not vault():Mutate(q,"take",i.GUID,true,t.visible))
        assert(v:Mutate(p,"take",i.GUID,true,s.visible))
        assert(not v:Mutate(q,"take",i.GUID,true,t.visible))
        assert(p.components.inventory.slots[1]==i and not next(q.components.inventory.slots))
        """)

    def test_client_beacon_right_click_without_master_components(self):
        from test_review_regressions import vanilla
        self.lua.execute("PlayerActionPicker={} ACTIONS={}")
        for fn in ("GetRightClickActions","GetUseItemActions","SortActionList","DoGetMouseActions"):
            self.lua.execute(vanilla("components/playeractionpicker.lua","function PlayerActionPicker:"+fn+"("))
        self.lua.execute("""
        TheWorld.ismastersim=false
        GLOBAL=_G
        local noop=function() end
        AddAction=noop AddClientModRPCHandler=noop AddModRPCHandler=noop AddComponentAction=noop
        AddStategraphActionHandler=noop AddClassPostConstruct=noop ActionHandler=noop
        Action=function(t) return t end
        AddComponentPostInit=function(name,fn) if name=="playeractionpicker" then configure=fn end end
        local mod=require("klbq_kanami/vault")
        mod.Install(_G)
        local active
        local user=MakeEntity()
        local box=MakeEntity()
        box.prefab="klbq_vault"
        box.is_a=function() return true end
        user.replica.inventory={GetActiveItem=function() return active end,GetEquippedItem=noop}
        local picker=setmetatable({inst=user,containers={},GetSteeringActions=noop,GetCannonAimActions=noop,
            GetGolfAimActions=noop,GetLeftClickActions=function(self,pos,target)
                return self:GetUseItemActions(target,active,false)
            end},{__index=PlayerActionPicker})
        configure(picker)
        function BufferedAction(p,t,a,i) return {doer=p,target=t,action=a,invobject=i} end
        for _,id in ipairs({"klbq_resource_stringsea_beacon","klbq_ember_core","rocks"}) do
            active=MakeEntity()
            active.prefab=id
            active.replica.inventoryitem={IsLockedInSlot=noop,CanGoInContainer=function()return true end,
                IsGrandOwner=function()return false end,CanOnlyGoInPocket=noop,CanOnlyGoInPocketOrPocketContainers=noop}
            active.replica.container=nil
            active.CollectActions=function(self,kind,p,t,actions,right)
                if not skip then mod.CollectUseItem(self,p,t,actions,right) end
            end
            for _,disabled in ipairs({false,true}) do
                skip=disabled
                local l,r=picker:DoGetMouseActions({},box)
                if not disabled then assert(l and l.action.id=="KLBQ_VAULT_STORE") end
                if id~="klbq_ember_core" then assert(not r)
                else
                    assert(r and r.invobject==active and r.action.id=="KLBQ_VAULT_UPGRADE")
                    assert(not r.action.fn(r))
                    box:AddTag("klbq_vault_upgraded")
                    assert(#picker:GetRightClickActions({},box)==0)
                    box:RemoveTag("klbq_vault_upgraded")
                end
            end
        end
        """)

    def test_client_grid_and_rpc(self):
        from zipfile import ZipFile
        with ZipFile(test_bag.GAME/"data/databundles/scripts.zip") as z:
            self.lua.execute(z.read("scripts/json.lua").decode("utf8"))
        from test_review_regressions import vanilla
        self.lua.execute("ItemTile={} package.loaded['widgets/itemtile']=ItemTile")
        for method in ("SetPercent", "SetPerishPercent", "SetQuantity"):
            self.lua.execute(vanilla("widgets/itemtile.lua", "function ItemTile:"+method+"("))
        for name in ("widgets/klbq_vault","widgets/klbq_panel"):
            path=test_bag.ROOT/"mods/klbq_kanami/scripts"/(name+".lua")
            self.lua.execute("package.preload[...]=function() "+path.read_text(encoding="utf8")+" end",name)
        self.lua.execute("""
        local noop=function() end
        local W=Class(function(self) self.prompt={SetClickable=noop} end)
        for name in string.gmatch('SetScale StartUpdating MoveToBack SetBackgroundTint SetTooltip SetTextures ScaleToSize SetClickable SetScaleMode SetVAnchor SetHAnchor SetSize SetTint SetPosition SetText SetFont SetTextSize SetTextColour SetTextFocusColour SetTextDisabledColour SetTextSelectedColour SetImageNormalColour SetImageFocusColour SetImageDisabledColour SetImageSelectedColour ForceImageSize SetRegionSize SetHAlign SetTextLengthLimit EnableScrollEditWindow SetForceEdit SetIdleTextColour SetEditTextColour SetEditCursorColour SetTextPrompt SetFocusedImage SetTexture Select Unselect Enable Disable Show Hide OnDestroy SetTruncatedString','%S+') do W[name]=noop end
        Text=W math.clamp=function(n,a,b) return math.max(a,math.min(n,b)) end
        package.loaded["widgets/uianim"]=W
        JapaneseOnPS4=function() return false end
        function W:GetAnimState() return self end
        W.AnimateWhilePaused=noop W.ClearAllOverrideSymbols=noop W.OverrideSymbol=noop
        function W:SetBank(id) self.bank=id end
        function W:SetBuild(id) self.build=id end
        function W:SetPercent(_,n) self.frame=n end
        function W:Show() self.hidden=false end
        function W:Hide() self.hidden=true end
        function W:AddChild(o) return o end
        function W:SetOnClick(fn) self.click=fn end
        function W:SetEditing(b) self.editing=b end
        function W:SetString(s) self.value=s end
        function W:GetLineEditString() return self.value end
        for name in string.gmatch('screen widget text image textedit imagebutton','%S+') do
            package.loaded['widgets/'..name]=W
        end
        function W:Kill() if self==active then active=nil end end
        UICOLOURS={} resolvefilepath=noop
        package.loaded['widgets/redux/templates']={
            RectangleWindow=function() local w=W() w.actions={items={W(),W()}} return w end,
            StandardSingleLineTextEntry=function() local w=W() w.textbox=W() return w end,
            ScrollingGrid=function(_,opts)
                local g=W()
                g.items={} g.buttons={} g.current_scroll_pos=1
                g.up_button=W() g.down_button=W() g.scroll_bar_line=W()
                g.scrollbar_height=400 g.position_marker=W()
                for i=1,opts.num_columns*opts.num_visible_rows do g.buttons[i]=opts.item_ctor_fn() end
                function g:SetItemsData(data) self.items=data self:RefreshView() end
                function g:ResetScroll() self.current_scroll_pos=1 self:RefreshView() end
                function g:RefreshView()
                    for j,b in ipairs(self.buttons) do opts.apply_fn(nil,b,nil,j+(self.current_scroll_pos-1)*15) end
                end
                return g
            end}
        EntityScript={is_instance=function() return true end}
        function GetInventoryItemAtlas() return 'items' end
        ThePlayer=p
        p.userid="public"
        p.replica.inventory={GetItems=function()return {} end,GetOverflowContainer=noop}
        p.GetDistanceSqToPoint=function()return distance or 0 end
        v.inst.DoPeriodicTask=function(self,dt,fn) tick=fn return {Cancel=noop} end
        p.HUD={controls={containerroot={AddChild=function(_,s) active=s return s end}}}
        p.replica.inventory.GetActiveItem=function() return held end
        p.components.inventory.GetActiveItem=p.replica.inventory.GetActiveItem
        p.components.inventory.GiveActiveItem=function(_,item) held=item item.components.inventoryitem.owner=p end
        TheInput={IsControlPressed=function(_,key) return key==CONTROL_FORCE_TRADE and quick end}
        CONTROL_ACCEPT=1 CONTROL_FORCE_TRADE=2 CONTROL_FORCE_STACK=3
        function AddClassPostConstruct(name,fn)
            if name=="components/inventory_replica" then replicaHook=fn else hook=fn end
        end
        AddComponentPostInit=noop
        GLOBAL=_G
        function Action(t) return t end
        function AddAction(a) action=a end
        function AddModRPCHandler(ns,id,fn) request=fn end
        function AddComponentAction(_,_,fn) collect=fn end AddStategraphActionHandler=noop ActionHandler=noop
        AddClientModRPCHandler=noop GetModRPC=noop
        function SendModRPCToServer(_,...) request(p,...) end
        local now=0 function GetTime() now=now+1 return now end
        require('klbq_kanami/vault').Install(_G)
        local replica={inst=p,Has=function() return false,0 end}
        replicaHook(replica)
        local function remoteCount(id,all)
            local inv=p.components.inventory
            p.components.inventory=nil
            local ok,n=replica:Has(id,1,all)
            p.components.inventory=inv
            return n
        end
        local actions={}
        collect(v.inst,p,actions,true)
        assert(#actions==0)
        collect(v.inst,p,actions,false)
        assert(actions[1]==action and not action.rmb)
        assert(action.fn({doer=p,target=v.inst}))
        assert(#active.grid.buttons==75)
        v:Upgrade()
        for i=1,105 do assert(store(item("tool"..i))) end
        local axe=item("axe")
        axe.components.finiteuses={GetPercent=function() return .5 end}
        assert(store(axe))
        local food=item("berries")
        food.components.edible={}
        food.components.perishable={GetPercent=function() return .75 end}
        food:AddTag("fresh")
        assert(store(food))
        assert(store(item("greengem")))
        tick()
        assert(#active.grid.buttons==90 and #active.grid.items==120)
        assert(active.grid.buttons[1].tile.percent.value=="50%")
        local tile=active.grid.buttons[2].tile
        assert(not tile.percent and not tile.meter.hidden)
        assert(tile.spoilage.bank=="spoiled_meter" and tile.spoilage.build=="spoiled_meter")
        assert(tile.spoilage.frame==.25)
        local row=active.items[2]
        row[9]=true
        active.grid:RefreshView()
        assert(tile.quantity.value=="1")
        row[3]=22
        active.grid:RefreshView()
        assert(tile.quantity.value=="22")
        active.grid.current_scroll_pos=3 active:OnUpdate() tick()
        assert(active.start==30 and active.grid.buttons[76].entry)
        active.search:SetString("lbs")
        active:Filter(1) tick()
        local cell=active.grid.buttons[1]
        assert(cell.entry[2]=="greengem")
        assert(cell.tile.percent.value=="" and tile.meter.hidden)
        assert(remoteCount("tool105",true)==1 and remoteCount("tool105",false)==0)
        assert(remoteCount("greengem",true)==1)
        cell.click() tick()
        assert(remoteCount("greengem",true)==0)
        assert(not cell.entry and held.prefab=="greengem")
        held=nil
        active:Sort() tick()
        assert(active.sort=="name")
        quick=true
        local gem=item("greengem")
        assert(p.components.inventory:GiveItem(gem))
        p.replica.inventory.GetItemInSlot=function() return gem end
        local slot={container=p.replica.inventory,num=1}
        hook(slot)
        assert(slot:OnControl(CONTROL_ACCEPT,true))
        tick()
        assert(cell.entry[2]=="greengem")
        cell.click() tick()
        assert(p.components.inventory.slots[1]==gem)
        distance=26
        tick()
        assert(not active and not next(v.viewers))
        assert(remoteCount("tool105",true)==0)
        """)

    def test_lookup(self):
        self.lua.execute("""
        local search=require('klbq_kanami/search')
        local key=search.Key("greengem","Green Gem")
        for _,query in ipairs({"绿宝石","lvbaoshi","LBS","greengem","lü bao shi","Green Gem"}) do
            assert(key:find(search.Query(query),1,true),query)
        end
        assert(search.Key("mod_a","弦海信标"):find("xhxb",1,true))
        for i=1,3000 do
            local page=v.pages[#v.pages]
            local c=(i%75==1) and v:AddPage() or page.components.container
            assert(c:GiveItem(item("entry"..i)))
        end
        v:Upgrade()
        assert(store(item("greengem")))
        assert(v:View(view(1,"lbs")).total==1)
        assert(v:View(view(41)).items[76][2]=="greengem")
        """)

    def test_original_and_rework_hooks(self):
        root=test_bag.GAME.parents[1]/"workshop/content/322330"
        original=root/"2886753796/food/plant.lua"
        rework=root/"3442966746/gameplay/hard/food/farming_plants.lua"
        if not original.is_file() or not rework.is_file():
            self.skipTest("HappyPatch scripts not installed")
        a=original.read_text(encoding="utf8")
        b=rework.read_text(encoding="utf8")
        a=a[a.index("local tree_rock = {"):].strip().removesuffix("end")
        b=b[b.index("local function onTreeRockInit"):b.index("local function onDockWinter")]
        self.lua.execute("""
        ModManager={GetEnabledServerModNames=function() return {"workshop-3442966746"} end}
        local hooks={}
        function AddPrefabPostInit(id,fn) hooks[id]=fn end
        tile=true
        package.preload["klbq_kanami/regions"]=function() return {IsImprintTile=function() return tile end} end
        TheWorld.Map={GetTileCoordsAtPoint=function() return 0,0 end}
        function run(source,reworked)
            local e=MakeEntity()
            e.DoTaskInTime=function(self,delay,fn) fn(self) end
            local w={onwork=function() end,onfinish=function() end,workleft=0,
                     SetOnWorkCallback=function(self,fn) self.onwork=fn end,
                     SetWorkLeft=function(self,n) self.workleft=n end,
                     SetRequiresToughWork=function(self,b) self.tough=b end}
            e.components.workable=w
            e.components.lootdropper={GenerateLoot=function() return {"tree_rock_seed"} end,
                chanceloottable="tree_rock1_mine_break"}
            smash=0
            source()
            hooks.tree_rock1(e)
            require("klbq_kanami/happy").Install(_G)
            hooks.tree_rock1(e)
            tile=true
            e:PushEvent("worked") w.onwork(e) w.onfinish(e)
            assert(not w.tough and smash==0 and #e.components.lootdropper:GenerateLoot()==1)
            tile=false
            e:PushEvent("worked") w.onwork(e) w.onfinish(e)
            if reworked then assert(smash==1) else assert(w.tough and w.workleft==1) end
        end
        """)
        self.lua.execute('run(assert(loadstring(...,"@food/plant.lua")),false)',a)
        b="""local function isActive() return true end
        local function shouldTreeRockBounce() return true end
        local function smashSurroundingItems() smash=smash+1 end
        """+b+'AddPrefabPostInit("tree_rock1",onTreeRockInit)'
        self.lua.execute('run(assert(loadstring(...,"@food/farming_plants.lua")),true)',b)

    def test_sapling_timer(self):
        self.lua.execute("""
        ModManager={GetEnabledServerModNames=function() return {"workshop-2886753796"} end}
        TheWorld.Map={GetTileCoordsAtPoint=function() return 0,0 end}
        local tile=true
        package.preload["klbq_kanami/regions"]=function() return {IsImprintTile=function() return tile end} end
        local hooks={}
        require("klbq_kanami/happy").Install({AddPrefabPostInit=function(id,fn) hooks[id]=fn end})
        TUNING.DAY_TIME_DEFAULT=100
        local e=MakeEntity()
        e.growtimes={base=800}
        local timer={timers={grow={initial_time=850}},left=425,paused=true,
            GetTimeLeft=function(self) return self.left end,
            SetTimeLeft=function(self,k,n) self.left=n end,
            IsPaused=function(self) return self.paused end,
            PauseTimer=function(self) self.paused=true end,
            ResumeTimer=function(self) self.paused=false end}
        e.components.timer=timer
        e.DoPeriodicTask=function(self,delay,fn) self.tick=fn end
        hooks.tree_rock_sapling(e)
        e:tick()
        assert(timer.left==225 and not timer.paused)
        local saved={}
        e:OnSave(saved)
        e:OnLoad(saved)
        e:tick()
        assert(timer.left==225)
        tile=false
        e:tick()
        assert(timer.left==425 and timer.paused and not e:HasTag("been_fertilized2hm"))
        """)

    def test_variants_and_tile(self):
        self.lua.execute("""
        local happy=require("klbq_kanami/happy")
        local mods,info={},{}
        ModManager={GetEnabledServerModNames=function() return mods end}
        KnownModIndex={GetModInfo=function() return info end}
        assert(not happy.Active())
        for _,id in ipairs({"workshop-2886753796","workshop-3442966746","copy"}) do
            TheWorld={ismastersim=true}
            mods={id}
            info=id=="copy" and {name="为爽而虐神秘版"} or {}
            assert(happy.Active())
        end
        TheWorld={ismastersim=true}
        info={server_filter_tags={"HappyPatch","ShadowWorld"}}
        assert(happy.Active())
        local tile=true
        package.preload["klbq_kanami/regions"]=function() return {IsImprintTile=function() return tile end} end
        TheWorld.Map={GetTileCoordsAtPoint=function() return 0,0 end}
        local hooks={}
        happy.Install({AddPrefabPostInit=function(id,fn) hooks[id]=fn end})
        local e=MakeEntity()
        e.DoTaskInTime=function(self,delay,fn) fn() end
        local native,smashes=0,0
        local oldOnChopDown=function() native=native+1 end
        local smashSurroundingItems=function() smashes=smashes+1 end
        local w={onfinish=function() oldOnChopDown() smashSurroundingItems() end}
        local l={GenerateLoot=function() return {"rocks"} end,chanceloottable="tree_rock1_mine"}
        e.components.workable,e.components.lootdropper=w,l
        hooks.tree_rock1(e)
        e:PushEvent("worked") w.onfinish(e)
        assert(native==1 and smashes==0 and l:GenerateLoot()[2]=="tree_rock_seed")
        tile=false
        e:PushEvent("worked") w.onfinish(e)
        assert(native==2 and smashes==1 and #l:GenerateLoot()==1)
        """)
