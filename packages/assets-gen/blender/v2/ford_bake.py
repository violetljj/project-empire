"""Modular ward candidates, sharing four texture pages.
Blender: -P ford_bake.py -- lots fish-row oven-row fair-row clothline
Use all for the larger legacy study, or atlas to bake textures alone.
"""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib import import_module
import sys
import json
import struct
import subprocess
import shutil
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
from artisan_civic import Kit
from ford_botany import apply as apply_botany
import ford_guild
from aegis_keel import streams
from aegis_keel_dyes import atlas, INDEX

from aegis_arch_surfaces import STAGE

BASE = STAGE/'ward/assets'
OUT = BASE/'models'
STAGES = ('I','II','III-Spur','III-Elm','IV-Spur','IV-Elm')
MAPS = ('oak-and-stone','relief','weather')
# Local artist budgets in addition to the shared contract validator.
LIMITS = {'hall': (6,5,8500), 'council': (4,4,10500), 'mill': (5,5,8500), 'wharf': (10,6,9000),
          'wheel': (3,2,4500), 'windmill': (2,2,4800), 'workyard': (3,3,6000), 'arable': (3,3,1800),
          'deck': (17,5,17000), 'court': (10,9,17000),
          'warehouse': (18,7,15000), 'bank': (18,18,14500),
          'crop':(6,7,4400), 'lane':(12,12,6000), 'cottage':(3,3,4500),
          'fair':(4,2,1500), 'residence':(2,2,4250), 'exchange':(4,3,6000), 'landing':(4,3,3400),
          'detail':(7,5,3900), 'cartway':(7,13,1200), 'tools':(4,4,4500), 'home':(3,3,4000), 'belfry':(11,5,13600)}


def publish(path,data):
    partial = path.with_suffix('.writing')
    partial.write_bytes(data)
    partial.replace(path)


def stain(v,k):
    """Vertex patina: ground splash, cool timber recesses, scoured exposed stone."""
    p=v[:,:3]
    x,h,y=p.T
    colors=np.repeat(v[:,15,None],3,axis=1)
    ids=np.repeat([INDEX[n] for n in k.mats],[len(f) for f in k.faces])
    wall=np.isin(ids,[5,6,7,INDEX['lime'],INDEX['honey'],INDEX['quarry'],INDEX['sill'],INDEX['fossil']])
    roof=np.isin(ids,[8,9,INDEX['moss_tile'],INDEX['umber_tile'],INDEX['copper']])
    timber=np.isin(ids,[1,2,3,INDEX['oxblood']])
    bloom=np.sin(x*3.6+y*4.35+h*2.62)+.55*np.cos(x*13.-y*4.+h)
    damp=np.exp(-np.maximum(0,h-.06)*4.6)*(.85+.16*bloom)
    base=np.clip(1.-v[:,15],0.,.64)
    colors[wall]*=(1.-damp[:,None]*[.41,.328,.403]-base[:,None]*[.33,.371,.35]+
                   bloom[:,None]*[.048,.043,.025])[wall]
    colors[timber]*=(1.-damp[:,None]*.33+np.minimum(v[:,4],0.)[:,None]*.23)[timber]
    colors[roof]*=(1.+bloom[:,None]*[.128,.089,.051]-base[:,None]*.28)[roof]
    for first,tint in getattr(k,'harvest',()):
        colors[first:first+4]*=tint
    if isinstance(k,ford_guild.House):
        ford_guild.finish(k,v,ids,colors)
    return np.clip(colors,.11,1.)


def glb(name,v,f,k):
    blob = bytearray()
    views,access = [],[]
    def stream(data,fmt='<f4',**meta):
        a = data.astype(fmt)
        idx = len(views)
        views.append(dict(buffer=0,byteOffset=len(blob),byteLength=a.nbytes))
        blob.extend(a.tobytes())
        blob.extend(bytes(-len(blob)%4))
        width = a.shape[1] if a.ndim==2 else 1
        access.append(dict(bufferView=idx,count=len(a),type='SCALAR' if width==1 else f'VEC{width}',
            componentType={'<u2':5123,'<u4':5125,'<f4':5126,'u1':5121}[fmt],**meta))
        return idx
    colours = np.ones((len(v),4))
    colours[:,:3] = stain(v,k)
    if isinstance(k,ford_guild.House):
        import ford_verge
        v,f,colours = ford_verge.finish(k,v,f,colours)
    if hasattr(k,'liveries'):
        from ford_livery import settle
        f = settle(k, v, f, colours)
    assert np.max(v[:,6:8])<=1 and np.min(v[:,6:8])>=0
    # The lighter, its cover and the two lines can move as one, separate
    # from the jetty. Both primitives use the original shared atlas.
    if hasattr(k,'mooring'):
        assert 0 < k.mooring < len(v) and not np.any(v[k.mooring:,14])
        v[k.mooring:,14]=3
    # The bearing is in model space. Keep the complete rotor on its own
    # child, with local coordinates and the same atlas as the tower.
    if hasattr(k,'rotor'):
        split,pivot=k.rotor
        assert 0 < split < len(v) and not np.any(v[split:,14])
        v[split:,14]=4
    group = v[f[:,0],14]
    assert np.all(v[f,14]==group[:,None])
    dyes = sorted(set(group.astype(int).tolist()))
    # Bevy expands every primitive into a separate mesh. A pennant should not
    # carry the whole house. Remap vertex IDs, never weld UV or normal seams.
    parts = []
    for i, dye in enumerate(dyes):
        used, indices = np.unique(f[group == dye].ravel(), return_inverse=True)
        vertices = v[used]
        pos = vertices[:, :3]
        if dye==4:
            pos=pos-pivot
        attrs = dict(
            POSITION=stream(pos, min=pos.min(0).tolist(), max=pos.max(0).tolist()),
            NORMAL=stream(vertices[:, 3:6]), TEXCOORD_0=stream(vertices[:, 6:8]),
            TANGENT=stream(vertices[:, 10:14]),
            COLOR_0=stream(colours[used]*255, 'u1', normalized=True))
        parts.append(dict(material=0 if dye==4 else i, attributes=attrs,
                          indices=stream(indices, '<u2' if len(used) <= 65535 else '<u4')))
    materials = [dict(name='MAT_FORD',normalTexture=dict(index=1),occlusionTexture=dict(index=2),
        pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),metallicRoughnessTexture=dict(index=2)))]
    if 1 in dyes:
        materials.append(dict(name='MAT_TEAM_COLOR',pbrMetallicRoughness=dict(
            baseColorFactor=[.08,.14,.28,1.],metallicFactor=0.,roughnessFactor=.94)))
    if 2 in dyes:
        materials.append(dict(name='MAT_FORD_LEAVES',alphaMode='MASK',alphaCutoff=.374,doubleSided=True,
            pbrMetallicRoughness=dict(baseColorTexture=dict(index=3),metallicFactor=0.,roughnessFactor=.97)))
    if 3 in dyes:
        materials.append(dict(materials[0],name='MAT_FORD_MOORED'))
    maps=(*MAPS,'botany') if 2 in dyes else MAPS
    if dyes==[2]:
        maps=('botany',)
        materials=materials[-1:]
        materials[0]['pbrMetallicRoughness']['baseColorTexture']['index']=0
    assert len(materials)==len(dyes)-(4 in dyes)
    doc = dict(asset=dict(generator='Hearthford / Blender '+bpy.app.version_string,version='2.0'),
        scene=0,scenes=[dict(nodes=[0])],nodes=[dict(name=name,mesh=0)],
        meshes=[dict(name=name,primitives=parts)],materials=materials,
        images=[dict(uri=m+'.png') for m in maps],textures=[dict(source=i) for i in range(len(maps))],
        buffers=[dict(byteLength=len(blob))],bufferViews=views,accessors=access)
    if 4 in dyes:
        assert dyes[0]==0
        doc['nodes'][0]['children']=[1]
        doc['nodes'].append(dict(name='FordWindShaft',mesh=1,translation=list(pivot)))
        doc['meshes'].append(dict(name='sails',primitives=[parts.pop()]))
    header=json.dumps(doc,separators=(',',':')).encode()
    header+=b' '*(-len(header)%4)
    publish(OUT/(name+'.glb'),struct.pack('<4sIIII',b'glTF',2,28+len(header)+len(blob),len(header),0x4E4F534A)
        +header+struct.pack('<II',len(blob),0x4E4942)+blob)
    return 1 in dyes, len(f)


def emit(family,name,fn,*args):
    trade=name.removeprefix('lot-') if name.startswith('lot-') else None
    kit=ford_guild.House(trade) if trade in ford_guild.TRADES else Kit()
    fn(kit,*args)
    if isinstance(kit,ford_guild.House):
        palette=ford_guild.TRADES[trade][0]
        kit.mats[:]=[palette.get(m,m) for m in kit.mats]
    pos=np.array(kit.verts,dtype=float)
    lo,hi=pos.min(0),pos.max(0)
    cx,cy=(lo[:2]+hi[:2])*.5
    w,d,budget=LIMITS[family]
    assert hi[0]-lo[0] <= w+.01 and hi[1]-lo[1]<=d+.01, (name,lo,hi)
    # Each GLB grounded and centred. Keep the original attachment point separately.
    v,f=streams(kit,None,6)
    apply_botany(kit,v)
    if isinstance(kit,ford_guild.House):
        f=kit.exterior(v,f)
    color,count=glb(name,v,f,kit)
    if count>budget:
        print(f'[art-review] {name}: {count} triangles vs {budget} reference')
    catalogue[name]=dict(id=name,url=f'/assets/models/{name}.glb',logicalKey=family,
        archStyle='west_europe',category='building_landmark' if family in ('deck','warehouse','court','council') else 'building_standard',
        footprintTiles=[w,d],expectsTeamColor=color,expectedAnimations=[],scale=1)
    offsets[name]=[round(float(a),5) for a in (cx,cy,lo[2],count)]
    print(name,count,'tri',flush=True)


def collect(selection, emit):
    if 'all' in selection or 'council' in selection or any(s.startswith('lot-hall-') for s in selection):
        from ford_council import NAMES, build as council
        for name in NAMES:
            emit('council','lot-hall-'+name,council,name)
    if selection.intersection(('all','landing','barley-ferry')):
        from ford_landing import build as landing, ferry
        emit('landing','landing',landing)
        emit('landing','barley-ferry',ferry)
    if selection.intersection(('all','fair','fish-row','oven-row','fair-row')):
        from ford_fair import furnish as fair
        fair(emit)
    if selection.intersection(('all','residence','exchange','workyard','windmill','arable')) or any(
            name.startswith(('lot-', 'cross-')) for name in selection):
        from ford_lots import furnish as lots
        lots(emit)
    if selection.intersection(('all','detail','cartway','clothline')):
        from ford_lane import furnish as along_lane
        along_lane(emit)
    if 'all' in selection or 'home' in selection:
        from ford_homes import build as home
        for kind in ('weaver','baker','inn','grower'):
            emit('home',kind,home,kind)
    if 'all' in selection or 'belfry' in selection:
        from ford_belfry import build as belfry
        for grand in (False,True):
            emit('belfry','bell-court' if grand else 'bell-market',belfry,grand)
    if 'all' in selection or 'tools' in selection:
        from ford_river import skiff
        emit('tools','skiff',skiff)
    for mod,roles in [('river',{'mill','wharf','wheel','hall'}),('granary',{'warehouse'}),
                       ('elm',{'court','deck'}),('spur',{'court','deck'})]:
        if 'all' not in selection and not roles.intersection(selection) and mod not in selection:
            continue
        m=import_module('ford_'+mod)
        for stage in STAGES:
            if mod=='river':
                if stage in ('I','II','III-Spur'):
                    emit('mill','mill-'+stage,m.mill,stage,False)
                if stage in ('I','II'):
                    emit('hall','hall-'+stage,m.hall,stage)
                if stage=='I':
                    emit('wheel','wheel',m.wheel)
                if 'all' in selection or 'wharf' in selection:
                    emit('wharf','wharf-'+stage,m.wharf,stage)
            elif mod=='granary' and stage!='I':
                emit('warehouse','warehouse-'+stage,m.build,stage)
            elif stage.lower().endswith(mod):
                emit('deck','deck-'+stage,m.deck,stage)
                emit('court','court-'+stage,m.court,stage)
    if 'all' in selection or selection.intersection(('bank','crop','lane','tools','cottage')):
        from ford_extras import furnish
        furnish(emit)


ALIASES = {
    'lots': {'residence', 'exchange', 'landing', 'workyard', 'windmill', 'council', 'arable'},
    'river': {'mill', 'hall', 'wharf', 'wheel'},
    'granary': {'warehouse'},
    'spur': {'court', 'deck'},
    'elm': {'court', 'deck'},
}


def plan(requested):
    """Resolve every token before touching shared pages, meshes or manifests."""
    if not requested:
        raise ValueError('Select model IDs, a family, lots, all or atlas after --')
    selection = set(requested)
    for key in requested:
        selection.update(ALIASES.get(key, ()))
    jobs = []
    matched = set()

    def select(family, name, fn, *args):
        if 'all' in selection or family in selection or name in selection:
            matched.update((family, name))
            jobs.append((family, name, fn, *args))

    collect(selection, select)
    missing = set(requested) - matched - {'atlas'}
    if jobs:
        missing.discard('all')
    for key, families in ALIASES.items():
        if matched.intersection(families):
            missing.discard(key)
    if missing:
        raise ValueError('No model matched: ' + ', '.join(sorted(missing)))
    return jobs


if __name__=='__main__':
    selection = set(sys.argv[sys.argv.index('--')+1:]) if '--' in sys.argv else set()
    jobs = plan(selection)
    OUT.mkdir(parents=True,exist_ok=True)
    manifest=BASE/'manifest.json'
    mounts=BASE/'pivots.json'
    catalogue={}
    offsets={}
    if manifest.exists() and 'all' not in selection:
        catalogue={m['id']:m for m in json.loads(manifest.read_text())['models']}
        offsets=json.loads(mounts.read_text())
    if 'atlas' in selection or not all((OUT/(m+'.png')).exists() for m in MAPS):
        with TemporaryDirectory(dir=BASE) as scratch:
            for name,data in zip(MAPS,atlas(Path(scratch),6)):
                publish(OUT/(name+'.png'),data)
    if 'atlas' in selection or not (OUT/'botany.png').is_file():
        subprocess.run([shutil.which('python') or 'python','-B',str(HERE/'ford_botany.py')],check=True)
    if not jobs:  # atlas only: leave the model catalogue and pivots intact
        print('Baked texture pages:', OUT, flush=True)
    for job in jobs:
        emit(*job)
    if jobs:
        timestamp=datetime.now(timezone.utc).isoformat()
        publish(mounts,json.dumps(offsets,indent=2).encode())
        publish(manifest,json.dumps(dict(formatVersion=1,generatedAt=timestamp,blenderVersion=bpy.app.version_string,
            models=list(catalogue.values())),indent=2).encode())
