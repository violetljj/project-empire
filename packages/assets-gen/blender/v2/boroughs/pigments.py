"""Shared *recipe*, packed per-plot. Only materials actually used are stored.
Pattern scale and edge wear are in the model's local frame, never screen space.
"""
from functools import lru_cache
import struct
import zlib
import numpy as np
from botany import HERBS, herb
from surfaces import cinders, surface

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
    'peacock':'326f71',
    'obsidian':'171b26', 'pool':'388882',
    'potsherd':'99452a', 'unglazed':'ad573c', 'slip':'d9b376', 'celadon':'427668',
    'soot':'564438',
    'mist':'95c7b4',
    'live_coal':'ae431b', 'banked_coal':'682715',
    'porphyry':'874548', 'smalt':'234879', 'bronze':'b4783f', 'purple':'743051',
    'olive_bark':'706052', 'wilding':'697532',
}
EMBERS = {'live_coal', 'banked_coal'}


@lru_cache(None)
def swatch(name, cell):
    base = np.array(list(bytes.fromhex(COLOURS[name])), dtype=float)
    return surface(name, base, cell, list(COLOURS).index(name))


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


def grid(names):
    plants = sorted(set(names) & HERBS)
    unique = sorted(set(names)-HERBS)
    width = max(2*len(plants), int(np.ceil(len(unique)**.5)))
    return unique, width, (len(unique)+width-1)//width, plants


def maps(names, *, cold=False, apron=None, cell=None, guild=None):
    if guild is not None:
        import guild_fabric
    unique, width, tiles, plants = grid(names)
    coals = sorted(set(unique) & EMBERS)
    height = tiles+(2 if plants else 0)
    dims = (width, height)
    if cell is None:
        cell = min(144, max(4, (2048//max(dims))//4*4))
    if cell < 4 or cell % 4:
        raise ValueError('Atlas cell size must be a positive multiple of four')
    if max(dims)*cell > 2048:
        print(f'[art-review] {width*cell}x{height*cell} atlas vs 2048 reference; check residency')
    out = np.zeros((3, height*cell, width*cell, 3), np.uint8)
    # The ironworks swaps state while visible. Preserve the packing of all
    # swatches, including the clinkers, even when the heat goes out.
    fire = np.zeros_like(out[0]) if coals and not cold else None
    centres = {}
    for i, key in enumerate(unique):
        r, c = divmod(i, width)
        # Course registration uses the full logical grid. Guild packing
        # maps these unit cells to physical swatches after projection.
        centres[key] = c+.5, r+.5
        c, r, span = guild[key] if guild is not None else (c, r, 1)
        x, y, size = int(c*cell), int(r*cell), int(span*cell)
        box = np.s_[y:y+size, x:x+size]
        if key == 'apron':
            patch = apron(size)
        elif key.startswith('folio_'):
            from folio_leaf import sheet
            patch = sheet(key, size)
        elif guild is not None and key in ('umber_tile', 'slate'):
            from guild_glaze import fired
            patch = fired(key, size)
        elif guild is not None and key in guild_fabric.FINISHES:
            pigment = np.array(list(bytes.fromhex(COLOURS[key])), dtype=float)
            patch = guild_fabric.finish(key, pigment, size)
        else:
            patch = swatch(key, size)
        out[(slice(None), *box)] = patch
        if key in EMBERS:
            albedo, glow = cinders(cell, key == 'live_coal', cold)
            out[0][box] = albedo
            if fire is not None:
                fire[box] = glow
    if not plants:
        return [png(m) for m in out]+([png(fire)] if fire is not None else []), centres, dims
    coverage = np.full((height*cell,width*cell,1),255,np.uint8)
    for i, key in enumerate(plants):
        box = np.s_[tiles*cell:,(2*i)*cell:(2*i+2)*cell]
        pigment, alpha = herb(key, 2*cell)
        out[0][box], coverage[box][...,0] = pigment, alpha
        dy, dx = np.gradient(pigment[:,:,1].astype(float))
        out[1][box] = np.clip(np.dstack((128-dx*.52,128-dy*.52,253+0.*dx)),53,253)
        out[2][box] = (245,237,0)
        centres[key] = i*2+1, tiles+1
    maps_png = [png(np.concatenate((out[0],coverage),axis=2)), png(out[1]), png(out[2])]
    if fire is not None:
        maps_png.append(png(fire))
    return maps_png, centres, dims
