use std::collections::BTreeMap;

use empire_contracts::generated::{
    DesktopEntityActivity as Activity, EntityActionState, EntityDef, EntityKind, RevealMode,
    SIM_TPS, SimEvent,
};
use empire_sim::engine::{Entity, World};

use super::runner::EntityView;

const DEATH_TICKS: u32 = SIM_TPS * 2;

pub(super) fn project(entity: &Entity, definition: &EntityDef, model_index: u32) -> EntityView {
    let activity = match entity.action {
        EntityActionState::Idle | EntityActionState::Packing | EntityActionState::Unpacking => {
            Activity::Idle
        }
        EntityActionState::Moving | EntityActionState::Returning | EntityActionState::Trading => {
            Activity::Move
        }
        EntityActionState::Attacking => Activity::Attack,
        EntityActionState::Gathering => Activity::Gather,
        EntityActionState::Building | EntityActionState::Repairing => Activity::Build,
        EntityActionState::Dead => Activity::Death,
    };
    let carrying = if entity.carry_amount > 0 {
        entity.carry_type
    } else if entity.trade_gold_carried > 0 {
        entity.trade_cargo_resource
    } else {
        None
    };
    EntityView {
        id: entity.id,
        regiment_id: None,
        owner_id: entity.owner_id,
        model_index,
        x: entity.x,
        y: entity.y,
        z: entity.z,
        radius_milli: definition.footprint.radius_milli.unwrap_or(
            entity
                .footprint_tiles_x
                .or(definition.footprint.tiles_x)
                .unwrap_or(1)
                .max(
                    entity
                        .footprint_tiles_y
                        .or(definition.footprint.tiles_y)
                        .unwrap_or(1),
                )
                * 500,
        ),
        facing_milli_deg: entity.facing_milli_deg,
        activity,
        hp_permille: permille(entity.hp, entity.max_hp),
        build_permille: construction_progress(entity, definition),
        carrying,
        death_tick: None,
    }
}

pub(super) fn construction_progress(entity: &Entity, definition: &EntityDef) -> Option<i32> {
    (definition.kind == EntityKind::Building && !entity.is_complete).then(|| {
        permille(
            entity.construction_work_done,
            entity.construction_work_total,
        )
    })
}

pub(super) fn permille(value: i32, maximum: i32) -> i32 {
    if maximum <= 0 {
        return 0;
    }
    (i64::from(value.clamp(0, maximum)) * 1_000 / i64::from(maximum)) as i32
}

/// The simulation keeps dead entity slots for replay history. Freeze the
/// presentation data of an observed death for one death animation.
pub(super) fn update_deaths(
    corpses: &mut BTreeMap<u32, EntityView>,
    world: &World,
    viewer: i32,
    models: &BTreeMap<String, u32>,
) {
    corpses.retain(|_, actor| {
        actor
            .death_tick
            .is_some_and(|tick| world.tick.saturating_sub(tick) <= DEATH_TICKS)
    });
    for event in &world.events {
        let SimEvent::EntityDied {
            tick,
            entity_id,
            def_id,
            ..
        } = event
        else {
            continue;
        };
        let Some((entity, &model_index)) = world.entities.get(*entity_id).zip(models.get(def_id))
        else {
            continue;
        };
        let definition = world.get_def_for_entity(entity);
        if definition.kind == EntityKind::Unit && death_visible(world, viewer, entity) {
            let mut actor = project(entity, definition, model_index);
            actor.carrying = None;
            actor.death_tick = Some(*tick);
            corpses.insert(*entity_id, actor);
        }
    }
}

fn death_visible(world: &World, viewer: i32, entity: &Entity) -> bool {
    if viewer == -1 {
        return true;
    }
    if !world.players.contains_key(&viewer)
        || (entity.garrisoned_in_id.is_some() && entity.mounted_on_wall_id.is_none())
    {
        return false;
    }
    if world.mutually_allied(viewer, entity.owner_id) {
        return true;
    }
    let visible_tile = world.flags.reveal_mode == RevealMode::Visible
        || world.is_visible(
            viewer,
            entity.x.div_euclid(1_000),
            entity.y.div_euclid(1_000),
        );
    visible_tile
        && (!entity.stealthed || empire_sim::combat::is_entity_visible(world, viewer, entity))
}
