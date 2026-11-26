"""Neutral trading post: a glazed road pavilion, caravan arcade and open spice court."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mathutils import Vector
from building_craft import Joinery, palette
from common_utils import add_socket, export_glb, reset_scene
from gen_courts import arcade, awning, grid_face, tile_base, tube, vase
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from royal_masonry import clipped, place, spun


PIGMENTS = {
    'adobe': ('b78867','masonry'), 'sand': ('cda57c','masonry'),
    'terrace': ('e0c096','stone'), 'sand_light': ('e9d3ac','stone'),
    'road': ('b09b7e','stone'), 'pavers': ('cbb596','stone'), 'edge': ('877a65','earth'),
    'glaze': ('307878','shingle'), 'glaze_lit': ('519391','shingle'),
    'lapis': ('2e555e','shingle'), 'ivory': ('e9d6a6','cloth'),
    'madder': ('a34843','cloth'), 'claret': ('813c46','cloth'),
    'saffron': ('d7a04b','cloth'), 'silk': ('387c7b','cloth'), 'indigo': ('4a596f','cloth'),
    'pinewood': ('926544','wood'), 'cedar': ('8d5c40','wood'), 'coffee': ('483c37','wood'),
    'brass': ('cd9d52','bronze'), 'iron': ('515658','steel'), 'amber': ('ffbd68','amber'),
    'basket': ('bc9366','rope'), 'dyed_clay': ('b47457','plaster'),
    'pepper': ('59443c','earth'), 'turmeric': ('e7ae40','earth'), 'paprika': ('bd6240','earth'),
}


def mosaic(g,x,y,z,w,mat,yaw=0):
    """An eight-pointed road star pieced from alternating ceramic lozenges."""
    for i in range(8):
        angle = i*pi/4+yaw
        def p(a,r):
            return (x+r*cos(a),y+r*sin(a))
        tip = p(angle,w)
        g.horizontal([(x,y),p(angle-pi/8,.45*w),tip],z,.005,mat)
        g.horizontal([(x,y),tip,p(angle+pi/8,.45*w)],z,.005,'terrace')


def lantern(g,x,y,top,r=.043):
    g.stick((x,y,top),(x,y,top-.065),.009,'iron',n=5)
    levels = [(0,.14),(.16,.65),(.30,.88),(.84,1),(1.05,.62),(1.24,.22)]
    bottom = top-.065-2*r
    spins = [(bottom+t*r*1.62,k*r) for t,k in levels]
    spun(g,x,y,spins,8,['brass','iron','amber','brass','iron'])
    for i in range(4):
        a = i*pi/2
        g.stick((x+.87*r*cos(a),y+.87*r*sin(a),spins[2][0]),
                (x+r*cos(a),y+r*sin(a),spins[3][0]),.006,'brass',n=4)
    g.pillar(x,y,bottom-.021,.009,.015,.024,'brass',6)


def pavilion(g,x,y):
    # Three deeply cut openings meet under an octagonal sloping roof. The
    # fourth face is a cool, shaded wall visible through the front opening.
    clipped(g,x,y,.09,.72,.69,.075,'adobe')
    for dx,dy,angle in [(0,-.281,0),(.286,0,90),(-.286,0,-90)]:
        arcade(g,x+dx,y+dy,.165,.474,.798,.095,angle)
    g.box(x,y+.265,.16,.63,.085,.816,'sand')
    for j in range(6):
        g.box(x+(j-2.5)*.046,y+.216,.17,.044,.028,.45,'cedar' if j%3 else 'coffee')
    for h in (.26,.51):
        g.box(x,y+.195,h,.272,.022,.020,'brass')
    lantern(g,x,y+.045,.867,.057)
    clipped(g,x,y,.963,.74,.73,.065,'terrace')
    clipped(g,x,y,1.021,.71,.70,.057,'lapis')
    # Pale ceramic knotwork set into the dark cornice on all four faces.
    for side in range(4):
        pieces = Joinery()
        for j in range(-5,6):
            px = j*.051
            pieces.front([(px-.019,.020),(px,.033),(px+.019,.020),(px,.007)],
                         -.006,.010,'terrace' if j%2==0 else 'glaze_lit')
        a = side*pi/2
        place(g,pieces,x+.353*sin(a),y-.353*cos(a),1.028,a)
    clipped(g,x,y,1.076,.765,.75,.035,'terrace')

    # A broad drum contracts to eight glazed hips. Each shell panel has a
    # dark drip lip below its edge and an inset, lighter centre.
    levels = ((1.110,.366),(1.151,.355),(1.205,.318),(1.269,.251),
              (1.338,.162),(1.386,.077),(1.409,.029))
    n = 16
    for band, ((z0,r0),(z1,r1)) in enumerate(zip(levels,levels[1:])):
        for i in range(n):
            a,b = tau*(i-.5)/n, tau*(i+.5)/n
            def p(angle,rad,z):
                return (x+rad*cos(angle),y+rad*sin(angle),z)
            vertices = [p(a,r0,z0),p(b,r0,z0),p(b,r1,z1),p(a,r1,z1),
                        p(a,r0-.007,z0-.010),p(b,r0-.007,z0-.010)]
            grid_face(g,vertices,[(0,1,2,3),(4,5,1,0)],
                      [('glaze','glaze_lit','glaze','lapis')[(i//2+band//2)%4], 'lapis'],
                      Vector((cos((a+b)/2),sin((a+b)/2),.4)))
    for i in range(8):
        a=tau*(i*2-.5)/n
        tube(g,[(x+(r+.003)*cos(a),y+(r+.003)*sin(a),z+.005) for z,r in levels],
             .006,'brass')
    spun(g,x,y,[(1.406,.027),(1.428,.021),(1.453,.035),(1.481,.019),(1.536,.003)],
         8,['brass','lapis','brass','brass'])


def cloth_bolts(g,x,y):
    clipped(g,x,y,.093,.61,.29,.145,'cedar',.025)
    g.box(x,y,.238,.634,.316,.035,'pinewood')
    # Fabric unrolled across the threshold folds over the edge of the bench.
    for j,shade in enumerate(('silk','saffron','claret')):
        cx = x+(j-1)*.177
        rows = [(y+.051,.283),(y-.11,.281),(y-.166,.272),(y-.169,.210),(y-.165,.148+.019*(j%2))]
        for i,(r,s) in enumerate(zip(rows,rows[1:])):
            normals = Vector((0,-1,1)) if i<2 else Vector((0,-1,0))
            points = [(cx-.073,r[0],r[1]),(cx+.073,r[0],r[1]),
                      (cx+.073,s[0],s[1]),(cx-.073,s[0],s[1])]
            grid_face(g,points,[(0,1,2,3)],shade,normals)
        for h in (.171+.019*(j%2),.185+.019*(j%2)):
            g.box(cx,y-.172,h,.146,.006,.005,'ivory')
        for offset in (-.052,-.017,.017,.052):
            g.stick((cx+offset,y-.165,rows[-1][1]),(cx+offset+.003,y-.166,rows[-1][1]-.018),
                    .007,'ivory',n=4)
        left,right=(cx-.084,y+.047,.307),(cx+.084,y+.047,.307)
        g.stick(left,right,.064,shade,n=10)
        g.stick((right[0],right[1],right[2]),(right[0]+.004,right[1],right[2]),.024,'coffee',n=7)


def spice_stall(g,x,y):
    clipped(g,x,y,.092,.66,.36,.13,'adobe',.026)
    clipped(g,x,y,.217,.69,.38,.037,'cedar',.023)
    for i,(tint,r) in enumerate((('paprika',.091),('turmeric',.105),('pepper',.081))):
        px = x+(i-1)*.201
        yy = y-.005+.034*(i%2)
        spun(g,px,yy,[(.253,r*.73),(.277,r*.89),(.318,r*1.01),(.33,r*.99)],
             12,['basket','basket','saffron'])
        spun(g,px,yy,[(.324,r*.92),(.347,r*.77),(.374+.013*(i%2),r*.31),(.385+.016*(i%2),r*.07)],
             12,[tint]*3,.18*i)
    vase(g,x+.17,y+.111,.253,.042,.091,'glaze')
    vase(g,x+.265,y+.102,.253,.042,.112,'dyed_clay')


def merchant_standard(g,x,y):
    g.stick((x,y,.09),(x,y,1.54),.039,'cedar',.023,n=8)
    g.stick((x-.025,y,1.50),(x+.254,y-.018,1.50),.024,'brass',n=7)
    spun(g,x,y,[(1.535,.011),(1.559,.021),(1.592,.003)],8,['brass','brass'])
    # Double-sided, split-ended silk standard with a contrasting selvedge.
    rows = [(1.491,.220,.00),(1.393,.219,.015),(1.262,.216,.05),(1.157,.209,.034)]
    points = []
    for level,width,wind in rows:
        for u in (0,.11,.5,.89,1):
            yy=y-.024+wind-.022*sin(pi*u)+.012*sin(2*pi*u)
            zz=level+(.082*(1-abs(2*u-1)) if level==rows[-1][0] else 0)
            points.append((x+.014+u*width+wind*.35,yy,zz))
    for row in range(3):
        for col,shade in enumerate(('saffron','madder','madder','saffron')):
            k=row*5+col
            front=[points[n] for n in (k,k+1,k+6,k+5)]
            g.rings([front,[(a,b+.004,c) for a,b,c in front]],shade)
    g.front([(x+.13,1.428),(x+.165,1.375),(x+.132,1.319),(x+.097,1.375)],
            y-.044,.008,'ivory')


def rug_terrace(g):
    # A finished kilim has been unrolled across the coping for display.
    # The transition over the parapet casts its own small crease shadow.
    cx = .45
    rows = [(.553,.814),(.423,.816),(.321,.829),(.260,.868),
            (.221,.868),(.207,.854),(.204,.768)]
    for (u,v),shade in zip(zip((-.148,-.133,-.119,.119,.133),
                              (-.133,-.119,.119,.133,.148)),
                           ('claret','ivory','indigo','ivory','claret')):
        for (y,z),(yy,zz) in zip(rows,rows[1:]):
            points=[(cx+u,y,z),(cx+v,y,z),(cx+v,yy,zz),(cx+u,yy,zz)]
            grid_face(g,points,[(0,1,2,3)],shade,Vector((0,-1,1)))
    for y,z in ((.394,.823),(.489,.820)):
        # Each inset uses two rhombi so the blue ground shows through the red border.
        for w,h,level,mat in ((.068,.046,0,'saffron'),(.041,.028,.003,'claret')):
            g.horizontal([(cx-w,y),(cx,y-h),(cx+w,y),(cx,y+h)],z+level,.002,mat)
    for j in range(9):
        x=cx+(j-4)*.033
        g.stick((x,.204,.769),(x+.005*cos(j),.201,.747-.007*sin(j)),.006,'ivory',n=4)
    # Loose rolls wait on a low latticed cedar rack beside the kilim.
    for yy in (.551,.739):
        g.box(.1,yy,.81,.342,.032,.038,'coffee')
    for j,shade in enumerate(('madder','saffron','silk')):
        xx=.007+j*.091
        g.stick((xx,.495,.883),(xx,.76,.883),.092,shade,n=10)
        g.stick((xx,.489,.883),(xx,.497,.883),.043,'basket',n=8)
        g.stick((xx,.487,.883),(xx,.491,.883),.019,'coffee',n=7)
        g.stick((xx,.617,.883),(xx,.629,.883),.095,'ivory',n=10)


def create_market():
    g = Joinery()
    tile_base(g,2,'road','edge')
    for j in range(3):
        for i in range(5):
            cx,cy=(i-2)*.302,-.715+j*.196
            clipped(g,cx,cy,.091,.288,.179,.015,'pavers' if (i+j)%4 else 'terrace',.022)
    mosaic(g,.103,-.589,.106,.115,'glaze')
    pavilion(g,-.478,.432)
    # East stables flank the open street court with two real stone archways.
    for xx in (.172,.594):
        arcade(g,xx,.275,.094,.362,.588,.097)
    arcade(g,.797,.548,.094,.362,.588,.097,90)
    g.box(.353,.799,.094,.949,.083,.622,'adobe')
    clipped(g,.352,.532,.716,1.027,.652,.064,'terrace')
    clipped(g,.351,.532,.778,.996,.626,.029,'adobe')
    for yy in (.235,.825):
        g.box(.351,yy,.805,.977,.028,.058,'sand')
    for xx in (-.126,.828):
        g.box(xx,.532,.805,.028,.565,.058,'sand')
    rug_terrace(g)
    for xx in (.17,.59):
        lantern(g,xx,.258,.632)
    # Back-loaded high canopy keeps the customer-side edge of the wares in view.
    awning(g,-.486,.102,.748,.651,.625,.198,
           ['claret','madder','ivory','madder','claret','ivory','madder'])
    cloth_bolts(g,-.483,-.502)
    spice_stall(g,.492,-.085)
    vase(g,.777,.066,.094,.068,.211,'dyed_clay')
    vase(g,.721,.157,.094,.063,.153,'glaze')
    lantern(g,-.742,-.524,.551,.036)
    merchant_standard(g,.526,.641)
    materials=palette({key: rgb for key,(rgb,profile) in PIGMENTS.items()})
    obj=g.object('neutral_market',materials,ao=True)
    finish_pbr(obj,[PIGMENTS[key][1] for key in g.materials])
    add_socket('SOCKET_RALLY',(.15,-.856,.11))
    return obj


def main(directory,only=None):
    for key,make in selected_assets([('neutral_market',create_market)],only):
        reset_scene()
        make()
        export_glb(str(directory/(key+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    main(*generator_args())
