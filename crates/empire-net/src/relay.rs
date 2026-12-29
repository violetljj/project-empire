use std::time::Duration;

use empire_contracts::generated::{ClientNetMessage, LOCKSTEP_PROTOCOL_VERSION, ServerNetMessage};
use futures_util::{SinkExt, StreamExt};
use serde_json::Value;
use tokio::{
    net::TcpStream,
    time::{Instant, timeout, timeout_at},
};
use tokio_tungstenite::{
    MaybeTlsStream, WebSocketStream, connect_async_with_config,
    tungstenite::{Message, protocol::WebSocketConfig},
};

use crate::NetError;

mod compact;
mod selection;
mod stream;
mod tokens;

enum Wire {
    Plain,
    Compact,
    Packed(tokens::TurnTokens),
    Stream(stream::TurnStream),
}

pub(crate) struct Relay {
    socket: WebSocketStream<MaybeTlsStream<TcpStream>>,
    io_timeout: Duration,
    wire: Wire,
    pub(crate) field_revision: u8,
}

pub(crate) struct Packet {
    pub message: ServerNetMessage,
    pub system_prefixes: Vec<usize>,
    stream_offer: bool,
}

impl Relay {
    pub async fn open(
        endpoint: &str,
        connect_timeout: Duration,
        io_timeout: Duration,
    ) -> Result<(Self, String), NetError> {
        // Tungstenite zero-fills up to this capacity on each read, even if no
        // data are ready. Most lockstep frames are well under 1 KiB. Large
        // messages still grow the buffer; the frame/message limits do not change.
        let config = WebSocketConfig::default().read_buffer_size(8 * 1024);
        let (socket, response) = timeout(
            connect_timeout,
            connect_async_with_config(endpoint, Some(config), true),
        )
        .await
        .map_err(|_| NetError::Timeout("WebSocket handshake"))?
        .map_err(Box::new)?;
        let mut relay = Self {
            socket,
            io_timeout,
            wire: Wire::Plain,
            field_revision: 0,
        };
        let welcome = relay
            .receive(Instant::now() + io_timeout)
            .await?
            .ok_or(NetError::Timeout("relay welcome"))?;
        let ServerNetMessage::Welcome {
            client_id,
            protocol_version,
            server_version,
        } = welcome.message
        else {
            return Err(NetError::Protocol("expected relay welcome"));
        };
        if protocol_version.as_deref() != Some(LOCKSTEP_PROTOCOL_VERSION) {
            return Err(NetError::Rejected {
                code: "protocol_mismatch".into(),
                message: "relay protocol version mismatch".into(),
            });
        }
        // A direct peer is reached through a local WS bridge. Only the
        // end-to-end welcome can advertise private team-message semantics.
        relay.field_revision = match server_version.strip_prefix(LOCKSTEP_PROTOCOL_VERSION) {
            Some("+field1") => 1,
            Some("+field2") => 2,
            Some("+field3") => 3,
            Some("+field4") => 4,
            Some("+field5") => 5,
            Some("+field6") => 6,
            Some("+field7") => 7,
            Some("+field8") => 8,
            _ => 0,
        };
        // Ordered, per-connection opt-in. Old servers and proxies which strip
        // the offer keep the legacy format in both directions.
        if response
            .headers()
            .get("x-empire-turns")
            .is_some_and(|v| v == "1")
        {
            if response
                .headers()
                .get("x-empire-tokens")
                .is_some_and(|v| v == "2")
            {
                // The HTTP peer can be a local P2P bridge, not the game
                // relay. Require both offers, also on every reconnect.
                if welcome.stream_offer
                    && response
                        .headers()
                        .get("x-empire-stream")
                        .is_some_and(|v| v == "3")
                {
                    relay.send_text("@turns:3".into()).await?;
                    relay.wire = Wire::Stream(stream::TurnStream::default());
                } else {
                    relay.send_text("@turns:2".into()).await?;
                    relay.wire = Wire::Packed(tokens::TurnTokens::default());
                }
            } else {
                relay.send_text("@turns:1".into()).await?;
                relay.wire = Wire::Compact;
            }
        }
        Ok((relay, client_id))
    }

    pub async fn send(&mut self, message: &ClientNetMessage) -> Result<(), NetError> {
        let text = match &self.wire {
            Wire::Plain => serde_json::to_string(message)?,
            Wire::Packed(_) => tokens::encode(message)?,
            Wire::Stream(stream) => stream.encode(message)?,
            Wire::Compact => compact::encode(message)?,
        };
        self.send_text(text).await?;
        if let Wire::Stream(stream) = &mut self.wire
            && let ClientNetMessage::HashReport { state_hash, .. } = message
        {
            stream.sent_hash = Some(*state_hash);
        }
        Ok(())
    }

    pub async fn begin_reconnect(&mut self, request: &ClientNetMessage) -> Result<(), NetError> {
        let mut wire = serde_json::to_value(request)?;
        // The existing relay extends the shared schema with a replay warm-up handshake.
        wire["waitForOpening"] = Value::Bool(true);
        self.send_text(serde_json::to_string(&wire)?).await
    }

    pub async fn opening_ready(&mut self) -> Result<(), NetError> {
        self.send_text(r#"{"type":"match_opening_ready"}"#.into())
            .await
    }

    pub async fn match_finished(&mut self) -> Result<(), NetError> {
        self.send_text(r#"{"type":"match_finished"}"#.into()).await
    }

    async fn send_text(&mut self, text: String) -> Result<(), NetError> {
        timeout(self.io_timeout, self.socket.send(Message::text(text)))
            .await
            .map_err(|_| NetError::Timeout("relay write"))?
            .map_err(|error| Box::new(error).into())
    }

    pub async fn receive(&mut self, deadline: Instant) -> Result<Option<Packet>, NetError> {
        loop {
            let Ok(frame) = timeout_at(deadline, self.socket.next()).await else {
                return Ok(None);
            };
            match frame.ok_or(NetError::Closed)?.map_err(Box::new)? {
                Message::Text(text) => {
                    return match &mut self.wire {
                        Wire::Plain => decode(&text),
                        Wire::Compact => compact::decode(&text),
                        Wire::Packed(tokens) => compact::decode_packet(&text, Some(tokens), false),
                        Wire::Stream(stream) => stream.decode(&text),
                    }
                    .map(Some);
                }
                Message::Close(_) => return Err(NetError::Closed),
                Message::Ping(_) => {
                    timeout(self.io_timeout, self.socket.flush())
                        .await
                        .map_err(|_| NetError::Timeout("WebSocket pong"))?
                        .map_err(Box::new)?;
                }
                Message::Pong(_) => {}
                _ => return Err(NetError::Protocol("relay must send JSON text frames")),
            }
        }
    }

    pub async fn close(&mut self) {
        let _ = timeout(self.io_timeout, self.socket.close(None)).await;
    }
}

fn decode(text: &str) -> Result<Packet, NetError> {
    let wire: Value = serde_json::from_str(text)?;
    // Preserve the relay-only prefix before serde consumes the shared payload.
    let system_prefixes = match wire["type"].as_str() {
        Some("turn_bundle") => vec![system_prefix(&wire["bundle"])?],
        Some("reconnect_snapshot") => wire["bundles"]
            .as_array()
            .ok_or(NetError::Protocol(
                "reconnect snapshot requires turn history",
            ))?
            .iter()
            .map(system_prefix)
            .collect::<Result<_, _>>()?,
        _ => vec![],
    };
    Ok(Packet {
        stream_offer: wire["turnStream"].as_u64() == Some(3),
        message: serde_json::from_value(wire)?,
        system_prefixes,
    })
}

fn system_prefix(bundle: &Value) -> Result<usize, NetError> {
    let Some(raw) = bundle.get("systemCommandCount") else {
        return Ok(0);
    };
    let count = raw.as_u64().and_then(|n| usize::try_from(n).ok());
    match (count, bundle["commands"].as_array()) {
        (Some(n), Some(commands)) if n <= commands.len() => Ok(n),
        _ => Err(NetError::Protocol("invalid system command prefix")),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn wss_can_construct_the_default_client_config() {
        // Same provider selection as tokio-tungstenite, without contacting the Internet.
        let _builder = rustls::ClientConfig::builder();
    }

    #[test]
    fn reads_the_system_command_prefix_outside_the_shared_schema() {
        let wire = r#"{"type":"turn_bundle","bundle":{"turn":1,"startTick":3,"ticks":3,
            "systemCommandCount":1,"commands":[{"type":"toggle_auto_shelter","playerId":0,"enabled":true}]}}"#;
        let packet = decode(wire).expect("relay bundle");
        assert_eq!(packet.system_prefixes, [1]);
        assert!(decode(&wire.replace("Count\":1", "Count\":2")).is_err());
    }

    #[test]
    fn keeps_flat_author_metadata_in_the_wire_roundtrip() {
        let fixture: Value = serde_json::from_str(include_str!(
            "../../../tools/contract-gen/fixtures/task-257-co-rule.json"
        ))
        .expect("co-rule sample");
        let packet = decode(&fixture["turn"].to_string()).expect("attributed commands");
        let ServerNetMessage::TurnBundle { bundle } = &packet.message else {
            panic!("expected a turn bundle")
        };
        assert_eq!(bundle.commands[0].client_id.as_deref(), Some("peer-b"));
        assert_eq!(bundle.commands[1].command.player_id(), 0);
        assert_eq!(
            serde_json::to_value(packet.message).unwrap(),
            fixture["turn"]
        );
    }

    #[tokio::test]
    async fn negotiate_stream_only_with_both_offers_and_preserve_previous_wires() {
        use tokio_tungstenite::{
            accept_hdr_async,
            tungstenite::handshake::server::{Request, Response},
        };
        let server = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let endpoint = format!("ws://{}", server.local_addr().unwrap());
        // The end-to-end field revision and the proxy's transport offer
        // are independent. A future revision must still fail closed.
        for (upgrade, welcome_offer, version, field, expected_revision) in [
            (0, 0, 0, 0, 0),
            (0, 3, 0, 7, 7),
            (1, 3, 1, 1, 1),
            (2, 0, 2, 0, 0),
            (2, 3, 2, 2, 2),
            (2, 0, 2, 3, 3),
            (2, 0, 2, 4, 4),
            (2, 0, 2, 5, 5),
            (2, 0, 2, 6, 6),
            (2, 0, 2, 7, 7),
            (2, 0, 2, 8, 8),
            (2, 0, 2, 9, 0),
            (3, 0, 2, 7, 7),
            (3, 4, 2, 7, 7),
            (3, 3, 3, 7, 7),
            (3, 3, 3, 8, 8),
            (3, 3, 3, 9, 0),
        ] {
            let peer = async {
                let (stream, _) = server.accept().await.unwrap();
                #[allow(
                    clippy::result_large_err,
                    reason = "Tungstenite's upgrade callback requires its concrete HTTP error response"
                )]
                let mut socket = accept_hdr_async(stream, |_: &Request, mut response: Response| {
                    if upgrade > 0 {
                        response
                            .headers_mut()
                            .insert("x-empire-turns", "1".parse().unwrap());
                    }
                    if upgrade >= 2 {
                        response
                            .headers_mut()
                            .insert("x-empire-tokens", "2".parse().unwrap());
                    }
                    if upgrade == 3 {
                        response
                            .headers_mut()
                            .insert("x-empire-stream", "3".parse().unwrap());
                    }
                    Ok(response)
                })
                .await
                .unwrap();
                let server_version = if field > 0 {
                    format!("{LOCKSTEP_PROTOCOL_VERSION}+field{field}")
                } else {
                    LOCKSTEP_PROTOCOL_VERSION.to_owned()
                };
                let mut welcome = serde_json::json!({"type":"welcome","clientId":"p","serverVersion":server_version,"protocolVersion":LOCKSTEP_PROTOCOL_VERSION});
                if welcome_offer > 0 {
                    welcome["turnStream"] = welcome_offer.into();
                }
                socket
                    .send(Message::text(welcome.to_string()))
                    .await
                    .unwrap();
                if version > 0 {
                    assert_eq!(
                        socket.next().await.unwrap().unwrap(),
                        Message::text(format!("@turns:{version}"))
                    );
                }
                socket.next().await.unwrap().unwrap()
            };
            let client = async {
                let limit = Duration::from_secs(2);
                let (mut relay, _) = Relay::open(&endpoint, limit, limit).await.unwrap();
                // The newest transport may still lead to an older game relay.
                assert_eq!(relay.field_revision, expected_revision);
                relay
                    .send(&ClientNetMessage::TurnCommands {
                        turn: 2,
                        commands: vec![],
                    })
                    .await
                    .unwrap();
            };
            let (frame, ()) = tokio::join!(peer, client);
            assert_eq!(
                frame,
                Message::text(match version {
                    0 => r#"{"type":"turn_commands","turn":2,"commands":[]}"#,
                    1 => "T[2,[]]",
                    2 => "T[2\x1f",
                    _ => "#",
                })
            );
        }
    }

    #[tokio::test]
    async fn welcome_has_an_independent_timeout_after_websocket_handshake() {
        let server = tokio::net::TcpListener::bind("127.0.0.1:0")
            .await
            .expect("listener");
        let endpoint = format!("ws://{}", server.local_addr().expect("address"));
        let stalled = tokio::spawn(async move {
            let (stream, _) = server.accept().await.expect("connect");
            let _websocket = tokio_tungstenite::accept_async(stream)
                .await
                .expect("upgrade");
            std::future::pending::<()>().await;
        });
        let result =
            Relay::open(&endpoint, Duration::from_secs(2), Duration::from_millis(25)).await;
        stalled.abort();
        assert!(matches!(result, Err(NetError::Timeout("relay welcome"))));
    }
}
