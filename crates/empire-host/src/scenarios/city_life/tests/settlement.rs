//! Test the raid as seen by the *player*, including the serialized workforce
//! diagnostics. With --nocapture the lines are usable as WebView fixtures.
use super::*;
use crate::hud::HudState;

#[test]
fn checkpoint_keeps_the_score_but_cannot_replay_a_receipt() {
    use empire_contracts::generated::{ResourceType, SimCommand, SimCommandMarketTradeAction};
    use empire_sim::engine::MatchTracker;

    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    let mut game = create_runner("mercenary_market", registry, config).unwrap();
    game.tick(&[SimCommand::MarketTrade {
        player_id: 0,
        action: SimCommandMarketTradeAction::Buy,
        resource: ResourceType::Stone,
        amount: 100,
        queued: None,
    }]);
    let tracker = game.engine().world().analytics.as_ref().unwrap();
    assert_eq!(tracker.treasury(0).unwrap().sales[0].2.units, 100);
    // The native checkpoint format also handles the chronicle's pair keys.
    let bytes = rmp_serde::to_vec_named(tracker).unwrap();
    let loaded: MatchTracker = rmp_serde::from_slice(&bytes).unwrap();
    assert!(loaded.seat_totals(0).is_some());
    assert!(loaded.treasury(0).is_none());
}

#[test]
#[ignore = "Replay the scripted city_life raid through the real HUD wire"]
fn settlement_raid_receipts() {
    let mut runner = scene();
    let mut view = WorldView::default();
    let mut halted = BTreeSet::new();
    let mut returned = BTreeSet::new();
    let mut last = None;
    let mut stock = None;
    let mut peak = 0;
    let mut built = false;
    let mut taxed = false;
    for tick in 1..=WITHDRAW + SIM_TPS * 90 {
        runner.tick(&[]);
        if (tick + 10 * SIM_TPS < RAID_START && !tick.is_multiple_of(20 * SIM_TPS))
            || !tick.is_multiple_of(SIM_TPS / 2)
        {
            continue;
        }
        view.tick = tick;
        runner.write_view(&mut view);
        let frame = HudState::for_frame(&view, &[], None).unwrap();
        let wire: serde_json::Value = serde_json::from_str(&frame.wire()).unwrap();
        let budget = &wire["harvest"];
        if let Some(lines) = budget["flow"].as_object() {
            for (kind, row) in lines {
                let billed: i64 = ["route", "tax", "spot", "build", "other"]
                    .iter()
                    .map(|key| row[*key].as_i64().unwrap())
                    .sum();
                let deposits = budget["lastMinute"][kind].as_i64().unwrap();
                assert_eq!(row["net"], deposits + billed);
                built |= row["build"].as_i64().unwrap() < 0;
                taxed |= row["tax"].as_i64().unwrap() > 0;
            }
        }
        let jobs = wire["settlement"]["jobs"].as_array().unwrap();
        let held = wire["residentCounts"]["sheltered"].as_i64().unwrap();
        peak = peak.max(held);
        for post in jobs {
            let id = post["id"].as_u64().unwrap() as u32;
            let actual = &view.city_entities[&id];
            assert_eq!(post["assigned"], actual.workers.as_ref().unwrap().assigned);
            if post["stopReason"] == "sheltered" {
                assert_eq!(actual.stop_reason, Some(WorkplaceStopReason::Sheltered));
                halted.insert(id);
            }
            if tick > WITHDRAW && halted.contains(&id) && post["output"] == "normal" {
                returned.insert(id);
            }
        }
        if tick == WITHDRAW {
            stock = Some(runner.engine().world().players[&0].resources.clone());
        }
        let phase = (held > 0, halted.len(), returned.len());
        if last != Some(phase)
            || tick.is_multiple_of(20 * SIM_TPS)
            || tick == WITHDRAW + SIM_TPS * 90
        {
            println!("CITY_WIRE {}", frame.wire());
            last = Some(phase);
        }
    }
    let prior = stock.unwrap();
    let now = &runner.engine().world().players[&0].resources;
    println!(
        "CITY_RESULT peak={peak} halted={halted:?} returned={returned:?} built={built} taxed={taxed} food={} wood={}",
        now.food - prior.food,
        now.wood - prior.wood
    );
    assert!(peak > 0 && !halted.is_empty());
    assert_eq!(halted, returned);
    assert!(built && taxed);
    assert!(now.food > prior.food && now.wood > prior.wood);
}
