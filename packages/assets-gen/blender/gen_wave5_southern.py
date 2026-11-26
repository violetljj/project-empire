"""The oasis diwan and the Bosporus audience hall, built from their original court plans."""
import math
import sys
from pathlib import Path

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from civ6_details import face, front_disc
from common_utils import export_glb, reset_scene
from gen_courts import CourtMesh, oasis_palace, paintbox, tube
from gen_new_civs import PIGMENTS, byzantine_palace
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from royal_masonry import place, spun

PI, TAU = math.pi, math.tau
PROFILES = {
    'stone': 'masonry', 'sand': 'masonry', 'adobe': 'plaster', 'ochre': 'earth',
    'terrace': 'stone', 'sand_light': 'stone', 'paving': 'stone',
    'limestone': 'marble', 'lightstone': 'marble', 'ivory': 'cloth',
    'wood': 'wood', 'oak': 'wood', 'pinewood': 'wood', 'coffee': 'wood',
    'brass': 'gold', 'bronze': 'bronze', 'iron': 'steel', 'dark': 'wood',
    'enamel': 'berry_skin', 'glaze': 'berry_skin', 'ocean': 'berry_skin',
    'water': 'berry_skin', 'tile': 'stone', 'red': 'stone', 'ember': 'stone',
    'leaf': 'leaf', 'leaf_lit': 'leaf', 'flower': 'leaf', 'madder': 'cloth',
    'saffron': 'cloth', 'wine': 'cloth', 'porphyry': 'marble', 'team': 'team',
    'amber': 'amber',
}


def radial_xy(x,y,angle,r):
    return x+r*math.cos(angle), y+r*math.sin(angle)


def lantern(g,x,y,z,r,h):
    """Pierced brass cage with six warm panes and a stepped rain hood."""
    spun(g,x,y,[(z,r*.53),(z+h*.12,r),(z+h*.19,r*.82),(z+h*.67,r),
                (z+h*.74,r*1.21),(z+h*.93,r*.46),(z+h,r*.12)],
         6,['bronze','brass','amber','bronze','brass','bronze'])
    for side in range(6):
        a=TAU*side/6
        ax,ay=radial_xy(x,y,a,r*.84)
        bx,by=radial_xy(x,y,a,r*1.02)
        g.stick((ax,ay,z+h*.16),(bx,by,z+h*.70),r*.16,'bronze',n=4)


def tessera_ring(g,x,y,z,r0,r1,count,colors):
    for i in range(count):
        a,b=TAU*(i+.04)/count, TAU*(i+.96)/count
        pts=[(*radial_xy(x,y,t,r),z) for t,r in ((a,r0),(a,r1),(b,r1),(b,r0))]
        face(g,pts,colors[i%len(colors)],(0,0,1))


def oasis(g):
    oasis_palace(g)
    # Al-andalus paving. A short rill and an eight-point star lead the eye from
    # the public steps to the fountain. The raised lip stays above both water levels.
    x,y=.87,-1.43
    tessera_ring(g,x,y,.094,.356,.408,32,('ocean','terrace','enamel','sand_light'))
    tessera_ring(g,x,y,.226,.265,.311,24,('enamel','sand_light','glaze'))
    for i in range(8):
        a=i*TAU/8
        tip=radial_xy(x,y,a,.478)
        l=radial_xy(x,y,a-.12,.41)
        r=radial_xy(x,y,a+.12,.41)
        face(g,[(*l,.094),(*tip,.094),(*r,.094)],'enamel',(0,0,1))
    for j in range(3):
        for i in range(9):
            cx=-.69+i*.12+(j%2)*.047
            cy=-1.79+j*.115
            face(g,[(cx-.055,cy,.094),(cx,cy-.05,.094),
                    (cx+.055,cy,.094),(cx,cy+.05,.094)],
                 ('enamel','sand_light','adobe')[(i+2*j)%3],(0,0,1))
    for px in (-1.34,-.96):
        lantern(g,px,-1.41,.299,.079,.175)
    for px in (-1.02,.49):
        lantern(g,px,-.785,.835,.073,.188)
        g.stick((px,-.785,1.017),(px,-.785,1.168),.014,'bronze',n=4)
    # Repetitive diamonds are individual Zellige inserts, recessed from the
    # brass mullions which form the pointed crown of each mashrabiya.
    for px in (-1.04,-.26,.52):
        py=-.366
        g.front([(px-.108,.514),(px+.108,.514),(px+.108,.831),
                 (px,.945),(px-.108,.831)],py,.009,'amber')
        for i in (-1,0,1):
            bx=px+i*.063
            top=.922-abs(i)*.063
            g.stick((bx,py-.009,.513),(bx,py-.009,top),.018,'pinewood')
        for row in range(4):
            z=.535+row*.072
            for s in (-1,1):
                g.stick((px-.098,py-.010,z+.033-s*.031),
                        (px,py-.010,z+.033+s*.031),.015,'brass')
                g.stick((px,py-.010,z+.033+s*.031),
                        (px+.098,py-.010,z+.033-s*.031),.015,'brass')
    # Sixteen kashani rosettes encircle the drum. The concave enamel body of
    # the dome is independently glazed and its gold meridians stay metallic.
    for i in range(16):
        a=i*TAU/16
        r=.713
        pts=[(*radial_xy(-.34,.38,a+offset,r+dr),z) for offset,dr,z in
             ((-.055,0,1.654),(0,.004,1.708),(.055,0,1.654),(0,.004,1.61))]
        face(g,pts,'brass',(math.cos(a),math.sin(a),0))
    # Stalactite corbels form three overlapping crowns beneath the
    # minaret's balcony. Each cell tapers down to its own hanging point.
    for row,(z,r,offset) in enumerate(((1.81,.257,0),(1.88,.291,.5),(1.945,.335,0))):
        for i in range(12):
            a=(i+offset)*TAU/12
            px,py=radial_xy(1.20,1.02,a,r)
            spun(g,px,py,[(z-.078,.009),(z-.033,.045),(z+.028,.056)],
                 6,['sand_light','terrace'] if row%2==0 else ['terrace','sand_light'],a)
    for i in range(8):
        a=(i+.5)*TAU/8
        part=Joinery()
        # Recessed, blue glazed arrow slit with a petaled horseshoe head.
        part.front([(-.052,1.31),(.052,1.31),(.052,1.43),(.072,1.47),
                    (.054,1.51),(0,1.545),(-.054,1.51),(-.072,1.47),(-.052,1.43)],
                   -.004,.008,'enamel')
        part.box(0,-.005,1.31,.014,.011,.19,'brass')
        place(g,part,*radial_xy(1.20,1.02,a,.242),yaw=a+PI/2)
    # Split shafts, flared capitals and gilded torus mouldings articulate
    # the corner gallery on both faces of the courtyard.
    for px,py in [(-1.39,-.804),(-.648,-.804),(.132,-.804),(.854,-.806),(.96,.725)]:
        for dx in (-.036,.036):
            spun(g,px+dx,py-.082,[(.348,.036),(.396,.047),(.43,.034),(.474,.029),
                                    (.699,.023),(.734,.038),(.758,.047)],
                 8,['adobe','sand_light','brass','sand_light','brass','terrace'])


class MosaicPanels:
    """Rebuild the legacy painted insets as lit tracery and PBR roof tiles."""
    def __init__(self,g):
        self.g=g
        self.tile_count=0

    def surface(self,tag,points,uvs=None):
        pts=[Vector(p) for p in points]
        normal=(pts[1]-pts[0]).cross(pts[2]-pts[0]).normalized()
        if tag=='tile':
            paint=('tile','red','tile','ember','tile')[self.tile_count%5]
            self.tile_count+=1
            normal=Vector((0,0,1))
        else:
            paint={'tracery':'amber','tympanum':'porphyry','lattice':'amber'}[tag]
            if tag!='tracery':
                normal=Vector((0,-1,0))
        face(self.g,pts,paint,normal)
        if tag=='tracery':
            left,right=pts[:2]
            ridge=pts[4]
            bottom=(left+right)/2
            tube(self.g,[bottom+normal*.007,ridge+normal*.007],.010,'bronze',4)

    def wall(self,tag,x,y,z,w,h):
        self.surface(tag,[(x-w/2,y,z),(x+w/2,y,z),(x+w/2,y,z+h),(x-w/2,y,z+h)])
        for i in (-1,1):
            self.g.box(x+i*w*.17,y-.011,z,.018,.016,h,'bronze')
        self.g.box(x,y-.012,z+h*.55,w,.019,.020,'bronze')


def arched_light(g,w,h):
    """A lit round-headed Byzantine lancet, carved frame, centre mullion and transom."""
    r=w*.5
    spring=h-r
    arc=[(r*math.cos(i*PI/12),spring+r*math.sin(i*PI/12)) for i in range(13)]
    g.front([(-r,0),(r,0),*arc],-.018,.029,'amber')
    for i in range(12):
        a,b=PI*i/12,PI*(i+1)/12
        inset=.004
        points=[(rad*math.cos(t),spring+rad*math.sin(t))
                for t,rad in ((a+inset,r),(a+inset,r+.041),(b-inset,r+.041),(b-inset,r))]
        g.front(points,-.030,.04,'lightstone' if i%2 else 'red')
    for s in (-1,1):
        g.box(s*(r+.020),-.011,0,.040,.051,spring,'lightstone')
    g.box(0,-.033,0,.019,.014,h-.01,'bronze')
    g.box(0,-.033,spring*.74,w,.014,.021,'bronze')
    g.box(0,-.018,-.035,w+.114,.092,.040,'porphyry')


def bosporus(g):
    byzantine_palace(g,MosaicPanels(g))
    # The exposed rear and end apses carry the brick-and-marble courses of
    # the front loggia. The blocks turn each corner with staggered joints.
    for cx,cy,width,yaw in [(-.09,1.211,2.16,PI),(-1.174,.18,2.06,-PI/2)]:
        course=Joinery()
        for row,z in enumerate((.49,.562,.937,1.01,1.418,1.49,1.74)):
            n=8 if row%2==0 else 9
            for i in range(n):
                x=width*((i+.5)/n-.5)
                course.box(x,-.015,z,width/n-.012,.036,.049,
                           ('red','tile','ember','tile')[(2*row+i)%4])
        place(g,course,cx,cy,0,yaw)
    for cx,cy,yaw in [(-.09,1.243,PI),(-1.214,.18,-PI/2)]:
        wall=Joinery()
        for i in (-1,0,1):
            trim=Joinery()
            arched_light(trim,.208,.419)
            place(wall,trim,i*.523,0,1.136)
        place(g,wall,cx,cy,0,yaw)
    # Accent the ceremonial front with a hammered golden tree and paired
    # peacocks on a dark porphyry field. Solid outlines survive icon scaling.
    py=-1.577
    g.stick((0,py,1.857),(0,py,2.097),.026,'brass',end_width=.015,n=5)
    front_disc(g,0,py-.010,2.113,.032,'brass',9)
    for s in (-1,1):
        for j in range(3):
            z=1.896+j*.052
            dx=s*(.136-.027*j)
            g.stick((0,py,z),(dx,py,z+.045),.018,'brass',end_width=.007)
            front_disc(g,dx,py-.009,z+.046,.017,'brass',6)
        body=[(.18,1.881),(.23,1.928),(.239,1.99),(.272,1.992),
              (.301,1.945),(.392,1.926),(.496,1.875),(.341,1.895),(.284,1.867)]
        g.front([(s*x,z) for x,z in body],py,.012,'brass')
        for i in range(3):
            g.stick((s*.35,py-.009,1.91),
                    (s*(.46+i*.043),py-.009,1.888-i*.008),.010,'brass')
    # Pair of processional labara on porphyry pedestals beside the fore-stair.
    # Purple is permanent on the border; the central silk takes player colour.
    for s in (-1,1):
        x=s*.93
        y=-1.64
        spun(g,x,y,[(.091,.128),(.127,.139),(.176,.093),(.244,.076),(.271,.091)],
             8,['porphyry','lightstone','porphyry','lightstone'],PI/8)
        spun(g,x,y,[(.265,.024),(1.38,.022),(1.405,.044),(1.448,.032),(1.535,.006)],
             8,['bronze','brass','brass','brass'])
        g.stick((x-.176,y,1.355),(x+.176,y,1.355),.027,'brass',n=6)
        g.front([(x-.144,1.339),(x+.144,1.339),(x+.14,.991),
                 (x+.083,.932),(x,.976),(x-.083,.932),(x-.14,.991)],y-.018,.018,'wine')
        g.front([(x-.075,1.333),(x+.075,1.333),(x+.075,1.029),(x,.99),(x-.075,1.029)],
                y-.021,.006,'team')
        front_disc(g,x,y-.029,1.202,.044,'brass',10)
        for i in range(7):
            bx=x+(i-3)*.04
            top=.99-.038*(1-(abs(i-3)%2))
            g.stick((bx,y-.019,top+.032),(bx+s*.009,y-.018,top-.050),
                    .013,'brass',end_width=.008,n=4)
    for x,y in [(1.42,-1.315),(-1.285,-1.40),(1.419,.82)]:
        lantern(g,x,y,.968,.052,.135)
        g.stick((x,y,1.099),(x,y,1.162),.013,'bronze',n=4)


RECIPES = {
    'town_center_desert_oasis_dark':oasis,
    'town_center_byzantine_med_dark':bosporus,
}


def build_mesh(name,recipe):
    reset_scene()
    g=CourtMesh()
    recipe(g)
    g.remove_buried_faces()
    paints=paintbox() if recipe is oasis else palette(PIGMENTS)
    extra=palette({'porphyry':'723d55','bronze':'ae7847'})
    for tag in ('porphyry','bronze'):
        paints[tag]=extra[tag]
    paints['amber']=paints['window']
    obj=g.object(name,paints,ao=True)
    finish_pbr(obj,[PROFILES[tag] for tag in g.materials])
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for name,recipe in selected_assets(RECIPES.items(),only):
        build_mesh(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
