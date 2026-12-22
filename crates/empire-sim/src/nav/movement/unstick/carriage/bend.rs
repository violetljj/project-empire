//! Resolve a one-lane bend filled by interrupted orders and civilian traffic.
//! Passing on the shoulder is impossible here. Use the already committed
//! march's route as a local one-way section until the opposing file clears.
//! Orders, selected jobs, goods and future routes are never edited.
use super::{Action, BTreeSet, MovementSystem, Vec2i, World, clear_sweep, dot, dray};
use crate::{
    engine::Entity,
    math::{MILLI_TILE, milli_to_tile},
    nav::{LAND, OrcaAgent, TravelProfile, toward},
};
use empire_contracts::generated::{CombatStance, ResidentState, SIM_TPS};

const MAX_QUEUE: usize = 18;
const MAX_AHEAD: i32 = 8;
const STEP: i32 = 34;

fn direction(origin: &Entity, a: &OrcaAgent) -> Option<(i32, i32)> {
    let cell = (milli_to_tile(a.x), milli_to_tile(a.y));
    let mut prev = (milli_to_tile(origin.x), milli_to_tile(origin.y));
    let mut length = 0;
    for point in origin.waypoints.iter().take(MAX_AHEAD as usize + 1) {
        let next = (milli_to_tile(point.x), milli_to_tile(point.y));
        let (dx, dy) = (next.0 - prev.0, next.1 - prev.1);
        if dx != 0 && dy != 0 {
            return None;
        }
        if cell != next
            && (prev.0.min(next.0)..=prev.0.max(next.0)).contains(&cell.0)
            && (prev.1.min(next.1)..=prev.1.max(next.1)).contains(&cell.1)
        {
            let distance = length + (cell.0 - prev.0).abs() + (cell.1 - prev.1).abs();
            return (distance < MAX_AHEAD).then_some((dx.signum(), dy.signum()));
        }
        length += dx.abs() + dy.abs();
        if length >= MAX_AHEAD {
            break;
        }
        prev = next;
    }
    None
}

fn step(
    w: &World,
    a: &OrcaAgent,
    p: TravelProfile<'_>,
    (dx, dy): (i32, i32),
    exiting: bool,
) -> Option<Vec2i> {
    let n = STEP.min(a.speed);
    let v = Vec2i {
        x: dx * n,
        y: dy * n,
    };
    let start = a.position();
    let end = Vec2i {
        x: a.x + v.x,
        y: a.y + v.y,
    };
    if clear_sweep(&w.nav, &start, &end, p) || (exiting && dray::separates(&w.nav, &start, &end, p))
    {
        return Some(v);
    }
    // A direct pull toward the centre of the current tile may point
    // backwards into the packet. Follow the convex wall with a shallow
    // heading instead. The contact solver still shortens or rejects it.
    let centre = (
        milli_to_tile(a.x) * MILLI_TILE + MILLI_TILE / 2,
        milli_to_tile(a.y) * MILLI_TILE + MILLI_TILE / 2,
    );
    let side = (dy * (a.x - centre.0) + dx * (centre.1 - a.y)).signum();
    if side != 0 {
        for (along, across) in [(24, 24), (10, 32), (4, 33), (0, 34)] {
            let direction = Vec2i {
                x: dx * along - dy * across * side,
                y: dy * along + dx * across * side,
            };
            let target = Vec2i {
                x: a.x + direction.x,
                y: a.y + direction.y,
            };
            if clear_sweep(&w.nav, &start, &target, p)
                || (exiting && dray::separates(&w.nav, &start, &target, p))
            {
                return Some(direction);
            }
        }
    }
    // A wheel still outside the line of the alley has to finish
    // approaching the corner before turning with the others.
    let center = Vec2i {
        x: milli_to_tile(a.x) * MILLI_TILE + MILLI_TILE / 2,
        y: milli_to_tile(a.y) * MILLI_TILE + MILLI_TILE / 2,
    };
    let v = toward(&start, &center, n);
    let end = Vec2i {
        x: start.x + v.x,
        y: start.y + v.y,
    };
    (clear_sweep(&w.nav, &start, &end, p) || (exiting && dray::separates(&w.nav, &start, &end, p)))
        .then_some(v)
}

impl MovementSystem {
    fn civilian(&self, w: &World, key: u32, owner: i32) -> bool {
        let Some(e) = w.entities.get(key) else {
            return false;
        };
        if e.owner_id != owner
            || !matches!(e.action, Action::Moving | Action::Idle)
            || e.stance == CombatStance::StandGround
            || e.target_entity_id.is_some()
            || e.guard_target_id.is_some()
            || e.attack_move_target.is_some()
            || e.attack_ground_target.is_some()
            || e.attack_cooldown_ticks != 0
            || !e.command_queue.is_empty()
            || self.march.orders.contains_key(&key)
            || e.last_combat_tick
                .is_some_and(|t| w.tick.saturating_sub(t as u32) < 2 * SIM_TPS)
            || self.memory.get(&key).is_none_or(|m| m.engaged || m.docking)
        {
            return false;
        }
        let Some(city) = w.residents.as_ref() else {
            return false;
        };
        if city.resident_def_id() != e.def_id {
            return false;
        }
        let view = city.entity_view(key);
        match view.resident_state {
            Some(ResidentState::Hauling) => view.job.is_some(),
            Some(ResidentState::Idle | ResidentState::Working) => e.action == Action::Moving,
            _ => false,
        }
    }

    // Several units whose targets have vanished can come to rest across
    // the same narrow street. They have no active order to resume. A guard,
    // a deployed line, a worker on shift or a group on open ground may not
    // join this pressure wave. Stop at the first pocket with room to pass.
    fn interrupted(&self, w: &World, b: &OrcaAgent, p: TravelProfile<'_>, owner: i32) -> bool {
        let Some(e) = w.entities.get(b.id as u32) else {
            return false;
        };
        if e.action != Action::Idle
            || e.carry_amount != 0
            || !self.yieldable(w, b.id, owner)
            || self.memory[&e.id].exit.is_some()
            || w.get_def_for_entity(e).combat.is_none()
        {
            return false;
        }
        let here = b.position();
        !clear_sweep(
            &w.nav,
            &here,
            &here,
            TravelProfile {
                radius: p.radius + 650,
                ..p
            },
        )
    }

    pub(super) fn escort_file(
        &mut self,
        w: &World,
        e: &Entity,
        assigned: &mut BTreeSet<i32>,
        buf: &mut Vec<i32>,
    ) {
        if w.residents.is_none() || !self.yieldable(w, e.id as i32, e.owner_id) {
            return;
        }
        let mut convoy: Vec<(i32, Vec2i)> = Vec::new();
        let mut index = 0;
        let mut centre = e.id as i32;
        while let Some(a) = self.frame.get(centre) {
            self.frame.spatial.query_radius_into(
                a.x,
                a.y,
                a.radius + self.frame.max_radius + 300,
                buf,
            );
            for &other in buf.iter() {
                if other == centre
                    || assigned.contains(&other)
                    || convoy.iter().any(|&(k, _)| k == other)
                {
                    continue;
                }
                let Some(i) = self.frame.index(other) else {
                    continue;
                };
                let body = &self.movers[i];
                let b = &body.a;
                let gap = a.radius + b.radius + 300;
                if b.speed < STEP
                    || b.layer != a.layer
                    || body.profile.mask & LAND == 0
                    || dot(b.x - a.x, b.y - a.y, b.x - a.x, b.y - a.y) > i64::from(gap).pow(2)
                    || (!self.civilian(w, other as u32, e.owner_id)
                        && !self.interrupted(w, b, body.profile, e.owner_id))
                {
                    continue;
                }
                let Some(dir) = direction(e, b) else { continue };
                let exiting = self.memory[&(other as u32)].exit.is_some();
                let Some(velocity) = step(w, b, body.profile, dir, exiting) else {
                    continue;
                };
                convoy.push((other, velocity));
                if convoy.len() >= MAX_QUEUE {
                    break;
                }
            }
            if index >= convoy.len() || convoy.len() >= MAX_QUEUE {
                break;
            }
            centre = convoy[index].0;
            index += 1;
        }
        // Only intervene in an actual, multi-person jam. The ordinary
        // continuous pair solver remains the authority on every step.
        if convoy.len() >= 2 {
            // A straight push may terminate on the outside shoulder of
            // another cart. Only the head scouts a clear forward angle.
            if let Some((head, v)) = convoy.last_mut()
                && let Some(i) = self.frame.index(*head)
                && let Some(free) =
                    super::super::free_step(&w.nav, &self.frame, &self.movers[i], v, None, buf)
            {
                *v = free;
            }
            for (other, v) in convoy {
                self.velocities.insert(other, v);
                assigned.insert(other);
            }
        }
    }
}
