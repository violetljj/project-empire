use super::*;
use crate::{
    hud::HudState,
    input::{
        BattlefieldContext, Modifiers, Selection,
        frame::Frame,
        picking::{ScreenProjection, ScreenRect},
    },
    view::ViewSample,
};
use empire_contracts::generated::RulesetId;
use glam::{Mat4, Vec2};

#[test]
fn selection_and_forecast_use_the_visible_part_of_each_regiment() {
    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
    let [spear, rider] = [(0, "spearman"), (1, "knight")].map(|(seat, def)| {
        let world = engine.world_mut();
        let home = world
            .entities
            .iter()
            .find(|e| e.owner_id == seat && e.def_id == "town_center")
            .unwrap()
            .id;
        let leader = world.entities.next_id();
        assert_eq!(
            empire_sim::regiments::spawn_trained(world, home, seat, def),
            Some(true)
        );
        leader
    });
    let mut runner = EngineRunner::new(engine, 0);
    let enemy = runner.engine.world().entities.get(rider).unwrap();
    let tile = [enemy.x.div_euclid(1000), enemy.y.div_euclid(1000)];
    let shown = Arc::new(observe(&mut runner, &[tile]));
    let sample = ViewSample {
        previous: Arc::clone(&shown),
        current: Arc::clone(&shown),
        alpha: 1.0,
    };
    let context = BattlefieldContext::default();
    let frame = Frame::new(&shown, &context);
    let projection = ScreenProjection::new(
        Mat4::IDENTITY,
        ScreenRect::from_corners(Vec2::ZERO, Vec2::ONE),
    );
    let mut selection = Selection::default();
    selection.click(
        Some(spear),
        &frame,
        &sample,
        &projection,
        Modifiers::default(),
        0.0,
    );
    let selected: Vec<_> = selection.ids.iter().copied().collect();
    let own = shown
        .player_view
        .as_ref()
        .unwrap()
        .regiments
        .iter()
        .find(|r| r.id == spear as i32)
        .unwrap();
    assert_eq!(selected.len(), own.size as usize);
    let forecast = |snapshot: &WorldView| {
        HudState::for_frame_with_hover(snapshot, &selected, Some(rider), None)
            .unwrap()
            .payload()
            .engagement_forecast
            .clone()
    };
    assert!(forecast(&shown).is_some());
    for unowned_or_mixed in [vec![rider], vec![spear, rider]] {
        assert!(
            HudState::for_frame_with_hover(&shown, &unowned_or_mixed, Some(rider), None)
                .unwrap()
                .payload()
                .engagement_forecast
                .is_none()
        );
    }
    selection.click(
        Some(spear),
        &frame,
        &sample,
        &projection,
        Modifiers {
            shift: true,
            ..Modifiers::default()
        },
        2.0,
    );
    assert!(selection.ids.is_empty());
    assert!(forecast(&observe(&mut runner, &[])).is_none());

    let world = runner.engine.world_mut();
    let index = world.nav.index(tile[0], tile[1]);
    let cover = world
        .forest_cover
        .get_or_insert_with(|| vec![0; world.map.terrain.len()]);
    cover[index] = 2;
    world.entities.get_mut(rider).unwrap().stealthed = true;
    assert!(forecast(&observe(&mut runner, &[tile])).is_none());
}
