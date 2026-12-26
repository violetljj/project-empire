use super::*;
use crate::nav::{
    LAND, NavGrid, TravelProfile,
    parked::{Disc, ParkedPath},
};
use empire_contracts::map::{MapDocument, TerrainType};

fn plain() -> NavGrid {
    let fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../../economy/fixtures/settlement.json")).unwrap();
    let mut map: MapDocument = serde_json::from_value(fixture["config"]["map"].clone()).unwrap();
    map.terrain.fill(TerrainType::Grass);
    map.elevation.fill(0);
    map.bridges = None;
    map.territory = None;
    NavGrid::new(&map)
}

fn disc(x: i32, y: i32, radius: i32, start: &Vec2i) -> Disc {
    let radius_sq = i64::from(radius).pow(2);
    Disc {
        id: 1,
        x,
        y,
        radius,
        radius_sq,
        reachable_sq: radius_sq.min(sq(x - start.x, y - start.y)),
    }
}

fn area<'a>(nav: &'a NavGrid, work: &'a mut ParkedPath) -> ParkedArea<'a> {
    work.index_discs(nav);
    ParkedArea {
        nav,
        profile: TravelProfile {
            mask: LAND,
            team: Some(0),
            radius: 280,
            excluded_tiles: None,
        },
        bounds: (3000, 3000, 11999, 11999),
        discs: &work.discs,
        buckets: &work.buckets,
        lattice_tile_masks: &work.lattice_tile_masks,
    }
}

#[test]
fn tangent_gate_and_a_real_opening_do_not_close_a_loop() {
    let mut nav = plain();
    nav.stamp_obstacle(7, 1, 1, 6, 1, None);
    nav.stamp_obstacle(7, 8, 1, 7, 1, None);
    let mut work = ParkedPath::default();
    let mut barrier = Barrier::default();
    let start = Vec2i { x: 4500, y: 7500 };
    let goal = Vec2i { x: 10500, y: 7500 };
    for radius in [220, 221, 0, 200, 350, 220] {
        work.discs = vec![disc(7500, 7500, radius, &start)];
        let field = area(&nav, &mut work);
        barrier.reset();
        assert_eq!(barrier.sealed(&field, &start, &goal), radius > 220);
        barrier.reset();
        assert!(!barrier.sealed(&field, &start, &Vec2i { x: 5500, y: 9500 }));
    }
}

#[test]
fn a_wall_meeting_the_box_between_tiles_does_not_close_a_tangent_lane() {
    let nav = plain();
    let mut work = ParkedPath::default();
    let mut barrier = Barrier::default();
    for vertical in [false, true] {
        let transform = |x, y| {
            if vertical {
                Vec2i { x, y }
            } else {
                Vec2i { x: y, y: x }
            }
        };
        let start = transform(5800, 7200);
        let goal = transform(8700, 7300);
        for radius in [501, 500, 499] {
            work.discs = (0..4)
                .map(|i| {
                    let c = transform(7300, 5980 + i * 900);
                    disc(c.x, c.y, radius, &start)
                })
                .collect();
            let mut field = area(&nav, &mut work);
            field.bounds = (5480, 5480, 9180, 9180);
            barrier.reset();
            assert_eq!(barrier.sealed(&field, &start, &goal), radius > 500);
            barrier.reset();
            assert!(!barrier.sealed(&field, &start, &transform(6300, 7760)));
        }
    }
}

#[test]
fn overlapping_discs_are_a_barrier_but_initial_escape_and_tangencies_are_not() {
    let nav = plain();
    let mut work = ParkedPath::default();
    let start = Vec2i { x: 7500, y: 7500 };
    let goal = Vec2i { x: 10500, y: 7500 };
    let ring = [(6500, 7500), (7500, 6500), (8500, 7500), (7500, 8500)];
    for radius in [707, 708, 800] {
        work.discs = ring.map(|(x, y)| disc(x, y, radius, &start)).into();
        assert_eq!(
            Barrier::default().sealed(&area(&nav, &mut work), &start, &goal),
            radius > 707
        );
        work.discs.reverse();
        assert_eq!(
            Barrier::default().sealed(&area(&nav, &mut work), &start, &goal),
            radius > 707
        );
    }
    let at = Vec2i { x: 8500, y: 7500 };
    work.discs = ring.map(|(x, y)| disc(x, y, 800, &at)).into();
    let field = area(&nav, &mut work);
    assert!(field.clear(&at, &goal));
    assert!(!Barrier::default().sealed(&field, &at, &goal));
}

// Independent explicit graph search. No pocket tests, priority order or
// visit budget. Try all legal directed edges, including escape from overlap.
fn reachable(field: &ParkedArea<'_>, start: &Vec2i, goal: &Vec2i, step: i32) -> bool {
    use crate::nav::parked::edges::TerrainEdge;
    let (l, t, r, b) = field.bounds;
    let mut stack = vec![goal.clone()];
    let mut seen = std::collections::BTreeSet::from([(goal.x, goal.y)]);
    while let Some(parent) = stack.pop() {
        if (parent.x - start.x).abs().max((parent.y - start.y).abs()) <= step * 3
            && field.clear(start, &parent)
        {
            return true;
        }
        let near = field.neighborhood(&parent, step);
        for x in [parent.x - step, parent.x, parent.x + step] {
            for y in [parent.y - step, parent.y, parent.y + step] {
                if !(l..=r).contains(&x) || !(t..=b).contains(&y) || seen.contains(&(x, y)) {
                    continue;
                }
                let next = Vec2i { x, y };
                if field.lattice_edge(&next, &parent, &near) == TerrainEdge::Clear {
                    seen.insert((x, y));
                    stack.push(next);
                }
            }
        }
    }
    false
}

#[test]
fn fine_window_matches_a_full_edge_walk_through_a_one_tile_gate() {
    use crate::nav::parked::{Extent, lattice::rims};
    let mut nav = plain();
    nav.stamp_obstacle(7, 1, 1, 6, 1, None);
    nav.stamp_obstacle(7, 8, 1, 6, 1, None);
    let mut work = ParkedPath::default();
    let mut field = area(&nav, &mut work);
    field.bounds = (6000, 6000, 9199, 8999);
    let mut stack = Vec::new();
    // y=7480 puts two lattice rows on opposite sides of the narrowest
    // point. y=7500 has a sample exactly on its centre line.
    for (radius, y, open) in [
        (480, 7480, true),
        (495, 7480, false),
        (495, 7500, true),
        (501, 7500, false),
    ] {
        field.profile.radius = radius;
        let start = Vec2i { x: 6440, y };
        let goal = Vec2i { x: 8720, y };
        let mut touched = Extent::new(&start, &goal);
        let sealed = rims::sealed(
            &field,
            (11, 37),
            (80, 75),
            start.clone(),
            &goal,
            &mut stack,
            &mut touched,
        );
        assert_eq!(reachable(&field, &start, &goal, 40), open);
        assert_eq!(sealed, !open);
    }
}

#[test]
fn certificates_do_not_discard_any_legal_route_through_staggered_crowds() {
    let mut nav = plain();
    nav.stamp_obstacle(7, 1, 1, 5, 1, None);
    nav.stamp_obstacle(7, 9, 1, 6, 1, None);
    let mut work = ParkedPath::default();
    let mut proved = 0;
    for seed in 0..48 {
        let start = Vec2i {
            x: 5960,
            y: 7140 + seed * 13,
        };
        let goal = Vec2i {
            x: 9240,
            y: 7760 - seed * 7,
        };
        let radius = 320 + (seed * 61) % 449;
        work.discs = (0..4)
            .map(|i| {
                disc(
                    7390 + (seed * 137 + i * 787) % 440,
                    6000 + i * 945 + (seed * 93 + i * 337) % 244,
                    radius,
                    &start,
                )
            })
            .collect();
        let mut field = area(&nav, &mut work);
        field.bounds = (5500, 5240, 9730, 9790);
        if Barrier::default().sealed(&field, &start, &goal) {
            proved += 1;
            assert!(!reachable(&field, &start, &goal, 160), "seed {seed}");
            if seed % 8 == 0 {
                assert!(!reachable(&field, &start, &goal, 40), "seed {seed}");
            }
        }
    }
    assert!(proved > 5 && proved < 48);
}
