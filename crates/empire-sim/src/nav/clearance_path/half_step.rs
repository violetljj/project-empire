//! Exact half-tile A* edges. Each endpoint is a tile centre, face midpoint,
//! or corner. A disc of radius <= 500 touches only the tiles incident to
//! that point. The sole extra tile a diagonal can clip lies across the
//! outside corner between perpendicular face midpoints, at 500 / sqrt(2).
use super::{HALF_TILE, NavGrid, TravelProfile, clear_sweep, lattice_point};
use crate::nav::AIR;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Edge {
    Clear,
    Blocked,
    BlockedNode,
}

/// The source was already proved clear when admitted to the frontier.
pub(super) fn edge(
    nav: &NavGrid,
    p: TravelProfile<'_>,
    (x, y): (i32, i32),
    (nx, ny): (i32, i32),
    admitted: bool,
) -> Edge {
    let a = lattice_point(x, y);
    let b = lattice_point(nx, ny);
    if !(1..=HALF_TILE).contains(&p.radius)
        || nav.has_bridge_railings()
            && p.mask & AIR == 0
            && nav.segment_touches_bridge_railing(&a, &b)
    {
        return if clear_sweep(nav, &a, &b, p) {
            Edge::Clear
        } else {
            Edge::Blocked
        };
    }
    let walk = |u, v| nav.is_walkable(u, v, p.mask, p.team, p.excluded_tiles);
    if !admitted {
        // Arithmetic shifts keep the outside half of a map-edge node at -1.
        let (left, right) = ((nx - 1) >> 1, nx >> 1);
        let (top, bottom) = ((ny - 1) >> 1, ny >> 1);
        if (p.excluded_tiles.is_some() || !nav.plain_quad(left, top, right, bottom, p.mask))
            && (!walk(left, top)
                || left != right && !walk(right, top)
                || top != bottom && (!walk(left, bottom) || left != right && !walk(right, bottom)))
        {
            return Edge::BlockedNode;
        }
    }
    if 2 * p.radius * p.radius > HALF_TILE * HALF_TILE && x != nx && y != ny && (x ^ y) & 1 != 0 {
        let outside = |a, b| {
            if a & 1 == 0 {
                (a + a - b) >> 1
            } else {
                (b + b - a) >> 1
            }
        };
        if !walk(outside(x, nx), outside(y, ny)) {
            return Edge::Blocked;
        }
    }
    Edge::Clear
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::nav::{LAND, WATER};
    use empire_contracts::map::{MapDocument, TerrainType};
    use std::collections::BTreeSet;

    #[test]
    fn every_direction_matches_the_swept_disc_including_corner_tangencies_and_gates() {
        let scene: serde_json::Value =
            serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
        let mut map: MapDocument = serde_json::from_value(scene["config"]["map"].clone()).unwrap();
        map.terrain.fill(TerrainType::Grass);
        map.elevation.fill(0);
        map.territory = None;
        map.bridges = None;
        let mut nav = NavGrid::new(&map);
        nav.stamp_obstacle(1, 1, 1, 1, 1, None);
        nav.stamp_obstacle(4, 3, 1, 2, 1, Some(2));
        nav.stamp_obstacle(2, 6, 3, 1, 1, None);
        let excluded = BTreeSet::from([nav.index(2, 3), nav.index(3, 4)]);
        for (mask, team, blocked) in [
            (LAND, Some(2), None),
            (LAND, Some(1), Some(&excluded)),
            (AIR, None, None),
            (WATER, None, None),
        ] {
            for radius in [0, 1, 280, 353, 354, 440, 499, 500, 501] {
                let p = TravelProfile {
                    mask,
                    team,
                    radius,
                    excluded_tiles: blocked,
                };
                for y in 0..=14 {
                    for x in 0..=14 {
                        let a = lattice_point(x, y);
                        if !clear_sweep(&nav, &a, &a, p) {
                            continue;
                        }
                        for (dx, dy, _) in super::super::MOVES {
                            let (u, v) = (x + dx, y + dy);
                            if u < 0 || v < 0 {
                                continue;
                            }
                            let b = lattice_point(u, v);
                            let expected = clear_sweep(&nav, &a, &b, p);
                            let valid_node = clear_sweep(&nav, &b, &b, p);
                            for admitted in [false, true]
                                .into_iter()
                                .filter(|&known| !known || valid_node)
                            {
                                let result = edge(&nav, p, (x, y), (u, v), admitted);
                                assert_eq!(
                                    expected,
                                    result == Edge::Clear,
                                    "{x} {y} to {u} {v}, r={radius}"
                                );
                                assert!(result != Edge::BlockedNode || !valid_node);
                            }
                        }
                    }
                }
            }
        }
    }
}
