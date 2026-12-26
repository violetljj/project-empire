//! Local release at occupied doorways and between two moving friends.
//! Replanning alone can return the same route through a one-body opening.
use super::{Action, AgentFrame, AgentSetup, MovementSystem, Stalled, Vec2i, World};
use crate::nav::{LAND, NavGrid, OrcaAgent, clear_sweep};

mod carriage;
pub(super) use carriage::Relays;
mod doorway;
#[cfg(test)]
mod tests;

fn dot(x: i32, y: i32, dx: i32, dy: i32) -> i64 {
    i64::from(x) * i64::from(dx) + i64::from(y) * i64::from(dy)
}

fn facing(a: &OrcaAgent, b: &OrcaAgent, head: &Vec2i) -> bool {
    dot(b.x - a.x, b.y - a.y, head.x - a.x, head.y - a.y) > 0
}

// A free body or an independent finished walk can yield at a bend.
// Never release a drawn line, a guard, a manual queue or a fighting unit.
pub(super) fn can_edge_aside(
    march: &super::MarchPlanner,
    w: &World,
    e: &crate::engine::Entity,
) -> bool {
    use empire_contracts::generated::{CombatStance, ResidentState, SIM_TPS};
    e.action == Action::Idle
        && e.stance != CombatStance::StandGround
        && e.waypoints.is_empty()
        && e.command_queue.is_empty()
        && e.carry_amount == 0
        && e.explicit_attack_target_id.is_none()
        && e.guard_target_id.is_none()
        && e.attack_move_target.is_none()
        && e.attack_ground_target.is_none()
        && e.target_entity_id.is_none()
        && e.attack_cooldown_ticks == 0
        && e.last_combat_tick
            .is_none_or(|t| w.tick.saturating_sub(t as u32) >= 2 * SIM_TPS)
        && match march.orders.get(&e.id) {
            None => {
                w.get_def_for_entity(e).gatherer.is_none()
                    || w.residents.as_ref().is_some_and(|city| {
                        matches!(
                            city.resident_status(e.id),
                            Some((ResidentState::Working, Some(_)))
                        )
                    })
            }
            Some(o) => {
                w.get_def_for_entity(e).gatherer.is_none()
                    && !o.shared
                    && o.group.size == 1
                    && !o.group.attack_move
                    && o.group.arrival_facing_milli_deg.is_none()
                    && o.after_passage.is_none()
                    && super::dist_milli(e.x, e.y, o.goal.x, o.goal.y) < 1_850
            }
        }
}

impl MovementSystem {
    pub(super) fn release_contacts(&mut self, world: &World) {
        if world.nav.street_traffic && world.tick.is_multiple_of(3) {
            self.release_doorways(world);
        }
        if world.nav.street_traffic {
            self.clear_files(world);
        }
        if self.stalled.len() < 2 {
            return;
        }
        let ready = |id: i32| {
            let body = &self.movers[self.frame.index(id)?];
            let m = self.memory.get(&(id as u32))?;
            let e = world.entities.get(id as u32)?;
            if body.profile.mask & LAND == 0
                || body.profile.team.is_none()
                || m.exit.is_some()
                || m.docking
                || world.tick - m.last_travel < 24
            {
                return None;
            }
            // A pursuit can be Moving (attack-move) or Attacking (direct).
            // The navigation job exists only while closing to weapon range.
            // Never displace a firing rank or a unit docked against a wall.
            let chasing = match e.target_entity_id {
                None if e.action == Action::Moving && !m.engaged => false,
                Some(target)
                    if world.nav.street_traffic
                        && (e.action == Action::Attacking
                            || e.action == Action::Moving && m.engaged)
                        && m.job_id == Some(target)
                        && e.attack_cooldown_ticks == 0
                        && world.entities.get(target)?.tile_x.is_none() =>
                {
                    true
                }
                _ => return None,
            };
            Some((body, e.waypoints.first()?, chasing))
        };
        let mut paired = std::mem::take(&mut self.relays.paired);
        paired.clear();
        for &id in &self.stalled {
            if !world.tick.wrapping_add(id as u32).is_multiple_of(6) || paired.contains(&id) {
                continue;
            }
            let Some((give, head, chasing)) = ready(id) else {
                continue;
            };
            let a = &give.a;
            self.frame.nearby::<0>(
                a.x,
                a.y,
                a.radius + self.frame.max_radius + 24,
                &mut self.scratch,
            );
            // Reverse priority periodically so neither side is permanently
            // tasked with backing up against a wall. Never move a held rank.
            let Some((pass, aim)) = self
                .scratch
                .iter()
                .copied()
                .filter_map(|other| {
                    if other == id
                        || (id < other) != (world.tick / 24).is_multiple_of(2)
                        || !self.stalled.contains(&other)
                        || paired.contains(&other)
                    {
                        return None;
                    }
                    let (body, aim, pursuing) = ready(other)?;
                    let b = &body.a;
                    let (x, y) = (a.x - b.x, a.y - b.y);
                    (chasing == pursuing
                        && body.profile.team == give.profile.team
                        && a.layer == b.layer
                        && dot(x, y, x, y) <= i64::from(a.radius + b.radius + 24).pow(2)
                        && facing(a, b, head)
                        && facing(b, a, aim))
                    .then_some((body, aim))
                })
                .min_by_key(|(body, _)| body.a.id)
            else {
                continue;
            };
            let b = &pass.a;
            let away = Vec2i {
                x: a.x - b.x,
                y: a.y - b.y,
            };
            let Some(back) = free_step(
                &world.nav,
                &self.frame,
                give,
                &away,
                None,
                &mut self.scratch,
            ) else {
                continue;
            };
            let forward = Vec2i {
                x: aim.x - b.x,
                y: aim.y - b.y,
            };
            let shifted = OrcaAgent {
                x: a.x + back.x,
                y: a.y + back.y,
                ..*a
            };
            let Some(step) = free_step(
                &world.nav,
                &self.frame,
                pass,
                &forward,
                Some(shifted),
                &mut self.scratch,
            ) else {
                continue;
            };
            // These are only requests. The regular swept pair solver still
            // shortens either motion if their paths or a third unit conflict.
            self.velocities.insert(a.id, back);
            self.velocities.insert(b.id, step);
            paired.insert(a.id);
            paired.insert(b.id);
        }
        self.relays.paired = paired;
    }
}

fn free_step(
    nav: &NavGrid,
    frame: &AgentFrame,
    body: &AgentSetup,
    direction: &Vec2i,
    shifted: Option<OrcaAgent>,
    scratch: &mut Vec<i32>,
) -> Option<Vec2i> {
    let a = body.a;
    let from = a.position();
    let stride = a.speed.min(96) * 2 / 3;
    // A shifted neighbour can have moved back by at most 96 * 2/3 on
    // either axis. Still clip the query at the original grid boundary.
    frame.nearby::<64>(a.x, a.y, a.radius + frame.max_radius + a.speed, scratch);
    // A full sidestep can be impossible where the discs touch a convex
    // corner. Try a much smaller fan before concluding there is no room.
    for long in [stride, stride.min(14)] {
        let short = (long + 1) / 3;
        let mut best = None;
        let mut score = 0;
        for (mut x, mut y) in [(long, 0), (long, short), (long, long), (short, long)] {
            for _ in 0..4 {
                (x, y) = (-y, x);
                let progress = dot(direction.x, direction.y, x, y);
                if progress <= score {
                    continue;
                }
                let end = Vec2i {
                    x: a.x + x,
                    y: a.y + y,
                };
                if scratch.iter().filter_map(|&id| frame.get(id)).any(|other| {
                    let b = shifted
                        .as_ref()
                        .filter(|p| p.id == other.id)
                        .unwrap_or(other);
                    let (dx, dy) = (b.x - end.x, b.y - end.y);
                    b.id != a.id
                        && b.layer == a.layer
                        && dot(dx, dy, dx, dy) < i64::from(a.radius + b.radius).pow(2)
                }) || !clear_sweep(nav, &from, &end, body.profile)
                {
                    continue;
                }
                score = progress;
                best = Some(Vec2i { x, y });
            }
        }
        if best.is_some() {
            return best;
        }
    }
    None
}
