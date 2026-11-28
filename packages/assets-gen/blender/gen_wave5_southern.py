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
    from m18_w2_exotic_dark_desert_oasis import town
    town(g)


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
    from m18_w2_exotic_dark_byzantine_med import town
    town(g)


RECIPES = {
    'town_center_desert_oasis_dark':oasis,
    'town_center_byzantine_med_dark':bosporus,
}


def build_mesh(name,recipe):
    from m18_w2_exotic_dark_craft import sculpt
    return sculpt(name, recipe)


if __name__=='__main__':
    directory,only=generator_args()
    for name,recipe in selected_assets(RECIPES.items(),only):
        build_mesh(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
