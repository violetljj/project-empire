"""Turned stonework and hand-laid dome finishes for the two Mediterranean courts."""
from math import cos, pi, sin, tau

from building_craft import Joinery
from civ6_details import face
from gen_courts import tube
from royal_masonry import place, spun


PAINT = {
    'tile': ('13878b', 'glazed_tile'), 'tilelit': ('3a9a98', 'glazed_tile'),
    'lagoon': ('4faaaa', 'glazed_tile'), 'lapis': ('34577e', 'glazed_tile'),
    'nightglass': ('29415d', 'glazed_tile'), 'patina': ('66786b', 'gilt_bronze'),
    'copper': ('c89355', 'gilt_bronze'), 'goldleaf': ('e8b967', 'gilt_bronze'),
    'lightgold': ('f1cc81', 'gold'), 'agedgold': ('bc925d', 'gilt_bronze'),
    'jasper': ('b26f52', 'stone'), 'porphyry': ('805558', 'porphyry'),
    'marblegray': ('c5baae', 'marble'), 'pale': ('efddbb', 'marble'),
    'rosebrick': ('ac775e', 'masonry'), 'wine': ('865666', 'shingle'),
    'plum': ('795264', 'shingle'), 'mulberry': ('914f57', 'shingle'),
    'purple': ('7a4856', 'silk'), 'brassgrill': ('ab8954', 'gilt_bronze')
}


def column(g, x, y, z, height, radius, shaft='porphyry'):
    """Lathed torus and Scotia base, gently reduced shaft, expanding carved impost."""
    levels = [(0,1.47),(.026,1.47),(.046,1.25),(.062,1.34),(.086,1.04),(.12,1),
              (.72,.85),(.771,.88),(.778,1.14),(.804,1.19),(.826,.98),
              (.86,1.03),(.923,1.40),(.946,1.39),(.957,1.60),(1,1.60)]
    bands = ['lime','marblegray','pale','lime','pale',shaft,shaft,'copper','pale',
             'lime','pale','pale','lime','goldleaf','lime']
    spun(g,x,y,[(z+p*height,r*radius) for p,r in levels],10,bands)
    for i in range(6):
        a=tau*i/6
        pts=[(x+cos(a)*radius*1.04,y+sin(a)*radius*1.04,z+height*.82),
             (x+cos(a-.24)*radius*1.26,y+sin(a-.24)*radius*1.26,z+height*.88),
             (x+cos(a)*radius*1.45,y+sin(a)*radius*1.45,z+height*.931),
             (x+cos(a+.24)*radius*1.26,y+sin(a+.24)*radius*1.26,z+height*.88)]
        face(g,pts,'lime',(cos(a),sin(a),.25))


def archivolt(g,x,y,z,span,rise,depth,alternating=False):
    """Open curved arch band: stone blocks sit on their own shafts and abaci."""
    r=span*.5
    for i in range(13):
        inner,outer=[],[]
        for t in (i/13,(i+.985)/13):
            a=pi*t
            inner.append((x+r*cos(a),z+rise*sin(a)))
            outer.append((x+(r+.034)*cos(a),z+(rise+.04)*sin(a)))
        poly=inner+list(reversed(outer))
        mat=('jasper' if alternating and i%2 else 'pale') if alternating else ('pale' if i%4 else 'marblegray')
        g.front(poly,y,depth,mat)


def facing(g,x,y,z,half_width,height,ncols,nrows,brick=False):
    """Each face is a bonded wall with staggered joints, sloped top arrises, and closed ends."""
    w=half_width*2/ncols
    h=height/nrows
    tones=('rosebrick','redbrick','russet','rosebrick') if brick else ('tufa','sandwork','traves','sandwork')
    for row in range(nrows):
        for col in range(ncols+(row%2)):
            left=max(-half_width,(col-.5*(row%2))*w-half_width)
            right=min(half_width,(col+1-.5*(row%2))*w-half_width)
            xl,xr=x+left+.004,x+right-.004
            zl,zh=z+row*h+.003,z+(row+1)*h-.003
            f=y-.006-((col*17+row*7)%5)*.0012
            front=[(xl+.004,f,zl),(xr-.004,f,zl),(xr-.002,f,zh-.006),
                   (xr-.009,f,zh-.002),(xl+.004,f,zh-.002)]
            face(g,front,tones[(row*11+col*7)%4],(0,-1,0))
            face(g,[front[3],front[4],(xl+.006,y,zh),(xr-.007,y,zh)],'chalkband' if brick else 'traves',(0,-1,1))


def march_floor(g, tile, border):
    """Opus sectile pavement: marble squares, porphyry border and diagonal corner key."""
    side=3.68
    n=16
    for j in range(n):
        for i in range(n):
            if i in (0,n-1) and j in (0,n-1):
                continue
            x=side*((i+.5)/n-.5)
            y=side*((j+.5)/n-.5)
            r=side/n/2-.004
            rim=min(i,j,n-i-1,n-j-1)
            tone=border if rim==1 else (tile if (i+2*j)%4 else 'marblegray')
            face(g,[(x-r,y-r,.179),(x+r,y-r,.179),(x+r,y+r,.179),(x-r,y+r,.179)],
                 tone,(0,0,1))
            if rim==1:
                face(g,[(x-.033,y,.181),(x,y-.052,.181),(x+.033,y,.181),(x,y+.052,.181)],
                     'pale',(0,0,1))


def crown(g,x,y,z,scale,cross=False):
    rings=((0,.072),(.035,.083),(.077,.058),(.097,.028),(.12,.024),(.131,.043),
           (.158,.053),(.184,.04),(.196,.017),(.221,.012))
    spun(g,x,y,[(z+h*scale,r*scale) for h,r in rings],12,['goldleaf']*(len(rings)-1))
    if cross:
        g.stick((x,y,z+.18*scale),(x,y,z+.34*scale),.021*scale,'lightgold',n=8)
        g.stick((x-.056*scale,y,z+.282*scale),(x+.056*scale,y,z+.282*scale),.02*scale,'lightgold',n=8)
    else:
        g.pillar(x,y,z+.216*scale,.020*scale,.002*scale,.094*scale,'lightgold',10)


def golden_scales(g,x,y,z,r,h,courses,sections,half=False,green=False):
    """Staggered scalloped sheet metal pans laid onto a convex roof, with rolled butt lips."""
    span=pi if half else tau
    tones=('patina','agedgold','patina') if green else ('goldleaf','agedgold','goldleaf','lightgold','copper')
    def p(u,v,lift):
        angle=pi+span*u
        rr=(r+lift)*cos(v*pi*.497)
        return (x+rr*cos(angle),y+rr*sin(angle),z+(h+lift)*sin(v*pi*.497))
    for j in range(courses):
        v=(j+.08)/courses
        top=(j+1.08)/courses if j<courses-1 else 1.0
        n=max(half and 4 or 8,round(sections*cos(j/courses*pi*.47)))
        shift=.5*(j%2)
        for i in range(n+int(half and shift!=0)):
            a=(i-shift)/n
            b=(i+1-shift)/n
            if half:
                a,b=max(0,a),min(1,b)
            gap=.010/n
            a,b=a+gap,b-gap
            u=(a+b)*.5
            lo=max(0,v-.25/courses)
            lip=[p(a,v,.006),p(a+(b-a)*.19,lo+.04/courses,.010),
                 p(u,lo,.013),p(b-(b-a)*.16,lo+.04/courses,.010),p(b,v,.006)]
            top_edge=[p(a,top,.003),p(u,top,.005),p(b,top,.003)]
            mid=pi+span*u
            norm=(cos(mid),sin(mid),sin(pi*v/2))
            tone=tones[(i*13+j*7)%len(tones)]
            face(g,[top_edge[0],*lip[:3],top_edge[1]],tone,norm)
            face(g,[top_edge[1],*lip[2:],top_edge[2]],tone,norm)
            sunk=[(xx,yy,zz-.007) for xx,yy,zz in lip]
            for k in range(4):
                face(g,[lip[k],lip[k+1],sunk[k+1],sunk[k]],'copper',norm)
    for i in range(max(8,sections//2)+int(half)):
        u=i/max(8,sections//2)
        path=[p(u,t/12,.017) for t in range(13)]
        tube(g,path,.009 if r>.6 else .006,'agedgold',5)


def enamel_dome(g,x,y,z,r,h,gussets=16):
    """Raised diagonal cloisonné wires enclose individual blue-green glazed lozenges."""
    def p(a,t,lift=0):
        rr=r*cos(t*pi/2)*(1+.28*sin(pi*t))+lift
        zz=z+h*(.74*sin(pi*t/2)+.26*t)+lift*.3
        return (x+rr*cos(a),y+rr*sin(a),zz)
    bands=18
    slices=gussets*4
    for j in range(bands):
        for i in range(slices):
            a,b=tau*i/slices,tau*(i+1)/slices
            t,u=j/bands,(j+1)/bands
            face(g,[p(a,t),p(b,t),p(b,u),p(a,u)],'tile' if (i//4+j//3)%3 else 'tilelit',
                 (cos(a),sin(a),t))
    for side in (-1,1):
        for i in range(gussets):
            a=i*tau/gussets
            line=[p(a+side*t*.98,t,.013*r) for t in [k/24 for k in range(24)]]
            tube(g,line,.007*r,'goldleaf',5)
    for band in range(2,9,2):
        t=band/10
        for i in range(gussets):
            a=i*tau/gussets+(band%4)*.5*pi/gussets
            diamond=[p(a,t-.029,.012),p(a+.033,t,.012),p(a,t+.029,.012),p(a-.033,t,.012)]
            face(g,diamond,'lightgold' if (i+band)%3 else 'lapis',(cos(a),sin(a),.7))


def perforated_screen(g,x,y,z,w,h):
    for i in range(5):
        for j in range(3):
            cx=x+w*((i+.5)/5-.5)
            cz=z+h*(j+.5)/3
            dx=w/10
            dz=h/6
            v=[(cx-dx,y,cz),(cx,y,cz+dz),(cx+dx,y,cz),(cx,y,cz-dz)]
            for k in range(2):
                a,b=v[k],v[k+1]
                # The bronze tracery lies against inset glazing: only its bright
                # front ribbon survives at this scale, with air between diamonds.
                face(g,[(a[0]-.005,y,a[2]),(a[0]+.005,y,a[2]),
                        (b[0]+.005,y,b[2]),(b[0]-.005,y,b[2])],'brassgrill',(0,-1,0))
