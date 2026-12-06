"""The scheduled TASK-269 releases and their public asset IDs."""

BASELINE = "fd7589b2"
WEST, EAST = "west_europe", "steppe_nomad"


def unit(role, nation):
    return f"v2_{role}_{nation}"


def both(role):
    return (unit(role, WEST), unit(role, EAST))


BATCHES = {
    3: (*both("villager"), *both("field_pioneer"), *both("hospitaller_standard")),
    4: (*both("halberdier"), unit("pavise_warden", WEST), *both("petard")),
    5: (*both("heavy_crossbowman"), unit("hand_cannoneer", WEST), unit("royal_longbowman", WEST)),
    6: (*both("monk"), *both("king")),
    7: (*both("hussar_raider"), unit("knight", EAST), unit("templar_paladin", WEST), unit("carbine_dragoon", EAST)),
    8: (unit("cavalry_archer", EAST), unit("nomad_horse_archer", EAST), unit("camel_rider", EAST)),
    9: (*both("standard_bearer_spearman"), unit("standard_bearer_archer", WEST),
        unit("standard_bearer_light_cavalry", EAST), *both("standard_bearer_heavy_cavalry")),
}

BATCH_OF = {identity: batch for batch, identities in BATCHES.items() for identity in identities}
