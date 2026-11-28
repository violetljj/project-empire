"""The royal college: a patinated observatory above a working library court."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from common_utils import export_glb, reset_scene
from gen_age_landmarks import university
from gen_guilds import GuildGeometry, panel
from gen_wave4_civic import coursed_roof
from generator_cli import generator_args, selected_assets
from landmark6_carving import arch_rib, hoop
from pbr_craft import finish_pbr
from royal_masonry import place, spun


COLORS = {
    'ashlar':'b8a28e', 'lightstone':'cdbba3', 'limestone':'dfd0b1', 'paving':'ae9c85',
    'grass_dark':'5d714f', 'roof_blue':'4c576a', 'paint_tile':'465767',
    'paint_terracotta':'ab6755', 'lead':'697787', 'ocean':'378480',
    'patina':'5d9991', 'seam':'3d726c', 'copper':'ae7755', 'paint_zodiac':'324e5d',
    'paint_codices':'46342f', 'paint_portal':'705344', 'linen':'e1c999',
    'paint_glazed':'e6aa62', 'paint_lancet':'e5b477',
    'cordovan':'96574a', 'indigo':'485c71', 'calf':'a0794d', 'myrtle':'596958',
}
PROFILES = {
    'masonry':'ashlar', 'stone':'lightstone paving', 'marble':'limestone',
    'shingle':'roof_blue paint_tile paint_terracotta', 'bronze':'copper',
    'armour':'patina seam', 'steel':'lead', 'gold':'brass',
    'berry_skin':'ocean paint_zodiac', 'leaf':'grass_dark', 'earth':'path soil grass',
    'wood':'oak wood paint_portal paint_codices', 'cloth':'linen', 'team':'team',
    'leather':'cordovan indigo calf myrtle', 'amber':'paint_glazed paint_lancet',
}
SURFACE = {tag:kind for kind,tags in PROFILES.items() for tag in tags.split()}


def observatory(g):
    x,y=.845,.70
    # Preserve the old open meridians, zodiac and polar axle. The brass sphere
    # rises with its supports to sit on the lantern at the crown of the new roof.
    instrument={i for f,tag in zip(g.faces,g.materials) if tag in ('brass','ocean')
                and min(g.verts[i].z for i in f)>2.20 for i in f}
    for i in instrument:
        g.verts[i].z+=.396
    for first,_,low,high,normals,offsets in g.blocks:
        if g.faces[first][0] in instrument:
            low[2]+=.396
            high[2]+=.396
            offsets+=normals[:,2]*.396
    rings=[(2.219,.365),(2.241,.434),(2.270,.449),(2.304,.427),
           (2.365,.422),(2.440,.383),(2.513,.324),(2.572,.250),
           (2.615,.164),(2.634,.070)]
    spun(g,x,y,rings,24,
         ['seam','copper','patina','seam','patina','patina','patina','patina','seam'])
    # Folded standing seams follow the actual copper sheets. Each has two faces
    # meeting at a raised crest. Alternating repairs leave a few exposed copper clips.
    for i in range(12):
        a=i*tau/12
        for k,((z0,r0),(z1,r1)) in enumerate(zip(rings[2:],rings[3:])):
            for s in (-1,1):
                pts=[(x+(r+d)*cos(a+t),y+(r+d)*sin(a+t),z+h) for r,z,d,t,h in
                     ((r0,z0,.002,s*.018,.002),(r0,z0,.008,0,.007),
                      (r1,z1,.008,0,.007),(r1,z1,.002,s*.018,.002))]
                panel(g,pts,(cos(a),sin(a),1),'copper' if k==0 and i%3==0 else 'seam')
    spun(g,x,y,[(2.617,.108),(2.643,.118),(2.663,.064),(2.688,.059)],
         12,['copper','brass','copper'])
    # Individual constellations on the old enamel dial belt face every approach.
    for i in range(12):
        a=(i+1)*tau/12
        n=Vector((cos(a),sin(a),0))
        tangent=Vector((-n.y,n.x,0))
        origin=Vector((x,y,2.08))+n*.387
        stars=[origin+tangent*u+Vector((0,0,h)) for u,h in
               [(-.071,-.022),(-.025,.029 if i%2 else .009),(.026,-.019),(.071,.031)]]
        for p,q in zip(stars,stars[1:]):
            panel(g,[p,p+Vector((0,0,.009)),q+Vector((0,0,.009)),q],n,'brass')
        for j,p in enumerate(stars):
            r=.015 if j==1 else .010
            panel(g,[p-tangent*r,p+Vector((0,0,r)),p+tangent*r,p-Vector((0,0,r))],n,'brass')


def lattice(g,points):
    low,high=min(p.z for p in points),max(p.z for p in points)
    h=high-low
    n=(points[1]-points[0]).cross(points[2]-points[0]).normalized()
    along=Vector((-n.y,n.x,0))
    u=[p.dot(along) for p in points]
    w=max(u)-min(u)
    base=n*(points[0].dot(n)+.006)+along*((max(u)+min(u))*.5)
    up=Vector((0,0,1))
    def point(a,b): return base+along*(a*w)+up*(low+b*h)
    wire=min(.017,w*.06)
    if w>.16:
        for a in (-.20,.20):
            g.stick(point(a,.02),point(a,.725),wire,'lead')
            g.stick(point(a,.725),point(0,.868),wire,'lead')
            g.stick(point(a,.725),point(a*1.75,.783),wire,'lead')
        g.stick(point(-.48,.48),point(.48,.48),wire,'lead')
    else:
        g.stick(point(0,.014),point(0,.934),wire,'lead')
        g.stick(point(-.462,.60),point(.462,.60),wire,'lead')
    if w>.40:
        hoop(g,point(0,.752)+n*.010,along,up,.054,.009,'limestone',12)
        for a in (-.34,0,.34):
            g.stick(point(a,.015),point(a,.46),wire*.85,'lead')


def library_details(g):
    # Existing bookcases set the width, height and orientation of each set of
    # books. Pull individual spines into the light and gild the raised bands.
    windows=[]
    cases=[]
    for f,tag in zip(g.faces,g.materials):
        if tag in ('paint_glazed','paint_lancet'):
            windows.append([g.verts[i] for i in f])
        if tag=='paint_codices':
            cases.append([g.verts[i] for i in f])
    for pts in windows:
        lattice(g,pts)
    for index,pts in enumerate(cases):
        x0,x1=min(p.x for p in pts),max(p.x for p in pts)
        bottom,top=min(p.z for p in pts),max(p.z for p in pts)
        y=min(p.y for p in pts)-.015
        width=(x1-x0)/5
        for row in range(2):
            z=bottom+.009+row*(top-bottom)*.51
            for i in range(5):
                x=x0+width*(i+.5)
                d=.027+.004*((i+row)%3)
                h=(top-bottom)*(.425-.038*((i+row+index)%3))
                shade=('cordovan','calf','indigo','myrtle')[(i+2*row+index)%4]
                g.box(x,y,z,width*.85,d,h,shade)
                for v in (.19,.78):
                    panel(g,[(x-width*.32,y-d*.5-.001,z+v*h),(x+width*.32,y-d*.5-.001,z+v*h),
                             (x+width*.32,y-d*.5-.001,z+v*h+.007),
                             (x-width*.32,y-d*.5-.001,z+v*h+.007)],(0,-1,0),'brass')


def dial(g):
    # A brass chapter ring, pierced triangular style and its radial hour-lines
    # replace the tiny plain top of the earlier garden instrument.
    x,y=0,-.49
    spun(g,x,y,[(.326,.094),(.365,.073),(.404,.068),(.426,.154),(.441,.170),(.454,.168)],
         16,['copper','limestone','limestone','copper','brass'])
    g.pillar(x,y,.453,.143,.143,.006,'seam',24)
    for i in range(24):
        a=tau*i/24
        r=.060 if i%3==0 else .111 if i%2==0 else .130
        panel(g,[(x+rad*cos(a+t),y+rad*sin(a+t),.460) for rad,t in
                 [(r,-.022),(.151,-.014),(.151,.014),(r,.022)]],(0,0,1),'brass')
    for a,b in [((-.095,.463),(.025,.585)),((.025,.585),(.065,.463)),
                ((-.095,.463),(.065,.463))]:
        g.stick((x+a[0],y,a[1]),(x+b[0],y,b[1]),.016,'brass',n=4)
    # Four compact garden roses flank the instruments, leaving the sundial,
    # lectern and the observer's clear arc around the centre unobstructed.
    for i,(xx,yy) in enumerate(((-.29,-.74),(.29,-.74),(-.29,-.25),(.29,-.25))):
        for j in range(8):
            dx=((j%4)-1.5)*.073
            dy=(j//4-.5)*.131
            z=.247+.012*((i+j)%3)
            for s in (-1,1):
                panel(g,[(xx+dx,yy+dy,z),(xx+dx+s*.024,yy+dy+.014,z+.021),
                         (xx+dx+s*.049,yy+dy,z+.029),(xx+dx+s*.020,yy+dy-.017,z+.012)],
                      (0,0,1),'grass_dark')
            if j%3==i%3:
                g.pillar(xx+dx,yy+dy,z+.016,.013,.018,.014,'cordovan',5)


def capital(g,x,y,z):
    # Bell capital with paired curled leaves above an engaged round shaft.
    spun(g,x,y,[(z,.047),(z+.027,.052),(z+.050,.033),(z+.073,.037),
                 (z+.096,.052),(z+.117,.059),(z+.129,.061)],10,
         ['lightstone','limestone','ashlar','limestone','lightstone','limestone'])
    for j in range(6):
        a=tau*j/6
        def leaf(t,r,h):
            return x+r*cos(a+t),y+r*sin(a+t),z+h
        points=[leaf(0,.033,.045),leaf(-.31,.044,.073),leaf(-.20,.057,.101),
                leaf(0,.060,.114),leaf(.20,.057,.101),leaf(.31,.044,.073),
                leaf(0,.052,.083)]
        g.solid(points,[(k,(k+1)%6,6) for k in range(6)],'limestone')


def cloister(g,x,y,yaw,bays,span):
    court=Joinery()
    length=bays*span
    def column(xx):
        spun(court,xx,0,[(.115,.065),(.140,.066),(.159,.048),(.175,.053),
                          (.193,.039),(.429,.031),(.466,.036)],12,
             ['ashlar','limestone','lightstone','limestone','lightstone','limestone'])
        capital(court,xx,0,.448)
    for j in range(bays+1):
        column((j-bays*.5)*span)
    for j in range(bays):
        centre=(j+.5-bays*.5)*span
        spring=.554
        for k in range(9):
            a,b=k*pi/9+.005,(k+1)*pi/9-.005
            depth=.076
            def xyz(t,rad,py):
                return centre+rad*cos(t),py,spring+rad*.89*sin(t)
            inner=span*.5-.027
            outer=inner+.040
            pts=[xyz(t,r,v) for v in (-depth*.5,depth*.5) for t,r in
                 ((a,inner),(a,outer),(b,outer),(b,inner))]
            court.solid(pts,[(0,1,2,3),(4,5,6,7),(0,3,7,4),(1,5,6,2),
                             (0,4,5,1),(2,6,7,3)],'limestone' if k%4 else 'lightstone')
        # A quatrefoil pierces the spandrel between bays.
        if j+1<bays:
            px=centre+span/2
            for k in range(4):
                angle=tau*k/4
                hoop(court,(px+.017*cos(angle),-.037,.692+.017*sin(angle)),
                     (1,0,0),(0,0,1),.018,.006,'limestone',9)
    court.box(0,.015,.727,length+.12,.151,.051,'lightstone')
    # Continuous shallow lead canopy bridges the arcade to the lecture-hall wall.
    for j in range(bays*3):
        a=-length*.5-.057+j*(length+.114)/(bays*3)
        b=a+(length+.114)/(bays*3)-.003
        panel(court,[(a,-.079,.786),(b,-.079,.786),(b,.193,.868),(a,.193,.868)],
              (0,-.23,1),'roof_blue')
    place(g,court,x,y,0,yaw)


def ashlar_gables(g):
    for x,y,w,d,eave,rise in ((-.90,-.01,.897,2.26,1.12,.49),(.98,-.07,.717,2.02,.88,.35)):
        coursed_roof(g,x,y,eave+.027,w+.046,d+.04,rise,7,24,
                     ('roof_blue','paint_tile','roof_blue','lead'),'lead')
        for end in (-1,1):
            fy=y+end*(d*.5+.015)
            for side in (-1,1):
                for j in range(6):
                    t=(j+.5)/6
                    px=x+side*w*.5*t
                    zz=eave+rise*(1-t)
                    g.stick((px-side*.037,fy,zz+.066),(px+side*.037,fy,zz-.014),
                            .055,'limestone',n=6)
                px=x+side*w*.44
                for row in range(8):
                    g.box(px,fy+.037,eave*(row+.6)/9,.103+.024*(row%2),.086,
                          eave/9-.012,'lightstone' if row%3 else 'limestone')
        # At each tall gable, courses and carved trim lead the eye to the little roof cross.
        for fy in (y-d*.5,y+d*.5):
            spun(g,x,fy,[(eave+rise+.029,.036),(eave+rise+.052,.040),
                         (eave+rise+.065,.022),(eave+rise+.113,.014)],8,
                 ['lightstone','limestone','limestone'])
    coursed_roof(g,0,.83,1.189,.757,1.84,.35,6,18,
                 ('roof_blue','paint_tile','roof_blue','lead'),'lead',pi/2)


def rotunda(g):
    tx,ty=.845,.70
    for k in range(12):
        a=tau*k/12+pi/12
        sx,sy=tx+.343*cos(a),ty+.343*sin(a)
        spun(g,sx,sy,[(1.404,.035),(1.439,.040),(1.462,.026),(1.892,.019),
                      (1.913,.034),(1.944,.045),(1.968,.042)],8,
             ['lightstone','limestone','ashlar','lightstone','limestone','lightstone'])
        # Copper fishscale overlaps follow the curvature of the observatory dome.
        for j,(lo,hi,r0,r1) in enumerate(((2.309,2.367,.426,.419),(2.370,2.438,.420,.383),
                                           (2.441,2.510,.382,.325),(2.514,2.571,.325,.250),
                                           (2.574,2.613,.249,.164))):
            for q in range(2):
                arc=a+q*pi/12
                def skin(t,rad,z):
                    return (tx+rad*cos(arc+t*pi/12),ty+rad*sin(arc+t*pi/12),z)
                p=[skin(.02,r0+.005,lo),skin(.50,r0+.014,lo-.011),
                   skin(.98,r0+.005,lo),skin(.98,r1+.003,hi),skin(.50,r1+.006,hi),
                   skin(.02,r1+.003,hi),skin(.50,r0+.006,lo-.012)]
                g.solid(p,[(0,1,4,5),(1,2,3,4),(0,6,1),(1,6,2)],
                        'patina' if (j+k+q)%5 else 'seam')
    for z,r in ((1.964,.381),(2.001,.389),(2.172,.389),(2.206,.401)):
        hoop(g,(tx,ty,z),(1,0,0),(0,1,0),r,.012,'copper' if z<2.18 else 'brass',48)


def build_mesh(name):
    reset_scene()
    g=GuildGeometry()
    g.inlays={}
    university(g)
    observatory(g)
    library_details(g)
    dial(g)
    g.cull_interior()
    ashlar_gables(g)
    cloister(g,-.355,-.388,pi/2,4,.352)
    cloister(g,.509,-.386,-pi/2,4,.350)
    rotunda(g)
    obj=g.object(name,palette(COLORS),ao=True)
    finish_pbr(obj,[SURFACE[tag] for tag in g.materials],texture_size=1024)
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for (name,) in selected_assets([('university_west_europe_castle',)],only):
        build_mesh(name)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
