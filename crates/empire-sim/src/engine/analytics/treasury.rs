//! Settlement information for a player-facing, rolling statement. Unknown
//! wallet changes are left unclassified instead of being called production.
use super::MatchTracker;
use crate::economy::{MarketFill, PaidTrip};
use empire_contracts::generated::{ResourceBundle, ResourceType, SIM_TPS};
use std::collections::VecDeque;

#[derive(Clone, Default)]
pub struct Treasury {
    pub housing_tax: i64,
    pub construction: Totals,
    pub caravans: Totals,
    /// Actual unloads by endpoint district, not the guarded route (which
    /// also depends on the districts visited). Counts are per resource:
    /// a cargo of food with a food bonus is still one food receipt.
    pub cross_revenue: Totals,
    pub cross_receipts: Totals,
    pub local_receipts: Totals,
    pub spot: Totals,
    pub spot_in: Totals,
    pub sales: VecDeque<(u32, u32, MarketFill)>,
    pub last_trip: Option<PaidTrip>,
    /// A short presentation window, outside authoritative state. Several
    /// wagons can be paid in one tick; the statement alone keeps only one.
    deliveries: VecDeque<PaidTrip>,
    pub last_crossing: Option<PaidTrip>,
    pub crossings: u32,
}

#[derive(Clone, Default)]
pub struct Totals {
    pub food: i64,
    pub wood: i64,
    pub gold: i64,
    pub stone: i64,
}

impl Totals {
    fn credit(&mut self, kind: ResourceType, amount: i32) {
        let slot = match kind {
            ResourceType::Food => &mut self.food,
            ResourceType::Wood => &mut self.wood,
            ResourceType::Gold => &mut self.gold,
            ResourceType::Stone => &mut self.stone,
        };
        *slot += i64::from(amount);
    }
}

impl MatchTracker {
    pub fn treasury(&self, owner: i32) -> Option<&Treasury> {
        self.treasuries.get(&owner)
    }

    pub(crate) fn treasury_mut(&mut self, owner: i32) -> &mut Treasury {
        self.treasuries.entry(owner).or_default()
    }
}

impl Treasury {
    /// The credit is booked *during* tick N, visible in snapshot N+1.
    pub fn delivered(&self, tick: u32) -> impl Iterator<Item = PaidTrip> + '_ {
        self.deliveries.iter().copied().filter(move |trip| {
            tick.checked_sub(trip.tick)
                .is_some_and(|age| (1..=2 * SIM_TPS).contains(&age))
        })
    }

    pub(crate) fn unload(&mut self, trip: PaidTrip) {
        self.caravans.credit(trip.resource, trip.amount);
        self.caravans.credit(ResourceType::Food, trip.bonus_food);
        if trip.amount > 0 || trip.bonus_food > 0 {
            while self
                .deliveries
                .front()
                .is_some_and(|t| trip.tick.saturating_sub(t.tick) >= 2 * SIM_TPS)
            {
                self.deliveries.pop_front();
            }
            self.deliveries.push_back(trip);
            self.last_trip = Some(trip);
            let receipts = if trip.crossed {
                self.last_crossing = Some(trip);
                self.crossings = self.crossings.saturating_add(1);
                self.cross_revenue.credit(trip.resource, trip.amount);
                self.cross_revenue
                    .credit(ResourceType::Food, trip.bonus_food);
                &mut self.cross_receipts
            } else {
                &mut self.local_receipts
            };
            if trip.amount > 0 {
                receipts.credit(trip.resource, 1);
            }
            if trip.bonus_food > 0 && (trip.resource != ResourceType::Food || trip.amount <= 0) {
                receipts.credit(ResourceType::Food, 1);
            }
        }
    }

    pub(crate) fn build(&mut self, cost: &ResourceBundle) {
        self.construction.food -= i64::from(cost.food);
        self.construction.wood -= i64::from(cost.wood);
        self.construction.gold -= i64::from(cost.gold);
        self.construction.stone -= i64::from(cost.stone);
    }

    pub(crate) fn exchange(&mut self, tick: u32, fill: MarketFill) {
        self.spot.credit(fill.resource, fill.units);
        self.spot.credit(ResourceType::Gold, fill.gold);
        // Keep the two directions recoverable even when buying and selling
        // the same resource in a single tick cancels the net goods movement.
        self.spot_in.credit(fill.resource, fill.units.max(0));
        self.spot_in.credit(ResourceType::Gold, fill.gold.max(0));
        let next = self.sales.back().map_or(1, |(id, _, _)| id.wrapping_add(1));
        if self.sales.len() == 8 {
            self.sales.pop_front();
        }
        self.sales.push_back((next, tick, fill));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn same_tick_returns_reconcile_bonus_food_and_keep_endpoint_districts_apart() {
        let trip = PaidTrip {
            tick: 9,
            cart: 1,
            home: 4,
            crossed: false,
            resource: ResourceType::Gold,
            amount: 32,
            bonus_food: 28,
        };
        let mut t = Treasury::default();
        t.unload(trip);
        t.unload(PaidTrip {
            cart: 2,
            crossed: true,
            amount: 75,
            ..trip
        });
        t.unload(PaidTrip {
            cart: 3,
            crossed: true,
            resource: ResourceType::Food,
            amount: 54,
            ..trip
        });
        assert_eq!((t.caravans.food, t.caravans.gold), (138, 107));
        assert_eq!((t.local_receipts.food, t.local_receipts.gold), (1, 1));
        assert_eq!((t.cross_receipts.food, t.cross_receipts.gold), (2, 1));
        assert_eq!((t.cross_revenue.food, t.cross_revenue.gold), (110, 75));
        assert_eq!(t.crossings, 2);
        assert_eq!(t.delivered(9).count(), 0);
        assert_eq!(
            t.delivered(10).map(|p| p.cart).collect::<Vec<_>>(),
            [1, 2, 3]
        );
        assert_eq!(t.delivered(9 + 2 * SIM_TPS).count(), 3);
        assert_eq!(t.delivered(10 + 2 * SIM_TPS).count(), 0);
        t.unload(PaidTrip {
            tick: 60,
            cart: 4,
            ..trip
        });
        assert_eq!(t.deliveries.len(), 1);
    }
}
