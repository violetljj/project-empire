use super::*;
use crate::network::TeamSignal;

#[test]
#[ignore = "requires a disposable loopback desktop relay"]
fn signals_handback_and_delivery() {
    let endpoint = env_value("EMPIRE_257_RELAY", "ws://127.0.0.1:8787/");
    let (a, b, map) = co_rule(&endpoint, &endpoint, Shared::Deputy);
    let unit = scout(&map);
    let author = b.lan_status().unwrap().you;
    assert_eq!(live(&b)["fieldControls"], true);
    assert_eq!(live(&a)["canResign"], true);
    assert_eq!(live(&b)["canResign"], false);
    assert!(!crate::hud::apply_menu_action(
        crate::hud::MenuAction::Surrender,
        &b
    ));
    assert!(
        a.submit(SimCommand::Resign {
            player_id: 1,
            queued: None
        })
        .is_err()
    );
    b.send_team_signal(TeamSignal::Convoy { x: 40, y: 24 })
        .unwrap();
    wait(Duration::from_secs(4), || {
        live(&a)["team"]["markers"][0]["by"] == author
    });
    a.send_team_signal(TeamSignal::Ack).unwrap();
    wait(Duration::from_secs(4), || {
        live(&b)["team"]["markers"][1]["kind"] == "ack"
    });
    assert!(
        tape(&a).orders_by_client().is_empty(),
        "signals must not enter the simulation"
    );

    let stop = SimCommand::Stop {
        player_id: 0,
        queued: None,
        entity_ids: vec![unit.id],
    };
    b.submit(stop.clone()).unwrap();
    wait(Duration::from_secs(5), || {
        live(&b)["delivery"]["confirmed"] == 1
    });
    assert!(live(&b)["delivery"]["ackMs"].is_number());
    assert_eq!(live(&b)["delivery"]["pending"], 0);
    a.set_paused(true).unwrap();
    wait(Duration::from_secs(4), || {
        b.lan_status().unwrap().room.paused == Some(true)
    });
    let before = compare(&tape(&a), &tape(&b));
    b.submit(stop.clone()).unwrap();
    wait(Duration::from_secs(4), || {
        live(&b)["delivery"]["pending"] == 1
    });
    a.end_co_rule().unwrap();
    wait(Duration::from_secs(4), || {
        !b.lan_status().unwrap().connected && a.network_hud().co_rule.unwrap().members.len() == 1
    });
    assert!(
        b.submit(stop.clone()).is_err(),
        "revoked ruler cannot send more commands"
    );
    assert_eq!(live(&b)["failure"], "席位权限已收回");
    assert!(live(&b)["retry"].is_null());
    a.set_paused(false).unwrap();
    a.submit(stop).unwrap();
    wait(Duration::from_secs(4), || {
        live(&a)["delivery"]["confirmed"] == 1
    });
    let after = tape(&a);
    assert_eq!(after.orders_by_client()[author.as_str()], 1);
    assert!(after.lockstep_turns.len() > before);
    println!(
        "NETWORK PASS private convoy and ack, {before} matching turns before handback, stale order absent"
    );
}

#[test]
#[ignore = "requires a TCP proxy with a local cut-control socket"]
fn cut_while_paused() -> io::Result<()> {
    let endpoint = env_value("EMPIRE_257_RELAY", "ws://127.0.0.1:8787/");
    let proxy = env_value("EMPIRE_257_CUT_PROXY", "ws://127.0.0.1:8788/");
    let (a, b, map) = co_rule(&endpoint, &proxy, Shared::Deputy);
    let author = b.lan_status().unwrap().you;
    let unit = scout(&map);
    a.set_paused(true).unwrap();
    wait(Duration::from_secs(4), || {
        b.lan_status().unwrap().room.paused == Some(true)
    });
    let stop = SimCommand::Stop {
        player_id: 0,
        queued: None,
        entity_ids: vec![unit.id],
    };
    b.submit(stop.clone()).unwrap();
    wait(Duration::from_secs(4), || {
        live(&b)["delivery"]["pending"] == 1
    });
    TcpStream::connect(env_value("EMPIRE_257_CUT_CONTROL", "127.0.0.1:8790"))?;
    wait(Duration::from_secs(6), || live(&b)["retry"].is_number());
    assert!(
        b.submit(stop.clone()).is_err(),
        "never queue stale input during replay"
    );
    wait(Duration::from_secs(20), || {
        b.lan_status().unwrap().connected
    });
    assert_eq!(live(&b)["delivery"]["pending"], 0);
    assert_eq!(live(&b)["delivery"]["expired"], 1);
    b.submit(stop).unwrap();
    a.set_paused(false).unwrap();
    wait(Duration::from_secs(6), || {
        live(&b)["delivery"]["confirmed"] == 1
    });
    let (left, right) = (tape(&a), tape(&b));
    let turns = compare(&left, &right);
    for replay in [&left, &right] {
        assert_eq!(replay.orders_by_client()[author.as_str()], 1);
    }
    println!(
        "NETWORK PASS pending cut, 1 expired, 1 deliberate retry, 1 on tape, {turns} matching turns"
    );
    Ok(())
}
