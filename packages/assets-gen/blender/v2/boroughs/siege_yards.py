"""Open assembly bays for the seven national engine houses."""


def build(k, style):
    if style == 'ironforge_guild':
        from siege_derrick import build as yard
    elif style == 'east_asia':
        from siege_crossbows import build as yard
    elif style == 'byzantine_med':
        from siege_vaults import build as yard
    elif style == 'nordic_viking':
        from siege_slipway import build as yard
    elif style == 'meso_sun':
        from siege_steps import build as yard
    elif style == 'steppe_nomad':
        from siege_felt import build as yard
    elif style == 'desert_oasis':
        from siege_treadmill import build as yard
    else:
        raise ValueError(style)
    yard(k)
