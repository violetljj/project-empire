use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    CombatStance, EntityActionState, FormationType, RegimentView, SIM_TPS, SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};

use crate::{engine::PlayerView, regiments::config::RegimentRules};

use super::{
    guard,
    objectives::{distance, favorable, land_near, point, realm_holds, target},
    scout::Scout,
    soldier,
    strategy::Intent,
    tagged,
};

const RETRY: u32 = 4 * SIM_TPS;
const TACTICAL_PERIOD: u32 = 32;

#[derive(Clone, Debug, Deserialize, PartialEq, Serialize)]
pub(super) enum Task {
    Take { region: String, at: Vec2i },
    Advance(Vec2i),
    Guard(Vec2i),
    Scout(Vec2i),
    Raid(u32),
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Issued {
    task: Task,
    tick: u32,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct CaptureAttempt {
    region: String,
    at: Vec2i,
    started: u32,
    stalled_since: Option<u32>,
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Orders {
    issued: BTreeMap<u32, Issued>,
    scout: Scout,
    last_intent: Option<Intent>,
    next_plan: u32,
    claimed: BTreeSet<u32>,
    capture: Option<CaptureAttempt>,
    resume_capture: BTreeMap<String, u32>,
    guard_posts: guard::Posts,
}

#[derive(Default)]
struct Tactical {
    claimed: BTreeSet<u32>,
    commands: Vec<SimCommand>,
}

pub(super) struct Group<'a> {
    pub(super) members: Vec<u32>,
    pub(super) at: Vec2i,
    formation: Option<FormationType>,
    pub(super) regiment: Option<&'a RegimentView>,
}

impl Orders {
    pub fn claimed(&self) -> &BTreeSet<u32> {
        &self.claimed
    }

    pub fn planned(&self, intent: Intent) -> bool {
        self.last_intent == Some(intent)
    }

    pub fn decide(
        &mut self,
        view: &PlayerView,
        rules: &RegimentRules,
        intent: Intent,
        has_trade_territory: bool,
        route_regions: Option<&[String; 2]>,
        survey_at: Option<&Vec2i>,
    ) -> Vec<SimCommand> {
        let stocks = intent.is_stockpiling();
        if view.treaty_remaining_ticks > 0
            || intent.route.is_none() && intent.rival.is_none()
            || !stocks && !intent.intercept && threatened_town(view).is_some()
        {
            self.issued.clear();
            self.last_intent = None;
            self.claimed.clear();
            self.capture = None;
            return Vec::new();
        }
        if self.last_intent == Some(intent) && view.tick < self.next_plan {
            return Vec::new();
        }
        self.last_intent = Some(intent);
        self.next_plan = view.tick.saturating_add(TACTICAL_PERIOD);
        self.claimed.clear();
        let guarding_routes = stocks
            && has_trade_territory
            && (route_regions.is_some()
                || view
                    .own_entities
                    .iter()
                    .any(|actor| actor.action == EntityActionState::Trading));
        let mut groups = groups(view, stocks);
        if stocks
            && let Some(town) = threatened_town(view)
            && let Some((index, _)) = groups
                .iter()
                .enumerate()
                .min_by_key(|(_, group)| (distance(&group.at, &town), group.members[0]))
        {
            groups.remove(index);
        }
        if groups.is_empty() {
            self.issued.clear();
            return Vec::new();
        }
        let mut result = Tactical::default();
        let mut issued = std::mem::take(&mut self.issued);
        if guarding_routes {
            self.guard_trade(view, &groups, route_regions, &mut result, &mut issued);
        }
        if stocks
            && has_trade_territory
            && let Some(at) = survey_at
            && !view.is_visible(at.x.div_euclid(1000), at.y.div_euclid(1000))
            && let Some(group) = groups
                .iter()
                .filter(|group| !result.claimed.contains(&group.members[0]))
                .min_by_key(|group| (distance(&group.at, at), group.members[0]))
        {
            self.issue(
                view,
                group,
                Task::Scout(land_near(view, at, false)),
                &mut result,
                &mut issued,
            );
        }
        self.review_capture(view, &groups);
        let previous_capture = self
            .capture
            .as_ref()
            .filter(|_| stocks)
            .map(|site| (site.region.as_str(), &site.at));
        let Some((task, at)) = target(
            view,
            &groups,
            intent,
            &self.resume_capture,
            previous_capture,
        ) else {
            if let Some((index, destination)) =
                self.scout
                    .next(view, &groups, &result.claimed, stocks || intent.intercept)
            {
                self.issue(
                    view,
                    &groups[index],
                    Task::Scout(destination),
                    &mut result,
                    &mut issued,
                );
            }
            self.claimed = result.claimed;
            return result.commands;
        };
        let stationed = |group: &&Group| result.claimed.contains(&group.members[0]);
        let chosen = groups
            .iter()
            .filter(|group| !stationed(group))
            .filter(|group| intent.intercept || favorable(view, rules, group, &at))
            .min_by_key(|group| (distance(&group.at, &at), group.members[0]));
        if let Some(group) = chosen {
            if let Task::Take { region, at } = &task
                && self
                    .capture
                    .as_ref()
                    .is_none_or(|previous| previous.region != *region)
            {
                self.capture = Some(CaptureAttempt {
                    region: region.clone(),
                    at: at.clone(),
                    started: view.tick,
                    stalled_since: None,
                });
            }
            self.issue(view, group, task, &mut result, &mut issued);
        }
        self.claimed = result.claimed;
        result.commands
    }

    fn review_capture(&mut self, view: &PlayerView, groups: &[Group]) {
        self.resume_capture.retain(|_, ready| view.tick < *ready);
        let Some(attempt) = &mut self.capture else {
            return;
        };
        let region = view
            .regions
            .as_deref()
            .unwrap_or_default()
            .iter()
            .find(|region| region.id == attempt.region);
        if region.is_none_or(|region| realm_holds(view, region)) {
            self.capture = None;
            return;
        }
        let arrived = groups
            .iter()
            .any(|group| distance(&group.at, &attempt.at) < 4000_i64.pow(2));
        let taking = region
            .and_then(|region| region.capture.as_ref())
            .is_some_and(|capture| {
                capture.player_id == Some(view.player_id) && capture.progress_permille > 0
            });
        if taking {
            attempt.started = view.tick;
            attempt.stalled_since = None;
        } else if arrived {
            attempt.stalled_since.get_or_insert(view.tick);
        }
        // A marker may be reached while a neutral blocker lives elsewhere in the region.
        // Move on to scouting or another objective when presence yields no capture progress.
        if attempt
            .stalled_since
            .is_some_and(|tick| view.tick - tick >= 30 * SIM_TPS)
            || view.tick - attempt.started >= 90 * SIM_TPS
        {
            self.resume_capture
                .insert(attempt.region.clone(), view.tick + 60 * SIM_TPS);
            self.capture = None;
        }
    }

    fn guard_trade(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        route_regions: Option<&[String; 2]>,
        result: &mut Tactical,
        issued: &mut BTreeMap<u32, Issued>,
    ) {
        for station in self
            .guard_posts
            .positions(view, route_regions, groups.len())
        {
            if let Some((group, at, _)) = groups
                .iter()
                .filter(|group| !result.claimed.contains(&group.members[0]))
                .map(|group| {
                    let local = distance(&group.at, &station.marker) <= 5_500_i64.pow(2)
                        && view.known_region_id_at(
                            group.at.x.div_euclid(1000),
                            group.at.y.div_euclid(1000),
                        ) == Some(station.region.as_str());
                    let at = if local {
                        Vec2i {
                            x: group.at.x.div_euclid(1000) * 1000 + 500,
                            y: group.at.y.div_euclid(1000) * 1000 + 500,
                        }
                    } else {
                        station.approach.clone()
                    };
                    (group, at, local)
                })
                .min_by_key(|(group, at, local)| {
                    (!*local, distance(&group.at, at), group.members[0])
                })
            {
                self.issue(view, group, Task::Guard(at), result, issued);
            }
        }
    }

    fn issue(
        &mut self,
        view: &PlayerView,
        group: &Group,
        task: Task,
        result: &mut Tactical,
        previous: &mut BTreeMap<u32, Issued>,
    ) {
        let leader = group.members[0];
        result.claimed.extend(&group.members);
        let same = previous.remove(&leader).filter(|prior| prior.task == task);
        let arrived = matches!(&task, Task::Guard(at) if distance(&group.at, at) < 1900_i64.pow(2));
        let in_capture =
            matches!(&task, Task::Take { at, .. } if distance(&group.at, at) < 2900_i64.pow(2));
        let settling = arrived
            && group.members.iter().any(|id| {
                view.own_entities
                    .binary_search_by_key(id, |actor| actor.id)
                    .ok()
                    .is_some_and(|index| {
                        view.own_entities[index].action == EntityActionState::Moving
                    })
            });
        if let Some(prior) = same
            && !settling
            && (view.tick.saturating_sub(prior.tick) < RETRY || arrived || in_capture)
        {
            self.issued.insert(leader, prior);
            return;
        }
        let stance = match task {
            Task::Guard(_) => CombatStance::StandGround,
            Task::Scout(_) => CombatStance::Defensive,
            _ => CombatStance::Aggressive,
        };
        let player_id = view.player_id;
        if group.regiment.is_none_or(|group| group.stance != stance) {
            result.commands.push(SimCommand::SetStance {
                player_id,
                queued: None,
                entity_ids: group.members.clone(),
                stance,
            });
        }
        let entity_ids = group.members.clone();
        let formation = group.formation;
        let command = match &task {
            Task::Take { at: target, .. } | Task::Advance(target) => Some(SimCommand::AttackMove {
                player_id,
                queued: None,
                entity_ids,
                target: target.clone(),
                formation,
                line_end: None,
                facing_milli_deg: None,
            }),
            Task::Scout(target) => Some(SimCommand::Move {
                player_id,
                queued: None,
                entity_ids,
                target: target.clone(),
                formation,
                line_end: None,
                facing_milli_deg: None,
            }),
            Task::Guard(target) if !arrived => Some(SimCommand::Move {
                player_id,
                queued: None,
                entity_ids,
                target: target.clone(),
                formation,
                line_end: None,
                facing_milli_deg: None,
            }),
            Task::Guard(_) => Some(SimCommand::Stop {
                player_id,
                queued: None,
                entity_ids,
            }),
            Task::Raid(target) => Some(SimCommand::AttackTarget {
                player_id,
                queued: None,
                entity_ids,
                target_entity_id: *target,
            }),
        };
        result.commands.extend(command);
        self.issued.insert(
            leader,
            Issued {
                task,
                tick: view.tick,
            },
        );
    }
}

fn threatened_town(view: &PlayerView) -> Option<Vec2i> {
    view.own_entities
        .iter()
        .filter(|actor| tagged(view, &actor.def_id, "town_center"))
        .find(|actor| {
            actor.town_bell_active
                || view.visible_enemies.iter().any(|enemy| {
                    enemy.hp > 0
                        && tagged(view, &enemy.def_id, "military")
                        && distance(&point(actor), &point(enemy)) <= 9_000_i64.pow(2)
                })
        })
        .map(point)
}

pub(super) fn conflicts(order: &SimCommand, claimed: &BTreeSet<u32>) -> bool {
    let recipients = match order {
        SimCommand::SetStance { entity_ids, .. } | SimCommand::SetFormation { entity_ids, .. } => {
            entity_ids
        }
        _ => super::super::order_recipients(order),
    };
    recipients.iter().any(|id| claimed.contains(id))
}

fn groups(view: &PlayerView, split_for_trade: bool) -> Vec<Group<'_>> {
    let own = |id: u32| {
        view.own_entities
            .binary_search_by_key(&id, |actor| actor.id)
            .is_ok()
    };
    let mut groups: Vec<_> = view
        .regiments
        .iter()
        .filter_map(|regiment| {
            let members: Vec<_> = regiment
                .members
                .iter()
                .filter_map(|&id| u32::try_from(id).ok())
                .filter(|&id| own(id))
                .collect();
            (!members.is_empty()).then(|| Group {
                members,
                at: regiment.center.clone(),
                formation: Some(regiment.formation),
                regiment: Some(regiment),
            })
        })
        .collect();
    let spare = view
        .own_entities
        .iter()
        .filter(|actor| actor.regiment_id.is_none() && soldier(view, actor));
    let regiments = groups.len();
    for actor in spare {
        let at = point(actor);
        if let Some(group) = groups[regiments..].iter_mut().find(|group| {
            !split_for_trade
                || group.members.len() < 4 && distance(&group.at, &at) <= 7_000_i64.pow(2)
        }) {
            group.members.push(actor.id);
        } else {
            groups.push(Group {
                members: vec![actor.id],
                at,
                formation: None,
                regiment: None,
            });
        }
    }
    groups
}
