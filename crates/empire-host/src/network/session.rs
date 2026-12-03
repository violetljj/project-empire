use std::{
    io,
    sync::{Arc, mpsc::Receiver},
    time::Duration,
};

use empire_contracts::generated::{ClientNetMessage, ServerNetMessage};
use empire_net::{ClientEvent, LockstepClient};
use tokio::runtime::Runtime;

use crate::{
    SimSpeed,
    battlefield::BattlefieldMap,
    runtime::{HostRuntime, Request, SessionDriver},
};

use super::{LanStatus, SharedLanStatus, simulation::LanSimulation};

pub(super) struct LanSession {
    io: Runtime,
    client: LockstepClient,
    simulation: LanSimulation,
    status: SharedLanStatus,
    finished: bool,
}

impl LanSession {
    pub(super) fn spawn(
        io: Runtime,
        client: LockstepClient,
        mut simulation: LanSimulation,
        status: LanStatus,
    ) -> io::Result<(HostRuntime, BattlefieldMap)> {
        let (initial, mut map) = simulation.opening()?;
        // The renderer centres the opening camera on the first start. This copy is presentation
        // data, so each client can centre its own seat without changing the simulated map order.
        if let Some(index) = map
            .document
            .player_starts
            .iter()
            .position(|start| start.player_index == status.your_seat)
            .filter(|&index| index != 0)
        {
            Arc::make_mut(&mut map.document)
                .player_starts
                .swap(0, index);
        }
        let status = SharedLanStatus::new(status);
        let host = HostRuntime::spawn_session(
            "empire-lan",
            initial,
            Some(status.clone()),
            move |channels| {
                simulation.attach(channels.views, channels.emit);
                Self {
                    io,
                    client,
                    simulation,
                    status,
                    finished: false,
                }
            },
        )?;
        Ok((host, map))
    }

    fn request(&mut self, request: Request) -> bool {
        let host = self
            .client
            .room()
            .is_some_and(|room| room.host_client_id == self.client.client_id());
        let control = match request {
            Request::Command(command) if !self.finished => {
                if let Err(error) = self.client.queue_command(command) {
                    tracing::debug!(%error, "LAN input unavailable");
                }
                None
            }
            Request::Pause(paused) if host => Some(ClientNetMessage::SetMatchPause { paused }),
            Request::TogglePause if host => Some(ClientNetMessage::SetMatchPause {
                paused: !self
                    .client
                    .room()
                    .and_then(|room| room.paused)
                    .unwrap_or(false),
            }),
            Request::Speed(speed) if host => match speed {
                SimSpeed::Normal => Some(ClientNetMessage::SetMatchSpeed { speed: 1.0 }),
                SimSpeed::Double => Some(ClientNetMessage::SetMatchSpeed { speed: 2.0 }),
                _ => None,
            },
            Request::AdjustSpeed(faster) if host => {
                return self.request(Request::Speed(if faster {
                    SimSpeed::Double
                } else {
                    SimSpeed::Normal
                }));
            }
            Request::Replay(reply) => {
                if let Some(replay) = self.simulation.replay() {
                    let _ = reply.send(replay);
                }
                None
            }
            Request::LanReplay(reply) => {
                let _ = reply.send(self.simulation.lan_replay());
                None
            }
            Request::SubscribeViews(sender) => {
                self.simulation.subscribe(sender);
                None
            }
            Request::Shutdown => return false,
            _ => None,
        };
        if self.client.connected()
            && let Some(message) = control
            && let Err(error) = self.io.block_on(self.client.send_control(&message))
        {
            tracing::debug!(%error, "LAN match control unavailable");
        }
        true
    }

    fn update_clock(&mut self) {
        let room = self.client.room();
        let speed = match room.and_then(|room| room.speed) {
            Some(2.0) => SimSpeed::Double,
            _ => SimSpeed::Normal,
        };
        let paused = !self.client.connected()
            || self.simulation.ended()
            || room.and_then(|room| room.paused).unwrap_or(false);
        self.simulation.control(speed, paused);
    }

    fn event(&mut self, event: ClientEvent) {
        match event {
            ClientEvent::ReconnectScheduled { attempt, cause, .. } => {
                tracing::warn!(attempt, %cause, "Reconnecting to LAN match");
                self.status.update(&self.client, Some(cause.to_string()));
                self.update_clock();
            }
            ClientEvent::Message(message) => match *message {
                ServerNetMessage::ReconnectSnapshot { .. } => {
                    self.finished = false;
                    self.status.update(&self.client, None);
                    self.update_clock();
                    self.simulation.caught_up();
                }
                ServerNetMessage::RoomState { .. } | ServerNetMessage::MatchControl { .. } => {
                    self.status.update(&self.client, None);
                    self.update_clock();
                }
                ServerNetMessage::DesyncDetected { tick, hashes } => {
                    tracing::error!(tick, ?hashes, "LAN simulation diverged");
                    self.status
                        .update(&self.client, Some(format!("第 {tick} 刻联机校验不一致")));
                }
                ServerNetMessage::Error { code, message } => {
                    tracing::warn!(%code, %message, "Relay rejected LAN request")
                }
                _ => {}
            },
        }
    }
}

impl SessionDriver for LanSession {
    fn run(mut self, inbox: Receiver<Request>) {
        'session: loop {
            while let Ok(request) = inbox.try_recv() {
                if !self.request(request) {
                    break 'session;
                }
            }
            let result = self.io.block_on(
                self.client
                    .pump(&mut self.simulation, Duration::from_millis(15)),
            );
            match result {
                Ok(Some(event)) => self.event(event),
                Ok(None) => {}
                Err(error) => {
                    tracing::error!(%error, "LAN session disconnected");
                    self.status.update(&self.client, Some(error.to_string()));
                    self.update_clock();
                    // Keep the last view and the replay available after the transport gives up.
                    while let Ok(request) = inbox.recv() {
                        if !self.request(request) {
                            break;
                        }
                    }
                    break;
                }
            }
            if !self.finished && self.simulation.ended() && self.client.connected() {
                self.update_clock();
                match self.io.block_on(self.client.finish_match()) {
                    Ok(()) => self.finished = true,
                    Err(error) => tracing::debug!(%error, "LAN finish acknowledgement failed"),
                }
            }
        }
        self.io.block_on(self.client.close());
    }
}
