"""Draw and compile the original Kanami cultivation bed."""
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw

import build_kanami_assets as pipeline

NAME = 'klbq_farm_bed'
SIZE = 552


def draw_bed():
    image = Image.new('RGBA', (SIZE, SIZE))
    draw = ImageDraw.Draw(image)
    center = SIZE // 2

    def box(margin):
        return margin, margin, SIZE - margin - 1, SIZE - margin - 1

    draw.rounded_rectangle(box(7), radius=31, fill='#191b22', outline='#12131b', width=5)
    draw.rounded_rectangle(box(13), radius=25, fill='#404751', outline='#242a35', width=6)
    draw.rounded_rectangle(box(23), radius=21, outline='#66767c', width=6)
    draw.rounded_rectangle(box(34), radius=15, fill='#1c2d35', outline='#22242a', width=5)
    draw.rounded_rectangle(box(40), radius=12, outline='#399398', width=3)
    draw.rounded_rectangle(box(48), radius=9, fill=(0, 0, 0, 0))

    # Four independently drawn corner brackets leave the soil itself transparent.
    for corner in range(4):
        bracket = Image.new('RGBA', image.size)
        ink = ImageDraw.Draw(bracket)
        body = [(8, 64), (8, 23), (25, 8), (79, 8), (87, 20),
                (77, 39), (49, 39), (39, 51), (39, 77), (24, 87), (10, 76)]
        ink.polygon(body, fill='#292c36', outline='#14151b', width=4)
        ink.polygon([(15, 61), (15, 28), (28, 15), (74, 15), (78, 20),
                     (73, 29), (47, 29), (29, 47), (29, 72), (24, 78), (16, 71)], fill='#7c7870')
        ink.line([(19, 54), (19, 30), (30, 19), (69, 19)], fill='#aaa18d', width=3)
        ink.line([(31, 38), (43, 25), (62, 25)], fill='#3e464d', width=4)
        ink.ellipse((24, 24, 36, 36), fill='#23282e', outline='#b29d73', width=2)
        ink.line((28, 31, 32, 27), fill='#b8aa8d', width=2)
        ink.polygon([(38, 43), (48, 34), (61, 34), (52, 40)], fill='#88d3c4')
        image.alpha_composite(bracket.rotate(90 * corner))

    for side in range(4):
        channel = Image.new('RGBA', image.size)
        ink = ImageDraw.Draw(channel)
        for x in (124, 165, 386, 427):
            ink.line((x, 16, x - 5, 28), fill='#20282e', width=4)
            ink.line((x + 4, 16, x - 1, 27), fill='#718487', width=2)
        ink.polygon([(center-47, 14), (center+47, 14), (center+58, 23), (center+44, 44),
                     (center-44, 44), (center-58, 23)], fill='#222c38', outline='#131923', width=3)
        ink.line((center-32, 25, center+32, 25), fill='#366d74', width=8)
        ink.line((center-29, 24, center+29, 24), fill='#84e2ce', width=3)
        for x in (center-44, center+44):
            ink.ellipse((x-3, 21, x+3, 27), fill='#bcb197')
        image.alpha_composite(channel.rotate(90 * side))
    return image


def main():
    pipeline.STAGE = pipeline.STAGE / 'farm_bed'
    sprite = draw_bed()
    build = ET.Element('Build', name=NAME)
    filename, pixels = pipeline.add_frame(build, NAME, 0, sprite)
    animation = pipeline.simple_animation(NAME, NAME, size=sprite.size)
    pipeline.compile_build(NAME, build, {filename: pixels}, pipeline.anim_xml([animation]))

    icon = Image.new('RGBA', (64, 64))
    soil = Image.new('RGBA', (54, 54), '#715845')
    icon.alpha_composite(soil.rotate(27, resample=Image.Resampling.BICUBIC, expand=True).resize((56, 56)), (4, 4))
    framed = sprite.rotate(27, resample=Image.Resampling.BICUBIC, expand=True)
    icon.alpha_composite(pipeline.fit(framed, (64, 64), pad=2))
    pipeline.atlas(icon, pipeline.MOD / 'images' / NAME, {NAME + '.tex': (0, 0, 64, 64)})


if __name__ == '__main__':
    main()
