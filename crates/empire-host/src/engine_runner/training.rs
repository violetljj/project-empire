use empire_contracts::generated::{EntityActionState, ProductionQueueItemViewKind, SimEvent};
use empire_sim::engine::{Engine, Phase, TickSystem, World};
use std::sync::{
    Arc,
    atomic::{AtomicU32, Ordering},
};

struct Producer {
    id: u32,
    unit: String,
    queue_len: usize,
}

/// Observe only production. Orders can be cancelled before it, while age grants can spawn
/// units during it; a completed unit order requires both a popped queue and an actual spawn.
struct TrainingObserver {
    seat: i32,
    next_entity: u32,
    producers: Vec<Producer>,
    first_event: usize,
    trained: Arc<AtomicU32>,
}

pub(super) fn attach(engine: &mut Engine, seat: i32) -> Arc<AtomicU32> {
    let trained = Arc::new(AtomicU32::new(0));
    engine.add_system(TrainingObserver {
        seat,
        next_entity: 1,
        producers: Vec::new(),
        first_event: 0,
        trained: Arc::clone(&trained),
    });
    trained
}

impl TrainingObserver {
    fn before_production(&mut self, world: &World) {
        self.first_event = world.events.len();
        // IDs are monotonic. Discover new production buildings once and keep only live ones.
        let next = world.entities.next_id();
        for id in self.next_entity..next {
            if let Some(e) = world.entities.get(id)
                && world
                    .get_def_for_entity(e)
                    .production
                    .as_ref()
                    .is_some_and(|p| !p.trainable_ids.is_empty())
            {
                self.producers.push(Producer {
                    id,
                    unit: String::new(),
                    queue_len: 0,
                });
            }
        }
        self.next_entity = next;
        self.producers.retain_mut(|p| {
            let Some(e) = world
                .entities
                .get(p.id)
                .filter(|e| e.action != EntityActionState::Dead)
            else {
                return false;
            };
            p.queue_len = 0;
            if e.owner_id == self.seat
                && let Some(head) = e.production_queue.first()
                && head.kind == ProductionQueueItemViewKind::Unit
            {
                p.unit.clone_from(&head.id);
                p.queue_len = e.production_queue.len();
            }
            true
        });
    }

    fn after_production(&self, world: &World) {
        let spawned = &world.events[self.first_event..];
        if spawned.is_empty() {
            return;
        }
        let mut count = 0;
        for producer in &self.producers {
            if producer.queue_len > 0
                && world
                    .entities
                    .get(producer.id)
                    .is_some_and(|e| e.production_queue.len() < producer.queue_len)
                && spawned.iter().any(|event| {
                    matches!(event, SimEvent::EntitySpawned { owner_id, def_id, .. }
                    if *owner_id == self.seat && def_id == &producer.unit)
                })
            {
                count += 1;
            }
        }
        if count > 0 {
            self.trained.fetch_add(count, Ordering::Relaxed);
        }
    }
}

impl TickSystem for TrainingObserver {
    fn save_state(&self) -> Option<empire_sim::engine::SystemSave> {
        Some(empire_sim::engine::SystemSave::presentation())
    }

    fn run(&mut self, phase: Phase, world: &mut World) {
        match phase {
            Phase::TradeAndGates => self.before_production(world),
            Phase::Production => self.after_production(world),
            _ => {}
        }
    }
}
