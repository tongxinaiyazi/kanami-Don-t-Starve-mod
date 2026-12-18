"""Original ground score. Four identical quadrants make a 90-degree loop seamless."""
import math
from PIL import Image, ImageDraw, ImageFilter

SIZE = 896
S = 3
ICE = (147, 233, 255, 230)
PEARL = (255, 246, 255, 242)
LILAC = (187, 149, 255, 220)
PINK = (255, 144, 205, 245)
INK = (73, 42, 126, 215)


def draw_layer(layer):
    sheet = Image.new('RGBA', (SIZE*S,)*2)
    pen = ImageDraw.Draw(sheet)
    def pos(t, r):
        return ((448+r*math.cos(t))*S, (448+r*math.sin(t))*S)
    def local(t, r, x, y):
        a,b = pos(t, r-y)
        return (a-x*S*math.sin(t), b+x*S*math.cos(t))
    def line(points, color, width):
        pen.line(points, color, round(width*S), joint='curve')
    def star(t, r, h, color):
        pen.polygon([local(t,r,x*h,y*h) for x,y in
            [(0,-1),(.14,-.2),(.62,0),(.14,.2),(0,1),(-.14,.2),(-.62,0),(-.14,-.2)]],color)
    def heart(t, r, scale, color):
        shape=[]
        for i in range(81):
            a=i*math.tau/80
            x=16*math.sin(a)**3
            y=13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a)
            shape.append(local(t,r,x*scale,-y*scale))
        pen.polygon(shape,color)
        line(shape,PEARL,1.6)
    if layer=='domain':
        for r,w,c in [(400,8,INK),(400,4,LILAC),(400,1.7,PEARL),(391,1.4,ICE)]:
            pen.ellipse(((448-r)*S,(448-r)*S,(448+r)*S,(448+r)*S),outline=c,width=round(w*S))
    for q in range(4):
        start=q*math.pi/2
        def angle(f):
            return start+math.pi/2*f
        if layer=='domain':
            # A five-line staff bows inward between the winged heart clasps.
            for j in range(5):
                pts=[pos(angle(i/160),382-5*j-14*math.sin(i*math.pi/160)**2)
                     for i in range(16,145)]
                line(pts,(194,177,255,130 if j%2 else 180),1.35)
            for i in range(1,32):
                t=angle(i/32)
                if i%4==0:
                    star(t,398,10 if i%8 else 16,PEARL)
                else:
                    line([pos(t,394),pos(t,398)],ICE,2)
            for side in (-1,1):
                for i in range(3):
                    pts=[local(start,386,side*x,y) for x,y in
                         [(12,6+i*7),(48,7+i*6),(91-i*16,-5+i*14),(55-i*10,10+i*9),(25,15+i*6)]]
                    pen.polygon(pts,[PEARL,ICE,LILAC][i])
                line([local(start,386,side*x,y) for x,y in [(15,16),(38,30),(72,30)]],PINK,2)
            heart(start,385,1.48,INK)
            heart(start,385,1.1,PINK)
            star(start,386,12,PEARL)
            star(start,343,13,ICE)
        elif layer=='melody':
            for i,r in enumerate([349,324,338,316,349,330]):
                t=angle((i+.5)/6)
                c=[ICE,PINK,PEARL][i%3]
                line([local(t,r,6,0),local(t,r,6,30),local(t,r,18,24),local(t,r,20,19)],c,3)
                heart(t,r,.56,c)
                star(t+.075,r-12,9+(i%3)*3,PEARL)
            for i in range(3):
                pts=[pos(angle((i+f/120)/3),305-8*math.sin(f*math.pi/100)) for f in range(8,100)]
                line(pts,(176,218,255,115),1.5)
                star(angle((i+.83)/3),301,8,ICE)
        else:
            for i in range(12):
                t=angle(i/12)
                c=[PEARL,ICE,LILAC,PINK][i%4]
                star(t,375,38 if i%3==0 else 17,c)
                line([pos(t,260+i%3*25),pos(t,349)],(*c[:3],150),2)
                line([pos(t+j*.002,388-j*.18) for j in range(56)],c,3)
                star(t+.06,343,10,PEARL)
    sheet=sheet.resize((SIZE,SIZE),Image.Resampling.LANCZOS)
    glow=Image.new('RGBA',sheet.size,(154,105,255))
    glow.putalpha(sheet.getchannel('A').filter(ImageFilter.GaussianBlur(5)))
    return Image.alpha_composite(glow,sheet)


def score_layers():
    return {name:draw_layer(name) for name in ('domain','melody','downbeat')}


def score_animation(name):
    cast=name=='domain_cast'
    frames=[]
    count=30 if cast else 240
    for i in range(count):
        phase=i/(count-1 if cast else count)
        elements=[]
        def add(symbol,theta,scale):
            a,b=math.cos(theta)*scale,math.sin(theta)*scale
            elements.append(dict(symbol=symbol,frame=0,layer=symbol,a=a,b=b,c=-b,d=a,tx=0,ty=0,tz=0))
        if cast:
            add('downbeat',.48*phase,.07+.93*(1-(1-phase)**2))
        else:
            add('domain',0,1)
            add('melody',phase*math.pi/2,1+.014*math.sin(4*math.pi*phase))
        frames.append(dict(box=(0,0,SIZE,SIZE),events=[],elements=elements))
    return dict(name=name,root='klbq_kanami_fx',facing=255,fps=30,frames=frames)
