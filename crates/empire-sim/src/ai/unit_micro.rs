use super::battlefield::{distance_sq, distance_to_point, square};
use super::march_discipline::escape_lane;
use super::scout_memory::position;
use super::{OrderBudget, TacticalFrame, combat_interval, has_tag};
use crate::engine::VisibleEntityView;
use crate::math::normalize_milli;
use empire_contracts::generated::{
    EntityActionState as Action, EntityKind, FormationType, SimCommand, Vec2i,
};
use std::collections::{BTreeMap, BTreeSet};

#[path = "ram_crews.rs"]
mod ram_crews;
#[path = "siege_orders.rs"]
mod siege_orders;
pub(super) use siege_orders::has_escort;

#[path = "scout_orders.rs"]
mod scout_orders;
#[path = "skirmish.rs"]
mod skirmish;

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct UnitMicro {
    pub(super) crews: ram_crews::RamCrews,
    pub(super) manual_siege: BTreeSet<u32>,
    pub(super) previous_opponents: BTreeSet<u32>,
    pub(super) next_ability: BTreeMap<u32, u32>,
    pub(super) scout_id: Option<u32>,
    scout_goal: Option<(Vec2i, u32)>,
    retreat_until: Option<u32>,
    orders: BTreeMap<u32, IssuedOrder>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct IssuedOrder {
    key: String,
    tick: u32,
    focus: Option<(u32, Vec2i)>,
    march: Option<MarchProgress>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct MarchProgress {
    point: Vec2i,
    tick: u32,
    via: Option<Vec2i>,
}

pub struct MarchOrder<'a> {
    pub key: &'a str,
    pub target: &'a Vec2i,
    pub assault: bool,
    pub formation: FormationType,
    pub interval: i32,
}

impl UnitMicro {
    pub fn set_scout(&mut self, id: Option<u32>) {
        self.scout_id = id;
        self.scout_goal = None;
        self.retreat_until = None;
    }

    pub fn scout_march(&self) -> Option<(u32, &Vec2i)> {
        self.scout_id
            .zip(self.scout_goal.as_ref())
            .map(|(id, (point, _))| (id, point))
    }

    pub(super) fn hold_withdrawing(&self, frame: &TacticalFrame<'_>, budget: &mut OrderBudget<'_>) {
        for unit in &frame.army {
            if self.orders.get(&unit.id).is_some_and(|order| {
                order.key.starts_with("withdraw-fort-") && frame.view.tick - order.tick < 160
            }) {
                budget.hold(&[unit.id]);
            }
        }
    }

    pub fn move_units(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        group: &[&VisibleEntityView],
        request: MarchOrder<'_>,
    ) -> bool {
        let now = frame.view.tick;
        let mut units: Vec<_> = group
            .iter()
            .copied()
            .filter(|u| self.ready(budget, u, request.key, now, request.interval))
            .collect();
        if units.is_empty() {
            return false;
        }
        let disciplined = request.assault && frame.rules.micro_depth >= 2;
        if disciplined {
            let mut stalled = Vec::new();
            units.retain(|unit| {
                let Some(march) = self
                    .orders
                    .get_mut(&unit.id)
                    .filter(|order| order.key == request.key)
                    .and_then(|order| order.march.as_mut())
                else {
                    return true;
                };
                let elapsed = i64::from(now) - i64::from(march.tick);
                let wait = 2 * i64::from(request.interval);
                if let Some(via) = &march.via {
                    return distance_to_point(unit, via) < square(1700) || elapsed > wait;
                }
                if unit.action == Action::Attacking {
                    return false;
                }
                if unit.action != Action::Moving
                    || distance_to_point(unit, request.target) < square(6500)
                {
                    return true;
                }
                if distance_to_point(unit, &march.point) >= square(850) {
                    march.point = position(unit);
                    march.tick = now;
                } else if elapsed >= wait {
                    stalled.push(*unit);
                }
                false
            });
            if let Some(lead) = stalled.first().copied() {
                if let Some(via) = escape_lane(frame, lead, request.target) {
                    let detour: Vec<_> = stalled
                        .into_iter()
                        .filter(|u| distance_sq(u, lead) <= square(3200))
                        .take(6)
                        .collect();
                    if budget.issue(
                        movement(
                            frame.view.player_id,
                            &detour,
                            &via,
                            FormationType::Line,
                            false,
                        ),
                        None,
                    ) {
                        for unit in detour {
                            self.orders.insert(
                                unit.id,
                                IssuedOrder {
                                    key: request.key.to_owned(),
                                    tick: now,
                                    focus: None,
                                    march: Some(MarchProgress {
                                        point: position(unit),
                                        tick: now,
                                        via: Some(via.clone()),
                                    }),
                                },
                            );
                        }
                    }
                } else {
                    units.extend(stalled);
                }
            }
            if units.is_empty() {
                return false;
            }
        }
        let accepted = budget.issue(
            movement(
                frame.view.player_id,
                &units,
                request.target,
                request.formation,
                request.assault,
            ),
            None,
        );
        if accepted {
            for unit in units {
                self.orders.insert(
                    unit.id,
                    IssuedOrder {
                        key: request.key.to_owned(),
                        tick: now,
                        focus: None,
                        march: disciplined.then(|| MarchProgress {
                            point: position(unit),
                            tick: now,
                            via: None,
                        }),
                    },
                );
            }
        }
        accepted
    }

    pub fn focus(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        group: &[&VisibleEntityView],
        enemy: &VisibleEntityView,
    ) {
        let key = format!("focus-{}", enemy.id);
        let tick = frame.view.tick;
        let interval = combat_interval(frame.rules);
        let units: Vec<_> = group
            .iter()
            .copied()
            .filter(|u| {
                self.ready(budget, u, &key, tick, interval)
                    && !(u.action == Action::Attacking
                        && self.orders.get(&u.id).is_some_and(|o| o.key == key))
            })
            .collect();
        if !units.is_empty()
            && budget.issue(
                SimCommand::AttackTarget {
                    player_id: frame.view.player_id,
                    queued: None,
                    entity_ids: units.iter().map(|u| u.id).collect(),
                    target_entity_id: enemy.id,
                },
                None,
            )
        {
            for unit in units {
                self.orders.insert(
                    unit.id,
                    IssuedOrder {
                        key: key.clone(),
                        tick,
                        focus: Some((enemy.id, position(enemy))),
                        march: None,
                    },
                );
            }
        }
    }

    /// Clear locks on actors that vanish from sight. Search only the position
    /// recorded by the seat while each target remained observable.
    pub fn break_lost_focus(&mut self, frame: &TacticalFrame<'_>, budget: &mut OrderBudget<'_>) {
        struct Missing<'a> {
            id: u32,
            last_position: Vec2i,
            group: Vec<&'a VisibleEntityView>,
        }
        let visible: BTreeMap<_, _> = frame
            .enemies
            .items()
            .iter()
            .map(|&enemy| (enemy.id, enemy))
            .collect();
        let mut missing: Vec<Missing<'_>> = Vec::new();
        let mut indexes = BTreeMap::new();
        for &unit in &frame.army {
            let Some((target, last_position)) =
                self.orders.get_mut(&unit.id).and_then(|o| o.focus.as_mut())
            else {
                continue;
            };
            if let Some(enemy) = visible.get(target) {
                *last_position = position(enemy);
            } else {
                let index = *indexes.entry(*target).or_insert_with(|| {
                    let index = missing.len();
                    missing.push(Missing {
                        id: *target,
                        last_position: last_position.clone(),
                        group: Vec::new(),
                    });
                    index
                });
                missing[index].group.push(unit);
            }
        }
        for lost in missing {
            self.move_units(
                frame,
                budget,
                &lost.group,
                MarchOrder {
                    key: &format!("search-{}", lost.id),
                    target: &lost.last_position,
                    assault: false,
                    formation: FormationType::Line,
                    interval: combat_interval(frame.rules),
                },
            );
        }
    }

    fn ready(
        &self,
        budget: &OrderBudget<'_>,
        unit: &VisibleEntityView,
        key: &str,
        tick: u32,
        interval: i32,
    ) -> bool {
        budget.available(unit.id)
            && self.orders.get(&unit.id).is_none_or(|last| {
                last.key != key || i64::from(tick) - i64::from(last.tick) >= i64::from(interval)
            })
    }

    pub(super) fn nearby_medic<'a>(
        frame: &TacticalFrame<'a>,
        unit: &VisibleEntityView,
    ) -> Option<&'a VisibleEntityView> {
        frame
            .own
            .nearest(
                &position(unit),
                None,
                |e| {
                    !matches!(e.action, Action::Returning | Action::Gathering)
                        && frame.definition(e).is_some_and(|d| {
                            d.kind == EntityKind::Unit
                                && (has_tag(d, "monk") || has_tag(d, "healer"))
                        })
                        && frame.safe_leg(&position(unit), &position(e))
                },
                |a, b| a.id < b.id,
            )
            .copied()
    }
}

fn movement(
    player_id: i32,
    units: &[&VisibleEntityView],
    target: &Vec2i,
    formation: FormationType,
    attack: bool,
) -> SimCommand {
    let entity_ids = units.iter().map(|u| u.id).collect();
    let target = target.clone();
    let formation = Some(formation);
    if attack {
        SimCommand::AttackMove {
            player_id,
            queued: None,
            entity_ids,
            target,
            formation,
            line_end: None,
            facing_milli_deg: None,
        }
    } else {
        SimCommand::Move {
            player_id,
            queued: None,
            entity_ids,
            target,
            formation,
            line_end: None,
            facing_milli_deg: None,
        }
    }
}

pub(super) fn away(
    frame: &TacticalFrame<'_>,
    from: &VisibleEntityView,
    threat: &VisibleEntityView,
    distance: i32,
) -> Vec2i {
    away_from_point(frame, &position(from), &position(threat), distance)
}

pub(super) fn away_from_point(
    frame: &TacticalFrame<'_>,
    from: &Vec2i,
    threat: &Vec2i,
    distance: i32,
) -> Vec2i {
    let (dx, dy) = (from.x - threat.x, from.y - threat.y);
    let (x, y) = normalize_milli(if dx == 0 && dy == 0 { 1 } else { dx }, dy);
    Vec2i {
        x: (from.x + x * distance / 1000)
            .min(frame.view.map_width * 1000 - 500)
            .max(500),
        y: (from.y + y * distance / 1000)
            .min(frame.view.map_height * 1000 - 500)
            .max(500),
    }
}
