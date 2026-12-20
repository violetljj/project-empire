"""Small tactile surfaces for the building atlas, evaluated only at authoring time.

The shared stone, lime, timber and cloth scans supply real wear. Courses, cut
marks and seams are a separate, coarser signal: pores disappear at 30 px/tile.
Keep the lighting out of the albedo. +U runs with the beam or along a tile row,
+V goes down the wall. A swatch is sampled inside its own gutter, never tiled.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np


LIBRARY = Path(__file__).resolve().parents[3]/'materials/shared'
FIELDSTONE = {'quarry', 'sill', 'fossil', 'chalk', 'plaster'}
TIMBER = {'tar', 'oak', 'cut', 'shade', 'oxblood', 'olive_bark'}
MASONRY = {'stone', 'brick', 'lime', 'sand', 'snow'}
TILES = {'slate', 'jade', 'moss_tile', 'umber_tile', 'terra', 'coal', 'peacock'}
WOVEN = {'linen', 'felt', 'madder', 'indigo', 'bluecloth', 'team', 'wine', 'smoke', 'honey', 'purple'}
FIRED = {'potsherd', 'unglazed', 'slip', 'celadon'}


def pitch(name):
    """Vertical repetition in a 144 px gauge. Also used to phase adjoining UVs."""
    if name == 'brick':
        return 6.35
    if name in ('stone', 'lime'):
        return 11.9
    if name in ('peacock', 'jade'):
        return 7.8
    return 9.4 if name in TILES else 0.


def hash2(x, y):
    a = np.sin(x*127.83+y*311.23)*47123.763
    return (a-np.floor(a))-.5


def noise(x, y):
    a, b = np.floor(x), np.floor(y)
    u, v = x-a, y-b
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    return (1-v)*((1-u)*hash2(a, b)+u*hash2(a+1, b))+v*((1-u)*hash2(a, b+1)+u*hash2(a+1, b+1))


def sat(a):
    return np.clip(a, 0., 1.)


@lru_cache(None)
def sample(key, size):
    """Read each shared, unlit map once per publication. Keep data channels linear."""
    import bpy

    def channel(name):
        im = bpy.data.images.load(str(LIBRARY/key/(name+'.png')), check_existing=False)
        try:
            im.colorspace_settings.name = 'Non-Color'
            im.scale(size, size)
            buf = np.empty(size*size*4, np.float32)
            im.pixels.foreach_get(buf)
            # Blender's pixel arrays start in the bottom left. PNG and the
            # building UVs both start in the top left.
            return buf.reshape(size, size, 4)[::-1, :, :3].astype(float)*255.
        finally:
            bpy.data.images.remove(im)

    dye, normal, orm = map(channel, ('basecolor', 'normal', 'orm'))
    dye -= dye.mean((0, 1))
    # Library normals have +Y up. The published tangent's bitangent points
    # down (+V). Re-centre scanner bias before combining slopes.
    slope = (normal[:, :, :2]-normal[:, :, :2].mean((0, 1)))*[1/128, -1/128]
    return dye, slope, orm


def dressing(name, x, y, grain):
    """Stagger joints. Distinguish broad water-worn ashlar from fired brick."""
    brick = name == 'brick'
    h, w = pitch(name), (13.6 if brick else 22.)
    edge = noise(x*.32, y*.35)
    v = (y+.42*grain+.85*noise(x*.07, y*.09)+edge*.5)/h
    row = np.floor(v)
    u = (x+grain*.38+noise(x*.084, y*.13)*1.6)/w+row*.48+hash2(row, 1)*.17
    unit = hash2(np.floor(u), row)
    seam = np.minimum((.5-np.abs(u % 1-.5))*w, (.5-np.abs(v % 1-.5))*h)
    chip = sat((.23+edge+grain)*1.7)*np.maximum(.0, .4-unit)
    # A shallow pale mortar line inside a wider worn bevel, not black grout.
    lip = sat((2.08+.8*edge+chip-seam)*.56)
    trough = sat((1.24+.38*grain-seam)*1.5)
    face = (.22 if brick else .26)*unit-.20*lip+(.17 if brick else .082)*trough-.13*chip*lip
    depth = .22*unit-.54*lip-.25*trough-.32*chip*lip
    return face, depth, unit


def shingles(name, x, y, grain):
    glazed = name in ('peacock', 'jade')
    pantile = name in ('terra', 'jade', 'peacock')
    h, w = pitch(name), (6.8 if glazed else 8.5 if pantile else 12.1)
    v = (y+.25*grain+.67*noise(x*.084, y*.118))/h
    row = np.floor(v)
    u = (x+.23*grain+.53*noise(x*.07, y*.04))/w+row*(.045 if pantile else .47)
    tile = hash2(np.floor(u), row)
    across, down = u % 1, v % 1
    crown = -np.cos(across*2*np.pi) if pantile else .2*np.sin(2*np.pi*across)
    side = sat(1.12-(.5-np.abs(across-.5))*w)
    lap = sat(1.05-down*h*.48)
    rim = sat(1.05-(1.-down)*h*.91)
    value = .29*tile-.135*side-.255*lap+.085*rim+.061*crown+.071*(down-.5)
    height = .30*crown+.52*down-.25*side-.33*lap
    return value, height, tile, side+lap


def grainline(x, y, seed, tide):
    """A long split follows the fibres around a knot, not across the post."""
    a = x-47.-hash2(seed, 20.)*54.
    b = y-58.-hash2(seed, 27.)*66.
    radial = np.hypot(a*.52, b)
    bend = b*16./(1.+radial**1.6)
    q = y+bend+noise(x*.042, y*.063)*2.3+1.1*tide
    knot = np.sin(radial*2.68)*sat(1.-radial/8.)
    dark = sat(1.-radial/4.3)
    ring = np.sin(q*1.88+.45*np.sin(x*.08))
    scar = noise(x*.062+seed, q*.64)
    split = sat((noise(x*.027+seed, q*.88)-.205)*5.)
    fibre = .052*ring+.34*scar-.23*split+.1*knot-.31*dark
    return fibre, .094*ring+.31*scar-.41*split+.14*knot, split


def cinders(size, live, cold):
    """Same cracked coke, first incandescent, then buried in its own ash."""
    y, x = np.mgrid[:size, :size].astype(float)*144./size
    tide = noise(.081*x, .09*y)
    fissure = sat(1.-np.abs(noise(.135*x+tide, .164*y))*22.)
    dust = noise(.47*x, .45*y)
    clinker = sat(.63+.71*tide+.37*dust+.65*fissure)
    ash = sat(.38+.53*dust-.52*tide-.22*fissure)
    if cold:
        colour = [48., 40., 36.]+ash[..., None]*[92., 89., 84.]
        return colour, None
    colour = [48., 24., 21.]+clinker[..., None]*([126., 47., 17.] if live else [67., 19., 10.])
    # The texture is sRGB, with a linear 3.5 × orange multiplier in glTF.
    flame = (.65+.35*clinker) if live else (.07+.69*clinker**2)
    glow = flame[..., None]*([255., 230., 211.] if live else [241., 101., 59.])
    return colour, glow


def surface(name, base, size, seed):
    y, x = np.mgrid[:size, :size].astype(float)
    grain = hash2(x+seed, y)
    x *= 144./size
    y *= 144./size
    pocks = noise(x*.46+seed, y*.43)
    tide = noise(x*.04+seed, y*.046)
    rain = noise(.18*x+seed, .032*y)
    shade = .14*tide+.063*grain+.055*pocks
    height = .047*grain+.095*pocks
    metal, rough = 0., 224.
    hue = .71*tide
    scan, weight = None, 1.
    if name in TILES:
        value, relief, block, seams = shingles(name, x, y, grain)
        height += relief
        shade += value
        if name == 'peacock':
            base *= [.81, .914, .927]
        else:
            base *= .84
        rough = (133. if name in ('peacock', 'jade') else 188.)+seams*36-23.*block
        hue = tide+.89*block
        scan, weight = ('tile_terracotta' if name in ('terra', 'umber_tile') else 'tile_slate'), .26
    elif name in MASONRY | FIELDSTONE:
        base *= .945
        if name in ('stone', 'lime', 'brick'):
            panel, relief, unit = dressing(name, x, y, grain)
            shade += panel
            height += relief
            hue += (.95 if name == 'brick' else .68)*unit
            scan, weight = 'plaster_clay' if name == 'brick' else 'terrain_mediterranean_rock', .46
        elif name in ('quarry', 'sill'):
            # Uncoursed fieldstone in foundations; larger dressed capstones.
            scan, weight = ('stone_rough', 1.10) if name == 'quarry' else ('stone_ashlar', 1.04)
            shade += .08*rain
        else:
            scan, weight = ('plaster_clay', .75) if name == 'sand' else ('plaster_lime', 1.23)
            wash = noise(y*.075+tide*.7, x*.032+seed)
            leach = sat(3.2*(rain-.17+.21*tide))
            pores = sat((.65*grain+pocks-.37)*3.15)
            shade += .13*wash-.102*leach-.145*pores+.055*rain
            height += .28*wash-.22*pores-.061*leach
            hue += .63*leach-.42*wash
            if name == 'plaster':
                base *= [1.008, 1.036, 1.065]
        rough = 225.-24.*rain+14.*pocks
    elif name == 'olive_bark':
        # Use the grain axis of the living limb, not a sawn plank.
        scan, weight = 'wood_bark', .89
        ridge = noise(.045*x, .36*y+1.2*tide)
        crack = sat(4.5*(ridge+.43*grain-.236))
        shade += .43*ridge-.48*crack
        height += .53*ridge-.29*crack
        hue += tide
        rough = 223.+17.*crack
    elif name in TIMBER:
        scan, weight = ('wood_planed' if name == 'cut' else 'wood_old_planks'), .98
        fibre, relief, checks = grainline(x, y, seed, tide)
        shade += fibre
        height += relief
        hue += .59*rain+.53*checks
        base *= .837
        rough = 192.+checks*29.-26.*tide
    elif name == 'reed':
        stalk = noise(.78*x+tide, .068*y)
        tuft = noise(.24*x+.36*tide, .044*y)
        fringe = (y+3.*noise(x*.33, y*.19)+tuft*4.) % 26
        hang = sat(1.-fringe/5.)
        shade += .43*stalk+.22*tuft-.19*hang
        height += .48*stalk+.31*tuft-.37*hang
        hue += tuft
        scan, weight = 'thatch_straw', .50
    elif name in WOVEN:
        weave = np.cos(x*2.14)*np.cos(y*2.67)
        drape = np.sin(x*.32+2.*rain+.08*y)
        shade += .052*weave+.057*drape+.067*rain
        height = .029*weave+.085*drape+.022*pocks
        rough = 236.
        scan, weight = ('cloth_felt' if name == 'felt' else 'cloth_linen'), .48
    elif name == 'pool':
        # A shallow reflecting basin. Tarnished brass is kept out of the water.
        ripple = noise(.053*x, .29*y+.55*tide)+.56*noise(.128*x, .61*y)
        sun = sat(5.*(ripple-.31))
        shade = .18*tide+.23*ripple
        height = .26*ripple+.17*tide
        hue = .23*tide-.21*rain
        base = base+sun[..., None]*[63., 59., 34.]
        rough = 95.+27.*ripple
    elif name == 'obsidian':
        # Sharp flakes in a glassy black matrix. Fracture ridges take a
        # blue-grey reflection; they are a dielectric, never black chrome.
        scar = noise(.093*x+.13*y, .051*y)+.21*tide
        ripple = np.sin(.52*np.hypot(.62*x+13., y-27.)+3.*scar)
        glint = sat(1.-np.abs(scar-.22)*20.)
        shade = .34*scar+.10*ripple
        hue = -.21*tide
        height = .042*ripple+.056*glint+.11*scar
        base = base+glint[..., None]*[14., 20., 25.]
        rough = 92.+22.*scar+15.*ripple
    elif name == 'smalt':
        # Tesserae tilt independently in the lime bed. Keep the colour on
        # the glass side of the joint; the exposed binding is nearly matte.
        a, b = (x+.84*rain)/4.9, (y+.71*pocks)/5.3
        gap = sat(8.*(np.maximum(abs(a%1.-.5), abs(b%1.-.5))-.38))
        fleck = hash2(a//1., b//1.)
        height += .53*fleck-.32*gap
        shade += .53*fleck+.31*gap
        hue += .71*fleck+.94*gap
        rough = 123.+53.*fleck+89.*gap
    elif name == 'porphyry':
        seam = sat(1.-27.*abs(tide+.13*rain+.21*pocks-.08))
        crystal = sat((.49*pocks+.83*grain-.318)*5.5)
        shade += .31*tide-.09*rain
        base = base+(seam*.33+crystal*.54)[..., None]*[115., 126., 113.]
        rough = 158.+36.*rain
    elif name in ('live_coal', 'banked_coal'):
        height += .23*pocks-.12*rain
        rough = 238.
    elif name == 'soot':
        ash = sat((tide+.32*grain+.48*rain-.07)*3.2)
        base = base+ash[..., None]*[59., 64., 69.]
        shade += .19*pocks+.246*rain+.21*tide
        height += .24*pocks+.19*rain
        rough = 231.
        scan, weight = 'plaster_clay', .67
    elif name in FIRED | {'clay'}:
        # Fine slip rings, worn pigment and the darker belly of fired clay.
        drag = np.sin(y*1.14+tide+.055*x)*(.38+tide)
        glaze = name == 'celadon'
        shade += .086*drag+.15*tide-.067*pocks
        height += .055*drag+.026*rain
        rough = (122. if glaze else 207.)+31.*rain
        hue += .52*tide
        if name == 'clay':
            scan, weight = 'plaster_clay', .52
    elif name in ('gold', 'iron', 'copper', 'bronze', 'turquoise', 'porcelain'):
        # Oxide is a dielectric, not a uniformly glossy blue metal.
        tarnish = sat((.19+tide+.42*pocks)*2.55)
        if name in ('gold', 'iron', 'copper', 'bronze'):
            clean = 1.-tarnish
            if name == 'gold':
                clean = .59+.41*clean
            if name == 'copper':
                clean *= .45
            if name == 'bronze':
                base = base+tarnish[..., None]*[-87., -5., 39.]
            metal = 220.*clean
            rough = 100.+105.*tarnish
            shade += .12*clean-.092*tarnish
            hue += 1.34*clean
            scan, weight = ('metal_iron' if name == 'iron' else 'metal_copper'), .39
        else:
            rough = 126.+35.*tarnish
            hue += .82*rain
        height *= .74
    elif name in ('chestnut', 'grey_mare', 'dun', 'mane'):
        nap = noise(x*.24, y*.94+tide)
        shade = .13*tide+.11*nap+.043*grain
        height = .042*nap+.023*grain
        hue = .29*tide
        rough = 185.
    colour = base*(1.+shade[..., None])+hue[..., None]*[19., 2., -22.]
    gy, gx = np.gradient(height)
    slope = -np.stack([gx, gy], axis=2)*(.88*size/144.)
    ao = 247.+np.minimum(height, 0.)*64.
    rough = rough+12.*tide-7.*grain
    if scan:
        dye, detail, orm = sample(scan, size)
        colour += weight*dye
        slope += .82*weight*detail
        ao -= (255.-orm[:, :, 0])*.46*weight
        micro = orm[:, :, 1]
        rough += .66*weight*(micro-micro.mean())
    if name == 'team':
        # building_atlas::vertex_colours divides out a neutral 232 sRGB
        # swatch. Keep folds, but do not shift the player's hue.
        light = colour.mean(axis=2)
        neutral = (232.+.72*(light-light.mean())).clip(191., 255.)
        colour = np.repeat(neutral[..., None], 3, axis=2)
    normal = np.dstack([slope, np.ones_like(x)])
    normal = 127.5+127.5*normal/np.linalg.norm(normal, axis=2, keepdims=True)
    orm = np.stack([ao, np.clip(rough, 78., 251.), np.broadcast_to(metal, x.shape)], axis=2)
    return tuple(np.clip(np.rint(a/q)*q, 0, 255).astype(np.uint8)
                 for a, q in [(colour, 3), (normal, 4), (orm, 5)])
