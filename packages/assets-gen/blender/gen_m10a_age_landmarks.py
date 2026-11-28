"""Export the six physical age-up landmarks to the buildings directory."""

import json
from math import cos, pi, sin, sqrt, tau
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mathutils import Vector
from building_craft import Joinery
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from royal_masonry import clipped, place, spun
from m9c_eco_helpers import CIVIC_COLORS, finish_building
from m9d_landmark_helpers import stone_verge


CASTLE_COLORS={'lapis':('405976','shingle'),'roofsun':('536e88','shingle'),
               'roofshadow':('34465b','shingle'),'plaza':('cbb89c','stone'),'goldthread':('ffd27a','cloth')}

COMMAND_COLORS={'kiln':('a45b47','masonry'),'kilnshade':('8e493a','masonry'),
                'kilnlit':('bc7158','masonry'),'gunmetal':('ba9358','bronze'),
                'blackbronze':('635336','bronze'),'paving76':('aca18a','stone'),
                'smokeash':('6d6e6d','masonry'),'ordslate':('49576a','shingle'),
                'ordslate_lit':('546174','shingle'),'ordslate_shade':('414d60','shingle')}



# Feudal Age

from m18_w2_courts_landmarks_arcades import painted_courses, street_arch
from m9c_eco_helpers import ridge_roof
from royal_masonry import battlement, opening, roof_panels

FEUDAL_COLORS = {
    'courtstone':('caa578','stone'), 'courtlight':('dfbe91','stone'),
    'courtgray':('baa07b','stone'), 'courtwarm':('d3ad7f','stone'),
    'coursedbase':('65616a','granite'), 'oratory':('784739','shingle'),
    'oratorylit':('965b44','shingle'), 'oratorydark':('67483f','shingle'),
    'weighgold':('efb951','gilt_bronze'),'weighlight':('ffe29a','gilt_bronze'),
    'weighshade':('d5a044','gilt_bronze'),
}


def feudal_skin(g,x,y,z,w,h,angle=0):
    part=Joinery()
    painted_courses(part,0,0,0,w,h,('courtstone','courtgray','courtwarm','courtlight'),max(2,round(h/.148)))
    place(g,part,x,y,z,angle)


def feudal_window(g,x,y,z,w,h,yaw=0):
    from gen_guilds import panel
    f=Joinery()
    def arch(r,height,yy,color):
        spring=height-r
        shape=[(-r,0),(r,0)]+[(r*cos(i*pi/8),spring+r*sin(i*pi/8)) for i in range(9)]
        panel(f,[(xx,yy,zz) for xx,zz in shape],(0,-1,0),color)
    arch(w*.60,h+.028,-.008,'creamstone')
    arch(w*.50,h,-.018,'dusk')
    arch(w*.405,h-.024,-.027,'glasshoney')
    for k in (-1,1):
        a=k*w*.161-.004
        panel(f,[(a,-.032,.020),(a+.009,-.032,.020),(a+.009,-.032,h-.041),(a,-.032,h-.041)],
              (0,-1,0),'bronze')
    for k in (1,2,3):
        low=.008+h*k*.222
        panel(f,[(-w*.39,-.034,low),(w*.39,-.034,low),(w*.39,-.034,low+.009),(-w*.39,-.034,low+.009)],
              (0,-1,0),'bronze')
    f.box(0,-.011,-.023,w*1.28,.069,.033,'carved')
    place(g,f,x,y,z,yaw)


def feudal_steps(g,x,y,z,width,count,run,rise):
    for n in range(count):
        clipped(g,x,y+run*n,z+n*rise,width-.025*n,run*1.22,rise+.004,'ashlar',.014)


def treasury_banner(g,x,y,z):
    w,h=.34,.66
    g.stick((x-w*.64,y,z+.02),(x+w*.64,y,z+.02),.035,'gilt',n=6)
    def cloth(u,v,dy=0):
        return (x+u*w,y-.014*cos(tau*u)-v*.015+dy,z-h*v+.081*(v**6)*(1-abs(u*2)))
    for i in range(6):
        a,b=i/6-.5,(i+1)/6-.5
        pts=[cloth(a,0),cloth(b,0),cloth(b,1),cloth(a,1)]
        g.rings([pts,[(xx,yy+.008,zz) for xx,yy,zz in pts]],'team')
        hem=[cloth(a,.909,-.004),cloth(b,.909,-.004),cloth(b,.968,-.004),cloth(a,.968,-.004)]
        g.solid(hem,[(0,3,2,1)],'giltlit')
    # An embroidered balance has two distinct suspended pans even in the game camera.
    def line(a,b,width):
        g.stick(cloth(*a,-.023),cloth(*b,-.023),width,'giltlit',n=4)
    line((0,.23),(0,.63),.017); line((-.39,.32),(.39,.32),.016); line((-.14,.64),(.14,.64),.023)
    for s in (-1,1):
        u=s*.29
        for dx in (-.113,.113): line((u,.325),(u+dx,.526),.007)
        g.solid([cloth(u+du,v,-.022) for du,v in ((-.132,.527),(.132,.527),(.077,.58),(-.077,.58))],
                [(0,1,2,3)],'giltlit')


def royal_weighhouse(g):
    x,y=.10,.057
    clipped(g,.015,.02,.075,2.60,2.20,.135,'coursedbase',.047)
    feudal_steps(g,.29,-1.306,.075,1.93,3,.077,.042)
    g.box(x,.34,.21,2.20,1.28,1.024,'courtstone')
    feudal_skin(g,x,.985,.22,2.20,.99,pi)
    for side in (-1,1):
        xx=x+side*1.105
        g.box(xx,.031,.211,.072,1.89,1.02,'courtstone')
        feudal_skin(g,xx+side*.038,.031,.222,1.86,.99,side*pi/2)
        for yy in (-.532,.052,.620):
            feudal_window(g,xx+side*.048,yy,.495,.158,.397,side*pi/2)
    for xx in (-.686,-.31,.12,.54,.955):
        feudal_window(g,xx,.995,.48,.168,.380,pi)
    centers=(-.245,.326,.897)
    for xx in centers:
        street_arch(g,xx,-.912,.205,.571,.169,.620,.227,.275,.954,('courtstone','creamstone','courtwarm'))
    for xx in (-.529,.04,.610,1.177):
        spun(g,xx,-.929,[(.201,.090),(.241,.085),(.266,.068),(.559,.055),(.592,.071),(.622,.097)],
             8,['carved','courtwarm','courtlight','courtstone','creamstone'],pi/8)
    g.box(.33,-.824,.951,1.825,.173,.279,'courtstone')
    feudal_skin(g,.33,-.915,.958,1.792,.263)
    for xx in (-.259,-.106,.775,.928):
        feudal_window(g,xx,-.922,1.008,.088,.124)
    for n in range(14):
        g.box(-.91+n*.158,-.899,1.204,.058,.12,.074,'carved')
    for k in range(3):
        for j in range(4-k):
            bx=-.245+(j-(3-k)/2)*.094
            bz=.207+k*.073
            g.rings([[(bx+a*.044,-.886+b*.090,bz) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))],
                     [(bx+a*.035,-.886+b*.072,bz+.064) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]],
                    'giltlit' if (k+j)%3==0 else 'gilt')
    for bx,by,bz in ((.881,-.726,.210),(.921,-.711,.386),(.335,-.696,.211)):
        clipped(g,bx,by,bz,.319,.219,.164,'oak',.023)
        for dx in (-.104,.104):
            g.box(bx+dx,by,bz+.011,.023,.223,.162,'iron')
        g.box(bx,by-.113,bz+.075,.036,.018,.051,'giltlit')
    g.stick((.33,-.922,1.093),(.33,-.953,1.093),.218,'giltshade',n=16)
    g.stick((.33,-.957,1.093),(.33,-.973,1.093),.179,'gilt',n=16)
    g.front([(.271,1.105),(.294,1.093),(.33,1.141),(.363,1.095),(.390,1.109),(.369,1.059),(.291,1.059)],
            -.977,.012,'giltlit')
    roof=Joinery()
    roof.front([(-.950,1.224),(.950,1.224),(0,1.605)],-1.103,2.206,'courtstone')
    ridge_roof(roof,0,0,1.250,1.975,2.362,.369,'red')
    place(g,roof,.104,.051,yaw=pi/2)
    tx,ty=-.934,-.674
    tower_start=len(g.verts)
    spun(g,tx,ty,[(.084,.401),(.212,.401),(.253,.375),(1.202,.375),(1.238,.393),
                  (1.298,.389),(1.347,.407)],16,['coursedbase','ashlar','courtstone','courtlight','courtstone','creamstone'])
    for i in range(16):
        a=(i+.5)*tau/16
        # One hand-set stone per drum facet, slightly varied across the running bond.
        f=Joinery()
        painted_courses(f,0,0,.258,.141,.927,('courtwarm','courtstone','courtgray'),7)
        place(g,f,tx+.370*sin(a),ty-.370*cos(a),yaw=a)
        g.box(tx+.373*sin(a),ty-.373*cos(a),1.254,.074,.077,.078,'carved')
    for a in (-pi/2,-.36,pi):
        feudal_window(g,tx+.381*sin(a),ty-.381*cos(a),.637,.156,.355,a)
    profile=[(1.344,.396),(1.379,.413),(1.405,.393),(1.521,.36),(1.638,.290),(1.737,.200),(1.801,.094),(1.833,.037)]
    spun(g,tx,ty,profile,20,['giltshade','giltlit','gilt','gilt','gilt','gilt','giltlit'])
    for zz,rr in profile[2:-1]:
        spun(g,tx,ty,[(zz-.005,rr+.007),(zz+.005,rr+.009),(zz+.013,rr+.002)],20,['giltshade','giltlit'])
    spun(g,tx,ty,[(1.814,.016),(1.848,.034),(1.873,.030),(1.918,.005)],10,['gilt','giltlit','gilt'])
    treasury_banner(g,-.721,-1.022,1.228)
    for p in g.verts[tower_start:]:
        p.z+=.178*min(1,max(0,(p.z-.24)/1.10))


def yard_fire(g,x,y,z):
    for k in range(3):
        a=k*tau/3
        g.stick((x+.165*cos(a),y+.165*sin(a),z),(x+.087*cos(a),y+.087*sin(a),z+.150),.032,'iron')
    spun(g,x,y,[(z+.104,.084),(z+.143,.140),(z+.219,.182),(z+.253,.195),(z+.260,.152)],
         12,['iron','bronze','iron','bronze'])
    for j in range(7):
        a=j*2.4
        r=.094 if j else 0
        top=.495+.085*sin(j*4.3)+(.135 if j==0 else 0)
        curl=.040+.036*cos(j*3.1)
        pts=[[(x+r*cos(a)+rr*cos(k*tau/6)+sx,y+r*sin(a)+rr*sin(k*tau/6)+sy,z+zz)
              for k in range(6)] for rr,sx,sy,zz in
              ((.048,0,0,.248),(.062,-.019,.004,.334),(.030,curl*.26,-.011,.401),(.002,curl,-.028*sin(j),top))]
        g.rings(pts,['firegold']+['firegold']*6+['firegold' if j%3==1 else 'coalglow']*6+['coalglow']*6+['coalglow'])
    for j in range(8):
        a=tau*j/8
        g.stick((x+.153*cos(a),y+.153*sin(a),z+.172),(x+.181*cos(a),y+.181*sin(a),z+.301),.023,'iron')


def anvil_standard(g,x):
    flag=Joinery()
    flag.stick((0,0,0),(0,0,.755),.028,'oak',n=6)
    spun(flag,0,0,[(.722,.032),(.752,.030),(.819,.004)],6,['giltshade','giltlit'])
    for a,b in ((0,.38),(.38,.69),(.69,1)):
        def fabric(t,level):
            return (-t*.385,.049*sin(t*tau-.2),.714+.020*sin(2*tau*t)-.020*t-level*.249)
        for edge in (-1,1):
            split=lambda t: abs(max(t-.53,0))*1.013
            pts=[fabric(a,.5+edge*.5),fabric(b,.5+edge*.5),fabric(b,.5+edge*split(b)),fabric(a,.5+edge*split(a))]
            flag.solid(pts,[(0,1,2,3)],'team')
    place(g,flag,x,-1.175,.367)


def anvil_yard(g):
    clipped(g,0,.12,.075,2.50,2.06,.159,'coursedbase',.039)
    g.box(0,.15,.227,2.38,1.86,.917,'courtstone')
    feudal_skin(g,0,-.786,.239,2.34,.88)
    feudal_skin(g,0,1.087,.239,2.34,.88,pi)
    for xx in (-.72,0,.72):
        feudal_window(g,xx,1.089,.469,.127,.344,pi)
    # Sloped buttress feet and soldier-course shoulders hold the long rear wall.
    for xx in (-1.104,-.385,.385,1.104):
        g.rings([[(xx+dx*width,1.051+dy*depth,z) for dx,dy in
                  ((-1,-.30),(1,-.30),(1,1),(-1,1))] for z,width,depth in
                 ((.087,.102,.164),(.246,.100,.161),(.574,.083,.092),(1.094,.074,.079))],'courtgray')
        clipped(g,xx,1.100,1.073,.178,.132,.066,'carved',.014)
    for s in (-1,1):
        feudal_skin(g,s*1.198,.15,.239,1.83,.88,s*pi/2)
        for yy in (-.451,.12,.72):
            feudal_window(g,s*1.211,yy,.482,.163,.383,s*pi/2)
        for xx in (.631,.955):
            feudal_window(g,s*xx,-.804,.494,.132,.345)
    clipped(g,0,.15,1.117,2.48,1.981,.077,'ashlar',.030)
    battlement(g,0,-.783,1.174,2.38,.125,12)
    for s in (-1,1):
        battlement(g,s*1.172,-.51,1.174,.60,.115,3,axis='y')
    g.box(0,.402,1.183,2.27,1.33,.205,'plaster')
    for j in range(9):
        g.stick((-1.091+j*.273,-.272,1.185),(-.997+j*.273,-.272,1.396),.046,'wood')
        g.stick((-1.091+j*.273,1.075,1.185),(-.997+j*.273,1.075,1.396),.046,'wood')
    roof=Joinery()
    roof_panels(roof,0,.398,1.397,2.403,1.465,.562,'tile')
    roof.materials=[{'tile':'oratory','red':'oratorylit','ember':'oratorydark'}.get(t,t) for t in roof.materials]
    place(g,roof,0,0)
    for x in (-.549,0,.549):
        g.front([(x-.091,1.546),(x+.091,1.546),(x+.091,1.682),(x,1.792),(x-.091,1.682)],
                -.185,.182,'oak')
        g.box(x,-.190,1.573,.078,.022,.114,'dusk')
        for s in (-1,1):
            g.stick((x,-.192,1.791),(x+s*.108,-.192,1.667),.026,'oratorylit')
            pts=[(x,-.211,1.808),(x,.061,1.821),(x+s*.117,.061,1.668),(x+s*.117,-.211,1.645)]
            g.solid(pts+[(xx,yy,zz-.017) for xx,yy,zz in pts],
                    [(0,1,2,3),(0,3,7,4),(2,6,7,3)],'oratorydark')
    # The gatehouse pushes through the lower parapet with an oversized anvil escutcheon.
    g.front([(-.413,.109),(.413,.109),(.413,1.275),(0,1.604),(-.413,1.275)],-.962,.231,'courtstone')
    opening(g,0,-.993,.137,.253,.505,.257,.067,.056)
    for j in range(10):
        x=(j-4.5)*.048
        h=.498+.258*sqrt(max(0,1-(x/.254)**2))
        g.box(x,-.976,.137,.047,.027,h,'oratorydark' if j%2 else 'oratory')
    for s in (-1,1):
        g.stick((0,-.995,1.632),(s*.463,-.995,1.277),.073,'carved')
        for z in (.31,.596):
            g.box(s*.134,-.999,z,.191,.019,.022,'iron')
    shield=[(-.232,1.385),(0,1.466),(.232,1.385),(.211,1.144),(.143,1.001),(0,.904),(-.143,1.001),(-.211,1.144)]
    g.front(shield,-1.008,.038,'giltlit')
    g.front([(u*.88,1.220+(v-1.220)*.891) for u,v in shield],-1.020,.020,'team')
    g.front([(-.162,1.300),(.160,1.30),(.108,1.252),(.066,1.244),(.029,1.205),(.037,1.161),
             (.100,1.138),(.097,1.116),(-.106,1.116),(-.105,1.139),(-.044,1.163),(-.036,1.216),(-.116,1.237)],
            -1.043,.011,'carved')
    for s in (-1,1):
        yard_fire(g,s*.874,-.500,1.197)
        for j in range(5):
            x=s*(.58+j*.104); y=-1.087
            top=.679+.050*sin(j*1.6)
            g.stick((x,y,.185),(x+.013,y,top),.018,'oak',n=5)
            g.pillar(x+.013,y,top-.015,.029,.002,.107,'iron',4)
        g.box(s*.796,-1.083,.349,.540,.071,.041,'wood')
        clipped(g,s*.818,-1.178,.075,.798,.121,.197,'courtstone',.020)
        for xx in (.477,1.172):
            clipped(g,s*xx,-1.17,.074,.128,.147,.296,'ashlar',.015)
        anvil_standard(g,s*(.954 if s<0 else 1.153))
    feudal_steps(g,0,-1.253,.075,.728,2,.098,.032)


def feudal(g,route):
    (royal_weighhouse if route=='eco' else anvil_yard)(g)
    if route=='eco':
        tones={'gilt':'weighgold','giltlit':'weighlight','giltshade':'weighshade'}
        g.materials=[tones.get(tag,tag) for tag in g.materials]


# End Feudal Age


# Legacy geometry is also imported directly by art tools.
from m18_w2_courts_landmarks_exchange import (
    exchange_column, exchange_gallery, exchange_hip, florentine_light, gilt_cupola, imperial_exchange,
)

AGE_BUDGETS = {'feudal': (3, 32000, 46000), 'castle': (3, 38000, 52000),
               'imperial': (4, 54000, 76000)}


def verify(path, tiles, budget):
    """Verify the actual Y-up positions, active materials and index counts in the GLB."""
    with path.open('rb') as stream:
        magic, version, length, size, kind = struct.unpack('<4sIIII', stream.read(20))
        if (magic, version, length, kind) != (b'glTF', 2, path.stat().st_size, 0x4e4f534a):
            raise ValueError(f'{path.name}: invalid GLB')
        doc = json.loads(stream.read(size))
    accessors = doc['accessors']
    primitives = [p for mesh in doc['meshes'] for p in mesh['primitives']]
    triangles = sum(accessors[p['indices']]['count']//3 for p in primitives)
    bounds = [accessors[p['attributes']['POSITION']] for p in primitives]
    lo = [min(a['min'][i] for a in bounds) for i in range(3)]
    hi = [max(a['max'][i] for a in bounds) for i in range(3)]
    radius = tiles/2-.08
    if max(abs(lo[0]+radius), abs(lo[2]+radius), abs(hi[0]-radius), abs(hi[2]-radius), abs(lo[1])) > .002:
        raise ValueError(f'{path.name}: invalid grounded footprint {lo} to {hi}')
    materials = [doc['materials'][p['material']] for p in primitives]
    team = any(m['name']=='MAT_TEAM_COLOR' for m in materials)
    warm = any(r>g>b and r>0 for m in materials for r,g,b in [m.get('emissiveFactor',(0,0,0))])
    if not (0<triangles<=budget and team and warm):
        raise ValueError(f'{path.name}: {triangles}/{budget} triangles, team={team}, warm light={warm}')
    print(f'{path.stem}: {triangles} tris, {hi[1]:.3f} m tall', flush=True)


def build(directory, ident):
    reset_scene()
    _,age,route=ident.split('_')
    from importlib import import_module
    design = import_module('m18_w2_courts_landmarks_' + age)
    tiles, minimum, budget = AGE_BUDGETS[age]
    g=Joinery()
    stone_verge(g,tiles-.16,'path',sum(map(ord,ident)))
    (design.build_eco if route == 'eco' else design.build_mil)(g)
    paints = CIVIC_COLORS | {'silt':('776b59','earth'),'gilt':('e0b25b','gold'),
                             'giltlit':('f5d18a','gold'),'giltshade':('ae8240','bronze'),
                             'shell':('cfba98','stone'),'glass':('eec591','windowlight'),
                             'brickred':('a05d49','masonry'),'brickshade':('884d3b','masonry')}
    paints.update(globals().get('FEUDAL_COLORS',{}))
    paints.update(CASTLE_COLORS)
    paints.update(COMMAND_COLORS)
    paints.update(design.PAINT)
    model=finish_building(g,ident,paints)
    model.data.calc_loop_triangles()
    count=len(model.data.loop_triangles)
    if not minimum <= count <= budget:
        raise ValueError(f'{ident}: {count} tris, expected {minimum}-{budget}')
    path=directory/(ident+'.glb')
    export_glb(str(path),export_yup=True,export_tangents=True,export_vertex_color='ACTIVE')
    verify(path,tiles,budget)


LANDMARKS=tuple(f'landmark_{age}_{route}' for age in ('feudal','castle','imperial') for route in ('eco','mil'))
if __name__=='__main__':
    outdir,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/buildings')
    for asset in selected_assets(LANDMARKS,only,key=str):
        build(outdir,asset)
