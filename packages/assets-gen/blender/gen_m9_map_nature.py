"""Concept-led M9 map resources. Run in Blender with -- <nature-dir> [--only id,id]."""

from math import ceil, cos, pi, sin, sqrt, tau
from pathlib import Path
from random import Random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bmesh
import bpy
import imbuf
import numpy as np
from mathutils import Vector

from building_craft import Joinery, palette
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from gen_sacred_site import SWATCHES, paving
from hero_ecology import crystal
from marble_quarry import ledge
from pbr_craft import GUTTER, finish_pbr


SPANS = {'oak_tree': 1.4, 'pine_tree': 1.4, 'palm_tree': 1.4, 'berry_bush': 1.16,
         'gold_mine': 1.16, 'stone_mine': 1.16, 'sacred_site': 1.6, 'relic': .9}
CONCEPTS = Path(__file__).resolve().parents[1] / 'concepts'


def mineral_shelf(g, rng, center, size, turn, rich):
    """Closed bench. A raking vein turns the corner with the fractured faces."""
    x, y, z = center
    w, d, h = size
    outline = [(-.50,-.33),(-.32,-.50),(.05,-.50),(.36,-.48),(.51,-.29),
               (.48,.18),(.30,.49),(-.12,.51),(-.44,.32),(-.52,.02)]
    plan = [(a*w*rng.uniform(.94,1.05), b*d*rng.uniform(.94,1.05)) for a,b in outline]
    rings = [[] for _ in range(7)]
    for i, (a,b) in enumerate(plan):
        seam = .46 + .26*sin(tau*i/len(plan)*2+.43) + rng.uniform(-.05,.05)
        width = rng.uniform(.018,.09) if rich else rng.uniform(.01,.032)
        crown = rng.uniform(.90,1.07) if rich else rng.uniform(.975,1.015)
        levels = ((0,.89),(.11,1),(seam-width,1),(seam+width,1),
                  (.81,.97),(crown-.06,.93),(crown,.84))
        for ring, (t,scale) in zip(rings,levels):
            shear = .07*w*t + .027*w*sin(i*2.1+t*4)*t
            u,v = a*scale+shear,b*scale
            ring.append((x+u*cos(turn)-v*sin(turn), y+u*sin(turn)+v*cos(turn), z+h*t))
    side = ('slate','face','umber_stone','quartz') if rich else ('slate','face','silver','face')
    tags = ['slate']
    for band in range(6):
        for i in range(len(plan)):
            tag = side[(i*3+(band==0))%4]
            if band==2 and (not rich or i%6!=4):
                tag = ('bullion' if i%4 else 'electrum') if rich else 'calcite'
            if band==5:
                tag = 'quartz' if rich else 'silver'
            tags.append(tag)
    g.rings(rings,tags+['quartz' if rich else 'silver'])


def adit(g):
    g.box(0,-.13,.006,.233,.033,.209,'void')
    for k in (-1,1):
        x = k*.122
        g.box(x,-.228,.004,.019,.210,.204,'oldwood')
        for y in (-.348,-.201):
            g.stick((x,y,.005),(x*.91,y,.230),.039,'heartwood')
        g.stick((x,-.349,.153),(x*.55,-.349,.222),.018,'cut')
    g.stick((-.161,-.349,.227),(.161,-.349,.227),.048,'heartwood')
    for n in range(7):
        x=(n-3)*.047
        g.stick((x,-.375,.249),(x,-.171,.281),.045,'plank' if n%3 else 'cut',squash=.41)
    for j in range(7):
        g.box(0,-.15-.067*j,.002,.171,.027,.017,'oldwood' if j%2 else 'heartwood')
    for x in (-.056,.056):
        g.box(x,-.354,.020,.012,.487,.014,'iron')


def broken_faces(parts, rng, gold):
    """Detached spurs and split shoulders interrupt each bench's continuous lip."""
    cap,shelf,base=parts.values()
    if gold:
        stones=[(base,-.26,-.28,.01,.26,.22,.30),(base,.34,-.25,0,.20,.26,.27),
                (base,-.41,-.04,0,.24,.27,.29),(base,.39,.17,0,.21,.32,.27),
                (shelf,-.26,-.074,.21,.27,.27,.28),(shelf,.05,-.14,.23,.26,.20,.22),
                (shelf,.295,-.022,.25,.16,.27,.23),(shelf,-.28,.18,.24,.23,.22,.22),
                (cap,-.24,.074,.448,.22,.21,.21),(cap,.018,.162,.457,.18,.22,.18)]
    else:
        stones=[(base,-.40,-.22,0,.19,.25,.31),(base,.410,.14,0,.23,.23,.29),
                (shelf,-.337,.041,.18,.19,.22,.31),(shelf,.352,.172,.18,.22,.17,.28),
                (cap,-.22,.209,.413,.16,.20,.275),(cap,.287,.15,.40,.17,.19,.26)]
    for j,(g,x,y,z,w,d,h) in enumerate(stones):
        a=rng.uniform(-.45,.48)
        poly=[(-.52,-.18),(-.22,-.52),(.31,-.47),(.54,.03),(.17,.56),(-.37,.39)]
        loops=[]
        tilt_x,tilt_y=rng.uniform(-.19,.14),rng.uniform(-.17,.15)
        for t,factor in ((0,.73),(.35,1),(.79,.94),(1,.59)):
            loop=[]
            for k,(u,v) in enumerate(poly):
                uu=w*(u*factor+.15*t)
                vv=d*(v*factor+.05*t)
                level=z+h*(t+min(1,t*2)*(u*tilt_x+v*tilt_y+.075*sin(k*2+j)))
                loop.append((x+uu*cos(a)-vv*sin(a),y+uu*sin(a)+vv*cos(a),level))
            loops.append(loop)
        stone=('face','quartz','umber_stone','face','slate','quartz') if gold else (
            'slate','ash','silver','face','slate','face')
        g.rings(loops,['slate']+['slate']*6+list(stone)+list(stone[2:]+stone[:2])+[stone[1]])


def quarry_winch(g):
    """Twin cheeks carry the drum. Its rope leads over the jib to the hook."""
    x,y,z=.155,.154,.662
    def point(a,b,c): return (x+a,y+b,z+c)
    def beam(a,b,w,tag,n=4): g.stick(point(*a),point(*b),w,tag,n=n)
    g.box(x,y,z-.012,.216,.168,.036,'heartwood')
    beam((0,0,0),(0,0,.316),.049,'heartwood')
    beam((.028,0,.295),(-.261,0,.335),.048,'cut')
    beam((0,0,.084),(-.166,0,.316),.027,'heartwood')
    for a in (.030,.130):
        beam((a,-.058,.014),(a,-.058,.092),.023,'heartwood')
    beam((.018,-.058,.082),(.147,-.058,.082),.070,'iron',10)
    for j in range(6):
        a=.044+.014*j
        beam((a,-.058,.082),(a+.010,-.058,.082),.076,'hemp',8)
    beam((.145,-.058,.082),(.158,-.058,.112),.012,'iron')
    beam((.155,-.058,.112),(.185,-.058,.112),.012,'cut')
    beam((.091,-.057,.109),(.012,0,.306),.010,'hemp')
    beam((-.248,0,.337),(-.248,0,.171),.009,'hemp')
    hook=[(-.248,0,.177),(-.248,0,.153),(-.232,0,.144),(-.216,0,.152),(-.214,0,.165)]
    for a,b in zip(hook,hook[1:]):
        beam(a,b,.010,'iron',5)


def quarry(asset_id):
    gold = asset_id == 'gold_mine'
    rng = Random(5901 if gold else 5902)
    prefix = 'Ore' if gold else 'Rock'
    parts = {f'{prefix}_Tier_{n}': Joinery() for n in (1,2,3)}
    cap,shelf,base = parts.values()
    paints = {
        'slate':('706765' if gold else '747782','granite'),
        'face':('a49582' if gold else 'a0a4ab','granite'), 'umber_stone':('84786b','granite'),
        'silver':('bec1bd','stone'), 'quartz':('e0cca8','marble'), 'calcite':('e0d9c3','marble'),
        'shale':('696772','granite'), 'ash':('b1b1ac','stone'),
        'heartwood':('815634','wood'), 'plank':('a77b51','wood'), 'oldwood':('68472e','wood'),
        'cut':('b88d59','endgrain'), 'iron':('4b4c50','armour'), 'hemp':('ceaa73','rope'),
        'void':('29232a','stone'), 'honeygold':('de9e35','gold'),
        'bullion':('f5bb48','gold'), 'electrum':('ffe594','gold'),
    }
    if gold:
        # The front shoulders leave a void under the overhanging second bench.
        benches = [(base,(0,.110,0),(.92,.58,.278),-.11),
                   (base,(-.281,-.154,0),(.315,.417,.279),.15),
                   (base,(.281,-.120,0),(.315,.416,.251),-.23),
                   (shelf,(-.022,.073,.237),(.770,.490,.242),-.08),
                   (shelf,(.209,-.114,.209),(.299,.222,.181),-.37),
                   (cap,(-.101,.133,.459),(.505,.346,.201),.11)]
    else:
        benches = [(base,(-.013,-.013,0),(.906,.727,.236),-.035),
                   (shelf,(.002,.085,.213),(.781,.508,.250),-.05),
                   (cap,(.033,.159,.432),(.600,.330,.236),-.02)]
    for g,p,sz,yaw in benches:
        mineral_shelf(g,rng,p,sz,yaw,gold)
    broken_faces(parts,rng,gold)
    if gold:
        for g,x,y,z,h in ((cap,-.110,.125,.649,.238),(shelf,.226,-.093,.452,.157)):
            for j in range(6):
                angle = j*2.400+.28
                offset = .026+.008*j if j else 0
                foot = Vector((x+offset*cos(angle),y+offset*sin(angle),z-.021))
                crystal(g,foot,h*(1-.104*j),h*(.177 if j==0 else .145),.21+.13*j,angle,5)
        adit(base)
    else:
        quarry_winch(cap)
        for j in range(3):
            x,y=.044+j*.066,-.251+j*.007
            base.stick((x,y,.224),(x+.004,y,.297),.012,'iron',end_width=.023)
            base.stick((x-.010,y,.293),(x+.011,y,.293),.014,'iron')
        for i in range(5):
            x=.254+(i%3)*.087 if i<3 else .302+(i-3)*.087
            base.bevel_box(x,-.377+i%2*.008,.004+.068*(i>=3),.085,.098,.068,'silver',.009)
    for j in range(8 if gold else 12):
        a=j*2.399+.4
        x,y=.431*cos(a),.308*sin(a)
        if abs(x)<.153 and y<0:
            continue
        w=rng.uniform(.105,.185)
        ledge(base,rng,x,y,0,w,w*rng.uniform(.68,.94),w*rng.uniform(.53,.94),a,
              rng.choice(('face','quartz' if gold else 'silver','umber_stone' if gold else 'ash')),chip=True)
    return parts,paints


def relief_face(g, points, pixels, surface):
    """Lay a small painted relief into the solid, retaining its four-view master UVs."""
    start = len(g.verts)
    g.verts.extend(map(Vector, points))
    g.faces.append(tuple(range(start,start+len(points))))
    g.materials.append(surface)
    g.art_uv.update((start+i,point) for i,point in enumerate(pixels))


def octagon(w, d, clip):
    return [(-w+clip,-d),(w-clip,-d),(w,-d+clip),(w,d-clip),
            (w-clip,d),(-w+clip,d),(-w,d-clip),(-w,-d+clip)]


def molding(g, levels, hues):
    rings=[[(x,y,z) for x,y in octagon(w,d,cut)] for z,w,d,cut in levels]
    g.rings(rings,[hues[0]]+[tag for tag in hues for _ in range(8)]+[hues[-1]])


def rune_stroke(g, project, path, width, tag):
    """Miter the small gilt inlays where the strokes of a rune meet."""
    xy=list(map(Vector,path))
    verts=[]
    for i,p in enumerate(xy):
        incoming=(p-xy[i-1]).normalized() if i else (xy[1]-p).normalized()
        outgoing=(xy[i+1]-p).normalized() if i+1<len(xy) else incoming
        tangent=(incoming+outgoing).normalized()
        side=Vector((-tangent.y,tangent.x))*width/(2*max(.4,tangent.dot(incoming)))
        verts.extend((project(*(p+side)),project(*(p-side))))
    start=len(g.verts)
    g.verts.extend(verts)
    for j in range(0,len(verts)-2,2):
        g.faces.append((start+j,start+j+1,start+j+3,start+j+2))
        g.materials.append(tag)


def menhir(g, index, angle, height):
    """Eight fractured, lichen-covered stones with leaning shafts and split crowns."""
    rng=Random(67+index)
    x,y=.61*cos(angle),.61*sin(angle)
    outline=octagon(.075+rng.uniform(-.014,.015),.075,rng.uniform(.019,.038))
    tilt=rng.uniform(-.058,.058)
    offsets=[rng.uniform(-.055,.045) for _ in outline]
    rings=[]
    for z,scale in ((0,1.08),(.13,1.02),(.80,.94),(1,.76)):
        ring=[]
        for k,(u,v) in enumerate(outline):
            a=u*scale+tilt*z
            b=v*scale+.022*sin(z*pi/2+index)*z
            ring.append((x+a*cos(angle)-b*sin(angle),y+a*sin(angle)+b*cos(angle),
                         .076+z*height+offsets[k]*max(0,(z-.7)/.3)))
        rings.append(ring)
    g.solid(rings[0],[tuple(reversed(range(8)))],'lichen')
    crown=tuple(sum(p[i] for p in rings[-1])/8 for i in range(3))
    g.solid(rings[-1]+[(crown[0],crown[1],crown[2]+.035)],
            [(j,(j+1)%8,8) for j in range(8)],['chalk','lichen','grey','sunward']*2)
    # Each side receives a different piece of the lichen from the painted menhir.
    for j in range(8):
        u=101+(index+j)%5
        v=499+(index*3+j)%9
        for k,(low,high) in enumerate(zip(rings,rings[1:])):
            uv_low,uv_high=((92,80),(80,19),(19,1))[k]
            face=[low[j],low[(j+1)%8],high[(j+1)%8],high[j]]
            relief_face(g,face,
                        [(u,v+uv_low),(u+25,v+uv_low),(u+25,v+uv_high),(u,v+uv_high)],'standing_stone')


def sanctuary():
    g=Joinery()
    g.art_uv={}
    paving(g)
    for index,height in enumerate((.70,.52,.77,.64,.47,.62,.58,.68)):
        menhir(g,index,pi/8+index*tau/8,height)
    molding(g,[(.181,.199,.199,.019),(.222,.199,.199,.019),(.250,.172,.172,.016),
               (.295,.165,.165,.010)],['basalt','sunward','grey'])
    molding(g,[(.293,.168,.168,.012),(.312,.175,.175,.013),(.327,.161,.161,.011),
               (.371,.157,.157,.011),(.385,.153,.153,.010)],['bronze','gilt','basalt','gilt'])
    bottom,top=.379,1.412
    def half(z): return .149+(.099-.149)*(z-bottom)/(top-bottom)
    molding(g,[(bottom,half(bottom),half(bottom),.012),(top,half(top),half(top),.009)],['basalt'])
    for face in range(4):
        theta=face*pi/2-pi/2
        radial=Vector((cos(theta),sin(theta),0))
        tangent=Vector((-radial.y,radial.x,0))
        def panel(u,z):
            return radial*(half(z)+.0018)+tangent*u+Vector((0,0,z))
        # Pale inlaid framing visually separates the gold inscriptions from the dark slate.
        for sign in (-1,1):
            rune_stroke(g,panel,[(sign*(half(bottom)-.019),bottom+.023),
                                 (sign*(half(top)-.021),top-.025)],.008,'chalk')
        for z in (bottom+.025,top-.027):
            rune_stroke(g,panel,[(-half(z)+.022,z),(half(z)-.022,z)],.007,'bronze')
        if face%2==0:
            ring=[(.027*cos(j*tau/12),1.191+.029*sin(j*tau/12)) for j in range(13)]
            rune_stroke(g,panel,ring,.008,'rune')
            for j in range(8):
                a=j*tau/8
                rune_stroke(g,panel,[(.044*cos(a),1.191+.046*sin(a)),
                                     (.068*cos(a),1.191+.087*sin(a))],.006,'rune')
            strokes=[[(-.034,.84),(-.034,1.014),(.037,.943),(-.034,.872)],
                     [(.033,.836),(-.017,.898)],[(0,.483),(0,.668),(-.046,.729),(0,.787),
                      (.046,.729),(0,.668)], [(-.044,.571),(0,.629),(.044,.571)]]
        else:
            strokes=[[(.037,1.316),(-.040,1.195),(.039,1.104),(-.046,1.00)],
                     [(0,.839),(0,.996),(.039,.94),(0,.894),(-.034,.941)],
                     [(0,.485),(0,.746),(-.045,.802)],[(0,.682),(.051,.752)]]
        for path in strokes:
            rune_stroke(g,panel,path,.011,'rune')
    molding(g,[(1.410,.101,.101,.007),(1.425,.111,.111,.008),(1.441,.112,.112,.008),
               (1.469,.109,.109,.008),(1.479,.114,.114,.008),(1.496,.112,.112,.008)],
            ['gilt','bronze','basalt','gilt','bronze'])
    g.pillar(0,0,1.494,.158,.002,.210,'sun_cap',4,pi/4)
    return {'Solar sanctuary':g}, SWATCHES | {'rune':('fff2ca','rune'),
                                               'sun_cap':('fff5d4','sun_cap'),
                                               'standing_stone':('ffffff','standing_stone')}


def reliquary():
    g=Joinery()
    g.art_uv={}
    paints={'stone':('ae9f8f','stone'),'stone_lip':('d5c2a4','marble'),
            'stone_shadow':('786b62','stone'),'brass':('b98139','bronze'),
            'gilt':('efb752','gold'),'high_gold':('ffe3a4','glint'),
            'wine':('682637','leather'),'ruby':('ffe1dc','ruby'),
            'enamel':('ffffff','enamel'),'carved':('ffffff','carved')}
    molding(g,[(0,.448,.387,.114),(.036,.448,.387,.114),(.056,.430,.367,.111),
               (.068,.409,.352,.105),(.186,.402,.345,.103),(.209,.428,.365,.115),
               (.236,.423,.362,.113),(.248,.393,.338,.102)],
            ['stone_shadow','stone_lip','stone_shadow','stone','stone_shadow','stone_lip','stone'])
    # Individually carved quatrefoils turn the corners on the octagonal plinth.
    base=octagon(.413,.354,.105)
    for j,(a,b) in enumerate(zip(base,base[1:]+base[:1])):
        a,b=Vector(a),Vector(b)
        bays=max(1,round((b-a).length/.127))
        for k in range(bays):
            l,r=a.lerp(b,(k+.035)/bays),a.lerp(b,(k+.965)/bays)
            relief_face(g,[(*l,.071),(*r,.071),(*r,.184),(*l,.184)],
                        [(184,677),(246,677),(246,622),(184,622)],'carved')
    molding(g,[(.246,.312,.238,.018),(.261,.319,.242,.018),(.276,.299,.223,.014),
               (.365,.296,.22,.013),(.378,.312,.23,.015)],['brass','gilt','wine','gilt'])
    g.box(0,0,.372,.565,.417,.281,'wine')
    g.front([(-.30,.643),(.30,.643),(0,.906)],-.221,.442,'wine')
    for sign in (-1,1):
        y=sign*.225
        x0,x1,xc=(130,367,248) if sign<0 else (954,1194,1074)
        # Set the repousse enamel in the actual gable, behind the 3D gemstone and finials.
        relief_face(g,[(-.284,y,.275),(.284,y,.275),(.284,y,.646),(0,y,.896),(-.284,y,.646)],
                    [(x0,581),(x1,581),(x1,385),(xc,285),(x0,385)],'enamel')
        for s in (-1,1):
            g.stick((s*.291,y,.644),(0,y,.903),.019,'gilt',n=5)
        x=sign*.285
        relief_face(g,[(x,-.215,.275),(x,.215,.275),(x,.215,.650),(x,-.215,.650)],
                    [(582,581),(656,581),(656,379),(582,379)],'enamel')
        # Unproject the four corners of the painted isometric roof onto the real incline.
        relief_face(g,[(sign*.294,-.215,.656),(sign*.294,.215,.656),
                       (sign*.008,.215,.906),(sign*.008,-.215,.906)],
                    [(1475,419),(1576,350),(1518,265),(1407,332)],'enamel')
        g.stick((sign*.295,-.224,.651),(sign*.295,.224,.651),.017,'gilt',n=6)
        for yy in (-.22,.22):
            xx=sign*.292
            g.pillar(xx,yy,.251,.035,.027,.393,'brass',8)
            for level in (.266,.368,.536,.638):
                g.pillar(xx,yy,level,.038,.033,.018,'gilt',8)
            g.pillar(xx,yy,.654,.035,.016,.096,'gilt',6)
            g.pillar(xx,yy,.746,.017,.021,.025,'high_gold',6)
            g.pillar(xx,yy,.771,.020,.001,.052,'gilt',6)
    # A domed cabochon sits in a raised bezel on each of the three enamel faces.
    for normal,center_z,rx,rz in (((0,-1),.480,.050,.072),((1,0),.483,.038,.051),((-1,0),.483,.038,.051)):
        radial=Vector((*normal,0))
        tangent=Vector((-radial.y,radial.x,0))
        pos=.227 if normal[1] else .286
        for tag,levels in [('gilt',[(0,1.27),(.009,1.30),(.017,1.09)]),
                           ('ruby',[(.013,1.05),(.026,.92),(.041,.61),(.047,.33)])]:
            loops=[[radial*(pos+lift)+tangent*(rx*scale*cos(k*tau/12))
                    +Vector((0,0,center_z+rz*scale*sin(k*tau/12))) for k in range(12)]
                   for lift,scale in levels]
            g.rings(loops,tag)
    g.stick((0,-.232,.905),(0,.232,.905),.022,'gilt',n=8)
    for y in (-.218,.218):
        g.pillar(0,y,.896,.027,.017,.049,'brass',8)
        # Three leaves and a collar form the fleur-de-lis at each end of the ridge.
        for side in (-1,0,1):
            w=.009 if side else .012
            xx=.037*side
            g.front([(-w,.940),(xx-w,.969),(xx,.984+.032*(side==0)),
                     (xx+w,.974),(w,.940)],y-.006,.012,'high_gold')
        g.pillar(0,y,.941,.022,.019,.014,'gilt',8)
    return {'Ruby reliquary':g},paints


def prepare_relief(obj, asset_id, coordinates, surfaces):
    """Pack just the concept details used by the carved/enameled faces into the GLB."""
    source=bpy.data.images.load(str(CONCEPTS / f'{asset_id}_concept.png'))
    w,h=source.size
    rgba=np.empty(w*h*4,np.float32)
    source.pixels.foreach_get(rgba)
    x0,y0=np.floor(np.min(list(coordinates.values()),axis=0)).astype(int)-2
    x1,y1=np.ceil(np.max(list(coordinates.values()),axis=0)).astype(int)+3
    crop=rgba.reshape(h,w,4)[h-y1:h-y0,x0:x1].copy()
    bpy.data.images.remove(source)
    image=bpy.data.images.new(f'{asset_id} painted relief',int(x1-x0),int(y1-y0),alpha=False)
    image.pixels.foreach_set(crop.ravel())
    image.pack()
    uv=obj.data.uv_layers.new(name='Illumination')
    for loop in obj.data.loops:
        pixel=coordinates.get(loop.vertex_index)
        if pixel is not None:
            uv.data[loop.index].uv=((pixel[0]+.5-x0)/(x1-x0),(y1-pixel[1]-.5)/(y1-y0))
    materials={}
    for surface in surfaces.intersection(('standing_stone','enamel','carved')):
        mat=make_pbr_material('Painted '+surface,(1,1,1,1),roughness=.46 if surface=='enamel' else .86,
                              metallic=.25 if surface=='enamel' else 0.)
        tree=mat.node_tree
        uv_node=tree.nodes.new('ShaderNodeUVMap')
        uv_node.uv_map=uv.name
        tex=tree.nodes.new('ShaderNodeTexImage')
        tex.image=image
        tree.links.new(uv_node.outputs['UV'],tex.inputs['Vector'])
        tree.links.new(tex.outputs['Color'],tree.nodes['Principled BSDF'].inputs['Base Color'])
        materials[surface]=mat
    return materials


def paint_mineral_swatches(asset_id, profiles):
    """Transfer the drawn fractures into the granite and quartz PBR swatches."""
    gold=asset_id=='gold_mine'
    samples=({'granite':(102,315,202,386),'marble':(193,404,262,460),'stone':(14,531,114,608)}
             if gold else {'granite':(104,519,264,604),'stone':(119,364,268,427),
                           'marble':(133,438,267,495)})
    source=imbuf.load(str(CONCEPTS / (asset_id+'_concept.png')))
    with source.with_buffer() as pixels:
        study=np.asarray(pixels)[::-1,:,:3].copy()
    source.free()
    atlas=bpy.data.images[asset_id+' Albedo']
    size=atlas.size[0]
    rgba=np.empty(size*size*4,np.float32)
    atlas.pixels.foreach_get(rgba)
    rgba=rgba.reshape(size,size,4)
    kinds=sorted(set(profiles))
    columns=ceil(sqrt(len(kinds)))
    cell=size//columns
    edge=np.linspace(0,1,cell-2*GUTTER)
    for surface,(x0,y0,x1,y1) in samples.items():
        if surface not in kinds:
            continue
        x=np.rint(x0+(x1-x0)*edge).astype(int)
        y=np.rint(y1+(y0-y1)*edge).astype(int)
        patch=study[y[:,None],x].astype(np.float32)/255
        luminance=patch@np.array([.299,.587,.114],np.float32)
        # Reuse the painted pigment for the hue. Preserve high-contrast fissures
        # and reflected warm/cool colour while retaining the baked normal and ORM.
        variation=np.clip((luminance/np.median(luminance))**1.75,.25,1.25)
        rgb=variation[:,:,None]*(.89+.21*(patch-luminance[:,:,None]))
        i=kinds.index(surface)
        u,v=i%columns*cell,i//columns*cell
        padded=np.pad(rgb,((GUTTER,GUTTER),(GUTTER,GUTTER),(0,0)),mode='edge')
        rgba[v:v+cell,u:u+cell,:3]*=padded
    atlas.pixels.foreach_set(np.clip(rgba,0,1).ravel())
    atlas.update()
    atlas.pack()


def separate_layers(obj, names):
    """Only the node name should match the client's depletion regex after GLTFLoader import."""
    if len(names)==1:
        obj.name=names[0]
        return
    layer=obj.data.attributes['harvest_layer']
    assigned=[v.value for v in layer.data]
    obj.data.attributes.remove(layer)
    for index,name in enumerate(names):
        data=obj.data.copy()
        bm=bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.delete(bm,geom=[f for f in bm.faces if assigned[f.index]!=index],context='FACES')
        bm.to_mesh(data)
        bm.free()
        data.name=f'Surface {index+1}'
        bpy.context.collection.objects.link(bpy.data.objects.new(name,data))
    bpy.data.objects.remove(obj,do_unlink=True)


def export_asset(directory, asset_id):
    reset_scene()
    botanical=asset_id in ('oak_tree','pine_tree','palm_tree','berry_bush')
    if botanical:
        from m9_nature_helpers import plant, finish_plant_details
        parts,paints=plant(asset_id)
    elif asset_id in ('gold_mine','stone_mine'):
        parts,paints=quarry(asset_id)
    else:
        parts,paints=(sanctuary if asset_id=='sacred_site' else reliquary)()
    whole=Joinery()
    labels,coordinates=[],{}
    for i,part in enumerate(parts.values()):
        start=len(whole.verts)
        coordinates.update((start+k,uv) for k,uv in getattr(part,'art_uv',{}).items())
        whole.verts.extend(map(Vector,part.verts))
        whole.faces.extend(tuple(start+j for j in f) for f in part.faces)
        whole.materials.extend(part.materials)
        labels.extend([i]*len(part.faces))
    triangles=sum(len(f)-2 for f in whole.faces)
    if triangles>2400:
        raise ValueError(f'{asset_id}: {triangles} triangles before export (limit 2400)')
    lo,hi=(Vector([fn(v[i] for v in whole.verts) for i in range(3)]) for fn in (min,max))
    pivot=Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
    scale=SPANS[asset_id]/max(hi.x-lo.x,hi.y-lo.y)
    whole.verts=[(v-pivot)*scale for v in whole.verts]
    obj=whole.object(asset_id,palette({k:v[0] for k,v in paints.items()}),ao=True)
    mesh=obj.data
    def mark(name,values):
        mesh.attributes.new(name,'INT','FACE').data.foreach_set('value',values)
    if len(parts)>1:
        mark('harvest_layer',labels)
    profiles=[paints[tag][1] for tag in whole.materials]
    if asset_id=='gold_mine':
        mark('bullion',[int(s=='gold') for s in profiles])
    if botanical:
        mark('botany_card',[int(tag=='leaf_card') for tag in whole.materials])
    special=prepare_relief(obj,asset_id,coordinates,set(profiles)) if coordinates else {}
    if 'rune' in profiles:
        special['rune']=make_pbr_material('Solar gilt inscriptions',(1,.57,.12,1),metallic=.64,
            roughness=.34,emission_color=(1,.48,.08,1),emission_strength=.50)
        special['sun_cap']=make_pbr_material('Beaten gold pyramidion',(.99,.63,.14,1),metallic=.70,
            roughness=.33,emission_color=(1,.55,.09,1),emission_strength=.24)
    if 'ruby' in profiles:
        special['ruby']=make_pbr_material('Pigeon blood ruby',(.51,.009,.040,1),metallic=.26,
            roughness=.19,emission_color=(.63,.002,.026,1),emission_strength=.10)
        special['glint']=make_pbr_material('Reliquary gilded highlights',(1,.65,.23,1),metallic=.78,
            roughness=.28,emission_color=(1,.49,.09,1),emission_strength=.18)
    finish_pbr(obj,profiles,emissive_materials=special)
    if asset_id in ('gold_mine','stone_mine'):
        paint_mineral_swatches(asset_id,profiles)
    if asset_id=='gold_mine':
        rock=mesh.materials[0]
        rock.name='Painted quartz and timber'
        gold=rock.copy()
        gold.name='Exposed gold ore'
        shader=gold.node_tree.nodes['Principled BSDF']
        shader.inputs['Emission Color'].default_value=(1,.48,.072,1)
        shader.inputs['Emission Strength'].default_value=.19
        mesh.materials.append(gold)
        for face,value in zip(mesh.polygons,mesh.attributes['bullion'].data,strict=True):
            face.material_index=value.value
        mesh.attributes.remove(mesh.attributes['bullion'])
    if botanical:
        finish_plant_details(asset_id,obj)
        mark_attr=mesh.attributes.get('botany_card')
        if mark_attr is not None:
            mesh.attributes.remove(mark_attr)
    separate_layers(obj,list(parts))
    export_glb(str(directory / (asset_id+'.glb')),export_yup=True,export_tangents=True,
               export_vertex_color='ACTIVE')


if __name__=='__main__':
    directory,only=generator_args(default_directory=CONCEPTS.parents[1]/'client/public/assets/models/nature')
    for asset_id in selected_assets(SPANS,only,key=str):
        export_asset(directory,asset_id)
