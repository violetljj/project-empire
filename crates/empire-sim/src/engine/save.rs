//! An owned tick-boundary image. Host threads can encode it after the engine resumes.

use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

use empire_contracts::generated::{
    DebugFlags, DiplomaticOffer, EntityActionState, MapDocument, MarketPrices, ReplayDocument,
    SimCommand, SimEvent, VictoryCountdown,
};
use serde::{Deserialize, Serialize};

use super::{
    AlliedFlareView, Engine, EngineError, EntityStore, MatchConfig, MatchTracker, Player,
    Projectile, World, span::SpanDefs,
};
use crate::{
    combat::{CombatSystem, SavedCombat},
    content::ContentRegistry,
    desktop_ai::{coordinator::Coordinator, delegation::Delegation},
    economy::{
        EconomySystem, SeasonClock, ShelterWatch,
        residents::{Residents, SavedResidents},
    },
    math::SeededRng,
    mechanics::Mechanics,
    nav::{MovementSystem, NavGrid, SavedMovement, is_bridge_prop},
    regiments::{RegimentSystem, Regiments, SavedRegiments},
    rules::{FogOfWar, RulesSystem, SavedTerritory, Territory, allowed_gate_teams},
};

mod controllers;
pub use controllers::ControllerSave;
use controllers::SavedControllers;

pub(crate) mod arc;
mod definition_indices;
mod legacy_map;

#[derive(Deserialize, Serialize)]
pub struct EngineSave {
    config: MatchConfig,
    replay: ReplayDocument,
    world: WorldSave,
    state_hash: u32,
    checkpoint: u32,
    last_recorded: Vec<SimCommand>,
    desktop_ai: Option<Coordinator>,
    controllers: SavedControllers,
    systems: Vec<SystemSave>,
}

impl EngineSave {
    // An image can be resumed without replaying old commands. Never use
    // this allow-list for network negotiation or command-only playback.
    fn snapshot_tag(version: &str) -> Option<&'static str> {
        use empire_contracts::generated::{
            DESKTOP_REPLAY_SIMULATION_VERSION, REPLAY_SIMULATION_VERSION,
        };
        [
            DESKTOP_REPLAY_SIMULATION_VERSION,
            REPLAY_SIMULATION_VERSION,
            "desktop-25",
        ]
        .into_iter()
        .find(|&tag| tag == version)
    }

    pub fn supports_version(version: &str) -> bool {
        Self::snapshot_tag(version).is_some()
    }

    pub fn config(&self) -> &MatchConfig {
        &self.config
    }

    pub fn replay(&self) -> &ReplayDocument {
        &self.replay
    }

    pub fn into_replay(self) -> (ReplayDocument, MapDocument) {
        (self.replay, self.config.map)
    }

    pub fn tick(&self) -> u32 {
        self.world.tick
    }

    pub fn state_hash(&self) -> u32 {
        self.state_hash
    }

    fn validate_structure(&self) -> Result<(), EngineError> {
        let map = &self.config.map;
        let inside = |x, y| (0..map.width).contains(&x) && (0..map.height).contains(&y);
        if !(1..=256).contains(&map.width)
            || !(1..=256).contains(&map.height)
            || map
                .placements
                .iter()
                .any(|site| !inside(site.tile_x, site.tile_y))
            || map
                .player_starts
                .iter()
                .any(|start| !inside(start.tile_x, start.tile_y))
        {
            return Err(EngineError("存档包含无效的地图范围".into()));
        }
        let world = &self.world;
        if !world.fog.saved_grid_valid(map.width, map.height)
            || !world.entities.saved_slots_valid()
            || world
                .players
                .iter()
                .any(|(&seat, player)| seat != player.player_id)
            || world.entities.iter().any(|e| {
                (e.owner_id != -1 && !world.players.contains_key(&e.owner_id))
                    || !inside(e.x.div_euclid(1000), e.y.div_euclid(1000))
                    || e.tile_x.zip(e.tile_y).is_some_and(|(x, y)| !inside(x, y))
            })
        {
            return Err(EngineError("存档包含无效的实体、席位或迷雾结构".into()));
        }
        Ok(())
    }
}

#[doc(hidden)]
#[derive(Deserialize, Serialize)]
pub struct SystemSave(SystemState);

#[derive(Deserialize, Serialize)]
enum SystemState {
    Regiments,
    Rules,
    Presentation,
    Economy(Option<u64>),
    Movement(Box<SavedMovement>),
    Combat(SavedCombat),
}

impl SystemSave {
    /// View observers attach to a restored engine through the normal host setup.
    pub fn presentation() -> Self {
        Self(SystemState::Presentation)
    }

    pub(crate) fn regiments() -> Self {
        Self(SystemState::Regiments)
    }

    pub(crate) fn rules() -> Self {
        Self(SystemState::Rules)
    }

    pub(crate) fn economy(rally_topology: Option<u64>) -> Self {
        Self(SystemState::Economy(rally_topology))
    }

    pub(crate) fn movement(state: SavedMovement) -> Self {
        Self(SystemState::Movement(Box::new(state)))
    }

    pub(crate) fn combat(state: SavedCombat) -> Self {
        Self(SystemState::Combat(state))
    }

    fn install(self, engine: &mut Engine) {
        match self.0 {
            SystemState::Regiments => engine.add_system(RegimentSystem),
            SystemState::Rules => engine.add_system(RulesSystem),
            SystemState::Presentation => {}
            SystemState::Economy(rally) => engine.add_system(EconomySystem::restore(rally)),
            SystemState::Movement(state) => engine.add_system(MovementSystem::restore(*state)),
            SystemState::Combat(state) => engine.add_system(CombatSystem::restore(state)),
        }
    }
}

impl Engine {
    pub fn capture_save(&self) -> Result<EngineSave, EngineError> {
        let controllers = self.capture_controllers()?;
        let systems = self
            .systems
            .iter()
            .map(|system| system.save_state())
            .collect::<Option<_>>()
            .ok_or_else(|| EngineError("当前模拟系统不支持存档".into()))?;
        Ok(EngineSave {
            config: self.world.config.clone(),
            replay: self.export_replay()?,
            world: WorldSave::capture(&self.world),
            state_hash: self.state_hash(),
            checkpoint: self.checkpoint,
            last_recorded: self.last_recorded.clone(),
            desktop_ai: self.desktop_ai.clone(),
            controllers,
            systems,
        })
    }

    pub fn from_save(
        mut registry: Arc<ContentRegistry>,
        saved: EngineSave,
    ) -> Result<Self, EngineError> {
        // A snapshot has real positions and plot sizes, unlike a command tape.
        // Keep the old tag on a resumed tape: its prefix still used the old rules.
        let current = super::replay::version(saved.config.ruleset);
        let legacy = empire_contracts::generated::REPLAY_SIMULATION_VERSION;
        let Some(version) = saved
            .replay
            .simulation_version
            .as_deref()
            .and_then(EngineSave::snapshot_tag)
            .filter(|v| current != legacy || *v == legacy)
        else {
            return Err(EngineError("这个存档的模拟版本与当前版本不兼容".into()));
        };
        let needs_profile = version != current
            && saved
                .world
                .territory
                .as_ref()
                .is_some_and(SavedTerritory::needs_profile);
        if registry.pack_ids() != saved.replay.pack_ids {
            return Err(EngineError("存档所需的内容包与当前内容包不一致".into()));
        }
        if saved.replay.final_tick != Some(saved.world.tick) {
            return Err(EngineError("存档的对局与录像边界不一致".into()));
        }
        saved.validate_structure()?;
        if saved.config.ruleset == Some(empire_contracts::generated::RulesetId::DesktopV1) {
            let entities = saved.world.entities.history();
            let ids = saved
                .config
                .map
                .placements
                .iter()
                .map(|p| p.def_id.as_str())
                .chain(entities.flat_map(|e| {
                    std::iter::once(e.def_id.as_str())
                        .chain(e.production_queue.iter().map(|item| item.id.as_str()))
                }))
                .chain(
                    saved
                        .world
                        .players
                        .values()
                        .flat_map(|p| p.researched_tech_ids.iter().map(String::as_str)),
                );
            Arc::make_mut(&mut registry).retain_saved_ids(ids);
        }
        let mut engine = if version == legacy && current != legacy {
            legacy_map::bootstrap(registry, saved.config)?
        } else {
            Self::new(registry, saved.config)?
        };
        engine.recording_version = version;
        saved.world.restore(&mut engine.world)?;
        engine.desktop_ai = saved.desktop_ai;
        engine.restore_controllers(saved.controllers)?;
        for system in saved.systems {
            system.install(&mut engine);
        }
        engine.command_log = saved.replay.command_log;
        engine.checksums = saved.replay.checksums;
        engine.checkpoint = saved.checkpoint;
        engine.last_recorded = saved.last_recorded;
        if engine.state_hash() != saved.state_hash {
            // Historical images may have used the earlier content row. No
            // fallback for current saves; every candidate must verify fully.
            let world = &mut engine.world;
            let restored = if let Some(regions) = world.territory.as_mut().filter(|_| needs_profile)
            {
                regions.restore_profile(&world.registry, &world.map.template_id, version)?
            } else {
                false
            };
            if !restored || engine.state_hash() != saved.state_hash {
                return Err(EngineError("存档状态校验失败".into()));
            }
        }
        Ok(engine)
    }
}

#[test]
fn snapshot_may_resume_without_mistaking_its_old_orders_for_a_new_recording() {
    use empire_contracts::generated::{
        DESKTOP_REPLAY_SIMULATION_VERSION, REPLAY_SIMULATION_VERSION,
    };
    let engine = super::audit::desktop(&["aegis_kingdom", "steppe_khanate"]);
    let mut saved = engine.capture_save().unwrap();
    assert_eq!(
        saved.replay.simulation_version.as_deref(),
        Some(DESKTOP_REPLAY_SIMULATION_VERSION)
    );
    let registry = &engine.world().registry;
    saved.replay.simulation_version = Some(REPLAY_SIMULATION_VERSION.into());
    let old = Engine::from_save(registry.clone(), saved).unwrap();
    assert_eq!(old.state_hash(), engine.state_hash());
    let tape = old.export_replay().unwrap();
    assert_eq!(
        tape.simulation_version.as_deref(),
        Some(REPLAY_SIMULATION_VERSION)
    );
    assert!(super::open_replay(registry.clone(), (*engine.world().map).clone(), &tape).is_err());
}

#[derive(Deserialize, Serialize)]
struct WorldSave {
    tick: u32,
    topology: u64,
    nav_revision: u32,
    nav_generations: Vec<u32>,
    water_frozen: bool,
    forest_concealment: bool,
    delegation: Delegation,
    mechanics: Option<Mechanics>,
    territory: Option<SavedTerritory>,
    residents: Option<SavedResidents>,
    regiments: Option<SavedRegiments>,
    active_terrain_stakes: Vec<u32>,
    shelter_watches: BTreeMap<i32, ShelterWatch>,
    analytics: Option<MatchTracker>,
    internal_commands: Vec<SimCommand>,
    all_players_defeated: bool,
    regicide_kills: BTreeMap<u32, i32>,
    recent_tributes: Vec<(u32, i32, i32, i32)>,
    entities: EntityStore,
    players: BTreeMap<i32, Player>,
    rng: SeededRng,
    queued_facing: Option<i32>,
    events: Vec<SimEvent>,
    span_defs: BTreeMap<i32, SpanDefs>,
    flags: DebugFlags,
    treaty_remaining_ticks: i32,
    market_prices: MarketPrices,
    season: Option<SeasonClock>,
    carried_farm_ids: BTreeMap<u32, u32>,
    projectiles: Vec<Projectile>,
    next_projectile_seq: u32,
    tactical_callouts: BTreeMap<(String, i32, i32), u32>,
    last_attack_alert_tick: BTreeMap<String, u32>,
    victory_countdown: Option<VictoryCountdown>,
    game_over: Option<SimEvent>,
    waystation_vision_changed: bool,
    next_terms_offer_id: i32,
    terms_offers: BTreeMap<u32, DiplomaticOffer>,
    human_terms_offer_ids: BTreeSet<u32>,
    recent_flares: Vec<(AlliedFlareView, Vec<i32>)>,
    fog: FogOfWar,
}

impl WorldSave {
    fn capture(w: &World) -> Self {
        Self {
            tick: w.tick,
            topology: w.building_topology_version,
            nav_revision: w.nav.revision,
            nav_generations: w.nav.save_generations(),
            water_frozen: w.nav.water_frozen,
            forest_concealment: w.forest_cover.is_some(),
            delegation: w.delegation.clone(),
            mechanics: w.mechanics.clone(),
            territory: w.territory.as_ref().map(Territory::save),
            residents: w.residents.as_ref().map(Residents::save),
            regiments: w.regiments.as_ref().map(Regiments::save),
            active_terrain_stakes: w.active_terrain_stakes.clone(),
            shelter_watches: w.shelter_watches.clone(),
            analytics: w.analytics.clone(),
            internal_commands: w.internal_commands.clone(),
            all_players_defeated: w.all_players_defeated,
            regicide_kills: w.regicide_kills.clone(),
            recent_tributes: w.recent_tributes.clone(),
            entities: w.entities.clone(),
            players: w.players.save(),
            rng: w.rng.clone(),
            queued_facing: w.queued_facing,
            events: w.events.clone(),
            span_defs: w.span_defs.clone(),
            flags: w.flags.clone(),
            treaty_remaining_ticks: w.treaty_remaining_ticks,
            market_prices: w.market_prices.clone(),
            season: w.season,
            carried_farm_ids: w.carried_farm_ids.clone(),
            projectiles: w.projectiles.clone(),
            next_projectile_seq: w.next_projectile_seq,
            tactical_callouts: w.tactical_callouts.clone(),
            last_attack_alert_tick: w.last_attack_alert_tick.clone(),
            victory_countdown: w.victory_countdown.clone(),
            game_over: w.game_over.clone(),
            waystation_vision_changed: w.waystation_vision_changed,
            next_terms_offer_id: w.next_terms_offer_id,
            terms_offers: w.terms_offers.clone(),
            human_terms_offer_ids: w.human_terms_offer_ids.clone(),
            recent_flares: w.recent_flares.clone(),
            fog: w.fog.clone(),
        }
    }

    fn restore(mut self, w: &mut World) -> Result<(), EngineError> {
        if self.mechanics.is_some() != w.mechanics.is_some()
            || self.territory.is_some() != w.territory.is_some()
            || self.residents.is_some() != w.residents.is_some()
            || self.regiments.is_some() != w.regiments.is_some()
            || !self.players.keys().eq(w.players.keys())
        {
            return Err(EngineError("存档状态与对局配置不一致".into()));
        }
        if let Some((mut saved, initial)) = self.mechanics.zip(w.mechanics.take()) {
            saved.reattach_content(initial);
            w.mechanics = Some(saved);
        }
        if let Some((initial, saved)) = w.territory.as_mut().zip(self.territory) {
            initial.restore(saved, self.tick)?;
        }
        if let Some((initial, saved)) = w.residents.as_mut().zip(self.residents) {
            initial.restore(saved);
        }
        if let Some((initial, saved)) = w.regiments.as_mut().zip(self.regiments) {
            initial.restore(saved);
        }
        w.players = super::IdRows::from_map(self.players);
        w.entities = EntityStore::default();
        // Discard variants created while bootstrapping map placements
        // before rebind assigns the first available saved slot.
        w.span_defs.clear();
        w.indexed_definitions
            .truncate(w.base_defs.len() * (w.players.len() + 1));
        definition_indices::rebind(w, &mut self.entities, &mut self.span_defs)?;
        restore_definitions(w, self.span_defs)?;
        if self.entities.history().any(|e| {
            w.indexed_definitions
                .get(e.definition_index as usize)
                .is_none_or(|d| d.id != e.def_id)
                || !w.base_defs.contains_key(&e.def_id)
        }) {
            return Err(EngineError("存档包含无效的实体定义".into()));
        }
        super::plots::restore(w, &mut self.entities);
        self.entities.rebuild_rosters(&w.indexed_definitions);
        w.entities = self.entities;
        w.tick = self.tick;
        w.building_topology_version = self.topology;
        w.delegation = self.delegation;
        w.active_terrain_stakes = self.active_terrain_stakes;
        w.shelter_watches = self.shelter_watches;
        w.analytics = self.analytics;
        w.internal_commands = self.internal_commands;
        w.all_players_defeated = self.all_players_defeated;
        w.regicide_kills = self.regicide_kills;
        w.recent_tributes = self.recent_tributes;
        w.rng = self.rng;
        w.queued_facing = self.queued_facing;
        w.events = self.events;
        w.flags = self.flags;
        w.treaty_remaining_ticks = self.treaty_remaining_ticks;
        w.market_prices = self.market_prices;
        w.season = self.season;
        w.carried_farm_ids = self.carried_farm_ids;
        w.projectiles = self.projectiles;
        w.next_projectile_seq = self.next_projectile_seq;
        w.tactical_callouts = self.tactical_callouts;
        w.last_attack_alert_tick = self.last_attack_alert_tick;
        w.victory_countdown = self.victory_countdown;
        w.game_over = self.game_over;
        w.waystation_vision_changed = self.waystation_vision_changed;
        w.next_terms_offer_id = self.next_terms_offer_id;
        w.terms_offers = self.terms_offers;
        w.human_terms_offer_ids = self.human_terms_offer_ids;
        w.recent_flares = self.recent_flares;
        w.fog = self.fog;
        rebuild_navigation(w, self.water_frozen);
        if !w
            .nav
            .restore_generations(self.nav_revision, self.nav_generations)
        {
            return Err(EngineError("存档地形尺寸不一致".into()));
        }
        w.forest_cover = self
            .forest_concealment
            .then(|| vec![0; (w.map.width * w.map.height) as usize]);
        if self.forest_concealment {
            let ids = w.entities.iter().map(|e| e.id).collect::<Vec<_>>();
            for id in ids {
                crate::combat::stamp_tactics_tree(w, id, 1);
            }
        }
        Ok(())
    }
}

fn restore_definitions(w: &mut World, spans: BTreeMap<i32, SpanDefs>) -> Result<(), EngineError> {
    for id in w.players.keys().copied().collect::<Vec<_>>() {
        w.rebuild_resolved_defs(id)?;
    }
    let mut variants = Vec::new();
    for (&owner, bases) in &spans {
        for (&base, entries) in bases {
            let id = w
                .indexed_definitions
                .get(base as usize)
                .ok_or_else(|| EngineError("存档包含无效的建筑定义".into()))?;
            let def = w
                .definition(owner, &id.id)
                .ok_or_else(|| EngineError("存档的建筑定义不在内容包中".into()))?;
            for (&(width, height), &index) in entries {
                let variant = super::plots::recorded_variant(def, id, width, height)
                    .ok_or_else(|| EngineError("存档包含无效的建筑尺寸".into()))?;
                variants.push((index, variant));
            }
        }
    }
    variants.sort_unstable_by_key(|(index, _)| *index);
    for (index, variant) in variants {
        if index as usize != w.indexed_definitions.len() {
            return Err(EngineError("存档的建筑定义索引不连续".into()));
        }
        w.indexed_definitions.push(variant);
    }
    w.span_defs = spans;
    Ok(())
}

fn rebuild_navigation(w: &mut World, water_frozen: bool) {
    let mut nav = NavGrid::for_ruleset(&w.map, w.config.ruleset);
    for p in &w.map.placements {
        if is_bridge_prop(&p.def_id) && !w.base_defs.contains_key(&p.def_id) {
            nav.stamp_bridge(p.tile_x, p.tile_y, 1, 1, 1);
        }
    }
    let depleted: BTreeSet<_> = w
        .events
        .iter()
        .filter_map(|event| match event {
            SimEvent::ResourceDepleted { entity_id, .. } => Some(*entity_id),
            _ => None,
        })
        .collect();
    for e in w.entities.history() {
        let Some((x, y)) = e.tile_x.zip(e.tile_y) else {
            continue;
        };
        let alive = e.action != EntityActionState::Dead;
        let def = w.get_def_for_entity(e);
        let fp = &def.footprint;
        let width = e.footprint_tiles_x.or(fp.tiles_x).unwrap_or(1);
        let height = e.footprint_tiles_y.or(fp.tiles_y).unwrap_or(1);
        let retained = depleted.contains(&e.id)
            && !def
                .resource_node
                .as_ref()
                .is_some_and(|resource| resource.clears_obstacle_on_deplete);
        if fp.blocks_movement && (alive || retained) {
            let team = fp
                .is_gate
                .then(|| w.players.get(&e.owner_id).map(|p| p.team))
                .flatten();
            super::plots::stamp(
                &mut nav,
                (x, y),
                (width, height),
                1,
                team,
                super::plots::open(fp, (width, height)),
            );
            if alive && let Some(team) = team {
                let allowed = allowed_gate_teams(w, e.owner_id);
                nav.set_gate_access(
                    nav.index(x, y),
                    e.gate_locked,
                    team,
                    &allowed,
                    (width, height),
                    false,
                );
            }
        }
        if alive && is_bridge_prop(&e.def_id) {
            nav.stamp_bridge(x, y, width, height, 1);
        }
    }
    nav.set_winter_freeze(water_frozen);
    w.nav = nav;
}

#[cfg(test)]
mod audit_tests {
    use crate::engine::audit::desktop;

    #[test]
    fn audit_ii_p0_3_saved_map_and_fog_must_describe_the_same_grid() {
        let engine = desktop(&["aegis_kingdom"]);
        let mut image = engine.capture_save().expect("normal save");
        assert!(image.validate_structure().is_ok());
        image.config.map.width += 1;
        assert!(image.validate_structure().is_err());
    }
}
