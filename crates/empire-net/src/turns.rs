use std::{
    collections::{BTreeMap, VecDeque},
    mem,
    time::Duration,
};

use empire_contracts::generated::{
    ClientNetMessage, LOCKSTEP_PIPELINE_DEPTH, LockstepTurnBundle, NetRoomState, NetSeatOccupant,
    NetSeatState, SIM_TICK_MS, SimCommand,
};
use tokio::time::Instant;

use crate::{NetError, TurnSink};

// The browser reports at these checkpoints even if one falls inside an adaptive turn.
const BROWSER_HASH_INTERVAL: u32 = 30;
const MAX_COMMANDS_PER_SUBMISSION: usize = 256;
const MAX_BUNDLED_COMMANDS: usize = 8_256;

pub(crate) struct VerifiedHistory<'a> {
    bundles: &'a [LockstepTurnBundle],
    default_ticks: u32,
}

impl VerifiedHistory<'_> {
    pub fn replay<S: TurnSink>(&self, retained: usize, sink: &mut S) -> Result<(), NetError> {
        let tail = self
            .bundles
            .get(retained..)
            .ok_or(NetError::Protocol("invalid retained turn count"))?;
        sink.restoring(self.bundles.len() as u32);
        for bundle in tail {
            // advance() already checked this addition and the whole tape.
            let end = bundle.start_tick + bundle.ticks.unwrap_or(self.default_ticks);
            simulate(bundle, end, sink, false)?;
        }
        Ok(())
    }
}

#[derive(Default)]
enum Release {
    #[default]
    Normal,
    // Batches sent before a room pause remain at the relay.
    Resuming,
    // The first of two in-flight batches was just confirmed. Remember
    // the short link's RTT until the second reply or the bounded deadline.
    Paired(Duration),
}

pub(crate) struct TurnWindow {
    next_turn: u32,
    next_tick: u32,
    next_submission: u32,
    depth: u32,
    last_ticks: u32,
    slots: VecDeque<u32>,
    pending: Vec<SimCommand>,
    default_ticks: u32,
    allow_autopilot: bool,
    initial_humans: Vec<i32>,
    authors: BTreeMap<String, i32>,
    primary: BTreeMap<i32, String>,
    attributed: bool,
    seat: i32,
    paused: bool,
    speed: f64,
    anchor: Instant,
    release: Release,
}

impl TurnWindow {
    pub fn new(
        room: &NetRoomState,
        initial_seats: &[NetSeatState],
        seat: i32,
        attributed: bool,
        resignation: bool,
        now: Instant,
    ) -> Result<Self, NetError> {
        let default_ticks = room.config.turn_ticks;
        let depth = room.pipeline_depth.unwrap_or(LOCKSTEP_PIPELINE_DEPTH);
        let speed = room.speed.unwrap_or(1.0);
        let initial_humans: Vec<_> = initial_seats
            .iter()
            .filter(|entry| matches!(entry.occupant, NetSeatOccupant::Human))
            .map(|entry| entry.seat_index)
            .collect();
        if !(1..=10).contains(&default_ticks)
            || !(1..=4).contains(&depth)
            || !(0.5..=4.0).contains(&speed)
            || !initial_humans.contains(&seat)
        {
            return Err(NetError::Protocol(
                "invalid lockstep room settings or local seat",
            ));
        }
        let mut authors = BTreeMap::new();
        let mut primary = BTreeMap::new();
        for seat in initial_seats
            .iter()
            .filter(|seat| seat.occupant == NetSeatOccupant::Human)
        {
            if resignation && let Some(id) = &seat.client_id {
                primary.insert(seat.seat_index, id.clone());
            }
            for id in seat.client_id.iter().chain(seat.co_rulers.iter().flatten()) {
                if authors
                    .insert(id.clone(), seat.seat_index)
                    .is_some_and(|first| first != seat.seat_index)
                {
                    return Err(NetError::Protocol(
                        "ambiguous command author in opening roster",
                    ));
                }
            }
        }
        Ok(Self {
            next_turn: 0,
            next_tick: 0,
            next_submission: depth,
            depth,
            last_ticks: default_ticks,
            slots: VecDeque::with_capacity(depth as usize),
            pending: Vec::new(),
            default_ticks,
            allow_autopilot: room.config.allow_autopilot,
            initial_humans,
            authors,
            primary,
            attributed,
            seat,
            paused: room.paused.unwrap_or(false),
            speed,
            anchor: now,
            release: Release::Normal,
        })
    }

    pub fn next_turn(&self) -> u32 {
        self.next_turn
    }

    pub fn next_submission(&self) -> u32 {
        self.next_submission
    }

    pub fn primary(&self, id: &str) -> bool {
        self.primary.get(&self.seat).is_some_and(|p| p == id)
    }

    pub fn queue(&mut self, command: SimCommand) -> Result<(), NetError> {
        if command.player_id() != self.seat
            || command.wire_type().starts_with("debug_")
            || (!self.allow_autopilot && is_delegation(&command))
        {
            return Err(NetError::InvalidInput(
                "command is not permitted for the local seat",
            ));
        }
        if self.pending.len() >= MAX_COMMANDS_PER_SUBMISSION {
            return Err(NetError::InvalidInput("too many commands in one turn"));
        }
        self.pending.push(command);
        Ok(())
    }

    pub fn control(&mut self, paused: bool, speed: f64, now: Instant) -> Result<(), NetError> {
        if !(0.5..=4.0).contains(&speed) {
            return Err(NetError::Protocol("invalid match speed"));
        }
        if paused != self.paused || speed != self.speed {
            self.release = if self.paused && !paused && self.next_submission > self.next_turn {
                Release::Resuming
            } else {
                Release::Normal
            };
            self.anchor = if self.paused {
                now
            } else {
                let elapsed = now.saturating_duration_since(self.anchor);
                now.checked_sub(elapsed.mul_f64(self.speed / speed))
                    .unwrap_or(self.anchor)
            };
            self.paused = paused;
            self.speed = speed;
        }
        Ok(())
    }

    pub fn reset_pacing(&mut self, now: Instant) {
        self.anchor = now;
        self.release = Release::Normal;
    }

    /// A wider live admission window grants *send* slots, not simulation steps. The
    /// relay announces it after enough real turns to reconstruct it on reconnect.
    pub fn widen(&mut self, depth: u32) -> Result<(), NetError> {
        if depth == self.depth {
            return Ok(());
        }
        if depth < self.depth || depth > 4 || depth > self.next_turn {
            return Err(NetError::Protocol("invalid live turn horizon"));
        }
        let additional = (depth - self.depth) as usize;
        self.slots
            .resize(self.slots.len() + additional, self.last_ticks);
        self.depth = depth;
        self.release = Release::Normal;
        Ok(())
    }

    pub fn submission_due(&self) -> Option<Instant> {
        if self.paused {
            return None;
        }
        let ticks = self.slots.front()?;
        // Do not seal the following turn just before the peer's previous
        // submission arrives. Never wait indefinitely on a stale RTT.
        let periods = if matches!(self.release, Release::Paired(_)) {
            2
        } else {
            1
        };
        Some(self.anchor + self.interval(*ticks) * periods)
    }

    fn interval(&self, ticks: u32) -> Duration {
        Duration::from_millis(u64::from(ticks * SIM_TICK_MS)).div_f64(self.speed)
    }

    /// When a fast peer used *both* fixed slots while a slower peer stalled,
    /// do not immediately fill another one as the first reply releases capacity.
    /// A full window is normal over a longer link or an adaptive pipeline.
    pub fn observe_release(&mut self, received: Instant, rtt_ms: Option<u32>) {
        let prior = mem::take(&mut self.release);
        if !self.paused
            && self.depth == LOCKSTEP_PIPELINE_DEPTH
            && self.next_turn > self.depth
            && let Some(rtt) = rtt_ms.map(|ms| Duration::from_millis(u64::from(ms)))
            && rtt < self.interval(self.last_ticks) / 2
        {
            // A resumed peer may confirm our pre-pause batch just *before*
            // our timer fires. In the other ordering we already sent another
            // batch. Don't double-count back-to-back replies within one RTT.
            let realign = match prior {
                Release::Resuming => true,
                Release::Paired(delay) => received.saturating_duration_since(self.anchor) > delay,
                Release::Normal => false,
            };
            if self.slots.len() == 1 || realign {
                self.anchor = self.anchor.max(received);
            }
            if self.slots.len() == 1 {
                self.release = Release::Paired(rtt);
            }
        }
    }

    pub fn take_submission(&mut self, now: Instant) -> Option<ClientNetMessage> {
        let due = self.submission_due()?;
        if now < due {
            return None;
        }
        let turn = self.next_submission;
        let ticks = self.slots.pop_front()?;
        self.release = Release::Normal;
        self.next_submission += 1;
        // Both fixed and adaptive clocks keep their negotiated period. Even a
        // 1 ms oversleep per turn can otherwise put one seat a full turn ahead.
        let interval = self.interval(ticks);
        let debt = now.duration_since(due).min(interval * (self.depth - 1));
        self.anchor = now - debt;
        Some(ClientNetMessage::TurnCommands {
            turn,
            commands: mem::take(&mut self.pending),
        })
    }

    pub fn apply<S: TurnSink>(
        &mut self,
        bundle: &LockstepTurnBundle,
        system_prefix: usize,
        sink: &mut S,
        live: bool,
    ) -> Result<Option<Vec<ClientNetMessage>>, NetError> {
        if !self.advance(bundle, system_prefix)? {
            return Ok(None);
        }
        simulate(bundle, self.next_tick, sink, live).map(Some)
    }

    /// Check *all* turns, even a prefix that may not need simulating twice.
    /// Build a fresh submission horizon before touching the previous world.
    pub fn history<'a>(
        &mut self,
        bundles: &'a [LockstepTurnBundle],
        prefixes: &[usize],
    ) -> Result<VerifiedHistory<'a>, NetError> {
        if bundles.len() != prefixes.len() {
            return Err(NetError::Protocol("incomplete reconnect metadata"));
        }
        for (bundle, &prefix) in bundles.iter().zip(prefixes) {
            if !self.advance(bundle, prefix)? {
                return Err(NetError::Protocol(
                    "reconnect history contains repeated turns",
                ));
            }
        }
        Ok(VerifiedHistory {
            bundles,
            default_ticks: self.default_ticks,
        })
    }

    fn advance(
        &mut self,
        bundle: &LockstepTurnBundle,
        system_prefix: usize,
    ) -> Result<bool, NetError> {
        if bundle.turn < self.next_turn {
            return Ok(false);
        }
        if bundle.turn != self.next_turn || bundle.start_tick != self.next_tick {
            return Err(NetError::TurnGap {
                expected_turn: self.next_turn,
                expected_tick: self.next_tick,
                turn: bundle.turn,
                tick: bundle.start_tick,
            });
        }
        let ticks = bundle.ticks.unwrap_or(self.default_ticks);
        let end_tick = self
            .next_tick
            .checked_add(ticks)
            .filter(|_| (1..=10).contains(&ticks))
            .ok_or(NetError::Protocol("invalid effective tick count"))?;
        let future_turn = bundle
            .turn
            .checked_add(self.depth)
            .ok_or(NetError::Protocol("turn horizon overflow"))?;
        if system_prefix > bundle.commands.len()
            || bundle.commands.len() > MAX_BUNDLED_COMMANDS
            || bundle.commands.iter().enumerate().any(|(index, entry)| {
                let command = &entry.command;
                let seat = command.player_id();
                if !self.initial_humans.contains(&seat) || command.wire_type().starts_with("debug_")
                {
                    return true;
                }
                if index < system_prefix {
                    return entry.client_id.is_some()
                        || !(is_delegation(command)
                            || matches!(command, SimCommand::ToggleAutoShelter { .. }));
                }
                // Check both live bundles and replayed reconnect history.
                // Anonymous, system and co-ruler entries cannot end a seat.
                if matches!(command, SimCommand::Resign { .. }) {
                    return entry
                        .client_id
                        .as_ref()
                        .is_none_or(|id| self.primary.get(&seat) != Some(id));
                }
                let authorized = entry
                    .client_id
                    .as_ref()
                    .map_or(!self.attributed, |id| self.authors.get(id) == Some(&seat));
                !authorized || (is_delegation(command) && !self.allow_autopilot)
            })
        {
            return Err(NetError::Protocol("turn contains an unauthorized command"));
        }

        self.next_turn += 1;
        self.next_tick = end_tick;
        // Rebuilding from history discards slots for committed turns.
        while self.next_submission <= bundle.turn {
            self.slots.pop_front();
            self.next_submission += 1;
        }
        debug_assert_eq!(self.next_submission + self.slots.len() as u32, future_turn);
        self.last_ticks = ticks;
        self.slots.push_back(ticks);
        Ok(true)
    }
}

fn simulate<S: TurnSink>(
    bundle: &LockstepTurnBundle,
    end_tick: u32,
    sink: &mut S,
    live: bool,
) -> Result<Vec<ClientNetMessage>, NetError> {
    let commands: Vec<_> = bundle
        .commands
        .iter()
        .map(|entry| entry.command.clone())
        .collect();
    let mut reports = Vec::new();
    for tick in bundle.start_tick..end_tick {
        let commands = if tick == bundle.start_tick {
            &commands[..]
        } else {
            &[][..]
        };
        let state_hash = sink
            .step(tick, commands)
            .map_err(|error| NetError::Sink(Box::new(error)))?;
        // Simulation tick is zero-based. The hash describes the state at its exclusive end.
        let complete = tick + 1;
        if live && (complete == end_tick || complete.is_multiple_of(BROWSER_HASH_INTERVAL)) {
            reports.push(ClientNetMessage::HashReport {
                tick: complete,
                state_hash,
            });
        }
    }

    sink.committed(bundle);
    Ok(reports)
}

fn is_delegation(command: &SimCommand) -> bool {
    matches!(
        command,
        SimCommand::SetPlayerAutopilot { .. } | SimCommand::SetDelegation { .. }
    )
}

#[cfg(test)]
mod tests;
