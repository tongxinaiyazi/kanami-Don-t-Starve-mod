local Screen = require("widgets/screen")
local Image = require("widgets/image")
local Text = require("widgets/text")
local Templates = require("widgets/redux/templates")
local Popup = require("screens/popupdialog")
local Layouts = require("klbq_kanami/farm_bed_layouts")

local function Label(parent, size, message, x, y)
    local label = parent:AddChild(Text(BODYTEXTFONT, size, message))
    label:SetPosition(x, y)
    return label
end

local function Square(parent, size, x, y)
    local image = parent:AddChild(Image("images/global.xml", "square.tex"))
    image:SetSize(size, size)
    image:SetPosition(x, y)
    image:SetClickable(false)
    return image
end

local LayoutScreen = Class(Screen, function(self, layout, count, message, submit)
    Screen._ctor(self, "KanamiFarmBedLayout")
    self.current, self.selected = layout, layout
    self.layouts = {}
    local root = self:AddChild(Templates.ScreenRoot())
    root:AddChild(Templates.BackgroundTint())
    local panel = root:AddChild(Templates.CurlyWindow(620, 375, "弦能栽培床"))
    Label(panel, 24, string.format("当前 %s · 已占用 %d/%d", Layouts[layout].name, count, #Layouts[layout].points), 0, 112)
    self.detail = Label(panel, 22, "", 0, -93)
    Label(panel, 21, message or "", 0, -123)

    local function Send()
        local selected = self.selected
        self:Close()
        submit(selected)
    end
    self.confirm = panel:AddChild(Templates.StandardButton(function()
        if count == 0 then Send(); return end
        local dialog
        dialog = Popup("切换种植布局", string.format("将铲除当前 %d 个占用位里的作物、根和杂草。\n掉落物会留在地上，水肥保留。", count), {
            { text = "确认切换", cb = function() dialog:Close(); Send() end },
            { text = "取消", cb = function() dialog:Close() end },
        })
        TheFrontEnd:PushScreen(dialog)
    end, "确认切换", { 148, 43 }))
    self.confirm:SetPosition(87, -154)
    self.cancel = panel:AddChild(Templates.StandardButton(function() self:Close() end, "关闭", { 148, 43 }))
    self.cancel:SetPosition(-87, -154)
    self.cancel:SetFocusChangeDir(MOVE_RIGHT, self.confirm)
    self.confirm:SetFocusChangeDir(MOVE_LEFT, self.cancel)

    for i, data in ipairs(Layouts) do
        local x = (i - 2) * 172
        local background = Square(panel, 94, x, 37)
        local points = {}
        for j, point in ipairs(data.points) do
            points[j] = Square(panel, 10, x + point[1] * 20, 37 - point[2] * 20)
        end
        local button = panel:AddChild(Templates.StandardButton(function() self:Select(i) end, data.name, { 150, 42 }))
        button:SetPosition(x, -38)
        button:SetFocusChangeDir(MOVE_DOWN, self.cancel)
        self.layouts[i] = { button = button, background = background, points = points }
        if i > 1 then
            self.layouts[i-1].button:SetFocusChangeDir(MOVE_RIGHT, button)
            button:SetFocusChangeDir(MOVE_LEFT, self.layouts[i-1].button)
        end
    end
    self.cancel:SetFocusChangeDir(MOVE_UP, self.layouts[layout].button)
    self.confirm:SetFocusChangeDir(MOVE_UP, self.layouts[layout].button)
    self.default_focus = self.layouts[layout].button
    self:Select(layout)
end)

function LayoutScreen:Select(layout)
    self.selected = layout
    for i, option in ipairs(self.layouts) do
        if i == layout then
            option.background:SetTint(.17, .30, .29, 1)
            for _, point in ipairs(option.points) do point:SetTint(.67, .95, .84, 1) end
        else
            option.background:SetTint(.25, .21, .17, 1)
            for _, point in ipairs(option.points) do point:SetTint(.86, .77, .62, 1) end
        end
    end
    local data = Layouts[layout]
    self.detail:SetString(string.format("%s · %d 坑", data.detail, #data.points))
    if layout == self.current then self.confirm:Disable() else self.confirm:Enable() end
end

function LayoutScreen:Close()
    TheFrontEnd:PopScreen(self)
end

function LayoutScreen:OnControl(control, down)
    if LayoutScreen._base.OnControl(self, control, down) then return true end
    if control == CONTROL_CANCEL and not down then self:Close(); return true end
end

return LayoutScreen
