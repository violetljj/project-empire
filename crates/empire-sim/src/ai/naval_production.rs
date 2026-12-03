//! Share each slipway between fishing, warship, ferry and research orders.
use super::fishing::{FishingWaters, fighting_ship, fishing_boat, transport};
use super::patrol::{HullRole, role};
use crate::ai::{OrderBudget, TacticalFrame, age_rank, has_tag};
use empire_contracts::generated::{EntityDef, EntityKind, SimCommand};
use std::{
    cmp::Reverse,
    collections::{BTreeMap, BTreeSet},
};

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct Shipyards {
    previous_hulls: BTreeSet<u32>,
    queues: Vec<(u32, DockOrder)>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct DockOrder {
    unit: String,
    population: i32,
    due: u32,
    previous_id: u32,
}

impl Shipyards {
    // PlayerView does not expose a shipyard queue. Each newly sighted hull can
    // discharge at most one outstanding order for that design.
    pub fn settle(&mut self, frame: &TacticalFrame<'_>, waters: &FishingWaters<'_>) {
        let mut arrivals: BTreeMap<_, _> = waters
            .ships
            .iter()
            .copied()
            .filter(|s| !self.previous_hulls.contains(&s.id))
            .map(|s| (s.id, s))
            .collect();
        self.previous_hulls = waters.ships.iter().map(|s| s.id).collect();
        self.queues.retain(|(id, order)| {
            let Some(dock) = waters.docks.iter().find(|d| d.id == *id) else {
                return false;
            };
            let arrival = arrivals
                .values()
                .filter(|s| s.id > order.previous_id && s.def_id == order.unit)
                .min_by_key(|s| (crate::ai::battlefield::distance_sq(dock, s), s.id))
                .map(|s| s.id);
            if let Some(id) = arrival {
                arrivals.remove(&id);
                return false;
            }
            frame.view.tick <= order.due
                || frame.view.population + order.population > frame.view.population_cap
        });
    }

    pub fn produce(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        waters: &FishingWaters<'_>,
        boats: usize,
        research: &mut super::PortResearch<'_>,
    ) {
        let fishing_goal = (waters.schools.len() * 2)
            .clamp(3, 6)
            .min(
                waters
                    .schools
                    .iter()
                    .map(|s| super::fishing::capacity(frame, s).max(0) as usize)
                    .sum(),
            )
            .min(if waters.reserve == 0 { 6 } else { 2 });
        let age = age_rank(frame.view.age);
        let fleet_goal = (waters.enemies.len() + 2)
            .max(if waters.enemy_port {
                age as usize * 2
            } else {
                0
            })
            .clamp(2, 16);
        for &dock in waters.docks {
            if self.queues.iter().any(|(host, _)| *host == dock.id) || !budget.available(dock.id) {
                continue;
            }
            let Some(yard) = frame.definition(dock).and_then(|d| d.production.as_ref()) else {
                continue;
            };
            let pending: Vec<_> = self
                .queues
                .iter()
                .filter_map(|(_, o)| frame.view.resolved_defs.get(&o.unit))
                .collect();
            let room = frame.view.population_cap
                - frame.view.population
                - self.queues.iter().map(|(_, o)| o.population).sum::<i32>();
            let boats_due = boats + pending.iter().filter(|d| fishing_boat(d)).count();
            let options: Vec<_> = yard
                .trainable_ids
                .iter()
                .filter(|id| !waters.disabled.contains(id.as_str()))
                .filter_map(|id| frame.view.resolved_defs.get(id))
                .filter(|d| {
                    d.kind == EntityKind::Unit
                        && has_tag(d, "ship")
                        && age_rank(d.age) <= age
                        && d.population_cost <= room
                        && d.cost.as_ref().is_some_and(|price| {
                            budget.can_afford(price)
                                && (waters.home_fishery && fishing_boat(d) && boats_due == 0
                                    || budget.funds().wood >= price.wood + waters.reserve)
                        })
                })
                .collect();
            let fleet: Vec<_> = waters
                .navy
                .iter()
                .filter_map(|u| frame.definition(u))
                .chain(pending.iter().copied().filter(|d| fighting_ship(d)))
                .collect();
            let roles: Vec<_> = fleet.iter().map(|d| role(d)).collect();
            let foes: Vec<_> = waters
                .enemies
                .iter()
                .filter_map(|u| frame.enemy_definition(u).map(role))
                .collect();
            let count = |roles: &[HullRole], k: HullRole| roles.iter().filter(|&&r| r == k).count();
            let select = |mission: Option<HullRole>, only_unique: bool| -> Option<&EntityDef> {
                if waters.reserve != 0 {
                    return None;
                }
                options
                    .iter()
                    .copied()
                    .filter(|d| fighting_ship(d))
                    .filter_map(|d| {
                        let unique = waters.unique_units.is_some_and(|ids| ids.contains(&d.id));
                        if only_unique && !unique {
                            return None;
                        }
                        let hull = role(d);
                        let fit = if let Some(exact) = mission {
                            if exact != hull {
                                return None;
                            }
                            0
                        } else {
                            let base = match hull {
                                HullRole::Galley => 30,
                                HullRole::Fire => 10,
                                HullRole::Bombard
                                    if roles.iter().any(|r| {
                                        matches!(r, HullRole::Galley | HullRole::Fire)
                                    }) =>
                                {
                                    0
                                }
                                _ => return None,
                            };
                            base - 12 * count(&roles, hull) as i32
                        };
                        let signature = if !unique {
                            0
                        } else if fleet.iter().any(|u| u.id == d.id) {
                            16
                        } else {
                            48
                        };
                        Some((fit + signature, d))
                    })
                    .min_by_key(|(score, d)| (Reverse(*score), d.id.as_str()))
                    .map(|(_, d)| d)
            };
            let mut wanted = if waters.need_ferry && !pending.iter().any(|d| transport(d)) {
                options.iter().copied().find(|d| transport(d))
            } else {
                None
            };
            if wanted.is_none()
                && count(&foes, HullRole::Fire) >= 2
                && count(&roles, HullRole::Demolition) * 2 < count(&foes, HullRole::Fire)
            {
                wanted = select(Some(HullRole::Demolition), false);
            }
            if wanted.is_none()
                && count(&foes, HullRole::Galley) >= 2
                && count(&roles, HullRole::Fire) < count(&foes, HullRole::Galley)
            {
                wanted = select(Some(HullRole::Fire), false);
            }
            if wanted.is_none() && waters.enemy_port && !roles.contains(&HullRole::Bombard) {
                wanted = select(Some(HullRole::Bombard), false);
            }
            let urgent = waters.need_ferry
                || !foes.is_empty() && fleet.len() <= foes.len()
                || boats_due == 0 && fishing_goal > 0
                || wanted.is_some();
            if research(budget, dock, waters.maritime && !urgent) {
                continue;
            }
            if wanted.is_none()
                && fleet.is_empty()
                && (boats_due > 0 || !foes.is_empty() || waters.schools.is_empty())
            {
                wanted = select(None, false);
            }
            if wanted.is_none() && boats_due < fishing_goal {
                wanted = options.iter().copied().find(|d| fishing_boat(d));
            }
            if wanted.is_none() && fleet.len() < fleet_goal {
                wanted = select(None, false);
            }
            if wanted.is_none()
                && fleet.len() == fleet_goal
                && !fleet
                    .iter()
                    .any(|d| waters.unique_units.is_some_and(|ids| ids.contains(&d.id)))
            {
                wanted = select(None, true);
            }
            let Some(unit) = wanted else { continue };
            if budget.issue(
                SimCommand::Train {
                    player_id: frame.view.player_id,
                    queued: None,
                    building_id: dock.id,
                    unit_def_id: unit.id.clone(),
                    count: 1,
                },
                unit.cost.as_ref(),
            ) {
                let previous_id = waters
                    .ships
                    .iter()
                    .filter(|s| s.def_id == unit.id)
                    .map(|s| s.id)
                    .max()
                    .unwrap_or(0);
                self.queues.push((
                    dock.id,
                    DockOrder {
                        unit: unit.id.clone(),
                        population: unit.population_cost,
                        due: frame.view.tick + (unit.train_ticks + unit.train_ticks.max(80)) as u32,
                        previous_id,
                    },
                ));
            }
        }
    }
}
