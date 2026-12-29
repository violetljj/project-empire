"""Build a private, playable Hearthford candidate. Run after the four aegis_*.py bakes.
Use the repo's original validator and BC7 packer; never install over live game files.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / 'tmp/saint'
BASE = ROOT / 'crates/empire-client/assets'
DEST = ROOT / 'dist/hearthford/game/assets'
SOURCE = WORK / 'authoring'
MASTER = ROOT / 'packages/assets-gen/blender/v2/authoring'


def link_assets():
    # Only the preview's untouched runtime resources are linked. The repo converter
    # publishes via a fresh file + rename; never write to any linked file in place.
    if (DEST / 'texture-formats.json').exists():
        return
    for root, dirs, files in os.walk(BASE):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        dest = DEST / Path(root).relative_to(BASE)
        dest.mkdir(parents=True, exist_ok=True)
        for name in files:
            if name != 'texture-formats.json' and not (dest / name).exists():
                os.link(Path(root) / name, dest / name)
    # This private build cannot resolve checkout references. Copy verified
    # originals, never hard-link an editable master to the staging directory.
    sys.path.insert(0, str(ROOT / 'tools/desktop-package'))
    from checkout_png import CheckoutPng
    checkout = CheckoutPng(ROOT)
    for name in checkout.index[0]:
        if source := checkout.fallback(name):
            output = DEST / name
            output.parent.mkdir(parents=True, exist_ok=True)
            if not output.exists():
                shutil.copyfile(source, output)
    shutil.copyfile(BASE / 'texture-formats.json', DEST / 'texture-formats.json')


def author_atlas(model):
    """Split the edited single-draw streams back into authoring mask + wear.
    Preserve mesh boundaries (the mill sails have their own articulated node).
    """
    b = model.read_bytes()
    end = 20 + int.from_bytes(b[12:16], 'little')
    g = json.loads(b[20:end])
    data = memoryview(b)[end+8:]
    views, streams = g['bufferViews'], g['accessors']
    g['bufferViews'], g['accessors'] = [], []
    out = bytearray()

    def add(chunk):
        i = len(g['bufferViews'])
        g['bufferViews'].append(dict(buffer=0, byteOffset=len(out), byteLength=len(chunk)))
        out.extend(chunk)
        out.extend(bytes(-len(out) % 4))
        return i

    def stream(i):
        a = streams[i]
        v = views[a['bufferView']]
        size = dict(VEC2=2, VEC3=3, VEC4=4, SCALAR=1)[a['type']]
        dtype = np.dtype({5123:'<u2', 5125:'<u4', 5126:'<f4'}[a['componentType']])
        return np.ndarray((a['count'], size), dtype, data, v.get('byteOffset', 0)+a.get('byteOffset', 0),
                          (v.get('byteStride', size*dtype.itemsize), dtype.itemsize)).copy()

    def write(a, array):
        idx = len(g['accessors'])
        meta = {k:v for k,v in a.items() if k not in ('byteOffset', 'bufferView')}
        meta['bufferView'] = add(array.tobytes())
        g['accessors'].append(meta)
        return idx

    for mesh in g['meshes']:
        part, = mesh['primitives']
        attr = part['attributes']
        mask = stream(attr.pop('COLOR_0'))
        for name, i in list(attr.items()):
            attr[name] = write(streams[i], stream(i))
        wear = np.ones_like(mask)
        wear[:, :3] = mask[:, 1:2]
        assert np.isin(mask[:, 0], [0, 1]).all()
        mask[:, 1:] = 1
        a = dict(type='VEC4', componentType=5126, count=len(wear))
        attr['COLOR_1'] = write(a, wear)
        attr['COLOR_0'] = write(dict(a, componentType=5121, normalized=True), (mask*255).astype('uint8'))
        idx = part['indices']
        indices = stream(idx)
        assert int(indices.max()) < len(mask)
        part['indices'] = write(streams[idx], indices)
    for img in g['images']:
        v = views[img['bufferView']]
        offset = v.get('byteOffset', 0)
        img['bufferView'] = add(data[offset:offset+v['byteLength']])
    g['buffers'][0]['byteLength'] = len(out)
    # The desktop packer orders textures by first use (including emissive).
    # Restore the author's base / normal / ORM / emissive texture indices.
    mat = g['materials'][0]
    textures = g['textures']
    for block in (mat, mat['pbrMetallicRoughness']):
        for key, value in block.items():
            if key.endswith('Texture'):
                value['index'] = textures[value['index']]['source']
    g['textures'] = sorted(textures, key=lambda t: t['source'])
    mat['doubleSided'] = False
    g['asset']['extras']['empireBuildingAtlas']['sourceSha256'] = hashlib.sha256(b).hexdigest()
    doc = json.dumps(g, separators=(',', ':')).encode()
    doc += b' ' * (-len(doc) % 4)
    header = struct.pack('<4sIIII', b'glTF', 2, 28+len(doc)+len(out), len(doc), 0x4e4f534a)
    (SOURCE / 'building-atlases' / model.name).write_bytes(
        header + doc + struct.pack('<I4s', len(out), b'BIN\0') + out)


def main():
    link_assets()
    for rel in ('desktop/animals.json', 'building-atlases/manifest.json'):
        (SOURCE / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(MASTER / rel, SOURCE / rel)
    names = []
    for group in ('arch', 'grain'):
        for file in sorted((WORK / group / 'assets/models/v2').glob('v2_*.glb')):
            author_atlas(file)
            names.append(file.stem)
    for group in ('folk', 'rider'):
        model, = (WORK / group / 'current').glob('v2_*.glb')
        shutil.copyfile(model, SOURCE / 'desktop' / model.name)
        shutil.copytree(model.parent/'vat'/model.stem, SOURCE/'desktop/vat'/model.stem, dirs_exist_ok=True)
        names.append(model.stem)
    if len(set(names)) != 12:
        raise ValueError(f'Expected 12 assets, found {names}')
    env = dict(os.environ, EMPIRE_AUTHORING_ROOT=str(SOURCE), EMPIRE_DESKTOP_ASSET_ROOT=str(DEST))
    files = ','.join(f'models/v2/{name}.glb' for name in names)
    subprocess.run(['node', '--import', 'tsx', 'tools/desktop-assets/src/convert.ts',
                    '--files', files, '--models-only'], env=env, check=True, cwd=ROOT)
    subprocess.run(['node', 'tools/job-lock/cli.mjs', 'run', '--name', 'hearthford-assets', '--',
                    'pnpm', 'assets:validate', '--only', ','.join(names)], env=env, check=True, cwd=ROOT)
    subprocess.run([sys.executable, str(Path(__file__).with_name('scene.py'))], check=True)


if __name__ == '__main__':
    main()
