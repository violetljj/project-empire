"""Building register; earlier deliveries remain rebuildable without subsequent workshops."""
from importlib import import_module

FAMILIES = {
    "houses": ("house", "house_tier1", "house_tier3", "house_v2", "house_v3",
               "town_center_dark", "town_center_feudal", "town_center_castle"),
    "trade": ("farm", "lumber_camp", "mining_camp", "mill", "granary", "guild_hall",
              "caravanserai_palace", "mercenary_arrival"),
    "yards": ("barracks", "archery_range", "stable", "war_camp", "blacksmith", "siege_workshop", "arsenal"),
    "defenses": ("palisade_wall", "palisade_gate", "stone_wall", "stone_gate", "outpost", "watch_tower",
                 "field_stakes", "keep_tower", "castle", "stone_bastion"),
    "civic": ("madrasa_dome", "monastery", "university", "wonder", "treasury_vault"),
    "quays": ("dock", "harbor_fort"),
}
RECIPES = {role: "task271_desert_" + family for family, roles in FAMILIES.items() for role in roles}


def __getattr__(role):
    if role not in RECIPES:
        raise AttributeError(role)
    return getattr(import_module(RECIPES[role]), role)
