import math
import unittest
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw

from build_kanami_template import canvas_from_template, register_sprite


class TemplateRegistration(unittest.TestCase):
    def test_front_stride_softens_wide_steps_and_preserves_boot_angle(self):
        from build_kanami_template import ease_front_stride

        layout = {
            'leg/0': {'image': 'leg/leg-0.png', 'local_anchors': [[0, 0], [0, 50]]},
            'foot/0': {'image': 'foot/foot-0.png', 'local_anchors': [[0, 0], [0, 1]]},
        }
        for lateral, expected in [(40., 36.), (-40., -36.), (5., 5.)]:
            with self.subTest(lateral=lateral):
                leg = dict(symbol='leg', frame=0, layer='leg', a=1., b=0.,
                           c=lateral / 50, d=.6, tx=3., ty=11.)
                shin = dict(leg, symbol='kanami_shin')
                boot = dict(leg, symbol='foot', tx=3. + lateral, ty=41.)
                original_boot = boot.copy()
                ease_front_stride({'frames': [{'elements': [leg, shin, boot]}]}, layout)
                for part in (leg, shin):
                    self.assertAlmostEqual(part['c'] * 50, expected)
                    self.assertEqual((part['tx'], part['ty'], part['d']), (3., 11., .6))
                self.assertEqual(boot, dict(original_boot, tx=3. + expected))

    def test_keep_template_canvas_and_bottom_origin(self):
        node = ET.fromstring('<file width="100" height="80" pivot_x="0.40" pivot_y="0.25"/>')
        size, centre = canvas_from_template(node)
        self.assertEqual(size, (100, 80))
        self.assertEqual(centre, (10.0, -20.0))

    def test_klei_foot_can_pivot_outside_the_image(self):
        foot = ET.fromstring('<file width="36" height="36" pivot_x="-0.25" pivot_y="0.5"/>')
        self.assertEqual(canvas_from_template(foot), ((36, 36), (27.0, 0.0)))

    def test_opaque_art_is_placed_in_symbol_coordinates(self):
        image = Image.new('RGBA', (34, 40))
        ImageDraw.Draw(image).rectangle((4, 5, 13, 24), fill=(194, 78, 138, 255))
        registered = register_sprite(image, (100, 80), (10, -20), (-4, 0, 6, 20))
        self.assertEqual(registered.getbbox(), (36, 60, 46, 80))
        self.assertEqual(registered.getpixel((40, 65)), (194, 78, 138, 255))

    def test_reject_art_outside_spriter_canvas(self):
        image = Image.new('RGBA', (16, 16), 'pink')
        with self.assertRaisesRegex(ValueError, 'canvas'):
            register_sprite(image, (20, 20), (0, 0), (-20, -5, 5, 5))

    def test_intentionally_transparent_parts_keep_canvas(self):
        image = Image.new('RGBA', (4, 4))
        registered = register_sprite(image, (100, 80), (0, 0), None)
        self.assertEqual(registered.size, (100, 80))
        self.assertIsNone(registered.getbbox())

    def test_hair_moves_around_its_pinned_root(self):
        from build_kanami_template import animate_secondary

        pivot = (4, 13)
        hair = dict(symbol='hair', frame=1, a=-1, b=0, c=0, d=1, tx=30, ty=-90)
        clip = dict(name='kanami_run_loop', facing=5,
                    frames=[dict(elements=[dict(hair)]) for _ in range(12)])
        animate_secondary(clip, {'hair/1': {'hair_pivot': pivot}})
        tips = []
        for frame in clip['frames']:
            e = frame['elements'][0]
            root = (e['a'] * pivot[0] + e['c'] * pivot[1] + e['tx'],
                    e['b'] * pivot[0] + e['d'] * pivot[1] + e['ty'])
            self.assertLess(math.dist(root, (26, -77)), 1e-7)
            tips.append(e['d'] * 120 + e['ty'])
        self.assertGreater(max(tips) - min(tips), 1)

    def test_compiled_idle_keeps_both_boots_still(self):
        from build_kanami_template import ROOT, active_source
        from inspect_dst_assets import read_anim
        from retarget_kanami_body import support_height
        import json, zipfile
        registration=json.loads((active_source()/'registration.json').read_text(encoding='utf8'))
        if not registration.get('planted_idle'):
            self.skipTest('Planted turnaround artwork is not the active source')
        with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim/klbq_kanami_actions.zip') as archive:
            clips=[c for c in read_anim(archive.read('anim.bin')) if c['name']=='kanami_idle_loop']
        self.assertEqual({c['facing'] for c in clips},{8,5,2})
        for clip in clips:
            first=None
            for frame in clip['frames']:
                pair=[e for e in frame['elements'] if e['symbol']=='foot']
                self.assertEqual(len(pair),2)
                if first is None:
                    first=pair
                self.assertEqual(pair,first)
                heights=[support_height(e,registration['frames'][f"foot/{e['frame']}"]['support_points']) for e in pair]
                self.assertLess(abs(heights[0]-heights[1]),.1)

    def test_side_skirt_has_no_palm_and_legs_own_the_holster(self):
        from build_kanami_template import SOURCE
        from paint_kanami_turnaround import VIEWS,costume,isolate_sheet,shape
        from PIL import Image
        import numpy as np
        with Image.open(SOURCE.parent/'body-turnaround/turnaround-reference.png') as ref:
            sheet=isolate_sheet(ref)
        v=VIEWS[1]
        _,panel=costume(sheet,1,shape(sheet,v['torso']),shape(sheet,v['skirt']))
        x=np.asarray(panel.crop((830,650,853,666))).astype(int)
        self.assertTrue((x[:,:,3]==255).all())
        self.assertTrue((x[:,:,0]-x[:,:,2]<8).all(), 'peach hand still painted on the white skirt')
        self.assertIsNone(panel.crop((875,711,893,743)).getbbox(), 'thigh holster still attached to skirt')

    def test_front_hair_has_no_fixed_fist(self):
        from build_kanami_template import SOURCE
        from paint_kanami_turnaround import VIEWS, isolate_sheet, shape, curtain
        import numpy as np
        art=SOURCE.parent/'body-turnaround'
        with Image.open(art/'turnaround-reference.png') as ref, Image.open(art/'hair-underpaint.png') as back:
            sheet=isolate_sheet(ref); v=VIEWS[0]
            hair=curtain(sheet,v,0,[shape(sheet,v[k]) for k in ('head','torso','skirt')],back)
        for left in (174,408):
            pixels=np.asarray(hair.crop((left,649,left+24,667))).astype(int)
            skin=(pixels[:,:,0]>190)&(pixels[:,:,0]-pixels[:,:,2]>10)&(pixels[:,:,3]>100)
            self.assertFalse(skin.any(), 'palm visible in the hair without a hand track')

    def test_compiled_curtain_and_asymmetric_leg_ownership(self):
        from build_kanami_template import ROOT, active_source
        from inspect_dst_assets import read_anim
        from retarget_kanami_body import anchor
        import json, zipfile
        art=json.loads((active_source()/'registration.json').read_text(encoding='utf8'))
        if not art.get('consistent_leg_tracks'):
            self.skipTest('Requires the revised turnaround')
        with zipfile.ZipFile(ROOT/'mods/klbq_kanami/anim/klbq_kanami_actions.zip') as archive:
            clips=read_anim(archive.read('anim.bin'))
        for clip in clips:
            if 'string_' in clip['name']:
                continue
            for f in clip['frames']:
                elements=f['elements']
                legs=[e for e in elements if e['symbol']=='leg']
                sides=[(e['frame']//32)%2 for e in legs]
                self.assertEqual(sorted(sides),[0,1],clip['name'])
                if clip['facing']==5 and {e['layer'].lower() for e in legs}=={'arm_lower','arm_upper'}:
                    self.assertEqual(legs[sides.index(0)]['layer'].lower(),'arm_upper')
                if clip['name'] in ('kanami_dial_loop','kanami_eat','kanami_idle_loop') and clip['facing'] in (8,255):
                    xs=[anchor(e,art['frames'],0)[0] for e in legs]
                    self.assertLess(xs[sides.index(0)],xs[sides.index(1)])
                hair=next((i for i,e in enumerate(elements) if e['symbol']=='hair' and
                           (e['frame']==2 or 40<=e['frame']<=45)),None)
                if hair is not None:
                    self.assertTrue(all(i>hair for i,e in enumerate(elements) if e['symbol'] in
                        ('torso','torso_pelvis','arm_upper','arm_lower','hand','leg','foot','kanami_shin')))


if __name__ == '__main__':
    unittest.main()
