use std::time::Duration;

use empire_contracts::generated::{
    ClientNetMessage, NetRoomPhase, NetRoomState, NetSeatState, ServerNetMessage, SimCommand,
};
use tokio::time::{Instant, sleep_until};

use crate::{
    NetError, TurnSink,
    relay::{Packet, Relay},
    turns::TurnWindow,
};

const RETRY_DELAYS: [u64; 5] = [1, 2, 4, 8, 12];
#[cfg(test)]
mod input_tests;
mod lobby;

#[derive(Clone, Copy, Debug)]
pub struct ClientTimeouts {
    pub connect: Duration,
    pub io: Duration,
    pub heartbeat: Duration,
    pub receive_idle: Duration,
}

impl Default for ClientTimeouts {
    fn default() -> Self {
        Self {
            connect: Duration::from_secs(8),
            io: Duration::from_secs(8),
            heartbeat: Duration::from_secs(3),
            receive_idle: Duration::from_secs(12),
        }
    }
}

#[derive(Clone)]
pub struct ReconnectCredential {
    pub room_code: String,
    pub token: String,
}

pub enum ClientEvent {
    /// Includes lobby updates, committed turns, match controls and desync diagnostics.
    Message(Box<ServerNetMessage>),
    ReconnectScheduled {
        attempt: usize,
        delay: Duration,
        cause: NetError,
    },
}

/// Pump on the networking thread's Tokio runtime. The application owns that
/// thread and can pass input and events across a channel at its UI boundary.
pub struct LockstepClient {
    endpoint: String,
    simulation_build: String,
    timeouts: ClientTimeouts,
    relay: Option<Relay>,
    client_id: String,
    your_seat: Option<i32>,
    room: Option<NetRoomState>,
    credential: Option<ReconnectCredential>,
    window: Option<TurnWindow>,
    last_packet: Instant,
    connected_at: Instant,
    next_ping: Instant,
    last_rtt_ms: Option<u32>,
    restore_deadline: Option<Instant>,
    retry_at: Option<Instant>,
    retry_count: usize,
}

impl LockstepClient {
    /// `simulation_build` is the simulator compatibility ID used by the relay.
    pub async fn connect(
        endpoint: impl Into<String>,
        simulation_build: impl Into<String>,
        timeouts: ClientTimeouts,
    ) -> Result<Self, NetError> {
        let endpoint = endpoint.into();
        let simulation_build = simulation_build.into();
        if simulation_build.is_empty() || simulation_build.len() > 128 {
            return Err(NetError::InvalidInput(
                "simulation build ID must contain 1–128 bytes",
            ));
        }
        if timeouts.connect.is_zero()
            || timeouts.io.is_zero()
            || timeouts.heartbeat.is_zero()
            || timeouts.receive_idle <= timeouts.heartbeat
        {
            return Err(NetError::InvalidInput("invalid client timeouts"));
        }
        let (relay, client_id) = Relay::open(&endpoint, timeouts.connect, timeouts.io).await?;
        let now = Instant::now();
        Ok(Self {
            endpoint,
            simulation_build,
            timeouts,
            relay: Some(relay),
            client_id,
            your_seat: None,
            room: None,
            credential: None,
            window: None,
            last_packet: now,
            connected_at: now,
            next_ping: now,
            last_rtt_ms: None,
            restore_deadline: None,
            retry_at: None,
            retry_count: 0,
        })
    }

    pub fn queue_command(&mut self, command: SimCommand) -> Result<(), NetError> {
        self.queue_tracked(command).map(|_| ())
    }

    /// Return the submission slot, not an acknowledgement. A command counts
    /// as synchronized only when this author's entry is in a committed bundle.
    pub fn queue_tracked(&mut self, command: SimCommand) -> Result<u32, NetError> {
        if matches!(command, SimCommand::Resign { .. }) && !self.can_resign() {
            return Err(NetError::InvalidInput("seat cannot resign on this relay"));
        }
        if self.relay.is_none() || self.restore_deadline.is_some() {
            return Err(NetError::InvalidInput(
                "local seat is disconnected or restoring",
            ));
        }
        let window = self
            .window
            .as_mut()
            .ok_or(NetError::InvalidInput("no active lockstep game"))?;
        window.queue(command)?;
        Ok(window.next_submission())
    }

    pub fn field_controls(&self) -> bool {
        self.relay
            .as_ref()
            .is_some_and(|relay| relay.field_revision > 0)
    }

    /// A deputy keeps issuing ordinary commands when the primary drops.
    /// Neither temporary control nor room ownership grants the right to
    /// concede a country. Reconnect restores the original issuing identity.
    pub fn can_resign(&self) -> bool {
        self.connected()
            && self
                .window
                .as_ref()
                .is_some_and(|window| window.primary(&self.client_id))
    }

    fn resignation_enabled(&self) -> bool {
        self.relay
            .as_ref()
            .is_some_and(|relay| permits_resignation(relay.field_revision, &self.simulation_build))
    }

    pub async fn finish_match(&mut self) -> Result<(), NetError> {
        self.relay()?.match_finished().await?;
        self.window = None;
        Ok(())
    }

    pub async fn close(&mut self) {
        if let Some(mut relay) = self.relay.take() {
            relay.close().await;
        }
        self.clear_room();
    }

    /// Handle one relay event and service due sends. `wait` caps idle waiting;
    /// a reconnect handshake or turn application may require additional time.
    /// Keep this future running to completion so a send and its turn stay atomic.
    pub async fn pump<S: TurnSink>(
        &mut self,
        sink: &mut S,
        wait: Duration,
    ) -> Result<Option<ClientEvent>, NetError> {
        self.pump_until(sink, Instant::now() + wait).await
    }

    /// Like `pump`, but give an input loop control back when a pending
    /// submission becomes due during the wait. Drain the inbox and pump
    /// again immediately: a submission already due on entry is sent as usual.
    pub async fn pump_for_input<S: TurnSink>(
        &mut self,
        sink: &mut S,
        wait: Duration,
    ) -> Result<Option<ClientEvent>, NetError> {
        let now = Instant::now();
        let mut end = now + wait;
        if self.restore_deadline.is_none()
            && let Some(due) = self.window.as_ref().and_then(TurnWindow::submission_due)
            && due > now
        {
            // Reuse the exact receive deadline. A relative delay recomputed
            // inside poll could put the seal just ahead of the inbox again.
            end = end.min(due);
        }
        self.pump_until(sink, end).await
    }

    async fn pump_until<S: TurnSink>(
        &mut self,
        sink: &mut S,
        end: Instant,
    ) -> Result<Option<ClientEvent>, NetError> {
        match self.poll(sink, end).await {
            Err(error) => self.on_link_error(error).map(Some),
            result => result,
        }
    }

    async fn poll<S: TurnSink>(
        &mut self,
        sink: &mut S,
        end: Instant,
    ) -> Result<Option<ClientEvent>, NetError> {
        if let Some(retry_at) = self.retry_at {
            sleep_until(retry_at.min(end)).await;
            if Instant::now() < retry_at {
                return Ok(None);
            }
            self.retry_at = None;
            let (relay, client_id) =
                Relay::open(&self.endpoint, self.timeouts.connect, self.timeouts.io).await?;
            self.relay = Some(relay);
            self.client_id = client_id;
            self.connected_at = Instant::now();
            self.last_packet = self.connected_at;
            self.next_ping = self.connected_at;
            self.last_rtt_ms = None;
            let credential = self
                .credential
                .clone()
                .ok_or(NetError::Protocol("missing reconnect credential"))?;
            self.reclaim(credential).await?;
        }

        loop {
            let now = Instant::now();
            if self
                .restore_deadline
                .is_some_and(|deadline| now >= deadline)
            {
                return Err(NetError::Timeout("reconnect snapshot"));
            }
            // Outbound clocks do not depend on receive() becoming idle.
            if now >= self.next_ping {
                self.send(&ClientNetMessage::Ping {
                    sent_at: self.stamp(now),
                    rtt_ms: self.last_rtt_ms.map(|ms| ms as i32),
                })
                .await?;
                self.next_ping = now + self.timeouts.heartbeat;
            }
            if self.restore_deadline.is_none()
                && let Some(submission) = self
                    .window
                    .as_mut()
                    .and_then(|window| window.take_submission(now))
            {
                self.send(&submission).await?;
            }
            let idle_deadline = self.last_packet + self.timeouts.receive_idle;
            let mut deadline = end.min(idle_deadline).min(self.next_ping);
            if let Some(restore_deadline) = self.restore_deadline {
                deadline = deadline.min(restore_deadline);
            } else if let Some(due) = self.window.as_ref().and_then(TurnWindow::submission_due) {
                deadline = deadline.min(due);
            }
            if let Some(packet) = self.relay()?.receive(deadline).await? {
                self.last_packet = Instant::now();
                return self
                    .handle(packet, sink)
                    .await
                    .map(|event| event.map(|message| ClientEvent::Message(Box::new(message))));
            }

            let now = Instant::now();
            if now >= idle_deadline {
                return Err(NetError::Timeout("relay heartbeat"));
            }
            if now >= end {
                return Ok(None);
            }
        }
    }

    async fn handle<S: TurnSink>(
        &mut self,
        packet: Packet,
        sink: &mut S,
    ) -> Result<Option<ServerNetMessage>, NetError> {
        let Packet {
            message,
            system_prefixes,
            ..
        } = packet;
        match &message {
            ServerNetMessage::RoomState {
                room,
                your_seat_index,
                reconnect_token,
                your_client_id,
            } => {
                self.update_room(
                    room,
                    *your_seat_index,
                    reconnect_token.as_deref(),
                    your_client_id.as_deref(),
                )?;
            }
            ServerNetMessage::MatchStarted {
                room,
                initial_seats,
                your_seat_index,
                reconnect_token,
                your_client_id,
            } => {
                self.update_room(
                    room,
                    *your_seat_index,
                    reconnect_token.as_deref(),
                    your_client_id.as_deref(),
                )?;
                let seats = initial_seats.as_deref().unwrap_or(&room.seats);
                let window = self.new_window(room, seats, *your_seat_index)?;
                sink.reset(room, seats, *your_seat_index)
                    .map_err(|error| NetError::Sink(Box::new(error)))?;
                self.window = Some(window);
            }
            ServerNetMessage::ReconnectSnapshot {
                room,
                initial_seats,
                your_seat_index,
                reconnect_token,
                bundles,
                current_turn,
                your_client_id,
            } => {
                if bundles.len() != *current_turn as usize {
                    return Err(NetError::Protocol(
                        "reconnect snapshot does not cover the current turn",
                    ));
                }
                let seat = *your_seat_index;
                let mut window = self.new_window(room, initial_seats, seat)?;
                let history = window.history(bundles, &system_prefixes)?;
                debug_assert_eq!(window.next_turn(), *current_turn);
                // A fresh reclaim never inherits an unrelated sink. Check the
                // previous credential *before* update_room replaces it.
                let retained = if self.same_retry(room, seat, reconnect_token)
                    && let Some(author) = your_client_id.as_deref()
                {
                    sink.reusable_prefix(room, initial_seats, seat, author, bundles)
                } else {
                    0
                };
                self.update_room(room, seat, Some(reconnect_token), your_client_id.as_deref())?;
                if retained == 0 {
                    sink.reset(room, initial_seats, seat)
                        .map_err(|error| NetError::Sink(Box::new(error)))?;
                }
                history.replay(retained, sink)?;
                self.relay()?.opening_ready().await?;
                let now = Instant::now();
                window.reset_pacing(now);
                self.last_packet = now;
                self.next_ping = now;
                self.window = Some(window);
                self.restore_deadline = None;
                self.retry_count = 0;
            }
            ServerNetMessage::TurnBundle { bundle } => {
                if self.restore_deadline.is_some() {
                    return Ok(None);
                }
                let Some(window) = self.window.as_mut() else {
                    return Ok(None);
                };
                let system_prefix = system_prefixes.first().copied().unwrap_or(0);
                let received = Instant::now();
                let Some(reports) = window.apply(bundle, system_prefix, sink, true)? else {
                    return Ok(None);
                };
                window.observe_release(received, self.last_rtt_ms);
                for report in reports {
                    self.send(&report).await?;
                }
            }
            ServerNetMessage::MatchControl {
                paused,
                speed,
                pause_reason,
                pause_remaining_ms,
            } => {
                if let Some(window) = self.window.as_mut() {
                    window.control(*paused, *speed, Instant::now())?;
                }
                if let Some(room) = self.room.as_mut() {
                    room.paused = Some(*paused);
                    room.speed = Some(*speed);
                    room.pause_reason = *pause_reason;
                    room.pause_remaining_ms = *pause_remaining_ms;
                }
            }
            ServerNetMessage::Pong { sent_at } => {
                let elapsed = (self.stamp(Instant::now()) - sent_at).round();
                // A quick-start lobby need not wait a full heartbeat to learn the
                // remote seat's first RTT. Following reports use normal cadence.
                if self.last_rtt_ms.is_none() && self.simulation_build.starts_with("desktop-v1-") {
                    self.next_ping = Instant::now();
                }
                self.last_rtt_ms = Some(elapsed.clamp(0.0, 60_000.0) as u32);
            }
            ServerNetMessage::Error { code, .. } if code == "turn_timeout" => {
                return Err(NetError::Timeout("local turn"));
            }
            ServerNetMessage::Error { code, message }
                if self.restore_deadline.is_some()
                    || matches!(
                        code.as_str(),
                        "version_mismatch"
                            | "content_mismatch"
                            | "simulation_mismatch"
                            | "owner_left"
                    ) =>
            {
                return Err(NetError::Rejected {
                    code: code.clone(),
                    message: message.clone(),
                });
            }
            ServerNetMessage::Kicked { reason } => {
                self.clear_room();
                return Err(NetError::Rejected {
                    code: "kicked".into(),
                    message: reason.clone(),
                });
            }
            _ => {}
        }
        Ok(Some(message))
    }

    fn same_retry(&self, room: &NetRoomState, seat: i32, token: &str) -> bool {
        self.retry_count > 0
            && self.restore_deadline.is_some()
            && self.window.is_none()
            && self.your_seat == Some(seat)
            && room.phase == NetRoomPhase::Playing
            && self.credential.as_ref().is_some_and(|previous| {
                previous.room_code == room.room_code && previous.token == token
            })
    }

    fn new_window(
        &self,
        room: &NetRoomState,
        initial: &[NetSeatState],
        seat: i32,
    ) -> Result<TurnWindow, NetError> {
        TurnWindow::new(
            room,
            initial,
            seat,
            self.simulation_build.starts_with("desktop-v1-") || room.config.allow_co_rule,
            self.resignation_enabled(),
            Instant::now(),
        )
    }

    fn update_room(
        &mut self,
        room: &NetRoomState,
        seat: i32,
        token: Option<&str>,
        client_id: Option<&str>,
    ) -> Result<(), NetError> {
        if !matches!(room.phase, NetRoomPhase::Playing) {
            self.window = None;
            self.restore_deadline = None;
        } else if let Some(window) = self.window.as_mut() {
            if room.config.adaptive_sync
                && self.simulation_build.starts_with("desktop-v1-")
                && let Some(depth) = room.pipeline_depth
            {
                window.widen(depth)?;
            }
            window.control(
                room.paused.unwrap_or(false),
                room.speed.unwrap_or(1.0),
                Instant::now(),
            )?;
        }
        self.your_seat = (seat >= 0).then_some(seat);
        if let Some(client_id) = client_id {
            client_id.clone_into(&mut self.client_id);
        }
        if let Some(token) =
            token.filter(|_| seat >= 0 && !matches!(room.phase, NetRoomPhase::Ended))
        {
            self.credential = Some(ReconnectCredential {
                room_code: room.room_code.clone(),
                token: token.into(),
            });
        } else if seat < 0
            || matches!(room.phase, NetRoomPhase::Ended)
            || self
                .credential
                .as_ref()
                .is_some_and(|credential| credential.room_code != room.room_code)
        {
            self.credential = None;
        }
        self.room = Some(room.clone());
        Ok(())
    }

    fn on_link_error(&mut self, error: NetError) -> Result<ClientEvent, NetError> {
        self.relay = None;
        let had_window = self.window.take().is_some();
        let may_restore = self.credential.is_some()
            && (had_window || self.restore_deadline.is_some() || self.retry_count > 0);
        let transient = matches!(
            error,
            NetError::WebSocket(_)
                | NetError::Closed
                | NetError::Timeout(_)
                | NetError::TurnGap { .. }
        );
        if !may_restore || !transient {
            self.clear_room();
            return Err(error);
        }
        let Some(delay) = RETRY_DELAYS
            .get(self.retry_count)
            .map(|secs| Duration::from_secs(*secs))
        else {
            self.clear_room();
            return Err(error);
        };
        self.retry_count += 1;
        self.retry_at = Some(Instant::now() + delay);
        Ok(ClientEvent::ReconnectScheduled {
            attempt: self.retry_count,
            delay,
            cause: error,
        })
    }

    fn clear_room(&mut self) {
        self.room = None;
        self.your_seat = None;
        self.window = None;
        self.credential = None;
        self.retry_at = None;
        self.restore_deadline = None;
        self.retry_count = 0;
    }

    fn relay(&mut self) -> Result<&mut Relay, NetError> {
        self.relay.as_mut().ok_or(NetError::Closed)
    }

    async fn send(&mut self, message: &ClientNetMessage) -> Result<(), NetError> {
        self.relay()?.send(message).await
    }

    fn stamp(&self, now: Instant) -> f64 {
        now.saturating_duration_since(self.connected_at)
            .as_secs_f64()
            * 1000.0
    }
}

// field2 relays know resign only in r2 rooms. Never show an irreversible
// action that the far end cannot authorize, even over a newer local bridge.
fn permits_resignation(field: u8, build: &str) -> bool {
    let Some((tag, content)) = build
        .strip_prefix("desktop-v1-desktop-")
        .and_then(|value| value.rsplit_once('-'))
    else {
        return false;
    };
    let Some((version, revision)) = tag.split_once('.') else {
        return false;
    };
    (1..=6).contains(&version.len())
        && version.bytes().all(|c| c.is_ascii_digit())
        && content.len() == 16
        && content
            .bytes()
            .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
        && matches!(
            (field, revision),
            (2..=8, "r2")
                | (3..=8, "r3")
                | (4..=8, "r4")
                | (5..=8, "r5")
                | (6..=8, "r6")
                | (7 | 8, "r7")
                | (8, "r8")
        )
}

#[test]
fn resignation_requires_a_compatible_relay_and_known_rules() {
    let allowed = |field, rule| {
        permits_resignation(
            field,
            &format!("desktop-v1-desktop-26.{rule}-0123456789abcdef"),
        )
    };
    assert!(allowed(2, "r2") && allowed(3, "r2") && allowed(3, "r3"));
    assert!(allowed(4, "r2") && allowed(4, "r3") && allowed(4, "r4"));
    assert!(["r2", "r3", "r4", "r5"].iter().all(|r| allowed(5, r)));
    assert!(["r2", "r3", "r4", "r5", "r6"].iter().all(|r| allowed(6, r)));
    assert!(
        ["r2", "r3", "r4", "r5", "r6", "r7"]
            .iter()
            .all(|r| allowed(7, r))
    );
    assert!(
        ["r2", "r3", "r4", "r5", "r6", "r7", "r8"]
            .iter()
            .all(|r| allowed(8, r))
    );
    for (field, rule) in [
        (1, "r2"),
        (2, "r3"),
        (3, "r1"),
        (3, "r4"),
        (4, "r5"),
        (5, "r05"),
        (5, "r6"),
        (6, "r06"),
        (6, "r7"),
        (7, "r07"),
        (7, "r8"),
        (8, "r08"),
        (8, "r9"),
        (9, "r8"),
        (3, "r1.r3"),
    ] {
        assert!(!allowed(field, rule));
    }
    assert!(!permits_resignation(7, "desktop-v1-desktop-26.r7-corrupt"));
}
