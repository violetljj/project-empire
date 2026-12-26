//! Decision evidence for --endgame. The arena runs with history disabled;
//! sample the public clocks after Terms, never from a stale HUD countdown.
mod phases;
mod travel;
use super::{Ledger, World};
use empire_contracts::generated::{
    EntityActionState, EntityKind, HegemonyProgressEconomy, SIM_TPS, SimCommand, SimEvent,
};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Evidence {
    // In AgeId order. Orders show decisions, not completion or player agency.
    #[serde(default)]
    phases: [phases::Choices; 4],
    #[serde(default)]
    travel: travel::Travel,
    weariness: Span,
    wealth: Span,
    guarded: Span,
    // Closest known pair of ticks satisfying each gate, [wealth, guard].
    // Equal ticks are simultaneous. This remains exact under high churn.
    closest_pair: Option<[u32; 2]>,
    held: Span,
    queue_ticks: u32,
    first_reset: Option<u32>,
    stock_resets: u32,
    route_resets: u32,
    simultaneous_resets: u32,
    first_cart_tick: Option<u32>,
    first_dispatch_tick: Option<u32>,
    first_cross_tick: Option<u32>,
    dispatches: u32,
    cart_orders: u32,
    trading_ticks: u32,
    crossing_ticks: u32,
    deliveries: u32,
    // Nominal cargo before any edict, in-kind conversion or bonus food.
    cargo_unloaded: i64,
    // Actual wallet deltas, including yield policy and bonus food.
    paid_gold: i64,
    paid_food: i64,
    paid_wood: i64,
    paid_stone: i64,
    paid_crossings: u32,
    cart_distance_milli: i64,
    rejected: BTreeMap<String, u32>,
    march_orders: u32,
    quick_reversals: u32,
    stalled_repeats: u32,
    first_hunter_order: Option<u32>,
    #[serde(default)]
    first_hunter_away_sample: Option<u32>,
    #[serde(default)]
    first_tribute_order: Option<u32>,
    #[serde(default)]
    first_tribute_paid: Option<u32>,
    #[serde(default)]
    first_redemption_sample: Option<u32>,
    first_eligible_target_order: Option<u32>,
    first_escort_guard_order: Option<u32>,
    first_capture_sample: Option<u32>,
    first_delivery_sample: Option<u32>,
    first_rescue_sample: Option<u32>,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Span {
    first_tick: Option<u32>,
    last_tick: Option<u32>,
    ticks: u32,
    periods: u32,
    longest_ticks: u32,
    current_ticks: u32,
}

impl Span {
    fn note(&mut self, tick: u32, active: bool) {
        if active {
            self.first_tick.get_or_insert(tick);
            self.last_tick = Some(tick);
            self.periods += u32::from(self.current_ticks == 0);
            self.current_ticks += 1;
            self.longest_ticks = self.longest_ticks.max(self.current_ticks);
            self.ticks += 1;
        } else {
            self.current_ticks = 0;
        }
    }
}

impl Evidence {
    pub(super) fn receipts(&mut self, scores: &super::MatchTracker, owner: i32) {
        if let Some(t) = scores.treasury(owner) {
            self.paid_gold = t.caravans.gold;
            self.paid_food = t.caravans.food;
            self.paid_wood = t.caravans.wood;
            self.paid_stone = t.caravans.stone;
            self.paid_crossings = t.crossings;
        }
    }
    pub(super) fn gates(
        &mut self,
        tick: u32,
        weariness: i32,
        controlled: i32,
        economy: &HegemonyProgressEconomy,
        thresholds: &super::Thresholds,
    ) {
        self.weariness.note(tick, weariness >= 100);
        let wealth = thresholds.wealth.is_some_and(|min| economy.wealth >= min);
        let guard = thresholds
            .guarded_routes
            .is_some_and(|min| economy.guarded_trade_routes >= min);
        self.wealth.note(tick, wealth);
        self.guarded.note(tick, guard);
        if (wealth || guard)
            && let (Some(w), Some(g)) = (self.wealth.last_tick, self.guarded.last_tick)
            && self
                .closest_pair
                .is_none_or(|[a, b]| w.abs_diff(g) < a.abs_diff(b))
        {
            self.closest_pair = Some([w, g]);
        }
        self.travel.gates(
            tick,
            controlled,
            economy,
            [self.wealth.last_tick, self.guarded.last_tick],
            self.closest_pair,
            self.deliveries,
        );
        let active = economy.held_ticks > 0;
        if !active && self.held.current_ticks > 0 {
            self.first_reset.get_or_insert(tick);
            match (wealth, guard) {
                (true, false) => self.route_resets += 1,
                (false, true) => self.stock_resets += 1,
                (false, false) => self.simultaneous_resets += 1,
                _ => {}
            }
        }
        self.held.note(tick, active);
        self.queue_ticks += u32::from(active && wealth && !guard);
    }
}

#[derive(Default)]
pub(super) struct Trace {
    carts: BTreeMap<u32, Option<travel::Leg>>,
    latest: BTreeMap<u32, March>,
    hunts: [Option<empire_contracts::generated::CaptureMechanic>; 2],
    origins: [Option<(i32, i32)>; 2],
}

impl Trace {
    pub(super) fn has_active_trip(&self) -> bool {
        self.carts.values().any(Option::is_some)
    }
}

#[derive(Clone, Copy)]
struct March {
    tick: u32,
    at: (i32, i32),
    goal: (i32, i32),
}

fn gap(a: (i32, i32), b: (i32, i32)) -> i64 {
    (i64::from(a.0) - i64::from(b.0)).pow(2) + (i64::from(a.1) - i64::from(b.1)).pow(2)
}

impl Ledger {
    pub(super) fn prepare(&mut self, world: &World) {
        self.trace.hunts = [0, 1].map(|owner| {
            empire_sim::mechanics::civilization_mechanics(world, owner).and_then(|m| m.capture)
        });
        for e in world
            .entities
            .owned()
            .filter(|e| e.hp > 0 && e.owner_id >= 0)
        {
            self.producers.observe(world, e.owner_id, e.id, &e.def_id);
            let def = world.get_def_for_entity(e);
            if def.tags.iter().any(|t| t == "town_center")
                && let Some(origin) = self.trace.origins.get_mut(e.owner_id as usize)
            {
                origin.get_or_insert((e.x, e.y));
            }
            if def.kind == EntityKind::Unit && def.tags.iter().any(|t| t == "siege") {
                self.siege.engines.insert(e.id);
            }
            if def.kind == EntityKind::Unit
                && def.tags.iter().any(|t| t == "trade")
                && let Some(seat) = self.report.seats.get_mut(e.owner_id as usize)
            {
                seat.evidence.first_cart_tick.get_or_insert(world.tick);
                self.trace.carts.insert(e.id, None);
            }
        }
    }

    pub(super) fn track(&mut self, world: &World, event: &SimEvent) {
        match event {
            SimEvent::EntitySpawned {
                tick,
                entity_id,
                owner_id,
                def_id,
                ..
            } if *owner_id >= 0 => {
                if world.definition(*owner_id, def_id).is_some_and(|def| {
                    def.kind == EntityKind::Unit && def.tags.iter().any(|t| t == "siege")
                }) {
                    self.siege.engines.insert(*entity_id);
                }
                if let Some(seat) = self.report.seats.get_mut(*owner_id as usize)
                    && world.definition(*owner_id, def_id).is_some_and(|def| {
                        def.kind == EntityKind::Unit && def.tags.iter().any(|tag| tag == "trade")
                    })
                {
                    seat.evidence.first_cart_tick.get_or_insert(*tick);
                    self.trace.carts.insert(*entity_id, None);
                }
            }
            SimEvent::EntityDied { entity_id, .. } => {
                self.siege.engines.remove(entity_id);
                self.trace.carts.remove(entity_id);
                self.trace.latest.remove(entity_id);
            }
            SimEvent::CommandRejected {
                player_id, reason, ..
            } => {
                if let Some(seat) = self.report.seats.get_mut(*player_id as usize) {
                    *seat.evidence.rejected.entry(reason.clone()).or_default() += 1;
                }
            }
            _ => {}
        }
    }

    pub(super) fn orders(&mut self, world: &World, commands: &[SimCommand]) {
        let tick = world.tick.saturating_sub(1);
        for cmd in commands {
            self.assault_order(tick, cmd);
            self.purchases(world, cmd);
            let Some(seat) = self.report.seats.get_mut(cmd.player_id() as usize) else {
                continue;
            };
            let evidence = &mut seat.evidence;
            if let Some(player) = world.players.get(&cmd.player_id()) {
                evidence.phases[player.age as usize].record(cmd, tick);
            }
            if let Some(hunt) = &self.trace.hunts[cmd.player_id() as usize] {
                evidence.tribute(world, cmd, tick);
                let sent = |ids: &[u32]| {
                    ids.iter().any(|&id| {
                        world.entities.get(id).is_some_and(|e| {
                            e.owner_id == cmd.player_id() && hunt.captor_def_ids.contains(&e.def_id)
                        })
                    })
                };
                match cmd {
                    SimCommand::AttackTarget {
                        entity_ids,
                        target_entity_id,
                        ..
                    } if sent(entity_ids) => {
                        evidence.first_hunter_order.get_or_insert(tick);
                        if let Some(e) = world.entities.get(*target_entity_id)
                            && e.owner_id >= 0
                            && e.owner_id != cmd.player_id()
                        {
                            let def = world.get_def_for_entity(e);
                            if def.kind == EntityKind::Unit
                                && !def.tags.iter().any(|t| hunt.immune_tags.contains(t))
                            {
                                evidence.first_eligible_target_order.get_or_insert(tick);
                            }
                        }
                    }
                    SimCommand::Move { entity_ids, .. }
                    | SimCommand::AttackMove { entity_ids, .. }
                        if sent(entity_ids) =>
                    {
                        evidence.first_hunter_order.get_or_insert(tick);
                    }
                    SimCommand::Guard {
                        target_entity_id, ..
                    } if evidence.first_escort_guard_order.is_none()
                        && empire_sim::mechanics::hud(world, cmd.player_id())
                            .and_then(|h| h.captives)
                            .is_some_and(|captives| {
                                captives
                                    .iter()
                                    .any(|c| c.target_entity_id == Some(*target_entity_id))
                            }) =>
                    {
                        evidence.first_escort_guard_order = Some(tick);
                    }
                    _ => {}
                }
            }
            let (ids, to) = match cmd {
                SimCommand::Move {
                    entity_ids, target, ..
                }
                | SimCommand::AttackMove {
                    entity_ids, target, ..
                } => (entity_ids, target),
                SimCommand::Trade { entity_ids, .. } => {
                    evidence.cart_orders += entity_ids.len() as u32;
                    for &id in entity_ids {
                        self.trace.carts.entry(id).or_default();
                    }
                    continue;
                }
                _ => continue,
            };
            // One sample per recipient. A late casualty does not change
            // identifiers for the whole group, nor count as a reversal.
            for &id in ids {
                let Some(e) = world
                    .entities
                    .get(id)
                    .filter(|e| e.hp > 0 && super::military(world.get_def_for_entity(e)))
                else {
                    continue;
                };
                let current = March {
                    tick,
                    at: (e.x, e.y),
                    goal: (to.x, to.y),
                };
                evidence.march_orders += 1;
                if let Some(old) = self.trace.latest.insert(id, current)
                    && tick.saturating_sub(old.tick) <= 10 * SIM_TPS
                {
                    if old.goal == current.goal && gap(old.at, current.at) < 1000_i64.pow(2) {
                        evidence.stalled_repeats += 1;
                    }
                    let dx = |p: (i32, i32)| i64::from(p.0) - i64::from(e.x);
                    let dy = |p: (i32, i32)| i64::from(p.1) - i64::from(e.y);
                    if gap(current.at, old.goal) > 4000_i64.pow(2)
                        && gap(current.at, current.goal) > 4000_i64.pow(2)
                        && dx(old.goal) * dx(current.goal) + dy(old.goal) * dy(current.goal) < 0
                    {
                        evidence.quick_reversals += 1;
                    }
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn not_simultaneous_then_queue_then_lost_stock() {
        let mut e = Evidence::default();
        let targets = super::super::Thresholds {
            wealth: Some(100),
            guarded_routes: Some(1),
            ..Default::default()
        };
        for (i, (w, g, h)) in [
            (50, 1, 0),
            (50, 0, 0),
            (100, 0, 0),
            (100, 1, 1),
            (100, 0, 1),
            (99, 1, 0),
        ]
        .into_iter()
        .enumerate()
        {
            let p = HegemonyProgressEconomy {
                wealth: w,
                guarded_trade_routes: g,
                held_ticks: h,
                threshold_met: false,
                countdown_ticks: None,
            };
            e.gates(i as u32, if i == 3 { 0 } else { 100 }, 2, &p, &targets);
            if i == 2 {
                assert_eq!(e.closest_pair, Some([2, 0]));
            }
        }
        assert_eq!(e.closest_pair, Some([3, 3]));
        assert_eq!(
            (e.queue_ticks, e.first_reset, e.stock_resets),
            (1, Some(5), 1)
        );
        assert_eq!((e.weariness.periods, e.weariness.longest_ticks), (2, 3));
    }
}
