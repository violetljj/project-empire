mod lead;

use std::sync::Arc;

use empire_contracts::generated::{MapEntityPlacement, PlayerStartSlot, RulesetId};
use serde_json::json;

use super::{super::config::EconomicThreshold, *};
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};

struct Fixture {
    engine: Engine,
    ledger: Hegemony,
    regions: Vec<Region>,
    cart: u32,
    market: u32,
}

impl Fixture {
    fn working_route() -> Self {
        let fixture: serde_json::Value =
            serde_json::from_str(include_str!("../../../economy/fixtures/settlement.json"))
                .unwrap();
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        config.map.placements.clear();
        config.map.player_starts = vec![PlayerStartSlot {
            player_index: 0,
            tile_x: 4,
            tile_y: 10,
        }];
        let width = config.map.width;
        let indices: Vec<_> = (0..width * config.map.height)
            .map(|tile| i32::from(tile % width >= width / 2))
            .collect();
        config.map.territory = Some(
            serde_json::from_value(json!({
                "tileRegionIndices": indices,
                "regions": [
                    {"id":"west","name":"West","captureTile":{"x":4,"y":10},
                     "values":[{"kind":"strategic_pass","tile":{"x":4,"y":10}}]},
                    {"id":"east","name":"East","captureTile":{"x":17,"y":10},
                     "values":[{"kind":"strategic_pass","tile":{"x":17,"y":10}}]}
                ]
            }))
            .unwrap(),
        );
        let registry = ContentRegistry::from_json(include_bytes!(
            "../../../../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap();
        let mut engine = Engine::new(Arc::new(registry), config).unwrap();
        let world = engine.world_mut();
        world.players.get_mut(&0).unwrap().resources.gold = 20_000;
        let mut spawn = |def_id: &str, tile_x, tile_y| {
            world
                .spawn_entity_at_tile(
                    &MapEntityPlacement {
                        def_id: def_id.into(),
                        owner_id: 0,
                        tile_x,
                        tile_y,
                        facing_milli_deg: 0,
                        footprint_tiles_x: None,
                        footprint_tiles_y: None,
                    },
                    true,
                )
                .unwrap()
        };
        let home = spawn("market", 2, 3);
        let market = spawn("market", 16, 3);
        let cart = spawn("trade_cart", 8, 8);
        let guards = [spawn("spearman", 4, 10), spawn("spearman", 17, 10)];
        let mut regions = world.territory.as_ref().unwrap().regions.clone();
        for (region, guard) in regions.iter_mut().zip(guards) {
            region.owner = Some(0);
            region.controller = Some(0);
            region.participants.push(guard);
        }
        let actor = world.entities.get_mut(cart).unwrap();
        actor.action = EntityActionState::Trading;
        actor.trade_home_market_id = Some(home);
        actor.trade_remote_market_id = Some(market);
        actor.trade_leg = Some("to_remote".into());
        let mut fixture = Self {
            engine,
            ledger: Hegemony::default(),
            regions,
            cart,
            market,
        };
        assert_eq!(fixture.step(), (0, 0));
        let actor = fixture.engine.world_mut().entities.get_mut(cart).unwrap();
        actor.x = 16_500;
        actor.trade_leg = Some("to_home".into());
        assert_eq!(fixture.step(), (1, 1));
        fixture
    }

    fn step(&mut self) -> (i32, i32) {
        let thresholds = HegemonyThresholds {
            economy: Some(EconomicThreshold {
                min_guarded_trade_routes: 1,
                min_wealth: 14_000,
                hold_ticks: 2400,
            }),
            min_region_permille: None,
            diplomatic_hold_ticks: None,
            diplomatic_lead_decay: None,
            diplomatic_council_tick: None,
        };
        self.ledger
            .step(self.engine.world(), &self.regions, Some(&thresholds), 500);
        let progress = &self.ledger.seats[&0];
        (progress.guarded_routes, progress.economic_ticks)
    }
}

#[test]
fn stopped_cart_cannot_keep_a_clock_with_stale_trade_fields() {
    let mut fixture = Fixture::working_route();
    let world = fixture.engine.world_mut();
    let cart = world.entities.get_mut(fixture.cart).unwrap();
    cart.action = EntityActionState::Idle;
    assert!(cart.trade_leg.is_some());
    assert_eq!(fixture.step(), (0, 0));
}

#[test]
fn intercepting_the_cart_or_destroying_a_market_stops_the_clock() {
    for intercept_cart in [true, false] {
        let mut fixture = Fixture::working_route();
        let target = if intercept_cart {
            fixture.cart
        } else {
            fixture.market
        };
        fixture.engine.world_mut().kill_entity(target);
        assert_eq!(fixture.step(), (0, 0));
    }
}

#[test]
fn a_stalled_cart_only_starts_counting_again_when_it_moves_or_trades() {
    let mut fixture = Fixture::working_route();
    assert_eq!(fixture.step(), (0, 0));
    fixture
        .engine
        .world_mut()
        .entities
        .get_mut(fixture.cart)
        .unwrap()
        .x -= 100;
    assert_eq!(fixture.step(), (1, 1));
    fixture
        .engine
        .world_mut()
        .entities
        .get_mut(fixture.cart)
        .unwrap()
        .trade_leg = Some("to_remote".into());
    assert_eq!(fixture.step(), (1, 2));
}

#[test]
fn audit_i_p1_19_same_occupied_corridor_is_not_two_half_routes() {
    let mut fixture = Fixture::working_route();
    // The eastern endpoint is guarded but only occupied. A second home in the
    // same western district must not convert this one half-route into a full one.
    fixture.regions[1].owner = Some(1);
    let world = fixture.engine.world_mut();
    let mut another = |def_id: &str, x| {
        world
            .spawn_entity_at_tile(
                &MapEntityPlacement {
                    def_id: def_id.into(),
                    owner_id: 0,
                    tile_x: x,
                    tile_y: 8,
                    footprint_tiles_x: None,
                    footprint_tiles_y: None,
                    facing_milli_deg: 0,
                },
                true,
            )
            .unwrap()
    };
    let home = another("market", 3);
    let cart = another("trade_cart", 8);
    let actor = world.entities.get_mut(cart).unwrap();
    actor.action = EntityActionState::Trading;
    actor.trade_home_market_id = Some(home);
    actor.trade_remote_market_id = Some(fixture.market);
    actor.trade_leg = Some("to_remote".into());
    fixture.step();
    let world = fixture.engine.world_mut();
    let actor = world.entities.get_mut(cart).unwrap();
    actor.x = 16_500;
    actor.trade_leg = Some("to_home".into());
    let first = world.entities.get_mut(fixture.cart).unwrap();
    first.x -= 100;
    assert_eq!(fixture.step(), (0, 0));
}

fn queued() -> Fixture {
    let mut fixture = Fixture::working_route();
    let cart = fixture
        .engine
        .world_mut()
        .entities
        .get_mut(fixture.cart)
        .unwrap();
    cart.replace_waypoints(vec![empire_contracts::generated::Vec2i {
        x: 3500,
        y: 3500,
    }]);
    fixture
}

#[test]
fn guarded_queue_freezes_without_earning_time_and_expires() {
    let mut f = queued();
    for _ in 0..SIM_TPS {
        assert_eq!(f.step(), (0, 1));
    }
    let bytes = serde_json::to_vec(&f.ledger).unwrap();
    f.ledger = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(f.step(), (0, 0));
    f.engine.world_mut().entities.get_mut(f.cart).unwrap().x -= 100;
    assert_eq!(f.step(), (1, 1));
    assert_eq!(f.step(), (0, 1));
    f.engine.world_mut().entities.get_mut(f.cart).unwrap().x -= 100;
    assert_eq!(f.step(), (1, 2));
}

#[test]
fn only_traffic_can_pause_a_live_economic_clock() {
    for disruption in 0..4 {
        let mut f = queued();
        assert_eq!(f.step(), (0, 1));
        let world = f.engine.world_mut();
        match disruption {
            0 => f.regions[1].participants.clear(),
            1 => world.players.get_mut(&0).unwrap().resources.gold = 0,
            2 => {
                world.kill_entity(f.cart);
            }
            _ => world
                .entities
                .get_mut(f.cart)
                .unwrap()
                .replace_waypoints(Vec::new()),
        }
        assert_eq!(f.step(), (0, 0));
    }
}

#[test]
fn a_visible_trade_gap_is_private_and_disappears_in_fog() {
    use crate::rules::fog::{FogOfWar, SightSeat};
    use empire_contracts::generated::RevealMode;

    let mut f = Fixture::working_route();
    let world = f.engine.world_mut();
    let mut territory = world.territory.take().unwrap();
    territory.regions = f.regions;
    territory.hegemony = f.ledger;
    territory.config.hegemony = Some(HegemonyThresholds {
        economy: Some(EconomicThreshold {
            min_guarded_trade_routes: 1,
            min_wealth: 14000,
            hold_ticks: 2400,
        }),
        min_region_permille: None,
        diplomatic_hold_ticks: None,
        diplomatic_lead_decay: None,
        diplomatic_council_tick: None,
    });
    let seats = [0, 1].map(|id| SightSeat {
        id,
        team: id,
        defeated: false,
        mutual_allies: Vec::new(),
    });
    world.fog = FogOfWar::new(world.map.width, world.map.height, RevealMode::Visible);
    world.fog.update(&seats, &[]);
    territory.observe(world);
    let read = |t: &Territory, w: &World, viewer| {
        t.views(w, viewer)
            .into_iter()
            .map(|r| r.capture.and_then(|c| c.trade_guarded))
            .collect::<Vec<_>>()
    };
    assert_eq!(read(&territory, world, 0), [Some(true), Some(true)]);
    assert_eq!(read(&territory, world, 1), [None, None]);
    let guard = territory.regions[0].participants[0];
    world.entities.get_mut(guard).unwrap().action = EntityActionState::Moving;
    assert_eq!(read(&territory, world, 0), [Some(false), Some(true)]);
    world.entities.get_mut(guard).unwrap().action = EntityActionState::Idle;
    assert_eq!(read(&territory, world, 0), [Some(true), Some(true)]);
    territory.regions[0].controller = None;
    assert_eq!(read(&territory, world, 0), [Some(false), Some(true)]);
    world.fog = FogOfWar::new(world.map.width, world.map.height, RevealMode::Explored);
    world.fog.update(&seats, &[]);
    assert_eq!(read(&territory, world, 0), [None, None]);
}
