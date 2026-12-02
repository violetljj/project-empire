use super::{evidence::Evidence, round_ratio};
use crate::ai::{
    TacticalFrame, age_rank, harvest_scores::RESOURCE_ORDER, harvest_scores::resource_key, has_tag,
};
use crate::engine::round_content_value;
use empire_contracts::generated::{
    EntityDef, EntityKind, ResourceBundle, StatModifier, StatModifierOp, TechDef,
};

pub(super) fn component(bundle: &ResourceBundle, name: &str) -> Option<i64> {
    Some(i64::from(match name {
        "wood" => bundle.wood,
        "food" => bundle.food,
        "gold" => bundle.gold,
        "stone" => bundle.stone,
        _ => return None,
    }))
}

fn changed(before: i64, modifier: &StatModifier, precision: i64) -> i64 {
    let scale = 10_000;
    let amount =
        i64::from(round_content_value(modifier.value.to_bits(), scale as i32).unwrap_or(0));
    let fixed = match modifier.op {
        StatModifierOp::Mul => before * amount,
        StatModifierOp::Add => before * scale + amount,
        StatModifierOp::Set => amount,
    };
    round_ratio(fixed * precision, scale)
}

pub(in crate::ai) fn gain(def: &EntityDef, modifier: &StatModifier, enemies: &[&EntityDef]) -> i64 {
    let mut path = modifier.stat.split('.');
    let group = path.next().unwrap_or_default();
    let field = path.next().unwrap_or_default();
    let key = path.next().unwrap_or_default();
    let weapon = def.combat.as_ref().and_then(|c| c.weapons.first());
    let quantity = match (group, field) {
        ("combat", "primaryAttack") if !key.is_empty() => {
            weapon.map(|w| w.damage_by_class.get(key).copied().unwrap_or(0))
        }
        ("combat", "primaryMaxRangeMilli") => weapon.map(|w| w.max_range_milli),
        ("health", "armorByClass") if !key.is_empty() => def
            .health
            .as_ref()
            .map(|h| h.armor_by_class.get(key).copied().unwrap_or(0)),
        ("health", "maxHp") => def.health.as_ref().map(|h| h.max_hp),
        ("locomotion", "speedMilliPerTick") => {
            def.locomotion.as_ref().map(|l| l.speed_milli_per_tick)
        }
        ("gatherer", "gatherPerTickMilli") => def
            .gatherer
            .as_ref()
            .and_then(|g| g.gather_per_tick_milli.get(key).copied()),
        ("gatherer", "carryCapacity") => {
            return def.gatherer.as_ref().map_or(0, |g| {
                let before = i64::from(g.carry_capacity);
                let after = changed(before, modifier, 1);
                if after <= 0 {
                    0
                } else {
                    100 * (after - before) / (3 * after + before)
                }
            });
        }
        ("gatherer", "buildPowerPerTick") => {
            return def.gatherer.as_ref().map_or(0, |g| {
                let before = i64::from(g.build_power_per_tick);
                let after = changed(before, modifier, 1000);
                100 * (after - before * 1000) / after.max(1000)
            });
        }
        ("resourceNode", "initialAmount") => def.resource_node.as_ref().map(|n| n.initial_amount),
        ("garrison", "capacity") => def.garrison.as_ref().map(|g| g.capacity),
        ("trainTicks", _) => Some(def.train_ticks),
        ("cost", key) => def
            .cost
            .as_ref()
            .and_then(|c| component(c, key))
            .map(|n| n as i32),
        ("populationProvided", _) => Some(def.population_provided),
        ("visionRadiusTiles", _) => Some(def.vision_radius_tiles),
        _ => None,
    };
    let Some(before) = quantity.map(i64::from) else {
        return 0;
    };
    let after = changed(before, modifier, 1);
    let delta = if matches!(group, "trainTicks" | "cost") {
        before - after
    } else {
        after - before
    };
    let floor = match field {
        "primaryAttack" => 4,
        "armorByClass" => 6,
        _ => 1,
    };
    let base = round_ratio(100 * delta, before.max(floor));
    if delta <= 0 || enemies.is_empty() || !matches!(field, "primaryAttack" | "armorByClass") {
        return base;
    }
    let useful: i64 = enemies
        .iter()
        .map(|d| {
            if field == "armorByClass" {
                let hit = d
                    .combat
                    .as_ref()
                    .and_then(|c| c.weapons.first())
                    .and_then(|w| w.damage_by_class.get(key))
                    .copied()
                    .unwrap_or(0);
                (i64::from(hit) - before).clamp(0, delta)
            } else {
                let armor = d
                    .health
                    .as_ref()
                    .and_then(|h| h.armor_by_class.get(key))
                    .copied();
                if !matches!(key, "melee" | "pierce") && armor.is_none() && !has_tag(d, key) {
                    return 0;
                }
                (after - i64::from(armor.unwrap_or(0))).clamp(0, delta)
            }
        })
        .sum();
    base * (25 + 125 * useful / (delta * enemies.len() as i64)) / 100
}

pub(super) fn modifiers(
    frame: &TacticalFrame<'_>,
    evidence: &Evidence<'_>,
    tech: &TechDef,
    military_only: bool,
) -> (i64, [i64; 4]) {
    let mut value = 0;
    let mut extra = [0; 4];
    let all = RESOURCE_ORDER.iter().all(|&r| {
        tech.modifiers
            .iter()
            .any(|m| m.stat.strip_prefix("gatherer.gatherPerTickMilli.") == Some(resource_key(r)))
    });
    let age = age_rank(frame.view.age);
    for m in &tech.modifiers {
        if m.condition.as_ref().is_some_and(|c| {
            c.min_age.is_some_and(|a| age_rank(a) > age)
                || c.max_age.is_some_and(|a| age_rank(a) < age)
                || c.requires_tech.as_ref().is_some_and(|id| {
                    id != &tech.id && !frame.view.researched_tech_ids.contains(id)
                })
        }) {
            continue;
        }
        let stat = m.stat.as_str();
        let combat = stat.starts_with("combat.") || stat.starts_with("health.");
        if military_only
            && !(combat
                || stat == "trainTicks"
                || stat.starts_with("cost.")
                || stat.starts_with("locomotion."))
        {
            continue;
        }
        for (&id, row) in &evidence.units {
            let def = &frame.view.resolved_defs[id];
            if military_only
                && (def.kind != EntityKind::Unit || def.combat.is_none() || def.gatherer.is_some())
            {
                continue;
            }
            let t = &m.target;
            if t.def_ids
                .as_ref()
                .is_some_and(|ids| !ids.is_empty() && !ids.contains(&def.id))
                || t.tags
                    .as_ref()
                    .is_some_and(|tags| tags.iter().any(|tag| !has_tag(def, tag)))
                || t.not_tags
                    .as_ref()
                    .is_some_and(|tags| tags.iter().any(|tag| has_tag(def, tag)))
            {
                continue;
            }
            let mut weight = row.fielded
                + if tech.exclusive_group.is_some() {
                    row.planned / 3
                } else {
                    row.planned
                };
            let space = frame.view.population_cap - frame.view.population;
            if stat == "populationProvided" {
                if weight == 0 {
                    weight = row.future_builds
                }
                weight /= if space >= 15 || frame.view.population_cap >= 200 {
                    10
                } else if space >= 8 {
                    3
                } else {
                    1
                };
            }
            if !evidence.town_under_fire {
                if def.gatherer.is_some() && (combat || stat == "visionRadiusTiles") {
                    weight /= if evidence.enemies.is_empty() { 16 } else { 6 };
                }
                if def.kind == EntityKind::Building {
                    if stat == "visionRadiusTiles" {
                        weight /= 6;
                    }
                    if stat == "garrison.capacity" {
                        weight /= 8;
                    }
                }
            }
            if has_tag(def, "ship") && stat == "garrison.capacity" {
                weight =
                    weight * (evidence.ferries + frame.army.len().div_ceil(6) as i64).min(4) / 3;
            }
            if def.kind == EntityKind::Building && stat.starts_with("cost.") {
                weight = row.future_builds;
            }
            let bonus = gain(def, m, &evidence.enemies);
            if let Some(g) = &def.gatherer {
                if let Some(i) = RESOURCE_ORDER.iter().position(|&r| {
                    stat.strip_prefix("gatherer.gatherPerTickMilli.") == Some(resource_key(r))
                }) {
                    let crew = row.crews[i];
                    let idle = if all {
                        (row.fielded - row.crews.iter().sum::<i64>() * 100).max(0)
                    } else {
                        0
                    };
                    let rate = i64::from(
                        g.gather_per_tick_milli
                            .get(resource_key(RESOURCE_ORDER[i]))
                            .copied()
                            .unwrap_or(0),
                    );
                    extra[i] += crew * (changed(rate, m, 1) - rate).max(0) * 3 / 4;
                    value += bonus
                        * (crew * 100
                            + idle / 4
                            + if crew == 0 && has_tag(def, "ship") {
                                weight / 3
                            } else {
                                0
                            });
                    continue;
                }
                if stat == "gatherer.carryCapacity" {
                    for (i, r) in RESOURCE_ORDER.iter().enumerate() {
                        let rate = i64::from(
                            g.gather_per_tick_milli
                                .get(resource_key(*r))
                                .copied()
                                .unwrap_or(0),
                        );
                        extra[i] += row.crews[i] * rate * 3 * bonus / 400;
                    }
                }
            }
            if stat == "gatherer.buildPowerPerTick" {
                weight = (row.builders * 100).max(weight / 4);
            } else if def.kind == EntityKind::Building
                && stat.starts_with("health.")
                && !evidence.town_under_fire
            {
                weight /= if def.combat.is_some() { 4 } else { 10 };
            }
            value += bonus * weight;
        }
    }
    (value, extra)
}
