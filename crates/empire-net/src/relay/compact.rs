//! Transport-only encoding paired with tools/mp-server/src/turn-codec.ts.
//! No delta state: every turn retains its own number, tick, length and authors.
use empire_contracts::generated::{
    ClientNetMessage, LockstepCommand, LockstepTurnBundle, ServerNetMessage,
};

use super::{NetError, Packet};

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
    if let Some(body) = text.strip_prefix('T') {
        let (bundle, prefix) = turn(body)?;
        return Ok(Packet {
            message: ServerNetMessage::TurnBundle { bundle },
            system_prefixes: vec![prefix],
        });
    }
    let Some(body) = text.strip_prefix('R') else {
        return super::decode(text);
    };
    // Parse each history row directly into its final typed representation.
    // Do not allocate from an untrusted currentTurn or build a JSON DOM.
    let mut lines = body.split('\n');
    let mut message: ServerNetMessage = serde_json::from_str(lines.next().expect("first slice"))?;
    let ServerNetMessage::ReconnectSnapshot {
        bundles,
        current_turn,
        ..
    } = &mut message
    else {
        return Err(NetError::Protocol("expected reconnect header"));
    };
    if !bundles.is_empty() {
        return Err(NetError::Protocol("unexpected inline history"));
    }
    let mut system_prefixes = Vec::new();
    for line in lines {
        if bundles.len() >= *current_turn as usize {
            return Err(NetError::Protocol("excess reconnect turns"));
        }
        let (bundle, prefix) = turn(line)?;
        bundles.push(bundle);
        system_prefixes.push(prefix);
    }
    if bundles.len() != *current_turn as usize {
        return Err(NetError::Protocol("incomplete reconnect history"));
    }
    Ok(Packet {
        message,
        system_prefixes,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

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
