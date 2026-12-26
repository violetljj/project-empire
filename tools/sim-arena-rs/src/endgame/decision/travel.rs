//! Bounded snapshots around disjoint gates and traffic. These are
//! post-match observations, never a path oracle or a signal to the AI.
use super::{EntityActionState, EntityKind, Ledger, SIM_TPS, World, gap};
use empire_sim::engine::Entity;
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Travel {
    first_second_region: Option<u32>,
    peak_controlled: i32,
    current_controlled: Option<i32>,
    control_lost: i32,
    last_active_tick: Option<u32>,
    last_cross_tick: Option<u32>,
    last_return_tick: Option<u32>,
    first_departure: Option<Voyage>,
    first_return: Option<Voyage>,
    first_cross_return: Option<Voyage>,
    first_wealth: Option<Milestone>,
    last_guard: Option<Milestone>,
    last_wealth: Option<Milestone>,
    nearest_gates: Option<[Milestone; 2]>,
    jams: Vec<Queue>,
    jams_clipped: bool,
    // A living cart left its loaded leg. Never count this as a killed
    // cart or subtract it from the authoritative, already-paid income.
    #[serde(default)]
    interrupted_returns: u32,
    #[serde(default)]
    interrupted_cargo: i64,
    #[serde(default)]
    first_interrupted_return: Option<u32>,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Milestone {
    tick: u32,
    wealth: i32,
    controlled: i32,
    stationed: i32,
    active: bool,
    crossing: bool,
    deliveries: u32,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Voyage {
    cart: u32,
    pair: [u32; 2],
    dispatch_tick: u32,
    start: [i32; 2],
    home: [i32; 2],
    remote: [i32; 2],
    crossing: bool,
    reached_remote: Option<u32>,
    returned: Option<u32>,
    distance_milli: i64,
    waits: u32,
    bridge_ticks: u32,
    shallows_ticks: u32,
    parked: u32,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Queue {
    tick: u32,
    lost_ticks: i32,
    cart: u32,
    position: [i32; 2],
    near_end: bool,
    on_bridge: bool,
    parked: u32,
    // Counting neighbours is not proof any one caused the stop.
    residents: u32,
    troops: u32,
    rivals: u32,
    other_carts: u32,
}

impl Travel {
    pub(super) fn at_tick(&mut self, tick: u32, active: bool, across: bool) {
        if active {
            self.last_active_tick = Some(tick);
        }
        if across {
            self.last_cross_tick = Some(tick);
        }
    }

    pub(super) fn gates(
        &mut self,
        tick: u32,
        controlled: i32,
        economy: &super::HegemonyProgressEconomy,
        gates: [Option<u32>; 2],
        closest: Option<[u32; 2]>,
        deliveries: u32,
    ) {
        if controlled >= 2 {
            self.first_second_region.get_or_insert(tick);
        }
        self.peak_controlled = self.peak_controlled.max(controlled);
        if let Some(was) = self.current_controlled.replace(controlled) {
            self.control_lost += (was - controlled).max(0);
        }
        if !gates.contains(&Some(tick)) {
            return;
        }
        let point = Milestone {
            tick,
            wealth: economy.wealth,
            controlled,
            stationed: economy.guarded_trade_routes,
            active: self.last_active_tick == Some(tick),
            crossing: self.last_cross_tick == Some(tick),
            deliveries,
        };
        if gates[0] == Some(tick) {
            self.first_wealth.get_or_insert(point);
            self.last_wealth = Some(point);
        }
        if gates[1] == Some(tick) {
            self.last_guard = Some(point);
        }
        if let (Some(w), Some(g)) = (self.last_wealth, self.last_guard)
            && closest == Some([w.tick, g.tick])
        {
            self.nearest_gates = Some([w, g]);
        }
    }

    pub(super) fn depart(
        &mut self,
        world: &World,
        cart: &Entity,
        pair: (u32, u32),
        crossing: bool,
    ) -> Voyage {
        let center = |id| {
            world
                .entities
                .get(id)
                .map(|e| [e.x, e.y])
                .unwrap_or_default()
        };
        let trip = Voyage {
            cart: cart.id,
            pair: [pair.0, pair.1],
            dispatch_tick: world.tick,
            start: [cart.x, cart.y],
            home: center(pair.0),
            remote: center(pair.1),
            crossing,
            ..Default::default()
        };
        self.first_departure.get_or_insert(trip);
        trip
    }

    pub(super) fn update(
        &mut self,
        world: &World,
        cart: &Entity,
        trip: &mut Voyage,
        distance: i64,
        arriving: bool,
        returning: bool,
    ) {
        trip.distance_milli += distance;
        trip.parked = if distance > 0 { 0 } else { trip.parked + 1 };
        trip.waits += u32::from(distance == 0);
        let tile = world
            .nav
            .index(cart.x.div_euclid(1000), cart.y.div_euclid(1000));
        trip.bridge_ticks += u32::from(world.nav.is_bridge_tile(tile));
        trip.shallows_ticks +=
            u32::from(world.nav.is_unfrozen_shallows(tile) && !world.nav.is_bridge_tile(tile));
        if arriving {
            trip.reached_remote.get_or_insert(world.tick);
        }
        if returning {
            self.last_return_tick = Some(world.tick);
            trip.returned.get_or_insert(world.tick);
            self.first_return.get_or_insert(*trip);
            if trip.crossing {
                self.first_cross_return.get_or_insert(*trip);
            }
        }
        if self.first_departure.is_some_and(|first| {
            first.cart == cart.id
                && first.dispatch_tick == trip.dispatch_tick
                && first.returned.is_none()
        }) {
            self.first_departure = Some(*trip);
        }
    }

    pub(super) fn jam(&mut self, world: &World, cart: &Entity, trip: &Voyage, lost_ticks: i32) {
        if trip.parked < SIM_TPS || cart.waypoints.is_empty() {
            return;
        }
        if self.jams.len() >= 32 {
            self.jams_clipped = true;
            return;
        }
        let at = (cart.x, cart.y);
        let near_end = [trip.home, trip.remote]
            .iter()
            .any(|p| gap(at, (p[0], p[1])) <= 4000_i64.pow(2));
        let mut q = Queue {
            tick: world.tick,
            lost_ticks,
            cart: cart.id,
            position: [at.0, at.1],
            near_end,
            parked: trip.parked,
            on_bridge: world.nav.is_bridge_tile(
                world
                    .nav
                    .index(at.0.div_euclid(1000), at.1.div_euclid(1000)),
            ),
            ..Default::default()
        };
        for e in world.entities.owned().filter(|e| {
            e.id != cart.id
                && e.hp > 0
                && e.garrisoned_in_id.is_none()
                && e.owner_id >= 0
                && gap(at, (e.x, e.y)) <= 2000_i64.pow(2)
        }) {
            let d = world.get_def_for_entity(e);
            if d.kind != EntityKind::Unit {
                continue;
            }
            if e.owner_id != cart.owner_id {
                q.rivals += 1;
            } else if e.action == EntityActionState::Trading || d.tags.iter().any(|t| t == "trade")
            {
                q.other_carts += 1;
            } else if super::super::military(d) {
                q.troops += 1;
            } else if d.tags.iter().any(|t| t == "villager") {
                q.residents += 1;
            }
        }
        self.jams.push(q);
    }
}

pub(super) struct Leg {
    trip: Voyage,
    pair: (u32, u32),
    returning: bool,
    at: (i32, i32),
    cargo: i32,
}

fn district(world: &World, id: u32) -> Option<i32> {
    let market = world
        .entities
        .get(id)
        .filter(|e| e.hp > 0 && e.is_complete)?;
    let i = (market.y.div_euclid(1000) * world.map.width + market.x.div_euclid(1000)) as usize;
    world
        .map
        .territory
        .as_ref()?
        .tile_region_indices
        .get(i)
        .copied()
}

impl Ledger {
    pub(in super::super) fn crossings(&mut self, world: &World) {
        let mut active = [false; 2];
        let mut across = [false; 2];
        for (&id, last) in &mut self.trace.carts {
            if let Some(old) = last.as_ref().filter(|l| l.returning && l.cargo > 0)
                && let Some(cart) = world.entities.get(id).filter(|c| c.hp > 0)
                && (cart.action != EntityActionState::Trading
                    || cart.trade_leg.is_none()
                    || cart.trade_home_market_id.zip(cart.trade_remote_market_id) != Some(old.pair))
                && let Some(seat) = self.report.seats.get_mut(cart.owner_id as usize)
            {
                let stops = &mut seat.evidence.travel;
                stops.interrupted_returns += 1;
                stops.interrupted_cargo += i64::from(old.cargo);
                stops.first_interrupted_return.get_or_insert(world.tick);
            }
            let Some(cart) = world.entities.get(id).filter(|c| {
                c.hp > 0 && c.action == EntityActionState::Trading && c.trade_leg.is_some()
            }) else {
                *last = None;
                continue;
            };
            let owner = cart.owner_id as usize;
            let Some(seat) = self.report.seats.get_mut(owner) else {
                continue;
            };
            let (Some(home), Some(remote)) =
                (cart.trade_home_market_id, cart.trade_remote_market_id)
            else {
                *last = None;
                continue;
            };
            let here = (cart.x, cart.y);
            let pair = (home, remote);
            let returning = cart.trade_leg.as_deref() == Some("to_home");
            let summary = &mut seat.evidence;
            active[owner] = true;
            let crossing = matches!(
                (district(world, home), district(world, remote)),
                (Some(a), Some(b)) if a >= 0 && b >= 0 && a != b
            );
            if crossing {
                summary.first_cross_tick.get_or_insert(world.tick);
                across[owner] = true;
            }
            let trip = if let Some(old) = last.as_ref().filter(|old| old.pair == pair) {
                let distance = gap(here, old.at).isqrt();
                summary.cart_distance_milli += distance;
                let mut trip = old.trip;
                summary.travel.update(
                    world,
                    cart,
                    &mut trip,
                    distance,
                    !old.returning && returning,
                    old.returning && !returning,
                );
                if old.returning && !returning {
                    summary.deliveries += 1;
                    summary.cargo_unloaded += i64::from(old.cargo);
                }
                trip
            } else {
                summary.dispatches += 1;
                summary.first_dispatch_tick.get_or_insert(world.tick);
                summary.travel.depart(world, cart, pair, crossing)
            };
            if let Some(reset) = world.trade_interruption(owner as i32)
                && reset.tick == world.tick
                && reset.route == Some("queue")
            {
                summary.travel.jam(world, cart, &trip, reset.lost_ticks);
            }
            *last = Some(Leg {
                trip,
                pair,
                returning,
                at: here,
                cargo: cart.trade_gold_carried,
            });
        }
        for (id, seat) in self.report.seats.iter_mut().enumerate() {
            if let Some(hunt) = &self.trace.hunts[id]
                && (world.tick.is_multiple_of(SIM_TPS) || world.game_over.is_some())
            {
                seat.evidence
                    .observe_hunt(world, id as i32, hunt, self.trace.origins[id]);
            }
            seat.evidence.trading_ticks += u32::from(active[id]);
            seat.evidence
                .travel
                .at_tick(world.tick, active[id], across[id]);
            seat.evidence.crossing_ticks += u32::from(across[id]);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn nearest_milestones_are_not_the_last_episode() {
        let mut t = Travel::default();
        let e = super::super::HegemonyProgressEconomy {
            wealth: 100,
            guarded_trade_routes: 0,
            held_ticks: 0,
            threshold_met: false,
            countdown_ticks: None,
        };
        t.at_tick(7, true, true);
        t.gates(7, 2, &e, [None, Some(7)], None, 1);
        t.at_tick(11, false, false);
        t.gates(11, 1, &e, [Some(11), Some(7)], Some([11, 7]), 1);
        t.gates(12, 1, &e, [Some(12), Some(7)], Some([11, 7]), 1);
        let [w, g] = t.nearest_gates.unwrap();
        assert_eq!((w.tick, g.tick), (11, 7));
        assert!(g.active && g.crossing && !w.active);
        assert_eq!(t.last_wealth.unwrap().tick, 12);
    }
}
