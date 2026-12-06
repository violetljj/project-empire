//! A single independent detachment can look for an uncontested district while
//! the field army holds its ground. It only gets called for district/network economies.
use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    AgeId, EntityActionState, FormationType, SIM_TPS, SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};

use super::{
    objectives::{capture, distance, land_near, point},
    soldier, survey,
};
use crate::engine::{PlayerView, VisibleEntityView};

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Expedition {
    known: BTreeSet<String>,
    last_discovery: u32,
    next_review: u32,
    mission: Option<Mission>,
    failed_tiles: BTreeMap<u32, u32>,
    rested_leaders: BTreeMap<u32, u32>,
    members: BTreeSet<u32>,
    race: Race,
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
struct Race {
    last: Option<(i32, i32)>,
    gap: bool,
    restarts: u8,
    last_restart: u32,
}

impl Race {
    /// Stay on defence/interception for a fresh countdown. A leadership change
    /// or a restarted clock without an uninterrupted hold signals a contested front.
    fn contested(&mut self, tick: u32, clock: Option<(i32, i32)>, patience: u32) -> bool {
        let Some((leader, remaining)) = clock else {
            self.gap = self.last.is_some();
            return false;
        };
        if tick.saturating_sub(self.last_restart) >= patience {
            self.restarts = 0;
        }
        if self.last.is_some_and(|(last_leader, last_remaining)| {
            leader != last_leader || remaining > last_remaining || self.gap
        }) {
            self.restarts = self.restarts.saturating_add(1);
            self.last_restart = tick;
        }
        self.last = Some((leader, remaining));
        self.gap = false;
        self.restarts >= 2
    }
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Mission {
    leader: u32,
    destination: Vec2i,
    district: Option<String>,
    last_position: Vec2i,
    last_motion: u32,
    started: u32,
}

impl Expedition {
    pub fn members(&self) -> &BTreeSet<u32> {
        &self.members
    }

    pub fn plan(
        &mut self,
        view: &PlayerView,
        stalemate_ticks: u32,
        commands: &mut Vec<SimCommand>,
    ) {
        if view.age != AgeId::Imperial || view.treaty_remaining_ticks > 0 {
            return;
        }
        let order = if view.tick >= self.next_review {
            self.next_review = view.tick + 4 * SIM_TPS;
            self.review(view, stalemate_ticks)
        } else {
            None
        };
        if !self.members.is_empty() {
            commands.retain_mut(|command| keep_others(command, &self.members));
            commands.extend(order);
        }
    }

    fn review(&mut self, view: &PlayerView, stalemate_ticks: u32) -> Option<SimCommand> {
        let regions = view.regions.as_deref()?;
        let clock = view
            .hegemony_countdowns
            .iter()
            .filter_map(|c| c.diplomacy.map(|remaining| (c.player_id, remaining)))
            .min_by_key(|&(id, remaining)| (remaining, id));
        let contested_front = self.race.contested(view.tick, clock, stalemate_ticks);
        if regions.len() > self.known.len() {
            // Discovering an unclaimed marker is useful only if somebody actually takes it.
            if let Some(mission) = &mut self.mission
                && let Some(region) = regions.iter().find(|region| {
                    !self.known.contains(&region.id)
                        && region.controller_player_id.is_none()
                        && region.owner_player_id.is_none()
                        && distance(&mission.last_position, &capture(region)) < 14_000_i64.pow(2)
                })
            {
                mission.destination = land_near(view, &capture(region), true);
                mission.district = Some(region.id.clone());
                mission.started = view.tick;
                mission.last_motion = view.tick;
            }
            self.known
                .extend(regions.iter().map(|region| region.id.clone()));
            self.last_discovery = view.tick;
        }
        if let Some(mission) = &mut self.mission {
            let actor = view
                .own_entities
                .iter()
                .find(|e| e.id == mission.leader && soldier(view, e));
            if let Some(actor) = actor {
                let at = point(actor);
                if distance(&at, &mission.last_position) >= 800_i64.pow(2) {
                    mission.last_position = at.clone();
                    mission.last_motion = view.tick;
                }
                let arrived = distance(&at, &mission.destination) < 1800_i64.pow(2);
                let claiming = mission.district.as_ref().is_some_and(|id| {
                    regions
                        .iter()
                        .any(|r| &r.id == id && r.controller_player_id.is_none())
                });
                let finished = if mission.district.is_some() {
                    !claiming
                } else {
                    arrived
                };
                if !finished
                    && view.tick - mission.last_motion < 25 * SIM_TPS
                    && view.tick - mission.started < 2 * 60 * SIM_TPS
                {
                    if arrived && claiming {
                        return (actor.action == EntityActionState::Moving).then(|| {
                            SimCommand::Stop {
                                player_id: view.player_id,
                                queued: None,
                                entity_ids: self.members.iter().copied().collect(),
                            }
                        });
                    }
                    return (actor.action != EntityActionState::Moving
                        || view.tick == mission.started)
                        .then(|| movement(view, &self.members, &mission.destination));
                }
                if !finished {
                    self.rested_leaders
                        .insert(actor.id, view.tick + 45 * SIM_TPS);
                }
            }
            let goal = &mission.destination;
            let tile = (goal.y.div_euclid(1000) * view.map_width + goal.x.div_euclid(1000)) as u32;
            self.failed_tiles.insert(tile, view.tick + 4 * 60 * SIM_TPS);
            self.mission = None;
            self.members.clear();
        }
        let progress = view.hegemony_progress.as_ref()?;
        if regions.len() as i32 >= progress.diplomacy.total_regions
            || view.tick.saturating_sub(self.last_discovery) < stalemate_ticks
            || clock.is_some() && !contested_front
            || view.hegemony_countdowns.iter().any(|c| c.economy.is_some())
        {
            return None;
        }
        self.failed_tiles.retain(|_, retry| *retry > view.tick);
        self.rested_leaders.retain(|_, retry| *retry > view.tick);
        let mut soldiers: Vec<_> = view
            .own_entities
            .iter()
            .filter(|e| soldier(view, e))
            .collect();
        soldiers.sort_by_key(|actor| {
            let def = &view.resolved_defs[&actor.def_id];
            (
                actor.action == EntityActionState::Attacking,
                actor.regiment_id.is_some(),
                std::cmp::Reverse(def.vision_radius_tiles),
                std::cmp::Reverse(
                    def.locomotion
                        .as_ref()
                        .map_or(0, |l| l.speed_milli_per_tick),
                ),
                actor.id,
            )
        });
        let mut regiments = BTreeSet::new();
        for actor in &soldiers {
            if self.rested_leaders.contains_key(&actor.id)
                || actor.regiment_id.is_some_and(|r| !regiments.insert(r))
            {
                continue;
            }
            let squad: BTreeSet<_> = soldiers
                .iter()
                .filter(|member| same_group(actor, member))
                .map(|member| member.id)
                .collect();
            if squad.len() == soldiers.len() {
                continue; // Never send the whole field army exploring.
            }
            if let Some(destination) = survey::destination(view, &point(actor), &self.failed_tiles)
            {
                self.mission = Some(Mission {
                    leader: actor.id,
                    destination: destination.clone(),
                    district: None,
                    last_position: point(actor),
                    last_motion: view.tick,
                    started: view.tick,
                });
                self.members = squad;
                return Some(movement(view, &self.members, &destination));
            }
            // The next eligible group may be on the other side of an obstructed pass.
            self.rested_leaders
                .insert(actor.id, view.tick + 45 * SIM_TPS);
        }
        None
    }
}

fn same_group(leader: &VisibleEntityView, member: &VisibleEntityView) -> bool {
    member.id == leader.id
        || leader.regiment_id.is_some() && leader.regiment_id == member.regiment_id
}

fn movement(view: &PlayerView, squad: &BTreeSet<u32>, target: &Vec2i) -> SimCommand {
    SimCommand::Move {
        player_id: view.player_id,
        queued: None,
        entity_ids: squad.iter().copied().collect(),
        target: target.clone(),
        formation: Some(FormationType::Box),
        line_end: None,
        facing_milli_deg: None,
    }
}

fn keep_others(command: &mut SimCommand, squad: &BTreeSet<u32>) -> bool {
    let ids = match command {
        SimCommand::Move { entity_ids, .. }
        | SimCommand::AttackMove { entity_ids, .. }
        | SimCommand::AttackTarget { entity_ids, .. }
        | SimCommand::Guard { entity_ids, .. }
        | SimCommand::Stop { entity_ids, .. }
        | SimCommand::SetStance { entity_ids, .. }
        | SimCommand::SetFormation { entity_ids, .. } => entity_ids,
        _ => return true,
    };
    ids.retain(|id| !squad.contains(id));
    !ids.is_empty()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_repeatedly_lost_public_countdown_releases_a_flank_but_a_sustained_one_does_not() {
        let mut race = Race::default();
        assert!(!race.contested(100, Some((1, 300)), 100));
        assert!(!race.contested(125, Some((1, 275)), 100));
        assert!(!race.contested(150, Some((0, 300)), 100));
        assert!(race.contested(175, Some((1, 300)), 100));
        assert!(race.contested(220, Some((1, 255)), 100));
        assert!(!race.contested(280, Some((1, 195)), 100));
        // A brief lapse followed by the same realm is also a restart, not a new leader.
        assert!(!race.contested(290, None, 100));
        assert!(!race.contested(300, Some((1, 300)), 100));
        assert!(race.contested(320, Some((1, 310)), 100));
    }

    #[test]
    fn scouting_does_not_cancel_orders_for_the_rest_of_the_field_army() {
        let squad = BTreeSet::from([8, 9]);
        let mut move_army = SimCommand::AttackMove {
            player_id: 0,
            queued: None,
            entity_ids: vec![4, 8, 9, 12],
            target: Vec2i { x: 0, y: 0 },
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        };
        assert!(keep_others(&mut move_army, &squad));
        assert!(
            matches!(move_army, SimCommand::AttackMove { entity_ids, .. } if entity_ids == [4, 12])
        );
        let mut stop = SimCommand::Stop {
            player_id: 0,
            queued: None,
            entity_ids: vec![8, 9],
        };
        assert!(!keep_others(&mut stop, &squad));
    }
}
