"""Original split-layer artwork for the superstring vault."""
from build_kanami_assets import (Image, ImageDraw, ET, MOD, ART, math, atlas,
                                  compile_build, add_frame, simple_animation, anim_xml)
from PIL import ImageFilter
name = 'klbq_vault'
build = ET.Element('Build', name=name)
images, animations, icons = {}, [], Image.new('RGBA',(128,64))
preview = Image.new('RGBA',(512,256),'#272842')
for gold in [False,True]:
    anim = 'resonance' if gold else 'idle'
    edge = '#ffd477' if gold else '#79e8ff'
    light = '#fff5bc' if gold else '#e2fdff'
    ink = '#101334'
    def blank():
        global im,d
        im=Image.new('RGBA',(1024,1024))
        d=ImageDraw.Draw(im)
    def p(points,fill,stroke=ink,width=2):
        a=[(x*4,y*4) for x,y in points]
        d.polygon(a,fill)
        if stroke:d.line(a+[a[0]],stroke,width*4,joint='curve')
    def line(points,color,width=1):
        d.line([(4*x,4*y) for x,y in points],color,width*4,joint='curve')
    def ring(y,w,h,color,width=1):
        d.ellipse(((128-w)*4,(y-h)*4,(128+w)*4,(y+h)*4),outline=color,width=width*4)
    def finish(symbol):
        layer=im.resize((256,256),Image.Resampling.LANCZOS)
        fn,img=add_frame(build,anim+symbol,0,layer,(0,-112,256,256))
        images[fn]=img
        return layer
    blank()
    d.ellipse((126,729,898,971),'#09072887')
    for y,w,h,c in [(199,94,37,'#29254d'),(189,99,35,'#6560b5'),(179,94,34,'#262454')]:
        p([(128-w,y),(83,y-h),(173,y-h),(128+w,y),(173,y+h),(83,y+h)],c,ink,3)
    for s in [-1,1]:
        def side(coords,c,stroke=ink,width=2):
            p([(128+s*x,y) for x,y in coords],c,stroke,width)
        side([(0,219),(49,215),(97,180),(91,207),(48,233),(0,239)],'#1e1d46')
        side([(2,220),(46,215),(89,186),(80,204),(43,224),(2,230)],'#464384')
        side([(15,222),(43,219),(72,201),(46,222)],edge,None)
        side([(80,189),(72,134),(104,95),(99,170)],'#454576',ink,3)
        side([(82,178),(78,138),(99,107)],'#9faafc',edge,1)
        side([(89,190),(111,146),(109,181),(74,212)],'#61599e')
        side([(94,190),(108,157),(103,181)],light,None)
        side([(34,206),(57,148),(69,194),(46,219)],'#373065')
        side([(41,211),(56,159),(58,198)],edge,None)
        side([(33,223),(44,207),(49,216)],'#baa8ff')
    for i in range(4):
        ring(179,53-8*i,18-3*i,edge,2 if i==0 else 1)
    p([(109,216),(128,196),(147,216),(128,237)],'#383978',ink,3)
    p([(117,216),(128,204),(139,216),(128,229)],edge,light,1)
    p([(124,216),(128,211),(132,216),(128,221)],ink,None)
    base=finish('base')
    blank()
    d.ellipse((306,162,718,618),'#6768ffc8')
    im=im.filter(ImageFilter.GaussianBlur(65))
    d=ImageDraw.Draw(im)
    for s in [-1,1]:
        side([(0,28),(56,81),(0,163)],'#6075cc52',edge,2)
        side([(0,43),(44,83),(0,146)],'#337bce90' if s==1 else '#9b79fbcd',light,1)
        side([(0,43),(43,84),(0,72)],'#acfcffa1',None)
        side([(0,146),(43,84),(0,109)],'#302871cd',None)
        side([(5,20),(32,38),(48,65)],edge,ink,2)
        side([(49,108),(22,151),(45,132)],edge,ink,2)
        for x,y,r in [(65,69,5),(75,48,3),(69,117,3),(30,158,2)]:
            side([(x,y-r*2),(x+r,y),(x,y+r*2),(x-r,y)],light,None)
    # Split radial vanes around a luminous red lens. Leave the core visible.
    for i in range(8):
        angle = (i+.5)*math.pi/4
        def radial(r,a):
            return (128+r*math.cos(angle+a),89+r*math.sin(angle+a))
        tip=radial(63 if i%4 in (0,3) else 55,0)
        mid=radial(36,0)
        for sign in [-1,1]:
            face=('#eff3ff' if i>3 else '#34324f') if gold else ('#ff5869' if i>3 else '#bd244e')
            p([radial(31,sign*.37),tip,mid],face if sign==1 else ('#888597' if gold else '#882544'),ink,1)
    ring(89,33,33,light,2)
    ring(89,29,29,'#ff4459',3)
    p([(128,54),(154,89),(128,132),(102,89)],'#15184e',edge,3)
    p([(128,61),(133,84),(148,89),(133,94),(128,124),(123,94),(108,89),(123,84)],light,None)
    ring(89,16,16,'#ff5263',2)
    for j in [-1,1]:
        line([(128+77*math.cos(t/25),93+18*math.sin(t/25)+j*26*math.cos(t/25)) for t in range(-11,90)],edge,2)
    if gold:
        ring(34,42,12,edge,3)
        ring(34,32,8,light)
        p([(128,8),(136,25),(128,42),(120,25)],light,edge)
    gem=finish('gem')
    flat=Image.alpha_composite(base,gem)
    preview.alpha_composite(flat,(256*gold,0))
    icons.paste(flat.resize((64,64),Image.Resampling.LANCZOS),(64*gold,0))
    seq=simple_animation(name,anim+'gem',anim,60,(260,280),
                         lambda i,n:dict(ty=5*math.sin(i*2*math.pi/n)))
    for f in seq['frames']:
        f['box']=(0,-112,260,280)
        f['elements'].append(dict(f['elements'][0],symbol=anim+'base',layer='base',ty=0,tz=1))
    animations.append(seq)
preview.save(ART/'vault-preview.png')
compile_build(name,build,images,anim_xml(animations))
atlas(icons,MOD/'images'/name,{name+'.tex':(0,0,64,64),name+'_gold.tex':(64,0,64,64)})
