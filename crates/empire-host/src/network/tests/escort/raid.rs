//! Companion fixture for the private co-rule exercise, not a network timing
//! test. Here the opponent really attacks. Each pair of recordings differs
//! by exactly one command, issued before either column has taken damage.
use crate::{
    blackwood::TEST_REGISTRY,
    skeleton_match::{PACKAGED_CATALOG, catalog},
};
use empire_contracts::generated::{
    AgeId, ReplayPlayer, ResourceType, RevealMode, RulesetId, SimCommand, StartingResourcesMode,
    Vec2i, VictoryMode,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, open_replay, play_replay},
    mapgen::skeleton,
};
use serde_json::{Value, json};
use std::sync::Arc;

const FORK: u32 = 1482;
const RESTART: u32 = FORK + 108;
const END: u32 = FORK + 768;

struct Route {
    registry: Arc<ContentRegistry>,
    start: Engine,
    guard: u32,
    raider: u32,
    cart: u32,
    shop: u32,
    post: u32,
}

fn own(game: &Engine, seat: i32, kind: &str) -> u32 {
    game.world()
        .player_view(seat)
        .unwrap()
        .own_entities
        .iter()
        .find(|e| e.def_id == kind)
        .unwrap()
        .id
}

fn issue(game: &mut Engine, tick: u32, command: SimCommand) {
    assert_eq!(tick % 3, 0);
    assert!(tick >= game.world().tick);
    while game.world().tick < tick {
        game.step(&[])
    }
    game.step(&[command]);
}

fn trade(cart: u32, post: u32) -> SimCommand {
    SimCommand::Trade {
        player_id: 0,
        queued: None,
        entity_ids: vec![cart],
        target_market_id: post as i32,
    }
}

fn opening() -> (Arc<ContentRegistry>, Engine) {
    // Same opening options, visible terrain and lawful market site as
    // the private LAN room. Both seats receive scripted player commands.
    let registry = Arc::new(ContentRegistry::from_json(TEST_REGISTRY).unwrap());
    let maps = catalog(PACKAGED_CATALOG).unwrap();
    let map = maps.iter().find(|m| m.id == "longwater_demesne").unwrap();
    let players = ["aegis_kingdom", "steppe_khanate"]
        .into_iter()
        .enumerate()
        .map(|(i, civ)| {
            let seat = i as i32;
            ReplayPlayer {
                player_id: seat,
                name: format!("席位{seat}"),
                civ_id: civ.into(),
                team: seat,
                color_index: seat,
                is_ai: false,
                ai_difficulty: None,
            }
        })
        .collect();
    let config = MatchConfig {
        ruleset: Some(RulesetId::DesktopV1),
        seed: 1000,
        map: skeleton::generate_desktop(&registry, map, 1000, 2, false)
            .unwrap()
            .map,
        players,
        max_population_cap: Some(200),
        victory_mode: Some(VictoryMode::Standard),
        diplomacy_locked: Some(true),
        starting_age: Some(AgeId::Castle),
        starting_resources_mode: Some(StartingResourcesMode::High),
        reveal_mode: Some(RevealMode::Visible),
        treaty_minutes: Some(0),
        seasons_enabled: Some(false),
        retain_history: Some(true),
    };
    let game = Engine::new_live(registry.clone(), config).unwrap();
    (registry, game)
}

fn prepare() -> Route {
    let (registry, mut game) = opening();
    let guard = own(&game, 0, "scout_cavalry");
    let raider = own(&game, 1, "scout_cavalry");
    let player = game.world().player_view(0).unwrap();
    let post = player
        .visible_objectives
        .iter()
        .find(|e| e.def_id == "neutral_market" && (e.x, e.y) == (56_000, 81_000))
        .unwrap()
        .id;
    assert!(
        game.world()
            .player_view(1)
            .unwrap()
            .visible_objectives
            .iter()
            .any(|e| e.id == post)
    );
    issue(
        &mut game,
        6,
        SimCommand::Build {
            player_id: 0,
            queued: Some(false),
            builder_ids: vec![],
            building_def_id: "market".into(),
            tile_x: 40,
            tile_y: 55,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        },
    );
    issue(
        &mut game,
        12,
        SimCommand::Move {
            player_id: 1,
            queued: None,
            entity_ids: vec![raider],
            target: Vec2i {
                x: 53_000,
                y: 75_000,
            },
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        },
    );
    let shop = own(&game, 0, "market");
    issue(
        &mut game,
        510,
        SimCommand::Train {
            player_id: 0,
            queued: None,
            building_id: shop,
            unit_def_id: "trade_cart".into(),
            count: 1,
        },
    );
    while game.world().tick < 1251 {
        game.step(&[]);
    }
    let cart = own(&game, 0, "trade_cart");
    issue(&mut game, 1251, trade(cart, post));
    issue(
        &mut game,
        1302,
        SimCommand::Stop {
            player_id: 0,
            queued: None,
            entity_ids: vec![cart],
        },
    );
    while game.world().tick < FORK {
        game.step(&[]);
    }
    for id in [guard, raider, cart] {
        let e = game.world().entities.get(id).unwrap();
        assert_eq!(e.hp, e.max_hp);
    }
    Route {
        registry,
        start: game,
        guard,
        raider,
        cart,
        shop,
        post,
    }
}

fn actor(g: &Engine, id: u32) -> [i32; 3] {
    let e = g.world().entities.get(id).unwrap();
    [e.x, e.y, e.hp]
}

fn frame(g: &Engine, scene: &Route) -> [[i32; 3]; 3] {
    [scene.cart, scene.guard, scene.raider].map(|id| actor(g, id))
}

struct Outcome {
    evidence: Value,
    orders: Vec<(u32, SimCommand)>,
    returned: bool,
}

fn run(scene: &Route, attack: u32, protect: bool) -> Outcome {
    let mut g =
        Engine::from_save(scene.registry.clone(), scene.start.capture_save().unwrap()).unwrap();
    let start_hash = g.state_hash();
    assert_eq!(start_hash, scene.start.state_hash());
    let mut old = frame(&g, scene);
    let mut samples = vec![old];
    let mut first_damage = [None; 3];
    let mut losses = [None; 3];
    let mut deposit = None;
    for tick in FORK..END {
        let mut orders = Vec::new();
        if tick == FORK && protect {
            orders.push(SimCommand::Guard {
                player_id: 0,
                queued: None,
                entity_ids: vec![scene.guard],
                target_entity_id: scene.cart,
            });
        }
        if tick == attack {
            assert!(
                g.world()
                    .player_view(1)
                    .unwrap()
                    .visible_enemies
                    .iter()
                    .any(|e| e.id == scene.cart && e.hp > 0)
            );
            orders.push(SimCommand::AttackTarget {
                player_id: 1,
                queued: None,
                entity_ids: vec![scene.raider],
                target_entity_id: scene.cart,
            });
        }
        if tick == RESTART {
            assert_eq!(
                g.world().entities.get(scene.guard).unwrap().guard_target_id,
                protect.then_some(scene.cart)
            );
            orders.push(trade(scene.cart, scene.post));
        }
        let gold = g.world().players[&0].resources.gold;
        g.step(&orders);
        let now = frame(&g, scene);
        for i in 0..3 {
            if now[i][2] < old[i][2] {
                first_damage[i].get_or_insert(tick + 1);
                if now[i][2] <= 0 {
                    losses[i].get_or_insert(tick + 1);
                }
            }
        }
        if let Some(trip) = g
            .world()
            .analytics
            .as_ref()
            .unwrap()
            .treasury(0)
            .and_then(|s| s.last_trip)
            && trip.tick == tick
        {
            assert!(deposit.is_none() && trip.amount > 0);
            assert_eq!(
                (trip.cart, trip.home, trip.resource),
                (scene.cart, scene.shop, ResourceType::Gold)
            );
            let after = g.world().players[&0].resources.gold;
            assert!(after - gold >= trip.amount);
            deposit = Some(json!({"tick":tick,"amount":trip.amount,"gold":[gold,after]}));
        }
        samples.push(now);
        old = now;
    }
    assert_eq!(g.world().tick, END);
    let replay = g.export_replay().unwrap();
    let mut replayed = open_replay(
        scene.registry.clone(),
        g.world().config.map.clone(),
        &replay,
    )
    .unwrap();
    replayed.install_gameplay_systems();
    play_replay(&mut replayed, &replay, END).unwrap();
    assert_eq!(replayed.state_hash(), g.state_hash());
    let orders = replay
        .command_log
        .into_iter()
        .flat_map(|row| row.commands.into_iter().map(move |order| (row.tick, order)))
        .collect::<Vec<_>>();
    let expected = RESTART.max(attack);
    assert_eq!(orders.last().unwrap().0, expected);
    assert_eq!(orders.len(), 7 + usize::from(protect));
    assert!(first_damage[0].is_some());
    assert_eq!(losses[0].is_none(), deposit.is_some());
    if protect {
        assert!(first_damage[2].is_some());
        assert!(losses[2].is_some());
    }
    Outcome {
        evidence: json!({"protected":protect,"start":start_hash,"end":g.state_hash(),
            "lastOrder":expected,"firstDamage":first_damage,"loss":losses,
            "final":old,"deposit":deposit,"samples":samples}),
        orders,
        returned: deposit.is_some(),
    }
}

#[test]
#[ignore = "two pairs of convoy runs plus four complete deterministic replays"]
fn one_guard_order_can_save_the_cart_but_not_every_interception() {
    let s = prepare();
    for attack in [FORK, FORK + 210] {
        let mut guarded = run(&s, attack, true);
        let exposed = run(&s, attack, false);
        let removed = guarded.orders.remove(5);
        assert_eq!(
            removed,
            (
                FORK,
                SimCommand::Guard {
                    player_id: 0,
                    queued: None,
                    entity_ids: vec![s.guard],
                    target_entity_id: s.cart
                }
            )
        );
        assert_eq!(guarded.orders, exposed.orders);
        assert!(!exposed.returned);
        // A different engagement, not a universal deadline for giving orders.
        assert_eq!(guarded.returned, attack == FORK);
        println!(
            "ESCORT_FORK {}",
            json!({
                "map":"longwater_demesne","seed":1000,"start":FORK,"end":END,"attack":attack,
                "restart":RESTART,"units":[s.cart,s.guard,s.raider],"shop":s.shop,"post":s.post,
                "shopAt":actor(&s.start,s.shop),"postAt":actor(&s.start,s.post),
                "removed":removed,"sharedOrders":exposed.orders,
                "guarded":guarded.evidence,"exposed":exposed.evidence
            })
        );
    }
}
