"""The khan's felt assembly and the dynasty's lacquered audience hall."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import fence, palette, plot
from common_utils import add_socket, export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from gen_courts import CourtMesh, eastern_palace, grid_face, hip_roof, terrace, tube
from gen_steppe import (DYES, baggage, baggage_ger, festival_drum, ground_rug,
                        radial, ribbon, standard, wool_tent)
from hero_royal import PROFILE
from royal_masonry import spun
from pbr_craft import finish_pbr


def relief(g, x, y, z, points, mat, width):
    tube(g, [(x+u, y, z+v) for u,v in points], width, mat, 5)


def horn(g, x, y, z, mirror, scale, mat):
    # Horn sweeps out, then back in. The cross section thins toward the curled tip.
    path=[(0,0,.070),(.112,.018,.068),(.216,.084,.055),(.279,.178,.043),
          (.290,.273,.030),(.266,.343,.016),(.231,.388,.003)]
    rings=[]
    for j,(u,v,r) in enumerate(path):
        a=path[max(0,j-1)]
        b=path[min(j+1,len(path)-1)]
        axis=Vector((mirror*(b[0]-a[0]),0,b[1]-a[1])).normalized()
        side=axis.cross(Vector((0,1,0)))
        rings.append([Vector((x+mirror*u*scale,y,z+v*scale)) +
                      (side*cos(i*tau/8)+Vector((0,sin(i*tau/8),0)))*r*scale for i in range(8)])
    g.rings(rings,mat)


def saddle(g,x,y):
    for dx in (-.15,.15):
        g.stick((x+dx,y-.18,.088),(x+dx,y+.11,.36),.055,'mahogany')
        g.stick((x+dx,y+.18,.088),(x+dx,y-.11,.36),.055,'mahogany')
    g.stick((x-.31,y,.35),(x+.31,y,.35),.091,'oak',n=6)
    # The seat hollows toward its middle, with a flared cantle and a high pommel.
    xs=[-.25,-.20,-.12,.01,.13,.19,.23]
    heights=[.52,.55,.44,.40,.43,.57,.55]
    widths=[.14,.15,.13,.104,.13,.115,.09]
    for j in range(len(xs)-1):
        for s in (-1,1):
            verts=[]
            for k in (j,j+1):
                for t in (0,.55,1):
                    verts.append((x+xs[k],y+s*widths[k]*t,heights[k]-.073*t*t))
            grid_face(g,verts,[(0,3,4,1),(1,4,5,2)],'hide',Vector((0,s*.4,1)))
    for s in (-1,1):
        g.stick((x-.024,y+s*.107,.39),(x-.045,y+s*.190,.21),.025,'hide')
        relief(g,x-.045,y+s*.19,.18,[(-.054,0),(-.042,.048),(0,.070),
               (.039,.045),(.051,0),(-.054,0)],'brass',.012)
        g.box(x-.12,y+s*.154,.23,.237,.022,.12,'indigo')
        g.box(x-.12,y+s*.169,.234,.225,.011,.018,'saffron')


def fire_ring(g,x,y):
    g.pillar(x,y,.083,.322,.307,.028,'dark',16)
    for k in range(11):
        a=k*tau/11
        xx,yy=x+.278*cos(a),y+.278*sin(a)
        spun(g,xx,yy,[(.093,.058),(.108,.083),(.170+.012*cos(5*a),.073),(.198,.045)],
             6,['slate','stone','lightstone'],a)
    for a in (.36,1.87,2.91):
        g.stick((x-.221*cos(a),y-.221*sin(a),.132),(x+.221*cos(a),y+.221*sin(a),.168),
                .095,'wood',n=8)
    for k in range(6):
        a=k*tau/5
        r=.073 if k<5 else 0
        xx,yy=x+r*cos(a),y+r*sin(a)
        h=.20+.055*sin(a*2.5+.7) if k<5 else .31
        g.rings([[(xx+dr*cos(i*tau/6)+dx,yy+dr*sin(i*tau/6),.163+dz)
                  for i in range(6)] for dz,dr,dx in [(0,.053,0),(.083,.071,.016),
                  (h*.64,.046,.026),(h,.003,.052)]],
                'amber' if k%2==0 else 'fire_glow')


def feather_grass(g,x,y,phase):
    for i in range(12):
        a=phase+i*2.40
        radius=.039+.048*cos(i*1.52)**2
        height=.16+.11*sin(i*1.33)**2
        toe=Vector((x+radius*cos(a),y+radius*sin(a),.083))
        bend=Vector((.067*cos(a),.067*sin(a),height*.68))
        tip=toe+bend+Vector((.071*cos(a)+.038,.071*sin(a),height*.32))
        rib=Vector((-.015*sin(a),.015*cos(a),0))
        outside=Vector((cos(a),sin(a),.3))
        grid_face(g,[toe-rib, toe+rib, toe+bend+rib*.57, tip, toe+bend-rib*.57],
                  [(0,1,2,4),(4,2,3)],'rush' if i%3 else 'wheat',outside)
        if i%3==0:
            base=toe+bend*.84
            middle=base.lerp(tip,.55)+Vector((0,0,.024))
            tube(g,[base,middle,tip+Vector((.023,0,.017))],.013,'wool',4)


def khan_standard(g,x,y):
    g.pillar(x,y,.083,.118,.085,.115,'dark',8)
    g.stick((x,y,.18),(x,y,2.28),.078,'mahogany',.052,n=8)
    for z in (.35,1.80,2.14,2.28):
        spun(g,x,y,[(z-.03,.044),(z-.01,.062),(z+.018,.060),(z+.029,.043)],8,
             ['brass','saffron','brass'])
    for s in (-1,1):
        horn(g,x,y,2.23,s,.84,'bone')
    g.stick((x-.07,y,2.14),(x+.79,y,2.14),.045,'brass',n=7)
    def point(u,t):
        drop=.16*u+.095*sin(pi*u)+(.13+.11*sin(3*pi*u))*t**4
        return Vector((x+.045+.694*u,y+.073*sin(t*pi*.7+u*tau)+.022*t,
                       2.135-.59*t-drop*t))
    for i in range(8):
        for j in range(4):
            a,b=i/8,(i+1)/8
            c,d=j/4,(j+1)/4
            pts=[point(a,c),point(b,c),point(b,d),point(a,d)]
            grid_face(g,pts,[(0,1,2,3)],'team',Vector((0,-1,0)))
            grid_face(g,[p+Vector((0,.005,0)) for p in pts],[(0,1,2,3)],'team',Vector((0,1,0)))
        pts=[point(a,.83),point(b,.83),point(b,.87),point(a,.87)]
        grid_face(g,[p-Vector((0,.007,0)) for p in pts],[(0,1,2,3)],'saffron',Vector((0,-1,0)))
    # A sewn sun on the cloth follows its wind curvature.
    for i in range(12):
        a,b=i*tau/12,(i+1)*tau/12
        uv=[(.49+.166*cos(a),.42+.181*sin(a)),(.49+.166*cos(b),.42+.181*sin(b)),
            (.49+.107*cos(b),.42+.114*sin(b)),(.49+.107*cos(a),.42+.114*sin(a))]
        grid_face(g,[point(u,t)-Vector((0,.010,0)) for u,t in uv],[(0,1,2,3)],'bone',Vector((0,-1,0)))


def steppe(g):
    from m18_w2_exotic_dark_steppe_nomad import town
    town(g)


def ridge_beast(g,x,y,z,s):
    # Chiwen at each end of the upper ridge. The long fish tail curls above the roofline.
    profile=[(-.14,.015),(-.105,.095),(-.038,.122),(.012,.19),(.038,.302),
             (.102,.424),(.130,.445),(.130,.327),(.173,.366),(.150,.222),
             (.114,.150),(.164,.146),(.188,.125),(.179,.103),(.100,.083),
             (.105,.065),(.161,.069),(.170,.052),(.105,.027),(.012,.005)]
    g.front([(x+s*u,z+v) for u,v in profile],y-.047,.094,'tile_edge')
    for face in (-1,1):
        yy=y+face*.051
        relief(g,x,yy,z,[(s*u,v) for u,v in [(-.086,.038),(-.015,.068),(.040,.140),
               (.065,.222),(.112,.321)]],'brass',.014)
        g.stick((x+s*.100,yy,z+.137),(x+s*.100,yy+face*.012,z+.137),
                .034,'lacquer',n=8)
    for i in range(3):
        g.front([(x+s*(.074-.026*i),z+.139+.036*i),
                 (x+s*(.024-.027*i),z+.187+.046*i),
                 (x+s*(.069-.024*i),z+.186+.035*i)],y-.024,.050,'brass')


def tiled_courses(g,y,z,w,d,rise,bays):
    # Exposed lips of overlapping pan tiles follow the concavity of the pitched roof.
    for side in range(4):
        front=side%2==0
        count=bays if front else bays//2
        for row,t in enumerate((.16,.34,.52,.72,.89)):
            if not front and t>.62:
                continue
            for col in range(count):
                def point(u,p):
                    a=w*.5*(1-.36*min(p/.62,1))
                    b=d*.5*(1-p)
                    xx,yy=(a*u,b*(-1 if side==0 else 1)) if front else (a*(1 if side==1 else -1),b*u)
                    h=rise*(.40*p+.60*p*p)+d*.12*(abs(u)**3.5)*(1-p)**1.8
                    return (xx,y+yy,z+h+.008)
                a=2*(col+.10)/count-1
                b=2*(col+.90)/count-1
                grid_face(g,[point(a,t),point(b,t),point(b,t+.021),point(a,t+.021)],
                          [(0,1,2,3)],'tile_moss' if (row+col)%4==0 else 'tile_seam',
                          Vector((0,0,1)))
        if front:
            for i in range(count*2-1):
                u=(i+1)/count-1
                eave=z+d*.12*abs(u)**3.5
                yy=y+(-1 if side==0 else 1)*d/2
                x=u*w/2
                s=-1 if side==0 else 1
                g.stick((x*.94,yy-s*.20,eave-.053),(x,yy,eave-.027),.041,
                        'pinewood',.035,n=6)


def ceremonial_screen(g,x,y):
    terrace(g,x,y,.091,.86,.265,.065,'basalt',.052)
    g.box(x,y,.154,.73,.106,.43,'ivory')
    for s in (-1,1):
        g.pillar(x+s*.37,y,.153,.058,.055,.46,'lacquer',8)
    for face in (-1,1):
        yy=y+face*.056
        g.box(x,yy,.215,.57,.019,.27,'jade')
        for s in (-1,1):
            g.box(x+s*.28,yy+face*.009,.215,.014,.014,.27,'brass')
        for h in (.22,.472):
            g.box(x,yy+face*.009,h,.55,.014,.015,'brass')
        # Cloud-scroll bas-relief with a central rising sun, visible from both approaches.
        l=[(-.24,.02),(-.157,.02),(-.115,.065),(-.068,.04),(-.04,.027),
           (.005,.08),(.040,.066),(.066,.037),(.12,.065),(.152,.026),(.22,.026)]
        relief(g,x,yy+face*.021,.268,l,'saffron',.011)
        g.stick((x+.108,yy+face*.012,.411),(x+.108,yy+face*.021,.411),.068,'brass',n=10)
    hip_roof(g,x,y,.60,.90,.32,.118,8,True)


def palace(g):
    from m18_w2_exotic_dark_east_asia import town
    town(g)


EASTERN_PROFILE={
    'wood':'lacquer cinnabar pinewood mahogany coffee', 'shingle':'tile_lit tile_edge tile_blue tile_deep tile_moss tile_seam',
    'plaster':'ivory', 'stone':'basalt paving', 'earth':'earth', 'bronze':'brass gilt',
    'cloth':'brocade wine saffron indigo madder felt fleck wool seam', 'rope':'cord',
    'leather':'hide', 'marble':'bone', 'masonry':'celadon cyan jade',
    'lamp_silk':'lamp_silk', 'fire_glow':'fire_glow', 'amber':'window amber',
}
PROFILES=PROFILE|{key:surface for surface,keys in EASTERN_PROFILE.items() for key in keys.split()}
STEPPE_DYES=DYES|{'brocade':'dd9a42','gilt':'e7af54','fire_glow':'df6b2a','cord':'ba996d',
                  'lacquer':'a64d32','amber':'e9a643'}
PALACE_DYES={
    'basalt':'646262','paving':'b8ac98','earth':'9e8063','ivory':'e5d4ad',
    'lacquer':'973d30','cinnabar':'be4936','celadon':'57877a','cyan':'76a198',
    'jade':'385e56','coffee':'50382e','pinewood':'774d37','saffron':'d49d4c',
    'tile_blue':'435467','tile_deep':'333f4c','tile_edge':'859394','tile_lit':'64778a',
    'tile_moss':'627f7e','tile_seam':'526071','lamp_silk':'e55739',
}
RECIPES={'town_center_steppe_nomad_dark':steppe,'town_center_east_asia_dark':palace}


def build_mesh(name,recipe):
    from m18_w2_exotic_dark_craft import sculpt
    return sculpt(name, recipe)


if __name__=='__main__':
    directory,only=generator_args()
    for name,recipe in selected_assets(RECIPES.items(),only):
        build_mesh(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
