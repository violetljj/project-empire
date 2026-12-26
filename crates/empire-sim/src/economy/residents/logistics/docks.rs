//! Desktop household deliveries use the edge of a workplace, including its
//! corners. A work queue never owns a nav tile; reservations last only for
//! the route query. Manual orders and their interaction ranges are unchanged.
use empire_contracts::generated::{EntityDef, EntityDefFootprintShape, SIM_TPS, Vec2i};

use crate::{
    economy::{
        gathering::distance_sq,
        world_helpers::{footprint, point, profile},
    },
    engine::{Entity, Roster, World, can_interact},
    math::{MILLI_TILE, StateHasher},
    nav::{
        DockOccupant, NavGrid, TravelProfile, WorkSite, building_attack_path, frontage,
        in_building_strike_range, work_approach,
    },
};

const REVIEW: u32 = 2 * SIM_TPS;

#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub(super) struct Checkpoint {
    x: i32,
    y: i32,
    tick: u32,
    #[serde(default)]
    pub(super) yielding: bool,
}

impl Checkpoint {
    pub(super) fn new(actor: &Entity, tick: u32) -> Self {
        Self {
            x: actor.x,
            y: actor.y,
            tick,
            yielding: false,
        }
    }

    pub(super) fn write_hash(&self, h: &mut StateHasher) {
        h.write_string(if self.yielding {
            "resident_yield"
        } else {
            "resident_walk"
        });
        h.write_int(self.x);
        h.write_int(self.y);
        h.write_int(self.tick as i32);
    }

    pub(super) fn releasing(&self, tick: u32) -> bool {
        self.yielding && tick.wrapping_sub(self.tick) < REVIEW
    }

    pub(super) fn stalled(&mut self, actor: &Entity, tick: u32) -> bool {
        if tick.wrapping_sub(self.tick) < REVIEW {
            return false;
        }
        // Ignore the small back-and-forth movements of a yielding queue.
        let stopped = (actor.x - self.x).abs().max((actor.y - self.y).abs()) < MILLI_TILE / 2;
        *self = Self::new(actor, tick);
        stopped
    }
}

fn contact(
    nav: &NavGrid,
    from: &Vec2i,
    center: &Vec2i,
    size: (i32, i32),
    travel: TravelProfile<'_>,
) -> bool {
    in_building_strike_range(from, center, size, travel.radius + MILLI_TILE / 2)
        && clear_face(nav, from, center, size, travel)
}

fn clear_face(
    nav: &NavGrid,
    from: &Vec2i,
    center: &Vec2i,
    size: (i32, i32),
    travel: TravelProfile<'_>,
) -> bool {
    let (u, v) = (size.0 * MILLI_TILE / 2, size.1 * MILLI_TILE / 2);
    let (left, right) = (center.x - u, center.x + u);
    let (top, bottom) = (center.y - v, center.y + v);
    let beside = !(left..right).contains(&from.x);
    let beyond = !(top..bottom).contains(&from.y);
    let clear = |x, y| nav.can_travel(from, &Vec2i { x, y }, travel.mask, travel.team, None);
    // A diagonal neighbour alone is not a dock. Touch an actual open face
    // on one side of the corner; never pass a load through two closed sides.
    if beside
        && clear(
            if from.x < left { left - 1 } else { right },
            from.y.clamp(top, bottom - 1),
        )
    {
        return true;
    }
    if beyond
        && clear(
            from.x.clamp(left, right - 1),
            if from.y < top { top - 1 } else { bottom },
        )
    {
        return true;
    }
    // Only passable workplaces, such as a field, can host the worker inside.
    !beside && !beyond && clear(from.x, from.y)
}

fn field(def: &EntityDef) -> bool {
    !def.footprint.blocks_movement && def.resource_node.as_ref().is_some_and(|r| r.is_farm)
}

pub(super) fn arrived(w: &World, actor: &Entity, target: &Entity) -> bool {
    let def = w.get_def_for_entity(target);
    let size = footprint(target, def);
    let radius = w.actor_profile(actor).radius;
    let (from, to) = (point(actor), point(target));
    // Both stalls are inside the plot. A distant carrier needs neither an
    // arcade layout nor the owning team's gate permissions.
    if !in_building_strike_range(&from, &to, size, radius + MILLI_TILE / 2) {
        return false;
    }
    if def.footprint.shape != EntityDefFootprintShape::Grid {
        return can_interact(w, actor, target);
    }
    // Standing in the lane between field and store cannot count as work in both.
    if field(def)
        && ((from.x - to.x).abs() + radius > size.0 * MILLI_TILE / 2
            || (from.y - to.y).abs() + radius > size.1 * MILLI_TILE / 2)
    {
        return false;
    }
    let travel = profile(w, actor);
    if let Some(sides) = frontage::wings(&from, &to, size, &def.footprint) {
        return sides
            .iter()
            .any(|(at, size)| contact(&w.nav, &from, at, *size, travel));
    }
    clear_face(&w.nav, &from, &to, size, travel)
}

// Only inspect bodies when a route is first set or needs repair. Reserve the
// approach of the preceding carrier too, not just where they happen to be now.
fn occupants(w: &World, actor: &Entity, site: &WorkSite) -> Vec<DockOccupant> {
    let mut bodies = Vec::new();
    for other in w.entities.roster(Roster::Mobile) {
        if other.id == actor.id
            || other.owner_id != actor.owner_id
            || other.hp <= 0
            || other.garrisoned_in_id.is_some()
        {
            continue;
        }
        let radius = w.actor_profile(other).radius;
        let mut add = |position: Vec2i| {
            if in_building_strike_range(&position, &site.position, site.size, MILLI_TILE + radius) {
                bodies.push(DockOccupant { position, radius });
            }
        };
        add(point(other));
        if let Some(end) = other.waypoints.last() {
            add(end.clone());
        }
    }
    bodies
}

/// A worker can touch two solid buildings from one tile. If a neighbour is
/// trying to leave through it, finish unloading, then step to a free work
/// berth. The owner of the other order is never displaced or redirected.
pub(super) fn release_lane(w: &World, id: u32, workplace: u32) -> Vec<Vec2i> {
    let Some((worker, site)) = w.entities.get(id).zip(w.entities.get(workplace)) else {
        return Vec::new();
    };
    if !arrived(w, worker, site) {
        return Vec::new();
    }
    let radius = w.actor_profile(worker).radius;
    let waiting = w.entities.roster(Roster::Mobile).any(|other| {
        let Some(next) = other.waypoints.first() else {
            return false;
        };
        if other.owner_id != worker.owner_id || other.garrisoned_in_id.is_some() || other.hp <= 0 {
            return false;
        }
        let dx = i64::from(worker.x - other.x);
        let dy = i64::from(worker.y - other.y);
        let reach = i64::from(2 * radius + w.actor_profile(other).radius);
        dx * dx + dy * dy <= reach * reach
            && dx * i64::from(next.x - other.x) + dy * i64::from(next.y - other.y) > 0
    });
    if waiting {
        route(w, worker, site, true)
    } else {
        Vec::new()
    }
}

pub(super) fn route(w: &World, actor: &Entity, target: &Entity, stalled: bool) -> Vec<Vec2i> {
    let def = w.get_def_for_entity(target);
    let travel = profile(w, actor);
    let from = point(actor);
    let site = WorkSite {
        position: point(target),
        shape: def.footprint.shape,
        size: footprint(target, def),
        radius: def.footprint.radius_milli.unwrap_or(300),
        farm: field(def),
    };
    let rotation = if stalled {
        1 + (w.tick / REVIEW) as usize % 8
    } else {
        0
    };
    if site.farm {
        let bodies = occupants(w, actor, &site);
        return work_approach(&w.nav, (actor.id, &from), &site, travel, &bodies, rotation);
    }
    if crate::engine::plots::open(&def.footprint, site.size) {
        // Reserve bodies for both stalls at once. The centre aisle isn't a
        // workstation, even when the whole plot is staffed.
        let mut bodies = occupants(w, actor, &site);
        if stalled {
            bodies.push(DockOccupant {
                position: actor.waypoints.last().unwrap_or(&from).clone(),
                radius: travel.radius,
            });
        }
        return frontage::route(
            &from,
            &site.position,
            site.size,
            &def.footprint,
            |at, size| {
                let stall = WorkSite {
                    position: at.clone(),
                    size,
                    ..site
                };
                work_approach(&w.nav, (actor.id, &from), &stall, travel, &bodies, rotation)
            },
        );
    }
    let direct = building_attack_path(&w.nav, &from, &site.position, site.size, travel);
    let Some(end) = direct.last() else {
        return direct;
    };
    if site.shape != EntityDefFootprintShape::Grid {
        return direct;
    }
    let mut bodies = occupants(w, actor, &site);
    let occupied = bodies
        .iter()
        .any(|b| distance_sq(end, &b.position) < ((travel.radius + b.radius + 48) as u128).pow(2));
    if !stalled && !occupied && contact(&w.nav, end, &site.position, site.size, travel) {
        return direct;
    }
    if stalled {
        bodies.push(DockOccupant {
            position: actor.waypoints.last().unwrap_or(&from).clone(),
            radius: travel.radius,
        });
    }
    let alternate = work_approach(&w.nav, (actor.id, &from), &site, travel, &bodies, rotation);
    if alternate
        .last()
        .is_some_and(|p| contact(&w.nav, p, &site.position, site.size, travel))
    {
        alternate
    } else if !stalled && occupied && contact(&w.nav, end, &site.position, site.size, travel) {
        // An unoccupied end was already checked above.
        direct
    } else {
        // The caller may choose another store or wait without dropping cargo.
        Vec::new()
    }
}
