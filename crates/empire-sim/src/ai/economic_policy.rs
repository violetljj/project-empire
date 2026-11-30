use super::harvest_scores::resource_index;
use super::resource_priorities::{ceil_quotient, resource_parts};
use super::{
    AiCatalog, KnownHarvestJobs, OrderBudget, Posture, TacticalFrame, age_rank, has_tag,
    primary_weapon, trained_units,
};
use crate::engine::round_content_value;
use empire_contracts::generated::{
    AgeId, EconomicPolicyDef, EntityActionState as Action, EntityDef, EntityKind, StatModifier,
    StatModifierOp,
};
use std::{cmp::Reverse, collections::BTreeMap};

pub fn choose_economic_policy<'a>(
    frame: &TacticalFrame<'_>,
    budget: &OrderBudget<'_>,
    catalog: &'a AiCatalog,
    jobs: &dyn KnownHarvestJobs,
    posture: Posture,
    crisis: bool,
) -> Option<&'a EconomicPolicyDef> {
    if frame.rules.micro_depth == 0
        || frame.view.policy_cooldown_ticks > 0
        || !budget.can_issue_order()
    {
        return None;
    }
    let forecast = forecast(frame, catalog, jobs, posture, crisis);
    let current = frame.view.economic_policy_id.as_deref();
    catalog
        .policies
        .iter()
        .filter(|policy| policy.id != "maritime_charter" || forecast.naval)
        .map(|policy| {
            (
                policy,
                Reverse(score(frame, policy, &forecast)),
                Some(policy.id.as_str()) != current,
            )
        })
        .min_by(|(a, score_a, new_a), (b, score_b, new_b)| {
            (score_a, new_a)
                .cmp(&(score_b, new_b))
                .then_with(|| a.id.encode_utf16().cmp(b.id.encode_utf16()))
        })
        .and_then(|(winner, _, changed)| changed.then_some(winner))
}

#[derive(Default)]
struct Forecast<'a> {
    crews: BTreeMap<&'a str, (&'a EntityDef, [i64; 4])>,
    production: BTreeMap<&'a str, (&'a EntityDef, i64)>,
    active_carts: i64,
    farms: i64,
    tax: i64,
    exchange: i64,
    urgent: bool,
    naval: bool,
}

fn forecast<'a>(
    frame: &TacticalFrame<'a>,
    catalog: &AiCatalog,
    jobs: &dyn KnownHarvestJobs,
    posture: Posture,
    crisis: bool,
) -> Forecast<'a> {
    let view = frame.view;
    let hostile_count = frame
        .enemies
        .items()
        .iter()
        .filter(|unit| {
            frame.enemy_definition(unit).is_some_and(|d| {
                d.kind == EntityKind::Unit && primary_weapon(d).is_some() && d.gatherer.is_none()
            })
        })
        .count();
    let urgent = posture == Posture::Defend || crisis;
    let fighting = urgent
        || frame.army.iter().any(|e| e.action == Action::Attacking)
        || hostile_count >= 2 && frame.army.len() >= frame.rules.attack_size as usize
        || posture == Posture::Siege;
    let mut result = Forecast {
        urgent,
        ..Default::default()
    };
    let mut hosts: BTreeMap<&str, (&EntityDef, i64)> = BTreeMap::new();
    let mut markets = 0;
    for &unit in frame.own.items() {
        let Some(def) = frame.definition(unit).filter(|_| unit.is_complete) else {
            continue;
        };
        result.naval |= ["dock", "ship", "fishing_boat"]
            .iter()
            .any(|tag| has_tag(def, tag));
        result.active_carts += i64::from(has_tag(def, "trade") && unit.action == Action::Trading);
        markets += i64::from(has_tag(def, "market"));
        result.farms += i64::from(def.resource_node.as_ref().is_some_and(|res| res.is_farm));
        if def
            .production
            .as_ref()
            .is_some_and(|p| !p.trainable_ids.is_empty())
        {
            hosts.entry(&def.id).or_insert((def, 0)).1 += 1;
        }
        if def.gatherer.is_none() || matches!(unit.action, Action::Building | Action::Repairing) {
            continue;
        }
        let job = unit.carry_type.or_else(|| jobs.job(unit.id)).or_else(|| {
            if unit.action != Action::Gathering {
                return None;
            }
            unit.work_target_id
                .and_then(|id| {
                    frame
                        .resources
                        .reports()
                        .chain(frame.own.items().iter().copied().filter(|e| {
                            frame.definition(e).is_some_and(|d| {
                                d.resource_node.as_ref().is_some_and(|r| r.is_farm)
                            })
                        }))
                        .find(|e| e.id == id)
                        .and_then(|target| {
                            Some(
                                frame
                                    .definition(target)?
                                    .resource_node
                                    .as_ref()?
                                    .resource_type,
                            )
                        })
                })
                .or(has_tag(def, "fishing_boat")
                    .then_some(empire_contracts::generated::ResourceType::Food))
        });
        if let Some(job) = job
            && let Some(base) = frame.enemy_defs.get(&def.id)
        {
            result.crews.entry(&base.id).or_insert((base, [0; 4])).1[resource_index(job)] += 1;
        }
    }
    let nation = catalog.nation(&view.civ_id);
    let disabled = nation
        .into_iter()
        .flat_map(|n| n.disabled_entities.iter().map(String::as_str))
        .collect();
    let unique = nation.map(|n| n.civilization.unique_unit_id.as_str());
    let defs = view
        .resolved_defs
        .iter()
        .map(|(id, def)| (id.as_str(), def))
        .collect();
    let roster = |host: &EntityDef| trained_units(host, view.age, unique, &disabled, &defs);
    for (host, count) in hosts.into_values() {
        let units = roster(host);
        if let Some(unit) = units.iter().find(|u| has_tag(u, "villager"))
            && let Some(base) = frame.enemy_defs.get(&unit.id)
        {
            let (_, crew) = result.crews.entry(&base.id).or_insert((base, [0; 4]));
            crew[0] += if view.resources.food < 2 * unit.cost.as_ref().map_or(50, |cost| cost.food)
            {
                2
            } else {
                1
            };
            crew[2] += i64::from(
                view.age != AgeId::Dark && !frame.workers.is_empty() && view.resources.gold < 300,
            );
            if !frame.workers.is_empty()
                && view.resources.wood < 150
                && view.resources.food > view.resources.wood * 2
            {
                crew[1] += 8.min(ceil_quotient(i64::from(150 - view.resources.wood), 25));
            }
        }
        let choices: Vec<_> = units
            .iter()
            .filter(|u| has_tag(u, "military") || has_tag(u, "fishing_boat"))
            .collect();
        if choices.is_empty() {
            continue;
        }
        let load = round(
            count
                * (if fighting {
                    400
                } else if frame.army.is_empty() {
                    40
                } else {
                    95
                }),
            choices.len() as i64,
        );
        for unit in choices {
            if let Some(base) = frame.enemy_defs.get(&unit.id) {
                result.production.entry(&base.id).or_insert((base, 0)).1 += load;
            }
        }
    }
    if urgent
        && result.production.is_empty()
        && hostile_count > 0
        && let Some(defender) = catalog.buildable(view, false).into_iter().find_map(|host| {
            roster(host)
                .into_iter()
                .find(|def| has_tag(def, "military"))
        })
        && let Some(base) = frame.enemy_defs.get(&defender.id)
    {
        result
            .production
            .insert(&base.id, (base, 100 * hostile_count.max(2) as i64));
    }
    result.tax = catalog
        .prosperity_tiers
        .iter()
        .find(|tier| tier.tier == view.prosperity_tier)
        .map_or(0, |tier| i64::from(tier.tax_gold_per60_ticks));
    let stock = resource_parts(&view.resources);
    result.exchange = i64::from(
        markets > 0 && stock.into_iter().any(|q| q >= 300) && stock.into_iter().any(|q| q < 60),
    );
    result
}

fn score(frame: &TacticalFrame<'_>, policy: &EconomicPolicyDef, f: &Forecast<'_>) -> i64 {
    let stock = resource_parts(&frame.view.resources);
    let mut value = f.active_carts * 2 * i64::from(policy.trade_yield_pct)
        + f.tax * i64::from(policy.prosperity_tax_bonus_pct) / (if f.urgent { 12 } else { 3 })
        + f.exchange * i64::from(policy.market_fee_discount_pct);
    let age = age_rank(frame.view.age);
    for modifier in &policy.modifiers {
        if modifier.condition.as_ref().is_some_and(|c| {
            c.min_age.is_some_and(|min| age < age_rank(min))
                || c.max_age.is_some_and(|max| age > age_rank(max))
                || c.requires_tech
                    .as_ref()
                    .is_some_and(|tech| !frame.view.researched_tech_ids.contains(tech))
        }) {
            continue;
        }
        let stat = modifier.stat.as_str();
        if let Some(key) = stat.strip_prefix("gatherer.gatherPerTickMilli.") {
            let Some(index) = ["food", "wood", "gold", "stone"]
                .iter()
                .position(|&r| r == key)
            else {
                continue;
            };
            let scarce = index < 2 && stock[index] < 100 && stock[1 - index] >= 200;
            for &(worker, counts) in f.crews.values() {
                if matches(worker, modifier)
                    && let Some(&before) = worker
                        .gatherer
                        .as_ref()
                        .and_then(|g| g.gather_per_tick_milli.get(key))
                {
                    value += counts[index]
                        * benefit(before, modifier, false)
                        * if scarce { 2 } else { 1 };
                }
            }
        } else if stat == "resourceNode.initialAmount" && f.farms > 0 {
            let farm = frame.view.resolved_defs.values().find(|d| {
                d.resource_node.as_ref().is_some_and(|r| r.is_farm) && matches(d, modifier)
            });
            if let Some(res) = farm.and_then(|d| d.resource_node.as_ref()) {
                value += f.farms.min(3) * benefit(res.initial_amount, modifier, false) / 3;
            }
        } else if stat == "trainTicks" || stat.starts_with("cost.") {
            for &(unit, load) in f.production.values() {
                if !matches(unit, modifier) {
                    continue;
                }
                let before = if stat == "trainTicks" {
                    Some(unit.train_ticks)
                } else {
                    let key = stat.strip_prefix("cost.").and_then(|key| {
                        ["food", "wood", "gold", "stone"]
                            .iter()
                            .position(|&r| r == key)
                    });
                    key.zip(unit.cost.as_ref())
                        .map(|(index, cost)| resource_parts(cost)[index] as i32)
                };
                if let Some(before) = before {
                    value += benefit(before, modifier, true) * load / 100;
                }
            }
        } else if stat == "locomotion.speedMilliPerTick"
            && f.active_carts > 0
            && let Some(speed) = frame
                .own
                .items()
                .iter()
                .filter(|e| e.action == Action::Trading)
                .filter_map(|e| frame.definition(e))
                .find(|d| matches(d, modifier))
                .and_then(|d| d.locomotion.as_ref())
        {
            value += f.active_carts * benefit(speed.speed_milli_per_tick, modifier, false);
        }
    }
    value
}

pub(super) fn matches(def: &EntityDef, modifier: &StatModifier) -> bool {
    let target = &modifier.target;
    target
        .def_ids
        .as_ref()
        .is_none_or(|ids| ids.is_empty() || ids.contains(&def.id))
        && target.tags.iter().flatten().all(|tag| has_tag(def, tag))
        && !target
            .not_tags
            .iter()
            .flatten()
            .any(|tag| has_tag(def, tag))
}

fn benefit(before: i32, modifier: &StatModifier, shorter_is_better: bool) -> i64 {
    const SCALE: i32 = 10_000;
    let Some(amount) = round_content_value(modifier.value.to_bits(), SCALE) else {
        return 0;
    };
    let before = i64::from(before);
    let scale = i64::from(SCALE);
    let amount = i64::from(amount);
    let fixed = match modifier.op {
        StatModifierOp::Mul => before * amount,
        StatModifierOp::Add => before * scale + amount,
        StatModifierOp::Set => amount,
    };
    let change = round(fixed, scale) - before;
    round(
        100 * change * if shorter_is_better { -1 } else { 1 },
        before.max(1),
    )
}

fn round(n: i64, d: i64) -> i64 {
    (2 * n + d).div_euclid(2 * d)
}
