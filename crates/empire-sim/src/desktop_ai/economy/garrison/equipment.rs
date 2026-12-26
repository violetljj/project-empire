use super::{Sites, can_enlist, distance, live};
use crate::engine::VisibleEntityView;
use empire_contracts::{
    generated::{EntityDef, RefitMechanic, SimCommand, Vec2i},
    map::TerrainType,
};
use std::collections::BTreeSet;

#[cfg(test)]
mod tests;

pub(super) fn prepare(
    sites: &Sites,
    rule: &RefitMechanic,
    review: bool,
    reserved: &mut BTreeSet<u32>,
    orders: &mut Vec<SimCommand>,
) {
    let view = sites.view;
    let Some(stock) = sites.city.mechanics.as_ref().and_then(|h| h.chain.as_ref()) else {
        return;
    };
    let Some(shop) = view
        .own_entities
        .iter()
        .find(|e| live(e) && e.def_id == rule.armory_def_id)
    else {
        return;
    };
    if let Some(quote) = sites
        .city
        .mechanics
        .as_ref()
        .and_then(|h| h.refits.as_ref())
        .into_iter()
        .flatten()
        .find(|q| stock.arms >= q.arms && crate::economy::contains(&view.resources, &q.resources))
    {
        reserved.insert(quote.entity_id);
        orders.push(SimCommand::RefitUnit {
            player_id: view.player_id,
            queued: None,
            entity_id: quote.entity_id,
            building_id: quote.building_id,
            to_def_id: quote.to_def_id.clone(),
        });
        return;
    }
    let shop_def = &view.resolved_defs[&shop.def_id];
    // A soldier across town may be near in a straight line but be cut off by
    // workplaces, houses and the field army. Muster on the shop's own approaches.
    let muster_range = i64::from(crate::economy::compute_interact_reach(shop_def, 280)) * 2;
    for recipe in &rule.recipes {
        let (Some(base), Some(upgrade)) = (
            view.resolved_defs.get(&recipe.from_def_id),
            view.resolved_defs.get(&recipe.to_def_id),
        ) else {
            continue;
        };
        // As the first batch comes online, assemble one ordinary recruit at the
        // workshop. Do not recall a field regiment or postpone recruiting until
        // both the higher age and the second payment are already available.
        let local_muster = stock.refitted == 0
            && !stock.foundries.is_empty()
            && base.regiment.is_none()
            && base.age as u8 <= view.age as u8
            && shop_def
                .production
                .as_ref()
                .is_some_and(|p| p.trainable_ids.contains(&base.id));
        if sites.city.unavailable_recruits.contains(&upgrade.id)
            || (!local_muster && upgrade.age as u8 > view.age as u8)
        {
            continue;
        }
        let candidate = view
            .own_entities
            .iter()
            .filter(|e| {
                live(e)
                    && e.def_id == recipe.from_def_id
                    && e.mounted_on_wall_id.is_none()
                    && (!local_muster
                        || (e.regiment_id.is_none() && distance(e, shop) <= muster_range.pow(2)))
            })
            .min_by_key(|e| (distance(e, shop), e.id));
        let Some(unit) = candidate else {
            let reserve = view
                .own_entities
                .iter()
                .filter(|e| live(e) && e.def_id == upgrade.id)
                .count();
            if (reserve < 4 || local_muster)
                && (stock.arms >= recipe.arms || local_muster)
                && base.age as u8 <= view.age as u8
                && !sites.city.unavailable_recruits.contains(&base.id)
                && can_enlist(sites, base)
                && !view
                    .own_entities
                    .iter()
                    .any(|e| e.production_queue.iter().any(|q| q.id == base.id))
                && let Some(producer) = view
                    .own_entities
                    .iter()
                    .filter(|e| {
                        live(e)
                            && (!local_muster || e.id == shop.id)
                            && e.production_queue.is_empty()
                            && view.resolved_defs[&e.def_id]
                                .production
                                .as_ref()
                                .is_some_and(|p| p.trainable_ids.contains(&base.id))
                    })
                    .min_by_key(|e| (distance(e, shop), e.id))
            {
                orders.push(SimCommand::Train {
                    player_id: view.player_id,
                    queued: None,
                    building_id: producer.id,
                    unit_def_id: base.id.clone(),
                    count: 1,
                });
                return;
            }
            continue;
        };
        if !local_muster
            && (stock.arms < recipe.arms
                || !crate::economy::contains(&view.resources, &recipe.resources))
        {
            continue;
        }
        let Some(entry) = entry(sites, unit, shop, shop_def) else {
            continue;
        };
        reserved.insert(unit.id);
        // Approach the free side, not the obstructed center of the workshop.
        if review && (unit.x, unit.y) != (entry.x, entry.y) {
            orders.push(SimCommand::Move {
                player_id: view.player_id,
                queued: None,
                entity_ids: vec![unit.id],
                target: entry,
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            });
        }
        return;
    }
}

fn entry(
    sites: &Sites,
    unit: &VisibleEntityView,
    shop: &VisibleEntityView,
    def: &EntityDef,
) -> Option<Vec2i> {
    let w = shop
        .footprint_tiles_x
        .or(def.footprint.tiles_x)
        .unwrap_or(1);
    let h = shop
        .footprint_tiles_y
        .or(def.footprint.tiles_y)
        .unwrap_or(1);
    let left = (shop.x - w * 500).div_euclid(1000);
    let top = (shop.y - h * 500).div_euclid(1000);
    let deposits = sites.view.surveyed_cells();
    // Refit entry checks whole building plots, including open passages.
    // Resolve the live obstructions once, not again for every doorway.
    let obstacles: Vec<_> = sites
        .view
        .survey_actors()
        .filter(|actor| actor.hp > 0)
        .filter_map(|actor| {
            let d = sites.view.resolved_defs.get(&actor.def_id)?;
            if d.kind == empire_contracts::generated::EntityKind::Unit
                || !d.footprint.blocks_movement
            {
                return None;
            }
            let width = actor.footprint_tiles_x.or(d.footprint.tiles_x).unwrap_or(1);
            let height = actor.footprint_tiles_y.or(d.footprint.tiles_y).unwrap_or(1);
            let x = (actor.x - width * 500).div_euclid(1000);
            let y = (actor.y - height * 500).div_euclid(1000);
            (x <= left + w && y <= top + h && x + width > left - 1 && y + height > top - 1)
                .then_some((x..x + width, y..y + height))
        })
        .collect();
    (top - 1..=top + h)
        .flat_map(|y| (left - 1..=left + w).map(move |x| (x, y)))
        .filter(|&(x, y)| ((left..left + w).contains(&x)) != ((top..top + h).contains(&y)))
        .filter(|&(x, y)| {
            sites.view.tile_terrain(x, y).is_some_and(|t| {
                !matches!(
                    t,
                    TerrainType::Rock | TerrainType::DeepWater | TerrainType::ShallowWater
                )
            }) && !deposits(x, y)
                && !obstacles
                    .iter()
                    .any(|(xs, ys)| xs.contains(&x) && ys.contains(&y))
        })
        .map(|(x, y)| Vec2i {
            x: x * 1000 + 500,
            y: y * 1000 + 500,
        })
        .min_by_key(|p| {
            (
                i64::from(p.x - unit.x).pow(2) + i64::from(p.y - unit.y).pow(2),
                p.y,
                p.x,
            )
        })
}
