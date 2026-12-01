#[path = "opening_research.rs"]
mod research;

use crate::ai::opening_plan::{OpeningCatalog, OpeningPlan, center};
use crate::ai::{
    AdvanceRequest, AgeAdvancement, BasePlanner, KnownHarvestJobs, OrderBudget, TacticalFrame,
    breaks_buildings, has_tag, naval_building, resource_priorities::ceil_quotient, trained_units,
};
use empire_contracts::generated::{AgeId, EntityDef, ProductionQueueItemViewKind, SimCommand};
use research::OpeningResearch;
use std::collections::BTreeMap;

#[derive(Default)]
pub(super) struct OpeningProduction {
    advance: AgeAdvancement,
    jobs: BTreeMap<u32, Recruit>,
    research: OpeningResearch,
}

struct Recruit {
    def_id: String,
    until: u32,
    population: i32,
    previous_id: u32,
}

impl OpeningProduction {
    pub(super) fn observe(&mut self, frame: &TacticalFrame<'_>) {
        self.advance.observe(frame.view);
        self.research.observe(frame);
        let own = frame.own.items();
        self.jobs.retain(|&id, job| {
            own.iter().any(|e| e.id == id && e.is_complete)
                && (frame.view.tick < job.until
                    || frame.view.population + job.population > frame.view.population_cap
                        && !own
                            .iter()
                            .any(|e| e.def_id == job.def_id && e.id > job.previous_id))
        });
    }

    pub(super) fn advancing(
        &self,
        frame: &TacticalFrame<'_>,
        next: Option<&empire_contracts::generated::AgeDef>,
    ) -> bool {
        self.advance.pending(frame.view, next)
            || frame.own.items().iter().any(|building| {
                building
                    .production_queue
                    .iter()
                    .any(|item| item.kind == ProductionQueueItemViewKind::Age)
            })
    }

    pub(super) fn military_jobs(&self, frame: &TacticalFrame<'_>) -> usize {
        self.jobs
            .values()
            .filter(|job| {
                frame
                    .view
                    .resolved_defs
                    .get(&job.def_id)
                    .is_some_and(|d| has_tag(d, "military"))
            })
            .count()
    }

    pub(super) fn produce(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        config: &OpeningCatalog<'_>,
        plan: &OpeningPlan<'_>,
        base: &mut BasePlanner,
        harvest: &dyn KnownHarvestJobs,
    ) {
        let view = frame.view;
        let hosts: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|e| {
                e.is_complete
                    && frame
                        .definition(e)
                        .is_some_and(|d| d.production.is_some() && !naval_building(d))
                    && !self.jobs.contains_key(&e.id)
                    && !self.research.uses(e.id)
                    && e.production_queue.is_empty()
            })
            .collect();
        if let Some(age) = plan.age.filter(|_| {
            plan.age_ready
                && frame.workers.len() >= plan.age_workers
                && !self.advancing(frame, plan.age)
        }) && let Some(tc) = hosts
            .iter()
            .copied()
            .find(|u| center(frame.definition(u)))
            .or_else(|| {
                frame
                    .own
                    .items()
                    .iter()
                    .copied()
                    .find(|e| e.is_complete && center(frame.definition(e)))
            })
        {
            self.advance.start(
                frame,
                budget,
                AdvanceRequest {
                    age,
                    branch_id: plan.branch,
                    town_center: tc,
                    queue_available: hosts.iter().any(|u| u.id == tc.id),
                    disabled: &config.disabled,
                },
                |def, budget| base.place_landmark(frame, budget, def, &config.disabled),
            );
        }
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
        if workers >= plan.worker_goal && !self.advancing(frame, plan.age) {
            self.research
                .start(frame, budget, &hosts, config, plan.age, harvest);
        }
        for host in hosts {
            if !budget.available(host.id) {
                continue;
            }
            let Some(def) = frame.definition(host) else {
                continue;
            };
            let unique = config
                .nation
                .map(|n| n.civilization.unique_unit_id.as_str());
            let mut roster =
                trained_units(def, view.age, unique, &config.disabled, &config.definitions);
            roster.sort_by_key(|d| {
                std::cmp::Reverse(
                    plan.military_scores
                        .get(d.id.as_str())
                        .copied()
                        .unwrap_or(0),
                )
            });
            for unit in roster {
                let villager = unit.gatherer.is_some();
                let breaker = breaks_buildings(Some(unit));
                if villager && workers >= plan.worker_goal
                    || !villager
                        && (army >= plan.army_goal
                            || !plan.military_scores.contains_key(unit.id.as_str()))
                {
                    continue;
                }
                if view.population + queued_population + unit.population_cost
                    > view.population_cap + ready_housing(frame, unit)
                {
                    continue;
                }
                if !villager
                    && !breaker
                    && siege < plan.siege_goal
                    && view.population + queued_population + unit.population_cost + 3
                        > view.population_cap + ready_housing(frame, unit)
                {
                    continue;
                }
                if !villager
                    && plan.threat.is_none()
                    && workers
                        < plan
                            .worker_goal
                            .saturating_sub(1)
                            .min((frame.rules.target_workers / 4) as usize)
                    && unit.cost.as_ref().is_some_and(|cost| {
                        cost.food > 0 && budget.funds().food < cost.food + worker_food
                    })
                {
                    continue;
                }
                if !villager
                    && view.age != AgeId::Dark
                    && plan.threat.is_none()
                    && army >= super::super::assault_size(view.age, frame.profile) as usize
                    && frame.workers.len() >= plan.age_workers
                    && let (Some(age), Some(cost)) = (plan.age, unit.cost.as_ref())
                    && !self.advancing(frame, plan.age)
                    && (cost.gold > 0 && budget.funds().gold < age.advance_cost.gold + cost.gold
                        || cost.food > 0 && budget.funds().food < age.advance_cost.food + cost.food)
                {
                    continue;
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
                    workers += usize::from(villager);
                    army += usize::from(!villager);
                    siege += usize::from(breaker);
                    break;
                }
            }
        }
    }
}

fn ready_housing(frame: &TacticalFrame<'_>, unit: &EntityDef) -> i32 {
    frame
        .own
        .items()
        .iter()
        .filter(|e| !e.is_complete)
        .filter_map(|e| {
            let def = frame.definition(e)?;
            let total = i64::from(e.construction_work_total.max(1));
            let left = 1000 - i64::from(e.construction_work_done) * 1000 / total;
            let ticks = ceil_quotient(left * i64::from(def.build_ticks), 1000);
            (def.population_provided > 0 && ticks <= i64::from(unit.train_ticks))
                .then_some(def.population_provided)
        })
        .sum()
}
