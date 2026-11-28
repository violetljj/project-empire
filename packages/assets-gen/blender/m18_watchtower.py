"""Imperial watch: battered limestone shaft, hanging bartizans and a slate helm."""
from math import ceil, cos, pi, sin, sqrt, tau

from building_craft import Joinery
from common_utils import add_socket
from royal_masonry import clipped, place, spun


PAINT = {
    'tower_lime': ('b9a88b', 'stone'), 'tower_chalk': ('cbb99b', 'stone'),
    'tower_tan': ('b6a080', 'masonry'), 'tower_ochre': ('aa8b5d', 'stone'),
    'tower_weather': ('978d73', 'granite'), 'tower_grout': ('837664', 'masonry'),
    'tower_slate': ('4c6076', 'shingle'), 'tower_blue': ('5a697c', 'shingle'),
    'tower_lead': ('414e61', 'shingle'), 'tower_shade': ('312e29', 'wood'),
    'tower_oak': ('805f3e', 'wood'), 'tower_nail': ('534d46', 'cast_iron'),
    'tower_gold': ('dbac57', 'gilt_bronze'), 'tower_thread': ('f5c674', 'silk'),
}
STONE = ('tower_lime', 'tower_chalk', 'tower_lime', 'tower_tan', 'tower_lime')
SLATE = ('tower_slate', 'tower_blue', 'tower_slate', 'tower_lead', 'tower_slate')


def radius(z):
    return .37 + .105 * max(0, 1 - z / .40)


def wall_parts(left, right, gaps):
    for a, b in gaps:
        if left < min(a, right):
            yield left, min(a, right)
        left = max(left, b)
    if left < right:
        yield left, right


def stone_skin(g, a, b, z, h, tag, protrusion):
    """A visible broken arris around each ashlar face over continuous mortar."""
    cut = min(.007, (b-a)*.16, h*.15)
    def outline(inset, relief):
        l, r, lo, hi = a+inset, b-inset, z+inset, z+h-inset
        points = [(l+cut,lo),(r-cut,lo),(r,lo+cut),(r,hi-cut),
                  (r-cut,hi),(l+cut,hi),(l,hi-cut),(l,lo+cut)]
        return [(x, -radius(t)-relief, t) for x,t in points]
    outer = [(x,-radius(level),level) for x,level in ((a,z),(b,z),(b,z+h),(a,z+h))]
    face = outline(min(.0026, cut*.7), protrusion)
    arris = [tuple(range(4,12))]
    for k in range(4):
        arris += [(k,(k+1)%4,5+2*k,4+2*k),(k,4+2*k,4+(2*k-1)%8)]
    g.solid(outer+face,arris,tag)


def arch_door(g):
    # Boards, lock, striking plate and cut architrave follow the battered wall.
    shoulder, spring, r = .286, .158, .102
    def crown(x):
        return shoulder + spring*sqrt(max(0, 1 - (x/r)**2))
    for i in range(7):
        a, b = r*(-1+2*i/7), r*(-1+2*(i+1)/7)
        poly = [(a,.009),(b-.0015,.009),(b-.0015,crown(b)),((a+b)/2,crown((a+b)/2)),(a,crown(a))]
        g.front(poly, -.37, .024, 'tower_oak')
    g.box(0,-.345,.001,.215,.018,.442,'tower_shade')
    for sign in (-1,1):
        for i in range(5):
            z = i*shoulder/5
            x0, x1 = sorted([sign*(r+.001), sign*(r+.043)])
            stone_skin(g,x0,x1,z,shoulder/5-.001,'tower_chalk',.014)
            # Deep cut returns connect the sloping outer architrave to the inset oak door.
            zz=z+shoulder/5
            outer=[(x,-radius(level)-.012,level) for x,level in ((x0,z),(x1,z),(x1,zz),(x0,zz))]
            g.rings([outer,[(x,-.358,level) for x,_,level in outer]],'tower_tan')
    for i in range(11):
        a,b = pi*(i+.012)/11,pi*(i+.988)/11
        contour = [(rx*cos(t),shoulder+rz*sin(t))
                   for rx,rz,t in ((r,spring,a),(r,spring,b),(r+.043,spring+.046,b),(r+.043,spring+.046,a))]
        front = [(x,-radius(z)-.015,z) for x,z in contour]
        g.rings([front,[(x,-.347,z) for x,_,z in front]], 'tower_chalk' if i%2 else 'tower_lime')
    for z in (.12,.268):
        g.bevel_box(0,-.377,z,.19,.01,.013,'tower_nail',.002)
        for x in (-.082,-.042,.044,.084):
            g.stick((x,-.383,z+.006),(x,-.387,z+.006),.008,'tower_nail',n=6)
    g.pillar(.035,-.38,.18,.008,.008,.025,'tower_gold',8)
    g.box(0,-.410,0,.205,.12,.012,'tower_chalk')


def facade(g, side):
    row_height = .073
    for row in range(25):
        z = row*row_height
        r = radius(z)
        mid = z + .5*row_height
        gaps = []
        if side == 0 and z < .443:
            width = .103 if mid <= .286 else .103*sqrt(max(.03,1-((mid-.286)/.158)**2))
            gaps.append((-width,width))
        if row in (11,12,13,18,19,20):
            for x in ((-.205,.205) if side == 0 else (0,)):
                half = .015 if row in (12,19) else .011
                gaps.append((x-half,x+half))
        for a,b in wall_parts(-r,r,gaps):
            # Backing follows the sloped foot. Joints between courses expose only this inner face.
            front = [(a,-radius(z)+.001,z),(b,-radius(z)+.001,z),(b,-radius(z+row_height)+.001,z+row_height),
                     (a,-radius(z+row_height)+.001,z+row_height)]
            if gaps:
                g.rings([front,[(x,y+.04,h) for x,y,h in front]],'tower_grout')
            else:
                g.solid(front,[(0,1,2,3)],'tower_grout')
        if gaps and row >= 11:
            for a,b in gaps:
                g.box((a+b)/2,-r+.042,z,(b-a)*1.6,.012,row_height+.001,'tower_shade')
        quoin = .069 if row%2 == side%2 else .096
        start, end = -r+quoin, r-quoin
        marks = [-r,start] + [start+(end-start)*(i+.45*(row%2))/5
                              for i in range(5) if i+.45*(row%2)>0] + [end,r]
        for col,(u,v) in enumerate(zip(marks, marks[1:])):
            corner = col in (0,len(marks)-2)
            tag = ('tower_ochre' if row%4 else 'tower_tan') if corner else STONE[(row*3+col*7+side)%len(STONE)]
            if row<5 and (row+3*col+side)%3 == 0:
                tag='tower_weather'
            for a,b in wall_parts(u+.0014,v-.0014,gaps):
                if b-a>.006:
                    stone_skin(g,a,b,z+.0014,row_height-.0028,tag,.003+.001*((row+col+side)%3))
    if side==0:
        arch_door(g)


def slate_helm(g,x,y,z,radius_,rise,sides,rows,base_cols,phase):
    def pt(face, t, u, lip=0):
        r = radius_*(1-t)+lip
        a = phase+tau*face/sides
        b = a+tau/sides
        return (x+r*((1-u)*cos(a)+u*cos(b)),y+r*((1-u)*sin(a)+u*sin(b)),z+rise*t)
    for side in range(sides):
        g.solid([pt(side,0,0),pt(side,0,1),pt(side,1,0),(x,y,z)],[(0,1,2),(0,2,3),(1,2,3)],'tower_lead')
        for row in range(rows):
            t0,t1=row/rows,min(.992,(row+1)/rows)
            cols = max(1,ceil(base_cols*(1-t0)))
            marks = [0]+[(i+.5*(row%2))/cols for i in range(cols) if i+.5*(row%2)>0]+[1]
            for j,(a,b) in enumerate(zip(marks,marks[1:])):
                a,b=a+.003/cols,b-.003/cols
                top = [pt(side,t0,a+.05*(b-a),radius_*.02),pt(side,t0,b-.05*(b-a),radius_*.02),
                       pt(side,t0+.006,b,radius_*.019),pt(side,t1,b,radius_*.006),
                       pt(side,t1,a,radius_*.006),pt(side,t0+.006,a,radius_*.019)]
                # Only the shingle's exposed lap and edge are drawn above the under-roof.
                lower = [(px,py,pz-.004*rise) for px,py,pz in top]
                g.solid(top+lower,[(0,1,2,3,4,5),(0,6,7,1),(1,7,8,2),(2,8,9,3),
                                   (4,10,11,5),(5,11,6,0)],SLATE[(row+2*j+side)%len(SLATE)])
        g.stick(pt(side,0,0,radius_*.021),pt(side,1,0),radius_*.033,'tower_lead',radius_*.012,6)


def bartizan(g,x,y):
    profile=[(1.72,.018),(1.78,.038),(1.79,.046),(1.86,.053),(1.865,.064),(1.92,.071),
             (1.94,.079),(1.97,.079),(1.98,.089),(2.00,.089),(2.015,.079)]
    spun(g,x,y,profile,8,['tower_chalk','tower_lime']*5,pi/8)
    spun(g,x,y,[(2.012,.077),(2.205,.077)],8,['tower_lime'],pi/8)
    for j in range(8):
        a=pi/4*j
        part=Joinery()
        part.box(0,-.077,2.050,.015,.006,.109,'tower_shade')
        for sign in (-1,1):
            part.box(sign*.013,-.077,2.046,.009,.012,.117,'tower_chalk')
        place(g,part,x,y,yaw=a)
    spun(g,x,y,[(2.173,.078),(2.183,.087),(2.193,.089),(2.201,.085)],8,
         ['tower_chalk','tower_tan','tower_chalk'],pi/8)
    slate_helm(g,x,y,2.199,.098,.117,8,3,2,pi/8)
    spun(g,x,y,[(2.312,.006),(2.320,.013),(2.331,.010),(2.346,.001)],8,['tower_gold']*3)


def silk(g):
    def point(u,v,lift=0):
        return (.244*u, -.405-.014*cos(3*tau*u+.6*v)-.009*v-lift,
                1.822-v*(1.119-.146*(1-2*abs(u))))
    def patch(a,b,lo,hi,mat,lift):
        pts=[point(a,lo,lift),point(b,lo,lift),point(b,hi,lift),point(a,hi,lift)]
        faces=[(0,3,2,1),(4,5,6,7)]
        if a==-.5: faces.append((0,4,7,3))
        if b==.5: faces.append((1,2,6,5))
        if lo==0: faces.append((0,1,5,4))
        if hi==1: faces.append((2,3,7,6))
        g.solid(pts+[(x,y+.002,z) for x,y,z in pts], faces,mat)
    for i in range(12):
        a,b=-.5+i/12,-.5+(i+1)/12
        for j in range(6):
            patch(a,b,j/6,(j+1)/6,'team',0)
        patch(a,b,.979,.989,'tower_thread',.003)
    for a,b in ((-.494,-.479),(.479,.494)):
        for j in range(6): patch(a,b,j/6,(j+1)/6,'tower_thread',.004)
    g.stick((-.148,-.409,1.829),(.148,-.409,1.829),.016,'tower_gold',n=8)
    # Each petal follows the broad cloth folds; three woven lilies read at RTS distance.
    for cy in (.21,.47,.72):
        contours=[[(0,-.065),(.069,-.032),(.035,.02),(0,.045),(-.035,.02),(-.069,-.032)],
                  [(-.032,.024),(-.105,-.003),(-.202,-.013),(-.235,.008),(-.207,.027),
                   (-.163,.01),(-.095,.017),(-.055,.037)],
                  [(-.112,.034),(.112,.034),(.099,.043),(-.099,.043)],
                  [(-.056,.048),(0,.070),(.056,.048)]]
        contours.append([(-u,v) for u,v in contours[1]])
        for shape in contours:
            points=[point(u,cy+v,.007) for u,v in shape]
            g.rings([points,[(x,y+.003,z) for x,y,z in points]],'tower_thread')


def tower(g):
    for i in range(4):
        f=Joinery()
        facade(f,i)
        for x in (-.292,-.193,-.097,0,.097,.193,.292):
            # Continuous stepped corbel: its back and top disappear into the shaft and gallery.
            section=[(-.368,1.808),(-.383,1.813),(-.386,1.854),(-.400,1.860),
                     (-.405,1.894),(-.424,1.901),(-.430,1.953),(-.368,1.953)]
            loops=[[(x+offset,y,z) for y,z in section] for offset in (-.030,.030)]
            f.rings(loops,STONE[i])
        for j in range(7):
            x=(j-3)*.106
            clipped(f,x,-.398,1.951,.105,.069,.083,STONE[(i+j)%len(STONE)],.007)
            # Rounded hoarding crown with a carved concentric drip edge.
            pts=[(x-.051,2.029),(x+.051,2.029)]
            pts += [(x+.051*cos(k*pi/8),2.053+.045*sin(k*pi/8)) for k in range(9)]
            f.front(pts,-.433,.064,'tower_chalk')
            for k in range(8):
                p,q=k*pi/8,(k+1)*pi/8
                trim=[(x+r*cos(t),depth,2.052+s*sin(t)) for r,s,t,depth in
                      ((.051,.046,p,-.433),(.051,.046,q,-.433),(.047,.041,q,-.437),(.047,.041,p,-.437),
                       (.043,.037,q,-.433),(.043,.037,p,-.433))]
                f.solid(trim,[(0,1,2,3),(3,2,4,5)],'tower_chalk')
        place(g,f,0,0,yaw=i*pi/2)
    clipped(g,0,0,1.822,.739,.739,.132,'tower_tan',.004)
    clipped(g,0,0,1.938,.815,.815,.044,'tower_chalk',.013)
    slate_helm(g,0,0,2.028,.559,.723,4,12,10,pi/4)
    for x in (-.374,.374):
        for y in (-.374,.374):
            bartizan(g,x,y)
    spun(g,0,0,[(2.741,.015),(2.763,.019),(2.773,.027),(2.794,.031),
                (2.813,.023),(2.822,.014),(2.837,.017),(2.924,.001)],12,['tower_gold']*7)
    silk(g)
    add_socket('SOCKET_MUZZLE',(0,-.388,1.449))
