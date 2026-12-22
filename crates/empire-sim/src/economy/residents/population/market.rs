//! Local spending happens on a paid return, never on an order or an assigned
//! route. We advance existing household clocks; the ordinary census still
//! owns tier changes, births, population limits and tax collection.

use std::collections::{BTreeMap, VecDeque, btree_map::Entry};

use super::{House, Residents, alive};
use crate::{
    economy::{
        TileRect,
        gathering::distance_sq,
        residents::{config::ResidentRules, sheltering},
        world_helpers::{building_rect, point},
    },
    engine::{Entity, World},
    math::{MILLI_TILE, milli_to_tile},
    mechanics::{packable, ward},
};
use empire_contracts::generated::{MarketReceipt, MarketReceiptBenefit as Benefit};

const VALUE_PER_SHARE: i32 = 15;
const FRONTAGES: usize = 3;

#[cfg(test)]
mod tests;

type Tile = (i32, i32);

/// Start at the actual position of the arriving cart or the resident. Expanding only through
/// real cardinal edges prevents spillover through a wall or across a river.
pub(super) fn streets(
    w: &World,
    start_actor: &Entity,
    rules: &ResidentRules,
) -> BTreeMap<Tile, i32> {
    let mut steps = BTreeMap::new();
    let Some(person) = w.definition(start_actor.owner_id, &rules.resident_def_id) else {
        return steps;
    };
    let start = (milli_to_tile(start_actor.x), milli_to_tile(start_actor.y));
    let mask = person.footprint.passability_mask;
    let team = Some(w.players[&start_actor.owner_id].team);
    let walkable = |(x, y)| w.nav.is_walkable(x, y, mask, team, None);
    if !walkable(start) {
        return steps;
    }
    let limit = rules.market_radius_milli / MILLI_TILE;
    let mut queue = VecDeque::from([(start, 0)]);
    steps.insert(start, 0);
    while let Some(((x, y), d)) = queue.pop_front() {
        if d >= limit {
            continue;
        }
        for tile in [(x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)] {
            if let Entry::Vacant(entry) = steps.entry(tile)
                && walkable(tile)
                && !w.nav.is_step_blocked_by_railing(x, y, tile.0, tile.1)
            {
                entry.insert(d + 1);
                queue.push_back((tile, d + 1));
            }
        }
    }
    steps
}

pub(super) fn frontage(w: &World, steps: &BTreeMap<Tile, i32>, lot: TileRect) -> Option<i32> {
    let right = lot.x + lot.width;
    let bottom = lot.y + lot.height;
    (lot.x..right)
        .flat_map(|x| [(x, lot.y - 1), (x, bottom)])
        .chain((lot.y..bottom).flat_map(|y| [(lot.x - 1, y), (right, y)]))
        .filter_map(|(x, y)| {
            let d = *steps.get(&(x, y))?;
            let blocked = w.nav.is_step_blocked_by_railing(
                x,
                y,
                x.clamp(lot.x, right - 1),
                y.clamp(lot.y, bottom - 1),
            );
            (!blocked).then_some(d)
        })
        .min()
}

#[derive(Default)]
struct Occupancy {
    residents: i32,
    civilians: i32,
}

fn credit(
    benefit: Benefit,
    house: &mut House,
    rules: &ResidentRules,
    building_id: u32,
    tick: u32,
) -> bool {
    let tier = &rules.tiers[house.tier];
    // One share advances recovery by 10%, promotion by 5%, or at most
    // one gold's worth of the next scheduled local tax. Never bank cycles.
    let (clock, interval, divisor) = match benefit {
        Benefit::Recovery => (&mut house.birth_ticks, tier.birth_interval_ticks, 10),
        Benefit::Upgrade => (&mut house.upgrade_ticks, tier.upgrade_ticks, 20),
        Benefit::Tax => (
            &mut house.tax_ticks,
            rules.tax_interval_ticks,
            tier.tax_gold.max(4) as u32,
        ),
    };
    let advance = (interval / divisor).min(interval.saturating_sub(*clock));
    if advance == 0 {
        return false;
    }
    *clock += advance;
    // Two workers may use two shares, but a single return produces a single
    // receipt. Record the actual ticks credited after clipping at the cycle.
    let prior = house
        .receipt
        .as_ref()
        .filter(|r| r.building_id == building_id && r.tick == tick && r.benefit == benefit)
        .map_or(0, |r| r.advanced_ticks);
    house.receipt = Some(MarketReceipt {
        building_id,
        tick,
        benefit,
        advanced_ticks: prior + advance as i32,
    });
    true
}

struct Frontage {
    id: u32,
    distance: i32,
    benefit: Benefit,
    civilians: i32,
}

impl Residents {
    pub(in crate::economy) fn settle_market(w: &mut World, cart_id: u32, value: i32) {
        if value < VALUE_PER_SHARE {
            return;
        }
        let Some(city) = &w.residents else { return };
        let cart = w.entities.get(cart_id).expect("returning trade cart");
        let Some(market) = cart.trade_home_market_id.and_then(|id| w.entities.get(id)) else {
            return;
        };
        let mut nearby = city.frontages(w, cart, market);
        if nearby.is_empty() {
            return;
        }
        nearby.sort_unstable_by_key(|f| (f.benefit != Benefit::Recovery, f.distance, f.id));
        nearby.truncate(FRONTAGES);
        let mut remaining = value / VALUE_PER_SHARE;
        let city = w.residents.as_mut().expect("desktop settlement");
        // A first pass for everyone. A second share needs a second civilian.
        for pass in 1..=2 {
            for f in &nearby {
                if remaining == 0 {
                    return;
                }
                if f.civilians >= pass {
                    let home = city.homes.get_mut(&f.id).expect("served household");
                    if credit(f.benefit, home, &city.rules, market.id, w.tick) {
                        home.receipt_steps = Some(f.distance);
                        remaining -= 1;
                    }
                }
            }
        }
    }

    fn frontages(&self, w: &World, cart: &Entity, market: &Entity) -> Vec<Frontage> {
        let owner = cart.owner_id;
        let seat = &w.players[&owner];
        let peaceful = |entity: &Entity| {
            entity
                .last_combat_tick
                .is_none_or(|at| w.tick.saturating_sub(at as u32) >= self.rules.shelter_calm_ticks)
        };
        if seat.defeated
            || seat.resources.food < self.rules.food_threshold
            || !peaceful(market)
            || packable::packing(w, market.id)
        {
            return Vec::new();
        }
        let mut occupied = BTreeMap::<u32, Occupancy>::new();
        let mut population = 0;
        for (&id, resident) in self.people.iter().filter(|(_, p)| p.owner == owner) {
            let Some(person) = w
                .entities
                .get(id)
                .filter(|e| e.owner_id == owner && alive(e))
            else {
                continue;
            };
            population += 1;
            if let Some(home) = resident.home {
                let household = occupied.entry(home).or_default();
                household.residents += 1;
                if resident.draft.is_none() && !sheltering(person) && peaceful(person) {
                    household.civilians += 1;
                }
            }
        }
        let recovering = self
            .birth_pacing
            .get(&owner)
            .is_some_and(|p| p.recovering(w.tick, population));
        let ordinary_tax = ward::rule(w, owner).is_none();
        let radius_sq = u128::from(self.rules.market_radius_milli.unsigned_abs()).pow(2);
        let mut lanes = None;
        let mut homes = Vec::new();
        for (id, household) in occupied {
            let Some((home, site)) = self.homes.get(&id).zip(w.entities.get(id)) else {
                continue;
            };
            if household.civilians == 0
                || home.owner != owner
                || site.owner_id != owner
                || !home.needs.is_empty()
                || !site.is_complete
                || !alive(site)
                || !peaceful(site)
                || distance_sq(&point(market), &point(site)) > radius_sq
                || packable::packing(w, id)
            {
                continue;
            }
            let tier = &self.rules.tiers[home.tier];
            let benefit = if recovering
                && household.residents < tier.capacity
                && home.birth_ticks < tier.birth_interval_ticks
            {
                Benefit::Recovery
            } else if home.tier + 1 < self.rules.tiers.len()
                && home.upgrade_ticks < tier.upgrade_ticks
            {
                Benefit::Upgrade
            } else if ordinary_tax
                && home.tier + 1 == self.rules.tiers.len()
                && tier.tax_gold > 0
                && home.tax_ticks < self.rules.tax_interval_ticks
            {
                Benefit::Tax
            } else {
                continue;
            };
            if let Some(lot) = building_rect(site, w.get_def_for_entity(site))
                && let Some(distance) = frontage(
                    w,
                    lanes.get_or_insert_with(|| streets(w, cart, &self.rules)),
                    lot,
                )
            {
                homes.push(Frontage {
                    id,
                    distance,
                    benefit,
                    civilians: household.civilians,
                });
            }
        }
        homes
    }
}
