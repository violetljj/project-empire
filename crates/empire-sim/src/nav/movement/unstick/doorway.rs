//! At a one-tile workplace corner, a worker can be on the street already
//! while its hull still overlaps a new wall. Only the occupied neighbour
//! can give ground. Do not redirect orders or change either worker's post.
use super::super::prepare::stranded_march;
use super::{Action, AgentSetup, LAND, MovementSystem, OrcaAgent, Vec2i, World, clear_sweep, dot};
use crate::{
    engine::{Entity, plots},
    math::milli_to_tile,
    nav::in_building_strike_range,
};
use empire_contracts::generated::{ResidentState, SIM_TPS};

#[cfg(test)]
mod tests;

fn clear_to_release(actor: &Entity, tick: u32) -> bool {
    actor.waypoints.is_empty()
        && actor.command_queue.is_empty()
        && actor.target_entity_id.is_none()
        && actor.guard_target_id.is_none()
        && actor.attack_move_target.is_none()
        && actor.carry_amount == 0
        && actor.attack_cooldown_ticks == 0
        && actor
            .last_combat_tick
            .is_none_or(|t| tick.saturating_sub(t as u32) >= 2 * SIM_TPS)
}

// Yield along the lane, not across the two walls. Only step *towards*
// the helper's own post so that a working resident remains at work.
fn nudge(
    w: &World,
    walker: &OrcaAgent,
    goal: &Vec2i,
    parked: &AgentSetup,
    site: &Entity,
) -> Option<Vec2i> {
    let b = &parked.a;
    let (dx, dy) = (goal.x - walker.x, goal.y - walker.y);
    let (x, y) = (b.x - walker.x, b.y - walker.y);
    let (gx, gy) = (b.x - goal.x, b.y - goal.y);
    let gap = walker.radius + b.radius;
    if dot(dx, dy, x, y) <= 0
        || dot(x, y, x, y) > i64::from(gap + walker.speed).pow(2)
        || dot(gx, gy, gx, gy) >= i64::from(gap).pow(2)
    {
        return None;
    }
    let fp = &w.get_def_for_entity(site).footprint;
    let size = (
        site.footprint_tiles_x.or(fp.tiles_x)?,
        site.footprint_tiles_y.or(fp.tiles_y)?,
    );
    if !fp.blocks_movement || plots::open(fp, size) {
        return None;
    }
    let direction = if dy.abs() >= dx.abs() {
        (0, dy.signum())
    } else {
        (dx.signum(), 0)
    };
    let (u, v) = direction;
    let step = (b.speed * 2 / 3).min((site.x - b.x) * u + (site.y - b.y) * v);
    if step <= 0 || x * u + y * v <= 0 {
        return None;
    }
    let from = b.position();
    let end = Vec2i {
        x: b.x + step * u,
        y: b.y + step * v,
    };
    let center = Vec2i {
        x: site.x,
        y: site.y,
    };
    (in_building_strike_range(&from, &center, size, parked.profile.radius + 500)
        && clear_sweep(&w.nav, &from, &end, parked.profile))
    .then_some(Vec2i {
        x: step * u,
        y: step * v,
    })
}

impl MovementSystem {
    pub(super) fn release_doorways(&mut self, w: &World) {
        let Some(city) = &w.residents else { return };
        for &id in &self.stalled {
            let key = id as u32;
            let Some(goal) = self.memory.get(&key).and_then(|m| m.exit.as_ref()) else {
                continue;
            };
            let Some(body) = self.frame.index(id).map(|i| &self.movers[i]) else {
                continue;
            };
            let a = &body.a;
            let (tx, ty) = (milli_to_tile(a.x), milli_to_tile(a.y));
            if body.profile.mask & LAND == 0
                || (tx, ty) != (milli_to_tile(goal.x), milli_to_tile(goal.y))
                || !w
                    .nav
                    .is_walkable(tx, ty, body.profile.mask, body.profile.team, None)
            {
                continue;
            }
            let Some(actor) = w.entities.get(key) else {
                continue;
            };
            // A new move from a clipped starting hull can have no route
            // until this exit finishes. Only the requester may be ordered.
            if actor.def_id != city.resident_def_id()
                || (actor.action != Action::Idle && !stranded_march(w, &self.march, actor))
                || !clear_to_release(actor, w.tick)
                || city.entity_view(key).resident_state != Some(ResidentState::Working)
            {
                continue;
            }
            self.frame.spatial.query_radius_into(
                a.x,
                a.y,
                a.radius + self.frame.max_radius + a.speed,
                &mut self.scratch,
            );
            for &other in &self.scratch {
                if other == id || self.velocities.contains_key(&other) {
                    continue;
                }
                let Some(i) = self.frame.index(other) else {
                    continue;
                };
                let parked = &self.movers[i];
                let b = &parked.a;
                if b.moving || b.speed <= 0 || b.layer != a.layer {
                    continue;
                }
                let Some(helper) = w.entities.get(other as u32) else {
                    continue;
                };
                if helper.owner_id != actor.owner_id
                    || helper.def_id != actor.def_id
                    || helper.action != Action::Idle
                    || !clear_to_release(helper, w.tick)
                    || self.march.orders.contains_key(&helper.id)
                    || city.entity_view(helper.id).resident_state != Some(ResidentState::Working)
                {
                    continue;
                }
                if let Some(site) = city
                    .reserved_workplace(helper.id)
                    .and_then(|site| w.entities.get(site))
                    && site.hp > 0
                    && site.is_complete
                    && site.owner_id == actor.owner_id
                    && let Some(step) = nudge(w, a, goal, parked, site)
                {
                    // This is a velocity request, not an applied movement.
                    // The swept contact solver can still shorten it.
                    self.velocities.insert(other, step);
                    break;
                }
            }
        }
    }
}
