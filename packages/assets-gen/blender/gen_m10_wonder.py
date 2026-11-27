"""Seven-tile imperial sanctuary with a ribbed crossing dome and four processional fronts."""
from math import cos, pi, sin, sqrt, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mathutils import Vector
from building_craft import Joinery
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from m9c_eco_helpers import finish_building
from pbr_craft import SURFACES
from royal_masonry import clipped, crest_banner, place, spun

ID = 'wonder_west_europe_imperial'
SURFACES['cathedral leaf'] = (.25, .30, .37, .44, .32)
SURFACES['cathedral enamel'] = (.30,.15,.36,.15,.17)
COLORS = {
    'bone': ('f0ddad', 'marble'), 'ivory': ('ddc99d', 'stone'),
    'ashlar': ('ccaf82', 'masonry'), 'recess': ('5d565c', 'stone'),
    'dado': ('91806f', 'granite'), 'portico': ('b5946e', 'stone'),
    'pale': ('f6e9c5', 'marble'), 'pavement': ('c2ad94', 'marble'),
    'peacock': ('304b67', 'shingle'), 'lapis': ('415d7e', 'shingle'),
    'slateedge': ('536d82', 'shingle'), 'night': ('353a51', 'shingle'),
    'honey': ('f9c367', 'cathedral leaf'), 'leafgold': ('df9d3b', 'cathedral leaf'),
    'oldgold': ('b47e3c', 'cathedral leaf'), 'shine': ('ffe0a0', 'cathedral leaf'),
    'domeshell': ('e8af53', 'cathedral leaf'), 'domelit': ('edb75b', 'cathedral leaf'),
    'door': ('845430', 'wood'), 'bronzedoor': ('b27836', 'bronze'),
    'leadwork': ('594d60', 'steel'), 'bellmetal': ('cc994a', 'cathedral leaf'),
    'sapphire': ('514aaa', 'cathedral enamel'), 'garnet': ('b64f52', 'glassruby'),
    'topaz': ('e4a149', 'glasshoney'),
}


def surface(g, points, normal, color):
    vertices = [Vector(p) for p in points]
    if (vertices[1]-vertices[0]).cross(vertices[2]-vertices[0]).dot(Vector(normal)) < 0:
        vertices.reverse()
    offset = len(g.verts)
    g.verts.extend(vertices)
    g.faces.append(tuple(range(offset, offset+len(vertices))))
    g.materials.append(color)


def glass(g, points, y, color):
    surface(g, [(x,y,z) for x,z in points], (0,-1,0), color)


def gothic(r, spring, rise, steps=10):
    # Two tangent circular arcs meet at a pointed crown.
    return [(r*cos(i*pi/steps), spring+rise*sqrt(max(0,2.25-(abs(cos(i*pi/steps))+.5)**2)/2))
            for i in range(steps+1)]


def arch(g, x, y, bottom, r, spring, rise, band, depth, color, stonecut=False, backed=False):
    """Intrados, voussoirs and reverse face around a genuinely open pointed passage."""
    segments=4 if r<.26 else 10
    inner = [(r,bottom)] + gothic(r,spring,rise,segments) + [(-r,bottom)]
    outer = [(r+band,bottom)] + gothic(r+band,spring,rise+band,segments) + [(-r-band,bottom)]
    for i in range(len(inner)-1):
        a,b,c,d = inner[i],inner[i+1],outer[i+1],outer[i]
        points = [(x+u,yy,z) for yy in (y,y+depth) for u,z in (a,b,c,d)]
        tint = 'ivory' if stonecut and i % 4 == 2 else color
        faces=[(0,1,2,3),(0,4,5,1),(2,6,7,3)]
        if not backed:
            faces.append((4,7,6,5))
        g.solid(points, faces, tint)


def window(g, x, y, bottom, w, h):
    r=w*.5
    spring=bottom+h*.66
    pointed=[(r,bottom)] + gothic(r,spring,h*.34,6) + [(-r,bottom)]
    glass(g, [(x+u,z) for u,z in pointed], y, 'recess')
    for i in (-1,1):
        cx=x+i*.235*w
        rr=w*.185
        shape=[(rr,bottom+.04*h)] + gothic(rr,bottom+.57*h,.25*h,4) + [(-rr,bottom+.04*h)]
        glass(g,[(cx+u,z) for u,z in shape],y-.004,'sapphire')
        glass(g,[(cx-.75*rr,bottom+.24*h),(cx,bottom+.55*h),(cx+.75*rr,bottom+.24*h),
                 (cx,bottom+.13*h)],y-.007,'garnet')
    glass(g,[(x-.11*w,bottom+.76*h),(x,bottom+.93*h),(x+.11*w,bottom+.76*h),
             (x,bottom+.67*h)],y-.007,'topaz')
    arch(g,x,y-.018,bottom,r,spring,h*.34,.025,.030,'bone',True,backed=True)
    g.box(x,y-.011,bottom-.025,w+.089,.068,.039,'ivory')


def needle(g,x,y,z,r,h):
    spun(g,x,y,[(z,r),(z+.12*h,r*.82),(z+.79*h,r*.26),(z+h,.002)],6,
         ['bone','ivory','honey'],pi/6)


def foundation(g):
    for z,size,h,color in [(0,4.72,.099,'dado'),(.098,4.52,.113,'ivory'),
                           (.210,4.29,.080,'bone')]:
        # Cut the broad west stair into each terrace; its lower treads sit below the plaza.
        a=size*.5
        xy=[(-a+.11,-a),(-.74,-a),(-.74,-1.68),(.74,-1.68),(.74,-a),(a-.11,-a),
            (a,-a+.11),(a,a-.11),(a-.11,a),(-a+.11,a),(-a,a-.11),(-a,-a+.11)]
        surface(g,[(x,y,z+h) for x,y in xy],(0,0,1),color)
        surface(g,[(x,y,z) for x,y in xy],(0,0,-1),color)
        for (x1,y1),(x2,y2) in zip(xy,xy[1:]+xy[:1]):
            surface(g,[(x1,y1,z),(x2,y2,z),(x2,y2,z+h),(x1,y1,z+h)],
                    (y2-y1,x1-x2,0),color)
    for k in range(7):
        top=.043+k*.041
        g.box(0,-2.31+.097*k,0,1.48,.098,top,'ivory')
        g.box(0,-2.315+.097*k,top-.010,1.48,.082,.012,'pale')
    for x in (-.758,.758):
        g.stick((x,-2.317,.078),(x,-1.687,.342),.061,'bone',n=4)
    for i in range(-7,8):
        for j in (-1,0):
            x=i*.262 + (j+1)*.09
            if abs(x)>.765:
                g.box(x,-1.998+.128*(j+1),.291,.253,.118,.006,'pavement' if (i+j)%3 else 'ivory')


def facade(g):
    p=Joinery()
    p.front([(-.79,.28),(.79,.28),(.79,1.83),(0,2.70),(-.79,1.83)],0,.15,'ashlar')
    for i in (-1,1):
        p.stick((i*.79,-.035,1.835),(0,-.035,2.705),.062,'bone',n=4)
        p.stick((i*.655,-.045,1.84),(0,-.045,2.554),.028,'honey',n=4)
        p.box(i*.686,-.07,.29,.115,.16,1.55,'bone')
        p.box(i*.686,-.07,1.75,.167,.22,.06,'ivory')
        needle(p,i*.686,-.087,1.813,.068,.32)
        crest_banner(p,i*.686,-.19,1.54,.36,.78)
    for k in range(4):
        r=.418-k*.030
        arch(p,0,-.166+k*.030,.295,r,.765, .457-k*.036,.039,.043,'bone' if k%2==0 else 'portico',True)
    polygon=[(.321,.30)]+gothic(.321,.754,.367)+[(-.321,.30)]
    glass(p,polygon,-.036,'door')
    for i in range(-3,4):
        x=i*.083
        top=.745+.34*sqrt(max(0,2.25-(abs(x/.322)+.5)**2)/2)
        p.box(x,-.045,.305,.009,.012,top-.305,'bronzedoor')
    for x in (-.164,.164):
        for z in (.42,.659,.834):
            p.box(x,-.055,z,.22,.011,.015,'honey')
    rose(p,0,-.053,1.726,.458)
    for i in (-1,1):
        for j in (1,2,3):
            t=j*.165
            needle(p,i*t,-.052,2.65-t*1.10,.026,.103)
    place(g,p,0,-1.595)


def rose(g,x,y,z,r):
    def radial(angle,radius):
        return (x+radius*cos(angle),z+radius*sin(angle))
    sides=24
    for i in range(sides):
        a,b=tau*i/sides,tau*(i+1)/sides
        glass(g,[(x,z),radial(a,r),radial(b,r)],y,'sapphire')
        for inner,outer,dye,off in [(.91,1.025,'portico',-.008),(.962,1.010,'bone',-.013),
                                    (.845,.89,'honey',-.015),(.145,.195,'honey',-.020)]:
            glass(g,[radial(a,r*inner),radial(a,r*outer),radial(b,r*outer),radial(b,r*inner)],y+off,dye)
    for i in range(12):
        a=tau*i/12
        outline=[radial(a,r*.19),radial(a-.153,r*.49),radial(a-.13,r*.68),radial(a,r*.85),
                 radial(a+.13,r*.68),radial(a+.153,r*.49)]
        glass(g,outline,y-.025,'garnet' if i%2 else 'sapphire')
        for j,(u,v) in enumerate(zip(outline,outline[1:]+outline[:1])):
            # Leadwork is inlaid into the glass, with only its front ribbon exposed.
            dx,dz=v[0]-u[0],v[1]-u[1]
            span=sqrt(dx*dx+dz*dz)
            nx,nz=-dz*r*.015/span,dx*r*.015/span
            glass(g,[(u[0]-nx,u[1]-nz),(v[0]-nx,v[1]-nz),
                     (v[0]+nx,v[1]+nz),(u[0]+nx,u[1]+nz)],y-.029,'honey' if j%3 else 'bone')
    glass(g,[radial(tau*i/12,r*.14) for i in range(12)],y-.026,'topaz')


def nave(g):
    # Nave roof rises behind the rose; ashlar ends and inset eaves leave a deep shadow line.
    g.box(0,-.05,.29,1.54,3.1,1.58,'ashlar')
    g.front([(-.84,1.84),(.84,1.84),(0,2.67)],-1.56,3.13,'peacock')
    for s in (-1,1):
        for row in range(5):
            u=(row+.5)/5
            a=.834*(1-u)
            g.stick((s*a,-1.54,1.857+.828*u),(s*a,1.58,1.857+.828*u),.019,
                    'slateedge',n=4)
    g.stick((0,-1.58,2.685),(0,1.6,2.685),.047,'honey',n=6)
    facade(g)
    rear=Joinery()
    rear.front([(-.77,.29),(.77,.29),(.77,1.84),(0,2.66),(-.77,1.84)],0,.105,'ashlar')
    for i in (-1,0,1):
        window(rear,i*.43,-.018,.65,.286,1.06-.14*abs(i))
    rose(rear,0,-.022,2.05,.205)
    place(g,rear,0,1.567,0,pi)
    for sign in (-1,1):
        side=Joinery()
        for n in range(5):
            window(side,(n-2)*.535,0,1.04,.287,.715)
        place(g,side,sign*.772,0,0,sign*pi/2)


def arcade(g,n,length):
    """An open, walkable cloister with actual light between the colonnettes."""
    step=length/n
    for k in range(n+1):
        x=k*step-length/2
        spun(g,x,0,[(.292,.078),(.350,.074),(.389,.050),(.696,.036),(.724,.053),
                      (.749,.067)],6,['ivory','bone','ivory','bone','pale'],pi/6)
    for k in range(n):
        x=(k+.5)*step-length/2
        arch(g,x,-.055,.741,step*.42,.747,.20,.048,.16,'ivory',True)
    g.box(0,.024,.984,length+.14,.18,.068,'bone')
    g.front([(-length/2-.09,1.03),(length/2+.09,1.03),(length/2+.09,1.074),
             (-length/2-.09,1.074)],-.118,.56,'lapis')
    g.rings([[(-length/2-.09,yy,zz),(length/2+.09,yy,zz),(length/2+.09,yy,zz+.032),
              (-length/2-.09,yy,zz+.032)] for yy,zz in [(-.125,1.067),(.46,1.367)]],'peacock')
    g.box(0,-.12,1.052,length+.18,.031,.029,'honey')


def wings(g):
    for side in (-1,1):
        gallery=Joinery()
        arcade(gallery,8,3.18)
        place(g,gallery,side*1.923,.01,0,side*pi/2)
        for end in (-1,1):
            wing=Joinery()
            arcade(wing,2,.878)
            place(g,wing,side*1.233,end*1.607,0,0 if end<0 else pi)
        g.box(side*1.104,.02,.296,.708,2.97,.984,'ashlar')
        for by in (-.90,.94):
            buttress(g,side,by)
        # The cross aisle meets the cloister under a projecting stained-glass gable.
        transept=Joinery()
        transept.front([(-.43,1.035),(.43,1.035),(.43,1.62),(0,2.13),(-.43,1.62)],
                       0,.72,'ashlar')
        for s in (-1,1):
            transept.stick((s*.46,-.022,1.61),(0,-.022,2.15),.062,'pale',n=4)
            transept.stick((s*.46,.69,1.61),(0,.69,2.15),.068,'slateedge',n=4)
            surface(transept,[(s*.46,0,1.64),(s*.46,.70,1.64),(0,.70,2.16),(0,0,2.16)],
                    (s,0,1),'lapis')
        rose(transept,0,-.012,1.60,.276)
        place(g,transept,side*1.75,.02,0,side*pi/2)


def end_piers(g):
    # Front and rear flying arches leave a clear central processional axis.
    for end in (-1,1):
        for side in (-1,1):
            toe=Vector((side*1.01,end*1.981,1.02))
            spring=Vector((side*.69,end*1.55,1.91))
            x,y,_=toe
            clipped(g,x,y,.29,.20,.23,.69,'ivory',.033)
            clipped(g,x,y,.96,.235,.255,.076,'pale',.032)
            needle(g,x,y,1.03,.098,.425)
            transverse=Vector((.054,side*end*.039,0))
            prev=None
            for k in range(7):
                u=k/6
                upper=toe.lerp(spring,u)
                lower=upper-Vector((0,0,.145+.055*cos(pi*u*2)))
                loop=[lower-transverse,lower+transverse,upper+transverse,upper-transverse]
                if prev:
                    g.solid(prev+loop,[(j,(j+1)%4,(j+1)%4+4,j+4) for j in range(4)],
                            'bone' if k%3 else 'ivory')
                prev=loop


def buttress(g,side,y):
    x=side*1.538
    clipped(g,x,y,.29,.219,.214,.84,'ashlar',.023)
    clipped(g,x,y,1.12,.243,.245,.083,'bone',.023)
    spun(g,x,y,[(1.19,.105),(1.74,.080),(1.775,.096)],4,['ivory','bone'],pi/4)
    needle(g,x,y,1.77,.101,.43)
    for level in (0,.325):
        # Slender curved voussoirs rise from the outer pier to the nave. Hollow soffits
        # remain visible even when the camera looks through both ranks of flying arches.
        steps=8
        for i in range(steps):
            def section(u):
                px=side*(1.554-.827*u)
                top=1.319+level+.743*u
                bottom=1.126+level+.805*sin(u*pi/2)**.74
                return [(px,y+v,z) for v,z in [(-.060,bottom),(.060,bottom),(.060,top),(-.060,top)]]
            u,v=i/steps,(i+1)/steps
            # Neighbouring voussoirs share their cross-section; only the four long faces show.
            points=section(u)+section(v)
            g.solid(points,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],'ivory' if i%3 else 'bone')
        g.stick((side*1.56,y,1.328+level),(side*.727,y,2.077+level),.044,'bone',n=4)


def bell_tower(g,x,y):
    clipped(g,x,y,.29,.49,.49,.93,'ashlar',.055)
    clipped(g,x,y,1.197,.54,.54,.075,'bone',.035)
    clipped(g,x,y,1.265,.438,.438,.795,'ivory',.033)
    for face in range(4):
        a=face*pi/2
        part=Joinery()
        window(part,0,-.007,1.37,.18,.50)
        place(g,part,x+.220*sin(a),y-.220*cos(a),0,a)
    clipped(g,x,y,2.035,.535,.535,.088,'bone',.029)
    for dx in (-.176,.176):
        for dy in (-.176,.176):
            spun(g,x+dx,y+dy,[(2.12,.056),(2.17,.064),(2.21,.049),(2.507,.044),
                              (2.548,.066)],6,['ivory','bone','ivory','bone'],pi/6)
    for face in range(4):
        angle=face*pi/2
        part=Joinery()
        arch(part,0,-.020,2.53,.143,2.54,.152,.050,.076,'bone',True)
        place(g,part,x+.178*sin(angle),y-.178*cos(angle),0,angle)
    spun(g,x,y,[(2.198,.139),(2.218,.141),(2.268,.097),(2.40,.075),(2.432,.034)],
         12,['oldgold','bellmetal','honey','bellmetal'])
    g.stick((x,y,2.397),(x,y,2.723),.023,'dado',n=5)
    clipped(g,x,y,2.724,.522,.522,.075,'bone',.026)
    spun(g,x,y,[(2.792,.337),(2.854,.291),(3.514,.047),(3.569,.011)],4,
         ['slateedge','peacock','honey'],pi/4)
    for k in range(4):
        a=pi/4+k*pi/2
        g.stick((x+.290*cos(a),y+.290*sin(a),2.856),
                (x+.036*cos(a),y+.036*sin(a),3.517),.016,'honey',n=4)
        needle(g,x+.294*cos(a),y+.294*sin(a),2.79,.029,.176)
    needle(g,x,y,3.55,.034,.18)


def cupola(g):
    y=.20
    a0=-pi/2-pi/8
    spun(g,0,y,[(1.86,.951),(2.482,.951),(2.522,1.012),(2.596,1.017),(2.630,.978),
                 (3.153,.978),(3.176,1.045),(3.255,1.045),(3.281,.998)],8,
         ['ashlar','ivory','portico','bone','ivory','bone','ashlar','honey'],a0)
    for k in range(8):
        a=k*pi/4
        radius=.978*cos(pi/8)
        face=Joinery()
        for u in (-.186,.186):
            window(face,u,-.008,2.673,.269,.407)
        for u in (-.362,0,.362):
            spun(face,u,-.013,[(2.622,.052),(2.683,.043),(3.087,.030),(3.112,.051),
                                (3.148,.056)],7,['bone','ivory','bone','pale'])
        place(g,face,radius*sin(a),y-radius*cos(a),0,a)
    steps, courses = 32,9
    profile=[(3.25+.79*sin(v*pi/2),.987*cos(v*pi/2)) for v in
             [j/(courses+1) for j in range(courses+1)]]
    # Broad hammered-gold fields, divided at the octagon's load-bearing stone piers.
    for j,((z0,r0),(z1,r1)) in enumerate(zip(profile,profile[1:])):
        for i in range(steps):
            a=a0+tau*i/steps
            b=a+tau/steps
            def ring(angle,r,z):
                return (r*cos(angle),y+r*sin(angle),z)
            points=[ring(a,r0,z0),ring(b,r0,z0),ring(b,r1,z1),ring(a,r1,z1)]
            tint='domelit' if i%4 in (0,1) else 'domeshell'
            surface(g,points,(cos((a+b)/2),sin((a+b)/2),j/courses),tint)
            if j in (2,5,7):
                surface(g,[ring(a,r0+.003,z0),ring(b,r0+.003,z0),ring(b,r0+.001,z0+.009),
                           ring(a,r0+.001,z0+.009)],(cos(a),sin(a),.4),'oldgold')
    for i in range(8):
        a=a0+i*pi/4
        for (za,ra),(zb,rb) in zip(profile,profile[1:]):
            g.stick((ra*cos(a),y+ra*sin(a),za),(rb*cos(a),y+rb*sin(a),zb),.037,'shine',n=4)
    spun(g,0,y,[(4.024,.171),(4.082,.171),(4.095,.146),(4.235,.144),(4.265,.175),
                (4.312,.145),(4.38,.057)],8,['honey','shine','recess','bone','honey','leafgold'],a0)
    for i in range(8):
        a=a0+i*pi/4
        g.stick((.145*cos(a),y+.145*sin(a),4.087),(.145*cos(a),y+.145*sin(a),4.241),
                .025,'bone',n=5)
    spun(g,0,y,[(4.366,.040),(4.405,.049),(4.432,.027),(4.452,.016)],10,
         ['honey','shine','honey'])
    g.stick((0,y,4.443),(0,y,4.60),.020,'honey',n=6)
    g.stick((-.058,y,4.547),(.058,y,4.547),.020,'honey',n=5)


def build(directory):
    reset_scene()
    g=Joinery()
    foundation(g)
    nave(g)
    wings(g)
    end_piers(g)
    for x in (-1.652,1.652):
        for y in (-1.364,1.364):
            bell_tower(g,x,y)
            heraldry=Joinery()
            crest_banner(heraldry,0,0,1.98,.32,.91)
            angle=pi if y>0 else 0
            place(g,heraldry,x,y+(.24 if y>0 else -.24),0,angle)
    drum=Joinery()
    cupola(drum)
    # Broaden the octagonal drum above the nave and lengthen the gilded ribs above its cornice.
    for p in drum.verts:
        p.x*=1.23
        p.y=.20+(p.y-.20)*1.23
        p.z+=max(0,min(.79,p.z-3.25))*.27
    place(g,drum,0,0)
    height=max(p.z for p in g.verts)
    for p in g.verts:
        p.x*=6.75/4.72
        p.y*=6.75/4.72
        p.z*=8.20/height
    model=finish_building(g,ID,COLORS)
    model.data.calc_loop_triangles()
    triangles=len(model.data.loop_triangles)
    print(f'{ID}: {triangles:,} triangles',flush=True)
    if triangles>34_000:
        raise ValueError('Imperial cathedral exceeds its monument budget')
    directory.mkdir(parents=True,exist_ok=True)
    export_glb(str(directory/(ID+'.glb')),export_yup=True,export_tangents=True,export_vertex_color='ACTIVE')


if __name__=='__main__':
    directory,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/buildings')
    for _ in selected_assets((ID,),only,key=str):
        build(directory)
