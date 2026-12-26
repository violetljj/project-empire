use std::{
    collections::VecDeque,
    io,
    sync::{Arc, PoisonError, mpsc::Receiver},
    time::{Duration, Instant},
};

use empire_contracts::generated::{ClientNetMessage, LockstepTurnBundle, ServerNetMessage};
use empire_net::{ClientEvent, LockstepClient, NetError};
use tokio::runtime::Runtime;

use crate::{
    SimSpeed,
    battlefield::BattlefieldMap,
    runtime::{HostRuntime, Request, SessionDriver},
};

use super::{
    GuestRoute, LanStatus, SharedLanStatus, receipts::Delivery, signals::TeamChannel,
    simulation::LanSimulation,
};

/// Presentation only. Never include reconnect tokens, transport errors or
/// commands from another empire in the WebView message.
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LiveStatus {
    pub(super) local_owner: bool,
    pub(super) field_controls: bool,
    pub(super) can_resign: bool,
    pub(super) team: TeamChannel,
    pub(super) delivery: Delivery,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(super) route: Option<GuestRoute>,
    rtt_ms: Option<u32>,
    retry: Option<usize>,
    replay: Option<[u32; 2]>,
    failure: Option<&'static str>,
    desync_tick: Option<u32>,
    #[cfg(test)]
    #[serde(skip)]
    pub(super) restored_turns: Vec<[u32; 2]>,
    orders: VecDeque<SharedOrder>,
    #[serde(skip)]
    until: Option<Instant>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize)]
struct SharedOrder {
    tick: u32,
    by: String,
    kind: &'static str,
    count: u32,
}

impl LiveStatus {
    pub(super) fn has_desynced(&self) -> bool {
        self.desync_tick.is_some()
    }

    fn resumed(&mut self, pause_ms: Option<i32>) {
        // The relay snapshot and replay are complete. This is the first
        // point at which a fallback can be reported as actually connected.
        if self.route == Some(GuestRoute::Direct) {
            self.route = Some(GuestRoute::Relay);
        }
        self.retry = None;
        self.replay = None;
        self.orders.clear();
        self.until = deadline(pause_ms);
    }

    pub fn remaining_seconds(&self) -> Option<u64> {
        self.until.map(|until| {
            let remaining = until.saturating_duration_since(Instant::now());
            remaining.as_secs() + u64::from(remaining.subsec_nanos() != 0)
        })
    }

    fn record(&mut self, seat: i32, bundle: &LockstepTurnBundle) {
        for entry in &bundle.commands {
            let Some(id) = &entry.client_id else { continue };
            if entry.command.player_id() != seat {
                continue;
            }
            let kind = entry.command.wire_type();
            if let Some(last) = self.orders.back_mut()
                && last.tick == bundle.start_tick
                && &last.by == id
                && last.kind == kind
            {
                last.count += 1;
                continue;
            }
            if self.orders.len() == 6 {
                self.orders.pop_front();
            }
            self.orders.push_back(SharedOrder {
                tick: bundle.start_tick,
                by: id.clone(),
                kind,
                count: 1,
            });
        }
    }
}

impl SharedLanStatus {
    pub(crate) fn can_resign(&self, seat: i32) -> bool {
        let status = self.0.read().unwrap_or_else(PoisonError::into_inner);
        status.connected && status.live.can_resign && status.your_seat == seat
    }

    pub(crate) fn online(&self) -> bool {
        self.0
            .read()
            .unwrap_or_else(PoisonError::into_inner)
            .connected
    }

    pub(super) fn change(&self, update: impl FnOnce(&mut LanStatus)) {
        let mut status = self.0.write().unwrap_or_else(PoisonError::into_inner);
        update(&mut status);
        self.changed();
    }

    pub(crate) fn painted(&self, confirmed: u64) {
        self.change(|state| state.live.delivery.painted(confirmed));
    }

    fn applied(&self, bundle: &LockstepTurnBundle) {
        let now = Instant::now();
        let mut status = self.0.write().unwrap_or_else(PoisonError::into_inner);
        let shared = !bundle.commands.is_empty() && status.room.config.allow_co_rule;
        let long_gap = status.live.delivery.applied(now);
        if shared {
            let seat = status.your_seat;
            status.live.record(seat, bundle);
        }
        if long_gap || shared {
            self.changed();
        }
    }

    pub(super) fn progress(&self, completed: u32, total: Option<u32>) {
        self.change(|status| {
            if let Some(target) = total {
                status.live.replay = Some([completed, target]);
                #[cfg(test)]
                if status.live.restored_turns.len() < 8 {
                    status.live.restored_turns.push([completed, target]);
                }
            } else if let Some([done, _]) = &mut status.live.replay {
                *done = completed;
            }
        });
    }
}

fn disconnect_message(error: &NetError) -> &'static str {
    match error {
        NetError::Rejected { code, .. } if code == "match_ended" => "对局已经结束",
        NetError::Rejected { code, .. } if code == "room_not_found" => "房间已关闭",
        NetError::Rejected { code, .. } if code == "invalid_token" => "该席位已释放",
        NetError::Rejected { code, .. } if code == "owner_left" => {
            "开房者已离开，本局结束，无法重连"
        }
        NetError::Rejected { code, .. } if code == "kicked" => "席位权限已收回",
        NetError::Rejected { code, .. } => {
            super::LanLobby::rejection_code(code).unwrap_or("中继拒绝重连")
        }
        NetError::Protocol(_) | NetError::Json(_) | NetError::Sink(_) => "无法恢复对局数据",
        _ => "无法重新连接中继",
    }
}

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
                simulation.attach(channels.views, channels.emit, status.clone());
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
            Request::Command(command, issued) if !self.finished => {
                if self.simulation.receipts.redundant(&command) {
                    self.status.change(|s| s.live.delivery.merged += 1);
                } else if let Ok(turn) = self.client.queue_tracked(command.clone()) {
                    self.simulation.receipts.enqueue(
                        turn,
                        command,
                        issued.unwrap_or_else(Instant::now),
                        &self.status,
                    );
                } else {
                    self.status.change(|s| s.live.delivery.expired += 1);
                }
                None
            }
            Request::TeamSignal(signal) if !self.finished && self.client.field_controls() => {
                self.status.change(|status| status.live.team.error = None);
                self.client.room().and_then(|room| signal.message(room))
            }
            Request::EndCoRule if !self.finished && self.client.field_controls() => {
                self.status.change(|status| status.live.team.error = None);
                self.client
                    .your_seat()
                    .map(|seat_index| ClientNetMessage::KickSeat { seat_index })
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
            Request::Shutdown => {
                if self.client.connected()
                    && !self.finished
                    && !self.status.snapshot().live.local_owner
                {
                    let _ = self
                        .io
                        .block_on(self.client.send_control(&ClientNetMessage::LeaveRoom));
                }
                return false;
            }
            _ => None,
        };
        if self.client.connected()
            && let Some(message) = control
            && let Err(error) = self.io.block_on(self.client.send_control(&message))
        {
            tracing::debug!(
                reason = disconnect_message(&error),
                "LAN match control unavailable"
            );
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
            ClientEvent::ReconnectScheduled {
                attempt,
                delay,
                cause: _,
            } => {
                tracing::warn!(attempt, "Reconnecting to LAN match");
                self.status.change(|status| {
                    // Keep the established seat and identity while a new socket
                    // still has its temporary pre-reclaim client ID.
                    status.connected = false;
                    status.issue = Some("连接中断，正在重连".into());
                    status.live.retry = Some(attempt);
                    status.live.until = Some(Instant::now() + delay);
                    status.live.rtt_ms = None;
                    status.live.can_resign = false;
                    status.live.replay = None;
                });
                self.update_clock();
            }
            ClientEvent::Message(message) => match *message {
                ServerNetMessage::ReconnectSnapshot { room, .. } => {
                    self.finished = false;
                    let controls = self.client.field_controls();
                    self.simulation.receipts.clear(&self.status, controls);
                    self.status.update(&self.client, |live| {
                        live.field_controls = controls;
                        live.resumed(room.pause_remaining_ms);
                    });
                    self.update_clock();
                    self.simulation.caught_up();
                }
                ServerNetMessage::RoomState { .. } => {
                    self.status.update(&self.client, |_| {});
                    self.update_clock();
                }
                ServerNetMessage::MatchControl {
                    pause_remaining_ms, ..
                } => {
                    // Repeated roster/latency updates can carry an old remaining
                    // time; only a new match control starts a new deadline.
                    self.status.update(&self.client, |live| {
                        live.until = deadline(pause_remaining_ms)
                    });
                    self.update_clock();
                }
                ServerNetMessage::Pong { .. } => {
                    let rtt = self.client.last_rtt_ms();
                    self.status.change(|status| {
                        status.live.rtt_ms = rtt;
                        status.live.delivery.heartbeat(rtt);
                    });
                }
                // A replayed snapshot is one separate event, not a sequence
                // of live turns. LockstepClient filters duplicates first.
                ServerNetMessage::TurnBundle { bundle } => self.status.applied(&bundle),
                ServerNetMessage::DesyncDetected { tick, hashes } => {
                    tracing::error!(tick, ?hashes, "LAN simulation diverged");
                    self.status.change(|status| {
                        status.issue = Some(format!("第 {tick} 刻联机校验不一致"));
                        status.live.desync_tick.get_or_insert(tick);
                    });
                }
                ServerNetMessage::Chat {
                    seat_index, text, ..
                } => {
                    self.status.change(|status| {
                        status.receive_marker(seat_index, &text, self.simulation.tick());
                    });
                }
                ServerNetMessage::Error { code, .. } => {
                    self.status.change(|s| {
                        s.live.team.error = Some(match code.as_str() {
                            "CHAT_RATE_LIMIT" => "信号过密，请稍后再发",
                            "signal_alone" => "没有可接收的在线队友",
                            "signal_invalid" | "signal_unavailable" => "当前无法发送队内信号",
                            "forbidden" => "没有执行这项操作的权限",
                            "duplicate_turn" | "wrong_turn" => "回合已提交或过期，请核对指令",
                            _ => "中继未接受请求",
                        })
                    });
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
                    .pump_for_input(&mut self.simulation, Duration::from_millis(15)),
            );
            match result {
                Ok(Some(event)) => self.event(event),
                Ok(None) => {}
                Err(error) => {
                    tracing::error!(
                        reason = disconnect_message(&error),
                        "LAN session disconnected"
                    );
                    self.simulation.receipts.clear(&self.status, false);
                    self.status.change(|status| {
                        status.connected = false;
                        status.issue = Some(disconnect_message(&error).into());
                        status.live.failure = Some(disconnect_message(&error));
                        status.live.retry = None;
                        status.live.replay = None;
                        status.live.until = None;
                        status.live.rtt_ms = None;
                    });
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
                self.simulation.receipts.clear(&self.status, true);
                match self.io.block_on(self.client.finish_match()) {
                    Ok(()) => self.finished = true,
                    Err(error) => tracing::debug!(
                        reason = disconnect_message(&error),
                        "LAN finish acknowledgement failed"
                    ),
                }
            }
        }
        self.io.block_on(self.client.close());
    }
}

fn deadline(ms: Option<i32>) -> Option<Instant> {
    ms.map(|ms| Instant::now() + Duration::from_millis(ms.max(0) as u64))
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_contracts::generated::{LockstepCommand, SimCommand};

    #[test]
    fn reconnect_uses_the_same_version_advice_without_revealing_the_remote_detail() {
        for (code, hint) in [
            ("protocol_mismatch", "协议"),
            ("content_mismatch", "内容"),
            ("simulation_mismatch", "模拟规则"),
            ("version_mismatch", "版本"),
            ("unknown", "拒绝重连"),
        ] {
            let error = NetError::Rejected {
                code: code.into(),
                message: "private endpoint and invitation".into(),
            };
            let display = disconnect_message(&error);
            assert!(display.contains(hint));
            assert!(!display.contains("private"));
        }
    }

    #[test]
    fn successful_transport_restore_cannot_erase_a_divergence() {
        let mut live = LiveStatus::default();
        assert!(!live.has_desynced());
        live.desync_tick = Some(120);
        live.resumed(None);
        assert!(live.has_desynced());
    }

    #[test]
    fn only_negotiated_guests_become_relayed_after_a_completed_restore() {
        let mut live = LiveStatus::default();
        live.resumed(None);
        assert!(serde_json::to_value(&live).unwrap().get("route").is_none());
        live.route = Some(GuestRoute::Direct);
        live.retry = Some(1);
        live.replay = Some([2, 9]);
        assert_eq!(serde_json::to_value(&live).unwrap()["route"], "direct");
        for _ in 0..2 {
            live.resumed(None);
            assert_eq!(serde_json::to_value(&live).unwrap()["route"], "relay");
            assert_eq!((live.retry, live.replay), (None, None));
        }
    }

    #[test]
    fn order_markers_only_disclose_our_seat_and_never_include_targets() {
        let order = |player_id, author: Option<&str>| LockstepCommand {
            client_id: author.map(String::from),
            command: SimCommand::Stop {
                player_id,
                queued: None,
                entity_ids: vec![41],
            },
        };
        let mut live = LiveStatus::default();
        let mut turn = LockstepTurnBundle {
            turn: 2,
            start_tick: 6,
            ticks: Some(3),
            commands: vec![
                order(0, Some("a")),
                order(0, Some("a")),
                order(1, Some("enemy")),
                order(0, None),
                order(0, Some("b")),
            ],
        };
        live.record(0, &turn);
        assert_eq!(live.orders.len(), 2);
        assert_eq!(live.orders[0].count, 2);
        assert_eq!(live.orders[1].by, "b");
        let wire = serde_json::to_string(&live).unwrap();
        assert!(!wire.contains("enemy") && !wire.contains("41"));
        for tick in 7..55 {
            turn.start_tick = tick;
            live.record(0, &turn);
        }
        assert_eq!(live.orders.len(), 6);
        assert_eq!(live.orders[5].tick, 54);
    }
}
