"""Register the supplied Kanami turnaround as editable DST body sprites."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
from scipy.ndimage import distance_transform_edt, label

from calibrate_kanami_face import matrix, neutral_face_bases
from inspect_dst_assets import GAME, read_anim, read_game_zip
from paint_kanami_redraw import along_bone, fit_limb, placed
from register_kanami_legs_v2 import outline_points
from retarget_kanami_body import local_anchor


VIEWS = (
    dict(crop=(42, 90, 588, 852), collar=(301, 486),
         head=[(43, 90), (588, 90), (588, 446), (550, 451), (544, 425),
               (526, 410), (510, 402), (494, 396), (474, 383), (457, 368),
               (443, 370), (441, 401), (436, 431), (423, 446), (406, 452),
               (396, 450), (381, 464), (351, 475), (325, 481), (301, 484),
               (271, 481), (243, 477), (215, 469), (207, 479), (189, 494),
               (168, 478), (164, 463), (177, 454), (163, 447), (157, 429),
               (143, 425), (124, 411), (110, 409), (86, 406), (43, 418)],
         torso=[(271, 480), (326, 478), (341, 483), (353, 503), (366, 518),
                (370, 535), (353, 551), (354, 572), (346, 589), (345, 613),
                (259, 614), (258, 583), (248, 567), (242, 548), (230, 538),
                (239, 517), (254, 507), (273, 503)],
         skirt=[(258, 596), (345, 596), (356, 619), (370, 639), (392, 665),
                (409, 688), (425, 701), (401, 710), (424, 743), (412, 752),
                (389, 769), (363, 787), (350, 748), (346, 719), (341, 701),
                (332, 696), (273, 696), (265, 711), (257, 750), (239, 797),
                (219, 775), (181, 744), (203, 713), (184, 701), (203, 679),
                (224, 651), (245, 626)],
         shoulders=((262, 541), (346, 541)), waist=((272, 609), (330, 609))),
    dict(crop=(594, 100, 1055, 853), collar=(903, 486),
         head=[(600, 100), (1054, 100), (1054, 416), (1000, 416), (999, 440),
               (988, 462), (970, 476), (950, 482), (915, 485), (883, 482),
               (859, 472), (856, 484), (845, 493), (826, 481), (820, 467),
               (827, 458), (830, 452), (814, 443), (809, 425), (814, 412),
               (795, 421), (775, 410), (759, 394), (756, 374), (744, 363),
               (705, 357), (661, 359), (641, 341), (613, 331), (600, 309)],
         torso=[(863, 478), (920, 478), (929, 489), (936, 513), (949, 538),
                (950, 557), (938, 578), (931, 616), (868, 616), (861, 591),
                (857, 558), (839, 543), (843, 514), (855, 503)],
         skirt=[(867, 595), (929, 595), (934, 624), (939, 650), (952, 690),
                (947, 709), (951, 728), (927, 741), (899, 748), (880, 750),
                (859, 761), (832, 803), (816, 776), (793, 756), (797, 743),
                (771, 730), (789, 699), (779, 680), (804, 661), (830, 647),
                (852, 630)],
         shoulders=((893, 540), (903, 542)), waist=((874, 609), (927, 609))),
    dict(crop=(1108, 91, 1658, 852), collar=(1396, 482),
         head=[(1111, 91), (1657, 91), (1657, 443), (1591, 444), (1575, 424),
               (1553, 417), (1517, 421), (1486, 437), (1461, 466), (1448, 489),
               (1428, 496), (1404, 485), (1387, 467), (1371, 478), (1347, 480),
               (1313, 469), (1287, 455), (1268, 437), (1257, 411), (1238, 406),
               (1219, 411), (1193, 434), (1174, 468), (1153, 498), (1138, 487),
               (1116, 450), (1111, 450)],
         torso=[(1375, 476), (1423, 480), (1435, 504), (1452, 514), (1467, 531),
                (1454, 548), (1451, 575), (1440, 588), (1440, 614), (1357, 617),
                (1359, 589), (1342, 571), (1334, 546), (1339, 529), (1355, 516),
                (1371, 505)],
         skirt=[(1358, 596), (1440, 596), (1447, 621), (1465, 651), (1484, 675),
                (1516, 701), (1502, 716), (1525, 745), (1494, 766), (1473, 797),
                (1454, 750), (1442, 708), (1433, 692), (1367, 692), (1354, 705),
                (1342, 750), (1331, 787), (1309, 769), (1286, 743), (1303, 714),
                (1285, 701), (1307, 677), (1335, 644), (1350, 620)],
         shoulders=((1366, 543), (1438, 543)), waist=((1368, 609), (1430, 609))),
)

# Points follow the original wrist, elbow and ankle axes. The slanted sleeves
# are unrotated once, then posed from their shoulders by the existing rig.
LIMBS = {
    'mesh_upper': (0, [(227, 537), (240, 536), (257, 541), (251, 567), (231, 582),
                       (213, 577), (220, 547)], (245, 531), (232, 569)),
    'mesh_lower': (0, [(231, 557), (253, 567), (244, 591), (226, 622), (216, 647),
                       (179, 630), (193, 613), (206, 582), (214, 561)], (231, 567), (200, 631)),
    'plain_upper': (0, [(347, 518), (371, 521), (381, 550), (389, 576), (378, 589),
                        (353, 575), (341, 547)], (355, 533), (375, 577)),
    'plain_lower': (0, [(358, 569), (384, 564), (399, 589), (427, 624), (435, 642),
                        (405, 649), (394, 628), (370, 596)], (376, 577), (417, 635)),
    'fist': (0, [(178,639),(185,636),(196,637),(204,641),(209,647),(210,655),
                 (207,666),(202,672),(197,673),(193,677),(187,679),(180,678),
                 (173,675),(166,670),(163,664),(163,655),(165,649),(170,643)], (196, 643), (185, 676)),
    'strapped': (0, [(235, 699), (299, 691), (301, 730), (302, 763), (303, 800),
                     (263, 800), (253, 758), (242, 753)], (282, 704), (283, 791)),
    'unstrapped': (0, [(306, 689), (354, 690), (355, 721), (351, 750), (349, 797),
                       (311, 797), (306, 765)], (330, 703), (329, 791)),
    'profile_leg': (1, [(856, 687), (920, 690), (929, 709), (922, 744), (907, 762),
                         (902, 796), (854, 796), (854, 766), (851, 746)], (895, 697), (881, 788)),
    'rear_strapped': (2, [(1398, 690), (1452, 686), (1458, 716), (1455, 744),
                          (1449, 795), (1408, 796), (1407, 747)], (1425, 700), (1429, 792)),
    'rear_plain': (2, [(1358, 690), (1402, 690), (1402, 724), (1404, 748),
                       (1394, 796), (1357, 796), (1350, 743)], (1377, 704), (1376, 792)),
}

BOOTS = {
    'front': (0, [(259, 784), (302, 782), (306, 813), (306, 849), (252, 849), (253, 809)], (283, 791)),
    'side': (1, [(851, 780), (909, 782), (905, 808), (932, 830), (932, 849), (850, 849), (849, 810)], (878, 788)),
    'back': (2, [(1353, 783), (1398, 783), (1402, 811), (1401, 850), (1352, 850)], (1376, 791)),
}


def polygon(size, points):
    mask = Image.new('L', size)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    return mask


def isolate_sheet(sheet):
    rgb = np.asarray(sheet.convert('RGB'), dtype=np.int16)
    minimum, maximum = rgb.min(axis=2), rgb.max(axis=2)
    gray = ((maximum - minimum) < 11) & (minimum > 108) & (maximum < 180)
    regions, count = label(gray, structure=np.ones((3, 3), dtype=np.uint8))
    areas = np.bincount(regions.ravel(), minlength=count+1)
    background = (regions > 0) & (areas[regions] > 90)
    # Remove the neutral backdrop through enclosed ribbon and limb gaps too.
    alpha = Image.fromarray(np.uint8(~background) * 255)
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    out = sheet.convert('RGBA')
    out.putalpha(alpha)
    return out


def shape(sheet, points):
    image = sheet.copy()
    image.putalpha(ImageChops.multiply(sheet.getchannel('A'), polygon(sheet.size, points)))
    return image


def trim_region(image):
    return image.crop(image.getchannel('A').getbbox())


def costume(sheet, index, torso, skirt):
    # The illustration has the near hand IN FRONT of the skirt. Reconstruct
    # its hidden panel in garment coordinates before splitting off the lining.
    # Keep the unmodified coverage matte for cutting the rear hair.
    if index == 1:
        mask = polygon(sheet.size, [(817,646),(830,617),(854,600),(878,598),
            (872,625),(866,649),(870,666),(861,681),(849,685),(824,684),(811,677),(807,661)])
        canvas = np.asarray(skirt).copy()
        y,x = np.where((np.asarray(mask)>0) & (canvas[:,:,3]>0))
        # Continue the blank flared panel from just above its striped hem.
        u = np.clip((x-(856-(y-617)*.94))/39,0,1)
        ink = np.array([197,183,207])*(1-u[:,None])+np.array([250,245,250])*u[:,None]
        canvas[y,x,:3]=ink.round().astype('uint8')
        skirt=Image.fromarray(canvas)
        alpha=skirt.getchannel('A')
        edge=ImageChops.subtract(alpha,alpha.filter(ImageFilter.MinFilter(9)))
        edge=ImageChops.multiply(edge,mask)
        skirt.paste((37,27,43,255),(0,0,*skirt.size),edge)
    # The opening between the pink tails belongs to the independently posed
    # thighs. Trace its hem as well as the two inner lining edges.
    holes=(
        [(240,806),(247,768),(239,706),(247,704),(264,704),(276,696),
         (301,693),(314,693),(339,696),(348,705),(360,705),(354,743),(366,806)],
        [(829,813),(849,758),(860,717),(867,697),(878,691),(881,697),
         (887,698),(891,687),(906,689),(923,697),(917,730),(907,759),(903,813)],
        [(1330,805),(1341,758),(1346,706),(1354,705),(1369,699),(1377,693),
         (1402,692),(1425,693),(1437,699),(1450,705),(1460,705),(1457,747),(1473,805)])
    skirt.putalpha(ImageChops.subtract(skirt.getchannel('A'),polygon(sheet.size,holes[index])))
    # Only neckline, straps and bodice are owned by the torso. A skin cap
    # above the sleeve reads as a fixed second upper arm whenever it swings.
    shoulder_cuts=(
        [[(221,515),(267,508),(267,519),(252,536),(249,558),(231,558)],
         [(343,509),(381,509),(385,554),(363,552),(355,531)]],
        [[(823,507),(857,502),(875,510),(892,518),(886,533),(879,545),
          (874,564),(866,590),(865,610),(825,609)]],
        [[(1324,511),(1364,508),(1363,532),(1350,550),(1346,571),(1321,570)],
         [(1430,507),(1478,508),(1482,566),(1451,566),(1446,542),(1437,534)]])
    for path in shoulder_cuts[index]:
        torso.putalpha(ImageChops.subtract(torso.getchannel('A'),polygon(sheet.size,path)))
    return torso,skirt


def stocking(sheet,name,entry):
    """Map the illustrated stocking centreline to the leg, excluding the shoe."""
    _,points,start,end=LIMBS[name]
    contour={
        'strapped':[(245,697),(299,694),(301,724),(300,753),(300,795),
                    (263,795),(260,778),(259,758),(246,757),(240,734),(237,711)],
        'unstrapped':[(308,693),(352,694),(356,709),(353,728),(349,752),
                      (348,790),(312,790),(311,759),(308,735)],
        'profile_leg':[(876,691),(904,689),(920,697),(920,709),(916,735),
                       (909,755),(900,788),(855,788),(858,758),(860,752),(858,749),(858,711)],
        'rear_plain':[(1362,693),(1400,693),(1402,725),(1399,754),(1396,788),
                      (1361,788),(1358,758),(1359,751),(1352,726),(1348,706)],
        'rear_strapped':[(1405,694),(1440,692),(1449,703),(1458,704),(1457,725),
                         (1452,741),(1448,750),(1444,789),(1410,789),(1407,750),(1403,724)]}
    source=shape(sheet,contour[name])
    if name.startswith('rear_'):
        # The approved rear drawing has the double band just above the
        # stocking. Keep the original thigh under the hair and compress the
        # exposed stocking to meet the cuff at its unchanged ankle.
        rows=np.arange(source.height)
        donor=np.interp(rows,[0,690,730,758,785,922],[0,690,710,741,785,922])
        source=Image.fromarray(np.asarray(source)[np.rint(donor).astype(int)])
    cut={'strapped':785,'unstrapped':785,'rear_plain':783,'rear_strapped':783,'profile_leg':781}[name]
    a=np.array(source)
    # Carry just the stocking under the collar. Never sample a second boot rim.
    for y in range(cut,cut+13):
        a[y]=a[cut-1]
    a[cut+13:,:,3]=0
    # Exclude the adjacent leg or skirt lining at the outside of the calf.
    sides={'strapped':(261,301),'unstrapped':(310,348),'rear_plain':(1357,1395),
           'rear_strapped':(1407,1444),'profile_leg':(856,897)}
    lo,hi=sides[name]
    a[cut-22:,:lo,3]=0
    a[cut-22:,hi+1:,3]=0
    im=Image.fromarray(a)
    x,y,_,_=im.getchannel('A').getbbox()
    im=trim_region(im)
    p=np.array(start,float)-(x,y); q=np.array(end,float)-(x,y)
    p1=local_anchor(entry,0); p2=local_anchor(entry,1)
    joints=entry['local_anchors']
    result=Image.new('RGBA',tuple(entry['canvas']))
    if len(joints)==3:
        k=p+(q-p)*.55
        sections=[(p,k,p1,np.array(joints[1]),True),(k,q,np.array(joints[1]),p2,False)]
    else:
        sections=[(p,q,p1,p2,None)]
    for s,t,j,h,upper in sections:
        src=t-s; dst=h-j; axis=dst/np.linalg.norm(dst)
        # Source x is horizontal; the second column includes the slant
        # necessary to transform BOTH real endpoints, independent of holster width.
        lateral=np.array([axis[1],-axis[0]])*.37
        affine=np.column_stack((lateral,(dst-lateral*src[0])/src[1]))
        inv=np.linalg.inv(affine)
        origin=np.asarray(entry['centre'])-np.asarray(entry['canvas'])/2
        donor=im
        if upper is not None:
            donor=im.copy(); matte=donor.getchannel('A')
            ImageDraw.Draw(matte).rectangle((0,int(t[1]+3),im.width,im.height) if upper
                else (0,0,im.width,int(s[1]-3)),fill=0)
            donor.putalpha(matte)
        result.alpha_composite(donor.transform(result.size,Image.Transform.AFFINE,
            tuple(np.c_[inv,s+inv@(origin-j)].flat),Image.Resampling.BICUBIC))
    return result


def normalized(piece, start, end):
    """Straighten the source limb's own joint axis and retain its printed detail."""
    left, top, _, _ = piece.getchannel('A').getbbox()
    piece = trim_region(piece)
    start, end = np.asarray(start) - (left, top), np.asarray(end) - (left, top)
    delta = end - start
    angle = np.degrees(np.arctan2(-delta[0], delta[1]))
    return trim_region(piece.rotate(angle, Image.Resampling.BICUBIC, expand=True))


def roomy(entry, width, height, centre=None):
    entry['canvas'] = [width, height]
    if centre is not None:
        entry['centre'] = list(centre)


def source_projection(image, source, target, scale, entry, *, angle=0, mirror=False):
    left, top, _, _ = image.getchannel('A').getbbox()
    image = trim_region(image)
    point = np.asarray(source) - (left, top)
    if mirror:
        image = ImageOps.mirror(image)
        point[0] = image.width - 1 - point[0]
    return placed(image, point, target, scale, angle, entry['canvas'], entry['centre'])


def curtain(sheet, view, index, covered, fill_sheet):
    """Keep the visible hair from the reference and extend it under the cutouts."""
    alpha = sheet.getchannel('A')
    used = Image.new('L', sheet.size)
    for part_index, part in enumerate(covered):
        matte = part.getchannel('A')
        if index == 2 and part_index == 0:
            # The rear scalp and the loose hair are continuous in the reference.
            # Let their contours overlap as the lower hair swings away.
            matte = matte.filter(ImageFilter.MinFilter(25))
        else:
            matte = matte.filter(ImageFilter.MaxFilter(5))
        used = ImageChops.lighter(used, matte)
    # Both fists and sleeves occlude the reference hair. Only the near fist
    # is otherwise present as a source cutout. Leave no fixed glove behind
    # when the independently animated fist swings away from the curtain.
    if index==0:
        for points in (
            [(223,536),(237,508),(259,505),(269,516),(262,561),(234,608),
             (220,640),(215,664),(198,684),(179,684),(160,669),(159,648),(175,632),(185,612)],
            [(340,515),(360,508),(375,518),(394,573),(411,600),(429,619),
             (441,638),(448,650),(447,668),(439,680),(418,683),(401,671),
             (392,649),(380,626),(356,591),(343,554)]):
            used=ImageChops.lighter(used,polygon(sheet.size,points))
    visible = ImageChops.subtract(alpha, used)
    left, top, right, bottom = view['crop']
    y0 = (365, 295, 352)[index]
    y1 = (742, 777, 744)[index]
    band = polygon(sheet.size, [(left, y0), (right, y0), (right, y1), (left, y1)])
    visible = ImageChops.multiply(band, visible)
    root = (
        [(145, 391), (407, 384), (457, 496), (445, 617), (440,659),(425,683),(376, 694),
         (262, 726), (155, 674), (111, 568)],
        [(683,331),(804,319),(876,401),(880,447),(877,492),(871,533),
         (867,563),(857,611),(845,650),(834,674),(819,694),
         (804,711),(779,735),(751,749),(738,754),(684,681),(640,582)],
        [(1205, 379), (1550, 374), (1607, 537), (1543, 643), (1444, 713),
         (1334, 715), (1224, 660), (1170, 577)],
    )[index]
    labels, _ = label(np.asarray(visible) > 0)
    sizes = np.bincount(labels.ravel())
    raw = (labels != 0) & (sizes[labels] >= 160)
    # Retain only long side curls. Exclude any costume islands at the centre.
    exclusion = polygon(sheet.size, view['skirt']).filter(ImageFilter.MaxFilter(9))
    raw &= np.asarray(exclusion) == 0
    art = sheet.copy()
    art.putalpha(Image.fromarray(raw.astype('uint8') * 255))
    mask = np.asarray(polygon(sheet.size, root)) > 0
    mask &= np.asarray(alpha) > 0
    # Close the cut beneath the torso with a darker mass. Reference pixels
    # overlay the fill, so the original ink and lavender highlights stay sharp.
    bounds = [(45, 277, 550, 739), (596, 229, 927, 771), (1117, 257, 1650, 741)][index]
    sw = fill_sheet.width
    crop_x = (0, round(sw*.339), round(sw*.598), sw)
    fill = trim_region(fill_sheet.crop((crop_x[index], 0, crop_x[index+1], fill_sheet.height)))
    fill = fill.resize((bounds[2]-bounds[0], bounds[3]-bounds[1]), Image.Resampling.LANCZOS)
    # Continue the underpaint's own lavender shades behind the detached
    # sleeve. An empty hole here flashes background as the side arm swings.
    fill_pixels=np.asarray(fill)
    _,nearest=distance_transform_edt(fill_pixels[:,:,3]<180,return_indices=True)
    extended=fill_pixels[nearest[0],nearest[1],:3].astype(float)
    extended=(extended*.68+np.array([126,108,146])*.32).astype('uint8')
    backdrop=Image.fromarray(extended).filter(ImageFilter.GaussianBlur(3)).convert('RGBA')
    backdrop.alpha_composite(fill)
    underpaint = Image.new('RGBA', sheet.size)
    underpaint.alpha_composite(backdrop, bounds[:2])
    # Feather only the underpaint; reference outlines and curled tips retain
    # the original alpha. This makes room for changing arm and leg positions.
    matte = Image.fromarray(mask.astype('uint8') * 255).filter(ImageFilter.GaussianBlur(3))
    underpaint.putalpha(ImageChops.multiply(matte,underpaint.getchannel('A')))
    out = underpaint
    out.alpha_composite(art)
    return out


def mouth_box(side):
    return (961, 441, 981, 455) if side else (281, 440, 328, 457)


def clear_mouth(head, side):
    """Recover skin color from the two edges of the smile's small bounding box."""
    box = mouth_box(side)
    pixels = np.array(head.crop(box))
    left = np.median(pixels[:, :3], axis=1)
    right = np.median(pixels[:, -3:], axis=1)
    weight = np.linspace(0., 1., pixels.shape[1])[None, :, None]
    skin = ((1-weight)*left[:, None]+weight*right[:, None]).astype('uint8')
    clean = head.copy()
    clean.paste(Image.fromarray(skin), box[:2])
    return clean


def expression(sheet, clean, side, semantic):
    """Export transparent mouth ink; skin always comes from the head symbol."""
    box = mouth_box(side)
    cut = Image.new('RGBA', (box[2]-box[0], box[3]-box[1]))
    if semantic.endswith(('talk', 'yawn', 'happy')):
        draw = ImageDraw.Draw(cut)
        height = 5 if semantic.endswith('talk') else 9
        mx, my = cut.width/2, cut.height/2-3
        radius = 4 if side else 7
        draw.ellipse((mx-radius, my, mx+radius, my+height), fill='#763647')
        if height > 5:
            draw.line((mx-2, my+height-2, mx+2, my+height-2), fill='#ef8c9d', width=2)
    else:
        original = np.array(sheet.crop(box), dtype=np.int16)
        skin = np.array(clean.crop(box), dtype=np.int16)
        opacity = np.clip((skin[:, :, 1]-original[:, :, 1]-4)*1.55, 0, 255).astype('uint8')
        cut = Image.new('RGBA', cut.size, '#732f41')
        cut.putalpha(Image.fromarray(opacity))
    src = Image.new('RGBA', sheet.size)
    src.alpha_composite(cut, box[:2])
    return src


def blink_head(head, side):
    """Paint closed lids into a full head frame so the atlas has no skin patches."""
    eyes = ([
        ([(893, 376), (911, 374), (927, 366), (930, 360), (937, 367), (951, 366),
          (967, 374), (974, 389), (968, 403), (963, 424), (951, 433), (937, 431),
          (919, 424), (909, 409), (900, 390)], (934, 411), (900, 394), (966, 396)),
    ] if side else [
        ([(187, 382), (202, 379), (213, 374), (211, 363), (225, 373), (235, 371),
          (252, 371), (270, 377), (277, 388), (276, 408), (270, 422), (259, 431),
          (239, 430), (223, 425), (213, 418), (204, 407), (198, 391)],
         (237, 411), (201, 398), (273, 398)),
        ([(328, 393), (339, 379), (359, 371), (374, 370), (384, 368), (391, 360),
          (392, 370), (402, 367), (399, 377), (416, 383), (405, 396), (398, 416),
          (387, 426), (372, 432), (349, 431), (338, 425), (332, 410)],
         (369, 411), (333, 398), (403, 396)),
    ])
    result = head.copy()
    for points, middle, start, end in eyes:
        region = polygon(head.size, points).filter(ImageFilter.GaussianBlur(1.5))
        box = region.getbbox()
        matte = region.crop(box)
        skin = Image.new('RGBA', matte.size)
        draw = ImageDraw.Draw(skin)
        for y in range(skin.height):
            shade = round(12*y/max(1,skin.height-1))
            draw.line((0,y,skin.width,y), fill=(247+shade//3,222+shade,219+shade,255))
        skin.putalpha(matte)
        result.alpha_composite(skin, box[:2])
        width = 4 if side else 5
        draw = ImageDraw.Draw(result)
        curve = []
        for t in np.linspace(0,1,31):
            x = (1-t)**2*start[0]+2*(1-t)*t*middle[0]+t*t*end[0]
            y = (1-t)**2*start[1]+2*(1-t)*t*middle[1]+t*t*end[1]
            curve.append((round(x),round(y)))
        draw.line(curve, fill='#411e2f', width=width, joint='curve')
        draw.line((start, (start[0]-5,start[1]-5)),fill='#411e2f',width=width-1)
        draw.line((end, (end[0]+4,end[1]-5)),fill='#411e2f',width=width-1)
    return result


def lining(sheet, index, skirt):
    """Free the long pink panels so a lifted leg can cover them."""
    paths = (
        [(190, 694), (236, 686), (270, 691), (355, 689), (413, 689),
         (439, 796), (174, 804)],
        [(786, 676), (822, 683), (850, 704), (881, 699), (955, 690), (957, 806), (755, 811)],
        [(1290, 693), (1340, 685), (1383, 694), (1446, 689),
         (1511, 687), (1544, 804), (1265, 804)],
    )
    values = np.asarray(skirt, dtype=np.int16)
    r, g, b, alpha = np.moveaxis(values, -1, 0)
    chroma = (r - g > 22) & (b - g > 12) & (alpha > 0)
    # Extend the fabric selection a few pixels to catch its ink outline.
    pink = Image.fromarray(chroma.astype('uint8') * 255).filter(ImageFilter.MaxFilter(13))
    cut = ImageChops.multiply(pink, polygon(sheet.size, paths[index]))
    tail = skirt.copy()
    tail.putalpha(ImageChops.multiply(skirt.getchannel('A'), cut))
    front = skirt.copy()
    front.putalpha(ImageChops.subtract(skirt.getchannel('A'), cut.filter(ImageFilter.MinFilter(5))))
    return front, tail


def write_sprite(out, entry, image, semantic):
    path = out / entry['image']
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    entry.update(semantic=semantic, empty=image.getchannel('A').getbbox() is None)


APPROVED_BACK = Path(__file__).resolve().parents[1] / 'art/klbq_kanami/drafts/香奈美-背面-后发覆裙.png'
BACK_BOX = (1116, 96, 1654, 848)


def approved_back_parts(reference, approved):
    """Register the approved cutout without sampling clothes into the hair."""
    if approved.size != (1061, 1483):
        raise ValueError('Unexpected size of approved back artwork')
    x, y, right, bottom = BACK_BOX
    size = (right-x, bottom-y)
    plate = approved.resize(size, Image.Resampling.LANCZOS)
    composite = reference.convert('RGBA')
    # Restore the grey ground in the old rear column using its clean gutters.
    rgb = np.asarray(composite.convert('RGB'), dtype=float)
    left, end = 1104, 1662
    a = np.median(rgb[:,left-4:left], axis=1)
    b = np.median(rgb[:,end:end+4], axis=1)
    t = np.linspace(0,1,end-left)[None,:,None]
    ground = Image.fromarray(np.uint8(a[:,None]*(1-t) + b[:,None]*t))
    composite.paste(ground, (left,0))
    composite.alpha_composite(plate, (x,y))
    # The lower contour travels around each individual lock, up into the
    # gaps where the skirt and stocking show through. Everything underneath
    # remains a movable garment or leg from the original disassembly.
    edge = [(0,1330),(324,1330),(345,1195),(355,1176),(360,1188),
            (376,1206),(392,1222),(392,1236),(385,1247),(403,1244),
            (418,1234),(429,1217),(429,1183),(443,1195),(462,1206),
            (496,1222),(531,1237),(548,1253),(551,1222),(558,1247),
            (564,1250),(569,1216),(581,1203),(601,1194),(628,1183),
            (627,1208),(638,1223),(653,1236),(681,1244),(671,1230),
            (675,1212),(692,1196),(707,1180),(718,1194),(728,1212),
            (725,1232),(717,1246),(740,1223),(751,1201),(794,1330),(1061,1330)]
    matte = polygon(approved.size, [(0,0),(1061,0),*reversed(edge)])
    hair = approved.copy()
    hair.putalpha(ImageChops.multiply(approved.getchannel('A'), matte))
    aligned = Image.new('RGBA', reference.size)
    aligned.alpha_composite(hair.resize(size,Image.Resampling.LANCZOS),(x,y))
    return composite, aligned


def rear_skirt_panels(skirt, approved):
    """Keep a covered waist for motion, draw the visible lining from the approved PNG."""
    panels=Image.new('L',approved.size)
    for path in (
        [(346,1198),(357,1186),(381,1208),(395,1226),(427,1209),(450,1196),
         (460,1231),(462,1260),(447,1305),(417,1273),(402,1269),(382,1256),(351,1225)],
        [(643,1207),(657,1201),(682,1199),(706,1179),(726,1192),(736,1221),
         (704,1256),(681,1276),(665,1295),(649,1257)]):
        ImageDraw.Draw(panels).polygon(path,fill=255)
    # Exclude lavender strands from the garment so it can move independently.
    rgba=np.asarray(approved,dtype=int)
    red,green,blue=rgba[:,:,:3].transpose(2,0,1)
    fabric=((red-blue>8)&(red-green>22)) | ((red>211)&(green>205)&(blue>210))
    color=Image.fromarray(np.uint8(fabric)*255).filter(ImageFilter.MaxFilter(9))
    tail=approved.copy()
    tail.putalpha(ImageChops.multiply(approved.getchannel('A'),ImageChops.multiply(panels,color)))
    sx,sy=.419,.48
    placed_tail=tail.transform(skirt.size,Image.Transform.AFFINE,
        (1/sx,0,535-1399/sx,0,1/sy,1000-609/sy),Image.Resampling.BICUBIC)
    # Tuck the old underdrawing behind the new, narrower hem.
    y,x=np.indices((skirt.height,skirt.width))
    t=np.clip((y-618)/76,0,1)
    ix=np.rint(1399+(x-1399)/(1-.29*t)).astype(int).clip(0,skirt.width-1)
    iy=np.rint(y+(.16*t)*(y-618)).astype(int).clip(0,skirt.height-1)
    base=np.asarray(skirt)[iy,ix].copy()
    base[701:,:,3]=0
    result=Image.fromarray(base)
    result.alpha_composite(placed_tail)
    return result


def paint(reference, hair_reference, baseline, out):
    # The original is also the underdrawing of garments occluded in the
    # approved rear view. Rebuilding from the assembled sheet must retain it.
    if reference.name=='turnaround-reference.png' and (reference.parent/'turnaround-underdrawing.png').is_file():
        reference=reference.parent/'turnaround-underdrawing.png'
    with Image.open(reference) as im:
        if im.size != (1704, 923):
            raise ValueError('Expected the supplied 1704 by 923 turnaround')
        sheet = isolate_sheet(im)
        with Image.open(APPROVED_BACK) as source:
            back_reference = source.convert('RGBA')
        composite, approved_hair = approved_back_parts(im, back_reference)
    with Image.open(hair_reference) as im:
        fill_sheet = im.convert('RGBA')
        if fill_sheet.getchannel('A').getextrema() != (0, 255):
            raise ValueError('Rear hair underpainting needs transparent gutters')
    manifest = json.loads((baseline / 'registration.json').read_text(encoding='utf8'))
    records = manifest['frames']
    # Remove previous sleeve alternates and regenerate them with this reference.
    records = {key: value for key, value in records.items()
               if key.split('/')[0] != 'kanami_skirt_tail'
               and key.split('/')[0] != 'kanami_shin'
               and not (key.split('/')[0] in ('arm_upper', 'arm_lower', 'leg', 'torso_pelvis', 'headbase', 'headbase_hat')
                        and int(key.split('/')[1]) >= 32)}
    out.mkdir(parents=True, exist_ok=True)
    forms_art = Path(__file__).resolve().parents[1] / 'art/klbq_kanami'
    shutil.copyfile(forms_art / 'ghost.png', out / 'ghost.png')
    shutil.copyfile(reference, out / 'turnaround-underdrawing.png')
    composite.convert('RGB').save(out / 'turnaround-reference.png')
    shutil.copyfile(hair_reference, out / 'hair-underpaint.png')
    lim = {name: normalized(shape(sheet, points), start, end)
           for name, (_, points, start, end) in LIMBS.items()}
    parts = []
    for index, view in enumerate(VIEWS):
        head, torso, skirt = [shape(sheet, view[key]) for key in ('head', 'torso', 'skirt')]
        additional = [shape(sheet, points) for _, (facing, points, *_) in LIMBS.items() if facing == index]
        if index != 0:
            # A sleeve visible only in this angle must be taken out of rear hair.
            arms = ([(847, 529), (888, 535), (884, 573), (867, 607), (861, 659),
                     (833, 683), (808, 672), (818, 639), (825, 601), (828, 562)]
                    if index == 1 else [(1338, 530), (1462, 526), (1485, 574), (1538, 638),
                                        (1544, 665), (1530, 682), (1509, 679), (1468, 625),
                                        (1428, 578), (1375, 579), (1331, 640), (1302, 680),
                                        (1273, 679), (1257, 658), (1274, 629), (1313, 584)])
            additional.append(shape(sheet, arms))
        hair = curtain(sheet, view, index, [head, torso, skirt, *additional], fill_sheet)
        torso,skirt=costume(sheet,index,torso,skirt)
        if index==2:
            skirt=rear_skirt_panels(skirt, back_reference)
        skirt_front, tail = lining(sheet, index, skirt)
        clean = clear_mouth(head, index == 1) if index < 2 else head
        parts.append(dict(head=clean, portrait_head=head, torso=torso, skirt=skirt, hair=hair,
                          skirt_front=skirt_front, tail=tail,
                          blink=blink_head(clean, index == 1) if index < 2 else None))
        direction=('front','side','back')[index]
        if index == 2:
            back_reference.save(out / 'view_back.png')
            # An interior skull backs up the hair when a hat hides the regular
            # hair track. The loose hair will be drawn above the body.
            scalp = approved_hair.copy()
            matte = approved_hair.getchannel('A').filter(ImageFilter.MinFilter(13))
            matte = ImageChops.multiply(matte,polygon(sheet.size,view['head']))
            scalp.putalpha(matte)
            parts[2]['head'] = scalp
            parts[2]['hair'] = approved_hair
        else:
            trim_region(sheet.crop(view['crop'])).save(out / f'view_{direction}.png')
        shutil.copyfile(forms_art / f'paper-{direction}.png',out / f'paper_{direction}.png')
    shutil.copyfile(out / 'view_front.png', out / 'portrait.png')
    trim_region(parts[0]['portrait_head']).save(out / 'avatar.png')

    idle = read_anim(read_game_zip('player_idles', 'anim.bin'))
    bases = neutral_face_bases(idle)
    hair_to_head = {}
    for index, facing in enumerate((8, 5, 2)):
        elements = next(clip['frames'][0]['elements'] for clip in idle
                        if clip['name'] == 'idle_loop' and clip['facing'] == facing)
        head = next(e for e in elements if e['symbol'] == 'headbase')
        hair = next(e for e in elements if e['symbol'] == 'hair')
        hair_to_head[str(index)] = (np.linalg.inv(matrix(head)) @ matrix(hair)).tolist()

    for key, entry in list(records.items()):
        symbol, number = key.split('/')
        number = int(number)
        semantic = entry['semantic']
        image = None
        if symbol in ('headbase', 'headbase_hat') and number != 3:
            index = number if number < 3 else 0
            roomy(entry, 316, 300, (0, -58))
            entry['rigid_head'] = True
            image = source_projection(parts[index]['head'], VIEWS[index]['collar'],
                                      entry['neck_anchor'], .442, entry, mirror=index == 2)
            if index < 2:
                alternate = dict(entry, image=f'{symbol}/{symbol}-{number+32}.png')
                closed = source_projection(parts[index]['blink'], VIEWS[index]['collar'],
                                           entry['neck_anchor'], .442, entry)
                write_sprite(out, alternate, closed, 'closed eyes with original head silhouette')
                records[f'{symbol}/{number+32}'] = alternate
        elif symbol in ('hair', 'hair_hat') and number < 3:
            index = number
            roomy(entry, 354, 420 if index==2 else 355, (0, 50 if index==2 else 75))
            head_entry = records[f'headbase/{index}']
            head_map = np.array(hair_to_head[str(index)])
            head_canvas = dict(canvas=[400,480],centre=[0,0]) if index==2 else entry
            sprite_in_head = source_projection(parts[index]['hair'], VIEWS[index]['collar'],
                                               head_entry['neck_anchor'], .442,
                                               head_canvas, mirror=index == 2)
            origin = np.array(entry['centre']) - np.array(entry['canvas']) / 2
            head_origin = np.array(head_canvas['centre']) - np.array(head_canvas['canvas'])/2
            affine = np.c_[head_map[:2, :2], head_map[:2, :2] @ origin + head_map[:2, 2] - head_origin]
            image = sprite_in_head.transform(tuple(entry['canvas']), Image.Transform.AFFINE,
                                            tuple(affine.flat), Image.Resampling.BICUBIC)
            pivot = np.linalg.solve(head_map, np.r_[head_entry['neck_anchor'], 1])[:2]
            entry['hair_pivot'] = [float(pivot[0]), float(pivot[1]-43)]
            if index == 2:
                # In hair-local space the crown stays still. Only the lower
                # locks flex, preventing a duplicate outline around the scalp.
                variants = {}
                width, height = image.size
                for displacement in (-6,-4,-2,2,4,6):
                    number_alt = 40 + len(variants)
                    variants[str(displacement)] = number_alt
                    mesh = []
                    for top in range(0,height,4):
                        bottom=min(height,top+4)
                        def shift(row):
                            weight=np.clip((row+origin[1]-pivot[1]+18)/130,0,1)
                            return displacement*weight*weight*(3-2*weight)
                        u,v=shift(top),shift(bottom)
                        mesh.append(((0,top,width,bottom),(-u,top,-v,bottom,width-v,bottom,width-u,top)))
                    alt = dict(entry,image=f'{symbol}/{symbol}-{number_alt}.png')
                    write_sprite(out,alt,image.transform(image.size,Image.Transform.MESH,mesh,Image.Resampling.BICUBIC),'rear hair sway')
                    records[f'{symbol}/{number_alt}']=alt
                entry['sway_frames']=variants
        elif symbol == 'face':
            side = semantic.startswith('side_')
            index = int(side)
            roomy(entry, 280, 260, (0, 12))
            patch = expression(sheet, parts[index]['head'], side, semantic)
            head_entry = records[f'headbase/{index}']
            target = head_entry['neck_anchor']
            head_patch = source_projection(patch, VIEWS[index]['collar'], target, .442,
                                           dict(canvas=entry['canvas'], centre=entry['centre']))
            origin = np.asarray(entry['centre'])-np.asarray(entry['canvas'])/2
            linear = bases[index]
            offset = np.array(entry['head_eye_anchor']) - linear @ np.array(entry['local_eye_anchor'])
            affine = np.c_[linear, linear @ origin + offset - origin]
            image = head_patch.transform(tuple(entry['canvas']), Image.Transform.AFFINE,
                                         tuple(affine.flat), Image.Resampling.BICUBIC)
        elif symbol == 'torso' and number != 10:
            index = min(number // 3, 2) if number != 9 else 1
            view = VIEWS[index]
            source_waist = np.mean(view['waist'], axis=0)
            target_waist = np.mean(entry['waist_edges'], axis=0)
            roomy(entry, 146, 146)
            image = source_projection(parts[index]['torso'], source_waist, target_waist,
                                      .465, entry, angle=90 if number == 9 else 0)
            source_neck = view['collar']
            points = [source_neck, *view['shoulders'], *view['waist']]
            delta = (np.asarray(points) - source_waist) * .465
            if number == 9:
                delta = delta @ np.array([[0, -1], [1, 0]]).T
            mapped_points = (delta + target_waist).tolist()
            entry.update(neck_anchor=mapped_points[0], shoulder_anchors=mapped_points[1:3],
                         waist_edges=mapped_points[3:])
        elif symbol == 'torso_pelvis' and number != 10:
            index = min(number // 3, 2) if number != 9 else 1
            view = VIEWS[index]
            source_waist = np.mean(view['waist'], axis=0)
            target_waist = np.mean(entry['waist_edges'], axis=0)
            roomy(entry, 160, 146, target_waist + (0, 37))
            image = source_projection(parts[index]['skirt'], source_waist, target_waist,
                                      .465, entry, angle=90 if number == 9 else 0)
            delta = (np.asarray(view['waist']) - source_waist) * .465
            if number == 9:
                delta = delta @ np.array([[0, -1], [1, 0]]).T
            entry['waist_edges'] = (delta + target_waist).tolist()
            front = dict(entry, image=f'torso_pelvis/torso_pelvis-{number+32}.png')
            tail = dict(entry, image=f'kanami_skirt_tail/kanami_skirt_tail-{number}.png')
            for name, target in [('skirt_front', front), ('tail', tail)]:
                part = source_projection(parts[index][name], source_waist, target_waist, .465,
                                         entry, angle=90 if number == 9 else 0)
                write_sprite(out, target, part, name)
            records[f'torso_pelvis/{number+32}'] = front
            records[f'kanami_skirt_tail/{number}'] = tail
        elif symbol in ('arm_upper', 'arm_lower', 'leg') and semantic != 'bone':
            if symbol == 'leg':
                names = (('strapped', 'unstrapped') if number == 0 else
                         ('rear_strapped', 'rear_plain') if number == 3 else
                         ('profile_leg', 'unstrapped'))
            else:
                suffix = symbol.split('_')[1]
                names = ('mesh_' + suffix, 'plain_' + suffix)
            if symbol == 'leg':
                entry['animation_length'] = 57
            designs=list(zip((0,32), names, strict=True))
            if symbol=='leg' and number!=3:
                designs.extend(((64,'rear_strapped'),(96,'rear_plain')))
            if symbol=='leg' and number!=0:
                designs.extend(((128,'strapped'),(160,'unstrapped')))
            for offset, name in designs:
                limb = lim[name]
                pose = dict(entry)
                if offset:
                    pose['image'] = f'{symbol}/{symbol}-{number + offset}.png'
                size, centre = pose['canvas'], pose['centre']
                rendered = stocking(sheet,name,pose) if symbol=='leg' else fit_limb(limb, symbol, number, pose, size, centre)
                if symbol == 'arm_lower' and name == 'mesh_lower':
                    width = 14.5
                    rendered = along_bone(limb, np.array([limb.width*.5, limb.height*.08]),
                                          limb.height*.85, local_anchor(pose, 0), local_anchor(pose, 1),
                                          width, size, centre)
                write_sprite(out, pose, rendered, name)
                records[f'{symbol}/{number + offset}'] = pose
                if symbol == 'leg':
                    split = np.asarray(local_anchor(pose, 0)) * .52 + np.asarray(local_anchor(pose, 1)) * .48
                    axis = np.asarray(local_anchor(pose, 1)) - np.asarray(local_anchor(pose, 0))
                    axis /= np.linalg.norm(axis)
                    y, x = np.indices(rendered.size[::-1])
                    left, top = np.asarray(centre) - np.asarray(size) / 2
                    distance = (x + left - split[0]) * axis[0] + (y + top - split[1]) * axis[1]
                    feather = np.clip((distance + 2) * 63.75, 0, 255).astype('uint8')
                    shin = rendered.copy()
                    shin.putalpha(ImageChops.multiply(rendered.getchannel('A'), Image.fromarray(feather)))
                    key_number = number + offset
                    patch = dict(pose, image=f'kanami_shin/kanami_shin-{key_number}.png')
                    write_sprite(out, patch, shin, name + ' lower stocking')
                    records[f'kanami_shin/{key_number}'] = patch
            continue
        elif symbol == 'foot' and number != 7:
            boot = 'front' if number == 0 else 'back' if number == 3 else 'side'
            index, path, point = BOOTS[boot]
            roomy(entry, 118, 90)
            image = source_projection(shape(sheet, path), point, local_anchor(entry, 0),
                                      .51, entry, angle={4: -12, 5: -21, 6: 21}.get(number, 0),
                                      mirror=number in (4, 6))
            origin = np.asarray(entry['centre']) - np.asarray(entry['canvas']) / 2
            entry['support_points'] = outline_points(image, *origin)
        elif symbol == 'hand' and semantic == 'fist':
            fist = lim['fist']
            scale = 21 / fist.height
            image = placed(fist, (fist.width*.5, fist.height*.12), local_anchor(entry, 0), scale,
                           {5: -42, 6: 40}.get(number, 0), entry['canvas'], entry['centre'])
            entry['visible_bbox'] = image.getbbox()
        elif symbol.lower() == 'swap_icon':
            image = Image.open(baseline / entry['image']).convert('RGBA')
            avatar = trim_region(parts[0]['portrait_head'])
            avatar.thumbnail(image.size, Image.Resampling.LANCZOS)
            image = Image.new('RGBA', image.size)
            image.alpha_composite(avatar, ((image.width-avatar.width)//2, (image.height-avatar.height)//2))
        path = out / entry['image']
        if image is None:
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(baseline / entry['image'], path)
        else:
            write_sprite(out, entry, image, semantic)

    manifest.update(artwork='Kanami turnaround 2026-12-03',
                    reference_sha256=hashlib.sha256((out/'turnaround-reference.png').read_bytes()).hexdigest(),
                    approved_back_sha256=hashlib.sha256(APPROVED_BACK.read_bytes()).hexdigest(),
                    rear_hair_foreground=True, consistent_leg_tracks=True,
                    game_version=(GAME / 'version.txt').read_text().strip(), frames=records,
                    asymmetric_limbs=True, hair_to_head=hair_to_head, skirt_layers=True,
                    stride_layers=True, planted_idle=True, original_forms=True,
                    blink_faces=[int(key.split('/')[1]) for key, entry in records.items()
                                 if key.startswith('face/') and entry['semantic'].endswith('blink')])
    (out / 'registration.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('hair_reference', type=Path)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    paint(args.reference, args.hair_reference, args.baseline, args.output)
