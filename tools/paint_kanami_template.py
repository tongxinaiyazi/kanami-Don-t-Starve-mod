"""Cut the new Kanami source sheets into DST template symbols."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
from scipy.ndimage import label

from build_kanami_template import ROOT, local_bounds
from calibrate_kanami_face import calibrate
from inspect_dst_assets import read_game_zip


HEAD = ('head_front', 'head_side', 'head_back', 'hair_front', 'hair_side', 'hair_back')
BODY = ('torso_front', 'torso_side', 'torso_back', 'skirt_front',
        'skirt_side', 'skirt_back', 'upper_arm', 'lower_arm',
        'fist', 'open_hand', 'leg', 'boot')
FACE = ('neutral', 'blink', 'side_neutral', 'side_blink',
        'focused', 'talk', 'side_focused', 'side_talk',
        'happy', 'yawn', 'side_happy', 'side_yawn')
EXPRESSIONS = (
    'neutral', 'blink', 'blink', 'neutral', 'side_neutral', 'side_blink',
    'side_blink', 'side_neutral', 'focused', 'talk', 'talk', 'blink',
    'neutral', 'yawn', 'focused', 'happy', 'focused', 'blink', 'blink',
    'focused', 'talk', 'focused', 'focused', 'yawn', 'talk', 'yawn',
    'focused', 'blink', 'neutral', 'yawn', 'talk', 'neutral', 'yawn',
)
FORMS = ('paper_front', 'paper_side', 'paper_back', 'ghost')


def cut_sheet(path, columns, rows, names, *, disconnected=False):
    with Image.open(path) as image:
        sheet = image.convert('RGBA')
    if sheet.getchannel('A').getextrema()[0] != 0:
        raise ValueError('Source sheet must have transparent gutters: ' + str(path))
    # The renderer emits faint alpha speckle far outside antialiased artwork.
    sheet.putalpha(sheet.getchannel('A').point(lambda a: 0 if a < 40 else a))
    sprites = {}
    for i, name in enumerate(names):
        row, col = divmod(i, columns)
        box = (round(col * sheet.width / columns), round(row * sheet.height / rows),
               round((col + 1) * sheet.width / columns), round((row + 1) * sheet.height / rows))
        sprite = sheet.crop(box)
        if not disconnected:
            alpha = sprite.getchannel('A')
            regions, count = label(np.asarray(alpha) > 115, structure=np.ones((3, 3)))
            if not count:
                raise ValueError('No opaque cutout in sheet part ' + name)
            sizes = np.bincount(regions.ravel())
            main = sizes[1:].argmax() + 1
            mask = Image.fromarray(np.uint8(regions == main) * 255).filter(ImageFilter.MaxFilter(5))
            sprite.putalpha(ImageChops.multiply(alpha, mask))
        if sprite.getbbox() is None:
            raise ValueError('No art in sheet part ' + name)
        sprites[name] = sprite.crop(sprite.getbbox())
    return sprites


def expression_bounds(sprite, point, side):
    # Use the eye group above the transparent mouth gap as the optical anchor.
    alpha = sprite.getchannel('A')
    blank = [y for y in range(sprite.height * 5 // 9, sprite.height * 9 // 10)
             if alpha.crop((0, y, sprite.width, y + 1)).getextrema()[1] < 20]
    eyes = alpha.crop((0, 0, sprite.width, blank[0] if blank else sprite.height * 3 // 4)).getbbox()
    eye_x = (eyes[0] + eyes[2]) / 2
    eye_y = eyes[1] + (eyes[3] - eyes[1]) * 0.67
    width = 35 if side else 88
    factor = width / sprite.width
    left, top = point[0] - factor * eye_x, point[1] - factor * eye_y
    return left, top, left + width, top + factor * sprite.height


def special_sprite(name):
    """Small secondary animation symbols use the same cutout palette."""
    image = Image.new('RGBA', (160, 160))
    draw = ImageDraw.Draw(image)
    line, ivory, shade, rose = '#281e32', '#f8edf2', '#bcaec7', '#d56d9d'
    if name == 'cup':
        draw.rounded_rectangle((94, 37, 143, 103), 15, outline=line, width=12)
        draw.polygon(((18, 33), (113, 33), (104, 116), (91, 134), (40, 134), (26, 112)),
                     fill=ivory, outline=line, width=9)
        draw.ellipse((18, 22, 113, 47), fill=rose, outline=line, width=8)
        draw.ellipse((52, 62, 79, 87), fill=rose)
    elif name == 'skull':
        draw.ellipse((11, 11, 148, 128), fill=ivory, outline=line, width=9)
        draw.rounded_rectangle((43, 91, 117, 147), 10, fill=ivory, outline=line, width=8)
        draw.ellipse((34, 54, 68, 90), fill=line)
        draw.ellipse((91, 54, 125, 90), fill=line)
        draw.polygon(((80, 88), (72, 108), (88, 108)), fill=line)
        draw.line((55, 123, 105, 123), fill=line, width=7)
    elif name == 'ribs':
        draw.rounded_rectangle((70, 16, 89, 146), 7, fill=shade, outline=line, width=5)
        for y in (25, 47, 69, 91):
            draw.arc((28, y, 131, y + 34), 0, 180, fill=line, width=17)
            draw.arc((28, y, 131, y + 34), 0, 180, fill=ivory, width=8)
    else:
        draw.line((77, 34, 83, 125), fill=line, width=29)
        draw.line((77, 34, 83, 125), fill=ivory, width=17)
        for x, y in ((65, 28), (91, 27), (70, 130), (94, 131)):
            draw.ellipse((x - 15, y - 15, x + 15, y + 15), fill=ivory, outline=line, width=5)
    return image.crop(image.getbbox())


def choose_part(symbol, number):
    view = 'front' if number < 3 else 'side' if number < 6 else 'back'
    if symbol == 'torso':
        return 'ribs' if number == 10 else 'torso_' + ('side' if number == 9 else view), -75 if number == 9 else 0
    if symbol == 'torso_pelvis':
        return 'skirt_' + ('side' if number == 9 else view), -50 if number == 9 else 0
    if symbol in ('headbase', 'headbase_hat', 'hair', 'hair_hat'):
        is_head = symbol.startswith('headbase')
        if is_head and number == 3:
            return 'skull', 0
        if not is_head and number == 3:
            return None, 0
        return ('head_' if is_head else 'hair_') + ('side' if number == 1 else 'back' if number == 2 else 'front'), 0
    if symbol == 'face':
        return EXPRESSIONS[number], 0
    if symbol == 'arm_upper':
        return ('bone' if number in (5, 6) else 'upper_arm'), 45 if number == 4 else 0
    if symbol == 'arm_upper_skin':
        return 'upper_arm_skin', 0
    if symbol == 'arm_lower':
        return ('bone' if number in (3, 4, 6) else 'lower_arm'), -75 if number in (2, 6) else 0
    if symbol == 'hand':
        if number == 15:
            return 'cup', 0
        return ('open_hand' if number in (7, 8, 9, 10, 13, 16, 17) else 'fist'), {5: 75, 6: -48, 7: 62, 8: -28, 9: 35, 16: -28}.get(number, 0)
    if symbol == 'leg':
        return ('bone' if number in (9, 10) else 'leg'), {4: -28, 6: -29, 7: 15}.get(number, 0)
    if symbol == 'foot':
        return ('bone' if number == 7 else 'boot'), 90 if number == 7 else 0
    if symbol.lower() == 'swap_icon':
        return 'avatar', 0
    return None, 0


def paint(input_dir, output):
    pieces = {}
    for sheet, columns, rows, names in [('head', 3, 1, HEAD[:3]), ('hair', 3, 1, HEAD[3:]), ('body', 4, 3, BODY),
                                         ('face', 4, 3, FACE), ('forms', 4, 1, FORMS)]:
        pieces.update(cut_sheet(input_dir / (sheet + '.png'), columns, rows, names, disconnected=sheet == 'face'))
    pieces.update(cut_sheet(input_dir / 'torso.png', 3, 1, BODY[:3]))
    portrait = cut_sheet(input_dir / 'turnaround.png', 3, 1, ('portrait', 'side', 'back'))['portrait']
    pieces['avatar'] = portrait.crop((0, 0, portrait.width, round(portrait.height * .36)))
    arm = pieces['upper_arm']
    pieces['upper_arm_skin'] = arm.crop((0, 0, arm.width, round(arm.height * .33)))
    pieces.update({name: special_sprite(name) for name in ('cup', 'skull', 'ribs', 'bone')})
    reference = json.loads((ROOT / 'art/klbq_kanami/body-v2/native-contract.json').read_text(encoding='utf8'))
    if hashlib.sha256(read_game_zip('wilson', 'build.bin')).hexdigest() != reference['build_sha256']:
        raise ValueError('Native character reference changed. Refresh native sprite metadata before fitting.')
    eye_targets = calibrate(front=(-9, -31), profile=(26, -27))
    output.mkdir(parents=True, exist_ok=True)
    placements = {}
    for key, native in reference['frames'].items():
        symbol, n = key.split('/')
        number = int(n)
        part, angle = choose_part(symbol, number)
        if part is None:
            placements[key] = {'semantic': 'Intentional transparent overlay'}
            continue
        sprite = pieces[part]
        if symbol == 'foot' and number in (0, 3, 5, 6):
            sprite = ImageOps.mirror(sprite)
        if angle:
            sprite = sprite.rotate(angle, Image.Resampling.BICUBIC, expand=True)
        bounds = local_bounds(native['alpha_bbox'], (native['w'], native['h']), (native['x'], native['y']))
        l, t, r, b = bounds
        if symbol == 'face':
            side = part.startswith('side_')
            neutral = 4 if side else 0
            # Rare slots without a living player pose use the matching neutral origin.
            point = eye_targets.get(number, eye_targets[neutral])['local_eye_anchor']
            bounds = expression_bounds(sprite, point, side)
        elif symbol in ('hair', 'hair_hat'):
            bounds = {0: (-82, -24, 88, 138), 1: (-89, -25, 47, 143), 2: (-94, -22, 94, 150)}[number]
        elif symbol in ('headbase', 'headbase_hat') and number != 3:
            bounds = {0: (-81, -127, 82, 23), 1: (-73, -130, 63, 23),
                      2: (-89, -132, 89, 19), 4: (-81, -127, 82, 23)}[number]
        elif symbol == 'torso_pelvis' and number < 9:
            # Keep the belt on its template seam while the distinctive pale
            # panels and pink lining extend beyond Wilson's trouser hem.
            bounds = (l - 8, t - 3, r + 8, b + 17)
        elif symbol in ('torso', 'torso_pelvis'):
            bounds = (l - 3, t - 3, r + 3, b + 4)
        elif symbol in ('arm_lower', 'arm_upper', 'hand', 'leg'):
            bounds = (l - 1, t - 2, r + 1, b + 2)
        elif symbol == 'arm_upper_skin':
            bounds = (l, t - 3, r, b + 2)
        name = key.replace('/', '-') + '.png'
        sprite.save(output / name)
        placements[key] = {'image': name, 'bounds': bounds, 'semantic': part}
    for name in FORMS:
        pieces[name].save(output / (name + '.png'))
    portrait.save(output / 'portrait.png')
    (output / 'placements.json').write_text(json.dumps(placements, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input_dir', type=Path)
    parser.add_argument('output_dir', type=Path)
    args = parser.parse_args()
    paint(args.input_dir, args.output_dir)
