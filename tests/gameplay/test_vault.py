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
        self.lua.execute("MakePlacer=function() end")
        source = test_bag.ROOT / "mods/klbq_kanami/scripts/prefabs/klbq_vault.lua"
        self.lua.execute("vaultPrefab,packPrefab,pagePrefab=(function() "+source.read_text(encoding="utf8")+" end)()")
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
            e.prefab=id
            e.components.container:WidgetSetup(id)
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
        function GetTableSize(t) local n=0 for k in pairs(t) do n=n+1 end return n end
        function attach(v)
            v.inst:AddComponent("container")
            local c=v.inst.components.container
            c:WidgetSetup("klbq_vault")
            v:AttachChest(function(inst)
                local c=inst.components.container
                removesetter(c,"numslots")
                c:SetNumSlots(c:GetNumSlots()+75)
                makereadonly(c,"numslots")
                inst:PushEvent("klbq_vault_resize")
            end)
            return c
        end
        """)

    def test_loaded_finale_survives_vault_sort_pack_reload_and_withdrawal(self):
        mod = test_bag.ROOT / 'mods/klbq_kanami'
        main = (mod/'modmain.lua').read_text(encoding='utf8')
        self.lua.execute("local G=_G;local containers=require('containers');" +
                         main[main.index('containers.params.klbq_finale='):main.index('local function RegisterShot')])
        gun = (mod/'scripts/prefabs/klbq_finale.lua').read_text(encoding='utf8')
        self.lua.execute("finale=(function() "+gun+" end)()")
        ammo = (mod/'scripts/prefabs/klbq_ammo.lua').read_text(encoding='utf8')
        self.lua.execute("heart=(function() "+ammo+" end)()")
        self.lua.execute("""
        TUNING.STACK_SIZE_SMALLITEM=40
        local create=CreateEntity
        CreateEntity=function()
            local e=create()
            local add=e.AddComponent
            e.AddComponent=function(self,name)
                add(self,name)
                if name=="weapon" then self.components.weapon.SetDamage=function() end end
            end
            return e
        end
        local function make(prefab)
            local obj=prefab.fn()
            obj.prefab=prefab.name
            obj.components.inventoryitem.OnRemoved=function(self) self.owner=nil end
            obj.GetSaveRecord=function(self)
                local c=self.components.container or self.components.stackable
                return {id=self.prefab,data=c:OnSave()}
            end
            return obj
        end
        SpawnSaveRecord=function(data)
            local obj=make(data.id==finale.name and finale or heart)
            local c=obj.components.container or obj.components.stackable
            c:OnLoad(data.data)
            return obj
        end
        local c=attach(v)
        v:Upgrade()
        local gun=make(finale)
        assert(c:CanTakeItemInSlot(gun,1),"empty gun rejected")
        local ammo=make(heart)
        ammo.components.stackable:SetStackSize(9)
        local mag=gun.components.container
        assert(not mag:CanTakeItemInSlot(item("axe"),1) and mag:GiveItem(ammo,1))
        assert(c:GiveItem(gun,120,nil,false))
        v.inst.replica.container.classified={SetSlotItem=function()end}
        v:SortClosed()
        assert(c.slots[1]==gun and mag.slots[1]==ammo)
        local pack=vault()
        assert(v:MoveTo(pack) and pack.pages[1].components.container.slots[1]==gun)
        local data=pack:OnSave()
        pack:Dispose()
        local saved=vault()
        saved:OnLoad(data)
        local chest=vault()
        local dst=attach(chest)
        assert(saved:MoveTo(chest))
        local restored=dst:RemoveItemBySlot(1)
        assert(restored.prefab=="klbq_finale" and dst:IsEmpty())
        local round=restored.components.container.slots[1]
        assert(round.prefab=="klbq_ammo_heart" and round.components.stackable:StackSize()==9)
        assert(round.components.inventoryitem.owner==restored)
        """)

    def test_native_admission_and_vault_cycle_guards(self):
        self.lua.execute("""
        local c=attach(v)
        local pack=item("klbq_vault_pack")
        local pocket=item("pocket")
        pocket.components.inventoryitem.canonlygoinpocket=true
        local blocked=item("blocked")
        blocked.components.inventoryitem.cangoincontainer=false
        local unique=item("unique")
        unique:AddTag("irreplaceable")
        local wrapped=item("bundle")
        wrapped:AddTag("bundle")
        wrapped.components.unwrappable={}
        local bagitem=item("mod_bag")
        bagitem:AddComponent("container")
        for _,dst in ipairs({c,vault():AddPage()}) do
            assert(dst:CanTakeItemInSlot(bag,1) and dst:CanTakeItemInSlot(bagitem,1))
            assert(dst:CanTakeItemInSlot(wrapped,1) and dst:CanTakeItemInSlot(unique,1))
            assert(not dst:CanTakeItemInSlot(pack,1))
            assert(not dst:CanTakeItemInSlot(pocket,1) and not dst:CanTakeItemInSlot(blocked,1))
            assert(not dst:CanTakeItemInSlot(bagitem,76))
            local parent=item("inner")
            parent.components.inventoryitem.owner=bagitem
            dst.inst.entity.GetParent=function()return parent end
            assert(not dst:CanTakeItemInSlot(bagitem,1))
        end
        """)

    def test_capacity_pack_reload(self):
        self.lua.execute("""
        local c=attach(v)
        for i=1,75 do assert(c:GiveItem(item("tool"..i))) end
        local extra=item("greengem")
        extra.skin,extra.uses="special",17
        assert(not c:GiveItem(extra,nil,nil,false))
        v:Upgrade()
        assert(c:GiveItem(extra,nil,nil,false))
        assert(c.slots[76]==extra and #v.pages==1)
        local pack=vault()
        assert(v:MoveTo(pack) and #v.pages==0)
        local reloaded=vault()
        local saved=pack:OnSave()
        pack:Dispose()
        assert(not extra:IsValid() and #pack.pages==0)
        reloaded:OnLoad(saved)
        v=vault()
        local dst=attach(v)
        assert(reloaded:MoveTo(v))
        assert(v.upgraded and dst:NumItems()==76)
        local gem=dst.slots[76]
        assert(gem.skin=="special" and gem.uses==17)
        """)

    def test_concurrent_stale_withdrawal(self):
        self.lua.execute("""
        local c=attach(v)
        local i=item("greengem")
        assert(c:GiveItem(i,2))
        assert(c:RemoveItemBySlot(2)==i)
        assert(not c:RemoveItemBySlot(2))
        assert(p.components.inventory:GiveItem(i))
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
        AddPrefabPostInit=noop AddAction=noop AddClientModRPCHandler=noop AddModRPCHandler=noop AddComponentAction=noop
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
                assert(not l, "the mod must not inject its own left-click action")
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

    def test_client_native_container_widget(self):
        from test_bag_client import BagClient
        client = BagClient()
        client.setUp()
        lua = client.lua
        path = test_bag.ROOT/"mods/klbq_kanami/scripts/prefabs/klbq_vault.lua"
        lua.execute("""
            MakePlacer=function() end
            MakeObstaclePhysics=function() end
            screen.bgimage.SetTexture=function(s,a,t) s.texture=t end
            screen.bgimage.Show=function() end
        """)
        lua.execute("vaultPrefab,packPrefab,pagePrefab=(function() "+path.read_text(encoding="utf8")+" end)()")
        lua.execute("""
            assert(require("containers").MAXITEMSLOTS>=75)
            for _,prefab in ipairs({vaultPrefab,pagePrefab}) do
                local box=prefab.fn()
                box.prefab=prefab.name
                assert(not box.components.container)
                box.replica.container=require("components/container_replica")(box)
                assert(box.replica.container:GetNumSlots()==75)
                if prefab==vaultPrefab then assert(box:HasTag("chest") and box.replica.container.type=="chest") end
                local gun=MakeEntity()
                gun.prefab="klbq_finale"
                gun.replica.container={}
                gun.replica.inventoryitem={CanGoInContainer=function()return true end,
                    CanOnlyGoInPocket=function()return false end,
                    CanOnlyGoInPocketOrPocketContainers=function()return false end}
                assert(box.replica.container:CanTakeItemInSlot(gun,1))
                gun.prefab="klbq_vault_pack"
                assert(not box.replica.container:CanTakeItemInSlot(gun,1))
                ContainerWidget.Open(screen,box,owner)
                assert(screen.container==box and #screen.inv==75)
                assert(screen.inv[75].container==box.replica.container and screen.inv[75].index==75)
            end
        """)

    def test_native_grid_reuses_real_slots(self):
        from test_review_regressions import vanilla
        self.lua.execute("InvSlot={_base={OnControl=function() return false end}}")
        self.lua.execute(vanilla("widgets/invslot.lua","function InvSlot:OnControl("))
        for name in ("widgets/klbq_vault","widgets/klbq_panel"):
            path=test_bag.ROOT/"mods/klbq_kanami/scripts"/(name+".lua")
            self.lua.execute("package.preload[...]=function() "+path.read_text(encoding="utf8")+" end",name)
        self.lua.execute("""
        local noop=function() end
        local W=Class(function(self) self.prompt={SetClickable=noop} end)
        for name in string.gmatch('SetScale StartUpdating MoveToBack SetBackgroundTint SetTooltip SetTextures ScaleToSize SetClickable SetScaleMode SetVAnchor SetHAnchor SetSize SetTint SetPosition SetText SetFont SetTextSize SetTextColour SetTextFocusColour SetTextDisabledColour SetTextSelectedColour SetImageNormalColour SetImageFocusColour SetImageDisabledColour SetImageSelectedColour ForceImageSize SetRegionSize SetHAlign SetTextLengthLimit EnableScrollEditWindow SetForceEdit SetIdleTextColour SetEditTextColour SetEditCursorColour SetTextPrompt SetFocusedImage SetTexture Select Unselect Enable Disable Show Hide OnDestroy SetTruncatedString','%S+') do W[name]=noop end
        W.MoveToFront=noop
        function W:Show() self.hidden=false end
        function W:Hide() self.hidden=true end
        function W:AddChild(o) o.parent=self return o end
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
                for i=1,opts.num_columns*(opts.num_visible_rows+2) do g.buttons[i]=opts.item_ctor_fn() end
                function g:SetItemsData(data) self.items=data self:RefreshView() end
                function g:ResetScroll() self.current_scroll_pos=1 self:RefreshView() end
                function g:RefreshView()
                    for j,b in ipairs(self.buttons) do local i=j+(self.current_scroll_pos-1)*15 opts.apply_fn(nil,b,self.items[i],i) end
                end
                return g
            end}
        ThePlayer=p
        FOODTYPE={VEGGIE="VEGGIE"}
        CONTROL_ACCEPT,CONTROL_SECONDARY,CONTROL_FORCE_STACK,CONTROL_FORCE_TRADE,CONTROL_FORCE_INSPECT=1,2,3,4,5
        TheInput={IsControlPressed=function(_,key) return pressed==key end}
        local Panel=require("widgets/klbq_vault")
        local created,tiles=0,0
        package.loaded["widgets/itemtile"]=function(it)
            tiles=tiles+1
            return {item=it}
        end
        local function window(box)
            local w=W()
            w.container=box
            w.bgimage=W()
            w.inv={}
            local c=box.components.container
            box.replica.container=c
            c.GetItems=function() return c.slots end
            c.IsReadOnlyContainer=function() return false end
            w.inst=MakeEntity()
            w.inst.ListenForEvent=function(_,ev,fn,src) src:ListenForEvent(ev,fn) end
            w.inst.RemoveEventCallback=function(_,ev,fn,src) src.events[ev]=nil end
            w.Refresh=function(self)
                for j,slot in pairs(self.inv) do
                    if c.slots[j] then slot.tile={item=c.slots[j]} end
                end
            end
            package.loaded["widgets/invslot"]=function(i)
                created=created+1
                local slot=W()
                slot.owner=p
                slot.inst=MakeEntity()
                slot.num=i slot.container=c
                slot.SetTile=function(self,tile) self.tile=tile end
                slot.SetReadOnlyVisuals=noop
                slot.OnControl=InvSlot.OnControl
                slot.Click=function(self,mod) clicked=self.num modified=mod end
                slot.UseItem=function(self) used=self.num end
                slot.CanTradeItem=function() return true end
                slot.TradeItem=function(self,mod) traded=self.num end
                return slot
            end
            for i=1,75 do w.inv[i]=w:AddChild(require("widgets/invslot")(i)) end
            w:Refresh()
            Panel.Attach(w,box,function() closed=true end)
            return w
        end
        local root=v.inst
        local first=attach(v)
        for i=1,75 do assert(first:GiveItem(item("tool"..i),i)) end
        local w1=window(root)
        local panel=root._klbq_panel
        panel:OnUpdate(0)
        assert(#panel.grid.items==75 and created==75 and not panel.dirty)
        v:Upgrade()
        for i=76,100 do assert(first:GiveItem(item("more"..i),i)) end
        local gem=item("greengem")
        assert(first:GiveItem(gem,120))
        w1:Refresh()
        panel:OnUpdate(0)
        assert(#panel.grid.buttons==120 and #panel.grid.items==150 and created==120)
        panel.grid.current_scroll_pos=2 panel.grid:RefreshView()
        for _,b in ipairs(panel.grid.buttons) do assert(b.slot and b.slot.parent==b) end
        panel.search:SetString("lbs") panel:Filter(1) panel:OnUpdate(0)
        local target=panel.grid.buttons[1].slot
        assert(target==w1.inv[120] and target.tile.item==gem and target.container==first)
        assert(target.OnControl==InvSlot.OnControl)
        pressed=CONTROL_FORCE_STACK
        assert(target:OnControl(CONTROL_ACCEPT,true) and clicked==120 and modified)
        pressed=CONTROL_FORCE_TRADE
        assert(target:OnControl(CONTROL_ACCEPT,true) and traded==120)
        pressed=nil
        assert(target:OnControl(CONTROL_SECONDARY,true) and used==120)
        panel:Sort() panel:OnUpdate(0)
        assert(panel.grid.buttons[1].slot==target)
        v:Reserve(3075)
        root:PushEvent("klbq_vault_resize")
        panel:OnUpdate(0)
        assert(not w1.inv[3000] and not panel.dirty)
        for i=121,3000 do first.slots[i]=item("zzz") end
        first.slots[3000]=item("zzzz")
        root:PushEvent("itemget",{slot=3000,item=first.slots[3000]})
        assert(panel.dirty)
        panel.search:SetString("") panel:Filter(1) panel:OnUpdate(0)
        assert(#panel.grid.items==3075 and not w1.inv[3000] and created==120)
        local function scroll(row)
            panel.grid.current_scroll_pos=row
            panel.grid:RefreshView()
            assert(created==120 and GetTableSize(w1.inv)<=120)
            for j,b in ipairs(panel.grid.buttons) do
                local n=panel.grid.items[(row-1)*15+j]
                if n then
                    local slot=assert(b.slot)
                    assert(slot.num==n and slot==w1.inv[n] and slot.parent==b)
                    assert((slot.tile and slot.tile.item)==first.slots[n])
                else assert(not b.slot) end
            end
        end
        scroll(180)
        local before=tiles
        scroll(181)
        assert(tiles==before+15)
        scroll(180)
        assert(tiles==before+30)
        scroll(199)
        assert(w1.inv[3000]:OnControl(CONTROL_ACCEPT,true) and clicked==3000)
        scroll(200)
        assert(w1.inv[3075]:OnControl(CONTROL_ACCEPT,true) and clicked==3075)
        scroll(1)
        assert(not w1.inv[3000])
        panel.search:SetString("zzzz") panel:Filter(1) panel:OnUpdate(0)
        target=panel.grid.buttons[1].slot
        assert(target==w1.inv[3000] and target.tile.item==first.slots[3000])
        first.slots[3000]=nil
        root:PushEvent("itemlose",{slot=3000})
        panel:OnUpdate(0)
        assert(w1.inv[3000] and not w1.inv[3000].tile and not panel.grid.buttons[1].slot.tile)
        target=panel.grid.buttons[1].slot
        panel:Close()
        assert(closed)
        w1.klbq_detach()
        assert(not root._klbq_panel and target.parent==w1)
        assert(not root.events.klbq_vault_resize and not root.events.refresh)
        """)

    def test_lookup(self):
        self.lua.execute("""
        local search=require('klbq_kanami/search')
        local key=search.Key("greengem","Green Gem")
        for _,query in ipairs({"绿宝石","lvbaoshi","LBS","greengem","lü bao shi","Green Gem"}) do
            assert(key:find(search.Query(query),1,true),query)
        end
        assert(search.Key("mod_a","弦海信标"):find("xhxb",1,true))
        local c=attach(v)
        v:Upgrade()
        for i=1,3000 do assert(c:GiveItem(item("entry"..i))) end
        assert(c:GiveItem(item("greengem")))
        assert(c:GetNumSlots()==3075 and #v.pages==1 and c.slots[3001].prefab=="greengem")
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
        function AddPlayerPostInit() end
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
            LootTables={}
            TheWorld.ListenForEvent=function() end
            Prefabs={tree_rock1={fn=function() return e end}}
            require("klbq_kanami/happy").Install(_G)
            hooks.world(TheWorld)
            Prefabs.tree_rock1.fn()
            source()
            hooks.tree_rock1(e)
            hooks.tree_rock1(e)
            tile=true
            e:PushEvent("worked") w.onwork(e) w.onfinish(e)
            assert(not w.tough and smash==0 and #e.components.lootdropper:GenerateLoot()==1)
            tile=false
            e:PushEvent("worked") w.onwork(e) w.onfinish(e)
            if reworked then assert(smash==2) else assert(w.tough and w.workleft==1) end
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
        require("klbq_kanami/happy").Install({AddPlayerPostInit=function() end,AddPrefabPostInit=function(id,fn) hooks[id]=fn end})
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
        happy.Install({AddPlayerPostInit=function() end,AddPrefabPostInit=function(id,fn) hooks[id]=fn end})
        local e=MakeEntity()
        e.DoTaskInTime=function(self,delay,fn) fn(self) end
        local native,smashes=0,0
        local oldOnChopDown=function() native=native+1 end
        local smashSurroundingItems=function() smashes=smashes+1 end
        local w={onfinish=oldOnChopDown}
        LootTables={tree_rock1_mine={"rocks","tree_rock_seed","future_native_drop"}}
        deepcopy=function(list) return {unpack(list)} end
        local l={GenerateLoot=function(self) return LootTables[self.chanceloottable] end,chanceloottable="tree_rock1_mine"}
        e.components.workable,e.components.lootdropper=w,l
        Prefabs={tree_rock1={fn=function() return e end}}
        TheWorld.ListenForEvent=function() end
        hooks.world(TheWorld)
        LootTables.tree_rock1_mine={"rocks"}
        Prefabs.tree_rock1.fn()
        w.onfinish=function() oldOnChopDown() smashSurroundingItems() end
        e:PushEvent("worked") w.onfinish(e)
        assert(l:GenerateLoot()[3]=="future_native_drop")
        assert(native==1 and smashes==0 and l:GenerateLoot()[2]=="tree_rock_seed")
        tile=false
        e:PushEvent("worked") w.onfinish(e)
        assert(native==2 and smashes==1 and #l:GenerateLoot()==1)
        """)
