//! Keep a sentry on the marker. Send a separate fighting column only when
//! a visible hostile force can overwhelm the detachment assigned to it.
use super::super::{
    guard::Station,
    objectives::{capture, opposition},
    soldier,
};
use super::{
    BTreeMap, Group, Issued, Orders, PlayerView, Tactical, Task, Vec2i, distance, land_near, point,
    realm_holds,
};
use empire_contracts::generated::DiplomaticStance;

impl Orders {
    pub(super) fn posted(&self, at: &Vec2i) -> usize {
        self.issued
            .values()
            .filter(|p| {
                matches!(&p.task,
                    Task::Guard(goal) | Task::Advance(goal) if distance(goal, at) <= 3500_i64.pow(2)
                )
            })
            .map(|p| p.members.len())
            .sum()
    }

    pub(super) fn reinforce_posts(
        &mut self,
        view: &PlayerView,
        mobile: &[&Group],
        budget: usize,
        road: &[Station],
        result: &mut Tactical,
        previous: &mut BTreeMap<u32, Issued>,
    ) {
        let mut alarms = Vec::new();
        for site in view
            .regions
            .iter()
            .flatten()
            .filter(|s| realm_holds(view, s))
        {
            let at = capture(site);
            let enemies = view
                .visible_enemies
                .iter()
                .filter(|e| {
                    distance(&point(e), &at) <= 8500_i64.pow(2)
                        && view.diplomacy.get(&e.owner_id) == Some(&DiplomaticStance::Enemy)
                        && opposition(view, e.owner_id, e.owner_id)
                        && soldier(view, e)
                })
                .count();
            let posted = self.posted(&at);
            if enemies == 0 || posted > enemies {
                continue;
            }
            // A stale occupation report in fog cannot reveal an active capture.
            let taking = view.is_visible(site.capture_tile.x, site.capture_tile.y)
                && site.capture.as_ref().is_some_and(|c| {
                    c.contested || c.player_id.is_some_and(|id| id != view.player_id)
                });
            let need = enemies + 1 - posted;
            alarms.push((!taking, std::cmp::Reverse(need), site.id.as_str(), at));
        }
        // A raid between the flags competes for the same two relief slots.
        // Cover the crossing, not the moving raider: don't chase a decoy.
        if !road.is_empty() {
            for cart in view.own_entities.iter().filter(|e| {
                e.hp > 0
                    && e.action == super::EntityActionState::Trading
                    && super::tagged(view, &e.def_id, "trade")
            }) {
                let Some(region) =
                    view.known_region_id_at(cart.x.div_euclid(1000), cart.y.div_euclid(1000))
                else {
                    continue;
                };
                if !road.iter().any(|s| s.region == region) {
                    continue;
                }
                let at = point(cart);
                if let Some(enemy) = view
                    .visible_enemies
                    .iter()
                    .filter(|e| {
                        view.diplomacy.get(&e.owner_id) == Some(&DiplomaticStance::Enemy)
                            && opposition(view, e.owner_id, e.owner_id)
                            && soldier(view, e)
                            && distance(&point(e), &at) <= 5500_i64.pow(2)
                    })
                    .min_by_key(|e| (distance(&point(e), &at), e.id))
                    && !alarms
                        .iter()
                        .any(|(_, _, _, goal)| distance(goal, &point(enemy)) <= 8500_i64.pow(2))
                {
                    alarms.push((true, std::cmp::Reverse(1), region, point(enemy)));
                    break;
                }
            }
        }
        alarms.sort_unstable_by_key(|&(quiet, need, id, _)| (quiet, need, id));
        // post_guards has already excluded the near-cart interceptor and
        // budgeted for home defence, route posts and the last mobile column.
        let mut remaining = budget.min(2);
        for (_, std::cmp::Reverse(mut need), _, at) in alarms {
            let goal = land_near(view, &at, true);
            let mut candidates = mobile
                .iter()
                .copied()
                .filter(|g| {
                    !result.claimed.contains(&g.members[0])
                        && !g
                            .members
                            .iter()
                            .any(|id| self.relieve_until.get(id).is_some_and(|t| *t > view.tick))
                        && !previous
                            .get(&g.members[0])
                            .is_some_and(|p| matches!(p.task, Task::Take { .. }))
                        && distance(&g.at, &at) <= 28_000_i64.pow(2)
                })
                .collect::<Vec<_>>();
            candidates.sort_unstable_by_key(|g| {
                let continuing = previous
                    .get(&g.members[0])
                    .is_some_and(|p| matches!(&p.task,Task::Advance(target) if *target == goal));
                (
                    distance(&g.at, &at).isqrt()
                        + need.saturating_sub(g.members.len()) as i64 * 2500
                        - if continuing { 8000 } else { 0 },
                    g.members[0],
                )
            });
            for group in candidates {
                self.issue(view, group, Task::Advance(goal.clone()), result, previous);
                remaining -= 1;
                if remaining == 0 {
                    return;
                }
                need = need.saturating_sub(group.members.len());
                if need == 0 {
                    break;
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::{Route, objective_tests::district_scene};
    use super::super::{BTreeSet, CombatStance, EntityActionState, Intent, SimCommand, groups};
    use super::*;

    fn frontier() -> PlayerView {
        let mut view = district_scene().world().desktop_player_view(0).unwrap();
        view.diplomacy.insert(1, DiplomaticStance::Enemy);
        view.treaty_remaining_ticks = 0;
        view.regiments.clear();
        let region = &mut view.regions.as_mut().unwrap()[1];
        region.controller_player_id = Some(0);
        region.owner_player_id = Some(0);
        let mut soldier = view
            .own_entities
            .iter()
            .find(|e| e.def_id == "militia")
            .unwrap()
            .clone();
        soldier.regiment_id = None;
        soldier.stance = CombatStance::Aggressive;
        soldier.action = EntityActionState::Idle;
        view.own_entities = (101..=109)
            .map(|id| {
                let mut unit = soldier.clone();
                unit.id = id;
                unit.x = if id == 101 {
                    16_500
                } else if id <= 105 {
                    9500
                } else {
                    1500
                };
                unit
            })
            .collect();
        soldier.owner_id = 1;
        soldier.x = 18_500;
        view.visible_enemies = (201..=203)
            .map(|id| {
                let mut unit = soldier.clone();
                unit.id = id;
                unit
            })
            .collect();
        view
    }

    fn guard(orders: &mut Orders, view: &PlayerView, intercept: bool) -> Tactical {
        let groups = groups::collect(view, true, &BTreeSet::new());
        let mut previous = std::mem::take(&mut orders.issued);
        let mut result = Tactical {
            coordinated: true,
            ..Tactical::default()
        };
        orders.post_guards(
            view,
            &groups,
            vec![],
            Intent {
                intercept,
                rival: Some(1),
                route: Some(Route::Diplomacy),
                ..Intent::default()
            },
            &mut result,
            &mut previous,
        );
        result
    }

    #[test]
    fn the_sentry_stays_and_one_nearby_company_clears_the_flag() {
        let mut view = frontier();
        let mut orders = Orders::default();
        let result = guard(&mut orders, &view, false);
        assert_eq!(result.claimed, (101..=105).collect());
        assert!(matches!(orders.issued[&101].task, Task::Guard(_)));
        let flag = capture(&view.regions.as_ref().unwrap()[1]);
        assert!(result.commands.iter().any(|c| matches!(c,
            SimCommand::AttackMove { entity_ids, target, .. }
            if entity_ids == &[102,103,104,105] && distance(target,&flag) <= 2900_i64.pow(2))));
        view.own_entities[0].stance = CombatStance::StandGround;
        view.tick += 32;
        assert!(guard(&mut orders, &view, false).commands.is_empty());
        view.visible_enemies.clear();
        assert!(guard(&mut orders, &view, false).claimed.is_empty());
    }

    #[test]
    fn a_counterattack_preserves_the_last_interceptor_and_does_not_mobilize_against_allies() {
        let mut view = frontier();
        let mut orders = Orders::default();
        view.own_entities.truncate(5);
        // On the outskirts, the sentry must actually return to the marker.
        view.own_entities[0].x = 21_500;
        let result = guard(&mut orders, &view, true);
        assert_eq!(result.claimed, BTreeSet::from([101]));
        assert!(
            result
                .commands
                .iter()
                .any(|c| matches!(c, SimCommand::Move { target, .. } if target.x < 19_500))
        );
        view.allied_player_ids.insert(1);
        assert!(!guard(&mut orders, &view, false).claimed.contains(&102));
    }
}
