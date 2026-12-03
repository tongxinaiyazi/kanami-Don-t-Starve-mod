"""Original cut-paper art for Kanami. Coordinates are in logical sprite pixels."""
from PIL import Image, ImageDraw, ImageOps


INK = '#302631'
PAPER = '#f0e1cc'
SKIN = '#e2bd99'
SHADE = '#ba8c78'
HAIR = '#c9bacd'
HAIR_DARK = '#8b7c99'
HAIR_LIGHT = '#eaded9'
BERRY = '#ae536e'
BERRY_LIGHT = '#ca7280'
COAT = '#514450'
COAT_DARK = '#3a303d'
BLUE = '#546a7b'


class Drawing:
    """Supersampled ink contours with flat paper fills."""

    scale = 3

    def __init__(self, width, height):
        self.image = Image.new('RGBA', (width * self.scale, height * self.scale))
        self.pen = ImageDraw.Draw(self.image)

    def _points(self, coordinates):
        return [(round(x * self.scale), round(y * self.scale)) for x, y in coordinates]

    def line(self, coordinates, colour=INK, width=1):
        self.pen.line(self._points(coordinates), fill=colour,
                      width=max(1, round(width * self.scale)), joint='curve')

    def shape(self, colour, coordinates, width=2.6):
        """A pair makes a corner. Four numbers make a quadratic curve."""
        points = [coordinates[0]]
        for segment in coordinates[1:]:
            if len(segment) == 2:
                points.append(segment)
                continue
            x, y = points[-1]
            cx, cy, ex, ey = segment
            for step in range(1, 13):
                t = step / 12
                v = 1 - t
                points.append((v*v*x + 2*v*t*cx + t*t*ex, v*v*y + 2*v*t*cy + t*t*ey))
        self.pen.polygon(self._points(points), fill=colour)
        if width:
            self.line([*points, points[0]], INK, width)

    def oval(self, box, colour, outline=None, width=1):
        self.pen.ellipse(tuple(round(value * self.scale) for value in box), fill=colour,
                         outline=outline, width=max(1, round(width * self.scale)))

    def cutout(self):
        return self.image.crop(self.image.getbbox())


def heart(d, x, y, scale=1):
    vertices = [(0, 3), (-5, -2, -7, -6), (-9, -13, -3, -13),
                (0, -13, 1, -10), (4, -14, 8, -12), (13, -9, 7, -3)]
    d.shape(BERRY_LIGHT, [tuple((x if i % 2 == 0 else y) + value * scale
                                for i, value in enumerate(pt)) for pt in vertices], 2 * scale)


def head(view):
    d = Drawing(158, 148)
    if view == 'back':
        d.shape(SKIN, [(60, 101), (103, 101), (99, 138), (63, 137)])
        d.shape(HAIR, [(16, 76), (12, 42, 39, 24), (49, 8, 76, 16), (77, 3, 96, 11),
                      (90, 15), (132, 15, 143, 53), (148, 81, 135, 105), (113, 104),
                      (104, 119, 81, 112), (62, 114), (58, 106), (39, 117), (32, 101)])
        d.shape(HAIR_LIGHT, [(26, 74), (33, 36, 64, 25), (91, 20, 114, 39),
                            (99, 65, 80, 68), (44, 55, 30, 85)], 0)
        d.line([(44, 86), (65, 81), (86, 83), (108, 76), (128, 65)], HAIR_DARK, 2.3)
        d.line([(49, 91), (69, 87), (86, 89), (111, 82), (125, 73)], INK, 1.3)
        d.shape(COAT_DARK, [(24, 48), (19, 25), (32, 34), (44, 50), (32, 64)], 2)
        heart(d, 30, 56, 1)
        return d.cutout()
    if view == 'side':
        d.shape(SKIN, [(45, 37), (85, 25), (116, 45), (126, 67), (125, 82), (135, 91),
                      (129, 97), (131, 107), (119, 126), (104, 134), (83, 129), (65, 138),
                      (60, 115), (41, 91), (37, 61)])
        d.shape(SHADE, [(60, 104), (78, 109), (104, 125), (118, 126), (104, 133), (67, 137)], 0)
        d.shape(HAIR_DARK, [(18, 85), (11, 52, 31, 36), (44, 17), (61, 14), (79, 6),
                            (89, 14), (127, 17, 136, 49), (129, 72), (116, 63), (101, 82),
                            (89, 69), (90, 108), (73, 119), (67, 99), (62, 123), (38, 112)])
        d.shape(HAIR, [(20, 76), (27, 43, 50, 27), (59, 10, 77, 11), (81, 4, 97, 7),
                       (87, 16), (122, 14, 134, 48), (128, 64), (116, 55), (109, 73),
                       (94, 63), (81, 89), (72, 76), (71, 104), (55, 116), (55, 95),
                       (45, 113), (38, 91), (27, 100)])
        d.shape(HAIR_LIGHT, [(32, 62), (49, 36, 73, 26), (89, 20, 116, 34),
                            (102, 29), (68, 42, 52, 60), (40, 76)], 0)
        d.shape(BERRY, [(50, 28), (63, 22), (50, 55), (44, 84), (32, 93), (38, 65)], 1.2)
        d.oval((67, 78, 88, 105), SKIN, INK, 2)
        d.line([(73, 87), (80, 86), (83, 92), (77, 98)], SHADE, 1.5)
        d.shape(COAT_DARK, [(67, 43), (68, 23), (84, 33), (93, 48), (79, 60)], 2)
        heart(d, 80, 52, .86)
        d.oval((72, 91, 85, 107), COAT_DARK, INK, 1.8)
        d.line([(81, 101), (87, 110), (106, 114)], INK, 2.25)
        d.oval((101, 111, 110, 117), COAT_DARK, INK)
    else:
        d.shape(SKIN, [(32, 46), (55, 29), (91, 21), (123, 40), (131, 69), (121, 99),
                      (106, 118), (83, 135), (65, 130), (42, 112), (28, 93), (23, 67)])
        d.shape(SHADE, [(27, 74), (42, 101), (57, 115), (83, 129), (104, 115), (83, 134),
                       (65, 129), (43, 111), (28, 93)], 0)
        d.shape(HAIR_DARK, [(17, 75), (12, 44, 38, 25), (61, 19), (74, 8), (91, 17),
                            (123, 15, 142, 45), (141, 71), (128, 95), (113, 103), (120, 81),
                            (109, 64), (93, 78), (78, 62), (59, 83), (59, 65), (43, 88),
                            (43, 107), (27, 98)])
        d.shape(HAIR, [(16, 68), (16, 42, 35, 28), (54, 14), (70, 15), (71, 5, 91, 8),
                       (83, 16), (105, 10, 125, 30), (141, 39, 144, 63), (131, 78), (122, 95),
                       (122, 68), (104, 57), (85, 75), (75, 54), (56, 76), (57, 62),
                       (42, 84), (38, 101), (28, 93), (24, 78)])
        d.shape(HAIR_LIGHT, [(30, 53), (40, 30, 70, 25), (111, 23, 125, 45),
                            (100, 34), (74, 36), (56, 49), (54, 41), (42, 53)], 0)
        d.shape(BERRY, [(48, 25), (56, 22), (41, 50), (37, 70), (27, 87), (24, 77), (33, 44)], 1.1)
        d.shape(COAT_DARK, [(119, 35), (118, 15), (131, 21), (139, 37), (128, 53)], 2)
        heart(d, 130, 48, 1.08)
        d.oval((26, 79, 41, 99), COAT_DARK, INK, 2)
        d.line([(36, 91), (42, 102), (58, 106)], INK, 2.2)
        d.oval((54, 103, 63, 110), COAT_DARK, INK)
        d.line([(78, 95), (81, 91), (84, 95), (81, 97)], SHADE, 1.3)
    return d.cutout()


def hair(view):
    d = Drawing(160, 155)
    if view == 'side':
        d.shape(HAIR_DARK, [(85, 9), (117, 18, 128, 42), (134, 67, 113, 90), (94, 103),
                            (79, 122, 96, 133), (71, 138), (56, 121, 64, 105), (41, 130),
                            (16, 138), (40, 117, 44, 98), (26, 109), (12, 118), (21, 86, 51, 68),
                            (52, 34, 85, 9)])
        d.shape(HAIR, [(83, 17), (105, 28, 110, 50), (111, 77, 86, 99),
                      (74, 111, 77, 126), (63, 119), (63, 102), (42, 126), (25, 132),
                      (45, 105), (43, 88), (65, 63), (68, 32)], 1.2)
        d.shape(BERRY, [(82, 34), (94, 55), (79, 86), (63, 105), (48, 116),
                       (54, 104), (66, 83), (76, 55)], 0)
    else:
        d.shape(HAIR_DARK, [(39, 25), (64, 10, 100, 19), (124, 29, 127, 65),
                            (137, 90, 151, 106), (144, 132, 127, 142), (134, 120, 114, 104),
                            (122, 121, 110, 147), (90, 135), (85, 111), (76, 118), (72, 142),
                            (49, 147), (57, 130), (45, 120), (30, 141), (14, 136),
                            (34, 121, 29, 104), (9, 113), (24, 88), (23, 54, 39, 25)])
        d.shape(HAIR, [(45, 35), (70, 21, 96, 30), (115, 44, 115, 65), (122, 89, 139, 109),
                      (134, 123), (115, 104), (109, 85), (106, 111), (106, 135), (97, 127),
                      (90, 103), (76, 109), (66, 135), (56, 137), (65, 121), (56, 95),
                      (47, 113), (38, 129), (28, 132), (43, 103), (39, 80), (24, 100),
                      (35, 72), (32, 46, 45, 35)], 1.1)
        d.shape(BERRY, [(99, 51), (107, 49), (106, 75), (122, 102), (126, 118),
                       (119, 111), (104, 87), (98, 67)], 0)
        d.line([(51, 15), (40, 51), (46, 78), (38, 97)], HAIR_LIGHT, 1.8)
        d.line([(94, 17), (83, 46), (82, 73), (73, 100)], HAIR_LIGHT, 1.6)
        if view == 'back':
            d.line([(36, 65), (65, 54), (93, 56), (120, 46)], INK, 2)
    return d.cutout()


def face(view, expression):
    d = Drawing(85, 49)
    side = view == 'side'
    sleeping = expression in ('blink', 'yawn')
    focus = expression == 'focused'
    for x in ((46,) if side else (22, 62)):
        d.line([(x - 10, 10 if not focus else 8), (x - 1, 7), (x + 8, 10 if not focus else 13)], INK, 2)
        if sleeping:
            d.line([(x - 11, 18), (x - 6, 22), (x + 3, 23), (x + 10, 19)], INK, 2.5)
        else:
            d.shape(PAPER, [(x - 12, 19), (x - 4, 12, x + 6, 14), (x + 13, 18),
                            (x + 7, 27, x - 4, 25)], 2.2)
            eye = x + (4 if side else 0)
            d.oval((eye - 4, 15, eye + 5, 26), BLUE, INK, 1.4)
            d.oval((eye + 1, 17, eye + 3, 19), PAPER)
    x = 52 if side else 43
    if expression in ('talk', 'happy', 'yawn'):
        opening = 8 if expression == 'yawn' else 4
        d.shape(COAT_DARK, [(x - 5, 39), (x + 5, 38), (x + 4, 39 + opening, x, 40 + opening),
                            (x - 5, 40)], 1.05)
        if opening > 4:
            d.line([(x - 2, 45), (x + 2, 45)], BERRY_LIGHT, 1.3)
    else:
        d.line([(x - 5, 39), (x, 40), (x + 5, 37 if not focus else 40)], INK, 1.55)
    return d.cutout()


def torso(view):
    d = Drawing(76, 110)
    side = view == 'side'
    d.shape(SKIN, [(24, 7), (47, 6), (48, 19), (58, 25), (67, 26, 71, 41),
                  (64, 57), (55, 68), (56, 101), (46, 104), (21, 103), (18, 87),
                  (14, 68), (5, 50), (6, 33, 19, 25), (24, 17)])
    d.shape(COAT, [(13, 54), (22, 38), (26, 36), (32, 54), (48, 51), (54, 35), (57, 38),
                   (64, 53), (55, 69), (59, 104), (16, 104), (19, 72)])
    d.shape(COAT_DARK, [(21, 61), (36, 67), (55, 64), (51, 83), (55, 100), (19, 101)], 0)
    d.shape(BERRY, [(23, 15), (48, 14), (49, 27), (24, 28)], 2.2)
    if view == 'back':
        d.line([(22, 29), (47, 57), (54, 45)], COAT_DARK, 4.5)
        d.line([(51, 31), (40, 49), (26, 57)], COAT_DARK, 3.7)
    else:
        heart(d, 37 if not side else 45, 26, .49)
        d.shape(PAPER, [(44, 26), (61, 29), (65, 43), (51, 38), (53, 50), (43, 45), (39, 32)], 1.5)
        d.line([(29, 56), (38, 59), (48, 54)], PAPER, 1.9)
    d.line([(23, 77), (26, 91), (24, 98)], '#74616e', 1.1)
    if side:
        d.line([(11, 38), (16, 38), (23, 49), (23, 58)], SHADE, 1.65)
    return d.cutout()


def skirt(view):
    d = Drawing(105, 67)
    d.shape(COAT_DARK, [(25, 6), (79, 6), (83, 22), (92, 48), (76, 60), (61, 53),
                        (54, 58), (46, 53), (30, 60), (14, 48), (22, 21)])
    d.shape(BERRY, [(25, 17), (79, 17), (98, 44), (76, 61), (56, 47), (31, 62), (8, 45)], 2.1)
    if view == 'side':
        d.shape(PAPER, [(26, 20), (69, 19), (87, 40), (76, 49), (58, 43), (47, 54), (18, 46)], 2)
        d.line([(37, 23), (32, 38), (26, 43)], SHADE, 1.4)
    else:
        d.shape(PAPER, [(26, 20), (50, 20), (46, 42), (30, 52), (11, 42)], 2)
        d.shape(PAPER, [(54, 20), (79, 20), (96, 43), (73, 51), (59, 42)], 2)
        d.line([(32, 25), (26, 34), (21, 41)], SHADE, 1.5)
        d.line([(75, 25), (78, 34), (88, 41)], SHADE, 1.5)
    d.shape(BERRY, [(24, 9), (79, 9), (82, 23), (22, 24)], 2)
    buckle = 74 if view == 'side' else 50
    d.shape(PAPER, [(buckle - 6, 13), (buckle + 7, 12), (buckle + 7, 21), (buckle - 5, 21)], 1.5)
    d.line([(buckle - 2, 17), (buckle + 4, 16)], BERRY, 2.3)
    return d.cutout()


def arm(upper, alternate=False):
    d = Drawing(30, 70)
    d.shape(SKIN, [(9, 6), (17, 3), (23, 9), (24, 23), (21, 46), (23, 63),
                  (16, 68), (8, 63), (9, 43), (6, 22), (6, 13)])
    d.shape(SHADE, [(6, 13), (9, 8), (10, 39), (12, 61), (8, 61), (9, 43), (6, 22)], 0)
    if upper:
        d.shape(COAT_DARK, [(6, 17), (25, 16), (24, 26), (7, 29)], 2)
        d.shape(COAT if alternate else COAT_DARK, [(8, 34), (23, 31), (22, 44 if alternate else 39), (8, 44)], 1.8)
        if alternate:
            d.line([(10, 36), (21, 34), (13, 41), (20, 40)], BERRY, 1)
    else:
        d.shape(COAT, [(8, 45), (23, 44), (24, 62), (16, 68), (8, 64)], 2)
        d.line([(10, 54), (22, 52)], BERRY, 2.5)
    return d.cutout()


def hand(opened):
    d = Drawing(44, 49)
    d.shape(COAT_DARK, [(12, 5), (30, 5), (33, 13), (34, 25), (39, 29), (38, 35),
                        (32, 33), (31, 43 if opened else 36), (25, 46 if opened else 41),
                        (21, 34), (16, 43 if opened else 39), (12, 37), (10, 25), (6, 22), (8, 15)])
    d.line([(12, 13), (30, 12)], BERRY, 2.3)
    d.shape(SKIN, [(29, 35), (31, 38), (29, 42 if opened else 39), (25, 42 if opened else 39), (25, 37)], 1)
    d.shape(SKIN, [(15, 31), (20, 34), (17, 40 if opened else 36), (15, 37)], 1)
    return d.cutout()


def leg():
    d = Drawing(36, 86)
    d.shape(SKIN, [(9, 6), (29, 4), (30, 21), (26, 43), (25, 80), (19, 83), (11, 80),
                  (12, 45), (9, 27), (6, 18)])
    d.shape(PAPER, [(11, 32), (28, 30), (26, 49), (25, 80), (19, 82), (11, 79), (12, 48)], 1.4)
    d.shape(COAT_DARK, [(8, 21), (29, 20), (28, 27), (11, 29)], 1.8)
    d.line([(15, 36), (12, 58), (15, 72)], '#ae999c', 1.8)
    return d.cutout()


def boot(view):
    d = Drawing(53, 47)
    toe = 49 if view == 'side' else 36
    d.shape(COAT_DARK, [(8, 5), (30, 7), (28, 18), (32, 28), (toe, 34), (toe, 41),
                        (40 if view == 'side' else 31, 44), (11, 44), (5, 39), (7, 25)])
    d.shape(PAPER, [(10, 8), (25, 9), (23, 19), (27, 29), (20, 34), (11, 31), (11, 23)], 1.6)
    d.shape(BERRY, [(27, 30), (toe - 3, 33), (toe + 1, 38), (toe - 1, 41), (22, 40)], 1.5)
    d.line([(8, 22), (26, 22)], BERRY, 2.2)
    d.line([(8, 42), (toe - 2, 42)], INK, 2.5)
    return d.cutout()


def paper_form(view, pieces):
    """Build a paper silhouette from the same costume drawing as ordinary form."""
    d = Image.new('RGBA', (320, 375))

    def place(name, size, position, mirror=False):
        sprite = pieces[name].resize(size, Image.Resampling.LANCZOS)
        d.alpha_composite(ImageOps.mirror(sprite) if mirror else sprite, position)

    place('hair_' + view, (165, 170), (66 if view == 'side' else 78, 41))
    for offset in (0, 36):
        x = 129 + offset
        place('leg', (27, 72), (x, 248))
        place('boot_side' if view == 'side' else 'boot_front', (33, 30), (x - 4, 306))
    place('upper_arm', (24, 56), (104, 156))
    place('upper_arm_alt', (24, 56), (191, 156), True)
    place('lower_arm', (21, 43), (101, 199))
    place('lower_arm', (21, 43), (197, 199), True)
    place('fist', (22, 24), (101, 233))
    place('fist', (22, 24), (196, 233), True)
    place('torso_' + view, (86, 103), (116, 132))
    place('skirt_' + view, (105, 57), (106, 217))
    place('head_' + view, (150, 137), (84, 12))
    if view != 'back':
        place('side_neutral' if view == 'side' else 'neutral',
              (24 if view == 'side' else 60, 31), (178 if view == 'side' else 128, 91))
    return d.crop(d.getbbox())


def ghost():
    d = Drawing(145, 178)
    d.shape(PAPER, [(13, 104), (4, 67, 26, 35), (47, 13, 74, 14), (108, 12, 128, 42),
                    (143, 69, 132, 107), (138, 131), (128, 153), (118, 144), (98, 164),
                    (81, 150), (62, 165), (46, 147), (29, 154), (25, 130)])
    d.shape(HAIR, [(14, 74), (13, 36, 44, 26), (58, 14), (69, 6, 87, 9), (81, 16),
                   (101, 14, 123, 41), (135, 63), (126, 88), (114, 68), (99, 52),
                   (82, 75), (68, 59), (45, 84), (47, 64), (31, 79), (24, 97)])
    d.shape(BERRY, [(48, 25), (58, 25), (40, 53), (33, 73), (24, 88), (27, 61)], 1.15)
    d.shape(COAT_DARK, [(111, 40), (113, 22), (125, 27), (133, 43), (125, 55)], 1.7)
    heart(d, 124, 51, .88)
    d.oval((43, 85, 55, 105), INK)
    d.oval((89, 82, 101, 104), INK)
    d.line([(69, 105), (74, 108), (79, 104)], INK, 1.9)
    d.line([(33, 119), (42, 129), (42, 145)], '#b5a2a6', 1.6)
    d.line([(103, 141), (108, 130), (112, 121)], '#b5a2a6', 1.6)
    return d.cutout()


def draw_parts():
    pieces = {}
    for view in ('front', 'side', 'back'):
        for name, factory in (('head', head), ('hair', hair), ('torso', torso),
                              ('skirt', skirt), ('boot', boot)):
            pieces[name + '_' + view] = factory(view)
    for emotion in ('neutral', 'blink', 'focused', 'talk', 'happy', 'yawn'):
        pieces[emotion] = face('front', emotion)
        pieces['side_' + emotion] = face('side', emotion)
    pieces.update(upper_arm=arm(True), upper_arm_alt=arm(True, alternate=True),
                  lower_arm=arm(False), leg=leg(), fist=hand(False), open_hand=hand(True),
                  ghost=ghost())
    for view in ('front', 'side', 'back'):
        pieces['paper_' + view] = paper_form(view, pieces)
    pieces['portrait'] = pieces['paper_front']
    return pieces
