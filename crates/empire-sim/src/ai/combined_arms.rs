use super::battlefield::{distance_sq, distance_to_point, movement_speed, square};
use super::scout_memory::position;
use super::{
    MarchOrder, OrderBudget, TacticalFrame, UnitMicro, effective_burst, has_tag, primary_weapon,
};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{dist_milli, normalize_milli};
use empire_contracts::generated::{EntityDef, EntityKind, FormationType, Vec2i};
use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet};

#[path = "combined_engagement.rs"]
mod engagement;

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct CombinedArms {
    regrouping: BTreeMap<u32, RegroupOrder>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct RegroupOrder {
    until: u32,
    point: Vec2i,
}

impl CombinedArms {
    pub fn regroup(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        commands: &mut UnitMicro,
        group: &[&Unit],
    ) {
        let Some(home) = frame.home.filter(|_| frame.rules.micro_depth != 0) else {
            return;
        };
        let now = frame.view.tick;
        let live: BTreeSet<_> = group.iter().map(|u| u.id).collect();
        self.regrouping
            .retain(|&id, order| now < order.until && live.contains(&id));
        let available: Vec<_> = group
            .iter()
            .copied()
            .filter(|u| {
                budget.available(u.id)
                    && frame
                        .definition(u)
                        .is_some_and(|def| def.locomotion.is_some())
            })
            .collect();
        for &unit in &available {
            if let Some(previous) = self.regrouping.get(&unit.id) {
                if distance_to_point(unit, &previous.point) <= square(2000) {
                    self.regrouping.remove(&unit.id);
                } else {
                    budget.hold(&[unit.id]);
                }
            }
        }
        let hostile = |e: &Unit| {
            frame.enemy_definition(e).is_some_and(|def| {
                def.kind == EntityKind::Unit
                    && primary_weapon(def).is_some()
                    && def.gatherer.is_none()
            })
        };
        if !frame.enemies.items().iter().any(|e| hostile(e)) {
            return;
        }
        let mut range = 0;
        let mut forts = BTreeMap::new();
        for &fort in frame.own.items() {
            let Some(def) = frame
                .definition(fort)
                .filter(|d| d.kind == EntityKind::Building && fort.is_complete)
            else {
                continue;
            };
            let Some(weapon) = primary_weapon(def) else {
                continue;
            };
            let reach = weapon.max_range_milli + 500 * def.footprint.tiles_x.unwrap_or(1);
            range = range.max(reach);
            forts.insert(fort.id, square(reach));
        }
        let covered = |unit| {
            distance_sq(unit, home) <= square(6500)
                || frame.own.any(&position(unit), range, |fort| {
                    forts
                        .get(&fort.id)
                        .is_some_and(|&radius| distance_sq(unit, fort) <= radius)
                })
        };
        let available_ids: BTreeSet<_> = available.iter().map(|u| u.id).collect();
        let mut seen = BTreeSet::new();
        for lead in available {
            if seen.contains(&lead.id) || !budget.available(lead.id) || covered(lead) {
                continue;
            }
            let mut threats: Vec<_> = frame
                .enemies
                .near(&position(lead), 6800)
                .into_iter()
                .copied()
                .filter(|e| hostile(e))
                .collect();
            if threats.is_empty() {
                continue;
            }
            threats.sort_by_key(|e| e.id);
            let allies: Vec<_> = frame
                .army
                .iter()
                .copied()
                .filter(|u| distance_sq(u, lead) <= square(5500))
                .collect();
            seen.extend(allies.iter().map(|u| u.id));
            let strength = local_power(
                &allies,
                &threats,
                |u| frame.definition(u),
                |e| frame.enemy_definition(e),
            );
            let opponent = local_power(
                &threats,
                &allies,
                |e| frame.enemy_definition(e),
                |u| frame.definition(u),
            );
            if strength * 100 >= opponent * 68 {
                continue;
            }
            let retreat: Vec<_> = allies
                .into_iter()
                .filter(|u| {
                    available_ids.contains(&u.id)
                        && !covered(u)
                        && budget.available(u.id)
                        && !frame.definition(u).is_some_and(|def| has_tag(def, "siege"))
                })
                .collect();
            if retreat.is_empty() {
                continue;
            }
            let origin = center(&retreat);
            let shelter = frame
                .own
                .nearest(
                    &origin,
                    None,
                    |fort| {
                        (fort.id == home.id || forts.contains_key(&fort.id))
                            && frame.safe_leg(&origin, &position(fort))
                    },
                    |a, b| a.id < b.id,
                )
                .copied();
            let point = shelter.map(position).unwrap_or_else(|| {
                let direction = direction_from(&origin, &center(&threats));
                bounded(
                    frame,
                    origin.x + direction.0 * 4,
                    origin.y + direction.1 * 4,
                )
            });
            if !frame.safe_leg(&origin, &point) {
                continue;
            }
            let key = format!("regroup-{}", shelter.unwrap_or(lead).id);
            if commands.move_units(
                frame,
                budget,
                &retreat,
                order(&key, &point, FormationType::Box, 48),
            ) {
                for &unit in &retreat {
                    let speed = frame.definition(unit).map_or(0, movement_speed).max(1);
                    let distance = dist_milli(unit.x, unit.y, point.x, point.y);
                    let travel =
                        super::resource_priorities::ceil_quotient(distance, i64::from(speed));
                    self.regrouping.insert(
                        unit.id,
                        RegroupOrder {
                            until: now + travel as u32 + 60,
                            point: point.clone(),
                        },
                    );
                }
            }
            budget.hold(&retreat.iter().map(|u| u.id).collect::<Vec<_>>());
        }
    }
}

fn local_power<'a>(
    units: &[&Unit],
    foes: &[&Unit],
    own: impl Fn(&Unit) -> Option<&'a EntityDef>,
    enemy: impl Fn(&Unit) -> Option<&'a EntityDef>,
) -> i128 {
    units
        .iter()
        .filter_map(|unit| {
            let attacker = own(unit)?;
            let weapon = primary_weapon(attacker)?;
            let foe = nearest(foes, &position(unit))
                .filter(|e| foes.len() <= 12 || distance_sq(e, unit) <= square(12_300))?;
            let mark = enemy(foe)?;
            Some(
                i128::from(unit.hp) * i128::from(effective_burst(attacker, mark)) * 100
                    / i128::from(weapon.reload_ticks),
            )
        })
        .sum()
}

fn best<'a>(units: &[&'a Unit], mut score: impl FnMut(&Unit) -> Option<i64>) -> Option<&'a Unit> {
    units
        .iter()
        .copied()
        .filter_map(|u| Some((score(u)?, u)))
        .max_by_key(|(score, u)| (*score, Reverse(u.id)))
        .map(|(_, u)| u)
}

fn nearest<'a>(units: &[&'a Unit], point: &Vec2i) -> Option<&'a Unit> {
    units
        .iter()
        .copied()
        .min_by_key(|u| (distance_to_point(u, point), u.id))
}

fn distance(a: &Unit, b: &Unit) -> i64 {
    dist_milli(a.x, a.y, b.x, b.y)
}

fn distance_from(point: &Vec2i, b: &Unit) -> i64 {
    dist_milli(point.x, point.y, b.x, b.y)
}

pub(super) fn center(units: &[&Unit]) -> Vec2i {
    let x: i64 = units.iter().map(|u| i64::from(u.x)).sum();
    let y: i64 = units.iter().map(|u| i64::from(u.y)).sum();
    let len = units.len() as i64;
    Vec2i {
        x: (x / len) as i32,
        y: (y / len) as i32,
    }
}

fn direction_from(point: &Vec2i, other: &Vec2i) -> (i32, i32) {
    let (x, y) = (point.x - other.x, point.y - other.y);
    normalize_milli(if x == 0 && y == 0 { 1 } else { x }, y)
}

fn bounded(frame: &TacticalFrame<'_>, x: i32, y: i32) -> Vec2i {
    Vec2i {
        x: x.min(frame.view.map_width * 1000 - 500).max(500),
        y: y.min(frame.view.map_height * 1000 - 500).max(500),
    }
}

fn order<'a>(
    key: &'a str,
    point: &'a Vec2i,
    formation: FormationType,
    interval: i32,
) -> MarchOrder<'a> {
    MarchOrder {
        key,
        target: point,
        formation,
        interval,
        assault: false,
    }
}
