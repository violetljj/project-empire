mod config;
mod hegemony;

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    EntityActionState, EntityKind, MapDocument, RegionView, RegionViewCapture,
};

use crate::{
    content::ContentRegistry,
    engine::{EngineError, Entity, World},
    math::StateHasher,
};

use super::{
    diplomacy::{has_truce, hostile},
    regional_terms::{RegionalTreaties, hash_offer},
    weariness::add_loss,
};
use config::TerritoryConfig;
pub(crate) use config::limited_war_params;
use hegemony::Hegemony;
pub use hegemony::{HegemonyStatus, HegemonyTargets};

#[derive(Clone, Copy, serde::Deserialize, serde::Serialize)]
struct Holders {
    owner: Option<i32>,
    controller: Option<i32>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct Region {
    pub id: String,
    pub owner: Option<i32>,
    pub controller: Option<i32>,
    capture_player: Option<i32>,
    capture_ticks: u32,
    contested: bool,
    participants: Vec<u32>,
    blockers: Vec<u32>,
}

impl Region {
    fn holders(&self) -> Holders {
        Holders {
            owner: self.owner,
            controller: self.controller,
        }
    }

    fn clear_capture(&mut self) {
        self.capture_player = None;
        self.capture_ticks = 0;
        self.contested = false;
    }
}

pub(crate) struct Territory {
    pub(super) config: TerritoryConfig,
    pub(super) treaties: RegionalTreaties,
    regions: Vec<Region>,
    knowledge: BTreeMap<i32, Vec<Option<Holders>>>,
    hegemony: Hegemony,
    map_digest: u32,
}

#[derive(serde::Deserialize, serde::Serialize)]
pub(crate) struct SavedTerritory {
    treaties: RegionalTreaties,
    regions: Vec<Region>,
    knowledge: BTreeMap<i32, Vec<Option<Holders>>>,
    hegemony: Hegemony,
}

impl Territory {
    pub(crate) fn save(&self) -> SavedTerritory {
        SavedTerritory {
            treaties: self.treaties.clone(),
            regions: self.regions.clone(),
            knowledge: self.knowledge.clone(),
            hegemony: self.hegemony.clone(),
        }
    }

    pub(crate) fn restore(&mut self, state: SavedTerritory) {
        self.treaties = state.treaties;
        self.regions = state.regions;
        self.knowledge = state.knowledge;
        self.hegemony = state.hegemony;
    }
}

fn tile_index(map: &MapDocument, x: i32, y: i32) -> Option<usize> {
    ((0..map.width).contains(&x) && (0..map.height).contains(&y))
        .then(|| (y * map.width + x) as usize)
}

fn region_at(map: &MapDocument, x: i32, y: i32) -> Option<usize> {
    let grid = &map.territory.as_ref()?.tile_region_indices;
    grid.get(tile_index(map, x, y)?)
        .map(|&index| index as usize)
}

pub(super) fn living(entity: &Entity) -> bool {
    entity.hp > 0 && entity.action != EntityActionState::Dead
}

pub(super) fn military(world: &World, entity: &Entity) -> bool {
    if !living(entity) || entity.garrisoned_in_id.is_some() {
        return false;
    }
    let def = world.get_def_for_entity(entity);
    def.kind == EntityKind::Unit && def.tags.iter().any(|tag| tag == "military")
}

impl Territory {
    pub(crate) fn new(map: &MapDocument, registry: &ContentRegistry) -> Result<Self, EngineError> {
        let data = map.territory.as_ref().expect("territory requested");
        let bad_map = || EngineError("invalid territory grid, region, or neutral placement".into());
        if data.regions.is_empty()
            || data.tile_region_indices.len() != map.terrain.len()
            || data
                .tile_region_indices
                .iter()
                .any(|&index| index < 0 || index as usize >= data.regions.len())
        {
            return Err(bad_map());
        }
        let mut ids = BTreeSet::new();
        let mut blocker_indices = BTreeSet::new();
        let mut regions = Vec::with_capacity(data.regions.len());
        for (index, region) in data.regions.iter().enumerate() {
            if region.id.is_empty()
                || region.name.trim().is_empty()
                || !ids.insert(&region.id)
                || region_at(map, region.capture_tile.x, region.capture_tile.y) != Some(index)
                || region.values.is_empty()
                || region
                    .values
                    .iter()
                    .any(|v| region_at(map, v.tile.x, v.tile.y) != Some(index))
            {
                return Err(bad_map());
            }
            for blocker in region.blockers.iter().flatten() {
                if blocker.placement_indices.is_empty() {
                    return Err(bad_map());
                }
                for &placement_index in &blocker.placement_indices {
                    let placement = map
                        .placements
                        .get(placement_index as usize)
                        .filter(|p| p.owner_id == -1)
                        .ok_or_else(bad_map)?;
                    if region_at(map, placement.tile_x, placement.tile_y) != Some(index)
                        || !blocker_indices.insert(placement_index)
                    {
                        return Err(bad_map());
                    }
                }
            }
            regions.push(Region {
                id: region.id.clone(),
                owner: None,
                controller: None,
                capture_player: None,
                capture_ticks: 0,
                contested: false,
                participants: Vec::new(),
                blockers: Vec::new(),
            });
        }
        let mut starts = BTreeSet::new();
        for start in &map.player_starts {
            let index = region_at(map, start.tile_x, start.tile_y).ok_or_else(bad_map)?;
            if !starts.insert(index) {
                return Err(EngineError(
                    "player starts require distinct home regions".into(),
                ));
            }
        }
        let mut hash = StateHasher::default();
        for byte in serde_json::to_vec(data)? {
            hash.write_byte(byte);
        }
        Ok(Self {
            config: TerritoryConfig::load(registry, &map.template_id)?,
            treaties: RegionalTreaties::default(),
            regions,
            knowledge: BTreeMap::new(),
            hegemony: Hegemony::default(),
            map_digest: hash.digest(),
        })
    }

    pub(crate) fn start(world: &mut World, spawned: Vec<Option<u32>>) -> Result<(), EngineError> {
        let Some(mut territory) = world.territory.take() else {
            return Ok(());
        };
        let map = &world.map;
        for (&seat, player) in &world.players {
            let start = usize::try_from(player.player_id)
                .ok()
                .and_then(|i| map.player_starts.get(i))
                .ok_or_else(|| EngineError(format!("seat {seat} lacks a territorial start")))?;
            let index =
                region_at(map, start.tile_x, start.tile_y).expect("validated territorial start");
            let region = &mut territory.regions[index];
            region.owner = Some(seat);
            region.controller = Some(seat);
            territory
                .knowledge
                .insert(seat, vec![None; territory.regions.len()]);
        }
        for (region, definition) in territory
            .regions
            .iter_mut()
            .zip(&map.territory.as_ref().expect("territory map").regions)
        {
            for placement in definition
                .blockers
                .iter()
                .flatten()
                .flat_map(|b| &b.placement_indices)
            {
                let entity = spawned
                    .get(*placement as usize)
                    .copied()
                    .flatten()
                    .ok_or_else(|| EngineError("region blocker did not spawn".into()))?;
                region.blockers.push(entity);
            }
        }
        territory.observe(world);
        world.territory = Some(territory);
        Ok(())
    }

    pub(super) fn regions(&self) -> &[Region] {
        &self.regions
    }

    pub(crate) fn blocker_ids(&self) -> impl Iterator<Item = u32> + '_ {
        self.regions
            .iter()
            .flat_map(|region| region.blockers.iter().copied())
    }

    pub(super) fn cede(&mut self, id: &str, owner: i32) {
        let Some(region) = self.regions.iter_mut().find(|r| r.id == id) else {
            return;
        };
        if region.controller.is_none() || region.controller == region.owner {
            region.controller = Some(owner);
            region.clear_capture();
        }
        region.owner = Some(owner);
    }

    pub(super) fn release_control(&mut self, defeated: i32) {
        for region in &mut self.regions {
            if region.owner == Some(defeated) {
                region.owner = None;
            }
            if region.controller == Some(defeated) {
                region.controller = region.owner;
                region.clear_capture();
            } else if region.capture_player == Some(defeated) {
                region.clear_capture();
            }
        }
    }

    fn observe(&mut self, world: &World) {
        let data = &world.map.territory.as_ref().expect("territory map").regions;
        for (&seat, known) in &mut self.knowledge {
            for (index, region) in self.regions.iter().enumerate() {
                let tile = &data[index].capture_tile;
                if world.is_visible(seat, tile.x, tile.y) {
                    known[index] = Some(region.holders());
                }
            }
        }
    }

    pub(crate) fn views(&self, world: &World, viewer: i32) -> Vec<RegionView> {
        let data = &world.map.territory.as_ref().expect("territory map").regions;
        let fog = world.fog.grid(viewer);
        self.regions
            .iter()
            .zip(data)
            .enumerate()
            .filter_map(|(index, (region, def))| {
                let tile = &def.capture_tile;
                let visible = viewer == -1 || world.is_visible(viewer, tile.x, tile.y);
                let holders = if visible {
                    region.holders()
                } else {
                    self.knowledge.get(&viewer)?[index]?
                };
                let values: Vec<_> = def
                    .values
                    .iter()
                    .filter(|v| {
                        viewer == -1
                            || tile_index(&world.map, v.tile.x, v.tile.y)
                                .is_some_and(|i| fog[i] != super::UNEXPLORED)
                    })
                    .cloned()
                    .collect();
                if values.is_empty() {
                    return None;
                }
                let can_see_capture = visible
                    && region.participants.iter().all(|&id| {
                        world
                            .entities
                            .get(id)
                            .is_none_or(|entity| world.render_visible(viewer, entity))
                    });
                Some(RegionView {
                    id: def.id.clone(),
                    name: def.name.clone(),
                    capture_tile: tile.clone(),
                    values,
                    owner_player_id: holders.owner,
                    controller_player_id: holders.controller,
                    capture: can_see_capture.then(|| RegionViewCapture {
                        player_id: region.capture_player,
                        progress_permille: (u64::from(region.capture_ticks) * 1000
                            / u64::from(self.config.capture_ticks))
                            as i32,
                        contested: region.contested,
                    }),
                })
            })
            .collect()
    }

    pub(crate) fn write_hash(&self, world: &World, hash: &mut StateHasher) {
        hash.write_string("limited_war");
        hash.write_int(self.map_digest as i32);
        self.config.write_hash(hash);
        for region in &self.regions {
            hash.write_int(region.owner.unwrap_or(-1));
            hash.write_int(region.controller.unwrap_or(-1));
            hash.write_int(region.capture_player.unwrap_or(-1));
            hash.write_int(region.capture_ticks as i32);
            hash.write_byte(u8::from(region.contested));
        }
        for (&seat, known) in &self.knowledge {
            hash.write_int(seat);
            for holders in known {
                hash.write_byte(u8::from(holders.is_some()));
                if let Some(holders) = holders {
                    hash.write_int(holders.owner.unwrap_or(-1));
                    hash.write_int(holders.controller.unwrap_or(-1));
                }
            }
        }
        self.treaties.hash(hash);
        for offer in world.terms_offers.values() {
            hash_offer(offer, hash);
        }
        self.hegemony.write_hash(hash);
    }
}

pub(super) fn step(world: &mut World) {
    let Some(mut territory) = world.territory.take() else {
        return;
    };
    if world.game_over.is_none() {
        capture(world, &mut territory);
        territory.step_hegemony(world);
        territory.observe(world);
    }
    world.territory = Some(territory);
}

fn capture(world: &mut World, territory: &mut Territory) {
    let map = &world.map;
    let data = &map.territory.as_ref().expect("territory map").regions;
    for region in &mut territory.regions {
        region.participants.clear();
    }
    let radius = i64::from(territory.config.capture_radius_tiles) * 1000;
    for entity in world.entities.iter().filter(|e| {
        world
            .players
            .get(&e.owner_id)
            .is_some_and(|player| !player.defeated)
            && military(world, e)
    }) {
        let Some(index) = region_at(map, entity.x.div_euclid(1000), entity.y.div_euclid(1000))
        else {
            continue;
        };
        let tile = &data[index].capture_tile;
        let dx = i64::from(entity.x) - (i64::from(tile.x) * 1000 + 500);
        let dy = i64::from(entity.y) - (i64::from(tile.y) * 1000 + 500);
        if dx * dx + dy * dy <= radius * radius {
            territory.regions[index].participants.push(entity.id);
        }
    }
    for region in &mut territory.regions {
        if world.treaty_remaining_ticks > 0
            || region
                .blockers
                .iter()
                .any(|&id| world.entities.get(id).is_some_and(living))
        {
            region.clear_capture();
            continue;
        }
        let mut present = BTreeMap::new();
        for entity in region
            .participants
            .iter()
            .filter_map(|&id| world.entities.get(id))
        {
            *present.entry(entity.owner_id).or_insert(false) |=
                entity.action != EntityActionState::Moving;
        }
        let mut attackers = present.iter().filter_map(|(&seat, &stationary)| {
            (stationary
                && region.controller.is_none_or(|owner| {
                    owner != seat
                        && hostile(&world.players[&owner], &world.players[&seat])
                        && !has_truce(&world.players[&seat], owner, world.tick)
                }))
            .then_some(seat)
        });
        let first = attackers.next();
        let contender = region
            .capture_player
            .filter(|&seat| first == Some(seat) || attackers.any(|a| a == seat))
            .or(first);
        let Some(contender) = contender else {
            region.contested = false;
            region.capture_ticks = region.capture_ticks.saturating_sub(1);
            if region.capture_ticks == 0 {
                region.capture_player = None;
            }
            continue;
        };
        if region.capture_player != Some(contender) {
            region.capture_player = Some(contender);
            region.capture_ticks = 0;
        }
        region.contested = present.keys().any(|&other| {
            other != contender && hostile(&world.players[&contender], &world.players[&other])
        });
        if region.contested {
            continue;
        }
        region.capture_ticks += 1;
        if region.capture_ticks == territory.config.capture_ticks {
            if let Some(loser) = region
                .controller
                .and_then(|seat| world.players.get_mut(&seat))
            {
                add_loss(loser, territory.config.region_loss_weariness);
            }
            region.controller = Some(contender);
            if region.owner.is_none() {
                region.owner = Some(contender);
            }
            region.clear_capture();
        }
    }
}
