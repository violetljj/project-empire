use empire_contracts::generated::{
    AgeId, CombatStance, DiplomaticStance, EntityActionState, EntityKind, PlunderMechanic,
    PlunderMechanicRewardsTrigger, SIM_TPS, SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

use crate::engine::VisibleEntityView;

use super::placement::{Plot, Sites, tile};

#[cfg(test)]
mod raid_tests;
#[cfg(test)]
mod relocation_tests;

impl super::CityView {
    /// Plunder is spent on each advance. A queued or final age has no next bill.
    pub(in crate::desktop_ai) fn plunder_gap(&self) -> Option<&PlunderMechanic> {
        let rule = self.rules.as_ref()?.plunder.as_ref()?;
        let hud = self.mechanics.as_ref()?;
        let next = hud.age_progress.as_ref()?.target_age;
        rule.age_costs
            .iter()
            .any(|cost| cost.target_age == next && cost.plunder > hud.plunder_balance)
            .then_some(rule)
    }
}

fn square(a: &VisibleEntityView, b: &VisibleEntityView) -> i64 {
    (i64::from(a.x) - i64::from(b.x)).pow(2) + (i64::from(a.y) - i64::from(b.y)).pow(2)
}

pub(super) fn raiding(
    sites: &Sites,
    center: &VisibleEntityView,
    protect_home: bool,
) -> Option<SimCommand> {
    let view = sites.view;
    // On territory maps the opening scout owns hostile raids. Abandoned
    // sites are local opportunities, even during a treaty or in a slice.
    if view.overlord_id.is_some() || !view.hegemony_countdowns.is_empty() {
        return None;
    }
    let plunder = sites.city.plunder_gap()?;
    let may_raid_rival = !protect_home
        && (view.age != AgeId::Dark || view.regions.is_none())
        && view.treaty_remaining_ticks == 0;
    let include_cells = plunder.rewards.iter().any(|reward| {
        reward.trigger == PlunderMechanicRewardsTrigger::RaidResource
            && reward
                .target_def_ids
                .iter()
                .any(|id| view.can_be_surveyed_cell(id))
    });
    let targets: Vec<_> = view
        .neutral_entities
        .iter()
        .chain(&view.visible_enemies)
        .chain(view.survey_resources(include_cells))
        .filter(|target| {
            target.hp > 0
                && (target.owner_id < 0
                    || may_raid_rival
                        && view.diplomacy.get(&target.owner_id) == Some(&DiplomaticStance::Enemy)
                        && view.other_players.iter().any(|s| {
                            s.player_id == target.owner_id
                                && s.team != view.team
                                && !s.defeated
                                && !s.has_truce
                        }))
                && plunder.rewards.iter().any(|reward| {
                    reward.trigger == PlunderMechanicRewardsTrigger::RaidResource
                        && reward.target_def_ids.contains(&target.def_id)
                })
        })
        .collect();
    if targets.is_empty() {
        return None;
    }
    let raiders: Vec<_> = view
        .own_entities
        .iter()
        .filter(|e| {
            e.hp > 0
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
    if raiders.iter().any(|r| {
        matches!(
            r.action,
            EntityActionState::Moving | EntityActionState::Attacking
        ) && targets
            .iter()
            .any(|site| Some(site.id) == r.target_entity_id)
    }) {
        return None;
    }
    let free = |r: &VisibleEntityView| {
        r.action == EntityActionState::Idle
            && r.garrisoned_in_id.is_none()
            && r.guard_target_id.is_none()
            && !r.queued_waypoints
            && !matches!(r.stance, CombatStance::NoAttack | CombatStance::StandGround)
            && !view.regions.iter().flatten().any(|region| {
                let x = region.capture_tile.x * 1000 + 500;
                let y = region.capture_tile.y * 1000 + 500;
                i64::from(r.x - x).pow(2) + i64::from(r.y - y).pow(2) <= 3_000_i64.pow(2)
            })
    };
    // An order addressed to one rider moves the entire company.
    let busy: BTreeSet<_> = raiders
        .iter()
        .filter(|r| !free(r))
        .filter_map(|r| r.regiment_id)
        .collect();
    let (lead, target) = raiders
        .iter()
        .copied()
        .filter(|r| {
            r.regiment_id
                .map_or_else(|| free(r), |id| !busy.contains(&id))
        })
        .flat_map(|r| targets.iter().map(move |&target| (r, target)))
        .filter(|(r, target)| square(r, target) <= 12_000_i64.pow(2))
        .min_by_key(|(r, target)| (square(r, target), square(center, target), target.id, r.id))?;
    let entity_ids = raiders
        .into_iter()
        .filter(|r| {
            r.id == lead.id || lead.regiment_id.is_some() && r.regiment_id == lead.regiment_id
        })
        .map(|actor| actor.id)
        .collect();
    Some(SimCommand::AttackTarget {
        player_id: view.player_id,
        queued: None,
        entity_ids,
        target_entity_id: target.id,
    })
}

mod herd;
mod mounted;
#[cfg(test)]
mod mounted_tests;

pub(super) use herd::{food_reserve, needs_pasture, slaughter};
pub(super) use mounted::{mounted_project, mounted_training, reserve_animals};

const DECISION_PERIOD: u32 = super::DECISION_TICKS * 5;

pub(super) fn slaughter_due(tick: u32) -> bool {
    tick % DECISION_PERIOD < super::DECISION_TICKS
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
    !sites.view.survey_actors().any(|e| {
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
