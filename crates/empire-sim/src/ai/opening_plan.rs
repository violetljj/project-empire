use super::{
    NationRules, Opening, OrderBudget, Posture, PostureDirector, ScoutMemory, SpendingGoal,
    StrategicOperation, TacticalFrame, accelerated_opening, assault_size, choose_branch, has_tag,
    home_incursion, resource_priorities,
};
use crate::ai::military::{MilitaryRankInput, rank_military, trained_units};
use crate::engine::VisibleEntityView as Unit;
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
}

pub(super) struct OpeningForecast<'a, 'operation> {
    pub age: Option<&'a AgeDef>,
    pub advancing: bool,
    pub operation: &'operation StrategicOperation,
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
    pub yard: Option<&'a EntityDef>,
    pub first_producer: Option<&'a EntityDef>,
    pub age_site: Option<&'a EntityDef>,
    pub civic: Option<&'a EntityDef>,
    pub military_scores: BTreeMap<String, i64>,
    pub demand: super::GatherDemand,
}

impl<'a> OpeningPlan<'a> {
    pub fn from_observations(
        frame: &TacticalFrame<'a>,
        memory: &ScoutMemory,
        budget: &OrderBudget<'_>,
        director: &mut PostureDirector,
        options: &OpeningCatalog<'a>,
        forecast: OpeningForecast<'a, '_>,
    ) -> Self {
        let OpeningForecast {
            age,
            advancing,
            operation,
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
        let (barracks_workers, charter_workers, opening_weights, favorite) = preferences(preferred);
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
        let completed = sites
            .iter()
            .filter(|e| e.is_complete && frame.definition(e).is_some_and(|d| d.age == view.age))
            .count();
        let age_ready = age.is_none_or(|a| completed >= a.required_previous_age_buildings as usize);
        let dark = view.age == AgeId::Dark;
        let has_two_centers = sites
            .iter()
            .filter(|e| e.is_complete && center(frame.definition(e)))
            .take(2)
            .count()
            == 2;
        let mut worker_goal = (if dark && age.is_some() {
            rules
                .target_workers
                .min(6.max(charter_workers + (rules.target_workers - 24) / 2))
        } else {
            rules.target_workers + if view.age == AgeId::Feudal { 0 } else { 8 }
        }) + if has_two_centers { 6 } else { 0 };
        if treaty {
            worker_goal += if rules.micro_depth > 0 { 10 } else { 4 }
        }
        let opening_branch = if rules.micro_depth > 0 && threat.is_none() {
            choose_branch(frame, posture, age, &opening_weights, disabled)
        } else {
            None
        };
        let grant = age
            .and_then(|a| {
                a.branches
                    .iter()
                    .find(|b| Some(b.id.as_str()) == opening_branch)
            })
            .map_or(0, |b| {
                b.grant_units
                    .iter()
                    .filter(|g| {
                        let id = if disabled.contains(g.def_id.as_str()) {
                            b.fallback_unit_def_id.as_deref().unwrap_or("")
                        } else {
                            &g.def_id
                        };
                        definitions.get(id).is_some_and(|d| d.gatherer.is_some())
                    })
                    .map(|u| u.count)
                    .sum()
            });
        let age_workers = worker_goal.min(match view.age {
            AgeId::Dark => 6.max(charter_workers - grant),
            AgeId::Feudal => (rules.target_workers * 2 / 3).max(12),
            AgeId::Castle | AgeId::Imperial => rules.target_workers,
        }) as usize;
        let army = frame.army.len();
        let workers = frame.workers.len();
        let mut army_goal = (if view.age == AgeId::Dark {
            2.max(rules.attack_size)
                + 1
                + match posture {
                    Posture::Defend => 4,
                    Posture::Raid => 3,
                    _ => 0,
                }
        } else if view.age == AgeId::Imperial {
            rules.target_workers * 2
        } else {
            assault_size(view.age, frame.profile)
                + match posture {
                    Posture::Defend => 8,
                    Posture::Raid => 5,
                    _ => 3,
                }
        }) as usize;
        let rapid = accelerated_opening(
            view.tick as i32,
            view.starting_resources_mode,
            view.starting_age,
            view.age,
            &view.resources,
        );
        if advancing && rules.micro_depth > 0 {
            worker_goal = worker_goal.max(rules.target_workers);
        }
        if rapid {
            army_goal = army_goal.max((view.population_cap - workers as i32).max(0) as usize);
        }
        let assault = threat.is_some_and(|e| {
            frame
                .enemies
                .items()
                .iter()
                .filter(|f| {
                    frame
                        .definition(f)
                        .is_some_and(|d| d.combat.is_some() && d.gatherer.is_none())
                        && super::battlefield::distance_sq(e, f) < super::battlefield::square(8000)
                })
                .count()
                >= 3.max(army + 2)
        });
        let transition = rules.micro_depth > 0 && age.is_some() && age_ready && !advancing;
        if dark && transition && workers >= age_workers {
            let landmark = rules.micro_depth >= 2
                && age.is_some_and(|a| a.branches.iter().any(|b| b.landmark_building_id.is_some()));
            worker_goal = (age_workers + usize::from(landmark)) as i32;
        }
        let banking = transition && !assault && !rapid && (dark || workers >= age_workers);
        if dark && banking {
            let rush = matches!(
                preferred,
                Some(Strategy::FeudalScoutRush | Strategy::ArcherPush)
            );
            let exposed = rush
                && memory.contacts().any(|s| {
                    !s.vacated
                        && view.tick - s.last_seen_tick < 300
                        && frame
                            .definition(&s.entity)
                            .is_some_and(|d| d.gatherer.is_some())
                        && frame.safe_leg(
                            &super::scout_memory::position(&s.entity),
                            &super::scout_memory::position(&s.entity),
                        )
                });
            army_goal = if exposed { 2 } else { army };
        }
        let mut own_ids = BTreeSet::new();
        own_ids.extend(sites.iter().map(|e| e.def_id.as_str()));
        let planned = sites
            .iter()
            .filter(|e| frame.definition(e).is_some_and(|d| d.age == view.age))
            .count();
        let age_site = age
            .filter(|age| !dark && planned < age.required_previous_age_buildings as usize)
            .and_then(|_| {
                buildings
                    .iter()
                    .copied()
                    .filter(|d| {
                        d.age == view.age
                            && !own_ids.contains(d.id.as_str())
                            && (d.production.is_some()
                                || has_tag(d, "tech")
                                || has_tag(d, "market"))
                    })
                    .min_by_key(|d| {
                        let cost = d
                            .cost
                            .as_ref()
                            .map_or([0; 4], super::resource_priorities::resource_parts);
                        (
                            !has_tag(d, "siege_production"),
                            cost[2] + cost[3],
                            cost[0] + cost[1],
                            d.id.as_str(),
                        )
                    })
            });
        let army_defs: Vec<_> = frame
            .army
            .iter()
            .filter_map(|e| frame.definition(e))
            .collect();
        let contacts: Vec<_> = memory
            .contacts()
            .filter(|s| !s.vacated)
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
        let fortified = !dark
            && memory.contacts().any(|mark| {
                !mark.vacated
                    && frame.enemy_definition(&mark.entity).is_some_and(|d| {
                        d.kind == EntityKind::Building && super::primary_weapon(d).is_some()
                    })
            });
        let siege_goal = if view.age == AgeId::Imperial {
            4
        } else if view.age == AgeId::Castle {
            2
        } else {
            0
        };
        let ranking = rank_military(&MilitaryRankInput {
            rules,
            age: view.age,
            population_cap: view.population_cap,
            funds: budget.funds(),
            profile: frame.profile,
            fallback_tags: &fallback_tags,
            posture,
            siege_goal,
            fortified,
            enemy_siege: false,
            crisis: false,
            worker_count: workers,
            has_logger: false,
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
        let missing = ranking
            .producers
            .iter()
            .find(|p| !own_ids.contains(p.definition.id.as_str()));
        let defer_yard = dark
            && banking
            && army >= army_goal
            && age.is_some_and(|a| !budget.can_afford(&a.advance_cost));
        let first_producer = if best.is_none() && !defer_yard {
            missing.and_then(|p| definitions.get(p.definition.id.as_str()).copied())
        } else {
            None
        };
        let siege_yard = (siege_goal > 0 && fortified && workers >= barracks_workers)
            .then(|| {
                buildings
                    .iter()
                    .copied()
                    .find(|d| has_tag(d, "siege_production"))
            })
            .flatten()
            .filter(|d| !own_ids.contains(d.id.as_str()));
        let yard = siege_yard.or_else(|| {
            missing
                .filter(|p| {
                    !defer_yard
                        && workers >= barracks_workers
                        && (best.is_none_or(|b| p.value > b.value + 5)
                            || !age_ready && p.definition.age == view.age)
                })
                .and_then(|p| definitions.get(p.definition.id.as_str()).copied())
        });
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
        let civic = if threat.is_some() || workers == 0 {
            None
        } else {
            nation
                .and_then(|n| n.civilization.unique_building_id.as_deref())
                .and_then(|id| {
                    buildings.iter().copied().find(|d| {
                        d.id == id
                            && !own_ids.contains(id)
                            && d.cost.as_ref().is_some_and(|cost| budget.can_afford(cost))
                    })
                })
        };
        let worker_cost = (workers < worker_goal as usize)
            .then(|| {
                frame
                    .workers
                    .first()
                    .and_then(|e| frame.definition(e)?.cost.as_ref())
            })
            .flatten();
        let cost = |definition: Option<&'a EntityDef>| definition.and_then(|d| d.cost.as_ref());
        let mut demand = resource_priorities(
            view.age,
            workers,
            budget.funds(),
            &opening_weights,
            frame.profile.map(|p| &p.eco_priority_weights),
            &mut [
                goal(worker_cost, 2, 80),
                goal(
                    age.filter(|_| !advancing).map(|a| &a.advance_cost),
                    1,
                    if banking {
                        110
                    } else if posture == Posture::Boom {
                        95
                    } else if age_ready {
                        68
                    } else {
                        38
                    },
                ),
                goal(
                    cost(yard),
                    1,
                    if posture == Posture::Defend { 105 } else { 70 },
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
                goal(cost(civic), 1, 40),
                goal(cost(age_site), 1, 90),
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
            yard,
            first_producer,
            age_site,
            civic,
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
