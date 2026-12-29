use std::collections::BTreeMap;

use empire_contracts::generated::{
    CityNeed, DesktopCampState, NeedGap, ResidentCounts, ResidentState, ResourceType, Vec2i,
    WorkPriority, WorkersView, WorkplaceOutput, WorkplaceStopReason,
};

use super::{House, Resident, Residents, Workplace};
use crate::{
    engine::{PlayerView, VisibleEntityView, World},
    mechanics,
};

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

/// Report only an actual market-street relocation, not a census reassignment
/// after demolition. Consumers must still check the home and job are current.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HomeMove {
    pub tick: u32,
    pub origin: u32,
    pub home: u32,
    pub job: u32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct JobDefaults {
    pub slots: i32,
    pub priority: WorkPriority,
    pub resource: ResourceType,
}

#[derive(Clone, Debug, Default, PartialEq)]
pub struct CityEntityView {
    pub workers: Option<WorkersView>,
    /// The host uses this content limit to offer legal changes to the current slot count.
    pub max_worker_slots: Option<i32>,
    pub defaults: Option<JobDefaults>,
    pub output: Option<WorkplaceOutput>,
    pub stop_reason: Option<WorkplaceStopReason>,
    pub residents: Option<i32>,
    pub capacity: Option<i32>,
    pub population_support: Option<i32>,
    pub house_tier: Option<i32>,
    pub market_receipt: Option<empire_contracts::generated::MarketReceipt>,
    pub receipt_steps: Option<i32>,
    pub recovery_ticks: Option<u32>,
    pub census: Option<(u32, Option<&'static str>)>,
    pub unmet_needs: Option<Vec<CityNeed>>,
    pub resident_state: Option<ResidentState>,
    pub draft_group_id: Option<i32>,
    pub home: Option<u32>,
    pub job: Option<u32>,
    pub blocked: bool,
    pub away: bool,
    pub last_move: Option<HomeMove>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize)]
pub struct HousingTags {
    pub market: String,
    pub defenses: Vec<String>,
    pub home: String,
    pub center: String,
}

#[derive(Clone, Debug, PartialEq)]
pub struct CityPlayerView {
    pub quarters: super::QuarterView,
    pub wood_rebuild: bool,
    pub relief_wood_gold: Option<i32>,
    /// Content recipes only. No resource sites, visibility or mutable stock.
    pub extraction: std::sync::Arc<BTreeMap<String, super::veins::Extraction>>,
    pub prosperity: i32,
    pub need_gaps: Vec<NeedGap>,
    pub resident_counts: ResidentCounts,
    pub workforce_target: Option<i32>,
    pub market_radius_milli: i32,
    pub protection_radius_milli: i32,
    pub food_threshold: i32,
    pub housing_tags: std::sync::Arc<HousingTags>,
}

pub(crate) struct WorkerObservation {
    pub state: ResidentState,
    pub job: Option<u32>,
    pub draft_group_id: Option<i32>,
}

/// A seat's actors and all three city tables are in ID order. Keep one
/// cursor per table; a hand-built or reordered view can still seek backwards.
fn in_order<'a, T>(rows: &'a super::ByEntity<T>) -> impl FnMut(u32) -> Option<&'a T> {
    let mut remaining = rows.iter();
    let mut next = remaining.next();
    let mut last = 0;
    move |id| {
        if id < last {
            return rows.get(&id);
        }
        last = id;
        while next.is_some_and(|(&key, _)| key < id) {
            next = remaining.next();
        }
        next.and_then(|(&key, value)| (key == id).then_some(value))
    }
}

impl Residents {
    /// Movement only needs the worker's state and reservation, not a HUD projection.
    pub(crate) fn resident_status(&self, id: u32) -> Option<(ResidentState, Option<u32>)> {
        self.people
            .get(&id)
            .map(|person| (person.state, person.job))
    }

    pub fn entity_view(&self, id: u32) -> CityEntityView {
        let home = self.homes.get(&id);
        let occupants = home.map_or(0, |_| {
            self.people.values().filter(|p| p.home == Some(id)).count() as i32
        });
        self.describe(self.jobs.get(&id), home, self.people.get(&id), occupants)
    }

    /// Only materialize HUD rows for places in the seat's actual observation.
    /// A sheltered person missing from the actor list still occupies a bed.
    pub(crate) fn observe_owned(
        &self,
        seat: &PlayerView,
        mut visit: impl FnMut(&VisibleEntityView, Option<WorkerObservation>),
    ) -> BTreeMap<u32, CityEntityView> {
        let mut worker = in_order(&self.people);
        let mut home = in_order(&self.homes);
        let mut job = in_order(&self.jobs);
        let mut places = BTreeMap::new();
        let mut has_homes = false;
        for e in &seat.own_entities {
            let person = worker(e.id);
            visit(
                e,
                person.map(|p| WorkerObservation {
                    state: p.state,
                    job: p.job,
                    draft_group_id: p.draft.map(|(group, _)| group),
                }),
            );
            let (post, house) = (job(e.id), home(e.id));
            if post.is_some() || house.is_some() {
                has_homes |= house.is_some();
                places.insert(e.id, self.describe(post, house, person, 0));
            }
        }
        if has_homes {
            for id in self.people.values().filter_map(|p| p.home) {
                if let Some(n) = places.get_mut(&id).and_then(|p| p.residents.as_mut()) {
                    *n += 1;
                }
            }
        }
        places
    }

    fn describe(
        &self,
        job: Option<&Workplace>,
        home: Option<&House>,
        person: Option<&Resident>,
        occupants: i32,
    ) -> CityEntityView {
        let mut view = CityEntityView::default();
        if let Some(job) = job {
            let recipe = self.rules.workplaces[&job.def_id];
            view.max_worker_slots = Some(recipe.max_slots);
            view.defaults = Some(JobDefaults {
                slots: recipe.slots,
                priority: recipe.priority,
                resource: recipe.resource,
            });
            view.workers = Some(WorkersView {
                assigned: job.assigned,
                slots: job.slots,
                priority: job.priority,
            });
            view.output = Some(job.output);
            view.stop_reason = job.stop_reason;
        }
        if let Some(home) = home {
            view.residents = Some(occupants);
            view.capacity = Some(self.rules.tiers[home.tier].capacity);
            view.house_tier = Some(home.tier as i32 + 1);
            view.market_receipt = home.receipt.clone();
            view.receipt_steps = home.receipt_steps;
            view.recovery_ticks = Some(home.birth_ticks);
            view.census = home.census;
            view.unmet_needs = Some(home.needs.clone());
        }
        if let Some(person) = person {
            view.resident_state = Some(person.state);
            view.draft_group_id = person.draft.map(|(group, _)| group);
            view.home = person.home;
            view.job = person.job;
            view.blocked = person.blocked;
            view.away = person.working_elsewhere || person.auto_foundation.is_some();
            view.last_move = person
                .last_move
                .filter(|m| person.home == Some(m.home) && person.job == Some(m.job));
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
            quarters: Default::default(),
            wood_rebuild: false,
            relief_wood_gold: None,
            extraction: self.extraction.clone(),
            housing_tags: self.housing_tags.clone(),
            market_radius_milli: self.rules.market_radius_milli,
            protection_radius_milli: self.rules.protection_radius_milli,
            food_threshold: self.rules.food_threshold,
            prosperity: (tier + needs + population) as i32,
            need_gaps,
            resident_counts,
            workforce_target: self.workforce_target(owner),
        }
    }
}
