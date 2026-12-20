"""Crescent Sultanate: camel exchange, school of astronomy, road well.

All three are solid plots. The exchange has a high public entrance to a
private loading court, not the passable arcade used by the ordinary market.
"""

from caravan_bazaar import exchange
from caravan_hoist import road_well
from caravan_stars import wisdom


def build(k, style, role):
    if style != 'desert_oasis':
        raise ValueError(('Caravan quarter only belongs to the Crescent Sultanate', style))
    makers = {'caravanserai_palace': exchange, 'madrasa_dome': wisdom, 'oasis_well': road_well}
    makers[role](k)
