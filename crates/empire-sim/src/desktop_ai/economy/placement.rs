mod coast;
mod quarter;
use crate::desktop_ai::site_traffic::Traffic;
use crate::engine::SurveyRow;
use std::{cell::OnceCell, collections::BTreeSet};

use empire_contracts::{
    generated::{
        EntityActionState, EntityDef, EntityDefFootprintPlacementRule, EntityDefFootprintShape,
        EntityKind, SimCommand, Vec2i,
    },
    map::TerrainType,
};

use crate::{
    economy::TileRect,
    engine::{PlayerView, VisibleEntityView},
    mechanics::BuildInfluence,
};

use super::CityView;

#[derive(Clone, Copy)]
pub(in crate::desktop_ai) struct Plot {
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

/// Preserve the original row-major square walk, including its first-fit ties.
/// Only the top and bottom row have more than two positions on a ring.
fn perimeter(ring: i32) -> impl Iterator<Item = (i32, i32)> {
    (-ring..=ring).flat_map(move |dy| {
        let step = if dy.abs() == ring {
            1
        } else {
            2 * ring as usize
        };
        (-ring..=ring).step_by(step).map(move |dx| (dx, dy))
    })
}

pub(super) struct Sites<'a> {
    pub view: &'a PlayerView,
    pub city: &'a CityView,
    pub commercial: bool,
    geometry: OnceCell<Geometry<'a>>,
}

struct Geometry<'a> {
    occupied: Vec<bool>,
    passages: Vec<usize>,
    parked: Vec<(i64, i64)>,
    traffic: Traffic,
    workplace_access: Vec<Plot>,
    influence: Option<BuildInfluence<'a>>,
}

impl<'a> Sites<'a> {
    pub(super) fn observe(view: &'a PlayerView, city: &'a CityView) -> Self {
        Self {
            view,
            city,
            commercial: false,
            geometry: OnceCell::new(),
        }
    }

    fn geometry(&self) -> &Geometry<'a> {
        self.geometry
            .get_or_init(|| Geometry::observe(self.view, self.city))
    }

    /// A court's whole plot is leased, but people can use the aisle between shops.
    pub(super) fn open_street(&self, x: i32, y: i32) -> bool {
        let Some(i) = board_index(self.view, x, y) else {
            return false;
        };
        let geometry = self.geometry();
        (!geometry.occupied[i] || geometry.passages.contains(&i))
            && self.view.is_visible(x, y)
            && self.view.tile_terrain(x, y).is_some_and(|terrain| {
                !matches!(
                    terrain,
                    TerrainType::DeepWater | TerrainType::ShallowWater | TerrainType::Rock
                )
            })
    }

    pub(super) fn recovery_detour(
        &self,
        worker: &VisibleEntityView,
        waypoint: &Vec2i,
        reserved: &BTreeSet<(i32, i32)>,
    ) -> Option<(i32, i32)> {
        let (x, y) = tile(worker);
        let towards = (
            i64::from(waypoint.x - worker.x),
            i64::from(waypoint.y - worker.y),
        );
        [(1, 0), (0, 1), (-1, 0), (0, -1)]
            .into_iter()
            .flat_map(|(dx, dy)| {
                (1..=3)
                    .take_while(move |&step| self.open_street(x + step * dx, y + step * dy))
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

impl<'a> Geometry<'a> {
    fn observe(view: &PlayerView, city: &'a CityView) -> Self {
        let traffic = Traffic::observe(view, Some(city));
        let mut influence = city
            .rules
            .as_ref()
            .and_then(|rules| rules.influence.as_ref())
            .map(BuildInfluence::new);
        let mut parked = Vec::new();
        let mut passages = Vec::new();
        let mut workplace_access = Vec::new();
        // Keep the street on later purchases too. Otherwise each new mill
        // fills a gap the housing planner left open one beat earlier. The
        // walled block has its own adjacency rules. This is a soft preference.
        let keep_lanes =
            view.regions.is_some() && city.rules.as_ref().and_then(|r| r.ward.as_ref()).is_none();
        let mut occupied = vec![false; (view.map_width * view.map_height) as usize];
        for &(x, y) in &traffic.occupied {
            if let Some(i) = board_index(view, x, y) {
                occupied[i] = true;
            }
        }
        let mut resolve = crate::desktop_ai::observed_def(view);
        for row in view.survey_rows() {
            let e = match row {
                SurveyRow::Actor(e) => e,
                SurveyRow::Cell { x, y, .. } => {
                    if let Some(i) = board_index(view, x, y) {
                        occupied[i] = true;
                    }
                    continue;
                }
            };
            if e.hp <= 0 || e.garrisoned_in_id.is_some() {
                continue;
            }
            let Some(def) = resolve(&e.def_id) else {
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
            if let Some(influence) = &mut influence
                && e.owner_id == view.player_id
                && e.is_complete
            {
                influence.add_anchor(&e.def_id, e.x, e.y);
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
            if width == 1 && height == 1 && e.owner_id != view.player_id {
                if let Some(i) = board_index(view, x, y) {
                    occupied[i] = true;
                }
                continue;
            }
            let plot = Plot {
                x,
                y,
                width,
                height,
            };
            if e.owner_id == view.player_id
                && (city.workplaces.contains_key(&def.id)
                    || def
                        .tags
                        .iter()
                        .any(|tag| tag == "town_center" || keep_lanes && tag == "house")
                    || def
                        .production
                        .as_ref()
                        .is_some_and(|p| !p.trainable_ids.is_empty()))
            {
                workplace_access.push(plot);
            }
            for (tx, ty) in plot.footprint() {
                if let Some(index) = board_index(view, tx, ty) {
                    let (offset, span) = if width > height {
                        (tx - x, width)
                    } else {
                        (ty - y, height)
                    };
                    if e.open_passage && !occupied[index] && (1..span - 1).contains(&offset) {
                        passages.push(index);
                    }
                    occupied[index] = true;
                }
            }
        }
        Self {
            occupied,
            passages,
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
        let clear =
            if def.footprint.placement_rule == Some(EntityDefFootprintPlacementRule::Coastal) {
                self.coastal_site(plot)
            } else {
                self.land_site(def, plot)
            };
        clear
            && !self
                .geometry()
                .traffic
                .outnumbered(def, plot.x, plot.y, plot.width, plot.height)
            && self.geometry().influence.as_ref().is_none_or(|influence| {
                influence.exempt(&def.id)
                    || influence.covers(
                        TileRect {
                            x: plot.x,
                            y: plot.y,
                            width: plot.width,
                            height: plot.height,
                        },
                        |x, y| self.view.tile_terrain(x, y),
                    )
            })
    }

    fn land_site(&self, def: &EntityDef, plot: Plot) -> bool {
        let geometry = self.geometry();
        let (mut lowest, mut highest) = (i32::MAX, i32::MIN);
        plot.footprint().all(|(x, y)| {
            let Some(index) = board_index(self.view, x, y) else {
                return false;
            };
            if geometry.occupied[index] {
                return false;
            }
            let Some((terrain, elevation, bridge)) = self.view.visible_surface(index) else {
                return false;
            };
            lowest = lowest.min(elevation);
            highest = highest.max(elevation);
            highest - lowest <= 1
                && !bridge
                && !matches!(terrain, TerrainType::DeepWater | TerrainType::ShallowWater | TerrainType::Rock)
        })
        // Only a legal plot needs the extra scan for a parked defender.
        && (def.footprint.blocks_movement || !plot.center_is_blocked(&geometry.parked))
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
        let scan = scan(self.view, def, origin, None);
        for ring in rings {
            for (dx, dy) in perimeter(ring) {
                let plot = scan(dx, dy);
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
        let scan = scan(self.view, def, tile(anchor), Some(anchor));
        let radius_sq = (i64::from(radius) * 1000).pow(2);
        let mut nearest = None;
        for dy in -radius..=radius {
            for dx in -radius..=radius {
                let plot = scan(dx, dy);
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

// Scan in the home town's frame, not the seat's ID. On opposite banks the
// same first-fit tie should put a workshop on the same side of the street.
pub(in crate::desktop_ai) fn scan(
    view: &PlayerView,
    def: &EntityDef,
    origin: (i32, i32),
    anchor: Option<&VisibleEntityView>,
) -> impl Fn(i32, i32) -> Plot {
    let flipped = super::town(view)
        .is_some_and(|home| (home.y, home.x) > (view.map_height * 500, view.map_width * 500));
    let mut base = Plot::new(origin.0, origin.1, def);
    let building = || {
        view.own_entities.iter().find(|e| {
            e.hp > 0
                && tile(e) == origin
                && view
                    .resolved_defs
                    .get(&e.def_id)
                    .is_some_and(|d| d.kind == EntityKind::Building)
        })
    };
    // The opposite of floor(anchor) is ceil(rotated anchor). Subtract
    // the whole footprint, not one tile. A raw top-left origin (e.g.
    // unpacking a wagon) needs no correction.
    if flipped && let Some(at) = anchor.or_else(building) {
        base.x = (at.x + 999).div_euclid(1000) - base.width;
        base.y = (at.y + 999).div_euclid(1000) - base.height;
    }
    let sign = if flipped { -1 } else { 1 };
    move |dx, dy| Plot {
        x: base.x + dx * sign,
        y: base.y + dy * sign,
        ..base
    }
}

#[cfg(test)]
mod tests;
