use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

use empire_contracts::generated::{
    DesktopEntityActivity as Activity, EntityActionState, EntityDef, EntityKind, RevealMode,
    SIM_TPS, SimEvent,
};
use empire_sim::{
    engine::{Entity, World},
    math::atan2_milli_deg,
};

use super::runner::{ActorLook, BuildingLoss, EntityView};

const DEATH_TICKS: u32 = SIM_TPS * 2;

// The order is not the pose. Workers keep their job on the road to the next
// load; a pursuer can keep Attacking until it gets within reach. The sim
// clears the approach path before doing work or releasing a strike.
fn visible_activity(action: EntityActionState, approaching: bool) -> Activity {
    match action {
        EntityActionState::Attacking
        | EntityActionState::Gathering
        | EntityActionState::Building
        | EntityActionState::Repairing
            if approaching =>
        {
            Activity::Move
        }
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
    }
}

#[test]
fn the_route_to_a_target_is_not_a_hit_or_a_work_cycle() {
    use EntityActionState::*;
    for (order, at_target) in [
        (Attacking, Activity::Attack),
        (Gathering, Activity::Gather),
        (Building, Activity::Build),
        (Repairing, Activity::Build),
    ] {
        assert_eq!(visible_activity(order, true), Activity::Move);
        assert_eq!(visible_activity(order, false), at_target);
    }
    assert_eq!(visible_activity(Dead, true), Activity::Death);
    assert_eq!(visible_activity(Returning, false), Activity::Move);
}

pub(super) fn project(entity: &Entity, definition: &EntityDef, model_index: u32) -> EntityView {
    let activity = visible_activity(entity.action, !entity.waypoints.is_empty());
    // Back sockets are for gathered goods. A trade preference is public,
    // but a wagon's loaded state belongs only to its owner's PlayerView.
    let carrying = entity.carry_type.filter(|_| entity.carry_amount > 0);
    EntityView {
        id: entity.id,
        regiment_id: None,
        owner_id: entity.owner_id,
        model_index,
        x: entity.x,
        y: entity.y,
        z: entity.z,
        radius_milli: definition.footprint.radius_milli.unwrap_or_else(|| {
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
                * 500
        }),
        facing_milli_deg: entity.facing_milli_deg,
        activity,
        hp_permille: permille(entity.hp, entity.max_hp),
        build_permille: construction_progress(entity, definition),
        carrying,
        work_role: entity.villager_role,
        load_percent: definition.gatherer.as_ref().map_or(0, |g| {
            (entity.carry_amount.saturating_mul(100) / g.carry_capacity.max(1)).clamp(0, 100) as u8
        }),
        death_tick: None,
        look: ActorLook::Plain,
    }
}

pub(super) fn building_look(world: &World, entity: &Entity, definition: &EntityDef) -> ActorLook {
    if definition.kind != EntityKind::Building {
        if let Some(state) = entity.siege_deployment.as_deref() {
            let left = entity
                .siege_transition_tick
                .unwrap_or_default()
                .saturating_sub(world.tick as i32);
            return brace_look(state, left);
        }
        return ActorLook::Plain;
    }
    if let Some(stage) = world.temple_appearance_stage(entity) {
        ActorLook::Stage(stage)
    } else if world.foundry_appearance_cold(entity) {
        ActorLook::Cold
    } else if (definition.footprint.quarter_turn == Some(true)
        || definition.footprint.arcade_width.is_some())
        && let Some(model) = world.definition(entity.owner_id, &entity.def_id)
    {
        // get_def_for_entity already contains the transposed/legacy site.
        // Only the owner's unturned template describes the source artwork.
        let site = entity.footprint_tiles_x.zip(entity.footprint_tiles_y);
        court_look(world, model, site)
    } else {
        ActorLook::Plain
    }
}

// Match combat/siege.rs. The host exposes only a physical silhouette; no
// simulation-side timetable or private opponent intent reaches the client.
fn brace_look(state: &str, left: i32) -> ActorLook {
    let open = match state {
        "unpacking" => (15 - left.clamp(0, 15)) * 255 / 15,
        "packing" => left.clamp(0, 12) * 255 / 12,
        "deployed" => 255,
        _ => return ActorLook::Plain,
    };
    ActorLook::Emplacement(open as u8)
}

#[test]
fn only_the_observed_leg_position_crosses_the_view_boundary() {
    assert_eq!(brace_look("unpacking", 15), ActorLook::Emplacement(0));
    assert_eq!(brace_look("unpacking", 5), brace_look("packing", 8));
    assert_eq!(brace_look("packing", 12), brace_look("deployed", -1));
    assert_eq!(brace_look("packing", 0), ActorLook::Emplacement(0));
    assert_eq!(brace_look("unknown", 0), ActorLook::Plain);
}

/// A turnable plot always carries its chosen rectangle on the live entity.
/// Before turns were supported, the same building occupied the base plan.
pub(super) fn court_look(
    world: &World,
    definition: &EntityDef,
    site: Option<(i32, i32)>,
) -> ActorLook {
    let plan = &definition.footprint;
    let street = site.filter(|&rectangle| empire_sim::engine::plots::open(plan, rectangle));
    if plan.quarter_turn != Some(true) && street.is_none() {
        return ActorLook::Plain;
    }
    let site = site.or_else(|| {
        let base = &world.base_defs.get(&definition.id)?.footprint;
        base.tiles_x.zip(base.tiles_y)
    });
    let dims = |(x, y): (i32, i32)| match (u8::try_from(x), u8::try_from(y)) {
        (Ok(w), Ok(h)) if w > 0 && h > 0 => Some([w, h]),
        _ => None,
    };
    match (
        site.and_then(dims),
        street
            .map(|(w, h)| (w.max(h), w.min(h)))
            .or_else(|| plan.tiles_x.zip(plan.tiles_y))
            .and_then(dims),
    ) {
        (Some(site), Some(model)) => ActorLook::Court {
            site,
            model,
            passage: street.is_some(),
        },
        _ => ActorLook::Plain,
    }
}

/// Only an anchor already in the sorted live projection can reveal a prisoner;
/// neither remembered temples nor the prisoner's own saved position count.
pub(super) fn append_captives(
    world: &World,
    models: &BTreeMap<String, u32>,
    out: &mut Vec<EntityView>,
) -> bool {
    let live_count = out.len();
    let mut rows: BTreeMap<u32, (EntityView, Vec<EntityView>)> = BTreeMap::new();
    for (id, owner, former_owner, anchor_id, kneeling) in world.captive_appearance_records() {
        let Ok(index) = out[..live_count].binary_search_by_key(&anchor_id, |actor| actor.id) else {
            continue;
        };
        let anchor = out[index];
        let Some(unit) = world.entities.get(id).filter(|unit| unit.hp > 0) else {
            continue;
        };
        let mut actor = project(unit, world.get_def_for_entity(unit), models[&unit.def_id]);
        actor.look = ActorLook::Captive {
            kneeling,
            former_owner,
        };
        actor.owner_id = owner;
        actor.activity = Activity::Idle;
        actor.carrying = None;
        if kneeling {
            rows.entry(anchor_id)
                .or_insert_with(|| (anchor, Vec::new()))
                .1
                .push(actor);
        } else {
            position_captive(&mut actor, &anchor, -600, 0);
            actor.facing_milli_deg = anchor.facing_milli_deg;
            if anchor.activity == Activity::Move {
                actor.activity = Activity::Move;
            }
            out.push(actor);
        }
    }
    for (temple, prisoners) in rows.into_values() {
        // The registry iterates captive IDs in order, so the line is stable between ticks.
        let half_span = (prisoners.len() as i64 - 1) * 350;
        let forward = i64::from(temple.radius_milli) + 350;
        for (slot, mut actor) in prisoners.into_iter().enumerate() {
            let side = slot as i64 * 700 - half_span;
            position_captive(&mut actor, &temple, forward, side);
            actor.facing_milli_deg = atan2_milli_deg(temple.y - actor.y, temple.x - actor.x);
            out.push(actor);
        }
    }
    out.len() != live_count
}

fn position_captive(actor: &mut EntityView, anchor: &EntityView, forward: i64, side: i64) {
    // Simulation facing is +x at 0°, +y at 90°. Keep offsets in millitiles.
    let (sin, cos) = (f64::from(anchor.facing_milli_deg) / 1_000.0)
        .to_radians()
        .sin_cos();
    actor.x = anchor.x + (cos * forward as f64 - sin * side as f64).round() as i32;
    actor.y = anchor.y + (sin * forward as f64 + cos * side as f64).round() as i32;
    actor.z = anchor.z;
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
    losses: &mut Arc<Vec<BuildingLoss>>,
    world: &World,
    events: &[SimEvent],
    viewer: i32,
    models: &BTreeMap<String, u32>,
    previous_live: &[u32],
) {
    corpses.retain(|_, actor| {
        actor
            .death_tick
            .is_some_and(|tick| world.tick.saturating_sub(tick) <= DEATH_TICKS)
    });
    let expired = losses.partition_point(|loss| world.tick.saturating_sub(loss.tick) > SIM_TPS);
    if expired > 0 {
        Arc::make_mut(losses).drain(..expired);
    }
    // The decisive strike precedes PlayerDefeated. Cleanup afterwards can
    // also remove buildings which fired or took nonlethal damage this tick.
    let mut defeated = BTreeSet::new();
    for event in events {
        if let SimEvent::PlayerDefeated { player_id, .. } = event {
            defeated.insert(*player_id);
            continue;
        }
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
        if !death_visible(world, viewer, entity) {
            continue;
        }
        let definition = world.get_def_for_entity(entity);
        if definition.kind == EntityKind::Unit {
            let mut actor = project(entity, definition, model_index);
            actor.carrying = None;
            actor.death_tick = Some(*tick);
            corpses.insert(*entity_id, actor);
        } else if definition.kind == EntityKind::Building
            // Deletions, cancellations and wall replacements run before combat;
            // camp transformations don't emit a death. Never infer a loss from
            // a missing actor or reveal an unseen death when a scout arrives.
            && entity.last_combat_tick == Some(*tick as i32)
            && !defeated.contains(&entity.owner_id)
            && (!super::last_seen::tracks_sight(world, viewer)
                || previous_live.binary_search(entity_id).is_ok())
        {
            Arc::make_mut(losses).push(BuildingLoss {
                id: *entity_id,
                tick: *tick,
            });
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
