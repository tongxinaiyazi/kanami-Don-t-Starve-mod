-- Character crafting and shared resource acquisition. Install after technology.
local M={}
local Technology=require("klbq_kanami/technology")
function M.Install(env)
    local G=env.GLOBAL
    local Ingredient=G.Ingredient
    local TECH=G.TECH
    local resource_atlas="images/klbq_resources_items.xml"
    local half_atlas="images/klbq_terminal_halves.xml"
    local function Resource(key,count)
        return Ingredient("klbq_resource_"..key,count,resource_atlas)
    end
    local function Recipe(name,ingredients,tech,num,filters,extra)
        local config={numtogive=num or 1,builder_tag="klbq_kanami",
            atlas="images/klbq_kanami_items.xml",image=name..".tex"}
        for k,v in pairs(extra or {}) do config[k]=v end
        env.AddRecipe2(name,ingredients,tech,config,filters)
    end
    local function CrystalRecipe(name,ingredients,filters,extra)
        local config=extra or {}
        config.nounlock=true
        config.station_tag="klbq_crystal"
        config.canbuild=Technology.CanBuild
        Recipe(name,ingredients,TECH.KLBQ_STRING_ONE,1,filters,config)
    end
    Recipe("klbq_resource_base_string",{Ingredient("rocks",4),Ingredient("nitre",2)},TECH.SCIENCE_ONE,8,{"CHARACTER","REFINE"},{atlas=resource_atlas})
    Recipe("klbq_resource_tracing_plate",{Ingredient("goldnugget",2),Ingredient("papyrus",1),Ingredient("transistor",1)},TECH.SCIENCE_TWO,1,{"CHARACTER","REFINE"},{atlas=resource_atlas})
    Recipe("klbq_resource_topology_ring",{Ingredient("thulecite",2),Ingredient("nightmarefuel",2)},TECH.SCIENCE_TWO,2,{"CHARACTER","REFINE"},{atlas=resource_atlas})
    Recipe("klbq_finale",{Ingredient("redgem",1),Ingredient("goldnugget",4),Ingredient("boards",2),Ingredient("gears",1),Resource("base_string",4)},TECH.SCIENCE_TWO,1,{"CHARACTER","WEAPONS"})
    Recipe("klbq_ammo_heart",{Ingredient("rocks",4),Ingredient("flint",2),Ingredient("nitre",1)},TECH.SCIENCE_ONE,20,{"CHARACTER","WEAPONS"})
    Recipe("klbq_ammo_fate",{Resource("topology_ring",2),Ingredient("nitre",2)},TECH.SCIENCE_TWO,20,{"CHARACTER","WEAPONS"})
    CrystalRecipe("klbq_ammo_doom",{Ingredient("purebrilliance",2),Ingredient("horrorfuel",2),
        Ingredient("nightmarefuel",6),Ingredient("opalpreciousgem",1)},{"CHARACTER","WEAPONS"})
    CrystalRecipe("klbq_crystal_opalpreciousgem",{Ingredient("yellowgem",1),Ingredient("orangegem",1),
        Ingredient("greengem",1),Ingredient("purplegem",1),Ingredient("redgem",1),Ingredient("bluegem",1)},
        {"CHARACTER","REFINE"},{product="opalpreciousgem",image="opalpreciousgem.tex",atlas=false,no_deconstruction=true})
    CrystalRecipe("klbq_resource_bablo_crystal",{Ingredient("opalpreciousgem",5)},
        {"CHARACTER","REFINE"},{atlas=resource_atlas,no_deconstruction=true})
    Recipe("klbq_resource_terminal_kanami",{Ingredient("klbq_terminal_left",1,half_atlas),
        Ingredient("klbq_terminal_right",1,half_atlas)},TECH.NONE,1,{"CHARACTER","REFINE"},
        {atlas=resource_atlas,no_deconstruction=true})
    Recipe("klbq_crystal",{Resource("terminal_kanami",1),Resource("topology_ring",2),Ingredient("moonrocknugget",12),Ingredient("gears",2)},TECH.SCIENCE_TWO,1,{"CHARACTER","PROTOTYPERS"})
    Recipe("klbq_vault",{Ingredient("boards",50),Resource("base_string",50)},TECH.SCIENCE_TWO,1,
        {"CHARACTER","CONTAINERS","STRUCTURES"},{atlas="images/klbq_vault.xml",placer="klbq_vault_placer",no_deconstruction=true})
    Recipe("klbq_singularity",{Ingredient("silk",6),Ingredient("goldnugget",2),Ingredient("rope",2),Resource("base_string",4)},TECH.SCIENCE_ONE,1,{"CHARACTER","CONTAINERS"})
    Recipe("klbq_blade",{Ingredient("flint",6),Ingredient("twigs",2),Ingredient("rope",2)},TECH.SCIENCE_ONE,1,{"CHARACTER","WEAPONS"})
    Recipe("klbq_crossbow",{Ingredient("boards",2),Ingredient("silk",4),Ingredient("goldnugget",2),Resource("base_string",4)},TECH.SCIENCE_TWO,1,{"CHARACTER","WEAPONS"})
    Recipe("klbq_requiem",{Ingredient("flint",8),Ingredient("boards",2),Ingredient("goldnugget",2),Ingredient("rope",2),Resource("base_string",6)},TECH.SCIENCE_ONE,1,{"CHARACTER","WEAPONS"})
    Recipe("klbq_imprint_tool",{Resource("tracing_plate",1),Resource("base_string",4),Ingredient("goldnugget",2),Ingredient("rope",2)},TECH.SCIENCE_TWO,1,{"CHARACTER","TOOLS"})
    Recipe("klbq_region_score",{Resource("topology_ring",2),Resource("tracing_plate",1)},TECH.SCIENCE_TWO,1,
        {"CHARACTER","TOOLS"},{atlas="images/klbq_region_score.xml"})
    local defense_atlas="images/klbq_defense_items.xml"
    Recipe("klbq_meow_turret",{Ingredient("purplegem",3),Ingredient("redgem",2),Ingredient("thulecite",3),
        Ingredient("gears",1),Resource("base_string",8)},TECH.SCIENCE_TWO,1,
        {"CHARACTER","STRUCTURES"},{atlas=defense_atlas,placer="klbq_meow_turret_placer"})
    Recipe("klbq_bulletproof_window",{Ingredient("redgem",4),Ingredient("yellowgem",2),Ingredient("thulecite",4),
        Ingredient("cutstone",3),Resource("base_string",8)},TECH.SCIENCE_TWO,1,
        {"CHARACTER","STRUCTURES"},{atlas=defense_atlas,placer="klbq_bulletproof_window_placer"})
    Recipe("klbq_thermal_amulet",{Ingredient("heatrock",1),Ingredient("redgem",1),Ingredient("bluegem",1),
        Ingredient("goldnugget",4),Resource("base_string",4)},TECH.SCIENCE_TWO,1,
        {"CHARACTER","WINTER","SUMMER"},{atlas="images/klbq_thermal_amulet.xml"})
    Recipe("klbq_string_armor",{Ingredient("bluegem",3),Ingredient("purplegem",1),Ingredient("thulecite",2),
        Ingredient("silk",4),Resource("base_string",4)},TECH.SCIENCE_TWO,1,
        {"CHARACTER","ARMOUR"},{atlas=defense_atlas})
    Recipe("turf_klbq_imprint",{Resource("tracing_plate",2),Ingredient("cutstone",2),Ingredient("thulecite",1)},TECH.SCIENCE_TWO,2,
        {"CHARACTER","DECOR"},{atlas="images/turf_klbq_imprint.xml"})
    Recipe("klbq_resource_memory_sequence",{Resource("topology_ring",2),Ingredient("dreadstone",2),Resource("tracing_plate",1),
        Ingredient("purplegem",1)},TECH.SCIENCE_TWO,1,{"CHARACTER","REFINE"},{atlas=resource_atlas})
    Recipe("klbq_farm_bed",{Ingredient("cutstone",2),Ingredient("poop",4),Ingredient("cutgrass",6),
        Resource("tracing_plate",1),Resource("base_string",8)},
        TECH.SCIENCE_TWO,1,{"CHARACTER","GARDENING","STRUCTURES"},{atlas="images/klbq_farm_bed.xml",
        placer="klbq_farm_bed_placer", no_deconstruction=true,
        overridecandeployrecipeatpointfn=function(pt,_,rot,builder)
            return require("klbq_kanami/farm_bed").CanPlace(pt,rot,builder)
        end,
        canbuild=function(...) return require("klbq_kanami/farm_bed").CanBuild(...) end})
end
return M
