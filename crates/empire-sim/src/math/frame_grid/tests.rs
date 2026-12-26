use super::*;
use crate::math::SpatialHashGrid;
use crate::nav::MotionGrid;

const CELL: i32 = 4_000;

#[test]
fn selection_cannot_follow_reordering() {
    let mut grid = MotionGrid::default();
    grid.begin();
    let mut filter = FrameSelection::default();
    grid.record(8, 30, 20);
    grid.select_last(&mut filter);
    grid.record(5, 10, 30);
    grid.finish();
    assert!(
        !grid.visit_selection(20, 20, 300, Some(&filter), |_| panic!(
            "reordered selection"
        ))
    );
    assert_eq!(grid.query_radius(20, 20, 300), vec![5, 8]);
}

#[test]
fn owner_mask_tracks_sample_positions_across_changing_rosters_and_cells() {
    let mut grid = MotionGrid::default();
    for len in [1, 63, 64, 65, 147, 147, 512, 513, 17] {
        for delta in [0, 500, -500] {
            grid.begin();
            let mut filter = FrameSelection::default();
            let enemy = |i: i32| (i + delta) % 3 == 0;
            for i in 0..len {
                grid.record(i * 13, 5000 + (i % 10) * 950 + delta, 9000 + (i % 7) * 600);
                if enemy(i) {
                    grid.select_last(&mut filter);
                }
            }
            grid.finish();
            for (x, y, r) in [
                (1000, 4000, 7000),
                (8000, 12000, 3500),
                (26000, 14000, 3500),
            ] {
                let mut actual = Vec::new();
                let ok = grid.visit_selection(x, y, r, Some(&filter), |id| actual.push(id));
                assert_eq!(ok, len <= DENSE_LIMIT as i32);
                if ok {
                    let expected: Vec<_> = grid
                        .query_radius(x, y, r)
                        .into_iter()
                        .filter(|id| enemy(*id / 13))
                        .collect();
                    assert_eq!(actual, expected);
                } else {
                    assert!(actual.is_empty());
                }
            }
        }
    }
}

#[test]
fn prefix_chunks_and_runs_preserve_id_order_across_resize_and_wrap() {
    let mut grid = MotionGrid::default();
    let mut actors: Vec<_> = (0..DENSE_LIMIT as i32 + 3)
        .map(|i| (17 * i, (i * 37 % 64) * CELL, (i * 5 % 64) * CELL))
        .collect();
    let queries = [
        (-CELL, -CELL, 3 * CELL),
        (32 * CELL, 32 * CELL, 32 * CELL),
        (65536 * CELL, -65536 * CELL, 2 * CELL),
        (63 * CELL, 63 * CELL, CELL),
    ];
    for len in [63, 64, 65, 131, DENSE_LIMIT, DENSE_LIMIT + 1, 128, 0, 71] {
        check(&mut grid, &actors[..len], &queries);
    }
    actors[69].1 = -CELL;
    check(&mut grid, &actors[..71], &queries);
    actors[69].1 = 0;
    check(&mut grid, &actors[..71], &queries);
}

#[test]
fn ordered_crossings_and_late_edits_match_fresh_spatial_queries() {
    let mut grid = MotionGrid::default();
    let mut actors: Vec<_> = (0..132).map(|i| (3 * i, 2 * CELL - 1, CELL - 1)).collect();
    let queries = [
        (0, 0, CELL),
        (2 * CELL, CELL, 0),
        (63 * CELL, 63 * CELL, 2 * CELL),
        (-CELL, 0, CELL),
    ];
    check(&mut grid, &actors, &queries);
    for row in [0, 63, 64, 127, 128, 131] {
        actors[row].1 += 1;
        actors[row].2 += 1;
    }
    check(&mut grid, &actors, &queries);
    assert!(!grid.needs_rebuild);
    // A later row can still invalidate earlier in-place flips.
    actors[0].1 = 63 * CELL;
    actors[0].2 = 63 * CELL;
    actors[130].1 = -1;
    check(&mut grid, &actors, &queries);
    actors[130].1 = 0;
    check(&mut grid, &actors, &queries);
    actors[0].1 = 0;
    actors[0].2 = 0;
    actors.swap(128, 129);
    check(&mut grid, &actors, &queries);
    actors.swap(128, 129);
    actors[63].1 += CELL;
    check(&mut grid, &actors[..125], &queries);
}

#[test]
fn eyes_follow_mid_frame_death_release_and_relocation() {
    let mut eyes = FrameGrid::<3500>::default();
    let mut reference = SpatialHashGrid::new(3500);
    eyes.begin();
    for (id, x) in [(5, 1000), (9, -1), (15, 3500)] {
        eyes.record(id, x, 0);
        reference.insert_or_update(id, x, 0);
    }
    eyes.finish();
    for id in [5, 19, 5] {
        eyes.remove(id);
        reference.remove(id);
        assert_eq!(
            eyes.query_radius(0, 0, 7000),
            reference.query_radius(0, 0, 7000)
        );
    }
    for (id, x) in [(2, 9000), (9, 7000), (4, -4), (15, 300_000), (9, 7000)] {
        eyes.insert_or_update(id, x, 0);
        reference.insert_or_update(id, x, 0);
        for center in [-1, 1, 8500, 300_000] {
            assert_eq!(
                eyes.query_radius(center, 0, 3500),
                reference.query_radius(center, 0, 3500)
            );
        }
    }
    eyes.begin();
    eyes.finish();
    assert!(eyes.query_radius(0, 0, 3500).is_empty());
}

type Sample = (i32, i32, i32);

fn check(grid: &mut MotionGrid, roster: &[Sample], queries: &[Sample]) {
    let mut reference = SpatialHashGrid::default();
    grid.begin();
    for &(id, x, y) in roster {
        reference.insert_or_update(id, x, y);
        grid.record(id, x, y);
    }
    grid.finish();
    let mut scratch = vec![12345];
    for &(x, y, r) in queries {
        let expected = reference.query_radius(x, y, r);
        grid.query_radius_into(x, y, r, &mut scratch);
        assert_eq!(scratch, expected, "{x},{y} r={r}");
        assert_eq!(grid.query_radius(x, y, r), expected);
        let mut direct = Vec::new();
        grid.visit_radius(x, y, r, &mut scratch, |id| direct.push(id));
        assert_eq!(direct, expected);
    }
}

#[test]
fn small_wildlife_cells_include_every_nearby_unit_in_id_order() {
    let mut grid = FrameGrid::<2048>::default();
    let mut scratch = Vec::new();
    let mut points: Vec<i32> = (0..256).map(|i| i * 1024).collect();
    for edge in [126, 128, 256, 258, 12] {
        points[65] = 1024 * edge;
        grid.begin();
        for (i, &x) in points.iter().enumerate() {
            grid.record(i as i32, x, 2047);
        }
        grid.finish();
        for x in [0, 127 * 1024, 129 * 1024, 260_000] {
            let mut actual = Vec::new();
            grid.visit_radius(x, 2048, 3072, &mut scratch, |id| {
                if (points[id as usize] - x).abs() <= 3072 {
                    actual.push(id);
                }
            });
            let expected = points
                .iter()
                .enumerate()
                .filter_map(|(i, &p)| ((p - x).abs() <= 3072).then_some(i as i32))
                .collect::<Vec<_>>();
            assert_eq!(actual, expected);
        }
    }
}

#[test]
fn births_deaths_cell_changes_sparse_and_unordered_ids() {
    let mut grid = MotionGrid::default();
    let queries = [
        (0, 0, 0),
        (4_000, 0, 0),
        (4_000, 4_000, 4_000),
        (0, 0, 9_000),
    ];
    let mut roster = [(-5, 4_000, 5), (13, 4_001, 6), (i32::MAX, 3_999, 9)];
    check(&mut grid, &[], &queries);
    check(&mut grid, &roster, &queries);
    roster[1].1 += 20; // Same cell.
    check(&mut grid, &roster, &queries);
    roster[2].1 += 1; // Crossing into an occupied cell.
    check(&mut grid, &roster, &queries);
    check(&mut grid, &roster[..2], &queries);
    check(
        &mut grid,
        &[(99, 1, 2), (1, 4_500, 7), (-3, 0, 0), (99, 4_001, 0)],
        &queries,
    );
    check(&mut grid, &[], &queries);
}

#[test]
fn wrapped_16_bit_cells_and_wide_query_arithmetic() {
    let wrap = 65_536 * CELL;
    let edge = SIDE as i32 * CELL;
    let roster = [
        (90, -1, -CELL),
        (41, wrap - 1, wrap - CELL),
        (3, -wrap, 1),
        (1, 0, 0),
        (4, edge - 1, edge),
        (5, edge, edge - 1),
        (11, edge - 1, edge - 1),
        (6, i32::MAX, i32::MIN),
        (2, i32::MIN, i32::MAX),
    ];
    let queries = [
        (-1, -1, 0),
        (0, 0, 1),
        (wrap, wrap, CELL),
        (-wrap, 0, CELL + 1),
        (edge, edge, 1),
        (i32::MAX, i32::MIN, CELL),
        (i32::MIN, i32::MAX, CELL),
    ];
    let mut grid = MotionGrid::default();
    check(&mut grid, &roster, &queries);
    check(&mut grid, &roster[2..], &queries);
}
