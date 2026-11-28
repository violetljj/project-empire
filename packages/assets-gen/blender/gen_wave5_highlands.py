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
    from m18_w2_exotic_dark_nordic_viking import town
    town(g)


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
    from m18_w2_exotic_dark_meso_sun import town
    town(g)


MODELS={'town_center_nordic_viking_dark':nordic, 'town_center_meso_sun_dark':meso}


def build(outdir, only=None):
    from m18_w2_exotic_dark_craft import sculpt
    for name, recipe in selected_assets(MODELS.items(), only):
        sculpt(name, recipe)
        export_glb(str(outdir / (name + '.glb')), export_vertex_color='ACTIVE', export_tangents=True)


if __name__=='__main__':
    build(*generator_args())
