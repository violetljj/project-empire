#[path = "military_orders.rs"]
mod military_orders;
#[path = "repair_orders.rs"]
mod repairs;

use super::battlefield::distance_sq;
use super::harvest_sources::inspect_sources;
use super::opening_economy;
use super::resource_priorities::ceil_quotient;
use super::scout_memory::position;
use super::{
    CountdownPlan, GatherDemand, HarvestAssignmentInput, HarvestAssignments, HarvestRoutes,
    HarvestSafety, HarvestSource, KnownHarvestJobs, OrderBudget, TacticalFrame, WildlifeRoutes,
};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    AgeId, EntityActionState as Action, EntityDef, ResourceType, SimCommand,
};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default, serde::Deserialize, serde::Serialize)]
pub struct EconomyManager {
    military_orders: military_orders::MilitaryOrders,
    assignments: HarvestAssignments,
    safety: HarvestSafety,
    #[serde(skip)]
    routes: HarvestRoutes,
    depots: BTreeSet<u32>,
    openings: BTreeMap<u32, u32>,
    repair_targets: BTreeMap<u32, u32>,
    observed_tick: Option<u32>,
    short_of_food_since: Option<u32>,
    minimum_food_crew: usize,
}

impl EconomyManager {
    pub(super) fn capture_save(&self) -> Self {
        Self {
            military_orders: self.military_orders.clone(),
            assignments: self.assignments.clone(),
            safety: self.safety.capture_save(),
            routes: HarvestRoutes::default(),
            depots: self.depots.clone(),
            openings: self.openings.clone(),
            repair_targets: self.repair_targets.clone(),
            observed_tick: self.observed_tick,
            short_of_food_since: self.short_of_food_since,
            minimum_food_crew: self.minimum_food_crew,
        }
    }

    pub(super) fn extra_yard<'a>(
        &self,
        frame: &'a TacticalFrame<'_>,
        budget: &OrderBudget<'_>,
        config: &super::opening_plan::OpeningCatalog<'_>,
    ) -> Option<&'a EntityDef> {
        self.military_orders.expansion(frame, budget, config)
    }
    pub fn jobs(&self) -> &HarvestAssignments {
        &self.assignments
    }

    pub fn observe_sources<'a>(&mut self, frame: &'a TacticalFrame<'_>) -> Vec<HarvestSource<'a>> {
        let tick = frame.view.tick;
        if self.observed_tick != Some(tick) {
            self.openings.retain(|_, until| *until > tick);
            for &site in frame.own.items() {
                if site.is_complete
                    && frame.definition(site).is_some_and(|def| {
                        def.drop_off_resources
                            .as_ref()
                            .is_some_and(|types| !types.is_empty())
                    })
                    && self.depots.insert(site.id)
                    && self.observed_tick.is_some()
                {
                    self.openings.insert(site.id, tick + 280);
                }
            }
            self.safety.observe(frame);
            self.observed_tick = Some(tick);
        }
        inspect_sources(frame, &self.safety, &mut self.routes)
    }

    pub fn start_crew(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        buildings: &[&EntityDef],
        sources: &[HarvestSource<'_>],
    ) {
        opening_economy::start_crew(frame, budget, buildings, sources, &mut self.assignments);
    }

    pub fn housing<'a>(
        &self,
        frame: &TacticalFrame<'_>,
        buildings: &[&'a EntityDef],
    ) -> Option<&'a EntityDef> {
        opening_economy::housing(frame, buildings)
    }

    pub fn gather(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        demand: &GatherDemand,
        sources: &[HarvestSource<'_>],
        takeover: bool,
        campaign_screen: bool,
    ) {
        self.military_orders.observe(frame, budget.commands());
        let new_depots = self.openings.keys().copied().collect();
        self.assignments.assign(
            frame,
            budget,
            HarvestAssignmentInput {
                demand,
                sources,
                new_depots: &new_depots,
                minimum_food_crew: self.minimum_food_crew,
                safety: &self.safety,
                takeover,
                campaign_screen,
            },
        );
    }

    pub fn repair(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        crisis: Option<&CountdownPlan<'_>>,
    ) {
        repairs::repair(
            frame,
            budget,
            crisis,
            &self.assignments,
            &mut self.repair_targets,
        );
    }

    pub fn food_security<'a>(
        &mut self,
        frame: &'a TacticalFrame<'a>,
        budget: &mut OrderBudget<'_>,
        buildings: &[&'a EntityDef],
        sources: &[HarvestSource<'a>],
    ) -> Option<(&'a EntityDef, &'a Unit)> {
        self.minimum_food_crew = 0;
        let worker = frame.workers.first().and_then(|w| frame.definition(w));
        let price = worker
            .and_then(|d| d.cost.as_ref())
            .map_or(0, |cost| cost.food);
        let recover_payments = if self.short_of_food_since.is_none() {
            2
        } else {
            4
        };
        let opening = frame.home.is_none()
            || frame.rules.micro_depth < 2
            || frame.view.age == AgeId::Dark
            || frame.workers.len() < 12;
        if opening || price == 0 || frame.view.resources.food >= recover_payments * price {
            self.short_of_food_since = None;
            return None;
        }
        let worker = worker?;
        let gatherer = worker.gatherer.as_ref()?;
        let rate = i64::from(*gatherer.gather_per_tick_milli.get("food")?);
        if rate == 0 {
            return None;
        }
        let since = *self.short_of_food_since.get_or_insert(frame.view.tick);
        if i64::from(frame.view.tick - since)
            < ceil_quotient(1000 * i64::from(gatherer.carry_capacity), rate)
        {
            return None;
        }
        let centers = frame
            .own
            .items()
            .iter()
            .filter(|site| {
                site.is_complete
                    && frame
                        .definition(site)
                        .and_then(|def| def.production.as_ref())
                        .is_some_and(|production| production.can_advance_age)
            })
            .count() as i64;
        let target = ceil_quotient(
            1000 * i64::from(price) * (centers + 1),
            i64::from(worker.train_ticks.max(1)) * rate,
        );
        self.minimum_food_crew = frame.workers.len().div_ceil(3).min(target as usize);
        let farmers: Vec<_> = frame
            .workers
            .iter()
            .copied()
            .filter(|w| {
                matches!(w.action, Action::Gathering | Action::Returning)
                    && self.assignments.job(w.id) == Some(ResourceType::Food)
            })
            .collect();
        if farmers.len() >= self.minimum_food_crew {
            return None;
        }
        let fields: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|site| {
                frame
                    .definition(site)
                    .and_then(|d| d.resource_node.as_ref())
                    .is_some_and(|resource| resource.is_farm)
            })
            .collect();
        let worked: BTreeSet<_> = farmers
            .iter()
            .filter_map(|w| self.assignments.node(w.id))
            .collect();
        let free: BTreeSet<_> = fields
            .iter()
            .filter(|site| {
                site.is_complete
                    && site.resource_remaining.unwrap_or(0) > 0
                    && !worked.contains(&site.id)
            })
            .map(|site| site.id)
            .collect();
        if !free.is_empty() {
            self.staff_field(frame, budget, sources, &free);
            return None;
        }
        if fields.iter().any(|site| !site.is_complete) {
            return None;
        }
        let farm = buildings
            .iter()
            .copied()
            .find(|d| d.resource_node.as_ref().is_some_and(|r| r.is_farm))?;
        farm.cost.as_ref().filter(|cost| budget.can_afford(cost))?;
        Some((farm, frame.home?))
    }

    fn staff_field(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        sources: &[HarvestSource<'_>],
        free: &BTreeSet<u32>,
    ) {
        let wildlife = WildlifeRoutes::observe(frame);
        let mut best = None;
        for &worker in &frame.workers {
            if !matches!(worker.action, Action::Gathering | Action::Idle)
                || self.assignments.job(worker.id) == Some(ResourceType::Food)
                || !budget.available(worker.id)
            {
                continue;
            }
            for site in sources
                .iter()
                .filter(|s| s.farm && free.contains(&s.node.id))
            {
                let score = distance_sq(worker, site.node)
                    + if worker.action == Action::Idle {
                        0
                    } else {
                        4500_i128.pow(2)
                    };
                let from = position(worker);
                let to = position(site.node);
                if best.is_none_or(|(_, _, current)| score < current)
                    && frame.safe_leg(&from, &to)
                    && wildlife.lane_open(&from, &to, 600)
                {
                    best = Some((worker, site, score));
                }
            }
        }
        if let Some((worker, site, _)) = best
            && budget.issue(
                SimCommand::Gather {
                    player_id: frame.view.player_id,
                    entity_ids: vec![worker.id],
                    resource_entity_id: site.node.id,
                    queued: None,
                },
                None,
            )
        {
            self.assignments.remember(worker, site, frame.view.tick);
        }
    }
}
