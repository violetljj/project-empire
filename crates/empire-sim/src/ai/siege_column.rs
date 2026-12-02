use super::{field::preferred, siege};
use crate::ai::battlefield::{distance_sq, distance_to_point, square};
use crate::ai::scout_memory::position;
use crate::ai::{
    MarchOrder, OrderBudget, ScoutMemory, TacticalFrame, UnitMicro, breaks_buildings,
    clear_siege_shot, primary_weapon, structure_priority, unit_micro::has_escort,
};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{dist_milli, normalize_milli};
use empire_contracts::generated::{
    EntityActionState as Action, EntityDefFootprintShape, EntityKind, FormationType, Vec2i,
};
use std::cmp::Reverse;

pub(super) fn detach<'a>(
    frame: &TacticalFrame<'_>,
    memory: &ScoutMemory,
    budget: &mut OrderBudget<'_>,
    orders: &mut UnitMicro,
    force: Vec<&'a Unit>,
) -> Vec<&'a Unit> {
    let machines: Vec<_> = force.iter().copied().filter(|u| siege(frame, u)).collect();
    let Some(&first) = machines.first() else {
        return force;
    };
    let battery = machines
        .iter()
        .copied()
        .find(|u| breaks_buildings(frame.definition(u)))
        .unwrap_or(first);
    let troops: Vec<_> = force
        .into_iter()
        .filter(|u| !siege(frame, u) && !orders.crews.boarding(u.id))
        .collect();
    let mut guards = troops.clone();
    guards.sort_by_key(|g| (distance_sq(g, battery), g.id));
    guards.truncate(2);
    let known: Vec<_> = memory
        .campaign_contacts()
        .filter(|s| !s.vacated)
        .map(|s| &s.entity)
        .collect();
    let rank = |e: &Unit| structure_priority(frame.enemy_definition(e));
    let mut structures: Vec<_> = known
        .iter()
        .copied()
        .filter(|e| {
            frame
                .enemy_definition(e)
                .is_some_and(|d| d.kind == EntityKind::Building)
        })
        .collect();
    structures.sort_by_key(|e| (Reverse(rank(e)), distance_sq(e, battery), e.id));
    let primary = memory.objective.as_ref().map(|s| &s.entity);
    if let Some(primary) = primary
        && structures.first().is_some_and(|s| rank(primary) >= rank(s))
        && let Some(i) = structures.iter().position(|s| s.id == primary.id)
    {
        structures[..=i].rotate_right(1);
    }
    let objective = structures
        .first()
        .copied()
        .or(primary)
        .or_else(|| preferred(frame, &position(battery), &known, false));
    let Some(objective) = objective else {
        return troops;
    };
    let guards_close = guards.len() == 2
        && guards
            .iter()
            .all(|g| distance_sq(g, battery) <= square(5200));
    let intruders: Vec<_> = frame
        .enemies
        .near(&position(battery), 5500)
        .into_iter()
        .copied()
        .filter(|e| {
            frame.enemy_definition(e).is_some_and(|d| {
                d.kind == EntityKind::Unit && d.combat.is_some() && d.gatherer.is_none()
            })
        })
        .collect();
    if let Some(intercept) =
        preferred(frame, &position(battery), &intruders, false).filter(|_| guards_close)
    {
        orders.focus(frame, budget, &guards, intercept);
    } else {
        let (x, y) = normalize_milli(objective.x - battery.x, objective.y - battery.y);
        let screen = Vec2i {
            x: battery.x + 2 * x,
            y: battery.y + 2 * y,
        };
        let displaced: Vec<_> = guards
            .iter()
            .copied()
            .filter(|g| {
                distance_to_point(g, &screen) > square(1700)
                    || g.action == Action::Attacking
                    || orders.has_focus(g.id)
            })
            .collect();
        orders.move_units(
            frame,
            budget,
            &displaced,
            MarchOrder {
                key: "screen-siege",
                target: &screen,
                assault: false,
                formation: FormationType::Line,
                interval: 48,
            },
        );
    }

    for gun in machines {
        if !orders.manual_siege.contains(&gun.id) || !budget.available(gun.id) {
            continue;
        }
        if !has_escort(frame, gun) {
            if gun.id != battery.id
                && guards_close
                && frame
                    .home
                    .is_some_and(|home| distance_sq(gun, home) < distance_sq(battery, home))
                && frame.safe_leg(&position(gun), &position(battery))
            {
                orders.move_units(
                    frame,
                    budget,
                    &[gun],
                    MarchOrder {
                        key: "join-siege-column",
                        target: &position(battery),
                        assault: false,
                        formation: FormationType::Box,
                        interval: 120,
                    },
                );
            } else if matches!(gun.action, Action::Moving | Action::Attacking)
                || orders.has_focus(gun.id)
            {
                orders.halt(frame, budget, &[gun.id]);
            }
            continue;
        }
        let Some(weapon) = frame.definition(gun).and_then(primary_weapon) else {
            continue;
        };
        let can_fire = |e: &Unit| {
            if frame
                .enemies
                .items()
                .binary_search_by_key(&e.id, |u| u.id)
                .is_err()
            {
                return false;
            }
            let half = frame.enemy_definition(e).map_or(300, |d| {
                if d.footprint.shape == EntityDefFootprintShape::Grid {
                    d.footprint.tiles_x.unwrap_or(1) * 500
                } else {
                    d.footprint.radius_milli.unwrap_or(300)
                }
            });
            let distance = distance_sq(gun, e);
            distance >= square(weapon.min_range_milli)
                && distance <= square(weapon.max_range_milli + half)
                && clear_siege_shot(frame, gun, e)
        };
        let breaches = breaks_buildings(frame.definition(gun));
        let structure = structures.iter().copied().find(|e| can_fire(e));
        let unit = if !breaches || structure.is_none() {
            let visible: Vec<_> = frame
                .enemies
                .near(
                    &position(gun),
                    weapon.max_range_milli + frame.ranges.footprint,
                )
                .into_iter()
                .copied()
                .filter(|e| {
                    frame
                        .enemy_definition(e)
                        .is_some_and(|d| d.kind == EntityKind::Unit)
                        && can_fire(e)
                })
                .collect();
            preferred(frame, &position(gun), &visible, false)
        } else {
            None
        };
        if let Some(mark) = if breaches {
            structure.or(unit)
        } else {
            unit.or(structure)
        } {
            orders.focus(frame, budget, &[gun], mark);
            continue;
        }
        let range = (weapon.min_range_milli + 500).max(weapon.max_range_milli - 400);
        let distance = dist_milli(gun.x, gun.y, objective.x, objective.y);
        let stride = (distance - i64::from(range)).min(3000);
        if stride > 0 {
            let target = Vec2i {
                x: gun.x + (i64::from(objective.x - gun.x) * stride / distance) as i32,
                y: gun.y + (i64::from(objective.y - gun.y) * stride / distance) as i32,
            };
            orders.move_units(
                frame,
                budget,
                &[gun],
                MarchOrder {
                    key: &format!("approach-{}", objective.id),
                    target: &target,
                    assault: false,
                    formation: FormationType::Box,
                    interval: 40,
                },
            );
        }
    }
    troops
        .into_iter()
        .filter(|u| !guards.iter().any(|g| g.id == u.id))
        .collect()
}
