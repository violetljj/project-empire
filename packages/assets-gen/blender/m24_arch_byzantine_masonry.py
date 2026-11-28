"""Shared Constantinopolitan construction: mixed masonry, Proconnesian capitals and tiled hips."""
from math import ceil, cos, pi, sin, tau

from building_craft import Joinery
from m18_w2_exotic_dark_byzantine_med import PAINT as ROMAN, walls
from royal_masonry import clipped, place, spun


PAINT = ROMAN | {
    'lime': ('d2c1a2', 'stone'), 'cream': ('e0cdb0', 'marble'),
    'paving': ('c5b8a7', 'stone'), 'mortarbed': ('9c8c78', 'masonry'),
    'brick': ('a35843', 'masonry'), 'umberbrick': ('95503e', 'masonry'),
    'rosebrick': ('b6684e', 'masonry'), 'marble': ('e4dcca', 'marble'),
    'warmmarble': ('c9bba4', 'marble'), 'basalt': ('625953', 'granite'),
    'sand': ('c1a077', 'plaster'), 'earth': ('9b8964', 'stone'),
    'clay': ('be6846', 'glazed_tile'), 'apricot': ('d28154', 'glazed_tile'),
    'fired': ('a75438', 'glazed_tile'), 'tilebed': ('924c35', 'glazed_tile'),
    'bronze': ('bf975a', 'gilt_bronze'), 'gilt': ('d8af58', 'gilt_bronze'),
    'patina': ('649088', 'gilt_bronze'), 'verdigris': ('79a49b', 'gilt_bronze'),
    'seam': ('517b70', 'gilt_bronze'), 'lapis': ('3c6281', 'glazed_tile'),
    'water': ('527f83', 'glazed_tile'), 'soot': ('52443b', 'leather'),
    'grain': ('caa66a', 'thatch'), 'rust': ('ae5941', 'leather'),
    'wheat': ('debc77', 'thatch'), 'reed': ('bc9a60', 'thatch'),
}


def slabs(g, x, y, z, w, d, nx, ny):
    """A bonded, exposed court surface. Neighbouring pavers meet on their chamfered edges."""
    for j in range(ny):
        for i in range(nx + 1):
            a, b = max(0, i - .5*(j%2)), min(nx, i+1 - .5*(j%2))
            if b <= a:
                continue
            px, py = x+w*((a+b)/(2*nx)-.5), y+d*((j+.5)/ny-.5)
            hw, hd = .5*w*(b-a)/nx-.0025, .5*d/ny-.0025
            points = [(px+sx*(hw-inset),py+sy*(hd-inset),z+dz) for inset,dz in ((0,0),(.004,.012))
                      for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
            faces = [(4,5,6,7)]+[(k,(k+1)%4,(k+1)%4+4,k+4) for k in range(4)]
            g.solid(points,faces,('lime','paving','warmmarble','paving')[(i+3*j)%4])


def wall_band(g, x, y, z, length, depth, height, yaw=0, rows=6, pitch=.21):
    wall = Joinery()
    walls(wall,0,0,length,depth,0,height,pitch,rows)
    clipped(wall,0,0,height-.012,length+.025,depth+.026,.036,'cream',.009)
    place(g,wall,x,y,z,yaw)


def window(g, x, y, z, yaw, w, h, door=False):
    """Low-relief arch on a solid wall, with individually cut voussoirs and fine dark mullions."""
    face=Joinery(); r=w/2; spring=h-r; band=w*.15
    crown=[(r*cos(k*pi/12),spring+r*sin(k*pi/12)) for k in range(13)]
    panel=[(-r,0),(r,0)]+crown
    face.solid([(a,-.020,b) for a,b in panel],[tuple(range(len(panel)))],'joinery' if door else 'inset')
    for i in range(1,5):
        px=w*(i/5-.5); height=spring+(r*r-px*px)**.5
        face.box(px,-.025,0,w*.031,.010,height-.007,'oakbeam' if door else 'pewter')
    for j in (0.29,.73):
        face.box(0,-.028,spring*j,w,.013,.009,'pewter')
    for sign in (-1,1):
        xx=sign*(r+band/2)
        for j in range(4):
            face.box(xx,-.023,j*spring/4,band,.038,spring/4-.004,'cream' if j%3 else 'rosebrick')
    for j in range(11):
        a,b=(j+.018)*pi/11,(j+.982)*pi/11
        outline=[(rad*cos(t),spring+rad*sin(t)) for rad,t in ((r,a),(r+band,a),(r+band,b),(r,b))]
        pts=[(xx,yy,zz) for yy in (-.040,-.009) for xx,zz in outline]
        face.solid(pts,[(0,1,2,3),(3,0,4,7),(1,2,6,5)],'cream' if j%3 else 'rosebrick')
    face.box(0,-.018,-.018,w+2.4*band,.066,.023,'warmmarble')
    place(g,face,x,y,z,yaw)


def column(g, x, y, z, h, r):
    """Reeded monolith with built-up torus and inverted basket capital."""
    clipped(g,x,y,z,2.9*r,2.9*r,.08*h,'warmmarble',r*.22)
    levels = [(0.06,1.34),(.10,1.32),(.13,1.13),(.16,1.21),(.19,1),
              (.72,.87),(.77,.94),(.80,1.17),(.84,1.02),(.94,1.46),(.96,1.40)]
    spun(g,x,y,[(z+a*h,b*r) for a,b in levels],14,['marble']*(len(levels)-1))
    for n in range(8):
        angle=tau*(n+.5)/8
        points=[(x+rr*r*cos(angle+u),y+rr*r*sin(angle+u),z+v*h)
                for rr,u,v in ((1.06,0,.82),(1.27,-.19,.89),(1.43,0,.934),(1.27,.19,.89))]
        g.solid(points+[(x+1.47*r*cos(angle),y+1.47*r*sin(angle),z+.90*h)],
                [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],'warmmarble')
    clipped(g,x,y,z+.95*h,3.0*r,3.0*r,.05*h,'cream',r*.20)


def arcade(g, span, count, bottom, spring, top, depth, *, marble=True, stone=True):
    """Open structural arches. Fill only the spandrels above each curved intrados."""
    bay = span/count
    r = min(.415*bay, (top-spring)*.81)
    rim = min(.053, .16*bay)
    for i in range(count+1):
        x=-span/2+bay*i
        if marble:
            column(g,x,depth/2,bottom,spring-bottom,min(.049,.12*bay))
        else:
            w=bay-2*r
            g.box(x,depth/2,bottom,w,depth,spring-bottom,'mortarbed')
            for j in range(5):
                g.box(x,depth/2,bottom+(spring-bottom)*j/5,w+.006,depth+.008,
                      (spring-bottom)/5-.006,'lime' if j%3 else 'brick')
            clipped(g,x,depth/2,spring-.034,w+.034,depth+.039,.035,'cream',.008)
    for i in range(count):
        x=-span/2+bay*(i+.5)
        for side in (-1,1):
            a,b=sorted((x+side*r, x+side*bay/2))
            g.front([(a,spring),(b,spring),(b,top),(a,top)],0,depth,'lime')
        n = 13
        def edge(t, rad):
            return x+rad*cos(t), spring+rad*sin(t)
        for j in range(n):
            a,b=j*pi/n,(j+1)*pi/n
            left,right=edge(b,r),edge(a,r)
            points=[(px,py,pz) for py in (0,depth) for px,pz in
                    (left,right,(right[0],top),(left[0],top))]
            g.solid(points,[(0,1,2,3),(4,5,6,7),(0,1,5,4)],'lime')
            for y in (-.018,depth-.002):
                wedge=[edge(a+.007,r),edge(a+.007,r+rim),edge(b-.007,r+rim),edge(b-.007,r)]
                points=[(px,py,pz) for py in (y,y+.020) for px,pz in wedge]
                cap=(0,1,2,3) if y<0 else (4,5,6,7)
                g.solid(points,[cap,(0,3,7,4),(1,2,6,5)],'cream' if stone and j%3 else 'brick')
    g.box(0,depth/2,top-.034,span+.055,depth+.035,.035,'cream')


def hip_roof(g, x, y, eave, w, d, rise, *, pyramid=False):
    """Hipped Roman tegulae; trim each cap tile to its diagonal hip instead of intersecting two roofs."""
    ridge = .001 if pyramid else max(.02,w-d)
    corners=[(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]
    ends=[(-ridge/2,0),(ridge/2,0)]
    top=[(x+u,y+v,eave) for u,v in corners]+[(x+u,y+v,eave+rise) for u,v in ends]
    g.solid(top,[(0,1,2,3),(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)],'tilebed')
    colors=('clay','apricot','clay','fired','clay','clay','apricot')
    for side,(pa,pb) in enumerate(((0,1),(1,1),(1,0),(0,0))):
        ex,ey=corners[side]; nx,ny=corners[(side+1)%4]
        lx,ly=ends[pa]; rx,ry=ends[pb]
        length=((nx-ex)**2+(ny-ey)**2)**.5
        ux,uy=(nx-ex)/length,(ny-ey)/length
        inset=(length-((rx-lx)**2+(ry-ly)**2)**.5)*.5
        cols=max(4,round(length/.105)); pitch=length/cols
        rows=max(2,ceil(((d/2)**2+rise**2)**.5/.134)) if side%2==0 else max(2,ceil(((w-ridge)/2+.3*rise)/.135))
        # World-space runs keep side-by-side rows parallel across trapezoidal and triangular faces.
        vx,vy=(lx-ex)-inset*ux,(ly-ey)-inset*uy
        for c in range(cols):
            u=(c+.5)*pitch
            stop=min(1,u/max(.001,inset),(length-u)/max(.001,inset))
            for j in range(rows):
                a,b=j/rows,min((j+1)/rows,stop)
                if b-a<.023: break
                pts=[]
                for t,rb in ((a,1.05),(a+.11*(b-a),1.03),(b,.83)):
                    # Cross section of the rolled imbrex: an arched crown and a flared downhill lip.
                    for k in range(6):
                        angle=k*pi/5
                        offset=cos(angle)*.36*pitch*rb
                        pts.append((x+ex+ux*(u+offset)+vx*t,y+ey+uy*(u+offset)+vy*t,
                                    eave+t*rise+.002+sin(angle)*pitch*.31*rb))
                faces=[(k,k+1,k+7,k+6) for row in (0,6) for k in range(row,row+5)]
                faces.append(tuple(range(6)))
                g.solid(pts,faces,colors[(j*5+c*3+c//5)%7])
    for s,k in enumerate((0,1,1,0)):
        a,b=top[s],top[4+k]
        n=max(4,round(((a[0]-b[0])**2+(a[1]-b[1])**2+rise**2)**.5/.115))
        for j in range(n):
            def at(t):
                return (a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+rise*t+.016)
            g.stick(at(j/n),at((j+1)/n),.074,'clay',.068,n=8)
    if ridge>.03:
        n=max(1,round(ridge/.13))
        for j in range(n):
            g.stick((x-ridge/2+ridge*j/n,y,eave+rise+.013),
                    (x-ridge/2+ridge*(j+1)/n,y,eave+rise+.013),.076,'clay',.066,n=8)


def pennon(g, x, y, top, w, h):
    for j in range(6):
        a,b=j/6,(j+1)/6
        def point(u, v):
            return (x+(u-.5)*w,y-.017*sin(u*tau*1.3)-.013*v,
                    top-v*(h-.17*h*(1-abs(2*u-1))))
        panel=[point(a,0),point(b,0),point(b,1),point(a,1)]
        g.rings([panel,[(px,py+.009,pz) for px,py,pz in panel]],'team')
    g.stick((x-w*.63,y,top+.008),(x+w*.63,y,top+.008),.018,'bronze',n=8)
    for side in (-1,1):
        g.box(x+side*w*.46,y-.018,top-h*.88,.010,.009,h*.876,'gilt')
