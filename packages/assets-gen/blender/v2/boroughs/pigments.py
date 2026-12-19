"""Shared *recipe*, packed per-plot. Only materials actually used are stored.
Pattern scale and edge wear are in the model's local frame, never screen space.
"""
from functools import lru_cache
import struct
import zlib
import numpy as np
from botany import HERBS, herb

COLOURS = {
    'shade':'312527', 'tar':'4e3429', 'oak':'885639', 'cut':'bb8956',
    'gold':'da9b46', 'stone':'958779', 'chalk':'d0b89a', 'plaster':'e8d0a7',
    'clay':'ab5533', 'slate':'536170', 'jade':'557c63', 'reed':'bb9253',
    'linen':'e5cda5', 'madder':'b54d32', 'indigo':'374a72', 'team':'dedbce',
    'leaf':'50642f', 'sage':'94a65e', 'blossom':'efe6c1', 'herb':'995f95',
    'copper':'518780', 'turf':'878934', 'sand':'c89a5d', 'loam':'836447',
    'straw':'d9a548', 'moss_tile':'58685e', 'umber_tile':'965839', 'lime':'c9ac7f',
    'oxblood':'883b2b', 'bluecloth':'2f4365', 'honey':'d89641', 'quarry':'b5a891',
    'sill':'877864', 'fossil':'dfc89c', 'brick':'984931', 'iron':'474344',
    'wine':'792e41', 'felt':'dfc69d', 'coal':'454751', 'terra':'b75d41',
    'porcelain':'e3e1d1', 'turquoise':'358782', 'smoke':'657a83', 'spice':'d86e2b',
    'amber':'ffb343', 'rose':'c74c61', 'snow':'e3d8bf',
    'chestnut':'aa5737', 'grey_mare':'e6d6be', 'dun':'bb8450', 'mane':'302326',
}
TIMBER = {'tar', 'oak', 'cut', 'shade', 'oxblood'}
MASONRY = {'stone', 'brick', 'lime', 'sand', 'snow'}
TILES = {'slate', 'jade', 'moss_tile', 'umber_tile', 'terra', 'coal'}
WOVEN = {'linen', 'felt', 'madder', 'indigo', 'bluecloth', 'team', 'wine', 'smoke', 'honey'}
CELL = 108


def hash2(x, y):
    a = np.sin(x*127.83+y*311.23)*47123.763
    return (a-np.floor(a))-.5


def noise(x, y):
    a, b = np.floor(x), np.floor(y)
    u, v = x-a, y-b
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    return (1-v)*((1-u)*hash2(a, b)+u*hash2(a+1, b)) + v*((1-u)*hash2(a, b+1)+u*hash2(a+1, b+1))


def wall(x, y, material, grain):
    tile = material in TILES
    narrow = material in ('jade', 'terra')
    h, w = (5.2, 4.7 if narrow else 6.5) if tile else ((4.85, 9.5) if material == 'brick' else (6.6, 11.6))
    v = (y+grain*.48+noise(x*.12, y*.08)*.81)/h
    b, dy = np.floor(v), v % 1
    u = (x+grain*.41+np.sin(y*.42)*.32)/w + b*(.08 if narrow else .473)
    a, dx = np.floor(u), u % 1
    warm = hash2(a, b)
    rough_cut = noise(x*.34+2.5, y*.32)
    horizontal = np.minimum(dx, 1-dx)*w
    vertical = np.minimum(dy, 1-dy)*h
    groove = np.clip(1-(np.minimum(horizontal*.91, vertical)+rough_cut*.62)/1.26, 0., 1.)
    if tile:
        ridge = np.cos(dx*2*np.pi)
        value = .40*warm + .32*(dy-.5) - .34*groove + (.13*ridge if narrow else 0.)
        height = (.68*ridge if narrow else 0.) + dy*.39 - groove*.38
    else:
        # Lighter mortar, rounded worn beds and scattered pinholes. Black channels
        # between unnaturally perfect blocks read as moulded ABS at play zoom.
        pore = np.clip((-grain-rough_cut-.49)*2.1, 0, 1)
        value = .235*warm-.143*groove + .12*rough_cut - .10*pore
        height = warm*.17-groove*.273-.17*pore
    return value, height, warm


@lru_cache(None)
def swatch(name):
    y, x = np.mgrid[:CELL, :CELL].astype(float)
    seed = list(COLOURS).index(name)
    grain = hash2(x+seed, y)
    rock = noise(x*.46+seed, y*.43)
    tide = noise(x*.047+seed, y*.067)
    base = np.array(list(bytes.fromhex(COLOURS[name])), dtype=float)
    value = .19*tide+.16*grain+.147*rock
    relief = .125*grain+.19*rock
    metal, rough = 0, 219
    hue = tide
    if name in TILES | MASONRY:
        shade, height, block = wall(x, y, name, grain)
        value += shade
        relief += height
        bloom = np.maximum(0., noise(.16*x, .072*y+5.)+tide-.33)
        hue = .96*hue+.84*block
        value += bloom*(.17 if name in MASONRY else .25)
        if name in TILES:
            base *= .86
            base[1] += 9.*bloom.mean()
        rough = 202 if name in TILES else 231
    elif name in TIMBER:
        scar = noise(x*.075, y*.72+noise(x*.05, y*.05)*2.)
        split = np.maximum(0., np.sin(y*2.6+np.sin(x*.14)+tide*2.5)-.80)
        value += .41*scar - .60*split
        relief += .34*scar
    elif name in ('chestnut', 'grey_mare', 'dun', 'mane'):
        # Soft directional coat. Stone flecks or the grooves of the timber
        # swatches read as cracks across a pony's muzzle at game scale.
        nap = noise(x*.24, y*.94+tide)
        value = .13*tide+.11*nap+.043*grain
        relief = .042*nap+.023*grain
        hue = .29*tide
        rough = 185
    elif name == 'reed':
        straw = noise(x*.79, y*.09+seed)
        value += .47*straw
        relief += .40*straw
    elif name in WOVEN:
        nap = np.cos(x*2.14)*np.cos(y*2.67)
        value += nap*.10+.077*np.sin(x*.47+np.sin(y*.1))
        relief = .085*nap+.14*rock
        rough = 236
    elif name in ('gold','iron','copper','turquoise','porcelain'):
        metal = {'gold':121, 'iron':106, 'copper':74}.get(name, 8)
        rough = 154 if metal else 148
        hue = 2.8*noise(x*.13, y*.12)
        relief *= .67
    if name in MASONRY or name in {'chalk', 'plaster', 'quarry', 'sill', 'fossil'}:
        # Mineral streaks, lime bloom and dark mineral inclusions across the bed.
        value += .26*noise(x*.093, y*.24) - .11*np.clip(3*(-grain-tide-.45), 0., 1.)
        base *= .943
    elif name in TIMBER:
        base *= .84
    colour = base*(1.+value[..., None]) + hue[..., None]*[19., 2., -22.]
    # Mild microrelief; avoid the hard specular of embossed plastic.
    gy, gx = np.gradient(relief)
    n = np.stack([-gx, gy, np.full_like(gx, 1.73)], axis=2)
    n = 127.5+127.5*n/np.linalg.norm(n, axis=2, keepdims=True)
    orm = np.stack([245+np.minimum(relief, 0.)*63, rough+12*tide-8*grain,
                    np.full_like(x, metal)], axis=2)
    return tuple(np.clip(np.rint(a/q)*q, 0, 255).astype(np.uint8) for a, q in
                 [(colour, 3), (n, 5), (orm, 5)])


def png(a):
    # True-colour PNGs with Sub filtering. A common swatch recipe stays byte
    # identical across incremental builds without borrowing Blender colour management.
    def chunk(code, data):
        return struct.pack('>I', len(data))+code+data+struct.pack('>I', zlib.crc32(code+data))
    h, w, _ = a.shape
    delta = a.copy()
    delta[:, 1:] -= a[:, :-1]
    scan = b''.join(b'\1'+r.tobytes() for r in delta)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6 if a.shape[2] == 4 else 2, 0, 0, 0))+
            chunk(b'IDAT', zlib.compress(scan, 7))+chunk(b'IEND', b''))


def maps(names):
    plants = sorted(set(names) & HERBS)
    unique = sorted(set(names)-HERBS)
    width = max(2*len(plants), int(np.ceil(len(unique)**.5)))
    tiles = (len(unique)+width-1)//width
    height = tiles+(2 if plants else 0)
    dims = (width, height)
    out = np.zeros((3, height*CELL, width*CELL, 3), np.uint8)
    centres = {}
    for i, key in enumerate(unique):
        r, c = divmod(i, width)
        out[:, r*CELL:(r+1)*CELL, c*CELL:(c+1)*CELL, :] = swatch(key)
        centres[key] = c+.5, r+.5
    if not plants:
        return [png(m) for m in out], centres, dims
    coverage = np.full((height*CELL,width*CELL,1),255,np.uint8)
    for i, key in enumerate(plants):
        box = np.s_[tiles*CELL:,(2*i)*CELL:(2*i+2)*CELL]
        pigment, alpha = herb(key, 2*CELL)
        out[0][box], coverage[box][...,0] = pigment, alpha
        dy, dx = np.gradient(pigment[:,:,1].astype(float))
        out[1][box] = np.clip(np.dstack((128-dx*.52,128-dy*.52,253+0.*dx)),53,253)
        out[2][box] = (245,237,0)
        centres[key] = i*2+1, tiles+1
    return [png(np.concatenate((out[0],coverage),axis=2)), png(out[1]), png(out[2])], centres, dims
