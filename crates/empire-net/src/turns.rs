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
    attributed: bool,
    seat: i32,
    paused: bool,
    speed: f64,
    anchor: Instant,
}

impl TurnWindow {
    pub fn new(
        room: &NetRoomState,
        initial_seats: &[NetSeatState],
        seat: i32,
        attributed: bool,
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
        for seat in initial_seats
            .iter()
            .filter(|seat| seat.occupant == NetSeatOccupant::Human)
        {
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
            attributed,
            seat,
            paused: room.paused.unwrap_or(false),
            speed,
            anchor: now,
        })
    }

    pub fn next_turn(&self) -> u32 {
        self.next_turn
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
        Ok(())
    }

    pub fn submission_due(&self) -> Option<Instant> {
        if self.paused {
            return None;
        }
        let ticks = self.slots.front()?;
        let duration = Duration::from_millis(u64::from(ticks * SIM_TICK_MS));
        Some(self.anchor + duration.div_f64(self.speed))
    }

    pub fn take_submission(&mut self, now: Instant) -> Option<ClientNetMessage> {
        let due = self.submission_due()?;
        if now < due {
            return None;
        }
        let turn = self.next_submission;
        self.slots.pop_front();
        self.next_submission += 1;
        // Keep the negotiated clock instead of adding OS wake-up delays to every
        // turn. After a stall, catch up by at most one current in-flight window.
        self.anchor = if self.depth > LOCKSTEP_PIPELINE_DEPTH {
            let interval = due.duration_since(self.anchor);
            let debt = now.duration_since(due).min(interval * (self.depth - 1));
            now - debt
        } else {
            now
        };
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
        if bundle.turn < self.next_turn {
            return Ok(None);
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
        if bundle.commands.len() > MAX_BUNDLED_COMMANDS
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
                let authorized = entry
                    .client_id
                    .as_ref()
                    .map_or(!self.attributed, |id| self.authors.get(id) == Some(&seat));
                !authorized || (is_delegation(command) && !self.allow_autopilot)
            })
        {
            return Err(NetError::Protocol("turn contains an unauthorized command"));
        }

        let commands: Vec<_> = bundle
            .commands
            .iter()
            .map(|entry| entry.command.clone())
            .collect();
        let mut reports = Vec::new();
        for tick in self.next_tick..end_tick {
            let commands = if tick == self.next_tick {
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

        self.next_turn += 1;
        self.next_tick = end_tick;
        // Rebuilding the submission window from history discards slots for committed turns.
        while self.next_submission <= bundle.turn {
            self.slots.pop_front();
            self.next_submission += 1;
        }
        debug_assert_eq!(self.next_submission + self.slots.len() as u32, future_turn);
        self.last_ticks = ticks;
        self.slots.push_back(ticks);
        sink.committed(bundle);
        Ok(Some(reports))
    }
}

fn is_delegation(command: &SimCommand) -> bool {
    matches!(
        command,
        SimCommand::SetPlayerAutopilot { .. } | SimCommand::SetDelegation { .. }
    )
}

#[cfg(test)]
mod tests;
