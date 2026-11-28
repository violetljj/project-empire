"""The khan's felt council ger and a herder's household, both facing -Y."""
from math import cos, pi, sin, tau

from mathutils import Vector
from building_craft import fence
from common_utils import add_socket
from gen_courts import grid_face
from gen_steppe import baggage, festival_drum


PAINT = {
    'felt': ('e3d1ae', 'fleece'), 'fleck': ('dfcaaa', 'fleece'),
    'heel': ('b8a07f', 'fleece'), 'seam': ('a48c6a', 'cloth'),
    'rope': ('987c59', 'rope'), 'rawhide': ('bb9162', 'leather'),
    'camelhide': ('d1a77a', 'leather'), 'bone': ('ead5ac', 'cloth'),
    'madder': ('925038', 'wood'), 'wool': ('e1cda4', 'leather'),
    'horsehair': ('534234', 'hair'), 'strawhair': ('c1aa89', 'hair'),
    'doorgrain': ('aa6346', 'wood'), 'hem': ('ceb28b', 'cloth'),
    'turf': ('938462', 'earth'), 'gravel': ('ae9e82', 'stone'),
    'seed': ('bbad79', 'thatch'),
}


def tube(g, points, radius, tag, sides=5, closed=False):
    """Transport the circular section along an open tether or a closed binding."""
    pts = [Vector(p) for p in points]
    start = len(g.verts)
    for i, p in enumerate(pts):
        before = pts[(i-1) % len(pts)] if closed or i else p
        after = pts[(i+1) % len(pts)] if closed or i+1 < len(pts) else p
        tangent = (after-before).normalized()
        ref = Vector((0, 0, 1)) if abs(tangent.z) < .92 else Vector((0, 1, 0))
        u = tangent.cross(ref).normalized()
        v = tangent.cross(u)
        for j in range(sides):
            angle = tau*j/sides
            g.verts.append(p+radius*(u*cos(angle)+v*sin(angle)))
    for i in range(len(pts) if closed else len(pts)-1):
        cur = start+i*sides
        nxt = start+((i+1) % len(pts))*sides
        for j in range(sides):
            k = (j+1) % sides
            g.faces.append((cur+j, cur+k, nxt+k, nxt+j))
            g.materials.append(tag)


def ground(g, span):
    """Low earthen clearing, flattened towards its uneven grassy edge."""
    n = 64
    def xy(a):
        radius = span*(.98+.016*sin(7*a)+.009*cos(13*a))
        return (radius*cos(a)/max(abs(cos(a)), abs(sin(a)), .88),
                radius*sin(a)/max(abs(cos(a)), abs(sin(a)), .88))
    outline = [xy(tau*i/n) for i in range(n)]
    g.rings([[(x*s,y*s,z) for x,y in outline] for s,z in ((1,0),(.985,.017),(.93,.052),(.82,.062))],
            ['turf']+['turf']*(3*n)+['path'])
    for i in range(38 if span>1 else 22):
        a = i*2.39996
        x,y = xy(a)
        k=.88+.075*cos(9*a)
        x,y=x*k,y*k
        size=(.035+.014*sin(i*4))*min(1,span)
        g.pillar(x,y,.033,size,size*.77,.022+.009*sin(i),'gravel',7,a)
        for blade in range(6):
            t=a+blade*1.91
            p=Vector((x+.053*cos(t),y+.05*sin(t),.039))
            bend=Vector((.041*cos(t),.041*sin(t),.053+.033*cos(i+blade)**2))
            side=Vector((-.008*sin(t),.008*cos(t),0))
            grid_face(g,[p-side,p+side,p+bend*.55+side*.72,p+bend,p+bend*.55-side*.72],
                      [(0,1,2,4),(4,2,3)],'seed',Vector((cos(t),sin(t),.2)))


def covering(g, x, y, radius, ceremony, small=False):
    # The radial pattern is open at the top. The smoke crown and rafters can be
    # seen in silhouette through the gap between the raised crown and the felt.
    base=.063
    bays = 9 if small else (20 if ceremony else 16)
    def pos(a,r,h):
        return Vector((x+radius*r*cos(a),y+radius*r*sin(a),base+radius*h))
    stations = [(1,.015),(1.014,.13),(1.003,.315),(.996,.48),(.988,.64),
                (.976,.71),(.91,.81),(.775,.94),(.62,1.047),(.47,1.133),(.347,1.18)]
    for b in range(bays):
        for j,((r0,z0),(r1,z1)) in enumerate(zip(stations, stations[1:])):
            pts=[]
            for row in range(3):
                t=row/2
                for k in range(7):
                    u=k/6
                    a=tau*(b+u)/bays
                    belly=sin(pi*u)*(.009+.005*sin(pi*t)+.002*cos(2*b+j))
                    scallop=.016*sin(pi*u) if j>=5 else .003*sin(tau*u)
                    pts.append(pos(a,r0*(1-t)+r1*t+belly,z0*(1-t)+z1*t-scallop))
            faces=[(k,k+1,k+8,k+7) for start in (0,7) for k in range(start,start+6)]
            if j==6:
                tag='team' if not small else 'rawhide'
            elif j==0:
                tag='heel'
            else:
                tag='fleck' if (b+3*j)%8==0 else 'felt'
            a=tau*(b+.5)/bays
            grid_face(g,pts,faces,tag,Vector((cos(a),sin(a),.55)))
        a=tau*b/bays
        tube(g,[pos(a,r+.005,z) for r,z in stations],radius*.0045,'seam',5)
        if ceremony:
            # Stepped woven diamond and two hooked lozenges follow the slope.
            for c,scale in ((.50,1),(.12,.35),(.88,.35)):
                loop=[]
                for u,v in ((0,-1),(.3,-.65),(.3,-.39),(.62,-.39),(.62,-.18),(1,0),
                            (.65,.20),(.65,.42),(.32,.42),(.32,.64),(0,1),(-.32,.64),
                            (-.32,.42),(-.65,.42),(-.65,.2),(-1,0),(-.62,-.18),(-.62,-.39),
                            (-.3,-.39),(-.3,-.65)):
                    h=.868+v*.051*scale
                    loop.append(pos(tau*(b+c+u*.27*scale)/bays,1.770-h*1.050+.010,h+.008))
                grid_face(g,loop,[tuple(range(len(loop)))],'bone',Vector((cos(a),sin(a),1)))
    belts = ((1.014,.17),(1.003,.455),(.983,.704),(.910,.81),(.775,.94))
    for idx,(r,h) in enumerate(belts):
        n=bays*(6 if idx<3 and not small else 4)
        for strand in range(2 if idx<3 and not small else 1):
            points=[]
            for i in range(n):
                a=tau*i/n
                twist=2*bays*a+strand*pi
                points.append(pos(a,r+.012+.005*cos(twist),h+.005*sin(twist)-.009*sin(bays*a/2)**2))
            tube(g,points,radius*(.009 if idx<3 else .006),'rope' if strand==0 else 'rawhide',5,True)
    for i in range(16 if not small else 10):
        a=tau*i/(16 if not small else 10)
        g.stick(pos(a,.42,1.13),pos(a,.191,1.295),.027*radius,'oak',n=7)
    for r,h,w,tag in ((.345,1.18,.014,'rawhide'),(.19,1.296,.025,'wood'),(.19,1.32,.012,'oak')):
        tube(g,[pos(tau*i/40,r,h) for i in range(40)],radius*w,tag,8,True)
    g.pillar(x,y,base+.29*radius,.94*radius,.91*radius,.15*radius,'dark',32)
    # Tensioned lines sag a little, end at individual leaning pegs, and keep the door clear.
    for i in range(0,bays,2):
        a=tau*i/bays
        if sin(a)<-.87: continue
        p=pos(a,.94,.78)
        q=pos(a,1.22,.018)
        points=[p.lerp(q,k/10)-Vector((0,0,radius*.027*sin(pi*k/10))) for k in range(11)]
        tube(g,points,radius*.006,'rope')
        g.stick(q,pos(a,1.26,.10),radius*.033,'wood',n=6)
    return pos


def doorway(g,x,y,r,public):
    # A dark recessed opening behind the canopy; the household has two rust-red leaves.
    base=.065
    yy=y-r*1.009
    g.bevel_box(x,yy,base,.55*r,.065*r,.68*r,'dark',.014*r)
    for s in (-1,1):
        g.bevel_box(x+s*.261*r,yy-.043*r,base,.062*r,.094*r,.69*r,'oak')
        for k in range(4):
            xx=x+s*((.201+k*.013) if public else (.038+k*.055))*r
            g.bevel_box(xx,yy-.041*r,base+.02*r,(.011 if public else .050)*r,
                        .035*r,.604*r,'doorgrain' if k%3 else 'madder',.005*r)
        if not public:
            tube(g,[(x+s*.060*r+.018*r*cos(tau*k/18),yy-.068*r,base+.32*r+.022*r*sin(tau*k/18))
                    for k in range(18)],.004*r,'iron',5,True)
    g.bevel_box(x,yy-.037*r,base+.647*r,.615*r,.114*r,.073*r,'doorgrain')
    g.bevel_box(x,yy-.083*r,base,.58*r,.135*r,.030*r,'gravel')


def canopy(g,x,y,z,width,depth,rise,tag):
    def pt(i,j):
        u=i/24; v=j/12
        return Vector((x+width*(u-.5),y-depth*v,z+rise*(1-abs(2*u-1))-.082*v
                       -.038*sin(pi*v)+.010*cos(8*pi*u)*v))
    pts=[pt(i,j) for j in range(13) for i in range(25)]
    faces=[(j*25+i,j*25+i+1,(j+1)*25+i+1,(j+1)*25+i) for j in range(12) for i in range(24)]
    grid_face(g,pts,faces,tag,Vector((0,0,1)))
    tube(g,[pt(i,12) for i in range(25)],.012,'hem',6)
    for i in (0,12,24):
        tube(g,[pt(i,j)+Vector((0,0,.005)) for j in range(13)],.008,'rawhide')
    for i in (0,24):
        p=pt(i,12)
        g.stick((p.x,p.y,.051),p+Vector((0,0,.052)),.046,'oak',n=7)
        for j in range(3):
            g.pillar(p.x,p.y,p.z-.045+j*.014,.029,.029,.010,'rope',9)
    for i in range(1,24):
        p=pt(i,12)
        g.stick(p,p-Vector((0,.003,.031+.016*cos(i*pi/2))),.012,'hem',.005,n=5)


def tug(g,x,y,height):
    """Bunches of two-tone horsehair suspended from a copper crescent."""
    g.stick((x,y,.052),(x,y,height),.045,'wood',.028,n=10)
    for s in (-1,1):
        pts=[(x+s*(.018+.053*sin(t*pi*.87)),y,height-.105+.120*t) for t in [i/12 for i in range(13)]]
        tube(g,pts,.009,'brass',7)
    for collar in range(4):
        g.pillar(x,y,height-.17+collar*.017,.046,.045,.013,'brass',12)
    for i in range(22):
        a=i*tau/22
        fall=.375+.157*(.5+.5*cos(7*a))
        pts=[]
        for k in range(9):
            t=k/8
            r=.034+.026*sin(pi*t)+.025*t
            pts.append((x+r*cos(a)+.043*t*t,y+r*sin(a),height-.145-t*fall))
        tube(g,pts,.012 if i%3 else .009,'horsehair' if i%5 else 'strawhair',5)
    for i in range(3):
        a=i*tau/3
        g.stick((x+.11*cos(a),y+.11*sin(a),.053),(x,y,.38),.026,'oak',n=6)


def rug_roll(g,x,y,z,r,length):
    """Bound travel rug with a visible spiral end."""
    g.stick((x-length/2,y,z),(x+length/2,y,z),2*r,'heel',n=18)
    for u in (-.34,.34):
        g.stick((x+(u-.038)*length,y,z),(x+(u+.038)*length,y,z),r*2.06,'rawhide',n=18)
    for s in (-1,1):
        pts=[]
        for i in range(27):
            t=i/26
            a=t*tau*2.15
            pts.append((x+s*(length/2+.002),y+cos(a)*r*.92*t,z+sin(a)*r*.92*t))
        tube(g,pts,r*.047,'seam')


def town(g):
    ground(g,1.92)
    x,y,r=-.08,-.045,1.17
    covering(g,x,y,r,True)
    doorway(g,x,y,r,True)
    canopy(g,x,y-.91,.95,1.01,.61,.26,'team')
    covering(g,-1.14,.97,.60,False,True)
    doorway(g,-1.14,.97,.60,False)
    for xx in (-.95,.83):
        tug(g,xx,-1.41,1.71)
    festival_drum(g,-1.41,-.49)
    baggage(g,-1.48,.15,.68)
    fence(g,(.17,1.62),(1.56,1.62),5,.38)
    fence(g,(1.57,1.61),(1.57,-.56),6,.38)
    for k in range(4):
        rug_roll(g,1.35-.04*(k%2),.57+.14*(k//2),.13+.12*(k%2),.074,.33)
    add_socket('SOCKET_RALLY',(-.08,-1.67,.12))
    add_socket('SOCKET_FIRE_01',(x,y,1.61))
    add_socket('SOCKET_MUZZLE',(x,-1.06,1.12))


def house(g):
    ground(g,.974)
    x,y,r=-.126,.073,.651
    pos=covering(g,x,y,r,False)
    doorway(g,x,y,r,False)
    # Two folds of the smoke flap are rolled back on either side of the rafters.
    for s in (-1,1):
        for band in range(3):
            a=0 if s==1 else pi
            pts=[pos(a-.69+1.38*i/18,.355+band*.023,1.19+.026*cos(i*pi/18)**2) for i in range(19)]
            tube(g,pts,.019 if band==0 else .014,'fleck' if band!=1 else 'heel',8)
    canopy(g,.49,-.10,.565,.52,.49,.036,'camelhide')
    for i in range(3):
        rug_roll(g,.43,-.37+i*.095,.126+.08*(i==2),.058,.255)
    for xx,yy in ((.69,-.40),(.65,-.21)):
        g.pillar(xx,yy,.059,.048,.063,.152,'oak',14)
        for h in (.096,.177):
            g.pillar(xx,yy,h,.062,.062,.014,'rawhide',14)
        g.stick((xx,yy,.18),(xx+.008,yy,.268),.014,'sap',n=6)
