"""Compile the three defense item atlases and animations from original sprite art."""
import math
import xml.etree.ElementTree as ET

from PIL import Image, ImageEnhance

from build_kanami_assets import (
    ART, MOD, add_frame, anim_xml, atlas, compile_build, fit,
    simple_animation, trim,
)


SOURCE = ART / 'defenses'
TURRET = 'klbq_meow_turret'
WINDOW = 'klbq_bulletproof_window'
ARMOR = 'klbq_string_armor'


def structure(name, art, dimensions, hover=False):
    build = ET.Element('Build', name=name)
    images = {}
    animations = []
    normal = fit(art, dimensions, pad=2)
    active = ImageEnhance.Brightness(normal).enhance(1.14)
    dormant = ImageEnhance.Brightness(ImageEnhance.Color(normal).enhance(.2)).enhance(.73)
    width, height = dimensions
    center_y = -height / 2 - (14 if hover else 0)
    for state, sprite in [('idle', normal), ('active', active), ('dormant', dormant)]:
        symbol = f'{name}_{state}'
        key, pixels = add_frame(build, symbol, 0, sprite, (0, center_y, width, height))
        images[key] = pixels
        if hover and state != 'dormant':
            animation = simple_animation(name, symbol, state, frames=60, size=dimensions,
                                         transform=lambda frame, total: {'ty': -4 * math.sin(math.tau * frame / total)})
        else:
            animation = simple_animation(name, symbol, state, size=dimensions)
        # The click bounds follow the lifted sprite, with six pixels of padding on each edge.
        for frame in animation['frames']:
            frame['box'] = (0, center_y + frame['elements'][0]['ty'], width + 12, height + 12)
        animations.append(animation)
    compile_build(name, build, images, anim_xml(animations))


def armor_front(path):
    sheet = Image.open(path).convert('RGBA')
    return trim(sheet.crop((0, 0, round(sheet.width / 3), sheet.height)))


def armor(front):
    build = ET.Element('Build', name=ARMOR)
    images = {}
    dimensions = (102, 88)
    icon = fit(front, dimensions, pad=2)
    key, pixels = add_frame(build, ARMOR, 0, icon, (0, -dimensions[1] / 2, *dimensions))
    images[key] = pixels

    compile_build(ARMOR, build, images, anim_xml([simple_animation(ARMOR, ARMOR, size=dimensions)]))


def main():
    turret = trim(Image.open(SOURCE / 'meow-turret.png').convert('RGBA'))
    window = trim(Image.open(SOURCE / 'bulletproof-window.png').convert('RGBA'))
    shield = armor_front(SOURCE / 'string-armor-turnaround.png')
    structure(TURRET, turret, (270, 225), hover=True)
    structure(WINDOW, window, (310, 260))
    armor(shield)

    icons = Image.new('RGBA', (256, 128))
    entries = {}
    for index, (name, art) in enumerate(zip((TURRET, WINDOW, ARMOR), (turret, window, shield))):
        origin = (8 + index * 80, 8)
        icons.alpha_composite(fit(art, (64, 64), pad=3), origin)
        entries[name + '.tex'] = (*origin, 64, 64)
    atlas(icons, MOD / 'images/klbq_defense_items', entries)


if __name__ == '__main__':
    main()
