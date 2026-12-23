local Widget=require("widgets/widget")
local Image=require("widgets/image")
local Button=require("widgets/imagebutton")
local Text=require("widgets/text")
local T=require("widgets/redux/templates")

local filters={
    {"none","全部"},{"tool","工具"},{"weapon","武器"},{"warable","装备和衣服"},
    {"refine","精炼"},{"skull","魔法"},{"gardening","食物和耕种"},{"favorites","收藏（F）"},
}
local function slot(panel)
    local b=Button("images/hud.xml","inv_slot.tex")
    b:ForceImageSize(64,64)
    b.fresh=b:AddChild(Image("images/global.xml","square.tex"))
    b.fresh:SetClickable(false)
    b.fresh:SetSize(54,54)
    b.icon=b:AddChild(Image("images/global.xml","square.tex"))
    b.icon:SetClickable(false)
    b.count=b:AddChild(Text(NUMBERFONT,28,""))
    b.count:SetClickable(false)
    b.count:SetPosition(0,20)
    b.percent=b:AddChild(Text(NUMBERFONT,22,""))
    b.percent:SetClickable(false)
    b.percent:SetPosition(4,-19)
    b.star=b:AddChild(Image(CRAFTING_ICONS_ATLAS,"filter_favorites.tex"))
    b.star:SetClickable(false)
    b.star:SetSize(20,20)
    b.star:SetPosition(-21,-21)
    b:SetOnClick(function()
        local active=ThePlayer.replica.inventory:GetActiveItem()
        local whole=not TheInput:IsControlPressed(CONTROL_FORCE_STACK)
        if active then
            panel.send("put",active,whole)
        elseif b.entry then
            local quick=TheInput:IsControlPressed(CONTROL_FORCE_TRADE)
            panel.send(quick and "take" or "cursor",b.entry[1],whole)
        end
    end)
    local raw=b.OnRawKey
    b.OnRawKey=function(self,key,down)
        if key==KEY_F and self.entry and not panel.search.editing then
            if down then panel.send("favorite",self.entry[1]) end
            return true
        end
        return raw(self,key,down)
    end
    local control=b.OnControl
    b.OnControl=function(self,key,down)
        if key==CONTROL_SECONDARY and self.entry then
            if down then panel.send("take",self.entry[1],false) end
            return true
        end
        return control(self,key,down)
    end
    return b
end

local function paint(b,item)
    b.entry=item
    b.fresh:Hide()
    b.percent:SetString("")
    b.icon:Hide()
    b.star:Hide()
    b.count:SetString("")
    b:SetTooltip(nil)
    if not item then return end
    local name=STRINGS.NAMES[item[2]:upper()] or item[2]
    local tex,atlas=item[4],item[5]
    if atlas=="" then atlas=GetInventoryItemAtlas(tex,true) or GetScrapbookIconAtlas(tex) end
    if atlas then
        b.icon:SetTexture(atlas,tex)
        b.icon:SetSize(60,60)
        b.icon:Show()
        if item[3]>1 then b.count:SetString(tostring(item[3])) end
    else
        b.count:SetTruncatedString(name,62,nil,true)
    end
    if item[6] then b.star:Show() end
    local tip=name.." × "..item[3]
    if item[7] then
        local value=item[7].."%"
        b.percent:SetString(value)
        tip=tip.."  "..(item[8] and "新鲜度 " or "耐久 ")..value
        if item[8] then
            if item[7]>50 then b.fresh:SetTint(.25,.65,.12,.8)
            elseif item[7]>20 then b.fresh:SetTint(.95,.66,.06,.8)
            else b.fresh:SetTint(.85,.12,.06,.8) end
            b.fresh:Show()
        end
    end
    b:SetTooltip(tip)
end

local Vault=Class(Widget,function(self,send,done)
    Widget._ctor(self,"KanamiVault")
    self.send,self.done=send,done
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
    if self.grid then self.grid:Kill() end
    self.height=height
    local grid=self:AddChild(T.ScrollingGrid({},{
        widget_width=80,widget_height=80,num_visible_rows=height,num_columns=15,
        peek_height=0,end_offset=1,scrollbar_offset=8,scrollbar_height_offset=-50,
        item_ctor_fn=function() return slot(self) end,
        apply_fn=function(_,button,_,index)
            if index<=self.size then
                button:Show()
                paint(button,self.items[index-self.start])
            else
                button:Hide()
            end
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

function Vault:Display(data)
    local height=data.upgraded and 6 or 5
    self.size=math.max(height*15,math.ceil(data.total/15)*15)
    self.items,self.start=data.items,data.start
    if self.height~=height then self:BuildGrid(height) end
    local grid=self.grid
    if #grid.items~=self.size then
        local placeholders={}
        for i=1,self.size do placeholders[i]=true end
        grid:SetItemsData(placeholders)
    else
        grid:RefreshView()
    end
    self.capacity:SetString(data.used..(data.upgraded and "/∞" or "/75"))
    if data.message and TheFocalPoint then TheFocalPoint.SoundEmitter:PlaySound("dontstarve/HUD/click_negative") end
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
    self.send("view",self.query,group,0,self.sort)
end

function Vault:OnUpdate(dt)
    if not ThePlayer or ThePlayer:HasTag("playerghost") then self:Close() return end
    if self.search.editing and self.search:GetLineEditString()~=self.query then self:Filter(1) end
    if self.grid then
        local row=math.max(0,math.floor(self.grid.current_scroll_pos)-1)
        if self.row~=row then
            self.row=row
            self.send("view",self.query,self.group,row,self.sort)
        end
    end
end

function Vault:Close()
    if self.closing then return end
    self.closing=true
    self.search:SetEditing(false)
    self.done()
    self.send("close")
    self:Kill()
end
return Vault
