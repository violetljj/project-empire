"""The northern shield hall and terraced solar court, in the Wave 5 PBR palette."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, doorway, palette
from civ6_details import banner, face, front_disc, stair
from common_utils import add_socket, export_glb, make_pbr_material, reset_scene
from gen_courts import CourtMesh, terrace, tile_base, tube
from gen_new_civs import batter_blocks, dragon, square_rings
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from royal_masonry import place, spun


PAINT = {
    'pinewood': ('70452e','wood'), 'tar': ('514237','wood'), 'carving': ('ca9258','wood'),
    'shake': ('776a55','shingle'), 'shake_lit': ('96836a','shingle'),
    'shake_dark': ('655e51','shingle'), 'oxblood': ('9e4937','cloth'),
    'sea': ('386668','wood'), 'brass': ('e2b874','bronze'), 'iron': ('60666a','steel'),
    'wood': ('75452e','wood'), 'oak': ('a87346','wood'), 'dark': ('443a31','wood'),
    'slate': ('696965','granite'), 'stone': ('a49b88','stone'), 'lightstone': ('c6b99b','stone'),
    'grass': ('888752','earth'), 'moss': ('7c8050','earth'), 'soil': ('866a50','earth'),
    'limestone': ('d8bf91','stone'), 'sand': ('be9d71','stone'), 'basalt': ('514d48','granite'),
    'jade': ('30796d','stone'), 'aqua': ('65a292','stone'), 'indigo': ('345967','cloth'),
    'feather': ('3f917c','leaf'), 'feather_lit': ('83ac79','leaf'),
    'cinnabar': ('af513b','plaster'), 'gold': ('ecc269','gold'), 'team': ('ffffff','team'),
    'flame': ('ffad49','flame'), 'coal': ('462d28','stone'),
}


def fire(g, x,y,z,r, stone=False):
    if stone:
        spun(g,x,y,[(z,r*1.08),(z+.085,r*1.10),(z+.12,r*.94)],11,['slate','stone'])
        for j in range(11):
            a,b=tau*(j+.035)/11,tau*(j+.962)/11
            outline=[(x+cos(t)*r*radius,y+sin(t)*r*radius)
                     for radius,t in ((.73,a),(1.1,a),(1.1,b),(.73,b))]
            g.horizontal(outline,z+.10,.065+(j%3)*.012,'lightstone' if j%3==1 else 'slate')
        bed=z+.14
    else:
        spun(g,x,y,[(z,r*.64),(z+.036,r*.74),(z+.068,r*.43),
                    (z+.13,r*.44),(z+.19,r*1.02),(z+.225,r*1.08),(z+.23,r*.85)],
             12,['basalt','gold','basalt','gold','brass','gold'])
        bed=z+.218
    g.pillar(x,y,bed,r*.78,r*.72,.02,'coal',11)
    for j in range(5):
        a=tau*j/5+.27
        dx,dy=r*.30*cos(a),r*.30*sin(a)
        h=r*(1.33+.34*(j%3))
        loops=[]
        for u,thickness,sway in ((0,.32,1),(.36,.34,1.3),(.68,.18,1.04),(1,.018,1.68)):
            loops.append([(x+dx*sway+r*thickness*cos(a+i*tau/5)+.063*u*u,
                           y+dy*sway+r*thickness*sin(a+i*tau/5),bed+h*u) for i in range(5)])
        g.rings(loops,'flame')


def northern_roof(g,y,z,w,d,rise,rows,cols):
    """Lapped split shakes follow the bowed roof; each shingle has an exposed toe."""
    colors=('shake','shake_lit','shake','shake_dark','shake','shake_lit','shake')
    for side in (-1,1):
        def point(t,u,offset=0):
            bend=(1-(2*u-1)**2)
            return (side*w*.5*t*(.965+.055*bend),
                    y+(u-.5)*d,
                    z+rise*(1-t**.89)+.085*(1-bend)*(1-.17*t)+offset)
        for i in range(4):
            a,b=i/4,(i+1)/4
            for k in range(3):
                t0,t1=k/3,(k+1)/3
                g.rings([[point(t,u,h) for t,u in ((t0,a),(t0,b),(t1,b),(t1,a))]
                         for h in (-.070,-.018)],'tar')
        for row in range(rows):
            cuts=[0]+[(j+(.5 if row%2 else 0))/cols for j in range(cols+1)
                      if 0<(j+(.5 if row%2 else 0))/cols<1]+[1]
            t0,t1=row/rows,(row+1)/rows
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                a+=.0008
                b-=.0008
                tip=t1+.009+.003*((row+2*j)%3)
                outline=[point(t0,a,.007),point(t0,b,.007),point(t1,b,.042),
                         point(tip,b*.39+a*.61,.042),point(t1,a,.042)]
                mat=colors[(row*5+j*3+side)%len(colors)]
                face(g,outline,mat,(side,0,1))
                for k in (2,3):
                    p,q=outline[k:k+2]
                    face(g,[p,q,(q[0],q[1],q[2]-.033),(p[0],p[1],p[2]-.033)],mat,(side,0,.15))
        for at in (0,1):
            g.stick(point(1,at,.02),point(0,at,.055),.097,'carving')
        tube(g,[point(1,i/4,-.023) for i in range(5)],.044,'oak',6)
    tube(g,[(0,y+(u-.5)*d,z+rise+.060+.085*(2*u-1)**2) for u in (0,.25,.5,.75,1)],
         .066,'pinewood',7)


def shield(g,x,y,z,r,side,tint):
    def pt(u,v,h): return (x+side*v,y+u,z+h)
    n=16
    g.rings([[pt(r*factor*cos(i*tau/n),v,r*factor*sin(i*tau/n)) for i in range(n)]
             for factor,v in ((.97,0),(1,.021),(.97,.041))],'brass')
    for j in range(n):
        a,b=tau*j/n,tau*(j+1)/n
        face(g,[pt(0,.071,0),pt(r*.918*cos(a),.042,r*.918*sin(a)),
                pt(r*.918*cos(b),.042,r*.918*sin(b))],
             tint if j//4%2==0 else 'carving',(side,0,0))
    g.rings([[pt(r*f*cos(i*tau/10),v,r*f*sin(i*tau/10)) for i in range(10)]
             for f,v in ((.30,.063),(.24,.079),(.15,.093))],'iron')
    for i in range(4):
        a=(i+.5)*tau/4
        u,h=r*.81*cos(a),r*.81*sin(a)
        g.stick(pt(u,.046,h),pt(u,.058,h),.016,'brass',.010,n=5)


def nordic(g):
    tile_base(g,4,'grass','slate')
    terrace(g,0,.15,.09,3.07,3.03,.15,'slate')
    terrace(g,0,.15,.23,3.01,3.00,.072,'stone')
    g.box(0,.22,.30,1.84,2.38,.99,'pinewood')
    for sign in (-1,1):
        yy=.22+sign*1.19
        g.front([(-.92,1.28),(.92,1.28),(0,2.44)],yy-.025,.05,'tar')
        for k in range(-5,6):
            px=k*.146
            height=1.12*(1-abs(px)/.92)
            g.box(px,yy+sign*.031,1.28,.122,.034,height,'wood' if k%2 else 'pinewood')
        # Interlaced gable boards cross above the peak; a carved dragon rises at each end.
        for side in (-1,1):
            g.stick((side*.93,yy+sign*.067,1.30),(-side*.13,yy+sign*.067,2.67),
                    .095,'carving',.068)
            # The two looping ribbons meet at the carved gable's central boss.
            for strand in (-1,1):
                path=[]
                for j in range(15):
                    t=j/14
                    path.append((side*(.66*(1-t)+.01),yy+sign*(.072+.007*cos(2*pi*t)),
                                 1.43+.58*t+strand*.117*sin(2*pi*t)))
                tube(g,path,.017,'carving' if strand>0 else 'oak',5)
        g.stick((0,yy+sign*.06,2.015),(0,yy+sign*.11,2.015),.117,'brass',.088,n=10)
        for side in (-1,1):
            prow=Joinery()
            dragon(prow,0,0,0,1.02,sign)
            place(g,prow,side*.048,yy+sign*.149,2.57,-side*sign*.68)
    northern_roof(g,.22,1.22,2.32,2.66,1.22,7,14)
    # Covered open galleries leave warm staved walls and shields visible between the knees.
    for s in (-1,1):
        for i in range(16):
            yy=-.928+i*.150
            g.box(s*.925,yy,.32,.046,.14,.91,'pinewood' if i%3 else 'oak')
        for i in range(2):
            yy=-.40+i*1.12
            g.box(s*.958,yy,.79,.035,.30,.27,'flame')
            for j in (-1,0,1):
                g.box(s*.981,yy+j*.108,.766,.03,.021,.31,'tar')
        for k in range(5):
            yy=-1.07+k*.636
            g.pillar(s*1.355,yy,.303,.066,.048,.65,'oak',7)
            for j in (-1,1):
                g.stick((s*1.355,yy,.708),(s*1.355,yy+j*.158,.97),.042,'carving')
        g.box(s*1.355,.19,.558,.086,2.68,.095,'pinewood')
        g.box(s*1.355,.19,.932,.10,2.71,.092,'oak')
        for k in range(4):
            shield(g,s*1.406,-.754+k*.637,.654,.156,s,
                   ('oxblood','sea','team','oxblood')[k])
        for row in range(2):
            for j in range(13):
                u0,u1=j/13,(j+1)/13
                def p(t,u,h): return (s*(.92+.64*t),-1.19+u*2.80,1.36-.36*t+h)
                t0,t1=row/2,(row+1)/2
                pts=[p(t0,u0,.007),p(t0,u1-.003,.007),p(t1,u1-.003,.041),
                     p(t1+.024,(u0+u1)/2,.043),p(t1,u0,.041)]
                face(g,pts,'shake' if (row+j)%3 else 'shake_lit',(s,0,1))
                for a,b in zip(pts[2:],pts[3:]):
                    face(g,[a,b,(b[0],b[1],b[2]-.043),(a[0],a[1],a[2]-.043)],'tar',(s,0,1))
        for xx in (.96,1.54):
            g.box(s*xx,.21,1.31-(xx-.93)*.59,.075,2.82,.067,'tar')
    doorway(g,0,-.992,.304,.50,.79)
    for px in (-.48,.48):
        g.pillar(px,-1.39,.30,.073,.067,.67,'oak',8)
        banner(g,px,-1.455,.885,.244,.319)
    northern_roof(g,-1.226,.96,1.34,.69,.59,4,5)
    dragon(g,0,-1.59,1.60,.53,-1)
    stair(g,0,-1.79,.092,.86,4,.102,.053)
    fire(g,1.20,-1.53,.092,.226,True)
    for j in range(4):
        px=-1.24+((j%2)-.5)*.14
        py=-1.50+j//2*.14
        g.stick((px-.12,py,.156),(px+.12,py,.156),.105,'oak' if j%2 else 'wood',n=7)
    add_socket('SOCKET_RALLY',(0,-1.82,.13))


def temple_column(g,x,y,z):
    spun(g,x,y,[(z,.156),(z+.095,.160),(z+.133,.105),(z+.205,.090),
                (z+.52,.081),(z+.582,.099),(z+.62,.122),(z+.69,.144)],
         10,['limestone','basalt','jade','aqua','jade','brass','limestone'],pi/10)
    for a in range(6):
        t=a*tau/6
        g.stick((x+.09*cos(t),y+.09*sin(t),z+.19),
                (x+.084*cos(t),y+.084*sin(t),z+.52),.017,'jade',n=4)


def sun_disk(g,x,y,z,r):
    front_disc(g,x,y,z,r*.95,'basalt',24)
    front_disc(g,x,y-.019,z,r*.75,'gold',24)
    front_disc(g,x,y-.035,z,r*.50,'jade',18)
    front_disc(g,x,y-.052,z,r*.30,'gold',16)
    for i in range(16):
        a=i*tau/16
        def p(t,u): return (x+r*t*cos(a+u),z+r*t*sin(a+u))
        g.front([p(.83,-.10),p(1.17 if i%2 else 1.43,0),p(.83,.10),p(.72,0)],
                y-.018,.032,'gold' if i%2==0 else 'brass')


def feather_standard(g,x,y,z,side):
    g.pillar(x,y,z,.031,.028,.84,'wood',8)
    banner(g,x,y-.014,z+.72,.279,.33)
    for j in range(7):
        a=(j-3)*.245+side*.07
        length=.252+(3-abs(j-3))*.039
        def p(t,w,d=0):
            return (x+t*length*sin(a)+w*cos(a), y+d, z+.72+t*length*cos(a)-w*sin(a))
        mid=p(.57,0,-.040)
        shape=[p(.03,0),p(.42,-.038),p(.77,-.032),p(1,0),p(.75,.034),p(.42,.043)]
        for k,first in enumerate(shape):
            face(g,[first,shape[(k+1)%6],mid],
                 'feather' if (j+k//3)%3 else 'feather_lit',(0,-1,.2))
        g.stick(p(.12,0,-.043),p(.82,0,-.013),.012,'brass',.004,n=3)


def fret(g,x,y,z,width,side):
    # Raised stepped-fret ornament repeats in shadowed fields on each terrace cornice.
    pitch=.27
    count=max(2,int(width/pitch))
    def p(u,v,h):
        return ((x+u,y-v,z+h),(x+v,y+u,z+h),(x-u,y+v,z+h),(x-v,y-u,z+h))[side]
    for i in range(count):
        left=width*(i/count-.5)
        unit=width/count
        poly=[(0,.012),(.41,.012),(.41,.041),(.73,.041),(.73,.069),(1,.069),
              (1,.100),(.59,.100),(.59,.068),(.28,.068),(.28,.041),(0,.041)]
        face(g,[p(left+a*unit,.003,h) for a,h in poly],'aqua',
             ((0,-1,0),(1,0,0),(0,1,0),(-1,0,0))[side])


def paving_circuit(g,y,z,w,d):
    # Discrete paving blocks lead around the shrine. Keep the stairhead and corner mitres clear.
    for side in range(4):
        span,depth=(w,d) if side%2==0 else (d,w)
        count=round(span/.28)
        for i in range(count):
            t=(i+.5)/count-.5
            u=t*(span-.35)
            if side==0 and abs(u)<.46:
                continue
            v=depth/2-.148
            xx,yy=((u,-v),(v,u),(-u,v),(-v,-u))[side]
            width=(span-.35)/count-.012
            dims=(width,.182) if side%2==0 else (.182,width)
            terrace(g,xx,y+yy,z-.006,*dims,.026,
                        ('lightstone','sand','limestone','lightstone')[(i+2*side)%4],.017)


def stone_mask(g,x,y,z):
    # Projecting serpent masks carry a turned-down nose, stepped brow and two inlaid eyes.
    terrace(g,x,y,z,.334,.106,.196,'basalt')
    for s in (-1,1):
        g.front([(x+s*.018,z+.171),(x+s*.082,z+.220),(x+s*.168,z+.180),
                 (x+s*.144,z+.128),(x+s*.067,z+.153)],y-.068,.057,'jade')
        g.stick((x+s*.094,y-.060,z+.113),(x+s*.094,y-.083,z+.113),
                .050,'gold',.036,n=8)
    g.front([(x-.037,z+.171),(x+.034,z+.171),(x+.039,z+.077),
             (x+.067,z+.052),(x+.034,z+.015),(x-.036,z+.052)],y-.093,.056,'limestone')


def meso(g):
    tile_base(g,4,'moss','basalt')
    y=.215
    top=.092
    for i,(w,d) in enumerate(((3.48,3.02),(2.88,2.46),(2.28,1.92))):
        z=top
        square_rings(g,0,y,z,w,d,.38,.106,'sand')
        for course in range(2):
            inset=.106*course/2
            batter_blocks(g,0,y,z+course*.174,w-2*inset,d-2*inset,.174,.049,2*i+course)
        terrace(g,0,y,z+.35,w-.080,d-.080,.14,'jade')
        for side in range(4):
            sign=(-1,1,1,-1)[side]
            xx=(w-.08)*.5*sign if side%2 else 0
            yy=y if side%2 else y+(d-.08)*.5*sign
            fret(g,xx,yy,z+.36,(d if side%2 else w)-.29,side)
        terrace(g,0,y,z+.48,w-.045,d-.045,.065,'limestone')
        paving_circuit(g,y,z+.545,w-.045,d-.045)
        for s in (-1,1):
            stone_mask(g,s*(w/2-.405),y-d*.5+.040,z+.057)
        top=z+.541
    # A deep portico with freestanding turquoise columns stands above the central stair.
    g.box(0,.51,top,1.29,.68,.72,'basalt')
    for side in (-1,1):
        temple_column(g,side*.56,-.307,top)
        temple_column(g,side*.57,.72,top)
        g.box(side*.632,.532,top+.128,.082,.57,.484,'cinnabar')
        for j in (-1,1):
            g.box(side*.681,.52+j*.124,top+.239,.025,.114,.242,'jade')
    g.box(0,.167,top+.016,.461,.025,.572,'coal')
    for side in (-1,1):
        g.box(side*.27,.146,top+.012,.071,.082,.602,'brass')
    terrace(g,0,.245,top+.676,1.66,1.28,.13,'jade')
    terrace(g,0,.245,top+.793,1.74,1.34,.102,'limestone')
    square_rings(g,0,.43,top+.88,1.32,.68,.25,.155,'cinnabar')
    terrace(g,0,.43,top+1.12,1.073,.456,.089,'basalt')
    sun_disk(g,0,.055,top+1.094,.259)
    for s in (-1,1):
        for j in range(3):
            u=.36+j*.128
            g.front([(s*u,top+.741),(s*(u+.065),top+.792),(s*(u+.12),top+.745),
                     (s*(u+.058),top+.697)],-.404,.014,'gold')
    stair_front, stair_back=-1.83,-.47
    count=19
    stair(g,0,stair_front,.092,.71,count,(stair_back-stair_front)/count,(top-.092)/count)
    for s in (-1,1):
        px=s*.42
        g.stick((px,stair_front,.147),(px,stair_back,top+.084),.136,'limestone')
        for i in range(8):
            t=i/8
            py=stair_front+(stair_back-stair_front)*t
            h=.145+(top-.056)*t
            g.stick((px,py,h+.032),(px,py+.06,h+.101),.046,'jade')
        # Plumed serpents look down from the landing. The standards sit on its upper terrace.
        feather_standard(g,s*.88,.62,top,s)
        fire(g,s*.82,-.47,top,.128)
        head_y=-1.65
        terrace(g,s*.505,head_y,.094,.24,.345,.165,'basalt')
        terrace(g,s*.505,head_y-.012,.237,.208,.304,.082,'jade')
        g.box(s*.505,head_y-.16,.19,.185,.055,.038,'limestone')
        for k in (-1,1):
            g.pillar(s*.505+k*.059,head_y-.087,.304,.031,.029,.020,'gold',6)
    add_socket('SOCKET_RALLY',(0,-1.84,.13))


MODELS={'town_center_nordic_viking_dark':nordic, 'town_center_meso_sun_dark':meso}


def build(outdir, only=None):
    for name,model in selected_assets(MODELS.items(),only):
        reset_scene()
        g=CourtMesh()
        model(g)
        g.remove_buried_faces()
        obj=g.object(name,palette({k:v[0] for k,v in PAINT.items()}),ao=True)
        glow=make_pbr_material('MAT_GOLD_FIRE',(.95,.37,.055,1),roughness=.6,
                               emission_color=(1,.43,.055,1),emission_strength=1.7)
        finish_pbr(obj,(PAINT[k][1] for k in g.materials),emissive_materials={'flame':glow})
        export_glb(str(outdir/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    build(*generator_args())
