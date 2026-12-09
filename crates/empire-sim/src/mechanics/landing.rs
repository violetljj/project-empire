use std::collections::BTreeMap;

use empire_contracts::generated::{DesktopHudLandingBuff, EntityKind};

use crate::{engine::World, math::StateHasher};

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct State {
    active: BTreeMap<u32, (i32, u32)>,
    totals: BTreeMap<i32, i32>,
}

/// Applies only after a successful physical transfer from a live, friendly ship to walkable land.
pub(crate) fn landed(world: &mut World, ship_id: u32, unit_id: u32) {
    let unit = world.entities.get(unit_id).expect("released passenger");
    let owner = unit.owner_id;
    let Some(rule) = super::rules(world, owner).and_then(|s| s.mechanics.landing_buff.as_ref())
    else {
        return;
    };
    let ship = world.entities.get(ship_id).expect("releasing ship");
    let ship_def = world.get_def_for_entity(ship);
    let unit_def = world.get_def_for_entity(unit);
    if ship.hp <= 0
        || ship.owner_id != owner
        || unit_def.kind != EntityKind::Unit
        || !rule
            .transport_tags
            .iter()
            .any(|tag| ship_def.tags.contains(tag))
        || !rule.unit_tags.iter().any(|tag| unit_def.tags.contains(tag))
    {
        return;
    }
    let duration = rule.duration_ticks as u32;
    let until = world.tick.saturating_add(duration);
    let state = &mut world.mechanics.as_mut().expect("landing enabled").landings;
    // Do not extend a current effect or trigger it again during one duration of recovery.
    if state
        .active
        .get(&unit_id)
        .is_some_and(|&(seat, previous_end)| {
            seat == owner && world.tick < previous_end.saturating_add(duration)
        })
    {
        return;
    }
    state.active.insert(unit_id, (owner, until));
    let n = state.totals.entry(owner).or_default();
    *n = n.saturating_add(1);
}

fn active(world: &World, owner: i32, id: u32) -> bool {
    world
        .mechanics
        .as_ref()
        .and_then(|m| m.landings.active.get(&id))
        .is_some_and(|&(seat, until)| seat == owner && world.tick < until)
}

pub(crate) fn speeds(world: &World, owner: i32, id: u32) -> (i32, i32) {
    if !active(world, owner, id) {
        return (0, 0);
    }
    super::rules(world, owner)
        .and_then(|s| s.mechanics.landing_buff.as_ref())
        .map_or((0, 0), |r| (r.move_speed_pct, r.attack_speed_pct))
}

pub(super) fn count(world: &World, owner: i32) -> Option<i32> {
    super::rules(world, owner)?
        .mechanics
        .landing_buff
        .as_ref()?;
    Some(
        world
            .mechanics
            .as_ref()?
            .landings
            .totals
            .get(&owner)
            .copied()
            .unwrap_or(0),
    )
}

pub(super) fn hud(world: &World, owner: i32) -> Option<Vec<DesktopHudLandingBuff>> {
    super::rules(world, owner)?
        .mechanics
        .landing_buff
        .as_ref()?;
    Some(
        world
            .mechanics
            .as_ref()?
            .landings
            .active
            .iter()
            .filter(|&(&id, &(seat, until))| {
                seat == owner
                    && world.tick < until
                    && world
                        .entities
                        .get(id)
                        .is_some_and(|e| e.owner_id == owner && e.hp > 0)
            })
            .map(|(&id, &(_, until))| DesktopHudLandingBuff {
                entity_id: id,
                remaining_ticks: (until - world.tick) as i32,
            })
            .collect(),
    )
}

pub(super) fn prune(world: &mut World) {
    let Some(state) = &mut world.mechanics else {
        return;
    };
    let seats = &state.seats;
    state.landings.active.retain(|&id, &mut (owner, until)| {
        let recovery = seats
            .get(&owner)
            .and_then(|seat| seat.mechanics.landing_buff.as_ref())
            .map_or(0, |rule| rule.duration_ticks as u32);
        world.tick < until.saturating_add(recovery)
            && world
                .entities
                .get(id)
                .is_some_and(|e| e.owner_id == owner && e.hp > 0)
    });
}

impl State {
    pub(super) fn write_hash(&self, hash: &mut StateHasher) {
        if self.active.is_empty() && self.totals.is_empty() {
            return;
        }
        hash.write_string("landing-buff-v1");
        hash.write_int(self.active.len() as i32);
        for (&id, &(owner, tick)) in &self.active {
            hash.write_int(id as i32);
            hash.write_int(owner);
            hash.write_int(tick as i32);
        }
        hash.write_int(self.totals.len() as i32);
        for (&owner, &n) in &self.totals {
            hash.write_int(owner);
            hash.write_int(n);
        }
    }
}
