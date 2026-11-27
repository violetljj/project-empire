"""Shared plot fitting, stone borders and PBR export for the M9D landmark recipes."""
from math import cos, sin

from building_craft import palette
from common_utils import export_glb, make_pbr_material, reset_scene
from gen_courts import paintbox
from gen_guilds import GuildGeometry, guild_palette
from gen_wave6_civ_houses import DYES, PROFILES
from gen_wave6_royal_ages import COLORS, SURFACE
from generator_cli import selected_assets
from pbr_craft import finish_pbr
from royal_masonry import spun


def export_landmarks(directory, only, recipes):
    profiles = SURFACE | PROFILES | {
        'silt':'earth', 'verge':'earth', 'paving':'stone', 'sand':'earth', 'lichen':'earth',
        'roof_blue':'shingle', 'blue_lip':'shingle', 'smoke':'stone', 'brick':'masonry',
        'glass_red':'glass_red', 'glass_blue':'glass_blue', 'glass_amber':'amber',
        'cinder':'granite', 'boiler':'armour', 'water':'water', 'fire_glow':'flame',
        'satin_gilt':'satin_gilt',
    }
    colors = COLORS | DYES | {'blue_lip':'596d81','roof_blue':'374963','brick':'9b4a38',
                              'cinder':'413e40','boiler':'495356','satin_gilt':'e9b858',
                              'water':'dfeded'}
    for recipe,tiles,soil in selected_assets(recipes,only,key=lambda entry:entry[0].__name__):
        name = recipe.__name__
        reset_scene()
        g = GuildGeometry()
        stone_verge(g,tiles,soil,len(name))
        verge_end = len(g.verts)
        recipe(g)
        g.cull_interior()
        fit_stone_verge(g, tiles, verge_end)
        obj = g.object(name, guild_palette() | paintbox() | palette(colors), ao=True)
        coatings = {}
        used = [profiles[ink] for ink in g.materials]
        for ink,rgb,strength in [('flame',(1,.23,.026,1),1.45),('lamp_silk',(1,.16,.045,1),.72),
                                 ('glass_red',(.88,.09,.041,1),.76),('glass_blue',(.14,.37,.78,1),.46)]:
            if ink in used:
                coatings[ink] = make_pbr_material('MAT_'+ink.upper(),rgb,.4,emission_color=rgb,emission_strength=strength)
        if 'water' in used:
            coatings['water'] = make_pbr_material('MAT_POOL_WATER',(.069,.49,.54,1),roughness=.12,metallic=.22,specular_ior=.66)
        if 'satin_gilt' in used:
            coatings['satin_gilt'] = make_pbr_material(
                'MAT_SATIN_GILT', (.94,.64,.235,1), roughness=.39, metallic=.50)
        finish_pbr(obj,used,emissive_materials=coatings)
        obj.data.calc_loop_triangles()
        triangles = len(obj.data.loop_triangles)
        if triangles > 8500:
            raise ValueError(f'{name}: {triangles} triangles exceed 8500')
        export_glb(str(directory/(name+'.glb')),export_yup=True,
                   export_vertex_color='ACTIVE',export_tangents=True)
        print(f'{name}: {triangles} triangles',flush=True)


def fit_stone_verge(g, tiles, verge_end):
    """Reserve 8 cm on each edge and keep architectural proportions and ground contact."""
    radius = tiles / 2
    # Long eaves or standards may overhang the original plot. Bring the superstructure
    # inside its stone verge; keep the verge at its exact, centered design width.
    reach = max(max(abs(v.x), abs(v.y)) for v in g.verts[verge_end:])
    if reach > radius:
        s = radius / reach
        for v in g.verts[verge_end:]:
            v.x *= s
            v.y *= s
            v.z = .075 + (v.z - .075) * s
    ground = min(v.z for v in g.verts)
    scale = (radius - .08) / radius
    for v in g.verts:
        v.z -= ground
        v *= scale


def stone_verge(g, tiles, soil, seed):
    # The broadest ring is at ground level. Split stone shoulders, a sloping
    # rim and a gap in the flagstones mark the threshold without a square lip.
    rim = [(-.84,-.96),(-.44,-1),(-.12,-.98),(.31,-.96),(.72,-.98),(.96,-.79),
           (1,-.43),(.97,-.12),(.99,.36),(.92,.79),(.70,.98),(.27,.96),
           (-.12,1),(-.55,.98),(-.83,.90),(-.97,.71),(-.96,.37),(-1,-.07),(-.98,-.60)]
    def ring(r, h, rough):
        return [(r*x,r*y,h+rough*cos(i*2.13+seed)) for i,(x,y) in enumerate(rim)]
    r = tiles/2
    g.rings([ring(r,0,0),ring(r-.018,.032,.007),ring(r-.093,.075,0)],
            ['silt'] + ['mossstone' if i%4==0 else soil for i in range(len(rim))] + [soil]*(len(rim)+1))
    for i,(x,y) in enumerate(rim):
        if y < -.8 and abs(x)<.5: continue
        a,b = (r-.074)*x, (r-.074)*y
        spun(g,a,b,[(.030,.063),(.063,.073),(.081+.018*sin(i+seed),.044)],
             5,['mossstone','stone' if i%3 else 'lichen'],i*1.32)
