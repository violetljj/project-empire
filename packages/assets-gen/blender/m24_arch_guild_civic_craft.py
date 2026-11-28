"""Slate roofs, bonded stone, smithy fittings and clockwork shared by the iron guild."""
from math import ceil, cos, pi, sin, sqrt, tau
from building_craft import Joinery
from royal_masonry import place, spun
from m18_w2_civ_landmarks_ironwork import PAINT as IRON_PAINT, dressed, shingle_field, tube, turn
from m18_w2_civ_landmarks_ironfoundry import bolt, gear


PAINT = IRON_PAINT | {
    'soot': ('322f2e', 'cast_iron'), 'forgebeam': ('634633', 'wood'),
    'beamlight': ('926c49', 'wood'), 'oakdoor': ('9e7044', 'wood'),
    'chalkwall': ('dac7a6', 'plaster'), 'anvilocher': ('c99648', 'plaster'),
    'slate0': ('495566', 'shingle'), 'slate1': ('526173', 'shingle'),
    'slate2': ('606c7b', 'shingle'), 'slate3': ('454f5c', 'shingle'),
    'towerstone': ('be9a6b', 'masonry'), 'sand0': ('c5a47b', 'stone'),
    'sand1': ('d4b58e', 'stone'), 'sand2': ('b49671', 'stone'),
    'block0': ('898579', 'masonry'), 'block1': ('9c9687', 'masonry'),
    'block2': ('aca38f', 'stone'), 'glazing': ('67523f', 'glazed_tile'),
}
GRANITE = ('block0','block1','block2','block1')
SAND = ('sand0','sand1','sand2','sand0')
SLATE = ('slate0','slate1','slate0','slate2','slate3','slate1')


def courses(g,x,y,z,w,d,h,rows,step,colors=GRANITE):
    """One underlying core closes the joints. Individual dressed faces return at its corners."""
    g.box(x,y,z,w,d,h,colors[0])
    for length,nx,ny in ((w,0,-1),(d,1,0),(w,0,1),(d,-1,0)):
        count = max(2,round(length/step))
        for row in range(rows):
            bottom = z+h*row/rows+.002
            top = z+h*(row+1)/rows-.002
            offset = .5*(row%2)
            for k in range(count+1):
                a,b=max(0,k-offset)/count,min(count,k+1-offset)/count
                if b<=a: continue
                lo,hi=(a-.5)*length+.003,(b-.5)*length-.003
                def p(s,level):
                    return (x+nx*w/2-ny*s,y+ny*d/2+nx*s,level)
                dressed(g,[p(lo,bottom),p(hi,bottom),p(hi,top),p(lo,top)],
                        (nx,ny,0),.013,colors[(k*7+row*3)%len(colors)],.065)


def pavers(g,x,y,z,w,d,nx,ny,colors):
    g.box(x,y,z,w,d,.037,colors[0])
    for row in range(ny):
        for j in range(nx+1):
            a,b=max(0,j-.5*(row%2)),min(nx,j+1-.5*(row%2))
            if b<=a: continue
            l=x+(a/nx-.5)*w+.003; r=x+(b/nx-.5)*w-.003
            f=y+(row/ny-.5)*d+.003; back=f+d/ny-.006
            dressed(g,[(l,f,z+.037),(r,f,z+.037),(r,back,z+.037),(l,back,z+.037)],
                    (0,0,1),.012,colors[(j*3+row)%len(colors)])


def slate(g,x,y,z,w,d,h,rows,cols,hip=0,straps=False):
    """Four planes meet at the ridge. On the two hips the slate courses taper with the roof."""
    half=w/2
    top=d/2-hip
    for side in (-1,1):
        def at(u,t):
            return (x+side*half*t,y+(2*u-1)*(top+hip*t),z+(1-t)*h)
        normal = (side*h,0,half)
        panel = [at(0,0),at(1,0),at(1,1),at(0,1)]
        g.rings([[(a,b,c-.040) for a,b,c in panel],panel],'soot')
        shingle_field(g,at,lambda u,t:normal,rows,cols,SLATE,.012)
        if hip:
            def end(u,t):
                return (x+half*(2*u-1)*(.002+.998*t),y+side*(top+hip*t),z+(1-t)*h)
            triangle=[(x,y+side*top,z+h),end(0,1),end(1,1)]
            g.rings([[(a,b,c-.035) for a,b,c in triangle],triangle],'soot')
            shingle_field(g,end,lambda u,t:(0,side*h,hip),rows,max(3,round(w/.18)),SLATE,.012)
        for s in (-1,1):
            g.stick(at((s+1)/2,0),at((s+1)/2,1),.041,
                    'iron_copper' if hip else 'forgebeam',n=6)
        if straps:
            for i in range(4):
                v=(i+.06)/3.12
                x0,y0,z0=at(v,0); x1,y1,z1=at(v,1)
                face=[(x0,y0-.039,z0+.029),(x0,y0+.039,z0+.029),
                      (x1,y1+.039,z1+.029),(x1,y1-.039,z1+.029)]
                g.rings([[(a,b,c-.018) for a,b,c in face],face],'iron_cast')
                for k in range(7):
                    t=(k+.28)/7
                    bolt(g,(x+side*half*t,y0,z+(1-t)*h+.031),normal,.015)
    g.stick((x,y-top,z+h+.015),(x,y+top,z+h+.015),.056,
            'iron_copper' if hip else 'slate1',n=8)


def frame(g,x,y,floor,w,d,eave,rise,open_front=False):
    """Half-timber walls stop at the open forge bay, whose braces carry the actual front gable."""
    front,back=y-d/2,y+d/2
    for yy in (front,back):
        if yy==back or not open_front:
            g.box(x,yy,floor,w,.072,eave-floor,'chalkwall')
        g.front([(x-w*.5,eave-.03),(x+w*.5,eave-.03),(x,eave+rise-.018)],
                yy-.032,.065,'anvilocher' if open_front else 'chalkwall')
        g.box(x,yy,eave-.072,w+.055,.095,.092,'forgebeam')
        g.box(x,yy,eave-.012,.068,.096,rise-.02,'forgebeam')
        for s in (-1,1):
            g.box(x+s*(w/2-.025),yy,floor,.10,.11,eave-floor,'forgebeam')
            g.stick((x+s*w*.48,yy,eave),(x,yy,eave+rise),.069,'forgebeam')
            if not open_front:
                g.stick((x+s*w*.44,yy,eave+.08),(x,yy,eave+rise*.80),.053,'forgebeam')
            g.stick((x+s*w*.46,yy,eave-.28),(x+s*w*.32,yy,eave-.06),.055,'beamlight')
    for s in (-1,1):
        xx=x+s*w/2
        g.box(xx,y+.09 if open_front else y,floor,.055,d-(.18 if open_front else 0),eave-floor,'chalkwall')
        for i in range(4):
            yy=front+d*i/3
            g.box(xx,yy,floor,.080,.072,eave-floor,'forgebeam')
            if i<3:
                g.stick((xx,yy+.03,floor+.055),(xx,yy+d/3-.035,eave-.075),.048,'forgebeam')
        for height in (floor+.014,eave-.062):
            g.box(xx,y,height,.088,d,.068,'forgebeam')


def arched_panel(g,x,y,z,w,h,door=False):
    r=w/2; spring=z+h-r
    silhouette=[(x-r,z),(x+r,z)]+[(x+r*cos(i*pi/16),spring+r*sin(i*pi/16)) for i in range(17)]
    g.front(silhouette,y,.030,'soot')
    for i in range(16):
        a,b=i*pi/16,(i+1)*pi/16
        poly=[(x+rr*cos(t),spring+rr*sin(t)) for rr,t in
              ((r,a),(r,b),(r+.024,b),(r+.024,a))]
        g.front(poly,y-.018,.042,'beamlight' if not door else 'sand0')
    for i in range(8 if door else 4):
        count=8 if door else 4
        dx=w*((i+.5)/count-.5)
        curve=spring+sqrt(max(0,r*r-dx*dx))-.020
        g.box(x+dx,y-.006,z+.007,w/count-.005,.010,curve-z-.007,
              ('oakdoor' if i%3 else 'beamlight') if door else 'glazing')
    for level in (.24,.66):
        g.box(x,y-.021,z+h*level,w*.96,.025,.021,'iron_band')
    if door:
        for s in (-1,1):
            turn(g,(x+s*w*.14,y-.023,z+h*.48),(0,-1,0),
                 [(0,.022),(.012,.026),(.019,.011)],10,'hall_boss')
    else:
        for i in (-1,0,1):
            dx=i*r*.52
            g.box(x+dx,y-.020,z+.009,.015,.019,spring-z+sqrt(r*r-dx*dx)-.02,'iron_cast')
    g.bevel_box(x,y,z-.018,w+.07,.098,.036,'beamlight',.009)


def logpile(g,x,y,z,rows=4):
    for j in range(rows):
        for i in range(rows-j):
            cx=x+(i+.5*j-(rows-1)/2)*.063; cz=z+j*.052+.031
            g.stick((cx,y-.11,cz),(cx,y+.11+.015*sin(i+j),cz),.060,'forgebeam',n=9)
            g.stick((cx,y-.115,cz),(cx,y-.110,cz),.050,'oakdoor',n=9)


def stack(g,x,y,z,h,r,cap=False):
    """A tapered chimney built in radial courses with raised collars and an open mouth."""
    rows=round(h/.143); sides=14
    def rad(t): return r*(1.20-.32*t)
    turn(g,(x,y,z),(0,0,1),[(0,rad(0)-.005),(h,rad(1)-.005),
         (h,rad(1)*.72),(h-.18,rad(1)*.72)],28,'soot')
    for j in range(rows):
        for k in range(sides):
            a=tau*(k+.5*(j%2))/sides; b=a+tau/sides
            mid=(a+b)/2
            quad=[(x+rad(t)*cos(ang),y+rad(t)*sin(ang),z+h*t) for ang,t in
                  ((a+.007,(j+.025)/rows),(b-.007,(j+.025)/rows),
                   (b-.007,(j+.976)/rows),(a+.007,(j+.976)/rows))]
            colors=GRANITE if cap else SAND
            dressed(g,quad,(cos(mid),sin(mid),.012),.007,colors[(j*3+k)%4],.065)
    for t in (.04,.28,.52,.77,.96):
        rr=rad(t)+.017
        turn(g,(x,y,z+h*t),(0,0,1),[(0,rr-.012),(.013,rr+.003),(.056,rr+.003),(.069,rr-.008)],28,'iron_band')
        for k in range(12):
            a=k*tau/12
            bolt(g,(x+rr*cos(a),y+rr*sin(a),z+h*t+.033),(cos(a),sin(a),0),.013)
    if cap:
        # Two hoods, open along the crown so the charcoal draught can escape.
        R=rad(1)*1.09
        for s in (-1,1):
            for j in range(10):
                for k in range(4):
                    v=[]
                    for u,t in ((j,k),(j+1,k),(j+1,k+1),(j,k+1)):
                        a=pi*.035+(pi*.93)*u/10+(pi if s>0 else 0)
                        phi=.05+.98*t/4
                        v.append((x+R*cos(a)*cos(phi),y+R*sin(a)*cos(phi),z+h+R*sin(phi)))
                    dressed(g,v,(cos(a),sin(a),1),.005,'iron_copper',.025)


def anvil(g,x,y,z,scale=1):
    g.pillar(x,y,z,.122*scale,.102*scale,.16*scale,'forgebeam',10)
    section=[(-.133,.16),(.12,.16),(.099,.18),(.051,.197),(.085,.245),
             (.167,.268),(.206,.293),(-.112,.293),(-.159,.289),(-.204,.281),
             (-.161,.265),(-.085,.249),(-.069,.199),(-.114,.183)]
    g.front([(x+a*scale,z+b*scale) for a,b in section],y-.053*scale,.106*scale,'iron_cast')


def forge(g,x,y,z,w):
    arch=Joinery()
    courses(arch,0,0,0,.61,.52,.22,3,.13)
    spring=.28; radius=.19
    for i in range(13):
        a=i*pi/13;b=(i+1)*pi/13
        arch.front([(r*cos(t),spring+r*sin(t)) for r,t in
                   ((radius,a),(radius,b),(radius+.075,b),(radius+.075,a))],-.272,.49,GRANITE[i%4])
    for s in (-1,1):
        arch.box(s*.228,0,.215,.075,.5,.075,'block1')
    arch.box(0,-.040,.217,.36,.04,.087,'iron_cast')
    for j in range(9):
        arch.pillar((j%3-1)*.066,-.207+.063*(j//3),.222,.046,.028,.032,'coalglow' if j%3 else 'firegold',7)
    for v in arch.verts: v*=w/.61
    place(g,arch,x,y,z)
