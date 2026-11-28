"""The new moon garrison, archers' court and Arabian cavalry stables."""
from math import cos, pi, sin, sqrt, tau
from mathutils import Vector
from building_craft import Joinery
from royal_masonry import place, spun


PAINT = {
    'sandbrick': ('c69256','plaster'), 'sunbrick': ('d1aa78','plaster'),
    'palewall': ('dfc598','plaster'), 'terracotta': ('a76642','masonry'),
    'grout': ('a88b66','stone'), 'creamrock': ('d9be93','stone'),
    'sandstone': ('b89a74','stone'), 'goldrock': ('c9ad84','masonry'),
    'courtsand': ('ccaa80','plaster'), 'ecru': ('edd6a9','cloth'),
    'zelij': ('288f90','glazed_tile'), 'lapisblue': ('294970','glazed_tile'),
    'gilt': ('e1b763','gilt_bronze'), 'datewood': ('735135','wood'),
    'honeywood': ('ac8055','wood'), 'shutter': ('514335','wood'),
    'darkhide': ('534738','leather'), 'braid': ('bf9862','rope'),
    'reeds': ('cba567','thatch'), 'haygold': ('e1bf77','thatch'),
    'strawdark': ('988052','thatch'), 'madder': ('b25842','cloth'),
    'palmgreen': ('748844','leaf'), 'palmlight': ('a09d52','leaf'),
    'palmdark': ('506337','leaf'), 'barkplate': ('94744c','bark'),
    'pond': ('5f9c9c','glazed_tile'), 'crock': ('ba8355','plaster'),
    'soot': ('4b4840','cloth'),
}
ROCK = ('sandstone', 'goldrock', 'creamrock', 'goldrock')


def foundation(g):
    g.bevel_box(0,0,0,2.84,2.78,.048,'courtsand',.02)
    for end in (-1,1):
        for j in range(18):
            g.bevel_box(-1.339+.1575*j,end*1.363,.008,.154,.063,.052,ROCK[(j*3+end)%4],.005)
        for j in range(17):
            g.bevel_box(end*1.391,-1.255+.157*j,.008,.058,.155,.052,ROCK[(j+end)%4],.005)


def masonry(g,length,y,z,rows,step=.155,depth=.056):
    # Alternating header and stretcher courses, with independent bevels and pigmented faces.
    for row in range(rows):
        offset=step*.5 if row%2 else 0
        x=-length/2-offset; j=0
        while x<length/2-.01:
            l,r=max(-length/2,x),min(x+step,length/2)
            if r-l>.012:
                g.bevel_box((r+l)/2,y,z+row*.078,r-l-.003,depth,.077,
                            ROCK[(j*7+row*3)%4],.009)
            x+=step; j+=1


def tilework(g,x,y,z,width,height,count):
    """Eight-point rosettes, lozenges and little gold stars in a lapis tile border."""
    g.box(x,y,z,width,.029,height,'lapisblue')
    for dz in (.004,height-.013):
        g.box(x,y-.018,z+dz,width,.018,.008,'gilt')
    step=width/count
    for i in range(count):
        cx=x-width/2+step*(i+.5); cz=z+height*.5
        radius=min(step*.474,height*.445)
        for k in range(8):
            a=k*pi/4
            pts=[(cx+rad*cos(a+angle),cz+rad*sin(a+angle)) for rad,angle in
                 ((radius*.23,0),(radius*.68,-.26),(radius,0),(radius*.68,.26))]
            g.front(pts,y-.022,.007,'zelij' if k%2==0 else 'gilt')
        g.front([(cx+radius*.29*cos(k*pi/4),cz+radius*.29*sin(k*pi/4)) for k in range(8)],
                y-.024,.006,'gilt')


def crenels(g,length,y,z,count,tag,depth=.095):
    g.bevel_box(0,y,z,length,depth,.065,tag,.009)
    step=length/count
    for k in range(count):
        x=-length/2+(k+.5)*step
        g.bevel_box(x,y,z+.054,step*.56,depth,.095,tag,.012)


def parapet(g,x,y,z,w,d,tag):
    for sy in (-1,1):
        sub=Joinery(); crenels(sub,w,0,0,max(2,round(w/.16)),tag)
        place(g,sub,x,y+sy*(d-.082)/2,z)
    for sx in (-1,1):
        sub=Joinery(); crenels(sub,d-.16,0,0,max(2,round(d/.16)),tag)
        place(g,sub,x+sx*(w-.082)/2,y,z,pi/2)


def parapet_roof(g,x,y,z,w,d,tag,tiles=9):
    g.bevel_box(x,y,z-.074,w+.025,d+.025,.069,'goldrock',.011)
    for j in range(tiles):
        for k in range(5):
            g.box(x+(j+.5-tiles/2)*(w-.12)/tiles,y+(k-2)*(d-.12)/5,z-.013,
                  (w-.12)/tiles-.004,(d-.12)/5-.004,.016,ROCK[(j*7+k*3)%4])
    parapet(g,x,y,z,w,d,tag)


def arch(g,x,y,z,r,jamb,rise,depth,top,w,tiled=False):
    """A cut-through pointed arch. Its spandrels stop at the stone archivolt."""
    spring=z+jamb
    def profile(t):
        u=2*t-1
        return (x+u*r,spring+rise*sqrt(max(0,1-(.38+.62*abs(u))**2)/.8556))
    n=16
    for i in range(n):
        a,b=profile(i/n),profile((i+1)/n)
        g.front([a,b,(b[0],top),(a[0],top)],y,depth,'palewall' if not tiled else 'sandbrick')
        def surround(t,h):
            px,pz=profile(t)
            return (x+(px-x)*(r+h)/r,pz+h*(.25+.76*sin(pi*t)))
        g.front([surround(i/n,0),surround((i+1)/n,0),surround((i+1)/n,.067),surround(i/n,.067)],
                y-.037,depth+.061,'creamrock' if i%2 else 'terracotta')
    for side in (-1,1):
        flank=w/2-r
        g.box(x+side*(r+flank/2),y+depth/2,z,flank,depth,top-z,'sandbrick' if tiled else 'palewall')
        for j in range(5):
            g.bevel_box(x+side*(r+.028),y+.002,z+j*jamb/5,.060,.092,jamb/5-.003,
                        'creamrock' if j%2 else 'goldrock',.007)


def standard(g,x,y,z,w,h):
    g.stick((x-w*.65,y,z),(x+w*.65,y,z),.033,'datewood',n=10)
    for sx in (-1,1):
        g.stick((x+sx*w*.55,y,z),(x+sx*w*.65,y,z),.038,'gilt',n=10)
    outline=[(-.5,0),(.5,0),(.47,-.82),(0,-1),(-.47,-.82)]
    for s,oy,c in ((1,0,'gilt'),(.92,-.009,'team')):
        g.front([(x+a*w*s,z-.018+h*b*s) for a,b in outline],y+oy,.012,c)
    radius=w*.23
    pts=[(x+radius*(1 if k%2==0 else .46)*cos(k*pi/8),
          z-h*.39+radius*(1 if k%2==0 else .46)*sin(k*pi/8)) for k in range(16)]
    for k in range(16):
        g.front([(x,z-h*.39),pts[k],pts[(k+1)%16]],y-.018,.006,'gilt')


def awning(g,x,y,z,width,depth,drop,panels):
    """Striped fabric sags between the front rail and wall rail; the hem hangs free."""
    def point(u,v):
        return (x+(u-.5)*width,y-v*depth,z-drop*v-.065*sin(v*pi)-.016*sin(pi*u*panels)**2)
    for k in range(panels):
        a,b=k/panels,(k+1)/panels
        for band in range(5):
            v0,v1=band/5,(band+1)/5
            corners=[point(u,v) for u,v in ((a,v0),(b,v0),(b,v1),(a,v1))]
            g.rings([corners,[(px,py,pz-.010) for px,py,pz in corners]],
                    'team' if k%2==0 else 'ecru')
        px,py,pz=point((a+b)*.5,1)
        w=width/panels
        g.front([(px-w*.5,pz),(px+w*.5,pz),(px+w*.48,pz-.040),
                 (px,pz-.056),(px-w*.48,pz-.04)],py-.005,.010,'team' if k%2==0 else 'ecru')
        for side in (-.37,.37):
            g.stick((px+w*side,py,pz-.039),(px+w*side+.004,py-.002,pz-.071),.006,'gilt',n=5)
    for v in (0,1):
        g.stick(point(-.012,v),point(1.012,v),.042,'honeywood',n=9)
    posts=max(2,round(width/.65)+1)
    for i in range(posts):
        u=.025+.95*i/(posts-1)
        px,py,pz=point(u,1)
        g.pillar(px,py,.054,.026,.021,pz-.045,'datewood',10)
        for level in (.1,pz-.065):
            spun(g,px,py,[(level,.028),(level+.005,.032),(level+.012,.030),
                 (level+.018,.032),(level+.024,.027)],9,['braid']*4)
        g.stick((px,py,pz-.16),(px,py+.13,pz-.007),.030,'honeywood')


def jar(g,x,y,z,s=1):
    levels=[(0,.065),(.023,.078),(.09,.111),(.15,.102),(.204,.067),
            (.212,.049),(.238,.050),(.242,.063),(.251,.06),(.252,.046),(.225,.04)]
    spun(g,x,y,[(z+s*h,s*r) for h,r in levels],18,['crock']*9+['shutter'])


def wall_face(g,length,y,h,tag):
    g.bevel_box(0,y+.060,.051,length,.14,h,tag,.014)
    masonry(g,length,y-.011,.05,2)
    crenels(g,length+.015,y+.058,h+.042,round(length/.18),tag,.16)


def window(g,x,y,z,w):
    r=w/2
    pts=[(x-r,z),(x+r,z),(x+r,z+w*.86),(x+w*.26,z+w*1.19),
         (x,z+w*1.38),(x-w*.26,z+w*1.19),(x-r,z+w*.86)]
    g.front(pts,y,.018,'shutter')
    for ang in (-1,1):
        for k in range(5):
            a=x-r+w*(k+.15)/6; b=a+ang*w*.18
            if abs(b-x)<r:
                g.stick((a,y-.006,z+.009),(b,y-.006,z+w*.90),.008,'honeywood')
    g.box(x,y,z-.017,w+.037,.043,.028,'creamrock')


def tower(g,x,y,w,d,h):
    g.bevel_box(x,y,.055,w,d,h,'sandbrick',.023)
    parapet_roof(g,x,y,h+.055,w+.028,d+.028,'sunbrick',5)
    for face,span,inset in ((0,w,d/2),(pi/2,d,w/2),(pi,w,d/2),(-pi/2,d,w/2)):
        sub=Joinery()
        masonry(sub,span,-inset,.052,3)
        for i in range(3):
            sx=span*(i-1)*.32
            sub.stick((sx,-inset+.02,h-.032),(sx,-inset-.052,h-.032),.044,'datewood',n=8)
        window(sub,0,-inset-.005,h*.60,.066)
        place(g,sub,x,y,yaw=face)


def barracks(g):
    foundation(g)
    tower(g,-1.06,.11,.55,.59,1.49)
    tower(g,1.09,-.22,.53,.57,1.13)
    arch(g,-.34,-.06,.058,.34,.43,.36,.26,1.14,1.04,True)
    for side in (-1,1):
        tilework(g,-.34+side*.444,-.085,.08,.117,.951,1)
    tilework(g,-.34,-.083,.958,1.04,.174,7)
    crenels(g,1.06,.105,1.13,7,'sunbrick',.27)
    for x in (-.625,-.055):
        for k in range(4):
            g.box(x+.040*(k-1.5),.165,.059,.038,.043,.555,'honeywood' if k%2 else 'datewood')
        for level in (.15,.46):
            g.box(x,.135,level,.163,.018,.023,'darkhide')
    for x,y,w,d,h in ((.82,.53,1.02,1.15,.81),(-.25,1.10,1.63,.48,.81),(-1.10,.88,.43,.81,.88)):
        g.bevel_box(x,y,.05,w,d,h,'sunbrick',.018)
        parapet_roof(g,x,y,h+.05,w,d,'sunbrick')
        masonry(g,w,y-d/2,.05,2)
        for j in range(max(2,round(w/.29))):
            n=max(2,round(w/.29)); window(g,x+w*((j+.5)/n-.5),y-d/2-.019,.52,.105)
    awning(g,.76,.13,.761,.97,.64,.12,9)
    awning(g,-.14,.88,.76,1.03,.45,.12,9)
    for x,y,h in ((-1.06,-.208,1.10),(1.09,-.532,.923)):
        standard(g,x,y,h,.28,.63)
    sub=Joinery(); wall_face(sub,2.66,0,.11,'sandbrick'); place(g,sub,0,-1.27)
    for sign in (-1,1):
        sub=Joinery(); wall_face(sub,.87,0,.11,'sandbrick'); place(g,sub,sign*1.33,-.75,yaw=sign*pi/2)
    g.stick((.23,-.40,.50),(.90,-.40,.50),.035,'datewood')
    for x in (.31,.55,.79):
        p=[(x-.082,.514),(x+.082,.514),(x+.074,.381),(x,.281),(x-.074,.381)]
        g.front(p,-.439,.026,'gilt')
        g.front([(x+(u-x)*.82,.417+(v-.417)*.84) for u,v in p],-.449,.013,'team')
    for n in range(3): jar(g,-.811+n*.12,-.38-.057*(n%2),.052,.6+n*.08)

def target(g,x,y,z,r):
    """Padded hide wrapped around concentric braided rushes on a splayed timber easel."""
    g.stick((x,y+.035,z),(x,y-.01,z),2*r,'strawdark',n=36)
    bands=('haygold','reeds','reeds','soot','soot','haygold','madder','madder','haygold')
    for row,tag in enumerate(bands):
        radius=r*(9-row)/9.4; thick=r*.057
        pts=[]; faces=[]
        for i in range(40):
            a=tau*i/40
            for j in range(5):
                b=tau*j/5+a*2
                rr=radius+thick*cos(b)
                pts.append((x+rr*cos(a),y-.025+thick*sin(b),z+rr*sin(a)))
        for i in range(40):
            for j in range(5):
                a=i*5+j; b=((i+1)%40)*5+j
                faces.append((a,i*5+(j+1)%5,((i+1)%40)*5+(j+1)%5,b))
        g.solid(pts,faces,tag)
    g.stick((x,y-.025,z),(x,y-.047,z),.034,'madder',n=12)
    for s in (-1,1):
        g.stick((x+s*r*.8,y-.07,.055),(x+s*r*.37,y+.04,z+r*.47),.050,'datewood',n=7)
        g.stick((x+s*r*.7,y+.19,.055),(x+s*r*.38,y+.03,z+.02),.043,'honeywood',n=7)
    g.stick((x-r*.71,y-.003,.16),(x+r*.71,y-.003,.16),.045,'honeywood',n=8)


def archery_range(g):
    foundation(g)
    g.bevel_box(0,1.17,.05,2.64,.30,1.15,'sandbrick',.025)
    for y in (1.00,1.343):
        masonry(g,2.64,y,.049,2)
        sub=Joinery(); tilework(sub,0,0,.91,2.48,.182,14)
        place(g,sub,0,y,yaw=pi if y>1.17 else 0)
    g.bevel_box(0,1.17,1.19,2.66,.32,.061,'creamrock')
    g.bevel_box(0,1.17,1.25,1.44,.22,.09,'sunbrick')
    crenels(g,1.45,1.17,1.34,7,'sunbrick',.226)
    for sign in (-1,1):
        x=sign*1.26
        rings=[[(x+u*w,1.17+v*d,z) for u,v in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))]
               for z,w,d in ((.055,.266,.51),(1.20,.22,.375),(1.36,.22,.36))]
        g.rings(rings,'sunbrick')
        g.bevel_box(x,1.17,1.356,.259,.393,.045,'creamrock')
    for k in range(3): target(g,-.74+k*.69,.859,.36,.237)
    canopy=Joinery()
    awning(canopy,0,.0,.83,1.97,.48,.15,11)
    for j in (-.64,0,.64):
        canopy.bevel_box(j,-.23,.217,.54,.136,.040,'honeywood',.008)
        for k in (-1,1): canopy.box(j+.18*k,-.23,.056,.042,.105,.16,'datewood')
    place(g,canopy,-1.32,-.15,yaw=pi/2)
    low=Joinery(); masonry(low,2.36,0,.053,3,.16,.093)
    place(g,low,1.32,-.10,yaw=pi/2)
    for y in (-1.15,-.75):
        g.pillar(1.18,y,.06,.026,.019,.85,'honeywood',9)
        spun(g,1.18,y,[(.902,.025),(.921,.031),(.959,.010)],10,['gilt']*2)
        standard(g,1.06,y,.85,.18,.37)
    for k in range(2):
        x=.94+k*.17
        spun(g,x,-.96,[(.056,.057),(.088,.085),(.226,.081),(.243,.087),(.248,.068),(.217,.066)],
             15,['braid','reeds','braid','haygold','shutter'])
        for j in range(9):
            a=j*2.399
            g.stick((x+.035*cos(a),-.96+.031*sin(a),.221),
                    (x+.07*cos(a),-.96+.055*sin(a),.333+.047*cos(j)),.008,'honeywood',n=5)


def dome(g,x,y,z,r):
    rings=[(z,r),(z+.038,r*1.015),(z+.068,r*.98)]
    for k in range(1,9):
        a=k*pi/16
        rings.append((z+.063+r*.59*sin(a), max(.008,r*cos(a))))
    spun(g,x,y,rings,32,['creamrock','goldrock']+['palewall']*(len(rings)-3))
    top=rings[-1][0]
    spun(g,x,y,[(top,.012),(top+.018,.024),(top+.054,.004)],10,['gilt','gilt'])


def horse_plaque(g,x,y,z):
    """A chased bronze Arabian profile on the middle stall door."""
    outline=[(-.074,.005),(.078,.005),(.066,.067),(.042,.116),(.013,.144),
             (-.006,.177),(-.014,.150),(-.038,.169),(-.038,.137),
             (-.055,.119),(-.061,.101),(-.098,.078),(-.088,.058),
             (-.054,.061),(-.026,.079),(-.009,.082),(-.023,.049)]
    g.front([(x+a,z+b) for a,b in outline],y,.009,'darkhide')
    for i in range(6):
        t=i/7
        g.stick((x+.007+t*.048,y-.003,z+.139-t*.071),
                (x+.034+t*.036,y-.003,z+.109-t*.076),.007,'honeywood',n=5)
    g.stick((x-.037,y-.006,z+.112),(x-.037,y-.009,z+.112),.012,'gilt',n=8)
    g.stick((x-.073,y-.004,z+.067),(x-.047,y-.004,z+.104),.006,'gilt',n=5)


def palm(g,x,y,z,h,spread):
    def core(t): return Vector((x+.08*t*t,y+.023*t,z+h*t))
    loops=[]
    for k in range(12):
        t=k/11; c=core(t); r=(.052+.014*(1-t)+.019*t**4)*spread
        loops.append([(c.x+r*cos(q*tau/9),c.y+r*sin(q*tau/9),c.z) for q in range(9)])
    g.rings(loops,'barkplate')
    for k in range(9):
        t=.28+.081*k
        r=(.057+.014*t*t)*spread; c=core(t)
        for j in range(7):
            a=tau*j/7+k*.41
            p=c+Vector((r*cos(a),r*sin(a),0))
            side=Vector((-sin(a),cos(a),0))*(r*.43)
            center=p+Vector((.013*cos(a),.013*sin(a),.02))
            g.solid([p-side,p+side,p+Vector((0,0,.065*h)),center,p+Vector((0,0,-.043*h))],
                    [(0,2,3),(2,1,3),(1,4,3),(4,0,3),(4,1,2,0)],'barkplate' if j%3 else 'datewood')
    crown=core(1)
    for j in range(12):
        a=j*2.4; v=Vector((cos(a),sin(a),0)); side=Vector((-sin(a),cos(a),0))
        reach=spread*(.30+.16*(j%3)/2)
        def rib(t):
            return crown+v*reach*t+Vector((0,0,spread*(.19*sin(pi*t)-.09*t+(j%3)*.061*t)))
        for k in range(4): g.stick(rib(k/4),rib((k+1)/4),.018*(1-k*.20),'palmlight',.015*(1-k*.2),n=5)
        for k in range(10):
            t=.09+.084*k; base=rib(t); blade=spread*(.034+.085*sin(pi*t))
            for s in (-1,1):
                tip=base+side*(s*blade)+v*blade*.66-Vector((0,0,blade*(.29+.47*t)))
                mid=(base+tip)*.5
                g.solid([base,mid-v*.014*spread,tip,mid+v*.014*spread,mid+Vector((0,0,.012*spread))],
                        [(0,1,4),(1,2,4),(2,3,4),(3,0,4),(0,3,2,1)],
                        ('palmgreen','palmdark','palmlight')[(k*5+j)%3])


def stable(g):
    foundation(g)
    front=.26; rear=1.25; width=2.16; middle=.08; roof=1.05
    for i in range(3):
        x=middle+(i-1)*.72
        arch(g,x,front,.053,.285,.40,.262,.123,roof,.72)
        for j in range(9):
            g.bevel_box(x+.060*(j-4),front+.065,.060,.057,.032,.314,
                        'honeywood' if j%3 else 'datewood',.006)
        for dz in (.081,.34):
            g.box(x,front+.035,dz,.54,.022,.021,'darkhide')
        g.box(x,front+.3,.06,.024,.45,.51,'datewood')
    horse_plaque(g,middle,front+.037,.14)
    g.bevel_box(middle,rear,.052,width,.12,roof-.054,'palewall',.015)
    for sign in (-1,1):
        x=middle+sign*(width/2-.047)
        g.box(x,(rear+front)/2,.052,.094,rear-front,roof-.052,'palewall')
        sub=Joinery(); masonry(sub,rear-front+.1,0,.052,3); window(sub,0,-.013,.47,.16)
        place(g,sub,x+sign*.049,(rear+front)/2,yaw=sign*pi/2)
    parapet_roof(g,middle,(rear+front)/2,roof,width+.035,rear-front+.162,'palewall',14)
    for x in (-.44,.57): dome(g,x,.78,roof+.01,.34)
    awning(g,middle,front-.025,1.027,2.02,.34,.055,11)
    palm(g,1.18,.60,.051,1.47,.87)
    palm(g,-.88,-.12,.05,.86,.48)
    # Peripheral palm-mat tack store, with its roof open to the yard.
    for x in (-1.35,-.90):
        for y in (-.80,.13): g.pillar(x,y,.053,.030,.024,.64+(y+.8)*.13,'datewood',8)
    for i in range(22):
        x=-1.39+i*.026
        g.stick((x,-.87,.679),(x,.22,.843),.034,'strawdark' if i%4 else 'reeds',n=6)
    for i in range(3): jar(g,-1.24+(i%2)*.15,-.57+(i//2)*.27,.059,.74)
    for j in range(2):
        f=Joinery()
        for k in range(4):
            x=(k-1.5)*.35
            f.pillar(x,0,.055,.033,.029,.301,'datewood',8)
            for z in (.12,.28):
                f.pillar(x,0,z,.035,.034,.031,'braid',8)
        for z in (.135,.274): f.stick((-.53,0,z),(.53,0,z),.041,'honeywood',n=7)
        if j: place(g,f,1.28,-.65,yaw=pi/2)
        else: place(g,f,.77,-1.20)
    for sign in (-1,1):
        for k in range(5):
            g.bevel_box(-.50+(k-2)*.159,-1.17+sign*.111,.06,.158,.055,.155,ROCK[k%4],.007)
        g.bevel_box(-.50+sign*.411,-1.17,.06,.055,.28,.156,'creamrock',.008)
    g.box(-.50,-1.17,.146,.774,.18,.018,'pond')
    g.pillar(.93,1.10,roof+.04,.018,.015,.68,'datewood',8)
    standard(g,.797,1.10,roof+.681,.246,.318)
