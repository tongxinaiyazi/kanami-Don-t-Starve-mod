local square, ring, staggered = {}, {}, {}
local spacing = 1.25
for row = -1, 1 do
    for column = -1, 1 do
        local point = { column * spacing, row * spacing }
        square[#square + 1] = point
        if row ~= 0 or column ~= 0 then ring[#ring + 1] = point end
    end
end

-- Rotate the hexagonal grid to leave room on all four sides of the tile.
local diagonal = math.sqrt(.5)
for row = -1, 1 do
    local columns = row == 0 and 4 or 3
    local z = row * spacing * math.sqrt(3) / 2
    for column = 1, columns do
        local x = (column - (columns + 1) / 2) * spacing
        staggered[#staggered + 1] = { (x - z) * diagonal, (x + z) * diagonal }
    end
end

return {
    { name = "标准九坑", detail = "3×3 方阵", points = square },
    { name = "留中八坑", detail = "3×3，中间留空", points = ring },
    { name = "错列十坑", detail = "3–4–3 蜂窝排列", points = staggered },
}
