use super::round_ratio;
use crate::ai::{
    KnownHarvestJobs, TacticalFrame, age_rank,
    battlefield::{distance_sq, square},
    harvest_scores::{resource_index, resource_key},
    has_tag, naval_building,
    opening_plan::OpeningCatalog,
};
use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, EntityKind, ResourceType,
};
use std::collections::BTreeMap;

#[derive(Default)]
pub(super) struct Beneficiaries {
    pub fielded: i64,
    pub planned: i64,
    pub sites: i64,
    pub future_builds: i64,
    pub crews: [i64; 4],
    pub builders: i64,
}

#[derive(Default)]
pub(super) struct Evidence<'a> {
    pub units: BTreeMap<&'a str, Beneficiaries>,
    pub enemies: Vec<&'a EntityDef>,
    pub town_under_fire: bool,
    pub ferries: i64,
    pub income: [i64; 4],
}

impl<'a> Evidence<'a> {
    pub fn observe(
        frame: &'a TacticalFrame<'_>,
        config: &OpeningCatalog<'_>,
        harvest: &dyn KnownHarvestJobs,
        scores: &BTreeMap<&str, i64>,
    ) -> Self {
        let mut evidence = Self::default();
        let mut sea = false;
        for enemy in frame.enemies.items() {
            let Some(def) = frame.enemy_definition(enemy) else {
                continue;
            };
            sea |= has_tag(def, "ship") || naval_building(def);
            if def.gatherer.is_none()
                && let Some(weapon) = def.combat.as_ref().and_then(|c| c.weapons.first())
            {
                evidence.enemies.push(def);
                evidence.town_under_fire |= frame.home.is_some_and(|home| {
                    distance_sq(home, enemy) <= square(weapon.max_range_milli + 9000)
                });
            }
        }
        for unit in frame.own.items() {
            let Some(def) = frame.definition(unit) else {
                continue;
            };
            let row = evidence.units.entry(&def.id).or_default();
            if unit.is_complete {
                row.fielded += 100
            } else {
                row.sites += 1
            }
            let ship = has_tag(def, "ship");
            sea |= ship || naval_building(def);
            evidence.ferries +=
                i64::from(ship && def.garrison.as_ref().is_some_and(|g| g.capacity > 0));
            row.builders += i64::from(unit.action == Action::Building);
            let Some(gatherer) = &def.gatherer else {
                continue;
            };
            if !matches!(unit.action, Action::Gathering | Action::Returning) {
                continue;
            }
            let kind = harvest
                .job(unit.id)
                .or_else(|| ship.then_some(ResourceType::Food))
                .or_else(|| {
                    if unit.action != Action::Gathering {
                        return None;
                    }
                    frame
                        .resources
                        .reports()
                        .chain(frame.own.items().iter().copied())
                        .filter_map(|node| {
                            let distance = distance_sq(unit, node);
                            let kind = frame
                                .definition(node)?
                                .resource_node
                                .as_ref()?
                                .resource_type;
                            (distance <= square(1800)
                                && node.resource_remaining.unwrap_or_default() > 0)
                                .then_some((distance, node.id, kind))
                        })
                        .min_by_key(|&(distance, id, _)| (distance, id))
                        .map(|(_, _, kind)| kind)
                });
            if let Some(kind) = kind {
                let i = resource_index(kind);
                row.crews[i] += 1;
                evidence.income[i] += i64::from(
                    gatherer
                        .gather_per_tick_milli
                        .get(resource_key(kind))
                        .copied()
                        .unwrap_or(0),
                );
            }
        }
        evidence.income = evidence.income.map(|n| n * 3 / 4);
        let space = frame.view.population_cap - frame.view.population;
        for def in frame.view.resolved_defs.values().filter(|d| {
            d.cost.is_some()
                && !config.disabled.contains(d.id.as_str())
                && age_rank(d.age) <= age_rank(frame.view.age)
        }) {
            let row = evidence.units.entry(&def.id).or_default();
            if def.kind == EntityKind::Unit && sea && has_tag(def, "ship") {
                row.planned = if def.gatherer.is_some() || def.combat.is_some() {
                    70
                } else if evidence.ferries > 0 {
                    50
                } else {
                    15
                };
            } else if def.kind == EntityKind::Building && (!naval_building(def) || sea) {
                let owned = row.fielded != 0 || row.sites != 0;
                let farm = def.resource_node.as_ref().is_some_and(|n| n.is_farm);
                row.future_builds = if has_tag(def, "age_landmark") || has_tag(def, "wonder") {
                    if owned { 0 } else { 25 }
                } else if farm {
                    (frame.workers.len() as i64 * 12).min(300)
                } else if has_tag(def, "house") {
                    if frame.view.population_cap >= 200 {
                        0
                    } else if space < 15 {
                        175
                    } else {
                        50
                    }
                } else if has_tag(def, "defense") {
                    if evidence.town_under_fire { 125 } else { 35 }
                } else if has_tag(def, "landmark") || has_tag(def, "unique_building") {
                    if owned { 0 } else { 35 }
                } else if row.fielded > 0 {
                    25
                } else {
                    50
                };
                if farm && row.fielded == 0 && frame.workers.len() >= 4 {
                    row.planned = 100;
                }
            }
        }
        let options = scores.iter().filter(|(id, _)| {
            !config.disabled.contains(**id) && frame.view.resolved_defs.contains_key(**id)
        });
        if let Some(peak) = options.clone().map(|(_, s)| *s).max() {
            let wave = options.filter(|(_, s)| **s > peak - 12);
            let total: i64 = wave.clone().map(|(_, s)| s - peak + 12).sum();
            for (id, score) in wave {
                let def = &frame.view.resolved_defs[*id];
                evidence.units.entry(&def.id).or_default().planned =
                    round_ratio(300 * (score - peak + 12), total);
            }
        }
        evidence
    }
}
