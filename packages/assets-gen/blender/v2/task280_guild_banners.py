"""Cut lists for the furnace district's guild standards and iron-hung door cloths."""

from building_fittings import banner
from mesh import beam


# Linear cloth cuts relative to each plan's existing standard. A wall bay, a
# watchhouse and a courtyard have very different projected cover at game pitch.
STANDARD_CUTS = {
    "archery_range": 1.19, "arsenal": 1.19, "barracks": 1.09,
    "blacksmith": 1.21, "castle": 1.21, "dock": 1.15, "farm": 1.20,
    "field_stakes": 1.24, "granary": 1.14, "guild_armory": 1.26,
    "harbor_fort": 1.11, "house": 1.20, "house_tier1": 1.08,
    "house_tier3": 1.24, "house_v2": 1.24, "house_v3": 1.21,
    "iron_rail_depot": 1.09, "lumber_camp": 1.10, "market": 1.37,
    "mill": 1.10, "mining_camp": .96, "monastery": 1.24, "outpost": 1.02,
    "palisade_wall": 1.05, "siege_workshop": 1.40, "stable": 1.30,
    "steam_foundry": 1.20, "stone_bastion": 1.08, "stone_wall": 1.06,
    "town_center_dark": 1.11, "town_center_feudal": 1.15,
    "town_center_castle": 1.18, "treasury_vault": 1.11, "university": 1.12,
    "war_camp": .91, "watch_tower": 1.20, "wonder": 1.34,
}


# The shallow rectangular cloth is suspended from two wall brackets, rather
# than from a standing pole that would block the doorway. Centres sit on the
# street face of the actual lintel, independent of the courtyard flag position.
def door_cloth(role, footprint):
    w, d = footprint
    if role == "guild_hall":
        return (-.06*w, -.15*d-.115, .77), .66, .36
    if role == "keep_tower":
        return (0, -.453, .65), .435, .279
    if role == "stone_gate":
        return (0, -.255, .884), .290, .150
    if role == "palisade_gate":
        return (0, -.107, .680), .230, .153
    return None


def guild_banner(role, work, footprint, center, width, height):
    x, y, top = center
    door = door_cloth(role, footprint)
    if door:
        (x, y, top), width, height = door
        # banner() leaves the linen and its heraldic stamp on separate faces.
        # All hangers and the cross rod stay undyed, even on the narrow gates.
        for sign in (-1, 1):
            xx = x + sign * width * .54
            beam("Forged lintel-cloth hanger", (xx, y+.109, top+.006),
                 (xx, y, top+.024), .028, .028, "metal_iron", bevel=.003)
        banner("ironforge_guild", work, (x, y, top), width, height,
               support="metal_iron")
        return

    cut = STANDARD_CUTS[role]
    if role in {"house_tier3", "house_v2"}:
        # The former pole was behind the projecting annexe. Bring it to the
        # street side instead of making an oversized flag to defeat occlusion.
        y = -.79
    if role == "market":
        y -= .085  # Clear the street-side merchandise and awning.
    elif role == "siege_workshop":
        y -= .20   # In front of the unfinished wheel on its trestle.
    elif role == "watch_tower":
        y -= .025  # Just clear of the near tower corner.
    banner("ironforge_guild", work, (x, y, top), width*cut, height*cut,
           support="wood_old_planks", floor=.061)
