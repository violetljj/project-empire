//! V3 stream abbreviations, paired with tools/mp-server/src/turn-stream.ts.
//! No gameplay prediction. Every absolute tick, turn and command still goes
//! through the normal room and TurnWindow checks.
use empire_contracts::generated::{ClientNetMessage, LockstepTurnBundle, ServerNetMessage};

use super::{NetError, Packet, compact, selection, tokens};

#[derive(Default)]
pub(super) struct TurnStream {
    tokens: tokens::TurnTokens,
    roster: Option<Box<ServerNetMessage>>,
    pub(super) sent_hash: Option<u32>,
}

/// First printable byte carries the tag and four low bits; subsequent
/// bytes add six bits each. Neither tag overlaps ordinary V2 messages.
fn counter(tag: u8, mut value: u32) -> String {
    let mut out = String::with_capacity(6);
    out.push(char::from(tag + (value & 15) as u8));
    value >>= 4;
    while value != 0 {
        out.push(char::from(33 + (value & 63) as u8));
        value >>= 6;
    }
    out
}

impl TurnStream {
    pub(super) fn encode(&self, message: &ClientNetMessage) -> Result<String, NetError> {
        match message {
            ClientNetMessage::TurnCommands { turn, commands } if commands.is_empty() => {
                Ok(counter(33, *turn))
            }
            ClientNetMessage::TurnCommands { .. } => Ok(selection::pack(tokens::pack(
                &compact::encode(message)?,
                true,
            ))),
            ClientNetMessage::HashReport { tick, state_hash }
                if self.sent_hash == Some(*state_hash) =>
            {
                Ok(counter(49, *tick))
            }
            ClientNetMessage::Ping { sent_at, rtt_ms } => {
                Ok(format!("p{}", serde_json::to_string(&(sent_at, rtt_ms))?))
            }
            _ => tokens::encode(message),
        }
    }

    pub(super) fn decode(&mut self, text: &str) -> Result<Packet, NetError> {
        let message = if let Some(body) = text.strip_prefix('L') {
            self.latencies(body)?
        } else if let Some(body) = text.strip_prefix('P') {
            ServerNetMessage::Pong {
                sent_at: serde_json::from_str(body)?,
            }
        } else {
            let packet = compact::decode_packet(text, Some(&mut self.tokens), true)?;
            self.observe(&packet.message);
            return Ok(packet);
        };
        Ok(Packet {
            message,
            system_prefixes: vec![],
            stream_offer: false,
        })
    }

    fn observe(&mut self, message: &ServerNetMessage) {
        let (room, your_seat_index, your_client_id, reconnect_token) = match message {
            ServerNetMessage::RoomState {
                room,
                your_seat_index,
                your_client_id,
                reconnect_token,
            }
            | ServerNetMessage::MatchStarted {
                room,
                your_seat_index,
                your_client_id,
                reconnect_token,
                ..
            } => (
                room,
                your_seat_index,
                your_client_id,
                reconnect_token.clone(),
            ),
            ServerNetMessage::ReconnectSnapshot {
                room,
                your_seat_index,
                your_client_id,
                reconnect_token,
                ..
            } => (
                room,
                your_seat_index,
                your_client_id,
                Some(reconnect_token.clone()),
            ),
            _ => return,
        };
        if !matches!(message, ServerNetMessage::RoomState { .. }) {
            self.sent_hash = None;
        }
        self.roster = Some(Box::new(ServerNetMessage::RoomState {
            room: room.clone(),
            your_seat_index: *your_seat_index,
            your_client_id: your_client_id.clone(),
            reconnect_token,
        }));
    }

    fn latencies(&self, text: &str) -> Result<ServerNetMessage, NetError> {
        if text.len() > 128 {
            return Err(NetError::Protocol("oversized latency update"));
        }
        let (code, times): (String, Vec<Option<u16>>) = serde_json::from_str(text)?;
        let Some(mut message) = self.roster.as_deref().cloned() else {
            return Err(NetError::Protocol("missing roster for latency update"));
        };
        let ServerNetMessage::RoomState { room, .. } = &mut message else {
            return Err(NetError::Protocol("invalid latency reference"));
        };
        if code != room.room_code
            || times.len() != room.seats.len()
            || !(2..=8).contains(&times.len())
            || times.iter().flatten().any(|&rtt| rtt > 60_000)
        {
            return Err(NetError::Protocol("invalid room latency update"));
        }
        for (seat, time) in room.seats.iter_mut().zip(times) {
            seat.rtt_ms = time.map(i32::from);
        }
        Ok(message)
    }
}

fn number(text: &str) -> Result<u32, NetError> {
    if text.len() > 7
        || (text.len() > 1 && text.starts_with('0'))
        || !text
            .bytes()
            .all(|b| b.is_ascii_digit() || b.is_ascii_lowercase())
    {
        return Err(NetError::Protocol("invalid turn number"));
    }
    u32::from_str_radix(text, 36).map_err(|_| NetError::Protocol("turn number outside range"))
}

// Length of V1's [turn,startTick,ticks,prefix,<commands>], excluding the array.
fn envelope(turn: u32, start: u32, ticks: u32, prefix: u32) -> usize {
    let digits = |n: u32| n.checked_ilog10().unwrap_or(0) as usize + 1;
    6 + digits(turn) + digits(start) + digits(ticks) + digits(prefix)
}

pub(super) fn next_idle(
    previous: &LockstepTurnBundle,
    remaining: &mut usize,
) -> Result<LockstepTurnBundle, NetError> {
    let ticks = previous
        .ticks
        .ok_or(NetError::Protocol("missing idle clock"))?;
    let turn = previous
        .turn
        .checked_add(1)
        .ok_or(NetError::Protocol("turn overflow"))?;
    let start_tick = previous
        .start_tick
        .checked_add(ticks)
        .ok_or(NetError::Protocol("turn tick overflow"))?;
    // One byte for the newline has already been debited as the dot itself.
    *remaining = remaining
        .checked_sub(envelope(turn, start_tick, ticks, 0) + 2)
        .ok_or(NetError::Protocol("expanded turn frame exceeds limit"))?;
    Ok(LockstepTurnBundle {
        turn,
        start_tick,
        ticks: Some(ticks),
        commands: vec![],
    })
}

/// A..J encode 1..10 ticks. The relay only omits startTick for exact
/// fixed-clock rows. An optional ;count marks system commands. The packed
/// command array begins with '['; an absent array is exactly an idle turn.
pub(super) fn row(
    text: &str,
    dictionary: &tokens::TurnTokens,
    scratch: &mut String,
    remaining: &mut usize,
) -> Result<(LockstepTurnBundle, usize), NetError> {
    let ticks = u32::from(text.as_bytes()[0] - b'@');
    let (header, body) = text.split_at(text.find('[').unwrap_or(text.len()));
    let (clock, prefix) = match header[1..].split_once(';') {
        Some((clock, count)) => (clock, number(count)?),
        None => (&header[1..], 0),
    };
    let (turn, start_tick) = match clock.split_once(':') {
        Some((id, tick)) => (number(id)?, number(tick)?),
        None => {
            let turn = number(clock)?;
            let start = turn
                .checked_mul(ticks)
                .ok_or(NetError::Protocol("turn tick overflow"))?;
            (turn, start)
        }
    };
    // Count the full V1 [turn,startTick,ticks,prefix,commands] envelope.
    // Selection and dictionary expansion charge the same frame budget.
    let expanded = envelope(turn, start_tick, ticks, prefix) + if body.is_empty() { 2 } else { 0 };
    *remaining = remaining
        .checked_sub(expanded.saturating_sub(header.len()))
        .ok_or(NetError::Protocol("expanded turn frame exceeds limit"))?;
    let commands = if body.is_empty() {
        Vec::new()
    } else {
        let values = selection::expand(body, remaining)?;
        serde_json::from_str(dictionary.expand(&values, scratch, remaining, true)?)?
    };
    if prefix as usize > commands.len() {
        return Err(NetError::Protocol("invalid system command prefix"));
    }
    Ok((
        LockstepTurnBundle {
            turn,
            start_tick,
            ticks: Some(ticks),
            commands,
        },
        prefix as usize,
    ))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn identical_checkpoints_still_report_every_absolute_tick() {
        let mut stream = TurnStream::default();
        let hash = |tick, state_hash| ClientNetMessage::HashReport { tick, state_hash };
        assert_eq!(stream.encode(&hash(15, 42)).unwrap(), "hf0000002a");
        stream.sent_hash = Some(42);
        for (tick, empty, repeated) in [
            (0, "!", "1"),
            (15, "0", "@"),
            (16, "!\"", "1\""),
            (100, "%'", "5'"),
            (1024, "!!\"", "1!\""),
            (u32::MAX, "0````0", "@````0"),
        ] {
            let turn = ClientNetMessage::TurnCommands {
                turn: tick,
                commands: vec![],
            };
            assert_eq!(stream.encode(&turn).unwrap(), empty);
            assert_eq!(stream.encode(&hash(tick, 42)).unwrap(), repeated);
        }
        assert_eq!(stream.encode(&hash(101, 43)).unwrap(), "h650000002b");
        assert_eq!(
            stream
                .encode(&ClientNetMessage::Ping {
                    sent_at: 9.5,
                    rtt_ms: None
                })
                .unwrap(),
            "p[9.5,null]"
        );
        assert_eq!(
            stream.decode("P9.5").unwrap().message,
            ServerNetMessage::Pong { sent_at: 9.5 }
        );
    }

    #[test]
    fn latency_keyframe_keeps_private_fields_and_rejects_partial_updates() {
        let mut stream = TurnStream::default();
        let updates = r#"L["ROOM44",[null,60]]"#;
        assert!(stream.decode(updates).is_err());
        let state = json!({
            "type": "match_started", "yourSeatIndex": 1, "yourClientId": "peer", "reconnectToken": "test-token",
            "room": { "roomCode": "ROOM44", "phase": "playing", "hostClientId": "host", "config": { "seed": 45 },
                "seats": [
                    {"seatIndex":0,"occupant":"human","clientId":"host","name":"甲","civId":"a","team":0,"rttMs":20},
                    {"seatIndex":1,"occupant":"human","clientId":"peer","name":"乙","civId":"b","team":1}
                ] }
        });
        stream.sent_hash = Some(77);
        stream.decode(&state.to_string()).unwrap();
        assert_eq!(stream.sent_hash, None);
        let mut next = state;
        next["type"] = json!("room_state");
        next["room"]["seats"][0]["rttMs"] = json!(null);
        next["room"]["seats"][1]["rttMs"] = json!(60);
        assert_eq!(
            stream.decode(updates).unwrap().message,
            serde_json::from_value::<ServerNetMessage>(next).unwrap()
        );
        for bad in [
            r#"L["XXXX",[0,1]]"#,
            r#"L["ROOM44",[1]]"#,
            r#"L["ROOM44",[0,1,2]]"#,
            r#"L["ROOM44",[60001,0]]"#,
            r#"L["ROOM44",[-1,0]]"#,
        ] {
            assert!(stream.decode(bad).is_err());
        }
    }

    #[test]
    fn independent_idle_rows_preserve_adaptive_ticks_and_the_history_byte_limit() {
        let mut stream = TurnStream::default();
        let header = r#"R{"type":"reconnect_snapshot","room":{"roomCode":"ABCDE2","hostClientId":"p","phase":"playing","config":{"seed":7},"seats":[]},"yourSeatIndex":0,"initialSeats":[],"reconnectToken":"token","bundles":[],"currentTurn":3}"#;
        let rows = "C0\nA1:3\n[2,4,3,0,[]]";
        let history = stream.decode(&format!("{header}\n{rows}")).unwrap();
        let ServerNetMessage::ReconnectSnapshot { bundles, .. } = history.message else {
            panic!("missing history")
        };
        assert_eq!(history.system_prefixes, [0, 0, 0]);
        assert_eq!(
            bundles
                .iter()
                .map(|b| (b.turn, b.start_tick, b.ticks))
                .collect::<Vec<_>>(),
            [(0, 0, Some(3)), (1, 3, Some(1)), (2, 4, Some(3))]
        );
        for (bundle, row) in bundles.into_iter().zip(rows.lines()) {
            let live = if row.starts_with('[') {
                format!("T{row}")
            } else {
                row.to_owned()
            };
            assert_eq!(
                stream.decode(&live).unwrap().message,
                ServerNetMessage::TurnBundle { bundle }
            );
        }
        assert!(compact::decode_packet("C0", Some(&mut stream.tokens), false).is_err());
        for bad in [
            "A", "J1z141z3", "A1z141z4", "A:1", "A1:", "C+1", "C1::2", "C0;1", "C0;1[]", "K0",
            "C河",
        ] {
            assert!(stream.decode(bad).is_err(), "{bad}");
        }
        let mut remaining = "[1234,3702,3,0,[]]".len() - "Cya".len();
        let (turn, _) = row("Cya", &stream.tokens, &mut String::new(), &mut remaining).unwrap();
        assert_eq!((turn.turn, turn.start_tick, remaining), (1234, 3702, 0));
        assert!(row("Cya", &stream.tokens, &mut String::new(), &mut remaining).is_err());
    }

    #[test]
    fn only_reconnect_rows_can_append_idle_turns_and_never_repeat_an_order() {
        let mut stream = TurnStream::default();
        let header = r#"R{"type":"reconnect_snapshot","room":{"roomCode":"ABCDE2","hostClientId":"p","phase":"playing","config":{"seed":7},"seats":[]},"yourSeatIndex":0,"initialSeats":[],"reconnectToken":"token","bundles":[],"currentTurn":6}"#;
        let rows = "C0;1[\x03\x0e\x040\x0f}]..\nA3:9..";
        let packet = stream.decode(&format!("{header}\n{rows}")).unwrap();
        let ServerNetMessage::ReconnectSnapshot { bundles, .. } = packet.message else {
            panic!("missing snapshot")
        };
        assert_eq!(packet.system_prefixes, [1, 0, 0, 0, 0, 0]);
        assert_eq!(bundles[0].commands.len(), 1);
        assert!(bundles[1..].iter().all(|row| row.commands.is_empty()));
        assert_eq!(
            bundles.iter().map(|row| row.start_tick).collect::<Vec<_>>(),
            [0, 3, 6, 9, 10, 11]
        );
        let mut exact = "[1,3,3,0,[]]".len();
        assert_eq!(next_idle(&bundles[0], &mut exact).unwrap(), bundles[1]);
        assert_eq!(exact, 0);
        assert!(next_idle(&bundles[0], &mut exact).is_err());
        for bad in [
            "C0....",
            "C0......",
            ".C0....",
            "A1z141z3.....",
            "A0:1z141z3.....",
        ] {
            assert!(stream.decode(&format!("{header}\n{bad}")).is_err());
        }
        assert!(stream.decode("C0.").is_err());
        assert!(stream.decode("C0[].").is_err());
    }

    #[test]
    fn mixed_system_and_group_orders_are_identical_live_and_after_reconnect() {
        let mut stream = TurnStream::default();
        let header = r#"R{"type":"reconnect_snapshot","room":{"roomCode":"ABCDE2","hostClientId":"p","phase":"playing","config":{"seed":7},"seats":[]},"yourSeatIndex":0,"initialSeats":[{"seatIndex":0,"occupant":"human","clientId":"p","name":"甲","civId":"a","team":0}],"reconnectToken":"token","bundles":[],"currentTurn":1}"#;
        let encoded = "C0;1[\x03\x0e\x040\x0f},\x03\x0b\x040\x06\tS##~\x0732002\x0828000}\x01!}]";
        let v1 = r#"T[0,0,3,1,[{"type":"toggle_auto_shelter","playerId":0,"enabled":true},{"type":"move","playerId":0,"entityIds":[41,42],"target":{"x":32002,"y":28000},"clientId":"p"}]]"#;
        let history = stream.decode(&format!("{header}\n{encoded}")).unwrap();
        let ServerNetMessage::ReconnectSnapshot { bundles, .. } = history.message else {
            panic!("missing history")
        };
        assert_eq!(history.system_prefixes, [1]);
        let live = stream.decode(encoded).unwrap();
        assert_eq!(live.system_prefixes, [1]);
        assert_eq!(live.message, compact::decode(v1).unwrap().message);
        assert_eq!(
            live.message,
            ServerNetMessage::TurnBundle {
                bundle: bundles[0].clone()
            }
        );
        let mut budget = v1.len() - 1 - encoded.len();
        row(encoded, &stream.tokens, &mut String::new(), &mut budget).unwrap();
        assert_eq!(budget, 0);
    }
}
