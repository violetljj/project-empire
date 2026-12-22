use empire_contracts::generated::{
    AgeId, CombatStance, DiplomaticStance, EntityActionState, EntityKind, PlunderMechanic,
    PlunderMechanicRewardsTrigger, SIM_TPS, SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

use crate::engine::{PlayerView, VisibleEntityView};

use super::{
    army,
    objectives::{distance, point},
    preparation, scout, soldier, tagged,
};

mod commitment;
mod followup;
#[cfg(test)]
mod followup_tests;
mod relay;
#[cfg(test)]
mod target_tests;
#[cfg(test)]
mod tests;

const SCOUT_TRIAL_TICKS: u32 = 18 * SIM_TPS;
const RAID_REVIEW_TICKS: u32 = 4 * SIM_TPS;
const MAX_RAIDERS: usize = 3;
const RELIEF_UNITS: u8 = 6;

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct OpeningRaid {
    members: BTreeSet<u32>,
    visited: BTreeMap<u64, u32>,
    survey: Option<(Vec2i, u32)>,
    stances: BTreeMap<u32, CombatStance>,
    next_review: u32,
    next_muster: u32,
    dispatched: bool,
    last_balance: i32,
    recent_raid: Option<(u32, u32)>,
    #[serde(skip_serializing_if = "Option::is_none")]
    trail: Option<followup::Trail>,
}

impl OpeningRaid {
    pub(super) fn members(&self) -> &BTreeSet<u32> {
        if let Some(trail) = &self.trail
            && !trail.riders.is_empty()
        {
            return &trail.riders;
        }
        &self.members
    }

    pub(super) fn orders(
        &mut self,
        view: &PlayerView,
        economy_beat: bool,
        diplomacy_delegated: bool,
        withdrawing: &BTreeSet<u32>,
        commands: &mut Vec<SimCommand>,
    ) {
        if !self.members.is_disjoint(withdrawing) {
            // Drop the old patrol claim before filtering orders or restoring
            // a stance. The deputy's original retreat must reach the riders.
            self.members.retain(|id| !withdrawing.contains(id));
            self.stances.retain(|id, _| !withdrawing.contains(id));
            self.survey = None;
        }
        if view.age != AgeId::Dark {
            self.release(view, commands);
            self.follow_up(view, economy_beat, withdrawing, commands);
            return;
        }
        if !view.military_delegated
            || view.overlord_id.is_some()
            || !view.hegemony_countdowns.is_empty()
        {
            self.release(view, commands);
            return;
        }
        let mut opening = Vec::new();
        if economy_beat {
            let plunder = view
                .desktop_city
                .as_ref()
                .and_then(|city| city.plunder_gap());
            if let Some(rule) = plunder {
                self.plan(
                    view,
                    rule,
                    diplomacy_delegated,
                    withdrawing,
                    commands,
                    &mut opening,
                );
            } else {
                self.release(view, commands);
                return;
            }
        }
        if !self.members.is_empty() {
            // Preserve this patrol even on military-only beats or while its
            // previous order is in flight. The rest of the army is unaffected.
            commands.retain_mut(|order| army::keep_unclaimed(order, &self.members));
        }
        if economy_beat {
            self.stances_for_patrol(view, commands);
        }
        commands.extend(opening);
    }

    fn release(&mut self, view: &PlayerView, orders: &mut Vec<SimCommand>) {
        self.members.clear();
        self.stances_for_patrol(view, orders);
        // The initial patrol must disband as soon as its bill is paid.
        // Keep the last sighting, not the unit claim, across the age queue.
        *self = Self {
            trail: self.trail.take(),
            ..Self::default()
        };
    }

    // A stance command addressed to any member affects its entire regiment.
    // Restore only surviving patrols, and never override a new field order.
    fn stances_for_patrol(&mut self, view: &PlayerView, orders: &mut Vec<SimCommand>) {
        if self.members.is_empty() && self.stances.is_empty() {
            return;
        }
        let mut assigned = BTreeSet::new();
        for order in orders.iter() {
            if let SimCommand::SetStance { entity_ids, .. } = order {
                for &id in entity_ids {
                    if let Ok(i) = view.own_entities.binary_search_by_key(&id, |r| r.id)
                        && let Some(group) = view.own_entities[i].regiment_id
                    {
                        assigned.insert(group);
                    }
                }
            }
        }
        let mut scouting = Vec::new();
        for rider in view.own_entities.iter().filter(|actor| actor.hp > 0) {
            let id = rider.id;
            if self.members.contains(&id) {
                if rider.stance != CombatStance::NoAttack {
                    self.stances.entry(id).or_insert(rider.stance);
                    scouting.push(id);
                }
            } else if let Some(&stance) = self.stances.get(&id)
                && rider.stance == CombatStance::NoAttack
                && rider.regiment_id.is_none_or(|group| assigned.insert(group))
                && !orders.iter().any(|cmd| matches!(cmd, SimCommand::SetStance { entity_ids, .. } if entity_ids.contains(&id)))
            {
                orders.push(SimCommand::SetStance {
                    player_id: view.player_id,
                    queued: None,
                    entity_ids: vec![id],
                    stance,
                });
            }
        }
        self.stances.retain(|id, _| self.members.contains(id));
        if !scouting.is_empty() {
            orders.push(SimCommand::SetStance {
                player_id: view.player_id,
                queued: None,
                entity_ids: scouting,
                stance: CombatStance::NoAttack,
            });
        }
    }

    fn plan(
        &mut self,
        view: &PlayerView,
        rule: &PlunderMechanic,
        diplomacy_delegated: bool,
        withdrawing: &BTreeSet<u32>,
        existing: &[SimCommand],
        orders: &mut Vec<SimCommand>,
    ) {
        if self.members.is_empty() && view.tick < self.next_review {
            return;
        }
        let mut riders: Vec<_> = view
            .own_entities
            .iter()
            .filter(|e| soldier(view, e) && tagged(view, &e.def_id, "cavalry"))
            .collect();
        if !riders.is_empty() {
            riders.retain(|e| !withdrawing.contains(&e.id));
            if riders.is_empty() {
                self.members.clear();
                return;
            }
        }
        if riders.is_empty() && self.dispatched {
            // A replacement mount can require a working camp and a herd.
            // Muster a relief group using normal production, never a new unlock.
            if view.tick >= self.next_muster {
                self.next_muster = view.tick.saturating_add(6 * SIM_TPS);
                if let Some(order) = preparation::mobilize(
                    view,
                    Default::default,
                    RELIEF_UNITS,
                    existing,
                    None,
                    false,
                ) {
                    orders.push(order);
                }
            }
            riders.extend(
                view.own_entities
                    .iter()
                    .filter(|actor| !withdrawing.contains(&actor.id) && soldier(view, actor)),
            );
            if riders.len() < usize::from(RELIEF_UNITS)
                && !riders.iter().any(|actor| self.members.contains(&actor.id))
            {
                self.members.clear();
                return;
            }
        }
        riders.sort_unstable_by_key(|rider| (!self.members.contains(&rider.id), rider.id));
        // Never combine a lone scout with a fresh field company, or split
        // two companies when the previous patrol has taken casualties.
        if let Some(regiment) = riders.first().and_then(|r| r.regiment_id) {
            riders.retain(|r| r.regiment_id == Some(regiment));
        } else {
            riders.retain(|r| r.regiment_id.is_none());
            riders.truncate(MAX_RAIDERS);
        }
        self.members = riders.iter().map(|rider| rider.id).collect();
        let Some(lead) = riders.first() else { return };
        // A second hit on the same site during its cooldown pays nothing.
        // React on the first city beat after a gain, using only our own
        // balance and the lead rider's visible target (never the enemy ledger).
        let balance = view
            .desktop_city
            .as_ref()
            .and_then(|c| c.mechanics.as_ref())
            .map_or(0, |m| m.plunder_balance);
        let gained = balance > self.last_balance;
        self.last_balance = balance;
        if gained {
            self.recent_raid = lead.target_entity_id.map(|id| (id, view.tick));
        }
        if !gained && view.tick < self.next_review {
            return;
        }
        self.next_review = view.tick.saturating_add(RAID_REVIEW_TICKS);
        let player_id = view.player_id;
        let entity_ids = riders.iter().map(|actor| actor.id).collect();
        let at = point(lead);
        let defenses: Vec<_> = view
            .visible_enemies
            .iter()
            .chain(
                view.neutral_entities
                    .iter()
                    .filter(|actor| actor.owner_id >= 0),
            )
            .filter_map(|actor| {
                let def = view.resolved_defs.get(&actor.def_id)?;
                if !actor.is_complete || actor.hp <= 0 || def.kind != EntityKind::Building {
                    return None;
                }
                let range = def
                    .combat
                    .as_ref()?
                    .weapons
                    .iter()
                    .map(|w| w.max_range_milli)
                    .max()?;
                Some((point(actor), range + 1500))
            })
            .collect();
        let covered = |position: &Vec2i| {
            defenses
                .iter()
                .any(|(at, radius)| distance(at, position) <= i64::from(*radius).pow(2))
        };
        if view.treaty_remaining_ticks == 0
            && let Some(target) = raid_target(
                view,
                rule,
                lead,
                diplomacy_delegated,
                covered,
                self.recent_raid,
            )
        {
            if let Some(trail) = followup::Trail::sighting(view, rule, target) {
                self.trail = Some(trail);
            }
            let enemy = view
                .diplomacy
                .get(&target.owner_id)
                .copied()
                .unwrap_or(DiplomaticStance::Enemy)
                == DiplomaticStance::Enemy;
            if !enemy {
                orders.push(SimCommand::SetDiplomacy {
                    player_id,
                    target_player_id: target.owner_id,
                    queued: None,
                    stance: DiplomaticStance::Enemy,
                });
            }
            if !enemy
                || riders.iter().any(|rider| {
                    rider.target_entity_id != Some(target.id)
                        || !matches!(
                            rider.action,
                            EntityActionState::Moving | EntityActionState::Attacking
                        )
                })
            {
                self.dispatched = true;
                orders.push(SimCommand::AttackTarget {
                    player_id,
                    queued: None,
                    entity_ids,
                    target_entity_id: target.id,
                });
            }
            return;
        }
        if self.survey.as_ref().is_some_and(|(goal, until)| {
            view.tick < *until
                && distance(&at, goal) > 1500_i64.pow(2)
                && lead.action == EntityActionState::Moving
        }) {
            return;
        }
        if let Some((previous, _)) = self.survey.take() {
            let (x, y) = scout::tile(&previous);
            self.visited.insert(scout::key(x, y), view.tick);
        }
        self.visited
            .retain(|_, tick| view.tick.saturating_sub(*tick) < 120 * SIM_TPS);
        let toward = view
            .own_entities
            .iter()
            .find(|e| e.hp > 0 && tagged(view, &e.def_id, "town_center"))
            .map_or((view.map_width / 2, view.map_height / 2), |town| {
                let (x, y) = scout::tile(&point(town));
                (view.map_width - x - 1, view.map_height - y - 1)
            });
        // A relief patrol should check the last reported source of plunder
        // before sweeping the entire countryside a second time.
        let destination = self
            .trail
            .as_mut()
            .and_then(|trail| trail.revisit(view, &at))
            .or_else(|| scout::frontier(view, scout::tile(&at), toward, &self.visited))
            .or_else(|| self.relay(view, &at, toward));
        if let Some(target) = destination {
            // Even a scout lost before sighting a farm needs a replacement.
            self.dispatched = true;
            self.survey = Some((target.clone(), view.tick.saturating_add(SCOUT_TRIAL_TICKS)));
            orders.push(SimCommand::Move {
                player_id,
                queued: None,
                entity_ids,
                target,
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            });
        } else {
            // No paying target and no reachable fog: let the field planner
            // move us to another district before trying another local survey.
            self.members.clear();
            self.next_review = view.tick.saturating_add(SCOUT_TRIAL_TICKS);
        }
    }
}

fn raid_target<'a>(
    view: &'a PlayerView,
    rule: &PlunderMechanic,
    lead: &VisibleEntityView,
    diplomacy_delegated: bool,
    covered: impl Fn(&Vec2i) -> bool,
    recent_raid: Option<(u32, u32)>,
) -> Option<&'a VisibleEntityView> {
    view.visible_enemies
        .iter()
        .chain(&view.neutral_entities)
        .filter(|actor| {
            actor.hp > 0
                && actor.owner_id >= 0
                && actor.garrisoned_in_id.is_none()
                && (diplomacy_delegated && !view.diplomacy_locked
                    || view
                        .diplomacy
                        .get(&actor.owner_id)
                        .copied()
                        .unwrap_or(DiplomaticStance::Enemy)
                        == DiplomaticStance::Enemy)
                && view.other_players.iter().any(|rival| {
                    rival.player_id == actor.owner_id
                        && rival.team != view.team
                        && !rival.defeated
                        && !rival.has_truce
                        && !view.mutually_allied(actor.owner_id)
                })
        })
        .filter_map(|actor| {
            let at = point(actor);
            let range = distance(&point(lead), &at);
            let exposed = !covered(&at);
            let reward = |trigger| {
                rule.rewards.iter().find(|r| {
                    r.trigger == trigger && r.amount > 0 && r.target_def_ids.contains(&actor.def_id)
                })
            };
            use PlunderMechanicRewardsTrigger::{DestroyBuilding, KillUnit, RaidResource};
            let raid = reward(RaidResource);
            // Never chase a healthy field army or besiege a fortress with a lone scout.
            // Only take a nearby exposed kill when the pack actually pays for it.
            if raid.is_none() {
                let def = view.resolved_defs.get(&actor.def_id)?;
                let easy = match def.kind {
                    EntityKind::Unit => {
                        reward(KillUnit).is_some()
                            && (def.gatherer.is_some() || actor.hp <= lead.hp / 2)
                    }
                    EntityKind::Building => {
                        reward(DestroyBuilding).is_some()
                            && def.combat.is_none()
                            && actor.hp <= lead.hp.saturating_mul(2)
                    }
                    _ => false,
                };
                if !easy || !exposed || range > 8_000_i64.pow(2) {
                    return None;
                }
            }
            let cooling = recent_raid.is_some_and(|(id, tick)| {
                id == actor.id
                    && raid.is_some_and(|r| {
                        view.tick.saturating_sub(tick) < r.per_target_cooldown_ticks as u32
                    })
            });
            let rank = (
                !exposed,
                raid.is_none(),
                // Rotate locally rather than abandoning a near-finished site
                // or running across town for another raid.
                actor.hp > 25 && (cooling || range > 5000_i64.pow(2)),
                lead.target_entity_id != Some(actor.id),
                actor.hp > 25,
                range,
                actor.id,
            );
            Some((rank, actor))
        })
        .min_by_key(|(rank, _)| *rank)
        .map(|(_, actor)| actor)
}
