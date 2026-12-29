use super::*;
use crate::{
    blackwood,
    hud::HudState,
    runner::{SimRunner, WorldView},
};
use empire_contracts::generated::{WorkplaceOutput, WorkplaceStopReason};
use empire_sim::engine::{open_replay, play_replay};

fn observe(game: &mut EngineRunner, tick: u32) -> WorldView {
    while game.engine().world().tick < tick {
        game.tick(&[]);
        assert!(game.engine().world().game_over.is_none());
    }
    let mut frame = WorldView {
        tick,
        ..Default::default()
    };
    game.write_view(&mut frame);
    frame
}

fn receipts(frame: &WorldView, market: u32, after: u32) -> Vec<u32> {
    frame
        .city_entities
        .iter()
        .filter_map(|(&id, detail)| {
            let receipt = detail.market_receipt.as_ref()?;
            (receipt.building_id == market && receipt.tick > after && receipt.advanced_ticks > 0)
                .then_some(id)
        })
        .collect()
}

fn caravan(frame: &WorldView, selected: &[u32]) -> serde_json::Value {
    let hud = HudState::for_frame(frame, selected, None).unwrap();
    let wire: serde_json::Value = serde_json::from_str(&hud.wire()).unwrap();
    wire["settlement"]["caravan"].clone()
}

#[test]
fn one_street_loses_a_wagon_and_reopens_after_real_peace() {
    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    let mut game = showcase(registry, config).unwrap();
    let world = game.engine().world();
    let wood = world.players[&0].resources.wood;
    let carts = company(world, 0, "trade_cart");
    assert!(company(world, 0, "market").is_empty());
    let soldiers = company(world, 0, "spearman");
    let home = world.map.player_starts[0].tile_x * MILLI_TILE;
    assert!(
        soldiers
            .iter()
            .all(|id| world.entities.get(*id).unwrap().x < home)
    );
    let foundation = observe(&mut game, 1);
    assert!(caravan(&foundation, &carts[..1]).is_null());
    let world = game.engine().world();
    let market = company(world, 0, "market")[0];
    assert!(!world.entities.get(market).unwrap().is_complete);
    assert!(world.players[&0].resources.wood < wood);

    let outbound = observe(&mut game, TRADE + 1);
    assert!(caravan(&outbound, &[]).is_null());
    assert!(caravan(&outbound, &carts).is_null());
    assert_eq!(
        caravan(&outbound, &carts[..1]),
        serde_json::json!({"id": carts[0], "loaded": false})
    );
    let loaded = (TRADE + SIM_TPS..RAID)
        .step_by(SIM_TPS as usize)
        .map(|tick| observe(&mut game, tick))
        .find(|view| caravan(view, &carts[..1])["loaded"].as_bool() == Some(true))
        .expect("the first cart really picks up cargo before the raid");
    let wagon = game.engine().world().entities.get(carts[0]).unwrap();
    assert!(wagon.trade_gold_carried > 0);
    let door = |frame: &WorldView| {
        frame
            .player_view
            .as_ref()?
            .own_entities
            .iter()
            .find(|e| e.id == carts[0])?
            .receiving_market
    };
    assert_eq!(door(&outbound), None);
    assert_eq!(door(&loaded), Some(market));
    assert_ne!(caravan(&loaded, &carts[1..])["id"], carts[0]);
    // Clearing the aisle now leaves time for another delivery.
    // Check individual unloads, not just a higher number on the HUD.
    let mut trips = Vec::new();
    let mut received = WorldView::default();
    for _ in game.engine().world().tick..RAID {
        game.tick(&[]);
        let world = game.engine().world();
        assert!(world.game_over.is_none());
        let account = world.analytics.as_ref().unwrap().treasury(0).unwrap();
        if account.crossings as usize > trips.len() {
            let trip = account.last_crossing.unwrap();
            assert!(trip.crossed && trip.home == market && trip.amount > 0);
            trips.push(trip);
            assert_eq!(account.crossings as usize, trips.len());
            game.write_view(&mut received);
            assert!(received.deliveries.iter().any(|t| t.cart == trip.cart
                && t.home == market
                && t.amount == trip.amount
                && t.tick == trip.tick));
            // WorldView.tick is stamped by the host mailbox, not write_view.
            assert_eq!(received.player_view.as_ref().unwrap().tick, trip.tick + 1);
        }
    }
    assert_eq!(trips.len(), 3);
    assert!(carts.iter().all(|id| trips.iter().any(|t| t.cart == *id)));
    let open = observe(&mut game, RAID);
    let world = game.engine().world();
    let ledger = world.analytics.as_ref().unwrap().treasury(0).unwrap();
    assert_eq!(ledger.crossings, 3);
    let paid = ledger.caravans.gold;
    assert_eq!(paid, trips.iter().map(|t| i64::from(t.amount)).sum::<i64>());
    assert!(paid > 0 && world.entities.get(market).unwrap().is_complete);
    let hud = HudState::for_frame(&open, &[], None).unwrap();
    let wire: serde_json::Value = serde_json::from_str(&hud.wire()).unwrap();
    let breakdown = &wire["harvest"]["flow"]["gold"]["endpoints"];
    assert_eq!(breakdown["sameCount"], 0);
    assert_eq!(breakdown["crossCount"], ledger.crossings);
    assert_eq!(breakdown["crossAmount"], paid);
    let benefited = receipts(&open, market, TRADE);
    assert!(!benefited.is_empty());
    let last_cargo = world.entities.get(carts[1]).unwrap().trade_gold_carried;
    assert!(last_cargo > 0);

    let attack = observe(&mut game, OFFER + 1);
    let world = game.engine().world();
    let survivors = company(world, 0, "trade_cart");
    assert_eq!(survivors, [carts[0]]);
    // The second wagon unloads its return cargo before it is lost. Only
    // that wagon may earn the extra payment during the raid.
    let ledger = world.analytics.as_ref().unwrap().treasury(0).unwrap();
    let last = ledger.last_crossing.unwrap();
    assert_eq!(ledger.crossings, 4);
    assert!((RAID..RELIEF).contains(&last.tick));
    assert_eq!(
        (last.cart, last.home, last.amount),
        (carts[1], market, last_cargo)
    );
    let halted = paid + i64::from(last_cargo);
    assert_eq!(ledger.caravans.gold, halted);
    assert!(
        soldiers
            .iter()
            .any(|id| world.entities.get(*id).is_some_and(|u| u.x > home))
    );
    assert!(company(world, 1, "knight").len() < 4);
    let sheltered = attack
        .city_player
        .as_ref()
        .unwrap()
        .resident_counts
        .sheltered;
    assert!(sheltered > 0);
    let stopped: Vec<u32> = attack
        .city_entities
        .iter()
        .filter_map(|(&id, work)| {
            (work.output == Some(WorkplaceOutput::Stopped)
                && work.stop_reason == Some(WorkplaceStopReason::Sheltered))
            .then_some(id)
        })
        .collect();
    assert_eq!(stopped.len(), 3);
    let offer = &world.terms_offers[&1];
    assert_eq!((offer.from_player_id, offer.to_player_id), (1, 0));
    let terms = offer.regional_terms.as_ref().unwrap();
    assert!(
        terms
            .tribute_by_region
            .as_ref()
            .unwrap()
            .iter()
            .any(|t| t.region_id == "forest_post" && t.gold > 0)
    );

    observe(&mut game, ACCEPT + 1);
    let world = game.engine().world();
    assert!(empire_sim::rules::has_truce(
        &world.players[&0],
        1,
        world.tick
    ));
    let before = world.players[&0].resources.clone();

    // Peace alone doesn't issue a trade order to the surviving cart.
    observe(&mut game, RETURN);
    let world = game.engine().world();
    let ledger = world.analytics.as_ref().unwrap().treasury(0).unwrap();
    assert_eq!((ledger.crossings, ledger.caravans.gold), (4, halted));

    let revived = observe(&mut game, RETURN + 25 * SIM_TPS);
    assert_eq!(
        revived
            .city_player
            .as_ref()
            .unwrap()
            .resident_counts
            .sheltered,
        0
    );
    assert!(
        stopped
            .iter()
            .all(|id| revived.city_entities[id].output == Some(WorkplaceOutput::Normal))
    );
    let engine = game.engine();
    let world = engine.world();
    let after = &world.players[&0].resources;
    assert!(after.food > before.food && after.wood > before.wood);
    let ledger = world.analytics.as_ref().unwrap().treasury(0).unwrap();
    let reopened = ledger.last_crossing.unwrap();
    assert!(ledger.caravans.gold > halted);
    assert!(reopened.tick >= RETURN && reopened.amount > 0);
    assert_eq!((reopened.cart, reopened.home), (carts[0], market));
    let restored = receipts(&revived, market, RETURN);
    assert!(restored.iter().any(|id| benefited.contains(id)));
    let tape = engine.export_replay().unwrap();
    let mut playback =
        open_replay(Arc::clone(&world.registry), (*world.map).clone(), &tape).unwrap();
    playback.install_gameplay_systems();
    play_replay(&mut playback, &tape, world.tick).unwrap();
    assert_eq!(engine.state_hash(), playback.state_hash());
    eprintln!(
        "street market={market} carts={carts:?} sheltered={sheltered} reopened={stopped:?} homes={restored:?} paid={paid}->{halted}@{}->{}@{} hash={:08x}",
        last.tick,
        ledger.caravans.gold,
        reopened.tick,
        engine.state_hash()
    );
}
