"""A slate-roofed muster yard and a hewn stockade section for the western kingdom."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mathutils import Vector
from building_craft import Joinery, barrel, doorway, palette, pennant, shield
from common_utils import export_glb, reset_scene
from gen_buildings import weapon_rack
from gen_wave2_timber import PAINT, breeze, hewn_log
from gen_wave3_houses import casement, slate_roof
from gen_wave3_yards import effigy
from generator_cli import generator_args, selected_assets
from hero_royal import PROFILE, lamp
from pbr_craft import finish_pbr
from royal_masonry import clipped, crest_banner, masonry_face, place, royal_palette, turret


def earthwork(g, width, depth, height, rim, earth):
    """Low splayed skirt with chipped corners and a compacted, level working surface."""
    outline = [(-.48,-.30),(-.42,-.43),(-.25,-.49),(.07,-.48),(.33,-.50),
               (.46,-.40),(.50,-.17),(.48,.12),(.49,.32),(.39,.45),
               (.16,.49),(-.12,.47),(-.33,.49),(-.47,.37),(-.50,.16),(-.49,-.09)]
    rings = [[(x*width*scale,y*depth*scale,z) for x,y in outline]
             for z,scale in ((0,.97),(height*.22,1),(height,.89))]
    n = len(outline)
    g.rings(rings,[rim[0]] + [rim[i%len(rim)] for i in range(n)] +
            [rim[(i+1)%len(rim)] for i in range(n)] + [earth])


def fieldstone(g, x, y, z, rx, ry, h, phase, tint):
    rings = []
    for level,scale in ((0,.88),(.44,1),(1,.57)):
        rings.append([(x+rx*scale*cos(a+phase)*(1+.13*sin(3*a+phase)),
                       y+ry*scale*sin(a+phase),z+h*level) for a in (i*tau/5 for i in range(5))])
    g.rings(rings,tint)


def hall(g):
    x,y = -.38,.46
    w,d = 1.60,1.24
    front = y-d/2
    clipped(g,x,y,.083,w+.10,d+.10,.082,'mossstone')
    g.box(x,y,.162,w,d,.47,'mortar')
    g.box(x,y,.625,w-.018,d-.018,.57,'plaster')
    for xx,yy,length,angle in ((x,front,w,0),(x,y+d/2,w,pi),
                               (x+w/2,y,d,pi/2),(x-w/2,y,d,-pi/2)):
        face = Joinery()
        masonry_face(face,length,.47,4)
        for z in (.615,1.158):
            face.box(0,-.008,z-.162,length+.045,.077,.066,'oak')
        for i in range(5):
            post = (i/4-.5)*length
            face.box(post,-.023,.518,.061,.072,.50,'wood')
            if i<4:
                end = post+length/4
                za,zb = (.54,.97) if i%2==0 else (.97,.54)
                face.stick((post,-.024,za),(end,-.024,zb),.050,'oak')
        place(g,face,xx,yy,.162,angle)
    for end in (-1,1):
        yy = y+end*d/2
        g.front([(x-w/2,1.18),(x+w/2,1.18),(x,1.82)],yy,.05,'plaster')
        for k in (-1,0,1):
            px = x+k*.32
            top = 1.79-abs(k)*.26
            g.box(px,yy+end*.028,1.18,.045,.083,top-1.18,'oak')
        for side in (-1,1):
            g.stick((x,yy+end*.025,1.19),(x+side*.37,yy+end*.025,1.47),.049,'oak')
    slate_roof(g,x,y,1.19,1.88,1.50,.69)
    doorway(g,x,front-.052,.183,.40,.772)
    clipped(g,x,front-.27,.086,.64,.27,.064,'ashlar',.043)
    for side in (-1,1):
        casement(g,x+side*.55,front-.052,.73,.245,.325,shutters=True)
    crest_banner(g,x,front-.072,1.56,.23,.31)
    lamp(g,x+.283,front-.091,.81)


def barracks(g):
    earthwork(g,2.92,2.83,.085,('soil','mossstone','soil','stone'),'path')
    hall(g)
    turret(g,.81,.50,.081,.387,1.51)
    for i in range(10):
        angle = i*tau/10
        corbel = Joinery()
        clipped(corbel,0,0,0,.067,.079,.067,'ashlar',.016)
        clipped(corbel,0,-.024,.06,.093,.107,.075,'creamstone',.022)
        place(g,corbel,.81+.37*sin(angle),.50-.37*cos(angle),1.34,angle)
    crest_banner(g,.81,.105,1.31,.266,.52)
    pennant(g,.81,.50,1.54,.53,.34)
    effigy(g,.84,-.66)
    weapon_rack(g,-.89,-.70)
    shield(g,-1.02,-.83,.143,.207,.34)
    shield(g,-.72,-.83,.157,.202,.32)
    barrel(g,-1.00,.01,.087,.125,.284)
    barrel(g,-1.24,.21,.085,.093,.224)
    for i in range(4):
        x = -.39+.046*sin(i*1.8)
        clipped(g,x,-.52-i*.183,.085,.395+.055*cos(i),.163,.022,
                ('mossstone','ashlar','stone','mossstone')[i],.056)
    for i,(x,y) in enumerate(((-1.29,-.37),(-1.22,-.96),(-.93,-1.16),(-.70,-1.25),
                              (.56,-1.19),(1.12,-.93),(1.31,-.52),(1.28,.82),
                              (1.08,1.12),(-.76,1.20),(-1.11,.97))):
        fieldstone(g,x,y,.035,.067+.025*(i%3),.069,.075,i*.93,
                   ('mossstone','stone','ashlar')[i%3])


def rope_loop(g, points):
    # A continuous lashing lies around both timbers; use an indexed tube at each bend.
    points = [Vector(p) for p in points]
    vertices = []
    sides = 5
    for j,p in enumerate(points):
        tangent = (points[(j+1)%len(points)]-points[j-1]).normalized()
        u = tangent.cross(Vector((1,0,0))).normalized()
        v = tangent.cross(u)
        vertices.extend(p+.012*(u*cos(i*tau/sides)+v*sin(i*tau/sides)) for i in range(sides))
    start = len(g.verts)
    g.verts.extend(vertices)
    for j in range(len(points)):
        next_j = (j+1)%len(points)
        for i in range(sides):
            k = (i+1)%sides
            g.faces.append(tuple(start+n for n in
                                 (j*sides+i,j*sides+k,next_j*sides+k,next_j*sides+i)))
            g.materials.append('bast')


def palisade(g):
    earthwork(g,1.06,.69,.054,('schist','soil','moss','soil'),'soil')
    for i in range(7):
        x = (i-3)*.145
        y = -.055+.012*sin(2*i)
        h = (.76,.832,.797,.858,.78,.824,.766)[i]
        end_x = x+.012*cos(i*2.1)
        hewn_log(g,(x,y,.037),(end_x,y,h),.153,.145,9)
        # The shoulder follows the last bark ring. Two asymmetric axe cuts meet off-centre.
        def cut_ring(z,r,dx,dy):
            return [(end_x+dx+r*cos(pi+(j+.17)*tau/9),
                     y+dy+r*sin(pi+(j+.17)*tau/9),z) for j in range(9)]
        rings = [cut_ring(h-.01,.072,0,0),cut_ring(h+.056,.051,.004,0),
                 cut_ring(h+.14+.018*sin(i),.003,.016*cos(i),.008*sin(i))]
        grain = ['pale','split','pale','adze','split','pale','split','pale','adze']
        g.rings(rings,['pale']+grain+grain+['pale'])
    for level in (.331,.605):
        hewn_log(g,(-.49,.041,level),(.49,.045,level+.012),.108,.099,8)
        for i in (1,3,5):
            x = (i-3)*.145
            for sign in (-1,1):
                rope_loop(g,[(x+sign*.048*cos(a),-.015-.124*sin(a),
                              level+.005+sign*.065*sin(a+.55))
                             for a in (j*tau/8 for j in range(8))])
    for x in (-.29,.29):
        hewn_log(g,(x,.263,.055),(x,.086,.512),.103,.073,7)
        fieldstone(g,x,.267,.027,.081,.068,.069,x*3,'schist')
    for i,(x,y) in enumerate(((-.43,-.166),(-.27,-.218),(-.075,-.16),
                              (.244,-.185),(.395,-.155))):
        fieldstone(g,x,y,.031,.048,.034,.040,i,'granite' if i%2 else 'schist')
    breeze(g,.115,-.112,.795,.244,.117)


RECIPES = [('barracks_west_europe_feudal',barracks),('palisade_wall',palisade)]


def build(name, recipe):
    reset_scene()
    g = Joinery()
    recipe(g)
    if recipe is palisade:
        colors = palette({tag: value for tag,(value,_) in PAINT.items()})
        profiles = {tag: kind for tag,(_,kind) in PAINT.items()} | {'team':'team'}
    else:
        colors = royal_palette()
        colors['cord'] = colors['linen']
        profiles = PROFILE
    obj = g.object(name,colors,ao=True)
    finish_pbr(obj,[profiles[tag] for tag in g.materials])
    return obj


if __name__ == '__main__':
    outdir,only = generator_args()
    for name,recipe in selected_assets(RECIPES,only):
        build(name,recipe)
        export_glb(str(outdir/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
