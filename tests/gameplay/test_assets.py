"""Check genuine compiled formats and artwork on the symbols actually animated."""
import sys, unittest, zipfile, hashlib, json
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from inspect_dst_assets import read_anim, read_build, read_game_zip

ART=ROOT/'art/klbq_kanami'

def uses_template():
 return json.loads((ART/'body-pipeline.json').read_text(encoding='utf8'))['active']=='body-template'

def registration_path():
 return ART/json.loads((ART/'body-pipeline.json').read_text(encoding='utf8'))['source']

def active_registration():
 return json.loads(registration_path().read_text(encoding='utf8'))

class Assets(unittest.TestCase):
 def test_finale_rounds_have_distinct_compiled_frames(self):
  groups={'heart':('heart',[8,11,18]),'shot':('fate',[8,11,18]),
          'doom':('doom',[8,11,18]),'finish':('doom',[72])}
  for group,(style,lengths) in groups.items():
   bank='klbq_finale_'+group+'_fx'
   with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim'/(bank+'.zip')) as archive:
    self.assertIsNone(archive.testzip())
    build=read_build(archive.read('build.bin'))
    clips={a['name']:a for a in read_anim(archive.read('anim.bin'))}
    self.assertEqual(build['name'],bank)
    self.assertEqual(build['atlases'],['atlas-0.tex'])
    self.assertEqual(archive.read('atlas-0.tex')[:4],b'KTEX')
    frames={(s['name'],f['frame']):f for s in build['symbols'] for f in s['frames']}
    parts=['finish'] if group=='finish' else ['flash','trail','burst']
    self.assertEqual(set(clips),{style+'_'+p for p in parts})
    for part,count in zip(parts,lengths):
     name=style+'_'+part
     clip=clips[name]
     self.assertEqual((clip['root'],clip['fps'],len(clip['frames'])),(bank,30,count))
     for i,frame in enumerate(clip['frames']):
      elt=frame['elements'][0]
      key=(name,i)
      self.assertEqual((elt['symbol'],elt['frame']),key)
      self.assertAlmostEqual(frames[key]['w']*elt['a'],frame['box'][2],places=3)
      self.assertAlmostEqual(frames[key]['h']*elt['d'],frame['box'][3],places=3)

 def test_pendant_inventory_region_matches_native_slot(self):
  import struct
  from xml.etree import ElementTree as ET
  path=ROOT/'mods/klbq_kanami/images/klbq_thermal_amulet.xml'
  tex=path.with_suffix('.tex').read_bytes()
  self.assertEqual(tex[:4],b'KTEX')
  width,height=struct.unpack_from('<HH',tex,8)
  icon=ET.parse(path).find("./Elements/Element[@name='klbq_thermal_amulet.tex']")
  for axis,extent in [('u',width),('v',height)]:
   self.assertAlmostEqual((float(icon.get(axis+'2'))-float(icon.get(axis+'1')))*extent,63)

 def test_defense_builds_have_placement_states_and_inventory_art(self):
  from xml.etree import ElementTree as ET
  mod=ROOT/'mods/klbq_kanami'
  expected={'klbq_meow_turret':{'idle','active','dormant'},
            'klbq_bulletproof_window':{'idle','active','dormant'},'klbq_string_armor':{'idle'}}
  atlas=ET.parse(mod/'images/klbq_defense_items.xml')
  self.assertEqual({e.get('name') for e in atlas.findall('./Elements/Element')},
                   {name+'.tex' for name in expected})
  self.assertEqual((mod/'images/klbq_defense_items.tex').read_bytes()[:4],b'KTEX')
  for name,animations in expected.items():
   with zipfile.ZipFile(mod/'anim'/(name+'.zip')) as archive:
    build=read_build(archive.read('build.bin'))
    decoded=read_anim(archive.read('anim.bin'))
   self.assertEqual(build['name'],name)
   self.assertEqual({item['name'] for item in decoded if item['root']==name},animations)
   if name=='klbq_string_armor':
    self.assertEqual({s['name'] for s in build['symbols']},{name})
   else:
     symbols={s['name']:s['frames'][0] for s in build['symbols']}
     for animation in decoded:
      for frame in animation['frames']:
       element=frame['elements'][0]
       symbol=symbols[element['symbol']]
       x,y,w,h=frame['box']
       self.assertAlmostEqual(y,symbol['y']+element['ty'],places=4)
       self.assertGreater(w,symbol['w'])
       self.assertGreater(h,symbol['h'])
     prefab=(mod/'scripts/prefabs/klbq_defenses.lua').read_text(encoding='utf-8')
     self.assertIn('inst.AnimState:SetRayTestOnBB(true)',prefab)

 def test_imprint_shovel_blade_faces_the_native_working_end_for_every_unlock_mask(self):
  import numpy as np
  from xml.etree import ElementTree as ET
  native=read_build(read_game_zip('swap_shovel','build.bin'))['symbols'][0]['frames'][0]
  self.assertGreater(native['y'],0,'Native shovel artwork extends below its hand pivot')
  folder=ROOT/'art/klbq_kanami/exported/swap_klbq_imprint_tool'
  symbols={s.get('name'):s[0] for s in ET.parse(folder/'build.xml').getroot()}
  compiled=read_build(zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim/swap_klbq_imprint_tool.zip').read('build.bin'))
  compiled={s['name']:s['frames'][0] for s in compiled['symbols']}
  for mask in range(16):
   with self.subTest(mask=mask):
    f=symbols['swap_dig_'+str(mask)]
    self.assertGreater(compiled['swap_dig_'+str(mask)]['y'],0)
    pixels=np.asarray(Image.open(folder/(f.get('image')+'.png')).convert('RGBA')).astype(float)
    local_y=np.arange(pixels.shape[0])[:,None]+float(f.get('y'))-float(f.get('h'))/2
    cyan=(pixels[:,:,1]>pixels[:,:,0]*1.15)&(pixels[:,:,2]>pixels[:,:,0]*1.15)&(pixels[:,:,3]>100)
    blade=cyan&(abs(local_y)>60)
    self.assertGreater(int(blade.sum()),10,'Missing visible projected shovel head')
    blade_y=float(np.broadcast_to(local_y,blade.shape)[blade].mean())
    self.assertGreater(blade_y,60,'Projected shovel blade points opposite the native working end')
    # The same held grip must stay at the origin after turning the prop.
    self.assertAlmostEqual(float(f.get('x'))+(128-55)-64,0)
    self.assertAlmostEqual(float(f.get('y'))+(160-130)-80,0)

 def test_rear_skull_layer_has_a_nape_beneath_continuous_hair(self):
  import numpy as np
  from render_kanami_body_v2 import load_exported
  build=load_exported(ROOT/'art/klbq_kanami/exported/klbq_kanami')
  if uses_template():
   self.assertIsNotNone(build['headbase',2]['image'].getbbox())
   self.assertIsNotNone(build['hair',2]['image'].getbbox())
   self.assertIsNone(build['hair',3]['image'].getbbox())
   return
  head=build['headbase',2]['image'];pixels=np.asarray(head)
  red,green,blue,alpha=(pixels[:,:,i].astype(int) for i in range(4))
  skin=(alpha>200)&(red>green+15)&(red>blue+15)
  self.assertGreater(int(skin.sum()),20,'Rear head slot needs an anatomical nape')
  box=head.getchannel('A').getbbox()
  self.assertLess(box[3]-box[1],40,'Rear skull/nape slot must not contain a second displaced hair curtain')
  hair=build['hair',2]['image'].getchannel('A').getbbox()
  self.assertGreater(hair[3]-hair[1],200,'Rear foreground layer must contain the continuous skull and loose hair')

 def test_compiled_expression_landmarks_follow_the_head(self):
  import json,math
  layout=active_registration()
  if uses_template() and not layout.get('joint_binding'):
   native=next(a for a in read_anim(read_game_zip('player_actions','anim.bin')) if a['name']=='dial_loop')
   with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim/klbq_kanami_actions.zip') as archive:
    compiled=next(a for a in read_anim(archive.read('anim.bin')) if a['name']=='kanami_dial_loop')
   tracks=lambda a: [[e for e in f['elements'] if e['symbol'].lower() in ('headbase','face','hair')] for f in a['frames']]
   for actual, expected in zip(tracks(compiled),tracks(native),strict=True):
    self.assertEqual(len(actual),len(expected))
    for a,e in zip(actual,expected):
     self.assertEqual((a['symbol'].lower(),a['frame'],a['layer'].lower()),(e['symbol'].lower(),e['frame'],e['layer'].lower()))
     for k in ('a','b','c','d','tx','ty'):self.assertAlmostEqual(a[k],e[k],places=5)
   return
  registration=layout['frames']
  with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim/klbq_kanami_actions.zip') as archive:
   animations=read_anim(archive.read('anim.bin'))
  checked=0
  for animation in animations:
   # The published paper form draws the whole figure on the torso.
   if layout.get('original_forms') and animation['name'].startswith('kanami_string_'):
    continue
   for frame in animation['frames']:
    head=next((e for e in frame['elements'] if e['symbol']=='headbase' and e['frame'] in (0,1,4)),None)
    if head is None:continue
    for face in (e for e in frame['elements'] if e['symbol']=='face'):
     entry=registration[f"face/{face['frame']}"];px,py=entry['local_eye_anchor'];hx,hy=entry['head_eye_anchor']
     actual=(face['a']*px+face['c']*py+face['tx'],face['b']*px+face['d']*py+face['ty'])
     target=(head['a']*hx+head['c']*hy+head['tx'],head['b']*hx+head['d']*hy+head['ty'])
     self.assertLess(math.dist(actual,target),.0001,(animation['name'],'face drift'))
     checked+=1
  self.assertGreater(checked,500)

 def test_body_joints_retain_native_articulation_in_ordinary_actions(self):
  native=[a for bank in ('player_basic','player_actions_eat','player_idles') for a in read_anim(read_game_zip(bank,'anim.bin'))]
  layout=active_registration()
  animated_hair=uses_template() and layout.get('joint_binding')
  alternate_symbols={'arm_upper','arm_lower','leg','torso_pelvis','headbase','headbase_hat'}
  def identity(e):
   symbol=e['symbol'].lower();number=e['frame']
   if symbol in ('hair','hair_hat') and layout.get('rear_hair_foreground'):
    if number in layout['frames'][f'{symbol}/2']['sway_frames'].values():number=2
   if symbol=='leg' and layout.get('consistent_leg_tracks'):
    number%=32
   if symbol in alternate_symbols and number>=32 and (layout.get('asymmetric_limbs') or layout.get('skirt_layers')):
    number-=32
   return symbol,number,e['layer'].lower()
  with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim/klbq_kanami_actions.zip') as archive:
   compiled=read_anim(archive.read('anim.bin'))
  checked=0
  for animation in compiled:
   original=next((a for a in native if animation['name']=='kanami_'+a['name'] and animation['facing']==a['facing']),None)
   if original is None:continue
   self.assertEqual(animation['fps'],original['fps']);self.assertEqual(len(animation['frames']),len(original['frames']))
   for actual_frame,source_frame in zip(animation['frames'],original['frames']):
    source_elements=source_frame['elements']
    actual_elements=[e for e in actual_frame['elements'] if e['symbol'] not in ('kanami_skirt_tail','kanami_shin')]
    if animation['name'].startswith(('kanami_eat','kanami_quick_eat','kanami_feast_eat','kanami_refuseeat')):
     source_elements=[e for e in source_elements if e['symbol']!='swap_object']
    self.assertEqual(len(actual_elements),len(source_elements))
    self.assertCountEqual([identity(e) for e in actual_elements],[identity(e) for e in source_elements])
    # Hair and arms have authored depth for the full-length hairstyle. Match
    # source tracks by identity, retaining duplicate occurrences within a track.
    source_groups={}
    for element in source_elements:source_groups.setdefault(identity(element),[]).append(element)
    for actual in actual_elements:
     source=source_groups[identity(actual)].pop(0)
     # Root/garment angular motion remains native. Limb dimensions and the
     # face basis are authored, with connected translations and sole contact.
     authored=('face','arm_upper','arm_lower','hand','leg','foot','torso','torso_pelvis')
     if animated_hair:authored+=('hair','hair_hat')
     if layout['frames'].get('headbase/0',{}).get('rigid_head'):authored+=('headbase','headbase_hat')
     fields=() if actual['symbol'].lower() in authored else ('a','b','c','d')
     for key in fields:self.assertAlmostEqual(actual[key],source[key],places=5,msg=(animation['name'],actual['symbol'],key))
   checked+=1
  self.assertEqual(checked,25)

 def test_skirt_lining_follows_the_waist_behind_the_legs(self):
  if not active_registration().get('skirt_layers'):
   self.skipTest('Active artwork has a one-piece skirt')
  with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim/klbq_kanami_actions.zip') as archive:
   animations=read_anim(archive.read('anim.bin'))
  checked=0
  for animation in animations:
   if 'string_' in animation['name']:continue
   for frame in animation['frames']:
    elements=frame['elements']
    for depth,tail in enumerate(elements):
     if tail['symbol']!='kanami_skirt_tail':continue
     skirt=next(e for e in elements if e['symbol']=='torso_pelvis')
     self.assertEqual(skirt['frame'],tail['frame']+32)
     self.assertEqual(skirt['layer'],tail['layer'])
     for field in ('a','b','c','d','tx','ty'):self.assertEqual(skirt[field],tail[field])
     self.assertFalse(any(e['symbol'] in ('leg','foot') for e in elements[depth+1:]))
     checked+=1
  self.assertGreater(checked,1000)

 def test_running_foreground_stocking_uses_the_underlying_leg_pose(self):
  if not active_registration().get('stride_layers'):
   self.skipTest('Active artwork uses a single stocking layer')
  with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim/klbq_kanami_actions.zip') as archive:
   animations=read_anim(archive.read('anim.bin'))
  facings=set()
  for animation in animations:
   for frame in animation['frames']:
    elements=frame['elements']
    for depth,shin in enumerate(elements):
     if shin['symbol']!='kanami_shin':continue
     self.assertIn(animation['name'],('kanami_run_pre','kanami_run_loop','kanami_run_pst'))
     self.assertIn(animation['facing'],(8,2))
     self.assertEqual(elements[depth-1]['symbol'],'foot')
     self.assertTrue(any(e['symbol']=='torso_pelvis' for e in elements[depth+1:]))
     keys=('frame','layer','a','b','c','d','tx','ty')
     self.assertTrue(any(e['symbol']=='leg' and all(e[k]==shin[k] for k in keys) for e in elements))
     facings.add(animation['facing'])
  self.assertEqual(facings,{8,2})

 def test_registered_body_canvases_are_not_trimmed_or_refitted(self):
  import json
  from render_kanami_rig import load_build
  folder=registration_path().parent
  layout=json.loads((folder/'registration.json').read_text(encoding='utf8'))['frames']
  built=load_build(ROOT/'art/klbq_kanami/exported/klbq_kanami')
  for key,entry in layout.items():
   symbol,n=key.split('/');f=built[symbol,int(n)]
   original=Image.open(folder/entry['image']).convert('RGBA')
   self.assertEqual(list(original.size),entry['canvas'],key)
   self.assertEqual(f['image'].tobytes(),original.tobytes(),key)
   self.assertEqual([f['x'],f['y']],entry['centre'],key)

 def test_upper_arm_skin_does_not_duplicate_the_clothed_arm(self):
  from render_kanami_rig import load_build
  build=load_build(ROOT/'art/klbq_kanami/exported/klbq_kanami')
  for (name,n),f in build.items():
   if name=='arm_upper_skin':
    self.assertIsNone(f['image'].getchannel('A').getbbox(),('duplicate upper arm',n))

 def test_survival_poses_have_drawable_art_in_actual_animation_tracks(self):
  import json
  from render_kanami_body_v2 import load_exported
  from check_kanami_joint_poses import audit
  build=load_exported(ROOT/'art/klbq_kanami/exported/klbq_kanami')
  layout=active_registration()
  if uses_template() and not layout.get('joint_binding'):
   # The template is also driven directly by unmodified native animations.
   # Exercise their actual symbol/pose references without the legacy exact
   # runtime-retarget alignment assumptions.
   body={'headbase','hair','face','torso','torso_pelvis','arm_upper','arm_lower','hand','leg','foot'}
   banks={'player_idles':'idle_loop','player_basic':'run_loop','player_actions':'dial_loop',
          'player_actions_item':'build_loop','player_groggy':'yawn','player_actions_eat':'eat',
          'player_actions_axe':'chop_loop','player_actions_pickaxe':'pickaxe_loop',
          'player_actions_shovel':'shovel_loop'}
   for bank,name in banks.items():
    with self.subTest(name=name):
     clips=[a for a in read_anim(read_game_zip(bank,'anim.bin')) if a['name']==name]
     self.assertTrue(clips)
     for clip in clips:
      for frame in clip['frames']:
       for e in frame['elements']:
        if e['symbol'] in body:
         key=(e['symbol'],e['frame'])
         self.assertIn(key,build)
         if key!=('hair',3):self.assertIsNotNone(build[key]['image'].getbbox(),key)
   return
  with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim/klbq_kanami_actions.zip') as archive:
   animations=read_anim(archive.read('anim.bin'))
  report,_=audit(build,layout['frames'],animations,all_actions=True)
  self.assertGreater(report['checked'],29000)
  self.assertEqual(set(report['counts']),{'neck','shoulder','elbow','wrist','hip','ankle','waist'})
  self.assertEqual(report['issues'],[],str(report['issues'][:20]))

 def test_boot_cuffs_and_hands_use_their_native_pose_contracts(self):
  import json
  from render_kanami_rig import load_build
  frames=load_build(ROOT/'art/klbq_kanami/exported/klbq_kanami')
  if uses_template():
   from xml.etree import ElementTree as ET
   from build_kanami_template import canvas_from_template
   root=ET.parse(registration_path().with_name('klbq_kanami.scml'))
   for symbol in ('foot','hand'):
    for file in root.findall(f'./folder[@name="{symbol}"]/file'):
     number=int(Path(file.get('name')).stem.rsplit('-',1)[-1]);frame=frames[symbol,number]
     size,centre=canvas_from_template(file)
     self.assertEqual(size,(frame['w'],frame['h']))
     for a,b in zip(centre,(frame['x'],frame['y'])):self.assertAlmostEqual(a,b,places=6)
     self.assertIsNotNone(frame['image'].getbbox())
   return
  layout=json.loads((ROOT/'art/klbq_kanami/body-v2/registration.json').read_text(encoding='utf8'))['frames']
  for n in range(8):
   entry=layout['foot/'+str(n)];ax,ay=entry['local_anchors'][0]
   frame=frames['foot',n];alpha=frame['image'].getchannel('A')
   x=round(frame['w']/2-frame['x']+ax);y=round(frame['h']/2-frame['y']+ay)
   self.assertTrue(alpha.crop((x-3,y-3,x+4,y+4)).getbbox(),('missing ankle opening',n))
  native=next(s['frames'] for s in read_build(read_game_zip('wilson','build.bin'))['symbols'] if s['name']=='hand')
  for reference in native:
   number=reference['frame'];box=frames['hand',number]['image'].getchannel('A').getbbox()
   self.assertLessEqual(box[3]-box[1],reference['h'],('hand exceeds its native pose envelope',number))

 def test_crossbow_burst_keeps_native_standing_body_and_hand_anchor(self):
  import math
  with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim/klbq_kanami_actions.zip') as z:
   bound=read_anim(z.read('anim.bin'))
   bursts=[a for a in bound if a['name']=='kanami_crossbow_shoot']
  self.assertEqual(len(bursts),3)
  for a in bursts:
   idle=next(v for v in bound if v['name']=='kanami_idle_loop' and v['facing']==a['facing'])['frames'][0]
   # Compiled symbol names are case-insensitive hashes; the local reader's
   # reverse-name registry can resolve an uppercase native name in lowercase.
   body=lambda f:[dict(e,symbol=e['symbol'].lower(),layer=e['layer'].lower())
                  for e in f['elements'] if e['symbol']!='swap_object']
   anchor=next(e for e in idle['elements'] if e['symbol']=='swap_object')
   for f in a['frames']:
    self.assertEqual(body(f),body(idle),a['facing'])
    weapon=next(e for e in f['elements'] if e['symbol']=='swap_object')
    self.assertLessEqual(math.dist((weapon['tx'],weapon['ty']),(anchor['tx'],anchor['ty'])),2.001)

 def test_rifle_fire_keeps_a_grounded_pose_and_recoils_about_the_grip(self):
  with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim/klbq_kanami_actions.zip') as z:
   animations=read_anim(z.read('anim.bin'))
  shots=[a for a in animations if a['name']=='kanami_shoot']
  self.assertEqual(len(shots),3)
  for shot in shots:
   idle=next(a for a in animations if a['name']=='kanami_idle_loop' and a['facing']==shot['facing'])['frames'][0]
   self.assertEqual(len(shot['frames']),17)
   for f in shot['frames']:
    for e,standing in zip(f['elements'],idle['elements']):
     if e['symbol']=='swap_object':
      self.assertEqual((e['tx'],e['ty']),(standing['tx'],standing['ty']))
     else:self.assertEqual(e,standing,('shot moves body instead of weapon',shot['facing'],e['symbol']))

 def test_all_held_weapons_cover_native_idle_and_eating_symbol_frames(self):
  needed=set()
  for bank in ('player_idles','player_actions_eat'):
   for a in read_anim(read_game_zip(bank,'anim.bin')):
    if a['name'] not in ('idle_loop','eat','quickeat'):continue
    needed.update(e['frame'] for f in a['frames'] for e in f['elements'] if e['symbol']=='swap_object')
  self.assertTrue(needed)
  for name in ('blade','crossbow','requiem'):
   with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim'/('swap_klbq_'+name+'.zip')) as z:
    frames=next(s['frames'] for s in read_build(z.read('build.bin'))['symbols'] if s['name']=='swap_object')
   for frame in needed:
    self.assertTrue(any(f['frame']<=frame<f['frame']+f['duration'] for f in frames),(name,frame))
 def test_backpack_and_ammo_inventory_regions_use_native_sixty_four_pixels(self):
  from xml.etree import ElementTree as ET
  atlas=ET.parse(ROOT/'mods/klbq_kanami/images/klbq_kanami_items.xml')
  for key in ('klbq_singularity','klbq_ammo_heart','klbq_ammo_fate','klbq_ammo_doom','klbq_imprint_tool'):
   entry=next(e for e in atlas.findall('.//Element') if e.get('name')==key+'.tex')
   width=(float(entry.get('u2'))-float(entry.get('u1')))*1024+1
   height=(float(entry.get('v2'))-float(entry.get('v1')))*256+1
   self.assertAlmostEqual(width,64);self.assertAlmostEqual(height,64)
 def test_turnaround_preserves_published_forms(self):
  if not active_registration().get('original_forms'):
   self.skipTest('The active artwork uses a different pipeline')
  from io import BytesIO
  from build_kanami_template import FORMS_ARCHIVE, FORMS_ARCHIVE_SHA256
  self.assertEqual(hashlib.sha256(FORMS_ARCHIVE.read_bytes()).hexdigest(),FORMS_ARCHIVE_SHA256)
  def released(path):
   with zipfile.ZipFile(FORMS_ARCHIVE) as archive:
    return archive.read(path)
  for path in ('anim/klbq_kanami_string.zip','anim/ghost_klbq_kanami_build.zip',
               'images/avatars/avatar_ghost_klbq_kanami.xml','images/avatars/avatar_ghost_klbq_kanami.tex'):
   target='mods/klbq_kanami/'+path
   self.assertEqual(hashlib.sha256((ROOT/target).read_bytes()).digest(),hashlib.sha256(released(target)).digest(),path)
  target='mods/klbq_kanami/anim/klbq_kanami_actions.zip'
  def paper_clips(archive):
   return {(c['name'],c['facing']):c for c in read_anim(archive.read('anim.bin')) if c['name'].startswith('kanami_string_')}
  with zipfile.ZipFile(BytesIO(released(target))) as original, zipfile.ZipFile(ROOT/target) as active:
   expected=paper_clips(original)
   self.assertEqual(len(expected),9)
   self.assertEqual(paper_clips(active),expected)

 def test_paper_uses_front_for_sides_and_distinct_back(self):
  anims=read_anim(read_game_zip('player_idles','anim.bin'))
  folder=ROOT/'art/klbq_kanami/exported/klbq_kanami_string'
  hashes=[]
  for facing in (8,5,2):
   idle=next(a for a in anims if a['name']=='idle_loop' and a['facing']==facing)
   torso=next(e for e in idle['frames'][0]['elements'] if e['symbol']=='torso')
   im=Image.open(folder/('torso_'+str(torso['frame'])+'.png')).convert('RGBA')
   self.assertTrue(im.getchannel('A').getbbox())
   hashes.append(hashlib.sha256(im.tobytes()).hexdigest())
  self.assertEqual(hashes[0],hashes[1],'Side movement must keep the front paper view')
  self.assertNotEqual(hashes[0],hashes[2],'The rear paper view must remain distinct')
 def test_runtime_animation_archives_contain_compiled_binary(self):
  for path in (ROOT/'mods/klbq_kanami/anim').glob('*.zip'):
   with self.subTest(path=path.name),zipfile.ZipFile(path) as archive:
    for member,magic in [('build.bin',b'BILD'),('anim.bin',b'ANIM')]:
     if member in archive.namelist():self.assertEqual(archive.read(member)[:4],magic)
    self.assertTrue('build.bin' in archive.namelist() or 'anim.bin' in archive.namelist())
 def test_ghost_idle_has_visible_original_art(self):
  idle=next(a for a in read_anim(read_game_zip('player_ghost_withhat','anim.bin')) if a['name']=='idle')
  folder=ROOT/'art/klbq_kanami/exported/ghost_klbq_kanami_build'
  for frame in idle['frames']:
   visible=False
   for element in frame['elements']:
    path=folder/(element['symbol']+'_'+str(element['frame'])+'.png')
    if path.exists() and Image.open(path).convert('RGBA').getchannel('A').getbbox():visible=True
   self.assertTrue(visible,'Every idle frame needs visible artwork on an animated symbol')

if __name__=='__main__':unittest.main(verbosity=2)
