use std::collections::BTreeSet;

use empire_contracts::generated::{EntityActionState as Action, EntityKind, Vec2i};

use super::{Residents, alive, config::IdleWalkRule, sheltering};
use crate::{
    economy::{
        gathering::distance_sq,
        world_helpers::{point, profile, tile_center},
    },
    engine::{Entity, World},
    math::{MILLI_TILE, SeededRng, StateHasher, milli_to_tile},
    nav::{clear_sweep, plan_route},
};

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct Stroll {
    goal: Option<Vec2i>,
    next_tick: u32,
}

impl Stroll {
    fn owns_route(&self, actor: &Entity) -> bool {
        actor.action == Action::Moving
            && actor.march_goal.is_none()
            && self.goal.is_some()
            && actor.waypoints.last() == self.goal.as_ref()
    }

    pub(super) fn available(&self, actor: &Entity) -> bool {
        !sheltering(actor)
            && (actor.action == Action::Idle && actor.waypoints.is_empty()
                || self.owns_route(actor))
            && actor.command_queue.is_empty()
            && actor.attack_move_target.is_none()
            && actor.target_entity_id.is_none()
            && actor.guard_target_id.is_none()
            && actor.gather_target_id.is_none()
            && actor.transport_landing.is_none()
            && actor.carry_amount == 0
    }

    pub(super) fn interrupt(&mut self, world: &mut World, id: u32) {
        if let Some(actor) = world.entities.get_mut(id)
            && self.owns_route(actor)
            && !sheltering(actor)
        {
            actor.replace_waypoints(Vec::new());
            actor.action = Action::Idle;
        }
        self.goal = None;
    }

    pub(super) fn write_hash(&self, h: &mut StateHasher) {
        if self.next_tick != 0 || self.goal.is_some() {
            h.write_string("idle_walk");
            h.write_int(self.next_tick as i32);
            if let Some(goal) = &self.goal {
                h.write_int(goal.x);
                h.write_int(goal.y);
            }
        }
    }
}

impl Residents {
    pub(super) fn walk_idle_residents(&mut self, world: &mut World) {
        let Some(rule) = self.rules.idle_walk else {
            return;
        };
        // A started walk must still be retired. Otherwise there is no
        // reason to reserve the whole street until someone can leave home.
        if self.homes.is_empty()
            || !self.people.values().any(|p| {
                p.stroll.goal.is_some()
                    || (p.job.is_none() && p.draft.is_none() && world.tick >= p.stroll.next_tick)
            })
        {
            return;
        }

        // Reserve the occupied tiles and the ends of trips that are already under way.
        let mut reserved: BTreeSet<_> = world
            .entities
            .roster(crate::engine::Roster::UnitsAndBuildings)
            .filter(|e| {
                alive(e)
                    && e.garrisoned_in_id.is_none()
                    && world.get_def_for_entity(e).kind == EntityKind::Unit
            })
            .map(|e| (milli_to_tile(e.x), milli_to_tile(e.y)))
            .chain(
                self.people
                    .values()
                    .filter_map(|p| p.stroll.goal.as_ref())
                    .map(|goal| (milli_to_tile(goal.x), milli_to_tile(goal.y))),
            )
            .collect();
        for (&id, person) in &mut self.people {
            let Some(actor) = world.entities.get(id) else {
                continue;
            };
            let mut rng =
                SeededRng::new(world.config.seed as u32 ^ id ^ world.tick.rotate_left(16));
            let rest = rule.rest_min_ticks
                + rng.next_uint32() % (rule.rest_max_ticks - rule.rest_min_ticks + 1);
            if person.stroll.goal.is_some() {
                if !actor.command_queue.is_empty() && person.stroll.owns_route(actor) {
                    person.stroll.interrupt(world, id);
                } else if !person.stroll.owns_route(actor) || sheltering(actor) {
                    person.stroll.goal = None;
                }
                if person.stroll.goal.is_none() {
                    person.stroll.next_tick = world.tick.saturating_add(rest);
                }
                continue;
            }
            if person.job.is_some()
                || person.draft.is_some()
                || world.tick < person.stroll.next_tick
                || !person.stroll.available(actor)
            {
                continue;
            }
            // A resident waiting for housing may still visit the closest completed home.
            let home = person.home.or_else(|| {
                self.homes
                    .iter()
                    .filter(|(_, h)| h.owner == person.owner)
                    .filter_map(|(&id, _)| {
                        Some((
                            distance_sq(&point(actor), &point(world.entities.get(id)?)),
                            id,
                        ))
                    })
                    .min()
                    .map(|(_, id)| id)
            });
            let Some(house) = home.and_then(|id| world.entities.get(id)) else {
                continue;
            };
            person.stroll.next_tick = world.tick.saturating_add(rest);
            let Some((goal, path)) = choose_route(world, actor, house, rule, &reserved, &mut rng)
            else {
                continue;
            };
            reserved.insert((milli_to_tile(goal.x), milli_to_tile(goal.y)));
            person.stroll.goal = Some(goal);
            let actor = world.entities.get_mut(id).expect("living resident");
            actor.cancel_march();
            actor.replace_waypoints(path);
            actor.action = Action::Moving;
        }
    }
}

fn choose_route(
    world: &World,
    actor: &Entity,
    house: &Entity,
    rule: IdleWalkRule,
    reserved: &BTreeSet<(i32, i32)>,
    rng: &mut SeededRng,
) -> Option<(Vec2i, Vec<Vec2i>)> {
    let center = point(house);
    let radius = rule.radius_tiles;
    let radius_sq = (u128::from(radius.unsigned_abs()) * MILLI_TILE as u128).pow(2);
    let (cx, cy) = (milli_to_tile(center.x), milli_to_tile(center.y));
    let travel = profile(world, actor);
    let mut candidates = Vec::new();
    for y in
        (cy.saturating_sub(radius)).max(0)..=(cy.saturating_add(radius)).min(world.map.height - 1)
    {
        for x in (cx.saturating_sub(radius)).max(0)
            ..=(cx.saturating_add(radius)).min(world.map.width - 1)
        {
            let goal = tile_center(x, y);
            if !reserved.contains(&(x, y))
                && distance_sq(&center, &goal) <= radius_sq
                && world.nav.is_walkable(x, y, travel.mask, travel.team, None)
                && clear_sweep(&world.nav, &goal, &goal, travel)
            {
                candidates.push((rng.next_uint32(), x, y));
            }
        }
    }
    candidates.sort_unstable();
    for (_, x, y) in candidates {
        let goal = tile_center(x, y);
        let path = plan_route(&world.nav, &point(actor), &goal, travel, None);
        if path.last() == Some(&goal) {
            return Some((goal, path));
        }
    }
    None
}
