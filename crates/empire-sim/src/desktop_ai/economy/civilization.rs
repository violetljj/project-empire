use empire_contracts::generated::{
    AgeId, DiplomaticStance, EntityActionState, EntityKind, PlunderMechanicRewardsTrigger, SIM_TPS,
    SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};

use crate::engine::VisibleEntityView;

use super::placement::{Plot, Sites, tile};

#[cfg(test)]
mod relocation_tests;

fn square(a: &VisibleEntityView, b: &VisibleEntityView) -> i64 {
    (i64::from(a.x) - i64::from(b.x)).pow(2) + (i64::from(a.y) - i64::from(b.y)).pow(2)
}

pub(super) fn raiding(
    sites: &Sites,
    center: &VisibleEntityView,
    protect_home: bool,
) -> Option<SimCommand> {
    let view = sites.view;
    if matches!(view.age, AgeId::Castle | AgeId::Imperial) {
        return None;
    }
    let plunder = sites.city.rules.as_ref()?.plunder.as_ref()?;
    let required = plunder
        .age_costs
        .iter()
        .map(|cost| cost.plunder)
        .sum::<i32>();
    if sites.city.mechanics.as_ref()?.plunder_balance >= required {
        return None;
    }
    let raiders: Vec<_> = view
        .own_entities
        .iter()
        .filter(|e| {
            e.hp > 0
                && e.garrisoned_in_id.is_none()
                && view.resolved_defs.get(&e.def_id).is_some_and(|def| {
                    def.kind == EntityKind::Unit
                        && def.locomotion.is_some()
                        && def.combat.is_some()
                        && def
                            .tags
                            .iter()
                            .any(|tag| tag == "cavalry" || tag == "scout")
                })
        })
        .collect();
    if raiders.is_empty() {
        return None;
    }
    let target = view
        .neutral_entities
        .iter()
        .chain(&view.visible_enemies)
        .chain(&view.discovered_resources)
        .filter(|target| {
            target.hp > 0
                && (target.owner_id < 0
                    || (!protect_home
                        && view.treaty_remaining_ticks == 0
                        && view.diplomacy.get(&target.owner_id) == Some(&DiplomaticStance::Enemy)))
                && plunder.rewards.iter().any(|reward| {
                    reward.trigger == PlunderMechanicRewardsTrigger::RaidResource
                        && reward.target_def_ids.contains(&target.def_id)
                })
        })
        .min_by_key(|target| (square(center, target), target.id))?;
    let entity_ids: Vec<_> = raiders
        .into_iter()
        .filter(|actor| {
            actor.target_entity_id != Some(target.id)
                || !matches!(
                    actor.action,
                    EntityActionState::Moving | EntityActionState::Attacking
                )
        })
        .map(|actor| actor.id)
        .collect();
    (!entity_ids.is_empty()).then_some(SimCommand::AttackTarget {
        player_id: view.player_id,
        queued: None,
        entity_ids,
        target_entity_id: target.id,
    })
}

mod mounted;
#[cfg(test)]
mod mounted_tests;

pub(super) use mounted::{mounted_project, mounted_training};

const DECISION_PERIOD: u32 = super::DECISION_TICKS * 5;

pub(super) fn slaughter_due(tick: u32) -> bool {
    tick % DECISION_PERIOD < super::DECISION_TICKS
}

fn food_reserve(age: AgeId) -> i32 {
    if (age as u8) >= AgeId::Castle as u8 {
        680
    } else {
        350
    }
}

/// A pasture produces multiple herds, not one farm's delivery stream. Keep
/// capacity for the food reserve, a full company of mounts and one rotating
/// pasture. Full yards while food is low indicate a processing bottleneck.
pub(super) fn needs_pasture(sites: &Sites, id: &str, number: i32) -> bool {
    let Some(herd) = sites.city.rules.as_ref().and_then(|r| r.herd.as_ref()) else {
        return true;
    };
    let mut yield_per_yard = 0_i64;
    let mut reserved = 0_i64;
    let mut stock = i64::from(sites.view.resources.food);
    for recipe in herd
        .pastures
        .iter()
        .filter(|r| r.pasture_def_id == id && r.food_per_animal > 0)
    {
        let kind = &recipe.livestock_def_id;
        let value = i64::from(recipe.food_per_animal);
        let keep = mounted::reserve_animals(sites, kind).max(1);
        let count = sites
            .view
            .own_entities
            .iter()
            .filter(|e| e.hp > 0 && e.def_id == *kind)
            .count();
        let free = sites
            .city
            .reservable_livestock
            .get(kind)
            .copied()
            .unwrap_or(count);
        stock += value * free.saturating_sub(keep) as i64;
        yield_per_yard += i64::from(recipe.capacity) * value;
        reserved += keep as i64 * value;
    }
    let target = i64::from(food_reserve(sites.view.age));
    number < 2
        || (yield_per_yard > 0
            && stock < target
            && i64::from(number - 1) * yield_per_yard < target + reserved)
}

pub(super) fn slaughter(sites: &Sites) -> Option<SimCommand> {
    use empire_contracts::generated::WorkplaceOutput;
    let view = sites.view;
    let rules = &sites.city.rules.as_ref()?.herd.as_ref()?.pastures;
    if !slaughter_due(view.tick) || sites.city.open_slaughter_sites.is_empty() {
        return None;
    }
    let food_target = mounted::food_target(sites, food_reserve(view.age))?;
    if view.resources.food >= food_target {
        return None;
    }
    // Prefer meat stock, regardless of the order of recipes in the pack.
    rules
        .iter()
        .filter(|recipe| recipe.food_per_animal > 0)
        .filter_map(|pasture| {
            let site = view.own_entities.iter().find(|site| {
                site.hp > 0
                    && site.is_complete
                    && pasture.slaughter_site_def_ids.contains(&site.def_id)
                    && sites.city.open_slaughter_sites.contains(&site.id)
                    && matches!(
                        sites
                            .city
                            .places
                            .get(&site.id)
                            .and_then(|place| place.output),
                        Some(WorkplaceOutput::Normal | WorkplaceOutput::Slowed)
                    )
            })?;
            let kind = &pasture.livestock_def_id;
            let mut animals = Vec::new();
            let mut owned = 0_usize;
            for animal in view
                .own_entities
                .iter()
                .filter(|e| e.hp > 0 && &e.def_id == kind)
            {
                owned += 1;
                if square(animal, site) <= i64::from(pasture.capture_radius_milli).pow(2) {
                    animals.push(animal.id as i32);
                }
            }
            // A count alone cannot identify which mounts another queue has
            // reserved. Don't jeopardize that order by guessing their IDs.
            let available = sites.city.reservable_livestock.get(kind);
            if available.is_some_and(|&count| count < owned) {
                return None;
            }
            let keep = mounted::reserve_animals(sites, kind).max(1);
            let need = ((food_target - view.resources.food) as usize)
                .div_ceil(pasture.food_per_animal as usize);
            animals.truncate(owned.saturating_sub(keep).min(3).min(need));
            (!animals.is_empty()).then_some((
                (
                    available.is_some(),
                    std::cmp::Reverse(pasture.food_per_animal),
                    site.id,
                ),
                SimCommand::SlaughterHerd {
                    player_id: view.player_id,
                    queued: None,
                    building_id: site.id,
                    livestock_ids: animals,
                },
            ))
        })
        .min_by_key(|(rank, _)| *rank)
        .map(|(_, command)| command)
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) enum Relocation {
    #[default]
    Ready,
    Moving {
        id: u32,
        building: String,
        tile: [i32; 2],
        packed: bool,
        order_tick: u32,
        #[serde(default)]
        attempts: u8,
        #[serde(default)]
        rejected: Vec<([i32; 2], u32)>,
    },
    Finished,
}

// Unlike laying a foundation, unpacking requires *all* units except the
// wagon to be clear, including stationary livestock in the destination.
fn clear_for_wagon(sites: &Sites, wagon: u32, plot: Plot) -> bool {
    !sites.view.visible_entities().any(|e| {
        if e.hp <= 0 || e.id == wagon || e.garrisoned_in_id.is_some() {
            return false;
        }
        let (x, y) = tile(e);
        if x >= plot.x + plot.width || y >= plot.y + plot.height {
            return false;
        }
        let Some(def) = sites.view.resolved_defs.get(&e.def_id) else {
            return false;
        };
        def.kind == EntityKind::Unit
            && plot.x < x + e.footprint_tiles_x.or(def.footprint.tiles_x).unwrap_or(1)
            && plot.y < y + e.footprint_tiles_y.or(def.footprint.tiles_y).unwrap_or(1)
    })
}

impl Relocation {
    pub(super) fn order(
        &mut self,
        sites: &Sites,
        center: &VisibleEntityView,
    ) -> Option<SimCommand> {
        let view = sites.view;
        let recipes = &sites.city.rules.as_ref()?.packable.as_ref()?.recipes;
        let owner = view.player_id;
        match self {
            Self::Finished => None,
            Self::Ready => {
                if view.age == AgeId::Dark || view.tick < 3000 {
                    return None;
                }
                let site = view.own_entities.iter().find(|e| {
                    e.is_complete
                        && e.hp > 0
                        && e.production_queue.is_empty()
                        && e.garrison_count == 0
                        && recipes.iter().any(|r| r.building_def_id == e.def_id)
                        && view
                            .resolved_defs
                            .get(&e.def_id)
                            .is_some_and(|def| def.tags.iter().any(|tag| tag == "house"))
                })?;
                let def = view.resolved_defs.get(&site.def_id)?;
                let plot = sites.find_matching(def, tile(center), 7..=10, false, |plot| {
                    clear_for_wagon(sites, site.id, plot)
                })?;
                *self = Self::Moving {
                    id: site.id,
                    building: site.def_id.clone(),
                    tile: [plot.x, plot.y],
                    packed: false,
                    order_tick: view.tick,
                    attempts: 0,
                    rejected: Vec::new(),
                };
                Some(SimCommand::PackBuilding {
                    player_id: owner,
                    queued: None,
                    entity_id: site.id,
                })
            }
            Self::Moving {
                id,
                building,
                tile,
                packed,
                order_tick,
                attempts,
                rejected,
            } => {
                let Some(entity) = view.own_entities.iter().find(|e| e.hp > 0 && e.id == *id)
                else {
                    *self = Self::Ready;
                    return None;
                };
                if &entity.def_id == building {
                    if *packed {
                        *self = Self::Finished;
                    }
                    return None;
                }
                let def = view.resolved_defs.get(building)?;
                let sent = *packed;
                *packed = true;
                let mut plot = Plot::new(tile[0], tile[1], def);
                let near = plot.within(entity, 3);
                let wait = if *attempts > 0 {
                    let recipe = recipes.iter().find(|r| r.building_def_id == *building)?;
                    (recipe.unpack_ticks as u32 + 1).max(120)
                } else if sent && !near && entity.action == EntityActionState::Moving {
                    900
                } else {
                    120
                };
                if (sent || near) && view.tick.saturating_sub(*order_tick) < wait {
                    return None;
                }
                *order_tick = view.tick;
                rejected.retain(|&(_, until)| view.tick < until);
                let cooling_down = rejected.iter().any(|(at, _)| *at == *tile);
                if sent && !near
                    || *attempts >= 2
                    || cooling_down
                    || !sites.fits(def, plot)
                    || !clear_for_wagon(sites, *id, plot)
                {
                    // Avoid ping-pong between two blocked sites. Keep the wagon
                    // in place if a nearby clear plot is in unpacking range.
                    if !cooling_down {
                        rejected.push((*tile, view.tick.saturating_add(60 * SIM_TPS)));
                    }
                    *attempts = 0;
                    let from = (
                        entity.x.div_euclid(1000) - plot.width / 2,
                        entity.y.div_euclid(1000) - plot.height / 2,
                    );
                    let available = |candidate: Plot| {
                        !rejected
                            .iter()
                            .any(|(at, _)| *at == [candidate.x, candidate.y])
                            && clear_for_wagon(sites, *id, candidate)
                    };
                    plot = sites
                        .find_matching(def, from, 0..=3, false, |candidate| {
                            candidate.within(entity, 3) && available(candidate)
                        })
                        .or_else(|| sites.find_matching(def, from, 2..=6, false, available))?;
                    *tile = [plot.x, plot.y];
                }
                if plot.within(entity, 3) {
                    *attempts += 1;
                    return Some(SimCommand::UnpackBuilding {
                        player_id: owner,
                        queued: None,
                        entity_id: *id,
                        tile_x: tile[0],
                        tile_y: tile[1],
                    });
                }
                Some(SimCommand::Move {
                    player_id: owner,
                    queued: None,
                    entity_ids: vec![*id],
                    target: Vec2i {
                        x: plot.x * 1000 + plot.width * 500,
                        y: plot.y * 1000 + plot.height * 500,
                    },
                    formation: None,
                    line_end: None,
                    facing_milli_deg: None,
                })
            }
        }
    }
}
