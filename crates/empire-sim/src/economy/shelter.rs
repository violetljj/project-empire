use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    DiplomaticStance, EntityActionState as Action, EntityKind, Vec2i,
};

use crate::{
    combat::is_entity_visible,
    engine::{Entity, World, can_interact, interaction_path},
    math::{StateHasher, milli_to_tile},
};

use super::{
    city::cancel_orders,
    gathering::{distance_sq, has_tag},
    is_inside_garrison,
    trade::complete,
    workers::Workers,
    world_helpers::point,
};

const SHELTER_SCAN: u32 = 10;
const SHELTER_CALM: u32 = 120;

#[derive(Clone, Copy)]
pub(super) struct ShelterSettings {
    pub scan: u32,
    pub calm: u32,
    pub danger: i32,
    pub release: i32,
    pub search: i32,
}

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
struct Refuge {
    members: Vec<u32>,
    safe_since: Option<u32>,
}

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub struct ShelterWatch {
    hits: BTreeMap<u32, u32>,
    refuges: Vec<(u32, Refuge)>,
}

pub fn note_shelter_hit(world: &mut World, entity_id: u32) {
    let Some(entity) = world.entities.get(entity_id) else {
        return;
    };
    if world
        .players
        .get(&entity.owner_id)
        .is_some_and(|player| player.auto_shelter_villagers)
        && has_tag(world.get_def_for_entity(entity), "villager")
    {
        let watch = world.shelter_watches.entry(entity.owner_id).or_default();
        watch.hits.insert(entity_id, world.tick);
    }
}

pub fn hash_auto_shelter(hasher: &mut StateHasher, watch: Option<&ShelterWatch>) {
    let Some(watch) = watch else {
        hasher.write_int(0);
        hasher.write_int(0);
        return;
    };
    hasher.write_int(watch.hits.len() as i32);
    for (&id, &hit) in &watch.hits {
        hasher.write_int(id as i32);
        hasher.write_int(hit as i32);
    }
    hasher.write_int(watch.refuges.len() as i32);
    let mut refuges: Vec<_> = watch.refuges.iter().collect();
    refuges.sort_unstable_by_key(|(id, _)| *id);
    for (id, refuge) in refuges {
        hasher.write_int(*id as i32);
        hasher.write_int(refuge.safe_since.map_or(-1, |tick| tick as i32));
        hasher.write_int(refuge.members.len() as i32);
        let mut members = refuge.members.clone();
        members.sort_unstable();
        for id in members {
            hasher.write_int(id as i32);
        }
    }
}

fn shelter_worker(world: &mut World, worker: u32, host: u32, waypoints: Vec<Vec2i>, revision: u32) {
    let worker = world
        .entities
        .get_mut(worker)
        .expect("candidate worker exists");
    worker.saved_job = if worker.action == Action::Building {
        worker.target_entity_id.map(|id| (Action::Building, id))
    } else {
        worker.gather_target_id.map(|id| (Action::Gathering, id))
    };
    cancel_orders(worker);
    worker.target_entity_id = None;
    worker.gather_target_id = None;
    worker.drop_off_target_id = None;
    worker.action = Action::Moving;
    worker.garrison_order = Some((host, revision));
    worker.replace_waypoints(waypoints);
}

fn restore_job(world: &mut World, workers: &mut Workers, id: u32) {
    let worker = world.entities.get_mut(id).expect("exiting worker exists");
    let saved = worker.saved_job.take();
    worker.action = Action::Idle;
    worker.replace_waypoints(Vec::new());
    let owner = worker.owner_id;
    let Some((action, target_id)) = saved else {
        return;
    };
    let Some(target) = world
        .entities
        .get(target_id)
        .filter(|target| target.action != Action::Dead)
    else {
        return;
    };
    if action == Action::Building {
        if target.is_complete || target.owner_id != owner {
            return;
        }
        let worker = world.entities.get_mut(id).expect("exiting worker exists");
        worker.target_entity_id = Some(target_id);
        worker.action = Action::Building;
    } else if target.resource_remaining.unwrap_or_default() > 0 {
        workers.refresh(world);
        workers.assign(world, id, Some(target_id));
    }
}

fn has_space(world: &World, host: &Entity, capacity: i32) -> i32 {
    let reserved = world
        .entities
        .iter()
        .filter(|worker| worker.garrison_order.is_some_and(|(id, _)| id == host.id))
        .count();
    capacity - (host.garrisoned_ids.len() + reserved) as i32
}

pub(super) fn town_bell(world: &mut World, workers: &mut Workers, owner: i32, id: u32, ring: bool) {
    let Some(host) = world
        .entities
        .get(id)
        .filter(|host| host.owner_id == owner && complete(host))
    else {
        return;
    };
    let def = world.get_def_for_entity(host);
    let Some(allowed) = def
        .garrison
        .as_ref()
        .filter(|_| has_tag(def, "town_center"))
    else {
        return;
    };
    if !ring {
        if !host.town_bell_active {
            return;
        }
        let mut residents = host.garrisoned_ids.clone();
        world
            .entities
            .get_mut(id)
            .expect("host exists")
            .town_bell_active = false;
        world.release_garrison(id, None);
        for entity in world.entities.iter_mut() {
            if entity.garrison_order.is_some_and(|(host, _)| host == id) {
                entity.garrison_order = None;
                residents.push(entity.id);
            }
        }
        for resident in residents {
            if world.entities.get(resident).is_some_and(|worker| {
                worker.action != Action::Dead && worker.garrisoned_in_id.is_none()
            }) {
                restore_job(world, workers, resident);
            }
        }
        return;
    }
    let space = has_space(world, host, allowed.capacity).max(0) as usize;
    let position = point(host);
    let mut nearby: Vec<_> = world
        .entities
        .iter()
        .filter_map(|worker| {
            if worker.owner_id != owner
                || worker.garrisoned_in_id.is_some()
                || !matches!(
                    worker.action,
                    Action::Idle | Action::Gathering | Action::Returning | Action::Building
                )
            {
                return None;
            }
            let distance = distance_sq(&point(worker), &position);
            let def = world.get_def_for_entity(worker);
            (distance <= 196_000_000
                && def.gatherer.is_some()
                && def
                    .tags
                    .iter()
                    .any(|tag| allowed.allowed_tags.contains(tag)))
            .then_some((distance, worker.id))
        })
        .collect();
    nearby.sort_unstable();
    world
        .entities
        .get_mut(id)
        .expect("host exists")
        .town_bell_active = true;
    for (_, worker) in nearby.into_iter().take(space) {
        shelter_worker(world, worker, id, Vec::new(), u32::MAX);
    }
}

fn dismiss(world: &mut World, workers: &mut Workers, owner: i32, host: u32, refuge: &mut Refuge) {
    let selected: BTreeSet<_> = refuge.members.iter().copied().collect();
    if world
        .entities
        .get(host)
        .is_some_and(|host| host.owner_id == owner)
    {
        world.release_garrison(host, Some(&selected));
    }
    refuge.members.retain(|&id| {
        let Some(worker) = world.entities.get_mut(id) else {
            return false;
        };
        if worker.garrisoned_in_id == Some(host) {
            return true;
        }
        if worker.owner_id != owner || worker.action == Action::Dead {
            return false;
        }
        let en_route = worker
            .garrison_order
            .is_some_and(|(building, _)| building == host);
        if en_route {
            worker.garrison_order = None;
        }
        if en_route || (worker.garrisoned_in_id.is_none() && worker.action == Action::Idle) {
            restore_job(world, workers, id);
        } else {
            worker.saved_job = None;
        }
        false
    });
}

pub(super) fn toggle(world: &mut World, workers: &mut Workers, player: i32, enabled: bool) {
    let Some(owner) = world.players.get_mut(&player) else {
        return;
    };
    owner.auto_shelter_villagers = enabled;
    if !enabled && let Some(mut watch) = world.shelter_watches.remove(&player) {
        for (id, refuge) in &mut watch.refuges {
            if !world
                .entities
                .get(*id)
                .is_some_and(|host| host.town_bell_active)
            {
                dismiss(world, workers, player, *id, refuge);
            }
        }
    }
}

fn refresh_threats(world: &World, threats: &mut Vec<u32>) {
    threats.clear();
    if world.treaty_remaining_ticks != 0 {
        return;
    }
    threats.extend(
        world
            .entities
            .roster(crate::engine::Roster::UnitsAndBuildings)
            .filter_map(|entity| {
                let def = world.get_def_for_entity(entity);
                (def.kind == EntityKind::Unit
                    && def.gatherer.is_none()
                    && def
                        .combat
                        .as_ref()
                        .is_some_and(|combat| !combat.weapons.is_empty())
                    && world
                        .residents
                        .as_ref()
                        .is_none_or(|city| city.is_threat(def)))
                .then_some(entity.id)
            }),
    );
}

fn danger(world: &World, threats: &[u32], owner: i32, at: &Vec2i, radius: i32) -> bool {
    let radius_sq = u128::from(radius.unsigned_abs()).pow(2);
    threats.iter().any(|&id| {
        let enemy = world
            .entities
            .get(id)
            .expect("shelter threat retains its ID");
        distance_sq(at, &point(enemy)) <= radius_sq
            && world.players.contains_key(&enemy.owner_id)
            && world.players[&owner].stance(enemy.owner_id) == DiplomaticStance::Enemy
            && complete(enemy)
            && !is_inside_garrison(enemy.garrisoned_in_id, enemy.mounted_on_wall_id)
            && world.is_visible(owner, milli_to_tile(enemy.x), milli_to_tile(enemy.y))
            && is_entity_visible(world, owner, enemy)
    })
}

fn update_refuges(
    world: &mut World,
    workers: &mut Workers,
    player: i32,
    watch: &mut ShelterWatch,
    settings: ShelterSettings,
    threats: &[u32],
) {
    watch.refuges.retain_mut(|(id, refuge)| {
        let Some(host) = world
            .entities
            .get(*id)
            .filter(|host| complete(host) && host.owner_id == player)
        else {
            dismiss(world, workers, player, *id, refuge);
            return !refuge.members.is_empty();
        };
        let ring = host.town_bell_active;
        let position = point(host);
        refuge.members.retain(|&member| {
            let Some(worker) = world.entities.get_mut(member) else {
                return false;
            };
            if worker.garrisoned_in_id == Some(*id)
                || worker.garrison_order.is_some_and(|(host, _)| host == *id)
            {
                return true;
            }
            if worker.owner_id == player && worker.saved_job.is_some() {
                if worker.action == Action::Idle && worker.garrisoned_in_id.is_none() {
                    restore_job(world, workers, member);
                } else {
                    worker.saved_job = None;
                }
            }
            false
        });
        if ring || danger(world, threats, player, &position, settings.release) {
            refuge.safe_since = None;
        } else {
            let safe = *refuge.safe_since.get_or_insert(world.tick);
            if world.tick - safe >= settings.calm {
                dismiss(world, workers, player, *id, refuge);
            }
        }
        !refuge.members.is_empty()
    });
}

fn find_refuges(
    world: &mut World,
    owner: i32,
    watch: &mut ShelterWatch,
    settings: ShelterSettings,
    threats: &[u32],
) {
    watch
        .hits
        .retain(|_, tick| world.tick.saturating_sub(*tick) <= settings.scan);
    let mut spaces: BTreeMap<_, _> = world
        .entities
        .iter()
        .filter_map(|host| {
            if !complete(host) || host.owner_id != owner || host.town_bell_active {
                return None;
            }
            let def = world.get_def_for_entity(host);
            let capacity = def.garrison.as_ref()?.capacity;
            (def.kind == EntityKind::Building
                && (world.residents.is_some()
                    || def
                        .tags
                        .iter()
                        .any(|tag| matches!(tag.as_str(), "town_center" | "tower" | "outpost"))))
            .then(|| (host.id, has_space(world, host, capacity)))
        })
        .collect();
    if spaces.is_empty() {
        return;
    }
    let villagers: Vec<_> = world
        .entities
        .iter()
        .filter(|worker| {
            if worker.owner_id != owner
                || worker.garrisoned_in_id.is_some()
                || worker.garrison_order.is_some()
                || worker.action == Action::Dead
            {
                return false;
            }
            let def = world.get_def_for_entity(worker);
            def.gatherer.is_some()
                && world.residents.as_ref().map_or_else(
                    || has_tag(def, "villager"),
                    |city| city.seeks_shelter(worker.id),
                )
                && (watch.hits.contains_key(&worker.id)
                    || danger(world, threats, owner, &point(worker), settings.danger))
        })
        .map(|worker| worker.id)
        .collect();
    for id in villagers {
        let worker = world.entities.get(id).expect("villager exists");
        let def = world.get_def_for_entity(worker);
        let mut candidates: Vec<_> = spaces
            .iter()
            .filter(|(_, capacity)| **capacity > 0)
            .filter_map(|(&id, _)| {
                let host = world.entities.get(id).expect("refuge exists");
                let host_def = world.get_def_for_entity(host);
                let distance = distance_sq(&point(worker), &point(host));
                let allowed = host_def.garrison.as_ref().is_some_and(|garrison| {
                    garrison
                        .allowed_tags
                        .iter()
                        .any(|tag| def.tags.contains(tag))
                });
                (distance <= u128::from(settings.search.unsigned_abs()).pow(2) && allowed)
                    .then_some((distance, id))
            })
            .collect();
        candidates.sort_unstable();
        for (_, host_id) in candidates {
            let host = world.entities.get(host_id).expect("refuge exists");
            let adjacent = can_interact(world, worker, host);
            let route = if adjacent {
                Vec::new()
            } else {
                interaction_path(world, worker, host)
            };
            if !adjacent && route.is_empty() {
                continue;
            }
            shelter_worker(world, id, host_id, route, world.nav.revision);
            if let Some((_, refuge)) = watch.refuges.iter_mut().find(|(site, _)| *site == host_id) {
                refuge.members.push(id);
            } else {
                watch.refuges.push((
                    host_id,
                    Refuge {
                        members: vec![id],
                        safe_since: None,
                    },
                ));
            }
            *spaces.get_mut(&host_id).expect("refuge exists") -= 1;
            break;
        }
    }
}

pub(super) fn step(world: &mut World, workers: &mut Workers, threats: &mut Vec<u32>) {
    let owners: Vec<_> = world
        .players
        .values()
        .filter(|owner| owner.auto_shelter_villagers && !owner.defeated)
        .map(|owner| owner.player_id)
        .collect();
    let settings = world.residents.as_ref().map_or(
        ShelterSettings {
            scan: SHELTER_SCAN,
            calm: SHELTER_CALM,
            danger: 5_000,
            release: 12_000,
            search: 14_000,
        },
        |city| city.shelter_settings(),
    );
    let scan = world.tick.is_multiple_of(settings.scan);
    if owners.iter().any(|owner| {
        scan || world
            .shelter_watches
            .get(owner)
            .is_some_and(|watch| !watch.refuges.is_empty())
    }) {
        // Shelter changes garrison state, so danger checks it live for each query.
        refresh_threats(world, threats);
    }
    for player in owners {
        let mut watch = world.shelter_watches.remove(&player).unwrap_or_default();
        if scan || !watch.refuges.is_empty() {
            update_refuges(world, workers, player, &mut watch, settings, threats);
            if scan {
                find_refuges(world, player, &mut watch, settings, threats);
            }
        }
        world.shelter_watches.insert(player, watch);
    }
}
