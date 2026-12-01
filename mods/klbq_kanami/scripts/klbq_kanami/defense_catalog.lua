local Creatures = require("klbq_kanami/defense_catalog_data")

local M = {}
local Keys = {}
for prefab in pairs(Creatures) do
    Keys[#Keys + 1] = prefab
end
table.sort(Keys)

function M.Keys()
    return Keys
end

local function LiveName(prefab)
    local names = STRINGS and STRINGS.NAMES
    local name = names and names[prefab:upper()]
    return type(name) == "string" and name ~= "" and name or nil
end

function M.Name(prefab)
    local data = Creatures[prefab]
    local localized = data and data[4] and LiveName(data[4]) or LiveName(prefab)
    if localized ~= nil then return localized end
    if data == nil then return prefab end

    local language = LOC and LANGUAGE and LOC.GetLanguage()
    if language ~= nil and (language == LANGUAGE.CHINESE_S
        or language == LANGUAGE.CHINESE_S_RAIL or language == LANGUAGE.CHINESE_T) then
        return data[2]
    end
    return data[1]
end

local SEARCH_FOLD = {
    ["ā"] = "a", ["á"] = "a", ["ǎ"] = "a", ["à"] = "a",
    ["ē"] = "e", ["é"] = "e", ["ě"] = "e", ["è"] = "e",
    ["ī"] = "i", ["í"] = "i", ["ǐ"] = "i", ["ì"] = "i",
    ["ō"] = "o", ["ó"] = "o", ["ǒ"] = "o", ["ò"] = "o",
    ["ū"] = "u", ["ú"] = "u", ["ǔ"] = "u", ["ù"] = "u",
    ["ǖ"] = "v", ["ǘ"] = "v", ["ǚ"] = "v", ["ǜ"] = "v", ["ü"] = "v", ["Ü"] = "v",
    ["’"] = "", ["　"] = "", ["（"] = "", ["）"] = "", ["！"] = "", ["·"] = "",
}

local function Normalize(value)
    value = value:lower():gsub("[%s%p]", "")
    return (value:gsub("[^\128-\191][\128-\191]+", SEARCH_FOLD))
end

local function Contains(value, query)
    return Normalize(value):find(query, 1, true) ~= nil
end

function M.Match(prefab, query)
    local needle = Normalize(query)
    if needle == "" then return query:gsub("[%s]", ""):gsub("　", "") == "" end
    if Contains(prefab, needle) then return true end

    local entry = Creatures[prefab]
    if entry ~= nil and (Contains(entry[1], needle) or Contains(entry[2], needle) or Contains(entry[3], needle)) then
        return true
    end
    return Contains(M.Name(prefab), needle)
end

return M
