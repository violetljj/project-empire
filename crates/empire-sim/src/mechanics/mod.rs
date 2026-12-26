mod age;
pub(crate) mod capture;
pub(crate) mod chain;
mod config;
pub(crate) mod district;
pub(crate) mod estate;
pub(crate) mod fame;
pub(crate) mod fortification;
pub(crate) mod herd;
pub(crate) mod influence;
pub(crate) mod landing;
pub(crate) mod mercenary;
pub(crate) mod network;
pub(crate) mod packable;
pub(crate) mod patent;
pub(crate) mod plunder;
pub(crate) mod rail;
pub(crate) mod refit;
pub(crate) mod solar;
pub(crate) mod subvert;
pub(crate) mod temple;
pub(crate) mod terrace;
pub(crate) mod veterancy;
pub mod ward;

use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

use empire_contracts::generated::{CivMechanics, DesktopHudMechanics, SimCommand};

use crate::{engine::World, math::StateHasher};

pub(crate) use age::{advancement, complete_age, refund as refund_age, select_branch};
pub(crate) use config::{DesktopCache, load};
pub use influence::BuildInfluence;

#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub(crate) struct Mechanics {
    #[serde(skip)]
    seats: crate::engine::IdRows<i32, Arc<config::SeatRules>>,
    #[serde(skip)]
    exclusive: BTreeMap<String, String>,
    plunder: BTreeMap<i32, i32>,
    raids: BTreeMap<(i32, u32, usize), u32>,
    tithes: BTreeMap<u32, i32>,
    pastures: BTreeMap<(u32, usize), herd::Pasture>,
    slaughter: BTreeMap<u32, herd::Slaughter>,
    livestock_orders: BTreeMap<(u32, usize), Vec<u32>>,
    packed: BTreeMap<u32, packable::Camp>,
    #[serde(default)]
    patrols: BTreeMap<u32, ward::Patrol>,
    #[serde(default)]
    mercenary_sales: BTreeMap<i32, mercenary::Sales>,
    #[serde(default)]
    fame: fame::State,
    #[serde(default)]
    veterans: veterancy::State,
    #[serde(default)]
    landings: landing::State,
    #[serde(default)]
    captives: BTreeMap<u32, capture::Captive>,
    #[serde(default)]
    capture_totals: BTreeMap<i32, capture::Totals>,
    #[serde(default)]
    temple_projects: BTreeMap<u32, temple::Project>,
    #[serde(default)]
    temple_levels: BTreeMap<u32, u32>,
    #[serde(default)]
    subversion: subvert::State,
    #[serde(default)]
    districts: district::State,
    #[serde(default)]
    chain: chain::State,
    #[serde(default)]
    rail: rail::State,
    #[serde(default)]
    patent: patent::State,
    #[serde(skip)]
    district_layout: Option<ward::Layout>,
    #[serde(skip)]
    network_layout: Option<network::Layout>,
}

impl Mechanics {
    pub(crate) fn invalidate_districts(&mut self) {
        self.network_layout = None;
        self.district_layout = None;
    }

    pub(crate) fn reattach_content(&mut self, original: Self) {
        self.seats = original.seats;
        self.exclusive = original.exclusive;
    }
}

pub(crate) fn rules(world: &World, owner: i32) -> Option<&config::SeatRules> {
    world.mechanics.as_ref()?.seats.get(&owner).map(Arc::as_ref)
}

pub(crate) fn civilization_rules(world: &World, owner: i32) -> Option<Arc<config::SeatRules>> {
    world.mechanics.as_ref()?.seats.get(&owner).map(Arc::clone)
}

/// Returns the civilization mechanics loaded for this seat.
pub fn civilization_mechanics(world: &World, owner: i32) -> Option<CivMechanics> {
    civilization_rules(world, owner).map(|rules| rules.mechanics.clone())
}

pub(crate) fn step(world: &mut World, herd_threats: &mut Vec<u32>) {
    if world.mechanics.is_some() {
        herd::step(world, herd_threats);
        packable::step(world);
        network::refresh(world);
        ward::step(world);
        veterancy::prune(world);
        landing::prune(world);
        capture::step(world);
        temple::step(world);
        subvert::step(world);
        district::step(world);
        network::service(world);
        rail::step(world);
        chain::step(world);
    }
}

pub(crate) fn command(world: &mut World, command: &SimCommand) -> bool {
    match command {
        SimCommand::Subvert {
            player_id,
            mode,
            target_entity_id,
            target_player_id,
            patron_player_id,
            ..
        } => {
            subvert::order(
                world,
                *player_id,
                *mode,
                *target_entity_id,
                *target_player_id,
                *patron_player_id,
            );
        }
        SimCommand::LevyDistrict {
            player_id,
            building_id,
            ..
        } => {
            district::levy(world, *player_id, *building_id);
        }
        SimCommand::RefitUnit {
            player_id,
            entity_id,
            building_id,
            to_def_id,
            ..
        } => {
            refit::order(world, *player_id, *entity_id, *building_id, to_def_id);
        }
        SimCommand::RedeemCaptive {
            player_id,
            entity_id,
            mode,
            ..
        } => {
            capture::redeem(world, *player_id, *entity_id, *mode);
        }
        SimCommand::HireMercenaries {
            player_id,
            building_id,
            offer_id,
            round,
            ..
        } => mercenary::hire(world, *player_id, *building_id, offer_id, *round),
        SimCommand::SlaughterHerd {
            player_id,
            building_id,
            livestock_ids,
            ..
        } => {
            herd::order(world, *player_id, *building_id, livestock_ids);
        }
        SimCommand::PackBuilding {
            player_id,
            entity_id,
            ..
        } => {
            packable::pack(world, *player_id, *entity_id);
        }
        SimCommand::UnpackBuilding {
            player_id,
            entity_id,
            tile_x,
            tile_y,
            ..
        } => {
            packable::unpack(world, *player_id, *entity_id, *tile_x, *tile_y);
        }
        _ => return false,
    }
    true
}

/// The source breakdown and mechanics state for this seat's HUD.
pub fn hud(world: &World, owner: i32) -> Option<DesktopHudMechanics> {
    let state = world.mechanics.as_ref()?;
    rules(world, owner)?;
    let age_progress = age::progress(world, owner);
    let pending_age_branch = age_progress.as_ref().and_then(|progress| {
        (progress.current >= progress.threshold)
            .then(|| age::pending_branch(world, owner, progress.target_age))
            .flatten()
    });
    let (wards, officials) = ward::hud(world, owner);
    Some(DesktopHudMechanics {
        subvert: subvert::hud(world, owner),
        districts: district::hud(world, owner),
        district_levies: district::count(world, owner),
        fortification_tier: fortification::tier(world, owner),
        chain: chain::hud(world, owner),
        rails: rail::hud(world, owner),
        patents: patent::hud(world, owner),
        refits: refit::offers(world, owner),
        fame: fame::hud(world, owner),
        veterans: veterancy::hud(world, owner),
        landing_buffs: landing::hud(world, owner),
        landing_count: landing::count(world, owner),
        captives: capture::hud(world, owner),
        capture_totals: capture::totals(world, owner),
        temples: temple::hud(world, owner),
        solar_phase: solar::hud(world, owner),
        wards,
        officials,
        networks: network::hud(world, owner),
        mercenary: mercenary::hud(world, owner),
        plunder_balance: plunder::balance(world, owner),
        pastures: herd::hud(world, owner, state),
        age_progress,
        pending_age_branch,
        packed_building_count: packable::count(world, owner, state),
    })
}

pub(crate) fn unlocked(world: &World, owner: i32, id: &str, tech: bool) -> bool {
    age::unlocked(world, owner, id, tech) && temple::unlocked(world, owner, id, tech)
}

/// Stable rule order, including duplicate restrictions from different
/// sources. A local planner can compare the gates without building either
/// HUD set, and still sees the current temple and branch on every visit.
pub(crate) fn unavailable_ids(world: &World, owner: i32, tech: bool) -> impl Iterator<Item = &str> {
    let state = world.mechanics.as_ref().zip(world.players.get(&owner));
    let seat = state.and_then(|_| rules(world, owner));
    let exclusive = state
        .filter(|_| !tech)
        .into_iter()
        .flat_map(|(state, player)| {
            state
                .exclusive
                .iter()
                .filter(move |(_, civilization)| civilization.as_str() != player.civ_id)
                .map(|(id, _)| id)
        });
    let disabled = seat
        .filter(|_| !tech)
        .into_iter()
        .flat_map(|r| &r.disabled_entities);
    let stages = seat
        .and_then(|r| r.mechanics.staged_building.as_ref())
        .into_iter()
        .flat_map(|building| &building.stages)
        .flat_map(move |stage| {
            if tech {
                &stage.unlock_tech_ids
            } else {
                &stage.unlock_entity_def_ids
            }
        })
        .filter(move |id| !temple::unlocked(world, owner, id, tech));
    let choices = seat
        .and_then(|r| r.mechanics.age_branch.as_ref())
        .into_iter()
        .flat_map(|branches| &branches.transitions)
        .flat_map(|branch| &branch.choices)
        .flat_map(move |choice| {
            if tech {
                &choice.unlock_tech_ids
            } else {
                &choice.unlock_entity_def_ids
            }
        })
        .filter(move |id| !unlocked(world, owner, id, tech));
    exclusive
        .chain(disabled)
        .chain(stages)
        .chain(choices)
        .map(String::as_str)
}

/// Content entries that the local seat's command card should suppress.
pub fn unavailable_content(world: &World, owner: i32) -> (BTreeSet<String>, BTreeSet<String>) {
    let collect = |tech| {
        unavailable_ids(world, owner, tech)
            .map(str::to_owned)
            .collect()
    };
    (collect(false), collect(true))
}

impl Mechanics {
    pub(crate) fn write_hash(&self, hash: &mut StateHasher) {
        hash.write_string("civilization-mechanics-v1");
        hash.write_int(self.plunder.len() as i32);
        for (&owner, &value) in &self.plunder {
            hash.write_int(owner);
            hash.write_int(value);
        }
        hash.write_int(self.raids.len() as i32);
        for (&(owner, id, rule), &tick) in &self.raids {
            for value in [owner, id as i32, rule as i32, tick as i32] {
                hash.write_int(value);
            }
        }
        hash.write_int(self.tithes.len() as i32);
        for (&manor, &remainder) in &self.tithes {
            hash.write_int(manor as i32);
            hash.write_int(remainder);
        }
        herd::write_hash(self, hash);
        packable::write_hash(self, hash);
        ward::write_hash(self, hash);
        mercenary::write_hash(self, hash);
        self.fame.write_hash(hash);
        self.veterans.write_hash(hash);
        self.landings.write_hash(hash);
        capture::write_hash(self, hash);
        temple::write_hash(self, hash);
        self.subversion.write_hash(hash);
        self.districts.write_hash(hash);
        self.chain.write_hash(hash);
        self.rail.write_hash(hash);
        self.patent.write_hash(hash);
    }
}
