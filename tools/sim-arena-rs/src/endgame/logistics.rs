//! Costs, casualties and plunder are event/queue observations. A death with
//! no escort in a six-tile radius is a warning, not a claim about its cause.
use super::{Ledger, World, military};
use empire_contracts::generated::{AgeId, EntityKind, SimCommand, SimEvent};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Logistics {
    // Include only paid queue additions. A free age grant is a real cart,
    // but incurs no charge. Exclude market construction and guard costs.
    carts_queued: u32,
    cart_payments: [i64; 4], // food, wood, gold, stone
    carts_spawned: u32,
    producer_cancellations: u32,
    requests: u32,
    army_losses: [u32; 4],
    field_losses: u32,
    no_friendly_screen: u32,
    enemy_near_unescorted: u32,
    plunder: i64,
    plunder_awards: u32,
    plunder_10m: i64,
    first_raid_gap_milli: Option<i64>,
    cavalry_losses_10m: u32,
    worker_losses_10m: u32,
    buildings_lost: u32,
    #[serde(default)]
    workers_lost: u32,
    #[serde(default)]
    removals_after_defeat: u32,
}

#[derive(Default)]
pub(super) struct Producers(BTreeMap<u32, usize>);
impl Producers {
    pub(super) fn observe(&mut self, world: &World, owner: i32, id: u32, def_id: &str) {
        if world.definition(owner, def_id).is_some_and(|d| {
            d.kind == EntityKind::Building
                && d.production
                    .as_ref()
                    .is_some_and(|p| p.trainable_ids.iter().any(|unit| cart(world, owner, unit)))
        }) {
            self.0.insert(id, 0);
        }
    }
}

fn cart(world: &World, owner: i32, id: &str) -> bool {
    world
        .definition(owner, id)
        .is_some_and(|d| d.kind == EntityKind::Unit && d.tags.iter().any(|tag| tag == "trade"))
}

impl Ledger {
    // Compare the previous final queue with the new queue after commands,
    // before production advances. On a market where CancelTrain occurs
    // this is a lower bound; expose that exception instead of guessing.
    pub(super) fn costs(&mut self, world: &World, after: bool) {
        for (&id, n) in &mut self.producers.0 {
            let Some(host) = world.entities.get(id) else {
                continue;
            };
            if !after && host.production_queue.len() > *n {
                for (q, payment) in host
                    .production_queue
                    .iter()
                    .zip(&host.production_payments)
                    .skip(*n)
                {
                    if let Some((owner, bill)) = payment
                        && cart(world, *owner, &q.id)
                        && let Some(seat) = self.report.seats.get_mut(*owner as usize)
                    {
                        let fleet = &mut seat.fleet;
                        fleet.carts_queued += 1;
                        for (slot, charge) in fleet
                            .cart_payments
                            .iter_mut()
                            .zip([bill.food, bill.wood, bill.gold, bill.stone])
                        {
                            *slot += i64::from(charge);
                        }
                    }
                }
            }
            *n = host.production_queue.len();
        }
    }
    pub(super) fn purchases(&mut self, world: &World, c: &SimCommand) {
        let id = c.player_id();
        let Some(row) = self.report.seats.get_mut(id as usize) else {
            return;
        };
        match c {
            SimCommand::Train {
                unit_def_id, count, ..
            } if cart(world, id, unit_def_id) => row.fleet.requests += (*count).max(0) as u32,
            SimCommand::CancelTrain { building_id, .. }
                if self.producers.0.contains_key(building_id) =>
            {
                row.fleet.producer_cancellations += 1
            }
            _ => {}
        }
    }
    pub(super) fn casualty(&mut self, world: &World, ev: &SimEvent) {
        let SimEvent::EntityDied {
            entity_id,
            def_id,
            owner_id,
            x,
            y,
            tick,
        } = ev
        else {
            return;
        };
        self.producers.0.remove(entity_id);
        let Some(seat) = self.report.seats.get_mut(*owner_id as usize) else {
            return;
        };
        // Events are consumed in emission order. The loss of the deciding
        // unit precedes PlayerDefeated; forced teardown follows it, even
        // when both belong to the same tick or command.
        if seat.defeated {
            seat.fleet.removals_after_defeat += 1;
            return;
        }
        let Some(def) = world.definition(*owner_id, def_id) else {
            return;
        };
        if cart(world, *owner_id, def_id) {
            seat.road_cost.loss(world, *owner_id, (*x, *y));
        }
        let fleet = &mut seat.fleet;
        if def.kind == EntityKind::Building {
            fleet.buildings_lost += 1;
        }
        fleet.workers_lost += u32::from(def.gatherer.is_some() && def.kind == EntityKind::Unit);
        if *tick < 10 * 60 * empire_contracts::generated::SIM_TPS {
            fleet.worker_losses_10m +=
                u32::from(def.gatherer.is_some() && def.kind == EntityKind::Unit);
            fleet.cavalry_losses_10m += u32::from(def.tags.iter().any(|tag| tag == "cavalry"));
        }
        if !military(def) {
            return;
        }
        let age = match world.players[owner_id].age {
            AgeId::Dark => 0,
            AgeId::Feudal => 1,
            AgeId::Castle => 2,
            AgeId::Imperial => 3,
        };
        fleet.army_losses[age] += 1;
        if def.tags.iter().any(|tag| tag == "naval") {
            return;
        }
        fleet.field_losses += 1;
        let mut contact = false;
        for body in world.entities.owned().filter(|e| {
            e.owner_id >= 0 && e.hp > 0 && e.id != *entity_id && e.garrisoned_in_id.is_none()
        }) {
            let dist = (i64::from(body.x) - i64::from(*x)).pow(2)
                + (i64::from(body.y) - i64::from(*y)).pow(2);
            if dist > 6000_i64.pow(2) || !military(world.get_def_for_entity(body)) {
                continue;
            }
            if body.owner_id == *owner_id {
                return;
            }
            contact = true;
        }
        fleet.no_friendly_screen += 1;
        fleet.enemy_near_unescorted += u32::from(contact);
    }
    pub(super) fn entry(&mut self, world: &World, event: &SimEvent) {
        match event {
            SimEvent::PlayerDefeated { player_id, .. } => {
                if let Some(row) = self.report.seats.get_mut(*player_id as usize) {
                    row.defeated = true;
                }
            }
            SimEvent::EntitySpawned {
                entity_id,
                owner_id,
                def_id,
                ..
            } if *owner_id >= 0 => {
                self.producers.observe(world, *owner_id, *entity_id, def_id);
                if cart(world, *owner_id, def_id)
                    && let Some(seat) = self.report.seats.get_mut(*owner_id as usize)
                {
                    seat.fleet.carts_spawned += 1;
                }
            }
            SimEvent::EntityDied { .. } => self.casualty(world, event),
            SimEvent::PlunderAwarded {
                tick,
                player_id,
                amount,
                ..
            } if let Some(seat) = self.report.seats.get_mut(*player_id as usize) => {
                seat.fleet.plunder += i64::from(*amount);
                seat.fleet.plunder_awards += 1;
                if *tick < 10 * 60 * empire_contracts::generated::SIM_TPS {
                    seat.fleet.plunder_10m += i64::from(*amount);
                }
            }
            _ => {}
        }
    }
}
impl Logistics {
    pub(super) fn raid_gap(&mut self, world: &World, ids: &[u32], x: i32, y: i32) {
        self.first_raid_gap_milli = ids
            .iter()
            .filter_map(|&id| world.entities.get(id))
            .filter(|e| {
                world
                    .get_def_for_entity(e)
                    .tags
                    .iter()
                    .any(|t| t == "cavalry")
            })
            .map(|e| {
                (i64::from(e.x) - i64::from(x)).pow(2) + (i64::from(e.y) - i64::from(y)).pow(2)
            })
            .min()
            .map(i64::isqrt);
    }
}
