"""Render a tabletop maquette from the shipped models; not a seed preview.
From the repository root (Blender 5.3, desktop assets present):
blender -b --factory-startup -t 7 --python-exit-code 1 --python packages/assets-gen/blender/lobby_relief.py -- blackwood_pass out.webp
Use the map ID as the filename in empire-hud/src/webview/web/lobby/reliefs.
Optional final arguments: pixel width, samples.
"""
import random
import sys
from math import cos, sin, exp, hypot, tau
from pathlib import Path

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
key, out = args[:2]
forest, ford, gold, plain = [key == k for k in
    ('blackwood_pass', 'twin_river_crossings', 'golden_basin_highlands', 'grass_sea')]
if not any((forest, ford, gold, plain)):
    raise ValueError(key)
rng = random.Random(key)
u = rng.uniform
assets = Path(__file__).resolve().parents[3] / 'crates/empire-client/assets/models'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = int(args[3]) if len(args) > 3 else 15
sc.cycles.max_bounces = 3
sc.cycles.transparent_max_bounces = 12
sc.cycles.use_denoising = True
sc.render.resolution_x = int(args[2]) if len(args) > 2 else 1220
sc.render.resolution_y = round(sc.render.resolution_x * .80)
sc.render.resolution_percentage = 100
sc.render.film_transparent = True
sc.render.image_settings.file_format = 'WEBP'
sc.render.image_settings.quality = 94
sc.render.image_settings.color_mode = 'RGBA'
sc.render.filepath = str(Path(out).resolve())
sc.view_settings.look = 'AgX - Medium High Contrast'
sc.world = bpy.data.worlds.new('Skylight')
sc.world.color = (.36, .49, .68)
bpy.ops.object.camera_add(location=(0,-21,15.8))
cam = sc.camera = bpy.context.object
cam.rotation_euler = (Vector((0,0,.7))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 13.35


def light(loc, power, color, size):
    bpy.ops.object.light_add(type='AREA', location=loc)
    ob = bpy.context.object
    ob.rotation_euler = (-ob.location).to_track_quat('-Z','Y').to_euler()
    ob.data.energy, ob.data.color, ob.data.size = power, color, size


light((-7,-4,12), 2700, (1,.86,.69), 4)
light((3,8,6), 1650, (1,.75,.48), 6)
light((6,-5,4), 610, (.54,.72,1), 8)


def material(name, col, metal=0., rough=.72):
    mat = bpy.data.materials.new(name)
    p = mat.node_tree.nodes.get('Principled BSDF').inputs
    p['Base Color'].default_value = (*col,1)
    p['Metallic'].default_value, p['Roughness'].default_value = metal, rough
    return mat


brass = material('Antique brass',(.43,.265,.094),.83,.31)
wood = material('Walnut',(.049,.027,.017),.12,.41)
soil = material('Earth',(.095,.058,.035))
path = material('Gravel',(.39,.246,.127))
water = material('Enamel',(.019,.116,.162),.17,.51)
ground = material('Moss', (.092,.13,.051) if not plain else (.29,.192,.057))
slate = material('Shale',(.21,.174,.117))
straw = material('Seed heads',(.54,.35,.105))
sedge = material('Tufts',(.127,.139,.023))


def mesh(name, vertices, faces, mats, ids=()):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    for mat in mats:
        data.materials.append(mat)
    if ids:
        data.polygons.foreach_set('material_index', ids)
    ob = bpy.data.objects.new(name, data)
    sc.collection.objects.link(ob)
    return ob


def disk(r, z, depth, mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=192,radius=r,depth=depth,location=(0,0,z))
    ob = bpy.context.object
    ob.data.materials.append(mat)
    bevel = ob.modifiers.new('Turned edge','BEVEL')
    bevel.width, bevel.segments = min(depth/4,.033), 3


disk(6.12,-.64,.17,brass)
disk(6.20,-.51,.12,wood)
disk(6.18,-.445,.055,brass)
disk(6.14,-.28,.30,wood)
disk(6.17,-.104,.09,brass)
disk(6.08,-.066,.11,soil)
disk(6.055,-.001,.045,brass)
disk(5.99,.008,.04,soil)
for i in range(144):
    a = tau*i/144
    depth = .17 if i%6 == 0 else .074 if i%3 == 0 else .04
    bpy.ops.mesh.primitive_cube_add(size=1,location=(6.14*cos(a),6.14*sin(a),-.15-depth/2))
    tick = bpy.context.object
    tick.dimensions, tick.rotation_euler.z = (.02,.026,depth),a
    tick.data.materials.append(brass)


def stream(x,y):
    if ford:
        return abs(abs(y-.24*x-.34*sin(x*1.14)) - 1.84) - .51
    if plain:
        return min(hypot(x-3.5,y-1.1)-.96,hypot(x+3.55,1.38*(y+2.5))-1.05)
    return 10


def road(x,y):
    if forest:
        return min(abs(x-.9*sin(.86*y)), .7*abs(y-.54*x+.28*sin(1.4*x))+.10)
    if ford:
        return abs(x-1.65*sin(.82*y))
    if gold:
        if x < .3 and y>1.45 and hypot(x+1.85,y-3.24)<1.69:
            return 1.18
        return min(abs(x+.35*y),abs(y-.36*x))
    return 10


def altitude(x,y):
    r = hypot(x,y)
    roll = .09*sin(x*1.4+y)+.07*cos(y*2-x)+.04*sin(y*3+x*2)+.02*sin(7*x-y*3)
    edge = min(1,max(0,(6-r)*1.3))
    if forest:
        return .06+edge*(.65*exp(-.19*(x*x+(y-1)**2)) + .19 +
                         min(1,road(x,y))*(.28+roll*2))
    if gold:
        return .056+edge*(.08+min(1,max(0,road(x,y)-.23)*2)*
                          (exp(-((r-3.65)**2)*1.2)*1.02+.09+roll))
    bank = min(1,max(-.45,stream(x,y)*2.6))
    return .06+edge*(min(.18,bank*.21)+max(0,bank)*(.12+roll))


# Polar lattice keeps the land flush with the rim. The outer strip shows
# a cut section of the earthen bank instead of extruding each individual tile.
v, faces, ids = [], [], []
N, R = 400, 152
for j in range(R+2):
    for i in range(N):
        a = tau*i/N
        r = 5.99*min(j/R,1)
        x,y = r*cos(a), r*sin(a)
        rise = altitude(x,y)
        v.append((x,y,rise+u(-.017,.017) if j<=R else -.04))
        if not j:
            continue
        k, h = j*N+i, j*N+(i+1)%N
        faces.append((k-N,k,h,h-N))
        ids.append(0 if j>R else 1 if road(x,y)<.245+u(-.04,.04)
                   else 3 if stream(x,y)<.095 or gold and rise>.57 else 2)
mesh('Survey',v,faces,[soil,path,ground,slate],ids)
if ford or plain:
    disk(5.96,.025,.068,water)

# Instance the actual desktop meshes with their own glTF UVs and PBR atlases.
models = {}


def place(name,x,y,span,yaw=0,z=None,aspect=1):
    if name not in models:
        file = (assets/'props'/(name+'.glb') if name.startswith('prop_') else
                assets/'v2'/('v2_'+name+'.glb'))
        bpy.ops.object.select_all(action='DESELECT')
        bpy.ops.import_scene.gltf(filepath=str(file), import_pack_images=False)
        parts = [ob for ob in bpy.context.selected_objects if ob.type=='MESH']
        source = max(parts, key=lambda ob:len(ob.data.vertices))
        if len(parts)>1:  # Bake the windmill rotor in its resting pose.
            bpy.context.view_layer.objects.active = source
            bpy.ops.object.join()
        # Like empire-render/building_atlas.rs: the packed red mask names
        # the team cloth and the green channel stores stone weathering.
        if source.data.materials[0].name.startswith('MAT_BUILDING_ATLAS'):
            for vertex in source.data.color_attributes[0].data:
                mask, grime, _, _ = vertex.color
                vertex.color = (.034,.142,.29,1) if mask>.5 else (grime,grime,grime,1)
        models[name] = (source.data,max(source.dimensions[:2]))
        for ob in list(bpy.context.selected_objects):
            bpy.data.objects.remove(ob,do_unlink=True)
    data,size = models[name]
    ob = bpy.data.objects.new(name,data)
    sc.collection.objects.link(ob)
    ob.location = (x,y,altitude(x,y)-.05 if z is None else z)
    ob.scale = (span/size,span/size,span/size*aspect)
    ob.rotation_euler.z = yaw


if forest:
    place('castle_west_europe',0,.85,3.43,-.38,.61)
    for side in (-1,1):
        place('watch_tower_west_europe',3.7*side,1.95*side,.57,.3,aspect=.89)
        for i in range(16):
            a = i*.23
            x,y=side*(1.59+.42*sin(a)),1.06+1.75*cos(a)
            place('rock',x,y,u(.5,.93),i,altitude(x,y)-.26)

elif ford:
    for side in (-1,1):
        # Bridges join the three shelves; piers sit below the bank crest.
        place('prop_stone_arch_bridge',1.46*side,2.53*side,2.66,1.39,.13)
        place('house_west_europe',3.37*side,.8*side,1.22,.5)
    place('mill_west_europe',-1.49,.12,1.84,-.52,.19)
    place('house_west_europe',1.28,.32,1.14,.62,.19)
    place('watch_tower_west_europe',-.47,4.22,.75,-.52,.13)
elif gold:
    for i in range(80):
        a = tau*i/80
        x,y = 3.7*cos(a),3.7*sin(a)
        if road(x,y)<.76 or hypot(x+1.85,y-3.24)<1.9:
            continue
        place('rock',x,y,u(.87,1.62),a,altitude(x,y)-.77,aspect=u(1,1.6))
    for i in range(24):
        a = i*tau/24
        place('rock',-1.85+cos(a)*1.56,3.24+sin(a)*1.56,1.,a,.13,1.24)
    place('castle_ironforge_guild',-1.85,3.24,2.53,.37,1.13)
    place('mining_camp_ironforge_guild',1.26,.21,1.55,.55,.113)
    for x,y in ((-1.38,.67),(-1.25,-.35),(-.62,-1.31),(.69,1.47)):
        place('gold_mine',x,y,1.24,u(0,tau),.105)
elif plain:
    for x,y,w in ((0,2.2,2.26),(-1.93,1.1,1.58),(1.67,.65,1.54)):
        place('house_steppe_nomad',x,y,w,-.47,altitude(x,y)-.11)
    for x,y in ((.4,-2.12),(2.1,-1.72),(1.32,-3.33),(-.71,-3.26),(-1.46,-1.24)):
        place('wild_horse',x,y,1.12,u(.8,1.87),altitude(x,y)-.056)

# Vegetation islands and the loose stones on the verge.
used = []
for _ in range(560):
    x,y = u(-5.8,5.8),u(-5.8,5.8)
    r = hypot(x,y)
    d = road(x,y)
    if r>5.72 or stream(x,y)<.22 or d<.59:
        continue
    if forest and (max(abs(x),abs(y-.85))<2 or abs(abs(x)-3.7)<.48 and abs(abs(y)-1.95)<.58):
        continue
    if ford and (abs(y)<1.24 or abs(x)<2.9):
        continue
    if gold and r<4.25 or plain and min(hypot(x-4.2,y-1),hypot(x+4,y+1.75),hypot(x+2.8,y-3.4))>1.16:
        continue
    if any(hypot(x-a,y-b)<.54 for a,b in used):
        continue
    used.append((x,y))
    if rng.random()<.17:
        place('rock',x,y,u(.38,.74),u(0,tau))
    else:
        tree = 'pine_tree_lod1' if forest or gold else 'oak_tree_lod1'
        place(tree,x,y,u(.68,1.33),u(0,tau),aspect=u(1.12,1.7))

if ford or plain:
    for _ in range(1140):
        x,y = u(-5.7,5.7),u(-5.7,5.7)
        if hypot(x,y)<5.74 and .01<stream(x,y)<.16 and road(x,y)>.52:
            place('rock',x,y,u(.12,.35),u(0,tau),.036)
v, faces, ids = [], [], []
for _ in range(7800):
    x,y = u(-6,6),u(-6,6)
    if hypot(x,y)>5.91 or stream(x,y)<.06 or road(x,y)<.23:
        continue
    z = altitude(x,y)-.014
    size = u(.035,.13)*(1.42 if plain else 1)
    m = int(rng.random() < (.73 if plain else .18))
    for i in range(4):
        dx,dy = u(-.05,.05),u(-.05,.05)
        k = len(v)
        v.extend(((x+dx,y+dy,z),(x+dx+.021,y+dy+.013,z),
                  (x+dx*2+.03,y+dy*2,z+size*u(.7,1.3))))
        faces.append((k,k+1,k+2))
        ids.append(m)
mesh('Grasses',v,faces,[sedge,straw],ids)
bpy.ops.render.render(write_still=True)
