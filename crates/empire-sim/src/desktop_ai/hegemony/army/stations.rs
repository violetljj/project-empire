//! Allocate existing guards before sending relief. A column passing through a
//! market must not take the only guard along, nor should an occupation be
//! abandoned as soon as its flag changes colour.
#[cfg(test)]
mod tests;

use super::super::{
    Route,
    guard::Station,
    objectives::{capture, land_near, opposition, point, pressure, realm_holds, trade_interest},
    soldier,
    strategy::Intent,
};
use super::{
    BTreeMap, EntityActionState, Group, Issued, Orders, PlayerView, SIM_TPS, Tactical, Task, Vec2i,
    distance, threatened_town,
};

// A fresh territorial countdown need not send the whole relief force past
// raiders already inside town. Never recall the field army or spend the last
// interceptor on a short race. Only use soldiers and attackers in our view.
fn local_relief(
    view: &PlayerView,
    mobile: &[&Group],
    issued: &BTreeMap<u32, Issued>,
    spare: usize,
    territorial_ticks: Option<i32>,
) -> Option<(usize, u32)> {
    if spare == 0 && territorial_ticks.is_none_or(|left| left <= 120 * SIM_TPS as i32) {
        return None;
    }
    let town = threatened_town(view)?;
    let (index, guard) = mobile
        .iter()
        .enumerate()
        .filter(|(_, g)| distance(&g.at, &town) <= 12_000_i64.pow(2))
        .min_by_key(|(_, g)| {
            let engaged = issued
                .get(&g.members[0])
                .is_some_and(|order| matches!(order.task, Task::Raid(_)));
            (!engaged, distance(&g.at, &town), g.members[0])
        })?;
    let last = issued.get(&guard.members[0]);
    let raider = view
        .visible_enemies
        .iter()
        .filter(|e| {
            e.owner_id >= 0
                && soldier(view, e)
                && view.resolved_defs[&e.def_id].combat.is_some()
                && distance(&point(e), &town) <= 9_000_i64.pow(2)
                && !view
                    .other_players
                    .iter()
                    .any(|p| p.player_id == e.owner_id && p.has_truce)
        })
        .min_by_key(|e| {
            // Keep the same target through small changes in the melee.
            let engaging = last.is_some_and(|order| order.task == Task::Raid(e.id));
            (!engaging, distance(&point(e), &guard.at), e.id)
        })?;
    Some((index, raider.id))
}

fn on_post(view: &PlayerView, at: &Vec2i, station: &Station) -> bool {
    distance(at, &station.marker) <= 5500_i64.pow(2)
        && view.known_region_id_at(at.x.div_euclid(1000), at.y.div_euclid(1000))
            == Some(station.region.as_str())
}

// A pursuit may continue briefly after the public timer disappears.
// During that grace period only local replacements make sense.
fn can_reach_post(view: &PlayerView, group: &Group, at: &Vec2i, deadline: Option<i32>) -> bool {
    let gap = distance(&group.at, at).isqrt();
    let Some(left) = deadline else {
        return gap <= 18_000;
    };
    group
        .mobility(view)
        .is_some_and(|(speed, _)| gap / speed + i64::from(super::RETRY) < i64::from(left))
}

/// A few laggards can put a company's center off the flag even while
/// most men are holding it. Reserve that existing watch only; a new
/// Move / SetStance would address the stragglers too and reset the march.
fn bridge_watch<'a>(
    view: &PlayerView,
    mobile: &[&'a Group<'a>],
    station: &Station,
    result: &Tactical,
) -> Option<&'a Group<'a>> {
    mobile
        .iter()
        .copied()
        .filter(|g| {
            if g.members.len() < 3 || !super::reserve::free_for_battle(view, result, g) {
                return false;
            }
            let mut on_flag = false;
            let mut sentries = 0;
            for id in &g.members {
                let Ok(i) = view.own_entities.binary_search_by_key(id, |e| e.id) else {
                    continue;
                };
                let actor = &view.own_entities[i];
                if actor.hp > 0
                    && actor.garrisoned_in_id.is_none()
                    && actor.action != EntityActionState::Moving
                    && on_post(view, &point(actor), station)
                {
                    sentries += 1;
                    on_flag |= distance(&point(actor), &station.marker) < 2900_i64.pow(2);
                }
            }
            on_flag && sentries >= 3 && sentries > g.members.len() / 2
        })
        .min_by_key(|g| {
            (
                g.members.len(),
                distance(&g.at, &station.marker),
                g.members[0],
            )
        })
}

fn sentry<'a>(
    view: &PlayerView,
    mobile: &[&'a Group<'a>],
    station: &Station,
    issued: &BTreeMap<u32, Issued>,
    result: &Tactical,
    stationed: bool,
) -> Option<(&'a Group<'a>, Vec2i)> {
    let previous = |g: &Group| {
        issued.get(&g.members[0]).and_then(|last| match &last.task {
            Task::Guard(at)
                if on_post(view, at, station) && distance(at, &g.at) <= 1500_i64.pow(2) =>
            {
                Some(at.clone())
            }
            _ => None,
        })
    };
    let moving = |g: &Group| {
        view.own_entities
            .binary_search_by_key(&g.members[0], |e| e.id)
            .is_ok_and(|j| view.own_entities[j].action == EntityActionState::Moving)
    };
    let local = mobile
        .iter()
        .copied()
        .filter(|g| !result.claimed.contains(&g.members[0]) && on_post(view, &g.at, station))
        .filter(|g| !stationed || !moving(g) || previous(g).is_some())
        .min_by_key(|g| {
            (
                moving(g),
                g.members.len(),
                previous(g).is_none(),
                g.members[0],
            )
        });
    let group = local?;
    Some((group, previous(group).unwrap_or_else(|| group.at.clone())))
}

impl Orders {
    // Breaking a territorial lead can take two flags. Keep only the latest
    // confirmed capture for the short crossing to the next one. A guard
    // order (including a retry or a change of sentry) never renews the lease.
    fn update_bridgehead(
        &mut self,
        view: &PlayerView,
        issued: &BTreeMap<u32, Issued>,
        intent: Intent,
    ) {
        if !intent.intercept || intent.route != Some(Route::Diplomacy) {
            self.bridgehead = None;
            return;
        }
        let held = |id: &str| {
            view.regions.iter().flatten().any(|region| {
                region.id == id
                    && realm_holds(view, region)
                    && view.is_visible(region.capture_tile.x, region.capture_tile.y)
            })
        };
        if let Some(region) = issued.values().find_map(|order| match &order.task {
            Task::Take { region, .. } if held(region) => Some(region),
            _ => None,
        }) {
            self.bridgehead = Some((region.clone(), view.tick.saturating_add(40 * SIM_TPS)));
        } else if self
            .bridgehead
            .as_ref()
            .is_some_and(|(id, until)| view.tick >= *until || !held(id))
        {
            self.bridgehead = None;
        }
    }

    pub(super) fn post_guards(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        mut posts: Vec<Station>,
        intent: Intent,
        result: &mut Tactical,
        issued: &mut BTreeMap<u32, Issued>,
    ) {
        let intercept = intent.intercept;
        let trade_posts = posts.len();
        self.update_bridgehead(view, issued, intent);
        let mut picket = None;
        let holding_lead = !intercept
            && view
                .hegemony_countdowns
                .iter()
                .any(|c| c.player_id == view.player_id && c.diplomacy.is_some());
        // A lone explorer can leave a safe, fully annexed flag. This only
        // waives the fresh-capture post, never a road, occupation or alarm.
        let exploring = intent.operation.is_some()
            && matches!(groups, [only] if only.members.len() == 1)
            && super::super::scout::missing_districts(view);
        for region in view
            .regions
            .iter()
            .flatten()
            .filter(|r| realm_holds(view, r))
        {
            if posts.iter().any(|s| s.region == region.id) {
                continue;
            }
            let marker = capture(region);
            let threatened =
                region.capture.as_ref().is_some_and(|c| {
                    c.contested || c.player_id.is_some_and(|id| id != view.player_id)
                }) || pressure(view, &marker) > 0;
            // Preserve the observed crossing with an existing local company.
            // No speculative reinforcement, never spend the last mobile reserve.
            let crossing = result.coordinated
                && !intercept
                && !intent.stalled
                && groups.len() >= 3
                && trade_interest(view, region)
                && region.occupied_value_permille.unwrap_or(1000) == 1000;
            let just_taken = (holding_lead || crossing)
                && !exploring
                && issued.values().any(|order| match &order.task {
                    Task::Take { region: id, .. } => id == &region.id,
                    Task::Guard(at) => distance(at, &marker) <= 5500_i64.pow(2),
                    _ => false,
                });
            let temporary = region.occupied_value_permille.is_none() && !threatened && !just_taken;
            if temporary
                && self
                    .bridgehead
                    .as_ref()
                    .is_none_or(|(id, _)| id != &region.id)
            {
                continue;
            }
            let post = Station {
                region: region.id.clone(),
                approach: marker.clone(),
                marker,
            };
            if temporary {
                picket = Some(post);
            } else {
                posts.push(post);
            }
        }
        // Existing road guards, occupations and threatened posts come first.
        // As with any intercept, do not call reinforcements to an empty flag.
        posts.extend(picket);
        if posts.is_empty() && (!intercept || view.visible_enemies.is_empty()) {
            return;
        }
        // A cart passing our picket is a short-lived opening. Don't tie the
        // closest interceptors to a post and send a column from miles away.
        let mut mobile = groups.iter().filter(|g| !g.siege(view)).collect::<Vec<_>>();
        let mut budget = mobile.len().saturating_sub(usize::from(intercept));
        // Book the smallest local sentry before choosing a cart hunter or
        // home relief. An enemy convoy passing a guarded flag isn't a reason
        // to vacate it. If outnumbered, keep the final column for the race.
        let road_count = if result.working_road { trade_posts } else { 0 };
        let mut vacant = Vec::new();
        for (i, station) in posts.iter().take(road_count).enumerate() {
            if budget == 0 {
                return;
            }
            if let Some((group, anchor)) = sentry(view, &mobile, station, issued, result, true) {
                self.issue(view, group, Task::Guard(anchor), result, issued);
                mobile.retain(|g| g.members[0] != group.members[0]);
                budget -= 1;
            } else {
                vacant.push((i, station));
            }
        }
        // Head count matters as well as the number of formations. Two
        // vacancies must not turn the main fighting regiment into sentries
        // while a lone scout is left to break the enemy's clock. Allow one
        // loose band and compare transit to the actual public deadline; a
        // long crossing can still be worthwhile early in a territorial race.
        let mut replacements = (mobile.iter().map(|g| g.members.len()).sum::<usize>() / 2).max(4);
        let deadline = view
            .hegemony_countdowns
            .iter()
            .filter(|c| Some(c.player_id) == intent.rival)
            .filter_map(|c| {
                if intent.route == Some(Route::Economy) {
                    c.economy
                } else {
                    c.diplomacy
                }
            })
            .min();
        let reserve = |g: &Group, e: &crate::engine::VisibleEntityView| {
            let gap = distance(&g.at, &point(e));
            if road_count > 0 {
                super::interdict::pursuit_time(view, g, e).map(|ticks| (ticks, g.members[0]))
            } else {
                (gap <= 8_000_i64.pow(2)).then_some((gap, g.members[0]))
            }
        };
        if intercept
            && intent.route == Some(Route::Economy)
            && let Some(rival) = intent.rival
            && let Some((_, leader)) = view
                .visible_enemies
                .iter()
                .filter(|e| {
                    e.hp > 0
                        && e.action == EntityActionState::Trading
                        && opposition(view, e.owner_id, rival)
                })
                .flat_map(|e| mobile.iter().filter_map(move |g| reserve(g, e)))
                .min()
        {
            mobile.retain(|g| g.members[0] != leader);
        }
        if intercept && !mobile.is_empty() {
            let territorial_ticks = view
                .hegemony_countdowns
                .iter()
                .find(|c| {
                    intent.route == Some(Route::Diplomacy) && Some(c.player_id) == intent.rival
                })
                .and_then(|c| c.diplomacy);
            if let Some((index, raider)) =
                local_relief(view, &mobile, issued, budget, territorial_ticks)
            {
                self.issue(view, mobile[index], Task::Raid(raider), result, issued);
                budget = budget.saturating_sub(1);
            }
        }
        for (i, station) in posts.iter().enumerate().skip(road_count) {
            if budget == 0 {
                return;
            }
            if let Some((group, anchor)) = sentry(view, &mobile, station, issued, result, false) {
                let anchor = if result.coordinated
                    && i >= trade_posts
                    && distance(&group.at, &station.marker) > 2900_i64.pow(2)
                {
                    land_near(view, &station.marker, true)
                } else {
                    anchor
                };
                self.issue(view, group, Task::Guard(anchor), result, issued);
                budget -= 1;
            } else if result.coordinated
                && i >= trade_posts
                && let Some((id, until)) = &self.bridgehead
                && *id == station.region
                && view.tick < *until
                && threatened_town(view).is_none()
                && let Some(guard) = bridge_watch(view, &mobile, station, result)
            {
                // Never split a regiment. This only filters conflicting
                // orders; it does not issue a stance or renew the lease.
                result.claimed.extend(&guard.members);
                self.next_plan = self.next_plan.min(*until);
                budget -= 1;
            } else if i < trade_posts || holding_lead {
                vacant.push((i, station));
            }
        }
        for (i, station) in vacant {
            if budget == 0 {
                break;
            }
            let at = if i < trade_posts {
                station.approach.clone()
            } else {
                land_near(view, &station.marker, true)
            };
            let replacing = i < road_count;
            let Some(group) = mobile.iter().copied()
                .filter(|g| !result.claimed.contains(&g.members[0]))
                .filter(|g| !replacing || g.members.len() <= replacements
                    && can_reach_post(view, g, &at, deadline))
                .min_by_key(|g| {
                    let en_route = issued.get(&g.members[0]).is_some_and(|prior| {
                        matches!(&prior.task, Task::Guard(goal) | Task::Advance(goal) if goal == &at)
                    });
                    (!en_route, distance(&g.at, &at), g.members[0])
                })
            else { continue; };
            if replacing {
                replacements -= group.members.len();
            }
            // A vacant commercial post needs a sentry; a threatened flag
            // needs a force able to engage the enemy before settling down.
            let task = if i < trade_posts || result.coordinated {
                Task::Guard(at)
            } else {
                Task::Advance(at)
            };
            self.issue(view, group, task, result, issued);
            budget -= 1;
        }
        if result.coordinated && budget > 0 && threatened_town(view).is_none() {
            // Reserving a post before interception is not the same as
            // guarding a live cart. Also answer raids on our own clock.
            self.reinforce_posts(view, &mobile, budget, &posts[..trade_posts], result, issued);
        }
    }
}
