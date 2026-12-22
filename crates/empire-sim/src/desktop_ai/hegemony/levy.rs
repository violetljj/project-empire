//! A last local defence before workers shelter, not a cheap field army.
//! Computer seats use the same area draft and disband orders as players.
use super::{
    PlayerView, VisibleEntityView, army, egress,
    objectives::{distance, point},
    soldier, strategy, tagged,
};
use empire_contracts::generated::{
    EntityActionState as Action, SIM_TPS, SimCommand, SimCommandDraftRole, Vec2i,
};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Watch {
    members: BTreeSet<u32>,
    release_at: u32,
    next_order: u32,
}

impl Watch {
    pub(super) fn members(&self) -> &BTreeSet<u32> {
        &self.members
    }

    pub(super) fn review(
        &mut self,
        view: &PlayerView,
        orders: &mut Vec<SimCommand>,
        next_call: &mut u32,
    ) {
        let Some(city) = view.desktop_city.as_ref() else {
            return;
        };
        if self.members.is_empty()
            && (view.tick < *next_call
                || !city.can_call_militia
                || city.city.resident_counts.drafted != 0
                || view.visible_enemies.len() < 2)
        {
            return;
        }
        let town = egress::town_center(view).map(point);
        let by =
            |e: &VisibleEntityView| town.as_ref().map_or(i64::MAX, |at| distance(at, &point(e)));
        let foes = view.visible_enemies.iter().filter(|e| {
            view.treaty_remaining_ticks <= 0
                && soldier(view, e)
                && by(e) <= 14_000_i64.pow(2)
                && view.other_players.iter().any(|r| {
                    r.player_id == e.owner_id
                        && r.team != view.team
                        && !r.defeated
                        && !r.has_truce
                        && strategy::hostile(r)
                })
        });
        if !self.members.is_empty() {
            // A draft may have been displaced by the order budget. Only
            // retain people who really became part of this local call-up.
            self.members.retain(|id| city.levies.contains_key(id));
            let Some(member) = self.members.first() else {
                return;
            };
            let group = city.levies[member];
            orders.retain_mut(|cmd| army::keep_unclaimed(cmd, &self.members));
            if let Some(enemy) = foes.min_by_key(|e| (by(e), e.id)) {
                self.release_at = view.tick.saturating_add(20 * SIM_TPS);
                if view.tick >= self.next_order {
                    let entity_ids: Vec<_> = view
                        .own_entities
                        .iter()
                        .filter(|e| {
                            self.members.contains(&e.id)
                                && e.action != Action::Attacking
                                && soldier(view, e)
                        })
                        .map(|e| e.id)
                        .collect();
                    if !entity_ids.is_empty() {
                        orders.push(SimCommand::AttackMove {
                            player_id: view.player_id,
                            queued: None,
                            entity_ids,
                            target: point(enemy),
                            formation: None,
                            line_end: None,
                            facing_milli_deg: None,
                        });
                    }
                    self.next_order = view.tick.saturating_add(6 * SIM_TPS);
                }
            } else if view.tick >= self.release_at {
                orders.push(SimCommand::Disband {
                    player_id: view.player_id,
                    queued: None,
                    draft_group_id: group,
                });
            }
            return;
        }
        if view.own_entities.iter().any(|e| soldier(view, e))
            || orders
                .iter()
                .any(|cmd| matches!(cmd, SimCommand::Draft { .. }))
            || foes.take(2).count() < 2
        {
            return;
        }
        let Some((center, radius, members)) = cohort(view, orders) else {
            return;
        };
        self.members = members;
        self.release_at = view.tick.saturating_add(20 * SIM_TPS);
        *next_call = view.tick.saturating_add(45 * SIM_TPS);
        orders.push(SimCommand::Draft {
            player_id: view.player_id,
            queued: None,
            center,
            radius,
            role: SimCommandDraftRole::Militia,
        });
    }
}

// Match the command's actual circular footprint. Never draft the entire
// remaining workforce just because the centre worker happened to be idle.
fn cohort(view: &PlayerView, orders: &[SimCommand]) -> Option<(Vec2i, i32, BTreeSet<u32>)> {
    let city = view.desktop_city.as_ref()?;
    let workers: Vec<_> = view
        .own_entities
        .iter()
        .filter(|e| {
            e.hp > 0
                && e.is_complete
                && e.garrisoned_in_id.is_none()
                && !city.seeking_shelter.contains(&e.id)
                && tagged(view, &e.def_id, "villager")
        })
        .collect();
    let home = point(egress::town_center(view)?);
    // Auto-shelter can start before two attackers are both in sight.
    // These people still count toward the six civilians we must keep,
    // but neither those at the door nor those inside can join the watch.
    let safe = usize::try_from(city.city.resident_counts.sheltered).unwrap_or(0);
    let max = 4.min(workers.len().saturating_add(safe).saturating_sub(6));
    if max < 2 {
        return None;
    }
    let reserved: BTreeSet<_> = orders
        .iter()
        .filter_map(|order| match order {
            SimCommand::Build { builder_ids, .. } => Some(builder_ids),
            SimCommand::Garrison { entity_ids, .. } | SimCommand::Repair { entity_ids, .. } => {
                Some(entity_ids)
            }
            _ => None,
        })
        .flatten()
        .copied()
        .collect();
    let mut best = None;
    for worker in workers.iter().take(16) {
        let center = point(worker);
        if distance(&center, &home) > 10_000_i64.pow(2) {
            continue;
        }
        for radius in [1_200_i32, 2_400, 3_600, 5_000, 6_000] {
            let group: Vec<_> = workers
                .iter()
                .copied()
                .filter(|e| distance(&center, &point(e)) <= i64::from(radius).pow(2))
                .take(max + 1)
                .collect();
            if !(2..=max).contains(&group.len())
                || group.iter().any(|e| {
                    e.action == Action::Building
                        || reserved.contains(&e.id)
                        || distance(&point(e), &home) > 12_000_i64.pow(2)
                })
            {
                continue;
            }
            let key = (
                max - group.len(),
                group.iter().filter(|e| e.carry_amount > 0).count(),
                radius,
                worker.id,
            );
            if best.as_ref().is_none_or(|(k, _, _, _)| key < *k) {
                best = Some((
                    key,
                    center.clone(),
                    radius,
                    group.iter().map(|e| e.id).collect(),
                ));
            }
        }
    }
    best.map(|(_, center, radius, members)| (center, radius, members))
}
