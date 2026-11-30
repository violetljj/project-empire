use crate::ai::{
    KnownHarvestJobs, OrderBudget, TacticalFrame, age_rank,
    battlefield::{distance_sq, square},
    harvest_scores::{resource_index, resource_key},
    has_tag,
    opening_plan::{OpeningCatalog, center},
    resource_priorities::{ceil_quotient, resource_parts},
};
use crate::engine::{VisibleEntityView as Unit, round_content_value};
use empire_contracts::generated::{
    AgeDef, EntityActionState as Action, EntityDef, ResourceType, SIM_TPS, SimCommand,
    StatModifier, StatModifierOp, TechDef, WeaponDef,
};
use std::{cmp::Reverse, collections::BTreeMap};

#[derive(Default)]
pub(super) struct OpeningResearch {
    active: BTreeMap<u32, ResearchOrder>,
}

struct ResearchOrder {
    id: String,
    exclusive_group: Option<String>,
    end: u32,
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

    pub fn start(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        hosts: &[&Unit],
        catalog: &OpeningCatalog<'_>,
        advance: Option<&AgeDef>,
        harvest: &dyn KnownHarvestJobs,
    ) {
        if frame.rules.micro_depth == 0 || !budget.can_issue_order() || catalog.techs.is_empty() {
            return;
        }
        let worker_food = frame
            .workers
            .first()
            .and_then(|e| frame.definition(e)?.cost.as_ref())
            .map_or(0, |c| c.food);
        let labs = || {
            hosts.iter().copied().filter_map(|unit| {
                let def = frame.definition(unit)?;
                (center(Some(def)) && !catalog.disabled.contains(def.id.as_str()))
                    .then_some((unit, def))
            })
        };
        if labs().next().is_none() {
            return;
        }
        let evidence = Evidence::observe(frame, harvest);
        let max_starts = (frame.rules.burst / 3).clamp(1, 3);
        for _ in 0..max_starts {
            let pending_allowance = (frame.army.len() / 8).max(1);
            let surplus = budget.funds().wood >= 350 && budget.funds().food >= 4 * worker_food;
            if self.active.len() >= pending_allowance && !surplus {
                break;
            }
            let choice = labs()
                .filter(|(host, _)| budget.available(host.id))
                .flat_map(|(host, def)| {
                    catalog
                        .techs
                        .iter()
                        .copied()
                        .filter(move |tech| {
                            tech.researched_at_ids.contains(&def.id)
                                || def
                                    .production
                                    .as_ref()
                                    .is_some_and(|p| p.researchable_ids.contains(&tech.id))
                        })
                        .map(move |tech| (host, tech))
                })
                .filter(|(_, tech)| {
                    self.eligible(frame, catalog, tech) && budget.can_afford(&tech.cost)
                })
                .filter(|(_, tech)| {
                    advance.is_none_or(|age| evidence.keeps_age_timing(budget, age, tech))
                })
                .filter_map(|(host, tech)| {
                    let value = evidence.worker_protection(frame, tech);
                    if value <= 0 {
                        return None;
                    }
                    let horizon = i64::from(SIM_TPS)
                        * if evidence.opponents.is_empty() {
                            180
                        } else {
                            60
                        };
                    let price = resource_parts(&tech.cost).into_iter().sum::<i64>();
                    let score = round_ratio(
                        value * 100 * horizon,
                        (100 + price) * (horizon + i64::from(tech.research_ticks)),
                    );
                    Some((host, tech, score))
                })
                .max_by_key(|(host, tech, score)| {
                    (
                        *score,
                        Reverse(tech.research_ticks),
                        Reverse(tech.id.as_str()),
                        Reverse(host.id),
                    )
                });
            let Some((host, tech, _)) = choice else {
                break;
            };
            if !budget.issue(
                SimCommand::Research {
                    player_id: frame.view.player_id,
                    queued: None,
                    building_id: host.id,
                    tech_id: tech.id.clone(),
                },
                Some(&tech.cost),
            ) {
                break;
            }
            self.active.insert(
                host.id,
                ResearchOrder {
                    id: tech.id.clone(),
                    exclusive_group: tech.exclusive_group.clone(),
                    end: frame.view.tick + tech.research_ticks as u32,
                },
            );
        }
    }

    fn eligible(
        &self,
        frame: &TacticalFrame<'_>,
        catalog: &OpeningCatalog<'_>,
        tech: &TechDef,
    ) -> bool {
        let completed = &frame.view.researched_tech_ids;
        !completed.contains(&tech.id)
            && tech
                .requires_tech_ids
                .iter()
                .all(|id| completed.contains(id))
            && !self.active.values().any(|o| {
                o.id == tech.id
                    || tech.exclusive_group.is_some() && o.exclusive_group == tech.exclusive_group
            })
            && tech.exclusive_group.as_ref().is_none_or(|group| {
                !catalog
                    .techs
                    .iter()
                    .any(|t| t.exclusive_group.as_ref() == Some(group) && completed.contains(&t.id))
            })
    }
}

#[derive(Default)]
struct Evidence<'a> {
    workers: BTreeMap<&'a str, (&'a EntityDef, i64)>,
    opponents: Vec<&'a WeaponDef>,
    town_under_fire: bool,
    income_milli: [i64; 4],
}

impl<'a> Evidence<'a> {
    fn observe(frame: &'a TacticalFrame<'_>, harvest: &dyn KnownHarvestJobs) -> Self {
        let mut evidence = Self::default();
        for enemy in frame.enemies.items() {
            let weapon = frame
                .enemy_definition(enemy)
                .filter(|d| d.gatherer.is_none())
                .and_then(|d| d.combat.as_ref()?.weapons.first());
            if let Some(weapon) = weapon {
                evidence.opponents.push(weapon);
                evidence.town_under_fire |= frame.home.is_some_and(|home| {
                    distance_sq(home, enemy) <= square(weapon.max_range_milli + 9000)
                });
            }
        }
        for unit in frame.own.items() {
            let Some(def) = frame.definition(unit) else {
                continue;
            };
            let Some(gather) = &def.gatherer else {
                continue;
            };
            if unit.is_complete {
                evidence.workers.entry(&def.id).or_insert((def, 0)).1 += 100;
            }
            if !matches!(unit.action, Action::Gathering | Action::Returning) {
                continue;
            }
            let job = harvest
                .job(unit.id)
                .or_else(|| has_tag(def, "ship").then_some(ResourceType::Food))
                .or_else(|| {
                    if unit.action != Action::Gathering {
                        return None;
                    }
                    frame
                        .resources
                        .reports()
                        .chain(frame.own.items().iter().copied())
                        .filter_map(|node| {
                            let dist = distance_sq(unit, node);
                            let res = frame.definition(node)?.resource_node.as_ref()?;
                            (dist <= square(1800) && node.resource_remaining.unwrap_or(0) > 0)
                                .then_some((dist, node.id, res.resource_type))
                        })
                        .min_by_key(|&(dist, id, _)| (dist, id))
                        .map(|(_, _, kind)| kind)
                });
            if let Some(job) = job {
                evidence.income_milli[resource_index(job)] += i64::from(
                    gather
                        .gather_per_tick_milli
                        .get(resource_key(job))
                        .copied()
                        .unwrap_or(0),
                );
            }
        }
        evidence.income_milli = evidence.income_milli.map(|income| income * 3 / 4);
        evidence
    }

    fn keeps_age_timing(&self, budget: &OrderBudget<'_>, age: &AgeDef, tech: &TechDef) -> bool {
        let (mut current, mut after) = (0, i64::from(tech.research_ticks));
        for (((charge, stock), price), income) in resource_parts(&age.advance_cost)
            .into_iter()
            .zip(resource_parts(budget.funds()))
            .zip(resource_parts(&tech.cost))
            .zip(self.income_milli)
        {
            if charge == 0 {
                continue;
            }
            let short = (charge - stock).max(0) * 1000;
            let paid_short = (charge + price - stock).max(0) * 1000;
            if income == 0 {
                if paid_short > short {
                    return false;
                }
                continue;
            }
            current = current.max(ceil_quotient(short, income));
            after = after.max(ceil_quotient(paid_short, income));
        }
        after <= current
    }

    // In the Dark Age the town center values protection against observed enemies,
    // discounting health that a peaceful harvesting crew is unlikely to use.
    fn worker_protection(&self, frame: &TacticalFrame<'_>, tech: &TechDef) -> i64 {
        let age = age_rank(frame.view.age);
        let divisor = if self.town_under_fire {
            1
        } else if self.opponents.is_empty() {
            16
        } else {
            6
        };
        tech.modifiers
            .iter()
            .filter(|m| {
                m.condition.as_ref().is_none_or(|c| {
                    c.min_age.is_none_or(|min| age_rank(min) <= age)
                        && c.max_age.is_none_or(|max| age <= age_rank(max))
                        && c.requires_tech.as_ref().is_none_or(|id| {
                            id == &tech.id || frame.view.researched_tech_ids.contains(id)
                        })
                })
            })
            .map(|m| {
                self.workers
                    .values()
                    .filter(|(def, _)| matches_modifier(def, m))
                    .map(|(def, weight)| self.health_gain(def, m) * (weight / divisor))
                    .sum::<i64>()
            })
            .sum()
    }

    fn health_gain(&self, def: &EntityDef, modifier: &StatModifier) -> i64 {
        let Some(health) = &def.health else {
            return 0;
        };
        let class = modifier.stat.strip_prefix("health.armorByClass.");
        let (before, floor) = if let Some(class) = class {
            (
                i64::from(health.armor_by_class.get(class).copied().unwrap_or(0)),
                6,
            )
        } else if modifier.stat == "health.maxHp" {
            (i64::from(health.max_hp), 1)
        } else {
            return 0;
        };
        let scale = 10_000;
        let Some(amount) = round_content_value(modifier.value.to_bits(), scale).map(i64::from)
        else {
            return 0;
        };
        let fixed = match modifier.op {
            StatModifierOp::Add => before * i64::from(scale) + amount,
            StatModifierOp::Mul => before * amount,
            StatModifierOp::Set => amount,
        };
        let gain = round_ratio(fixed, i64::from(scale)) - before;
        let baseline = round_ratio(100 * gain, before.max(floor));
        let Some(class) = class.filter(|_| gain > 0 && !self.opponents.is_empty()) else {
            return baseline;
        };
        let useful: i64 = self
            .opponents
            .iter()
            .map(|weapon| {
                let damage = i64::from(weapon.damage_by_class.get(class).copied().unwrap_or(0));
                gain.min((damage - before).max(0))
            })
            .sum();
        baseline * (25 + 125 * useful / (self.opponents.len() as i64 * gain)) / 100
    }
}

fn matches_modifier(def: &EntityDef, modifier: &StatModifier) -> bool {
    let target = &modifier.target;
    target
        .def_ids
        .as_ref()
        .is_none_or(|ids| ids.is_empty() || ids.contains(&def.id))
        && target
            .tags
            .as_ref()
            .is_none_or(|tags| tags.iter().all(|tag| has_tag(def, tag)))
        && target
            .not_tags
            .as_ref()
            .is_none_or(|tags| tags.iter().all(|tag| !has_tag(def, tag)))
}

fn round_ratio(numerator: i64, denominator: i64) -> i64 {
    (numerator + denominator / 2).div_euclid(denominator)
}
