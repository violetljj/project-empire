use empire_contracts::{
    generated::{AgeId, EntityActionState, EntityDef, EntityKind, SimEvent, Vec2i},
    map::MapEntityPlacement,
};
use serde_json::Value;

use crate::{
    engine::{Entity, Player, World},
    math::{atan2_milli_deg, milli_to_tile, tile_to_milli_center},
    nav::TravelProfile,
    rules::construction_power,
};

use super::{BuildingTiles, TileRect, city::cancel_orders, is_within_interact_reach};

pub(super) const AGE_NAMES: [&str; 4] = ["dark", "feudal", "castle", "imperial"];

pub(super) fn age_rank(age: AgeId) -> usize {
    match age {
        AgeId::Dark => 0,
        AgeId::Feudal => 1,
        AgeId::Castle => 2,
        AgeId::Imperial => 3,
    }
}

pub(super) fn age_id(age: &str) -> Option<AgeId> {
    match age {
        "dark" => Some(AgeId::Dark),
        "feudal" => Some(AgeId::Feudal),
        "castle" => Some(AgeId::Castle),
        "imperial" => Some(AgeId::Imperial),
        _ => None,
    }
}

pub(super) fn point(entity: &Entity) -> Vec2i {
    Vec2i {
        x: entity.x,
        y: entity.y,
    }
}

pub(super) fn construction_power_milli(
    world: &World,
    owner: i32,
    worker: &EntityDef,
    site: &EntityDef,
) -> i32 {
    if worker.kind != EntityKind::Unit || site.kind != EntityKind::Building {
        return 0;
    }
    world
        .builder_power_milli(owner, worker)
        .unwrap_or_else(|| construction_power(world, owner, worker, site) * 1000)
}

pub(super) fn tile_center(x: i32, y: i32) -> Vec2i {
    Vec2i {
        x: tile_to_milli_center(x) as i32,
        y: tile_to_milli_center(y) as i32,
    }
}

pub(super) fn facing(from: &Entity, to: &Entity) -> i32 {
    atan2_milli_deg(to.y.wrapping_sub(from.y), to.x.wrapping_sub(from.x))
}

pub(super) fn work_facing(from: &Entity, to: &Entity, def: &EntityDef) -> i32 {
    let Some(aim) =
        crate::nav::frontage::contact(&point(from), &point(to), footprint(to, def), &def.footprint)
    else {
        return facing(from, to);
    };
    atan2_milli_deg(aim.y - from.y, aim.x - from.x)
}

pub(super) fn present(entity: &Entity) -> bool {
    entity.action != EntityActionState::Dead && entity.garrisoned_in_id.is_none() && entity.hp > 0
}

pub(super) fn footprint(entity: &Entity, def: &EntityDef) -> (i32, i32) {
    (
        entity
            .footprint_tiles_x
            .or(def.footprint.tiles_x)
            .unwrap_or(1),
        entity
            .footprint_tiles_y
            .or(def.footprint.tiles_y)
            .unwrap_or(1),
    )
}

pub(super) fn building_rect(entity: &Entity, def: &EntityDef) -> Option<TileRect> {
    let (width, height) = footprint(entity, def);
    Some(TileRect {
        x: entity.tile_x?,
        y: entity.tile_y?,
        width,
        height,
    })
}

pub(super) fn index_buildings(world: &World) -> BuildingTiles {
    let mut tiles = BuildingTiles::default();
    for entity in world
        .entities
        .iter()
        .filter(|entity| entity.action != EntityActionState::Dead)
    {
        let def = world.get_def_for_entity(entity);
        if def.kind == EntityKind::Building
            && let Some(rect) = building_rect(entity, def)
        {
            tiles.track(entity.id, rect);
        }
    }
    tiles
}

pub(super) fn reach(world: &World, actor: &Entity, target: &Entity) -> bool {
    is_within_interact_reach(
        &point(actor),
        actor.action,
        world.get_def_for_entity(actor),
        &point(target),
        world.get_def_for_entity(target),
        (target.footprint_tiles_x, target.footprint_tiles_y),
    )
}

pub(super) fn profile(world: &World, actor: &Entity) -> TravelProfile<'static> {
    let footprint = &world.get_def_for_entity(actor).footprint;
    TravelProfile {
        mask: footprint.passability_mask,
        radius: footprint.radius_milli.unwrap_or(300),
        team: world.players.get(&actor.owner_id).map(|player| player.team),
        excluded_tiles: None,
    }
}

pub(super) fn basic_path(
    world: &World,
    start: &Vec2i,
    goal: &Vec2i,
    p: TravelProfile<'_>,
) -> Vec<Vec2i> {
    world.nav.find_path(start, goal, p.mask, None, p.team, true)
}

pub(super) fn placement(
    def_id: String,
    owner_id: i32,
    tile_x: i32,
    tile_y: i32,
) -> MapEntityPlacement {
    MapEntityPlacement {
        def_id,
        owner_id,
        tile_x,
        tile_y,
        facing_milli_deg: 0,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    }
}

pub(super) fn civ<'a>(world: &'a World, player: &Player) -> &'a Value {
    world
        .table_row("civilizations", &player.civ_id)
        .expect("validated civilization")
}

pub(super) fn table_number(row: Option<&Value>, name: &str) -> i32 {
    row.and_then(|value| value[name].as_i64())
        .unwrap_or_default() as i32
}

pub(super) fn row_contains(row: &Value, name: &str, value: &str) -> bool {
    row[name]
        .as_array()
        .is_some_and(|list| list.iter().any(|entry| entry.as_str() == Some(value)))
}

pub(super) fn hooks(row: &Value) -> impl Iterator<Item = &Value> {
    row["hooks"].as_array().into_iter().flatten()
}

pub(super) fn edict_effect(world: &World, owner: &Player, name: &str) -> i32 {
    let row = owner
        .active_edict_id
        .as_deref()
        .filter(|_| owner.active_edict_ticks > 0)
        .and_then(|id| world.table_row("edicts", id));
    table_number(row.map(|edict| &edict["effects"]), name)
}

pub(super) fn relocate(world: &mut World, id: u32, target: &Vec2i) {
    let z = world
        .map
        .elevation
        .get(
            world
                .nav
                .index(milli_to_tile(target.x), milli_to_tile(target.y)),
        )
        .copied()
        .unwrap_or(1)
        * 750;
    let Some(entity) = world.entities.get_mut(id) else {
        return;
    };
    entity.x = target.x;
    entity.y = target.y;
    entity.z = z;
    let passengers = entity.garrisoned_ids.clone();
    for passenger in passengers {
        if let Some(entity) = world.entities.get_mut(passenger) {
            entity.x = target.x;
            entity.y = target.y;
            entity.z = z;
        }
    }
}

pub(super) fn stop_route(entity: &mut Entity) {
    cancel_orders(entity);
    entity.replace_waypoints(Vec::new());
    if entity.action == EntityActionState::Moving {
        entity.action = EntityActionState::Idle;
    }
}

pub(super) fn emit_season_change(world: &mut World, season: super::SeasonClock) {
    world.events.push(SimEvent::SeasonChanged {
        tick: world.tick,
        season: season.season(),
        water_frozen: season.frozen(),
    });
}
