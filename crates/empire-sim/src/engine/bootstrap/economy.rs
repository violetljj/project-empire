//! Data and hooks used by engine commands while the economy phase is unregistered.

#[path = "seasons.rs"]
mod seasons;

pub use seasons::{SeasonClock, SeasonTransition};

use crate::{engine::World, math::StateHasher};
use empire_contracts::generated::{EntityDef, EntityDefFootprintShape, ResourceBundle};
use std::collections::{BTreeMap, BTreeSet};

pub struct ShelterWatch;

pub fn hash_auto_shelter(_hasher: &mut StateHasher, _watch: Option<&ShelterWatch>) {}

pub fn hash_production_payment(
    payment: Option<&(i32, ResourceBundle)>,
    current_payer: i32,
    current_cost: Option<&ResourceBundle>,
    hasher: &mut StateHasher,
) {
    let Some((payer, cost)) = payment else {
        return;
    };
    if *payer == current_payer && current_cost == Some(cost) {
        return;
    }
    hasher.write_string("productionPayment");
    hasher.write_int(*payer);
    for amount in [cost.food, cost.wood, cost.gold, cost.stone] {
        hasher.write_int(amount);
    }
}

pub fn compute_interact_reach(target: &EntityDef, actor_radius: i32) -> i32 {
    if target.footprint.shape == EntityDefFootprintShape::Grid {
        target
            .footprint
            .tiles_x
            .unwrap_or(1)
            .max(target.footprint.tiles_y.unwrap_or(1))
            * 500
            + 1250
    } else {
        target.footprint.radius_milli.unwrap_or(300) + actor_radius + 240
    }
}

#[derive(Clone, Copy)]
pub struct TileRect {
    pub x: i32,
    pub y: i32,
    pub width: i32,
    pub height: i32,
}

#[derive(Default)]
pub struct BuildingTiles(BTreeMap<u32, TileRect>);

impl BuildingTiles {
    pub fn track(&mut self, id: u32, footprint: TileRect) {
        self.0.insert(id, footprint);
    }
}

pub struct Battlement<'a> {
    pub id: u32,
    pub rect: TileRect,
    pub occupied: usize,
    pub capacity: i32,
    pub allowed_tags: &'a [String],
}

pub struct BattlementUnit<'a> {
    pub id: u32,
    pub tags: &'a [String],
    pub carries_passengers: bool,
}

pub fn has_battlements(_definition: &EntityDef) -> bool {
    false
}

pub fn assign_battlements(
    _origin: u32,
    _walls: &BTreeMap<u32, Battlement<'_>>,
    _tiles: &BuildingTiles,
    _requested: &[BattlementUnit<'_>],
    _approaching: &BTreeMap<u32, u32>,
) -> Vec<(u32, u32)> {
    Vec::new()
}

pub fn sync_wall_orientations(_world: &mut World, _changed: TileRect, _owner: i32) {}

pub fn release_selected_garrison(world: &mut World, host: u32, selected: Option<&BTreeSet<u32>>) {
    let Some(host) = world.entities.get_mut(host) else {
        return;
    };
    let mut passengers = Vec::new();
    host.garrisoned_ids.retain(|id| {
        if selected.is_none_or(|ids| ids.contains(id)) {
            passengers.push(*id);
            false
        } else {
            true
        }
    });
    for id in passengers {
        if let Some(unit) = world.entities.get_mut(id) {
            unit.garrisoned_in_id = None;
            unit.mounted_on_wall_id = None;
        }
    }
}
