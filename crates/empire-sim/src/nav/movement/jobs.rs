use empire_contracts::generated::{
    CombatStance, EntityActionState as Action, EntityDefFootprint, EntityDefFootprintShape,
    EntityKind, Vec2i,
};

use crate::economy::{compute_interact_reach, is_within_interact_reach};
use crate::engine::{Entity, World};
use crate::math::milli_to_tile;
use crate::nav::clearance::tile_center;
use crate::nav::work::sq;
use crate::nav::{
    DockOccupant, MotionGrid, SiegeBerthRequest, SiegeBody, TravelProfile, WorkSite,
    building_strike_reach, frontage, hull_separation_radius, plan_route, siege_approach,
    standing_point, work_approach,
};

pub(super) fn position(e: &Entity) -> Vec2i {
    Vec2i { x: e.x, y: e.y }
}

pub(super) fn work_target(e: &Entity) -> Option<u32> {
    match e.action {
        Action::Gathering => e.gather_target_id,
        Action::Returning => e.drop_off_target_id,
        Action::Building => e.target_entity_id,
        _ => None,
    }
}

fn street_crew(e: &Entity, fp: &EntityDefFootprint) -> bool {
    matches!(e.action, Action::Building | Action::Repairing)
        && crate::engine::plots::open(fp, (fp.tiles_x.unwrap_or(1), fp.tiles_y.unwrap_or(1)))
}

pub(super) fn job_target<'a>(world: &'a World, e: &Entity) -> Option<&'a Entity> {
    let working = matches!(
        e.action,
        Action::Gathering | Action::Returning | Action::Building
    );
    let id = if working {
        work_target(e)
    } else {
        e.target_entity_id
    }?;
    let target = world.entities.get(id)?;
    if target.action == Action::Dead {
        return None;
    }
    let def = world.get_def_for_entity(e);
    let td = world.get_def_for_entity(target);
    let street = street_crew(e, &td.footprint);
    if e.action == Action::Repairing && !street {
        return None;
    }
    let from = position(e);
    let at = position(target);
    if working && def.gatherer.is_some() || street {
        let inside = is_within_interact_reach(
            &from,
            e.action,
            def,
            &at,
            td,
            (target.footprint_tiles_x, target.footprint_tiles_y),
        );
        return (!e.waypoints.is_empty() || !inside).then_some(target);
    }
    let fp = &td.footprint;
    let radius = def.footprint.radius_milli.unwrap_or(300);
    let weapon = def.combat.as_ref().and_then(|c| c.weapons.first());
    if !working
        && td.kind == EntityKind::Building
        && fp.shape == EntityDefFootprintShape::Grid
        && let Some(weapon) = weapon
    {
        let reach = building_strike_reach(
            weapon.max_range_milli,
            weapon.projectile_speed_milli_per_tick,
            radius,
            0,
        );
        return (e.stance != CombatStance::StandGround
            && !frontage::in_range(
                &from,
                &at,
                (fp.tiles_x.unwrap_or(1), fp.tiles_y.unwrap_or(1)),
                fp,
                weapon.projectile_speed_milli_per_tick,
                reach,
            ))
        .then_some(target);
    }
    let reach = if working {
        compute_interact_reach(td, radius)
    } else if def.combat.is_some() && e.stance != CombatStance::StandGround {
        let extent = if fp.shape == EntityDefFootprintShape::Grid {
            fp.tiles_x.unwrap_or(1).max(fp.tiles_y.unwrap_or(1)) * 500
        } else {
            hull_separation_radius(fp.radius_milli, fp.passability_mask)
                + hull_separation_radius(def.footprint.radius_milli, def.footprint.passability_mask)
                - radius
        };
        extent + weapon.map_or(0, |w| w.max_range_milli)
    } else {
        return None;
    };
    (sq(&from, &at) > i128::from(reach).pow(2)).then_some(target)
}

pub(super) type Crews = super::linked_routes::TargetRoster;

fn nearby_and_crew(nearby: Vec<i32>, crew: &[(u32, u32)]) -> Vec<u32> {
    // Preserve the old sorted-set union even for wrapped u32 entity IDs.
    let mut ids: Vec<_> = nearby.into_iter().map(|id| id as u32).collect();
    ids.extend(crew.iter().map(|&(_, id)| id));
    ids.sort_unstable();
    ids.dedup();
    ids
}

#[test]
fn nearby_and_crew_matches_the_ordered_set_with_duplicates_and_wrapped_ids() {
    let nearby = vec![i32::MIN, -1, 2, 4, 8, 10];
    let crew = [(4, 2), (4, 5), (4, 8), (4, u32::MAX)];
    let old: std::collections::BTreeSet<_> = nearby
        .iter()
        .map(|&id| id as u32)
        .chain(crew.iter().map(|&(_, id)| id))
        .collect();
    assert!(nearby_and_crew(nearby, &crew).into_iter().eq(old));
}

pub(super) fn work_path(
    world: &World,
    spatial: &MotionGrid,
    crews: &Crews,
    e: &Entity,
    target: &Entity,
    p: TravelProfile<'_>,
    rotation: usize,
) -> Vec<Vec2i> {
    let def = world.get_def_for_entity(target);
    let fp = &def.footprint;
    let size = (fp.tiles_x.unwrap_or(1), fp.tiles_y.unwrap_or(1));
    let crew = crews.members(target.id);
    let ids = nearby_and_crew(
        spatial.query_radius(
            target.x,
            target.y,
            size.0.max(size.1) * 500 + p.radius + 2070,
        ),
        crew,
    );
    let mut bodies = Vec::new();
    for id in ids {
        if id == e.id || id == target.id {
            continue;
        }
        let Some(other) = world.entities.get(id) else {
            continue;
        };
        let radius = world
            .get_def_for_entity(other)
            .footprint
            .radius_milli
            .unwrap_or(300);
        bodies.push(DockOccupant {
            position: position(other),
            radius,
        });
        if (work_target(other).is_some()
            || other.target_entity_id == Some(target.id) && street_crew(other, fp))
            && let Some(end) = other.waypoints.last()
        {
            bodies.push(DockOccupant {
                position: end.clone(),
                radius,
            });
        }
    }
    let from = position(e);
    frontage::route(&from, &position(target), size, fp, |at, size| {
        let site = WorkSite {
            position: at.clone(),
            shape: fp.shape,
            size,
            radius: fp.radius_milli.unwrap_or(300),
            farm: def.resource_node.as_ref().is_some_and(|r| r.is_farm),
        };
        work_approach(&world.nav, (e.id, &from), &site, p, &bodies, rotation)
    })
}

pub(super) fn siege_path(
    world: &World,
    spatial: &MotionGrid,
    crews: &Crews,
    e: &Entity,
    target: &Entity,
    p: TravelProfile<'_>,
    retry: bool,
) -> Vec<Vec2i> {
    let td = world.get_def_for_entity(target);
    let footprint = (
        target
            .footprint_tiles_x
            .or(td.footprint.tiles_x)
            .unwrap_or(1),
        target
            .footprint_tiles_y
            .or(td.footprint.tiles_y)
            .unwrap_or(1),
    );
    let reach = |other: &Entity, radius| {
        world
            .get_def_for_entity(other)
            .combat
            .as_ref()
            .and_then(|def| def.weapons.first())
            .filter(|w| w.projectile_speed_milli_per_tick == 0)
            .map(|w| {
                building_strike_reach(
                    w.max_range_milli,
                    w.projectile_speed_milli_per_tick,
                    radius,
                    0,
                )
            })
    };
    let melee_reach = reach(e, p.radius);
    let crew = crews.members(target.id);
    let mut bodies = Vec::new();
    if let Some(reach_value) = melee_reach {
        let query_radius = footprint.0.max(footprint.1) * 500 + reach_value + 2000;
        let ids = nearby_and_crew(spatial.query_radius(target.x, target.y, query_radius), crew);
        for id in ids {
            if id == e.id {
                continue;
            }
            let Some(other) = world.entities.get(id) else {
                continue;
            };
            let radius = world
                .get_def_for_entity(other)
                .footprint
                .radius_milli
                .unwrap_or(300);
            let is_fighting = matches!(other.action, Action::Attacking | Action::Idle)
                || other.attack_move_target.is_some();
            bodies.push(SiegeBody {
                position: position(other),
                radius,
                melee_reach: if is_fighting && other.target_entity_id == Some(target.id) {
                    reach(other, radius)
                } else {
                    None
                },
                last_waypoint: other.waypoints.last().cloned(),
            });
        }
    }
    let from = position(e);
    let center = position(target);
    let berth = |center: &Vec2i, footprint| {
        siege_approach(
            &world.nav,
            &SiegeBerthRequest {
                start: &from,
                center,
                footprint,
                profile: p,
                melee_reach,
                crew_size: crew.len(),
                retry,
                previous: e.waypoints.last(),
            },
            &bodies,
        )
    };
    if melee_reach.is_some() {
        frontage::route(&from, &center, footprint, &td.footprint, berth)
    } else {
        berth(&center, footprint)
    }
}

pub(super) fn job_path(
    world: &World,
    spatial: &MotionGrid,
    crews: &Crews,
    e: &Entity,
    job: &Entity,
    p: TravelProfile<'_>,
) -> (Vec<Vec2i>, Option<u32>) {
    let def = world.get_def_for_entity(e);
    let td = world.get_def_for_entity(job);
    if def.gatherer.is_some() && work_target(e) == Some(job.id) || street_crew(e, &td.footprint) {
        (work_path(world, spatial, crews, e, job, p, 0), None)
    } else if def.combat.is_some()
        && td.kind == EntityKind::Building
        && td.footprint.shape == EntityDefFootprintShape::Grid
    {
        (siege_path(world, spatial, crews, e, job, p, false), None)
    } else {
        let (route, follows) = approach(world, &position(e), &position(job), p);
        (route, follows.then_some(job.id))
    }
}

fn approach(world: &World, e: &Vec2i, target: &Vec2i, p: TravelProfile<'_>) -> (Vec<Vec2i>, bool) {
    let nav = &world.nav;
    let (tx, ty) = (milli_to_tile(target.x), milli_to_tile(target.y));
    if nav.is_walkable(tx, ty, p.mask, p.team, p.excluded_tiles) {
        let Some(goal) = standing_point(nav, target, p) else {
            return (Vec::new(), false);
        };
        if &goal == target && crate::nav::clear_shortcut(nav, e, target, p) {
            // The TS shortcut returns the live target object as its waypoint.
            return (vec![goal], true);
        }
        return (plan_route(nav, e, &goal, p, None), false);
    }
    for r in 1i32..=8 {
        let mut points = Vec::new();
        for y in ty - r..=ty + r {
            for x in tx - r..=tx + r {
                if (tx - x).abs().max((ty - y).abs()) == r
                    && nav.is_walkable(x, y, p.mask, p.team, None)
                    && let Some(p) = standing_point(nav, &tile_center(x, y), p)
                {
                    points.push(p);
                }
            }
        }
        points.sort_by_key(|p| (sq(p, target), sq(p, e), p.y, p.x));
        if !points.is_empty() {
            for point in points {
                let route = plan_route(nav, e, &point, p, None);
                if !route.is_empty() {
                    return (route, false);
                }
            }
            break;
        }
    }
    (Vec::new(), false)
}
