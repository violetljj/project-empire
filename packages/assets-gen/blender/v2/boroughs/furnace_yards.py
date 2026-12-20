"""Three working yards of the guild, with two lighting states for the furnace."""


def build(k, style, role, variant=''):
    if role == 'timber_rail_depot':
        from furnace_yards_track import crossing
        crossing(k)
    elif role == 'guild_armory':
        from furnace_yards_hall import armory
        armory(k)
    elif role == 'bellows_foundry':
        # Hot and cold have identical positions, seams, indices and UVs. The
        # pigment baker cools the coke cells and removes the emission texture.
        from furnace_yards_kiln import foundry
        foundry(k)
    else:
        raise ValueError((style, role, variant))
