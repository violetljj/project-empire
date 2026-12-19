"""Coastal gun platforms. These are two-tile land plots, not floating docks."""
from importlib import import_module


SHORES = {
    'west_europe': ('estuary', 'sea_gate'), 'steppe_nomad': ('estuary', 'larch'),
    'nordic_viking': ('estuary', 'fjord'), 'desert_oasis': ('beacons', 'crescent'),
    'byzantine_med': ('beacons', 'straits'), 'east_asia': ('headlands', 'dawn'),
    'ironforge_guild': ('headlands', 'guild'), 'meso_sun': ('headlands', 'sun')
}


def build(k, style):
    region, shop = SHORES[style]
    getattr(import_module('harbor_'+region), shop)(k)
