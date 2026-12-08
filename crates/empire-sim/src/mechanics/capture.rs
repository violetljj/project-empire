mod escort;
mod redemption;
mod route;
#[cfg(test)]
mod tests;

use empire_contracts::generated::{
    CombatStance, DesktopHudCaptive, DesktopHudCaptiveStatus, DesktopHudCaptureTotals,
    EntityActionState as Action, EntityKind,
};
use serde::{Deserialize, Serialize};

use super::{Mechanics, rules};
use crate::{
    engine::{Entity, World},
    math::StateHasher,
};

pub(crate) use redemption::can_work;
pub(super) use redemption::{consume, redeem, tribute};

#[derive(Clone, Copy, Serialize, Deserialize)]
pub(super) struct Captive {
    owner: i32,
    former: i32,
    escort: Option<u32>,
    altar: Option<u32>,
    stance: CombatStance,
    rescue_ticks: u32,
    #[serde(default)]
    travel: Option<route::Checkpoint>,
}

#[derive(Clone, Copy, Default, Serialize, Deserialize)]
pub(super) struct Totals {
    captured: i32,
    delivered: i32,
    rescued: i32,
    redeemed: i32,
    laborers: i32,
}

pub(crate) fn held(world: &World, id: u32) -> bool {
    world
        .mechanics
        .as_ref()
        .is_some_and(|m| m.captives.contains_key(&id))
}

impl World {
    /// Captives are projected at their anchor rather than as ordinary garrisoned actors.
    pub fn is_registered_captive(&self, id: u32) -> bool {
        held(self, id)
    }

    /// (Captive, captor seat, former seat, anchor, kneeling), in stable captive ID order.
    /// The escort remains the anchor en route even after it has picked a destination altar.
    pub fn captive_appearance_records(
        &self,
    ) -> impl Iterator<Item = (u32, i32, i32, u32, bool)> + '_ {
        self.mechanics.iter().flat_map(|state| {
            state.captives.iter().filter_map(|(&id, c)| {
                let anchor = c.escort.or(c.altar)?;
                Some((id, c.owner, c.former, anchor, c.escort.is_none()))
            })
        })
    }
}

/// Intercept damage before the death/kill hooks. An escort can take one prisoner at a time.
pub(crate) fn try_hit(world: &mut World, source: u32, target: u32, damage: i32) -> bool {
    let Some(attacker) = world.entities.get(source) else {
        return false;
    };
    let owner = attacker.owner_id;
    let Some(rule) = rules(world, owner).and_then(|r| r.mechanics.capture.as_ref()) else {
        return false;
    };
    if damage <= 0
        || attacker.hp <= 0
        || attacker.garrisoned_in_id.is_some()
        || !rule.captor_def_ids.contains(&attacker.def_id)
    {
        return false;
    }
    let Some(unit) = world.entities.get(target) else {
        return false;
    };
    let former = unit.owner_id;
    let def = world.get_def_for_entity(unit);
    if unit.hp <= 0
        || !world.players.contains_key(&former)
        || former == owner
        || world.mutually_allied(owner, former)
        || def.kind != EntityKind::Unit
        || unit.garrisoned_in_id.is_some()
        || !unit.garrisoned_ids.is_empty()
        || def.tags.iter().any(|tag| rule.immune_tags.contains(tag))
        || i64::from(unit.hp.saturating_sub(damage)) * 10_000
            >= i64::from(unit.max_hp) * i64::from(rule.hp_threshold_bps)
        || world
            .mechanics
            .as_ref()
            .expect("capture rules enabled")
            .captives
            .values()
            .any(|c| c.escort == Some(source))
    {
        return false;
    }
    let stance = attacker.stance;
    // A captive no longer belongs to either side's military, population or household.
    // Preserve the original entity (health, experience, identity) for a possible rescue.
    if unit.carrying_relic_id.is_some() {
        crate::combat::drop_held_relics(world, target);
    }
    let unit = world.change_entity_owner(target, -1);
    unit.hp = unit.hp.saturating_sub(damage).max(1);
    idle(unit);
    unit.garrisoned_in_id = Some(source);
    let attacker = world.entities.get_mut(source).expect("live captor");
    idle(attacker);
    attacker.stance = CombatStance::NoAttack;
    let state = world.mechanics.as_mut().expect("capture rules enabled");
    state.captives.insert(
        target,
        Captive {
            owner,
            former,
            escort: Some(source),
            altar: None,
            stance,
            rescue_ticks: 0,
            travel: None,
        },
    );
    state.capture_totals.entry(owner).or_default().captured += 1;
    world.recompute_populations();
    true
}

fn idle(unit: &mut Entity) {
    unit.cancel_march();
    unit.replace_waypoints(Vec::new());
    unit.command_queue.clear();
    unit.attack_ground_target = None;
    unit.explicit_attack_target_id = None;
    unit.target_entity_id = None;
    unit.gather_target_id = None;
    unit.drop_off_target_id = None;
    unit.convert_target_id = None;
    unit.action = Action::Idle;
}

pub(super) fn step(world: &mut World) {
    if world
        .mechanics
        .as_ref()
        .is_none_or(|m| m.captives.is_empty())
    {
        return;
    }
    let ids: Vec<_> = world
        .mechanics
        .as_ref()
        .expect("captive state")
        .captives
        .keys()
        .copied()
        .collect();
    for id in ids {
        escort::advance(world, id);
    }
}

pub(super) fn hud(world: &World, owner: i32) -> Option<Vec<DesktopHudCaptive>> {
    rules(world, owner)?.mechanics.capture.as_ref()?;
    Some(
        world
            .mechanics
            .as_ref()?
            .captives
            .iter()
            .filter(|(_, c)| c.owner == owner)
            .map(|(&entity_id, c)| DesktopHudCaptive {
                entity_id,
                former_owner_id: c.former,
                target_entity_id: c.escort,
                building_id: c.altar,
                status: if c.escort.is_some() {
                    DesktopHudCaptiveStatus::Escorting
                } else {
                    DesktopHudCaptiveStatus::Held
                },
            })
            .collect(),
    )
}

pub(super) fn totals(world: &World, owner: i32) -> Option<DesktopHudCaptureTotals> {
    rules(world, owner)?.mechanics.capture.as_ref()?;
    let t = world
        .mechanics
        .as_ref()?
        .capture_totals
        .get(&owner)
        .copied()
        .unwrap_or_default();
    Some(DesktopHudCaptureTotals {
        captured: t.captured,
        delivered: t.delivered,
        rescued: t.rescued,
        redeemed: t.redeemed,
        laborers: t.laborers,
    })
}

pub(super) fn write_hash(state: &Mechanics, hash: &mut StateHasher) {
    if state.captives.is_empty() && state.capture_totals.is_empty() {
        return;
    }
    hash.write_string("captives");
    hash.write_int(state.captives.len() as i32);
    for (&id, c) in &state.captives {
        for n in [
            id as i32,
            c.owner,
            c.former,
            c.escort.unwrap_or_default() as i32,
            c.altar.unwrap_or_default() as i32,
            c.stance as i32,
            c.rescue_ticks as i32,
        ] {
            hash.write_int(n);
        }
        if let Some(p) = c.travel {
            hash.write_string("escort_route");
            for n in [p.x, p.y, p.tick as i32, p.retries as i32] {
                hash.write_int(n);
            }
        }
    }
    hash.write_int(state.capture_totals.len() as i32);
    for (&owner, t) in &state.capture_totals {
        for n in [
            owner,
            t.captured,
            t.delivered,
            t.rescued,
            t.redeemed,
            t.laborers,
        ] {
            hash.write_int(n);
        }
    }
}
