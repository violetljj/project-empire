//! Cohesion is an ordered reaction to confirmed combat losses, not a health bar.
//! No extra spatial query: only a company hit within the last few seconds pays for it.
#[cfg(test)]
mod tests;

use super::{Regiment, Regiments, living};
use crate::{
    engine::World,
    math::{StateHasher, cos_deg_milli, normalize_milli, sin_deg_milli},
};
use empire_contracts::generated::{
    CombatStance, EntityActionState as Action, RegimentState, SimCommand, Vec2i,
};
use serde::{Deserialize, Serialize};

pub(crate) fn enabled(world: &World) -> bool {
    world
        .regiments
        .as_ref()
        .is_some_and(|army| army.rules.cohesion.is_some())
}

#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Doctrine {
    window_ticks: u32,
    warning_ticks: u32,
    rout_ticks: u32,
    fallback_milli: i32,
    rally_milli: i32,
}

impl Doctrine {
    pub(super) fn valid(&self) -> bool {
        self.window_ticks > self.warning_ticks
            && self.warning_ticks > 0
            && self.rout_ticks > 0
            && self.rally_milli > 0
            && self.fallback_milli > self.rally_milli
            && self.fallback_milli <= 12_000
    }
}

#[derive(Clone, Default, Serialize, Deserialize)]
pub(super) struct Cohesion {
    losses: u32,
    calm_at: u32,
    break_at: u32,
    routed_until: u32,
    rear: (i32, i32),
    withdrawal: Option<(i32, i32)>,
}

impl Cohesion {
    pub(super) fn disengaging(&self) -> bool {
        self.withdrawal.is_some() || self.routed_until != 0
    }

    pub(super) fn clear(&self) -> bool {
        self.calm_at == 0 && self.routed_until == 0
    }

    pub(super) fn write_hash(&self, h: &mut StateHasher) {
        if self.clear() {
            return;
        }
        h.write_string("company_cohesion");
        for value in [self.losses, self.calm_at, self.break_at, self.routed_until] {
            h.write_int(value as i32);
        }
        h.write_int(self.rear.0);
        h.write_int(self.rear.1);
        if let Some((x, y)) = self.withdrawal {
            h.write_string("falling_back");
            h.write_int(x);
            h.write_int(y);
        }
    }

    pub(super) fn state(&self, size: i32) -> Option<RegimentState> {
        if self.routed_until != 0 {
            Some(RegimentState::Routing)
        } else if self.withdrawal.is_some() {
            Some(RegimentState::Withdrawing)
        } else if self.losses.saturating_mul(4) >= size as u32 {
            Some(RegimentState::Wavering)
        } else {
            None
        }
    }

    // A new attack cancels an orderly withdrawal. Clicking a point is not enough:
    // the company has to physically make ground away from the threat to rally.
    pub(super) fn order(&mut self, cmd: &SimCommand, at: (i32, i32)) {
        if self.clear() || self.routed_until != 0 {
            return;
        }
        match cmd {
            SimCommand::Move { target, .. } => {
                if projection(at, (target.x, target.y), self.rear) >= 500 {
                    self.withdrawal.get_or_insert(at);
                } else {
                    self.withdrawal = None;
                }
            }
            SimCommand::SetStance { .. } => {}
            _ => self.withdrawal = None,
        }
    }
}

fn projection(from: (i32, i32), to: (i32, i32), direction: (i32, i32)) -> i64 {
    let x = i64::from(to.0) - i64::from(from.0);
    let y = i64::from(to.1) - i64::from(from.1);
    (x * i64::from(direction.0) + y * i64::from(direction.1)) / 1000
}

/// Owner-only reading of an active rally opportunity. The rear is frozen at
/// the first loss, never a live bearing to the attacker. Warning length is
/// the *base* interval; a held or stunned rank may have longer to respond.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Withdrawal {
    pub rear: (i32, i32),
    pub remaining_ticks: Option<u32>,
    pub warning_ticks: u32,
    pub rally_milli: i32,
    pub remaining_milli: i32,
    pub withdrawing: bool,
}

impl Regiments {
    pub fn withdrawal(&self, world: &World, viewer: i32, id: u32) -> Option<Withdrawal> {
        let group = self.groups.get(&id)?;
        let shock = &group.cohesion;
        if group.owner != viewer
            || shock.clear()
            || shock.routed_until != 0
            || shock.state(group.size).is_none()
        {
            return None;
        }
        let rules = self.rules.cohesion.as_ref()?;
        let at = group.center(world)?;
        let progress = shock
            .withdrawal
            .map_or(0, |origin| projection(origin, (at.x, at.y), shock.rear));
        Some(Withdrawal {
            rear: shock.rear,
            remaining_ticks: (shock.break_at != 0)
                .then(|| shock.break_at.saturating_sub(world.tick)),
            warning_ticks: rules.warning_ticks,
            rally_milli: rules.rally_milli,
            remaining_milli: (i64::from(rules.rally_milli) - progress).clamp(0, i64::from(i32::MAX))
                as i32,
            withdrawing: shock.withdrawal.is_some(),
        })
    }
}

/// Only hostile casualties count. An unobserved archer cannot be located by
/// ordering a unit to break: face away from our own line in that case.
pub(crate) fn casualty(world: &mut World, id: u32, visible_threat: Option<(i32, i32)>) {
    let Some(army) = world.regiments.as_mut() else {
        return;
    };
    let Some(rule) = &army.rules.cohesion else {
        return;
    };
    let Some(group) = army
        .membership
        .get(&id)
        .and_then(|key| army.groups.get_mut(key))
    else {
        return;
    };
    let Some(fallen) = world.entities.get(id) else {
        return;
    };
    let shock = &mut group.cohesion;
    if fallen.owner_id != group.owner
        || fallen.action == Action::Dead
        || world.tick < shock.routed_until
    {
        return;
    }
    if world.tick >= shock.calm_at {
        let angle = fallen.facing_milli_deg / 1000;
        let back = visible_threat
            .map(|(x, y)| normalize_milli(fallen.x - x, fallen.y - y))
            .filter(|&v| v != (0, 0))
            .unwrap_or_else(|| (-cos_deg_milli(angle), -sin_deg_milli(angle)));
        *shock = Cohesion {
            rear: back,
            ..Default::default()
        };
    }
    if let Some((x, y)) = &mut shock.withdrawal {
        // A front rank falling can move the centroid farther than a rally.
        // Slide the origin by that jump alone. Impacts settle in order, so
        // include only this victim (already at zero HP) and the survivors.
        let survivors = group.members.iter().filter_map(|&member| {
            let e = world.entities.get(member)?;
            (member != id && living(e) && e.owner_id == group.owner && e.def_id == group.def_id)
                .then_some(e)
        });
        if let Some(after) = super::center(survivors.clone())
            && let Some(before) = super::center(survivors.chain(std::iter::once(fallen)))
        {
            *x = x.saturating_add(after.x.saturating_sub(before.x));
            *y = y.saturating_add(after.y.saturating_sub(before.y));
        }
    }
    shock.calm_at = shock
        .calm_at
        .max(world.tick.saturating_add(rule.window_ticks));
    shock.losses = shock.losses.saturating_add(1);
    if shock.losses.saturating_mul(2) >= group.size as u32 && shock.break_at == 0 {
        // A held line buys a second decision window; a stopped charge does
        // not spend its entire warning during an uninterruptible stun.
        let warning = if group.stance == CombatStance::StandGround {
            rule.warning_ticks.saturating_mul(2)
        } else {
            rule.warning_ticks
        };
        shock.break_at = group.blocked_until.max(world.tick).saturating_add(warning);
        shock.calm_at = shock.calm_at.max(shock.break_at.saturating_add(1));
    }
}

impl Regiment {
    pub(super) fn recover(&mut self, w: &World, rule: &Doctrine) {
        if self.cohesion.clear() {
            return;
        }
        if self.cohesion.routed_until != 0 {
            if w.tick >= self.cohesion.routed_until {
                self.cohesion = Cohesion::default();
            }
            return;
        }
        if w.tick >= self.cohesion.calm_at {
            self.cohesion = Cohesion::default();
            return;
        }
        if let Some((x, y)) = self.cohesion.withdrawal {
            if let Some(at) = self.center(w)
                && projection((x, y), (at.x, at.y), self.cohesion.rear)
                    >= i64::from(rule.rally_milli)
            {
                self.cohesion = Cohesion::default();
                return;
            }
            if !self
                .living(w)
                .any(|e| e.action == Action::Moving && e.attack_move_target.is_none())
            {
                self.cohesion.withdrawal = None;
            }
        }
        if self.cohesion.break_at != 0 && w.tick >= self.cohesion.break_at {
            self.cohesion.withdrawal = None;
            self.cohesion.routed_until = w.tick.saturating_add(rule.rout_ticks);
            self.contact = None;
        }
    }
}

/// A single non-recorded consequence of the simulation. Use the same legal
/// Move and formation planner as a player's retreat, never transplant actors.
/// Pathfinding, obstacles, the next player order and replays all stay authoritative.
pub(crate) fn fallbacks(world: &World) -> Vec<SimCommand> {
    let Some(Regiments { groups, rules, .. }) = world.regiments.as_ref() else {
        return vec![];
    };
    let Some(rule) = &rules.cohesion else {
        return vec![];
    };
    groups
        .values()
        .filter(|g| g.cohesion.routed_until != 0 && g.cohesion.break_at == world.tick)
        .filter_map(|g| {
            let center = g.center(world)?;
            let ids: Vec<_> = g
                .members
                .iter()
                .copied()
                .filter(|&id| {
                    world.entities.get(id).is_some_and(|e| {
                        living(e) && e.garrisoned_in_id.is_none() && e.mounted_on_wall_id.is_none()
                    })
                })
                .collect();
            if ids.is_empty() {
                return None;
            }
            let dest = |v: i32, dir: i32, edge: i32| {
                (v + dir * rule.fallback_milli / 1000).clamp(500, edge * 1000 - 500)
            };
            Some(SimCommand::Move {
                player_id: g.owner,
                queued: None,
                entity_ids: ids,
                target: Vec2i {
                    x: dest(center.x, g.cohesion.rear.0, world.map.width),
                    y: dest(center.y, g.cohesion.rear.1, world.map.height),
                },
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            })
        })
        .collect()
}
