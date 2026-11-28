"""Frostwolf longhouse and steppe field facilities, scaled from the M20 turnarounds."""
from math import cos, pi, sin, tau

from mathutils import Vector
from building_craft import Joinery, barrel
from gen_m10_nordic_hall import PAINT as HALL, dragon
from gen_wave3_stable import hay, tack_saddle
from hero_figures_mount import barrel as horse_body, horse_head, leg
from m18_stables import PAINT as MEWS
from m18_w2_roster_buildings_courts import PAINT as FELT, ger, skin
from royal_masonry import clipped, place, spun
from unit_mesh import UnitMesh


PAINT = MEWS | HALL | FELT | {
    'drysoil': ('b69874', 'plaster'), 'sunreed': ('d8ad64', 'thatch'),
    'reedshade': ('bd884a', 'thatch'), 'ochredye': ('c58b38', 'cloth'),
    'madder': ('ac4c39', 'cloth'), 'stitch': ('d4ba8b', 'rope'),
    'gold': ('dfb459', 'gilt_bronze'), 'forge': ('514b44', 'cast_iron'), 'fawn': ('c9976c', 'fur'),
    'pelt': ('5a4134', 'hair'), 'steelrim': ('998f7d', 'armour'),
}


def braid(g, pts, r, mat, sides=5):
    """Sweep a continuous round cord along the polyline, with just two end caps."""
    points = [Vector(p) for p in pts]
    loops = []
    for i, p in enumerate(points):
        axis = (points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        ref = Vector((0,1,0)) if abs(axis.y)<.8 else Vector((0,0,1))
        u = axis.cross(ref).normalized()
        v = axis.cross(u)
        loops.append([p + r*(u*cos(t*tau/sides) + v*sin(t*tau/sides)) for t in range(sides)])
    g.rings(loops, mat)


def disk(g, x,y,z,r, depth, tag, sides=22):
    loops = [[(x+rad*cos(k*tau/sides),y+d,z+rad*sin(k*tau/sides)) for k in range(sides)]
             for rad,d in ((r*.95,depth), (r,depth*.65), (r,depth*.15), (r*.97,0))]
    g.rings(loops,tag)


def sunwheel(g,x,y,z,r,tag):
    braid(g,[(x+r*cos(i*tau/24),y,z+r*sin(i*tau/24)) for i in range(25)],r*.075,tag)
    for i in range(8):
        a=i*tau/8
        g.stick((x,y,z),(x+r*cos(a),y,z+r*sin(a)),r*.095,tag,n=5)


def pennon(g,x,y,z,w,h):
    g.stick((x-w*.61,y,z),(x+w*.61,y,z),.024,'gold',n=8)
    pts=[(x-w/2,z),(x+w/2,z),(x+w*.46,z-h),(x,z-h*.78),(x-w*.46,z-h)]
    g.front(pts,y,.015,'ochredye')
    g.front([(x+(a-x)*.9,z-.007+(b-z)*.93) for a,b in pts],y-.011,.018,'team')
    sunwheel(g,x,y-.016,z-h*.41,w*.33,'gilding')


def plank_shingle(g,side,a,b,t0,t1,tag):
    """Hewn shakes taper into the lap; the sprung middle catches raking light."""
    def point(u,v,offset):
        return (side*(.92*(1-v)+offset),u,.915+.945*v+.021*sin(pi*v)+offset*.68)
    lo,hi=t0-.014,t1
    corners=[(a+.008,lo),(b-.009,lo),(b,lo+.014),(b,hi-.008),
             (b-.006,hi),(a+.005,hi),(a,hi-.007),(a,lo+.012)]
    rings=[]
    for inset,lift in ((.002,-.012),(0,.008),(.002,.014)):
        rings.append([point(u+(1 if u<(a+b)/2 else -1)*inset,v,lift+.014*(1-(v-lo)/(hi-lo)))
                      for u,v in corners])
    g.rings(rings,tag)


def round_shield(g,x,y,z,r,side,k):
    panel=Joinery()
    for size,depth,col in ((r,-.016,'saddle'),(r*.985,-.020,'gilding'),(r*.934,-.025,'team' if k%2==0 else 'ochredye')):
        disk(panel,0,depth,0,size,.026,col)
    for i in range(8):
        a=tau*i/8
        panel.stick((.25*r*cos(a),-.027,.25*r*sin(a)),(.92*r*cos(a),-.027,.92*r*sin(a)),.003,'saddle')
        panel.stick((.969*r*cos(a),-.023,.969*r*sin(a)),(.969*r*cos(a),-.028,.969*r*sin(a)),.010,'gilding',n=7)
    size=r*.25
    panel.rings([[(rr*cos(i*tau/20),depth,rr*sin(i*tau/20)) for i in range(20)]
                 for rr,depth in ((size,-.023),(size*1.12,-.035),(size,-.042),(size*.77,-.063),(size*.22,-.080))],'steelrim')
    place(g,panel,x,y,z,side*pi/2)


def barracks(g):
    width,depth=1.63,2.06
    # Continuous sheathing under the shake laps keeps daylight out of the hall.
    g.front([(-.748,.045),(.748,.045),(.748,.887),(.891,.895),(0,1.842),
             (-.891,.895),(-.748,.887)],-.986,1.973,'tar')
    for end in (-1,1):
        for i in range(11):
            clipped(g,(i-5)*.146,end*1.003,.005,.144,.12,.101+.007*cos(i),'stone_a',.017)
    for side in (-1,1):
        for i in range(16):
            clipped(g,side*.789,-.985+i*.132,.0,.14+.015*cos(i),.128,.12+.013*sin(i),'stone_b' if i%4==0 else 'stone_a',.029)
        for i in range(21):
            g.bevel_box(side*.78,(i-10)*.097,.10,.091,.095,.834+.006*cos(i),'cedar' if i%3 else 'tar',.008)
        for y in (-.98,-.49,0,.49,.98):
            g.bevel_box(side*.795,y,.075,.108,.081,.844,'tar',.012)
        for i in range(7):
            round_shield(g,side*.852,(i-3)*.263,.55,.151,side,i)
        for j in range(8):
            n=12
            cuts=[-1.12]+[-1.12+2.24*(i+(.5 if j%2 else 1))/n for i in range(n)
                         if i+(.5 if j%2 else 1)<n]+[1.12]
            for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
                plank_shingle(g,side,a+.001,b-.001,j/8,(j+1)/8,
                              ('shakehoney','shakeoak','shakehoney','shakeshade','shakeoak')[(i+3*j)%5])
    for end in (-1,1):
        face=Joinery()
        for i in range(16):
            xx=(i-7.5)*.10
            h=.92+.91*(1-abs(xx)/.82)
            if end<0 and abs(xx)<.25: continue
            face.bevel_box(xx,.04,.105,.099,.09,h-.105,'cedar' if i%3 else 'tar',.009)
        face.front([(-.84,.902),(0,1.848),(.84,.902)],-.002,.055,'tar')
        for side in (-1,1):
            face.stick((side*.91,-.037,.904),(0,-.037,1.894),.082,'tar',n=4)
            face.stick((side*.88,-.056,.919),(.03*side,-.056,1.835),.026,'carving')
            dragon(face,side*.025,-.03,1.862,.99,0 if side>0 else pi)
        face.bevel_box(0,-.022,.884,1.68,.12,.087,'tar',.012)
        for i in (-1,0,1):
            a=i*.32
            for s in (-1,1):
                braid(face,[(a+(j/22-.5)*.326,-.037,1.041+.067*s*sin(tau*j/22)) for j in range(23)],.012,'carving')
        sunwheel(face,0,-.044,1.291,.135,'carving')
        if end<0:
            for i in range(8): face.bevel_box((i-3.5)*.070,.050,.041,.069,.075,.83,'smoked_oak' if i%3 else 'cedar',.005)
            for z in (.15,.66):
                face.box(0,-.004,z,.55,.031,.037,'forge')
                for i in range(7):
                    face.stick(((i-3)*.077,-.021,z+.018),((i-3)*.077,-.031,z+.018),.018,'steelrim',n=6)
            for s in (-1,1):
                face.bevel_box(.323*s,-.014,.015,.105,.15,.89,'tar')
                for t in (-1,1):
                    braid(face,[(s*.323+.033*t*sin(i*pi/4),-.096,.12+i*.025) for i in range(29)],.009,'carving')
                pennon(face,.544*s,-.072,.878,.236,.52)
        place(g,face,0,end*depth/2,0,0 if end<0 else pi)
    g.stick((0,-1.135,1.868),(0,1.135,1.868),.095,'tar',n=12)
    for i in range(6):
        y=-1.08+i*.429
        g.stick((0,y-.017,1.868),(0,y+.017,1.868),.101,'gilding',n=12)
    for i in range(6):
        xx=.39+i*.057
        g.stick((xx,-1.206,.02),(xx+.055,-1.12,.51+i%2*.05),.017,'oak',n=7)
        g.stick((xx+.055,-1.12,.51+i%2*.05),(xx+.061,-1.11,.595+i%2*.05),.036,'steelrim',.002,n=5)
    g.bevel_box(.545,-1.22,.0,.41,.10,.052,'tar',.01)
    g.stick((.36,-1.16,.22),(.78,-1.16,.22),.035,'tar')
    bx,by=-.52,-1.18
    for i in range(3):
        a=tau*i/3
        g.stick((bx+.111*cos(a),by+.111*sin(a),.008),(bx+.07*cos(a),by+.07*sin(a),.157),.030,'forge',n=7)
    spun(g,bx,by,[(.106,.063),(.15,.093),(.21,.13),(.229,.13),(.232,.11)],16,['forge','forge','gilding','forge'])
    for i in range(7):
        a=tau*i/7
        base=(bx+.058*cos(a),by+.058*sin(a),.209)
        g.stick(base,(base[0]+.021*cos(a),base[1],.295+.035*cos(3*a)),.051,'coalglow',.003,n=6)
        g.stick(base,(base[0]-.009,base[1]-.008,.268+.029*cos(2*a)),.032,'firegold',.002,n=6)


def pole(g,x,y,h,r=.032):
    spun(g,x,y,[(.012,r*.86),(.036,r),(h*.72,r*.92),(h,r*.82),(h+.014,r*.61)],10,
         ['endcut','split_larch','worn_oak','endcut'])
    for z in (h*.46,h*.8):
        spun(g,x,y,[(z,r*1.03),(z+.018,r*1.04)],10,['stitch'])


def cordon(g,a,b,h,flags=False):
    ax,ay=a; bx,by=b
    for row in (0,1):
        path=[(ax+(bx-ax)*i/16, ay+(by-ay)*i/16, h*(.53+.40*row)-.038*sin(pi*i/16)) for i in range(17)]
        braid(g,path,.009 if flags else .013,'stitch' if row==0 else 'ochredye',6)
    if flags:
        for i in range(1,6):
            t=i/6
            x=ax+(bx-ax)*t; y=ay+(by-ay)*t; z=h*.93-.038*sin(pi*t)
            w=.061
            d=Vector((bx-ax,by-ay,0)).normalized()*w
            g.solid([(x-d.x,y-d.y,z),(x+d.x,y+d.y,z),(x+d.x,y+d.y,z-.122),
                     (x,y,z-.086),(x-d.x,y-d.y,z-.122)],[(0,1,2,3),(0,3,4)],'team' if i%2 else 'ochredye')


def tug(g,x,y,h):
    pole(g,x,y,h,.028)
    spun(g,x,y,[(h-.02,.061),(h+.026,.07),(h+.071,.032),(h+.09,.024)],16,
         ['ochredye','gilding','bronze_pin'])
    for s in (-1,1):
        braid(g,[(x+s*a,y,h+z) for a,z in ((.003,.09),(.065,.101),(.087,.145),(.077,.181))],.012,'gilding',7)
    g.stick((x,y,h+.084),(x,y,h+.211),.034,'gilding',.002,n=8)


def training_target(g,x,y,z,r):
    for side in (-1,1): g.stick((x+side*.14,y-.06,.027),(x+side*.059,y,z+.02),.047,'worn_oak',n=7)
    g.stick((x,y+.178,.03),(x,y+.029,z+.13),.05,'worn_oak',n=7)
    disk(g,x,y,z,r,.105,'reedshade')
    # Nine raised concentric coils of tightly wound straw, coloured into shooting zones.
    for j in range(9):
        rad=(j+.56)*r/9
        k=17+2*j
        path=[(x+rad*cos(i*tau/k),y-.005+.0018*sin(i*3),z+rad*sin(i*tau/k)) for i in range(k+1)]
        braid(g,path,.0118 if j>1 else .012,'madder' if j in (0,1,4,5) else 'sunreed',6)
    for k in range(30):
        a=k*tau/30
        braid(g,[(x+q*cos(a),y+b,z+q*sin(a)) for q,b in ((r*.91,-.012),(r+.001,.005),(r+.002,.093),(r*.91,.111))],.004,'stitch')


def pavilion(g,x,y):
    r=.49; wall=.50; top=1.00
    def point(u,t):
        a=u*tau-pi/2
        rad=r*(1-.917*t)+.012*sin(pi*t)*sin(pi*u*12)**2
        return (x+rad*cos(a),y+rad*sin(a),wall+(top-wall)*t)
    seg=60
    skin(g,[[point(i/seg,j/6) for i in range(seg+1)] for j in range(7)],['cream_felt']*5+['pale_felt']*5)
    for i in range(12):
        braid(g,[point(i/12,j/8) for j in range(9)],.008,'madder')
    for i in range(1,15):
        a,b=(i+.0)*tau/16-pi/2,(i+1)*tau/16-pi/2
        def p(ang,z,d=0): return (x+(r+d)*cos(ang),y+(r+d)*sin(ang),z)
        g.rings([[p(a,z),p(b,z),p(b,z,-.026),p(a,z,-.026)] for z in (.027,wall)],'cream_felt')
        for z in (.045,wall-.09,wall-.012):
            g.stick(p(a,z,.002),p(b,z,.002),.019,'madder',n=6)
        pts=[p(a+(b-a)*k/16,wall-.057+.019*sin(tau*k/16),.005) for k in range(17)]
        braid(g,pts,.007,'madder')
    for s in (-1,1):
        rows=[]
        for j in range(9):
            t=j/8; w=.132-.084*sin(t*pi*.83)
            rows.append([(x+s*(.187-w*k/12),y-r*.92+.019*sin(k*tau/4),wall-.018-t*(wall-.051)) for k in range(13)])
        skin(g,rows,['madder'])
    clipped(g,x,y,.015,.66,.60,.024,'saddle',.02)
    tug(g,x,y,top+.014)


def windscreen(g,a,b,h1,h2):
    ax,ay=a; bx,by=b
    def pt(t,z,u=0):
        d=Vector((by-ay,ax-bx,0)).normalized()
        bow=.022*sin(pi*t)+.008*sin(4*pi*t)*sin(pi*z)
        return (ax+t*(bx-ax)+(bow+u)*d.x, ay+t*(by-ay)+(bow+u)*d.y,
                .036+z*((1-t)*h1+t*h2-.05*sin(pi*t)))
    skin(g,[[pt(i/16,j/6) for i in range(17)] for j in range(7)],['cream_felt','pale_felt']*8)
    braid(g,[pt(i/16,1) for i in range(17)],.017,'madder',7)
    for j in range(7):
        for sign in (-1,1): g.stick(pt(.02,(j+.12)/7,.006),pt(.073,(j+.48*sign+.28)/7,.006),.010,'stitch',n=5)
    for side in (-1,1):
        path=[pt(.5+.38*i/16*side,.53+.112*sin(i*pi/8)*side,.016) for i in range(17)]
        braid(g,path,.013,'madder')
    pole(g,ax,ay,h1+.09)


def archery_range(g):
    clipped(g,0,0,0,2.77,2.68,.03,'drysoil',.095)
    pavilion(g,-.77,-.38)
    enclosure=[(-1.34,-.49,.48),(-1.34,.50,.65),(-1.31,1.19,.86),(-.63,1.26,.92),
               (.07,1.27,.93),(.77,1.26,.92),(1.32,1.10,.77),(1.34,.29,.57),(1.34,-.48,.44)]
    for a,b in zip(enclosure,enclosure[1:]): windscreen(g,a[:2],b[:2],a[2],b[2])
    pole(g,*enclosure[-1])
    for x in (-.70,0,.70):
        training_target(g,x,.918,.385,.218)
        for i in range(2): hay(g,x-.14+i*.28,1.05,.031,.275,.22,.145,0)
    for x,s in ((-1.31,1),(1.31,-1)):
        pole(g,x,-1.28,.32)
        pole(g,x+s*.72,-1.28,.32)
        cordon(g,(x,-1.28),(x+s*.72,-1.28),.32,True)
        cordon(g,(x,-1.28),(x,-.48),.32,True)
    for i in range(3): tack_saddle(g,.96,-.50+i*.385,.411)
    tug(g,1.23,.69,1.13)
    for k in range(10):
        a=k*tau/10
        g.rings([[(1.23+r*cos(a)+w*cos(i*tau/8),.69+r*sin(a)+w*sin(i*tau/8),1.10-z)
                  for i in range(8)] for r,w,z in ((.02,.02,.01),(.042,.026,.09),(.062,.025,.21),(.09,.004,.43+.03*cos(k)))],
                'horse_ivory' if k%3 else 'horse_dark')


def remount(g,x,y):
    """Unarmoured steppe pony, keeping the anatomy of the troop horses at scenery scale."""
    mesh=UnitMesh('Bay remount')
    horse_body(mesh.brush('Withers'))
    horse_head(mesh.brush('Neck'))
    for s in (-1,1):
        for where in ('Front','Hind'): leg(mesh,s,where)
    part=Joinery()
    part.verts=[p*.69 for p in mesh.vertices]
    part.faces=mesh.faces
    part.materials=['fawn' if tag=='chestnut' else 'pelt' if tag in ('mane','sorrel','quill') else tag for tag in mesh.face_materials]
    for strand in range(6):
        a=strand*tau/6
        braid(part,[(.020*cos(a)+.008*j/6,(.35+.011*j)*.69,.37-.038*j+.006*cos(a)) for j in range(7)],.012,'pelt')
    place(g,part,x,y,.028,-pi*.41)


def tack_ger(g,x,y):
    r=.805; h=1.12
    tent=Joinery()
    ger(tent,0,0,r,h,True)
    place(g,tent,x,y,-.051)
    # Broad brocaded girth, with crossing gold cords embroidered over the faction blue.
    z0=.029+h*.436; z1=.029+h*.532
    spun(g,x,y,[(z0,r*1.015),(z0+.009,r*1.022),(z1-.009,r*1.023),(z1,r*1.013)],72,['gilding','team','gilding'])
    for j in range(22):
        for s in (-1,1):
            pts=[]
            for n in range(9):
                t=n/8; a=tau*(j+t)/22
                pts.append((x+r*1.025*cos(a),y+r*1.025*sin(a),(z0+z1)/2+s*(z1-z0)*.39*cos(t*pi)))
            braid(g,pts,.006,'gilding',5)
    yy=y-r
    for i in range(8):
        g.bevel_box(x+(i-3.5)*.046,yy-.002,.022,.045,.066,.551,'worn_oak' if i%3 else 'heart_oak',.004)
    for s in (-1,1):
        g.bevel_box(x+s*.203,yy-.015,.02,.044,.083,.575,'heart_oak',.008)
        pennon(g,x+s*.247,yy-.047,.601,.095,.417)
    g.bevel_box(x,yy-.007,.57,.53,.114,.043,'gilding',.010)
    braid(g,[(x+.039*cos(i*tau/19),yy-.044,.306+.039*sin(i*tau/19)) for i in range(20)],.005,'gilding')


def shed(g):
    for x in (.21,1.24):
        for y in (-.195,.455,1.105):
            z=.68 if x>1 else .98
            pole(g,x,y,z,.047)
            for d in (-1,1):
                if -.22 < y+.134*d <1.13:
                    g.stick((x,y,z-.21),(x,y+.13*d,z-.04),.035,'cedar')
    for x,h in ((.21,.95),(1.24,.65)):
        g.stick((x,-.28,h),(x,1.195,h),.082,'split_larch',n=9)
    for i in range(30):
        y=-.260+i*.049
        g.stick((.132,y,1.009),(1.35,y,.665+.010*cos(i)),.055,
                ('heart_oak','pale_oak','worn_oak')[i%3],.050,n=9)
    for y in (-.20,.46,1.09):
        g.stick((.19,y,.96),(1.25,y,.64),.075,'worn_oak',n=10)
    for j in range(9):
        y=.52+j*.067
        g.bevel_box(.26,y,.021,.055,.067,.75,'smoked_oak',.007)
    for j in range(3):
        hay(g,.94,-.11+j*.44,.03,.46,.37,.21,.09*j)
        hay(g,.74,-.05+j*.44,.21,.31,.27,.14,-.1)
    barrel(g,1.26,1.21,.015,.091,.249)


def tack_rug(g,x,y):
    # Knotted saddle blanket across the hitching rail, geometric embroidery and loose fringe.
    for side in (-1,1):
        def pt(u,v,lift=0):
            return (x+u*.239,y+side*(.042+.013*cos(4*pi*u)+lift),
                    .425-.252*v+.010*sin(pi*u))
        skin(g,[[pt(-1+i/12,j/6) for i in range(25)] for j in range(7)],['madder'])
        for t in (-1,1):
            braid(g,[pt(t*.92,v/10,.002) for v in range(11)],.008,'stitch')
        for i in (-1,0,1):
            for s in (1,.56):
                points=[pt(i*.55+a*.225*s,.49+b*.32*s,.004) for a,b in ((0,-1),(1,0),(0,1),(-1,0),(0,-1))]
                braid(g,points,.008,'team' if s<1 else 'ochredye')
        for i in range(22):
            a=pt(-.96+i*.092,1)
            g.stick(a,(a[0]+.004*cos(i),a[1],a[2]-.044-.008*cos(i)),.007,'stitch',.004,n=5)


def stable(g):
    clipped(g,0,0,0,2.79,2.72,.031,'drysoil',.095)
    tack_ger(g,-.37,.366)
    shed(g)
    remount(g,.42,-.67)
    trough_x,trough_y=.24,-1.043
    g.bevel_box(trough_x,trough_y,.031,.68,.234,.139,'heart_oak',.013)
    g.bevel_box(trough_x,trough_y,.164,.604,.170,.011,'water',.008)
    for s in (-1,1):
        g.bevel_box(trough_x,trough_y+s*.103,.164,.674,.031,.034,'pale_oak',.005)
    posts=[(-1.30,.99),(-1.30,.25),(-1.30,-.49),(-1.30,-1.26),(-.66,-1.26),(-.11,-1.26),
           (.52,-1.26),(1.30,-1.26),(1.30,-.53),(1.30,.16)]
    for i,(x,y) in enumerate(posts):
        pole(g,x,y,.441,.035)
        if i in (3,5): dragon(g,x,y,.448,.61,-pi/2)
        if i==len(posts)-1: continue
        xx,yy=posts[i+1]
        for row in (.16,.267,.365):
            g.stick((x,y,row),(xx,yy,row+.006*cos(i)),.035,'worn_oak',n=8)
        cordon(g,(x,y),(xx,yy),.426)
    tack_rug(g,-.95,-1.26)
    for x,y,h in ((-1.25,-.14,1.045),(1.29,-.55,1.01)):
        tug(g,x,y,h)
        pennon(g,x+.044,y-.036,h-.055,.14,.239)
        end=(-.35+(.59 if x>0 else -.59),.07)
        pts=[(x+(end[0]-x)*i/14,y+(end[1]-y)*i/14,h-.07-.06*sin(i*pi/14)) for i in range(15)]
        braid(g,pts,.009,'stitch')
        for j in (3,7,11):
            a,b=pts[j-1],pts[j+1]
            g.solid([a,b,(pts[j][0],pts[j][1],pts[j][2]-.057)],[(0,1,2)],'team')
