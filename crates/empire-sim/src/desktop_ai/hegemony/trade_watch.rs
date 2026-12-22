use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{SIM_TPS, SimCommand, Vec2i};
use serde::{Deserialize, Serialize};

use crate::engine::PlayerView;

use super::{
    objectives::{distance, point},
    road::Lane,
};

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Watch {
    progress: BTreeMap<u32, Progress>,
    rejected: BTreeMap<u64, u32>,
    #[serde(default)]
    visited: BTreeMap<u32, BTreeSet<String>>,
    failures: BTreeMap<u64, u8>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Progress {
    route: (u32, u32),
    at: Vec2i,
    last_move: u32,
    #[serde(default)]
    last_in_lane: Option<Vec2i>,
    #[serde(default)]
    approach: Option<Vec2i>,
}

impl Watch {
    // Changing depots must forget old cart positions, not the roads that just
    // failed. A ban must also expire while no other lane is available to review.
    pub(super) fn clear_assignments(&mut self) {
        self.progress.clear();
        self.visited.clear();
    }

    pub(super) fn expire(&mut self, tick: u32) {
        self.rejected.retain(|_, retry_at| tick < *retry_at);
    }

    pub(super) fn visited_regions(&self) -> impl Iterator<Item = &str> {
        self.visited.values().flatten().map(String::as_str)
    }

    pub(super) fn tracks_failed_route(&self, a: u32, b: u32) -> bool {
        self.rejected.contains_key(&key(a, b))
    }

    pub(super) fn needs_alternative_market(&self) -> bool {
        !self.rejected.is_empty()
    }

    /// A cart disappearing from our roster is observable; its killer or
    /// present location may not be. Rest the pair before planning another
    /// trip, not all caravans or every route serving either endpoint.
    pub(super) fn missing_carts(
        &mut self,
        view: &PlayerView,
        assignments: &mut BTreeMap<u32, (u32, u32)>,
    ) -> bool {
        let before = assignments.len();
        assignments.retain(|&id, route| {
            if view
                .own_entities
                .binary_search_by_key(&id, |e| e.id)
                .is_ok_and(|i| view.own_entities[i].hp > 0)
            {
                return true;
            }
            self.progress.remove(&id);
            self.visited.remove(&id);
            self.suspend(view.tick, *route);
            false
        });
        before != assignments.len()
    }

    fn suspend(&mut self, tick: u32, route: (u32, u32)) {
        let pair = key(route.0, route.1);
        let failures = self.failures.entry(pair).or_default();
        let attempts = (*failures).min(2);
        let retry = (90 * SIM_TPS) << attempts;
        *failures = (attempts + 1).min(2);
        self.rejected.insert(pair, tick.saturating_add(retry));
    }

    pub(super) fn note_crossings<'a>(
        &mut self,
        lane: &Lane,
        assignments: &BTreeMap<u32, (u32, u32)>,
        cart_region: impl Fn(u32) -> Option<&'a str>,
    ) {
        for &id in assignments.keys() {
            if let Some(region) = cart_region(id)
                && !lane.regions.iter().any(|end| end == region)
            {
                self.visited
                    .entry(id)
                    .or_default()
                    .insert(region.to_owned());
            }
        }
    }

    pub(super) fn review(
        &mut self,
        view: &PlayerView,
        lane: &Lane,
        assignments: &mut BTreeMap<u32, (u32, u32)>,
        commands: &mut Vec<SimCommand>,
    ) -> BTreeSet<u32> {
        let tick = view.tick;
        self.progress.retain(|id, _| assignments.contains_key(id));
        self.visited.retain(|id, _| assignments.contains_key(id));
        self.expire(tick);
        let safe = |id: &str| {
            lane.regions.iter().any(|end| end == id)
                || view
                    .regions
                    .iter()
                    .flatten()
                    .any(|region| region.id == id && super::road::guardable(view, region))
        };
        let mut stopped = BTreeSet::new();
        let mut halt = Vec::new();
        assignments.retain(|&id, route| {
            let Ok(index) = view
                .own_entities
                .binary_search_by_key(&id, |actor| actor.id)
            else {
                return false;
            };
            let at = point(&view.own_entities[index]);
            let region = view.known_region_id_at(at.x.div_euclid(1000), at.y.div_euclid(1000));
            let outside = region.is_some_and(|id| !safe(id));
            let entry = self.progress.entry(id).or_insert_with(|| Progress {
                route: *route,
                at: at.clone(),
                last_move: tick,
                last_in_lane: None,
                approach: None,
            });
            if entry.route != *route || distance(&entry.at, &at) > 800_i64.pow(2) {
                entry.approach = entry.last_in_lane.clone();
                entry.route = *route;
                entry.at = at.clone();
                entry.last_move = tick;
            }
            if region.is_some() && !outside {
                entry.last_in_lane = Some(at.clone());
            }
            let unsafe_detour = self
                .visited
                .get(&id)
                .is_some_and(|visited| visited.iter().any(|region| !safe(region)));
            // Move, Stop and a fresh Trade each discard a returning
            // shipment. Do not throw one away in the market queue merely
            // because the cart was delayed or previously took a detour.
            // Visible danger or an actual incursion still calls it back.
            let returning = view.own_entities[index].loaded_cart
                && !view.visible_enemies.iter().any(|foe| {
                    distance(&at, &point(foe)) <= 8000_i64.pow(2) && super::soldier(view, foe)
                });
            let grace = if returning { 60 } else { 24 };
            if !outside
                && (returning || !unsafe_detour)
                && tick.saturating_sub(entry.last_move) < grace * SIM_TPS
            {
                return true;
            }
            stopped.insert(id);
            let backtrack = if outside {
                entry.last_in_lane.as_ref()
            } else {
                entry.approach.as_ref()
            };
            if let Some(target) =
                backtrack.filter(|target| outside || distance(&at, target) > 1500_i64.pow(2))
            {
                commands.push(SimCommand::Move {
                    player_id: view.player_id,
                    queued: None,
                    entity_ids: vec![id],
                    target: target.clone(),
                    formation: None,
                    line_end: None,
                    facing_milli_deg: None,
                });
            } else {
                halt.push(id);
            }
            self.suspend(tick, *route);
            false
        });
        self.visited.retain(|id, _| assignments.contains_key(id));
        if !halt.is_empty() {
            commands.push(SimCommand::Stop {
                player_id: view.player_id,
                queued: None,
                entity_ids: halt,
            });
        }
        stopped
    }
}

fn key(a: u32, b: u32) -> u64 {
    (u64::from(a.min(b)) << 32) | u64::from(a.max(b))
}
