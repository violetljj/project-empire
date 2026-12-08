use crate::report::{SacredClock, SeatResult};
use empire_contracts::generated::{EntityKind, SIM_TPS, SimCommand, VictoryCountdownKind};
use empire_sim::engine::World;
use std::collections::BTreeMap;

/// Read-only telemetry from emitted orders. A raid is not a main force, and
/// several small role-specific orders can dispatch one force over several ticks.
pub(super) struct Observer {
    starts: [(i32, i32); 2],
    dispatched: [BTreeMap<u32, u32>; 2],
}

impl Observer {
    pub(super) fn new(world: &World) -> Result<Self, String> {
        let start = |seat| {
            world
                .map
                .player_starts
                .iter()
                .find(|slot| slot.player_index == seat)
                .map(|slot| (slot.tile_x * 1000 + 500, slot.tile_y * 1000 + 500))
                .ok_or_else(|| format!("ladder map has no start for seat {seat}"))
        };
        Ok(Self {
            starts: [start(0)?, start(1)?],
            dispatched: Default::default(),
        })
    }

    pub(super) fn record(
        &mut self,
        world: &World,
        orders: &[SimCommand],
        seats: &mut [SeatResult; 2],
    ) {
        let tick = world.tick - 1;
        if let Some(clock) = &world.victory_countdown
            && clock.kind == VictoryCountdownKind::SacredSites
        {
            let control = seats[clock.owner_player_id as usize]
                .sacred_clock
                .get_or_insert(SacredClock {
                    first_tick: tick,
                    active_ticks: 0,
                });
            control.active_ticks += 1;
        }
        for order in orders {
            let seat = order.player_id() as usize;
            if seats[seat].first_attack_tick.is_some()
                && seats[seat].first_main_attack_tick.is_some()
            {
                continue;
            }
            let (ids, x, y, march) = match order {
                SimCommand::AttackMove {
                    entity_ids, target, ..
                }
                | SimCommand::AttackGround {
                    entity_ids, target, ..
                } => (entity_ids, target.x, target.y, false),
                SimCommand::AttackTarget {
                    entity_ids,
                    target_entity_id,
                    ..
                } => {
                    let Some(target) = world.entities.get(*target_entity_id) else {
                        continue;
                    };
                    if target.owner_id != (1 - seat) as i32 {
                        continue;
                    }
                    (entity_ids, target.x, target.y, false)
                }
                SimCommand::Move {
                    entity_ids, target, ..
                } => (entity_ids, target.x, target.y, true),
                _ => continue,
            };
            let distance = |(cx, cy): (i32, i32)| {
                (i64::from(x) - i64::from(cx)).pow(2) + (i64::from(y) - i64::from(cy)).pow(2)
            };
            let enemy_distance = distance(self.starts[1 - seat]);
            // Ignore home defense, neutral wildlife and everyday scouting/rallies.
            // An ordinary Move is only an assault approach inside the enemy base.
            if enemy_distance >= distance(self.starts[seat])
                || march && enemy_distance > 10_000_i64.pow(2)
            {
                continue;
            }
            let recent = &mut self.dispatched[seat];
            recent.retain(|_, last| tick - *last <= 5 * SIM_TPS);
            for &id in ids {
                let Some(unit) = world.entities.get(id) else {
                    continue;
                };
                let def = world.get_def_for_entity(unit);
                if unit.owner_id == seat as i32
                    && def.kind == EntityKind::Unit
                    && def.gatherer.is_none()
                    && def.combat.is_some()
                {
                    if !march {
                        seats[seat].first_attack_tick.get_or_insert(tick);
                    }
                    recent.insert(id, tick);
                }
            }
            if recent.len() >= 4 {
                seats[seat].first_main_attack_tick.get_or_insert(tick);
            }
        }
    }
}
