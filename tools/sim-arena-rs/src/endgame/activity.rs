//! Arena-only, omniscient post-match observations. A body near a cart
//! may be passing through. A guard assignment is counted separately.
use super::{Ledger, World, military};
use empire_contracts::generated::{AgeId, EntityActionState, SIM_TPS};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

type Point = (i32, i32);
fn near(a: Point, b: Point) -> bool {
    let gap = |x: i32, y: i32| (i64::from(x) - i64::from(y)).pow(2);
    gap(a.0, b.0) + gap(a.1, b.1) <= 6000_i64.pow(2)
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct RoadCost {
    // Exact interruptions and lost credit as reported by the rules.
    resets: BTreeMap<String, u32>,
    lost_ticks: i64,
    carts_lost: u32,
    screened_losses: u32,
    exposed_losses: u32,
    // One observation per second, not events. Count each soldier once,
    // even when several carts share the same apron.
    cart_seconds: u64,
    screened_cart_seconds: u64,
    threatened_cart_seconds: u64,
    exposed_cart_seconds: u64,
    army_seconds_while_trading: u64,
    near_cart_soldier_seconds: u64,
    assigned_cart_soldier_seconds: u64,
    #[serde(default)]
    bridge_approach_soldier_seconds: u64,
    #[serde(default)]
    bridge_approach_cart_seconds: u64,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Tempo {
    both_imperial_seconds: u32,
    attacking_seconds: u32,
    clock_seconds: u32,
    no_field_action_or_clock_seconds: u32,
    longest_no_action_or_clock_seconds: u32,
    terminal_no_action_or_clock_seconds: u32,
}

impl RoadCost {
    pub(super) fn loss(&mut self, world: &World, owner: i32, at: Point) {
        self.carts_lost += 1;
        let mut screened = false;
        let mut hostile = false;
        for actor in world.entities.owned().filter(|e| {
            e.owner_id >= 0
                && e.hp > 0
                && e.garrisoned_in_id.is_none()
                && near((e.x, e.y), at)
                && military(world.get_def_for_entity(e))
        }) {
            screened |= actor.owner_id == owner;
            hostile |= actor.owner_id != owner;
        }
        self.screened_losses += u32::from(screened);
        self.exposed_losses += u32::from(!screened && hostile);
    }
}

impl Ledger {
    pub(super) fn activity(&mut self, world: &World) {
        for (i, seat) in self.report.seats.iter_mut().enumerate() {
            if let Some(reset) = world.trade_interruption(i as i32)
                && reset.tick == world.tick
            {
                let reason = match (reset.route, reset.stock) {
                    (Some(route), true) => format!("stock+{route}"),
                    (Some(route), false) => route.to_owned(),
                    (None, _) => "stock".to_owned(),
                };
                *seat.road_cost.resets.entry(reason).or_default() += 1;
                seat.road_cost.lost_ticks += i64::from(reset.lost_ticks);
            }
        }
        if world.tick == 0 || !world.tick.is_multiple_of(SIM_TPS) {
            return;
        }
        let imperial = [0, 1]
            .into_iter()
            .all(|s| world.players[&s].age == AgeId::Imperial);
        if !imperial && !self.trace.has_active_trip() {
            return;
        }
        let mut carts = Vec::new();
        let mut army = Vec::new();
        let mut moving = false;
        let mut fighting = false;
        for unit in world
            .entities
            .owned()
            .filter(|e| (0..=1).contains(&e.owner_id) && e.hp > 0 && e.garrisoned_in_id.is_none())
        {
            if unit.action == EntityActionState::Trading && unit.trade_leg.is_some() {
                carts.push(unit);
            } else if military(world.get_def_for_entity(unit)) {
                moving |= unit.action == EntityActionState::Moving;
                fighting |= unit.action == EntityActionState::Attacking;
                army.push(unit);
            }
        }
        if imperial {
            let tempo = &mut self.report.tempo;
            let clock = world
                .hegemony_countdowns()
                .any(|c| c.diplomacy.is_some() || c.economy.is_some());
            tempo.both_imperial_seconds += 1;
            tempo.attacking_seconds += u32::from(fighting);
            tempo.clock_seconds += u32::from(clock);
            if !(fighting || moving || clock) {
                tempo.no_field_action_or_clock_seconds += 1;
                tempo.terminal_no_action_or_clock_seconds += 1;
                tempo.longest_no_action_or_clock_seconds = tempo
                    .longest_no_action_or_clock_seconds
                    .max(tempo.terminal_no_action_or_clock_seconds);
            } else {
                tempo.terminal_no_action_or_clock_seconds = 0;
            }
        }
        // Count bodies near either end of an authored bridge only once,
        // including troops just passing through (not necessarily guards).
        let approach = |p: Point| {
            world.map.bridges.iter().flatten().any(|b| {
                [
                    (b.start_tile_x, b.start_tile_y),
                    (b.end_tile_x, b.end_tile_y),
                ]
                .into_iter()
                .any(|(x, y)| near(p, (x * 1000 + 500, y * 1000 + 500)))
            })
        };
        let mut trading = [false; 2];
        for cart in &carts {
            let id = cart.owner_id as usize;
            trading[id] = true;
            let row = &mut self.report.seats[id].road_cost;
            let mut screened = false;
            let mut threatened = false;
            for unit in army.iter().filter(|e| near((cart.x, cart.y), (e.x, e.y))) {
                screened |= unit.owner_id == cart.owner_id;
                threatened |= unit.owner_id != cart.owner_id;
            }
            row.cart_seconds += 1;
            row.bridge_approach_cart_seconds += u64::from(approach((cart.x, cart.y)));
            row.screened_cart_seconds += u64::from(screened);
            row.threatened_cart_seconds += u64::from(threatened);
            row.exposed_cart_seconds += u64::from(!screened && threatened);
        }
        for unit in army {
            let id = unit.owner_id as usize;
            if !trading[id] {
                continue;
            }
            let row = &mut self.report.seats[id].road_cost;
            let own = carts.iter().filter(|c| c.owner_id == unit.owner_id);
            row.army_seconds_while_trading += 1;
            row.bridge_approach_soldier_seconds += u64::from(approach((unit.x, unit.y)));
            row.near_cart_soldier_seconds +=
                u64::from(own.clone().any(|c| near((c.x, c.y), (unit.x, unit.y))));
            row.assigned_cart_soldier_seconds += u64::from(
                unit.guard_target_id
                    .is_some_and(|id| own.clone().any(|c| c.id == id)),
            );
        }
    }
}
