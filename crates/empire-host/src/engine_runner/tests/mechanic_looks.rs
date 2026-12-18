use super::*;
use crate::runner::ActorLook;
use empire_contracts::generated::{
    AgeId, CombatStance, DesktopEntityActivity as Activity, EntityActionState as Action,
    MapEntityPlacement, RevealMode, RulesetId, StartingResourcesMode, TerrainType,
};
use empire_sim::{engine::World, math::atan2_milli_deg};

#[test]
fn older_fog_memory_without_a_look_stays_plain_until_seen_again() {
    let previous = serde_json::json!({
        "id": 42, "def_id": "sun_pyramid", "model_index": 9, "owner_id": 1,
        "x": 8.0, "z": 4.0, "facing_deg": 0.0, "build_permille": null
    });
    let saved = rmp_serde::to_vec_named(&previous).unwrap();
    let record: crate::runner::RememberedView = rmp_serde::from_slice(&saved).unwrap();
    assert_eq!(record.look, ActorLook::Plain);
}

fn fixture() -> Engine {
    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Explored);
    config.starting_age = Some(AgeId::Dark);
    config.starting_resources_mode = Some(StartingResourcesMode::High);
    for (seat, civ) in config
        .players
        .iter_mut()
        .zip(["ironforge_guild", "solaris_dominion"])
    {
        seat.civ_id = civ.into();
        seat.is_ai = false;
    }
    config.map.width = 44;
    config.map.height = 32;
    config.map.terrain = vec![TerrainType::Grass; 44 * 32];
    config.map.elevation = vec![0; 44 * 32];
    config.map.placements.clear();
    config.map.territory = None;
    config.map.bridges = None;
    config.map.triggers.clear();
    for (slot, (x, y)) in config.map.player_starts.iter_mut().zip([(5, 6), (38, 28)]) {
        slot.tile_x = x;
        slot.tile_y = y;
    }
    Engine::new_live(Arc::new(registry), config).unwrap()
}

fn place(world: &mut World, def: &str, owner: i32, x: i32, y: i32) -> u32 {
    world
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: def.into(),
                owner_id: owner,
                tile_x: x,
                tile_y: y,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .unwrap()
}

fn projected(frame: &WorldView, id: u32) -> &EntityView {
    let mut matches = frame.entities.iter().filter(|actor| actor.id == id);
    let actor = matches.next().expect("visible actor");
    assert!(matches.next().is_none(), "entity {id} published twice");
    actor
}

fn capture_party(engine: &mut Engine) -> [(u32, u32); 3] {
    let pairs = [17, 20, 23].map(|y| {
        let world = engine.world_mut();
        let guard = place(world, "eagle_scout", 1, 26, y);
        let captive = place(world, "militia", 0, 27, y);
        let target = world.entities.get_mut(captive).unwrap();
        target.hp = 1;
        target.stance = CombatStance::NoAttack;
        (guard, captive)
    });
    engine.world_mut().update_fog();
    let attack = pairs.map(|(guard, captive)| SimCommand::AttackTarget {
        player_id: 1,
        queued: None,
        entity_ids: vec![guard],
        target_entity_id: captive,
    });
    engine.step(&attack);
    for _ in 0..100 {
        if pairs.iter().all(|&(guard, id)| {
            engine.world().entities.get(id).unwrap().garrisoned_in_id == Some(guard)
        }) {
            return pairs;
        }
        engine.step(&[]);
    }
    panic!("three eagle scouts did not capture their militia opponents");
}

fn pay_tribute(engine: &mut Engine, temple: u32, age: AgeId) {
    engine.step(&[SimCommand::AdvanceAge {
        player_id: 1,
        queued: None,
        building_id: temple,
        target_age: age,
        branch_id: None,
        landmark_tile: None,
        builder_ids: None,
    }]);
    let hud = empire_sim::mechanics::hud(engine.world(), 1).unwrap();
    let temple = hud
        .temples
        .unwrap()
        .into_iter()
        .find(|t| t.entity_id == temple)
        .unwrap();
    // The accepted paid project finishes through the normal rule at its scheduled tick.
    engine.world_mut().tick += temple.remaining_ticks.expect("tribute accepted") as u32;
    engine.step(&[]);
    assert_eq!(engine.world().players[&1].age, age);
}

#[test]
fn captives_follow_their_visible_carrier_and_kneel_at_the_enemy_temple() {
    let mut engine = fixture();
    let pairs = capture_party(&mut engine);
    let (guard, prisoner) = pairs[0];
    let guard_unit = engine.world_mut().entities.get_mut(guard).unwrap();
    guard_unit.facing_milli_deg = 90_000;
    guard_unit.action = Action::Moving;
    let at = [guard_unit.x.div_euclid(1000), guard_unit.y.div_euclid(1000)];
    // Switch only the viewing seat; every projection observes exactly the same simulation tick.
    let mut runner = EngineRunner::new(engine, 0);
    for viewer in [0, 1, -1] {
        runner = EngineRunner::new(runner.engine, viewer);
        let seen = observe(&mut runner, &[at]);
        let carrier = projected(&seen, guard);
        let captive = projected(&seen, prisoner);
        assert_eq!((captive.x, captive.y), (carrier.x, carrier.y - 600));
        assert_eq!(captive.owner_id, 1);
        assert_eq!(captive.facing_milli_deg, 90_000);
        assert_eq!(captive.activity, Activity::Move);
        assert_eq!(
            captive.look,
            ActorLook::Captive {
                kneeling: false,
                former_owner: 0
            }
        );
    }
    runner = EngineRunner::new(runner.engine, 0);
    let hidden = observe(&mut runner, &[]);
    assert!(
        !hidden
            .entities
            .iter()
            .any(|e| e.id == guard || e.id == prisoner)
    );

    let temple = place(runner.engine.world_mut(), "sun_pyramid", 1, 21, 19);
    for _ in 0..500 {
        if pairs.iter().all(|&(_, id)| {
            runner
                .engine
                .world()
                .entities
                .get(id)
                .unwrap()
                .garrisoned_in_id
                == Some(temple)
        }) {
            break;
        }
        runner.engine.step(&[]);
    }
    let building = runner.engine.world().entities.get(temple).unwrap();
    let tile = [building.x.div_euclid(1000), building.y.div_euclid(1000)];
    let seen = observe(&mut runner, &[tile]);
    let altar = projected(&seen, temple);
    let mut row = pairs.map(|(_, id)| projected(&seen, id));
    row.sort_by_key(|c| c.y);
    assert_eq!(row.map(|c| c.y), [altar.y - 700, altar.y, altar.y + 700]);
    assert!(row.iter().all(|c| c.x == row[0].x && c.x > altar.x));
    for captive in row {
        assert_eq!(captive.owner_id, 1);
        assert_eq!(
            captive.look,
            ActorLook::Captive {
                kneeling: true,
                former_owner: 0
            }
        );
        assert_eq!(captive.activity, Activity::Idle);
        assert_eq!(
            captive.facing_milli_deg,
            atan2_milli_deg(altar.y - captive.y, altar.x - captive.x)
        );
    }

    pay_tribute(&mut runner.engine, temple, AgeId::Feudal);
    assert_eq!(
        projected(&observe(&mut runner, &[tile]), temple).look,
        ActorLook::Stage(2)
    );
    let dark = observe(&mut runner, &[]);
    assert_eq!(remembered(&dark, temple).unwrap().look, ActorLook::Stage(2));
    assert!(
        pairs
            .iter()
            .all(|&(_, id)| !dark.entities.iter().any(|e| e.id == id))
    );
    pay_tribute(&mut runner.engine, temple, AgeId::Castle);
    let dark = observe(&mut runner, &[]);
    assert_eq!(remembered(&dark, temple).unwrap().look, ActorLook::Stage(2));
    let seen = observe(&mut runner, &[tile]);
    assert_eq!(projected(&seen, temple).look, ActorLook::Stage(3));
    assert!(remembered(&seen, temple).is_none());
}

#[test]
fn a_turn_survives_fog_and_a_legacy_plot_never_consults_the_hidden_occupant() {
    use crate::input::frame::{BattlefieldContext, Frame};
    let mut engine = fixture();
    let id = engine
        .world_mut()
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: "barracks".into(),
                owner_id: 1,
                tile_x: 24,
                tile_y: 16,
                facing_milli_deg: 0,
                footprint_tiles_x: Some(3),
                footprint_tiles_y: Some(4),
            },
            true,
        )
        .unwrap();
    let mut runner = EngineRunner::new(engine, 0);
    let seen = observe(&mut runner, &[[25, 18]]);
    let turned = ActorLook::Court {
        site: [3, 4],
        model: [4, 3],
        passage: false,
    };
    assert_eq!(projected(&seen, id).look, turned);
    let context = BattlefieldContext::default();
    let picked = Frame::new(&seen, &context).by_id(id).unwrap().shape();
    assert_eq!([picked.width_tiles, picked.height_tiles], [3, 4]);
    let dark = observe(&mut runner, &[]);
    assert_eq!(remembered(&dark, id).unwrap().look, turned);

    // The old save did not carry the plan. Only its previously observed
    // identity and the unmodified content template may fill the gap.
    let mut old = serde_json::to_value(&runner.last_seen).unwrap();
    old[id.to_string()]["view"]
        .as_object_mut()
        .unwrap()
        .remove("look");
    let mut restored: crate::last_seen::LastSeen = serde_json::from_value(old).unwrap();
    assert!(runner.engine.world_mut().entities.remove(id).is_some());
    restored.restore_plots(runner.engine.world());
    let mut legacy = WorldView::default();
    restored.publish(&mut legacy.remembered);
    let square = ActorLook::Court {
        site: [3, 3],
        model: [4, 3],
        passage: false,
    };
    assert_eq!(remembered(&legacy, id).unwrap().look, square);
    let mut view = *projected(&seen, id);
    view.look = square;
    let picked = Frame::new(&seen, &context).entity(&view).shape();
    assert_eq!([picked.width_tiles, picked.height_tiles], [3, 3]);
    let still_dark = observe(&mut runner, &[]);
    assert_eq!(remembered(&still_dark, id).unwrap().look, turned);
}

#[test]
fn enemy_foundry_only_loses_its_cold_look_when_it_can_smelt() {
    use empire_contracts::generated::DesktopHudFoundryStatus as Status;
    let mut engine = fixture();
    let world = engine.world_mut();
    let foundry = place(world, "bellows_foundry", 0, 11, 15);
    place(world, "stone_mine", -1, 18, 15);
    for x in 13..=17 {
        place(world, "timber_rail_depot", 0, x, 15);
    }
    world.flags.reveal_mode = RevealMode::Visible;
    world.players.get_mut(&0).unwrap().resources.wood = 0;
    let mut runner = EngineRunner::new(engine, 1);
    let status = |engine: &Engine| {
        empire_sim::mechanics::hud(engine.world(), 0)
            .unwrap()
            .chain
            .unwrap()
            .foundries[0]
            .status
    };
    let look = |runner: &EngineRunner| {
        let mut frame = WorldView::default();
        runner.write_view(&mut frame);
        projected(&frame, foundry).look
    };
    assert_eq!(status(&runner.engine), Status::WaitingOre);
    assert_eq!(look(&runner), ActorLook::Cold);
    // An actual horse cart brings ore from the mine; no fuel has been assigned yet.
    for _ in 0..450 {
        runner.engine.step(&[]);
        if runner.engine.world().tick.is_multiple_of(10)
            && status(&runner.engine) == Status::WaitingCharcoal
        {
            break;
        }
    }
    assert_eq!(status(&runner.engine), Status::WaitingCharcoal);
    assert_eq!(look(&runner), ActorLook::Cold);
    runner
        .engine
        .world_mut()
        .players
        .get_mut(&0)
        .unwrap()
        .resources
        .wood = 100;
    for _ in 0..5 {
        runner.engine.step(&[]);
    }
    assert_eq!(status(&runner.engine), Status::Smelting);
    assert_eq!(look(&runner), ActorLook::Plain);
}
