local M={}
local data=require("klbq_kanami/search_data")
local sounds={}
local utf8char="[%z\1-\127\194-\244][\128-\191]*"
for sound,chars in pairs(data.sounds) do
    for char in chars:gmatch(utf8char) do sounds[char]=sound end
end
function M.Query(s)
    return (s:lower():gsub("ü","v"):gsub("[%s_%-]",""))
end
local function keys(name)
    local full,short={},{}
    for char in name:gmatch(utf8char) do
        local sound=sounds[char]
        if sound then
            full[#full+1]=sound
            short[#short+1]=sound:sub(1,1)
        end
    end
    return M.Query(name).." "..table.concat(full).." "..table.concat(short)
end
local cache={}
function M.Key(id,name)
    local entry=cache[id]
    if not entry or entry.name~=name then
        entry={name=name,key=M.Query(id).." "..keys(name).." "..keys(data.aliases[id] or "")}
        cache[id]=entry
    end
    return entry.key
end
return M
