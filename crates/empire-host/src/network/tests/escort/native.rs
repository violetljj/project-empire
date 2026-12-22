//! Only the desktop guest may issue the rescue orders. The two headless
//! participants prepare the route, signal real targets, and verify effects.
//! Run through tools/lan-check/rescue.py (a disposable loopback room).
use super::*;

mod ledger;

fn participants() -> io::Result<(HostRuntime, HostRuntime)> {
    let port = env_value("EMPIRE_LAN_RESCUE_PORT", "")
        .parse::<u16>()
        .ok()
        .filter(|&port| port != 0)
        .ok_or_else(|| io::Error::other("start with tools/lan-check/rescue.py"))?;
    let endpoint = format!("ws://127.0.0.1:{port}/");
    let mut host = room(&endpoint)?;
    // Every new participant clears guest readiness. Seat the silent
    // opponent first; both guests confirm only after the final join.
    let mut other = LanLobby::connect(endpoint, TEST_REGISTRY)?;
    other.join(host.status().unwrap().room.room_code, "C".into(), 1)?;
    lobby_event(&mut other, false);
    wait(Duration::from_secs(65), || {
        assert!(!matches!(
            host.poll(Duration::from_millis(30)).unwrap(),
            LobbyUpdate::Rejected(_)
        ));
        let shared = &host.status().unwrap().room.seats[0];
        shared.ready && shared.co_rulers.as_ref().is_some_and(|ids| ids.len() == 2)
    });
    other.set_ready(true)?;
    wait(Duration::from_secs(12), || {
        lobby_event(&mut host, false);
        let seats = host.status().unwrap().room.seats;
        seats[0].ready && seats[1].occupant == NetSeatOccupant::Human && seats[1].ready
    });
    host.start()?;
    lobby_event(&mut host, true);
    lobby_event(&mut other, true);
    let (primary, _) = host.launch()?;
    let (enemy, _) = other.launch()?;
    primary.set_speed(SimSpeed::Double).unwrap();
    Ok((primary, enemy))
}

fn flag(primary: &HostRuntime, actor: &VisibleEntityView) {
    primary
        .send_team_signal(TeamSignal::Flag {
            x: u16::try_from(actor.x / 1000).unwrap(),
            y: u16::try_from(actor.y / 1000).unwrap(),
        })
        .unwrap();
}

fn note(stage: &str, details: Value) {
    println!("EMPIRE_RESCUE {}", json!({"stage":stage, "proof":details}));
}

fn verify_order_flow(primary: &HostRuntime, one: &LanReplay, route: &Stalled) {
    let you = primary.lan_status().unwrap().you;
    let orders: Vec<_> = one
        .lockstep_turns
        .iter()
        .flat_map(|t| &t.commands)
        .collect();
    assert_eq!(orders.len(), 6);
    assert!(
        orders[..4]
            .iter()
            .all(|c| c.client_id.as_ref() == Some(&you))
    );
    assert!(
        matches!(&orders[0].command, SimCommand::Build { building_def_id, .. } if building_def_id == "market")
    );
    assert!(
        matches!(&orders[1].command, SimCommand::Train { building_id, unit_def_id, count: 1, .. }
        if *building_id == route.home && unit_def_id == "trade_cart")
    );
    assert!(
        matches!(&orders[2].command, SimCommand::Trade { player_id: 0, entity_ids, target_market_id, .. }
        if *target_market_id == route.post.id as i32 && entity_ids.as_slice() == [route.cart])
    );
    assert!(
        matches!(&orders[3].command, SimCommand::Stop { entity_ids, .. }
        if entity_ids.as_slice() == [route.cart])
    );
    let helper = orders[4].client_id.as_ref().expect("missing guest");
    assert!(helper != &you && orders[5].client_id.as_ref() == Some(helper));
    assert!(
        matches!(&orders[4].command, SimCommand::Guard { player_id: 0, entity_ids, target_entity_id, .. }
        if *target_entity_id == route.cart && entity_ids.as_slice() == [route.guard])
    );
    assert!(
        matches!(&orders[5].command, SimCommand::Trade { player_id: 0, entity_ids, target_market_id, .. }
        if *target_market_id == route.post.id as i32 && entity_ids.as_slice() == [route.cart])
    );
}

#[test]
#[ignore = "Windows desktop joins two local hosts; run tools/lan-check/rescue.py"]
fn desktop_rescue() -> io::Result<()> {
    let (primary, enemy) = participants()?;
    let initial = primary.sample_view().current;
    let scout = seat(&initial)
        .own_entities
        .iter()
        .find(|unit| unit.def_id == "scout_cavalry")
        .expect("initial scout");
    flag(&primary, scout);
    note("scout", json!({"id":scout.id, "at":[scout.x,scout.y]}));
    wait(Duration::from_secs(50), || {
        live(&primary)["team"]["markers"][1]["kind"] == "ack"
    });

    let blocked = request_escort(&primary);
    let cart = &blocked.halted;
    let guard = actor(seat(&primary.sample_view().current), blocked.guard).clone();
    assert_eq!(guard.id, scout.id);
    assert!(outside(cart.x, cart.y, &guard, 4_000));
    note(
        "halt",
        json!({"id":cart.id, "tick":blocked.stop_tick, "at":[cart.x,cart.y]}),
    );
    wait(Duration::from_secs(35), || {
        live(&primary)["team"]["markers"][3]["kind"] == "ack"
    });
    wait(Duration::from_secs(35), || {
        let sample = primary.sample_view().current;
        let unit = actor(seat(&sample), guard.id);
        unit.guard_target_id == Some(cart.id) && !outside(cart.x, cart.y, unit, 4_000)
    });
    let attended = primary.sample_view().current;
    let still = actor(seat(&attended), cart.id);
    let unit = actor(seat(&attended), guard.id);
    assert_eq!(
        (cart.x, cart.y, Action::Idle),
        (still.x, still.y, still.action)
    );
    assert!(outside(guard.x, guard.y, unit, 1_000));
    assert!(paid(&attended).is_null());
    flag(&primary, &blocked.post);
    note(
        "guarded",
        json!({"id":blocked.post.id,"tick":attended.tick,
        "at":[blocked.post.x,blocked.post.y],"guard":[unit.x,unit.y]}),
    );

    wait(Duration::from_secs(40), || {
        let sample = primary.sample_view().current;
        actor(seat(&sample), cart.id).action == Action::Trading
    });
    let resumed = primary.sample_view().current.tick;
    let (receipt, arrival) = witness(&primary, &blocked, resumed);
    let delivered = receipt["tick"].as_u64().unwrap();
    assert_eq!(live(&enemy)["team"]["markers"], json!([]));
    primary.set_paused(true).unwrap();
    wait(Duration::from_secs(10), || {
        [&primary, &enemy]
            .iter()
            .all(|host| host.lan_status().unwrap().room.paused == Some(true))
    });
    let (one, other) = (tape(&primary), tape(&enemy));
    let turns = compare(&one, &other);
    assert_eq!(turns, one.turn_hashes.len());
    assert_eq!(turns, other.turn_hashes.len());
    assert!(u64::from(one.replay.final_tick.expect("complete export")) >= delivered);
    verify_order_flow(&primary, &one, &blocked);
    let evidence = ledger::compare_wallets(&primary, &one, &blocked, &receipt, arrival);
    note(
        "paid",
        json!({
            "cart":cart.id, "home":blocked.home, "amount":receipt["amount"], "resumed":resumed,
            "arrived":arrival, "unloaded":delivered, "enemyMarkers":0,
            "commands":["build","train","trade","stop","guard","trade"],
            "counterfactuals":evidence,
            "ledger":{"orders":[2,4], "turns":turns, "world":one.final_world_hash,
                      "tick":one.replay.final_tick, "hashKind":one.hash_kind,
                      "tail":&one.turn_hashes[turns.saturating_sub(512)..]}
        }),
    );
    // Keep the owner connected until the desktop has exported its own receipt.
    let mut line = String::new();
    io::stdin().read_line(&mut line)?;
    assert_eq!(line.trim(), "recorded");
    Ok(())
}
