//! Explanations of the *local* race. Derived at the same boundary as the
//! counters: even at 8x a short interruption cannot disappear between frames.
use std::collections::BTreeMap;

use serde::Serialize;

use super::super::config::EconomicThreshold;
use super::{Route, World, sovereign, wealth};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RaceReading {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub battle: Option<super::BattleReport>,
    /// Public rule, not the exact tick count or garrison of any hidden flag.
    capture_ticks: u32,
    pub(super) lead: &'static str,
    pub(super) queue_ticks: u32,
    /// Current cause, distinct from the last interruption in the log.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(super) route_state: Option<&'static str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub interruption: Option<TradeBreak>,
    /// Only our own contribution from vassals, no evidence about rival locations.
    vassal_milli: i32,
    /// At least one post on a completed leg of our own carts has no live reading.
    unconfirmed_post: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TradeBreak {
    pub tick: u32,
    pub lost_ticks: i32,
    pub stock: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub route: Option<&'static str>,
}

pub(super) fn standing(
    qualified: bool,
    decay: Option<i32>,
    credit: i64,
    rival: i64,
) -> &'static str {
    if !qualified {
        "below"
    } else if decay.is_none() {
        "qualified"
    } else if credit > rival {
        "ahead"
    } else if credit == rival {
        "tied"
    } else {
        "behind"
    }
}

/// Use the engine's already de-duplicated values. Zero earned time does
/// not imply an unassigned cart, even before the first eligible clock.
pub(super) fn route_credit(
    goal: &EconomicThreshold,
    working: i64,
    staffed: i64,
) -> Option<&'static str> {
    let need = i64::from(goal.min_guarded_trade_routes) * 1000;
    if working >= need {
        None
    } else if staffed >= need {
        Some("waiting")
    } else if staffed % 1000 != 0 {
        Some("weighted")
    } else {
        (staffed > 0).then_some("distinct")
    }
}

/// No route credit: distinguish an unfinished outward leg from trade
/// confined to one district. Never inspect another player's itinerary.
pub(super) fn assigned(
    world: &World,
    viewer: i32,
    routes: &BTreeMap<u32, Route>,
) -> Option<&'static str> {
    let mut same = false;
    let mut pending = false;
    let mut stopped = false;
    for (&id, route) in routes {
        if !world.entities.get(id).is_some_and(|e| e.owner_id == viewer) {
            continue;
        }
        match route.last_leg.len() {
            0 if !route.moving_or_queued => stopped = true,
            0 => pending = true,
            1 => same = true,
            _ if !route.moving_or_queued => stopped = true,
            _ => return None, // the post list covers a completed, moving route
        }
    }
    if stopped {
        Some("stopped")
    } else if pending {
        Some("first")
    } else {
        same.then_some("local")
    }
}

pub(super) fn interruption(
    w: &World,
    seat: i32,
    routes: &BTreeMap<u32, Route>,
    goal: &EconomicThreshold,
    staffed: i64,
    lost_ticks: i32,
) -> TradeBreak {
    let stock = wealth(w, seat) < goal.min_wealth;
    let route = if staffed >= i64::from(goal.min_guarded_trade_routes) * 1000 {
        // If the stock fell, the grace period may still have been available.
        (!stock).then_some("queue")
    } else if staffed > 0 {
        Some("weight")
    } else {
        let mut cause = "route";
        for (&id, leg) in routes {
            if !w.entities.get(id).is_some_and(|cart| cart.owner_id == seat) {
                continue;
            }
            if leg.last_leg.len() >= 2 {
                if leg.moving_or_queued {
                    cause = "guard";
                    break;
                }
                cause = "stopped";
            }
        }
        Some(cause)
    };
    TradeBreak {
        tick: w.tick,
        lost_ticks,
        stock,
        route,
    }
}

impl World {
    /// Cheap per-tick read for the local host's history.
    pub fn trade_interruption(&self, viewer: i32) -> Option<TradeBreak> {
        self.territory
            .as_ref()?
            .hegemony
            .seats
            .get(&viewer)?
            .reading
            .interruption
    }

    pub fn race_reading(&self, view: &crate::engine::PlayerView) -> Option<RaceReading> {
        let territory = self.territory.as_ref()?;
        let viewer = view.player_id;
        let progress = territory.hegemony.seats.get(&viewer)?;
        let mut reading = progress.reading;
        reading.battle = self.battle_report(viewer);
        reading.capture_ticks = territory.config.capture_ticks;
        let occupation = territory.config.occupation.occupied_value_permille;
        // Presentation history is deliberately not serialized. On a paused
        // restore, re-read the public comparison and grace counter; do not
        // sample a journey, award time, or invent an earlier interruption.
        let sampled = !reading.lead.is_empty();
        if !sampled {
            let rule = territory
                .config
                .hegemony
                .as_ref()
                .filter(|_| self.allows_hegemony());
            let mut claims = super::Claims::default();
            claims.tally(self, &territory.regions, rule, occupation);
            let (credit, rival, qualified) =
                claims.compare(self, viewer, self.players.get(&viewer)?.team);
            reading.lead = standing(qualified, claims.leadership, credit, rival);
            reading.queue_ticks = progress.queue_ticks;
            if progress.queue_ticks > 0 {
                reading.route_state = Some("waiting");
            }
        }
        reading.vassal_milli = territory
            .regions
            .iter()
            .filter(|r| {
                r.controller
                    .is_some_and(|seat| seat != viewer && sovereign(self, seat) == viewer)
            })
            .map(|r| r.control_value(occupation))
            .sum();
        let known = view
            .regions
            .iter()
            .flatten()
            .filter(|r| {
                r.capture
                    .as_ref()
                    .is_some_and(|c| c.trade_guarded.is_some())
            })
            .count();
        reading.unconfirmed_post = territory.trade_stops(self, viewer).len() > known;
        if reading.unconfirmed_post {
            // Do not explain a hidden flag by elimination.
            reading.route_state = None;
        } else if sampled
            && reading.route_state.is_none()
            && territory
                .config
                .hegemony
                .as_ref()
                .and_then(|t| t.economy.as_ref())
                .is_some_and(|g| progress.guarded_routes < g.min_guarded_trade_routes)
        {
            reading.route_state = assigned(self, viewer, &territory.hegemony.routes);
        }
        Some(reading)
    }
}
