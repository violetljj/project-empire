"""Compress staged GLBs with Blender's own glTF Draco exporter, without resampling the scene."""
import json
import logging
import struct
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
import OpenImageIO as oiio
from io_scene_gltf2.io.com.gltf2_io import Accessor, MeshPrimitive
from io_scene_gltf2.io.exp.binary_data import BinaryData
from io_scene_gltf2.io.exp.draco import encode_scene_primitives

DRACO = 'KHR_draco_mesh_compression'
SETTINGS = {
    'log': logging.getLogger('asset-draco'),
    'gltf_draco_mesh_compression_level': 10,
    'gltf_draco_position_quantization': 14,
    'gltf_draco_normal_quantization': 10,
    'gltf_draco_texcoord_quantization': 12,
    'gltf_draco_color_quantization': 10,
    'gltf_draco_generic_quantization': 12,
}
WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
DTYPE = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}


def read_glb(path):
    raw = path.read_bytes()
    magic, version, size, json_size, kind = struct.unpack_from('<4sIII4s', raw)
    end = 20 + json_size
    if (magic, version, size, kind) != (b'glTF', 2, len(raw), b'JSON'):
        raise ValueError(f'Invalid GLB header: {path}')
    length, kind = struct.unpack_from('<I4s', raw, end)
    if kind != b'BIN\0' or end + 8 + length != size:
        raise ValueError(f'Invalid GLB binary chunk: {path}')
    doc = json.loads(raw[20:end])
    if len(doc['buffers']) != 1 or 'uri' in doc['buffers'][0] or DRACO in doc.get('extensionsUsed', []):
        raise ValueError('Expected an uncompressed GLB with one embedded buffer')
    binary = memoryview(raw)[end+8:]
    payloads = []
    for view in doc['bufferViews']:
        start = view.get('byteOffset', 0)
        if view['buffer'] != 0 or start < 0 or start + view['byteLength'] > length:
            raise ValueError('Source buffer view exceeds embedded buffer')
        payloads.append(binary[start:start+view['byteLength']])
    return doc, payloads


def encoder_accessor(doc, payloads, index, semantic=None):
    source = doc['accessors'][index]
    if 'sparse' in source:
        raise ValueError('Sparse base geometry requires expansion before encoding')
    view = source['bufferView']
    width = WIDTH[source['type']]
    dtype = np.dtype(DTYPE[source['componentType']])
    stride = doc['bufferViews'][view].get('byteStride', width * dtype.itemsize)
    values = np.ndarray((source['count'], width), dtype, payloads[view], source.get('byteOffset', 0),
                        (stride, dtype.itemsize))
    result = Accessor.from_dict(source)
    # glTF supports linear UNORM8 colours and KHR_mesh_quantization SNORM8 tangent frames.
    if semantic == 'COLOR_0' and source['componentType'] == 5123 and source.get('normalized'):
        values = np.rint(values.astype(np.float32) / 257).astype('u1')
        result.component_type = 5121
    if semantic == 'TANGENT' and source['componentType'] == 5126:
        values = np.rint(np.clip(values, -1, 1) * 127).astype('i1')
        result.component_type, result.normalized = 5120, True
    result.buffer_view = BinaryData(values.tobytes())
    return result


def encode(doc, payloads, source, sequential=False):
    prim = MeshPrimitive.from_dict(source)
    prim.attributes = {key: encoder_accessor(doc, payloads, i, key) for key, i in source['attributes'].items()}
    prim.indices = encoder_accessor(doc, payloads, source['indices'])
    positions = prim.attributes['POSITION']
    vertex_count, index_count = positions.count, prim.indices.count
    if prim.mode not in (None, 4) or index_count % 3 or any(a.count != vertex_count for a in prim.attributes.values()):
        raise ValueError('Expected an indexed triangle list with matching attribute lengths')
    # Blender selects its sequential codec for morph targets to keep the delta point order.
    if sequential:
        prim.targets = [True]
    node = SimpleNamespace(name='staged mesh', children=[], mesh=SimpleNamespace(primitives=[prim]))
    encode_scene_primitives([SimpleNamespace(nodes=[node])], SETTINGS)
    ext = prim.extensions[DRACO]
    stream = ext['bufferView'].data
    if not stream.startswith(b'DRACO'):
        raise ValueError('Invalid Draco stream')
    if prim.indices.count != index_count:
        if not prim.targets:
            # Edgebreaker can remove degenerate faces. Re-encode that primitive in order.
            return encode(doc, payloads, source, sequential=True)
        raise ValueError('Draco changed the authored triangle count')
    if prim.targets and positions.count != vertex_count:
        raise ValueError('Sequential Draco changed the authored vertex count')
    return stream, ext['attributes'], positions.count, prim.attributes


def view_refs(value):
    if isinstance(value, list):
        for item in value:
            yield from view_refs(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            if key == 'bufferView':
                yield value
            elif key != 'extras':
                yield from view_refs(item)


def write_glb(path, doc, payloads):
    refs = list(view_refs(doc))
    used = sorted({r['bufferView'] for r in refs})
    remap = {old: new for new, old in enumerate(used)}
    packed = bytearray()
    views = doc['bufferViews']
    for old in used:
        packed.extend(b'\0' * (-len(packed) % 4))
        views[old]['byteOffset'] = len(packed)
        packed.extend(payloads[old])
    for ref in refs:
        ref['bufferView'] = remap[ref['bufferView']]
    doc['bufferViews'] = [views[i] for i in used]
    doc['buffers'][0]['byteLength'] = len(packed)
    packed.extend(b'\0' * (-len(packed) % 4))
    meta = json.dumps(doc, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')
    meta += b' ' * (-len(meta) % 4)
    with path.open('wb') as out:
        out.write(struct.pack('<4sIII4s', b'glTF', 2, 28 + len(meta) + len(packed), len(meta), b'JSON'))
        out.write(meta)
        out.write(struct.pack('<I4s', len(packed), b'BIN\0'))
        out.write(packed)


def compress(source, output, *, repack_images=True):
    if source.resolve() == output.resolve():
        raise ValueError('Provide a separate staging file; the scheduler publishes validated results')
    doc, payloads = read_glb(source)
    prims = [p for mesh in doc['meshes'] for p in mesh['primitives']]
    accessors = doc['accessors']
    # Clone shared accessors before changing their per-primitive vertex order and representation.
    remaining = Counter(i for p in prims for i in (p['indices'], *p['attributes'].values()))
    protected = {i for p in prims for target in p.get('targets', []) for i in target.values()}
    protected.update(s['inverseBindMatrices'] for s in doc.get('skins', []) if 'inverseBindMatrices' in s)
    protected.update(s[k] for a in doc.get('animations', []) for s in a['samplers'] for k in ('input', 'output'))
    protected.update(i for n in doc.get('nodes', []) for i in n.get('extensions', {}).get('EXT_mesh_gpu_instancing', {}).get('attributes', {}).values())

    def compressed_accessor(i, count, encoded=None):
        remaining[i] -= 1
        acc = accessors[i]
        if remaining[i] or i in protected:
            acc = acc.copy()
            i = len(accessors)
            accessors.append(acc)
        del acc['bufferView']
        acc.pop('byteOffset', None)
        acc['count'] = count
        if encoded and acc['componentType'] != encoded.component_type:
            acc['componentType'], acc['normalized'] = encoded.component_type, encoded.normalized
            for key in ('min', 'max'):
                if key in acc:
                    acc[key] = [round(x / 257 if encoded.component_type == 5121 else x * 127) for x in acc[key]]
        return i

    for p in prims:
        stream, attribute_ids, count, attributes = encode(doc, payloads, p)
        view = len(payloads)
        payloads.append(stream)
        doc['bufferViews'].append({'buffer': 0, 'byteLength': len(stream)})
        p.setdefault('extensions', {})[DRACO] = {'bufferView': view, 'attributes': attribute_ids}
        p['indices'] = compressed_accessor(p['indices'], accessors[p['indices']]['count'])
        p['attributes'] = {k: compressed_accessor(i, count, attributes[k]) for k, i in p['attributes'].items()}
        idx = accessors[p['indices']]
        idx['componentType'] = max(idx['componentType'], 5125 if count > 65536 else 5123 if count > 256 else 5121)
    for field in ('extensionsRequired', 'extensionsUsed'):
        doc.setdefault(field, []).append(DRACO)
        if any('TANGENT' in p['attributes'] for p in prims) and 'KHR_mesh_quantization' not in doc[field]:
            doc[field].append('KHR_mesh_quantization')
    if repack_images:
        with TemporaryDirectory(prefix='empire-draco-webp-') as tmp:
            optimize_images(doc, payloads, Path(tmp))
    write_glb(output, doc, payloads)
    print(f'[draco] {source.name}: {source.stat().st_size:,} -> {output.stat().st_size:,} bytes', flush=True)


def optimize_images(doc, payloads, tmp):
    source, dest = tmp / 'in.webp', tmp / 'out.webp'
    orm_textures = (m['pbrMetallicRoughness']['metallicRoughnessTexture']['index'] for m in doc.get('materials', [])
                    if 'metallicRoughnessTexture' in m.get('pbrMetallicRoughness', {}))
    orm = {t.get('extensions', {}).get('EXT_texture_webp', t).get('source') for t in (doc['textures'][i] for i in orm_textures)}
    for index, image in enumerate(doc.get('images', [])):
        if image.get('mimeType') != 'image/webp' or 'bufferView' not in image:
            continue
        v = image['bufferView']
        source.write_bytes(payloads[v])
        reader = oiio.ImageInput.open(str(source))
        spec = reader.spec()
        pixels = reader.read_image(oiio.UINT8) if spec.nchannels == 3 else None
        reader.close()
        if pixels is None:
            continue
        spec.attribute('CompressionQuality', 76 if index in orm else 85)
        writer = oiio.ImageOutput.create(str(dest))
        if not (writer.open(str(dest), spec) and writer.write_image(pixels) and writer.close()):
            raise RuntimeError(f'WebP encoding failed: {writer.geterror()}')
        data = dest.read_bytes()
        if len(data) < len(payloads[v]):
            payloads[v] = data
            doc['bufferViews'][v]['byteLength'] = len(data)


if __name__ == '__main__':
    paths = sys.argv[sys.argv.index('--') + 1:]
    if not paths or len(paths) % 2:
        raise ValueError('Expected source.glb staged.glb pairs after --')
    for source_path, staged_path in zip(paths[::2], paths[1::2]):
        compress(Path(source_path), Path(staged_path))
