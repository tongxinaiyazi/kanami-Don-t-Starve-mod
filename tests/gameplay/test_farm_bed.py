"""Test planting-bed transactions with DST's native planting and digging callbacks."""
import sys
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'mods/klbq_kanami/scripts'
sys.path.insert(0, str(ROOT / 'tools/python-deps'))
from lupa.lua51 import LuaRuntime

GAME = Path("E:/steam/steamapps/common/Don't Starve Together/data/databundles/scripts.zip")


class FarmBed(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('''
            function noop() end
            function Class(init) return function(...) local t={};init(t,...);return t end end
            function Vector3(x,y,z) return {x=x,y=y,z=z,Get=function(s)return s.x,s.y,s.z end} end
            function FunctionOrValue(value,...) if type(value)=='function' then return value(...) end return value end
            local nextid=0
            local entities,tasks={},{}
            function Entity(prefab)
                nextid=nextid+1
                local e={GUID=nextid,prefab=prefab,components={},tags={},events={},x=0,z=0,valid=true}
                entities[e]=true
                e.Transform={SetPosition=function(_,x,_,z)e.x,e.z=x,z end,SetRotation=noop,
                    GetWorldPosition=function()return e.x,0,e.z end}
                e.IsValid=function(s)return s.valid end
                e.HasTag=function(s,k)return s.tags[k]==true end
                e.HasAnyTag=function(s,...)for _,tag in ipairs({...}) do if s:HasTag(tag) then return true end end return false end
                e.AddTag=function(s,k)s.tags[k]=true end
                e.RemoveTag=function(s,k)s.tags[k]=nil end
                e.GetPosition=function(s)return Vector3(s.x,0,s.z) end
                function e:ListenForEvent(k,fn,source)
                    source=source or self
                    source.events[k]=source.events[k] or {}
                    source.events[k][fn]=true
                end
                function e:RemoveEventCallback(k,fn,source)
                    source=source or self
                    if source.events[k] then source.events[k][fn]=nil end
                end
                function e:PushEvent(k,data)
                    local callbacks={}
                    for fn in pairs(self.events[k] or {}) do callbacks[#callbacks+1]=fn end
                    for _,fn in ipairs(callbacks) do fn(self,data) end
                end
                function e:DoTaskInTime(_,fn)
                    local task={Cancel=function(s)s.cancelled=true end}
                    tasks[#tasks+1]=function()if not task.cancelled then fn(self) end end
                    return task
                end
                function e:Remove()
                    if not self.valid then return end
                    self.valid=false;entities[self]=nil;self:PushEvent('onremove')
                end
                return e
            end
            function Flush()
                local pending=tasks;tasks={}
                for _,fn in ipairs(pending) do fn() end
            end
            function Net(v) return {v=v,value=function(s)return s.v end,set=function(s,n)s.v=n end} end
            function Find(x,z,r,tags)
                local found={}
                for inst in pairs(entities) do
                    local valid=(inst.x-x)^2+(inst.z-z)^2<=r*r
                    for _,tag in ipairs(tags or {}) do valid=valid and inst:HasTag(tag) end
                    if valid then found[#found+1]=inst end
                end
                return found
            end
            TheSim={FindEntities=function(_,x,_,z,r,tags)return Find(x,z,r,tags) end}
            ACTIONS={DIG={},HAMMER={}}
            TUNING={SOIL_MAX_MOISTURE_VALUE=100}
            WORLD_TILES={FARMING_SOIL=1,GRASS=2}
            soil=2; nutrients={24,25,26}; moisture=0
            Map={GetTileCoordsAtPoint=function(_,x,_,z)return math.floor((x+2)/4),math.floor((z+2)/4) end,
                GetTileCenterPoint=function(_,x,z)return x*4,0,z*4 end,
                GetTileAtPoint=function(s,x,y,z)return s:GetTile(s:GetTileCoordsAtPoint(x,y,z)) end,
                GetTile=function(_,x,z)return x==0 and z==0 and soil or 2 end,
                SetTile=function(s,x,z,tile)assert(x==0 and z==0);soil=tile end,
                CanTillSoilAtPoint=function()return true end,CanTerraformAtPoint=function()return true end,
                IsFarmableSoilAtPoint=function(s,x,y,z)return s:GetTileAtPoint(x,y,z)==1 end,
                CanPlowAtPoint=function()return true end,IsPointNearHole=function()return false end,
                GetEntitiesOnTileAtPoint=function(_,x,_,z)return Find(x,z,2)end}
            TheWorld=Entity('world');TheWorld:AddTag('NOBLOCK');TheWorld.ismastersim=true;TheWorld.Map=Map
            function GetTime() return 0 end
            TheWorld.components.farming_manager={GetTileBelowSoil=function() return 2 end,
                KlbqTrackBedSoil=function(self,bed,enabled,restore_tile)
                    self.tracked=enabled
                    if restore_tile then Map:SetTile(bed.tx,bed.ty,restore_tile) end
                end,
                AddSoilMoistureAtPoint=function(s,x,_,z,n)
                assert(x==0 and z==0 and s.tracked);moisture=math.min(100,moisture+n)
            end}
            shovel=Entity('wilson');shovel:AddTag('player');shovel.userid='KU_example'
            shovel.components.inventory={GetEquippedItem=function()end}
            shovel.replica={inventory={GetActiveItem=function()end}}
            function shovel:GetDistanceSqToPoint(pt) return (pt.x-self.x)^2+(pt.z-self.z)^2 end
            drops={}
            EntityScript={is_instance=function(inst)return type(inst)=='table' and inst.GUID~=nil end}
        ''')
        with ZipFile(GAME) as game:
            self.lua.execute(game.read('scripts/class.lua').decode())
            self.lua.globals().NativePlantable = self.lua.execute(game.read('scripts/components/farmplantable.lua').decode())
            workable = game.read('scripts/components/workable.lua').decode()
            self.lua.execute('NativeDig={}; local Workable=NativeDig\n'
                             + workable[workable.index('function Workable:GetWorkAction'):workable.index('function Workable:SetOnLoadFn')]
                             + workable[workable.index('function Workable:WorkedBy_Internal'):workable.index('function Workable:SetOnWorkCallback')])
            farm_plants = game.read('scripts/prefabs/farm_plants.lua').decode()
            self.lua.execute('local call_for_reinforcements=noop\n'
                             + farm_plants[farm_plants.index('local function dig_up'):farm_plants.index('local function onburnt')]
                             + farm_plants[farm_plants.index('local function OnPicked('):farm_plants.index('local function MakePickable')]
                             + farm_plants[farm_plants.index('local spoiled_food_loot'):farm_plants.index('local function GetGerminationTime')]
                             + '\nNativeDigCrop=dig_up;NativeOnPicked=OnPicked;NativeCropLoot=SetupLoot')
            weed_plants = game.read('scripts/prefabs/weed_plants.lua').decode()
            self.lua.execute('local call_for_reinforcements=noop\n'
                             + weed_plants[weed_plants.index('local function dig_up'):weed_plants.index('local function onburnt')]
                             + '\nNativeDigWeed=dig_up')
            pickable = game.read('scripts/components/pickable.lua').decode()
            self.lua.execute('NativePick={}; local Pickable=NativePick\n'
                             + pickable[pickable.index('function Pickable:Pick('):pickable.index('function Pickable:ConsumeCycles')])
        for name in ('klbq_kanami/farm_bed_layouts', 'klbq_kanami/farm_bed', 'components/klbq_farm_bed',
                     'klbq_kanami/farm_bed_actions'):
            source = (SCRIPTS / (name + '.lua')).read_text(encoding='utf-8')
            self.lua.execute('package.preload[...] = function()\n' + source + '\nend', name)
        self.lua.execute('''
            Layouts=require('klbq_kanami/farm_bed_layouts')
            Rules=require('klbq_kanami/farm_bed')
            Bed=require('components/klbq_farm_bed')
            package.loaded['prefabs/farm_plant_defs']={PLANT_DEFS={}}
            package.loaded['prefabs/weed_defs']={WEED_DEFS={}}
            component_inits,prefab_inits={},{}
            function NewEnv()
                return {GLOBAL=_G,AddPrefabPostInit=function(name,fn)prefab_inits[name]=fn end,
                    AddComponentPostInit=function(name,fn)component_inits[name]=fn end,
                    AddClientModRPCHandler=noop,AddModRPCHandler=noop,AddAction=noop,
                    AddComponentAction=noop,AddStategraphActionHandler=noop}
            end
            Action=function(opts)return opts end;ActionHandler=noop
            Rules.Install(NewEnv())
            function MakePlantable(seed)
                local plantable=NativePlantable(seed)
                component_inits.farmplantable(plantable)
                return plantable
            end
            function SpawnPrefab(name)
                if fail_spawn==name then return end
                local e=Entity(name)
                if name=='klbq_farm_bed_soil' or name=='farm_soil' then
                    e:AddTag('soil')
                    if name=='farm_soil' then
                        e:ListenForEvent('breaksoil',function()e:AddTag('NOBLOCK') end)
                        prefab_inits.farm_soil(e)
                    end
                elseif name:match('_waxed$') then
                    e:AddTag('waxedplant')
                    e.components.workable=setmetatable({inst=e,action=ACTIONS.DIG,workable=true,
                        workleft=1,onfinish=function()e:Remove() end},{__index=NativeDig})
                else
                    e:AddTag('farm_plant');e:AddTag('plant')
                    local weed=name=='weed_forgetmelots'
                    if weed then e.weed_def={} else e.plant_def={product=name} end
                    e.stage='seed'
                    e.components.lootdropper={DropLoot=function()
                        drops[#drops+1]=e.prefab..':'..e.stage
                    end}
                    e.components.workable=setmetatable({inst=e,action=ACTIONS.DIG,workable=true,
                        workleft=1,onfinish=weed and NativeDigWeed or NativeDigCrop},{__index=NativeDig})
                    Rules.WatchPlant(e)
                end
                return e
            end
            function NewBed()
                local e=Entity('klbq_farm_bed');e:AddTag('klbq_farm_bed')
                e._layout=Net(1);e._count=Net(0);e._revision=Net(0)
                local bed=Bed(e);e.components.klbq_farm_bed=bed
                return e,bed
            end
            function Sow(bed,index,name)
                local mound=bed.slots[index].hole
                local seed=Entity(name..'_seeds')
                local plantable=MakePlantable(seed);plantable.plant=name
                assert(plantable:Plant(mound,shovel));assert(not seed:IsValid())
                return bed.slots[index].plant
            end
            e,bed=NewBed();bed:Build();Flush()
        ''')

    def test_default_geometry_and_shared_soil(self):
        self.lua.execute('''
            assert(soil==2 and moisture==100 and #bed.slots==9 and e._layout:value()==1)
            assert(nutrients[1]==24 and nutrients[2]==25 and nutrients[3]==26)
            assert(#Layouts[2].points==8 and #Layouts[3].points==10)
            for _,layout in ipairs(Layouts) do
                for i,p in ipairs(layout.points) do
                    assert(math.abs(p[1])<2 and math.abs(p[2])<2)
                    for j=1,i-1 do
                        local q=layout.points[j]
                        assert((p[1]-q[1])^2+(p[2]-q[2])^2>=1.25^2-1e-7)
                    end
                end
            end
            for i=1,9 do assert(Sow(bed,i,'farm_plant_tomato')) end
            Flush();assert(e._count:value()==9 and #Find(0,0,3,{'soil'})==0)
        ''')

    def test_layout_switch_digs_current_stages_once_and_preserves_soil(self):
        self.lua.execute('''
            Sow(bed,1,'farm_plant_tomato').stage='sprout'
            Sow(bed,2,'farm_plant_tomato').stage='full'
            Sow(bed,3,'farm_plant_dragonfruit').stage='oversized'
            Sow(bed,4,'weed_forgetmelots').stage='full'
            local rev=e._revision:value()
            assert(bed:ChangeLayout(shovel,3,rev));Flush()
            assert(#drops==4 and drops[1]=='farm_plant_tomato:sprout' and drops[2]=='farm_plant_tomato:full')
            assert(drops[3]=='farm_plant_dragonfruit:oversized' and drops[4]=='weed_forgetmelots:full')
            assert(#bed.slots==10 and e._count:value()==0 and #Find(0,0,3,{'soil'})==10)
            assert(not bed:ChangeLayout(shovel,1,rev) and #drops==4)
            assert(soil==2 and moisture==100 and nutrients[3]==26)
        ''')

    def test_harvest_regrows_same_species_then_dig_frees_slot(self):
        self.lua.execute('''
            FARM_PLANT_STRESS={NONE=1,LOW=2,MODERATE=3,HIGH=4}
            local function Mature(plant, oversized)
                plant.is_oversized=oversized
                plant.plant_def.seed='tomato_seeds';plant.plant_def.product_oversized='tomato_oversized'
                plant.components.farmplantstress={GetFinalStressState=function()return FARM_PLANT_STRESS.NONE end}
                plant.components.pickable=setmetatable({inst=plant,canbepicked=true,caninteractwith=true,
                    onpickedfn=NativeOnPicked,remove_when_picked=true,
                    SpawnProductLoot=function()
                        local loot={inst=plant,SetLoot=function(s,items)s.items=items end}
                        NativeCropLoot(loot)
                        return loot.items
                    end},{__index=NativePick})
            end
            local first=Sow(bed,1,'farm_plant_tomato');Mature(first,false)
            local root=assert(first._klbq_farm_root)
            local ok,normal=first.components.pickable:Pick(shovel);Flush()
            assert(ok and #normal==3 and normal[1]=='farm_plant_tomato')
            local second=assert(bed.slots[1].plant)
            assert(second~=first and second.prefab==first.prefab and second.stage=='seed')
            assert(second._klbq_farm_root==root and e._count:value()==1 and #drops==0)
            Mature(second,true)
            local picked,giant=second.components.pickable:Pick(shovel);Flush()
            assert(picked and #giant==1 and giant[1]=='tomato_oversized')
            local third=assert(bed.slots[1].plant)
            assert(third._klbq_farm_root==root and #Find(0,0,3,{'soil'})==8)
            third.components.workable:WorkedBy_Internal(shovel,1);Flush()
            assert(bed.slots[1].hole and not bed.slots[1].plant and #drops==1)
        ''')

    def test_manually_dug_weed_leaves_only_one_plantable_hole(self):
        self.lua.execute('''
            local weed=Sow(bed,1,'weed_forgetmelots')
            weed.components.workable:WorkedBy_Internal(shovel,1);Flush()
            local x,_,z=weed.Transform:GetWorldPosition()
            local mounds=Find(x,z,.08,{'soil'})
            assert(#mounds==1 and mounds[1]==bed.slots[1].hole and #drops==1)
        ''')

    def test_shovel_refill_discards_duplicate_soil_and_refuses_second_planting(self):
        self.lua.execute('''
            local plant=Sow(bed,5,'farm_plant_tomato')
            local x,_,z=plant.Transform:GetWorldPosition()
            plant.components.workable:WorkedBy_Internal(shovel,1)
            local extra=SpawnPrefab('farm_soil');extra.Transform:SetPosition(x,0,z)
            Flush()
            local holes=Find(x,z,.08,{'soil'})
            assert(#holes==1 and holes[1]==bed.slots[5].hole and not extra:IsValid())
            local stale=holes[1]
            assert(Sow(bed,5,'farm_plant_tomato'))
            local other_seed=Entity('tomato_seeds')
            local plantable=MakePlantable(other_seed);plantable.plant='farm_plant_tomato'
            assert(not plantable:Plant(stale,shovel) and other_seed:IsValid())
            assert(#Find(x,z,.08,{'farm_plant'})==1)
        ''')

    def test_legacy_bed_load_restores_turf_and_removes_extra_mounds(self):
        self.lua.execute('''
            local saved,refs=bed:OnSave()
            saved.original=2
            bed:OnRemoveFromEntity();e:Remove();soil=1
            local extra=SpawnPrefab('farm_soil');extra.Transform:SetPosition(.4,0,.4)
            e,bed=NewBed();bed:OnLoad(saved);bed:LoadPostPass({},saved);Flush()
            assert(soil==2 and #Find(0,0,3,{'soil'})==9 and not extra:IsValid())
            assert(nutrients[1]==24 and nutrients[2]==25 and nutrients[3]==26 and moisture==100)
        ''')

    def test_old_overlapping_plants_block_refill_and_are_cleared_by_switch(self):
        self.lua.execute('''
            local first=Sow(bed,5,'farm_plant_tomato')
            local second=SpawnPrefab('farm_plant_dragonfruit')
            second.Transform:SetPosition(first.Transform:GetWorldPosition())
            first.components.workable:WorkedBy_Internal(shovel,1);Flush()
            assert(bed.slots[5].plant==second and not bed.slots[5].hole)
            local third=SpawnPrefab('farm_plant_tomato')
            third.Transform:SetPosition(second.Transform:GetWorldPosition())
            assert(bed:ChangeLayout(shovel,2,e._revision:value()));Flush()
            assert(not second:IsValid() and not third:IsValid() and #drops==3)
            assert(e._count:value()==0 and #Find(0,0,3,{'soil'})==8)
        ''')

    def test_waxed_replacement_keeps_its_slot_until_dug(self):
        self.lua.execute('''
            local first=Sow(bed,1,'farm_plant_tomato')
            local waxed=SpawnPrefab('farm_plant_tomato_waxed')
            waxed.Transform:SetPosition(first.Transform:GetWorldPosition())
            first:Remove();Flush()
            assert(bed.slots[1].plant==waxed and not bed.slots[1].hole and e._count:value()==1)
            local data,refs=bed:OnSave()
            bed:OnRemoveFromEntity();e:Remove()
            e,bed=NewBed();bed:OnLoad(data);bed:LoadPostPass({[refs[1]]={entity=waxed}},data);Flush()
            assert(bed.slots[1].plant==waxed and not bed.slots[1].hole)
            assert(bed:ChangeLayout(shovel,3,e._revision:value()))
            assert(not waxed:IsValid() and e._count:value()==0 and #Find(0,0,3,{'soil'})==10)
        ''')

    def test_pending_roots_and_layout_roundtrip(self):
        self.lua.execute('''
            assert(bed:ChangeLayout(shovel,2,e._revision:value()))
            local first=Sow(bed,1,'farm_plant_tomato')
            first:PushEvent('picked',{picker=shovel});first:Remove()
            local data,refs=bed:OnSave()
            bed:OnRemoveFromEntity();e:Remove()
            e,bed=NewBed();bed:OnLoad(data);bed:LoadPostPass({},data);Flush()
            assert(e._layout:value()==2 and #bed.slots==8 and e._count:value()==1)
            assert(bed.slots[1].plant.prefab=='farm_plant_tomato' and nutrients[3]==26)
        ''')

    def test_native_random_seed_replacement_keeps_its_slot_and_lineage(self):
        self.lua.execute('''
            local seed=Sow(bed,1,'farm_plant_randomseed')
            local roots=assert(seed._klbq_farm_root)
            local result=SpawnPrefab('weed_forgetmelots')
            result.Transform:SetPosition(seed.Transform:GetWorldPosition())
            seed.grew_into=result;seed:Remove();Flush()
            assert(bed.slots[1].plant==result and result._klbq_farm_root==roots and e._count:value()==1)
            result:PushEvent('picked',{picker=shovel});result:Remove();Flush()
            assert(bed.slots[1].hole and not bed.slots[1].plant and e._count:value()==0)
        ''')

    def test_failed_hole_creation_cannot_dig_anything(self):
        self.lua.execute('''
            local planted=Sow(bed,1,'farm_plant_tomato')
            fail_spawn='klbq_farm_bed_soil'
            local ok,reason=bed:ChangeLayout(shovel,3,e._revision:value())
            assert(not ok and reason=='blocked' and #drops==0)
            assert(planted:IsValid() and bed.slots[1].plant==planted and e._layout:value()==1)
        ''')

    def test_occupied_bed_refuses_dismantling_and_empty_bed_restores_terrain(self):
        self.lua.execute('''
            local plant=Sow(bed,1,'farm_plant_tomato')
            local loot=0;e.components.lootdropper={DropLoot=function()loot=loot+1 end}
            e:ListenForEvent('onremove',function()bed:OnRemoveFromEntity()end)
            bed:Dismantle();assert(e:IsValid() and loot==0 and soil==2)
            plant.components.workable:WorkedBy_Internal(shovel,1);Flush()
            bed:Dismantle();Flush()
            assert(not e:IsValid() and loot==1 and soil==2 and #Find(0,0,3,{'soil'})==0)
        ''')

    def test_remote_change_handles_stale_snapshots_reach_and_duplicate_intent(self):
        self.lua.execute('''
            local stamp=0;GetTime=function()return stamp end
            EntityScript={is_instance=function(inst)return inst.GUID~=nil end}
            Action=function(opts)return opts end;ActionHandler=noop
            local env={GLOBAL=_G,GetClientModRPC=function(_,key)return key end,
                AddClientModRPCHandler=noop,AddModRPCHandler=function(_,_,fn)change=fn end,
                AddAction=function(act)open_action=act end,AddComponentAction=noop,AddComponentPostInit=noop,AddStategraphActionHandler=noop,
                SendModRPCToClient=function(_,_,_,layout,count,revision,message)
                    last_menu={layout,count,revision,message}
                end}
            require('klbq_kanami/farm_bed_actions').Install(env)
            assert(open_action.fn({doer=shovel,target=e}))
            assert(last_menu[1]==1 and last_menu[2]==0)
            local stale=e._revision:value()
            Sow(bed,1,'farm_plant_tomato')
            change(shovel,e,3,stale)
            assert(last_menu[2]==1 and last_menu[3]~=stale and last_menu[4]~='' and #drops==0)
            stamp=1;shovel.x=20;change(shovel,e,3,last_menu[3]);assert(e._layout:value()==1 and #drops==0)
            shovel.x=0;change(shovel,e,3,last_menu[3]);assert(e._layout:value()==3 and #drops==1)
            stamp=2;change(shovel,e,3,last_menu[3]);assert(#drops==1)
        ''')

    def test_only_the_occupied_tile_blocks_tilling_and_gets_automatic_water(self):
        self.lua.execute('''
            assert(Map:CanTillSoilAtPoint(1.9,0,0,true))
            prefab_inits.forest(TheWorld)
            local wrapped=Map.CanTillSoilAtPoint
            prefab_inits.cave(TheWorld)
            assert(Map.CanTillSoilAtPoint==wrapped)
            assert(not Map:CanTillSoilAtPoint(1.9,0,0,true) and Map:CanTillSoilAtPoint(2.1,0,0,true))
            assert(not Map:CanTerraformAtPoint(-1.9,0,0) and Map:CanTerraformAtPoint(-2.1,0,0))
            assert(not Map:CanPlowAtPoint(1.9,0,0) and Map:IsFarmableSoilAtPoint(1.9,0,0))
            assert(Map:CanPlowAtPoint(2.1,0,0) and not Map:IsFarmableSoilAtPoint(2.1,0,0))
            local manager=TheWorld.components.farming_manager
            assert(not Rules.CanPlace(Vector3(0,0,0),0,shovel))
            manager._RefreshSoilMoisture=function(_,dt) moisture=0;neighbor_water=neighbor_water-dt end
            neighbor_water=27;component_inits.farming_manager(manager)
            manager:_RefreshSoilMoisture(5)
            assert(moisture==100 and neighbor_water==22 and nutrients[1]==24)
        ''')

    def test_original_farming_manager_tracks_water_and_nutrients_without_changing_turf(self):
        with ZipFile(GAME) as game:
            self.lua.execute(game.read('scripts/datagrid.lua').decode())
            self.lua.execute('''
                TheWorld.state={wetness=0}
                TheWorld.WatchWorldState=noop;TheWorld.DoPeriodicTask=noop
                TheWorld.components.worldsettingstimer={AddTimer=noop,StopTimer=noop,StartTimer=noop}
                local underneath
                TheWorld.components.undertile={GetTileUnderneath=function()return underneath end,
                    SetTileUnderneath=function(_,_,_,tile)underneath=tile end,
                    ClearTileUnderneath=function()underneath=nil end}
                Map.GetSize=function()return 3,3 end
                Map.SetTile=function(s,x,y,tile)
                    local old=soil;soil=tile
                    TheWorld:PushEvent('onterraform',{x=x,y=y,original_tile=old,tile=tile})
                end
                TUNING.STARTING_NUTRIENTS_MIN=25;TUNING.STARTING_NUTRIENTS_MAX=40
                function GetRandomMinMax(lo,hi)return lo end
                function math.clamp(n,a,b)return math.min(b,math.max(a,n)) end
                Clamp=math.clamp
                function GetTileInfo()end
                function GetTableSize(t)local n=0;for _ in pairs(t) do n=n+1 end;return n end
                bit={band=function(n,mask)return n%(mask+1) end,
                    lshift=function(n,b)return n*2^b end,rshift=function(n,b)return math.floor(n/2^b) end}
                function CreateEntity()
                    marker=Entity('soil_marker');marker.entity={AddTransform=noop}
                    return marker
                end
                local realspawn=SpawnPrefab
                SpawnPrefab=function(name)
                    if name~='nutrients_overlay' then return realspawn(name) end
                    overlay=Entity(name)
                    overlay.UpdateOverlay=noop
                    overlay.UpdateMoisture=function(s,pct)s.moisture=pct end
                    return overlay
                end
            ''')
            self.lua.globals().NativeManager = self.lua.execute(game.read('scripts/components/farming_manager.lua').decode())
        self.lua.execute('''
            local manager={WatchWorldState=noop}
            NativeManager._ctor(manager,TheWorld)
            TheWorld.components.farming_manager=manager
            TheWorld:PushEvent('worldmapsetsize')
            component_inits.farming_manager(manager)
            manager:KlbqTrackBedSoil(bed,true)
            assert(soil==2 and overlay==nil and marker:IsValid() and manager:GetTileNutrients(0,0)==25)
            bed:Water()
            assert(manager:IsSoilMoistAtPoint(0,0,0))
            manager:AddTileNutrients(0,0,2,3,4)
            assert(not manager:CycleNutrientsAtPoint(0,0,0,{3,0,0},{[2]=true}))
            local a,b,c=manager:GetTileNutrients(0,0)
            assert(a==24 and b==31 and c==29)
            manager:KlbqTrackBedSoil(bed,false)
            Map:SetTile(0,0,1)
            bed:Water()
            assert(manager:GetTileBelowSoil(0,0)==2)
            manager:KlbqTrackBedSoil(bed,true,2)
            assert(not overlay:IsValid() and soil==2 and manager:IsSoilMoistAtPoint(0,0,0) and manager:GetTileNutrients(0,0)==24)
            manager:KlbqTrackBedSoil(bed,false)
            assert(not marker:IsValid() and not manager:IsSoilMoistAtPoint(0,0,0))
        ''')

    def test_clicking_original_ground_routes_right_click_to_hidden_bed(self):
        self.lua.execute('''
            EQUIPSLOTS={HANDS='hands'}
            local equip, normal
            shovel.replica.inventory.GetEquippedItem=function()return equip end
            local picker={inst=shovel,map=Map,
                GetRightClickActions=function()return normal or {} end,
                GetSceneActions=function(self,target,right)assert(target==e and right);return {'layout'} end,
                GetEquippedItemActions=function(self,target,tool,right)
                    assert(target==e and tool==equip and right);return {'hammer'}
                end}
            component_inits.playeractionpicker(picker)
            assert(picker:GetRightClickActions(Vector3(1,0,1),nil)[1]=='layout')
            assert(picker:GetRightClickActions(Vector3(1,0,1),bed.slots[1].hole)[1]=='layout')
            equip=Entity('hammer');equip:AddTag('HAMMER_tool')
            assert(picker:GetRightClickActions(Vector3(1,0,1),nil)[1]=='hammer')
            assert(#picker:GetRightClickActions(Vector3(5,0,0),nil)==0)
            normal={'dig'}
            assert(picker:GetRightClickActions(Vector3(1,0,1),nil)[1]=='dig')
        ''')

    def test_canceling_occupied_layout_confirmation_sends_no_change(self):
        self.lua.execute('''
            local function Widget()
                local w={}
                w.SetPosition=noop;w.SetSize=noop;w.SetClickable=noop;w.SetTint=noop
                w.SetFocusChangeDir=noop;w.SetString=noop
                w.Disable=function(s)s.disabled=true end;w.Enable=function(s)s.disabled=false end
                w.AddChild=function(s,child)return child end
                return w
            end
            local Screen=Class(function(self) self.AddChild=function(_,child)return child end end)
            Screen.OnControl=function()end
            package.loaded['widgets/screen']=Screen
            package.loaded['widgets/text']=Widget;package.loaded['widgets/image']=Widget
            package.loaded['widgets/redux/templates']={ScreenRoot=Widget,BackgroundTint=Widget,CurlyWindow=Widget,
                StandardButton=function(fn) local button=Widget();button.click=fn;return button end}
            package.loaded['screens/popupdialog']=function(_,_,buttons)return {buttons=buttons,Close=noop}end
            TheFrontEnd={PushScreen=function(_,popup)dialog=popup end,PopScreen=noop}
        ''')
        self.lua.globals().LayoutScreen = self.lua.execute(
            (SCRIPTS / 'widgets/klbq_farm_bed_screen.lua').read_text(encoding='utf-8'))
        self.lua.execute('''
            local changes={}
            local screen=LayoutScreen(1,4,'',function(layout)changes[#changes+1]=layout end)
            assert(screen.confirm.disabled and screen.selected==1)
            screen.layouts[3].button.click()
            screen.confirm.click()
            assert(#changes==0 and dialog.buttons[2].text=='取消')
            dialog.buttons[2].cb()
            assert(#changes==0)
            screen.confirm.click();dialog.buttons[1].cb()
            assert(#changes==1 and changes[1]==3)
        ''')


if __name__ == '__main__':
    unittest.main()
