//! Read the event stream before fast matches discard it. A phase tells us which
//! subsystem removed an actor, not who attacked or which weapon was used.
use empire_contracts::generated::{
    EntityActionState, SimCommand, SimEvent, SimEventPlayerDefeatedReason,
};
use empire_sim::engine::{Phase, TickSystem, World};
use std::{
    collections::BTreeSet,
    sync::mpsc::{self, Receiver, Sender},
};

pub(super) struct Loss {
    pub(super) seat: usize,
    pub(super) definition: String,
    pub(super) cause: &'static str,
}

pub(super) enum Observation {
    Death(Loss),
    MercenaryPurchase { seat: usize, gold_cost: i32 },
}

pub(super) struct Observer {
    cursor: usize,
    deleted: BTreeSet<(i32, u32)>,
    sink: Sender<Observation>,
}

impl Observer {
    pub(super) fn new() -> (Self, Receiver<Observation>) {
        let (sink, receiver) = mpsc::channel();
        (
            Self {
                cursor: 0,
                deleted: BTreeSet::new(),
                sink,
            },
            receiver,
        )
    }

    fn collect(&mut self, world: &World, phase: Option<Phase>) {
        let mut surrendered = [false; 2];
        for event in &world.events[self.cursor..] {
            match event {
                SimEvent::PlayerDefeated {
                    player_id: id @ (0 | 1),
                    reason: SimEventPlayerDefeatedReason::Surrender,
                    ..
                } => {
                    surrendered[*id as usize] = true;
                }
                SimEvent::MercenariesHired {
                    player_id: id @ (0 | 1),
                    gold_cost,
                    ..
                } => {
                    self.sink
                        .send(Observation::MercenaryPurchase {
                            seat: *id as usize,
                            gold_cost: *gold_cost,
                        })
                        .expect("the match owns its observer receiver");
                }
                SimEvent::EntityDied {
                    entity_id,
                    def_id,
                    owner_id: id @ (0 | 1),
                    ..
                } => {
                    let seat = *id as usize;
                    let cause = if surrendered[seat] {
                        "surrender_cleanup"
                    } else if self.deleted.remove(&(*id, *entity_id)) {
                        "delete_command"
                    } else if phase == Some(Phase::Combat) {
                        "combat"
                    } else if phase == Some(Phase::Victory) && world.players[id].defeated {
                        "victory_cleanup"
                    } else {
                        "unknown"
                    };
                    self.sink
                        .send(Observation::Death(Loss {
                            seat,
                            definition: def_id.clone(),
                            cause,
                        }))
                        .expect("the match owns the loss receiver until it drops the engine");
                }
                _ => {}
            }
        }
        self.cursor = world.events.len();
        self.deleted.clear();
    }
}

impl TickSystem for Observer {
    fn run(&mut self, phase: Phase, world: &mut World) {
        // In fast mode the engine clears its event vector exactly before Terms.
        if phase == Phase::Terms && world.config.retain_history == Some(false) {
            self.cursor = 0;
        }
        self.collect(world, Some(phase));
    }

    fn command(&mut self, command: &SimCommand, world: &mut World) -> bool {
        self.collect(world, None);
        // direct_domain consults systems immediately before the built-in
        // delete handler. Remember only eligible explicit targets; for example
        // a passenger lost with a deleted transport has no direct delete order.
        if let SimCommand::DeleteEntity {
            player_id,
            entity_ids,
            ..
        } = command
        {
            for &id in entity_ids {
                if world.entities.get(id).is_some_and(|e| {
                    e.owner_id == *player_id
                        && e.action != EntityActionState::Dead
                        && !world
                            .get_def_for_entity(e)
                            .tags
                            .iter()
                            .any(|tag| tag == "king")
                }) {
                    self.deleted.insert((*player_id, id));
                }
            }
        }
        false
    }
}
