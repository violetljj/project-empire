use super::economic_policy::matches;
use super::opening_controller::production::research::modifier_benefit;
use super::opening_plan::OpeningCatalog;
use super::{
    AiCatalog, KnownHarvestJobs, OrderBudget, Posture, TacticalFrame, age_rank,
    choose_economic_policy, has_tag, trained_units,
};
use empire_contracts::generated::{
    EntityActionState, EntityDef, EntityKind, ImperialDoctrineDef, SimCommand,
};
use std::collections::{BTreeMap, BTreeSet};

/// Choose policy first. Once a doctrine unlocks, peaceful seats save their prestige
/// until they can adopt one, then return to buying the ordinary timed edicts.
pub(super) fn govern(
    frame: &TacticalFrame<'_>,
    budget: &mut OrderBudget<'_>,
    catalog: &AiCatalog,
    settings: &OpeningCatalog<'_>,
    jobs: &dyn KnownHarvestJobs,
    posture: Posture,
) -> bool {
    if frame.rules.micro_depth == 0 {
        return false;
    }
    let view = frame.view;
    if let Some(policy) = choose_economic_policy(frame, budget, catalog, jobs, posture, false) {
        budget.issue(
            SimCommand::SetEconomicPolicy {
                player_id: view.player_id,
                queued: None,
                policy_id: policy.id.clone(),
            },
            None,
        );
    }
    if view.doctrine_id.is_some() {
        return false;
    }
    let mut eligible = catalog
        .doctrines
        .iter()
        .filter(|d| age_rank(d.min_age) <= age_rank(view.age))
        .peekable();
    if eligible.peek().is_none() {
        return false;
    }
    let mut affordable = eligible
        .filter(|d| d.prestige_cost <= view.prestige)
        .peekable();
    if affordable.peek().is_none() {
        return posture != Posture::Defend;
    }
    let roster = roster(frame, settings, posture);
    let winner = affordable.min_by_key(|d| {
        let mut value = score(frame, d, &roster);
        if posture != Posture::Defend
            && frame
                .profile
                .and_then(|p| p.preferred_doctrine_id.as_deref())
                == Some(d.id.as_str())
        {
            value += value.max(0) / 3;
        }
        (std::cmp::Reverse(value), d.prestige_cost, d.id.as_str())
    });
    if let Some(d) = winner {
        budget.issue(
            SimCommand::AdoptDoctrine {
                player_id: view.player_id,
                queued: None,
                doctrine_id: d.id.clone(),
            },
            None,
        );
    }
    true
}

fn roster<'a>(
    frame: &'a TacticalFrame<'_>,
    settings: &OpeningCatalog<'a>,
    posture: Posture,
) -> BTreeMap<&'a str, i64> {
    let view = frame.view;
    let mut roster = BTreeMap::new();
    let mut candidates = BTreeSet::new();
    let signature = settings
        .nation
        .map(|n| n.civilization.unique_unit_id.as_str());
    let unique = |def: &EntityDef| {
        settings
            .nation
            .is_some_and(|n| n.unique_units.contains(&def.id))
    };
    for &unit in frame.own.items() {
        let Some(def) = frame.definition(unit) else {
            continue;
        };
        if unit.is_complete || has_tag(def, "defense") {
            let weight = if has_tag(def, "trade") && unit.action != EntityActionState::Trading {
                1
            } else {
                12
            };
            *roster.entry(def.id.as_str()).or_default() += weight;
        }
        if def.production.is_some() {
            candidates.extend(
                trained_units(
                    def,
                    view.age,
                    signature,
                    &settings.disabled,
                    &settings.definitions,
                )
                .into_iter()
                .map(|d| d.id.as_str()),
            );
        }
    }
    let sacred = posture == Posture::Sacred
        || frame.view.visible_objectives.iter().any(|e| {
            frame
                .enemy_definition(e)
                .is_some_and(|d| has_tag(d, "sacred_site"))
                && e.sacred_owner_id != Some(view.player_id)
        });
    for def in view.resolved_defs.values() {
        if def.kind != EntityKind::Unit
            || settings.disabled.contains(def.id.as_str())
            || age_rank(def.age) > age_rank(view.age)
        {
            continue;
        }
        let preferred = frame
            .profile
            .is_some_and(|p| p.preferred_unit_tags.iter().any(|tag| has_tag(def, tag)));
        if unique(def)
            || preferred
            || sacred && has_tag(def, "monk")
            || posture == Posture::Siege && has_tag(def, "siege")
        {
            candidates.insert(&def.id);
        }
    }
    let mut intentions = Vec::new();
    let mut total = 0;
    for id in candidates {
        let def = &view.resolved_defs[id];
        if !["military", "trade", "monk"]
            .iter()
            .any(|tag| has_tag(def, tag))
        {
            continue;
        }
        let mut weight = 1;
        if let Some(profile) = frame.profile {
            for (i, tag) in profile.preferred_unit_tags.iter().enumerate() {
                if has_tag(def, tag) {
                    weight += (12 - 2 * i as i64).max(2);
                }
            }
            if has_tag(def, "trade") {
                weight += i64::from(((profile.trade_bias - 50) / 3).max(0));
            }
        }
        if sacred && has_tag(def, "monk") {
            weight += 30;
        }
        if posture == Posture::Siege && has_tag(def, "siege") {
            weight += 20;
        }
        if unique(def) {
            weight += 5;
        }
        if frame
            .profile
            .is_some_and(|p| p.avoid_unit_tags.iter().any(|tag| has_tag(def, tag)))
        {
            weight = (weight / 4).max(1);
        }
        intentions.push((id, weight));
        total += weight;
    }
    for (id, weight) in intentions {
        *roster.entry(id).or_default() += (48 * weight + total / 2) / total;
    }
    if let Some(fort) = settings
        .buildings
        .iter()
        .find(|d| has_tag(d, "castle") && has_tag(d, "defense"))
    {
        *roster.entry(fort.id.as_str()).or_default() +=
            i64::from(frame.profile.map_or(40, |p| p.fortify_bias) / 3)
                + if posture == Posture::Defend { 15 } else { 0 };
    }
    roster
}

fn score(
    frame: &TacticalFrame<'_>,
    doctrine: &ImperialDoctrineDef,
    roster: &BTreeMap<&str, i64>,
) -> i64 {
    let age = age_rank(frame.view.age);
    let mut score = 0;
    for (&id, &weight) in roster {
        let def = &frame.view.resolved_defs[id];
        let mut benefit = 0;
        for modifier in &doctrine.modifiers {
            if modifier.condition.as_ref().is_some_and(|c| {
                c.min_age.is_some_and(|a| age < age_rank(a))
                    || c.max_age.is_some_and(|a| age > age_rank(a))
                    || c.requires_tech
                        .as_ref()
                        .is_some_and(|t| !frame.view.researched_tech_ids.contains(t))
            }) {
                continue;
            }
            if matches(def, modifier) {
                benefit += modifier_benefit(def, modifier, &[]);
            }
        }
        if has_tag(def, "trade") {
            benefit += i64::from(doctrine.trade_yield_pct);
        }
        if has_tag(def, "market") && doctrine.market_no_price_penalty {
            benefit += 5;
        }
        if has_tag(def, "defense") {
            benefit += 2 * i64::from(doctrine.fort_repair_per40_ticks);
        }
        score += weight * benefit;
    }
    score
}
