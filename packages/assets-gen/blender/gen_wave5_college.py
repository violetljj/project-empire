"""The royal college: a patinated observatory above a working library court."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import palette
from common_utils import export_glb, reset_scene
from gen_age_landmarks import university
from gen_guilds import GuildGeometry, panel
from generator_cli import generator_args, selected_assets
from landmark6_carving import hoop
from pbr_craft import finish_pbr
from royal_masonry import spun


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


def build_mesh(name):
    reset_scene()
    g=GuildGeometry()
    g.inlays={}
    university(g)
    observatory(g)
    library_details(g)
    dial(g)
    g.cull_interior()
    obj=g.object(name,palette(COLORS),ao=True)
    finish_pbr(obj,[SURFACE[tag] for tag in g.materials])
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for (name,) in selected_assets([('university_west_europe_castle',)],only):
        build_mesh(name)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
