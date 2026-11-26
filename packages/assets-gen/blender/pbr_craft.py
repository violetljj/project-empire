"""Bake hand-coloured PBR swatches, tangent normals and glTF ORM into a miniature."""

from math import ceil, pi, radians, sqrt, tau

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from building_craft import Joinery
from common_utils import make_pbr_material


# Physical swatch span in metres, roughness, metallic, relief strength.
SURFACES = {
    'wood': (1.04,.30,.82,0,.75), 'endgrain': (.31,.31,.85,0,.74),
    'bark': (.78,.40,.90,0,1.10), 'rope': (.26,.09,.88,0,.65),
    'leaf': (.44,.32,.84,0,.52), 'needle': (.42,.26,.84,0,.63),
    'granite': (.50,.38,.88,.01,.95), 'stone': (.62,.46,.88,0,.88),
    'masonry': (1.46,1.10,.89,0,1.15), 'earth': (.65,.47,.91,0,.74),
    'plaster': (.86,.74,.90,0,.48), 'thatch': (.64,.41,.90,0,.88),
    'shingle': (.65,.53,.83,0,.95), 'cloth': (.24,.22,.85,0,.54),
    'leather': (.27,.23,.69,0,.55), 'skin': (.22,.18,.69,0,.22),
    'fur': (.32,.19,.81,0,.28), 'hair': (.29,.19,.79,0,.52),
    'steel': (.23,.19,.25,.92,.60), 'bronze': (.22,.17,.29,.88,.65),
    'gold': (.16,.16,.18,.94,.30),
    'armour': (.32,.25,.45,.85,.16),
    'marble': (.64,.46,.64,.01,.28),
    'fleece': (.20,.20,.91,0,.52), 'berry_skin': (.10,.10,.30,0,.08),
}
SMOOTH = {'bark','leaf','needle','cloth','leather','skin','hair','fur','steel','bronze','rope','armour',
          'fleece','berry_skin'}
UV_NAME = 'Craft swatches'
GUTTER = 4


def noise(x, y, nx, ny, rng):
    """Periodic, smoothly interpolated value noise at the requested physical frequency."""
    grid = rng.uniform(-1, 1, (ny, nx))
    ix, iy = np.floor(x*nx).astype(int), np.floor(y*ny).astype(int)
    u, v = x*nx-ix, y*ny-iy
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    a = grid[iy%ny, ix%nx]*(1-u) + grid[iy%ny,(ix+1)%nx]*u
    b = grid[(iy+1)%ny, ix%nx]*(1-u) + grid[(iy+1)%ny,(ix+1)%nx]*u
    return a*(1-v) + b*v


def swatch(kind, size):
    rng = np.random.default_rng(804 + list(SURFACES).index(kind))
    y, x = (np.indices((size,size))+.5)/size
    cloud = noise(x,y,6,5,rng)
    grain = noise(x,y,38,32,rng)
    speck = rng.uniform(-1,1,(size,size))
    warp = .048*noise(x,y,4,3,rng)
    h = .13*cloud + .06*grain
    moss = np.zeros_like(h)
    if kind in ('wood','bark','endgrain'):
        phase = y + .043*np.sin(tau*x + 3*y) + warp
        if kind == 'endgrain':
            phase = np.hypot((x-.43)*1.06,y-.58) + .026*cloud
        grooves = np.abs(np.sin(pi*phase*(10 if kind=='bark' else 14)))
        h += .16*grooves - .56*np.exp(-(grooves/.24)**2)
        h += .08*noise(x,y,10,58,rng)
        if kind == 'bark':
            h += .22*noise(x+warp,y,7,20,rng)
            moss = np.clip((cloud-.19)*1.32,0,.75)
    elif kind in ('masonry','shingle'):
        rows = 5 if kind=='masonry' else 6
        fx = ((x + .014*cloud)*4 + .5*np.floor(y*rows))%1
        fy = ((y + .007*grain)*rows)%1
        joint = np.minimum(np.minimum(fx,1-fx), np.minimum(fy,1-fy))
        h += .28*np.tanh(joint*22-1.4) + .16*cloud + .07*grain
        if kind == 'shingle':
            h += .30*(1-fy) + .07*np.sin(tau*(32*x+warp))
        moss = np.clip((.17-joint)*3.5,0,.44)*np.clip(.5+cloud,0,1)
    elif kind=='marble':
        fold = y + .34*x + .13*noise(x,y,3,4,rng) + .023*grain
        vein = np.exp(-(np.sin(tau*fold*2.1)/.13)**2)
        h = .18*cloud + .13*grain - .68*vein
    elif kind in ('granite','stone','earth','plaster'):
        h += .22*grain + .12*noise(x,y,74,57,rng)
        if kind=='granite':
            seam = np.sin(tau*(3*y+.47*x+.36*cloud))
            h += .22*cloud - .35*np.exp(-(seam/.16)**2)
        if kind=='stone':
            h += .11*np.sin(tau*(19*x+5*y)+3*cloud)*np.maximum(0,cloud+.18)
    elif kind in ('leaf','needle'):
        if kind=='leaf':
            # Overlapping pointed laminae, each with a directional rib and paler tip.
            row = np.floor(y*8)
            lx, ly = (x*7+row*.5+.16*cloud)%1-.5, (y*8)%1-.5
            blade = np.clip(1-2.7*np.abs(lx+.24*ly)-1.75*np.abs(ly),0,1)
            h += .54*blade + .13*np.exp(-((lx+.24*ly)/.034)**2)*blade - .10
        else:
            midrib = np.abs((y*4)%1-.5)
            fans = np.sin(tau*(18*x+3.8*midrib+warp))
            h += .21*fans*(1-.8*midrib) + .21*np.exp(-(midrib/.055)**2)
    elif kind=='fleece':
        # Uneven rows of curled locks. Each ridge curls around its own tuft
        # and fades where it disappears under the next row.
        v = 7*y+.15*cloud
        u = 7*x+.5*(np.floor(v)%2)+.13*grain
        a, b = u%1-.5, v%1-.5
        r = np.hypot(a,b)
        phase = 3.7*r-np.arctan2(b,a)/tau
        curl = np.exp(-((np.sin(pi*phase))/.38)**2)
        h = .07*cloud + .06*grain + .30*curl*np.clip((.55-r)*5,0,1)
    elif kind=='fur':
        # Short coat breaks the highlight softly. Broken fine strokes leave the
        # chest and flank volumes readable at the gameplay camera distance.
        nap = noise(x+warp,y,13,72,rng)
        tips = np.sin(tau*(47*y+2*x+.48*cloud)) * np.maximum(0,grain)
        h = .060*cloud + .050*nap + .036*tips
    elif kind in ('thatch','rope','hair'):
        phase = (y*30+2*x+.7*cloud) if kind!='rope' else (x*13+y*3+.19*cloud)
        h += .20*np.sin(tau*phase) + .16*noise(x+warp,y,9,54,rng)
        if kind=='thatch':
            h -= .28*np.exp(-(((x+.08*cloud)% .33)/.027)**2)
    elif kind=='cloth':
        u, v = np.sin(tau*(31*x+.10*cloud)), np.sin(tau*(28*y+.09*cloud))
        h += .17*(u+v) + .11*u*v
    elif kind=='armour':
        # Broad satin highlights keep small curved plates legible at RTS scale.
        h = .09*cloud + .025*grain + .018*np.sin(tau*(41*y+.2*cloud))
    elif kind in ('steel','bronze','gold'):
        h += .31*noise(x,y,14,12,rng) + .14*grain
        if kind=='steel':
            # Raised stud and lightly chased border on a brushed field.
            d = np.hypot((x*3)%1-.5,(y*3)%1-.5)
            h += .25*np.exp(-(d/.108)**2) + .045*np.sin(tau*(63*y+warp))
    else:  # Tumbled hide or skin.
        h += .16*grain + .08*noise(x,y,60,53,rng)

    h += .026*speck
    _, _, rough, metallic, relief = SURFACES[kind]
    dy, dx = np.gradient(h)
    slope = relief*size/30
    normal = np.stack((-dx*slope,-dy*slope,np.ones_like(h)),axis=2)
    normal /= np.linalg.norm(normal,axis=2,keepdims=True)
    shade = np.clip(.905+.23*h+.044*cloud,.60,1)
    albedo = np.stack((shade*(1+.014*cloud)-.10*moss,shade-.038*moss,
                       shade*(1-.022*cloud)-.15*moss),axis=2)
    cavity = np.clip(.97+.15*h,.80,1)
    # Quantized glTF G/B samples give a true .94/.18 gold interior across the facets.
    gloss = np.full_like(h,rough) if kind=='gold' else np.clip(rough+.037*cloud-.025*h,.18,.94)
    orm = np.stack((cavity,gloss,np.full_like(h,metallic)),axis=2)
    return albedo, normal*.5+.5, orm


def atlas_images(name, kinds, size):
    cols = ceil(sqrt(len(kinds)))
    cell = size//cols
    interior = cell-2*GUTTER
    sheets = [np.ones((size,size,4),dtype=np.float32) for _ in range(3)]
    for index, kind in enumerate(kinds):
        x, y = index%cols*cell, index//cols*cell
        for sheet, rgb in zip(sheets,swatch(kind,interior)):
            sheet[y:y+cell,x:x+cell,:3] = np.pad(np.clip(rgb,0,1),
                ((GUTTER,GUTTER),(GUTTER,GUTTER),(0,0)),mode='edge')
    images = []
    for role, pixels in zip(('Albedo','Normal','ORM'),sheets):
        image = bpy.data.images.new(name+' '+role,width=size,height=size,alpha=False,is_data=role!='Albedo')
        image.colorspace_settings.name = 'sRGB' if role=='Albedo' else 'Non-Color'
        image.pixels.foreach_set(pixels.ravel())
        image.pack()
        images.append(image)
    return images, cols, cell


def painted_material(name, images):
    mat = make_pbr_material(name,(1,1,1,1))
    tree = mat.node_tree
    nodes, link = tree.nodes, tree.links.new
    shader = nodes['Principled BSDF']
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = UV_NAME
    maps = []
    for image in images:
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = image
        link(uv.outputs['UV'],tex.inputs['Vector'])
        maps.append(tex.outputs['Color'])
    pigment = nodes.new('ShaderNodeVertexColor')
    pigment.layer_name = 'Pigment'
    tint = nodes.new('ShaderNodeMixRGB')
    tint.blend_type = 'MULTIPLY'
    tint.inputs[0].default_value = 1
    link(maps[0],tint.inputs[1])
    link(pigment.outputs['Color'],tint.inputs[2])
    link(tint.outputs[0],shader.inputs['Base Color'])
    normal = nodes.new('ShaderNodeNormalMap')
    normal.uv_map = UV_NAME
    link(maps[1],normal.inputs['Color'])
    link(normal.outputs['Normal'],shader.inputs['Normal'])
    channels = nodes.new('ShaderNodeSeparateColor')
    link(maps[2],channels.inputs[0])
    link(channels.outputs['Green'],shader.inputs['Roughness'])
    link(channels.outputs['Blue'],shader.inputs['Metallic'])
    group = bpy.data.node_groups.get('glTF Material Output')
    if group is None:
        group = bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
        group.interface.new_socket(name='Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    occlusion = nodes.new('ShaderNodeGroup')
    occlusion.node_tree = group
    link(channels.outputs['Red'],occlusion.inputs['Occlusion'])
    return mat


def bake_pigment(mesh):
    if mesh.color_attributes.get('Pigment'):
        return
    # Rigid characters carry pigment in the original slots. Reuse the same
    # hemisphere bake as scenery before replacing the slots with the PBR atlas.
    g = Joinery()
    g.verts = [v.co.copy() for v in mesh.vertices]
    g.faces = [list(p.vertices) for p in mesh.polygons]
    g.materials = ['team' if mesh.materials[p.material_index].name=='MAT_TEAM_COLOR'
                   else mesh.materials[p.material_index].name for p in mesh.polygons]
    colors = {mat.name:(mat,mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value[:])
              for mat in mesh.materials}
    colors['team'] = (None,(1,1,1,1))
    attr = mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='CORNER')
    attr.data.foreach_set('color',g.occluded_colors(mesh,colors))


def face_uv(face, points, kind):
    n = face.normal
    if kind in ('masonry','shingle','granite','stone','plaster') and abs(n.z)<.8:
        u = Vector((n.y,-n.x,0)).normalized()
    else:
        u = max((b-a for a,b in zip(points,points[1:]+points[:1])),key=lambda e:e.length_squared)
        u = (u-n*u.dot(n)).normalized()
    if u[max(range(3),key=lambda k:abs(u[k]))]<0:
        u.negate()
    v = n.cross(u)
    if v.z<0:
        v.negate()
    xy = np.asarray([(p.dot(u),p.dot(v)) for p in points])
    scale = np.maximum(SURFACES[kind][:2],np.ptp(xy,axis=0)*1.015)
    xy /= scale
    # Adjacent faces keep the same phase unless they straddle a swatch border.
    xy -= np.floor(np.min(xy,axis=0))
    return xy - np.maximum(0.,xy.max(axis=0)-1.)


def finish_pbr(obj, profiles, *, emissive_materials=None):
    """Assign one profile per polygon. Preserve team slots, bevels and rigid weights."""
    mesh = obj.data
    profiles = list(profiles)
    emissive_materials = emissive_materials or {}
    kinds = sorted(set(profiles)-{'team','amber'}-emissive_materials.keys())
    mesh.update()
    bake_pigment(mesh)
    name = obj.name
    size = 1024 if max(obj.dimensions)>3 else 512
    images, cols, cell = atlas_images(name,kinds,size)
    materials = [painted_material('PBR '+name,images)]
    slots = dict.fromkeys(kinds,0)
    if 'team' in profiles:
        slots['team'] = len(materials)
        materials.append(mesh.materials['MAT_TEAM_COLOR'])
    if 'amber' in profiles:
        slots['amber'] = len(materials)
        materials.append(make_pbr_material('MAT_AMBER_WINDOW',(.83,.45,.13,1),roughness=.39,
            emission_color=(1,.72,.32,1),emission_strength=1.65))
    for kind,material in emissive_materials.items():
        if kind in profiles:
            slots[kind]=len(materials)
            materials.append(material)
    mesh.materials.clear()
    for mat in materials:
        mesh.materials.append(mat)
    uv = mesh.uv_layers.new(name=UV_NAME)
    uv.active_render = True
    offsets = {k:np.array([i%cols*cell,i//cols*cell])+GUTTER+.5 for i,k in enumerate(kinds)}
    mesh.set_sharp_from_angle(angle=radians(54))
    for face,kind in zip(mesh.polygons,profiles,strict=True):
        face.material_index = slots[kind]
        face.use_smooth = kind in SMOOTH or (kind=='team' and len(obj.vertex_groups)>0)
        if kind in offsets:
            points = [mesh.vertices[i].co for i in face.vertices]
            coords = (offsets[kind] + face_uv(face,points,kind)*(cell-2*GUTTER-1))/size
            for loop,pair in zip(face.loop_indices,coords):
                uv.data[loop].uv = pair
    # Blender's tangent solver accepts only triangles and quads. Retain the painted
    # corner UVs, sharp edges and bone weights when tessellating cap polygons.
    if any(len(face.vertices)>4 for face in mesh.polygons):
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
        bm.to_mesh(mesh)
        bm.free()
