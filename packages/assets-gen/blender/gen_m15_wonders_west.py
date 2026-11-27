"""M15 imperial wonders. Geometry is authored directly in logical tiles."""
import sys
from math import cos, pi, sin, tau
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from building_craft import Joinery, palette
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from m9c_eco_helpers import ridge_roof
import gen_m10_wonder as gothic
from m15_wonder_west_parts import COLORS as CIV_COLORS, byzantine, ironforge, crest_banner, collect_standards, wind_bones
from royal_masonry import clipped, place, spun

NORDIC_COLORS = {
    'tar': ('493833', 'bark'), 'pitch': ('42444b', 'shingle'), 'rain': ('505059', 'shingle'),
    'smoke': ('5f5b5a', 'shingle'), 'split': ('70675f', 'shingle'), 'fir': ('987149', 'wood'),
    'carving': ('b9854f', 'wood'), 'heart': ('714d38', 'wood'), 'bonepin': ('d8b885', 'endgrain'),
    'frost': ('99a3a1', 'granite'), 'rune': ('627275', 'granite'), 'snowcut': ('b6b7a8', 'stone'),
    'nordbrass': ('c39658', 'gilt_bronze'), 'patina': ('53625f', 'cast_iron'),
    'brass': ('c99e60', 'gilt_bronze'), 'emberwood': ('c45b2a', 'wood'),
}

def stave_roof(g, z, base, crown, rise):
    """Four roof planes with lapped, individually scalloped tarred pine shakes."""
    a,b = base
    c,d = crown
    def ring(x,y,h):
        return [(-x,-y,h),(x,-y,h),(x,y,h),(-x,y,h)]
    low, high = ring(a,b,z), ring(c,d,z+rise)
    g.rings([ring(a,b,z-.10),low,high], 'pitch')
    for i in range(4):
        j=(i+1)%4
        start,end,top,tip=low[i],low[j],high[i],high[j]
        eave=((end[0]-start[0])**2+(end[1]-start[1])**2)**.5
        if abs(c-a)<.001 and i%2 or abs(d-b)<.001 and i%2==0:
            continue
        n=max(3,round(eave/.191))
        rows=max(4,round(rise/.15))
        def point(u,t,h):
            return tuple((start[k]*(1-u)+end[k]*u)*(1-t)+(top[k]*(1-u)+tip[k]*u)*t
                         +(h if k==2 else 0) for k in range(3))
        for row in range(rows):
            t=row/rows
            cuts=[0]+[(col+(row%2)*.5)/n for col in range(0 if row%2 else 1,n)]+[1]
            for col,(u,v) in enumerate(zip(cuts,cuts[1:])):
                m=(u+v)*.5
                lip=.016 if t else .009
                verts=[point(u+.0006,t+1/rows,.006),point(v-.0006,t+1/rows,.006),
                       point(v-.0006,t+.014,.027),point(m,t-lip,.032),point(u+.0006,t+.014,.027)]
                verts += [(*p[:2],p[2]-.023) for p in verts[2:]]
                grain=(col*17+row*13+i*7+col*row*5)%23
                mat='pitch' if grain<8 else 'rain' if grain<16 else 'smoke' if grain<21 else 'split'
                g.solid(verts,[(0,1,2,3,4),(2,5,6,3),(3,6,7,4),(0,4,7),(1,5,2)],mat)
        g.stick(start,end,.092,'fir',n=6)
        g.stick(start,top,.074,'carving',n=6)

def serpent(g,y,z,facing,scale):
    """A rising carved keel sweeps into an open-jawed Scandinavian dragon."""
    def pt(u,h,side=0): return (side*scale,y+facing*u*scale,z+h*scale)
    seq=[(-.56,-.16,.16),(-.26,-.08,.26),(.03,.02,.28),(.22,.16,.24),(.30,.36,.19),
         (.26,.53,.17),(.32,.70,.18),(.51,.77,.23),(.73,.72,.16),(.80,.76,.10)]
    g.rings([[pt(u+.45*w*cos(tau*j/8),h+.5*w*cos(tau*j/8),w*.56*sin(tau*j/8))
              for j in range(8)] for u,h,w in seq], 'carving')
    for sign in (-1,1):
        for (u,h,w),(v,k,r) in zip(seq[1:7],seq[2:8]):
            g.stick(pt(u,h,w*.50*sign),pt(v,k,r*.50*sign),.033*scale,'nordbrass',n=5)
        g.stick(pt(.40,.77,.05*sign),pt(.24,1.03,.14*sign),.092*scale,'carving',.012*scale,6)
        g.stick(pt(.51,.79,.106*sign),pt(.53,.79,.13*sign),.062*scale,'bonepin',n=8)
    g.stick(pt(.43,.69),pt(.60,.59),.108*scale,'heart',n=7)
    g.stick(pt(.60,.59),pt(.77,.62),.087*scale,'carving',.045*scale,7)
    g.stick(pt(.72,.71),pt(.70,.65),.031*scale,'bonepin',.006*scale,5)
    for u,h in ((-.05,.08),(.15,.20),(.23,.39),(.21,.54)):
        g.stick(pt(u,h),pt(u-.14,h+.14),.077*scale,'fir',.01*scale,5)

def ring_shield(g,x,z,r):
    def circ(y,rad): return [(x+rad*cos(tau*i/20),y,z+rad*sin(tau*i/20)) for i in range(20)]
    g.rings([circ(-.10,r*.96),circ(-.135,r),circ(-.15,r*.96)],'nordbrass')
    for i in range(8):
        a,b=tau*i/8,tau*(i+1)/8
        arc=[(x+r*.91*cos(a+(b-a)*j/3),z+r*.91*sin(a+(b-a)*j/3)) for j in range(4)]
        g.front([(x,z)]+arc,-.158,.012,'team')
        g.stick((x+.25*r*cos(a),-.171,z+.25*r*sin(a)),(x+.86*r*cos(a),-.171,z+.86*r*sin(a)),.010,'heart')
        pinx,pinz=x+.86*r*cos(a),z+.86*r*sin(a)
        g.stick((pinx,-.161,pinz),(pinx,-.184,pinz),.034,'nordbrass',.021,n=8)
    g.rings([circ(-.163,r*.28),circ(-.19,r*.25),circ(-.213,r*.12)],'patina')

def rune_stone(g,x,y,phase):
    stone=Joinery()
    outline=[(-.38,-.21),(.16,-.23),(.40,-.12),(.33,.19),(-.19,.22),(-.39,.12)]
    stone.rings([[(u*s+dx,v*s,h+(j%3)*jitter) for j,(u,v) in enumerate(outline)]
                 for h,s,dx,jitter in ((.09,1.17,0,.012),(.38,1.03,0,.018),(1.32,.83,.04,.065),
                                        (1.63,.47,.02,.070),(1.82,.15,-.04,.027))], 'rune')
    for level,count in ((.52,2),(.99,3)):
        for k in range(count):
            u=(k-(count-1)/2)*.155
            front=-.235 if level<.9 else -.204
            for a,b in [((u,level),(u,level+.32)),((u,level+.12),(u+.08,level+.23)),
                        ((u,level+.22),(u-.064,level+.30))]:
                stone.stick((a[0],front,a[1]),(b[0],front,b[1]),.031,'amber',n=5)
    place(g,stone,x,y,0,phase)

def stave_portal(g):
    """Carved entrance gable with stepped jambs and a tree-of-life double door."""
    porch=Joinery()
    fy=-2.84
    porch.front([(-.79,.41),(.79,.41),(.79,1.84),(0,2.71),(-.79,1.84)],fy,.94,'tar')
    porch.front([(-.52,.42),(.52,.42),(.52,1.54),(.42,1.75),(0,1.95),(-.42,1.75),(-.52,1.54)],fy-.016,.023,'emberwood')
    for sign in (-1,1):
        for j in range(4):
            x=sign*(j+.5)*.13
            porch.box(x,fy-.029,.43,.010,.016,1.45-abs(x)*.58,'heart')
        porch.stick((sign*.028,fy-.053,.60),(sign*.028,fy-.053,1.86),.040,'nordbrass',n=6)
        for j in range(3):
            h=1.02+j*.23
            porch.stick((sign*.03,fy-.052,h),(sign*(.39-j*.060),fy-.052,h+.23),.031,'nordbrass',n=6)
        x=sign*.655
        porch.bevel_box(x,fy-.033,.39,.22,.20,.25,'frost')
        porch.box(x,fy-.052,.63,.17,.15,1.17,'carving')
        for j in range(4):
            h=.71+j*.22
            for a,b in [((x-.062,h),(x+.062,h+.095)),((x+.062,h+.095),(x-.062,h+.196))]:
                porch.stick((a[0],fy-.142,a[1]),(b[0],fy-.142,b[1]),.025,'nordbrass')
        porch.stick((x,fy-.058,1.82),(0,fy-.058,2.33),.13,'carving',n=6)
        porch.stick((sign*.99,fy-.11,1.82),(0,fy-.11,2.88),.14,'carving',n=6)
        for strand in (-1,1):
            braid=[(sign*(.96-.92*t/48),fy-.176+strand*.014*cos(t*pi/6),
                    1.84+1.01*t/48+strand*.038*sin(t*pi/6)) for t in range(49)]
            for a,b in zip(braid,braid[1:]): porch.stick(a,b,.029,'nordbrass' if strand==1 else 'bonepin',n=6)
    roof=Joinery()
    stave_roof(roof,1.84,(1.03,.73),(.015,.70),1.04)
    place(porch,roof,0,fy+.59)
    place(g,porch,0,0)

def nordic(g):
    clipped(g,0,0,0,6.92,6.92,.11,'rune',.46)
    clipped(g,0,.16,.105,5.66,5.64,.24,'frost',.18)
    for i in range(6):
        for j in range(5):
            g.bevel_box((j-2)*.45,-3.30+i*.16,.10,.443,.178,.05+i*.054,'snowcut' if (i+j)%5==0 else 'frost')
    g.bevel_box(0,.07,.33,4.22,4.36,1.34,'tar',.10)
    # Shielded galleries wrap all four walls; front bays frame the processional door.
    for turn in range(4):
        part=Joinery()
        for i in range(-5,6):
            x=i*.445
            if turn==0 and abs(i)<=1: continue
            part.stick((x,0,.34),(x,0,1.72),.13,'heart',n=8)
            for direction in (-1,1):
                part.stick((x,0,1.24),(x+direction*.22,0,1.56),.073,'carving',n=5)
            for k in (0,1):
                part.bevel_box(x+(.035 if k==1 else 0),-.02,.30+k*.157,.437,.22,.156,'frost' if (i+k)%4 else 'snowcut')
            part.box(x,-.048,.63,.43,.12,.53,'tar')
            ring_shield(part,x,.93,.211)
            part.pillar(x,0,.36,.11,.086,.12,'frost',8)
        if turn==0:
            for x in (-1.55,1.55): crest_banner(part,x,-.13,1.59,.37,.64)
        angle=turn*pi/2
        place(g,part,2.34*sin(angle),.05-2.34*cos(angle),0,angle)
    stave_portal(g)
    tiers=[(1.58,(2.66,2.69),(1.75,1.93),.78),(2.65,(2.08,2.25),(1.12,1.42),.96),
           (3.94,(1.46,1.72),(.57,.90),.72),(5.30,(.86,1.17),(.014,1.16),.91)]
    # Gabled timber fronts project through the sloping roofs, exposing the carved staves.
    for y,z,w,h in ((-2.37,2.30,.66,1.25),(-1.76,3.70,.47,1.11)):
        g.front([(-w,z),(w,z),(w,z+h*.51),(0,z+h),(-w,z+h*.51)],y,.79,'heart')
        for side in (-1,1):
            x=side*w
            g.stick((x,y-.045,z),(x,y-.045,z+h*.51),.085,'carving',n=6)
            g.stick((x*1.12,y-.073,z+h*.48),(0,y-.073,z+h+.06),.10,'carving',n=6)
            g.stick((x*.94,y-.052,z+.07),(0,y-.052,z+h*.52),.075,'fir',n=6)
        crest_banner(g,0,y-.066,z+h*.69,w*.66,h*.48)
    for i,(base,span,top,rise) in enumerate(tiers):
        stave_roof(g,base,span,top,rise)
        if i<3:
            collar=tiers[i+1][0]-(base+rise)
            g.box(0,0,base+rise-.015,top[0]*2,top[1]*2,collar+.02,'tar')
            for sign in (-1,1):
                for j in range(-3,4):
                    yy=j*top[1]*.25
                    g.box(sign*(top[0]+.006),yy,base+rise+.028,.019,.12,.18,'amber')
                    g.stick((sign*(top[0]+.015),yy,base+rise+.022),
                            (sign*(top[0]+.015),yy,base+rise+.232),.028,'heart')
                g.stick((-top[0],sign*top[1],base+rise+.20),(top[0],sign*top[1],base+rise+.20),.085,'fir')
                for k in (-1,1):
                    x=k*(top[0]-.045)
                    g.stick((x,sign*top[1],base+rise),(x,sign*top[1],base+rise+collar),.09,'carving',n=8)
                    for strand in (-1,1):
                        rope=[(x+.051*cos(j*pi/8+strand*pi/2),sign*top[1]+.051*sin(j*pi/8+strand*pi/2),
                               base+rise+collar*j/24) for j in range(25)]
                        g.rings([[(px+.013*cos(a*tau/6),py+.013*sin(a*tau/6),pz) for a in range(6)]
                                 for px,py,pz in rope],'nordbrass' if strand==1 else 'bonepin')
                if i==2:
                    banner=Joinery()
                    crest_banner(banner,0,-.06,base+rise+collar-.012,.38,.55)
                    place(g,banner,0,sign*top[1],0,pi if sign>0 else 0)
        for facing in (-1,1):
            if i<3:
                for x in (-1,1):
                    edge=Joinery()
                    serpent(edge,0,0,facing,.39+i*.055)
                    place(g,edge,x*(span[0]-.11),facing*(span[1]-.09),base+.015)
            else:
                serpent(g,facing*1.105,base+rise,facing,.91)
                for edge in (-1,1):
                    g.stick((edge*.83,facing*1.17,base),(0,facing*1.17,base+rise),.10,'carving',n=6)
    for sign in (-1,1):
        for rear in (-1,1):
            rune_stone(g,sign*2.86,rear*2.80,sign*(.27 if rear<0 else 2.72))
        x,y=sign*1.60,-2.95
        g.pillar(x,y,.11,.27,.20,.18,'frost',8)
        g.pillar(x,y,.29,.17,.11,.53,'patina',8)
        g.pillar(x,y,.82,.12,.29,.19,'nordbrass',10)
        for side in (-1,1):
            # Wolf ears and long muzzles project beyond the rim.
            g.stick((x+side*.17,y,.94),(x+side*.35,y,1.14),.15,'patina',.075,6)
            g.stick((x+side*.24,y,1.03),(x+side*.23,y,1.22),.083,'nordbrass',.012,5)
        for j in range(5):
            a=tau*j/5
            g.stick((x+.068*cos(a),y+.068*sin(a),1.0),
                    (x+.13*cos(a+.48),y+.13*sin(a+.48),1.26+.09*(j%3)),.13,'amber',.009,6)


WEST_COLORS = dict(gothic.COLORS, brass=('dfae57', 'gilt_bronze'),
                   slateblue=('405775','shingle'), shale=('50637d','shingle'), roof_blue=('4a607a','shingle'),
                   oak=('7a643e','wood'), dark=('403e41','wood'), lead=('657386','steel'),
                   garden=('64734e','earth'), lichen=('8a965f','leaf'),
                   sapphire=('365d87', 'glazed_tile'), garnet=('bd5941', 'glazed_tile'),
                   topaz=('fff1bd', 'amber'), vestment=('c5b89e', 'marble'),
                   honey=('ebb961', 'gilt_bronze'), leafgold=('e5a93c', 'gilt_bronze'))

def crossing(g):
    y, angle = .40, pi / 8
    spun(g, 0, y, [(1.84,.72),(2.38,.72),(2.42,.78),(2.50,.76),
                   (2.55,.66),(2.91,.66),(2.95,.70),(3.04,.70),(3.08,.58)],
         8, ['ashlar','bone','ivory','peacock','ivory','bone','portico','bone'], angle)
    for i in range(8):
        a = i*tau/8
        part = Joinery()
        for x in (-.116,.116):
            gothic.window(part, x, -.003, 2.58, .175, .31)
        place(g, part, .66*cos(angle)*sin(a), y-.66*cos(angle)*cos(a), 0, a)
    # Tapered open belfry. The two interlocking lancets in each face keep
    # actual sky visible through the spire from a moving game camera.
    rings = [(3.08,.54),(3.47,.42),(3.85,.30),(4.18,.21),(4.48,.095),(4.70,.025)]
    def point(a, r, z):
        return (r*cos(a), y+r*sin(a), z)
    for i in range(8):
        a, b = angle+i*tau/8, angle+(i+1)*tau/8
        for j, ((z,r),(top,rt)) in enumerate(zip(rings,rings[1:])):
            thickness = .055-.007*j
            left, right = point(a,r,z), point(b,r,z)
            g.stick(left, point(a,rt,top), thickness, 'honey', thickness*.82, n=6)
            g.stick(left, right, thickness*.68, 'ivory', n=5)
            mid = point((a+b)/2, (r*.24+rt*.76)*cos(pi/8), z+(top-z)*.76)
            g.stick(left, mid, thickness*.52, 'bone', n=5)
            g.stick(right, mid, thickness*.52, 'bone', n=5)
        x, py, _ = point(a,.56,3.0)
        gothic.needle(g, x, py, 3.01, .052, .38)
    spun(g, 0, y, [(4.65,.035),(4.71,.055),(4.76,.025),(4.82,.015)], 10,
         ['oldgold','honey','leafgold'])
    g.stick((0,y,4.75),(0,y,4.97),.024,'honey',n=6)
    g.stick((-.07,y,4.89),(.07,y,4.89),.023,'honey',n=6)

def saint_niche(g, x, y, z, size, yaw=0):
    panel = Joinery()
    gothic.arch(panel,0,0,0,.095,.27,.14,.034,.095,'ivory',True)
    panel.front([(-.09,.025),(.09,.025),(.09,.27),(0,.37),(-.09,.27)],.060,.024,'recess')
    clipped(panel,0,-.012,0,.25,.20,.034,'bone',.023)
    # Draped shoulders, a hooded head and folded hands beneath a projecting canopy.
    spun(panel,0,-.017,[(.034,.069),(.058,.074),(.19,.046),(.224,.060),(.246,.035)],
         9,['ivory','vestment','ivory','bone'])
    spun(panel,0,-.030,[(.241,.022),(.254,.035),(.285,.038),(.306,.021)],
         8,['bone','pale','ivory'])
    for s in (-1,1):
        panel.stick((s*.042,-.04,.219),(s*.009,-.067,.177),.029,'bone',.023,n=5)
    panel.front([(-.106,.33),(0,.46),(.106,.33)],-.018,.076,'ivory')
    gothic.rose(panel,0,-.024,.367,.041)
    gothic.needle(panel,0,.018,.438,.052,.12)
    for p in panel.verts:
        p *= size
    place(g,panel,x,y,z,yaw)

def cathedral_finish(g):
    ridge_roof(g,0,0,1.85,1.69,3.12,.845,'slate')
    for side in (-1,1):
        for y in (-1.38,-.92,-.49,.58,.94,1.27):
            # Crocketed gables break the skyline along the outer buttress piers.
            gothic.needle(g,side*1.54,y,1.83,.073,.46)
            for s in (-1,1):
                g.stick((side*1.54,y+s*.055,1.95),(side*1.54,y+s*.085,2.02),
                        .026,'bone',.012,n=5)
        cx,cy=side*1.05,-1.38
        for dx in (-.335,.335):
            for dy in (-.328,.328):
                for z,w,h in ((.30,.159,1.22),(1.54,.132,.72),(2.26,.102,.74)):
                    clipped(g,cx+dx,cy+dy,z,w,w,h,'ivory',.024)
                    clipped(g,cx+dx,cy+dy,z+h-.04,w+.046,w+.046,.055,'bone',.027)
                gothic.needle(g,cx+dx,cy+dy,3.00,.106,.55)
    for j in range(34):
        y = -1.51+j*.091
        g.stick((0,y,2.70),(0,y,2.758+.024*(j%2)),.017,'honey',.008,n=5)
    for side in (-1,1):
        for j in range(12):
            y=-2.095+j*.371
            x=side*2.19
            g.box(x,y,.291,.19,.358,.012,'garden')
            g.box(x+side*.112,y,.291,.034,.366,.036,'dado')

def western(g):
    gothic.foundation(g)
    gothic.nave(g)
    gothic.wings(g)
    for side in (-1,1):
        tower = Joinery()
        gothic.bell_tower(tower,0,0)
        for p in tower.verts:
            p.x *= 1.80
            p.y *= 1.75
            p.z = .29+(p.z-.29)*1.13
        x, y = side*1.05, -1.38
        place(g,tower,x,y)
        crest_banner(g,x,y-.412,2.17,.43,.86)
        for dx in (-.245,.245):
            saint_niche(g,x+dx,y-.43,.57,1.18)
        for by in (-.49,.58,1.27):
            gothic.buttress(g,side,by)
        for by in (-.89,.92):
            crest = Joinery()
            crest_banner(crest,0,0,1.42,.28,.59)
            place(g,crest,side*1.88,by,0,side*pi/2)
        for by in (-.92,-.46,.45,.92):
            saint_niche(g,side*1.465,by,.56,.92,side*pi/2)
        for by in (-.91,-.44,.49,.98,1.39):
            # Tall exterior struts span the cloister and land on carved processional piers.
            flyer = Joinery()
            gothic.buttress(flyer,side,0)
            for p in flyer.verts:
                p.x = side*.87+(p.x-side*.727)*1.48
                p.z = .29+(p.z-.29)*1.18
            place(g,flyer,0,by)
            saint_niche(g,side*2.10,by,.38,1.18,side*pi/2)
            for off in (-.076,.076):
                spun(g,side*2.095,by+off,[(.30,.048),(.38,.058),(.44,.038),(1.48,.032),
                     (1.54,.058),(1.60,.045)],8,['bone','ivory','ivory','pale','bone'])
        for turn in range(4):
            panel = Joinery()
            for j in (-1,0,1):
                saint_niche(panel,j*.19,0,0,.82)
            gothic.arch(panel,0,0,.83,.289,.84,.31,.039,.08,'bone',True)
            for j in (-1,1):
                gothic.arch(panel,j*.145,-.009,.83,.126,.84,.17,.021,.047,'pale')
            gothic.rose(panel,0,-.044,1.045,.067)
            a = turn*pi/2
            place(g,panel,x+.39*sin(a),y-.39*cos(a),2.18,a)
    # An apsidal chevet with radiating, pitched polygonal chapels steps down
    # from the east end. These bays give the rear a distinct processional profile.
    for j in range(5):
        a = (j-2)*pi/5
        x, y = .81*sin(a),1.38+.46*cos(a)
        spun(g,x,y,[(.29,.34),(.34,.36),(1.08,.36),(1.12,.39),(1.18,.40),(1.54,.065)],
             8,['bone','ashlar','bone','ivory','peacock'],pi/8)
        for k in (-1,0,1):
            yaw = pi-a+k*pi/4
            bay = Joinery()
            gothic.window(bay,0,-.005,.47,.19,.53)
            place(g,bay,x+.36*cos(pi/8)*sin(yaw),y-.36*cos(pi/8)*cos(yaw),0,yaw)
        gothic.needle(g,x,y,1.53,.041,.19)
    cathedral_finish(g)
    crossing(g)
    for i in range(12):
        a = i*tau/12
        def glass_point(t, radius):
            return (radius*cos(t),1.726+radius*sin(t))
        gothic.glass(g,[glass_point(a,.150),glass_point(a-.073,.24),
                        glass_point(a,.32),glass_point(a+.073,.24)],-1.681,'topaz')
    for p in g.verts:
        p.x *= 6.92/4.72
        p.y *= 6.92/4.72
        p.z *= 1.70


MONUMENTS = (
    ('wonder_west_europe_imperial', western, WEST_COLORS),
    ('wonder_nordic_viking_imperial', nordic, NORDIC_COLORS),
    ('wonder_byzantine_med_imperial', byzantine, CIV_COLORS),
    ('wonder_ironforge_guild_imperial', ironforge, CIV_COLORS),
)

def breeze(model, patches):
    """Only the embroidered fabric is skinned. The entire stone structure stays static."""
    import bpy
    import bmesh
    rig = wind_bones(model, patches)
    # Peel the banners off the static mesh while preserving UVs, weights and shared atlas.
    bpy.ops.object.select_all(action='DESELECT')
    model.select_set(True)
    bpy.context.view_layer.objects.active = model
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(model.data)
    bm.verts.ensure_lookup_table()
    for patch in patches:
        for j in patch:
            bm.verts[j].select_set(True)
    bm.select_flush(True)
    bmesh.update_edit_mesh(model.data)
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    cloth = next(obj for obj in bpy.context.selected_objects if obj != model)
    cloth.name = 'Woven standards'
    cloth.parent = rig
    skin = cloth.modifiers.new('Soft woven hems','ARMATURE')
    skin.object = rig
    model.vertex_groups.clear()
    for i in range(len(patches)):
        hem = rig.pose.bones[f'Hem.{i:02}']
        hem.rotation_mode = 'XYZ'
        for frame in (1,13,25,37,49,61,73,85,97):
            phase = (frame-1)*tau/96 + i*.67
            hem.rotation_euler = (.116*sin(phase),.062*cos(phase),.081*sin(phase+.73))
            hem.keyframe_insert(data_path='rotation_euler', frame=frame)
    rig.animation_data.action.name = 'idle'
    bpy.context.scene.frame_end = 97
    bpy.context.scene.frame_set(1)

def export_monument(directory, name, draw, paints):
    reset_scene()
    g = Joinery()
    draw(g)
    patches = collect_standards(g)
    paints = {**paints, 'amber': ('ffdf9b','amber'), 'team': ('ffffff','team')}
    pigments = palette({key: color for key,(color,_) in paints.items()})
    model = g.object(name, pigments, ao=True)
    profiles = [paints[key][1] for key in g.materials]
    make_pbr_material('MAT_AMBER_WINDOW', (.64,.19,.024,1), roughness=.46,
                      emission_color=(1,.21,.026,1), emission_strength=1.05)
    finish_pbr(model, profiles, texture_size=2048)
    breeze(model, patches)
    export_glb(str(directory / (name + '.glb')), export_yup=True,
               export_tangents=True, export_vertex_color='ACTIVE', export_animation_mode='ACTIONS')


if __name__ == '__main__':
    directory, only = generator_args(default_directory=Path(__file__).resolve().parents[2]
                                     / 'client/public/assets/models/buildings')
    for recipe in selected_assets(MONUMENTS, only):
        export_monument(directory, *recipe)
