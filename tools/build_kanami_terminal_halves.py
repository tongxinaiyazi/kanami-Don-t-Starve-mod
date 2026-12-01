"""Compile both terminal fragments from the full Kanami terminal art."""

import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, ImageDraw, ImageOps

from build_kanami_assets import ART, MOD, add_frame, anim_xml, atlas, compile_build, fit, simple_animation, trim


NAME = 'klbq_terminal_halves'


def terminal_halves():
    terminal = Image.open(ART / 'resource-addon/terminal-kanami.png').convert('RGBA')
    # Both shards share the same cut so their original outlines fit together.
    cut = [(0.49, 0), (0.53, 0.20), (0.46, 0.34), (0.56, 0.48),
           (0.49, 0.62), (0.54, 0.74), (0.46, 0.86), (0.50, 1)]
    left = Image.new('L', terminal.size)
    points = [(round(x * terminal.width), round(y * terminal.height)) for x, y in cut]
    ImageDraw.Draw(left).polygon([(0, 0), *points, (0, terminal.height)], fill=255)
    for side, mask in [('left', left), ('right', ImageOps.invert(left))]:
        fragment = terminal.copy()
        fragment.putalpha(ImageChops.multiply(terminal.getchannel('A'), mask))
        yield side, trim(fragment)


def main():
    build = ET.Element('Build', name=NAME)
    images, animations = {}, []
    icons = Image.new('RGBA', (256, 128))
    entries = {}
    for index, (side, fragment) in enumerate(terminal_halves()):
        name = f'klbq_terminal_{side}'
        size = (68, 84)
        sprite = fit(fragment, size, pad=3)
        filename, pixels = add_frame(build, name, 0, sprite, (0, -size[1] / 2, *size))
        images[filename] = pixels
        animation = simple_animation(NAME, name, f'{side}_half', size=size)
        animation['frames'][0]['box'] = (0, -size[1] / 2, *size)
        animations.append(animation)
        origin = (8 + index * 80, 8)
        icons.alpha_composite(fit(fragment, (64, 64), pad=3), origin)
        entries[name + '.tex'] = (*origin, 64, 64)
    compile_build(NAME, build, images, anim_xml(animations))
    atlas(icons, MOD / 'images' / NAME, entries)


if __name__ == '__main__':
    main()
