//! A rolling treasury alongside the unloading window. Wallet deltas are the
//! net line only: trade, building outlays and tax use their actual event totals.
use std::collections::VecDeque;

use empire_contracts::generated::{ResourceBundle, SIM_TPS};
use empire_sim::{
    economy::{MarketFill, PaidTrip},
    engine::World,
};
use serde::Serialize;

#[derive(Clone, Debug, Serialize)]
pub(super) struct Receipt {
    id: u32,
    tick: u32,
    #[serde(flatten)]
    sale: MarketFill,
}

#[derive(Default, Clone)]
struct Snapshot {
    tick: u32,
    stock: [i64; 4],
    spot: [i64; 4],
    spot_in: [i64; 4],
    build: [i64; 4],
    route: [i64; 4],
    same_count: [i64; 4],
    cross_count: [i64; 4],
    cross_amount: [i64; 4],
    tax: i64,
}

#[derive(Clone, Debug, Serialize)]
pub(super) struct Statement {
    food: Line,
    wood: Line,
    gold: Line,
    stone: Line,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct Line {
    net: i64,
    spot: i64,
    spot_in: i64,
    spot_out: i64,
    build: i64,
    route: i64,
    #[serde(skip_serializing_if = "Option::is_none")]
    endpoints: Option<Endpoints>,
    tax: i64,
    other: i64,
}

/// Receipts for this resource in the same window as `route`. A pair of
/// endpoints in one district can still have a leg routed through another.
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct Endpoints {
    same_count: i64,
    cross_count: i64,
    cross_amount: i64,
}

fn amounts(bundle: &ResourceBundle) -> [i64; 4] {
    [bundle.food, bundle.wood, bundle.gold, bundle.stone].map(i64::from)
}

#[derive(Default)]
pub(super) struct Window {
    history: VecDeque<Snapshot>,
    first: Option<u32>,
    baseline: u32,
    pub(super) crossings: u32,
    pub(super) last_trip: Option<PaidTrip>,
    pub(super) last_crossing: Option<PaidTrip>,
    receipts: Vec<Receipt>,
}

impl Window {
    pub(super) fn observe(&mut self, world: &World, viewer: i32) {
        let Some(player) = world.players.get(&viewer) else {
            return;
        };
        let tick = world.tick;
        if let Some(previous) = self.history.back() {
            if previous.tick == tick {
                self.history.pop_back();
            } else if previous.tick.checked_add(1) != Some(tick) {
                self.history.clear();
                self.first = None;
            }
        }
        if self.history.len() > super::WINDOW_TICKS {
            self.history.pop_front();
        }
        let first = *self.first.get_or_insert(tick);
        let mut s = Snapshot {
            tick,
            stock: amounts(&player.resources),
            ..Default::default()
        };
        self.receipts.clear();
        self.last_trip = None;
        self.last_crossing = None;
        self.crossings = 0;
        if tick == first {
            self.baseline = 0;
        }
        if let Some(account) = world.analytics.as_ref().and_then(|a| a.treasury(viewer)) {
            s.tax = account.housing_tax;
            if tick == first {
                self.baseline = account.crossings;
            }
            self.crossings = account.crossings.saturating_sub(self.baseline);
            self.last_trip = account.last_trip.filter(|trip| trip.tick >= first);
            self.last_crossing = account.last_crossing.filter(|trip| trip.tick >= first);
            for (out, totals) in [
                (&mut s.route, &account.caravans),
                (&mut s.same_count, &account.local_receipts),
                (&mut s.cross_count, &account.cross_receipts),
                (&mut s.cross_amount, &account.cross_revenue),
                (&mut s.spot, &account.spot),
                (&mut s.spot_in, &account.spot_in),
                (&mut s.build, &account.construction),
            ] {
                *out = [totals.food, totals.wood, totals.gold, totals.stone];
            }
            // Without a district map, "same district" would be a false label.
            if world.map.territory.is_none() {
                s.same_count = [0; 4];
            }
            // Commands settle before the tick advances. A checkpoint can carry
            // old receipt objects in memory, but they predate the new baseline.
            for (id, at, sale) in &account.sales {
                if *at >= first && *at < tick && tick - *at <= 20 * SIM_TPS {
                    self.receipts.push(Receipt {
                        id: *id,
                        tick: *at,
                        sale: sale.clone(),
                    });
                }
            }
        }
        self.history.push_back(s);
    }

    pub(super) fn receipts(&self) -> Vec<Receipt> {
        self.receipts.clone()
    }

    pub(super) fn statement(&self, deposited: &ResourceBundle) -> Option<Statement> {
        let old = self.history.front()?;
        let new = self.history.back()?;
        let goods = amounts(deposited);
        let line = |i: usize| {
            let net = new.stock[i] - old.stock[i];
            let tax = if i == 2 { new.tax - old.tax } else { 0 };
            let spot = new.spot[i] - old.spot[i];
            let spot_in = new.spot_in[i] - old.spot_in[i];
            let route = new.route[i] - old.route[i];
            let same_count = new.same_count[i] - old.same_count[i];
            let cross_count = new.cross_count[i] - old.cross_count[i];
            let endpoints = (same_count > 0 || cross_count > 0).then_some(Endpoints {
                same_count,
                cross_count,
                cross_amount: new.cross_amount[i] - old.cross_amount[i],
            });
            let build = new.build[i] - old.build[i];
            let other = net - tax - spot - route - build - goods[i];
            Line {
                net,
                spot,
                spot_in,
                spot_out: spot - spot_in,
                build,
                route,
                endpoints,
                tax,
                other,
            }
        };
        Some(Statement {
            food: line(0),
            wood: line(1),
            gold: line(2),
            stone: line(3),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn receipts_use_the_stock_window_without_replaying_the_baseline() {
        let mut window = Window::default();
        let goods = ResourceBundle {
            food: 0,
            wood: 0,
            gold: 0,
            stone: 0,
        };
        let mut state = Snapshot {
            same_count: [0, 0, 1, 0],
            cross_count: [0, 0, 3, 0],
            route: [0, 0, 201, 0],
            cross_amount: [0, 0, 181, 0],
            ..Default::default()
        };
        window.history.push_back(state.clone());
        assert!(window.statement(&goods).unwrap().gold.endpoints.is_none());
        state.same_count[2] += 2;
        state.cross_count[2] += 1;
        state.cross_amount[2] += 75;
        state.route[2] += 135;
        window.history.push_back(state);
        let flow = window.statement(&goods).unwrap();
        assert!(flow.food.endpoints.is_none());
        let delivery = flow.gold.endpoints.unwrap();
        assert_eq!((delivery.same_count, delivery.cross_count), (2, 1));
        assert_eq!(delivery.cross_amount, 75);
        assert_eq!(flow.gold.route - delivery.cross_amount, 60);
        window.history.pop_front();
        assert!(window.statement(&goods).unwrap().gold.endpoints.is_none());
    }
}
