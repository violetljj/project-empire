use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    EntityActionState, HegemonyProgress, HegemonyProgressDiplomacy, HegemonyProgressEconomy,
    SIM_TPS, VictoryMode,
};

use crate::{engine::World, math::StateHasher};

use super::{Region, Territory, config::HegemonyThresholds, living, region_at};
use crate::rules::diplomacy::sovereign;

mod battle;
pub use battle::{BattleReport, BattleRule};
mod reading;
#[cfg(test)]
mod tests;
pub use reading::{RaceReading, TradeBreak};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HegemonyStatus {
    pub economic: bool,
    pub diplomatic: bool,
}

/// The map's hegemony thresholds, for the HUD ledger. Public rules, the same for every seat.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HegemonyTargets {
    pub battle: Option<BattleRule>,
    pub guarded_trade_routes: Option<i32>,
    pub wealth: Option<i32>,
    pub economy_hold_ticks: Option<i32>,
    pub region_permille: Option<i32>,
    pub diplomacy_hold_ticks: Option<i32>,
    pub lead_decay: Option<i32>,
    pub council_tick: Option<u32>,
}

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct Hegemony {
    routes: BTreeMap<u32, Route>,
    seats: BTreeMap<i32, SeatProgress>,
    #[serde(skip)]
    claims: Claims,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Route {
    markets: (u32, u32),
    #[serde(skip)]
    sampled: bool,
    #[serde(skip)]
    moving_or_queued: bool,
    outbound: bool,
    visited: BTreeSet<usize>,
    last_leg: BTreeSet<usize>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    position: Option<(i32, i32)>,
}

impl Route {
    fn new(markets: (u32, u32), outbound: bool) -> Self {
        Self {
            markets,
            sampled: false,
            moving_or_queued: false,
            outbound,
            visited: BTreeSet::new(),
            last_leg: BTreeSet::new(),
            position: None,
        }
    }

    fn sample(
        &mut self,
        outbound: bool,
        at: usize,
        ends: [usize; 2],
        position: (i32, i32),
    ) -> bool {
        let traded = self.outbound != outbound;
        let moved = self
            .position
            .replace(position)
            .is_some_and(|old| old != position);
        if traded {
            self.last_leg = std::mem::take(&mut self.visited);
            self.last_leg.extend(ends);
            self.outbound = outbound;
        }
        self.visited.insert(at);
        traded || moved
    }
}

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
struct SeatProgress {
    #[serde(default, skip_serializing_if = "battle::Campaign::empty")]
    campaign: battle::Campaign,
    guarded_routes: i32,
    economic_ticks: i32,
    diplomatic_ticks: i32,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    receding: bool,
    #[serde(default)]
    queue_ticks: u32,
    /// Presentation history never influences counters, state hashes or saves.
    #[serde(skip)]
    reading: RaceReading,
}

// Two carts sharing a pair of districts cannot double the value of the road.
// Only a moving cart earns time. A cart yielding in traffic may keep time
// already earned, provided its route, guards and next waypoint are intact.
#[derive(Default)]
struct Corridor {
    working: i32,
    staffed: i32,
}

impl SeatProgress {
    fn diplomatic_countdown(&self, target: Option<&HegemonyThresholds>, tick: u32) -> Option<i32> {
        let rule = target.filter(|_| !self.receding)?;
        let left = remaining(self.diplomatic_ticks, rule.diplomatic_hold_ticks)?;
        // Forecast the exact finish *before* the council too. No jump in the
        // public clock at the boundary; losing the lead still stops the clock.
        let Some(at) = rule.diplomatic_council_tick else {
            return Some(left);
        };
        let slow = at.saturating_sub(tick).min(left as u32) as i32;
        let fast = left - slow;
        Some(slow + fast / 2 + fast % 2)
    }

    fn status(&self, thresholds: Option<&HegemonyThresholds>) -> HegemonyStatus {
        let economic_hold = thresholds
            .and_then(|t| t.economy.as_ref())
            .map(|e| e.hold_ticks);
        let diplomatic_hold = thresholds.and_then(|t| t.diplomatic_hold_ticks);
        HegemonyStatus {
            economic: Some(self.economic_ticks) == economic_hold,
            diplomatic: Some(self.diplomatic_ticks) == diplomatic_hold,
        }
    }
}

fn remaining(held: i32, duration: Option<i32>) -> Option<i32> {
    duration.filter(|_| held > 0).map(|ticks| ticks - held)
}

fn advance(held: i32, duration: Option<i32>) -> i32 {
    duration.map_or(0, |ticks| held.saturating_add(1).min(ticks))
}

fn wealth(world: &World, viewer: i32) -> i32 {
    let stock = &world.players[&viewer].resources;
    [stock.food, stock.wood, stock.gold, stock.stone]
        .into_iter()
        .map(|amount| amount.max(0))
        .fold(0_i32, i32::saturating_add)
}

/// Shared flag count for the tick and a save opened while paused. The HUD
/// receives only its own comparison, never an opponent's score or positions.
#[derive(Clone, Default)]
struct Claims {
    controlled: Vec<(i32, i64)>,
    required: Option<i64>,
    leadership: Option<i32>,
}

impl Claims {
    fn tally(
        &mut self,
        world: &World,
        regions: &[Region],
        thresholds: Option<&HegemonyThresholds>,
        occupied_permille: i32,
    ) {
        self.leadership = thresholds.and_then(|t| t.diplomatic_lead_decay);
        self.required = thresholds
            .and_then(|t| t.min_region_permille)
            .map(|target| regions.len() as i64 * i64::from(target));
        self.controlled.clear();
        for region in regions {
            if let Some(seat) = region.controller {
                let realm = sovereign(world, seat);
                let value = i64::from(region.control_value(occupied_permille));
                if let Some((_, sum)) = self.controlled.iter_mut().find(|r| r.0 == realm) {
                    *sum += value;
                } else {
                    self.controlled.push((realm, value));
                }
            }
        }
    }

    fn compare(&self, world: &World, seat: i32, team: i32) -> (i64, i64, bool) {
        let credit = self
            .controlled
            .iter()
            .find(|r| r.0 == seat)
            .map_or(0, |r| r.1);
        let rival = self
            .leadership
            .and_then(|_| {
                self.controlled
                    .iter()
                    .filter(|(id, _)| {
                        world
                            .players
                            .get(id)
                            .is_some_and(|p| !p.defeated && p.team != team)
                    })
                    .map(|&(_, value)| value)
                    .max()
            })
            .unwrap_or_default();
        let qualified = self.required.is_some_and(|min| credit >= min);
        (credit, rival, qualified)
    }
}

impl Hegemony {
    fn guarded_routes(
        &mut self,
        world: &World,
        regions: &[Region],
        occupied_permille: i32,
    ) -> BTreeMap<(i32, usize, usize), Corridor> {
        let mut guarded_routes = BTreeMap::<_, Corridor>::new();
        for cart in world
            .entities
            .roster(crate::engine::Roster::Owned)
            .filter(|e| {
                living(e) && e.action == EntityActionState::Trading && e.garrisoned_in_id.is_none()
            })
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
            let route = self
                .routes
                .entry(cart.id)
                .or_insert_with(|| Route::new(markets, outbound));
            if route.markets != markets {
                *route = Route::new(markets, outbound);
            }
            route.sampled = true;
            let working = route.sample(outbound, at, [home, remote], (cart.x, cart.y));
            route.moving_or_queued = working || !cart.waypoints.is_empty();
            let realm = sovereign(world, cart.owner_id);
            // An assigned trade command alone cannot keep the clock running:
            // pathfinding can leave a Trading cart stationary before its next exchange.
            if (working || !cart.waypoints.is_empty()) && route.last_leg.len() >= 2 {
                // A complete guarded route is worth its weakest stretch. Neither
                // multiple occupied districts nor extra markets on the same
                // pair of districts stack partial routes.
                let weight = route
                    .last_leg
                    .iter()
                    .map(|&index| {
                        regions
                            .get(index)
                            .filter(|r| r.guarding_realm(world) == Some(realm))
                            .map_or(0, |r| r.control_value(occupied_permille))
                    })
                    .min()
                    .unwrap_or(0);
                if weight > 0 {
                    let key = (cart.owner_id, home.min(remote), home.max(remote));
                    let credit = guarded_routes.entry(key).or_default();
                    credit.staffed = credit.staffed.max(weight);
                    if working {
                        credit.working = credit.working.max(weight);
                    }
                }
            }
        }
        // Missing, stale and garrisoned carts lose their whole route on
        // this tick, just as if the map had been rebuilt from scratch.
        self.routes
            .retain(|_, route| std::mem::take(&mut route.sampled));
        guarded_routes
    }

    fn step(
        &mut self,
        world: &World,
        regions: &[Region],
        thresholds: Option<&HegemonyThresholds>,
        occupied_permille: i32,
    ) -> Option<(i32, &'static str)> {
        let guarded_routes = self.guarded_routes(world, regions, occupied_permille);
        let thresholds = thresholds.filter(|_| world.allows_hegemony());
        let economic = thresholds.and_then(|t| t.economy.as_ref());
        let claims = &mut self.claims;
        claims.tally(world, regions, thresholds, occupied_permille);
        let leadership = claims.leadership;
        // Battle takes precedence on a simultaneous finish. Otherwise preserve
        // the original seat order, then economy before diplomacy.
        let mut conquest = None;
        let mut winner = None;
        for (&seat, player) in &world.players {
            if player.defeated {
                self.seats.remove(&seat);
                continue;
            }
            let progress = self.seats.entry(seat).or_default();
            let (mut working, mut staffed) = (0_i64, 0_i64);
            for (_, credit) in guarded_routes.range((seat, 0, 0)..=(seat, usize::MAX, usize::MAX)) {
                working += i64::from(credit.working);
                staffed += i64::from(credit.staffed);
            }
            progress.guarded_routes = (working / 1000) as i32;
            progress.reading.route_state =
                economic.and_then(|goal| reading::route_credit(goal, working, staffed));
            // A one-tick stop at a busy delivery apron must not erase minutes
            // of trade. Freeze (never award) up to one second of traffic.
            // Losing stock, a guard, a cart or the route itself is not traffic.
            let supplied = economic.filter(|e| {
                staffed / 1000 >= i64::from(e.min_guarded_trade_routes)
                    && wealth(world, seat) >= e.min_wealth
            });
            let before = progress.economic_ticks;
            if let Some(goal) = supplied
                && progress.guarded_routes >= goal.min_guarded_trade_routes
            {
                progress.economic_ticks = advance(progress.economic_ticks, Some(goal.hold_ticks));
                progress.queue_ticks = 0;
            } else if supplied.is_some()
                && progress.economic_ticks > 0
                && progress.queue_ticks < SIM_TPS
            {
                progress.queue_ticks += 1;
            } else {
                progress.queue_ticks = 0;
                progress.economic_ticks = 0;
            }
            if before > 0
                && progress.economic_ticks == 0
                && let Some(goal) = economic
            {
                progress.reading.interruption = Some(reading::interruption(
                    world,
                    seat,
                    &self.routes,
                    goal,
                    staffed,
                    before,
                ));
            }
            progress.reading.queue_ticks = progress.queue_ticks;
            let (credit, rival, qualified) = claims.compare(world, seat, player.team);
            progress.reading.lead = reading::standing(qualified, leadership, credit, rival);
            let hold = thresholds.and_then(|t| t.diplomatic_hold_ticks);
            // Points belong to a sovereign, never to a coalition of independent allies.
            // A short recapture buys time without deleting a long campaign. Losing all
            // ground or becoming a vassal cancels the former sovereign's claim outright.
            if let Some(rate) = leadership
                && (!qualified || credit <= rival)
            {
                let decay = if qualified && credit == rival {
                    1
                } else {
                    rate
                };
                progress.diplomatic_ticks = if credit > 0 {
                    progress.diplomatic_ticks.saturating_sub(decay).max(0)
                } else {
                    0
                };
                progress.receding = progress.diplomatic_ticks > 0;
            } else {
                let extra = thresholds
                    .and_then(|t| t.diplomatic_council_tick)
                    .is_some_and(|at| world.tick >= at);
                progress.diplomatic_ticks = advance(
                    progress.diplomatic_ticks.saturating_add(i32::from(extra)),
                    hold.filter(|_| qualified),
                );
                progress.receding = false;
            }
            if progress.campaign.step(
                thresholds.and_then(|r| r.battle),
                credit,
                rival,
                regions.len(),
            ) {
                conquest.get_or_insert((seat, "battlefield_conquest"));
            }
            let status = progress.status(thresholds);
            if status.economic {
                winner.get_or_insert((seat, "economic_hegemony"));
            } else if status.diplomatic {
                winner.get_or_insert((seat, "diplomatic_hegemony"));
            }
        }
        conquest.or(winner)
    }
}

impl Region {
    // A moving unit on the same tile is not a guard. Use precisely the
    // same test for the victory clock and the player's visible pennants.
    pub(super) fn guarding_realm(&self, world: &World) -> Option<i32> {
        let realm = sovereign(world, self.controller?);
        self.participants
            .iter()
            .any(|&id| {
                world.entities.get(id).is_some_and(|e| {
                    sovereign(world, e.owner_id) == realm && e.action != EntityActionState::Moving
                })
            })
            .then_some(realm)
    }
}

impl Hegemony {
    pub(super) fn has_working_route(&self, seat: i32) -> bool {
        self.seats.get(&seat).is_some_and(|p| p.guarded_routes > 0)
    }
}
impl Territory {
    /// Only a cart's completed leg establishes a route. Never derive a
    /// player's supply line from an enemy's or even an ally's carts.
    pub(super) fn trade_stops(&self, world: &World, viewer: i32) -> BTreeSet<usize> {
        if viewer < 0
            || (self.trial.is_none()
                && self
                    .config
                    .hegemony
                    .as_ref()
                    .and_then(|h| h.economy.as_ref())
                    .is_none())
        {
            return BTreeSet::new();
        }
        self.hegemony
            .routes
            .iter()
            .filter(|(id, route)| {
                route.last_leg.len() >= 2
                    && world
                        .entities
                        .get(**id)
                        .is_some_and(|cart| cart.owner_id == viewer)
            })
            .flat_map(|(_, route)| route.last_leg.iter().copied())
            .collect()
    }

    pub(super) fn step_hegemony(&mut self, world: &mut World) {
        if let Some((seat, reason)) = self.hegemony.step(
            world,
            &self.regions,
            self.config.hegemony.as_ref(),
            self.config.occupation.occupied_value_permille,
        ) {
            let team = world.players[&sovereign(world, seat)].team;
            super::super::victory::finish(world, team, reason);
        }
    }

    pub(crate) fn progress(&self, world: &World, viewer: i32) -> Option<HegemonyProgress> {
        world.players.get(&viewer)?;
        let seats = &self.hegemony.seats;
        let own = seats.get(&viewer);
        let thresholds = self.config.hegemony.as_ref();
        let economic_hold = thresholds
            .and_then(|t| t.economy.as_ref())
            .map(|e| e.hold_ticks);
        // Only the earliest deadline on each route is public. Stocks and route counts stay local.
        let economy_clock = seats
            .values()
            .filter_map(|s| remaining(s.economic_ticks, economic_hold))
            .min();
        let diplomacy_clock = seats
            .values()
            .filter_map(|s| s.diplomatic_countdown(thresholds, world.tick))
            .min();
        // Match the victory comparison above. Rounding each occupation (or
        // the total) before projecting it to the HUD can hide a live win.
        let control: i32 = self
            .regions
            .iter()
            .filter(|r| {
                r.controller
                    .is_some_and(|seat| sovereign(world, seat) == viewer)
            })
            .map(|r| r.control_value(self.config.occupation.occupied_value_permille))
            .sum();
        Some(HegemonyProgress {
            economy: HegemonyProgressEconomy {
                guarded_trade_routes: own.map_or(0, |s| s.guarded_routes),
                held_ticks: own.map_or(0, |s| s.economic_ticks),
                wealth: wealth(world, viewer),
                threshold_met: economy_clock.is_some(),
                countdown_ticks: economy_clock,
            },
            diplomacy: HegemonyProgressDiplomacy {
                controlled_region_milli: Some(control),
                held_ticks: thresholds
                    .and_then(|t| t.diplomatic_lead_decay)
                    .map(|_| own.map_or(0, |s| s.diplomatic_ticks)),
                controlled_regions: control / 1000,
                total_regions: self.regions.len() as i32,
                threshold_met: diplomacy_clock.is_some(),
                countdown_ticks: diplomacy_clock,
            },
        })
    }

    pub(crate) fn countdowns(
        &self,
        tick: u32,
    ) -> impl Iterator<Item = crate::engine::HegemonyCountdown> + '_ {
        let thresholds = self.config.hegemony.as_ref();
        let economy = thresholds
            .and_then(|t| t.economy.as_ref())
            .map(|t| t.hold_ticks);
        self.hegemony
            .seats
            .iter()
            .filter_map(move |(&seat, progress)| {
                let economy = remaining(progress.economic_ticks, economy);
                let diplomacy = progress.diplomatic_countdown(thresholds, tick);
                let battle = progress
                    .campaign
                    .countdown(thresholds.and_then(|r| r.battle));
                (economy.is_some() || diplomacy.is_some() || battle.is_some()).then_some(
                    crate::engine::HegemonyCountdown {
                        player_id: seat,
                        economy,
                        diplomacy,
                        battle,
                    },
                )
            })
    }

    pub(crate) fn status(&self, world: &World, viewer: i32) -> Option<HegemonyStatus> {
        world.players.get(&viewer)?;
        let empty = SeatProgress::default();
        Some(
            self.hegemony
                .seats
                .get(&viewer)
                .unwrap_or(&empty)
                .status(self.config.hegemony.as_ref()),
        )
    }
}

impl World {
    fn allows_hegemony(&self) -> bool {
        self.config.victory_mode.unwrap_or(VictoryMode::Standard) == VictoryMode::Standard
    }

    /// Conquest and regicide still count territory, but have no hegemony race to advertise.
    pub fn hegemony_targets(&self) -> Option<HegemonyTargets> {
        if !self.allows_hegemony() {
            return None;
        }
        let t = self.territory.as_ref()?.config.hegemony.as_ref()?;
        Some(HegemonyTargets {
            battle: t.battle,
            guarded_trade_routes: t.economy.as_ref().map(|e| e.min_guarded_trade_routes),
            wealth: t.economy.as_ref().map(|e| e.min_wealth),
            economy_hold_ticks: t.economy.as_ref().map(|e| e.hold_ticks),
            region_permille: t.min_region_permille,
            diplomacy_hold_ticks: t.diplomatic_hold_ticks,
            lead_decay: t.diplomatic_lead_decay,
            council_tick: t.diplomatic_council_tick,
        })
    }
}

impl Hegemony {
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
            if let Some((x, y)) = route.position {
                hash.write_string("trade_position");
                hash.write_int(x);
                hash.write_int(y);
            }
        }
        hash.write_int(self.seats.len() as i32);
        for (&seat, progress) in &self.seats {
            hash.write_int(seat);
            hash.write_int(progress.guarded_routes);
            hash.write_int(progress.economic_ticks);
            hash.write_int(progress.diplomatic_ticks);
            progress.campaign.hash(hash);
            if progress.receding {
                hash.write_string("receding_claim");
            }
            if progress.queue_ticks != 0 {
                hash.write_string("guarded_trade_queue");
                hash.write_int(progress.queue_ticks as i32);
            }
        }
    }
}
