"""Eight open schools of observation. The instruments must read above the roofs."""


def build(k, style):
    if style in ('west_europe', 'ironforge_guild'):
        from college_quadrivium import erle, guild
        return (erle if style == 'west_europe' else guild)(k)
    if style in ('steppe_nomad', 'nordic_viking'):
        from college_navigation import grass, sea
        return (grass if style == 'steppe_nomad' else sea)(k)
    if style in ('east_asia', 'meso_sun'):
        from college_time import water, dawn
        return (water if style == 'east_asia' else dawn)(k)
    from college_arches import meridian, harbour
    return {'desert_oasis': meridian, 'byzantine_med': harbour}[style](k)
