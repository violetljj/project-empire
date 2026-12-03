use empire_contracts::generated::{
    AssetManifest, ClientNetMessage, ContentPack, DesktopHudActionRequest, DesktopHudOutcome,
    DesktopHudSaveSlot, HegemonyProgress,
    LockstepTurnBundle, MapDocument, NetRoomConfig,
    NetRoomState, NetSeatState, PlayerHudState, RenderSnapshot, ReplayDocument, ServerNetMessage,
    SimCommand, SimEvent,
};
use serde::{Deserialize, Serialize, de::DeserializeOwned};
use serde_json::Value;
use std::error::Error;
use std::io::{self, BufReader, BufWriter, Write};

#[derive(Deserialize)]
struct Fixture {
    kind: String,
    label: String,
    value: Value,
}

fn roundtrip<T: DeserializeOwned + Serialize>(value: Value) -> serde_json::Result<Value> {
    serde_json::to_value(serde_json::from_value::<T>(value)?)
}

fn process(fixture: Fixture) -> Result<Value, Box<dyn Error>> {
    let value = fixture.value;
    let response = match fixture.kind.as_str() {
        "AssetManifest" => roundtrip::<AssetManifest>(value),
        "ClientNetMessage" => roundtrip::<ClientNetMessage>(value),
        "ContentPack" => roundtrip::<ContentPack>(value),
        "DesktopHudActionRequest" => roundtrip::<DesktopHudActionRequest>(value),
        "DesktopHudOutcome" => roundtrip::<DesktopHudOutcome>(value),
        "DesktopHudSaveSlot" => roundtrip::<DesktopHudSaveSlot>(value),
        "HegemonyProgress" => roundtrip::<HegemonyProgress>(value),
        "LockstepTurnBundle" => roundtrip::<LockstepTurnBundle>(value),
        "MapDocument" => roundtrip::<MapDocument>(value),
        "NetRoomConfig" => roundtrip::<NetRoomConfig>(value),
        "NetRoomState" => roundtrip::<NetRoomState>(value),
        "NetSeatState" => roundtrip::<NetSeatState>(value),
        "PlayerHudState" => roundtrip::<PlayerHudState>(value),
        "RenderSnapshot" => roundtrip::<RenderSnapshot>(value),
        "ReplayDocument" => roundtrip::<ReplayDocument>(value),
        "ServerNetMessage" => roundtrip::<ServerNetMessage>(value),
        "SimCommand" => roundtrip::<SimCommand>(value),
        "SimEvent" => roundtrip::<SimEvent>(value),
        _ => return Err(format!("unknown fixture kind {}", fixture.kind).into()),
    };
    response.map_err(|error| format!("{} {}: {error}", fixture.kind, fixture.label).into())
}

fn main() -> Result<(), Box<dyn Error>> {
    let requests: Vec<Fixture> = serde_json::from_reader(BufReader::new(io::stdin().lock()))?;
    let responses = requests.into_iter().map(process).collect::<Result<Vec<_>, _>>()?;
    let mut output = BufWriter::new(io::stdout().lock());
    serde_json::to_writer(&mut output, &responses)?;
    output.flush()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn room_patch_keeps_omitted_defaults_optional() -> serde_json::Result<()> {
        let wire = json!({"type": "update_room_config", "config": {"seed": 4_294_967_295_i64}});
        assert_eq!(roundtrip::<ClientNetMessage>(wire.clone())?, wire);
        Ok(())
    }

    #[test]
    fn campaign_command_distinguishes_explicit_null_and_missing_directive() -> serde_json::Result<()> {
        let clear = json!({"type": "set_campaign_directive", "playerId": 0, "directive": null});
        let missing = json!({"type": "set_campaign_directive", "playerId": 0});
        assert_eq!(roundtrip::<SimCommand>(clear.clone())?, clear);
        assert!(roundtrip::<SimCommand>(missing).is_err());
        Ok(())
    }

    #[test]
    fn relay_accepts_hashes_across_the_full_u32_range() -> serde_json::Result<()> {
        let wire = json!({"type": "hash_report", "tick": 12, "stateHash": u32::MAX});
        assert_eq!(roundtrip::<ClientNetMessage>(wire.clone())?, wire);
        Ok(())
    }
}
