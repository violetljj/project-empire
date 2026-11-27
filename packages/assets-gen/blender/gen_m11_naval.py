"""Harbour miniatures and ship dispatch. The command-line directory is the models root."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mathutils import Vector
from building_craft import Joinery, barrel, pennant
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from m9c_eco_helpers import finish_building
from royal_masonry import clipped, place, spun


PAINT = {
    'tide': ('696e62', 'granite'), 'weed': ('75785d', 'stone'),
    'salt': ('c7b89e', 'stone'), 'sandstone': ('c1a17e', 'stone'),
    'ocher': ('b59672', 'stone'), 'pearl': ('e4cfaa', 'stone'),
    'seaash': ('ab9c89', 'stone'), 'ironwood': ('534837', 'bark'),
    'tar': ('493c36', 'wood'), 'lumber': ('b58857', 'wood'),
    'drift': ('c29b6e', 'wood'), 'washed': ('967756', 'wood'),
    'copper': ('9e7149', 'bronze'), 'reed': ('cfb684', 'rope'),
    'oldnet': ('977c58', 'rope'), 'brine': ('42696c', 'shingle'),
    'seaslate': ('627c80', 'shingle'), 'wave': ('4f737c', 'shingle'),
}


def poly_ring(g, x, y, z, major, minor, pigment, vertical=False, n=14):
    """A forged mooring eye or a coil of hemp."""
    start=len(g.verts)
    for i in range(n):
        a=tau*i/n
        for j in range(5):
            b=tau*j/5
            rad=major+minor*.5*cos(b)
            u,v,h=rad*cos(a),rad*sin(a),minor*.5*sin(b)
            g.verts.append(Vector((x+u,y-h,z+v) if vertical else (x+u,y+v,z+h)))
    for i in range(n):
        for j in range(5):
            face=[start+(u%n)*5+(v%5) for u,v in ((i,j),(i+1,j),(i+1,j+1),(i,j+1))]
            g.faces.append(tuple(face))
            g.materials.append(pigment)


def pennon(g, x, y, z, width, drop):
    # Alternating belly and hollow survive at both front and rear views of the forked flag.
    run = [(0, 0, 0, 1), (.27, -.13, -.02, 1.04), (.56, -.04, -.14, .86),
           (.77, .14, -.16, .40), (1, .28, -.19, .22)]
    def point(u, bend, top, v):
        return x+u*width, y+bend*drop, z+(top-v)*drop
    for i in range(len(run)-1):
        a, b = run[i:i+2]
        def panel(v0, v1, pigment, offset=0):
            p = [point(*t[:3], v*t[3]) for t,v in ((a,v0),(b,v0),(b,v1),(a,v1))]
            g.rings([[(xx,yy+offset,zz) for xx,yy,zz in p],
                     [(xx,yy+offset+.007,zz) for xx,yy,zz in p]], pigment)
        panel(0, 1, 'team')
        panel(.03, .073, 'brass', -.004)
        if i < 2:
            panel(.87, .93, 'brass', -.004)
    p = [point(*run[2][:3], .66), (x+.82*width,y+.09*drop,z-.82*drop),
         (x+.99*width,y+.22*drop,z-.92*drop), point(*run[2][:3], .92)]
    g.rings([p,[(xx,yy+.007,zz) for xx,yy,zz in p]],'team')


def octagon_blockwork(g, levels, n=8):
    """Lay the battered octagonal shaft in staggered, individually coloured limestone courses."""
    phase = pi/n
    for row, (z, top, r0, r1, pieces, shades) in enumerate(levels):
        g.pillar(0,0,z,r0-.012,r1-.012,top-z,'seaash',n,phase)
        for face in range(n):
            a,b = phase+face*tau/n, phase+(face+1)*tau/n
            cuts = [0] + [v for i in range(pieces) if 0 < (v := (i+.5*(row%2))/pieces) < 1] + [1]
            for j,(start,end) in enumerate(zip(cuts,cuts[1:])):
                loops = []
                for h,r in ((z+.003,r0), (top-.003,r1)):
                    def point(u,radius):
                        return ((cos(a)*(1-u)+cos(b)*u)*radius,
                                (sin(a)*(1-u)+sin(b)*u)*radius,h)
                    loops.append([point(start+.002,r), point(end-.002,r), point(end-.002,r-.027), point(start+.002,r-.027)])
                # Mortar just inside the wall closes every joint. Only the exposed
                # stone face and its top lip are visible at the sea-battered seams.
                points=loops[0]+loops[1]
                g.solid(points,[(0,1,5,4),(4,5,6,7)],shades[(row*7+face*3+j*5)%len(shades)])


def bulb(g,x,y,z,r,pigment):
    spun(g,x,y,[(z,r*.2),(z+r*.55,r*.86),(z+r,r),(z+r*1.55,r*.75),(z+r*1.9,r*.16)],
         10,[pigment]*4)


def gallery_bay(g, index):
    """A genuine vaulted opening, with the decorative bronze muzzle on the shadowed gallery."""
    f = Joinery()
    w=.315
    for s in (-1,1):
        f.box(s*.24,.04,0,.17,.17,.285,'sandstone')
        f.bevel_box(s*.24,.04,.232,.18,.18,.062,'pearl',.012)
    for j in range(7):
        a,b=pi*j/7+.009,pi*(j+1)/7-.009
        p=[(r*cos(t),.25+r*.75*sin(t)) for t,r in ((a,.162),(b,.162),(b,.229),(a,.229))]
        f.front(p,-.042,.18,('salt','sandstone','pearl')[j%3])
    for j in range(4):
        a,b=j*pi/8,(j+1)*pi/8
        for s in (-1,1):
            p=[(s*.228*cos(t),.25+.17*sin(t)) for t in (a,b)]
            f.front([*p,(p[1][0],.44),(p[0][0],.44)],-.008,.14,'sandstone')
    f.box(0,.042,-.013,w*2,.26,.050,'pearl')
    if index%2==0:
        f.box(0,.19,.012,.19,.27,.074,'tar')
        for a,b,diam,end in ((.26,.08,.116,.094),(.08,-.061,.10,.082),(-.061,-.110,.084,.092),
                             (-.106,-.139,.10,.102)):
            f.stick((0,a,.135),(0,b,.135+(a-b)*.035),diam,'copper' if b>.03 else 'brass',end,n=12)
        f.stick((0,-.137,.136),(0,-.141,.136),.068,'dusk',n=12)
    yaw=tau*index/8
    place(g,f,.711*sin(yaw),-.711*cos(yaw),1.70,yaw)


def harbor_fort(g):
    # Broad, salt-stained quay and a barred watergate, as on the reference front elevation.
    for width,z,height,ink in ((1.86,0,.12,'tide'),(1.79,.11,.115,'weed'),(1.76,.209,.064,'salt')):
        edge=width/2
        cut=.61
        clipped(g,0,(edge-cut)/2,z,width,edge+cut,height,ink,.08)
        for sign in (-1,1):
            clipped(g,sign*(edge+.248)/2,-(edge+cut)/2,z,edge-.248,edge-cut+.03,height,ink,.035)
    for i in range(4):
        g.box(0,-.91+i*.071,.02,.49,.086,(i+1)*.057,'salt' if i%2 else 'sandstone')
    shades = ('salt','ocher','sandstone','seaash','sandstone','pearl')
    levels = []
    for i in range(11):
        z=.25+i*.122
        lo=.87-.127*i/11
        levels.append((z,z+.122,lo,lo-.127/11,3,('team',) if i==9 else shades))
    octagon_blockwork(g,levels)
    f = Joinery()
    gate=[(-.185,0),(.185,0),(.185,.38)]+[(.185*cos(j*pi/10),.38+.165*sin(j*pi/10)) for j in range(1,11)]
    f.front(gate,-.015,.03,'dusk')
    for s in (-1,1):
        for j in range(4):
            f.box(s*.208,-.036,.096*j,.050,.072,.091,'sandstone' if j%2 else 'pearl')
    for j in range(9):
        a,b=pi*j/9+.01,pi*(j+1)/9-.01
        f.front([(r*cos(t),.38+r*.88*sin(t)) for t,r in ((a,.185),(b,.185),(b,.24),(a,.24))],-.071,.080,'salt' if j%2 else 'pearl')
    for j in range(-3,4):
        x=j*.049
        f.box(x,-.044,.012,.013,.016,.36+.147*max(0,1-(x/.183)**2)**.5,'wood')
    for j in range(4):
        f.box(0,-.043,.055+j*.108,.355,.017,.013,'oak')
    place(g,f,0,-.786,.265)
    for i in range(8):
        yaw=i*pi/4
        f=Joinery()
        if i%2 == 0:
            f.box(0,.0,-.015,.056,.025,.163,'dusk')
            f.box(0,-.006,-.040,.093,.055,.027,'pearl')
        place(g,f,.751*sin(yaw),-.751*cos(yaw),.975,yaw)
    for i in range(4):
        f=Joinery()
        for x in (-.60,.60):
            f.box(x,0,.086,.052,.045,.076,'copper')
            poly_ring(f,x,-.025,.073,.041,.015,'copper',True,10)
        place(g,f,.889*sin(i*pi/2),-.889*cos(i*pi/2),.035,i*pi/2)
    spun(g,0,0,[(1.575,.75),(1.596,.781),(1.652,.801),(1.671,.813),(1.704,.798)],
         8,['sandstone','seaash','pearl','salt'],pi/8)
    g.pillar(0,0,1.70,.52,.50,.443,'dusk',8)
    for i in range(8):
        gallery_bay(g,i)
    spun(g,0,0,[(2.124,.766),(2.146,.79),(2.185,.85),(2.226,.861),(2.258,.851)],
         8,['ocher','seaash','pearl','salt'],pi/8)
    for i in range(8):
        f=Joinery()
        f.box(0,0,-.008,.64,.077,.075,'salt')
        for s in (-1,1):
            f.box(s*.23,-.008,.06,.135,.09,.112,'sandstone')
            f.box(s*.23,-.008,.157,.154,.111,.045,'pearl')
        for x in (-.22,0,.22):
            f.front([(x-.04,-.013),(x+.04,-.013),(x+.04,-.086),(x,-.116),(x-.04,-.086)],.014,.048,'sandstone')
        yaw=tau*i/8
        place(g,f,.748*sin(yaw),-.748*cos(yaw),2.255,yaw)
    # Slate and bronze lantern, with glowing honey panes and a raised watch gallery.
    spun(g,0,0,[(2.253,.30),(2.274,.337),(2.321,.302),(2.469,.268),(2.492,.321),
                (2.516,.308)],10,['seaash','pearl','sandstone','pearl','copper'])
    spun(g,0,0,[(2.51,.239),(2.549,.25),(2.744,.254),(2.777,.258)],
         8,['copper','glasshoney','copper'],pi/8)
    for i in range(8):
        a=pi/8+i*pi/4
        x,y=cos(a)*.251,sin(a)*.251
        g.stick((x,y,2.535),(x,y,2.775),.023,'copper',n=5)
        for z in (2.527,2.594):
            g.stick((cos(a)*.308,sin(a)*.308,z),(cos(a+pi/4)*.308,sin(a+pi/4)*.308,z),.018,'copper',n=5)
        g.stick((cos(a)*.308,sin(a)*.308,2.51),(cos(a)*.308,sin(a)*.308,2.594),.021,'iron')
    spun(g,0,0,[(2.772,.285),(2.80,.29),(2.826,.241),(2.965,.106),(2.983,.069)],
         8,['brass','copper','brine','copper'],pi/8)
    for i in range(8):
        a=pi/8+i*pi/4
        g.stick((cos(a)*.24,sin(a)*.24,2.824),(cos(a)*.106,sin(a)*.106,2.965),.014,'brass',n=4)
    bulb(g,0,0,2.98,.058,'copper')
    g.stick((0,0,3.04),(0,0,3.25),.021,'brass',.014,n=7)
    pennon(g,0,0,3.227,.62,.148)
    bulb(g,0,0,3.237,.014,'brass')


def timber_yard(g):
    # Space between the exposed piles lets the underlying terrain supply the waterline.
    for y in (-.95,.06,1.17):
        g.box(0,y,.205,2.72,.095,.096,'tar')
        for i,x in enumerate((-1.30,-.74,-.13,.54,1.30)):
            r=.073 if y==.06 else .083
            spun(g,x,y,[(0,r*.94),(.082,r*1.03),(.15,r),(.405,r*.91),(.43,r*.78)],8,
                 ['weed','ironwood','wood','drift'],pi/8)
            if y!=.06 and i!=1:
                for k in range(3):
                    g.pillar(x,y,.294+k*.020,r*1.04,r*1.04,.016,'reed',10)
        for x in (-.98,-.32,.34,1):
            g.stick((x-.17,y,.098),(x+.13,y,.254),.062,'washed')
    for x in (-1.21,-.50,.18,.97):
        g.box(x,.108,.267,.071,2.32,.071,'wood')
    for i in range(24):
        x=-1.327+i*.115
        # Stagger a single end joint per board; small breaks catch sunlight along the cap.
        split=(.12,.55,-.36,-.69)[i%4]
        for j,(a,b) in enumerate(((-1.05,split-.002),(split+.002,1.268))):
            g.box(x,(a+b)/2,.328,.112,b-a,.060,('washed','lumber','drift','oak')[(i*3+j)%4])
    for y in (-1.045,1.255):
        g.box(0,y,.279,2.78,.060,.091,'oak')


def shakes(g,x,y,z,w,d,rise):
    # Hand-split cedar shingles, offset on each row and following the two roof planes.
    for side in (-1,1):
        def pt(xpos,t,lift):
            return x+xpos*w,y+side*d*.5*t,z+rise*(1-t)+lift
        p=[pt(-.5,0,0),pt(.5,0,0),pt(.5,1,0),pt(-.5,1,0)]
        g.rings([p,[(a,b,c-.035) for a,b,c in p]],'tar')
        for row in range(5):
            cuts=[-.5]+[v for j in range(9) if -.5 < (v := -.5+(j+.5*(row%2))/8) < .5]+[.5]
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                t0,t1=row/5,(row+1)/5
                a+=.001
                b-=.001
                lip=.012+.008*((j+row*3)%4)/4
                p=[pt(a,t0,.005),pt(b,t0,.005),pt(b,t1,lip),pt((a+b)/2,t1+.013,lip),pt(a,t1,lip)]
                g.rings([p,[(u,v,h-.012) for u,v,h in p]],('washed','oak','lumber','shakehoney','shakeshade')[(j*7+row*3)%5])
        for side_x in (-.5,.5):
            g.stick(pt(side_x,0,.014),pt(side_x,1,-.006),.054,'wood')
    g.stick((x-w*.52,y,z+rise+.02),(x+w*.52,y,z+rise+.02),.054,'lumber',n=6)


def crate(g,x,y,z,w=.22):
    g.bevel_box(x,y,z,w,w*.86,w*.82,'washed',.014)
    for side in (-1,1):
        yy=y+side*w*.435
        for u in (-.43,.43):
            g.box(x+u*w,yy,z,.028,.030,w*.82,'oak')
        for v in (0,.68):
            g.box(x,yy,z+v*w,w,.032,.028,'lumber')
        g.stick((x-w*.39,yy-.012,z+.018),(x+w*.39,yy-.012,z+w*.76),.027,'lumber')


def storehouse(g):
    x,y=-.46,.51
    half=.734
    g.box(x,y,.388,half*2,1.08,.843,'plaster')
    for s in (-1,1):
        yy=y+s*.543
        for z in (.405,.615,1.180):
            g.box(x,yy,z,half*2+.044,.059,.057,'tar')
        for xx in (x-half,x,x+half):
            g.box(xx,yy,.39,.065,.077,.85,'wood')
        for sign in (-1,1):
            xx=x+sign*half
            g.stick((xx,yy,.64),(xx,y+.12*s,1.19),.046,'oak')
    for xx in (x-half,x+half):
        p=[(xx-.028,y-.54,1.22),(xx-.028,y+.54,1.22),(xx-.028,y,1.60)]
        g.rings([p,[(a+.056,b,c) for a,b,c in p]],'plaster')
    fy=y-.562
    g.box(x,fy,.395,.55,.035,.66,'tar')
    for i in range(6):
        g.box(x+(i-2.5)*.085,fy-.024,.404,.082,.027,.63,'wood' if i%2 else 'washed')
    g.box(x,fy-.044,.838,.52,.036,.033,'iron')
    for xx in (x-.50,x+.50):
        g.box(xx,fy-.018,.695,.281,.035,.292,'wood')
        g.box(xx,fy-.039,.726,.221,.028,.228,'dusk')
        for u in (-.04,.04):
            g.box(xx+u,fy-.057,.725,.014,.014,.232,'lumber')
        g.box(xx,fy-.060,.828,.226,.014,.014,'lumber')
    shakes(g,x,y,1.225,1.65,1.29,.43)
    xx,yy=x-.46,y+.21
    g.bevel_box(xx,yy,1.47,.156,.203,.36,'seaash',.01)
    g.bevel_box(xx,yy,1.812,.182,.224,.054,'salt',.012)
    g.box(xx,yy,1.865,.093,.144,.004,'dusk')
    # The front awning has separately cut scallops, stitched seams and a gold valance.
    for xx in (x-.62,x+.62):
        g.stick((xx,-.517,.391),(xx,-.517,1.155),.041,'oak')
        g.stick((xx,-.517,.948),(xx,fy,1.302),.037,'lumber')
    for i in range(8):
        xa=x-.67+i*.1675
        def point(u,v):
            return xa+.1675*u,fy-.508*v,1.354-.174*v-.042*sin(pi*v)-.018*sin(pi*u)*v
        for j in range(3):
            p=[point(u,v) for u,v in ((0,j/3),(1,j/3),(1,(j+1)/3),(0,(j+1)/3))]
            g.rings([p,[(a,b,c-.009) for a,b,c in p]],'team')
        a,b=point(0,1),point(1,1)
        p=[a,b,(b[0]-.012,b[1],b[2]-.046),(xa+.084,a[1]-.006,a[2]-.078),(a[0]+.012,a[1],a[2]-.046)]
        g.rings([p,[(u,v+.012,h) for u,v,h in p]],'team')
        for s,t in zip(p[2:],p[3:]):
            g.stick(s,t,.012,'brass',n=4)
    g.stick((x,-.48,1.175),(x,-.48,1.064),.013,'copper',n=6)
    spun(g,x,-.48,[(.961,.029),(.98,.054),(1.041,.049),(1.067,.022)],6,['copper','glasshoney','copper'])
    for i,(xx,yy) in enumerate(((-1.05,-.34),(-.83,-.35),(.09,-.38),(.09,.99))):
        crate(g,xx,yy,.391,.205+.021*(i%3))
    crate(g,-1.061,-.334,.559,.166)


def crane(g):
    x,y=.76,.30
    for xx in (x-.155,x+.155):
        for yy in (y-.23,y+.23):
            g.stick((xx,yy,.392),(x+(xx-x)*.48,y+(yy-y)*.54,1.79),.094,'wood',.070)
        g.stick((xx,y-.21,.46),(xx,y+.16,1.32),.068,'lumber')
        g.stick((xx,y+.21,.46),(xx,y-.16,1.32),.068,'washed')
    g.box(x,y,.418,.48,.59,.082,'tar')
    g.box(x,y,1.27,.41,.39,.095,'lumber')
    for xx in (x-.115,x+.115):
        g.stick((xx,y,1.28),(xx+.41,y-.09,2.211),.099,'oak',.061)
        g.stick((xx,y,1.744),(xx+.41,y-.09,2.211),.076,'wood')
    g.stick((x-.215,y,.79),(x+.215,y,.79),.202,'ironwood',n=12)
    for i in range(8):
        g.stick((x-.143+i*.037,y,.79),(x-.114+i*.037,y,.79),.219,'reed',n=12)
    for s in (-1,1):
        g.stick((x+s*.159,y,.79),(x+s*.182,y,.79),.267,'wood',n=12)
    a=(x+.41,y-.09,2.211)
    for off in (-.021,.021):
        g.stick((x+off,y-.099,.8),(x+off,y-.047,1.84),.018,'reed',n=5)
        g.stick((x+off,y-.047,1.84),(a[0]+off,a[1],a[2]),.017,'reed',n=5)
    g.stick((a[0]-.155,a[1],a[2]),(a[0]+.155,a[1],a[2]),.122,'ironwood',n=10)
    g.stick(a,(a[0],a[1],1.58),.023,'reed',n=5)
    crate(g,a[0],a[1],1.18,.239)
    for sx in (-1,1):
        for sy in (-1,1):
            g.stick((a[0]+sx*.120,a[1]+sy*.102,1.36),(a[0],a[1],1.583),.016,'reed',n=5)
    pennant(g,x-.09,y+.12,1.725,.48,.266)


def moored_skiff(g):
    # Open clinker sides and thwarts create a hollow visible inside the gunwales.
    x,y=-.49,-1.188
    sections=[(-.52,.018,.09),(-.34,.128,.037),(0,.157,.017),(.34,.116,.031),(.55,.018,.102)]
    def plank(u,s,t):
        length,beam,lift=u
        return (x+length,y+s*beam*(.32+.68*t),.028+lift+.14*t)
    for s in (-1,1):
        for i,(a,b) in enumerate(zip(sections,sections[1:])):
            for j in range(3):
                q=[plank(u,s,t) for u,t in ((a,j/3),(b,j/3),(b,(j+1)/3),(a,(j+1)/3))]
                g.rings([q,[(xx,yy-.012*s,zz) for xx,yy,zz in q]],
                        ('tar','brine','oak')[j])
            g.stick(plank(a,s,1),plank(b,s,1),.026,'drift')
            p=[plank(a,-1,0),plank(b,-1,0),plank(b,1,0),plank(a,1,0)]
            if s==1:
                g.rings([p,[(xx,yy,zz+.019) for xx,yy,zz in p]],'washed')
    for xx,width in ((-.25,.208),(.010,.263),(.27,.195)):
        g.box(x+xx,y,.135,.068,width,.019,'drift')
    g.stick(plank(sections[-1],1,1),(-.13,-.95,.404),.014,'reed',n=5)


def dock(g):
    timber_yard(g)
    storehouse(g)
    crane(g)
    moored_skiff(g)
    for x,y,r,h in ((.46,-.54,.12,.265),(.70,-.74,.09,.215),(.98,.95,.13,.29),(-1.15,.97,.09,.20)):
        barrel(g,x,y,.389,r,h)
    for i in range(4):
        poly_ring(g,-.95,-.77,.405+i*.005,.055+.022*i,.021,'reed',n=12)
    # Knot mesh on the seaward fascia, with a sagging chain line between two bollards.
    def knot(u,v):
        return .56+.66*u,-1.059-.023*sin(pi*u)*v,.399-.12*sin(pi*u)-.081*v-.088*sin(pi*u)*v
    for row in range(3):
        for col in range(8):
            a,b=col/8,(col+1)/8
            g.stick(knot(a,row/3),knot(b,(row+1)/3),.013,'reed',n=4)
            g.stick(knot(b,row/3),knot(a,(row+1)/3),.013,'oldnet',n=4)


BUILDINGS={'dock':(dock,(2.84,2.84,2.35)), 'harbor_fort':(harbor_fort,(1.86,1.86,3.25))}
SHIPS=('fishing_boat','transport_ship','war_galley','fire_ship','demolition_raft','cannon_galleon')


def build_building(name,path):
    reset_scene()
    g=Joinery()
    sculpt,size=BUILDINGS[name]
    sculpt(g)
    lo,hi=[Vector(tuple(f(v[i] for v in g.verts) for i in range(3))) for f in (min,max)]
    origin=Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
    scale=Vector(tuple(size[i]/(hi[i]-lo[i]) for i in range(3)))
    g.verts=[(v-origin)*scale for v in g.verts]
    finish_building(g,name,PAINT)
    export_glb(str(path/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    directory,ids=generator_args()
    for ident in selected_assets((*BUILDINGS,*SHIPS),ids,key=str):
        if ident in BUILDINGS:
            build_building(ident,directory/'buildings')
        else:
            from m11_ships import build_ship
            build_ship(ident,directory/'units')
