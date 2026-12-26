mod plots;
use super::{
    point, sq_distance, tagged,
    territory::{flee, territory},
    wildlife_neighbors::{self, UnitArea, WILDLIFE_GAP},
};
use crate::engine::{ByEntity, Entity, World};
use crate::math::{atan2_milli_deg, cos_deg_milli, milli_to_tile, sin_deg_milli};
use crate::nav::{LAND, TravelProfile, clear_sweep, exit_point, plan_route};
use empire_contracts::generated::{
    EntityActionState as Action, Vec2i, WildlifeBehaviorDefTemperament as Temperament,
};
pub(super) use plots::Plots;
use plots::grazing_exclusions;
use std::collections::{BTreeMap, BTreeSet};

pub(super) const STEP: i32 = 22;
const MIN_GRAZING_RADIUS: i32 = 380;
const HOME_RADIUS: i32 = 2200;
const MAX_GRAZING_STRIDE: i32 = 1600;

pub(super) struct Animal {
    pub id: u32,
    pub radius: i32,
    pub start: Vec2i,
    pub movable: bool,
    pub active: bool,
    pub nearest: Option<u32>,
    pub nearby_owner: Option<i32>,
    pub contacts: Vec<(u32, i32)>,
    pub pasture: Option<Vec2i>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Grazing {
    home: Vec2i,
    next_walk: u32,
}

// Only grazing timers and homes cross a save boundary. Do not carry the
// footprint of a blank spatial workspace in every saved system variant.
#[derive(serde::Deserialize, serde::Serialize)]
pub(super) struct SavedWildlife {
    grazing: BTreeMap<u32, Grazing>,
}

#[derive(Default)]
pub(super) struct Wildlife {
    grazing: ByEntity<Grazing>,
    space: UnitArea,
    animals: Vec<Animal>,
}

impl Wildlife {
    pub(super) fn save(&self) -> SavedWildlife {
        SavedWildlife {
            grazing: self.grazing.save(),
        }
    }

    pub(super) fn restore(saved: SavedWildlife) -> Self {
        Self {
            grazing: ByEntity::from_map(saved.grazing),
            ..Self::default()
        }
    }
}

pub(super) fn travel_profile<'a>(
    world: &World,
    e: &Entity,
    radius: i32,
    excluded: &'a BTreeSet<usize>,
) -> TravelProfile<'a> {
    TravelProfile {
        mask: LAND,
        radius: MIN_GRAZING_RADIUS.max(radius),
        team: world.players.get(&e.owner_id).map(|p| p.team),
        excluded_tiles: Some(excluded),
    }
}

fn round_millis(value: i32) -> i32 {
    (value + 500).div_euclid(1000)
}

pub(super) fn herd_offset(index: i32, count: i32) -> Vec2i {
    let pair = |angle, radius| Vec2i {
        x: round_millis(radius * cos_deg_milli(angle)),
        y: round_millis(radius * sin_deg_milli(angle)),
    };
    if count <= 1 {
        return Vec2i { x: 0, y: 0 };
    }
    if count <= 4 {
        return pair(360 * index / count + 20, 680);
    }
    if index == 0 {
        return Vec2i { x: 0, y: 0 };
    }
    let mut ring = 1;
    let mut slot = index - 1;
    while slot >= ring * 6 {
        slot -= ring * 6;
        ring += 1;
    }
    pair(
        360 * slot / (ring * 6) + if ring % 2 != 0 { 15 } else { 0 },
        ring * 940,
    )
}

/// Move animals without unit locomotion using ID-ordered herd slots.
pub fn move_herdables(world: &mut World, owner: i32, ids: &[u32], target: &Vec2i) {
    let herd = ids
        .iter()
        .copied()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .filter_map(|id| {
            let animal = world.entities.get(id)?;
            if animal.owner_id != owner || animal.action == Action::Dead || animal.resource_felled {
                return None;
            }
            let def = world.get_def_for_entity(animal);
            (def.locomotion.is_none() && tagged(def, "herdable"))
                .then_some((id, def.footprint.radius_milli.unwrap_or(0)))
        })
        .collect::<Vec<_>>();
    if herd.is_empty() {
        return;
    }
    let excluded = grazing_exclusions(world);
    let count = herd.len() as i32;
    for (index, (id, radius)) in herd.into_iter().enumerate() {
        let animal = world.entities.get(id).expect("herd roster retains IDs");
        let ground = travel_profile(world, animal, radius, &excluded);
        let base = world
            .nav
            .resolve_goal(target, ground.mask, ground.team)
            .and_then(|base| {
                if clear_sweep(&world.nav, &base, &base, ground) {
                    Some(base)
                } else {
                    exit_point(&world.nav, &base, ground, |_| true)
                }
            });
        let path = base.map_or_else(Vec::new, |base| {
            let offset = herd_offset(index as i32, count);
            let radius = sq_distance(offset.x, offset.y, 0, 0).isqrt() as i32;
            let mut goal = base.clone();
            if radius > 0 {
                let direction = atan2_milli_deg(offset.y, offset.x) / 1000;
                for turn in [0, 30, -30, 60, -60, 120, -120, 180] {
                    let angle = direction + turn;
                    let candidate = Vec2i {
                        x: base.x + round_millis(radius * cos_deg_milli(angle)),
                        y: base.y + round_millis(radius * sin_deg_milli(angle)),
                    };
                    if clear_sweep(&world.nav, &candidate, &candidate, ground) {
                        goal = candidate;
                        break;
                    }
                }
            }
            plan_route(&world.nav, &point(animal), &goal, ground, None)
        });
        let animal = world.entities.get_mut(id).expect("herd actor exists");
        animal.replace_waypoints(path);
        animal.action = if animal.waypoints.is_empty() {
            Action::Idle
        } else {
            Action::Moving
        };
    }
}

pub(super) fn within_pasture(point: &Vec2i, home: &Vec2i) -> bool {
    sq_distance(point.x, point.y, home.x, home.y) <= i64::from(HOME_RADIUS).pow(2)
}

pub(super) fn graze_hash(seed: u32, id: u32, tick: u32) -> u32 {
    let bits = seed ^ id.wrapping_mul(0x9e3779b1) ^ tick.wrapping_mul(0x85ebca6b);
    let mixed = (bits ^ (bits >> 16)).wrapping_mul(0x21f0aaad);
    mixed ^ (mixed >> 15)
}

pub(super) fn set_height_position(world: &mut World, id: u32, next: &Vec2i) {
    let tile = world
        .nav
        .index(milli_to_tile(next.x), milli_to_tile(next.y));
    let elevation = world.map.elevation[tile];
    let animal = world.entities.get_mut(id).expect("animal retains its slot");
    animal.x = next.x;
    animal.y = next.y;
    animal.z = elevation * 750;
}

pub(super) fn step_toward(
    world: &mut World,
    id: u32,
    goal: &Vec2i,
    speed: i32,
    profile: TravelProfile<'_>,
    pasture: Option<&Vec2i>,
) -> bool {
    let animal = world.entities.get(id).expect("animal exists");
    let (dx, dy) = (goal.x - animal.x, goal.y - animal.y);
    let squared = sq_distance(dx, dy, 0, 0);
    let length = squared.isqrt() + 1;
    let next = if squared <= i64::from(speed).pow(2) {
        goal.clone()
    } else {
        let advance = |delta| (i64::from(delta) * i64::from(speed) / length) as i32;
        Vec2i {
            x: animal.x + advance(dx),
            y: animal.y + advance(dy),
        }
    };
    if pasture.is_some_and(|home| !within_pasture(&next, home))
        || !clear_sweep(&world.nav, &point(animal), &next, profile)
    {
        return false;
    }
    let facing = atan2_milli_deg(next.y - animal.y, next.x - animal.x);
    set_height_position(world, id, &next);
    let animal = world.entities.get_mut(id).expect("animal exists");
    animal.action = Action::Moving;
    animal.facing_milli_deg = facing;
    true
}

impl Wildlife {
    pub fn step(&mut self, world: &mut World) {
        // Contact lists are scratch, not animal state. Reuse even when an
        // earlier animal left the roster and subsequent slots shifted.
        let mut wildlife = world
            .entities
            .roster(crate::engine::Roster::Wildlife)
            .filter(|e| e.resource_remaining != Some(0))
            .peekable();
        if wildlife.peek().is_none() {
            self.animals.clear();
            return;
        }
        let mut animals = std::mem::take(&mut self.animals);
        let mut len = 0;
        let excludes = self.space.rebuild(world);
        for e in wildlife {
            let mut contacts = animals
                .get_mut(len)
                .map(|a| std::mem::take(&mut a.contacts))
                .unwrap_or_default();
            contacts.clear();
            let mut entry = Animal {
                id: e.id,
                radius: world.actor_profile(e).radius,
                start: point(e),
                movable: false,
                active: false,
                nearest: None,
                nearby_owner: None,
                contacts,
                pasture: None,
            };
            self.space.observe(world, e, &mut entry);
            if len == animals.len() {
                animals.push(entry);
            } else {
                animals[len] = entry;
            }
            len += 1;
        }
        animals.truncate(len);
        for index in 0..animals.len() {
            self.step_animal(world, &mut animals, index, &excludes);
            let e = world
                .entities
                .get(animals[index].id)
                .expect("animal exists");
            self.space.moved(index, e);
        }
        wildlife_neighbors::separate(world, &animals, &excludes, &mut self.space);
        self.animals = animals;
        self.grazing.retain(|id, _| {
            world
                .entities
                .get(*id)
                .is_some_and(|e| e.action != Action::Dead && e.resource_remaining != Some(0))
        });
    }

    fn step_animal(
        &mut self,
        world: &mut World,
        animals: &mut [Animal],
        index: usize,
        excludes: &BTreeSet<usize>,
    ) {
        let entry = &animals[index];
        let id = entry.id;
        let animal = world.entities.get(id).expect("animal exists");
        let definition = world.get_def_for_entity(animal);
        let behavior = definition.wildlife_behavior.clone();
        let territorial = behavior.as_ref().is_some_and(|b| {
            matches!(
                b.temperament,
                Temperament::Aggressive | Temperament::Retaliatory
            )
        });
        let locomotion = definition.locomotion.is_some();
        let felled = animal.resource_felled;
        if let Some(owner) = entry.nearby_owner
            && owner != -1
            && owner != animal.owner_id
            && !felled
        {
            let animal = world.change_entity_owner(id, owner);
            animal.waypoints.clear();
            animal.action = Action::Idle;
        }
        let animal = world.entities.get(id).expect("animal exists");
        if felled || (!territorial && self.space.claimed.binary_search(&id).is_ok()) {
            if animal.waypoints.is_empty() && animal.action != Action::Moving {
                return;
            }
            let animal = world.entities.get_mut(id).expect("animal exists");
            animal.waypoints.clear();
            if animal.action == Action::Moving {
                animal.action = Action::Idle;
            }
            return;
        }
        let ground = travel_profile(world, animal, entry.radius, excludes);
        let nearest = entry.nearest;
        let wild = animal.owner_id == -1;
        animals[index].movable = !locomotion;
        if !wild && (locomotion || animal.waypoints.is_empty()) {
            return;
        }
        if wild && let Some(behavior) = &behavior {
            if territorial {
                territory(world, id, behavior, nearest, ground);
                return;
            }
            if behavior.temperament == Temperament::Timid
                && let Some(threat) = nearest
            {
                flee(
                    world,
                    id,
                    threat,
                    behavior.chase_speed_milli_per_tick,
                    ground,
                );
                self.grazing.remove(&id);
                return;
            }
        }
        self.step_graze(world, animals, index, wild, ground);
    }

    fn step_graze(
        &mut self,
        world: &mut World,
        animals: &mut [Animal],
        index: usize,
        wild: bool,
        ground: TravelProfile<'_>,
    ) {
        let entry = &animals[index];
        let id = entry.id;
        let seed = world.config.seed as u32;
        let animal = world.entities.get(id).expect("animal exists");
        let state = wild.then(|| {
            self.grazing.get_or_insert_with(id, || Grazing {
                home: point(animal),
                next_walk: world.tick + graze_hash(seed, id, 0) % 12,
            })
        });
        let home = state.as_ref().map(|state| state.home.clone());
        let radius = entry.radius;
        let active = entry.active;
        animals[index].pasture.clone_from(&home);
        if let Some(state) = state
            && animal.waypoints.is_empty()
        {
            let rested = animal.hp == animal.max_hp;
            let start = point(animal);
            if animal.action != Action::Idle {
                world.entities.get_mut(id).expect("animal exists").action = Action::Idle;
            }
            if world.tick < state.next_walk || (!active && rested && world.tick % 4 != id % 4) {
                return;
            }
            let roll = graze_hash(seed, id, world.tick);
            state.next_walk = world.tick + 80 + (roll >> 16) % 61;
            let stride = 800 + ((roll >> 8) % (MAX_GRAZING_STRIDE - 799) as u32) as i32;
            let angle = (roll % 360) as i32;
            for turn in (0..360).step_by(45) {
                let angle = angle + turn;
                let goal = Vec2i {
                    x: start.x + round_millis(stride * cos_deg_milli(angle)),
                    y: start.y + round_millis(stride * sin_deg_milli(angle)),
                };
                if within_pasture(&goal, &state.home)
                    && clear_sweep(&world.nav, &start, &goal, ground)
                    && !self.space.overlaps(index, &goal, WILDLIFE_GAP + 20)
                {
                    world
                        .entities
                        .get_mut(id)
                        .expect("animal exists")
                        .replace_waypoints(vec![goal]);
                    break;
                }
            }
        }
        let animal = world.entities.get(id).expect("animal exists");
        let Some(goal) = animal.waypoints.first().cloned() else {
            return;
        };
        let crowded = home.is_some()
            && animal.waypoints.len() == 1
            && sq_distance(animal.x, animal.y, goal.x, goal.y)
                <= i64::from(radius * 2 + 260).pow(2)
            && self.space.overlaps(index, &goal, WILDLIFE_GAP - 20);
        let advanced = !crowded && step_toward(world, id, &goal, STEP, ground, home.as_ref());
        let animal = world.entities.get_mut(id).expect("animal exists");
        if !advanced {
            animal.waypoints.clear();
        } else if point(animal) == goal {
            animal.waypoints.remove(0);
        }
        animal.action = if animal.waypoints.is_empty() {
            Action::Idle
        } else {
            Action::Moving
        };
    }
}
