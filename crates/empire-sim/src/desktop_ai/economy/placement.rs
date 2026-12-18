mod coast;
use crate::desktop_ai::site_traffic::Traffic;
use std::{cell::OnceCell, collections::BTreeSet};

use empire_contracts::{
    generated::{
        EntityActionState, EntityDef, EntityDefFootprintPlacementRule, EntityDefFootprintShape,
        EntityKind, SimCommand, Vec2i,
    },
    map::TerrainType,
};

use crate::engine::{PlayerView, VisibleEntityView};

use super::CityView;

#[derive(Clone, Copy)]
pub(super) struct Plot {
    pub x: i32,
    pub y: i32,
    pub(super) width: i32,
    pub(super) height: i32,
}

impl Plot {
    pub(super) fn new(x: i32, y: i32, def: &EntityDef) -> Self {
        Self {
            x,
            y,
            width: def.footprint.tiles_x.unwrap_or(1),
            height: def.footprint.tiles_y.unwrap_or(1),
        }
    }

    fn footprint(self) -> impl Iterator<Item = (i32, i32)> {
        (self.y..self.y + self.height)
            .flat_map(move |y| (self.x..self.x + self.width).map(move |x| (x, y)))
    }

    fn center_milli(self) -> (i64, i64) {
        (
            i64::from(self.x) * 1000 + i64::from(self.width) * 500,
            i64::from(self.y) * 1000 + i64::from(self.height) * 500,
        )
    }

    pub(super) fn within(self, anchor: &VisibleEntityView, radius: i32) -> bool {
        let (x, y) = self.center_milli();
        (x - i64::from(anchor.x)).pow(2) + (y - i64::from(anchor.y)).pow(2)
            <= (i64::from(radius) * 1000).pow(2)
    }

    fn center_is_blocked(self, parked: &[(i64, i64)]) -> bool {
        let (x, y) = self.center_milli();
        parked
            .iter()
            .any(|&(ux, uy)| (x - ux).pow(2) + (y - uy).pow(2) <= 1000_i64.pow(2))
    }

    fn touches(self, other: Self) -> bool {
        self.x <= other.x + other.width
            && other.x <= self.x + self.width
            && self.y <= other.y + other.height
            && other.y <= self.y + self.height
    }
}

pub(super) fn tile(entity: &VisibleEntityView) -> (i32, i32) {
    (entity.x.div_euclid(1000), entity.y.div_euclid(1000))
}

fn board_index(view: &PlayerView, x: i32, y: i32) -> Option<usize> {
    (x >= 0 && x < view.map_width && y >= 0 && y < view.map_height)
        .then_some((y * view.map_width + x) as usize)
}

pub(super) struct Sites<'a> {
    pub view: &'a PlayerView,
    pub city: &'a CityView,
    geometry: OnceCell<Geometry>,
}

struct Geometry {
    occupied: Vec<bool>,
    parked: Vec<(i64, i64)>,
    traffic: Traffic,
    workplace_access: Vec<Plot>,
    influence: Vec<(i64, i64, i64)>,
}

impl<'a> Sites<'a> {
    pub(super) fn observe(view: &'a PlayerView, city: &'a CityView) -> Self {
        Self {
            view,
            city,
            geometry: OnceCell::new(),
        }
    }

    fn geometry(&self) -> &Geometry {
        self.geometry
            .get_or_init(|| Geometry::observe(self.view, self.city))
    }

    pub(super) fn recovery_detour(
        &self,
        worker: &VisibleEntityView,
        waypoint: &Vec2i,
        reserved: &BTreeSet<(i32, i32)>,
    ) -> Option<(i32, i32)> {
        let (x, y) = tile(worker);
        let occupied = &self.geometry().occupied;
        let open = |tx, ty| {
            board_index(self.view, tx, ty).is_some_and(|i| !occupied[i])
                && self.view.is_visible(tx, ty)
                && self.view.tile_terrain(tx, ty).is_some_and(|terrain| {
                    !matches!(
                        terrain,
                        TerrainType::DeepWater | TerrainType::ShallowWater | TerrainType::Rock
                    )
                })
        };
        let towards = (
            i64::from(waypoint.x - worker.x),
            i64::from(waypoint.y - worker.y),
        );
        [(1, 0), (0, 1), (-1, 0), (0, -1)]
            .into_iter()
            .flat_map(|(dx, dy)| {
                (1..=3)
                    .take_while(move |&step| open(x + step * dx, y + step * dy))
                    .map(move |step| (dx, dy, step))
            })
            .filter_map(|(dx, dy, step)| {
                let (tx, ty) = (x + step * dx, y + step * dy);
                if reserved.contains(&(tx, ty))
                    || self.view.own_entities.iter().any(|other| {
                        other.id != worker.id
                            && other.hp > 0
                            && other.garrisoned_in_id.is_none()
                            && i64::from(other.x - 1000 * tx - 500).pow(2)
                                + i64::from(other.y - 1000 * ty - 500).pow(2)
                                < 900_i64.pow(2)
                    })
                {
                    return None;
                }
                let alignment = (towards.0 * i64::from(dx) + towards.1 * i64::from(dy)).abs();
                Some((alignment, -step, ty, tx))
            })
            .min()
            .map(|(_, _, ty, tx)| (tx, ty))
    }
}

impl Geometry {
    fn observe(view: &PlayerView, city: &CityView) -> Self {
        let traffic = Traffic::observe(view, Some(city));
        let mut parked = Vec::new();
        let mut workplace_access = Vec::new();
        let mut occupied = vec![false; (view.map_width * view.map_height) as usize];
        for &(x, y) in &traffic.occupied {
            if let Some(i) = board_index(view, x, y) {
                occupied[i] = true;
            }
        }
        for e in view
            .visible_entities()
            .filter(|e| e.hp > 0 && e.garrisoned_in_id.is_none())
        {
            let Some(def) = view.resolved_defs.get(&e.def_id) else {
                continue;
            };
            if def.kind == EntityKind::Unit {
                if e.action == EntityActionState::Idle
                    && def.gatherer.is_none()
                    && def.locomotion.is_some()
                    && def.combat.is_some()
                {
                    parked.push((i64::from(e.x), i64::from(e.y)));
                }
                continue;
            }
            let width = e.footprint_tiles_x.or(def.footprint.tiles_x).unwrap_or(1);
            let height = e.footprint_tiles_y.or(def.footprint.tiles_y).unwrap_or(1);
            let (x, y) = if def.footprint.shape == EntityDefFootprintShape::Grid {
                (
                    (e.x - 500 * width).div_euclid(1000),
                    (e.y - 500 * height).div_euclid(1000),
                )
            } else {
                tile(e)
            };
            let plot = Plot {
                x,
                y,
                width,
                height,
            };
            if e.owner_id == view.player_id
                && (city.workplaces.contains_key(&def.id)
                    || def.tags.iter().any(|tag| tag == "town_center")
                    || def
                        .production
                        .as_ref()
                        .is_some_and(|p| !p.trainable_ids.is_empty()))
            {
                workplace_access.push(plot);
            }
            for (x, y) in plot.footprint() {
                if let Some(index) = board_index(view, x, y) {
                    occupied[index] = true;
                }
            }
        }
        let influence = city
            .rules
            .as_ref()
            .and_then(|rules| rules.influence.as_ref())
            .map_or_else(Vec::new, |rules| {
                view.own_entities
                    .iter()
                    .filter(|e| e.is_complete && e.hp > 0)
                    .filter_map(|e| {
                        let radius = rules
                            .anchors
                            .iter()
                            .find(|anchor| anchor.building_def_id == e.def_id)?
                            .radius_tiles;
                        Some((
                            i64::from(e.x),
                            i64::from(e.y),
                            (i64::from(radius) * 1000).pow(2),
                        ))
                    })
                    .collect()
            });
        Self {
            occupied,
            parked,
            traffic,
            workplace_access,
            influence,
        }
    }
}

impl Sites<'_> {
    pub(super) fn fits(&self, def: &EntityDef, plot: Plot) -> bool {
        if let Some(ward) = self
            .city
            .rules
            .as_ref()
            .and_then(|rules| rules.ward.as_ref())
            && crate::mechanics::ward::snap_tile(ward, def, plot.x, plot.y) != (plot.x, plot.y)
        {
            // Check the very site the build command will occupy, not a pre-snap footprint.
            return false;
        }
        if def.footprint.placement_rule == Some(EntityDefFootprintPlacementRule::Coastal) {
            return self.coastal_site(plot);
        }
        let geometry = self.geometry();
        // Residents approach the center of passable foundations, including farms.
        if !def.footprint.blocks_movement && plot.center_is_blocked(&geometry.parked) {
            return false;
        }
        let (mut lowest, mut highest) = (i32::MAX, i32::MIN);
        let limited = self
            .city
            .rules
            .as_ref()
            .and_then(|rules| rules.influence.as_ref())
            .filter(|rules| !rules.exempt_building_def_ids.contains(&def.id));
        plot.footprint().all(|(x, y)| {
            if board_index(self.view, x, y).is_none_or(|index| geometry.occupied[index]) {
                return false;
            }
            let Some(elevation) = self.view.tile_elevation(x, y) else {
                return false;
            };
            lowest = lowest.min(elevation);
            highest = highest.max(elevation);
            let inside = limited.is_none()
                || geometry.influence.iter().any(|&(cx, cy, radius)| {
                    let (px, py) = (i64::from(x) * 1000 + 500, i64::from(y) * 1000 + 500);
                    (px - cx).pow(2) + (py - cy).pow(2) <= radius
                })
                || limited.is_some_and(|rule| {
                    crate::mechanics::influence::terrain_covers(rule, x, y, |tx, ty| {
                        self.view.tile_terrain(tx, ty)
                    })
                });
            highest - lowest <= 1
                && inside
                && self.view.is_visible(x, y)
                && !self.view.is_bridge_tile(x, y)
                && self.view.tile_terrain(x, y).is_some_and(|terrain| {
                    !matches!(
                        terrain,
                        TerrainType::DeepWater | TerrainType::ShallowWater | TerrainType::Rock
                    )
                })
        })
    }

    fn access_penalty(&self, def: &EntityDef, plot: Plot) -> u8 {
        if !def.footprint.blocks_movement {
            return 0;
        }
        // Leave an approach from the street. A passable edge is preferred,
        // not mandatory: a sparse herd can move and space may be scarce.
        let geometry = self.geometry();
        let at_edge = def
            .production
            .as_ref()
            .is_some_and(|p| !p.trainable_ids.is_empty())
            && (plot.x < 3
                || plot.y < 3
                || plot.x + plot.width > self.view.map_width - 3
                || plot.y + plot.height > self.view.map_height - 3);
        u8::from(at_edge) * 2
            + geometry
                .traffic
                .penalty(plot.x, plot.y, plot.width, plot.height)
            + u8::from(
                geometry
                    .workplace_access
                    .iter()
                    .any(|site| plot.touches(*site)),
            )
    }

    pub(super) fn find(
        &self,
        def: &EntityDef,
        origin: (i32, i32),
        min: i32,
        max: i32,
        protect_access: bool,
    ) -> Option<Plot> {
        self.find_matching(def, origin, min..=max, protect_access, |_| true)
    }

    pub(super) fn find_matching(
        &self,
        def: &EntityDef,
        origin: (i32, i32),
        rings: std::ops::RangeInclusive<i32>,
        protect_access: bool,
        accept: impl Fn(Plot) -> bool,
    ) -> Option<Plot> {
        let mut fallback = None;
        for ring in rings {
            for dy in -ring..=ring {
                for dx in -ring..=ring {
                    if dx.abs().max(dy.abs()) != ring {
                        continue;
                    }
                    let plot = Plot::new(origin.0 + dx, origin.1 + dy, def);
                    if self.fits(def, plot) && accept(plot) {
                        let penalty = if protect_access {
                            self.access_penalty(def, plot)
                        } else {
                            0
                        };
                        if penalty == 0 {
                            return Some(plot);
                        }
                        if fallback.is_none_or(|(best, _)| penalty < best) {
                            fallback = Some((penalty, plot));
                        }
                    }
                }
            }
        }
        fallback.map(|(_, plot)| plot)
    }

    pub(super) fn build(
        &self,
        def: &EntityDef,
        origin: (i32, i32),
        min: i32,
        max: i32,
    ) -> Option<SimCommand> {
        if !self.city.available.contains(&def.id)
            || (self.view.age as u8) < def.age as u8
            || !self.affords(def)
        {
            return None;
        }
        Some(self.order(def, self.find(def, origin, min, max, true)?))
    }

    pub(super) fn build_within(
        &self,
        def: &EntityDef,
        anchor: &VisibleEntityView,
        radius: i32,
    ) -> Option<SimCommand> {
        self.build_within_matching(def, anchor, radius, |_| true)
    }

    pub(super) fn build_within_matching(
        &self,
        def: &EntityDef,
        anchor: &VisibleEntityView,
        radius: i32,
        matches: impl Fn(Plot) -> bool,
    ) -> Option<SimCommand> {
        if !self.city.available.contains(&def.id)
            || (self.view.age as u8) < def.age as u8
            || !self.affords(def)
        {
            return None;
        }
        let (cx, cy) = tile(anchor);
        let radius_sq = (i64::from(radius) * 1000).pow(2);
        let mut nearest = None;
        for dy in -radius..=radius {
            for dx in -radius..=radius {
                let plot = Plot::new(cx + dx, cy + dy, def);
                let (x, y) = plot.center_milli();
                let dist = (x - i64::from(anchor.x)).pow(2) + (y - i64::from(anchor.y)).pow(2);
                if dist <= radius_sq && nearest.is_none_or(|(best, _)| (0, dist) < best) {
                    let rank = (self.access_penalty(def, plot), dist);
                    if nearest.is_none_or(|(best, _)| rank < best)
                        && matches(plot)
                        && self.fits(def, plot)
                    {
                        nearest = Some((rank, plot));
                    }
                }
            }
        }
        Some(self.order(def, nearest?.1))
    }

    pub(super) fn order(&self, def: &EntityDef, plot: Plot) -> SimCommand {
        SimCommand::Build {
            player_id: self.view.player_id,
            queued: None,
            builder_ids: Vec::new(),
            building_def_id: def.id.clone(),
            tile_x: plot.x,
            tile_y: plot.y,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        }
    }

    pub(super) fn affords(&self, def: &EntityDef) -> bool {
        def.cost
            .as_ref()
            .is_some_and(|cost| crate::economy::contains(&self.view.resources, cost))
    }
}

#[cfg(test)]
mod tests;
