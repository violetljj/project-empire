"""Nine fighting terraces. The imperial batteries share a minimum battery depth;
the earlier Theodosian redoubt has its own second circuit and repair yard.
"""
from bastion_north import felt_lager, longbow, shield_spur


def build(k, style, role):
    if role == 'theodosian_bastion':
        from bastion_straits import double_wall
        return double_wall(k)
    if style == 'west_europe':
        return shield_spur(k)
    if style == 'steppe_nomad':
        return felt_lager(k)
    if style == 'nordic_viking':
        return longbow(k)
    if style == 'byzantine_med':
        from bastion_straits import crescent
        return crescent(k)
    if style == 'ironforge_guild':
        from bastion_foundry import shot_tower
        return shot_tower(k)
    from bastion_terraces import ports_of_jade, sun_steps, wind_court
    return {'east_asia': ports_of_jade, 'desert_oasis': wind_court, 'meso_sun': sun_steps}[style](k)
