mod groups;

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    CombatStance, EntityActionState, EntityKind, FormationType, RegimentView, SIM_TPS, SimCommand,
    Vec2i,
};
use serde::{Deserialize, Serialize};

use crate::{engine::PlayerView, regiments::config::RegimentRules};

use super::{
    guard,
    objectives::{distance, favorable, land_near, point, realm_holds, target},
    scout::Scout,
    strategy::Intent,
    survey, tagged,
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

pub(super) struct Field<'a> {
    pub blockers: Option<&'a [u32]>,
    pub reserved: &'a BTreeSet<u32>,
    pub trade_priority: bool,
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
        trade: &super::trade::Routes,
        field: Field<'_>,
    ) -> Vec<SimCommand> {
        let stocks = intent.is_stockpiling();
        if view.treaty_remaining_ticks > 0
            || intent.route.is_none() && intent.rival.is_none() && !field.trade_priority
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
        let route_regions = trade.guard_regions();
        let guarding_routes = (stocks || field.trade_priority)
            && has_trade_territory
            && (route_regions.is_some()
                || view
                    .own_entities
                    .iter()
                    .any(|actor| actor.action == EntityActionState::Trading));
        let mut groups = groups::collect(
            view,
            stocks || guarding_routes || intent.settle_frontier || intent.stalled,
            field.reserved,
        );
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
            self.guard_trade(
                view,
                &groups,
                route_regions.as_deref(),
                &mut result,
                &mut issued,
            );
            if intent.route.is_none() && intent.rival.is_none() {
                self.claimed = result.claimed;
                return result.commands;
            }
        }
        if stocks
            && has_trade_territory
            && let Some(at) = trade.survey_at()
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
        if intent.stalled
            && let Some(rival) = intent.rival
            && let Some((siege, fort)) = siege_target(view, &groups, rival, &result.claimed)
        {
            self.issue(view, siege, Task::Raid(fort), &mut result, &mut issued);
        }
        self.review_capture(view, &groups);
        let previous_capture = self
            .capture
            .as_ref()
            .filter(|_| stocks || intent.stalled)
            .map(|site| (site.region.as_str(), &site.at));
        let Some((task, at)) = target(
            view,
            &groups,
            intent,
            &self.resume_capture,
            previous_capture,
            field.blockers,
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
        let candidates = groups
            .iter()
            .filter(|group| !stationed(group))
            .filter(|group| intent.intercept || favorable(view, rules, group, &at));
        let nearest = |group: &&Group| (distance(&group.at, &at), group.members[0]);
        let chosen = if intent.stalled
            && let Task::Take { region, .. } = &task
            && self
                .capture
                .as_ref()
                .is_none_or(|attempt| attempt.region != *region)
            && let Some(marker) = view.regions.iter().flatten().find(|r| r.id == *region)
        {
            let mut nearby = candidates.clone().collect::<Vec<_>>();
            nearby.sort_unstable_by_key(nearest);
            nearby
                .into_iter()
                .take(3)
                .filter_map(|group| {
                    let start = super::scout::tile(&group.at);
                    let (steps, at) =
                        survey::capture_approach(view, start, region, &marker.capture_tile)?;
                    Some((
                        steps,
                        group,
                        Task::Take {
                            region: region.clone(),
                            at,
                        },
                    ))
                })
                .min_by_key(|(steps, group, _)| (*steps, group.members[0]))
                .map(|(_, group, task)| (group, task))
        } else {
            None
        }
        .or_else(|| candidates.min_by_key(nearest).map(|group| (group, task)));
        if let Some((group, task)) = chosen {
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
        route_regions: Option<&[&str]>,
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
        let settling = (arrived || in_capture)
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
            // A group still executing AttackMove near a flag need not stop by
            // itself. Give the capture rule a stationary unit on the objective.
            Task::Take { .. } if in_capture && settling => Some(SimCommand::Stop {
                player_id,
                queued: None,
                entity_ids,
            }),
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

fn siege_target<'a, 'v>(
    view: &PlayerView,
    groups: &'a [Group<'v>],
    rival: i32,
    claimed: &BTreeSet<u32>,
) -> Option<(&'a Group<'v>, u32)> {
    let forts = view.visible_enemies.iter().filter(|actor| {
        actor.owner_id == rival
            && actor.hp > 0
            && actor.is_complete
            && view.resolved_defs.get(&actor.def_id).is_some_and(|def| {
                def.kind == EntityKind::Building
                    && (def.combat.is_some() || def.tags.iter().any(|tag| tag == "town_center"))
            })
    });
    let siege = groups.iter().filter(|group| {
        !claimed.contains(&group.members[0])
            && group.members.iter().any(|id| {
                view.own_entities
                    .binary_search_by_key(id, |actor| actor.id)
                    .ok()
                    .is_some_and(|index| tagged(view, &view.own_entities[index].def_id, "siege"))
            })
    });
    siege
        .flat_map(|group| forts.clone().map(move |fort| (group, fort)))
        .min_by_key(|(group, fort)| (distance(&group.at, &point(fort)), group.members[0], fort.id))
        .map(|(group, fort)| (group, fort.id))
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
