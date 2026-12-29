"""Bake wool and short hair on the fitted glTF, in asset-root millimetres.

Called once by author_sheep.py between skin export and VAT generation.
The host Python uses NumPy, Pillow and SciPy, not the Blender interpreter.
"""

import argparse
import io
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image
from scipy import ndimage as ndi


def sat(x):
    return np.clip(x, 0., 1.)


def smooth(lo, hi, x):
    x = sat((x - lo) / (hi - lo))
    return x * x * (3. - 2. * x)


def mix(a, b, weight):
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    return a + (b - a) * weight[..., None]


def tone(color, shade):
    return shade[:, None] * np.asarray(color, dtype=np.float32)


def tint(color, delta):
    return np.asarray(color, dtype=np.float32) + delta[:, None]


def unit(v):
    return v / np.maximum(1e-7, np.linalg.norm(v, axis=-1, keepdims=True))


def dot(a, b):
    return np.einsum('ij,ij->i', a, b)


def softband(x, width, fade):
    return 1. - smooth(width, width + fade, abs(x))


def oval(u, v):
    return np.exp(-(u * u + v * v))


class Fleece:
    """Sample the same smooth 3D fibre fields for colour and tangent-space relief."""

    def __init__(self):
        self.fields = {}

    def noise(self, coords, seed):
        c = np.asarray(coords, dtype=np.float32)
        if seed not in self.fields:
            low = np.floor(c.min(axis=1, keepdims=True)) - 5.
            size = tuple((np.ceil(c.max(axis=1) - low[:, 0]) + 6).astype(int))
            field = np.random.default_rng(seed).standard_normal(size, dtype=np.float32)
            self.fields[seed] = low, ndi.spline_filter(field, output='f4')
        low, field = self.fields[seed]
        return ndi.map_coordinates(field, c - low, order=3, prefilter=False, mode='nearest') * 1.32

    def locks(self, points):
        # Soft downward locks flow over both flanks, crossing the UV seams.
        x, y, z = points.T
        fall = y * .92 + z * .39
        cross = z * .92 - y * .39
        warp = self.noise([x/36, fall/37, cross/44], 72)
        wave = self.noise([(x + .06*fall + 8*warp)/25, fall/38, (cross - 7*warp)/21], 80)
        tuft = self.noise([(x + 3*wave)/13, fall/24, (cross - 3*wave + 3*warp)/12], 86)
        ridge = .64*wave + .32*tuft + .21*warp
        return np.tanh(.95*ridge - .1) + .24*np.tanh(tuft - .28)


def dress(points, normals, tangent, maps, iy, ix):
    relief, raw_color, surface = maps
    src = raw_color[iy, ix]
    fleece = Fleece()
    x, y, z = points.T
    fine = fleece.noise([x/2.7, y/4.1, z/2.7], 128)
    mottle = fleece.noise([x/9, y/17, z/10], 78)
    cloud = fleece.noise([x/63, y/57, z/70], 181)

    # Aligned to the turned head, not the object's +Z.
    u = (x - 18.47)*.964 - (z - 244.31)*.266
    v = (x - 18.47)*.266 + (z - 244.31)*.964
    a = abs(u)
    rough_edge = 2*mottle + 1.15*fine

    # The ear cups touch the wool beside the eyes. The pinna edges and
    # crown need a different mask from the jaw on both sides of the head.
    auricle_base = 10*oval((v - 6)/13, (y - 476)/19)
    cup_edge = smooth(25, 43, a + auricle_base + rough_edge*.45)
    ear = smooth(444, 470, y) * cup_edge * smooth(-26, -3, v + .18*a)
    crown = smooth(468, 507, y + .12*a)
    snout = smooth(11, 32, v + .13*a - 24*crown + rough_edge)
    head = snout*smooth(359, 391, y)*(1 - crown*.89)
    head = np.maximum(ear, head)

    # Broken tapered wool cuffs, with darker knees on the front pair.
    fore = smooth(-60, 45, z)
    knee = 115.5 - 8*fore + 4*np.sin(.11*x + .047*z) + 3.3*rough_edge
    sock = 1 - smooth(knee - 13, knee + 38, y)
    skin = np.maximum(sock, head)
    fur = 1 - skin
    puff = fleece.locks(points)

    # Wool luster: burnish raised pile, keep the dusty roots warm. Retain
    # fine strands painted into the model while simplifying mid-tone noise.
    lum = src @ np.asarray([.25, .59, .16], dtype='f4')
    raw_lum = raw_color @ np.asarray([.25, .59, .16], dtype='f4')
    mid = ndi.gaussian_filter(raw_lum, 4.8)[iy, ix]
    high = lum - mid

    # Undercoat and shaded crimp at breast, belly and dock; the crown,
    # shoulder and rump keep light oat-colored tips.
    back = smooth(197, 414, y + .06*z + 13*cloud + 7*mottle)
    chest = smooth(83, 214, z)*smooth(420, 325, y)
    dock = smooth(-285, -345, z)
    frill = smooth(176, 240, z)*smooth(462, 395, y)*smooth(260, 342, y)
    pigment = mix([157, 136, 117], [205, 188, 162], back)
    pigment += tone([6, 7, 8], smooth(375, 460, y)*.8)
    pigment -= tone([13, 16, 13], .42*chest + frill + .59*dock)
    fibre = .69*high + np.clip(mid - 191, -23, 21)*.42 + 3.7*cloud + 11.2*puff + 1.1*fine
    pigment += tone([1., .89, .78], fibre)

    # Knees, short-haired shins, pastern and divided horn.
    foot = smooth(36, 15, y - rough_edge*.47)
    horn = smooth(145, 89, lum)*smooth(46, 19, y)
    hoof = np.maximum(.89*foot, horn)
    leg = mix([88, 73, 65], [147, 125, 103], smooth(43, 133, y - 3.0*mottle))
    leg += tone([1, .91, .76], .36*high + 5*cloud + 4*mottle)
    leg -= tone([23, 19, 15], oval((y - 103)/23, (abs(x) - 45)/31))
    leg += tone([28, 25, 22], softband(y - 34 + rough_edge*.44, 1.7, 13.))
    horn_color = tone([.73, .66, .65], 43 + np.clip(lum - 53, -36, 74)*.54 + .19*high)
    leg = mix(leg, horn_color, hoof)
    body = mix(pigment, leg, sock)

    # Warm dark mask, weathered gold cheeks and a broken cream blaze.
    brow = smooth(434, 482, y)*smooth(89, 51, v)
    cheek = oval((v - 43)/25, (y - 432)/24)
    face = mix([87, 70, 61], [122, 98, 78], .52*brow + .69*cheek)
    face += tone([1, .88, .82], .57*high + .21*(mid - 201) + 3.6*mottle + 1.3*fine)

    # Keep the dark cheeks distinct from the much lighter woolly forelock.
    bridge = softband(u - 1.8*mottle - .55*fine, 3.3 + 9.8*crown, 3.8 + 7.8*crown)
    blaze = bridge*smooth(426, 487, y - rough_edge*2.)*smooth(29, 57, v)*.84
    face = mix(face, tint([195, 174, 148], .52*high + 8*puff), blaze)

    # Distinct mealy ring, tapered onto the bridge behind the wet black muzzle.
    lip = smooth(77, 104, v + rough_edge)*smooth(378, 411, y)
    whiskers = tint([147, 123, 104], .71*high + .30*(mid - 201) + 2*fine)
    face = mix(face, whiskers, lip*.89)
    nose = smooth(97, 114, v + rough_edge*.36)
    nostril = np.maximum(smooth(149, 46, lum)*smooth(89, 108, v), .94*nose)
    muzzle = tone([1., .90, .86], np.clip(42 + (lum - 104)*.31 + .18*high, 16, 97))
    face = mix(face, muzzle, nostril)

    # Orbital crescents follow the source irises, which are at different
    # distances along the turned muzzle. Give the amber glints a dark rim.
    eye = np.zeros_like(y)
    for cx, cy, cz, tu, tv in [(7, 468, 299, 177, 308), (60, 470, 283, 871, 866)]:
        orbit = ((x - cx)**2 + (z - cz)**2)**.5
        socket = oval(orbit/16, (y - cy)/11)
        brow_arc = oval(orbit/18, (y - cy - 12 + orbit*.15)/6.2)
        face += tone([48, 43, 32], brow_arc)
        face -= tone([48, 38, 32], socket)
        ocular = softband(((ix - tu)**2 + (iy - tv)**2)**.5, 9.0, 7.5).astype('f4')
        dark = smooth(179, 122, lum)
        eye = np.maximum(eye, ocular*dark)
        face = mix(face, src*np.array([.74, .68, .63], dtype='f4'), ocular*(.78*dark + .18))
        # Pinpoint of sky in the dark, amber-limned pupil. Both lids have
        # dissimilar orientations in the original atlas.
        gx, gy = (181.1, 306.5) if tu < 300 else (868.3, 863.4)
        iris = oval((ix - gx)/2.22, (iy - gy)/1.95).astype('f4')
        face = mix(face, [234, 223, 197], iris*.93)
        eye = np.maximum(eye, iris)

    # Recessed warm inner ears with irregular dark, short-haired edging.
    margin = smooth(64, 97, a + rough_edge)
    tip = mix([130, 102, 82], [73, 54, 45], margin)
    tip += tone([.85, .75, .65], .47*high + 5*mottle + 2*fine)
    pink = smooth(28, 57, src[:, 0] - src[:, 1])*smooth(87, 49, a)*smooth(464, 483, y)
    cup = oval((a - 54)/17, (y - 490)/9)*smooth(-.12, .49, normals[:, 2])
    tip = mix(tip, tint([186, 122, 97], high*.50 + 3*mottle), np.maximum(cup*.77, pink*.95))
    shell = oval((a - 66)/24, (y - 489 + .17*(a - 63))/12) * smooth(-6, 9, v)
    tip = mix(tip, tint([178, 117, 92], .32*high + 6*cloud), shell*.74)
    face = mix(face, tip, ear)
    albedo = mix(body, face, head)
    # Use the actual welded surface. Reusing the pre-weld normal atlas
    # would reintroduce the faceting along each of the UV chart borders.
    t = unit(tangent[:, :3] - normals * dot(tangent[:, :3], normals)[:, None])
    b = np.cross(normals, t) * np.sign(tangent[:, 3, None])

    def slope(axis):
        offset = 1.65 * axis
        return (fleece.locks(points + offset) - fleece.locks(points - offset)) / 3.3

    bevel = np.column_stack([slope(t), slope(b)])
    xy = (relief[iy, ix, :2] / 127.5 - 1.) * (.65 - .1 * fur - .19 * hoof)[:, None]
    xy -= bevel * (1.57 * fur)[:, None]
    local = unit(np.column_stack([xy, np.sqrt(np.maximum(.26, 1. - dot(xy, xy)))]))
    # Rough, nonmetallic wool. Limit glints to the eyes and nose.
    r0 = surface[iy, ix, 1]
    r = 238 - 25 * skin - 12 * hoof + 2 * mottle + np.clip((r0 - 237) * .33, -18, 8)
    r += (154. - r) * nostril * head
    r += (66. - r) * eye
    mr = np.column_stack((np.full(len(r), 255.), r, np.zeros_like(r)))
    return 127.5 + 127.5 * local, albedo, mr


def rasterize(uv, tris, width, height):
    """Keep the imported loop UVs. Sample the bind pose at texel centres."""
    grid = uv * np.array([width, height]) - .5
    owner = np.full((height, width), -1, dtype=np.int32)
    bary = np.zeros((height, width, 3), dtype='f4')
    for i, corners in enumerate(tris):
        a, b, c = grid[corners]
        ax, ay = a - c
        bx, by = b - c
        det = ax * by - ay * bx
        if abs(det) < 1e-7:
            continue
        left, top = np.maximum(np.ceil(np.minimum(np.minimum(a, b), c)).astype(int), 0)
        right, bottom = np.minimum(np.floor(np.maximum(np.maximum(a, b), c)).astype(int) + 1, [width, height])
        if left >= right or top >= bottom:
            continue
        dx = np.arange(left, right)[None, :] - c[0]
        dy = np.arange(top, bottom)[:, None] - c[1]
        w0 = (dx * by - dy * bx) / det
        w1 = (dy * ax - dx * ay) / det
        w2 = 1. - w0 - w1
        valid = np.minimum(np.minimum(w0, w1), w2) >= -1e-6
        owner[top:bottom, left:right][valid] = i
        bary[top:bottom, left:right][valid] = np.stack([w0[valid], w1[valid], w2[valid]], axis=1)
    return owner, bary


def atlas(pos, uv, nrm, tan, tris, maps):
    h, w = maps[0].shape[:2]
    if (w, h) != (1024, 1024) or any(m.shape[:2] != (h, w) for m in maps):
        raise ValueError("Expected the fitted 1024px ewe, not the raw source")
    owner, bary = rasterize(uv, tris, w, h)
    empty = owner < 0
    iy, ix = np.nonzero(~empty)
    verts = tris[owner[iy, ix]]

    def interpolate(values):
        return np.einsum('ij,ijk->ik', bary[iy, ix], values[verts], optimize=True)

    layers = dress(interpolate(pos) * 1000., unit(interpolate(nrm)), interpolate(tan), maps, iy, ix)
    # Dilate chart islands for ears, legs and mipmaps. Do not repeat the
    # texture from the opposite side of the sheet.
    dist, nearest = ndi.distance_transform_edt(empty, return_indices=True)
    padding = [([128, 128, 255], 4), ([159, 140, 123], 14), ([255, 227, 0], 9)]
    for rgb, (fallback, reach) in zip(layers, padding, strict=True):
        out = np.empty((h, w, 3), dtype='f4')
        out[iy, ix] = rgb
        pad = out[nearest[0][empty], nearest[1][empty]]
        weight = smooth(reach + 7, reach, dist[empty]).astype('f4')
        out[empty] = mix(fallback, pad, weight)
        encoded = io.BytesIO()
        Image.fromarray(np.clip(np.rint(out), 0, 255).astype('u1')).save(encoded, format='PNG', compress_level=8)
        yield encoded.getvalue()


def weave(path):
    raw = path.read_bytes()
    head_len = struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:20 + head_len])
    data = memoryview(raw)[28 + head_len:]
    mesh = doc['meshes'][0]['primitives'][0]
    mat = doc['materials'][mesh.get('material', 0)]
    pbr = mat['pbrMetallicRoughness']
    slots = [mat['normalTexture'], pbr['baseColorTexture'], pbr['metallicRoughnessTexture']]
    images = [doc['images'][doc['textures'][s['index']]['source']]['bufferView'] for s in slots]

    def view(index):
        item = doc['bufferViews'][index]
        return data[item.get('byteOffset', 0):][:item['byteLength']]

    def accessor(index):
        a = doc['accessors'][index]
        dims = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        dtype = np.dtype({5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}[a['componentType']])
        stride = doc['bufferViews'][a['bufferView']].get('byteStride', dims * dtype.itemsize)
        return np.ndarray((a['count'], dims), dtype=dtype, buffer=view(a['bufferView']),
                          offset=a.get('byteOffset', 0), strides=(stride, dtype.itemsize))

    attributes = [accessor(mesh['attributes'][n]) for n in ('POSITION', 'TEXCOORD_0', 'NORMAL', 'TANGENT')]
    triangles = accessor(mesh['indices']).reshape(-1, 3)
    rgb = [np.asarray(Image.open(io.BytesIO(view(n))).convert('RGB'), dtype='f4') for n in images]
    textures = dict(zip(images, atlas(*attributes, triangles, rgb), strict=True))
    # Copy all non-texture views byte for byte. The rig, action channels,
    # tangents and vertex order must also be the ones the VAT baker sees.
    packed = bytearray()
    for index, item in enumerate(doc['bufferViews']):
        payload = textures.get(index, view(index))
        item['byteOffset'] = len(packed)
        item['byteLength'] = len(payload)
        packed.extend(payload)
        packed.extend(b'\0' * (-len(packed) % 4))
    doc['buffers'][0]['byteLength'] = len(packed)
    header = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode()
    header += b' ' * (-len(header) % 4)
    with path.open('wb') as file:
        file.write(struct.pack('<4sIIII', b'glTF', 2, 28 + len(header) + len(packed), len(header), 0x4E4F534A))
        file.write(header)
        file.write(struct.pack('<II', len(packed), 0x004E4942))
        file.write(packed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    weave(parser.parse_args().model)
