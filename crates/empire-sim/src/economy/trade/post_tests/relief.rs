use super::*;
use ResourceType::{Stone, Wood};
use SimCommandMarketTradeAction::{Buy, Sell};

fn quote(w: &World, owner: i32) -> Option<i32> {
    w.residents
        .as_ref()
        .unwrap()
        .local_view(w, owner)
        .relief_wood_gold
}

fn order() -> SimCommand {
    SimCommand::MarketTrade {
        player_id: 0,
        queued: None,
        resource: Wood,
        action: Buy,
        amount: 100,
    }
}

fn lost() -> Engine {
    let mut engine = scene();
    let w = engine.world_mut();
    add(w, "town_center", 0, 2, 3);
    add(w, "town_center", 1, 15, 15);
    let yard = add(w, "lumber_camp", 0, 3, 12);
    for p in w.players.values_mut() {
        p.resources.wood = 25;
        p.resources.gold = 500;
    }
    engine.step(&[]);
    assert_eq!(quote(engine.world(), 0), None);
    engine.world_mut().kill_entity(yard);
    engine.step(&[]);
    assert_eq!(quote(engine.world(), 1), None);
    assert_eq!(quote(engine.world(), 0), Some(100));
    engine
}

#[test]
fn a_lost_workshop_buys_one_paid_lot_not_a_market() {
    let mut engine = lost();
    let w = engine.world_mut();
    let before = w.players[&0].resources.clone();
    for (goods, side, amount) in [
        (Wood, Sell, 100),
        (Stone, Buy, 100),
        (Wood, Buy, 200),
        (Wood, Buy, 50),
    ] {
        market_trade(w, 0, goods, side, amount);
        assert_eq!(w.players[&0].resources, before);
    }
    assert!(market_quotes(w, 0).is_none());
    w.players.get_mut(&0).unwrap().resources.gold = 99;
    market_trade(w, 0, Wood, Buy, 100);
    assert_eq!(quote(w, 0), Some(100));
    w.players.get_mut(&0).unwrap().resources.gold = 500;
    add(w, "market", 1, 11, 12);
    market_trade(w, 1, Wood, Buy, 100);
    assert_eq!(quote(w, 0), Some(103));
    // Replay after saving with an unspent ticket, and issue two orders on the same tick.
    let saved = engine.capture_save().unwrap();
    let mut resumed = Engine::from_save(engine.world().registry.clone(), saved).unwrap();
    for run in [&mut engine, &mut resumed] {
        assert_eq!(quote(run.world(), 0), Some(103));
        run.step(&[order(), order()]);
        let w = run.world();
        let stock = &w.players[&0].resources;
        assert_eq!(
            (stock.wood, stock.gold, w.market_prices.wood),
            (125, 397, 106)
        );
        assert_eq!(quote(w, 0), None);
        let w = run.world_mut();
        w.players.get_mut(&0).unwrap().resources.wood = 25;
        assert_eq!(quote(w, 0), None);
    }
    assert_eq!(engine.state_hash(), resumed.state_hash());
}

#[test]
fn a_foundation_sufficient_wood_or_ordinary_market_blocks_town_orders() {
    let mut engine = lost();
    let w = engine.world_mut();
    w.players.get_mut(&0).unwrap().resources.wood = 100;
    assert_eq!(quote(w, 0), None);
    w.players.get_mut(&0).unwrap().resources.wood = 0;
    let site = w
        .spawn_entity_at_tile(&placement("lumber_camp".into(), 0, 12, 3), false)
        .unwrap();
    assert_eq!(quote(w, 0), None);
    w.kill_entity(site);
    assert_eq!(quote(w, 0), Some(100));
    add(w, "market", 0, 14, 10);
    assert_eq!(quote(w, 0), None);
    assert!(w.residents.as_ref().unwrap().local_view(w, 0).wood_rebuild);
    assert_eq!(market_quotes(w, 0).unwrap().0.wood, 100);
}

#[test]
fn cancelling_an_unfinished_camp_does_not_unlock_or_recharge_a_town_order() {
    let mut engine = scene();
    let w = engine.world_mut();
    add(w, "town_center", 0, 2, 3);
    w.players.get_mut(&0).unwrap().resources.wood = 25;
    let yard = w
        .spawn_entity_at_tile(&placement("lumber_camp".into(), 0, 12, 3), false)
        .unwrap();
    engine.step(&[]);
    engine.world_mut().kill_entity(yard);
    engine.step(&[]);
    assert_eq!(quote(engine.world(), 0), None);
}
