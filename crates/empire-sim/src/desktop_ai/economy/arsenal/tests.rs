use super::*;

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
