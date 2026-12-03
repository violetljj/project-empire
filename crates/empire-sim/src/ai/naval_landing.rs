//! Infer an island only from charted water between a friendly port and a known enemy.
//! Continuous sightings of a soldier reaching the far bank disprove that crossing.
#[path = "naval_crossing.rs"]
mod crossing;
use super::{FishingWaters, fishing::transport};
use crate::ai::{
    OrderBudget, ScoutMemory, TacticalFrame, age_rank, has_tag, scout_memory::position,
};
use crate::engine::VisibleEntityView as Unit;
use crate::math::dist_milli;
use empire_contracts::generated::{EntityActionState as Action, EntityKind, SimCommand, Vec2i};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct Landings {
    walkers: BTreeMap<u32, Vec2i>,
    walked_at: BTreeMap<i32, u32>,
    last_survey: u32,
    frozen: bool,
    ice_probes: BTreeMap<u32, u32>,
    retry_at: u32,
    mission: Option<Expedition>,
    beachhead: Option<Beachhead>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Beachhead {
    ids: Vec<u32>,
    goal: Vec2i,
    until: u32,
    last: i64,
    gap: i64,
    aim: Option<u32>,
    target_hp: i32,
}
#[derive(PartialEq, Eq, Clone, serde::Deserialize, serde::Serialize)]
enum Phase {
    Board,
    Cross,
    Land,
    Abort,
}
#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Expedition {
    ship: u32,
    launch: Vec2i,
    target: Vec2i,
    phase: Phase,
    chosen: Vec<u32>,
    initial_population: i32,
    costs: BTreeMap<u32, i32>,
    ordered: BTreeSet<u32>,
    at_hatch: BTreeSet<u32>,
    last: i64,
    best_gap: i64,
    progress: u32,
    landed: BTreeSet<u32>,
}

fn gap(a: &Unit, b: &Unit) -> i64 {
    dist_milli(a.x, a.y, b.x, b.y)
}
fn distance(u: &Unit, b: &Vec2i) -> i64 {
    dist_milli(u.x, u.y, b.x, b.y)
}
fn hidden(frame: &TacticalFrame<'_>) -> i32 {
    frame.view.population
        - frame
            .own
            .items()
            .iter()
            .filter_map(|u| frame.definition(u))
            .map(|d| d.population_cost)
            .sum::<i32>()
}
fn channel(port: &Unit, enemy: &Unit, mark: &Unit) -> bool {
    let length = gap(port, enemy);
    if length < 7500 {
        return false;
    }
    let (dx, dy) = (i64::from(enemy.x - port.x), i64::from(enemy.y - port.y));
    let (wx, wy) = (i64::from(mark.x - port.x), i64::from(mark.y - port.y));
    let along = (wx * dx + wy * dy) / length;
    (2500..=length - 1200).contains(&along)
        && ((wx * dy - wy * dx) / length).abs() <= 4500.min(length / 4)
}

impl Landings {
    fn chart(&mut self, frame: &TacticalFrame<'_>) {
        let tick = frame.view.tick;
        if self.frozen && !frame.view.water_frozen {
            self.walkers.clear();
            self.walked_at.clear();
            self.ice_probes.clear();
        }
        self.frozen = frame.view.water_frozen;
        let last = std::mem::take(&mut self.walkers);
        for &u in &frame.army {
            let Some(motion) = frame
                .definition(u)
                .filter(|d| !has_tag(d, "ship"))
                .and_then(|d| d.locomotion.as_ref())
            else {
                continue;
            };
            let step = 800
                + 2 * i64::from(motion.speed_milli_per_tick) * i64::from(tick - self.last_survey);
            if last.get(&u.id).is_none_or(|p| distance(u, p) > step)
                && frame.home.is_none_or(|home| gap(u, home) > 6500)
            {
                continue;
            }
            self.walkers.insert(u.id, position(u));
            self.walked_at.insert(
                u.x.div_euclid(1000) + u.y.div_euclid(1000) * frame.view.map_width,
                tick,
            );
        }
        self.last_survey = tick;
    }

    fn reached(&self, frame: &TacticalFrame<'_>, site: &Unit) -> bool {
        let (x, y, w) = (
            site.x.div_euclid(1000),
            site.y.div_euclid(1000),
            frame.view.map_width,
        );
        (-1..=1).any(|dy| {
            (-1..=1).any(|dx| {
                (0..w).contains(&(x + dx))
                    && self
                        .walked_at
                        .get(&((y + dy) * w + x + dx))
                        .is_some_and(|tick| frame.view.tick - *tick < 2400)
            })
        })
    }
    fn destination<'a>(
        &self,
        frame: &TacticalFrame<'_>,
        memory: &'a ScoutMemory,
        waters: &FishingWaters<'a>,
    ) -> Option<(&'a Unit, &'a Unit)> {
        let mut best = None;
        let mut best_key = None;
        for &port in waters.docks {
            for sight in memory.contacts().filter(|s| !s.vacated) {
                let target = &sight.entity;
                let Some(def) = frame.enemy_definition(target) else {
                    continue;
                };
                if target.owner_id == -1
                    || has_tag(def, "ship")
                    || self.reached(frame, target)
                    || !(def.kind == EntityKind::Building
                        || def.kind == EntityKind::Unit
                            && frame.view.tick - sight.last_seen_tick <= 360)
                {
                    continue;
                }
                if !waters
                    .ships
                    .iter()
                    .filter(|s| {
                        frame.definition(s).is_some_and(|d| {
                            super::fishing::fighting_ship(d)
                                || transport(d)
                                || has_tag(d, "fishing_boat")
                        })
                    })
                    .chain(waters.schools.iter())
                    .any(|u| channel(port, target, u))
                {
                    continue;
                }
                let priority = if def.gatherer.is_some() || has_tag(def, "trade") {
                    4
                } else if def.production.as_ref().is_some_and(|p| p.can_advance_age) {
                    3
                } else if def.kind == EntityKind::Building {
                    2
                } else {
                    1
                };
                let key = (gap(port, target) - priority * 8000, target.id, port.id);
                if best_key.is_none_or(|k| key < k) {
                    best_key = Some(key);
                    best = Some((port, target));
                }
            }
        }
        best
    }

    pub fn run(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        memory: &ScoutMemory,
        waters: &FishingWaters<'_>,
    ) -> bool {
        self.chart(frame);
        self.press(frame, budget);
        let tick = frame.view.tick;
        let ferries = || {
            waters
                .ships
                .iter()
                .copied()
                .filter(|u| frame.definition(u).is_some_and(transport))
        };
        if self
            .mission
            .as_ref()
            .is_some_and(|m| !ferries().any(|u| u.id == m.ship))
        {
            self.mission = None;
            self.retry_at = tick + 180;
            return false;
        }
        if self.mission.is_none() {
            if waters.docks.is_empty() || tick < self.retry_at {
                return false;
            }
            let Some((port, target)) = self.destination(frame, memory, waters) else {
                return false;
            };
            if frame.view.visible_enemies.iter().any(|u| {
                u.owner_id != -1
                    && gap(port, u) < 6500
                    && frame.enemy_definition(u).is_some_and(|d| {
                        d.kind == EntityKind::Unit
                            && d.gatherer.is_none()
                            && !has_tag(d, "ship")
                            && d.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
                    })
            }) {
                return false;
            }
            if self.frozen && gap(port, target) <= 17_000 {
                let crossing = Vec2i {
                    x: (port.x + target.x) / 2,
                    y: (port.y + target.y) / 2,
                };
                if frame.safe_leg(&position(port), &crossing)
                    && frame
                        .army
                        .iter()
                        .filter(|u| gap(port, u) <= 8500)
                        .take(4)
                        .count()
                        == 4
                    && tick < *self.ice_probes.entry(target.id).or_insert(tick + 320)
                {
                    return false;
                }
            }
            let ship = ferries().min_by_key(|u| (gap(port, u), u.id));
            let vessel = if let Some(ship) = ship {
                frame.definition(ship)
            } else {
                frame
                    .definition(port)
                    .and_then(|d| d.production.as_ref())
                    .and_then(|p| {
                        p.trainable_ids
                            .iter()
                            .filter(|id| !waters.disabled.contains(id.as_str()))
                            .filter_map(|id| frame.view.resolved_defs.get(id))
                            .find(|d| {
                                has_tag(d, "transport")
                                    && age_rank(d.age) <= age_rank(frame.view.age)
                            })
                    })
            };
            let Some(garrison) = vessel
                .and_then(|d| d.garrison.as_ref())
                .filter(|g| g.capacity >= 4)
            else {
                return false;
            };
            let mut troops: Vec<_> = frame
                .army
                .iter()
                .copied()
                .filter(|u| {
                    budget.available(u.id)
                        && 2 * i64::from(u.hp) >= i64::from(u.max_hp)
                        && !matches!(u.action, Action::Building | Action::Attacking)
                        && frame.definition(u).is_some_and(|d| {
                            d.locomotion.is_some()
                                && !has_tag(d, "ship")
                                && d.tags.iter().any(|t| garrison.allowed_tags.contains(t))
                        })
                        && gap(u, port) <= 10_000
                        && gap(u, port) < gap(u, target)
                })
                .collect();
            troops.sort_by_key(|u| (gap(u, port), u.id));
            troops.truncate(garrison.capacity as usize);
            if troops.len() < 4 {
                return false;
            }
            let chosen: Vec<_> = troops.iter().map(|u| u.id).collect();
            let Some(ship) = ship else {
                let marching: Vec<_> = troops
                    .iter()
                    .filter(|u| u.action == Action::Moving)
                    .map(|u| u.id)
                    .collect();
                if !marching.is_empty() {
                    budget.issue(
                        SimCommand::Stop {
                            player_id: frame.view.player_id,
                            queued: None,
                            entity_ids: marching,
                        },
                        None,
                    );
                }
                budget.hold(&chosen);
                return true;
            };
            if !budget.available(ship.id) {
                return false;
            }
            self.mission = Some(Expedition {
                ship: ship.id,
                launch: position(troops[0]),
                target: position(target),
                phase: Phase::Board,
                chosen,
                initial_population: hidden(frame),
                costs: troops
                    .iter()
                    .map(|u| (u.id, frame.definition(u).map_or(0, |d| d.population_cost)))
                    .collect(),
                ordered: BTreeSet::new(),
                at_hatch: BTreeSet::new(),
                last: -10_000,
                best_gap: i64::MAX,
                progress: tick,
                landed: BTreeSet::new(),
            });
        }
        let mut m = self
            .mission
            .take()
            .expect("mission was confirmed or assembled");
        let ship = ferries()
            .find(|s| s.id == m.ship)
            .expect("mission ship observed this tick");
        let on_foot: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|u| m.chosen.contains(&u.id))
            .collect();
        if m.phase == Phase::Board {
            m.board(frame, budget, ship, &on_foot)
        }
        if m.phase == Phase::Cross {
            m.cross(frame, budget, ship)
        }
        if matches!(m.phase, Phase::Land | Phase::Abort) {
            let abort = m.phase == Phase::Abort;
            let mut arrived = false;
            if !abort {
                for u in &on_foot {
                    if distance(u, &m.target) < distance(u, &m.launch) {
                        arrived |= m.landed.insert(u.id);
                    }
                }
            }
            if arrived {
                self.beachhead = Some(Beachhead {
                    ids: m.landed.iter().copied().collect(),
                    goal: m.target.clone(),
                    until: tick + 420,
                    last: -10_000,
                    gap: i64::MAX,
                    aim: None,
                    target_hp: 0,
                });
                self.press(frame, budget);
            }
            if (!abort && m.landed.len() == m.chosen.len())
                || (abort && on_foot.len() == m.chosen.len())
                || tick - m.progress >= 750
            {
                self.retry_at = tick + 180;
                return false;
            }
            if i64::from(tick) - m.last >= 100
                && (m.last < 0 || ship.action != Action::Moving)
                && budget.issue(
                    SimCommand::Ungarrison {
                        player_id: frame.view.player_id,
                        queued: None,
                        building_id: ship.id,
                        target: Some(if abort {
                            m.launch.clone()
                        } else {
                            m.target.clone()
                        }),
                    },
                    None,
                )
            {
                m.last = i64::from(tick);
            }
        }
        let ids = std::iter::once(ship.id)
            .chain(
                on_foot
                    .iter()
                    .filter(|u| !m.landed.contains(&u.id))
                    .map(|u| u.id),
            )
            .collect::<Vec<_>>();
        budget.hold(&ids);
        self.mission = Some(m);
        false
    }
}
