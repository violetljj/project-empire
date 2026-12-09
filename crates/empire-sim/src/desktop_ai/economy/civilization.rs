use empire_contracts::generated::{
    AgeId, DiplomaticStance, EntityActionState, EntityKind, PlunderMechanicRewardsTrigger,
    SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};

use crate::engine::VisibleEntityView;

use super::placement::{Sites, tile};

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

pub(super) fn slaughter(sites: &Sites) -> Option<SimCommand> {
    let view = sites.view;
    let rules = &sites.city.rules.as_ref()?.herd.as_ref()?.pastures;
    let food_reserve = if (view.age as u8) >= AgeId::Castle as u8 {
        680
    } else {
        350
    };
    if view.resources.food > food_reserve || view.tick % DECISION_PERIOD >= super::DECISION_TICKS {
        return None;
    }
    for pasture in rules {
        let site = view.own_entities.iter().find(|site| {
            site.hp > 0
                && site.is_complete
                && pasture.slaughter_site_def_ids.contains(&site.def_id)
                && sites
                    .city
                    .places
                    .get(&site.id)
                    .and_then(|place| place.workers.as_ref())
                    .is_some_and(|work| work.assigned > 0)
        });
        let Some(site) = site else { continue };
        let mut animals: Vec<_> = view
            .own_entities
            .iter()
            .filter(|e| {
                e.hp > 0
                    && e.def_id == pasture.livestock_def_id
                    && square(e, site) <= i64::from(pasture.capture_radius_milli).pow(2)
            })
            .map(|e| e.id as i32)
            .collect();
        if animals.len() < 2 {
            continue;
        }
        animals.truncate(3);
        return Some(SimCommand::SlaughterHerd {
            player_id: view.player_id,
            queued: None,
            building_id: site.id,
            livestock_ids: animals,
        });
    }
    None
}

const DECISION_PERIOD: u32 = super::DECISION_TICKS * 5;

pub(super) fn mounted_training(sites: &Sites) -> Option<SimCommand> {
    let view = sites.view;
    if (view.age as u8) < AgeId::Castle as u8 || sites.city.livestock_costs.is_empty() {
        return None;
    }
    let mut candidate = None;
    for building in view
        .own_entities
        .iter()
        .filter(|e| e.hp > 0 && e.is_complete && e.production_queue.is_empty())
    {
        let Some(producer) = view
            .resolved_defs
            .get(&building.def_id)
            .and_then(|def| def.production.as_ref())
        else {
            continue;
        };
        for id in &producer.trainable_ids {
            let Some(livestock) = sites.city.livestock_costs.get(id) else {
                continue;
            };
            let Some(def) = view
                .resolved_defs
                .get(id)
                .filter(|def| def.age as u8 <= view.age as u8)
            else {
                continue;
            };
            let Some(regiment) = &def.regiment else {
                continue;
            };
            let Some(cost) = crate::regiments::regiment_cost(def) else {
                continue;
            };
            if !crate::economy::contains(&view.resources, &cost)
                || view.population + regiment.size * def.population_cost > view.population_cap
                || view
                    .own_entities
                    .iter()
                    .filter(|e| e.hp > 0 && e.def_id == *id)
                    .count()
                    >= regiment.size as usize
                || view
                    .own_entities
                    .iter()
                    .any(|e| e.production_queue.iter().any(|entry| entry.id == *id))
            {
                continue;
            }
            let needed = livestock.count * regiment.size;
            let herd = view
                .own_entities
                .iter()
                .filter(|e| e.hp > 0 && e.def_id == livestock.livestock_def_id)
                .count();
            if herd < needed as usize {
                continue;
            }
            let score = (
                cost.food + cost.wood + cost.gold + cost.stone,
                building.id,
                id,
            );
            if candidate.is_none_or(|best| score < best) {
                candidate = Some(score);
            }
        }
    }
    let (_, building_id, unit) = candidate?;
    Some(SimCommand::Train {
        player_id: view.player_id,
        queued: None,
        building_id,
        unit_def_id: unit.clone(),
        count: 1,
    })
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
    },
    Finished,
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
                let plot = sites.find(def, tile(center), 7, 10, false)?;
                *self = Self::Moving {
                    id: site.id,
                    building: site.def_id.clone(),
                    tile: [plot.x, plot.y],
                    packed: false,
                    order_tick: view.tick,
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
                let center_at = |[x, y]: [i32; 2]| Vec2i {
                    x: x * 1000 + def.footprint.tiles_x.unwrap_or(1) * 500,
                    y: y * 1000 + def.footprint.tiles_y.unwrap_or(1) * 500,
                };
                let near = |target: &Vec2i| {
                    (i64::from(entity.x) - i64::from(target.x)).pow(2)
                        + (i64::from(entity.y) - i64::from(target.y)).pow(2)
                        <= 1800_i64.pow(2)
                };
                let sent = *packed;
                *packed = true;
                let since = view.tick - *order_tick;
                let mut target = center_at(*tile);
                if sent && !near(&target) {
                    let wait = if entity.action == EntityActionState::Moving {
                        900
                    } else {
                        120
                    };
                    if since < wait {
                        return None;
                    }
                    let from = (entity.x.div_euclid(1000), entity.y.div_euclid(1000));
                    let fallback = sites.find(def, from, 2, 4, false)?;
                    *tile = [fallback.x, fallback.y];
                    target = center_at(*tile);
                }
                if near(&target) {
                    if since < 120 {
                        return None;
                    }
                    *order_tick = view.tick;
                    return Some(SimCommand::UnpackBuilding {
                        player_id: owner,
                        queued: None,
                        entity_id: *id,
                        tile_x: tile[0],
                        tile_y: tile[1],
                    });
                }
                *order_tick = view.tick;
                Some(SimCommand::Move {
                    player_id: owner,
                    queued: None,
                    entity_ids: vec![*id],
                    target,
                    formation: None,
                    line_end: None,
                    facing_milli_deg: None,
                })
            }
        }
    }
}
