use super::battlefield::{distance_sq, distance_to_point, movement_speed, square};
use super::resource_priorities::ceil_quotient;
use super::scout_memory::position;
use super::{
    Fortification, OrderBudget, TacticalFrame, breaks_buildings, effective_burst, primary_weapon,
};
use crate::engine::VisibleEntityView as Unit;
use crate::math::dist_milli;
use empire_contracts::generated::{EntityKind, Vec2i};

pub fn escorted(gun: &Unit, troops: &[&Unit]) -> bool {
    troops
        .iter()
        .filter(|unit| distance_sq(unit, gun) <= square(6500))
        .take(2)
        .count()
        == 2
}

pub fn can_storm(frame: &TacticalFrame<'_>, troops: &[&Unit], fort: &Unit) -> bool {
    let Some(building) = frame
        .enemy_definition(fort)
        .filter(|def| def.kind == EntityKind::Building)
    else {
        return true;
    };
    let Some(battery) = primary_weapon(building) else {
        return true;
    };
    if !fort.is_complete
        && i64::from(fort.construction_work_done) * 5
            < i64::from(fort.construction_work_total.max(1)) * 4
    {
        return true;
    }
    let mut outgoing = 0;
    let mut incoming = 0;
    let mut hp = 0;
    let mut count = 0;
    for unit in troops {
        let Some(def) = frame.definition(unit) else {
            continue;
        };
        let Some(weapon) = primary_weapon(def) else {
            continue;
        };
        outgoing +=
            1000 * i128::from(effective_burst(def, building)) / i128::from(weapon.reload_ticks);
        incoming +=
            1000 * i128::from(effective_burst(building, def)) / i128::from(battery.reload_ticks);
        hp += i128::from(unit.hp);
        count += 1;
    }
    let volleys = if building
        .garrison
        .as_ref()
        .is_some_and(|g| g.extra_arrows_per_unit.to_bits() << 1 != 0)
    {
        2
    } else {
        1
    };
    count > 0 && hp * outgoing * count >= 2 * i128::from(fort.hp) * incoming * volleys
}

pub fn exposed_at_fort<'a>(
    frame: &TacticalFrame<'a>,
    budget: &OrderBudget<'_>,
    fort: &Fortification,
) -> Vec<&'a Unit> {
    let Some(home) = frame.home else {
        return Vec::new();
    };
    let mut locals: Vec<_> = frame
        .army
        .iter()
        .copied()
        .filter(|u| distance_to_point(u, &fort.position) < square(fort.radius + 6500))
        .collect();
    let siege = frame.rules.micro_depth >= 2
        && frame
            .enemies
            .items()
            .iter()
            .find(|u| u.id == fort.id)
            .is_some_and(|u| !can_storm(frame, &locals, u));
    locals.retain(|unit| {
        if distance_to_point(unit, &fort.position) >= square(fort.radius)
            || distance_sq(unit, home) <= square(6500)
            || !budget.available(unit.id)
        {
            return false;
        }
        let mut support = 0;
        for ally in frame
            .army
            .iter()
            .filter(|u| distance_sq(unit, u) <= square(6500))
        {
            support += 1;
            if breaks_buildings(frame.definition(ally)) {
                return false;
            }
        }
        if siege || support < 6 {
            return true;
        }
        let mut defenders = 0;
        frame.enemies.any(&position(unit), 6500, |e| {
            if frame.enemy_definition(e).is_some_and(|d| {
                d.kind == EntityKind::Unit && d.combat.is_some() && d.gatherer.is_none()
            }) {
                defenders += 1;
            }
            false
        });
        (support < 12 || support < 2 * defenders + 4) && (defenders + 2) * 2 >= support * 3
    });
    locals
}

pub fn clear_siege_shot(frame: &TacticalFrame<'_>, gun: &Unit, target: &Unit) -> bool {
    let Some(weapon) = frame
        .definition(gun)
        .and_then(primary_weapon)
        .filter(|w| w.friendly_fire && w.splash_radius_milli != 0)
    else {
        return true;
    };
    let distance = dist_milli(gun.x, gun.y, target.x, target.y);
    if distance < i64::from(weapon.min_range_milli) {
        return false;
    }
    let flight = ceil_quotient(
        distance,
        i64::from(weapon.projectile_speed_milli_per_tick.max(1)),
    );
    let margin = |speed| {
        i64::from(weapon.splash_radius_milli)
            + i64::from(speed) * (flight + i64::from(frame.rules.cadence))
    };
    let fastest = frame
        .own
        .items()
        .iter()
        .filter_map(|u| frame.definition(u))
        .map(movement_speed)
        .max()
        .unwrap_or(0);
    !frame.own.any(
        &position(target),
        margin(fastest).min(i64::from(i32::MAX)) as i32,
        |ally| {
            let speed = frame.definition(ally).map_or(0, movement_speed);
            distance_sq(ally, target) <= i128::from(margin(speed)).pow(2)
        },
    )
}

pub fn march_columns<'a>(force: &[&'a Unit], objective: Option<&Vec2i>) -> Vec<Vec<&'a Unit>> {
    let Some(objective) = objective.filter(|_| force.len() >= 4) else {
        return vec![force.to_vec()];
    };
    let mut ordered = force.to_vec();
    ordered.sort_by_key(|u| (distance_to_point(u, objective), u.id));
    let mut columns: Vec<Vec<&Unit>> = Vec::new();
    for unit in ordered {
        if let Some(column) = columns
            .iter_mut()
            .find(|c| distance_sq(c[0], unit) <= square(7500))
        {
            column.push(unit);
        } else {
            columns.push(vec![unit]);
        }
    }
    columns
}
