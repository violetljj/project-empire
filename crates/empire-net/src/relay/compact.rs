//! Transport-only encoding paired with tools/mp-server/src/turn-codec.ts.
//! No delta state: every turn retains its own number, tick, length and authors.
use empire_contracts::generated::{
    ClientNetMessage, LockstepCommand, LockstepTurnBundle, ServerNetMessage,
};

use super::{NetError, Packet, stream, tokens::TurnTokens};

pub(super) fn encode(message: &ClientNetMessage) -> Result<String, NetError> {
    Ok(match message {
        ClientNetMessage::HashReport { tick, state_hash } => format!("H[{tick},{state_hash}]"),
        ClientNetMessage::TurnCommands { turn, commands } if commands.is_empty() => {
            format!("T[{turn},[]]")
        }
        ClientNetMessage::TurnCommands { turn, commands } => {
            format!("T{}", serde_json::to_string(&(turn, commands))?)
        }
        _ => serde_json::to_string(message)?,
    })
}

fn turn(text: &str) -> Result<(LockstepTurnBundle, usize), NetError> {
    let (turn, start_tick, ticks, prefix, commands): (
        u32,
        u32,
        Option<u32>,
        usize,
        Vec<LockstepCommand>,
    ) = serde_json::from_str(text)?;
    if prefix > commands.len() {
        return Err(NetError::Protocol("invalid system command prefix"));
    }
    Ok((
        LockstepTurnBundle {
            turn,
            start_tick,
            ticks,
            commands,
        },
        prefix,
    ))
}

pub(super) fn decode(text: &str) -> Result<Packet, NetError> {
    decode_packet(text, None, false)
}

pub(super) fn decode_packet(
    text: &str,
    mut tokens: Option<&mut TurnTokens>,
    stream: bool,
) -> Result<Packet, NetError> {
    // Match the relay's original single-frame ceiling, across ALL history rows.
    let short = stream && matches!(text.as_bytes().first(), Some(b'A'..=b'J'));
    let mut remaining = if tokens.is_some() && (short || text.starts_with(['T', 'R'])) {
        (16_usize << 20)
            // Live V3 rows omit V1's leading T. History rows never had it.
            .checked_sub(text.len() + usize::from(short))
            .ok_or(NetError::Protocol("turn frame exceeds limit"))?
    } else {
        0
    };
    let mut scratch = String::new();
    let mut read =
        |row: &str, dictionary: Option<&TurnTokens>, remaining: &mut usize| match dictionary {
            Some(dictionary) if stream && matches!(row.as_bytes().first(), Some(b'A'..=b'J')) => {
                stream::row(row, dictionary, &mut scratch, remaining)
            }
            Some(dictionary) => turn(dictionary.expand(row, &mut scratch, remaining, stream)?),
            None => turn(row),
        };
    if let Some(body) = text.strip_prefix('T').or_else(|| short.then_some(text)) {
        let (bundle, prefix) = read(body, tokens.as_deref(), &mut remaining)?;
        return Ok(Packet {
            message: ServerNetMessage::TurnBundle { bundle },
            system_prefixes: vec![prefix],
            stream_offer: false,
        });
    }
    let Some(body) = text.strip_prefix('R') else {
        let packet = super::decode(text)?;
        if let Some(dictionary) = tokens
            && let ServerNetMessage::MatchStarted {
                room,
                initial_seats,
                ..
            } = &packet.message
        {
            dictionary.open(initial_seats.as_deref().unwrap_or(&room.seats));
        }
        return Ok(packet);
    };
    // Parse each history row directly into its final typed representation.
    // Do not allocate from an untrusted currentTurn or build a JSON DOM.
    let mut lines = body.split('\n');
    let mut message: ServerNetMessage = serde_json::from_str(lines.next().expect("first slice"))?;
    let ServerNetMessage::ReconnectSnapshot {
        bundles,
        current_turn,
        initial_seats,
        ..
    } = &mut message
    else {
        return Err(NetError::Protocol("expected reconnect header"));
    };
    if !bundles.is_empty() {
        return Err(NetError::Protocol("unexpected inline history"));
    }
    if let Some(dictionary) = tokens.as_deref_mut() {
        dictionary.open(initial_seats);
    }
    let mut system_prefixes = Vec::new();
    for line in lines {
        // A dot is exactly one additional idle turn on this row's clock.
        // It cannot terminate a packed command array. Never read a run
        // length from the peer or accept continuations on a live frame.
        let row = if stream && matches!(line.as_bytes().first(), Some(b'A'..=b'J')) {
            line.trim_end_matches('.')
        } else {
            line
        };
        let tail = line.len() - row.len();
        if bundles.len() + tail >= *current_turn as usize {
            return Err(NetError::Protocol("excess reconnect turns"));
        }
        let (mut bundle, mut prefix) = read(row, tokens.as_deref(), &mut remaining)?;
        for _ in 0..tail {
            let idle = stream::next_idle(&bundle, &mut remaining)?;
            bundles.push(bundle);
            system_prefixes.push(prefix);
            bundle = idle;
            prefix = 0;
        }
        bundles.push(bundle);
        system_prefixes.push(prefix);
    }
    if bundles.len() != *current_turn as usize {
        return Err(NetError::Protocol("incomplete reconnect history"));
    }
    Ok(Packet {
        message,
        system_prefixes,
        stream_offer: false,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn restores_coauthors_before_validating_commands_and_reuses_the_opening_table() {
        let header = r#"R{"type":"reconnect_snapshot","room":{"roomCode":"ABCDE2","hostClientId":"a","phase":"playing","config":{"seed":7},"seats":[]},"yourSeatIndex":0,"initialSeats":[{"seatIndex":0,"occupant":"human","clientId":"a","coRulers":["a","b"],"civId":"aegis_kingdom","name":"A","team":0}],"reconnectToken":"token","bundles":[],"currentTurn":1}"#;
        let row = "[0,0,3,0,[\x020\x05\x0e\x0f\x01#}]]";
        let mut dictionary = TurnTokens::default();
        let packet =
            decode_packet(&format!("{header}\n{row}"), Some(&mut dictionary), false).unwrap();
        let ServerNetMessage::ReconnectSnapshot { bundles, .. } = packet.message else {
            panic!("expected history")
        };
        assert_eq!(bundles[0].commands[0].client_id.as_deref(), Some("b"));
        let frame = format!("T{row}");
        let live = decode_packet(&frame, Some(&mut dictionary), false).unwrap();
        assert_eq!(
            live.message,
            ServerNetMessage::TurnBundle {
                bundle: bundles[0].clone()
            }
        );
        assert!(decode(&frame).is_err());
        assert!(decode_packet(&frame.replace('#', "$"), Some(&mut dictionary), false).is_err());
        assert!(decode_packet("T[0,0,3,0,[\x01", Some(&mut dictionary), false).is_err());
        assert!(decode_packet("T[0,0,3,0,[\x01河", Some(&mut dictionary), false).is_err());
    }

    #[test]
    fn history_matches_live_rows_and_keeps_system_and_player_order() {
        let header = r#"R{"type":"reconnect_snapshot","room":{"roomCode":"ABCDE2","hostClientId":"p","phase":"playing","config":{"seed":7},"seats":[]},"yourSeatIndex":0,"initialSeats":[],"reconnectToken":"token","bundles":[],"currentTurn":2}"#;
        let row = r#"[1,3,5,1,[{"type":"toggle_auto_shelter","playerId":0,"enabled":true},{"type":"move","playerId":0,"entityIds":[42],"target":{"x":1500,"y":500},"clientId":"p"}]]"#;
        let history = format!("{header}\n[0,0,3,0,[]]\n{row}");
        let packet = decode(&history).expect("history");
        let ServerNetMessage::ReconnectSnapshot { bundles, .. } = packet.message else {
            panic!("wrong packet")
        };
        assert_eq!(packet.system_prefixes, [0, 1]);
        assert_eq!(bundles[1].commands[1].client_id.as_deref(), Some("p"));
        let live = decode(&format!("T{row}")).expect("live");
        assert_eq!(live.system_prefixes, [1]);
        assert_eq!(
            live.message,
            ServerNetMessage::TurnBundle {
                bundle: bundles[1].clone()
            }
        );
        assert!(decode(header).is_err());
        assert!(decode(&format!("{history}\n{row}")).is_err());
        assert!(decode("T[0,0,3,1,[]]").is_err());
        assert!(decode("T[-1,0,3,0,[]]").is_err());
        assert!(decode("T[0,0,3,0,[],0]").is_err());
        assert!(super::super::decode("T[0,0,3,0,[]]").is_err());
    }
}
