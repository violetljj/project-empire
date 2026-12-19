"""Eight master shops for the construction guild, with a common brass divider."""
from importlib import import_module


SHOPS = {
    'west_europe': ('wheelhouse', 'stone_lift'),
    'steppe_nomad': ('northern', 'loom'),
    'nordic_viking': ('northern', 'carvers'),
    'east_asia': ('apprentices', 'joinery'),
    'meso_sun': ('apprentices', 'lapidary'),
    'desert_oasis': ('tiles', 'glaziers'),
    'byzantine_med': ('masons', 'centring'),
    'ironforge_guild': ('facets', 'leaded_glass'),
}


def build(k, style):
    module, shop = SHOPS[style]
    getattr(import_module('guild_'+module), shop)(k)
