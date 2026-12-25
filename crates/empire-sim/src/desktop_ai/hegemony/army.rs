mod breakout;
mod campaign;
mod column;
mod conquest;
mod defense;
mod dispatch;
#[cfg(test)]
mod dispatch_tests;
mod groups;
mod interdict;
mod muster;
mod relief;
mod reserve;
mod shoulder;
mod stations;
mod strike;
mod window;
mod wing;

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    CombatStance, EntityActionState, FormationType, RegimentView, SIM_TPS, SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};

use crate::{engine::PlayerView, regiments::config::RegimentRules};

use super::{
    guard,
    objectives::{distance, favorable, land_near, point, realm_holds, target},
    scout::{Scout, Survey},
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
    Escort(u32),
    Muster(Vec2i),
    Scout(Vec2i),
    Raid(u32),
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Issued {
    task: Task,
    tick: u32,
    #[serde(default)]
    start: u32,
    #[serde(default)]
    retries: u8,
    #[serde(default)]
    at: Option<Vec2i>,
    #[serde(default)]
    members: Vec<u32>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct CaptureAttempt {
    region: String,
    at: Vec2i,
    started: u32,
    stalled_since: Option<u32>,
    #[serde(default)]
    best_gap: Option<i64>,
    #[serde(default)]
    best_progress: i32,
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Orders {
    issued: BTreeMap<u32, Issued>,
    sighting: Option<conquest::Sighting>,
    #[serde(skip_serializing_if = "Option::is_none")]
    rally: Option<muster::Rally>,
    scout: Scout,
    search: breakout::Search,
    #[serde(skip_serializing_if = "Option::is_none")]
    wing: Option<wing::Sweep>,
    last_intent: Option<Intent>,
    next_plan: u32,
    claimed: BTreeSet<u32>,
    capture: Option<CaptureAttempt>,
    bridgehead: Option<(String, u32)>,
    resume_capture: BTreeMap<String, u32>,
    relieve_until: BTreeMap<u32, u32>,
    guard_posts: guard::Posts,
    convoy: Option<(i32, Vec2i, u32)>,
    #[serde(skip_serializing_if = "Option::is_none")]
    cart_sample: Option<(u32, Vec2i, u32)>,
    rested_scouts: BTreeMap<u32, u32>,
    column: column::Watch,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    contacts: Vec<shoulder::Contact>,
}

#[derive(Default)]
struct Tactical {
    coordinated: bool,
    steady_intercept: bool,
    battery: Option<muster::Battery>,
    working_road: bool,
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
    pub reserve_columns: usize,
    pub coordinated: bool,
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
        let breakout =
            field.coordinated && intent.operation == Some(super::strategy::Operation::Breakout);
        if !breakout {
            self.search.clear();
        }
        let sweep = wing::needed(view, intent, field.reserve_columns);
        if !sweep {
            self.wing = None;
        }
        let stocks = intent.is_stockpiling();
        if view.treaty_remaining_ticks > 0
            || intent.route.is_none()
                && intent.rival.is_none()
                && !field.trade_priority
                && !field.coordinated
            || !stocks && !intent.intercept && threatened_town(view).is_some()
        {
            self.issued.clear();
            self.column = column::Watch::default();
            self.cart_sample = None;
            self.last_intent = None;
            self.rally = None;
            self.claimed.clear();
            self.capture = None;
            self.bridgehead = None;
            if !view.conquest {
                self.sighting = None;
            }
            return Vec::new();
        }
        if self.last_intent == Some(intent)
            && view.tick < self.next_plan
            && self.claimed.is_disjoint(field.reserved)
        {
            return Vec::new();
        }
        let steady_intercept = self.last_intent == Some(intent)
            && intent.intercept
            && view.hegemony_countdowns.iter().any(|clock| {
                Some(clock.player_id) == intent.rival
                    && [clock.economy, clock.diplomacy]
                        .into_iter()
                        .flatten()
                        .min()
                        .is_some_and(|left| left > (90 * SIM_TPS) as i32)
            });
        self.last_intent = Some(intent);
        if !intent.intercept || intent.route != Some(super::Route::Economy) {
            self.cart_sample = None;
        }
        self.next_plan = view.tick.saturating_add(TACTICAL_PERIOD);
        self.claimed.clear();
        // When changing fronts, protect real crossings, not speculative
        // market sites. The economy can still build a replacement road.
        let live_only = field.coordinated && (intent.intercept || breakout);
        let route_regions = if live_only {
            trade.working_stops(view)
        } else {
            trade.guard_regions()
        };
        let working_road = live_only && has_trade_territory && route_regions.is_some();
        let defending_lane = working_road
            || !live_only
                && intent.intercept
                && has_trade_territory
                && intent.route == Some(super::Route::Economy)
                && trade.in_service(view);
        let guarding_routes = defending_lane
            || !live_only
                && (stocks || field.trade_priority)
                && has_trade_territory
                && (route_regions.is_some()
                    || view
                        .own_entities
                        .iter()
                        .any(|actor| actor.action == EntityActionState::Trading));
        let mut groups = groups::collect(
            view,
            field.coordinated
                || guarding_routes
                || intent.route.is_some()
                || intent.settle_frontier
                || intent.stalled,
            field.reserved,
        );
        let mut result = Tactical {
            coordinated: field.coordinated,
            steady_intercept,
            working_road,
            ..Tactical::default()
        };
        if field.coordinated {
            groups.retain(|g| reserve::free_for_battle(view, &result, g));
        }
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
            self.bridgehead = None;
            return Vec::new();
        }
        let mut issued = std::mem::take(&mut self.issued);
        self.column.review(view, result.coordinated, &issued);
        let posts = if guarding_routes {
            self.guard_posts
                .positions(view, route_regions.as_deref(), groups.len())
        } else {
            Vec::new()
        };
        self.post_guards(view, &groups, posts, intent, &mut result, &mut issued);
        groups.retain(|group| !result.claimed.contains(&group.members[0]));
        if sweep {
            self.search_wing(view, &groups, &mut result, &mut issued);
            groups.retain(|group| !result.claimed.contains(&group.members[0]));
        }
        if groups.is_empty() || intent.route.is_none() && intent.rival.is_none() {
            self.claimed = result.claimed;
            self.capture = None;
            return result.commands;
        }
        if (stocks || field.trade_priority && !intent.intercept && groups.len() >= 2)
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
        if view.conquest
            && let Some(rival) = intent.rival
            && self.converge(view, &groups, rival, &mut result, &mut issued)
        {
            self.capture = None;
            self.claimed = result.claimed;
            return result.commands;
        }
        if view.conquest || view.hegemony_progress.is_none() {
            self.breach(view, &groups, intent, &mut result, &mut issued);
        } else if intent.operation.is_none()
            || matches!(
                intent.operation,
                Some(super::strategy::Operation::Breach | super::strategy::Operation::Interrupt)
            )
        {
            self.standard_front(view, &groups, intent, &mut result, &mut issued);
        }
        groups.retain(|group| !result.claimed.contains(&group.members[0]));
        self.review_capture(view, &groups, &issued);
        let cutting_trade = intent.intercept && intent.route == Some(super::Route::Economy);
        if field.coordinated && cutting_trade {
            if self.interdict(view, &mut groups, intent, &mut result, &mut issued)
                || groups.is_empty()
            {
                self.claimed = result.claimed;
                self.capture = None;
                return result.commands;
            }
        } else if intent.operation.is_some()
            && !cutting_trade
            && (self.campaign(view, &groups, intent, &field, &mut result, &mut issued)
                || intent.operation == Some(super::strategy::Operation::Bank))
        {
            self.claimed = result.claimed;
            return result.commands;
        }
        let previous_capture = self
            .capture
            .as_ref()
            .map(|site| (site.region.as_str(), &site.at));
        let objective = target(
            view,
            &groups,
            intent,
            &self.resume_capture,
            previous_capture,
            field.blockers,
            if defending_lane {
                route_regions.as_deref().unwrap_or_default()
            } else {
                &[]
            },
        );
        let Some((task, at)) = self.pursue_convoy(view, intent, objective) else {
            self.rotate_scouts(view, &mut groups, &issued);
            if let Some((index, destination)) = self.scout.next(
                view,
                &groups,
                &result.claimed,
                stocks || intent.intercept || view.conquest,
                if intent.operation.is_none() {
                    Survey::Frontier
                } else if !field.coordinated && field.reserve_columns >= 3 {
                    Survey::Flank
                } else {
                    Survey::Centre
                },
            ) {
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
        let candidates = groups
            .iter()
            .filter(|group| intent.intercept || favorable(view, rules, group, &at));
        let resistance = super::objectives::pressure(view, &at) as usize;
        let nearest = |group: &&Group| {
            let committed = issued
                .get(&group.members[0])
                .is_some_and(|prior| prior.task == task);
            (
                group.siege(view),
                matches!(task, Task::Take { .. })
                    && group
                        .members
                        .iter()
                        .any(|id| self.relieve_until.contains_key(id)),
                distance(&group.at, &at).isqrt()
                    + resistance.saturating_sub(group.members.len()) as i64 * 4000
                    - if committed { 8_000 } else { 0 },
                group.members[0],
            )
        };
        let chosen = if intent.stalled
            && let Task::Take { region, .. } = &task
            && self
                .capture
                .as_ref()
                .is_none_or(|attempt| attempt.region != *region)
            && let Some(marker) = view.regions.iter().flatten().find(|r| r.id == *region)
        {
            // Classify a company once, not on each comparison of the sort.
            let mut nearby = candidates
                .clone()
                .map(|group| (nearest(&group), group))
                .collect::<Vec<_>>();
            if nearby.len() > 3 {
                nearby.select_nth_unstable_by_key(3, |&(rank, _)| rank);
                nearby.truncate(3);
            }
            let mut approach = survey::capture_approaches(view, region, &marker.capture_tile);
            nearby
                .into_iter()
                .filter_map(|((siege, rested, _, leader), group)| {
                    let start = super::scout::tile(&group.at);
                    let (steps, at) = approach(start)?;
                    // Keep relief priority: a short static path can still be jammed.
                    Some((
                        (siege, rested, steps, leader),
                        group,
                        Task::Take {
                            region: region.clone(),
                            at,
                        },
                    ))
                })
                .min_by_key(|(key, _, _)| *key)
                .map(|(_, group, task)| (group, task))
        } else {
            None
        }
        .or_else(|| {
            candidates
                .clone()
                .min_by_key(nearest)
                .map(|group| (group, task.clone()))
        });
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
                    best_gap: None,
                    best_progress: 0,
                });
            }
            // Hold the flag with one unit. A supporting company clears the
            // approach instead of stopping on top of that same marker.
            if let Task::Take { at, .. } = &task
                && (intent.intercept || field.reserve_columns > 1)
                && resistance >= group.members.len()
            {
                let mut needed = resistance + 1 - group.members.len();
                let mut supports: Vec<_> = candidates
                    .filter(|other| other.members[0] != group.members[0] && !other.siege(view))
                    .collect();
                supports.sort_unstable_by_key(nearest);
                for support in supports.into_iter().take(field.reserve_columns.max(1)) {
                    let clear = Task::Advance(at.clone());
                    self.issue(view, support, clear, &mut result, &mut issued);
                    needed = needed.saturating_sub(support.members.len());
                    if needed == 0 {
                        break;
                    }
                }
            }
            self.issue(view, group, task, &mut result, &mut issued);
        }
        self.claimed = result.claimed;
        result.commands
    }
}

pub(super) fn threatened_town(view: &PlayerView) -> Option<Vec2i> {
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

// The military deputy can address several loose troops in one order. A
// sentry's reservation must not discard a march for the other bank as well.
pub(super) fn keep_unclaimed(order: &mut SimCommand, claimed: &BTreeSet<u32>) -> bool {
    let ids = match order {
        SimCommand::Move { entity_ids, .. }
        | SimCommand::AttackMove { entity_ids, .. }
        | SimCommand::AttackGround { entity_ids, .. }
        | SimCommand::AttackTarget { entity_ids, .. }
        | SimCommand::Guard { entity_ids, .. }
        | SimCommand::Stop { entity_ids, .. }
        | SimCommand::SetStance { entity_ids, .. }
        | SimCommand::SetFormation { entity_ids, .. } => entity_ids,
        _ => return !conflicts(order, claimed),
    };
    ids.retain(|id| !claimed.contains(id));
    !ids.is_empty()
}
