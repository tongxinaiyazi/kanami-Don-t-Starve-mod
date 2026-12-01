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
                p.replica.builder.classified={isfreebuildmode=Net(false),sciencebonus=Net(0),magicbonus=Net(0),recipes={}}
                p.OnSave=function(_,data) data.builder=b:OnSave() end
                p.OnLoad=function(_,data) if data.builder~=nil then b:OnLoad(data.builder) end end
                prefabinit.klbq_kanami(p)
                return p,b
            end
            prefabinit={}
            postconstruct={}
            STRINGS={NAMES={},RECIPE_DESC={},CHARACTERS={GENERIC={DESCRIBE={}}}}
            Action=function(t)return t end;ActionHandler=function()end
            api={GLOBAL=_G,AddAction=function(a)use=a end,AddStategraphActionHandler=noop,
                AddPrefabPostInit=function(n,fn)prefabinit[n]=fn end,AddPlayerPostInit=noop,
                AddClassPostConstruct=function(n,fn)postconstruct[n]=fn end}
        ''')
        self.lua.execute('RealBuilder={}; local Builder=RealBuilder; '
                         + src[src.index('function Builder:OnSave'):src.index('function Builder:IsBuildBuffered')]
                         + src[src.index('function Builder:KnowsRecipe'):src.index('function Builder:HasIngredients')])
        self.lua.execute('RealReplica={}; local Builder=RealReplica; '
                         + replica[replica.index('function Builder:KnowsRecipe'):replica.index('function Builder:HasIngredients')])
        self.lua.execute('local Builder=RealBuilder; '
                         + src[src.index('local function GiveOrDropItem'):src.index('function Builder:KnowsRecipe')])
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

    def install_crystal_recipes(self):
        self.lua.globals().installrecipes = self.lua.execute((SCRIPTS / 'klbq_kanami/recipes.lua').read_text(encoding='utf-8-sig')).Install
        self.lua.execute('''
            TECH.NONE={SCIENCE=0,MAGIC=0}
            TECH.SCIENCE_ONE={SCIENCE=1,MAGIC=0}
            TECH.KLBQ_STRING_ONE={SCIENCE=0,MAGIC=0,KLBQ_STRING=1}
            TechTree.AVAILABLE_TECH[3]="KLBQ_STRING"
            TUNING.RESEARCH_MACHINE_DIST=4
            PREFAB_SKINS_SHOULD_NOT_SELECT={}
            function Ingredient(kind,count,atlas) return {type=kind,amount=count,atlas=atlas} end
            function AddRecipe2(name, ingredients, tech, config, filters)
                local recipe={name=name, level=setmetatable({ORPHANAGE=0}, {__index=tech}),
                    product=name, ingredients=ingredients, filters=filters}
                for key,value in pairs(config) do recipe[key]=value end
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
