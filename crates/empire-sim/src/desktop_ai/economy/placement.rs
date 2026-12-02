use empire_contracts::{
    generated::{EntityDef, EntityDefFootprintShape, EntityKind, SimCommand},
    map::TerrainType,
};

use crate::engine::{PlayerView, VisibleEntityView};

use super::CityView;

#[derive(Clone, Copy)]
pub(super) struct Plot {
    pub x: i32,
    pub y: i32,
    width: i32,
    height: i32,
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

    fn overlaps(self, other: Self) -> bool {
        self.x < other.x + other.width
            && other.x < self.x + self.width
            && self.y < other.y + other.height
            && other.y < self.y + self.height
    }

    fn footprint(self) -> impl Iterator<Item = (i32, i32)> {
        (self.y..self.y + self.height)
            .flat_map(move |y| (self.x..self.x + self.width).map(move |x| (x, y)))
    }
}

pub(super) fn tile(entity: &VisibleEntityView) -> (i32, i32) {
    (entity.x.div_euclid(1000), entity.y.div_euclid(1000))
}

pub(super) struct Sites<'a> {
    pub view: &'a PlayerView,
    pub city: &'a CityView,
    occupied: Vec<Plot>,
    influence: Vec<(i64, i64, i64)>,
}

impl<'a> Sites<'a> {
    pub(super) fn observe(view: &'a PlayerView, city: &'a CityView) -> Self {
        let occupied = view
            .visible_entities()
            .filter_map(|e| {
                if e.hp <= 0 || e.garrisoned_in_id.is_some() {
                    return None;
                }
                let def = view.resolved_defs.get(&e.def_id)?;
                if def.kind == EntityKind::Unit {
                    return None;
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
                Some(Plot { x, y, width, height })
            })
            .collect();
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
            view,
            city,
            occupied,
            influence,
        }
    }

    fn fits(&self, def: &EntityDef, plot: Plot) -> bool {
        if self.occupied.iter().any(|&other| plot.overlaps(other)) {
            return false;
        }
        let (mut lowest, mut highest) = (i32::MAX, i32::MIN);
        let limited = self
            .city
            .rules
            .as_ref()
            .and_then(|rules| rules.influence.as_ref())
            .is_some_and(|rules| !rules.exempt_building_def_ids.contains(&def.id));
        plot.footprint().all(|(x, y)| {
            let Some(elevation) = self.view.tile_elevation(x, y) else {
                return false;
            };
            lowest = lowest.min(elevation);
            highest = highest.max(elevation);
            let inside = !limited
                || self.influence.iter().any(|&(cx, cy, radius)| {
                    let (px, py) = (i64::from(x) * 1000 + 500, i64::from(y) * 1000 + 500);
                    (px - cx).pow(2) + (py - cy).pow(2) <= radius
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

    pub(super) fn find(
        &self,
        def: &EntityDef,
        origin: (i32, i32),
        min: i32,
        max: i32,
    ) -> Option<Plot> {
        for ring in min..=max {
            for dy in -ring..=ring {
                for dx in -ring..=ring {
                    if dx.abs().max(dy.abs()) != ring {
                        continue;
                    }
                    let plot = Plot::new(origin.0 + dx, origin.1 + dy, def);
                    if self.fits(def, plot) {
                        return Some(plot);
                    }
                }
            }
        }
        None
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
        Some(self.order(def, self.find(def, origin, min, max)?))
    }

    pub(super) fn build_within(
        &self,
        def: &EntityDef,
        anchor: &VisibleEntityView,
        radius: i32,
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
                let x = i64::from(plot.x) * 1000 + i64::from(plot.width) * 500;
                let y = i64::from(plot.y) * 1000 + i64::from(plot.height) * 500;
                let dist = (x - i64::from(anchor.x)).pow(2) + (y - i64::from(anchor.y)).pow(2);
                if dist <= radius_sq
                    && nearest.is_none_or(|(best, _)| dist < best)
                    && self.fits(def, plot)
                {
                    nearest = Some((dist, plot));
                }
            }
        }
        Some(self.order(def, nearest?.1))
    }

    fn order(&self, def: &EntityDef, plot: Plot) -> SimCommand {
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
