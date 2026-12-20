use std::{
    io,
    sync::{Arc, mpsc::SyncSender},
};

use empire_contracts::generated::{
    LockstepTurnBundle, NetRoomState, NetSeatState, ReplayDocument, SimCommand,
};
use empire_net::TurnSink;

use crate::{
    EngineRunner, SimSpeed,
    battlefield::BattlefieldMap,
    replay::ReplayRecorder,
    runner::{SimRunner, WorldView},
    runtime::{EventWriter, TickEvents},
    view::ViewWriter,
};

use super::{LanReplay, SharedLanStatus, opening};

pub(super) struct LanSimulation {
    registry: &'static [u8],
    game: Option<Match>,
    output: Option<Output>,
    restoring: bool,
}

struct Match {
    runner: EngineRunner,
    replay: ReplayRecorder,
    turns: Vec<LockstepTurnBundle>,
    turn_hashes: Vec<u32>,
    tick: u32,
    hash: u32,
}

struct Output {
    status: SharedLanStatus,
    views: ViewWriter,
    subscriber: Option<SyncSender<Arc<WorldView>>>,
    emit: EventWriter,
    speed: SimSpeed,
    paused: bool,
}

impl Output {
    fn notify(&mut self, view: Arc<WorldView>) {
        if let Some(subscriber) = &self.subscriber
            && subscriber.try_send(view).is_err()
        {
            self.subscriber = None;
        }
    }

    fn publish(&mut self, game: &Match) {
        let view = self.views.publish(
            &game.runner,
            game.tick,
            game.hash,
            (!self.paused).then(|| self.speed.period()),
        );
        self.notify(view);
    }
}

impl LanSimulation {
    pub(super) fn new(registry: &'static [u8]) -> Self {
        Self {
            registry,
            game: None,
            output: None,
            restoring: false,
        }
    }

    pub(super) fn opening(&self) -> io::Result<(WorldView, BattlefieldMap)> {
        let game = self
            .game
            .as_ref()
            .ok_or_else(|| io::Error::other("missing relay opening"))?;
        let mut view = WorldView {
            state_hash: game.hash,
            tick: game.tick,
            ..WorldView::default()
        };
        game.runner.write_view(&mut view);
        Ok((
            view,
            BattlefieldMap::from_opening(game.runner.engine().world()),
        ))
    }

    pub(super) fn attach(&mut self, views: ViewWriter, emit: EventWriter, status: SharedLanStatus) {
        self.output = Some(Output {
            status,
            views,
            subscriber: None,
            emit,
            speed: SimSpeed::Normal,
            paused: false,
        });
    }

    pub(super) fn subscribe(&mut self, sender: SyncSender<Arc<WorldView>>) {
        if let Some(output) = &mut self.output {
            output.subscriber = sender.try_send(output.views.current()).ok().map(|_| sender);
        }
    }

    pub(super) fn control(&mut self, speed: SimSpeed, paused: bool) {
        if let Some(output) = &mut self.output
            && (output.speed != speed || output.paused != paused)
        {
            output.speed = speed;
            output.paused = paused;
            output.views.set_clock(speed, paused);
            let view = output.views.publish_clock_change();
            output.notify(view);
        }
    }

    pub(super) fn caught_up(&mut self) {
        self.restoring = false;
        if let Some((output, game)) = self.output.as_mut().zip(self.game.as_ref()) {
            output.publish(game);
        }
    }

    pub(super) fn ended(&self) -> bool {
        self.game
            .as_ref()
            .is_some_and(|game| game.runner.match_ended())
    }

    pub(super) fn replay(&self) -> Option<ReplayDocument> {
        self.game.as_ref().map(|game| game.replay.snapshot())
    }

    pub(super) fn lan_replay(&self) -> Option<LanReplay> {
        self.game.as_ref().map(|game| LanReplay {
            replay: game.replay.snapshot(),
            lockstep_turns: game.turns.clone(),
            turn_hashes: game.turn_hashes.clone(),
        })
    }
}

impl TurnSink for LanSimulation {
    type Error = io::Error;

    fn reset(
        &mut self,
        room: &NetRoomState,
        initial_seats: &[NetSeatState],
        your_seat: i32,
    ) -> io::Result<()> {
        let runner = opening::runner(self.registry, room, initial_seats, your_seat)?;
        let replay = runner.engine().export_replay().map_err(io::Error::other)?;
        self.restoring = self.output.is_some();
        self.game = Some(Match {
            hash: runner.state_hash(),
            runner,
            replay: ReplayRecorder::new(replay),
            turns: Vec::new(),
            turn_hashes: Vec::new(),
            tick: 0,
        });
        Ok(())
    }

    fn step(&mut self, tick: u32, commands: &[SimCommand]) -> io::Result<u32> {
        let game = self
            .game
            .as_mut()
            .ok_or_else(|| io::Error::other("missing LAN simulation"))?;
        if tick != game.tick {
            return Err(io::Error::other(format!(
                "relay tick {tick} did not match simulation tick {}",
                game.tick
            )));
        }
        let validate = |command: &SimCommand| {
            let world = game.runner.engine().world();
            let owner = command.player_id();
            let target = match command {
                SimCommand::Gather {
                    resource_entity_id, ..
                } => *resource_entity_id,
                SimCommand::Trade {
                    target_market_id, ..
                } => {
                    let Ok(id) = u32::try_from(*target_market_id) else {
                        return false;
                    };
                    id
                }
                SimCommand::AttackTarget {
                    target_entity_id, ..
                } => *target_entity_id,
                _ => return true,
            };
            world.entities.get(target).is_some_and(|entity| {
                world.render_visible(owner, entity)
                    && (entity.owner_id == owner
                        || world.is_visible(
                            owner,
                            entity.x.div_euclid(1000),
                            entity.y.div_euclid(1000),
                        ))
            })
        };
        let filtered;
        let commands = if commands.iter().all(validate) {
            commands
        } else {
            let (accepted, rejected): (Vec<_>, Vec<_>) =
                commands.iter().partition(|command| validate(command));
            filtered = accepted.into_iter().cloned().collect::<Vec<_>>();
            for command in rejected {
                game.runner
                    .reject_order(command.player_id(), "target_not_visible");
            }
            &filtered
        };
        game.runner.tick(commands);
        game.tick += 1;
        game.hash = game.runner.state_hash();
        game.replay.record(
            tick,
            game.runner.take_replay_commands(Vec::new()),
            game.hash,
        );
        if self.restoring || self.output.is_none() {
            game.runner.discard_events();
        }
        if !self.restoring
            && let Some(output) = &mut self.output
        {
            output.publish(game);
            let mut events = Vec::new();
            game.runner.take_events(&mut events);
            if !events.is_empty() {
                // Only local save loads start a new event generation.
                output.emit.send(0, TickEvents { tick, events });
            }
        }
        Ok(game.hash)
    }

    fn restoring(&mut self, total: u32) {
        if let Some(output) = &self.output {
            output.status.progress(0, Some(total));
        }
    }

    fn committed(&mut self, bundle: &LockstepTurnBundle) {
        if let Some(game) = &mut self.game {
            game.turns.push(bundle.clone());
            game.turn_hashes.push(game.hash);
        }
        if self.restoring
            && let Some(output) = &self.output
        {
            output.status.progress(bundle.turn + 1, None);
        }
    }
}
