use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, EntityKind, FormationType, Vec2i,
};

use super::jobs::{Crews, job_path, job_target, position};
use super::state::Motion;
use crate::combat::hold_siege_position;
use crate::economy::seasonal_movement_pct;
use crate::engine::{Entity, World};
use crate::math::milli_to_tile;
use crate::nav::work::sq;
use crate::nav::{
    AIR, LAND, MarchPlanner, NavGrid, OrcaAgent, SpatialHashGrid, TravelProfile, clear_sweep,
    exit_point, hull_separation_radius,
};
use crate::rules::{ability_effects, edict_effects};

mod relief;
#[cfg(test)]
mod tests;

pub(super) struct AgentSetup {
    pub a: OrcaAgent,
    pub profile: TravelProfile<'static>,
}

fn sweep_changed(nav: &NavGrid, since: i32, a: &Vec2i, b: &Vec2i, r: i32) -> bool {
    nav.area_revision(
        a.x.min(b.x) - r,
        a.y.min(b.y) - r,
        a.x.max(b.x) + r,
        a.y.max(b.y) + r,
    ) as i32
        > since
}

pub(super) fn prepare_body(
    world: &mut World,
    march: &mut MarchPlanner,
    m: &mut Motion,
    spatial: &SpatialHashGrid,
    crews: &Crews,
    id: u32,
) -> Option<AgentSetup> {
    let e = world.entities.get(id)?;
    let def = world.get_def_for_entity(e);
    let base = def.locomotion.as_ref()?.speed_milli_per_tick;
    if base == 0 {
        return None;
    }
    let owner = world.players.get(&e.owner_id);
    let p = TravelProfile {
        mask: def.footprint.passability_mask,
        team: owner.map(|p| p.team),
        radius: def.footprint.radius_milli.unwrap_or(300),
        excluded_tiles: None,
    };
    let radius = hull_separation_radius(Some(p.radius), p.mask);
    let mut speed = effective_speed(
        world,
        e,
        def,
        base,
        owner.is_some_and(|p| p.active_edict_ticks != 0),
    );
    let pos = position(e);
    let revision = world.nav.revision as i32;
    m.observe_head(e, false);
    if e.frozen_locked {
        speed = 0;
        m.exit = None;
    } else {
        let changed = m.revision != revision
            && (m.exit.is_some() || sweep_changed(&world.nav, m.revision, &pos, &pos, p.radius));
        // Contact clipping can strand two residents aiming at one exit
        // forever, even in a loaded game. Recheck only stalled exits, in
        // staggered slots, without waiting for terrain to change.
        let retry = world.nav.street_traffic
            && m.exit.is_some()
            && world.tick.saturating_sub(m.last_travel) >= 8
            && world.tick.wrapping_add(id).is_multiple_of(8);
        if changed || retry {
            m.parked_failures = 0;
            if clear_sweep(&world.nav, &pos, &pos, p) {
                m.exit = None;
            } else if world.nav.street_traffic
                && let Some(goal) = relief::exit(world, spatial, e, &pos, p)
            {
                m.exit = Some(goal);
            } else if changed {
                m.exit = exit_point(&world.nav, &pos, p, |_| true);
            }
        } else if e.action == Action::Idle && e.waypoints.is_empty() && m.job_id.is_none() {
            m.revision = revision;
        }
        if m.exit.is_some() {
            m.revision = revision;
        } else if e.action != Action::Idle
            || e.target_entity_id.is_some()
            || !e.waypoints.is_empty()
            || m.route != Some(e.waypoints_revision)
            || m.revision != revision
            || m.engaged
            || m.job_id.is_some()
        {
            prepare_route(world, march, m, spatial, crews, id, p);
        }
    }
    let tick = world.tick;
    let e = world.entities.get_mut(id)?;
    let wants_move = m.exit.is_some() || !e.waypoints.is_empty();
    if e.siege_deployment.is_some() && hold_siege_position(e, tick, wants_move) {
        speed = 0;
    }
    let a = OrcaAgent {
        id: id as i32,
        x: e.x,
        y: e.y,
        vx: m.velocity.x,
        vy: m.velocity.y,
        radius,
        speed,
        moving: speed > 0 && (m.exit.is_some() || !e.waypoints.is_empty()),
        layer: Some(p.mask & AIR),
    };
    Some(AgentSetup { a, profile: p })
}

fn effective_speed(world: &World, e: &Entity, def: &EntityDef, base: i32, edict: bool) -> i32 {
    let mut speed = base;
    if e.active_ability_ticks != 0 || edict || !e.garrisoned_ids.is_empty() {
        let skill_pct = ability_effects(world, e).map_or(0, |a| a.speed_pct);
        let edict_pct = if def.tags.iter().any(|tag| tag == "military") {
            edict_effects(world, e.owner_id).map_or(0, |a| a.unit_speed_pct)
        } else {
            0
        };
        let crew_pct = def
            .garrison
            .as_ref()
            .map_or(0, |a| a.speed_bonus_per_unit_percent)
            * e.garrisoned_ids.len() as i32;
        speed = (i64::from(base)
            * i64::from(100 + crew_pct)
            * i64::from((100 + skill_pct + edict_pct).max(0))
            / 10_000) as i32;
    }
    let mut pct = world.season.map_or(0, |_| {
        seasonal_movement_pct(
            world,
            e,
            world.influence_bonuses.get(&e.id).copied().unwrap_or(0),
        )
    });
    match e.tactical_formation {
        Some(FormationType::Box) => pct -= 8,
        Some(FormationType::Flank) => pct += 8,
        _ => {}
    }
    if e.stake_slow_ticks.is_some_and(|ticks| ticks != 0) {
        pct -= 35;
    }
    if world.nav.has_shallows
        && def.kind == EntityKind::Unit
        && def.footprint.passability_mask & LAND != 0
    {
        let tile = world.nav.index(milli_to_tile(e.x), milli_to_tile(e.y));
        if !world.nav.is_bridge_tile(tile) && world.nav.is_unfrozen_shallows(tile) {
            pct -= 20;
        }
    }
    let landing_bonus = crate::mechanics::landing::speeds(world, e.owner_id, e.id).0;
    let multiplier = (i64::from(100 + pct) + i64::from(landing_bonus)).max(0);
    (i64::from(speed) * multiplier / 100).min(i64::from(i32::MAX)) as i32
}

// A failed march can be left without a head until the next map edit. Only
// outstanding movement orders qualify, not ranks holding a slot or a pursuit.
pub(super) fn stranded_march(world: &World, march: &MarchPlanner, e: &Entity) -> bool {
    world.nav.street_traffic
        && e.action == Action::Moving
        && e.waypoints.is_empty()
        && e.target_entity_id.is_none()
        && march.orders.get(&e.id).is_some_and(|o| {
            o.after_passage.is_none()
                && sq(&position(e), &o.goal) > i128::from(o.profile.radius.max(160)).pow(2)
        })
}

fn prepare_route(
    world: &mut World,
    march: &mut MarchPlanner,
    m: &mut Motion,
    spatial: &SpatialHashGrid,
    crews: &Crews,
    id: u32,
    p: TravelProfile<'_>,
) {
    let Some(e) = world.entities.get(id) else {
        return;
    };
    let tick = world.tick;
    let revision = world.nav.revision as i32;
    let chasing = e.attack_move_target.is_some() && e.target_entity_id.is_some();
    let mut resume = None;
    if march.orders.contains_key(&id)
        && !chasing
        && (e.action == Action::Moving || m.engaged && e.attack_move_target.is_some())
    {
        let pos = position(e);
        if let Some(route) = march.continue_march(&world.nav, id, &pos, !e.waypoints.is_empty()) {
            resume = Some(route);
        }
        let retry = resume.is_none()
            && tick.wrapping_add(id).is_multiple_of(48)
            && stranded_march(world, march, e);
        if let Some(order) = march.orders.get(&id)
            && (order.revision as i32 != revision || m.engaged || retry)
        {
            let invalid = e.waypoints.first().is_none_or(|head| {
                sweep_changed(&world.nav, order.revision as i32, &pos, head, p.radius)
                    && !clear_sweep(&world.nav, &pos, head, p)
            });
            if m.engaged || invalid {
                resume = march.refresh(&world.nav, id, &pos);
                if retry && resume.as_ref().is_some_and(Vec::is_empty) {
                    resume = None;
                }
            }
            if let Some(order) = march.orders.get_mut(&id) {
                order.revision = revision as u32;
            }
        }
        if let Some(e) = world.entities.get_mut(id) {
            if let Some(route) = resume {
                e.replace_waypoints(route);
            }
            e.action = Action::Moving;
        }
        m.engaged = false;
        m.job = None;
        m.job_id = None;
    } else {
        let job = job_target(world, e);
        let job_id = job.map(|t| t.id);
        let same_job = job_id.is_some() && job_id == m.job_id;
        let new_route = m.route != Some(e.waypoints_revision);
        let pos = position(e);
        let head = e.waypoints.first();
        let drifted = job.zip(m.job.as_ref()).is_some_and(|(job, old)| {
            sq(&position(job), old) > i128::from(p.radius.max(160)).pow(2)
        });
        let invalid = head.is_some_and(|head| {
            m.revision != revision
                && sweep_changed(&world.nav, m.revision, &pos, head, p.radius)
                && !clear_sweep(&world.nav, &pos, head, p)
        });
        let retry = head.is_none() && tick.wrapping_add(id).is_multiple_of(12);
        let moved = drifted && m.escape.is_none();
        let reopened = head.is_none() && m.revision != revision;
        if let Some(job) = job
            && (!same_job || new_route || invalid || retry || moved || reopened)
        {
            let (path, linked_target) = job_path(world, spatial, crews, e, job, p);
            m.job = Some(position(job));
            let good_escape = m
                .escape
                .as_ref()
                .is_some_and(|pnt| clear_sweep(&world.nav, &pos, pnt, p));
            let retarget = same_job && !path.is_empty() && (good_escape || !invalid && !new_route);
            if let Some(e) = world.entities.get_mut(id) {
                e.replace_waypoints(path);
                m.bind_target(e, linked_target);
                if retarget {
                    m.route = Some(e.waypoints_revision);
                    m.docking = false;
                    m.observe_head(e, true);
                    m.checkpoint_now(e);
                }
            }
        } else if chasing
            && job_id.is_none()
            && head.is_some()
            && let Some(e) = world.entities.get_mut(id)
        {
            e.replace_waypoints(Vec::new());
        }
        if job_id.is_none() {
            m.job = None;
        }
        m.job_id = job_id;
        m.engaged = chasing;
    }
    if let Some(e) = world.entities.get(id)
        && m.route != Some(e.waypoints_revision)
    {
        m.reset_route(e, tick);
    }
    m.revision = revision;
}
