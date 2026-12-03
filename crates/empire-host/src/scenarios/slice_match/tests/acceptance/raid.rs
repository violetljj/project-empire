use std::collections::BTreeSet;

use empire_contracts::generated::{DiplomaticStance, SIM_TPS, SimCommand, SimEvent, Vec2i};
use empire_sim::engine::World;
use serde::Serialize;

use super::{MINUTE, Production, RAID_AT, VICTIM};

const RAID_SIZE: usize = 8;

#[derive(Debug, Default, Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Raid {
    attacker: Option<i32>,
    planned_tiles: Vec<Vec2i>,
    spawned: Vec<u32>,
    pub(super) first_contact: Option<u32>,
    pub(super) first_hit: Option<u32>,
    first_shortfall: Option<u32>,
    pub(super) restored_at: Option<u32>,
    pub(super) before: Production,
    samples: Vec<(u32, Production)>,
    watched: BTreeSet<u32>,
    pub(super) damaged: BTreeSet<u32>,
    first_possible_id: u32,
    target: Option<Vec2i>,
    target_id: Option<u32>,
    #[serde(skip)]
    def_id: String,
}

impl Raid {
    pub(super) fn recovery_deadline(&self) -> u32 {
        self.first_contact.unwrap_or(RAID_AT) + 5 * MINUTE
    }

    pub(super) fn recovery_stop(&self) -> u32 {
        self.first_contact
            .map_or(RAID_AT + MINUTE, |contact| contact + 6 * MINUTE)
    }

    pub(super) fn recovered_or_maintained(&self) -> bool {
        self.restored_at.is_some()
            || self.before.has_baseline()
                && self.first_shortfall.is_none()
                && self.first_contact.is_some_and(|contact| {
                    self.samples
                        .last()
                        .is_some_and(|(tick, _)| *tick >= contact)
                })
    }

    pub(super) fn commands(&mut self, world: &World, regiment_def: &str) -> Vec<SimCommand> {
        let victim = &world.players[&VICTIM];
        if world.tick == RAID_AT {
            self.attacker = [1, 2].into_iter().find(|&seat| {
                let attacker = &world.players[&seat];
                !attacker.defeated
                    && !victim.defeated
                    && attacker.stance(VICTIM) == DiplomaticStance::Enemy
                    && !victim
                        .truces
                        .get(&seat)
                        .is_some_and(|&end| end > world.tick as i32)
            });
            let Some(attacker) = self.attacker else {
                return Vec::new();
            };
            let town = world.entities.iter().find(|e| {
                e.owner_id == VICTIM
                    && e.hp > 0
                    && world
                        .get_def_for_entity(e)
                        .tags
                        .iter()
                        .any(|tag| tag == "town_center")
            });
            let Some(town) = town else { return Vec::new() };
            let jobs = world.residents.as_ref().expect("slice residents");
            let town_dist = |x: i32, y: i32| (x - town.x).pow(2) + (y - town.y).pow(2);
            self.watched = world
                .entities
                .iter()
                .filter(|e| {
                    e.owner_id == VICTIM
                        && e.hp > 0
                        && (jobs.entity_view(e.id).workers.is_some()
                            || world.get_def_for_entity(e).gatherer.is_some())
                })
                .map(|e| e.id)
                .collect();
            let camp = world
                .entities
                .iter()
                .filter(|e| {
                    self.watched.contains(&e.id)
                        && e.is_complete
                        && jobs
                            .entity_view(e.id)
                            .workers
                            .is_some_and(|work| work.assigned > 0)
                })
                .max_by_key(|e| (town_dist(e.x, e.y), std::cmp::Reverse(e.id)));
            let Some(camp) = camp else { return Vec::new() };
            let target = Vec2i {
                x: camp.x,
                y: camp.y,
            };
            let team = world.players[&attacker].team;
            self.first_possible_id = world.entities.next_id();
            self.def_id = regiment_def.to_owned();
            self.target = Some(target.clone());
            self.target_id = Some(camp.id);
            let (tx, ty) = (target.x.div_euclid(1000), target.y.div_euclid(1000));
            let mut landing: Vec<_> = (-7_i32..=7)
                .flat_map(|dy| (-7_i32..=7).map(move |dx| (dx, dy)))
                .filter(|&(dx, dy)| (2..=7).contains(&dx.abs().max(dy.abs())))
                .map(|(dx, dy)| Vec2i {
                    x: tx + dx,
                    y: ty + dy,
                })
                .filter(|p| world.nav.is_walkable(p.x, p.y, 1, Some(team), None))
                .collect();
            landing.sort_by_key(|p| {
                (
                    (tx - p.x).pow(2) + (ty - p.y).pow(2),
                    std::cmp::Reverse(town_dist(p.x * 1000 + 500, p.y * 1000 + 500)),
                    p.y,
                    p.x,
                )
            });
            self.planned_tiles
                .extend(landing.into_iter().take(RAID_SIZE));
            return self
                .planned_tiles
                .iter()
                .map(|p| SimCommand::DebugSpawnEntity {
                    player_id: attacker,
                    queued: None,
                    owner_id: attacker,
                    def_id: self.def_id.clone(),
                    tile_x: p.x,
                    tile_y: p.y,
                    complete: Some(true),
                })
                .collect();
        }
        let Some(attacker) = self.attacker else {
            return Vec::new();
        };
        if !(RAID_AT + 1..RAID_AT + MINUTE).contains(&world.tick)
            || !(world.tick - RAID_AT - 1).is_multiple_of(2 * SIM_TPS)
        {
            return Vec::new();
        }
        let Some(target) = self.target.clone() else {
            return Vec::new();
        };
        let entity_ids: Vec<_> = self
            .spawned
            .iter()
            .copied()
            .filter(|&id| world.entities.get(id).is_some_and(|e| e.hp > 0))
            .collect();
        if entity_ids.is_empty() {
            return Vec::new();
        }

        if let Some(target_entity_id) = self.target_id
            && world
                .entities
                .get(target_entity_id)
                .is_some_and(|e| e.hp > 0)
        {
            return vec![SimCommand::AttackTarget {
                player_id: attacker,
                queued: None,
                entity_ids,
                target_entity_id,
            }];
        }
        vec![SimCommand::AttackMove {
            player_id: attacker,
            queued: None,
            entity_ids,
            target,
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        }]
    }

    pub(super) fn observe_attack(&mut self, world: &World, events: &[SimEvent]) {
        if !(RAID_AT..=RAID_AT + MINUTE).contains(&world.tick) {
            return;
        }
        if world.tick == RAID_AT + 1
            && let Some(attacker) = self.attacker
        {
            self.spawned = world
                .entities
                .iter()
                .filter(|e| {
                    e.id >= self.first_possible_id
                        && e.owner_id == attacker
                        && e.def_id == self.def_id
                })
                .map(|e| e.id)
                .collect();
        }
        if self.first_contact.is_none() {
            self.first_contact = self
                .spawned
                .iter()
                .filter_map(|&id| world.entities.get(id)?.last_combat_tick)
                .filter_map(|tick| u32::try_from(tick).ok())
                .filter(|tick| (RAID_AT..RAID_AT + MINUTE).contains(tick))
                .min();
        }
        for event in events {
            match event {
                SimEvent::UnderAttack {
                    tick,
                    player_id: VICTIM,
                    entity_id,
                    ..
                } if *tick >= RAID_AT
                    && *tick < RAID_AT + MINUTE
                    && self.watched.contains(entity_id) =>
                {
                    self.first_hit.get_or_insert(*tick);
                    self.damaged.insert(*entity_id);
                }
                SimEvent::EntityDied {
                    tick,
                    owner_id: VICTIM,
                    entity_id,
                    ..
                } if *tick >= RAID_AT
                    && *tick < RAID_AT + MINUTE
                    && self.watched.contains(entity_id) =>
                {
                    self.first_hit.get_or_insert(*tick);
                    self.damaged.insert(*entity_id);
                }
                SimEvent::EntityDied {
                    tick, entity_id, ..
                } if *tick >= RAID_AT
                    && *tick < RAID_AT + MINUTE
                    && self.spawned.contains(entity_id) =>
                {
                    self.first_contact.get_or_insert(*tick);
                }
                _ => {}
            }
        }
    }

    pub(super) fn observe_output(&mut self, tick: u32, rate: Production) {
        self.samples.push((tick, rate));
        if self.first_contact.is_none_or(|contact| tick < contact) || !self.before.has_baseline() {
            return;
        }
        if self.first_shortfall.is_some() && rate.restored_from(self.before) {
            self.restored_at.get_or_insert(tick);
        } else if !rate.restored_from(self.before) {
            self.first_shortfall.get_or_insert(tick);
        }
    }
}
