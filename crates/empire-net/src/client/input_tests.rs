use std::convert::Infallible;

use empire_contracts::generated::{LOCKSTEP_PROTOCOL_VERSION, LockstepTurnBundle};
use futures_util::{SinkExt, StreamExt};
use tokio_tungstenite::tungstenite::Message;

use super::*;

struct Sink;

impl TurnSink for Sink {
    type Error = Infallible;

    fn reset(&mut self, _: &NetRoomState, _: &[NetSeatState], _: i32) -> Result<(), Self::Error> {
        Ok(())
    }

    fn step(&mut self, _: u32, _: &[SimCommand]) -> Result<u32, Self::Error> {
        Ok(0)
    }
}

#[tokio::test]
async fn input_wait_returns_before_sealing_and_reentry_sends_the_ready_slot_once() {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let endpoint = format!("ws://{}", listener.local_addr().unwrap());
    let welcome = async {
        let (stream, _) = listener.accept().await.unwrap();
        let mut peer = tokio_tungstenite::accept_async(stream).await.unwrap();
        let message = serde_json::json!({
            "type": "welcome", "clientId": "p",
            "serverVersion": LOCKSTEP_PROTOCOL_VERSION, "protocolVersion": LOCKSTEP_PROTOCOL_VERSION
        });
        peer.send(Message::text(message.to_string())).await.unwrap();
        peer
    };
    let connect = LockstepClient::connect(endpoint, "test", ClientTimeouts::default());
    let (mut peer, client) = tokio::join!(welcome, connect);
    let mut client = client.unwrap();
    let room: NetRoomState = serde_json::from_value(serde_json::json!({
        "roomCode": "TEST22", "hostClientId": "p", "phase": "playing",
        "config": {"seed": 225},
        "seats": [{"seatIndex": 0, "occupant": "human", "clientId": "p",
            "name": "Host", "civId": "aegis_kingdom", "team": 0}]
    }))
    .unwrap();
    let mut window = client.new_window(&room, &room.seats, 0).unwrap();
    let first = LockstepTurnBundle {
        turn: 0,
        start_tick: 0,
        ticks: Some(2),
        commands: vec![],
    };
    assert!(window.apply(&first, 0, &mut Sink, false).unwrap().is_some());
    let slot = window.next_submission();
    client.next_ping = Instant::now() + Duration::from_secs(3);
    window.reset_pacing(Instant::now());
    let due = window.submission_due().unwrap();
    client.window = Some(window);

    // No incoming packets. A normal pump would seal the empty turn inside
    // this long wait. A session must get its inbox back on that same wake.
    let idle = client
        .pump_for_input(&mut Sink, Duration::from_secs(1))
        .await
        .unwrap();
    assert!(idle.is_none());
    assert!(Instant::now() >= due);
    let order = SimCommand::ToggleAutoShelter {
        player_id: 0,
        queued: None,
        enabled: true,
    };
    assert_eq!(client.queue_tracked(order.clone()).unwrap(), slot);

    // Even a zero wait must service a ready slot, not busy-loop or defer it.
    for _ in 0..2 {
        let event = client
            .pump_for_input(&mut Sink, Duration::ZERO)
            .await
            .unwrap();
        assert!(event.is_none());
    }
    assert_eq!(client.window.as_ref().unwrap().next_submission(), slot + 1);
    let packet = tokio::time::timeout(Duration::from_secs(1), peer.next())
        .await
        .unwrap()
        .unwrap()
        .unwrap();
    let expected = ClientNetMessage::TurnCommands {
        turn: slot,
        commands: vec![order],
    };
    assert_eq!(
        packet,
        Message::text(serde_json::to_string(&expected).unwrap())
    );
}
