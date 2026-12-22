//! Disrupt a visible caravan or the fixed end of its road. Never infer the
//! other endpoint from the cart's work order or chase its id into fog.
use empire_contracts::generated::DiplomaticStance;

use super::super::objectives::{opposition, pressure};
use super::{
    BTreeMap, EntityActionState, Group, Intent, Issued, Orders, PlayerView, SIM_TPS, Tactical,
    Task, Vec2i, distance, point, tagged, threatened_town,
};

struct Column<'a> {
    group: &'a Group<'a>,
    speed: i64,
    reach: i64,
}

impl<'a> Column<'a> {
    fn mobile(view: &PlayerView, group: &'a Group<'a>) -> Option<Self> {
        if group.members.iter().any(|id| {
            view.own_entities
                .binary_search_by_key(id, |e| e.id)
                .is_ok_and(|i| tagged(view, &view.own_entities[i].def_id, "siege"))
        }) {
            return None;
        }
        let (speed, reach) = group.mobility(view)?;
        Some(Self {
            group,
            speed,
            reach,
        })
    }

    fn contact(&self, at: &Vec2i, pace: i64) -> Option<i64> {
        let gap = (distance(&self.group.at, at).isqrt() - self.reach).max(0);
        // Allow a short crossing shot, but don't tail a faster cart all the
        // way across the map. A market has pace zero.
        if gap <= self.speed * i64::from(SIM_TPS) {
            return Some(gap / self.speed);
        }
        (self.speed > pace).then(|| gap / (self.speed - pace))
    }

    // The nominal stern chase misses a faster but *approaching* cart.
    // Estimate only a short meeting window from two observations of the
    // same visible cart. Order the visible target, never an inferred depot.
    fn crossing(&self, now: &Vec2i, pace: i64, previous: &Vec2i, elapsed: u32) -> Option<i64> {
        if !(SIM_TPS / 2..=4 * SIM_TPS).contains(&elapsed)
            || distance(&self.group.at, previous) <= distance(&self.group.at, now)
        {
            return None;
        }
        let dt = i64::from(elapsed);
        let travelled = distance(previous, now).isqrt();
        if travelled < 500 || travelled > 2 * dt * pace {
            return None;
        }
        // Round up to a full second. Once the projected gap opens again,
        // a slower column must not count an outbound turn as a catch.
        let dx = i64::from(now.x - previous.x);
        let dy = i64::from(now.y - previous.y);
        let gap = |t: i64| {
            let x = i64::from(now.x - self.group.at.x) + dx * t / dt;
            let y = i64::from(now.y - self.group.at.y) + dy * t / dt;
            x * x + y * y
        };
        let mut before = gap(0);
        for seconds in 1..=6 {
            let t = seconds * i64::from(SIM_TPS);
            let at = gap(t);
            if at > before {
                break;
            }
            if at <= (self.speed * t + self.reach).pow(2) {
                return Some(t);
            }
            before = at;
        }
        None
    }
}

// When home and field both need help, reserve the company that can
// actually engage a cart, not merely the closest foot regiment.
pub(super) fn pursuit_time(
    view: &PlayerView,
    group: &Group,
    cart: &crate::engine::VisibleEntityView,
) -> Option<i64> {
    let speed = view
        .resolved_defs
        .get(&cart.def_id)?
        .locomotion
        .as_ref()?
        .speed_milli_per_tick;
    Column::mobile(view, group)?.contact(&point(cart), i64::from(speed))
}

impl Orders {
    pub(super) fn interdict(
        &mut self,
        view: &PlayerView,
        groups: &mut Vec<Group>,
        intent: Intent,
        result: &mut Tactical,
        issued: &mut BTreeMap<u32, Issued>,
    ) -> bool {
        let Some(rival) = intent.rival else {
            return false;
        };
        let hostile = |seat| {
            opposition(view, seat, rival)
                && view.diplomacy.get(&seat) == Some(&DiplomaticStance::Enemy)
        };
        if view.treaty_remaining_ticks > 0 || !hostile(rival) {
            self.convoy = None;
            self.cart_sample = None;
            groups.clear();
            return false;
        }
        let alarm = threatened_town(view);
        // The same exclusions must apply if we fall back to probing a
        // district instead. An idle engine is not a caravan hunter.
        groups.retain(|g| {
            !g.siege(view)
                && !g.members.iter().any(|id| {
                    result.claimed.contains(id)
                        || self.relieve_until.get(id).is_some_and(|t| *t > view.tick)
                })
                && alarm
                    .as_ref()
                    .is_none_or(|town| distance(&g.at, town) > 10_000_i64.pow(2))
        });
        let columns: Vec<_> = groups
            .iter()
            .filter_map(|g| Column::mobile(view, g))
            .collect();
        if columns.is_empty() {
            groups.clear();
            return false;
        }
        let observation = self.cart_sample.take();
        let bid = |column: &Column, task: &Task, at: &Vec2i, pace| {
            let crossing = observation.as_ref().and_then(|(id, old, tick)| {
                if pace == 0 || *task != Task::Raid(*id) {
                    return None;
                }
                column.crossing(at, pace, old, view.tick.saturating_sub(*tick))
            });
            let ticks = column.contact(at, pace).into_iter().chain(crossing).min()?;
            let leader = column.group.members[0];
            let committed = issued.get(&leader).is_some_and(|p| p.task == *task);
            Some((
                ticks - if committed { i64::from(4 * SIM_TPS) } else { 0 },
                leader,
            ))
        };
        let mut cart = None;
        let mut market = None;
        for actor in view
            .visible_enemies
            .iter()
            .filter(|e| e.hp > 0 && e.garrisoned_in_id.is_none() && hostile(e.owner_id))
        {
            let (best, pace) = if actor.action == EntityActionState::Trading
                && tagged(view, &actor.def_id, "trade")
                && let Some(movement) = view
                    .resolved_defs
                    .get(&actor.def_id)
                    .and_then(|def| def.locomotion.as_ref())
            {
                (&mut cart, i64::from(movement.speed_milli_per_tick))
            } else if actor.is_complete && tagged(view, &actor.def_id, "market") {
                (&mut market, 0)
            } else {
                continue;
            };
            let at = point(actor);
            let cost = columns
                .iter()
                .filter_map(|c| bid(c, &Task::Raid(actor.id), &at, pace))
                .min()
                .map_or(i64::MAX, |(ticks, _)| ticks);
            let key = (cost, actor.id);
            if best.as_ref().is_none_or(|(old, _, _)| key < *old) {
                *best = Some((key, at, pace));
            }
        }
        self.cart_sample = cart
            .as_ref()
            .map(|((_, id), at, _)| (*id, at.clone(), view.tick));
        let observation = cart
            .as_ref()
            .map(|((_, id), at, _)| (Task::Raid(*id), at.clone()));
        let trail = self.pursue_convoy(view, intent, observation);
        let (task, at, pace) = match (cart, market, trail) {
            (Some(((cost, id), at, pace)), _, _) if cost != i64::MAX => (Task::Raid(id), at, pace),
            // A fixed endpoint beats a stern chase. Without a visible market,
            // sweep the observed road instead of ordering an endless chase.
            (_, Some(((_, id), at, _)), _) => (Task::Raid(id), at, 0),
            (_, _, Some((_, at))) => (Task::Advance(at.clone()), at, 0),
            _ => return false,
        };
        let mut candidates: Vec<_> = columns
            .iter()
            .filter_map(|c| Some((bid(c, &task, &at, pace)?, c.group)))
            .collect();
        candidates.sort_unstable_by_key(|(key, _)| *key);
        // Send a second column only if the first is too small for the escort
        // or the market. A last-known position only merits one patrol.
        let mut needed = if matches!(task, Task::Advance(_)) {
            1
        } else {
            pressure(view, &at) as usize + if pace == 0 { 4 } else { 1 }
        };
        for (_, group) in candidates.into_iter().take(2) {
            self.issue(view, group, task.clone(), result, issued);
            needed = needed.saturating_sub(group.members.len());
            if needed == 0 {
                break;
            }
        }
        true
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::{Route, objective_tests::district_scene};
    use super::super::{CombatStance, SimCommand, groups};
    use super::*;

    fn road() -> PlayerView {
        let mut view = district_scene().world().desktop_player_view(0).unwrap();
        view.regiments.clear();
        view.treaty_remaining_ticks = 0;
        view.diplomacy.insert(1, DiplomaticStance::Enemy);
        let mut foot = view
            .own_entities
            .iter()
            .find(|e| e.def_id == "militia")
            .unwrap()
            .clone();
        foot.regiment_id = None;
        foot.action = EntityActionState::Moving;
        foot.stance = CombatStance::Aggressive;
        foot.id = 101;
        foot.x = 12_500;
        let mut rider = foot.clone();
        rider.id = 102;
        rider.def_id = "scout_cavalry".into();
        rider.x = 3500;
        let mut cart = foot.clone();
        cart.owner_id = 1;
        cart.id = 901;
        cart.x = 16_500;
        cart.action = EntityActionState::Trading;
        cart.def_id = "trade_cart".into();
        view.own_entities = vec![foot, rider];
        view.visible_enemies = vec![cart];
        view
    }

    fn dispatch(view: &PlayerView, orders: &mut Orders) -> Option<Tactical> {
        let mut groups = groups::collect(view, true, &Default::default());
        let intent = Intent {
            route: Some(Route::Economy),
            rival: Some(1),
            intercept: true,
            ..Intent::default()
        };
        let mut previous = std::mem::take(&mut orders.issued);
        let mut result = Tactical::default();
        orders
            .interdict(view, &mut groups, intent, &mut result, &mut previous)
            .then_some(result)
    }

    #[test]
    fn a_rider_beats_nearer_foot_but_a_bow_already_in_range_wins() {
        let mut view = road();
        let mut orders = Orders::default();
        let sortie = dispatch(&view, &mut orders).unwrap();
        assert_eq!(sortie.claimed, [102].into());
        assert_eq!(orders.issued[&102].task, Task::Raid(901));
        view.tick += 32;
        assert!(dispatch(&view, &mut orders).unwrap().commands.is_empty());
        view.own_entities[0].def_id = "archer".into();
        assert_eq!(dispatch(&view, &mut orders).unwrap().claimed, [101].into());
        assert_eq!(orders.issued[&101].task, Task::Raid(901));
    }

    #[test]
    fn infantry_can_meet_an_approaching_cart_but_not_follow_it_into_fog() {
        let mut view = road();
        view.own_entities[1].stance = CombatStance::NoAttack;
        let mut orders = Orders::default();
        view.visible_enemies[0].x = 18500;
        dispatch(&view, &mut orders);
        view.tick += 32;
        view.visible_enemies[0].x = 16500;
        let response = dispatch(&view, &mut orders).unwrap();
        assert!(response.commands.iter().any(|c| matches!(c,
            SimCommand::AttackTarget {entity_ids,target_entity_id:901,..} if entity_ids==&[101])));
        view.tick += 32;
        view.visible_enemies.clear();
        if let Some(order) = dispatch(&view, &mut orders) {
            assert!(
                !order
                    .commands
                    .iter()
                    .any(|c| matches!(c, SimCommand::AttackTarget { .. }))
            );
        }
        assert!(orders.cart_sample.is_none());
    }

    #[test]
    fn a_slow_force_cuts_the_market_even_when_the_cart_leaves_sight() {
        let mut view = road();
        let mut orders = Orders::default();
        view.own_entities[1].stance = CombatStance::NoAttack;
        let mut market = view.visible_enemies[0].clone();
        market.def_id = "market".into();
        market.action = EntityActionState::Idle;
        market.id = 902;
        market.x = 8500;
        view.visible_enemies.push(market);
        assert_eq!(dispatch(&view, &mut orders).unwrap().claimed, [101].into());
        assert_eq!(orders.issued[&101].task, Task::Raid(902));
        view.visible_enemies.remove(0);
        view.tick += 32;
        assert!(dispatch(&view, &mut orders).unwrap().commands.is_empty());
        assert_eq!(orders.issued[&101].task, Task::Raid(902));
        view.allied_player_ids.insert(1);
        assert!(dispatch(&view, &mut orders).is_none());
    }

    #[test]
    fn missing_cart_only_authorizes_a_short_sweep_of_the_last_seen_tile() {
        let mut view = road();
        let mut orders = Orders::default();
        let last = point(&view.visible_enemies[0]);
        dispatch(&view, &mut orders).unwrap();
        view.visible_enemies.clear();
        view.fog = vec![1; view.fog.len()].into();
        view.tick += 32;
        let sweep = dispatch(&view, &mut orders).unwrap();
        assert!(matches!(sweep.commands.as_slice(),
            [SimCommand::AttackMove { target, .. }] if target == &last));
        view.tick += 12 * SIM_TPS;
        assert!(dispatch(&view, &mut orders).is_none());
        assert!(orders.convoy.is_none());
    }

    #[test]
    fn neither_a_treaty_nor_passive_columns_authorize_a_sortie() {
        let mut view = road();
        let mut orders = Orders::default();
        view.treaty_remaining_ticks = 1;
        assert!(dispatch(&view, &mut orders).is_none());
        view.treaty_remaining_ticks = 0;
        view.own_entities[0].stance = CombatStance::NoAttack;
        orders.relieve_until.insert(102, view.tick + SIM_TPS);
        assert!(dispatch(&view, &mut orders).is_none());
    }
}
