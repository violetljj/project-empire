use crate::ai::{
    CombinedArms, MarchOrder, OrderBudget, ScoutMemory, TacticalFrame, UnitMicro, advance_interval,
    battlefield::{distance_sq, distance_to_point, square},
    breaks_buildings, can_storm,
    combined_arms::center,
    has_tag, primary_weapon,
    scout_memory::position,
    structure_priority,
};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{EntityActionState as Action, EntityKind, FormationType, Vec2i};
use std::cmp::Reverse;

pub(super) fn preferred<'a>(
    frame: &TacticalFrame<'_>,
    from: &Vec2i,
    choices: &[&'a Unit],
    raid: bool,
) -> Option<&'a Unit> {
    choices
        .iter()
        .copied()
        .filter_map(|unit| {
            let def = frame.enemy_definition(unit)?;
            let priority = if has_tag(def, "siege") || has_tag(def, "monk") {
                90
            } else if def.gatherer.is_some() {
                if raid { 120 } else { 56 }
            } else if def.kind == EntityKind::Unit {
                65
            } else {
                18 * structure_priority(Some(def))
            };
            let wounds =
                i128::from(18) * i128::from(unit.max_hp - unit.hp) / i128::from(unit.max_hp.max(1));
            let score =
                (i128::from(priority) + wounds) * 1_000_000 - distance_to_point(unit, from) / 5;
            Some(((score, Reverse(unit.id)), unit))
        })
        .max_by_key(|(key, _)| *key)
        .map(|(_, unit)| unit)
}

pub(super) struct Advance<'a> {
    pub memory: &'a ScoutMemory,
    pub objective: &'a Unit,
    pub raid: Option<&'a Unit>,
}

impl<'a> Advance<'a> {
    pub fn run(
        &self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        micro: &mut UnitMicro,
        combined: &CombinedArms,
        group: &[&Unit],
    ) {
        if group.is_empty() {
            return;
        }
        let from = center(group);
        let raid = self.raid.is_some();
        let depth = frame.rules.micro_depth;
        let probe = depth > 0
            && (raid || group.len() < 6 || depth >= 2 && !can_storm(frame, group, self.objective))
            && !frame.army.iter().any(|u| {
                distance_to_point(u, &from) < square(7500) && breaks_buildings(frame.definition(u))
            });
        let cavalry_probe = (probe || raid)
            && group.len() < 10
            && frame.profile.is_some_and(|p| p.raid_harass_weight >= 70)
            && group
                .iter()
                .all(|u| frame.definition(u).is_some_and(|d| has_tag(d, "cavalry")));
        let attackable = |e: &Unit| {
            !cavalry_probe
                || frame.enemy_definition(e).is_none_or(|d| {
                    d.kind != EntityKind::Building || d.combat.is_none() && !has_tag(d, "wall")
                })
        };
        let nearest = |a: &&Unit| (distance_to_point(a, &from), a.id);
        let targets: Vec<_> = frame
            .enemies
            .near(&from, 8600)
            .into_iter()
            .copied()
            .filter(|e| {
                attackable(e)
                    && distance_to_point(e, &from) < square(8600)
                    && (self.memory.focus_enemy.is_none_or(|id| id == e.owner_id)
                        || e.action == Action::Attacking
                            && group.iter().any(|u| distance_sq(u, e) <= square(5500)))
                    && (!probe || frame.safe_leg(&from, &position(e)))
                    && self.raid.is_none_or(|target| {
                        frame
                            .enemy_definition(e)
                            .is_none_or(|d| d.gatherer.is_none())
                            || distance_sq(e, target) < square(4000)
                    })
            })
            .collect();
        if let Some(target) = preferred(frame, &from, &targets, raid) {
            let structures = || {
                targets.iter().copied().filter(|e| {
                    frame
                        .enemy_definition(e)
                        .is_some_and(|d| d.kind == EntityKind::Building)
                })
            };
            let fort = structures()
                .filter(|u| {
                    frame
                        .enemy_definition(u)
                        .and_then(|d| d.production.as_ref())
                        .is_some_and(|p| p.can_advance_age)
                })
                .min_by_key(nearest)
                .or_else(|| {
                    structures()
                        .filter(|u| {
                            frame
                                .enemy_definition(u)
                                .and_then(|d| d.production.as_ref())
                                .is_some_and(|p| !p.trainable_ids.is_empty())
                        })
                        .min_by_key(nearest)
                })
                .or_else(|| {
                    structures().find(|u| {
                        self.memory
                            .objective
                            .as_ref()
                            .is_some_and(|s| s.entity.id == u.id)
                    })
                })
                .or_else(|| {
                    structures()
                        .filter(|e| structure_priority(frame.enemy_definition(e)) >= 2)
                        .min_by_key(nearest)
                });
            if !raid
                && !probe
                && let Some(fort) = fort
                && (group.len() >= 10
                    || frame.army.iter().any(|e| {
                        distance_sq(e, fort) <= square(9000)
                            && frame.definition(e).is_some_and(|d| has_tag(d, "siege"))
                    }))
            {
                let crew: Vec<_> = group
                    .iter()
                    .copied()
                    .filter(|u| {
                        frame
                            .definition(u)
                            .and_then(primary_weapon)
                            .is_some_and(|w| {
                                w.max_range_milli < 2500
                                    || w.damage_by_class.get("building").is_some_and(|d| *d > 0)
                            })
                    })
                    .collect();
                micro.focus(frame, budget, &crew, fort);
                budget.hold(&crew.iter().map(|u| u.id).collect::<Vec<_>>());
            }
            if depth > 0 {
                if let Some(breach) = structures()
                    .filter(|u| {
                        frame
                            .enemy_definition(u)
                            .is_some_and(|d| d.combat.is_some() || has_tag(d, "wall"))
                    })
                    .min_by_key(nearest)
                {
                    let sappers: Vec<_> = group
                        .iter()
                        .copied()
                        .filter(|u| {
                            frame
                                .definition(u)
                                .and_then(|d| d.combat.as_ref())
                                .is_some_and(|c| {
                                    c.weapons
                                        .iter()
                                        .any(|w| w.self_destruct_on_hit == Some(true))
                                })
                        })
                        .collect();
                    micro.focus(frame, budget, &sappers, breach);
                    budget.hold(&sappers.iter().map(|u| u.id).collect::<Vec<_>>());
                }
                combined.engage(frame, budget, micro, group, &targets, false);
            } else {
                micro.focus(frame, budget, group, target);
            }
            return;
        }
        let all: Vec<_> = self
            .memory
            .campaign_contacts()
            .filter(|s| !s.vacated && attackable(&s.entity))
            .map(|s| &s.entity)
            .collect();
        let landmarks: Vec<_> = all
            .iter()
            .copied()
            .filter(|u| {
                frame
                    .enemy_definition(u)
                    .is_some_and(|d| d.kind == EntityKind::Building)
            })
            .collect();
        let workers: Vec<_> = all
            .iter()
            .copied()
            .filter(|u| {
                frame
                    .enemy_definition(u)
                    .is_some_and(|d| d.gatherer.is_some())
            })
            .collect();
        let near = |list: &[&'a Unit], safe: bool| {
            list.iter()
                .copied()
                .filter(|u| !safe || frame.safe_leg(&from, &position(u)))
                .min_by_key(nearest)
        };
        let exposed = probe
            .then(|| near(&workers, true).or_else(|| near(&landmarks, true)))
            .flatten();
        let objective = exposed.or_else(|| {
            if raid {
                self.raid
                    .or_else(|| near(&workers, false))
                    .or_else(|| near(&landmarks, false))
            } else {
                (depth >= 2)
                    .then_some(self.objective)
                    .or_else(|| self.memory.objective.as_ref().map(|s| &s.entity))
                    .or_else(|| preferred(frame, &from, &landmarks, false))
                    .or_else(|| near(&workers, false))
                    .or_else(|| near(&all, false))
            }
        });
        let Some(objective) = objective else { return };
        let point = position(objective);
        let interval = advance_interval(frame.rules);
        if probe && !frame.safe_leg(&from, &point) {
            if let Some(post) = frame.forts.observation_post(
                frame.view.map_width,
                frame.view.map_height,
                &from,
                &point,
            ) {
                let moving: Vec<_> = group
                    .iter()
                    .copied()
                    .filter(|u| {
                        distance_to_point(u, &post) > square(2100) || u.action == Action::Attacking
                    })
                    .collect();
                micro.move_units(
                    frame,
                    budget,
                    &moving,
                    MarchOrder {
                        key: &format!("watch-{}", objective.id),
                        target: &post,
                        assault: false,
                        formation: FormationType::Line,
                        interval,
                    },
                );
            }
            return;
        }
        let splash = depth >= 2
            && self.memory.contacts().any(|s| {
                frame
                    .enemy_definition(&s.entity)
                    .and_then(primary_weapon)
                    .is_some_and(|w| w.splash_radius_milli > 0)
            });
        let (formation, label) = if splash {
            (FormationType::Staggered, "staggered")
        } else if raid {
            (FormationType::Flank, "flank")
        } else {
            (FormationType::Box, "box")
        };
        let key = format!(
            "{}-{}-{label}",
            if raid { "raid" } else { "advance" },
            objective.id
        );
        micro.move_units(
            frame,
            budget,
            group,
            MarchOrder {
                key: &key,
                target: &point,
                assault: true,
                formation,
                interval,
            },
        );
    }
}
