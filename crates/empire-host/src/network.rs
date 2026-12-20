//! Native LAN lobby and relay-driven simulation sessions.

mod opening;
mod session;
mod simulation;
#[cfg(test)]
mod tests;

use std::{
    hash::{DefaultHasher, Hash, Hasher},
    io,
    sync::{Arc, PoisonError, RwLock},
    time::Duration,
};

pub use empire_contracts::generated::NetRoomConfigPatch;
use empire_contracts::generated::{
    ClientNetMessage, CoRuleHud, CoRuleMember, DESKTOP_REPLAY_SIMULATION_VERSION,
    LockstepTurnBundle, NetRoomPhase, NetRoomState, ReplayDocument, ServerNetMessage,
};
use empire_net::{ClientEvent, ClientTimeouts, LockstepClient};
use tokio::runtime::{Builder, Runtime};

use crate::{battlefield::BattlefieldMap, runtime::HostRuntime, skeleton_match::PACKAGED_CATALOG};
use session::LanSession;
use simulation::LanSimulation;

/// Set explicitly for guests using a negotiated public route. A plain WebSocket
/// alone cannot tell us whether it is a direct connection or a relay.
#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
enum GuestRoute {
    Direct,
    Relay,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LanStatus {
    pub room: NetRoomState,
    pub you: String,
    pub your_seat: i32,
    pub connected: bool,
    pub issue: Option<String>,
    #[serde(skip)]
    pub live: session::LiveStatus,
}

impl LanStatus {
    fn from_client(client: &LockstepClient) -> Option<Self> {
        Some(Self {
            room: client.room()?.clone(),
            you: client.client_id().into(),
            your_seat: client.your_seat()?,
            connected: client.connected(),
            issue: None,
            live: session::LiveStatus::default(),
        })
    }

    pub fn co_rule(&self) -> Option<CoRuleHud> {
        if self.room.phase == NetRoomPhase::Lobby {
            return None;
        }
        let seat = self
            .room
            .seats
            .iter()
            .find(|seat| seat.seat_index == self.your_seat)?;
        let members = seat.co_ruler_members.as_ref().map_or_else(
            || {
                vec![CoRuleMember {
                    client_id: self.you.clone(),
                    name: seat.name.clone(),
                    online: self.connected,
                }]
            },
            |members| {
                members
                    .iter()
                    .map(|member| CoRuleMember {
                        client_id: member.client_id.clone(),
                        name: member.name.clone(),
                        online: member.online && (member.client_id != self.you || self.connected),
                    })
                    .collect()
            },
        );
        Some(CoRuleHud {
            members,
            you: self.you.clone(),
        })
    }
}

#[derive(Clone)]
pub(super) struct SharedLanStatus(Arc<RwLock<LanStatus>>);

impl SharedLanStatus {
    fn new(status: LanStatus) -> Self {
        Self(Arc::new(RwLock::new(status)))
    }

    pub(super) fn snapshot(&self) -> LanStatus {
        self.0
            .read()
            .unwrap_or_else(PoisonError::into_inner)
            .clone()
    }

    fn update(&self, client: &LockstepClient, apply: impl FnOnce(&mut session::LiveStatus)) {
        let mut status = self.0.write().unwrap_or_else(PoisonError::into_inner);
        if let Some(mut next) = LanStatus::from_client(client) {
            next.live = std::mem::take(&mut status.live);
            apply(&mut next.live);
            *status = next;
        } else {
            status.connected = false;
        }
    }
}

/// The normal replay format with the authoritative LAN turn tape attached.
#[derive(Debug, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LanReplay {
    #[serde(flatten)]
    pub replay: ReplayDocument,
    pub lockstep_turns: Vec<LockstepTurnBundle>,
    /// State at the end of each entry in `lockstep_turns`, including replayed history.
    pub turn_hashes: Vec<u32>,
}

impl LanReplay {
    pub fn orders_by_client(&self) -> std::collections::BTreeMap<&str, usize> {
        let mut counts = std::collections::BTreeMap::new();
        for command in self.lockstep_turns.iter().flat_map(|turn| &turn.commands) {
            if let Some(author) = command.client_id.as_deref() {
                *counts.entry(author).or_default() += 1;
            }
        }
        counts
    }
}

pub enum LobbyUpdate {
    Idle,
    Changed,
    Started,
    Rejected(String),
}

/// Runs on the picker until the relay starts the match. The same socket and Tokio runtime
/// then move into the host thread, along with the prepared opening.
pub struct LanLobby {
    io: Runtime,
    client: LockstepClient,
    simulation: LanSimulation,
    route: Option<GuestRoute>,
}

impl LanLobby {
    pub fn connect(endpoint: String, registry: &'static [u8]) -> io::Result<Self> {
        let io = Builder::new_current_thread().enable_all().build()?;
        let mut content = DefaultHasher::new();
        registry.hash(&mut content);
        PACKAGED_CATALOG.hash(&mut content);
        include_bytes!("../../../packages/data/src/packs/desktop/content.json").hash(&mut content);
        let build = format!(
            "desktop-v1-{}-{:016x}",
            DESKTOP_REPLAY_SIMULATION_VERSION,
            content.finish()
        );
        let client = io
            .block_on(LockstepClient::connect(
                endpoint,
                build,
                ClientTimeouts::default(),
            ))
            .map_err(io::Error::other)?;
        Ok(Self {
            io,
            client,
            simulation: LanSimulation::new(registry),
            route: None,
        })
    }

    /// The guest already has an open direct socket. A dropped socket must
    /// reclaim this same seat via the original public forwarder, not redial
    /// the ephemeral local tunnel. The URL stays inside the transport.
    pub fn prefer_direct(&mut self, fallback: String) {
        self.client.set_reconnect_endpoint(fallback);
        self.route = Some(GuestRoute::Direct);
    }

    pub fn mark_relay(&mut self) {
        self.route = Some(GuestRoute::Relay);
    }

    pub fn create(
        &mut self,
        name: String,
        seats: i32,
        seat: i32,
        config: NetRoomConfigPatch,
    ) -> io::Result<()> {
        self.io
            .block_on(
                self.client
                    .create_room_at(name, seats, Some(seat), Some(config)),
            )
            .map_err(io::Error::other)
    }

    /// With no explicit seat let the relay choose from the current roster atomically.
    pub fn join(
        &mut self,
        room: String,
        name: String,
        seat: impl Into<Option<i32>>,
    ) -> io::Result<()> {
        self.io
            .block_on(self.client.join_room_at(room, name, seat.into()))
            .map_err(io::Error::other)
    }

    /// Edits are requests, not local mutations. The authoritative room state arrives via poll.
    pub fn edit(&mut self, change: ClientNetMessage) -> io::Result<()> {
        if !matches!(
            change,
            ClientNetMessage::UpdateSeat { ready: None, .. }
                | ClientNetMessage::UpdateRoomConfig { .. }
        ) {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "expected a lobby seat or rules change",
            ));
        }
        self.io
            .block_on(self.client.send_control(&change))
            .map_err(io::Error::other)
    }

    pub fn set_ready(&mut self, ready: bool) -> io::Result<()> {
        self.io
            .block_on(self.client.set_ready(ready))
            .map_err(io::Error::other)
    }

    pub fn start(&mut self) -> io::Result<()> {
        self.io
            .block_on(self.client.send_control(&ClientNetMessage::StartMatch))
            .map_err(io::Error::other)
    }

    pub fn status(&self) -> Option<LanStatus> {
        let mut status = LanStatus::from_client(&self.client)?;
        status.live.route = self.route;
        Some(status)
    }

    pub fn poll(&mut self, wait: Duration) -> io::Result<LobbyUpdate> {
        match self
            .io
            .block_on(self.client.pump(&mut self.simulation, wait))
            .map_err(io::Error::other)?
        {
            Some(ClientEvent::Message(message)) => match *message {
                ServerNetMessage::MatchStarted { .. } => Ok(LobbyUpdate::Started),
                ServerNetMessage::RoomState { .. } => Ok(LobbyUpdate::Changed),
                ServerNetMessage::Error { message, .. } => Ok(LobbyUpdate::Rejected(message)),
                _ => Ok(LobbyUpdate::Idle),
            },
            _ => Ok(LobbyUpdate::Idle),
        }
    }

    pub fn launch(self) -> io::Result<(HostRuntime, BattlefieldMap)> {
        let status = self
            .status()
            .filter(|status| status.room.phase == NetRoomPhase::Playing)
            .ok_or_else(|| io::Error::other("waiting for the relay to start the match"))?;
        LanSession::spawn(self.io, self.client, self.simulation, status)
    }
}
