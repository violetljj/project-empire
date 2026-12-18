//! Local coordinates for the starting yard and production doors. Never aim at
//! another player's position. A saved rally point is a command, not live intel.
use super::{Entity, World};
use crate::math::MILLI_TILE;
use crate::nav::NavGrid;
use empire_contracts::generated::{EntityDefFootprint, Vec2i};

#[cfg(test)]
mod tests;

type Tile = (i32, i32);

#[derive(Clone, Copy)]
pub(crate) struct Yard {
    pivot: Tile,
    forward: Tile,
    size: Tile,
}

impl Yard {
    fn new(pivot: Tile, size: Tile, (dx, dy): Tile) -> Self {
        let forward = if dx.abs() > dy.abs() {
            (dx.signum(), 0)
        } else {
            (0, if dy < 0 { -1 } else { 1 })
        };
        Self {
            pivot,
            forward,
            size,
        }
    }

    // On an even footprint, floor(center) on both halves of a map loses a
    // full tile under a half turn. Round in the local frame instead.
    fn offset(self) -> Tile {
        let (fx, fy) = self.forward;
        let (w, h) = self.size;
        (
            (w - i32::from(fx + fy < 0)) / 2,
            (h - i32::from(fy - fx < 0)) / 2,
        )
    }

    pub(super) fn opening(world: &World, owner: i32, at: Tile) -> Option<Self> {
        if !crate::rules::inward_muster(world) {
            return None;
        }
        let fp = &world.definition(owner, "town_center")?.footprint;
        Some(Self::project_opening(&world.nav, fp, at))
    }

    /// Map markers and actual deployment must agree on the occupied rectangle,
    /// including the fallback when the inward footprint would hit an obstacle.
    pub(crate) fn project_opening(nav: &NavGrid, fp: &EntityDefFootprint, at: Tile) -> Self {
        let size = (fp.tiles_x.unwrap_or(1), fp.tiles_y.unwrap_or(1));
        let mut yard = Self::new(
            at,
            size,
            (nav.width - 2 * at.0 - 1, nav.height - 2 * at.1 - 1),
        );
        let (x, y) = yard.corner();
        // Authored maps may have reserved only the old rectangle. Do not
        // move a town centre onto an obstacle just to correct half a tile.
        if !nav.can_place_building(x, y, size.0, size.1, fp.placement_rule) {
            let (ox, oy) = yard.offset();
            yard.pivot = (
                (at.0 - size.0 / 2).max(1) + ox,
                (at.1 - size.1 / 2).max(1) + oy,
            );
        }
        yard
    }

    pub(crate) fn corner(self) -> Tile {
        let (ox, oy) = self.offset();
        (self.pivot.0 - ox, self.pivot.1 - oy)
    }

    pub(crate) fn producer(
        world: &World,
        building: &Entity,
        corner: Tile,
        size: Tile,
    ) -> Option<Self> {
        if !crate::rules::inward_muster(world) {
            return None;
        }
        Some(Self::project_producer(
            (world.map.width, world.map.height),
            (building.x, building.y),
            building.rally_point.as_ref(),
            corner,
            size,
        ))
    }

    /// Geometry only: planned lots and finished producers share the same
    /// rotation and even-footprint tie break. Centre and rally are in milli-tiles.
    pub(crate) fn project_producer(
        map: Tile,
        center_milli: Tile,
        rally: Option<&Vec2i>,
        corner: Tile,
        size: Tile,
    ) -> Self {
        let direction = rally
            .map(|p| (p.x - center_milli.0, p.y - center_milli.1))
            .filter(|&d| d != (0, 0))
            .unwrap_or_else(|| {
                (
                    map.0 * (MILLI_TILE / 2) - center_milli.0,
                    map.1 * (MILLI_TILE / 2) - center_milli.1,
                )
            });
        let mut yard = Self::new(corner, size, direction);
        let (ox, oy) = yard.offset();
        yard.pivot = (corner.0 + ox, corner.1 + oy);
        yard
    }

    fn depth(self) -> i32 {
        let span = if self.forward.0 == 0 {
            self.size.1
        } else {
            self.size.0
        };
        (span + 1) / 2
    }

    pub(super) fn at(self, side: i32, ahead: i32) -> Tile {
        let (fx, fy) = self.forward;
        (
            self.pivot.0 + fy * side + fx * ahead,
            self.pivot.1 - fx * side + fy * ahead,
        )
    }

    pub(crate) fn order(self, x: i32, y: i32) -> Tile {
        let (fx, fy) = self.forward;
        (fx * x + fy * y, fy * x - fx * y)
    }

    pub(crate) fn door(self) -> Vec2i {
        center(self.apron(0, 0))
    }

    /// Offsets measured from the door, not from the building's centre.
    pub(crate) fn apron(self, side: i32, ahead: i32) -> Tile {
        self.at(side, self.depth() + ahead)
    }

    pub(crate) fn rally(
        self,
        world: &World,
        mask: i32,
        team: Option<i32>,
        opening: bool,
    ) -> Option<Vec2i> {
        // Leave the three starting files free. Later production yards have
        // no starting units, so their ordinary rally is on the centreline.
        let side = if opening { 2 } else { 0 };
        self.nearest(self.apron(side, 1), |(x, y)| {
            world.nav.is_walkable(x, y, mask, team, None)
        })
        .map(center)
    }

    pub(super) fn recruit(self, index: i32, free: impl Fn(Tile) -> bool) -> Option<Tile> {
        self.nearest(self.at(index % 3 - 1, self.depth() + 1 + index / 3), free)
    }

    // Rotate fallback ordering too: an obstructed exit must not silently
    // restore the global north-west preference of the generic tile search.
    fn nearest(self, (x, y): Tile, free: impl Fn(Tile) -> bool) -> Option<Tile> {
        if free((x, y)) {
            return Some((x, y));
        }
        let limit = self.size.0.max(self.size.1) + 2;
        let mut best = None;
        for dy in -limit..=limit {
            for dx in -limit..=limit {
                let key = (dx * dx + dy * dy, self.order(dx, dy));
                let point = (x + dx, y + dy);
                if best.is_none_or(|(old, _)| key < old) && free(point) {
                    best = Some((key, point));
                }
            }
        }
        best.map(|(_, tile)| tile)
    }
}

fn center((x, y): Tile) -> Vec2i {
    Vec2i {
        x: x * MILLI_TILE + MILLI_TILE / 2,
        y: y * MILLI_TILE + MILLI_TILE / 2,
    }
}
