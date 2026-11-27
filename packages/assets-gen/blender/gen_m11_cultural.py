"""Cultural scenery: carved masonry, static GLBs and their transparent HUD portraits."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
import imbuf
import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import delaunay_2d_cdt

from building_craft import Joinery, palette
from common_utils import export_glb, make_pbr_material, reset_scene
from gen_landscape import surface
from gen_portraits import photograph, resize, to_imbuf
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from royal_masonry import spun


# Blender X / Y / Z; Y is depth, Z is height before glTF conversion.
SPECS = {
    'bamboo_grove': ('nature', (1.80, 1.70, 3.40), 2400),
    'sakura_tree': ('nature', (2.10, 2.05, 3.15), 2400),
    'prop_chinese_archway': ('props', (2.40, .85, 2.70), 2400),
    'prop_torii_gate': ('props', (2.10, .65, 2.40), 2200),
    'prop_stone_lantern': ('props', (.65, .65, 1.45), 1200),
    'prop_desert_obelisk': ('props', (.95, .95, 3.20), 1400),
    'prop_nordic_runestone': ('props', (.95, .55, 2.30), 1400),
    'prop_bamboo_bridge': ('props', (2.80, 1.35, 1.15), 2200),
}

STONE = {
    'lichen': ('839054','earth'), 'wet': ('626659','granite'), 'granite': ('969587','granite'),
    'rim': ('b3ac95','granite'), 'moss': ('677349','earth'), 'lamp': ('ffb243','flame'),
    'dune': ('ac794d','stone'), 'honey': ('d9aa70','stone'), 'sand': ('c49562','stone'),
    'scribe': ('644a3d','stone'), 'ochre': ('a95b40','stone'), 'gold': ('edbb5c','gold'),
    'palegold': ('f6d990','gold'), 'bronze': ('987045','bronze'),
    'shale': ('65747c','stone'), 'split': ('454f58','stone'), 'edge': ('859297','stone'),
    'snow': ('e9ede6','plaster'), 'ice': ('8ecbd1','stone'), 'rust': ('c96d4f','stone'),
}


def paint(g, name):
    pigments = palette({k: v[0] for k, v in STONE.items()})
    obj = g.object(name, pigments, ao=True)
    glow = {}
    if 'lamp' in g.materials:
        glow['flame'] = make_pbr_material('MAT_AMBER_FIREBOX', (1,.53,.15,1), roughness=.53,
                                           emission_color=(1,.40,.075,1), emission_strength=1.4)
    finish_pbr(obj, [STONE[key][1] for key in g.materials], emissive_materials=glow)
    return obj


def lantern():
    g = Joinery()
    phase = pi / 6
    spun(g, 0, 0, [(0,.238),(.025,.25),(.112,.25),(.134,.219),(.149,.19),
                    (.168,.204),(.202,.204),(.218,.155),(.234,.123)], 6,
         ['wet','granite','rim','moss','granite','rim','granite','lichen'], phase)
    spun(g, 0, 0, [(.225,.115),(.248,.143),(.293,.14),(.331,.093),(.625,.084),
                    (.693,.116),(.711,.168),(.738,.197),(.771,.195),(.783,.162)], 12,
         ['wet','granite','lichen','granite','granite','rim','wet','rim','granite'])
    # Six open windows share the same interior. No opaque box behind the flame.
    for k in range(6):
        a = phase + tau*k/6
        x, y = .143*cos(a), .143*sin(a)
        spun(g,x,y,[(.773,.037),(.795,.037),(.805,.027),(.963,.026),
                    (.98,.035),(.993,.035)], 4, ['rim','wet','granite','rim','wet'], a)
    spun(g,0,0,[(.776,.052),(.795,.056),(.813,.032)], 8, ['wet','rim'])
    spun(g,0,0,[(.799,.016),(.837,.047),(.885,.04),(.931,.014),(.945,.003)], 8,
         ['lamp']*4)
    # Alternating roof vertices distinguish six raised corners from bowed eaves.
    levels = [(.986,.174,0),(1.017,.20,0),(1.058,.316,.063),
              (1.08,.321,.080),(1.09,.248,.039),(1.137,.177,.011),(1.223,.081,0)]
    loops = [[(r*(1 if i%2==0 else .88)*cos(phase+i*tau/12),
               r*(1 if i%2==0 else .88)*sin(phase+i*tau/12),
               z + (lift if i%2==0 else 0)) for i in range(12)] for z,r,lift in levels]
    roof_tags = ['wet'] + [(['wet','granite','rim','granite','lichen','granite'][j]
                            if j!=4 or i%4!=1 else 'moss')
                           for j in range(6) for i in range(12)] + ['rim']
    g.rings(loops, roof_tags)
    spun(g,0,0,[(1.21,.071),(1.23,.085),(1.254,.080),(1.269,.054),(1.283,.042),
                 (1.305,.077),(1.345,.076),(1.387,.043),(1.427,.016),(1.45,.004)],
         10,['moss','granite','rim','wet','granite','granite','rim','granite','rim'])
    return paint(g, 'Kasuga stone lantern')


def ribbon(points, width):
    """Mitered outline of a chisel stroke in the plane of the stone."""
    path = [Vector(p) for p in points]
    dirs = [(b-a).normalized() for a,b in zip(path,path[1:])]
    normals = [Vector((-d.y,d.x)) for d in dirs]
    offsets = []
    for i in range(len(path)):
        before, after = normals[max(0,i-1)], normals[min(i,len(normals)-1)]
        miter = (before+after).normalized()
        offsets.append(miter * (.5*width/max(.6,miter.dot(after))))
    return [v+d for v,d in zip(path,offsets)] + [v-d for v,d in reversed(list(zip(path,offsets)))]


def engrave(g, outline, cuts, project, stone, depth):
    """Triangulate the intact face around the actual chisel cuts, then add their
    recessed beds and side walls. Pigment lives in the grooves at grazing angles."""
    coords, loops = [], []
    for polygon in [outline] + [p for p,_ in cuts]:
        loop = list(range(len(coords),len(coords)+len(polygon)))
        # Blender's CDT assigns face owners only to counter-clockwise loops.
        area = sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(polygon,polygon[1:]+polygon[:1]))
        loops.append(loop if area>0 else loop[::-1])
        coords.extend(Vector(p) for p in polygon)
    edges = [(loop[i-1],v) for loop in loops for i,v in enumerate(loop)]
    verts,_,faces,_,_,owners = delaunay_2d_cdt(coords,edges,loops,1,1e-6)
    count = len(verts)
    points = [project(p.x,p.y,d) for d in (0,depth) for p in verts]
    polys, colors, edges_seen = [], [], {}
    for tri,ids in zip(faces,owners):
        if 0 not in ids:
            continue
        layer = max(ids)
        offset = count if layer else 0
        polys.append(tuple(v+offset for v in tri))
        colors.append(cuts[layer-1][1] if layer else stone)
        for i,a in enumerate(tri):
            b = tri[(i+1)%len(tri)]
            key = (min(a,b),max(a,b))
            previous = edges_seen.get(key)
            if previous is not None and bool(previous)!=bool(layer):
                lo,hi = (a,b) if layer else (b,a)
                polys.append((hi,lo,lo+count,hi+count))
                colors.append('split' if stone=='shale' else 'scribe')
            edges_seen[key] = layer
    surface(g, points, polys, colors)


def obelisk():
    g = Joinery()
    # Wind-rounded, chipped corners on the three diminishing foundation steps.
    for z,h,w,dx in [(0,.17,.95,0),(.164,.16,.76,.008),(.318,.15,.595,-.006)]:
        a = w/2
        xy = [(-a+.041,-a),(.16*a,-a),(.28*a,-a+.011),(a-.061,-a),
              (a,-a+.036),(a,a-.071),(a-.047,a),(-a+.025,a),(-a,a-.045),(-a,-a+.061)]
        g.rings([[(x*s+dx,y*s,zv+(min(0,x)*.014 if row==2 else 0)) for x,y in xy]
                 for row,(zv,s) in enumerate(((z,.974),(z+.023,1),(z+h-.015,.99),(z+h,.956)))],
                ['dune']+['dune']*10+['sand','sand','dune','sand','honey']*2+['honey']*11)
    low, high = .452, 2.91
    # Coordinates in each hieroglyph are local to a single narrow register.
    signs = {
        'sun': [[(.0,.78),(.46,.48),(.48,-.23),(.04,-.59),(-.44,-.28),(-.47,.44),(-.06,.76)]],
        'ibis': [[(-.82,-.58),(-.3,-.05),(-.03,.65),(.32,.91),(.42,.76),(.72,.62)],
                 [(-.64,-.51),(-.11,-.48),(.21,-.24),(.29,.22)], [(-.13,-.44),(-.19,-.74),(.14,-.77)]],
        'water': [[(-.85,y),(-.52,y+.23),(-.15,y-.03),(.22,y+.2),(.58,y-.05),(.86,y+.09)] for y in (-.35,.26)],
        'reed': [[(0,-.8),(0,.61)],[(0,-.54),(-.35,-.07),(-.58,.5)],[(0,-.31),(.33,.09),(.54,.62)]],
        'mountain': [[(-.83,-.54),(-.33,.41),(.02,-.23),(.34,.54),(.82,-.52)]],
        'staff': [[(-.20,-.77),(-.20,.56),(.12,.78),(.48,.58)]],
        'eye': [[(-.84,.12),(-.27,.52),(.24,.55),(.83,.14),(.2,-.19),(-.36,-.14),(-.83,.12)],
                [(.26,-.2),(.03,-.7),(-.34,-.83)]],
        'ankh': [[(.0,-.75),(0,.08),(-.33,.45),(-.2,.78),(.14,.83),(.34,.48),(0,.08)],
                 [(-.55,-.03),(.55,-.03)]],
        'jar': [[(-.28,.66),(-.16,.36),(-.52,.03),(-.4,-.56),(0,-.73),(.43,-.5),(.51,.02),
                 (.18,.38),(.27,.66)], [(-.35,.67),(.34,.67)]],
    }
    programs = [('sun','ibis','water','reed','mountain','eye'), ('ankh','reed','jar','water'),
                ('reed','mountain'), ('staff','mountain')]
    for side,register in enumerate(programs):
        a = side*pi/2
        def project(x,z,d):
            t = (z-low)/(high-low)
            half = .244-.068*t
            u,v = x*(half-.014), -half+d
            return u*cos(a)-v*sin(a),u*sin(a)+v*cos(a),z
        outer = [(-1,low),(1,low),(1,high),(-1,high)]
        cuts = []
        for j,sign in enumerate(register):
            z = high-.30-j*(1.83/max(1,len(register)-1))
            for path in signs[sign]:
                glyph = ribbon(path,.15)
                cuts.append(([(p.x*.65,z+p.y*.150) for p in glyph],'scribe'))
        # Return at the corners is a narrow, paler arris catching the light.
        engrave(g,outer,cuts,project,'sand',.012)
        edge = [project(1,low,0),project(1,high,0)]
        def turn(p):
            return -p[1],p[0],p[2]
        face = [edge[0],turn(project(-1,low,0)),turn(project(-1,high,0)),edge[1]]
        surface(g,face,[(0,1,2,3)],['honey'])
    spun(g,0,0,[(2.896,.248),(2.915,.252),(2.938,.245),(3.20,.004)],4,
         ['bronze','palegold','gold'],pi/4)
    return paint(g,'Sun court obelisk')


def runestone():
    g = Joinery()
    # A hewn sloping shoulder and a split heel frame the broad inscription face.
    outline = [(-.39,.057),(.352,.057),(.379,.34),(.30,.91),(.333,1.42),
               (.25,1.73),(.22,1.87),(-.16,2.13),(-.31,2.28),
               (-.38,2.16),(-.303,1.55),(-.406,1.40),(-.368,.91)]
    def front(x,z,d):
        return x,-.198+.021*z+.023*x+d,z
    here = [front(x,z,0) for x,z in outline]
    rear = [(x*.88+.018,.167+.022*sin(2.7*i),z*.956+.018) for i,(x,z) in enumerate(outline)]
    ridge = [(x-.006,.015+.035*sin(i*3.4),z+.017+.018*sin(i*2.1)) for i,(x,z) in enumerate(outline)]
    g.rings([here,ridge,rear],['split']+
            [('shale','split','edge','shale')[i%4] for i in range(len(here))]+
            [('shale','edge','split')[i%3] for i in range(len(here))]+['split'])
    # Shale cleaves into sloping facets. Split the reverse face along a high seam
    # and expose narrow mineral veins flush with selected facets.
    del g.faces[-1], g.materials[-1]
    del g.faces[0], g.materials[0]
    crest = Vector((.035,.240,.99))
    for i in range(len(rear)):
        a,b = Vector(rear[i]),Vector(rear[(i+1)%len(rear)])
        surface(g,[b,a,crest],[(0,1,2)],[('shale','split','shale','edge')[i%4]])
        if i in (2,5,7,9):
            normal = (a-b).cross(crest-b).normalized()*.001
            p,q = a.lerp(b,.20),a.lerp(b,.34)
            face = [p.lerp(crest,.10),q.lerp(crest,.12),q.lerp(crest,.74),p.lerp(crest,.89)]
            surface(g,[v+normal for v in face],[(0,1,2,3)],['edge'])
    # Two differently pigmented bodies braid down the face. A broken blue
    # stroke passes behind the red at one crossing and over it at the next.
    serpent = [(-.188,1.78),(-.093,1.823),(.08,1.79),(.166,1.68),(.142,1.56),
               (-.125,1.32),(-.14,1.17),(-.033,1.04),(.17,.846),(.174,.712),
               (.061,.599),(-.117,.468),(-.155,.346),(-.094,.27),(.064,.277),(.125,.34)]
    blue = [(-.065,1.65),(-.17,1.60),(-.16,1.46),(-.016,1.32),(.125,1.15),
            (.123,1.00),(.041,.888),(-.151,.71),(-.169,.57),(-.068,.443),
            (.144,.366),(.205,.264),(.167,.181),(.07,.175),(.049,.235)]
    cuts = [(ribbon(blue,.081),'ice'),(ribbon(serpent,.098),'rust'),
            (ribbon(blue[4:9],.081),'ice'),
            ([(-.257,1.795),(-.218,1.867),(-.148,1.909),(-.085,1.901),(-.047,1.831),
              (-.112,1.79),(-.161,1.793),(-.221,1.777),(-.206,1.81)],'rust'),
            (ribbon([(-.19,1.794),(-.227,1.748),(-.256,1.745)],.016),'rust'),
            ([(-.177,1.851),(-.149,1.869),(-.125,1.855),(-.155,1.845)],'snow'),
            (ribbon([(.121,.337),(.178,.369),(.226,.327),(.212,.27),(.17,.251)],.031),'rust')]
    sigils = [[(0,0),(0,1)],[(0,.76),(.73,.40)]], [[(0,0),(0,1),(.72,.65),(0,.42)]], [
        [(-.38,0),(.35,1)],[(.42,0),(-.38,1)]], [[(0,0),(0,1)],[(-.52,.45),(0,.74),(.48,.48)]]
    for side in (-1,1):
        for j in range(5):
            x,z = side*(.247-.015*j),.50+j*.216
            for path in sigils[(j+int(side>0))%4]:
                cuts.append((ribbon([(x+u*.061,z+v*.115) for u,v in path],.016),'rust'))
    engrave(g,outline,cuts,front,'shale',.014)
    # Snow laps over the upper split, thickest on the broken left corner.
    indices = [9,8,7,6,5]
    snow_loops = []
    for j,i in enumerate(indices):
        x,y,z = here[i]
        snow_loops.append([(x-.008,y+.015,z-.025-.024*(j%2)),(x,y+.025,z+.026),
                           (ridge[i][0],ridge[i][1],ridge[i][2]+.041),
                           (rear[i][0],rear[i][1],rear[i][2]+.016),
                           (rear[i][0],rear[i][1]+.004,rear[i][2]-.016)])
    g.rings(snow_loops,'snow')
    for k,(x,y,r,h) in enumerate([(-.345,-.12,.114,.14),(.285,-.17,.143,.118),
                                    (-.135,-.201,.098,.084),(.337,.055,.104,.138),(-.28,.125,.171,.092)]):
        spun(g,x,y,[(0,r*.83),(h*.34,r),(h*.89,r*.67),(h,r*.26)],7,
             ['split','shale','lichen' if k%2==0 else 'edge'], k)
    return paint(g,'Frost shoulder serpent stone')


def fit_model(size, limit):
    bpy.context.view_layer.update()
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
    points = [obj.matrix_world @ v.co for obj in meshes for v in obj.data.vertices]
    lo, hi = [Vector([fn(v[i] for v in points) for i in range(3)]) for fn in (min,max)]
    pivot = Vector(((lo.x+hi.x)/2, (lo.y+hi.y)/2, lo.z))
    fit = Matrix.Diagonal(Vector([size[i]/(hi[i]-lo[i]) for i in range(3)]+[1]))
    transform = fit @ Matrix.Translation(-pivot)
    tris = 0
    for obj in meshes:
        obj.data.transform(transform @ obj.matrix_world)
        obj.matrix_world = Matrix.Identity(4)
        obj.data.calc_loop_triangles()
        tris += len(obj.data.loop_triangles)
    if tris > limit:
        raise ValueError(f'{meshes[0].name}: {tris} triangles exceeds {limit}')


def transparent_icon(model, filename, exposure):
    angle = 25 if model.stem != 'prop_bamboo_bridge' else 18
    pixels,_ = photograph(model, model.parent.name, exposure, ('idle',1,angle))
    # Average premultiplied colour before restoring straight PNG alpha. This
    # preserves leaf gaps and avoids dark fringes on pale terrain or HUDs.
    pixels = pixels.copy()
    pixels[:,:,:3] = (pixels[:,:,:3] * (pixels[:,:,3:4].astype(float)/255)).round()
    scale = 476/max(pixels.shape[:2])
    w,h = [max(1,round(v*scale)) for v in (pixels.shape[1],pixels.shape[0])]
    canvas = np.zeros((512,512,4), dtype=np.uint8)
    x,y = (512-w)//2,(512-h)//2
    canvas[y:y+h,x:x+w] = resize(pixels,w,h)
    out = canvas.reshape(128,4,128,4,4).mean(axis=(1,3))
    out[:,:,:3] *= 255/np.maximum(1,out[:,:,3:4])
    buf = to_imbuf(np.rint(np.clip(out,0,255)).astype(np.uint8))
    try:
        imbuf.write(buf, filepath=str(filename))
    finally:
        buf.free()


def build(root, ids):
    from m11_flora import BUILDERS as flora
    from m11_cultural_props import BUILDERS as structures
    builders = {**flora, **structures, 'prop_stone_lantern': lantern,
                'prop_desert_obelisk': obelisk, 'prop_nordic_runestone': runestone}
    icons = root.parent / 'icons'
    icons.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.portraits-', dir=icons) as studio:
        for name in selected_assets(SPECS, ids, key=str):
            folder, size, limit = SPECS[name]
            reset_scene()
            builders[name]()
            fit_model(size,limit)
            model = root/folder/(name+'.glb')
            export_glb(str(model),export_vertex_color='ACTIVE',export_tangents=True)
            transparent_icon(model, icons/(name+'.png'), Path(studio)/'exposure.png')


if __name__ == '__main__':
    build(*generator_args())
