use super::*;
use crate::{
    EngineRunner, blackwood,
    input::frame::BattlefieldContext,
    runner::{SimRunner, WorldView},
    skeleton_match::{PACKAGED_CATALOG, SkeletonMatch, opening_with_ruleset},
};
use empire_contracts::generated::{
    AgeId, MapEntityPlacement, RevealMode, RulesetId, StartingResourcesMode, TerrainType,
};
use empire_sim::engine::Engine;
use std::sync::Arc;

fn clear_town() -> (EngineRunner, WorldView) {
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
    config.map.terrain.fill(TerrainType::Grass);
    config.map.elevation.fill(0);
    config.map.territory = None;
    config.map.bridges = None;
    config.map.player_starts.clear();
    // A rival's visible town centre covers the extra column; ours does not.
    config.map.placements = [(0, 18), (1, 38)]
        .map(|(owner_id, tile_x)| MapEntityPlacement {
            def_id: "town_center".into(),
            owner_id,
            tile_x,
            tile_y: 18,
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

#[test]
fn repeated_courts_recheck_the_current_seats_resolved_cost() {
    let (_runner, view) = clear_town();
    let ctx = BattlefieldContext::default();
    let pointer = Some(Vec3::new(27., 0., 21.));
    for id in ["market", "barracks"] {
        let mut view = view.clone();
        let frame = Frame::new(&view, &ctx);
        let mut placement = Placement::default();
        placement.start(BuildRequest::Construct(id.into()));
        assert!(placement.rotate(&frame));
        placement.update(&frame, pointer, true);
        assert_eq!(placement.commit(&frame, &[], true).len(), 1);
        let seat = Arc::make_mut(view.player_view.as_mut().unwrap());
        let wood = seat.resolved_defs[id].cost.as_ref().unwrap().wood;
        assert!(wood > 1);
        seat.resources.wood = wood - 1;
        let frame = Frame::new(&view, &ctx);
        // Even if the last preview was green, a purchase has intervened.
        assert!(placement.commit(&frame, &[], true).is_empty());
        assert!(placement.rotate(&frame));
        placement.update(&frame, pointer, true);
        assert_eq!(placement.preview[0].issue, Some(BuildIssue::Funds));
        for price in [wood - 1, 0] {
            let seat = Arc::make_mut(view.player_view.as_mut().unwrap());
            seat.resources.wood = price;
            let def = Arc::make_mut(&mut seat.resolved_defs).get_mut(id).unwrap();
            def.cost.as_mut().unwrap().wood = price;
            let frame = Frame::new(&view, &ctx);
            placement.update(&frame, pointer, true);
            assert_eq!(placement.preview[0].issue, None);
            assert_eq!(placement.commit(&frame, &[], true).len(), 1);
        }
    }
}

#[test]
fn a_rotated_street_must_keep_every_tile_inside_our_own_influence() {
    let (mut runner, mut view) = clear_town();
    let ctx = BattlefieldContext::default();
    let frame = Frame::new(&view, &ctx);
    let pointer = Some(Vec3::new(32., 0., 21.));
    let mut placement = Placement::default();
    placement.start(BuildRequest::Construct("market".into()));
    placement.update(&frame, pointer, true);
    assert_eq!(placement.preview[0].issue, None);
    assert!(placement.rotate(&frame));
    placement.update(&frame, pointer, true);
    assert_eq!(
        placement.preview[0].issue,
        Some(BuildIssue::OutsideInfluence)
    );
    assert!(placement.commit(&frame, &[], true).is_empty());
    assert!(placement.rotate(&frame));
    placement.update(&frame, pointer, true);
    assert_eq!(placement.preview[0].issue, None);
    let orders = placement.commit(&frame, &[], true);
    assert_eq!(orders.len(), 1);
    runner.tick(&orders);
    assert!(
        runner
            .engine()
            .world()
            .entities
            .iter()
            .any(|e| { e.def_id == "market" && e.owner_id == 0 && e.x == 31500 && e.y == 21000 })
    );
    // Having a civilization catalog alone must not turn the rule on.
    view.mechanics = None;
    let frame = Frame::new(&view, &ctx);
    let grid = PlacementGrid::new(&frame);
    let wider = Site::new(IVec2::new(30, 19), IVec2::new(4, 3));
    assert_eq!(grid.issue(wider, frame.definition("market").unwrap()), None);
}

#[test]
fn a_street_cycles_both_passage_axes_without_changing_the_compact_order() {
    let (registry, mut config) = opening_with_ruleset(
        blackwood::TEST_REGISTRY,
        PACKAGED_CATALOG,
        &SkeletonMatch::default(),
        Some(RulesetId::DesktopV1),
    )
    .unwrap();
    config.starting_age = Some(AgeId::Feudal);
    config.players[0].civ_id = "aegis_kingdom".into();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.install_gameplay_systems();
    let mut runner = EngineRunner::new(engine, 0);
    runner.tick(&[]);
    let mut view = WorldView {
        tick: runner.engine().world().tick,
        ..WorldView::default()
    };
    runner.write_view(&mut view);
    let ctx = BattlefieldContext::default();
    let frame = Frame::new(&view, &ctx);
    let market = frame.definition("market").unwrap();
    assert_eq!(market.footprint.arcade_width, Some(4));
    assert_ne!(market.footprint.quarter_turn, Some(true));
    let barracks = frame.definition("barracks").unwrap();
    let origin = &runner.engine().world().map.player_starts[0];
    let grid = PlacementGrid::new(&frame);
    // Find one clear square around the same pointer for every orientation.
    let tile = (-8..=8)
        .flat_map(|y| (-8..=8).map(move |x| IVec2::new(origin.tile_x + x, origin.tile_y + y)))
        .find(|&p| grid.issue(Site::new(p, IVec2::splat(4)), market).is_none())
        .unwrap();
    let pointer = Some(Vec3::new(tile.x as f32 + 2., 0., tile.y as f32 + 2.));
    let mut placement = Placement::default();
    let request = BuildRequest::Construct("market".into());
    placement.start(request.clone());
    for (step, (width, height)) in [(3, 3), (4, 3), (3, 4), (3, 3)].into_iter().enumerate() {
        if step > 0 {
            assert!(placement.rotate(&frame));
        }
        placement.update(&frame, pointer, true);
        let [preview] = &placement.preview[..] else {
            panic!("one lot, not two shops")
        };
        let size = IVec2::new(width, height);
        assert_eq!(preview.site, Site::new(tile, size));
        assert_eq!(preview.issue, None);
        let street = preview.site.arcade(&market.footprint);
        assert!(preview.site.arcade(&barracks.footprint).is_none());
        assert_eq!(street.is_some(), width != height);
        if let Some(Arcade { stalls, passage }) = street {
            let across = if width > height { IVec2::X } else { IVec2::Y };
            assert_eq!(passage, Site::new(tile + across, size - across * 2));
            assert_eq!(stalls[0], Site::new(tile, size - across * 3));
            assert_eq!(stalls[1], Site::new(tile + across * 3, stalls[0].size));
        }
        let orders = placement.commit(&frame, &[], true);
        let [
            SimCommand::Build {
                building_def_id,
                tile_x,
                tile_y,
                footprint_tiles_x,
                footprint_tiles_y,
                queued: Some(true),
                ..
            },
        ] = &orders[..]
        else {
            panic!("missing queued build: {orders:?}")
        };
        assert_eq!(building_def_id, "market");
        assert_eq!((*tile_x, *tile_y), (tile.x, tile.y));
        assert_eq!(*footprint_tiles_x, (width != height).then_some(width));
        assert_eq!(*footprint_tiles_y, (width != height).then_some(height));
    }
    assert!(placement.rotate(&frame));
    placement.start(request);
    placement.update(&frame, pointer, false);
    assert_eq!(placement.preview[0].site.size, IVec2::splat(3));
}
