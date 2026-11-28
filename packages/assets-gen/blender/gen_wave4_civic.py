"""The western guild market and a small abbey with a glazed wheel of light."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, barrel, doorway, plot, shield
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from gen_guilds import circular_section, panel
from gen_wave3_houses import casement
from hero_royal import PROFILE, lamp
from landmark6_carving import hoop
from pbr_craft import finish_pbr
from royal_masonry import (clipped, crest_banner, lancet, masonry_face, opening,
                           place, remove_buried_faces, roof_panels, royal_palette, spun)


PAINT = {
    'wine':('a84f42','cloth'), 'flax':('e5ce98','cloth'), 'fern':('677e61','cloth'),
    'cord':('c09c6e','rope'), 'apple':('b64934','leaf'), 'pear':('afb352','leaf'),
    'loaf':('d4a467','earth'), 'grain':('e3ba69','earth'), 'copper':('be835a','bronze'),
    'glass_dark':('293746','armour'), 'rose_ruby':('a94335','rose_ruby'),
    'rose_lapis':('50808b','rose_lapis'),
    'roof_blue':('465a69','shingle'), 'blue_lip':('68808a','shingle'),
}


def plaza(g, x,y,w,d,cols,rows):
    for row in range(rows):
        cuts=[0]+[(i+.44*(row%2))/cols for i in range(cols+1)
                  if 0<(i+.44*(row%2))/cols<1]+[1]
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            l,h=x+(a-.5)*w+.009,x+(b-.5)*w-.009
            low=y+(row/rows-.5)*d+.009
            high=y+((row+1)/rows-.5)*d-.009
            corners=[(l+.018,low),(h-.021,low),(h,low+.026),(h-.008,high),
                     (l+.015,high-.002),(l,high-.021)]
            tint=('stone','ashlar','lightstone','ashlar','mossstone')[(row*3+i*2)%5]
            panel(g,[(u,v,.088+.002*sin(i+row)) for u,v in corners],(0,0,1),tint)


def crate(g,x,y,z,w,d,h,tint='oak'):
    g.box(x,y,z,w-.025,d-.021,h*.38,'wood')
    for k in range(2):
        zz=z+h*(.12+.44*k)
        for s in (-1,1):
            g.box(x,y+s*d*.49,zz,w,.017,h*.36,tint)
            g.box(x+s*w*.49,y,zz,.017,d,h*.36,tint)
    for a in (-1,1):
        for b in (-1,1):
            g.box(x+a*(w/2-.019),y+b*(d/2-.017),z,.026,.026,h+.009,'sap')


def apple(g,x,y,z,r,p):
    tint='apple' if p%2==0 else 'pear'
    spun(g,x,y,[(z,r*.60),(z+.65*r,.98*r),(z+1.44*r,.82*r),
                (z+1.58*r,.42*r)],7,[tint,tint,tint],p*.29)
    g.stick((x,y,z+1.52*r),(x+.009,y+.004,z+1.83*r),.007,'wood',n=3)


def bag(g,x,y,z,r,h,tint='flax'):
    spun(g,x,y,[(z,r*.68),(z+h*.20,r*.92),(z+h*.54,r),
                (z+h*.83,r*.65),(z+h*.87,r*.30),(z+h*.95,r*.30),(z+h,r*.43)],
         8,[tint,tint,tint,tint,'cord',tint],x+y)


def balance(g,x,y):
    g.box(x,y,.089,.38,.25,.29,'wood')
    clipped(g,x,y,.375,.45,.31,.045,'oak',.018)
    spun(g,x,y,[(.419,.074),(.452,.071),(.47,.033),(.53,.028),(.754,.023),
                (.79,.046),(.834,.016)],8,['bronze','copper','brass','bronze','brass','bronze'])
    g.stick((x-.232,y,.765),(x+.225,y,.793),.025,'brass',n=6)
    for s in (-1,1):
        px=x+s*.21
        z=.779+s*.014
        for i in range(3):
            a=i*tau/3+.13
            g.stick((px,y,z),(px+.09*cos(a),y+.09*sin(a),z-.147),.009,'copper',n=3)
        spun(g,px,y,[(z-.194,.019),(z-.18,.065),(z-.151,.095),
                     (z-.146,.094),(z-.154,.079)],9,['copper','copper','brass','copper'])


def coursed_roof(g,x,y,z,width,length,rise,rows,columns,tones,ridge,yaw=0,pantile=False):
    """Interlocking overlapping clay or slate. Every tile has an exposed toe and sides."""
    roof=Joinery()
    for side in (-1,1):
        def point(u,v,h):
            return (side*width*.5*u,(v-.5)*length,z+rise*(1-u)+h)
        for row in range(rows):
            seams=[0]+[(i+(row%2)*.5)/columns for i in range(columns)
                       if i+(row%2)*.5>0]+[1]
            for col,(a,b) in enumerate(zip(seams,seams[1:])):
                if (b-a)<.001:
                    continue
                a+=.0006
                b-=.0006
                hi=(row+1)/rows
                lo=row/rows
                mat=tones[(row*11+col*17+(col%4)*row)%len(tones)]
                verts=[]
                for t in (0,.25,.60,1):
                    v=a+(b-a)*t
                    crown=(.017 if pantile else .004)*sin(t*pi)
                    toe=.006*sin(t*pi)
                    verts.extend([point(lo,v,.004+crown),point(hi+toe,v,.018+crown),
                                  point(hi+toe,v,.004+crown)])
                faces=[(i,i+3,i+4,i+1) for i in (0,3,6)]
                faces += [(i+1,i+4,i+5,i+2) for i in (0,3,6)]
                faces += [(0,1,2),(9,11,10)]
                roof.solid(verts,faces,mat)
        for yend in (0,1):
            roof.stick(point(0,yend,.006),point(1,yend,.008),.031,ridge,n=6)
    for j in range(max(1,columns//2)):
        start=length*(j/(columns//2)-.5)
        end=length*((j+1)/(columns//2)-.5)
        roof.stick((0,start,z+rise+.024),(0,end+.003,z+rise+.024),.058,ridge,.052,n=10)
    place(g,roof,x,y,0,yaw)


def basket(g,x,y,z,r,h):
    # Alternating overs and unders around the vertical willow withies.
    spun(g,x,y,[(z,.68*r),(z+h*.31,.90*r),(z+h*.78,r),(z+h,.96*r)],
         16,['wood','oak','wood'])
    for i in range(16):
        a=tau*i/16
        g.stick((x+.70*r*cos(a),y+.70*r*sin(a),z),
                (x+r*cos(a),y+r*sin(a),z+h),.010,'sap',n=4)
    for row in range(6):
        t=(row+1)/7
        radius=r*(.73+.29*sin(t*pi*.62))
        loops=[]
        for k in range(32):
            a=tau*k/32
            rr=radius+.006*cos(a*8+pi*row)
            loops.append([(x+(rr+.005*cos(v))*cos(a),y+(rr+.005*cos(v))*sin(a),
                           z+h*t+.005*sin(v)) for v in (0,tau/3,2*tau/3)])
        verts=[p for section in loops for p in section]
        faces=[(3*i+j,3*i+(j+1)%3,3*((i+1)%32)+(j+1)%3,3*((i+1)%32)+j)
               for i in range(32) for j in range(3)]
        g.solid(verts,faces,'cord')
    hoop(g,(x,y,z+h),(1,0,0),(0,1,0),r,.012,'sap',20)


def market_awning(g,x,width,color):
    back,front=-.14,-.949
    for i in range(5):
        tone=color if i%2==0 else 'flax'
        def point(u,t,drop=0):
            return (x+width*(u-.5),back+(front-back)*t,
                    1.012-.223*t-.082*sin(pi*t)-.021*sin(pi*u*5)**2-drop)
        for j in range(4):
            a=(i+j/4)/5
            b=(i+(j+1)/4)/5
            for q in range(6):
                t=q/6
                v=(q+1)/6
                panel(g,[point(a,t),point(b,t),point(b,v),point(a,v)],(0,-.27,1),tone)
            drop=lambda u:.052+.068*sin(pi*(u*5-i))
            panel(g,[point(a,1),point(b,1),point(b,1,drop(b)),point(a,1,drop(a))],(0,-1,0),tone)
    for num in (-1,1):
        px=x+num*width*.5
        spun(g,px,front,[(.086,.033),(.125,.039),(.149,.026),(.72,.022),
                        (.77,.040),(.81,.026),(.838,.039),(.887,.009)],8,
             ['oak','sap','wood','brass','oak','brass','brass'])
        g.stick((px,front+.015,.71),(px,back,.99),.034,'oak',n=6)


def market(g):
    plot(g,3)
    plaza(g,0,-.03,2.70,2.65,13,15)
    x,y=0,.49
    front,back=-.095,1.075
    clipped(g,x,y,.084,2.30,1.21,.108,'mossstone',.034)
    g.box(x,y,.168,2.20,1.17,.78,'mortar')
    for xx,yy,w,angle in ((0,front,2.2,0),(0,back,2.2,pi),(-1.10,y,1.17,-pi/2),(1.10,y,1.17,pi/2)):
        stones=Joinery()
        masonry_face(stones,w,.79,9)
        place(g,stones,xx,yy,.16,angle)
    g.box(0,y,.929,2.33,1.25,.707,'plaster')
    for sign in (-1,1):
        local=Joinery()
        fy=-.632
        for zz,h in ((.907,.08),(1.013,.053),(1.565,.082)):
            local.box(0,fy,zz,2.37,.087,h,'wood')
        for j in range(9):
            xx=-1.142+j*.2855
            local.box(xx,fy,.952,.052,.084,.683,'oak')
            local.stick((xx,fy+.062,.77),(xx,fy-.052,.953),.075,'wood',.096,n=5)
        for xx in (-.84,0,.84):
            casement(local,xx,fy-.027,1.112,.37,.35,True)
        place(g,local,0,y,0,0 if sign==-1 else pi)
        end=Joinery()
        end.front([(-.626,1.609),(.626,1.609),(0,2.303)],-.005,.03,'plaster')
        end.box(0,0,1.568,1.31,.065,.079,'wood')
        end.box(0,0,.931,1.31,.065,.072,'wood')
        for j in range(-2,3):
            xx=j*.239
            end.box(xx,-.025,.993,.051,.072,1.26-abs(xx)*1.05,'oak')
        for k in (-1,1):
            end.stick((k*.599,-.033,1.62),(0,-.033,2.302),.061,'wood')
            end.stick((k*.493,-.033,1.654),(k*.242,-.033,1.936),.047,'oak')
        wall=Joinery()
        casement(wall,0,0,.369,.265,.345)
        place(g,wall,sign*1.126,y,0,sign*pi/2)
        place(g,end,sign*1.16,y,0,sign*pi/2)
    coursed_roof(g,0,y,1.615,1.43,2.52,.717,10,31,
                 ('tile','red','tile','ember','tile'),'tile',pi/2,True)
    # Projecting counting-house dormer framed on three sides, with real slate cheeks.
    dx=-.045
    g.box(dx,.060,1.730,.42,.44,.259,'plaster')
    g.front([(dx-.218,1.97),(dx+.218,1.97),(dx,2.20)],-.16,.47,'plaster')
    casement(g,dx,-.164,1.772,.263,.216)
    for a in (-1,1):
        g.stick((dx,-.185,2.219),(dx+a*.253,-.185,1.964),.039,'wood')
    coursed_roof(g,dx,.082,1.963,.523,.566,.263,4,7,('shale','slateblue','lead'),'lead')
    for xx in (-.95,.94):
        clipped(g,xx,.60,2.181,.14,.16,.272,'mortar',.014)
        for j in range(4):
            clipped(g,xx,.60,2.198+j*.059,.156,.176,.050,'ashlar',.009)
        clipped(g,xx,.60,2.435,.199,.212,.061,'creamstone',.011)
        g.box(xx,.60,2.494,.108,.115,.005,'dusk')
    doorway(g,0,front-.022,.111,.338,.601)
    for xx,clr in ((-.772,'wine'),(0,'team'),(.772,'fern')):
        market_awning(g,xx,.748,clr)
    for j,xx in enumerate((-.969,-.578,.845)):
        crate(g,xx,-.704,.096,.338,.355,.243)
        for k in range(9):
            apple(g,xx+(k%3-1)*.090,-.708+(k//3-1)*.099,.305,.047,2*k+j)
    for xx,yy,rr in ((-1.10,-.985,.131),(-1.218,-.68,.107),(.995,-.42,.137)):
        barrel(g,xx,yy,.09,rr,.33)
    basket(g,-.534,-1.071,.09,.114,.192)
    basket(g,.618,-.986,.09,.124,.224)
    for k in range(5):
        xx=.61+.065*cos(k*tau/5); yy=-.985+.065*sin(k*tau/5)
        apple(g,xx,yy,.296,.038,k)
    balance(g,.04,-.896)
    for j,(xx,yy) in enumerate(((.555,-.533),(.763,-.441),(1.095,-.817))):
        bag(g,xx,yy,.09,.098,.251,'flax')
    # Projecting hoist, open pulley and suspended slatted goods crate.
    xx,yy=1.16,-.17
    g.stick((xx,yy,1.27),(xx,yy,1.962),.066,'wood',n=6)
    g.stick((xx-.03,yy,1.922),(xx+.169,yy-.215,1.922),.064,'oak',n=6)
    g.stick((xx,yy,1.665),(xx+.15,yy-.19,1.909),.042,'wood',n=5)
    hoop(g,(xx+.15,yy-.202,1.883),(1,0,0),(0,0,1),.043,.011,'iron',16)
    g.stick((xx+.16,yy-.206,1.88),(xx+.16,yy-.206,1.599),.009,'cord',n=5)
    for k in (-1,1):
        g.stick((xx+.16,yy-.206,1.599),(xx+.16+k*.074,yy-.206,1.517),.009,'cord',n=4)
    crate(g,xx+.16,yy-.206,1.437,.166,.147,.089)
    crest_banner(g,1.087,front-.120,1.406,.201,.257)
    lamp(g,-1.07,-.19,.714)

def rose(g,x,y,z,r):
    # Two tessellated glass rings surround a glowing central star. Narrow lead
    # gaps separate each polygon, and raised stone ribs catch low-angle light.
    g.stick((x,y+.028,z),(x,y+.067,z),r*2.1,'glass_dark',n=24)
    circular_section(g,(x,y,z),r*1.11,r*.92,.079,24,'creamstone')
    circular_section(g,(x,y-.025,z),r*.964,r*.911,.033,24,'bronze')
    def polar(t,a,depth):
        return (x+r*t*cos(a),y+depth,z+r*t*sin(a))
    for i in range(10):
        a=i*tau/10+pi/2
        inner=[polar(t,a+v,-.009) for t,v in ((.17,0),(.36,-.156),(.53,-.137),
                                               (.622,0),(.53,.137),(.36,.156))]
        panel(g,inner,(0,-1,0),'glass' if i%2==0 else 'rose_ruby')
        outer=[polar(t,a+v,-.01) for t,v in ((.629,0),(.702,-.135),(.842,-.132),
                                               (.902,0),(.842,.132),(.702,.135))]
        panel(g,outer,(0,-1,0),'rose_ruby' if i%2==0 else 'glass')
        between=[polar(.47,a+.308,-.008),polar(.731,a+.163,-.008),
                 polar(.888,a+.293,-.008),polar(.734,a+.441,-.008)]
        panel(g,between,(0,-1,0),'rose_lapis')
        g.stick(polar(.182,a+.312,-.021),polar(.498,a+.312,-.023),.020,'ashlar',.013,n=4)
        g.stick(polar(.498,a+.312,-.023),polar(.898,a+.148,-.019),.012,'bronze',.009,n=4)
    g.stick((x,y-.030,z),(x,y+.019,z),r*.34,'glass',n=10)


def flyer(g,x,y,side):
    # The web meets the high nave through a sloping arch; the open underside
    # makes the thrust line and the detached outer pier legible from the yard.
    def pt(a,h): return (x+side*a,h)
    for k in range(5):
        a,b=k/5,(k+1)/5
        def lower(t): return .58+.50*t**.64
        polygon=[pt(.46-.43*a,lower(a)),pt(.46-.43*b,lower(b)),
                 pt(.46-.43*b,1.264-.428*(1-b)),pt(.46-.43*a,1.264-.428*(1-a))]
        g.front(polygon,y-.065,.13,'creamstone' if k%2==0 else 'ashlar')
    u=x+side*.456
    clipped(g,u,y,.086,.157,.207,.51,'ashlar',.016)
    clipped(g,u,y,.551,.181,.225,.091,'creamstone',.018)
    clipped(g,u,y,.616,.129,.167,.312,'ashlar',.012)
    g.pillar(u,y,.92,.105,.015,.215,'creamstone',4,pi/4)


def pinnacle(g,x,y,z,scale):
    # A crocketed stone spire borne on the buttress. The buds alternate by course.
    def tower(profile,colors,sides=8):
        spun(g,x,y,[(z+h*scale,r*scale) for h,r in profile],sides,colors,pi/sides)
    tower([(0,.097),(.038,.108),(.062,.076),(.125,.074),(.153,.100),
           (.182,.076),(.211,.086),(.438,.022),(.472,.011)],
          ['creamstone','ashlar','ashlar','creamstone','ashlar','creamstone','ashlar','creamstone'])
    for j in range(3):
        h=.246+j*.066
        r=.071-j*.017
        for k in range(4):
            a=k*pi/2+pi/4
            px=x+cos(a)*r*scale
            py=y+sin(a)*r*scale
            g.stick((px,py,z+h*scale),
                    (px+cos(a)*.032*scale,py+sin(a)*.032*scale,z+(h+.035)*scale),
                    .032*scale,'creamstone',.014*scale,n=5)
    tower([(.45,.018),(.473,.030),(.501,.016),(.520,.006)],
          ['creamstone','creamstone','ashlar'])


def stained_lancet(g,cx,cy,yaw):
    w=Joinery()
    # Coloured lights sit in the side-wall reveal, split by a branching stone mullion.
    for j in range(3):
        xx=(j-1)*.042
        for k in range(5):
            zz=.555+k*.061
            pts=[(xx,-.023,zz),(xx+.019,-.023,zz+.035),(xx,-.023,zz+.070),
                 (xx-.019,-.023,zz+.035)]
            panel(w,pts,(0,-1,0),('rose_ruby','rose_lapis','glass')[(k+j)%3])
    hoop(w,(0,-.025,.924),(1,0,0),(0,0,1),.030,.007,'creamstone',12)
    for sign in (-1,1):
        w.stick((sign*.081,-.029,.838),(sign*.034,-.029,.949),.013,'creamstone',n=6)
    place(g,w,cx,cy,0,yaw)


def abbey_carving(g,x,front,tx,ty):
    # Three concentric orders surround the recessed portal. The multiple columns
    # separate visually at a grazing angle, continuing into its pointed mouldings.
    for side in (-1,1):
        for j in range(3):
            xx=x+side*(.245+.028*j)
            zz=.212
            spun(g,xx,front-.113+j*.009,[(zz,.030),(zz+.034,.035),(zz+.061,.022),
                 (zz+.270,.017),(zz+.281,.029),(zz+.312,.032)],10,
                 ['creamstone','ashlar','creamstone','ashlar','creamstone'])
        hoop(g,(x+side*.130,front-.106,1.220),(1,0,0),(0,0,1),.078,.010,'creamstone',18)
        for yy in (-.57,.047,.64):
            pinnacle(g,x+side*1.032,yy,.924,.66)
        for yy in (-.281,.347):
            stained_lancet(g,x+side*.608,yy,side*pi/2)
        pinnacle(g,x+side*.472,front+.006,1.350,.67)
        for yy in (ty-.274,ty+.274):
            pinnacle(g,tx+side*.272,yy,2.072,.57)
    for i in range(10):
        a=tau*i/10+pi/2
        px=x+.197*cos(a); pz=1.243+.197*sin(a)
        hoop(g,(px,front-.108,pz),(1,0,0),(0,0,1),.045,.0055,'creamstone',14)
    for yaw in (0,pi/2,pi,3*pi/2):
        piece=Joinery()
        for sign in (-1,1):
            xx=sign*.103
            opening(piece,xx,-.322,1.665,.074,.143,.124,.019,.029,True)
        # A stringcourse of individually relieved corbels supports the bell chamber.
        for j in range(5):
            xx=(j-2)*.124
            piece.stick((xx,-.314,1.337),(xx,-.374,1.467),.066,'ashlar',.075,n=5)
        place(g,piece,tx,ty,0,yaw)


def monastery(g):
    plot(g,3)
    plaza(g,-.25,-.87,1.01,.79,5,5)
    x,y=-.262,-.035
    front=-.925
    clipped(g,x,y,.081,1.224,1.85,.126,'mossstone')
    g.box(x,y,.19,1.15,1.76,1.005,'mortar')
    g.front([(x-.575,1.18),(x+.575,1.18),(x,1.88)],front+.008,1.76,'ashlar')
    for xx,yy,length,a in ((x,front,1.15,0),(x,.848,1.15,pi),(x+.575,y,1.76,pi/2),
                           (x-.575,y,1.76,-pi/2)):
        tiles=Joinery()
        masonry_face(tiles,length,1.01,8)
        place(g,tiles,xx,yy,.19,a)
    # Nave runs north/south; the steep lapped roof rises above the cloister.
    coursed_roof(g,x,y,1.205,1.276,1.90,.757,10,26,
                 ('roof_blue','blue_lip','roof_blue','slateblue'),'lead')
    for side in (-1,1):
        wall=x+side*.576
        for by in (-.57,.047,.64):
            flyer(g,wall,by,side)
        for wy in (-.281,.347):
            w=Joinery()
            lancet(w,0,0,.458,.254,.627)
            place(g,w,wall+side*.028,wy,0,side*pi/2)
    # Recessed portal and the honour stair have distinct carved mouldings.
    for i in range(3):
        clipped(g,x,front-.271+i*.073,.08+i*.04,.77-i*.055,.148,.057,'ashlar',.018)
    doorway(g,x,front-.015,.215,.433,.600)
    opening(g,x,front-.108,.211,.235,.312,.299,.074,.087,True)
    rose(g,x,front-.084,1.243,.288)
    for s in (-1,1):
        clipped(g,x+s*.472,front+.007,.182,.111,.167,1.172,'creamstone',.014)
        g.pillar(x+s*.472,front+.006,1.333,.089,.004,.246,'creamstone',4,pi/4)
        crest_banner(g,x+s*.389,front-.075,.932,.107,.359)
    # A true open arcade returns toward a freestanding bell tower. Looking
    # beneath its arches shows through to the shaded cloister garth.
    clipped(g,1.053,-.24,.082,.313,1.52,.037,'mossstone',.041)
    plaza(g,.892,-1.071,.747,.486,4,3)
    for i in range(3):
        walk=Joinery()
        opening(walk,0,-.027,.115,.202,.288,.211,.051,.084,True)
        place(g,walk,1.056,-.72+.48*i,0,pi/2)
    g.box(1.044,-.235,.615,.187,1.445,.062,'ashlar')
    arcade_roof=Joinery()
    roof_panels(arcade_roof,0,0,.68,1.57,.343,.125,'slate')
    place(g,arcade_roof,1.045,-.23,0,pi/2)
    # A narrow physic garden occupies the strip of ground inside the cloister.
    for yy in (-.65,-.20):
        clipped(g,.797,yy,.084,.189,.369,.046,'ashlar',.019)
        g.box(.797,yy,.13,.156,.32,.016,'soil')
        for k in range(4):
            cx=.792+.023*sin(k*2.6);cy=yy+(k-1.5)*.069
            for j in range(4):
                a=k*1.47+j*tau/4
                pts=[(cx,cy,.146),(cx+.038*cos(a)-.012*sin(a),cy+.038*sin(a)+.012*cos(a),.184),
                     (cx+.071*cos(a),cy+.071*sin(a),.203+.016*cos(k+j)),
                     (cx+.035*cos(a)+.013*sin(a),cy+.035*sin(a)-.013*cos(a),.176)]
                g.solid(pts,[(0,1,2),(0,2,3)],'leaf' if j%2 else 'lichen')
    tx,ty=.895,.807
    clipped(g,tx,ty,.082,.714,.762,.178,'ashlar')
    clipped(g,tx,ty,.25,.604,.638,1.265,'mortar')
    for xx,yy,w,a in ((tx,ty-.319,.60,0),(tx+.302,ty,.638,pi/2),
                       (tx,ty+.319,.60,pi),(tx-.302,ty,.638,-pi/2)):
        mason=Joinery()
        masonry_face(mason,w,1.25,9)
        place(g,mason,xx,yy,.25,a)
    shield(g,tx,ty-.341,.764,.242,.282)
    clipped(g,tx,ty,1.441,.727,.751,.102,'creamstone')
    for s in (-1,1):
        for t in (-1,1):
            g.box(tx+s*.248,ty+t*.255,1.526,.112,.119,.532,'ashlar')
    for a in (0,pi/2,pi,3*pi/2):
        lancet_arch=Joinery()
        opening(lancet_arch,0,-.292,1.530,.191,.246,.202,.048,.062,True)
        place(g,lancet_arch,tx,ty,0,a)
    spun(g,tx,ty,[(1.582,.150),(1.618,.157),(1.658,.126),(1.791,.085),(1.822,.053)],
         12,['bronze','brass','bronze','brass'])
    g.stick((tx-.198,ty,1.877),(tx+.198,ty,1.877),.052,'oak')
    g.stick((tx,ty,1.81),(tx,ty,1.88),.029,'iron')
    clipped(g,tx,ty,2.001,.714,.735,.087,'creamstone')
    rings=[(2.067,.477),(2.183,.345),(2.244,.245),(2.476,.184),(2.965,.021)]
    spun(g,tx,ty,rings,8,['shale','slateblue','lead','slateblue'],pi/8)
    for i in range(8):
        a=i*tau/8+pi/8
        for (z0,r0),(z1,r1) in zip(rings,rings[1:]):
            g.stick((tx+r0*cos(a),ty+r0*sin(a),z0),(tx+r1*cos(a),ty+r1*sin(a),z1),
                    .018,'lead',end_width=.011)
    spun(g,tx,ty,[(2.953,.022),(2.985,.045),(3.024,.021)],8,['brass','bronze'])
    g.stick((tx,ty,3.014),(tx,ty,3.215),.028,'brass')
    g.stick((tx-.077,ty,3.143),(tx+.077,ty,3.143),.027,'brass')
    abbey_carving(g,x,front,tx,ty)


RECIPES = {'market_west_europe_feudal':market,'monastery_west_europe_castle':monastery}


def build_mesh(name,recipe):
    reset_scene()
    g=Joinery()
    recipe(g)
    remove_buried_faces(g)
    paints=royal_palette()
    profiles=PROFILE.copy()
    for key,(color,profile) in PAINT.items():
        srgb=[int(color[i:i+2],16)/255 for i in (0,2,4)]
        pigment=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in srgb]
        paints[key]=(paints['stone'][0],(*pigment,1))
        profiles[key]=profile
    profiles.update({'tile':'glazed_tile','ember':'glazed_tile','red':'glazed_tile',
                     'brass':'gilt_bronze','iron':'cast_iron','roof_blue':'shingle',
                     'blue_lip':'shingle','lead':'steel','leaf':'cloth','apple':'leather','pear':'leather'})
    obj=g.object(name,paints,ao=True)
    emissive={}
    if recipe is monastery:
        for key,color in [('rose_ruby',(.89,.106,.038)),('rose_lapis',(.105,.41,.51))]:
            emissive[key]=make_pbr_material('MAT_STAINED_'+key.upper(),(*color,1),.42,
                                            emission_color=(*color,1),emission_strength=.73)
    finish_pbr(obj,[profiles[key] for key in g.materials],emissive_materials=emissive,texture_size=1024)
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for name,recipe in selected_assets(RECIPES.items(),only):
        build_mesh(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
