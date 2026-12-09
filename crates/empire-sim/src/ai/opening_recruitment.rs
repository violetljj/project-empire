use super::{OpeningProduction, Recruit, ready_housing, research};
use crate::ai::{
    KnownHarvestJobs, OrderBudget, TacticalFrame,
    battlefield::{distance_sq, square},
    breaks_buildings, has_tag,
    opening_plan::{OpeningCatalog, OpeningPlan},
    resource_priorities::resource_parts,
    trained_units,
};
use crate::engine::VisibleEntityView;
use empire_contracts::generated::{
    AgeId, EntityActionState as Action, EntityDef, ResourceType, SimCommand,
};
use std::collections::BTreeSet;

impl OpeningProduction {
    pub(super) fn recruit(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        config: &OpeningCatalog<'_>,
        plan: &OpeningPlan<'_>,
        harvest: &dyn KnownHarvestJobs,
        mut hosts: Vec<&VisibleEntityView>,
    ) {
        let view = frame.view;
        let advancing = self.advancing(frame, plan.age);
        let mut workers = frame.workers.len()
            + self
                .jobs
                .values()
                .filter(|j| {
                    config
                        .definitions
                        .get(j.def_id.as_str())
                        .is_some_and(|d| d.gatherer.is_some())
                })
                .count();
        let mut army = frame.army.len()
            + self
                .jobs
                .values()
                .filter(|j| plan.military_scores.contains_key(j.def_id.as_str()))
                .count();
        let mut siege = frame
            .army
            .iter()
            .filter(|unit| breaks_buildings(frame.definition(unit)))
            .count()
            + self
                .jobs
                .values()
                .filter(|job| {
                    breaks_buildings(config.definitions.get(job.def_id.as_str()).copied())
                })
                .count();
        let mut queued_population: i32 = self.jobs.values().map(|j| j.population).sum();
        let previous_id = frame.own.items().last().map_or(0, |e| e.id);
        let worker_food = frame
            .workers
            .first()
            .and_then(|w| frame.definition(w)?.cost.as_ref())
            .map_or(0, |c| c.food);
        let fielded = frame
            .own
            .items()
            .iter()
            .map(|u| u.def_id.as_str())
            .chain(self.jobs.values().map(|j| j.def_id.as_str()));
        let support_count = |tag| {
            fielded
                .clone()
                .filter(|id| config.definitions.get(id).is_some_and(|d| has_tag(d, tag)))
                .count()
        };
        let mut monks = support_count("monk");
        let mut medics = support_count("healer");
        let mut carts = support_count("trade");
        let monk_goal = if frame
            .profile
            .is_some_and(|p| p.preferred_unit_tags.iter().any(|t| t == "monk"))
        {
            2
        } else {
            1
        };
        let monk_goal = plan.monk_goal.unwrap_or(monk_goal);
        let cart_goal =
            if plan.threat.is_none() && frame.profile.is_some_and(|p| p.trade_bias >= 70) {
                3
            } else {
                1
            };
        let wounded = frame
            .army
            .iter()
            .filter(|u| i64::from(u.hp) * 4 < i64::from(u.max_hp) * 3)
            .count();
        let medic_goal = if frame.rules.micro_depth > 0 && frame.army.len() >= 3 {
            ((frame.army.len() + 4) / 10)
                .max(usize::from(wounded >= 2))
                .min(3)
        } else {
            0
        };
        let mut represented: BTreeSet<String> = frame
            .army
            .iter()
            .map(|u| u.def_id.clone())
            .chain(self.jobs.values().map(|j| j.def_id.clone()))
            .collect();
        let unique = config
            .nation
            .map(|n| n.civilization.unique_unit_id.as_str());
        let units = |def: &EntityDef| {
            trained_units(def, view.age, unique, &config.disabled, &config.definitions)
        };
        let exposed = frame
            .army
            .iter()
            .filter(|u| plan.vulnerable_units.contains(&u.def_id))
            .count();
        let enemy_military = view
            .visible_enemies
            .iter()
            .filter(|e| {
                frame.enemy_definition(e).is_some_and(|d| {
                    d.kind == empire_contracts::generated::EntityKind::Unit
                        && !has_tag(d, "ship")
                        && (has_tag(d, "military") || has_tag(d, "monk"))
                })
            })
            .count();
        let outnumbered = matches!(view.age, AgeId::Castle | AgeId::Imperial)
            && !plan.counter_units.is_empty()
            && enemy_military >= 3.max(frame.army.len() + 2);
        let counter_goal = if frame.profile.is_some()
            && (plan.threat.is_some()
                || outnumbered
                || exposed > 0 && 3 * exposed >= frame.army.len())
        {
            2.max(frame.army.len().div_ceil(2))
        } else {
            0
        };
        let fielded_counters = frame
            .army
            .iter()
            .filter(|u| plan.counter_units.contains(&u.def_id))
            .count();
        let mut pending_counters = self
            .jobs
            .values()
            .filter(|j| plan.counter_units.contains(&j.def_id))
            .count();
        let mut counters = fielded_counters + pending_counters;
        if counters < counter_goal && !plan.counter_units.is_empty() {
            hosts.sort_by_key(|h| {
                !(frame.definition(h).is_some_and(|d| {
                    units(d).iter().any(|u| {
                        plan.counter_units.contains(&u.id)
                            && u.cost.as_ref().is_some_and(|c| budget.can_afford(c))
                    })
                }))
            });
        } else if frame.rules.micro_depth >= 2 && unique.is_some_and(|id| !represented.contains(id))
        {
            hosts.sort_by_key(|h| {
                !frame
                    .definition(h)
                    .is_some_and(|d| units(d).iter().any(|u| Some(u.id.as_str()) == unique))
            });
        }
        let invaders = frame.home.map_or(0, |home| {
            view.visible_enemies
                .iter()
                .filter(|e| {
                    frame.enemy_definition(e).is_some_and(|d| {
                        d.kind == empire_contracts::generated::EntityKind::Unit
                            && d.combat.is_some()
                            && d.gatherer.is_none()
                    }) && distance_sq(e, home) <= square(8000)
                })
                .count()
        });
        let forming = view.age == AgeId::Feudal && frame.rules.micro_depth >= 2 && !advancing;
        let contested = invaders >= 2.max(army) || invaders >= 3 && plan.threat.is_some();
        let first_wave = plan.army_goal.min(if forming && !contested {
            4.max(frame.rules.attack_size as usize)
        } else {
            8.max(workers.div_ceil(3)).max(invaders + 2)
        });
        let under_arms = frame.rules.micro_depth >= 2
            && view.age != AgeId::Dark
            && workers >= 14
            && army < first_wave;
        let supply = |unit: &EntityDef, reserved: i32| {
            view.population + reserved + unit.population_cost
                <= view.population_cap + ready_housing(frame, unit)
        };
        let recruit = under_arms
            .then(|| {
                hosts
                    .iter()
                    .filter_map(|h| frame.definition(h))
                    .flat_map(units)
                    .filter(|u| {
                        u.gatherer.is_none()
                            && plan.military_scores.contains_key(&u.id)
                            && !has_tag(u, "siege")
                            && supply(u, queued_population)
                            && u.cost.as_ref().is_some_and(|c| {
                                let f = budget.funds();
                                f.wood >= c.wood && f.gold >= c.gold && f.stone >= c.stone
                            })
                    })
                    .min_by_key(|u| {
                        (
                            u.cost.as_ref().is_none_or(|c| !budget.can_afford(c)),
                            std::cmp::Reverse(plan.military_scores[&u.id]),
                        )
                    })
            })
            .flatten();
        if recruit.is_some() {
            hosts.sort_by_key(|h| {
                !frame.definition(h).is_some_and(|d| {
                    units(d)
                        .iter()
                        .any(|u| u.gatherer.is_none() && plan.military_scores.contains_key(&u.id))
                })
            });
        }
        let castle_drive = frame.rules.micro_depth > 0
            && view.age == AgeId::Feudal
            && !advancing
            && plan.age_ready
            && workers >= plan.age_workers
            && invaders <= 2.max(frame.army.len());
        let saving_for_age = !advancing
            && workers >= plan.age_workers
            && plan.age.is_some_and(|age| {
                resource_parts(&view.resources)
                    .into_iter()
                    .zip(resource_parts(&age.advance_cost))
                    .all(|(stock, bill)| stock * 4 >= bill * 3)
            });
        let close_castle = view.age == AgeId::Feudal
            && !contested
            && frame.rules.micro_depth >= 2
            && saving_for_age
            && plan.age_ready
            && frame
                .workers
                .iter()
                .filter(|w| {
                    harvest.job(w.id) == Some(ResourceType::Food)
                        && matches!(w.action, Action::Gathering | Action::Returning)
                })
                .take(2)
                .count()
                >= 2;
        let specialist = |u: &EntityDef,
                          represented: &BTreeSet<String>,
                          siege: usize,
                          counters: usize,
                          medics: usize| {
            config
                .nation
                .is_some_and(|n| n.unique_units.contains(&u.id))
                && !represented.contains(&u.id)
                && !plan.vulnerable_units.contains(&u.id)
                || breaks_buildings(Some(u)) && siege < plan.siege_goal
                || counters < counter_goal && plan.counter_units.contains(&u.id)
                || has_tag(u, "healer") && medics < medic_goal
        };
        // Keep an affordable specialist's yard free to reinforce the field army.
        let labs: Vec<_> = hosts
            .iter()
            .copied()
            .filter(|host| {
                !frame.definition(host).is_some_and(|d| {
                    units(d).iter().any(|u| {
                        specialist(u, &represented, siege, counters, medics)
                            && supply(u, queued_population)
                            && u.cost.as_ref().is_some_and(|cost| budget.can_afford(cost))
                    })
                })
            })
            .collect();
        self.research.start(
            research::ResearchContext {
                frame,
                config,
                harvest,
            },
            budget,
            &labs,
            plan,
            research::ResearchWindow {
                workers,
                army,
                advancing,
                under_arms,
                recruit,
            },
        );
        for host in hosts {
            if !budget.available(host.id) {
                continue;
            }
            let Some(def) = frame.definition(host) else {
                continue;
            };
            let mut roster = units(def);
            let needs_counter =
                |u: &EntityDef| counters < counter_goal && plan.counter_units.contains(&u.id);
            let need_specialist =
                |u: &EntityDef| specialist(u, &represented, siege, counters, medics);
            let support = |u: &EntityDef| {
                has_tag(u, "healer") && medics < medic_goal
                    || frame.rules.micro_depth > 0
                        && (has_tag(u, "monk")
                            && monks < monk_goal
                            && crate::ai::opening_plan::needs_monk(frame)
                            || has_tag(u, "trade")
                                && carts < cart_goal
                                && crate::ai::trade_governance::trade_destination(
                                    frame, host, None,
                                )
                                .is_some())
            };
            let breacher_due = frame.rules.micro_depth >= 2 && plan.fort.is_some() && siege == 0;
            roster.retain(|u| {
                if u.gatherer.is_some() {
                    workers < plan.worker_goal
                } else {
                    support(u)
                        || plan.military_scores.contains_key(&u.id)
                            && (army < plan.army_goal || need_specialist(u))
                }
            });
            roster.sort_by_key(|u| {
                std::cmp::Reverse((
                    breacher_due && breaks_buildings(Some(u)),
                    needs_counter(u),
                    need_specialist(u),
                    Some(u.id.as_str()) == unique && !represented.contains(&u.id),
                    support(u),
                    plan.military_scores.get(&u.id).copied().unwrap_or(0),
                ))
            });
            for unit in roster {
                let villager = unit.gatherer.is_some();
                let breaker = breaks_buildings(Some(unit));
                let cost = unit.cost.as_ref();
                let food = cost.map_or(0, |c| c.food);
                let advance_food = plan.age.map_or(0, |a| a.advance_cost.food);
                let age_funds_blocked = || {
                    cost.zip(plan.age).is_some_and(|(c, a)| {
                        resource_parts(c)
                            .into_iter()
                            .zip(resource_parts(&a.advance_cost))
                            .zip(resource_parts(budget.funds()))
                            .any(|((price, bill), stock)| price > 0 && stock - price < bill)
                    })
                };
                if !supply(unit, queued_population)
                    || villager
                        && workers >= 16
                        && army < first_wave
                        && recruit.and_then(|u| u.cost.as_ref()).is_some_and(|c| {
                            c.food > 0 && budget.funds().food < worker_food + c.food
                        })
                {
                    continue;
                }
                if breacher_due
                    && plan.siege_reserve.is_some()
                    && has_tag(unit, "siege")
                    && !breaker
                {
                    continue;
                }
                if !villager
                    && !has_tag(unit, "siege")
                    && cost.zip(plan.siege_reserve).is_some_and(|(c, r)| {
                        resource_parts(c)
                            .into_iter()
                            .zip(resource_parts(r))
                            .zip(resource_parts(budget.funds()))
                            .any(|((price, bill), stock)| price > 0 && stock < price + bill)
                    })
                {
                    continue;
                }
                if close_castle && age_funds_blocked() {
                    continue;
                }
                if castle_drive
                    && villager
                    && workers
                        >= if forming && !contested {
                            14.max(plan.age_workers)
                        } else {
                            18
                        }
                    && budget.funds().food < advance_food + food
                {
                    continue;
                }
                if castle_drive
                    && !villager
                    && food > 0
                    && army >= first_wave
                    && !(needs_counter(unit) && counters == 0)
                    && budget.funds().food < advance_food + food
                {
                    continue;
                }
                if pending_counters > 0
                    && fielded_counters < counter_goal
                    && plan.vulnerable_units.contains(&unit.id)
                    && !plan.counter_units.contains(&unit.id)
                {
                    continue;
                }
                if !villager && plan.threat.is_none() && !need_specialist(unit) {
                    if frame.rules.micro_depth > 0
                        && view.age == AgeId::Feudal
                        && !advancing
                        && plan.age.is_some()
                        && food > 0
                        && army >= first_wave
                        && budget.funds().food < advance_food + food
                    {
                        continue;
                    }
                    if army >= first_wave
                        && self.recruited >= plan.army_goal
                        && !advancing
                        && age_funds_blocked()
                    {
                        continue;
                    }
                    let investment_workers =
                        if frame.rules.micro_depth > 0 && view.age != AgeId::Dark {
                            plan.worker_goal.min(30)
                        } else {
                            plan.worker_goal
                                .saturating_sub(1)
                                .min((frame.rules.target_workers / 4) as usize)
                        };
                    if !under_arms
                        && food > 0
                        && workers < investment_workers
                        && budget.funds().food < worker_food + food
                    {
                        continue;
                    }
                }
                if budget.issue(
                    SimCommand::Train {
                        player_id: view.player_id,
                        queued: None,
                        building_id: host.id,
                        unit_def_id: unit.id.clone(),
                        count: 1,
                    },
                    unit.cost.as_ref(),
                ) {
                    self.jobs.insert(
                        host.id,
                        Recruit {
                            def_id: unit.id.clone(),
                            until: view.tick + unit.train_ticks as u32,
                            population: unit.population_cost,
                            previous_id,
                        },
                    );
                    queued_population += unit.population_cost;
                    if villager {
                        workers += 1;
                    } else if has_tag(unit, "monk") {
                        monks += 1;
                    } else if has_tag(unit, "healer") {
                        medics += 1;
                    } else if has_tag(unit, "trade") {
                        carts += 1;
                    } else {
                        army += 1;
                        self.recruited += 1;
                        represented.insert(unit.id.clone());
                        siege += usize::from(breaker);
                        if plan.counter_units.contains(&unit.id) {
                            counters += 1;
                            pending_counters += 1;
                        }
                    }
                    break;
                }
            }
        }
    }
}
