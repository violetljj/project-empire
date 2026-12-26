use empire_contracts::generated::{EntityActionState as Action, Vec2i};

use super::jobs::position;
use super::prepare::AgentSetup;
use super::recovery::{reached_slot, within_milli};
use super::state::Motion;
use crate::combat::update_after_movement;
use crate::engine::World;
use crate::math::{atan2_milli_deg, dist_sq_big_int, milli_to_tile};
use crate::nav::{MarchPlanner, MotionGrid, OrcaAgent, clear_sweep};

pub(super) fn apply(world: &mut World, a: &OrcaAgent, v: &Vec2i) -> Vec<u32> {
    let Some(e) = world.entities.get_mut(a.id as u32) else {
        return Vec::new();
    };
    let old_tile = world.nav.index(milli_to_tile(e.x), milli_to_tile(e.y));
    e.x += v.x;
    e.y += v.y;
    let index = world.nav.index(milli_to_tile(e.x), milli_to_tile(e.y));
    e.z = world.map.elevation.get(index).copied().unwrap_or(1) * 750;
    if a.moving {
        e.facing_milli_deg = atan2_milli_deg(v.y, v.x);
    }
    let (x, y, z) = (e.x, e.y, e.z);
    let riders = e.garrisoned_ids.clone();
    if old_tile != index {
        update_after_movement(world, a.id as u32, old_tile);
    }
    for &id in &riders {
        if let Some(e) = world.entities.get_mut(id) {
            (e.x, e.y, e.z) = (x, y, z);
        }
    }
    riders
}

pub(super) fn finish(
    world: &mut World,
    march: &mut MarchPlanner,
    m: &mut Motion,
    body: &AgentSetup,
    spatial: &MotionGrid,
) {
    let id = body.a.id as u32;
    let Some(e) = world.entities.get(id) else {
        return;
    };
    let p = body.profile;
    let pos = position(e);
    if m.exit.is_some() {
        if clear_sweep(&world.nav, &pos, &pos, p) {
            m.exit = None;
            m.route = None;
            m.revision = -1;
            if e.action == Action::Moving
                && let Some(route) = march.refresh(&world.nav, id, &pos)
                && let Some(e) = world.entities.get_mut(id)
            {
                e.replace_waypoints(route);
            }
        }
        return;
    }
    let speed = body.a.speed;
    if m.escape
        .as_ref()
        .is_some_and(|p| within_milli(dist_sq_big_int(pos.x, pos.y, p.x, p.y), speed + 40))
    {
        m.escape = None;
    }
    let Some(head) = e.waypoints.first() else {
        return;
    };
    let squared = dist_sq_big_int(pos.x, pos.y, head.x, head.y);
    let reached = if let Some(next) = e.waypoints.get(1) {
        let threshold = if m.docking {
            18
        } else if world.nav.street_traffic
            && e.action == Action::Moving
            && !m.engaged
            && e.waypoints.len() == 2
            && world.tick.saturating_sub(m.last_travel) >= 24
        {
            // Only ease the last bend. A clear leg through a narrow gate
            // doesn't mean the file has lined up at its entrance.
            // Don't turn back into the oncoming file for the exact centre.
            // This is never an arrival; the entire next leg must be clear.
            (2 * speed).max(p.radius + 500)
        } else {
            (2 * speed).max(p.radius)
        };
        within_milli(squared, threshold) && clear_sweep(&world.nav, &pos, next, p)
    } else {
        within_milli(squared, speed.min(24))
            || reached_slot(world, e, march, spatial, p, m, squared)
    };
    if !reached {
        return;
    }
    let Some(e) = world.entities.get_mut(id) else {
        return;
    };
    e.waypoints.remove(0);
    m.observe_head(e, true);
    m.escape = None;
    if e.waypoints.is_empty() && e.action == Action::Moving && !m.engaged {
        if let Some(route) = march.continue_march(&world.nav, id, &pos, false) {
            e.replace_waypoints(route);
            if !e.waypoints.is_empty() {
                return;
            }
        }
        e.action = Action::Idle;
        e.attack_move_target = None;
        if let Some(facing) = march
            .orders
            .get(&id)
            .and_then(|o| o.group.arrival_facing_milli_deg)
        {
            e.facing_milli_deg = facing;
        }
    }
}
