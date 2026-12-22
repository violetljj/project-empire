use std::sync::Arc;

use super::*;
use crate::{
    content::ContentRegistry,
    economy::{EconomySystem, world_helpers::placement},
    engine::{Engine, MatchConfig},
    nav::MovementSystem,
};
use empire_contracts::generated::{RulesetId, SIM_TPS, SimCommand, TerrainType};

struct Block {
    engine: Engine,
    cart: u32,
    market: u32,
    west: u32,
    east: u32,
}

fn spawn(w: &mut World, def: &str, x: i32, y: i32) -> u32 {
    w.spawn_entity_at_tile(&placement(def.into(), 0, x, y), true)
        .unwrap()
}

fn block(river: bool) -> Block {
    let mut fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../../fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.map.placements.clear();
    config.map.player_starts.clear();
    if river {
        for y in 0..config.map.height {
            config.map.terrain[(y * config.map.width + 17) as usize] = TerrainType::DeepWater;
        }
    }
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.add_system(EconomySystem::default());
    engine.add_system(MovementSystem::default());
    let w = engine.world_mut();
    let city = w.residents.as_mut().unwrap();
    city.rules.settlement_scan_ticks = 1;
    city.rules.idle_walk = None;
    w.players.get_mut(&0).unwrap().resources.food = 1000;
    spawn(w, "town_center", 13, 13);
    let market = spawn(w, "market", 14, 8);
    let west = spawn(w, "house", 11, 7);
    let east = spawn(w, "house", 18, 7);
    spawn(w, "villager", 10, 7);
    spawn(w, "villager", 20, 7);
    let cart = spawn(w, "trade_cart", 13, 9);
    Block {
        engine,
        cart,
        market,
        west,
        east,
    }
}

fn home(w: &World, id: u32) -> &House {
    &w.residents.as_ref().unwrap().homes[&id]
}

#[test]
fn one_paid_return_advances_only_the_connected_home_and_stops_when_trade_is_cut() {
    let Block {
        mut engine,
        cart,
        market,
        west,
        east,
    } = block(true);
    let partner = engine
        .world_mut()
        .spawn_entity_at_tile(&placement("neutral_market".into(), -1, 1, 8), true)
        .unwrap();
    let order = SimCommand::Trade {
        player_id: 0,
        queued: None,
        entity_ids: vec![cart],
        target_market_id: partner as i32,
    };
    engine.step(&[order]);
    let w = engine.world();
    assert_eq!(
        w.entities.get(cart).unwrap().trade_home_market_id,
        Some(market)
    );
    assert!(home(w, west).needs.is_empty() && home(w, east).needs.is_empty());
    let initial_gold = w.players[&0].resources.gold;
    let mut paid = 0;
    for _ in 0..360 {
        let w = engine.world();
        let cargo = w.entities.get(cart).unwrap().trade_gold_carried;
        if paid > 0 && cargo == 0 {
            break;
        }
        paid = cargo;
        assert_eq!(home(w, west).upgrade_ticks, home(w, east).upgrade_ticks);
        engine.step(&[]);
    }
    let w = engine.world();
    assert!(paid >= VALUE_PER_SHARE);
    let receipt = w.players[&0].resources.gold - initial_gold;
    assert!(receipt >= VALUE_PER_SHARE);
    assert_eq!(w.entities.get(cart).unwrap().trade_gold_carried, 0);
    let gap = |w: &World| home(w, west).upgrade_ticks - home(w, east).upgrade_ticks;
    assert_eq!(gap(w), 3 * SIM_TPS);
    let city = w.residents.as_ref().unwrap();
    let credit = city.entity_view(west).market_receipt.unwrap();
    assert_eq!(credit.building_id, market);
    assert_eq!(credit.advanced_ticks, gap(w) as i32);
    assert_eq!(credit.benefit, Benefit::Upgrade);
    assert!(city.entity_view(west).receipt_steps.is_some_and(|n| n >= 0));
    assert_eq!(city.entity_view(east).receipt_steps, None);
    assert!(city.entity_view(east).market_receipt.is_none());
    eprintln!(
        "market return: t={} received={} upgrade ticks west={} east={}",
        w.tick,
        receipt,
        home(w, west).upgrade_ticks,
        home(w, east).upgrade_ticks
    );
    engine.world_mut().kill_entity(partner);
    // Play through the first real expansion. The broken route must not keep
    // accruing bonuses, nor take away the work done on the one paid trip.
    let first_tier = engine.world().residents.as_ref().unwrap().rules.tiers[0];
    let mut expanded = [None; 2];
    for _ in 0..first_tier.upgrade_ticks {
        engine.step(&[]);
        let w = engine.world();
        for (when, id) in expanded.iter_mut().zip([west, east]) {
            if home(w, id).tier > 0 {
                when.get_or_insert(w.tick);
            }
        }
        if expanded[1].is_some() {
            break;
        }
    }
    let [west_tick, east_tick] = expanded.map(Option::unwrap);
    assert_eq!(east_tick - west_tick, 3 * SIM_TPS);
    eprintln!("first expansion after cutoff: west t={west_tick} east t={east_tick}");
}

#[test]
fn a_bridge_opens_the_back_street_and_a_barricade_closes_it_again() {
    let Block {
        mut engine,
        cart,
        market,
        east,
        ..
    } = block(true);
    engine.step(&[]);
    let w = engine.world_mut();
    w.entities.get_mut(cart).unwrap().trade_home_market_id = Some(market);
    let before = home(w, east).upgrade_ticks;
    Residents::settle_market(w, cart, 90);
    assert_eq!(home(w, east).upgrade_ticks, before);
    w.nav.stamp_bridge(17, 7, 1, 1, 1);
    Residents::settle_market(w, cart, 90);
    assert_eq!(home(w, east).upgrade_ticks, before + 60);
    w.nav.stamp_obstacle(17, 7, 1, 1, 1, None);
    Residents::settle_market(w, cart, 90);
    assert_eq!(home(w, east).upgrade_ticks, before + 60);
}

#[test]
fn three_occupied_frontages_share_a_bounded_tax_clock_not_free_gold() {
    let Block {
        mut engine,
        cart,
        market,
        ..
    } = block(false);
    let w = engine.world_mut();
    for y in [4, 11] {
        spawn(w, "house", 11, y);
        spawn(w, "villager", 10, y);
        spawn(w, "villager", 10, y + 1);
    }
    spawn(w, "villager", 10, 8);
    spawn(w, "villager", 20, 8);
    engine.step(&[]);
    let w = engine.world_mut();
    w.entities.get_mut(cart).unwrap().trade_home_market_id = Some(market);
    for house in w.residents.as_mut().unwrap().homes.values_mut() {
        house.tier = 2;
        house.tax_ticks = 0;
    }
    let stock = w.players[&0].resources.gold;
    Residents::settle_market(w, cart, 900);
    let mut taxes: Vec<_> = w
        .residents
        .as_ref()
        .unwrap()
        .homes
        .values()
        .map(|h| h.tax_ticks)
        .collect();
    taxes.sort_unstable();
    assert_eq!(taxes, [0, 200, 200, 200]);
    assert_eq!(w.players[&0].resources.gold, stock);
    for _ in 0..10 * SIM_TPS {
        engine.step(&[]);
    }
    // Three tier-three homes collected their usual payment ten seconds
    // early; the fourth still has half its normal period remaining.
    assert_eq!(engine.world().players[&0].resources.gold - stock, 12);
}

#[test]
fn rebuilt_homes_start_fresh_and_recent_damage_delays_only_local_spending() {
    let Block {
        mut engine,
        cart,
        market,
        west,
        east,
    } = block(false);
    engine.step(&[]);
    let w = engine.world_mut();
    w.entities.get_mut(cart).unwrap().trade_home_market_id = Some(market);
    Residents::settle_market(w, cart, 90);
    assert!(home(w, west).upgrade_ticks >= 60);
    w.kill_entity(west);
    let rebuilt = spawn(w, "house", 11, 7);
    engine.step(&[]);
    let w = engine.world_mut();
    assert_eq!(home(w, rebuilt).upgrade_ticks, 0);
    let east_before = home(w, east).upgrade_ticks;
    w.entities.get_mut(rebuilt).unwrap().last_combat_tick = Some(w.tick as i32);
    Residents::settle_market(w, cart, 90);
    assert_eq!(home(w, rebuilt).upgrade_ticks, 0);
    assert_eq!(home(w, east).upgrade_ticks, east_before + 60);
    let calm = w.residents.as_ref().unwrap().rules.shelter_calm_ticks;
    for _ in 0..calm {
        engine.step(&[]);
    }
    let w = engine.world_mut();
    let baseline = home(w, rebuilt).upgrade_ticks;
    Residents::settle_market(w, cart, 90);
    assert_eq!(home(w, rebuilt).upgrade_ticks, baseline + 60);
}

#[test]
fn losses_favor_recovery_but_never_ignore_shelter_food_or_population_limits() {
    let Block {
        mut engine,
        cart,
        market,
        west,
        east,
    } = block(false);
    let lost = spawn(engine.world_mut(), "villager", 10, 8);
    engine.step(&[]);
    let w = engine.world_mut();
    w.entities.get_mut(cart).unwrap().trade_home_market_id = Some(market);
    let worker = w
        .residents
        .as_ref()
        .unwrap()
        .people
        .iter()
        .find(|(id, p)| **id != lost && p.home == Some(west))
        .map(|(&id, _)| id)
        .unwrap();
    w.kill_entity(lost);
    let before = home(w, west).birth_ticks;
    let east_before = home(w, east).birth_ticks;
    w.players.get_mut(&0).unwrap().resources.food = 0;
    Residents::settle_market(w, cart, 30);
    assert_eq!(home(w, west).birth_ticks, before);
    w.players.get_mut(&0).unwrap().resources.food = 1000;
    w.entities.get_mut(worker).unwrap().garrison_order = Some((market, 0));
    Residents::settle_market(w, cart, 30);
    assert_eq!(home(w, west).birth_ticks, before);
    assert_eq!(home(w, east).birth_ticks, east_before + 48);
    w.entities.get_mut(worker).unwrap().garrison_order = None;
    Residents::settle_market(w, cart, 15);
    assert_eq!(home(w, west).birth_ticks, before + 48);
    w.config.max_population_cap = Some(2);
    w.residents
        .as_mut()
        .unwrap()
        .homes
        .get_mut(&west)
        .unwrap()
        .birth_ticks = 479;
    Residents::settle_market(w, cart, 90);
    assert_eq!(home(w, west).birth_ticks, 480);
    engine.step(&[]);
    assert_eq!(engine.world().residents.as_ref().unwrap().people.len(), 2);
    assert_eq!(home(engine.world(), west).birth_ticks, 480);
}

#[test]
fn a_worker_can_rehouse_along_a_street_but_not_across_a_river() {
    use empire_contracts::generated::ResidentState;
    for river in [false, true] {
        let Block {
            mut engine,
            west,
            east,
            ..
        } = block(river);
        let w = engine.world_mut();
        let source = spawn(w, "house", 1, 4);
        let job = spawn(w, "lumber_camp", 14, 3);
        let who = spawn(w, "villager", 16, 4);
        let mut city = w.residents.take().unwrap();
        city.discover(w);
        city.homes
            .get_mut(&west)
            .unwrap()
            .needs
            .push(empire_contracts::generated::CityNeed::Food);
        for p in city.people.values_mut() {
            p.home = Some(source);
        }
        let worker = city.people.get_mut(&who).unwrap();
        worker.job = Some(job);
        worker.state = ResidentState::Working;
        let before = point(w.entities.get(who).unwrap());
        let stock = w.players[&0].resources.clone();
        city.settle_workers(w);
        assert_eq!(
            city.people[&who].home,
            Some(if river { source } else { east })
        );
        assert_eq!(city.people.len(), 3);
        assert_eq!(city.people[&who].job, Some(job));
        assert_eq!(point(w.entities.get(who).unwrap()), before);
        assert_eq!(w.players[&0].resources, stock);
        let receipt = city.entity_view(who).last_move;
        assert_eq!(
            receipt.map(|row| (row.origin, row.home, row.job, row.tick)),
            (!river).then_some((source, east, job, w.tick))
        );
        city.people.get_mut(&who).unwrap().job = None;
        assert!(city.entity_view(who).last_move.is_none());
    }
}

#[test]
fn a_fresh_move_order_overrides_yesterdays_address_even_on_a_census_tick() {
    use empire_contracts::generated::{EntityActionState, ResidentState, Vec2i};
    let mut engine = block(false).engine;
    let w = engine.world_mut();
    let home = spawn(w, "house", 1, 4);
    let job = spawn(w, "lumber_camp", 14, 3);
    let who = spawn(w, "villager", 16, 4);
    let mut city = w.residents.take().unwrap();
    city.discover(w);
    for p in city.people.values_mut() {
        p.home = Some(home);
    }
    let worker = city.people.get_mut(&who).unwrap();
    worker.job = Some(job);
    worker.state = ResidentState::Working;
    let actor = w.entities.get_mut(who).unwrap();
    actor.action = EntityActionState::Moving;
    actor.march_goal = Some(Vec2i {
        x: 19_500,
        y: 4_500,
    });
    w.tick = 20;
    city.advance(w);
    assert!(city.people[&who].working_elsewhere);
    assert_eq!(city.people[&who].job, Some(job));
    assert_eq!(city.people[&who].home, Some(home));
}
