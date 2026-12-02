use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    EntityActionState, HegemonyProgress, HegemonyProgressDiplomacy, HegemonyProgressEconomy,
};

use crate::{engine::World, math::StateHasher};

use super::{Region, config::HegemonyThresholds, living, region_at};
use crate::rules::diplomacy::sovereign;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HegemonyStatus {
    pub economic: bool,
    pub diplomatic: bool,
}

#[derive(Default)]
pub(super) struct Hegemony {
    routes: BTreeMap<u32, Route>,
    economy: BTreeMap<i32, Economy>,
}

struct Route {
    markets: (u32, u32),
    outbound: bool,
    visited: BTreeSet<usize>,
    last_leg: BTreeSet<usize>,
}

impl Route {
    fn new(markets: (u32, u32), outbound: bool) -> Self {
        Self {
            markets,
            outbound,
            visited: BTreeSet::new(),
            last_leg: BTreeSet::new(),
        }
    }

    fn sample(&mut self, outbound: bool, at: usize, ends: [usize; 2]) {
        if self.outbound != outbound {
            self.last_leg = std::mem::take(&mut self.visited);
            self.last_leg.extend(ends);
            self.outbound = outbound;
        }
        self.visited.insert(at);
    }
}

#[derive(Default)]
struct Economy {
    guarded_routes: i32,
    held_ticks: i32,
}

fn wealth(world: &World, viewer: i32) -> i32 {
    let stock = &world.players[&viewer].resources;
    [stock.food, stock.wood, stock.gold, stock.stone]
        .into_iter()
        .map(|amount| amount.max(0))
        .fold(0_i32, i32::saturating_add)
}

impl Hegemony {
    pub fn step(
        &mut self,
        world: &World,
        regions: &[Region],
        thresholds: Option<&HegemonyThresholds>,
    ) {
        let guarded_regions: BTreeSet<_> = regions
            .iter()
            .enumerate()
            .filter_map(|(index, region)| {
                let controller = sovereign(world, region.controller?);
                let guarded = region.participants.iter().any(|&id| {
                    world.entities.get(id).is_some_and(|e| {
                        sovereign(world, e.owner_id) == controller
                            && e.action != EntityActionState::Moving
                    })
                });
                guarded.then_some((controller, index))
            })
            .collect();
        let mut old_routes = std::mem::take(&mut self.routes);
        let mut guarded_routes = BTreeSet::new();
        for cart in world
            .entities
            .iter()
            .filter(|e| living(e) && e.garrisoned_in_id.is_none())
        {
            let (Some(home_id), Some(remote_id), Some(leg)) = (
                cart.trade_home_market_id,
                cart.trade_remote_market_id,
                cart.trade_leg.as_deref(),
            ) else {
                continue;
            };
            if world.players.get(&cart.owner_id).is_none_or(|p| p.defeated) {
                continue;
            }
            let locate = |id| {
                world
                    .entities
                    .get(id)
                    .filter(|e| living(e) && e.is_complete)
                    .and_then(|e| region_at(&world.map, e.x.div_euclid(1000), e.y.div_euclid(1000)))
            };
            let (Some(home), Some(remote), Some(at)) = (
                locate(home_id),
                locate(remote_id),
                region_at(&world.map, cart.x.div_euclid(1000), cart.y.div_euclid(1000)),
            ) else {
                continue;
            };
            let markets = (home_id, remote_id);
            let outbound = leg == "to_remote";
            let mut route = old_routes
                .remove(&cart.id)
                .filter(|route| route.markets == markets)
                .unwrap_or_else(|| Route::new(markets, outbound));
            route.sample(outbound, at, [home, remote]);
            let realm = sovereign(world, cart.owner_id);
            if route.last_leg.len() >= 2
                && route
                    .last_leg
                    .iter()
                    .all(|&region| guarded_regions.contains(&(realm, region)))
            {
                guarded_routes.insert((
                    cart.owner_id,
                    home_id.min(remote_id),
                    home_id.max(remote_id),
                ));
            }
            self.routes.insert(cart.id, route);
        }
        let economic = thresholds.and_then(|t| t.economy.as_ref());
        for (&seat, player) in &world.players {
            if player.defeated {
                self.economy.remove(&seat);
                continue;
            }
            let progress = self.economy.entry(seat).or_default();
            progress.guarded_routes = guarded_routes
                .range((seat, 0, 0)..=(seat, u32::MAX, u32::MAX))
                .count() as i32;
            progress.held_ticks = economic
                .filter(|target| {
                    progress.guarded_routes >= target.min_guarded_trade_routes
                        && wealth(world, seat) >= target.min_wealth
                })
                .map_or(0, |target| {
                    progress.held_ticks.saturating_add(1).min(target.hold_ticks)
                });
        }
    }

    pub fn progress(
        &self,
        world: &World,
        regions: &[Region],
        viewer: i32,
    ) -> Option<HegemonyProgress> {
        world.players.get(&viewer)?;
        let economy = self.economy.get(&viewer);
        let control = regions.iter().filter(|r| {
            r.controller
                .is_some_and(|seat| sovereign(world, seat) == viewer)
        });
        Some(HegemonyProgress {
            economy: HegemonyProgressEconomy {
                guarded_trade_routes: economy.map_or(0, |e| e.guarded_routes),
                held_ticks: economy.map_or(0, |e| e.held_ticks),
                wealth: wealth(world, viewer),
            },
            diplomacy: HegemonyProgressDiplomacy {
                controlled_regions: control.count() as i32,
                total_regions: regions.len() as i32,
            },
        })
    }

    pub fn status(
        progress: &HegemonyProgress,
        thresholds: Option<&HegemonyThresholds>,
    ) -> HegemonyStatus {
        HegemonyStatus {
            economic: thresholds
                .and_then(|t| t.economy.as_ref())
                .is_some_and(|target| progress.economy.held_ticks >= target.hold_ticks),
            diplomatic: thresholds
                .and_then(|t| t.min_region_permille)
                .is_some_and(|target| {
                    i64::from(progress.diplomacy.controlled_regions) * 1000
                        >= i64::from(progress.diplomacy.total_regions) * i64::from(target)
                }),
        }
    }

    pub fn write_hash(&self, hash: &mut StateHasher) {
        hash.write_int(self.routes.len() as i32);
        for (&id, route) in &self.routes {
            hash.write_int(id as i32);
            hash.write_int(route.markets.0 as i32);
            hash.write_int(route.markets.1 as i32);
            hash.write_byte(u8::from(route.outbound));
            for visited in [&route.visited, &route.last_leg] {
                hash.write_int(visited.len() as i32);
                for &region in visited {
                    hash.write_int(region as i32);
                }
            }
        }
        hash.write_int(self.economy.len() as i32);
        for (&seat, economy) in &self.economy {
            hash.write_int(seat);
            hash.write_int(economy.guarded_routes);
            hash.write_int(economy.held_ticks);
        }
    }
}
