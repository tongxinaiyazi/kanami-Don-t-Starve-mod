"""Exercise the memory sequence against the installed game's recipe and Archive rules."""
import sys
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'mods/klbq_kanami/scripts'
sys.path.insert(0, str(ROOT / 'tools/python-deps'))
from lupa.lua51 import LuaRuntime


class MidgameMemory(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        with zipfile.ZipFile(Path("E:/steam/steamapps/common/Don't Starve Together/data/databundles/scripts.zip")) as z:
            src = z.read('scripts/components/builder.lua').decode()
            replica = z.read('scripts/components/builder_replica.lua').decode()
            self.dispenser = z.read('scripts/prefabs/archive_lockbox.lua').decode()
            self.actions = z.read('scripts/actions.lua').decode()
            self.native_recipes = z.read('scripts/recipes.lua').decode().splitlines()
            self.modutil = z.read('scripts/modutil.lua').decode()
            self.metaclass = z.read('scripts/metaclass.lua').decode()
            self.sorting = z.read('scripts/crafting_sorting.lua').decode()
            self.util = z.read('scripts/util.lua').decode()
            self.native_filters = z.read('scripts/recipes_filter.lua').decode()
            widgetutil = z.read('scripts/widgets/widgetutil.lua').decode()
            self.crafting_widget = z.read('scripts/widgets/redux/craftingmenu_widget.lua').decode()
        self.lua.execute('''
            function noop() end
            table.contains=function(t,k) for _,v in ipairs(t) do if v==k then return true end end return false end
            TechTree={AVAILABLE_TECH={'SCIENCE','MAGIC'}, AVAILABLE_TECH_BONUS={},AVAILABLE_TECH_TEMPBONUS={},
                AVAILABLE_TECH_BONUS_CLASSIFIED={},AVAILABLE_TECH_TEMPBONUS_CLASSIFIED={}}
            GetTime=function() return 0 end
            TUNING={HUNGRY_BUILDER_RESET_TIME=10};TheWorld={ismastersim=true};TECH={SCIENCE_TWO={SCIENCE=2}}
            recipes={}
            AllRecipes=recipes
            function Recipe(name, science, magic)
                local recipe={name=name,product=name,level={SCIENCE=science,MAGIC=magic or 0}};recipes[name]=recipe;return recipe
            end
            function GetValidRecipe(name) return recipes[name] end
            function IsRecipeValid(name) return recipes[name]~=nil end
            function Net(v)return {set=function(s,x)s.v=x end,value=function(s)return s.v end,v=v}end
            function Player(name)
                local p={prefab=name,components={},replica={},events={},
                    _klbq_memory_sequence=Net(false),_klbq_crystal_built=Net(0)}
                p.IsValid=function()return true end
                p.HasTag=function(s,t)return t==name end
                p.ListenForEvent=function(s,k,f)s.events[k]=f end
                p.PushEvent=function(s,k,data) if s.events[k] then s.events[k](s,data) end end
                p.GetPosition=function(s) return {x=s.x or 0,y=0,z=0} end
                local b=setmetatable({inst=p,recipes={},station_recipes={},science_bonus=0,magic_bonus=0}, {__index=RealBuilder})
                b.AddRecipe=function(s,r)table.insert(s.recipes,r)end
                b.GetTempTechBonuses=noop
                p.components.builder=b
                p.replica.builder=setmetatable({inst=p}, {__index=RealReplica})
                local classified_recipes=setmetatable({}, {__index=function(t,key)
                    if recipes[key] == nil then return end
                    local known=Net(false);rawset(t,key,known);return known
                end})
                p.replica.builder.classified={isfreebuildmode=Net(false),sciencebonus=Net(0),magicbonus=Net(0),
                    current_prototyper=Net(nil),recipes=classified_recipes}
                p.OnSave=function(_,data) data.builder=b:OnSave() end
                p.OnLoad=function(_,data) if data.builder~=nil then b:OnLoad(data.builder) end end
                if name=='klbq_kanami' then prefabinit.klbq_kanami(p) end
                return p,b
            end
            prefabinit={}
            postconstruct={}
            modrpc={};clientrpc={};sent={}
            STRINGS={NAMES={},RECIPE_DESC={},CHARACTERS={GENERIC={DESCRIBE={}}}}
            Action=function(t)return t end;ActionHandler=function()end
            api={GLOBAL=_G,AddAction=function(a)use=a end,AddStategraphActionHandler=noop,
                AddPrefabPostInit=function(n,fn)prefabinit[n]=fn end,AddPlayerPostInit=noop,
                AddClassPostConstruct=function(n,fn)postconstruct[n]=fn end,
                AddModRPCHandler=function(_,name,fn)modrpc[name]=fn end,
                AddClientModRPCHandler=function(_,name,fn)clientrpc[name]=fn end,
                GetModRPC=function(_,name)return name end,GetClientModRPC=function(_,name)return name end,
                SendModRPCToServer=function(name) requested=name end,
                SendModRPCToClient=function(name,userid,inst,payload)
                    sent[#sent+1]={name=name,userid=userid,inst=inst,payload=payload}
                end}
        ''')
        self.lua.execute('RealBuilder={}; local Builder=RealBuilder; '
                         + src[src.index('function Builder:OnSave'):src.index('function Builder:IsBuildBuffered')]
                         + src[src.index('function Builder:KnowsRecipe'):src.index('function Builder:HasIngredients')])
        self.lua.execute('RealReplica={}; local Builder=RealReplica; '
                         + replica[replica.index('function Builder:GetCurrentPrototyper'):replica.index('function Builder:SetRecipeCraftingLimit')]
                         + replica[replica.index('function Builder:KnowsRecipe'):replica.index('function Builder:HasIngredients')]
                         + replica[replica.index('function Builder:CanLearn'):replica.index('function Builder:CanBuildAtPoint')])
        self.lua.execute(widgetutil[widgetutil.index('function CanPrototypeRecipe'):
                                    widgetutil.index('local function BuilderCanAccessIngredientRecipe')])
        self.lua.execute('local Builder=RealBuilder; '
                         + src[src.index('local function GiveOrDropItem'):src.index('function Builder:KnowsRecipe')]
                         + src[src.index('function Builder:CanLearn'):src.index('function Builder:LongUpdate')]
                         + src[src.index('function Builder:MakeRecipeFromMenu'):src.index('function Builder:MakeRecipeAtPoint')])
        module = SCRIPTS / 'klbq_kanami/midgame.lua'
        self.assertTrue(module.exists(), 'memory sequence use and portable science are missing')
        self.lua.execute('package.preload["klbq_kanami/bag"]=function() '
                         + (SCRIPTS / 'klbq_kanami/bag.lua').read_text(encoding='utf-8-sig') + ' end')
        self.lua.execute('package.preload["klbq_kanami/technology"]=function() '
                         + (SCRIPTS / 'klbq_kanami/technology.lua').read_text(encoding='utf-8-sig') + ' end')
        self.lua.globals().midgame = self.lua.execute(module.read_text(encoding='utf-8-sig'))
        self.lua.execute('''
            midgame.Install(api)
            p,b=Player('klbq_kanami')
            boards=Recipe('boards',2);postgame=Recipe('postgame',3);magic=Recipe('magic',0,1)
            separate=Recipe('machine',2);separate.station_tag='workshop'
            exclusive=Recipe('limited',2);exclusive.nounlock=true
            learned=Recipe('learned',3);b:AddRecipe('learned')
            item={prefab='klbq_resource_memory_sequence',components={},replica={},count=2}
            item.IsValid=function()return item.count>0 end
            item.components.inventoryitem={GetGrandOwner=function()return item.owner end,
                RemoveFromOwner=function()return {Remove=function()item.count=item.count-1 end} end}
            item.replica.inventoryitem={IsGrandOwner=function(_,who)return item.owner==who end}
            item.owner=p
            function Use(who)return use.fn({doer=who,invobject=item})end
        ''')

    def test_uses_once_retains_native_learned_recipes_and_excludes_separate_stations(self):
        self.assertFalse(self.lua.eval('b:KnowsRecipe(boards)'))
        self.assertTrue(self.lua.eval('Use(p)'))
        self.assertFalse(self.lua.eval('Use(p)'))
        self.assertEqual(self.lua.eval('item.count'), 1)
        for recipe in ('boards', 'learned'):
            self.assertTrue(self.lua.eval(f'b:KnowsRecipe({recipe})'))
        for recipe in ('postgame', 'magic', 'separate', 'exclusive'):
            self.assertFalse(self.lua.eval(f'b:KnowsRecipe({recipe})'))
        self.lua.execute('b:AddRecipe("magic");saved={};p:OnSave(saved);q,qbuilder=Player("klbq_kanami");q:OnLoad(saved)')
        for recipe in ('boards', 'learned', 'magic'):
            self.assertTrue(self.lua.eval(f'qbuilder:KnowsRecipe({recipe})'))
        self.assertEqual(self.lua.eval('qbuilder.science_bonus'), 0)

    def test_remote_recipe_check_reads_replicated_flag_without_rewriting_the_recipe(self):
        self.lua.execute('p.components.builder=nil')
        self.assertFalse(self.lua.eval('p.replica.builder:KnowsRecipe(boards)'))
        self.lua.execute('p._klbq_memory_sequence:set(true)')
        self.assertTrue(self.lua.eval('p.replica.builder:KnowsRecipe(boards)'))
        self.assertFalse(self.lua.eval('p.replica.builder:KnowsRecipe(postgame)'))
        self.assertEqual(self.lua.eval('boards.level.SCIENCE'), 2)

    def test_remote_builder_created_after_prefab_postinit_can_remember_crystal_recipes(self):
        self.lua.execute('''
            TheWorld.ismastersim=false
            p.components.builder=nil
            p.replica.builder=nil
            prefabinit.klbq_kanami(p)
            local replica=setmetatable({inst=p}, {__index=RealReplica})
            postconstruct['components/builder_replica'](replica)
            p.replica.builder=replica
            Recipe('klbq_crystal_opalpreciousgem',0).level.MAGIC=1
            p._klbq_memory_sequence:set(true)
            p._klbq_crystal_built:set(2)
        ''')
        self.assertTrue(self.lua.eval("p.replica.builder:KnowsRecipe('klbq_crystal_opalpreciousgem')"))

    def test_other_characters_and_nonowned_items_cannot_be_consumed(self):
        self.lua.execute('other={prefab="wilson"};item.owner=other')
        self.assertFalse(self.lua.eval('Use(other)'))
        self.assertFalse(self.lua.eval('Use(p)'))
        self.assertEqual(self.lua.eval('item.count'), 2)

    def test_ancient_recipe_remembers_successful_builds_even_before_using_memory(self):
        self.install_crystal_recipes()
        self.lua.execute('''
            table.insert(TechTree.AVAILABLE_TECH, 'ANCIENT')
            TECH.NONE.ANCIENT=0
            TECH.ANCIENT_FOUR={ANCIENT=4, SCIENCE=0, MAGIC=0, KLBQ_STRING=0}
            Recipe2=AddRecipe2
        ''')
        self.lua.execute(next(line for line in self.native_recipes if line.startswith('Recipe2("ruinshat",')))
        self.lua.execute(next(line for line in self.native_recipes if line.startswith('Recipe2("armorruins",')))
        self.lua.execute('''
            local crown, armor = recipes.ruinshat, recipes.armorruins
            local altar={IsValid=function() return true end, PushEvent=noop,
                components={prototyper={trees=TECH.ANCIENT_FOUR}}}
            ValidateRecipeSkinRequest=noop
            b.ActivateCurrentResearchMachine=noop
            b.UnlockRecipe=noop -- The native implementation skips both nounlock recipes.
            b.MakeRecipe=function(self, recipe, _, _, _, onsuccess)
                if self:DoBuild(recipe.name) then onsuccess() end
            end
            b.inst.components.inventory.IsOpenedBy=function() return true end
            b.current_prototyper=altar
            b.accessible_tech_trees=TECH.ANCIENT_FOUR
            b.accessible_tech_trees_no_temp=TECH.ANCIENT_FOUR
            b:MakeRecipeFromMenu(crown)
            assert(p.product=='ruinshat' and not b:KnowsRecipe(crown), 'knowledge applied before using memory')
            spawnfails=true;b:MakeRecipeFromMenu(armor);spawnfails=false
            assert(Use(p))
            local builds=p.builds
            b.current_prototyper=nil
            b.accessible_tech_trees=TECH.NONE
            b.accessible_tech_trees_no_temp=TECH.NONE
            assert(b:KnowsRecipe(crown), 'successful native altar build was not remembered')
            assert(not b:KnowsRecipe(armor), 'another recipe at the same tech level was unlocked')
            b:MakeRecipeFromMenu(crown)
            assert(p.builds==builds+1 and p.product=='ruinshat', 'away from the altar the build did not run')
            local saved={};p:OnSave(saved)
            local reloaded, builder=Player('klbq_kanami');reloaded:OnLoad(saved)
            assert(builder:KnowsRecipe(crown) and not builder:KnowsRecipe(armor))
            reloaded.components.builder=nil
            assert(reloaded.replica.builder:KnowsRecipe('ruinshat') and not reloaded.replica.builder:KnowsRecipe(armor))
            local _,other=Player('wilson')
            other:OnLoad(saved.builder)
            assert(not other:KnowsRecipe(crown), 'the memory leaked into native reroll data')
        ''')

    def install_crystal_recipes(self):
        self.lua.globals().installrecipes = self.lua.execute((SCRIPTS / 'klbq_kanami/recipes.lua').read_text(encoding='utf-8-sig')).Install
        self.lua.execute('''
            TECH.NONE={SCIENCE=0,MAGIC=0,KLBQ_STRING=0}
            TECH.SCIENCE_ONE={SCIENCE=1,MAGIC=0}
            TECH.KLBQ_STRING_ONE={SCIENCE=0,MAGIC=0,KLBQ_STRING=1}
            TechTree.AVAILABLE_TECH[3]="KLBQ_STRING"
            TUNING.RESEARCH_MACHINE_DIST=4
            PREFAB_SKINS_SHOULD_NOT_SELECT={}
            function Ingredient(kind,count,atlas) return {type=kind,amount=count,atlas=atlas} end
            function AddRecipe2(name, ingredients, tech, config, filters)
                local recipe={name=name, level={ORPHANAGE=0},
                    product=name, ingredients=ingredients, filters=filters, numtogive=1}
                for key,value in pairs(tech) do recipe.level[key]=value end
                for key,value in pairs(config or {}) do recipe[key]=value end
                recipes[name]=recipe
            end
            local wilson=Recipe('transmute_opalpreciousgem',0);wilson.builder_skill='wilson_alchemy_6'
            installrecipes({GLOBAL=_G,AddRecipe2=AddRecipe2})
            station={x=0,components={prototyper={}}}
            station.components.prototyper.CanUsePrototyper=function() return not station.held end
            station.IsValid=function()return not station.removed end
            station.HasTag=function(_,tag) return tag=='prototyper' and not station.held end
            station.PushEvent=noop
            TheSim={FindEntities=function(self,x,y,z,radius,tags,exclude)
                assert(tags[1]=='klbq_crystal' and tags[2]=='prototyper' and exclude[1]=='INLIMBO')
                return not station.held and math.abs(x-station.x)<radius and {station} or {}
            end}
            function NativeBuildSetup(doer)
                local builder=doer.components.builder
                builder.buffered_builds={}
                builder.IsBuildBuffered=function(self,name) return self.buffered_builds[name] end
                builder.SetBuildBuffered=function(self,name,value) self.buffered_builds[name]=value or nil end
                builder.HasIngredients=function() return not doer.empty end
                builder.GetIngredients=noop
                builder.CheckIngredientsForMimic=noop
                builder.GetIngredientWetness=function()return 0 end
                builder.RemoveIngredients=function()doer.builds=(doer.builds or 0)+1 end
                doer.components.inventory={GiveItem=function(_,item)doer.product=item.prefab end}
            end
            ProfileStatsAdd=noop;NotifyPlayerProgress=noop
            SpawnPrefab=function(name)
                if not spawnfails then return {prefab=name,components={inventoryitem={}},OnBuilt=noop} end
            end
            NativeBuildSetup(p)
            doom=recipes.klbq_ammo_doom
            opal=recipes.klbq_crystal_opalpreciousgem
            bablo=recipes.klbq_resource_bablo_crystal
        ''')

    def test_station_tag_and_mod_structures_are_remembered_without_sharing_recipes(self):
        self.install_crystal_recipes()
        self.lua.execute('''
            table.insert(TechTree.AVAILABLE_TECH,'LUNARFORGING')
            TECH.NONE.LUNARFORGING=0
            TECH.LUNARFORGING_TWO={LUNARFORGING=2,SCIENCE=0,MAGIC=0,KLBQ_STRING=0}
            Recipe2=AddRecipe2
        ''')

        self.lua.execute(next(line for line in self.native_recipes if line.startswith('Recipe2("armor_lunarplant",')))
        self.lua.execute('''
            local armor=recipes.armor_lunarplant
            Recipe2('mod_crate',{},TECH.LUNARFORGING_TWO,{nounlock=true,placer='mod_crate_placer'})
            Recipe2('mod_machine_product',{},TECH.LUNARFORGING_TWO,{nounlock=true,manufactured=true})
            local crate, machine=recipes.mod_crate,recipes.mod_machine_product
            b.current_prototyper={IsValid=function() return true end, PushEvent=noop,
                components={prototyper={trees=TECH.LUNARFORGING_TWO}}}
            assert(Use(p))
            assert(b:DoBuild(armor.name));assert(b:KnowsRecipe(armor), 'lunar forge recipe was excluded')
            assert(not b:KnowsRecipe(crate), 'similar tech levels unlocked an unbuilt recipe')
            b:SetBuildBuffered(crate.name,true)
            assert(not b:KnowsRecipe(crate), 'buffering the recipe reserved it prematurely')
            local spawn=SpawnPrefab
            SpawnPrefab=function(name)
                if name~=crate.product then return spawn(name) end
                return {prefab=name,components={},Transform={SetPosition=noop,SetRotation=noop},
                    PushEvent=noop,OnBuilt=noop}
            end
            assert(b:DoBuild(crate.name,{Get=function() return 0,0,0 end}))
            assert(b:KnowsRecipe(crate), 'the mod structure was not remembered after placement')
            assert(b:DoBuild(machine.name))
            b.current_prototyper=nil
            p.replica.builder:RemoveRecipe(armor.name) -- native station cleanup on exit
            assert(p.replica.builder.classified.recipes[armor.name]:value(), 'station exit cleared the replicated memory')
            assert(not b:DoBuild(machine.name), 'native machine dependency was removed')
            local saved={};p:OnSave(saved)
            assert(saved.klbq_remembered_recipes[machine.name], 'the machine recipe was not recorded')
            local reloaded, builder=Player('klbq_kanami');reloaded:OnLoad(saved)
            assert(builder:KnowsRecipe(armor) and builder:KnowsRecipe(crate))
            reloaded.components.builder=nil
            assert(reloaded.replica.builder:KnowsRecipe(armor) and reloaded.replica.builder:KnowsRecipe(crate))
            local _,other=Player('wilson');other:OnLoad(saved.builder)
            assert(not other:KnowsRecipe(armor) and not other:KnowsRecipe(crate))
        ''')

    def test_legacy_ancient_memory_moves_to_general_recipe_history(self):
        self.lua.execute('''
            TECH.NONE={SCIENCE=0,MAGIC=0}
            local legacy=Recipe('ruinshat',0,4);legacy.nounlock=true
            p:OnLoad({klbq_memory_sequence=true,klbq_ancient_recipes=',ruinshat,'})
            assert(b:KnowsRecipe(legacy))
            local saved={};p:OnSave(saved)
            assert(saved.klbq_remembered_recipes.ruinshat and not saved.klbq_ancient_recipes)
            p.components.builder=nil
            assert(p.replica.builder:KnowsRecipe(legacy))
        ''')

    def install_native_recipe_filter(self):
        native = self.crafting_widget
        self.lua.execute('NativeCrafting={};local CraftingMenuWidget=NativeCrafting\n'
                         + native[native.index('local function IsRecipeValidForFilter'):
                                  native.index('function CraftingMenuWidget:UpdateEventButtonLayout')])
        self.lua.execute('''
            function FunctionOrValue(value) return type(value)=='function' and value() or value end
            function table.invert(values)
                local out={}
                for i,v in ipairs(values) do out[v]=i end
                return out
            end
            TheCraftingMenuProfile={GetFavorites=function()return {} end,GetFavoritesOrder=function()return {} end}
            STRINGS.UI={CRAFTING_FILTERS={}}
        ''')
        self.lua.execute('package.preload["klbq_resources/catalog"]=function() '
                         + (SCRIPTS / 'klbq_resources/catalog.lua').read_text(encoding='utf-8-sig') + ' end')
        self.lua.execute(self.native_filters)
        self.lua.execute('local env=api;local initprint=noop\n' +
                         self.modutil[self.modutil.index('env.AddRecipeFilter ='):self.modutil.index('env.AddRecipeToFilter =')])
        self.lua.execute(self.util[self.util.index('function shallowcopy('):self.util.index('function cleartable(')]
                         + self.util[self.util.index('function metaipairs('):self.util.index('function metarawset(')])
        self.lua.execute('package.preload.metaclass=function()\n' + self.metaclass + '\nend')
        self.lua.globals().SortTypes = self.lua.execute(self.sorting)
        self.lua.execute('''
            table.insert(CRAFTING_FILTERS.CHARACTER.recipes,'personal_item')
            CRAFTING_FILTERS.CHARACTER.default_sort_values=table.invert(CRAFTING_FILTERS.CHARACTER.recipes)
            function CraftingMenu(owner)
                ThePlayer=owner
                local hud={SetMainCharacter=function(self,who) self.owner=who end}
                postconstruct['screens/playerhud'](hud)
                hud:SetMainCharacter(owner)
                local menu=setmetatable({owner=hud.owner,current_filter_name='KLBQ_MEMORY',recipe_grid={},
                    UpdateFilterButtons=function()return false end,
                    crafting_hud={IsCraftingOpen=function()return false end,valid_recipes={}}},
                    {__index=NativeCrafting})
                menu.sort_class=SortTypes.DefaultSort(menu)
                menu.sort_modes={{class=menu.sort_class}}
                for name, recipe in pairs(recipes) do
                    menu.crafting_hud.valid_recipes[name]={recipe=recipe,meta={build_state='no_ingredients'}}
                end
                postconstruct['widgets/redux/craftingmenu_widget'](menu)
                return menu
            end
            function HasTile(menu,name)
                menu:ApplyFilters()
                for _,data in ipairs(menu.filtered_recipes) do if data.recipe.name==name then return true end end
                return false
            end
            TECH.NONE={SCIENCE=0,MAGIC=0}
            ruin=Recipe('ruinshat',0,4);ruin.nounlock=true
            sample=Recipe('station_test',0,4);sample.nounlock=true
            machine=Recipe('machine_test',0,4);machine.manufactured=true;machine.nounlock=true
            Recipe('personal_item',0);Recipe('armorwood',0)
        ''')

    def test_special_recipes_use_the_memory_item_icon_and_a_separate_kanami_filter(self):
        self.install_native_recipe_filter()
        self.lua.execute('''
            local count=#CRAFTING_FILTER_DEFS
            CraftingMenu(Player('wilson'))
            assert(#CRAFTING_FILTER_DEFS==count)
            p:OnLoad({klbq_memory_sequence=true,klbq_remembered_recipes={ruinshat=true,station_test=true,machine_test=true}})
            local menu=CraftingMenu(p)
            local filter=CRAFTING_FILTERS.KLBQ_MEMORY
            assert(not filter.custom_pos and #CRAFTING_FILTER_DEFS==count+1)
            for i,def in ipairs(CRAFTING_FILTER_DEFS) do
                if def==filter then assert(CRAFTING_FILTER_DEFS[i-1]==CRAFTING_FILTERS.CHARACTER) end
            end
            assert(STRINGS.UI.CRAFTING_FILTERS.KLBQ_MEMORY=='记忆序列')
            assert(filter.atlas=='images/klbq_resources_items.xml' and filter.image==item.prefab..'.tex')
            assert(filter.image_size>0 and filter.image_size<=54)
            assert(not HasTile(menu,'personal_item') and HasTile(menu,'ruinshat'))
            assert(HasTile(menu,'station_test') and not HasTile(menu,'machine_test'))
            assert(#filter.recipes==2 and CRAFTING_FILTERS.CHARACTER.default_sort_values.ruinshat==nil)
            local restricted=menu.crafting_hud.valid_recipes.ruinshat.meta
            restricted.hide_due_to_missing_skin=true
            assert(not HasTile(menu,'ruinshat'))
            local other=CraftingMenu(Player('wilson'))
            assert(filter.custom_pos and not HasTile(other,'ruinshat'))
            assert(HasTile(CraftingMenu(p),'ruinshat') and #CRAFTING_FILTER_DEFS==count+1)
            assert(not HasTile(CraftingMenu(Player('klbq_kanami')),'ruinshat'))
        ''')

    def test_filter_updates_on_use_and_only_includes_mastered_crystals(self):
        self.install_crystal_recipes()
        self.install_native_recipe_filter()
        self.lua.execute('''
            p:OnLoad({klbq_ancient_recipes='ruinshat',klbq_crystal_built=2})
            local menu=CraftingMenu(p)
            assert(not HasTile(menu,'ruinshat') and not HasTile(menu,opal.name))
            assert(Use(p) and menu:UpdateFilterButtons())
            assert(HasTile(menu,'ruinshat') and HasTile(menu,opal.name) and not HasTile(menu,doom.name))
            p._klbq_crystal_built:set(3)
            assert(menu:UpdateFilterButtons() and HasTile(menu,doom.name))
            assert(not HasTile(menu,bablo.name) and not menu:UpdateFilterButtons())
        ''')

    def test_memory_filter_excludes_ordinary_recipes_on_load_and_sync(self):
        self.install_crystal_recipes()
        self.install_native_recipe_filter()
        self.lua.execute('''
            TECH.ANCIENT_TWO={ANCIENT=2}
            TECH.ANCIENT_FOUR={ANCIENT=4}
            TECH.LUNARFORGING_TWO={LUNARFORGING=2}
            Recipe2=AddRecipe2
        ''')
        for name in ('axe', 'pickaxe', 'goldenaxe', 'armorwood', 'boards', 'thulecite', 'ruinshat', 'armor_lunarplant'):
            self.lua.execute(next(line for line in self.native_recipes if line.startswith(f'Recipe2("{name}",')))
        self.lua.execute('''
            local history={axe=true,pickaxe=true,goldenaxe=true,armorwood=true,boards=true,
                thulecite=true,ruinshat=true,armor_lunarplant=true,mod_station=true,mod_plain=true}
            Recipe('mod_station',0).nounlock=true
            Recipe('mod_plain',0)
            CRAFTING_FILTERS.MOD_TOOLS={name='MOD_TOOLS',default_sort_values={mod_station=1}}
            CRAFTING_FILTERS.FAVORITES.default_sort_values=function() return {thulecite=1} end
            p:OnLoad({klbq_memory_sequence=true,klbq_remembered_recipes=history})
            local function check()
                local m=CraftingMenu(p)
                for _,name in ipairs({'axe','pickaxe','goldenaxe','boards','armorwood','personal_item','mod_plain'}) do
                    assert(not HasTile(m,name),name..' duplicated in KLBQ_MEMORY')
                end
                for _,name in ipairs({'thulecite','ruinshat','armor_lunarplant','mod_station'}) do
                    assert(HasTile(m,name),name..' missing from KLBQ_MEMORY')
                end
                m.current_filter_name='CHARACTER'
                assert(HasTile(m,'personal_item'))
                for name in pairs(history) do assert(not HasTile(m,name),name..' duplicated in CHARACTER') end
                m.current_filter_name='TOOLS'
                assert(HasTile(m,'axe') and HasTile(m,'pickaxe') and HasTile(m,'goldenaxe'))
                m.current_filter_name='REFINE'
                assert(HasTile(m,'boards'))
            end
            check()
            local saved={};p:OnSave(saved)
            assert(saved.klbq_remembered_recipes.axe and saved.klbq_remembered_recipes.thulecite)
            TheWorld.ismastersim=false;ThePlayer=p
            p.components.builder=nil;p._klbq_remembered_recipes=nil
            local payload={}
            for name in pairs(history) do table.insert(payload,name) end
            clientrpc.recipes(p,table.concat(payload,string.char(10)))
            check()
        ''')

    def test_remote_memory_filter_sync_only_the_current_players_remembered_recipes(self):
        self.install_native_recipe_filter()
        self.lua.execute('''
            p.userid='KU_memory'
            p:OnLoad({klbq_memory_sequence=true,klbq_remembered_recipes={ruinshat=true}})
            assert(modrpc.request~=nil)
            modrpc.request(p)
            assert(#sent==1 and sent[1].userid==p.userid and sent[1].inst==p)
            local payload=sent[1].payload
            TheWorld.ismastersim=false;ThePlayer=p
            p.components.builder=nil;p._klbq_remembered_recipes=nil
            p:PushEvent('playeractivated')
            assert(requested=='request')
            clientrpc.recipes(Player('wilson'), payload)
            assert(not HasTile(CraftingMenu(p),'ruinshat'))
            clientrpc.recipes(p, payload)
            local menu=CraftingMenu(p)
            assert(HasTile(menu,'ruinshat') and not HasTile(menu,'station_test'))
            menu:UpdateFilterButtons()
            assert(not menu:UpdateFilterButtons())
            clientrpc.recipes(p, 'station_test')
            assert(menu:UpdateFilterButtons() and HasTile(menu,'station_test'))
        ''')

    def test_crystal_recipe_products_and_terminal_assembly(self):
        self.install_crystal_recipes()
        self.lua.execute('''
            assert(recipes.transmute_opalpreciousgem.builder_skill=='wilson_alchemy_6')
            assert(opal.product=='opalpreciousgem' and #opal.ingredients==6 and opal.numtogive==1)
            local gems={yellowgem=1,orangegem=1,greengem=1,purplegem=1,redgem=1,bluegem=1}
            for _,ingredient in ipairs(opal.ingredients) do
                assert(gems[ingredient.type]==ingredient.amount);gems[ingredient.type]=nil
            end
            assert(next(gems)==nil)
            assert(bablo.product=='klbq_resource_bablo_crystal' and #bablo.ingredients==1)
            assert(bablo.ingredients[1].type=='opalpreciousgem' and bablo.ingredients[1].amount==5)
            local terminal=recipes.klbq_resource_terminal_kanami
            assert(terminal.product=='klbq_resource_terminal_kanami' and terminal.level.SCIENCE==0)
            assert(#terminal.ingredients==2 and terminal.ingredients[1].amount==1 and terminal.ingredients[2].amount==1)
            assert(terminal.ingredients[1].type=='klbq_terminal_left' and terminal.ingredients[2].type=='klbq_terminal_right')
            for _,recipe in ipairs({doom,opal,bablo}) do
                assert(recipe.nounlock and recipe.station_tag=='klbq_crystal' and recipe.builder_tag=='klbq_kanami')
                assert(recipe.level.KLBQ_STRING==1)
            end
        ''')

    def test_crystal_actual_build_rechecks_station_even_for_buffered_build(self):
        self.install_crystal_recipes()
        self.lua.execute('''
            p.x=5;b.current_prototyper=station;b.buffered_builds[doom.name]=true
            assert(not b:DoBuild(doom.name) and b:IsBuildBuffered(doom.name) and p.builds==nil)
            p.x=0;station.held=true
            assert(not b:DoBuild(doom.name) and b:IsBuildBuffered(doom.name))
            station.held=false;station.removed=true
            assert(not b:DoBuild(doom.name) and b:IsBuildBuffered(doom.name))
            station.removed=false;b.current_prototyper=nil
            assert(b:DoBuild(doom.name) and not b:IsBuildBuffered(doom.name))
            assert(p.product=='klbq_ammo_doom' and p.builds==1 and not b:KnowsRecipe(doom))
            local other,otherbuilder=Player('wilson');NativeBuildSetup(other)
            assert(not otherbuilder:DoBuild(doom.name) and other.builds==nil)
        ''')

    def test_independent_mastery_can_follow_build_or_memory_and_survives_reload(self):
        self.install_crystal_recipes()
        self.lua.execute('''
            assert(b:DoBuild(doom.name));assert(not b:KnowsRecipe(doom))
            pre_memory={};p:OnSave(pre_memory)
            local q,qbuilder=Player('klbq_kanami');NativeBuildSetup(q);q:OnLoad(pre_memory)
            q.x=5;item.owner=q
            assert(not qbuilder:KnowsRecipe(doom) and not qbuilder:DoBuild(doom.name))
            assert(Use(q) and qbuilder:KnowsRecipe(doom))
            assert(qbuilder:DoBuild(doom.name) and not qbuilder:DoBuild(opal.name))
            q.x=0;spawnfails=true
            assert(not qbuilder:DoBuild(opal.name) and not qbuilder:KnowsRecipe(opal))
            spawnfails=false;assert(qbuilder:DoBuild(opal.name) and qbuilder:KnowsRecipe(opal))
            assert(not qbuilder:KnowsRecipe(bablo))
            local migrated={};q:OnSave(migrated)
            local r=Player('klbq_kanami');r:OnLoad(migrated);r.components.builder=nil
            assert(r.replica.builder:KnowsRecipe(doom.name) and r.replica.builder:KnowsRecipe(opal))
            assert(not r.replica.builder:KnowsRecipe(bablo.name))
            assert(not b:KnowsRecipe(doom))
        ''')

    def test_crystal_build_records_when_a_mod_temporarily_replaces_the_product_id(self):
        self.install_crystal_recipes()
        self.lua.execute('''
            assert(Use(p))
            local spawn=SpawnPrefab
            for _,recipe in ipairs({opal,bablo,doom}) do
                local product=recipe.product
                SpawnPrefab=function(name)
                    return spawn(name==recipe.product and product or name)
                end
                recipe.product='temporary_product_id'
                assert(b:DoBuild(recipe.name) and p.product==product)
                recipe.product=product
            end
            local data={};p:OnSave(data)
            assert(data.klbq_crystal_built==7)
            p.x=10
            for _,recipe in ipairs({opal,bablo,doom}) do
                assert(b:KnowsRecipe(recipe) and b:DoBuild(recipe.name))
            end
        ''')

    def install_fountain(self):
        self.lua.execute(self.dispenser[self.dispenser.index('local function OnActivate(inst, doer)'):
                                       self.dispenser.index('local function getstatus(inst)')]
                         + '\nNativeActivate=OnActivate')
        self.lua.execute('ACTIONS={ACTIVATE={}};'+self.actions[self.actions.index('ACTIONS.ACTIVATE.fn = function(act)'):
                                                            self.actions.index('ACTIONS.ACTIVATE.strfn = function(act)')])
        self.lua.execute('''
            TheWorld.components={archivemanager={GetPowerSetting=function() return archivepowered end}}
            archivepowered=false;PI2=2*math.pi;PI=math.pi
            Vector3=function() return {} end
            movesound=noop
            function GetString() return "ANNOUNCE_ARCHIVE_NO_POWER" end
            function SpawnPrefab(name)
                assert(name=="archive_dispencer_sfx")
                starts=(starts or 0)+1
                return {SoundEmitter={PlaySound=noop},DoTaskInTime=noop}
            end
            function Fountain()
                local f={prefab="archive_lockbox_dispencer",components={},Transform={GetWorldPosition=noop}}
                f.AnimState={anim="idle",IsCurrentAnimation=function(self,n) return self.anim==n end,
                    PlayAnimation=function(self,n) self.anim=n end}
                f.components.activatable={inactive=true,OnActivate=NativeActivate,
                    CanActivate=function(self) return self.inactive end,
                    DoActivate=function(self,who) self.inactive=false; return self.OnActivate(f,who) end}
                if prefabinit.archive_lockbox_dispencer then prefabinit.archive_lockbox_dispencer(f) end
                return f
            end
            function ReadFountain(f,who)
                return ACTIONS.ACTIVATE.fn({target=f,doer=who})
            end
            function Observe(who)
                who.components.talker={Say=function(self,msg) self.message=msg end}
            end
            Observe(p)
        ''')

    def test_learned_kanami_activates_unpowered_fountain_without_powering_archive(self):
        self.install_fountain()
        self.lua.execute('''
            fountain=Fountain()
            ReadFountain(fountain,p)
            assert(fountain.AnimState.anim=="idle" and fountain.components.activatable.inactive)
            assert(p.components.talker.message=="ANNOUNCE_ARCHIVE_NO_POWER")
            assert(Use(p))
            ReadFountain(fountain,p)
            assert(fountain.AnimState.anim=="use_pre" and not fountain.components.activatable.inactive)
            assert(starts==1 and not fountain.vaultpowered and not archivepowered)
            ReadFountain(fountain,p)
            assert(starts==1)
        ''')

    def test_old_saved_entitlement_applies_only_to_living_kanami(self):
        self.install_fountain()
        self.lua.execute('''
            q=Player("klbq_kanami")
            q:OnLoad({klbq_memory_sequence=true})
            other={prefab="wilson",components={},_klbq_memory_sequence=Net(true)}
            Observe(q);Observe(other)
            local normal=q.HasTag
            q.HasTag=function(self,tag) return tag=="playerghost" or normal(self,tag) end
            local fountain=Fountain()
            ReadFountain(fountain,q)
            assert(fountain.AnimState.anim=="idle")
            q.HasTag=normal
            ReadFountain(fountain,q)
            assert(fountain.AnimState.anim=="use_pre")
            local unpowered=Fountain()
            ReadFountain(unpowered,other)
            assert(unpowered.AnimState.anim=="idle")
            archivepowered=true
            ReadFountain(unpowered,other)
            assert(unpowered.AnimState.anim=="use_pre" and archivepowered)
        ''')
