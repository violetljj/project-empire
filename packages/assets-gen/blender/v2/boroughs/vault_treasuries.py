"""Eight three-tile exchequers, serving as the gold and stone receiving office.

Give the scales daylight, a clear approach and something to weigh. The
sealed gate and assay balance identify this family, not a gold roof.
"""


def build(k,style):
    if style in ('west_europe','nordic_viking'):
        from vault_keepers import strongbox, ring_hall
        return (strongbox if style=='west_europe' else ring_hall)(k)
    if style in ('steppe_nomad','desert_oasis'):
        from vault_merchants import tribute, iwan
        return (tribute if style=='steppe_nomad' else iwan)(k)
    if style in ('east_asia','meso_sun'):
        from vault_courts import ingot_hall, sun_steps
        return (ingot_hall if style=='east_asia' else sun_steps)(k)
    if style in ('byzantine_med','ironforge_guild'):
        from vault_coiners import registry, mint
        return (registry if style=='byzantine_med' else mint)(k)
    raise ValueError(style)
