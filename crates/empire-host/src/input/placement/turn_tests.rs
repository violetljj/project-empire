use super::*;
use crate::{
    EngineRunner, blackwood,
    input::frame::BattlefieldContext,
    runner::{SimRunner, WorldView},
};
use empire_sim::engine::Engine;
use std::sync::Arc;

/// The lot the player sees, the rectangle sent over the wire, and the
/// occupied cells must agree. Test against a real opening, not a mock grid.
#[test]
fn a_quarter_turn_survives_the_trip_from_pointer_to_foundation() {
    use crate::skeleton_match::{PACKAGED_CATALOG, SkeletonMatch, opening_with_ruleset};
    use empire_contracts::generated::{AgeId, RulesetId};
    let (registry, mut config) = opening_with_ruleset(
        blackwood::TEST_REGISTRY,
        PACKAGED_CATALOG,
        &SkeletonMatch::default(),
        Some(RulesetId::DesktopV1),
    )
    .unwrap();
    config.starting_age = Some(AgeId::Feudal);
    config.players[0].civ_id = "xuanyao_dynasty".into();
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
    let origin = &runner.engine().world().map.player_starts[0];
    let center = Vec3::new(origin.tile_x as f32, 0., origin.tile_y as f32);
    let mut p = Placement::default();
    let request = BuildRequest::Construct("barracks".into());
    p.start(request.clone());
    p.update(&frame, Some(center), false);
    assert_eq!(p.preview[0].site.size, IVec2::new(4, 3));
    assert!(p.rotate(&frame));
    let mut orders = vec![];
    'find: for y in -7..=7 {
        for x in -7..=7 {
            p.update(
                &frame,
                Some(center + Vec3::new(x as f32, 0., y as f32)),
                false,
            );
            assert_eq!(p.preview[0].site.size, IVec2::new(3, 4));
            if p.preview[0].issue.is_none() {
                orders = p.commit(&frame, &[], false);
                break 'find;
            }
        }
    }
    let [
        SimCommand::Build {
            tile_x,
            tile_y,
            footprint_tiles_x: Some(3),
            footprint_tiles_y: Some(4),
            ..
        },
    ] = &orders[..]
    else {
        panic!("no valid transposed site");
    };
    runner.tick(&orders);
    let world = runner.engine().world();
    let built = world
        .entities
        .iter()
        .find(|e| e.owner_id == 0 && e.def_id == "barracks")
        .unwrap();
    assert_eq!(
        (built.x, built.y),
        (1000 * tile_x + 1500, 1000 * tile_y + 2000)
    );
    assert_eq!(
        (built.footprint_tiles_x, built.footprint_tiles_y),
        (Some(3), Some(4))
    );
    p.start(request);
    p.update(&frame, Some(center), false);
    assert_eq!(p.preview[0].site.size, IVec2::new(4, 3));
}
