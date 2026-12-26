use std::borrow::Cow;
use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    DiplomaticStance, EntityActionState, EntityDef, EntityKind, WildlifeBehaviorDefTemperament,
};

use crate::engine::{Entity, Roster, World};
use crate::math::{FrameGrid, FrameSelection, milli_to_tile};
use crate::nav::hull_separation_radius;

use super::{inside_garrison, sq_distance, tactics};

struct TargetGroup {
    ids: Vec<u32>,
    selection: FrameSelection,
    min_x: i32,
    max_x: i32,
    min_y: i32,
    max_y: i32,
}

impl TargetGroup {
    fn new(e: &Entity) -> Self {
        Self {
            ids: Vec::new(),
            selection: FrameSelection::default(),
            min_x: e.x,
            max_x: e.x,
            min_y: e.y,
            max_y: e.y,
        }
    }

    fn record(&mut self, e: &Entity, reposition: bool) {
        if self.ids.is_empty() {
            self.min_x = e.x;
            self.min_y = e.y;
            self.max_x = e.x;
            self.max_y = e.y;
            self.ids.push(e.id);
            return;
        }
        if !reposition {
            self.ids.push(e.id);
        }
        self.min_x = self.min_x.min(e.x);
        self.max_x = self.max_x.max(e.x);
        self.min_y = self.min_y.min(e.y);
        self.max_y = self.max_y.max(e.y);
    }

    fn overlaps(&self, x: i32, y: i32, radius: i32) -> bool {
        let dx = (self.min_x - x).max(x - self.max_x).max(0);
        let dy = (self.min_y - y).max(y - self.max_y).max(0);
        sq_distance(dx, dy, 0, 0) <= i64::from(radius).pow(2)
    }
}

#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) struct Query {
    pub owner: i32,
    pub x: i32,
    pub y: i32,
    pub radius: i32,
}

pub(super) struct CandidateIntent {
    pub query: Query,
    pub candidates: Vec<u32>,
}

#[derive(Default)]
pub(super) struct CombatFrame {
    pub actors: Vec<u32>,
    pub commanders: Vec<u32>,
    pub wildlife_threats: Vec<u32>,
    pub stake_timers: Vec<u32>,
    pub max_extent: i32,
    pub geometry_revision: u32,
    spatial: FrameGrid<4_000>,
    eyes: FrameGrid<{ tactics::STEALTH_REVEAL_RADIUS }>,
    eyes_active: bool,
    // Store owners in exposure order, not numeric player order. Reuse each
    // slot's allocation even if the first surviving owner changes next tick.
    groups: Vec<(i32, TargetGroup)>,
    active_groups: usize,
    occupants: BTreeMap<u32, Vec<u32>>,
    gate_tiles: BTreeSet<(i32, i32)>,
    concealment: Vec<(u32, u8)>,
    momentum: Vec<u32>,
}

pub(super) fn footprint(e: &Entity, def: &EntityDef) -> (i32, i32) {
    (
        e.footprint_tiles_x.or(def.footprint.tiles_x).unwrap_or(1),
        e.footprint_tiles_y.or(def.footprint.tiles_y).unwrap_or(1),
    )
}

impl CombatFrame {
    pub fn begin(&mut self, world: &mut World) {
        self.actors.clear();
        self.commanders.clear();
        self.wildlife_threats.clear();
        self.stake_timers.clear();
        self.spatial.begin();
        self.eyes.begin();
        self.active_groups = 0;
        self.occupants.clear();
        self.gate_tiles.clear();
        self.max_extent = 0;
        self.geometry_revision = 0;
        self.eyes_active = false;
        for entity in world.entities.roster(Roster::Actors) {
            if entity.stake_slow_ticks.is_some() || entity.stake_cooldown_ticks.is_some() {
                self.stake_timers.push(entity.id);
            }
            let base = world.base_profile(entity);
            let def = world.actor_profile(entity);
            if world.forest_cover.is_some() && base.concealable {
                let cover = tactics::canopy(world, entity.x, entity.y);
                self.eyes_active |= cover >= 2;
                self.concealment.push((entity.id, cover));
            }
            if base.combat
                && base.kind == EntityKind::Unit
                && entity.owner_id != -1
                && world.players.contains_key(&entity.owner_id)
            {
                self.momentum.push(entity.id);
            }
            self.eyes_active |= entity.stealthed;
            if base.health {
                if !inside_garrison(entity) {
                    self.spatial.record(entity.id as i32, entity.x, entity.y);
                    self.expose(world, entity, false, true);
                }
                if let Some(host) = entity.garrisoned_in_id {
                    self.occupants.entry(host).or_default().push(entity.id);
                }
            }
            if def.gate
                && let (Some(x), Some(y)) = (entity.tile_x, entity.tile_y)
            {
                let (w, h) = footprint(entity, world.get_def_for_entity(entity));
                for y in y..y + h {
                    for x in x..x + w {
                        self.gate_tiles.insert((x, y));
                    }
                }
            }
            if entity.owner_id == -1
                && !base.combat
                && base.regen == 0
                && entity.command_queue.is_empty()
            {
                continue;
            }
            // A passive structure is still a target, can carry a commander
            // and contributes to the maximum turret extent. Skip only its
            // actor turn. Wounds inflicted earlier this tick can trigger
            // regeneration, and an unarmed regiment can be interrupted.
            if def.armed
                || def.regen != 0
                || entity.turret_upgrade.is_some()
                || entity.explicit_attack_target_id.is_some()
                || world
                    .regiments
                    .as_ref()
                    .is_some_and(|r| r.id_for(entity.id).is_some())
            {
                self.actors.push(entity.id);
            }
            if entity.veteran_rank == 3 && entity.is_complete && entity.garrisoned_in_id.is_none() {
                self.commanders.push(entity.id);
            }
            if entity.owner_id == -1
                && entity.hp > 0
                && let Some(behavior) = &world.base_def_for_entity(entity).wildlife_behavior
                && (entity.wildlife_enraged
                    || behavior.temperament == WildlifeBehaviorDefTemperament::Aggressive)
            {
                self.wildlife_threats.push(entity.id);
            }
            let extent = if def.grid {
                let (w, h) = footprint(entity, world.get_def_for_entity(entity));
                w.max(h) * 500
            } else {
                hull_separation_radius(Some(def.radius), def.mask)
            };
            self.max_extent = self.max_extent.max(extent);
        }
        self.spatial.finish();
        // Small engagements rarely test forest concealment. In those, use
        // the same live reveal-source check as the ordinary visibility path
        // instead of indexing every sight source for a possible query.
        self.eyes_active &= self.actors.len() >= 384;
        if self.eyes_active {
            for e in world.entities.roster(Roster::Sight) {
                if tactics::is_reveal_source(world, e) {
                    self.eyes.record(e.id as i32, e.x, e.y);
                }
            }
        }
        self.eyes.finish();
        for id in self.momentum.drain(..) {
            let gate = !self.gate_tiles.is_empty()
                && world.entities.get(id).is_some_and(|e| {
                    self.gate_tiles
                        .contains(&(milli_to_tile(e.x), milli_to_tile(e.y)))
                });
            tactics::track_momentum(world, id, gate);
        }
        tactics::apply_forest_concealment(world, self.concealment.drain(..));
    }

    fn expose(&mut self, world: &World, e: &Entity, reposition: bool, ordered: bool) {
        if let Some((_, group)) = self.groups[..self.active_groups]
            .iter_mut()
            .find(|(owner, _)| *owner == e.owner_id)
        {
            group.record(e, reposition);
            if ordered {
                self.spatial.select_last(&mut group.selection);
            }
            return;
        }
        if !world.players.contains_key(&e.owner_id) {
            return;
        }
        if self.active_groups == self.groups.len() {
            self.groups.push((e.owner_id, TargetGroup::new(e)));
        }
        let (owner, group) = &mut self.groups[self.active_groups];
        self.active_groups += 1;
        *owner = e.owner_id;
        group.ids.clear();
        group.selection = FrameSelection::default();
        group.record(e, reposition);
        if ordered {
            self.spatial.select_last(&mut group.selection);
        }
    }

    pub fn candidates(&self, x: i32, y: i32, radius: i32) -> Vec<i32> {
        self.spatial.query_radius(x, y, radius)
    }

    pub fn impact_candidates(&self, world: &World, x: i32, y: i32, radius: i32) -> Vec<i32> {
        let mut ids = self.candidates(x, y, radius);
        let original_size = ids.len();
        let mut cursor = 0;
        while cursor < ids.len() {
            if let Some(occupants) = self.occupants.get(&(ids[cursor] as u32)) {
                for &id in occupants {
                    if world.entities.get(id).is_some_and(inside_garrison) {
                        ids.push(id as i32);
                    }
                }
            }
            cursor += 1;
        }
        if ids.len() != original_size {
            ids.sort_unstable();
        }
        ids
    }

    /// Narrow a duel to enemy rows in the attacker's query cells before
    /// touching individual targets. The group spans can include an entire
    /// town and one distant scout. Do not use row masks after ejections.
    pub fn visit_duel(&self, world: &World, query: Query, visit: impl FnMut(i32)) -> bool {
        if self.geometry_revision != 0
            || self.active_groups > 2
            || world.players.len() != 2
            || query.radius < 0
        {
            return false;
        }
        if world.treaty_remaining_ticks > 0 {
            return true;
        }
        let owner = &world.players[&query.owner];
        for (other, group) in &self.groups[..self.active_groups] {
            if *other != query.owner && owner.stance(*other) == DiplomaticStance::Enemy {
                return !group.overlaps(query.x, query.y, query.radius)
                    || self.spatial.visit_selection(
                        query.x,
                        query.y,
                        query.radius,
                        Some(&group.selection),
                        visit,
                    );
            }
        }
        true
    }

    pub fn nearby_enemies(&self, world: &World, query: Query) -> Cow<'_, [u32]> {
        if world.treaty_remaining_ticks > 0 {
            return Cow::Borrowed(&[]);
        }
        let owner = &world.players[&query.owner];
        let mut nearby: Cow<'_, [u32]> = Cow::Borrowed(&[]);
        for (other, group) in &self.groups[..self.active_groups] {
            if owner.stance(*other) != DiplomaticStance::Enemy {
                continue;
            }
            if !group.overlaps(query.x, query.y, query.radius) {
                continue;
            }
            if nearby.len() + group.ids.len() > 96 {
                return Cow::Owned(
                    self.candidates(query.x, query.y, query.radius)
                        .into_iter()
                        .filter_map(|id| {
                            let target = world.entities.get(id as u32)?;
                            (world.players.contains_key(&target.owner_id)
                                && owner.stance(target.owner_id) == DiplomaticStance::Enemy)
                                .then_some(id as u32)
                        })
                        .collect(),
                );
            }
            // A duel has exactly one enemy group. Multi-seat games still
            // concatenate in the original exposure order.
            if nearby.is_empty() {
                nearby = Cow::Borrowed(&group.ids);
            } else {
                nearby.to_mut().extend_from_slice(&group.ids);
            }
        }
        nearby
    }

    pub fn can_see_stealth(&self, world: &World, viewer: i32, target: &Entity) -> bool {
        if tactics::immediate_visibility(world, viewer, target) {
            return true;
        }
        if !self.eyes_active {
            return tactics::is_entity_visible(world, viewer, target);
        }
        let radius = tactics::STEALTH_REVEAL_RADIUS;
        self.eyes
            .query_radius(target.x, target.y, radius)
            .into_iter()
            .any(|id| {
                world.entities.get(id as u32).is_some_and(|eye| {
                    eye.action != EntityActionState::Dead
                        && sq_distance(eye.x, eye.y, target.x, target.y) <= i64::from(radius).pow(2)
                        && world.mutually_allied(
                            viewer,
                            eye.waystation_owner_id.unwrap_or(eye.owner_id),
                        )
                })
            })
    }

    pub fn died(&mut self, world: &mut World, id: u32) {
        let occupants = self.occupants.remove(&id).unwrap_or_default();
        let on_wall = occupants.iter().any(|&id| {
            world
                .entities
                .get(id)
                .is_some_and(|e| e.mounted_on_wall_id.is_some())
        });
        world.kill_entity(id);
        self.eyes.remove(id as i32);
        for id in occupants {
            let Some(e) = world
                .entities
                .get(id)
                .filter(|e| e.garrisoned_in_id.is_none() && e.action != EntityActionState::Dead)
            else {
                continue;
            };
            self.spatial.insert_or_update(e.id as i32, e.x, e.y);
            self.expose(world, e, on_wall, false);
            self.geometry_revision += 1;
            if self.eyes_active && tactics::is_reveal_source(world, e) {
                self.eyes.insert_or_update(e.id as i32, e.x, e.y);
            }
            if e.veteran_rank == 3 {
                self.promoted(e);
            }
        }
    }

    pub fn promoted(&mut self, e: &Entity) {
        if e.is_complete && e.garrisoned_in_id.is_none() {
            self.commanders.push(e.id);
            self.commanders.sort_unstable();
        }
    }
}
