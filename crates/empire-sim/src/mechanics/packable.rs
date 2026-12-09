use empire_contracts::generated::{
    DesktopCampState, DesktopCampStatePhase, EntityKind, SimEvent, Vec2i,
};

use crate::{economy::credit, engine::World, math::StateHasher};

use super::{Mechanics, age, herd, influence, rules};

#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct Camp {
    building: String,
    wagon: String,
    owner: i32,
    phase: Phase,
}

#[derive(Clone, Copy, serde::Deserialize, serde::Serialize)]
enum Phase {
    Packing { at: u32 },
    Packed,
    Unpacking { at: u32, x: i32, y: i32 },
}

pub(crate) fn packed(world: &World, id: u32) -> bool {
    world
        .mechanics
        .as_ref()
        .and_then(|state| state.packed.get(&id))
        .is_some_and(|camp| !matches!(camp.phase, Phase::Packing { .. }))
}

pub(crate) fn packing(world: &World, id: u32) -> bool {
    world
        .mechanics
        .as_ref()
        .and_then(|state| state.packed.get(&id))
        .is_some_and(|camp| matches!(camp.phase, Phase::Packing { .. }))
}

pub(super) fn count(world: &World, owner: i32, state: &Mechanics) -> i32 {
    state
        .packed
        .iter()
        .filter(|&(id, camp)| {
            camp.owner == owner
                && !matches!(camp.phase, Phase::Packing { .. })
                && world.entities.get(*id).is_some_and(|wagon| wagon.hp > 0)
        })
        .count() as i32
}

pub(super) fn pack(world: &mut World, owner: i32, id: u32) {
    let Some(site) = world
        .entities
        .get(id)
        .filter(|site| site.is_complete && site.hp > 0 && site.owner_id == owner)
    else {
        return;
    };
    let Some(recipe) = rules(world, owner)
        .and_then(|rules| rules.mechanics.packable.as_ref())
        .and_then(|rule| {
            rule.recipes
                .iter()
                .find(|recipe| recipe.building_def_id == site.def_id)
        })
    else {
        return;
    };
    let camp = Camp {
        building: recipe.building_def_id.clone(),
        wagon: recipe.wagon_def_id.clone(),
        owner,
        phase: Phase::Packing {
            at: world.tick.saturating_add(recipe.pack_ticks as u32),
        },
    };
    world
        .mechanics
        .as_mut()
        .expect("packing enabled")
        .packed
        .entry(id)
        .or_insert(camp);
}

pub(super) fn unpack(world: &mut World, owner: i32, id: u32, x: i32, y: i32) {
    let Some(camp) = world
        .mechanics
        .as_ref()
        .and_then(|state| state.packed.get(&id))
        .filter(|camp| camp.owner == owner && matches!(camp.phase, Phase::Packed))
    else {
        return;
    };
    if !fits(world, id, camp, x, y) {
        return;
    }
    let Some(recipe) = rules(world, owner)
        .and_then(|rules| rules.mechanics.packable.as_ref())
        .and_then(|rule| {
            rule.recipes
                .iter()
                .find(|recipe| recipe.building_def_id == camp.building)
        })
    else {
        return;
    };
    let at = world.tick.saturating_add(recipe.unpack_ticks as u32);
    let unit = world.entities.get_mut(id).expect("checked wagon");
    unit.replace_waypoints(Vec::new());
    unit.cancel_march();
    unit.action = empire_contracts::generated::EntityActionState::Idle;
    world
        .mechanics
        .as_mut()
        .expect("packing enabled")
        .packed
        .get_mut(&id)
        .expect("wagon state exists")
        .phase = Phase::Unpacking { at, x, y };
}

fn fits(world: &World, id: u32, camp: &Camp, x: i32, y: i32) -> bool {
    let Some(wagon) = world
        .entities
        .get(id)
        .filter(|wagon| wagon.hp > 0 && wagon.owner_id == camp.owner && wagon.def_id == camp.wagon)
    else {
        return false;
    };
    let Some(building) = world.definition(camp.owner, &camp.building) else {
        return false;
    };
    let width = building.footprint.tiles_x.unwrap_or(1);
    let height = building.footprint.tiles_y.unwrap_or(1);
    if !world
        .nav
        .can_place_building(x, y, width, height, building.footprint.placement_rule)
    {
        return false;
    }
    let dx = i64::from(wagon.x) - (i64::from(x) * 1000 + i64::from(width) * 500);
    let dy = i64::from(wagon.y) - (i64::from(y) * 1000 + i64::from(height) * 500);
    if dx * dx + dy * dy > 3000_i64.pow(2) {
        return false;
    }
    let rect = crate::economy::TileRect {
        x,
        y,
        width,
        height,
    };
    !crate::economy::blocked_by_treaty(world, camp.owner, rect, building)
        && influence::can_build(world, camp.owner, &camp.building, rect)
        && !world.entities.iter().any(|e| {
            if e.id == id || e.hp <= 0 || e.garrisoned_in_id.is_some() {
                return false;
            }
            let def = world.get_def_for_entity(e);
            let left = e.tile_x.unwrap_or(e.x.div_euclid(1000));
            let top = e.tile_y.unwrap_or(e.y.div_euclid(1000));
            let right = left + e.footprint_tiles_x.or(def.footprint.tiles_x).unwrap_or(1);
            let bottom = top + e.footprint_tiles_y.or(def.footprint.tiles_y).unwrap_or(1);
            x < right && y < bottom && left < x + width && top < y + height
        })
}

pub(crate) fn views(
    world: &World,
    viewer: i32,
    visible: impl Fn(u32) -> bool,
) -> Vec<(u32, DesktopCampState, Vec<Vec2i>)> {
    let Some(state) = &world.mechanics else {
        return Vec::new();
    };
    state
        .packed
        .iter()
        .filter_map(|(&id, camp)| {
            let entity = world
                .entities
                .get(id)
                .filter(|e| e.hp > 0 && e.owner_id == camp.owner)?;
            if !visible(id) {
                return None;
            }
            let recipe = rules(world, camp.owner)?
                .mechanics
                .packable
                .as_ref()?
                .recipes
                .iter()
                .find(|recipe| recipe.building_def_id == camp.building)?;
            let progress = |at: u32, ticks: i32| {
                let duration = ticks.max(1) as u32;
                let elapsed = duration.saturating_sub(at.saturating_sub(world.tick));
                (u64::from(elapsed) * 1_000 / u64::from(duration)) as i32
            };
            let (phase, permille) = match camp.phase {
                Phase::Packing { at } => (
                    DesktopCampStatePhase::Packing,
                    progress(at, recipe.pack_ticks),
                ),
                Phase::Packed => (DesktopCampStatePhase::Packed, 1_000),
                Phase::Unpacking { at, .. } => (
                    DesktopCampStatePhase::Unpacking,
                    progress(at, recipe.unpack_ticks),
                ),
            };
            let mut tiles = Vec::new();
            if phase == DesktopCampStatePhase::Packed
                && viewer == camp.owner
                && let Some(building) = world.definition(viewer, &camp.building)
            {
                let left = (i64::from(entity.x)
                    - i64::from(building.footprint.tiles_x.unwrap_or(1)) * 500)
                    .div_euclid(1_000) as i32;
                let top = (i64::from(entity.y)
                    - i64::from(building.footprint.tiles_y.unwrap_or(1)) * 500)
                    .div_euclid(1_000) as i32;
                // This square covers the three-tile range. The authoritative check filters it.
                for y in top - 3..=top + 3 {
                    for x in left - 3..=left + 3 {
                        if fits(world, id, camp, x, y) {
                            tiles.push(Vec2i { x, y });
                        }
                    }
                }
            }
            Some((
                id,
                DesktopCampState {
                    phase,
                    permille,
                    building_def_id: camp.building.clone(),
                },
                tiles,
            ))
        })
        .collect()
}

fn refund_queue(world: &mut World, id: u32, owner: i32) {
    let Some(site) = world.entities.get_mut(id) else {
        return;
    };
    let queue = std::mem::take(&mut site.production_queue);
    let payments = std::mem::take(&mut site.production_payments);
    for (payer, payment) in payments.into_iter().flatten() {
        if let Some(seat) = world.players.get_mut(&payer) {
            credit(&mut seat.resources, &payment);
        }
    }
    for item in queue {
        age::refund(world, owner, &item);
    }
    herd::clear_orders(world, id);
}

pub(super) fn step(world: &mut World) {
    let mut camps =
        std::mem::take(&mut world.mechanics.as_mut().expect("mechanics enabled").packed);
    camps.retain(|&id, camp| {
        let Some(site) = world
            .entities
            .get(id)
            .filter(|site| site.hp > 0 && site.owner_id == camp.owner)
        else {
            return false;
        };
        let owner = camp.owner;
        match camp.phase {
            Phase::Packing { at } if at <= world.tick => {
                if world.get_def_for_entity(site).kind != EntityKind::Building
                    || site.def_id != camp.building
                {
                    return false;
                }
                let center = (site.x.div_euclid(1000), site.y.div_euclid(1000));
                let nav = &world.nav;
                let cell = nav.index(center.0, center.1);
                let mask = world
                    .definition(owner, &camp.wagon)
                    .expect("camp recipe wagon")
                    .footprint
                    .passability_mask;
                // A coastal building may be centred on water. Launch the land wagon
                // from the nearest shore instead of leaving it stuck under the old dock.
                let tile = if crate::nav::terrain_passability(world.map.terrain[cell]) & mask != 0
                    || (nav.is_bridge_tile(cell) || nav.is_winter_ice(cell))
                        && mask & crate::nav::LAND != 0
                {
                    center
                } else if let Some(land) = nav.find_nearest_walkable_tile(
                    center.0,
                    center.1,
                    mask,
                    world.map.width.max(world.map.height),
                    world.players.get(&owner).map(|seat| seat.team),
                ) {
                    (land.x, land.y)
                } else {
                    return false;
                };
                refund_queue(world, id, owner);
                world.release_garrison(id, None);
                if !world
                    .entities
                    .get(id)
                    .expect("site was alive")
                    .garrisoned_ids
                    .is_empty()
                {
                    return true;
                }
                crate::combat::drop_held_relics(world, id);
                if !world.transform_camp(id, &camp.wagon, tile) {
                    return false;
                }
                camp.phase = Phase::Packed;
                world.events.push(SimEvent::BuildingPacked {
                    tick: world.tick,
                    player_id: owner,
                    entity_id: id,
                    building_def_id: camp.building.clone(),
                    wagon_def_id: camp.wagon.clone(),
                });
            }
            Phase::Unpacking { at, x, y } if at <= world.tick => {
                if fits(world, id, camp, x, y) && world.transform_camp(id, &camp.building, (x, y)) {
                    world.events.push(SimEvent::BuildingUnpacked {
                        tick: world.tick,
                        player_id: owner,
                        entity_id: id,
                        building_def_id: camp.building.clone(),
                        tile_x: x,
                        tile_y: y,
                    });
                    return false;
                }
                camp.phase = Phase::Packed;
            }
            _ => {}
        }
        true
    });
    world.mechanics.as_mut().expect("mechanics enabled").packed = camps;
}

pub(super) fn write_hash(state: &Mechanics, hash: &mut StateHasher) {
    hash.write_int(state.packed.len() as i32);
    for (&id, camp) in &state.packed {
        hash.write_int(id as i32);
        hash.write_int(camp.owner);
        hash.write_string(&camp.building);
        hash.write_string(&camp.wagon);
        let fields = match camp.phase {
            Phase::Packing { at } => [1, at as i32, 0, 0],
            Phase::Packed => [2, 0, 0, 0],
            Phase::Unpacking { at, x, y } => [3, at as i32, x, y],
        };
        for field in fields {
            hash.write_int(field);
        }
    }
}
