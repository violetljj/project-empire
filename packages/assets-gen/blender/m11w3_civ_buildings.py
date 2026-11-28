"""Building catalogue and shared export loop for the M11 Wave 3 roster."""
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

from mathutils import Vector
from building_craft import Joinery
from common_utils import export_glb, reset_scene
from gen_m11_cultural import transparent_icon
from generator_cli import selected_assets
from m9c_eco_helpers import finish_building


# Sculpture module, game dimensions in metres (X/Y/Z), exposed triangle budget.
BUILDINGS = {
    'war_camp': ('field', (1.95, 1.95, 1.75), 20000, 30000),
    'treasury_vault': ('treasury', (2.85, 2.85, 3.30), 26000, 38000),
    'stone_bastion': ('field', (2.90, 2.90, 1.95), 28000, 40000),
    'jousting_arena': ('courts', (2.88, 2.84, 1.98), 26000, 38000),
    'khan_ger_fort': ('courts', (2.88, 2.86, 2.27), 26000, 38000),
    'pagoda_beacon': ('scholars', (1.95, 1.95, 3.95), 24000, 36000),
    'madrasa_dome': ('scholars', (2.86, 2.86, 3.12), 26000, 38000),
    'runestone_circle': ('ramparts', (1.90, 1.90, 1.78), 20000, 32000),
    'theodosian_bastion': ('ramparts', (2.90, 2.90, 3.95), 28000, 40000),
    'obsidian_forge': ('industry', (1.90, 1.90, 1.64), 22000, 34000),
    'iron_rail_depot': ('industry', (2.86, 2.84, 2.68), 26000, 38000),
}
FIGURES = ('shield_swordsman','halberdier','hussar_raider','royal_longbowman')
FLEET = ('viking_longboat','treasure_junk','mamluk_dhow','dromon_fire_ship')


def build_structure(name, folder):
    group, size, minimum, maximum = BUILDINGS[name]
    craft = import_module('m18_w2_roster_buildings_' + group)
    geometry = Joinery()
    getattr(craft, name)(geometry)

    # Bake the stone grain, cloth weave and contact shading at final game scale.
    axes = list(zip(*geometry.verts))
    lo, hi = (Vector([fn(values) for values in axes]) for fn in (min, max))
    pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    scale = Vector(size[i] / (hi[i] - lo[i]) for i in range(3))
    geometry.verts = [(v - pivot) * scale for v in geometry.verts]
    model = finish_building(geometry, name, craft.PAINT)
    model.data.calc_loop_triangles()
    count = len(model.data.loop_triangles)
    if not minimum <= count <= maximum:
        raise ValueError(f'{name}: {count} triangles outside [{minimum}, {maximum}]')
    export_glb(str(folder / (name + '.glb')), export_tangents=True, export_vertex_color='ACTIVE')


def build_roster(root, ids, build_flagship, organ_gun):
    icons=root.parent/'icons'
    icons.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='.portraits-',dir=icons) as studio:
        for name in selected_assets((*BUILDINGS,*FIGURES,'organ_gun',*FLEET),ids,key=str):
            folder=root/('buildings' if name in BUILDINGS else 'units')
            folder.mkdir(parents=True,exist_ok=True)
            reset_scene()
            if name in BUILDINGS:
                build_structure(name, folder)
            elif name in FLEET:
                build_flagship(name,folder)
            elif name in FIGURES:
                from m11w3_generic import build_figure
                build_figure(name,folder)
            else:
                organ_gun(folder)
            transparent_icon(folder/(name+'.glb'),icons/(name+'.png'),Path(studio)/'exposure.png')
