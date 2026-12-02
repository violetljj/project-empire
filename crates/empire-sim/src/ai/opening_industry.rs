use super::{OpeningCatalog, OrderBudget, TacticalFrame, has_tag};
use crate::ai::{
    market_exchange::forming_wave,
    military::{RankedProducer, trained_units},
    resource_priorities::resource_parts,
};
use empire_contracts::generated::{AgeId, EntityDef};

pub(super) fn extra_producer<'a>(
    frame: &TacticalFrame<'_>,
    budget: &OrderBudget<'_>,
    ranked: &[RankedProducer<'_>],
    config: &OpeningCatalog<'a>,
) -> Option<&'a EntityDef> {
    let rank = crate::ai::age_rank(frame.view.age) as usize;
    let workers = frame.workers.len();
    if frame.rules.micro_depth == 0 || rank == 0 || workers < 12 {
        return None;
    }
    let lines: Vec<_> = ranked
        .iter()
        .filter(|p| {
            let d = p.definition;
            d.cost.is_some()
                && !super::center(Some(d))
                && !["castle", "age_landmark", "siege_production", "religious"]
                    .iter()
                    .any(|t| has_tag(d, t))
        })
        .collect();
    let existing: Vec<_> = frame
        .own
        .items()
        .iter()
        .filter(|e| lines.iter().any(|p| p.definition.id == e.def_id))
        .collect();
    let stock = budget.funds();
    let broad = rank >= 2 && (stock.food + stock.wood + stock.gold >= 1800 || workers >= 32);
    let target = if broad {
        (workers.div_ceil(6)).clamp(6, 14)
    } else {
        (if forming_wave(frame) { 2 } else { rank })
            .max(workers / 8)
            .min(4)
    };
    if existing.is_empty()
        || existing.iter().any(|e| !e.is_complete)
        || existing.len() >= 2 && stock.food < 150 && stock.gold < 600
    {
        return None;
    }
    let viable = |d: &EntityDef| {
        !config
            .nation
            .is_some_and(|n| n.unique_buildings.contains(&d.id))
            && d.cost.as_ref().is_some_and(|c| budget.can_afford(c))
    };
    if broad
        && frame.army.len() >= 30
        && stock.wood >= 450
        && stock.gold >= 400
        && let Some(d) = ranked
            .iter()
            .map(|p| p.definition)
            .find(|d| has_tag(d, "siege_production") && viable(d))
        && frame
            .own
            .items()
            .iter()
            .filter(|e| e.def_id == d.id)
            .count()
            < 2
    {
        return config.definitions.get(d.id.as_str()).copied();
    }
    if existing.len() >= target {
        return None;
    }
    let best = lines
        .iter()
        .filter(|p| viable(p.definition))
        .min_by_key(|p| {
            std::cmp::Reverse(
                p.value
                    - 12 * existing
                        .iter()
                        .filter(|e| e.def_id == p.definition.id)
                        .count() as i64,
            )
        })?;
    config.definitions.get(best.definition.id.as_str()).copied()
}

pub(super) fn screening_yard<'a>(
    frame: &TacticalFrame<'_>,
    budget: &OrderBudget<'_>,
    config: &OpeningCatalog<'a>,
    ranked: &[RankedProducer<'_>],
    treaty: bool,
) -> Option<&'a EntityDef> {
    if frame.rules.micro_depth < 2
        || treaty
        || frame.view.age == AgeId::Dark
        || frame.workers.len() < 8
    {
        return None;
    }
    let unique = config
        .nation
        .map(|n| n.civilization.unique_unit_id.as_str());
    let candidates: Vec<_> = ranked
        .iter()
        .filter(|p| {
            let d = p.definition;
            d.cost.is_some()
                && !super::center(Some(d))
                && !["castle", "religious", "siege_production", "age_landmark"]
                    .iter()
                    .any(|tag| has_tag(d, tag))
                && trained_units(
                    d,
                    frame.view.age,
                    unique,
                    &config.disabled,
                    &config.definitions,
                )
                .iter()
                .any(|u| u.combat.is_some() && u.gatherer.is_none() && !has_tag(u, "ship"))
        })
        .collect();
    let count = frame
        .own
        .items()
        .iter()
        .filter(|e| candidates.iter().any(|p| p.definition.id == e.def_id))
        .count();
    if count > 0
        && !(frame.workers.len() >= 16 && count < 2 && frame.army.len() < frame.workers.len() / 3)
    {
        return None;
    }
    let best = candidates.iter().min_by_key(|p| {
        let d = p.definition;
        let existing = frame.own.items().iter().any(|e| e.def_id == d.id);
        let missing: i64 = resource_parts(d.cost.as_ref().expect("screening yard has a price"))
            .into_iter()
            .zip(resource_parts(budget.funds()))
            .map(|(bill, stock)| (bill - stock).max(0))
            .sum();
        std::cmp::Reverse(p.value - 15 * i64::from(existing) - (missing + 2) / 3)
    })?;
    config.definitions.get(best.definition.id.as_str()).copied()
}
