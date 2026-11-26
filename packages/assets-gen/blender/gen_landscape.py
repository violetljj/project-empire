"""Harvest plots, shallow-water bridge and hand-painted scatter for the strategic map."""

from math import cos, sin, tau, pi
from pathlib import Path
from random import Random
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from landscape_wheat import add_wheat_ribbons
from landscape_grain import surface_paint


PIGMENTS = {
    'earth': '6a4837', 'loam': '845b3f', 'tilth': 'a27b4f', 'sward': '84905b',
    'rye': 'c9a24e', 'awn': 'f0cb78', 'kernel': 'd8ad52', 'amber': 'b68342',
    'blade': '9c9a45', 'mature': 'e2b25a', 'fibre': 'e4ca89', 'twine': '715139',
    'reed': '728552', 'fresh': '94a968', 'leaf': '4a704c',
    'poppy': 'd66045', 'coral': 'ee8162', 'cream': 'f7e8b9', 'ochre': 'e5ac3f',
    'shale': '676f72', 'gneiss': '899092', 'silver': 'a8aa9e', 'lichen': '869557',
    'moss': '677d4f', 'quartz': 'ccc6b0', 'bark': '76503c', 'oakshade': '8c6041',
    'heartwood': 'af8457', 'weathered': 'c09c6f', 'rope': 'c8a67b',
}


def chamfer_path(x, y, w, d, cut):
    return [(x + a, y + b) for a, b in [
        (-w/2+cut, -d/2), (w/2-cut, -d/2), (w/2, -d/2+cut), (w/2, d/2-cut),
        (w/2-cut, d/2), (-w/2+cut, d/2), (-w/2, d/2-cut), (-w/2, -d/2+cut),
    ]]


def ground_loop(g, outlines, shades):
    g.rings([[(x, y, z) for x, y in outline] for z, outline in outlines], shades)


def surface(g, points, faces, colors):
    # These are open, individually oriented painted surfaces, e.g. leaves and bark checks.
    offset = len(g.verts)
    g.verts.extend(Vector(v) for v in points)
    for face, color in zip(faces, colors):
        g.faces.append(tuple(offset + i for i in face))
        g.materials.append(color)


def leaf(g, base, tip, width, colors):
    """A folded, wind-bent lanceolate leaf with a real central ridge."""
    a, b = Vector(base), Vector(tip)
    d = b - a
    across = Vector((-d.y, d.x, 0))
    if across.length < .0001:
        across = Vector((1, 0, 0))
    across.normalize()
    shoulder = a + d * .53
    crest = shoulder + Vector((0, 0, width * .43))
    surface(g, [a, shoulder + across * width, crest, shoulder - across * width, b],
            [(0, 2, 1), (1, 2, 4), (0, 3, 2), (2, 3, 4)],
            [colors[0], colors[0], colors[1], colors[1]])


def ear(g, x, y, z, h, tilt, seed_shade):
    # Two folded seed faces and a slender awn give each head a quite separate silhouette.
    tip_x, tip_y = x + tilt, y + .028
    w = .027
    mid = (x + tilt*.54, y + .014, z + .58*h)
    pts = [(x, y, z), (mid[0]-w, mid[1], mid[2]), (mid[0], mid[1]-.018, mid[2]+.008),
           (mid[0]+w, mid[1], mid[2]), (mid[0], mid[1]+.016, mid[2]), (tip_x, tip_y, z+h)]
    g.solid(pts, [(0,1,2),(0,2,3),(0,3,4),(0,4,1),(1,5,2),(2,5,3),(3,5,4),(4,5,1)],
            ['rye', 'kernel', 'amber', 'rye', 'awn', seed_shade, 'mature', 'kernel'])


def wheat_stand(g, rng, x, y, height):
    sway = .040 + .025 * sin(y * 3.8 + x * 1.7)
    for shift, gain in ((-.035, .92), (.045, 1.0)):
        root = (x + shift, y + rng.uniform(-.018, .018), .064)
        throat = (root[0]+sway, root[1]+.032, height*gain-.09)
        if shift < 0:
            leaf(g, root, throat, .022, ('blade', 'rye'))
        else:
            surface(g,[root,(root[0]+.028,root[1]-.008,root[2]+.018),throat],
                    [(0,1,2)],['rye'])
        ear(g, *throat, .087, sway*.70, rng.choice(('fibre', 'mature', 'awn')))
    surface(g,[(x,y,.067),(x+.048,y-.045,.105),(x+.102,y-.048,height*.64)],
            [(0,1,2)],['blade'])


def farm(g):
    rng = Random(511)
    # The rolled earthen bank and the field ends are slightly clipped like a real sod cut.
    ground_loop(g, [(0, chamfer_path(0,0,2.83,2.83,.13)),
                    (.038, chamfer_path(0,0,2.82,2.82,.14)),
                    (.061, chamfer_path(0,0,2.76,2.76,.15))],
                ['earth'] + ['earth']*8 + ['tilth']*8 + ['loam'])
    for row in range(8):
        x = -1.14 + row*.318
        yy = [-1.25 + step * 2.5/4 for step in range(5)]
        points = []
        for y in yy:
            ridge_x = x + .016*sin(y*2.4 + row*.52)
            points.extend([(ridge_x-.117,y,.06), (ridge_x-.045,y,.075),
                           (ridge_x+.010,y,.092), (ridge_x+.107,y,.062)])
        faces, colors = [], []
        for step in range(len(yy)-1):
            for col in range(3):
                i = 4*step + col
                faces.append((i, i+1, i+5, i+4))
                colors.append(['loam','tilth','earth'][col])
        surface(g, points, faces, colors)
        # The crop canopy stays continuous between the individual foreground ears.
        # The ends taper down to reveal the fresh cuts along the harvested wedge.
        start = -.46 if row >= 5 else -1.23
        points, faces, shades = [], [], []
        sections = 5 if row >= 5 else 7
        for s in range(sections):
            t = s/(sections-1)
            y = start + (1.23-start)*t
            scale = .43 if s in (0,sections-1) else 1
            crest = .117+.019*sin(4*y+row*.76)+.014*sin(s*2.39)
            drift = .023*sin(2.9*y+row*.55)
            points.extend([(x+drift+dx*scale,y,z) for dx,z in
                           ((-.104,.077),(-.065,crest-.017),(.014,crest+.014),(.072,crest-.013),(.103,.079))])
        for s in range(sections-1):
            for i,mat in enumerate(('amber','rye','amber','blade')):
                j=5*s+i
                faces.append((j,j+1,j+6,j+5))
                shades.append(mat if s%4 else ('rye' if i==2 else mat))
        surface(g,points,faces,shades)
        for bunch in range(6):
            y = -1.13 + bunch * .45 + rng.uniform(-.037,.037)
            # Harvested wedge exposes furrows and leaves space for the tied sheaves.
            if y < -.51 and row >= 5:
                if bunch % 2 == 0 and row != 7:
                    for dx in (-.038,.022):
                        leaf(g,(x+dx,y,.076),(x+dx+.02,y+.01,.128),.013,('amber','rye'))
                continue
            px = x + rng.uniform(-.032,.032)
            h = .259 + .031*sin(y*3.2 + row*.77) + rng.uniform(-.024,.027)
            wheat_stand(g, rng, px, y, h)
    # Three leaning stacks have flared feet, a cinched waist and splayed golden ears.
    for i,(x,y,hh) in enumerate(((.97,-.94,.255),(.78,-.82,.235),(1.13,-.77,.25))):
        radii = [(0,.128),(.075,.094),(.134,.061),(.153,.064),(.202,.092),(hh,.067)]
        loops=[]
        for iz,(z,r) in enumerate(radii):
            loops.append([(x+z*.16+r*cos(k*tau/6+i*.27),y+r*.82*sin(k*tau/6+i*.27),
                           .066+z+(k%3)*.008*(iz==5)) for k in range(6)])
        faces = ['amber']
        for level in range(len(loops)-1):
            faces += [('twine' if level==2 else ['mature','rye','fibre'][k%3]) for k in range(6)]
        g.rings(loops,faces+['awn'])
    # A low split-rail corner fence; asymmetric openings lead onto the walking path.
    for x,y in [(-1.31,.40),(-1.31,1.30),(-.44,1.30),(1.33,-1.26)]:
        g.pillar(x,y,.055,.057,.050,.260,'bark',5)
        g.pillar(x,y,.315,.051,.027,.040,'weathered',5)
    for a,b in [((-1.31,.40),(-1.31,1.30)),((-1.31,1.30),(-.44,1.30))]:
        for z in (.154,.248):
            g.stick((*a,z),(*b,z+.012),.055,'heartwood',.04)


def bridge(g):
    rng = Random(44)
    def elevation(y):
        return .052 + .270*(1-(y/.915)**2)
    # Flared, stepped sandstone abutments make the load path and the access ramps visible.
    for side in (-1,1):
        ground_loop(g, [(0, chamfer_path(0,side*.735,1.83,.350,.089)),
                        (.053,chamfer_path(0,side*.735,1.78,.351,.085)),
                        (.080,chamfer_path(0,side*.735,1.60,.315,.075))],
                    ['shale']+['gneiss','shale']*4+['silver','gneiss']*4+['silver'])
    # Continuous cambered stringers, hewn from crooked oak, meet each pile cap.
    for x in (-.43,.43):
        rings = []
        for i in range(9):
            y = -.88 + i*.22
            z = elevation(y)
            rings.append([(x+dx,y,z+dz) for dx,dz in ((-.057,-.055),(.057,-.055),(.057,.045),(-.057,.045))])
        g.rings(rings,'bark')
    for index in range(15):
        y = -.854+index*.122
        w = 1.14 + rng.uniform(-.033,.035)
        d = .117
        loop = chamfer_path(rng.uniform(-.012,.012), y, w, d, .022)
        upper = [(x,yp,elevation(yp)+.065+.004*x) for x,yp in loop]
        lower = [(x,yp,z-.045) for x,yp,z in upper]
        shade = rng.choice(('heartwood','oakshade','weathered','heartwood'))
        g.rings([lower,upper], ['bark']+['oakshade']*8+[shade])
        for s in (-1,1):
            x = s*.43
            g.pillar(x,y,elevation(y)+.063+.004*x,.019,.015,.009,'iron',6)
        if index%2==0:
            xx = rng.uniform(-.27,.05)
            y1 = y + .025
            def plankskin(x, py):
                return (x, py, elevation(py)+.068+.004*x)
            surface(g,[plankskin(xx,y1),plankskin(xx+.24,y1-.010),plankskin(xx+.42,y1+.002),
                       plankskin(xx+.19,y1+.004)],[(0,1,2,3)],['oakshade'])
    for side in (-1,1):
        x = side*.525
        posts = [-.78,-.39,0,.39,.78]
        for y in posts:
            z=elevation(y)
            start = .022 if abs(y)>.70 else z-.105
            g.pillar(x,y,start,.055,.046,z+.333-start,'bark',6)
            g.pillar(x,y,z+.332,.047,.035,.022,'weathered',6)
            g.pillar(x,y,z+.275,.050,.049,.025,'rope',6)
        for ya,yb in zip(posts,posts[1:]):
            # Split rail ends are let into the posts at each change of pitch.
            g.stick((x,ya,elevation(ya)+.312),(x,yb,elevation(yb)+.312),.050,'heartwood')
            g.stick((x,ya,elevation(ya)+.168),(x,yb,elevation(yb)+.168),.034,'weathered')
        for y in (-.46,.46):
            g.pillar(x,y,.015,.054,.043,elevation(y),'bark',6)
            for dy in (-.24,.24):
                g.stick((x,y,.035),(x,y+dy,elevation(y+dy)-.018),.064,'heartwood')
    for y in (-.57,.57):
        g.stick((-.76,y,.048),(.76,y,.048),.070,'bark')
        for side in (-1,1):
            g.stick((side*.55,y,.071),(side*.38,y,elevation(y)+.008),.055,'heartwood')


def rock_cluster(g):
    rng = Random(1047)
    blocks = [(-.13,.05,.413,.296,.391),(.22,.16,.288,.242,.238),
              (.27,-.23,.235,.196,.164),(-.36,-.21,.159,.127,.117),
              (-.34,.28,.169,.147,.115),(.41,-.03,.11,.098,.068)]
    for i,(x,y,rx,ry,h) in enumerate(blocks):
        n = 7 if i<3 else 6
        angles = [(k+rng.uniform(-.19,.19))*tau/n + i*.71 for k in range(n)]
        loops = []
        for r,z,dx in ((.83,0,0),(1,.25,0),(.88,.64,.015),(.65,.84,.024)):
            loop=[]
            for k,a in enumerate(angles):
                wobble = 1+.09*sin(k*2.3+i*.87)
                loop.append((x+dx+rx*r*wobble*cos(a), y+ry*r*wobble*sin(a),
                             h*(z+.13*cos(a+i*.75)*(z>0)+.14*sin(k*2.1+i)*z)))
            loops.append(loop)
        apex = (x-.02, y+.037, h)
        for ring, band in zip(range(3),('shale','gneiss','silver')):
            for k in range(n):
                j = (k+1)%n
                # A cracked shoulder carries grey-green lichen down the sheltered face.
                color = 'moss' if ring==2 and sin(angles[k]+i)>.30 else (
                    'gneiss' if ring>0 and (k+i+ring)%3 else band)
                surface(g,[loops[ring][k],loops[ring][j],loops[ring+1][j],loops[ring+1][k]],
                        [(0,1,2),(0,2,3)], [color, color])
        for k in range(n):
            a,b = Vector(loops[-1][k]),Vector(loops[-1][(k+1)%n])
            c = Vector(apex)
            moss = cos(angles[k]-i*.5) > -.28
            surface(g,[a,b,c],[(0,1,2)],['moss' if moss else 'silver'])
            if moss:
                aa,bb,cc = [v + Vector((0,0,.0025)) for v in (a,b,c)]
                pts = [aa.lerp(cc,.12),aa.lerp(bb,.39).lerp(cc,.21),bb.lerp(cc,.47),cc.lerp(aa,.40)]
                surface(g,pts,[(0,1,2,3)],['lichen'])
            for _ in range(1 if i<3 else 0):
                u,v = rng.uniform(.12,.50),rng.uniform(.16,.33)
                center=a+(b-a)*u+(c-a)*v+Vector((0,0,.004))
                ur=(b-a)*rng.uniform(.028,.075)
                vr=(c-a)*rng.uniform(.026,.064)
                surface(g,[center+ur,center+vr,center-ur,center-vr],
                        [(0,1,2,3)],['fibre' if moss else 'quartz'])
        # Small, tapered quartz seams cross selected rock faces flush to the facets.
        if i in (0,2):
            for k in (4,5):
                j=(k+1)%n
                a,b,c,d=[Vector(v) for v in (loops[1][k],loops[1][j],loops[2][j],loops[2][k])]
                outward=Vector((cos(angles[k]),sin(angles[k]),0))*.003
                pts=[a.lerp(d,.37)+outward,b.lerp(c,.44)+outward,b.lerp(c,.48)+outward,a.lerp(d,.39)+outward]
                surface(g,pts,[(0,1,2,3)],['quartz'])
    for x,y in ((-.40,-.13),(.17,-.30),(.16,.30)):
        for j in range(4):
            angle=rng.uniform(0,tau)
            leaf(g,(x,y,.004),(x+.065*cos(angle),y+.068*sin(angle),rng.uniform(.047,.105)),
                 .013,('moss','lichen'))


def flowers(g):
    rng = Random(71)
    # Basal leaves and meadow blades are folded surfaces: one batch can scatter a whole verge.
    for cx,cy in ((-.061,.012),(.070,.043),(.008,-.050)):
        for i in range(4):
            a=i*tau/4+rng.uniform(-.40,.40)
            rr=rng.uniform(.105,.20)
            lean=(rr*cos(a),rr*sin(a))
            leaf(g,(cx+.12*lean[0],cy+.12*lean[1],0),
                 (cx+lean[0],cy+lean[1],rng.uniform(.092,.212)),rng.uniform(.012,.026),
                 ('leaf' if i%2 else 'reed','fresh'))
    # Arching straw-colored wild oats extend the fan beyond the round flower heads.
    for x,y,h in ((-.155,.047,.202),(.137,.075,.224)):
        root=Vector((x*.19,y*.19,.006))
        elbow=Vector((x*.50,y*.50,h*.82))
        tip=Vector((x,y,h))
        width=Vector((0,.007,0))
        surface(g,[root-width,root+width,elbow+width,elbow-width,tip],
                [(0,1,2,3),(2,4,3)],['reed','rye'])
        for j in range(3):
            p=elbow.lerp(tip,.19+j*.28)
            surface(g,[p,p+Vector((x*.08,-.005,.029)),p+Vector((x*.18,.002,.040)),
                       p+Vector((x*.12,.006,.015))],[(0,1,2),(0,2,3)],['kernel','awn'])
    for index,(x,y,h,tone) in enumerate([(-.083,-.019,.226,'poppy'),(.080,.014,.196,'cream'),
                                          (-.021,.065,.267,'ochre'),(.110,-.060,.156,'cream')]):
        pos = Vector((x+.034,y+.015,h))
        g.stick((x*.33,y*.33,0),pos,.012,'reed',.006,n=3)
        petals = 4 if tone=='poppy' else 5
        for i in range(petals):
            a=tau*i/petals + .45*index
            v=Vector((cos(a),sin(a),0))
            cross=Vector((-sin(a),cos(a),0))
            length=.039 if tone=='poppy' else .029
            tip=pos+v*length+Vector((0,0,.019))
            width=.018 if tone=='poppy' else .012
            points=[pos,tip-v*.012-cross*width,tip+v*.004,tip-v*.010+cross*width]
            surface(g,points,[(0,1,2),(0,2,3)],['coral' if tone=='poppy' and i%2 else tone,tone])
        around=[pos+Vector((.012*cos(i*tau/5),.012*sin(i*tau/5),.008)) for i in range(5)]
        surface(g,around,[(0,1,2,3,4)],['earth' if tone=='poppy' else 'ochre'])
        # A forked spray and two smaller buds tie the flowers to the central tuft.
        shoulder = pos*.72
        for side in (-1,1):
            bud=pos+Vector((side*.033,.011,-.015))
            width=Vector((.004,0,0))
            surface(g,[shoulder-width,shoulder+width,bud,
                       bud+Vector((-.012,-.012,.006)),bud+Vector((.012,.001,.017)),
                       bud+Vector((-.002,.012,.009))],[(0,1,2),(2,3,4),(2,4,5)],['leaf',tone,tone])


def main(directory, only=None):
    recipes = [('farm','buildings',farm), ('prop_bridge_wood','props',bridge),
               ('prop_rock_cluster','props',rock_cluster), ('prop_flowers_grass','props',flowers)]
    for name, folder, shape in selected_assets(recipes, only):
        reset_scene()
        g = Joinery()
        shape(g)
        # Decorations have asymmetric silhouettes. Center the finished geometric envelope in the tile.
        shift = Vector((-(min(p.x for p in g.verts)+max(p.x for p in g.verts))/2,
                        -(min(p.y for p in g.verts)+max(p.y for p in g.verts))/2,
                        -min(p.z for p in g.verts)))
        for vertex in g.verts:
            vertex += shift
        model = g.object(name, palette(PIGMENTS), ao=True)
        if name in ('prop_bridge_wood','prop_rock_cluster'):
            surface_paint(model,g.materials,wood=name=='prop_bridge_wood')
        triangles = sum(len(face)-2 for face in g.faces)
        if name=='farm':
            triangles += add_wheat_ribbons()
        ceiling = {'farm':3500,'prop_bridge_wood':3500,'prop_rock_cluster':800,'prop_flowers_grass':180}[name]
        if triangles > ceiling:
            raise ValueError(f'{name} has {triangles} triangles; maximum {ceiling}')
        if name=='farm' and max(p.z for p in g.verts)>.45:
            raise ValueError('Mature wheat exceeds the walkable height allowance')
        export_glb(str(directory/folder/(name+'.glb')),export_vertex_color='ACTIVE')


if __name__ == '__main__':
    main(*generator_args())
