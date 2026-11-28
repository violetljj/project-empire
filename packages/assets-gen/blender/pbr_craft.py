"""Bake hand-coloured PBR swatches, tangent normals and glTF ORM into a miniature."""

from math import ceil, pi, radians, sqrt, tau
from functools import lru_cache
from pathlib import Path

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
    'gold': (.16,.16,.18,.94,.30), 'gilt_bronze': (.20,.16,.24,.90,.42),
    'cast_iron': (.34,.28,.46,.82,.78), 'armour': (.32,.25,.38,.88,.24),
    'mail': (.12,.12,.38,.82,.92), 'lamellar': (.28,.22,.36,.78,.84),
    'quilt': (.22,.22,.84,0,.70), 'silk': (.18,.18,.52,.04,.34),
    'marble': (.64,.46,.56,.01,.28), 'porphyry': (.58,.44,.48,.02,.32),
    'obsidian': (.36,.32,.22,.12,.40), 'glazed_tile': (.48,.38,.30,.06,.82),
    'fleece': (.20,.20,.91,0,.52), 'berry_skin': (.10,.10,.30,0,.08),
}
SMOOTH = {'bark','leaf','needle','cloth','leather','skin','hair','fur','steel','bronze','rope','armour',
          'fleece','berry_skin','mail','lamellar','quilt','silk','gilt_bronze','cast_iron','porphyry',
          'obsidian','glazed_tile','marble','gold'}
UV_NAME = 'Craft swatches'
GUTTER = 4
MATERIAL_DIR = Path(__file__).resolve().parent.parent / 'textures' / 'materials'
REAL_SWATCH_MAP = {k:k+'.png' for k in (
    'masonry stone granite marble porphyry plaster wood shingle glazed_tile cast_iron steel '
    'gilt_bronze mail lamellar cloth leather thatch bark fur obsidian gold silk').split()}
REAL_SWATCH_MAP.update({alias:REAL_SWATCH_MAP[base] for alias,base in {
    'armour':'steel', 'bronze':'gilt_bronze', 'quilt':'cloth', 'endgrain':'wood', 'rope':'wood',
    'earth':'stone', 'fleece':'fur', 'hair':'fur'}.items()})
LUMA = np.array((.2126,.7152,.0722), dtype=np.float32)
# Ridge and recess roughness. The remaining profiles retain their surface-specific finish.
ROUGHNESS = {kind:pair for names,pair in (
    ('masonry stone granite earth plaster',(.69,.94)), ('glazed_tile',(.24,.78)),
    ('steel armour gold gilt_bronze bronze',(.19,.68)), ('cast_iron mail lamellar',(.31,.74)),
    ('cloth fur hair fleece quilt',(.79,.92))) for kind in names.split()}


@lru_cache(maxsize=len(set(REAL_SWATCH_MAP.values())))
def master_pixels(path):
    # Cache pixels, never Blender IDs (factory reset invalidates those between assets).
    image = bpy.data.images.load(str(path), check_existing=True)
    width,height = image.size
    if not width or not height:
        raise ValueError(f'Empty material image: {path}')
    pixels = np.empty((height,width,image.channels), dtype=np.float32)
    image.pixels.foreach_get(pixels.ravel())
    linear = pixels[:,:,:3]
    # The photographic signal is graded in perceptual space. The resulting neutral
    # albedo is a linear multiplier for Pigment when the finished sRGB atlas is sampled.
    return np.where(linear <= .0031308, 12.92*linear, 1.055*np.maximum(linear,0)**(1/2.4)-.055)


def resize_tile(pixels, size):
    # Integrate full pixel footprints when shrinking; keep texel centres aligned when enlarging.
    for axis in (0,1):
        a = np.swapaxes(pixels,0,axis)
        n = len(a)
        if n == size:
            continue
        if n > size:
            bounds = np.linspace(0,n,size+1)
            idx = bounds.astype(np.intp)
            frac = (bounds-idx).astype(np.float32).reshape((-1,)+(1,)*(a.ndim-1))
            prefix = np.empty((n+1,*a.shape[1:]), dtype=np.float32)
            prefix[0] = 0
            np.cumsum(a,axis=0,out=prefix[1:])
            edges = prefix[idx]+frac*a[np.minimum(idx,n-1)]
            sampled = np.diff(edges,axis=0)*(size/n)
        else:
            centers = (np.arange(size)+.5)*n/size-.5
            idx = np.floor(centers).astype(np.intp)
            frac = (centers-idx).astype(np.float32).reshape((-1,)+(1,)*(a.ndim-1))
            sampled = (1-frac)*a[idx%n]+frac*a[(idx+1)%n]
        pixels = np.swapaxes(sampled,0,axis)
    return pixels


def smooth_field(a, radius):
    for axis in (0,1):
        a = .5*a+.25*(np.roll(a,radius,axis)+np.roll(a,-radius,axis))
    return a


def surface_maps(kind, height, size):
    lo,mid,hi = np.percentile(height,(3,50,97))
    h = np.clip(.5+(height-mid)/max(.10,hi-lo),-.25,1.25).astype(np.float32)
    medium = smooth_field(smooth_field(h,1),2)
    relief = .60*h+.40*medium
    def scharr(axis):
        d = np.roll(relief,-1,axis)-np.roll(relief,1,axis)
        return (10*d+3*(np.roll(d,1,1-axis)+np.roll(d,-1,1-axis)))/32
    # Filter signed slopes, then renormalize: tiny opposite-facing grooves must
    # average to a flat tangent, not shorten the stored normal vector.
    xy = resize_tile(np.stack((scharr(1),scharr(0)),axis=2),size)
    xy *= -SURFACES[kind][4]*height.shape[0]/52
    normal = np.dstack((xy,np.ones((size,size),dtype=np.float32)))
    normal /= np.linalg.norm(normal,axis=2,keepdims=True)
    recess = np.clip(1.9*(.49-h)+1.75*np.maximum(0,smooth_field(medium,4)-h),0,1)
    pit = np.clip(resize_tile(recess,size),0,1)
    _,_,rough,metal,_ = SURFACES[kind]
    peak,trough = ROUGHNESS.get(kind,(max(.16,rough-.075),min(.96,rough+.17)))
    # Metal oxidation and deep inter-link gaps expose a rougher, less conductive surface.
    conductance = (.92-.54*pit) if metal>=.5 else np.full_like(pit,metal)
    return normal*.5+.5, np.dstack((1-.62*pit,peak+(trough-peak)*pit,conductance))


def swatch(kind, size):
    name = REAL_SWATCH_MAP.get(kind)
    if name and (path:=MATERIAL_DIR/name).is_file():
        try:
            rgb = master_pixels(path)
        except (RuntimeError,ValueError,OSError) as exc:
            print(f'[pbr] {path.name}: {exc}; using procedural {kind}',flush=True)
        else:
            luminance = rgb @ LUMA
            normal,orm = surface_maps(kind,luminance,size)
            rgb = resize_tile(rgb,size)
            light = rgb @ LUMA
            spread = max(.12,float(np.percentile(light,95)-np.percentile(light,5)))
            delta = (light-light.mean())/spread
            value = np.clip(.86+np.where(delta<0,.68*delta,.31*delta),.36,1.)
            # Lift the midtones without lifting black mortar or dulling a white edge.
            room = (value-.36)*(1-value)
            value = np.clip(value+(.86-value.mean())*room/max(.001,float(room.mean())),.36,1.)
            chroma = rgb-light[:,:,None]
            chroma -= chroma.mean(axis=(0,1))
            return np.clip(value[:,:,None]+.83*chroma,.32,1.),normal,orm
    return procedural_swatch(kind,size)


def noise(x, y, nx, ny, rng):
    """Periodic, smoothly interpolated value noise at the requested physical frequency."""
    grid = rng.uniform(-1, 1, (ny, nx))
    ix, iy = np.floor(x*nx).astype(int), np.floor(y*ny).astype(int)
    u, v = x*nx-ix, y*ny-iy
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    a = grid[iy%ny, ix%nx]*(1-u) + grid[iy%ny,(ix+1)%nx]*u
    b = grid[(iy+1)%ny, ix%nx]*(1-u) + grid[(iy+1)%ny,(ix+1)%nx]*u
    return a*(1-v) + b*v


def procedural_swatch(kind, size):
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
    elif kind=='mail':
        def links(ux, vy, slant):
            ux, vy = ux % 1 - .5, vy % 1 - .5
            r = np.hypot((ux + slant * vy) * 2.65, vy * 2.15)
            return np.exp(-((r - .73) / .19) ** 2)
        wire = np.maximum(links(x * 8, y * 8, .38), links(x * 8 + .5, y * 8 + .5, -.38))
        h = .48 * wire + .06 * grain
    elif kind=='lamellar':
        row = y * 12
        lx, ly = (x * 12 + .5 * np.floor(row)) % 1 - .5, row % 1
        edge = np.minimum(.5 - np.abs(lx), np.minimum(ly, 1 - ly))
        plate = np.clip(edge * 14, 0, 1)
        stud = np.exp(-((np.abs(lx) - .26) ** 2 + (ly - .76) ** 2) / .005)
        h = .28 * plate * (1 - .62 * ly) + .24 * stud + .05 * grain
    elif kind=='quilt':
        qa, qb = (x + y) * 3.5, (x - y) * 3.5
        seams = np.minimum(np.abs(np.sin(pi * qa)), np.abs(np.sin(pi * qb)))
        cushion = np.tanh(3.2 * seams)
        thread = np.exp(-(seams / .13) ** 2) * (.5 + .5 * np.cos(tau * 14 * x)) ** 2
        h = .22 * cushion + .12 * thread + .04 * grain
    elif kind=='silk':
        u, v = np.sin(tau*(44*x+.06*cloud)), np.sin(tau*(40*y+.06*cloud))
        brocade = np.sin(tau*(6*x+6*y)) * np.sin(tau*(6*x-6*y))
        h = .08*(u+v) + .12*np.maximum(0, brocade) + .03*cloud
    elif kind=='glazed_tile':
        flute = .5 + .5 * np.cos(tau * 8 * x)
        lap = (y * 6) % 1
        h = .34 * flute + .26 * (1 - lap) - .32 * np.exp(-((lap) / .06) ** 2) + .04 * cloud
    elif kind=='porphyry':
        fold = y + .28*x + .14*noise(x,y,4,4,rng)
        fleck = np.maximum(0, noise(x,y,46,46,rng) - .42)
        h = .12*cloud + .18*fleck - .36*np.exp(-(np.sin(tau*fold*2.2)/.14)**2)
    elif kind=='obsidian':
        conch = np.sin(tau*(3.5*np.hypot(x-.5, y-.5) + .25*cloud))
        h = .18*conch + .08*grain
    elif kind=='cast_iron':
        pit = noise(x,y,52,52,rng)
        rivet = np.exp(-((np.hypot((x*4)%1-.5, (y*4)%1-.5))/.11)**2)
        h = .20*cloud + .18*pit + .28*rivet
    elif kind in ('steel','bronze','gold','gilt_bronze'):
        h += .31*noise(x,y,14,12,rng) + .14*grain
        if kind in ('steel','gilt_bronze'):
            # Raised stud and lightly chased border on a brushed field.
            d = np.hypot((x*3)%1-.5,(y*3)%1-.5)
            h += .25*np.exp(-(d/.108)**2) + .045*np.sin(tau*(63*y+warp))
    else:  # Tumbled hide or skin.
        h += .16*grain + .08*noise(x,y,60,53,rng)

    h += .026*speck
    normal,orm = surface_maps(kind,h,size)
    shade = np.clip(.86+.39*(h-h.mean())+.044*cloud,.36,1)
    albedo = np.stack((shade*(1+.014*cloud)-.10*moss,shade-.038*moss,
                       shade*(1-.022*cloud)-.15*moss),axis=2)
    return np.clip(albedo,0,1),normal,orm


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
    # Rigid & smooth characters carry pigment in the original slots. Combine
    # hemisphere AO with subtle miniature top-down lighting and curvature edge lift
    # so armor rims gleam and under-plate crevices read crisply at RTS camera range.
    g = Joinery()
    g.verts = [v.co.copy() for v in mesh.vertices]
    g.faces = [list(p.vertices) for p in mesh.polygons]
    g.materials = ['team' if mesh.materials[p.material_index].name=='MAT_TEAM_COLOR'
                   else mesh.materials[p.material_index].name for p in mesh.polygons]
    colors = {mat.name:(mat,mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value[:])
              for mat in mesh.materials}
    colors['team'] = (None,(1,1,1,1))
    raw = np.asarray(g.occluded_colors(mesh,colors), dtype=np.float32).reshape(-1, 4)
    if len(g.verts) > 0:
        zs = np.array([v.z for v in g.verts], dtype=np.float32)
        z_lo, z_span = float(zs.min()), max(0.05, float(zs.max() - zs.min()))
        # Compute gentle per-vertex curvature (convex edges catch warm top light, crevices darken).
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        curv = np.zeros(len(bm.verts), dtype=np.float32)
        for v in bm.verts:
            if not v.link_edges:
                continue
            avg = Vector((0.0, 0.0, 0.0))
            for e in v.link_edges:
                avg += e.other_vert(v).co
            avg /= len(v.link_edges)
            curv[v.index] = float((v.co - avg).dot(v.normal))
        bm.free()
        scale = float(np.percentile(np.abs(curv), 92)) + 1e-4
        curv = np.clip(curv / scale, -1.0, 1.0)
        loop_idx = 0
        for p in mesh.polygons:
            is_team = mesh.materials[p.material_index].name == 'MAT_TEAM_COLOR'
            for vi in p.vertices:
                h_norm = (zs[vi] - z_lo) / z_span
                # Subtle miniature gradient: grounded boots/plinths -> luminous shoulders/crowns.
                grad = 0.87 + 0.20 * (h_norm ** 0.85)
                edge = 1.0 + (0.07 if is_team else 0.11) * curv[vi]
                raw[loop_idx, :3] = np.clip(raw[loop_idx, :3] * grad * edge, 0.0, 1.0)
                loop_idx += 1
    attr = mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='CORNER')
    attr.data.foreach_set('color', raw.ravel())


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


def finish_pbr(obj, profiles, *, emissive_materials=None, texture_size=None):
    """Assign one profile per polygon. Preserve team slots, bevels and smooth/rigid weights."""
    mesh = obj.data
    profiles = list(profiles)
    emissive_materials = emissive_materials or {}
    kinds = sorted(set(profiles)-{'team','amber'}-emissive_materials.keys())
    mesh.update()
    bake_pigment(mesh)
    name = obj.name
    # M15: upgrade units and standard structures to 1024px PBR atlases, monuments to 2048px.
    size = texture_size if texture_size else (2048 if max(obj.dimensions) > 5.5 else 1024)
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
        elif kind == 'team':
            points = [mesh.vertices[i].co for i in face.vertices]
            coords = face_uv(face, points, 'cloth')
            for loop, pair in zip(face.loop_indices, coords):
                uv.data[loop].uv = pair
    # Blender's tangent solver accepts only triangles and quads. Retain the painted
    # corner UVs, sharp edges and bone weights when tessellating cap polygons.
    if any(len(face.vertices)>4 for face in mesh.polygons):
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
        bm.to_mesh(mesh)
        bm.free()
