use super::{evidence::Evidence, round_ratio};
use crate::ai::{
    TacticalFrame, age_rank, has_tag, opening_plan::OpeningCatalog,
    resource_priorities::resource_parts,
};
use crate::engine::round_content_value;
use empire_contracts::generated::{
    EffectHook, EffectHookEvent as Event, EntityKind, ResourceBundle, SIM_TPS, TechDef,
};
use std::collections::{BTreeMap, BTreeSet};

pub(super) const SCALE: i64 = 1000;
const AGES: [&str; 4] = ["dark", "feudal", "castle", "imperial"];

fn amount(hook: &EffectHook, key: &str, default: i64) -> i64 {
    hook.params
        .get(key)
        .and_then(|p| p.as_f64())
        .and_then(|n| round_content_value(n.to_bits(), 1000))
        .map(i64::from)
        .unwrap_or(default)
}

fn age_factor(frame: &TacticalFrame<'_>, config: &OpeningCatalog<'_>, age: usize) -> i64 {
    let civ = config
        .nation
        .into_iter()
        .flat_map(|n| n.civilization.hooks.iter());
    let known = config
        .research_tree
        .iter()
        .filter(|t| frame.view.researched_tech_ids.contains(&t.id))
        .flat_map(|t| &t.hooks);
    civ.chain(known)
        .filter(|h| h.event == Event::OnAgeUp)
        .fold(SCALE, |m, h| m * amount(h, AGES[age], SCALE) / SCALE)
}

pub(super) fn prices(frame: &TacticalFrame<'_>, config: &OpeningCatalog<'_>) -> i64 {
    age_factor(frame, config, age_rank(frame.view.age) as usize)
}

pub(super) fn discounted(cost: &ResourceBundle, factor: i64) -> ResourceBundle {
    let charge = |n: i32| (i64::from(n) * factor / SCALE) as i32;
    ResourceBundle {
        food: charge(cost.food),
        wood: charge(cost.wood),
        gold: charge(cost.gold),
        stone: charge(cost.stone),
    }
}

pub(super) fn value(
    frame: &TacticalFrame<'_>,
    config: &OpeningCatalog<'_>,
    e: &Evidence<'_>,
    tech: &TechDef,
    hook: &EffectHook,
) -> i64 {
    let num = |key| amount(hook, key, 0);
    let tag = |d, key| {
        hook.params
            .get(key)
            .and_then(|p| p.as_str())
            .is_none_or(|name| has_tag(d, name))
    };
    let units = || {
        e.units
            .iter()
            .map(|(&id, b)| (&frame.view.resolved_defs[id], b))
    };
    let heal = || {
        let nearby = units()
            .filter(|(d, _)| d.kind == EntityKind::Unit && tag(d, "healAllyTag"))
            .map(|(_, b)| b.fielded / 100)
            .sum::<i64>();
        if num("healRadiusTiles") > 0 {
            num("healNearby") * nearby.min(4)
        } else {
            0
        }
    };
    match hook.event {
        Event::OnMatchStart => {
            let markets: i64 = units()
                .filter(|(d, _)| has_tag(d, "market"))
                .map(|(_, b)| b.fielded)
                .sum();
            let carts: i64 = units()
                .filter(|(d, _)| d.kind == EntityKind::Unit && has_tag(d, "trade"))
                .map(|(_, b)| b.fielded + b.planned)
                .sum();
            let cavalry: i64 = units()
                .filter(|(d, _)| has_tag(d, "cavalry"))
                .map(|(_, b)| b.fielded + b.planned)
                .sum();
            let influence: i64 = units()
                .filter(|(d, _)| d.building_aura.is_some())
                .map(|(_, b)| b.fielded + b.future_builds + 100 * b.sites)
                .sum();
            let fee = config
                .nation
                .into_iter()
                .flat_map(|n| &n.civilization.hooks)
                .filter(|h| h.event == Event::OnMatchStart)
                .fold(20 * SCALE, |fee, h| {
                    fee.min(amount(h, "marketFeePercent", fee))
                });
            (fee - amount(hook, "marketFeePercent", fee)).max(0) * markets
                + (num("tradeBonusGoldPctAdd") + num("tradeBonusFoodAdd"))
                    * (3 * carts + markets.min(300))
                    / 3
                + num("chargeBonusPctAdd") * cavalry / 2
                + num("influenceMultiplierAdd") * influence * 100
        }
        Event::OnAgeUp => {
            let rank = age_rank(frame.view.age) as usize;
            let discarded: BTreeSet<_> = config
                .research_tree
                .iter()
                .filter(|t| frame.view.researched_tech_ids.contains(&t.id))
                .filter_map(|t| t.exclusive_group.as_ref())
                .collect();
            let factors = [0, 1, 2, 3].map(|i| age_factor(frame, config, i));
            let mut alternatives = BTreeMap::new();
            let mut score =
                12 * (3 - rank) as i64 * (num("ageUpGoldBonus") + num("ageUpWoodBonus"));
            for other in config.research_tree {
                if config
                    .nation
                    .is_some_and(|n| n.disabled_technologies.contains(&other.id))
                    || other.id == tech.id
                    || frame.view.researched_tech_ids.contains(&other.id)
                    || other
                        .exclusive_group
                        .as_ref()
                        .is_some_and(|g| discarded.contains(g))
                {
                    continue;
                }
                let price: i64 = resource_parts(&other.cost).iter().sum();
                let saving = (rank.max(age_rank(other.age) as usize)..4)
                    .map(|i| {
                        round_ratio(
                            price * 2 * factors[i] * (SCALE - amount(hook, AGES[i], SCALE)),
                            SCALE * (1 + i - rank) as i64,
                        )
                    })
                    .max()
                    .unwrap_or(0)
                    .max(0);
                if let Some(group) = other.exclusive_group.as_ref() {
                    alternatives
                        .entry(group)
                        .and_modify(|v: &mut i64| *v = (*v).max(saving))
                        .or_insert(saving);
                } else {
                    score += saving
                }
            }
            score + alternatives.values().sum::<i64>()
        }
        Event::OnBuildingComplete => units()
            .filter(|(d, _)| d.kind == EntityKind::Building && tag(d, "tagFilter"))
            .map(|(d, b)| {
                let price = d
                    .cost
                    .as_ref()
                    .map_or(0, |c| resource_parts(c).iter().sum());
                (100 * b.sites + b.future_builds)
                    * (num("flatWoodRefund") + price * num("refundPercent") / 100 + heal())
                    * 12
                    / 100
            })
            .sum(),
        Event::OnUnitSpawn => {
            if let Some(aura) = hook.params.get("withinAuraOf").and_then(|p| p.as_str())
                && !e.units.get(aura).is_some_and(|b| b.fielded != 0)
            {
                return 0;
            }
            let refund = ["foodRefund", "woodRefund", "goldRefund", "stoneRefund"]
                .map(num)
                .iter()
                .sum::<i64>();
            units()
                .filter(|(d, _)| d.kind == EntityKind::Unit && tag(d, "tagFilter"))
                .map(|(d, b)| {
                    let ballistics = hook
                        .params
                        .get("enableBallistics")
                        .and_then(|p| p.as_bool())
                        .unwrap_or(false)
                        && d.combat
                            .as_ref()
                            .is_some_and(|c| c.weapons.iter().any(|w| w.max_range_milli >= 2000));
                    (refund + i64::from(ballistics) * 15 * SCALE) * (b.planned + b.fielded / 2)
                })
                .sum()
        }
        Event::OnKill => {
            let army = frame.army.len() as i64;
            let cap = i64::from(20 * SIM_TPS) * SCALE;
            let buff = num("attackBuffPct") * army.min(12) * num("buffTicks").min(cap) / cap;
            let loot = ["food", "wood", "gold", "stone"]
                .map(num)
                .iter()
                .sum::<i64>();
            let building =
                hook.params.get("victimKind").and_then(|p| p.as_str()) == Some("building");
            (loot + heal() + buff) * army.min(20) * 12 * SCALE
                / (num("everyNKills").max(SCALE) * if building { 4 } else { 1 })
        }
        Event::PeriodicAura => units()
            .filter_map(|(d, b)| {
                let kind = match d.kind {
                    EntityKind::Building => "building",
                    EntityKind::Unit => "unit",
                    _ => "resource",
                };
                if hook
                    .params
                    .get("targetKind")
                    .and_then(|p| p.as_str())
                    .is_some_and(|k| k != kind)
                    || !tag(d, "tagFilter")
                {
                    return None;
                }
                let hp = i64::from(d.health.as_ref()?.max_hp);
                Some((b.fielded * 25 * SCALE).min(
                    b.fielded * 100 * num("healAmount") * i64::from(20 * SIM_TPS) * SCALE
                        / (num("intervalTicks").max(SCALE) * hp.max(1)),
                ))
            })
            .sum(),
        _ => 0,
    }
}
