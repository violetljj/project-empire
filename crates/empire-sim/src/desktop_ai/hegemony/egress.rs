//! A stalled AI can reopen a charted road it accidentally sealed with a building.
use std::collections::BTreeSet;

use empire_contracts::generated::{
    EntityActionState, EntityDef, ResourceType, SIM_TPS, SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};

use super::{
    objectives::{distance, point, realm_holds},
    preparation, scout, soldier, survey, tagged,
};
use crate::engine::{PlayerView, VisibleEntityView};

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
struct Footprint {
    x: i32,
    y: i32,
    width: i32,
    height: i32,
}

impl Footprint {
    fn intersects(self, x: i32, y: i32, width: i32, height: i32) -> bool {
        x < self.x + self.width
            && self.x < x + width
            && y < self.y + self.height
            && self.y < y + height
    }

    fn of(actor: &VisibleEntityView, def: &EntityDef) -> Self {
        let width = actor
            .footprint_tiles_x
            .or(def.footprint.tiles_x)
            .unwrap_or(1);
        let height = actor
            .footprint_tiles_y
            .or(def.footprint.tiles_y)
            .unwrap_or(1);
        Self {
            x: (actor.x - 500 * width).div_euclid(1000),
            y: (actor.y - 500 * height).div_euclid(1000),
            width,
            height,
        }
    }
}

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub(super) struct Egress {
    next_check: u32,
    openings: Vec<Footprint>,
}

impl Egress {
    pub(super) fn keep_open(
        &mut self,
        view: &PlayerView,
        orders: &mut Vec<SimCommand>,
        stalled: bool,
    ) {
        if !self.openings.is_empty() {
            orders.retain_mut(|order| self.preserve_openings(view, order));
        }
        if !stalled || view.tick < self.next_check || view.treaty_remaining_ticks > 0 {
            return;
        }
        self.next_check = view.tick + 45 * SIM_TPS;
        let Some(town) = view.own_entities.iter().find(|actor| {
            actor.hp > 0 && actor.is_complete && tagged(view, &actor.def_id, "town_center")
        }) else {
            return;
        };
        let at = point(town);
        let Some(regions) = &view.regions else {
            return;
        };
        let targets: Vec<_> = regions
            .iter()
            .filter(|region| !realm_holds(view, region))
            .collect();
        let charting_exit = targets.is_empty()
            && view
                .hegemony_progress
                .as_ref()
                .is_some_and(|progress| (regions.len() as i32) < progress.diplomacy.total_regions);
        if targets.is_empty() && !charting_exit {
            return;
        }
        let (home_x, home_y) = scout::tile(&at);
        let opens_at = |x: i32, y: i32| {
            if charting_exit {
                return (x - home_x).pow(2) + (y - home_y).pow(2) >= 14_i32.pow(2);
            }
            targets.iter().any(|region| {
                let marker = &region.capture_tile;
                (x - marker.x).pow(2) + (y - marker.y).pow(2) <= 25
                    && view.known_region_id_at(x, y) == Some(region.id.as_str())
            })
        };
        let Some(blocked) = view.own_entities.iter().find(|actor| {
            soldier(view, actor)
                && actor.action == EntityActionState::Moving
                && !actor.queued_waypoints
                && distance(&point(actor), &at) <= 12_000_i64.pow(2)
        }) else {
            return;
        };
        let start = scout::tile(&point(blocked));
        let mut walked = BTreeSet::new();
        survey::reachable(view, start, |x, y, _, _| {
            walked.insert((x, y));
        });
        if walked.iter().any(|&(x, y)| opens_at(x, y)) {
            return;
        }
        let mut candidates = view
            .own_entities
            .iter()
            .filter_map(|actor| {
                let def = view.resolved_defs.get(&actor.def_id)?;
                (actor.hp > 0
                    && actor.is_complete
                    && actor.garrison_count == 0
                    && def.footprint.blocks_movement
                    && def.production.is_none()
                    && !tagged(view, &actor.def_id, "town_center")
                    && (def.population_provided > 0
                        || def
                            .drop_off_resources
                            .iter()
                            .flatten()
                            .any(|resource| *resource == ResourceType::Wood)))
                .then(|| {
                    (
                        def.population_provided > 0,
                        actor.id,
                        Footprint::of(actor, def),
                    )
                })
            })
            .collect::<Vec<_>>();
        candidates.sort_unstable_by_key(|&(housing, id, _)| (housing, id));
        for (_, id, plot) in candidates {
            let touches = walked
                .iter()
                .any(|&(x, y)| plot.intersects(x - 1, y - 1, 3, 3));
            if !touches {
                continue;
            }
            let mut opens = false;
            survey::reachable_without(view, start, Some(id), |x, y, _, _| {
                opens |= opens_at(x, y);
            });
            if opens {
                self.openings.push(plot);
                orders.push(SimCommand::DeleteEntity {
                    player_id: view.player_id,
                    queued: None,
                    entity_ids: vec![id],
                });
                return;
            }
        }
    }

    fn preserve_openings(&self, view: &PlayerView, order: &mut SimCommand) -> bool {
        let SimCommand::Build {
            building_def_id,
            tile_x,
            tile_y,
            ..
        } = order
        else {
            return true;
        };
        let Some(def) = view.resolved_defs.get(building_def_id) else {
            return true;
        };
        let width = def.footprint.tiles_x.unwrap_or(1);
        let height = def.footprint.tiles_y.unwrap_or(1);
        let keeps_open = |x, y| {
            !def.footprint.blocks_movement
                || !self
                    .openings
                    .iter()
                    .any(|plot| plot.intersects(x, y, width, height))
        };
        if keeps_open(*tile_x, *tile_y) {
            return true;
        }
        let origin = Vec2i {
            x: *tile_x,
            y: *tile_y,
        };
        let Some(SimCommand::Build {
            tile_x: x,
            tile_y: y,
            ..
        }) = preparation::build_matching(view, def, &origin, 1..=6, |x, y| {
            keeps_open(x, y).then_some(0)
        })
        else {
            return false;
        };
        *tile_x = x;
        *tile_y = y;
        true
    }
}
