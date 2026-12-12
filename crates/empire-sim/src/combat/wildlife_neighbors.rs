use std::collections::BTreeSet;

use empire_contracts::generated::{EntityActionState as Action, EntityKind, Vec2i};

use crate::engine::World;
use crate::math::{cos_deg_milli, sin_deg_milli};
use crate::nav::{LAND, SpatialHashGrid, clear_sweep};

use super::{
    point, sq_distance, tagged,
    wildlife::{
        Animal, STEP, exclude_building_tiles, set_height_position, travel_profile, within_pasture,
    },
};

pub(super) const WILDLIFE_GAP: i32 = 140;
const CARCASS_GAP: i32 = 60;
const UNIT_GAP: i32 = 60;

#[derive(Default)]
pub(super) struct UnitArea {
    grid: SpatialHashGrid,
    candidates: Vec<i32>,
    max_radius: i32,
    pub claimed: BTreeSet<u32>,
}

impl UnitArea {
    pub fn rebuild(&mut self, world: &World) -> BTreeSet<usize> {
        self.grid.begin_frame();
        self.claimed.clear();
        self.max_radius = 0;
        let mut exclusions = BTreeSet::new();
        for unit in world
            .entities
            .roster(crate::engine::Roster::UnitsAndBuildings)
        {
            let def = world.get_def_for_entity(unit);
            exclude_building_tiles(world, unit, def, &mut exclusions);
            if def.kind != EntityKind::Unit || unit.garrisoned_in_id.is_some() {
                continue;
            }
            if let Some(target) = unit.gather_target_id {
                self.claimed.insert(target);
            }
            if unit.owner_id == -1
                || unit.hp <= 0
                || world
                    .players
                    .get(&unit.owner_id)
                    .is_some_and(|p| p.defeated)
                || tagged(def, "herdable")
                || def.footprint.passability_mask & LAND == 0
            {
                continue;
            }
            self.max_radius = self
                .max_radius
                .max(def.footprint.radius_milli.unwrap_or(300));
            self.grid.insert_or_update(unit.id as i32, unit.x, unit.y);
        }
        self.grid.end_frame();
        exclusions
    }

    pub fn observe(&mut self, world: &World, animal: &mut Animal) {
        let entity = world.entities.get(animal.id).expect("animal exists");
        let def = world.get_def_for_entity(entity);
        let behavior = def.wildlife_behavior.as_ref();
        let base = 3000.max(behavior.map_or(0, |behavior| behavior.aggro_radius_milli));
        let contact = animal.radius
            + UNIT_GAP
            + STEP.max(behavior.map_or(0, |behavior| behavior.chase_speed_milli_per_tick));
        let mut nearest_sq =
            behavior.map_or(-1, |behavior| i64::from(behavior.aggro_radius_milli).pow(2));
        self.grid.query_radius_into(
            entity.x,
            entity.y,
            base.max(contact + self.max_radius),
            &mut self.candidates,
        );
        let herdable = tagged(def, "herdable");
        for &id in &self.candidates {
            let unit = world.entities.get(id as u32).expect("indexed unit exists");
            let radius = world
                .get_def_for_entity(unit)
                .footprint
                .radius_milli
                .unwrap_or(300);
            let distance = sq_distance(entity.x, entity.y, unit.x, unit.y);
            let reach = base.max(contact + radius);
            if distance > i64::from(reach).pow(2) {
                continue;
            }
            animal.active = true;
            if distance <= i64::from(contact + radius).pow(2) {
                animal.contacts.push((unit.id, radius));
            }
            if herdable && distance <= 3000_i64.pow(2) {
                animal.nearby_owner = match animal.nearby_owner {
                    None => Some(unit.owner_id),
                    Some(owner) if owner != unit.owner_id => Some(-1),
                    other => other,
                };
            }
            if distance < nearest_sq || (animal.nearest.is_none() && distance == nearest_sq) {
                nearest_sq = distance;
                animal.nearest = Some(unit.id);
            }
        }
    }
}

pub(super) fn overlaps(
    world: &World,
    animals: &[Animal],
    origin: u32,
    radius: i32,
    goal: &Vec2i,
    spacing: i32,
) -> bool {
    animals.iter().any(|other| {
        if other.id == origin {
            return false;
        }
        let entity = world.entities.get(other.id).expect("indexed animal exists");
        let gap = if entity.resource_felled {
            CARCASS_GAP
        } else {
            spacing
        };
        let limit = i64::from(radius + other.radius + gap).pow(2);
        sq_distance(entity.x, entity.y, goal.x, goal.y) < limit
            || entity
                .waypoints
                .first()
                .is_some_and(|point| sq_distance(point.x, point.y, goal.x, goal.y) < limit)
    })
}

fn displacement(mut dx: i32, mut dy: i32, limit: i32, shared: bool, angle: i32) -> (i32, i32) {
    let sq = sq_distance(dx, dy, 0, 0);
    if sq >= i64::from(limit).pow(2) {
        return (0, 0);
    }
    let mut distance = sq.isqrt();
    let overlap = i64::from(limit) - distance + 2;
    let share = if shared { (overlap + 1) / 2 } else { overlap };
    if distance == 0 {
        dx = cos_deg_milli(angle);
        dy = sin_deg_milli(angle);
        distance = sq_distance(dx, dy, 0, 0).isqrt().max(1);
    }
    let axis = |value: i32| {
        let magnitude = i64::from(value.abs()) * share;
        ((magnitude * 2 + distance) / (2 * distance)) as i32 * value.signum()
    };
    (axis(dx), axis(dy))
}

pub(super) fn separate(world: &mut World, animals: &[Animal], exclusions: &BTreeSet<usize>) {
    let mut spatial = SpatialHashGrid::new(4000);
    let max_radius = animals.iter().map(|a| a.radius).max().unwrap_or_default();
    for (index, animal) in animals.iter().enumerate() {
        let a = world.entities.get(animal.id).expect("animal exists");
        spatial.insert_or_update(index as i32, a.x, a.y);
    }
    for (i, animal) in animals.iter().enumerate() {
        let a = world.entities.get(animal.id).expect("animal exists");
        if !animal.movable || a.action == Action::Attacking {
            continue;
        }
        let (mut rx, mut ry) = (0, 0);
        let a_part = (a.id as i32).wrapping_mul(137);
        for index in spatial.query_radius(a.x, a.y, animal.radius + max_radius + WILDLIFE_GAP) {
            if index as usize == i {
                continue;
            }
            let other = &animals[index as usize];
            let b = world.entities.get(other.id).expect("neighbor exists");
            let gap = if b.resource_felled {
                CARCASS_GAP
            } else {
                WILDLIFE_GAP
            };
            let angle = a_part.wrapping_add((b.id as i32).wrapping_mul(31)) % 360;
            let (x, y) = displacement(
                a.x - b.x,
                a.y - b.y,
                animal.radius + other.radius + gap,
                other.movable,
                angle,
            );
            rx += x;
            ry += y;
        }
        for &(id, radius) in &animal.contacts {
            if a.target_entity_id == Some(id) {
                continue;
            }
            let unit = world.entities.get(id).expect("contact exists");
            let (x, y) = displacement(
                a.x - unit.x,
                a.y - unit.y,
                animal.radius + radius + UNIT_GAP,
                false,
                a_part % 360,
            );
            rx += x;
            ry += y;
        }
        let sq = sq_distance(rx, ry, 0, 0);
        if sq == 0 || (a.action == Action::Idle && sq <= 4_i64.pow(2)) {
            continue;
        }
        if sq > 18_i64.pow(2) {
            let length = ((sq - 1).isqrt() + 1) as i32;
            rx = rx * 18 / length;
            ry = ry * 18 / length;
        }
        if rx == 0 && ry == 0 {
            continue;
        }
        let profile = travel_profile(world, a, animal.radius, exclusions);
        for (sx, sy) in [(rx, ry), (-ry, rx), (ry, -rx)] {
            let mut next = Vec2i {
                x: a.x + sx,
                y: a.y + sy,
            };
            if let Some(home) = &animal.pasture {
                let (dx, dy) = (next.x - animal.start.x, next.y - animal.start.y);
                let distance = sq_distance(dx, dy, 0, 0);
                if distance > i64::from(STEP).pow(2) {
                    let length = ((distance - 1).isqrt() + 1) as i32;
                    next.x = animal.start.x + dx * STEP / length;
                    next.y = animal.start.y + dy * STEP / length;
                }
                if (next.x, next.y) == (a.x, a.y) || !within_pasture(&next, home) {
                    continue;
                }
            }
            if !clear_sweep(&world.nav, &point(a), &next, profile) {
                continue;
            }
            set_height_position(world, animal.id, &next);
            spatial.insert_or_update(i as i32, next.x, next.y);
            break;
        }
    }
}
