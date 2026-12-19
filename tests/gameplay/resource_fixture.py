from pathlib import Path
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[2]

def preload_resources(lua):
    for module in ('klbq_resources/catalog','klbq_resources/api','klbq_resources/register','klbq_kanami/resources','klbq_kanami/recipes','klbq_kanami/imprint','klbq_kanami/inventoryguard'):
        path=ROOT/'mods/klbq_kanami/scripts'/f'{module}.lua'
        lua.execute('package.preload[...] = function() '+path.read_text(encoding='utf-8')+' end',module)

def preload_midgame(lua):
    for name in ('region_actions','regions','midgame','technology','bablo','item_menu','happy','vault'):
        module='klbq_kanami/'+name
        path=ROOT/'mods/klbq_kanami/scripts'/f'{module}.lua'
        lua.execute('package.preload[...] = function() '+path.read_text(encoding='utf-8')+' end',module)
    with ZipFile(r"E:\steam\steamapps\common\Don't Starve Together\data\databundles\scripts.zip") as source:
        native=source.read('scripts/prefabs/tree_rock_data.lua').decode('utf-8-sig')
    lua.execute('package.preload["prefabs/tree_rock_data"] = function() '+native+'\nend')

def preload_defenses(lua):
    for name in ('compat','damage','defense_catalog_data','defense_catalog','defenses','string_armor'):
        module='klbq_kanami/'+name
        path=ROOT/'mods/klbq_kanami/scripts'/f'{module}.lua'
        lua.execute('package.preload[...] = function() '+path.read_text(encoding='utf-8')+' end',module)

def preload_farm_bed(lua):
    for name in ('farm_bed', 'farm_bed_actions'):
        module = 'klbq_kanami/' + name
        source = (ROOT / 'mods/klbq_kanami/scripts' / (module + '.lua')).read_text(encoding='utf-8')
        lua.execute('package.preload[...] = function()\n' + source + '\nend', module)
    lua.execute('''
        Map=Map or {CanTillSoilAtPoint=function() return true end,CanTerraformAtPoint=function() return true end}
        package.preload['prefabs/farm_plant_defs']=function()return {PLANT_DEFS={tomato={prefab='farm_plant_tomato'}}} end
        package.preload['prefabs/weed_defs']=function()return {WEED_DEFS={forgetmelots={prefab='weed_forgetmelots'}}} end
    ''')
