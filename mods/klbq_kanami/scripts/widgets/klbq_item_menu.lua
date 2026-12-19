local Screen = require("widgets/screen")
local Widget = require("widgets/widget")
local Image = require("widgets/image")
local Templates = require("widgets/redux/templates")
local P = require("widgets/klbq_panel")
local Search = require("klbq_kanami/search")
local categories = {"全部", "香奈美", "食物", "武器", "防具服饰", "工具", "材料地皮", "其他", "其他模组"}
local amounts = {1, 10, 0}
local columns, perpage = 8, 40

local function Name(id)
    return STRINGS.NAMES[string.upper(id)] or id
end

local Menu = Class(Screen, function(self, owner, catalog, request, onclosed)
    Screen._ctor(self, "KanamiItemMenu")
    self.owner, self.onclosed = owner, onclosed
    self.items, self.tabs, self.cells, self.amounts = {}, {}, {}, {}
    for id, data in pairs(catalog) do
        if Prefabs[id] then
            local name = Name(id)
            self.items[#self.items+1] = {id=id, name=name, key=Search.Key(id,name),
                group=data.group, tex=data.tex, atlas=data.atlas}
        end
    end
    table.sort(self.items, function(a,b)
        if a.group ~= b.group then return a.group < b.group end
        return a.id < b.id
    end)
    self:AddChild(Templates.BackgroundTint(.55))
    local panel = self:AddChild(Widget("KanamiItems"))
    panel:SetVAnchor(ANCHOR_MIDDLE)
    panel:SetHAnchor(ANCHOR_MIDDLE)
    panel:SetScaleMode(SCALEMODE_PROPORTIONAL)
    P.Rect(panel, 1000, 608, 0, 0, P.GOLD)
    P.Rect(panel, 996, 604, 0, 0, P.PAPER)
    P.Label(panel, 32, -414, 262, "物品生成", P.GOLD)
    self.search = P.SearchBox(panel, 362, -149, 262, "名称、拼音或代码")
    self.search.OnTextEntered = function() self:Filter(self.group) end
    P.Button(panel, 76, 42, 78, 262, "清空", function()
        self.search:SetString("")
        self:Filter(self.group)
    end)
    for i, label in ipairs({"×1","×10","一组"}) do
        self.amounts[i] = P.Button(panel, 76, 42, 176+(i-1)*82, 262, label, function()
            self:SetAmount(i)
        end)
    end
    self:SetAmount(1)
    P.Button(panel, 82, 42, 438, 262, "关闭", function() self:Close() end)
    P.Rect(panel, 954, 1, 0, 228, P.GOLD)
    for i, label in ipairs(categories) do
        self.tabs[i] = P.Button(panel, 130, 46, -414, 195-(i-1)*47, label, function()
            self:Filter(i)
        end)
    end
    self.total = P.Label(panel, 21, -414, -218, "", P.MUTED)
    self.detail = P.Label(panel, 23, 74, -218, "", P.MUTED)
    self.empty = P.Label(panel, 28, 74, 0, "没有匹配物品，试试切换到全部或清空搜索", P.MUTED)
    for i=1,perpage do
        local x = -281 + ((i-1)%columns)*102
        local y = 175 - math.floor((i-1)/columns)*83
        local cell
        cell = P.Button(panel, 97, 78, x, y, "", function()
            if cell.entry then
                self.search:SetEditing(false)
                request(cell.entry.id, self.amount)
            end
        end)
        cell.icon = cell:AddChild(Image("images/global.xml", "square.tex"))
        cell.icon:SetPosition(0, 11)
        cell.icon:SetClickable(false)
        cell.caption = P.Label(cell, 20, 0, -25, "", P.INK)
        cell.ongainfocus = function()
            local item = cell.entry
            if item then self.detail:SetTruncatedString(item.name.."  ·  "..item.id, 800, nil, true) end
        end
        self.cells[i] = cell
    end
    self.status = P.Label(panel, 22, -208, -263, "点击图标领取，背包满时掉在脚下", P.GOLD)
    self.prev = P.Button(panel, 112, 40, 112, -263, "上一页", function() self:Page(self.page-1) end)
    self.counter = P.Label(panel, 24, 294, -263, "", P.INK)
    self.next = P.Button(panel, 112, 40, 422, -263, "下一页", function() self:Page(self.page+1) end)
    self:Filter(1)
end)

function Menu:SetAmount(index)
    self.amount = amounts[index]
    for i, button in ipairs(self.amounts) do
        if i == index then button:Select() else button:Unselect() end
    end
end

function Menu:Filter(group)
    self.group = group
    self.query = self.search:GetLineEditString() or ""
    local key = Search.Query(self.query)
    for i, button in ipairs(self.tabs) do
        if i == group then button:Select() else button:Unselect() end
    end
    self.matches = {}
    for _, item in ipairs(self.items) do
        if (group == 1 or group == item.group) and item.key:find(key, 1, true) then
            self.matches[#self.matches+1] = item
        end
    end
    self.total:SetString(#self.matches.." 种物品")
    self:Page(1)
end

function Menu:Page(page)
    local pages = math.max(1, math.ceil(#self.matches / perpage))
    self.page = math.max(1, math.min(pages, page))
    self.counter:SetString(self.page.." / "..pages)
    if self.page > 1 then self.prev:Enable() else self.prev:Disable() end
    if self.page < pages then self.next:Enable() else self.next:Disable() end
    if #self.matches == 0 then self.empty:Show() else self.empty:Hide() end
    self.detail:SetString("滚轮翻页   ·   不可堆叠的物品每次领取 1 件   ·   Esc 关闭")
    for i, cell in ipairs(self.cells) do
        local item = self.matches[(self.page-1)*perpage+i]
        cell.entry = item
        if item then
            local atlas = item.atlas or GetInventoryItemAtlas(item.tex, true) or GetScrapbookIconAtlas(item.tex)
            if atlas then
                cell.icon:SetTexture(atlas, item.tex)
                cell.icon:SetSize(50, 50)
                cell.icon:Show()
            else
                cell.icon:Hide()
            end
            cell.caption:SetTruncatedString(item.name, 92, nil, true)
            cell:Show()
        else
            cell:Hide()
        end
    end
end

function Menu:Result(id, count)
    self.status:SetTruncatedString(count > 0 and ("已生成  "..Name(id).." × "..count) or "该物品无法领取", 490, nil, true)
end

function Menu:OnUpdate()
    if ThePlayer ~= self.owner or not self.owner:IsValid() or self.owner:HasTag("playerghost") then
        self:Close()
    elseif self.search.editing and self.search:GetLineEditString() ~= self.query then
        self:Filter(self.group)
    end
    return true
end

function Menu:OnControl(control, down)
    if Menu._base.OnControl(self, control, down) then return true end
    if control == CONTROL_CANCEL and not down then
        if self.search.editing then self.search:SetEditing(false) else self:Close() end
        return true
    elseif control == CONTROL_SCROLLBACK or control == CONTROL_SCROLLFWD then
        if down then self:Page(self.page + (control == CONTROL_SCROLLBACK and -1 or 1)) end
        return true
    end
end

function Menu:Close()
    if not self.closing then
        self.closing = true
        TheFrontEnd:PopScreen(self)
    end
end

function Menu:OnDestroy()
    self.search:SetEditing(false)
    self.onclosed()
    Menu._base.OnDestroy(self)
end

return Menu
