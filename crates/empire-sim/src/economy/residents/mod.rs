//! Household membership and reserved workplaces in desktop matches.
mod assignment;
mod birth_pacing;
mod config;
mod draft;
mod foundations;
mod hash;
mod idle_walk;
mod logistics;
mod population;
mod quarters;
mod relief;
#[cfg(test)]
mod tests;
pub mod veins;
mod views;

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    CityNeed, EntityActionState as Action, EntityDef, ResidentState, ResourceType, SimCommand,
    SimCommandDraftRole, WorkPriority, WorkplaceOutput, WorkplaceStopReason,
};

use crate::{
    content::ContentRegistry,
    engine::{ByEntity, EngineError, Entity, World},
};

use super::{city::reject, gathering::has_tag};
use config::ResidentRules;
use logistics::Delivery;

/// A household's beds bound its births. Its contribution to the *town* can
/// additionally include non-resident places. Never replace an entire military
/// dormitory with three beds, nor count a house's legacy ten places twice.
fn support(beds: i32, def: &EntityDef, base: &EntityDef, company_tag: Option<&str>) -> i32 {
    let Some(tag) = company_tag else { return beds };
    if has_tag(def, tag) {
        return beds.max(def.population_provided);
    }
    beds.saturating_add(
        def.population_provided
            .saturating_sub(base.population_provided),
    )
    .max(0)
}

pub use quarters::QuarterView;
pub use views::{CityEntityView, CityPlayerView, HomeMove, HousingTags, JobDefaults};

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Resident {
    owner: i32,
    home: Option<u32>,
    job: Option<u32>,
    auto_foundation: Option<u32>,
    state: ResidentState,
    draft: Option<(i32, SimCommandDraftRole)>,
    blocked: bool,
    working_elsewhere: bool,
    /// A notification, not gameplay state. Never replay a move when loading.
    #[serde(skip)]
    last_move: Option<views::HomeMove>,
    delivery: Delivery,
    stroll: idle_walk::Stroll,
}

impl Resident {
    fn new(owner: i32, home: Option<u32>) -> Self {
        Self {
            owner,
            home,
            job: None,
            auto_foundation: None,
            state: ResidentState::Idle,
            draft: None,
            blocked: false,
            working_elsewhere: false,
            last_move: None,
            delivery: Delivery::default(),
            stroll: idle_walk::Stroll::default(),
        }
    }
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct House {
    owner: i32,
    tier: usize,
    needs: Vec<CityNeed>,
    birth_ticks: u32,
    upgrade_ticks: u32,
    tax_ticks: u32,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    receipt: Option<empire_contracts::generated::MarketReceipt>,
    /// Distance from the cart on the actual unloading street, not a current route.
    #[serde(skip)]
    receipt_steps: Option<i32>,
    /// Last census decision. A full timer is not evidence that a person
    /// could move in. Never used to compute the next decision or saved.
    #[serde(skip)]
    census: Option<(u32, Option<&'static str>)>,
    last_update: u32,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Workplace {
    owner: i32,
    def_id: String,
    slots: i32,
    priority: WorkPriority,
    assigned: i32,
    output: WorkplaceOutput,
    stop_reason: Option<WorkplaceStopReason>,
    // Frame-local counts; consumed before any observer or save.
    #[serde(skip)]
    attendance: assignment::Attendance,
}

pub struct Residents {
    rules: ResidentRules,
    housing_tags: std::sync::Arc<HousingTags>,
    extraction: std::sync::Arc<BTreeMap<String, veins::Extraction>>,
    people: ByEntity<Resident>,
    homes: ByEntity<House>,
    jobs: ByEntity<Workplace>,
    next_draft: i32,
    topology: Option<u64>,
    birth_pacing: BTreeMap<i32, birth_pacing::BirthPacing>,
    crew_watches: BTreeMap<u32, foundations::CrewWatch>,
    lost_timber: BTreeSet<i32>,
    quarters: BTreeMap<i32, quarters::Boroughs>,
}

#[derive(serde::Deserialize, serde::Serialize)]
pub(crate) struct SavedResidents {
    people: BTreeMap<u32, Resident>,
    homes: BTreeMap<u32, House>,
    jobs: BTreeMap<u32, Workplace>,
    next_draft: i32,
    topology: Option<u64>,
    birth_pacing: BTreeMap<i32, birth_pacing::BirthPacing>,
    #[serde(default)]
    crew_watches: BTreeMap<u32, foundations::CrewWatch>,
    #[serde(default, skip_serializing_if = "BTreeSet::is_empty")]
    lost_timber: BTreeSet<i32>,
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    quarters: BTreeMap<i32, quarters::Boroughs>,
}

impl Residents {
    pub(crate) fn save(&self) -> SavedResidents {
        SavedResidents {
            people: self.people.save(),
            homes: self.homes.save(),
            jobs: self.jobs.save(),
            next_draft: self.next_draft,
            topology: self.topology,
            birth_pacing: self.birth_pacing.clone(),
            crew_watches: self.crew_watches.clone(),
            lost_timber: self.lost_timber.clone(),
            quarters: self.quarters.clone(),
        }
    }

    pub(crate) fn restore(&mut self, saved: SavedResidents) {
        self.people = ByEntity::from_map(saved.people);
        self.homes = ByEntity::from_map(saved.homes);
        self.jobs = ByEntity::from_map(saved.jobs);
        self.next_draft = saved.next_draft;
        self.topology = saved.topology;
        self.birth_pacing = saved.birth_pacing;
        self.crew_watches = saved.crew_watches;
        self.lost_timber = saved.lost_timber;
        self.quarters = saved.quarters;
    }

    pub fn new(registry: &ContentRegistry) -> Result<Self, EngineError> {
        let rules = ResidentRules::from_registry(registry)?;
        let extraction = rules
            .workplaces
            .iter()
            .filter_map(|(id, recipe)| {
                let def: EntityDef =
                    serde::Deserialize::deserialize(registry.raw_entity(id)?).ok()?;
                let plan = veins::Extraction::new(&def, recipe)?;
                Some((id.clone(), plan))
            })
            .collect();
        Ok(Self {
            extraction: std::sync::Arc::new(extraction),
            housing_tags: std::sync::Arc::new(HousingTags {
                market: rules.market_tag.clone(),
                defenses: rules.protection_tags.clone(),
                home: rules.house_tag.clone(),
                center: rules.town_center_tag.clone(),
            }),
            rules,
            people: ByEntity::default(),
            homes: ByEntity::default(),
            jobs: ByEntity::default(),
            next_draft: 1,
            topology: None,
            birth_pacing: BTreeMap::new(),
            crew_watches: BTreeMap::new(),
            lost_timber: BTreeSet::new(),
            quarters: BTreeMap::new(),
        })
    }

    pub fn is_town_center(&self, building: &EntityDef) -> bool {
        has_tag(building, &self.rules.town_center_tag)
    }

    pub fn resident_def_id(&self) -> &str {
        &self.rules.resident_def_id
    }

    pub(crate) fn workplace_kinds(&self) -> impl Iterator<Item = (&str, ResourceType)> {
        self.rules
            .workplaces
            .iter()
            .map(|(id, rule)| (id.as_str(), rule.resource))
    }

    pub(super) fn manages(&self, actor: &Entity) -> bool {
        actor.def_id == self.rules.resident_def_id || self.people.contains_key(&actor.id)
    }

    pub fn blocks_training(&self, building: &EntityDef, unit: &str) -> bool {
        self.is_town_center(building) && unit == self.resident_def_id()
    }

    pub(super) fn shelter_settings(&self) -> super::shelter::ShelterSettings {
        super::shelter::ShelterSettings {
            scan: self.rules.shelter_scan_ticks,
            calm: self.rules.shelter_calm_ticks,
            danger: self.rules.threat_radius_milli,
            release: self.rules.release_radius(),
            check_posts: self.rules.shelter_release_radius_milli.is_some(),
            search: self.rules.shelter_search_radius_milli,
        }
    }

    pub(crate) fn reserved_workplace(&self, worker: u32) -> Option<u32> {
        self.people.get(&worker)?.job
    }

    pub(super) fn seeks_shelter(&self, id: u32) -> bool {
        self.people
            .get(&id)
            .is_some_and(|person| person.draft.is_none())
    }

    pub(super) fn is_threat(&self, def: &EntityDef) -> bool {
        has_tag(def, &self.rules.threat_tag)
    }

    pub fn house_support(&self, id: u32, def: &EntityDef, base: &EntityDef) -> Option<i32> {
        self.house_capacity(id)
            .map(|beds| support(beds, def, base, self.rules.company_housing_tag.as_deref()))
    }

    pub fn house_capacity(&self, id: u32) -> Option<i32> {
        self.homes
            .get(&id)
            .map(|home| self.rules.tiers[home.tier].capacity)
    }

    fn advance(&mut self, world: &mut World) -> bool {
        let scan = world.tick.is_multiple_of(self.rules.settlement_scan_ticks);
        let topology_changed = self.topology != Some(world.building_topology_version);
        let mut population_changed = topology_changed;
        if scan || topology_changed {
            self.topology = Some(world.building_topology_version);
            self.discover(world);
            population_changed |= self.grow_homes(world);
            self.crew_foundations(world);
            self.assign(world);
            self.send_repair_crews(world);
            self.walk_idle_residents(world);
        }
        // discover already prunes before assigning posts. Between scans, do
        // that work in the same ascending-ID pass as delivery and attendance.
        let mut shift = logistics::Shift::new(&self.rules);
        shift.quarters = Some(&self.quarters);
        self.people.retain(|&id, person| {
            let Some(actor) = world
                .entities
                .get(id)
                .filter(|e| alive(e) && e.owner_id == person.owner)
            else {
                return false;
            };
            if person
                .auto_foundation
                .is_some_and(|site| !foundations::building(actor, site))
            {
                person.auto_foundation = None;
            }
            person.blocked = false;
            person.working_elsewhere = false;
            let post = person
                .job
                .and_then(|site| self.jobs.get_mut(&site).map(|job| (site, job)));
            if person.draft.is_some() {
                person.state = ResidentState::Drafted;
            } else if sheltering(actor) {
                person.state = ResidentState::Sheltered;
            } else if matches!(actor.action, Action::Building | Action::Repairing)
                || (person.job.is_some() && ordered_elsewhere(actor))
            {
                // Reserve the post, but never restart delivery before the player's order finishes.
                person.state = ResidentState::Working;
                person.working_elsewhere = true;
                person.delivery.interrupt(world, id);
            } else if person.job.is_some() && ordered_move(actor) {
                // Pause the job, not the actor. interrupt() can clear the new
                // route when the worker was already walking to a dock.
                person.state = ResidentState::Working;
                person.working_elsewhere = true;
            } else if let Some((site_id, job)) = post.as_ref() {
                (person.state, person.blocked) =
                    person
                        .delivery
                        .step(world, id, *site_id, &job.def_id, &mut shift);
            } else {
                person.state = ResidentState::Idle;
            }
            if let Some((_, job)) = post {
                job.attendance.record(person);
            }
            true
        });
        // Decide after assignment and player orders, not from yesterday's
        // workplace or the previous tick's stale Working status.
        if scan && (world.tick / self.rules.settlement_scan_ticks).is_multiple_of(20) {
            self.settle_workers(world);
        }
        self.publish_outputs();
        if world.tick > 0
            && world
                .tick
                .is_multiple_of(empire_contracts::generated::SIM_TPS)
        {
            self.review_quarters(world);
        }
        population_changed
    }
}

// The march planner sets the goal on dispatch, even when a clipped
// starting hull delays the route. Delivery clears the goal before walking,
// and a completed march switches to Idle even if it retains a formation slot.
fn ordered_move(actor: &Entity) -> bool {
    actor.action == Action::Moving
        && actor.march_goal.is_some()
        && actor.target_entity_id.is_none()
        && actor.attack_move_target.is_none()
        && actor.guard_target_id.is_none()
        && actor.gather_target_id.is_none()
        && actor.drop_off_target_id.is_none()
}

fn alive(entity: &Entity) -> bool {
    entity.action != Action::Dead && entity.hp > 0
}

fn sheltering(entity: &Entity) -> bool {
    entity.garrison_order.is_some() || entity.garrisoned_in_id.is_some()
}

fn ordered_elsewhere(actor: &Entity) -> bool {
    // March goals survive arrival for formation facing; only the live route owns movement.
    (actor.action == Action::Moving && actor.march_goal.is_some() && !actor.waypoints.is_empty())
        || !actor.command_queue.is_empty()
}

pub(super) fn step(world: &mut World) {
    let Some(mut city) = world.residents.take() else {
        return;
    };
    let changed = city.advance(world);
    world.residents = Some(city);
    if changed {
        world.recompute_populations();
    }
}

pub(super) fn after_shelter(world: &mut World) {
    let Some(city) = &mut world.residents else {
        return;
    };
    for (&owner, pacing) in &mut city.birth_pacing {
        if world.players[&owner]
            .last_war_contact
            .values()
            .any(|&at| at == world.tick as i32)
        {
            pacing.reset_calm();
        }
    }
    let mut attendance_changed = false;
    city.people.retain(|&id, person| {
        let Some(actor) = world
            .entities
            .get(id)
            .filter(|actor| alive(actor) && actor.owner_id == person.owner)
        else {
            attendance_changed |= person.job.is_some();
            return false;
        };
        if person.draft.is_none() && sheltering(actor) {
            attendance_changed |= person.state != ResidentState::Sheltered
                || person.blocked
                || person.working_elsewhere;
            person.state = ResidentState::Sheltered;
            person.blocked = false;
            person.working_elsewhere = false;
        } else if person.state == ResidentState::Sheltered {
            attendance_changed = true;
            person.state = ResidentState::Idle;
        }
        true
    });
    if attendance_changed {
        city.refresh_outputs();
    }
}

pub(super) fn command(world: &mut World, command: &SimCommand) -> bool {
    let owner = command.player_id();
    if let SimCommand::Train {
        building_id,
        unit_def_id,
        ..
    } = command
        && let Some(city) = &world.residents
        && world.entities.get(*building_id).is_some_and(|e| {
            e.owner_id == owner && city.blocks_training(world.get_def_for_entity(e), unit_def_id)
        })
    {
        reject(world, owner, "Residents are born in houses");
        return true;
    }
    if !matches!(
        command,
        SimCommand::SetWorkerSlots { .. }
            | SimCommand::SetWorkPriority { .. }
            | SimCommand::Draft { .. }
            | SimCommand::Disband { .. }
    ) {
        return false;
    }
    let Some(mut city) = world.residents.take() else {
        reject(world, owner, "This match does not use resident workplaces");
        return true;
    };
    city.discover(world);
    let accepted = match command {
        SimCommand::SetWorkerSlots {
            building_id, slots, ..
        } => {
            let opened = city
                .jobs
                .get_mut(building_id)
                .filter(|job| {
                    job.owner == owner
                        && (0..=city.rules.workplaces[&job.def_id].max_slots).contains(slots)
                })
                .map(|job| *slots > std::mem::replace(&mut job.slots, *slots));
            if opened == Some(true) {
                city.reset_birth_calm(owner);
            }
            opened.is_some()
        }
        SimCommand::SetWorkPriority {
            building_id,
            priority,
            ..
        } => city
            .jobs
            .get_mut(building_id)
            .filter(|job| job.owner == owner)
            .is_some_and(|job| {
                job.priority = *priority;
                true
            }),
        SimCommand::Draft {
            center,
            radius,
            role,
            ..
        } => city.draft(world, owner, center, *radius, *role),
        SimCommand::Disband { draft_group_id, .. } => city.disband(world, owner, *draft_group_id),
        _ => unreachable!("checked resident commands"),
    };
    if accepted {
        city.assign(world);
        city.refresh_outputs();
    } else {
        reject(
            world,
            owner,
            "Invalid resident order, workplace or draft group",
        );
    }
    world.residents = Some(city);
    true
}
