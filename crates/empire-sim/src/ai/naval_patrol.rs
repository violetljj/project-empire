//! Assign escorts to the fishing lane, visible threats and remembered enemy ports.
use super::{FishingWaters, is_port};
use crate::ai::{
    OrderBudget, ScoutMemory, TacticalFrame,
    battlefield::{distance_sq, distance_to_point, square},
    has_tag,
    scout_memory::position,
};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{cos_deg_milli, dist_milli, normalize_milli, sin_deg_milli};
use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, EntityDefFootprintPlacementRule, EntityKind,
    FormationType, SimCommand, Vec2i,
};
use std::{cmp::Reverse, collections::BTreeMap};

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum HullRole {
    Galley,
    Fire,
    Demolition,
    Bombard,
}

pub(super) fn role(def: &EntityDef) -> HullRole {
    let weapons = def
        .combat
        .as_ref()
        .map_or(&[][..], |c| c.weapons.as_slice());
    if has_tag(def, "demolisher") || weapons.iter().any(|w| w.self_destruct_on_hit == Some(true)) {
        HullRole::Demolition
    } else if weapons.iter().any(|w| {
        w.max_range_milli >= 8000 && w.damage_by_class.get("building").is_some_and(|&d| d != 0)
    }) {
        HullRole::Bombard
    } else if has_tag(def, "fire_ship")
        || weapons
            .iter()
            .any(|w| w.damage_by_class.get("fire").is_some_and(|&d| d != 0))
    {
        HullRole::Fire
    } else {
        HullRole::Galley
    }
}

fn coastal(def: &EntityDef) -> bool {
    is_port(def) || def.footprint.placement_rule == Some(EntityDefFootprintPlacementRule::ShoreLand)
}

#[derive(PartialEq, Clone, serde::Deserialize, serde::Serialize)]
enum Goal {
    Target(u32),
    Coast(u32),
    Cover(u32),
    Scout(Vec2i),
}
#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Order {
    goal: Goal,
    tick: u32,
    from: Vec2i,
}
#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Voyage {
    goal: Vec2i,
    bearing: i32,
    until: u32,
    start: Vec2i,
}

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct Patrol {
    orders: BTreeMap<u32, Order>,
    voyages: BTreeMap<u32, Voyage>,
}

impl Patrol {
    pub fn run(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        memory: &ScoutMemory,
        waters: &FishingWaters<'_>,
    ) {
        let ships = waters.navy;
        self.orders
            .retain(|id, _| ships.iter().any(|s| s.id == *id));
        self.voyages
            .retain(|id, _| ships.iter().any(|s| s.id == *id));
        if ships.is_empty() {
            return;
        }
        let enemies: Vec<_> = frame
            .view
            .visible_enemies
            .iter()
            .filter(|e| {
                frame
                    .enemy_definition(e)
                    .is_some_and(|d| has_tag(d, "ship"))
            })
            .collect();
        let invader = |e: &Unit| {
            waters
                .docks
                .iter()
                .chain(waters.schools.iter())
                .any(|p| distance_sq(e, p) <= square(11_000))
        };
        let available: Vec<_> = ships
            .iter()
            .copied()
            .filter(|s| budget.available(s.id))
            .collect();
        let guard_count = if enemies.iter().any(|&e| invader(e)) {
            available.len()
        } else {
            usize::from(
                !waters.schools.is_empty()
                    && (available.len() > 1
                        || available.len() == 1 && frame.view.tick / 360 % 3 != 2),
            )
        };
        let mut attacks: Vec<(u32, Vec<&Unit>)> = Vec::new();
        let mut marches = Vec::new();
        for (index, &ship) in available.iter().enumerate() {
            let Some(def) = frame.definition(ship) else {
                continue;
            };
            let hull = role(def);
            let reach = def
                .combat
                .as_ref()
                .and_then(|c| c.weapons.iter().map(|w| w.max_range_milli).max())
                .unwrap_or(0);
            let near: Vec<_> = enemies
                .iter()
                .copied()
                .filter(|e| invader(e) || distance_sq(ship, e) <= square(12_500))
                .collect();
            let target = near
                .iter()
                .copied()
                .chain(frame.view.visible_enemies.iter().filter(|e| {
                    hull == HullRole::Bombard
                        && frame.enemy_definition(e).is_some_and(|d| {
                            d.kind == EntityKind::Building
                                && (coastal(d) || distance_sq(ship, e) <= square(reach))
                        })
                }))
                .min_by_key(|e| {
                    let def = frame.enemy_definition(e);
                    let hostile = def
                        .filter(|d| {
                            d.kind == EntityKind::Unit
                                && d.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
                        })
                        .map(role);
                    let counter = matches!(
                        (hull, hostile),
                        (HullRole::Fire, Some(HullRole::Galley))
                            | (HullRole::Demolition, Some(HullRole::Fire))
                    );
                    let clustered = if hull == HullRole::Demolition {
                        near.iter()
                            .filter(|n| distance_sq(n, e) < square(2400))
                            .count() as i64
                    } else {
                        0
                    };
                    let score = i64::from(hull == HullRole::Bombard && def.is_some_and(coastal))
                        * 27_000
                        + i64::from(counter) * 12_000
                        + clustered * 3000
                        + i64::from(def.is_some_and(|d| d.combat.is_some())) * 2400
                        - dist_milli(ship.x, ship.y, e.x, e.y);
                    (Reverse(score), e.id)
                });
            if let Some(target) = target {
                if self.ready(ship, frame.view.tick, &Goal::Target(target.id)) {
                    if let Some((_, group)) = attacks.iter_mut().find(|(id, _)| *id == target.id) {
                        group.push(ship);
                    } else {
                        attacks.push((target.id, vec![ship]));
                    }
                }
                continue;
            }
            let shore = memory
                .campaign_contacts()
                .filter(|s| !s.vacated && frame.enemy_definition(&s.entity).is_some_and(coastal))
                .map(|s| &s.entity)
                .min_by_key(|e| (distance_sq(ship, e), e.id));
            let (goal, point) = if let Some(mark) =
                shore.filter(|_| hull == HullRole::Bombard || index >= guard_count)
            {
                let (dx, dy) = normalize_milli(ship.x - mark.x, ship.y - mark.y);
                let stand = (reach - 800).clamp(1500, 4500);
                (
                    Goal::Coast(mark.id),
                    Vec2i {
                        x: mark.x + dx * stand / 1000,
                        y: mark.y + dy * stand / 1000,
                    },
                )
            } else if index < guard_count && !waters.schools.is_empty() {
                let port = waters.docks.first().copied().unwrap_or(ship);
                let lane = waters
                    .schools
                    .iter()
                    .min_by_key(|e| (distance_sq(port, e), e.id))
                    .expect("schools is nonempty");
                (Goal::Cover(lane.id), position(lane))
            } else {
                let port = waters.docks.first().copied().or(frame.home).unwrap_or(ship);
                let point = self.explore(frame, memory, ship, port);
                (Goal::Scout(point.clone()), point)
            };
            marches.push((ship, goal, point));
        }
        for (target_entity_id, group) in attacks {
            if budget.issue(
                SimCommand::AttackTarget {
                    player_id: frame.view.player_id,
                    queued: None,
                    target_entity_id,
                    entity_ids: group.iter().map(|s| s.id).collect(),
                },
                None,
            ) {
                for ship in group {
                    self.remember(ship, frame.view.tick, Goal::Target(target_entity_id));
                }
            }
        }
        for (ship, goal, point) in marches {
            if distance_to_point(ship, &point) < square(1600)
                && !self
                    .orders
                    .get(&ship.id)
                    .is_some_and(|o| matches!(o.goal, Goal::Target(_)))
            {
                continue;
            }
            if self.ready(ship, frame.view.tick, &goal)
                && budget.issue(
                    SimCommand::Move {
                        player_id: frame.view.player_id,
                        queued: None,
                        entity_ids: vec![ship.id],
                        target: clamp(frame, point),
                        formation: Some(FormationType::Line),
                        line_end: None,
                        facing_milli_deg: None,
                    },
                    None,
                )
            {
                self.remember(ship, frame.view.tick, goal);
            }
        }
        budget.hold(&available.iter().map(|s| s.id).collect::<Vec<_>>());
    }

    fn ready(&self, ship: &Unit, tick: u32, goal: &Goal) -> bool {
        self.orders.get(&ship.id).is_none_or(|last| {
            last.goal != *goal
                || ship.action == Action::Idle && tick - last.tick >= 80
                || tick - last.tick > 260
                    && distance_to_point(ship, &last.from) < square(900)
                    && ship.action != Action::Attacking
        })
    }

    fn remember(&mut self, ship: &Unit, tick: u32, goal: Goal) {
        self.orders.insert(
            ship.id,
            Order {
                goal,
                tick,
                from: position(ship),
            },
        );
    }

    fn explore(
        &mut self,
        frame: &TacticalFrame<'_>,
        memory: &ScoutMemory,
        ship: &Unit,
        origin: &Unit,
    ) -> Vec2i {
        let tick = frame.view.tick;
        let last = self.voyages.get(&ship.id);
        if let Some(last) = last
            .filter(|last| tick < last.until && distance_to_point(ship, &last.goal) > square(1400))
        {
            return last.goal.clone();
        }
        let bearing = last
            .filter(|last| distance_to_point(ship, &last.start) < square(1500))
            .map_or(0, |last| (last.bearing + 75) % 360);
        let start = position(ship);
        let forward = memory.frontier(tick, &start, &position(origin)).map_or(
            Vec2i {
                x: ship.x + 1000,
                y: ship.y,
            },
            |s| s.point,
        );
        let (dx, dy) = normalize_milli(forward.x - ship.x, forward.y - ship.y);
        let (cos, sin) = (cos_deg_milli(bearing), sin_deg_milli(bearing));
        let goal = clamp(
            frame,
            Vec2i {
                x: ship.x + (dx * cos - dy * sin) / 1000 * 6,
                y: ship.y + (dx * sin + dy * cos) / 1000 * 6,
            },
        );
        self.voyages.insert(
            ship.id,
            Voyage {
                goal: goal.clone(),
                bearing,
                until: tick + 150,
                start,
            },
        );
        goal
    }
}

fn clamp(frame: &TacticalFrame<'_>, point: Vec2i) -> Vec2i {
    Vec2i {
        x: point.x.clamp(500, frame.view.map_width * 1000 - 500),
        y: point.y.clamp(500, frame.view.map_height * 1000 - 500),
    }
}
