//! A small independent raiding/escort detachment; the rest of the army stays with the field deputy.
#[cfg(test)]
#[path = "solar_hunt/priority_tests.rs"]
mod priority_tests;
#[path = "river_diplomacy.rs"]
mod river_diplomacy;
#[path = "river_raid.rs"]
mod river_raid;
#[path = "solar_hunt.rs"]
mod solar_hunt;
use std::collections::BTreeSet;

use empire_contracts::generated::{CivMechanics, EntityKind, SimCommand, Vec2i};
use serde::{Deserialize, Serialize};

use super::super::economy::expeditions::tagged_any;
use crate::engine::{PlayerView, VisibleEntityView};

const BOARDING_RETRY: u32 = 720;

fn rules(view: &PlayerView) -> Option<&CivMechanics> {
    view.desktop_city
        .as_ref()?
        .rules
        .as_deref()
        .filter(|rule| rule.landing_buff.is_some() || rule.capture.is_some())
}

fn escorts(view: &PlayerView) -> impl Iterator<Item = u32> + '_ {
    view.desktop_city
        .as_ref()
        .and_then(|city| city.mechanics.as_ref())
        .into_iter()
        .flat_map(|hud| hud.captives.iter().flatten())
        .filter_map(|c| c.target_entity_id)
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub(super) struct Campaign {
    next_review: u32,
    last_hunt_order: u32,
    #[serde(alias = "last_hunt_declaration")]
    last_raid_declaration: Option<u32>,
    claimed: BTreeSet<u32>,
    boarding: Vec<u32>,
    ship: Option<u32>,
    crossing: bool,
    next_ferry: u32,
    last_ferry_order: u32,
    enemy_position: Option<Vec2i>,
    veterans_ashore: BTreeSet<u32>,
    last_march: u32,
}
fn point(e: &VisibleEntityView) -> Vec2i {
    Vec2i { x: e.x, y: e.y }
}
fn distance(a: &Vec2i, b: &Vec2i) -> i64 {
    i64::from(a.x - b.x).pow(2) + i64::from(a.y - b.y).pow(2)
}
fn march(view: &PlayerView, ids: Vec<u32>, target: Vec2i) -> SimCommand {
    SimCommand::AttackMove {
        player_id: view.player_id,
        queued: None,
        entity_ids: ids,
        target,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}
fn sighting(view: &PlayerView) -> Option<Vec2i> {
    view.visible_enemies
        .iter()
        .filter(|e| {
            e.hp > 0
                && view
                    .resolved_defs
                    .get(&e.def_id)
                    .is_some_and(|d| d.kind == EntityKind::Building)
        })
        .min_by_key(|e| (view.resolved_defs[&e.def_id].combat.is_some(), e.id))
        .map(point)
}
fn combatants<'a>(view: &'a PlayerView, tags: &[String]) -> Vec<&'a VisibleEntityView> {
    view.own_entities
        .iter()
        .filter(|e| {
            e.hp > 0
                && e.garrisoned_in_id.is_none()
                && view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                    d.kind == EntityKind::Unit
                        && d.gatherer.is_none()
                        && d.combat.is_some()
                        && tagged_any(d, tags)
                })
        })
        .collect()
}
fn attack(
    view: &PlayerView,
    units: &[&VisibleEntityView],
    target: &VisibleEntityView,
) -> Option<SimCommand> {
    let entity_ids: Vec<_> = units
        .iter()
        .filter(|e| e.target_entity_id != Some(target.id))
        .map(|e| e.id)
        .collect();
    (!entity_ids.is_empty()).then_some(SimCommand::AttackTarget {
        player_id: view.player_id,
        queued: None,
        entity_ids,
        target_entity_id: target.id,
    })
}
impl Campaign {
    pub(super) fn active(&self, view: &PlayerView) -> bool {
        !self.claimed.is_empty() || self.ship.is_some() || rules(view).is_some()
    }

    /// Reserve only journeys already in progress, never yesterday's hunt or
    /// shore patrol. Do not assign a flag to a loaded transport or its crew.
    pub(super) fn reserve_transit(&self, view: &PlayerView, field: &mut BTreeSet<u32>) {
        field.extend(escorts(view));
        let Some(ship) = self.transport(view) else {
            return;
        };
        field.insert(ship.id);
        field.extend(&ship.garrisoned_ids);
        if self.ship == Some(ship.id)
            && !self.crossing
            && view.tick.saturating_sub(self.last_ferry_order) <= BOARDING_RETRY
        {
            field.extend(&self.boarding);
        }
    }

    /// The field planner can claim a group even between expedition reviews.
    /// Ordinary military orders are still superseded by a specialist assignment.
    pub(super) fn orders(
        &mut self,
        view: &PlayerView,
        commands: &mut Vec<SimCommand>,
        issued: &mut BTreeSet<u32>,
        diplomatic_beat: bool,
        field: &BTreeSet<u32>,
    ) {
        if !view.military_delegated {
            self.claimed.clear();
            self.boarding.clear();
            self.ship = None;
            self.crossing = false;
            return;
        }
        let mut extra = Vec::new();
        if let Some(rule) = rules(view) {
            self.claimed.clear();
            let escorts: BTreeSet<u32> = escorts(view).collect();
            self.claimed.extend(&escorts);
            if let Some(home) = view
                .own_entities
                .iter()
                .find(|e| {
                    e.hp > 0
                        && view
                            .resolved_defs
                            .get(&e.def_id)
                            .is_some_and(|d| d.tags.iter().any(|t| t == "town_center"))
                })
                .or_else(|| {
                    let altar = &rule.capture.as_ref()?.altar_def_ids;
                    view.own_entities
                        .iter()
                        .find(|e| e.hp > 0 && e.is_complete && altar.contains(&e.def_id))
                })
            {
                if let Some(target) = sighting(view) {
                    self.enemy_position = Some(target);
                }
                if let Some(landing) = &rule.landing_buff {
                    if diplomatic_beat && let Some(fame) = &rule.fame {
                        self.raid_diplomacy(view, landing, fame, commands);
                    }
                    self.raiders(
                        view,
                        home,
                        landing,
                        rule.fame
                            .as_ref()
                            .map_or(&[], |r| r.raid_target_tags.as_slice()),
                        field,
                        &mut extra,
                    );
                }
                if let Some(capture) = &rule.capture {
                    if diplomatic_beat {
                        self.hunt_diplomacy(view, capture, field, commands);
                    }
                    self.hunters(view, home, capture, &escorts, field, &mut extra);
                }
            }
            if view.tick >= self.next_review {
                self.next_review = view.tick + 96;
            }
        }
        // Also surrender cached claims when this view carries no city ledger.
        // Keep the original orders untouched for every higher-priority member.
        if !field.is_empty() {
            self.claimed.retain(|id| !field.contains(id));
            extra.retain_mut(|cmd| unclaimed(cmd, field));
        }
        if self.claimed.is_empty() && extra.is_empty() {
            return;
        }
        commands.retain_mut(|cmd| unclaimed(cmd, &self.claimed));
        issued.extend(&self.claimed);
        commands.extend(extra);
    }

    fn scout_goal(&self, view: &PlayerView, home: &VisibleEntityView) -> Vec2i {
        // Explore the far side of the map, not the hidden opponent's start coordinate.
        self.enemy_position
            .as_ref()
            .filter(|pos| !view.is_visible(pos.x / 1000, pos.y / 1000))
            .cloned()
            .unwrap_or_else(|| {
                let far = Vec2i {
                    x: view.map_width * 1000 - home.x,
                    y: view.map_height * 1000 - home.y,
                };
                if !view.is_explored(far.x / 1000, far.y / 1000) {
                    return far;
                }
                (2..view.map_height - 2)
                    .step_by(5)
                    .flat_map(|y| (2..view.map_width - 2).step_by(5).map(move |x| (x, y)))
                    .filter(|&(x, y)| !view.is_explored(x, y))
                    .map(|(x, y)| Vec2i {
                        x: x * 1000 + 500,
                        y: y * 1000 + 500,
                    })
                    .min_by_key(|p| distance(p, &far))
                    .unwrap_or(far)
            })
    }
}

pub(in crate::desktop_ai) fn unclaimed(cmd: &mut SimCommand, reserved: &BTreeSet<u32>) -> bool {
    let ids = match cmd {
        SimCommand::Move { entity_ids, .. }
        | SimCommand::AttackMove { entity_ids, .. }
        | SimCommand::AttackTarget { entity_ids, .. }
        | SimCommand::AttackGround { entity_ids, .. }
        | SimCommand::Guard { entity_ids, .. }
        | SimCommand::Stop { entity_ids, .. }
        | SimCommand::Garrison { entity_ids, .. }
        | SimCommand::SetFormation { entity_ids, .. }
        | SimCommand::SetStance { entity_ids, .. } => entity_ids,
        SimCommand::Ungarrison { building_id, .. } => return !reserved.contains(building_id),
        _ => return true,
    };
    ids.retain(|id| !reserved.contains(id));
    !ids.is_empty()
}
