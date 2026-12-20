"""Regional commissions. Keys map to workshops and retain the game's registered plot."""

AGES = tuple(f'landmark_{age}_{role}' for age in ('feudal', 'castle', 'imperial')
             for role in ('mil', 'eco'))
CIVIC = {
    'east_asia': {'imperial_academy': 'beacon_jade', 'pagoda_beacon': 'beacon_jade',
                  'ward_drill': 'jade_lanes', 'ward_arsenal': 'jade_lanes', 'ward_workshop': 'jade_lanes'},
    'desert_oasis': {'madrasa_dome': 'caravan_courts', 'caravanserai_palace': 'caravan_courts',
                     'oasis_well': 'caravan_courts'},
    'meso_sun': {'obsidian_forge': 'glass_forge'},
    'nordic_viking': {'mead_hall': 'northern_oaths', 'runestone_circle': 'northern_oaths'},
    'ironforge_guild': {'guild_armory': 'furnace_yards', 'timber_rail_depot': 'furnace_yards'},
    'steppe_nomad': {'khan_ger_fort': 'nomad_rites', 'ovoo_pasture': 'nomad_rites',
                     **dict.fromkeys(AGES, 'nomad_seats')},
    'byzantine_med': {'aqueduct_cistern': 'porphyry_springs', 'olive_estate': 'porphyry_groves',
                      'terraced_vineyard': 'porphyry_groves', 'theme_barracks': 'porphyry_springs',
                      **dict.fromkeys(AGES, 'porphyry_seats')},
}


def services(style):
    return {'field_stakes': 'stake_works', **CIVIC.get(style, {})}
