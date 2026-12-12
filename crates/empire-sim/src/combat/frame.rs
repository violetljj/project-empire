use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    DiplomaticStance, EntityActionState, EntityDef, EntityDefFootprintShape, EntityKind,
    WildlifeBehaviorDefTemperament,
};

use crate::engine::{Entity, World};
use crate::math::milli_to_tile;
use crate::nav::{SpatialHashGrid, hull_separation_radius};

use super::{inside_garrison, sq_distance, tactics};

struct TargetGroup {
    ids: Vec<u32>,
    min_x: i32,
    max_x: i32,
    min_y: i32,
    max_y: i32,
}

impl TargetGroup {
    fn new(e: &Entity) -> Self {
        Self {
            ids: Vec::new(),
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

pub(super) struct CombatFrame {
    pub actors: Vec<u32>,
    pub commanders: Vec<u32>,
    pub wildlife_threats: Vec<u32>,
    pub stake_timers: Vec<u32>,
    pub max_extent: i32,
    pub geometry_revision: u32,
    spatial: SpatialHashGrid,
    eyes: SpatialHashGrid,
    owner_groups: BTreeMap<i32, TargetGroup>,
    owner_order: Vec<i32>,
    occupants: BTreeMap<u32, Vec<u32>>,
    gate_tiles: BTreeSet<(i32, i32)>,
    concealment: Vec<(u32, u8)>,
}

impl Default for CombatFrame {
    fn default() -> Self {
        Self {
            actors: Vec::new(),
            commanders: Vec::new(),
            wildlife_threats: Vec::new(),
            stake_timers: Vec::new(),
            max_extent: 0,
            geometry_revision: 0,
            spatial: SpatialHashGrid::new(4000),
            eyes: SpatialHashGrid::new(tactics::STEALTH_REVEAL_RADIUS),
            owner_groups: BTreeMap::new(),
            owner_order: Vec::new(),
            occupants: BTreeMap::new(),
            gate_tiles: BTreeSet::new(),
            concealment: Vec::new(),
        }
    }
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
        self.spatial.begin_frame();
        self.eyes.begin_frame();
        for group in self.owner_groups.values_mut() {
            group.ids.clear();
        }
        self.owner_order.clear();
        self.occupants.clear();
        self.gate_tiles.clear();
        self.max_extent = 0;
        self.geometry_revision = 0;
        let check_concealment = world.forest_cover.is_some();
        for entity in world.entities.roster(crate::engine::Roster::Actors) {
            if entity.stake_slow_ticks.is_some() || entity.stake_cooldown_ticks.is_some() {
                self.stake_timers.push(entity.id);
            }
            let base = world.base_def_for_entity(entity);
            let def = world.get_def_for_entity(entity);
            if check_concealment && tactics::can_hide(def) {
                self.concealment
                    .push((entity.id, tactics::canopy(world, entity.x, entity.y)));
            }
            if base.health.is_some() {
                if !inside_garrison(entity) {
                    self.expose(world, entity, false);
                }
                if let Some(host) = entity.garrisoned_in_id {
                    self.occupants.entry(host).or_default().push(entity.id);
                }
            }
            if tactics::is_reveal_source(world, entity) {
                self.eyes
                    .insert_or_update(entity.id as i32, entity.x, entity.y);
            }
            if def.footprint.is_gate
                && let (Some(x), Some(y)) = (entity.tile_x, entity.tile_y)
            {
                let (w, h) = footprint(entity, def);
                for y in y..y + h {
                    for x in x..x + w {
                        self.gate_tiles.insert((x, y));
                    }
                }
            }
            if entity.owner_id == -1
                && base.combat.is_none()
                && base
                    .health
                    .as_ref()
                    .map_or(0, |health| health.regen_per_minute)
                    == 0
                && entity.command_queue.is_empty()
            {
                continue;
            }
            self.actors.push(entity.id);
            if entity.veteran_rank == 3 && entity.is_complete && entity.garrisoned_in_id.is_none() {
                self.commanders.push(entity.id);
            }
            if entity.owner_id == -1
                && entity.hp > 0
                && let Some(behavior) = &base.wildlife_behavior
                && (entity.wildlife_enraged
                    || behavior.temperament == WildlifeBehaviorDefTemperament::Aggressive)
            {
                self.wildlife_threats.push(entity.id);
            }
            let extent = if def.footprint.shape == EntityDefFootprintShape::Grid {
                let (w, h) = footprint(entity, def);
                w.max(h) * 500
            } else {
                hull_separation_radius(def.footprint.radius_milli, def.footprint.passability_mask)
            };
            self.max_extent = self.max_extent.max(extent);
        }
        self.spatial.end_frame();
        self.eyes.end_frame();
        for &id in &self.actors {
            let entity = world.entities.get(id).expect("actor roster retains IDs");
            let base = world.base_def_for_entity(entity);
            if entity.owner_id != -1
                && base.kind == EntityKind::Unit
                && base.combat.is_some()
                && world.players.contains_key(&entity.owner_id)
            {
                let tile = (milli_to_tile(entity.x), milli_to_tile(entity.y));
                tactics::track_momentum(world, id, self.gate_tiles.contains(&tile));
            }
        }
        tactics::apply_forest_concealment(world, self.concealment.drain(..));
    }

    fn expose(&mut self, world: &World, e: &Entity, reposition: bool) {
        self.spatial.insert_or_update(e.id as i32, e.x, e.y);
        if !world.players.contains_key(&e.owner_id) {
            return;
        }
        let group = self
            .owner_groups
            .entry(e.owner_id)
            .or_insert_with(|| TargetGroup::new(e));
        if group.ids.is_empty() {
            self.owner_order.push(e.owner_id);
        }
        group.record(e, reposition);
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

    pub fn nearby_enemies(&self, world: &World, query: Query) -> Vec<u32> {
        if world.treaty_remaining_ticks > 0 {
            return Vec::new();
        }
        let owner = &world.players[&query.owner];
        let mut nearby = Vec::new();
        for &other in &self.owner_order {
            if owner.stance(other) != DiplomaticStance::Enemy {
                continue;
            }
            let group = &self.owner_groups[&other];
            if !group.overlaps(query.x, query.y, query.radius) {
                continue;
            }
            if nearby.len() + group.ids.len() > 96 {
                return self
                    .candidates(query.x, query.y, query.radius)
                    .into_iter()
                    .filter_map(|id| {
                        let target = world.entities.get(id as u32)?;
                        (world.players.contains_key(&target.owner_id)
                            && owner.stance(target.owner_id) == DiplomaticStance::Enemy)
                            .then_some(id as u32)
                    })
                    .collect();
            }
            nearby.extend(&group.ids);
        }
        nearby
    }

    pub fn can_see_stealth(&self, world: &World, viewer: i32, target: &Entity) -> bool {
        if tactics::immediate_visibility(world, viewer, target) {
            return true;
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
            self.expose(world, e, on_wall);
            self.geometry_revision += 1;
            if tactics::is_reveal_source(world, e) {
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
