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


# The M18 hulls use -Y forward, with the waterline keel at z=0.
from m11_shipyard import Hull, OPEN, beam, box, keg, mast, ring, rope, sheet
from m11_ships import shields, stern_gallery, stern_lamp


class ShipMould(Hull):
    """Retain the classic station offsets used by fittings on all ten M11 ships."""
    def __init__(self, brush, halfbeam, depth, stern):
        self.b, self.halfbeam, self.depth, self.stern = brush, halfbeam, depth, stern


def carvel_hull(mesh, halfbeam, depth, stern=.18, open_boat=False, dark=False):
    """A full hull loft with caulked plank lips, scarfs, frames and deck seams."""
    b = mesh.brush('Hull')
    mould = ShipMould(b,halfbeam,depth,stern)
    def point(y, t, side, inset=0):
        # Full bilges narrow steeply into the keel and roll in slightly at the sheer.
        w = mould.width(y) * (.09+.94*sin(pi*t*.545)**.68)
        rocker = .074*abs(y)**2.45
        return Vector((side*max(.002,w-inset),y,rocker+(mould.sheer(y)-rocker)*t))
    levels = 9
    stations=[-1+i/16 for i in range(33)]
    for side in (-1,1):
        # A continuous tarred skin seals the seams of the individual strakes.
        backing=[[point(y,k/levels,side,.008) for y in stations] for k in range(levels+1)]
        sheet(b,backing if side<0 else backing[::-1],'keel')
        for row in range(levels):
            lo,hi = row/levels,(row+1)/levels
            breaks = sorted({-1,1,*[v for j in range(5) if -1<(v:=-.99+j*.46+.12*(row%3))<1]})
            for j,(a,c) in enumerate(zip(breaks,breaks[1:])):
                start,end=a+.0006,c-.0006
                n=max(1,round((c-a)*16))
                col=('wale','keel','strake','teak')[(row+j*3)%4]
                if dark: col=('tar','keel','slate','wale')[(row+j*3)%4]
                if row==levels-1: col='honey'
                # The chine is stepped along each plank, not painted on a slab.
                loops=[]
                for i in range(n+1):
                    y=start+(end-start)*i/n
                    loops.append([point(y,lo+.002,side,.001),point(y,lo+.009,side,-.005),
                                  point(y,hi-.003,side,-.003),point(y,hi,side,.006)])
                b.sections(loops,col)
        for row,rad,tag in ((.56,.009,'keel'),(.84,.012,'honey'),(.985,.014,'wale')):
            points=[point(-1+i/12,row,side,-.009) for i in range(25)]
            for a,c in zip(points,points[1:]): b.rod(a,c,rad,rad,tag,6,OPEN)
        for k in range(23):
            y=-.94+.0854*k
            pts=[point(y,t,side,.008) for t in ((.32,.48,.66,.82,.99) if open_boat else (.74,.86,.99))]
            for a,c in zip(pts,pts[1:]): b.rod(a,c,.013,.013,'keel',6,OPEN)
            for level in (.51,.78,.927):
                x,yy,z=point(y,level,side,-.004)
                b.jewel((x,yy,z),(.005,.006,.006),'bronze' if not dark else 'iron')
    for y in (-1,1):
        outline=[point(y,i/9,-1) for i in range(10)]+[point(y,i/9,1) for i in range(9,-1,-1)]
        b.plate(outline,(0,.014,0),'wale')
        beam(b,(0,y*.981,.070),(0,y*1.02,mould.sheer(y)+.042),.029,'teak',.021,9)
    sheet(b,[[point(y,0,side) for side in (1,-1)] for y in stations],'keel')
    sheet(b,[[(-mould.width(y)*.952,y,mould.floor(y,open_boat)-.004),
              (mould.width(y)*.952,y,mould.floor(y,open_boat)-.004)] for y in stations],'keel')
    # Spiled deck boards meet the sides of the curved hull without overhang.
    across=12 if halfbeam>.29 else 9
    for k in range(across):
        x0=-.949+1.898*k/across; x1=x0+1.898/across-.008
        for a,c in ((-1,-.28+.13*(k%4)),(-.28+.13*(k%4),1)):
            def deck(y,u):
                return (u*mould.width(y),y,mould.floor(y,open_boat)+.014*(1-u*u))
            ys=[a+.001+(c-a-.002)*i/9 for i in range(10)]
            sheet(b,[[deck(y,x0),deck(y,x1)] for y in ys],('deck','teak','honey')[(k%5)//2])
    return mould


def standing_rigging(mesh,y,top,beam_width,deck_z,spread=.13):
    """Shrouds on turned deadeyes, translucent open ratlines and belaying tackle."""
    b=mesh.brush('Hull')
    for side in (-1,1):
        at=Vector((side*.013,y,top))
        foot=side*beam_width
        for dy in (-spread,0,spread):
            lo=Vector((foot,y+dy,deck_z+.04))
            b.rod(at,lo,.0045,.0065,'line',6,OPEN)
            b.rod((foot-.009,y+dy,deck_z+.032),(foot+.009,y+dy,deck_z+.032),.019,.019,'keel',10)
            for dy2 in (-.010,0,.010):
                b.rod((foot,y+dy+dy2,deck_z+.030),(foot,y+dy+dy2,deck_z-.009),
                      .0028,.0028,'rope',5,OPEN)
        for j in range(1,12):
            t=j/13
            a=Vector((foot,y-spread,deck_z+.04)).lerp(at,t)
            c=Vector((foot,y+spread,deck_z+.04)).lerp(at,t)
            b.rod(a,c,.003,.003,'rope',5,OPEN)


def canvas(mesh, name, y, foot, top, width, height, style, topsail=False):
    b=mast(mesh,name,y,foot,top,min(.33,width*.40),.028 if width<.8 else .035)
    def p(u,v,upper=False):
        # Gores, belly and scalloped edges all deform with the original sail bone.
        ripple=sin(12*pi*u)*.014*sin(pi*v)
        if style in ('square','standard'):
            span=width*(.55 if upper else 1)*(.88+.12*v)
            x=(u-.5)*span
            z=(top+.04+height*.47*v if upper else top-height*(1-v))
            z+=.045*(2*u-1)**2*(1-v)-.019*sin(u*pi*7)**2*(1-v)
            return Vector((x,y+.26*x-(.105 if upper else .16)*sin(pi*u)*sin(pi*v)-ripple,z))
        # One edge is hoisted up the mast. The foot sweeps aft.
        reach=width*(1-.979*v)
        return Vector((.24*u*reach+.035*sin(pi*u)*sin(pi*v)+ripple,
                       y+u*reach,foot+.10+height*v+.075*u*(1-v)-.031*sin(pi*u)*(1-v)))
    for high in ((False,True) if topsail else (False,)):
        for k in range(16):
            for j in range(8):
                if style=='square':
                    tag='team' if (3<=j<=4 if name=='Great square' else 6<=k<=8) else 'cream'
                elif style=='galley': tag='team' if 4<=k<=11 else 'cream'
                elif style=='fire': tag='wine' if k//3%2==0 else 'team'
                elif style=='raft': tag='team' if k<6 and j>=3 else 'canvas_ocher'
                else: tag='team' if j==0 else 'cream'
                sheet(b,[[p(u/16,v/8,high) for u in (k,k+1)] for v in (j,j+1)],tag)
        # Taped hems, vertical felled canvas seams, reef-point tails and gaskets.
        for k in range(0,17,2):
            pts=[p(k/16,v/6,high) for v in range(7)]
            for a,c in zip(pts,pts[1:]): b.rod(a,c,.0028,.0028,'rope',5,OPEN)
        for v in (0,1):
            pts=[p(k/16,v,high) for k in range(17)]
            for a,c in zip(pts,pts[1:]): b.rod(a,c,.005,.005,'rope',5,OPEN)
        for k in range(1,12):
            a=p(k/12,.42,high); b.rod(a,a+Vector((.007,-.007,-.028)),.003,.0018,'line',5)
        if style=='square': a,c=p(-.055,1,high),p(1.055,1,high)
        else: a,c=p(0,1),p(1,0)
        beam(b,a,c,.015 if high else .019,'honey',.010 if high else .014,10)
        if name=='Great square':
            diamond=[p(u,v) for u,v in ((.5,.41),(.564,.52),(.5,.626),(.436,.52))]
            b.plate([q+Vector((0,-.012,0)) for q in diamond],(0,.004,0),'cream')
    peak=top+(.54*height if topsail else .04)
    beam(b,(0,y,top-.02),(0,y,peak+.06),.012,'honey',.007,8)
    for k in range(5):
        def flag(t,d): return (.042*sin(t*tau),y+.23*t,peak+.056-.043*t-d*(1-.79*t)*.084)
        sheet(b,[[flag(t/5,d) for t in (k,k+1)] for d in (0,1)],'team')
    return b


def rope_coil(b,x,y,z,r,turns=5):
    points=[]
    for i in range(turns*22+1):
        t=i/22; a=t*tau; rad=r*(1-.72*t/turns)
        points.append((x+rad*cos(a),y+.78*rad*sin(a),z+.002*t))
    for a,c in zip(points,points[1:]): b.rod(a,c,.004,.004,'rope',5,OPEN)


def cask_staves(b,x,y,z,r,h):
    for k in range(16):
        a,c=k*tau/16+.004,(k+1)*tau/16-.004
        levels=[(z+h*t,r*s) for t,s in ((0,.78),(.14,.91),(.38,1),(.62,1),(.86,.91),(1,.78))]
        rows=[[(x+rad*cos(t),y+rad*sin(t),zz) for t in (a,(a+c)/2,c)] for zz,rad in levels]
        sheet(b,rows,('wale','strake','teak','honey')[(k*7)%4])
    for t,s in ((.12,.90),(.27,.97),(.72,.97),(.88,.90)):
        ring(b,x,y,z+h*t,r*s,.006,'iron',24)
    b.loft([(x,y,z+h-.006,.79*r,.79*r),(x,y,z+h,.775*r,.775*r)],'teak',24)
    for k in (-1,0,1):
        yy=k*r*.31; xx=(max(0,(r*.74)**2-yy**2))**.5
        b.rod((x-xx,y+yy,z+h+.001),(x+xx,y+yy,z+h+.001),.002,.002,'keel',5,OPEN)


def dressing(mesh,h,y,qty=1):
    b=mesh.brush('Hull'); z=h.floor(y)
    for side in (-1,1):
        x=side*h.width(y)*.72
        for j in range(qty):
            yy=y+j*.11
            box(b,x,yy,z+.021,.034,.047,.050,'teak')
            b.rod((x-.037,yy,z+.052),(x+.037,yy,z+.052),.012,.012,'honey',8)
    rope_coil(b,h.width(y)*.34,y,z+.019,.070)


def fishing_fittings(mesh,h):
    b=mesh.brush('Hull')
    for y in (-.69,-.22,.30,.67):
        box(b,0,y,h.sheer(y)-.077,h.width(y)*1.80,.085,.028,'honey')
    for i,(x,y) in enumerate(((-.10,-.43),(.105,-.46))):
        z=h.floor(y,True)
        keg(b,x,y,z,.086,.128,True)
        for j in range(5):
            yy=y+(j-2)*.018
            b.loft([(x,yy,z+.118,.042,.011),(x,yy,z+.135,.051,.010),(x,yy,z+.142,.031,.007)],'silver',10)
            b.plate([(x+.037,yy,z+.132),(x+.067,yy-.009,z+.145),(x+.068,yy+.009,z+.146)],(0,0,.005),'silver')
    a=Vector((.03,.54,.36)); c=Vector((.35,1.02,.70))
    beam(b,a,c,.022,'honey',.013,9)
    def net(u,v):
        return (.09+.26*u+.045*sin(pi*v),.66+.36*u-.034*v,.39+.31*u-v*(.023+.25*sin(pi*u)))
    for j in range(8):
        for k in range(12):
            for s in (0,1):
                a,c=net((k+s)/12,j/8),net((k+1-s)/12,(j+1)/8)
                b.rod(a,c,.0028,.0028,'line',4,OPEN)
    for k in range(9):
        x,y,z=net(k/8,0); b.jewel((x,y,z),(.014,.019,.011),'honey')
    rope_coil(b,-.106,.45,h.floor(.45,True)+.02,.082)


def sweeps(mesh,h,count,reach):
    for s in (-1,1):
        name='Oars port' if s<0 else 'Oars starboard'
        mesh.bone(name,(s*.20,0,.225),'Hull'); b=mesh.brush(name)
        for i in range(count):
            y=-.72+i*1.36/(count-1)
            a=(s*(h.width(y)-.04),y,h.sheer(y)-.005); c=(s*reach,y+.14,.039)
            end=Vector(a).lerp(Vector(c),.83)
            b.rod(a,end,.011,.009,'honey',8)
            b.plate([end+Vector((0,-.012,.002)),(c[0],c[1]-.022,.02),
                     (c[0]+s*.025,c[1]+.009,.018),end+Vector((0,.012,.012))],(0,0,.009),'teak')
            b.rod((a[0],y-.018,a[2]-.016),(a[0],y-.018,a[2]+.028),.008,.006,'bronze',7)


def floating_timber(mesh):
    b=mesh.brush('Hull')
    for k in range(7):
        x=(k-3)*.118; L=.91+.034*(k*5%4)
        loops=[[(x+r*cos(t*tau/18),y,.075+r*sin(t*tau/18)) for t in range(18)]
               for y,r in ((-L,.054),(-L+.018,.067),(-.72,.070),(.21,.069),(L-.02,.064),(L,.057))]
        b.sections(loops,'wale' if k%3 else 'barkwood')
        for s in (-1,1):
            for gy in range(2):
                r=.025+.015*gy
                for j in range(18):
                    a=j*tau/18;c=(j+1)*tau/18
                    b.rod((x+r*cos(a),s*(L+.001),.075+r*sin(a)),(x+r*cos(c),s*(L+.001),.075+r*sin(c)),
                          .002,.002,'keel',4,OPEN)
    for k in range(14):
        y=-.83+k*.126; box(b,0,y,.162,.78,.119,.033,'deck' if k%3 else 'honey')
    for y in (-.76,.72):
        box(b,0,y,.205,.88,.089,.062,'teak')
        for s in (-1,1):
            for j in range(6):
                yy=y+(j-2.5)*.013
                pts=[(s*x,yy,z) for x,z in ((.30,.240),(.429,.240),(.458,.193),(.457,.075),(.406,.011),(.342,.008))]
                for a,c in zip(pts,pts[1:]): b.rod(a,c,.007,.007,'rope',7,OPEN)
    for s in (-1,1):
        for j in range(4):
            cask_staves(b,s*.191,-.46+.316*j,.181,.113,.237)
    canvas(mesh,'Standard',-.66,.18,1.02,1.25,.715,'raft')
    standing_rigging(mesh,-.66,.91,.36,.202,.11)
    rope_coil(b,-.13,-.79,.237,.066)


def gilded_prow(b,y,z,size):
    """A gilt lion bust with a carved brow, a tiered mane and swept cheek scrolls."""
    def pt(x,yy,zz): return (x*size,y+yy*size,z+zz*size)
    for yy,zz,rx,ry,rz in ((0,0,.088,.11,.108),(-.036,.084,.10,.116,.087),(-.134,.060,.066,.082,.040)):
        b.loft([(*pt(0,yy,zz+t*rz),rx*s*size,ry*s*size) for t,s in ((-.94,.48),(-.54,.86),(0,1),(.69,.80),(1,.31))],'gilt',16)
    for s in (-1,1):
        b.jewel(pt(s*.079,-.111,.102),(.009*size,.014*size,.008*size),'tar')
        beam(b,pt(s*.052,-.121,.115),pt(s*.096,-.073,.125),.013*size,'gilt',.009*size,8)
        for j in range(7):
            a=j*pi/9-.6
            start=pt(s*.082,.02+.066*cos(a),.065+.092*sin(a))
            mid=pt(s*.098,.03+.108*cos(a),.035+.127*sin(a))
            end=pt(s*.072,.03+.147*cos(a),.021+.137*sin(a))
            b.rod(start,mid,.024*size,.022*size,'bronze' if j%3==0 else 'gilt',9,OPEN)
            b.rod(mid,end,.022*size,.002*size,'gilt',9)
        ribbon=[pt(s*x,yy,zz) for x,yy,zz in ((.02,-.25,-.081),(.066,-.14,-.061),(.097,-.02,-.027),(.105,.07,-.034),(.099,.14,-.043),(.08,.20,-.018))]
        for a,c in zip(ribbon,ribbon[1:]): b.rod(a,c,.011*size,.009*size,'gilt',8)
    b.plate([pt(0,-.238,-.08),pt(0,-.16,-.008),pt(0,-.075,.007),pt(0,.070,-.022),pt(0,.15,-.076),
             pt(0,-.06,-.093)],(.10*size,0,0),'bronze')


def grating(b,y,z,width,length):
    box(b,0,y,z,width+.018,length+.018,.024,'keel')
    for k in range(11):
        box(b,width*(k/10-.5),y,z+.030,.010,length,.010,'teak')
    for k in range(8):
        box(b,0,y+length*(k/7-.5),z+.034,width,.012,.009,'honey')


def build_ship(asset_id,outdir):
    from common_utils import make_pbr_material
    from m11_ships import fit_footprint, sail_motion, SHIP_FOOTPRINTS
    from m11_shipyard import paint, PAINT as pigments
    from pbr_craft import finish_pbr
    from unit_mesh import UnitMesh
    reset_scene()
    mesh=UnitMesh(asset_id); mesh.bone('Hull',(0,0,.11)); paint(mesh)
    mesh.palette['canvas_ocher']=make_pbr_material('Saffron canvas',(.49,.32,.12,1))
    mesh.palette['barkwood']=make_pbr_material('Raft bark',(.20,.13,.074,1))
    b=mesh.brush('Hull')
    if asset_id=='demolition_raft':
        floating_timber(mesh)
    else:
        w,depth,stern={'fishing_boat':(.34,.29,.09),'transport_ship':(.38,.35,.57),'war_galley':(.255,.275,.38),
                       'fire_ship':(.277,.284,.34),'cannon_galleon':(.32,.48,.76)}[asset_id]
        h=carvel_hull(mesh,w,depth,stern,asset_id=='fishing_boat',asset_id=='fire_ship')
        if asset_id=='fishing_boat':
            canvas(mesh,'Lateen',-.32,.21,1.24,.99,.915,'fishing'); fishing_fittings(mesh,h)
            standing_rigging(mesh,-.32,1.12,w*.86,.29,.09)
        elif asset_id=='transport_ship':
            stern_gallery(b,h,.48,.99,.60,.23)
            shields(b,h,[-.70,-.39,-.03,.32,.64],.065,True)
            grating(b,.18,h.floor(.18)+.012,.20,.25)
            canvas(mesh,'Great square',-.13,.32,1.49,1.02,.70,'square')
            standing_rigging(mesh,-.13,1.43,w,.36); dressing(mesh,h,.18)
            for s in (-1,1): cask_staves(b,s*.15,-.52,h.floor(-.52),.091,.183)
            for y in (-.04,.15): box(b,.19,y,.36,.15,.16,.12,'teak')
        elif asset_id in ('war_galley','fire_ship'):
            fire=asset_id=='fire_ship'
            canvas(mesh,'Lateen',-.29,.26,1.28,1.12,.91,'fire' if fire else 'galley')
            if fire: canvas(mesh,'Aft lateen',.53,.29,.92,.36,.49,'fire')
            standing_rigging(mesh,-.29,1.19,w,.30,.11); sweeps(mesh,h,11 if fire else 15,.56)
            if fire: gilded_prow(b,-.975,.424,.90)
            else:
                b.loft([(0,-.96,.25,.053,.07),(0,-1.0,.41,.046,.062),(0,-1.02,.51,.032,.044),
                        (0,-1.06,.54,.044,.071),(0,-1.09,.57,.039,.066)],'gilt',16)
                b.plate([(0,-1.05,.582),(0,-1.14,.573),(0,-1.219,.522),(0,-1.23,.482),(0,-1.146,.523)],(.058,0,0),'gilt')
                shields(b,h,[-.76+i*.14 for i in range(12)],.055)
            for k in range(10):
                y=-.64+k*.133
                box(b,0,y,h.sheer(y)-.020,h.width(y)*1.65,.029,.024,'teak')
            for s in (-1,1):
                for y in (.54,.79): beam(b,(s*.145,y,.29),(s*.145,y,.54),.014,'honey',sides=8)
            sheet(b,[[(u*.165,y,.54+.052*(1-u*u)) for u in (-1,-.5,0,.5,1)] for y in (.48,.67,.88)],'wine')
            dressing(mesh,h,.22)
        else:
            for y,z in ((.42,.65),(.61,.82),(.73,.97)): stern_gallery(b,h,y,.99,z,.19,True)
            for k in (-1,0,1): stern_lamp(b,k*.178,1.003,1.079,.94+(.14 if k==0 else 0))
            beam(b,(0,-.73,.46),(0,-1.37,.77),.034,'honey',.012,12)
            gilded_prow(b,-1.069,.573,.66)
            grating(b,-.30,h.floor(-.30)+.009,.22,.26)
            grating(b,.215,h.floor(.215)+.009,.23,.165)
            for k in range(8):
                def jib(u,v):
                    return (.047*u+.037*sin(pi*u)*sin(pi*v),-1.35+.78*u-.11*u*v,
                            .764+.69*u-.024*sin(pi*u)-v*u*.77)
                sheet(mesh.brush('Fore course'),[[jib(u/8,v) for u in (k,k+1)] for v in (0,.5,1)],'cream')
            for s in (-1,1):
                for level in (.40,.72):
                    rail=[(s*(h.width(y)*(.83 if level<.5 else 1.01)),y,.055*abs(y)**2+h.sheer(y)*level) for y in (-.99,-.87,-.70,-.48,-.25,0,.25,.48,.70,.87,.99)]
                    for a,c in zip(rail,rail[1:]): b.rod(a,c,.009,.009,'gilt',7,OPEN)
                for k in range(6):
                    y=.49+.083*k
                    beam(b,(s*(h.width(y)*.99),y,.53),(s*(h.width(y)*1.03),y,.634),.012,'gilt',.009,7)
                for k in range(7):
                    y=-.69+.20*k; x=s*(h.width(y)+.007); z=h.sheer(y)-.08
                    box(b,x,y,z,.032,.116,.088,'tar'); box(b,x+s*.023,y,z+.049,.055,.133,.015,'wine')
                    beam(b,(x,y,z),(x+s*.068,y,z+.005),.035,'bronze',.027,12)
                    beam(b,(x+s*.068,y,z+.005),(x+s*.071,y,z+.005),.018,'tar',sides=12)
            for name,y,f,top,width,ht,extra in (('Fore course',-.57,.43,1.23,.84,.44,True),
               ('Main course',-.012,.43,1.54,1.03,.63,True),('Mizzen',.55,.67,1.45,.57,.38,False)):
                canvas(mesh,name,y,f,top,width,ht,'square',extra); standing_rigging(mesh,y,top,w*.92,h.sheer(y),.14)
            for a,c in (((0,-1.35,.76),(0,-.57,1.46)),((0,-.57,1.48),(0,-.012,1.87)),((0,-.012,1.87),(0,.55,1.48))):
                rope(b,a,c,.006,.023)
    scale=fit_footprint(mesh,*SHIP_FOOTPRINTS[asset_id]); rig=mesh.assemble()
    profiles={k:v[1] for k,v in pigments.items()}
    profiles.update(team='team',canvas_ocher='cloth',barkwood='bark',gilt='gilt_bronze',iron='cast_iron')
    from m15_humanoid_craft import team_surface
    model=next(o for o in rig.children if o.type=='MESH')
    surfaces=[profiles[k] for k in mesh.face_materials]
    finish_pbr(model,surfaces,texture_size=1024)
    team_surface(model,surfaces)
    sail_motion(rig,asset_id,scale)
    export_glb(str(Path(outdir)/(asset_id+'.glb')),export_skins=True,export_animation_mode='ACTIONS',
               export_force_sampling=True,export_tangents=True,export_vertex_color='ACTIVE')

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
            build_ship(ident,directory/'units')
