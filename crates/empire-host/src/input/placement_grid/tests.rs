use super::*;
use crate::{
    EngineRunner, blackwood,
    input::{
        frame::BattlefieldContext,
        placement::{BuildRequest, Placement},
    },
    runner::{SimRunner, WorldView},
    skeleton_match::{PACKAGED_CATALOG, SkeletonMatch, opening_with_ruleset},
};
use empire_contracts::generated::{
    AgeId, MapEntityPlacement, RevealMode, RulesetId, StartingResourcesMode,
};
use empire_sim::engine::Engine;
use glam::Vec3;
use std::sync::Arc;

fn terrace(skeleton: bool) -> (EngineRunner, WorldView) {
    let (registry, mut config) = opening_with_ruleset(
        blackwood::TEST_REGISTRY,
        PACKAGED_CATALOG,
        &SkeletonMatch::default(),
        Some(RulesetId::DesktopV1),
    )
    .unwrap();
    config.starting_age = Some(AgeId::Feudal);
    config.starting_resources_mode = Some(StartingResourcesMode::High);
    config.reveal_mode = Some(RevealMode::Visible);
    config.players[0].civ_id = "aegis_kingdom".into();
    let map = &mut config.map;
    if !skeleton {
        map.id = "authored_terrace".into();
    }
    map.terrain.fill(TerrainType::Grass);
    map.elevation.fill(3);
    map.territory = None;
    map.bridges = None;
    map.player_starts.clear();
    // Two flat beds; only the northern one reaches a two-level drop.
    let width = map.width as usize;
    for y in [18, 19, 21, 22] {
        map.terrain[y * width + 23..=y * width + 28].fill(TerrainType::Rock);
    }
    map.elevation[18 * width + 29] = 1;
    map.placements = [
        ("town_center", 0, 18, 18),
        ("town_center", 1, 38, 18),
        ("farm", 0, 23, 24),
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
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.install_gameplay_systems();
    let mut runner = EngineRunner::new(engine, 0);
    runner.tick(&[]);
    let mut view = WorldView {
        tick: runner.engine().world().tick,
        ..WorldView::default()
    };
    runner.write_view(&mut view);
    (runner, view)
}

fn house(view: &WorldView, x: i32, y: i32) -> Option<BuildIssue> {
    let ctx = BattlefieldContext::default();
    let frame = Frame::new(view, &ctx);
    let mut p = Placement::default();
    p.start(BuildRequest::Construct("house".into()));
    let point = Vec3::new(x as f32 + 1., 0., y as f32 + 1.);
    p.update(&frame, Some(point), true);
    assert_eq!(p.preview[0].site.tile, IVec2::new(x, y));
    let issue = p.preview[0].issue;
    assert_eq!(p.commit(&frame, &[], true).is_empty(), issue.is_some());
    issue
}

#[test]
fn a_walkable_farm_still_reserves_its_last_column() {
    let (runner, view) = terrace(true);
    // The navigation test is not enough. BuildingTiles owns all three columns.
    let nav = &runner.engine().world().nav;
    assert!(nav.can_place_building(25, 24, 2, 2, None));
    assert_eq!(house(&view, 25, 24), Some(BuildIssue::Blocked));
    assert_eq!(house(&view, 26, 24), None);
}

#[test]
fn a_level_shelf_is_a_cliff_only_when_the_drop_is_known() {
    let (runner, mut view) = terrace(true);
    let nav = &runner.engine().world().nav;
    assert!(!nav.can_place_building(23, 18, 2, 2, None));
    assert!(nav.can_place_building(23, 21, 2, 2, None));
    assert_eq!(house(&view, 23, 21), None);
    assert_eq!(house(&view, 23, 18), Some(BuildIssue::Cliff));
    // Keep the map and the footprint unchanged. Only the far lip disappears.
    for (known, expected) in [(0, None), (1, Some(BuildIssue::Cliff))] {
        let seat = Arc::make_mut(view.player_view.as_mut().unwrap());
        let mut fog = seat.fog.to_vec();
        fog[18 * seat.map_width as usize + 29] = known;
        seat.fog = fog.into();
        assert_eq!(house(&view, 23, 18), expected);
    }
    let (runner, view) = terrace(false);
    assert!(
        runner
            .engine()
            .world()
            .nav
            .can_place_building(23, 18, 2, 2, None)
    );
    assert_eq!(house(&view, 23, 18), None);
}
