local Image = require("widgets/image")
local ImageButton = require("widgets/imagebutton")
local Text = require("widgets/text")
local TextEdit = require("widgets/textedit")
local ATLAS, SQUARE = "images/global.xml", "square.tex"
local INK = {0.95, 0.92, 0.84, 1}
local MUTED = {0.71, 0.68, 0.61, 1}
local PAPER = {0.12, 0.10, 0.09, 1}
local GOLD = {0.84, 0.69, 0.46, 1}
local ROW = {0.20, 0.17, 0.14, 1}
local MARKED = {0.25, 0.33, 0.25, 1}

local function Rect(parent, w, h, x, y, colour)
    local image = parent:AddChild(Image(ATLAS, SQUARE))
    image:SetSize(w, h)
    image:SetPosition(x, y)
    image:SetTint(unpack(colour))
    image:SetClickable(false)
    return image
end

local function Label(parent, size, x, y, value, colour)
    local text = parent:AddChild(Text(NEWFONT, size, value, colour))
    text:SetPosition(x, y)
    text:SetClickable(false)
    return text
end

local function Button(parent, w, h, x, y, label, callback)
    local button = parent:AddChild(ImageButton(ATLAS, SQUARE, SQUARE, SQUARE, SQUARE, SQUARE))
    button.scale_on_focus = false
    button.move_on_click = false
    button:ForceImageSize(w, h)
    button:SetPosition(x, y)
    button:SetFont(NEWFONT)
    button:SetTextSize(25)
    button:SetText(label)
    button:SetTextColour(INK)
    button:SetTextFocusColour(INK)
    button:SetTextDisabledColour(MUTED)
    button:SetTextSelectedColour(PAPER)
    button:SetImageNormalColour(ROW)
    button:SetImageFocusColour(0.38, 0.30, 0.21, 1)
    button:SetImageDisabledColour(0.16, 0.14, 0.12, 1)
    button:SetImageSelectedColour(GOLD)
    button:SetOnClick(callback)
    return button
end

local function SearchBox(panel, w, x, y, prompt)
    local search_background = Rect(panel, w, 42, x, y, ROW)
    local search = panel:AddChild(TextEdit(NEWFONT, 25, "", INK))
    search:SetPosition(x, y)
    search:SetRegionSize(w - 32, 42)
    search:SetHAlign(ANCHOR_LEFT)
    search:SetTextLengthLimit(48)
    search:EnableScrollEditWindow(true)
    search:SetForceEdit(true)
    search:SetIdleTextColour(INK)
    search:SetEditTextColour(INK)
    search:SetEditCursorColour(GOLD)
    search:SetTextPrompt(prompt, MUTED)
    search.prompt:SetClickable(false)
    search.idle_tint = ROW
    search.hover_tint = {0.30, 0.25, 0.19, 1}
    search.selected_tint = {0.38, 0.30, 0.21, 1}
    search:SetFocusedImage(search_background, ATLAS, SQUARE, SQUARE, SQUARE)
    return search
end

return {Rect=Rect, Label=Label, Button=Button, SearchBox=SearchBox, INK=INK, MUTED=MUTED, PAPER=PAPER, GOLD=GOLD, ROW=ROW, MARKED=MARKED}
