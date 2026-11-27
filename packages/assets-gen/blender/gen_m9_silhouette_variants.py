"""Build the TASK-071 silhouette variants. The destination is the models root."""

import json
import struct
import sys
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Matrix, Vector
from building_craft import Joinery
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets


# Forest variants

from building_craft import palette
from gen_m9_map_nature import separate_layers
from gen_wave4_plants import fruit
from hero_ecology import oak_lobe
from m9_nature_helpers import (UP, SWATCHES, axis, finish_plant_details, fluted_trunk,
                               folded_spray, leaf_card, oak_root, palm_frond, segments)
from pbr_craft import finish_pbr


def root_flare(wood, foot, radius, count):
    for i in range(count):
        f, s = axis(i*tau/count+.24), axis(i*tau/count+1.81)
        length=(1.48+.32*sin(3.4*i))*radius
        bend=.23 if i%2 else -.35
        oak_root(wood, [foot+f*.48*radius+UP*.21*radius,
                        foot+f*.92*radius+s*bend*radius*.38+UP*.043*radius,
                        foot+f*length+s*bend*radius,
                        foot+f*(length+.18*radius)+s*bend*radius*1.50],
                 [radius*.38,radius*.29,radius*.11,radius*.035],
                 [radius*.51,radius*.22,radius*.045,radius*.007])


def variant_oak(layers, old, rng):
    wood = layers[0]
    if old:
        path=[(-.34,.02,0,.206),(-.33,.01,.15,.166),(-.26,-.016,.33,.145),
              (-.11,.025,.48,.119),(-.185,.04,.66,.10),(-.045,.064,.87,.064),
              (.061,.05,1.044,.027)]
        boughs=[(3,.56,.88,.703), (2,-2.65,.37,.90), (4,-1.07,.47,1.086),
                (5,2.15,.36,1.18), (5,.49,.33,1.294)]
    else:
        path=[(-.012,0,0,.149),(.008,.014,.18,.106),(.05,0,.52,.086),
              (.064,-.023,.87,.071),(-.004,.019,1.12,.052),(-.089,.031,1.35,.029)]
        boughs=[(3,3.24,.53,1.415), (3,.085,.535,1.51), (4,2.26,.36,1.63),
                (4,-.58,.345,1.73), (5,-2.74,.15,1.76)]
    fluted_trunk(wood,path,.20 if old else .10,['wood','ridge','wood','furrow','wood'],9)
    root_flare(wood,Vector(path[0][:3]),path[0][3],6)
    for i,(idx,angle,reach,z) in enumerate(boughs):
        leaves=layers[i+1]
        f,s=axis(angle),axis(angle+pi/2)
        base=Vector(path[idx][:3])
        end=base+f*reach+UP*(z-base.z)
        elbow=base+f*(reach*.45)+UP*((z-base.z)*.56+.085)
        bend=base+f*(reach*.77)+s*.054+UP*((z-base.z)*.55)
        segments(wood,[base,elbow,bend,end],[path[idx][3]*.86,.061,.037,.011],5,'wood',angle)
        twig=end-s*.14-f*.08+UP*.083
        segments(wood,[elbow,bend-s*.065,twig],[.042,.029,.009],4,'ridge',angle)
        for j,center in enumerate((end+s*.054,twig)):
            width=(.237 if old else .232)*(1+.13*sin(i*2.3+j))
            tint=('olive','canopy','fern','lime','sunleaf')[i]
            oak_lobe(leaves,rng,center-UP*.007,width*.53,width*.49,width*.21,tint)
            for k in range(13):
                a=k*2.40+angle+j*.91
                d=axis(a)
                h=k%3
                origin=center+d*width*(.42-.14*h)+UP*width*(h*.13-.02)
                direction=d+UP*(-.44+.33*h+rng.uniform(-.19,.11))
                lateral=axis(a+pi/2)+UP*rng.uniform(-.65,.62)
                length=width*rng.uniform(.94,1.22)
                folded_spray(leaves,lambda t: origin+direction*length*t,
                             lateral,width*rng.uniform(1.05,1.35),width*.19)


def pine_bough(group,wood,base,a,reach,rise,droop,fan_count):
    f,s=axis(a),axis(a+pi/2)
    joint=base+f*reach*.47+UP*(rise*.66)
    end=base+f*reach+UP*rise
    if fan_count>10:
        segments(wood,[base,joint,end],[.024,.014,.003],4,'pinewood',a)
    else:
        segments(wood,[base,joint.lerp(end,.69)],[reach*.059,.002],3,'pinewood',a)
    leaf_card(group,base+f*reach*.06,f+UP*(rise/reach),s+UP*.14,reach,reach*.55,-.018)
    for k in range(fan_count):
        t=.09+.8*(k//2)/max(1,(fan_count-1)//2)
        sign=1 if k%2 else -1
        yaw=a+sign*(.94-.38*t)
        start=base.lerp(joint,t/.47) if t<.47 else joint.lerp(end,(t-.47)/.53)
        size=reach*(.71-.28*t)
        leaf_card(group,start,axis(yaw)+UP*droop,axis(yaw+pi/2)+UP*(.49*sign),
                  size,size*.82,.015*sign)


def variant_pines(layers, twin):
    wood=layers[0]
    if twin:
        for n,(x,y,h,r) in enumerate(((-.26,-.035,1.75,.098),(.30,.13,1.15,.068))):
            def pine_center(t):
                return Vector((x-.037*t*t,y+.023*sin(pi*t),h*t))
            path=[(*pine_center(t),r*(1-.97*t)) for t in (0,.13,.32,.53,.72,.86,1)]
            fluted_trunk(wood,path,.096,['pinewood','pineshade','scale','pinewood'],7)
            for tier in range(7):
                frac=.245+tier*.119
                count=(4 if n==0 else 3)-(tier>4)
                for j in range(count):
                    a=j*tau/count+tier*2.37+n*.79
                    reach=(.465 if n==0 else .323)*(1-.138*tier+.046*cos(a))
                    base=pine_center(frac+.012*j)
                    pine_bough(layers[1+tier*5//7],wood,base,a,reach,-reach*.20,-.60,8)
    else:
        path=[(-.42,-.17,0,.125),(-.40,-.18,.19,.103),(-.29,-.10,.48,.084),
              (-.33,-.07,.69,.073),(-.11,.02,.91,.063),(.020,.10,1.12,.051),
              (-.025,.12,1.34,.041),(.168,.19,1.46,.028),(.34,.24,1.52,.009)]
        fluted_trunk(wood,path,.14,['pineshade','pinewood','scale','pinewood'],8)
        root_flare(wood,Vector(path[0][:3]),.125,5)
        for i,(idx,yaw,reach,rise) in enumerate(((2,.52,.53,.039),(4,-2.63,.48,.132),
                (5,.72,.68,.044),(6,-2.90,.50,.143),(7,.47,.49,.116))):
            base=Vector(path[idx][:3])
            for j,turn in enumerate((yaw,yaw+.88,yaw-1.01)):
                branch=reach*(1-.14*j)
                pine_bough(layers[i+1],wood,base+UP*.039*j,turn,branch,rise,-.25,16)
                tip=base+axis(turn)*branch+UP*rise
                leaf_card(layers[i+1],tip-axis(turn)*branch*.22,axis(turn)+UP*.36,
                          axis(turn+pi/2)+UP*.26,branch*.55,branch*.30,.007)


def variant_palms(layers,rng):
    for n,(sign,h,size) in enumerate(((1,1.47,1.),(-1,.88,.70))):
        def palm_center(t):
            return Vector((sign*(.035+(.44 if n==0 else .34)*(.34*t+.66*sin(t*pi*.55))**1.4),
                           (.11 if n==0 else -.08)*t,h*t))
        trunk=layers[0]; rings=[]; tags=['scar']
        for j in range(11):
            t=j/10; at=palm_center(t); r=size*(.066+.050*(1-t)**4)
            rings.append([at+axis((k+.42*(j%2))*tau/7)*r for k in range(7)])
            if j: tags.extend(['scar' if k%3==0 else 'coir' for k in range(7)])
        trunk.rings(rings,tags+['coir'])
        for j in range(7):
            t=(j+.38)/7
            for k in range(3):
                a=tau*(k+.48*(j%2))/3
                f,s=axis(a),axis(a+pi/2)
                r=size*(.066+.050*(1-t)**4); p=palm_center(t)+f*(r*.93)
                trunk.solid([p-UP*h*.045,p-s*r*.59,p+UP*h*.047,p+s*r*.59,p+f*r*.19],
                            [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],['scar','coir','ridge','wood'])
        crown=palm_center(1)
        for tier in range(5):
            count=3 if tier==0 and n==0 else 2
            for j in range(count):
                a=tau*j/count+tier*2.12+n
                palm_frond(layers[tier+1],crown,a,(.66-.063*tier)*size,
                           (.22+.049*tier)*size,(.44-.094*tier)*size,rng)
            if tier<2:
                f=axis(tier*2.8+n+1.7); base=crown+f*(.126*size)-UP*.12*size
                segments(layers[tier+1],[crown,base,base-UP*.115*size],[.013,.009,.003],3,'rachis')
                for j in range(4):
                    fruit(layers[tier+1],base+axis(j*2.4)*.029*size-UP*j*.035*size,
                          .033*size,.043*size,3,j,('date','honey','russet','date')[j])


def build_tree(asset_id):
    species,version=asset_id.rsplit('_',1)
    layers=[Joinery() for _ in range(6)]
    rng=Random(7103 if version=='v3' else 7102)
    if species=='oak_tree': variant_oak(layers,version=='v3',rng)
    elif species=='pine_tree': variant_pines(layers,version=='v3')
    else: variant_palms(layers,rng)
    whole=Joinery(); labels=[]
    for i,layer in enumerate(layers):
        start=len(whole.verts)
        whole.verts.extend(layer.verts)
        whole.faces.extend(tuple(start+j for j in face) for face in layer.faces)
        whole.materials.extend(layer.materials); labels.extend([i]*len(layer.faces))
    extent=max(max(p[k] for p in whole.verts)-min(p[k] for p in whole.verts) for k in (0,1))
    whole.verts=[p*(1.4/extent) for p in whole.verts]
    obj=whole.object(asset_id,palette({k:v[0] for k,v in SWATCHES.items()}),ao=True)
    for name,values in (('harvest_layer',labels),('botany_card',[int(t=='leaf_card') for t in whole.materials])):
        obj.data.attributes.new(name,'INT','FACE').data.foreach_set('value',values)
    finish_pbr(obj,[SWATCHES[t][1] for t in whole.materials])
    finish_plant_details(species,obj)
    prefix='Frond' if species=='palm_tree' else 'Canopy'
    separate_layers(obj,['Trunk']+[f'{prefix}_{n}' for n in range(1,6)])

# End forest variants


# Mineral outcrops


def fault_block(g, rng, center, size, yaw, base, lean, roof, seam=False):
    """Bedded, broken rock. The tilt and seam are defined in the same roof plane."""
    half_x,half_y,h = size[0]/2,size[1]/2,size[2]
    dx,dy,taper = lean
    ux,uy = Vector((cos(yaw),sin(yaw),0)),Vector((-sin(yaw),cos(yaw),0))
    origin = Vector((*center,base))
    def point(u,v,t,r=1):
        p = origin+ux*(u*r*half_x+t*dx)+uy*(v*r*half_y+t*dy)
        p.z += t*h*(1+u*roof[0]+v*roof[1])
        return p
    polygon = [(-.95,-.51),(-.55,-1),(.41,-.92),(.95,-.54),(1,.43),(.46,1),(-.46,.90),(-1,.42)]
    polygon = [(x*rng.uniform(.76,1.12),y*rng.uniform(.77,1.10)) for x,y in polygon]
    rings = []
    colors = ['joint']
    for t,r in ((0,.87),(.16,1.),(.55,.91+taper*.09),(.86,taper+.065),(1,taper)):
        rings.append([point(u,v,0 if not t else t+rng.uniform(-.075,.050),r) for u,v in polygon])
        if len(rings)>1:
            chips = ('joint','fracture','matrix') if t<.20 else ('patina','plane','fracture')
            colors.extend(rng.choice(chips) for _ in polygon)
    g.rings(rings,colors+['light'])
    # A split, ridged crown breaks the silhouette and gives each vein a host facet.
    rim=g.faces.pop()
    g.materials.pop()
    peak=point(-.05,.10,1.095,taper)
    index=len(g.verts)
    g.verts.append(peak)
    for k,a in enumerate(rim):
        g.faces.append((a,rim[(k+1)%len(rim)],index))
        g.materials.append(rng.choice(('light','plane','patina','light')))
    if not seam: return
    from mathutils.geometry import barycentric_transform
    center=Vector((-.05,.10,0))
    def on_rock(u,v):
        p=Vector((u,v,0))
        for k,(x,y) in enumerate(polygon):
            a=Vector((x,y,0)); b=Vector((*polygon[(k+1)%len(polygon)],0))
            ap,bp=a-center,b-center
            if ap.cross(p-center).z>=0 and (p-center).cross(bp).z>=0:
                return barycentric_transform(p,center,a,b,peak,rings[-1][k],rings[-1][(k+1)%len(polygon)])
        return peak
    mirror=rng.choice((-1,1))
    def vein(path):
        points=[]
        for u,v,w in path:
            for lateral,lift in ((-w,.003),(0,.008),(w,.003)):
                p=on_rock(u,mirror*v+1.65*lateral)
                points.append(p+Vector((0,0,lift)))
        start=len(g.verts)
        g.verts.extend(points)
        for i in range(len(path)-1):
            for k,tag in enumerate(('native','electrum' if i%3==0 else 'ochre')):
                j=start+3*i+k
                g.faces.append((j,j+3,j+4,j+1))
                g.materials.append(tag)
    trace=[(-.82,-.32,.018),(-.64,-.31,.125),(-.42,-.17,.050),(-.23,-.23,.081),
           (-.07,.02,.087),(.18,-.07,.034),(.32,.15,.123),(.50,.11,.049),(.77,.37,.017)]
    vein(trace)
    vein([(-.42,-.17,.025),(-.46,.02,.040),(-.33,.22,.020),(-.36,.55,.006)])
    vein([(.32,.15,.029),(.33,-.02,.045),(.51,-.26,.020),(.60,-.52,.007)])
    # Continue a branch over the near lip along successive exposed fracture planes.
    e=1 if mirror==1 else 5
    along=(.62,.48,.66,.44)
    for j in range(3):
        top,rim_low=rings[-1-j],rings[-2-j]
        arm=along[j];toe=along[j+1]
        outside=(top[e]-peak);outside.z=0;outside.normalize()
        top_mid=top[e].lerp(top[e+1],arm)
        if j==0:
            end=Vector((*polygon[e],0)).lerp(Vector((*polygon[e+1],0)),arm)
            vein([(-.23,-.23,.080),(-.14,-.51,.045),(end.x,mirror*end.y,.060)])
        w=.039 if j<2 else .016
        corners=[edge[e].lerp(edge[e+1],t)+outside*.003 for edge,t in
                 ((top,arm-w),(top,arm+w),(rim_low,toe+w),(rim_low,toe-w))]
        g.solid(corners,[(0,1,2),(0,2,3)],['native','electrum'])


def build_mine(asset_id):
    from building_craft import palette
    from gen_m9b_mines_and_farm import chip, METAL
    from pbr_craft import UV_NAME, atlas_images, painted_material
    gold = asset_id.startswith('gold')
    slab = asset_id.endswith('v2')
    rng = Random(7130+2*gold+slab)
    layers = [Joinery() for _ in range(3)]
    # Each tuple describes the harvest layer, center, breadth/depth/height, heading,
    # bedding elevation, horizontal slip and taper, top dip, and exposed native metal.
    if slab and gold:
        blocks = [(2,(0,0),(1.09,.81,.19),.19,0,(.00,.00,.84),(.16,.08),True),
                  (1,(-.17,-.17),(.95,.52,.26),.03,.019,(.02,.02,.87),(.39,.21),True),
                  (1,(.26,.15),(.77,.51,.26),.49,.021,(-.03,.01,.85),(-.33,.24),True),
                  (0,(-.085,.08),(.92,.59,.35),.61,.076,(.03,.00,.81),(.39,.27),True)]
    elif gold:
        blocks = [(2,(.00,.01),(1.01,.73,.19),.05,0,(.01,.01,.92),(.09,.10),False),
                  (1,(.26,.105),(.45,.59,.46),-.39,.04,(-.045,.04,.49),(-.18,.48),True),
                  (0,(-.245,.035),(.51,.70,.52),-.21,.048,(.070,.10,.55),(.20,.42),True)]
    elif slab:
        blocks = [(2,(-.015,-.02),(1.05,.82,.19),.30,0,(.01,.01,.94),(.12,.15),False),
                  (2,(-.26,-.28),(.59,.28,.11),.54,0,(.01,.00,.89),(.11,.07),False),
                  (1,(.09,.01),(.91,.67,.238),.28,.072,(-.02,.03,.94),(.12,.15),False),
                  (1,(-.27,-.18),(.46,.32,.17),.36,.06,(.00,.02,.92),(.13,.12),False),
                  (0,(.10,.17),(.86,.48,.26),.34,.185,(.03,.02,.86),(.21,.18),False)]
    else:
        blocks = [(2,(0,0),(1.01,.69,.235),.20,0,(.01,.015,.69),(.25,.09),False),
                  (2,(-.33,-.13),(.37,.25,.23),-.12,0,(.032,.005,.42),(.20,.20),False),
                  (1,(.24,.075),(.49,.52,.46),-.13,.025,(.106,.07,.25),(.30,.16),False),
                  (1,(.10,-.14),(.25,.32,.34),-.18,.018,(.095,.05,.21),(.25,.18),False),
                  (0,(-.20,.04),(.52,.63,.59),-.19,.032,(.114,.083,.22),(.30,.16),False),
                  (0,(-.37,.06),(.25,.36,.36),-.32,.038,(.067,.08,.27),(.23,.17),False)]
    for tier,xy,size,yaw,base,lean,roof,ore in blocks:
        fault_block(layers[tier],rng,xy,size,yaw,base,lean,roof,ore)
    for j in range(18 if slab else 16):
        a=(j+rng.uniform(-.29,.29))*tau/(18 if slab else 16)
        w=rng.uniform(.045,.102) if j%3 else rng.uniform(.12,.21)
        x,y = (.50+rng.uniform(-.05,.045))*cos(a),(.36+rng.uniform(-.055,.03))*sin(a)
        chip(layers[2],rng,x,y,0,w,w*rng.uniform(.59,.92),w*rng.uniform(.31,.63),a)
    for j in range(5 if not gold else 3):
        x=rng.uniform(-.43,.04);y=rng.uniform(-.40,-.26)
        w=rng.uniform(.130,.265)
        chip(layers[2],rng,x,y,0,w,w*.66,w*rng.uniform(.39,.79),rng.uniform(-.9,.7))
    if gold and not slab:
        for j in range(16):
            t=j/15
            x=.019+.144*(1-.64*t)*sin(j*2.4)+.016*t
            y=-.45+.65*t
            w=rng.uniform(.087,.187)*(.75+.49*sin(t*pi))
            chip(layers[2 if t<.30 else 1],rng,x,y,.014+.226*min(1,t*2.1),
                 w,w*rng.uniform(.72,1.05),w*.72,j*.91,True)
    target = (.53 if slab else .69) if gold else (.55 if slab else .755)
    height = max(v.z for part in layers for v in part.verts)
    stone = 'Granite' if gold or not slab else 'Marble'
    maps = atlas_images(stone+' cleavage',['marble' if stone=='Marble' else 'granite'],256)[0]
    materials = [painted_material(stone+' bedrock',maps)]
    if gold:
        import numpy as np
        native=atlas_images('Lode',['gold'],256)[0]
        orm=np.empty((256,256,4),np.float32)
        native[2].pixels.foreach_get(orm.ravel())
        orm[:,:,1:3]=(.43,.63)
        native[2].pixels.foreach_set(orm.ravel());native[2].update();native[2].pack()
        gild=painted_material('Native gold ore',native)
        shader=gild.node_tree.nodes['Principled BSDF']
        shader.inputs['Emission Color'].default_value=(.92,.41,.047,1)
        shader.inputs['Emission Strength'].default_value=.19
        materials.append(gild)
    shades = (('746e60','a29a84','928d7f','77726c','4c4943','858459','827a6c') if gold else
              ('d0cebf','f5f3dc','e4e1d3','b6b8b4','838986','a1a186','c8c6b9') if slab else
              ('7e8b97','acb4ba','919faa','77848d','505d68','81816d','637482'))
    pigments=palette(dict(zip(('patina','light','plane','fracture','joint','lichen','matrix'),shades)) |
                     {'native':'f3b938','ochre':'d89824','electrum':'ffe092'})
    for i,part in enumerate(layers,1):
        for p in part.verts:
            p.z *= target/height
            if slab: p.x*=1.07; p.y*=1.07
        mesh=part.object(('Ore' if gold else 'Rock')+f'_Tier_{i}',pigments,ao=True).data
        mesh.name=f'Fractured bed {i}'
        mesh.materials.clear()
        for mat in materials: mesh.materials.append(mat)
        uv=mesh.uv_layers.new(name=UV_NAME)
        for face,tag in zip(mesh.polygons,part.materials,strict=True):
            face.material_index=int(tag in METAL)
            for li in face.loop_indices:
                x,y,z=mesh.vertices[mesh.loops[li].vertex_index].co
                a,b=(x+.23*y,y-.11*x) if face.normal.z>.60 else (x+.55*y,z-.22*x-.10*y)
                uv.data[li].uv=(a/.42,b/.39)


# End mineral outcrops


# Cultivated fields

from building_craft import palette
from gen_landscape import surface
from gen_m9b_mines_and_farm import FIELD_PAINTS, wheat_brush, wind
from pbr_craft import finish_pbr


def furrow_at(x,y,oats):
    if oats and x>0:
        return y-.116*sin(1.7*x+.65*y)
    return x-.063*sin(2.4*y+.4*x)-(.06*y if oats else 0)


def soft_tilth(g,oats):
    # The last two contour bands pinch into uneven, sloping turf on every side.
    nx,ny=15,11
    points,faces=[],[]
    for j in range(ny):
        for i in range(nx):
            u,v=2*i/(nx-1)-1,2*j/(ny-1)-1
            x=1.41*u-u**7*(.056*(1-cos(10*v))+.12*abs(v)**5)
            y=1.41*v-v**7*(.047*(1-cos(14*u))+.11*abs(u)**5)
            edge=min(1,1.2*min(i,j,nx-1-i,ny-1-j))
            ridge=.5+.5*cos(tau*(furrow_at(x,y,oats)+1.04)/.41)
            points.append((x,y,edge*(.012+.035*ridge+.004*sin(11*y-4*x))))
            if i and j:
                k=j*nx+i
                faces.append((k-nx-1,k-nx,k,k-1))
    surface(g,points,faces,['tilth']*len(faces))
    rng=Random(717)
    for i in range(46):
        q=rng.uniform(-1.19,1.19)
        r=rng.uniform(1.22,1.33)-.1*abs(q/1.2)**6
        x,y=((q,r),(r,q),(q,-r),(-r,q))[i%4]
        for s in (-1,1):
            dx,dy=s*.035,rng.uniform(-.025,.04)
            surface(g,[(x-.007,y,.011),(x+.007,y,.011),(x+dx,y+dy,.055)],
                    [(0,1,2)],['verge' if i%3 else 'blade'])


def field_corner(g,oats):
    def ringed(x,y,levels,sides,tags):
        g.rings([[(x+r*cos(a),y+r*sin(a),z) for a in (k*tau/sides for k in range(sides))]
                 for r,z in levels],[tags[0]]+[t for t in tags for _ in range(sides)]+[tags[-1]])
    if oats:
        x,y=.95,1.03
        ringed(x,y,[(.121,.02),(.143,.073),(.151,.165),(.141,.267),(.125,.282)],
               10,['split','cask','cask','split'])
        for z,r in ((.072,.146),(.236,.147)):
            ringed(x,y,[(r,z),(r,z+.019)],10,['hoop'])
        x,y=-.92,-1.07
        # The shallow basket curls back inside to leave its hollow mouth visible.
        ringed(x,y,[(.103,.021),(.148,.064),(.169,.131),(.166,.143),
                    (.148,.139),(.123,.066)],12,['split','wicker','straw','wicker','shade'])
        return
    for j,(x,y,h,r) in enumerate(((.86,-1.08,.43,.126),(.666,-1.13,.347,.098))):
        ringed(x,y,[(r,.02),(.62*r,.135),(.38*r,h*.52),(.61*r,h*.81),(.47*r,h*.88)],
               8,['rye','kernel','straw','rye'])
        ringed(x,y,[(r*.43,h*.51),(r*.44,h*.56)],8,['rope'])
        for k in range(7):
            a=tau*k/7+j
            dx,dy=cos(a)*r,sin(a)*r
            p=Vector((x+dx*.37,y+dy*.37,h*.79))
            head=Vector((x+.051+dx*.67,y+dy*.66,h+.018*sin(2*a)))
            surface(g,[p,head+Vector((-.015,.012,-.025)),head+Vector((.033,.003,-.003)),
                       head+Vector((.013,-.012,-.019))],[(0,1,2),(0,2,3)],['glume','kernel'])
    for x,z in ((-1.19,.284),(-.63,.243)):
        g.stick((x,-1.24,.016),(x+.021,-1.22,z),.047,'bark',.037,n=5)
    g.stick((-1.215,-1.217,.178),(-.60,-1.197,.157),.034,'split',n=5)


def grain_material(oats):
    mat=wheat_brush()
    if oats:
        import numpy as np
        from wilds_paint import texture_image
        tex=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE')
        image=tex.image
        w,h=image.size[:]
        pix=np.empty((h,w,4),dtype=np.float32)
        image.pixels.foreach_get(pix.ravel())
        # Two atlas cells carry green culms and pale oat heads; two stay amber.
        height=np.linspace(0,1,h)[:,None,None]
        colour=np.array([.52,1.05,.65])+(np.array([.88,1.08,.80])-[.52,1.05,.65])*height
        pix[:,:w//2,:3]*=colour
        tex.image=texture_image('Green barley and amber oats',np.uint8(np.clip(pix,0,1)*255))
        mat.name='Green barley and amber oats'
    return mat


def grain_ribbons(oats):
    rng=Random(7101 if oats else 7100)
    points,faces,uvs=[],[],[]
    for row in range(6):
        for j in range(13):
            u=-1.06+row*.41
            v=-1.115+j*.186
            sideways=oats and row>=3
            if sideways:
                x=.147+j*.078+.045*sin(2.9*u+j*.14)
                y=-1.06+(row-3)*.82+(j%2)*.37+.085*sin(2.2*x+row)
            else:
                x=u+.064*sin(2.4*v+.4*u)+(.061*v if oats else 0)
                y=v
            if (not oats and x>.53 and y<-.79) or (oats and ((x>.65 and y>.77) or (x<-.68 and y<-.81))):
                continue
            w=wind(x,y)
            h=.417+.177*w+.043*sin(3.8*y+row*.65)
            for fan in range(2 if (j+2*row)%5==0 else 3):
                a=.12+fan*pi/3+.35*sin(j*2.1+row)+rng.uniform(-.25,.25)+sideways*pi/2
                reach=rng.uniform(.232,.279)
                dx,dy=reach*cos(a),reach*sin(a)
                cx,cy=x+rng.uniform(-.040,.040),y+rng.uniform(-.04,.04)
                height=h+rng.uniform(-.025,.029)
                cell=(j+row+fan)%4 if not oats else ((j+fan)%2)+(2 if sideways else 0)
                start=len(points)
                # Three folded strips lift the stems into a crest, then bend the ears into the wind.
                for z,span,sway,t in ((.027,.55,0,.005),(.77*height,.96,.056,.63),
                                      (height,1.11,.132,.873),(height-.036,1.14,.205,.995)):
                    for sign in (-1,1):
                        px=cx+sign*span*dx+sway*(.63+.29*w)
                        py=cy+sign*span*dy+sway*.31
                        points.append((max(-1.32,min(1.32,px)),max(-1.32,min(1.32,py)),z))
                        uvs.append(((cell+(.005 if sign<0 else .995))/4,t))
                faces.extend((k,k+1,k+3,k+2) for k in range(start,start+6,2))
    mesh=bpy.data.meshes.new('Wind-bent rows')
    mesh.from_pydata(points,[],faces)
    mesh.update()
    mesh.materials.append(grain_material(oats))
    uv=mesh.uv_layers.new(name='Grain study')
    for loop in mesh.loops:
        uv.data[loop.index].uv=uvs[loop.vertex_index]
    bpy.context.collection.objects.link(bpy.data.objects.new('Wind-bent rows',mesh))


def build_field(asset_id):
    oats=asset_id=='farm_v2'
    field=Joinery()
    soft_tilth(field,oats)
    field_corner(field,oats)
    pigments=FIELD_PAINTS|{'wicker':('b6874a','rope'),'cask':('976a43','wood'),'hoop':('716a5b','steel')}
    paints=palette({key:value[0] for key,value in pigments.items()})
    obj=field.object('Field margin and harvest',paints,ao=True)
    colors=obj.data.color_attributes['Pigment']
    earth,dust,grass=[paints[tag][1][:3] for tag in ('loam','crumb','verge')]
    for face,tag in zip(obj.data.polygons,field.materials):
        if tag!='tilth':
            continue
        for idx in face.loop_indices:
            x,y,z=obj.data.vertices[obj.data.loops[idx].vertex_index].co
            distance=max(abs(x),abs(y))+.38*max(0,min(abs(x),abs(y))-1.0)
            edge=min(1,max(0,(distance-1.12+.027*sin(7*x+6*y))/.22))
            brow=min(1,max(0,z/.061+.095*sin(6*x-10*y)))
            colors.data[idx].color=(*( (a*(1-brow)+b*brow)*(1-edge)+c*edge
                                      for a,b,c in zip(earth,dust,grass)),1)
    finish_pbr(obj,[pigments[t][1] for t in field.materials])
    grain_ribbons(oats)


# End cultivated fields


# Crofter's cottage

def elbow_thatch(g):
    """Both wings share a miter. Reed tips meet in the valley and wrap the outside hip."""
    joint_x,joint_y = -.405,.309
    radius = .404
    for wing in range(2):
        for side in (-1,1):
            def at(t,u,relief=0):
                # Each course terminates at the valley instead of penetrating the next roof.
                cross=side*radius*t
                if wing==0:
                    x,y=joint_x+cross,-.775+(joint_y-cross+.775)*u
                else:
                    x,y=joint_x+cross+(.803-joint_x-cross)*u,joint_y-cross
                z=.723+.426*(1-t)+.035*sin(pi*t)+relief
                return (x,y,z)
            face=[at(0,0),at(1,0),at(1,1),at(0,1)]
            g.solid(face+[(x,y,z-.054) for x,y,z in face],
                    [(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],'rush')
            for row in range(3):
                cuts=[0]+[(j+.5*(row%2))/9 for j in range(10) if 0<j+.5*(row%2)<9]+[1]
                for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                    t=row/3
                    end=(row+1)/3+.030*sin(53*a+row)
                    mid=(a+b)/2
                    pts=[at(t,a,.014),at(t,mid,.023),at(t,b,.014),
                         at(end,a,.018),at(end+.035,mid,.031),at(end+.024*sin(43*b),b,.020)]
                    pts.extend((x,y,z-.018) for x,y,z in pts[3:])
                    straw=('straw','oatstraw','straw','reedgold','straw')[(j+row*3+wing)%5]
                    g.solid(pts,[(0,1,4,3),(1,2,5,4),(3,4,7,6),(4,5,8,7)],[straw,straw,'rush',straw])
            # Wisps break the eaves and catch the sun along the direction of the stalks.
            for k in range(111):
                t=(.12,.46,.865)[k%3]+.045*sin(k*1.8)
                u=.014+.97*((k*.618034)%1)
                g.solid([at(t,u-.002,.030),at(t,u+.004,.035),at(t+.17+.033*sin(k),u+.007,.019)],
                        [(0,1,2)],'wheat' if k%3 else 'reedgold')
        for k in range(6):
            u=(k+.38)/6
            top=at(0,u,.061)
            for sign in (-1,1):
                dx,dy=(.096*sign,.012) if wing==0 else (.012,.096*sign)
                g.stick((top[0]-.13*dx,top[1]-.13*dy,top[2]),(top[0]+dx,top[1]+dy,top[2]-.117),
                        .017,'oak',n=4)


def build_cottage():
    from building_craft import doorway
    from royal_masonry import clipped, place
    from gen_wave3_houses import casement
    from m9c_eco_helpers import verge, finish_building
    g=Joinery()
    verge(g,2,'croft')
    # The front wing is enclosed. The rear wing has an open wood bay facing the yard.
    clipped(g,-.405,-.086,.078,.680,1.286,.144,'mossstone',.034)
    clipped(g,.308,.327,.078,.840,.628,.145,'ashlar',.029)
    g.box(-.405,-.088,.207,.642,1.241,.519,'plaster')
    g.box(.315,.593,.210,.818,.073,.505,'plaster')
    g.box(.693,.320,.211,.066,.569,.496,'plaster')
    g.box(.024,.310,.215,.245,.570,.495,'plaster')
    g.front([(-.726,.698),(-.084,.698),(-.405,1.124)],-.709,.032,'plaster')
    end=Joinery()
    end.front([(-.308,.698),(.308,.698),(0,1.124)],0,.027,'plaster')
    place(g,end,.726,.309,yaw=pi/2)
    for y in (-.714,.541):
        for x in (-.71,-.40,-.10):
            g.stick((x,y,.209),(x,y,.725),.042,'oak')
        g.box(-.405,y,.214,.653,.038,.036,'dark')
    for x in (-.733,-.079):
        for y in (-.69,-.155,.49):
            g.stick((x,y,.21),(x,y,.724),.046,'wood')
        g.stick((x,-.667,.256),(x,-.26,.676),.047,'oak')
        g.box(x,-.083,.22,.040,1.26,.036,'wood')
    for x in (-.713,-.405,-.101):
        g.stick((x,-.734,.704),(-.405,-.734,1.137),.038,'wood')
    g.box(-.405,-.732,.688,.657,.037,.044,'wood')
    for y in (.012,.617):
        for x in (.135,.44,.706):
            g.stick((x,y,.192),(x,y,.726),.050,'oak')
        g.box(.298,y,.663,.865,.061,.064,'wood')
    for s in (-1,1):
        g.stick((.732,.309+s*.298,.710),(.732,.309,1.127),.043,'wood')
        g.stick((.709,.32+s*.263,.249),(.709,.32,.669),.040,'oak')
    g.stick((.747,.309,.695),(.747,.309,1.136),.036,'wood')
    elbow_thatch(g)
    casement(g,-.415,-.723,.362,.238,.198,True)
    side=Joinery()
    casement(side,0,0,.354,.181,.200)
    place(g,side,.728,.307,yaw=pi/2)
    porch=Joinery()
    doorway(porch,0,0,.170,.237,.442)
    place(g,porch,-.077,-.256,yaw=pi/2)
    for i,(x,y) in enumerate(((.019,-.270),(.121,-.343),(.208,-.424),(.314,-.540),(.395,-.656))):
        clipped(g,x,y,.077,.142,.165,.029+.007*(i%2),'ashlar',.030)
    # Cut ends face the courtyard; bark forms the visible sides in the firewood bay.
    for row in range(3):
        for j in range(5-row):
            x=.414+(j-(4-row)/2)*.091
            z=.190+.079*row
            y=.004+.017*sin(1.7*j+row)
            g.stick((x,y,z),(x+.017,.397,z+.005),.098,'wood',.102,n=7)
            g.stick((x,y-.006,z),(x,y+.004,z),.081,'sap',n=7)
    # Wool drying from a pole leaves the log stack visible beneath the hem.
    g.stick((.207,-.034,.630),(.674,-.034,.630),.017,'cord')
    for i in range(6):
        a,b=.301+i*.045,.346+i*.045
        def cloth(u,z):
            return (u,-.048+.019*sin((u-.301)*77),z)
        rim=lambda u: .435+.017*sin((u-.301)*61)
        g.solid([cloth(a,.63),cloth(b,.63),cloth(b,rim(b)),cloth(a,rim(a))],[(0,1,2,3)],'team')
    # A stone chimney breaks the ridge and identifies the hearth in the enclosed wing.
    clipped(g,-.50,.37,.85,.173,.183,.459,'ashlar',.014)
    for k in range(4):
        clipped(g,-.50,.37,1.076+.056*k,.177,.187,.012,'mortar',.008)
    clipped(g,-.50,.37,1.308,.212,.219,.047,'stone',.011)
    g.box(-.50,.37,1.354,.125,.133,.003,'dark')
    # A small dog-rose climbs the sunward gable, drawing the eye towards the sheltered door.
    vine=Joinery()
    for j in range(3):
        tip=Vector((-.085+.078*j,0,.76+.11*sin(2*j)))
        base=Vector((.024*j,.01,.102))
        bend=Vector((-.046+.049*j,-.017,.398))
        vine.stick(base,bend,.012,'wood',.010,n=4)
        vine.stick(bend,tip,.011,'wood',.006,n=4)
        for k in range(11):
            p=bend.lerp(tip,k/10) if k>2 else base.lerp(bend,.36+.22*k)
            s=1 if k%2 else -1
            vine.front([(p.x,p.z),(p.x+s*.027,p.z+.036),(p.x+s*.061,p.z+.044),
                        (p.x+s*.035,p.z+.009)],p.y-.015,.006,'leaf' if k%3 else 'lichen')
            if k>4 and (k+j)%3==0:
                xx=p.x+s*.025
                vine.front([(xx-.017,p.z+.027),(xx-.007,p.z+.016),(xx+.013,p.z+.018),
                            (xx+.019,p.z+.034),(xx,p.z+.047)],p.y-.024,.007,'rosehip')
    place(g,vine,-.648,-.755)
    finish_building(g,'Crofter cottage',{'rosehip':('b45652','leaf'),'oatstraw':('d5b069','thatch'),
                                          'reedgold':('c89f53','thatch')})


# End cottage


TREES = ('oak_tree_v2','oak_tree_v3','pine_tree_v2','pine_tree_v3','palm_tree_v2')
MINES = ('gold_mine_v2','gold_mine_v3','stone_mine_v2','stone_mine_v3')
FIELDS = ('farm','farm_v2')
COTTAGE = 'house_west_europe_dark_v2'


def check_glb(path, asset_id, limit):
    """Read the shipped accessors. These static meshes have model-space vertex positions."""
    with path.open('rb') as stream:
        magic, version, length, chunk_size, chunk_type = struct.unpack('<4sIIII',stream.read(20))
        if (magic,version,length,chunk_type) != (b'glTF',2,path.stat().st_size,0x4e4f534a):
            raise ValueError(f'{asset_id}: invalid GLB header')
        doc = json.loads(stream.read(chunk_size))
    nodes = doc['nodes']
    if any({'matrix','translation','rotation','scale'} & node.keys() for node in nodes):
        raise ValueError(f'{asset_id}: expected baked, Y-up geometry')
    primitives = [p for node in nodes for p in doc['meshes'][node['mesh']]['primitives']]
    bounds = [doc['accessors'][p['attributes']['POSITION']] for p in primitives]
    lo = [min(a['min'][i] for a in bounds) for i in range(3)]
    hi = [max(a['max'][i] for a in bounds) for i in range(3)]
    tris = sum(doc['accessors'][p['indices']]['count']//3 for p in primitives)
    painted = {doc['materials'][p['material']]['name'] for p in primitives}
    if not 0 < tris <= limit or max(abs(lo[1]),abs(lo[0]+hi[0]),abs(lo[2]+hi[2])) > .0001:
        raise ValueError(f'{asset_id}: {tris} tris, bounds {lo} to {hi}')
    if ('MAT_TEAM_COLOR' in painted) != (asset_id==COTTAGE):
        raise ValueError(f'{asset_id}: incorrect team material')
    if asset_id in TREES+MINES:
        prefix = ('Frond' if asset_id.startswith('palm') else 'Canopy') if asset_id in TREES else (
                 'Ore_Tier' if asset_id.startswith('gold') else 'Rock_Tier')
        names = {'Trunk'} if asset_id in TREES else set()
        names.update(f'{prefix}_{i}' for i in range(1,6 if asset_id in TREES else 4))
        if len(nodes)!=len(names) or {n['name'] for n in nodes}!=names:
            raise ValueError(f'{asset_id}: incomplete harvest stages')


def build(directory, asset_id):
    reset_scene()
    if asset_id in TREES:
        build_tree(asset_id)
    elif asset_id in MINES:
        build_mine(asset_id)
    elif asset_id in FIELDS:
        build_field(asset_id)
    else:
        build_cottage()
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
    bpy.context.view_layer.update()
    points = [obj.matrix_world @ v.co for obj in meshes for v in obj.data.vertices]
    low = [min(p[i] for p in points) for i in range(3)]
    high = [max(p[i] for p in points) for i in range(3)]
    offset = Vector((-(high[0]+low[0])/2, -(high[1]+low[1])/2, -low[2]))
    for obj in meshes:
        obj.data.transform(Matrix.Translation(obj.matrix_world.to_3x3().inverted() @ offset))
        obj.data.calc_loop_triangles()
    count = sum(len(obj.data.loop_triangles) for obj in meshes)
    limit = (1450 if asset_id.startswith('oak_tree') else 1400 if asset_id in TREES else
             1600 if asset_id in MINES else 2000 if asset_id in FIELDS else 4800)
    if count > limit:
        raise ValueError(f'{asset_id}: {count} triangles exceeds {limit}')
    category = 'nature' if asset_id in TREES+MINES else 'buildings'
    path = directory/category/(asset_id+'.glb')
    export_glb(str(path), export_yup=True, export_tangents=True, export_vertex_color='ACTIVE')
    check_glb(path,asset_id,limit)


if __name__=='__main__':
    directory, only = generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models')
    for asset in selected_assets(TREES+MINES+FIELDS+(COTTAGE,),only,key=str):
        build(directory,asset)
