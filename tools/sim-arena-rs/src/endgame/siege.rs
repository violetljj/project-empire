//! Follow each observed (engine, building) assignment through the fight.
//! A release is NOT necessarily a hit. Credit actual damage only when
//! the combat tracker recorded both the right shooter and the objective.
use super::{Ledger, World};
use empire_contracts::generated::{EntityKind, SIM_TPS, SimCommand};
use empire_sim::engine::Entity;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Assault {
    engine: u32,
    engine_def: String,
    target: u32,
    target_def: String,
    assigned_tick: u32,
    explicit_order_tick: Option<u32>,
    gap_milli: i64,
    closest_milli: i64,
    first_wall_tile_tick: Option<u32>,
    screen_at_wall: Option<usize>,
    first_release_tick: Option<u32>,
    releases: u32,
    first_hit_tick: Option<u32>,
    hits: u32,
    damage: u64,
    engine_lost_tick: Option<u32>,
    superseded_tick: Option<u32>,
    breach_tick: Option<u32>,
    first_entry_tick: Option<u32>,
}

#[derive(Clone, Copy)]
struct Site {
    id: u32,
    x: i32,
    y: i32,
    half_w: i32,
    half_h: i32,
}

impl Site {
    fn new(world: &World, actor: &Entity) -> Self {
        let plan = &world.get_def_for_entity(actor).footprint;
        Self {
            id: actor.id,
            x: actor.x,
            y: actor.y,
            half_w: 500 * actor.footprint_tiles_x.or(plan.tiles_x).unwrap_or(1),
            half_h: 500 * actor.footprint_tiles_y.or(plan.tiles_y).unwrap_or(1),
        }
    }
    fn distance(self, actor: &Entity) -> i64 {
        let dx = ((actor.x - self.x).abs() - self.half_w).max(0);
        let dy = ((actor.y - self.y).abs() - self.half_h).max(0);
        (i64::from(dx).pow(2) + i64::from(dy).pow(2)).isqrt()
    }
}

fn screen(world: &World, owner: i32) -> impl Iterator<Item = &Entity> {
    world.entities.owned().filter(move |a| {
        a.owner_id == owner && a.hp > 0 && a.garrisoned_in_id.is_none() && {
            let d = world.get_def_for_entity(a);
            super::military(d) && !d.tags.iter().any(|t| t == "siege" || t == "naval")
        }
    })
}

struct Tracking {
    owner: i32,
    slot: usize,
    target: Site,
    cooldown: i32,
}
#[derive(Default)]
pub(super) struct Survey {
    pub(super) engines: BTreeSet<u32>,
    active: BTreeMap<u32, Tracking>,
    // Keep the last assignment for a pair even after an engine is lost:
    // a stone already in flight may land after its shooter died.
    pairs: BTreeMap<(u32, u32), (usize, usize)>,
    openings: Vec<Tracking>,
}

impl Ledger {
    // Combat and movement consume commands before an appended TickSystem
    // sees them. Observe actual locks before combat (including autonomous
    // locks), then annotate those supported by an explicit replay order.
    pub(super) fn assault_order(&mut self, tick: u32, order: &SimCommand) {
        let SimCommand::AttackTarget {
            entity_ids,
            target_entity_id,
            player_id,
            ..
        } = order
        else {
            return;
        };
        for &id in entity_ids {
            if let Some(&(seat, slot)) = self.siege.pairs.get(&(id, *target_entity_id))
                && seat as i32 == *player_id
            {
                let entry = &mut self.report.seats[seat].assaults[slot];
                if entry.assigned_tick == tick {
                    entry.explicit_order_tick = Some(tick);
                }
            }
        }
    }

    fn locks(&mut self, world: &World) {
        let tick = world.tick;
        for &id in &self.siege.engines {
            let Some(engine) = world.entities.get(id).filter(|e| e.hp > 0) else {
                continue;
            };
            let current = engine.target_entity_id;
            if let Some(old) = self.siege.active.get(&id) {
                if current == Some(old.target.id) && engine.owner_id == old.owner {
                    continue;
                }
                self.report.seats[old.owner as usize].assaults[old.slot].superseded_tick =
                    Some(tick);
                self.siege.active.remove(&id);
            }
            let Some(objective) = current.and_then(|t| world.entities.get(t)).filter(|e| {
                e.owner_id >= 0
                    && e.owner_id != engine.owner_id
                    && e.hp > 0
                    && world.get_def_for_entity(e).kind == EntityKind::Building
            }) else {
                continue;
            };
            let player_id = engine.owner_id;
            let Some(seat) = self.report.seats.get_mut(player_id as usize) else {
                continue;
            };
            if seat.assaults.len() >= 2048 {
                seat.assaults_truncated = true;
                continue;
            }
            let target = Site::new(world, objective);
            let gap = target.distance(engine);
            let slot = seat.assaults.len();
            self.siege
                .pairs
                .insert((id, objective.id), (player_id as usize, slot));
            self.siege.active.insert(
                id,
                Tracking {
                    owner: player_id,
                    slot,
                    target,
                    cooldown: engine.attack_cooldown_ticks,
                },
            );
            seat.assaults.push(Assault {
                engine: id,
                engine_def: engine.def_id.clone(),
                target: objective.id,
                target_def: objective.def_id.clone(),
                assigned_tick: tick,
                explicit_order_tick: None,
                gap_milli: gap,
                closest_milli: gap,
                first_wall_tile_tick: None,
                screen_at_wall: None,
                first_release_tick: None,
                releases: 0,
                first_hit_tick: None,
                hits: 0,
                damage: 0,
                engine_lost_tick: None,
                superseded_tick: None,
                breach_tick: None,
                first_entry_tick: None,
            });
        }
    }

    pub(super) fn combat(&mut self, world: &World, before: bool) {
        if before {
            self.locks(world);
        }
        let seats = &mut self.report.seats;
        let Survey {
            active,
            openings,
            pairs,
            ..
        } = &mut self.siege;
        if !before && let Some(scores) = &world.analytics {
            for &(source, target, loss) in scores.building_damage(world.tick) {
                if let Some(&(owner, slot)) = pairs.get(&(source, target)) {
                    let log = &mut seats[owner].assaults[slot];
                    log.hits += 1;
                    log.damage += u64::from(loss);
                    log.first_hit_tick.get_or_insert(world.tick);
                }
            }
        }
        active.retain(|&id, a| {
            let log = &mut seats[a.owner as usize].assaults[a.slot];
            let Some(engine) = world
                .entities
                .get(id)
                .filter(|e| e.hp > 0 && e.owner_id == a.owner)
            else {
                if !world.players[&a.owner].defeated {
                    log.engine_lost_tick = Some(world.tick);
                }
                return false;
            };
            let goal = world.entities.get(a.target.id).filter(|e| e.hp > 0);
            if before {
                if goal.is_none() {
                    return false;
                }
                a.cooldown = engine.attack_cooldown_ticks;
                let gap = a.target.distance(engine);
                log.closest_milli = log.closest_milli.min(gap);
                if gap <= 1000 && log.first_wall_tile_tick.is_none() {
                    log.first_wall_tile_tick = Some(world.tick);
                    log.screen_at_wall = Some(
                        screen(world, a.owner)
                            .filter(|u| a.target.distance(u) <= 6000)
                            .count(),
                    );
                }
                return true;
            }
            if engine.attack_cooldown_ticks > a.cooldown
                && engine.target_entity_id == Some(a.target.id)
            {
                log.first_release_tick.get_or_insert(world.tick);
                log.releases += 1;
            }
            if goal.is_none() {
                log.breach_tick = Some(world.tick);
                openings.push(Tracking {
                    owner: a.owner,
                    slot: a.slot,
                    target: a.target,
                    cooldown: 0,
                });
                return false;
            }
            true
        });
        if !before && !openings.is_empty() {
            openings.retain(|a| {
                let log = &mut seats[a.owner as usize].assaults[a.slot];
                if log
                    .breach_tick
                    .is_none_or(|t| world.tick.saturating_sub(t) > 60 * SIM_TPS)
                {
                    return false;
                }
                if screen(world, a.owner).any(|u| {
                    (u.x - a.target.x).abs() < a.target.half_w
                        && (u.y - a.target.y).abs() < a.target.half_h
                }) {
                    log.first_entry_tick = Some(world.tick);
                    return false;
                }
                true
            });
        }
    }
}
