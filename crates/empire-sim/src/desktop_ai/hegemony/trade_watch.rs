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
    detours: BTreeSet<u32>,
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
    pub(super) fn tracks_failed_route(&self, a: u32, b: u32) -> bool {
        self.rejected.contains_key(&key(a, b))
    }

    pub(super) fn needs_alternative_market(&self) -> bool {
        !self.rejected.is_empty()
    }

    pub(super) fn note_crossings(
        &mut self,
        view: &PlayerView,
        lane: &Lane,
        assignments: &BTreeMap<u32, (u32, u32)>,
    ) {
        for &id in assignments.keys() {
            if let Ok(index) = view
                .own_entities
                .binary_search_by_key(&id, |actor| actor.id)
            {
                let cart = &view.own_entities[index];
                if view
                    .known_region_id_at(cart.x.div_euclid(1000), cart.y.div_euclid(1000))
                    .is_some_and(|id| !lane.regions.iter().any(|region| region.as_str() == id))
                {
                    self.detours.insert(id);
                }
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
        self.detours.retain(|id| assignments.contains_key(id));
        self.rejected.retain(|_, retry_at| tick < *retry_at);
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
            let outside =
                region.is_some_and(|id| !lane.regions.iter().any(|region| region.as_str() == id));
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
            let detoured = self.detours.remove(&id);
            if !outside && !detoured && tick.saturating_sub(entry.last_move) < 24 * SIM_TPS {
                return true;
            }
            let pair = key(route.0, route.1);
            let failures = self.failures.entry(pair).or_default();
            let attempts = (*failures).min(2);
            let retry = (3 * 60 * SIM_TPS) << attempts;
            *failures = (attempts + 1).min(2);
            self.rejected.insert(pair, tick.saturating_add(retry));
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
            false
        });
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
