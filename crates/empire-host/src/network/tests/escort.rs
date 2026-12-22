//! Three ordinary LAN clients: two co-rulers and a silent opponent. Restore a
//! stopped trade route through the same legal commands a human could issue.
//! Count the actual unloading, not a click, message or passive gold income.
use super::*;
use crate::{
    SimSpeed,
    input::{BattlefieldContext, BuildRequest, Placement, frame::Frame},
    network::TeamSignal,
    runner::WorldView,
};
use empire_contracts::generated::EntityActionState as Action;
use empire_sim::engine::{PlayerView, VisibleEntityView};
use glam::Vec3;
use serde_json::Value;

mod native;
mod raid;

fn room(endpoint: &str) -> io::Result<LanLobby> {
    let mut host = LanLobby::connect(endpoint.into(), TEST_REGISTRY)?;
    host.create(
        "A".into(),
        2,
        0,
        serde_json::from_value(json!({
            "templateId":"longwater_demesne", "mapSize":144, "seed":1000,
            "startingAge":"castle", "startingResourcesMode":"high", "allowCoRule":true,
            "diplomacyLocked":true, "revealMode":"visible", "turnTicks":3, "adaptiveSync":false,
        }))?,
    )?;
    lobby_event(&mut host, false);
    Ok(host)
}

fn launch(endpoint: &str) -> io::Result<(HostRuntime, HostRuntime, HostRuntime)> {
    let connect = || LanLobby::connect(endpoint.into(), TEST_REGISTRY);
    let (mut host, mut helper, mut opponent) = (room(endpoint)?, connect()?, connect()?);
    let code = host.status().unwrap().room.room_code;
    helper.join(code.clone(), "B".into(), 0)?;
    lobby_event(&mut helper, false);
    opponent.join(code, "C".into(), 1)?;
    lobby_event(&mut opponent, false);
    helper.set_ready(true)?;
    opponent.set_ready(true)?;
    wait(Duration::from_secs(10), || {
        lobby_event(&mut host, false);
        let seats = host.status().unwrap().room.seats;
        seats.len() == 2
            && seats[0].ready
            && seats[1].ready
            && seats[0]
                .co_rulers
                .as_ref()
                .is_some_and(|ids| ids.len() == 2)
            && seats[1].occupant == NetSeatOccupant::Human
    });
    host.start()?;
    for lobby in [&mut host, &mut helper, &mut opponent] {
        lobby_event(lobby, true);
    }
    let (a, _) = host.launch()?;
    let (b, _) = helper.launch()?;
    let (enemy, _) = opponent.launch()?;
    assert_eq!(b.lan_status().unwrap().your_seat, 0);
    assert_eq!(enemy.lan_status().unwrap().your_seat, 1);
    a.set_speed(SimSpeed::Double).unwrap();
    Ok((a, b, enemy))
}

fn outside(x: i32, y: i32, entity: &VisibleEntityView, radius: i32) -> bool {
    i64::from(entity.x - x).pow(2) + i64::from(entity.y - y).pow(2) > i64::from(radius).pow(2)
}

fn seat(frame: &WorldView) -> &PlayerView {
    frame.player_view.as_ref().unwrap()
}

fn actor(view: &PlayerView, id: u32) -> &VisibleEntityView {
    view.own_entities
        .iter()
        .find(|e| e.id == id)
        .expect("missing friendly unit")
}

fn market(view: &WorldView, post: &VisibleEntityView) -> SimCommand {
    let context = BattlefieldContext::default();
    let field = Frame::new(view, &context);
    let home = seat(view)
        .own_entities
        .iter()
        .find(|e| e.def_id == "town_center")
        .unwrap();
    let mut ghost = Placement::default();
    ghost.start(BuildRequest::Construct("market".into()));
    // Try legal lots on the same bank, preferring the side facing the market.
    let mut sites = vec![];
    for dy in -8i32..=8 {
        for dx in -8i32..=8 {
            let (x, y) = (home.x + dx * 1000, home.y + dy * 1000);
            let cost = i64::from(post.x - x).pow(2) + i64::from(post.y - y).pow(2);
            if outside(x, y, post, 14_000) {
                sites.push((cost, x, y));
            }
        }
    }
    sites.sort_unstable();
    for (_, x, y) in sites {
        ghost.update(
            &field,
            Some(Vec3::new(x as f32 / 1000., 0., y as f32 / 1000.)),
            false,
        );
        if ghost.preview.first().is_some_and(|p| p.issue.is_none())
            && let Some(order) = ghost.commit(&field, &[], false).pop()
        {
            return order;
        }
    }
    panic!("no legal market site");
}

fn paid(view: &WorldView) -> Value {
    serde_json::to_value(&view.harvest).unwrap()["lastTrip"].take()
}

#[test]
fn only_a_single_live_friendly_cart_can_reposition_a_convoy_request()
-> Result<(), Box<dyn std::error::Error>> {
    let (host, _) =
        crate::scenarios::spawn("market_street", TEST_REGISTRY, SimSpeed::Normal, true)?;
    let mut frame = (*host.sample_view().current).clone();
    let player = seat(&frame);
    let cart = player
        .own_entities
        .iter()
        .find(|e| e.def_id == "trade_cart")
        .unwrap()
        .clone();
    let market = player
        .own_entities
        .iter()
        .find(|e| e.def_id == "market")
        .unwrap()
        .id;
    let fallback = TeamSignal::Convoy { x: 1, y: 2 };
    let flag = TeamSignal::Flag { x: 1, y: 2 };
    let expected = TeamSignal::Convoy {
        x: (cart.x / 1000) as u16,
        y: (cart.y / 1000) as u16,
    };
    assert_ne!(fallback, expected);
    assert_eq!(fallback.for_selection(&frame, &[cart.id]), expected);
    assert_eq!(flag.for_selection(&frame, &[cart.id]), flag);
    for ids in [&[][..], &[market], &[market, cart.id], &[u32::MAX]] {
        assert_eq!(fallback.for_selection(&frame, ids), fallback);
    }
    frame.observing = true;
    assert_eq!(fallback.for_selection(&frame, &[cart.id]), fallback);
    frame.observing = false;
    let player = std::sync::Arc::make_mut(frame.player_view.as_mut().unwrap());
    let known_fog = player.fog.clone();
    player.fog = vec![1; known_fog.len()].into(); // explored is not currently visible
    assert_eq!(fallback.for_selection(&frame, &[cart.id]), fallback);
    let player = std::sync::Arc::make_mut(frame.player_view.as_mut().unwrap());
    player.fog = known_fog;
    player
        .own_entities
        .iter_mut()
        .find(|e| e.id == cart.id)
        .unwrap()
        .owner_id = 1;
    assert_eq!(fallback.for_selection(&frame, &[cart.id]), fallback);
    Ok(())
}

struct Stalled {
    home: u32,
    cart: u32,
    guard: u32,
    post: VisibleEntityView,
    halted: VisibleEntityView,
    trade: SimCommand,
    stop_tick: u32,
}

fn request_escort(a: &HostRuntime) -> Stalled {
    let before = a.sample_view().current;
    let view = seat(&before);
    let town = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "town_center")
        .unwrap();
    let post = view
        .visible_objectives
        .iter()
        .filter(|e| e.def_id == "neutral_market")
        .min_by_key(|e| i64::from(e.x - town.x).pow(2) + i64::from(e.y - town.y).pow(2))
        .expect("a visible neutral trading post");
    let guard = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "scout_cavalry")
        .unwrap()
        .id;
    let order = market(&before, post);
    println!(
        "Convoy: post {} at {},{}; {order:?}",
        post.id, post.x, post.y
    );
    a.submit(order).unwrap();
    let shop = || {
        seat(&a.sample_view().current)
            .own_entities
            .iter()
            .find(|e| e.def_id == "market")
            .cloned()
    };
    wait(Duration::from_secs(8), || shop().is_some());
    wait(Duration::from_secs(220), || {
        shop().is_some_and(|e| e.is_complete)
    });
    let home = shop().unwrap().id;
    println!(
        "Convoy: market {home} complete tick {}",
        a.sample_view().current.tick
    );
    a.submit(SimCommand::Train {
        player_id: 0,
        queued: None,
        building_id: home,
        unit_def_id: "trade_cart".into(),
        count: 1,
    })
    .unwrap();
    let wagon = || {
        seat(&a.sample_view().current)
            .own_entities
            .iter()
            .find(|e| e.def_id == "trade_cart")
            .cloned()
    };
    wait(Duration::from_secs(50), || wagon().is_some());
    let spawn = wagon().unwrap();
    let cart = spawn.id;
    let trade = SimCommand::Trade {
        player_id: 0,
        queued: None,
        entity_ids: vec![cart],
        target_market_id: post.id as i32,
    };
    a.submit(trade.clone()).unwrap();
    wait(Duration::from_secs(20), || {
        let e = wagon().unwrap();
        e.action == Action::Trading && outside(spawn.x, spawn.y, &e, 3_500)
    });
    a.submit(SimCommand::Stop {
        player_id: 0,
        queued: None,
        entity_ids: vec![cart],
    })
    .unwrap();
    wait(Duration::from_secs(5), || {
        wagon().unwrap().action == Action::Idle
    });
    let halted = wagon().unwrap();
    let stop_tick = a.sample_view().current.tick;
    wait(Duration::from_secs(5), || {
        a.sample_view().current.tick > stop_tick + 40
    });
    let still = wagon().unwrap();
    assert_eq!(
        (halted.x, halted.y, Action::Idle),
        (still.x, still.y, still.action)
    );
    assert!(paid(&a.sample_view().current).is_null());
    let (x, y) = ((halted.x / 1000) as u16, (halted.y / 1000) as u16);
    let marker = TeamSignal::Convoy { x: 0, y: 0 }.for_selection(&a.sample_view().current, &[cart]);
    assert_eq!(marker, TeamSignal::Convoy { x, y });
    a.send_team_signal(marker).unwrap();
    Stalled {
        home,
        cart,
        guard,
        post: post.clone(),
        halted,
        trade,
        stop_tick,
    }
}

fn witness(a: &HostRuntime, stalled: &Stalled, restart: u32) -> (Value, u32) {
    let Stalled {
        cart,
        guard,
        home,
        ref post,
        stop_tick,
        ..
    } = *stalled;
    let mut reached = None;
    wait(Duration::from_secs(75), || {
        let frame = a.sample_view().current;
        let view = seat(&frame);
        let (wagon, escort) = (actor(view, cart), actor(view, guard));
        if reached.is_none()
            && wagon.action == Action::Trading
            && escort.guard_target_id == Some(cart)
            && !outside(post.x, post.y, wagon, 6_000)
            && !outside(wagon.x, wagon.y, escort, 6_000)
        {
            reached = Some(frame.tick);
        }
        !paid(&frame).is_null()
    });
    let arrival = reached.expect("escort and wagon did not arrive together");
    let receipt = paid(&a.sample_view().current);
    assert_eq!(receipt["home"], home);
    assert_eq!(receipt["cart"], cart);
    let amount = receipt["amount"].as_i64().unwrap();
    let unloaded = receipt["tick"].as_u64().unwrap() as u32;
    assert!(amount > 0 && stop_tick < restart && restart < arrival && arrival < unloaded);
    (receipt, arrival)
}

#[test]
#[ignore = "3 local clients + disposable relay; real market construction and round trip"]
fn recover_stalled_convoy() -> io::Result<()> {
    let endpoint = env_value("EMPIRE_257_RELAY", "ws://127.0.0.1:8787/");
    let (a, b, enemy) = launch(&endpoint)?;
    let stalled = request_escort(&a);
    let Stalled {
        cart,
        guard,
        home,
        ref post,
        ref halted,
        stop_tick,
        ..
    } = stalled;
    let (x, y) = ((halted.x / 1000) as u16, (halted.y / 1000) as u16);
    wait(Duration::from_secs(5), || {
        live(&b)["team"]["markers"][0]["kind"] == "convoy"
    });
    let marker = &live(&b)["team"]["markers"][0];
    assert_eq!(marker["x"], x);
    assert_eq!(marker["y"], y);
    let blocked = b.sample_view().current;
    let named: Vec<_> = seat(&blocked)
        .own_entities
        .iter()
        .filter(|e| {
            e.def_id == "trade_cart" && e.x / 1000 == i32::from(x) && e.y / 1000 == i32::from(y)
        })
        .map(|e| e.id)
        .collect();
    assert_eq!(named, [cart]);
    b.send_team_signal(TeamSignal::Ack).unwrap();
    wait(Duration::from_secs(5), || {
        live(&a)["team"]["markers"][1]["kind"] == "ack"
    });
    assert_eq!(live(&enemy)["team"]["markers"], json!([]));
    b.submit(SimCommand::Guard {
        player_id: 0,
        queued: None,
        entity_ids: vec![guard],
        target_entity_id: cart,
    })
    .unwrap();
    wait(Duration::from_secs(14), || {
        let frame = b.sample_view().current;
        let escort = actor(seat(&frame), guard);
        escort.guard_target_id == Some(cart) && !outside(halted.x, halted.y, escort, 4_000)
    });
    let restart = b.sample_view().current.tick;
    b.submit(stalled.trade.clone()).unwrap();
    let (receipt, arrival) = witness(&a, &stalled, restart);
    let unloaded = receipt["tick"].as_u64().unwrap() as u32;
    let amount = receipt["amount"].as_i64().unwrap();
    wait(Duration::from_secs(6), || {
        paid(&b.sample_view().current) == receipt && enemy.sample_view().current.tick > unloaded
    });
    assert_eq!(live(&enemy)["team"]["markers"], json!([]));
    let (one, two, three) = (tape(&a), tape(&b), tape(&enemy));
    let turns = compare(&one, &two).min(compare(&one, &three));
    assert!(turns * 3 > unloaded as usize);
    let counts = one.orders_by_client();
    assert_eq!(counts.len(), 2);
    assert_eq!(counts[a.lan_status().unwrap().you.as_str()], 4);
    assert_eq!(counts[b.lan_status().unwrap().you.as_str()], 2);
    println!(
        "NETWORK PASS convoy market={home} post={} cart={cart} guard={guard} stopped={stop_tick} resumed={restart} escorted={arrival} unloaded={unloaded} paid={amount} turns={turns} orders=4,2 enemyMarkers=0",
        post.id
    );
    Ok(())
}
