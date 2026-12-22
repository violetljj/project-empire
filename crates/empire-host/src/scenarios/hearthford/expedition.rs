//! Player-equivalent smoke runs. No teleports, map edits, free units or
//! controller changes. Keep them out of the fast suite; run under the sim lease.
use super::*;
use empire_contracts::generated::{CombatStance, SIM_TPS, SimCommand, SimEvent, Vec2i};
use empire_sim::engine::{Engine, open_replay, play_replay};
use std::sync::Arc;

fn advance(ids: &[u32], x: i32, y: i32) -> SimCommand {
    SimCommand::AttackMove {
        player_id: 0,
        entity_ids: ids.to_vec(),
        target: Vec2i {
            x: x * 1000 + 500,
            y: y * 1000 + 500,
        },
        queued: None,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

fn stance(ids: &[u32], stance: CombatStance) -> SimCommand {
    SimCommand::SetStance {
        player_id: 0,
        entity_ids: ids.to_vec(),
        queued: None,
        stance,
    }
}

#[test]
fn concede_with_diplomacy_locked_is_one_real_replayable_command() {
    let mut config = match_config("hearthford_relief").unwrap();
    config.retain_history = Some(true);
    config.diplomacy_locked = Some(true);
    let registry = Arc::new(ContentRegistry::from_json(crate::blackwood::TEST_REGISTRY).unwrap());
    let mut engine = Engine::new_live(Arc::clone(&registry), config).unwrap();
    engine.step(&[]);
    assert!(engine.world().can_resign(0));
    engine.step(&[SimCommand::Resign {
        player_id: 0,
        queued: None,
    }]);
    let w = engine.world();
    assert!(w.players[&0].defeated && !w.players[&1].defeated);
    assert!(matches!(
        w.game_over,
        Some(SimEvent::GameOver { winner_team: 2, .. })
    ));
    assert!(w.terms_offers.is_empty());
    let tape = engine.export_replay().unwrap();
    let mut playback = open_replay(registry, (*w.map).clone(), &tape).unwrap();
    playback.install_gameplay_systems();
    play_replay(&mut playback, &tape, w.tick).unwrap();
    assert_eq!(engine.state_hash(), playback.state_hash());
}

#[test]
fn contact_order_tracks_the_current_wing_not_a_stale_click() {
    use crate::{
        EngineRunner,
        hud::{CancelGate, HudState, decode_action},
        runner::{SimRunner, WorldView},
    };

    let registry = Arc::new(ContentRegistry::from_json(crate::blackwood::TEST_REGISTRY).unwrap());
    let mut engine = Engine::new_live(registry, match_config("hearthford_watch").unwrap()).unwrap();
    let (wing, west): (Vec<_>, Vec<_>) = engine
        .world()
        .entities
        .iter()
        .filter(|e| {
            e.owner_id == 0 && matches!(e.def_id.as_str(), "spearman" | "archer" | "knight")
        })
        .partition(|e| e.x >= 31_000);
    let wing: Vec<_> = wing.into_iter().map(|e| e.id).collect();
    let west: Vec<_> = west.into_iter().map(|e| e.id).collect();
    assert!(!west.is_empty());
    engine.step(&[advance(&wing, 46, 61)]);
    for _ in 0..6 * SIM_TPS {
        if engine.world().trial_reading(0).unwrap().hold_cue {
            break;
        }
        engine.step(&[]);
    }
    let runner = EngineRunner::new(engine, 0);
    let mut frame = WorldView {
        tick: runner.engine().world().tick,
        ..WorldView::default()
    };
    runner.write_view(&mut frame);
    let request = decode_action(r#"{"type":"action","actionId":"trial/hold"}"#).unwrap();
    let mut gate = CancelGate::default();
    for (selection, local) in [(&wing, true), (&west, false)] {
        let hud = HudState::for_frame(&frame, selection, None).unwrap();
        let wire: Value = serde_json::from_str(&hud.wire()).unwrap();
        assert_eq!(wire["trialHold"], local);
        assert_eq!(wire["trial"]["holdCue"], true);
        assert!(wire["trial"].get("friendlyOnFlag").is_none());
        let regular = hud.resolve_hotkey("D").unwrap();
        let contextual = hud.resolve(&request, &mut gate);
        if local {
            assert!(std::ptr::eq(contextual.unwrap(), regular));
        } else {
            assert!(contextual.is_none());
        }
    }
}

fn run(id: &str, first: &str) {
    let mut config = match_config(id).unwrap();
    config.retain_history = Some(true);
    let registry = Arc::new(ContentRegistry::from_json(crate::blackwood::TEST_REGISTRY).unwrap());
    let mut engine = Engine::new_live(Arc::clone(&registry), config).unwrap();
    let find = |def: &str, owner: i32, west: bool| {
        engine
            .world()
            .entities
            .iter()
            .filter(|e| e.def_id == def && e.owner_id == owner && (e.x < 31000) == west)
            .map(|e| e.id)
            .collect::<Vec<_>>()
    };
    let mut wing = find("spearman", 0, false);
    wing.extend(find("archer", 0, false));
    let riders = find("knight", 0, false);
    if id == "hearthford_relief" {
        wing.extend_from_slice(&riders[1..]);
    } else {
        wing.extend_from_slice(&riders);
    }
    let mut convoy = vec![
        advance(&find("spearman", 0, true), 28, 39),
        advance(&riders[..1], 42, 44),
        SimCommand::Trade {
            player_id: 0,
            queued: None,
            entity_ids: find("trade_cart", 0, true),
            target_market_id: find("neutral_market", -1, true)[0] as i32,
        },
    ];
    let mut orders = match first {
        "road" => std::mem::take(&mut convoy),
        "none" => vec![],
        _ => vec![advance(&wing, 46, 61)],
    };
    let mut state = 0;
    let mut contact = None;
    let mut confirmed = false;
    let mut restored = None;
    for _ in 0..=SIM_TPS * 600 {
        engine.step(&orders);
        if let Some(resumed) = restored.as_mut() {
            Engine::step(resumed, &orders);
            if engine.world().tick.is_multiple_of(100) {
                assert_eq!(
                    engine.state_hash(),
                    resumed.state_hash(),
                    "resume tick {}",
                    engine.world().tick
                );
            }
        }
        orders.clear();
        let world = engine.world();
        let task = world.trial_reading(0).unwrap();
        let living = || {
            wing.iter()
                .copied()
                .filter(|&i| world.entities.get(i).is_some_and(|e| e.hp > 0))
                .collect::<Vec<_>>()
        };
        // Waiting for ownership is too late: the wing can pursue all
        // the way into the enemy camp. React three seconds after the
        // same local contact cue the player sees. No invisible targeting.
        if first == "banner" && state == 0 {
            if contact.is_none() && task.hold_cue {
                contact = Some(world.tick);
            }
            if let Some(at) = contact {
                if world.tick == at + 3 * SIM_TPS {
                    let force = living();
                    assert!(!force.is_empty());
                    eprintln!(
                        "hold at first contact t{at} + 3s: {} recipients",
                        force.len()
                    );
                    orders.push(stance(&force, CombatStance::StandGround));
                }
                confirmed |= task.braced > 0 && !task.hold_cue;
            }
        }
        if world.tick.is_multiple_of(1200) || task.changed != state {
            eprintln!("{id} {first} t{} {task:?}", world.tick);
        }
        if task.changed != state {
            let status = serde_json::to_value(&task).unwrap();
            assert_eq!(status["path"], first);
            state = task.changed;
            let image = engine.capture_save().unwrap();
            let loaded = Engine::from_save(Arc::clone(&registry), image).unwrap();
            assert_eq!(engine.state_hash(), loaded.state_hash());
            assert_eq!(
                serde_json::to_value(loaded.world().trial_reading(0)).unwrap(),
                status
            );
            restored = Some(loaded);
            match id {
                "hearthford_push" => {
                    let force = living();
                    orders.push(stance(&force, CombatStance::Aggressive));
                    orders.push(advance(&force, 48, 70));
                }
                "hearthford_watch" => (),
                _ if first == "banner" => orders = std::mem::take(&mut convoy),
                _ => (),
            }
        }
        if world.game_over.is_some() {
            break;
        }
    }
    if first == "banner" {
        assert!(
            confirmed,
            "no confirmation of the wing's stand-ground order"
        );
    }
    let world = engine.world();
    let Some(SimEvent::GameOver {
        winner_team,
        reason,
        ..
    }) = &world.game_over
    else {
        panic!("no verdict")
    };
    eprintln!(
        "{id}/{first} t{} -> {reason} (team {winner_team})",
        world.tick
    );
    if first == "none" {
        assert_eq!(reason, "challenge_timeout");
        assert_eq!(*winner_team, 2);
    } else {
        assert_eq!(reason, "challenge");
        assert_eq!(*winner_team, 1);
        assert_eq!(engine.state_hash(), restored.unwrap().state_hash());
    }
    let tape = engine.export_replay().unwrap();
    let mut playback = open_replay(registry, (*world.map).clone(), &tape).unwrap();
    playback.install_gameplay_systems();
    play_replay(&mut playback, &tape, world.tick).unwrap();
    assert_eq!(engine.state_hash(), playback.state_hash());
    eprintln!(
        "verified replay {id} {first} t{} hash={:08x}",
        world.tick,
        engine.state_hash()
    );
}

#[test]
#[ignore = "full challenge and command replay"]
fn watch_both_flags() {
    run("hearthford_watch", "banner");
}
#[test]
#[ignore = "full challenge and command replay"]
fn market_first() {
    run("hearthford_relief", "road");
}
#[test]
#[ignore = "full challenge and command replay"]
fn bridge_first() {
    run("hearthford_relief", "banner");
}
#[test]
#[ignore = "full challenge and command replay"]
fn assault() {
    run("hearthford_push", "banner");
}
#[test]
#[ignore = "full challenge and command replay"]
fn timeout() {
    run("hearthford_watch", "none");
}
