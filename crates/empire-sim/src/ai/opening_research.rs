#[path = "research_evidence.rs"]
mod evidence;
#[path = "research_rankings.rs"]
mod rankings;
use rankings::{Choice, ResearchValues, Scope};
#[path = "research_hooks.rs"]
mod hooks;
#[path = "research_modifiers.rs"]
mod modifiers;

use crate::ai::{
    KnownHarvestJobs, OrderBudget, TacticalFrame, naval_building,
    opening_plan::{OpeningCatalog, OpeningPlan, center},
    resource_priorities::resource_parts,
};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{AgeDef, AgeId, EntityDef, ResourceBundle, SimCommand};
pub(in crate::ai) use modifiers::gain as modifier_benefit;
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(in crate::ai) struct OpeningResearch {
    active: BTreeMap<u32, ResearchOrder>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct ResearchOrder {
    id: String,
    exclusive_group: Option<String>,
    end: u32,
}

#[derive(Clone, Copy)]
pub(in crate::ai) struct ResearchContext<'a, 'world, 'rules> {
    pub frame: &'a TacticalFrame<'world>,
    pub config: &'a OpeningCatalog<'rules>,
    pub harvest: &'a dyn KnownHarvestJobs,
}

pub(super) struct ResearchWindow<'a> {
    pub workers: usize,
    pub army: usize,
    pub advancing: bool,
    pub under_arms: bool,
    pub recruit: Option<&'a EntityDef>,
}

#[derive(Default)]
pub(in crate::ai) struct ResearchForecast<'a> {
    pub tech_cost: Option<ResourceBundle>,
    pub smith: Option<&'a EntityDef>,
    pub signature_lab: Option<u32>,
}

impl OpeningResearch {
    pub fn observe(&mut self, frame: &TacticalFrame<'_>) {
        self.active.retain(|&host, order| {
            frame.view.tick < order.end
                && !frame.view.researched_tech_ids.contains(&order.id)
                && frame
                    .own
                    .items()
                    .iter()
                    .any(|e| e.id == host && e.is_complete)
        });
    }
    pub fn uses(&self, host: u32) -> bool {
        self.active.contains_key(&host)
    }

    fn has_slot(&self, frame: &TacticalFrame<'_>, budget: &OrderBudget<'_>, army: usize) -> bool {
        self.active.len() < (army / 8).max(1)
            || budget.funds().wood >= 350 && budget.funds().food >= 4 * worker_food(frame)
    }

    fn commission(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        choice: Option<(u32, Choice<'_>)>,
    ) -> bool {
        let Some((host, choice)) = choice else {
            return false;
        };
        if !budget.issue(
            SimCommand::Research {
                player_id: frame.view.player_id,
                queued: None,
                building_id: host,
                tech_id: choice.tech.id.clone(),
            },
            Some(&choice.cost),
        ) {
            return false;
        }
        self.active.insert(
            host,
            ResearchOrder {
                id: choice.tech.id.clone(),
                exclusive_group: choice.tech.exclusive_group.clone(),
                end: frame.view.tick + choice.tech.research_ticks as u32,
            },
        );
        true
    }

    pub fn forecast<'a>(
        &self,
        context: ResearchContext<'_, '_, 'a>,
        budget: &OrderBudget<'_>,
        scores: &BTreeMap<&str, i64>,
        busy: impl Fn(u32) -> bool,
        signature_window: bool,
    ) -> ResearchForecast<'a> {
        let ResearchContext {
            frame,
            config,
            harvest,
        } = context;
        if frame.view.age == AgeId::Dark && !signature_window {
            return ResearchForecast::default();
        }
        let mut values = ResearchValues::new(frame, config, harvest, scores);
        let hosts: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|e| {
                !busy(e.id)
                    && frame.definition(e).is_some_and(|d| {
                        d.kind == empire_contracts::generated::EntityKind::Building
                    })
            })
            .collect();
        let ready: Vec<_> = hosts.iter().copied().filter(|e| e.is_complete).collect();
        let mut tech_cost = values
            .best(self, &ready, budget, None, false, |_| true)
            .map(|(_, c)| c.cost);
        let mut signature_lab = None;
        if signature_window {
            let land: Vec<_> = hosts
                .into_iter()
                .filter(|e| frame.definition(e).is_some_and(|d| !naval_building(d)))
                .collect();
            if let Some((_, c)) = values.best(self, &land, budget, None, true, |_| true) {
                tech_cost = Some(c.cost);
            }
            if budget.can_issue_order() {
                let paid: Vec<_> = land.into_iter().filter(|e| e.is_complete).collect();
                signature_lab = values
                    .best(self, &paid, budget, None, true, |c| budget.can_afford(c))
                    .map(|(host, _)| host);
            }
        }
        let owned: BTreeSet<_> = frame
            .own
            .items()
            .iter()
            .map(|u| u.def_id.as_str())
            .collect();
        let mut smith = None;
        let mut best_score = 0;
        if frame.view.age != AgeId::Dark {
            let all = Self::default();
            for &d in &config.buildings {
                if owned.contains(d.id.as_str()) {
                    continue;
                }
                let options = values.choices(&all, d, budget, None, Scope::Military, &|_| true);
                if let Some(first) = options.first() {
                    let score = 2 * first.score + options.get(1).map_or(0, |c| c.score);
                    if score > best_score {
                        best_score = score;
                        smith = Some(d)
                    }
                }
            }
        }
        ResearchForecast {
            tech_cost,
            smith,
            signature_lab,
        }
    }

    pub(super) fn signature(
        &mut self,
        context: ResearchContext<'_, '_, '_>,
        budget: &mut OrderBudget<'_>,
        plan: &OpeningPlan<'_>,
        hosts: &[&Unit],
    ) -> bool {
        let ResearchContext {
            frame,
            config,
            harvest,
        } = context;
        if !budget.can_issue_order() || !self.has_slot(frame, budget, frame.army.len()) {
            return false;
        }
        let scores = borrow_scores(plan);
        let choice = ResearchValues::new(frame, config, harvest, &scores).best(
            self,
            hosts,
            budget,
            None,
            true,
            |c| budget.can_afford(c),
        );
        self.commission(frame, budget, choice)
    }

    pub(super) fn port(
        &mut self,
        context: ResearchContext<'_, '_, '_>,
        budget: &mut OrderBudget<'_>,
        plan: &OpeningPlan<'_>,
        dock: &Unit,
        may_start: bool,
        advancing: bool,
    ) -> bool {
        let ResearchContext {
            frame,
            config,
            harvest,
        } = context;
        if self.uses(dock.id) {
            return true;
        }
        if !may_start
            || frame.rules.micro_depth == 0
            || !budget.can_issue_order()
            || !self.has_slot(frame, budget, frame.army.len())
        {
            return false;
        }
        let age = plan
            .age
            .filter(|a| !advancing && (frame.view.age == AgeId::Feudal || close_age(frame, a)));
        let scores = borrow_scores(plan);
        let choice = ResearchValues::new(frame, config, harvest, &scores).best(
            self,
            &[dock],
            budget,
            age,
            false,
            |c| budget.can_afford(c),
        );
        self.commission(frame, budget, choice)
    }

    pub(super) fn start(
        &mut self,
        context: ResearchContext<'_, '_, '_>,
        budget: &mut OrderBudget<'_>,
        hosts: &[&Unit],
        plan: &OpeningPlan<'_>,
        w: ResearchWindow<'_>,
    ) {
        let ResearchContext {
            frame,
            config,
            harvest,
        } = context;
        if frame.rules.micro_depth == 0 || !budget.can_issue_order() || config.techs.is_empty() {
            return;
        }
        let dark = frame.view.age == AgeId::Dark;
        let saving = !w.advancing
            && w.workers >= plan.age_workers
            && plan.age.is_some_and(|a| close_age(frame, a));
        let reserve = plan
            .age
            .filter(|_| !w.advancing && (saving || dark || frame.view.age == AgeId::Feudal));
        let food = worker_food(frame);
        let mut labs: Vec<_> = hosts
            .iter()
            .copied()
            .filter(|e| {
                let Some(d) = frame.definition(e) else {
                    return false;
                };
                let tc = center(Some(d));
                if dark && (!tc || w.workers < plan.worker_goal || w.advancing)
                    || tc
                        && (saving && !dark
                            || w.workers < 16.min(plan.worker_goal) && budget.funds().food >= food)
                {
                    return false;
                }
                let first_screen =
                    !frame.enemies.items().is_empty() && w.army < frame.rules.attack_size as usize;
                let roster = crate::ai::trained_units(
                    d,
                    frame.view.age,
                    config
                        .nation
                        .map(|n| n.civilization.unique_unit_id.as_str()),
                    &config.disabled,
                    &config.definitions,
                );
                !((w.under_arms || first_screen || w.advancing && w.army < plan.army_goal)
                    && roster
                        .iter()
                        .any(|u| plan.military_scores.contains_key(&u.id)))
            })
            .collect();
        if labs.is_empty() {
            return;
        }
        let scores = borrow_scores(plan);
        let mut values = ResearchValues::new(frame, config, harvest, &scores);
        let mut tc_researching = frame
            .own
            .items()
            .iter()
            .any(|e| self.uses(e.id) && center(frame.definition(e)));
        for _ in 0..(frame.rules.burst / 3).clamp(1, 3) {
            if !self.has_slot(frame, budget, w.army)
                || w.under_arms
                    && (!self.active.is_empty()
                        || plan
                            .first_producer
                            .and_then(|yard| yard.cost.as_ref())
                            .is_some_and(|cost| budget.funds().wood < cost.wood))
                || !budget.can_issue_order()
            {
                break;
            }
            if w.workers < plan.worker_goal && tc_researching {
                labs.retain(|e| !center(frame.definition(e)))
            }
            let choice = values.best(self, &labs, budget, reserve, false, |cost| {
                budget.can_afford(cost)
                    && (w.workers >= plan.worker_goal
                        || cost.food == 0
                        || budget.funds().food - cost.food >= food)
                    && w.recruit.and_then(|u| u.cost.as_ref()).is_none_or(|r| {
                        resource_parts(budget.funds())
                            .into_iter()
                            .zip(resource_parts(cost))
                            .zip(resource_parts(r))
                            .all(|((stock, charge), reserve)| stock - charge >= reserve)
                    })
            });
            if let Some((host, _)) = &choice {
                tc_researching |= labs
                    .iter()
                    .any(|e| e.id == *host && center(frame.definition(e)));
            }
            if !self.commission(frame, budget, choice) {
                break;
            }
        }
    }
}
fn worker_food(frame: &TacticalFrame<'_>) -> i32 {
    frame
        .workers
        .first()
        .and_then(|e| frame.definition(e)?.cost.as_ref())
        .map_or(0, |c| c.food)
}
fn close_age(frame: &TacticalFrame<'_>, a: &AgeDef) -> bool {
    resource_parts(&frame.view.resources)
        .into_iter()
        .zip(resource_parts(&a.advance_cost))
        .all(|(s, p)| s * 4 >= p * 3)
}
fn borrow_scores<'a>(plan: &'a OpeningPlan<'_>) -> BTreeMap<&'a str, i64> {
    plan.military_scores
        .iter()
        .map(|(k, v)| (k.as_str(), *v))
        .collect()
}
fn round_ratio(numerator: i64, denominator: i64) -> i64 {
    (numerator + denominator / 2).div_euclid(denominator)
}
