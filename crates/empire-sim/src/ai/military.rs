#[path = "military_scores.rs"]
mod scoring;

use super::budget::can_afford;
use super::field_roles::FieldRoles;
use super::resource_priorities::resource_parts;
use super::{
    DifficultyRules, age_rank, ally_cover_bonus, breaks_buildings, has_tag, primary_weapon,
};
use empire_contracts::generated::{AgeId, CivAIProfile, EntityDef, EntityKind, ResourceBundle};
use scoring::{counter_battery, efficiency_bonus, hard_counter, matchups};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Deserialize, serde::Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Posture {
    Pressure,
    Boom,
    Defend,
    Raid,
    Siege,
    Sacred,
}

pub struct MilitaryRankInput<'a> {
    pub rules: DifficultyRules,
    pub age: AgeId,
    pub population_cap: i32,
    pub funds: &'a ResourceBundle,
    pub profile: Option<&'a CivAIProfile>,
    pub fallback_tags: &'a [String],
    pub posture: Posture,
    pub siege_goal: i32,
    pub fortified: bool,
    pub enemy_siege: bool,
    pub crisis: bool,
    pub worker_count: usize,
    pub has_logger: bool,
    pub army: &'a [&'a EntityDef],
    pub contacts: &'a [&'a EntityDef],
    pub buildings: &'a [&'a EntityDef],
    pub own_def_ids: &'a BTreeSet<&'a str>,
    pub definitions: &'a BTreeMap<&'a str, &'a EntityDef>,
    pub base_definitions: &'a BTreeMap<&'a str, &'a EntityDef>,
    pub disabled: &'a BTreeSet<&'a str>,
    pub unique_unit: Option<&'a str>,
    pub unique_units: &'a BTreeSet<&'a str>,
    pub unique_buildings: &'a BTreeSet<&'a str>,
    pub ally_arms: Option<[i32; 4]>,
}

#[derive(Debug)]
pub struct RankedProducer<'a> {
    pub definition: &'a EntityDef,
    pub value: i64,
}

#[derive(Debug, Default)]
pub struct MilitaryRanking<'a> {
    pub producers: Vec<RankedProducer<'a>>,
    pub unit_scores: BTreeMap<&'a str, i64>,
    pub counter_units: BTreeSet<&'a str>,
    pub vulnerable_units: BTreeSet<&'a str>,
    pub preferred_yard: Option<&'a EntityDef>,
    unit_order: Vec<&'a str>,
}

impl<'a> MilitaryRanking<'a> {
    pub fn ordered_scores(&self) -> impl Iterator<Item = (&'a str, i64)> + '_ {
        self.unit_order.iter().map(|&id| (id, self.unit_scores[id]))
    }
}

pub fn trained_units<'a>(
    building: &EntityDef,
    age: AgeId,
    unique_unit: Option<&str>,
    disabled: &BTreeSet<&str>,
    definitions: &BTreeMap<&str, &'a EntityDef>,
) -> Vec<&'a EntityDef> {
    if disabled.contains(building.id.as_str()) {
        return Vec::new();
    }
    let roster = building
        .production
        .as_ref()
        .map_or(&[][..], |p| p.trainable_ids.as_slice());
    let unique = unique_unit.filter(|id| !id.is_empty() && has_tag(building, "castle"));
    let early = has_tag(building, "unique_building") && age_rank(age) >= age_rank(AgeId::Castle);
    let mut seen = BTreeSet::new();
    roster
        .iter()
        .map(String::as_str)
        .chain(unique)
        .filter(|id| !disabled.contains(id) && seen.insert(*id))
        .filter_map(|id| {
            let unit = definitions.get(id).copied()?;
            let early = early && roster.iter().any(|entry| entry == id);
            (unit.kind == EntityKind::Unit
                && unit.cost.is_some()
                && (early || age_rank(unit.age) <= age_rank(age)))
            .then_some(unit)
        })
        .collect()
}

pub fn booming_worker_goal(
    rules: DifficultyRules,
    age: AgeId,
    population_cap: i32,
    opening_goal: i32,
) -> i32 {
    if rules.micro_depth == 0 || !matches!(age, AgeId::Castle | AgeId::Imperial) {
        return opening_goal;
    }
    let share = 34 + 2 * rules.micro_depth;
    opening_goal.max((i64::from(population_cap) * i64::from(share)).div_euclid(100) as i32)
}

pub fn rank_military<'a>(input: &MilitaryRankInput<'a>) -> MilitaryRanking<'a> {
    let rank = age_rank(input.age);
    let farmer_slots = booming_worker_goal(input.rules, input.age, input.population_cap, 0);
    let reserve_supply = input.posture != Posture::Defend
        && input.population_cap >= 100
        && input.worker_count >= 20
        && (input.worker_count as i32) < farmer_slots
        && (input.army.len() as i32) >= input.population_cap - farmer_slots;
    let siege_count = if reserve_supply {
        input
            .army
            .iter()
            .filter(|d| breaks_buildings(Some(d)))
            .count() as i32
    } else {
        0
    };
    let mut counts = BTreeMap::new();
    for &unit in input.army {
        *counts.entry(unit.id.as_str()).or_insert(0) += 1i64;
    }
    let enemies: Vec<_> = input
        .contacts
        .iter()
        .copied()
        .filter(|d| {
            d.health.is_some()
                && !has_tag(d, "ship")
                && ["military", "monk", "wall", "landmark"]
                    .iter()
                    .any(|tag| has_tag(d, tag))
        })
        .collect();
    let enemy_army: Vec<_> = enemies
        .iter()
        .copied()
        .filter(|d| d.kind == EntityKind::Unit)
        .collect();
    let mut enemy_types = BTreeMap::new();
    for &def in &enemies {
        enemy_types.entry(def.id.as_str()).or_insert((def, 0)).1 += 1;
    }
    let their_siege = enemy_army.iter().filter(|d| has_tag(d, "siege")).count();
    let own_counters = input.army.iter().filter(|d| counter_battery(d)).count();
    let main_tags = input
        .profile
        .map_or(input.fallback_tags, |p| &p.preferred_unit_tags);
    let bad_matchup = input.profile.is_some()
        && enemy_army.len() >= 2
        && enemy_army
            .iter()
            .filter(|d| hard_counter(d, main_tags))
            .count()
            * 2
            >= enemy_army.len();
    let roles = FieldRoles::new(input, &enemy_army);
    let mut result = MilitaryRanking::default();
    let roster = |d| {
        trained_units(
            d,
            input.age,
            input.unique_unit,
            input.disabled,
            input.definitions,
        )
    };
    for &producer in input.buildings {
        let mut best = None;
        for unit in roster(producer) {
            if let Some(&known) = result.unit_scores.get(unit.id.as_str()) {
                best = Some(best.map_or(known, |best: i64| best.max(known)));
                continue;
            }
            let Some(weapon) = primary_weapon(unit) else {
                continue;
            };
            let breaker = breaks_buildings(Some(unit));
            if unit.gatherer.is_some()
                || reserve_supply && !(breaker && siege_count < input.siege_goal)
                || weapon.self_destruct_on_hit == Some(true) && !input.fortified
                || age_rank(unit.age) > rank && enemy_army.is_empty()
            {
                continue;
            }
            let contact = matchups(
                unit,
                weapon,
                input.profile.is_some(),
                main_tags,
                bad_matchup,
                enemy_army.len() as i64,
                enemy_types.values().copied(),
            );
            let count = counts.get(unit.id.as_str()).copied().unwrap_or(0);
            let role = roles.score(unit, weapon, count);
            if contact.vulnerable {
                result.vulnerable_units.insert(&unit.id);
            }
            if contact.majority || contact.outranges_screen || role.counter && !contact.vulnerable {
                result.counter_units.insert(&unit.id);
            }
            let preference: i64 = main_tags
                .iter()
                .enumerate()
                .filter(|(_, tag)| has_tag(unit, tag))
                .map(|(i, _)| (24 - i as i64 * 5).max(5))
                .sum();
            let bias = if contact.vulnerable
                || input.profile.is_some() && input.posture == Posture::Defend
            {
                preference / 4
            } else {
                preference
            };
            let elite = if input.unique_units.contains(unit.id.as_str()) {
                24
            } else {
                0
            };
            let siege = if input.siege_goal != 0 && has_tag(unit, "siege") {
                if input.fortified && breaker { 28 } else { 14 }
            } else {
                0
            };
            let counter_weight = i64::from(input.rules.counter_weight);
            let specialist = if input.enemy_siege && has_tag(unit, "anti_siege")
                || input.fortified
                    && input.age == AgeId::Imperial
                    && has_tag(unit, "gunpowder")
                    && breaker
            {
                12 + 5 * counter_weight
            } else {
                0
            };
            let campaign_bonus = match input.posture {
                Posture::Raid if has_tag(unit, "cavalry") => 18,
                Posture::Defend if contact.majority => 20,
                Posture::Siege if weapon.self_destruct_on_hit == Some(true) && input.fortified => {
                    16
                }
                _ => 0,
            };
            let counter_priority = if contact.majority
                && input
                    .profile
                    .is_some_and(|p| p.counter_priority_tags.iter().any(|t| has_tag(unit, t)))
            {
                25
            } else {
                0
            };
            let avoid = if !contact.majority
                && input
                    .profile
                    .is_some_and(|p| p.avoid_unit_tags.iter().any(|t| has_tag(unit, t)))
            {
                32
            } else {
                0
            };
            let redundant =
                if own_counters >= 2 && own_counters > their_siege && counter_battery(unit) {
                    140
                } else {
                    0
                };
            let stocked: i64 = unit
                .cost
                .as_ref()
                .filter(|price| rank >= 2 && can_afford(input.funds, price))
                .map_or(0, |price| {
                    resource_parts(price)
                        .into_iter()
                        .zip(resource_parts(input.funds))
                        .map(|(price, funds)| price.min((funds - 800).max(0)))
                        .sum()
                });
            let allies = if input.rules.micro_depth >= 2 {
                input.ally_arms
            } else {
                None
            };
            let spike = input
                .profile
                .is_some_and(|p| rank >= age_rank(p.power_spike_age));
            let value = 30
                + bias
                + if contact.vulnerable { -65 } else { elite }
                + siege
                + specialist
                + campaign_bonus
                + counter_priority
                + role.bonus
                + (stocked.div_euclid(6)).min(18)
                - avoid
                - redundant
                + ally_cover_bonus(allies, unit)
                + if contact.outranges_screen { 65 } else { 0 }
                + if spike && preference != 0 && !contact.vulnerable {
                    8
                } else {
                    0
                }
                + efficiency_bonus(
                    unit,
                    input
                        .base_definitions
                        .get(unit.id.as_str())
                        .copied()
                        .unwrap_or(unit),
                )
                + 8 * i64::from(age_rank(unit.age))
                + 24 * counter_weight * contact.count / (enemy_army.len() as i64).max(1)
                + contact.damage * counter_weight / (enemies.len() as i64).max(1)
                - 36 * count / (input.army.len() as i64).max(1);
            result.unit_scores.insert(&unit.id, value);
            result.unit_order.push(&unit.id);
            best = Some(best.map_or(value, |best| best.max(value)));
        }
        if let Some(value) = best {
            result.producers.push(RankedProducer {
                definition: producer,
                value,
            });
        }
    }
    result.producers.sort_by(|a, b| {
        b.value.cmp(&a.value).then_with(|| {
            a.definition
                .id
                .encode_utf16()
                .cmp(b.definition.id.encode_utf16())
        })
    });
    if let Some(primary) = main_tags.first().filter(|s| !s.is_empty())
        && input.profile.is_some()
        && rank > 0
        && input.worker_count >= 8
        && !input.crisis
        && input.posture != Posture::Defend
    {
        let existing =
            |p: &RankedProducer<'_>| input.own_def_ids.contains(p.definition.id.as_str());
        let available = result
            .producers
            .iter()
            .find(|p| existing(p))
            .map(|p| p.value);
        let working = result.producers.iter().filter(|p| existing(p)).any(|p| {
            roster(p.definition).iter().any(|u| {
                result.unit_scores.contains_key(u.id.as_str())
                    && !result.vulnerable_units.contains(u.id.as_str())
                    && main_tags.iter().any(|t| has_tag(u, t))
            })
        });
        if !working {
            result.preferred_yard = result
                .producers
                .iter()
                .find(|p| {
                    let def = p.definition;
                    available.is_none_or(|score| p.value > score)
                        && has_tag(def, "military")
                        && !has_tag(def, "castle")
                        && !has_tag(def, "age_landmark")
                        && !def.production.as_ref().is_some_and(|p| p.can_advance_age)
                        && !input.unique_buildings.contains(def.id.as_str())
                        && def
                            .cost
                            .as_ref()
                            .is_some_and(|cost| input.has_logger || can_afford(input.funds, cost))
                        && roster(def).iter().any(|u| {
                            result.unit_scores.get(u.id.as_str()) == Some(&p.value)
                                && !result.vulnerable_units.contains(u.id.as_str())
                                && has_tag(u, primary)
                        })
                })
                .map(|p| p.definition);
        }
    }
    result
}
