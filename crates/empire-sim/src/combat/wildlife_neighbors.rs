use std::collections::BTreeSet;

use empire_contracts::generated::{EntityActionState as Action, EntityKind, Vec2i};

use crate::engine::{Entity, World};
use crate::math::{FrameGrid, cos_deg_milli, sin_deg_milli};
use crate::nav::{LAND, clear_sweep};

use super::{
    point, sq_distance,
    wildlife::{Animal, Plots, STEP, set_height_position, travel_profile, within_pasture},
};

pub(super) const WILDLIFE_GAP: i32 = 140;
const CARCASS_GAP: i32 = 60;
const UNIT_GAP: i32 = 60;

#[derive(Default)]
pub(super) struct UnitArea {
    // Each query below checks its own exact distance. A smaller broad
    // phase avoids bringing in an entire town for a 3-tile herd test.
    grid: FrameGrid<2048>,
    units: Vec<Unit>,
    animals: FrameGrid<2048>,
    candidates: Vec<i32>,
    max_radius: i32,
    plots: Plots,
    poses: Vec<Pose>,
    pub claimed: Vec<u32>,
}

// Grazers observe one immutable population before any unit separates.
// A city can enter dozens of overlapping sight discs in this pass. Keep
// only the values the distance check reads together, in original grid order.
struct Unit {
    id: u32,
    x: i32,
    y: i32,
    owner_id: i32,
    radius: i32,
}

// Reserve both the animal's current position and the first waypoint.
// During the ordered pass, earlier animals expose their new poses to
// later grazers; subsequent animals still expose their initial poses.
struct Pose {
    at: Vec2i,
    next: Option<Vec2i>,
    radius: i32,
    felled: bool,
}

impl Pose {
    fn read(e: &Entity, radius: i32) -> Self {
        Self {
            at: point(e),
            next: e.waypoints.first().cloned(),
            radius,
            felled: e.resource_felled,
        }
    }
}

impl UnitArea {
    pub fn rebuild(&mut self, world: &World) -> std::sync::Arc<BTreeSet<usize>> {
        self.grid.begin();
        self.units.clear();
        self.animals.begin();
        self.poses.clear();
        self.claimed.clear();
        self.max_radius = 0;
        for unit in world
            .entities
            .roster(crate::engine::Roster::UnitsAndBuildings)
        {
            let def = world.actor_profile(unit);
            if def.kind == EntityKind::Building && !def.blocks {
                self.plots.record(unit, world.get_def_for_entity(unit));
            }
            if def.kind != EntityKind::Unit || unit.garrisoned_in_id.is_some() {
                continue;
            }
            if let Some(target) = unit.gather_target_id {
                self.claimed.push(target);
            }
            if unit.owner_id == -1
                || unit.hp <= 0
                || world
                    .players
                    .get(&unit.owner_id)
                    .is_some_and(|p| p.defeated)
                || def.herdable()
                || def.mask & LAND == 0
            {
                continue;
            }
            self.max_radius = self.max_radius.max(def.radius);
            self.units.push(Unit {
                id: unit.id,
                x: unit.x,
                y: unit.y,
                owner_id: unit.owner_id,
                radius: def.radius,
            });
        }
        // The roster sorts u32; the original frame sorted those IDs as i32.
        // Preserve ties on nearest distance even for the upper half of u32.
        if self.units.last().is_some_and(|u| u.id > i32::MAX as u32) {
            let first = self.units.partition_point(|u| u.id <= i32::MAX as u32);
            self.units.rotate_left(first);
        }
        for (row, unit) in self.units.iter().enumerate() {
            self.grid.record(row as i32 ^ i32::MIN, unit.x, unit.y);
        }
        self.grid.finish();
        self.claimed.sort_unstable();
        self.plots.finish(&world.nav)
    }

    pub fn observe(&mut self, world: &World, entity: &Entity, animal: &mut Animal) {
        self.poses.push(Pose::read(entity, animal.radius));
        // A carcass keeps its place in the ordered collision pass, but
        // cannot switch owner, walk, separate or acquire a target.
        if entity.resource_felled {
            return;
        }
        let def = world.get_def_for_entity(entity);
        let behavior = def.wildlife_behavior.as_ref();
        let base = 3000.max(behavior.map_or(0, |behavior| behavior.aggro_radius_milli));
        let contact = animal.radius
            + UNIT_GAP
            + STEP.max(behavior.map_or(0, |behavior| behavior.chase_speed_milli_per_tick));
        let mut nearest_sq =
            behavior.map_or(-1, |behavior| i64::from(behavior.aggro_radius_milli).pow(2));
        let herdable = world.actor_profile(entity).herdable();
        self.grid.visit_radius(
            entity.x,
            entity.y,
            base.max(contact + self.max_radius),
            &mut self.candidates,
            |index| {
                let unit = &self.units[(index ^ i32::MIN) as u32 as usize];
                let radius = unit.radius;
                let distance = sq_distance(entity.x, entity.y, unit.x, unit.y);
                let reach = base.max(contact + radius);
                if distance > i64::from(reach).pow(2) {
                    return;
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
            },
        );
    }

    pub fn moved(&mut self, row: usize, actor: &Entity) {
        let pose = &mut self.poses[row];
        *pose = Pose::read(actor, pose.radius);
        self.animals.record(row as i32, actor.x, actor.y);
    }

    pub fn overlaps(&self, origin: usize, goal: &Vec2i, spacing: i32) -> bool {
        let radius = self.poses[origin].radius;
        self.poses.iter().enumerate().any(|(row, other)| {
            if row == origin {
                return false;
            }
            let gap = if other.felled { CARCASS_GAP } else { spacing };
            let limit = i64::from(radius + other.radius + gap).pow(2);
            let touches = |p: &Vec2i| sq_distance(p.x, p.y, goal.x, goal.y) < limit;
            touches(&other.at) || other.next.as_ref().is_some_and(touches)
        })
    }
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

pub(super) fn separate(
    world: &mut World,
    animals: &[Animal],
    exclusions: &BTreeSet<usize>,
    area: &mut UnitArea,
) {
    let spatial = &mut area.animals;
    let max_radius = animals.iter().map(|a| a.radius).max().unwrap_or_default();
    spatial.finish();
    for (i, animal) in animals.iter().enumerate() {
        let a = world.entities.get(animal.id).expect("animal exists");
        if !animal.movable || a.action == Action::Attacking {
            continue;
        }
        let (mut rx, mut ry) = (0, 0);
        let a_part = (a.id as i32).wrapping_mul(137);
        spatial.visit_radius(
            a.x,
            a.y,
            animal.radius + max_radius + WILDLIFE_GAP,
            &mut area.candidates,
            |index| {
                if index as usize == i {
                    return;
                }
                let other = &animals[index as usize];
                let pose = &area.poses[index as usize];
                let b = &pose.at;
                let gap = if pose.felled {
                    CARCASS_GAP
                } else {
                    WILDLIFE_GAP
                };
                let angle = a_part.wrapping_add((other.id as i32).wrapping_mul(31)) % 360;
                let (x, y) = displacement(
                    a.x - b.x,
                    a.y - b.y,
                    animal.radius + other.radius + gap,
                    other.movable,
                    angle,
                );
                rx += x;
                ry += y;
            },
        );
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
            area.poses[i].at = next;
            break;
        }
    }
}
