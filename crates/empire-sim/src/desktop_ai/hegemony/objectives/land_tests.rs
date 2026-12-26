use super::{PlayerView, Vec2i, land_near, nearby_blockers};
use empire_contracts::map::MapEntityPlacement;

// Reference the full observation, without the survey index or a clipped plot.
fn reserved(view: &PlayerView, x: i32, y: i32, tx: i32, ty: i32) -> bool {
    view.visible_entities().any(|actor| {
        if actor.hp <= 0
            || (actor.x.div_euclid(1000) - x).abs() > 6
            || (actor.y.div_euclid(1000) - y).abs() > 6
        {
            return false;
        }
        let Some(def) = view.resolved_defs.get(&actor.def_id) else {
            return false;
        };
        let f = &def.footprint;
        let w = actor.footprint_tiles_x.or(f.tiles_x).unwrap_or(1);
        let h = actor.footprint_tiles_y.or(f.tiles_y).unwrap_or(1);
        let left = (actor.x - 500 * w).div_euclid(1000);
        let top = (actor.y - 500 * h).div_euclid(1000);
        f.blocks_movement && (left..left + w).contains(&tx) && (top..top + h).contains(&ty)
    })
}

#[test]
fn local_window_matches_the_full_survey_at_edges_and_across_the_plot_cull() {
    let mut engine = super::super::objective_tests::district_scene();
    let w = engine.world_mut();
    for (tile_x, tile_y) in [(0, 0), (6, 9), (11, 8), (23, 23)] {
        w.spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: "pine_tree".into(),
                owner_id: -1,
                tile_x,
                tile_y,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .unwrap();
    }
    w.update_fog();
    let mut full = w.player_view(0).unwrap();
    let mut indexed = w.player_view_with_ratings(0, &w.power_ratings()).unwrap();
    assert!(indexed.surveyed_cells()(6, 9));
    // A long covered plot reaches (8,12), but only markers at most six
    // tiles from its centre reserve it. This is not the walking survey.
    for view in [&mut full, &mut indexed] {
        let lot = view
            .own_entities
            .iter_mut()
            .find(|a| a.def_id == "militia")
            .unwrap();
        lot.def_id = "house".into();
        lot.x = 15_500;
        lot.y = 12_500;
        lot.footprint_tiles_x = Some(15);
        lot.footprint_tiles_y = Some(3);
        lot.open_passage = true;
    }
    assert!(!reserved(&full, 8, 12, 8, 12));
    assert!(reserved(&full, 9, 12, 8, 12));
    for (x, y) in [
        (-1, 0),
        (0, 0),
        (6, 9),
        (8, 12),
        (9, 12),
        (11, 8),
        (23, 23),
        (24, 24),
    ] {
        let occupied = nearby_blockers(&indexed, x, y);
        for ty in (y - 4).max(0)..=(y + 4).min(full.map_height - 1) {
            for tx in (x - 4).max(0)..=(x + 4).min(full.map_width - 1) {
                assert_eq!(
                    occupied(tx, ty),
                    reserved(&full, x, y, tx, ty),
                    "({x},{y}) -> ({tx},{ty})"
                );
            }
        }
        let at = Vec2i {
            x: x * 1000 + 75,
            y: y * 1000 + 910,
        };
        for guard in [false, true] {
            assert_eq!(
                land_near(&indexed, &at, guard),
                land_near(&full, &at, guard)
            );
        }
    }
}
