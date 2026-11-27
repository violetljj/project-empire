"""Castle-age western townhouses and drill court, from their four-view sheets."""
from math import cos, pi, sin
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from building_craft import Joinery, barrel, doorway
from common_utils import add_socket, export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from gen_buildings import weapon_rack
from m9c_eco_helpers import CIVIC_COLORS, finish_building, ridge_roof, verge
from royal_masonry import battlement, clipped, crest_banner, opening, place, spun


def ashlar(g, width, depth, height, rows, cols):
    """Dressed stone wrapping the corners of a single local block."""
    g.box(0,0,0,width,depth,height,'coldash')
    for side,(span,offset) in enumerate(((width,depth),(depth,width),(width,depth),(depth,width))):
        face=Joinery()
        count=max(2,round(cols*span/width))
        for j in range(rows):
            cuts=[0]+[(k+(j%2)*.5)/count for k in range(count+1) if 0<k+(j%2)*.5<count]+[1]
            for k,(a,b) in enumerate(zip(cuts,cuts[1:])):
                x0,x1=(a-.5)*span+.004,(b-.5)*span-.004
                z0,z1=j*height/rows+.004,(j+1)*height/rows-.004
                projection=.006+.0015*((j*7+k*11+side)%4)
                color=('honeyash','ashlar','lightstone','honeyash','ashlar','stone')[(j*5+k*7+side)%6]
                cut=min(.015,(b-a)*span*.12)
                front=[(x0,-projection,z0),(x1,-projection,z0),(x1,-projection,z1-cut),
                       (x1-cut,-projection,z1),(x0,-projection,z1)]
                rear=[(x,0,z+.001) for x,_,z in front]
                # Keep the stone face and sloped arris. The backing block fills its mortar joints.
                face.solid(front+[rear[3],rear[4]],[(0,1,2,3,4),(3,5,6,4)],color)
        angle=side*pi/2
        place(g,face,.5*offset*sin(angle),-.5*offset*cos(angle),0,angle)


def cobbles(g, x, y, width, depth, cols, rows):
    for j in range(rows):
        offset=.5*(j%2)
        cuts=[0]+[(k+offset)/cols for k in range(cols+1) if 0<k+offset<cols]+[1]
        for k,(a,b) in enumerate(zip(cuts,cuts[1:])):
            tint=('ashlar','path','honeyash','stone','lightstone')[(j*7+k*11)%5]
            cx,cy=x+((a+b)/2-.5)*width,y+((j+.5)/rows-.5)*depth
            wx,dy=((b-a)*width-.008)/2,(depth/rows-.009)/2
            rim=[(-wx+.013,-dy),(wx,-dy+.008),(wx,dy-.010),(wx-.015,dy),(-wx,dy-.004),(-wx,-dy+.014)]
            top=.094+.003*sin(j*3.5+k)
            lower=[(cx+u,cy+v,.077) for u,v in rim]
            upper=[(cx+.96*u,cy+.96*v,top) for u,v in rim]
            g.solid(lower+upper,[(6,7,8,9,10,11)]+[(n,(n+1)%6,6+(n+1)%6,6+n) for n in range(6)],tint)


def leaded_light(g, x, y, z, w, h):
    """Leaded diamonds clipped to the frame; a flat front and a shadowed reveal."""
    g.box(x,y,z,w,.026,h,'wood')
    g.box(x,y-.015,z+.015,w-.032,.011,h-.031,'smokeglass')
    g.box(x,y-.024,z+h*.56,w-.01,.011,.012,'oak')
    inner_w,inner_h=w-.036,h-.035
    for slope in (-1,1):
        for j in range(-5,6):
            origin=j*.082
            lo=max(-inner_w/2, -inner_h/2-origin if slope>0 else origin-inner_h/2)
            hi=min(inner_w/2, inner_h/2-origin if slope>0 else origin+inner_h/2)
            if hi-lo<.012:
                continue
            a=(x+lo,y-.023,z+h/2+origin+slope*lo)
            b=(x+hi,y-.023,z+h/2+origin+slope*hi)
            dx=.0025
            g.solid([(a[0]-dx,a[1],a[2]),(b[0]-dx,b[1],b[2]),
                     (b[0]+dx,b[1],b[2]),(a[0]+dx,a[1],a[2])],[(0,1,2,3)],'lead')
    clipped(g,x,y-.007,z-.012,w+.027,.065,.020,'oak',.006)


def timber_storey(g, x, y, z, w, d, h, party_side):
    g.box(x,y,z,w,d,h,'plaster')
    for i,(span,offset) in enumerate(((w,d),(d,w),(w,d),(d,w))):
        if i==party_side:  # The attached house encloses this face.
            continue
        angle=i*pi/2
        f=Joinery()
        f.box(0,-.008,0,span+.026,.045,.043,'wood')
        f.box(0,-.014,h-.026,span+.029,.045,.032,'oak')
        for s in (-1,1):
            post=s*(span/2-.028)
            f.box(post,-.008,.008,.049,.045,h-.010,'wood')
            # Arced knee braces spring from the uprights to the floor beam overhead.
            pts=[(post-s*t*span*.27,-.022,h*(.27+.70*(1-(1-t)**1.65))) for t in (0,.33,.67,1)]
            for a,b in zip(pts,pts[1:]):
                f.stick(a,b,.030,'oak')
        if i%2==0:
            leaded_light(f,0,-.026,.065,span*.44,h-.112)
            f.box(0,-.053,.063,.020,.016,h-.105,'sap')
        else:
            f.box(0,-.012,.023,.04,.04,h-.044,'wood')
            for s in (-1,1):
                leaded_light(f,s*span*.25,-.024,.092,span*.17,h-.16)
        for j in range(4):
            f.box((j-1.5)*span*.23,-.020,-.028,.036,.065,.046,'oak')
        place(g,f,x+.5*offset*sin(angle),y-.5*offset*cos(angle),z,angle)


def oriel(g, x, y, z):
    outline=[(-.155,.018),(-.155,-.065),(-.105,-.123),(.105,-.123),(.155,-.065),(.155,.018)]
    def ring(k, level):
        return [(x+dx*k,y+dy*k,z+level) for dx,dy in outline]
    g.rings([ring(.45,-.122),ring(.97,0),ring(1.03,.018)],'oak')
    g.rings([ring(1,.018),ring(1,.242)],'smokeglass')
    g.rings([ring(1.07,.235),ring(1.14,.263),ring(.65,.344)],'slateblue')
    for dx,dy in outline:
        g.stick((x+dx,y+dy-.003,z+.007),(x+dx,y+dy-.003,z+.247),.018,'oak')
    for level in (.056,.169,.240):
        g.rings([ring(1.035,level),ring(1.035,level+.012)],'sap')


def gable(g,x,y,w,d,eave,rise):
    g.front([(x-w/2,eave),(x+w/2,eave),(x,eave+rise)],y-d/2,d,'plaster')
    ridge_roof(g,x,y,eave+.012,w+.058,d+.079,rise+.016,'slate')
    for s in (-1,1):
        front=y+s*(d/2+.020)
        for side in (-1,1):
            g.stick((x+side*w*.49,front,eave),(x,front,eave+rise),.040,'oak')
            g.stick((x+side*w*.26,front,eave+.020),(x+side*w*.26,front,eave+rise*.45),.029,'oak')
        win=Joinery()
        leaded_light(win,0,-.02,.055,w*.31,rise*.40)
        place(g,win,x,front,eave,0 if s<0 else pi)
        g.stick((x,front,eave+rise*.52),(x,front,eave+rise+.045),.028,'oak')
        for sign in (-1,1):
            g.stick((x,front,eave+rise*.62),(x+sign*.068,front,eave+rise*.72),.018,'sap')
        g.pillar(x,front,eave+rise+.018,.027,.003,.084,'brass',6)


def townhouses(g):
    verge(g,2,'noble_house')
    cobbles(g,0,-.68,1.56,.29,8,2)
    for i,(x,y,w,d,offset) in enumerate(((-.376,-.006,.748,1.10,.1),(.365,.042,.720,1.06,0))):
        shell=Joinery()
        ashlar(shell,w,d,.427,4,5)
        place(g,shell,x,y,.081)
        doorway(g,x,y-d/2-.005,.103,.24,.337)
        clipped(g,x,y-d/2-.088,.090,.342,.154,.033,'lightstone',.021)
        party_side=1 if i==0 else 3
        timber_storey(g,x,y,.504,w+.020,d+.041,.365+offset*.25,party_side)
        eave=.869+offset*.25
        timber_storey(g,x,y,eave,w+.041,d+.085,.352+offset*.60,party_side)
        gable(g,x,y,w+.039,d+.096,eave+.352+offset*.60,.515+offset)
    oriel(g,-.49,-.588,.575)
    crest_banner(g,.008,-.590,1.07,.168,.472)
    stack=Joinery()
    ashlar(stack,.17,.19,.70,10,2)
    stack.materials=[{'coldash':'dark','honeyash':'clay','ashlar':'claydark',
                      'lightstone':'claylit','stone':'clay'}.get(k,k) for k in stack.materials]
    place(g,stack,.60,.335,1.18)
    clipped(g,.60,.335,1.87,.195,.213,.043,'claydark',.009)
    for dx in (-.045,.045):
        spun(g,.60+dx,.335,[(1.908,.033),(1.972,.028),(1.978,.037),(1.995,.038)],8,
             ['clay','claylit','claydark'])
    barrel(g,.738,-.582,.091,.064,.146)
    spun(g,-.725,-.595,[(.090,.055),(.129,.067),(.169,.061),(.180,.066)],10,['clay','claydark','claylit'])
    for i in range(11):
        a=i*2.40
        g.stick((-.725,-.595,.170),(-.725+.042*cos(a),-.595+.042*sin(a),.241+.024*sin(a*3)),
                .018,'leaf',.001,n=4)


def gate_tower(g,x,y):
    part=Joinery()
    ashlar(part,.54,.57,1.17,7,4)
    place(g,part,x,y,.083)
    clipped(g,x,y,.086,.64,.66,.089,'ashlar',.04)
    clipped(g,x,y,.491,.585,.615,.045,'lightstone',.018)
    for dx in (-.18,-.06,.06,.18):
        for sign in (-1,1):
            g.box(x+dx,y+sign*.289,1.17,.056,.087,.10,'ashlar')
    clipped(g,x,y,1.246,.615,.642,.071,'lightstone',.024)
    for s in (-1,1):
        battlement(g,x,y+s*.277,1.305,.57,.083,3)
        battlement(g,x+s*.26,y,1.305,.44,.083,2,axis='y')
    for z in (.57,.867):
        g.box(x,y-.294,z,.048,.014,.174,'dark')
        g.box(x,y-.303,z+.155,.084,.026,.028,'lightstone')


def drill_court(g):
    verge(g,3,'mining_camp_dark')
    cobbles(g,0,-.52,.69,1.61,4,9)
    for s in (-1,1):
        gate_tower(g,s*.897,-.977)
        side=Joinery()
        ashlar(side,1.86,.141,.56,4,10)
        place(g,side,s*1.108,.145,.09,pi/2)
        battlement(g,s*1.108,.15,.643,1.83,.143,9,axis='y')
        opening(g,s*.460,-1.157,.086,.216,.239,.148,.046,.185)
        # The low timber-covered gallery can be seen behind the city wall.
        gallery=Joinery()
        for j in range(5):
            yy=-.685+j*.328
            gallery.box(0,yy,.085,.050,.056,.604,'oak')
            gallery.stick((0,yy,.478),(0,yy+.085,.667),.028,'wood')
        gallery.box(0,-.025,.645,.069,1.45,.050,'wood')
        gallery.front([(-.14,.677),(.18,.773),(.18,.805),(-.14,.707)],-.730,1.47,'clay')
        place(g,gallery,s*.841,.02,0,pi if s<0 else 0)
        g.pillar(s*.896,-1.198,1.29,.021,.015,.638,'oak',8)
        crest_banner(g,s*.896,-1.232,1.812,.231,.638)
        g.pillar(s*.896,-1.198,1.920,.034,.002,.092,'brass',7)
    top=opening(g,0,-1.193,.091,.345,.385,.314,.106,.247,True)
    for j in range(-4,5):
        x=j*.064
        z=.50+.18*(1-abs(j)/4)
        g.box(x,-1.097,z,.016,.020,top-z,'iron')
        g.pillar(x,-1.098,z-.055,.001,.014,.055,'iron',4)
    for z in (.696,.782):
        g.box(0,-1.096,z,.575,.027,.023,'iron')
    clipped(g,0,-1.064,top-.007,.978,.310,.072,'creamstone',.021)
    battlement(g,0,-1.143,top+.059,.916,.103,5)
    # The drill hall spans the back. Its cross-gable projects into the open yard.
    part=Joinery()
    ashlar(part,2.35,.775,1.06,6,12)
    place(g,part,0,.792,.091)
    for s in (-1,1):
        wing=Joinery()
        for x in (-.76,-.43,0,.43,.76):
            leaded_light(wing,x,-.019,.577,.119,.282)
        place(g,wing,0,.792+s*.388,.09,0 if s<0 else pi)
    hallroof=Joinery()
    hallroof.front([(-.406,1.15),(.406,1.15),(0,1.762)],-1.18,2.36,'honeyash')
    ridge_roof(hallroof,0,0,1.145,.914,2.50,.640,'red')
    place(g,hallroof,0,.792,0,pi/2)
    front=Joinery()
    front.front([(-.400,.985),(.400,.985),(.400,1.126),(0,1.616),(-.400,1.126)],-.183,.486,'honeyash')
    ridge_roof(front,0,.030,1.116,.863,.526,.525,'red')
    for x in (-.080,.080):
        leaded_light(front,x,-.191,1.190,.087,.179)
    place(g,front,0,.395)
    weapon_rack(g,-.438,.154)
    for i in range(2):
        # Two painted round practice shields rest against a shared rack.
        x=.451+i*.168
        f=Joinery()
        spun(f,0,0,[(0,.105),(.017,.112),(.032,.098),(.043,.020)],12,['oak','iron','madder' if i else 'team'])
        for p in f.verts:
            p.y,p.z=-p.z,p.y
        place(g,f,x,.242,.202)
    barrel(g,.974,.391,.084,.095,.221)


RECIPES={'house_west_europe_castle':townhouses,'barracks_west_europe_castle':drill_court}


def build(out,name):
    reset_scene()
    g=Joinery()
    RECIPES[name](g)
    extra=CIVIC_COLORS|{'smokeglass':('88785e','bronze'),'madder':('924039','cloth')}
    model=finish_building(g,name,extra)
    model.data.calc_loop_triangles()
    triangles=len(model.data.loop_triangles)
    if triangles>9500:
        raise ValueError(f'{name} has {triangles} triangles; budget is 9500')
    print(f'[castle quarter] {name}: {triangles} tris',flush=True)
    add_socket('SOCKET_RALLY',(0,-.85 if name.startswith('house') else -1.35,.1))
    export_glb(str(out/(name+'.glb')),export_yup=True,export_tangents=True,export_vertex_color='ACTIVE')


if __name__=='__main__':
    out,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/buildings')
    for name in selected_assets(tuple(RECIPES),only,key=str):
        build(out,name)
