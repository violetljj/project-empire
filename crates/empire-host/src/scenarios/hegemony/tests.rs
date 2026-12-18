use std::sync::OnceLock;

use empire_contracts::generated::{HegemonyProgress, SimEvent};
use empire_sim::engine::open_replay;

use super::*;
use crate::{
    blackwood::TEST_REGISTRY,
    runner::{MatchResult, OutcomeReason, SimRunner, WorldView},
};

const HOLD_TICKS: i32 = 80;

fn registry() -> Arc<ContentRegistry> {
    static REGISTRY: OnceLock<Arc<ContentRegistry>> = OnceLock::new();
    Arc::clone(
        REGISTRY.get_or_init(|| Arc::new(ContentRegistry::from_json(TEST_REGISTRY).unwrap())),
    )
}

fn clock(progress: &HegemonyProgress, route: Route) -> (bool, Option<i32>) {
    match route {
        Route::Economy => (
            progress.economy.threshold_met,
            progress.economy.countdown_ticks,
        ),
        Route::Diplomacy => (
            progress.diplomacy.threshold_met,
            progress.diplomacy.countdown_ticks,
        ),
    }
}

fn ledger_for(runner: &EngineRunner) -> serde_json::Value {
    let mut frame = WorldView {
        tick: runner.engine().world().tick,
        ..WorldView::default()
    };
    runner.write_view(&mut frame);
    let wire = crate::hud::HudState::for_frame(&frame, &[], None)
        .unwrap()
        .wire();
    let state: serde_json::Value = serde_json::from_str(&wire).unwrap();
    state["hegemony"].clone()
}

// The HUD ledger names the running clock as this seat's and carries the map's targets.
fn ledger_shows_own_clock(runner: &EngineRunner, route: Route) {
    let ledger = ledger_for(runner);
    let key = match route {
        Route::Economy => "economy",
        Route::Diplomacy => "diplomacy",
    };
    assert_eq!(ledger["clocks"][0]["playerId"], 0);
    assert_eq!(ledger["clocks"][0]["relation"], "own");
    assert_eq!(ledger["clocks"][0][key], HOLD_TICKS - 1);
    assert!(ledger["clocks"][0]["civ"].as_str().is_some_and(|civ| !civ.is_empty()));
    let hold = match route {
        Route::Economy => "economyHold",
        Route::Diplomacy => "diplomacyHold",
    };
    assert_eq!(ledger["targets"][hold], HOLD_TICKS);
}

fn exercise(name: &str) {
    let scene = Scene::named(name).unwrap();
    let mut runner = scene.runner(registry(), VictoryMode::Standard).unwrap();
    let mut first = None;
    for _ in 0..(LOSS_TICK + HOLD_TICKS as u32) {
        runner.tick(&[]);
        let world = runner.engine().world();
        let progress = world.hegemony_progress(0).unwrap();
        let (met, remaining) = clock(&progress, scene.route);
        let enemy = world.hegemony_progress(2).unwrap();
        assert_eq!(
            clock(&enemy, scene.route),
            (met, remaining),
            "rival's clock at {}",
            world.tick
        );
        assert_eq!(met, remaining.is_some());
        if let Some(remaining) = remaining {
            let start = *first.get_or_insert(world.tick);
            if world.tick == start {
                ledger_shows_own_clock(&runner, scene.route);
            }
            assert_eq!(remaining, HOLD_TICKS - 1 - (world.tick - start) as i32);
            match scene.route {
                Route::Economy => {
                    assert_eq!(progress.economy.guarded_trade_routes, 1);
                    assert_eq!(enemy.economy.guarded_trade_routes, 0);
                }
                Route::Diplomacy => {
                    assert_eq!(progress.diplomacy.controlled_regions, 3);
                    assert_eq!(world.players[&1].overlord_id, Some(0));
                }
            }
            assert_eq!(world.game_over.is_some(), remaining == 0);
        } else {
            assert!(first.is_none() || (scene.loss && world.tick > LOSS_TICK));
        }
        if world.game_over.is_some() {
            break;
        }
    }
    let first = first.expect("the orders must start a countdown");
    assert!(first < LOSS_TICK);
    let world = runner.engine().world();
    let progress = world.hegemony_progress(0).unwrap();
    if scene.loss {
        assert_eq!(clock(&progress, scene.route), (false, None));
        assert!(world.game_over.is_none() && world.tick > first + HOLD_TICKS as u32);
        if scene.route == Route::Economy {
            assert_eq!(
                (
                    progress.economy.guarded_trade_routes,
                    progress.economy.held_ticks
                ),
                (0, 0)
            );
        } else {
            assert!(world.players[&1].defeated);
            assert_eq!(progress.diplomacy.controlled_regions, 2);
        }
    } else {
        let expected = match scene.route {
            Route::Economy => "economic_hegemony",
            Route::Diplomacy => "diplomatic_hegemony",
        };
        assert!(
            matches!(&world.game_over, Some(SimEvent::GameOver { winner_team: 1, reason, .. }) if reason == expected)
        );
        assert!(!world.players[&3].defeated && world.mutually_allied(0, 3));
    }

    // Replay from a teammate's seat to check both the command tape and the host's final result.
    let doc = runner.engine().export_replay().unwrap();
    let mut playback = open_replay(registry(), (*world.map).clone(), &doc).unwrap();
    playback.install_gameplay_systems();
    let mut ally = EngineRunner::new(playback, 3);
    let mut tape = doc.command_log.iter().peekable();
    for tick in 0..world.tick {
        let batch = tape.next_if(|batch| batch.tick == tick);
        ally.tick(batch.map_or(&[], |batch| batch.commands.as_slice()));
    }
    assert!(tape.next().is_none());
    assert_eq!(runner.engine().state_hash(), ally.engine().state_hash());
    let mut view = WorldView::default();
    ally.write_view(&mut view);
    if scene.loss {
        assert!(view.outcome.is_none());
    } else {
        let outcome = view.outcome.expect("allies see the victory");
        assert_eq!(outcome.result, MatchResult::Victory);
        assert_eq!(
            outcome.reason,
            match scene.route {
                Route::Economy => OutcomeReason::EconomicHegemony,
                Route::Diplomacy => OutcomeReason::DiplomaticHegemony,
            }
        );
    }
}

#[test]
fn hegemony_economy_guarded_route_wins() {
    exercise("hegemony_economy");
}

#[test]
fn hegemony_economy_withdrawing_the_guard_resets_the_clock() {
    exercise("hegemony_economy_loss");
}

#[test]
fn hegemony_diplomacy_vassal_home_wins_only_in_standard() {
    exercise("hegemony_diplomacy");
    let mut conquest = Scene::named("hegemony_diplomacy")
        .unwrap()
        .runner(registry(), VictoryMode::Conquest)
        .unwrap();
    for _ in 0..(HOLD_TICKS + 12) {
        conquest.tick(&[]);
        let world = conquest.engine().world();
        assert_eq!(
            clock(&world.hegemony_progress(0).unwrap(), Route::Diplomacy),
            (false, None)
        );
        assert!(world.game_over.is_none());
    }
    assert_eq!(
        conquest
            .engine()
            .world()
            .hegemony_progress(0)
            .unwrap()
            .diplomacy
            .controlled_regions,
        3
    );
}

#[test]
fn nonstandard_modes_hide_unwinnable_hegemony_targets_from_the_hud() {
    for mode in [VictoryMode::Conquest, VictoryMode::Regicide] {
        let runner = Scene::named("hegemony_economy")
            .unwrap()
            .runner(registry(), mode)
            .unwrap();
        assert!(runner.engine().world().hegemony_targets().is_none());
        assert!(ledger_for(&runner).is_null());
    }
}

#[test]
fn hegemony_diplomacy_losing_the_vassal_resets_the_clock() {
    exercise("hegemony_diplomacy_loss");
}
