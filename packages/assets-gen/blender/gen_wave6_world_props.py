"""The gilded reliquary, packhorse bridge, mossy outcrop and flowering verge."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generator_cli import generator_args, selected_assets
from gen_landscape import chamfer_path, surface
from hero_ecology import build_ecology


UP = Vector((0, 0, 1))
SWATCHES = {
    'marble': {'porphyry': '705956', 'travertine': 'b9a383'},
    'gold': {'gilt': 'f4bf54', 'pale_gold': 'ffe497'},
    'bronze': {'patina': '92643a', 'clasp': 'cb9859'},
    'cloth': {'velvet': 'a02443', 'nap': 'c23a4a', 'enamel': '22666b'},
    'amber': {'light': 'ffca69'},
    'wood': {'beam': '785037', 'plank': 'b67e4e', 'oak': 'a46d45', 'worn': 'c99a69'},
    'endgrain': {'cut': 'a98259'}, 'steel': {'strap': '536367', 'nail': 'a6a89a'},
    'stone': {'ashlar': '948e7f', 'weathered': 'ada593', 'joint': '686d67'},
    'granite': {'cleft': '575e60', 'slate': '727c7a', 'bed': '898b80',
                'mica': 'aaa494', 'sandstone': 'a19b89', 'talus': '858479'},
    'earth': {'moss': '768854', 'lichen': '9aa366', 'peat': '627950'},
    'leaf': {'blade': '598054', 'meadow': '789944', 'young': 'a2af61', 'rush': '739553',
             'calyx': '788e4e', 'cream': 'ffecc6', 'ivory': 'fff7db', 'honey': 'e8a448',
             'butter': 'ffcf52', 'cornflower': '7da9d7', 'sky': 'b1d3ee', 'pollen': 'd58c30'},
}
COLORS = {tag: rgb for swatch in SWATCHES.values() for tag, rgb in swatch.items()}
PROFILES = {tag: profile for profile, swatch in SWATCHES.items() for tag in swatch}


def turning(g, x, y, levels, sides, phase=0):
    """Lathe profile; the tint on each level colours the band below it."""
    rings, shades = [], [levels[0][2]]
    for z, radius, tint in levels:
        if rings:
            shades.extend([tint] * sides)
        rings.append([(x + radius*cos(a), y + radius*sin(a), z)
                      for a in (phase + i*tau/sides for i in range(sides))])
    g.rings(rings, shades + [levels[-1][2]])


def rib(g, path, normal, width, depth, tint):
    """Continuous diamond-section moulding around a planar arch or a bent timber."""
    points = [Vector(p) for p in path]
    axis = Vector(normal).normalized()
    verts = []
    for i, p in enumerate(points):
        along = points[min(i+1, len(points)-1)] - points[max(i-1, 0)]
        across = along.cross(axis).normalized()
        verts.extend([p+axis*depth, p+across*width, p-axis*depth, p-across*width])
    faces = [(3, 2, 1, 0)]
    for i in range(len(points)-1):
        for j in range(4):
            k = (j+1) % 4
            faces.append((4*i+j, 4*i+k, 4*i+4+k, 4*i+4+j))
    faces.append(tuple(range(len(verts)-4, len(verts))))
    surface(g, verts, faces, [tint] * len(faces))


def lancet(g, center, direction, radius, rise, width, tint):
    direction = Vector(direction)
    profile = [(-1, 0), (-.93, .32), (-.73, .57), (-.38, .79), (0, 1),
               (.38, .79), (.73, .57), (.93, .32), (1, 0)]
    rib(g, [Vector(center) + direction*(r*radius) + UP*(z*rise) for r,z in profile],
        direction.cross(UP), width, width*.76, tint)


def reliquary(g):
    for z, w, d, h, dye in [(0, .81, .64, .076, 'porphyry'), (.067, .78, .61, .042, 'travertine'),
                            (.104, .69, .53, .064, 'velvet'), (.164, .72, .55, .025, 'gilt')]:
        g.bevel_box(0, 0, z, w, d, h, dye, bevel=.028)
    # The embroidered crimson runner falls between the feet of the removable casket.
    for side in (-1, 1):
        y = side*.273
        g.front([(-.14,.174),(.14,.174),(.14,.087),(.09,.093),(0,.045),(-.09,.093),(-.14,.087)],
                min(y, y+side*.014), .014, 'nap')
        g.front([(-.034,.113),(0,.147),(.034,.113),(0,.079)], y+side*.018-.002, .004, 'gilt')
    for x in (-.287, .287):
        for y in (-.20, .20):
            turning(g, x, y, [(.18,.040,'patina'),(.205,.047,'gilt'),(.232,.027,'patina'),
                              (.263,.044,'pale_gold'),(.42,.027,'gilt'),(.445,.043,'pale_gold'),
                              (.467,.031,'patina'),(.52,.033,'gilt'),(.605,.005,'pale_gold')], 6)
    g.bevel_box(0, 0, .199, .61, .43, .047, 'patina', .013)
    g.bevel_box(0, 0, .234, .60, .42, .027, 'enamel', .009)
    # Side galleries frame the suspended jewel. The openings pass right through the chest.
    for y in (-.202, .202):
        g.stick((-.29,y,.268), (.29,y,.268), .023, 'gilt')
        g.stick((-.287,y,.467), (.287,y,.467), .020, 'clasp')
        for x in (-.144, .144):
            lancet(g, (x,y,.323), (1,0,0), .141, .145, .012, 'pale_gold')
        turning(g, 0, y, [(.253,.021,'gilt'),(.276,.025,'clasp'),(.338,.014,'pale_gold')], 5)
    for x in (-.287, .287):
        lancet(g, (x,0,.340), (0,1,0), .20, .186, .013, 'gilt')
    # A gilt cage with an open spine keeps the light visible from the overhead game camera.
    for x in (-.281, 0, .281):
        lancet(g, (x,0,.465), (0,1,0), .20, .155, .018, 'gilt')
    for y in (-.13, .13):
        g.stick((-.285,y,.572), (.285,y,.572), .017, 'clasp')
    g.stick((-.314,0,.620), (.314,0,.620), .026, 'gilt')
    for x in (-.265, 0, .265):
        turning(g, x, 0, [(.616,.016,'patina'),(.638,.026,'gilt'),(.674,.006,'pale_gold')], 6)
    turning(g, 0, 0, [(.254,.070,'gilt'),(.273,.115,'patina'),(.30,.086,'pale_gold'),
                      (.338,.127,'gilt'),(.346,.121,'pale_gold')], 10)
    turning(g, 0, 0, [(.332,.065,'light'),(.392,.105,'light'),(.444,.091,'light'),
                      (.519,.018,'light')], 8, pi/8)
    for i in range(8):
        a = i*tau/8
        f = Vector((cos(a), sin(a), 0))
        rib(g, [f*.089+UP*.305, f*.127+UP*.345, f*.113+UP*.387],
            (-sin(a),cos(a),0), .010, .013, 'gilt')


def bridge(g):
    rng = Random(645)
    def deck(y):
        return .111 + .227*(1-(y/.98)**2)

    for side in (-1, 1):
        y = side*.806
        # Stagger the joints so the capstones rest on two blocks below them.
        for row, widths in enumerate(((.37,.41,.37,.37), (.225,.36,.37,.36,.20))):
            x = -sum(widths)/2
            for width in widths:
                g.bevel_box(x+width/2, y, .073*row, width-.008, .31-.035*row, .077,
                            rng.choice(('ashlar','ashlar','weathered')), bevel=.017)
                x += width
        for x in (-.666,.666):
            g.bevel_box(x, y-side*.051, .143, .178, .307, .066, 'weathered', .014)
    for x in (-.55, 0, .55):
        rings = []
        for i in range(13):
            y = -.94 + 1.88*i/12
            rings.append([(x+.056*cos(a),y,deck(y)-.031+.085*sin(a))
                          for a in ((j+.5)*tau/8 for j in range(8))])
        g.rings(rings, ['cut'] + ['beam']*96 + ['cut'])
    for i in range(17):
        y = (i-8)*.112
        w = 1.33 + rng.uniform(-.019,.019)
        rings = []
        for dz, inset in ((.024,.003),(.066,0),(.073,.004)):
            outline = chamfer_path(0, y, w-2*inset, .108-2*inset, .011)
            rings.append([(x,yp,deck(yp)+dz) for x,yp in outline])
        g.rings(rings, ['beam'] + ['cut' if k in (2,6) else 'oak' for k in range(8)]
                + ['worn']*8 + [rng.choice(('plank','plank','oak','worn'))])
        for side in (-1,1):
            x = side*.524
            if i % 4 == 0:
                # Iron fishplates follow the deck slope and bind alternate plank ends.
                path = chamfer_path(x, y, .071, .103, .012)
                g.rings([[(px,py,deck(py)+dz) for px,py in path] for dz in (.073,.078)], 'strap')
            z = deck(y)+(.078 if i%4 == 0 else .073)
            turning(g, x,y, [(z-.001,.015,'strap'),(z+.006,.015,'nail'),(z+.010,.009,'nail')], 5)
    stations = (-.816, -.416, 0, .416, .816)
    for side in (-1, 1):
        x = side*.625
        for i, y in enumerate(stations):
            z = deck(y)
            turning(g, x,y, [(z-.071,.059,'beam'),(z+.086,.063,'beam'),(z+.106,.054,'strap'),
                             (z+.131,.042,'oak'),(z+.269,.037,'plank'),(z+.288,.054,'worn'),
                             (z+.315,.053,'oak'),(z+.339,.041,'cut'),(z+.365,.016,'worn')], 6)
            if i in (0,4):
                # Four enclosed ferry lights: patinated caps and fine iron corner bars.
                turning(g, x,y, [(z+.340,.034,'strap'),(z+.362,.056,'clasp'),(z+.374,.043,'strap'),
                                 (z+.446,.041,'light'),(z+.451,.060,'clasp'),(z+.485,.022,'strap'),
                                 (z+.502,.008,'clasp')], 4, pi/4)
                for dx in (-.029,.029):
                    for dy in (-.029,.029):
                        g.stick((x+dx,y+dy,z+.369),(x+dx,y+dy,z+.448),.009,'strap')
        for i, (a,b) in enumerate(zip(stations,stations[1:])):
            for height, width, dye in ((.296,.047,'worn'),(.127,.032,'oak')):
                g.stick((x,a,deck(a)+height), (x,b,deck(b)+height), width, dye)
            low, high = (a,b) if i%2 == 0 else (b,a)
            g.stick((x,low,deck(low)+.126),(x,high,deck(high)+.284),.030,'plank')
        for y in (-.697,.697):
            g.stick((x,y,.103),(x,y*.38,deck(y*.38)-.045),.076,'beam')
    for y in (-.697,.697):
        g.stick((-.625,y,.147),(.625,y,.147),.081,'oak')


def weathered_boulder(g, rng, x, y, rx, ry, h, n, mossy):
    phase = rng.random()*tau
    edge = []
    for i in range(n):
        a = phase + (i+rng.uniform(-.17,.17))*tau/n
        size = rng.uniform(.88,1.1)
        edge.append(Vector((rx*size*cos(a),ry*size*sin(a),0)))
    center = Vector((x,y,0))
    strata = [(0,.84,'cleft'),(.18,.99,'slate'),(.40,1,'bed'),(.445,.95,'mica'),
              (.49,.97,'slate'),(.74,.90,'bed'),(.84,.80,'sandstone'),(1,.60,'bed')]
    rings, dyes = [], ['cleft']
    for z, r, tint in strata:
        ring = []
        for j, p in enumerate(edge):
            # Dipping strata follow the same fracture across adjacent faces.
            crest = .24*p.x + .13*p.y + h*.055*sin(2*j+phase)
            ring.append(center + p*(r+.029*z*sin(j+phase)) +
                        Vector((rx*.12*z,-ry*.15*z,h*z+crest*min(1,3*z))))
            if rings:
                dyes.append(tint)
        rings.append(ring)
    g.rings(rings, dyes + ['bed'])
    if mossy:
        # Scalloped islands grow flush on the sheltered lip. Interpolate into the
        # top polygon's fan so the cover follows the actual tilted upper surface.
        cap = rings[-1]
        # Construct the exposed stone crown and moss on the same fan, avoiding a coplanar overlay.
        g.faces.pop()
        g.materials.pop()
        peak = sum(cap, Vector())/n + UP*(.085*h)
        for i, a in enumerate(cap):
            b = cap[(i+1)%n]
            fringe = []
            for k in range(4):
                t = k/4
                fraction = .52+.22*cos((i+t)*tau/n-phase)+.10*sin(3*i+2*k)
                fringe.append(peak.lerp(a.lerp(b,t),fraction))
            following = .52+.22*cos((i+1)*tau/n-phase)+.10*sin(3*((i+1)%n))
            fringe.append(peak.lerp(b,following))
            for k in range(4):
                outer = [a.lerp(b,k/4),a.lerp(b,(k+1)/4)]
                surface(g, [peak,fringe[k],fringe[k+1],*outer],
                        [(0,1,2),(1,3,4,2)], ['lichen' if (i+k)%7==0 else 'moss','bed'])


def outcrop(g):
    rng = Random(841)
    stones = [(-.13,.04,.345,.30,.43,9),(.21,.15,.272,.215,.32,8),
              (-.36,-.12,.189,.16,.198,7),(.15,-.24,.233,.151,.172,7),
              (-.33,.26,.152,.121,.167,7),(.37,-.074,.151,.117,.119,6)]
    for i, dims in enumerate(stones):
        weathered_boulder(g,rng,*dims,i in (0,1,3))
    # Scree fans below the exposed fault, with small chips clustered around three toes.
    for cx,cy,phase in ((-.37,-.24,1.97),(.31,-.22,.19),(.38,.19,-1.22)):
        for i in range(6):
            a = phase+i*2.40
            r = .03+.024*i
            x,y = cx+r*cos(a), cy+r*sin(a)
            w = rng.uniform(.021,.058)
            turning(g,x,y,[(0,w*.77,'cleft'),(.33*w,w,'talus'),(.69*w,.61*w,'sandstone')],5,a)


def foliage(g, root, angle, reach, height, width, dyes):
    f = Vector((cos(angle),sin(angle),0))
    side = UP.cross(f)
    points = [root]
    for t, breadth, bend in ((.31,.73,.58),(.67,1,.97)):
        mid = root+f*reach*t*t+UP*height*bend
        points.extend([mid-side*width*breadth,mid+UP*.37*width,mid+side*width*breadth])
    points.append(root+f*reach+UP*height*.79)
    surface(g, points, [(0,1,2),(0,2,3),(1,4,5,2),(2,5,6,3),(4,7,5),(5,7,6)],
            [dyes[0],dyes[1]]*3)


def flower(g, root, head, tint, tips, petals, radius, phase):
    mid = root.lerp(head,.56) + Vector((.011,-.014,.009))
    g.stick(root,mid,.012,'rush',.009,n=3)
    g.stick(mid,head,.009,'calyx',.006,n=3)
    foliage(g, mid,phase+.67,.064,.042,.012,('meadow','young'))
    # Tilt each corolla out of the grass. Folded, notched tips distinguish the
    # five broad blue flax petals from the narrower ivory daisy rays.
    normal = Vector((.40*cos(phase),.40*sin(phase),1)).normalized()
    axis = normal.cross(Vector((0,1,0))).normalized()
    up = normal.cross(axis)
    for i in range(petals):
        a = i*tau/petals+phase
        f, s = axis*cos(a)+up*sin(a), up*cos(a)-axis*sin(a)
        length = radius*(1+.06*sin(i*5+phase))
        w = length*(.38 if petals <= 5 else .23)
        p = head+f*length*.15
        end = p+f*length+normal*length*(.38 if tint=='honey' else .15)
        tip = end-f*length*.08
        points = [p, p+f*.58*length-s*w, p+f*.58*length+normal*w*.38,
                  p+f*.58*length+s*w, end-s*w*.49, tip, end+s*w*.49]
        surface(g,points,[(0,1,2),(0,2,3),(1,4,5,2),(2,5,6,3)], [tint,tint,tips,tips])
    turning(g,head.x,head.y,[(head.z-.008,.010,'calyx'),(head.z+.003,.014,'pollen'),
                             (head.z+.011,.009,'butter')],6,phase)


def verge(g):
    rng = Random(1021)
    # Outward-facing leaf fans leave windows of daylight between the three flower drifts.
    tufts = [(-.18,-.04),(-.04,.12),(.16,.03),(.07,-.15),(-.12,-.18),(.22,.16)]
    for cx,cy in tufts:
        for i in range(6):
            a = .3+i*tau/6+rng.uniform(-.35,.35)
            root = Vector((cx+.024*cos(a),cy+.024*sin(a),.0))
            foliage(g,root,a,rng.uniform(.081,.178),rng.uniform(.085,.197),
                    rng.uniform(.011,.022),rng.choice((('blade','rush'),('meadow','young'))))
    drifts = [(-.18,-.055,'cream','ivory',8,.041,.23,3),
              (.025,.108,'cornflower','sky',5,.056,.30,3),
              (.117,-.119,'honey','butter',5,.049,.19,4)]
    for cx,cy,tint,tips,petals,r,h,count in drifts:
        for i in range(count):
            a = 2.4*i+rng.uniform(-.3,.3)
            radius = .029 + i*.036
            root = Vector((cx+.20*radius*cos(a),cy+.20*radius*sin(a),0))
            head = Vector((cx+radius*cos(a),cy+radius*sin(a),h-i*.028+.014*sin(a)))
            flower(g,root,head,tint,tips,petals,r*(1-.079*i),a)


RECIPES = [('relic','nature',reliquary,.86), ('prop_bridge_wood','props',bridge,1.98),
           ('prop_rock_cluster','props',outcrop,1.32), ('prop_flowers_grass','props',verge,.80)]


if __name__ == '__main__':
    models, only = generator_args()
    for key, folder, sculpt, span in selected_assets(RECIPES, only):
        target = models / folder / (key + '.glb')
        if key == 'prop_bridge_wood':
            from gen_m9b_map_props import export_trestle_bridge
            export_trestle_bridge(target)
        else:
            build_ecology(target, key, sculpt, span, COLORS, PROFILES)
