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
-- Each cell hosts the actual ContainerWidget.inv[slot]. No inventory actions
-- are translated here: InvSlot and ItemTile keep their original owner and slot.
local function release(slot)
    local cell=slot.klbq_cell
    if cell then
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

local Vault=Class(Widget,function(self,root,close)
    Widget._ctor(self,"KanamiVault")
    self.root,self.requestclose=root,close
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
    local grid=self:AddChild(T.ScrollingGrid({},{
        widget_width=80,widget_height=80,num_visible_rows=height,num_columns=15,
        peek_height=0,end_offset=1,scrollbar_offset=8,scrollbar_height_offset=-50,
        item_ctor_fn=function() return cell(self) end,
        apply_fn=function(_,w,entry) bind(w,entry and entry.slot) end,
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
    for widget in pairs(self.root._klbq_windows) do
        for _,slot in pairs(widget.inv) do release(slot) end
    end
end

function Vault:Refresh()
    self.dirty=false
    local used,entries,empty=0,{},{}
    local query=Search.Query(self.query)
    local upgraded=self.root:HasTag("klbq_vault_upgraded")
    for widget in pairs(self.root._klbq_windows) do
        local box=widget.container
        local items=box.replica.container:GetItems()
        for i,slot in ipairs(widget.inv) do
            local item=items[i]
            if item and item:IsValid() then
                used=used+1
                local name=STRINGS.NAMES[item.prefab:upper()] or item.prefab
                if matches(item,self.group,self.favorites)
                    and (query=="" or Search.Key(item.prefab,name):find(query,1,true)) then
                    local stack=item.replica.stackable
                    entries[#entries+1]={slot=slot,id=item.prefab,n=stack and stack:StackSize() or 1,
                        page=box==self.root and 0 or box.GUID}
                    if self.favorites[item.prefab] then slot.klbq_star:MoveToFront() slot.klbq_star:Show()
                    else slot.klbq_star:Hide() end
                end
            else
                slot.klbq_star:Hide()
                empty[#empty+1]={slot=slot,page=box==self.root and 0 or box.GUID}
            end
        end
    end
    local function physical(a,b)
        if a.page~=b.page then return a.page<b.page end
        return a.slot.num<b.slot.num
    end
    table.sort(entries,function(a,b)
        if self.sort=="count" and a.n~=b.n then return a.n>b.n end
        if a.id~=b.id then return a.id<b.id end
        return physical(a,b)
    end)
    table.sort(empty,physical)
    local height=upgraded and 6 or 5
    local size=math.max(height*15,math.ceil((#entries+1)/15)*15)
    for i=1,math.min(#empty,size-#entries) do entries[#entries+1]=empty[i] end
    if height~=self.height then self:BuildGrid(height) end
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
    local root=box.prefab=="klbq_vault" and box or box.entity:GetParent()
    if not root then return end
    widget.bgimage:Hide()
    root._klbq_windows=root._klbq_windows or {}
    root._klbq_windows[widget]=true
    local function changed()
        if root._klbq_panel then root._klbq_panel.dirty=true end
    end
    for _,slot in ipairs(widget.inv) do
        slot.klbq_home=widget
        slot.klbq_star=slot:AddChild(Image(CRAFTING_ICONS_ATLAS,"filter_favorites.tex"))
        slot.klbq_star:SetClickable(false)
        slot.klbq_star:SetSize(16,16)
        slot.klbq_star:SetPosition(-23,22)
        slot.klbq_star:Hide()
        slot:Hide()
        local set=slot.SetTile
        function slot:SetTile(tile,...)
            if self.tile and self.tile.item then
                self.inst:RemoveEventCallback("stacksizechange",changed,self.tile.item)
            end
            local result=set(self,tile,...)
            if tile then self.inst:ListenForEvent("stacksizechange",changed,tile.item) end
            changed()
            return result
        end
        if slot.tile then slot.inst:ListenForEvent("stacksizechange",changed,slot.tile.item) end
    end
    if box==root then
        local panel=widget:AddChild(Vault(root,close))
        panel:SetScale(1/.6)
        root._klbq_panel=panel
    end
    changed()
    widget.klbq_detach=function()
        widget.klbq_detach=nil
        if box==root and root._klbq_panel then
            local panel=root._klbq_panel
            panel:ReleaseSlots()
            panel.search:SetEditing(false)
            panel:Kill()
            root._klbq_panel=nil
        else
            for _,slot in ipairs(widget.inv) do release(slot) end
        end
        root._klbq_windows[widget]=nil
        changed()
    end
end
return Vault
