"""Fit each sculpt to its tile envelope and bake the actual surface swatches into one atlas."""
from importlib import import_module

from building_craft import Joinery
from hero_royal import PROFILE
from pbr_craft import finish_pbr
from royal_masonry import royal_palette


# Module, occupied tiles and authored triangle range, before glTF compression.
CIVILIZATION_LANDMARKS = {
    'chapter_house': ('courts', 3, 32000, 48000),
    'ovoo_pasture': ('east', 2, 28000, 44000),
    'imperial_academy': ('east', 3, 34000, 50000),
    'caravanserai_palace': ('courts', 3, 34000, 50000),
    'mead_hall': ('iron', 3, 32000, 48000),
    'aqueduct_cistern': ('courts', 2, 30000, 45000),
    'sun_pyramid': ('east', 3, 34000, 50000),
    'steam_foundry': ('iron', 3, 34000, 50000),
}
RECIPES = CIVILIZATION_LANDMARKS | {
    'granary': ('guild', 2, 22000, 32000),
    'guild_hall': ('guild', 3, 26000, 36000),
    'arsenal': ('iron', 3, 26000, 36000),
    'keep_tower': ('keep', 2, 26000, 36000),
}


def make_building(name):
    module, tiles, minimum, maximum = RECIPES[name]
    workshop = import_module('m18_w2_civ_landmarks_' + module)
    g = Joinery()
    getattr(workshop, name)(g)
    x, y, z = zip(*g.verts)
    sx, sy = max(x) - min(x), max(y) - min(y)
    scale = (tiles - .18) / max(sx, sy)
    cx, cy, floor = (min(x) + max(x))/2, (min(y) + max(y))/2, min(z)
    for point in g.verts:
        point.x, point.y, point.z = (point.x - cx)*scale, (point.y - cy)*scale, (point.z - floor)*scale

    pigments = royal_palette()
    pigments['cord'] = pigments['linen']
    surfaces = PROFILE.copy()
    for tag, (pigment, surface) in workshop.PAINT.items():
        srgb = [int(pigment[i:i+2], 16)/255 for i in (0, 2, 4)]
        linear = [c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in srgb]
        pigments[tag] = (pigments['stone'][0], (*linear, 1))
        surfaces[tag] = surface
    obj = g.object(name, pigments, ao=True)
    profiles = [surfaces[tag] for tag in g.materials]
    finish_pbr(obj, profiles, texture_size=1024)
    obj.data.calc_loop_triangles()
    count = len(obj.data.loop_triangles)
    if not minimum <= count <= maximum:
        raise ValueError(f'{name}: {count} triangles, expected {minimum}–{maximum}')
    print(f'[M18-W2] {name}: {count:,} triangles', flush=True)
