//! Run long, real-relay tests outside the fast Cargo test suite.

#[path = "support/echo.rs"]
mod echo;
#[path = "support/impair.rs"]
mod impair;

use std::{collections::BTreeSet, error::Error, sync::atomic::Ordering, time::Duration};

use echo::{ECHO_BUILD, Echo};
use empire_contracts::generated::{
    ClientNetMessage, NetRoomState, NetSeatOccupant, ServerNetMessage, SimCommand,
};
use empire_net::{ClientEvent, ClientTimeouts, LockstepClient, NetError};
use impair::Proxy;
use serde_json::json;
use tokio::{task::JoinSet, time::Instant};

type ProbeError = Box<dyn Error + Send + Sync>;
const WAIT: Duration = Duration::from_millis(15);

#[derive(Default)]
struct Stats {
    bundles: u32,
    reconnects: u32,
    gaps: u32,
    cutoffs: u32,
    offline_at: Option<u32>,
    max_offline_ticks: u32,
    ai_notices: u32,
    max_rtt_ms: u32,
    last_bundle: Option<Instant>,
    max_bundle_gap: Duration,
    turn_ticks: BTreeSet<u32>,
}

struct Peer {
    client: LockstepClient,
    echo: Echo,
    stats: Stats,
}

impl Peer {
    async fn connect(endpoint: &str) -> Result<Self, NetError> {
        Ok(Self {
            client: LockstepClient::connect(endpoint, ECHO_BUILD, ClientTimeouts::default())
                .await?,
            echo: Echo::default(),
            stats: Stats::default(),
        })
    }

    async fn until_room(&mut self, test: impl Fn(&NetRoomState) -> bool) -> Result<(), ProbeError> {
        let end = Instant::now() + Duration::from_secs(15);
        while Instant::now() < end {
            self.poll().await?;
            if self.client.room().is_some_and(&test) {
                return Ok(());
            }
        }
        Err("timed out waiting for lobby state".into())
    }

    async fn poll(&mut self) -> Result<(), ProbeError> {
        let Some(event) = self.client.pump(&mut self.echo, WAIT).await? else {
            return Ok(());
        };
        let message = match event {
            ClientEvent::Message(message) => message,
            ClientEvent::ReconnectScheduled { cause, .. } => {
                let stats = &mut self.stats;
                stats.offline_at.get_or_insert(self.echo.tick);
                stats.last_bundle = None;
                if matches!(cause, NetError::TurnGap { .. }) {
                    stats.gaps += 1;
                }
                if matches!(cause, NetError::Closed | NetError::WebSocket(_)) {
                    stats.cutoffs += 1;
                }
                return Ok(());
            }
        };
        match *message {
            ServerNetMessage::MatchStarted {
                your_seat_index, ..
            } => self.queue_marker(your_seat_index, true)?,
            ServerNetMessage::TurnBundle { bundle } => {
                self.stats.bundles += 1;
                self.stats.turn_ticks.insert(bundle.ticks.unwrap_or(3));
                let now = Instant::now();
                if let Some(previous) = self.stats.last_bundle.replace(now) {
                    self.stats.max_bundle_gap = self.stats.max_bundle_gap.max(now - previous);
                }
                if bundle.turn % 5 == 0 {
                    let seat = self.client.your_seat().ok_or("missing seat in match")?;
                    self.queue_marker(seat, bundle.turn % 10 == 0)?;
                }
            }
            ServerNetMessage::ReconnectSnapshot { .. } => {
                if let Some(tick) = self.stats.offline_at.take() {
                    self.stats.max_offline_ticks =
                        self.stats.max_offline_ticks.max(self.echo.tick - tick);
                }
                self.stats.reconnects += 1;
            }
            ServerNetMessage::PlayerDisconnected {
                replaced_by_ai: true,
                ..
            } => self.stats.ai_notices += 1,
            ServerNetMessage::Pong { .. } => {
                self.stats.max_rtt_ms = self
                    .stats
                    .max_rtt_ms
                    .max(self.client.last_rtt_ms().unwrap_or(0));
            }
            ServerNetMessage::Error { code, message } => {
                return Err(format!("relay error {code}: {message}").into());
            }
            ServerNetMessage::DesyncDetected { tick, hashes } => {
                return Err(format!("hash divergence at tick {tick}: {hashes:?}").into());
            }
            _ => {}
        }
        Ok(())
    }

    fn queue_marker(&mut self, player_id: i32, enabled: bool) -> Result<(), NetError> {
        self.client.queue_command(SimCommand::ToggleAutoShelter {
            player_id,
            enabled,
            queued: None,
        })
    }

    async fn start(&mut self, seats: u32) -> Result<(), ProbeError> {
        self.until_room(|room| {
            let humans: Vec<_> = room
                .seats
                .iter()
                .filter(|seat| matches!(seat.occupant, NetSeatOccupant::Human))
                .collect();
            humans.len() == seats as usize
                && humans.iter().all(|seat| seat.seat_index == 0 || seat.ready)
        })
        .await?;
        self.client
            .send_control(&ClientNetMessage::StartMatch)
            .await?;
        Ok(())
    }

    async fn create(&mut self, seats: u32, impairment: bool) -> Result<String, ProbeError> {
        let config = serde_json::from_value(json!({
            "seed": 225,
            "adaptiveSync": impairment,
            "turnTicks": 3,
            "reconnectGraceSec": 0
        }))?;
        self.client
            .create_room("Rust host".into(), seats as i32, Some(config))
            .await?;
        self.until_room(|_| true).await?;
        self.client
            .room()
            .map(|room| room.room_code.clone())
            .ok_or_else(|| "no room code".into())
    }
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), ProbeError> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    match args.as_slice() {
        [mode, endpoint, seconds, seats] if mode == "soak" => {
            soak(endpoint, seconds.parse()?, seats.parse()?, false).await
        }
        [mode, endpoint, seconds, seats, fault] if mode == "soak" && fault == "impaired" => {
            soak(endpoint, seconds.parse()?, seats.parse()?, true).await
        }
        [mode, endpoint] if mode == "interop" => interop(endpoint).await,
        _ => Err(
            "usage: probe soak ws://relay/ SECONDS SEATS [impaired] | probe interop ws://relay/"
                .into(),
        ),
    }
}

async fn soak(
    endpoint: &str,
    seconds: u64,
    seats: u32,
    impairment: bool,
) -> Result<(), ProbeError> {
    if !(2..=8).contains(&seats) || seconds < if impairment { 20 } else { 2 } {
        return Err("soak requires 2–8 peers and at least 2 seconds (20 impaired)".into());
    }
    let proxy = if impairment {
        Some(Proxy::start(endpoint.into()).await?)
    } else {
        None
    };
    let mut host = Peer::connect(endpoint).await?;
    let room_code = host.create(seats, impairment).await?;
    let mut peers = vec![host];
    for index in 1..seats {
        let address = proxy
            .as_ref()
            .filter(|_| index == seats - 1)
            .map_or(endpoint, |proxy| &proxy.address);
        let mut peer = Peer::connect(address).await?;
        peer.client
            .join_room(room_code.clone(), format!("Rust {index}"))
            .await?;
        peer.until_room(|_| true).await?;
        peer.client.set_ready(true).await?;
        peers.push(peer);
    }
    peers[0].start(seats).await?;
    let start = Instant::now();
    let end = start + Duration::from_secs(seconds);
    println!("Soak room {room_code}, {seats} Rust clients, {seconds} s, impairment={impairment}");
    let mut tasks = JoinSet::new();
    for (index, mut peer) in peers.into_iter().enumerate() {
        tasks.spawn(async move {
            while Instant::now() < end {
                peer.poll().await?;
            }
            peer.client.close().await;
            Ok::<_, ProbeError>((index, peer))
        });
    }
    let mut results = Vec::new();
    while let Some(result) = tasks.join_next().await {
        results.push(result??);
    }
    results.sort_unstable_by_key(|(index, _)| *index);
    let common_tick = results
        .iter()
        .map(|(_, peer)| peer.echo.tick)
        .min()
        .ok_or("no Rust peers")?;
    let common_hash = *results[0]
        .1
        .echo
        .hashes
        .get(&common_tick)
        .ok_or("no common hash checkpoint")?;
    for (index, peer) in &results {
        if peer.echo.hashes.get(&common_tick) != Some(&common_hash)
            || peer.echo.users_seen.len() != seats as usize
        {
            return Err(format!("peer {index} diverged or missed a player's input").into());
        }
        if peer.stats.max_bundle_gap >= Duration::from_secs(4)
            || peer.echo.tick < 2 * seconds as u32
        {
            return Err(format!("peer {index} stalled during the soak").into());
        }
        println!(
            "peer {index}: ticks={}, bundles={}, max_bundle_gap_ms={}, rtt_max_ms={}, history_replays={}, lost_turns={}, cutoffs={}, offline_progress_ticks={}, takeover_commands={}, reclaim_commands={}, turn_ticks={:?}",
            peer.echo.tick,
            peer.stats.bundles,
            peer.stats.max_bundle_gap.as_millis(),
            peer.stats.max_rtt_ms,
            peer.stats.reconnects,
            peer.stats.gaps,
            peer.stats.cutoffs,
            peer.stats.max_offline_ticks,
            peer.echo.ai_enabled,
            peer.echo.ai_disabled,
            peer.stats.turn_ticks
        );
    }
    if let Some(proxy) = proxy {
        let (_, affected) = &results[seats as usize - 1];
        let host = &results[0].1;
        if !proxy.faults.lost_frame.load(Ordering::SeqCst)
            || !proxy.faults.cut_socket.load(Ordering::SeqCst)
            || affected.stats.gaps != 1
            || affected.stats.cutoffs != 1
            || affected.stats.reconnects != 2
            || affected.stats.max_offline_ticks == 0
            || affected.stats.max_rtt_ms < 200
            || host.stats.ai_notices != 2
            || host.echo.ai_enabled != 2
            || host.echo.ai_disabled != 2
            || !host.stats.turn_ticks.contains(&5)
        {
            return Err(
                "fault injection did not cover both reconnects, AI handoffs and adaptive turns"
                    .into(),
            );
        }
    }
    println!(
        "PASS elapsed={:.3}s clients={seats} common_tick={common_tick} hash={common_hash:08x}",
        start.elapsed().as_secs_f64()
    );
    Ok(())
}

async fn interop(endpoint: &str) -> Result<(), ProbeError> {
    let mut host = Peer::connect(endpoint).await?;
    let room_code = host.create(2, false).await?;
    println!("ROOM {room_code}");
    host.start(2).await?;
    let end = Instant::now() + Duration::from_secs(20);
    while Instant::now() < end {
        host.poll().await?;
        if host.echo.tick >= 90 && host.echo.users_seen.contains(&1) {
            let peer_checkpoint = host.echo.hashes.get(&90).ok_or("missing tick-90 hash")?;
            println!("INTEROP 90 {peer_checkpoint:08x}");
            // Allow the browser to consume and report the same checkpoint before leaving.
            let report_by = Instant::now() + Duration::from_millis(750);
            while Instant::now() < report_by {
                host.poll().await?;
            }
            host.client.close().await;
            return Ok(());
        }
    }
    Err("Rust did not receive the real browser client's command".into())
}
