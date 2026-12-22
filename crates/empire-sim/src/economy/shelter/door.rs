//! A single stationary swordsman outside a town is not a siege on both gates.
//! A small automatic crew may leave by a safe gate. The regular danger scan
//! still applies on the very same tick; there is no immunity from a new raid.
use super::{
    Action, Entity, EntityKind, Refuge, ShelterSettings, StateHasher, Vec2i, World, can_interact,
    complete, danger, distance_sq, has_tag, interaction_path, point, release::crosses,
    visible_enemy, visible_threat,
};
use crate::economy::release_garrison::release_through;
use crate::{engine::Roster, math::MILLI_TILE};
use std::collections::BTreeSet;

#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct Watch {
    since: u32,
    id: u32,
    position: Vec2i,
}

impl Watch {
    pub(super) fn hash(&self, h: &mut StateHasher) {
        h.write_string("rear_gate");
        for x in [
            self.since as i32,
            self.id as i32,
            self.position.x,
            self.position.y,
        ] {
            h.write_int(x);
        }
    }
}

fn square(n: i32) -> u128 {
    u128::from(n.unsigned_abs()).pow(2)
}

fn lookout(
    world: &World,
    host: &Entity,
    settings: ShelterSettings,
    threats: &[u32],
) -> Option<Watch> {
    let owner = host.owner_id;
    let city = world.residents.as_ref()?;
    if host.town_bell_active
        || !city.is_town_center(world.get_def_for_entity(host))
        || host
            .last_combat_tick
            .is_some_and(|t| world.tick.saturating_sub(t as u32) < settings.calm)
    {
        return None;
    }
    let mut near = threats
        .iter()
        .filter_map(|&id| world.entities.get(id))
        .filter(|e| {
            distance_sq(&point(host), &point(e)) <= square(settings.release)
                && visible_enemy(world, owner, e)
        });
    let sentry = near.next()?;
    if near.next().is_some()
        || sentry.action != Action::Idle
        || distance_sq(&point(host), &point(sentry))
            <= square(settings.danger.saturating_mul(2) / 3)
    {
        return None;
    }
    let def = world.get_def_for_entity(sentry);
    // Three seconds of closing distance, including the visible unit type's
    // civilization modifiers, its weapon reach and a tile of contact room.
    // Don't query the opposing player's pending orders or temporary edicts.
    let stride = i64::from(def.locomotion.as_ref()?.speed_milli_per_tick);
    let reach = def
        .combat
        .as_ref()?
        .weapons
        .iter()
        .map(|w| w.max_range_milli)
        .max()?;
    let rush = stride * i64::from(3 * empire_contracts::generated::SIM_TPS)
        + i64::from(reach)
        + i64::from(MILLI_TILE);
    if !has_tag(def, "infantry")
        || has_tag(def, "cavalry")
        || reach >= MILLI_TILE / 2
        || rush >= i64::from(settings.danger)
    {
        return None;
    }
    Some(Watch {
        since: world.tick,
        id: sentry.id,
        position: point(sentry),
    })
}

/// Only when ordinary staffing has stopped. Do not release a general surplus
/// into a mix of safe and unsafe assignments: the city may pick any open site.
fn jobs(
    world: &World,
    host: &Entity,
    settings: ShelterSettings,
    threats: &[u32],
) -> Option<Vec<u32>> {
    let city = world.residents.as_ref()?;
    let mut sites = Vec::new();
    let mut productive = false;
    for e in world
        .entities
        .roster(Roster::UnitsAndBuildings)
        .filter(|e| e.owner_id == host.owner_id)
    {
        if e.def_id == city.resident_def_id() && e.garrisoned_in_id != Some(host.id) {
            return None;
        }
        let def = world.get_def_for_entity(e);
        if def.kind != EntityKind::Building {
            continue;
        }
        let post = city.workplace_kinds().any(|(id, _)| id == e.def_id);
        if !post && complete(e) {
            continue;
        }
        if distance_sq(&point(host), &point(e)) > square(settings.search)
            || danger(world, threats, host.owner_id, &point(e), settings.release)
        {
            return None;
        }
        productive |= post;
        sites.push(e.id);
    }
    productive.then_some(sites)
}

fn accessible(
    world: &World,
    worker: &Entity,
    exit: &Vec2i,
    host: u32,
    jobs: &[u32],
    threats: &[u32],
    alert: i32,
) -> bool {
    let blocked = |a: &Vec2i, b: &Vec2i| {
        visible_threat(world, threats, worker.owner_id, |p| {
            distance_sq(b, p) <= square(alert) || crosses(a, b, p, square(alert))
        })
    };
    if blocked(exit, exit) {
        return false;
    }
    let mut from = worker.clone();
    from.x = exit.x;
    from.y = exit.y;
    from.garrisoned_in_id = None;
    if !world
        .entities
        .get(host)
        .is_some_and(|town| can_interact(world, &from, town))
    {
        return false;
    }
    jobs.iter().all(|&id| {
        let Some(site) = world.entities.get(id) else {
            return false;
        };
        if blocked(exit, &point(site)) {
            return false;
        }
        if can_interact(world, &from, site) {
            return true;
        }
        let route = interaction_path(world, &from, site);
        let mut at = exit;
        for p in &route {
            if blocked(at, p) {
                return false;
            }
            at = p;
        }
        !route.is_empty()
    })
}

pub(super) fn consider(
    world: &mut World,
    host: u32,
    refuge: &mut Refuge,
    settings: ShelterSettings,
    threats: &[u32],
) {
    let old = refuge.gate.take();
    if refuge.members.len() < 4
        || !settings.check_posts
        || (old.is_none() && !world.tick.is_multiple_of(settings.scan))
    {
        return;
    }
    let Some(town) = world.entities.get(host) else {
        return;
    };
    let Some(mut next) = lookout(world, town, settings, threats) else {
        return;
    };
    if let Some(previous) = old
        && previous.id == next.id
        && previous.position == next.position
    {
        next.since = previous.since;
    }
    let ready = world.tick.is_multiple_of(settings.scan)
        && world.tick.saturating_sub(next.since) >= settings.calm;
    if !ready {
        if world.tick == next.since && jobs(world, town, settings, threats).is_none() {
            return;
        }
        refuge.gate = Some(next);
        return;
    }
    let Some(sites) = jobs(world, town, settings, threats) else {
        return;
    };
    let Some(city) = world.residents.as_ref() else {
        return;
    };
    let mut exits: Vec<_> = refuge
        .members
        .iter()
        .filter_map(|&id| {
            let e = world.entities.get(id)?;
            if e.garrisoned_in_id != Some(host)
                || !city.seeks_shelter(id)
                || e.saved_job
                    .is_some_and(|(_, site)| world.entities.get(site).is_some())
            {
                return None;
            }
            let gap = distance_sq(&point(e), &next.position);
            (gap > square(settings.danger.saturating_mul(2) / 3))
                .then_some((std::cmp::Reverse(gap), id))
        })
        .collect();
    exits.sort_unstable();
    let chosen: BTreeSet<_> = exits.into_iter().take(3).map(|(_, id)| id).collect();
    if chosen.is_empty() {
        return;
    }
    release_through(world, host, Some(&chosen), |w, e, p| {
        accessible(w, e, p, host, &sites, threats, settings.danger)
    });
    refuge.members.retain(|&id| {
        if !chosen.contains(&id) {
            return true;
        }
        let Some(worker) = world.entities.get_mut(id) else {
            return false;
        };
        if worker.garrisoned_in_id == Some(host) {
            return true;
        }
        worker.saved_job = None;
        false
    });
}
