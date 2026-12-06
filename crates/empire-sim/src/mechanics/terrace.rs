use empire_contracts::generated::ResourceType;

use super::rules;
use crate::engine::{Entity, World};

pub(crate) fn yield_on(
    world: &World,
    owner: i32,
    site: &Entity,
    kind: ResourceType,
    amount: i32,
) -> i32 {
    if kind != ResourceType::Food {
        return amount;
    }
    let Some(rule) = rules(world, owner)
        .and_then(|r| r.mechanics.terrace.as_ref())
        .filter(|r| r.building_def_ids.contains(&site.def_id))
    else {
        return amount;
    };
    let def = world.get_def_for_entity(site);
    let width = site
        .footprint_tiles_x
        .or(def.footprint.tiles_x)
        .unwrap_or(1);
    let height = site
        .footprint_tiles_y
        .or(def.footprint.tiles_y)
        .unwrap_or(1);
    let (Some(left), Some(top)) = (site.tile_x, site.tile_y) else {
        return amount;
    };
    // Include the farm's immediate edge: a levelled one-tile platform on a hillside
    // is a terrace, a high but entirely flat plateau is not.
    let mut elevations =
        ((top - 1).max(0)..(top + height + 1).min(world.map.height)).flat_map(|y| {
            ((left - 1).max(0)..(left + width + 1).min(world.map.width))
                .map(move |x| world.map.elevation[(y * world.map.width + x) as usize])
        });
    let first = elevations.next().expect("building footprint on map");
    if elevations.any(|z| z != first) {
        (i64::from(amount) * (10_000 + i64::from(rule.slope_bonus_bps)) / 10_000)
            .min(i64::from(i32::MAX)) as i32
    } else {
        amount
    }
}
