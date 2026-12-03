use crate::ai::battlefield::{distance_sq, distance_to_point, square};
use crate::ai::scout_memory::position;
use crate::ai::{OrderBudget, ScoutMemory, TacticalFrame, has_tag};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{dist_milli, normalize_milli};
use empire_contracts::generated::{
    EntityActionState as Action, EntityDefGarrison, EntityKind, FormationType, SimCommand, Vec2i,
};
use std::collections::{BTreeMap, BTreeSet, btree_map::Entry};

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(in crate::ai) struct RamCrews {
    missions: BTreeMap<u32, Crew>,
    resting: BTreeMap<u32, u32>,
    approaching: BTreeSet<u32>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Crew {
    boarding: Vec<u32>,
    aboard: BTreeSet<u32>,
    board_until: u32,
    objective: u32,
    best_distance: i64,
    last_progress: u32,
    unloading: bool,
    last_exit: Option<(u32, Vec2i)>,
    relocated: bool,
}

impl RamCrews {
    pub(in crate::ai) fn boarding(&self, id: u32) -> bool {
        self.approaching.contains(&id)
    }
    pub(in crate::ai) fn size(&self, id: u32) -> usize {
        self.missions
            .get(&id)
            .map_or(0, |c| c.aboard.len() + c.boarding.len())
    }

    pub(in crate::ai) fn update(
        &mut self,
        frame: &TacticalFrame<'_>,
        memory: &ScoutMemory,
        budget: &mut OrderBudget<'_>,
        scout: Option<u32>,
    ) {
        if frame.rules.micro_depth < 1 {
            return;
        }
        let rams: Vec<_> = frame
            .army
            .iter()
            .copied()
            .filter_map(|ram| {
                let d = frame.definition(ram)?;
                let g = d.garrison.as_ref()?;
                let melee = d.combat.as_ref().is_some_and(|c| {
                    c.weapons.iter().any(|w| {
                        w.projectile_speed_milli_per_tick == 0
                            && w.damage_by_class.get("building").is_some_and(|&p| p > 0)
                    })
                });
                (d.locomotion.is_some() && has_tag(d, "siege") && g.capacity > 0 && melee)
                    .then_some((ram, g))
            })
            .collect();
        self.approaching.clear();
        if rams.is_empty() && self.missions.is_empty() && self.resting.is_empty() {
            return;
        }
        let tick = frame.view.tick;
        let own = |id: &u32| frame.own.items().binary_search_by_key(id, |e| e.id).is_ok();
        self.missions.retain(|id, _| own(id));
        self.approaching.extend(
            self.missions
                .values()
                .flat_map(|c| c.boarding.iter().copied())
                .filter(own),
        );
        self.resting.retain(|id, until| own(id) && tick < *until);
        let structures: Vec<_> = memory
            .campaign_contacts()
            .filter(|s| {
                !s.vacated
                    && frame
                        .enemy_definition(&s.entity)
                        .is_some_and(|d| d.kind == EntityKind::Building)
            })
            .map(|s| &s.entity)
            .collect();
        for &(ram, garrison) in &rams {
            let objective = structures
                .iter()
                .copied()
                .min_by_key(|s| distance_sq(ram, s));
            let threatened = frame.enemies.any(&position(ram), 3400, |e| {
                frame.enemy_definition(e).is_some_and(|d| {
                    d.kind == EntityKind::Unit
                        && (d.gatherer.is_none() || e.action == Action::Attacking)
                        && d.combat.as_ref().is_some_and(|c| {
                            c.weapons
                                .iter()
                                .any(|w| w.projectile_speed_milli_per_tick == 0)
                        })
                })
            });
            let weak = ram.hp * 2 <= ram.max_hp;
            let crew = match self.missions.entry(ram.id) {
                Entry::Occupied(known) => known.into_mut(),
                Entry::Vacant(vacant) => {
                    let Some(mark) = objective
                        .filter(|_| !threatened && !weak && !self.resting.contains_key(&ram.id))
                    else {
                        continue;
                    };
                    let engines = rams
                        .iter()
                        .filter(|(r, _)| distance_sq(r, ram) <= square(5200))
                        .count();
                    let riders = Self::recruits(
                        frame,
                        budget,
                        ram,
                        garrison,
                        engines,
                        scout,
                        &self.approaching,
                    );
                    if riders.is_empty()
                        || !budget.issue(
                            SimCommand::Garrison {
                                player_id: frame.view.player_id,
                                queued: None,
                                building_id: ram.id,
                                entity_ids: riders.clone(),
                            },
                            None,
                        )
                    {
                        continue;
                    }
                    vacant.insert(Crew {
                        boarding: riders,
                        aboard: BTreeSet::new(),
                        board_until: tick + 120,
                        objective: mark.id,
                        best_distance: dist_milli(ram.x, ram.y, mark.x, mark.y),
                        last_progress: tick,
                        unloading: false,
                        last_exit: None,
                        relocated: false,
                    })
                }
            };
            // Garrisoned and dead units are both absent from the public view.
            crew.boarding.retain(|id| {
                if own(id) {
                    true
                } else {
                    crew.aboard.insert(*id);
                    false
                }
            });
            crew.aboard.retain(|id| !own(id));
            if let Some(mark) = objective {
                let gap = dist_milli(ram.x, ram.y, mark.x, mark.y);
                if mark.id != crew.objective
                    || gap + 700 < crew.best_distance
                    || ram.action == Action::Attacking && gap < 5500
                {
                    crew.objective = mark.id;
                    crew.best_distance = gap;
                    crew.last_progress = tick;
                }
            }
            crew.unloading |=
                threatened || weak || objective.is_none() || tick - crew.last_progress >= 300;
            if crew.unloading || tick >= crew.board_until {
                let pending: Vec<_> = crew
                    .boarding
                    .iter()
                    .copied()
                    .filter(|id| budget.available(*id))
                    .collect();
                if !pending.is_empty()
                    && budget.issue(
                        SimCommand::Stop {
                            player_id: frame.view.player_id,
                            queued: None,
                            entity_ids: pending.clone(),
                        },
                        None,
                    )
                {
                    crew.boarding.retain(|id| !pending.contains(id));
                    for id in pending {
                        self.approaching.remove(&id);
                    }
                }
            }
            self.approaching.extend(&crew.boarding);
            budget.hold(&crew.boarding);
            if crew.unloading && !crew.aboard.is_empty() {
                crew.unload(frame, budget, ram);
            }
            if crew.boarding.is_empty() && crew.aboard.is_empty() {
                self.missions.remove(&ram.id);
                self.resting.insert(ram.id, tick + 120);
            }
        }
    }

    fn recruits(
        frame: &TacticalFrame<'_>,
        budget: &OrderBudget<'_>,
        ram: &Unit,
        garrison: &EntityDefGarrison,
        engines: usize,
        scout: Option<u32>,
        approaching: &BTreeSet<u32>,
    ) -> Vec<u32> {
        let nearby: Vec<_> = frame
            .army
            .iter()
            .copied()
            .filter(|u| {
                Some(u.id) != scout
                    && !approaching.contains(&u.id)
                    && frame.definition(u).is_some_and(|d| !has_tag(d, "siege"))
                    && distance_sq(u, ram) <= square(5200)
            })
            .collect();
        let seats = nearby
            .len()
            .saturating_sub(2 * engines)
            .min(3)
            .min(garrison.capacity as usize);
        let mut eligible: Vec<_> = nearby
            .into_iter()
            .filter(|u| {
                let gap = distance_sq(u, ram);
                u.action != Action::Attacking
                    && budget.available(u.id)
                    && gap <= square(3800)
                    && (gap <= square(1100) || frame.safe_leg(&position(u), &position(ram)))
                    && frame.definition(u).is_some_and(|d| {
                        d.locomotion.is_some()
                            && d.gatherer.is_none()
                            && d.garrison.is_none()
                            && d.tags.iter().any(|tag| garrison.allowed_tags.contains(tag))
                    })
            })
            .collect();
        eligible.sort_by_key(|u| (distance_sq(u, ram), u.id));
        eligible.into_iter().take(seats).map(|u| u.id).collect()
    }
}

impl Crew {
    fn unload(&mut self, frame: &TacticalFrame<'_>, budget: &mut OrderBudget<'_>, ram: &Unit) {
        let tick = frame.view.tick;
        if let Some((previous, point)) = &self.last_exit {
            let elapsed = tick - *previous;
            if elapsed < 48 {
                return;
            }
            if distance_to_point(ram, point) < square(1400) {
                if !self.relocated
                    && let Some(home) = frame.home
                {
                    let (x, y) = normalize_milli(home.x - ram.x, home.y - ram.y);
                    let target = Vec2i {
                        x: (ram.x + 2 * x).clamp(500, frame.view.map_width * 1000 - 500),
                        y: (ram.y + 2 * y).clamp(500, frame.view.map_height * 1000 - 500),
                    };
                    if frame.safe_leg(&position(ram), &target)
                        && budget.issue(
                            SimCommand::Move {
                                player_id: frame.view.player_id,
                                queued: None,
                                entity_ids: vec![ram.id],
                                target,
                                formation: Some(FormationType::Box),
                                line_end: None,
                                facing_milli_deg: None,
                            },
                            None,
                        )
                    {
                        self.relocated = true;
                        return;
                    }
                }
                if elapsed < 240 {
                    return;
                }
            }
        }
        if budget.issue(
            SimCommand::Ungarrison {
                player_id: frame.view.player_id,
                queued: None,
                building_id: ram.id,
                target: None,
            },
            None,
        ) {
            self.last_exit = Some((tick, position(ram)));
        }
    }
}
