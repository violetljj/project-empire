"""Map dressing and villager loads from the M9B environment concept boards."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mathutils import Vector
from building_craft import Joinery, palette
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr


# Bridge and scaffold

TIMBER_PAINT = {
    'heart': ('775037','wood'), 'adze': ('986945','wood'), 'honey': ('b48353','wood'),
    'bleached': ('b59471','wood'), 'footboard': ('a38364','wood'), 'rim': ('ca9e68','wood'),
    'sawn': ('c29969','endgrain'),
    'grey': ('938b77','granite'), 'buff': ('ada28a','stone'), 'ochre': ('998876','stone'),
    'ironwork': ('55524a','armour'), 'bronze': ('bc8747','bronze'), 'lamp': ('ffd476','amber'),
    'hemp': ('bd9b65','rope'), 'cord': ('977447','rope'),
}


def timber_course(g, x, y, z, width, depth, height, tag, chip=.018):
    """Short dressed stone course, with irregular arrises and a light-catching lip."""
    a,b = width/2,depth/2
    corners = [(-a+chip,-b),(a,-b),(a,b-chip),(a-chip,b),(-a,b),(-a,-b+chip)]
    levels = ((1,0),(.96,height)) if height>.08 else ((.98,0),(1,height*.77),(.91,height))
    rings = [[(x+u*t,y+v*t,z+h) for u,v in corners]
             for t,h in levels]
    g.rings(rings,tag)


def timber_chain(g, points, width, tint, sides=5):
    """Continuous rounded hemp or iron strand, with a cross section normal to its path."""
    pts = [Vector(p) for p in points]
    rings = []
    for i,p in enumerate(pts):
        direction = (pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        u = direction.cross(Vector((0,1,0)) if abs(direction.y)<.92 else Vector((0,0,1))).normalized()
        v = direction.cross(u)
        rings.append([p+width*(u*cos(a*tau/sides)+v*sin(a*tau/sides)) for a in range(sides)])
    # Oriented strip winding is stable even for a hook or a hollow circular bail.
    from gen_landscape import surface
    indices = [(i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j)
               for i in range(len(rings)-1) for j in range(sides)]
    surface(g,[v for ring in rings for v in ring],indices,[tint]*len(indices))


def bridge_lamp(g, x, y, z):
    from gen_wave6_world_props import turning
    turning(g,x,y,[(z,.053,'ironwork'),(z+.011,.060,'bronze'),(z+.026,.043,'ironwork'),
                   (z+.116,.055,'lamp'),(z+.120,.070,'bronze'),(z+.133,.067,'ironwork'),
                   (z+.167,.023,'ironwork'),(z+.174,.015,'bronze')],4,pi/4)
    for a in range(4):
        dx,dy=cos(pi/4+a*pi/2),sin(pi/4+a*pi/2)
        g.stick((x+dx*.043,y+dy*.043,z+.020),(x+dx*.055,y+dy*.055,z+.120),.010,'ironwork')
    loop=[(x+.014*sin(i*tau/6),y,z+.183-.013*cos(i*tau/6)) for i in range(7)]
    timber_chain(g,loop,.0037,'bronze',3)


def bridge(g):
    from gen_landscape import surface
    def deck(y):
        return .185+.187*(1-(y/.98)**2)
    rng=Random(623)
    # Two bent laminations follow the deck with a deeper haunch at each stone bearing.
    stations=[(j-5)*.176 for j in range(11)]
    for x in (-.354,.354):
        rings=[]
        for y in stations:
            height=.067+.115*(abs(y)/.88)**3
            z=deck(y)-.018
            rings.append([(x+dx,y,z-height*(1-t)) for dx,t in
                          ((-.052,0),(-.052,.43),(-.052,1),(.052,1),(.052,.43),(.052,0))])
        faces=[tuple(reversed(range(6)))]
        pigments=['sawn']
        for j in range(len(stations)-1):
            for i,tag in enumerate(('heart','adze','honey','adze','heart','heart')):
                k=(i+1)%6
                faces.append((6*j+i,6*j+k,6*j+6+k,6*j+6+i))
                pigments.append(tag)
        faces.append(tuple(range(len(rings)*6-6,len(rings)*6)))
        surface(g,[p for ring in rings for p in ring],faces,pigments+['sawn'])
    for y in (-.80,-.40,0,.40,.80):
        g.box(0,y,deck(y)-.061,.82,.050,.048,'heart')
    for i in range(19):
        y0,y1=(i/19-.5)*1.93+.0015,((i+1)/19-.5)*1.93-.0015
        x0,x1=-.406-rng.uniform(0,.011),.406+rng.uniform(0,.011)
        loops=[[(x0,y,z-.027),(x1,y,z-.027),(x1,y,z),(x0,y,z)] for y,z in ((y0,deck(y0)),(y1,deck(y1)))]
        dye=('footboard','honey','bleached','footboard','adze')[i%5]
        g.rings(loops,[dye,'heart','sawn',dye,'sawn',dye])
    for sign in (-1,1):
        x=sign*.38
        rail=[-.84,-.56,-.28,0,.28,.56,.84]
        for i,(a,b) in enumerate(zip(rail,rail[1:])):
            for dz,width,mat in ((.239,.041,'honey'),(.068,.032,'adze')):
                g.stick((x,a,deck(a)+dz),(x,b,deck(b)+dz),width,mat)
            za,zb=(.074,.232) if i%2==0 else (.232,.074)
            g.stick((x,a,deck(a)+za),(x,b,deck(b)+zb),.034,'adze')
        for y in rail[1:-1]:
            g.box(x,y,deck(y)-.068,.057,.050,.318,'honey')
            for z in (deck(y)-.030,deck(y)+.223):
                pin=[(x+sign*.029,y+.009*cos(a*tau/5),z+sign*.009*sin(a*tau/5)) for a in range(5)]
                surface(g,pin,[(0,1,2,3,4)],['bronze'])
        for end in (-1,1):
            y=end*.872
            # Offset individual headers against a dark rubble core.
            for row in range(2):
                for half in (-1,1):
                    xx=x+(half*.059 if row==0 else 0)
                    yy=y+(half*.060 if row==1 else 0)
                    timber_course(g,xx,yy,row*.085,.114 if row==0 else .213,
                                  .217 if row==0 else .114,.086,'grey' if half<0 else 'ochre')
            timber_course(g,x,y,.170,.203,.201,.045,'buff')
            timber_course(g,x,y,.207,.134,.132,.214,'grey',.017)
            timber_course(g,x,y,.416,.170,.173,.045,'buff')
            bridge_lamp(g,x,y,.461)


def scaffold(g):
    from gen_landscape import chamfer_path
    def post_binding(x,y,z,r):
        corners=chamfer_path(x,y,r,r,.016)
        for j,tint in enumerate(('cord','hemp')):
            g.rings([[(a,b,z+dz+.047*(b-y)) for a,b in corners]
                     for dz in (j*.017,.015+j*.017)],tint)
    for i,(x,y) in enumerate(((-.66,-.64),(.65,-.64),(.65,.64),(-.66,.64))):
        top=(1.00,1.06,.99,1.04)[i]
        corners=chamfer_path(x,y,.106,.108,.011)
        g.rings([[(x+(a-x)*s,y+(b-y)*s,z) for a,b in corners]
                 for s,z in ((1.07,0),(1,.55),(.94,top))],
                ['heart']+['adze','heart','honey','adze']*4+['sawn'])
        for z in (.105,.649,.903):
            post_binding(x,y,z,.117)
    # Perimeter ledgers carry staggered gangboards and alternating knee braces.
    for side in range(4):
        def sidepoint(u,v,z):
            return ((u,-v,z),(v,u,z),(-u,v,z),(-v,-u,z))[side]
        for level,width in ((.129,.052),(.633,.083)):
            g.stick(sidepoint(-.70,.64,level),sidepoint(.70,.64,level),width,'adze')
        for flip in (-1,1):
            g.stick(sidepoint(flip*.635,.637,.171),sidepoint(flip*.092,.637,.612),.053,'heart')
        for lane in range(2):
            inner,outer=.473+lane*.101,.570+lane*.101
            cuts=[-1,-.35,.25,1] if lane==0 else [-1,-.15,.57,1]
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                outline=[sidepoint(t*v,v,0)[:2] for t,v in
                         ((a+.004,inner),(b-.004,inner),(b-.004,outer),(a+.004,outer))]
                g.horizontal(outline,.674,.040,('honey','footboard','bleached')[(j+side+lane)%3])
        if side!=0:
            g.stick(sidepoint(-.63,.65,.94),sidepoint(.64,.65,.94),.040,'honey',n=5)
    # Two front rail sections leave a real landing at the ladder head.
    for a,b in ((-.63,-.34),(.011,.63)):
        g.stick((a,-.65,.94),(b,-.65,.94),.041,'honey',n=5)
        x=b if a<-.5 else a
        g.stick((x,-.65,.70),(x,-.65,.96),.045,'adze')
    for x in (-.30,-.043):
        g.stick((x,-.903,.018),(x,-.598,.782),.045,'adze')
    for i in range(6):
        z=.082+i*.121
        y=-.903+(z-.018)*.399
        g.stick((-.324,y,z),(-.024,y,z),.034,'rim',n=5)
        for x in (-.30,-.043):
            g.stick((x-.018,y-.021,z+.018),(x+.017,y-.021,z-.014),.012,'hemp')
    # Square gantry with a hanging sheave and a belayed slack return around its rim.
    x,y=-.08,.63
    g.box(x,y,.624,.092,.101,.865,'adze')
    g.stick((x-.115,y,1.475),(x+.505,y,1.475),.092,'heart')
    g.stick((x,y,1.183),(x+.267,y,1.435),.063,'honey')
    for z in (.696,1.370):
        post_binding(x,y,z,.104)
    hx=x+.434
    g.stick((hx,y,1.478),(hx,y,1.339),.023,'hemp',n=5)
    for off,r,tag in ((-.024,.074,'honey'),(0,.061,'cord'),(.024,.074,'honey')):
        g.stick((hx,y+off-.009,1.307),(hx,y+off+.009,1.307),r*2,tag,n=12)
    for off in (-.040,.040):
        g.stick((hx,y+off,1.398),(hx,y+off,1.299),.018,'ironwork')
    g.stick((hx,y-.053,1.307),(hx,y+.053,1.307),.026,'bronze',n=6)
    path=[(x+.023,y,1.303),(x+.081,y,1.172),(x+.155,y,1.100),(x+.215,y,1.089),
          (x+.284,y,1.112),(x+.322,y,1.178),(hx-.061,y,1.318)]
    for i in range(1,9):
        a=pi-i*pi/8
        path.append((hx+.061*cos(a),y,1.318+.057*sin(a)))
    path.extend([(hx+.061,y,1.176),(hx+.064,y,1.063)])
    timber_chain(g,path,.009,'hemp')
    hook=[(hx+.064,y,1.066),(hx+.074,y,1.033),(hx+.090,y,1.006),(hx+.084,y,.983),
          (hx+.064,y,.970),(hx+.042,y,.977),(hx+.032,y,1.001)]
    timber_chain(g,hook,.009,'ironwork')


# Woodland props

from gen_landscape import surface
from gen_wave6_world_props import foliage, turning

WOODLAND_PAINT = {
    'seam': ('625951','granite'), 'gneiss': ('938b80','granite'), 'ash': ('a29a8f','granite'),
    'schist': ('807e79','granite'), 'mica': ('b6a893','stone'), 'vein': ('ccbeaa','marble'),
    'undercliff': ('756d63','stone'), 'lichen': ('9a9b66','earth'), 'cushion': ('7b803e','earth'),
    'bast': ('6a5039','bark'), 'flake': ('8f6b46','bark'), 'barklight': ('a48257','bark'),
    'deepbark': ('554733','bark'), 'sap': ('d7aa67','wood'), 'freshcut': ('d8a761','endgrain'),
    'heart': ('bd884c','wood'), 'lateline': ('a57a48','wood'), 'spore': ('d8ba86','leaf'),
    'chanterelle': ('ba7e3d','leaf'), 'caplight': ('dfa558','leaf'), 'peat': ('695a3b','earth'),
    'rush': ('6e8345','leaf'), 'blade': ('788d42','leaf'), 'young': ('b3ae49','leaf'),
    'frond': ('647e40','leaf'), 'darkfern': ('526b3e','leaf'), 'meadow': ('91a24d','leaf'),
    'calyx': ('768149','leaf'), 'cream': ('e4d8b2','leaf'), 'ivory': ('fff5ce','leaf'),
    'cornflower': ('647dc2','leaf'), 'sky': ('92a4dd','leaf'), 'honey': ('dd9c36','leaf'),
    'butter': ('f4c44f','leaf'), 'pollen': ('c69536','leaf'),
}


def fracture(g,rng,origin,outline,levels,tilt,moss=True):
    """Continuous beds terminate in chipped faces. Ochre crowns follow the bedding dip."""
    x,y,z = origin
    edge=[(u,v,rng.uniform(-.019,.019)) for u,v in outline]
    rings=[]
    for shx,shy,h,scale,tag in levels:
        row=[Vector((x+shx+u*scale,y+shy+v*scale,z+h+min(1,h/.19)*(tilt*u+.12*v+w)))
             for u,v,w in edge]
        if rings:
            last=rings[-1]
            for i,p in enumerate(row):
                j=(i+1)%len(row)
                pigment=rng.choice(('gneiss','schist','ash',tag,tag)) if tag=='gneiss' else tag
                surface(g,[last[i],last[j],row[j],p],[(0,1,2),(0,2,3)],[pigment,tag])
        rings.append(row)
    n=len(edge)
    surface(g,rings[0],[tuple(reversed(range(n)))],['undercliff'])
    top=rings[-1]
    peak=sum(top,Vector())/n+Vector((.017,-.013,.026))
    for i,a in enumerate(top):
        b=top[(i+1)%n]
        surface(g,[peak,a,b],[(0,1,2)],[rng.choice(('gneiss','mica','ash'))])
        if not moss or i%4 not in (0,1):
            continue
        # Each moss island sits on the actual inclined triangle; its skirt disappears into the rock.
        for j in range(6):
            dot=peak.lerp(a.lerp(b,rng.uniform(.13,.86)),rng.uniform(.31,.83))
            normal=(a-peak).cross(b-peak).normalized()
            u=(a-b).normalized()
            v=normal.cross(u)
            r=rng.uniform(.008,.031)
            rim=[dot+r*(cos(t*tau/6)*u+sin(t*tau/6)*v*.73)+normal*.001 for t in range(6)]
            surface(g,[dot+normal*r*.20]+rim,[(0,k+1,(k+1)%6+1) for k in range(6)],
                    [rng.choice(('lichen','cushion','cushion'))]*6)


def rocks(g):
    rng=Random(621)
    ledge=[(-.30,-.16),(-.16,-.24),(.12,-.23),(.29,-.16),(.35,.007),(.22,.16),
           (-.04,.20),(-.24,.17),(-.34,.058)]
    # A narrow rooted pedestal supports the overhanging cap with daylight below its eastern toe.
    fracture(g,rng,(-.115,.075,0),ledge,[(0,0,0,.92,'seam'),(.016,0,.061,1,'undercliff'),
        (.046,.006,.24,.74,'gneiss'),(.059,.006,.255,.73,'vein'),(.077,0,.289,.69,'ash'),
        (.103,0,.448,.73,'gneiss'),(.14,0,.525,.84,'schist')],.34,False)
    fracture(g,rng,(.021,.077,.385),ledge,[(0,0,0,.79,'seam'),(.048,0,.078,.98,'undercliff'),
        (.079,0,.105,1.03,'gneiss'),(.09,0,.118,1.03,'mica'),(.10,0,.133,1.02,'seam'),
        (.125,0,.196,1.04,'gneiss'),(.119,0,.212,.98,'mica')],.29)
    for x,y,sx,sy,h,dip in [(-.27,-.17,.70,.88,.30,-.23),(.20,-.20,.75,.67,.15,-.13),
                             (-.22,.24,.69,.74,.18,.16),(.40,-.004,.43,.46,.09,.19)]:
        rim=[(u*sx,v*sy) for u,v in ledge]
        fracture(g,rng,(x,y,0),rim,[(0,0,0,.89,'seam'),(-.008,.007,h*.30,1,'undercliff'),
            (0,0,h*.70,.88,'gneiss'),(.004,.003,h*.74,.88,'mica'),(.011,0,h,.74,'ash')],dip)
    for i in range(33):
        a=i*2.39996
        x,y=.46*cos(a)*rng.uniform(.78,1.12),.36*sin(a)*rng.uniform(.82,1.08)
        r=rng.uniform(.012,.051)
        turning(g,x,y,[(0,r*.81,'seam'),(.32*r,r,'schist'),(.73*r,r*.60,'ash')],5,a)


def fern(g,root,angle,length,height,leaf_count):
    direct=Vector((cos(angle),sin(angle),0))
    side=Vector((-sin(angle),cos(angle),0))
    def spine(t):
        return root+direct*length*(.22*t+.78*t*t)+Vector((0,0,height*(1.93*t-1.14*t*t)))
    rows=[spine(i/5) for i in range(6)]
    for a,b in zip(rows,rows[1:]):
        g.stick(a,b,.008,'rush',.005,n=3)
    for j in range(leaf_count):
        t=.16+.82*j/leaf_count
        for sign in (-1,1):
            p=spine(t+sign*.010)
            w=length*(.19+.12*sin(pi*t))*(1-t**1.7)
            axis=side*(sign*w)+direct*(w*(.23+.46*t))+Vector((0,0,-w*.24))
            across=direct.normalized()*w*.20
            ridge=p+axis*.52+Vector((0,0,w*.10))
            # Individual sawteeth on each pinna break the herbarium outline.
            outer=[p,p+axis*.28-across*.72,p+axis*.45-across*.54,p+axis*.49-across,
                   p+axis*.68-across*.55,p+axis,p+axis*.61+across*.6,p+axis*.34+across*.86]
            faces=[(0,k+1,(k+1)%len(outer)+1) for k in range(len(outer))]
            if sign>0: faces=[f[::-1] for f in faces]
            surface(g,[ridge]+outer,faces,['darkfern','frond','frond','frond','meadow','meadow','frond','frond'])


def floret(g,branch,end,tint,tip,petals,r,phase):
    g.stick(branch,end,.006,'rush',.0035,n=3)
    normal=Vector((.41*cos(phase),.41*sin(phase),1)).normalized()
    u=normal.cross(Vector((0,1,0))).normalized();v=normal.cross(u)
    for j in range(petals):
        a=phase+j*tau/petals
        f,s=u*cos(a)+v*sin(a),v*cos(a)-u*sin(a)
        ray=r*(1+.09*sin(j*3.3));w=ray*(.20 if petals==8 else .31)
        p=end+f*(.13*r)
        crown=p+ray*f+normal*(r*.24)
        surface(g,[p,p+f*ray*.61-s*w,crown-s*w*.48,crown-f*ray*.08,
                   crown+s*w*.48,p+f*ray*.63+s*w],[(0,1,2),(0,2,3),(0,3,4),(0,4,5)],
                [tint,tip,tip,tint])
    turning(g,end.x,end.y,[(end.z-.002,r*.26,'calyx'),(end.z+.004,r*.23,'pollen'),
                           (end.z+.007,r*.11,'butter')],5,phase)


def flowers(g):
    rng=Random(622)
    for i,(a,length,h) in enumerate(((.1,.35,.32),(1.12,.34,.41),(2.0,.35,.37),
                                       (2.89,.36,.30),(3.92,.27,.20),(5.65,.24,.22))):
        fern(g,Vector((-.025+.036*cos(a),.06+.031*sin(a),0)),a,length,h,7 if i<4 else 5)
    for i in range(30):
        a=rng.uniform(0,tau)
        base=Vector((.12*cos(a),.10*sin(a),0))
        foliage(g,base,a+rng.uniform(-.65,.65),rng.uniform(.085,.246),rng.uniform(.066,.233),
                rng.uniform(.006,.012),('blade','young' if i%4==0 else 'meadow'))
    for x,y,h,az in [(-.09,-.10,.21,-.3),(.010,-.105,.26,.3),(.075,-.08,.18,.7)]:
        u=Vector((cos(az),sin(az),0)); up=Vector((0,0,1))
        curl=Vector((x,y,h))
        points=[Vector((x+.055,y+.08,0)),Vector((x+.02,y+.03,h*.5)),curl-u*.031]
        for j in range(1,13):
            a=pi-j*.52
            points.append(curl+(.031-.00165*j)*(cos(a)*u+sin(a)*up))
        for j,(a,b) in enumerate(zip(points,points[1:])):
            g.stick(a,b,.010 if j<2 else .012,'rush' if j<2 else 'young',n=3)
    for x,y,h,n,tint,tip,petals,r in ((.035,.13,.45,4,'cream','ivory',8,.032),
            (-.17,-.032,.26,3,'cornflower','sky',6,.028),(.182,-.05,.24,3,'cornflower','sky',6,.026),
            (.043,-.181,.107,5,'honey','butter',6,.019)):
        root=Vector((x,y,0))
        branch=root+Vector((.018,.013,h*.57))
        g.stick(root,branch,.011,'rush',.008,n=4)
        for j in range(n):
            a=.8+j*2.40
            end=root+Vector((.078*cos(a),.065*sin(a),h*(1-.084*j)))
            floret(g,branch,end,tint,tip,petals,r*(1-.055*j),a)


def stump(g):
    rng=Random(623)
    n=26
    angles=[tau*i/n+.021*sin(3*i) for i in range(n)]
    def cut_z(x,y):
        return .447+.17*x+.25*y-.056*max(0,1-((x-.130)**2+(y+.168)**2)/.0016)
    levels=[]
    for z,scale,swell in ((0,1.23,.115),(.08,1.14,.098),(.19,1.0,.074),(.31,.94,.047),(None,.95,.043)):
        row=[]
        for j,a in enumerate(angles):
            rad=.225*scale*(1+swell*cos(7*a)+.04*sin(3*a)+.028*cos(j*pi))
            x,y=rad*cos(a),rad*.87*sin(a)
            row.append(Vector((x,y,cut_z(x,y)+.008*sin(j*2.3) if z is None else z)))
        levels.append(row)
    hues=['bast','deepbark','flake','bast','barklight','bast','deepbark']
    g.rings(levels,['deepbark']+[hues[(j+int(j%9==1 and k>2))%len(hues)] for k in range(4) for j in range(n)]
            +['bast'])
    g.faces.pop();g.materials.pop()
    ring=levels[-1];pith=Vector((-.046,.017,cut_z(-.046,.017)))
    # Draw latewood arcs into the sawn face. Their eccentricity follows the knot, independent of UVs.
    for i,t in enumerate((.94,.905,.888,.76,.742,.596,.58,.405,.389,.237,.223,.108,.09)):
        inner=[]
        for j,outer in enumerate(levels[-1]):
            p=pith.lerp(outer,t+.013*sin(3*angles[j]+2*t)*sin(pi*t))
            p.z=cut_z(p.x,p.y)+.0012*sin(t*22)
            inner.append(p)
        dye='sap' if i==0 else 'lateline' if i in (2,4,6,8,10,12) else 'freshcut'
        surface(g,ring+inner,[(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)],[dye]*n)
        ring=inner
    surface(g,ring,[tuple(range(n))],['heart'])
    for j in (2,8,16,20):
        p=levels[-1][j];v=pith.lerp(p,.45+.13*(j%3));q=pith.lerp(p,.78)
        pts=[p,q+Vector((.004,0,0)),v,q+Vector((-.005,0,0))]
        surface(g,[Vector((p.x,p.y,cut_z(p.x,p.y)+.003)) for p in pts],[(0,1,2),(0,2,3)],['bast']*2)
    for i in range(8):
        a=i*tau/8+.16*sin(3*i); d=Vector((cos(a),sin(a),0)); s=Vector((-sin(a),cos(a),0))
        def root_path(branch):
            loops=[]
            for r,bend,z,h,w in ((.18,0,.027,.283,.068),(.228,.014,.018,.180,.065),
                    (.282,.017,.008,.083,.052),(.331,-.009,.007,.05,.041),(.426,-.030,.004,.012,.016)):
                r*=1+.12*sin(i*2.1)
                p=d*r+s*(bend+branch*max(0,r-.24)*.65)+Vector((0,0,z))
                loops.append([p+s*(w*u)+Vector((0,0,h*v)) for u,v in [(-1,0),(-.76,.6),
                              (-.28,.99),(.12,.91),(.22,.64),(.55,.70),(.92,.36),(1,0)]])
            g.rings(loops,['deepbark']+['bast','flake','barklight','bast','deepbark','flake','bast','deepbark']*4+['bast'])
        root_path(0)
        if i in (1,4):root_path(1)
    for x,y,h,r in [(-.16,-.156,.105,.053),(-.216,-.143,.085,.042),(-.245,-.089,.061,.035),
                     (.182,.063,.080,.039)]:
        turning(g,x,y,[(.006,r*.16,'spore'),(h*.59,r*.23,'spore'),(h*.72,r,'spore'),
                       (h*.86,r*.86,'chanterelle'),(h,r*.39,'caplight')],8,x)
    for i in range(18):
        a=rng.uniform(0,tau);r=rng.uniform(.30,.40);p=Vector((r*cos(a),r*sin(a),.003))
        axis=Vector((.042*cos(2*i),.042*sin(2*i),.003));side=Vector((-.24*axis.y,.24*axis.x,0))
        g.solid([p-axis,p+side,p+axis,p-side,p+Vector((0,0,.015))],[(0,1,4),(1,2,4),(2,3,4),(3,0,4),(0,3,2,1)],
                ['sap','freshcut','heart','sap','bast'])


# Villager loads

LOAD_PAINT = {
    'bark':('72503b','bark'), 'split':('946c45','bark'), 'pith':('ecd19b','endgrain'),
    'growth':('be9261','endgrain'), 'hemp':('c69755','rope'), 'twine':('ddbb79','rope'),
    'hide':('955334','leather'), 'shadow':('674032','leather'), 'lip':('ad6946','leather'),
    'ore':('f2bc4d','gold'), 'vein':('b78842','bronze'), 'quartz':('dacdb5','marble'),
    'cutstone':('abaaa1','stone'), 'gneiss':('85898b','granite'), 'chalk':('cec4b2','stone'),
    'willow':('a87444','wood'), 'reed':('c79250','rope'), 'butt':('805637','wood'),
    'rye':('dca342','thatch'), 'wheat':('f4ce70','thatch'), 'leaf':('788144','leaf'),
    'fruit':('a33a43','berry_skin'), 'ripe':('7e3446','berry_skin'),
}


def load_cord(g, path, radius, tag, axis, *, closed=False, sides=5):
    """Sweep one continuous lashing; a closed loop has no doubled endpoint."""
    from gen_landscape import surface
    path = list(map(Vector, path))
    rows, ref = [], Vector(axis).normalized()
    for i, p in enumerate(path):
        before = path[(i-1)%len(path)] if closed or i else p
        after = path[(i+1)%len(path)] if closed or i+1<len(path) else p
        tangent = (after-before).normalized()
        u = (ref-tangent*tangent.dot(ref)).normalized()
        v = tangent.cross(u)
        rows.extend(p+radius*(u*cos(a)+v*sin(a)) for a in (tau*j/sides for j in range(sides)))
    faces = [(i*sides+j,i*sides+(j+1)%sides,((i+1)%len(path))*sides+(j+1)%sides,
              ((i+1)%len(path))*sides+j) for i in range(len(path)-int(not closed)) for j in range(sides)]
    if not closed: faces.extend([tuple(reversed(range(sides))),tuple(range(len(rows)-sides,len(rows)))])
    surface(g, rows, faces, [tag]*len(faces))


def carry_wood(g):
    rng = Random(6203)
    n = 9
    for i,(y,z) in enumerate(((-.091,.049),(0,.048),(.091,.049),(-.046,.126),(.045,.126),(0,.201))):
        spin=rng.uniform(0,tau)
        edge=[(cos(a)*rng.uniform(.93,1.05),sin(a)*rng.uniform(.96,1.04))
              for a in (spin+j*tau/n for j in range(n))]
        left,right = -.216+rng.uniform(-.018,.015), .214+rng.uniform(-.012,.014)
        rings=[]; tones=['pith']
        for x,r,tag in ((left,.34,None),(left,.40,'growth'),(left,.68,'pith'),(left,.72,'growth'),
                        (left,.91,'pith'),(left+.003,1,'growth'),(0,1.01,'bark'),
                        (right-.003,.95,'bark'),(right,.84,'split'),(right,.65,'pith'),
                        (right,.60,'growth'),(right,.30,'pith')):
            rings.append([(x,y+.048*a*r+.003*(1-r),z+.049*b*r) for a,b in edge])
            if tag: tones.extend('split' if tag=='bark' and (k+i)%4==0 else tag for k in range(n))
        g.rings(rings,tones+['pith'])
    hull=[]
    for cy,cz,start in ((.091,.049,-pi/2),(0,.201,pi/6),(-.091,.049,5*pi/6)):
        for k in range(6):
            a=start+2*pi/3*k/5
            hull.append((cy+.051*cos(a),cz+.051*sin(a)))
    for x in (-.137,.131):
        for dx in (-.0065,.0065):
            load_cord(g,[(x+dx,y,z) for y,z in hull],.0069,'hemp' if dx<0 else 'twine',(1,0,0),closed=True,sides=4)
        for s in (-1,1):
            end=(x+s*.017,-.139,.023)
            load_cord(g,[(x,-.121,.090),(x+s*.011,-.139,.073),end],.006,'hemp',(1,0,0))
            for j in (-1,0,1):
                g.stick(end,(end[0]+.005*j,end[1]-.002*abs(j),.009),.0035,'twine',.001,n=3)


def carry_gold(g):
    n=26
    rings=[]; tones=['shadow']
    for z,rx,ry,pleat,wave,tag in ((.003,.119,.098,.005,0,None),(.025,.161,.133,.006,.003,'hide'),
            (.082,.170,.139,.009,.004,'hide'),(.155,.137,.112,.014,.006,'hide'),
            (.187,.108,.089,.010,.006,'hide'),(.220,.131,.111,.013,.013,'lip'),
            (.237,.138,.114,.011,.017,'lip'),(.239,.122,.101,.010,.017,'lip'),
            (.200,.110,.089,.007,.008,'shadow'),(.173,.094,.075,.004,0,'shadow')):
        ring=[]
        for j in range(n):
            a=j*tau/n; fold=pleat*(cos(7*a+.7)+.37*sin(4*a))
            ring.append(((rx+fold)*cos(a),(ry+fold)*sin(a),z+wave*(sin(3*a)+.24*sin(7*a))))
        rings.append(ring)
        if tag: tones.extend([tag]*n)
    g.rings(rings,tones+['shadow'])
    seam=[rings[i][18] for i in range(5)]
    load_cord(g,seam,.0026,'shadow',(1,0,0))
    for a,b in zip(seam,seam[1:]):
        for t in (.25,.72):
            x,y,z=Vector(a).lerp(Vector(b),t)
            g.stick((x-.004,y-.002,z-.002),(x+.004,y-.004,z+.003),.0028,'hemp',n=4)
    load_cord(g,rings[4],.004,'hemp',(0,0,1),closed=True)
    for s in (-1,1):
        load_cord(g,[(.013,-.102,.183),(.027+s*.012,-.124,.166),(.045+s*.021,-.144,.101),
                     (.047+s*.024,-.148,.063)],.005,'twine',(1,0,0))
    rng=Random(6205)
    for j,(x,y,z,r) in enumerate(((-.046,.040,.197,.056),(.047,.035,.198,.052),(.025,-.043,.192,.043),
            (-.056,-.039,.196,.042),(0,.005,.221,.058),(.081,-.019,.201,.028))):
        span=[r*rng.uniform(.82,1.13) for _ in range(7)]
        loops=[[(x+rr*k*cos(tau*i/7+t),y+rr*.85*k*sin(tau*i/7+t),z+r*h+.17*rr*cos(i+j))
                for i,rr in enumerate(span)] for k,h,t in ((.74,-.53,.09),(1,.03,0),(.57,.76,.26),(.26,1,.17))]
        pale=j in (0,4)
        g.rings(loops,['vein']+['quartz' if pale and (i+j)%4!=0 else 'vein' if i%9==0 else 'ore'
                                for i in range(21)]+['quartz' if pale else 'ore'])


def carry_stone(g):
    rng=Random(6209)
    for x,y,z,w,d,h,turn in ((-.087,0,0,.171,.238,.110,.018),(.083,0,.001,.164,.233,.112,-.018),
                              (.002,-.005,.110,.273,.178,.096,-.039)):
        xy=[(-.5,-.38),(-.40,-.5),(.36,-.5),(.5,-.36),(.5,.39),(.39,.5),(-.40,.5),(-.5,.36)]
        corners=[(a*w+rng.uniform(-.003,.003),b*d+rng.uniform(-.004,.004)) for a,b in xy]
        lift=[rng.uniform(-.007,.004) for _ in xy]
        rows=[[(x+k*(u*cos(turn)-v*sin(turn)),y+k*(v*cos(turn)+u*sin(turn)),z+h*t+max(0,t)*lift[i])
               for i,(u,v) in enumerate(corners)] for k,t in ((.94,0),(1,.09),(.985,.82),(.90,1))]
        g.rings(rows,['gneiss']+['gneiss']*8+['cutstone' if i%4 else 'gneiss' for i in range(8)]+
                ['chalk' if i%3==0 else 'cutstone' for i in range(8)]+['cutstone'])
    for x_axis in (False,True):
        b,t=(.169,.141) if x_axis else (.119,.095)
        path=[(-b+.010,.001),(b-.015,.001),(b,.013),(b,.094),(t+.002,.120),(t,.190),
              (t-.009,.210),(-t+.010,.209),(-t,.193),(-t-.004,.121),(-b,.105),(-b,.015)]
        load_cord(g,[(a,.008,z) if x_axis else (.011,a,z+.001) for a,z in path],
                  .0058,'hemp' if x_axis else 'twine',(0,1,0) if x_axis else (1,0,0),closed=True,sides=6)
    load_cord(g,[(-.010,-.002,.212),(.005,-.008,.220),(.022,.004,.218),(.018,.024,.213)],.005,'hemp',(0,0,1))


def carry_food(g):
    from gen_landscape import leaf, surface
    def oval(z,a,offset=0):
        r=.099+.072*sin(.5*pi*min(z/.111,1))+offset
        return (r*cos(a),.72*r*sin(a),z)
    n=16
    g.rings([[oval(z,j*tau/n) for j in range(n)] for z in (.001,.027,.062,.100)],'butt')
    for j in range(12):
        a=j*tau/12
        load_cord(g,[oval(z,a,.002) for z in (.008,.048,.109)],.0043,'reed',(0,0,1),sides=4)
    for row,z in enumerate((.024,.054,.083,.108)):
        path=[oval(z+.002*cos(j*pi/2),j*tau/24,.003+.003*cos(pi*j+row*pi)) for j in range(24)]
        load_cord(g,path,.0072 if row<3 else .009,'reed' if row%2==0 else 'willow',(0,0,1),closed=True,sides=4)
    for s in (-1,1):
        handle=[]
        for i in range(16):
            a=pi*i/15
            handle.append((.165*cos(a)+s*.0035*cos(8*a)*cos(a),s*.0035*sin(8*a),
                           .097+.183*sin(a)+s*.0035*cos(8*a)*sin(a)))
        load_cord(g,handle,.0062,'reed' if s==1 else 'willow',(0,1,0),sides=4)
    rng=Random(6212)
    for i in range(11):
        a=i*2.4; rr=.019*(i**.5); x=.059+rr*cos(a); y=.005+rr*.76*sin(a); z=.117+.019*(1-i/11)
        r=rng.uniform(.018,.025)
        g.rings([[(x+r*w*cos(j*tau/6+a),y+r*w*sin(j*tau/6+a),z+r*h) for j in range(6)]
                 for w,h in ((.44,-.83),(1,-.06),(.75,.70),(.28,.93))],'ripe' if i%3==0 else 'fruit')
        g.stick((x,y,z+r*.88),(x+.002,y+.001,z+r*1.11),.0026,'leaf',n=3)
    for start,end in [((.054,-.032,.131),(.009,-.100,.128)),((.071,-.033,.133),(.122,-.072,.120)),
                      ((.044,.025,.134),(.013,.089,.131))]:
        leaf(g,start,end,.014,('leaf','leaf'))
    for k in range(6):
        root=Vector((-.099+.021*k,.091,.104))
        tip=Vector((-.122+.024*k,-.082+.006*(k%2),.150+.008*(k%3)))
        mid=root.lerp(tip,.28)+Vector((0,0,.022))
        core=mid.lerp(tip,.52)+Vector((0,0,.005))
        load_cord(g,[root,mid,core,tip],.007,'rye',(1,0,0),sides=3)
        for row in range(5):
            p=mid.lerp(tip,row/5)
            for s in (-1,1):
                end=p+Vector((s*.017,-.027,.010)); keel=p+Vector((s*.007,-.014,.013))
                surface(g,[p,p+Vector((s*.017,-.012,.006)),end,keel,p+Vector((s*.002,-.021,.005))],
                        [(0,1,3),(1,2,3),(2,4,3),(4,0,3)],['rye','wheat','wheat','rye'])
                if row%2==1:
                    surface(g,[end,end+Vector((.0018,0,0)),end+Vector((s*.004,-.015,.010))],[(0,1,2)],['wheat'])


def export_prop(path, name, sculpt, paints, span):
    reset_scene()
    g = Joinery()
    sculpt(g)
    triangles = sum(len(face) - 2 for face in g.faces)
    if not 0 < triangles <= 2400:
        raise ValueError(f'{name}: {triangles} triangles, expected 1–2400')
    lo, hi = [Vector(tuple(f(v[i] for v in g.verts) for i in range(3))) for f in (min, max)]
    center = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    scale = span / max(hi.x - lo.x, hi.y - lo.y)
    g.verts = [(Vector(v) - center) * scale for v in g.verts]
    model = g.object(name, palette({k: p[0] for k, p in paints.items()}), ao=True)
    finish_pbr(model, [paints[k][1] for k in g.materials])
    export_glb(str(path / (name + '.glb')), export_yup=True, export_vertex_color='ACTIVE', export_tangents=True)


if __name__ == '__main__':
    output, only = generator_args()
    recipes = (
        ('prop_bridge_wood', bridge, TIMBER_PAINT, 1.96),
        ('prop_scaffold_frame', scaffold, TIMBER_PAINT, 1.88),
        ('prop_rock_cluster', rocks, WOODLAND_PAINT, 1.32),
        ('prop_flowers_grass', flowers, WOODLAND_PAINT, .84),
        ('prop_tree_stump', stump, WOODLAND_PAINT, .86),
        ('prop_carry_wood', carry_wood, LOAD_PAINT, .42),
        ('prop_carry_gold', carry_gold, LOAD_PAINT, .34),
        ('prop_carry_stone', carry_stone, LOAD_PAINT, .37),
        ('prop_carry_food', carry_food, LOAD_PAINT, .38),
    )
    for asset in selected_assets(recipes, only):
        export_prop(output, *asset)
