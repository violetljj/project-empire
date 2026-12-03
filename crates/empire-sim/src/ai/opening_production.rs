#[path = "opening_recruitment.rs"]
mod recruitment;
#[path = "opening_research.rs"]
pub(in crate::ai) mod research;

use crate::ai::opening_plan::{OpeningCatalog, OpeningPlan, center};
use crate::ai::{
    AdvanceRequest, AgeAdvancement, BasePlanner, KnownHarvestJobs, OrderBudget, TacticalFrame,
    has_tag, naval_building, resource_priorities::ceil_quotient,
};

use empire_contracts::generated::{AgeId, EntityDef, SimCommand};
use empire_contracts::generated::{ResourceType, SimCommandMarketTradeAction};
use research::{OpeningResearch, ResearchContext};
use std::collections::BTreeMap;

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(in crate::ai) struct OpeningProduction {
    advance: AgeAdvancement,
    jobs: BTreeMap<u32, Recruit>,
    research: OpeningResearch,
    age_observed: Option<(AgeId, u32)>,
    age_job: Option<(u32, AgeId, u32)>,
    recruited: usize,
    age_purchase_until: u32,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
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
        if self
            .age_observed
            .is_none_or(|(age, _)| age != frame.view.age)
        {
            self.recruited = 0;
            self.age_purchase_until = 0;
            self.age_observed = Some((frame.view.age, frame.view.tick));
        }
        let own = frame.own.items();
        if self.age_job.is_some_and(|(host, age, until)| {
            !own.iter().any(|e| e.id == host && e.is_complete)
                || frame.view.tick >= until
                    && crate::ai::age_rank(frame.view.age) >= crate::ai::age_rank(age)
        }) {
            self.age_job = None;
        }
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
        self.advance.pending(frame.view, next) || self.age_job.is_some()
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

    pub(in crate::ai) fn age_duration(&self, tick: u32) -> u32 {
        self.age_observed.map_or(0, |(_, start)| tick - start)
    }

    pub(in crate::ai) fn has_breacher(&self, frame: &TacticalFrame<'_>) -> bool {
        self.jobs
            .values()
            .any(|job| crate::ai::breaks_buildings(frame.view.resolved_defs.get(&job.def_id)))
    }

    pub(in crate::ai) fn research_forecast<'a>(
        &self,
        frame: &TacticalFrame<'a>,
        budget: &OrderBudget<'_>,
        config: &OpeningCatalog<'a>,
        scores: &BTreeMap<&str, i64>,
        harvest: &dyn KnownHarvestJobs,
        peaceful: bool,
    ) -> research::ResearchForecast<'a> {
        let window = peaceful
            && frame.rules.micro_depth >= 2
            && self.age_observed.is_some_and(|(_, start)| {
                frame.view.tick - start < 120 * empire_contracts::generated::SIM_TPS
            });
        self.research.forecast(
            ResearchContext {
                frame,
                config,
                harvest,
            },
            budget,
            scores,
            |id| self.jobs.contains_key(&id) || self.age_job.is_some_and(|job| job.0 == id),
            window,
        )
    }
    pub(super) fn start_signature(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        config: &OpeningCatalog<'_>,
        plan: &OpeningPlan<'_>,
        harvest: &dyn KnownHarvestJobs,
        lab: &crate::engine::VisibleEntityView,
    ) {
        self.research.signature(
            ResearchContext {
                frame,
                config,
                harvest,
            },
            budget,
            plan,
            &[lab],
        );
    }
    pub(super) fn port_research(
        &mut self,
        context: ResearchContext<'_, '_, '_>,
        budget: &mut OrderBudget<'_>,
        plan: &OpeningPlan<'_>,
        dock: &crate::engine::VisibleEntityView,
        may_start: bool,
        advancing: bool,
    ) -> bool {
        self.jobs.contains_key(&dock.id)
            || self
                .research
                .port(context, budget, plan, dock, may_start, advancing)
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
                    && frame.definition(e).is_some_and(|d| {
                        d.kind == empire_contracts::generated::EntityKind::Building
                            && !naval_building(d)
                    })
                    && !self.jobs.contains_key(&e.id)
                    && !self.research.uses(e.id)
                    && self.age_job.is_none_or(|job| job.0 != e.id)
            })
            .collect();
        let financing = plan.age.filter(|_| {
            !self.advancing(frame, plan.age) && plan.age_ready && plan.threat.is_none()
        });
        if let Some(age) = financing
            && frame.workers.len() >= plan.age_workers
            && view.resources.food < age.advance_cost.food
            && view.resources.gold >= age.advance_cost.gold + 500
            && budget.commands().iter().any(|c| {
                matches!(
                    c,
                    SimCommand::MarketTrade {
                        action: SimCommandMarketTradeAction::Buy,
                        resource: ResourceType::Food,
                        ..
                    }
                )
            })
        {
            self.age_purchase_until = view.tick + 120;
        }
        let paying = financing.is_some_and(|a| {
            view.tick < self.age_purchase_until && view.resources.gold >= a.advance_cost.gold
        });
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
            && self.advance.start(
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
            ) == Some(crate::ai::AdvanceMode::Queue)
        {
            self.age_job = Some((tc.id, age.id, view.tick + age.advance_ticks as u32));
        }
        let advancing = self.advancing(frame, plan.age);
        if paying && !advancing {
            return;
        }
        self.recruit(frame, budget, config, plan, harvest, hosts);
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
