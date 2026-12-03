"""Register the Nightingale model sheets to the player rig and export parts."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageFilter, ImageOps
from scipy.ndimage import label

from build_kanami_template import ROOT, SOURCE, local_bounds, register_sprite
from calibrate_kanami_face import calibrate
from inspect_dst_assets import GAME
from paint_kanami_template import BODY, FACE, HEAD, EXPRESSIONS, FORMS, choose_part, special_sprite
from register_kanami_legs_v2 import outline_points
from retarget_kanami_body import local_anchor


POSE_FIELDS = ('neck_anchor', 'local_anchors', 'native_wrist_local', 'waist_edges',
               'native_support_points')


def sheet_parts(path, grid):
    """Keep whole painted islands even when a curl crosses an equal-cell line."""
    with Image.open(path) as im:
        sheet = im.convert('RGBA')
    alpha = sheet.getchannel('A')
    regions, count = label(np.asarray(alpha) > 110, structure=np.ones((3, 3)))
    sizes = np.bincount(regions.ravel())
    amounts = sum(len(names) for names in grid)
    if count < amounts:
        raise ValueError(f'Expected {amounts} isolated parts in {path}')
    chunks = []
    for idx in np.argsort(sizes[1:])[-amounts:] + 1:
        island = Image.fromarray(np.uint8(regions == idx) * 255)
        left, top, right, bottom = island.getbbox()
        box = (max(0, left - 3), max(0, top - 3),
               min(sheet.width, right + 3), min(sheet.height, bottom + 3))
        cut = sheet.crop(box)
        mask = island.crop(box).filter(ImageFilter.MaxFilter(5))
        cut.putalpha(ImageChops.multiply(cut.getchannel('A'), mask))
        chunks.append(((top + bottom) / 2, left, cut.crop(cut.getbbox())))
    chunks.sort(key=lambda item: item[0])
    result = {}
    for names in grid:
        row, chunks = chunks[:len(names)], chunks[len(names):]
        result.update(zip(names, [it[2] for it in sorted(row, key=lambda it: it[1])], strict=True))
    return result


def expression_parts(path):
    with Image.open(path) as im:
        sheet = im.convert('RGBA')
    features = {}
    for i, name in enumerate(FACE):
        row, col = divmod(i, 4)
        cell = sheet.crop((col * sheet.width // 4, row * sheet.height // 3,
                           (col + 1) * sheet.width // 4, (row + 1) * sheet.height // 3))
        alpha = cell.getchannel('A').point(lambda a: a if a >= 48 else 0)
        cell.putalpha(alpha)
        occupied = np.where(np.asarray(alpha).max(axis=1) > 95)[0]
        # Each expression has a detached mouth below the brow and eye group.
        cut = int(occupied[np.where(np.diff(occupied) > 4)[0][-1] + 1]) - 2
        eyes = cell.crop((0, 0, cell.width, cut))
        mouth = cell.crop((0, cut, cell.width, cell.height))
        features[name] = (eyes.crop(eyes.getbbox()), mouth.crop(mouth.getbbox()))
    return features


def model_parts():
    folder = SOURCE / 'model-sheets'
    pieces = sheet_parts(folder / 'heads.png', (HEAD[:3], HEAD[3:]))
    pieces.update(sheet_parts(folder / 'costume.png', (BODY[:4], BODY[4:8], BODY[8:])))
    pieces.update(sheet_parts(folder / 'limbs.png', (
        ('boot_front', 'boot_back', 'boot_side'), ('upper_arm_alt', 'lower_arm_alt', 'leg_alt'))))
    pieces.update(sheet_parts(folder / 'turnaround.png', (FORMS[:3],)))
    pieces.update(sheet_parts(folder / 'ghost.png', (('ghost',),)))
    pieces['portrait'] = pieces['paper_front']
    return pieces


def at_fraction(sprite, x, y):
    return np.array([sprite.width * x, sprite.height * y])


def placed(sprite, source, target, scale, angle, size, centre, cross_scale=None):
    """Place the drawn joint before rotating the sprite around it."""
    angle = math.radians(angle)
    cos, sin = math.cos(angle), math.sin(angle)
    linear = np.array([[cos, -sin], [sin, cos]]) @ np.diag(
        [scale if cross_scale is None else cross_scale, scale])
    origin = np.asarray(centre) - np.asarray(size) / 2
    inverse = np.linalg.inv(linear)
    translate = np.asarray(source) - inverse @ (np.asarray(target) - origin)
    return sprite.transform(tuple(size), Image.Transform.AFFINE, tuple(np.c_[inverse, translate].flat),
                            Image.Resampling.BICUBIC)


def along_bone(sprite, source, end, joint, distal, width, size, centre):
    delta = np.asarray(distal) - joint
    angle = math.degrees(math.atan2(-delta[0], delta[1]))
    return placed(sprite, source, joint, np.linalg.norm(delta) / (end - source[1]), angle,
                  size, centre, width / sprite.width)


def fit_limb(sprite, symbol, number, pose, size, centre):
    start, end = local_anchor(pose, 0), local_anchor(pose, 1)
    if symbol == 'leg' and len(pose['local_anchors']) == 3:
        knee = np.asarray(pose['local_anchors'][1])
        # Overlap two sections at the knee while keeping the painted stocking.
        top = sprite.crop((0, 0, sprite.width, round(sprite.height * .66)))
        offset = round(sprite.height * .47)
        bottom = sprite.crop((0, offset, sprite.width, sprite.height))
        top = along_bone(top, at_fraction(sprite, .50, .10), sprite.height * .56,
                         start, knee, 21, size, centre)
        bottom = along_bone(bottom, at_fraction(sprite, .50, .56) - (0, offset),
                            sprite.height * .90 - offset, knee, end, 18, size, centre)
        top.alpha_composite(bottom)
        return top
    width = {'arm_upper': 15, 'arm_lower': 13, 'leg': 23}[symbol]
    return along_bone(sprite, at_fraction(sprite, .5, .11), sprite.height * .86,
                      start, end, width, size, centre)


def part_name(symbol, number):
    if symbol == 'arm_upper_skin':
        return None, 0
    if symbol == 'foot' and number != 7:
        return ('boot_front' if number == 0 else 'boot_back' if number == 3 else 'boot_side'), 0
    return choose_part(symbol, number)


HEAD_BOUNDS = {0: (-82, -164, 84, 15), 1: (-82, -165, 75, 15),
               2: (-83, -164, 83, 15), 4: (-82, -164, 84, 15)}


def fitted_expression(features, target, head_eye, head, nose, view, size, centre):
    eyes, mouth = features
    side = view == 1
    scale = .249 if side else .311
    target = np.asarray(target)
    result = placed(eyes, at_fraction(eyes, .5, .73), target, scale, 0, size, centre)
    if not side:
        result.alpha_composite(placed(nose, at_fraction(nose, .5, .6),
                                      target + [1, 14], .28, 0, size, centre))
    lip = target + ([9, 17] if side else [0, 24])
    result.alpha_composite(placed(mouth, at_fraction(mouth, .5, .4), lip, scale, 0, size, centre))
    # Only face skin receives ink. This keeps the fringe and headset in front
    # of the brows for every expression, including on native fallback clips.
    rgba = np.asarray(head, dtype=np.int16)
    skin = ((rgba[:, :, 0] > 214) & (rgba[:, :, 1] > 204)
            & (rgba[:, :, 1] - rgba[:, :, 2] >= -2) & (rgba[:, :, 3] > 100))
    delta = target - np.asarray(head_eye)
    bounds = np.asarray(HEAD_BOUNDS[view]) + np.tile(delta, 2)
    l, t, r, b = np.rint(bounds - np.tile(np.asarray(centre) - np.asarray(size) / 2, 2)).astype(int)
    mask = Image.new('L', tuple(size))
    skin_image = Image.fromarray(skin.astype('uint8') * 255)
    mask.paste(skin_image.resize((r-l, b-t), Image.Resampling.LANCZOS), (l,t))
    result.putalpha(ImageChops.multiply(result.getchannel('A'), mask))
    return result


def point_in_bounds(bounds, x, y):
    l, t, r, b = bounds
    return [l + (r - l) * x, t + (b - t) * y]


def paint(output):
    source = model_parts()
    features = expression_parts(SOURCE / 'model-sheets/expressions.png')
    with Image.open(SOURCE / 'model-sheets/turnaround.png') as master:
        nose = master.convert('RGBA').crop((334, 337, 366, 383))
    ink = np.asarray(nose.convert('L'), dtype=float)
    nose.putalpha(Image.fromarray(np.clip((165 - ink)*2.5, 0, 255).astype('uint8')))
    nose = nose.crop(nose.getbbox())
    avatar = source['portrait'].crop((0, 0, source['portrait'].width, round(source['portrait'].height * .55)))
    source['avatar'] = avatar.crop(avatar.getbbox())
    source.update({name: special_sprite(name) for name in ('cup', 'skull', 'ribs', 'bone')})

    template = json.loads((SOURCE / 'registration.json').read_text(encoding='utf8'))
    rig = ROOT / 'art/klbq_kanami/body-v2'
    previous = json.loads((rig / 'registration.json').read_text(encoding='utf8'))['frames']
    front_eye, side_eye = (1, -38), (39, -42)
    eyes = calibrate(front=front_eye, profile=side_eye)
    frames = {}
    for key, pose in previous.items():
        symbol, frame = key.split('/')
        number = int(frame)
        part, angle = part_name(symbol, number)
        record = {field: pose[field] for field in POSE_FIELDS if field in pose}
        if symbol == 'torso':
            record['shoulder_anchors'] = [local_anchor(pose, i).tolist() for i in (0, 1)]
        if symbol == 'torso_pelvis' and 'waist_edges' not in record:
            record['waist_edges'] = [local_anchor(pose, i).tolist() for i in (0, 1)]
        if symbol in ('torso', 'torso_pelvis', 'arm_upper', 'arm_lower') and 'anchors' in pose:
            record['local_anchors'] = [local_anchor(pose, i).tolist() for i in range(len(pose['anchors']))]
        image_path = f'{symbol}/{symbol}-{number}.png'
        size, centre = pose['canvas'], pose['centre']
        if symbol in ('headbase', 'headbase_hat', 'hair', 'hair_hat', 'face'):
            # Preserve the template's symbol origin while leaving room for the new outline.
            size, centre = [260, 300], [0, -38] if symbol in ('headbase', 'headbase_hat') else [0, 30]
        record.update(image=image_path, canvas=size, centre=centre, duration=pose['duration'],
                      geometry='template symbol and registered joint coordinates', semantic=part or 'transparent overlay')
        sprite = source.get(part)
        if symbol == 'face':
            side = EXPRESSIONS[number].startswith('side_')
            point = eyes.get(number, eyes[4 if side else 0])['local_eye_anchor']
            head_eye = side_eye if side else front_eye
            fitted = fitted_expression(features[part], point, head_eye, source['head_side' if side else 'head_front'],
                                       nose, int(side), size, centre)
            record.update(local_eye_anchor=point, head_eye_anchor=head_eye)
        elif sprite is None:
            fitted = Image.new('RGBA', tuple(size))
        elif symbol in ('arm_upper', 'arm_lower', 'leg'):
            fitted = fit_limb(sprite, symbol, number, pose, size, centre)
            if symbol == 'leg':
                record['animation_length'] = 43
        elif symbol == 'foot' and number != 7:
            if number in (4, 6):
                sprite = ImageOps.mirror(sprite)
            width = 21 if number in (0, 3) else 33
            boot_x = .40 if number in (0, 3) else .26 if number not in (4, 6) else .74
            fitted = placed(sprite, at_fraction(sprite, boot_x, .18),
                            local_anchor(pose, 0), 25 / sprite.height, {4: -12, 5: -21, 6: 21}.get(number, 0),
                            size, centre, width / sprite.width)
        elif symbol == 'hand' and number != 15:
            width = 22 if part == 'open_hand' else 18
            fitted = placed(sprite, at_fraction(sprite, .51, .13),
                            local_anchor(pose, 0), 21 / sprite.height, -angle, size, centre, width / sprite.width)
            record['visible_bbox'] = fitted.getbbox()
        else:
            with Image.open(rig / pose['image']) as reference:
                box = reference.getchannel('A').getbbox()
            bounds = local_bounds(box, pose['canvas'], pose['centre'])
            if symbol in ('headbase', 'headbase_hat') and number != 3:
                bounds = HEAD_BOUNDS[number]
                if number == 2:
                    sprite = ImageOps.mirror(sprite)
                record['neck_anchor'] = point_in_bounds(bounds, .53 if number != 1 else .51, .9)
            elif symbol in ('hair', 'hair_hat'):
                bounds = {0: (-88, 37, 94, 164), 1: (-74, 34, 23, 163), 2: (-97, 36, 73, 165)}[number]
                record['hair_pivot'] = [8 if number == 1 else 0, bounds[1]+2]
            elif symbol == 'torso' and number != 10:
                if number == 9:
                    sprite = sprite.rotate(-90, Image.Resampling.BICUBIC, expand=True)
                    bounds = (10, -35, 60, 20)
                    record['neck_anchor'] = point_in_bounds(bounds, .91, .52)
                    record['shoulder_anchors'] = [point_in_bounds(bounds, .68, y) for y in (.20, .78)]
                    record['waist_edges'] = [point_in_bounds(bounds, .12, y) for y in (.32, .66)]
                else:
                    record['neck_anchor'] = point_in_bounds(bounds, .47, .15)
                    record['shoulder_anchors'] = [point_in_bounds(bounds, x, .38) for x in (.17, .83)]
                    record['waist_edges'] = [point_in_bounds(bounds, x, .87) for x in (.31, .68)]
            elif symbol == 'torso_pelvis' and number != 10:
                if number == 9:
                    sprite = sprite.rotate(-90, Image.Resampling.BICUBIC, expand=True)
                    record['waist_edges'] = [point_in_bounds(bounds, .88, y) for y in (.34, .66)]
                else:
                    record['waist_edges'] = [point_in_bounds(bounds, x, .18) for x in (.35, .65)]
            elif angle:
                sprite = sprite.rotate(angle, Image.Resampling.BICUBIC, expand=True)
            fitted = register_sprite(sprite, size, centre, bounds)
        if symbol == 'foot':
            origin = np.asarray(centre) - np.asarray(size) / 2
            record['support_points'] = outline_points(fitted, *origin)
        record['empty'] = fitted.getbbox() is None
        destination = output / image_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        fitted.save(destination)
        frames[key] = record
        alternate = {'arm_upper': 'upper_arm_alt', 'arm_lower': 'lower_arm_alt', 'leg': 'leg_alt'}.get(symbol)
        if alternate and part != 'bone':
            other_number = number + 32
            other_path = f'{symbol}/{symbol}-{other_number}.png'
            fit_limb(source[alternate], symbol, number, pose, size, centre).save(output / other_path)
            frames[f'{symbol}/{other_number}'] = dict(record, image=other_path, semantic=alternate)

    for name in (*FORMS, 'portrait', 'avatar'):
        source[name].save(output / (name + '.png'))
    manifest = {field: template[field] for field in ('template_version', 'template_scml_sha256')}
    manifest.update(game_version=(GAME / 'version.txt').read_text().strip(), joint_binding=True,
                    artwork='Nightingale ink model sheets', asymmetric_limbs=True, frames=frames)
    (output / 'registration.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    paint(args.output)
