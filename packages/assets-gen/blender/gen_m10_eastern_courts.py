"""Castle-age eastern courts: the gilt ger of the steppe and the double-eaved jade palace."""
import sys
from math import cos, pi, sin, tau
from functools import partial
from pathlib import Path

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))

from mathutils import Vector
from building_craft import Joinery
from common_utils import reset_scene, export_glb
from generator_cli import generator_args, selected_assets
from m9c_eco_helpers import finish_building
from m10_ordo_craft import golden_ordo, pendant, piping, skin
from m18_w2_courts_landmarks_eastern_ordo import khan_court, PAINT as ORDO_PAINT
from m18_w2_courts_landmarks_eastern_palace import jade_court, PAINT as COURT_PAINT
from pbr_craft import SURFACES
from royal_masonry import clipped, place, spun


# Specular glints are broad enough for miniature glazed tile and burnished gold silk.
SURFACES['celadon glaze']=(.32,.34,.39,.18,.13)
SURFACES['gold brocade']=(.33,.31,.48,.31,.19)
COLORS={
    'redwood':('ae412e','wood'),'cedar':('854531','wood'),'lacquer':('b6513c','wood'),
    'inkwood':('463a38','wood'),'shadow':('534d4e','masonry'),'tealwood':('236b66','wood'),
    'turquoise':('247a81','celadon glaze'),'porcelain':('38898c','celadon glaze'),
    'cartouche':('175d65','celadon glaze'),'ridge':('78a8a0','celadon glaze'),
    'marble':('eadfc6','marble'),'ash':('978b79','granite'),'buffstone':('c3b294','stone'),
    'brightstone':('f5e8cc','marble'),'jasper':('63968a','stone'),'redpanel':('9b3b30','wood'),
    'linen':('e6cfa4','cloth'),'silkgold':('e3ad53','gold brocade'),
    'goldwarm':('dc9f49','gold brocade'),'gilt':('e1b35a','gold brocade'),
    'oldgold':('b38349','bronze'),'strap':('875c40','leather'),'lattice':('c99759','wood'),
}


def marble_rail(g,x1,y1,x2,y2,z,steps):
    p,q=Vector((x1,y1,z)),Vector((x2,y2,z))
    delta=Vector((0,0,.17))
    for i in range(steps+1):
        c=p.lerp(q,i/steps)
        g.box(c.x,c.y,z,.079,.079,.198,'marble')
        spun(g,c.x,c.y,[(z+.194,.057),(z+.218,.055),(z+.247,.030),(z+.259,.014)],
             8,['buffstone','brightstone','marble'])
    for h in (.051,.15):
        lift=Vector((0,0,h))
        g.stick(p+lift,q+lift,.043,'brightstone')
    for i in range(steps):
        c=p.lerp(q,(i+.5)/steps)
        g.stick(c+delta*.39,c+delta*.82,.043,'marble')


def stone_dais(g):
    # Keep the staircase outside the solid terrace so that every riser remains visible.
    clipped(g,0,.08,0,3.81,3.65,.073,'ash',.15)
    for j,(w,d,z,h) in enumerate(((3.68,2.93,.067,.13),(3.56,2.81,.19,.134),(3.46,2.71,.32,.143))):
        clipped(g,0,.30,z,w,d,h,'buffstone',.065)
        clipped(g,0,.30,z+h-.043,w+.044,d+.05,.051,'marble',.075)
        for x in (-1.35,-.91,.91,1.35):
            g.box(x,.299-d*.50-.012,z+.039,.28,.022,.055,'marble')
    for j in range(9):
        y=-1.711+.080*j
        g.box(0,y,.066,.91,.092,.041*(j+1),'marble')
        g.box(0,y-.038,.089+.041*j,.927,.019,.018,'brightstone')
    for s in (-1,1):
        a=Vector((s*.510,-1.753,.083)); b=Vector((s*.510,-.993,.449))
        g.stick(a,b,.104,'buffstone',n=4)
        g.stick(a+Vector((0,0,.064)),b+Vector((0,0,.064)),.095,'marble')
        marble_rail(g,s*.61,-1.024,s*1.66,-1.024,.466,3)
        marble_rail(g,s*1.66,-.96,s*1.66,1.55,.466,6)
        marble_rail(g,s*.10,1.596,s*1.66,1.596,.466,4)


def lattice_wall(g,x,y,z,w,h,bays,yaw):
    part=Joinery()
    part.box(0,0,z,w,.065,h,'redpanel')
    for i in range(bays):
        center=-w/2+(i+.5)*w/bays
        ww=w/bays*.82
        part.box(center,-.04,z+.083,ww,.038,h-.147,'lattice')
        part.box(center,-.065,z+.195,ww-.046,.019,h-.301,'inkwood')
        for k in range(4):
            dx=center-ww*.4+k*ww*.27
            part.box(dx,-.080,z+.195,.014,.021,h-.297,'oldgold')
        for k in range(4):
            zz=z+.198+k*(h-.317)/3
            part.box(center,-.081,zz,ww-.042,.017,.014,'lattice')
        # The solid lower panels have a recessed cinnabar field and a gilded stud.
        part.box(center,-.065,z+.112,ww-.066,.013,.065,'lacquer')
    place(g,part,x,y,0,yaw)


def arcade(g):
    w,d,cy=2.53,1.67,.25
    clipped(g,0,cy,.461,w,d,.975,'cedar',.028)
    for y,ang in ((cy-d/2,0),(cy+d/2,pi)):
        lattice_wall(g,0,y,.47,w-.07,.87,5,ang)
    for x,ang in ((w/2,pi*.5),(-w/2,-pi*.5)):
        lattice_wall(g,x,cy,.47,d-.06,.87,3,ang)
    for side in (-1,1):
        for xx in (-1.40,-.84,-.31,.31,.84,1.40):
            column(g,xx,cy+side*.98,.467,1.45)
        for yy in (cy-.43,cy+.43):
            column(g,side*1.40,yy,.467,1.45)
    for z,w,d,h,mat in ((1.359,2.95,2.13,.125,'tealwood'),(1.451,3.02,2.19,.065,'oldgold'),
                         (1.497,3.14,2.29,.085,'tealwood')):
        clipped(g,0,cy,z,w,d,h,mat,.035)
    # Dougong supports span out from the colonnade in three visible steps.
    for side in (-1,1):
        for i in range(11):
            x=(i-5)*.277
            y=cy+side*1.054
            for j in range(3):
                g.box(x,y+side*j*.042,1.408+.043*j,.08+.054*j,.116,.050,'lacquer' if j==1 else 'gilt')
        for i in range(7):
            y=cy+(i-3)*.302
            for j in range(2):
                g.box(side*(1.43+.041*j),y,1.425+.063*j,.137,.103+.08*j,.054,'gilt' if j else 'lacquer')


def column(g,x,y,base,top):
    spun(g,x,y,[(base,.073),(base+.033,.080),(base+.077,.062),(top-.10,.058),
                (top-.054,.077),(top,.084)],10,['marble','marble','lacquer','oldgold','redwood'])


def guardian(g,x,y,z,sign):
    part=Joinery()
    # The archaic chiwen has a curled tail and an open rectangular muzzle.
    outline=[(-.147,0),(-.108,.040),(-.148,.102),(-.132,.158),(-.100,.155),
             (-.095,.112),(-.060,.093),(-.025,.119),(.021,.164),(.061,.173),
             (.080,.204),(.086,.165),(.130,.152),(.153,.129),(.144,.109),
             (.094,.118),(.056,.098),(.027,.049),(.075,.021),(.078,.006)]
    part.front(outline,-.031,.062,'gilt')
    part.stick((.043,-.036,.145),(.091,-.036,.151),.011,'oldgold')
    place(g,part,x,y,z,0 if sign>0 else pi)


def palace_roof(g,cy,base,w,d,rise,upper):
    """A shed at each shoulder turns into a vertical gable above the break."""
    stop=.57 if upper else 1.
    def profile(t):
        a=w-(.45*min(1,t/.57) if upper else .418*t)
        b=d*(1-t) if upper else d-.426*t
        return a,b
    def point(face,u,t):
        a,b=profile(t)
        # A small independent corner lift stays visible behind the gold ridge tube.
        tip=(.205 if upper else .166)*abs(u)**4*(1-t)**2.1
        z=base+rise*(.26*t+.74*t*t)+tip
        if face==0: return (a*u,cy-b,z)
        if face==1: return (a,cy+b*u,z)
        if face==2: return (-a*u,cy+b,z)
        return (-a,cy-b*u,z)
    for face in range(4):
        side=face%2
        limit=stop if side else 1.
        columns=18 if side else 30
        # Glaze alternates across barrel tile crowns integrated into each roof surface.
        us=[-1+2*i/(columns*2) for i in range(columns*2+1)]
        ts=[limit*j/5 for j in range(6)]
        rows=[]
        for t in ts:
            row=[]
            for k,u in enumerate(us):
                x,y,z=point(face,u,t)
                rib=(.013 if k%2 else 0)*(1-min(t,.93)*.37)
                row.append((x,y,z+rib))
            rows.append(row)
        skin(g,rows,lambda j,k:'porcelain' if k%2 else 'turquoise')
        eave=[point(face,-1+i/8,0) for i in range(17)]
        skin(g,[[(x,y,z-.078) for x,y,z in eave],eave],'tealwood')
        piping(g,eave,.018,'gilt',5)
        hip=[point(face,1,t) for t in ts]
        piping(g,hip,.024,'gilt',6)
        if upper and side:
            edge=[]
            for j in range(16):
                u=-1+2*j/15
                t=1-abs(u)*(1-stop)
                a,b=profile(t)
                edge.append(((1 if face==1 else -1)*(a-.003),
                             cy+u*d*(1-stop),base+rise*(.26*t+.74*t*t)))
            low=base+rise*(.26*stop+.74*stop**2)
            skin(g,[[(x,y,low-.006) for x,y,z in edge],edge],'redpanel',face==3)
            piping(g,edge,.020,'gilt',6)
            ax=edge[0][0]+(.009 if face==1 else -.009)
            for j in range(3):
                broad=.173-.033*j
                h=.045+.080*j
                piping(g,[(ax,cy-broad,low+h),(ax,cy,low+h+.084),
                           (ax,cy+broad,low+h)],.010,'gilt',5)
    if upper:
        a,_=profile(1.)
        g.stick((-a,cy,base+rise),(a,cy,base+rise),.069,'gilt',n=8)
        for s in (-1,1): guardian(g,s*(a-.035),cy,base+rise+.024,s)
    else:
        a,b=profile(1)
        clipped(g,0,cy,base+rise-.027,2*a,2*b,.23,'tealwood',.03)
        for s in (-1,1):
            g.box(0,cy+s*(b+.003),base+rise+.045,2*a,.029,.040,'gilt')
            for j in range(11):
                xx=(j-5)*a/5.6
                g.box(xx,cy+s*(b+.028),base+rise+.119,.054,.043,.071,'lacquer')


def palace_lantern(g,x,y):
    spun(g,x,y,[(.066,.116),(.103,.121),(.121,.08),(.19,.053),(.24,.095),
                (.279,.126),(.300,.125),(.482,.115),(.516,.140),(.57,.071),(.602,.019)],
         8,['oldgold','gilt','oldgold','oldgold','gilt','cedar','window','oldgold','gilt','gilt'],pi/8)
    for k in range(8):
        a=(k+.5)*tau/8
        g.stick((x+.125*cos(a),y+.125*sin(a),.301),
                (x+.115*cos(a),y+.115*sin(a),.481),.016,'oldgold',n=4)


def jade_palace(g):
    stone_dais(g)
    arcade(g)
    cy=.25
    palace_roof(g,cy,1.537,1.69,1.208,.435,False)
    palace_roof(g,cy,2.153,1.558,1.041,.666,True)
    for s in (-1,1):
        x=s*1.54;y=-1.414
        spun(g,x,y,[(.068,.102),(.245,.091),(.288,.052),(1.898,.023),
                    (1.946,.065),(1.983,.023),(2.017,.010)],8,
             ['buffstone','oldgold','oldgold','gilt','oldgold','gilt'])
        pendant(g,x,y,1.880,.391,.86,fork=.045)
        palace_lantern(g,s*.78,-1.542)


RECIPES={'town_center_east_asia_castle':partial(jade_court,dais=stone_dais,arcade=arcade,
                                                 guardian=guardian,lantern=palace_lantern),
         'town_center_steppe_nomad_castle':khan_court}
BUDGETS={'town_center_east_asia_castle':(40000,56000),'town_center_steppe_nomad_castle':(38000,54000)}
COURT_MATERIALS=COLORS | ORDO_PAINT | COURT_PAINT | {
    'gilt':('d8aa52','gilt_bronze'), 'turquoise':('368892','glazed_tile'),
    'porcelain':('4e9393','glazed_tile'), 'cartouche':('2a676a','glazed_tile'),
    'ridge':('89a58b','glazed_tile'),
}


def build(directory,only=None):
    directory.mkdir(exist_ok=True,parents=True)
    for name in selected_assets(RECIPES,only,key=str):
        reset_scene()
        g=Joinery()
        RECIPES[name](g)
        lo=[min(p[k] for p in g.verts) for k in range(3)]
        hi=[max(p[k] for p in g.verts) for k in range(3)]
        center=Vector(((lo[0]+hi[0])/2,(lo[1]+hi[1])/2,lo[2]))
        for p in g.verts: p-=center
        model=finish_building(g,name,COURT_MATERIALS)
        model.data.calc_loop_triangles()
        triangles=len(model.data.loop_triangles)
        print(f'[castle court] {name}: {triangles} tris, {tuple(round(d,3) for d in model.dimensions)}',flush=True)
        minimum,maximum=BUDGETS[name]
        if not minimum<=triangles<=maximum:
            raise ValueError(f'{name}: {triangles} outside the {minimum}–{maximum} triangle range')
        export_glb(str(directory/(name+'.glb')),export_yup=True,export_tangents=True,export_vertex_color='ACTIVE')


if __name__=='__main__':
    build(*generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/buildings'))
