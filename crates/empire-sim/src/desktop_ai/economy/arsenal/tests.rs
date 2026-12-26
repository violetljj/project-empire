use super::*;

#[test]
fn bounded_street_queue_preserves_probe_order_in_pockets_and_bends() {
    use std::cell::RefCell;
    fn original(start: Cell, open: impl Fn(Cell) -> bool) -> bool {
        if !open(start) {
            return false;
        }
        let mut queue = VecDeque::from([start]);
        let mut visited = BTreeSet::from([start]);
        while let Some((x, y)) = queue.pop_front() {
            for (dx, dy) in SIDES {
                let next = (x + dx, y + dy);
                if !visited.insert(next) || !open(next) {
                    continue;
                }
                if (next.0 - start.0).abs().max((next.1 - start.1).abs()) >= 3 {
                    return true;
                }
                queue.push_back(next);
            }
        }
        false
    }
    let start = (4, 7);
    for k in 0..=128 {
        let trace = RefCell::new(Vec::new());
        let open = |p: Cell| {
            trace.borrow_mut().push(p);
            let (x, y) = (p.0 - start.0, p.1 - start.1);
            match k {
                0 => x.abs().max(y.abs()) < 3, // Visit the entire 5x5 interior.
                _ => (x * 7 + y * k + x * y).rem_euclid(13) < k % 14,
            }
        };
        let expected = original(start, open);
        let probes = trace.take();
        assert_eq!(exit_reaches_street(start, open), expected);
        assert_eq!(trace.take(), probes);
    }
}

#[test]
fn known_forest_cells_match_full_obstacles_for_muster_doors() {
    use crate::desktop_ai::economy::signature_tests::{opening_with_rival, place_for};
    let mut engine = opening_with_rival("chain", false);
    for i in 0..32 {
        place_for(&mut engine, "oak_tree", -1, 2 + i % 16, 5 + i / 16);
    }
    engine.world_mut().update_fog();
    let w = engine.world();
    let mut full = w.player_view(0).unwrap();
    let mut indexed = w.player_view_with_ratings(0, &w.power_ratings()).unwrap();
    assert!(indexed.surveyed_cells()(3, 5));
    for inward in [false, true] {
        full.inward_muster = inward;
        indexed.inward_muster = inward;
        for x in 0..20 {
            for y in 1..8 {
                let plot = Plot::new(x, y, &full.resolved_defs["barracks"]);
                assert!(
                    muster_exit(&full, plot, None, None) == muster_exit(&indexed, plot, None, None)
                );
            }
        }
    }
}

#[test]
fn an_enemy_settlement_is_not_a_work_site_for_a_lone_scout() {
    use crate::desktop_ai::economy::{
        signature_tests::{opening_with_rival, place_for},
        town,
    };
    use empire_contracts::generated::DiplomaticStance;
    let mut engine = opening_with_rival("chain", true);
    let rules = crate::mechanics::civilization_mechanics(engine.world(), 0).unwrap();
    let foundry = &rules.chain.unwrap().foundry_def_id;
    engine
        .world_mut()
        .players
        .get_mut(&0)
        .unwrap()
        .diplomacy
        .insert(1, DiplomaticStance::Enemy);
    place_for(&mut engine, "gold_mine", -1, 22, 22);
    place_for(&mut engine, "scout_cavalry", 0, 17, 18);
    let outpost = place_for(&mut engine, "house", 1, 15, 20);
    let plan = |view: &PlayerView| {
        let sites = Sites::observe(view, view.desktop_city.as_ref().unwrap());
        project(&sites, town(view).unwrap())
    };
    let inspect = |engine: &mut crate::engine::Engine| {
        engine.world_mut().update_fog();
        let mut view = engine.world().desktop_player_view(0).unwrap();
        view.resources.wood = 500;
        view.resources.stone = 500;
        view
    };
    let mut view = inspect(&mut engine);
    assert!(view.visible_enemies.iter().any(|e| e.id == outpost));
    assert!(plan(&view).is_none());
    // If the outpost isn't disclosed, nobody can plan around it.
    view.visible_enemies.retain(|e| e.id != outpost);
    assert!(
        matches!(plan(&view), Some(SimCommand::Build { building_def_id, .. }) if &building_def_id == foundry)
    );
    // The same mine becomes serviceable as our own town expands.
    place_for(&mut engine, "mining_camp", 0, 18, 16);
    assert!(
        matches!(plan(&inspect(&mut engine)), Some(SimCommand::Build { building_def_id, .. }) if &building_def_id == foundry)
    );
}

#[test]
fn an_enclosed_apron_is_not_a_street_but_a_bend_can_serve_it() {
    let yard = Yard::project_producer((96, 96), (73500, 79500), None, (72, 78), (3, 3));
    assert_eq!(yard.apron(0, 0), (73, 77));
    let lot = |(x, y)| (73..=74).contains(&x) && (76..=77).contains(&y);
    assert!(!roomy(yard, lot));
    assert!(roomy(yard, |p| lot(p) || (p.1 == 77 && p.0 > 74)));
    assert!(!roomy(yard, |(_, y)| y == 77));
}
#[test]
fn muster_point_rejects_a_three_tile_cul_de_sac_but_accepts_a_connected_street() {
    let pocket = [(0, 0), (1, 0), (0, 1)];
    assert!(!exit_reaches_street((0, 0), |p| pocket.contains(&p)));
    assert!(exit_reaches_street((0, 0), |p| pocket.contains(&p) || p.1 == 1));
}

#[test]
fn track_joins_a_side_but_not_a_diagonal_or_overlapping_plot() {
    let forge = Plot {
        x: 6,
        y: 3,
        width: 3,
        height: 2,
    };
    let tile = |x, y| Plot {
        x,
        y,
        width: 1,
        height: 1,
    };
    assert_eq!(gap(forge, tile(5, 4)), 1);
    assert_eq!(gap(forge, tile(5, 5)), 2);
    assert_eq!(gap(forge, tile(7, 4)), 0);
}
