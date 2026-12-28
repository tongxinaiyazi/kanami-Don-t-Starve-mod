local M={}
local KEY="KLBQ_STRING"
local crystal_recipes={
    klbq_ammo_doom={bit=1,product="klbq_ammo_doom"},
    klbq_crystal_opalpreciousgem={bit=2,product="opalpreciousgem"},
    klbq_resource_bablo_crystal={bit=4,product="klbq_resource_bablo_crystal"},
}
local crystal_tags={"klbq_crystal","prototyper"}
local crystal_exclude_tags={"INLIMBO"}

local function IsLivingKanami(inst)
    if inst==nil or inst.prefab~="klbq_kanami" or not inst:IsValid()
        or not inst:HasTag("klbq_kanami") or inst:HasTag("playerghost") then return false end
    local health=inst.components.health
    return health==nil or not health:IsDead()
end

local function HasBuilt(inst, recipe_bit)
    local built=inst._klbq_crystal_built
    return recipe_bit~=nil and built~=nil and math.floor(built:value()/recipe_bit)%2==1
end

local function HasWorkingCrystal(inst)
    local pos=inst:GetPosition()
    for _, crystal in ipairs(TheSim:FindEntities(pos.x,pos.y,pos.z,TUNING.RESEARCH_MACHINE_DIST,
        crystal_tags,crystal_exclude_tags)) do
        local prototyper=crystal.components.prototyper
        if crystal:IsValid() and prototyper~=nil and prototyper:CanUsePrototyper(inst) then return true end
    end
    return false
end

function M.IsCrystalRecipe(recipe)
    return recipe~=nil and crystal_recipes[recipe.name]~=nil
end

function M.HasMasteredRecipe(inst, recipe)
    local mastery=recipe~=nil and crystal_recipes[recipe.name] or nil
    return mastery~=nil and IsLivingKanami(inst) and inst._klbq_memory_sequence~=nil
        and inst._klbq_memory_sequence:value() and HasBuilt(inst,mastery.bit)
end

-- Crystal unlocks are saved separately from the ordinary crafting history.
function M.AppendMasteredCrystalRecipes(inst, names)
    for name, mastery in pairs(crystal_recipes) do
        if HasBuilt(inst, mastery.bit) and GetValidRecipe(name) ~= nil then
            names[#names+1]=name
        end
    end
end

function M.CanBuild(recipe, inst)
    -- Native Builder:DoBuild calls this before clearing buffered builds or consuming ingredients.
    return M.HasMasteredRecipe(inst,recipe) or (IsLivingKanami(inst) and HasWorkingCrystal(inst))
end

function M.RecordCrystalBuild(inst, data)
    local recipe=data~=nil and data.recipe or nil
    local mastery=recipe~=nil and crystal_recipes[recipe.name] or nil
    -- Gem Core temporarily changes recipe.product while the native builder emits builditem.
    if mastery~=nil and data.item~=nil and data.item.prefab==mastery.product
        and inst._klbq_crystal_built~=nil and not HasBuilt(inst,mastery.bit)
        and IsLivingKanami(inst) and HasWorkingCrystal(inst) then
        local built=inst._klbq_crystal_built
        built:set(built:value()+mastery.bit)
        inst:PushEvent("unlockrecipe")
    end
end

local function DefaultZero(tree)
    if type(tree)=="table" and tree[KEY]==nil then tree[KEY]=0 end
end

function M.Install(env)
    local G=env.GLOBAL
    local TechTree=require("techtree")
    local found=false
    for _,key in ipairs(TechTree.AVAILABLE_TECH) do if key==KEY then found=true;break end end
    if not found then table.insert(TechTree.AVAILABLE_TECH,KEY) end
    -- Current native builder/classified code also supports lowercase fallbacks.
    -- Fill the exported caches so the new tree follows their normal fast path.
    for cache,suffix in pairs({AVAILABLE_TECH_BONUS="_bonus",AVAILABLE_TECH_TEMPBONUS="_tempbonus",
        AVAILABLE_TECH_BONUS_CLASSIFIED="bonus",AVAILABLE_TECH_TEMPBONUS_CLASSIFIED="tempbonus",
        AVAILABLE_TECH_LEVEL_CLASSIFIED="level"}) do
        if TechTree[cache] then TechTree[cache][KEY]=string.lower(KEY)..suffix end
    end
    -- Recipe construction and player_classified registration use AVAILABLE_TECH
    -- dynamically. Backfill existing tables without changing their native levels.
    for _,tree in pairs(G.TECH) do DefaultZero(tree) end
    for _,tree in pairs(G.TUNING.PROTOTYPER_TREES) do DefaultZero(tree) end
    for _,recipe in pairs(G.AllRecipes) do DefaultZero(recipe.level) end
    G.TECH.KLBQ_STRING_ONE=G.TECH.KLBQ_STRING_ONE or TechTree.Create({KLBQ_STRING=1})
    G.TUNING.PROTOTYPER_TREES.KLBQ_STRING=G.TUNING.PROTOTYPER_TREES.KLBQ_STRING or TechTree.Create({KLBQ_STRING=1})
    G.STRINGS.UI.CRAFTING_STATION_FILTERS.KLBQ_STRING="精粹弦能"
    env.AddPrototyperDef("klbq_crystal",{
        icon_atlas="images/klbq_kanami_items.xml",icon_image="klbq_crystal.tex",
        is_crafting_station=true,filter_text=G.STRINGS.UI.CRAFTING_STATION_FILTERS.KLBQ_STRING,
    })
    return G.TECH.KLBQ_STRING_ONE
end

return M
