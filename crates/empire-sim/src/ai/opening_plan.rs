#[path = "opening_civic.rs"]
mod civic;
#[path = "opening_growth.rs"]
mod growth;
#[path = "opening_industry.rs"]
mod industry;
use super::harvest_scores::RESOURCE_ORDER;
use super::resource_priorities::{has_income, resource_parts};
use super::{
    NationRules, Opening, OrderBudget, Posture, PostureDirector, ScoutMemory, SpendingGoal,
    StrategicOperation, TacticalFrame, choose_branch, has_tag, home_incursion, resource_priorities,
};
use crate::ai::military::{MilitaryRankInput, rank_military, trained_units};
use crate::engine::VisibleEntityView as Unit;
pub(super) use civic::needs_monk;
use empire_contracts::generated::ResourceType;
use empire_contracts::generated::{
    AgeDef, AgeId, CampaignDirectiveKind, CivilizationDefAiPreferredStrategy as Strategy,
    EntityDef, EntityKind, ResourceBundle, SIM_TPS, StrategicIntentGoal, TechDef,
};
use std::collections::{BTreeMap, BTreeSet};

pub(super) struct OpeningCatalog<'a> {
    pub nation: Option<&'a NationRules>,
    pub buildings: Vec<&'a EntityDef>,
    pub definitions: BTreeMap<&'a str, &'a EntityDef>,
    pub disabled: BTreeSet<&'a str>,
    pub techs: Vec<&'a TechDef>,
    pub research_tree: &'a [TechDef],
}

pub(super) struct OpeningForecast<'a, 'operation> {
    pub sacred_objective: Option<(u32, usize)>,
    pub age: Option<&'a AgeDef>,
    pub advancing: bool,
    pub operation: &'operation StrategicOperation,
    pub production: &'operation super::opening_controller::production::OpeningProduction,
    pub harvest: &'operation dyn super::KnownHarvestJobs,
}

pub(super) struct OpeningPlan<'a> {
    pub posture: Posture,
    pub age: Option<&'a AgeDef>,
    pub age_ready: bool,
    pub age_workers: usize,
    pub branch: Option<&'a str>,
    pub threat: Option<&'a Unit>,
    pub worker_goal: usize,
    pub army_goal: usize,
    pub siege_goal: usize,
    pub siege_reserve: Option<&'a ResourceBundle>,
    pub yard: Option<&'a EntityDef>,
    pub first_producer: Option<&'a EntityDef>,
    pub age_site: Option<&'a EntityDef>,
    pub civic: Option<&'a EntityDef>,
    pub first_monastery: Option<&'a EntityDef>,
    pub monk_goal: Option<usize>,
    pub counter_units: BTreeSet<String>,
    pub vulnerable_units: BTreeSet<String>,
    pub fort: Option<&'a Unit>,
    pub frontier_defense: Option<&'a EntityDef>,
    pub signature_lab: Option<u32>,
    pub military_scores: BTreeMap<String, i64>,
    pub demand: super::GatherDemand,
}

impl<'a> OpeningPlan<'a> {
    pub fn from_observations(
        frame: &TacticalFrame<'a>,
        memory: &'a ScoutMemory,
        budget: &mut OrderBudget<'_>,
        director: &mut PostureDirector,
        options: &OpeningCatalog<'a>,
        forecast: OpeningForecast<'a, '_>,
    ) -> Self {
        let OpeningForecast {
            sacred_objective,
            age,
            advancing,
            operation,
            production,
            harvest,
        } = forecast;
        let OpeningCatalog {
            nation,
            buildings,
            definitions,
            disabled,
            ..
        } = options;
        let rules = frame.rules;
        let view = frame.view;
        let preferred = nation
            .filter(|_| rules.micro_depth >= 2)
            .map(|n| n.civilization.ai_preferred_strategy);
        let (barracks_workers, _, opening_weights, favorite) = preferences(preferred);
        let fallback_tags: Vec<_> = favorite.iter().map(|&tag| tag.to_owned()).collect();
        let treaty = super::treaty::treaty_active(view);
        let threat = if treaty { None } else { home_incursion(frame) };
        let baseline = if treaty {
            Posture::Boom
        } else {
            let opening = preferred.map_or(Opening::Balanced, Opening::Preferred);
            director.evaluate(frame, memory, opening, threat.is_some())
        };
        let recent_recall = operation.recall
            && (threat.is_some()
                || i64::from(view.tick) - i64::from(operation.intent.since_tick)
                    < i64::from(30 * SIM_TPS));
        let posture = if recent_recall {
            Posture::Defend
        } else if threat.is_none()
            && operation.field_kind == Some(CampaignDirectiveKind::RaidEconomy)
        {
            Posture::Raid
        } else {
            baseline
        };
        let sites: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|e| {
                frame
                    .definition(e)
                    .is_some_and(|d| d.kind == EntityKind::Building)
            })
            .collect();
        let growth::Growth {
            worker_goal,
            age_workers,
            army_goal,
            age_ready,
            assault,
            banking,
            opening_branch,
        } = growth::workforce(frame, memory, options, &sites, &forecast, threat, posture);
        let rank = super::age_rank(view.age);
        let dark = view.age == AgeId::Dark;
        let army = frame.army.len();
        let workers = frame.workers.len();
        let mut own_ids = BTreeSet::new();
        own_ids.extend(sites.iter().map(|e| e.def_id.as_str()));
        let planned = sites
            .iter()
            .filter(|e| frame.definition(e).is_some_and(|d| d.age == view.age))
            .count();
        let army_defs: Vec<_> = frame
            .army
            .iter()
            .filter_map(|e| frame.definition(e))
            .collect();
        let contacts: Vec<_> = memory
            .contacts()
            .filter_map(|s| frame.enemy_definition(&s.entity))
            .collect();
        let unique_units = nation
            .iter()
            .flat_map(|n| n.unique_units.iter().map(String::as_str))
            .collect();
        let unique_buildings = nation
            .iter()
            .flat_map(|n| n.unique_buildings.iter().map(String::as_str))
            .collect();
        let unique_unit = nation.map(|n| n.civilization.unique_unit_id.as_str());
        let base_definitions = frame
            .enemy_defs
            .iter()
            .map(|(id, def)| (id.as_str(), def))
            .collect();
        let fort = memory.campaign_contacts().find(|mark| {
            frame.enemy_definition(&mark.entity).is_some_and(|d| {
                d.kind == EntityKind::Building
                    && (has_tag(d, "wall") || d.combat.is_some() && mark.entity.max_hp >= 1000)
            })
        });
        let fortified = fort.is_some();
        let enemy_siege = memory.campaign_contacts().any(|s| {
            frame
                .enemy_definition(&s.entity)
                .is_some_and(|d| has_tag(d, "siege"))
        });
        let artillery = frame.profile.is_some_and(|p| {
            p.preferred_unit_tags.iter().any(|tag| tag == "siege")
                && rank >= super::age_rank(p.power_spike_age)
        }) && army >= 2
            && threat.is_none();
        let siege_goal = if rank >= 2
            && rules.micro_depth > 0
            && (fortified
                || enemy_siege
                || artillery
                || army >= 6
                || production.age_duration(view.tick) >= SIM_TPS * 60
                    && army >= rules.attack_size as usize)
        {
            (2 + army as i32 / 10).min(5)
        } else {
            0
        };
        let funds = budget.funds().clone();
        let ranking = rank_military(&MilitaryRankInput {
            rules,
            age: view.age,
            population_cap: view.population_cap,
            funds: &funds,
            profile: frame.profile,
            fallback_tags: &fallback_tags,
            posture,
            siege_goal,
            fortified,
            enemy_siege,
            crisis: false,
            worker_count: workers,
            has_logger: frame
                .workers
                .iter()
                .any(|w| harvest.job(w.id) == Some(ResourceType::Wood)),
            army: &army_defs,
            contacts: &contacts,
            buildings,
            own_def_ids: &own_ids,
            definitions,
            base_definitions: &base_definitions,
            disabled,
            unique_unit,
            unique_units: &unique_units,
            unique_buildings: &unique_buildings,
            ally_arms: super::ally_arms(view),
        });
        let best = ranking
            .producers
            .iter()
            .find(|p| own_ids.contains(p.definition.id.as_str()));
        let available_yards = || {
            ranking.producers.iter().filter(|p| {
                !own_ids.contains(p.definition.id.as_str())
                    && (!has_tag(p.definition, "castle")
                        || p.definition
                            .cost
                            .as_ref()
                            .is_some_and(|c| budget.can_afford(c)))
            })
        };
        let missing = available_yards()
            .find(|p| !age_ready && p.definition.age == view.age)
            .or_else(|| available_yards().next());
        let can_invest = rules.micro_depth > 0 && !assault;
        let paid_screen = army >= rules.attack_size as usize
            || threat.is_none() && workers >= if treaty { 18 } else { 24 };
        let needs_yard = can_invest
            && rank == 1
            && !age_ready
            && paid_screen
            && workers >= age_workers
            && age.is_some_and(|a| planned < a.required_previous_age_buildings as usize);
        let prerequisite_yards = || {
            ranking.producers.iter().map(|p| p.definition).filter(|d| {
                needs_yard && d.age == view.age && d.cost.is_some() && !has_tag(d, "age_landmark")
            })
        };
        let prerequisite = prerequisite_yards()
            .find(|d| !own_ids.contains(d.id.as_str()))
            .or_else(|| prerequisite_yards().next())
            .and_then(|d| definitions.get(d.id.as_str()).copied());
        let age_site = industry::screening_yard(frame, budget, options, &ranking.producers, treaty)
            .or_else(|| {
                ranking
                    .preferred_yard
                    .filter(|_| !assault)
                    .and_then(|d| definitions.get(d.id.as_str()).copied())
            })
            .or(prerequisite);
        let defer_yard = dark
            && banking
            && army >= army_goal
            && age.is_some_and(|a| !budget.can_afford(&a.advance_cost));
        let first_producer = if best.is_none() && !defer_yard {
            missing.and_then(|p| definitions.get(p.definition.id.as_str()).copied())
        } else {
            None
        };
        let yard = missing
            .filter(|p| {
                !defer_yard
                    && workers >= barracks_workers
                    && (best.is_none_or(|b| p.value > b.value + 5)
                        || !age_ready && p.definition.age == view.age)
            })
            .and_then(|p| definitions.get(p.definition.id.as_str()).copied());
        let yard = yard.or_else(|| {
            if age.is_none()
                || age_ready
                || dark
                || workers < age_workers
                || age.is_none_or(|a| planned >= a.required_previous_age_buildings as usize)
            {
                return None;
            }
            ranking
                .producers
                .iter()
                .map(|p| p.definition)
                .find(|d| d.age == view.age && !has_tag(d, "castle"))
                .and_then(|d| definitions.get(d.id.as_str()).copied())
        });
        let research = production.research_forecast(
            frame,
            budget,
            options,
            &ranking.unit_scores,
            harvest,
            threat.is_none(),
        );
        let counter_yard = yard.is_some_and(|d| {
            trained_units(d, view.age, unique_unit, disabled, definitions)
                .iter()
                .any(|u| ranking.counter_units.contains(u.id.as_str()))
        }) && !ranking.producers.iter().any(|p| {
            own_ids.contains(p.definition.id.as_str())
                && trained_units(p.definition, view.age, unique_unit, disabled, definitions)
                    .iter()
                    .any(|u| ranking.counter_units.contains(u.id.as_str()))
        });
        let smith = research.smith.filter(|_| {
            rules.micro_depth > 0
                && rank > 0
                && best.is_some()
                && (army >= 2 || workers >= age_workers)
                && !counter_yard
                && (yard.is_none_or(|d| own_ids.contains(d.id.as_str()))
                    || sites
                        .iter()
                        .any(|e| frame.definition(e).is_some_and(|d| d.age == view.age)))
        });
        let yard = smith.or(yard);
        let extra_yard = (yard.is_none() || super::market_exchange::forming_wave(frame))
            .then(|| industry::extra_producer(frame, budget, &ranking.producers, options))
            .flatten();
        let workshop = ranking
            .producers
            .iter()
            .map(|p| p.definition)
            .find(|d| {
                siege_goal > 0
                    && has_tag(d, "siege_production")
                    && trained_units(d, view.age, unique_unit, disabled, definitions)
                        .iter()
                        .any(|u| has_tag(u, "siege"))
            })
            .and_then(|d| definitions.get(d.id.as_str()).copied());
        let siege_yard = workshop.filter(|d| {
            !own_ids.contains(d.id.as_str())
                && (!super::market_exchange::forming_wave(frame) || fortified && army >= 5)
        });
        let siege_reserve = workshop
            .filter(|_| {
                army >= 5
                    && !frame
                        .army
                        .iter()
                        .any(|e| super::breaks_buildings(frame.definition(e)))
                    && !production.has_breacher(frame)
            })
            .and_then(|d| {
                if !own_ids.contains(d.id.as_str()) {
                    return d.cost.as_ref();
                }
                trained_units(d, view.age, unique_unit, disabled, definitions)
                    .into_iter()
                    .filter(|u| super::breaks_buildings(Some(u)))
                    .filter_map(|u| u.cost.as_ref())
                    .min_by_key(|c| resource_parts(c).into_iter().sum::<i64>())
            });
        let yard = siege_yard.or(extra_yard).or(yard);
        let desired = ranking.producers.first().and_then(|producer| {
            trained_units(
                producer.definition,
                view.age,
                unique_unit,
                disabled,
                definitions,
            )
            .into_iter()
            .filter_map(|unit| Some((unit, *ranking.unit_scores.get(unit.id.as_str())?)))
            .min_by_key(|(_, score)| std::cmp::Reverse(*score))
            .map(|(unit, _)| unit)
        });
        let civic = threat
            .is_none()
            .then(|| {
                civic::project(
                    frame,
                    budget,
                    options,
                    posture,
                    &own_ids,
                    director.observed_victory_clock,
                )
            })
            .flatten();
        let team_wonder = civic.filter(|def| has_tag(def, "wonder"));
        let sacred_objective = sacred_objective.filter(|_| {
            threat.is_none()
                && !recent_recall
                && matches!(view.age, AgeId::Castle | AgeId::Imperial)
                && civic::observed_sacred_target(frame)
        });
        let first_monastery = sacred_objective
            .filter(|(tick, _)| team_wonder.is_none() && view.tick >= *tick)
            .and_then(|_| civic::first_monastery(frame, budget, options, &own_ids));
        let civic = first_monastery.or(civic);
        let worker_cost = (workers < worker_goal as usize)
            .then(|| {
                frame
                    .workers
                    .first()
                    .and_then(|e| frame.definition(e)?.cost.as_ref())
            })
            .flatten();
        let cost = |definition: Option<&'a EntityDef>| definition.and_then(|d| d.cost.as_ref());
        let castle = buildings.iter().copied().find(|d| {
            rules.micro_depth > 0 && has_tag(d, "castle") && !own_ids.contains(d.id.as_str())
        });
        let signature = nation
            .and_then(|n| n.civilization.unique_building_id.as_deref())
            .and_then(|id| {
                buildings
                    .iter()
                    .copied()
                    .find(|d| can_invest && d.id == id && !own_ids.contains(id))
            });
        let fort_bill = castle.filter(|d| {
            can_invest
                && workers >= 10
                && d.cost.as_ref().is_some_and(|c| {
                    budget.funds().stone >= c.stone || has_income(frame, ResourceType::Stone)
                })
        });
        let age_bill = age.filter(|a| {
            can_invest
                && rank > 0
                && !advancing
                && (age_ready
                    || prerequisite.is_some()
                    || planned >= a.required_previous_age_buildings as usize)
                && workers >= age_workers
                && paid_screen
                && RESOURCE_ORDER
                    .iter()
                    .zip(resource_parts(budget.funds()))
                    .zip(resource_parts(&a.advance_cost))
                    .all(|((&kind, stock), bill)| stock >= bill || has_income(frame, kind))
        });
        let screen = rank >= 1
            && frame.profile.is_some_and(|p| {
                p.fortify_bias >= 70 && rank <= super::age_rank(p.power_spike_age)
            })
            && workers >= 7
            && !sites.iter().any(|e| {
                frame.definition(e).is_some_and(|d| {
                    has_tag(d, "defense") && d.combat.is_some() && !center(Some(d))
                })
            });
        let frontier = castle
            .filter(|d| d.cost.as_ref().is_some_and(|c| budget.can_afford(c)))
            .or_else(|| {
                buildings
                    .iter()
                    .copied()
                    .filter(|d| {
                        (threat.is_some()
                            || screen
                            || rank >= 1 && !age_ready && workers >= worker_goal as usize)
                            && has_tag(d, "defense")
                            && d.combat.is_some()
                            && !own_ids.contains(d.id.as_str())
                    })
                    .min_by_key(|d| std::cmp::Reverse(super::age_rank(d.age)))
            });
        let mut demand = resource_priorities(
            view.age,
            workers,
            budget.funds(),
            &opening_weights,
            frame.profile.map(|p| &p.eco_priority_weights),
            &mut [
                goal(worker_cost, 2, 80),
                SpendingGoal {
                    investment: age_bill.is_some(),
                    ..goal(
                        age.filter(|_| !advancing).map(|a| &a.advance_cost),
                        1,
                        if age_bill.is_some() {
                            135
                        } else if banking {
                            110
                        } else if posture == Posture::Boom {
                            95
                        } else if age_ready {
                            68
                        } else {
                            38
                        },
                    )
                },
                goal(
                    cost(age_site.or(yard)),
                    1,
                    if age_site.is_some() {
                        128
                    } else if posture == Posture::Defend {
                        105
                    } else {
                        70
                    },
                ),
                goal(
                    cost(desired.filter(|_| army < army_goal)),
                    if matches!(posture, Posture::Defend | Posture::Raid) {
                        4
                    } else {
                        2
                    },
                    82,
                ),
                SpendingGoal {
                    investment: fort_bill.is_some(),
                    ..goal(
                        cost(fort_bill.or(frontier).or(castle)),
                        1,
                        if fort_bill.is_some() {
                            132
                        } else if threat.is_some() {
                            92
                        } else {
                            45
                        },
                    )
                },
                SpendingGoal {
                    investment: signature.is_some()
                        || team_wonder.is_some()
                        || first_monastery.is_some(),
                    ..goal(
                        cost(civic.or(signature)),
                        1,
                        if team_wonder.is_some() || first_monastery.is_some() {
                            140
                        } else if posture == Posture::Sacred {
                            83
                        } else {
                            40
                        },
                    )
                },
                goal(research.tech_cost.as_ref(), 1, 52),
                goal(siege_reserve, 1, if fortified { 102 } else { 72 }),
            ],
        );
        if operation.intent.goal == StrategicIntentGoal::SecureGold
            && operation.site.is_some()
            && view.resources.gold < 120
        {
            let shortfall = 120 - view.resources.gold;
            demand.weights.gold += (shortfall + 3) / 4;
        }
        let branch = opening_branch
            .or_else(|| choose_branch(frame, posture, age, &demand.weights, disabled));
        budget.protect(super::resource_priorities::Investment::new(
            team_wonder
                .or(first_monastery)
                .or(fort_bill)
                .or(prerequisite.and(age_site)),
            first_monastery.is_some(),
            age_bill,
            view.resolved_defs.values(),
        ));
        Self {
            posture,
            age,
            age_ready,
            age_workers,
            branch,
            threat,
            worker_goal: worker_goal as usize,
            army_goal,
            siege_goal: siege_goal as usize,
            siege_reserve,
            yard,
            first_producer,
            age_site,
            civic,
            first_monastery,
            monk_goal: sacred_objective.map(|(_, count)| count),
            fort: fort.map(|s| &s.entity),
            frontier_defense: frontier,
            signature_lab: research.signature_lab,
            counter_units: ranking
                .counter_units
                .into_iter()
                .map(str::to_owned)
                .collect(),
            vulnerable_units: ranking
                .vulnerable_units
                .into_iter()
                .map(str::to_owned)
                .collect(),
            military_scores: ranking
                .unit_scores
                .into_iter()
                .map(|(id, score)| (id.to_owned(), score))
                .collect(),
            demand,
        }
    }
}

pub(super) fn center(definition: Option<&EntityDef>) -> bool {
    definition
        .and_then(|d| d.production.as_ref())
        .is_some_and(|p| p.can_advance_age)
}

fn goal(cost: Option<&ResourceBundle>, copies: i32, priority: i32) -> SpendingGoal<'_> {
    SpendingGoal {
        cost,
        copies,
        priority,
        investment: false,
    }
}

fn preferences(
    strategy: Option<Strategy>,
) -> (usize, i32, ResourceBundle, &'static [&'static str]) {
    let (yard, workers, food, wood, gold, tags): (_, _, _, _, _, &[_]) = match strategy {
        None => (4, 8, 64, 28, 8, &[]),
        Some(Strategy::FeudalScoutRush) => (3, 7, 73, 24, 3, &["light_cavalry", "cavalry"]),
        Some(Strategy::ArcherPush) => (4, 8, 62, 28, 10, &["archer", "ranged"]),
        Some(Strategy::FastCastleKnights) => (5, 7, 70, 25, 5, &["heavy_cavalry", "cavalry"]),
        Some(Strategy::BoomEco) => (6, 10, 62, 32, 6, &["camel", "siege"]),
    };
    (
        yard,
        workers,
        ResourceBundle {
            food,
            wood,
            gold,
            stone: 0,
        },
        tags,
    )
}
