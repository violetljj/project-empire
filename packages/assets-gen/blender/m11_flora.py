"""Two harvestable East Asian tree specimens, painted from the M11-W2 turnarounds."""
from math import atan2, cos, pi, sin, tau
from random import Random

import numpy as np
from mathutils import Vector

from building_craft import Joinery, palette
from common_utils import make_pbr_material
from gen_m9_map_nature import separate_layers
from gen_wave4_plants import sheet
from hero_ecology import limb
from m9_nature_helpers import oak_root
from pbr_craft import UV_NAME, finish_pbr
from wilds_paint import texture_image


UP = Vector((0, 0, 1))
PIGMENTS = {
    'earth': {'earth': '80644d', 'clay': 'a38460', 'moss': '83914b', 'lichen': 'a2ac64'},
    'granite': {'rock': '777775', 'weather': 'a6a491'},
    'bark': {'wood': '604941', 'ridge': '88705a', 'furrow': '453735', 'mosswood': '77774b'},
    'wood': {'cane': '80924d', 'amber': 'b5ac65', 'node': 'c2be72', 'young': 'a6b75b',
             'jade': '69936a', 'twig': '84734e', 'shoot': '8b7552'},
    'leaf': {'green': '4d886d', 'teal': '357f71', 'mint': '87a87a', 'blade': '628a4c',
             'coral': 'cc7781', 'rouge': 'b26676', 'blush': 'e99a9c', 'pale': 'f3cbba',
             'petal': 'ffdace', 'spray': 'ffffff'},
}
COLORS = {k: color for shades in PIGMENTS.values() for k, color in shades.items()}
PROFILE = {k: knd for knd, shades in PIGMENTS.items() for k in shades}


def bearing(a):
    return Vector((cos(a), sin(a), 0))


def branch(g, line, radii, sides, color):
    limb(g, [(*xyz, r) for xyz, r in zip(line, radii, strict=True)], sides, color)


def bank(g, rng, radius):
    """One shallow weathered hummock, a low rock outcrop and exposed roots."""
    outline = [(bearing(i*tau/12)*rng.uniform(.76, 1.03)*radius) for i in range(12)]
    rings = [[Vector((p.x*k, p.y*.9*k, z + bump*(.5+.5*sin(i*2.4))))
              for i, p in enumerate(outline)] for z, k, bump in ((0,.90,0),(.029,1,.013),(.073,.83,.036))]
    g.rings(rings, ['earth'] + ['earth','clay']*6 + ['moss','moss','clay','lichen']*3 + ['moss'])
    for j, (a, dist, rock) in enumerate(((.3,.48,.19),(1.1,.58,.12),(3.6,.62,.14))):
        c = bearing(a)*dist*radius
        edge = [bearing(t*tau/6 + j*.74)*rng.uniform(.8, 1.1) for t in range(6)]
        rows = [[c+Vector((p.x*rock*k,p.y*rock*k*.79,z)) for p in edge]
                for k,z in ((.74,.041),(1,.077),(.61,.077+rock*.79))]
        g.rings(rows, ['rock']+['rock','weather','rock']*2+['rock','lichen','weather']*2+['lichen'])


def folded_leaf(g, base, direction, breadth, length, fall, color):
    """A pointed lanceolate blade with an actual midrib fold and drooping tip."""
    side = Vector((-direction.y, direction.x, .18*direction.y)).normalized()
    mid = base + direction*length*.44 + UP*length*.10
    tip = base + direction*length - UP*fall
    sheet(g, [base, mid-side*breadth, mid+UP*breadth*.39, mid+side*breadth, tip],
          [(0,1,2),(0,2,3),(1,4,2),(2,4,3)], [color]*4)


def bamboo_parts():
    rng = Random(11241)
    ground = Joinery()
    bank(ground,rng,.52)
    parts = {'Trunk': ground}
    for i,(x,y,height,dx,dy,radius) in enumerate((
        (-.18,.02,2.84,-.25,.02,.041),(.01,.11,3.29,.30,.20,.054),(.12,-.05,2.77,.44,-.04,.048),
        (-.15,-.08,2.28,-.39,-.13,.035),(-.02,-.19,2.06,.12,-.39,.029),(.22,.07,2.31,.35,.27,.036),
        (-.09,.20,2.52,-.21,.35,.036),(-.02,-.01,3.16,.06,-.11,.043))):
        stalk = parts.setdefault('Canopy_'+str(1+i%4), Joinery())
        def axis(t):
            outward = .30*t + .70*t*t
            return Vector((x+dx*outward+.020*sin(pi*t+i)*t,
                           y+dy*outward+.018*sin(pi*t+.7*i)*t, .04+height*t))
        def girth(t):
            return radius*(1-.71*t)
        joints = 6 if i in (1,2,7) else 5
        levels = [(0,girth(0),'amber')]
        for j in range(1,joints+1):
            t = (j-.24)/(joints+.56)
            tone = 'cane' if t<.57 else 'jade'
            levels.extend(((t-.010,girth(t),tone), (t,girth(t)*1.35,'node'),
                           (t+.009,girth(t)*.99,'young')))
        levels.append((1,.006,'jade'))
        sides = 6 if i in (1,2,7) else 4 if i in (3,4,6) else 5
        loops, shades = [], ['cane']
        for j,(t,r,tag) in enumerate(levels):
            loops.append([axis(t)+bearing(tau*k/sides+i*.36)*r for k in range(sides)])
            if j:
                shades.extend('amber' if k==1 and tag=='cane' else tag for k in range(sides))
        stalk.rings(loops, shades+['jade'])
        outward = atan2(dy,dx)
        for j in range(3):
            t = (.48,.70,.88)[j] + rng.uniform(-.035,.035)
            a = outward + (-1 if (i+j)%2 else 1)*rng.uniform(.18,1.52)
            heading, across = bearing(a), bearing(a+pi/2)
            length = (.24,.32,.28)[j]*rng.uniform(.86,1.16)
            root = axis(t)
            knuckle = root + heading*length*.46 + UP*(length*.50)
            tip = root + heading*length + UP*length*.46 + across*rng.uniform(-.04,.04)
            branch(stalk,[root,knuckle,tip],[.012,.009,.0025],3,'cane')
            for k in range(3):
                u = (k+1)/4
                attach = knuckle.lerp(tip, u)
                ang = a + (-1)**k*rng.uniform(.32,1.35)
                leafdir = bearing(ang) + UP*rng.uniform(-.15,.25)
                tone = ('green','teal','mint','blade')[(i+j+k)%4]
                folded_leaf(stalk,attach,leafdir,rng.uniform(.022,.034),rng.uniform(.17,.27),
                            rng.uniform(.042,.098),tone)
            # Fine, alternating leaflets break the space between the larger bent blades.
            spray(stalk, knuckle, heading + UP*.24, across + UP*rng.uniform(-.6,.6),
                  .37+rng.random()*.14, .24+rng.random()*.10, -.095)
        # The terminal bud unfurls into a bowed fan. The last internode disappears
        # between a windward spray and a pendent one instead of ending in a bare pole.
        for side in (-1,1):
            tip_angle = outward + side*.90
            spray(stalk,axis(.977),bearing(tip_angle)+UP*.15,
                  bearing(tip_angle+pi/2)+UP*side*.42,
                  .40+.045*(i%3),.28+.025*(i%2),-.14)
    return parts


def spray(g, root, along, across, length, width, droop):
    # Two joined panels bend away from their centre vein. The four UV corners of
    # each panel are assigned after PBR baking so the atlas stays intact.
    pts = []
    for t in (0,.52,1):
        mid = root+along*length*t+UP*(.065*sin(pi*t)+droop*t*t)
        pts.extend((mid-across*width*.5,mid+across*width*.5))
    sheet(g,pts,[(0,2,3,1),(2,4,5,3)],['spray','spray'])


def blossom_cloud(g, center, r, h, angle, pale):
    """A flattened, asymmetric inner flower mass with shaded, scalloped skirts."""
    n = 6
    loops = []
    for row,(w,z) in enumerate(((.64,-.60),(1,-.02),(.84,.66),(.43,.96))):
        loop = []
        for j in range(n):
            a = angle+j*tau/n+.12*row
            wobble = .91+.12*sin(j*2.79+angle)
            loop.append(center+Vector((r*w*wobble*cos(a),r*w*wobble*.86*sin(a),
                                       h*(z+.15*sin(3*a+row)))))
        loops.append(loop)
    g.rings(loops,['rouge']+['rouge','coral','rouge','coral','rouge','blush']+
            ['coral','blush','blush','coral','blush','coral']+
            [pale,'blush',pale,'blush',pale,'blush']+[pale])


def cherry_parts():
    rng = Random(11242)
    trunk = Joinery()
    bank(trunk,rng,.57)
    for k in range(7):
        a = k*tau/7+rng.uniform(-.22,.22)
        d, s = bearing(a), bearing(a+pi/2)
        route = [d*.050+UP*.15, d*.16+s*.02+UP*.091, d*.30+s*.042+UP*.064,
                 d*rng.uniform(.36,.49)+s*.032+UP*.044]
        oak_root(trunk,route,[.072,.071,.041,.009],[.19,.080,.032,.006])
    course = [(0,0,.064,.20),(-.10,-.015,.30,.183),(-.043,.02,.58,.157),
              (.14,.035,.87,.142),(.21,.012,1.11,.12),(.135,.005,1.31,.102),
              (-.085,.025,1.50,.092),(-.17,.062,1.70,.074),(-.15,.071,1.92,.044)]
    loops=[]
    for i,(x,y,z,r) in enumerate(course):
        loop=[]
        for j in range(11):
            a = tau*j/11 + .48*z
            w = r*(1+.18*cos(5*a-.77*z)+.065*sin(3*a+z))
            loop.append((x+w*cos(a),y+w*sin(a),z))
        loops.append(loop)
    stripe = ['wood','ridge','wood','furrow','wood','mosswood','wood','furrow','ridge','wood','wood']
    trunk.rings(loops,['wood']+stripe*(len(loops)-1)+['wood'])
    parts = {'Trunk':trunk}
    # Each lateral spray is attached to a bifurcation. The stepped reaches leave
    # windows through the crown and retain the characteristic old tree's S-curve.
    scaffolds = [
        ((.18,.015,1.04), .18,.80,1.57), ((.15,.018,1.18), 3.73,.81,1.77),
        ((-.12,.05,1.56), 2.63,.90,2.17), ((-.15,.06,1.64), -.64,.78,2.31),
        ((-.15,.06,1.75), 1.21,.65,2.55), ((-.16,.07,1.81), 3.35,.57,2.68),
        ((-.16,.07,1.87), .18,.38,2.96)]
    for i,(root,a,reach,height) in enumerate(scaffolds):
        bloom = parts.setdefault('Canopy_'+str(1+i//2), Joinery())
        p = Vector(root)
        f,s = bearing(a),bearing(a+pi/2)
        rise = height-p.z
        bend = p+f*reach*.28-s*.065+UP*rise*.47
        fork = p+f*reach*.65+s*.025+UP*rise*.59
        crown = p+f*reach+UP*rise
        branch(bloom,[p,bend,fork,crown],[.082-.002*i,.060,.032,.007],7,'wood')
        other = fork+s*(.19 if i%2 else -.24)+f*.082+UP*rise*.39
        leader = (bend+fork)*.5-s*(.22 if i%2 else -.21)+UP*rise*.60
        branch(bloom,[bend,fork-s*.025,other],[.045,.033,.010],5,'wood')
        branch(bloom,[bend,(bend+leader)*.5-f*.052,leader],[.044,.029,.009],5,'ridge')
        for j, tip in enumerate((crown,other,leader)):
            r = (.31,.275,.275)[j]*(.96 if i==6 else 1)
            h = r*(.54+.10*rng.random())
            shade = 'pale' if (i+j)%3 or i==6 else 'blush'
            # Develop blossom spurs around the fork rather than only above
            # the bare tip. The highest fork carries an overlapping, lower skirt.
            spur = tip-f*(.075 if i>=4 else .040)-UP*h*(.47 if i>=4 else .17)
            if j != 1:
                blossom_cloud(bloom,spur,r*1.02,h*1.10,a+j*2.1,shade)
            for k in range(5):
                ang=k*2.39996+j*1.67+a
                radial = bearing(ang)
                cross = bearing(ang+pi/2)+UP*rng.uniform(-.58,.64)
                root = spur+radial*r*(.10 if k>2 else .32)+UP*h*(-.22 if k<3 else .82)
                spray(bloom,root,radial+UP*rng.uniform(-.21,.30),cross,
                      r*(1.18+.26*rng.random()), r*(1.08+.28*rng.random()), -h*.58)
    for k in range(10):
        a = rng.random()*tau
        p = bearing(a)*rng.uniform(.21,.46)+UP*.099
        folded_leaf(trunk,p,bearing(a+1.8),.014,.041,.006,'pale' if k%3 else 'blush')
    return parts


def botanical_brush(cherry):
    """Four painted cutout sprays. The opaque branches and canopy carry the PBR
    relief; these outlined leaflets and five-cleft flowers resolve the fringe."""
    size = 160
    y,x = (np.indices((size,size))+.5)/size
    atlas = np.empty((size*2,size*2,4),dtype=np.uint8)
    for variant in range(4):
        rng = Random((1141 if cherry else 1121)+variant)
        rgba = np.zeros((size,size,4),dtype=np.float32)
        rgba[:,:,:3] = (218,142,144) if cherry else (98,140,98)
        def paint(mask, color, light=1):
            value = np.asarray(color)*np.broadcast_to(light,x.shape)[...,None]
            rgba[mask,:3] = value[mask]
            rgba[mask,3] = 255
        spine = .51+.09*np.sin(pi*x)-.05*x
        if cherry:
            paint((abs(y-spine)<(.011-.006*x))&(x<.89),(104,71,63))
            for k in range(16):
                t = .13+.70*k/15
                side = 1 if k%2 else -1
                extent = (.15+.23*sin(pi*t))*rng.uniform(.44,1)
                cx = t+rng.uniform(.006,.10)
                cy = .51+.09*sin(pi*t)-.05*t+side*extent
                frac = (y-(.51+.09*sin(pi*t)-.05*t))/(side*extent)
                paint((frac>=0)&(frac<=1)&(abs(x-(t+(cx-t)*frac))<.006*(1-.48*frac)),(124,80,71))
                radius = rng.uniform(.082,.139)
                angle = np.arctan2(y-cy,x-cx)+rng.random()*tau
                dist = np.hypot(x-cx,y-cy)/radius
                lobes = (.88+.18*np.cos(5*angle))*(1-.10*np.exp(-(np.sin(2.5*angle)/.17)**2))
                tint = [(238,168,170),(249,201,188),(255,220,203),(221,139,154)][(k+variant)%4]
                light = .92+.11*np.clip(dist,0,1)-.10*np.exp(-((dist-.16)/.14)**2)
                paint(dist<lobes,tint,light)
                paint((dist<.17)&(dist>.065),(246,192,100))
                paint(dist<=.065,(173,95,85))
        else:
            paint((abs(y-spine)<(.010-.006*x))&(x<.91),(147,152,96))
            for k in range(11):
                base = .07+.062*k
                root = .51+.09*sin(pi*base)-.05*base
                sign = 1 if k%2 else -1
                dx = min(1-base-.01,rng.uniform(.16,.34))
                dy = rng.uniform(.21,.44)*sign*(1-.43*base)
                # Taper and arch displace the painted midrib along its local normal.
                length = (dx*dx+dy*dy)**.5
                t = ((x-base)*dx+(y-root)*dy)/(length*length)
                off = ((y-root)*dx-(x-base)*dy)/length
                u = np.clip(t,0,1)
                off -= .033*np.sin(pi*u)*sign
                half = rng.uniform(.035,.052)*np.sin(pi*u)**.83
                inside = (t>0)&(t<1)&(abs(off)<half)
                tint = ((96,155,123),(102,151,101),(83,135,113),(128,166,120))[(variant+k)%4]
                paint(inside,tint,.85+.17*(off>0)+.12*u+.13*np.exp(-(off/.003)**2))
        dx = variant%2*size
        dy = variant//2*size
        atlas[dy:dy+size,dx:dx+size] = np.clip(rgba,0,255).astype(np.uint8)
    return texture_image('Cherry blossom brush' if cherry else 'Jade bamboo brush',atlas)


def apply_sprays(obj, cherry):
    mesh = obj.data
    mat = make_pbr_material('Cherry blossom edges' if cherry else 'Bamboo leaflets',
                            (1,1,1,1),roughness=.84)
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    shader = nodes['Principled BSDF']
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = UV_NAME
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = botanical_brush(cherry)
    link(uv.outputs['UV'],tex.inputs['Vector'])
    link(tex.outputs['Color'],shader.inputs['Base Color'])
    cut = nodes.new('ShaderNodeMath')
    cut.operation = 'GREATER_THAN'
    cut.inputs[1].default_value = .48
    link(tex.outputs['Alpha'],cut.inputs[0])
    link(cut.outputs[0],shader.inputs['Alpha'])
    mesh.materials.append(mat)
    coords = mesh.uv_layers[UV_NAME].data
    for face, mark in zip(mesh.polygons,mesh.attributes['spray_panel'].data,strict=True):
        if not mark.value:
            continue
        face.material_index = len(mesh.materials)-1
        spray_id, half = divmod(mark.value-1,2)
        tx,ty = spray_id%2,spray_id//2%2
        for corner,(u,v) in zip(face.loop_indices,((0,0),(1,0),(1,1),(0,1)),strict=True):
            coords[corner].uv = ((tx+.008+.984*(half+u)*.5)*.5,(ty+.008+.984*v)*.5)
    mesh.attributes.remove(mesh.attributes['spray_panel'])


def tree(asset_id):
    cherry = asset_id=='sakura_tree'
    parts = cherry_parts() if cherry else bamboo_parts()
    whole, labels = Joinery(), []
    for layer, batch in enumerate(parts.values()):
        first = len(whole.verts)
        whole.verts.extend(map(Vector,batch.verts))
        whole.faces.extend(tuple(first+i for i in face) for face in batch.faces)
        whole.materials.extend(batch.materials)
        labels.extend([layer]*len(batch.faces))
    obj = whole.object(asset_id,palette(COLORS),ao=True)
    panels = []
    number = 0
    for tag in whole.materials:
        if tag=='spray':
            number += 1
            panels.append(number)
        else:
            panels.append(0)
    for key, values in (('harvest_layer',labels),('spray_panel',panels)):
        attr = obj.data.attributes.new(key,'INT','FACE')
        attr.data.foreach_set('value',values)
    finish_pbr(obj,[PROFILE[tag] for tag in whole.materials])
    apply_sprays(obj,cherry)
    separate_layers(obj,list(parts))


BUILDERS = {key: lambda key=key: tree(key) for key in ('bamboo_grove','sakura_tree')}
