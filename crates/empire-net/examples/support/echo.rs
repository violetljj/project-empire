use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{NetRoomState, NetSeatState, SimCommand};
use empire_net::TurnSink;

pub const ECHO_BUILD: &str = "task-225-echo-v1";

#[derive(Default)]
pub struct Echo {
    pub tick: u32,
    pub hash: u32,
    pub users_seen: BTreeSet<i32>,
    pub ai_enabled: u32,
    pub ai_disabled: u32,
    pub hashes: BTreeMap<u32, u32>,
}

impl Echo {
    fn mix(&mut self, bytes: &[u8]) {
        for byte in bytes {
            self.hash = (self.hash ^ u32::from(*byte)).wrapping_mul(16_777_619);
        }
    }
}

impl TurnSink for Echo {
    type Error = serde_json::Error;

    fn reset(
        &mut self,
        room: &NetRoomState,
        _: &[NetSeatState],
        _: i32,
    ) -> Result<(), Self::Error> {
        *self = Self {
            hash: 2_166_136_261,
            ..Self::default()
        };
        self.mix(&room.config.seed.to_le_bytes());
        Ok(())
    }

    fn step(&mut self, tick: u32, commands: &[SimCommand]) -> Result<u32, Self::Error> {
        assert_eq!(tick, self.tick, "relay tick order");
        self.mix(&tick.to_le_bytes());
        self.mix(&(commands.len() as u32).to_le_bytes());
        for command in commands {
            match command {
                SimCommand::ToggleAutoShelter { player_id, .. } => {
                    self.users_seen.insert(*player_id);
                }
                SimCommand::SetPlayerAutopilot { enabled: true, .. } => self.ai_enabled += 1,
                SimCommand::SetPlayerAutopilot { enabled: false, .. } => self.ai_disabled += 1,
                _ => {}
            }
            let mut json = serde_json::to_value(command)?;
            json.sort_all_objects();
            self.mix(&serde_json::to_vec(&json)?);
        }
        self.tick += 1;
        self.hashes.insert(self.tick, self.hash);
        Ok(self.hash)
    }
}
