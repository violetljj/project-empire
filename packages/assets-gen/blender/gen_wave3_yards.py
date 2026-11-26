"""The Shield Kingdom's timber muster hall and its cloth-roofed archery court."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, barrel, doorway, fence, plot, shield, window
from common_utils import add_socket, export_glb, reset_scene
from gen_buildings import weapon_rack
from gen_royal import square_flag
from gen_wave2_forts import leaf_clumps
from generator_cli import generator_args, selected_assets
from hero_royal import PROFILE, lamp
from pbr_craft import finish_pbr
from royal_masonry import clipped, crest_banner, masonry_face, place, remove_buried_faces, royal_palette, spun


def planks(g, x, y, z, width, depth, count):
    for i in range(count):
        g.box(x+width*((i+.5)/count-.5),y,z,width/count-.004,depth,.038,
              ('oak','oak','sap','wood')[(i*7)%4])


def hall_roof(g, x, y, z, w, d, rise):
    # Swept gables at the two ends frame irregular ash shakes. Each board has its
    # own split toe and underside; the roof thickness remains visible from below.
    def pt(sign,u,v,dz):
        return (x+w*v, y+sign*(d*.5)*u, z+rise*(1-u)+.062*(2*v)**4+dz)
    for s in (-1,1):
        a,b,c,e = pt(s,0,-.5,0),pt(s,0,.5,0),pt(s,1,.5,0),pt(s,1,-.5,0)
        g.rings([[a,b,c,e],[(xx,yy,zz-.036) for xx,yy,zz in (a,b,c,e)]],'wood')
        for row in range(5):
            cuts=[-.5]+[(i+.49*(row%2))/10-.5 for i in range(11)
                         if 0<i+.49*(row%2)<10]+[.5]
            for col,(a,b) in enumerate(zip(cuts,cuts[1:])):
                u=(row+1)/5
                top=row/5
                lip=.026+.009*sin(row*2.6+col*3.1)
                k=pt(s,u,b-.0008,lip)
                m=pt(s,u+.022,(a+b)*.5,lip+.004)
                n=pt(s,u,a+.0008,lip)
                points=[pt(s,top,a+.0008,.009),pt(s,top,b-.0008,.009),k,m,n]
                points += [(xx,yy,zz-.025) for xx,yy,zz in (k,m,n)]
                g.solid(points,[(0,1,2,3,4),(2,5,6,3),(3,6,7,4)],
                        ('oak','oak','sap','rush','oak','wood','rush')[(col*3+row)%7])
        for end in (-.501,.501):
            g.stick(pt(s,1,end,.025),pt(s,-.08,end,.045),.064,'wood',end_width=.040)
    for j in range(9):
        a,b=j/9-.5,(j+1)/9-.5
        g.stick(pt(1,0,a,.05),pt(1,0,b,.05),.125,'wood' if j%4 else 'oak',n=7)


def muster_hall(g):
    x,y=-.10,.52
    width,depth=2.07,1.19
    front=y-depth/2
    clipped(g,x,y,.085,width+.10,depth+.09,.091,'mossstone')
    g.box(x,y,.173,width,depth,.92,'mortar')
    for xx,yy,length,angle in ((x,front,width,0),(x,y+depth/2,width,pi),
                               (x+width/2,y,depth,pi/2),(x-width/2,y,depth,-pi/2)):
        panel=Joinery()
        masonry_face(panel,length,.51,4)
        place(g,panel,xx,yy,.17,angle)
    # A herringbone log wall sits above the bonded stone plinth.
    for s in (-1,1):
        yy=y+s*(depth*.5+.008)
        for i in range(5):
            g.stick((x-width*.49,yy,.718+i*.083),(x+width*.49,yy,.718+i*.083),.102,
                    ('oak','wood','oak')[i%3],n=6)
        for xx in (-1.08,-.60,-.10,.40,.87):
            g.box(xx,yy,.67,.081,.11,.471,'wood')
        xx=x+s*width*.5
        g.rings([[(xx+t,y-depth*.5,1.09),(xx+t,y+depth*.5,1.09),(xx+t,y,1.70)]
                 for t in (-.014,.014)],'oak')
        g.stick((xx,front,1.08),(xx,y,1.71),.069,'wood')
        g.stick((xx,y+depth*.5,1.08),(xx,y,1.71),.069,'wood')
        g.stick((xx,y,1.09),(xx,y,1.70),.062,'sap')
        panel=Joinery()
        panel.box(0,0,.658,depth,.071,.439,'oak')
        for a in (-.48,0,.48):
            panel.box(a,0,.648,.060,.097,.458,'wood')
        for a in (-.24,.24):
            window(panel,a,-.051,.740,.237,.238)
        panel.box(0,-.038,1.082,depth+.027,.072,.057,'wood')
        place(g,panel,xx,y,0,s*pi/2)
    hall_roof(g,x,y,1.09,2.36,1.51,.64)
    # The advanced porch and stairs turn the long facade towards the courtyard.
    door_x=-.17
    doorway(g,door_x,front-.016,.18,.495,.73)
    for i in range(2):
        clipped(g,door_x,-.76+.17*i,.082+i*.043,.85-.03*i,.22,.048,'ashlar',.019)
    planks(g,door_x,-.34,.175,.89,.43,6)
    for s in (-1,1):
        xx=door_x+s*.41
        clipped(g,xx,-.54,.085,.142,.14,.15,'creamstone',.015)
        g.box(xx,-.54,.224,.091,.092,.734,'wood')
        g.stick((xx,-.54,.722),(xx-s*.15,-.54,.919),.056,'oak')
        g.stick((xx,-.575,.903),(door_x,-.575,1.222),.073,'sap')
    ridge=Joinery()
    hall_roof(ridge,0,0,.922,.62,.985,.292)
    place(g,ridge,door_x,-.31,0,pi/2)
    crest_banner(g,door_x,-.646,1.094,.250,.334)
    lamp(g,door_x+.41,-.639,.708)
    for xx in (-.84,.57):
        window(g,xx,front-.053,.736,.285,.272)
    # Each coat of arms repeats the hall colours below the side eaves.
    panel=Joinery()
    shield(panel,0,0,.53,.254,.343)
    place(g,panel,x+width*.5+.015,y,0,pi/2)


def effigy(g,x,y):
    spun(g,x,y,[(.086,.104),(.128,.127),(.16,.068),(.89,.058)],8,['slate','ashlar','oak'])
    spun(g,x,y,[(.43,.084),(.48,.123),(.63,.140),(.72,.109)],9,
         ['rush','wheat','straw'])
    for z,r in ((.51,.128),(.645,.145)):
        g.pillar(x,y,z,r,r,.022,'cord',9)
    spun(g,x+.010,y,[(.72,.062),(.75,.089),(.855,.101),(.897,.059)],9,
         ['cord','wheat','straw'])
    g.stick((x-.273,y,.673),(x+.258,y,.689),.077,'oak',end_width=.065,n=7)
    for s in (-1,1):
        g.stick((x+s*.17,y,.685),(x+s*.232,y,.685),.095,'cord',n=7)


def barracks(g):
    plot(g,3)
    muster_hall(g)
    fence(g,(-1.28,-1.05),(-1.28,.93),5,.43)
    square_flag(g,-1.16,-.80,.085,1.54,.56)
    effigy(g,.977,-.39)
    weapon_rack(g,.57,-.988)
    shield(g,.48,-1.10,.165,.245,.34)
    shield(g,.733,-1.076,.164,.21,.31)
    for j,(xx,yy) in enumerate(((-.932,-.368),(-1.112,-.329))):
        barrel(g,xx,yy,.085,.112,.23+j*.054)
    for j,(xx,yy,w,d) in enumerate(((-.19,-1.30,.29,.109),(-.43,-1.19,.21,.12),
            (-.06,-1.16,.31,.14),(-.25,-1.02,.34,.14),(.031,-.913,.17,.095))):
        clipped(g,xx,yy,.084,w,d,.018,'mossstone' if j%2 else 'ashlar',.033)
    for x,y in ((-.98,-.90),(1.10,.88)):
        leaf_clumps(g,x,y,1.2)
    add_socket('SOCKET_RALLY',(-.15,-1.21,.085))


def awning(g):
    # The front valance has a coloured selvedge and scallops over each stripe.
    # Sag is continuous through the ridge and gives the cloth a different
    # silhouette and highlights from the other buildings' hard roofs.
    x0,x1=-1.20,1.12
    sections=[(1.19,1.102),(.97,1.238),(.72,1.495),(.39,1.257),(.05,1.143)]
    for i in range(11):
        left=x0+(x1-x0)*i/11
        right=x0+(x1-x0)*(i+1)/11
        tint=('oxblood','linen','oxblood','linen','team','linen')[i%6]
        def point(k,xx):
            y,z=sections[k]
            return (xx,y,z+.032*cos((xx+.005)*pi*1.65)-.022*(xx-left)*(right-xx)/(.106**2))
        for k in range(len(sections)-1):
            for a,b in ((left,(left+right)*.5),((left+right)*.5,right)):
                pts=[point(k,a),point(k,b),point(k+1,b),point(k+1,a)]
                g.rings([pts,[(x,y,z-.013) for x,y,z in pts]],tint)
        a,b=point(4,left),point(4,right)
        xx=(left+right)*.5
        zz=point(4,xx)[2]
        lip=[a,b,(right,.047,b[2]-.061),(xx,.041,zz-.119),(left,.047,a[2]-.061)]
        g.rings([lip,[(x,y+.009,z) for x,y,z in lip]],tint)
        g.stick((xx-.008,.046,zz-.110),(xx,.037,zz-.147),.015,'cord',end_width=.010,n=5)


def gallery(g):
    planks(g,-.045,.62,.099,2.25,.96,14)
    for xx in (-1.101,-.027,1.022):
        for yy in (.153,1.095):
            clipped(g,xx,yy,.081,.128,.128,.152,'mossstone',.019)
            g.box(xx,yy,.209,.071,.071,.933,'wood')
            for s in (-1,1):
                if abs(xx+s*.16)<1.18:
                    g.stick((xx,yy,.925),(xx+s*.19,yy,1.119),.055,'oak')
        for yy in (.15,1.09):
            g.stick((xx,yy,1.112),(xx,.71,1.47),.058,'oak')
        g.stick((xx,.163,1.09),(xx,1.095,1.09),.051,'wood')
    for yy,zz in ((.153,1.104),(.711,1.458),(1.095,1.101)):
        g.stick((-1.18,yy,zz),(1.103,yy,zz),.076,'wood',n=6)
    g.box(-.037,.897,.405,1.86,.157,.046,'oak')
    for x in (-.797,.728):
        g.box(x,.897,.135,.095,.102,.28,'wood')
    for xx in (-.575,.506):
        for j in range(4):
            g.box(xx,1.097,.201+j*.144,1.01,.044,.117,'wood' if j==1 else 'oak')
        g.stick((xx-.48,1.06,.19),(xx+.49,1.06,.747),.048,'sap')
    awning(g)
    lamp(g,-1.09,.039,.835)


def straw_roundel(g,x,y,scale,yaw):
    p=Joinery()
    for a,b in (((-.24,-.10,0),(.073,.044,.735)),((.24,-.10,0),(-.073,.044,.735)),
                ((0,.32,0),(0,.08,.610))):
        p.stick(a,b,.064,'oak')
    z=.595
    # Bundled straw coils are cut as concentric rope beads around the painted target.
    rings=[(.358,.126,'rush'),(.337,.156,'wheat'),(.310,.173,'cord'),
           (.291,.179,'straw'),(.249,.185,'oxblood'),(.210,.188,'linen'),
           (.162,.193,'oxblood'),(.116,.197,'linen'),(.066,.200,'oxblood')]
    for i,(r,depth,mat) in enumerate(rings):
        back=.066 if i==0 else -rings[i-1][1]+.001
        p.stick((0,back,z),(0,-depth,z),2*r,mat,n=20)
    for i in range(8):
        a=i*tau/8
        p.stick((.322*cos(a),-.147,z+.322*sin(a)),(.358*cos(a),.036,z+.358*sin(a)),
                .014,'cord',n=4)
    for side in (-1,1):
        b=side*.065
        p.stick((b,-.21,z+.075*b),(b+side*.062,-.39,z+.035),.012,'oak',n=4)
        p.stick((b+side*.062,-.39,z+.035),(b+side*.047,-.35,z+.031),.039,'linen',.012)
    p.verts=[v*scale for v in p.verts]
    place(g,p,x,y,.086,yaw)


def quiver(g,x,y):
    spun(g,x,y,[(.087,.073),(.111,.089),(.415,.109),(.441,.111),(.450,.094)],
         10,['iron','wood','oak','cord'])
    g.pillar(x,y,.449,.089,.088,.002,'dark',10)
    for j in range(7):
        a=j*2.4
        xx=x+.064*cos(a); yy=y+.064*sin(a); zz=.592+.050*sin(j*1.67)
        g.stick((x+.04*cos(a),y+.04*sin(a),.436),(xx,yy,zz),.013,'sap',n=4)
        g.stick((xx,yy,zz-.049),(xx+.006*cos(a),yy+.006*sin(a),zz+.011),
                .015,'linen' if j%3 else 'oxblood',.039)


def archery(g):
    plot(g,3)
    gallery(g)
    straw_roundel(g,-.60,-.625,1.00,.13)
    straw_roundel(g,.445,-.755,1.13,.29)
    fence(g,(1.255,-.72),(1.255,1.21),5,.335)
    fence(g,(-1.26,-.81),(-1.26,.09),3,.335)
    square_flag(g,.855,.93,.086,1.648,.396)
    quiver(g,.944,-.185)
    quiver(g,-.944,-.218)
    # Scattered chaff immediately beneath the straw rounds and a narrow
    # plank walkway tie the bright course furniture into the packed ground.
    for x,y in ((-.60,-.625),(.445,-.755)):
        for i in range(20):
            a=i*2.40
            xx=x+.47*cos(a)*(.42+.58*((i%7)/6))
            yy=y+.215*sin(a)*(.4+.60*((i%5)/4))
            g.horizontal([(xx,yy),(xx+.062*cos(a),yy+.062*sin(a)),
                          (xx+.025*cos(a)-.010*sin(a),yy+.025*sin(a)+.010*cos(a))],
                         .085,.002,'wheat' if i%3 else 'rush')
    for j in range(5):
        g.box(-.050+.104*j,-.097,.084,.097,.235,.030,'oak' if j%3 else 'wood')


RECIPES=[('barracks_west_europe_dark',barracks),('archery_range_west_europe_feudal',archery)]


def create(name,recipe):
    reset_scene()
    g=Joinery()
    recipe(g)
    remove_buried_faces(g)
    colors=royal_palette()
    colors['cord']=colors['linen']
    obj=g.object(name,colors,ao=True)
    finish_pbr(obj,[PROFILE[tag] for tag in g.materials])
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for name,recipe in selected_assets(RECIPES,only):
        create(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
