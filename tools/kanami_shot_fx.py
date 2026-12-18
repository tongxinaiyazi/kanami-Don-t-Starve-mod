"""Vector choreography for the three Finale rounds. All timings are at 30 fps."""
import math
from PIL import Image, ImageDraw, ImageFilter

TAU = math.tau
# Keep one texture page per bank. The original bank is now Fate only.
BANKS = {'heart':'klbq_finale_heart_fx', 'fate':'klbq_finale_shot_fx',
         'doom':'klbq_finale_doom_fx', 'finish':'klbq_finale_finish_fx'}
STYLES = ('heart', 'fate', 'doom')
PARTS = {'flash': (8, (240, 240)), 'trail': (11, (920, 144)), 'burst': (18, (416, 416))}
FINISH = {'finish': (72, (640, 576))}
PINK, ROSE, WHITE = '#ff76b9', '#ff377a', '#fffafb'
GOLD, MINT = '#ffca46', '#42fff4'
PRISM = ['#ff4e90', '#ffac54', '#fff67c', '#65ffdc', '#48baff', '#b373ff', '#ff64e0']


def draw(style, part, frame):
    count, (w,h) = (FINISH if part=='finish' else PARTS)[part]
    t = frame/(count-1)
    S = 2
    image = Image.new('RGBA', (w*S,h*S))
    pen = ImageDraw.Draw(image)
    def pts(points):
        return [((w/2+x)*S,(h/2+y)*S) for x,y in points]
    def line(points,color,width):
        pen.line(pts(points),fill=color,width=max(1,round(width*S)),joint='curve')
    def poly(points,color):
        pen.polygon(pts(points),fill=color)
    def polar(a,r):
        return math.cos(a)*r,math.sin(a)*r
    def ring(r, color, width, a=0, span=TAU):
        line([polar(a+span*i/120,r) for i in range(121)],color,width)
    def star(x,y,r,c,angle=0):
        def rays(k):
            for i in range(8):
                dx,dy=polar(angle+i*TAU/8,r*k*(.18 if i%2 else 1))
                yield x+dx,y+dy
        poly(rays(1),c)
        poly(rays(.55),WHITE)
    def heart(x,y,r,c,angle=0):
        points=[]
        for i in range(65):
            a=i*TAU/64
            dx=r*math.sin(a)**3
            dy=-r*(13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a)+2)/16
            points.append((x+dx*math.cos(angle)-dy*math.sin(angle),y+dx*math.sin(angle)+dy*math.cos(angle)))
        line(points,c,max(4,r*.25))
        line(points,WHITE,max(1.5,r*.085))
    if part=='finish':
        # First gather the motes, then open the wings above the impact point.
        def clamp(v):
            return min(1,max(0,v))
        p=clamp((t-.21)/.31)
        opening=1-(1-p)**3
        drift=clamp((t-.53)/.47)
        scale=1.22*opening*(1-.24*drift)
        cy=-20-40*drift
        for i in range(12):
            a=TAU*i/12+t*.85
            r=32+155*max(0,1-t/.32)+opening*(114+47*drift)
            x,y=polar(a,r)
            star(x,y+cy,(7+7*(i%2))*(1-.6*drift),PRISM[i%7],a)
        if p>0:
            # A segmented halo with jewel-tipped spokes.
            for i,c in enumerate(PRISM):
                a=TAU*i/7+t*1.6
                line([(x,y+cy) for x,y in [polar(a+j*.015,112*scale) for j in range(50)]],c,5)
                x,y=polar(a,121*scale)
                star(x,y+cy,11,c,a)
            for i in range(7):
                x=(i-3)*48
                travel=(t*1.7+i*.29)%1
                y=-234+travel*450
                strength=min(1,travel*9,(1-travel)*9)
                line([(x+15*strength,y-50*strength),(x,y)],PRISM[i],3*strength)
                star(x,y,13*strength,PRISM[i])
            for side in (-1,1):
                def wing(x,y):
                    return side*x*scale,cy+y*scale
                for j in reversed(range(7)):
                    color=PRISM[j]
                    length=235-17*j
                    tip=-119+30*j+24*math.sin(9*t)
                    feather=[wing(28,5+j*4),wing(length*.66,tip*.42+5),
                             wing(length,tip),wing(length*.83,tip*.52+20),
                             wing(length*.51,tip*.34+34),wing(31,38)]
                    poly(feather,'#532653')
                    line(feather+[feather[0]],color,5)
                    poly([wing(42,23),wing(length*.74,tip*.39+12),wing(length*.96,tip*.93)],color)
                    line([wing(38,17),wing(length*.65,tip*.37+15),wing(length*.93,tip*.88)],WHITE,2)
            heart(0,cy,59*scale,'#652066')
            heart(0,cy,51*scale,'#ff74de')
            star(0,cy,41*scale,WHITE)
            star(0,cy-82*scale,31*scale,GOLD)
            line([(0,cy-140*scale),(0,cy+177*scale)],WHITE,3)
    elif part=='trail':
        # A fast leading point, then the tail catches up with the struck target.
        end=min(1,.16+t*3.8)
        begin=max(0,(t-.34)*1.38)
        tip=-450+900*end
        tail=-450+900*begin
        if style=='heart':
            for width,color in [(34,'#68144d'),(28,ROSE),(18,PINK),(8,WHITE)]:
                line([(tail,0),(tip,0)],color,width)
            for sign in (-1,1):
                line([(x,sign*(15+8*math.sin((x+450)/900*math.pi)**2)) for x in range(int(tail),int(tip)+1,4)],PINK,3)
            for i in range(4):
                x=tip-72-i*205+45*t
                if x>tail+18:
                    heart(x,-35 if i%2 else 35,26-i*1.5,'#b51262',.32)
                    heart(x,-35 if i%2 else 35,21-i*1.5,PINK,.32)
            star(tip-30,0,30,WHITE)
        elif style=='fate':
            for j,c in enumerate((MINT,GOLD)):
                path=[(x,(-1)**j*34*math.sin((x-tip)*TAU/310+3*t)*min(1,(tip-x)/65))
                      for x in range(int(tail),int(tip)+1,3)]
                line(path,c,12)
                line(path,WHITE,3)
            line([(tail,0),(tip,0)],GOLD,4)
            for x in range(int(tip)-95,int(tail)+12,-155):
                star(x,0,18,GOLD,math.pi/4)
            star(tip-25,0,34,MINT)
        else:
            poly([(tail,-28),(tip-75,-21),(tip+6,0),(tip-75,21),(tail,28)],'#371249')
            for j,c in enumerate(PRISM):
                line([(tail,(j-3)*6.5),(tip-75,(j-3)*5),(tip,0)],c,7)
            line([(tail,0),(tip,0)],WHITE,4)
            for j in range(12):
                x=tip-47-j*76
                if x<tail+24: break
                sign=(-1)**j
                poly([(x,sign*19),(x-42,sign*(30+11*math.sin(j+t*6)**2)),(x-14,sign*24)],PRISM[j%7])
            star(tip-26,0,32,'#ea69ff',.65)
    elif part=='flash':
        c=(PINK,GOLD,'#bf71ff')[STYLES.index(style)]
        r=38+60*math.sin(min(1,t*2.5)*math.pi/2)
        star(0,0,r,c,TAU*t/8)
        if style=='heart':
            heart(0,0,r*.64,ROSE)
        elif style=='fate':
            ring(r*.75,MINT,6)
            for i in range(4): star(*polar(i*TAU/4+t,r*.72),15,GOLD)
        else:
            for i in range(7):
                a=i*TAU/7+t
                poly([polar(a-.16,27),polar(a,r),polar(a+.16,27)],PRISM[i])
            star(0,0,r*.67,WHITE,.48)
    else:
        # Leave two frames for the tracer to reach the target.
        u=max(0,(frame-2)/(count-3))
        p=1-(1-u)**3
        r=20+p*110
        if style=='heart':
            heart(0,-6,r*.63,ROSE)
            for i in range(6):
                a=i*TAU/6+.3*u
                heart(*polar(a,r),23-13*u,PINK,.42*math.sin(a))
                star(*polar(a+.48,r*.88),19-11*u,WHITE)
        elif style=='fate':
            ring(r*.86,GOLD,6)
            ring(r*.78,WHITE,2)
            for i in range(12):
                a=i*TAU/12+u*.87
                line([polar(a,r*.87),polar(a,r*(1.12 if i%3==0 else .97))],GOLD,6)
                if i%3==0:
                    star(*polar(a,r*.86),25,MINT,a)
                    ring(r*.62,MINT,7,-a,1.24)
            star(0,0,65*(1-u)+12,GOLD,-u)
        else:
            for i in range(21):
                a=i*TAU/21+u*.35
                reach=r*(.88+.49*math.sin(i*7.4)**2)
                poly([polar(a-.09,r*.47),polar(a,reach),polar(a+.08,r*.62)],PRISM[i%7])
                line([polar(a,r*.63),polar(a,reach*.9)],WHITE,3)
            ring(r*.46,'#3d144e',16)
            ring(r*.5,'#ff77f6',6)
            star(0,0,r*.67,WHITE,.78)
        if frame<2:
            star(0,0,9,WHITE)
        if frame<6: star(0,0,96*(1-u*3),WHITE,.15)
    image=image.resize((w,h),Image.Resampling.LANCZOS)
    glow=image.filter(ImageFilter.GaussianBlur(5))
    glow.putalpha(image.getchannel('A').filter(ImageFilter.GaussianBlur(6)).point(lambda a:min(200,a*2)))
    result=Image.alpha_composite(glow,image)
    fade=min(1,(1-t)*1.65)
    if part=='finish':
        fade=min(1,(1-t)*2.65)*min(1,t*5)
    if part=='burst': fade*=min(1,(frame+.1)/3)
    result.putalpha(result.getchannel('A').point(lambda a:round(a*max(.025,fade))))
    return result


def build_fx(api):
    for group,bank in BANKS.items():
        build=api.ET.Element('Build',name=bank)
        images={}
        anims=[]
        style='doom' if group=='finish' else group
        for part,(count,size) in (FINISH if group=='finish' else PARTS).items():
            symbol=style+'_'+part
            anim=api.simple_animation(bank,symbol,symbol,count,size)
            # Preserve world geometry (including the 900px trail) with BC3-aligned cells.
            cell=(224,200) if part=='finish' else tuple(4*round(n/8) for n in size)
            for i in range(count):
                im=draw(style,part,i).resize(cell,Image.Resampling.LANCZOS)
                key,value=api.add_frame(build,symbol,i,im)
                images[key]=value
            for i,frame in enumerate(anim['frames']):
                frame['elements'][0].update(frame=i,a=size[0]/cell[0],d=size[1]/cell[1])
            anims.append(anim)
        api.compile_build(bank,build,images,api.anim_xml(anims))
        with api.zipfile.ZipFile(api.MOD/'anim'/(bank+'.zip')) as archive:
            if len(api.read_build(archive.read('build.bin'))['atlases']) != 1:
                raise RuntimeError(bank+' must fit one texture page')
