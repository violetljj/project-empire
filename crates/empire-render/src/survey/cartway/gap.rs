//! An entirely local test, not a second pathfinder. The new foundation
//! must touch *both* sides at the same depth. A second opening anywhere
//! alongside the site is enough to leave it unmarked.
use super::{Crossing, Lane, Site, WorldView, solid};
use bevy::prelude::*;
use empire_contracts::{generated::EntityKind, map::TerrainType};

struct Lot {
    min: IVec2,
    end: IVec2,
    wall: bool,
}

impl Lot {
    fn covers(&self, p: IVec2) -> bool {
        p.cmpge(self.min).all() && p.cmplt(self.end).all()
    }
}

pub(super) fn between(frame: &WorldView, site: Site) -> Option<Crossing> {
    let view = frame.player_view.as_ref()?;
    let mut nearby = Vec::new();
    let low = site.tile - 2;
    let high = site.tile + site.size + 2;
    let bounds = view.resolved_defs.values().fold(IVec2::ONE, |size, def| {
        size.max(IVec2::new(
            def.footprint.tiles_x.unwrap_or(1),
            def.footprint.tiles_y.unwrap_or(1),
        ))
    });
    for e in view.visible_entities() {
        let centre = IVec2::new(e.x, e.y);
        // Most of a discovered wood can be excluded without looking up
        // content. Long variable-span gates carry their actual dimensions.
        let reach = IVec2::new(
            e.footprint_tiles_x.unwrap_or(bounds.x),
            e.footprint_tiles_y.unwrap_or(bounds.y),
        ) * 500;
        if (centre + reach).cmple(low * 1000).any()
            || (centre - reach).cmpge(high * 1000).any()
            || e.hp <= 0
        {
            continue;
        }
        let Some(def) = view.resolved_defs.get(&e.def_id) else {
            continue;
        };
        let footprint = &def.footprint;
        if def.kind == EntityKind::Unit || !footprint.blocks_movement {
            continue;
        }
        let size = IVec2::new(
            e.footprint_tiles_x.or(footprint.tiles_x).unwrap_or(1),
            e.footprint_tiles_y.or(footprint.tiles_y).unwrap_or(1),
        );
        let min = (centre - size * 500).div_euclid(IVec2::splat(1000));
        let end = min + size;
        if min.cmplt(high).all() && end.cmpgt(low).all() {
            nearby.push(Lot {
                min,
                end,
                wall: e.owner_id == view.player_id
                    && def.kind == EntityKind::Building
                    && solid(footprint),
            });
        }
    }
    find(site, &nearby, |p| {
        view.is_visible(p.x, p.y)
            && view
                .tile_terrain(p.x, p.y)
                .is_some_and(|t| !matches!(t, TerrainType::ShallowWater | TerrainType::DeepWater))
    })
}

fn find(site: Site, nearby: &[Lot], land: impl Fn(IVec2) -> bool) -> Option<Crossing> {
    let wall = |p| nearby.iter().any(|lot| lot.wall && lot.covers(p));
    let clear = |p| land(p) && !nearby.iter().any(|lot| lot.covers(p));
    for along in [IVec2::X, IVec2::Y] {
        let side = IVec2::ONE - along;
        let depth = along.dot(site.size);
        let width = side.dot(site.size);
        if !(0..depth).any(|d| {
            let p = site.tile + along * d;
            wall(p - side) && wall(p + side * width)
        }) {
            continue;
        }
        // Test both mouths and their approach, not just the legal plot:
        // dead ends and little pockets among tightly packed houses stay quiet.
        let row = (0..width)
            .filter(|&r| (-2..depth + 2).all(|d| clear(site.tile + along * d + side * r)))
            .min_by_key(|r| (2 * r + 1 - width).abs());
        if let Some(r) = row {
            let start = site.tile + side * r;
            return Some(Crossing {
                lane: Lane::Gap,
                from: (start - along).as_vec2() + 0.5,
                to: (start + along * depth).as_vec2() + 0.5,
            });
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    fn lot(x: i32, y: i32, width: i32, height: i32) -> Lot {
        let min = IVec2::new(x, y);
        Lot {
            min,
            end: min + IVec2::new(width, height),
            wall: true,
        }
    }

    #[test]
    fn a_legal_house_seals_the_market_lane_but_a_spare_tile_prevents_warning() {
        let frontage = [lot(37, 43, 3, 3), lot(37, 48, 2, 2)];
        let home = Site::new(IVec2::new(37, 46), IVec2::splat(2));
        let mark = find(home, &frontage, |_| true).unwrap();
        assert_eq!(mark.lane, Lane::Gap);
        assert_eq!(mark.from, Vec2::new(36.5, 46.5));
        assert_eq!(mark.to, Vec2::new(39.5, 46.5));
        let gap = [lot(37, 43, 3, 3), lot(37, 49, 2, 2)];
        assert!(find(home, &gap, |_| true).is_none());
        assert!(find(home, &frontage, |p| p.x != 35).is_none());
    }

    #[test]
    fn a_dead_end_gate_or_staggered_corners_do_not_count_as_opposing_walls() {
        let home = Site::new(IVec2::new(7, 7), IVec2::splat(2));
        let mut walls = [lot(5, 7, 2, 2), lot(9, 7, 2, 2), lot(7, 5, 2, 2)];
        assert!(find(home, &walls, |_| true).is_none());
        assert!(find(home, &walls[..2], |_| true).is_some());
        walls[1].wall = false;
        assert!(find(home, &walls[..2], |_| true).is_none());
        let corners = [lot(5, 6, 2, 2), lot(9, 8, 2, 2)];
        assert!(find(home, &corners, |_| true).is_none());
    }
}
