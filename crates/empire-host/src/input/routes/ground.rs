//! A small, fog-filtered sketch for the duration of a formation drag or
//! placement. This is not the authority that accepts or repairs a route.
use super::WorldView;
use crate::input::{BattlefieldContext, frame::Frame, placement_grid::actor_site};
use empire_contracts::generated::{EntityDefFootprintShape, EntityKind};
use empire_sim::{
    engine::PlayerView,
    nav::{LAND, SHALLOW, WATER, terrain_passability},
};
use glam::{IVec2, Vec2};
use std::collections::VecDeque;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Access {
    Clear,
    Blocked,
    Unknown,
}

pub(super) const AXES: [IVec2; 4] = [IVec2::X, IVec2::NEG_X, IVec2::Y, IVec2::NEG_Y];

pub struct KnownGround<'a> {
    seat: &'a PlayerView,
    cells: Vec<Access>,
    mask: i32,
    /// A local indication only: fog breaks our ability to certify access.
    reachable: Vec<bool>,
}

impl<'a> KnownGround<'a> {
    pub fn new(view: &'a WorldView) -> Option<Self> {
        let seat = view
            .player_view
            .as_deref()
            .filter(|v| v.tick == view.tick)?;
        let ctx = BattlefieldContext::default();
        let frame = Frame::new(view, &ctx);
        let count = usize::try_from(seat.map_width.checked_mul(seat.map_height)?).ok()?;
        let mut grid = Self {
            seat,
            cells: vec![Access::Clear; count],
            mask: LAND | SHALLOW,
            reachable: Vec::new(),
        };
        for actor in frame.actors() {
            let Some(def) = actor.def else { continue };
            if def.kind == EntityKind::Unit
                || !def.footprint.blocks_movement
                || def.footprint.shape != EntityDefFootprintShape::Grid
                || (!actor.live()
                    && (def.kind == EntityKind::Building
                        || def
                            .resource_node
                            .as_ref()
                            .is_some_and(|n| n.clears_obstacle_on_deplete)))
            {
                continue;
            }
            let site = actor_site(actor);
            let gate = def.footprint.is_gate && seat.mutually_allied(actor.view.owner_id);
            let along = if site.size.x > site.size.y { 0 } else { 1 };
            for cell in site.cells() {
                let offset = cell[along] - site.tile[along];
                if actor.view.look.passage() && offset > 0 && offset < site.size[along] - 1 {
                    continue;
                }
                if let Some(i) = grid.index(cell) {
                    // A gate may be locked. Do not infer the lock state.
                    grid.cells[i] = if gate {
                        Access::Unknown
                    } else {
                        Access::Blocked
                    };
                }
            }
        }
        Some(grid)
    }

    fn index(&self, tile: IVec2) -> Option<usize> {
        (tile.x >= 0
            && tile.y >= 0
            && tile.x < self.seat.map_width
            && tile.y < self.seat.map_height)
            .then(|| (tile.y * self.seat.map_width + tile.x) as usize)
    }

    pub(super) fn cell(&self, tile: IVec2) -> Access {
        let Some(i) = self.index(tile) else {
            return Access::Blocked;
        };
        if self.mask == 0 || !self.seat.is_visible(tile.x, tile.y) {
            return Access::Unknown;
        }
        if self.cells[i] != Access::Clear {
            return self.cells[i];
        }
        if !self.seat.is_bridge_tile(tile.x, tile.y) {
            let Some(terrain) = self.seat.tile_terrain(tile.x, tile.y) else {
                return Access::Unknown;
            };
            let mask = terrain_passability(terrain);
            if self.seat.water_frozen && mask == WATER {
                return Access::Unknown;
            }
            if !(self.seat.water_frozen && mask == SHALLOW) && self.mask & mask == 0 {
                return Access::Blocked;
            }
        }
        Access::Clear
    }

    /// Limit alternative points to the known open area around the selection.
    /// A bridge through unobserved fog may still work; absence of a visible
    /// path is therefore Unknown, not a red rejection.
    pub fn for_selection(mut self, selected: &[u32]) -> Self {
        let mut open = VecDeque::new();
        for id in selected {
            let Ok(index) = self.seat.own_entities.binary_search_by_key(id, |e| e.id) else {
                continue;
            };
            let actor = &self.seat.own_entities[index];
            let Some(def) = self.seat.resolved_defs.get(&actor.def_id) else {
                continue;
            };
            if def.kind != EntityKind::Unit
                || def.footprint.passability_mask & LAND == 0
                || !def.tags.iter().any(|t| t == "military")
            {
                continue;
            }
            self.mask &= def.footprint.passability_mask;
            open.push_back(IVec2::new(
                actor.x.div_euclid(1000),
                actor.y.div_euclid(1000),
            ));
        }
        if open.is_empty() {
            self.mask = 0;
            return self;
        }
        self.reachable.resize(self.cells.len(), false);
        while let Some(tile) = open.pop_front() {
            let Some(i) = self.index(tile) else { continue };
            if self.reachable[i] || self.cell(tile) != Access::Clear {
                continue;
            }
            self.reachable[i] = true;
            open.extend(AXES.map(|offset| tile + offset));
        }
        self
    }

    /// Tests visible circle clearance, not crowding by mobile units.
    pub fn access(&self, point: Vec2, radius: f32) -> Access {
        if !point.is_finite() || !radius.is_finite() || radius < 0.0 {
            return Access::Unknown;
        }
        let tile = point.floor().as_ivec2();
        let Some(i) = self.index(tile) else {
            return Access::Blocked;
        };
        let mut state = self.cell(tile);
        if state == Access::Clear && self.reachable.get(i) == Some(&false) {
            state = Access::Unknown;
        }
        let min = (point - radius).floor().as_ivec2();
        let max = (point + radius).floor().as_ivec2();
        if self.index(min).is_none() || self.index(max).is_none() {
            return Access::Blocked;
        }
        for y in min.y..=max.y {
            for x in min.x..=max.x {
                let cell = IVec2::new(x, y);
                let corner = cell.as_vec2();
                let near = point.clamp(corner, corner + Vec2::ONE);
                if point.distance_squared(near) >= radius * radius {
                    continue;
                }
                match self.cell(cell) {
                    Access::Blocked => return Access::Blocked,
                    Access::Unknown if state == Access::Clear => state = Access::Unknown,
                    _ => {}
                }
            }
        }
        state
    }

    /// A warning about the line itself, not about the path from the unit
    /// to a slot. A hidden obstacle, an uncertain gate and an unseen ford
    /// must not change this result. Samples are symmetric on drag reversal.
    pub fn crosses_visible_obstacle(&self, mut start: Vec2, mut end: Vec2) -> bool {
        if [start, end]
            .iter()
            .any(|point| !point.is_finite() || self.index(point.floor().as_ivec2()).is_none())
        {
            return false;
        }
        if (end.x, end.y) < (start.x, start.y) {
            std::mem::swap(&mut start, &mut end);
        }
        let count = (start.distance(end) * 3.).ceil().max(1.) as u32;
        (0..=count).any(|i| {
            let point = start.lerp(end, i as f32 / count as f32);
            self.cell(point.floor().as_ivec2()) == Access::Blocked
        })
    }

    /// Reverse flood only when an order is released, never per mouse move.
    /// A clear courtyard enclosed by visible walls is not a clear path.
    /// Conversely a *single* possible exit through fog or a gate defeats the
    /// warning. This is intentionally more permissive than unit pathfinding.
    pub fn sealed_goal(&self, point: Vec2, origins: &[(u32, Vec2)]) -> bool {
        if !point.is_finite() || origins.is_empty() {
            return false;
        }
        let tile = point.floor().as_ivec2();
        match self.cell(tile) {
            Access::Blocked => return true,
            Access::Unknown => return false,
            Access::Clear => {}
        }
        let mut visited = vec![0_u8; self.cells.len()];
        for (_, origin) in origins {
            let Some(i) = self.index(origin.floor().as_ivec2()) else {
                return false;
            };
            visited[i] = 2;
        }
        let mut open = VecDeque::from([tile]);
        while let Some(cell) = open.pop_front() {
            let Some(i) = self.index(cell) else { continue };
            match visited[i] {
                2 => return false,
                1 => continue,
                _ => visited[i] = 1,
            }
            match self.cell(cell) {
                Access::Blocked => continue,
                Access::Unknown => return false,
                Access::Clear => open.extend(AXES.map(|axis| cell + axis)),
            }
        }
        true
    }

    pub fn alternative(&self, point: Vec2, radius: f32) -> Option<Vec2> {
        if !point.is_finite() || self.index(point.floor().as_ivec2()).is_none() {
            return None;
        }
        let tile = point.floor();
        (-2..=2)
            .flat_map(move |y| {
                (-2..=2).map(move |x| tile + Vec2::new(x as f32, y as f32) + Vec2::splat(0.5))
            })
            .filter(|&candidate| self.access(candidate, radius) == Access::Clear)
            .min_by(|a, b| {
                point
                    .distance_squared(*a)
                    .total_cmp(&point.distance_squared(*b))
            })
    }
}
