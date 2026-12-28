local Widget=require("widgets/widget")
local Search=require("klbq_kanami/search")
local Image=require("widgets/image")
local Button=require("widgets/imagebutton")
local Text=require("widgets/text")
local T=require("widgets/redux/templates")

local filters={
    {"none","全部"},{"tool","工具"},{"weapon","武器"},{"warable","装备和衣服"},
    {"refine","精炼"},{"skull","魔法"},{"gardening","食物和耕种"},{"favorites","收藏（F）"},
}
-- Only visible slots and the two ScrollingGrid buffer rows need widgets.
-- Keep ContainerWidget.inv keyed by real slot number for native item events.
local function prepare(widget,slot)
    slot.klbq_home=widget
    local star=slot:AddChild(Image(CRAFTING_ICONS_ATLAS,"filter_favorites.tex"))
    star:SetClickable(false)
    star:SetSize(16,16)
    star:SetPosition(-23,22)
    star:Hide()
    slot.klbq_star=star
    slot:Hide()
    return slot
end

local function release(slot)
    local cell=slot.klbq_cell
    if cell then
        if slot.focus then slot:ClearFocus() end
        cell.slot=nil
        cell.focus_forward=nil
        slot.klbq_cell=nil
        slot.klbq_home:AddChild(slot)
    end
    slot:Hide()
end

local function bind(cell,slot)
    if cell.slot==slot then return end
    if cell.slot then release(cell.slot) end
    if slot then
        release(slot)
        cell.slot=cell:AddChild(slot)
        cell.focus_forward=slot
        slot.klbq_cell=cell
        slot:SetPosition(0,0)
        slot:Show()
    end
end

local function cell(panel)
    local w=Widget("VaultCell")
    local raw=w.OnRawKey
    function w:OnRawKey(key,down)
        local item=self.slot and self.slot.tile and self.slot.tile.item
        if key==KEY_F and item and not panel.search.editing then
            if down then
                panel.favorites[item.prefab]=not panel.favorites[item.prefab] or nil
                panel.dirty=true
            end
            return true
        end
        return raw(self,key,down)
    end
    return w
end

local function matches(item,group,favorites)
    if group==1 then return true end
    local replica=item.replica
    if group==2 then return item:HasTag("tool") end
    if group==3 then return item:HasTag("weapon") end
    if group==4 then return item:HasTag("armor") or replica.equippable and not item:HasAnyTag("tool","weapon") end
    if group==5 then return replica.stackable and not item:HasAnyTag("fresh","stale","spoiled") and not matches(item,7,favorites) end
    if group==6 then return item:HasAnyTag("magic","fueled","staff","spellcaster") end
    if group==7 then
        if item:HasAnyTag("fresh","stale","spoiled","fertilizer","deployedplant","show_spoilage") then return true end
        for _,kind in pairs(FOODTYPE) do
            if item:HasTag("edible_"..kind) then return true end
        end
        return false
    end
    return favorites[item.prefab]
end

local Vault=Class(Widget,function(self,widget,root,close)
    Widget._ctor(self,"KanamiVault")
    self.root,self.requestclose=root,close
    self.widget,self.free=widget,{}
    self.dirty=true
    ThePlayer._klbq_vault_favorites=ThePlayer._klbq_vault_favorites or {}
    self.favorites=ThePlayer._klbq_vault_favorites
    self.group,self.row,self.sort,self.query=1,0,"count",""
    self.tabs={}
    local window=self:AddChild(T.RectangleWindow(680,420,"",{
        {text="排序: 数量",cb=function() self:Sort() end},
        {text="关闭",cb=function() self:Close() end},
    }))
    window:SetBackgroundTint(0,0,0,.6)
    self.sortbutton=window.actions.items[1]
    local line=self:AddChild(Image("images/ui.xml","line_horizontal_white.tex"))
    line:ScaleToSize(700,5)
    line:SetPosition(0,144)
    line:SetTint(1,1,1,.4)
    local atlas=resolvefilepath(CRAFTING_ATLAS)
    for i,f in ipairs(filters) do
        local b=self:AddChild(Button(atlas,"filterslot_frame.tex","filterslot_frame_highlight.tex",
            nil,nil,"filterslot_frame_highlight.tex"))
        b:SetScale(39/64)
        b:SetPosition(-336+(i-1)*48,175)
        b:SetTooltip(f[2])
        local icon=b:AddChild(Image(CRAFTING_ICONS_ATLAS,"filter_"..f[1]..".tex"))
        icon:ScaleToSize(54,54)
        icon:SetClickable(false)
        icon:MoveToBack()
        local bg=b:AddChild(Image(atlas,"filterslot_bg.tex"))
        bg:SetClickable(false)
        bg:MoveToBack()
        b:SetOnClick(function()
            self.search:SetString("")
            self:Filter(i)
        end)
        self.tabs[i]=b
    end
    self.tabs[1]:Select()
    local box=self:AddChild(T.StandardSingleLineTextEntry(nil,186,40))
    box:SetPosition(121,175)
    self.search=box.textbox
    self.search:SetTextLengthLimit(48)
    self.search:EnableScrollEditWindow(true)
    self.search:SetTextPrompt("English/拼音",UICOLOURS.GREY)
    self.search.OnTextInputted=function() self:Filter(1) end
    self.search.OnTextEntered=self.search.OnTextInputted
    self.capacity=self:AddChild(Text(BODYTEXTFONT,30,""))
    self.capacity:SetPosition(292,175)
    self:StartUpdating()
end)

function Vault:BuildGrid(height)
    if self.grid then
        self:ReleaseSlots()
        self.grid:Kill()
    end
    self.height=height
    local firstcell
    local grid=self:AddChild(T.ScrollingGrid({},{
        widget_width=80,widget_height=80,num_visible_rows=height,num_columns=15,
        peek_height=0,end_offset=1,scrollbar_offset=8,scrollbar_height_offset=-50,
        item_ctor_fn=function()
            local w=cell(self)
            firstcell=firstcell or w
            return w
        end,
        apply_fn=function(_,w,num,index)
            if w==firstcell and self.entries and self.first~=index then
                self:PrepareWindow(index)
            end
            bind(w,num and self.widget.inv[num])
        end,
    }))
    self.grid=grid
    grid:SetScale(.6)
    grid:SetPosition(0,-30)
    grid.custom_focus_check=function() return self.focus end
    local atlas=resolvefilepath(CRAFTING_ATLAS)
    for _,arrow in ipairs({"up","down"}) do
        local b=grid[arrow.."_button"]
        local tex="scrollbar_arrow_"..arrow
        b:SetTextures(atlas,tex..".tex",tex.."_hl.tex")
        b:SetScale(.4)
    end
    grid.scroll_bar_line:SetTexture(atlas,"scrollbar_bar.tex")
    grid.scroll_bar_line:ScaleToSize(11,grid.scrollbar_height-15)
    grid.position_marker:SetTextures(atlas,"scrollbar_handle.tex")
    grid.position_marker:SetScale(.3)
end

function Vault:ReleaseSlots()
    for _,slot in pairs(self.widget.inv) do release(slot) end
end

function Vault:PrepareWindow(first)
    self.first=first
    local widget=self.widget
    local replica=self.root.replica.container
    local last=math.min(#self.entries,first+(self.height+2)*15-1)
    -- Retain overlapping rows, even when scrolling backwards or re-sorting.
    local needed={}
    for i=first,last do needed[self.entries[i]]=true end
    for num,slot in pairs(widget.inv) do
        if not needed[num] then
            widget.inv[num]=nil
            release(slot)
            slot:SetTile(nil)
            self.free[#self.free+1]=slot
        end
    end
    local readonly=replica:IsReadOnlyContainer()
    for i=first,last do
        local num=self.entries[i]
        local slot=widget.inv[num]
        if not slot then
            slot=table.remove(self.free)
            if not slot then
                local InvSlot=require("widgets/invslot")
                slot=prepare(widget,widget:AddChild(InvSlot(num,"images/hud.xml","inv_slot.tex",widget.owner,replica)))
            end
            slot.num=num
            widget.inv[num]=slot
        end
        local item=replica:GetItemInSlot(num)
        if item and not item:IsValid() then item=nil end
        if not slot.tile or slot.tile.item~=item then
            if item then
                local tile=require("widgets/itemtile")(item)
                tile.readonlycontainer=readonly
                slot:SetTile(tile)
            elseif slot.tile then
                slot:SetTile(nil)
            end
        end
        slot:SetReadOnlyVisuals(readonly)
        if item and self.favorites[item.prefab] then
            slot.klbq_star:MoveToFront()
            slot.klbq_star:Show()
        else
            slot.klbq_star:Hide()
        end
    end
end

function Vault:Refresh()
    self.dirty=false
    local used,entries,empty=0,{},{}
    local query=Search.Query(self.query)
    local upgraded=self.root:HasTag("klbq_vault_upgraded")
    local replica=self.root.replica.container
    local items=replica:GetItems()
    for num=1,replica:GetNumSlots() do
        local item=items[num]
        if item and item:IsValid() then
            used=used+1
            local id=item.prefab
            if matches(item,self.group,self.favorites)
                and (query=="" or Search.Key(id,STRINGS.NAMES[id:upper()] or id):find(query,1,true)) then
                local stack=item.replica.stackable
                entries[#entries+1]={num=num,id=id,n=stack and stack:StackSize() or 1}
            end
        else
            empty[#empty+1]=num
        end
    end
    local bycount=self.sort=="count"
    table.sort(entries,function(a,b)
        if bycount and a.n~=b.n then return a.n>b.n end
        if a.id~=b.id then return a.id<b.id end
        return a.num<b.num
    end)
    for i,entry in ipairs(entries) do entries[i]=entry.num end
    local height=upgraded and 6 or 5
    local all=upgraded and self.group==1 and query==""
    local size=all and (used+#empty) or math.max(height*15,math.ceil((#entries+1)/15)*15)
    for i=1,math.min(#empty,size-#entries) do entries[#entries+1]=empty[i] end
    self.entries,self.first=nil,nil
    if height~=self.height then self:BuildGrid(height) end
    self.entries=entries
    self.grid:SetItemsData(entries)
    self.capacity:SetString(used..(upgraded and "/∞" or "/75"))
end

function Vault:Sort()
    self.sort=self.sort=="name" and "count" or "name"
    self.sortbutton:SetText(self.sort=="name" and "排序: 字母" or "排序: 数量")
    self:Filter(self.group)
end

function Vault:Filter(group)
    self.query=self.search:GetLineEditString() or ""
    self.group,self.row=group,0
    for i,b in ipairs(self.tabs) do
        if i==group then b:Select() else b:Unselect() end
    end
    if self.grid then self.grid:ResetScroll() end
    self.dirty=true
end

function Vault:OnUpdate(dt)
    if self.search.editing and self.search:GetLineEditString()~=self.query then self:Filter(1) end
    if self.dirty or (self.height==6)~=self.root:HasTag("klbq_vault_upgraded") then self:Refresh() end
end

function Vault:Close()
    self.search:SetEditing(false)
    self.requestclose()
end

function Vault.Attach(widget,box,close)
    widget.bgimage:Hide()
    for _,slot in pairs(widget.inv) do prepare(widget,slot) end
    local panel=widget:AddChild(Vault(widget,box,close))
    panel:SetScale(1/.6)
    box._klbq_panel=panel
    -- Off-screen changes have no ItemTile. Listen on the chest itself:
    -- host inventoryitems forward stacksizechange, clients receive refresh.
    local events={"klbq_vault_resize","itemget","itemlose","stacksizechange","refresh"}
    local function changed() panel.dirty=true end
    for _,event in ipairs(events) do widget.inst:ListenForEvent(event,changed,box) end
    widget.klbq_detach=function()
        widget.klbq_detach=nil
        for _,event in ipairs(events) do widget.inst:RemoveEventCallback(event,changed,box) end
        panel:ReleaseSlots()
        -- ContainerWidget.Close owns the active slots. Dispose of idle ones here.
        for _,slot in ipairs(panel.free) do slot:Kill() end
        panel.search:SetEditing(false)
        panel:Kill()
        if box._klbq_panel==panel then box._klbq_panel=nil end
    end
end
return Vault
