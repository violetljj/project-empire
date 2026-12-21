//! The council allocates the garrison, escorts and flag parties first. Give the
//! remaining companies one shared front instead of feeding them to separate
//! skirmishes. Never order the unit on a flag to join its own relief column.
use super::super::objectives::{capture, opposition, pressure, stronghold};
use super::{
    BTreeMap, CombatStance, Group, Intent, Issued, Orders, PlayerView, Tactical, Task, Vec2i,
    conquest::at_wall, distance, land_near, point, realm_holds, tagged, threatened_town,
};
use crate::engine::VisibleEntityView;
use empire_contracts::generated::{DiplomaticStance, EntityKind};

#[cfg(test)]
mod tests;

// Don't draw the last few soldiers off patrol. These are targets, not hard
// head counts: send entire regiments and bound the number of commands.
const MIN_WAVE: usize = 5;
const WAVE_SIZE: usize = 20;
const MAX_GROUPS: usize = 6;

fn march_gap(order: &Issued, at: &Vec2i) -> i64 {
    match &order.task {
        Task::Advance(goal) => distance(goal, at),
        _ => i64::MAX,
    }
}

pub(super) fn free_for_battle(view: &PlayerView, result: &Tactical, group: &Group) -> bool {
    !group
        .regiment
        .is_some_and(|r| r.stance == CombatStance::NoAttack)
        && group.members.iter().all(|id| {
            !result.claimed.contains(id)
                && view
                    .own_entities
                    .binary_search_by_key(id, |e| e.id)
                    .is_ok_and(|i| view.own_entities[i].stance != CombatStance::NoAttack)
        })
}

fn nearest(companies: &[&Group], at: &Vec2i) -> i64 {
    companies
        .iter()
        .map(|g| distance(&g.at, at))
        .min()
        .unwrap_or_default()
        .isqrt()
}

fn strongpoint<'a>(
    view: &'a PlayerView,
    rival: i32,
    companies: &[&Group],
) -> Option<&'a VisibleEntityView> {
    view.visible_enemies
        .iter()
        .filter_map(|e| {
            if e.hp <= 0
                || view.diplomacy.get(&e.owner_id) != Some(&DiplomaticStance::Enemy)
                || !opposition(view, e.owner_id, rival)
            {
                return None;
            }
            let def = view.resolved_defs.get(&e.def_id)?;
            if def.kind != EntityKind::Building {
                return None;
            }
            let recruits = def.production.as_ref().is_some_and(|p| {
                p.trainable_ids
                    .iter()
                    .any(|id| tagged(view, id, "military"))
            });
            // Compare objectives in marching distance. A nearby barracks may be
            // a better first breach than a full-health hall across the valley.
            let value = if tagged(view, &e.def_id, "town_center") {
                36_000
            } else if recruits {
                29_000
            } else if tagged(view, &e.def_id, "market") || stronghold(view, e) {
                20_000
            } else {
                return None;
            };
            Some((
                nearest(companies, &point(e)) + i64::from(e.hp) - value,
                e.id,
                e,
            ))
        })
        .min_by_key(|&(cost, id, _)| (cost, id))
        .map(|(_, _, e)| e)
}

impl Orders {
    fn relief_point(
        &self,
        view: &PlayerView,
        rival: i32,
        companies: &[&Group],
        previous: &BTreeMap<u32, Issued>,
    ) -> Option<Vec2i> {
        view.regions
            .iter()
            .flatten()
            .filter_map(|site| {
                let at = capture(site);
                let held = realm_holds(view, site);
                let contested = site.capture.as_ref().is_some_and(|c| {
                    c.contested || c.player_id.is_some_and(|id| id != view.player_id)
                });
                let opposition_here = pressure(view, &at);
                let taking = self.issued.values().any(
                    |order| matches!(&order.task, Task::Take { region, .. } if region == &site.id),
                );
                let hostile = site
                    .controller_player_id
                    .is_some_and(|id| opposition(view, id, rival));
                if held && !contested && opposition_here == 0 || !held && !hostile && !taking {
                    return None;
                }
                // A counterattack on our own district and a flag with a party
                // already en route both beat opening a new, unsupported front.
                let value = if held {
                    22_000
                } else if site.owner_player_id == Some(view.player_id) {
                    28_000
                } else if taking {
                    12_000
                } else {
                    0
                };
                let continuing = previous
                    .values()
                    .any(|order| march_gap(order, &at) < 3_500_i64.pow(2));
                let cost = nearest(companies, &at)
                    - value
                    - i64::from(opposition_here) * 1000
                    - if continuing { 8_000 } else { 0 };
                Some((cost, &site.id, at))
            })
            .min_by_key(|&(cost, id, _)| (cost, id))
            .map(|(_, _, at)| at)
    }

    pub(super) fn reinforce(
        &mut self,
        view: &PlayerView,
        groups: &[Group],
        intent: Intent,
        result: &mut Tactical,
        previous: &mut BTreeMap<u32, Issued>,
    ) -> bool {
        let Some(rival) = intent.rival else {
            return false;
        };
        if view.treaty_remaining_ticks > 0
            || threatened_town(view).is_some()
            || view.diplomacy.get(&rival) != Some(&DiplomaticStance::Enemy)
            || !opposition(view, rival, rival)
        {
            return false;
        }
        let mut spare: Vec<_> = groups
            .iter()
            .filter(|g| free_for_battle(view, result, g))
            .collect();
        if spare.iter().map(|g| g.members.len()).sum::<usize>() < MIN_WAVE {
            return false;
        }
        // Follow the battery rather than opening a second siege. With an
        // opposing flag clock and no battery the reserve joins the flag fight.
        let focus = result
            .coordinated
            .then(|| {
                if let Some(battery) = &result.battery {
                    return view.visible_enemies.iter().find(|e| e.id == battery.target);
                }
                self.issued.values().find_map(|order| {
                    let Task::Raid(id) = order.task else {
                        return None;
                    };
                    view.visible_enemies.iter().find(|e| {
                        e.id == id
                            && stronghold(view, e)
                            && opposition(view, e.owner_id, rival)
                            && view.diplomacy.get(&e.owner_id) == Some(&DiplomaticStance::Enemy)
                    })
                })
            })
            .flatten();
        let breach = if result.coordinated && intent.intercept {
            focus
        } else {
            focus.or_else(|| strongpoint(view, rival, &spare))
        };
        let Some(at) = breach
            .map(point)
            .or_else(|| self.relief_point(view, rival, &spare, previous))
        else {
            return false;
        };
        let approach = land_near(view, &at, false);
        spare.sort_unstable_by_key(|g| {
            let leader = g.members[0];
            let sent = previous
                .get(&leader)
                .is_some_and(|p| march_gap(p, &at) <= 3_000_i64.pow(2));
            (
                distance(&g.at, &at).isqrt() - if sent { 8_000 } else { 0 },
                leader,
            )
        });
        let mut sent = 0;
        spare.truncate(MAX_GROUPS);
        spare.retain(|group| {
            let available = sent < WAVE_SIZE;
            sent += group.members.len();
            available
        });
        if result.coordinated
            && result.battery.is_none()
            && let Some(e) = breach
        {
            let (engines, screen): (Vec<_>, Vec<_>) =
                spare.iter().copied().partition(|g| g.siege(view));
            result.battery = self.battery(view, e, &engines, &screen, intent.intercept);
        }
        for group in spare {
            // Ordinary troops fight through the screen before targeting the
            // walls. An enemy marker in the fog only permits attack-move.
            let task = match breach {
                Some(e) if group.siege(view) => result.battery.as_ref().map_or_else(
                    || Task::Raid(e.id),
                    |b| self.engine_task(view, group, e, &approach, b),
                ),
                Some(e) if at_wall(view, group, e) => Task::Raid(e.id),
                _ => Task::Advance(approach.clone()),
            };
            self.issue(view, group, task, result, previous);
        }
        true
    }
}
