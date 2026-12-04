use std::{sync::Arc, time::Duration};

use empire_contracts::generated::{DesktopCampStatePhase as Phase, SimCommand, SimEvent, Vec2i};
use empire_sim::{content::ContentRegistry, engine::open_replay};
use glam::Vec3;

use crate::{
    EngineRunner, SimSpeed,
    hud::{CancelGate, HudAction, HudState, decode_action},
    input::{BattlefieldContext, BuildRequest, Placement, frame::Frame, placement::BuildIssue},
    runner::{SimRunner, WorldView},
};

fn snapshot(runner: &EngineRunner) -> WorldView {
    let mut view = WorldView {
        tick: runner.engine().world().tick,
        ..WorldView::default()
    };
    runner.write_view(&mut view);
    view
}

fn selected_camp(
    view: &WorldView,
    id: u32,
) -> Option<empire_contracts::generated::DesktopCampState> {
    HudState::for_frame(view, &[id], None)?
        .state
        .selection
        .pop()?
        .camp
}

fn resolve(view: &WorldView, selection: &[u32], id: &str) -> Option<HudAction> {
    let card = HudState::for_frame(view, selection, None)?;
    let request = decode_action(&format!(r#"{{"type":"action","actionId":"{id}"}}"#))?;
    card.resolve(&request, &mut CancelGate::default()).cloned()
}

#[test]
fn two_civs_camp_card_uses_authoritative_placement_and_slaughter_choices() {
    let registry = crate::blackwood::TEST_REGISTRY;
    let (host, battlefield) = crate::scenarios::spawn("two_civs", registry, SimSpeed::Normal, true)
        .expect("open the authored scene");
    let replay = host
        .request_replay()
        .unwrap()
        .recv_timeout(Duration::from_secs(2))
        .unwrap();
    let registry = Arc::new(ContentRegistry::from_json(registry).unwrap());
    let mut engine = open_replay(registry, (*battlefield.document).clone(), &replay).unwrap();
    engine.install_gameplay_systems();
    let mut runner = EngineRunner::new(engine, 1);
    let local_building = |def: &str, runner: &EngineRunner| {
        runner
            .engine()
            .world()
            .entities
            .iter()
            .find(|e| e.owner_id == 1 && e.def_id == def)
            .unwrap()
            .id
    };
    let town = local_building("town_center", &runner);
    let house = local_building("house", &runner);
    let site = local_building("steppe_slaughter_site", &runner);
    let view = snapshot(&runner);
    let Some(HudAction::Commands(commands)) = resolve(&view, &[town, house], "target/pack") else {
        panic!("expected pack orders for both eligible buildings");
    };
    assert_eq!(commands.len(), 2);
    let pack = commands.into_iter().find(|command| {
        matches!(command, SimCommand::PackBuilding { player_id: 1, entity_id, .. } if *entity_id == town)
    }).unwrap();
    runner.tick(&[pack]);
    let packing = selected_camp(&snapshot(&runner), town).unwrap();
    assert_eq!(packing.phase, Phase::Packing);
    assert!((0..1000).contains(&packing.permille));
    for _ in 0..100 {
        runner.tick(&[]);
    }
    let view = snapshot(&runner);
    let Some(HudAction::UnpackCamp {
        entity_id,
        building_def_id,
    }) = resolve(&view, &[town], "target/unpack")
    else {
        panic!("expected the unpack placement action");
    };
    assert_eq!(entity_id, town);
    assert_eq!(building_def_id, "town_center");
    let wagon = runner.engine().world().entities.get(town).unwrap();
    let origin = wagon.x;
    let target_x = origin - 10_000;
    runner.tick(&[SimCommand::Move {
        player_id: 1,
        queued: None,
        entity_ids: vec![town],
        target: Vec2i {
            x: target_x,
            y: wagon.y,
        },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }]);
    for _ in 0..400 {
        runner.tick(&[]);
    }
    let wagon = runner.engine().world().entities.get(town).unwrap();
    assert!(
        wagon.x.abs_diff(target_x) < 500,
        "wagon stopped at {}",
        wagon.x
    );
    let view = snapshot(&runner);
    let tile = view.unpack_sites[&town][0].clone();
    let definition = &view.player_view.as_ref().unwrap().resolved_defs[&building_def_id];
    let center = Vec3::new(
        tile.x as f32 + definition.footprint.tiles_x.unwrap_or(1) as f32 / 2.0,
        0.0,
        tile.y as f32 + definition.footprint.tiles_y.unwrap_or(1) as f32 / 2.0,
    );
    let context = BattlefieldContext::default();
    let frame = Frame::new(&view, &context);
    let mut placement = Placement::default();
    placement.start(BuildRequest::UnpackCamp {
        entity_id,
        def_id: building_def_id,
    });
    placement.update(&frame, Some(center + Vec3::X * 10.0), false);
    assert_eq!(placement.preview[0].issue, Some(BuildIssue::Blocked));
    assert!(placement.commit(&frame, &[], false).is_empty());
    placement.update(&frame, Some(center), false);
    assert_eq!(placement.preview[0].issue, None);
    let order = placement.commit(&frame, &[], false);
    assert!(matches!(&order[..], [SimCommand::UnpackBuilding {
        player_id: 1, entity_id, tile_x, tile_y, ..
    }] if *entity_id == town && (*tile_x, *tile_y) == (tile.x, tile.y)));
    runner.tick(&order);
    assert_eq!(
        selected_camp(&snapshot(&runner), town).unwrap().phase,
        Phase::Unpacking
    );
    for _ in 0..100 {
        runner.tick(&[]);
    }
    assert!(selected_camp(&snapshot(&runner), town).is_none());
    let building = runner.engine().world().entities.get(town).unwrap();
    assert_eq!(building.def_id, "town_center");
    assert_eq!(building.tile_x.zip(building.tile_y), Some((tile.x, tile.y)));

    let view = snapshot(&runner);
    let Some(HudAction::Command(loom @ SimCommand::Research { .. })) =
        resolve(&view, &[town], &format!("research/{town}/loom"))
    else {
        panic!("expected town center research after unpacking");
    };
    runner.tick(&[loom]);
    assert!(
        !runner
            .engine()
            .world()
            .entities
            .get(town)
            .unwrap()
            .production_queue
            .is_empty()
    );

    let view = snapshot(&runner);
    let expected = view.slaughter_choices[&site][0];
    let Some(HudAction::Command(slaughter @ SimCommand::SlaughterHerd { .. })) =
        resolve(&view, &[site], "target/slaughter_1")
    else {
        panic!("expected a slaughter order for the closest animal");
    };
    assert!(
        matches!(&slaughter, SimCommand::SlaughterHerd { player_id: 1, building_id, livestock_ids, .. }
        if *building_id == site && livestock_ids == &[expected])
    );
    if view.slaughter_choices[&site].len() < 5 {
        assert!(resolve(&view, &[site], "target/slaughter_5").is_none());
    }
    runner.tick(&[slaughter]);
    for _ in 0..250 {
        runner.tick(&[]);
    }
    assert!(runner.engine().world().events.iter().any(|event| matches!(
        event, SimEvent::HerdSlaughtered { player_id: 1, building_id, livestock_ids, food, .. }
            if *building_id == site && livestock_ids == &[expected] && *food > 0
    )));
}
