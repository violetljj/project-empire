use super::*;
use crate::{
    EngineRunner, blackwood,
    input::{BuildPreview, placement::Site},
    runner::SimRunner,
    skeleton_match::{PACKAGED_CATALOG, SkeletonMatch, opening_with_ruleset},
};
use empire_contracts::generated::{
    MapDocument, MapEntityPlacement, RevealMode, RulesetId, SimCommand, TerrainType,
};
use empire_sim::engine::Engine;
use glam::IVec2;
use std::sync::Arc;

mod frontier;

fn engine() -> Engine {
    engine_with(|_| {})
}

fn engine_with(setup: impl FnOnce(&mut MapDocument)) -> Engine {
    let (registry, mut config) = opening_with_ruleset(
        blackwood::TEST_REGISTRY,
        PACKAGED_CATALOG,
        &SkeletonMatch::default(),
        Some(RulesetId::DesktopV1),
    )
    .unwrap();
    config.reveal_mode = Some(RevealMode::Visible);
    config.players[0].civ_id = "aegis_kingdom".into();
    let map = &mut config.map;
    map.terrain.fill(TerrainType::Grass);
    map.elevation.fill(0);
    map.territory = None;
    map.bridges = None;
    map.player_starts.clear();
    map.placements = [
        ("town_center", 0, 8, 4),
        ("town_center", 1, 43, 53),
        ("knight", 0, 15, 17),
        ("knight", 1, 50, 51),
        ("house", 0, 20, 18),
        ("house", 0, 18, 20),
        ("house", 0, 22, 20),
    ]
    .map(|(def_id, owner_id, tile_x, tile_y)| MapEntityPlacement {
        def_id: def_id.into(),
        owner_id,
        tile_x,
        tile_y,
        facing_milli_deg: 0,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    })
    .into();
    setup(map);
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.install_gameplay_systems();
    engine.step(&[]);
    engine
}

fn sample(engine: Engine) -> WorldView {
    let runner = EngineRunner::new(engine, 0);
    let mut frame = WorldView {
        tick: runner.engine().world().tick,
        ..Default::default()
    };
    runner.write_view(&mut frame);
    frame
}

fn site(x: i32, y: i32, width: i32, height: i32) -> BuildPreview {
    BuildPreview {
        site: Site::new(IVec2::new(x, y), IVec2::new(width, height)),
        issue: None,
    }
}

#[test]
fn risk_is_local_to_the_new_plot_and_uses_the_rotated_passage() {
    let frame = sample(engine());
    let risk = |site| plot_access(&frame, "house", &[site]).unwrap();
    assert!(!risk(site(20, 22, 2, 2)).blocked.is_empty());
    assert!(!risk(site(19, 22, 2, 2)).narrow.is_empty());
    assert_eq!(risk(site(25, 28, 2, 2)), PlotAccess::default());
    assert!(plot_access(&frame, "farm", &[site(20, 22, 3, 3)]).is_none());
    for plan in [site(27, 24, 4, 3), site(27, 24, 3, 4)] {
        let advice = plot_access(&frame, "market", &[plan]).unwrap();
        assert!(advice.arcade && advice.blocked.is_empty());
    }
    let closed = plot_access(&frame, "market", &[site(19, 15, 4, 3)]).unwrap();
    assert!(closed.arcade && !closed.blocked.is_empty());
}

#[test]
fn wall_in_fog_is_neither_a_live_warning_nor_an_alternative() {
    let mut frame = sample(engine());
    let at = Vec2::new(20.5, 18.5);
    let own = frame
        .player_view
        .as_ref()
        .unwrap()
        .own_entities
        .iter()
        .find(|e| e.def_id == "knight")
        .unwrap()
        .id;
    let known = KnownGround::new(&frame).unwrap().for_selection(&[own]);
    assert_eq!(known.access(at, 0.26), Access::Blocked);
    let (a, b) = (at - 4. * Vec2::X, at + 4. * Vec2::X);
    assert!(known.crosses_visible_obstacle(a, b));
    assert!(known.crosses_visible_obstacle(b, a));
    assert!(!known.crosses_visible_obstacle(a - 2. * Vec2::Y, b - 2. * Vec2::Y));
    assert!(!known.crosses_visible_obstacle(a, Vec2::NAN));
    let near = known.alternative(at, 0.26).unwrap();
    assert!(near.distance(at) <= 1.);
    assert_eq!(known.access(near, 0.26), Access::Clear);
    let seat = Arc::make_mut(frame.player_view.as_mut().unwrap());
    seat.fog = vec![1; seat.fog.len()].into();
    let fog = KnownGround::new(&frame).unwrap();
    assert!(!fog.crosses_visible_obstacle(a, b));
    assert_eq!(fog.access(at, 0.26), Access::Unknown);
    assert_eq!(fog.alternative(at, 0.26), None);
    let hidden = plot_access(&frame, "house", &[site(20, 22, 2, 2)]).unwrap();
    assert!(hidden.blocked.is_empty() && hidden.narrow.is_empty());
}

#[test]
fn clear_courtyard_counts_as_closed_only_while_every_exit_is_known() {
    let mut frame = sample(engine_with(|map| {
        for i in 25..=31 {
            for (x, y) in [(25, i), (31, i), (i, 25), (i, 31)] {
                map.terrain[(x + y * map.width) as usize] = TerrainType::DeepWater;
            }
        }
    }));
    let goal = Vec2::new(28.5, 28.5);
    let outside = [(3, Vec2::new(15.5, 17.5))];
    let known = KnownGround::new(&frame).unwrap();
    assert_eq!(known.access(goal, 0.), Access::Clear);
    assert!(known.sealed_goal(goal, &outside));
    assert!(!known.sealed_goal(goal, &[(4, Vec2::new(27.5, 28.5))]));
    let seat = Arc::make_mut(frame.player_view.as_mut().unwrap());
    let mut fog = seat.fog.to_vec();
    fog[(25 + 28 * seat.map_width) as usize] = 1;
    seat.fog = fog.into();
    assert!(
        !KnownGround::new(&frame)
            .unwrap()
            .sealed_goal(goal, &outside)
    );
}

#[test]
fn queue_is_local_and_a_new_retreat_cancels_the_old_tail() {
    let mut engine = engine();
    let [us, them] = [0, 1].map(|owner| {
        engine
            .player_view(owner)
            .unwrap()
            .own_entities
            .iter()
            .find(|e| e.def_id == "knight")
            .unwrap()
            .id
    });
    let order = |id, x, queue| SimCommand::Move {
        player_id: i32::from(id != us),
        entity_ids: vec![id],
        target: Vec2i { x, y: 15_500 },
        formation: None,
        queued: Some(queue),
        line_end: None,
        facing_milli_deg: None,
    };
    engine.step(&[order(us, 23_500, false), order(them, 10_500, false)]);
    engine.step(&[order(us, 33_500, true), order(them, 11_500, true)]);
    engine.step(&[order(us, 44_500, true)]);
    let mut routes = BTreeMap::new();
    project(engine.world(), engine.player_view(0).as_ref(), &mut routes);
    assert_eq!(routes[&us].queued, 2);
    assert_eq!(routes[&us].tail, Some(Vec2::new(44.5, 15.5)));
    assert!(!routes.contains_key(&them));
    engine.step(&[order(us, 8_500, false)]);
    project(engine.world(), engine.player_view(0).as_ref(), &mut routes);
    assert!(
        routes
            .get(&us)
            .is_none_or(|r| r.queued == 0 && r.tail.is_none())
    );
    project(engine.world(), None, &mut routes);
    assert!(routes.is_empty());
}
