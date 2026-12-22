//! Paired desktop tests use the production picker and real session on loopback.
//! No second window, clipboard, persisted invitation or relay details in logs.
use super::{Session, picker};
use serde_json::{Value, json};
use std::{
    io,
    sync::{atomic::AtomicBool, mpsc},
};

fn request(config: &Value) -> io::Result<Value> {
    let port: u16 = serde_json::from_value(config["localProbePort"].clone())
        .map_err(|_| io::Error::other("无效的本机测试端口"))?;
    if port == 0 {
        return Err(io::Error::other("未指定本机测试端口"));
    }
    let relay = format!("ws://127.0.0.1:{port}/");
    if let Some(room) = config.get("room") {
        let code = room
            .as_str()
            .filter(|s| {
                s.len() == 6
                    && s.bytes()
                        .all(|b| b.is_ascii_uppercase() || b.is_ascii_digit())
            })
            .ok_or_else(|| io::Error::other("无效的本机房间"))?;
        return Ok(json!({"action":"join", "relay":relay, "name":"副手", "seat":0, "code":code}));
    }
    Ok(
        json!({"action":"create", "relay":relay, "name":"主控", "seat":0, "seats":2,
        "config":{"templateId":"blackwood_pass", "mapSize":88, "seed":1000,
                  "allowCoRule":true, "allowAutopilot":true, "turnTicks":3}}),
    )
}

pub(super) fn run(config: &Value, cancelled: &AtomicBool) -> io::Result<Option<Session>> {
    if super::super::probe_profile().is_none() {
        return Err(io::Error::other("仅在独立的后台验收窗口中使用"));
    }
    let (tx, rx) = mpsc::channel();
    let send = |value| {
        tx.send(Ok(value))
            .map_err(|_| io::Error::other("验收已退出"))
    };
    send(request(config)?)?;
    let guest = config.get("room").is_some();
    let mut advanced = false;
    picker(
        &rx,
        |reply| {
            if reply["type"] == "error" {
                return Err(io::Error::other("本机测试连接未建立"));
            }
            if reply["type"] == "room" && !advanced {
                let shared = &reply["status"]["room"]["seats"][0];
                if guest {
                    send(json!({"action":"ready", "ready":true}))?;
                    advanced = true;
                } else if shared["ready"] == true
                    && shared["coRulers"]
                        .as_array()
                        .is_some_and(|seats| seats.len() == 2)
                {
                    send(json!({"action":"start"}))?;
                    advanced = true;
                }
            }
            Ok(())
        },
        true,
        cancelled,
    )
}

#[test]
fn fixture_ignores_arbitrary_endpoints_and_rejects_malformed_codes() {
    let mut req = json!({"localProbePort":4321, "relay":"wss://invalid.invalid/", "direct":true});
    let create = request(&req).unwrap();
    assert_eq!(create["relay"], "ws://127.0.0.1:4321/");
    assert!(create.get("direct").is_none());
    req["room"] = "ABC123".into();
    assert_eq!(request(&req).unwrap()["action"], "join");
    req["room"] = "ABC!23".into();
    assert!(request(&req).is_err());
    req["localProbePort"] = 0.into();
    assert!(request(&req).is_err());
}
