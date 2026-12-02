use super::{OpeningResearch, evidence::Evidence, hooks, modifiers, round_ratio};
use crate::ai::{
    KnownHarvestJobs, OrderBudget, TacticalFrame, has_tag,
    opening_plan::{OpeningCatalog, center},
    resource_priorities::{ceil_quotient, resource_parts},
};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{AgeDef, EntityDef, ResourceBundle, SIM_TPS, TechDef};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Scope {
    All,
    Military,
    Signature,
}

pub(super) struct Choice<'a> {
    pub(super) tech: &'a TechDef,
    pub(super) score: i64,
    pub(super) cost: ResourceBundle,
}
impl Choice<'_> {
    fn priority(&self) -> (std::cmp::Reverse<i64>, i32, &str) {
        (
            std::cmp::Reverse(self.score),
            self.tech.research_ticks,
            &self.tech.id,
        )
    }
}

pub(super) struct ResearchValues<'a, 'b, 'world> {
    evidence: Evidence<'b>,
    frame: &'b TacticalFrame<'world>,
    catalog: &'b OpeningCatalog<'a>,
    price_factor: i64,
    estimates: BTreeMap<(&'a str, bool), (i64, [i64; 4])>,
}

impl<'a, 'b, 'world> ResearchValues<'a, 'b, 'world> {
    pub(super) fn new(
        frame: &'b TacticalFrame<'world>,
        catalog: &'b OpeningCatalog<'a>,
        harvest: &dyn KnownHarvestJobs,
        scores: &BTreeMap<&str, i64>,
    ) -> Self {
        Self {
            evidence: Evidence::observe(frame, catalog, harvest, scores),
            price_factor: hooks::prices(frame, catalog),
            estimates: BTreeMap::new(),
            frame,
            catalog,
        }
    }

    pub(super) fn choices(
        &mut self,
        research: &OpeningResearch,
        host: &EntityDef,
        budget: &OrderBudget<'_>,
        reserve: Option<&AgeDef>,
        scope: Scope,
        affordable: &impl Fn(&ResourceBundle) -> bool,
    ) -> Vec<Choice<'a>> {
        let signature = scope == Scope::Signature;
        let military_only = scope == Scope::Military;
        if self.catalog.disabled.contains(host.id.as_str()) {
            return Vec::new();
        }
        let unique = self.catalog.nation.map(|n| &n.unique_technologies);
        let completed = &self.frame.view.researched_tech_ids;
        let mut result = Vec::new();
        for &tech in &self.catalog.techs {
            let special = unique.is_some_and(|ids| ids.contains(&tech.id));
            if signature && !special {
                continue;
            }
            let hosted = tech.researched_at_ids.contains(&host.id)
                || host
                    .production
                    .as_ref()
                    .is_some_and(|p| p.researchable_ids.contains(&tech.id))
                || special
                    && has_tag(host, "castle")
                    && tech
                        .researched_at_ids
                        .iter()
                        .all(|id| self.catalog.disabled.contains(id.as_str()));
            if !hosted
                || completed.contains(&tech.id)
                || !tech
                    .requires_tech_ids
                    .iter()
                    .all(|id| completed.contains(id))
                || research.active.values().any(|o| {
                    o.id == tech.id
                        || tech.exclusive_group.is_some()
                            && o.exclusive_group == tech.exclusive_group
                })
                || tech.exclusive_group.as_ref().is_some_and(|g| {
                    self.catalog
                        .techs
                        .iter()
                        .any(|t| t.exclusive_group.as_ref() == Some(g) && completed.contains(&t.id))
                })
            {
                continue;
            }
            let cost = hooks::discounted(&tech.cost, self.price_factor);
            if !affordable(&cost) {
                continue;
            }
            let (mut value, extra) = *self
                .estimates
                .entry((&tech.id, military_only))
                .or_insert_with(|| {
                    let (points, extra) =
                        modifiers::modifiers(self.frame, &self.evidence, tech, military_only);
                    let mut value = points * hooks::SCALE
                        + tech
                            .hooks
                            .iter()
                            .map(|h| {
                                hooks::value(self.frame, self.catalog, &self.evidence, tech, h)
                            })
                            .sum::<i64>();
                    if !military_only
                        && tech
                            .unlocks_entity_ids
                            .iter()
                            .any(|id| !self.catalog.disabled.contains(id.as_str()))
                    {
                        value += 100 * hooks::SCALE
                    }
                    if special {
                        value = (value * 5 / (4 * hooks::SCALE)) * hooks::SCALE
                    }
                    (value, extra)
                });
            if signature {
                value = value.max(100 * hooks::SCALE)
            }
            if value <= 0
                || reserve.is_some_and(|age| {
                    !keeps_age_timing(budget, age, host, tech, &cost, self.evidence.income, extra)
                })
            {
                continue;
            }
            let busy = !self.evidence.enemies.is_empty()
                && host
                    .production
                    .as_ref()
                    .is_some_and(|p| !p.trainable_ids.is_empty());
            let horizon = i64::from(SIM_TPS) * if busy { 60 } else { 180 };
            let price: i64 = resource_parts(&cost).iter().sum();
            result.push(Choice {
                tech,
                score: round_ratio(
                    value * 100 * horizon,
                    hooks::SCALE * (100 + price) * (horizon + i64::from(tech.research_ticks)),
                ),
                cost,
            });
        }
        result.sort_by(|a, b| a.priority().cmp(&b.priority()));
        let mut groups = BTreeSet::new();
        result.retain(|c| {
            c.tech
                .exclusive_group
                .as_ref()
                .is_none_or(|g| groups.insert(g))
        });
        result
    }

    pub(super) fn best(
        &mut self,
        research: &OpeningResearch,
        hosts: &[&Unit],
        budget: &OrderBudget<'_>,
        reserve: Option<&AgeDef>,
        signature: bool,
        affordable: impl Fn(&ResourceBundle) -> bool,
    ) -> Option<(u32, Choice<'a>)> {
        let mut visited = BTreeSet::new();
        let mut best: Option<(u32, Choice<'_>)> = None;
        for &host in hosts {
            if research.uses(host.id) || !budget.available(host.id) || !visited.insert(&host.def_id)
            {
                continue;
            }
            let def = self.frame.definition(host)?;
            if let Some(candidate) = self
                .choices(
                    research,
                    def,
                    budget,
                    reserve,
                    if signature {
                        Scope::Signature
                    } else {
                        Scope::All
                    },
                    &affordable,
                )
                .into_iter()
                .next()
                && best
                    .as_ref()
                    .is_none_or(|(_, c)| candidate.priority() < c.priority())
            {
                best = Some((host.id, candidate));
            }
        }
        best
    }
}

fn keeps_age_timing(
    budget: &OrderBudget<'_>,
    age: &AgeDef,
    host: &EntityDef,
    tech: &TechDef,
    cost: &ResourceBundle,
    income: [i64; 4],
    extra: [i64; 4],
) -> bool {
    let duration = i64::from(tech.research_ticks);
    let (mut current, mut after) = (0, if center(Some(host)) { duration } else { 0 });
    for i in 0..4 {
        let charge = resource_parts(&age.advance_cost)[i];
        if charge == 0 {
            continue;
        }
        let stock = resource_parts(budget.funds())[i];
        let short = (charge - stock).max(0) * 1000;
        let paid = (charge + resource_parts(cost)[i] - stock).max(0) * 1000;
        if income[i] == 0 {
            if paid > short {
                return false;
            }
            continue;
        }
        current = current.max(ceil_quotient(short, income[i]));
        let earned = duration * income[i];
        after = after.max(if paid <= earned {
            ceil_quotient(paid, income[i])
        } else if income[i] + extra[i] > 0 {
            duration + ceil_quotient(paid - earned, income[i] + extra[i])
        } else {
            return false;
        });
    }
    after <= current
}
