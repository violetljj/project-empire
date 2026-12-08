#[path = "opening_campaign.rs"]
mod campaign;
#[path = "cavalry_raid.rs"]
mod cavalry_raid;
#[path = "civic_monks.rs"]
mod civic_monks;
#[path = "opening_guard.rs"]
mod defense;
#[path = "opening_muster.rs"]
mod muster;
#[path = "opening_production.rs"]
pub(in crate::ai) mod production;
#[path = "opening_save.rs"]
mod save;
#[path = "opening_settlement.rs"]
mod settlement;

use campaign::OpeningCampaign;
use defense::{OpeningGuard, choose_scout};
use muster::OpeningMuster;
use production::OpeningProduction;
pub use save::OpeningSave;

use super::allied_reports::OpeningBrief;
use super::harbor_survey::{HarborOptions, HarborSurvey};
use super::market_exchange::{MarketExchange, investment};
use super::opening_plan::{OpeningCatalog, OpeningForecast, OpeningPlan};
use super::trade_governance::TradeGovernance;
use super::{
    AiCatalog, BasePlanner, BudgetObservation, CivicHerding, DiplomacyAgent, EconomyManager,
    EdictSituation, OrderBudget, OrderHistory, PostureDirector, ResourceMemory, ScoutMemory,
    SeatCadence, SightGrid, TacticalFrame, TreatyMuster, UnitMicro, WildlifeOrders, WorkerShelter,
    cadence_phase, choose_edict, difficulty_rules, observe_sight,
};
use crate::engine::{ControllerSave, PlayerView, SeatController};
use empire_contracts::generated::{
    AIDifficulty, EntityActionState as Action, SimCommand, StrategicIntent,
};
use std::sync::Arc;

/// Plans economy, military and diplomacy for a live seat using its filtered view.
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
    fn save_state(&self) -> Option<ControllerSave> {
        Some(ControllerSave::Opening(Box::new(OpeningSave::capture(
            self,
        ))))
    }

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
        if view.match_ended || !self.should_decide(view.tick, view.player_id) {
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

    fn take_strategic_intent(&mut self) -> Option<StrategicIntent> {
        self.seat.as_mut()?.published_intent.take()
    }
}

#[derive(serde::Deserialize, serde::Serialize)]
struct OpeningSeat {
    player_id: i32,
    civ_id: String,
    last_tick: Option<u32>,
    cadence: SeatCadence,
    #[serde(skip)]
    sight: SightGrid,
    memory: ScoutMemory,
    resources: ResourceMemory,
    history: OrderHistory,
    campaign: OpeningCampaign,
    briefs: OpeningBrief,
    strategy: PostureDirector,
    dip: DiplomacyAgent,
    economy: EconomyManager,
    base: BasePlanner,
    herd: CivicHerding,
    monks: civic_monks::CivicMonks,
    market: MarketExchange,
    trade: TradeGovernance,
    harbor: HarborSurvey,
    field_defenses: super::fieldworks::FieldDefenses,
    wildlife: WildlifeOrders,
    micro: UnitMicro,
    defense: OpeningGuard,
    muster: OpeningMuster,
    shelter: WorkerShelter,
    treaty: TreatyMuster,
    production: OpeningProduction,
    published_intent: Option<StrategicIntent>,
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
            campaign: OpeningCampaign::default(),
            briefs: OpeningBrief::default(),
            strategy: PostureDirector::default(),
            dip: DiplomacyAgent::default(),
            economy: EconomyManager::default(),
            base: BasePlanner::default(),
            herd: CivicHerding::default(),
            monks: civic_monks::CivicMonks::default(),
            market: MarketExchange::default(),
            trade: TradeGovernance::default(),
            harbor: HarborSurvey::default(),
            field_defenses: super::fieldworks::FieldDefenses::default(),
            wildlife: WildlifeOrders::default(),
            micro: UnitMicro::default(),
            defense: OpeningGuard::default(),
            muster: OpeningMuster::default(),
            shelter: WorkerShelter::default(),
            treaty: TreatyMuster::default(),
            production: OpeningProduction::default(),
            published_intent: None,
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
            research_tree: &catalog.technologies,
        };
        let age = catalog
            .ages
            .iter()
            .find(|a| super::age_rank(a.id) == super::age_rank(view.age) + 1);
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
        self.monks
            .reserve_sacred_guard(&frame, &mut budget, difficulty);
        let treaty = super::treaty::treaty_active(view);
        let hold_main_army = view.tick < super::difficulty::first_main_attack_tick(difficulty);
        let briefing = self.campaign.prepare(
            &frame,
            &mut budget,
            &self.sight,
            &self.memory,
            treaty || hold_main_army,
        );
        self.published_intent = Some(briefing.operation.intent.clone());
        let mut plan = OpeningPlan::from_observations(
            &frame,
            &self.memory,
            &mut budget,
            &mut self.strategy,
            &config,
            OpeningForecast {
                sacred_objective: super::difficulty::sacred_objective(difficulty),
                age,
                advancing,
                operation: &briefing.operation,
                production: &self.production,
                harvest: self.economy.jobs(),
            },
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
        if let Some(lab) = plan
            .signature_lab
            .and_then(|id| frame.own.items().iter().copied().find(|e| e.id == id))
            && !frame.enemies.items().iter().any(|e| {
                frame.enemy_definition(e).is_some_and(|d| {
                    d.kind == empire_contracts::generated::EntityKind::Unit
                        && d.combat.is_some()
                        && d.gatherer.is_none()
                })
            })
            && frame.view.victory_countdown.is_none()
        {
            self.production.start_signature(
                &frame,
                &mut budget,
                &config,
                &plan,
                self.economy.jobs(),
                lab,
            );
        }
        let idle =
            frame.workers.len() <= 4 && frame.workers.iter().all(|e| e.action == Action::Idle);
        let crisis_mode = super::countdown_mode(view).filter(|mode| {
            !treaty && (!briefing.operation.recall || *mode == super::CountdownMode::Hold)
        });
        let crisis = crisis_mode.is_some();
        if !crisis
            && view.age == empire_contracts::generated::AgeId::Dark
            && (first || idle)
            && frame.workers.len() < plan.age_workers
            && plan.threat.is_none()
            && view.population < view.population_cap
        {
            self.economy
                .start_crew(&frame, &mut budget, &config.buildings, &sources);
        }
        let reserving_prestige = !crisis
            && super::imperial_governance::govern(
                &frame,
                &mut budget,
                catalog,
                &config,
                self.economy.jobs(),
                plan.posture,
            );
        if !reserving_prestige
            && !treaty
            && let Some(edict) = choose_edict(
                &frame,
                &budget,
                &catalog.edicts,
                EdictSituation {
                    posture: plan.posture,
                    advance: age,
                    busy_yards: self.production.military_jobs(&frame),
                    crisis: crisis_mode,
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
        if !crisis {
            self.market
                .run(&frame, &mut budget, &config, &plan, advancing);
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
            unique_units: nation.map(|n| &n.unique_units),
            screen_timber: plan.age_site.and_then(|d| d.cost.as_ref()).map(|c| c.wood),
            crisis,
            disabled: &config.disabled,
        };
        self.harbor.launch_pioneer(
            &frame,
            &mut budget,
            &mut self.base,
            &self.memory,
            &harbor,
            |budget, dock, may_start| {
                self.production.port_research(
                    production::research::ResearchContext {
                        frame: &frame,
                        config: &config,
                        harvest: self.economy.jobs(),
                    },
                    budget,
                    &plan,
                    dock,
                    may_start,
                    advancing,
                )
            },
        );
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
        if !treaty && !briefing.explicit {
            self.micro.siege_discipline(&frame, &mut budget);
        }
        if !treaty && !briefing.explicit {
            if let Some(scout) = self
                .micro
                .scout_id
                .and_then(|id| frame.army.iter().copied().find(|u| u.id == id))
            {
                self.micro.protect_scout(
                    &frame,
                    &self.memory,
                    &mut budget,
                    scout,
                    &catalog.abilities,
                );
            }
            self.micro.break_lost_focus(&frame, &mut budget);
            if let Some(home) = frame.home {
                self.muster
                    .withdraw_from_forts(&frame, &mut budget, &mut self.micro, home);
                self.micro
                    .crews
                    .update(&frame, &self.memory, &mut budget, self.micro.scout_id);
            }
            self.defense
                .run(&frame, &mut budget, &mut self.micro, &catalog.abilities);
        }
        self.herd.manage(&frame, &mut budget);
        self.monks.manage(&frame, &mut budget);
        self.trade.manage(&frame, &mut budget, &plan.demand.weights);
        self.economy.repair(&frame, &mut budget, None);
        budget.use_economic_lane();
        self.base.resume(&frame, &mut budget);
        let market = (!crisis)
            .then(|| investment(&frame, &budget, &config, &plan))
            .flatten();
        if let Some(cost) = market.and_then(|def| def.cost.as_ref())
            && budget.funds().wood < cost.wood
        {
            plan.demand.weights.wood += ((cost.wood - budget.funds().wood + 1) / 2).min(60);
        }
        settlement::develop(
            &frame,
            &mut budget,
            &mut self.base,
            &mut self.economy,
            settlement::Sites {
                sources: &sources,
                market,
                tiers: &catalog.prosperity_tiers,
            },
            &config,
            &plan,
        );
        self.production.produce(
            &frame,
            &mut budget,
            &config,
            &plan,
            &mut self.base,
            self.economy.jobs(),
        );
        self.field_defenses.run(
            &frame,
            &mut budget,
            &config,
            &mut self.base,
            plan.age.filter(|_| !advancing).map(|a| &a.advance_cost),
        );
        self.economy
            .gather(&frame, &mut budget, &plan.demand, &sources, handoff, false);
        budget.use_tactical_lane(0);
        if hold_main_army {
            // The local guard, shelter, recruitment and economy have already acted.
            // Scout with one unit, but don't start an expedition, raid or army march.
            if !treaty
                && let Some(home) = frame.home
                && let (Some(scout), _) = choose_scout(&frame, &self.memory, &mut self.micro)
            {
                self.micro
                    .scout(&frame, &self.memory, &mut budget, scout, home);
            }
        } else if treaty {
            self.campaign
                .issue(&frame, &mut budget, &self.sight, &briefing, treaty);
            self.treaty.stage(&frame, &self.memory, &mut budget);
        } else if !self
            .campaign
            .issue(&frame, &mut budget, &self.sight, &briefing, treaty)
            && let Some(home) = frame.home
        {
            cavalry_raid::order(
                &frame,
                &self.memory,
                &mut budget,
                &mut self.micro,
                plan.posture,
            );
            let (scout, assigned) = choose_scout(&frame, &self.memory, &mut self.micro);
            if let Some(scout) = scout.filter(|_| assigned) {
                self.micro.protect_scout(
                    &frame,
                    &self.memory,
                    &mut budget,
                    scout,
                    &catalog.abilities,
                );
            }
            self.muster.gather(
                &frame,
                &self.memory,
                &mut budget,
                &mut self.micro,
                scout.map(|unit| unit.id),
                plan.posture,
            );
            if let Some(scout) = scout {
                self.micro
                    .scout(&frame, &self.memory, &mut budget, scout, home);
            }
            if !frame.army.is_empty() {
                self.micro.finish_tactical(&frame);
            }
        }
        self.base.finish_decision(budget.commands());
        budget.into_commands()
    }
}
