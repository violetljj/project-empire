use super::*;
use crate::{
    content::ContentRegistry,
    economy::{EconomySystem, world_helpers::placement},
    engine::{Engine, MatchConfig},
};
use empire_contracts::generated::{RevealMode, SubvertMode};
use std::sync::Arc;

mod relief;

fn scene() -> Engine {
    let mut fixture: serde_json::Value =
        serde_json::from_str(include_str!("../fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    config.map.placements.clear();
    config.map.player_starts.clear();
    let mut rival = config.players[0].clone();
    rival.player_id = 1;
    rival.team = 1;
    config.players.push(rival);
    let pack: serde_json::Value = serde_json::from_slice(include_bytes!(
        "../../../../../packages/data/src/packs/desktop/content.json"
    ))
    .unwrap();
    let civs = pack["triggers"]
        .as_array()
        .unwrap()
        .iter()
        .flat_map(|t| t["actions"].as_array().unwrap())
        .find(|a| a["type"] == "civilization_mechanics")
        .unwrap()["params"]["civilizations"]
        .as_object()
        .unwrap();
    config.players[0].civ_id = civs
        .iter()
        .find(|(_, c)| !c["mechanics"]["subvert"].is_null())
        .unwrap()
        .0
        .clone();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.add_system(EconomySystem::default());
    engine
}

fn add(w: &mut World, def: &str, owner: i32, x: i32, y: i32) -> u32 {
    w.spawn_entity_at_tile(&placement(def.into(), owner, x, y), true)
        .unwrap()
}

fn trade(player_id: i32, cart: u32, post: u32) -> SimCommand {
    SimCommand::Trade {
        player_id,
        queued: None,
        entity_ids: vec![cart],
        target_market_id: post as i32,
    }
}

#[test]
fn buying_a_trading_post_opens_the_buyers_route_and_cancels_enemy_cargo() {
    let mut engine = scene();
    let w = engine.world_mut();
    let market = add(w, "market", 0, 2, 15);
    add(w, "market", 1, 2, 2);
    let post = add(w, "neutral_market", -1, 16, 8);
    let buyer = add(w, "trade_cart", 0, 15, 9);
    let rival = add(w, "trade_cart", 1, 15, 8);
    w.players.get_mut(&0).unwrap().resources.gold = 1_000;
    w.update_fog();
    engine.step(&[trade(1, rival, post)]);
    assert!(
        engine
            .world()
            .entities
            .get(rival)
            .unwrap()
            .trade_gold_carried
            > 0
    );

    engine.step(&[
        SimCommand::Subvert {
            player_id: 0,
            queued: None,
            mode: SubvertMode::RecruitBuilding,
            target_entity_id: Some(post),
            target_player_id: None,
            patron_player_id: None,
        },
        trade(0, buyer, post),
    ]);
    let w = engine.world();
    let remote = w.entities.get(post).unwrap();
    assert_eq!(remote.owner_id, 0);
    assert!(!has_trade_route(w, 1, remote));
    let old = w.entities.get(rival).unwrap();
    assert_eq!(old.action, Action::Idle);
    assert!(old.trade_leg.is_none() && old.trade_remote_market_id.is_none());
    assert_eq!(old.trade_gold_carried, 0);
    let active = w.entities.get(buyer).unwrap();
    assert_eq!(active.trade_home_market_id, Some(market));
    assert_eq!(active.trade_remote_market_id, Some(post));
    assert!(active.trade_gold_carried > 0);
}

#[test]
fn a_waystation_is_not_an_origin_and_short_routes_stay_illegal() {
    let mut engine = scene();
    let w = engine.world_mut();
    let station = add(w, "trade_waystation", 0, 17, 6);
    let remote = add(w, "neutral_market", 0, 2, 6);
    assert!(!has_trade_route(w, 0, w.entities.get(remote).unwrap()));
    add(w, "market", 0, 12, 6);
    assert!(!has_trade_route(w, 0, w.entities.get(station).unwrap()));
    assert!(has_trade_route(w, 0, w.entities.get(remote).unwrap()));
    let market = add(w, "market", 0, 3, 13);
    let destinations: Vec<_> = trade_homes(w, 0, w.entities.get(station).unwrap())
        .map(|e| e.id)
        .collect();
    assert_eq!(destinations, [market]);
}

#[test]
fn a_captured_waystation_does_not_unlock_direct_resource_exchange() {
    let mut engine = scene();
    let w = engine.world_mut();
    add(w, "trade_waystation", 0, 17, 6);
    add(w, "market", 1, 3, 13);
    w.players.get_mut(&0).unwrap().resources.gold = 1_000;
    let buy = |w: &mut World| {
        market_trade(
            w,
            0,
            ResourceType::Stone,
            SimCommandMarketTradeAction::Buy,
            100,
        )
    };
    let initial = w.players[&0].resources.clone();
    let prices = w.market_prices.clone();
    assert!(market_quotes(w, 0).is_none());
    buy(w);
    assert_eq!(w.players[&0].resources, initial);
    assert_eq!(w.market_prices, prices);
    add(w, "market", 0, 2, 3);
    let (ask, _) = market_quotes(w, 0).unwrap();
    assert_eq!(w.market_prices, prices);
    buy(w);
    assert_eq!(w.players[&0].resources.stone, initial.stone + 100);
    assert_eq!(w.players[&0].resources.gold, initial.gold - ask.stone);
}

#[test]
fn same_tick_fills_use_execution_prices_and_never_merge_another_seats_wallet() {
    use SimCommandMarketTradeAction::{Buy, Sell};
    let mut engine = scene();
    let w = engine.world_mut();
    add(w, "market", 0, 2, 15);
    add(w, "market", 1, 2, 2);
    for owner in [0, 1] {
        w.players.get_mut(&owner).unwrap().resources.gold = 1_000;
    }
    w.analytics = Some(crate::engine::MatchTracker::new(w));
    let before = w.players[&0].resources.clone();
    market_trade(w, 1, ResourceType::Wood, Buy, 100);
    let ask = market_quotes(w, 0).unwrap().0.wood;
    market_trade(w, 0, ResourceType::Wood, Buy, 100);
    let (gross, bid) = market_quotes(w, 0).unwrap();
    market_trade(w, 0, ResourceType::Wood, Sell, 100);
    let account = w.analytics.as_ref().unwrap().treasury(0).unwrap();
    assert_eq!(account.sales.len(), 2);
    let (first, second) = (&account.sales[0].2, &account.sales[1].2);
    assert_eq!((first.gold, first.units), (-ask, 100));
    assert_eq!((second.gold, second.units), (bid.wood, -100));
    assert_eq!(second.gold + second.tax + second.spread, gross.wood);
    assert_eq!(account.spot.wood, 0);
    assert_eq!(account.spot_in.wood, 100);
    assert_eq!(account.spot_in.gold, i64::from(bid.wood));
    assert_eq!(
        account.spot.gold,
        i64::from(w.players[&0].resources.gold - before.gold)
    );
    let hash = engine.state_hash();
    let w = engine.world_mut();
    market_trade(w, 0, ResourceType::Stone, Buy, 1);
    let tracker = w.analytics.as_ref().unwrap();
    let rejected = &tracker.treasury(0).unwrap().sales.back().unwrap().2;
    assert_eq!(
        (rejected.units, rejected.gold, rejected.reason),
        (0, 0, Some("lot"))
    );
    assert_eq!(tracker.treasury(1).unwrap().sales.len(), 1);
    assert_eq!(engine.state_hash(), hash);
}

/// A parked screen at the elbow between a wood yard and a house used
/// to pin a returning caravan forever (#82128, 111 retries in 67s).
#[test]
fn cargo_can_reach_another_market_face_but_never_cash_out_through_a_wall() {
    use empire_contracts::generated::{CombatStance, Vec2i};
    for sealed in [false, true] {
        let mut engine = scene();
        engine.add_system(crate::nav::MovementSystem::default());
        let w = engine.world_mut();
        let home = add(w, "market", 0, 13, 8);
        let post = add(w, "neutral_market", -1, 2, 17);
        let cart = add(w, "trade_cart", 0, 12, 13);
        let guard = add(w, "halberdier", 0, 12, 11);
        let rank = w.entities.get_mut(guard).unwrap();
        rank.stance = CombatStance::StandGround;
        rank.frozen_locked = true;
        w.nav.stamp_obstacle(10, 12, 2, 2, 1, None);
        w.nav.stamp_obstacle(13, 12, 2, 2, 1, None);
        if sealed {
            w.nav.stamp_obstacle(12, 14, 1, 1, 1, None);
        }
        let wagon = w.entities.get_mut(cart).unwrap();
        wagon.action = Action::Trading;
        wagon.trade_home_market_id = Some(home);
        wagon.trade_remote_market_id = Some(post);
        wagon.trade_leg = Some("to_home".into());
        wagon.trade_gold_carried = 85;
        wagon.replace_waypoints(vec![
            Vec2i { x: 12500, y: 11500 },
            Vec2i { x: 13500, y: 11500 },
        ]);
        w.update_fog();
        let gold = w.players[&0].resources.gold;
        let mut delivered = false;
        for _ in 0..550 {
            engine.step(&[]);
            let w = engine.world();
            let rank = w.entities.get(guard).unwrap();
            assert_eq!((rank.x, rank.y), (12500, 11500));
            let wagon = w.entities.get(cart).unwrap();
            assert_eq!(wagon.action, Action::Trading);
            assert_eq!(wagon.trade_home_market_id, Some(home));
            assert_eq!(wagon.trade_remote_market_id, Some(post));
            if wagon.trade_leg.as_deref() == Some("to_remote") {
                assert_eq!(wagon.trade_gold_carried, 0);
                assert_eq!(w.players[&0].resources.gold, gold + 85);
                delivered = true;
                break;
            }
            assert_eq!(wagon.trade_gold_carried, 85);
            assert_eq!(w.players[&0].resources.gold, gold);
        }
        assert_eq!(delivered, !sealed);
    }
}
