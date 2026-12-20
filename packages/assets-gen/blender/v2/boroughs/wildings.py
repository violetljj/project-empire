"""A few low self-seeded plants in sheltered pockets, never a ring of grass.

An opaque folded leaf with a lighter tip is readable at grazing angles. No
extra material, transparency or wind pass. Keep clear of the public right of
way, the threshing floor, moving parts and working fires.
"""
from math import cos, sin, tau
from random import Random

import numpy as np


# Open access from the front of every plot; prefer a single broken spray on
# one side. Quays, military camps and the tiny repeating wall bays stay bare.
GARDENS = {
    'house', 'market', 'monastery', 'university', 'town_center', 'guild_hall',
    'mead_hall', 'imperial_academy', 'madrasa_dome', 'caravanserai_palace',
    'pagoda_beacon', 'ward_workshop', 'oasis_well', 'aqueduct_cistern',
    'terraced_vineyard', 'olive_estate', 'runestone_circle', 'granary',
    'barracks', 'theme_barracks', 'treasury_vault', 'keep_tower',
}


def spray(k, rng, centre, scale, leaves):
    angle = rng.random()*tau
    x, y = centre
    for i in range(leaves):
        angle += 2.4+rng.uniform(-.17, .17)
        u, v = cos(angle), sin(angle)
        size = scale*rng.uniform(.73, 1.13)
        spread = size*(.94-.63*i/leaves)
        high = size*(.33+.85*i/leaves)
        width = size*rng.uniform(.11, .239)
        bend = rng.uniform(-.18, .18)*size

        def point(s, t, h):
            return (x+spread*u*s-v*t, y+spread*v*s+u*t, .021+h*high)

        k.panel([point(0., 0., 0.), point(.46, -width, .82),
                 point(1., bend, .7+.47*i/leaves), point(.45, width, .82)], 'wilding')


def settle(k, court, room):
    if not court or court.role not in GARDENS or room < 32:
        return
    rng = Random(court.seed)
    w, d = court.side
    if min(w, d) < 1.9:
        return
    # Choose a pocket alongside shelter. Score against low architecture, not
    # the rim of the apron or the far end of a cantilevered beam.
    xyz = np.asarray(k.verts)
    feet = xyz[(xyz[:, 2] > .06) & (xyz[:, 2] < .44), :2]
    if not len(feet):
        return
    candidates = []
    for side in [-1, 1]:
        for _ in range(12):
            x = side*(.5*w-rng.uniform(.19, .32))
            y = rng.uniform(-.34, .22)*d
            for p in [(x, y), (rng.uniform(.22, .36)*w*side, -.5*d+.213)]:
                if p[1] < -.29*d and abs(p[0]-court.entry) < .48:
                    continue
                distance = np.sqrt(np.min(np.sum((feet-p)**2, axis=1)))
                if distance > .091:
                    candidates.append((abs(distance-.23)+rng.random()*.066, p))
    if not candidates:
        return
    scale = .146 if court.style in ('desert_oasis', 'steppe_nomad') else .19
    x, y = min(candidates)[1]
    along = abs(x)/w < abs(y)/d
    for i, factor in enumerate([1., .76, .42, .57, .34]):
        leaves = [11, 9, 6, 7, 5][i]
        if room < 2*leaves:
            break
        drift = [0., .135, .232, -.12, -.184][i]
        scatter = rng.uniform(-.05, .05)
        root = (x+drift, y+scatter) if along else (x+scatter, y+drift)
        radius = scale*factor
        if abs(root[0])+1.18*radius >= w*.5 or abs(root[1])+1.18*radius >= d*.5:
            continue
        spray(k, rng, root, radius, leaves)
        room -= 2*leaves


def register(labels, face, origin, tex, dims):
    # The centre vein runs root to tip. Share a swatch among shoots of
    # varying hue, from cool outer leaves to a handful of new golden tips.
    leaves = labels == 'wilding'
    if not leaves.any():
        return
    rng = np.random.default_rng(821)
    dots = np.array([[0., .44], [-.088, -.04], [0., -.45], [.088, -.04]])
    middle = origin[leaves].copy()
    middle[:, 0] += rng.uniform(-.35, .35, len(middle))
    tex[leaves[face]] = (middle[:, None, :]+dots).reshape(-1, 2)/dims
