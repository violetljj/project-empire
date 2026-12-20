"""One continuous plot-space surface, from worn threshold to verge.

The top and bank share a single atlas cell. No second material, alpha mask,
projected shadow or floating decal. +Y is back; PNG rows run towards the door.
"""
from dataclasses import dataclass
from zlib import crc32

import numpy as np

from surfaces import channels, hash2, noise, sample, sat


SCALE = .892
SOIL = {'farm', 'steppe_pasture'}
WATER = {'oasis_well', 'aqueduct_cistern', 'mill'}
FORGE = {'blacksmith', 'bellows_foundry', 'obsidian_forge'}
YARDS = {'lumber_camp', 'mining_camp', 'war_camp', 'stable', 'archery_range', 'siege_workshop'}


def threshold(k, width, depth, centre, rng):
    """Five worn flags, not five identical blocks. The joints agree at both ends."""
    span = min(.45*width, 1.62)
    lengths = rng.uniform(.61, 1.43, 5)
    joint = centre+span*(np.r_[0., np.cumsum(lengths)]/lengths.sum()-.5)
    skew = rng.uniform(-.016, .016, 6)
    for i in range(5):
        a, b = joint[i]+.007, joint[i+1]-.007
        front = -.427*depth-rng.uniform(.022, .073)*min(1., .56*depth)
        back = -.443*depth+rng.uniform(.064, .124)
        bed = [(a+skew[i], front, .008), (b+skew[i+1], front+.014, .008),
               (b-skew[i+1], back, .008), (a-skew[i], back+.012, .008)]
        k.extrude(bed, (0, 0, rng.uniform(.033, .048)), 'quarry' if i in (1, 3) else 'sill')


def footing(k, name, style, side, role):
    # The four extrema still own the canonical gameplay footprint. Tuck the
    # stone back to meet a sloping earth bank instead of a vertical cut edge.
    seed = crc32(name.removesuffix('_cold').encode()) % 65521
    rng = np.random.default_rng(seed)
    width, depth = side
    low, rim = [], []
    for a, b in [(1, 0), (0, 1), (-1, 0), (0, -1)]:
        for x, y in [(-.78, -.93), (-.53, -.91), (-.25, -.97), (.06, -1),
                     (.23, -.996), (.36, -.92), (.67, -.94), (.83, -.87)]:
            if y != -1:
                y = max(-.993, y+rng.uniform(-.05, .052))
            u, v = width*.5*(a*x-b*y), depth*.5*(b*x+a*y)
            cut = 1.-rng.uniform(.052, .142)/min(width, depth)
            low.append((u, v, 0.))
            rim.append((u*cut, v*cut, .037))
    k.join(low, rim, 'apron')
    for i, p in enumerate(rim):
        k.panel([rim[i-1], p, (0, 0, .037)], 'apron')
    centre = 0.
    if role == 'house' and k.doors:
        # Lowest door in the finished frame, including any translated wings.
        base = min(k.doors, key=lambda f: k.verts[f[0]][2])
        centre = sum(k.verts[j][0] for j in base)/len(base)
    if style != 'steppe_nomad' and role not in SOIL:
        threshold(k, width, depth, centre, rng)
    return Court(style, role, side, seed, centre)


def contact(kit, size, side):
    """Trace the actual foot of plinths, posts, pottery and steps.

    Rasterise low edges only. A broad overhang or a pennant cannot leave a
    water stain on the paving. Dilate in metres, not in texels.
    """
    xyz = np.asarray(kit.verts)
    starts = np.array([f[0] for f in kit.faces])
    ends = np.r_[starts[1:], len(xyz)]
    z = xyz[:, 2]
    rise = np.maximum.reduceat(z, starts)
    faces = (np.minimum.reduceat(z, starts) < .13) & (rise > .045)
    keep = np.repeat(faces, ends-starts)
    other = np.arange(1, len(z)+1)
    other[ends-1] = starts
    take = np.flatnonzero(keep & (z < .13))
    xy = size*(.5+xyz[:, :2]*[SCALE, -SCALE]/side)
    origin = xy[take]
    delta = xy[other[take]]-origin
    delta[z[other[take]] > .18] = 0.
    count = np.ceil(abs(delta).max(axis=1)).astype(int)+1
    edges = np.repeat(np.arange(len(take)), count)
    phase = (np.arange(len(edges))-(count.cumsum()-count)[edges])/count[edges]
    marks = origin[edges]+delta[edges]*phase[:, None]
    x, y = marks.astype(int).clip(0, size-1).T
    ink = np.zeros((size, size))
    ink[y, x] = 1.
    for axis, span in enumerate(side[::-1]):
        sigma = max(1., size*SCALE*.052/span)
        stop = int(np.ceil(2.7*sigma))
        kernel = np.exp(-.5*(np.arange(-stop, stop+1)/sigma)**2)
        ink = np.apply_along_axis(np.convolve, axis, ink, kernel/np.sqrt(kernel.sum()), 'same')
    return sat(ink)


def flags(x, y, seed, grit, wear, pixels):
    """Offset beds of warm paving, with dirt trapped in a few recessed joints."""
    row = (y+.012*grit+.018*noise(4.*x, 6.*y))/.287
    line = np.floor(row)
    course = (x+.019*grit)/(.48+.13*hash2(line, seed))+line*.47+hash2(line, seed+1)
    block = hash2(np.floor(course)+seed, line)
    edge = np.minimum((.5-abs(course % 1.-.5))*.48, (.5-abs(row % 1.-.5))*.287)
    joint = sat(1.2-(edge-.009*grit)/max(.024, 1.28/pixels))
    gap = joint*(1.-.36*wear)
    return block, gap


@dataclass(frozen=True)
class Court:
    style: str
    role: str
    side: tuple
    seed: int
    entry: float

    def bake(self, kit, cell):
        width, depth = self.side
        j, i = np.mgrid[:cell, :cell]
        u, v = ((i+.5)/cell-.5)/SCALE, ((j+.5)/cell-.5)/SCALE
        x, y = u*width, v*depth
        seed = self.seed
        dry = self.style in ('desert_oasis', 'meso_sun', 'steppe_nomad')
        pale = self.style in ('desert_oasis', 'meso_sun', 'byzantine_med')
        field = self.role in SOIL or self.style == 'steppe_nomad'
        scan = 'terrain_desert_track' if dry else 'terrain_dirt_road'
        dye, detail, orm = sample(scan, cell)
        salt = hash2(i+seed, j)
        drift = noise(x*2.9+seed, y*3.25)
        grit = noise(x*18.+seed, y*15.)+.42*salt
        wall = contact(kit, cell, self.side)
        verge = np.minimum((.469-abs(u))*width, (.469-abs(v))*depth)
        # Wear opens out at the street. Keep the dirt shoulder discontinuous,
        # especially where the front traffic has swept the stones clean.
        approach = sat((v+.025)*3.7)
        axis = abs(x-self.entry+.075*drift)
        wear = approach*sat(1.43-axis/(.19+.062*width+.17*approach)+.23*grit)
        damp = sat(.21+1.46*drift+.74*grit+.73*wall-.63*wear)
        earth = sat(.78-3.74*verge+1.31*drift+.63*grit-.57*wear)
        if field:
            earth = np.ones_like(x)
        elif self.role in YARDS:
            earth = sat(earth+.47+.85*drift)
        stone, gap = flags(x+.13, y+.04, seed, grit, wear, cell*SCALE/width)
        soil = np.array([161., 130., 88.] if dry else [133., 108., 78.])
        paving = np.array([184., 157., 119.] if pale else [153., 139., 120.])
        stonework = paving*(1.+.24*stone-.21*gap)[..., None]
        colour = stonework+(soil-stonework)*earth[..., None]
        # Soak under a cistern, coal at a forge. No ink outline on the lot.
        wet = self.role in WATER
        ash = self.role in FORGE
        deposit = sat(.46*wall+.74*damp+.31*earth-.18)*(.4 if dry else 1.)
        tint = ([-37., -38., -29.] if ash else [-42., -18., -14.] if wet else [-24., -8., -19.])
        colour += deposit[..., None]*tint
        colour += dye*(.32+.65*earth[..., None])
        colour *= (1.+.21*grit+.11*drift+.094*wear-.14*wall)[..., None]
        relief = (.24*stone-.44*gap)*(1.-earth)+.18*grit+.17*earth*salt-.08*wear
        gy, gx = np.gradient(relief)
        slope = -np.stack([gx, gy], axis=2)*.82+detail*(.33+.54*earth[..., None])
        ao = 249.-(255.-orm[:, :, 0])*.43-19.*gap*(1.-earth)-22.*wall
        rough = 215.+15.*earth+18.*grit-29.*wear-(57. if wet else 13.)*deposit
        return channels(colour, slope, ao, rough, 0.)
