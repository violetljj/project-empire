#[path = "opening_guard.rs"]
mod defense;
#[path = "opening_production.rs"]
mod production;

use defense::{OpeningGuard, choose_scout};
use production::OpeningProduction;

use super::allied_reports::OpeningBrief;
use super::harbor_survey::{HarborOptions, HarborSurvey};
use super::opening_infrastructure::{drops_off, housing_reserve, infrastructure, is_farm};
use super::opening_plan::{OpeningCatalog, OpeningPlan};
use super::resource_priorities::resource_parts;
use super::trade_governance::TradeGovernance;
use super::{
    AiCatalog, BasePlanner, BudgetObservation, BuildRequest, CivicHerding, DiplomacyAgent,
    EconomyManager, EdictSituation, OrderBudget, OrderHistory, PostureDirector, ResourceMemory,
    ScoutMemory, SeatCadence, SightGrid, TacticalFrame, TreatyMuster, UnitMicro, WildlifeOrders,
    WorkerShelter, cadence_phase, choose_economic_policy, choose_edict, difficulty_rules, has_tag,
    observe_sight,
};
use crate::engine::{PlayerView, SeatController};
use empire_contracts::generated::{
    AIDifficulty, AgeId, EntityActionState as Action, ResourceType, SimCommand,
};
use std::sync::Arc;

/// Dark Age controller used by the migration's side-by-side command check.
pub struct OpeningController {
    catalog: Arc<AiCatalog>,
    difficulty: AIDifficulty,
    seat: Option<OpeningSeat>,
}

impl OpeningController {
    pub fn new(catalog: Arc<AiCatalog>, difficulty: AIDifficulty) -> Self {
        Self {
            catalog,
            difficulty,
            seat: None,
        }
    }
}

impl SeatController for OpeningController {
    fn should_decide(&self, tick: u32, player_id: i32) -> bool {
        self.seat.as_ref().map_or_else(
            || {
                let rules = difficulty_rules(self.difficulty);
                tick % rules.cadence as u32 == cadence_phase(player_id, rules) as u32
            },
            |seat| {
                seat.cadence
                    .should_decide(tick, player_id, &seat.shelter, false)
            },
        )
    }

    fn decide(&mut self, view: &PlayerView) -> Vec<SimCommand> {
        if view.age != AgeId::Dark || !self.should_decide(view.tick, view.player_id) {
            return Vec::new();
        }
        if self.seat.as_ref().is_none_or(|seat| {
            seat.player_id != view.player_id
                || seat.civ_id != view.civ_id
                || seat.last_tick.is_some_and(|tick| view.tick < tick)
        }) {
            self.seat = Some(OpeningSeat::new(view, self.difficulty));
        }
        self.seat.as_mut().map_or_else(Vec::new, |seat| {
            seat.decide(view, &self.catalog, self.difficulty)
        })
    }
}

struct OpeningSeat {
    player_id: i32,
    civ_id: String,
    last_tick: Option<u32>,
    cadence: SeatCadence,
    sight: SightGrid,
    memory: ScoutMemory,
    resources: ResourceMemory,
    history: OrderHistory,
    briefs: OpeningBrief,
    strategy: PostureDirector,
    dip: DiplomacyAgent,
    economy: EconomyManager,
    base: BasePlanner,
    herd: CivicHerding,
    trade: TradeGovernance,
    harbor: HarborSurvey,
    wildlife: WildlifeOrders,
    scout: Option<u32>,
    micro: UnitMicro,
    defense: OpeningGuard,
    shelter: WorkerShelter,
    treaty: TreatyMuster,
    production: OpeningProduction,
}

impl OpeningSeat {
    fn new(view: &PlayerView, difficulty: AIDifficulty) -> Self {
        Self {
            player_id: view.player_id,
            civ_id: view.civ_id.clone(),
            last_tick: None,
            cadence: SeatCadence::new(difficulty),
            sight: SightGrid::default(),
            memory: ScoutMemory::new(view.map_width, view.map_height),
            resources: ResourceMemory::default(),
            history: OrderHistory::default(),
            briefs: OpeningBrief::default(),
            strategy: PostureDirector::default(),
            dip: DiplomacyAgent::default(),
            economy: EconomyManager::default(),
            base: BasePlanner::default(),
            herd: CivicHerding::default(),
            trade: TradeGovernance::default(),
            harbor: HarborSurvey::default(),
            wildlife: WildlifeOrders::default(),
            scout: None,
            micro: UnitMicro::default(),
            defense: OpeningGuard::default(),
            shelter: WorkerShelter::default(),
            treaty: TreatyMuster::default(),
            production: OpeningProduction::default(),
        }
    }

    fn decide(
        &mut self,
        view: &PlayerView,
        catalog: &AiCatalog,
        difficulty: AIDifficulty,
    ) -> Vec<SimCommand> {
        if self.last_tick == Some(view.tick) {
            return Vec::new();
        }
        let rules = difficulty_rules(difficulty);
        let first = self.last_tick.replace(view.tick).is_none();
        let handoff =
            first && i64::from(view.tick) > i64::from(cadence_phase(view.player_id, rules));
        observe_sight(&mut self.sight, view);
        let observed = self.resources.observe(view, &self.sight, handoff);
        self.memory.observe(view, &self.sight, &catalog.entities);
        let nation = catalog.nation(&view.civ_id);
        let profile = nation
            .filter(|_| rules.micro_depth > 0)
            .map(|nation| &nation.profile);
        let frame = TacticalFrame::new(
            view,
            &catalog.entities,
            observed,
            self.memory.fortifications(),
            profile,
            rules,
        );
        let config = OpeningCatalog {
            nation,
            buildings: catalog.buildable(view, false),
            definitions: view
                .resolved_defs
                .iter()
                .map(|(id, d)| (id.as_str(), d))
                .collect(),
            disabled: nation
                .into_iter()
                .flat_map(|n| n.disabled_entities.iter().map(String::as_str))
                .collect(),
            techs: catalog.researchable(view).collect(),
        };
        let age = catalog.ages.iter().find(|a| a.id == AgeId::Feudal);
        self.production.observe(&frame);
        let advancing = self.production.advancing(&frame, age);
        let mut budget = OrderBudget::new(
            BudgetObservation {
                tick: view.tick as i32,
                resources: &view.resources,
                victory_countdown: view.victory_countdown.is_some(),
                enemy_contact: !view.visible_enemies.is_empty(),
            },
            rules,
            &mut self.history,
        );
        let plan = OpeningPlan::from_observations(
            &frame,
            &self.memory,
            &budget,
            &mut self.strategy,
            &config,
            age,
            advancing,
        );
        self.cadence.observe(view);
        self.briefs
            .run(&frame, &mut budget, &config.buildings, &plan, advancing);
        let preference = profile.and_then(|p| p.diplomacy_personality).or_else(|| {
            nation.and_then(|n| n.civilization.ai_profile.as_ref()?.diplomacy_personality)
        });
        self.dip.run(
            &frame,
            &mut budget,
            preference,
            age.filter(|_| !advancing).map(|a| &a.advance_cost),
        );
        let sources = self.economy.observe_sources(&frame);
        let idle =
            frame.workers.len() <= 4 && frame.workers.iter().all(|e| e.action == Action::Idle);
        if (first || idle)
            && frame.workers.len() < plan.age_workers
            && plan.threat.is_none()
            && view.population < view.population_cap
        {
            self.economy
                .start_crew(&frame, &mut budget, &config.buildings, &sources);
        }
        let treaty = super::treaty::treaty_active(view);
        if let Some(policy) = choose_economic_policy(
            &frame,
            &budget,
            catalog,
            self.economy.jobs(),
            plan.posture,
            false,
        ) {
            budget.issue(
                SimCommand::SetEconomicPolicy {
                    player_id: view.player_id,
                    queued: None,
                    policy_id: policy.id.clone(),
                },
                None,
            );
        }
        if !treaty
            && let Some(edict) = choose_edict(
                &frame,
                &budget,
                &catalog.edicts,
                EdictSituation {
                    posture: plan.posture,
                    advance: age,
                    busy_yards: self.production.military_jobs(&frame),
                    crisis: None,
                    disabled: &config.disabled,
                },
            )
        {
            budget.issue(
                SimCommand::EnactEdict {
                    player_id: view.player_id,
                    queued: None,
                    edict_id: edict.id.clone(),
                },
                None,
            );
        }
        self.wildlife
            .run(&frame, &mut budget, &catalog.technologies, false);
        if !treaty {
            self.shelter
                .update(&frame, &mut budget, self.economy.jobs());
        }
        let coastal_sites = catalog.buildable(view, true);
        let harbor = HarborOptions {
            buildings: &coastal_sites,
            jobs: self.economy.jobs(),
            crisis: false,
            disabled: &config.disabled,
        };
        self.harbor
            .launch_pioneer(&frame, &mut budget, &mut self.base, &self.memory, &harbor);
        self.harbor.inspect_stalled_scout(
            &frame,
            &mut budget,
            &mut self.base,
            self.micro.scout_march(),
            &harbor,
        );
        budget.use_tactical_lane(if !frame.workers.is_empty() && rules.micro_depth > 0 {
            2
        } else {
            0
        });
        let guarded_sector = if treaty {
            None
        } else {
            self.scout
                .and_then(|id| frame.army.iter().find(|u| u.id == id))
                .and_then(|scout| {
                    self.micro.protect_scout(
                        &frame,
                        &self.memory,
                        &mut budget,
                        scout,
                        &catalog.abilities,
                    )
                })
        };
        if !treaty {
            self.defense
                .run(&frame, &mut budget, &mut self.micro, self.scout);
        }
        self.herd.manage(&frame, &mut budget);
        self.trade.manage(&frame, &mut budget, &plan.demand.weights);
        self.economy.repair(&frame, &mut budget, None);
        budget.use_economic_lane();
        self.base.resume(&frame, &mut budget);
        let house = self.economy.housing(&frame, &config.buildings);
        let infrastructure = infrastructure(
            &frame,
            &budget,
            &sources,
            self.economy.jobs(),
            &config.buildings,
            &plan.demand.weights,
        );
        let worker_food = frame
            .workers
            .first()
            .and_then(|w| frame.definition(w)?.cost.as_ref())
            .map_or(0, |c| c.food);
        let (early_camp, emergency_food) =
            infrastructure.as_ref().map_or((false, false), |project| {
                let depot = has_tag(project.definition, "drop_off");
                let wood = depot && drops_off(project.definition, ResourceType::Wood);
                let first_mine = rules.micro_depth >= 2
                    && depot
                    && drops_off(project.definition, ResourceType::Gold)
                    && !frame.own.items().iter().any(|site| {
                        frame.definition(site).is_some_and(|def| {
                            has_tag(def, "drop_off") && drops_off(def, ResourceType::Gold)
                        })
                    });
                let food_short =
                    is_farm(project.definition) && budget.funds().food < 2 * worker_food;
                let first_depot = depot
                    && frame.workers.len() <= plan.age_workers
                    && !frame.own.items().iter().any(|site| {
                        frame
                            .definition(site)
                            .is_some_and(|def| has_tag(def, "drop_off"))
                    });
                let priority = wood
                    || first_mine
                    || rules.micro_depth > 0
                        && plan.threat.is_none()
                        && (food_short || first_depot);
                (priority, food_short)
            });
        let project = infrastructure
            .as_ref()
            .map(|site| (site.definition, Some(site.anchor)));
        let reserves = housing_reserve(&frame, &config.buildings);
        let industry = plan
            .yard
            .or(plan.first_producer)
            .and_then(|d| d.cost.as_ref());
        let payable_project = project.filter(|(d, _)| {
            emergency_food
                || industry.is_none_or(|price| {
                    let cost = d.cost.as_ref().map_or([0; 4], resource_parts);
                    cost.into_iter()
                        .zip(resource_parts(price))
                        .zip(resource_parts(budget.funds()))
                        .all(|((cost, industrial), stock)| cost == 0 || stock - cost >= industrial)
                })
        });
        let choices = [
            house.map(|d| (d, None)),
            project.filter(|_| early_camp),
            plan.civic.map(|d| (d, None)),
            plan.yard.map(|d| (d, None)),
            payable_project.filter(|_| !early_camp),
        ];
        for (definition, anchor) in choices.into_iter().flatten() {
            if plan.threat.is_none()
                && let Some(reserve) = reserves
                    .filter(|house| definition.population_provided < house.population_provided)
                && let (Some(cost), Some(upcoming)) =
                    (definition.cost.as_ref(), reserve.cost.as_ref())
                && resource_parts(cost)
                    .into_iter()
                    .zip(resource_parts(upcoming))
                    .zip(resource_parts(budget.funds()))
                    .any(|((cost, upcoming), stock)| stock < cost + upcoming)
            {
                continue;
            }
            if self.base.build(
                &frame,
                &mut budget,
                BuildRequest {
                    definition,
                    buildable: &config.buildings,
                    anchor,
                    inner_city: false,
                    field_builders: None,
                    jobs: Some(self.economy.jobs()),
                    scouted_shore: None,
                },
            ) {
                break;
            }
        }
        self.production.produce(
            &frame,
            &mut budget,
            &config,
            &plan,
            &mut self.base,
            self.economy.jobs(),
        );
        self.economy
            .gather(&frame, &mut budget, &plan.demand, &sources, handoff, false);
        budget.use_tactical_lane(0);
        let mut scouted_sector = None;
        if treaty {
            self.treaty.stage(&frame, &self.memory, &mut budget);
        } else if let Some(home) = frame.home
            && let Some(scout) = choose_scout(&frame, self.scout, &self.memory)
        {
            let destination = if self.scout == Some(scout.id) {
                None
            } else {
                self.scout = Some(scout.id);
                self.micro.set_scout(self.scout);
                self.micro.protect_scout(
                    &frame,
                    &self.memory,
                    &mut budget,
                    scout,
                    &catalog.abilities,
                )
            };
            scouted_sector = destination.or_else(|| {
                self.micro
                    .scout(&frame, &self.memory, &mut budget, scout, home)
            });
        }
        for sector in [guarded_sector, scouted_sector].into_iter().flatten() {
            self.memory.record_destination(sector.sector, view.tick);
        }
        self.base.finish_decision(budget.commands());
        budget.into_commands()
    }
}
