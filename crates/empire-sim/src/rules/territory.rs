mod config;
mod guards;
mod hegemony;
mod occupation;
mod trial;
pub use trial::TrialReading;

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
    diplomacy::{has_truce, hostile, sovereign},
    regional_terms::{RegionalTreaties, hash_offer},
    weariness::add_loss,
};
pub(crate) use config::limited_war_params;
use config::{OccupationRules, TerritoryConfig};
use hegemony::Hegemony;
pub use hegemony::{
    BattleReport, BattleRule, HegemonyStatus, HegemonyTargets, RaceReading, TradeBreak,
};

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

/// Local observation, never the globally known flag. A moving opponent
/// can be present without actively contesting control.
#[derive(Clone, Copy)]
pub struct FlagObservation {
    pub owner: Option<i32>,
    pub controller: Option<i32>,
    pub contested: bool,
    pub hostile_present: bool,
}

impl World {
    /// An observer can timestamp a change only if the same sight test as the
    /// capture strip succeeds; explored (remembered) ownership is insufficient.
    pub fn witnessed_flag(&self, viewer: i32, index: usize) -> Option<FlagObservation> {
        let map = self.map.territory.as_ref()?;
        let flag = map.regions.get(index)?;
        let region = self.territory.as_ref()?.regions.get(index)?;
        if !self.players.contains_key(&viewer)
            || !self.is_visible(viewer, flag.capture_tile.x, flag.capture_tile.y)
            || !region.participants_visible(self, viewer)
        {
            return None;
        }
        let hostile_present = region
            .participants
            .iter()
            .filter_map(|id| self.entities.get(*id))
            .filter_map(|e| self.players.get(&e.owner_id))
            .any(|player| hostile(&self.players[&viewer], player));
        Some(FlagObservation {
            owner: region.owner,
            controller: region.controller,
            contested: region.contested,
            hostile_present,
        })
    }

    /// Identify a local flag participant at this instant, not a kill credit.
    pub fn local_flag_witness(&self, seat: i32, index: usize) -> Option<(u32, &str)> {
        let flag = self.territory.as_ref()?.regions.get(index)?;
        let actor = flag
            .participants
            .iter()
            .filter_map(|id| self.entities.get(*id))
            .filter(|e| e.owner_id == seat && e.action != EntityActionState::Moving)
            .min_by_key(|e| e.id)?;
        Some((
            actor.id,
            self.get_def_for_entity(actor).display_name.as_str(),
        ))
    }

    /// Count only this seat's non-moving participants, not allies or passing
    /// troops. The controller and the route's eligibility are separate tests.
    pub fn flag_guard_ids(&self, view: &crate::engine::PlayerView) -> BTreeMap<String, Vec<u32>> {
        let mut result = BTreeMap::new();
        let Some(territory) = &self.territory else {
            return result;
        };
        if view.tick != self.tick {
            return result;
        }
        for flag in view
            .regions
            .iter()
            .flatten()
            .filter(|flag| flag.capture.is_some())
        {
            let Some(region) = territory.regions.iter().find(|r| r.id == flag.id) else {
                continue;
            };
            let guards: Vec<_> = region
                .participants
                .iter()
                .copied()
                .filter(|&id| {
                    self.entities.get(id).is_some_and(|actor| {
                        actor.owner_id == view.player_id
                            && actor.action != EntityActionState::Moving
                    })
                })
                .collect();
            if !guards.is_empty() {
                result.insert(region.id.clone(), guards);
            }
        }
        result
    }
}

impl Region {
    fn participants_visible(&self, world: &World, viewer: i32) -> bool {
        self.participants.iter().all(|&id| {
            world
                .entities
                .get(id)
                .is_none_or(|entity| world.render_visible(viewer, entity))
        })
    }
    fn control_value(&self, occupied_permille: i32) -> i32 {
        if self.owner != self.controller {
            occupied_permille
        } else {
            1000
        }
    }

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
    // Scratch reused across capture tiles. Ordered by seat, not by the
    // first unit to walk into a region. Never part of a save or hash.
    presence: Vec<(i32, bool)>,
    trial: Option<Box<trial::Trial>>,
    pub(super) config: TerritoryConfig,
    pub(super) treaties: RegionalTreaties,
    regions: Vec<Region>,
    knowledge: BTreeMap<i32, Vec<Option<Holders>>>,
    hegemony: Hegemony,
    map_digest: u32,
    yield_fractions: BTreeMap<i32, [u16; 8]>,
}

#[derive(serde::Deserialize, serde::Serialize)]
pub(crate) struct SavedTerritory {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    trial: Option<trial::Progress>,
    // Preserve the actual race and occupation rules, not a second copy of the pack.
    #[serde(default)]
    rules: Option<TerritoryConfig>,
    treaties: RegionalTreaties,
    regions: Vec<Region>,
    knowledge: BTreeMap<i32, Vec<Option<Holders>>>,
    hegemony: Hegemony,
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    yield_fractions: BTreeMap<i32, [u16; 8]>,
}

impl SavedTerritory {
    pub(crate) fn needs_profile(&self) -> bool {
        self.rules.is_none()
    }
}

impl Territory {
    pub(crate) fn save(&self) -> SavedTerritory {
        SavedTerritory {
            trial: self.trial.as_deref().map(trial::Trial::progress),
            rules: Some(self.config.clone()),
            treaties: self.treaties.clone(),
            regions: self.regions.clone(),
            knowledge: self.knowledge.clone(),
            hegemony: self.hegemony.clone(),
            yield_fractions: self.yield_fractions.clone(),
        }
    }

    pub(crate) fn restore(&mut self, state: SavedTerritory, tick: u32) -> Result<(), EngineError> {
        let seats = &self.knowledge;
        let legal_owner = |id: Option<i32>| id.is_none_or(|id| seats.contains_key(&id));
        if state.regions.len() != self.regions.len()
            || state.knowledge.keys().ne(seats.keys())
            || state
                .knowledge
                .values()
                .any(|known| known.len() != self.regions.len())
            || state
                .regions
                .iter()
                .zip(&self.regions)
                .any(|(saved, initial)| {
                    saved.id != initial.id
                        || !legal_owner(saved.owner)
                        || !legal_owner(saved.controller)
                        || !legal_owner(saved.capture_player)
                })
        {
            return Err(EngineError("存档地区结构与地图不一致".into()));
        }
        if let Some(rules) = state.rules {
            self.config = rules.validate()?;
        }
        match (&mut self.trial, state.trial) {
            (None, None) => {}
            (Some(trial), Some(progress)) => trial.restore(progress, tick)?,
            _ => return Err(EngineError("存档挑战与地图不符".into())),
        }
        self.treaties = state.treaties;
        self.regions = state.regions;
        self.knowledge = state.knowledge;
        self.hegemony = state.hegemony;
        self.yield_fractions = state.yield_fractions;
        Ok(())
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

impl World {
    /// A paid commercial leg can cross a border without having a garrison.
    /// Use exactly the market tiles used by the hegemony ledger.
    pub(crate) fn trade_crosses_regions(&self, home: &Entity, remote: &Entity) -> bool {
        let locate = |e: &Entity| region_at(&self.map, e.x.div_euclid(1000), e.y.div_euclid(1000));
        self.territory.is_some()
            && matches!((locate(home), locate(remote)), (Some(a), Some(b)) if a != b)
    }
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
        let trial = trial::Trial::read(map, &regions)?.map(Box::new);
        let mut config = TerritoryConfig::load(registry, &map.template_id)?;
        if trial.is_some() {
            config.hegemony = None;
        }
        Ok(Self {
            trial,
            presence: Vec::new(),
            config,
            treaties: RegionalTreaties::default(),
            regions,
            knowledge: BTreeMap::new(),
            hegemony: Hegemony::default(),
            map_digest: hash.digest(),
            yield_fractions: BTreeMap::new(),
        })
    }

    pub(crate) fn start(world: &mut World, spawned: Vec<Option<u32>>) -> Result<(), EngineError> {
        let Some(mut territory) = world.territory.take() else {
            return Ok(());
        };
        if let Some(trial) = &territory.trial {
            trial.validate_seats(world)?;
        }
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

    pub(crate) fn occupation_rules(&self) -> &OccupationRules {
        &self.config.occupation
    }

    pub(crate) fn owner_at_position(
        &self,
        map: &MapDocument,
        x_milli: i32,
        y_milli: i32,
    ) -> Option<i32> {
        self.at_position(map, x_milli, y_milli)?.owner
    }

    fn at_position(&self, map: &MapDocument, x_milli: i32, y_milli: i32) -> Option<&Region> {
        Some(&self.regions[region_at(map, x_milli.div_euclid(1000), y_milli.div_euclid(1000))?])
    }

    pub(crate) fn supplies_at_position(
        &self,
        map: &MapDocument,
        x_milli: i32,
        y_milli: i32,
        seat: i32,
    ) -> bool {
        self.at_position(map, x_milli, y_milli)
            .is_some_and(|region| region.owner == Some(seat) && region.controller == Some(seat))
    }

    pub(super) fn cede(&mut self, id: &str, owner: i32) {
        let Some(region) = self.regions.iter_mut().find(|r| r.id == id) else {
            return;
        };
        if self.config.occupation != OccupationRules::default()
            || region.controller.is_none()
            || region.controller == region.owner
        {
            region.controller = Some(owner);
            region.clear_capture();
        }
        region.owner = Some(owner);
    }

    pub(super) fn release_control(&mut self, defeated: i32) {
        for region in &mut self.regions {
            if region.owner == Some(defeated) {
                region.owner = region.controller.filter(|&seat| seat != defeated);
                region.clear_capture();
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
        let stops = self.trade_stops(world, viewer);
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
                // The flag and its deposits sit on different tiles. A scout
                // can see the occupation before any value is explored. Keep
                // the known holders above, not the hidden resource locations.
                let can_see_capture = visible && region.participants_visible(world, viewer);
                Some(RegionView {
                    id: def.id.clone(),
                    name: def.name.clone(),
                    capture_tile: tile.clone(),
                    values,
                    owner_player_id: holders.owner,
                    controller_player_id: holders.controller,
                    occupied_value_permille: (holders.owner.is_some()
                        && holders.owner != holders.controller)
                        .then_some(self.config.occupation.occupied_value_permille),
                    capture: can_see_capture.then(|| RegionViewCapture {
                        player_id: region.capture_player,
                        progress_permille: (u64::from(region.capture_ticks) * 1000
                            / u64::from(self.config.capture_ticks))
                            as i32,
                        contested: region.contested,
                        trade_guarded: stops.contains(&index).then(|| {
                            region.guarding_realm(world) == Some(sovereign(world, viewer))
                        }),
                    }),
                })
            })
            .collect()
    }

    pub(crate) fn write_hash(&self, world: &World, hash: &mut StateHasher) {
        hash.write_string("limited_war");
        hash.write_int(self.map_digest as i32);
        if let Some(trial) = &self.trial {
            trial.hash(hash);
        }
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
        if !self.yield_fractions.is_empty() {
            hash.write_string("occupation_yield_fractions");
            for (&seat, fractions) in &self.yield_fractions {
                hash.write_int(seat);
                for &fraction in fractions {
                    hash.write_int(i32::from(fraction));
                }
            }
        }
    }
}

pub(super) fn step(world: &mut World) {
    let Some(mut territory) = world.territory.take() else {
        return;
    };
    if world.game_over.is_none() {
        capture(world, &mut territory);
        territory.step_hegemony(world);
        territory.judge_trial(world);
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
    for entity in world
        .entities
        .roster(crate::engine::Roster::Defenders)
        .filter(|e| {
            living(e)
                && e.garrisoned_in_id.is_none()
                && world
                    .players
                    .get(&e.owner_id)
                    .is_some_and(|player| !player.defeated)
        })
    {
        let Some(index) = region_at(
            map,
            crate::math::milli_to_tile(entity.x),
            crate::math::milli_to_tile(entity.y),
        ) else {
            continue;
        };
        let tile = &data[index].capture_tile;
        let dx = i64::from(entity.x) - (i64::from(tile.x) * 1000 + 500);
        let dy = i64::from(entity.y) - (i64::from(tile.y) * 1000 + 500);
        if dx * dx + dy * dy <= radius * radius {
            territory.regions[index].participants.push(entity.id);
        }
    }
    let battle = territory.battle_rule().is_some();
    for (index, (region, def)) in territory.regions.iter_mut().zip(data).enumerate() {
        if world.treaty_remaining_ticks > 0
            || (!region.blockers.is_empty()
                && region
                    .guards(world, def, territory.config.wild_guard_radius_tiles)
                    .next()
                    .is_some())
        {
            region.clear_capture();
            continue;
        }
        let present = &mut territory.presence;
        present.clear();
        for entity in region
            .participants
            .iter()
            .filter_map(|&id| world.entities.get(id))
        {
            let stationary = entity.action != EntityActionState::Moving;
            match present.binary_search_by_key(&entity.owner_id, |p| p.0) {
                Ok(i) => present[i].1 |= stationary,
                Err(i) => present.insert(i, (entity.owner_id, stationary)),
            }
        }
        let mut attackers = present.iter().filter_map(|&(seat, stationary)| {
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
        let reclaim_rate = territory.config.occupation.reclaim_permille;
        let reclaim = region.owner.filter(|owner| {
            contender.is_none()
                && reclaim_rate > 0
                && region.controller.is_some()
                && region.controller != Some(*owner)
                && !world.players[owner].defeated
                && !region
                    .controller
                    .is_some_and(|controller| present.iter().any(|p| p.0 == controller))
                && !present.iter().any(|(seat, _)| {
                    seat != owner && hostile(&world.players[owner], &world.players[seat])
                })
        });
        let Some(contender) = contender.or(reclaim) else {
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
        region.contested = present.iter().any(|&(other, _)| {
            other != contender && hostile(&world.players[&contender], &world.players[&other])
        });
        if region.contested {
            continue;
        }
        // Fractional speed advances the same whole capture ticks as a garrison;
        // a fixed simulation-clock phase needs no new state or save field.
        region.capture_ticks += if reclaim.is_some() {
            let phase = world.tick % 1000;
            let rate = reclaim_rate as u32;
            (phase + 1) * rate / 1000 - phase * rate / 1000
        } else {
            1
        };
        if region.capture_ticks == territory.config.capture_ticks {
            if reclaim.is_none()
                && let Some(loser) = region
                    .controller
                    .and_then(|seat| world.players.get_mut(&seat))
            {
                add_loss(loser, territory.config.region_loss_weariness);
            }
            if battle
                && reclaim.is_none()
                && region.owner != Some(contender)
                && let Some(previous) = region.controller
            {
                territory
                    .hegemony
                    .record_assault(world, contender, index, previous);
            }
            region.controller = Some(contender);
            if region.owner.is_none() {
                region.owner = Some(contender);
            }
            region.clear_capture();
        }
    }
}
