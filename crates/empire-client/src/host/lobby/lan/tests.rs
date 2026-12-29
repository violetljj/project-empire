use super::*;
use std::time::Instant;

#[test]
#[ignore = "starts a real embedded server; run with EMPIRE_LAN_TEST_LOOPBACK=1"]
fn embedded_room_discovery_to_match() -> io::Result<()> {
    assert_eq!(
        std::env::var("EMPIRE_LAN_TEST_LOOPBACK").as_deref(),
        Ok("1")
    );
    two_workers("lan", "", "blackwood_pass", &[0, 0, 1, 1], None)
}

#[test]
#[ignore = "starts a real embedded server; run with EMPIRE_LAN_TEST_LOOPBACK=1"]
fn embedded_six_empire_discovery_to_match() -> io::Result<()> {
    assert_eq!(
        std::env::var("EMPIRE_LAN_TEST_LOOPBACK").as_deref(),
        Ok("1")
    );
    two_workers("lan", "", "grass_sea", &[0, 1, 2, 3, 4, 5], Some(5))
}

#[test]
#[ignore = "explicit opt-in: opens a public test relay until this test finishes"]
fn temporary_public_invitation_to_match() -> io::Result<()> {
    let provider = std::env::var("EMPIRE_TEST_TUNNEL").expect("choose localhost.run or cloudflare");
    assert!(matches!(provider.as_str(), "localhost.run" | "cloudflare"));
    two_workers("quick", &provider, "blackwood_pass", &[0, 0, 1, 1], None)
}

fn two_workers(
    scope: &str,
    provider: &str,
    map: &str,
    teams: &[i32],
    seat: Option<usize>,
) -> io::Result<()> {
    let direct = scope == "quick" && std::env::var("EMPIRE_TEST_DIRECT").as_deref() == Ok("1");
    let mut a = Worker::web(json!({
        "action":"create","scope":scope,"provider":provider,"name":"甲","seats":teams.len(),"seat":0,"direct":direct,
        "config":{"templateId":map,"seed":1000}
    }))?;
    let deadline = Instant::now() + Duration::from_secs(90);
    let recv = |w: &Worker| loop {
        let reply = w
            .web
            .as_ref()
            .unwrap()
            .replies
            .recv_timeout(deadline.saturating_duration_since(Instant::now()))
            .unwrap();
        if reply["type"] == "progress" {
            continue;
        }
        assert_eq!(reply["type"], "room", "{}", reply["message"]);
        assert_eq!(reply["scope"], scope);
        break reply;
    };
    let room = recv(&a);
    let code = if scope == "quick" {
        &room["invite"]
    } else {
        &room["status"]["room"]["roomCode"]
    };
    assert!(code.is_string());
    let mut b = Worker::web(json!({
        "action":"join","scope":scope,"name":"乙","code":code,"seat":seat,"direct":direct
    }))?;
    let joined = recv(&b);
    let guest = seat.unwrap_or(1);
    assert_eq!(joined["status"]["room"]["seats"][guest]["name"], "乙");
    assert!(joined.get("invite").is_none());
    assert_eq!(joined["localOwner"], false);
    if scope == "quick" {
        assert_eq!(joined["transport"], if direct { "direct" } else { "relay" });
    }
    let send = |w: &Worker, msg| w.web.as_ref().unwrap().requests.send(Ok(msg)).unwrap();
    send(
        &a,
        json!({"action":"rules","config":{"allowAutopilot":true}}),
    );
    while recv(&b)["status"]["room"]["config"]["allowAutopilot"] != true {}
    send(&b, json!({"action":"ready","ready":true}));
    while recv(&a)["status"]["room"]["seats"][guest]["ready"] != true {}
    send(&a, json!({"action":"start"}));
    while [&a, &b]
        .iter()
        .any(|w| !w.thread.as_ref().unwrap().is_finished())
    {
        assert!(Instant::now() < deadline, "match start timed out");
        thread::sleep(Duration::from_millis(25));
    }
    let ((first, _), owner) = a.thread.take().unwrap().join().unwrap()?.unwrap();
    let ((second, _), _guest) = b.thread.take().unwrap().join().unwrap()?.unwrap();
    let live = |runtime: &empire_host::runtime::HostRuntime| {
        serde_json::to_value(runtime.lan_status().unwrap().live).unwrap()
    };
    assert_eq!(live(&first)["localOwner"], true);
    assert_eq!(live(&second)["localOwner"], false);
    assert_eq!(second.lan_status().unwrap().your_seat as usize, guest);
    for runtime in [&first, &second] {
        let status = runtime.lan_status().unwrap();
        assert!(status.room.config.allow_autopilot);
        assert!(!status.room.config.diplomacy_locked);
        assert_eq!(
            status.room.seats.iter().map(|s| s.team).collect::<Vec<_>>(),
            teams
        );
    }
    // Only the private control pipe may signal a deliberate shutdown.
    // Keep the guest connector alive until that message has crossed it.
    drop(owner);
    let deadline = Instant::now() + Duration::from_secs(6);
    while second.lan_status().unwrap().connected {
        assert!(
            Instant::now() < deadline,
            "guest never heard the owner exit"
        );
        thread::sleep(Duration::from_millis(25));
    }
    assert_eq!(live(&second)["failure"], "开房者已离开，本局结束，无法重连");
    assert!(live(&second)["retry"].is_null());
    Ok(())
}

#[test]
fn invalid_join_can_retry_without_echoing_the_relay() -> io::Result<()> {
    let (sender, requests) = mpsc::channel();
    let endpoint = "ws://127.0.0.1/?secret=private";
    sender
        .send(Ok(json!({
            "action":"join", "name":"测试", "seat":1, "relay":endpoint, "code":" "
        })))
        .map_err(io::Error::other)?;
    drop(sender);
    let mut replies = Vec::new();
    let session = picker(
        &requests,
        |reply| {
            replies.push(reply);
            Ok(())
        },
        false,
        &AtomicBool::new(false),
    )?;
    assert!(session.is_none());
    assert_eq!(replies, [failure("请填写房间号。", true)]);
    assert!(!rejection(endpoint).contains("private"));
    assert_eq!(rejection("房间不存在。"), "房间不存在。");
    Ok(())
}
