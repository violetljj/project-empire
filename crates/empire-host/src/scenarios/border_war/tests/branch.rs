//! One lost game, three interventions from the exact same film. All movement,
//! payments and flags come from gameplay. Never inject a treaty or edit time.
use std::{
    error::Error,
    fs,
    sync::{Arc, atomic::AtomicBool},
};

use empire_contracts::generated::{SIM_TPS, SimCommand, Vec2i};

use crate::{
    EngineRunner, blackwood,
    replay::review::Recording,
    runner::SimRunner,
    saves::{SaveStore, tests::TempDirectory},
};

fn advance(runner: &mut EngineRunner, target: u32) {
    while runner.engine().world().tick < target {
        assert!(!runner.match_ended(), "ended before {target}");
        runner.tick(&[]);
    }
    assert_eq!(runner.engine().world().tick, target);
}

fn verify_offer(runner: &EngineRunner, when: u32) {
    let offers = &runner.engine().world().terms_offers;
    assert_eq!(offers.len(), 1);
    let terms = offers[&1].regional_terms.as_ref().unwrap();
    let ceded = terms.cede_region_ids.as_deref().unwrap_or_default();
    let payments = terms.tribute_by_region.as_deref().unwrap_or_default();
    if when == 207 {
        assert!(ceded.is_empty());
        assert_eq!(payments.len(), 1);
        let tax = &payments[0];
        assert_eq!(tax.region_id, "east_gate");
        assert_eq!((tax.gold, tax.interval_ticks), (30, 400));
    } else {
        assert!(payments.is_empty());
        if when == 217 {
            assert_eq!(ceded, ["east_gate"]);
        } else {
            assert_eq!(ceded, ["west_bank", "east_gate"]);
        }
    }
}

fn verify_two_payments(store: &SaveStore, runner: &EngineRunner) -> Result<(), Box<dyn Error>> {
    store.write(
        "practice-quick".into(),
        None,
        false,
        &runner.capture_save()?,
    )?;
    let (_, image) = store.read("practice-quick")?;
    let registry = Arc::clone(&runner.engine().world().registry);
    let mut active = EngineRunner::from_save(registry, image)?;
    assert_eq!(active.engine().state_hash(), runner.engine().state_hash());
    for (tick, expected) in [
        (832, [150, 150]),
        (890, [180, 120]),
        (1232, [180, 120]),
        (1292, [210, 90]),
    ] {
        advance(&mut active, tick);
        let gold = [0, 1].map(|seat| active.engine().world().players[&seat].resources.gold);
        assert_eq!(gold, expected, "tribute at {tick}");
    }
    Ok(())
}

#[test]
fn half_a_second_changes_the_letter_without_rewriting_the_defeat() -> Result<(), Box<dyn Error>> {
    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY)?;
    assert_eq!(config.seed, 1000);
    let mut live = crate::scenarios::create_runner("border_exchange", registry, config)?;
    let registry = Arc::clone(&live.engine().world().registry);
    let mut film = Recording::start(&live).unwrap();
    for tick in 0..279 {
        let orders = (tick == 278).then_some(SimCommand::Resign {
            player_id: 0,
            queued: None,
        });
        film.orders(tick, orders.as_slice());
        live.tick(orders.as_slice());
        live.take_replay_commands(Vec::new());
        film.check(tick, live.state_hash());
        live.discard_events();
    }
    assert!(live.match_ended());
    film.finish(&live);
    let dir = TempDirectory::new()?;
    let store = SaveStore::new(dir.path().to_owned());
    let path = store.film_path();
    film.write(&path)?;
    let original = fs::read(&path)?;
    let cancel = AtomicBool::new(false);
    let mut branch_hash = None;
    for (when, reply, stop, east) in [
        (207, Some(433), 649, 1),
        (217, Some(447), 658, 0),
        (248, None, 649, 1),
    ] {
        let (source, info) = Recording::read(&path, &registry)?;
        assert_eq!(info.end_tick, 279);
        let journal = serde_json::to_value(info.moments)?;
        let loss = journal
            .as_array()
            .unwrap()
            .iter()
            .rev()
            .find(|m| m["kind"] == "lost")
            .unwrap();
        assert_eq!(loss["tick"], 187);
        let before = loss["tick"].as_u64().unwrap() as u32 - 5 * SIM_TPS;
        let (mut branch, _) = source.seek(registry.clone(), before, &cancel, |_| {})?;
        let hash = branch.engine().state_hash();
        assert_eq!(hash, *branch_hash.get_or_insert(hash));
        advance(&mut branch, when);
        let unit_ids = branch
            .engine()
            .world()
            .entities
            .iter()
            .filter(|e| e.owner_id == 0 && e.def_id == "spearman")
            .map(|e| e.id)
            .collect::<Vec<_>>();
        assert_eq!(unit_ids.len(), 3);
        branch.tick(&[SimCommand::Move {
            player_id: 0,
            queued: Some(false),
            entity_ids: unit_ids,
            target: Vec2i { x: 13240, y: 18911 },
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        }]);
        advance(&mut branch, 421);
        verify_offer(&branch, when);
        if let Some(tick) = reply {
            advance(&mut branch, tick);
            branch.tick(&[SimCommand::RespondTerms {
                player_id: 0,
                offer_id: 1,
                accept: true,
                queued: None,
            }]);
        }
        advance(&mut branch, stop);
        let world = branch.engine().world();
        for (i, expected) in [0, east].into_iter().enumerate() {
            let flag = world.witnessed_flag(0, i).unwrap();
            assert_eq!(
                (flag.owner, flag.controller),
                (Some(expected), Some(expected)),
                "departure {when}"
            );
        }
        if when == 207 {
            verify_two_payments(&store, &branch)?;
        }
        eprintln!(
            "branch {hash:08x} return {when} sign {reply:?} end {stop} world {:08x}",
            branch.engine().state_hash()
        );
    }
    let (source, info) = Recording::read(&path, &registry)?;
    let (original_end, playback) = source.seek(registry, info.end_tick, &cancel, |_| {})?;
    assert!(original_end.match_ended() && playback.finished(&original_end));
    assert_eq!(
        original_end.engine().state_hash(),
        live.engine().state_hash()
    );
    assert_eq!(fs::read(path)?, original);
    Ok(())
}
