//! A single independent detachment can look for an uncontested district while
//! the field army holds its ground. Early patrols and late stalemates share the same map memory.
mod frontier;

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    AgeId, CombatStance, EntityActionState, FormationType, RegimentState, SIM_TPS, SimCommand,
    Vec2i,
};
use serde::{Deserialize, Serialize};

use super::{
    army::keep_unclaimed,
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
    patrol: frontier::Patrol,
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
    pub fn isolated(&self, view: &PlayerView, patience: u32) -> bool {
        self.known.len() == 1
            && view.tick.saturating_sub(self.last_discovery) >= patience
            && view
                .hegemony_progress
                .as_ref()
                .is_some_and(|p| p.diplomacy.total_regions > 1)
    }

    pub fn members(&self) -> &BTreeSet<u32> {
        &self.members
    }

    /// Return control immediately, but remember explored ground and failed paths.
    pub fn stand_down(&mut self) {
        self.members.clear();
        self.mission = None;
    }

    pub fn plan(
        &mut self,
        view: &PlayerView,
        stalemate_ticks: u32,
        commands: &mut Vec<SimCommand>,
        settle_frontier: bool,
        reserved: &BTreeSet<u32>,
        blockers: &[u32],
    ) {
        if !self.members.is_disjoint(reserved) {
            // A field or home-defence order takes effect on this beat, even
            // between patrol reviews. Never filter it out with a stale claim.
            self.stand_down();
        }
        if !view.military_delegated
            || (view.age != AgeId::Imperial && !settle_frontier)
            || view.treaty_remaining_ticks > 0
            || super::army::threatened_town(view).is_some()
        {
            self.stand_down();
            return;
        }
        let review = view.tick >= self.next_review;
        let order = if review {
            self.next_review = view.tick + 4 * SIM_TPS;
            if settle_frontier
                && let Some(leader) = self
                    .mission
                    .as_ref()
                    .and_then(|m| view.own_entities.iter().find(|e| e.id == m.leader))
            {
                self.patrol.observe(view, leader);
            }
            self.review(view, stalemate_ticks, settle_frontier, reserved)
        } else {
            None
        };
        if !self.members.is_empty() {
            commands.retain_mut(|command| keep_unclaimed(command, &self.members));
            // Keep ownership between reviews without resetting the same attack
            // every military beat and exhausting the seat's command budget.
            if !review {
                return;
            }
            let contact = settle_frontier
                .then(|| {
                    blockers
                        .iter()
                        .filter_map(|&id| view.observed_actor(id))
                        .filter(|e| e.hp > 0)
                        .filter_map(|e| {
                            let range = view
                                .own_entities
                                .iter()
                                .filter(|unit| self.members.contains(&unit.id))
                                .map(|unit| distance(&point(unit), &point(e)))
                                .min()?;
                            (range <= 16_000_i64.pow(2)).then_some((range, e.id))
                        })
                        .min()
                })
                .flatten();
            if let Some((_, target_entity_id)) = contact {
                if view.own_entities.iter().any(|e| {
                    self.members.contains(&e.id)
                        && e.action == EntityActionState::Attacking
                        && e.target_entity_id == Some(target_entity_id)
                }) {
                    return;
                }
                commands.push(SimCommand::AttackTarget {
                    player_id: view.player_id,
                    queued: None,
                    entity_ids: self.members.iter().copied().collect(),
                    target_entity_id,
                });
            } else {
                commands.extend(order);
            }
        }
    }

    fn review(
        &mut self,
        view: &PlayerView,
        stalemate_ticks: u32,
        settle_frontier: bool,
        reserved: &BTreeSet<u32>,
    ) -> Option<SimCommand> {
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
                .find(|e| e.id == mission.leader && soldier(view, e) && !reserved.contains(&e.id));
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
                    if settle_frontier
                        && self.known.len() == 1
                        && mission.last_motion == mission.started
                    {
                        // If a packed exit did not move, choosing another soldier
                        // standing on the same tile sends the same failed patrol again.
                        for other in view.own_entities.iter().filter(|e| {
                            soldier(view, e) && distance(&point(e), &at) <= 1_800_i64.pow(2)
                        }) {
                            self.rested_leaders
                                .insert(other.id, view.tick + 45 * SIM_TPS);
                        }
                    }
                }
            }
            let goal = &mission.destination;
            let tile = (goal.y.div_euclid(1000) * view.map_width + goal.x.div_euclid(1000)) as u32;
            self.failed_tiles.insert(tile, view.tick + 4 * 60 * SIM_TPS);
            self.mission = None;
            self.members.clear();
        }
        let progress = view.hegemony_progress.as_ref()?;
        let frontier: Vec<_> = regions
            .iter()
            .filter(|r| {
                settle_frontier && r.owner_player_id.is_none() && r.controller_player_id.is_none()
            })
            .collect();
        if (regions.len() as i32 >= progress.diplomacy.total_regions && frontier.is_empty())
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
            .filter(|e| {
                soldier(view, e)
                    && !reserved.contains(&e.id)
                    && !super::tagged(view, &e.def_id, "siege")
            })
            .collect();
        soldiers.sort_by_key(|actor| {
            let def = &view.resolved_defs[&actor.def_id];
            (
                actor.action == EntityActionState::Attacking,
                actor.regiment_id.is_some_and(|id| {
                    !settle_frontier
                        || self.known.len() != 1
                        || view
                            .regiments
                            .iter()
                            .find(|r| r.id == id)
                            .is_some_and(|r| r.members.len() > 1)
                }),
                std::cmp::Reverse(def.vision_radius_tiles),
                std::cmp::Reverse(
                    def.locomotion
                        .as_ref()
                        .map_or(0, |l| l.speed_milli_per_tick),
                ),
                actor.id,
            )
        });
        if !frontier.is_empty() {
            soldiers.sort_by_key(|actor| {
                (
                    actor.action == EntityActionState::Attacking,
                    frontier
                        .iter()
                        .map(|region| distance(&point(actor), &capture(region)))
                        .min(),
                )
            });
        }
        // A mobile scout can leave a defended town, even when it is the only
        // non-garrison unit. Never strip the last unit from an undefended seat.
        let defended_home = settle_frontier
            && view.own_entities.iter().any(|town| {
                town.hp > 0
                    && town.is_complete
                    && super::tagged(view, &town.def_id, "town_center")
                    && view.own_entities.iter().any(|e| {
                        reserved.contains(&e.id)
                            && soldier(view, e)
                            && distance(&point(e), &point(town)) <= 12_000_i64.pow(2)
                    })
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
            if squad.len() == soldiers.len()
                && !(squad.len() == 1 && defended_home)
                && !(settle_frontier && mobile_reserve(view, &soldiers))
            {
                continue;
            }
            let region = frontier.iter().min_by_key(|region| {
                (
                    distance(&point(actor), &capture(region)),
                    region.id.as_str(),
                )
            });
            let site = region.and_then(|region| {
                self.patrol
                    .destination(view, actor, region, &self.failed_tiles)
            });
            let (district, destination) = if let Some((claim, at)) = site {
                (claim, Some(at))
            } else if region.is_none() {
                (
                    None,
                    survey::destination(view, &point(actor), &self.failed_tiles),
                )
            } else {
                (None, None)
            };
            if let Some(destination) = destination {
                self.mission = Some(Mission {
                    leader: actor.id,
                    destination: destination.clone(),
                    district,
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

// A full, idle mounted company can reconnoitre from a self-defending town.
// Waiting for another detachment here can strand the first company indefinitely:
// the herd planner replaces casualties but does not duplicate a healthy regiment.
fn mobile_reserve(view: &PlayerView, squad: &[&VisibleEntityView]) -> bool {
    if squad.len() < 2 || !view.hegemony_countdowns.is_empty() {
        return false;
    }
    let Some(id) = squad[0].regiment_id else {
        return false;
    };
    view.regiments.iter().any(|r| {
        r.id == id
            && r.state == RegimentState::Idle
            && r.size as usize == squad.len()
            && (super::tagged(view, &r.def_id, "cavalry")
                || super::tagged(view, &r.def_id, "scout"))
    }) && squad.iter().all(|e| {
        e.guard_target_id.is_none()
            && !e.queued_waypoints
            && !matches!(e.stance, CombatStance::NoAttack | CombatStance::StandGround)
    }) && view.own_entities.iter().any(|town| {
        town.hp > 0
            && town.is_complete
            && super::tagged(view, &town.def_id, "town_center")
            && view.resolved_defs[&town.def_id]
                .combat
                .as_ref()
                .is_some_and(|arms| !arms.weapons.is_empty())
    })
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

#[cfg(test)]
mod tests;
