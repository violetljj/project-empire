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

    pub fn submission_due(&self) -> Option<Instant> {
        if self.paused {
            return None;
        }
        let ticks = self.slots.front()?;
        let duration = Duration::from_millis(u64::from(ticks * SIM_TICK_MS));
        Some(self.anchor + duration.div_f64(self.speed))
    }

    pub fn take_submission(&mut self, now: Instant) -> Option<ClientNetMessage> {
        if now < self.submission_due()? {
            return None;
        }
        let turn = self.next_submission;
        self.slots.pop_front();
        self.next_submission += 1;
        self.anchor = now;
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
mod tests {
    use super::*;
    use std::convert::Infallible;

    #[derive(Default)]
    struct Clock {
        steps: Vec<(u32, usize)>,
    }

    impl TurnSink for Clock {
        type Error = Infallible;

        fn reset(
            &mut self,
            _: &NetRoomState,
            _: &[NetSeatState],
            _: i32,
        ) -> Result<(), Self::Error> {
            Ok(())
        }

        fn step(&mut self, tick: u32, commands: &[SimCommand]) -> Result<u32, Self::Error> {
            self.steps.push((tick, commands.len()));
            Ok(tick + 100)
        }
    }

    fn start(now: Instant) -> TurnWindow {
        let room: NetRoomState = serde_json::from_value(serde_json::json!({
            "roomCode": "TEST22", "hostClientId": "host", "phase": "playing",
            "config": { "seed": 225 },
            "seats": [
                { "seatIndex": 0, "occupant": "human", "clientId": "peer-a", "name": "Host", "civId": "aegis_kingdom", "team": 0 },
                { "seatIndex": 1, "occupant": "human", "clientId": "peer-b", "name": "Peer", "civId": "aurelian_empire", "team": 1 },
            ]
        })).expect("room wire fixture");
        TurnWindow::new(&room, &room.seats, 0, false, now).expect("turn window")
    }

    fn bundle(turn: u32, start_tick: u32, ticks: u32) -> LockstepTurnBundle {
        LockstepTurnBundle {
            turn,
            start_tick,
            ticks: Some(ticks),
            commands: Vec::new(),
        }
    }

    fn marker(player_id: i32) -> SimCommand {
        SimCommand::ToggleAutoShelter {
            player_id,
            queued: None,
            enabled: true,
        }
    }

    #[test]
    fn bootstrap_buffer_uses_three_ticks_and_preserves_input_until_the_next_slot() {
        let now = Instant::now();
        let mut window = start(now);
        let mut world = Clock::default();
        assert!(window.queue(marker(1)).is_err());
        window.queue(marker(0)).expect("local input");
        assert!(window.take_submission(now).is_none());
        window
            .apply(&bundle(0, 0, 3), 0, &mut world, true)
            .expect("bootstrap turn");
        assert!(
            window
                .take_submission(now + Duration::from_millis(149))
                .is_none()
        );
        assert!(
            matches!(window.take_submission(now + Duration::from_millis(150)), Some(ClientNetMessage::TurnCommands { turn: 2, commands }) if commands == [marker(0)])
        );
        assert_eq!(world.steps, [(0, 0), (1, 0), (2, 0)]);
    }

    #[test]
    fn adaptive_turns_check_order_and_report_inside_browser_checkpoints() {
        let mut window = start(Instant::now());
        let mut world = Clock::default();
        for turn in 0..7 {
            // A reconnect replays history locally and does not send old hashes.
            let reports = window
                .apply(&bundle(turn, 4 * turn, 4), 0, &mut world, false)
                .expect("replay");
            assert!(matches!(reports, Some(reports) if reports.is_empty()));
        }
        assert!(matches!(
            window.apply(&bundle(8, 28, 5), 0, &mut world, true),
            Err(NetError::TurnGap { .. })
        ));
        assert!(
            window
                .apply(&bundle(6, 24, 4), 0, &mut world, true)
                .expect("past turn")
                .is_none()
        );
        let mut current = bundle(7, 28, 5);
        current
            .commands
            .push(empire_contracts::generated::LockstepCommand {
                command: marker(0),
                client_id: Some("peer-a".into()),
            });
        let reports = window
            .apply(&current, 0, &mut world, true)
            .expect("next turn")
            .expect("committed");
        assert_eq!(
            reports,
            [
                ClientNetMessage::HashReport {
                    tick: 30,
                    state_hash: 129
                },
                ClientNetMessage::HashReport {
                    tick: 33,
                    state_hash: 132
                }
            ]
        );
        assert_eq!(
            &world.steps[28..],
            &[(28, 1), (29, 0), (30, 0), (31, 0), (32, 0)]
        );
        assert_eq!(window.next_submission, 8);
        assert_eq!(window.slots, [4, 5]);
    }

    #[test]
    fn pause_and_speed_changes_preserve_pending_commands() {
        let now = Instant::now();
        let mut window = start(now);
        window
            .apply(&bundle(0, 0, 3), 0, &mut Clock::default(), true)
            .expect("bootstrap turn");
        window
            .control(true, 1.0, now + Duration::from_millis(30))
            .expect("pause");
        window.queue(marker(0)).expect("local input");
        let resumed = now + Duration::from_secs(1);
        assert!(window.take_submission(resumed).is_none());
        window.control(false, 2.0, resumed).expect("resume");
        assert!(
            window
                .take_submission(resumed + Duration::from_millis(74))
                .is_none()
        );
        assert!(
            matches!(window.take_submission(resumed + Duration::from_millis(75)), Some(ClientNetMessage::TurnCommands { turn: 2, commands }) if commands == [marker(0)])
        );
    }
    #[test]
    fn audit_ii_p1_4_competitive_turn_does_not_queue_local_delegation() {
        let mut window = start(Instant::now());
        window.queue(marker(0)).expect("ordinary local order");
        let order = SimCommand::SetDelegation {
            player_id: 0,
            queued: None,
            module: empire_contracts::generated::SimCommandSetDelegationModule::Military,
            delegated: true,
        };
        assert!(window.queue(order).is_err());
        assert_eq!(window.pending.len(), 1);
    }
}
