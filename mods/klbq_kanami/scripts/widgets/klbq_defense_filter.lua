local Screen = require("widgets/screen")
local Widget = require("widgets/widget")
local Templates = require("widgets/redux/templates")
local Catalog = require("klbq_kanami/defense_catalog")

local Panel = require("widgets/klbq_panel")
local Rect, Label, Button = Panel.Rect, Panel.Label, Panel.Button
local INK, MUTED, PAPER, GOLD, ROW, MARKED = Panel.INK, Panel.MUTED, Panel.PAPER, Panel.GOLD, Panel.ROW, Panel.MARKED

local FilterScreen = Class(Screen, function(self, structure, request, onclosed)
    Screen._ctor(self, "KanamiDefenseFilter")
    self.structure = structure
    self.request = request
    self.onclosed = onclosed
    self.keys = {}
    self.query = ""

    self:AddChild(Templates.BackgroundTint(.58))

    local panel = self:AddChild(Widget("DefenseFilterPanel"))
    panel:SetVAnchor(ANCHOR_MIDDLE)
    panel:SetHAnchor(ANCHOR_MIDDLE)
    panel:SetScaleMode(SCALEMODE_PROPORTIONAL)
    Rect(panel, 726, 526, 0, 0, GOLD)
    Rect(panel, 722, 522, 0, 0, PAPER)
    Rect(panel, 650, 2, 0, 175, {0.43, 0.34, 0.24, 1})
    local name = STRINGS.NAMES[string.upper(structure.prefab)] or "防御设施"
    Label(panel, 36, 0, 212, name .. " · 目标名单", INK)

    self.black = Button(panel, 157, 40, -89, 138, "黑名单", function()
        self:RequestPage("blacklist", 1)
    end)
    self.white = Button(panel, 157, 40, 89, 138, "白名单", function()
        self:RequestPage("whitelist", 1)
    end)
    self.hint = Label(panel, 23, 0, 98, "", MUTED)

    self.search = Panel.SearchBox(panel, 464, -91, 51, "中文名、英文名、拼音或 prefab ID")
    local function Search()
        self:RequestPage(self.mode, 1, self.search:GetLineEditString())
    end
    self.search.OnTextEntered = Search
    self.search_button = Button(panel, 90, 42, 194, 51, "搜索", Search)
    self.clear = Button(panel, 78, 42, 286, 51, "清空", function()
        self.search:SetString("")
        self:RequestPage(self.mode, 1, "")
    end)
    self.empty = Label(panel, 25, 0, -65, "没有匹配的生物", MUTED)
    self.empty:Hide()
    self.rows = {}
    for index = 1, 8 do
        local x = index % 2 == 1 and -166 or 166
        local y = -math.floor((index - 1) / 2) * 48
        self.rows[index] = Button(panel, 314, 42, x, y, "", function()
            if self.keys[index] then self.request("toggle", self.mode, self.keys[index], self.page, self.query) end
        end)
        self.rows[index]:Hide()
    end

    self.previous = Button(panel, 120, 40, -250, -208, "上一页", function()
        self:RequestPage(self.mode, self.page - 1)
    end)
    self.next = Button(panel, 120, 40, -119, -208, "下一页", function()
        self:RequestPage(self.mode, self.page + 1)
    end)
    self.previous:Disable()
    self.next:Disable()
    self.pages = Label(panel, 24, 16, -208, "", MUTED)
    self.done = Button(panel, 138, 40, 242, -208, "关闭", function() self:Close() end)
    self.default_focus = self.search
end)

function FilterScreen:RequestPage(mode, page, query)
    if mode ~= nil then
        self.search:SetEditing(false)
        self.request("page", mode, nil, page, query or self.query)
    end
end

function FilterScreen:Apply(mode, page, pages, payload, query)
    query = query or ""
    local page_changed = mode ~= self.mode or page ~= self.page or query ~= self.query
    self.mode, self.page, self.query = mode, page, query
    if mode == "blacklist" then
        self.black:Select()
        self.white:Unselect()
        self.hint:SetString(self.structure.prefab == "klbq_meow_turret"
            and "排除所选生物。炮台仍会攻击正锁定玩家的生物。"
            or "加入黑名单即排除。黑名单优先。")
    else
        self.white:Select()
        self.black:Unselect()
        self.hint:SetString("加入白名单可纳入非敌对生物，仍受安全筛选。")
    end

    self.keys = {}
    local index = 0
    for marker, key in payload:gmatch("([+-])([%w_]+)") do
        index = index + 1
        local button = self.rows[index]
        if button == nil then break end
        self.keys[index] = key
        local name = Catalog.Name(key)
        local marked = marker == "+"
        button:SetText((marked and "已加入  " or "未加入  ") .. name)
        button.text:SetTruncatedString((marked and "已加入  " or "未加入  ") .. name, 286, nil, "…")
        button:SetImageNormalColour(marked and MARKED or ROW)
        button:Show()
    end
    local focus_hidden = false
    for i = #self.keys + 1, #self.rows do
        if self.rows[i].focus then focus_hidden = true end
        self.rows[i]:Hide()
    end
    local first = self.keys[1] and self.rows[1] or nil
    if first then self.empty:Hide() else self.empty:Show() end

    self.pages:SetString(first and string.format("%d / %d", page, pages) or "")
    if page > 1 then self.previous:Enable() else self.previous:Disable() end
    if page < pages then self.next:Enable() else self.next:Disable() end

    self.black:SetFocusChangeDir(MOVE_RIGHT, self.white)
    self.white:SetFocusChangeDir(MOVE_LEFT, self.black)
    self.black:SetFocusChangeDir(MOVE_DOWN, self.search)
    self.white:SetFocusChangeDir(MOVE_DOWN, self.search_button)
    self.search:SetFocusChangeDir(MOVE_UP, self.black)
    self.search:SetFocusChangeDir(MOVE_RIGHT, self.search_button)
    self.search:SetFocusChangeDir(MOVE_DOWN, first or self.done)
    self.search_button:SetFocusChangeDir(MOVE_UP, self.white)
    self.search_button:SetFocusChangeDir(MOVE_LEFT, self.search)
    self.search_button:SetFocusChangeDir(MOVE_RIGHT, self.clear)
    self.search_button:SetFocusChangeDir(MOVE_DOWN, self.keys[2] and self.rows[2] or first or self.done)
    self.clear:SetFocusChangeDir(MOVE_UP, self.white)
    self.clear:SetFocusChangeDir(MOVE_LEFT, self.search_button)
    self.clear:SetFocusChangeDir(MOVE_DOWN, self.keys[2] and self.rows[2] or first or self.done)
    for i = 1, #self.keys do
        local row = self.rows[i]
        row:SetFocusChangeDir(MOVE_LEFT, i % 2 == 0 and self.rows[i - 1] or nil)
        row:SetFocusChangeDir(MOVE_RIGHT, i % 2 == 1 and self.keys[i + 1] and self.rows[i + 1] or nil)
        row:SetFocusChangeDir(MOVE_UP, self.keys[i - 2] and self.rows[i - 2]
            or (i % 2 == 1 and self.search or self.search_button))
        row:SetFocusChangeDir(MOVE_DOWN, self.keys[i + 2] and self.rows[i + 2] or self.done)
    end
    local last = self.rows[#self.keys] or self.search
    self.done:SetFocusChangeDir(MOVE_UP, last)
    self.done:SetFocusChangeDir(MOVE_LEFT, page < pages and self.next or (page > 1 and self.previous or nil))
    self.previous:SetFocusChangeDir(MOVE_RIGHT, page < pages and self.next or self.done)
    self.next:SetFocusChangeDir(MOVE_LEFT, page > 1 and self.previous or nil)
    self.next:SetFocusChangeDir(MOVE_RIGHT, self.done)
    self.previous:SetFocusChangeDir(MOVE_UP, last)
    self.next:SetFocusChangeDir(MOVE_UP, last)
    self.default_focus = first or self.search
    if focus_hidden or (page_changed and TheInput:ControllerAttached() and not self.search.editing) then
        self.default_focus:SetFocus()
    end
end

function FilterScreen:Close()
    if not self.closing then
        self.closing = true
        TheFrontEnd:PopScreen(self)
    end
end

function FilterScreen:OnDestroy()
    self.search:SetEditing(false)
    self.onclosed(self)
    FilterScreen._base.OnDestroy(self)
end

function FilterScreen:OnUpdate()
    local structure = self.structure
    if not ThePlayer or not structure:IsValid()
        or not structure.replica.container or not structure.replica.container:IsOpenedBy(ThePlayer) then
        self:Close()
    end
    return true
end

function FilterScreen:OnControl(control, down)
    if FilterScreen._base.OnControl(self, control, down) then return true end
    if control == CONTROL_CANCEL and not down then
        if self.search.editing then self.search:SetEditing(false) else self:Close() end
        return true
    end
end

return FilterScreen
