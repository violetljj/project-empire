use empire_contracts::generated::{
    ClientNetMessage, LOCKSTEP_PROTOCOL_VERSION, NetRoomConfigPatch, NetRoomState,
};
use tokio::time::Instant;

use super::{LockstepClient, ReconnectCredential};
use crate::NetError;

impl LockstepClient {
    /// Change only the target of future reconnects. The current connection,
    /// seat credentials, pacing and outstanding turns remain untouched.
    pub fn set_reconnect_endpoint(&mut self, endpoint: String) {
        self.endpoint = endpoint;
    }

    pub fn client_id(&self) -> &str {
        &self.client_id
    }
    pub fn your_seat(&self) -> Option<i32> {
        self.your_seat
    }
    pub fn room(&self) -> Option<&NetRoomState> {
        self.room.as_ref()
    }
    pub fn credential(&self) -> Option<&ReconnectCredential> {
        self.credential.as_ref()
    }
    pub fn last_rtt_ms(&self) -> Option<u32> {
        self.last_rtt_ms
    }

    pub fn connected(&self) -> bool {
        self.relay.is_some() && self.restore_deadline.is_none()
    }

    pub async fn create_room(
        &mut self,
        player_name: String,
        seat_count: i32,
        config: Option<NetRoomConfigPatch>,
    ) -> Result<(), NetError> {
        self.create_room_at(player_name, seat_count, None, config)
            .await
    }

    pub async fn create_room_at(
        &mut self,
        player_name: String,
        seat_count: i32,
        seat_index: Option<i32>,
        config: Option<NetRoomConfigPatch>,
    ) -> Result<(), NetError> {
        self.send(&ClientNetMessage::CreateRoom {
            player_name,
            seat_count,
            seat_index,
            config,
            protocol_version: Some(LOCKSTEP_PROTOCOL_VERSION.into()),
            simulation_build: Some(self.simulation_build.clone()),
        })
        .await
    }

    pub async fn join_room(
        &mut self,
        room_code: String,
        player_name: String,
    ) -> Result<(), NetError> {
        self.join_room_at(room_code, player_name, None).await
    }

    pub async fn join_room_at(
        &mut self,
        room_code: String,
        player_name: String,
        seat_index: Option<i32>,
    ) -> Result<(), NetError> {
        self.send(&ClientNetMessage::JoinRoom {
            room_code,
            player_name,
            seat_index,
            protocol_version: Some(LOCKSTEP_PROTOCOL_VERSION.into()),
            simulation_build: Some(self.simulation_build.clone()),
        })
        .await
    }

    /// Restore a previously saved seat on a fresh connection. The next pumps
    /// replay the authoritative history before live ticks resume.
    pub async fn reclaim(&mut self, credential: ReconnectCredential) -> Result<(), NetError> {
        let request = ClientNetMessage::ReconnectRoom {
            room_code: credential.room_code.clone(),
            reconnect_token: credential.token.clone(),
            protocol_version: Some(LOCKSTEP_PROTOCOL_VERSION.into()),
            simulation_build: Some(self.simulation_build.clone()),
        };
        self.relay()?.begin_reconnect(&request).await?;
        self.credential = Some(credential);
        self.restore_deadline = Some(Instant::now() + self.timeouts.io);
        Ok(())
    }

    pub async fn set_ready(&mut self, ready: bool) -> Result<(), NetError> {
        let seat_index = self
            .your_seat
            .ok_or(NetError::InvalidInput("join a room first"))?;
        self.send(&ClientNetMessage::UpdateSeat {
            seat_index,
            ready: Some(ready),
            civ_id: None,
            team: None,
            occupant: None,
            ai_difficulty: None,
        })
        .await
    }

    pub async fn send_control(&mut self, message: &ClientNetMessage) -> Result<(), NetError> {
        if matches!(message, ClientNetMessage::Chat { text } if text.trim_start().starts_with("@field1"))
            && !self.field_controls()
        {
            // Older relays broadcast all chat. Never put team markers on them.
            return Err(NetError::InvalidInput(
                "relay does not support private signals",
            ));
        }
        if matches!(
            message,
            ClientNetMessage::CreateRoom { .. }
                | ClientNetMessage::JoinRoom { .. }
                | ClientNetMessage::ReconnectRoom { .. }
                | ClientNetMessage::TurnCommands { .. }
                | ClientNetMessage::HashReport { .. }
                | ClientNetMessage::Ping { .. }
        ) {
            return Err(NetError::InvalidInput(
                "use the corresponding lockstep client method",
            ));
        }
        self.send(message).await?;
        if matches!(message, ClientNetMessage::LeaveRoom) {
            self.clear_room();
        }
        Ok(())
    }
}
