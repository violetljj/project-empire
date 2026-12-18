mod acceptance;

use std::{
    error::Error,
    sync::{Arc, Mutex},
    time::Instant,
};

use empire_contracts::generated::{
    DesktopDelegation, SIM_TPS, SimCommand, SimCommandSetDelegationModule as Module, Vec2i,
};
use empire_sim::engine::{Engine, open_replay, play_replay};

use crate::{
    blackwood::TEST_REGISTRY,
    engine_runner::EngineRunner,
    hud::HudState,
    runner::{SimRunner, WorldView},
};

use super::opening;

fn toggle(player_id: i32, module: Module, delegated: bool) -> SimCommand {
    SimCommand::SetDelegation {
        player_id,
        module,
        delegated,
        queued: None,
    }
}

#[test]
#[ignore = "three delegated modules in a full Blackwood match and 1200 continued ticks"]
fn slice_match_save_restores_all_three_deputies() -> Result<(), Box<dyn Error>> {
    let (registry, config) = opening(TEST_REGISTRY, 1000)?;
    let runner = EngineRunner::new(Engine::new_live(Arc::new(registry), config)?, 0);
    crate::saves::tests::verify_continuation(runner, 6010, |tick| match tick {
        0 => [Module::Economy, Module::Military, Module::Diplomacy]
            .into_iter()
            .map(|module| toggle(0, module, true))
            .collect(),
        6012 => vec![toggle(0, Module::Diplomacy, false)],
        6028 => vec![toggle(0, Module::Diplomacy, true)],
        _ => Vec::new(),
    })
}

fn hud(runner: &EngineRunner) -> HudState {
    let mut frame = WorldView {
        tick: runner.engine().world().tick,
        ..WorldView::default()
    };
    runner.write_view(&mut frame);
    HudState::for_frame(&frame, &[], None).expect("local slice HUD")
}

#[test]
fn slice_hud_hands_back_the_army_at_its_next_beat() -> Result<(), Box<dyn Error>> {
    let (registry, config) = opening(TEST_REGISTRY, 1000)?;
    assert_eq!(config.players.len(), 3);
    assert_eq!(config.map.player_starts.len(), 3);
    assert_eq!(
        config
            .map
            .territory
            .as_ref()
            .expect("regions")
            .regions
            .len(),
        5
    );
    assert_ne!(config.players[0].civ_id, config.players[1].civ_id);
    assert!(config.players[1..].iter().all(|player| player.is_ai));
    for player in &config.players {
        assert!(
            config
                .map
                .placements
                .iter()
                .any(|site| { site.owner_id == player.player_id && site.def_id == "mining_camp" })
        );
    }
    let registry = Arc::new(registry);
    let mut runner = EngineRunner::new(Engine::new_live(Arc::clone(&registry), config)?, 0);
    let current = hud(&runner);
    assert_eq!(
        current.payload().delegation,
        Some(DesktopDelegation {
            economy: false,
            military: false,
            diplomacy: false,
        })
    );
    assert!(
        runner
            .engine()
            .world()
            .desktop_delegation(1)
            .expect("AI seat")
            .military
    );
    assert!(current.permits(&toggle(0, Module::Military, true)));
    assert!(!current.permits(&toggle(1, Module::Military, false)));

    // The opening scout is already on the town perimeter: defensive stance
    // alone is valid there. Send it out first so the deputy must issue a real
    // order, not a Guard against a building (which the engine ignores).
    let scout = runner
        .engine()
        .player_view(0)
        .expect("local seat")
        .own_entities
        .into_iter()
        .find(|actor| actor.regiment_id.is_some())
        .expect("opening scout");
    let map = &runner.engine().world().map;
    let destination = Vec2i {
        x: map.width * 500,
        y: map.height * 500,
    };
    runner.tick(&[SimCommand::Move {
        player_id: 0,
        queued: None,
        entity_ids: vec![scout.id],
        target: destination,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }]);
    // A multiple of the military period preserves the handover beat below.
    for _ in 1..160 {
        runner.tick(&[]);
    }
    runner.take_replay_commands(Vec::new());
    runner.tick(&[toggle(0, Module::Military, true)]);
    for _ in 1..8 {
        runner.tick(&[]);
    }
    assert!(
        !hud(&runner)
            .payload()
            .delegation
            .as_ref()
            .expect("local options")
            .military
    );
    runner.tick(&[]);
    assert!(
        hud(&runner)
            .payload()
            .delegation
            .as_ref()
            .expect("local options")
            .military
    );
    let army_orders = runner.take_replay_commands(Vec::new());
    assert!(
        army_orders.iter().any(|order| order.player_id() == 0
            && matches!(
                order,
                SimCommand::Move { entity_ids,.. }
                    | SimCommand::AttackMove { entity_ids,.. }
                    | SimCommand::AttackTarget { entity_ids,.. }
                    if entity_ids.contains(&scout.id)
            )),
        "the deployed scout must be given a field order: {army_orders:?}"
    );

    runner.tick(&[toggle(0, Module::Military, false)]);
    for _ in 10..16 {
        runner.tick(&[]);
    }
    assert!(
        hud(&runner)
            .payload()
            .delegation
            .as_ref()
            .expect("local options")
            .military
    );
    runner.tick(&[]);
    let release = runner.take_replay_commands(Vec::new());
    let released = release
        .iter()
        .find_map(|command| match command {
            SimCommand::Stop {
                player_id: 0,
                entity_ids,
                ..
            } => Some(entity_ids),
            _ => None,
        })
        .expect("the deputy hands its active orders back");
    assert!(released.contains(&scout.id));
    for &id in released {
        let actor = runner
            .engine()
            .world()
            .entities
            .get(id)
            .expect("returned unit");
        assert!(actor.command_queue.is_empty());
        assert!(actor.attack_move_target.is_none());
        assert!(actor.guard_target_id.is_none());
    }
    assert!(
        !hud(&runner)
            .payload()
            .delegation
            .as_ref()
            .expect("local options")
            .military
    );
    for _ in 17..32 {
        runner.tick(&[]);
        assert!(
            runner
                .take_replay_commands(Vec::new())
                .iter()
                .all(|order| order.player_id() != 0)
        );
    }
    verify_replays(runner.engine(), registry)?;
    Ok(())
}

#[test]
fn a_player_order_on_the_delegation_beat_survives_handover() -> Result<(), Box<dyn Error>> {
    let (registry, config) = opening(TEST_REGISTRY, 1000)?;
    let mut engine = Engine::new_live(Arc::new(registry), config)?;
    let scout = engine
        .player_view(0)
        .expect("local seat")
        .own_entities
        .into_iter()
        .find(|unit| unit.regiment_id.is_some())
        .expect("opening scout");
    engine.step(&[toggle(0, Module::Military, true)]);
    while engine.world().tick < 8 {
        engine.step(&[]);
    }
    let manual = SimCommand::Move {
        player_id: 0,
        queued: None,
        entity_ids: vec![scout.id],
        target: Vec2i {
            x: scout.x + 2000,
            y: scout.y + 1000,
        },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    };
    engine.step(std::slice::from_ref(&manual));
    assert_eq!(engine.take_replay_commands().last(), Some(&manual));
    engine.step(&[toggle(0, Module::Military, false)]);
    while engine.world().tick <= 16 {
        engine.step(&[]);
        assert!(!engine.take_replay_commands().iter().any(|command| matches!(command,
            SimCommand::Stop { player_id: 0, entity_ids, .. } if entity_ids.contains(&scout.id)
        )));
    }
    assert!(
        !engine
            .world()
            .desktop_delegation(0)
            .expect("desktop player")
            .military
    );
    Ok(())
}

#[test]
fn the_economic_deputy_leaves_cavalry_to_the_player_after_handover() -> Result<(), Box<dyn Error>> {
    let (registry, config) = opening(TEST_REGISTRY, 1000)?;
    let mut engine = Engine::new_live(Arc::new(registry), config)?;
    let seat = 1;
    engine.step(&[toggle(seat, Module::Military, false)]);
    while engine.world().tick < 20 {
        engine.step(&[]);
    }
    let view = engine
        .world()
        .desktop_player_view(seat)
        .expect("desktop seat");
    assert!(!view.military_delegated);
    let mut economy = empire_sim::desktop_ai::economy::Controller::default();
    assert!(
        economy
            .decide(&view)
            .iter()
            .any(|order| matches!(order, SimCommand::AttackTarget { .. }))
    );
    engine.step(&[]);
    let orders = engine.take_replay_commands();
    assert!(
        orders
            .iter()
            .any(|order| order.player_id() == seat && matches!(order, SimCommand::Build { .. }))
    );
    assert!(!orders.iter().any(|order| order.player_id() == seat
        && matches!(
            order,
            SimCommand::AttackTarget { .. } | SimCommand::Train { .. }
        )));
    Ok(())
}

fn verify_replays(
    engine: &Engine,
    registry: Arc<empire_sim::content::ContentRegistry>,
) -> Result<(), Box<dyn Error>> {
    let world = engine.world();
    let doc = engine.export_replay()?;
    let map = Arc::clone(&world.map);
    let tick = world.tick;
    let play = || {
        let mut replay = open_replay(Arc::clone(&registry), (*map).clone(), &doc)?;
        replay.install_gameplay_systems();
        play_replay(&mut replay, &doc, tick)?;
        Ok::<_, empire_sim::engine::EngineError>(replay.state_hash())
    };
    let (one, two) = std::thread::scope(|scope| {
        let job = scope.spawn(play);
        let two = play();
        (job.join().expect("replay worker"), two)
    });
    assert_eq!([one?, two?], [engine.state_hash(); 2]);
    Ok(())
}

#[test]
#[ignore = "desktop slice with a fully delegated player and two complete fixed-tape replays"]
fn slice_match_runs_with_all_three_modules_delegated() -> Result<(), Box<dyn Error>> {
    let (registry, config) = opening(TEST_REGISTRY, 1000)?;
    let registry = Arc::new(registry);
    let mut engine = Engine::new_live(Arc::clone(&registry), config)?;
    engine.step(&[
        toggle(0, Module::Economy, true),
        toggle(0, Module::Military, true),
        toggle(0, Module::Diplomacy, true),
    ]);
    let limit = 45 * 60 * SIM_TPS;
    let times: [Mutex<SeatTiming>; 3] = Default::default();
    let sample = |seat: i32, before: bool| {
        let mut timing = times[seat as usize].lock().expect("seat timing");
        if before {
            timing.start = Some(Instant::now());
        } else {
            let elapsed = timing.start.take().expect("decision start").elapsed();
            timing.nanos.push(elapsed.as_nanos());
        }
    };
    while engine.world().tick < limit && engine.world().game_over.is_none() {
        engine.step_with_ai_observer(&[], &sample);
    }
    assert_eq!(
        engine.world().desktop_delegation(0),
        Some(DesktopDelegation {
            economy: true,
            military: true,
            diplomacy: true,
        })
    );
    let orders = engine.export_replay()?.command_log;
    assert!(
        orders
            .iter()
            .flat_map(|batch| &batch.commands)
            .any(|command| matches!(command, SimCommand::Build { player_id: 0, .. }))
    );
    assert!(
        orders
            .iter()
            .flat_map(|batch| &batch.commands)
            .any(|command| matches!(
                command,
                SimCommand::Guard { player_id: 0, .. }
                    | SimCommand::AttackMove { player_id: 0, .. }
            ))
    );
    println!(
        "tick {} hash {:08x} outcome {:?}",
        engine.world().tick,
        engine.state_hash(),
        engine.world().game_over
    );
    let mut p99 = [0; 3];
    for (seat, timing) in times.into_iter().enumerate() {
        let mut samples = timing.into_inner().expect("seat timing").nanos;
        samples.sort_unstable();
        let at = |pct: usize| samples[(samples.len() * pct).div_ceil(100) - 1];
        println!(
            "seat {seat} p50 {} µs p99 {} µs",
            at(50) / 1000,
            at(99) / 1000
        );
        p99[seat] = at(99);
    }
    verify_replays(&engine, registry)?;
    println!("two replays reproduced {:08x}", engine.state_hash());
    assert!(
        p99.into_iter().all(|ns| ns < 500_000),
        "decision p99 in ns {p99:?}"
    );
    Ok(())
}

#[derive(Default)]
struct SeatTiming {
    start: Option<Instant>,
    nanos: Vec<u128>,
}
