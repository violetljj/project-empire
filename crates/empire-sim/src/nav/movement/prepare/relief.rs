//! A foundation can be placed beneath several units. Its own solid part
//! may be crossed on the way out; adjacent buildings remain solid. Do not
//! assign the same nearest tile to everyone and wait for another map edit.
use super::{
    Entity, EntityKind, NavGrid, SpatialHashGrid, TravelProfile, Vec2i, World, position, sq,
};
use crate::{
    engine::{Roster, plots},
    math::{MILLI_TILE, milli_to_tile},
    nav::{AIR, LAND, clear_sweep, clearance::Sweep, hull_separation_radius},
};

#[derive(Clone, Copy)]
struct Block {
    left: i32,
    top: i32,
    right: i32,
    bottom: i32,
}

impl Block {
    fn new((x, y, w, h): (i32, i32, i32, i32)) -> Self {
        Self {
            left: x,
            top: y,
            right: x + w,
            bottom: y + h,
        }
    }

    fn contains(self, x: i32, y: i32) -> bool {
        (self.left..self.right).contains(&x) && (self.top..self.bottom).contains(&y)
    }

    fn enclosing(world: &World, x: i32, y: i32) -> Option<Self> {
        world
            .entities
            .roster(Roster::UnitsAndBuildings)
            .find_map(|site| {
                let at = (site.tile_x?, site.tile_y?);
                let def = world.get_def_for_entity(site);
                let fp = &def.footprint;
                if site.hp <= 0 || def.kind != EntityKind::Building || !fp.blocks_movement {
                    return None;
                }
                let size = (
                    site.footprint_tiles_x.or(fp.tiles_x).unwrap_or(1),
                    site.footprint_tiles_y.or(fp.tiles_y).unwrap_or(1),
                );
                let plot = Self::new((at.0, at.1, size.0, size.1));
                if !plot.contains(x, y) {
                    return None;
                }
                if plots::open(fp, size) {
                    return plots::wings(at, size)
                        .into_iter()
                        .map(Self::new)
                        .find(|wing| wing.contains(x, y));
                }
                Some(plot)
            })
    }

    fn clear(self, nav: &NavGrid, from: &Vec2i, to: &Vec2i, p: TravelProfile<'_>) -> bool {
        if !clear_sweep(nav, to, to, p) {
            return false;
        }
        let (x, y) = (milli_to_tile(to.x), milli_to_tile(to.y));
        if nav.is_step_blocked_by_railing(
            x.clamp(self.left, self.right - 1),
            y.clamp(self.top, self.bottom - 1),
            x,
            y,
        ) {
            return false;
        }
        // A few milli of slack for rounding successive integer velocities.
        let r = p.radius + 8;
        let probe = Sweep::new(from, to, r);
        for y in milli_to_tile(from.y.min(to.y) - r)..=milli_to_tile(from.y.max(to.y) + r) {
            for x in milli_to_tile(from.x.min(to.x) - r)..=milli_to_tile(from.x.max(to.x) + r) {
                if self.contains(x, y)
                    || nav.is_walkable(x, y, p.mask, p.team, None)
                    || probe.clears_tile(x, y)
                {
                    continue;
                }
                // A saved hull can already graze the next wall. Allow
                // separation, never a new or deeper intersection.
                let dx = i64::from(from.x - from.x.clamp(x * MILLI_TILE, (x + 1) * MILLI_TILE));
                let dy = i64::from(from.y - from.y.clamp(y * MILLI_TILE, (y + 1) * MILLI_TILE));
                if dx * dx + dy * dy > i64::from(r).pow(2)
                    || dx * i64::from(to.x - from.x) + dy * i64::from(to.y - from.y) < 0
                {
                    return false;
                }
            }
        }
        true
    }
}

// A ray going away from a touching neighbour is always safe. For a
// crossing, compare exact squared distance to the segment, not just its end.
fn misses(from: &Vec2i, to: &Vec2i, other: &Vec2i, gap: i32) -> bool {
    let dx = i64::from(to.x - from.x);
    let dy = i64::from(to.y - from.y);
    let x = i64::from(other.x - from.x);
    let y = i64::from(other.y - from.y);
    let dot = dx * x + dy * y;
    if dot <= 0 {
        return true;
    }
    let length_sq = dx * dx + dy * dy;
    if dot >= length_sq {
        return sq(to, other) >= i128::from(gap).pow(2);
    }
    i128::from(x * dy - y * dx).pow(2) >= i128::from(gap).pow(2) * i128::from(length_sq)
}

/// None leaves non-building terrain recovery alone. A sealed building
/// returns the current point: hold the exit intent until a side opens up.
pub(super) fn exit(
    world: &World,
    spatial: &SpatialHashGrid,
    actor: &Entity,
    from: &Vec2i,
    p: TravelProfile<'_>,
) -> Option<Vec2i> {
    let (x, y) = (milli_to_tile(from.x), milli_to_tile(from.y));
    if p.mask & LAND == 0 || p.mask & AIR != 0 || world.nav.is_walkable(x, y, p.mask, p.team, None)
    {
        return None;
    }
    let block = Block::enclosing(world, x, y)?;
    let reach = (block.right - block.left + block.bottom - block.top + 2) * MILLI_TILE;
    let neighbours: Vec<_> = spatial
        .query_radius(from.x, from.y, reach)
        .into_iter()
        .filter_map(|id| {
            let other = world.entities.get(id as u32)?;
            if other.id == actor.id || other.hp <= 0 || other.garrisoned_in_id.is_some() {
                return None;
            }
            let fp = &world.get_def_for_entity(other).footprint;
            (fp.passability_mask & AIR == 0).then(|| {
                (
                    position(other),
                    p.radius + hull_separation_radius(fp.radius_milli, fp.passability_mask),
                )
            })
        })
        .collect();
    let mut best = None;
    let mut consider = |to: Vec2i| {
        let rank = (sq(from, &to), to.y, to.x);
        if best.as_ref().is_none_or(|(old, _)| rank < *old)
            && block.clear(&world.nav, from, &to, p)
            && neighbours
                .iter()
                .all(|(pos, gap)| misses(from, &to, pos, *gap))
        {
            best = Some((rank, to));
        }
    };
    // Aim just beyond a face. Several positions in each tile allow
    // slipping between a corner and a worker on the adjoining doorstep.
    let gap = p.radius + 20;
    for offset in [500, 200, 800] {
        for col in block.left..block.right {
            let x = col * MILLI_TILE + offset;
            consider(Vec2i {
                x,
                y: block.top * MILLI_TILE - gap,
            });
            consider(Vec2i {
                x,
                y: block.bottom * MILLI_TILE + gap,
            });
        }
        for row in block.top..block.bottom {
            let y = row * MILLI_TILE + offset;
            consider(Vec2i {
                x: block.left * MILLI_TILE - gap,
                y,
            });
            consider(Vec2i {
                x: block.right * MILLI_TILE + gap,
                y,
            });
        }
    }
    Some(best.map_or_else(|| from.clone(), |(_, point)| point))
}
