"""Register Kanami's original cutouts on the Extended Sample Character canvas."""
import argparse
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import shutil
import subprocess
from xml.etree import ElementTree as ET
import zipfile

import numpy as np
from PIL import Image

from build_kanami_assets import add_frame, anim_xml, atlas, fit, make_spriter, trim
from build_kanami_body_v2 import ROOT, compile_candidate, make_actions
from calibrate_kanami_face import matrix
from inspect_dst_assets import GAME, read_anim, read_build, read_game_zip
from render_kanami_body_v2 import visible
from retarget_kanami_body import anchor, local_anchor


STAGE = Path('D:/SOFTWARE/CodexData/temp/kanami_template_body')
SOURCE = ROOT / 'art/klbq_kanami/body-template'
BODY = 'klbq_kanami'
ACTIONS = 'klbq_kanami_actions'
PAPER = 'klbq_kanami_string'
GHOST = 'ghost_klbq_kanami_build'
FORMS_RELEASE = '7e4679ad2f9d19f7fd1d8f90f5fc816189016ddb'
FORMS_ARCHIVE = SOURCE.parent / 'release-bases/3.0.0-forms.zip'
FORMS_ARCHIVE_SHA256 = '4bd29cdffcb3c2f5ffdee80f06c9abea4ea4fb6146c7d2bb7f83d763a3c0ad05'
EXTRA_PNGS = ('paper_front', 'paper_side', 'paper_back', 'ghost', 'portrait')


def active_source():
    root = SOURCE.parent
    marker = root / 'body-pipeline.json'
    if not marker.is_file():
        return SOURCE
    state = json.loads(marker.read_text(encoding='utf8'))
    if state.get('active') != 'body-template':
        return SOURCE
    registration = (root / state['source']).resolve()
    if registration.name != 'registration.json' or registration.parent.parent != root.resolve():
        raise ValueError('Template registration must be in a character artwork directory')
    return registration.parent


def canvas_from_template(node):
    w, h = int(node.attrib['width']), int(node.attrib['height'])
    px, py = float(node.get('pivot_x', '0')), float(node.get('pivot_y', '1'))
    if min(w, h) <= 0 or not (math.isfinite(px) and math.isfinite(py)):
        raise ValueError('Invalid template canvas or pivot: ' + str(node.attrib))
    return (w, h), (round(w * (0.5 - px), 8), round(h * (py - 0.5), 8))


def read_template(archive):
    template_path = '*/esctemplate/exported/esctemplate/esctemplate.scml'
    data = subprocess.check_output(['tar.exe', '-xOf', str(archive), '--include', template_path])
    root = ET.fromstring(data)
    frames = {}
    for folder in root.findall('folder'):
        for node in folder.findall('file'):
            symbol = folder.attrib['name'].lower()
            number = int(Path(node.attrib['name']).stem.rsplit('-', 1)[-1])
            key = f'{symbol}/{number}'
            if key in frames:
                raise ValueError('Duplicate template frame: ' + key)
            frames[key] = canvas_from_template(node)
    return frames, hashlib.sha256(data).hexdigest()


def register_sprite(image, size, centre, bounds):
    out = Image.new('RGBA', size)
    alpha = image.getchannel('A').getbbox()
    if alpha is None or bounds is None:
        return out
    x, y = (centre[i] - size[i] / 2 for i in range(2))
    l, t, r, b = (round(n - (x if i % 2 == 0 else y)) for i, n in enumerate(bounds))
    if not (0 <= l < r <= size[0] and 0 <= t < b <= size[1]):
        raise ValueError(f'Artwork bounds {bounds} exceed canvas {size} at {centre}')
    patch = image.crop(alpha).resize((r - l, b - t), Image.Resampling.LANCZOS)
    out.alpha_composite(patch, (l, t))
    return out


def local_bounds(box, size, centre):
    return tuple(n + centre[i % 2] - size[i % 2] / 2 for i, n in enumerate(box))


def register_art(out, template, template_hash, painted):
    instructions = json.loads((painted / 'placements.json').read_text(encoding='utf8'))
    current = read_build(read_game_zip('wilson', 'build.bin'))
    records = {}
    for group in current['symbols']:
        symbol = group['name']
        for native in group['frames']:
            number = native['frame']
            key = f'{symbol}/{number}'
            source = instructions[key]
            size = (round(native['w']), round(native['h']))
            centre = (native['x'], native['y'])
            fitted_size, fitted_centre = template.get(key.lower(), (size, centre))
            original = Image.new('RGBA', (1, 1))
            bounds = source.get('bounds')
            if bounds is not None:
                source_path = (painted / source['image']).resolve()
                if not source_path.is_relative_to(painted.resolve()):
                    raise ValueError('Painting path escapes new artwork directory: ' + key)
                with Image.open(source_path) as im:
                    original = im.convert('RGBA')
                if original.getbbox() is None:
                    raise ValueError('Painted sprite is empty: ' + key)
            # Increasing only canvas extent keeps every existing placement in local coordinates.
            geometry = 'template' if key.lower() in template else 'installed native build'
            if bounds:
                origin = tuple(fitted_centre[i] - fitted_size[i] / 2 for i in range(2))
                left = min(0, int(bounds[0] - origin[0]) - 2)
                top = min(0, int(bounds[1] - origin[1]) - 2)
                right = max(fitted_size[0], round(bounds[2] - origin[0]) + 2)
                bottom = max(fitted_size[1], round(bounds[3] - origin[1]) + 2)
                if (left, top, right, bottom) != (0, 0, *fitted_size):
                    fitted_size = (right - left, bottom - top)
                    fitted_centre = (origin[0] + (left + right) / 2, origin[1] + (top + bottom) / 2)
                    geometry += ' with transparent padding'
            sprite = register_sprite(original, fitted_size, fitted_centre, bounds)
            filename = f'{symbol}/{symbol}-{number}.png'
            path = out / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            sprite.save(path)
            records[key] = {'image': filename, 'canvas': fitted_size, 'centre': fitted_centre,
                            'duration': native['duration'], 'geometry': geometry,
                            'semantic': source['semantic'], 'empty': bounds is None}
    manifest = {'template_scml_sha256': template_hash, 'template_version': '1.2.3',
                'game_version': (GAME / 'version.txt').read_text().strip(), 'frames': records}
    (out / 'registration.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    for name in EXTRA_PNGS:
        with Image.open(painted / (name + '.png')) as im:
            im.save(out / (name + '.png'))


def make_build(art, manifest):
    build = ET.Element('Build', name=BODY)
    symbols, sprites = {}, {}
    atlas_images = {}
    for key, e in manifest['frames'].items():
        symbol, number = key.split('/')
        path = (art / e['image']).resolve()
        if not path.is_relative_to(art.resolve()):
            raise ValueError('Sprite escapes artwork directory: ' + key)
        with Image.open(path) as src:
            sprite = src.convert('RGBA')
        if list(sprite.size) != e['canvas'] or (sprite.getbbox() is None) != e['empty']:
            raise ValueError('Sprite differs from declared canvas or visibility: ' + key)
        if symbol not in symbols:
            symbols[symbol] = ET.SubElement(build, 'Symbol', name=symbol)
        name = f'{symbol}_{number}'
        # Hat/normal hair and many neutral poses share the same pixels. The
        # build can reference one atlas cell while retaining each own pivot.
        image_name = name
        if manifest.get('rear_hair_foreground'):
            fingerprint = (sprite.size, hashlib.sha256(sprite.tobytes()).digest())
            image_name = atlas_images.setdefault(fingerprint, name)
        x, y = e['centre']
        w, h = e['canvas']
        ET.SubElement(symbols[symbol], 'Frame', framenum=number, duration=str(e['duration']),
                      x=str(x), y=str(y), w=str(w), h=str(h), image=image_name)
        sprites[name + '.png'] = sprite
    return build, sprites


def animate_secondary(clip, layout):
    """Animate the lower hair about its attachment, preserving native timing."""
    name = clip['name'].removeprefix('kanami_')
    if name not in ('idle_loop', 'run_loop', 'run_pre', 'run_pst', 'careful_walk', 'idle_walk', 'dial_loop'):
        return
    frames = clip['frames']
    for index, frame in enumerate(frames):
        phase = math.tau * index / len(frames)
        if name in ('idle_loop', 'dial_loop'):
            sway = 1.8 * math.sin(phase)
        elif name in ('run_pre', 'run_pst'):
            travel = index / max(1, len(frames) - 1)
            blend = travel if name == 'run_pre' else 1 - travel
            sway = (6.0 if clip['facing'] == 5 else 0.0) * blend
        else:
            amplitude = 5.0 if name == 'run_loop' else 2.8
            trail = 6.0 if name == 'run_loop' and clip['facing'] == 5 else 0.0
            sway = trail + amplitude * math.sin(phase)
        cosine, sine = math.cos(math.radians(sway)), math.sin(math.radians(sway))
        for element in frame['elements']:
            if element['symbol'].lower() not in ('hair', 'hair_hat'):
                continue
            entry = layout.get(f"{element['symbol'].lower()}/{element['frame']}", {})
            if 'sway_frames' in entry:
                shift = max(-6,min(6,2*round(sway/2)))
                if shift:
                    element['frame'] = entry['sway_frames'][str(shift)]
                continue
            if 'hair_pivot' not in entry:
                continue
            x, y = entry['hair_pivot']
            a, b, c, d = (element[key] for key in ('a', 'b', 'c', 'd'))
            element['a'], element['c'] = a * cosine + c * sine, c * cosine - a * sine
            element['b'], element['d'] = b * cosine + d * sine, d * cosine - b * sine
            element['tx'] += (a - element['a']) * x + (c - element['c']) * y
            element['ty'] += (b - element['b']) * x + (d - element['d']) * y


def costume_view(frame):
    # A side-facing tool swing can borrow a front pelvis for one key while
    # the head, near leg and far leg stay in profile.
    head=next((e for e in frame['elements'] if e['symbol']=='headbase'),None)
    if head and head['frame'] in (0,1,2,4):
        return 0 if head['frame']==4 else head['frame']
    pelvis=next((e for e in frame['elements'] if e['symbol']=='torso_pelvis'),None)
    return 1 if not pelvis or pelvis['frame']==9 else min(pelvis['frame']//3,2)


def right_leg_tracks(clip, layout):
    """Resolve the costume side for an authored pair of tracks across a shot."""
    from itertools import groupby
    samples = []
    for frame in clip['frames']:
        legs = [e for e in frame['elements'] if e['symbol'] == 'leg']
        pelvis = next((e for e in frame['elements'] if e['symbol'] == 'torso_pelvis'), None)
        if len(legs) != 2 or pelvis is None:
            samples.append((None, None, 0))
            continue
        # The all-direction bank contains front-facing dialogue and food clips.
        # Use the drawing on this shot, including the front-facing revive pose.
        view = costume_view(frame)
        names = tuple(e['layer'].lower() for e in legs)
        inverse = np.linalg.inv(matrix(pelvis))
        hips = [(inverse @ np.r_[anchor(e, layout, 0), 1])[:2] for e in legs]
        if clip['facing']==5 and set(names)=={'arm_upper','arm_lower'}:
            vote = 100 if names[0]=='arm_upper' else -100
        elif view == 1:
            if {e['frame'] for e in legs} == {1, 2}:
                vote = 100 if legs[0]['frame'] == 1 else -100
            else:
                vote = hips[0][1] - hips[1][1]
        else:
            vote = (hips[0][0] - hips[1][0]) * (1 if view == 2 else -1)
        samples.append(((view, names), legs, vote))
    result = []
    for signature, group in groupby(samples, key=lambda row: row[0]):
        rows = list(group)
        if signature is None:
            result.extend([None] * len(rows))
            continue
        # Crossed knees, mirrored individual sprites and temporary recoil
        # cannot change the leg that wears the strap mid-track.
        right_index = 0 if np.median([row[2] for row in rows]) > 0 else 1
        result.extend(legs[right_index] for _, legs, _ in rows)
    return result


def dress_limbs(clip, layout, *, order_rear=False):
    """Choose the one-piece sleeve and the unstrapped leg on their proper side."""
    native_front_stride = clip['facing']==8 and clip['name'] in FRONT_RUN_CLIPS
    for frame, right_leg in zip(clip['frames'], right_leg_tracks(clip, layout), strict=True):
        view = costume_view(frame)
        for e in frame['elements']:
            symbol = e['symbol']
            if symbol not in ('arm_upper', 'arm_lower', 'leg'):
                continue
            alternate = e['frame'] + 32
            if f'{symbol}/{alternate}' not in layout:
                continue
            if symbol == 'leg':
                other_side = right_leg is not None and e is not right_leg
                # Bent poses are shared by several native views. Choose both
                # the drawing direction and the physical side independently.
                offset = 64 if view==2 else 128 if view==0 else 0
                if native_front_stride:
                    offset = 0
                target = e['frame']+offset+(32 if other_side else 0)
                if f'leg/{target}' in layout:
                    e['frame']=target
                    continue
            else:
                other_side = e['layer'].lower() in ('arm_normal', 'arm_carry')
            if other_side:
                e['frame'] = alternate
        # The scalp overlaps the hanging hair at its root in the rear drawing.
        hair = next((e for e in frame['elements'] if e['symbol'] == 'hair' and e['frame'] == 2), None)
        if hair is not None and not order_rear:
            for head in [e for e in frame['elements'] if e['symbol'] in ('headbase', 'headbase_hat')]:
                frame['elements'].remove(head)
                frame['elements'].insert(frame['elements'].index(hair), head)


def bind_hair_to_head(clip, offsets):
    """Attach the hair to the same head pivot even in clips with a native scalp offset."""
    for frame in clip['frames']:
        elements = frame['elements']
        head = next((element for element in elements if element['symbol'] == 'headbase'), None)
        if head is None:
            continue
        view = '0' if head['frame'] == 4 else str(head['frame'])
        if view not in offsets:
            continue
        rear = []
        for hair in elements:
            if hair['symbol'] not in ('hair', 'hair_hat') or str(hair['frame']) != view:
                continue
            transform = matrix(head) @ offsets[view]
            hair.update(a=transform[0, 0], b=transform[1, 0], c=transform[0, 1],
                        d=transform[1, 1], tx=transform[0, 2], ty=transform[1, 2])
            rear.append(hair)
        if rear:
            frame['elements'] = [element for element in elements if element not in rear] + rear


def layer_skirt(clip, layout):
    """Keep the overskirt in front and put its long lining behind the legs."""
    for frame in clip['frames']:
        elements = frame['elements']
        pelvis = next((e for e in elements if e['symbol'] == 'torso_pelvis'), None)
        if pelvis is None or f"kanami_skirt_tail/{pelvis['frame']}" not in layout:
            continue
        tail = dict(pelvis, symbol='kanami_skirt_tail')
        pelvis['frame'] += 32
        depth = max((i for i, e in enumerate(elements) if e['symbol'] in ('leg', 'foot')),
                    default=elements.index(pelvis))
        elements.insert(depth+1, tail)


def layer_running_steps(clip, layout):
    """Show the near raised calf and shoe along the front of the skirt."""
    if clip['name'] not in ('kanami_run_pre', 'kanami_run_loop', 'kanami_run_pst'):
        return
    for frame in clip['frames']:
        elements = frame['elements']
        pelvis = next((e for e in elements if e['symbol'] == 'torso_pelvis'), None)
        if pelvis is None:
            continue
        legs = [e for e in elements if e['symbol'] == 'leg']
        feet = [e for e in elements if e['symbol'] == 'foot']
        for leg in legs:
            if not feet or f"kanami_shin/{leg['frame']}" not in layout:
                continue
            hip, ankle = (anchor(leg, layout, index) for index in (0, 1))
            # Forward/back facings compress the stride. Keep the planted leg
            # under the skirt and reveal the lifted leg only outside the hip.
            lateral, vertical = ankle - hip
            if clip['facing'] not in (8, 2) or abs(lateral) < 13 or vertical > 42 or vertical < -18:
                continue
            foot = min(feet, key=lambda e: np.linalg.norm(anchor(e, layout, 0) - ankle))
            if np.linalg.norm(anchor(foot, layout, 0) - ankle) > .1:
                continue
            feet.remove(foot)
            elements.remove(foot)
            depth = elements.index(pelvis)
            elements[depth:depth] = [foot, dict(leg, symbol='kanami_shin')]


FRONT_RUN_CLIPS = ('kanami_run_pre', 'kanami_run_loop', 'kanami_run_pst')


def ease_front_stride(clip, layout):
    """Retain the original run keys and soften only the largest lateral reaches."""
    for frame in clip['frames']:
        elements = frame['elements']
        boots = [e for e in elements if e['symbol'] == 'foot']
        for leg in (e for e in elements if e['symbol'] == 'leg'):
            pose = layout[f"leg/{leg['frame']}"]
            joint = local_anchor(pose, 0)
            axis = local_anchor(pose, 1) - joint
            hip, ankle = (anchor(leg, layout, i) for i in (0, 1))
            boot = min(boots, key=lambda e: np.linalg.norm(anchor(e, layout, 0) - ankle))
            boots.remove(boot)
            reach = ankle[0] - hip[0]
            weight = np.clip((abs(reach) - 8.) / 22., 0., 1.)
            dx = -.10 * reach * weight * weight * (3. - 2. * weight)
            if not dx:
                continue
            # Leave the hip pinned. Change only the horizontal projection
            # along the limb. Vertical motion and the boot's angle stay native.
            delta = dx * axis / (axis @ axis)
            keys = ('frame','layer','a','b','c','d','tx','ty')
            shins = [e for e in elements if e['symbol']=='kanami_shin'
                     and all(e[k]==leg[k] for k in keys)]
            for part in [leg, *shins]:
                part['a'] += delta[0]
                part['c'] += delta[1]
                part['tx'] -= delta @ joint
            boot['tx'] += dx


def blink_heads(clip, layout, blink_faces):
    for frame in clip['frames']:
        elements = frame['elements']
        if not any(e['symbol'] == 'face' and e['frame'] in blink_faces for e in elements):
            continue
        for element in elements:
            if element['symbol'] in ('headbase', 'headbase_hat'):
                closed = element['frame'] + 32
                if f"{element['symbol']}/{closed}" in layout:
                    element['frame'] = closed


def align_profile_stance(clip, layout):
    if clip['facing'] != 5 or clip['name'] not in (
            'kanami_idle_loop', 'kanami_shoot', 'kanami_crossbow_shoot'):
        return
    for frame in clip['frames']:
        legs = [e for e in frame['elements'] if e['symbol'] == 'leg']
        feet = [e for e in frame['elements'] if e['symbol'] == 'foot']
        if len(legs) != 2 or len(feet) != 2:
            continue
        near, far = legs
        near_ankle, far_ankle = [anchor(leg, layout, 1) for leg in (near, far)]
        far_boot = min(feet, key=lambda e: np.linalg.norm(anchor(e, layout, 0) - far_ankle))
        shift = (near_ankle[0] - far_ankle[0]) * .78
        far['tx'] += shift
        far_boot['tx'] += shift


def animate_paper(clip):
    """Glide on a short loop and flex on entry and exit."""
    name = clip['name'].removeprefix('kanami_string_')
    if name == 'idle':
        torso = next(e for e in clip['frames'][0]['elements'] if e['symbol'] == 'torso')
        clip['frames'] = [dict(clip['frames'][0], elements=[dict(torso)]) for _ in range(24)]
    for index, frame in enumerate(clip['frames']):
        phase = math.tau * index / len(clip['frames'])
        for element in frame['elements']:
            if name == 'idle':
                element['ty'] -= 2.5 * (1 - math.cos(phase))
                element['tx'] += 1.6 * math.sin(phase)
            else:
                flex = 1 - .14 * math.sin(math.pi * index / (len(clip['frames']) - 1)) ** 2
                element['a'] *= flex
                element['c'] *= flex
                element['tx'] *= flex


def plant_idle(clip, layout):
    """Plant the boots in the breathing loop and in shots using that stance."""
    if clip['name'] not in ('kanami_idle_loop','kanami_shoot','kanami_crossbow_shoot'):
        return
    targets=None
    for frame in clip['frames']:
        legs=[e for e in frame['elements'] if e['symbol']=='leg']
        boots=[e for e in frame['elements'] if e['symbol']=='foot']
        if len(boots)!=2 or len(legs)!=2:
            raise ValueError('Unexpected idle leg tracks')
        if clip['facing'] in (8,2):
            # Keep the gloved hands visible over the flared skirt, as drawn
            # in the turnaround. The upper sleeves still tuck under the top.
            elements=frame['elements']
            hands=[e for e in elements if e['symbol'] in ('hand','arm_lower','arm_lower_cuff','swap_object')]
            elements[:]=[e for e in elements if e not in hands]
            skirt=next(i for i,e in enumerate(elements) if e['symbol']=='torso_pelvis')
            elements[skirt:skirt]=hands
        pairs=[]
        for leg in legs:
            ankle=anchor(leg,layout,1)
            boot=min(boots,key=lambda b:np.linalg.norm(anchor(b,layout,0)-ankle))
            boots.remove(boot); pairs.append((leg,boot))
        if targets is None:
            targets=[matrix(b).copy() for _,b in pairs]
            heights=[]
            for mat,(_,b) in zip(targets,pairs):
                pts=np.asarray(layout[f"foot/{b['frame']}"]['support_points'])
                heights.append(max((mat[1,:2]@pts.T)+mat[1,2]))
            for i in range(2):
                targets[i][1,2]+=max(heights)-heights[i]
            if clip['facing']==5:
                # The side drawing shows the far shoe behind the near one.
                # The two native foot slots have different local origins.
                n,f=(layout[f"foot/{b['frame']}"] for _,b in pairs)
                targets[1][:2,:2]=targets[0][:2,:2]
                targets[1][:2,2]=(targets[0]@np.r_[local_anchor(n,0),1])[:2]-targets[1][:2,:2]@local_anchor(f,0)
        for (leg,boot),target in zip(pairs,targets):
            boot.update(a=target[0,0],b=target[1,0],c=target[0,1],d=target[1,1],
                        tx=target[0,2],ty=target[1,2])
            hip=anchor(leg,layout,0); ankle=anchor(leg,layout,1)
            bone=ankle-hip
            linear=np.eye(2)+np.outer(anchor(boot,layout,0)-ankle,bone)/(bone@bone)
            old=matrix(leg); new=linear@old[:2,:2]
            translation=hip+linear@(old[:2,2]-hip)
            leg.update(a=new[0,0],b=new[1,0],c=new[0,1],d=new[1,1],
                       tx=translation[0],ty=translation[1])


def released_forms(stage, animation):
    """Restore the published artwork and the nine paper timelines from the same revision."""
    mod = 'mods/klbq_kanami/'
    exported = 'art/klbq_kanami/exported/'
    actions_xml = exported + ACTIONS + '/animation.xml'
    archive = FORMS_ARCHIVE.read_bytes()
    if hashlib.sha256(archive).hexdigest() != FORMS_ARCHIVE_SHA256:
        raise ValueError('Published 3.0.0 form archive checksum mismatch')
    with zipfile.ZipFile(BytesIO(archive)) as files:
        original = {e.get('name'): e for e in ET.fromstring(files.read(actions_xml))
                    if e.get('name').startswith('kanami_string_')}
        for i, node in enumerate(animation):
            if node.get('name').startswith('kanami_string_'):
                animation[i] = original.pop(node.get('name'))
        if original:
            raise ValueError('Missing paper form clips in the action bank')
        for filename in files.namelist():
            if filename.endswith('/') or filename in (actions_xml, mod + 'anim/' + ACTIONS + '.zip'):
                continue
            if filename.startswith(exported):
                target = stage / 'exported' / filename[len(exported):]
            else:
                relative = filename[len(mod):]
                target = stage / ('compiled' if relative.startswith('anim/') else 'portraits') / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(files.read(filename))


def build_candidate(art, stage):
    manifest = json.loads((art / 'registration.json').read_text(encoding='utf8'))
    build, sprites = make_build(art, manifest)
    rigged = manifest.get('joint_binding', False)
    offsets = {key: np.asarray(value) for key, value in manifest.get('hair_to_head', {}).items()}
    blink_faces = set(manifest.get('blink_faces', ()))
    paper_layout=(json.loads((SOURCE/'registration.json').read_text(encoding='utf8'))['frames']
                  if manifest.get('original_forms') else None)
    actions = make_actions(registration=manifest['frames'], bind_art=rigged, paper_registration=paper_layout)
    for clip in actions:
        if clip['name'].startswith('kanami_string_'):
            if not manifest.get('original_forms'):
                animate_paper(clip)
        else:
            if offsets:
                bind_hair_to_head(clip, offsets)
            animate_secondary(clip, manifest['frames'])
            if manifest.get('asymmetric_limbs'):
                dress_limbs(clip, manifest['frames'], order_rear=bool(offsets))
            if manifest.get('skirt_layers'):
                align_profile_stance(clip, manifest['frames'])
                if manifest.get('planted_idle'):
                    plant_idle(clip, manifest['frames'])
                layer_skirt(clip, manifest['frames'])
            if manifest.get('stride_layers'):
                layer_running_steps(clip, manifest['frames'])
                if manifest.get('consistent_leg_tracks') and clip['facing']==8 and clip['name'] in FRONT_RUN_CLIPS:
                    ease_front_stride(clip, manifest['frames'])
            if blink_faces:
                blink_heads(clip, manifest['frames'], blink_faces)
            if manifest.get('rear_hair_foreground'):
                for frame in clip['frames']:
                    elements = frame['elements']
                    curtain = [e for e in elements if e['symbol'] in ('hair','hair_hat')
                               and (e['frame']==2 or 40<=e['frame']<=45)]
                    if curtain:
                        hats=[e for e in elements if e['symbol'].lower()=='swap_hat']
                        frame['elements']=hats+curtain+[e for e in elements if e not in hats and e not in curtain]
    body_zip = compile_candidate(stage, BODY, build, sprites)
    animation = anim_xml(actions)
    if manifest.get('original_forms'):
        released_forms(stage, animation)
    actions_zip = compile_candidate(stage, ACTIONS, animations=animation)
    preview_actions = ('kanami_idle_loop', 'kanami_run_loop', 'kanami_dial_loop',
                       'kanami_eat', 'kanami_chop_loop', 'kanami_build_loop', 'kanami_cast', 'kanami_shoot')
    spriter_clips = []
    for clip in actions:
        if clip['name'] not in preview_actions:
            continue
        carry = clip['name'] in ('kanami_shoot', 'kanami_chop_loop')
        frames = [dict(frame, elements=[e for e in frame['elements'] if visible(e, carry, False)])
                  for frame in clip['frames']]
        spriter_clips.append(dict(clip, frames=frames))
    make_spriter(build, sprites, spriter_clips, output=stage / 'spriter', by_symbol=True)
    if not manifest.get('original_forms'):
        build_forms(art, stage, paper_size=(180, 260) if rigged else (230, 340))
    build_portraits(art, stage / 'portraits', release_ghost=manifest.get('original_forms', False))
    print('Compiled', body_zip, actions_zip)


def load_cutout(art, name):
    with Image.open(art / (name + '.png')) as source:
        return trim(source.convert('RGBA'))


def build_forms(art, stage, *, paper_size):
    front = load_cutout(art, 'paper_front')
    back = load_cutout(art, 'paper_back')
    paper = ET.Element('Build', name=PAPER)
    paper_sprites = {}
    for group in read_build(read_game_zip('wilson', 'build.bin'))['symbols']:
        symbol = group['name']
        for frame in group['frames']:
            number = frame['frame']
            if symbol == 'torso':
                # The paper form deliberately keeps its broad silhouette during lateral movement.
                sprite = fit(back if number in (6, 7, 8) else front, paper_size)
                box = (0, 40 - paper_size[1] / 2, *paper_size)
            else:
                sprite = Image.new('RGBA', (4, 4))
                box = (0, 0, 4, 4)
            key, value = add_frame(paper, symbol, number, sprite, box, frame['duration'])
            paper_sprites[key] = value
    for number in range(8):
        key, value = add_frame(paper, 'hairpigtails', number, Image.new('RGBA', (4, 4)))
        paper_sprites[key] = value
    compile_candidate(stage, PAPER, paper, paper_sprites)

    ghost = ET.Element('Build', name=GHOST)
    ghost_sprites = {}
    shape = load_cutout(art, 'ghost')
    for group in read_build(read_game_zip('ghost_wilson_build', 'build.bin'))['symbols']:
        symbol = group['name']
        for frame in group['frames']:
            size = (round(frame['w']), round(frame['h']))
            # The installed player ghost bank animates the visible ghost through ghost_tail.
            sprite = fit(shape, size) if symbol == 'ghost_tail' else Image.new('RGBA', size)
            key, value = add_frame(ghost, symbol, frame['frame'], sprite, (frame['x'], frame['y'], *size), frame['duration'])
            ghost_sprites[key] = value
    compile_candidate(stage, GHOST, ghost, ghost_sprites)


def build_portraits(art, destination, *, release_ghost=False):
    portrait = load_cutout(art, 'portrait')
    avatar = (load_cutout(art, 'avatar') if (art / 'avatar.png').is_file()
              else trim(portrait.crop((0, 0, portrait.width, round(portrait.height * .37)))))
    silhouette = Image.new('RGBA', portrait.size, (20, 14, 28, 0))
    silhouette.putalpha(portrait.getchannel('A'))
    targets = [('modicon', avatar, 128), ('images/map_icons/klbq_kanami', avatar, 64),
               ('images/avatars/avatar_klbq_kanami', avatar, 64),
               ('images/avatars/avatar_ghost_klbq_kanami', load_cutout(art, 'ghost'), 64),
               ('images/avatars/self_inspect_klbq_kanami', avatar, 128),
               ('images/saveslot_portraits/klbq_kanami', portrait, 128),
               ('images/selectscreen_portraits/klbq_kanami', portrait, 256),
               ('images/selectscreen_portraits/klbq_kanami_silho', silhouette, 256),
               ('bigportraits/klbq_kanami', portrait, 512), ('bigportraits/klbq_kanami_none', portrait, 512)]
    for relative, source, size in targets:
        if release_ghost and relative == 'images/avatars/avatar_ghost_klbq_kanami':
            continue
        path = destination / relative
        canvas = fit(source, (size, size), 2)
        atlas(canvas, path, {path.name + '.tex': (0, 0, size, size)})


def promote(art, stage, destination):
    """Copy built assets into project source after visual review of the stage."""
    art_root = ROOT / 'art/klbq_kanami'
    mod = ROOT / 'mods/klbq_kanami'
    runtime = {}
    for name, member in ((BODY, 'build.bin'), (ACTIONS, 'anim.bin'), (PAPER, 'build.bin'), (GHOST, 'build.bin')):
        source = stage / 'compiled/anim' / (name + '.zip')
        with zipfile.ZipFile(source) as archive:
            if archive.testzip() is not None:
                raise ValueError('Corrupt compiled archive: ' + str(source))
            raw = archive.read(member)
            (read_anim if member == 'anim.bin' else read_build)(raw)
        runtime[name] = source
    if not (stage / 'spriter/klbq_kanami.scml').is_file():
        raise ValueError('Spriter project missing from stage')
    if art.resolve() != destination.resolve():
        shutil.copytree(art, destination, dirs_exist_ok=True)
    shutil.copy2(stage / 'spriter/klbq_kanami.scml', destination / 'klbq_kanami.scml')
    for name, source in runtime.items():
        shutil.copy2(source, mod / 'anim' / source.name)
        shutil.copytree(stage / 'exported' / name, art_root / 'exported' / name,
                        dirs_exist_ok=True, ignore=shutil.ignore_patterns('compiler.log'))
    shutil.copytree(stage / 'portraits', mod, dirs_exist_ok=True)
    state = {'format': 1, 'active': 'body-template',
             'source': (destination / 'registration.json').relative_to(art_root).as_posix(),
             'runtime_sha256': {name: hashlib.sha256(path.read_bytes()).hexdigest()
                                for name, path in runtime.items()}}
    (art_root / 'body-pipeline.json').write_text(json.dumps(state, indent=2) + '\n', encoding='utf8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--template', type=Path, help='Import canvases from the supplied RAR')
    parser.add_argument('--painted', type=Path, help='New cutout source PNGs and per-frame placements')
    parser.add_argument('--stage', type=Path, default=STAGE)
    parser.add_argument('--art', type=Path, help='Editable art for a regular rebuild')
    parser.add_argument('--destination', choices=('body-template', 'body-turnaround'),
                        help='Artwork directory to install on promotion')
    parser.add_argument('--promote', action='store_true', help='Copy compiled candidate to project source')
    args = parser.parse_args()
    stage = args.stage.resolve()
    if stage == ROOT or stage.is_relative_to(ROOT / 'mods') or stage.is_relative_to(ROOT / 'art'):
        parser.error('Use a separate candidate directory')
    art = args.art or active_source()
    if (args.template is None) != (args.painted is None):
        parser.error('--template and --painted are required together')
    if args.template:
        art = stage / 'artwork'
        register_art(art, *read_template(args.template), args.painted.resolve())
    build_candidate(art, stage)
    if args.promote:
        destination = SOURCE.parent / args.destination if args.destination else active_source()
        promote(art, stage, destination)


if __name__ == '__main__':
    main()
