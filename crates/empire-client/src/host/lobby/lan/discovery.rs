//! LAN replies are hints only. Derive the WS address from the UDP sender, never a supplied URL.
//! Re-discover when joining, including room-code-only entry, to avoid using stale lobby data.
use std::{
    collections::BTreeMap,
    hash::{BuildHasher, RandomState},
    io,
    net::{IpAddr, Ipv4Addr, SocketAddr, UdpSocket},
    time::{Duration, Instant},
};

use serde_json::{Value, json};

const PORT: u16 = 37877;
const DEADLINE: Duration = Duration::from_millis(550);

pub(super) fn list(public_only: bool) -> Value {
    let rooms = if public_only { Ok(Vec::new()) } else { scan() };
    json!({
        "type":"discovery",
        "publicAvailable":super::relay::public_endpoint().is_some(),
        "unavailable":rooms.is_err(),
        "rooms":rooms.unwrap_or_default()
    })
}

pub(super) fn resolve(request: &Value) -> Result<String, &'static str> {
    let code = request["code"]
        .as_str()
        .unwrap_or_default()
        .trim()
        .to_ascii_uppercase();
    let preferred = request["relay"].as_str();
    let rooms = scan().map_err(|_| "无法搜索局域网，可改填房主的中继地址。")?;
    let mut matched = rooms
        .iter()
        .filter(|entry| entry["code"] == code)
        .filter_map(|entry| entry["relay"].as_str());
    let Some(first) = matched.next() else {
        return Err("未在局域网找到该房间，请确认房间码，或填写房主的中继地址。");
    };
    if let Some(second) = matched.next() {
        return std::iter::once(first)
            .chain([second])
            .chain(matched)
            .find(|url| Some(*url) == preferred)
            .map(str::to_owned)
            .ok_or("发现同码房间，请从列表中选择。");
    }
    Ok(first.to_owned())
}

fn scan() -> io::Result<Vec<Value>> {
    let socket = UdpSocket::bind((Ipv4Addr::UNSPECIFIED, 0))?;
    socket.set_broadcast(true)?;
    let nonce = format!("{:016x}", RandomState::new().hash_one(PORT));
    let query = format!("Empire.LAN.1 {nonce}");
    let send = |to| socket.send_to(query.as_bytes(), (to, PORT));
    let deadline = Instant::now() + DEADLINE;
    let mut out = BTreeMap::new();
    let mut buffer = [0; 1024];
    // A localhost query also makes same-machine practice work without a LAN adapter.
    let _ = send(Ipv4Addr::LOCALHOST);
    let loopback =
        cfg!(debug_assertions) && std::env::var("EMPIRE_LAN_TEST_LOOPBACK").as_deref() == Ok("1");
    if !loopback {
        let _ = send(Ipv4Addr::BROADCAST);
    }
    while Instant::now() < deadline && out.len() < 48 {
        socket.set_read_timeout(Some(Duration::from_millis(75)))?;
        match socket.recv_from(&mut buffer) {
            Ok((n, addr)) => {
                if loopback && !addr.ip().is_loopback() {
                    continue;
                }
                if let Some((key, room)) = parse(&buffer[..n], addr, &nonce) {
                    // A relay may answer through loopback and the LAN adapter on this machine.
                    if addr.ip().is_loopback() {
                        out.insert(key, room);
                    } else {
                        out.entry(key).or_insert(room);
                    }
                }
            }
            // Winsock reports ICMP Port Unreachable for an empty localhost:37877 as
            // WSAECONNRESET. Other LAN replies can still be in flight on this socket.
            Err(e)
                if matches!(
                    e.kind(),
                    io::ErrorKind::TimedOut
                        | io::ErrorKind::WouldBlock
                        | io::ErrorKind::ConnectionReset
                ) => {}
            Err(e) => return Err(e),
        }
    }
    Ok(out.into_values().collect())
}

// Discovered rooms may be from an older server. Absence of a hint means
// unknown, not incompatible; the WebSocket handshake is authoritative.
fn version(value: &Value) -> Option<Value> {
    let protocol = value["protocol"].as_str()?;
    let simulation = value["simulation"].as_str()?.strip_prefix("desktop-")?;
    let content = value["content"].as_str()?;
    let (base, revision) = simulation
        .split_once(".r")
        .map_or((simulation, None), |(base, r)| (base, Some(r)));
    let digits =
        |s: &str, max| !s.is_empty() && s.len() <= max && s.bytes().all(|c| c.is_ascii_digit());
    if !digits(protocol, 6)
        || !digits(base, 6)
        || revision.is_some_and(|r| !digits(r, 5))
        || content.len() != 16
        || !content.bytes().all(|c| c.is_ascii_hexdigit())
    {
        return None;
    }
    Some(
        json!({"protocol":protocol, "simulation":format!("desktop-{simulation}"), "content":content}),
    )
}

fn parse(data: &[u8], addr: SocketAddr, nonce: &str) -> Option<((String, u16), Value)> {
    let IpAddr::V4(ip) = addr.ip() else {
        return None;
    };
    if addr.port() != PORT
        || !(ip.is_private()
            || ip.is_link_local()
            || ip.is_loopback()
            || (ip.octets()[0] == 100 && (64..128).contains(&ip.octets()[1])))
    {
        return None;
    }
    let packet: Value = serde_json::from_slice(data).ok()?;
    let port = u16::try_from(packet["port"].as_u64()?).ok()?;
    let room = &packet["room"];
    let code = room["code"].as_str()?;
    let name = room["hostName"].as_str()?;
    let map = room["templateId"].as_str()?;
    let seats = room["seats"].as_u64()?;
    let occupied = room["occupied"].as_u64()?;
    if packet["nonce"] != nonce
        || port < 1024
        || !super::relay::valid_code(code)
        || name.chars().count() > 32
        || name.chars().any(char::is_control)
        || map.len() > 64
        || !map.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'_')
        || !matches!(seats, 2 | 4 | 6)
        || occupied > seats
    {
        return None;
    }
    Some((
        (code.into(), port),
        json!({
            "code":code, "hostName":name, "templateId":map, "seats":seats, "occupied":occupied,
            "version":version(&room["version"]),
            "allowCoRule":room["allowCoRule"].as_bool()?, "relay":format!("ws://{ip}:{port}/"),
        }),
    ))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn discovery_only_forwards_the_known_version_tuple() {
        let mut data = json!({"protocol":"3","simulation":"desktop-27","content":"abcdef9876543210","extra":"private"});
        let accepted = version(&data).unwrap();
        assert_eq!(accepted["protocol"], "3");
        assert!(accepted.get("extra").is_none());
        data["simulation"] = json!("desktop-26.r1");
        assert_eq!(version(&data).unwrap()["simulation"], "desktop-26.r1");
        data["simulation"] = json!("desktop-26.r1.r2");
        assert!(version(&data).is_none());
        data["simulation"] = json!("ws://example.invalid/");
        assert!(version(&data).is_none());
    }
    #[test]
    fn discover_only_local_sender_and_current_nonce() {
        let packet = json!({"nonce":"a", "port":12345, "room":{
            "code":"AB2345","hostName":"甲","templateId":"blackwood_pass","seats":4,
            "occupied":2,"allowCoRule":true,"relay":"ws://example.invalid/","secret":"never"}})
        .to_string();
        let parse = |ip: [u8; 4], nonce| super::parse(packet.as_bytes(), (ip, PORT).into(), nonce);
        let (_, room) = parse([192, 168, 1, 10], "a").expect("valid local reply");
        assert_eq!(room["relay"], "ws://192.168.1.10:12345/");
        assert!(room.get("secret").is_none());
        assert!(parse([192, 168, 1, 10], "b").is_none());
        assert!(parse([8, 8, 8, 8], "a").is_none());
    }

    #[test]
    fn six_seat_hints_still_require_valid_occupancy() {
        let reply = |seats, occupied| {
            let packet = json!({"nonce":"a","port":12345,"room":{
                "code":"AB2345","hostName":"甲","templateId":"grass_sea","seats":seats,
                "occupied":occupied,"allowCoRule":false}});
            parse(
                packet.to_string().as_bytes(),
                ([127, 0, 0, 1], PORT).into(),
                "a",
            )
        };
        let (_, room) = reply(6, 5).expect("six-seat lobby");
        assert_eq!(room["seats"], 6);
        assert_eq!(room["occupied"], 5);
        assert!(reply(6, 7).is_none());
        assert!(reply(7, 1).is_none());
    }
}
