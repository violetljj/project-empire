"""Caravan inn on the old road: open roof court, vaulted portal and tiled beacon."""
from math import cos, pi, sin, sqrt, tau
from building_craft import Joinery
from civ6_details import face
from royal_masonry import clipped, place, spun
from m18_w2_frontier_wildlife_road_furnishings import forecourt, canopy, pennons


ROAD_PAINT = {
    'adobe': ('d5ab79', 'plaster'), 'honey': ('d6b58c', 'stone'),
    'shell': ('e3caa3', 'stone'), 'umber': ('a88667', 'masonry'),
    'pave': ('b6a388', 'stone'), 'pave_light': ('ccbaa0', 'stone'),
    'shadowstone': ('82694e', 'granite'), 'brick': ('a46348', 'masonry'),
    'rosebrick': ('b97755', 'masonry'), 'deepbrick': ('90543b', 'masonry'),
    'teal': ('2b858b', 'glazed_tile'), 'turquoise': ('48a8a3', 'glazed_tile'),
    'lapis': ('315675', 'glazed_tile'), 'ochre_glaze': ('dbba78', 'glazed_tile'),
    'woodgrain': ('876242', 'wood'), 'cedar': ('69452f', 'wood'),
    'carving': ('aa855e', 'wood'), 'well_dark': ('3e3530', 'wood'),
    'burgundy': ('99524e', 'cloth'), 'indigo': ('465675', 'cloth'),
    'weft': ('e4b96d', 'silk'), 'hemp': ('cdb185', 'rope'),
    'linen_bale': ('d4bda0', 'cloth'), 'strap': ('866047', 'leather'),
    'ivoryware': ('c8b496', 'glazed_tile'), 'redware': ('ab684a', 'glazed_tile'),
    'lamp': ('e6a94f', 'amber'), 'brassware': ('d0a049', 'gilt_bronze'),
    'ironwork': ('5d534b', 'cast_iron'), 'rubric': ('c47b59', 'cloth'),
}
STONE = ('honey', 'shell', 'pave_light', 'honey', 'umber')


def pointed(u):
    return sqrt(max(0, 2.25-(abs(u)+.5)**2))/sqrt(2)


def facing_block(g,x,y,z,w,d,h,color):
    """Dressed stone laid into mortar; emit only its visible face and bevel."""
    c=min(w,h)*.09
    rim=[(x+a*w,y,z+b*h) for a,b in ((-.5,0),(.5,0),(.5,1),(-.5,1))]
    inset=[(x+a*(w-2*c),y-d,z+c+b*(h-2*c)) for a,b in ((-.5,0),(.5,0),(.5,1),(-.5,1))]
    g.solid(rim+inset,[(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],color)


def arch(g, x, y, foot, spring, radius, rise, band, depth, crown=None):
    """Voussoirs and jamb stones frame the open doorway, with an optional spandrel."""
    for side in (-1, 1):
        levels = max(2, round((spring-foot)/.08))
        step = (spring-foot)/levels
        for j in range(levels):
            clipped(g,x+side*(radius+band/2),y+depth/2,foot+j*step,band,depth,
                    step-.001,STONE[(j+side)%len(STONE)],.004)
    segments=14 if radius>.09 else 6
    for i in range(segments):
        def arc(f, r):
            u = 2*f/segments-1
            return x+(radius+r)*u, spring+(rise+r)*pointed(u)
        p, q = arc(i,band), arc(i+1,band)
        g.front([arc(i+.018,0),arc(i+1-.018,0),arc(i+1-.018,band),arc(i+.018,band)],
                y,depth,'shell' if i%4 else 'honey')
        if crown is not None:
            g.front([p,q,(q[0],crown),(p[0],crown)],y+.009,depth-.012,'adobe')


def screen(g, x, y, z, width, height, arched=True):
    """Recessed wooden screen with diagonal mashrabiya cut against a dark reveal."""
    rad = width*.5
    rise = height*.25 if arched else 0
    spring = z+height-rise
    if arched:
        arch(g,x,y-.008,z,spring,rad,rise,.013,.019)
    outline = [(x-rad,z),(x+rad,z)]
    outline.extend((x+rad*(1-i/5),spring+rise*pointed(1-i/5)) for i in range(11))
    g.front(outline,y+.003,.009,'well_dark')
    top = spring-z
    for sign in (-1,1):
        for k in range(-6,12):
            # Clip lattice diagonals to the rectangle below the springing.
            a = k*.035
            lo, hi = max(0,-a), min(width,top-a)
            if hi-lo < .008:
                continue
            ends = [(x+sign*(t-rad),y-.005,z+a+t) for t in (lo,hi)]
            g.stick(*ends,.007,'carving')
    for s in (-1,1):
        g.box(x+s*rad,y,z,.012,.022,top,'cedar')
    clipped(g,x,y,z-.012,width+.036,.035,.019,'honey',.004)


def facade(g, width, windows, with_gate=False):
    walk = .062
    ceiling = .68
    front = Joinery()
    bands = [(-width/2,width/2)]
    if with_gate:
        gate, r, edging = .155,.14,.041
        bands = [(-width/2,gate-r-edging),(gate+r+edging,width/2)]
        arch(front,gate,-.032,walk,.393,r,.158,edging,.152,ceiling)
        # Cobalt spandrels with inset gold stars above the doorway.
        for sign in (-1,1):
            for j in range(3):
                x=gate+sign*(.135+.017*j)
                front.box(x,-.035,.555,.013,.008,.084,'lapis' if j!=1 else 'teal')
            for j in range(4):
                x=gate+sign*(.07+.031*j)
                front.front([(x-.011,.625),(x,.641),(x+.011,.625),(x,.609)],-.042,.007,'ochre_glaze')
        clipped(front,gate,.04,.645,.409,.174,.037,'shell',.009)
    for start, end in bands:
        front.box((start+end)/2,.055,walk,end-start,.11,ceiling-walk,'adobe')
        for row in range(3):
            n = max(1,round((end-start)/.113))
            cuts = [start]+[start+(end-start)*(i+.5*(row%2))/n for i in range(n+1)
                            if 0 < i+.5*(row%2) < n]+[end]
            for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
                facing_block(front,(a+b)/2,-.001,walk+row*.055,b-a-.002,.016,.053,
                             STONE[(i*3+row)%len(STONE)])
    for x in windows:
        screen(front,x,-.013,.305,.105,.216)
    return front


def masonry_coping(g, width):
    trim = Joinery()
    clipped(trim,0,.024,.667,width+.021,.11,.047,'honey',.008)
    trim.box(0,.027,.704,width,.068,.083,'deepbrick')
    n = max(3,round(width/.061))
    for row in range(2):
        cuts = [0]+[(i+.5*(row%2))/n for i in range(n+1) if 0<i+.5*(row%2)<n]+[1]
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            x=((a+b)/2-.5)*width
            color='brick' if (i+row)%3 else 'rosebrick'
            facing_block(trim,x,-.009,.706+row*.04,width*(b-a)-.002,.007,.039,color)
            if row:
                trim.box(x,.025,.778,width*(b-a)-.002,.079,.008,color)
    for i in range(1,n):
        x = (i/n-.5)*width
        trim.stick((x,.066,.641),(x,-.034,.637),.039,'woodgrain',.037,10)
    return trim


def tower(g):
    x,y,z=-.61,.54,.72
    clipped(g,x,y,z,.40,.39,.41,'adobe',.015)
    for level, width, h, color in ((1.07,.417,.034,'shell'),(1.101,.411,.030,'teal'),
                                    (1.128,.420,.022,'brick'),(1.358,.437,.041,'honey'),
                                    (1.398,.455,.029,'rosebrick')):
        clipped(g,x,y,level,width,width,h,color,.011)
    for side in (-1,1):
        for end in (-1,1):
            clipped(g,x+side*.161,y+end*.156,1.142,.077,.078,.218,'honey',.008)
    for side in range(4):
        part = Joinery()
        for k in (-1,1):
            arch(part,k*.077,-.006,1.145,1.246,.048,.067,.018,.055,1.357)
        for k in range(9):
            part.front([(k*.043-.181,1.115),(k*.043-.172,1.123),(k*.043-.163,1.115),
                        (k*.043-.172,1.107)],-.010,.008,'ochre_glaze')
        a=side*pi/2
        place(g,part,x+.190*sin(a),y-.190*cos(a),yaw=a)
    # Individually raised glazed lozenges follow the spherical cap between its ribs.
    spun(g,x,y,[(1.427,.168),(1.445,.166),(1.48,.158),(1.515,.125),(1.548,.084),
                (1.563,.022)],32,['teal']*5)
    def tile(u,v):
        lat=v*pi*.485
        return (x+.17*cos(lat)*cos(u),y+.17*cos(lat)*sin(u),1.435+.135*sin(lat))
    colors=('turquoise','teal','turquoise','lapis','ochre_glaze','teal','teal')
    for row in range(7):
        n=30 if row<4 else 20
        for i in range(n):
            a=tau*(i+.5*(row%2))/n
            vertices=[tile(a,(row+.04)/7),tile(a+.48*tau/n,(row+.5)/7),
                      tile(a,(row+.96)/7),tile(a-.48*tau/n,(row+.5)/7)]
            face(g,vertices,colors[(i+row*2)%len(colors)],(cos(a),sin(a),.6+row*.18))
    spun(g,x,y,[(1.562,.016),(1.569,.031),(1.581,.031),(1.590,.015),(1.600,.026),
                (1.625,.032),(1.649,.014),(1.68,.002)],16,['brassware']*7)


def paving(g, x, y, z, width, depth, nx, ny, skip):
    bits=('pave','shell','pave_light','pave','honey')
    for row in range(ny):
        cuts=[0]+[(i+.5*(row%2))/nx for i in range(nx+1) if 0<i+.5*(row%2)<nx]+[1]
        for col,(a,b) in enumerate(zip(cuts,cuts[1:])):
            px=x+((a+b)/2-.5)*width
            py=y+((row+.5)/ny-.5)*depth
            if not skip(px,py):
                w,d=(b-a)*width-.003,depth/ny-.003
                cut=.006
                outline=[(-w/2+cut,-d/2),(w/2,-d/2),(w/2,d/2-cut),
                         (w/2-cut,d/2),(-w/2,d/2),(-w/2,-d/2+cut)]
                base=[(px+i,py+j,z) for i,j in outline]
                high=[(px+.966*i,py+.963*j,z+.018) for i,j in outline]
                faces=[(i,(i+1)%6,6+(i+1)%6,6+i) for i in range(6)]+[tuple(range(6,12))]
                g.solid(base+high,faces,bits[(col*7+row*3)%len(bits)])


def trade_waystation():
    g=Joinery()
    clipped(g,0,0,0,1.95,1.84,.047,'shadowstone',.025)
    paving(g,0,0,.043,1.935,1.825,16,14,lambda x,y: abs(x)<.79 and -.2<y<.72)
    w,d,cy=1.70,1.10,.265
    front=facade(g,w,(-.66,-.43,-.2,.50,.68),True)
    place(g,front,0,cy-d/2)
    for n,width,x,y in ((1,d,w/2,cy),(2,w,0,cy+d/2),(3,d,-w/2,cy)):
        screens=tuple(-width/2+(i+.5)*width/4 for i in range(4))
        place(g,facade(g,width,screens),x,y,yaw=n*pi/2)
    for n,width,x,y in ((0,w,0,cy-d/2),(1,d,w/2,cy),(2,w,0,cy+d/2),(3,d,-w/2,cy)):
        place(g,masonry_coping(g,width),x,y,yaw=n*pi/2)
    # Four roof sections around a genuine open lightwell.
    for x,y,r,s in ((-.477,.264,.746,.98),(.533,.264,.53,.98),
                    (.082,-.066,.374,.318),(.082,.611,.374,.286)):
        g.box(x,y,.625,r,s,.061,'honey')
    paving(g,0,.265,.682,1.62,.99,14,9,lambda x,y: -.147<x<.31 and .037<y<.474)
    for n,width,x,y in ((0,.416,.081,.098),(1,.360,.268,.277),
                        (2,.416,.081,.456),(3,.360,-.105,.277)):
        lip=Joinery()
        clipped(lip,0,0,.679,width,.041,.038,'shell',.008)
        for k in (-1,1):
            arch(lip,k*width*.245,-.012,.345,.501,width*.174,.095,.019,.043,.665)
        place(g,lip,x,y,yaw=n*pi/2)
    tower(g)
    forecourt(g)
    canopy(g)
    pennons(g)
    return [('trade_waystation',g)]
