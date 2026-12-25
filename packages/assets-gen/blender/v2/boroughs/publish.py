"""Eight boroughs / Blender 5.3, from project root:

blender -b -t 4 --factory-startup --python-exit-code 1 -P packages/assets-gen/blender/v2/boroughs/publish.py -- v2_market_east_asia
pnpm assets:build --only v2_market_east_asia --skip-previews

Only the named atlas sources are published. --out <dir> for an isolated proof.
--ao-rays 100 refines the offline bake without adding runtime samples.
"""
import argparse
from hashlib import sha256
import importlib
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
from book import Kit
from botany import HERBS
from civic_register import services
from pigments import maps
from forecourt import footing
from course_uv import register
from stone_edges import weather_edges
from wildings import settle

STYLES = ['west_europe', 'steppe_nomad', 'east_asia', 'desert_oasis',
          'nordic_viking', 'meso_sun', 'byzantine_med', 'ironforge_guild']
WORKS = {'west_europe': 'iron', 'steppe_nomad': 'felt', 'east_asia': 'sun', 'desert_oasis': 'silk',
         'nordic_viking': 'felt', 'meso_sun': 'sun', 'byzantine_med': 'silk', 'ironforge_guild': 'iron'}
SIZES = {'house': 2, 'market': 3, 'town_center': 4, 'lumber_camp': 2, 'mining_camp': 2,
         'barracks': 3, 'granary': 2, 'farm': 3, 'mill': 2, 'steppe_pasture': 2,
         'steppe_slaughter_site': 2, 'outpost': 1, 'watch_tower': 1,
         'keep_tower': 2, 'stone_bastion': 3, 'theodosian_bastion': 3, 'castle': 5,
         'archery_range': 3, 'blacksmith': 3, 'siege_workshop': 3,
         'stable': 3, 'arsenal': 3, 'war_camp': 2, 'university': 3, 'dock': 3, 'harbor_fort': 2,
         'treasury_vault': 3, 'monastery': 3, 'guild_hall': 3, 'wonder': 7, 'sun_pyramid': 3,
         'palisade_wall': 1, 'palisade_gate': 1, 'stone_wall': 1, 'stone_gate': 1}
CURTAINS = {'palisade_wall': 'picket_defenses', 'palisade_gate': 'picket_defenses',
            'stone_wall': 'rampart_stone', 'stone_gate': 'rampart_stone'}
YARDS = {'archery_range': 'range_yards', 'blacksmith': 'smith_forges',
         'siege_workshop': 'siege_yards', 'stable': 'stable_courts',
         'arsenal': 'arsenal_works', 'war_camp': 'camp_standards',
         'university': 'college_courts', 'dock': 'dock_ports', 'harbor_fort': 'harbor_batteries',
         'treasury_vault': 'vault_treasuries', 'monastery': 'abbey_cloisters', 'guild_hall': 'guild_halls'}
WONDERS = {'east_asia': 'wonder_orbits', 'meso_sun': 'wonder_orbits',
           'steppe_nomad': 'wonder_felt',
           'desert_oasis': 'summit_mirrors', 'byzantine_med': 'summit_mirrors',
           'nordic_viking': 'marvel_crowns', 'ironforge_guild': 'marvel_crowns'}


# Ground lots are a production constraint. Only the part above a person's head
# can project, and only on a plot whose eaves the renderer knows how to tuck.
CLEARANCE, PROJECTION = 1.60, .32
MANIFEST = HERE.parent/'authoring/building-atlases/manifest.json'
LOTS = {m['id']: tuple(m['footprintTiles']) for m in json.loads(MANIFEST.read_bytes())}
LIMITS = json.loads((HERE.parents[2]/'desktop-building-limits.json').read_bytes())


NEIGHBOURS = ('v4', 'tier1b', 'tier1c', 'tier1d', 'tier3b', 'tier3c', 'tier3d')
LANES = ('v5', 'v6', 'tier1e', 'tier1f', 'tier3e', 'tier3f')


def identifiers():
    for style in STYLES:
        for role in services(style):
            yield f'v2_{role}_{style}', (style, role, '')
        if style == 'meso_sun':
            for suffix in ('', '_stage1', '_stage2', '_stage3', '_stage4'):
                yield f'v2_sun_pyramid_{style}{suffix}', (style, 'sun_pyramid', suffix.lstrip('_'))
        if style == 'ironforge_guild':
            for suffix in ('', '_cold'):
                yield f'v2_bellows_foundry_{style}{suffix}', (style, 'bellows_foundry', suffix.lstrip('_'))
        if style in WONDERS:
            yield f'v2_wonder_{style}', (style, 'wonder', '')
        for role in CURTAINS:
            # Both cultures can raise a gate but not a run of stone wall.
            if role == 'stone_wall' and style in ('steppe_nomad', 'nordic_viking'):
                continue
            yield f'v2_{role}_{style}', (style, role, '')
        # Keep the two original slice watch towers: their footprints come from
        # the frozen base manifest. The khanate cannot build a fortified keep.
        for role in ('outpost', 'watch_tower', 'keep_tower', 'stone_bastion', 'theodosian_bastion', 'castle'):
            if role == 'keep_tower' and style == 'steppe_nomad':
                continue
            if role == 'theodosian_bastion' and style != 'byzantine_med':
                continue
            yield f'v2_{role}_{style}', (style, role, '')
        for role in YARDS:
            # The four western workshops already have hand-built patina lots.
            if style == 'west_europe' and role in ('archery_range', 'blacksmith', 'siege_workshop', 'stable'):
                continue
            if style == 'meso_sun' and role == 'stable':
                continue
            yield f'v2_{role}_{style}', (style, role, '')
        yield f'v2_market_{style}_through', (style, 'market', 'through')
        for role in ('lumber_camp', 'mining_camp'):
            for variant in (('', 'v2') if role == 'lumber_camp' else ('',)):
                tail = '_'+variant if variant else ''
                yield f'v2_{role}_{style}{tail}', (style, role, variant)
        if style == 'west_europe':
            # Leave the two existing modular market halls available to older plots.
            yield 'v2_barracks_west_europe', (style, 'barracks', '')
            yield 'v2_market_west_europe_arcade', (style, 'market', '')
            continue
        for role in ('barracks', 'granary'):
            yield f'v2_{role}_{style}', (style, role, '')
        food = ('steppe_pasture', 'steppe_slaughter_site') if style == 'steppe_nomad' else ('farm', 'mill')
        for role in food:
            yield f'v2_{role}_{style}', (style, role, '')
        for role in ('house', 'market', 'town_center'):
            variants = ['']
            if role == 'town_center':
                variants = ['dark', 'feudal', 'castle']
            if role == 'house':
                variants += ['tier1', 'tier3']
                variants += ['v2', 'v3']
                variants.extend(NEIGHBOURS)
                variants.extend(LANES)
            for variant in variants:
                tail = '_'+variant if variant else ''
                yield f'v2_{role}_{style}{tail}', (style, role, variant)


def ao(verts, normals, centers, faces, flags, rays):
    """Local shadows only. Cost at runtime: a grey factor on existing vertices."""
    from mathutils.bvhtree import BVHTree

    bvh = BVHTree.FromPolygons(verts.tolist(), faces.tolist(), all_triangles=True)
    # Bring footprint samples just inside their own face to avoid cracks at butt joints.
    start = verts*.946+centers*.054+normals*.0065
    light = np.ones(len(verts))
    # Preserve the original 25-ray exposure, including at higher precision.
    weight = .095 * (25 / rays)
    for i in range(rays):
        z = (i+.5)*2./rays-1.
        xy = math.sqrt(1.-z*z)
        ray = (xy*math.cos(i*2.39996), xy*math.sin(i*2.39996), z)
        for j in np.flatnonzero((normals @ ray > .18) & ~flags):
            hit = bvh.ray_cast(start[j], ray, .46)[-1]
            if hit is not None:
                light[j] -= weight*(1-hit/.46)
    dirt = np.exp(-np.maximum(0., verts[:, 2]-.07)*7.7)
    # The light floor is deliberately short range; sunlight is evaluated live.
    return np.where(flags, 1., np.clip(light-.34*dirt, .17, 1.))


def ground(v, triangles, half, canopy):
    if not canopy:
        return
    # A diagonal from a high beam to a low footing can cut a street even if
    # both endpoints pass. Test the whole section at walking height.
    a = v[triangles].reshape(-1, 3)
    b = v[np.roll(triangles, 1, axis=1)].reshape(-1, 3)
    cross = (a[:, 2] < CLEARANCE) != (b[:, 2] < CLEARANCE)
    lo = a[cross]
    delta = b[cross]-lo
    cuts = lo[:, :2]+delta[:, :2]*((CLEARANCE-lo[:, 2])/delta[:, 2])[:, None]
    feet = np.vstack([v[v[:, 2] <= CLEARANCE, :2], cuts])
    if (np.abs(feet) > half+.0001).any():
        raise ValueError(('street blocked', feet.min(0), feet.max(0)))


def streams(k, side, centres, dims, canopy, rays):
    import bpy

    v = np.asarray(k.verts, dtype=float)
    half = np.asarray(side)*.5
    limit = half+(PROJECTION if canopy else .006)
    if not np.isfinite(v).all() or np.min(v[:, 2]) < -.06 or (np.abs(v[:, :2]) > limit).any():
        raise ValueError(('off lot', v.min(0), v.max(0)))
    if 'team' not in k.mats:
        raise ValueError('Missing team material')
    # The ground rim, not a projecting eave or stray stake, owns the plot bounds.
    if not canopy:
        v[:, :2] = np.clip(v[:, :2], -half, half)
    v[:, 2] -= np.min(v[:, 2])
    shape = bpy.data.meshes.new("Borough")
    try:
        shape.from_pydata(v.tolist(), [], k.faces)
        shape.update()
        shape.calc_loop_triangles()
        # The uncut shell can have more than 65535 corners. Narrow only the
        # packed result, after the exterior pass has remapped its indices.
        triangles = np.array([tri.loops[:] for tri in shape.loop_triangles], dtype=np.int32)
        normals = np.array([poly.normal[:] for poly in shape.polygons], dtype=float)
        origins = np.array([poly.center[:] for poly in shape.polygons], dtype=float)
        if len(shape.loops) != len(v):
            raise ValueError('Expect per-loop vertices')
    finally:
        bpy.data.meshes.remove(shape)
    ground(v, triangles, half, canopy)
    bad = np.flatnonzero(np.linalg.norm(normals, axis=1) < .99)
    if len(bad):
        idx = bad[0]
        raise ValueError(('collapsed face', idx, k.mats[idx], v[list(k.faces[idx])]))
    face = np.repeat(np.arange(len(k.faces)), [len(f) for f in k.faces])
    rng = np.random.default_rng(937)
    uv, shading, axis, hand, vegetation = register(k, v, face, normals, centres, dims, origins, side, rng)
    flags = (np.array(k.mats) == 'team')[face]
    weather = ao(v, normals[face], origins[face], triangles, flags, rays)
    # A band of wind-blown dust gathers under courses and fades with
    # height. Broad, continuous wear instead of patchwork on each facet.
    x, y, z = v.T
    splash = np.exp(-np.maximum(z-.055, 0.)*4.65)
    damp = .5+.27*np.sin(8.32*x+5.7*y)+.23*np.cos(15.2*y-5.41*x)
    weather *= (1.-.2*splash*damp)*rng.uniform(.923, .989, len(k.faces))[face]
    # A quad is not a solid wall. Keep occlusion at the roots rather than
    # shading every head as if it were under a thatched roof.
    weather[vegetation] = np.tile([.61,.61,.96,.96,.96,.96,.61,.61],int(vegetation.sum())//8)
    colour = np.ones((len(v), 4))
    colour[:, :3] = np.where(flags, 1., weather)[:, None]
    if vegetation.any():
        # A shared, low-frequency wave of ripe ochre and the cool green of
        # the shaded side; no uniform, intensely yellow pigment across the lot.
        x,y,_ = v[vegetation].T
        wave = (.58*np.cos(5.07*x+2.67*y)+.42*np.sin(3.75*x-5.52*y))
        colour[vegetation,:3] *= np.column_stack((.83-.16*wave,.84-.031*wave,.75+.045*wave))
    mask = np.full((len(v), 4), 255, dtype='u1')
    mask[:, 0] = flags*255

    def gltf(a):
        return a[:, [0, 2, 1]]*(1, 1, -1)

    tangent = np.column_stack((gltf(axis), hand))
    return gltf(v), gltf(shading), tangent, uv, colour, mask, triangles


def encode(name, maps_png, pos, normal, tangent, uv, colour, mask, tris, drive=None, canopy=None, cutout=False):
    import bpy

    blob, views, accessors = bytearray(), [], []

    def store(data):
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(data)))
        blob.extend(data)
        blob.extend(bytes(-len(data) % 4))
        return len(views)-1

    def put(values, dtype='<f4', **other):
        a = values.astype(dtype)
        desc = dict(bufferView=store(a.tobytes()), count=len(a),
                    componentType={'<u2':5123, '<u4':5125, '<f4':5126, 'u1':5121}[dtype],
                    type='SCALAR' if a.ndim == 1 else 'VEC'+str(a.shape[1]))
        accessors.append(dict(desc, **other))
        return len(accessors)-1

    # Split a rigid mill drive at its bearing. Its vertices are consecutive;
    # UVs, materials and wear are shared with the fixed timbers. No skinning.
    meshes, nodes, independent = [], [], []

    def part(node, take, pick, start=0, pivot=None):
        xyz = pos[take] if pivot is None else pos[take]-pivot
        tri = tris[pick]-start
        if tri.min() < 0 or tri.max() >= len(xyz):
            raise ValueError(('index range', node, len(xyz), tri.min(), tri.max()))
        attrs = dict(POSITION=put(xyz, min=xyz.min(0).tolist(), max=xyz.max(0).tolist()),
                     NORMAL=put(normal[take]), TANGENT=put(tangent[take]), TEXCOORD_0=put(uv[take]), TEXCOORD_1=put(uv[take]),
                     COLOR_1=put(colour[take]), COLOR_0=put(mask[take], 'u1', normalized=True))
        prim = dict(attributes=attrs, material=0, indices=put(tri.reshape(-1), '<u2' if tri.max() < 65535 else '<u4'),
                    extras=dict(empireFrontVertices=len(xyz), empireFrontTriangles=len(tri),
                                empireTeamColorAttribute='COLOR_0.r'))
        nodes.append(dict(name=node, mesh=len(meshes)))
        meshes.append(dict(name=node if pivot else name, primitives=[prim]))

    if drive:
        first, child, (x, y, z) = drive
        fixed = tris[:, 0] < first
        if not ((tris < first) == fixed[:, None]).all():
            raise ValueError('Rotor shares vertices with the mill')
        part(name+'__fitted', slice(first), fixed)
        nodes[0]['children'] = [1]
        pivot = [x, z, -y]
        part(child, slice(first, None), ~fixed, first, pivot)
        nodes[1]['translation'] = pivot
        independent.append(child)
    else:
        part(name+'__fitted', slice(None), slice(None))
    images = [dict(bufferView=store(png), mimeType='image/png', name='Borough '+title)
              for png, title in zip(maps_png, ('Dyes', 'Relief', 'Chalk and metal', 'Embers'))]
    material = dict(name='MAT_BUILDING_ATLAS', doubleSided=False, normalTexture=dict(index=1),
                    pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=2)),
                    occlusionTexture=dict(index=2, texCoord=1))
    if cutout:
        material.update(alphaMode='MASK', alphaCutoff=.5)
    audit = dict(sourceSha256=sha256(blob).hexdigest(), frontTriangles=len(tris),
                 sourcePrimitives=len(meshes), independentNodes=independent)
    if canopy:
        audit['canopy'] = dict(clearance=CLEARANCE, projection=PROJECTION, footprintTiles=canopy)
    doc = dict(asset=dict(generator='Boroughs / Blender '+bpy.app.version_string, version='2.0',
                          extras=dict(empireBuildingAtlas=audit)), scene=0, scenes=[dict(nodes=[0])],
               nodes=nodes, meshes=meshes,
               images=images, textures=[dict(sampler=0, source=i) for i in range(len(images))],
               samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)], materials=[material],
               buffers=[dict(byteLength=len(blob))], bufferViews=views, accessors=accessors)
    if len(images) == 4:
        ext = 'KHR_materials_emissive_strength'
        material.update(emissiveTexture=dict(index=3), emissiveFactor=[1., .1473, .01],
                        extensions={ext: dict(emissiveStrength=3.5)})
        doc['extensionsUsed'] = [ext]
    data = json.dumps(doc, separators=(',', ':')).encode()
    data += b' '*(-len(data) % 4)
    return (struct.pack('<4sIIII', b'glTF', 2, 28+len(data)+len(blob), len(data), 0x4E4F534A)+
            data+struct.pack('<I4s', len(blob), b'BIN\x00')+blob)


def layout(name, style, role, variant, dressing=None):
    """Build a surveyable kit before triangulation, baking and atlas packing."""
    k = Kit()
    side = LOTS.get(name) or (SIZES[role],)*2
    canopy = side if side[0] != side[1] else None
    drive = court = None
    if variant == 'through':
        group = {'steppe_nomad':'silk','byzantine_med':'silk',
                 'desert_oasis':'sun','meso_sun':'sun',
                 'nordic_viking':'north','ironforge_guild':'north'}.get(style,'bells')
        importlib.import_module('cross_'+group).build(k, style)
        # Reserve the entire shadow of the market. Never cap the middle with
        # a square plinth: the existing road has to flow right through it.
        for sign in (-1,1):
            k.box((1.5*sign,0,.0185),(1.,3.,.037),'sill')
            for i, tone in enumerate(('sill','stone','quarry','sill','quarry')):
                k.box((1.50*sign,-1.36+.683*i,.038),
                      (.956,.251,.018+.006*math.sin(i*2.)),tone)
    elif role == 'house' and variant in NEIGHBOURS:
        importlib.import_module('neighbours_'+style).build(k, variant)
    elif role == 'house' and variant in LANES:
        importlib.import_module('lanes_'+style).build(k, variant)
    elif role == 'bellows_foundry':
        import furnace_yards
        furnace_yards.build(k, style, role, variant)
    elif module := services(style).get(role):
        importlib.import_module(module).build(k, style, role)
    elif role in CURTAINS:
        # Unit bays meet flush along X. A single unbroken sill, not an island
        # with a separate front path or stones under each metre of a wall.
        k.box((0, 0, .011), (1., 1., .022), 'loam' if role.startswith('palisade') else 'sill')
        importlib.import_module(CURTAINS[role]).build(k, style, role)
    elif role == 'castle':
        module = 'citadel_crowns' if style in ('west_europe', 'nordic_viking', 'steppe_nomad',
                                               'ironforge_guild') else 'fortress_crowns'
        importlib.import_module(module).build(k, style)
    elif role == 'wonder':
        importlib.import_module(WONDERS[style]).build(k, style)
    elif role in YARDS:
        importlib.import_module(YARDS[role]).build(k, style)
    elif role in ('outpost', 'watch_tower'):
        import watch_frontier
        watch_frontier.build(k, style, role)
    elif role == 'keep_tower':
        import keep_arrow
        keep_arrow.build(k, style)
    elif role in ('stone_bastion', 'theodosian_bastion'):
        import bastion_forts
        bastion_forts.build(k, style, role)
    elif role in ('lumber_camp', 'mining_camp'):
        importlib.import_module('works_'+WORKS[style]).build(k, style, role, variant)
    elif role in ('barracks', 'granary'):
        module = 'chapter' if style == 'west_europe' else 'grain_'+WORKS[style]
        importlib.import_module(module).build(k, style, role)
    elif role == 'mill':
        group = {'nordic_viking': 'north', 'ironforge_guild': 'north'}.get(style, WORKS[style])
        court = footing(k, name, style, side, role)
        drive = importlib.import_module('wheels_'+group).build(k, style)
    elif role in ('farm', 'steppe_pasture', 'steppe_slaughter_site'):
        import acres
        acres.build(k, style, role)
    else:
        importlib.import_module(style).build(k, role, variant)
    # The court of the great tent has its own irregular stepped stone plinth.
    tent = role == 'wonder' and style == 'steppe_nomad'
    if role not in ('mill', 'dock', 'field_stakes') and role not in CURTAINS and variant != 'through' and not tent:
        court = footing(k, name, style, side, role)
    limit = LIMITS['byRole'].get(role, LIMITS['default'])
    shell = role in ('castle', 'wonder') and style not in ('west_europe', 'steppe_nomad')
    # Keep the old automatic dressing density reproducible. This is not a
    # ceiling on authored solids: only the visible exterior goes to the GPU.
    if dressing is None:
        dressing = 26000 if shell else limit
    settle(k, court, max(0, dressing-k.tris()))
    if style == 'west_europe' and role in ('market','barracks'):
        from guild_canvas import solid_cores
        cores = solid_cores(k)
    else:
        cores = None
    if not drive and role not in CURTAINS and role != 'field_stakes' and variant != 'through':
        extras = min(1560, k.tris()//3) if k.pots else min(1160, k.tris()//7)
        k = weather_edges(k, min(max(0, dressing-k.tris()), extras))
    k.court = court
    k.guild_cores = cores
    return k, side, drive, canopy, limit, shell


def publish(dest, name, style, role, variant, *, ao_rays=25, cell=None, dressing=None):
    if ao_rays < 1:
        raise ValueError('AO rays must be positive')
    k, side, drive, canopy, limit, shell = layout(name, style, role, variant, dressing)
    packing = None
    if k.guild_cores is not None:
        from guild_glaze import blocks
        packing = blocks(k.mats, arcade=role == 'market' and not variant)
    pngs, centres, dims = maps(k.mats, cold=variant == 'cold', cell=cell,
                               apron=lambda n: k.court.bake(k, n), guild=packing)
    buffers = streams(k, side, centres, dims, canopy, ao_rays)
    if k.guild_cores is not None:
        from guild_canvas import finish
        buffers = finish(k, centres, dims, buffers, packing)
    if shell:
        from castle_shell import exterior
        buffers = exterior(*buffers)
    if len(buffers[-1]) > limit:
        print(f'[art-review] {name}: {len(buffers[-1])} drawn triangles vs {limit} reference; check dense town')
    blob = encode(name, pngs, *buffers, drive=drive, canopy=canopy, cutout=bool(set(k.mats) & HERBS))
    out = dest/(name+'.glb')
    if not out.exists() or out.read_bytes() != blob:
        out.write_bytes(blob)
    print(f'{name} · {len(buffers[-1])} tris · {buffers[0][:,1].max():.2f}m · {len(blob)} B', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=HERE.parent/'authoring/building-atlases')
    parser.add_argument('--ao-rays', type=int, default=25)
    parser.add_argument('--cell', type=int, help='Pixels per atlas swatch (multiple of four)')
    parser.add_argument('--dressing', type=int, help='Triangle target for automatic yard and edge detailing')
    parser.add_argument('models', nargs='+')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    dest = args.out
    dest.mkdir(parents=True, exist_ok=True)
    models = dict(identifiers())
    for model in (models if args.models == ['all'] else args.models):
        print('Fitting', model, flush=True)
        publish(dest, model, *models[model], ao_rays=args.ao_rays, cell=args.cell, dressing=args.dressing)
