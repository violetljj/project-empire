use std::collections::BTreeMap;

use empire_contracts::generated::{
    CityNeed, DesktopCampState, NeedGap, ResidentCounts, ResidentState, Vec2i, WorkersView,
    WorkplaceOutput, WorkplaceStopReason,
};

use super::Residents;
use crate::{engine::World, mechanics};

impl World {
    pub fn packable_building_ids(&self, owner: i32) -> impl Iterator<Item = &str> {
        mechanics::rules(self, owner)
            .and_then(|rules| rules.mechanics.packable.as_ref())
            .into_iter()
            .flat_map(|rule| {
                rule.recipes
                    .iter()
                    .map(|recipe| recipe.building_def_id.as_str())
            })
    }

    pub fn camp_views(
        &self,
        viewer: i32,
        visible: impl Fn(u32) -> bool,
    ) -> Vec<(u32, DesktopCampState, Vec<Vec2i>)> {
        mechanics::packable::views(self, viewer, visible)
    }

    pub fn slaughter_choices(&self, owner: i32) -> BTreeMap<u32, Vec<i32>> {
        mechanics::herd::slaughter_choices(self, owner)
    }
}

#[derive(Clone, Debug, Default, PartialEq)]
pub struct CityEntityView {
    pub workers: Option<WorkersView>,
    /// The host uses this content limit to offer legal changes to the current slot count.
    pub max_worker_slots: Option<i32>,
    pub output: Option<WorkplaceOutput>,
    pub stop_reason: Option<WorkplaceStopReason>,
    pub residents: Option<i32>,
    pub capacity: Option<i32>,
    pub population_support: Option<i32>,
    pub house_tier: Option<i32>,
    pub market_receipt: Option<empire_contracts::generated::MarketReceipt>,
    pub unmet_needs: Option<Vec<CityNeed>>,
    pub resident_state: Option<ResidentState>,
    pub draft_group_id: Option<i32>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct CityPlayerView {
    pub prosperity: i32,
    pub need_gaps: Vec<NeedGap>,
    pub resident_counts: ResidentCounts,
    pub workforce_target: Option<i32>,
}

impl Residents {
    pub fn entity_view(&self, id: u32) -> CityEntityView {
        let mut view = CityEntityView::default();
        if let Some(job) = self.jobs.get(&id) {
            view.max_worker_slots = Some(self.rules.workplaces[&job.def_id].max_slots);
            view.workers = Some(WorkersView {
                assigned: job.assigned,
                slots: job.slots,
                priority: job.priority,
            });
            view.output = Some(job.output);
            view.stop_reason = job.stop_reason;
        }
        if let Some(home) = self.homes.get(&id) {
            view.residents =
                Some(self.people.values().filter(|p| p.home == Some(id)).count() as i32);
            view.capacity = Some(self.rules.tiers[home.tier].capacity);
            view.house_tier = Some(home.tier as i32 + 1);
            view.market_receipt = home.receipt.clone();
            view.unmet_needs = Some(home.needs.clone());
        }
        if let Some(person) = self.people.get(&id) {
            view.resident_state = Some(person.state);
            view.draft_group_id = person.draft.map(|(group, _)| group);
        }
        view
    }

    pub fn player_view(&self, owner: i32) -> CityPlayerView {
        let mut resident_counts = ResidentCounts {
            idle: 0,
            working: 0,
            hauling: 0,
            drafted: 0,
            sheltered: 0,
        };
        let mut population = 0;
        for p in self.people.values().filter(|p| p.owner == owner) {
            population += 1;
            match p.state {
                ResidentState::Idle => resident_counts.idle += 1,
                ResidentState::Working => resident_counts.working += 1,
                ResidentState::Hauling => resident_counts.hauling += 1,
                ResidentState::Drafted => resident_counts.drafted += 1,
                ResidentState::Sheltered => resident_counts.sheltered += 1,
            }
        }
        let mut houses = 0_i64;
        let mut tier_steps = 0_i64;
        let mut missing = [0_i32; 3];
        for home in self.homes.values().filter(|home| home.owner == owner) {
            houses += 1;
            tier_steps += home.tier as i64;
            for &need in &home.needs {
                missing[need as usize] += 1;
            }
        }
        let weights = &self.rules.prosperity;
        let tier = i64::from(weights.tier_weight) * tier_steps / (houses * 2).max(1);
        let satisfied = houses * 3 - missing.iter().map(|&n| i64::from(n)).sum::<i64>();
        let needs = i64::from(weights.needs_weight) * satisfied / (houses * 3).max(1);
        let population = i64::from(weights.population_weight)
            * i64::from(population.min(weights.target_population))
            / i64::from(weights.target_population);
        let need_gaps = [CityNeed::Food, CityNeed::Market, CityNeed::Protection]
            .into_iter()
            .zip(missing)
            .filter(|(_, houses)| *houses > 0)
            .map(|(need, houses)| NeedGap { need, houses })
            .collect();
        CityPlayerView {
            prosperity: (tier + needs + population) as i32,
            need_gaps,
            resident_counts,
            workforce_target: self.workforce_target(owner),
        }
    }
}
